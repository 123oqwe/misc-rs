//! T6：`Resume{Approval}`。

use super::common::advance;
use crate::prelude::*;

/// T6：不在 `AwaitApproval` 是 `NotAwaitingApproval`；`of` 不等于当前 `susp_seq` 是 `StaleApproval`；
/// `decisions` 没正好覆盖 `asks` 是 `BadDecisions`。落 `Resumed{Approval}`，被否的落 `ToolResult{Denied}`，然后按 K4。
pub(crate) fn resume_approval(
    tx: &mut Tx,
    of: Seq,
    decisions: Vec<CallDecision>,
) -> Result<(), Reject> {
    let (phase, asks, calls) = {
        let s = tx.state();
        let (asks, calls) = match &s.batch {
            Some(batch) => (batch.asks.clone(), batch.calls.clone()),
            None => (Vec::new(), Vec::new()),
        };
        (s.phase.clone(), asks, calls)
    };

    match phase {
        Phase::Ended => return Err(Reject::Ended),
        Phase::AwaitApproval { susp_seq } => {
            if of != susp_seq {
                return Err(Reject::StaleApproval);
            }
        }
        Phase::Idle | Phase::Model | Phase::Exec | Phase::Stopped { .. } => {
            return Err(Reject::NotAwaitingApproval);
        }
    }

    let mut seen: BTreeSet<CallId> = BTreeSet::new();
    for item in &decisions {
        if !seen.insert(item.call.clone()) {
            return Err(Reject::BadDecisions);
        }
    }
    let asks_set: BTreeSet<CallId> = asks.iter().cloned().collect();
    if seen != asks_set {
        return Err(Reject::BadDecisions);
    }

    tx.emit(EventBody::Resumed {
        cause: ResumeCause::Approval {
            of,
            decisions: decisions.clone(),
        },
    });

    for call in &calls {
        if let Some(item) = decisions.iter().find(|item| item.call == call.id) {
            if let Decision::Reject { note } = &item.decision {
                let content = match note {
                    Some(text) => vec![Block::Text { text: text.clone() }],
                    None => Vec::new(),
                };
                tx.emit(EventBody::ToolResult {
                    call: call.id.clone(),
                    status: ResultStatus::Denied,
                    content,
                    labels: Labels::new(),
                });
            }
        }
    }

    advance(tx);
    Ok(())
}
