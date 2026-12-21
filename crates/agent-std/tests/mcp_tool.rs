use std::path::PathBuf;
use std::sync::Arc;

use serde_json::json;
use tokio::sync::mpsc;

use agent_runtime::testkit::{tool_ctx, MemEnv, MemStore};
use agent_runtime::{
    BlobRead, Blobs, Block, CallInfo, CancelSource, Concurrency, EffectClass, Json, Labels,
    OutputSink, OutputStream, SessionId, Store, Tool, ToolOutcome, ToolSpec,
};
use agent_std::ext::mcp::frame::{meta, Connection, Generation, Response};
use agent_std::ext::mcp::handshake::{Server, ToolDef};
use agent_std::ext::mcp::tool::{assembly, outcome, McpTool};

fn connect() -> (Arc<Connection>, mpsc::Receiver<Vec<u8>>, OutputSink) {
    let (tx, rx) = mpsc::channel::<Vec<u8>>(64);
    let (sink, out) = OutputSink::channel(64);
    (Arc::new(Connection::new(tx, out)), rx, sink)
}

fn server(
    name: &str,
    generation: Generation,
    conn: Arc<Connection>,
    tools: Vec<ToolDef>,
) -> Arc<Server> {
    Arc::new(Server {
        name: name.to_string(),
        generation,
        conn,
        tools,
        process: None,
        skipped: Vec::new(),
    })
}

fn parse_line(line: &[u8]) -> Json {
    assert_eq!(line.last(), Some(&b'\n'));
    let body = &line[..line.len() - 1];
    assert!(!body.contains(&b'\n'));
    assert!(!body.contains(&b'\r'));
    serde_json::from_slice(body).unwrap()
}

fn line_bytes(value: Json) -> Vec<u8> {
    let mut bytes = serde_json::to_vec(&value).unwrap();
    bytes.push(b'\n');
    bytes
}

async fn send(sink: &OutputSink, value: Json) {
    sink.output(OutputStream::Stdout, line_bytes(value)).await;
}

#[tokio::test]
async fn spec_fields() {
    let (conn, _rx, _sink) = connect();
    let s = server("weather", Generation::Modern, conn, vec![]);
    let get_weather = McpTool::new(
        s.clone(),
        ToolDef {
            name: "get_weather".to_string(),
            raw: json!({
                "name": "get_weather",
                "description": "Get weather",
                "inputSchema": {"type": "object", "properties": {"location": {"type": "string"}}},
                "annotations": {"readOnlyHint": true},
            }),
        },
        50,
    );
    let bare = McpTool::new(
        s,
        ToolDef {
            name: "bare".to_string(),
            raw: json!({"name": "bare", "annotations": "x"}),
        },
        50,
    );
    assert_eq!(
        get_weather.spec(),
        ToolSpec {
            name: "weather__get_weather".to_string(),
            description: "Get weather".to_string(),
            parameters: json!({"type": "object", "properties": {"location": {"type": "string"}}}),
            annotations: Some(json!({"readOnlyHint": true})),
        }
    );
    assert_eq!(
        bare.spec(),
        ToolSpec {
            name: "weather__bare".to_string(),
            description: String::new(),
            parameters: json!({"type": "object"}),
            annotations: None,
        }
    );
}

#[tokio::test]
async fn inspect() {
    let (conn, _rx, _sink) = connect();
    let s = server("s", Generation::Modern, conn, vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({
                "name": "t",
                "annotations": {"title": "T", "openWorldHint": true, "readOnlyHint": false, "destructiveHint": "no"},
            }),
        },
        50,
    );
    assert_eq!(
        t.inspect(&json!({"x": 1})),
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::External,
            paths: vec![],
            summary: "mcp s/t \"T\" readOnlyHint=false openWorldHint=true".to_string(),
        })
    );
    assert_eq!(
        t.inspect(&json!([1])),
        Err("arguments must be a JSON object".to_string())
    );
}

