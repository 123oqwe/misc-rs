//! 造上下文和小类型的函数（R19）：`ToolCtx`、`HookCtx`、`AssembleCtx`、`CompactCtx`、`EffectCtx`、模型增量出口、调模型的口，
//! 不经 `Runtime` 起会话的 `spawn_session`、直接造订阅的 `update_stream`，
//! 以及看工具交出了什么的几个观察口（进度、`emit`、`add_usage`）。这些类型是 `#[non_exhaustive]`（R1），
//! 别的包的测试只能经这里拿到；拿到以后公开字段可以直接改（例如 `ctx.cancel = source.token()`）。
//!
//! 固定值：会话编号一律是 `test-session`，`tool_ctx` 的调用编号是 `c3_0`（格式 `c<助手消息的 seq>_<序号>`，3.1）。
//! 这里造的东西都不连真的运行时，不读真实时间，不联网。

use std::collections::BTreeMap;
use std::sync::{Arc, Mutex, OnceLock};

use async_trait::async_trait;
use tokio::sync::{broadcast, mpsc};

use agent_kernel::{
    CallId, CancelMode, Event, InboundDraft, Input, Json, Reject, Seq, SessionId, State, Status,
    TruncateLimits, Update, Usage,
};

use crate::driver::{self, DriverStart};
use crate::effect_ctx::EffectCtx;
use crate::handles::{
    lock_unpoisoned, Blobs, CancelSource, CancelToken, DeltaOut, DeltaSink, EmitLink, Emitter,
    ModelCaller, ModelLink, ProgressOut, ProgressSink, RuntimeHandle, RuntimeLink,
};
use crate::registry::Table;
use crate::runtime::{
    AskMode, CallError, Clock, Overrides, RuntimeError, SecretError, Secrets, Session,
    SessionConfig,
};
use crate::subscribe::UpdateStream;
use crate::testkit::fake_provider::FakeProvider;
use crate::traits::{
    AssembleCtx, Caps, CompactCtx, CompactError, CompactionDraft, Compactor, Compat, Env, HookCtx,
    KeyRef, ModelDelta, ModelEntry, ModelError, ModelMessage, ModelRequest, ModelResponse, Price,
    Provider, Store, Timeouts, ToolCtx, WriterLock,
};

/// 测试出口记下的增量，按到达顺序（R19）。
pub type DeltaLog = Arc<Mutex<Vec<ModelDelta>>>;

/// 测试出口记下的工具进度，按到达顺序（R19）。
pub type ProgressLog = Arc<Mutex<Vec<String>>>;

/// 测试用 `Emitter` 记下的 `(kind, data)`，按调用顺序（R19）。
pub type EmitLog = Arc<Mutex<Vec<(String, Json)>>>;

/// 这里造的上下文用的会话编号。
const TEST_SESSION: &str = "test-session";

/// `tool_ctx` 用的调用编号。
const TEST_CALL: &str = "c3_0";

/// 会话编号 `test-session`。
fn test_session() -> SessionId {
    SessionId(TEST_SESSION.to_string())
}

/// 造一个工具上下文（R3、RT6）：
/// - `session` 是 `test-session`，`call` 是 `c3_0`，`env` 是传进来的。
/// - `blobs` 是 `Blobs::new(store, test-session)`：存、读 `store` 里 `test-session` 这个会话的内容块，规矩见 `Blobs`
///   （所以测试要先在 `store` 里建这个会话，再把引用内容块的事件追加进日志）。
/// - `cancel` 永远不会取消（发送端随即丢掉）；要测取消就换掉：`ctx.cancel = source.token()`。
/// - `progress` 收下就丢；要看工具交了什么，换成 `progress_sink()` 的。
/// - `emit` 收下就丢，每次都返回 `Ok(())`；要看交了什么，换成 `emitter()` 的。
/// - `rt` 句柄不连真的运行时：每个方法都返回 `NotOpen`，不 panic。`start(cfg)` 是 `NotOpen{id: cfg.id}`，`cfg.id` 为空时
///   是 `NotOpen{id: ""}`（空编号）；`open`、`subscribe`、`status` 是 `NotOpen{id}`；`send`、`continue_`、`cancel` 是
///   `Failed(NotOpen{id})`。
/// - 还没报过用量：`tool_usage(&ctx)` 是 `None`。
pub fn tool_ctx(env: Arc<dyn Env>, store: Arc<dyn Store>) -> ToolCtx {
    let session = test_session();
    ToolCtx {
        blobs: Blobs::new(store, session.clone()),
        session,
        call: CallId(TEST_CALL.to_string()),
        env,
        cancel: CancelSource::new().token(),
        progress: ProgressSink::channel(1).0,
        emit: Emitter {
            link: Arc::new(LogEmit { log: None }),
        },
        rt: RuntimeHandle {
            link: Arc::new(Detached),
        },
        usage: Arc::new(Mutex::new(None)),
    }
}

