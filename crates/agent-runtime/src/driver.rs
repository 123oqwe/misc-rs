//! 驱动循环（4.3、R9）：只管循环、信箱、落盘、发布、中止、停稳。一个会话一个任务，一个信箱。
//!
//! 会话对外的那一半是 `Core`（`Session` 里放的就是 `Arc<Core>`）；起驱动的是 `spawn(DriverStart)`，`start`、`open` 和
//! testkit 的 `spawn_session` 都经它。四个执行器在 `effects/`，每个是 `async fn(ctx, effect) -> Input`（R9）。

use std::sync::{Arc, Mutex, OnceLock};
use std::time::Duration;

use serde_json::json;
use tokio::sync::{broadcast, mpsc, oneshot, watch};
use tokio::task::JoinSet;

use agent_kernel::{
    decide, evolve, status, CancelMode, Effect, Event, FailClass, GateItem, GateOutcome,
    InboundDraft, Input, Progress, Reject, ResumeCause, Seq, SessionId, State, Status, Step,
    ToolOutcome, Update,
};

use crate::effect_ctx::EffectCtx;
use crate::guard::{guarded, GuardFail};
use crate::handles::{lock_unpoisoned, CancelSource};
use crate::ingest::{ingest, IngestError};
use crate::runtime::{CallError, Clock, RuntimeError, Session};
use crate::subscribe::UpdateStream;
use crate::traits::{ContentSource, HookCtx, Store, StoreError, WriterLock, KIND_HOOK_FAILED};

/// 信箱里的一条（4.3）：调用方的命令，或某件事做完的回报。
pub(crate) enum Mail {
    /// 调用方的命令（`send`、`resume`、`cancel`，和 `Emitter` 发的 `CustomEmit`），带回复口。
    Command {
        /// 转成的输入。
        input: Input,
        /// 接受或拒绝的回复；驱动停了不回，回复口随驱动丢掉，调用方等收尾做完再拿到 `Failed(Stopped)`。
        /// 接受时带接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后一条）。
        reply: oneshot::Sender<Result<Seq, CallError>>,
    },
    /// 一个 effect 做完的回报：每个发出去的 effect 恰好回一个输入（R10）。
    Done {
        /// 回报的输入。
        input: Input,
    },
}

/// 快照锁后面的内容。`sender` 不是快照数据，但取走它、看它还在不在都在这把锁里做。
struct Snapshot {
    /// 到现在为止发布过的全部事件。
    log: Arc<Vec<Event>>,
    /// 这份日志折叠出的 `State`。
    state: State,
    /// 欠一条停稳通知：有被接受的输入还没处理到停稳。
    owed: bool,
    /// 会话自己的广播发送端；驱动收尾（14.3）取走并丢掉。`None` 表示驱动已停。
    sender: Option<broadcast::Sender<Update>>,
    /// 装配时的警告；`from <= 1` 的订阅先收到它们。
    warnings: Vec<String>,
}

/// `Core` 共享的那一半（4.3）。
struct Shared {
    /// 快照锁。
    snap: Mutex<Snapshot>,
    /// 停止原因（14.3 记下；订阅流的 `stopped` 也读它）。
    stopped: Arc<OnceLock<String>>,
    /// “收尾做完”的信号（14.5 置 `true`）。
    done: watch::Sender<bool>,
    /// `send` 内容入口用的 `ctx`；14.4 取走丢掉（它的 `updates` 是广播的最后一个发送端）。
    ctx: Mutex<Option<EffectCtx>>,
}

/// 会话对外的那一半（4.2、4.3）：`Session` 的五个方法原样转给它。
pub(crate) struct Core {
    /// 信箱的发送端。
    mailbox: mpsc::Sender<Mail>,
    /// 共享的一半。
    shared: Arc<Shared>,
}

