//! `Emitter`、`ModelCaller` 背后的 `LiveEmitLink`、`LiveModelLink`，以及 `SystemClock`、`RandomIds`、
//! `EnvSecrets` 的测试（R3、R21、RT1、SEC2）。不联网。

use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use async_trait::async_trait;
use serde_json::json;
use tokio::sync::Notify;

use agent_runtime::testkit::{
    FakeClock, FakeCompactor, FakeProvider, FakeReply, FixedIds, FixtureExt, FixturePlan, MemEnv,
    MemStore,
};
use agent_runtime::{
    is_session_id, AskMode, Blobs, Block, CallId, CallInfo, CancelMode, Caps, Clock, CompactCtx,
    CompactError, CompactionDraft, Compactor, Compat, Concurrency, EffectClass, Effort, Env,
    EnvError, EnvSecrets, EventBody, FailClass, IdGen, InboundDraft, Json, KeyRef, Labels, Limits,
    ModelEntry, ModelError, ModelMessage, ModelResponse, Names, Origin, Price, RandomIds, Reject,
    Runtime, RuntimeOptions, RuntimeParts, SecretError, Secrets, SessionConfig, SessionId, Source,
    Status, StopReason, Store, SystemClock, Table, Timeouts, Tool, ToolCtx, ToolOutcome, ToolSpec,
    TruncateLimits, Update, UpdateStream, Usage,
};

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

fn model_entry(protocol: &str, images: bool) -> ModelEntry {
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
            images,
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
    models.add("m", model_entry("fake", false), code()).unwrap();
    models
}

fn models_with_images() -> Table<ModelEntry> {
    let mut models = Table::new();
    models.add("m", model_entry("fake", true), code()).unwrap();
    models
}

fn models_named() -> Table<ModelEntry> {
    let mut models = Table::new();
    models.add("m", model_entry("fake", false), code()).unwrap();
    models
        .add("small", model_entry("fake", false), code())
        .unwrap();
    models.add("m3", model_entry("zzz", false), code()).unwrap();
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

fn base_registry(store: Arc<MemStore>, provider: Arc<FakeProvider>) -> agent_runtime::Registry {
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

async fn read_to_settled(stream: &mut UpdateStream) -> Status {
    loop {
        match tokio::time::timeout(Duration::from_secs(60), stream.next()).await {
            Ok(Some(Ok(Update::Settled { status }))) => return status,
            Ok(Some(Ok(_))) => {}
            other => panic!("expected settled, got {other:?}"),
        }
    }
}

/// 发 `CustomEmit` 的测试工具：`run` 里 `ctx.emit.emit("note", {"x": 1})`，记下结果后回 `Ok`。
struct EmittingTool {
    /// 有值就等它再 emit（`emit_after_ended` 用）。
    gate: Option<Arc<Notify>>,
    /// `run` 开始时通知。
    started: Arc<Notify>,
    /// 记完结果后通知。
    done: Arc<Notify>,
    /// `emit` 的结果。
    result: Arc<Mutex<Option<Result<(), Reject>>>>,
}

struct EmitHandles {
    tool: Arc<EmittingTool>,
    gate: Arc<Notify>,
    started: Arc<Notify>,
    done: Arc<Notify>,
    result: Arc<Mutex<Option<Result<(), Reject>>>>,
}

fn emit_tool(gated: bool) -> EmitHandles {
    let gate = Arc::new(Notify::new());
    let started = Arc::new(Notify::new());
    let done = Arc::new(Notify::new());
    let result = Arc::new(Mutex::new(None));
    let tool = Arc::new(EmittingTool {
        gate: gated.then_some(gate.clone()),
        started: started.clone(),
        done: done.clone(),
        result: result.clone(),
    });
    EmitHandles {
        tool,
        gate,
        started,
        done,
        result,
    }
}

#[async_trait]
impl Tool for EmittingTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "em".to_string(),
            description: "emit test tool".to_string(),
            parameters: Json::Null,
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: "emit".to_string(),
        })
    }

    async fn run(&self, ctx: ToolCtx, _args: Json) -> ToolOutcome {
        self.started.notify_one();
        if let Some(gate) = &self.gate {
            gate.notified().await;
        }
        let result = ctx.emit.emit("note", json!({"x": 1})).await;
        *self.result.lock().unwrap() = Some(result);
        self.done.notify_one();
        ToolOutcome::Ok {
            content: vec![],
            labels: Labels::new(),
        }
    }
}

