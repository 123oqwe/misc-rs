//! 崩溃点（R1-2、I2、I3、R13）：在每个落盘点前后注入一次 append 失败，重开之后的状态照
//! docs/04-spec/05-runtime-driver.md 的崩溃点表。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use async_trait::async_trait;
use serde_json::json;

use agent_runtime::testkit::{
    FakeAction, FakeClock, FakeCompactor, FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool,
    FixedIds, FixtureExt, FixturePlan, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, BlobMeta, BlobRead, Block, CallDecision, CallError, CallId, CallInfo, CancelMode,
    Caps, Compat, Concurrency, Decision, EffectClass, Env, EnvError, Event, EventBody,
    InboundDraft, InterruptCause, Json, KeyRef, Labels, Limits, ModelEntry, ModelResponse, Names,
    Origin, Overrides, Price, Registry, ResultStatus, ResumeCause, Runtime, RuntimeError,
    RuntimeOptions, RuntimeParts, SecretError, Secrets, SessionConfig, SessionId, Source, Status,
    StopCause, StopReason, Store, StoreError, SuspendReason, Table, Timeouts, Tool, ToolCtx,
    ToolOutcome, ToolSpec, TruncateLimits, Update, Usage, Verdict, LOG_VERSION,
};

// ───────────────────────────── 小数据 ─────────────────────────────

fn s1() -> SessionId {
    SessionId("s1".to_string())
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

fn text_reply(content: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: vec![text(content)],
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage: fake_usage(),
        },
    }
}

fn tool_calls_reply(names: &[&str]) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: names
                .iter()
                .enumerate()
                .map(|(i, name)| Block::ToolCall {
                    id: CallId(format!("c0_{i}")),
                    name: (*name).to_string(),
                    args: json!({}),
                    raw: None,
                })
                .collect(),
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

fn default_models() -> Table<ModelEntry> {
    let mut models = Table::new();
    models.add("m", model_entry("fake"), code()).unwrap();
    models
}

fn base_registry(store: Arc<MemStore>, provider: Arc<FakeProvider>) -> Registry {
    let mut registry = Registry::new();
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

struct NoCreds;

impl Secrets for NoCreds {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Err(SecretError {
            message: "no secrets".to_string(),
        })
    }
}

