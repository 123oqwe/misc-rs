use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use agent_cli::args::Args;
use agent_cli::exit::Exit;
use agent_cli::open;
use agent_runtime::testkit::{
    FakeAction, FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool, FixtureExt, FixturePlan,
    MemEnv, MemStore,
};
use agent_runtime::{
    Block, CallId, CallInfo, Concurrency, EffectClass, Env, EnvError, EnvFactory, Event, EventBody,
    InboundDraft, Labels, Limits, ModelResponse, Origin, Registry, ResultStatus, SessionId, Source,
    StopReason, Store, SuspendReason, ToolOutcome, Update, Usage, Verdict,
};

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
        let name = format!("open-{label}-{}-{count}-{nanos}", std::process::id());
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

fn write_models(home: &Path) {
    std::fs::write(
        home.join("models.toml"),
        r#"[models.fake]
vendor = "test"
protocol = "openai_compat"
id = "fake-model"
base_url = "http://127.0.0.1:9"
key = { env = "OPEN_AGENT_TEST_KEY" }
window = 128000
price = { input = 0, output = 0, cache_read = 0, cache_write = 0 }
caps = { images = false, parallel_tools = true, thinking = false }
"#,
    )
    .expect("write models.toml");
}

fn write_config_model_fake(home: &Path) {
    std::fs::write(home.join("config.toml"), "model = \"fake\"\n").expect("write config.toml");
}

fn code() -> Source {
    Source::Code {
        package: "test".to_string(),
    }
}

fn echo_tool(name: &str, inspect: FakeInspect) -> Arc<FakeTool> {
    let run = FakeRun {
        progress: Vec::new(),
        usage: None,
        action: FakeAction::Return {
            outcome: ToolOutcome::Ok {
                content: vec![Block::Text {
                    text: "ok".to_string(),
                }],
                labels: Labels::new(),
            },
        },
    };
    Arc::new(FakeTool::new(
        name,
        serde_json::json!({"type": "object"}),
        inspect,
        vec![run],
    ))
}

fn loaded(
    home: &Path,
    work: &Path,
    store: Arc<MemStore>,
    provider: Arc<FakeProvider>,
    capture: Option<Arc<Mutex<Vec<Vec<PathBuf>>>>>,
) -> open::Loaded {
    loaded_inner(home, work, store, provider, capture, false)
}

fn loaded_for_ask(
    home: &Path,
    work: &Path,
    store: Arc<MemStore>,
    provider: Arc<FakeProvider>,
) -> open::Loaded {
    loaded_inner(home, work, store, provider, None, true)
}

fn loaded_inner(
    home: &Path,
    work: &Path,
    store: Arc<MemStore>,
    provider: Arc<FakeProvider>,
    capture: Option<Arc<Mutex<Vec<Vec<PathBuf>>>>>,
    ask: bool,
) -> open::Loaded {
    let trusted = agent_std::config::layers::project_trusted(home, work).unwrap();
    let cfg = agent_std::config::load(
        &agent_std::config::layers::standard(home, work, trusted),
        None,
    )
    .unwrap();
    let mut registry = Registry::new();
    registry.stores.add("jsonl", store, code()).unwrap();
    registry
        .providers
        .add("openai_compat", provider, code())
        .unwrap();
    let envs: EnvFactory = Arc::new(
        move |root: &Path, ro_roots: &[PathBuf]| -> Result<Arc<dyn Env>, EnvError> {
            if let Some(capture) = &capture {
                capture.lock().unwrap().push(ro_roots.to_vec());
            }
            Ok(Arc::new(MemEnv::with_ro_roots(
                root.to_path_buf(),
                ro_roots.to_vec(),
            )))
        },
    );
    registry.envs.add("local", envs, code()).unwrap();
    registry
        .compactors
        .add(
            "summary",
            Arc::new(agent_std::compact::none::NoneCompactor),
            code(),
        )
        .unwrap();
    for name in ["bash", "edit", "read", "write"] {
        let inspect = if ask && name == "read" {
            FakeInspect::Info(CallInfo {
                concurrency: Concurrency::Exclusive,
                effect: EffectClass::ReadOnly,
                paths: Vec::new(),
                summary: "read".to_string(),
            })
        } else {
            FakeInspect::Error("not used in this test".to_string())
        };
        let tool = echo_tool(name, inspect);
        registry.tools.add(name, tool, code()).unwrap();
    }
    for name in ["instructions", "skills", "permissions", "mcp"] {
        let plan = if ask && name == "permissions" {
            FixturePlan {
                verdict: Some(Verdict::Ask {
                    reason: "test".to_string(),
                }),
                ..FixturePlan::default()
            }
        } else {
            FixturePlan::default()
        };
        registry
            .extensions
            .add(name, Arc::new(FixtureExt::new(name, plan)), code())
            .unwrap();
    }
    let mut scratch = Registry::new();
    let shutdown =
        agent_std::register(&mut scratch, &cfg, &home.join("sessions")).expect("register shutdown");
    open::Loaded {
        global: home.to_path_buf(),
        project: agent_runtime::os::real_path(work).unwrap(),
        trusted,
        session_dir: home.join("sessions"),
        cfg,
        registry,
        shutdown,
    }
}