impl Core {
    /// 发一条消息：内容先过内容入口（钩子 3 出错是 `Failed(Withheld{message})`），再寄进信箱、等回复；成功时返回接受点。
    pub(crate) async fn send(
        &self,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        if let Some(message) = self.shared.stopped.get() {
            return Err(CallError::Failed(RuntimeError::Stopped {
                message: message.clone(),
            }));
        }
        let InboundDraft {
            origin,
            content,
            labels,
        } = inbound;
        let content = {
            let state = lock_unpoisoned(&self.shared.snap).state.clone();
            let ctx_opt: Option<EffectCtx> = {
                let guard = lock_unpoisoned(&self.shared.ctx);
                (*guard).clone()
            };
            let Some(mut ctx) = ctx_opt else {
                return Err(self.wait_stopped().await);
            };
            ctx.state = Arc::new(state);
            ingest(
                &ctx,
                ContentSource::Inbound {
                    origin: origin.clone(),
                },
                content,
            )
            .await
        };
        let content = match content {
            Ok(content) => content,
            Err(IngestError::Withheld { message }) => {
                return Err(CallError::Failed(RuntimeError::Withheld { message }))
            }
            Err(IngestError::Store(error)) => {
                return Err(CallError::Failed(RuntimeError::Store(error)))
            }
        };
        self.command(Input::Send {
            inbound: InboundDraft {
                origin,
                content,
                labels,
            },
            request_id,
        })
        .await
    }

    /// 发 `Resume{cause}`，等回复；成功时返回接受点。
    pub(crate) async fn resume(&self, cause: ResumeCause) -> Result<Seq, CallError> {
        if let Some(message) = self.shared.stopped.get() {
            return Err(CallError::Failed(RuntimeError::Stopped {
                message: message.clone(),
            }));
        }
        self.command(Input::Resume { cause }).await
    }

    /// 发 `Cancel{mode}`，等回复；成功时返回接受点。
    pub(crate) async fn cancel(&self, mode: CancelMode) -> Result<Seq, CallError> {
        if let Some(message) = self.shared.stopped.get() {
            return Err(CallError::Failed(RuntimeError::Stopped {
                message: message.clone(),
            }));
        }
        self.command(Input::Cancel { mode }).await
    }

    /// 把装配警告记进快照（`05-runtime-driver.md#assemble` 第 8 步）。
    pub(crate) fn record_warnings(&self, warnings: Vec<String>) {
        if warnings.is_empty() {
            return;
        }
        let mut snap = lock_unpoisoned(&self.shared.snap);
        snap.warnings = warnings;
    }

    /// 订阅（RT8）：在快照锁里取补发的事件、`head`、`settled` 并登记接收端。
    pub(crate) fn subscribe(&self, from: Seq) -> UpdateStream {
        let snap = lock_unpoisoned(&self.shared.snap);
        let head = snap.state.last_seq;
        let settled = if snap.owed {
            None
        } else {
            Some(status(&snap.state))
        };
        let stopped = Arc::clone(&self.shared.stopped);
        let mut stream = match &snap.sender {
            None => UpdateStream::new(Vec::new(), from, None, stopped, head, settled),
            Some(sender) => {
                let backlog = snap
                    .log
                    .iter()
                    .filter(|event| event.seq >= from.max(1))
                    .cloned()
                    .collect();
                let live = sender.subscribe();
                UpdateStream::new(backlog, from, Some(live), stopped, head, settled)
            }
        };
        if from <= 1 && !snap.warnings.is_empty() {
            let warnings = snap
                .warnings
                .iter()
                .map(|message| Update::Progress {
                    progress: Progress::Warning {
                        message: message.clone(),
                    },
                })
                .collect();
            stream.prepend_warnings(warnings);
        }
        stream
    }

    /// 快照里的状态折出的对外状态；不等、不出错，停掉之后是最后一次折叠出的状态。
    pub(crate) fn status(&self) -> Status {
        let snap = lock_unpoisoned(&self.shared.snap);
        status(&snap.state)
    }

    /// 寄一条命令、等回复；寄不出去或回复口断了就等收尾做完，返回 `Failed(Stopped)`。
    async fn command(&self, input: Input) -> Result<Seq, CallError> {
        let (reply, rx) = oneshot::channel();
        if self
            .mailbox
            .send(Mail::Command { input, reply })
            .await
            .is_err()
        {
            return Err(self.wait_stopped().await);
        }
        match rx.await {
            Ok(result) => result,
            Err(_) => Err(self.wait_stopped().await),
        }
    }