/// 压缩器调模型的方式。
enum CompactorPlan {
    /// `call(None, "S", vec![])` 一次。
    Current,
    /// 依次 `call(Some("small"))`、`call(Some("nope"))`、`call(Some("m3"))`。
    NamedUnknown,
    /// `call(None, "S", ctx.view.clone())` 一次。
    Images,
}

/// 调 `ctx.model` 的压缩器：记下每次 `call` 的结果，回 `Ok(None)`。
struct CallingCompactor {
    plan: CompactorPlan,
    results: Arc<Mutex<Vec<Result<ModelResponse, ModelError>>>>,
}

#[async_trait]
impl Compactor for CallingCompactor {
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let mut results = Vec::new();
        match self.plan {
            CompactorPlan::Current => {
                results.push(ctx.model.call(None, "S".to_string(), vec![]).await);
            }
            CompactorPlan::NamedUnknown => {
                results.push(ctx.model.call(Some("small"), "S".to_string(), vec![]).await);
                results.push(ctx.model.call(Some("nope"), "S".to_string(), vec![]).await);
                results.push(ctx.model.call(Some("m3"), "S".to_string(), vec![]).await);
            }
            CompactorPlan::Images => {
                results.push(
                    ctx.model
                        .call(None, "S".to_string(), ctx.view.clone())
                        .await,
                );
            }
        }
        self.results.lock().unwrap().extend(results);
        Ok(None)
    }
}

// ───────────────────────────── 用例 ─────────────────────────────

