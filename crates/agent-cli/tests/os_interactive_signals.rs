use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_std::testkit::{FakeEnd, FakeModelServer, FakeTurn};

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
        let name = format!(
            "os-interactive-signals-{label}-{}-{count}-{nanos}",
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

fn write_config(env: &Env, model: &str) {
    std::fs::write(
        env.home.join("config.toml"),
        format!("model = \"{model}\"\n"),
    )
    .expect("write config.toml");
}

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
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn openagent")
}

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

fn kill(signal: &str, pid: u32) {
    let status = Command::new("kill")
        .args([signal, &pid.to_string()])
        .status()
        .expect("run kill");
    assert!(status.success(), "kill {signal} {pid} failed: {status}");
}

struct Reader {
    buffer: Arc<Mutex<Vec<u8>>>,
    handle: Option<JoinHandle<()>>,
}

impl Reader {
    fn start(mut stdout: impl Read + Send + 'static) -> Reader {
        let buffer = Arc::new(Mutex::new(Vec::new()));
        let target = Arc::clone(&buffer);
        let handle = std::thread::spawn(move || {
            let mut chunk = [0u8; 1024];
            loop {
                match stdout.read(&mut chunk) {
                    Ok(0) | Err(_) => break,
                    Ok(n) => {
                        if let Ok(mut bytes) = target.lock() {
                            bytes.extend_from_slice(&chunk[..n]);
                        }
                    }
                }
            }
        });
        Reader {
            buffer,
            handle: Some(handle),
        }
    }

    fn text(&self) -> String {
        let bytes = self.buffer.lock().expect("lock the reader buffer");
        String::from_utf8_lossy(&bytes).replace('\r', "")
    }

    fn wait_for(&self, needle: &str, timeout: Duration) -> String {
        let deadline = Instant::now() + timeout;
        loop {
            let text = self.text();
            if text.contains(needle) {
                return text;
            }
            assert!(
                Instant::now() < deadline,
                "timed out waiting for {needle:?}; output so far: {text:?}"
            );
            std::thread::sleep(Duration::from_millis(20));
        }
    }

    fn finish(mut self) -> String {
        if let Some(handle) = self.handle.take() {
            let _ = handle.join();
        }
        self.text()
    }
}

fn text_turn(text: &str) -> FakeTurn {
    let chunks = [
        format!("data: {{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{text}\"}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ];
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

fn tool_turn(name: &str, args: &str) -> FakeTurn {
    let escaped = args.replace('\\', "\\\\").replace('"', "\\\"");
    let chunks = [
        format!("data: {{\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{{\"index\":0,\"id\":\"call_1\",\"type\":\"function\",\"function\":{{\"name\":\"{name}\",\"arguments\":\"{escaped}\"}}}}]}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ];
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

fn stall_turn() -> FakeTurn {
    FakeTurn::sse(&[]).with_end(FakeEnd::StallAfter(0))
}

fn drain_stderr(child: &mut Child) -> String {
    let mut err = String::new();
    if let Some(mut stderr) = child.stderr.take() {
        let _ = stderr.read_to_string(&mut err);
    }
    err.replace('\r', "")
}

#[cfg(unix)]
#[test]
fn unix_ctrl_c() {
    {
        let (_tmp, env) = prepare("interrupt-then-continue");
        let server =
            FakeModelServer::start(vec![stall_turn(), text_turn("ok")]).expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let mut child = spawn_child(&env, &[]);
        let mut stdin: ChildStdin = child.stdin.take().expect("stdin");
        let stdout = child.stdout.take().expect("stdout");
        let reader = Reader::start(stdout);
        let _ = stdin.write_all(b"hi\n");
        wait_for_requests(&server, 1);
        kill("-INT", child.id());
        reader.wait_for("[interrupted: cancelled]\n> ", Duration::from_secs(10));
        let _ = stdin.write_all(b"again\n");
        drop(stdin);
        let exit = wait_exit(&mut child, Duration::from_secs(10)).expect("no exit in 10s");
        let stderr = drain_stderr(&mut child);
        let stdout = reader.finish();
        assert_eq!(exit.code(), Some(0), "{stderr}\n{stdout}");
        assert!(stdout.ends_with("ok\n> "), "{stdout}");
        assert_eq!(server.requests().len(), 2);
        server.stop().assert_script_exactly_used();
    }
    {
        let (_tmp, env) = prepare("interrupt-at-prompt");
        let server = FakeModelServer::start(Vec::new()).expect("start server");
        write_models(&env, &server);
        write_config(&env, "fake");

        let mut child = spawn_child(&env, &[]);
        let _stdin = child.stdin.take().expect("stdin");
        let stdout = child.stdout.take().expect("stdout");
        let reader = Reader::start(stdout);
        reader.wait_for("> ", Duration::from_secs(10));
        kill("-INT", child.id());
        let exit = wait_exit(&mut child, Duration::from_secs(5)).expect("no exit in 5s");
        let stderr = drain_stderr(&mut child);
        let stdout = reader.finish();
        assert_eq!(exit.code(), Some(0), "{stderr}\n{stdout}");
        assert_eq!(server.requests().len(), 0);
        server.stop().assert_script_exactly_used();
    }
}

#[cfg(unix)]
#[test]
fn unix_ctrl_c_at_approval() {
    let (_tmp, env) = prepare("interrupt-at-approval");
    let server = FakeModelServer::start(vec![tool_turn(
        "write",
        r#"{"path":"a.txt","content":"hi"}"#,
    )])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "fake");

    let mut child = spawn_child(&env, &[]);
    let mut stdin: ChildStdin = child.stdin.take().expect("stdin");
    let stdout = child.stdout.take().expect("stdout");
    let reader = Reader::start(stdout);
    let _ = stdin.write_all(b"write it\n");
    reader.wait_for("approve? [y/n] ", Duration::from_secs(10));
    kill("-INT", child.id());
    let exit = wait_exit(&mut child, Duration::from_secs(10)).expect("no exit in 10s");
    let stderr = drain_stderr(&mut child);
    let stdout = reader.finish();
    assert_eq!(exit.code(), Some(2), "{stderr}\n{stdout}");
    assert!(!env.work.join("a.txt").exists(), "{stdout}");
    assert_eq!(server.requests().len(), 1);
    drop(stdin);
    server.stop().assert_script_exactly_used();
}
