//! T5：`Gated`。

use crate::prelude::*;

/// T5：`phase=Exec`、epoch 对得上、`outcomes` 正好覆盖当前所有 `Pending` 调用才收（对不上是 `Unexpected`）。
/// `Invalid` 落 `ToolResult{Error}`，`Deny` 落 `ToolResult{Denied}`；剩下的有一个 `Ask` 就落 `Suspended{Approval{asks}}`；
/// 没有 `Ask`：按 W 取第一波，落 `ToolStarted`，发 `Exec`，其余保持 `Pending`；一个都不剩就按 K4。
/// 桩：拒绝 `Unexpected`。
pub(crate) fn gated(tx: &mut Tx, epoch: Seq, outcomes: Vec<GateItem>) -> Result<(), Reject> {
    let _ = (tx, epoch, outcomes);
    Err(Reject::Unexpected)
}
