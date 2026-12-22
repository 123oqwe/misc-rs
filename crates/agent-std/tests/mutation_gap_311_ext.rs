use std::future::Future;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use async_trait::async_trait;
use serde_json::json;
use tokio::sync::mpsc;
use tokio::sync::mpsc::error::TryRecvError;
use tokio::time::timeout;

use agent_runtime::testkit::{assemble_ctx, hook_ctx, MemEnv, MemStore};
use agent_runtime::{
    Access, BlobRead, Blobs, Block, CallId, CallInfo, CallView, CancelToken, Concurrency, DirEntry,
    EffectClass, Env, EnvError, ExecCommand, ExecSpec, ExecStatus, Extension, FileMeta, Json,
    OutputSink, OutputStream, PathAccess, SessionId, Source, State, Store, Table, ToolOutcome,
    Verdict,
};
use agent_std::config::mcp::McpServer;
use agent_std::config::profiles::{self, Profile};
use agent_std::config::skills::Skill;
use agent_std::ext::instructions::Instructions;
use agent_std::ext::mcp::frame::{
    meta, Closed, Connection, Generation, Response, MAX_LINE_BYTES, MODERN_VERSION,
};
use agent_std::ext::mcp::handshake::{
    handshake, list_tools, start, LiveServers, ToolDef, MAX_LIST_PAGES,
};
use agent_std::ext::mcp::tool::outcome;
use agent_std::ext::mcp::Mcp;
use agent_std::ext::permissions::{evaluate, Permissions};
use agent_std::ext::skills::Skills;

const WAIT: Duration = Duration::from_secs(2);
const LARGE_WAIT: Duration = Duration::from_secs(3);

fn within_blocking<T: Send + 'static>(
    name: &'static str,
    f: impl FnOnce() -> T + Send + 'static,
) -> T {
    let (tx, rx) = std::sync::mpsc::channel();
    std::thread::spawn(move || {
        let _ = tx.send(f());
    });
    rx.recv_timeout(WAIT)
        .unwrap_or_else(|_| panic!("{name}: did not finish within 2 seconds"))
}

