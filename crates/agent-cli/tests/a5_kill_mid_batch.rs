//! 验收 A5（`16-ci-and-gates.md#a5`）：工具开始后进程被杀，恢复后这个调用记结果不明，不重跑。

use std::path::{Path, PathBuf};
use std::process::{Child, Command, Output, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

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
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!(
            "a5-kill-mid-batch-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        std::fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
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

/// 把 `config.toml` 写进全局目录。
fn write_config(env: &Env) {
    std::fs::write(env.home.join("config.toml"), "model = \"fake\"\n").expect("write config.toml");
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

/// 起一次 `openagent`，不等它退出；输出丢进空设备。
fn spawn_detached(env: &Env, args: &[&str]) -> Child {
    Command::new(BIN)
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("spawn openagent")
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

/// 读会话日志 `a5`，把每批里的事件按顺序摊平。
fn read_events(env: &Env) -> Vec<Value> {
    let path = env.home.join("sessions").join("a5.jsonl");
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        let value: Value = serde_json::from_str(line).expect("a log line");
        if let Some(arr) = value["events"].as_array() {
            for event in arr {
                events.push(event.clone());
            }
        }
    }
    events
}

/// 轮询直到 `path` 出现（每 20 毫秒一次，最多 10 秒）。
fn wait_for_marker(path: &Path) {
    let deadline = Instant::now() + Duration::from_secs(10);
    while std::fs::metadata(path).map_or(0, |meta| meta.len()) == 0 {
        assert!(
            Instant::now() < deadline,
            "timed out waiting for {} to be written",
            path.display()
        );
        std::thread::sleep(Duration::from_millis(20));
    }
}

#[test]
fn a5_kill_mid_batch() {
    let (_tmp, env) = prepare("main");
    let server = FakeModelServer::start(vec![
        tool_turn(
            "bash",
            r#"{"command":"echo started >> marker.txt; sleep 30"}"#,
        ),
        text_turn("recovered"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env);

    // first_run_waits：第一次跑停在等批准，退出码 2，读出要批的 seq。
    let output = spawn(&env, &["-p", "go", "--session-id", "a5"]);
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(2),
        "first_run_waits: expected exit 2, got {:?} {stderr}",
        output.status.code()
    );
    let last_line = stderr.lines().last().expect("a last stderr line");
    let prefix = "openagent: waiting for approval at seq ";
    assert!(
        last_line.starts_with(prefix),
        "first_run_waits: {last_line}"
    );
    let rest = &last_line[prefix.len()..];
    let s: u64 = rest
        .split(';')
        .next()
        .expect("the seq")
        .parse()
        .expect("a number");

    // one_started_one_unknown：批准后工具开始跑，写标记再阻塞；杀掉进程；--continue 恢复。
    let mut child = spawn_detached(&env, &["--resume", "a5", "--approve", &s.to_string()]);
    wait_for_marker(&env.work.join("marker.txt"));
    child.kill().expect("kill the approving process");
    child.wait().expect("wait for the killed process");

    let mut continue_output: Option<Output> = None;
    for _ in 0..50 {
        let output = spawn(&env, &["--resume", "a5", "--continue"]);
        if output.status.code() == Some(7) {
            std::thread::sleep(Duration::from_millis(100));
            continue;
        }
        continue_output = Some(output);
        break;
    }
    let output =
        continue_output.expect("one_started_one_unknown: --continue kept returning Locked (7)");

    let events = read_events(&env);
    let tool_started = events
        .iter()
        .filter(|e| e["body"]["type"] == "ToolStarted")
        .count();
    let unknown_results = events
        .iter()
        .filter(|e| e["body"]["type"] == "ToolResult" && e["body"]["status"] == "Unknown")
        .count();
    assert_eq!(
        tool_started, 1,
        "one_started_one_unknown: exactly one ToolStarted, got {tool_started}"
    );
    assert_eq!(
        unknown_results, 1,
        "one_started_one_unknown: exactly one ToolResult with status Unknown, got {unknown_results}"
    );

    let started_call = events
        .iter()
        .find(|event| event["body"]["type"] == "ToolStarted")
        .expect("one_started_one_unknown: a ToolStarted event")["body"]["call"]
        .as_str()
        .expect("one_started_one_unknown: ToolStarted call")
        .to_string();
    let result_call = events
        .iter()
        .find(|event| event["body"]["type"] == "ToolResult")
        .expect("one_started_one_unknown: a ToolResult event")["body"]["call"]
        .as_str()
        .expect("one_started_one_unknown: ToolResult call")
        .to_string();
    assert_eq!(
        started_call, result_call,
        "one_started_one_unknown: the ToolStarted and the ToolResult have the same call id"
    );

    // marker_written_once：标记文件正好一行，没有重跑。
    let marker = std::fs::read_to_string(env.work.join("marker.txt")).expect("read marker.txt");
    assert_eq!(
        marker.replace('\r', ""),
        "started\n",
        "marker_written_once: marker.txt should be exactly one line 'started'"
    );

    // continue_exit_zero：最后那次 --continue 退出码 0；日志最后两条是 AssistantMessage（recovered）和 Usage。
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(0),
        "continue_exit_zero: expected exit 0, got {:?} {stderr}",
        output.status.code()
    );
    assert!(
        events.len() >= 2,
        "continue_exit_zero: log has fewer than 2 events"
    );
    let last = &events[events.len() - 1];
    let second_last = &events[events.len() - 2];
    assert_eq!(
        last["body"]["type"], "Usage",
        "continue_exit_zero: last event is Usage"
    );
    assert_eq!(
        second_last["body"]["type"], "AssistantMessage",
        "continue_exit_zero: second-to-last event is AssistantMessage"
    );
    let content = second_last["body"]["content"]
        .as_array()
        .expect("content is an array");
    assert!(
        content
            .iter()
            .any(|block| block["type"] == "Text" && block["text"] == "recovered"),
        "continue_exit_zero: AssistantMessage contains text 'recovered'"
    );
    assert_eq!(
        server.requests().len(),
        2,
        "continue_exit_zero: server received exactly 2 requests"
    );

    server.stop().assert_script_exactly_used();
}
