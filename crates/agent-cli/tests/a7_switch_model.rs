//! 验收 A7（`16-ci-and-gates.md#a7`）：同一个会话第一轮用模型 `fake`（openai_compat，服务器 A），
//! 续会话时用 `--model` 换成 `fake2`（anthropic，服务器 B），接着做完。
//! 起真的 `openagent` 子进程，模型是假模型服务器（STD7、D9），会话存储是真的 jsonl。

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
            "a7-switch-model-{label}-{}-{count}-{nanos}",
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

/// 把 `models.toml` 写进全局目录：`fake` 指向服务器 A（openai_compat），`fake2` 指向服务器 B（anthropic）。
fn write_models(env: &Env, server_a: &FakeModelServer, server_b: &FakeModelServer) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{a}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = 128000\n\
         price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n\
         \n\
         [models.fake2]\n\
         vendor = \"test\"\n\
         protocol = \"anthropic\"\n\
         id = \"fake-model-2\"\n\
         base_url = \"{b}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = 128000\n\
         price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n",
        a = server_a.base_url(),
        b = server_b.base_url(),
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

/// 把 `config.toml` 写进全局目录：默认模型 `fake`。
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

/// openai_compat 只回文字 `text` 的一轮。
fn text_turn(text: &str) -> FakeTurn {
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{text}\"}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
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

/// 读会话日志，把每一批里的事件按顺序摊平交回。
fn read_events(path: &Path) -> Vec<Value> {
    let bytes = std::fs::read(path).expect("read the session log");
    let text = String::from_utf8(bytes).expect("the session log is UTF-8");
    let mut events = Vec::new();
    for line in text.lines() {
        let line: Value = serde_json::from_str(line).expect("a log line is JSON");
        if let Some(list) = line["events"].as_array() {
            for event in list {
                events.push(event.clone());
            }
        }
    }
    events
}

/// 目录下所有 `.jsonl` 文件的路径。
fn list_jsonl(dir: &Path) -> Vec<PathBuf> {
    std::fs::read_dir(dir)
        .expect("read the sessions directory")
        .filter_map(|entry| entry.ok())
        .map(|entry| entry.path())
        .filter(|path| path.extension().is_some_and(|ext| ext == "jsonl"))
        .collect()
}

/// 事件里 `Custom{kind: "model_switch"}` 的下标。
fn model_switch_indices(events: &[Value]) -> Vec<usize> {
    events
        .iter()
        .enumerate()
        .filter(|(_, event)| {
            event["body"]["type"] == "Custom" && event["body"]["kind"] == "model_switch"
        })
        .map(|(index, _)| index)
        .collect()
}

#[test]
fn a7_switch_model() {
    let (_tmp, env) = prepare("run");
    let server_a = FakeModelServer::start(vec![text_turn("one")]).expect("start server A");
    let server_b =
        FakeModelServer::start(vec![anthropic_text_turn("two")]).expect("start server B");
    write_models(&env, &server_a, &server_b);
    write_config(&env);

    let first = spawn(&env, &["-p", "first", "--session-id", "a7"]);
    let log_path = env.home.join("sessions").join("a7.jsonl");
    let l1 = read_events(&log_path);

    let second = spawn(
        &env,
        &["--resume", "a7", "--model", "fake2", "-p", "second"],
    );
    let l2 = read_events(&log_path);

    // 用例 both_exit_zero：两次退出码都是 0。
    assert_eq!(
        first.status.code(),
        Some(0),
        "both_exit_zero: first run exits 0; stderr: {}",
        stderr_of(&first)
    );
    assert_eq!(
        second.status.code(),
        Some(0),
        "both_exit_zero: second run exits 0; stderr: {}",
        stderr_of(&second)
    );

    // 用例 second_server_sees_history：A、B 各正好 1 个请求；B 是 anthropic，消息带第一轮。
    let a_requests = server_a.requests();
    let b_requests = server_b.requests();
    assert_eq!(
        a_requests.len(),
        1,
        "second_server_sees_history: server A got exactly 1 request"
    );
    assert_eq!(
        b_requests.len(),
        1,
        "second_server_sees_history: server B got exactly 1 request"
    );
    assert!(
        b_requests[0].path.ends_with("/v1/messages"),
        "second_server_sees_history: server B uses the anthropic protocol, path {}",
        b_requests[0].path
    );
    assert_eq!(
        b_requests[0].body["messages"],
        serde_json::json!([
            {"role": "user", "content": [{"type": "text", "text": "first"}]},
            {"role": "assistant", "content": [{"type": "text", "text": "one"}]},
            {"role": "user", "content": [{"type": "text", "text": "second"}]}
        ]),
        "second_server_sees_history: B's request messages carry first + one + second"
    );

    // 用例 one_log：会话目录下正好一个 a7.jsonl；L1 是 L2 的开头；最后一条 AssistantMessage 是 two。
    let jsonl_files = list_jsonl(&env.home.join("sessions"));
    assert_eq!(
        jsonl_files.len(),
        1,
        "one_log: exactly one .jsonl under sessions"
    );
    assert_eq!(
        jsonl_files[0].file_name().and_then(|name| name.to_str()),
        Some("a7.jsonl"),
        "one_log: the only log file is a7.jsonl"
    );
    assert!(
        l2.len() >= l1.len(),
        "one_log: L2 has at least as many events as L1"
    );
    for (index, (a, b)) in l1.iter().zip(l2.iter()).enumerate() {
        assert_eq!(
            a, b,
            "one_log: event {index} of L1 is unchanged at the start of L2"
        );
    }
    let last_am = l2
        .iter()
        .rev()
        .find(|event| event["body"]["type"] == "AssistantMessage")
        .expect("one_log: L2 has an AssistantMessage");
    assert_eq!(
        last_am["body"]["content"],
        serde_json::json!([{"type": "Text", "text": "two"}]),
        "one_log: L2's last AssistantMessage is text 'two'"
    );

    // 用例 switch_recorded：L1 没有 model_switch；L2 在 L1 之后正好一条；B 请求体含 fake-model-2。
    assert!(
        model_switch_indices(&l1).is_empty(),
        "switch_recorded: L1 has no model_switch"
    );
    let switches = model_switch_indices(&l2);
    assert_eq!(
        switches.len(),
        1,
        "switch_recorded: L2 has exactly one model_switch Custom event"
    );
    assert!(
        switches[0] >= l1.len(),
        "switch_recorded: the model_switch appears after L1's events"
    );
    let switch = &l2[switches[0]];
    assert_eq!(
        switch["body"]["owner"], "runtime",
        "switch_recorded: model_switch owner is runtime"
    );
    assert_eq!(
        switch["body"]["kind"], "model_switch",
        "switch_recorded: model_switch kind is model_switch"
    );
    assert_eq!(
        switch["body"]["data"]["from"], "fake",
        "switch_recorded: model_switch data.from is fake"
    );
    assert_eq!(
        switch["body"]["data"]["to"], "fake2",
        "switch_recorded: model_switch data.to is fake2"
    );
    assert!(
        b_requests[0].body_text.contains("fake-model-2"),
        "switch_recorded: B's request body_text contains fake-model-2"
    );

    server_a.stop().assert_script_exactly_used();
    server_b.stop().assert_script_exactly_used();
}
