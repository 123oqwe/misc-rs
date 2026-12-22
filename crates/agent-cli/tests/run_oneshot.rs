//! 子进程端到端（`11-cli.md#cli-tests`）：起真的 `openagent`，模型是假模型服务器，会话存储是真的 jsonl。
//! 覆盖 `run.rs` 的接线：读环境、分派、list、sessions、诊断出口的入口，和一次性流程的完整路径。

use std::path::{Path, PathBuf};
use std::process::{Child, Command, Output, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_std::testkit::{FakeEnd, FakeModelServer, FakeTurn};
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
        let name = format!("run-oneshot-{label}-{}-{count}-{nanos}", std::process::id());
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

/// 起一次 `openagent`，不等它退出；stdout、stderr 都接管道。
fn spawn_child(env: &Env, args: &[&str]) -> Child {
    Command::new(BIN)
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn openagent")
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

/// 轮询假模型服务器，直到收到 `want` 个请求（每 20 毫秒一次，最多 10 秒）。
fn wait_for_requests(server: &FakeModelServer, want: usize) {
    let deadline = Instant::now() + Duration::from_secs(10);
    while server.requests().len() < want {
        assert!(
            Instant::now() < deadline,
            "timed out waiting for {want} request(s); got {}",
            server.requests().len()
        );
        std::thread::sleep(Duration::from_millis(20));
    }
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

/// 一直不回的一轮（测锁、测信号）。
fn stall_turn() -> FakeTurn {
    FakeTurn::sse(&[]).with_end(FakeEnd::StallAfter(0))
}

/// 认证失败的一轮。
fn auth_fail_turn() -> FakeTurn {
    FakeTurn::json(
        401,
        "{\"error\":{\"message\":\"invalid key\",\"type\":\"authentication_error\"}}",
    )
}

#[test]
fn text_run() {
    let (_tmp, env) = prepare("text-run");
    let server = FakeModelServer::start(vec![text_turn("Hello!")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["-p", "hi"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert_eq!(stdout, "Hello!\n");
    let first = stderr.lines().next().expect("a first stderr line");
    let id = first
        .strip_prefix("openagent: session ")
        .expect("first stderr line is the session line");
    assert!(agent_runtime::is_session_id(id), "{stderr}");

    let requests = server.requests();
    assert_eq!(requests.len(), 1);
    assert!(
        requests[0].path.ends_with("/chat/completions"),
        "{}",
        requests[0].path
    );
    assert_eq!(requests[0].header("authorization"), Some("Bearer test-key"));
    server.stop().assert_script_exactly_used();
}

#[test]
fn json_lines() {
    let (_tmp, env) = prepare("json-lines");
    let server = FakeModelServer::start(vec![text_turn("Hello!")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["--json", "-p", "hi"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(!stderr.contains("openagent: session"), "{stderr}");

    let lines: Vec<&str> = stdout.lines().collect();
    assert!(!lines.is_empty());
    let mut seqs: Vec<u64> = Vec::new();
    let mut settled = 0;
    for (i, line) in lines.iter().enumerate() {
        assert!(line.starts_with("{\"v\":1,"), "line {i}: {line}");
        let value: Value = serde_json::from_str(line).expect("a JSON line");
        assert_eq!(value["v"], 1);
        match value["type"].as_str() {
            Some("Event") => {
                seqs.push(value["event"]["seq"].as_u64().expect("event.seq"));
                if i == 0 {
                    assert_eq!(value["event"]["body"]["type"], "SessionStarted");
                }
            }
            Some("Settled") => {
                settled += 1;
                assert_eq!(i, lines.len() - 1, "Settled must be the last line");
                assert_eq!(value["status"], serde_json::json!({"type": "Idle"}));
            }
            Some("Lagged") => panic!("unexpected Lagged line: {line}"),
            Some("Progress") => {}
            other => panic!("unexpected line type {other:?}: {line}"),
        }
    }
    assert_eq!(settled, 1);
    for pair in seqs.windows(2) {
        assert!(pair[0] < pair[1], "event seq not increasing: {seqs:?}");
    }

    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn json_debug_stdout_clean() {
    let (_tmp, env) = prepare("json-debug-stdout-clean");
    let server = FakeModelServer::start(vec![text_turn("ok")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");
    let project_config = env.work.join(".open-agent").join("config.toml");
    std::fs::create_dir_all(env.work.join(".open-agent")).expect("create project config dir");
    std::fs::write(&project_config, "model = \"x\"\n").expect("write project config");

    let output = spawn(&env, &["--json", "--debug", "-p", "hi"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    let lines: Vec<&str> = stdout.lines().collect();
    assert!(!lines.is_empty(), "stdout is empty");
    for (i, line) in lines.iter().enumerate() {
        let value: Value = match serde_json::from_str(line) {
            Ok(value) => value,
            Err(err) => panic!("line {i} is not JSON: {line}: {err}"),
        };
        assert!(value.is_object(), "line {i}: {line}");
        assert_eq!(value["v"], 1, "line {i}: {line}");
    }
    let warning = format!(
        "openagent: warning: {} ignored: the project is not trusted",
        agent_runtime::os::display_path(&project_config)
    );
    assert!(stderr.contains(&warning), "stderr: {stderr}");
    let mut diagnostics = 0usize;
    for line in stderr.lines() {
        if !line.contains("openagent: warning:") {
            diagnostics += 1;
        }
    }
    assert!(diagnostics >= 1, "stderr: {stderr}");
    server.stop().assert_script_exactly_used();
}

#[test]
fn name_errors() {
    let (_tmp, env) = prepare("name-errors");
    let server = FakeModelServer::start(Vec::new()).expect("start server");

    // (a) 没有 config.toml：没有选模型。
    let output = spawn(&env, &["-p", "hi"]);
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    assert_eq!(
        stderr_of(&output),
        "openagent: no model selected: pass --model or set model in config.toml\n"
    );

    write_config(&env, "fake");

    // (b) 写了 --model，但名字表里没有。
    let output = spawn(&env, &["--model", "nope", "-p", "hi"]);
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    assert_eq!(
        stderr_of(&output),
        "openagent: unknown model 'nope' (see openagent list models)\n"
    );

    // (c) 写了 --profile，但名字表里没有。
    let output = spawn(&env, &["--profile", "nope", "-p", "hi"]);
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    assert_eq!(
        stderr_of(&output),
        "openagent: unknown permission profile 'nope' (see openagent list profiles)\n"
    );

    assert_eq!(server.requests().len(), 0);
    server.stop().assert_script_exactly_used();
}

#[test]
fn approve() {
    let (_tmp, env) = prepare("approve");
    let server = FakeModelServer::start(vec![
        tool_turn("write", r#"{"path":"a.txt","content":"hi"}"#),
        text_turn("done"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["--session-id", "s1", "--json", "-p", "write it"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(2), "{stderr}");
    let lines: Vec<&str> = stdout.lines().collect();
    let last: Value = serde_json::from_str(lines.last().expect("a last line")).expect("JSON");
    assert_eq!(last["type"], "Settled");
    assert_eq!(last["status"]["type"], "Suspended");
    assert_eq!(last["status"]["reason"]["type"], "Approval");
    let n = last["status"]["reason"]["of"].as_u64().expect("of");
    assert!(!env.work.join("a.txt").exists());
    assert_eq!(server.requests().len(), 1);

    let output = spawn(&env, &["--resume", "s1", "--approve", &n.to_string()]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert_eq!(
        std::fs::read_to_string(env.work.join("a.txt")).expect("read a.txt"),
        "hi"
    );
    assert!(stdout.contains("[result c"), "{stdout}");
    assert!(stdout.contains("] ok\n"), "{stdout}");
    assert!(stdout.ends_with("done\n"), "{stdout}");
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn reject() {
    let (_tmp, env) = prepare("reject");
    let server = FakeModelServer::start(vec![
        tool_turn("write", r#"{"path":"a.txt","content":"hi"}"#),
        text_turn("ok"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["--session-id", "s1", "--json", "-p", "write it"]);
    assert_eq!(output.status.code(), Some(2));
    let stdout = stdout_of(&output);
    let lines: Vec<&str> = stdout.lines().collect();
    let last: Value = serde_json::from_str(lines.last().expect("a last line")).expect("JSON");
    let n = last["status"]["reason"]["of"].as_u64().expect("of");

    let output = spawn(&env, &["--resume", "s1", "--reject", &n.to_string()]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(!env.work.join("a.txt").exists());
    assert!(stdout.contains("] denied\n"), "{stdout}");
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn approval_prompt_and_wrong_seq() {
    let (_tmp, env) = prepare("approval-prompt");
    let server = FakeModelServer::start(vec![tool_turn(
        "write",
        r#"{"path":"a.txt","content":"hi"}"#,
    )])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["--session-id", "s1", "-p", "write it"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(2), "{stderr}");
    assert!(stdout.contains("[approval] call c"), "{stdout}");
    assert!(
        stdout.contains(" wants to run write\n  reason: "),
        "{stdout}"
    );
    assert!(stdout.contains("  args:\n    {\n"), "{stdout}");

    let last_line = stderr.lines().last().expect("a last stderr line");
    let prefix = "openagent: waiting for approval at seq ";
    assert!(last_line.starts_with(prefix), "{last_line}");
    let rest = &last_line[prefix.len()..];
    let n_text = rest.split(';').next().expect("the seq");
    let n: u64 = n_text.parse().expect("a number");
    assert_eq!(
        last_line,
        &format!(
            "openagent: waiting for approval at seq {n}; continue with --resume s1 --approve {n} or --reject {n}"
        )
    );

    let wrong = n + 100;
    let output = spawn(&env, &["--resume", "s1", "--approve", &wrong.to_string()]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(2), "{stderr}");
    assert_eq!(
        stderr.lines().last().expect("a last stderr line"),
        &format!("openagent: session 's1' is waiting for approval at seq {n}, not {wrong}")
    );

    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn auth_failure_class() {
    let (_tmp, env) = prepare("auth-failure");
    let server = FakeModelServer::start(vec![auth_fail_turn()]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["--json", "-p", "hi"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(6), "{stderr}");
    let lines: Vec<&str> = stdout.lines().collect();
    let last: Value = serde_json::from_str(lines.last().expect("a last line")).expect("JSON");
    assert_eq!(last["type"], "Settled");
    assert_eq!(last["status"]["type"], "Interrupted");
    assert_eq!(
        last["status"]["cause"],
        serde_json::json!({"type": "Failed", "class": "Auth"})
    );
    let of = last["status"]["of"].as_u64().expect("of");

    let mut found = false;
    for line in &lines {
        let value: Value = serde_json::from_str(line).expect("JSON");
        if value["type"] == "Event"
            && value["event"]["body"]["type"] == "Suspended"
            && value["event"]["seq"].as_u64() == Some(of)
        {
            assert_eq!(value["event"]["body"]["reason"]["cause"]["class"], "Auth");
            found = true;
        }
    }
    assert!(found, "no Suspended event with seq {of}");

    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn budget_then_raise() {
    let (_tmp, env) = prepare("budget-then-raise");
    std::fs::write(env.work.join("a.txt"), "x").expect("write a.txt");
    let server = FakeModelServer::start(vec![
        tool_turn("read", r#"{"path":"a.txt"}"#),
        text_turn("ok"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(
        &env,
        &["--session-id", "s2", "--max-steps", "1", "-p", "read it"],
    );
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(5), "{stderr}");
    assert!(
        stdout.contains("[stopped: step limit reached]\n"),
        "{stdout}"
    );
    assert_eq!(
        stderr.lines().last().expect("a last stderr line"),
        "openagent: session 's2' stopped at its step limit; continue with --resume s2 --continue --max-steps <n>"
    );
    assert_eq!(server.requests().len(), 1);

    let output = spawn(&env, &["--resume", "s2", "--continue", "--max-steps", "3"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(stdout.ends_with("ok\n"), "{stdout}");
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn end_and_not_found() {
    let (_tmp, env) = prepare("end-and-not-found");
    let server = FakeModelServer::start(vec![text_turn("hi")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["--session-id", "s3", "-p", "hello"]);
    assert_eq!(output.status.code(), Some(0), "{}", stderr_of(&output));

    let output = spawn(&env, &["--resume", "s3", "--end"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(8), "{stderr}");
    assert_eq!(stdout, "[session ended]\n");

    let output = spawn(&env, &["--resume", "s3", "-p", "again"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(8), "{stderr}");
    assert_eq!(
        stderr.lines().last().expect("a last stderr line"),
        "openagent: session 's3' has ended"
    );

    let output = spawn(&env, &["--resume", "nope", "-p", "x"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(1), "{stderr}");
    assert_eq!(
        stderr,
        format!(
            "openagent: session 'nope' not found in {}\n",
            agent_runtime::os::display_path(&env.home.join("sessions"))
        )
    );

    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn locked() {
    let (_tmp, env) = prepare("locked");
    let server = FakeModelServer::start(vec![stall_turn()]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let mut a = spawn_child(&env, &["--session-id", "s4", "-p", "hi"]);
    wait_for_requests(&server, 1);

    let output = spawn(&env, &["--resume", "s4", "--continue"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(7), "{stderr}");
    assert_eq!(
        stderr,
        "openagent: session 's4' is open in another process\n"
    );

    a.kill().expect("kill A");
    a.wait().expect("wait A");

    server.stop().assert_script_exactly_used();
}

#[test]
fn list_and_sessions() {
    let (_tmp, env) = prepare("list-and-sessions");
    let server = FakeModelServer::start(vec![text_turn("hi")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["list", "profiles"]);
    assert_eq!(output.status.code(), Some(0));
    assert_eq!(
        stdout_of(&output),
        "default  builtin:profiles/default.toml\nreadonly  builtin:profiles/readonly.toml\n"
    );

    let output = spawn(&env, &["list", "nosuch"]);
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    assert_eq!(
        stderr_of(&output),
        "openagent: unknown table 'nosuch' (tables: commands, compactors, envs, extensions, mcp, models, profiles, prompts, providers, roles, skills, stores, tools)\n"
    );

    let output = spawn(&env, &["list", "roles"]);
    assert_eq!(output.status.code(), Some(0));
    assert_eq!(stdout_of(&output), "");

    let output = spawn(&env, &["--session-id", "s5", "-p", "hello"]);
    assert_eq!(output.status.code(), Some(0), "{}", stderr_of(&output));

    let output = spawn(&env, &["sessions"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(stdout.starts_with("s5  "), "{stdout}");
    let work_real = agent_runtime::os::real_path(&env.work).expect("real work");
    let suffix = format!("  {}\n", agent_runtime::os::display_path(&work_real));
    assert!(stdout.ends_with(&suffix), "{stdout:?} vs suffix {suffix:?}");
    let middle = &stdout["s5  ".len()..stdout.len() - suffix.len()];
    assert!(is_timestamp(middle), "{middle:?}");

    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

/// `YYYY-MM-DDTHH:MM:SSZ`（20 个字符）。
fn is_timestamp(text: &str) -> bool {
    let b = text.as_bytes();
    b.len() == 20
        && b[4] == b'-'
        && b[7] == b'-'
        && b[10] == b'T'
        && b[13] == b':'
        && b[16] == b':'
        && b[19] == b'Z'
        && b[..4].iter().all(|c| c.is_ascii_digit())
        && b[5..7].iter().all(|c| c.is_ascii_digit())
        && b[8..10].iter().all(|c| c.is_ascii_digit())
        && b[11..13].iter().all(|c| c.is_ascii_digit())
        && b[14..16].iter().all(|c| c.is_ascii_digit())
        && b[17..19].iter().all(|c| c.is_ascii_digit())
}

#[test]
fn config_error_prefix() {
    let (_tmp, env) = prepare("config-error-prefix");
    let server = FakeModelServer::start(Vec::new()).expect("start server");
    std::fs::write(env.home.join("config.toml"), "model = \n").expect("write config.toml");

    let output = spawn(&env, &["-p", "hi"]);
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    let stderr = stderr_of(&output);
    assert_eq!(stderr.lines().count(), 1, "{stderr}");
    assert!(stderr.starts_with("openagent: config error: "), "{stderr}");

    let output = spawn(&env, &["list", "models"]);
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    let stderr = stderr_of(&output);
    assert_eq!(stderr.lines().count(), 1, "{stderr}");
    assert!(stderr.starts_with("openagent: config error: "), "{stderr}");

    assert_eq!(server.requests().len(), 0);
    server.stop().assert_script_exactly_used();
}

#[test]
fn exit_hints_and_json_silence() {
    {
        let (_tmp, env) = prepare("hints-interrupted");
        let server = FakeModelServer::start(vec![auth_fail_turn()]).expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let output = spawn(&env, &["--session-id", "s1", "-p", "hi"]);
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(6), "{stderr}");
        assert_eq!(
            stderr.lines().last().expect("a last stderr line"),
            "openagent: session 's1' was interrupted; continue with --resume s1 --continue"
        );
        assert_eq!(server.requests().len(), 1);
        server.stop().assert_script_exactly_used();
    }
    {
        let (_tmp, env) = prepare("hints-interrupted-json");
        let server = FakeModelServer::start(vec![auth_fail_turn()]).expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let output = spawn(&env, &["--json", "--session-id", "s1", "-p", "hi"]);
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(6), "{stderr}");
        assert!(!stderr.contains("continue with"), "{stderr}");
        assert_eq!(server.requests().len(), 1);
        server.stop().assert_script_exactly_used();
    }
    {
        let (_tmp, env) = prepare("hints-cost");
        std::fs::write(env.work.join("a.txt"), "x").expect("write a.txt");
        let server = FakeModelServer::start(vec![tool_turn("read", r#"{"path":"a.txt"}"#)])
            .expect("start server");
        write_models_priced(&env, &server);
        write_config(&env, "fake");

        let output = spawn(
            &env,
            &[
                "--session-id",
                "s4",
                "--max-cost",
                "0.000001",
                "-p",
                "read it",
            ],
        );
        let stdout = stdout_of(&output);
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(5), "{stderr}");
        assert!(
            stdout.contains("[stopped: cost limit reached]\n"),
            "{stdout}"
        );
        assert_eq!(
            stderr.lines().last().expect("a last stderr line"),
            "openagent: session 's4' stopped at its cost limit; continue with --resume s4 --continue --max-cost <amount>"
        );
        assert_eq!(server.requests().len(), 1);
        server.stop().assert_script_exactly_used();
    }
    {
        let (_tmp, env) = prepare("hints-cost-json");
        std::fs::write(env.work.join("a.txt"), "x").expect("write a.txt");
        let server = FakeModelServer::start(vec![tool_turn("read", r#"{"path":"a.txt"}"#)])
            .expect("start server");
        write_models_priced(&env, &server);
        write_config(&env, "fake");

        let output = spawn(
            &env,
            &[
                "--json",
                "--session-id",
                "s5",
                "--max-cost",
                "0.000001",
                "-p",
                "read it",
            ],
        );
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(5), "{stderr}");
        assert!(!stderr.contains("continue with"), "{stderr}");
        assert_eq!(server.requests().len(), 1);
        server.stop().assert_script_exactly_used();
    }
}

#[test]
fn prompt_after_interrupt_resumes() {
    let (_tmp, env) = prepare("prompt-after-interrupt-resumes");
    let server =
        FakeModelServer::start(vec![auth_fail_turn(), text_turn("ok")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = spawn(&env, &["--session-id", "s1", "-p", "hi"]);
    assert_eq!(output.status.code(), Some(6), "{}", stderr_of(&output));

    let output = spawn(&env, &["--resume", "s1", "-p", "again"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(stdout.contains("ok\n"), "{stdout}");
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn resume_budget_with_new_limits() {
    {
        let (_tmp, env) = prepare("resume-budget-send");
        std::fs::write(env.work.join("a.txt"), "x").expect("write a.txt");
        let server = FakeModelServer::start(vec![
            tool_turn("read", r#"{"path":"a.txt"}"#),
            text_turn("ok"),
        ])
        .expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let output = spawn(
            &env,
            &["--session-id", "s2", "--max-steps", "1", "-p", "read it"],
        );
        assert_eq!(output.status.code(), Some(5), "{}", stderr_of(&output));
        assert_eq!(server.requests().len(), 1);

        let output = spawn(&env, &["--resume", "s2", "-p", "go", "--max-steps", "3"]);
        let stdout = stdout_of(&output);
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(0), "{stderr}");
        assert!(stdout.contains("ok\n"), "{stdout}");
        assert_eq!(server.requests().len(), 2);
        server.stop().assert_script_exactly_used();
    }
    {
        let (_tmp, env) = prepare("resume-budget-approve");
        let server = FakeModelServer::start(vec![
            tool_turn("write", r#"{"path":"a.txt","content":"hi"}"#),
            text_turn("ok"),
        ])
        .expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let output = spawn(
            &env,
            &["--session-id", "s3", "--max-steps", "1", "-p", "write"],
        );
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(2), "{stderr}");
        let prefix = "openagent: waiting for approval at seq ";
        let n: u64 = stderr
            .lines()
            .find(|line| line.starts_with(prefix))
            .expect("the waiting-for-approval stderr line")[prefix.len()..]
            .split(';')
            .next()
            .expect("the seq")
            .parse()
            .expect("a number");
        assert_eq!(server.requests().len(), 1);

        let output = spawn(
            &env,
            &[
                "--resume",
                "s3",
                "--approve",
                &n.to_string(),
                "--max-steps",
                "3",
            ],
        );
        let stdout = stdout_of(&output);
        let stderr = stderr_of(&output);
        assert_eq!(output.status.code(), Some(0), "{stderr}");
        assert!(stdout.contains("ok\n"), "{stdout}");
        assert_eq!(
            std::fs::read_to_string(env.work.join("a.txt")).expect("read a.txt"),
            "hi"
        );
        assert_eq!(server.requests().len(), 2);
        server.stop().assert_script_exactly_used();
    }
}

#[test]
fn loopback_ignores_proxy_env() {
    let (_tmp, env) = prepare("loopback-ignores-proxy-env");
    let server = FakeModelServer::start(vec![text_turn("Hello!")]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let output = Command::new(BIN)
        .args(["-p", "hi"])
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .env("HTTP_PROXY", "http://127.0.0.1:9")
        .env("HTTPS_PROXY", "http://127.0.0.1:9")
        .env("ALL_PROXY", "http://127.0.0.1:9")
        .env_remove("NO_PROXY")
        .env_remove("no_proxy")
        .output()
        .expect("run openagent");
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn ten_processes_share_one_home() {
    let (_tmp, env) = prepare("ten-processes-share-one-home");
    let turn = text_turn("ok");
    let server = FakeModelServer::start(vec![turn; 10]).expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");
    assert!(
        !env.home.join("sessions").exists(),
        "sessions directory must not exist before the run"
    );

    let mut children: Vec<Child> = (0..10).map(|_| spawn_child(&env, &["-p", "hi"])).collect();
    let mut outputs = Vec::new();
    for child in children.drain(..) {
        outputs.push(child.wait_with_output().expect("wait openagent"));
    }
    for (i, output) in outputs.iter().enumerate() {
        let stderr = stderr_of(output);
        assert_eq!(output.status.code(), Some(0), "process {i}: {stderr}");
    }

    let output = spawn(&env, &["sessions"]);
    let stdout = stdout_of(&output);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    let ids: Vec<&str> = stdout
        .lines()
        .map(|line| line.split("  ").next().expect("session id"))
        .collect();
    assert_eq!(ids.len(), 10, "{stdout}");
    let mut distinct = ids.clone();
    distinct.sort();
    distinct.dedup();
    assert_eq!(distinct.len(), 10, "{stdout}");

    for id in &ids {
        let path = env.home.join("sessions").join(format!("{id}.jsonl"));
        let text = std::fs::read_to_string(&path)
            .unwrap_or_else(|e| panic!("read {}: {e}", path.display()));
        let mut seqs: Vec<u64> = Vec::new();
        for (i, line) in text.lines().enumerate() {
            let value: Value = serde_json::from_str(line)
                .unwrap_or_else(|e| panic!("{id} line {i} is not JSON: {line}: {e}"));
            for event in value["events"].as_array().expect("events is an array") {
                seqs.push(event["seq"].as_u64().expect("event.seq"));
            }
        }
        let want: Vec<u64> = (1..=seqs.len() as u64).collect();
        assert_eq!(seqs, want, "session {id} seq is not continuous from 1");
    }
    assert_eq!(server.requests().len(), 10);
    server.stop().assert_script_exactly_used();
}