fn within_async<F, Fut, T>(name: &'static str, f: F) -> T
where
    F: FnOnce() -> Fut + Send + 'static,
    Fut: Future<Output = T> + 'static,
    T: Send + 'static,
{
    within_blocking(name, move || {
        let rt = tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .expect("test runtime");
        rt.block_on(f())
    })
}

async fn decode_image_async(data: String) -> Result<Vec<u8>, String> {
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let session = SessionId("s".to_string());
    store.create(&session).await.expect("create session");
    let blobs = Blobs::new(store.clone(), session.clone());
    let out = outcome(
        Response::Result(json!({
            "content": [{"type": "image", "data": data, "mimeType": "image/png"}]
        })),
        &blobs,
    )
    .await;
    match out {
        ToolOutcome::Ok { content, .. } => match content.into_iter().next() {
            Some(Block::Image { blob }) => match store
                .get_blob(&session, &blob, None)
                .await
                .expect("read stored blob")
            {
                BlobRead::Bytes(bytes) => Ok(bytes),
                other => Err(format!("unexpected blob read {other:?}")),
            },
            Some(Block::Text { text }) => Err(text),
            other => Err(format!("unexpected block {other:?}")),
        },
        ToolOutcome::Error { content } => Err(format!("unexpected error outcome {content:?}")),
        other => Err(format!("unexpected outcome {other:?}")),
    }
}

fn decode_image(name: &'static str, data: &str) -> Result<Vec<u8>, String> {
    let data = data.to_string();
    within_async(name, move || async move { decode_image_async(data).await })
}

fn expect_bytes(name: &'static str, data: &str, expected: &[u8]) {
    match decode_image(name, data) {
        Ok(bytes) => assert_eq!(
            bytes, expected,
            "{name}: base64 input {data:?} must decode to {expected:?}"
        ),
        Err(reason) => panic!("{name}: base64 input {data:?} must decode, got {reason}"),
    }
}

fn expect_invalid(name: &'static str, data: &str) {
    assert_eq!(
        decode_image(name, data),
        Err("[image content: invalid base64 data]".to_string()),
        "{name}: base64 input {data:?} must be rejected"
    );
}

fn connect() -> (Arc<Connection>, mpsc::Receiver<Vec<u8>>, OutputSink) {
    let (tx, rx) = mpsc::channel::<Vec<u8>>(64);
    let (sink, out) = OutputSink::channel(64);
    (Arc::new(Connection::new(tx, out)), rx, sink)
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

fn path(value: &str, access: Access) -> PathAccess {
    PathAccess {
        path: value.to_string(),
        access,
    }
}

fn call(name: &str, effect: EffectClass, paths: Vec<PathAccess>) -> CallView {
    CallView {
        call: CallId("c1".to_string()),
        name: name.to_string(),
        args: json!({}),
        info: CallInfo {
            concurrency: Concurrency::Shared,
            effect,
            paths,
            summary: String::new(),
        },
    }
}

fn profile_table(name: &str, profile: Profile) -> Table<Profile> {
    let mut table = Table::new();
    table
        .add(
            name,
            profile,
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
    table
}

fn allow(reason: &str) -> Verdict {
    Verdict::Allow {
        reason: reason.to_string(),
    }
}

fn deny(reason: &str) -> Verdict {
    Verdict::Deny {
        reason: reason.to_string(),
    }
}

#[tokio::test]
async fn instructions_name() {
    let name = "instructions_name";
    let ext = Instructions::new(None);
    assert_eq!(ext.name(), "instructions", "{name}: extension name");
}

#[tokio::test]
async fn instructions_exact_cap_not_truncated() {
    let name = "instructions_exact_cap_not_truncated";
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.md", vec![b'a'; 32_768]);
    let ext = Instructions::new(None);
    let assembly = ext
        .assemble(&assemble_ctx(Arc::new(env), Json::Null, Vec::new()))
        .await
        .expect("assemble");
    let expected = format!("# Instructions from AGENTS.md\n\n{}", "a".repeat(32_768));
    assert_eq!(
        assembly.prompt.as_deref(),
        Some(expected.as_str()),
        "{name}: a file of exactly 32768 bytes must not be truncated"
    );
    assert!(assembly.tools.is_empty(), "{name}: tools must be empty");
    assert!(!assembly.redacts, "{name}: redacts must be false");
}

#[tokio::test]
async fn instructions_exact_cap_with_full_read_not_truncated() {
    let name = "instructions_exact_cap_with_full_read_not_truncated";
    let env = MemEnv::new(PathBuf::from("/work"));
    let mut bytes = vec![b'a'; 32_768];
    bytes.push(b'\n');
    env.insert_file("AGENTS.md", bytes);
    let ext = Instructions::new(None);
    let assembly = ext
        .assemble(&assemble_ctx(Arc::new(env), Json::Null, Vec::new()))
        .await
        .expect("assemble");
    let expected = format!(
        "# Instructions from AGENTS.md\n\n{}\n\n[instructions truncated at 32768 bytes]",
        "a".repeat(32_768)
    );
    assert_eq!(
        assembly.prompt.as_deref(),
        Some(expected.as_str()),
        "{name}: full read at exact cap keeps the body intact"
    );
    assert!(assembly.tools.is_empty(), "{name}: tools must be empty");
    assert!(!assembly.redacts, "{name}: redacts must be false");
}

#[test]
fn instructions_char_boundary_fallback_terminates() {
    let name = "instructions_char_boundary_fallback_terminates";
    let prompt = within_async(name, || async move {
        let env = MemEnv::new(PathBuf::from("/work"));
        let mut text = "a".repeat(32_767);
        text.push('é');
        text.push('b');
        env.insert_file("AGENTS.md", text.into_bytes());
        let ext = Instructions::new(None);
        ext.assemble(&assemble_ctx(Arc::new(env), Json::Null, Vec::new()))
            .await
            .expect("assemble")
            .prompt
    });
    let expected = format!(
        "# Instructions from AGENTS.md\n\n{}\n\n[instructions truncated at 32768 bytes]",
        "a".repeat(32_767)
    );
    assert_eq!(
        prompt.as_deref(),
        Some(expected.as_str()),
        "{name}: truncation must back off to the previous UTF-8 boundary"
    );
}

#[tokio::test]
async fn instructions_invalid_utf8_skipped_to_claude() {
    let name = "instructions_invalid_utf8_skipped_to_claude";
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.md", b"abc\xff".to_vec());
    env.insert_file("CLAUDE.md", b"ok".to_vec());
    let ext = Instructions::new(None);
    let assembly = ext
        .assemble(&assemble_ctx(Arc::new(env), Json::Null, Vec::new()))
        .await
        .expect("assemble");
    assert_eq!(
        assembly.prompt.as_deref(),
        Some("# Instructions from AGENTS.md\n\nok"),
        "{name}: a short file with invalid UTF-8 must be skipped"
    );
}

#[tokio::test]
async fn instructions_incomplete_utf8_without_full_read_skipped() {
    let name = "instructions_incomplete_utf8_without_full_read_skipped";
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.md", b"abc\xc3".to_vec());
    env.insert_file("CLAUDE.md", b"ok".to_vec());
    let ext = Instructions::new(None);
    let assembly = ext
        .assemble(&assemble_ctx(Arc::new(env), Json::Null, Vec::new()))
        .await
        .expect("assemble");
    assert_eq!(
        assembly.prompt.as_deref(),
        Some("# Instructions from AGENTS.md\n\nok"),
        "{name}: incomplete UTF-8 in an unread-full file must be skipped"
    );
}

#[test]
fn permissions_name() {
    let name = "permissions_name";
    let ext = Permissions::new(Table::new());
    assert_eq!(ext.name(), "permissions", "{name}: extension name");
}

#[tokio::test]
async fn permissions_root_path_normalized_to_dot() {
    let name = "permissions_root_path_normalized_to_dot";
    let root = std::env::temp_dir().join("oa-mutation-gap-311-root");
    let profile = profiles::parse(
        "default = \"deny\"\n[[rule]]\ntools = [\"write\"]\npaths = [\"src/**\"]\nverdict = \"allow\"\n",
    )
    .unwrap();
    let perms = Permissions::new(profile_table("n", profile));
    let env: Arc<dyn Env> = Arc::new(MemEnv::new(root.clone()));
    let mut state = State::new();
    state.names.profile = "n".to_string();
    let ctx = hook_ctx(state, env);
    let at_root = root.to_str().expect("root path is utf8").to_string();
    let view = call(
        "write",
        EffectClass::LocalWrite,
        vec![path(&at_root, Access::Write)],
    );
    assert_eq!(
        perms.before_tool(&ctx, &view).await.unwrap(),
        deny("profile default denies this call (path .)"),
        "{name}: the session root itself must display as ."
    );
}

#[test]
fn permissions_equal_strictness_keeps_first_path() {
    let name = "permissions_equal_strictness_keeps_first_path";
    let profile = profiles::parse(
        "default = \"ask\"\nask = \"suspend\"\n\n[[rule]]\ntools = [\"*\"]\npaths = [\"a/**\", \"b/**\"]\nverdict = \"deny\"\n",
    )
    .unwrap();
    let view = call(
        "read",
        EffectClass::ReadOnly,
        vec![path("a/x", Access::Read), path("b/y", Access::Read)],
    );
    assert_eq!(
        evaluate(&profile, &view),
        deny("profile rule 1 denies this call (path a/x)"),
        "{name}: equal strictness must keep the first path"
    );
}

#[test]
fn permissions_equal_strictness_keeps_first_rule() {
    let name = "permissions_equal_strictness_keeps_first_rule";
    let profile = profiles::parse(
        "default = \"ask\"\nask = \"suspend\"\n\n[[rule]]\ntools = [\"*\"]\nverdict = \"allow\"\n\n[[rule]]\ntools = [\"*\"]\nverdict = \"allow\"\n",
    )
    .unwrap();
    assert_eq!(
        evaluate(&profile, &call("bash", EffectClass::Exec, Vec::new())),
        allow("profile rule 1 allows this call"),
        "{name}: equal strictness must keep the first rule"
    );
}

#[tokio::test]
async fn mcp_name() {
    let name = "mcp_name";
    let ext = Mcp::new(Table::<McpServer>::new());
    assert_eq!(ext.name(), "mcp", "{name}: extension name");
}

#[tokio::test]
async fn skills_assembly_fields() {
    let name = "skills_assembly_fields";
    let mut table = Table::new();
    table
        .add(
            "skill",
            Skill {
                name: "skill".to_string(),
                description: "Does things.".to_string(),
                path: "/h/skills/skill/SKILL.md".to_string(),
            },
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
    let ext = Skills::new(table);
    let env = MemEnv::new(PathBuf::from("/work"));
    let assembly = ext
        .assemble(&assemble_ctx(Arc::new(env), Json::Null, Vec::new()))
        .await
        .expect("assemble");
    assert!(
        assembly
            .prompt
            .as_deref()
            .unwrap_or("")
            .contains("- skill: Does things."),
        "{name}: skill line is present"
    );
    assert!(assembly.tools.is_empty(), "{name}: tools must be empty");
    assert!(!assembly.redacts, "{name}: redacts must be false");
}

#[tokio::test]
async fn frame_request_ids_increment_from_one() {
    let name = "frame_request_ids_increment_from_one";
    let (conn, mut rx, _sink) = connect();
    let p1 = timeout(WAIT, conn.send_request("a", json!({})))
        .await
        .expect("frame_request_ids_increment_from_one: first send_request must finish")
        .expect("first request");
    let p2 = timeout(WAIT, conn.send_request("b", json!({})))
        .await
        .expect("frame_request_ids_increment_from_one: second send_request must finish")
        .expect("second request");
    let line1 = timeout(WAIT, rx.recv())
        .await
        .expect("frame_request_ids_increment_from_one: first line must be written")
        .expect("line1");
    let line2 = timeout(WAIT, rx.recv())
        .await
        .expect("frame_request_ids_increment_from_one: second line must be written")
        .expect("line2");
    assert_eq!(p1.id, 1, "{name}: first request id must be 1");
    assert_eq!(p2.id, 2, "{name}: second request id must be 2");
    assert_eq!(parse_line(&line1)["id"], json!(1), "{name}: first line id");
    assert_eq!(parse_line(&line2)["id"], json!(2), "{name}: second line id");
}

#[tokio::test]
async fn frame_notify_writes_line() {
    let name = "frame_notify_writes_line";
    let (conn, mut rx, _sink) = connect();
    timeout(WAIT, conn.notify("notifications/initialized", None))
        .await
        .expect("frame_notify_writes_line: notify must finish")
        .expect("notify");
    let line = timeout(WAIT, rx.recv())
        .await
        .expect("frame_notify_writes_line: notify must write a line")
        .expect("line");
    assert_eq!(
        parse_line(&line),
        json!({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        "{name}: notification shape"
    );
}

#[tokio::test]
async fn frame_pending_len_tracks_requests() {
    let name = "frame_pending_len_tracks_requests";
    let (conn, _rx, sink) = connect();
    let p = timeout(WAIT, conn.send_request("a", json!({})))
        .await
        .expect("frame_pending_len_tracks_requests: send_request must finish")
        .expect("request");
    assert_eq!(conn.pending_len(), 1, "{name}: one request is pending");
    send(&sink, json!({"jsonrpc": "2.0", "id": 1, "result": {}})).await;
    let _ = timeout(WAIT, p.response())
        .await
        .expect("frame_pending_len_tracks_requests: response must resolve")
        .expect("response");
    assert_eq!(conn.pending_len(), 0, "{name}: no request is pending");
}

#[tokio::test]
async fn frame_dispatch_resolves_pending() {
    let name = "frame_dispatch_resolves_pending";
    let (conn, _rx, sink) = connect();
    let p = timeout(WAIT, conn.send_request("a", json!({})))
        .await
        .expect("frame_dispatch_resolves_pending: send_request must finish")
        .expect("request");
    send(
        &sink,
        json!({"jsonrpc": "2.0", "id": 1, "result": {"ok": true}}),
    )
    .await;
    let response = timeout(WAIT, p.response())
        .await
        .expect("frame_dispatch_resolves_pending: response must resolve")
        .expect("response");
    assert_eq!(
        response,
        Response::Result(json!({"ok": true})),
        "{name}: result must route to its pending request"
    );
    assert_eq!(conn.closed(), None, "{name}: connection stays open");
}

#[tokio::test]
async fn frame_server_request_gets_method_not_found() {
    let name = "frame_server_request_gets_method_not_found";
    let (conn, mut rx, sink) = connect();
    send(
        &sink,
        json!({"jsonrpc": "2.0", "id": 7, "method": "ping", "params": {}}),
    )
    .await;
    let reply = timeout(WAIT, rx.recv())
        .await
        .expect("frame_server_request_gets_method_not_found: server request must get a reply")
        .expect("reply");
    assert_eq!(
        parse_line(&reply),
        json!({
            "jsonrpc": "2.0",
            "id": 7,
            "error": {"code": -32601, "message": "Method not found"},
        }),
        "{name}: unknown server request must be rejected"
    );
    assert_eq!(conn.closed(), None, "{name}: connection stays open");
}

#[tokio::test]
async fn frame_close_records_reason_and_fails_pending() {
    let name = "frame_close_records_reason_and_fails_pending";
    let (conn, _rx, sink) = connect();
    let p = timeout(WAIT, conn.send_request("a", json!({})))
        .await
        .expect("frame_close_records_reason_and_fails_pending: send_request must finish")
        .expect("request");
    drop(sink);
    let closed = timeout(WAIT, p.response())
        .await
        .expect("frame_close_records_reason_and_fails_pending: pending must fail fast")
        .expect_err("closed");
    assert_eq!(
        closed.reason, "server exited",
        "{name}: reason must be server exited"
    );
    assert_eq!(conn.closed(), Some(closed.clone()), "{name}: closed reason");
    let notify_err = timeout(WAIT, conn.notify("x", None))
        .await
        .expect("frame_close_records_reason_and_fails_pending: notify must fail fast")
        .unwrap_err();
    assert_eq!(notify_err, closed, "{name}: notify reports closed");
}

#[tokio::test]
async fn frame_line_exact_max_size_allowed() {
    let name = "frame_line_exact_max_size_allowed";
    let prefix = br#"{"jsonrpc":"2.0","id":1,"result":{"s":""#;
    let suffix = br#""}}"#;
    let pad_len = MAX_LINE_BYTES - prefix.len() - suffix.len();
    let body = "a".repeat(pad_len);
    let mut line = Vec::with_capacity(MAX_LINE_BYTES + 1);
    line.extend_from_slice(prefix);
    line.extend(std::iter::repeat_n(b'a', pad_len));
    line.extend_from_slice(suffix);
    assert_eq!(line.len(), MAX_LINE_BYTES, "{name}: test line length");
    line.push(b'\n');
    let (conn, _rx, sink) = connect();
    let p = timeout(WAIT, conn.send_request("a", json!({})))
        .await
        .expect("frame_line_exact_max_size_allowed: send_request must finish")
        .expect("request");
    sink.output(OutputStream::Stdout, line).await;
    let response = timeout(LARGE_WAIT, p.response())
        .await
        .expect("frame_line_exact_max_size_allowed: exact max line must resolve")
        .expect("response");
    assert_eq!(
        response,
        Response::Result(json!({"s": body})),
        "{name}: a line of exactly 16777216 bytes must be accepted"
    );
    assert_eq!(conn.closed(), None, "{name}: connection stays open");
}

#[tokio::test]
async fn frame_unterminated_buffer_exact_max_stays_open() {
    let name = "frame_unterminated_buffer_exact_max_stays_open";
    let prefix = br#"{"jsonrpc":"2.0","id":1,"result":{"s":""#;
    let suffix = br#""}}"#;
    let pad_len = MAX_LINE_BYTES - prefix.len() - suffix.len();
    let body = "a".repeat(pad_len);
    let mut line = Vec::with_capacity(MAX_LINE_BYTES + 1);
    line.extend_from_slice(prefix);
    line.extend(std::iter::repeat_n(b'a', pad_len));
    line.extend_from_slice(suffix);
    assert_eq!(line.len(), MAX_LINE_BYTES, "{name}: test line length");
    let (conn, _rx, sink) = connect();
    let p = timeout(WAIT, conn.send_request("a", json!({})))
        .await
        .expect("frame_unterminated_buffer_exact_max_stays_open: send_request must finish")
        .expect("request");
    sink.output(OutputStream::Stdout, line).await;
    sink.output(OutputStream::Stdout, b"\n".to_vec()).await;
    let response = timeout(LARGE_WAIT, p.response())
        .await
        .expect("frame_unterminated_buffer_exact_max_stays_open: exact max buffer must stay open")
        .expect("response");
    assert_eq!(
        response,
        Response::Result(json!({"s": body})),
        "{name}: an unterminated buffer of exactly 16777216 bytes must not close"
    );
    assert_eq!(conn.closed(), None, "{name}: connection stays open");
}

#[tokio::test]
async fn frame_oversized_unterminated_buffer_closes() {
    let name = "frame_oversized_unterminated_buffer_closes";
    let (conn, _rx, sink) = connect();
    let p = timeout(WAIT, conn.send_request("a", json!({})))
        .await
        .expect("frame_oversized_unterminated_buffer_closes: send_request must finish")
        .expect("request");
    sink.output(OutputStream::Stdout, vec![b'a'; MAX_LINE_BYTES + 1])
        .await;
    let closed = timeout(WAIT, p.response())
        .await
        .expect("frame_oversized_unterminated_buffer_closes: connection must close fast")
        .expect_err("closed");
    assert_eq!(
        closed,
        Closed {
            reason: "message from server is larger than 16777216 bytes".to_string(),
        },
        "{name}: oversized unterminated buffer must close"
    );
}

#[tokio::test]
async fn frame_scanned_offset_across_chunks() {
    let name = "frame_scanned_offset_across_chunks";
    let line = line_bytes(json!({"jsonrpc": "2.0", "id": 1, "result": {"ok": true}}));
    let split = 7;
    let (conn, _rx, sink) = connect();
    let p = timeout(WAIT, conn.send_request("a", json!({})))
        .await
        .expect("frame_scanned_offset_across_chunks: send_request must finish")
        .expect("request");
    sink.output(OutputStream::Stdout, line[..split].to_vec())
        .await;
    sink.output(OutputStream::Stdout, line[split..].to_vec())
        .await;
    let response = timeout(WAIT, p.response())
        .await
        .expect("frame_scanned_offset_across_chunks: response must resolve")
        .expect("response");
    assert_eq!(
        response,
        Response::Result(json!({"ok": true})),
        "{name}: newline offset must account for already scanned bytes"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn frame_chunked_scan_stays_linear() {
    let name = "frame_chunked_scan_stays_linear";
    let prefix = br#"{"jsonrpc":"2.0","id":1,"result":{"s":""#;
    let suffix = br#""}}"#;
    let body = "a".repeat(8_000_000);
    let mut line = Vec::with_capacity(body.len() + prefix.len() + suffix.len() + 1);
    line.extend_from_slice(prefix);
    line.extend_from_slice(body.as_bytes());
    line.extend_from_slice(suffix);
    line.push(b'\n');
    let (conn, _rx, sink) = connect();
    let work = async move {
        let p = conn.send_request("a", json!({})).await.unwrap();
        for chunk in line.chunks(2048) {
            sink.output(OutputStream::Stdout, chunk.to_vec()).await;
        }
        p.response().await
    };
    let response = timeout(LARGE_WAIT, work)
        .await
        .expect("frame_chunked_scan_stays_linear: chunked reading must finish within 3 seconds")
        .expect("response");
    assert_eq!(
        response,
        Response::Result(json!({"s": body})),
        "{name}: large chunked line must decode"
    );
}

#[derive(Default)]
struct FakeMcpState {
    received: Vec<Json>,
    stdin_closed: usize,
    returned: usize,
    cancelled: usize,
}

struct FakeMcpEnv {
    stay: bool,
    state: Mutex<FakeMcpState>,
}

impl FakeMcpEnv {
    fn new(stay: bool) -> FakeMcpEnv {
        FakeMcpEnv {
            stay,
            state: Mutex::new(FakeMcpState::default()),
        }
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, FakeMcpState> {
        self.state.lock().unwrap_or_else(|e| e.into_inner())
    }

    fn record(&self, message: Json) {
        self.lock().received.push(message);
    }

    fn received(&self) -> Vec<Json> {
        self.lock().received.clone()
    }

    fn stdin_closed(&self) -> usize {
        self.lock().stdin_closed
    }

    fn returned(&self) -> usize {
        self.lock().returned
    }

    fn cancelled(&self) -> usize {
        self.lock().cancelled
    }

    async fn answer(&self, message: &Json, out: &OutputSink) {
        let method = message.get("method").and_then(Json::as_str).unwrap_or("");
        let id = message.get("id").cloned().unwrap_or(Json::Null);
        match method {
            "server/discover" => {
                send(
                    out,
                    json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "result": {
                            "resultType": "complete",
                            "supportedVersions": [MODERN_VERSION],
                        },
                    }),
                )
                .await;
            }
            "tools/list" => {
                send(
                    out,
                    json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "result": {"tools": [{"name": "tool"}]},
                    }),
                )
                .await;
            }
            _ => {}
        }
    }
}

#[async_trait]
impl Env for FakeMcpEnv {
    fn root(&self) -> &Path {
        Path::new("/w")
    }

    fn resolve(&self, path: &str, _access: Access) -> Result<PathBuf, EnvError> {
        Err(EnvError::NotFound {
            path: path.to_string(),
        })
    }

    async fn exec(
        &self,
        spec: ExecSpec,
        out: OutputSink,
        cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError> {
        match &spec.command {
            ExecCommand::Program { .. } => {}
            ExecCommand::Shell { command } => {
                panic!("FakeMcpEnv only runs programs, got shell {command}")
            }
        }
        let mut stdin = spec.stdin.expect("FakeMcpEnv needs stdin");
        let mut buf: Vec<u8> = Vec::new();
        loop {
            match stdin.recv().await {
                Some(chunk) => {
                    buf.extend_from_slice(&chunk);
                    while let Some(pos) = buf.iter().position(|&b| b == b'\n') {
                        let mut line: Vec<u8> = buf.drain(..=pos).collect();
                        line.pop();
                        let message: Json =
                            serde_json::from_slice(&line).expect("valid request line");
                        self.record(message.clone());
                        self.answer(&message, &out).await;
                    }
                }
                None => {
                    self.lock().stdin_closed += 1;
                    break;
                }
            }
        }
        if self.stay {
            cancel.cancelled().await;
            self.lock().cancelled += 1;
        }
        self.lock().returned += 1;
        Ok(ExecStatus {
            code: if self.stay { None } else { Some(0) },
            timed_out: false,
            cancelled: self.stay,
            output: Default::default(),
        })
    }

    async fn read(
        &self,
        path: &Path,
        _range: Option<std::ops::Range<u64>>,
    ) -> Result<Vec<u8>, EnvError> {
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    async fn write(&self, path: &Path, _bytes: &[u8]) -> Result<(), EnvError> {
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError> {
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError> {
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }
}

fn server_table() -> Table<McpServer> {
    let mut table = Table::new();
    table
        .add(
            "srv",
            McpServer {
                command: "srv".to_string(),
                args: Vec::new(),
                env: Vec::new(),
            },
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
    table
}

#[tokio::test]
async fn mcp_assemble_builds_tools_from_servers() {
    let name = "mcp_assemble_builds_tools_from_servers";
    let env = Arc::new(FakeMcpEnv::new(false));
    let env_dyn: Arc<dyn Env> = env.clone();
    let ext = Mcp::new(server_table());
    let ctx = assemble_ctx(env_dyn, Json::Null, Vec::new());
    let assembly = timeout(WAIT, ext.assemble(&ctx))
        .await
        .expect("mcp_assemble_builds_tools_from_servers: assemble must finish")
        .expect("assemble");
    let names: Vec<String> = assembly.tools.iter().map(|tool| tool.spec().name).collect();
    assert_eq!(
        names,
        vec!["srv__tool".to_string()],
        "{name}: configured server tools must be assembled"
    );
    assert_eq!(assembly.prompt, None, "{name}: prompt is None");
    assert!(!assembly.redacts, "{name}: redacts is false");
    assert!(!env.received().is_empty(), "{name}: server was started");
}

#[tokio::test(start_paused = true)]
async fn handshake_server_close_shuts_down_process() {
    let name = "handshake_server_close_shuts_down_process";
    let env = Arc::new(FakeMcpEnv::new(true));
    let env_dyn: Arc<dyn Env> = env.clone();
    let server = start(
        "srv",
        &McpServer {
            command: "srv".to_string(),
            args: Vec::new(),
            env: Vec::new(),
        },
        &env_dyn,
        &LiveServers::new(),
    )
    .await
    .expect("start server");
    assert!(server.process.is_some(), "{name}: process is attached");
    timeout(Duration::from_secs(5), server.close())
        .await
        .expect("handshake_server_close_shuts_down_process: close must finish");
    for _ in 0..200 {
        if env.cancelled() == 1 && env.returned() == 1 {
            break;
        }
        tokio::task::yield_now().await;
    }
    assert_eq!(
        env.cancelled(),
        1,
        "{name}: close must cancel the process after the shutdown wait"
    );
    assert_eq!(env.stdin_closed(), 1, "{name}: close must close stdin");
    assert_eq!(env.returned(), 1, "{name}: process must return");
}

#[tokio::test(start_paused = true)]
async fn handshake_process_close_shuts_down_process() {
    let name = "handshake_process_close_shuts_down_process";
    let env = Arc::new(FakeMcpEnv::new(true));
    let env_dyn: Arc<dyn Env> = env.clone();
    let mut server = start(
        "srv",
        &McpServer {
            command: "srv".to_string(),
            args: Vec::new(),
            env: Vec::new(),
        },
        &env_dyn,
        &LiveServers::new(),
    )
    .await
    .expect("start server");
    let process = server.process.take().expect("process is attached");
    timeout(Duration::from_secs(5), process.close())
        .await
        .expect("handshake_process_close_shuts_down_process: close must finish");
    for _ in 0..200 {
        if env.cancelled() == 1 && env.returned() == 1 {
            break;
        }
        tokio::task::yield_now().await;
    }
    assert_eq!(
        env.cancelled(),
        1,
        "{name}: close must cancel the process after the shutdown wait"
    );
    assert_eq!(env.stdin_closed(), 1, "{name}: close must close stdin");
    assert_eq!(env.returned(), 1, "{name}: process must return");
}

#[tokio::test]
async fn handshake_modern_error_codes_do_not_fall_back() {
    let name = "handshake_modern_error_codes_do_not_fall_back";
    for code in [-32_020_i64, -32_021, -32_022] {
        let (conn, mut rx, sink) = connect();
        let task = tokio::spawn({
            let conn = conn.clone();
            async move { handshake(&conn).await }
        });
        let first = timeout(WAIT, rx.recv())
            .await
            .expect("handshake_modern_error_codes_do_not_fall_back: discover must be sent")
            .expect("discover line");
        assert_eq!(
            parse_line(&first)["method"],
            json!("server/discover"),
            "{name}: first request is server/discover for {code}"
        );
        send(
            &sink,
            json!({"jsonrpc": "2.0", "id": 1, "error": {"code": code, "message": "m"}}),
        )
        .await;
        let result = timeout(WAIT, task)
            .await
            .unwrap_or_else(|_| panic!("{name}: handshake must not fall back for {code}"))
            .expect("join");
        assert_eq!(
            result,
            Err(format!("server/discover failed: mcp error {code}: m")),
            "{name}: modern error code {code} must fail the handshake"
        );
        assert_eq!(
            rx.try_recv(),
            Err(TryRecvError::Empty),
            "{name}: no initialize must be sent for {code}"
        );
    }
}

#[tokio::test]
async fn handshake_legacy_accepts_version_and_notifies() {
    let name = "handshake_legacy_accepts_version_and_notifies";
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move { handshake(&conn).await }
    });
    let discover = timeout(WAIT, rx.recv())
        .await
        .expect("handshake_legacy_accepts_version_and_notifies: discover must be sent")
        .expect("discover line");
    assert_eq!(
        parse_line(&discover)["method"],
        json!("server/discover"),
        "{name}: discover method"
    );
    send(
        &sink,
        json!({"jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "no"}}),
    )
    .await;
    let initialize = timeout(WAIT, rx.recv())
        .await
        .expect("handshake_legacy_accepts_version_and_notifies: initialize must be sent")
        .expect("initialize line");
    assert_eq!(
        parse_line(&initialize)["method"],
        json!("initialize"),
        "{name}: initialize method"
    );
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 2,
            "result": {"protocolVersion": "2025-11-25"},
        }),
    )
    .await;
    let initialized = timeout(WAIT, rx.recv())
        .await
        .expect(
            "handshake_legacy_accepts_version_and_notifies: initialized notification must be sent",
        )
        .expect("initialized line");
    assert_eq!(
        parse_line(&initialized),
        json!({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        "{name}: initialized notification"
    );
    let result = timeout(WAIT, task)
        .await
        .expect("handshake_legacy_accepts_version_and_notifies: handshake must return")
        .expect("join");
    assert_eq!(result, Ok(Generation::Legacy), "{name}: legacy accepted");
}

#[tokio::test]
async fn handshake_list_tools_returns_tools_and_skipped() {
    let name = "handshake_list_tools_returns_tools_and_skipped";
    let allowed = "a".repeat(61);
    let too_long = "b".repeat(62);
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move { list_tools(&conn, Generation::Modern, "s").await }
    });
    let first = timeout(WAIT, rx.recv())
        .await
        .expect("handshake_list_tools_returns_tools_and_skipped: tools/list must be sent")
        .expect("tools/list line");
    assert_eq!(
        parse_line(&first),
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": {"_meta": meta()},
        }),
        "{name}: first request shape"
    );
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"tools": [
                {"name": "ok"},
                {"name": "bad name"},
                {"name": ""},
                {"name": allowed},
                {"name": too_long},
            ]},
        }),
    )
    .await;
    let result = timeout(WAIT, task)
        .await
        .expect("handshake_list_tools_returns_tools_and_skipped: list_tools must return")
        .expect("join");
    assert_eq!(
        result,
        Ok((
            vec![
                ToolDef {
                    name: "ok".to_string(),
                    raw: json!({"name": "ok"}),
                },
                ToolDef {
                    name: allowed.clone(),
                    raw: json!({"name": allowed}),
                },
            ],
            vec![
                "skipped tool bad name: the name is not valid for model providers".to_string(),
                "skipped tool : the name is not valid for model providers".to_string(),
                format!("skipped tool {too_long}: the name is not valid for model providers"),
            ],
        )),
        "{name}: list_tools must return tools and skipped names"
    );
}

#[tokio::test]
async fn handshake_list_tools_follows_nonempty_cursor() {
    let name = "handshake_list_tools_follows_nonempty_cursor";
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move { list_tools(&conn, Generation::Modern, "s").await }
    });
    let first = timeout(WAIT, rx.recv())
        .await
        .expect("handshake_list_tools_follows_nonempty_cursor: first page request must be sent")
        .expect("first line");
    assert_eq!(
        parse_line(&first),
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": {"_meta": meta()},
        }),
        "{name}: first request"
    );
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"tools": [{"name": "a"}], "nextCursor": "c2"},
        }),
    )
    .await;
    let second = timeout(WAIT, rx.recv())
        .await
        .expect("handshake_list_tools_follows_nonempty_cursor: second page request must be sent")
        .expect("second line");
    assert_eq!(
        parse_line(&second),
        json!({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {"cursor": "c2", "_meta": meta()},
        }),
        "{name}: second request must carry cursor"
    );
    send(
        &sink,
        json!({
            "jsonrpc": "2.0",
            "id": 2,
            "result": {"tools": [{"name": "b"}]},
        }),
    )
    .await;
    let result = timeout(WAIT, task)
        .await
        .expect("handshake_list_tools_follows_nonempty_cursor: list_tools must finish")
        .expect("join");
    assert_eq!(
        result,
        Ok((
            vec![
                ToolDef {
                    name: "a".to_string(),
                    raw: json!({"name": "a"}),
                },
                ToolDef {
                    name: "b".to_string(),
                    raw: json!({"name": "b"}),
                },
            ],
            Vec::new(),
        )),
        "{name}: both pages must be returned"
    );
}

