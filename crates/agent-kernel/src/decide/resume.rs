//! T12：`Resume{Continue}`；T13：`Resume{Budget}`。

use crate::prelude::*;

/// T12：`Stopped{Paused}` 或 `Stopped{Interrupted}` 才收；落 `Resumed{Continue}`，按 K4。
/// `Stopped{Budget}` 是 `NeedBudget`；`AwaitApproval` 和没停的是 `NothingToResume`。桩：拒绝 `Unexpected`。
pub(crate) fn resume_continue(tx: &mut Tx) -> Result<(), Reject> {
    let _ = tx;
    Err(Reject::Unexpected)
}

/// T13：只在 `Stopped{Budget}` 收（否则 `NothingToResume`）。新上限还是不够走一步是 `NeedBudget`，不落事件；
/// 否则落 `Resumed{Budget}`，按 K4。桩：拒绝 `Unexpected`。
pub(crate) fn resume_budget(tx: &mut Tx, limits: Limits) -> Result<(), Reject> {
    let _ = (tx, limits);
    Err(Reject::Unexpected)
}
