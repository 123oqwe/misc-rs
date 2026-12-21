//! PRD SAFE-03（SEC4、R1-17、13-invariants#lights-prd）：钩子 3 在落盘前遮盖，秘密不进日志、不进发给模型的请求。
//! 集成卡：只走运行时的内容入口，五个用例，前四个共用 `run_redact_scenario` 跑同一个场景。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Duration;

use serde_json::json;

use agent_runtime::testkit::{
    FakeAction, FakeClock, FakeCompactor, FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool,
    FixedIds, FixtureExt, FixturePlan, HookPoint, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, Block, CallError, CallId, CallInfo, Caps, Compat, Concurrency, ContentSource,
    EffectClass, Env, EnvError, Event, EventBody, Extension, GoneReason, InboundDraft, Json,
    KeyRef, Labels, Limits, ModelEntry, ModelMessage, ModelResponse, Names, Origin, Price,
    Registry, ResultStatus, Runtime, RuntimeError, RuntimeOptions, RuntimeParts, SecretError,
    Secrets, SessionConfig, SessionId, Source, Status, StopReason, Store, Table, Timeouts, Tool,
    ToolCtx, ToolOutcome, ToolSpec, TruncateLimits, Update, Usage,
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

fn default_registry(store: Arc<MemStore>, provider: Arc<FakeProvider>) -> Registry {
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

fn build_runtime(registry: Registry, models: Table<ModelEntry>, clock: Arc<FakeClock>) -> Runtime {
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

async fn read_to_settled(stream: &mut agent_runtime::UpdateStream) -> Status {
    loop {
        match tokio::time::timeout(Duration::from_secs(60), stream.next()).await {
            Ok(Some(Ok(Update::Settled { status }))) => return status,
            Ok(Some(Ok(Update::Event { .. }))) => {}
            other => panic!("expected settled, got {other:?}"),
        }
    }
}

/// 四个共用用例跑的场景：工具 `t` 回一段带秘密的文字，扩展 `e1` 每轮注入一段带秘密的文字且 `redact`，
/// Provider 先要调一次 `t` 再回 `done`。
struct RedactScenario {
    log: Vec<Event>,
    provider: Arc<FakeProvider>,
    tool: Arc<FakeTool>,
    ext: Arc<FixtureExt>,
    status: Status,
}

async fn run_redact_scenario() -> RedactScenario {
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({"type": "object"}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: "t".to_string(),
        }),
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("token hunter2")],
                    labels: Labels::new(),
                },
            },
        }],
    ));

    let provider = Arc::new(FakeProvider::new(vec![
        FakeReply::Respond {
            deltas: vec![],
            response: ModelResponse {
                content: vec![Block::ToolCall {
                    id: CallId("c3_0".to_string()),
                    name: "t".to_string(),
                    args: json!({}),
                    raw: None,
                }],
                stop: StopReason::ToolUse,
                served_by: "fake".to_string(),
                usage: fake_usage(),
            },
        },
        respond_reply("done"),
    ]));

    let ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            redact: true,
            inject: vec![InboundDraft {
                origin: Origin::User,
                content: vec![text("note hunter2")],
                labels: Labels::new(),
            }],
            ..FixturePlan::default()
        },
    ));

    let store = Arc::new(MemStore::new());
    let clock = Arc::new(FakeClock::new(1000));

    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("t", tool.clone() as Arc<dyn Tool>, code())
        .unwrap();
    registry
        .extensions
        .add("e1", ext.clone() as Arc<dyn Extension>, code())
        .unwrap();

    let rt = build_runtime(registry, default_models(), clock);

    let mut cfg = base_cfg();
    cfg.names.tools = vec!["t".to_string()];
    cfg.names.extensions = vec!["e1".to_string()];

    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session
        .send(draft_text("my secret is hunter2"), None)
        .await
        .unwrap();
    let status = read_to_settled(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(provider.remaining(), 0);
    assert_eq!(tool.remaining(), 0);

    RedactScenario {
        log,
        provider,
        tool,
        ext,
        status,
    }
}

#[tokio::test]
async fn inbound_redacted() {
    let scenario = run_redact_scenario().await;
    let user: Vec<&Event> = scenario
        .log
        .iter()
        .filter(|e| {
            matches!(
                &e.body,
                EventBody::Inbound {
                    origin: Origin::User,
                    ..
                }
            )
        })
        .collect();
    assert_eq!(user.len(), 1);
    assert_eq!(user[0].seq, 3);
    match &user[0].body {
        EventBody::Inbound { content, .. } => {
            assert_eq!(
                content,
                &[Block::Gone {
                    reason: GoneReason::Redacted,
                }]
            );
        }
        other => panic!("expected Inbound, got {other:?}"),
    }
}