#[tokio::test]
async fn assembly_order() {
    let (conn_a, _rxa, _sinka) = connect();
    let (conn_b, _rxb, _sinkb) = connect();
    let (conn_c, _rxc, _sinkc) = connect();
    let a = Server {
        name: "a".to_string(),
        generation: Generation::Modern,
        conn: conn_a,
        tools: vec![
            ToolDef {
                name: "x".to_string(),
                raw: json!({"name": "x"}),
            },
            ToolDef {
                name: "y".to_string(),
                raw: json!({"name": "y"}),
            },
        ],
        process: None,
        skipped: Vec::new(),
    };
    let b = Server {
        name: "b".to_string(),
        generation: Generation::Modern,
        conn: conn_b,
        tools: vec![ToolDef {
            name: "z".to_string(),
            raw: json!({"name": "z"}),
        }],
        process: None,
        skipped: Vec::new(),
    };
    let c = Server {
        name: "c".to_string(),
        generation: Generation::Modern,
        conn: conn_c,
        tools: vec![],
        process: None,
        skipped: Vec::new(),
    };
    let assembly = assembly(vec![a, b, c], 50);
    let names: Vec<String> = assembly.tools.iter().map(|tool| tool.spec().name).collect();
    assert_eq!(names, vec!["a__x", "a__y", "b__z"]);
    assert_eq!(assembly.prompt, None);
    assert!(!assembly.redacts);
}

#[tokio::test]
async fn call_ok_modern_and_legacy() {
    for generation in [Generation::Modern, Generation::Legacy] {
        let (conn, mut rx, sink) = connect();
        let s = server("s", generation, conn, vec![]);
        let t = McpTool::new(
            s,
            ToolDef {
                name: "t".to_string(),
                raw: json!({"name": "t"}),
            },
            50,
        );
        let store: Arc<dyn Store> = Arc::new(MemStore::new());
        let ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);

        let task = tokio::spawn({
            let ctx = ctx.clone();
            async move { t.run(ctx, json!({"x": 1})).await }
        });
        let line = rx.recv().await.unwrap();
        let request = parse_line(&line);
        assert_eq!(request["method"].as_str(), Some("tools/call"));
        let expected = match generation {
            Generation::Modern => {
                json!({"name": "t", "arguments": {"x": 1}, "_meta": meta()})
            }
            Generation::Legacy => json!({"name": "t", "arguments": {"x": 1}}),
        };
        assert_eq!(&request["params"], &expected);
        let id = request["id"].as_u64().unwrap();
        send(
            &sink,
            json!({"jsonrpc": "2.0", "id": id, "result": {"content": [{"type": "text", "text": "hi"}]}}),
        )
        .await;
        let out = task.await.unwrap();
        assert_eq!(
            out,
            ToolOutcome::Ok {
                content: vec![Block::Text {
                    text: "hi".to_string(),
                }],
                labels: Labels::new(),
            }
        );
    }
}

#[tokio::test]
async fn outcome_errors() {
    let store = Arc::new(MemStore::new());
    let session = SessionId("test-session".to_string());
    store.create(&session).await.unwrap();
    let blobs = Blobs::new(store, session);

    assert_eq!(
        outcome(
            Response::Error {
                code: -32602,
                message: "no such tool".to_string(),
            },
            &blobs,
        )
        .await,
        ToolOutcome::Error {
            content: vec![Block::Text {
                text: "mcp error -32602: no such tool".to_string(),
            }],
        }
    );
    assert_eq!(
        outcome(
            Response::Result(
                json!({"isError": true, "content": [{"type": "text", "text": "bad"}]})
            ),
            &blobs,
        )
        .await,
        ToolOutcome::Error {
            content: vec![Block::Text {
                text: "bad".to_string(),
            }],
        }
    );
    assert_eq!(
        outcome(
            Response::Result(json!({"resultType": "input_required"})),
            &blobs,
        )
        .await,
        ToolOutcome::Error {
            content: vec![Block::Text {
                text:
                    "mcp error: the server asked for user input, which this client does not support"
                        .to_string(),
            }],
        }
    );
    assert_eq!(
        outcome(
            Response::Result(json!({"resultType": "pending", "content": []})),
            &blobs,
        )
        .await,
        ToolOutcome::Error {
            content: vec![Block::Text {
                text: "mcp error: unsupported resultType pending".to_string(),
            }],
        }
    );
}

