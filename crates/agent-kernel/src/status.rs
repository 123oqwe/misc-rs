//! 对外状态（3.3）：由状态算出。

use crate::prelude::*;

/// 对外的会话状态（3.3、R15）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Status {
    /// 空闲。
    Idle,
    /// 在跑。
    Running,
    /// 停着，等调用方。
    Suspended {
        /// 停的种类。
        reason: SuspendKind,
    },
    /// 被中断。
    Interrupted {
        /// 中断的原因（出错时只带 class，不带出错文字）。
        cause: StopCause,
        /// 让它停下的那条 `Suspended` 的 seq（= `state.epoch`）。要出错文字，用 `subscribe(of)` 取那条事件。
        of: Seq,
    },
    /// 永久关闭。
    Ended,
}

/// 对外状态里停的种类（3.3）：`Approval | Paused | Budget`。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum SuspendKind {
    /// 等人工批准。
    Approval {
        /// 那条 `Suspended` 事件的 seq；批准时要带上它。
        of: Seq,
    },
    /// 调用方要求停。
    Paused,
    /// 预算用完。
    Budget {
        /// 哪一种预算。
        kind: BudgetKind,
    },
}

/// 由状态算出对外状态（3.3）。`Stopped{Interrupted{cause}}` → `Interrupted{cause, of: state.epoch}`。桩：恒为 `Idle`。
pub fn status(state: &State) -> Status {
    match &state.phase {
        Phase::Idle => Status::Idle,
        Phase::Model | Phase::Exec => Status::Running,
        Phase::AwaitApproval { susp_seq } => Status::Suspended {
            reason: SuspendKind::Approval { of: *susp_seq },
        },
        Phase::Stopped { why } => match why {
            StopWhy::Paused => Status::Suspended {
                reason: SuspendKind::Paused,
            },
            StopWhy::Budget { kind } => Status::Suspended {
                reason: SuspendKind::Budget { kind: *kind },
            },
            StopWhy::Interrupted { cause } => Status::Interrupted {
                cause: *cause,
                of: state.epoch,
            },
        },
        Phase::Ended => Status::Ended,
    }
}
