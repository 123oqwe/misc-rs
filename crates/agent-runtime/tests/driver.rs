//! 驱动循环（4.3、R9、R13、RT7、RT8）：经 `testkit::spawn_session` 起会话，用真内核和真执行器，
//! 检查收信 → decide → 落盘 → 折叠 → 发布（订阅方、钩子 4）→ 派发 effect → 停稳，以及落盘失败和 panic 时的收尾。

use std::collections::{BTreeMap, BTreeSet};
use std::ops::Range;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Duration;

use serde_json::json;

use agent_runtime::testkit::{
    effect_ctx, emitter, spawn_session, DiagLog, FakeAction, FakeClock, FakeInspect, FakeProvider,
    FakeReply, FakeRun, FakeTool, FixtureExt, FixturePlan, HookPoint, MemEnv, MemStore,
};
use agent_runtime::{
    Access, Block, CallId, CallInfo, CancelMode, CancelToken, Clock, Concurrency, DirEntry,
    EffectClass, Env, EnvError, Event, EventBody, ExecSpec, ExecStatus, ExtError, ExtSlot,
    Extension, FailClass, FileMeta, HookCtx, InboundDraft, Json, Labels, ModelError, ModelRequest,
    Names, Origin, OutputSink, PathAccess, Provider, Reject, ResultStatus, ResumeCause, Seq,
    SessionId, Status, StopCause, StopReason, Store, Tool, ToolCtx, ToolOutcome, ToolSlot,
    ToolSpec, Update, Usage, WriterLock, LOG_VERSION,
};

/// 会话编号。
fn s1() -> SessionId {
    SessionId("s1".to_string())
}

/// 空的内存 Store。
fn mem_store() -> Arc<MemStore> {
    Arc::new(MemStore::new())
}

/// 根目录是 `/w` 的假 Env。
fn mem_env() -> Arc<dyn agent_runtime::Env> {
    Arc::new(MemEnv::new(PathBuf::from("/w")))
}

/// 一条文字。
fn text(s: &str) -> Block {
    Block::Text {
        text: s.to_string(),
    }
}

/// 一份用量。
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

/// 一条文字回答。
fn respond(text: &str) -> agent_runtime::ModelResponse {
    agent_runtime::ModelResponse {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        stop: StopReason::EndTurn,
        served_by: "fake".to_string(),
        usage: fake_usage(),
    }
}

/// 第一条事件 `SessionStarted`。
fn started_event(seq: Seq) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1000,
        body: EventBody::SessionStarted {
            session: s1(),
            root: "/w".to_string(),
            names: Names::default(),
            limits: Default::default(),
            labels: Labels::new(),
        },
    }
}

/// 一条用户消息。
fn user_msg(text: &str) -> InboundDraft {
    InboundDraft {
        origin: Origin::User,
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        labels: Labels::new(),
    }
}

/// 建会话、拿锁、造时钟和上下文（`started` 不填）。
async fn setup() -> (
    Arc<MemStore>,
    WriterLock,
    Arc<dyn Clock>,
    agent_runtime::EffectCtx,
) {
    let store = mem_store();
    store.create(&s1()).await.unwrap();
    let lock = store.lock(&s1()).await.unwrap();
    let clock = Arc::new(FakeClock::new(1000));
    let mut ctx = effect_ctx(mem_env(), store.clone());
    ctx.session = s1();
    (store, lock, clock, ctx)
}

/// 让出直到 `cond` 为真。
async fn wait_until(mut cond: impl FnMut() -> bool) {
    for _ in 0..100_000 {
        if cond() {
            return;
        }
        tokio::task::yield_now().await;
    }
    panic!("condition never became true");
}

/// 从订阅流取一条更新，套超时避免挂住。
async fn next_update(
    stream: &mut agent_runtime::UpdateStream,
) -> Option<Result<Update, agent_runtime::RuntimeError>> {
    match tokio::time::timeout(Duration::from_secs(60), stream.next()).await {
        Ok(result) => result,
        Err(_) => panic!("stream read timed out"),
    }
}

/// 从订阅流取一条事件。
async fn next_event(stream: &mut agent_runtime::UpdateStream) -> Event {
    match next_update(stream).await {
        Some(Ok(Update::Event { event })) => event,
        other => panic!("expected event, got {other:?}"),
    }
}

/// 从订阅流取一条 `Settled`。
async fn next_settled(stream: &mut agent_runtime::UpdateStream) -> Status {
    match next_update(stream).await {
        Some(Ok(Update::Settled { status })) => status,
        other => panic!("expected settled, got {other:?}"),
    }
}

/// 从订阅流取到 `Settled` 为止，返回中途的事件。
async fn read_to_settled(stream: &mut agent_runtime::UpdateStream) -> (Vec<Event>, Status) {
    let mut events = Vec::new();
    loop {
        match next_update(stream).await {
            Some(Ok(Update::Event { event })) => events.push(event),
            Some(Ok(Update::Settled { status })) => return (events, status),
            other => panic!("expected settled, got {other:?}"),
        }
    }
}

/// 造一个照脚本回答的 Provider，返回句柄。
fn provider(script: Vec<FakeReply>) -> Arc<FakeProvider> {
    Arc::new(FakeProvider::new(script))
}

/// 一次回答一条文字的脚本。
fn respond_reply(text: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: respond(text),
    }
}

struct BarrierTool {
    barrier: Arc<tokio::sync::Barrier>,
}

#[async_trait::async_trait]
impl Tool for BarrierTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "t".to_string(),
            description: "t".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "t".to_string(),
        })
    }

    async fn run(&self, _ctx: ToolCtx, _args: Json) -> ToolOutcome {
        match tokio::time::timeout(Duration::from_secs(3), self.barrier.wait()).await {
            Ok(_) => ToolOutcome::Ok {
                content: vec![text("r")],
                labels: Labels::new(),
            },
            Err(_) => ToolOutcome::Error {
                content: vec![text("barrier timeout")],
            },
        }
    }
}

struct CounterTool {
    current: Arc<AtomicUsize>,
    max: Arc<AtomicUsize>,
}

