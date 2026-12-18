//! T15：`CustomEmit`。

use crate::prelude::*;

/// T15：除 `Ended` 外都落一条 `Custom`。桩：拒绝 `Unexpected`。
pub(crate) fn custom_emit(
    tx: &mut Tx,
    owner: String,
    kind: String,
    data: Json,
) -> Result<(), Reject> {
    let _ = (tx, owner, kind, data);
    Err(Reject::Unexpected)
}
