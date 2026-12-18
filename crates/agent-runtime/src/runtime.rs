//! 运行时和会话（4.2、R15）：七个调用 `start`、`open`、`list`、`send`、`resume`、`cancel`、`subscribe`，加只读的 `status`。
//!
//! 另有：构造参数（RT1）、`SessionConfig` 和 `Overrides`（R15、G5）、`AskMode`（G6、R11 第 4 步）、`CallError`，
//! 以及 `handles.rs` 里给工具的运行时句柄在真运行时这一侧的实现（R3）。`Emitter`、`ModelCaller` 在真运行时这一侧的实现，
//! 和默认的时钟、编号生成器、秘密来源的 `impl`，在 `links.rs`（R3、R21、RT1）。

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

use async_trait::async_trait;
use serde::{Deserialize, Serialize};

use agent_kernel::{
    CancelMode, InboundDraft, Json, Labels, Limits, Names, Reject, ResumeCause, Seq, SessionId,
    Status, TruncateLimits,
};

use crate::driver::Core;
use crate::handles::RuntimeLink;
use crate::registry::{Registry, Table};
use crate::subscribe::UpdateStream;
use crate::traits::{EnvError, KeyRef, ModelEntry, SessionMeta, StoreError};

/// 时钟（RT1）：事件的 `at_ms` 和内核的 `now_ms` 都从这里来。
pub trait Clock: Send + Sync {
    /// 现在的毫秒数（RT1）。
    fn now_ms(&self) -> u64;
}

/// 编号生成器（RT1）：调用方没指定会话编号时用它生成，格式见 G12。
pub trait IdGen: Send + Sync {
    /// 生成一个新的会话编号（RT1、G12）。
    fn session_id(&self) -> SessionId;
}

/// 秘密来源（RT1、N15）：默认读环境变量；Phase 3 换成保险箱。
pub trait Secrets: Send + Sync {
    /// 按引用取一个密钥；只在 Provider 里调（SEC2）。
    fn get(&self, key: &KeyRef) -> Result<String, SecretError>;
}

/// 取密钥失败（RT1）：信息里不许带密钥本身（G11）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SecretError {
    /// 原因。
    pub message: String,
}

/// 诊断出口（第 7 节 `--debug`）：运行时把每件事的开始和结束、Provider 的重试（`ModelDelta::Retry`）、钩子耗时，
/// 一行一条交给它。只是诊断：不影响事件、结果和退出码。行的写法见 `05-runtime-driver.md#diagnostics`。
pub trait Diagnostics: Send + Sync {
    /// 交一行诊断，不带换行符。
    fn line(&self, text: &str);
}

/// 默认的时钟（RT1）：系统时间。`impl Clock` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct SystemClock;

/// 默认的编号生成器（RT1）：生成符合 G12 的随机编号。`impl IdGen` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct RandomIds;

/// 默认的秘密来源（RT1）：读环境变量。`impl Secrets` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct EnvSecrets;

/// 运行时自己可配的几个数（R7、R10、3.9、SEC12）。运行时不读文件，由调用方从配置里取好交进来（第 2 节）。内容块的两个上限
/// 不在这里：由 Store 把关，造 Store 时给（D1、SEC12）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RuntimeOptions {
    /// 各扩展在配置里的那张表 `[ext.<名字>]`，原样：装配时交给那个扩展（`AssembleCtx.config`，R17）；钩子超时取其中的 `timeout_ms`，没写的用 30000（R7、5.5）。
    pub ext: BTreeMap<String, Json>,
    /// `Abort` 时等工具回来的宽限（毫秒），默认 2000（R10、RT10）。
    pub abort_grace_ms: u64,
    /// 给模型看的截断上限：`[limits] tool_output_max_lines`、`tool_output_max_bytes`（3.9、SEC12）。
    pub truncate: TruncateLimits,
}

/// 构造运行时要给的东西（RT1、4.4）：名字表、运行时要读的两张文件表、时钟、编号生成器、秘密来源、可配的数。
pub struct RuntimeParts {
    /// 6 张代码类的表（5.1）。
    pub registry: Registry,
    /// 模型表（5.2）：按 `Names.model` 取条目，按条目的 `protocol` 取 Provider。
    pub models: Table<ModelEntry>,
    /// 提示词表（5.2）：装配时取 `system`（4.4）。
    pub prompts: Table<String>,
    /// 时钟（RT1）。
    pub clock: Arc<dyn Clock>,
    /// 编号生成器（RT1）。
    pub ids: Arc<dyn IdGen>,
    /// 秘密来源（RT1）。
    pub secrets: Arc<dyn Secrets>,
    /// 诊断出口（第 7 节 `--debug`）；`None` 就不出诊断。
    pub diagnostics: Option<Arc<dyn Diagnostics>>,
    /// 可配的数。
    pub options: RuntimeOptions,
}

