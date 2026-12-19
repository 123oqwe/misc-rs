//! T14：`Recover`。

use crate::prelude::*;

/// T14：每个 `Running` 调用落 `ToolResult{Unknown}`（任何阶段）；之前的阶段是 `Model` 或 `Exec` 就再落
/// `Suspended{Interrupted{Crashed}}`；别的不动；重复发不产生事件。
pub(crate) fn recover(tx: &mut Tx) -> Result<(), Reject> {
    let state = tx.state();
    let was = state.phase.clone();
    let batch = state.batch.clone();
    if was == Phase::Ended {
        return Err(Reject::Ended);
    }
    if let Some(batch) = batch {
        for call in batch.calls {
            if call.state == CallState::Running {
                tx.emit(EventBody::ToolResult {
                    call: call.id,
                    status: ResultStatus::Unknown,
                    content: Vec::new(),
                    labels: Labels::new(),
                });
            }
        }
    }
    if was == Phase::Model || was == Phase::Exec {
        tx.emit(EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Crashed,
            },
        });
    }
    Ok(())
}
