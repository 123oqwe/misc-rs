//! decide 的两个公共函数：K3 `step`、K4 `advance`。

use crate::prelude::*;

/// K3：预算超了（`steps ≥ max_steps` 或 `cost_micros ≥ max_cost_micros`）落 `Suspended{Budget{kind}}`；
/// 没超发 `Prepare{epoch, force=false, cuts}`。预算在这里查，T2 压缩之后再查一次花费（T2.budget_cost）。
pub(crate) fn step(tx: &mut Tx) {
    let s = tx.state();
    let steps = s.steps;
    let cost = s.cost_micros;
    let max_steps = s.limits.max_steps;
    let max_cost = s.limits.max_cost_micros;
    let epoch = s.epoch;
    let cuts = s.cuts.clone();
    if max_steps.is_some_and(|m| steps >= m) {
        tx.emit(EventBody::Suspended {
            reason: SuspendReason::Budget {
                kind: BudgetKind::Steps,
            },
        });
        return;
    }
    if max_cost.is_some_and(|m| cost >= m) {
        tx.emit(EventBody::Suspended {
            reason: SuspendReason::Budget {
                kind: BudgetKind::Cost,
            },
        });
        return;
    }
    tx.effect(Effect::Prepare {
        epoch,
        force: false,
        cuts,
    });
}

/// K4：批没收尾时，有 `Running` 的就什么都不发，否则发 `Gate{epoch, 所有 Pending, approved}`；
/// 批已收尾时，欠一次模型调用就 `step()`，否则回 `Idle`。
pub(crate) fn advance(tx: &mut Tx) {
    let s = tx.state();
    let epoch = s.epoch;
    let batch = s.batch.clone();
    let owed = s.owed();
    let Some(batch) = batch else {
        if owed {
            step(tx);
        }
        return;
    };
    if batch
        .calls
        .iter()
        .any(|call| call.state == CallState::Running)
    {
        return;
    }
    let calls = batch
        .calls
        .iter()
        .filter(|call| call.state == CallState::Pending)
        .map(|call| call.id.clone())
        .collect();
    tx.effect(Effect::Gate {
        epoch,
        calls,
        approved: batch.approved,
    });
}