/// 运行时（4.2）：开会话、重新打开会话、列会话。
#[non_exhaustive]
pub struct Runtime {}

impl Runtime {
    /// 构造运行时（RT1）。
    pub fn new(parts: RuntimeParts) -> Runtime {
        let _ = parts;
        todo!()
    }

    /// 调用 1：开一个新会话；按名字装配，记进 `SessionStarted.names`（4.4、R15）。
    ///
    /// 编号已经在、但日志是空的会话（上次 `start` 做到一半进程没了），照新会话接着开；日志不空才是 `Store(Exists{id})`。
    pub async fn start(&self, cfg: SessionConfig) -> Result<Session, RuntimeError> {
        let _ = cfg;
        todo!()
    }

    /// 调用 2：重新打开会话；用 `SessionStarted.root` 重建 Env，按记下的名字重新装配，然后发 `Recover`（4.4、T14）。
    pub async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<Session, RuntimeError> {
        let _ = (store, id, over);
        todo!()
    }

    /// 调用 3：列出某个存储里的全部会话（4.2、R15，`openagent sessions`）。
    pub async fn list(&self, store: &str) -> Result<Vec<SessionMeta>, RuntimeError> {
        let _ = store;
        todo!()
    }
}

/// 一个打开着的会话（4.2）：一个会话一个驱动任务、一个信箱（4.3）。五个方法原样转给驱动的 `Core`（`driver.rs`）。
#[derive(Clone)]
#[non_exhaustive]
pub struct Session {
    /// 会话对外的那一半：信箱的发送端、快照、停止原因、广播（4.3）。
    pub(crate) core: Arc<Core>,
}

impl Session {
    /// 调用 4：发一条消息（T1）；在跑时排队，提交时落盘（R1-6）。钩子 3 在这条消息上出错或超时：
    /// 什么都不落，返回 `Failed(Withheld{message})`（R7）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。
    ///
    /// 调用方等结果的唯一规矩：在订阅流上读，记“见过的最大 seq”= max（读到的事件的 seq，这条订阅的 `head()`）；
    /// 见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才算数，之前读到的 `Settled` 丢掉。`Lagged` 之后重新订阅：
    /// 新订阅的 `head()` 一定不小于接受点，这时先看 `settled()`，`Some` 就是结果，`None` 接着读到第一条 `Settled`。一次
    /// 等待里又发了命令（例如收到停止信号时发的 `cancel`）被接受：接受点取大的那个。
    pub async fn send(
        &self,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        self.core.send(inbound, request_id).await
    }

    /// 调用 5：继续，`Continue`、`Approval{of, decisions}` 或 `Budget{limits}`（T6、T12、T13）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。调用方等结果的规矩同 `send`。
    pub async fn resume(&self, cause: ResumeCause) -> Result<Seq, CallError> {
        self.core.resume(cause).await
    }

    /// 调用 6：停，`Graceful`、`Now` 或 `End`（T9–T11）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。调用方等结果的规矩同 `send`。
    pub async fn cancel(&self, mode: CancelMode) -> Result<Seq, CallError> {
        self.core.cancel(mode).await
    }

    /// 调用 7：订阅；先补 `seq >= from` 的落盘事件，再接实时的（RT8）。
    pub fn subscribe(&self, from: Seq) -> UpdateStream {
        self.core.subscribe(from)
    }

    /// 只读查询：当前对外状态（R15，不算在七个调用里）。
    pub fn status(&self) -> Status {
        self.core.status()
    }
}

// ───────────────────────────── 句柄背后的真实现 ─────────────────────────────
// `handles.rs` 里的 `RuntimeHandle` 只做转发，转给下面的实现（包内私有接口 `RuntimeLink`）。字段由补这个文件的卡按 spec 定。
// `Emitter`、`ModelCaller` 的真实现在 `links.rs`。测试件那一侧的实现在 `testkit/ctx.rs`。

/// `RuntimeHandle` 在真运行时这一侧的实现（R3）：转给本进程里的运行时，每个方法的意思见 `RuntimeHandle` 上的同名方法。
#[allow(dead_code, reason = "骨架")]
pub(crate) struct LiveRuntimeLink {}

#[async_trait]
impl RuntimeLink for LiveRuntimeLink {
    /// 开一个新会话，返回编号（R3、P2-A）。
    async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError> {
        let _ = cfg;
        todo!()
    }

    /// 重新打开一个会话，返回编号（R3、P2-A 的 `resume` 参数）。
    async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError> {
        let _ = (store, id, over);
        todo!()
    }

