//! 同一个运行时里的多个会话互不影响（P1-R15）。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Duration;

use async_trait::async_trait;
use serde_json::json;
use tokio::sync::Notify;

use agent_runtime::testkit::{
    FakeAction, FakeClock, FakeCompactor, FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool,
    FixedIds, FixtureExt, FixturePlan, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, Block, BudgetKind, CallDecision, CallId, CallInfo, CancelMode, CancelToken, Caps,
    Compat, Concurrency, Decision, EffectClass, Env, EnvError, Event, EventBody, InboundDraft, Json,
    KeyRef, Labels, Limits, ModelEntry, ModelError, ModelRequest, ModelResponse, Names, Origin,
    Price, Provider, Registry, ResultStatus, ResumeCause, Runtime, RuntimeError, RuntimeOptions,
    RuntimeParts, SecretError, Secrets, SessionConfig, SessionId, Source, Status, StopCause,
    StopReason, SuspendKind, SuspendReason, Table, Timeouts, Tool, ToolCtx, ToolOutcome, ToolSpec,
    TruncateLimits, Update, Usage, Verdict,
};

fn code() -> Source {
    Source::Code {
        package: "test".to_string(),
    }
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

fn text_reply_with_cost(content: &str, cost_micros: u64) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: vec![text(content)],
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage: Usage {
                cost_micros,
                ..fake_usage()
            },
        },
    }
}

fn text_reply(content: &str) -> FakeReply {
    text_reply_with_cost(content, 0)
}

fn tool_calls_reply_with(names: &[&str], args: &Json, cost_micros: u64) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: names
                .iter()
                .enumerate()
                .map(|(i, name)| Block::ToolCall {
                    id: CallId(format!("c0_{i}")),
                    name: (*name).to_string(),
                    args: args.clone(),
                    raw: None,
                })
                .collect(),
            stop: StopReason::ToolUse,
            served_by: "fake".to_string(),
            usage: Usage {
                cost_micros,
                ..fake_usage()
            },
        },
    }
}

fn tool_calls_reply(names: &[&str]) -> FakeReply {
    tool_calls_reply_with(names, &json!({}), 0)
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
            model: "ma".to_string(),
            env: "mem".to_string(),
            compactor: "none".to_string(),
            ..Names::default()
        },
        limits: Limits::default(),
        labels: Labels::default(),
        ask: AskMode::Suspend,
    }
}

fn cfg_a() -> SessionConfig {
    let mut cfg = base_cfg();
    cfg.id = Some(SessionId("sa".to_string()));
    cfg
}

fn cfg_b() -> SessionConfig {
    let mut cfg = base_cfg();
    cfg.id = Some(SessionId("sb".to_string()));
    cfg.names.model = "mb".to_string();
    cfg
}

fn default_models() -> Table<ModelEntry> {
    let mut models = Table::new();
    models.add("ma", model_entry("pa"), code()).unwrap();
    models.add("mb", model_entry("pb"), code()).unwrap();
    models
}