fn build_runtime(registry: Registry, models: Table<ModelEntry>, clock: Arc<FakeClock>) -> Runtime {
    let mut prompts = Table::new();
    prompts.add("system", "SYS".to_string(), code()).unwrap();
    let parts = RuntimeParts {
        registry,
        models,
        prompts,
        clock,
        ids: Arc::new(FixedIds::new(vec![s1()])),
        secrets: Arc::new(NoCreds),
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

fn drop_runtime(_rt: Runtime) {}

async fn wait_lock_released(store: &Arc<MemStore>, id: &SessionId) {
    for _ in 0..100_000 {
        if store.lock(id).await.is_ok() {
            return;
        }
        tokio::task::yield_now().await;
    }
    panic!("lock never released");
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

async fn read_to_none(stream: &mut agent_runtime::UpdateStream) {
    while next_update(stream).await.is_some() {}
}

async fn wait_until(mut cond: impl FnMut() -> bool) {
    for _ in 0..100_000 {
        if cond() {
            return;
        }
        tokio::task::yield_now().await;
    }
    panic!("condition never became true");
}

/// 工具报的事实：和谁都不冲突、只读。
fn shared_info(summary: &str) -> CallInfo {
    CallInfo {
        concurrency: Concurrency::Shared,
        effect: EffectClass::ReadOnly,
        paths: vec![],
        summary: summary.to_string(),
    }
}

fn ok_outcome(s: &str) -> ToolOutcome {
    ToolOutcome::Ok {
        content: vec![text(s)],
        labels: Labels::new(),
    }
}

fn return_run(s: &str) -> FakeRun {
    FakeRun {
        progress: vec![],
        usage: None,
        action: FakeAction::Return {
            outcome: ok_outcome(s),
        },
    }
}

fn fake_tool(name: &str, summary: &str, script: Vec<FakeRun>) -> Arc<FakeTool> {
    Arc::new(FakeTool::new(
        name,
        json!({"type": "object"}),
        FakeInspect::Info(shared_info(summary)),
        script,
    ))
}

/// 一个会先 emit 一条 `Custom` 再返回的工具（`after_custom_from_tool` 用）。
struct EmitTool {
    /// 运行次数。
    runs: Arc<Mutex<usize>>,
}

#[async_trait]
impl Tool for EmitTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "em".to_string(),
            description: "em".to_string(),
            parameters: json!({"type": "object"}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(shared_info("em"))
    }

    async fn run(&self, ctx: ToolCtx, _args: Json) -> ToolOutcome {
        ctx.emit.emit("note", json!({"n": 1})).await.unwrap();
        *self.runs.lock().unwrap() += 1;
        ok_outcome("r")
    }
}

/// 一条 `SessionStarted`（root 和名字都照 `base_cfg`）。
fn started_event(names: Names) -> Event {
    Event {
        v: LOG_VERSION,
        seq: 1,
        at_ms: 1000,
        body: EventBody::SessionStarted {
            session: s1(),
            root: "/w".to_string(),
            names,
            limits: Limits::default(),
            labels: Labels::new(),
        },
    }
}

/// 日志里所有事件的 seq。
fn seqs(log: &[Event]) -> Vec<u64> {
    log.iter().map(|e| e.seq).collect()
}

/// 日志里某类事件的 seq。
fn seqs_where(log: &[Event], pred: impl Fn(&EventBody) -> bool) -> Vec<u64> {
    log.iter()
        .filter(|e| pred(&e.body))
        .map(|e| e.seq)
        .collect()
}

// ───────────────────────────── 用例 ─────────────────────────────

#[tokio::test]
async fn after_session_started() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        base_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    store.fail_append(2);
    assert_eq!(
        rt.start(base_cfg()).await.err(),
        Some(RuntimeError::Store(StoreError::Io {
            message: "MemStore: injected append failure".to_string(),
        }))
    );
    drop_runtime(rt);

    let rt1 = build_runtime(
        base_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    let session = rt1.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2]);
    assert!(matches!(log[0].body, EventBody::SessionStarted { .. }));
    match &log[1].body {
        EventBody::Custom { owner, kind, .. } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "assembly");
        }
        other => panic!("expected assembly Custom, got {other:?}"),
    }
    assert_eq!(session.status(), Status::Idle);

    drop(session);
    drop_runtime(rt1);
    wait_lock_released(&store, &s1()).await;

    let rt2 = build_runtime(
        base_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3]);
    match &log[2].body {
        EventBody::Custom { owner, kind, .. } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "assembly");
        }
        other => panic!("expected assembly Custom, got {other:?}"),
    }
    assert_eq!(session2.status(), Status::Idle);
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn before_inbound() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        base_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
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
    assert!(matches!(
        next_event(&mut stream).await.body,
        EventBody::SessionStarted { .. }
    ));
    assert!(matches!(
        next_event(&mut stream).await.body,
        EventBody::Custom { .. }
    ));
    match next_update(&mut stream).await {
        Some(Err(RuntimeError::Stopped { message })) => assert_eq!(
            message,
            "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
        ),
        other => panic!("expected Stopped, got {other:?}"),
    }
    assert!(next_update(&mut stream).await.is_none());

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let rt2 = build_runtime(
        base_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3]);
    assert!(matches!(log[2].body, EventBody::Custom { .. }));
    assert!(!log
        .iter()
        .any(|e| matches!(e.body, EventBody::Inbound { .. })));
    assert_eq!(session2.status(), Status::Idle);
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn after_inbound() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        text_reply("one"),
        text_reply("two"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        base_registry(store.clone(), provider.clone()),
        default_models(),
        clock.clone(),
    );
    let session = rt.start(base_cfg()).await.unwrap();
    let mut stream = session.subscribe(1);
    store.fail_append(2);
    assert_eq!(session.send(draft_text("hi"), None).await, Ok(3));
    read_to_none(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3]);
    assert!(matches!(log[2].body, EventBody::Inbound { .. }));

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let rt2 = build_runtime(
        base_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4, 5]);
    match &log[3].body {
        EventBody::Custom { owner, kind, .. } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "assembly");
        }
        other => panic!("expected assembly Custom, got {other:?}"),
    }
    assert!(matches!(
        log[4].body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert_eq!(
        session2.status(),
        Status::Interrupted {
            cause: StopCause::Crashed,
            of: 5,
        }
    );

    let mut stream2 = session2.subscribe(1);
    session2.resume(ResumeCause::Continue).await.unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
    let log = store.read(&s1(), 1).await.unwrap();
    let last_two = &log[log.len() - 2..];
    match &last_two[0].body {
        EventBody::AssistantMessage { content, .. } => assert_eq!(content, &vec![text("two")]),
        other => panic!("expected AssistantMessage, got {other:?}"),
    }
    assert!(matches!(last_two[1].body, EventBody::Usage(_)));
    assert!(!log.iter().any(|e| matches!(
        &e.body,
        EventBody::AssistantMessage { content, .. } if content == &vec![text("one")]
    )));
    assert_eq!(provider.requests().len(), 2);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn after_prepared() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        text_reply("one"),
        text_reply("two"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let mut registry = base_registry(store.clone(), provider.clone());
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            inject: vec![InboundDraft {
                origin: Origin::User,
                content: vec![text("note")],
                labels: Labels::new(),
            }],
            ..FixturePlan::default()
        },
    ));
    registry
        .extensions
        .add(
            "e1",
            e1.clone() as Arc<dyn agent_runtime::Extension>,
            code(),
        )
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.extensions = vec!["e1".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    store.fail_append(3);
    assert_eq!(session.send(draft_text("hi"), None).await, Ok(3));
    read_to_none(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4]);
    match &log[3].body {
        EventBody::Inbound {
            origin, content, ..
        } => {
            assert_eq!(
                origin,
                &Origin::Extension {
                    name: "e1".to_string()
                }
            );
            assert_eq!(content, &vec![text("note")]);
        }
        other => panic!("expected injected Inbound, got {other:?}"),
    }

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .extensions
        .add(
            "e1",
            e1.clone() as Arc<dyn agent_runtime::Extension>,
            code(),
        )
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4, 5, 6]);
    assert!(matches!(log[4].body, EventBody::Custom { .. }));
    assert!(matches!(
        log[5].body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert!(!log
        .iter()
        .any(|e| matches!(e.body, EventBody::ToolResult { .. })));

    let mut stream2 = session2.subscribe(1);
    session2.resume(ResumeCause::Continue).await.unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
    let log = store.read(&s1(), 1).await.unwrap();
    match &log[log.len() - 2].body {
        EventBody::AssistantMessage { content, .. } => {
            assert_eq!(content, &vec![text("two")]);
        }
        other => panic!("expected AssistantMessage, got {other:?}"),
    }
    assert_eq!(provider.requests().len(), 2);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn after_model_done_with_calls() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["t"]),
        text_reply("done"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let t = fake_tool("t", "t", vec![return_run("r")]);
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    store.fail_append(3);
    assert_eq!(session.send(draft_text("hi"), None).await, Ok(3));
    read_to_none(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4, 5]);
    assert!(matches!(log[4].body, EventBody::Usage(_)));
    assert!(t.runs().is_empty());

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4, 5, 6, 7]);
    assert!(matches!(log[5].body, EventBody::Custom { .. }));
    assert!(matches!(
        log[6].body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert!(!log
        .iter()
        .any(|e| matches!(e.body, EventBody::ToolResult { .. })));

    let mut stream2 = session2.subscribe(1);
    session2.resume(ResumeCause::Continue).await.unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
    assert_eq!(t.runs().len(), 1);
    let log = store.read(&s1(), 1).await.unwrap();
    let c4_0 = seqs_where(&log, |b| match b {
        EventBody::ToolStarted { call, .. } | EventBody::ToolResult { call, .. } => {
            call.0 == "c4_0"
        }
        _ => false,
    });
    assert_eq!(c4_0.len(), 2);
    assert!(log.iter().any(|e| matches!(
        e.body,
        EventBody::ToolResult {
            status: ResultStatus::Ok,
            ..
        }
    )));
    assert_eq!(session2.status(), Status::Idle);
    assert_eq!(t.remaining(), 0);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn waiting_for_approval() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["t"]),
        text_reply("done"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let t = fake_tool("t", "t", vec![return_run("r")]);
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            verdict: Some(Verdict::Ask {
                reason: "check".to_string(),
            }),
            ..FixturePlan::default()
        },
    ));
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry.extensions.add("e1", e1.clone(), code()).unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    cfg.names.extensions = vec!["e1".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("hi"), None).await.unwrap();
    let status = read_to_settled(&mut stream).await;
    let s = match status {
        Status::Suspended {
            reason: agent_runtime::SuspendKind::Approval { of },
        } => of,
        other => panic!("expected Approval suspension, got {other:?}"),
    };
    assert!(t.runs().is_empty());

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry2
        .extensions
        .add(
            "e1",
            e1.clone() as Arc<dyn agent_runtime::Extension>,
            code(),
        )
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4, 5, 6, 7]);
    assert!(matches!(log[6].body, EventBody::Custom { .. }));
    assert_eq!(
        session2.status(),
        Status::Suspended {
            reason: agent_runtime::SuspendKind::Approval { of: s },
        }
    );

    let mut stream2 = session2.subscribe(1);
    session2
        .resume(ResumeCause::Approval {
            of: s,
            decisions: vec![CallDecision {
                call: CallId("c4_0".to_string()),
                decision: Decision::Approve { edited_args: None },
            }],
        })
        .await
        .unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
    assert_eq!(t.runs().len(), 1);
    let log = store.read(&s1(), 1).await.unwrap();
    let c4_0 = seqs_where(&log, |b| match b {
        EventBody::ToolStarted { call, .. } | EventBody::ToolResult { call, .. } => {
            call.0 == "c4_0"
        }
        _ => false,
    });
    assert_eq!(c4_0.len(), 2);
    assert!(log.iter().any(|e| matches!(
        e.body,
        EventBody::ToolResult {
            status: ResultStatus::Ok,
            ..
        }
    )));
    assert_eq!(session2.status(), Status::Idle);
}

