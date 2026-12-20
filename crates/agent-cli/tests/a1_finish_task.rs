//! 验收 A1（`16-ci-and-gates.md#a1`）：一次性模式调一次 `read`、回一句文字，做完停在空闲。集成卡：只写测试。

use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_std::testkit::{FakeModelServer, FakeTurn};
use serde_json::Value;

/// 测试用的程序：设了 OA_BIN 就用它，没设就是 cargo 编出来的。
fn bin() -> String {
    std::env::var("OA_BIN").unwrap_or_else(|_| env!("CARGO_BIN_EXE_openagent").to_string())
}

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
            "a1-finish-task-{label}-{}-{count}-{nanos}",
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
fn write_config(env: &Env, model: &str) {
    std::fs::write(
        env.home.join("config.toml"),
        format!("model = \"{model}\"\n"),
    )
    .expect("write config.toml");
}

/// 起一次 `openagent`，等它退出。
fn spawn(env: &Env, args: &[&str]) -> Output {
    Command::new(bin())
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

/// 读会话 `a1` 的日志，把每一批的事件按顺序铺平交回。
fn events_of(env: &Env) -> Vec<Value> {
    let path = env.home.join("sessions").join("a1.jsonl");
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        let value: Value = serde_json::from_str(line).expect("a JSON line");
        for event in value["events"].as_array().expect("events is an array") {
            events.push(event.clone());
        }
    }
    events
}

#[test]
fn a1_finish_task() {
    let (_tmp, env) = prepare("a1-finish-task");
    std::fs::write(env.work.join("notes.txt"), "hello").expect("write notes.txt");
    let server = FakeModelServer::start(vec![
        tool_turn("read", r#"{"path":"notes.txt"}"#),
        text_turn("done"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["-p", "read notes.txt", "--session-id", "a1"]);

    // 用例：exit_zero —— 退出码 0。
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "exit_zero: {stderr}");

    // 用例：two_requests —— 服务器正好收到 2 个请求；第 2 个请求里带着 read 的结果 `hello`。
    let requests = server.requests();
    assert_eq!(requests.len(), 2, "two_requests: expected 2 requests");
    assert!(
        requests[1].body_text.contains("hello"),
        "two_requests: the second request should carry the read result; body: {}",
        requests[1].body_text
    );

    let events = events_of(&env);

    // 用例：tool_message_matches_call —— 第二个请求里助手 tool_calls[0].id 和最后一条 tool 消息的 tool_call_id 都等于日志里的调用编号，content 是 hello。
    let call = events
        .iter()
        .find_map(|event| {
            if event["body"]["type"] != "AssistantMessage" {
                return None;
            }
            event["body"]["content"]
                .as_array()?
                .iter()
                .find_map(|block| {
                    if block["type"] == "ToolCall" {
                        block["id"].as_str().map(str::to_string)
                    } else {
                        None
                    }
                })
        })
        .expect("tool_message_matches_call: a ToolCall block in the log");
    let messages = requests[1].body["messages"]
        .as_array()
        .expect("tool_message_matches_call: messages is an array");
    let assistant = messages
        .iter()
        .find(|message| message["role"] == "assistant" && message.get("tool_calls").is_some())
        .expect("tool_message_matches_call: an assistant message with tool_calls");
    assert_eq!(
        assistant["tool_calls"][0]["id"], call,
        "tool_message_matches_call: assistant tool_calls[0].id equals the call id"
    );
    let last = messages
        .last()
        .expect("tool_message_matches_call: a last message");
    assert_eq!(
        last["role"], "tool",
        "tool_message_matches_call: last message role is tool"
    );
    assert_eq!(
        last["tool_call_id"], call,
        "tool_message_matches_call: last message tool_call_id equals the call id"
    );
    assert_eq!(
        last["content"], "hello",
        "tool_message_matches_call: tool message content is hello"
    );

    // 用例：one_read_ok —— 日志里这个 read 调用正好一条 ToolStarted、一条 ToolResult，status 是 Ok。
    let started: Vec<&Value> = events
        .iter()
        .filter(|event| event["body"]["type"] == "ToolStarted")
        .collect();
    let results: Vec<&Value> = events
        .iter()
        .filter(|event| event["body"]["type"] == "ToolResult")
        .collect();
    assert_eq!(started.len(), 1, "one_read_ok: exactly one ToolStarted");
    assert_eq!(results.len(), 1, "one_read_ok: exactly one ToolResult");
    assert_eq!(
        results[0]["body"]["status"], "Ok",
        "one_read_ok: ToolResult status is Ok"
    );

    // 用例：ends_idle —— 日志的最后两条依次是 AssistantMessage（只有一块文字 done，没有工具调用）和 Usage；没有 Suspended。
    assert!(events.len() >= 2, "ends_idle: at least two events");
    let assistant = &events[events.len() - 2];
    let usage = &events[events.len() - 1];
    assert_eq!(
        assistant["body"]["type"], "AssistantMessage",
        "ends_idle: the second-to-last event is AssistantMessage"
    );
    let content = assistant["body"]["content"]
        .as_array()
        .expect("ends_idle: AssistantMessage content is an array");
    assert_eq!(
        content.len(),
        1,
        "ends_idle: AssistantMessage has exactly one content block"
    );
    assert_eq!(content[0]["type"], "Text", "ends_idle: the block is Text");
    assert_eq!(content[0]["text"], "done", "ends_idle: the text is 'done'");
    assert_eq!(
        usage["body"]["type"], "Usage",
        "ends_idle: the last event is Usage"
    );
    assert!(
        !events
            .iter()
            .any(|event| event["body"]["type"] == "Suspended"),
        "ends_idle: no Suspended event"
    );

    server.stop().assert_script_exactly_used();
}
