//! v0.1.0 留下的会话，新版本能接着用（docs/04-spec/16-ci-and-gates.md#ci）。
//! `generate`：设了 `OA_COMPAT_GEN` 和 `OA_BIN` 时用 v0.1.0 二进制生成五个场景的样本；
//! 七个读取测试：用仓库里的样本，按本机的项目根替换 `{ROOT}` 后用当前编出来的程序续跑。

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
    let text = std::fs::read_to_string(sessions.join(format!("{id}.jsonl"))).expect("read the log");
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

/// 样本目录：`tests/data/compat/v0.1.0/<场景>`。
fn fixture_dir(scenario: &str) -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("tests/data/compat/v0.1.0")
        .join(scenario)
}

/// 先跑一次探针，读本机 CLI 写下的 `root`，转成 JSON 里带转义的样子交回。
fn probe_root(env: &Env) -> String {
    let server = FakeModelServer::start(vec![text_turn("probe")]).expect("start probe server");
    write_models(env, &server, 128_000);
    write_config(env);
    let output = spawn(BIN, env, &["-p", "probe", "--session-id", "probe"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "probe: exit 0: {stderr}");
    server.stop().assert_script_exactly_used();
    let events = read_events(env, "probe");
    let root = events[0]["body"]["root"]
        .as_str()
        .expect("probe SessionStarted.root")
        .to_string();
    let escaped = serde_json::to_string(&root).expect("quote the root");
    escaped[1..escaped.len() - 1].to_string()
}

/// 把样本的日志（把 `{ROOT}` 换成 `root`）和内容块装进 `home/sessions`。
fn install_fixture(env: &Env, scenario: &str, root: &str) {
    let dir = fixture_dir(scenario);
    let sessions = env.home.join("sessions");
    std::fs::create_dir_all(&sessions).expect("create sessions directory");
    let text = std::fs::read_to_string(dir.join(format!("{scenario}.jsonl")))
        .expect("read the fixture log");
    let replaced = text.replace("{ROOT}", root);
    std::fs::write(sessions.join(format!("{scenario}.jsonl")), replaced)
        .expect("write the fixture log");
    let blobs = dir.join(format!("{scenario}.blobs"));
    if blobs.is_dir() {
        let dest = sessions.join(format!("{scenario}.blobs"));
        std::fs::create_dir_all(&dest).expect("create the blobs directory");
        for entry in std::fs::read_dir(&blobs).expect("read the fixture blobs") {
            let entry = entry.expect("a fixture blob");
            std::fs::copy(entry.path(), dest.join(entry.file_name())).expect("copy the blob");
        }
    }
}

/// 建临时目录、跑探针拿 root、装样本。
fn prepare_fixture(label: &str, scenario: &str) -> (TempDir, Env) {
    let (tmp, env) = prepare(label);
    let root = probe_root(&env);
    install_fixture(&env, scenario, &root);
    (tmp, env)
}

/// 日志里那条 `Suspended{reason: Approval}` 的 seq。
fn suspended_approval_seq(events: &[Value]) -> u64 {
    events
        .iter()
        .find(|event| {
            body_type(event) == "Suspended" && event["body"]["reason"]["type"] == "Approval"
        })
        .expect("a Suspended{Approval} event")["seq"]
        .as_u64()
        .expect("seq is a number")
}

/// 把 `bytes` 编成 base64（标准字母表，带 `=` 补齐）。
fn base64_encode(bytes: &[u8]) -> String {
    const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::new();
    for chunk in bytes.chunks(3) {
        let b0 = chunk[0] as u32;
        let b1 = chunk.get(1).copied().unwrap_or(0) as u32;
        let b2 = chunk.get(2).copied().unwrap_or(0) as u32;
        let n = (b0 << 16) | (b1 << 8) | b2;
        out.push(ALPHABET[(n >> 18) as usize & 63] as char);
        out.push(ALPHABET[(n >> 12) as usize & 63] as char);
        if chunk.len() > 1 {
            out.push(ALPHABET[(n >> 6) as usize & 63] as char);
        } else {
            out.push('=');
        }
        if chunk.len() > 2 {
            out.push(ALPHABET[n as usize & 63] as char);
        } else {
            out.push('=');
        }
    }
    out
}

/// 把 `models.toml` 的 `fake` 写成 anthropic 协议（照 `a7_switch_model.rs` 的 fake2 条目），`caps.images = true`。
fn write_models_anthropic(env: &Env, server: &FakeModelServer) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"anthropic\"\n\
         id = \"fake-model-2\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = 128000\n\
         price = {{ input = 5000000, output = 5000000, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = true, parallel_tools = true, thinking = false }}\n",
        server.base_url()
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

/// anthropic 只回文字 `text` 的一轮（六块，照 `07-std-providers.md#samples-anthropic` 的纯文字段）。
fn anthropic_text_turn(text: &str) -> FakeTurn {
    sse_turn(&[
        "event: message_start\ndata: {\"type\":\"message_start\",\"message\":{\"id\":\"msg_1\",\"type\":\"message\",\"role\":\"assistant\",\"content\":[],\"model\":\"fake-model-2\",\"stop_reason\":null,\"stop_sequence\":null,\"usage\":{\"input_tokens\":1,\"output_tokens\":1}}}\n\n".to_string(),
        "event: content_block_start\ndata: {\"type\":\"content_block_start\",\"index\":0,\"content_block\":{\"type\":\"text\",\"text\":\"\"}}\n\n".to_string(),
        format!("event: content_block_delta\ndata: {{\"type\":\"content_block_delta\",\"index\":0,\"delta\":{{\"type\":\"text_delta\",\"text\":\"{text}\"}}}}\n\n"),
        "event: content_block_stop\ndata: {\"type\":\"content_block_stop\",\"index\":0}\n\n".to_string(),
        "event: message_delta\ndata: {\"type\":\"message_delta\",\"delta\":{\"stop_reason\":\"end_turn\",\"stop_sequence\":null},\"usage\":{\"output_tokens\":1}}\n\n".to_string(),
        "event: message_stop\ndata: {\"type\":\"message_stop\"}\n\n".to_string(),
    ])
}

#[test]
fn generate() {
    let Some(out) = std::env::var_os("OA_COMPAT_GEN") else {
        return;
    };
    let out = PathBuf::from(out);
    std::fs::create_dir_all(&out).expect("create the output directory");
    let bin =
        std::env::var("OA_BIN").expect("set OA_BIN to the path of the v0.1.0 openagent binary");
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
            events.iter().any(|event| body_type(event) == "Suspended"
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
            .rev()
            .find(|event| body_type(event) == "Usage")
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

#[test]
fn completed_resumes_with_old_tool_result() {
    let (_tmp, env) = prepare_fixture("completed-read", "completed");
    let server = FakeModelServer::start(vec![text_turn("again")]).expect("start server");
    write_models(&env, &server, 128_000);
    write_config(&env);
    let output = spawn(BIN, &env, &["--resume", "completed", "-p", "once more"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "completed resume: {stderr}");
    let requests = server.requests();
    assert_eq!(requests.len(), 1);
    assert!(
        requests[0].body_text.contains("hello-v010"),
        "the request should carry the old read result; body: {}",
        requests[0].body_text
    );
    let events = read_events(&env, "completed");
    let len = events.len();
    assert!(len >= 2);
    assert_eq!(body_type(&events[len - 2]), "AssistantMessage");
    assert_eq!(body_type(&events[len - 1]), "Usage");
    let content = events[len - 2]["body"]["content"]
        .as_array()
        .expect("AssistantMessage content");
    assert!(
        content
            .iter()
            .any(|block| block["type"] == "Text" && block["text"] == "again"),
        "the last assistant message says again"
    );
    assert_eq!(count(&events, "Inbound"), 2);
    assert_eq!(count(&events, "ToolStarted"), 1);
    assert_eq!(count(&events, "ToolResult"), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn waiting_approval_approves_once() {
    let (_tmp, env) = prepare_fixture("waiting-approval-read", "waiting-approval");
    let server = FakeModelServer::start(vec![text_turn("written")]).expect("start server");
    write_models(&env, &server, 128_000);
    write_config(&env);
    let events = read_events(&env, "waiting-approval");
    let s = suspended_approval_seq(&events);
    let output = spawn(
        BIN,
        &env,
        &["--resume", "waiting-approval", "--approve", &s.to_string()],
    );
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(0),
        "waiting-approval resume: {stderr}"
    );
    let out_txt = std::fs::read_to_string(env.work.join("out.txt")).expect("read out.txt");
    assert_eq!(out_txt, "x");
    let events = read_events(&env, "waiting-approval");
    assert_eq!(count(&events, "ToolStarted"), 1);
    let results: Vec<&Value> = events
        .iter()
        .filter(|event| body_type(event) == "ToolResult")
        .collect();
    assert_eq!(results.len(), 1);
    assert_eq!(results[0]["body"]["status"], "Ok");
    let resumed: Vec<&Value> = events
        .iter()
        .filter(|event| body_type(event) == "Resumed")
        .collect();
    assert_eq!(resumed.len(), 1);
    assert_eq!(resumed[0]["body"]["cause"]["type"], "Approval");
    assert_eq!(resumed[0]["body"]["cause"]["of"], s);
    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn interrupted_continue_records_unknown() {
    let (_tmp, env) = prepare_fixture("interrupted-read", "interrupted");
    std::fs::write(env.work.join("marker.txt"), "started\n").expect("write marker.txt");
    let server = FakeModelServer::start(vec![text_turn("recovered")]).expect("start server");
    write_models(&env, &server, 128_000);
    write_config(&env);
    let mut output = None;
    for _ in 0..50 {
        let attempt = spawn(BIN, &env, &["--resume", "interrupted", "--continue"]);
        if attempt.status.code() == Some(7) {
            std::thread::sleep(Duration::from_millis(100));
            continue;
        }
        output = Some(attempt);
        break;
    }
    let output = output.expect("--continue kept returning Locked (7)");
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(0),
        "interrupted continue: {stderr}"
    );
    let events = read_events(&env, "interrupted");
    assert_eq!(count(&events, "ToolStarted"), 1);
    let results: Vec<&Value> = events
        .iter()
        .filter(|event| body_type(event) == "ToolResult")
        .collect();
    assert_eq!(results.len(), 1);
    assert_eq!(results[0]["body"]["status"], "Unknown");
    let marker = std::fs::read_to_string(env.work.join("marker.txt")).expect("read marker.txt");
    assert_eq!(marker.replace('\r', ""), "started\n");
    let len = events.len();
    assert!(len >= 2);
    assert_eq!(body_type(&events[len - 2]), "AssistantMessage");
    assert_eq!(body_type(&events[len - 1]), "Usage");
    let content = events[len - 2]["body"]["content"]
        .as_array()
        .expect("AssistantMessage content");
    assert!(
        content
            .iter()
            .any(|block| block["type"] == "Text" && block["text"] == "recovered"),
        "the last assistant message says recovered"
    );
    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn compacted_keeps_summary_not_old_text() {
    let (_tmp, env) = prepare_fixture("compacted-read", "compacted");
    let server = FakeModelServer::start(vec![text_turn("third")]).expect("start server");
    write_models(&env, &server, 128_000);
    write_config(&env);
    let output = spawn(BIN, &env, &["--resume", "compacted", "-p", "three"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "compacted resume: {stderr}");
    let requests = server.requests();
    assert_eq!(requests.len(), 1);
    assert!(
        requests[0].body_text.contains("MARK-SUMMARY"),
        "the request should carry the summary; body: {}",
        requests[0].body_text
    );
    assert!(
        !requests[0].body_text.contains("MARK-OLD-Q1"),
        "the request should not carry the compacted old text; body: {}",
        requests[0].body_text
    );
    let events = read_events(&env, "compacted");
    assert_eq!(count(&events, "Compacted"), 1);
    server.stop().assert_script_exactly_used();
}

// openai_compat 把 ToolResult 里的图片换成占位（docs/04-spec/07-std-providers.md 图片那一节第 5 步），
// 所以这里用 anthropic 协议的模型条目。
#[test]
fn with_blobs_keeps_image_in_request() {
    let (_tmp, env) = prepare_fixture("with-blobs-read", "with-blobs");
    let server =
        FakeModelServer::start(vec![anthropic_text_turn("seen again")]).expect("start server");
    write_models_anthropic(&env, &server);
    write_config(&env);
    let output = spawn(BIN, &env, &["--resume", "with-blobs", "-p", "again"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "with-blobs resume: {stderr}");
    let requests = server.requests();
    assert_eq!(requests.len(), 1);
    assert!(
        requests[0]
            .body_text
            .contains("\"media_type\":\"image/png\""),
        "the request should carry the PNG media type"
    );
    let expected = base64_encode(&PNG);
    assert!(
        requests[0].body_text.contains(&expected),
        "the request should carry the whole PNG as base64"
    );
    let events = read_events(&env, "with-blobs");
    let mut hashes = Vec::new();
    for event in &events {
        if body_type(event) != "ToolResult" {
            continue;
        }
        if let Some(content) = event["body"]["content"].as_array() {
            for block in content {
                if block["type"] == "Image" {
                    if let Some(hash) = block["blob"]["hash"].as_str() {
                        hashes.push(hash.to_string());
                    }
                }
            }
        }
    }
    assert!(!hashes.is_empty(), "no image blob reference in the log");
    for hash in hashes {
        let path = env
            .home
            .join("sessions")
            .join("with-blobs.blobs")
            .join(&hash);
        assert!(
            path.is_file(),
            "blob {hash} should still exist at {}",
            path.display()
        );
    }
    server.stop().assert_script_exactly_used();
}

#[test]
fn unsupported_version_rejected() {
    let (_tmp, env) = prepare_fixture("unsupported-read", "completed");
    let server = FakeModelServer::start(Vec::new()).expect("start server");
    write_models(&env, &server, 128_000);
    write_config(&env);
    let path = env.home.join("sessions").join("completed.jsonl");
    let text = std::fs::read_to_string(&path).expect("read the log");
    let lines: Vec<&str> = text.lines().collect();
    let last = *lines.last().expect("a last line");
    let replaced = last.replacen("{\"v\":1,\"seq\":", "{\"v\":2,\"seq\":", 1);
    assert_ne!(replaced, last, "the version marker should be there");
    let mut edited = String::new();
    for line in &lines[..lines.len() - 1] {
        edited.push_str(line);
        edited.push('\n');
    }
    edited.push_str(&replaced);
    edited.push('\n');
    std::fs::write(&path, &edited).expect("write the edited log");
    let output = spawn(BIN, &env, &["--resume", "completed", "-p", "x"]);
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(1),
        "unsupported version exit 1: {stderr}"
    );
    assert_eq!(
        stderr,
        "openagent: the session log has version 2, newer than this program supports; upgrade openagent\n"
    );
    let after = std::fs::read_to_string(&path).expect("read the log after");
    assert_eq!(after, edited);
    assert_eq!(server.requests().len(), 0);
    server.stop().assert_script_exactly_used();
}

#[test]
fn cost_accumulates_across_versions() {
    let (_tmp, env) = prepare_fixture("cost-read", "completed");
    let events = read_events(&env, "completed");
    let before: u64 = events
        .iter()
        .filter(|event| body_type(event) == "Usage")
        .map(|event| event["body"]["cost_micros"].as_u64().expect("cost_micros"))
        .sum();
    let server = FakeModelServer::start(vec![text_turn("again")]).expect("start server");
    write_models(&env, &server, 128_000);
    write_config(&env);
    let output = spawn(BIN, &env, &["--resume", "completed", "-p", "once more"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "cost resume: {stderr}");
    let events = read_events(&env, "completed");
    let after: u64 = events
        .iter()
        .filter(|event| body_type(event) == "Usage")
        .map(|event| event["body"]["cost_micros"].as_u64().expect("cost_micros"))
        .sum();
    assert_eq!(after, before + 10);
    let last = events
        .iter()
        .rev()
        .find(|event| body_type(event) == "Usage")
        .expect("a Usage event");
    assert_eq!(last["body"]["cost_micros"], 10);
    server.stop().assert_script_exactly_used();
}
