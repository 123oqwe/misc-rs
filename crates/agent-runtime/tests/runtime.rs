//! 运行时（4.2、R3、R13、R15、R17、RT1、RT8）：`Runtime::new`、`start`、`open`、`list`、会话表，以及
//! `RuntimeHandle` 背后的 `LiveRuntimeLink`。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use async_trait::async_trait;
use serde_json::json;

use agent_runtime::testkit::{
    FakeAction, FakeClock, FakeCompactor, FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool,
    FixedIds, FixtureExt, FixturePlan, HookPoint, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, AssembleCtx, Assembly, Block, CallError, CallId, CallInfo, CancelMode, Caps, Compat,
    Concurrency, EffectClass, Effort, Env, EnvError, Event, EventBody, ExtError, Extension,
    InboundDraft, InterruptCause, Json, KeyRef, Labels, Limits, ModelEntry, ModelResponse, Names,
    Origin, Overrides, Price, Progress, ResultStatus, Runtime, RuntimeError, RuntimeOptions,
    RuntimeParts, SecretError, Secrets, Seq, SessionConfig, SessionId, Source, Status, StopCause,
    StopReason, Store, StoreError, SuspendReason, Table, Timeouts, Tool, ToolCtx, ToolOutcome,
    ToolSpec, TruncateLimits, Update, Usage, Verdict, LOG_VERSION,
};

/// sha256("SYS")：装配记录里 system 内容块的 hash。
const SYS_HASH: &str = "96bf182b2c5d7516a2d884a8250f79221400f455a5063eba48e7e786cd5e19ac";
/// sha256("[]")：空工具清单序列化后的内容块 hash。
const TOOLS_HASH: &str = "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945";

fn s1() -> SessionId {
    SessionId("s1".to_string())
}

fn sid(name: &str) -> SessionId {
    SessionId(name.to_string())
}

fn text(s: &str) -> Block {
    Block::Text {
        text: s.to_string(),
    }
}

fn draft_text(s: &str) -> InboundDraft {
    InboundDraft {
        origin: Origin::User,
        content: vec![text(s)],
        labels: Labels::new(),
    }
}

fn fake_usage() -> Usage {
    Usage {
        model: "fake".to_string(),
        served_by: "fake".to_string(),
        input_tokens: 0,
        output_tokens: 0,
        cache_read: 0,
        cache_write: 0,
        context_used: 0,
        context_window: 0,
        cost_micros: 0,
        call: None,
    }
}

fn respond_reply(text: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: vec![Block::Text {
                text: text.to_string(),
            }],
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage: fake_usage(),
        },
    }
}

fn tool_call_reply(name: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: vec![Block::ToolCall {
                id: CallId("c3_0".to_string()),
                name: name.to_string(),
                args: json!({}),
                raw: None,
            }],
            stop: StopReason::ToolUse,
            served_by: "fake".to_string(),
            usage: fake_usage(),
        },
    }
}

fn code() -> Source {
    Source::Code {
        package: "test".to_string(),
    }
}

fn model_entry(protocol: &str) -> ModelEntry {
    ModelEntry {
        vendor: "fake".to_string(),
        protocol: protocol.to_string(),
        id: "fake".to_string(),
        base_url: String::new(),
        key: KeyRef::Env("FAKE_API_KEY".to_string()),
        window: 0,
        price: Price {
            input: 0,
            output: 0,
            cache_read: 0,
            cache_write: 0,
            above: None,
        },
        caps: Caps {
            images: false,
            parallel_tools: false,
            thinking: false,
        },
        compat: Compat::default(),
        options: BTreeMap::new(),
        timeouts: Timeouts::default(),
    }
}

fn canonical_root(cfg: &SessionConfig) -> String {
    MemEnv::with_ro_roots(cfg.root.clone(), cfg.ro_roots.clone())
        .root()
        .to_str()
        .unwrap()
        .to_string()
}

fn base_cfg() -> SessionConfig {
    SessionConfig {
        id: None,
        store: "mem".to_string(),
        root: PathBuf::from("/w"),
        ro_roots: vec![],
        names: Names {
            model: "m".to_string(),
            env: "mem".to_string(),
            compactor: "none".to_string(),
            ..Names::default()
        },
        limits: Limits::default(),
        labels: Labels::default(),
        ask: AskMode::Suspend,
    }
}

fn default_registry(store: Arc<MemStore>, provider: Arc<FakeProvider>) -> agent_runtime::Registry {
    let mut registry = agent_runtime::Registry::new();
    registry.stores.add("mem", store, code()).unwrap();
    registry.providers.add("fake", provider, code()).unwrap();
    registry
        .envs
        .add(
            "mem",
            Arc::new(
                |root: &Path, ro_roots: &[PathBuf]| -> Result<Arc<dyn Env>, EnvError> {
                    Ok(Arc::new(MemEnv::with_ro_roots(
                        root.to_path_buf(),
                        ro_roots.to_vec(),
                    )))
                },
            ),
            code(),
        )
        .unwrap();
    registry
        .compactors
        .add("none", Arc::new(FakeCompactor::new(vec![])), code())
        .unwrap();
    registry
}

fn default_models() -> Table<ModelEntry> {
    let mut models = Table::new();
    models.add("m", model_entry("fake"), code()).unwrap();
    models
}

struct NoSecrets;

impl Secrets for NoSecrets {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Err(SecretError {
            message: "no secrets".to_string(),
        })
    }
}

