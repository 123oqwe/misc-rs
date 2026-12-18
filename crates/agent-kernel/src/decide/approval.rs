//! T6：`Resume{Approval}`。

use crate::prelude::*;

/// T6：不在 `AwaitApproval` 是 `NotAwaitingApproval`；`of` 不等于当前 `susp_seq` 是 `StaleApproval`；
/// `decisions` 没正好覆盖 `asks` 是 `BadDecisions`。落 `Resumed{Approval}`，被否的落 `ToolResult{Denied}`，然后按 K4。
/// 桩：拒绝 `Unexpected`。
pub(crate) fn resume_approval(
    tx: &mut Tx,
    of: Seq,
    decisions: Vec<CallDecision>,
) -> Result<(), Reject> {
    let _ = (tx, of, decisions);
    Err(Reject::Unexpected)
}
