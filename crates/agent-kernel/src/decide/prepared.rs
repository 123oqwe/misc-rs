//! T2：`Prepared`；T2b：`PrepareFailed`。

use crate::prelude::*;

/// T2：`phase=Model` 且 epoch 对得上才收，否则 `Stale`。收下后按顺序：
/// 1. 落 `Usage`（有的话）。
/// 2. 带了压缩结果但 `upto` 不在 `cuts` 里：落 `Suspended{Interrupted{Failed{Prepare, message}}}`，
///    `message` 是 `compaction cut <upto> is not a legal cut`（`<upto>` 写十进制数）。到此为止。
/// 3. `force=true` 却没带压缩结果：落 `Suspended{Interrupted{Failed{ContextOverflow, message}}}`，
///    `message` 是 `context overflow: compaction produced no result`。到此为止。
/// 4. 落 `Compacted`（有的话）、注入的 `Inbound(origin=Extension)`。
/// 5. `limits.max_cost_micros` 是 `Some(m)` 且草稿的 `cost_micros >= m`：落 `Suspended{Budget{Cost}}`，不发 `CallModel`，到此为止（`T2.budget_cost`）。
/// 6. 发 `CallModel{epoch, upto=此刻最后一条 seq}`。
///
/// 第 2、3 种情况下，注入的消息和压缩结果都丢掉。
pub(crate) fn prepared(
    tx: &mut Tx,
    epoch: Seq,
    force: bool,
    injected: Vec<InboundDraft>,
    compaction: Option<Compaction>,
    usage: Option<Usage>,
) -> Result<(), Reject> {
    if tx.state().phase == Phase::Ended {
        return Err(Reject::Ended);
    }
    if tx.state().phase != Phase::Model {
        return Err(Reject::Stale);
    }
    if epoch != tx.state().epoch {
        return Err(Reject::Stale);
    }
    if let Some(usage) = usage {
        tx.emit(EventBody::Usage(usage));
    }
    let bad_cut = match &compaction {
        Some(compaction) if !tx.state().cuts.contains(&compaction.upto) => Some(compaction.upto),
        Some(_) | None => None,
    };
    if let Some(upto) = bad_cut {
        tx.emit(EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Failed {
                    class: FailClass::Prepare,
                    message: format!("compaction cut {upto} is not a legal cut"),
                },
            },
        });
        return Ok(());
    }
    if force && compaction.is_none() {
        tx.emit(EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Failed {
                    class: FailClass::ContextOverflow,
                    message: String::from("context overflow: compaction produced no result"),
                },
            },
        });
        return Ok(());
    }
    if let Some(compaction) = compaction {
        tx.emit(EventBody::Compacted {
            upto: compaction.upto,
            summary: compaction.summary,
            labels: compaction.labels,
        });
    }
    for draft in injected {
        tx.emit(EventBody::Inbound {
            origin: draft.origin,
            content: draft.content,
            labels: draft.labels,
            request_id: None,
        });
    }
    let max_cost = tx.state().limits.max_cost_micros;
    let cost = tx.state().cost_micros;
    if max_cost.is_some_and(|m| cost >= m) {
        tx.emit(EventBody::Suspended {
            reason: SuspendReason::Budget {
                kind: BudgetKind::Cost,
            },
        });
        return Ok(());
    }
    let draft_epoch = tx.state().epoch;
    let upto = tx.state().last_seq;
    tx.effect(Effect::CallModel {
        epoch: draft_epoch,
        upto,
    });
    Ok(())
}

/// T2b：`phase=Model` 且 epoch 对得上才收，否则 `Stale`。先落 `Usage`（有的话），
/// 再落 `Suspended{Interrupted{Failed{Prepare, message}}}`。
pub(crate) fn prepare_failed(
    tx: &mut Tx,
    epoch: Seq,
    message: String,
    usage: Option<Usage>,
) -> Result<(), Reject> {
    if tx.state().phase == Phase::Ended {
        return Err(Reject::Ended);
    }
    if tx.state().phase != Phase::Model {
        return Err(Reject::Stale);
    }
    if epoch != tx.state().epoch {
        return Err(Reject::Stale);
    }
    if let Some(usage) = usage {
        tx.emit(EventBody::Usage(usage));
    }
    tx.emit(EventBody::Suspended {
        reason: SuspendReason::Interrupted {
            cause: InterruptCause::Failed {
                class: FailClass::Prepare,
                message,
            },
        },
    });
    Ok(())
}
