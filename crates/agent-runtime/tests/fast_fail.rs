//! #286：让 35 条会卡住 60 秒的变异路径在测试里立刻失败。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::mpsc;
use std::sync::Arc;
use std::thread;
use std::time::Duration;

use serde_json::json;
use tokio::time::timeout;

use agent_kernel::GateOutcome;
use agent_runtime::effects::exec::exec;
use agent_runtime::effects::gate::gate;
use agent_runtime::effects::prepare::prepare;
use agent_runtime::testkit::{
    effect_ctx, emitter, hook_ctx, spawn_session, ExecScript, FakeAction, FakeClock, FakeCompactor,
    FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool, FixedIds, FixtureExt, FixturePlan,
    HookPoint, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, BlobMeta, Block, CallDecision, CallError, CallId, CallInfo, CancelMode, CancelSource,
    Caps, Captured, Compat, Concurrency, Decision, Effect, EffectClass, EffectCtx, Env, EnvError,
    Event, EventBody, ExecCommand, ExecSpec, ExecStatus, ExtSlot, Extension, InboundDraft, Input,
    KeyRef, Labels, Limits, ModelEntry, ModelResponse, Names, Origin, OutputSink, OutputStream,
    Price, Progress, ProgressSink, Reject, ResumeCause, Runtime, RuntimeParts, SecretError,
    Secrets, Seq, SessionConfig, SessionId, Source, State, Status, StopReason, Store, StoreError,
    Table, Timeouts, ToolOutcome, ToolSlot, TruncateLimits, Update, Usage, Verdict, WriterLock,
    KIND_HOOK_FAILED, LOG_VERSION,
};

const WAIT: Duration = Duration::from_secs(2);

fn s1() -> SessionId {
    SessionId("s1".to_string())
}

fn text(s: &str) -> Block {
    Block::Text {
        text: s.to_string(),
    }
}

fn draft(s: &str) -> InboundDraft {
    InboundDraft {
        origin: Origin::User,
        content: vec![text(s)],
        labels: Labels::new(),
    }
}

fn usage0() -> Usage {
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

fn respond_reply(s: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: vec![text(s)],
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage: usage0(),
        },
    }
}

fn started_event_with_limits(limits: Limits) -> Event {
    Event {
        v: LOG_VERSION,
        seq: 1,
        at_ms: 1000,
        body: EventBody::SessionStarted {
            session: s1(),
            root: "/w".to_string(),
            names: Names::default(),
            limits,
            labels: Labels::new(),
        },
    }
}

fn started_event() -> Event {
    started_event_with_limits(Limits::default())
}

fn default_info() -> CallInfo {
    CallInfo {
        concurrency: Concurrency::Shared,
        effect: EffectClass::ReadOnly,
        paths: Vec::new(),
        summary: String::new(),
    }
}

fn assistant_msg(seq: Seq, stop: StopReason, content: Vec<Block>) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1000 + seq,
        body: EventBody::AssistantMessage {
            content,
            stop,
            model: "fake".to_string(),
            upto: seq - 1,
            labels: Labels::new(),
        },
    }
}

fn tool_call(id: &str, name: &str, args: serde_json::Value, raw: Option<String>) -> Block {
    Block::ToolCall {
        id: CallId(id.to_string()),
        name: name.to_string(),
        args,
        raw,
    }
}

fn base_ctx() -> EffectCtx {
    effect_ctx(
        Arc::new(MemEnv::new(PathBuf::from("/w"))),
        Arc::new(MemStore::new()),
    )
}

async fn setup_driver_ctx(
    script: Vec<FakeReply>,
) -> (
    Arc<MemStore>,
    WriterLock,
    Arc<FakeClock>,
    EffectCtx,
    Arc<FakeProvider>,
) {
    let store = Arc::new(MemStore::new());
    store.create(&s1()).await.unwrap();
    let lock = store.lock(&s1()).await.unwrap();
    let clock = Arc::new(FakeClock::new(1000));
    let mut ctx = effect_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store.clone());
    ctx.session = s1();
    let fake = Arc::new(FakeProvider::new(script));
    ctx.provider = fake.clone();
    (store, lock, clock, ctx, fake)
}