fn build_runtime(
    registry: agent_runtime::Registry,
    models: Table<ModelEntry>,
    clock: Arc<FakeClock>,
) -> Runtime {
    let mut prompts = Table::new();
    prompts.add("system", "SYS".to_string(), code()).unwrap();
    let parts = RuntimeParts {
        registry,
        models,
        prompts,
        clock,
        ids: Arc::new(FixedIds::new(vec![s1(), sid("s2")])),
        secrets: Arc::new(NoSecrets),
        diagnostics: None,
        options: RuntimeOptions {
            ext: BTreeMap::new(),
            abort_grace_ms: 2000,
            truncate: TruncateLimits {
                max_lines: 2000,
                max_bytes: 51200,
            },
        },
    };
    Runtime::new(parts)
}

fn build_runtime_with_ext(
    registry: agent_runtime::Registry,
    models: Table<ModelEntry>,
    clock: Arc<FakeClock>,
    ext: BTreeMap<String, Json>,
) -> Runtime {
    let mut prompts = Table::new();
    prompts.add("system", "SYS".to_string(), code()).unwrap();
    let parts = RuntimeParts {
        registry,
        models,
        prompts,
        clock,
        ids: Arc::new(FixedIds::new(vec![s1(), sid("s2")])),
        secrets: Arc::new(NoSecrets),
        diagnostics: None,
        options: RuntimeOptions {
            ext,
            abort_grace_ms: 2000,
            truncate: TruncateLimits {
                max_lines: 2000,
                max_bytes: 51200,
            },
        },
    };
    Runtime::new(parts)
}

async fn next_update(
    stream: &mut agent_runtime::UpdateStream,
) -> Option<Result<Update, RuntimeError>> {
    match tokio::time::timeout(Duration::from_secs(60), stream.next()).await {
        Ok(result) => result,
        Err(_) => panic!("stream read timed out"),
    }
}

async fn next_event(stream: &mut agent_runtime::UpdateStream) -> Event {
    match next_update(stream).await {
        Some(Ok(Update::Event { event })) => event,
        other => panic!("expected event, got {other:?}"),
    }
}

async fn read_to_settled(stream: &mut agent_runtime::UpdateStream) -> Status {
    loop {
        match next_update(stream).await {
            Some(Ok(Update::Settled { status })) => return status,
            Some(Ok(Update::Event { .. })) => {}
            other => panic!("expected settled, got {other:?}"),
        }
    }
}

async fn wait_lock_released(store: &Arc<MemStore>, id: &SessionId) {
    for _ in 0..100_000 {
        if store.lock(id).await.is_ok() {
            return;
        }
        tokio::task::yield_now().await;
    }
    panic!("lock never released");
}

/// 丢掉运行时：连同它表里的 Session 一起丢，驱动才退出、放写锁。
fn drop_runtime(_rt: Runtime) {}

fn started_event(id: &SessionId, names: Names) -> Event {
    Event {
        v: LOG_VERSION,
        seq: 1,
        at_ms: 1000,
        body: EventBody::SessionStarted {
            session: id.clone(),
            root: canonical_root(&base_cfg()),
            names,
            limits: Limits::default(),
            labels: Labels::new(),
        },
    }
}

fn assert_assembly_data(data: &agent_runtime::Json) {
    assert_eq!(data["system"]["hash"].as_str().unwrap(), SYS_HASH);
    assert_eq!(data["system"]["len"].as_u64().unwrap(), 3);
    assert_eq!(data["system"]["media_type"].as_str().unwrap(), "text/plain");
    assert_eq!(data["tools"]["hash"].as_str().unwrap(), TOOLS_HASH);
    assert_eq!(data["tools"]["len"].as_u64().unwrap(), 2);
    assert_eq!(
        data["tools"]["media_type"].as_str().unwrap(),
        "application/json"
    );
}

// ───────────────────────────── 用例 ─────────────────────────────