#[tokio::test]
async fn tool_result_redacted() {
    let scenario = run_redact_scenario().await;
    let results: Vec<&Event> = scenario
        .log
        .iter()
        .filter(|e| matches!(&e.body, EventBody::ToolResult { .. }))
        .collect();
    assert_eq!(results.len(), 1);
    match &results[0].body {
        EventBody::ToolResult {
            status, content, ..
        } => {
            assert_eq!(*status, ResultStatus::Ok);
            assert_eq!(
                content,
                &[Block::Gone {
                    reason: GoneReason::Redacted,
                }]
            );
        }
        other => panic!("expected ToolResult, got {other:?}"),
    }
    assert_eq!(scenario.tool.runs().len(), 1);
}

#[tokio::test]
async fn injected_redacted() {
    let scenario = run_redact_scenario().await;
    let injected: Vec<&Event> = scenario
        .log
        .iter()
        .filter(|e| {
            matches!(
                &e.body,
                EventBody::Inbound {
                    origin: Origin::Extension { name },
                    ..
                } if name.as_str() == "e1"
            )
        })
        .collect();
    assert_eq!(injected.len(), 2);
    for event in injected {
        match &event.body {
            EventBody::Inbound { content, .. } => {
                assert_eq!(
                    content,
                    &[Block::Gone {
                        reason: GoneReason::Redacted,
                    }]
                );
            }
            other => panic!("expected Inbound, got {other:?}"),
        }
    }
}

#[tokio::test]
async fn no_secret_in_log_or_requests() {
    let scenario = run_redact_scenario().await;

    let log_json = serde_json::to_string(&scenario.log).unwrap();
    assert!(!log_json.contains("hunter2"));

    let requests = scenario.provider.requests();
    assert_eq!(requests.len(), 2);
    for request in &requests {
        assert!(!request.system.contains("hunter2"));
        assert!(!format!("{:?}", request.messages).contains("hunter2"));
    }

    let mut placeholder_seen = false;
    for message in &requests[1].messages {
        let blocks: &[Block] = match message {
            ModelMessage::Summary { summary, .. } => summary,
            ModelMessage::Inbound { content, .. }
            | ModelMessage::Assistant { content, .. }
            | ModelMessage::ToolResult { content, .. } => content,
        };
        for block in blocks {
            if let Block::Text { text } = block {
                if text == "[content removed by a filter]" {
                    placeholder_seen = true;
                }
            }
        }
    }
    assert!(placeholder_seen);

    let inputs = scenario.ext.persist_inputs();
    assert!(inputs.iter().any(|(source, _)| matches!(
        source,
        ContentSource::Inbound {
            origin: Origin::User
        }
    )));
    assert!(inputs.iter().any(|(source, _)| matches!(
        source,
        ContentSource::Inbound {
            origin: Origin::Extension { name }
        } if name.as_str() == "e1"
    )));
    assert!(inputs.iter().any(|(source, _)| matches!(
        source,
        ContentSource::ToolResult { name, .. } if name.as_str() == "t"
    )));

    assert_eq!(scenario.status, Status::Idle);
}

#[tokio::test]
async fn withheld_when_hook_fails() {
    let ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::BeforePersist],
            ..FixturePlan::default()
        },
    ));
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![]));
    let clock = Arc::new(FakeClock::new(1000));
    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .extensions
        .add("e1", ext as Arc<dyn Extension>, code())
        .unwrap();
    let rt = build_runtime(registry, default_models(), clock);
    let mut cfg = base_cfg();
    cfg.names.extensions = vec!["e1".to_string()];
    let session = rt.start(cfg).await.unwrap();

    let result = session.send(draft_text("my secret is hunter2"), None).await;
    assert_eq!(
        result,
        Err(CallError::Failed(RuntimeError::Withheld {
            message: "extension e1: before_persist failed: fixture e1: before_persist failed"
                .to_string(),
        }))
    );

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 2);
    assert!(!log
        .iter()
        .any(|e| matches!(&e.body, EventBody::Inbound { .. })));
    assert!(provider.requests().is_empty());
    assert_eq!(session.status(), Status::Idle);
}

struct PanicTool;

#[async_trait::async_trait]
impl Tool for PanicTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "t_panic".to_string(),
            description: "t_panic".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: "t_panic".to_string(),
        })
    }

    async fn run(&self, _ctx: ToolCtx, _args: Json) -> ToolOutcome {
        panic!("token hunter2")
    }
}

fn run_tool(name: &str, outcome: ToolOutcome) -> Arc<FakeTool> {
    Arc::new(FakeTool::new(
        name,
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: name.to_string(),
        }),
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::Return { outcome },
        }],
    ))
}

