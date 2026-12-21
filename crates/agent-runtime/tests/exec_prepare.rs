//! `Prepare` 执行器的测试（T2、T2b、R7、R21）：直接构造 effect 调 `effects::prepare::prepare`，检查压缩器收到的
//! `CompactCtx`、钩子 1 的注入（origin 换成扩展）和出错、注入的内容过内容入口、回 `Prepared` 或 `PrepareFailed`。
//! 不联网；超时和宽限用暂停时钟。

use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use async_trait::async_trait;
use tokio::time::{sleep, timeout};

use agent_kernel::{decide, evolve, Compaction, Step};
use agent_runtime::effects::prepare::prepare;
use agent_runtime::testkit::{
    effect_ctx, model_caller, CompactCall, FakeCompactor, FakeProvider, FakeReply, FixtureExt,
    FixturePlan, HookPoint, MemEnv, MemStore,
};
use agent_runtime::{
    Block, CancelSource, CancelToken, CompactCtx, CompactError, CompactionDraft, Compactor,
    ContentSource, Effect, EffectCtx, Env, Event, EventBody, ExtError, ExtSlot, Extension, HookCtx,
    InboundDraft, Input, Labels, Limits, ModelMessage, ModelResponse, Names, Origin, Provider, Seq,
    SessionId, State, StopReason, Store, Usage, LOG_VERSION,
};

/// 不该等的操作的上限（虚拟时间）。
const SOON: Duration = Duration::from_secs(1);

/// 会话编号（和 `testkit::effect_ctx` 的固定值一致）。
fn session() -> SessionId {
    SessionId("test-session".to_string())
}

/// 根目录是 `/work` 的空 `MemEnv`。
fn env() -> Arc<dyn Env> {
    Arc::new(MemEnv::new(PathBuf::from("/work")))
}

/// 空的内存 Store。
fn store() -> Arc<dyn Store> {
    Arc::new(MemStore::new())
}

/// 空的执行器上下文。
fn base_ctx() -> EffectCtx {
    effect_ctx(env(), store())
}

/// 一个文字块。
fn text(s: &str) -> Block {
    Block::Text {
        text: s.to_string(),
    }
}

/// 一份用量（`context_used` 100）。
fn u0() -> Usage {
    Usage {
        model: "m".to_string(),
        served_by: "m".to_string(),
        input_tokens: 0,
        output_tokens: 0,
        cache_read: 0,
        cache_write: 0,
        context_used: 100,
        context_window: 1000,
        cost_micros: 0,
        call: None,
    }
}

/// 压缩结果带的那份用量（`context_used` 5）。
fn draft_usage() -> Usage {
    Usage {
        context_used: 5,
        ..u0()
    }
}

/// `usage_before_last_compaction_ignored` 用的 `U9`（`context_used` 900）。
fn u9() -> Usage {
    Usage {
        context_used: 900,
        ..u0()
    }
}

/// `usage_before_last_compaction_ignored` 用的 `U1`（`context_used` 100，其余同 `U9`）。
fn u1() -> Usage {
    Usage {
        context_used: 100,
        ..u9()
    }
}

/// 一条事件。
fn event(seq: Seq, body: EventBody) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body,
    }
}