    /// 给本进程里打开着的会话发一条消息（R3、T1），返回 `Session::send` 给的接受点；会话没在本进程里打开是 `Failed(NotOpen)`。
    async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        let _ = (id, inbound, request_id);
        todo!()
    }

    /// 让会话接着做，只发 `Resume{Continue}`（R3、T12），返回 `Session::resume` 给的接受点。
    async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError> {
        let _ = id;
        todo!()
    }

    /// 停一个会话（R3、T9–T11），返回 `Session::cancel` 给的接受点。
    async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError> {
        let _ = (id, mode);
        todo!()
    }

    /// 订阅一个会话（R3、RT8）。
    fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError> {
        let _ = (id, from);
        todo!()
    }

    /// 查一个会话的对外状态（R3、R15）。
    fn status(&self, id: &SessionId) -> Result<Status, RuntimeError> {
        let _ = id;
        todo!()
    }
}

/// 开会话的参数（4.2 `start`、R15、G5）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SessionConfig {
    /// 调用方指定的会话编号；没有就由编号生成器生成（R15、3.1、G12）。
    pub id: Option<SessionId>,
    /// 存储表里的名字。
    pub store: String,
    /// 工作目录（Env 的根），记进 `SessionStarted.root`（3.3）。
    pub root: PathBuf,
    /// 只读根：可信层的 skill 目录、可信的配置目录和项目的 `.git`（清单和顺序由调用方定，命令行的见 `11-cli.md#open` 第 10 步）。交给 Env，也原样放进各扩展的 `AssembleCtx.ro_roots`；不记在日志里（G5）。
    pub ro_roots: Vec<PathBuf>,
    /// 装配用到的名字，记进 `SessionStarted.names`（4.4）。
    pub names: Names,
    /// 预算上限，记进 `SessionStarted.limits`（3.3）。
    pub limits: Limits,
    /// 标签，记进 `SessionStarted.labels`（3.3）。
    pub labels: Labels,
    /// 钩子 2 汇总是 `Ask` 时怎么办（G6、R11 第 4 步）；不记在日志里，重新打开时由 `Overrides.ask` 重新给。
    pub ask: AskMode,
}

/// 重新打开时能改的和要重新给的（4.2 `open`、4.4、G5）：中途只有模型能换（N22）；根目录改不了（3.3）。
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Overrides {
    /// 换模型；记成 `Custom{owner="runtime", kind=KIND_MODEL_SWITCH}`（N22）。
    pub model: Option<String>,
    /// 只读根：可信层的 skill 目录、可信的配置目录和项目的 `.git`（清单和顺序由调用方定，命令行的见 `11-cli.md#open` 第 10 步）。交给 Env，也原样放进各扩展的 `AssembleCtx.ro_roots`；不在日志里，重新打开时要重新给（G5）。
    pub ro_roots: Vec<PathBuf>,
    /// 钩子 2 汇总是 `Ask` 时怎么办，不在日志里，重新打开时要重新给（G6、R11 第 4 步）。
    pub ask: AskMode,
}

/// 钩子 2 汇总是 `Ask` 时怎么办（G6、R11 第 4 步）：`suspend | deny`，默认 `suspend`。
/// 闸门执行器第 4 步读它；agent-std 的权限档 `ask` 键用同一个类型，命令行把权限档里的值传进 `SessionConfig.ask`。
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum AskMode {
    /// 停下等批准（默认）。
    #[default]
    Suspend,
    /// 按拒绝，理由固定为 `approval is not available in this session`（G6）。
    Deny,
}

/// `send`、`resume`、`cancel`（`Session` 上的和 `RuntimeHandle` 上的）的错误（4.2）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CallError {
    /// 内核拒绝（T16），什么都没落。
    Rejected(Reject),
    /// 运行时出错：钩子 3 在 `send` 上失败（R7）、会话已经停掉（R13）、会话没在本进程里打开等。
    Failed(RuntimeError),
}

/// 运行时的错误（4.2、R13、R14、4.4、第 8 节）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RuntimeError {
    /// 存储出错，含 `Locked`（RT11）、`UnsupportedLogVersion`（S6）、`BadSessionId`（G12）。
    Store(StoreError),
    /// 指定的 Env 起不来，会话不开（R14）。
    Env(EnvError),
    /// 名字表里查不到（4.4、5.3 规矩 4）。
    UnknownName {
        /// 哪张表。
        table: String,
        /// 查不到的名字。
        name: String,
    },
    /// 装配失败，报出是哪个扩展（第 8 节：MCP 服务起不来或握手超时）。
    Assemble {
        /// 扩展名。
        name: String,
        /// 原因。
        message: String,
    },
    /// 会话已经停掉（R13：append 失败），只能重新 `open`。
    Stopped {
        /// 原因。
        message: String,
    },
    /// 这个会话没在本进程里打开（句柄用，RT11）。
    NotOpen {
        /// 会话编号。
        id: SessionId,
    },
    /// 钩子 3 在 send 进来的内容上出错（R7），什么都没落。
    Withheld {
        /// 原因。
        message: String,
    },
}