async fn spawn_simple(
    script: Vec<FakeReply>,
    limits: Limits,
) -> (Arc<MemStore>, agent_runtime::Session, Arc<FakeProvider>) {
    let (store, lock, clock, ctx, fake) = setup_driver_ctx(script).await;
    let session = spawn_session(
        ctx,
        lock,
        Some(started_event_with_limits(limits)),
        vec![],
        clock,
    )
    .await
    .unwrap();
    (store, session, fake)
}

async fn wait_event_seq(stream: &mut agent_runtime::UpdateStream, want: Seq, name: &str) -> Event {
    timeout(WAIT, async {
        loop {
            match stream.next().await {
                Some(Ok(Update::Event { event })) if event.seq == want => return event,
                Some(Ok(_)) => continue,
                Some(Err(error)) => panic!("{name}: stream error {error:?}"),
                None => panic!("{name}: stream ended before seq {want}"),
            }
        }
    })
    .await
    .unwrap_or_else(|_| panic!("{name}: timed out waiting for event seq {want}"))
}

async fn wait_settled(stream: &mut agent_runtime::UpdateStream, name: &str) -> Status {
    timeout(WAIT, async {
        loop {
            match stream.next().await {
                Some(Ok(Update::Settled { status })) => return status,
                Some(Ok(_)) => continue,
                Some(Err(error)) => panic!("{name}: stream error {error:?}"),
                None => panic!("{name}: stream ended before Settled"),
            }
        }
    })
    .await
    .unwrap_or_else(|_| panic!("{name}: timed out waiting for Settled"))
}

fn tool_slot(name: &str, script: Vec<FakeRun>) -> Arc<BTreeMap<String, ToolSlot>> {
    let (emit, _log) = emitter();
    Arc::new(BTreeMap::from([(
        name.to_string(),
        ToolSlot {
            tool: Arc::new(FakeTool::new(
                name,
                json!({}),
                FakeInspect::Info(default_info()),
                script,
            )),
            emit,
        },
    )]))
}

fn gate_ctx() -> EffectCtx {
    let mut ctx = base_ctx();
    ctx.log = Arc::new(vec![assistant_msg(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": "a.txt"}), None)],
    )]);
    ctx.tools = tool_slot("t", Vec::new());
    ctx
}

fn exec_progress_ctx() -> EffectCtx {
    let mut ctx = base_ctx();
    ctx.log = Arc::new(vec![assistant_msg(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": 1}), None)],
    )]);
    ctx.tools = tool_slot(
        "t",
        vec![FakeRun {
            progress: vec!["real".to_string()],
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("done")],
                    labels: Labels::new(),
                },
            },
        }],
    );
    ctx
}

fn code() -> Source {
    Source::Code {
        package: "test".to_string(),
    }
}

