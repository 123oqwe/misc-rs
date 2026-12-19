//! T12：`Resume{Continue}`；T13：`Resume{Budget}`。

use super::common::advance;
use crate::prelude::*;

/// T12：`Stopped{Paused}` 或 `Stopped{Interrupted}` 才收；落 `Resumed{Continue}`，按 K4。
/// `Stopped{Budget}` 是 `NeedBudget`；`AwaitApproval` 和没停的是 `NothingToResume`。
pub(crate) fn resume_continue(tx: &mut Tx) -> Result<(), Reject> {
    match tx.state().phase.clone() {
        Phase::Ended => Err(Reject::Ended),
        Phase::Stopped { why } => match why {
            StopWhy::Budget { .. } => Err(Reject::NeedBudget),
            StopWhy::Paused | StopWhy::Interrupted { .. } => {
                tx.emit(EventBody::Resumed {
                    cause: ResumeCause::Continue,
                });
                advance(tx);
                Ok(())
            }
        },
        Phase::Idle | Phase::Model | Phase::AwaitApproval { .. } | Phase::Exec => {
            Err(Reject::NothingToResume)
        }
    }
}

/// T13：只在 `Stopped{Budget}` 收（否则 `NothingToResume`）。新上限还是不够走一步是 `NeedBudget`，不落事件；
/// 否则落 `Resumed{Budget}`，按 K4。
pub(crate) fn resume_budget(tx: &mut Tx, limits: Limits) -> Result<(), Reject> {
    let phase = tx.state().phase.clone();
    if phase == Phase::Ended {
        return Err(Reject::Ended);
    }
    if !matches!(
        phase,
        Phase::Stopped {
            why: StopWhy::Budget { .. }
        }
    ) {
        return Err(Reject::NothingToResume);
    }
    let steps = tx.state().steps;
    let cost = tx.state().cost_micros;
    if limits.max_steps.is_some_and(|m| steps >= m)
        || limits.max_cost_micros.is_some_and(|m| cost >= m)
    {
        return Err(Reject::NeedBudget);
    }
    tx.emit(EventBody::Resumed {
        cause: ResumeCause::Budget { limits },
    });
    advance(tx);
    Ok(())
}