#[tokio::test]
async fn outcome_text_and_links() {
    let store = Arc::new(MemStore::new());
    let session = SessionId("test-session".to_string());
    store.create(&session).await.unwrap();
    let blobs = Blobs::new(store, session);

    assert_eq!(
        outcome(
            Response::Result(json!({
                "content": [
                    {"type": "text", "text": "a"},
                    {"type": "resource", "resource": {"uri": "file:///r", "text": "R"}},
                    {"type": "resource_link", "uri": "file:///a", "name": "a"},
                    {"type": "resource_link", "uri": "file:///b"},
                    {"type": "video"},
                ]
            })),
            &blobs,
        )
        .await,
        ToolOutcome::Ok {
            content: vec![
                Block::Text {
                    text: "a".to_string(),
                },
                Block::Text {
                    text: "R".to_string(),
                },
                Block::Text {
                    text: "resource link: a file:///a".to_string(),
                },
                Block::Text {
                    text: "resource link: file:///b".to_string(),
                },
                Block::Text {
                    text: "[unsupported mcp content type: video]".to_string(),
                },
            ],
            labels: Labels::new(),
        }
    );
}

#[tokio::test]
async fn outcome_binary_stored() {
    let store = Arc::new(MemStore::new());
    let session = SessionId("test-session".to_string());
    store.create(&session).await.unwrap();
    let blobs = Blobs::new(store.clone(), session.clone());

    let out = outcome(
        Response::Result(json!({
            "content": [
                {"type": "image", "data": "AAEC", "mimeType": "image/png"},
                {"type": "audio", "data": "AAE=", "mimeType": "audio/wav"},
                {"type": "resource", "resource": {"uri": "file:///b", "blob": "AA"}},
                {"type": "image", "data": "!!"},
            ]
        })),
        &blobs,
    )
    .await;
    let content = match out {
        ToolOutcome::Ok { content, labels } => {
            assert!(labels.is_empty());
            content
        }
        other => panic!("expected Ok, got {other:?}"),
    };
    assert_eq!(content.len(), 4);

    match &content[0] {
        Block::Image { blob } => {
            assert_eq!(blob.len, 3);
            assert_eq!(blob.media_type, "image/png");
            assert_eq!(
                store.get_blob(&session, blob, None).await.unwrap(),
                BlobRead::Bytes(vec![0, 1, 2])
            );
        }
        other => panic!("expected Image, got {other:?}"),
    }
    match &content[1] {
        Block::Ref { blob, preview } => {
            assert_eq!(preview.as_deref(), Some("audio audio/wav, 2 bytes"));
            assert_eq!(
                store.get_blob(&session, blob, None).await.unwrap(),
                BlobRead::Bytes(vec![0, 1])
            );
        }
        other => panic!("expected Ref, got {other:?}"),
    }
    match &content[2] {
        Block::Ref { blob, preview } => {
            assert_eq!(
                preview.as_deref(),
                Some("resource application/octet-stream, 1 bytes")
            );
            assert_eq!(
                store.get_blob(&session, blob, None).await.unwrap(),
                BlobRead::Bytes(vec![0])
            );
        }
        other => panic!("expected Ref, got {other:?}"),
    }
    assert_eq!(
        content[3],
        Block::Text {
            text: "[image content: invalid base64 data]".to_string(),
        }
    );
}