#[tokio::test]
async fn start_first_step_done() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let cfg = base_cfg();
    let session = rt.start(cfg.clone()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 2);
    assert_eq!(log[0].v, LOG_VERSION);
    assert_eq!(log[0].seq, 1);
    assert_eq!(log[0].at_ms, 1000);
    match &log[0].body {
        EventBody::SessionStarted {
            session,
            root,
            names,
            ..
        } => {
            assert_eq!(session, &s1());
            assert_eq!(root, &canonical_root(&cfg));
            assert_eq!(names, &cfg.names);
        }
        other => panic!("expected SessionStarted, got {other:?}"),
    }
    match &log[1].body {
        EventBody::Custom { owner, kind, data } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "assembly");
            assert_assembly_data(data);
        }
        other => panic!("expected Custom, got {other:?}"),
    }
    assert_eq!(session.status(), Status::Idle);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn unknown_names() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );

    let mut cfg = base_cfg();
    cfg.id = Some(sid("s9"));
    cfg.store = "nope".to_string();
    assert_eq!(
        rt.start(cfg.clone()).await.err(),
        Some(RuntimeError::UnknownName {
            table: "stores".to_string(),
            name: "nope".to_string(),
        })
    );

    cfg.store = "mem".to_string();
    cfg.names.model = "nope".to_string();
    assert_eq!(
        rt.start(cfg.clone()).await.err(),
        Some(RuntimeError::UnknownName {
            table: "models".to_string(),
            name: "nope".to_string(),
        })
    );

    let mut models = default_models();
    models.add("m2", model_entry("zzz"), code()).unwrap();
    let rt2 = build_runtime(
        default_registry(store.clone(), provider.clone()),
        models,
        Arc::new(FakeClock::new(1000)),
    );
    cfg.names.model = "m2".to_string();
    assert_eq!(
        rt2.start(cfg.clone()).await.err(),
        Some(RuntimeError::UnknownName {
            table: "providers".to_string(),
            name: "zzz".to_string(),
        })
    );

    cfg.names.model = "m".to_string();
    cfg.names.env = "nope".to_string();
    assert_eq!(
        rt.start(cfg.clone()).await.err(),
        Some(RuntimeError::UnknownName {
            table: "envs".to_string(),
            name: "nope".to_string(),
        })
    );

    cfg.names.env = "mem".to_string();
    cfg.names.compactor = "nope".to_string();
    assert_eq!(
        rt.start(cfg.clone()).await.err(),
        Some(RuntimeError::UnknownName {
            table: "compactors".to_string(),
            name: "nope".to_string(),
        })
    );

    cfg.names.compactor = "none".to_string();
    cfg.names.effort = Some("max".to_string());
    assert_eq!(
        rt.start(cfg.clone()).await.err(),
        Some(RuntimeError::UnknownName {
            table: "effort".to_string(),
            name: "max".to_string(),
        })
    );

    cfg.names.effort = None;
    let session = rt.start(cfg).await.unwrap();
    assert_eq!(session.status(), Status::Idle);
}

#[tokio::test]
async fn bad_id() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let mut cfg = base_cfg();
    cfg.id = Some(SessionId("Bad".to_string()));
    assert_eq!(
        rt.start(cfg).await.err(),
        Some(RuntimeError::Store(StoreError::BadSessionId {
            id: "Bad".to_string(),
        }))
    );
}

#[tokio::test]
async fn start_adopts_empty_session() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    store.create(&sid("s5")).await.unwrap();
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let mut cfg = base_cfg();
    cfg.id = Some(sid("s5"));
    let session = rt.start(cfg.clone()).await.unwrap();
    let log = store.read(&sid("s5"), 1).await.unwrap();
    assert_eq!(log.len(), 2);
    assert_eq!(log[0].seq, 1);
    assert_eq!(log[0].at_ms, 1000);
    match &log[0].body {
        EventBody::SessionStarted { session, root, .. } => {
            assert_eq!(session, &sid("s5"));
            assert_eq!(root, &canonical_root(&cfg));
        }
        other => panic!("expected SessionStarted, got {other:?}"),
    }
    assert!(matches!(log[1].body, EventBody::Custom { .. }));
    assert_eq!(session.status(), Status::Idle);
}

#[tokio::test]
async fn start_existing_nonempty() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let mut cfg = base_cfg();
    cfg.id = Some(sid("s6"));
    store.create(&sid("s6")).await.unwrap();
    let names = cfg.names.clone();
    store
        .append(
            &sid("s6"),
            0,
            &[Event {
                v: LOG_VERSION,
                seq: 1,
                at_ms: 1,
                body: EventBody::SessionStarted {
                    session: sid("s6"),
                    root: canonical_root(&cfg),
                    names,
                    limits: Limits::default(),
                    labels: Labels::new(),
                },
            }],
        )
        .await
        .unwrap();
    assert_eq!(
        rt.start(cfg).await.err(),
        Some(RuntimeError::Store(StoreError::Exists { id: sid("s6") }))
    );
    assert_eq!(store.read(&sid("s6"), 1).await.unwrap().len(), 1);

    let session = rt
        .open("mem", &sid("s6"), Overrides::default())
        .await
        .unwrap();
    let log = store.read(&sid("s6"), 1).await.unwrap();
    assert_eq!(log.len(), 2);
    assert!(matches!(log[1].body, EventBody::Custom { .. }));
    assert_eq!(session.status(), Status::Idle);
}

#[tokio::test]
async fn open_while_open_locked() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let _session = rt.start(base_cfg()).await.unwrap();
    assert_eq!(
        rt.open("mem", &s1(), Overrides::default()).await.err(),
        Some(RuntimeError::Store(StoreError::Locked { id: s1() }))
    );
}