fn model_entry() -> ModelEntry {
    ModelEntry {
        vendor: "fake".to_string(),
        protocol: "fake".to_string(),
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

struct NoSecrets;

impl Secrets for NoSecrets {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Err(SecretError {
            message: "no secrets".to_string(),
        })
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

fn build_runtime(provider: Arc<FakeProvider>) -> Runtime {
    let store = Arc::new(MemStore::new());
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
    let mut models = Table::new();
    models.add("m", model_entry(), code()).unwrap();
    let mut prompts = Table::new();
    prompts.add("system", "SYS".to_string(), code()).unwrap();
    Runtime::new(RuntimeParts {
        registry,
        models,
        prompts,
        clock: Arc::new(FakeClock::new(1000)),
        ids: Arc::new(FixedIds::new(vec![s1()])),
        secrets: Arc::new(NoSecrets),
        diagnostics: None,
        options: agent_runtime::RuntimeOptions {
            ext: BTreeMap::new(),
            abort_grace_ms: 2000,
            truncate: TruncateLimits {
                max_lines: 2000,
                max_bytes: 51200,
            },
        },
    })
}

// ───────────── driver / gate ─────────────

#[tokio::test]
async fn driver_core_send_returns_real_acceptance_seq() {
    let name = "driver_core_send_returns_real_acceptance_seq";
    let (_store, session, _fake) = spawn_simple(vec![respond_reply("ok")], Limits::default()).await;
    let r = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(r, Ok(2), "{name}: send must return the real acceptance seq");
}

#[tokio::test]
async fn driver_core_resume_returns_real_acceptance_seq() {
    let name = "driver_core_resume_returns_real_acceptance_seq";
    let limits = Limits {
        max_steps: Some(0),
        max_cost_micros: None,
    };
    let (_store, session, _fake) = spawn_simple(vec![respond_reply("ok")], limits).await;
    let sent = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(sent, Ok(3), "{name}: budget stop acceptance seq");
    let resumed = timeout(
        WAIT,
        session.resume(ResumeCause::Budget {
            limits: Limits {
                max_steps: Some(10),
                max_cost_micros: None,
            },
        }),
    )
    .await
    .expect(name);
    assert_eq!(
        resumed,
        Ok(4),
        "{name}: resume must return the real acceptance seq"
    );
}

#[tokio::test]
async fn driver_core_command_returns_real_result() {
    let name = "driver_core_command_returns_real_result";
    let (_store, session, _fake) = spawn_simple(vec![], Limits::default()).await;
    let result = timeout(WAIT, session.cancel(CancelMode::Graceful))
        .await
        .expect(name);
    assert_eq!(
        result,
        Err(CallError::Rejected(Reject::NothingRunning)),
        "{name}: command must send the input through the mailbox and return its real result"
    );
}

#[tokio::test]
async fn driver_handle_input_stub_does_not_hang_send() {
    let name = "driver_handle_input_stub_does_not_hang_send";
    let (store, session, _fake) = spawn_simple(vec![respond_reply("ok")], Limits::default()).await;
    let r = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .unwrap_or_else(|_| panic!("{name}: send hung because handle_input did not reply"));
    assert_eq!(r, Ok(2), "{name}: send acceptance seq");
    let log = store.read(&s1(), 1).await.unwrap();
    assert!(
        log.iter()
            .any(|event| event.seq == 2 && matches!(event.body, EventBody::Inbound { .. })),
        "{name}: Inbound must be handled and persisted"
    );
}

#[tokio::test]
async fn driver_accept_batch_stub_persists_inbound() {
    let name = "driver_accept_batch_stub_persists_inbound";
    let (store, session, _fake) = spawn_simple(vec![respond_reply("ok")], Limits::default()).await;
    let r = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(
        r,
        Ok(2),
        "{name}: accept_batch must persist events and advance last_seq"
    );
    let log = store.read(&s1(), 1).await.unwrap();
    assert!(
        log.get(1)
            .is_some_and(|event| matches!(event.body, EventBody::Inbound { .. })),
        "{name}: accept_batch must append the accepted batch: {log:?}"
    );
}

#[tokio::test]
async fn driver_publish_stub_publishes_to_subscriber() {
    let name = "driver_publish_stub_publishes_to_subscriber";
    let (_store, session, _fake) = spawn_simple(vec![respond_reply("ok")], Limits::default()).await;
    let mut stream = session.subscribe(1);
    let r = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(r, Ok(2), "{name}");
    let event = wait_event_seq(&mut stream, 2, name).await;
    assert!(
        matches!(event.body, EventBody::Inbound { .. }),
        "{name}: publish must extend snapshot and broadcast events"
    );
}

#[tokio::test]
async fn driver_publish_delete_not_keeps_hook_failed_custom_event() {
    let name = "driver_publish_delete_not_keeps_hook_failed_custom_event";
    let (store, lock, clock, mut ctx, _fake) = setup_driver_ctx(vec![respond_reply("ok")]).await;
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::OnEvent],
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1,
        timeout_ms: 30000,
    }]);
    let session = spawn_session(ctx, lock, Some(started_event()), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let r = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(
        r,
        Ok(4),
        "{name}: the hook_failed Custom event must be persisted and folded"
    );
    let inbound = wait_event_seq(&mut stream, 3, name).await;
    assert!(matches!(inbound.body, EventBody::Inbound { .. }), "{name}");
    let custom = wait_event_seq(&mut stream, 4, name).await;
    assert!(
        matches!(
            &custom.body,
            EventBody::Custom { owner, kind, .. }
                if owner == "runtime" && kind == KIND_HOOK_FAILED
        ),
        "{name}: the hook_failed Custom event must be broadcast: {:?}",
        custom.body
    );
    let log = store.read(&s1(), 1).await.unwrap();
    assert!(
        log.iter().any(|event| event.seq == 4
            && matches!(
                &event.body,
                EventBody::Custom { owner, kind, .. }
                    if owner == "runtime" && kind == KIND_HOOK_FAILED
            )),
        "{name}: the hook_failed Custom event must be in the store log"
    );
}

