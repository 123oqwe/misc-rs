//! 验收 A4（`16-ci-and-gates.md#a4`）：一轮里模型同时调三个 `read` 和两个写同一个文件的 `write`。
//! 起真的 `openagent`，模型是假模型服务器（`11-cli.md#cli-tests-fake`），会话存储是真的 jsonl。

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
        let name = format!("a4-{label}-{}-{count}-{nanos}", std::process::id());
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

/// stdout 的文字，去掉 `\r`。
fn stdout_of(output: &Output) -> String {
    String::from_utf8(output.stdout.clone())
        .expect("stdout is UTF-8")
        .replace('\r', "")
}

/// stderr 的文字，去掉 `\r`。
fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
        .replace('\r', "")
}

/// 只回文字 `text` 的一轮。
fn text_turn(text: &str) -> FakeTurn {
    FakeTurn::sse(&[
        &format!("data: {{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{text}\"}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n",
        "data: [DONE]\n\n",
    ])
}

/// 一轮里一次调 5 个工具：三个 `read`（`a.txt`、`b.txt`、`c.txt`），两个写同一个文件的 `write`
/// （`first`、`second`）。5 个调用放进同一块 SSE 的 `tool_calls` 数组，`index` 0 到 4、`id` `call_1` 到 `call_5`。
fn five_calls_turn() -> FakeTurn {
    let calls = r#"data: {"id":"chatcmpl-2","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[{"index":0,"delta":{"role":"assistant","content":null,"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"read","arguments":"{\"path\":\"a.txt\"}"}},{"index":1,"id":"call_2","type":"function","function":{"name":"read","arguments":"{\"path\":\"b.txt\"}"}},{"index":2,"id":"call_3","type":"function","function":{"name":"read","arguments":"{\"path\":\"c.txt\"}"}},{"index":3,"id":"call_4","type":"function","function":{"name":"write","arguments":"{\"path\":\"same.txt\",\"content\":\"first\"}"}},{"index":4,"id":"call_5","type":"function","function":{"name":"write","arguments":"{\"path\":\"same.txt\",\"content\":\"second\"}"}}]},"finish_reason":null}]}

"#;
    FakeTurn::sse(&[
        calls,
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n",
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n",
        "data: [DONE]\n\n",
    ])
}

/// 读会话日志 `<home>/sessions/a4.jsonl`，按顺序交回全部事件。
fn read_events(env: &Env) -> Vec<Value> {
    let path = env.home.join("sessions").join("a4.jsonl");
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        let batch: Value = serde_json::from_str(line).expect("a JSON log line");
        for event in batch["events"].as_array().expect("events is an array") {
            events.push(event.clone());
        }
    }
    events
}

/// 带 5 个工具调用的那条 `AssistantMessage` 的 seq，以及按顺序的（工具名、调用编号）。
fn five_calls(events: &[Value]) -> (u64, Vec<(String, String)>) {
    for event in events {
        if event["body"]["type"].as_str() != Some("AssistantMessage") {
            continue;
        }
        let mut calls = Vec::new();
        for block in event["body"]["content"]
            .as_array()
            .expect("content is an array")
        {
            if block["type"].as_str() == Some("ToolCall") {
                calls.push((
                    block["name"].as_str().expect("tool name").to_string(),
                    block["id"].as_str().expect("tool call id").to_string(),
                ));
            }
        }
        if calls.len() == 5 {
            return (event["seq"].as_u64().expect("event seq"), calls);
        }
    }
    panic!("no AssistantMessage with five tool calls");
}

/// 调用 `call` 的 `ToolStarted` 事件的 seq。
fn started_seq(events: &[Value], call: &str) -> u64 {
    for event in events {
        if event["body"]["type"].as_str() == Some("ToolStarted")
            && event["body"]["call"].as_str() == Some(call)
        {
            return event["seq"].as_u64().expect("event seq");
        }
    }
    panic!("no ToolStarted for {call}");
}

/// 调用 `call` 的 `ToolResult` 事件的 seq 和状态。
fn result_of(events: &[Value], call: &str) -> (u64, String) {
    for event in events {
        if event["body"]["type"].as_str() == Some("ToolResult")
            && event["body"]["call"].as_str() == Some(call)
        {
            return (
                event["seq"].as_u64().expect("event seq"),
                event["body"]["status"]
                    .as_str()
                    .expect("result status")
                    .to_string(),
            );
        }
    }
    panic!("no ToolResult for {call}");
}

/// 调用 `call` 的 `ToolResult` 里所有 `Text` 块的文字拼起来。
fn result_content(events: &[Value], call: &str) -> String {
    for event in events {
        if event["body"]["type"].as_str() == Some("ToolResult")
            && event["body"]["call"].as_str() == Some(call)
        {
            let mut out = String::new();
            for block in event["body"]["content"]
                .as_array()
                .expect("content is an array")
            {
                if block["type"].as_str() == Some("Text") {
                    out.push_str(block["text"].as_str().expect("text block"));
                }
            }
            return out;
        }
    }
    panic!("no ToolResult for {call}");
}