#[async_trait::async_trait]
impl Tool for CounterTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "w".to_string(),
            description: "w".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let p = args["p"].as_str().unwrap_or("").to_string();
        Ok(CallInfo {
            concurrency: Concurrency::Keyed { key: p },
            effect: EffectClass::LocalWrite,
            paths: Vec::new(),
            summary: "w".to_string(),
        })
    }

    async fn run(&self, _ctx: ToolCtx, _args: Json) -> ToolOutcome {
        let now = self.current.fetch_add(1, Ordering::SeqCst) + 1;
        self.max.fetch_max(now, Ordering::SeqCst);
        for _ in 0..50 {
            tokio::task::yield_now().await;
        }
        self.current.fetch_sub(1, Ordering::SeqCst);
        ToolOutcome::Ok {
            content: vec![text("r")],
            labels: Labels::new(),
        }
    }
}

// ───────────────────────────── 用例 ─────────────────────────────

#[tokio::test]
async fn plain_chat_golden() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let r = session.send(user_msg("hi"), None).await;
    assert_eq!(r, Ok(2));

    assert!(matches!(
        next_event(&mut stream).await.body,
        EventBody::SessionStarted { .. }
    ));
    assert!(matches!(
        next_event(&mut stream).await.body,
        EventBody::Inbound { .. }
    ));
    let assistant = next_event(&mut stream).await;
    assert_eq!(assistant.seq, 3);
    match assistant.body {
        EventBody::AssistantMessage { upto, .. } => assert_eq!(upto, 2),
        other => panic!("expected AssistantMessage, got {other:?}"),
    }
    assert!(matches!(
        next_event(&mut stream).await.body,
        EventBody::Usage(_)
    ));
    assert_eq!(next_settled(&mut stream).await, Status::Idle);

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(
        log.iter().map(|e| e.seq).collect::<Vec<_>>(),
        vec![1, 2, 3, 4]
    );
    assert_eq!(fake.remaining(), 0);
}

#[tokio::test]
async fn publish_then_hook4_then_effects() {
    let (_, lock, clock, mut ctx) = setup().await;
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1.clone(),
        timeout_ms: 30000,
    }]);
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);
    assert_eq!(
        e1.hook_calls(),
        vec![
            HookPoint::OnEvent,
            HookPoint::BeforePersist,
            HookPoint::OnEvent,
            HookPoint::BeforeModel,
            HookPoint::OnEvent,
            HookPoint::OnEvent,
        ]
    );
    assert_eq!(
        e1.seen().iter().map(|e| e.seq).collect::<Vec<_>>(),
        vec![1, 2, 3, 4]
    );
}

#[tokio::test(start_paused = true)]
async fn hook4_blocks_and_hook_failed_once() {
    let (store, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            hang: vec![HookPoint::OnEvent],
            ..Default::default()
        },
    ));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1.clone(),
        timeout_ms: 1000,
    }]);
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    ctx.diagnostics = Some(diag.clone());
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let send_task = tokio::spawn({
        let session = session.clone();
        async move { session.send(user_msg("hi"), None).await }
    });

    for want_seq in 1..=8 {
        let event = next_event(&mut stream).await;
        assert_eq!(event.seq, want_seq);
        if want_seq == 3 {
            assert!(!e1.hook_calls().contains(&HookPoint::BeforeModel));
        }
    }
    assert_eq!(next_settled(&mut stream).await, Status::Idle);
    assert_eq!(send_task.await.unwrap(), Ok(4));

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 8);
    assert!(matches!(log[0].body, EventBody::SessionStarted { .. }));
    assert!(matches!(log[1].body, EventBody::Custom { .. }));
    match &log[2].body {
        EventBody::Inbound { .. } => {}
        other => panic!("expected Inbound, got {other:?}"),
    }
    assert!(diag
        .lines()
        .iter()
        .any(|l| l == "hook e1 on_event failed in 1000 ms: timed out after 1000 ms"));
}

#[tokio::test]
async fn settled_each_input_and_dup_request() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let r1 = session.send(user_msg("hi"), Some("r1".to_string())).await;
    assert_eq!(r1, Ok(2));
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);

    let r2 = session.send(user_msg("hi"), Some("r1".to_string())).await;
    assert_eq!(r2, Ok(4));
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 4);
    assert_eq!(fake.requests().len(), 1);
}

#[tokio::test(start_paused = true)]
async fn no_settled_for_rejected_alone() {
    let (store, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    ctx.diagnostics = Some(diag.clone());
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let r = session.send(user_msg("hi"), None).await;
    assert_eq!(r, Ok(2));
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);

    let c = session.cancel(CancelMode::Graceful).await;
    assert_eq!(
        c,
        Err(agent_runtime::CallError::Rejected(Reject::NothingRunning))
    );
    let r2 = session.resume(ResumeCause::Continue).await;
    assert_eq!(
        r2,
        Err(agent_runtime::CallError::Rejected(Reject::NothingToResume))
    );

    assert!(
        tokio::time::timeout(Duration::from_millis(10), stream.next())
            .await
            .is_err()
    );
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 4);
    let lines = diag.lines();
    assert!(lines
        .iter()
        .any(|l| l == "input rejected Cancel: NothingRunning"));
    assert!(lines
        .iter()
        .any(|l| l == "input rejected Resume: NothingToResume"));
}