fn base_registry(store: Arc<MemStore>) -> Registry {
    let mut registry = Registry::new();
    registry.stores.add("mem", store, code()).unwrap();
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
    let secrets: Arc<dyn Secrets> = Arc::new(NoCreds);
    let parts = RuntimeParts {
        registry,
        models,
        prompts,
        clock,
        ids: Arc::new(FixedIds::new(vec![SessionId("sx".to_string())])),
        secrets,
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

async fn wait_until(mut cond: impl FnMut() -> bool) {
    for _ in 0..100_000 {
        if cond() {
            return;
        }
        tokio::task::yield_now().await;
    }
    panic!("condition never became true");
}

async fn next_update(
    stream: &mut agent_runtime::UpdateStream,
) -> Option<Result<Update, RuntimeError>> {
    match tokio::time::timeout(Duration::from_secs(60), stream.next()).await {
        Ok(result) => result,
        Err(_) => panic!("stream read timed out"),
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

fn count(log: &[Event], pick: impl Fn(&EventBody) -> bool) -> usize {
    log.iter().filter(|event| pick(&event.body)).count()
}

fn usage_cost_micros(log: &[Event]) -> u64 {
    log.iter()
        .filter_map(|event| match &event.body {
            EventBody::Usage(usage) => Some(usage.cost_micros),
            _ => None,
        })
        .sum()
}

struct GateTool {
    entered: Arc<Notify>,
    release: Arc<Notify>,
    runs: AtomicUsize,
}

#[async_trait]
impl Tool for GateTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "tb".to_string(),
            description: "tb".to_string(),
            parameters: json!({"type": "object"}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(shared_info("tb"))
    }

    async fn run(&self, _ctx: ToolCtx, _args: Json) -> ToolOutcome {
        self.runs.fetch_add(1, Ordering::SeqCst);
        self.entered.notify_one();
        self.release.notified().await;
        ok_outcome("b-out")
    }
}

struct GatedProvider {
    inner: Arc<FakeProvider>,
    entered: Arc<Notify>,
    release: Arc<Notify>,
}

#[async_trait]
impl Provider for GatedProvider {
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        self.entered.notify_one();
        self.release.notified().await;
        self.inner.stream(req, cancel).await
    }
}

#[tokio::test]
async fn iso01_same_request_id_per_session() {
    let store = Arc::new(MemStore::new());
    let pa = Arc::new(FakeProvider::new(vec![text_reply("hello")]));
    let pb = Arc::new(FakeProvider::new(vec![text_reply("hello")]));
    let mut registry = base_registry(store.clone());
    registry.providers.add("pa", pa.clone(), code()).unwrap();
    registry.providers.add("pb", pb.clone(), code()).unwrap();
    let rt = build_runtime(registry, default_models(), Arc::new(FakeClock::new(1000)));

    let session_a = rt.start(cfg_a()).await.unwrap();
    let session_b = rt.start(cfg_b()).await.unwrap();
    let mut stream_a = session_a.subscribe(1);
    let mut stream_b = session_b.subscribe(1);

    let (ra, rb) = tokio::join!(
        session_a.send(draft_text("hi"), Some("r1".to_string())),
        session_b.send(draft_text("hi"), Some("r1".to_string()))
    );
    assert!(ra.is_ok());
    assert!(rb.is_ok());
    assert_eq!(read_to_settled(&mut stream_a).await, Status::Idle);
    assert_eq!(read_to_settled(&mut stream_b).await, Status::Idle);

    let sa = SessionId("sa".to_string());
    let sb = SessionId("sb".to_string());
    let log_a = store.read(&sa, 1).await.unwrap();
    let log_b = store.read(&sb, 1).await.unwrap();
    assert_eq!(
        count(&log_a, |b| matches!(b, EventBody::Inbound { .. })),
        1
    );
    assert_eq!(
        count(&log_b, |b| matches!(b, EventBody::Inbound { .. })),
        1
    );
    assert_eq!(pa.requests().len(), 1);
    assert_eq!(pb.requests().len(), 1);

    let resend = session_a.send(draft_text("hi"), Some("r1".to_string())).await;
    assert!(resend.is_ok());
    assert_eq!(read_to_settled(&mut stream_a).await, Status::Idle);
    let log_a = store.read(&sa, 1).await.unwrap();
    assert_eq!(
        count(&log_a, |b| matches!(b, EventBody::Inbound { .. })),
        1
    );
    assert_eq!(pa.requests().len(), 1);
    assert_eq!(pa.remaining(), 0);
    assert_eq!(pb.remaining(), 0);
}

#[tokio::test]
async fn iso02_cancel_a_while_b_runs_tool() {
    let store = Arc::new(MemStore::new());
    let pa = Arc::new(FakeProvider::new(vec![FakeReply::UntilCancelled]));
    let pb = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["tb"]),
        text_reply("done"),
    ]));
    let gate = Arc::new(GateTool {
        entered: Arc::new(Notify::new()),
        release: Arc::new(Notify::new()),
        runs: AtomicUsize::new(0),
    });
    let mut registry = base_registry(store.clone());
    registry.providers.add("pa", pa.clone(), code()).unwrap();
    registry.providers.add("pb", pb.clone(), code()).unwrap();
    registry.tools.add("tb", gate.clone(), code()).unwrap();
    let rt = build_runtime(registry, default_models(), Arc::new(FakeClock::new(1000)));

    let mut cfg_b = cfg_b();
    cfg_b.names.tools = vec!["tb".to_string()];
    let session_a = rt.start(cfg_a()).await.unwrap();
    let session_b = rt.start(cfg_b).await.unwrap();
    let mut stream_a = session_a.subscribe(1);
    let mut stream_b = session_b.subscribe(1);

    let _ = session_a.send(draft_text("hi"), None).await.unwrap();
    let _ = session_b.send(draft_text("hi"), None).await.unwrap();
    wait_until(|| pa.requests().len() == 1);
    gate.entered.notified().await;
    let _ = session_a.cancel(CancelMode::Now).await.unwrap();
    let status_a = read_to_settled(&mut stream_a).await;
    gate.release.notify_one();
    let status_b = read_to_settled(&mut stream_b).await;

    let sa = SessionId("sa".to_string());
    let sb = SessionId("sb".to_string());
    let log_a = store.read(&sa, 1).await.unwrap();
    let log_b = store.read(&sb, 1).await.unwrap();
    let suspended_seq = log_a
        .iter()
        .find_map(|event| match &event.body {
            EventBody::Suspended { .. } => Some(event.seq),
            _ => None,
        })
        .expect("a Suspended event");
    assert_eq!(
        status_a,
        Status::Interrupted {
            cause: StopCause::Cancelled,
            of: suspended_seq,
        }
    );
    assert_eq!(
        count(&log_a, |b| matches!(b, EventBody::ToolResult { .. })),
        0
    );
    assert_eq!(status_b, Status::Idle);
    assert_eq!(
        count(&log_b, |b| matches!(b, EventBody::ToolResult { .. })),
        1
    );
    assert_eq!(
        count(&log_b, |b| matches!(b, EventBody::ToolStarted { .. })),
        1
    );
    assert_eq!(
        count(&log_b, |b| matches!(b, EventBody::Suspended { .. })),
        0
    );
    let result_b = log_b
        .iter()
        .find_map(|event| match &event.body {
            EventBody::ToolResult {
                call,
                status,
                content,
                ..
            } => Some((call.clone(), status.clone(), content.clone())),
            _ => None,
        })
        .expect("a ToolResult");
    assert_eq!(result_b.0, CallId("c4_0".to_string()));
    assert_eq!(result_b.1, ResultStatus::Ok);
    assert_eq!(result_b.2, vec![text("b-out")]);
    assert_eq!(gate.runs.load(Ordering::SeqCst), 1);
    assert_eq!(pb.remaining(), 0);
}

