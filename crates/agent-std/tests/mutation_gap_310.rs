use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::Arc;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use serde_json::json;

use agent_runtime::os;
use agent_runtime::testkit::{
    compact_ctx, model_caller, tool_ctx, FakeProvider, FakeReply, MemEnv, MemStore,
};
use agent_runtime::{
    Access, BlobMeta, Block, CallId, CancelSource, Compactor, Env, EnvError, ExecCommand, ExecSpec,
    ExecStatus, Labels, ModelMessage, ModelResponse, Origin, OutputSink, ResultStatus, SessionId,
    StopReason, Store, Tool, ToolCtx, ToolOutcome, Usage, LOG_VERSION,
};
use agent_std::compact::summary::SummaryCompactor;
use agent_std::config::layers::project_trusted;
use agent_std::config::ConfigError;
use agent_std::env::local::LocalEnv;
use agent_std::store::jsonl::JsonlStore;
use agent_std::store::jsonl_line::log_file;
use agent_std::tools::edit::EditTool;
use agent_std::tools::read::ReadTool;

static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!("mut-310-{label}-{}-{count}-{nanos}", std::process::id());
        let path = std::env::temp_dir().join(name);
        fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

struct Layout {
    _temp: TempDir,
    outer: PathBuf,
    t: PathBuf,
}

impl Layout {
    fn new(label: &str) -> Layout {
        let temp = TempDir::new(label);
        let outer = os::real_path(&temp.path).expect("resolve the temporary directory");
        let t = outer.join("root");
        fs::create_dir(&t).expect("create the session root");
        Layout {
            _temp: temp,
            outer,
            t,
        }
    }

    fn env(&self, head: u64, tail: u64) -> LocalEnv {
        LocalEnv::new(self.t.clone(), Vec::new(), Vec::new(), None, head, tail)
            .expect("create the local env")
    }
}

fn shell_spec(command: &str) -> ExecSpec {
    ExecSpec {
        command: ExecCommand::Shell {
            command: command.to_string(),
        },
        cwd: None,
        pass_env: Vec::new(),
        timeout_ms: None,
        stdin: None,
    }
}

fn no_cr(bytes: &[u8]) -> Vec<u8> {
    bytes
        .iter()
        .copied()
        .filter(|byte| *byte != b'\r')
        .collect()
}

async fn run(env: &LocalEnv, spec: ExecSpec) -> Result<ExecStatus, EnvError> {
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let result = env.exec(spec, sink, source.token()).await;
    drain.await.expect("drain the output");
    result
}

fn text_ok(text: &str) -> ToolOutcome {
    ToolOutcome::Ok {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        labels: Labels::new(),
    }
}

fn text_error(text: &str) -> ToolOutcome {
    ToolOutcome::Error {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
    }
}

fn mem_env() -> Arc<MemEnv> {
    Arc::new(MemEnv::new(PathBuf::from("/work")))
}

fn mem_ctx(env: Arc<MemEnv>) -> ToolCtx {
    tool_ctx(env, Arc::new(MemStore::new()))
}

async fn read_file(env: &MemEnv, path: &str) -> Vec<u8> {
    let real = env
        .resolve(path, Access::Read)
        .expect("resolve the file to check");
    env.read(&real, None).await.expect("read the file to check")
}

fn sid() -> SessionId {
    SessionId("test-session".to_string())
}

fn usage_zero() -> Usage {
    Usage {
        model: "fake".to_string(),
        served_by: "fake".to_string(),
        input_tokens: 0,
        output_tokens: 0,
        cache_read: 0,
        cache_write: 0,
        context_used: 0,
        context_window: 0,
        cost_micros: 0,
        call: None,
    }
}

fn response_usage(output_tokens: u64) -> Usage {
    let mut value = usage_zero();
    value.output_tokens = output_tokens;
    value
}

fn text_block(value: &str) -> Block {
    Block::Text {
        text: value.to_string(),
    }
}

fn inbound(seq: u64, content: Vec<Block>) -> ModelMessage {
    ModelMessage::Inbound {
        seq,
        origin: Origin::User,
        content,
    }
}

