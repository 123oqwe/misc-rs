use std::collections::BTreeMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Duration;

use agent_runtime::testkit::delta_sink;
use agent_runtime::{
    BlobRef, Block, CallId, CancelSource, DeltaSink, KeyRef, ModelEntry, ModelMessage,
    ModelRequest, Origin, Provider, SecretError, Secrets, Table, Timeouts,
};
use agent_std::provider::anthropic::Anthropic;
use agent_std::provider::image::{image_info, ImageInfo};
use agent_std::provider::shape::base64;
use agent_std::testkit::{FakeModelServer, FakeTurn};
use serde_json::{json, Value};

const SSE_TEXT: &str = include_str!("data/sse/doc_anthropic_text.sse");

struct TestSecrets;

impl Secrets for TestSecrets {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Ok("sk-ant-test".to_string())
    }
}

fn hex(text: &str) -> Vec<u8> {
    (0..text.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&text[i..i + 2], 16).unwrap())
        .collect()
}

fn base_entry() -> ModelEntry {
    serde_json::from_value(json!({
        "vendor": "anthropic",
        "protocol": "anthropic",
        "id": "claude-opus-5-5",
        "base_url": "http://127.0.0.1:1",
        "key": {"env": "ANTHROPIC_API_KEY"},
        "window": 1000000,
        "price": {
            "input": 4000000,
            "output": 20000000,
            "cache_read": 200000,
            "cache_write": 5000000
        },
        "caps": {"images": true, "parallel_tools": true, "thinking": true},
        "compat": {
            "thinking_replay": "all",
            "overflow_pattern": "(?i)prompt is too long"
        }
    }))
    .expect("parse the model entry")
}

fn read_timeouts() -> Timeouts {
    Timeouts {
        connect_ms: 1000,
        headers_ms: 2000,
        idle_ms: 2000,
    }
}

fn request(entry: ModelEntry, sink: DeltaSink) -> ModelRequest {
    ModelRequest {
        sink,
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

fn image_block(hash: &str, len: u64, media_type: &str) -> Block {
    Block::Image {
        blob: BlobRef {
            hash: hash.to_string(),
            len,
            media_type: media_type.to_string(),
        },
    }
}

fn placeholder() -> Value {
    json!({"type": "text", "text": "[An image was here but could not be sent to this model.]"})
}

fn image_json(bytes: &[u8], media_type: &str) -> Value {
    json!({
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": media_type,
            "data": base64(bytes),
        },
    })
}

async fn sent_body(mut req: ModelRequest) -> Value {
    let server = FakeModelServer::start(vec![FakeTurn::sse(&[SSE_TEXT])])
        .expect("start the fake model server");
    req.entry.base_url = server.base_url();
    req.entry.timeouts = read_timeouts();
    Anthropic::new()
        .stream(req, CancelSource::new().token())
        .await
        .expect("stream completes");
    let got = server.requests();
    assert_eq!(got.len(), 1, "one request reaches the fake server");
    let body = got[0].body.clone();
    server.stop().assert_script_exactly_used();
    body
}

fn png(width: u32, height: u32) -> Vec<u8> {
    let mut bytes = hex("89504e470d0a1a0a0000000d49484452");
    bytes.extend_from_slice(&width.to_be_bytes());
    bytes.extend_from_slice(&height.to_be_bytes());
    bytes
}

async fn sent_single_image(bytes: Vec<u8>) -> Value {
    let mut req = request(base_entry(), delta_sink().0);
    req.messages = vec![ModelMessage::Inbound {
        seq: 2,
        origin: Origin::User,
        content: vec![image_block("h", bytes.len() as u64, "image/png")],
    }];
    req.images = BTreeMap::from([("h".to_string(), Arc::new(bytes))]);
    sent_body(req).await["messages"][0]["content"].clone()
}

#[test]
fn gif_length_boundary() {
    let truncated = hex("474946383961010001");
    let exact = hex("47494638396101000100");
    assert_eq!(
        image_info(&truncated),
        None,
        "gif_length_boundary: 9 bytes is truncated"
    );
    assert_eq!(
        image_info(&exact),
        Some(ImageInfo {
            media_type: "image/gif",
            width: 1,
            height: 1,
        }),
        "gif_length_boundary: exactly 10 bytes is a valid header"
    );
}

#[test]
fn webp_outer_length_boundary_truncated() {
    let truncated = hex("5249464600000000574542505658");
    assert_eq!(
        image_info(&truncated),
        None,
        "webp_outer_length_boundary_truncated: 14 bytes must be rejected safely"
    );
    let sixteen = hex("5249464600000000574542505650382058585858");
    assert_eq!(
        image_info(&sixteen),
        None,
        "webp_outer_length_boundary_truncated: unknown kind at 16 bytes is None"
    );
}

#[test]
fn webp_vp8_longer_than_30_parsed() {
    let bytes = hex("524946467611000057454250565038206a110000d070009d012a90012c0100");
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/webp",
            width: 400,
            height: 300,
        }),
        "webp_vp8_longer_than_30_parsed: length 31 must be accepted"
    );
}