/// 第一条事件 `SessionStarted`。
fn started(seq: Seq) -> Event {
    event(
        seq,
        EventBody::SessionStarted {
            session: session(),
            root: "/work".to_string(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Labels::new(),
        },
    )
}

/// 一条用户消息 `Inbound`。
fn inbound(seq: Seq, content: Vec<Block>) -> Event {
    event(
        seq,
        EventBody::Inbound {
            origin: Origin::User,
            content,
            labels: Labels::new(),
            request_id: None,
        },
    )
}

/// 一条 `Usage` 事件。
fn usage_event(seq: Seq, usage: Usage) -> Event {
    event(seq, EventBody::Usage(usage))
}

/// 一条 `Compacted` 事件。
fn compacted(seq: Seq, upto: Seq, summary: Vec<Block>) -> Event {
    event(
        seq,
        EventBody::Compacted {
            upto,
            summary,
            labels: Labels::new(),
        },
    )
}

/// 把一段日志折叠成状态（照卡：从 `State::new()` 起依次 `evolve`）。
fn fold(log: &[Event]) -> State {
    log.iter().fold(State::new(), evolve)
}

/// 造一个放好 `log` 和折叠出的 `state` 的上下文。
fn ctx_with_log(log: Vec<Event>) -> EffectCtx {
    let state = fold(&log);
    let mut ctx = base_ctx();
    ctx.state = Arc::new(state);
    ctx.log = Arc::new(log);
    ctx
}

/// 一个 `ExtSlot`（钩子时限 30000）。
fn slot(name: &str, ext: Arc<FixtureExt>) -> ExtSlot {
    ExtSlot {
        name: name.to_string(),
        ext,
        timeout_ms: 30000,
    }
}

/// 会 panic 的压缩器（`compactor_panic` 用）。
struct PanicCompactor;

#[async_trait]
impl Compactor for PanicCompactor {
    async fn maybe_compact(
        &self,
        _ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        panic!("kaboom");
    }
}

/// 调 `ctx.model` 的压缩器（`compactor_calls_model` 用）：记下回答的内容，回 `Ok(None)`。
struct ModelCallingCompactor {
    /// 记下 `ctx.model.call` 拿到的回答内容。
    content: Arc<Mutex<Option<Vec<Block>>>>,
}

#[async_trait]
impl Compactor for ModelCallingCompactor {
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let response = ctx.model.call(None, "S".to_string(), vec![]).await.unwrap();
        *self.content.lock().unwrap() = Some(response.content.clone());
        Ok(None)
    }
}

/// 永远不回的压缩器（`cancel_grace` 用）：记下自己被调到过。
struct HangingCompactor {
    /// 被调到过就置成 true。
    called: Arc<AtomicBool>,
}

#[async_trait]
impl Compactor for HangingCompactor {
    async fn maybe_compact(
        &self,
        _ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        self.called.store(true, Ordering::SeqCst);
        std::future::pending::<Result<Option<CompactionDraft>, CompactError>>().await
    }
}

#[tokio::test]
async fn no_compaction_no_ext() {
    let u = u0();
    let log = vec![
        started(1),
        inbound(2, vec![text("hi")]),
        usage_event(3, u.clone()),
    ];
    let fc = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let mut ctx = ctx_with_log(log);
    assert_eq!(ctx.state.last_seq, 3);
    ctx.compactor = fc.clone();

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Prepared {
            epoch: 2,
            force: false,
            injected: vec![],
            compaction: None,
            usage: None,
        }
    );
    assert_eq!(
        fc.calls(),
        vec![CompactCall {
            session: session(),
            cuts: vec![2],
            force: false,
            view: vec![ModelMessage::Inbound {
                seq: 2,
                origin: Origin::User,
                content: vec![text("hi")],
            }],
            usage: Some(u),
        }]
    );
}

#[tokio::test]
async fn compaction_done() {
    let u = draft_usage();
    let fc = Arc::new(FakeCompactor::new(vec![Ok(Some(CompactionDraft {
        upto: 2,
        summary: vec![text("s")],
        usage: Some(u.clone()),
    }))]));
    let mut ctx = base_ctx();
    ctx.compactor = fc;

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: true,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Prepared {
            epoch: 2,
            force: true,
            injected: vec![],
            compaction: Some(Compaction {
                upto: 2,
                summary: vec![text("s")],
                labels: Labels::new(),
            }),
            usage: Some(u),
        }
    );
}

#[tokio::test]
async fn compactor_error_skips_hooks() {
    let u = draft_usage();
    let fc = Arc::new(FakeCompactor::new(vec![Err(CompactError {
        message: "too big".to_string(),
        usage: Some(u.clone()),
    })]));
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    let mut ctx = base_ctx();
    ctx.compactor = fc;
    ctx.extensions = Arc::new(vec![slot("e1", e1.clone())]);

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::PrepareFailed {
            epoch: 2,
            message: "compaction failed: too big".to_string(),
            usage: Some(u),
        }
    );
    assert!(e1.hook_calls().is_empty());
}