#[tokio::test]
async fn handshake_list_tools_page_limit() {
    let name = "handshake_list_tools_page_limit";
    let (conn, mut rx, sink) = connect();
    let task = tokio::spawn({
        let conn = conn.clone();
        async move { list_tools(&conn, Generation::Modern, "s").await }
    });
    for _ in 0..MAX_LIST_PAGES {
        let request = timeout(WAIT, rx.recv())
            .await
            .expect("handshake_list_tools_page_limit: page request must arrive")
            .expect("page request");
        let request = parse_line(&request);
        assert_eq!(
            request.get("method").and_then(Json::as_str),
            Some("tools/list"),
            "{name}: request method"
        );
        let id = request.get("id").cloned().unwrap_or(Json::Null);
        send(
            &sink,
            json!({
                "jsonrpc": "2.0",
                "id": id,
                "result": {"tools": [], "nextCursor": "n"},
            }),
        )
        .await;
    }
    let result = timeout(WAIT, task)
        .await
        .expect("handshake_list_tools_page_limit: list_tools must stop after 1000 pages")
        .expect("join");
    assert_eq!(
        result,
        Err("tools/list returned more than 1000 pages".to_string()),
        "{name}: page limit must fail"
    );
    assert_eq!(
        rx.try_recv(),
        Err(TryRecvError::Empty),
        "{name}: no extra page request"
    );
}