/// 工具到现在为止经 `add_usage` 报的用量，已经按 `add_usage` 的规矩加总（R2）；没报过是 `None`。
/// `ToolCtx` 的克隆共用同一份，所以把 `ctx.clone()` 交给工具、留着原来的这个来看。
pub fn tool_usage(ctx: &ToolCtx) -> Option<Usage> {
    lock_unpoisoned(&ctx.usage).clone()
}

/// 造一个工具进度出口（R19）：交进来的不丢，按顺序记进返回的列表。测工具用：`ctx.progress = sink`。
pub fn progress_sink() -> (ProgressSink, ProgressLog) {
    let log: ProgressLog = Arc::new(Mutex::new(Vec::new()));
    (
        ProgressSink {
            out: ProgressOut::Log(Arc::clone(&log)),
        },
        log,
    )
}

/// 造一个发 `CustomEmit` 的口（R19）：每次 `emit` 都按顺序把 `(kind, data)` 记进返回的列表，返回 `Ok(())`。
/// 测工具或扩展用：`ctx.emit = emitter`。
pub fn emitter() -> (Emitter, EmitLog) {
    let log: EmitLog = Arc::new(Mutex::new(Vec::new()));
    (
        Emitter {
            link: Arc::new(LogEmit {
                log: Some(Arc::clone(&log)),
            }),
        },
        log,
    )
}

/// 造一个钩子上下文（R4）：会话编号是 `test-session`，`state` 原样放进去（只读）。
pub fn hook_ctx(state: State, env: Arc<dyn Env>) -> HookCtx {
    HookCtx {
        session: test_session(),
        state: Arc::new(state),
        env,
    }
}

/// 造一个装配上下文（4.4、R17）：会话编号是 `test-session`，`config`、`own_events` 原样放进去；`ro_roots` 是空的，
/// 要用的测试自己改这个字段。
pub fn assemble_ctx(env: Arc<dyn Env>, config: Json, own_events: Vec<Event>) -> AssembleCtx {
    AssembleCtx {
        session: test_session(),
        config,
        env,
        ro_roots: Vec::new(),
        own_events,
    }
}

/// 造一个压缩器上下文（R21）：会话编号是 `test-session`，别的字段原样放进去；`model` 一般用 `model_caller` 造。
pub fn compact_ctx(
    cuts: Vec<Seq>,
    force: bool,
    view: Vec<ModelMessage>,
    usage: Option<Usage>,
    model: ModelCaller,
) -> CompactCtx {
    CompactCtx {
        session: test_session(),
        cuts,
        force,
        view,
        usage,
        model,
    }
}

/// 造一个模型增量出口（R19）：交进来的增量不丢，按顺序记进返回的列表，测 Provider 用。
pub fn delta_sink() -> (DeltaSink, DeltaLog) {
    let log: DeltaLog = Arc::new(Mutex::new(Vec::new()));
    (
        DeltaSink {
            out: DeltaOut::Log(Arc::clone(&log)),
        },
        log,
    )
}

