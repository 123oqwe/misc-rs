//! T1：`Send`。

use super::common::step;
use crate::prelude::*;

/// T1：`request_id` 见过，接受但不产生事件；否则落 `Inbound`；之前是 `Idle` 就接着 `step()`，别的阶段只落这一条。
pub(crate) fn send(
    tx: &mut Tx,
    inbound: InboundDraft,
    request_id: Option<String>,
) -> Result<(), Reject> {
    if tx.state().phase == Phase::Ended {
        return Err(Reject::Ended);
    }
    if let Some(r) = &request_id {
        if tx.state().request_ids.contains(r) {
            return Ok(());
        }
    }
    let was_idle = tx.state().phase == Phase::Idle;
    tx.emit(EventBody::Inbound {
        origin: inbound.origin,
        content: inbound.content,
        labels: inbound.labels,
        request_id,
    });
    if was_idle {
        step(tx);
    }
    Ok(())
}