    /// 等“收尾做完”的信号变成 `true`，读停止原因，返回 `Failed(Stopped)`。
    async fn wait_stopped(&self) -> CallError {
        let mut done = self.shared.done.subscribe();
        let _ = done.wait_for(|done| *done).await;
        let message = self
            .shared
            .stopped
            .get()
            .cloned()
            .unwrap_or_else(|| "the session stopped".to_string());
        CallError::Failed(RuntimeError::Stopped { message })
    }
}

/// 起驱动要给的东西（4.3）：`start`、`open` 各造一份交给 `spawn`；testkit 的 `spawn_session` 也造。
pub(crate) struct DriverStart {
    /// 执行器的上下文；`log`、`state` 是起驱动前的日志和折叠结果，`updates` 由 `spawn` 换成会话自己的广播。
    pub ctx: EffectCtx,
    /// 这个会话的写锁：驱动退出时丢掉（放锁）。
    pub lock: WriterLock,
    /// 信箱的发送端（放进 `Core`）。
    pub mailbox: mpsc::Sender<Mail>,
    /// 信箱的接收端（驱动任务拿着），容量 64。
    pub inbox: mpsc::Receiver<Mail>,
    /// `start` 给 `SessionStarted`，`open` 给 `None`：有值就不经 `decide` 直接落盘。
    pub started: Option<Event>,
    /// 第一步依次处理的输入（装配记录、换模型记录、`Recover`），没有回复口。
    pub inputs: Vec<Input>,
    /// 时钟：内核的 `now_ms`。
    pub clock: Arc<dyn Clock>,
    /// 驱动退出时调一次（`Runtime` 用它按代号把会话从表里去掉）。
    pub on_exit: Box<dyn FnOnce() + Send>,
}

/// 起一个会话的驱动任务（4.3），等第一步（`started`、`inputs`）做完再返回。
pub(crate) async fn spawn(start: DriverStart) -> Result<Session, RuntimeError> {
    let DriverStart {
        mut ctx,
        lock,
        mailbox,
        inbox,
        started,
        inputs,
        clock,
        on_exit,
    } = start;

    let session = ctx.session.clone();
    let store = ctx.store.clone();
    let diagnostics = ctx.diagnostics.clone();

    // 1. 建会话自己的广播，发送端放进 `Core`，也换掉 `ctx.updates`。
    let (broadcast_tx, _) = broadcast::channel(1024);
    ctx.updates = broadcast_tx.clone();

    let stopped = Arc::new(OnceLock::new());
    let (done_tx, _) = watch::channel(false);
    let shared = Arc::new(Shared {
        snap: Mutex::new(Snapshot {
            log: Arc::new(ctx.log.as_ref().clone()),
            state: (*ctx.state).clone(),
            owed: true,
            sender: Some(broadcast_tx),
            warnings: Vec::new(),
        }),
        stopped: Arc::clone(&stopped),
        done: done_tx,
        ctx: Mutex::new(Some(ctx.clone())),
    });
    let core = Arc::new(Core {
        mailbox: mailbox.clone(),
        shared: Arc::clone(&shared),
    });

    let weak_mailbox = mailbox.downgrade();
    let (result_tx, result_rx) = oneshot::channel::<Result<(), StoreError>>();

    // 2. 起驱动任务。外层 = guarded(循环体, None)。
    let driver_task = tokio::spawn(async move {
        let result = guarded(
            run_driver(
                session.clone(),
                store.clone(),
                clock,
                shared.clone(),
                weak_mailbox,
                started,
                inputs,
                inbox,
                lock,
                ctx,
                result_tx,
            ),
            None,
        )
        .await;
        let message = match result {
            Ok(message) => message,
            Err(GuardFail::Panicked { message }) => {
                format!("the session driver panicked: {message}")
            }
            Err(GuardFail::Cancelled) => "the runtime is shutting down".to_string(),
            Err(GuardFail::TimedOut) => unreachable!("driver: guarded has no timeout"),
        };
        // 14.1 写诊断。
        if let Some(diagnostics) = &diagnostics {
            diagnostics.line(&format!("driver stopped: {message}"));
        }
        // 14.2 调 on_exit。
        on_exit();
        // 14.3 记下 message，取走并丢掉广播发送端。
        {
            let _ = shared.stopped.set(message);
            lock_unpoisoned(&shared.snap).sender.take();
        }
        // 14.4 取走并丢掉 Core 里那份 ctx。
        lock_unpoisoned(&shared.ctx).take();
        // 14.5 把“收尾做完”的信号置成 true。
        shared.done.send_replace(true);
    });

    // 3. 等第一步的结果。
    match result_rx.await {
        Ok(Ok(())) => {
            drop(driver_task);
            Ok(Session { core })
        }
        Ok(Err(error)) => {
            let _ = driver_task.await;
            Err(RuntimeError::Store(error))
        }
        Err(_) => {
            let _ = driver_task.await;
            let message = stopped
                .get()
                .cloned()
                .unwrap_or_else(|| "the session stopped".to_string());
            Err(RuntimeError::Stopped { message })
        }
    }
}