#[tokio::test]
async fn iso03_a_waits_approval_b_finishes() {
    let store = Arc::new(MemStore::new());
    let pa = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["ta"]),
        text_reply("done"),
    ]));
    let pb = Arc::new(FakeProvider::new(vec![
        tool_calls_reply(&["tb"]),
        text_reply("done"),
    ]));
    let ta = fake_tool("ta", "ta", vec![return_run("r")]);
    let tb = fake_tool("tb", "tb", vec![return_run("r")]);
    let ask = Arc::new(FixtureExt::new(
        "ask",
        FixturePlan {
            verdict: Some(Verdict::Ask {
                reason: "check".to_string(),
            }),
            ..FixturePlan::default()
        },
    ));
    let mut registry = base_registry(store.clone());
    registry.providers.add("pa", pa.clone(), code()).unwrap();
    registry.providers.add("pb", pb.clone(), code()).unwrap();
    registry.tools.add("ta", ta.clone(), code()).unwrap();
    registry.tools.add("tb", tb.clone(), code()).unwrap();
    registry.extensions.add("ask", ask.clone(), code()).unwrap();
    let rt = build_runtime(registry, default_models(), Arc::new(FakeClock::new(1000)));

    let mut cfg_a = cfg_a();
    cfg_a.names.tools = vec!["ta".to_string()];
    cfg_a.names.extensions = vec!["ask".to_string()];
    let mut cfg_b = cfg_b();
    cfg_b.names.tools = vec!["tb".to_string()];
    let session_a = rt.start(cfg_a).await.unwrap();
    let session_b = rt.start(cfg_b).await.unwrap();
    let mut stream_a = session_a.subscribe(1);
    let mut stream_b = session_b.subscribe(1);

    let _ = session_a.send(draft_text("hi"), None).await.unwrap();
    let _ = session_b.send(draft_text("hi"), None).await.unwrap();
    let status_a = read_to_settled(&mut stream_a).await;
    assert_eq!(read_to_settled(&mut stream_b).await, Status::Idle);
    let of = match status_a {
        Status::Suspended {
            reason: SuspendKind::Approval { of },
        } => of,
        other => panic!("expected approval, got {other:?}"),
    };
    assert!(ta.runs().is_empty());
    assert_eq!(tb.runs().len(), 1);
    assert_eq!(
        session_a.status(),
        Status::Suspended {
            reason: SuspendKind::Approval { of },
        }
    );

    let _ = session_a
        .resume(ResumeCause::Approval {
            of,
            decisions: vec![CallDecision {
                call: CallId("c4_0".to_string()),
                decision: Decision::Approve { edited_args: None },
            }],
        })
        .await
        .unwrap();
    assert_eq!(read_to_settled(&mut stream_a).await, Status::Idle);
    assert_eq!(ta.runs().len(), 1);
    assert_eq!(tb.runs().len(), 1);
    assert!(ask
        .tool_views()
        .iter()
        .all(|view| view.name == "ta"));
    assert_eq!(pa.remaining(), 0);
    assert_eq!(pb.remaining(), 0);
}

