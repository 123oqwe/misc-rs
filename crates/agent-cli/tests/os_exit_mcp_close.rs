#![cfg(unix)]

use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Output, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_runtime::os;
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
        let name = format!(
            "os-exit-mcp-close-{label}-{}-{count}-{nanos}",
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

struct Dirs {
    _tmp: TempDir,
    home: PathBuf,
    user: PathBuf,
    work: PathBuf,
}

fn setup(label: &str) -> Dirs {
    let tmp = TempDir::new(label);
    let home = tmp.path().join("home");
    let user = tmp.path().join("user");
    let work = tmp.path().join("work");
    for dir in [&home, &user, &work] {
        std::fs::create_dir_all(dir).expect("create the test directory");
    }
    Dirs {
        _tmp: tmp,
        home: os::real_path(&home).expect("real home"),
        user: os::real_path(&user).expect("real user"),
        work: os::real_path(&work).expect("real work"),
    }
}

fn find_python3() -> Option<PathBuf> {
    for name in ["python3", "python"] {
        let Some(path) = os::find_program(
            name,
            std::env::var_os("PATH").as_deref(),
            std::env::var_os("PATHEXT").as_deref(),
        ) else {
            continue;
        };
        let probe = Command::new(&path)
            .args([
                "-c",
                "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)",
            ])
            .output();
        if let Ok(output) = probe {
            if output.status.code() == Some(0) {
                return Some(path);
            }
        }
    }
    None
}

fn write_models(dirs: &Dirs, base_url: &str) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{base_url}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = 128000\n\
         price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n"
    );
    std::fs::write(dirs.home.join("models.toml"), text).expect("write models.toml");
}

fn write_config(dirs: &Dirs, script: &str, python: &Path, fixture: &Path, target: &Path) {
    let config = format!(
        "model = \"fake\"\n\
         [mcp.x]\n\
         command = \"sh\"\n\
         args = ['-c', '{}', 'sh', '{}', '{}', '{}']\n",
        script,
        python.display(),
        fixture.display(),
        target.display()
    );
    std::fs::write(dirs.home.join("config.toml"), config).expect("write config.toml");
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

fn command(dirs: &Dirs, args: &[&str]) -> Command {
    let mut command = Command::new(BIN);
    command
        .args(args)
        .current_dir(&dirs.work)
        .env("OPEN_AGENT_HOME", &dirs.home)
        .env("HOME", &dirs.user)
        .env("USERPROFILE", &dirs.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY");
    command
}

fn run(dirs: &Dirs, args: &[&str]) -> Output {
    command(dirs, args).output().expect("run openagent")
}

fn spawn_child(dirs: &Dirs, args: &[&str]) -> Child {
    command(dirs, args)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn openagent")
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

fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
        .replace('\r', "")
}

#[test]
fn oneshot_waits_for_mcp_close() {
    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let dirs = setup("oneshot");
    let marker = dirs.work.join("closed.marker");
    let server = FakeModelServer::start(vec![text_turn("ok")]).expect("start fake model server");
    write_models(&dirs, &server.base_url());
    let script = "\"$1\" \"$2\"; sleep 0.5; echo done > \"$3\"";
    write_config(&dirs, script, &python, &fixture, &marker);

    let output = run(&dirs, &["-p", "hi"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(
        marker.exists(),
        "the MCP server did not finish closing: {stderr}"
    );
    server.stop().assert_script_exactly_used();
}

#[test]
fn interactive_eof_waits_for_mcp_close() {
    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let dirs = setup("interactive");
    let marker = dirs.work.join("closed.marker");
    write_models(&dirs, "http://127.0.0.1:9");
    let script = "\"$1\" \"$2\"; sleep 0.5; echo done > \"$3\"";
    write_config(&dirs, script, &python, &fixture, &marker);

    let output = command(&dirs, &[])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .output()
        .expect("run openagent");
    let stderr = stderr_of(&output);
    assert!(
        marker.exists(),
        "the MCP server did not finish closing: {stderr}"
    );
}

#[test]
fn stuck_mcp_server_does_not_block_exit() {
    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let dirs = setup("stuck");
    let pid_file = dirs.work.join("server.pid");
    let server = FakeModelServer::start(vec![text_turn("ok")]).expect("start fake model server");
    write_models(&dirs, &server.base_url());
    let script = "echo $$ > \"$3\"; \"$1\" \"$2\"; sleep 60";
    write_config(&dirs, script, &python, &fixture, &pid_file);

    let mut child = spawn_child(&dirs, &["-p", "hi"]);
    let status = match wait_exit(&mut child, Duration::from_secs(20)) {
        Some(status) => status,
        None => {
            let _ = child.kill();
            let _ = child.wait();
            panic!("openagent did not exit within 20 seconds");
        }
    };
    let (stdout, stderr) = drain(&mut child);
    assert!(
        status.success(),
        "exit code {:?}\nstdout: {stdout}\nstderr: {stderr}",
        status.code()
    );
    let pid_text = std::fs::read_to_string(&pid_file).expect("the server wrote its pid");
    let pid: i32 = pid_text.trim().parse().expect("a numeric pid");
    let alive = Command::new("kill")
        .args(["-0", &pid.to_string()])
        .status()
        .expect("run kill -0")
        .success();
    if alive {
        let _ = Command::new("kill")
            .args(["-9", &format!("-{pid}")])
            .status();
        let _ = Command::new("kill").args(["-9", &pid.to_string()]).status();
    }
    assert!(!alive, "the stuck MCP server process {pid} is still alive");
    server.stop().assert_script_exactly_used();
}