/// 驱动循环体：第一步（`started`、`inputs`）→ 进入收信循环；返回停止原因。
#[allow(
    clippy::too_many_arguments,
    reason = "循环体一次拿齐会话的全部输入，各从 spawn 的不同字段来；为这条 lint 包成结构体，反而要多造一个只用一次的值"
)]
async fn run_driver(
    session: SessionId,
    store: Arc<dyn Store>,
    clock: Arc<dyn Clock>,
    shared: Arc<Shared>,
    weak_mailbox: mpsc::WeakSender<Mail>,
    started: Option<Event>,
    inputs: Vec<Input>,
    mut inbox: mpsc::Receiver<Mail>,
    lock: WriterLock,
    ctx: EffectCtx,
    result_tx: oneshot::Sender<Result<(), StoreError>>,
) -> String {
    let mut state = (*ctx.state).clone();
    let mut cancel_source = CancelSource::new();
    let mut joinset: JoinSet<()> = JoinSet::new();
    let mut in_flight: usize = 0;

    // 第一步。
    let mut first_step_error: Option<StoreError> = None;
    if let Some(started) = started {
        if let Err(error) = accept_batch(
            &session,
            &store,
            &clock,
            &shared,
            &ctx,
            &mut state,
            vec![started],
            None,
        )
        .await
        {
            first_step_error = Some(error);
        }
    }
    if first_step_error.is_none() {
        for input in inputs {
            if let Err(error) = handle_input(
                &session,
                &store,
                &clock,
                &shared,
                &ctx,
                &weak_mailbox,
                &mut cancel_source,
                &mut joinset,
                &mut in_flight,
                &mut state,
                input,
                None,
            )
            .await
            {
                first_step_error = Some(error);
                break;
            }
        }
    }
    if let Some(error) = first_step_error {
        let _ = result_tx.send(Err(error.clone()));
        return finish(
            &mut cancel_source,
            &mut joinset,
            lock,
            append_failure(&error),
        )
        .await;
    }
    // 2.4 做一次第 12 步，告诉 spawn 成功，进入循环。
    settle(&shared, in_flight, inbox.is_empty());
    let _ = result_tx.send(Ok(()));

    // 循环。
    loop {
        let (input, reply) = match inbox.recv().await {
            None => {
                return finish(
                    &mut cancel_source,
                    &mut joinset,
                    lock,
                    "the session was dropped".to_string(),
                )
                .await;
            }
            Some(Mail::Command { input, reply }) => (input, Some(reply)),
            Some(Mail::Done { input }) => {
                in_flight = in_flight.saturating_sub(1);
                (input, None)
            }
        };
        match handle_input(
            &session,
            &store,
            &clock,
            &shared,
            &ctx,
            &weak_mailbox,
            &mut cancel_source,
            &mut joinset,
            &mut in_flight,
            &mut state,
            input,
            reply,
        )
        .await
        {
            Ok(()) => {}
            Err(error) => {
                return finish(
                    &mut cancel_source,
                    &mut joinset,
                    lock,
                    append_failure(&error),
                )
                .await;
            }
        }
        settle(&shared, in_flight, inbox.is_empty());
    }
}