#[tokio::test]
async fn tool_wave() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![
        FakeReply::Respond {
            deltas: vec![],
            response: agent_runtime::ModelResponse {
                content: vec![Block::ToolCall {
                    id: CallId("c3_0".to_string()),
                    name: "t".to_string(),
                    args: json!({"p": 1}),
                    raw: None,
                }],
                stop: StopReason::ToolUse,
                served_by: "fake".to_string(),
                usage: fake_usage(),
            },
        },
        respond_reply("ok"),
    ]);
    ctx.provider = fake.clone();
    let (emit, _log) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "t".to_string(),
        }),
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("r")],
                    labels: Labels::new(),
                },
            },
        }],
    ));
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: tool.clone(),
            emit,
        },
    )]));

    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);
    assert!(
        tokio::time::timeout(Duration::from_millis(200), stream.next())
            .await
            .is_err()
    );

    assert_eq!(
        tool.runs(),
        vec![(CallId("c3_0".to_string()), json!({"p": 1}))]
    );
    let log = store.read(&s1(), 1).await.unwrap();
    let kinds: Vec<String> = log
        .iter()
        .map(|e| match &e.body {
            EventBody::SessionStarted { .. } => "SessionStarted".to_string(),
            EventBody::Inbound { .. } => "Inbound".to_string(),
            EventBody::AssistantMessage { content, .. } => {
                if content.iter().any(|b| matches!(b, Block::ToolCall { .. })) {
                    "AssistantMessage(ToolCall)".to_string()
                } else {
                    "AssistantMessage".to_string()
                }
            }
            EventBody::Usage(_) => "Usage".to_string(),
            EventBody::ToolStarted { call, .. } => format!("ToolStarted({})", call.0),
            EventBody::ToolResult { call, .. } => format!("ToolResult({})", call.0),
            other => format!("{other:?}"),
        })
        .collect();
    assert_eq!(
        kinds,
        vec![
            "SessionStarted",
            "Inbound",
            "AssistantMessage(ToolCall)",
            "Usage",
            "ToolStarted(c3_0)",
            "ToolResult(c3_0)",
            "AssistantMessage",
            "Usage",
        ]
    );
    let mut tool_result = None;
    for event in &log {
        if let EventBody::ToolResult {
            call,
            status,
            content,
            ..
        } = &event.body
        {
            if call.0 == "c3_0" {
                tool_result = Some((status, content));
            }
        }
    }
    let (result_status, result_content) = tool_result.expect("ToolResult c3_0");
    assert_eq!(result_status, &ResultStatus::Ok);
    assert_eq!(result_content, &vec![text("r")]);
    assert_eq!(fake.remaining(), 0);
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn append_failure_stops() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let stream = session.subscribe(1);
    store.fail_append(1);
    let r = session.send(user_msg("hi"), None).await;
    assert_eq!(
        r,
        Err(agent_runtime::CallError::Failed(
            agent_runtime::RuntimeError::Stopped {
                message: "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
                    .to_string(),
            }
        ))
    );
    assert!(store.lock(&s1()).await.is_ok());
    drop(stream);

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 1);
    assert_eq!(session.status(), Status::Idle);
    let r2 = session.resume(ResumeCause::Continue).await;
    assert_eq!(
        r2,
        Err(agent_runtime::CallError::Failed(
            agent_runtime::RuntimeError::Stopped {
                message: "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
                    .to_string(),
            }
        ))
    );
    let mut s2 = session.subscribe(1);
    assert_eq!(s2.head(), 1);
    assert_eq!(s2.settled(), Some(&Status::Idle));
    match s2.next().await {
        Some(Err(agent_runtime::RuntimeError::Stopped { message })) => {
            assert_eq!(
                message,
                "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
            )
        }
        other => panic!("expected Stopped, got {other:?}"),
    }
    assert!(s2.next().await.is_none());
    assert!(store.lock(&s1()).await.is_ok());
}

#[tokio::test]
async fn store_panic_stops() {
    let (store, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    ctx.diagnostics = Some(diag.clone());
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    store.panic_append(1);
    let r = session.send(user_msg("hi"), None).await;
    assert_eq!(
        r,
        Err(agent_runtime::CallError::Failed(
            agent_runtime::RuntimeError::Stopped {
                message: "the session driver panicked: MemStore: injected append panic".to_string(),
            }
        ))
    );
    let e = next_event(&mut stream).await;
    assert_eq!(e.seq, 1);
    match next_update(&mut stream).await {
        Some(Err(agent_runtime::RuntimeError::Stopped { message })) => {
            assert_eq!(
                message,
                "the session driver panicked: MemStore: injected append panic"
            )
        }
        other => panic!("expected Stopped, got {other:?}"),
    }
    assert!(next_update(&mut stream).await.is_none());
    assert_eq!(session.status(), Status::Idle);
    assert!(diag.lines().iter().any(
        |l| l == "driver stopped: the session driver panicked: MemStore: injected append panic"
    ));
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 1);
    assert!(store.lock(&s1()).await.is_ok());
}

#[tokio::test]
async fn stop_while_owed() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    store.fail_append(2);
    let a = session.send(user_msg("hi"), None).await;
    assert_eq!(a, Ok(2));

    assert!(matches!(
        next_event(&mut stream).await.body,
        EventBody::SessionStarted { .. }
    ));
    assert!(matches!(
        next_event(&mut stream).await.body,
        EventBody::Inbound { .. }
    ));
    match next_update(&mut stream).await {
        Some(Err(agent_runtime::RuntimeError::Stopped { message })) => {
            assert_eq!(
                message,
                "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
            )
        }
        other => panic!("expected Stopped, got {other:?}"),
    }
    assert!(next_update(&mut stream).await.is_none());

    let mut s2 = session.subscribe(1);
    assert_eq!(s2.head(), 2);
    assert_eq!(s2.settled(), None);
    match s2.next().await {
        Some(Err(agent_runtime::RuntimeError::Stopped { message })) => {
            assert_eq!(
                message,
                "could not write the session log: Io { message: \"MemStore: injected append failure\" }"
            )
        }
        other => panic!("expected Stopped, got {other:?}"),
    }
    assert!(s2.next().await.is_none());
    assert_eq!(session.status(), Status::Running);
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.iter().map(|e| e.seq).collect::<Vec<_>>(), vec![1, 2]);
    assert!(store.lock(&s1()).await.is_ok());
    assert_eq!(fake.remaining(), 0);
}

