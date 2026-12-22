use std::collections::BTreeMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Duration;

use agent_runtime::testkit::delta_sink;
use agent_runtime::FailClass;
use agent_runtime::{
    BlobRef, Block, CancelSource, Effort, Json, KeyRef, ModelEntry, ModelMessage, ModelRequest,
    Origin, Provider, SecretError, Secrets, Table, ThinkingFormat, ThinkingReplay, Timeouts,
    ToolSpec,
};
use agent_std::provider::anthropic_stream::AnthropicStream;
use agent_std::provider::classify::classify;
use agent_std::provider::http::{client, post, retry_after_ms};
use agent_std::provider::openai_compat::OpenAiCompat;
use agent_std::provider::shape::{base64, replay_thinking, IMAGE_NOT_SENT};
use agent_std::provider::sse::{SseError, SseEvent, SseParser};
use agent_std::testkit::{FakeEnd, FakeModelServer, FakeTurn};
use serde_json::{json, Value};

const OPENAI_SSE: &str = include_str!("data/sse/doc_openai_compat_text.sse");
const ANTHROPIC_ENTRY_JSON: &str = include_str!("data/sse/doc_anthropic_text.json");

struct TestSecrets;

impl Secrets for TestSecrets {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Ok("sk-test".to_string())
    }
}

fn timeouts() -> Timeouts {
    Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    }
}

fn header_map(pairs: &[(&str, &str)]) -> reqwest::header::HeaderMap {
    let mut headers = reqwest::header::HeaderMap::new();
    for (name, value) in pairs {
        headers.insert(
            reqwest::header::HeaderName::from_bytes(name.as_bytes()).expect("a header name"),
            reqwest::header::HeaderValue::from_str(value).expect("a header value"),
        );
    }
    headers
}

fn text_block(text: &str) -> Block {
    Block::Text {
        text: text.to_string(),
    }
}

fn thinking_block(text: &str) -> Block {
    Block::Thinking {
        text: text.to_string(),
        sig: None,
        provider: "m".to_string(),
    }
}

fn assistant(seq: u64, content: Vec<Block>) -> ModelMessage {
    ModelMessage::Assistant { seq, content }
}

fn inbound(seq: u64, content: Vec<Block>) -> ModelMessage {
    ModelMessage::Inbound {
        seq,
        origin: Origin::User,
        content,
    }
}

fn openai_entry() -> ModelEntry {
    let mut entry: ModelEntry = serde_json::from_value(json!({
        "vendor": "openai",
        "protocol": "openai_compat",
        "id": "gpt-4o-mini",
        "base_url": "http://127.0.0.1:1",
        "key": {"env": "OPENAI_API_KEY"},
        "window": 128000,
        "price": {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0},
        "caps": {"images": false, "parallel_tools": true, "thinking": false}
    }))
    .expect("parse the openai entry");
    entry.timeouts = timeouts();
    entry
}

fn openai_request(mut entry: ModelEntry, base_url: &str) -> ModelRequest {
    entry.base_url = base_url.to_string();
    ModelRequest {
        sink: delta_sink().0,
        model: "m".to_string(),
        entry,
        models: Arc::new(Table::new()),
        secrets: Arc::new(TestSecrets),
        effort: None,
        system: String::new(),
        tools: Vec::new(),
        messages: Vec::new(),
        images: BTreeMap::new(),
    }
}

fn read_tool() -> ToolSpec {
    ToolSpec {
        name: "read".to_string(),
        description: "Read a file.".to_string(),
        parameters: json!({"type": "object"}),
        annotations: None,
    }
}

async fn sent_body(case: &str, mut req: ModelRequest) -> Value {
    let server = FakeModelServer::start(vec![FakeTurn::sse(&[OPENAI_SSE])])
        .expect("start the fake model server");
    req.entry.base_url = server.base_url();
    req.entry.timeouts = timeouts();
    OpenAiCompat::new()
        .stream(req, CancelSource::new().token())
        .await
        .expect("stream completes");
    let got = server.requests();
    assert_eq!(got.len(), 1, "{case}: one request reaches the fake server");
    let body = got[0].body.clone();
    server.stop().assert_script_exactly_used();
    body
}

