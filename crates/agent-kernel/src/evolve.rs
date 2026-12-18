//! evolve：把一条事件折叠进状态（3.6 的 evolve 表）。状态只由它改（总原则 1）。

use crate::prelude::*;

/// 按 3.6 的 evolve 表把一条事件折叠进状态；全函数，`Custom`、`Unknown` 只推进 last_seq。
/// `Suspended{Interrupted{cause}}` → `phase = Stopped{Interrupted{cause 去掉 message}}`（`StopCause`，I6）。桩：原样返回。
pub fn evolve(mut state: State, event: &Event) -> State {
    let old_phase = state.phase.clone();
    state.last_seq = event.seq;
    match &event.body {
        EventBody::SessionStarted {
            session,
            names,
            limits,
            ..
        } => {
            state.session = session.clone();
            state.names = names.clone();
            state.limits = limits.clone();
            state.phase = Phase::Idle;
            state.epoch = event.seq;
        }
        EventBody::Inbound { request_id, .. } => {
            state.last_inbound = event.seq;
            if let Some(request_id) = request_id {
                state.request_ids.insert(request_id.clone());
            }
            if old_phase == Phase::Idle {
                state.phase = Phase::Model;
            }
        }
        EventBody::AssistantMessage { content, upto, .. } => {
            state.steps = state.steps.saturating_add(1);
            state.last_msg = event.seq;
            state.last_upto = *upto;
            state.compacted_this_step = false;
            let mut calls = Vec::new();
            for block in content {
                if let Block::ToolCall { id, .. } = block {
                    calls.push(id.clone());
                }
            }
            if calls.is_empty() {
                if state.last_inbound <= *upto {
                    state.cuts.push(event.seq);
                }
            } else {
                state.batch = Some(Batch {
                    msg: event.seq,
                    calls: calls
                        .into_iter()
                        .map(|id| BatchCall {
                            id,
                            state: CallState::Pending,
                        })
                        .collect(),
                    asks: Vec::new(),
                    approved: Vec::new(),
                });
            }
            if old_phase == Phase::Model {
                state.phase = state.resting();
            }
        }
        EventBody::ToolStarted { call, .. } => {
            if let Some(batch) = state.batch.as_mut() {
                for item in &mut batch.calls {
                    if &item.id == call {
                        item.state = CallState::Running;
                    }
                }
            }
        }
        EventBody::ToolResult { call, .. } => {
            state.last_result = event.seq;
            let mut closed = false;
            if let Some(batch) = state.batch.as_mut() {
                for item in &mut batch.calls {
                    if &item.id == call {
                        item.state = CallState::Done;
                    }
                }
                closed = batch.calls.iter().all(|item| item.state == CallState::Done);
            }
            if closed {
                state.batch = None;
                if state.last_inbound <= state.last_upto {
                    state.cuts.push(event.seq);
                }
            }
            if old_phase == Phase::Exec && state.batch.is_none() {
                state.phase = Phase::Model;
            }
        }
        EventBody::Suspended { reason } => match reason {
            SuspendReason::Approval { asks } => {
                state.phase = Phase::AwaitApproval {
                    susp_seq: event.seq,
                };
                if let Some(batch) = state.batch.as_mut() {
                    batch.asks = asks.iter().map(|ask| ask.call.clone()).collect();
                }
                state.epoch = event.seq;
                state.compacted_this_step = false;
            }
            SuspendReason::Paused => {
                state.phase = Phase::Stopped {
                    why: StopWhy::Paused,
                };
            }
            SuspendReason::Budget { kind } => {
                state.phase = Phase::Stopped {
                    why: StopWhy::Budget { kind: *kind },
                };
                state.epoch = event.seq;
                state.compacted_this_step = false;
            }
            SuspendReason::Interrupted { cause } => {
                let cause = match cause {
                    InterruptCause::Cancelled => StopCause::Cancelled,
                    InterruptCause::Crashed => StopCause::Crashed,
                    InterruptCause::Failed { class, .. } => StopCause::Failed { class: *class },
                };
                state.phase = Phase::Stopped {
                    why: StopWhy::Interrupted { cause },
                };
                state.epoch = event.seq;
                state.compacted_this_step = false;
            }
        },
        EventBody::Resumed { cause } => match cause {
            ResumeCause::Approval { decisions, .. } => {
                if let Some(batch) = state.batch.as_mut() {
                    let mut approved = batch.approved.clone();
                    for call in &batch.calls {
                        let approved_now = decisions.iter().any(|decision| {
                            decision.call == call.id
                                && matches!(decision.decision, Decision::Approve { .. })
                        });
                        if approved_now && !approved.contains(&call.id) {
                            approved.push(call.id.clone());
                        }
                    }
                    batch.approved = approved;
                    batch.asks.clear();
                }
                state.epoch = event.seq;
                state.phase = Phase::Exec;
            }
            ResumeCause::Continue => {
                state.epoch = event.seq;
                state.phase = state.resting();
            }
            ResumeCause::Budget { limits } => {
                state.limits = limits.clone();
                state.epoch = event.seq;
                state.phase = state.resting();
            }
        },
        EventBody::Compacted { upto, .. } => {
            state.compacted_upto = *upto;
            state.cuts.retain(|cut| cut > upto);
            state.compacted_this_step = true;
        }
        EventBody::Usage(usage) => {
            state.cost_micros = state.cost_micros.saturating_add(usage.cost_micros);
        }
        EventBody::Custom { .. } | EventBody::Unknown(_) => {}
        EventBody::Ended {} => {
            state.phase = Phase::Ended;
        }
    }
    state
}