/// 造一个调模型的口（R19）：每次 `call` 都转给 `provider.stream`，测压缩器用（配 `FakeProvider` 看它请求了哪个条目）。
/// 发出去的 `ModelRequest`：
/// - `model` 是传进来的条目名，`None` 时是 `fake`；`system`、`messages` 原样；`tools` 为空；`images` 为空；`effort` 为 `None`。
/// - `entry` 是固定的假条目：`vendor`、`protocol`、`id` 都是 `fake`，`base_url` 为空串，`key` 是 `{ env = "FAKE_API_KEY" }`，
///   `window` 为 0，价格全是 0（`above` 为 `None`），`caps` 全是 false，`compat` 是默认值，`options` 为空，`timeouts` 是默认值。
/// - `models` 是空表；`secrets` 对任何引用都返回 `fake-key`。
/// - `sink` 不连任何接收端：增量丢掉。
///
/// 取消信号永远不会取消，所以 `FakeReply::UntilCancelled` 经这里调会一直不回。
pub fn model_caller(provider: Arc<dyn Provider>) -> ModelCaller {
    ModelCaller {
        link: Arc::new(ProviderLink { provider }),
    }
}

/// 造一个执行器上下文（R9），测四个执行器和驱动用；拿到以后公开字段可以直接改。默认值：
/// - `session` 是 `test-session`；`store`、`env` 是传进来的；`log` 空；`state` 是 `State::new()`；`system` 是空串；
///   `tools`、`extensions` 空。
/// - `compactor` 总回 `Ok(None)`（不压）；要看它收到了什么、按脚本压，换成 `FakeCompactor`。
/// - `provider` 是 `FakeProvider::new(vec![])`（一被调就 panic：脚本是空的）；`model` 是 `fake`；`entry` 是 `model_caller`
///   文档里那个假条目；`models` 是空表；`secrets` 对任何引用都返回 `fake-key`；`effort` 是 `None`。
/// - `model_caller` 对任何取消信号都造 `model_caller(那个空的 FakeProvider)`。
/// - `rt` 什么都不连（同 `tool_ctx`）。
/// - `updates` 是 `broadcast::channel(1024)` 的发送端（接收端随即丢掉）；测试用 `ctx.updates.subscribe()` 看进度。
/// - `diagnostics` 是 `None`；`cancel` 永远不会取消；`abort_grace_ms` 是 2000；`truncate` 是
///   `{max_lines: 2000, max_bytes: 51200}`；`ask` 是 `Suspend`；`redacts` 是 `false`。
pub fn effect_ctx(env: Arc<dyn Env>, store: Arc<dyn Store>) -> EffectCtx {
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let caller_provider: Arc<dyn Provider> = provider.clone();
    EffectCtx {
        session: test_session(),
        store,
        env,
        log: Arc::new(Vec::new()),
        state: Arc::new(State::new()),
        system: String::new(),
        tools: Arc::new(BTreeMap::new()),
        extensions: Arc::new(Vec::new()),
        compactor: Arc::new(NeverCompact),
        provider,
        model: "fake".to_string(),
        entry: fake_entry(),
        models: Arc::new(Table::new()),
        secrets: Arc::new(FakeSecrets),
        effort: None,
        model_caller: Arc::new(move |_: CancelToken| model_caller(Arc::clone(&caller_provider))),
        rt: RuntimeHandle {
            link: Arc::new(Detached),
        },
        updates: broadcast::channel(1024).0,
        diagnostics: None,
        cancel: CancelSource::new().token(),
        abort_grace_ms: 2000,
        truncate: TruncateLimits {
            max_lines: 2000,
            max_bytes: 51200,
        },
        ask: AskMode::Suspend,
        redacts: false,
    }
}

/// 不经 `Runtime` 起一个会话的驱动（4.3），驱动卡的测试用：建容量 64 的信箱，`on_exit` 什么都不做，其余原样交给驱动的
/// `spawn`。`started` 有值就先直接落盘（`start` 的做法），再依次处理 `inputs`；结果同 `spawn`：第一步里 `append` 失败是
/// `Store(e)`，第一步里 panic 是 `Stopped{message}`。
pub async fn spawn_session(
    ctx: EffectCtx,
    lock: WriterLock,
    started: Option<Event>,
    inputs: Vec<Input>,
    clock: Arc<dyn Clock>,
) -> Result<Session, RuntimeError> {
    let (mailbox, inbox) = mpsc::channel(64);
    driver::spawn(DriverStart {
        ctx,
        lock,
        mailbox,
        inbox,
        started,
        inputs,
        clock,
        on_exit: Box::new(|| {}),
    })
    .await
}