fn assistant(seq: u64, content: Vec<Block>) -> ModelMessage {
    ModelMessage::Assistant { seq, content }
}

fn tool_result(seq: u64, call: &str, content: Vec<Block>) -> ModelMessage {
    ModelMessage::ToolResult {
        seq,
        call: CallId(call.to_string()),
        status: ResultStatus::Ok,
        content,
    }
}

fn respond(content: Vec<Block>, usage: Usage) -> FakeReply {
    FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content,
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage,
        },
    }
}

#[tokio::test]
async fn program_single_component_resolves_via_path() {
    let layout = Layout::new("program-single-component");
    let env = layout.env(1048576, 1048576);
    let shell = os::find_shell(None).expect("find a shell");
    let file_name = shell
        .file_name()
        .expect("the shell has a file name")
        .to_string_lossy()
        .into_owned();
    let path_env = std::env::var_os("PATH");
    let pathext = std::env::var_os("PATHEXT");
    let (program, args) =
        if os::find_program(&file_name, path_env.as_deref(), pathext.as_deref()).is_some() {
            (file_name, vec!["-c".to_string(), "echo p".to_string()])
        } else {
            ("git".to_string(), vec!["--version".to_string()])
        };
    let mut spec = shell_spec("");
    spec.command = ExecCommand::Program { program, args };
    let status = run(&env, spec)
        .await
        .expect("program_single_component_resolves_via_path: the program must be found on PATH");
    assert_eq!(
        status.code,
        Some(0),
        "program_single_component_resolves_via_path: the program must exit with code 0"
    );
}

#[tokio::test]
async fn program_relative_multi_component_under_root() {
    let layout = Layout::new("program-relative-multi");
    let env = layout.env(64, 0);
    let exe = std::env::current_exe().expect("locate the test executable");
    let file_name = exe
        .file_name()
        .expect("the test executable has a file name");
    let nested = layout.t.join("nested");
    fs::create_dir_all(&nested).expect("create the nested directory");
    fs::copy(&exe, nested.join(file_name)).expect("copy the test executable");
    let program = format!("nested/{}", file_name.to_string_lossy());
    let mut spec = shell_spec("");
    spec.command = ExecCommand::Program {
        program,
        args: vec!["--list".to_string()],
    };
    let status = run(&env, spec).await.expect(
        "program_relative_multi_component_under_root: a relative multi-component program must resolve under the root",
    );
    assert_eq!(
        status.code,
        Some(0),
        "program_relative_multi_component_under_root: the copied executable must exit with code 0"
    );
}

#[tokio::test]
async fn normal_exit_finishes_without_hanging() {
    let layout = Layout::new("normal-exit-finishes");
    let env = layout.env(1048576, 1048576);
    let outcome = tokio::time::timeout(Duration::from_secs(3), run(&env, shell_spec("printf ok")))
        .await
        .expect("normal_exit_finishes_without_hanging: exec must return after the leader exits");
    let status = outcome.expect("normal_exit_finishes_without_hanging: exec succeeds");
    assert_eq!(
        status.code,
        Some(0),
        "normal_exit_finishes_without_hanging: exit code must be 0"
    );
    assert_eq!(
        no_cr(&status.output.head),
        b"ok",
        "normal_exit_finishes_without_hanging: captured output must be preserved"
    );
}

#[tokio::test]
async fn cancel_returns_without_spinning() {
    let layout = Layout::new("cancel-returns");
    let env = layout.env(1048576, 1048576);
    let (sink, mut rx) = OutputSink::channel(64);
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let source = CancelSource::new();
    let (done_tx, done_rx) = std::sync::mpsc::channel::<()>();
    let watchdog = std::thread::spawn(move || {
        if done_rx.recv_timeout(Duration::from_secs(4)).is_err() {
            std::process::exit(101);
        }
    });
    let result = {
        let token = source.token();
        let canceller = async move {
            tokio::time::sleep(Duration::from_millis(150)).await;
            source.cancel();
        };
        let (result, ()) = tokio::join!(
            env.exec(shell_spec("echo start; sleep 5"), sink, token),
            canceller
        );
        result
    };
    let _ = done_tx.send(());
    watchdog.join().expect("join the watchdog");
    drain.abort();
    let status = result.expect("cancel_returns_without_spinning: exec succeeds");
    assert!(
        status.cancelled,
        "cancel_returns_without_spinning: status must be cancelled"
    );
    assert_eq!(
        status.code, None,
        "cancel_returns_without_spinning: cancelled status has no exit code"
    );
}