fn anthropic_entry() -> ModelEntry {
    let expected: Value =
        serde_json::from_str(ANTHROPIC_ENTRY_JSON).expect("parse the anthropic sample");
    serde_json::from_value(expected["entry"].clone()).expect("parse the anthropic entry")
}

fn sse_event(data: &str) -> SseEvent {
    SseEvent {
        event: None,
        data: data.to_string(),
        id: None,
    }
}

fn png(width: u32, height: u32) -> Vec<u8> {
    let mut bytes = vec![
        0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0x00, 0x00, 0x0d, 0x49, 0x48, 0x44,
        0x52,
    ];
    bytes.extend_from_slice(&width.to_be_bytes());
    bytes.extend_from_slice(&height.to_be_bytes());
    bytes
}

fn image_block(hash: &str, len: u64, media_type: &str) -> Block {
    Block::Image {
        blob: BlobRef {
            hash: hash.to_string(),
            len,
            media_type: media_type.to_string(),
        },
    }
}

async fn image_content(case: &str, bytes: Vec<u8>) -> Value {
    let mut entry = openai_entry();
    entry.caps.images = true;
    let mut req = openai_request(entry, "http://127.0.0.1:1");
    req.system = String::new();
    let len = bytes.len() as u64;
    req.images = BTreeMap::from([("h".to_string(), Arc::new(bytes))]);
    req.messages = vec![inbound(
        2,
        vec![text_block("look"), image_block("h", len, "image/png")],
    )];
    sent_body(case, req).await["messages"][0]["content"].clone()
}