#[tokio::test]
async fn driver_dispatch_effects_stub_runs_model_effect() {
    let name = "driver_dispatch_effects_stub_runs_model_effect";
    let (_store, session, _fake) = spawn_simple(vec![respond_reply("ok")], Limits::default()).await;
    let mut stream = session.subscribe(1);
    let r = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(r, Ok(2), "{name}");
    let event = wait_event_seq(&mut stream, 3, name).await;
    assert!(
        matches!(event.body, EventBody::AssistantMessage { .. }),
        "{name}: dispatch_effects must run the model effect"
    );
}

#[tokio::test]
async fn driver_settle_stub_emits_settled() {
    let name = "driver_settle_stub_emits_settled";
    let (_store, session, _fake) = spawn_simple(vec![respond_reply("ok")], Limits::default()).await;
    let mut stream = session.subscribe(1);
    let r = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(r, Ok(2), "{name}");
    let status = wait_settled(&mut stream, name).await;
    assert_eq!(status, Status::Idle, "{name}: settle must emit Settled");
}

#[tokio::test]
async fn driver_settle_delete_not_marks_subscription_settled() {
    let name = "driver_settle_delete_not_marks_subscription_settled";
    let (_store, session, _fake) = spawn_simple(vec![], Limits::default()).await;
    let stream = session.subscribe(1);
    assert_eq!(
        stream.settled(),
        Some(&Status::Idle),
        "{name}: settle must clear owed even when the inbox is empty"
    );
}

#[tokio::test]
async fn gate_one_raw_edited_call_is_not_invalid() {
    let name = "gate_one_raw_edited_call_is_not_invalid";
    let mut ctx = gate_ctx();
    ctx.log = Arc::new(vec![
        assistant_msg(
            3,
            StopReason::ToolUse,
            vec![tool_call(
                "c3_0",
                "t",
                json!({"p": "a.txt"}),
                Some("not json".to_string()),
            )],
        ),
        Event {
            v: LOG_VERSION,
            seq: 4,
            at_ms: 1004,
            body: EventBody::Resumed {
                cause: ResumeCause::Approval {
                    of: 3,
                    decisions: vec![CallDecision {
                        call: CallId("c3_0".to_string()),
                        decision: Decision::Approve {
                            edited_args: Some(json!({"p": "b.txt"})),
                        },
                    }],
                },
            },
        },
    ]);
    let result = timeout(
        WAIT,
        gate(
            ctx,
            Effect::Gate {
                epoch: 3,
                calls: vec![CallId("c3_0".to_string())],
                approved: vec![CallId("c3_0".to_string())],
            },
        ),
    )
    .await
    .expect(name);
    match result {
        Input::Gated { outcomes, .. } => {
            assert_eq!(outcomes.len(), 1, "{name}");
            assert!(
                matches!(outcomes[0].outcome, GateOutcome::Allow { .. }),
                "{name}: edited raw call must proceed, got {:?}",
                outcomes[0].outcome
            );
        }
        other => panic!("{name}: expected Gated, got {other:?}"),
    }
}

#[tokio::test]
async fn gate_summarize_delete_not_keeps_ask() {
    let name = "gate_summarize_delete_not_keeps_ask";
    let mut ctx = gate_ctx();
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            verdict: Some(Verdict::Ask {
                reason: "check".to_string(),
            }),
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1,
        timeout_ms: 30000,
    }]);
    let result = timeout(
        WAIT,
        gate(
            ctx,
            Effect::Gate {
                epoch: 3,
                calls: vec![CallId("c3_0".to_string())],
                approved: vec![],
            },
        ),
    )
    .await
    .expect(name);
    match result {
        Input::Gated { outcomes, .. } => {
            assert!(
                matches!(
                    &outcomes[0].outcome,
                    GateOutcome::Ask { reason, .. } if reason == "check"
                ),
                "{name}: a non-empty ask list must produce Ask, got {:?}",
                outcomes[0].outcome
            );
        }
        other => panic!("{name}: expected Gated, got {other:?}"),
    }
}