#[tokio::test]
async fn normal_exit_reports_exit_code() {
    let layout = Layout::new("normal-exit-code");
    let env = layout.env(1048576, 1048576);
    let status = run(&env, shell_spec("exit 4"))
        .await
        .expect("normal_exit_reports_exit_code: exec succeeds");
    assert_eq!(
        status.code,
        Some(4),
        "normal_exit_reports_exit_code: exit code must be preserved"
    );
    assert!(
        !status.timed_out && !status.cancelled,
        "normal_exit_reports_exit_code: a normal exit is neither timed out nor cancelled"
    );
}

#[tokio::test]
async fn timeout_reports_no_exit_code() {
    let layout = Layout::new("timeout-code");
    let env = layout.env(1048576, 1048576);
    let mut stopped = 0_u32;
    for attempt in 0..200_u64 {
        let mut spec = shell_spec("sleep 0.004; exit 7");
        spec.timeout_ms = Some(1 + attempt % 12);
        let status = run(&env, spec)
            .await
            .expect("timeout_reports_no_exit_code: exec succeeds");
        if status.timed_out || status.cancelled {
            stopped += 1;
            assert_eq!(
                status.code,
                None,
                "timeout_reports_no_exit_code: a stopped run must not report exit code (attempt {attempt})"
            );
        }
    }
    assert!(
        stopped > 0,
        "timeout_reports_no_exit_code: at least one attempt must hit the timeout"
    );
}

#[tokio::test]
async fn cwd_outside_root_resets_to_root() {
    let layout = Layout::new("cwd-outside-root");
    let env = layout.env(1048576, 1048576);
    run(&env, shell_spec("cd .."))
        .await
        .expect("cwd_outside_root_resets_to_root: cd must succeed");
    run(&env, shell_spec("echo y > m2.txt"))
        .await
        .expect("cwd_outside_root_resets_to_root: the second command succeeds");
    assert!(
        layout.t.join("m2.txt").exists(),
        "cwd_outside_root_resets_to_root: the command must run in the session root again"
    );
    assert!(
        !layout.outer.join("m2.txt").exists(),
        "cwd_outside_root_resets_to_root: nothing may be written outside the root"
    );
}

#[tokio::test]
async fn capture_head_truncation_across_chunks() {
    let layout = Layout::new("capture-head-truncation");
    let env = layout.env(3, 3);
    let status = run(&env, shell_spec("printf ab; sleep 0.1; printf cdef"))
        .await
        .expect("capture_head_truncation_across_chunks: exec succeeds");
    assert_eq!(
        status.output.head, b"abc",
        "capture_head_truncation_across_chunks: head must be capped across chunks"
    );
    assert_eq!(
        status.output.tail, b"def",
        "capture_head_truncation_across_chunks: the remaining bytes go to the tail"
    );
    assert_eq!(
        status.output.total_bytes, 6,
        "capture_head_truncation_across_chunks: total bytes count everything"
    );
}

#[tokio::test]
async fn capture_head_at_exact_limit_keeps_tail() {
    let layout = Layout::new("capture-head-exact");
    let env = layout.env(3, 3);
    let status = run(&env, shell_spec("printf abc; sleep 0.1; printf def"))
        .await
        .expect("capture_head_at_exact_limit_keeps_tail: exec succeeds");
    assert_eq!(
        status.output.head, b"abc",
        "capture_head_at_exact_limit_keeps_tail: head is exactly the limit"
    );
    assert_eq!(
        status.output.tail, b"def",
        "capture_head_at_exact_limit_keeps_tail: bytes after the exact head limit go to the tail"
    );
    assert_eq!(
        status.output.total_bytes, 6,
        "capture_head_at_exact_limit_keeps_tail: total bytes count everything"
    );
}

