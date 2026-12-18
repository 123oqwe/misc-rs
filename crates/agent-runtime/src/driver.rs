//! 驱动循环（4.3、R9）：只管循环、信箱、落盘、发布、中止、停稳。一个会话一个任务，一个信箱。
//!
//! 会话对外的那一半是 `Core`（`Session` 里放的就是 `Arc<Core>`）；起驱动的是 `spawn(DriverStart)`，`start`、`open` 和
//! testkit 的 `spawn_session` 都经它。四个执行器在 `effects/`，每个是 `async fn(ctx, effect) -> Input`（R9）。

use std::sync::Arc;

use tokio::sync::{mpsc, oneshot};

use agent_kernel::{CancelMode, Event, InboundDraft, Input, ResumeCause, Seq, Status};

use crate::effect_ctx::EffectCtx;
use crate::runtime::{CallError, Clock, RuntimeError, Session};
use crate::subscribe::UpdateStream;
use crate::traits::WriterLock;

/// 信箱里的一条（4.3）：调用方的命令，或某件事做完的回报。
#[allow(dead_code, reason = "骨架")]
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

/// 会话对外的那一半（4.2、4.3）：`Session` 的五个方法原样转给它。字段由驱动卡按 spec 定：信箱的发送端，和一个共享的
/// `Arc`（快照、停止原因、“收尾做完”的信号、广播发送端、`ctx`）。
#[allow(dead_code, reason = "骨架")]
pub(crate) struct Core {}

impl Core {
    /// 发一条消息：内容先过内容入口（钩子 3 出错是 `Failed(Withheld{message})`），再寄进信箱、等回复；成功时返回接受点
    /// （含义见 `Session::send`）。
    pub(crate) async fn send(
        &self,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        let _ = (inbound, request_id);
        todo!()
    }

    /// 发 `Resume{cause}`，等回复；成功时返回接受点（含义见 `Session::send`）。
    pub(crate) async fn resume(&self, cause: ResumeCause) -> Result<Seq, CallError> {
        let _ = cause;
        todo!()
    }

    /// 发 `Cancel{mode}`，等回复；成功时返回接受点（含义见 `Session::send`）。
    pub(crate) async fn cancel(&self, mode: CancelMode) -> Result<Seq, CallError> {
        let _ = mode;
        todo!()
    }

    /// 订阅（RT8）：在快照锁里取补发的事件、`head`、`settled` 并登记接收端（见 `subscribe.rs`）。
    pub(crate) fn subscribe(&self, from: Seq) -> UpdateStream {
        let _ = from;
        todo!()
    }

    /// 快照里的状态折出的对外状态；不等、不出错，停掉之后是最后一次折叠出的状态。
    pub(crate) fn status(&self) -> Status {
        todo!()
    }
}

/// 起驱动要给的东西（4.3）：`start`、`open` 各造一份交给 `spawn`；testkit 的 `spawn_session` 也造。
#[allow(dead_code, reason = "骨架")]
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

/// 起一个会话的驱动任务（4.3），等第一步（`started`、`inputs`）做完再返回：成功是 `Session`；第一步里 `append` 失败是
/// `Store(e)`；第一步里 panic 是 `Stopped{message}`。
/// 两种失败都等收尾做完才返回：那一刻写锁已经放掉，`on_exit` 已经调过。
#[allow(dead_code, reason = "骨架")]
pub(crate) async fn spawn(start: DriverStart) -> Result<Session, RuntimeError> {
    let _ = start;
    todo!()
}
