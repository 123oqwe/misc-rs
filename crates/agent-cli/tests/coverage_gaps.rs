//! 覆盖率盲区补测试：命令行 list/sessions/doctor 的错误分支，以及 Feed 的查找表和会话调用失败分支。

use std::collections::BTreeMap;
use std::future::Future;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::pin::Pin;
use std::process::{Command, Output};
use std::sync::atomic::AtomicBool;
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_cli::exit::Exit;
use agent_cli::feed::{Feed, Sink};
use agent_runtime::testkit::{FakeClock, FakeProvider, FakeReply, FixedIds, MemEnv, MemStore};
use agent_runtime::{
    AskMode, Block, CallId, CancelMode, CancelToken, Caps, Compat, Env, EnvError, EnvFactory,
    FailClass, InboundDraft, Labels, ModelDelta, ModelEntry, ModelError, ModelRequest,
    ModelResponse, Names, Origin, Price, Provider, Registry, ResumeCause, Runtime, RuntimeOptions,
    RuntimeParts, Secrets, Session, SessionConfig, SessionId, Source, Status, StopReason, Table,
    Timeouts, Usage,
};
use agent_std::compact::none::NoneCompactor;
use serde_json::Value;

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
            "coverage-gaps-cli-{label}-{}-{count}-{nanos}",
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

fn spawn_at(home: &Path, user: &Path, work: &Path, args: &[&str]) -> Output {
    Command::new(BIN)
        .args(args)
        .current_dir(work)
        .env("OPEN_AGENT_HOME", home)
        .env("HOME", user)
        .env("USERPROFILE", user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .output()
        .expect("run openagent")
}

fn setup(label: &str) -> (TempDir, PathBuf, PathBuf, PathBuf) {
    let temp = TempDir::new(label);
    let home = temp.path().join("home");
    let user = temp.path().join("user");
    let work = temp.path().join("work");
    for dir in [&home, &user, &work] {
        std::fs::create_dir_all(dir).expect("create the test directory");
    }
    (temp, home, user, work)
}

fn find_check<'a>(report: &'a Value, name: &str) -> &'a Value {
    report["checks"]
        .as_array()
        .expect("checks is an array")
        .iter()
        .find(|check| check["name"].as_str() == Some(name))
        .unwrap_or_else(|| panic!("missing check {name}"))
}

#[test]
fn list_all_tables_exit_ok() {
    let (_temp, home, user, work) = setup("list-all-tables");
    for table in [
        "providers",
        "tools",
        "extensions",
        "envs",
        "stores",
        "compactors",
        "models",
        "prompts",
        "profiles",
        "mcp",
        "skills",
        "commands",
    ] {
        let output = spawn_at(&home, &user, &work, &["list", table]);
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert_eq!(
            output.status.code(),
            Some(0),
            "list_all_tables_exit_ok: list {table} failed: {stderr}"
        );
    }
}

#[test]
fn run_global_dir_error_is_reported() {
    let (_temp, _home, user, work) = setup("run-global-dir-error");
    let output = spawn_at(
        Path::new("relative-home"),
        &user,
        &work,
        &["list", "models"],
    );
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert_eq!(
        output.status.code(),
        Some(1),
        "run_global_dir_error_is_reported: {stderr}"
    );
    assert!(
        output.stdout.is_empty(),
        "run_global_dir_error_is_reported: stdout should be empty"
    );
    assert!(
        stderr.contains("OPEN_AGENT_HOME must be an absolute path"),
        "run_global_dir_error_is_reported: {stderr}"
    );
}

#[test]
fn sessions_list_error_for_file_session_dir() {
    let (_temp, home, user, work) = setup("sessions-file-dir");
    std::fs::write(home.join("sessions"), b"x").expect("create a file at sessions");
    let output = spawn_at(&home, &user, &work, &["sessions"]);
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert_eq!(
        output.status.code(),
        Some(1),
        "sessions_list_error_for_file_session_dir: {stderr}"
    );
    assert!(
        output.stdout.is_empty(),
        "sessions_list_error_for_file_session_dir: stdout should be empty"
    );
    assert!(
        !stderr.is_empty(),
        "sessions_list_error_for_file_session_dir: expected an error line"
    );
}

#[test]
fn doctor_home_is_file_reports_io_detail() {
    let temp = TempDir::new("doctor-home-file");
    let home = temp.path().join("home-file");
    std::fs::write(&home, b"x").expect("create a file at the home path");
    let user = temp.path().join("user");
    let work = temp.path().join("work");
    std::fs::create_dir_all(&user).expect("create user");
    std::fs::create_dir_all(&work).expect("create work");
    let output = spawn_at(&home, &user, &work, &["doctor", "--json"]);
    let stdout = String::from_utf8_lossy(&output.stdout).replace('\r', "");
    assert_eq!(
        output.status.code(),
        Some(1),
        "doctor_home_is_file_reports_io_detail: {stdout}"
    );
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let home_check = find_check(&report, "home");
    assert_eq!(
        home_check["status"], "fail",
        "doctor_home_is_file_reports_io_detail: {stdout}"
    );
    assert!(
        home_check["detail"]
            .as_str()
            .unwrap_or_default()
            .starts_with("cannot create "),
        "doctor_home_is_file_reports_io_detail: {}",
        home_check["detail"]
    );
}

