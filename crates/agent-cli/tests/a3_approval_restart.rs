//! 验收 A3（`16-ci-and-gates.md#a3`）：等批准时进程退出，另起进程用 `--approve` 批准，执行原批且只跑一次。
//! 起真的 `openagent`（`11-cli.md#cli-tests-spawn`），模型是假模型服务器，会话存储是真的 jsonl
//! （`08-std-store-env.md#jsonl-line`）。四个用例是同一个会话前后几次运行的检查点，拆不开，放在一个
//! 测试函数里，每个检查点的断言消息以用例名开头。

use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_std::testkit::{FakeModelServer, FakeTurn};
use serde_json::Value;

/// 编出来的程序。
const BIN: &str = env!("CARGO_BIN_EXE_openagent");

/// 本进程里已经建过几个临时目录（拼进名字，免得重名）。
static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

/// 测试用的临时目录，丢掉时连里面的东西一起删。
struct TempDir {
    path: PathBuf,
}

impl TempDir {
    /// 在 `std::env::temp_dir()` 下新建一个名字不重的空目录。
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!("a3-approval-{label}-{}-{count}-{nanos}", std::process::id());
        let path = std::env::temp_dir().join(name);
        std::fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    /// 目录的路径。
    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
    /// 连里面的东西一起删；删不掉不管。
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.path);
    }
}

/// 子进程要用的三个目录：全局目录、主目录、项目目录（会话根目录）。
struct Env {
    home: PathBuf,
    user: PathBuf,
    work: PathBuf,
}

/// 建好 `home`、`user`、`work` 三个目录并取真实路径。
fn prepare(label: &str) -> (TempDir, Env) {
    let tmp = TempDir::new(label);
    let home = tmp.path().join("home");
    let user = tmp.path().join("user");
    let work = tmp.path().join("work");
    for dir in [&home, &user, &work] {
        std::fs::create_dir_all(dir).expect("create the test directory");
    }
    let env = Env {
        home: agent_runtime::os::real_path(&home).expect("real home"),
        user: agent_runtime::os::real_path(&user).expect("real user"),
        work: agent_runtime::os::real_path(&work).expect("real work"),
    };
    (tmp, env)
}

/// 把 `models.toml` 写进全局目录，模型条目 `fake` 指向假模型服务器。
fn write_models(env: &Env, server: &FakeModelServer) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = 128000\n\
         price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n",
        server.base_url()
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

/// 把 `config.toml` 写进全局目录（只有 `model = "fake"`，用内置的 `default` 权限档）。
fn write_config(env: &Env, model: &str) {
    std::fs::write(
        env.home.join("config.toml"),
        format!("model = \"{model}\"\n"),
    )
    .expect("write config.toml");
}

/// 起一次 `openagent`，等它退出。
fn spawn(env: &Env, args: &[&str]) -> Output {
    Command::new(BIN)
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .output()
        .expect("run openagent")
}

/// stderr 的文字，去掉 `\r`。
fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
        .replace('\r', "")
}