async fn drop_opened(opened: open::Opened) {
    let mut probe = opened.session.subscribe(1);
    drop(opened);
    let wait = async { while probe.next().await.is_some() {} };
    tokio::time::timeout(std::time::Duration::from_secs(10), wait)
        .await
        .expect("the driver did not stop within 10 seconds");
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

fn tool_reply(name: &str, args: serde_json::Value) -> FakeReply {
    FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content: vec![Block::ToolCall {
                id: CallId("x".to_string()),
                name: name.to_string(),
                args,
                raw: None,
            }],
            stop: StopReason::ToolUse,
            served_by: "fake-model".to_string(),
            usage: usage(),
        },
    }
}

fn text_reply(text: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: Vec::new(),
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

fn draft(text: &str) -> InboundDraft {
    InboundDraft {
        origin: Origin::User,
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        labels: Labels::new(),
    }
}

async fn wait_settled(stream: &mut agent_runtime::UpdateStream) {
    loop {
        match tokio::time::timeout(Duration::from_secs(10), stream.next()).await {
            Ok(Some(Ok(Update::Settled { .. }))) => return,
            Ok(Some(Ok(_))) => {}
            other => panic!("unexpected update: {other:?}"),
        }
    }
}

fn assert_ask_denied(log: &[Event]) {
    let mut results = 0;
    for event in log {
        match &event.body {
            EventBody::Suspended { reason } => {
                assert!(
                    !matches!(reason, SuspendReason::Approval { .. }),
                    "unexpected Suspended{{Approval}} at seq {}",
                    event.seq
                );
            }
            EventBody::ToolResult {
                status, content, ..
            } => {
                results += 1;
                assert_eq!(status, &ResultStatus::Denied);
                let mut text = "";
                for block in content {
                    if let Block::Text { text: found } = block {
                        text = found.as_str();
                        break;
                    }
                }
                assert_eq!(text, "approval is not available in this session");
            }
            _ => {}
        }
    }
    assert_eq!(results, 1, "expected exactly one ToolResult");
}

#[tokio::test]
async fn profile_ask_deny_reaches_gate() {
    let tmp = TempDir::new("profile_ask_deny_reaches_gate");
    let home = tmp.path().join("home");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&work).unwrap();
    write_models(&home);
    write_config_model_fake(&home);
    std::fs::create_dir_all(home.join("profiles")).unwrap();
    std::fs::write(
        home.join("profiles").join("ci.toml"),
        "default = \"ask\"\nask = \"deny\"\n",
    )
    .unwrap();
    let project = agent_runtime::os::real_path(&work).unwrap();

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_reply("read", serde_json::json!({"path": "a.txt"})),
        text_reply("done"),
    ]));
    let args = Args {
        session_id: Some("s1".to_string()),
        profile: Some("ci".to_string()),
        ..Args::default()
    };
    let opened = open::session(
        loaded_for_ask(&home, &project, store.clone(), provider.clone()),
        &args,
        None,
        None,
    )
    .await
    .unwrap();
    let mut stream = opened.session.subscribe(1);
    opened.session.send(draft("hi"), None).await.unwrap();
    wait_settled(&mut stream).await;
    let log = store.read(&SessionId("s1".to_string()), 1).await.unwrap();
    assert_ask_denied(&log);
    drop_opened(opened).await;
    assert_eq!(provider.remaining(), 0);

    let store2 = Arc::new(MemStore::new());
    let provider2 = Arc::new(FakeProvider::new(vec![
        tool_reply("read", serde_json::json!({"path": "a.txt"})),
        text_reply("done"),
    ]));
    let opened = open::session(
        loaded_for_ask(&home, &project, store2.clone(), provider2.clone()),
        &Args {
            session_id: Some("s2".to_string()),
            ..Args::default()
        },
        None,
        None,
    )
    .await
    .unwrap();
    assert_eq!(opened.id, SessionId("s2".to_string()));
    drop_opened(opened).await;
    let opened = open::session(
        loaded_for_ask(&home, &project, store2.clone(), provider2.clone()),
        &Args {
            resume: Some("s2".to_string()),
            profile: Some("ci".to_string()),
            ..Args::default()
        },
        None,
        None,
    )
    .await
    .unwrap();
    let mut stream = opened.session.subscribe(1);
    opened.session.send(draft("hi"), None).await.unwrap();
    wait_settled(&mut stream).await;
    let log = store2.read(&SessionId("s2".to_string()), 1).await.unwrap();
    assert_ask_denied(&log);
    drop_opened(opened).await;
    assert_eq!(provider2.remaining(), 0);
}

