//! T7：`ToolDone`。

use super::common::advance;
use crate::prelude::*;

/// T7：阶段 `Ended` 拒 `Ended`；该调用在批里是 `Running` 才收，否则 `Stale`。落 `Usage{call}`（有的话）和
/// `ToolResult`；之前是 `Exec` 按 K4 往前走，停着的时候只落结果，不发任何事。
pub(crate) fn tool_done(
    tx: &mut Tx,
    call: CallId,
    outcome: ToolOutcome,
    usage: Option<Usage>,
) -> Result<(), Reject> {
    let (phase, running) = {
        let s = tx.state();
        let phase = s.phase.clone();
        let running = match &s.batch {
            Some(batch) => batch
                .calls
                .iter()
                .any(|entry| entry.id == call && entry.state == CallState::Running),
            None => false,
        };
        (phase, running)
    };
    if phase == Phase::Ended {
        return Err(Reject::Ended);
    }
    if !running {
        return Err(Reject::Stale);
    }
    let was_exec = phase == Phase::Exec;
    if let Some(found) = usage {
        tx.emit(EventBody::Usage(Usage {
            call: Some(call.clone()),
            ..found
        }));
    }
    let (status, content, labels) = match outcome {
        ToolOutcome::Ok { content, labels } => (ResultStatus::Ok, content, labels),
        ToolOutcome::Error { content } => (ResultStatus::Error, content, Labels::new()),
        ToolOutcome::Unknown { note } => (
            ResultStatus::Unknown,
            vec![Block::Text { text: note }],
            Labels::new(),
        ),
    };
    tx.emit(EventBody::ToolResult {
        call,
        status,
        content,
        labels,
    });
    if was_exec {
        advance(tx);
    }
    Ok(())
}