#[tokio::test]
async fn cancel_now_settles_after_stale() {
    let (_, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    let fake = provider(vec![FakeReply::UntilCancelled]);
    ctx.provider = fake.clone();
    ctx.diagnostics = Some(diag.clone());
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let r = session.send(user_msg("hi"), None).await;
    assert_eq!(r, Ok(2));
    wait_until(|| fake.requests().len() == 1).await;
    let c = session.cancel(CancelMode::Now).await;
    assert_eq!(c, Ok(3));

    let final_status = loop {
        match next_update(&mut stream).await {
            Some(Ok(Update::Event { event })) => {
                if event.seq == 3 {
                    assert!(matches!(
                        event.body,
                        EventBody::Suspended {
                            reason: agent_runtime::SuspendReason::Interrupted {
                                cause: agent_runtime::InterruptCause::Cancelled
                            }
                        }
                    ));
                }
            }
            Some(Ok(Update::Settled { status })) => break status,
            other => panic!("unexpected: {other:?}"),
        }
    };
    assert_eq!(
        final_status,
        Status::Interrupted {
            cause: agent_runtime::StopCause::Cancelled,
            of: 3,
        }
    );
    assert!(diag.lines().iter().any(|l| l == "effect abort"));
    assert!(diag
        .lines()
        .iter()
        .any(|l| l == "input rejected ModelFailed: Stale"));
    assert_eq!(fake.remaining(), 0);
}

/// 模型调用先 `entered`、等 `release`（不看取消）再转给内部 `FakeProvider`（`cancel_with_returned_usage_counts_once` 用）。
struct GatedProvider {
    entered: Arc<tokio::sync::Notify>,
    release: Arc<tokio::sync::Notify>,
    inner: Arc<FakeProvider>,
}

#[async_trait::async_trait]
impl Provider for GatedProvider {
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<agent_runtime::ModelResponse, ModelError> {
        self.entered.notify_one();
        self.release.notified().await;
        self.inner.stream(req, cancel).await
    }
}

#[tokio::test(start_paused = true)]
async fn cancel_with_returned_usage_counts_once() {
    let (store, lock, clock, mut ctx) = setup().await;
    let entered = Arc::new(tokio::sync::Notify::new());
    let release = Arc::new(tokio::sync::Notify::new());
    let mut usage = fake_usage();
    usage.cost_micros = 40;
    let fake = provider(vec![FakeReply::Respond {
        deltas: vec![],
        response: agent_runtime::ModelResponse {
            content: vec![Block::Text {
                text: "hello".to_string(),
            }],
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage,
        },
    }]);
    ctx.provider = Arc::new(GatedProvider {
        entered: entered.clone(),
        release: release.clone(),
        inner: fake.clone(),
    });
    ctx.abort_grace_ms = 2000;
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let r = session.send(user_msg("hi"), Some("r1".to_string())).await;
    assert!(r.is_ok());
    entered.notified().await;
    let c = session.cancel(CancelMode::Now).await;
    assert!(c.is_ok());
    release.notify_one();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert!(matches!(status, Status::Interrupted { .. }));

    let r2 = session.send(user_msg("hi"), Some("r1".to_string())).await;
    assert!(r2.is_ok());
    let (_events, status) = read_to_settled(&mut stream).await;
    assert!(matches!(
        status,
        Status::Interrupted {
            cause: StopCause::Cancelled,
            ..
        }
    ));
    assert_eq!(fake.requests().len(), 1);

    let log = store.read(&s1(), 1).await.unwrap();
    let usages: Vec<(Seq, &Usage)> = log
        .iter()
        .filter_map(|event| match &event.body {
            EventBody::Usage(usage) => Some((event.seq, usage)),
            _ => None,
        })
        .collect();
    assert_eq!(usages.len(), 1);
    assert_eq!(usages[0].1.cost_micros, 40);
    assert_eq!(usages[0].1.call, None);
    let susp_seq = log
        .iter()
        .find_map(|event| match &event.body {
            EventBody::Suspended {
                reason:
                    agent_runtime::SuspendReason::Interrupted {
                        cause: agent_runtime::InterruptCause::Cancelled,
                    },
            } => Some(event.seq),
            _ => None,
        })
        .expect("a Suspended{Interrupted{Cancelled}} event");
    assert!(usages[0].0 > susp_seq);
}

#[tokio::test(start_paused = true)]
async fn abort_tool_grace_unknown() {
    let (_, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![FakeReply::Respond {
        deltas: vec![],
        response: agent_runtime::ModelResponse {
            content: vec![Block::ToolCall {
                id: CallId("c3_0".to_string()),
                name: "t".to_string(),
                args: json!({"p": 1}),
                raw: None,
            }],
            stop: StopReason::ToolUse,
            served_by: "fake".to_string(),
            usage: fake_usage(),
        },
    }]);
    ctx.provider = fake.clone();
    ctx.abort_grace_ms = 2000;
    let (emit, _log) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "t".to_string(),
        }),
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::IgnoreCancel,
        }],
    ));
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: tool.clone(),
            emit,
        },
    )]));

    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    wait_until(|| tool.runs().len() == 1).await;
    session.cancel(CancelMode::Now).await.unwrap();
    let t0 = tokio::time::Instant::now();

    let mut tool_results = 0usize;
    let settled = loop {
        match next_update(&mut stream).await {
            Some(Ok(Update::Event { event })) => {
                if let EventBody::ToolResult {
                    call,
                    status,
                    content,
                    ..
                } = &event.body
                {
                    assert_eq!(call.0, "c3_0");
                    assert_eq!(status, &ResultStatus::Unknown);
                    assert_eq!(
                        content,
                        &vec![text(
                            "the tool did not stop within 2000 ms after it was cancelled"
                        )]
                    );
                    assert!(tokio::time::Instant::now() - t0 >= Duration::from_millis(2000));
                    tool_results += 1;
                }
            }
            Some(Ok(Update::Settled { status })) => break status,
            other => panic!("unexpected: {other:?}"),
        }
    };
    assert_eq!(tool_results, 1);
    assert!(matches!(settled, Status::Interrupted { .. }));
    assert_eq!(fake.remaining(), 0);
}

/// 一开跑就发 `entered`，等 `release` 再返回（`dropped_session_keeps_in_flight_tool` 用）。
struct HoldTool {
    entered: Arc<tokio::sync::Notify>,
    release: Arc<tokio::sync::Notify>,
}

#[async_trait::async_trait]
impl Tool for HoldTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "t".to_string(),
            description: "t".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "t".to_string(),
        })
    }

    async fn run(&self, _ctx: ToolCtx, _args: Json) -> ToolOutcome {
        self.entered.notify_one();
        self.release.notified().await;
        ToolOutcome::Ok {
            content: vec![text("r")],
            labels: Labels::new(),
        }
    }
}

