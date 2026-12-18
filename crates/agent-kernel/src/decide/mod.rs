//! decide：状态、输入、时间 → 事件和要做的事（3.7）。
//!
//! 这里只做分派：按输入种类交给一条规则（一条规则一个函数，T1–T15，T8 撤回），分派之后套规则 U。
//! 规则在 K1 的草稿 `Tx` 上产生事件和要做的事；返回 `Err` 就整体拒绝，不产生任何事件。
//! 规则 U：带用量的回报被规则以 `Stale` 拒绝时改为接受，只落一条 `Usage`（I14）。

use crate::prelude::*;

mod approval;
mod cancel;
mod common;
mod custom;
mod gated;
mod model;
mod prepared;
mod recover;
mod resume;
mod send;
mod tool_done;

/// 内核唯一的决定函数（第 3 节、K1）：只读状态，不改状态；结果只取决于（状态、输入、时间）（I5）。
pub fn decide(state: &State, input: Input, now_ms: u64) -> Step {
    let report_usage = carried_usage(&input);
    let mut tx = Tx::new(state, now_ms);
    let outcome = match input {
        Input::Send {
            inbound,
            request_id,
        } => send::send(&mut tx, inbound, request_id),
        Input::Resume { cause } => match cause {
            ResumeCause::Approval { of, decisions } => {
                approval::resume_approval(&mut tx, of, decisions)
            }
            ResumeCause::Continue => resume::resume_continue(&mut tx),
            ResumeCause::Budget { limits } => resume::resume_budget(&mut tx, limits),
        },
        Input::Cancel { mode } => match mode {
            CancelMode::Graceful => cancel::cancel_graceful(&mut tx),
            CancelMode::Now => cancel::cancel_now(&mut tx),
            CancelMode::End => cancel::cancel_end(&mut tx),
        },
        Input::Recover => recover::recover(&mut tx),
        Input::Prepared {
            epoch,
            force,
            injected,
            compaction,
            usage,
        } => prepared::prepared(&mut tx, epoch, force, injected, compaction, usage),
        Input::PrepareFailed {
            epoch,
            message,
            usage,
        } => prepared::prepare_failed(&mut tx, epoch, message, usage),
        Input::ModelDone {
            epoch,
            upto,
            content,
            stop,
            usage,
            model,
            served_by,
            labels,
        } => model::model_done(
            &mut tx, epoch, upto, content, stop, usage, model, served_by, labels,
        ),
        Input::ModelFailed {
            epoch,
            class,
            message,
            usage,
        } => model::model_failed(&mut tx, epoch, class, message, usage),
        Input::Gated { epoch, outcomes } => gated::gated(&mut tx, epoch, outcomes),
        Input::ToolDone {
            call,
            outcome,
            usage,
        } => tool_done::tool_done(&mut tx, call, outcome, usage),
        Input::CustomEmit { owner, kind, data } => custom::custom_emit(&mut tx, owner, kind, data),
    };
    match outcome {
        Ok(()) => tx.finish(),
        Err(Reject::Stale) => match report_usage {
            Some(usage) => usage_only(state, now_ms, usage),
            None => Step::Rejected(Reject::Stale),
        },
        Err(reject) => Step::Rejected(reject),
    }
}

/// 规则 U：接受一个过期的回报，只落一条 `Usage`；不发任何事，阶段和 epoch 不动。
fn usage_only(state: &State, now_ms: u64, usage: Usage) -> Step {
    let mut tx = Tx::new(state, now_ms);
    tx.emit(EventBody::Usage(usage));
    tx.finish()
}

/// 规则 U 用的：回报带着的用量。`ModelDone` 一定带；`Prepared`、`PrepareFailed`、`ModelFailed`、`ToolDone`
/// 是 `Some` 才算；`ToolDone` 的用量填上 `call`。别的输入没有用量。
fn carried_usage(input: &Input) -> Option<Usage> {
    match input {
        Input::Prepared { usage, .. }
        | Input::PrepareFailed { usage, .. }
        | Input::ModelFailed { usage, .. } => usage.clone(),
        Input::ModelDone { usage, .. } => Some(usage.clone()),
        Input::ToolDone { call, usage, .. } => usage.clone().map(|found| Usage {
            call: Some(call.clone()),
            ..found
        }),
        Input::Send { .. }
        | Input::Resume { .. }
        | Input::Cancel { .. }
        | Input::Recover
        | Input::Gated { .. }
        | Input::CustomEmit { .. } => None,
    }
}