#[tokio::test]
async fn capture_tail_at_exact_limit_kept() {
    let layout = Layout::new("capture-tail-exact");
    let env = layout.env(0, 4);
    let status = run(&env, shell_spec("printf 1234"))
        .await
        .expect("capture_tail_at_exact_limit_kept: exec succeeds");
    assert!(
        status.output.head.is_empty(),
        "capture_tail_at_exact_limit_kept: zero head limit keeps no head"
    );
    assert_eq!(
        status.output.tail, b"1234",
        "capture_tail_at_exact_limit_kept: tail exactly at the limit is kept"
    );
}

#[tokio::test]
async fn capture_tail_zero_discards_output() {
    let layout = Layout::new("capture-tail-zero");
    let env = layout.env(2, 0);
    let status = run(&env, shell_spec("printf abcd"))
        .await
        .expect("capture_tail_zero_discards_output: exec succeeds");
    assert_eq!(
        status.output.head, b"ab",
        "capture_tail_zero_discards_output: head keeps its share"
    );
    assert!(
        status.output.tail.is_empty(),
        "capture_tail_zero_discards_output: a zero tail limit keeps no tail"
    );
    assert_eq!(
        status.output.total_bytes, 4,
        "capture_tail_zero_discards_output: total bytes count everything"
    );
}

#[tokio::test]
async fn cancel_drains_queued_chunks_into_capture() {
    let layout = Layout::new("cancel-drains-capture");
    let env = layout.env(1048576, 1048576);
    let (sink, _rx) = OutputSink::channel(1);
    let source = CancelSource::new();
    let token = source.token();
    let ready = layout.t.join("ready.txt");
    let canceller = tokio::spawn(async move {
        let deadline = tokio::time::Instant::now() + Duration::from_secs(10);
        while !ready.exists() && tokio::time::Instant::now() < deadline {
            // 等：等命令写出 ready.txt
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        source.cancel();
    });
    let status = env
        .exec(
            shell_spec("yes | head -c 20000; echo x > ready.txt; sleep 5"),
            sink,
            token,
        )
        .await
        .expect("cancel_drains_queued_chunks_into_capture: exec succeeds");
    canceller.await.expect("join the canceller");
    assert!(
        status.cancelled,
        "cancel_drains_queued_chunks_into_capture: status must be cancelled"
    );
    assert_eq!(
        status.output.total_bytes, 20000,
        "cancel_drains_queued_chunks_into_capture: queued chunks must all be drained into capture"
    );
}

#[tokio::test]
async fn edit_directory_rejected() {
    let env = mem_env();
    let ctx = mem_ctx(env.clone());
    env.insert_file("dir/file.txt", b"abc".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    let outcome = tool
        .run(
            ctx,
            json!({"path": "dir", "edits": [{"oldText": "a", "newText": "b"}]}),
        )
        .await;
    assert_eq!(
        outcome,
        text_error("not a regular file: dir"),
        "edit_directory_rejected: editing a directory must be rejected"
    );
    assert_eq!(
        read_file(&env, "dir/file.txt").await,
        b"abc",
        "edit_directory_rejected: the file below must be untouched"
    );
}

#[tokio::test]
async fn edit_adjacent_blocks_allowed() {
    let env = mem_env();
    let ctx = mem_ctx(env.clone());
    env.insert_file("a.txt", b"abcd".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    let outcome = tool
        .run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "ab", "newText": "1"}, {"oldText": "cd", "newText": "2"}]}),
        )
        .await;
    assert_eq!(
        outcome,
        text_ok("Successfully replaced 2 block(s) in a.txt."),
        "edit_adjacent_blocks_allowed: touching edits are not overlapping"
    );
    assert_eq!(
        read_file(&env, "a.txt").await,
        b"12",
        "edit_adjacent_blocks_allowed: both adjacent edits are applied"
    );
}

