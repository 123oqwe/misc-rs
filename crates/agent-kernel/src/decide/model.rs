//! T3：`ModelDone`；T4：`ModelFailed`。

use crate::prelude::*;

/// T3：epoch 对得上、欠一次模型调用、`phase` 是 `Model` 或 `Stopped{Paused}` 才收，否则 `Stale`。
/// 落 `AssistantMessage`（分配 CallId）和 `Usage`。之前是 `Stopped{Paused}` 到此为止；否则有 `ToolCall` 块就发
/// `Gate{epoch, 全部调用, approved=[]}`，没有就欠模型调用时 `step()`、不欠回 `Idle`。有没有工具调用只看内容，和 `stop` 无关。
/// 桩：拒绝 `Unexpected`。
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
    let _ = (
        tx, epoch, upto, content, stop, usage, model, served_by, labels,
    );
    Err(Reject::Unexpected)
}

/// T4：`phase=Model` 且 epoch 对得上才收，否则 `Stale`。先落 `Usage`（有的话）。`ContextOverflow` 且这一步没压缩过：
/// 发 `Prepare{epoch, force=true, cuts}`；已压缩过：落 `Interrupted{Failed{ContextOverflow}}`；`Cancelled`：落
/// `Interrupted{Cancelled}`；其余落 `Interrupted{Failed{class, message}}`。桩：拒绝 `Unexpected`。
pub(crate) fn model_failed(
    tx: &mut Tx,
    epoch: Seq,
    class: FailClass,
    message: String,
    usage: Option<Usage>,
) -> Result<(), Reject> {
    let _ = (tx, epoch, class, message, usage);
    Err(Reject::Unexpected)
}
