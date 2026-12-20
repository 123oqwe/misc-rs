//! 停止信号的端到端（`11-cli.md#cli-tests-spawn`、`11-cli.md#cli-tests-fake`）：起真的 `openagent` 子进程，
//! 发 SIGINT、SIGTERM，验证「第一次停、第二次直接退出」的路径。只在 Unix 上跑。

use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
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
        let name = format!(
            "os-run-signals-{label}-{}-{count}-{nanos}",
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

/// 等子进程在 `timeout` 内退出；超时返回 `None`。
fn wait_exit(child: &mut Child, timeout: Duration) -> Option<std::process::ExitStatus> {
    let deadline = Instant::now() + timeout;
    loop {
        if let Some(status) = child.try_wait().expect("try_wait") {
            return Some(status);
        }
        if Instant::now() >= deadline {
            return None;
        }
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// 读光子进程的 stdout、stderr（都在退出之后调），去掉 `\r`。
fn drain(child: &mut Child) -> (String, String) {
    let mut out = String::new();
    let mut err = String::new();
    if let Some(mut stdout) = child.stdout.take() {
        stdout.read_to_string(&mut out).expect("read stdout");
    }
    if let Some(mut stderr) = child.stderr.take() {
        stderr.read_to_string(&mut err).expect("read stderr");
    }
    (out.replace('\r', ""), err.replace('\r', ""))
}

/// 给 `pid` 发一个信号。
fn kill(signal: &str, pid: u32) {
    let status = Command::new("kill")
        .args([signal, &pid.to_string()])
        .status()
        .expect("run kill");
    assert!(status.success(), "kill {signal} {pid} failed: {status}");
}

/// 一直不回的一轮。
fn stall_turn() -> FakeTurn {
    FakeTurn::sse(&[]).with_end(FakeEnd::StallAfter(0))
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


/// 一行 JSON 输出里的 Settled 状态；最后一行不是 Settled 就失败。
fn settled_status(stdout: &str) -> Value {
    let mut status = Value::Null;
    let mut last_type = Value::Null;
    for line in stdout.lines() {
        let value: Value = serde_json::from_str(line).expect("a JSON line");
        last_type = value["type"].clone();
        if value["type"] == "Settled" {
            status = value["status"].clone();
        }
    }
    assert_eq!(last_type, "Settled", "the last line must be Settled");
    status
}

#[cfg(unix)]
#[test]
fn unix_signals() {
    // (a) SIGINT：立刻停。
    {
        let (_tmp, env) = prepare("sigint");
        let server = FakeModelServer::start(vec![stall_turn()]).expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let mut child = spawn_child(&env, &["--json", "-p", "hi"]);
        wait_for_requests(&server, 1);
        kill("-INT", child.id());
        let exit = wait_exit(&mut child, Duration::from_secs(10)).expect("(a): no exit in 10s");
        assert_eq!(exit.code(), Some(6), "(a)");
        let (stdout, _stderr) = drain(&mut child);
        let status = settled_status(&stdout);
        assert_eq!(status["type"], "Interrupted");
        assert_eq!(status["cause"], serde_json::json!({"type": "Cancelled"}));
        assert!(status["of"].is_number());

        server.stop().assert_script_exactly_used();
    }

    // (b) SIGTERM：第一次是 Graceful（等在途的模型调用），第二次直接退出。
    {
        let (_tmp, env) = prepare("sigterm");
        let server = FakeModelServer::start(vec![stall_turn()]).expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let mut child = spawn_child(&env, &["--json", "-p", "hi"]);
        wait_for_requests(&server, 1);
        kill("-TERM", child.id());
        std::thread::sleep(Duration::from_millis(300));
        assert!(
            child.try_wait().expect("try_wait").is_none(),
            "(b): exited after the first TERM"
        );
        kill("-TERM", child.id());
        let exit = wait_exit(&mut child, Duration::from_secs(10)).expect("(b): no exit in 10s");
        assert_eq!(exit.code(), Some(6), "(b)");
        let (stdout, _stderr) = drain(&mut child);
        let status = settled_status(&stdout);
        assert_eq!(status["cause"]["type"], "Cancelled");

        server.stop().assert_script_exactly_used();
    }
}

#[cfg(unix)]
#[test]
fn unix_term_pause_then_continue() {
    {
        let (_tmp, env) = prepare("term-pause");
        let server = FakeModelServer::start(vec![text_turn("ok").with_delays(3000, 0)])
            .expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let mut child = spawn_child(&env, &["--session-id", "s5", "-p", "hi"]);
        wait_for_requests(&server, 1);
        kill("-TERM", child.id());
        let exit =
            wait_exit(&mut child, Duration::from_secs(10)).expect("term-pause: no exit in 10s");
        assert_eq!(exit.code(), Some(4), "term-pause");
        let (_stdout, stderr) = drain(&mut child);
        assert_eq!(
            stderr.lines().last().expect("a last stderr line"),
            "openagent: session 's5' is paused; continue with --resume s5 --continue"
        );

        let mut second = spawn_child(&env, &["--resume", "s5", "--continue"]);
        let exit2 = wait_exit(&mut second, Duration::from_secs(10))
            .expect("term-pause: continue no exit in 10s");
        assert_eq!(exit2.code(), Some(0), "term-pause: continue");
        let _ = drain(&mut second);
        assert_eq!(server.requests().len(), 1);
        server.stop().assert_script_exactly_used();
    }
    {
        let (_tmp, env) = prepare("term-json");
        let server = FakeModelServer::start(vec![text_turn("ok").with_delays(3000, 0)])
            .expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let mut child = spawn_child(&env, &["--json", "--session-id", "s5", "-p", "hi"]);
        wait_for_requests(&server, 1);
        kill("-TERM", child.id());
        let exit =
            wait_exit(&mut child, Duration::from_secs(10)).expect("term-json: no exit in 10s");
        assert_eq!(exit.code(), Some(4), "term-json");
        let (_stdout, stderr) = drain(&mut child);
        assert!(!stderr.contains("continue with"), "{stderr}");
        server.stop().assert_script_exactly_used();
    }
}