#[test]
fn base64_lowercase_digits_and_padding_decode() {
    let name = "base64_lowercase_digits_and_padding_decode";
    expect_bytes(name, "aGVsbG8=", b"hello");
}

#[test]
fn base64_standard_alphabet_decodes() {
    let name = "base64_standard_alphabet_decodes";
    expect_bytes(name, "QUJD", b"ABC");
}

#[test]
fn base64_plus_slash_decode() {
    let name = "base64_plus_slash_decode";
    expect_bytes(name, "+/8=", &[0xfb, 0xff]);
}

#[test]
fn base64_multiple_blocks_decode_exact() {
    let name = "base64_multiple_blocks_decode_exact";
    expect_bytes(name, "QUJDREVG", b"ABCDEF");
}

#[test]
fn base64_empty_input_decodes_to_empty() {
    let name = "base64_empty_input_decodes_to_empty";
    expect_bytes(name, "", &[]);
}

#[test]
fn base64_padded_input_terminates() {
    let name = "base64_padded_input_terminates";
    expect_bytes(name, "AA==", &[0]);
}

#[test]
fn base64_misplaced_padding_rejected() {
    let name = "base64_misplaced_padding_rejected";
    expect_invalid(name, "AAAA=");
}

#[test]
fn base64_padding_count_boundaries() {
    let name = "base64_padding_count_boundaries";
    expect_invalid(name, "AAAA====");
    expect_bytes(name, "AA==", &[0]);
}

#[test]
fn base64_length_mod_four_boundary() {
    let name = "base64_length_mod_four_boundary";
    expect_invalid(name, "A");
    expect_invalid(name, "!!!!");
}
