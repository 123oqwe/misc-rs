//! A2 的 Unix 补充（`16-ci-and-gates.md#a2`）：第一段换成真程序加真信号。只在 Unix 上跑。

use std::io::Read;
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
        let name = format!(
            "os-a2-stop-resume-{label}-{}-{count}-{nanos}",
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

/// 把 `models.toml` 写进全局目录，模型条目 `fake` 指向假模型服务器。密钥写 `CARGO_PKG_NAME`（`11-cli.md` 那 10 步第 2 步）。
fn write_models(env: &Env, server: &FakeModelServer) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"CARGO_PKG_NAME\" }}\n\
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

/// 给 `pid` 发一个信号（直接起 `kill` 程序，不经 shell）。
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

/// 只回文字 `finished` 的一轮。
fn finished_turn() -> FakeTurn {
    FakeTurn::sse(&[
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":\"finished\"},\"finish_reason\":null}]}\n\n",
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n",
        "data: [DONE]\n\n",
    ])
}

/// 会话日志的原文和按顺序摊平的全部事件。
struct Log {
    text: String,
    events: Vec<Value>,
}

/// 读 `<home>/sessions/a2.jsonl`，一批一行（`08-std-store-env.md#jsonl-line`）。
fn read_log(env: &Env) -> Log {
    let path = env.home.join("sessions").join("a2.jsonl");
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        let value: Value = serde_json::from_str(line).expect("a JSON log line");
        if let Some(list) = value["events"].as_array() {
            events.extend(list.iter().cloned());
        }
    }
    Log { text, events }
}

#[cfg(unix)]
#[test]
fn os_a2_stop_resume() {
    let (_tmp, env) = prepare("signals");

    // sigint_exit_six：起真程序，模型调用进行中发 SIGINT，退出码 6。
    let server1 = FakeModelServer::start(vec![stall_turn()]).expect("start the first server");
    write_models(&env, &server1);
    write_config(&env);

    let mut child = spawn_child(&env, &["-p", "start", "--session-id", "a2"]);
    wait_for_requests(&server1, 1);
    kill("-INT", child.id());
    let exit = wait_exit(&mut child, Duration::from_secs(10))
        .expect("sigint_exit_six: the child did not exit in 10s");
    assert_eq!(exit.code(), Some(6), "sigint_exit_six");
    let (_out, _err) = drain(&mut child);

    let l1 = read_log(&env);
    let suspended = l1.events.iter().any(|event| {
        event["body"]["type"] == "Suspended"
            && event["body"]["reason"]["type"] == "Interrupted"
            && event["body"]["reason"]["cause"]["type"] == "Cancelled"
    });
    assert!(
        suspended,
        "sigint_exit_six: no Suspended{{Interrupted{{Cancelled}}}}"
    );
    assert_eq!(server1.requests().len(), 1, "sigint_exit_six");

    // sigint_then_continue：换一个回文字 `finished` 的服务器，`--resume a2 --continue`。
    let server2 = FakeModelServer::start(vec![finished_turn()]).expect("start the second server");
    write_models(&env, &server2);

    let output = spawn(&env, &["--resume", "a2", "--continue"]);
    assert_eq!(
        output.status.code(),
        Some(0),
        "sigint_then_continue: {}",
        stderr_of(&output)
    );

    let l2 = read_log(&env);
    assert!(
        l2.text.starts_with(&l1.text),
        "sigint_then_continue: L1 is not an exact prefix of L2"
    );
    assert_eq!(server2.requests().len(), 1, "sigint_then_continue");

    server1.stop().assert_script_exactly_used();
    server2.stop().assert_script_exactly_used();
}