#[tokio::test]
async fn reopen_after_runtime_dropped() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![respond_reply("hello")]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    let session = rt.start(base_cfg()).await.unwrap();
    let mut stream = session.subscribe(1);
    assert_eq!(session.send(draft_text("hi"), None).await, Ok(3));
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let rt2 = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 6);
    assert!(matches!(log[5].body, EventBody::Custom { .. }));
    assert_eq!(session2.status(), Status::Idle);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn open_crash_recover() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    store.create(&s1()).await.unwrap();
    store
        .append(
            &s1(),
            0,
            &[
                started_event(&s1(), base_cfg().names),
                Event {
                    v: LOG_VERSION,
                    seq: 2,
                    at_ms: 1000,
                    body: EventBody::Inbound {
                        origin: Origin::User,
                        content: vec![text("hi")],
                        labels: Labels::new(),
                        request_id: None,
                    },
                },
            ],
        )
        .await
        .unwrap();
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let session = rt.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 4);
    assert!(matches!(log[2].body, EventBody::Custom { .. }));
    assert!(matches!(
        log[3].body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert!(matches!(
        session.status(),
        Status::Interrupted {
            cause: StopCause::Crashed,
            ..
        }
    ));
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn open_model_switch() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![respond_reply("hello")]));
    let clock = Arc::new(FakeClock::new(1000));
    store.create(&s1()).await.unwrap();
    store
        .append(&s1(), 0, &[started_event(&s1(), base_cfg().names)])
        .await
        .unwrap();
    let mut models = default_models();
    models.add("m2", model_entry("fake"), code()).unwrap();
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        models,
        clock.clone(),
    );
    let session = rt
        .open(
            "mem",
            &s1(),
            Overrides {
                model: Some("m2".to_string()),
                ..Overrides::default()
            },
        )
        .await
        .unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 3);
    assert!(matches!(log[1].body, EventBody::Custom { .. }));
    match &log[2].body {
        EventBody::Custom { owner, kind, data } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "model_switch");
            assert_eq!(data["from"].as_str().unwrap(), "m");
            assert_eq!(data["to"].as_str().unwrap(), "m2");
        }
        other => panic!("expected model_switch, got {other:?}"),
    }
    let mut stream = session.subscribe(1);
    session.send(draft_text("hi"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);
    let requests = provider.requests();
    assert_eq!(requests[0].model, "m2");

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let rt2 = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    assert_eq!(
        rt2.open(
            "mem",
            &s1(),
            Overrides {
                model: Some("m9".to_string()),
                ..Overrides::default()
            },
        )
        .await
        .err(),
        Some(RuntimeError::UnknownName {
            table: "models".to_string(),
            name: "m9".to_string(),
        })
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn open_corrupt_and_missing() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    store.create(&sid("s3")).await.unwrap();
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    assert_eq!(
        rt.open("mem", &sid("s3"), Overrides::default()).await.err(),
        Some(RuntimeError::Store(StoreError::Corrupt {
            message: "the session has no SessionStarted event".to_string(),
        }))
    );
    assert_eq!(
        rt.open("mem", &sid("s4"), Overrides::default()).await.err(),
        Some(RuntimeError::Store(StoreError::NotFound { id: sid("s4") }))
    );
}

#[tokio::test]
async fn driver_stop_then_reopen() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let session = rt.start(base_cfg()).await.unwrap();
    let mut stream = session.subscribe(1);
    store.fail_append(1);
    assert_eq!(
        session.send(draft_text("hi"), None).await.err(),
        Some(CallError::Failed(RuntimeError::Stopped {
            message: "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
                .to_string(),
        }))
    );
    let e1 = next_event(&mut stream).await;
    assert_eq!(e1.seq, 1);
    assert!(matches!(e1.body, EventBody::SessionStarted { .. }));
    let e2 = next_event(&mut stream).await;
    assert_eq!(e2.seq, 2);
    assert!(matches!(e2.body, EventBody::Custom { .. }));
    match next_update(&mut stream).await {
        Some(Err(RuntimeError::Stopped { message })) => assert_eq!(
            message,
            "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
        ),
        other => panic!("expected Stopped, got {other:?}"),
    }
    assert!(next_update(&mut stream).await.is_none());
    let _session2 = rt.open("mem", &s1(), Overrides::default()).await.unwrap();
}

#[tokio::test]
async fn start_fails_then_start_again() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let mut cfg = base_cfg();
    cfg.id = Some(s1());
    store.fail_append(1);
    assert_eq!(
        rt.start(cfg.clone()).await.err(),
        Some(RuntimeError::Store(StoreError::Io {
            message: "MemStore: injected append failure".to_string(),
        }))
    );
    let session = rt.start(cfg).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 2);
    assert_eq!(log[0].v, LOG_VERSION);
    assert_eq!(log[0].seq, 1);
    assert_eq!(log[0].at_ms, 1000);
    match &log[0].body {
        EventBody::SessionStarted { session, names, .. } => {
            assert_eq!(session, &s1());
            assert_eq!(names, &base_cfg().names);
        }
        other => panic!("expected SessionStarted, got {other:?}"),
    }
    match &log[1].body {
        EventBody::Custom { data, .. } => assert_assembly_data(data),
        other => panic!("expected Custom, got {other:?}"),
    }
    assert_eq!(session.status(), Status::Idle);
    assert_eq!(
        store.lock(&s1()).await.err(),
        Some(StoreError::Locked { id: s1() })
    );
}

#[tokio::test]
async fn open_fails_then_open_again() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    let session = rt.start(base_cfg()).await.unwrap();
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let rt2 = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    store.fail_append(1);
    assert_eq!(
        rt2.open("mem", &s1(), Overrides::default()).await.err(),
        Some(RuntimeError::Store(StoreError::Io {
            message: "MemStore: injected append failure".to_string(),
        }))
    );
    assert_eq!(store.read(&s1(), 1).await.unwrap().len(), 2);

    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 3);
    match &log[2].body {
        EventBody::Custom { data, .. } => assert_assembly_data(data),
        other => panic!("expected Custom, got {other:?}"),
    }
    assert_eq!(session2.status(), Status::Idle);
    assert!(provider.requests().is_empty());
}

struct Slow;

#[async_trait]
impl Extension for Slow {
    fn name(&self) -> &str {
        "slow"
    }

    async fn assemble(&self, _ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        std::future::pending::<Result<Assembly, ExtError>>().await
    }
}