#[tokio::test]
async fn dropped_session_keeps_in_flight_tool() {
    let (store, lock, clock, mut ctx) = setup().await;
    ctx.provider = provider(vec![FakeReply::Respond {
        deltas: vec![],
        response: agent_runtime::ModelResponse {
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
    }]);
    let entered = Arc::new(tokio::sync::Notify::new());
    let release = Arc::new(tokio::sync::Notify::new());
    let (emit, _log) = emitter();
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: Arc::new(HoldTool {
                entered: entered.clone(),
                release: release.clone(),
            }),
            emit,
        },
    )]));

    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    session.send(user_msg("hi"), None).await.unwrap();
    entered.notified().await;
    drop(session);
    release.notify_one();

    let deadline = tokio::time::Instant::now() + Duration::from_secs(5);
    let logged = loop {
        let log = store.read(&s1(), 1).await.unwrap();
        let count = log
            .iter()
            .filter(|e| match &e.body {
                EventBody::ToolResult { call, .. } => call.0 == "c3_0",
                _ => false,
            })
            .count();
        if count > 0 || tokio::time::Instant::now() >= deadline {
            break count;
        }
        tokio::task::yield_now().await;
    };
    assert_eq!(
        logged, 1,
        "the in-flight tool's result never reached the log"
    );
    match tokio::time::timeout(Duration::from_secs(5), store.lock(&s1())).await {
        Ok(Ok(_held)) => {}
        Ok(Err(error)) => panic!("store.lock failed: {error:?}"),
        Err(_) => panic!("the writer lock was not released in time"),
    }
}

/// 一开跑就发 `started`，等取消到了再置 `stopped` 并返回（`abort_not_blocked_by_slow_on_event` 用）。
struct CancelWaitTool {
    started: Arc<tokio::sync::Notify>,
    stopped: Arc<AtomicBool>,
}

#[async_trait::async_trait]
impl Tool for CancelWaitTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "t".to_string(),
            description: "t".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "t".to_string(),
        })
    }

    async fn run(&self, ctx: ToolCtx, _args: Json) -> ToolOutcome {
        self.started.notify_one();
        ctx.cancel.cancelled().await;
        self.stopped.store(true, Ordering::SeqCst);
        ToolOutcome::Ok {
            content: vec![text("r")],
            labels: Labels::new(),
        }
    }
}

/// 钩子 4 收到 `Suspended` 就卡住，别的事件立刻返回（`abort_not_blocked_by_slow_on_event` 用）。
struct SuspendedHangExt {
    entered: Arc<tokio::sync::Notify>,
    release: Arc<tokio::sync::Notify>,
}

#[async_trait::async_trait]
impl Extension for SuspendedHangExt {
    fn name(&self) -> &str {
        "suspended_hang"
    }

    async fn on_event(&self, _ctx: &HookCtx, event: &Event) -> Result<(), ExtError> {
        if matches!(&event.body, EventBody::Suspended { .. }) {
            self.entered.notify_one();
            self.release.notified().await;
        }
        Ok(())
    }
}

#[tokio::test]
async fn abort_not_blocked_by_slow_on_event() {
    let (_, lock, clock, mut ctx) = setup().await;
    ctx.provider = provider(vec![FakeReply::Respond {
        deltas: vec![],
        response: agent_runtime::ModelResponse {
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
    }]);
    let entered = Arc::new(tokio::sync::Notify::new());
    let release = Arc::new(tokio::sync::Notify::new());
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "suspended_hang".to_string(),
        ext: Arc::new(SuspendedHangExt {
            entered: entered.clone(),
            release: release.clone(),
        }),
        timeout_ms: 600000,
    }]);
    let started = Arc::new(tokio::sync::Notify::new());
    let stopped = Arc::new(AtomicBool::new(false));
    let (emit, _log) = emitter();
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: Arc::new(CancelWaitTool {
                started: started.clone(),
                stopped: stopped.clone(),
            }),
            emit,
        },
    )]));

    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    started.notified().await;
    let cancel_handle = tokio::spawn({
        let session = session.clone();
        async move { session.cancel(CancelMode::Now).await }
    });
    entered.notified().await;
    wait_until(|| stopped.load(Ordering::SeqCst)).await;
    release.notify_one();
    let settled = loop {
        match next_update(&mut stream).await {
            Some(Ok(Update::Event { .. })) => {}
            Some(Ok(Update::Settled { status })) => break status,
            other => panic!("unexpected: {other:?}"),
        }
    };
    assert!(matches!(settled, Status::Interrupted { .. }));
    assert!(cancel_handle.await.unwrap().is_ok());
}

#[tokio::test]
async fn dropped_session_exits() {
    let (store, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    ctx.diagnostics = Some(diag.clone());
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    drop(session);
    for _ in 0..100_000 {
        if diag
            .lines()
            .iter()
            .any(|l| l == "driver stopped: the session was dropped")
        {
            break;
        }
        tokio::task::yield_now().await;
    }
    assert!(diag
        .lines()
        .iter()
        .any(|l| l == "driver stopped: the session was dropped"));
    assert!(store.lock(&s1()).await.is_ok());
}

#[tokio::test]
async fn start_returns_after_first_step() {
    let (store, lock, clock, ctx) = setup().await;
    let inputs = vec![agent_runtime::Input::CustomEmit {
        owner: "runtime".to_string(),
        kind: "assembly".to_string(),
        data: json!({"system": 1}),
    }];
    let session = spawn_session(ctx, lock, Some(started_event(1)), inputs, clock)
        .await
        .unwrap();
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 2);
    assert!(matches!(log[0].body, EventBody::SessionStarted { .. }));
    assert!(matches!(log[1].body, EventBody::Custom { .. }));
    assert_eq!(session.status(), Status::Idle);
    let mut stream = session.subscribe(1);
    assert_eq!(stream.head(), 2);
    assert_eq!(stream.settled(), Some(&Status::Idle));
    assert_eq!(next_event(&mut stream).await.seq, 1);
    assert_eq!(next_event(&mut stream).await.seq, 2);
}

#[tokio::test]
async fn first_step_append_failure() {
    let (store, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    ctx.diagnostics = Some(diag.clone());
    store.fail_append(1);
    let r = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock).await;
    let err = r.err().unwrap();
    assert_eq!(
        err,
        agent_runtime::RuntimeError::Store(agent_runtime::StoreError::Io {
            message: "MemStore: injected append failure".to_string(),
        })
    );
    assert!(store.lock(&s1()).await.is_ok());
    assert!(store.read(&s1(), 1).await.unwrap().is_empty());
    assert_eq!(
        diag.lines(),
        vec![
            "driver stopped: could not write the session log: Io { message: \"MemStore: injected append failure\" }"
                .to_string()
        ]
    );
}