#[tokio::test]
async fn emit_from_table_tool() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_call_reply("em"),
        text_reply("hello"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let handles = emit_tool(false);
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("em", handles.tool.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry
        .compactors
        .add("none", Arc::new(FakeCompactor::new(vec![])), code())
        .unwrap();
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["em".to_string()];
    let rt = build_runtime(registry, default_models(), clock);
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);

    assert_eq!(*handles.result.lock().unwrap(), Some(Ok(())));

    let log = store.read(&s1(), 1).await.unwrap();
    let tool_started = log
        .iter()
        .find_map(|e| match &e.body {
            EventBody::ToolStarted { .. } => Some(e.seq),
            _ => None,
        })
        .expect("ToolStarted not found");
    let tool_result = log
        .iter()
        .find_map(|e| match &e.body {
            EventBody::ToolResult { .. } => Some(e.seq),
            _ => None,
        })
        .expect("ToolResult not found");
    let custom = log
        .iter()
        .find_map(|e| match &e.body {
            EventBody::Custom { owner, kind, data } if owner == "em" && kind == "note" => {
                Some((e.seq, data.clone()))
            }
            _ => None,
        })
        .expect("em Custom not found");
    assert!(tool_started < custom.0 && custom.0 < tool_result);
    assert_eq!(custom.1, json!({"x": 1}));
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn emit_owner_is_extension() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_call_reply("em"),
        text_reply("hello"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let handles = emit_tool(false);
    let ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            assembly: agent_runtime::Assembly {
                tools: vec![handles.tool.clone() as Arc<dyn Tool>],
                prompt: None,
                redacts: false,
                ..agent_runtime::Assembly::default()
            },
            ..FixturePlan::default()
        },
    ));
    let mut registry = base_registry(store.clone(), provider.clone());
    registry.extensions.add("e1", ext, code()).unwrap();
    registry
        .compactors
        .add("none", Arc::new(FakeCompactor::new(vec![])), code())
        .unwrap();
    let mut cfg = base_cfg();
    cfg.names.extensions = vec!["e1".to_string()];
    let rt = build_runtime(registry, default_models(), clock);
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);

    assert_eq!(*handles.result.lock().unwrap(), Some(Ok(())));

    let log = store.read(&s1(), 1).await.unwrap();
    let custom = log
        .iter()
        .find_map(|e| match &e.body {
            EventBody::Custom { owner, kind, data } if kind == "note" => {
                Some((owner.as_str(), data.clone()))
            }
            _ => None,
        })
        .expect("Custom not found");
    assert_eq!(custom.0, "e1");
    assert_eq!(custom.1, json!({"x": 1}));
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn emit_after_ended() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_call_reply("em"),
        text_reply("hello"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let handles = emit_tool(true);
    let mut registry = base_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("em", handles.tool.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry
        .compactors
        .add("none", Arc::new(FakeCompactor::new(vec![])), code())
        .unwrap();
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["em".to_string()];
    let rt = build_runtime(registry, default_models(), clock);
    let session = rt.start(cfg).await.unwrap();
    session.send(draft_text("go"), None).await.unwrap();

    handles.started.notified().await;
    session.cancel(CancelMode::End).await.unwrap();
    handles.gate.notify_one();
    tokio::time::timeout(Duration::from_secs(10), handles.done.notified())
        .await
        .expect("emit did not finish");

    assert_eq!(*handles.result.lock().unwrap(), Some(Err(Reject::Ended)));

    let log = store.read(&s1(), 1).await.unwrap();
    assert!(!log.iter().any(|e| matches!(
        &e.body,
        EventBody::Custom { owner, kind, .. } if owner == "em" && kind == "note"
    )));
    assert_eq!(provider.requests().len(), 1);
}

#[tokio::test]
async fn model_link_current_entry() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("sum"), text_reply("hi")]));
    let clock = Arc::new(FakeClock::new(1000));
    let results = Arc::new(Mutex::new(Vec::new()));
    let compactor = Arc::new(CallingCompactor {
        plan: CompactorPlan::Current,
        results: results.clone(),
    });
    let mut registry = base_registry(store.clone(), provider.clone());
    registry.compactors.add("none", compactor, code()).unwrap();
    let rt = build_runtime(registry, default_models(), clock);
    let session = rt.start(base_cfg()).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);

    let results = results.lock().unwrap().clone();
    assert_eq!(results.len(), 1);
    assert_eq!(results[0].as_ref().unwrap().content, vec![text("sum")]);

    let requests = provider.requests();
    assert_eq!(requests[0].model, "m");
    assert_eq!(requests[0].system, "S");
    assert!(requests[0].tools.is_empty());
    assert!(requests[0].messages.is_empty());
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn model_link_effort_and_models() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("sum"), text_reply("hi")]));
    let clock = Arc::new(FakeClock::new(1000));
    let results = Arc::new(Mutex::new(Vec::new()));
    let compactor = Arc::new(CallingCompactor {
        plan: CompactorPlan::Current,
        results: results.clone(),
    });
    let mut registry = base_registry(store.clone(), provider.clone());
    registry.compactors.add("none", compactor, code()).unwrap();
    let mut models = default_models();
    models
        .add("m2", model_entry("fake", false), code())
        .unwrap();
    let rt = build_runtime(registry, models, clock);
    let mut cfg = base_cfg();
    cfg.names.effort = Some("high".to_string());
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);

    let requests = provider.requests();
    assert_eq!(requests[0].effort, Some(Effort::High));
    assert_eq!(
        requests[0].models.names(),
        vec!["m".to_string(), "m2".to_string()]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn model_link_named_and_unknown() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("sum"), text_reply("hi")]));
    let clock = Arc::new(FakeClock::new(1000));
    let results = Arc::new(Mutex::new(Vec::new()));
    let compactor = Arc::new(CallingCompactor {
        plan: CompactorPlan::NamedUnknown,
        results: results.clone(),
    });
    let mut registry = base_registry(store.clone(), provider.clone());
    registry.compactors.add("none", compactor, code()).unwrap();
    let rt = build_runtime(registry, models_named(), clock);
    let session = rt.start(base_cfg()).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);

    let results = results.lock().unwrap().clone();
    assert_eq!(results.len(), 3);
    assert!(results[0].is_ok());
    assert_eq!(
        results[1],
        Err(ModelError {
            class: FailClass::Invalid,
            message: "unknown model entry: nope".to_string(),
            usage: None,
        })
    );
    assert_eq!(
        results[2],
        Err(ModelError {
            class: FailClass::Invalid,
            message: "unknown provider: zzz".to_string(),
            usage: None,
        })
    );

    assert_eq!(provider.requests()[0].model, "small");
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn model_link_images() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("sum"), text_reply("hi")]));
    let clock = Arc::new(FakeClock::new(1000));
    let results = Arc::new(Mutex::new(Vec::new()));
    let compactor = Arc::new(CallingCompactor {
        plan: CompactorPlan::Images,
        results: results.clone(),
    });
    let mut registry = base_registry(store.clone(), provider.clone());
    registry.compactors.add("none", compactor, code()).unwrap();
    let rt = build_runtime(registry, models_with_images(), clock);
    let session = rt.start(base_cfg()).await.unwrap();

    let r = Blobs::new(store.clone(), s1())
        .put(b"PNGDATA", "image/png")
        .await
        .unwrap();

    let mut stream = session.subscribe(1);
    session
        .send(
            InboundDraft {
                origin: Origin::User,
                content: vec![Block::Image { blob: r.clone() }],
                labels: Labels::new(),
            },
            None,
        )
        .await
        .unwrap();
    assert_eq!(read_to_settled(&mut stream).await, Status::Idle);

    let requests = provider.requests();
    assert_eq!(requests.len(), 2);
    assert_eq!(requests[0].images.len(), 1);
    assert_eq!(
        requests[0].images.get(&r.hash).map(|b| b.as_slice()),
        Some(&b"PNGDATA"[..])
    );
    assert_eq!(
        requests[0].messages,
        vec![ModelMessage::Inbound {
            seq: 3,
            origin: Origin::User,
            content: vec![Block::Image { blob: r.clone() }],
        }]
    );
    assert_eq!(requests[1].images.len(), 1);
    assert_eq!(
        requests[1].images.get(&r.hash).map(|b| b.as_slice()),
        Some(&b"PNGDATA"[..])
    );
    assert_eq!(provider.remaining(), 0);
}

#[test]
fn system_clock() {
    let before = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64;
    let v = SystemClock.now_ms();
    let after = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64;
    assert!(before <= v && v <= after);
}

#[test]
fn random_ids() {
    let ids: Vec<SessionId> = (0..1000).map(|_| RandomIds.session_id()).collect();
    let mut seen = BTreeSet::new();
    for id in &ids {
        assert_eq!(id.0.len(), 16);
        assert!(id
            .0
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)));
        assert!(is_session_id(&id.0));
        assert!(seen.insert(id.0.clone()));
    }
    assert_eq!(seen.len(), 1000);
}

#[test]
fn env_secrets() {
    let path = EnvSecrets.get(&KeyRef::Env("PATH".to_string())).unwrap();
    assert_eq!(path, std::env::var("PATH").unwrap());
    let err = EnvSecrets
        .get(&KeyRef::Env(
            "OPEN_AGENT_TEST_SURELY_UNSET_7F3A".to_string(),
        ))
        .unwrap_err();
    assert_eq!(
        err,
        SecretError {
            message: "environment variable OPEN_AGENT_TEST_SURELY_UNSET_7F3A is not set"
                .to_string(),
        }
    );
}