#[tokio::test(start_paused = true)]
async fn start_cancelled_then_start_again() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .extensions
        .add("slow", Arc::new(Slow) as Arc<dyn Extension>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock);
    let mut cfg = base_cfg();
    cfg.id = Some(s1());
    cfg.names.extensions = vec!["slow".to_string()];
    let r1 = tokio::time::timeout(Duration::from_millis(50), rt.start(cfg.clone())).await;
    assert!(r1.is_err());
    assert_eq!(
        store.read(&s1(), 1).await.err(),
        Some(StoreError::NotFound { id: s1() })
    );

    cfg.names.extensions = vec![];
    let session = rt.start(cfg).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 2);
    match &log[0].body {
        EventBody::SessionStarted { names, .. } => {
            assert_eq!(names.extensions, Vec::<String>::new());
        }
        other => panic!("expected SessionStarted, got {other:?}"),
    }
    assert_eq!(session.status(), Status::Idle);
    assert_eq!(
        store.lock(&s1()).await.err(),
        Some(StoreError::Locked { id: s1() })
    );
}

#[derive(Debug, Clone, PartialEq)]
enum ProbeRecord {
    Status(Result<Status, RuntimeError>),
    Send(Result<Seq, CallError>),
    Start(Result<SessionId, RuntimeError>),
}

struct Probe {
    records: Arc<Mutex<Vec<ProbeRecord>>>,
    cfg2: SessionConfig,
}

#[async_trait]
impl Tool for Probe {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "probe".to_string(),
            description: "probe".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &agent_runtime::Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: "probe".to_string(),
        })
    }

    async fn run(&self, ctx: ToolCtx, _args: agent_runtime::Json) -> ToolOutcome {
        let record = |r: ProbeRecord| self.records.lock().unwrap().push(r);
        record(ProbeRecord::Status(ctx.rt.status(&s1())));
        record(ProbeRecord::Status(ctx.rt.status(&sid("zz"))));
        let draft = draft_text("x");
        record(ProbeRecord::Send(
            ctx.rt.send(&sid("zz"), draft, None).await,
        ));
        record(ProbeRecord::Send(ctx.rt.continue_(&sid("zz")).await));
        record(ProbeRecord::Send(
            ctx.rt.cancel(&sid("zz"), CancelMode::Graceful).await,
        ));
        record(ProbeRecord::Start(ctx.rt.start(self.cfg2.clone()).await));
        record(ProbeRecord::Send(
            ctx.rt.send(&s1(), draft_text("queued"), None).await,
        ));
        ToolOutcome::Ok {
            content: vec![text("done")],
            labels: Labels::new(),
        }
    }
}

#[tokio::test]
async fn live_runtime_link() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        FakeReply::Respond {
            deltas: vec![],
            response: ModelResponse {
                content: vec![Block::ToolCall {
                    id: CallId("c3_0".to_string()),
                    name: "probe".to_string(),
                    args: json!({}),
                    raw: None,
                }],
                stop: StopReason::ToolUse,
                served_by: "fake".to_string(),
                usage: fake_usage(),
            },
        },
        respond_reply("hello"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let records = Arc::new(Mutex::new(Vec::new()));
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["probe".to_string()];
    let mut cfg2 = cfg.clone();
    cfg2.id = Some(sid("s2"));
    let probe = Arc::new(Probe {
        records: records.clone(),
        cfg2,
    });
    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("probe", probe.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock);
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);

    let queued_seq = {
        let log = store.read(&s1(), 1).await.unwrap();
        log.iter()
            .find_map(|event| match &event.body {
                EventBody::Inbound { content, .. } if *content == vec![text("queued")] => {
                    Some(event.seq)
                }
                _ => None,
            })
            .expect("queued inbound not found")
    };
    let recs: Vec<ProbeRecord> = records.lock().unwrap().clone();
    assert_eq!(recs[0], ProbeRecord::Status(Ok(Status::Running)));
    assert_eq!(
        recs[1],
        ProbeRecord::Status(Err(RuntimeError::NotOpen { id: sid("zz") }))
    );
    assert_eq!(
        recs[2],
        ProbeRecord::Send(Err(CallError::Failed(RuntimeError::NotOpen {
            id: sid("zz")
        })))
    );
    assert_eq!(
        recs[3],
        ProbeRecord::Send(Err(CallError::Failed(RuntimeError::NotOpen {
            id: sid("zz")
        })))
    );
    assert_eq!(
        recs[4],
        ProbeRecord::Send(Err(CallError::Failed(RuntimeError::NotOpen {
            id: sid("zz")
        })))
    );
    assert_eq!(recs[5], ProbeRecord::Start(Ok(sid("s2"))));
    assert_eq!(recs[6], ProbeRecord::Send(Ok(queued_seq)));

    assert_eq!(
        rt.open("mem", &sid("s2"), Overrides::default()).await.err(),
        Some(RuntimeError::Store(StoreError::Locked { id: sid("s2") }))
    );
    assert_eq!(provider.remaining(), 0);
    assert_eq!(provider.requests().len(), 2);
}

#[tokio::test]
async fn list() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    let _session1 = rt.start(base_cfg()).await.unwrap();
    clock.advance(5);
    let _session2 = rt.start(base_cfg()).await.unwrap();
    let metas = rt.list("mem").await.unwrap();
    assert_eq!(metas.len(), 2);
    assert_eq!(metas[0].id, s1());
    assert_eq!(metas[0].started_at_ms, 1000);
    assert_eq!(metas[1].id, sid("s2"));
    assert_eq!(metas[1].started_at_ms, 1005);
    assert_eq!(
        rt.list("nope").await.err(),
        Some(RuntimeError::UnknownName {
            table: "stores".to_string(),
            name: "nope".to_string(),
        })
    );
}

