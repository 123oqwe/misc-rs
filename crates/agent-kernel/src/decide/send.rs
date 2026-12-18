//! T1：`Send`。

use crate::prelude::*;

/// T1：`request_id` 见过，接受但不产生事件；否则落 `Inbound`；之前是 `Idle` 就接着 `step()`，别的阶段只落这一条。
/// 桩：拒绝 `Unexpected`。
pub(crate) fn send(
    tx: &mut Tx,
    inbound: InboundDraft,
    request_id: Option<String>,
) -> Result<(), Reject> {
    let _ = (tx, inbound, request_id);
    Err(Reject::Unexpected)
}