#[test]
fn webp_vp8_wrong_signature_rejected() {
    let bytes = hex("524946467611000057454250565038206a110000d0700000012a90012c0100");
    assert_eq!(
        image_info(&bytes),
        None,
        "webp_vp8_wrong_signature_rejected: wrong frame signature is rejected"
    );
}

#[test]
fn webp_vp8l_longer_than_25_parsed() {
    let bytes = hex("524946465c000000574542505650384c500000002f0600010000");
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/webp",
            width: 7,
            height: 5,
        }),
        "webp_vp8l_longer_than_25_parsed: length 26 must be accepted"
    );
}

#[test]
fn webp_vp8l_wrong_signature_rejected() {
    let bytes = hex("524946465c000000574542505650384c50000000000600010000");
    assert_eq!(
        image_info(&bytes),
        None,
        "webp_vp8l_wrong_signature_rejected: wrong signature byte is rejected"
    );
}

#[test]
fn webp_vp8x_longer_than_30_parsed() {
    let bytes = hex("52494646de15000057454250565038580a00000010000000cf0700db050000");
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/webp",
            width: 2000,
            height: 1500,
        }),
        "webp_vp8x_longer_than_30_parsed: length 31 must be accepted"
    );
}

#[test]
fn webp_vp8x_high_byte_width() {
    let bytes = hex("524946460000000057454250565038580a00000010000000010203000000");
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/webp",
            width: 197_122,
            height: 1,
        }),
        "webp_vp8x_high_byte_width: the third width byte contributes 1<<16"
    );
}

#[test]
fn webp_vp8l_high_bytes_packed() {
    let bytes = hex("5249464600000000574542505650384c000000002f1122330f");
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/webp",
            width: 8722,
            height: 15565,
        }),
        "webp_vp8l_high_bytes_packed: all packed width/height bytes count"
    );
}

#[test]
fn jpeg_marker_not_ff_rejected() {
    let bytes = hex("ffd8c0001108007800a0");
    assert_eq!(
        image_info(&bytes),
        None,
        "jpeg_marker_not_ff_rejected: a marker byte after SOI must be 0xFF"
    );
}

#[test]
fn jpeg_trailing_ff_byte_rejected() {
    let bytes = hex("ffd8ffff");
    assert_eq!(
        image_info(&bytes),
        None,
        "jpeg_trailing_ff_byte_rejected: an all-0xFF tail is truncated"
    );
}

#[test]
fn jpeg_skip_marker_01_allowed() {
    let bytes = hex("ffd8ff01ffc0001108007800a0");
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/jpeg",
            width: 160,
            height: 120,
        }),
        "jpeg_skip_marker_01_allowed: marker 0x01 is skipped without a length"
    );
}