#[tokio::test]
async fn gate_find_call_missing_returns_none_fast() {
    let name = "gate_find_call_missing_returns_none_fast";
    let absent = timeout(
        WAIT,
        gate(
            gate_ctx(),
            Effect::Gate {
                epoch: 3,
                calls: vec![CallId("c9_9".to_string())],
                approved: vec![],
            },
        ),
    )
    .await
    .expect(name);
    match absent {
        Input::Gated { outcomes, .. } => {
            assert_eq!(outcomes.len(), 1, "{name}");
            assert!(
                matches!(
                    &outcomes[0].outcome,
                    GateOutcome::Invalid { error } if error == "unknown call: c9_9"
                ),
                "{name}: a missing call must be Invalid, got {:?}",
                outcomes[0].outcome
            );
        }
        other => panic!("{name}: expected Gated, got {other:?}"),
    }
    let present = timeout(
        WAIT,
        gate(
            gate_ctx(),
            Effect::Gate {
                epoch: 3,
                calls: vec![CallId("c3_0".to_string())],
                approved: vec![],
            },
        ),
    )
    .await
    .expect(name);
    match present {
        Input::Gated { outcomes, .. } => {
            assert!(
                matches!(outcomes[0].outcome, GateOutcome::Allow { .. }),
                "{name}: find_call must find the logged call, got {:?}",
                outcomes[0].outcome
            );
        }
        other => panic!("{name}: expected Gated, got {other:?}"),
    }
}

// ───────────── runtime / handles / exec / prepare ─────────────

#[tokio::test]
async fn handles_clamp_capacity_keeps_two_output_slots() {
    let name = "handles_clamp_capacity_keeps_two_output_slots";
    let (sink, mut rx) = OutputSink::channel(2);
    timeout(WAIT, sink.output(OutputStream::Stdout, b"a".to_vec()))
        .await
        .unwrap_or_else(|_| panic!("{name}: first output blocked"));
    timeout(WAIT, sink.output(OutputStream::Stdout, b"b".to_vec()))
        .await
        .unwrap_or_else(|_| {
            panic!("{name}: second output blocked; clamp_capacity must keep 2 slots")
        });
    drop(sink);
    let first = timeout(WAIT, rx.recv()).await.expect(name);
    let second = timeout(WAIT, rx.recv()).await.expect(name);
    assert_eq!(first, Some((OutputStream::Stdout, b"a".to_vec())), "{name}");
    assert_eq!(
        second,
        Some((OutputStream::Stdout, b"b".to_vec())),
        "{name}"
    );
}

#[tokio::test]
async fn handles_lossy_capacity_never_zero() {
    let name = "handles_lossy_capacity_never_zero";
    let (sink, mut rx) = ProgressSink::channel(1);
    sink.output("x");
    let got = timeout(WAIT, rx.recv()).await.expect(name);
    assert_eq!(
        got,
        Some("x".to_string()),
        "{name}: lossy_capacity must be positive"
    );
}

#[tokio::test]
async fn handles_output_sink_output_delivers_chunk() {
    let name = "handles_output_sink_output_delivers_chunk";
    let (sink, mut rx) = OutputSink::channel(1);
    timeout(WAIT, sink.output(OutputStream::Stdout, b"chunk".to_vec()))
        .await
        .expect(name);
    drop(sink);
    let got = timeout(WAIT, rx.recv()).await.expect(name);
    assert_eq!(
        got,
        Some((OutputStream::Stdout, b"chunk".to_vec())),
        "{name}: OutputSink::output must send the chunk"
    );
}

#[tokio::test]
async fn handles_progress_recv_returns_actual_not_empty() {
    let name = "handles_progress_recv_returns_actual_not_empty";
    let (sink, mut rx) = ProgressSink::channel(1);
    sink.output("real");
    drop(sink);
    let got = timeout(WAIT, rx.recv()).await.expect(name);
    assert_eq!(
        got,
        Some("real".to_string()),
        "{name}: ProgressReceiver::recv must return the sent text, not an empty string"
    );
}

