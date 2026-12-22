use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Output, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use agent_std::testkit::{FakeModelServer, FakeTurn};

const BIN: &str = env!("CARGO_BIN_EXE_openagent");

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
        let name = format!("interactive-{label}-{}-{count}-{nanos}", std::process::id());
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

struct Env {
    home: PathBuf,
    user: PathBuf,
    work: PathBuf,
}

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

/// 把 `models.toml` 写进全局目录，价格是每百万输入、输出各 1 元；每轮 1 个输入 1 个输出 token 花 2 微元。
fn write_models_priced(env: &Env, server: &FakeModelServer) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = 128000\n\
         price = {{ input = 1000000, output = 1000000, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n",
        server.base_url()
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

fn has_resumed_budget(env: &Env, id: &str) -> bool {
    let path = env.home.join("sessions").join(format!("{id}.jsonl"));
    let text = std::fs::read_to_string(&path).expect("read the session log");
    for line in text.lines() {
        let value: serde_json::Value = serde_json::from_str(line).expect("JSON line");
        for event in value["events"].as_array().expect("events is an array") {
            if event["body"]["type"] == "Resumed" && event["body"]["cause"]["type"] == "Budget" {
                return true;
            }
        }
    }
    false
}

fn write_config(env: &Env, model: &str) {
    std::fs::write(
        env.home.join("config.toml"),
        format!("model = \"{model}\"\n"),
    )
    .expect("write config.toml");
}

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

fn spawn_with_input(env: &Env, args: &[&str], input: &str) -> Output {
    let mut child = Command::new(BIN)
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn openagent");
    if let Some(mut stdin) = child.stdin.take() {
        let _ = stdin.write_all(input.as_bytes());
    }
    child.wait_with_output().expect("wait openagent")
}

fn spawn_with_bytes(env: &Env, args: &[&str], input: &[u8]) -> Output {
    let mut child = Command::new(BIN)
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn openagent");
    if let Some(mut stdin) = child.stdin.take() {
        let _ = stdin.write_all(input);
    }
    child.wait_with_output().expect("wait openagent")
}

fn stdout_of(output: &Output) -> String {
    String::from_utf8(output.stdout.clone())
        .expect("stdout is UTF-8")
        .replace('\r', "")
}

fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
        .replace('\r', "")
}

fn count(haystack: &str, needle: &str) -> usize {
    haystack.matches(needle).count()
}

fn sse_turn(chunks: &[String]) -> FakeTurn {
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

fn text_turn(text: &str) -> FakeTurn {
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{text}\"}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

fn tool_turn(name: &str, args: &str) -> FakeTurn {
    let escaped = args.replace('\\', "\\\\").replace('"', "\\\"");
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{{\"index\":0,\"id\":\"call_1\",\"type\":\"function\",\"function\":{{\"name\":\"{name}\",\"arguments\":\"{escaped}\"}}}}]}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

fn two_writes_turn() -> FakeTurn {
    let calls = concat!(
        r#"data: {"id":"chatcmpl-2","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[{"index":0,"delta":{"role":"assistant","content":null,"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"write","arguments":"{\"path\":\"a.txt\",\"content\":\"one\"}"}},{"index":1,"id":"call_2","type":"function","function":{"name":"write","arguments":"{\"path\":\"b.txt\",\"content\":\"two\"}"}}]},"finish_reason":null}]}"#,
        "\n\n"
    );
    sse_turn(&[
        calls.to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

fn auth_fail_turn() -> FakeTurn {
    FakeTurn::json(
        401,
        "{\"error\":{\"message\":\"invalid key\",\"type\":\"authentication_error\"}}",
    )
}

#[test]
fn yes_no() {
    assert_eq!(agent_cli::interactive::yes_no("y"), Some(true));
    assert_eq!(agent_cli::interactive::yes_no("Y"), Some(true));
    assert_eq!(agent_cli::interactive::yes_no("yes"), Some(true));
    assert_eq!(agent_cli::interactive::yes_no(" YES "), Some(true));
    assert_eq!(agent_cli::interactive::yes_no("n"), Some(false));
    assert_eq!(agent_cli::interactive::yes_no("No"), Some(false));
    assert_eq!(agent_cli::interactive::yes_no("no\n"), Some(false));
    assert_eq!(agent_cli::interactive::yes_no(""), None);
    assert_eq!(agent_cli::interactive::yes_no("maybe"), None);
    assert_eq!(agent_cli::interactive::yes_no("ye"), None);
    assert_eq!(agent_cli::interactive::yes_no("yess"), None);
}

#[test]
fn typed_ahead_line_is_not_an_answer() {
    assert!(!agent_cli::interactive::counts_as_answer(
        true,
        Duration::from_millis(0)
    ));
    assert!(!agent_cli::interactive::counts_as_answer(
        true,
        Duration::from_millis(99)
    ));
    assert!(agent_cli::interactive::counts_as_answer(
        true,
        Duration::from_millis(100)
    ));
    assert!(agent_cli::interactive::counts_as_answer(
        false,
        Duration::from_millis(0)
    ));
}

#[test]
fn two_turns() {
    let (_tmp, env) = prepare("two-turns");
    let server =
        FakeModelServer::start(vec![text_turn("one"), text_turn("two")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &[], "first\nsecond\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert_eq!(stdout, "> one\n> two\n> ");
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn crlf_and_blank_lines() {
    let (_tmp, env) = prepare("crlf-and-blank-lines");
    let server = FakeModelServer::start(vec![text_turn("ok")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &[], "\n   \nhi\r\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert_eq!(stdout, "> > > ok\n> ");
    let requests = server.requests();
    assert_eq!(requests.len(), 1);
    assert!(
        requests[0].body_text.contains("hi"),
        "{}",
        requests[0].body_text
    );
    assert!(
        !requests[0].body_text.contains("hi\\r"),
        "{}",
        requests[0].body_text
    );
    server.stop().assert_script_exactly_used();
}

#[test]
fn approve_y() {
    let (_tmp, env) = prepare("approve-y");
    let server = FakeModelServer::start(vec![
        tool_turn("write", r#"{"path":"a.txt","content":"hi"}"#),
        text_turn("done"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &[], "write it\ny\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert_eq!(
        std::fs::read_to_string(env.work.join("a.txt")).expect("read a.txt"),
        "hi"
    );
    assert!(stdout.contains("[approval] call c"), "{stdout}");
    assert!(stdout.contains(" wants to run write\n"), "{stdout}");
    assert_eq!(count(&stdout, "approve? [y/n] "), 1);
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn reject_n() {
    let (_tmp, env) = prepare("reject-n");
    let server = FakeModelServer::start(vec![
        tool_turn("write", r#"{"path":"a.txt","content":"hi"}"#),
        text_turn("ok"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &[], "write it\nn\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(!env.work.join("a.txt").exists());
    assert!(stdout.contains("] denied\n"), "{stdout}");
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn reask() {
    let (_tmp, env) = prepare("reask");
    let server = FakeModelServer::start(vec![
        tool_turn("write", r#"{"path":"a.txt","content":"hi"}"#),
        text_turn("done"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &[], "write it\nmaybe\nY\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert_eq!(count(&stdout, "approve? [y/n] "), 2);
    assert_eq!(count(&stdout, "[approval] call"), 1);
    assert_eq!(
        std::fs::read_to_string(env.work.join("a.txt")).expect("read a.txt"),
        "hi"
    );
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn eof_at_approval() {
    let (_tmp, env) = prepare("eof-at-approval");
    let server = FakeModelServer::start(vec![tool_turn(
        "write",
        r#"{"path":"a.txt","content":"hi"}"#,
    )])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &[], "write it\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(2), "{stderr}");
    assert!(!env.work.join("a.txt").exists(), "{stdout}");
    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn chat_is_not_approval() {
    let (_tmp, env) = prepare("chat-is-not-approval");
    let server = FakeModelServer::start(vec![tool_turn(
        "write",
        r#"{"path":"a.txt","content":"hi"}"#,
    )])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let first = spawn(&env, &["--session-id", "s1", "-p", "write it"]);
    let first_stderr = stderr_of(&first);
    assert_eq!(first.status.code(), Some(2), "{first_stderr}");

    let output = spawn_with_input(&env, &["--resume", "s1"], "yes do it\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(2), "{stderr}");
    assert_eq!(count(&stdout, "approve? [y/n] "), 2);
    assert!(!env.work.join("a.txt").exists(), "{stdout}");
    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn ended_and_budget() {
    {
        let (_tmp, env) = prepare("ended");
        let server = FakeModelServer::start(vec![text_turn("hi")]).expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let output = spawn(&env, &["--session-id", "s3", "-p", "hello"]);
        assert_eq!(output.status.code(), Some(0), "{}", stderr_of(&output));
        let output = spawn(&env, &["--resume", "s3", "--end"]);
        assert_eq!(output.status.code(), Some(8), "{}", stderr_of(&output));

        let output = spawn_with_input(&env, &["--resume", "s3"], "");
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(8), "{stderr}");
        assert_eq!(
            stderr.lines().last().expect("a last stderr line"),
            "openagent: session 's3' has ended"
        );
        assert_eq!(server.requests().len(), 1);
        server.stop().assert_script_exactly_used();
    }
    {
        let (_tmp, env) = prepare("budget");
        std::fs::write(env.work.join("a.txt"), "x").expect("write a.txt");
        let server = FakeModelServer::start(vec![tool_turn("read", r#"{"path":"a.txt"}"#)])
            .expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let output = spawn_with_input(&env, &["--max-steps", "1"], "read it\n");
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(5), "{stderr}");
        let first = stderr.lines().next().expect("a first stderr line");
        let id = first
            .strip_prefix("openagent: session ")
            .expect("first stderr line is the session line");
        assert!(agent_runtime::is_session_id(id), "{stderr}");
        assert_eq!(
            stderr.lines().last().expect("a last stderr line"),
            &format!(
                "openagent: session '{id}' stopped at its step limit; continue with --resume {id} --continue --max-steps <n>"
            )
        );
        assert_eq!(server.requests().len(), 1);
        server.stop().assert_script_exactly_used();
    }
}

#[test]
fn interrupted_then_continue() {
    let (_tmp, env) = prepare("interrupted-then-continue");
    let server =
        FakeModelServer::start(vec![auth_fail_turn(), text_turn("ok")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &[], "hi\nagain\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(stdout.contains("[error Auth] "), "{stdout}");
    assert!(stdout.ends_with("ok\n> "), "{stdout}");
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn interactive_cost_limit_hint() {
    let (_tmp, env) = prepare("interactive-cost-limit-hint");
    std::fs::write(env.work.join("a.txt"), "x").expect("write a.txt");
    let server = FakeModelServer::start(vec![tool_turn("read", r#"{"path":"a.txt"}"#)])
        .expect("start server");
    write_models_priced(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &["--max-cost", "0.000001"], "read it\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(5), "{stderr}");
    assert!(
        stdout.contains("[stopped: cost limit reached]\n"),
        "{stdout}"
    );
    let first = stderr.lines().next().expect("a first stderr line");
    let id = first
        .strip_prefix("openagent: session ")
        .expect("first stderr line is the session line");
    assert!(agent_runtime::is_session_id(id), "{stderr}");
    assert_eq!(
        stderr.lines().last().expect("a last stderr line"),
        &format!(
            "openagent: session '{id}' stopped at its cost limit; continue with --resume {id} --continue --max-cost <amount>"
        )
    );
    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn interactive_resume_budget() {
    let (_tmp, env) = prepare("interactive-resume-budget");
    std::fs::write(env.work.join("a.txt"), "x").expect("write a.txt");
    let server = FakeModelServer::start(vec![
        tool_turn("read", r#"{"path":"a.txt"}"#),
        text_turn("ok"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(
        &env,
        &["--session-id", "s1", "--max-steps", "1"],
        "read it\n",
    );
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(5), "{stderr}");
    assert_eq!(
        stderr.lines().last().expect("a last stderr line"),
        "openagent: session 's1' stopped at its step limit; continue with --resume s1 --continue --max-steps <n>"
    );
    assert_eq!(server.requests().len(), 1);

    let output = spawn_with_input(&env, &["--resume", "s1"], "");
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(5), "{stderr}");
    assert_eq!(
        stderr.lines().last().expect("a last stderr line"),
        "openagent: session 's1' stopped at its step limit; continue with --resume s1 --continue --max-steps <n>"
    );
    assert_eq!(server.requests().len(), 1);
    assert!(!has_resumed_budget(&env, "s1"));

    let output = spawn_with_input(&env, &["--resume", "s1", "--max-steps", "3"], "");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(stdout.contains("ok\n"), "{stdout}");
    assert!(!stderr.contains("stopped at its step limit"), "{stderr}");
    assert!(has_resumed_budget(&env, "s1"));
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn approve_each_ask_in_batch() {
    let (_tmp, env) = prepare("approve-each-ask-in-batch");
    let server =
        FakeModelServer::start(vec![two_writes_turn(), text_turn("done")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn_with_input(&env, &[], "write it\ny\nn\n");
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert_eq!(count(&stdout, "[approval] call"), 2, "{stdout}");
    assert_eq!(count(&stdout, "approve? [y/n] "), 2, "{stdout}");
    assert_eq!(
        std::fs::read_to_string(env.work.join("a.txt")).expect("read a.txt"),
        "one"
    );
    assert!(!env.work.join("b.txt").exists(), "{stdout}");
    assert!(stdout.contains("] denied\n"), "{stdout}");
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn invalid_utf8_input_bytes() {
    {
        let (_tmp, env) = prepare("invalid-utf8-prompt");
        let server = FakeModelServer::start(vec![text_turn("ok")]).expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let output = spawn_with_bytes(&env, &[], b"\xff\nhi\n");
        let stdout = stdout_of(&output);
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(0), "{stderr}");
        assert!(
            stderr.contains("openagent: input is not valid UTF-8"),
            "{stderr}"
        );
        assert!(stdout.ends_with("ok\n> "), "{stdout}");
        assert_eq!(server.requests().len(), 1);
        server.stop().assert_script_exactly_used();
    }
    {
        let (_tmp, env) = prepare("invalid-utf8-approval");
        let server = FakeModelServer::start(vec![
            tool_turn("write", r#"{"path":"a.txt","content":"hi"}"#),
            text_turn("done"),
        ])
        .expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let output = spawn_with_bytes(&env, &[], b"write it\n\xff\ny\n");
        let stdout = stdout_of(&output);
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(0), "{stderr}");
        assert!(
            stderr.contains("openagent: input is not valid UTF-8"),
            "{stderr}"
        );
        assert_eq!(count(&stdout, "approve? [y/n] "), 2, "{stdout}");
        assert_eq!(
            std::fs::read_to_string(env.work.join("a.txt")).expect("read a.txt"),
            "hi"
        );
        assert_eq!(server.requests().len(), 2);
        server.stop().assert_script_exactly_used();
    }
}