#[test]
fn load_defaults() {
    let tmp = TempDir::new("load_defaults");
    let home = tmp.path().join("home");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&work).unwrap();
    let project = agent_runtime::os::real_path(&work).unwrap();
    let loaded = open::load(&home, &project, &work, None, &Args::default()).unwrap();
    assert_eq!(loaded.global, home);
    assert_eq!(loaded.project, project);
    assert_eq!(loaded.session_dir, home.join("sessions"));
    assert!(loaded.session_dir.is_dir());
    assert!(loaded.cfg.warnings.is_empty());
    let tools = loaded.registry.tools.names();
    for name in ["bash", "edit", "read", "write"] {
        assert!(tools.contains(&name.to_string()), "missing tool {name}");
    }
    assert!(loaded
        .registry
        .stores
        .names()
        .contains(&"jsonl".to_string()));
}

#[test]
fn relative_session_dir() {
    let tmp = TempDir::new("relative_session_dir");
    let home = tmp.path().join("home");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&work).unwrap();
    let project = agent_runtime::os::real_path(&work).unwrap();
    let args = Args {
        session_dir: Some(PathBuf::from("rel/s")),
        ..Args::default()
    };
    let loaded = open::load(&home, &project, &work, None, &args).unwrap();
    assert_eq!(loaded.session_dir, work.join("rel/s"));
    assert!(loaded.session_dir.is_dir());
}

#[test]
fn load_errors() {
    let tmp = TempDir::new("load_errors");
    let home = tmp.path().join("home");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&work).unwrap();
    let project = agent_runtime::os::real_path(&work).unwrap();

    std::fs::write(home.join("config.toml"), "model = \n").unwrap();
    let failure = open::load(&home, &project, &work, None, &Args::default())
        .err()
        .unwrap();
    assert_eq!(failure.exit, Exit::Usage);
    assert!(
        failure.line.starts_with("config error: "),
        "{}",
        failure.line
    );
    assert!(!failure.line.contains('\n'));
    std::fs::remove_file(home.join("config.toml")).unwrap();

    let f = work.join("f");
    std::fs::write(&f, "x").unwrap();
    let args = Args {
        session_dir: Some(work.join("f/sub")),
        ..Args::default()
    };
    let failure = open::load(&home, &project, &work, None, &args)
        .err()
        .unwrap();
    assert_eq!(failure.exit, Exit::Usage);
    let prefix = format!(
        "cannot create the session directory {}: ",
        agent_runtime::os::display_path(&work.join("f/sub"))
    );
    assert!(failure.line.starts_with(&prefix), "{}", failure.line);
}