#[tokio::test]
async fn handles_progress_recv_returns_actual_not_xyzzy() {
    let name = "handles_progress_recv_returns_actual_not_xyzzy";
    let (sink, mut rx) = ProgressSink::channel(1);
    sink.output("real");
    drop(sink);
    let got = timeout(WAIT, rx.recv()).await.expect(name);
    assert_eq!(
        got,
        Some("real".to_string()),
        "{name}: ProgressReceiver::recv must return the sent text, not xyzzy"
    );
}

#[tokio::test]
async fn runtime_session_send_returns_real_acceptance_seq() {
    let name = "runtime_session_send_returns_real_acceptance_seq";
    let provider = Arc::new(FakeProvider::new(vec![respond_reply("hello")]));
    let rt = build_runtime(provider);
    let session = rt.start(base_cfg()).await.unwrap();
    let r = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(
        r,
        Ok(3),
        "{name}: Session::send must return the real acceptance seq"
    );
}

#[tokio::test]
async fn runtime_session_resume_returns_real_acceptance_seq() {
    let name = "runtime_session_resume_returns_real_acceptance_seq";
    let provider = Arc::new(FakeProvider::new(vec![respond_reply("ok")]));
    let rt = build_runtime(provider);
    let mut cfg = base_cfg();
    cfg.limits = Limits {
        max_steps: Some(0),
        max_cost_micros: None,
    };
    let session = rt.start(cfg).await.unwrap();
    let sent = timeout(WAIT, session.send(draft("hi"), None))
        .await
        .expect(name);
    assert_eq!(sent, Ok(4), "{name}: budget stop acceptance seq");
    let resumed = timeout(
        WAIT,
        session.resume(ResumeCause::Budget {
            limits: Limits {
                max_steps: Some(10),
                max_cost_micros: None,
            },
        }),
    )
    .await
    .expect(name);
    assert_eq!(
        resumed,
        Ok(5),
        "{name}: Session::resume must return the real acceptance seq"
    );
}

fn assert_exec_progress_forwarded(
    name: &str,
    update: Result<Update, tokio::sync::broadcast::error::RecvError>,
) {
    match update {
        Ok(Update::Progress {
            progress: Progress::ToolOutput { call, text: chunk },
        }) => {
            assert_eq!(call, CallId("c3_0".to_string()), "{name}: call id");
            assert_eq!(
                chunk, "real",
                "{name}: recv_progress must forward the tool's real progress text"
            );
        }
        other => panic!("{name}: expected ToolOutput, got {other:?}"),
    }
}

async fn exec_progress_test(name: &str) {
    let ctx = exec_progress_ctx();
    let mut rx = ctx.updates.subscribe();
    let result = timeout(
        WAIT,
        exec(
            ctx,
            Effect::Exec {
                call: CallId("c3_0".to_string()),
            },
        ),
    )
    .await
    .unwrap_or_else(|_| panic!("{name}: exec timed out"));
    assert!(
        matches!(result, Input::ToolDone { .. }),
        "{name}: expected ToolDone, got {result:?}"
    );
    let update = timeout(WAIT, rx.recv())
        .await
        .unwrap_or_else(|_| panic!("{name}: no progress update within timeout"));
    assert_exec_progress_forwarded(name, update);
}

#[tokio::test]
async fn exec_recv_progress_forwards_real_text_not_none() {
    exec_progress_test("exec_recv_progress_forwards_real_text_not_none").await;
}

#[tokio::test]
async fn exec_recv_progress_forwards_real_text_not_empty() {
    exec_progress_test("exec_recv_progress_forwards_real_text_not_empty").await;
}

#[tokio::test]
async fn exec_recv_progress_forwards_real_text_not_xyzzy() {
    exec_progress_test("exec_recv_progress_forwards_real_text_not_xyzzy").await;
}