#[test]
fn jpeg_marker_00_rejected() {
    let bytes = hex("ffd8ff000002ffc0001108007800a0");
    assert_eq!(
        image_info(&bytes),
        None,
        "jpeg_marker_00_rejected: marker 0x00 ends parsing with None"
    );
}

#[test]
fn jpeg_marker_d8_rejected() {
    let bytes = hex("ffd8ffd80002ffc0001108007800a0");
    assert_eq!(
        image_info(&bytes),
        None,
        "jpeg_marker_d8_rejected: marker 0xD8 ends parsing with None"
    );
}

#[test]
fn jpeg_marker_d9_rejected() {
    let bytes = hex("ffd8ffd90002ffc0001108007800a0");
    assert_eq!(
        image_info(&bytes),
        None,
        "jpeg_marker_d9_rejected: marker 0xD9 ends parsing with None"
    );
}

#[test]
fn jpeg_truncated_length_field_rejected() {
    assert_eq!(
        image_info(&hex("ffd8ffc0")),
        None,
        "jpeg_truncated_length_field_rejected: missing segment length is truncated"
    );
    assert_eq!(
        image_info(&hex("ffd8ffe00002")),
        None,
        "jpeg_truncated_length_field_rejected: segment body absent is truncated"
    );
}

#[test]
fn jpeg_segment_length_two_followed_by_sof() {
    let bytes = hex("ffd8ffe00002ffc0001108007800a0");
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/jpeg",
            width: 160,
            height: 120,
        }),
        "jpeg_segment_length_two_followed_by_sof: length exactly 2 is allowed"
    );
}

#[test]
fn jpeg_segment_length_one_at_sof_rejected() {
    let bytes = hex("ffd8ffc0000108007800a0");
    assert_eq!(
        image_info(&bytes),
        None,
        "jpeg_segment_length_one_at_sof_rejected: length 1 is invalid"
    );
}

#[test]
fn jpeg_sof_at_exact_end_allowed() {
    let bytes = hex("ffd8ffc0001108007800a0");
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/jpeg",
            width: 160,
            height: 120,
        }),
        "jpeg_sof_at_exact_end_allowed: SOF exactly meets the end of the buffer"
    );
}

#[test]
fn png_high_bytes_width_height() {
    let bytes = png(0x0102_0304, 0x0506_0708);
    assert_eq!(
        image_info(&bytes),
        Some(ImageInfo {
            media_type: "image/png",
            width: 0x0102_0304,
            height: 0x0506_0708,
        }),
        "png_high_bytes_width_height: big-endian width and height keep every byte"
    );
}

#[tokio::test]
async fn plan_images_zero_width_skipped() {
    let bytes = png(0, 1);
    let content = sent_single_image(bytes).await;
    assert_eq!(
        content,
        json!([placeholder()]),
        "plan_images_zero_width_skipped: width 0 becomes a placeholder"
    );
}

#[tokio::test]
async fn plan_images_zero_height_skipped() {
    let bytes = png(1, 0);
    let content = sent_single_image(bytes).await;
    assert_eq!(
        content,
        json!([placeholder()]),
        "plan_images_zero_height_skipped: height 0 becomes a placeholder"
    );
}

#[tokio::test]
async fn plan_images_width_8000_allowed() {
    let bytes = png(8000, 1);
    let content = sent_single_image(bytes.clone()).await;
    assert_eq!(
        content,
        json!([image_json(&bytes, "image/png")]),
        "plan_images_width_8000_allowed: width exactly 8000 is sent"
    );
}

#[tokio::test]
async fn plan_images_height_8000_allowed() {
    let bytes = png(1, 8000);
    let content = sent_single_image(bytes.clone()).await;
    assert_eq!(
        content,
        json!([image_json(&bytes, "image/png")]),
        "plan_images_height_8000_allowed: height exactly 8000 is sent"
    );
}

