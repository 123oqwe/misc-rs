//! T9：`Cancel{Graceful}`；T10：`Cancel{Now}`；T11：`Cancel{End}`。

use crate::prelude::*;

/// T9：`phase` 是 `Model` 或 `Exec` 才收，落 `Suspended{Paused}`，不发任何事。
/// `Idle`、`AwaitApproval` 是 `NothingRunning`；已停是 `AlreadyStopped`。桩：拒绝 `Unexpected`。
pub(crate) fn cancel_graceful(tx: &mut Tx) -> Result<(), Reject> {
    let _ = tx;
    Err(Reject::Unexpected)
}

/// T10：`phase` 是 `Model`、`Exec` 或 `Stopped{Paused}` 才收。所有 `Pending` 落 `ToolResult{Skipped}`，
/// 落 `Suspended{Interrupted{Cancelled}}`，发 `Abort`。别的阶段同 T9 的拒绝。桩：拒绝 `Unexpected`。
pub(crate) fn cancel_now(tx: &mut Tx) -> Result<(), Reject> {
    let _ = tx;
    Err(Reject::Unexpected)
}

/// T11：除 `Ended` 外都收。`Pending` 落 `Skipped`，`Running` 落 `Unknown`，落 `Ended`，发 `Abort`。
/// 桩：拒绝 `Unexpected`。
pub(crate) fn cancel_end(tx: &mut Tx) -> Result<(), Reject> {
    let _ = tx;
    Err(Reject::Unexpected)
}