#[tokio::test]
async fn prepare_run_hooks_returns_injected_drafts() {
    let name = "prepare_run_hooks_returns_injected_drafts";
    let injected = draft("inj");
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            inject: vec![injected.clone()],
            ..FixturePlan::default()
        },
    ));
    let mut ctx = base_ctx();
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1,
        timeout_ms: 30000,
    }]);
    let result = timeout(
        WAIT,
        prepare(
            ctx,
            Effect::Prepare {
                epoch: 2,
                force: false,
                cuts: vec![2],
            },
        ),
    )
    .await
    .expect(name);
    match result {
        Input::Prepared { injected, .. } => {
            assert_eq!(
                injected.len(),
                1,
                "{name}: run_hooks must return the extension's injected draft"
            );
            assert_eq!(
                injected[0].origin,
                Origin::Extension {
                    name: "e1".to_string()
                },
                "{name}"
            );
            assert_eq!(injected[0].content, vec![text("inj")], "{name}");
        }
        other => panic!("{name}: expected Prepared, got {other:?}"),
    }
}

#[tokio::test]
async fn prepare_ingest_injected_keeps_redacted_draft() {
    let name = "prepare_ingest_injected_keeps_redacted_draft";
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            inject: vec![draft("secret")],
            redact: true,
            ..FixturePlan::default()
        },
    ));
    let mut ctx = base_ctx();
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1,
        timeout_ms: 30000,
    }]);
    let result = timeout(
        WAIT,
        prepare(
            ctx,
            Effect::Prepare {
                epoch: 2,
                force: false,
                cuts: vec![2],
            },
        ),
    )
    .await
    .expect(name);
    match result {
        Input::Prepared { injected, .. } => {
            assert_eq!(
                injected.len(),
                1,
                "{name}: ingest_injected must not drop injected drafts"
            );
            assert_eq!(
                injected[0].content,
                vec![Block::Gone {
                    reason: agent_runtime::GoneReason::Redacted
                }],
                "{name}: injected content must pass through ingest"
            );
        }
        other => panic!("{name}: expected Prepared, got {other:?}"),
    }
}

// ───────────── testkit ─────────────

fn put_blob_hash_within(name: &str, bytes: &'static [u8]) -> String {
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        let runtime = tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .unwrap();
        let result = runtime.block_on(async {
            let store = MemStore::new();
            let id = s1();
            store.create(&id).await.unwrap();
            store
                .put_blob(
                    &id,
                    bytes,
                    BlobMeta {
                        media_type: "text/plain".to_string(),
                    },
                )
                .await
                .map(|blob| blob.hash)
        });
        let _ = tx.send(result);
    });
    rx.recv_timeout(WAIT)
        .unwrap_or_else(|_| panic!("{name}: sha256 padding did not finish within timeout"))
        .unwrap_or_else(|error| panic!("{name}: put_blob failed: {error:?}"))
}

#[tokio::test]
async fn mem_store_sha256_padding_modulo_not_division() {
    let name = "mem_store_sha256_padding_modulo_not_division";
    let hash = put_blob_hash_within(name, b"abc");
    assert_eq!(
        hash, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        "{name}: sha256 padding must use modulo"
    );
}

#[tokio::test]
async fn mem_store_sha256_padding_modulo_not_addition() {
    let name = "mem_store_sha256_padding_modulo_not_addition";
    let hash = put_blob_hash_within(name, b"abc");
    assert_eq!(
        hash, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        "{name}: sha256 padding must use modulo"
    );
}

#[tokio::test]
async fn mem_store_fail_append_injects_io_error() {
    let name = "mem_store_fail_append_injects_io_error";
    let store = MemStore::new();
    let id = s1();
    store.create(&id).await.unwrap();
    store.fail_append(1);
    let result = timeout(WAIT, store.append(&id, 0, &[started_event()]))
        .await
        .expect(name);
    match result {
        Err(StoreError::Io { message }) => assert_eq!(
            message, "MemStore: injected append failure",
            "{name}: fail_append must inject the documented Io error"
        ),
        other => panic!("{name}: expected injected Io error, got {other:?}"),
    }
}

#[tokio::test]
async fn mem_store_fail_append_positive_n_still_injects() {
    let name = "mem_store_fail_append_positive_n_still_injects";
    let store = MemStore::new();
    let id = s1();
    store.create(&id).await.unwrap();
    store.fail_append(0);
    assert_eq!(
        timeout(WAIT, store.append(&id, 0, &[started_event()]))
            .await
            .expect(name),
        Ok(()),
        "{name}: fail_append(0) must disable injection"
    );
    store.fail_append(1);
    let result = timeout(WAIT, store.append(&id, 1, &[])).await.expect(name);
    assert!(
        matches!(&result, Err(StoreError::Io { message }) if message == "MemStore: injected append failure"),
        "{name}: fail_append(1) must inject, got {result:?}"
    );
}

