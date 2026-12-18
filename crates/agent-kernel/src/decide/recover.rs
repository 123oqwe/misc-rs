//! T14：`Recover`。

use crate::prelude::*;

/// T14：每个 `Running` 调用落 `ToolResult{Unknown}`（任何阶段）；之前的阶段是 `Model` 或 `Exec` 就再落
/// `Suspended{Interrupted{Crashed}}`；别的不动；重复发不产生事件。桩：拒绝 `Unexpected`。
pub(crate) fn recover(tx: &mut Tx) -> Result<(), Reject> {
    let _ = tx;
    Err(Reject::Unexpected)
}
