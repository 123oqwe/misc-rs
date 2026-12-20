//! 多步骤带一次工具失败的验收：read a、read 缺失的 b 得错误、read c、write out.txt、最后回文字。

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

/// 把 `config.toml` 写进全局目录（模型 `fake`、权限档 `ms`），并写 `<home>/profiles/ms.toml` 全部放行。
fn write_config(env: &Env) {
    std::fs::write(
        env.home.join("config.toml"),
        "model = \"fake\"\nprofile = \"ms\"\n",
    )
    .expect("write config.toml");
    std::fs::create_dir_all(env.home.join("profiles")).expect("create the profiles dir");
    std::fs::write(
        env.home.join("profiles").join("ms.toml"),
        "default = \"allow\"\n",
    )
    .expect("write ms.toml");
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

/// 读会话 `a1` 的日志，把每一批的事件按顺序铺平交回。
fn events_of(env: &Env) -> Vec<Value> {
    let path = env.home.join("sessions").join("ms1.jsonl");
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
fn multi_step_with_tool_error() {
    let (_tmp, env) = prepare("multi-step-tool-error");
    std::fs::write(env.work.join("a.txt"), "alpha\n").expect("write a.txt");
    std::fs::write(env.work.join("c.txt"), "gamma\n").expect("write c.txt");
    let server = FakeModelServer::start(vec![
        tool_turn("read", r#"{"path":"a.txt"}"#),
        tool_turn("read", r#"{"path":"b.txt"}"#),
        tool_turn("read", r#"{"path":"c.txt"}"#),
        tool_turn("write", r#"{"path":"out.txt","content":"alpha\ngamma\n"}"#),
        text_turn("all done"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env);

    let output = spawn(
        &env,
        &[
            "-p",
            "merge a and c into out.txt",
            "--session-id",
            "ms1",
        ],
    );
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(0),
        "multi_step_with_tool_error: exit_zero {stderr}"
    );

    let requests = server.requests();
    assert_eq!(
        requests.len(),
        5,
        "multi_step_with_tool_error: five_requests expected 5 requests"
    );

    let out = std::fs::read_to_string(env.work.join("out.txt")).expect("read out.txt");
    assert_eq!(
        out, "alpha\ngamma\n",
        "multi_step_with_tool_error: out_exact out.txt should be exact"
    );

    let events = events_of(&env);
    let results: Vec<&Value> = events
        .iter()
        .filter(|event| event["body"]["type"] == "ToolResult")
        .collect();
    assert_eq!(
        results.len(),
        4,
        "multi_step_with_tool_error: b_failed_once four ToolResults"
    );
    let statuses: Vec<&str> = results
        .iter()
        .map(|event| event["body"]["status"].as_str().expect("result status"))
        .collect();
    assert_eq!(
        statuses,
        vec!["Ok", "Error", "Ok", "Ok"],
        "multi_step_with_tool_error: b_failed_once statuses"
    );
    let err_text = results[1]["body"]["content"]
        .as_array()
        .expect("result content is an array")
        .iter()
        .filter(|block| block["type"] == "Text")
        .filter_map(|block| block["text"].as_str())
        .collect::<Vec<_>>()
        .join("\n\n");
    assert!(
        !err_text.is_empty(),
        "multi_step_with_tool_error: b_failed_once err_text is non-empty"
    );

    let tool_messages: Vec<&Value> = requests[2].body["messages"]
        .as_array()
        .expect("messages is an array")
        .iter()
        .filter(|message| message["role"] == "tool")
        .collect();
    assert_eq!(
        tool_messages.len(),
        2,
        "multi_step_with_tool_error: error_reaches_model two tool messages"
    );
    assert_eq!(
        tool_messages[1]["content"].as_str(),
        Some(err_text.as_str()),
        "multi_step_with_tool_error: error_reaches_model second tool content is err_text"
    );

    assert!(
        events.len() >= 2,
        "multi_step_with_tool_error: last_message at least two events"
    );
    let assistant = &events[events.len() - 2];
    let usage = &events[events.len() - 1];
    assert_eq!(
        assistant["body"]["type"], "AssistantMessage",
        "multi_step_with_tool_error: last_message second-to-last is AssistantMessage"
    );
    let content = assistant["body"]["content"]
        .as_array()
        .expect("last_message content is an array");
    assert_eq!(
        content.len(),
        1,
        "multi_step_with_tool_error: last_message one content block"
    );
    assert_eq!(
        content[0]["type"], "Text",
        "multi_step_with_tool_error: last_message block is Text"
    );
    assert_eq!(
        content[0]["text"], "all done",
        "multi_step_with_tool_error: last_message text is all done"
    );
    assert_eq!(
        usage["body"]["type"], "Usage",
        "multi_step_with_tool_error: last_message last event is Usage"
    );

    server.stop().assert_script_exactly_used();
}