#[tokio::test]
async fn mem_store_append_stub_persists_events() {
    let name = "mem_store_append_stub_persists_events";
    let store = MemStore::new();
    let id = s1();
    store.create(&id).await.unwrap();
    let event = started_event();
    assert_eq!(
        timeout(WAIT, store.append(&id, 0, std::slice::from_ref(&event)))
            .await
            .expect(name),
        Ok(()),
        "{name}"
    );
    let log = timeout(WAIT, store.read(&id, 1))
        .await
        .expect(name)
        .unwrap();
    assert_eq!(
        log,
        vec![event],
        "{name}: MemStore::append must actually store the batch"
    );
}

fn exec_spec() -> ExecSpec {
    ExecSpec {
        command: ExecCommand::Shell {
            command: "echo".to_string(),
        },
        cwd: None,
        pass_env: Vec::new(),
        timeout_ms: None,
        stdin: None,
    }
}

fn exec_status(head: &[u8], tail: &[u8]) -> ExecStatus {
    ExecStatus {
        code: Some(0),
        timed_out: false,
        cancelled: false,
        output: Captured {
            head: head.to_vec(),
            tail: tail.to_vec(),
            total_bytes: (head.len() + tail.len()) as u64,
        },
    }
}

#[tokio::test]
async fn mem_env_push_exec_delete_not_keeps_nonempty_segments() {
    let name = "mem_env_push_exec_delete_not_keeps_nonempty_segments";
    let env = MemEnv::new(PathBuf::from("/w"));
    let status = exec_status(b"head", b"tail");
    env.push_exec(status.clone());
    let (sink, mut rx) = OutputSink::channel(4);
    let result = timeout(
        WAIT,
        env.exec(exec_spec(), sink, CancelSource::new().token()),
    )
    .await
    .unwrap_or_else(|_| panic!("{name}: exec timed out"));
    assert_eq!(
        result,
        Ok(status),
        "{name}: exec returns the scripted status"
    );
    let first = timeout(WAIT, rx.recv()).await.expect(name);
    assert_eq!(
        first,
        Some((OutputStream::Stdout, b"head".to_vec())),
        "{name}: push_exec must keep non-empty head"
    );
    let second = timeout(WAIT, rx.recv()).await.expect(name);
    assert_eq!(
        second,
        Some((OutputStream::Stdout, b"tail".to_vec())),
        "{name}: push_exec must keep non-empty tail"
    );
}

#[tokio::test]
async fn mem_env_send_segments_delivers_scripted_segments() {
    let name = "mem_env_send_segments_delivers_scripted_segments";
    let env = MemEnv::new(PathBuf::from("/w"));
    let status = exec_status(b"", b"");
    env.push_script(ExecScript::Finish {
        segments: vec![(OutputStream::Stdout, b"chunk".to_vec())],
        status: status.clone(),
    });
    let (sink, mut rx) = OutputSink::channel(2);
    let result = timeout(
        WAIT,
        env.exec(exec_spec(), sink, CancelSource::new().token()),
    )
    .await
    .unwrap_or_else(|_| panic!("{name}: exec timed out"));
    assert_eq!(result, Ok(status), "{name}");
    let got = timeout(WAIT, rx.recv()).await.expect(name);
    assert_eq!(
        got,
        Some((OutputStream::Stdout, b"chunk".to_vec())),
        "{name}: send_segments must forward every scripted segment"
    );
}

#[tokio::test]
async fn fixture_ext_before_model_returns_planned_inject() {
    let name = "fixture_ext_before_model_returns_planned_inject";
    let planned = vec![draft("planned")];
    let ext = FixtureExt::new(
        "e1",
        FixturePlan {
            inject: planned.clone(),
            ..FixturePlan::default()
        },
    );
    let hook = hook_ctx(State::new(), Arc::new(MemEnv::new(PathBuf::from("/w"))));
    let got = timeout(WAIT, ext.before_model(&hook)).await.expect(name);
    assert_eq!(
        got,
        Ok(planned),
        "{name}: before_model must return the plan's injected drafts"
    );
}