#[tokio::test]
async fn first_step_panic() {
    let (store, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    ctx.diagnostics = Some(diag.clone());
    store.panic_append(1);
    let r = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock).await;
    let err = r.err().unwrap();
    assert_eq!(
        err,
        agent_runtime::RuntimeError::Stopped {
            message: "the session driver panicked: MemStore: injected append panic".to_string(),
        }
    );
    assert!(store.lock(&s1()).await.is_ok());
    assert!(store.read(&s1(), 1).await.unwrap().is_empty());
    assert_eq!(
        diag.lines(),
        vec![
            "driver stopped: the session driver panicked: MemStore: injected append panic"
                .to_string()
        ]
    );
}

#[tokio::test(start_paused = true)]
async fn settled_after_rejected_command() {
    let (store, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            hang: vec![HookPoint::OnEvent],
            ..Default::default()
        },
    ));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1.clone(),
        timeout_ms: 1000,
    }]);
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    ctx.diagnostics = Some(diag.clone());
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let a = session.send(user_msg("hi"), None).await;
    assert_eq!(a, Ok(4));

    // 读流读到 seq 5 的 AssistantMessage。
    for want_seq in 1..=5 {
        let event = next_event(&mut stream).await;
        assert_eq!(event.seq, want_seq);
    }
    // 这时驱动正挂在 e1 对 seq 5 的钩子 4 上；立刻排进一条会被拒的 cancel。
    let cancel_task = tokio::spawn({
        let session = session.clone();
        async move { session.cancel(CancelMode::Graceful).await }
    });
    // 接着读到 seq 6、7、8，然后正好一条 Settled。
    for want_seq in 6..=8 {
        let event = next_event(&mut stream).await;
        assert_eq!(event.seq, want_seq);
    }
    assert_eq!(next_settled(&mut stream).await, Status::Idle);
    assert!(
        tokio::time::timeout(Duration::from_millis(10), stream.next())
            .await
            .is_err()
    );
    assert_eq!(
        cancel_task.await.unwrap(),
        Err(agent_runtime::CallError::Rejected(Reject::NothingRunning))
    );
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(log.len(), 8);
    assert!(diag
        .lines()
        .iter()
        .any(|l| l == "input rejected Cancel: NothingRunning"));
}

#[tokio::test]
async fn command_returns_accept_seq() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![respond_reply("a"), respond_reply("b")]);
    ctx.provider = fake.clone();
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let r1 = session.send(user_msg("hi"), Some("r1".to_string())).await;
    assert_eq!(r1, Ok(2));
    read_to_settled(&mut stream).await;
    let r2 = session.send(user_msg("hi"), Some("r1".to_string())).await;
    assert_eq!(r2, Ok(4));
    read_to_settled(&mut stream).await;
    let r3 = session.send(user_msg("more"), Some("r2".to_string())).await;
    assert_eq!(r3, Ok(5));
    read_to_settled(&mut stream).await;

    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(
        log.iter().map(|e| e.seq).collect::<Vec<_>>(),
        vec![1, 2, 3, 4, 5, 6, 7]
    );
    assert_eq!(fake.requests().len(), 2);
}

#[tokio::test(start_paused = true)]
async fn subscribe_idle_then_send() {
    let (_, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    assert_eq!(stream.head(), 1);
    assert_eq!(stream.settled(), Some(&Status::Idle));
    assert_eq!(next_event(&mut stream).await.seq, 1);
    assert!(
        tokio::time::timeout(Duration::from_millis(10), stream.next())
            .await
            .is_err()
    );
    let r = session.send(user_msg("hi"), None).await;
    assert_eq!(r, Ok(2));
    let (events, status) = read_to_settled(&mut stream).await;
    assert_eq!(
        events.iter().map(|e| e.seq).collect::<Vec<_>>(),
        vec![2, 3, 4]
    );
    assert_eq!(status, Status::Idle);
}

#[tokio::test(start_paused = true)]
async fn subscribe_mid_flight() {
    let (_, lock, clock, mut ctx) = setup().await;
    let diag = Arc::new(DiagLog::new());
    let fake = provider(vec![FakeReply::Hang]);
    ctx.provider = fake.clone();
    ctx.abort_grace_ms = 2000;
    ctx.diagnostics = Some(diag.clone());
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let a = session.send(user_msg("hi"), None).await;
    assert_eq!(a, Ok(2));
    wait_until(|| fake.requests().len() == 1).await;
    let mut stream = session.subscribe(1);
    assert_eq!(stream.head(), 2);
    assert_eq!(stream.settled(), None);
    let c = session.cancel(CancelMode::Now).await;
    assert_eq!(c, Ok(3));

    assert_eq!(next_event(&mut stream).await.seq, 1);
    assert_eq!(next_event(&mut stream).await.seq, 2);
    let e3 = next_event(&mut stream).await;
    assert_eq!(e3.seq, 3);
    assert!(matches!(
        e3.body,
        EventBody::Suspended {
            reason: agent_runtime::SuspendReason::Interrupted {
                cause: agent_runtime::InterruptCause::Cancelled
            }
        }
    ));
    assert_eq!(
        next_settled(&mut stream).await,
        Status::Interrupted {
            cause: agent_runtime::StopCause::Cancelled,
            of: 3,
        }
    );
    assert!(diag
        .lines()
        .iter()
        .any(|l| l == "input rejected ModelFailed: Stale"));
    assert_eq!(fake.remaining(), 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn shared_calls_run_concurrently() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![
        FakeReply::Respond {
            deltas: vec![],
            response: agent_runtime::ModelResponse {
                content: vec![
                    Block::ToolCall {
                        id: CallId("c3_0".to_string()),
                        name: "t".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("c3_1".to_string()),
                        name: "t".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("c3_2".to_string()),
                        name: "t".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                ],
                stop: StopReason::ToolUse,
                served_by: "fake".to_string(),
                usage: fake_usage(),
            },
        },
        respond_reply("ok"),
    ]);
    ctx.provider = fake.clone();
    let (emit, _log) = emitter();
    let tool = Arc::new(BarrierTool {
        barrier: Arc::new(tokio::sync::Barrier::new(3)),
    });
    ctx.tools = Arc::new(BTreeMap::from([("t".to_string(), ToolSlot { tool, emit })]));
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);

    let log = store.read(&s1(), 1).await.unwrap();
    let results: Vec<&Event> = log
        .iter()
        .filter(|event| matches!(&event.body, EventBody::ToolResult { .. }))
        .collect();
    assert_eq!(results.len(), 3);
    for event in &log {
        if let EventBody::ToolResult {
            status, content, ..
        } = &event.body
        {
            assert_eq!(status, &ResultStatus::Ok);
            assert_eq!(content, &vec![text("r")]);
            assert!(!content
                .iter()
                .any(|block| matches!(block, Block::Text { text } if text == "barrier timeout")));
        }
    }
    assert_eq!(fake.remaining(), 0);
}

#[tokio::test]
async fn same_key_calls_never_overlap() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![
        FakeReply::Respond {
            deltas: vec![],
            response: agent_runtime::ModelResponse {
                content: vec![
                    Block::ToolCall {
                        id: CallId("c3_0".to_string()),
                        name: "w".to_string(),
                        args: json!({"p": "f.txt"}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("c3_1".to_string()),
                        name: "w".to_string(),
                        args: json!({"p": "f.txt"}),
                        raw: None,
                    },
                ],
                stop: StopReason::ToolUse,
                served_by: "fake".to_string(),
                usage: fake_usage(),
            },
        },
        respond_reply("ok"),
    ]);
    ctx.provider = fake.clone();
    let (emit, _log) = emitter();
    let current = Arc::new(AtomicUsize::new(0));
    let max = Arc::new(AtomicUsize::new(0));
    let tool = Arc::new(CounterTool {
        current: current.clone(),
        max: max.clone(),
    });
    ctx.tools = Arc::new(BTreeMap::from([("w".to_string(), ToolSlot { tool, emit })]));
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);
    assert_eq!(max.load(Ordering::SeqCst), 1);

    let log = store.read(&s1(), 1).await.unwrap();
    let mut results = 0;
    for event in &log {
        if let EventBody::ToolResult { status, .. } = &event.body {
            results += 1;
            assert_eq!(status, &ResultStatus::Ok);
        }
    }
    assert_eq!(results, 2);
    assert_eq!(fake.remaining(), 0);
}

