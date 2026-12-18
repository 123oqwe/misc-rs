//! decide 的产出（3.5、T16）：要做的事、拒绝原因、`Step`。

use crate::prelude::*;

/// 要做的事（3.5）：5 种。每个发出去的 effect 运行时恰好回一个输入（R10）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Effect {
    /// 跑钩子 1 和压缩器。
    Prepare {
        /// 发出时的 epoch，回报原样带回（K2）。
        epoch: Seq,
        /// 是否强制压缩。
        force: bool,
        /// 允许的压缩切点，升序。
        #[serde(default)]
        cuts: Vec<Seq>,
    },
    /// 调模型。
    CallModel {
        /// 发出时的 epoch，回报原样带回（K2）。
        epoch: Seq,
        /// 发出这个 effect 时日志的最后一条 seq；视图截到这里。
        upto: Seq,
    },
    /// 过闸门。
    Gate {
        /// 发出时的 epoch，回报原样带回（K2）。
        epoch: Seq,
        /// 这一批里所有还没开始的调用。
        #[serde(default)]
        calls: Vec<CallId>,
        /// 这一批里日志上已有批准的调用。
        #[serde(default)]
        approved: Vec<CallId>,
    },
    /// 执行一个调用；它的 `ToolStarted` 已经落盘。
    Exec {
        /// 哪个调用。
        call: CallId,
    },
    /// 停掉本进程里这个会话所有在途的事。
    Abort,
}

/// 拒绝原因（T16）：封闭集合。被拒绝的输入不产生事件。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum Reject {
    /// 会话已经关闭。
    Ended,
    /// 批准对应的不是当前这次停下（T6）。
    StaleApproval,
    /// 决定没有正好覆盖被问到的调用（T6）。
    BadDecisions,
    /// 现在不在等批准（T6）。
    NotAwaitingApproval,
    /// 没有可以继续的（T12、T13）。
    NothingToResume,
    /// 没有在跑的事，不用停（T9、T10）。
    NothingRunning,
    /// 已经停了（T9、T10）。
    AlreadyStopped,
    /// 预算不够，要先给新上限（T12、T13）。
    NeedBudget,
    /// 回报对不上当前的 epoch、阶段或调用（K2、T2–T7）。
    Stale,
    /// `Gated` 的结果没有正好覆盖所有 `Pending` 调用（T5）。
    Unexpected,
}

/// decide 的结果：接受（事件和要做的事）或拒绝。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Step {
    /// 接受：先落这些事件，再做这些事。
    Accepted {
        /// 要落盘的事件，seq 连续。
        events: Vec<Event>,
        /// 落盘之后要做的事。
        effects: Vec<Effect>,
    },
    /// 拒绝：不产生事件。
    Rejected(Reject),
}