#[test]
fn doctor_sessions_is_file_reports_io_detail() {
    let (_temp, home, user, work) = setup("doctor-sessions-file");
    std::fs::write(home.join("sessions"), b"x").expect("create a file at sessions");
    let output = spawn_at(&home, &user, &work, &["doctor", "--json"]);
    let stdout = String::from_utf8_lossy(&output.stdout).replace('\r', "");
    assert_eq!(
        output.status.code(),
        Some(1),
        "doctor_sessions_is_file_reports_io_detail: {stdout}"
    );
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let sessions = find_check(&report, "sessions");
    assert_eq!(
        sessions["status"], "fail",
        "doctor_sessions_is_file_reports_io_detail: {stdout}"
    );
    assert!(
        sessions["detail"]
            .as_str()
            .unwrap_or_default()
            .starts_with("cannot create "),
        "doctor_sessions_is_file_reports_io_detail: {}",
        sessions["detail"]
    );
}

#[test]
fn doctor_text_escapes_control_characters_in_paths() {
    let temp = TempDir::new("doctor-text-escape");
    let home = temp.path().join("bad\nhome");
    let user = temp.path().join("user");
    let work = temp.path().join("work");
    std::fs::create_dir_all(&user).expect("create user");
    std::fs::create_dir_all(&work).expect("create work");
    let output = spawn_at(&home, &user, &work, &["doctor"]);
    let stdout = String::from_utf8_lossy(&output.stdout).replace('\r', "");
    let lines: Vec<&str> = stdout.lines().collect();
    assert_eq!(
        lines.len(),
        9,
        "doctor_text_escapes_control_characters_in_paths: {stdout}"
    );
    let home_line = lines
        .iter()
        .find(|line| line.contains(" home: "))
        .unwrap_or_else(|| panic!("doctor_text_escapes_control_characters_in_paths: {stdout}"));
    assert!(
        home_line.contains("\\n"),
        "doctor_text_escapes_control_characters_in_paths: {home_line}"
    );
}

#[test]
fn doctor_shell_probe_failure_is_reported() {
    let (_temp, home, user, work) = setup("doctor-shell-failure");
    let config = format!("[env.local]\nshell = '{}'\n", BIN);
    std::fs::write(home.join("config.toml"), config).expect("write config.toml");
    let output = spawn_at(&home, &user, &work, &["doctor", "--json"]);
    let stdout = String::from_utf8_lossy(&output.stdout).replace('\r', "");
    assert_eq!(
        output.status.code(),
        Some(1),
        "doctor_shell_probe_failure_is_reported: {stdout}"
    );
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let shell = find_check(&report, "shell");
    assert_eq!(
        shell["status"], "fail",
        "doctor_shell_probe_failure_is_reported: {stdout}"
    );
    assert!(
        shell["detail"]
            .as_str()
            .unwrap_or_default()
            .contains("failed to run `echo ok` ("),
        "doctor_shell_probe_failure_is_reported: {}",
        shell["detail"]
    );
}

#[derive(Clone, Default)]
struct Buf(Arc<Mutex<Vec<u8>>>);

