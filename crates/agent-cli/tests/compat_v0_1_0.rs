//! v0.1.0 留下的会话，新版本能接着用（docs/04-spec/16-ci-and-gates.md#ci）。
//! 第 1 部分只有生成测试：设了 `OA_COMPAT_GEN` 和 `OA_BIN` 时，用 v0.1.0 的二进制生成五个场景的会话样本；
//! 没设 `OA_COMPAT_GEN` 时直接通过。第 2 部分加读取的测试。

use std::path::{Path, PathBuf};
use std::process::{Child, Command, Output, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_std::testkit::{FakeModelServer, FakeTurn};
use serde_json::Value;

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
            "compat-v0-1-0-{label}-{}-{count}-{nanos}",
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
fn write_models(env: &Env, server: &FakeModelServer, window: u32) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = {window}\n\
         price = {{ input = 5000000, output = 5000000, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = true, parallel_tools = true, thinking = false }}\n",
        server.base_url()
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

/// 把 `config.toml` 写进全局目录。
fn write_config(env: &Env) {
    std::fs::write(env.home.join("config.toml"), "model = \"fake\"\n").expect("write config.toml");
}

/// 起一次 `openagent`，等它退出。
fn spawn(bin: &str, env: &Env, args: &[&str]) -> Output {
    Command::new(bin)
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
fn spawn_detached(bin: &str, env: &Env, args: &[&str]) -> Child {
    Command::new(bin)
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

/// 读会话 `id` 的日志，把每批的事件按顺序摊平交回。
fn read_events(env: &Env, id: &str) -> Vec<Value> {
    let path = env.home.join("sessions").join(format!("{id}.jsonl"));
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        if line.trim().is_empty() {
            continue;
        }
        let value: Value = serde_json::from_str(line).expect("a log line");
        for event in value["events"].as_array().expect("events is an array") {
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
    events.iter().filter(|event| body_type(event) == ty).count()
}

/// 轮询直到 `path` 出现（每 20 毫秒一次，最多 10 秒）。
fn wait_for_marker(path: &Path) {
    let deadline = Instant::now() + Duration::from_secs(10);
    while !path.exists() {
        assert!(
            Instant::now() < deadline,
            "timed out waiting for marker.txt to appear"
        );
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// 一张 1x1 的 PNG（`read` 只认签名，`image_info` 读 IHDR 的宽高；CRC 随便填）。
const PNG: [u8; 33] = [
    0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,
    0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01, 0x08, 0x06, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00,
];

/// 把会话 `id` 的日志和内容块复制到 `out/<id>/`，日志里的项目根换成 `{ROOT}`。
fn copy_session(env: &Env, out: &Path, id: &str) {
    let sessions = env.home.join("sessions");
    let dest = out.join(id);
    std::fs::create_dir_all(&dest).expect("create the scenario directory");
    let text =
        std::fs::read_to_string(sessions.join(format!("{id}.jsonl"))).expect("read the log");
    let first_line = text.lines().next().expect("the first log line");
    let value: Value = serde_json::from_str(first_line).expect("the first log line is JSON");
    let root = value["events"][0]["body"]["root"]
        .as_str()
        .expect("SessionStarted.root is a string")
        .to_string();
    let escaped = serde_json::to_string(&root).expect("quote the root");
    let quoted = &escaped[1..escaped.len() - 1];
    let replaced = text.replace(quoted, "{ROOT}");
    std::fs::write(dest.join(format!("{id}.jsonl")), replaced).expect("write the fixture log");
    let blobs = sessions.join(format!("{id}.blobs"));
    if blobs.is_dir() {
        let blob_dest = dest.join(format!("{id}.blobs"));
        std::fs::create_dir_all(&blob_dest).expect("create the blobs directory");
        for entry in std::fs::read_dir(&blobs).expect("read the blobs directory") {
            let entry = entry.expect("a blob entry");
            let bytes = std::fs::read(entry.path()).expect("read a blob");
            std::fs::write(blob_dest.join(entry.file_name()), bytes).expect("write a blob");
        }
    }
}

#[test]
fn generate() {
    let Some(out) = std::env::var_os("OA_COMPAT_GEN") else {
        return;
    };
    let out = PathBuf::from(out);
    std::fs::create_dir_all(&out).expect("create the output directory");
    let bin = std::env::var("OA_BIN")
        .expect("set OA_BIN to the path of the v0.1.0 openagent binary");
    let bin = bin.as_str();

    // completed：read notes.txt，答一句 done，正常结束。
    {
        let (_tmp, env) = prepare("completed");
        std::fs::write(env.work.join("notes.txt"), "hello-v010").expect("write notes.txt");
        let server = FakeModelServer::start(vec![
            tool_turn("read", r#"{"path":"notes.txt"}"#),
            text_turn("done"),
        ])
        .expect("start server");
        write_models(&env, &server, 128000);
        write_config(&env);
        let output = spawn(
            bin,
            &env,
            &["-p", "read notes.txt", "--session-id", "completed"],
        );
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(0), "completed: exit 0: {stderr}");
        let events = read_events(&env, "completed");
        assert_eq!(count(&events, "Suspended"), 0, "completed: no Suspended");
        server.stop().assert_script_exactly_used();
        copy_session(&env, &out, "completed");
    }

    // waiting-approval：write 等批准，退出码 2，日志里有 Suspended{Approval}，out.txt 不存在。
    {
        let (_tmp, env) = prepare("waiting-approval");
        let server = FakeModelServer::start(vec![tool_turn(
            "write",
            r#"{"path":"out.txt","content":"x"}"#,
        )])
        .expect("start server");
        write_models(&env, &server, 128000);
        write_config(&env);
        let output = spawn(
            bin,
            &env,
            &["-p", "write out.txt", "--session-id", "waiting-approval"],
        );
        let stderr = stderr_of(&output);
        assert_eq!(
            output.status.code(),
            Some(2),
            "waiting-approval: exit 2: {stderr}"
        );
        let events = read_events(&env, "waiting-approval");
        assert!(
            events
                .iter()
                .any(|event| body_type(event) == "Suspended"
                    && event["body"]["reason"]["type"] == "Approval"),
            "waiting-approval: Suspended with reason Approval"
        );
        assert!(
            !env.work.join("out.txt").exists(),
            "waiting-approval: out.txt must not exist"
        );
        server.stop().assert_script_exactly_used();
        copy_session(&env, &out, "waiting-approval");
    }

    // interrupted：批准后工具开始跑，写标记再阻塞；杀掉进程。日志里 1 条 ToolStarted、没有 ToolResult。
    {
        let (_tmp, env) = prepare("interrupted");
        let server = FakeModelServer::start(vec![tool_turn(
            "bash",
            r#"{"command":"echo started >> marker.txt; sleep 30"}"#,
        )])
        .expect("start server");
        write_models(&env, &server, 128000);
        write_config(&env);
        let first = spawn(bin, &env, &["-p", "go", "--session-id", "interrupted"]);
        let stderr = stderr_of(&first);
        assert_eq!(
            first.status.code(),
            Some(2),
            "interrupted: first run exit 2: {stderr}"
        );
        let last_line = stderr.lines().last().expect("a last stderr line");
        let prefix = "openagent: waiting for approval at seq ";
        assert!(
            last_line.starts_with(prefix),
            "interrupted: approval prompt: {last_line}"
        );
        let seq: u64 = last_line[prefix.len()..]
            .split(';')
            .next()
            .expect("the seq")
            .parse()
            .expect("a number");
        let mut child = spawn_detached(
            bin,
            &env,
            &["--resume", "interrupted", "--approve", &seq.to_string()],
        );
        wait_for_marker(&env.work.join("marker.txt"));
        child.kill().expect("kill the approving process");
        child.wait().expect("wait for the killed process");
        let events = read_events(&env, "interrupted");
        assert_eq!(
            count(&events, "ToolStarted"),
            1,
            "interrupted: exactly one ToolStarted"
        );
        assert_eq!(
            count(&events, "ToolResult"),
            0,
            "interrupted: no ToolResult"
        );
        server.stop().assert_script_exactly_used();
        copy_session(&env, &out, "interrupted");
    }

    // compacted：窗口先设成 1，第一次跑完再改回 128000；第二次跑触发压缩。日志里 1 条 Compacted，
    // 最后一条 Usage 的 context_window 是 128000，脚本正好用完。
    {
        let (_tmp, env) = prepare("compacted");
        let server = FakeModelServer::start(vec![
            text_turn("MARK-OLD-A1"),
            text_turn("MARK-SUMMARY"),
            text_turn("MARK-NEW-A2"),
        ])
        .expect("start server");
        write_models(&env, &server, 1);
        write_config(&env);
        let first = spawn(
            bin,
            &env,
            &["-p", "MARK-OLD-Q1", "--session-id", "compacted"],
        );
        let stderr = stderr_of(&first);
        assert_eq!(
            first.status.code(),
            Some(0),
            "compacted: first run exit 0: {stderr}"
        );
        write_models(&env, &server, 128000);
        let second = spawn(bin, &env, &["--resume", "compacted", "-p", "two"]);
        let stderr = stderr_of(&second);
        assert_eq!(
            second.status.code(),
            Some(0),
            "compacted: second run exit 0: {stderr}"
        );
        let events = read_events(&env, "compacted");
        assert_eq!(
            count(&events, "Compacted"),
            1,
            "compacted: exactly one Compacted"
        );
        let last_usage = events
            .iter()
            .filter(|event| body_type(event) == "Usage")
            .last()
            .expect("a Usage event");
        assert_eq!(
            last_usage["body"]["context_window"], 128000,
            "compacted: the last Usage context_window is 128000"
        );
        server.stop().assert_script_exactly_used();
        copy_session(&env, &out, "compacted");
    }

    // with-blobs：读一张 1x1 的 PNG，存成内容块，答一句 seen。
    {
        let (_tmp, env) = prepare("with-blobs");
        std::fs::write(env.work.join("pic.png"), PNG).expect("write pic.png");
        let server = FakeModelServer::start(vec![
            tool_turn("read", r#"{"path":"pic.png"}"#),
            text_turn("seen"),
        ])
        .expect("start server");
        write_models(&env, &server, 128000);
        write_config(&env);
        let output = spawn(bin, &env, &["-p", "look", "--session-id", "with-blobs"]);
        let stderr = stderr_of(&output);
        assert_eq!(
            output.status.code(),
            Some(0),
            "with-blobs: exit 0: {stderr}"
        );
        let blobs = env.home.join("sessions").join("with-blobs.blobs");
        let stored = std::fs::read_dir(&blobs).expect("blobs directory").count();
        assert!(stored >= 1, "with-blobs: at least one blob");
        server.stop().assert_script_exactly_used();
        copy_session(&env, &out, "with-blobs");
    }
}