/// 处理一个输入（第 6–11 步）：decide → 落盘 → 折叠 → 发布 → 回复 → 派发 effect。返回落盘失败。
#[allow(
    clippy::too_many_arguments,
    reason = "处理一封信要同时拿到会话、快照、时钟、信箱弱引用和循环的四个可变量；包成结构体会把可变量和只读上下文混在一起"
)]
async fn handle_input(
    session: &SessionId,
    store: &Arc<dyn Store>,
    clock: &Arc<dyn Clock>,
    shared: &Shared,
    ctx: &EffectCtx,
    weak_mailbox: &mpsc::WeakSender<Mail>,
    cancel_source: &mut CancelSource,
    joinset: &mut JoinSet<()>,
    in_flight: &mut usize,
    state: &mut State,
    input: Input,
    reply: Option<oneshot::Sender<Result<Seq, CallError>>>,
) -> Result<(), StoreError> {
    let variant = input_variant(&input);
    let step = decide(state, input, clock.now_ms());
    match step {
        Step::Rejected(reject) => {
            if let Some(reply) = reply {
                let _ = reply.send(Err(CallError::Rejected(reject)));
            }
            write_rejected(ctx, variant, &reject);
            Ok(())
        }
        Step::Accepted { events, effects } => {
            let abort = if effects.iter().any(|effect| matches!(effect, Effect::Abort)) {
                Some(&mut *cancel_source)
            } else {
                None
            };
            accept_batch(session, store, clock, shared, ctx, state, events, abort).await?;
            if let Some(reply) = reply {
                let _ = reply.send(Ok(state.last_seq));
            }
            dispatch_effects(
                ctx,
                state,
                shared,
                weak_mailbox,
                cancel_source,
                joinset,
                in_flight,
                effects,
            )
            .await;
            Ok(())
        }
    }
}

/// 接受一批事件：落盘、折叠、取消（有 `Abort` 时）、发布（第 8、9、10 步）。返回落盘失败。
#[allow(
    clippy::too_many_arguments,
    reason = "接受一批事件要同时拿到会话、存储、时钟、快照、上下文、状态、事件和取消代，它们分别来自不同的上层；包成一个只管这次调用的结构体只会多造一个一次性类型"
)]
async fn accept_batch(
    session: &SessionId,
    store: &Arc<dyn Store>,
    clock: &Arc<dyn Clock>,
    shared: &Shared,
    ctx: &EffectCtx,
    state: &mut State,
    events: Vec<Event>,
    abort: Option<&mut CancelSource>,
) -> Result<(), StoreError> {
    if !events.is_empty() {
        store.append(session, state.last_seq, &events).await?;
        fold(state, &events);
    }
    if let Some(cancel_source) = abort {
        cancel_source.cancel();
        *cancel_source = CancelSource::new();
        if let Some(diagnostics) = &ctx.diagnostics {
            diagnostics.line("effect abort");
        }
    }
    publish(session, store, clock, shared, ctx, state, &events).await
}

/// 发布（10.1、10.2、10.3）：进锁置欠、接日志、发事件；钩子 4 逐条等；失败依次当内部 `CustomEmit` 处理（不递归）。
async fn publish(
    session: &SessionId,
    store: &Arc<dyn Store>,
    clock: &Arc<dyn Clock>,
    shared: &Shared,
    ctx: &EffectCtx,
    state: &mut State,
    events: &[Event],
) -> Result<(), StoreError> {
    // 10.1
    {
        let mut snap = lock_unpoisoned(&shared.snap);
        snap.owed = true;
        if !events.is_empty() {
            extend_snap_log(&mut snap, events);
            snap.state = state.clone();
            if let Some(sender) = &snap.sender {
                for event in events {
                    let _ = sender.send(Update::Event {
                        event: event.clone(),
                    });
                }
            }
        }
    }
    // 10.2 钩子 4。
    let failures = run_hook4(ctx, state, events).await;
    // 10.3 每个失败当一个内部 `CustomEmit`。
    for (ext, reason) in failures {
        let input = Input::CustomEmit {
            owner: "runtime".to_string(),
            kind: KIND_HOOK_FAILED.to_string(),
            data: json!({"ext": ext, "hook": "on_event", "message": reason}),
        };
        match decide(state, input, clock.now_ms()) {
            Step::Rejected(reject) => write_rejected(ctx, "CustomEmit", &reject),
            Step::Accepted { events, .. } => {
                if !events.is_empty() {
                    store.append(session, state.last_seq, &events).await?;
                    fold(state, &events);
                }
                // 10.1 + 10.2；它的钩子 4 失败只写诊断，不再记。
                {
                    let mut snap = lock_unpoisoned(&shared.snap);
                    if !events.is_empty() {
                        extend_snap_log(&mut snap, &events);
                        snap.state = state.clone();
                        if let Some(sender) = &snap.sender {
                            for event in &events {
                                let _ = sender.send(Update::Event {
                                    event: event.clone(),
                                });
                            }
                        }
                    }
                }
                let _ = run_hook4(ctx, state, &events).await;
            }
        }
    }
    Ok(())
}