#[tokio::test]
async fn after_tool_started_with_blob() {
    let mut big = String::new();
    for i in 1..=2100 {
        if i > 1 {
            big.push('\n');
        }
        big.push_str(&format!("line {i}"));
    }
    let probe = MemStore::new();
    probe.create(&s1()).await.unwrap();
    let blob = probe
        .put_blob(
            &s1(),
            big.as_bytes(),
            BlobMeta {
                media_type: "text/plain".to_string(),
            },
        )
        .await
        .unwrap();
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["t"]),
        text_reply("done"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let t = fake_tool(
        "t",
        "t",
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::Return {
                outcome: ok_outcome(&big),
            },
        }],
    );
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    store.fail_append(4);
    assert_eq!(session.send(draft_text("hi"), None).await, Ok(3));
    read_to_none(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(t.runs().len(), 1);
    assert!(!log.iter().any(|e| matches!(
        &e.body,
        EventBody::ToolResult { call, .. } if call.0 == "c4_0"
    )));
    assert_eq!(
        store.get_blob(&s1(), &blob, None).await.unwrap(),
        BlobRead::Bytes(big.as_bytes().to_vec())
    );

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    let c4_0_results = log
        .iter()
        .filter(|e| matches!(&e.body, EventBody::ToolResult { call, .. } if call.0 == "c4_0"))
        .collect::<Vec<_>>();
    assert_eq!(c4_0_results.len(), 1);
    match &c4_0_results[0].body {
        EventBody::ToolResult {
            status, content, ..
        } => {
            assert_eq!(status, &ResultStatus::Unknown);
            assert!(content.is_empty());
        }
        other => panic!("expected ToolResult, got {other:?}"),
    }
    assert!(matches!(
        log[c4_0_results[0].seq as usize].body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert!(!log.iter().any(|e| match &e.body {
        EventBody::ToolResult { content, .. }
        | EventBody::AssistantMessage { content, .. }
        | EventBody::Inbound { content, .. } =>
            content.iter().any(|b| matches!(b, Block::Ref { .. })),
        _ => false,
    }));

    let mut stream2 = session2.subscribe(1);
    session2.resume(ResumeCause::Continue).await.unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
    assert_eq!(t.runs().len(), 1);
    assert_eq!(session2.status(), Status::Idle);
}

#[tokio::test]
async fn one_tool_done_one_running() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["t", "u"]),
        text_reply("done"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let t = fake_tool("t", "t", vec![return_run("r")]);
    let u = fake_tool(
        "u",
        "u",
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::UntilCancelled {
                outcome: ok_outcome("u"),
            },
        }],
    );
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry
        .tools
        .add("u", u.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string(), "u".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    assert_eq!(session.send(draft_text("hi"), None).await, Ok(3));
    loop {
        let event = next_event(&mut stream).await;
        if matches!(
            &event.body,
            EventBody::ToolResult { call, .. } if call.0 == "c4_0"
        ) {
            break;
        }
    }

    store.fail_append(1);
    assert_eq!(
        session.send(draft_text("x"), None).await.err(),
        Some(CallError::Failed(RuntimeError::Stopped {
            message: "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
                .to_string(),
        }))
    );
    read_to_none(&mut stream).await;

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry2
        .tools
        .add("u", u.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    let c4_1 = log
        .iter()
        .filter(|e| matches!(&e.body, EventBody::ToolResult { call, .. } if call.0 == "c4_1"))
        .collect::<Vec<_>>();
    assert_eq!(c4_1.len(), 1);
    assert!(matches!(
        c4_1[0].body,
        EventBody::ToolResult {
            status: ResultStatus::Unknown,
            ..
        }
    ));
    let c4_0 = log
        .iter()
        .filter(|e| matches!(&e.body, EventBody::ToolResult { call, .. } if call.0 == "c4_0"))
        .collect::<Vec<_>>();
    assert_eq!(c4_0.len(), 1);
    assert!(matches!(
        c4_0[0].body,
        EventBody::ToolResult {
            status: ResultStatus::Ok,
            ..
        }
    ));
    assert!(matches!(
        log[c4_1[0].seq as usize].body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert!(!log.iter().any(|e| matches!(
        &e.body,
        EventBody::Inbound { content, .. } if content == &vec![text("x")]
    )));
    assert_eq!(t.runs().len(), 1);
    assert_eq!(u.runs().len(), 1);

    let mut stream2 = session2.subscribe(1);
    session2.resume(ResumeCause::Continue).await.unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
}

#[tokio::test]
async fn after_last_tool_done() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["t"]),
        text_reply("one"),
        text_reply("two"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let t = fake_tool("t", "t", vec![return_run("r")]);
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    store.fail_append(5);
    assert_eq!(session.send(draft_text("hi"), None).await, Ok(3));
    read_to_none(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    match &log.last().unwrap().body {
        EventBody::ToolResult {
            status: ResultStatus::Ok,
            ..
        } => {}
        other => panic!("expected ToolResult Ok, got {other:?}"),
    }
    assert_eq!(t.runs().len(), 1);

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert!(matches!(log[log.len() - 2].body, EventBody::Custom { .. }));
    assert!(matches!(
        &log.last().unwrap().body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert!(!log.iter().any(|e| matches!(
        e.body,
        EventBody::ToolResult {
            status: ResultStatus::Unknown,
            ..
        }
    )));
    assert_eq!(t.runs().len(), 1);

    let mut stream2 = session2.subscribe(1);
    session2.resume(ResumeCause::Continue).await.unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
    let log = store.read(&s1(), 1).await.unwrap();
    match &log.last().unwrap().body {
        EventBody::Usage(_) => {}
        other => panic!("expected Usage, got {other:?}"),
    }
    match &log[log.len() - 2].body {
        EventBody::AssistantMessage { content, .. } => assert_eq!(content, &vec![text("two")]),
        other => panic!("expected AssistantMessage, got {other:?}"),
    }
    assert!(!log.iter().any(|e| matches!(
        &e.body,
        EventBody::AssistantMessage { content, .. } if content == &vec![text("one")]
    )));
    assert_eq!(provider.requests().len(), 3);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn after_cancel_now() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![tool_calls_reply(&["u"])]));
    let clock = Arc::new(FakeClock::new(1000));
    let u = fake_tool(
        "u",
        "u",
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::IgnoreCancel,
        }],
    );
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("u", u.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["u".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("hi"), None).await.unwrap();
    wait_until(|| u.runs().len() == 1).await;

    store.fail_append(2);
    assert!(session.cancel(CancelMode::Now).await.is_ok());
    read_to_none(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    assert!(matches!(
        &log.last().unwrap().body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Cancelled
            }
        }
    ));
    let suspended_seq = log.last().unwrap().seq;

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .tools
        .add("u", u.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    let c4_0 = log
        .iter()
        .filter(|e| matches!(&e.body, EventBody::ToolResult { call, .. } if call.0 == "c4_0"))
        .collect::<Vec<_>>();
    assert_eq!(c4_0.len(), 1);
    assert!(matches!(
        c4_0[0].body,
        EventBody::ToolResult {
            status: ResultStatus::Unknown,
            ..
        }
    ));
    assert!(!log
        .iter()
        .skip(c4_0[0].seq as usize)
        .any(|e| matches!(e.body, EventBody::Suspended { .. })));
    assert_eq!(
        session2.status(),
        Status::Interrupted {
            cause: StopCause::Cancelled,
            of: suspended_seq,
        }
    );
    assert_eq!(u.runs().len(), 1);
}

#[tokio::test]
async fn after_custom_from_tool() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["em"]),
        text_reply("done"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let runs = Arc::new(Mutex::new(0usize));
    let em = Arc::new(EmitTool { runs: runs.clone() });
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("em", em.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["em".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    store.fail_append(5);
    assert_eq!(session.send(draft_text("hi"), None).await, Ok(3));
    read_to_none(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    match &log.last().unwrap().body {
        EventBody::Custom { owner, kind, data } => {
            assert_eq!(owner, "em");
            assert_eq!(kind, "note");
            assert_eq!(data, &json!({"n": 1}));
        }
        other => panic!("expected Custom note, got {other:?}"),
    }

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .tools
        .add("em", em.clone() as Arc<dyn Tool>, code())
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert!(log.iter().any(|e| matches!(
        &e.body,
        EventBody::Custom { owner, kind, data } if owner == "em" && kind == "note" && data == &json!({"n": 1})
    )));
    let c4_0 = log
        .iter()
        .filter(|e| matches!(&e.body, EventBody::ToolResult { call, .. } if call.0 == "c4_0"))
        .collect::<Vec<_>>();
    assert_eq!(c4_0.len(), 1);
    assert!(matches!(
        c4_0[0].body,
        EventBody::ToolResult {
            status: ResultStatus::Unknown,
            ..
        }
    ));
    assert!(matches!(
        log[c4_0[0].seq as usize].body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert_eq!(*runs.lock().unwrap(), 1);

    let mut stream2 = session2.subscribe(1);
    session2.resume(ResumeCause::Continue).await.unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
    assert_eq!(session2.status(), Status::Idle);
    assert_eq!(*runs.lock().unwrap(), 1);
}

#[tokio::test]
async fn after_model_switch() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("two")]));
    let clock = Arc::new(FakeClock::new(1000));
    let mut models = default_models();
    models.add("m2", model_entry("fake"), code()).unwrap();
    let rt = build_runtime(
        base_registry(store.clone(), provider.clone()),
        models,
        clock.clone(),
    );
    store.create(&s1()).await.unwrap();
    store
        .append(
            &s1(),
            0,
            &[
                started_event(base_cfg().names),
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

    store.fail_append(3);
    assert_eq!(
        rt.open(
            "mem",
            &s1(),
            Overrides {
                model: Some("m2".to_string()),
                ..Overrides::default()
            },
        )
        .await
        .err(),
        Some(RuntimeError::Store(StoreError::Io {
            message: "MemStore: injected append failure".to_string(),
        }))
    );
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4]);
    match &log[2].body {
        EventBody::Custom { owner, kind, .. } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "assembly");
        }
        other => panic!("expected assembly Custom, got {other:?}"),
    }
    match &log[3].body {
        EventBody::Custom { owner, kind, data } => {
            assert_eq!(owner, "runtime");
            assert_eq!(kind, "model_switch");
            assert_eq!(data["from"].as_str().unwrap(), "m");
            assert_eq!(data["to"].as_str().unwrap(), "m2");
        }
        other => panic!("expected model_switch Custom, got {other:?}"),
    }
    drop_runtime(rt);

    let mut models2 = default_models();
    models2.add("m2", model_entry("fake"), code()).unwrap();
    let rt2 = build_runtime(
        base_registry(store.clone(), provider.clone()),
        models2,
        clock,
    );
    let session = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4, 5, 6]);
    assert!(matches!(log[4].body, EventBody::Custom { .. }));
    assert!(matches!(
        log[5].body,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed
            }
        }
    ));
    assert_eq!(
        seqs_where(&log, |b| matches!(
            b,
            EventBody::Custom { kind, .. } if kind == "model_switch"
        ))
        .len(),
        1
    );

    let mut stream = session.subscribe(1);
    session.resume(ResumeCause::Continue).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);
    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert_eq!(requests[0].model, "m2");
    assert_eq!(session.status(), Status::Idle);
}