#[test]
fn a4_parallel_reads_one_file() {
    let (_tmp, env) = prepare("parallel");
    std::fs::write(env.work.join("a.txt"), "a\n").expect("write a.txt");
    std::fs::write(env.work.join("b.txt"), "b\n").expect("write b.txt");
    std::fs::write(env.work.join("c.txt"), "c\n").expect("write c.txt");

    let server =
        FakeModelServer::start(vec![five_calls_turn(), text_turn("ok")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    // 第一次运行：三个 read 放行，两个 write 要批准，停在等批准。
    let output = spawn(&env, &["-p", "go", "--session-id", "a4"]);
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(2),
        "stops_for_approval: exit code should be 2; stderr: {stderr}"
    );
    let prefix = "openagent: waiting for approval at seq ";
    assert!(
        stderr.lines().any(|line| line.starts_with(prefix)),
        "stops_for_approval: stderr has a `waiting for approval at seq S;` line; stderr: {stderr}"
    );
    let stdout = stdout_of(&output);
    let prompts: Vec<&str> = stdout.split("[approval] call ").skip(1).collect();
    assert_eq!(
        prompts.len(),
        2,
        "stops_for_approval: exactly two approval prompts; stdout: {stdout}"
    );
    let (first_a, _) = five_calls(&read_events(&env));
    for i in 0..3 {
        let call = format!("c{first_a}_{i}");
        assert!(
            prompts.iter().all(|prompt| !prompt.contains(&call)),
            "stops_for_approval: read call {call} must not appear in approval prompts; stdout: {stdout}"
        );
    }
    let s: u64 = stderr
        .lines()
        .find(|line| line.starts_with(prefix))
        .expect("the waiting-for-approval stderr line")[prefix.len()..]
        .split(';')
        .next()
        .expect("the seq")
        .parse()
        .expect("a number");

    // 第二次运行：批准后跑完两个 write，模型再回一句 ok。
    let output = spawn(&env, &["--resume", "a4", "--approve", &s.to_string()]);
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(0),
        "reads_in_one_wave: exit code should be 0; stderr: {stderr}"
    );

    let events = read_events(&env);
    let (a, calls) = five_calls(&events);
    assert_eq!(
        calls
            .iter()
            .map(|(name, _)| name.as_str())
            .collect::<Vec<_>>(),
        vec!["read", "read", "read", "write", "write"],
        "writes_in_order: the five calls are three reads then two writes"
    );
    let expected_ids: Vec<String> = (0..5).map(|k| format!("c{a}_{k}")).collect();
    assert_eq!(
        calls.iter().map(|(_, id)| id.as_str()).collect::<Vec<_>>(),
        expected_ids.iter().map(String::as_str).collect::<Vec<_>>(),
        "writes_in_order: call ids are c{a}_0..c{a}_4"
    );

    let reads: Vec<&str> = calls[..3].iter().map(|(_, id)| id.as_str()).collect();
    let write3 = calls[3].1.as_str();
    let write4 = calls[4].1.as_str();

    // 三个 read 在同一波：三条 ToolStarted 都在任何一条 read 的 ToolResult 之前。
    let read_started: Vec<u64> = reads
        .iter()
        .copied()
        .map(|call| started_seq(&events, call))
        .collect();
    let read_result: Vec<u64> = reads
        .iter()
        .copied()
        .map(|call| result_of(&events, call).0)
        .collect();
    let max_started = read_started.iter().copied().max().expect("a max");
    let min_result = read_result.iter().copied().min().expect("a min");
    assert!(
        max_started < min_result,
        "reads_in_one_wave: all read ToolStarted before any read ToolResult (started {read_started:?}, results {read_result:?})"
    );

    // reads_in_one_wave：三个读的 status 都是 Ok，调用编号和结果对得上，内容等于文件原文。
    for (i, call) in reads.iter().enumerate() {
        let (_, status) = result_of(&events, call);
        assert_eq!(status, "Ok", "reads_in_one_wave: {call} status is Ok");
        let expected = format!("c{a}_{i}");
        assert_eq!(
            *call,
            expected.as_str(),
            "reads_in_one_wave: read index {i} call id is {expected}"
        );
        let started = events
            .iter()
            .filter(|event| {
                event["body"]["type"].as_str() == Some("ToolStarted")
                    && event["body"]["call"].as_str() == Some(*call)
            })
            .count();
        assert_eq!(
            started, 1,
            "reads_in_one_wave: exactly one ToolStarted for {call}"
        );
        let results = events
            .iter()
            .filter(|event| {
                event["body"]["type"].as_str() == Some("ToolResult")
                    && event["body"]["call"].as_str() == Some(*call)
            })
            .count();
        assert_eq!(
            results, 1,
            "reads_in_one_wave: exactly one ToolResult for {call}"
        );
    }
    assert_eq!(
        result_content(&events, reads[0]),
        "a\n",
        "reads_in_one_wave: a.txt content"
    );
    assert_eq!(
        result_content(&events, reads[1]),
        "b\n",
        "reads_in_one_wave: b.txt content"
    );
    assert_eq!(
        result_content(&events, reads[2]),
        "c\n",
        "reads_in_one_wave: c.txt content"
    );

    // 两个 write 串行：第二个的 ToolStarted 在第一个的 ToolResult 之后；两个都 Ok。
    let (write3_result, write3_status) = result_of(&events, write3);
    let write4_started = started_seq(&events, write4);
    assert!(
        write4_started > write3_result,
        "writes_in_order: {write4} ToolStarted after {write3} ToolResult"
    );
    assert_eq!(
        write3_status, "Ok",
        "writes_in_order: {write3} ToolResult is Ok"
    );
    let (_, write4_status) = result_of(&events, write4);
    assert_eq!(
        write4_status, "Ok",
        "writes_in_order: {write4} ToolResult is Ok"
    );

    // same.txt 是按调用顺序最后写的那个（second），没有交错；服务器正好收到 2 个请求。
    let content = std::fs::read_to_string(env.work.join("same.txt")).expect("read same.txt");
    assert_eq!(
        content, "second",
        "file_is_second: same.txt content is `second`"
    );
    assert_eq!(
        server.requests().len(),
        2,
        "file_is_second: the server received exactly 2 requests"
    );

    server.stop().assert_script_exactly_used();
}
