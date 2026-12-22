//! 进程树收尾（STD2、D5、C1）：Windows 上 openagent 被强杀以后工具起的进程不留在后台；Unix 上 `nohup` 起的
//! openagent 在 stderr 不是终端时不受 SIGHUP 影响。

use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_std::testkit::{FakeModelServer, FakeTurn};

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
            "os-kill-tree-{label}-{}-{count}-{nanos}",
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

/// 把 `config.toml` 和全部放行的权限档 `killtree` 写进全局目录。
fn write_config_profile(env: &Env) {
    std::fs::write(
        env.home.join("config.toml"),
        "model = \"fake\"\nprofile = \"killtree\"\n",
    )
    .expect("write config.toml");
    std::fs::create_dir_all(env.home.join("profiles")).expect("create the profiles dir");
    std::fs::write(
        env.home.join("profiles").join("killtree.toml"),
        "default = \"allow\"\n",
    )
    .expect("write killtree.toml");
}

/// 由几个 SSE 块拼一条脚本。
fn sse_turn(chunks: &[String]) -> FakeTurn {
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

/// 只回文字 `text` 的一轮。
#[cfg(unix)]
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

/// 轮询直到 `path` 出现且非空（每 20 毫秒一次，最多 10 秒）。
fn wait_for_marker(path: &Path, case: &str) {
    let deadline = Instant::now() + Duration::from_secs(10);
    while std::fs::metadata(path).map_or(0, |meta| meta.len()) == 0 {
        assert!(
            Instant::now() < deadline,
            "{case}: timed out waiting for {} to be written",
            path.display()
        );
        std::thread::sleep(Duration::from_millis(20));
    }
}

/// 起一次 `openagent`，不等它退出；输出丢进空设备。
#[cfg(windows)]
fn spawn_detached(env: &Env, args: &[&str]) -> Child {
    Command::new(BIN)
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

/// 心跳文件现在的大小；读不到当 0。
#[cfg(windows)]
fn heartbeat_len(path: &Path) -> u64 {
    std::fs::metadata(path).map_or(0, |meta| meta.len())
}

/// `nohup` 起一次 `openagent`，不等它退出；stdout 丢进空设备，stderr 接管道。
#[cfg(unix)]
fn spawn_nohup(env: &Env, args: &[&str]) -> Child {
    Command::new("nohup")
        .arg(BIN)
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn nohup openagent")
}

/// 给 `pid` 发一个信号。
#[cfg(unix)]
fn kill(signal: &str, pid: u32) {
    let status = Command::new("kill")
        .args([signal, &pid.to_string()])
        .status()
        .expect("run kill");
    assert!(status.success(), "kill {signal} {pid} failed: {status}");
}

/// 等子进程在 `timeout` 内退出；超时返回 `None`。
#[cfg(unix)]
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

/// 读光子进程的 stderr（在退出之后调），去掉 `\r`。
#[cfg(unix)]
fn drain_stderr(child: &mut Child) -> String {
    let mut err = String::new();
    if let Some(mut stderr) = child.stderr.take() {
        use std::io::Read;
        let _ = stderr.read_to_string(&mut err);
    }
    err.replace('\r', "")
}

#[cfg(windows)]
#[test]
fn windows_hard_kill_ends_tool_tree() {
    let (_tmp, env) = prepare("windows-hard-kill");
    let heartbeat = env.work.join("heartbeat.txt");
    let server = FakeModelServer::start(vec![tool_turn(
        "bash",
        r#"{"command":"i=0; while [ $i -lt 300 ]; do echo tick >> heartbeat.txt; i=$((i+1)); sleep 0.2; done"}"#,
    )])
    .expect("start server");
    write_models(&env, &server);
    write_config_profile(&env);

    let mut child = spawn_detached(&env, &["-p", "go"]);
    wait_for_marker(&heartbeat, "windows_hard_kill_ends_tool_tree");
    child.kill().expect("kill openagent");
    child.wait().expect("wait for killed openagent");

    let mut previous = heartbeat_len(&heartbeat);
    let deadline = Instant::now() + Duration::from_secs(10);
    loop {
        std::thread::sleep(Duration::from_secs(2));
        let current = heartbeat_len(&heartbeat);
        if current == previous {
            break;
        }
        assert!(
            Instant::now() < deadline,
            "windows_hard_kill_ends_tool_tree: heartbeat kept growing after the kill ({previous} -> {current})"
        );
        previous = current;
    }

    server.stop().assert_script_exactly_used();
}

#[cfg(unix)]
#[test]
fn nohup_run_survives_hangup() {
    let (_tmp, env) = prepare("nohup-hangup");
    let marker = env.work.join("started.txt");
    let server = FakeModelServer::start(vec![
        tool_turn(
            "bash",
            r#"{"command":"echo started > started.txt; sleep 3"}"#,
        ),
        text_turn("done"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config_profile(&env);

    let mut child = spawn_nohup(&env, &["-p", "go"]);
    wait_for_marker(&marker, "nohup_run_survives_hangup");
    kill("-HUP", child.id());
    let exit = wait_exit(&mut child, Duration::from_secs(10))
        .expect("nohup_run_survives_hangup: no exit in 10s");
    let stderr = drain_stderr(&mut child);
    assert_eq!(
        exit.code(),
        Some(0),
        "nohup_run_survives_hangup: expected exit 0 after SIGHUP, got {:?}: {stderr}",
        exit.code()
    );
    assert_eq!(
        server.requests().len(),
        2,
        "nohup_run_survives_hangup: expected 2 requests: {stderr}"
    );
    server.stop().assert_script_exactly_used();
}