#[tokio::test]
async fn unknown_and_panic_text_is_redacted() {
    let store = Arc::new(MemStore::new());
    let clock = Arc::new(FakeClock::new(1000));

    let t_ok = run_tool(
        "t_ok",
        ToolOutcome::Ok {
            content: vec![text("token hunter2")],
            labels: Labels::new(),
        },
    );
    let t_err = run_tool(
        "t_err",
        ToolOutcome::Error {
            content: vec![text("token hunter2")],
        },
    );
    let t_unknown = run_tool(
        "t_unknown",
        ToolOutcome::Unknown {
            note: "lost token hunter2".to_string(),
        },
    );

    let provider = Arc::new(FakeProvider::new(vec![
        FakeReply::Respond {
            deltas: vec![],
            response: ModelResponse {
                content: vec![
                    Block::ToolCall {
                        id: CallId("p0".to_string()),
                        name: "t_ok".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("p1".to_string()),
                        name: "t_err".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("p2".to_string()),
                        name: "t_unknown".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("p3".to_string()),
                        name: "t_panic".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                ],
                stop: StopReason::ToolUse,
                served_by: "fake".to_string(),
                usage: fake_usage(),
            },
        },
        respond_reply("done"),
    ]));

    let ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            redact: true,
            ..FixturePlan::default()
        },
    ));

    let mut registry = default_registry(store.clone(), provider.clone());
    registry
        .tools
        .add("t_ok", t_ok as Arc<dyn Tool>, code())
        .unwrap();
    registry
        .tools
        .add("t_err", t_err as Arc<dyn Tool>, code())
        .unwrap();
    registry
        .tools
        .add("t_unknown", t_unknown as Arc<dyn Tool>, code())
        .unwrap();
    registry
        .tools
        .add("t_panic", Arc::new(PanicTool) as Arc<dyn Tool>, code())
        .unwrap();
    registry
        .extensions
        .add("e1", ext.clone() as Arc<dyn Extension>, code())
        .unwrap();

    let rt = build_runtime(registry, default_models(), clock);
    let mut cfg = base_cfg();
    cfg.names.tools = vec![
        "t_ok".to_string(),
        "t_err".to_string(),
        "t_unknown".to_string(),
        "t_panic".to_string(),
    ];
    cfg.names.extensions = vec!["e1".to_string()];

    let session = rt.start(cfg).await.unwrap();
    let mut stream = session.subscribe(1);
    session.send(draft_text("go"), None).await.unwrap();
    let mut seen: Vec<Event> = Vec::new();
    let status = loop {
        match tokio::time::timeout(Duration::from_secs(60), stream.next()).await {
            Ok(Some(Ok(Update::Event { event }))) => seen.push(event),
            Ok(Some(Ok(Update::Settled { status }))) => break status,
            other => panic!("expected settled, got {other:?}"),
        }
    };
    assert_eq!(status, Status::Idle);

    let log = store.read(&s1(), 1).await.unwrap();
    assert!(
        !serde_json::to_string(&log).unwrap().contains("hunter2"),
        "the log must not contain the secret"
    );
    assert!(
        !serde_json::to_string(&seen).unwrap().contains("hunter2"),
        "the updates must not contain the secret"
    );
    let requests = provider.requests();
    assert_eq!(requests.len(), 2);
    assert!(!requests[1].system.contains("hunter2"));
    assert!(!format!("{:?}", requests[1].messages).contains("hunter2"));

    let mut call_names: BTreeMap<CallId, String> = BTreeMap::new();
    for event in &log {
        if let EventBody::AssistantMessage { content, .. } = &event.body {
            for block in content {
                if let Block::ToolCall { id, name, .. } = block {
                    call_names.insert(id.clone(), name.clone());
                }
            }
        }
    }
    let mut results: BTreeMap<String, (ResultStatus, Vec<Block>)> = BTreeMap::new();
    for event in &log {
        if let EventBody::ToolResult {
            call,
            status,
            content,
            ..
        } = &event.body
        {
            let name = call_names
                .get(call)
                .unwrap_or_else(|| panic!("no call named {call:?}"));
            results.insert(name.clone(), (*status, content.clone()));
        }
    }
    assert_eq!(results.len(), 4);
    for name in ["t_ok", "t_err"] {
        let (_, content) = results.get(name).expect(name);
        assert_eq!(
            content,
            &vec![Block::Gone {
                reason: GoneReason::Redacted
            }],
            "{name}: redacted blocks"
        );
    }
    for name in ["t_unknown", "t_panic"] {
        let (result_status, content) = results.get(name).expect(name);
        assert_eq!(
            result_status,
            &ResultStatus::Unknown,
            "{name}: still Unknown"
        );
        assert_eq!(
            content,
            &vec![Block::Text {
                text: "[content removed by a filter]".to_string()
            }],
            "{name}: note redacted"
        );
    }

    let sources: Vec<ContentSource> = ext
        .persist_inputs()
        .into_iter()
        .map(|(source, _)| source)
        .collect();
    for name in ["t_unknown", "t_panic"] {
        assert!(
            sources.iter().any(
                |source| matches!(source, ContentSource::ToolResult { name: n, .. } if n == name)
            ),
            "{name}: hook 3 saw this result"
        );
    }
    assert_eq!(provider.remaining(), 0);
}