/// 钩子 4：按 seq 逐条事件、按扩展顺序逐个调，等它；写诊断，返回失败（扩展名、原因）。
async fn run_hook4(ctx: &EffectCtx, state: &State, events: &[Event]) -> Vec<(String, String)> {
    let mut failures = Vec::new();
    let hook_ctx = HookCtx {
        session: ctx.session.clone(),
        state: Arc::new(state.clone()),
        env: ctx.env.clone(),
    };
    for event in events {
        for slot in ctx.extensions.iter() {
            let ext = slot.ext.clone();
            let name = slot.name.clone();
            let timeout_ms = slot.timeout_ms;
            let event = event.clone();
            let hook_ctx = hook_ctx.clone();
            let began = tokio::time::Instant::now();
            let result = guarded(
                async move { ext.on_event(&hook_ctx, &event).await },
                Some(Duration::from_millis(timeout_ms)),
            )
            .await;
            match result {
                Ok(Ok(())) => {
                    if let Some(diagnostics) = &ctx.diagnostics {
                        diagnostics.line(&format!(
                            "hook {name} on_event ok in {} ms",
                            began.elapsed().as_millis()
                        ));
                    }
                }
                Ok(Err(error)) => {
                    let reason = error.message.clone();
                    hook4_failed_diag(ctx, &name, began, &reason);
                    failures.push((name, reason));
                }
                Err(GuardFail::Panicked { message }) => {
                    let reason = format!("panicked: {message}");
                    hook4_failed_diag(ctx, &name, began, &reason);
                    failures.push((name, reason));
                }
                Err(GuardFail::TimedOut) => {
                    let reason = format!("timed out after {timeout_ms} ms");
                    hook4_failed_diag(ctx, &name, began, &reason);
                    failures.push((name, reason));
                }
                Err(GuardFail::Cancelled) => {
                    let reason = "the runtime is shutting down".to_string();
                    hook4_failed_diag(ctx, &name, began, &reason);
                    failures.push((name, reason));
                }
            }
        }
    }
    failures
}

/// 钩子 4 出错的诊断行。
fn hook4_failed_diag(ctx: &EffectCtx, name: &str, began: tokio::time::Instant, reason: &str) {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "hook {name} on_event failed in {} ms: {reason}",
            began.elapsed().as_millis()
        ));
    }
}

/// 测试件（R13）：日志拷贝的计数，`testkit` feature 后面。`testkit::take_copy_stats` 读并清零。
/// 计数按线程累计：每个测试在自己的线程上用 current_thread 运行时跑，同一个进程里并行跑多个测试也不串。
#[cfg(feature = "testkit")]
pub(crate) mod copy_stats {
    use std::cell::Cell;
    use std::sync::Arc;

    use agent_kernel::Event;

    thread_local! {
        // 派发时深拷贝 `effect_ctx.log` 的次数、字节数。
        static DISPATCH: Cell<(u64, u64)> = const { Cell::new((0, 0)) };
        // `dispatch_effects` 派发了至少一个非 `Abort` effect 的次数。
        static WAVES: Cell<u64> = const { Cell::new(0) };
        // `publish` 里 `Arc::make_mut` 真的发生拷贝的次数、字节数。
        static PUBLISH: Cell<(u64, u64)> = const { Cell::new((0, 0)) };
    }

