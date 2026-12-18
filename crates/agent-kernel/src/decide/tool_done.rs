//! T7：`ToolDone`。

use crate::prelude::*;

/// T7：该调用是 `Running` 才收，否则 `Stale`。落 `Usage{call}`（有的话）和 `ToolResult`；
/// `phase=Exec` 按 K4；停着的时候只落结果，不发任何事。桩：拒绝 `Unexpected`。
pub(crate) fn tool_done(
    tx: &mut Tx,
    call: CallId,
    outcome: ToolOutcome,
    usage: Option<Usage>,
) -> Result<(), Reject> {
    let _ = (tx, call, outcome, usage);
    Err(Reject::Unexpected)
}