#[tokio::test]
async fn outcome_structured_and_store_failure() {
    let store = Arc::new(MemStore::with_blob_limits(2, 100));
    let session = SessionId("test-session".to_string());
    store.create(&session).await.unwrap();
    let blobs = Blobs::new(store, session);

    assert_eq!(
        outcome(
            Response::Result(json!({"content": [], "structuredContent": {"t": 1}})),
            &blobs,
        )
        .await,
        ToolOutcome::Ok {
            content: vec![Block::Text {
                text: "{\"t\":1}".to_string(),
            }],
            labels: Labels::new(),
        }
    );
    assert_eq!(
        outcome(
            Response::Result(json!({
                "content": [{"type": "text", "text": "x"}],
                "structuredContent": {"t": 1},
            })),
            &blobs,
        )
        .await,
        ToolOutcome::Ok {
            content: vec![Block::Text {
                text: "x".to_string(),
            }],
            labels: Labels::new(),
        }
    );
    assert_eq!(
        outcome(
            Response::Result(json!({
                "content": [
                    {"type": "text", "text": "x"},
                    {"type": "image", "data": "AAEC", "mimeType": "image/png"},
                ]
            })),
            &blobs,
        )
        .await,
        ToolOutcome::Error {
            content: vec![Block::Text {
                text: "mcp error: could not store image content: BlobTooLarge { limit: 2 }"
                    .to_string(),
            }],
        }
    );
}

#[tokio::test]
async fn run_stores_via_ctx() {
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store.clone());
    store.create(&ctx.session).await.unwrap();

    let (conn, mut rx, sink) = connect();
    let s = server("s", Generation::Modern, conn, vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        },
        50,
    );

    let task = tokio::spawn({
        let ctx = ctx.clone();
        async move { t.run(ctx, json!({})).await }
    });
    let line = rx.recv().await.unwrap();
    let request = parse_line(&line);
    let id = request["id"].as_u64().unwrap();
    send(
        &sink,
        json!({"jsonrpc": "2.0", "id": id, "result": {"content": [{"type": "image", "data": "AAEC", "mimeType": "image/png"}]}}),
    )
    .await;
    let out = task.await.unwrap();
    let content = match out {
        ToolOutcome::Ok { content, labels } => {
            assert!(labels.is_empty());
            content
        }
        other => panic!("expected Ok, got {other:?}"),
    };
    assert_eq!(content.len(), 1);
    match &content[0] {
        Block::Image { blob } => {
            assert_eq!(blob.len, 3);
            assert_eq!(
                store.get_blob(&ctx.session, blob, None).await.unwrap(),
                BlobRead::Bytes(vec![0, 1, 2])
            );
        }
        other => panic!("expected Image, got {other:?}"),
    }
}

#[tokio::test(start_paused = true)]
async fn call_timeout() {
    let (conn, mut rx, _sink) = connect();
    let s = server("s", Generation::Modern, conn, vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        },
        50,
    );
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);

    let task = tokio::spawn({
        let ctx = ctx.clone();
        async move { t.run(ctx, json!({})).await }
    });
    let line = rx.recv().await.unwrap();
    let request = parse_line(&line);
    let id = request["id"].as_u64().unwrap();

    let out = task.await.unwrap();
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp call timed out after 50 ms".to_string(),
        }
    );

    let cancelled = rx.recv().await.unwrap();
    assert_eq!(
        parse_line(&cancelled),
        json!({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": id, "reason": "timeout"}})
    );
}

#[tokio::test]
async fn empty_content_is_ok() {
    let store = Arc::new(MemStore::new());
    let session = SessionId("test-session".to_string());
    store.create(&session).await.unwrap();
    let blobs = Blobs::new(store, session);
    assert_eq!(
        outcome(Response::Result(json!({"content": []})), &blobs).await,
        ToolOutcome::Ok {
            content: vec![],
            labels: Labels::new(),
        }
    );
}

#[tokio::test]
async fn malformed_reply_waits_until_timeout() {
    let (conn, mut rx, sink) = connect();
    let s = server("s", Generation::Modern, conn, vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        },
        50,
    );
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);
    let task = tokio::spawn({
        let ctx = ctx.clone();
        async move { t.run(ctx, json!({})).await }
    });
    let line = rx.recv().await.unwrap();
    let request = parse_line(&line);
    let id = request["id"].as_u64().unwrap();
    send(&sink, json!({"jsonrpc": "2.0", "id": id})).await;
    let out = task.await.unwrap();
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp call timed out after 50 ms".to_string(),
        }
    );
}