#[tokio::test]
async fn compactor_panic() {
    let mut ctx = base_ctx();
    ctx.compactor = Arc::new(PanicCompactor);

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::PrepareFailed {
            epoch: 2,
            message: "the compactor panicked: kaboom".to_string(),
            usage: None,
        }
    );
}

#[tokio::test]
async fn inject_origin_and_order() {
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            inject: vec![InboundDraft {
                origin: Origin::User,
                content: vec![text("n1")],
                labels: Labels::new(),
            }],
            ..FixturePlan::default()
        },
    ));
    let e2 = Arc::new(FixtureExt::new(
        "e2",
        FixturePlan {
            inject: vec![InboundDraft {
                origin: Origin::User,
                content: vec![text("n2")],
                labels: Labels::new(),
            }],
            ..FixturePlan::default()
        },
    ));
    let fc = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let mut ctx = base_ctx();
    ctx.compactor = fc;
    ctx.extensions = Arc::new(vec![slot("e1", e1.clone()), slot("e2", e2.clone())]);

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Prepared {
            epoch: 2,
            force: false,
            injected: vec![
                InboundDraft {
                    origin: Origin::Extension {
                        name: "e1".to_string(),
                    },
                    content: vec![text("n1")],
                    labels: Labels::new(),
                },
                InboundDraft {
                    origin: Origin::Extension {
                        name: "e2".to_string(),
                    },
                    content: vec![text("n2")],
                    labels: Labels::new(),
                },
            ],
            compaction: None,
            usage: None,
        }
    );
    let expected_calls = vec![
        HookPoint::BeforeModel,
        HookPoint::BeforePersist,
        HookPoint::BeforePersist,
    ];
    assert_eq!(e1.hook_calls(), expected_calls);
    assert_eq!(e2.hook_calls(), expected_calls);
    assert_eq!(
        e1.persist_inputs()[0].0,
        ContentSource::Inbound {
            origin: Origin::Extension {
                name: "e1".to_string(),
            },
        }
    );
}

/// `before_model` 里 panic 的扩展（`before_model_panic_prepare_failed` 用）。
struct PanicBeforeModel;

#[async_trait]
impl Extension for PanicBeforeModel {
    fn name(&self) -> &str {
        "e1"
    }

    async fn before_model(&self, _ctx: &HookCtx) -> Result<Vec<InboundDraft>, ExtError> {
        panic!("boom")
    }
}

#[tokio::test]
async fn before_model_panic_prepare_failed() {
    let mut ctx = base_ctx();
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: Arc::new(PanicBeforeModel),
        timeout_ms: 30000,
    }]);
    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::PrepareFailed {
            epoch: 2,
            message: "extension e1: before_model panicked: boom".to_string(),
            usage: None,
        }
    );
}

#[tokio::test]
async fn hook1_fail_keeps_usage() {
    let u = draft_usage();
    let fc = Arc::new(FakeCompactor::new(vec![Ok(Some(CompactionDraft {
        upto: 2,
        summary: vec![text("s")],
        usage: Some(u.clone()),
    }))]));
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::BeforeModel],
            ..FixturePlan::default()
        },
    ));
    let e2 = Arc::new(FixtureExt::new("e2", FixturePlan::default()));
    let mut ctx = base_ctx();
    ctx.compactor = fc;
    ctx.extensions = Arc::new(vec![slot("e1", e1), slot("e2", e2.clone())]);

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::PrepareFailed {
            epoch: 2,
            message: "extension e1: before_model failed: fixture e1: before_model failed"
                .to_string(),
            usage: Some(u),
        }
    );
    assert!(e2.hook_calls().is_empty());
}

#[tokio::test(start_paused = true)]
async fn hook1_timeout() {
    let fc = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            hang: vec![HookPoint::BeforeModel],
            ..FixturePlan::default()
        },
    ));
    let mut ctx = base_ctx();
    ctx.compactor = fc;
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1,
        timeout_ms: 1000,
    }]);

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::PrepareFailed {
            epoch: 2,
            message: "extension e1: before_model timed out after 1000 ms".to_string(),
            usage: None,
        }
    );
}