#[tokio::test]
async fn iso04_budget_per_session() {
    let store = Arc::new(MemStore::new());
    let pa = Arc::new(FakeProvider::new(vec![
        tool_calls_reply_with(&["ta"], &json!({}), 100),
        text_reply_with_cost("done", 100),
    ]));
    let pb = Arc::new(FakeProvider::new(vec![
        tool_calls_reply_with(&["tb"], &json!({}), 100),
        text_reply_with_cost("done", 100),
    ]));
    let ta = fake_tool("ta", "ta", vec![return_run("r")]);
    let tb = fake_tool("tb", "tb", vec![return_run("r")]);
    let mut registry = base_registry(store.clone());
    registry.providers.add("pa", pa.clone(), code()).unwrap();
    registry.providers.add("pb", pb.clone(), code()).unwrap();
    registry.tools.add("ta", ta.clone(), code()).unwrap();
    registry.tools.add("tb", tb.clone(), code()).unwrap();
    let rt = build_runtime(registry, default_models(), Arc::new(FakeClock::new(1000)));

    let mut cfg_a = cfg_a();
    cfg_a.names.tools = vec!["ta".to_string()];
    cfg_a.limits = Limits {
        max_steps: None,
        max_cost_micros: Some(100),
    };
    let mut cfg_b = cfg_b();
    cfg_b.names.tools = vec!["tb".to_string()];
    cfg_b.limits = Limits {
        max_steps: None,
        max_cost_micros: Some(1000),
    };
    let session_a = rt.start(cfg_a).await.unwrap();
    let session_b = rt.start(cfg_b).await.unwrap();
    let mut stream_a = session_a.subscribe(1);
    let mut stream_b = session_b.subscribe(1);

    let _ = session_a.send(draft_text("hi"), None).await.unwrap();
    let _ = session_b.send(draft_text("hi"), None).await.unwrap();
    let status_a = read_to_settled(&mut stream_a).await;
    assert_eq!(read_to_settled(&mut stream_b).await, Status::Idle);

    let sa = SessionId("sa".to_string());
    let sb = SessionId("sb".to_string());
    let log_a = store.read(&sa, 1).await.unwrap();
    let log_b = store.read(&sb, 1).await.unwrap();
    assert_eq!(
        status_a,
        Status::Suspended {
            reason: SuspendKind::Budget {
                kind: BudgetKind::Cost
            }
        }
    );
    assert!(log_a.iter().any(|event| matches!(
        &event.body,
        EventBody::Suspended {
            reason: SuspendReason::Budget {
                kind: BudgetKind::Cost
            }
        }
    )));
    assert_eq!(pa.requests().len(), 1);
    assert_eq!(session_b.status(), Status::Idle);
    assert_eq!(
        count(&log_b, |b| matches!(b, EventBody::Suspended { .. })),
        0
    );
    assert_eq!(pb.requests().len(), 2);
    assert_eq!(usage_cost_micros(&log_a), 100);
    assert_eq!(usage_cost_micros(&log_b), 200);
    let b_len = log_b.len();

    let _ = session_a
        .resume(ResumeCause::Budget {
            limits: Limits {
                max_steps: None,
                max_cost_micros: Some(1000),
            },
        })
        .await
        .unwrap();
    assert_eq!(read_to_settled(&mut stream_a).await, Status::Idle);
    assert_eq!(pa.requests().len(), 2);
    assert_eq!(pa.remaining(), 0);
    let log_b_after = store.read(&sb, 1).await.unwrap();
    assert_eq!(log_b_after.len(), b_len);
}