#[tokio::test]
async fn different_key_calls_overlap() {
    let (_, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![
        FakeReply::Respond {
            deltas: vec![],
            response: agent_runtime::ModelResponse {
                content: vec![
                    Block::ToolCall {
                        id: CallId("c3_0".to_string()),
                        name: "w".to_string(),
                        args: json!({"p": "f.txt"}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("c3_1".to_string()),
                        name: "w".to_string(),
                        args: json!({"p": "g.txt"}),
                        raw: None,
                    },
                ],
                stop: StopReason::ToolUse,
                served_by: "fake".to_string(),
                usage: fake_usage(),
            },
        },
        respond_reply("ok"),
    ]);
    ctx.provider = fake.clone();
    let (emit, _log) = emitter();
    let current = Arc::new(AtomicUsize::new(0));
    let max = Arc::new(AtomicUsize::new(0));
    let tool = Arc::new(CounterTool {
        current: current.clone(),
        max: max.clone(),
    });
    ctx.tools = Arc::new(BTreeMap::from([("w".to_string(), ToolSlot { tool, emit })]));
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);
    assert_eq!(max.load(Ordering::SeqCst), 2);
    assert_eq!(fake.remaining(), 0);
}

fn tool_call_reply(name: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![],
        response: agent_runtime::ModelResponse {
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

async fn wait_settled_after(stream: &mut agent_runtime::UpdateStream, min_seq: Seq) -> Status {
    let mut seen_max = 0;
    loop {
        match next_update(stream).await {
            Some(Ok(Update::Event { event })) => seen_max = seen_max.max(event.seq),
            Some(Ok(Update::Settled { status })) if seen_max >= min_seq => return status,
            Some(Ok(_)) => {}
            other => panic!("unexpected update: {other:?}"),
        }
    }
}

/// `on_event` 里 panic 的扩展（`on_event_panic_records_hook_failed` 用）。
struct PanicOnEvent;

#[async_trait::async_trait]
impl Extension for PanicOnEvent {
    fn name(&self) -> &str {
        "e1"
    }

    async fn on_event(&self, _ctx: &HookCtx, _event: &Event) -> Result<(), ExtError> {
        panic!("boom")
    }
}

#[tokio::test]
async fn on_event_panic_records_hook_failed() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![respond_reply("hello")]);
    ctx.provider = fake.clone();
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: Arc::new(PanicOnEvent),
        timeout_ms: 30000,
    }]);
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);
    let log = store.read(&s1(), 1).await.unwrap();
    let found = log.iter().find_map(|event| match &event.body {
        EventBody::Custom { owner, kind, data } if owner == "runtime" && kind == "hook_failed" => {
            Some(data.clone())
        }
        _ => None,
    });
    assert_eq!(
        found,
        Some(json!({
            "ext": "e1",
            "hook": "on_event",
            "message": "panicked: boom"
        }))
    );
    assert_eq!(fake.remaining(), 0);
}

/// `spec()` 里 panic 的工具（`exec_panic_in_spec` 用）。
struct PanicInSpec;

#[async_trait::async_trait]
impl Tool for PanicInSpec {
    fn spec(&self) -> ToolSpec {
        panic!("boom")
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "panic".to_string(),
        })
    }

    async fn run(&self, _ctx: ToolCtx, _args: Json) -> ToolOutcome {
        panic!("unused")
    }
}

#[tokio::test]
async fn exec_panic_in_spec() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(Vec::new());
    ctx.provider = fake.clone();
    let (emit, _) = emitter();
    ctx.tools = Arc::new(BTreeMap::from([(
        "panic".to_string(),
        ToolSlot {
            tool: Arc::new(PanicInSpec),
            emit,
        },
    )]));
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert!(
        matches!(
            status,
            Status::Interrupted {
                cause: StopCause::Failed {
                    class: FailClass::Invalid
                },
                ..
            }
        ),
        "unexpected status: {status:?}"
    );
    let log = store.read(&s1(), 1).await.unwrap();
    assert_eq!(
        log.last().unwrap().body,
        EventBody::Suspended {
            reason: agent_runtime::SuspendReason::Interrupted {
                cause: agent_runtime::InterruptCause::Failed {
                    class: FailClass::Invalid,
                    message: "the runtime panicked: boom".to_string(),
                },
            },
        }
    );
    assert!(fake.requests().is_empty());
}

