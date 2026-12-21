#![cfg(unix)]

use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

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
            "os-open-alias-{label}-{}-{count}-{nanos}",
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

fn write_config(env: &Env) {
    std::fs::write(env.home.join("config.toml"), "model = \"fake\"\n").expect("write config.toml");
}

fn spawn_in(env: &Env, cwd: &Path, args: &[&str]) -> Output {
    Command::new(BIN)
        .args(args)
        .current_dir(cwd)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .output()
        .expect("run openagent")
}

fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
        .replace('\r', "")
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

#[test]
fn resume_through_a_symlinked_project_dir() {
    let (tmp, env) = prepare("symlinked");
    let server =
        FakeModelServer::start(vec![text_turn("one"), text_turn("two")]).expect("start server");
    write_models(&env, &server);
    write_config(&env);
    let link = tmp.path().join("link");
    std::os::unix::fs::symlink(&env.work, &link).expect("create symlink");

    let output = spawn_in(&env, &env.work, &["--session-id", "al1", "-p", "go"]);
    assert_eq!(output.status.code(), Some(0), "{}", stderr_of(&output));
    let output = spawn_in(&env, &link, &["--resume", "al1", "-p", "again"]);
    assert_eq!(output.status.code(), Some(0), "{}", stderr_of(&output));
    assert!(
        !stderr_of(&output).contains("was started in"),
        "{}",
        stderr_of(&output)
    );
    assert_eq!(server.requests().len(), 2);
    server.stop().assert_script_exactly_used();
}

#[test]
fn resume_from_another_dir_leaves_the_log_untouched() {
    let (tmp, env) = prepare("another-dir");
    let server = FakeModelServer::start(vec![text_turn("one")]).expect("start server");
    write_models(&env, &server);
    write_config(&env);
    let other = tmp.path().join("other");
    std::fs::create_dir_all(&other).expect("create other dir");
    let other = agent_runtime::os::real_path(&other).expect("real other");

    let output = spawn_in(&env, &env.work, &["--session-id", "al2", "-p", "go"]);
    assert_eq!(output.status.code(), Some(0), "{}", stderr_of(&output));
    let log = env.home.join("sessions").join("al2.jsonl");
    let before = std::fs::read(&log).expect("read the log");

    let expected = format!(
        "openagent: session al2 was started in {}; run openagent from that directory (current: {})",
        agent_runtime::os::display_path(&env.work),
        agent_runtime::os::display_path(&other)
    );
    for args in [
        ["--resume", "al2", "-p", "hi"],
        ["--session-id", "al2", "-p", "hi"],
    ] {
        let output = spawn_in(&env, &other, &args);
        assert_eq!(output.status.code(), Some(1), "{}", stderr_of(&output));
        let stderr = stderr_of(&output);
        assert_eq!(stderr.lines().last().unwrap_or(""), expected, "{stderr}");
        assert_eq!(std::fs::read(&log).expect("read the log"), before);
    }
    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}