#[tokio::test]
async fn edit_leading_newline_lf_kept() {
    let env = mem_env();
    let ctx = mem_ctx(env.clone());
    env.insert_file("a.txt", b"\nabc".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    let outcome = tool
        .run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "abc", "newText": "x"}]}),
        )
        .await;
    assert_eq!(
        outcome,
        text_ok("Successfully replaced 1 block(s) in a.txt."),
        "edit_leading_newline_lf_kept: editing a file starting with LF works"
    );
    assert_eq!(
        read_file(&env, "a.txt").await,
        b"\nx",
        "edit_leading_newline_lf_kept: LF line ending is preserved"
    );
}

#[tokio::test]
async fn negative_offset_is_range_error() {
    let tool = ReadTool::new("desc".to_string(), 10_485_760);
    assert_eq!(
        tool.inspect(&json!({"path": "a", "offset": -1})),
        Err("offset must be between 1 and 4294967295".to_string()),
        "negative_offset_is_range_error: negative offset is out of range, not a wrong type"
    );
}

async fn store_with_blobs(contents: &[&[u8]]) -> (Arc<MemStore>, Vec<String>) {
    let store = Arc::new(MemStore::new());
    store.create(&sid()).await.expect("create the session");
    let mut hashes = Vec::new();
    let mut refs = Vec::new();
    for bytes in contents {
        let blob = store
            .put_blob(
                &sid(),
                bytes,
                BlobMeta {
                    media_type: "text/plain".to_string(),
                },
            )
            .await
            .expect("put the blob");
        hashes.push(blob.hash.clone());
        refs.push(Block::Ref {
            blob,
            preview: None,
        });
    }
    let event = agent_runtime::Event {
        v: LOG_VERSION,
        seq: 1,
        at_ms: 1,
        body: agent_runtime::EventBody::Inbound {
            origin: Origin::User,
            content: refs,
            labels: Labels::new(),
            request_id: None,
        },
    };
    store
        .append(&sid(), 0, &[event])
        .await
        .expect("append the referencing event");
    (store, hashes)
}

#[tokio::test]
async fn read_blob_size_limit_boundary() {
    let (store, hashes) = store_with_blobs(&[b"abcd", b"abcde"]).await;
    let env = mem_env();
    let tool = ReadTool::new("desc".to_string(), 4);
    let ctx = tool_ctx(env.clone(), store.clone());
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": format!("blob:{}", hashes[0])}))
            .await,
        text_ok("abcd"),
        "read_blob_size_limit_boundary: a blob exactly at the limit is readable"
    );
    assert_eq!(
        tool.run(ctx, json!({"path": format!("blob:{}", hashes[1])}))
            .await,
        text_error(&format!(
            "file is too large to read: blob:{} is 5 bytes and the limit is 4 bytes; use bash to read part of it, for example with head, tail or sed -n",
            hashes[1]
        )),
        "read_blob_size_limit_boundary: a blob one byte over the limit is rejected"
    );
}

#[tokio::test]
async fn read_file_size_limit_boundary() {
    let env = mem_env();
    let store = Arc::new(MemStore::new());
    env.insert_file("ok.txt", b"1234".to_vec());
    env.insert_file("big.txt", b"12345".to_vec());
    let tool = ReadTool::new("desc".to_string(), 4);
    let ctx = tool_ctx(env.clone(), store.clone());
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": "ok.txt"})).await,
        text_ok("1234"),
        "read_file_size_limit_boundary: a file exactly at the limit is readable"
    );
    assert_eq!(
        tool.run(ctx, json!({"path": "big.txt"})).await,
        text_error(
            "file is too large to read: big.txt is 5 bytes and the limit is 4 bytes; use bash to read part of it, for example with head, tail or sed -n"
        ),
        "read_file_size_limit_boundary: a file one byte over the limit is rejected"
    );
}