#[tokio::test]
async fn open_ended_session() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    store.create(&s1()).await.unwrap();
    store
        .append(
            &s1(),
            0,
            &[
                started_event(&s1(), base_cfg().names),
                Event {
                    v: LOG_VERSION,
                    seq: 2,
                    at_ms: 1000,
                    body: EventBody::Ended {},
                },
            ],
        )
        .await
        .unwrap();
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let session = rt.open("mem", &s1(), Overrides::default()).await.unwrap();
    assert_eq!(store.read(&s1(), 1).await.unwrap().len(), 2);
    assert_eq!(session.status(), Status::Ended);
}

#[tokio::test]
async fn ro_roots_reach_assembly() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .extensions
        .add("e1", e1.clone() as Arc<dyn Extension>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.extensions = vec!["e1".to_string()];
    cfg.ro_roots = vec![PathBuf::from("/ro/a"), PathBuf::from("/ro/b")];
    let session = rt.start(cfg).await.unwrap();
    assert_eq!(e1.assembled().len(), 1);
    assert_eq!(
        e1.assembled()[0].ro_roots,
        vec![PathBuf::from("/ro/a"), PathBuf::from("/ro/b")]
    );
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = default_registry(store.clone(), provider.clone());
    registry2
        .extensions
        .add("e1", e1.clone() as Arc<dyn Extension>, code())
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let _session2 = rt2
        .open(
            "mem",
            &s1(),
            Overrides {
                ro_roots: vec![PathBuf::from("/ro/c")],
                ..Overrides::default()
            },
        )
        .await
        .unwrap();
    assert_eq!(e1.assembled().len(), 2);
    assert_eq!(e1.assembled()[1].ro_roots, vec![PathBuf::from("/ro/c")]);
}

fn tool_info() -> CallInfo {
    CallInfo {
        concurrency: Concurrency::Shared,
        effect: EffectClass::ReadOnly,
        paths: Vec::new(),
        summary: "t".to_string(),
    }
}

fn ask_registry(
    store: Arc<MemStore>,
    provider: Arc<FakeProvider>,
) -> (agent_runtime::Registry, Arc<FixtureExt>, Arc<FakeTool>) {
    let ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            verdict: Some(Verdict::Ask {
                reason: "need approval".to_string(),
            }),
            ..FixturePlan::default()
        },
    ));
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(tool_info()),
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("done")],
                    labels: Labels::new(),
                },
            },
        }],
    ));
    let mut registry = default_registry(store, provider);
    registry
        .extensions
        .add("e1", ext.clone() as Arc<dyn Extension>, code())
        .unwrap();
    registry
        .tools
        .add("t", tool.clone() as Arc<dyn Tool>, code())
        .unwrap();
    (registry, ext, tool)
}

fn denied_result(log: &[Event]) -> (ResultStatus, Vec<Block>) {
    log.iter()
        .find_map(|event| match &event.body {
            EventBody::ToolResult {
                status, content, ..
            } => Some((*status, content.clone())),
            _ => None,
        })
        .expect("ToolResult not found")
}

async fn tool_output_progress(redacts: bool) -> Vec<String> {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_call_reply("t"),
        respond_reply("ok"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(tool_info()),
        vec![FakeRun {
            progress: vec!["secret".to_string()],
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("done")],
                    labels: Labels::new(),
                },
            },
        }],
    ));
    let ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            assembly: Assembly {
                redacts,
                ..Assembly::default()
            },
            ..FixturePlan::default()
        },
    ));
    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .extensions
        .add("e1", ext as Arc<dyn Extension>, code())
        .unwrap();
    registry
        .tools
        .add("t", tool as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock);
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    cfg.names.extensions = vec!["e1".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    let mut outputs = Vec::new();
    loop {
        match next_update(&mut stream).await {
            Some(Ok(Update::Settled { status })) => {
                assert_eq!(status, Status::Idle);
                break;
            }
            Some(Ok(Update::Progress {
                progress: Progress::ToolOutput { text, .. },
            })) => outputs.push(text),
            Some(Ok(_)) => {}
            other => panic!("unexpected update: {other:?}"),
        }
    }
    outputs
}

#[tokio::test]
async fn redacts_reaches_effect_ctx() {
    let outputs = tool_output_progress(true).await;
    assert!(
        outputs.is_empty(),
        "redacts must drop ToolOutput progress: {outputs:?}"
    );
}

#[tokio::test]
async fn no_redacts_progress_delivered() {
    let outputs = tool_output_progress(false).await;
    assert_eq!(outputs, vec!["secret".to_string()]);
}