    /// 记一次派发时 `effect_ctx.log` 的拷贝：它和快照日志不是同一个 `Arc`（`Arc::ptr_eq` 不成立）就记一次，
    /// 字节数是快照日志条数 × `size_of::<Event>()` 的槽位估算。
    pub(crate) fn dispatch_log(effect_log: &Arc<Vec<Event>>, snap_log: &Arc<Vec<Event>>) {
        if !Arc::ptr_eq(effect_log, snap_log) {
            let bytes = (snap_log.len() * std::mem::size_of::<Event>()) as u64;
            DISPATCH.with(|cell| {
                let (copies, total) = cell.get();
                cell.set((copies + 1, total + bytes));
            });
        }
    }

    /// 记一次 `publish` 里 `Arc::make_mut` 真的拷贝。
    pub(crate) fn publish_copy(bytes: u64) {
        PUBLISH.with(|cell| {
            let (copies, total) = cell.get();
            cell.set((copies + 1, total + bytes));
        });
    }

    /// 记一波派发。
    pub(crate) fn wave() {
        WAVES.with(|cell| cell.set(cell.get() + 1));
    }

    /// 读并清零：派发深拷贝次数、字节数、波数、发布真拷贝次数、字节数。
    pub(crate) fn take() -> (u64, u64, u64, u64, u64) {
        let (dispatch_copies, dispatch_bytes) = DISPATCH.with(|cell| cell.replace((0, 0)));
        let waves = WAVES.with(|cell| cell.replace(0));
        let (publish_copies, publish_bytes) = PUBLISH.with(|cell| cell.replace((0, 0)));
        (
            dispatch_copies,
            dispatch_bytes,
            waves,
            publish_copies,
            publish_bytes,
        )
    }
}

/// 把事件接到快照日志后面（`Arc::make_mut`）：没有 effect 拿着旧快照时原地追加，有就拷一次；
/// `testkit` 下真的发生拷贝时累加计数。
fn extend_snap_log(snap: &mut Snapshot, events: &[Event]) {
    #[cfg(feature = "testkit")]
    let copied = Arc::strong_count(&snap.log) > 1;
    let log = Arc::make_mut(&mut snap.log);
    #[cfg(feature = "testkit")]
    let copied_len = log.len();
    log.extend(events.iter().cloned());
    #[cfg(feature = "testkit")]
    if copied {
        copy_stats::publish_copy((copied_len * std::mem::size_of::<Event>()) as u64);
    }
}

/// 派发 effect（11）：`Abort` 已经在第 9 步做过；别的放进 `JoinSet`，回报当 `Done` 寄回信箱。
#[allow(
    clippy::too_many_arguments,
    reason = "派发要同时读快照日志、当前状态、扩一份 ctx，还要动取消代、JoinSet 和在途计数"
)]
async fn dispatch_effects(
    ctx: &EffectCtx,
    state: &State,
    shared: &Shared,
    weak_mailbox: &mpsc::WeakSender<Mail>,
    cancel_source: &mut CancelSource,
    joinset: &mut JoinSet<()>,
    in_flight: &mut usize,
    effects: Vec<Effect>,
) {
    #[cfg(feature = "testkit")]
    let mut dispatched = false;
    for effect in effects {
        match effect {
            Effect::Abort => {}
            other => {
                let sender = match weak_mailbox.upgrade() {
                    Some(sender) => sender,
                    None => break,
                };
                let mut effect_ctx = ctx.clone();
                {
                    let snap = lock_unpoisoned(&shared.snap);
                    effect_ctx.log = Arc::clone(&snap.log);
                    #[cfg(feature = "testkit")]
                    copy_stats::dispatch_log(&effect_ctx.log, &snap.log);
                }
                effect_ctx.state = Arc::new(state.clone());
                effect_ctx.cancel = cancel_source.token();
                let panic_effect = other.clone();
                *in_flight += 1;
                #[cfg(feature = "testkit")]
                {
                    dispatched = true;
                }
                joinset.spawn(async move {
                    let input = match guarded(run_effect(effect_ctx, other), None).await {
                        Ok(input) => input,
                        Err(GuardFail::Panicked { message }) => {
                            panic_input(&panic_effect, format!("the runtime panicked: {message}"))
                        }
                        Err(GuardFail::Cancelled) => {
                            panic_input(&panic_effect, "the runtime is shutting down".to_string())
                        }
                        Err(GuardFail::TimedOut) => {
                            unreachable!("driver: guarded has no timeout")
                        }
                    };
                    let _ = sender.send(Mail::Done { input }).await;
                });
            }
        }
    }
    #[cfg(feature = "testkit")]
    if dispatched {
        copy_stats::wave();
    }
    while joinset.try_join_next().is_some() {}
}