#[tokio::test]
async fn plan_images_height_8001_skipped() {
    let bytes = png(1, 8001);
    let content = sent_single_image(bytes).await;
    assert_eq!(
        content,
        json!([placeholder()]),
        "plan_images_height_8001_skipped: height 8001 becomes a placeholder"
    );
}

#[tokio::test]
async fn push_block_user_tool_call_skipped() {
    let mut req = request(base_entry(), delta_sink().0);
    req.messages = vec![ModelMessage::Inbound {
        seq: 2,
        origin: Origin::User,
        content: vec![
            Block::Text {
                text: "hi".to_string(),
            },
            Block::ToolCall {
                id: CallId("c1_0".to_string()),
                name: "read".to_string(),
                args: json!({"path": "a.txt"}),
                raw: None,
            },
        ],
    }];
    let body = sent_body(req).await;
    assert_eq!(
        body["messages"][0]["content"],
        json!([{"type": "text", "text": "hi"}]),
        "push_block_user_tool_call_skipped: tool_use in a user message is dropped"
    );
}

#[tokio::test]
async fn push_block_user_thinking_skipped() {
    let mut req = request(base_entry(), delta_sink().0);
    req.messages = vec![ModelMessage::Inbound {
        seq: 2,
        origin: Origin::User,
        content: vec![
            Block::Text {
                text: "hi".to_string(),
            },
            Block::Thinking {
                text: "t".to_string(),
                sig: Some("s".to_string()),
                provider: "m".to_string(),
            },
        ],
    }];
    let body = sent_body(req).await;
    assert_eq!(
        body["messages"][0]["content"],
        json!([{"type": "text", "text": "hi"}]),
        "push_block_user_thinking_skipped: thinking in a user message is dropped"
    );
}

#[tokio::test]
async fn push_block_redacted_thinking_opaque_kept() {
    let mut req = request(base_entry(), delta_sink().0);
    req.messages = vec![ModelMessage::Assistant {
        seq: 3,
        content: vec![
            Block::Opaque {
                provider: "m".to_string(),
                data: json!({"type": "redacted_thinking", "data": "x"}),
            },
            Block::Text {
                text: "a".to_string(),
            },
        ],
    }];
    let body = sent_body(req).await;
    assert_eq!(
        body["messages"][0]["content"],
        json!([
            {"type": "redacted_thinking", "data": "x"},
            {"type": "text", "text": "a"}
        ]),
        "push_block_redacted_thinking_opaque_kept: redacted_thinking in an assistant message is kept"
    );
}

#[tokio::test]
async fn push_block_non_redacted_opaque_skipped() {
    let mut req = request(base_entry(), delta_sink().0);
    req.messages = vec![ModelMessage::Assistant {
        seq: 3,
        content: vec![
            Block::Opaque {
                provider: "m".to_string(),
                data: json!({"type": "other", "data": "x"}),
            },
            Block::Text {
                text: "a".to_string(),
            },
        ],
    }];
    let body = sent_body(req).await;
    assert_eq!(
        body["messages"][0]["content"],
        json!([{"type": "text", "text": "a"}]),
        "push_block_non_redacted_opaque_skipped: non-redacted opaque blocks are dropped"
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
            SSE_TEXT.len(),
            SSE_TEXT
        );
        if writer.write_all(response.as_bytes()).is_err() || writer.flush().is_err() {
            return;
        }
    }
}

#[tokio::test]
async fn anthropic_client_reuses_cached_connection() {
    let server = KeepAliveServer::start();
    let provider = Anthropic::new();
    for _ in 0..2 {
        let mut req = request(base_entry(), delta_sink().0);
        req.entry.base_url = server.base_url.clone();
        req.entry.timeouts = read_timeouts();
        provider
            .stream(req, CancelSource::new().token())
            .await
            .expect("stream completes");
    }
    let connections = server.connections.load(Ordering::SeqCst);
    server.stop();
    assert_eq!(
        connections, 1,
        "anthropic_client_reuses_cached_connection: two calls share the cached client's connection"
    );
}
