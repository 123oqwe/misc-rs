//! T5：`Gated`。

use super::common::advance;
use crate::prelude::*;
use crate::wave::wave;

/// T5：`phase=Exec`、epoch 对得上、`outcomes` 正好覆盖当前所有 `Pending` 调用才收（对不上是 `Unexpected`）。
/// `Invalid` 落 `ToolResult{Error}`，`Deny` 落 `ToolResult{Denied}`；剩下的有一个 `Ask` 就落 `Suspended{Approval{asks}}`；
/// 没有 `Ask`：按 W 取第一波，落 `ToolStarted`，发 `Exec`，其余保持 `Pending`；一个都不剩就按 K4。
pub(crate) fn gated(tx: &mut Tx, epoch: Seq, outcomes: Vec<GateItem>) -> Result<(), Reject> {
    let (phase, draft_epoch, pending, approved) = {
        let s = tx.state();
        let phase = s.phase.clone();
        let draft_epoch = s.epoch;
        let (pending, approved) = match &s.batch {
            Some(batch) => {
                let pending: Vec<CallId> = batch
                    .calls
                    .iter()
                    .filter(|call| call.state == CallState::Pending)
                    .map(|call| call.id.clone())
                    .collect();
                (pending, batch.approved.clone())
            }
            None => (Vec::new(), Vec::new()),
        };
        (phase, draft_epoch, pending, approved)
    };

    match phase {
        Phase::Ended => return Err(Reject::Ended),
        Phase::Exec => {}
        Phase::Idle | Phase::Model | Phase::AwaitApproval { .. } | Phase::Stopped { .. } => {
            return Err(Reject::Stale);
        }
    }
    if epoch != draft_epoch {
        return Err(Reject::Stale);
    }

    let mut outcome_map: BTreeMap<CallId, GateOutcome> = BTreeMap::new();
    for item in outcomes {
        if outcome_map
            .insert(item.call.clone(), item.outcome)
            .is_some()
        {
            return Err(Reject::Unexpected);
        }
    }
    let pending_set: BTreeSet<CallId> = pending.iter().cloned().collect();
    let outcome_set: BTreeSet<CallId> = outcome_map.keys().cloned().collect();
    if pending_set != outcome_set {
        return Err(Reject::Unexpected);
    }

    for call in &pending {
        match outcome_map.get(call) {
            Some(GateOutcome::Invalid { error }) => {
                tx.emit(EventBody::ToolResult {
                    call: call.clone(),
                    status: ResultStatus::Error,
                    content: vec![Block::Text {
                        text: error.clone(),
                    }],
                    labels: Labels::new(),
                });
            }
            Some(GateOutcome::Deny { reason }) => {
                tx.emit(EventBody::ToolResult {
                    call: call.clone(),
                    status: ResultStatus::Denied,
                    content: vec![Block::Text {
                        text: reason.clone(),
                    }],
                    labels: Labels::new(),
                });
            }
            Some(GateOutcome::Allow { .. }) | Some(GateOutcome::Ask { .. }) | None => {}
        }
    }

    let mut asks: Vec<Ask> = Vec::new();
    for call in &pending {
        if let Some(GateOutcome::Ask { reason, summary }) = outcome_map.get(call) {
            asks.push(Ask {
                call: call.clone(),
                reason: reason.clone(),
                summary: summary.clone(),
            });
        }
    }
    if !asks.is_empty() {
        tx.emit(EventBody::Suspended {
            reason: SuspendReason::Approval { asks },
        });
        return Ok(());
    }

    let mut allowed: Vec<(CallId, Concurrency, String)> = Vec::new();
    for call in &pending {
        if let Some(GateOutcome::Allow { info, reason }) = outcome_map.get(call) {
            allowed.push((call.clone(), info.concurrency.clone(), reason.clone()));
        }
    }
    if !allowed.is_empty() {
        let concs: Vec<Concurrency> = allowed.iter().map(|(_, c, _)| c.clone()).collect();
        let n = wave(&concs);
        for (call, _, reason) in allowed.iter().take(n) {
            let by = if approved.contains(call) {
                GrantBy::Approval
            } else {
                GrantBy::Rule
            };
            tx.emit(EventBody::ToolStarted {
                call: call.clone(),
                grant: Grant {
                    by,
                    reason: reason.clone(),
                },
            });
        }
        for (call, _, _) in allowed.iter().take(n) {
            tx.effect(Effect::Exec { call: call.clone() });
        }
        return Ok(());
    }

    advance(tx);
    Ok(())
}