#[tokio::test]
async fn call_cancelled() {
    let (conn, mut rx, _sink) = connect();
    let s = server("s", Generation::Modern, conn, vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        },
        300_000,
    );
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);
    let source = CancelSource::new();
    ctx.cancel = source.token();

    let task = tokio::spawn({
        let ctx = ctx.clone();
        async move { t.run(ctx, json!({})).await }
    });
    let line = rx.recv().await.unwrap();
    let request = parse_line(&line);
    let id = request["id"].as_u64().unwrap();
    source.cancel();

    let out = task.await.unwrap();
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp call cancelled before the server answered".to_string(),
        }
    );

    let cancelled = rx.recv().await.unwrap();
    assert_eq!(
        parse_line(&cancelled),
        json!({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": id, "reason": "cancelled"}})
    );
}

#[tokio::test]
async fn server_exits_during_and_after() {
    let (conn, mut rx, sink) = connect();
    let s = server("s", Generation::Modern, conn, vec![]);
    let tool = ToolDef {
        name: "t".to_string(),
        raw: json!({"name": "t"}),
    };
    let t1 = McpTool::new(s.clone(), tool.clone(), 50);
    let t2 = McpTool::new(s, tool, 50);
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);

    let task = tokio::spawn({
        let ctx = ctx.clone();
        async move { t1.run(ctx, json!({})).await }
    });
    let _ = rx.recv().await.unwrap();
    drop(sink);
    let out = task.await.unwrap();
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp server s exited during the call".to_string(),
        }
    );

    let out2 = t2.run(ctx, json!({})).await;
    assert_eq!(
        out2,
        ToolOutcome::Error {
            content: vec![Block::Text {
                text: "mcp server s is not running".to_string(),
            }],
        }
    );
    assert!(rx.try_recv().is_err());
}

/// 服务不读标准输入：写给它的通道只有一格，并且已经占满。
fn connect_stdin_full() -> (Arc<Connection>, mpsc::Receiver<Vec<u8>>, OutputSink) {
    let (tx, rx) = mpsc::channel::<Vec<u8>>(1);
    tx.try_send(b"{}\n".to_vec()).unwrap();
    let (sink, out) = OutputSink::channel(64);
    (Arc::new(Connection::new(tx, out)), rx, sink)
}

/// 服务不读标准输入时，`call_timeout_ms` 照样管住整个调用，包括把请求写出去。
#[tokio::test(start_paused = true)]
async fn call_timeout_when_stdin_full() {
    let (conn, _rx, _sink) = connect_stdin_full();
    let s = server("s", Generation::Modern, conn, vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        },
        50,
    );
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);

    let out = tokio::time::timeout(std::time::Duration::from_secs(5), t.run(ctx, json!({})))
        .await
        .expect("call_timeout_ms must bound the call");
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp call timed out after 50 ms".to_string(),
        }
    );
}

/// 服务不读标准输入时，取消照样结束调用。
#[tokio::test(start_paused = true)]
async fn call_cancelled_when_stdin_full() {
    let (conn, _rx, _sink) = connect_stdin_full();
    let s = server("s", Generation::Modern, conn, vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        },
        300_000,
    );
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);
    let source = CancelSource::new();
    ctx.cancel = source.token();

    let task = tokio::spawn(async move { t.run(ctx, json!({})).await });
    tokio::time::sleep(std::time::Duration::from_millis(10)).await;
    source.cancel();

    let out = tokio::time::timeout(std::time::Duration::from_secs(5), task)
        .await
        .expect("ctx.cancel must end the call")
        .unwrap();
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp call cancelled before the server answered".to_string(),
        }
    );
}

