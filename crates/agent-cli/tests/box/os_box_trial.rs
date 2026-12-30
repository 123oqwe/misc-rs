//! 三个隐藏子命令（P15-E01）：只认第一个参数，原样转起，不读配置。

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
        let path = std::env::temp_dir().join(format!(
            "box-trial-{label}-{}-{count}-{nanos}",
            std::process::id()
        ));
        std::fs::create_dir(&path).expect("create temp dir");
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

fn run(home: &Path, args: &[&str], stdin: &[u8]) -> Output {
    let mut command = Command::new(BIN);
    command
        .args(args)
        .env("HOME", home)
        .env("USERPROFILE", home)
        .env_remove("OPEN_AGENT_HOME")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    let mut child = command.spawn().expect("spawn openagent");
    child
        .stdin
        .take()
        .expect("stdin")
        .write_all(stdin)
        .expect("write stdin");
    child.wait_with_output().expect("wait openagent")
}

#[cfg(unix)]
fn entries(dir: &Path) -> usize {
    std::fs::read_dir(dir).map(|read| read.count()).unwrap_or(0)
}

#[cfg(unix)]
#[test]
fn hidden_exec_passes_program_through() {
    let tmp = TempDir::new("exec");
    let home = tmp.path().join("home");
    std::fs::create_dir(&home).unwrap();
    let output = run(
        &home,
        &[
            "__box-exec",
            "--",
            "/bin/sh",
            "-c",
            "cat; echo err >&2; exit 7",
        ],
        b"hi",
    );
    assert_eq!(output.status.code(), Some(7));
    assert_eq!(output.stdout, b"hi");
    assert_eq!(output.stderr, b"err\n");
    assert_eq!(entries(&home), 0, "HOME must stay empty");
}

#[test]
fn hidden_commands_do_not_read_config() {
    let tmp = TempDir::new("config");
    let home = tmp.path().join("home");
    std::fs::create_dir_all(home.join(".open-agent")).unwrap();
    std::fs::write(home.join(".open-agent/config.toml"), "= =\n").unwrap();

    let reap = run(&home, &["__reap"], b"");
    assert_eq!(reap.status.code(), Some(0));
    assert!(reap.stderr.is_empty());

    #[cfg(unix)]
    {
        let exec = run(&home, &["__box-exec", "--", "/usr/bin/true"], b"");
        assert_eq!(exec.status.code(), Some(0));
        assert!(exec.stderr.is_empty());

        let out = tmp.path().join("out");
        let out_text = out.to_str().unwrap();
        let put = run(&home, &["__box-put", out_text], b"x");
        assert_eq!(put.status.code(), Some(0));
        assert!(put.stderr.is_empty());
        assert_eq!(std::fs::read(&out).unwrap(), b"x");
    }
}

#[test]
fn hidden_commands_not_in_help() {
    let tmp = TempDir::new("help");
    let home = tmp.path().join("home");
    std::fs::create_dir(&home).unwrap();
    let help = run(&home, &["--help"], b"");
    assert_eq!(help.status.code(), Some(0));
    let text = String::from_utf8_lossy(&help.stdout);
    for hidden in ["__box-exec", "__box-put", "__reap"] {
        assert!(!text.contains(hidden), "help must not list {hidden}");
    }
    let nope = run(&home, &["__nope"], b"");
    assert_eq!(nope.status.code(), Some(1));
    let stderr = String::from_utf8_lossy(&nope.stderr);
    assert!(
        stderr.contains("(see 'openagent --help')"),
        "unexpected stderr: {stderr}"
    );
}

#[test]
fn prompt_text_that_looks_like_subcommand_still_chats() {
    let tmp = TempDir::new("prompt");
    let home = tmp.path().join("home");
    let user = tmp.path().join("user");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&user).unwrap();
    let server = FakeModelServer::start(vec![FakeTurn::sse(&[
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":\"ok\"},\"finish_reason\":null}]}\n\n",
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n",
        "data: [DONE]\n\n",
    ])])
    .expect("start server");
    let models = format!(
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
    std::fs::write(home.join("models.toml"), models).unwrap();
    std::fs::write(home.join("config.toml"), "model = \"fake\"\n").unwrap();
    let prompt = "__box-exec is a word in this file";
    let output = Command::new(BIN)
        .args(["-p", prompt])
        .current_dir(&user)
        .env("OPEN_AGENT_HOME", &home)
        .env("HOME", &user)
        .env("USERPROFILE", &user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .output()
        .expect("run openagent");
    assert_eq!(
        output.status.code(),
        Some(0),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(String::from_utf8_lossy(&output.stdout), "ok\n");
    let requests = server.requests();
    assert_eq!(requests.len(), 1);
    assert!(
        requests[0].body_text.contains(prompt),
        "{}",
        requests[0].body_text
    );
    server.stop().assert_script_exactly_used();
}

#[cfg(unix)]
#[test]
fn reap_reports_stdin_error() {
    let tmp = TempDir::new("reap-error");
    let home = tmp.path().join("home");
    std::fs::create_dir(&home).unwrap();
    let dir = std::fs::File::open(&home).expect("open a directory as stdin");
    let output = Command::new(BIN)
        .args(["__reap"])
        .env("HOME", &home)
        .env("USERPROFILE", &home)
        .env_remove("OPEN_AGENT_HOME")
        .stdin(Stdio::from(dir))
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .output()
        .expect("run openagent");
    assert_ne!(output.status.code(), Some(0), "stdin read error must fail");
    assert!(
        !output.stderr.is_empty(),
        "stdin read error must be reported"
    );
}

#[test]
fn reap_waits_for_stdin_eof() {
    let tmp = TempDir::new("reap-eof");
    let home = tmp.path().join("home");
    std::fs::create_dir(&home).unwrap();
    let mut child = Command::new(BIN)
        .args(["__reap"])
        .env("HOME", &home)
        .env("USERPROFILE", &home)
        .env_remove("OPEN_AGENT_HOME")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn openagent");
    let mut stdin = child.stdin.take().expect("stdin");
    stdin.write_all(b"one").unwrap();
    stdin.flush().unwrap();
    let filler = vec![b'x'; 1024 * 1024];
    stdin.write_all(&filler).unwrap();
    stdin.flush().unwrap();
    std::thread::sleep(Duration::from_millis(150));
    assert!(
        child.try_wait().unwrap().is_none(),
        "__reap must wait for EOF"
    );
    stdin.write_all(b"two").unwrap();
    stdin.flush().unwrap();
    drop(stdin);
    let output = child.wait_with_output().expect("wait openagent");
    assert_eq!(
        output.status.code(),
        Some(0),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
}

#[cfg(unix)]
#[test]
fn exec_start_error_names_program() {
    let tmp = TempDir::new("exec-error");
    let home = tmp.path().join("home");
    std::fs::create_dir(&home).unwrap();
    let missing = "/definitely/not/here/openagent-box-probe";
    let output = run(&home, &["__box-exec", "--", missing], b"");
    assert_eq!(output.status.code(), Some(1));
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains(missing),
        "stderr must name program: {stderr}"
    );
}