#[tokio::test]
async fn iso05_a_model_call_stuck_b_finishes() {
    let store = Arc::new(MemStore::new());
    let inner_a = Arc::new(FakeProvider::new(vec![text_reply("a-done")]));
    let entered = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let pa = Arc::new(GatedProvider {
        inner: inner_a.clone(),
        entered: entered.clone(),
        release: release.clone(),
    });
    let pb = Arc::new(FakeProvider::new(vec![text_reply("b-done")]));
    let mut registry = base_registry(store.clone());
    registry.providers.add("pa", pa.clone(), code()).unwrap();
    registry.providers.add("pb", pb.clone(), code()).unwrap();
    let rt = build_runtime(registry, default_models(), Arc::new(FakeClock::new(1000)));

    let session_a = rt.start(cfg_a()).await.unwrap();
    let session_b = rt.start(cfg_b()).await.unwrap();
    let mut stream_a = session_a.subscribe(1);
    let mut stream_b = session_b.subscribe(1);

    let _ = session_a.send(draft_text("hi"), None).await.unwrap();
    entered.notified().await;
    let _ = session_b.send(draft_text("hi"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream_b).await, Status::Idle);
    assert_eq!(session_a.status(), Status::Running);
    let sa = SessionId("sa".to_string());
    let sb = SessionId("sb".to_string());
    let log_a_mid = store.read(&sa, 1).await.unwrap();
    assert_eq!(
        count(&log_a_mid, |b| matches!(b, EventBody::AssistantMessage { .. })),
        0
    );

    release.notify_one();
    assert_eq!(read_to_settled(&mut stream_a).await, Status::Idle);
    let log_a = store.read(&sa, 1).await.unwrap();
    let log_b = store.read(&sb, 1).await.unwrap();
    let last_assistant_b = log_b
        .iter()
        .rev()
        .find_map(|event| match &event.body {
            EventBody::AssistantMessage { content, .. } => Some(content.clone()),
            _ => None,
        })
        .expect("an assistant message");
    assert_eq!(last_assistant_b, vec![text("b-done")]);
    let last_assistant_a = log_a
        .iter()
        .rev()
        .find_map(|event| match &event.body {
            EventBody::AssistantMessage { content, .. } => Some(content.clone()),
            _ => None,
        })
        .expect("an assistant message");
    assert_eq!(last_assistant_a, vec![text("a-done")]);
    assert_eq!(inner_a.remaining(), 0);
    assert_eq!(pb.remaining(), 0);
}
