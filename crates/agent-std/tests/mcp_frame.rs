use serde_json::json;
use tokio::sync::mpsc;
use tokio::sync::mpsc::error::TryRecvError;

use agent_runtime::{Json, OutputSink, OutputStream};
use agent_std::ext::mcp::frame::{
    meta, with_meta, Closed, Connection, Generation, Response, MAX_LINE_BYTES,
};

fn connect() -> (Connection, mpsc::Receiver<Vec<u8>>, OutputSink) {
    let (tx, rx) = mpsc::channel::<Vec<u8>>(64);
    let (sink, out) = OutputSink::channel(64);
    (Connection::new(tx, out), rx, sink)
}

fn parse_line(line: &[u8]) -> Json {
    assert_eq!(line.last(), Some(&b'\n'));
    let body = &line[..line.len() - 1];
    assert!(!body.contains(&b'\n'));
    assert!(!body.contains(&b'\r'));
    serde_json::from_slice(body).unwrap()
}

#[tokio::test]
async fn request_lines() {
    let (conn, mut rx, _sink) = connect();
    let p1 = conn
        .send_request("server/discover", json!({"a": 1}))
        .await
        .unwrap();
    let p2 = conn.send_request("tools/list", json!({})).await.unwrap();
    assert_eq!(p1.id, 1);
    assert_eq!(p2.id, 2);
    let line1 = rx.recv().await.unwrap();
    let line2 = rx.recv().await.unwrap();
    assert_eq!(
        parse_line(&line1),
        json!({"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"a": 1}})
    );
    assert_eq!(
        parse_line(&line2),
        json!({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    );
}

#[tokio::test]
async fn response_routing() {
    let (conn, _rx, sink) = connect();
    let p1 = conn
        .send_request("server/discover", json!({"a": 1}))
        .await
        .unwrap();
    let p2 = conn.send_request("tools/list", json!({})).await.unwrap();
    sink.output(
        OutputStream::Stdout,
        b"{\"jsonrpc\":\"2.0\",\"id\":2,\"result\":{\"b\":2}}\n{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"a\":1}}\n"
            .to_vec(),
    )
    .await;
    assert_eq!(p1.response().await, Ok(Response::Result(json!({"a": 1}))));
    assert_eq!(p2.response().await, Ok(Response::Result(json!({"b": 2}))));
}

#[tokio::test]
async fn error_and_empty_responses() {
    let (conn, _rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    let p2 = conn.send_request("b", json!({})).await.unwrap();
    let p3 = conn.send_request("c", json!({})).await.unwrap();
    sink.output(
        OutputStream::Stdout,
        b"{\"jsonrpc\":\"2.0\",\"id\":1,\"error\":{\"code\":-32601,\"message\":\"Method not found\"}}\n{\"jsonrpc\":\"2.0\",\"id\":2,\"error\":{\"code\":\"x\"}}\n{\"jsonrpc\":\"2.0\",\"id\":3,\"result\":null}\n"
            .to_vec(),
    )
    .await;
    assert_eq!(
        p1.response().await,
        Ok(Response::Error {
            code: -32601,
            message: "Method not found".to_string(),
        })
    );
    assert_eq!(
        p2.response().await,
        Ok(Response::Error {
            code: 0,
            message: String::new(),
        })
    );
    assert_eq!(p3.response().await, Ok(Response::Result(Json::Null)));
}

#[tokio::test]
async fn malformed_then_error_reply() {
    let (conn, _rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    sink.output(
        OutputStream::Stdout,
        b"{\"jsonrpc\":\"2.0\",\"id\":1}\n{\"jsonrpc\":\"2.0\",\"id\":1,\"error\":{\"code\":-32000,\"message\":\"boom\"}}\n"
            .to_vec(),
    )
    .await;
    assert_eq!(
        p1.response().await,
        Ok(Response::Error {
            code: -32000,
            message: "boom".to_string(),
        })
    );
}

#[tokio::test]
async fn result_and_error_do_not_settle() {
    let (conn, _rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    sink.output(
        OutputStream::Stdout,
        b"{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{},\"error\":{\"code\":1,\"message\":\"m\"}}\n{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":7}\n"
            .to_vec(),
    )
    .await;
    assert_eq!(p1.response().await, Ok(Response::Result(json!(7))));
}

#[tokio::test]
async fn large_message_in_chunks() {
    let body = "x".repeat(MAX_LINE_BYTES - 64);
    let mut line =
        format!("{{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{{\"s\":\"{body}\"}}}}").into_bytes();
    line.push(b'\n');
    let (conn1, _rx1, sink1) = connect();
    let p1 = conn1.send_request("a", json!({})).await.unwrap();
    for chunk in line.chunks(8192) {
        sink1.output(OutputStream::Stdout, chunk.to_vec()).await;
    }
    assert_eq!(
        p1.response().await,
        Ok(Response::Result(json!({"s": body})))
    );
    assert_eq!(conn1.closed(), None);
    let (conn2, _rx2, sink2) = connect();
    let p2 = conn2.send_request("a", json!({})).await.unwrap();
    sink2.output(OutputStream::Stdout, line).await;
    assert_eq!(
        p2.response().await,
        Ok(Response::Result(json!({"s": body})))
    );
    assert_eq!(conn2.closed(), None);
}

#[tokio::test]
async fn chunks_crlf_blank_stderr() {
    let (conn, _rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    sink.output(OutputStream::Stderr, b"log\n".to_vec()).await;
    sink.output(
        OutputStream::Stdout,
        b"\r\n  \n{\"jsonrpc\":\"2.0\",".to_vec(),
    )
    .await;
    sink.output(OutputStream::Stdout, b"\"id\":1,\"result\":7}\r\n".to_vec())
        .await;
    assert_eq!(p1.response().await, Ok(Response::Result(json!(7))));
    assert_eq!(conn.closed(), None);
}

#[tokio::test]
async fn server_request_and_notification() {
    let (conn, mut rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    let _ = rx.recv().await.unwrap();
    sink.output(
        OutputStream::Stdout,
        b"{\"jsonrpc\":\"2.0\",\"id\":\"r1\",\"method\":\"roots/list\",\"params\":{}}\n".to_vec(),
    )
    .await;
    let reply = rx.recv().await.unwrap();
    assert_eq!(
        parse_line(&reply),
        json!({"jsonrpc": "2.0", "id": "r1", "error": {"code": -32601, "message": "Method not found"}})
    );
    sink.output(
        OutputStream::Stdout,
        b"{\"jsonrpc\":\"2.0\",\"method\":\"notifications/tools/list_changed\"}\n{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{}}\n"
            .to_vec(),
    )
    .await;
    assert_eq!(p1.response().await, Ok(Response::Result(json!({}))));
    assert_eq!(rx.try_recv(), Err(TryRecvError::Empty));
    assert_eq!(conn.closed(), None);
}

#[tokio::test]
async fn invalid_json_closes() {
    let (conn, mut rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    let _ = rx.recv().await.unwrap();
    sink.output(OutputStream::Stdout, b"not json\n".to_vec())
        .await;
    let err = p1.response().await.err().unwrap();
    assert!(err.reason.starts_with("invalid message from server: "));
    assert_eq!(conn.closed(), Some(err.clone()));
    assert_eq!(conn.notify("x", None).await, Err(err));
    assert_eq!(rx.recv().await, None);
}

#[tokio::test]
async fn oversized_line_closes() {
    let (conn1, _rx1, sink1) = connect();
    let p1 = conn1.send_request("a", json!({})).await.unwrap();
    sink1
        .output(OutputStream::Stdout, vec![b'a'; 16_777_217])
        .await;
    let expected = Err(Closed {
        reason: "message from server is larger than 16777216 bytes".to_string(),
    });
    assert_eq!(p1.response().await, expected);

    let (conn2, _rx2, sink2) = connect();
    let p2 = conn2.send_request("a", json!({})).await.unwrap();
    let prefix = br#"{"jsonrpc":"2.0","id":1,"result":""#;
    let suffix = br#""}"#;
    let pad = 16_777_217 - prefix.len() - suffix.len();
    let mut line = Vec::with_capacity(16_777_218);
    line.extend_from_slice(prefix);
    line.extend(std::iter::repeat_n(b'a', pad));
    line.extend_from_slice(suffix);
    assert_eq!(line.len(), 16_777_217);
    line.push(b'\n');
    sink2.output(OutputStream::Stdout, line).await;
    assert_eq!(
        p2.response().await,
        Err(Closed {
            reason: "message from server is larger than 16777216 bytes".to_string(),
        })
    );
}

#[tokio::test]
async fn output_end_closes_all() {
    let (conn, _rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    let p2 = conn.send_request("b", json!({})).await.unwrap();
    drop(sink);
    let expected = Closed {
        reason: "server exited".to_string(),
    };
    assert_eq!(p1.response().await, Err(expected.clone()));
    assert_eq!(p2.response().await, Err(expected.clone()));
    let err = conn
        .send_request("tools/list", json!({}))
        .await
        .err()
        .unwrap();
    assert_eq!(err, expected);
    assert_eq!(conn.closed(), Some(expected));
}

#[tokio::test]
async fn late_answer_dropped() {
    let (conn, _rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    drop(p1);
    let p2 = conn.send_request("b", json!({})).await.unwrap();
    sink.output(
        OutputStream::Stdout,
        b"{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":1}\n{\"jsonrpc\":\"2.0\",\"id\":2,\"result\":2}\n"
            .to_vec(),
    )
    .await;
    assert_eq!(p2.response().await, Ok(Response::Result(json!(2))));
    assert_eq!(conn.closed(), None);
}

#[tokio::test]
async fn notify_shape() {
    let (conn, mut rx, _sink) = connect();
    conn.notify("notifications/initialized", None)
        .await
        .unwrap();
    conn.notify(
        "notifications/cancelled",
        Some(json!({"requestId": 3, "reason": "timeout"})),
    )
    .await
    .unwrap();
    let line1 = rx.recv().await.unwrap();
    let line2 = rx.recv().await.unwrap();
    assert_eq!(
        parse_line(&line1),
        json!({"jsonrpc": "2.0", "method": "notifications/initialized"})
    );
    assert_eq!(
        parse_line(&line2),
        json!({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 3, "reason": "timeout"}})
    );
}

#[tokio::test]
async fn close_stdin() {
    let (conn, mut rx, sink) = connect();
    let p1 = conn.send_request("a", json!({})).await.unwrap();
    conn.close_stdin();
    conn.close_stdin();
    drop(sink);
    let _ = rx.recv().await.unwrap();
    assert_eq!(rx.recv().await, None);
    let expected = Closed {
        reason: "stdin closed".to_string(),
    };
    assert_eq!(p1.response().await, Err(expected.clone()));
    let err = conn
        .send_request("tools/list", json!({}))
        .await
        .err()
        .unwrap();
    assert_eq!(err, expected);
    assert_eq!(conn.closed(), Some(expected));
}

#[test]
fn meta_and_with_meta() {
    assert_eq!(
        meta(),
        json!({
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientInfo": {
                "name": "open-agent",
                "version": env!("CARGO_PKG_VERSION"),
            },
            "io.modelcontextprotocol/clientCapabilities": {},
        })
    );
    assert_eq!(
        with_meta(Generation::Modern, json!({"name": "t"})),
        json!({"name": "t", "_meta": meta()})
    );
    assert_eq!(
        with_meta(Generation::Legacy, json!({"name": "t"})),
        json!({"name": "t"})
    );
}

#[tokio::test]
async fn server_requests_with_full_queue_do_not_pile_up() {
    let (tx, _rx) = mpsc::channel::<Vec<u8>>(1);
    let (sink, out) = OutputSink::channel(64);
    let conn = Connection::new(tx, out);
    let mut requests = Vec::new();
    for id in 1..=1000u64 {
        let line = format!("{{\"jsonrpc\":\"2.0\",\"id\":{id},\"method\":\"roots/list\"}}\n");
        requests.extend_from_slice(line.as_bytes());
    }
    let before = tokio::runtime::Handle::current()
        .metrics()
        .num_alive_tasks();
    sink.output(OutputStream::Stdout, requests).await;
    for _ in 0..32 {
        tokio::task::yield_now().await;
    }
    let after = tokio::runtime::Handle::current()
        .metrics()
        .num_alive_tasks();
    assert_eq!(after, before, "server requests spawned tasks");
    assert!(
        conn.closed().is_none(),
        "the connection closed while the write queue was full"
    );
}