#[tokio::test(start_paused = true)]
async fn ext_timeout_ms_from_options() {
    let cases: [(Option<Json>, &str, Option<Json>); 4] = [
        (
            Some(json!({"timeout_ms": 50})),
            "extension e1: before_tool timed out after 50 ms",
            Some(json!({"timeout_ms": 50})),
        ),
        (
            Some(json!({"timeout_ms": 0})),
            "extension e1: before_tool timed out after 30000 ms",
            None,
        ),
        (
            Some(json!({"timeout_ms": "x"})),
            "extension e1: before_tool timed out after 30000 ms",
            None,
        ),
        (
            None,
            "extension e1: before_tool timed out after 30000 ms",
            None,
        ),
    ];
    for (config, expected_reason, expected_config) in cases {
        let store = Arc::new(MemStore::new());
        let provider = Arc::new(FakeProvider::new(vec![
            tool_call_reply("t"),
            respond_reply("ok"),
        ]));
        let clock = Arc::new(FakeClock::new(1000));
        let e1 = Arc::new(FixtureExt::new(
            "e1",
            FixturePlan {
                hang: vec![HookPoint::BeforeTool],
                ..FixturePlan::default()
            },
        ));
        let tool = Arc::new(FakeTool::new(
            "t",
            json!({}),
            FakeInspect::Info(tool_info()),
            Vec::new(),
        ));
        let mut registry = default_registry(store.clone(), provider.clone());
        registry
            .extensions
            .add("e1", e1.clone() as Arc<dyn Extension>, code())
            .unwrap();
        registry
            .tools
            .add("t", tool as Arc<dyn Tool>, code())
            .unwrap();
        let mut ext_options = BTreeMap::new();
        if let Some(config) = config {
            ext_options.insert("e1".to_string(), config);
        }
        let rt = build_runtime_with_ext(registry, default_models(), clock, ext_options);
        let mut cfg = base_cfg();
        cfg.names.tools = vec!["t".to_string()];
        cfg.names.extensions = vec!["e1".to_string()];
        let session = rt.start(cfg).await.unwrap();
        let mut stream = session.subscribe(1);
        session.send(draft_text("go"), None).await.unwrap();
        assert_eq!(read_to_settled(&mut stream).await, Status::Idle);
        if let Some(expected_config) = expected_config {
            assert_eq!(e1.assembled()[0].config, expected_config);
        }
        let log = store.read(&s1(), 1).await.unwrap();
        assert_eq!(
            denied_result(&log),
            (ResultStatus::Denied, vec![text(expected_reason)])
        );
        assert_eq!(
            e1.hook_calls()
                .iter()
                .filter(|point| **point == HookPoint::BeforeTool)
                .count(),
            1
        );
        assert_eq!(provider.remaining(), 0);
    }
}

#[tokio::test]
async fn effort_and_models_reach_request() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![respond_reply("ok")]));
    let clock = Arc::new(FakeClock::new(1000));
    let mut models = default_models();
    models.add("m2", model_entry("fake"), code()).unwrap();
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        models,
        clock,
    );
    let mut cfg = base_cfg();
    cfg.names.effort = Some("high".to_string());
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);
    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert_eq!(requests[0].effort, Some(Effort::High));
    assert_eq!(
        requests[0].models.names(),
        vec!["m".to_string(), "m2".to_string()]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn ask_deny_from_config_and_overrides() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_call_reply("t"),
        respond_reply("ok"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let (registry, _e1, tool) = ask_registry(store.clone(), provider.clone());
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    cfg.names.extensions = vec!["e1".to_string()];
    cfg.ask = AskMode::Deny;
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(
        denied_result(&log),
        (
            ResultStatus::Denied,
            vec![text("approval is not available in this session")]
        )
    );
    assert_eq!(tool.runs().len(), 0);
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_call_reply("t"),
        respond_reply("ok"),
    ]));
    let (registry, _e1, _tool) = ask_registry(store.clone(), provider.clone());
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    cfg.names.extensions = vec!["e1".to_string()];
    cfg.ask = AskMode::Suspend;
    let session = rt.start(cfg).await.unwrap();
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let (registry, _e1, tool) = ask_registry(store.clone(), provider.clone());
    let rt = build_runtime(registry, default_models(), clock);
    let session = rt
        .open(
            "mem",
            &s1(),
            Overrides {
                ask: AskMode::Deny,
                ..Overrides::default()
            },
        )
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(
        denied_result(&log),
        (
            ResultStatus::Denied,
            vec![text("approval is not available in this session")]
        )
    );
    assert_eq!(tool.runs().len(), 0);
}