#[tokio::test]
async fn summary_cut_excludes_later_assistant() {
    let provider = Arc::new(FakeProvider::new(vec![respond(
        vec![text_block("S")],
        response_usage(1),
    )]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let first = inbound(1, vec![text_block("q")]);
    let kept = assistant(2, vec![text_block("keep")]);
    let later = assistant(6, vec![text_block("later")]);
    let ctx = compact_ctx(
        vec![5],
        true,
        vec![first.clone(), kept.clone(), later],
        None,
        model_caller(provider.clone()),
    );
    let out = compactor
        .maybe_compact(&ctx)
        .await
        .expect("summary_cut_excludes_later_assistant: compact succeeds");
    assert!(
        matches!(out, Some(draft) if draft.upto == 5),
        "summary_cut_excludes_later_assistant: draft cuts at 5"
    );
    let requests = provider.requests();
    assert_eq!(
        requests.len(),
        1,
        "summary_cut_excludes_later_assistant: one model request"
    );
    assert_eq!(
        requests[0].messages,
        vec![
            first,
            kept,
            inbound(
                5,
                vec![text_block(
                    "Summarize the conversation above now, following your instructions."
                )]
            )
        ],
        "summary_cut_excludes_later_assistant: assistant messages after the cut must not be sent"
    );
}

#[tokio::test]
async fn summary_cut_excludes_later_tool_result() {
    let provider = Arc::new(FakeProvider::new(vec![respond(
        vec![text_block("S")],
        response_usage(1),
    )]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let first = inbound(1, vec![text_block("q")]);
    let kept = tool_result(2, "c2_0", vec![text_block("r")]);
    let later = tool_result(6, "c6_0", vec![text_block("late")]);
    let ctx = compact_ctx(
        vec![5],
        true,
        vec![first.clone(), kept.clone(), later],
        None,
        model_caller(provider.clone()),
    );
    let out = compactor
        .maybe_compact(&ctx)
        .await
        .expect("summary_cut_excludes_later_tool_result: compact succeeds");
    assert!(
        matches!(out, Some(draft) if draft.upto == 5),
        "summary_cut_excludes_later_tool_result: draft cuts at 5"
    );
    let requests = provider.requests();
    assert_eq!(
        requests.len(),
        1,
        "summary_cut_excludes_later_tool_result: one model request"
    );
    assert_eq!(
        requests[0].messages,
        vec![
            first,
            kept,
            inbound(
                5,
                vec![text_block(
                    "Summarize the conversation above now, following your instructions."
                )]
            )
        ],
        "summary_cut_excludes_later_tool_result: tool results after the cut must not be sent"
    );
}

#[test]
fn project_trust_io_error_is_io() {
    let temp = TempDir::new("layers-io");
    let global = temp.path.join("global");
    let app = temp.path.join("app");
    fs::create_dir(&global).expect("create the global directory");
    fs::create_dir(&app).expect("create the app directory");
    let config_path = global.join("config.toml");
    fs::create_dir(&config_path).expect("make config.toml a directory");
    let result = project_trusted(&global, &app);
    match result {
        Err(ConfigError::Io { path, message }) => {
            assert_eq!(
                path,
                config_path.display().to_string(),
                "project_trust_io_error_is_io: the path is reported"
            );
            assert!(
                !message.is_empty(),
                "project_trust_io_error_is_io: the IO message is reported"
            );
        }
        other => panic!(
            "project_trust_io_error_is_io: a non-NotFound read error must be Io, got {other:?}"
        ),
    }
}

#[tokio::test]
async fn lock_accepts_complete_readonly_log() {
    let temp = TempDir::new("lock-readonly-log");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let log = log_file(&sessions, &s1);
    let original = fs::metadata(&log)
        .expect("metadata of the log")
        .permissions();
    let mut readonly = original.clone();
    readonly.set_readonly(true);
    fs::set_permissions(&log, readonly).expect("mark the log read-only");
    let locked = store.lock(&s1).await;
    let _ = fs::set_permissions(&log, original);
    let guard = match locked {
        Ok(guard) => guard,
        Err(error) => panic!(
            "lock_accepts_complete_readonly_log: a complete log must not be opened for write, got {error:?}"
        ),
    };
    drop(guard);
}