/// 只有 `resolve` panic 的 Env（`gate_panic_in_resolve` 用）。
struct PanicResolveEnv {
    inner: MemEnv,
}

#[async_trait::async_trait]
impl Env for PanicResolveEnv {
    fn root(&self) -> &Path {
        self.inner.root()
    }

    fn resolve(&self, _path: &str, _access: Access) -> Result<PathBuf, EnvError> {
        panic!("boom")
    }

    async fn exec(
        &self,
        spec: ExecSpec,
        out: OutputSink,
        cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError> {
        self.inner.exec(spec, out, cancel).await
    }

    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
        self.inner.read(path, range).await
    }

    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError> {
        self.inner.write(path, bytes).await
    }

    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError> {
        self.inner.metadata(path).await
    }

    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError> {
        self.inner.read_dir(path).await
    }
}

#[tokio::test]
async fn gate_panic_in_resolve() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![tool_call_reply("t"), respond_reply("ok")]);
    ctx.provider = fake.clone();
    ctx.env = Arc::new(PanicResolveEnv {
        inner: MemEnv::new(PathBuf::from("/w")),
    });
    let (emit, _) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![PathAccess {
                path: "a.txt".to_string(),
                access: Access::Read,
            }],
            summary: "t".to_string(),
        }),
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("r")],
                    labels: Labels::new(),
                },
            },
        }],
    ));
    ctx.tools = Arc::new(BTreeMap::from([("t".to_string(), ToolSlot { tool, emit })]));
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    session.send(user_msg("hi"), None).await.unwrap();
    let (_events, status) = read_to_settled(&mut stream).await;
    assert_eq!(status, Status::Idle);
    let log = store.read(&s1(), 1).await.unwrap();
    let result = log
        .iter()
        .find_map(|event| match &event.body {
            EventBody::ToolResult {
                status, content, ..
            } => Some((*status, content.clone())),
            _ => None,
        })
        .expect("ToolResult not found");
    assert_eq!(
        result,
        (
            ResultStatus::Error,
            vec![text("the runtime panicked: boom")]
        )
    );
    assert!(!log
        .iter()
        .any(|event| matches!(event.body, EventBody::ToolStarted { .. })));
    assert_eq!(fake.requests().len(), 2);
}

#[tokio::test]
async fn hundred_concurrent_sends_each_logged_once() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider((0..100).map(|_| respond_reply("ok")).collect());
    ctx.provider = fake.clone();
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let mut handles = Vec::new();
    for index in 0..100 {
        let session = session.clone();
        handles.push(tokio::spawn(async move {
            session.send(user_msg(&format!("m{index}")), None).await
        }));
    }
    let mut accept_max = 0;
    for handle in handles {
        let accepted = handle.await.expect("send task panicked");
        accept_max = accept_max.max(accepted.expect("send should be accepted"));
    }
    let status = wait_settled_after(&mut stream, accept_max).await;
    assert_eq!(status, Status::Idle);

    let log = store.read(&s1(), 1).await.unwrap();
    let mut inbound_seqs = BTreeSet::new();
    let mut inbound_texts = BTreeSet::new();
    let mut inbound_count = 0;
    for event in &log {
        if let EventBody::Inbound { content, .. } = &event.body {
            inbound_count += 1;
            inbound_seqs.insert(event.seq);
            for block in content {
                if let Block::Text { text } = block {
                    inbound_texts.insert(text.clone());
                }
            }
        }
    }
    assert_eq!(inbound_count, 100);
    assert_eq!(inbound_seqs.len(), 100);
    let want: BTreeSet<String> = (0..100).map(|index| format!("m{index}")).collect();
    assert_eq!(inbound_texts, want);

    let mut seen_texts = BTreeSet::new();
    for request in fake.requests() {
        for message in request.messages {
            if let agent_runtime::ModelMessage::Inbound { content, .. } = message {
                for block in content {
                    if let Block::Text { text } = block {
                        seen_texts.insert(text);
                    }
                }
            }
        }
    }
    for index in 0..100 {
        let expected = format!("m{index}");
        assert!(
            seen_texts.contains(&expected),
            "{expected} missing from model requests"
        );
    }
}

#[tokio::test]
async fn same_request_id_ten_sends_accept_once() {
    let (store, lock, clock, mut ctx) = setup().await;
    let fake = provider(vec![tool_call_reply("t"), respond_reply("ok")]);
    ctx.provider = fake.clone();
    let (emit, _) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "t".to_string(),
        }),
        vec![FakeRun {
            progress: vec![],
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("r")],
                    labels: Labels::new(),
                },
            },
        }],
    ));
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: tool.clone(),
            emit,
        },
    )]));
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let mut handles = Vec::new();
    for _ in 0..10 {
        let session = session.clone();
        handles.push(tokio::spawn(async move {
            session.send(user_msg("hi"), Some("r1".to_string())).await
        }));
    }
    let mut accept_max = 0;
    for handle in handles {
        let accepted = handle.await.expect("send task panicked");
        accept_max = accept_max.max(accepted.expect("send should be accepted"));
    }
    let status = wait_settled_after(&mut stream, accept_max).await;
    assert_eq!(status, Status::Idle);

    let log = store.read(&s1(), 1).await.unwrap();
    let inbounds: Vec<&Event> = log
        .iter()
        .filter(|event| matches!(event.body, EventBody::Inbound { .. }))
        .collect();
    assert_eq!(inbounds.len(), 1);
    match &inbounds[0].body {
        EventBody::Inbound { request_id, .. } => {
            assert_eq!(request_id, &Some("r1".to_string()));
        }
        other => panic!("expected Inbound, got {other:?}"),
    }
    assert_eq!(tool.runs().len(), 1);
    assert_eq!(fake.requests().len(), 2);
}