/// 请求写出去以后服务不再读：取消时的 `notifications/cancelled` 写不进去，调用照样结束，不等它。
#[tokio::test(start_paused = true)]
async fn cancel_notice_does_not_wait_for_stdin() {
    let (tx, _rx) = mpsc::channel::<Vec<u8>>(1);
    let (_sink, output) = OutputSink::channel(64);
    let conn = Arc::new(Connection::new(tx, output));
    let s = server("s", Generation::Modern, conn, vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        },
        300_000,
    );
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);
    let source = CancelSource::new();
    ctx.cancel = source.token();

    let task = tokio::spawn(async move { t.run(ctx, json!({})).await });
    tokio::time::sleep(std::time::Duration::from_millis(10)).await;
    source.cancel();

    let out = tokio::time::timeout(std::time::Duration::from_secs(5), task)
        .await
        .expect("a blocked cancel notice must not hold the call")
        .unwrap();
    assert_eq!(
        out,
        ToolOutcome::Unknown {
            note: "mcp call cancelled before the server answered".to_string(),
        }
    );
}

#[tokio::test(start_paused = true)]
async fn pending_table_empties_after_timeouts() {
    let (tx, _rx) = mpsc::channel::<Vec<u8>>(1);
    let (_sink, out) = OutputSink::channel(64);
    let conn = Arc::new(Connection::new(tx, out));
    let s = server("s", Generation::Modern, conn.clone(), vec![]);
    let t = McpTool::new(
        s,
        ToolDef {
            name: "t".to_string(),
            raw: json!({"name": "t"}),
        },
        50,
    );
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let ctx = tool_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store);

    for i in 0..20 {
        let out = tokio::time::timeout(
            std::time::Duration::from_secs(5),
            t.run(ctx.clone(), json!({})),
        )
        .await
        .expect("call_timeout_ms must bound the call");
        assert_eq!(
            out,
            ToolOutcome::Unknown {
                note: "mcp call timed out after 50 ms".to_string(),
            }
        );
        if i == 0 {
            assert_eq!(conn.pending_len(), 0);
        }
    }
    assert_eq!(conn.pending_len(), 0);
}

#[tokio::test]
async fn assembly_carries_warnings() {
    let (conn_a, _rxa, _sinka) = connect();
    let (conn_b, _rxb, _sinkb) = connect();
    let a = Server {
        name: "a".to_string(),
        generation: Generation::Modern,
        conn: conn_a,
        tools: vec![ToolDef {
            name: "ok_1".to_string(),
            raw: json!({"name": "ok_1"}),
        }],
        process: None,
        skipped: vec![
            "skipped tool has.dot: the name is not valid for model providers".to_string(),
            "skipped tool bad: the name is not valid for model providers".to_string(),
        ],
    };
    let b = Server {
        name: "b".to_string(),
        generation: Generation::Modern,
        conn: conn_b,
        tools: vec![],
        process: None,
        skipped: vec!["skipped tool nope: the name is not valid for model providers".to_string()],
    };
    let assembly = assembly(vec![a, b], 5000);
    let names: Vec<String> = assembly.tools.iter().map(|tool| tool.spec().name).collect();
    assert_eq!(names, vec!["a__ok_1".to_string()]);
    assert_eq!(
        assembly.warnings,
        vec![
            "skipped tool has.dot: the name is not valid for model providers".to_string(),
            "skipped tool bad: the name is not valid for model providers".to_string(),
            "skipped tool nope: the name is not valid for model providers".to_string(),
        ]
    );
}