#[test]
fn classify_transient_words_beat_error_status() {
    for word in ["api_error", "timeout_error", "server_error"] {
        let body = format!(r#"{{"type":"error","error":{{"type":"{word}","message":"m"}}}}"#);
        assert_eq!(
            classify(400, &body, None),
            FailClass::Transient,
            "classify_transient_words_beat_error_status: {word} must be transient even on 400"
        );
    }
}

#[test]
fn classify_invalid_status_400_404_422() {
    for status in [400u16, 404, 422] {
        assert_eq!(
            classify(status, "", None),
            FailClass::Invalid,
            "classify_invalid_status_400_404_422: status {status} is invalid"
        );
    }
}

#[test]
fn classify_invalid_status_400_to_499() {
    for status in [400u16, 418, 499] {
        assert_eq!(
            classify(status, "", None),
            FailClass::Invalid,
            "classify_invalid_status_400_to_499: status {status} is invalid"
        );
    }
}

fn backlogged_listener() -> (TcpListener, std::net::SocketAddr, Vec<TcpStream>) {
    let listener = TcpListener::bind("127.0.0.1:0").expect("bind backlog listener");
    let addr = listener.local_addr().expect("local addr");
    let mut held = Vec::new();
    let mut filled = false;
    for _ in 0..1024 {
        match TcpStream::connect_timeout(&addr, Duration::from_millis(30)) {
            Ok(stream) => held.push(stream),
            Err(_) => {
                filled = true;
                break;
            }
        }
    }
    assert!(filled, "listener backlog must fill before connect hangs");
    (listener, addr, held)
}

#[tokio::test]
async fn http_client_connect_timeout_and_loopback_no_proxy() {
    let timeouts = Timeouts {
        connect_ms: 1500,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let loopback = client("http://127.0.0.1:8080", &timeouts).expect("build loopback client");
    let loopback_debug = format!("{loopback:?}");
    assert!(
        !loopback_debug.contains("proxies"),
        "http_client_connect_timeout_and_loopback_no_proxy: loopback disables proxies: {loopback_debug}"
    );
    let remote = client("https://example.com", &timeouts).expect("build remote client");
    let remote_debug = format!("{remote:?}");
    assert!(
        remote_debug.contains("proxies"),
        "http_client_connect_timeout_and_loopback_no_proxy: remote keeps system proxy: {remote_debug}"
    );
    let (listener, addr, held) = backlogged_listener();
    let short = Timeouts {
        connect_ms: 250,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let timed = client(&format!("http://{addr}/"), &short).expect("build timed client");
    let outcome = tokio::time::timeout(
        Duration::from_millis(1200),
        timed.get(format!("http://{addr}/")).send(),
    )
    .await;
    let is_timeout = matches!(&outcome, Ok(Err(error)) if {
        let debug = format!("{error:?}");
        debug.contains("TimedOut") || debug.contains("timed out")
    });
    drop(held);
    drop(listener);
    assert!(
        is_timeout,
        "http_client_connect_timeout_and_loopback_no_proxy: connect_ms must time out the TCP connect: {outcome:?}"
    );
}

#[tokio::test]
async fn http_client_skips_connect_timeout_when_zero() {
    let (listener, addr, held) = backlogged_listener();
    let zero = Timeouts {
        connect_ms: 0,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let unlimited = client(&format!("http://{addr}/"), &zero).expect("build client");
    let outcome = tokio::time::timeout(
        Duration::from_millis(300),
        unlimited.get(format!("http://{addr}/")).send(),
    )
    .await;
    assert!(
        outcome.is_err(),
        "http_client_skips_connect_timeout_when_zero: connect_ms 0 leaves the connect unbounded: {outcome:?}"
    );
    let nonzero = Timeouts {
        connect_ms: 50,
        headers_ms: 2000,
        idle_ms: 2000,
    };
    let bounded = client(&format!("http://{addr}/"), &nonzero).expect("build client");
    let outcome = tokio::time::timeout(
        Duration::from_millis(1200),
        bounded.get(format!("http://{addr}/")).send(),
    )
    .await;
    let is_timeout = matches!(&outcome, Ok(Err(error)) if {
        let debug = format!("{error:?}");
        debug.contains("TimedOut") || debug.contains("timed out")
    });
    drop(held);
    drop(listener);
    assert!(
        is_timeout,
        "http_client_skips_connect_timeout_when_zero: connect_ms 50 must time out the connect: {outcome:?}"
    );
}

#[test]
fn http_retry_after_zero_header_allowed() {
    assert_eq!(
        retry_after_ms(&header_map(&[("retry-after-ms", "0")])),
        Some(0),
        "http_retry_after_zero_header_allowed: retry-after-ms 0 is allowed"
    );
    assert_eq!(
        retry_after_ms(&header_map(&[("retry-after", "0")])),
        Some(0),
        "http_retry_after_zero_header_allowed: retry-after 0 is allowed"
    );
}

#[tokio::test]
async fn http_should_retry_true_header() {
    let server = FakeModelServer::start(vec![
        FakeTurn::json(200, "{}").with_header("x-should-retry", "true")
    ])
    .expect("start the fake model server");
    let timeouts = timeouts();
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let token = CancelSource::new().token();
    let r = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    assert_eq!(
        r.should_retry,
        Some(true),
        "http_should_retry_true_header: x-should-retry true is retained"
    );
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn http_text_exact_max_bytes_stops_without_waiting() {
    let server = FakeModelServer::start(vec![
        FakeTurn::sse(&["0123456789"]).with_end(FakeEnd::StallAfter(1))
    ])
    .expect("start the fake model server");
    let timeouts = timeouts();
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let token = CancelSource::new().token();
    let r = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    let got = tokio::time::timeout(Duration::from_millis(1000), r.text(10, 4000, &token)).await;
    server.stop().assert_script_exactly_used();
    assert_eq!(
        got.expect(
            "http_text_exact_max_bytes_stops_without_waiting: text must return at the limit"
        ),
        "0123456789",
        "http_text_exact_max_bytes_stops_without_waiting: exact max bytes keeps the body"
    );
}

#[tokio::test]
async fn http_text_truncation_room_uses_subtraction() {
    let server =
        FakeModelServer::start(vec![FakeTurn::sse(&["01", "23456789"]).with_delays(0, 30)])
            .expect("start the fake model server");
    let timeouts = timeouts();
    let c = client(&server.base_url(), &timeouts).expect("build the HTTP client");
    let token = CancelSource::new().token();
    let r = post(
        &c,
        &(server.base_url() + "/x"),
        &[],
        b"{}".to_vec(),
        &timeouts,
        &token,
    )
    .await
    .expect("post");
    let got = r.text(4, 2000, &token).await;
    server.stop().assert_script_exactly_used();
    assert_eq!(
        got, "0123",
        "http_text_truncation_room_uses_subtraction: truncation stops at max_bytes"
    );
}

#[test]
fn sse_parser_error_reports_stored_failure() {
    let mut parser = SseParser::new(1024);
    assert_eq!(
        parser.error(),
        None,
        "sse_parser_error_reports_stored_failure: fresh parser has no error"
    );
    let events = parser
        .push(b"data: 1\n\ndata: \xff\n\n")
        .expect("events before the error are delivered");
    assert_eq!(
        events.len(),
        1,
        "sse_parser_error_reports_stored_failure: event before failure is kept"
    );
    assert_eq!(
        parser.error(),
        Some(SseError::NotUtf8),
        "sse_parser_error_reports_stored_failure: stored failure is exposed by error()"
    );
}

#[test]
fn sse_finish_flushes_partial_bom_prefix() {
    for prefix in [&[0xEFu8][..], &[0xEFu8, 0xBB][..]] {
        let mut parser = SseParser::new(1024);
        assert_eq!(
            parser.push(prefix),
            Ok(Vec::new()),
            "sse_finish_flushes_partial_bom_prefix: valid BOM prefix waits for more bytes"
        );
        assert_eq!(
            parser.finish(),
            Err(SseError::NotUtf8),
            "sse_finish_flushes_partial_bom_prefix: trailing partial BOM is flushed and fails UTF-8"
        );
    }
}

#[test]
fn anthropic_stream_content_block_stop_ignored() {
    let entry = anthropic_entry();
    let events = [
        sse_event(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
        ),
        sse_event(
            r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}"#,
        ),
        sse_event(
            r#"{"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "hi"}}"#,
        ),
        sse_event(r#"{"type": "content_block_stop", "index": 0}"#),
        sse_event(
            r#"{"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 1}}"#,
        ),
        sse_event(r#"{"type": "message_stop"}"#),
    ];
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    for event in &events {
        let deltas = stream
            .event(event)
            .expect("anthropic_stream_content_block_stop_ignored: event accepted");
        if event.data.contains("content_block_stop") {
            assert!(
                deltas.is_empty(),
                "anthropic_stream_content_block_stop_ignored: content_block_stop yields no deltas"
            );
        }
    }
    let response = stream.finish().expect("stream finishes");
    assert_eq!(
        response.content,
        vec![text_block("hi")],
        "anthropic_stream_content_block_stop_ignored: text survives content_block_stop"
    );
}

struct KeepAliveServer {
    base_url: String,
    connections: Arc<AtomicUsize>,
    stop: Arc<AtomicBool>,
    thread: Option<std::thread::JoinHandle<()>>,
}

impl KeepAliveServer {
    fn start() -> KeepAliveServer {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind a loopback listener");
        let addr = listener.local_addr().expect("listener address");
        listener
            .set_nonblocking(true)
            .expect("set the listener nonblocking");
        let connections = Arc::new(AtomicUsize::new(0));
        let stop = Arc::new(AtomicBool::new(false));
        let count = Arc::clone(&connections);
        let done = Arc::clone(&stop);
        let thread = std::thread::spawn(move || {
            while !done.load(Ordering::SeqCst) {
                match listener.accept() {
                    Ok((stream, _)) => {
                        let _ = stream.set_nonblocking(false);
                        let _ = stream.set_read_timeout(Some(Duration::from_millis(2000)));
                        count.fetch_add(1, Ordering::SeqCst);
                        let handler_stop = Arc::clone(&done);
                        std::thread::spawn(move || serve_keep_alive(stream, &handler_stop));
                    }
                    Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                        std::thread::sleep(Duration::from_millis(5));
                    }
                    Err(_) => break,
                }
            }
        });
        KeepAliveServer {
            base_url: format!("http://{addr}"),
            connections,
            stop,
            thread: Some(thread),
        }
    }

    fn stop(mut self) {
        self.stop.store(true, Ordering::SeqCst);
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

fn read_request(reader: &mut BufReader<TcpStream>) -> bool {
    let mut line = String::new();
    match reader.read_line(&mut line) {
        Ok(0) | Err(_) => return false,
        Ok(_) => {}
    }
    if !line.ends_with('\n') {
        return false;
    }
    let mut content_length = 0usize;
    loop {
        let mut header = String::new();
        match reader.read_line(&mut header) {
            Ok(0) | Err(_) => return false,
            Ok(_) => {}
        }
        if header == "\r\n" || header == "\n" {
            break;
        }
        if let Some(value) = header
            .split_once(':')
            .filter(|(name, _)| name.eq_ignore_ascii_case("content-length"))
            .map(|(_, value)| value.trim().to_string())
        {
            content_length = value.parse().unwrap_or(0);
        }
    }
    let mut body = vec![0u8; content_length];
    reader.read_exact(&mut body).is_ok()
}

fn serve_keep_alive(stream: TcpStream, stop: &AtomicBool) {
    let Ok(cloned) = stream.try_clone() else {
        return;
    };
    let mut reader = BufReader::new(cloned);
    let mut writer = stream;
    while !stop.load(Ordering::SeqCst) {
        if !read_request(&mut reader) {
            return;
        }
        let response = format!(
            "HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\ncontent-length: {}\r\n\r\n{}",
            OPENAI_SSE.len(),
            OPENAI_SSE
        );
        if writer.write_all(response.as_bytes()).is_err() || writer.flush().is_err() {
            return;
        }
    }
}

#[tokio::test]
async fn openai_compat_client_caches_keep_alive_connection() {
    let server = KeepAliveServer::start();
    let provider = OpenAiCompat::new();
    for _ in 0..2 {
        let req = openai_request(openai_entry(), &server.base_url);
        provider
            .stream(req, CancelSource::new().token())
            .await
            .expect("stream completes");
    }
    let connections = server.connections.load(Ordering::SeqCst);
    server.stop();
    assert_eq!(
        connections, 1,
        "openai_compat_client_caches_keep_alive_connection: two calls share the cached client's connection"
    );
}

#[tokio::test]
async fn openai_compat_replay_thinking_requires_deepseek_format() {
    let mut entry = openai_entry();
    entry.caps.thinking = true;
    entry.compat.thinking_format = Some(ThinkingFormat::Openai);
    let mut req = openai_request(entry, "http://127.0.0.1:1");
    req.effort = Some(Effort::Medium);
    req.messages = vec![
        inbound(2, vec![text_block("q")]),
        assistant(3, vec![thinking_block("secret"), text_block("a")]),
    ];
    let body = sent_body(
        "openai_compat_replay_thinking_requires_deepseek_format",
        req,
    )
    .await;
    let assistant_message = &body["messages"][1];
    assert_eq!(
        assistant_message["content"], "a",
        "openai_compat_replay_thinking_requires_deepseek_format: assistant text kept"
    );
    assert!(
        assistant_message.get("reasoning_content").is_none(),
        "openai_compat_replay_thinking_requires_deepseek_format: non-deepseek format drops reasoning_content"
    );
}

#[tokio::test]
async fn openai_compat_missing_thinking_keeps_replay() {
    let mut entry = openai_entry();
    entry.caps.thinking = true;
    entry.compat.thinking_format = Some(ThinkingFormat::Deepseek);
    let mut req = openai_request(entry, "http://127.0.0.1:1");
    req.effort = Some(Effort::Medium);
    req.tools = vec![read_tool()];
    req.messages = vec![
        inbound(2, vec![text_block("q")]),
        assistant(3, vec![thinking_block("secret"), text_block("a")]),
        assistant(5, vec![text_block("b")]),
    ];
    let body = sent_body("openai_compat_missing_thinking_keeps_replay", req).await;
    assert_eq!(
        body["thinking"],
        json!({"type": "enabled"}),
        "openai_compat_missing_thinking_keeps_replay: thinking stays enabled"
    );
    assert_eq!(
        body["reasoning_effort"],
        json!("high"),
        "openai_compat_missing_thinking_keeps_replay: effort stays high"
    );
    assert_eq!(
        body["messages"][1]["reasoning_content"],
        json!("secret"),
        "openai_compat_missing_thinking_keeps_replay: first assistant replays thinking"
    );
    assert_eq!(
        body["messages"][2]["reasoning_content"],
        json!(""),
        "openai_compat_missing_thinking_keeps_replay: second assistant gets empty reasoning_content"
    );
}

#[tokio::test]
async fn openai_compat_replay_thinking_requires_effort_not_off() {
    let mut entry = openai_entry();
    entry.caps.thinking = true;
    entry.compat.thinking_format = Some(ThinkingFormat::Deepseek);
    let mut req = openai_request(entry, "http://127.0.0.1:1");
    req.effort = Some(Effort::Off);
    req.messages = vec![
        inbound(2, vec![text_block("q")]),
        assistant(3, vec![thinking_block("secret"), text_block("a")]),
    ];
    let body = sent_body("openai_compat_replay_thinking_requires_effort_not_off", req).await;
    assert_eq!(
        body["thinking"],
        json!({"type": "disabled"}),
        "openai_compat_replay_thinking_requires_effort_not_off: effort off disables thinking"
    );
    assert!(
        body["messages"][1].get("reasoning_content").is_none(),
        "openai_compat_replay_thinking_requires_effort_not_off: effort off drops reasoning_content"
    );
}

#[tokio::test]
async fn openai_compat_plan_images_zero_dimension_skipped() {
    for bytes in [png(0, 1), png(1, 0)] {
        let content =
            image_content("openai_compat_plan_images_zero_dimension_skipped", bytes).await;
        assert_eq!(
            content,
            json!(format!("look\n\n{IMAGE_NOT_SENT}")),
            "openai_compat_plan_images_zero_dimension_skipped: zero side becomes a placeholder"
        );
    }
}

#[tokio::test]
async fn openai_compat_plan_images_side_8000_allowed() {
    for bytes in [png(8000, 1), png(1, 8000)] {
        let expected = json!([
            {"type": "text", "text": "look"},
            {
                "type": "image_url",
                "image_url": {
                    "url": format!("data:image/png;base64,{}", base64(&bytes))
                }
            }
        ]);
        let content = image_content("openai_compat_plan_images_side_8000_allowed", bytes).await;
        assert_eq!(
            content, expected,
            "openai_compat_plan_images_side_8000_allowed: side 8000 is sent"
        );
    }
}

#[tokio::test]
async fn openai_compat_plan_images_side_8001_skipped() {
    for bytes in [png(8001, 1), png(1, 8001)] {
        let content = image_content("openai_compat_plan_images_side_8001_skipped", bytes).await;
        assert_eq!(
            content,
            json!(format!("look\n\n{IMAGE_NOT_SENT}")),
            "openai_compat_plan_images_side_8001_skipped: side 8001 becomes a placeholder"
        );
    }
}

#[tokio::test]
async fn openai_compat_assistant_history_text_kept() {
    let mut req = openai_request(openai_entry(), "http://127.0.0.1:1");
    req.messages = vec![
        inbound(2, vec![text_block("q")]),
        assistant(3, vec![text_block("a"), text_block("b")]),
    ];
    let body = sent_body("openai_compat_assistant_history_text_kept", req).await;
    assert_eq!(
        body["messages"],
        json!([
            {"role": "user", "content": "q"},
            {"role": "assistant", "content": "a\n\nb"}
        ]),
        "openai_compat_assistant_history_text_kept: assistant text blocks are kept"
    );
}

#[tokio::test]
async fn openai_compat_assistant_history_image_placeholder_kept() {
    let mut req = openai_request(openai_entry(), "http://127.0.0.1:1");
    req.messages = vec![
        inbound(2, vec![text_block("q")]),
        assistant(3, vec![text_block("a"), image_block("h", 1, "image/png")]),
    ];
    let body = sent_body(
        "openai_compat_assistant_history_image_placeholder_kept",
        req,
    )
    .await;
    assert_eq!(
        body["messages"][1],
        json!({"role": "assistant", "content": format!("a\n\n{IMAGE_NOT_SENT}")}),
        "openai_compat_assistant_history_image_placeholder_kept: assistant image becomes a placeholder"
    );
}

#[tokio::test]
async fn openai_compat_assistant_thinking_guard_follows_replay_thinking() {
    let mut entry = openai_entry();
    entry.caps.thinking = true;
    entry.compat.thinking_format = Some(ThinkingFormat::Openai);
    let mut req = openai_request(entry, "http://127.0.0.1:1");
    req.effort = Some(Effort::Medium);
    req.messages = vec![
        inbound(2, vec![text_block("q")]),
        assistant(3, vec![text_block("a"), thinking_block("secret")]),
    ];
    let body = sent_body(
        "openai_compat_assistant_thinking_guard_follows_replay_thinking",
        req,
    )
    .await;
    assert_eq!(
        body["messages"][1]["content"], "a",
        "openai_compat_assistant_thinking_guard_follows_replay_thinking: assistant text kept"
    );
    assert!(
        body["messages"][1].get("reasoning_content").is_none(),
        "openai_compat_assistant_thinking_guard_follows_replay_thinking: replay off drops thinking"
    );
}

fn nested_array_args(depth: usize) -> String {
    let mut text = "1".to_string();
    for _ in 0..depth {
        text = format!("[{text}]");
    }
    format!("{{\"a\":{text}}}")
}

fn anthropic_array_depth_block(arguments: &str) -> Block {
    let entry = anthropic_entry();
    let delta = json!({
        "type": "content_block_delta",
        "index": 0,
        "delta": {"type": "input_json_delta", "partial_json": arguments}
    });
    let events = [
        sse_event(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
        ),
        sse_event(
            r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use", "id": "toolu_1", "name": "t", "input": {}}}"#,
        ),
        sse_event(&delta.to_string()),
        sse_event(r#"{"type": "content_block_stop", "index": 0}"#),
        sse_event(
            r#"{"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": null}, "usage": {"output_tokens": 0}}"#,
        ),
        sse_event(r#"{"type": "message_stop"}"#),
    ];
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    for event in &events {
        let _ = stream.event(event).expect("event accepted");
    }
    let response = stream.finish().expect("stream finishes");
    response.content.into_iter().next().expect("one block")
}

#[test]
fn anthropic_stream_tool_args_array_depth_limit() {
    let allowed = nested_array_args(99);
    let block = anthropic_array_depth_block(&allowed);
    let Block::ToolCall { args, raw, .. } = block else {
        panic!("anthropic_stream_tool_args_array_depth_limit: expected ToolCall");
    };
    assert_eq!(
        args,
        serde_json::from_str::<Json>(&allowed).expect("parse allowed args"),
        "anthropic_stream_tool_args_array_depth_limit: depth 100 is kept"
    );
    assert_eq!(
        raw, None,
        "anthropic_stream_tool_args_array_depth_limit: allowed args have no raw fallback"
    );

    let rejected = nested_array_args(100);
    let block = anthropic_array_depth_block(&rejected);
    let Block::ToolCall { args, raw, .. } = block else {
        panic!("anthropic_stream_tool_args_array_depth_limit: expected ToolCall");
    };
    assert_eq!(
        args,
        Json::Object(Default::default()),
        "anthropic_stream_tool_args_array_depth_limit: depth 101 falls back to empty args"
    );
    assert_eq!(
        raw,
        Some(rejected),
        "anthropic_stream_tool_args_array_depth_limit: depth 101 keeps raw text"
    );
}

#[test]
fn replay_thinking_last_turn_boundary_index() {
    let mut current = openai_entry();
    current.compat.thinking_replay = Some(ThinkingReplay::LastTurn);
    let messages = vec![
        inbound(1, vec![text_block("q1")]),
        assistant(2, vec![thinking_block("old"), text_block("a1")]),
        inbound(4, vec![text_block("q2")]),
        assistant(5, vec![thinking_block("new"), text_block("a2")]),
    ];
    let got = replay_thinking(messages, "m", &current, &|_| None);
    assert_eq!(
        got,
        vec![
            inbound(1, vec![text_block("q1")]),
            assistant(2, vec![text_block("a1")]),
            inbound(4, vec![text_block("q2")]),
            assistant(5, vec![thinking_block("new"), text_block("a2")]),
        ],
        "replay_thinking_last_turn_boundary_index: only thinking after the last inbound is kept"
    );
}
