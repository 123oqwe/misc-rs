//! T3：`ModelDone`；T4：`ModelFailed`。

use super::common::step;
use crate::prelude::*;

/// T3：epoch 对得上、欠一次模型调用、`phase` 是 `Model` 或 `Stopped{Paused}` 才收，否则 `Stale`。
/// 落 `AssistantMessage`（分配 CallId）和 `Usage`。之前是 `Stopped{Paused}` 到此为止；否则有 `ToolCall` 块就发
/// `Gate{epoch, 全部调用, approved=[]}`，没有就欠模型调用时 `step()`、不欠回 `Idle`。有没有工具调用只看内容，和 `stop` 无关。
#[allow(
    clippy::too_many_arguments,
    reason = "参数和 Input::ModelDone 的字段一一对应"
)]
pub(crate) fn model_done(
    tx: &mut Tx,
    epoch: Seq,
    upto: Seq,
    content: Vec<Block>,
    stop: StopReason,
    usage: Usage,
    model: String,
    served_by: String,
    labels: Labels,
) -> Result<(), Reject> {
    let _ = served_by;
    let (phase, draft_epoch, owed, last_seq) = {
        let s = tx.state();
        (s.phase.clone(), s.epoch, s.owed(), s.last_seq)
    };
    if phase == Phase::Ended {
        return Err(Reject::Ended);
    }
    let paused = phase
        == Phase::Stopped {
            why: StopWhy::Paused,
        };
    if phase != Phase::Model && !paused {
        return Err(Reject::Stale);
    }
    if epoch != draft_epoch {
        return Err(Reject::Stale);
    }
    if !owed {
        return Err(Reject::Stale);
    }
    let am_seq = last_seq.saturating_add(1);
    let mut ids = Vec::new();
    let mut content2 = Vec::new();
    let mut k = 0usize;
    for block in content {
        match block {
            Block::ToolCall {
                name, args, raw, ..
            } => {
                let cid = CallId(format!("c{am_seq}_{k}"));
                ids.push(cid.clone());
                content2.push(Block::ToolCall {
                    id: cid,
                    name,
                    args,
                    raw,
                });
                k += 1;
            }
            other => content2.push(other),
        }
    }
    tx.emit(EventBody::AssistantMessage {
        content: content2,
        stop,
        model,
        upto,
        labels,
    });
    tx.emit(EventBody::Usage(usage));
    if paused {
        return Ok(());
    }
    if !ids.is_empty() {
        let gate_epoch = tx.state().epoch;
        tx.effect(Effect::Gate {
            epoch: gate_epoch,
            calls: ids,
            approved: Vec::new(),
        });
        return Ok(());
    }
    if tx.state().owed() {
        step(tx);
    }
    Ok(())
}

/// T4：`phase=Model` 且 epoch 对得上才收，否则 `Stale`。先落 `Usage`（有的话）。`ContextOverflow` 且这一步没压缩过：
/// 发 `Prepare{epoch, force=true, cuts}`；已压缩过：落 `Interrupted{Failed{ContextOverflow}}`；`Cancelled`：落
/// `Interrupted{Cancelled}`；其余落 `Interrupted{Failed{class, message}}`。
pub(crate) fn model_failed(
    tx: &mut Tx,
    epoch: Seq,
    class: FailClass,
    message: String,
    usage: Option<Usage>,
) -> Result<(), Reject> {
    let (phase, draft_epoch) = {
        let s = tx.state();
        (s.phase.clone(), s.epoch)
    };
    if phase == Phase::Ended {
        return Err(Reject::Ended);
    }
    if phase != Phase::Model {
        return Err(Reject::Stale);
    }
    if epoch != draft_epoch {
        return Err(Reject::Stale);
    }
    if let Some(usage) = usage {
        tx.emit(EventBody::Usage(usage));
    }
    let (compacted, cuts, epoch_now) = {
        let s = tx.state();
        (s.compacted_this_step, s.cuts.clone(), s.epoch)
    };
    match class {
        FailClass::ContextOverflow => {
            if !compacted {
                tx.effect(Effect::Prepare {
                    epoch: epoch_now,
                    force: true,
                    cuts,
                });
            } else {
                tx.emit(EventBody::Suspended {
                    reason: SuspendReason::Interrupted {
                        cause: InterruptCause::Failed { class, message },
                    },
                });
            }
        }
        FailClass::Cancelled => {
            tx.emit(EventBody::Suspended {
                reason: SuspendReason::Interrupted {
                    cause: InterruptCause::Cancelled,
                },
            });
        }
        FailClass::Transient
        | FailClass::Overloaded
        | FailClass::Auth
        | FailClass::Invalid
        | FailClass::Refused
        | FailClass::Prepare => {
            tx.emit(EventBody::Suspended {
                reason: SuspendReason::Interrupted {
                    cause: InterruptCause::Failed { class, message },
                },
            });
        }
    }
    Ok(())
}