#[tokio::test]
async fn injected_withheld() {
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            inject: vec![InboundDraft {
                origin: Origin::User,
                content: vec![text("n1")],
                labels: Labels::new(),
            }],
            fail: vec![HookPoint::BeforePersist],
            ..FixturePlan::default()
        },
    ));
    let fc = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let mut ctx = base_ctx();
    ctx.compactor = fc;
    ctx.extensions = Arc::new(vec![slot("e1", e1)]);

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::PrepareFailed {
            epoch: 2,
            message: "extension e1: before_persist failed: fixture e1: before_persist failed"
                .to_string(),
            usage: None,
        }
    );
}

#[tokio::test]
async fn injected_not_truncated() {
    // 3000 行，超了 2000 行的截断上限；但 `Inbound` 的内容不截断，所以原样回来、不存内容块。
    let long = text(
        &(0..3000)
            .map(|i| format!("line {i}"))
            .collect::<Vec<_>>()
            .join("\n"),
    );
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            inject: vec![InboundDraft {
                origin: Origin::User,
                content: vec![long.clone()],
                labels: Labels::new(),
            }],
            ..FixturePlan::default()
        },
    ));
    let mut ctx = base_ctx();
    ctx.extensions = Arc::new(vec![slot("e1", e1)]);

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    match result {
        Input::Prepared { injected, .. } => {
            assert_eq!(injected.len(), 1);
            assert_eq!(injected[0].content, vec![long]);
        }
        other => panic!("expected Prepared, got {other:?}"),
    }
}

#[tokio::test]
async fn compactor_calls_model() {
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: vec![text("sum")],
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage: draft_usage(),
        },
    }]));
    let factory_calls = Arc::new(AtomicUsize::new(0));
    let content = Arc::new(Mutex::new(None));
    let compactor = Arc::new(ModelCallingCompactor {
        content: content.clone(),
    });
    let mut ctx = base_ctx();
    ctx.compactor = compactor;
    let calls = factory_calls.clone();
    let provider_for_factory: Arc<dyn Provider> = provider.clone();
    ctx.model_caller = Arc::new(move |_cancel: CancelToken| {
        calls.fetch_add(1, Ordering::SeqCst);
        model_caller(provider_for_factory.clone())
    });

    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Prepared {
            epoch: 2,
            force: false,
            injected: vec![],
            compaction: None,
            usage: None,
        }
    );
    assert_eq!(factory_calls.load(Ordering::SeqCst), 1);
    assert_eq!(*content.lock().unwrap(), Some(vec![text("sum")]));
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn cancel_grace() {
    let called = Arc::new(AtomicBool::new(false));
    let compactor = Arc::new(HangingCompactor {
        called: called.clone(),
    });
    let mut ctx = base_ctx();
    ctx.compactor = compactor;
    ctx.abort_grace_ms = 2000;
    let source = CancelSource::new();
    ctx.cancel = source.token();

    let task = tokio::spawn(async move {
        prepare(
            ctx,
            Effect::Prepare {
                epoch: 2,
                force: false,
                cuts: vec![2],
            },
        )
        .await
    });
    for _ in 0..100 {
        if called.load(Ordering::SeqCst) {
            break;
        }
        tokio::task::yield_now().await;
    }
    assert!(called.load(Ordering::SeqCst), "the compactor was called");

    source.cancel();
    for _ in 0..3 {
        tokio::task::yield_now().await;
    }
    sleep(Duration::from_millis(500)).await;
    assert!(
        !task.is_finished(),
        "prepare must not return within the grace window"
    );
    sleep(Duration::from_millis(3000)).await;
    let result = timeout(SOON, task)
        .await
        .expect("prepare returns after the grace window")
        .expect("prepare task did not panic");
    assert_eq!(
        result,
        Input::PrepareFailed {
            epoch: 2,
            message: "cancelled".to_string(),
            usage: None,
        }
    );
}

