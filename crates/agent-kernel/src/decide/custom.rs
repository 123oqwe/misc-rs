//! T15：`CustomEmit`。

use crate::prelude::*;

/// T15：除 `Ended` 外都落一条 `Custom`，三个字段原样，不发事。
pub(crate) fn custom_emit(
    tx: &mut Tx,
    owner: String,
    kind: String,
    data: Json,
) -> Result<(), Reject> {
    if tx.state().phase == Phase::Ended {
        return Err(Reject::Ended);
    }
    tx.emit(EventBody::Custom { owner, kind, data });
    Ok(())
}