impl Write for Buf {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.0.lock().unwrap().extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

impl Buf {
    fn text(&self) -> String {
        String::from_utf8(self.0.lock().unwrap().clone()).unwrap()
    }
}

fn sink(json: bool) -> (Sink, Buf, Buf) {
    let (out, err) = (Buf::default(), Buf::default());
    let sink = Sink {
        out: Box::new(out.clone()),
        err: Box::new(err.clone()),
        json,
    };
    (sink, out, err)
}

struct TestSecrets;

impl Secrets for TestSecrets {
    fn get(&self, _key: &agent_runtime::KeyRef) -> Result<String, agent_runtime::SecretError> {
        Ok("test-key".to_string())
    }
}

fn code() -> Source {
    Source::Code {
        package: "test".to_string(),
    }
}

fn model_entry(protocol: &str) -> ModelEntry {
    ModelEntry {
        vendor: "test".to_string(),
        protocol: protocol.to_string(),
        id: "fake-model".to_string(),
        base_url: "http://127.0.0.1:9".to_string(),
        key: agent_runtime::KeyRef::Env("OPEN_AGENT_TEST_KEY".to_string()),
        window: 128000,
        price: Price {
            input: 0,
            output: 0,
            cache_read: 0,
            cache_write: 0,
            above: None,
        },
        caps: Caps {
            images: false,
            parallel_tools: true,
            thinking: false,
        },
        compat: Compat::default(),
        options: BTreeMap::new(),
        timeouts: Timeouts::default(),
    }
}

fn registry(store: Arc<MemStore>, provider: Arc<dyn Provider>) -> Registry {
    let mut registry = Registry::new();
    registry.stores.add("mem", store, code()).unwrap();
    registry.providers.add("fake", provider, code()).unwrap();
    let envs: EnvFactory = Arc::new(
        |root: &Path, ro_roots: &[PathBuf]| -> Result<Arc<dyn Env>, EnvError> {
            Ok(Arc::new(MemEnv::with_ro_roots(
                root.to_path_buf(),
                ro_roots.to_vec(),
            )))
        },
    );
    registry.envs.add("mem", envs, code()).unwrap();
    registry
        .compactors
        .add("none", Arc::new(NoneCompactor), code())
        .unwrap();
    registry
}

fn runtime(registry: Registry) -> Runtime {
    let mut models = Table::new();
    models.add("fake", model_entry("fake"), code()).unwrap();
    let mut prompts = Table::new();
    prompts
        .add("system", "You are a test agent.".to_string(), code())
        .unwrap();
    Runtime::new(RuntimeParts {
        registry,
        models,
        prompts,
        clock: Arc::new(FakeClock::new(0)),
        ids: Arc::new(FixedIds::new(vec![SessionId("s1".to_string())])),
        secrets: Arc::new(TestSecrets),
        diagnostics: None,
        options: RuntimeOptions {
            ext: BTreeMap::new(),
            abort_grace_ms: 2000,
            truncate: agent_runtime::TruncateLimits {
                max_lines: 2000,
                max_bytes: 50000,
            },
        },
    })
}

async fn start(runtime: &Runtime) -> Session {
    runtime
        .start(SessionConfig {
            id: Some(SessionId("s1".to_string())),
            store: "mem".to_string(),
            root: std::env::temp_dir().join("openagent-coverage-gaps-inproc"),
            ro_roots: Vec::new(),
            names: Names {
                model: "fake".to_string(),
                effort: None,
                env: "mem".to_string(),
                compactor: "none".to_string(),
                tools: vec![],
                extensions: vec![],
                profile: "default".to_string(),
                role: None,
            },
            limits: agent_runtime::Limits {
                max_steps: None,
                max_cost_micros: None,
            },
            labels: agent_runtime::Labels::new(),
            ask: AskMode::Suspend,
        })
        .await
        .unwrap()
}

fn usage() -> Usage {
    Usage {
        model: "fake".to_string(),
        served_by: "fake-model".to_string(),
        input_tokens: 1,
        output_tokens: 1,
        cache_read: 0,
        cache_write: 0,
        context_used: 2,
        context_window: 128000,
        cost_micros: 0,
        call: None,
    }
}

fn text_reply(text: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![ModelDelta::Text {
            text: text.to_string(),
        }],
        response: ModelResponse {
            content: vec![Block::Text {
                text: text.to_string(),
            }],
            stop: StopReason::EndTurn,
            served_by: "fake-model".to_string(),
            usage: usage(),
        },
    }
}

struct DelayedProvider {
    started: Arc<AtomicBool>,
    gate: Arc<tokio::sync::Notify>,
}

impl Provider for DelayedProvider {
    fn stream<'life0, 'async_trait>(
        &'life0 self,
        _req: ModelRequest,
        _cancel: CancelToken,
    ) -> Pin<Box<dyn Future<Output = Result<ModelResponse, ModelError>> + Send + 'async_trait>>
    where
        'life0: 'async_trait,
        Self: 'async_trait,
    {
        Box::pin(async move {
            self.started.store(true, Ordering::SeqCst);
            self.gate.notified().await;
            Ok(ModelResponse {
                content: vec![Block::Text {
                    text: "late".to_string(),
                }],
                stop: StopReason::EndTurn,
                served_by: "fake-model".to_string(),
                usage: usage(),
            })
        })
    }
}

