#![cfg(unix)]

use std::path::{Path, PathBuf};
use std::process::{Command, Output, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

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
            "os-interactive-stdin-{label}-{}-{count}-{nanos}",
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

fn write_models(env: &Env) {
    let text = "[models.fake]\n\
                vendor = \"test\"\n\
                protocol = \"openai_compat\"\n\
                id = \"fake-model\"\n\
                base_url = \"http://127.0.0.1:9\"\n\
                key = { env = \"OPEN_AGENT_TEST_KEY\" }\n\
                window = 128000\n\
                price = { input = 0, output = 0, cache_read = 0, cache_write = 0 }\n\
                caps = { images = false, parallel_tools = true, thinking = false }\n";
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

fn write_config(env: &Env, model: &str) {
    std::fs::write(
        env.home.join("config.toml"),
        format!("model = \"{model}\"\n"),
    )
    .expect("write config.toml");
}

fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
        .replace('\r', "")
}

#[test]
fn stdin_read_error_is_reported() {
    let (_tmp, env) = prepare("stdin-error");
    write_models(&env);
    write_config(&env, "fake");
    let stdin = std::fs::File::open(&env.work).expect("open the work directory");

    let output = Command::new(BIN)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .stdin(Stdio::from(stdin))
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .output()
        .expect("run openagent");

    assert_eq!(output.status.code(), Some(1));
    let stderr = stderr_of(&output);
    let last = stderr.lines().last().expect("a last stderr line");
    assert!(
        last.starts_with("openagent: cannot read input: "),
        "stderr: {stderr:?}"
    );
}
