//! T9：`Cancel{Graceful}`；T10：`Cancel{Now}`；T11：`Cancel{End}`。

use crate::prelude::*;

/// T9：`phase` 是 `Model` 或 `Exec` 才收，落 `Suspended{Paused}`，不发任何事。
/// `Idle`、`AwaitApproval` 是 `NothingRunning`；已停是 `AlreadyStopped`。
pub(crate) fn cancel_graceful(tx: &mut Tx) -> Result<(), Reject> {
    match tx.state().phase.clone() {
        Phase::Ended => Err(Reject::Ended),
        Phase::Model | Phase::Exec => {
            tx.emit(EventBody::Suspended {
                reason: SuspendReason::Paused,
            });
            Ok(())
        }
        Phase::Idle | Phase::AwaitApproval { .. } => Err(Reject::NothingRunning),
        Phase::Stopped { .. } => Err(Reject::AlreadyStopped),
    }
}

/// T10：`phase` 是 `Model`、`Exec` 或 `Stopped{Paused}` 才收。所有 `Pending` 落 `ToolResult{Skipped}`，
/// 落 `Suspended{Interrupted{Cancelled}}`，发 `Abort`。别的阶段同 T9 的拒绝。
pub(crate) fn cancel_now(tx: &mut Tx) -> Result<(), Reject> {
    match tx.state().phase.clone() {
        Phase::Ended => return Err(Reject::Ended),
        Phase::Model | Phase::Exec => {}
        Phase::Stopped { why } => match why {
            StopWhy::Paused => {}
            StopWhy::Budget { .. } | StopWhy::Interrupted { .. } => {
                return Err(Reject::AlreadyStopped);
            }
        },
        Phase::Idle | Phase::AwaitApproval { .. } => return Err(Reject::NothingRunning),
    }
    let pending = {
        let s = tx.state();
        match &s.batch {
            Some(batch) => batch
                .calls
                .iter()
                .filter(|call| call.state == CallState::Pending)
                .map(|call| call.id.clone())
                .collect(),
            None => Vec::new(),
        }
    };
    for call in pending {
        tx.emit(EventBody::ToolResult {
            call,
            status: ResultStatus::Skipped,
            content: Vec::new(),
            labels: Labels::new(),
        });
    }
    tx.emit(EventBody::Suspended {
        reason: SuspendReason::Interrupted {
            cause: InterruptCause::Cancelled,
        },
    });
    tx.effect(Effect::Abort);
    Ok(())
}

/// T11：除 `Ended` 外都收。`Pending` 落 `Skipped`，`Running` 落 `Unknown`，落 `Ended`，发 `Abort`。
pub(crate) fn cancel_end(tx: &mut Tx) -> Result<(), Reject> {
    if tx.state().phase.clone() == Phase::Ended {
        return Err(Reject::Ended);
    }
    let calls = {
        let s = tx.state();
        match &s.batch {
            Some(batch) => batch
                .calls
                .iter()
                .map(|call| (call.id.clone(), call.state))
                .collect(),
            None => Vec::new(),
        }
    };
    for (call, state) in calls {
        match state {
            CallState::Pending => {
                tx.emit(EventBody::ToolResult {
                    call,
                    status: ResultStatus::Skipped,
                    content: Vec::new(),
                    labels: Labels::new(),
                });
            }
            CallState::Running => {
                tx.emit(EventBody::ToolResult {
                    call,
                    status: ResultStatus::Unknown,
                    content: Vec::new(),
                    labels: Labels::new(),
                });
            }
            CallState::Done => {}
        }
    }
    tx.emit(EventBody::Ended {});
    tx.effect(Effect::Abort);
    Ok(())
}