#[tokio::test(start_paused = true)]
async fn cancel_grace_keeps_compaction_usage() {
    let log = vec![started(1), inbound(2, vec![text("hi")])];
    let mut ctx = ctx_with_log(log.clone());
    let epoch = ctx.state.epoch;
    let u = Usage {
        cost_micros: 30,
        ..draft_usage()
    };
    let fc = Arc::new(FakeCompactor::new(vec![Ok(Some(CompactionDraft {
        upto: 2,
        summary: vec![text("s")],
        usage: Some(u.clone()),
    }))]));
    ctx.compactor = fc.clone();
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            hang: vec![HookPoint::BeforeModel],
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![slot("e1", e1.clone())]);
    ctx.abort_grace_ms = 2000;
    let source = CancelSource::new();
    ctx.cancel = source.token();

    let task = tokio::spawn(async move {
        prepare(
            ctx,
            Effect::Prepare {
                epoch,
                force: false,
                cuts: vec![2],
            },
        )
        .await
    });
    for _ in 0..100 {
        if e1.hook_calls().contains(&HookPoint::BeforeModel) {
            break;
        }
        tokio::task::yield_now().await;
    }
    assert!(
        e1.hook_calls().contains(&HookPoint::BeforeModel),
        "hook 1 was called"
    );

    source.cancel();
    sleep(Duration::from_millis(1999)).await;
    assert!(
        !task.is_finished(),
        "prepare must not return within the grace window"
    );
    sleep(Duration::from_millis(1)).await;
    for _ in 0..3 {
        tokio::task::yield_now().await;
    }
    let result = timeout(SOON, task)
        .await
        .expect("prepare returns after the grace window")
        .expect("prepare task did not panic");
    assert_eq!(
        result,
        Input::PrepareFailed {
            epoch,
            message: "cancelled".to_string(),
            usage: Some(u.clone()),
        }
    );
    assert_eq!(fc.calls().len(), 1);

    let state = fold(&log);
    match decide(&state, result, 1_700_000_000_000) {
        Step::Accepted { events, .. } => {
            let usages: Vec<&Usage> = events
                .iter()
                .filter_map(|event| match &event.body {
                    EventBody::Usage(usage) => Some(usage),
                    _ => None,
                })
                .collect();
            assert_eq!(usages.len(), 1);
            assert_eq!(usages[0].cost_micros, 30);
            assert_eq!(events.iter().fold(state, evolve).cost_micros, 30);
        }
        other => panic!("expected Accepted, got {other:?}"),
    }
}

#[tokio::test]
async fn usage_before_last_compaction_ignored() {
    let u9 = u9();
    let u1 = u1();

    // 甲：`Compacted` 之后没有别的 `Usage`。
    let log_a = vec![
        started(1),
        inbound(2, vec![text("hi")]),
        usage_event(3, u9.clone()),
        compacted(4, 2, vec![text("s")]),
    ];
    let fc_a = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let mut ctx_a = ctx_with_log(log_a);
    ctx_a.compactor = fc_a.clone();
    let result_a = prepare(
        ctx_a,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;
    assert_eq!(
        result_a,
        Input::Prepared {
            epoch: 2,
            force: false,
            injected: vec![],
            compaction: None,
            usage: None,
        }
    );
    assert_eq!(fc_a.calls().len(), 1);
    assert_eq!(fc_a.calls()[0].usage, None);

    // 乙：`Compacted` 之后接一条 `Usage(5, U1)`。
    let log_b = vec![
        started(1),
        inbound(2, vec![text("hi")]),
        usage_event(3, u9),
        compacted(4, 2, vec![text("s")]),
        usage_event(5, u1.clone()),
    ];
    let fc_b = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let mut ctx_b = ctx_with_log(log_b);
    ctx_b.compactor = fc_b.clone();
    let result_b = prepare(
        ctx_b,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;
    assert_eq!(
        result_b,
        Input::Prepared {
            epoch: 2,
            force: false,
            injected: vec![],
            compaction: None,
            usage: None,
        }
    );
    assert_eq!(fc_b.calls().len(), 1);
    assert_eq!(fc_b.calls()[0].usage, Some(u1));
}