/// 直接造一个订阅（RT8），订阅卡的单测用：参数原样交给 `UpdateStream::new`（含义见那里）。
pub fn update_stream(
    backlog: Vec<Event>,
    from: Seq,
    live: Option<broadcast::Receiver<Update>>,
    stopped: Arc<OnceLock<String>>,
    head: Seq,
    settled: Option<Status>,
) -> UpdateStream {
    UpdateStream::new(backlog, from, live, stopped, head, settled)
}

/// `effect_ctx` 用的压缩器：总回 `Ok(None)`（不压）。
struct NeverCompact;

#[async_trait]
impl Compactor for NeverCompact {
    /// 回 `Ok(None)`。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let _ = ctx;
        Ok(None)
    }
}

/// 测试件的 `Emitter` 背后：有列表就记进去，都返回 `Ok(())`。
struct LogEmit {
    /// 记到哪里；`None` 是收下就丢。
    log: Option<EmitLog>,
}

#[async_trait]
impl EmitLink for LogEmit {
    /// 记下 `(kind, data)`（有列表的话），返回 `Ok(())`。
    async fn emit(&self, kind: String, data: Json) -> Result<(), Reject> {
        if let Some(log) = &self.log {
            lock_unpoisoned(log).push((kind, data));
        }
        Ok(())
    }
}

/// 测试件的运行时句柄背后：什么都不连，每个方法都是 `NotOpen`。
struct Detached;

#[async_trait]
impl RuntimeLink for Detached {
    /// `NotOpen{id: cfg.id}`，`cfg.id` 为空时是空编号。
    async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError> {
        Err(RuntimeError::NotOpen {
            id: cfg.id.unwrap_or_default(),
        })
    }

    /// `NotOpen{id}`。
    async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError> {
        let _ = (store, over);
        Err(RuntimeError::NotOpen { id: id.clone() })
    }

    /// `Failed(NotOpen{id})`。
    async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        let _ = (inbound, request_id);
        Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() }))
    }

    /// `Failed(NotOpen{id})`。
    async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError> {
        Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() }))
    }

    /// `Failed(NotOpen{id})`。
    async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError> {
        let _ = mode;
        Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() }))
    }

    /// `NotOpen{id}`。
    fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError> {
        let _ = from;
        Err(RuntimeError::NotOpen { id: id.clone() })
    }

    /// `NotOpen{id}`。
    fn status(&self, id: &SessionId) -> Result<Status, RuntimeError> {
        Err(RuntimeError::NotOpen { id: id.clone() })
    }
}

/// 测试件的 `ModelCaller` 背后：拼一个假请求转给 Provider（见 `model_caller`）。
struct ProviderLink {
    /// 转给谁。
    provider: Arc<dyn Provider>,
}

#[async_trait]
impl ModelLink for ProviderLink {
    /// 拼好假请求，调 `provider.stream`，取消信号永远不会取消。
    async fn call(
        &self,
        model: Option<String>,
        system: String,
        messages: Vec<ModelMessage>,
    ) -> Result<ModelResponse, ModelError> {
        let req = ModelRequest {
            sink: DeltaSink::channel(1).0,
            model: model.unwrap_or_else(|| "fake".to_string()),
            entry: fake_entry(),
            models: Arc::new(Table::new()),
            secrets: Arc::new(FakeSecrets),
            effort: None,
            system,
            tools: Vec::new(),
            messages,
            images: BTreeMap::new(),
        };
        self.provider.stream(req, CancelSource::new().token()).await
    }
}

/// `model_caller` 用的假模型条目（值见 `model_caller`）。
fn fake_entry() -> ModelEntry {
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

/// `model_caller` 用的假秘密来源：对任何引用都返回 `fake-key`。
struct FakeSecrets;

impl Secrets for FakeSecrets {
    /// 返回 `fake-key`。
    fn get(&self, key: &KeyRef) -> Result<String, SecretError> {
        let _ = key;
        Ok("fake-key".to_string())
    }
}