/// 把一个 effect 交给对应的执行器。
async fn run_effect(ctx: EffectCtx, effect: Effect) -> Input {
    match &effect {
        Effect::Prepare { .. } => crate::effects::prepare::prepare(ctx, effect).await,
        Effect::CallModel { .. } => crate::effects::model::model(ctx, effect).await,
        Effect::Gate { .. } => crate::effects::gate::gate(ctx, effect).await,
        Effect::Exec { .. } => crate::effects::exec::exec(ctx, effect).await,
        Effect::Abort => unreachable!("driver dispatches Abort itself"),
    }
}

/// 执行器整个 panic（或被取消）时换成 {#once} 表最后一栏的输入。
fn panic_input(effect: &Effect, message: String) -> Input {
    match effect {
        Effect::Prepare { epoch, .. } => Input::PrepareFailed {
            epoch: *epoch,
            message,
            usage: None,
        },
        Effect::CallModel { epoch, .. } => Input::ModelFailed {
            epoch: *epoch,
            class: FailClass::Invalid,
            message,
            usage: None,
        },
        Effect::Gate { epoch, calls, .. } => Input::Gated {
            epoch: *epoch,
            outcomes: calls
                .iter()
                .map(|call| GateItem {
                    call: call.clone(),
                    outcome: GateOutcome::Invalid {
                        error: message.clone(),
                    },
                })
                .collect(),
        },
        Effect::Exec { call } => Input::ToolDone {
            call: call.clone(),
            outcome: ToolOutcome::Unknown { note: message },
            usage: None,
        },
        Effect::Abort => unreachable!("Abort is not dispatched"),
    }
}

/// 停稳检查（12）：欠着、在途数是 0、信箱空才发 `Settled` 并清标记。
fn settle(shared: &Shared, in_flight: usize, inbox_empty: bool) {
    if in_flight != 0 || !inbox_empty {
        return;
    }
    let mut snap = lock_unpoisoned(&shared.snap);
    if snap.owed {
        snap.owed = false;
        let settled = status(&snap.state);
        if let Some(sender) = &snap.sender {
            let _ = sender.send(Update::Settled { status: settled });
        }
    }
}

/// 把一批事件依次折进状态。
fn fold(state: &mut State, events: &[Event]) {
    let mut next = state.clone();
    for event in events {
        next = evolve(next, event);
    }
    *state = next;
}

/// 输入的变体名（诊断行用）。
fn input_variant(input: &Input) -> &'static str {
    match input {
        Input::Send { .. } => "Send",
        Input::Resume { .. } => "Resume",
        Input::Cancel { .. } => "Cancel",
        Input::Recover => "Recover",
        Input::Prepared { .. } => "Prepared",
        Input::PrepareFailed { .. } => "PrepareFailed",
        Input::ModelDone { .. } => "ModelDone",
        Input::ModelFailed { .. } => "ModelFailed",
        Input::Gated { .. } => "Gated",
        Input::ToolDone { .. } => "ToolDone",
        Input::CustomEmit { .. } => "CustomEmit",
    }
}

/// 写“输入被拒”的诊断行。
fn write_rejected(ctx: &EffectCtx, variant: &str, reject: &Reject) {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!("input rejected {variant}: {reject:?}"));
    }
}

/// 第 8 步落盘失败时停下的 message。
fn append_failure(error: &StoreError) -> String {
    format!("could not write the session log: {error:?}")
}

/// 收尾（13）：中止在途的事，丢掉写锁，返回停止原因（`ctx` 随循环体一起丢掉）。
async fn finish(
    cancel_source: &mut CancelSource,
    joinset: &mut JoinSet<()>,
    lock: WriterLock,
    message: String,
) -> String {
    cancel_source.cancel();
    joinset.shutdown().await;
    drop(lock);
    message
}