#[tokio::test]
async fn custom_events_restore_per_owner_across_reopens() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let clock = Arc::new(FakeClock::new(1000));
    let mut names = base_cfg().names;
    names.extensions = vec!["e1".to_string(), "e2".to_string()];
    store.create(&s1()).await.unwrap();
    let custom = |seq: Seq, owner: &str, at_ms: u64, data: Json| Event {
        v: LOG_VERSION,
        seq,
        at_ms,
        body: EventBody::Custom {
            owner: owner.to_string(),
            kind: "k".to_string(),
            data,
        },
    };
    store
        .append(
            &s1(),
            0,
            &[
                started_event(&s1(), names),
                custom(2, "e1", 1001, json!({"n": 1})),
                custom(3, "e2", 1002, json!({"n": 2})),
                custom(4, "e1", 1003, json!({"n": 3})),
            ],
        )
        .await
        .unwrap();

    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    let e2 = Arc::new(FixtureExt::new("e2", FixturePlan::default()));
    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .extensions
        .add("e1", e1.clone() as Arc<dyn Extension>, code())
        .unwrap();
    registry
        .extensions
        .add("e2", e2.clone() as Arc<dyn Extension>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let session = rt.open("mem", &s1(), Overrides::default()).await.unwrap();
    let check_own = |e1: &FixtureExt, e2: &FixtureExt| {
        let own1: Vec<(Seq, Json)> = e1.assembled()[0]
            .own_events
            .iter()
            .map(|event| match &event.body {
                EventBody::Custom { owner, kind, data } => {
                    assert_eq!(owner, "e1");
                    assert_eq!(kind, "k");
                    (event.seq, data.clone())
                }
                other => panic!("expected Custom, got {other:?}"),
            })
            .collect();
        assert_eq!(own1, vec![(2, json!({"n": 1})), (4, json!({"n": 3}))]);
        let own2: Vec<(Seq, Json)> = e2.assembled()[0]
            .own_events
            .iter()
            .map(|event| match &event.body {
                EventBody::Custom { owner, kind, data } => {
                    assert_eq!(owner, "e2");
                    assert_eq!(kind, "k");
                    (event.seq, data.clone())
                }
                other => panic!("expected Custom, got {other:?}"),
            })
            .collect();
        assert_eq!(own2, vec![(3, json!({"n": 2}))]);
    };
    check_own(&e1, &e2);
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 5);
    assert_eq!(log[4].seq, 5);
    match &log[4].body {
        EventBody::Custom { owner, kind, .. } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "assembly");
        }
        other => panic!("expected assembly Custom, got {other:?}"),
    }
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    let e2 = Arc::new(FixtureExt::new("e2", FixturePlan::default()));
    let mut registry2 = default_registry(store.clone(), provider.clone());
    registry2
        .extensions
        .add("e1", e1.clone() as Arc<dyn Extension>, code())
        .unwrap();
    registry2
        .extensions
        .add("e2", e2.clone() as Arc<dyn Extension>, code())
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let _session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    check_own(&e1, &e2);
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 6);
    assert_eq!(log[5].seq, 6);
    match &log[5].body {
        EventBody::Custom { owner, kind, .. } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "assembly");
        }
        other => panic!("expected assembly Custom, got {other:?}"),
    }
}

fn real_tmp(label: &str) -> PathBuf {
    let nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_or(0, |since| since.subsec_nanos());
    let dir =
        std::env::temp_dir().join(format!("oa-runtime-{label}-{}-{nanos}", std::process::id()));
    std::fs::create_dir_all(&dir).expect("create temp dir");
    agent_runtime::os::real_path(&dir).expect("real path")
}

#[tokio::test]
async fn open_root_matches() {
    let a = real_tmp("root-match");
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    let mut cfg = base_cfg();
    cfg.root = a.clone();
    let session = rt.start(cfg).await.unwrap();
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let rt2 = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let session = rt2
        .open(
            "mem",
            &s1(),
            Overrides {
                root: Some(a.clone()),
                ..Overrides::default()
            },
        )
        .await
        .unwrap();
    assert_eq!(session.status(), Status::Idle);
}

#[tokio::test]
async fn open_wrong_root() {
    let a = real_tmp("wrong-root-a");
    let b = real_tmp("wrong-root-b");
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    let mut cfg = base_cfg();
    cfg.root = a.clone();
    let session = rt.start(cfg).await.unwrap();
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let rt2 = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    assert_eq!(
        rt2.open(
            "mem",
            &s1(),
            Overrides {
                root: Some(b.clone()),
                ..Overrides::default()
            },
        )
        .await
        .err(),
        Some(RuntimeError::WrongRoot {
            session_root: agent_runtime::os::display_path(&a),
            cwd_root: agent_runtime::os::display_path(&b),
        })
    );
    assert_eq!(store.read(&s1(), 1).await.unwrap().len(), 2);

    let _session2 = rt2
        .open(
            "mem",
            &s1(),
            Overrides {
                root: Some(a.clone()),
                ..Overrides::default()
            },
        )
        .await
        .unwrap();
    assert_eq!(store.read(&s1(), 1).await.unwrap().len(), 3);
}

#[tokio::test]
async fn open_root_gone() {
    let a = real_tmp("root-gone");
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    let mut cfg = base_cfg();
    cfg.root = a.clone();
    let session = rt.start(cfg).await.unwrap();
    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;
    std::fs::remove_dir_all(&a).expect("remove root");

    let rt2 = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let error = rt2
        .open(
            "mem",
            &s1(),
            Overrides {
                root: Some(a.clone()),
                ..Overrides::default()
            },
        )
        .await
        .err()
        .expect("expected WrongRoot");
    match error {
        RuntimeError::WrongRoot { session_root, .. } => {
            assert_eq!(session_root, agent_runtime::os::display_path(&a));
        }
        other => panic!("expected WrongRoot, got {other:?}"),
    }
    assert_eq!(store.read(&s1(), 1).await.unwrap().len(), 2);
}

#[tokio::test]
async fn assembly_warning_reaches_subscribers() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            assembly: Assembly {
                warnings: vec!["w1".to_string()],
                ..Assembly::default()
            },
            ..FixturePlan::default()
        },
    ));
    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .extensions
        .add("e1", ext as Arc<dyn Extension>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock);
    let mut cfg = base_cfg();
    cfg.names.extensions = vec!["e1".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    assert_eq!(
        stream.next().await,
        Some(Ok(Update::Progress {
            progress: Progress::Warning {
                message: "w1".to_string(),
            },
        }))
    );
    assert!(matches!(
        stream.next().await,
        Some(Ok(Update::Event { .. }))
    ));
    let log = store.read(&s1(), 1).await.unwrap();
    assert!(!serde_json::to_string(&log).unwrap().contains("w1"));
}