#[tokio::test]
async fn name_errors() {
    let tmp = TempDir::new("name_errors");
    let home = tmp.path().join("home");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&work).unwrap();
    write_models(&home);

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));

    let args = Args {
        profile: Some("nope".to_string()),
        ..Args::default()
    };
    let failure = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .err()
    .unwrap();
    assert_eq!(failure.exit, Exit::Usage);
    assert_eq!(
        failure.line,
        "unknown permission profile 'nope' (see openagent list profiles)"
    );

    let args = Args {
        model: Some("nope".to_string()),
        ..Args::default()
    };
    let failure = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .err()
    .unwrap();
    assert_eq!(failure.exit, Exit::Usage);
    assert_eq!(
        failure.line,
        "unknown model 'nope' (see openagent list models)"
    );

    let failure = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &Args::default(),
        None,
        None,
    )
    .await
    .err()
    .unwrap();
    assert_eq!(failure.exit, Exit::Usage);
    assert_eq!(
        failure.line,
        "no model selected: pass --model or set model in config.toml"
    );

    std::fs::write(home.join("config.toml"), "model = \"ghost\"\n").unwrap();
    let failure = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &Args::default(),
        None,
        None,
    )
    .await
    .err()
    .unwrap();
    assert_eq!(failure.exit, Exit::Usage);
    assert_eq!(
        failure.line,
        "unknown model 'ghost' (see openagent list models)"
    );

    assert_eq!(provider.remaining(), 0);
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn start_with_session_id_and_limits() {
    let tmp = TempDir::new("start_with_session_id_and_limits");
    let home = tmp.path().join("home");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&work).unwrap();
    write_models(&home);
    write_config_model_fake(&home);
    let project = agent_runtime::os::real_path(&work).unwrap();

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));

    let args = Args {
        session_id: Some("s1".to_string()),
        max_steps: Some(2),
        max_cost: Some("1.5".to_string()),
        ..Args::default()
    };
    let opened = open::session(
        loaded(&home, &project, store, provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .unwrap();
    assert!(opened.fresh);
    assert_eq!(opened.id, SessionId("s1".to_string()));

    let mut probe = opened.session.subscribe(1);
    let update = probe.next().await.expect("no first update").unwrap();
    let Update::Event { event } = update else {
        panic!("expected an event update");
    };
    let EventBody::SessionStarted {
        session,
        root,
        names,
        limits,
        ..
    } = event.body
    else {
        panic!("expected SessionStarted");
    };
    assert_eq!(session, SessionId("s1".to_string()));
    assert_eq!(root, project.to_string_lossy().to_string());
    assert_eq!(
        limits,
        Limits {
            max_steps: Some(2),
            max_cost_micros: Some(1_500_000)
        }
    );
    assert_eq!(names.model, "fake");
    assert_eq!(names.env, "local");
    assert_eq!(names.compactor, "summary");
    assert_eq!(
        names.tools,
        vec![
            "bash".to_string(),
            "edit".to_string(),
            "read".to_string(),
            "write".to_string()
        ]
    );
    assert_eq!(
        names.extensions,
        vec![
            "instructions".to_string(),
            "skills".to_string(),
            "permissions".to_string(),
            "mcp".to_string()
        ]
    );
    assert_eq!(names.profile, "default");
    drop_opened(opened).await;
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn resume_and_reuse() {
    let tmp = TempDir::new("resume_and_reuse");
    let home = tmp.path().join("home");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&work).unwrap();
    write_models(&home);
    write_config_model_fake(&home);

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));

    let args = Args {
        session_id: Some("s1".to_string()),
        ..Args::default()
    };
    let opened = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .unwrap();
    assert!(opened.fresh);
    assert_eq!(opened.id, SessionId("s1".to_string()));
    drop_opened(opened).await;

    let args = Args {
        resume: Some("s1".to_string()),
        ..Args::default()
    };
    let opened = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .unwrap();
    assert!(!opened.fresh);
    assert_eq!(opened.id, SessionId("s1".to_string()));
    drop_opened(opened).await;

    let args = Args {
        session_id: Some("s1".to_string()),
        ..Args::default()
    };
    let opened = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .unwrap();
    assert!(!opened.fresh);
    assert_eq!(opened.id, SessionId("s1".to_string()));
    drop_opened(opened).await;

    std::fs::write(home.join("config.toml"), "").unwrap();
    let args = Args {
        resume: Some("s1".to_string()),
        ..Args::default()
    };
    let opened = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .unwrap();
    assert!(!opened.fresh);
    assert_eq!(opened.id, SessionId("s1".to_string()));
    drop_opened(opened).await;

    assert_eq!(provider.remaining(), 0);
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn resume_not_found_and_random_id() {
    let tmp = TempDir::new("resume_not_found_and_random_id");
    let home = tmp.path().join("home");
    let work = tmp.path().join("work");
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&work).unwrap();
    write_models(&home);
    write_config_model_fake(&home);

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));

    let args = Args {
        resume: Some("nope".to_string()),
        ..Args::default()
    };
    let failure = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .err()
    .unwrap();
    assert_eq!(failure.exit, Exit::Usage);
    assert_eq!(
        failure.line,
        format!(
            "session 'nope' not found in {}",
            agent_runtime::os::display_path(&home.join("sessions"))
        )
    );

    let opened = open::session(
        loaded(&home, &work, store.clone(), provider.clone(), None),
        &Args::default(),
        None,
        None,
    )
    .await
    .unwrap();
    assert!(opened.fresh);
    assert!(agent_runtime::is_session_id(&opened.id.0));
    drop_opened(opened).await;

    assert_eq!(provider.remaining(), 0);
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn ro_roots_trusted_project_dirs() {
    let tmp = TempDir::new("ro_roots_trusted_project_dirs");
    std::fs::create_dir_all(tmp.path().join("home")).unwrap();
    std::fs::create_dir_all(tmp.path().join("user")).unwrap();
    std::fs::create_dir_all(tmp.path().join("work")).unwrap();
    let home = agent_runtime::os::real_path(&tmp.path().join("home")).unwrap();
    let user = agent_runtime::os::real_path(&tmp.path().join("user")).unwrap();
    let work = agent_runtime::os::real_path(&tmp.path().join("work")).unwrap();
    write_models(&home);
    std::fs::write(
        home.join("config.toml"),
        format!(
            "model = \"fake\"\n[trust]\nprojects = ['{}']\n",
            work.display()
        ),
    )
    .unwrap();
    std::fs::create_dir_all(home.join("skills")).unwrap();
    std::fs::create_dir_all(user.join(".agents/skills")).unwrap();
    std::fs::create_dir_all(work.join(".open-agent")).unwrap();
    std::fs::create_dir_all(work.join(".agents")).unwrap();

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let captured: Arc<Mutex<Vec<Vec<PathBuf>>>> = Arc::new(Mutex::new(Vec::new()));

    let opened = open::session(
        loaded(
            &home,
            &work,
            store,
            provider.clone(),
            Some(captured.clone()),
        ),
        &Args::default(),
        Some(user.clone()),
        None,
    )
    .await
    .unwrap();
    drop_opened(opened).await;

    let captured = captured.lock().unwrap();
    assert_eq!(captured.len(), 1);
    assert_eq!(
        captured[0],
        vec![
            agent_runtime::os::real_path(&home.join("skills")).unwrap(),
            agent_runtime::os::real_path(&user.join(".agents/skills")).unwrap(),
            agent_runtime::os::real_path(&work.join(".open-agent")).unwrap(),
            agent_runtime::os::real_path(&work.join(".agents")).unwrap(),
            work.join(".git"),
        ]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn ro_roots_untrusted_project_not_listed() {
    let tmp = TempDir::new("ro_roots_untrusted_project_not_listed");
    std::fs::create_dir_all(tmp.path().join("home")).unwrap();
    std::fs::create_dir_all(tmp.path().join("user")).unwrap();
    std::fs::create_dir_all(tmp.path().join("work")).unwrap();
    let home = agent_runtime::os::real_path(&tmp.path().join("home")).unwrap();
    let user = agent_runtime::os::real_path(&tmp.path().join("user")).unwrap();
    let work = agent_runtime::os::real_path(&tmp.path().join("work")).unwrap();
    write_models(&home);
    write_config_model_fake(&home);
    std::fs::create_dir_all(home.join("skills")).unwrap();
    std::fs::create_dir_all(user.join(".agents/skills")).unwrap();
    std::fs::create_dir_all(work.join(".open-agent")).unwrap();
    std::fs::create_dir_all(work.join(".agents")).unwrap();

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let captured: Arc<Mutex<Vec<Vec<PathBuf>>>> = Arc::new(Mutex::new(Vec::new()));

    let opened = open::session(
        loaded(
            &home,
            &work,
            store,
            provider.clone(),
            Some(captured.clone()),
        ),
        &Args::default(),
        Some(user.clone()),
        None,
    )
    .await
    .unwrap();
    drop_opened(opened).await;

    let captured = captured.lock().unwrap();
    assert_eq!(captured.len(), 1);
    assert_eq!(
        captured[0],
        vec![
            agent_runtime::os::real_path(&home.join("skills")).unwrap(),
            agent_runtime::os::real_path(&user.join(".agents/skills")).unwrap(),
            work.join(".git"),
        ]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn ro_roots_global_inside_project() {
    let tmp = TempDir::new("ro_roots_global_inside_project");
    std::fs::create_dir_all(tmp.path().join("work")).unwrap();
    let work = agent_runtime::os::real_path(&tmp.path().join("work")).unwrap();

    {
        let g = work.join("g");
        std::fs::create_dir_all(&g).unwrap();
        write_models(&g);
        write_config_model_fake(&g);
        std::fs::create_dir_all(g.join("skills")).unwrap();

        let store = Arc::new(MemStore::new());
        let provider = Arc::new(FakeProvider::new(Vec::new()));
        let captured: Arc<Mutex<Vec<Vec<PathBuf>>>> = Arc::new(Mutex::new(Vec::new()));

        let opened = open::session(
            loaded(&g, &work, store, provider.clone(), Some(captured.clone())),
            &Args::default(),
            None,
            None,
        )
        .await
        .unwrap();
        drop_opened(opened).await;

        let captured = captured.lock().unwrap();
        assert_eq!(captured.len(), 1);
        assert_eq!(
            captured[0],
            vec![
                agent_runtime::os::real_path(&g.join("skills")).unwrap(),
                agent_runtime::os::real_path(&g).unwrap(),
                work.join(".git"),
            ]
        );
        assert_eq!(provider.remaining(), 0);
    }

    {
        let g_raw = PathBuf::from(format!("{}-g", work.to_string_lossy()));
        std::fs::create_dir_all(&g_raw).unwrap();
        let g = agent_runtime::os::real_path(&g_raw).unwrap();
        write_models(&g);
        write_config_model_fake(&g);
        std::fs::create_dir_all(g.join("skills")).unwrap();

        let store = Arc::new(MemStore::new());
        let provider = Arc::new(FakeProvider::new(Vec::new()));
        let captured: Arc<Mutex<Vec<Vec<PathBuf>>>> = Arc::new(Mutex::new(Vec::new()));

        let opened = open::session(
            loaded(&g, &work, store, provider.clone(), Some(captured.clone())),
            &Args::default(),
            None,
            None,
        )
        .await
        .unwrap();
        drop_opened(opened).await;

        let captured = captured.lock().unwrap();
        assert_eq!(captured.len(), 1);
        assert_eq!(
            captured[0],
            vec![
                agent_runtime::os::real_path(&g.join("skills")).unwrap(),
                work.join(".git"),
            ]
        );
        assert_eq!(provider.remaining(), 0);
    }
}

#[tokio::test]
async fn ro_roots_git_dir() {
    {
        let tmp = TempDir::new("ro_roots_git_dir_trusted");
        std::fs::create_dir_all(tmp.path().join("home")).unwrap();
        std::fs::create_dir_all(tmp.path().join("user")).unwrap();
        std::fs::create_dir_all(tmp.path().join("work")).unwrap();
        let home = agent_runtime::os::real_path(&tmp.path().join("home")).unwrap();
        let user = agent_runtime::os::real_path(&tmp.path().join("user")).unwrap();
        let work = agent_runtime::os::real_path(&tmp.path().join("work")).unwrap();
        write_models(&home);
        std::fs::write(
            home.join("config.toml"),
            format!(
                "model = \"fake\"\n[trust]\nprojects = ['{}']\n",
                work.display()
            ),
        )
        .unwrap();
        std::fs::create_dir_all(home.join("skills")).unwrap();
        std::fs::create_dir_all(user.join(".agents/skills")).unwrap();
        std::fs::create_dir_all(work.join(".open-agent")).unwrap();
        std::fs::create_dir_all(work.join(".agents")).unwrap();
        std::fs::create_dir_all(work.join(".git")).unwrap();

        let store = Arc::new(MemStore::new());
        let provider = Arc::new(FakeProvider::new(Vec::new()));
        let captured: Arc<Mutex<Vec<Vec<PathBuf>>>> = Arc::new(Mutex::new(Vec::new()));

        let opened = open::session(
            loaded(
                &home,
                &work,
                store,
                provider.clone(),
                Some(captured.clone()),
            ),
            &Args::default(),
            Some(user.clone()),
            None,
        )
        .await
        .unwrap();
        drop_opened(opened).await;

        let captured = captured.lock().unwrap();
        assert_eq!(captured.len(), 1);
        assert_eq!(
            captured[0],
            vec![
                agent_runtime::os::real_path(&home.join("skills")).unwrap(),
                agent_runtime::os::real_path(&user.join(".agents/skills")).unwrap(),
                agent_runtime::os::real_path(&work.join(".open-agent")).unwrap(),
                agent_runtime::os::real_path(&work.join(".agents")).unwrap(),
                agent_runtime::os::real_path(&work.join(".git")).unwrap(),
            ]
        );
        assert_eq!(provider.remaining(), 0);
    }

    {
        let tmp = TempDir::new("ro_roots_git_dir_untrusted");
        std::fs::create_dir_all(tmp.path().join("home")).unwrap();
        std::fs::create_dir_all(tmp.path().join("user")).unwrap();
        std::fs::create_dir_all(tmp.path().join("work")).unwrap();
        let home = agent_runtime::os::real_path(&tmp.path().join("home")).unwrap();
        let user = agent_runtime::os::real_path(&tmp.path().join("user")).unwrap();
        let work = agent_runtime::os::real_path(&tmp.path().join("work")).unwrap();
        write_models(&home);
        write_config_model_fake(&home);
        std::fs::create_dir_all(home.join("skills")).unwrap();
        std::fs::create_dir_all(user.join(".agents/skills")).unwrap();
        std::fs::create_dir_all(work.join(".git")).unwrap();

        let store = Arc::new(MemStore::new());
        let provider = Arc::new(FakeProvider::new(Vec::new()));
        let captured: Arc<Mutex<Vec<Vec<PathBuf>>>> = Arc::new(Mutex::new(Vec::new()));

        let opened = open::session(
            loaded(
                &home,
                &work,
                store,
                provider.clone(),
                Some(captured.clone()),
            ),
            &Args::default(),
            Some(user.clone()),
            None,
        )
        .await
        .unwrap();
        drop_opened(opened).await;

        let captured = captured.lock().unwrap();
        assert_eq!(captured.len(), 1);
        assert_eq!(
            captured[0],
            vec![
                agent_runtime::os::real_path(&home.join("skills")).unwrap(),
                agent_runtime::os::real_path(&user.join(".agents/skills")).unwrap(),
                agent_runtime::os::real_path(&work.join(".git")).unwrap(),
            ]
        );
        assert_eq!(provider.remaining(), 0);
    }

    {
        let tmp = TempDir::new("ro_roots_git_dir_file");
        std::fs::create_dir_all(tmp.path().join("home")).unwrap();
        std::fs::create_dir_all(tmp.path().join("user")).unwrap();
        std::fs::create_dir_all(tmp.path().join("work")).unwrap();
        let home = agent_runtime::os::real_path(&tmp.path().join("home")).unwrap();
        let user = agent_runtime::os::real_path(&tmp.path().join("user")).unwrap();
        let work = agent_runtime::os::real_path(&tmp.path().join("work")).unwrap();
        write_models(&home);
        write_config_model_fake(&home);
        std::fs::create_dir_all(home.join("skills")).unwrap();
        std::fs::create_dir_all(user.join(".agents/skills")).unwrap();
        std::fs::write(work.join(".git"), "gitdir: x\n").unwrap();

        let store = Arc::new(MemStore::new());
        let provider = Arc::new(FakeProvider::new(Vec::new()));
        let captured: Arc<Mutex<Vec<Vec<PathBuf>>>> = Arc::new(Mutex::new(Vec::new()));

        let opened = open::session(
            loaded(
                &home,
                &work,
                store,
                provider.clone(),
                Some(captured.clone()),
            ),
            &Args::default(),
            Some(user.clone()),
            None,
        )
        .await
        .unwrap();
        drop_opened(opened).await;

        let captured = captured.lock().unwrap();
        assert_eq!(captured.len(), 1);
        assert_eq!(
            captured[0],
            vec![
                agent_runtime::os::real_path(&home.join("skills")).unwrap(),
                agent_runtime::os::real_path(&user.join(".agents/skills")).unwrap(),
                work.join(".git"),
            ]
        );
        assert_eq!(provider.remaining(), 0);
    }
}

#[tokio::test]
async fn resume_in_another_project_is_rejected() {
    let tmp = TempDir::new("resume_another_project");
    let home = tmp.path().join("home");
    let work_a = tmp.path().join("a");
    let work_b = tmp.path().join("b");
    for dir in [&home, &work_a, &work_b] {
        std::fs::create_dir_all(dir).unwrap();
    }
    write_models(&home);
    write_config_model_fake(&home);
    let work_a = agent_runtime::os::real_path(&work_a).unwrap();
    let work_b = agent_runtime::os::real_path(&work_b).unwrap();

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let args = Args {
        session_id: Some("s1".to_string()),
        ..Args::default()
    };
    let opened = open::session(
        loaded(&home, &work_a, store.clone(), provider.clone(), None),
        &args,
        None,
        None,
    )
    .await
    .unwrap();
    assert!(opened.fresh);
    drop_opened(opened).await;

    let expected = format!(
        "session s1 was started in {}; run openagent from that directory (current: {})",
        agent_runtime::os::display_path(&work_a),
        agent_runtime::os::display_path(&work_b)
    );
    let before = store.read(&SessionId("s1".into()), 1).await.unwrap().len();

    let resume = Args {
        resume: Some("s1".to_string()),
        ..Args::default()
    };
    let result = open::session(
        loaded(&home, &work_b, store.clone(), provider.clone(), None),
        &resume,
        None,
        None,
    )
    .await;
    assert!(
        result.is_err(),
        "resume in another project must be rejected"
    );
    let failure = match result {
        Err(failure) => failure,
        Ok(_) => unreachable!("checked is_err"),
    };
    assert_eq!(failure.exit, Exit::Usage);
    assert_eq!(failure.line, expected);
    assert_eq!(
        store.read(&SessionId("s1".into()), 1).await.unwrap().len(),
        before
    );

    let reuse = Args {
        session_id: Some("s1".to_string()),
        ..Args::default()
    };
    let result = open::session(
        loaded(&home, &work_b, store.clone(), provider.clone(), None),
        &reuse,
        None,
        None,
    )
    .await;
    assert!(
        result.is_err(),
        "session-id reuse in another project must be rejected"
    );
    let failure = match result {
        Err(failure) => failure,
        Ok(_) => unreachable!("checked is_err"),
    };
    assert_eq!(failure.exit, Exit::Usage);
    assert_eq!(failure.line, expected);
    assert_eq!(
        store.read(&SessionId("s1".into()), 1).await.unwrap().len(),
        before
    );

    let resume = Args {
        resume: Some("s1".to_string()),
        ..Args::default()
    };
    let opened = open::session(
        loaded(&home, &work_a, store.clone(), provider.clone(), None),
        &resume,
        None,
        None,
    )
    .await
    .unwrap();
    assert!(!opened.fresh);
    drop_opened(opened).await;
}
