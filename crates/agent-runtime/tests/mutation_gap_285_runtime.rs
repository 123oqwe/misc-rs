//! #285 补测试（runtime 部分）：SessionTable::contains、current_model 的 guard、LiveRuntimeLink::open 返回的编号。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use async_trait::async_trait;
use serde_json::json;

use agent_runtime::testkit::{
    FakeClock, FakeCompactor, FakeProvider, FakeReply, FixedIds, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, Block, CallId, CallInfo, Caps, Compat, Concurrency, EffectClass, Env, EnvError, Event,
    EventBody, InboundDraft, Json, KeyRef, Labels, Limits, ModelEntry, ModelResponse, Names,
    Origin, Overrides, Price, Runtime, RuntimeError, RuntimeOptions, RuntimeParts, SecretError,
    Secrets, SessionConfig, SessionId, StopReason, Store, StoreError, Table, Timeouts, Tool,
    ToolCtx, ToolOutcome, TruncateLimits, Update, Usage, LOG_VERSION,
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

fn code() -> agent_runtime::Source {
    agent_runtime::Source::Code {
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

async fn read_to_settled(stream: &mut agent_runtime::UpdateStream) -> agent_runtime::Status {
    loop {
        match tokio::time::timeout(std::time::Duration::from_secs(60), stream.next()).await {
            Ok(Some(Ok(Update::Settled { status }))) => return status,
            Ok(Some(Ok(Update::Event { .. }))) => {}
            other => panic!("expected settled, got {other:?}"),
        }
    }
}

fn started_event(id: &SessionId, names: Names) -> Event {
    Event {
        v: LOG_VERSION,
        seq: 1,
        at_ms: 1000,
        body: EventBody::SessionStarted {
            session: id.clone(),
            root: "/w".to_string(),
            names,
            limits: Limits::default(),
            labels: Labels::new(),
        },
    }
}

/// 11. 同一编号重复 start：表里已有（占位或会话）必须报 Locked，不能放第二个。
#[tokio::test]
async fn duplicate_start_returns_locked() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let rt = build_runtime(
        default_registry(store.clone(), provider.clone()),
        default_models(),
        clock,
    );
    let _session = rt.start(base_cfg()).await.unwrap();
    let mut cfg = base_cfg();
    cfg.id = Some(s1());
    let again = rt.start(cfg).await;
    assert_eq!(
        again.err().map(|e| format!("{e:?}")),
        Some(format!(
            "{:?}",
            RuntimeError::Store(StoreError::Locked { id: s1() })
        )),
        "duplicate_start_returns_locked: 表里已有同一编号要报 Locked"
    );
}

/// 13. LiveRuntimeLink::open 要返回被打开会话的编号（不是空编号）。
struct OpenProbe {
    seen: Arc<Mutex<Option<Result<SessionId, RuntimeError>>>>,
    target: SessionId,
}

#[async_trait]
impl Tool for OpenProbe {
    fn spec(&self) -> agent_runtime::ToolSpec {
        agent_runtime::ToolSpec {
            name: "probe".to_string(),
            description: "probe".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: "probe".to_string(),
        })
    }

    async fn run(&self, ctx: ToolCtx, _args: Json) -> ToolOutcome {
        let got = ctx.rt.open("mem", &self.target, Overrides::default()).await;
        *self.seen.lock().unwrap() = Some(got);
        ToolOutcome::Ok {
            content: vec![text("done")],
            labels: Labels::new(),
        }
    }
}

#[tokio::test]
async fn open_returns_opened_session_id() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_call_reply("probe"),
        respond_reply("hello"),
    ]));
    let clock = Arc::new(FakeClock::new(1000));
    let target = sid("s2");
    store.create(&target).await.unwrap();
    store
        .append(&target, 0, &[started_event(&target, base_cfg().names)])
        .await
        .unwrap();
    let seen = Arc::new(Mutex::new(None));
    let probe = Arc::new(OpenProbe {
        seen: seen.clone(),
        target: target.clone(),
    });
    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("probe", probe as Arc<dyn Tool>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock);
    let mut cfg = base_cfg();
    cfg.names.tools = vec!["probe".to_string()];
    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    assert_eq!(
        read_to_settled(&mut stream).await,
        agent_runtime::Status::Idle
    );
    let got = seen.lock().unwrap().clone().expect("probe ran");
    assert_eq!(
        got,
        Ok(target),
        "open_returns_opened_session_id: open 要返回被打开的会话编号"
    );
}

/// 12. current_model 只认 owner=="runtime" 且 kind=="model_switch" 的 Custom 事件。
#[tokio::test]
async fn open_ignores_foreign_model_switch_events() {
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
                    at_ms: 1002,
                    body: EventBody::Custom {
                        owner: "someone".to_string(),
                        kind: "model_switch".to_string(),
                        data: json!({"to": "m2"}),
                    },
                },
                Event {
                    v: LOG_VERSION,
                    seq: 3,
                    at_ms: 1003,
                    body: EventBody::Custom {
                        owner: "runtime".to_string(),
                        kind: "other".to_string(),
                        data: json!({"to": "m2"}),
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
    let _session = rt
        .open(
            "mem",
            &s1(),
            Overrides {
                model: Some("m".to_string()),
                ..Overrides::default()
            },
        )
        .await
        .unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert!(
        !log.iter().any(|event| matches!(
            &event.body,
            EventBody::Custom { owner, kind, .. }
                if owner == "runtime" && kind == "model_switch"
        )),
        "open_ignores_foreign_model_switch_events: 别的 owner 或别的 kind 的换模型事件都要忽略（日志 {} 条）",
        log.len()
    );
    assert!(
        log.len() <= 4,
        "open_ignores_foreign_model_switch_events: 不该多出换模型事件，日志 {} 条",
        log.len()
    );
}