#[tokio::test]
async fn feed_start_waits_for_first_settled_when_running() {
    let store = Arc::new(MemStore::new());
    let started = Arc::new(AtomicBool::new(false));
    let gate = Arc::new(tokio::sync::Notify::new());
    let provider = Arc::new(DelayedProvider {
        started: started.clone(),
        gate: gate.clone(),
    });
    let runtime = runtime(registry(store, provider));
    let session = start(&runtime).await;
    let handle = session.clone();
    handle
        .send(
            InboundDraft {
                origin: Origin::User,
                content: vec![Block::Text {
                    text: "go".to_string(),
                }],
                labels: Labels::new(),
            },
            None,
        )
        .await
        .expect("accept the command");
    tokio::time::timeout(std::time::Duration::from_secs(5), async {
        while !started.load(Ordering::SeqCst) {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("feed_start_waits_for_first_settled_when_running: provider must start");
    let release = tokio::spawn(async move {
        gate.notify_one();
    });
    let (sink, out, err) = sink(false);
    let feed = Feed::start(session, sink, true).await.expect("start feed");
    release.await.expect("release provider");
    assert_eq!(
        feed.status(),
        &Status::Idle,
        "feed_start_waits_for_first_settled_when_running"
    );
    assert!(
        out.text().contains("late"),
        "feed_start_waits_for_first_settled_when_running: {}",
        out.text()
    );
    assert_eq!(
        err.text(),
        "",
        "feed_start_waits_for_first_settled_when_running: stderr"
    );
}

#[tokio::test]
async fn feed_tool_call_ignores_non_tool_blocks() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("Hello!")]));
    let runtime = runtime(registry(store, provider.clone()));
    let session = start(&runtime).await;
    let (sink, out, err) = sink(true);
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    feed.send("hi").await.unwrap();
    let assistant_seq = out
        .text()
        .lines()
        .filter_map(|line| serde_json::from_str::<Value>(line).ok())
        .find(|value| {
            value["type"] == "Event" && value["event"]["body"]["type"] == "AssistantMessage"
        })
        .and_then(|value| value["event"]["seq"].as_u64())
        .expect("an AssistantMessage event");
    assert_eq!(
        feed.tool_call(&CallId(format!("c{assistant_seq}_0"))),
        None,
        "feed_tool_call_ignores_non_tool_blocks"
    );
    assert_eq!(
        err.text(),
        "",
        "feed_tool_call_ignores_non_tool_blocks: stderr"
    );
    assert_eq!(
        provider.remaining(),
        0,
        "feed_tool_call_ignores_non_tool_blocks: script used"
    );
}

#[tokio::test]
async fn feed_send_reports_failed_call() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let runtime = runtime(registry(store.clone(), provider));
    let session = start(&runtime).await;
    let (sink, _out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    store.fail_append(1);
    let failure = match feed.send("hi").await {
        Err(failure) => failure,
        Ok(status) => panic!("feed_send_reports_failed_call: expected Err, got {status:?}"),
    };
    assert_eq!(
        failure.exit,
        Exit::Interrupted,
        "feed_send_reports_failed_call: {failure:?}"
    );
    assert!(
        failure
            .line
            .starts_with("the session stopped: could not write the session log:"),
        "feed_send_reports_failed_call: {}",
        failure.line
    );
    assert_eq!(
        err.text(),
        "",
        "feed_send_reports_failed_call: failure is returned, not printed"
    );
}

#[tokio::test]
async fn feed_resume_reports_failed_call() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Fail {
        error: ModelError {
            class: FailClass::Auth,
            message: "bad key".to_string(),
            usage: None,
        },
    }]));
    let runtime = runtime(registry(store.clone(), provider));
    let session = start(&runtime).await;
    let (sink, _out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    let status = feed.send("hi").await.unwrap();
    assert!(
        matches!(status, agent_runtime::Status::Interrupted { .. }),
        "feed_resume_reports_failed_call: expected Interrupted, got {status:?}"
    );
    store.fail_append(1);
    let failure = match feed.resume(ResumeCause::Continue).await {
        Err(failure) => failure,
        Ok(status) => panic!("feed_resume_reports_failed_call: expected Err, got {status:?}"),
    };
    assert_eq!(
        failure.exit,
        Exit::Interrupted,
        "feed_resume_reports_failed_call: {failure:?}"
    );
    assert!(
        failure
            .line
            .starts_with("the session stopped: could not write the session log:"),
        "feed_resume_reports_failed_call: {}",
        failure.line
    );
    assert_eq!(err.text(), "", "feed_resume_reports_failed_call: stderr");
}

#[tokio::test]
async fn feed_cancel_reports_failed_call() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let runtime = runtime(registry(store.clone(), provider));
    let session = start(&runtime).await;
    let (sink, _out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    store.fail_append(1);
    let failure = match feed.cancel(CancelMode::End).await {
        Err(failure) => failure,
        Ok(status) => panic!("feed_cancel_reports_failed_call: expected Err, got {status:?}"),
    };
    assert_eq!(
        failure.exit,
        Exit::Interrupted,
        "feed_cancel_reports_failed_call: {failure:?}"
    );
    assert!(
        failure
            .line
            .starts_with("the session stopped: could not write the session log:"),
        "feed_cancel_reports_failed_call: {}",
        failure.line
    );
    assert_eq!(err.text(), "", "feed_cancel_reports_failed_call: stderr");
}