#[tokio::test]
async fn approval_decision_not_persisted() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["t"]),
        text_reply("done"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let t = fake_tool("t", "t", vec![return_run("r")]);
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            verdict: Some(Verdict::Ask {
                reason: "check".to_string(),
            }),
            ..FixturePlan::default()
        },
    ));
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry.extensions.add("e1", e1.clone(), code()).unwrap();
    let rt = build_runtime(registry, default_models(), clock.clone());
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    cfg.names.extensions = vec!["e1".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("hi"), None).await.unwrap();
    let status = read_to_settled(&mut stream).await;
    let s = match status {
        Status::Suspended {
            reason: agent_runtime::SuspendKind::Approval { of },
        } => of,
        other => panic!("expected Approval suspension, got {other:?}"),
    };
    assert!(t.runs().is_empty());

    store.fail_append(1);
    let resumed = session
        .resume(ResumeCause::Approval {
            of: s,
            decisions: vec![CallDecision {
                call: CallId("c4_0".to_string()),
                decision: Decision::Approve { edited_args: None },
            }],
        })
        .await;
    assert!(resumed.is_err(), "resume should fail: {resumed:?}");
    assert!(t.runs().is_empty());
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4, 5, 6]);
    assert!(matches!(log[5].body, EventBody::Suspended { .. }));

    drop(session);
    drop_runtime(rt);
    wait_lock_released(&store, &s1()).await;

    let mut registry2 = base_registry(store.clone(), provider.clone());
    registry2
        .tools
        .add("t", t.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry2
        .extensions
        .add(
            "e1",
            e1.clone() as Arc<dyn agent_runtime::Extension>,
            code(),
        )
        .unwrap();
    let rt2 = build_runtime(registry2, default_models(), clock);
    let session2 = rt2.open("mem", &s1(), Overrides::default()).await.unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(seqs(&log), vec![1, 2, 3, 4, 5, 6, 7]);
    assert!(matches!(log[6].body, EventBody::Custom { .. }));
    assert_eq!(
        session2.status(),
        Status::Suspended {
            reason: agent_runtime::SuspendKind::Approval { of: s },
        }
    );

    let mut stream2 = session2.subscribe(1);
    session2
        .resume(ResumeCause::Approval {
            of: s,
            decisions: vec![CallDecision {
                call: CallId("c4_0".to_string()),
                decision: Decision::Approve { edited_args: None },
            }],
        })
        .await
        .unwrap();
    assert_eq!(read_to_settled(&mut stream2).await, Status::Idle);
    assert_eq!(t.runs().len(), 1);
    let log = store.read(&s1(), 1).await.unwrap();
    let c4_0 = seqs_where(&log, |b| match b {
        EventBody::ToolStarted { call, .. } | EventBody::ToolResult { call, .. } => {
            call.0 == "c4_0"
        }
        _ => false,
    });
    assert_eq!(c4_0.len(), 2);
    let started = seqs_where(
        &log,
        |b| matches!(b, EventBody::ToolStarted { call, .. } if call.0 == "c4_0"),
    );
    let results = seqs_where(
        &log,
        |b| matches!(b, EventBody::ToolResult { call, .. } if call.0 == "c4_0"),
    );
    assert_eq!(started.len(), 1);
    assert_eq!(results.len(), 1);
}