/// 由几个 SSE 块拼一条脚本。
fn sse_turn(chunks: &[String]) -> FakeTurn {
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

/// 只回文字 `text` 的一轮。
fn text_turn(text: &str) -> FakeTurn {
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{text}\"}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

/// 调一个工具 `name`、参数 `args`（JSON 文字）的一轮。
fn tool_turn(name: &str, args: &str) -> FakeTurn {
    let escaped = args.replace('\\', "\\\\").replace('"', "\\\"");
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{{\"index\":0,\"id\":\"call_1\",\"type\":\"function\",\"function\":{{\"name\":\"{name}\",\"arguments\":\"{escaped}\"}}}}]}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

/// 把会话日志（`<home>/sessions/<id>.jsonl`）里所有事件摊平成一个数组。
fn read_events(env: &Env, id: &str) -> Vec<Value> {
    let path = env.home.join("sessions").join(format!("{id}.jsonl"));
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        let batch: Value = serde_json::from_str(line).expect("a log line is JSON");
        assert_eq!(batch["v"], 1, "log line v == 1");
        for event in batch["events"].as_array().expect("events is an array") {
            events.push(event.clone());
        }
    }
    events
}

/// 事件里 `body.type` 的文字。
fn body_type(event: &Value) -> &str {
    event["body"]["type"].as_str().expect("event body type")
}

/// 日志里 `body.type` 是 `ty` 的事件个数。
fn count(events: &[Value], ty: &str) -> usize {
    events.iter().filter(|e| body_type(e) == ty).count()
}

/// 日志里那条 `Suspended{reason: Approval}` 事件的 seq（= 批准凭证）。
fn suspended_approval_seq(events: &[Value]) -> u64 {
    events
        .iter()
        .find(|e| body_type(e) == "Suspended" && e["body"]["reason"]["type"] == "Approval")
        .expect("a Suspended{Approval} event in the log")["seq"]
        .as_u64()
        .expect("seq is a number")
}

#[test]
fn a3_approval_restart() {
    let (_tmp, env) = prepare("restart");
    let server = FakeModelServer::start(vec![
        tool_turn("write", r#"{"path":"out.txt","content":"x"}"#),
        text_turn("written"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    // ── 用例：first_run_waits ──
    let output = spawn(&env, &["-p", "write out.txt", "--session-id", "a3"]);
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(2),
        "first_run_waits: exit code 2, stderr: {stderr}"
    );
    let s = suspended_approval_seq(&read_events(&env, "a3"));
    let prompt = format!(
        "openagent: waiting for approval at seq {s}; continue with --resume a3 --approve {s} or --reject {s}"
    );
    assert!(
        stderr.contains(&prompt),
        "first_run_waits: stderr has the approval prompt, stderr: {stderr}"
    );
    assert!(
        !env.work.join("out.txt").exists(),
        "first_run_waits: out.txt does not exist yet"
    );

    // ── 用例：approve_runs_original_once ──
    let output = spawn(&env, &["--resume", "a3", "--approve", &s.to_string()]);
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(0),
        "approve_runs_original_once: exit code 0, stderr: {stderr}"
    );
    let events = read_events(&env, "a3");
    assert_eq!(
        count(&events, "ToolStarted"),
        1,
        "approve_runs_original_once: exactly one ToolStarted"
    );
    assert_eq!(
        count(&events, "ToolResult"),
        1,
        "approve_runs_original_once: exactly one ToolResult"
    );
    let tool_result = events
        .iter()
        .find(|e| body_type(e) == "ToolResult")
        .expect("a ToolResult event");
    assert_eq!(
        tool_result["body"]["status"], "Ok",
        "approve_runs_original_once: ToolResult status is Ok"
    );
    let resumed = events
        .iter()
        .find(|e| body_type(e) == "Resumed")
        .expect("a Resumed event");
    assert_eq!(
        resumed["body"]["cause"]["type"], "Approval",
        "approve_runs_original_once: Resumed cause is Approval"
    );
    assert_eq!(
        resumed["body"]["cause"]["of"].as_u64(),
        Some(s),
        "approve_runs_original_once: Resumed approves seq {s}"
    );
    let decisions = resumed["body"]["cause"]["decisions"]
        .as_array()
        .expect("decisions is an array");
    assert_eq!(
        decisions.len(),
        1,
        "approve_runs_original_once: one decision"
    );
    assert_eq!(
        decisions[0]["decision"]["type"], "Approve",
        "approve_runs_original_once: decision is Approve"
    );
    assert!(
        decisions[0]["decision"].get("edited_args").is_none(),
        "approve_runs_original_once: no edited_args (original args approved)"
    );

    // ── 用例：file_written ──
    let content = std::fs::read_to_string(env.work.join("out.txt")).expect("read out.txt");
    assert_eq!(content, "x", "file_written: out.txt content is exactly 'x'");

    // ── 用例：approve_again_does_nothing ──
    let output = spawn(&env, &["--resume", "a3", "--approve", &s.to_string()]);
    let stderr = stderr_of(&output);
    assert!(
        stderr.contains("openagent: session 'a3' is not waiting for approval"),
        "approve_again_does_nothing: stderr says not waiting for approval, stderr: {stderr}"
    );
    assert_eq!(
        output.status.code(),
        Some(0),
        "approve_again_does_nothing: exit code 0 (status Idle), stderr: {stderr}"
    );
    let events = read_events(&env, "a3");
    assert_eq!(
        count(&events, "ToolStarted"),
        1,
        "approve_again_does_nothing: still exactly one ToolStarted"
    );
    let content = std::fs::read_to_string(env.work.join("out.txt")).expect("read out.txt");
    assert_eq!(
        content, "x",
        "approve_again_does_nothing: out.txt still exactly 'x'"
    );
    assert_eq!(
        server.requests().len(),
        2,
        "approve_again_does_nothing: server got exactly 2 requests"
    );

    server.stop().assert_script_exactly_used();
}
