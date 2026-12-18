//! `Gate` 的执行器（3.5、T5、W、R11、RT12）：每个调用先 `inspect`，再过钩子 2。

use agent_kernel::{CallId, Effect, Event, Input, Json, StopReason};

use crate::effect_ctx::EffectCtx;

/// 对每个没开始的调用：查工具、`inspect`（不合法答 `Invalid`，R11、RT12），再过钩子 2 取最严（R6、RT4），回 `Gated`。
pub async fn gate(ctx: EffectCtx, effect: Effect) -> Input {
    let _ = (ctx, effect);
    todo!()
}

/// `find_call` 找到的调用（本文件和 `Exec` 执行器用）。
#[allow(dead_code, reason = "骨架")]
#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) struct FoundCall {
    /// 工具名：`ToolCall.name`。
    pub(crate) name: String,
    /// 有效参数：批准人改过的参数（见 `edited`），没改过就是 `ToolCall.args`。
    pub(crate) args: Json,
    /// `ToolCall.raw`：有值表示模型给的参数不是合法 JSON，这里是原文。
    pub(crate) raw: Option<String>,
    /// 参数被批准人改过：这条助手消息之后的 `Resumed{cause: Approval{decisions}}` 里有对这个调用的
    /// `Approve{edited_args: Some(a)}`，`args` 是最后一个的 `a`。
    pub(crate) edited: bool,
    /// 含这个调用的那条 `AssistantMessage` 的 `stop`。
    pub(crate) stop: StopReason,
}

/// 在日志里找调用（spec `05-runtime-driver.md#gate` 第 3.1 步）：含 `ToolCall{id == call}` 的 `AssistantMessage`，
/// 有效参数取它之后的 `Resumed{cause: Approval{decisions}}` 里对这个调用的最后一个 `Approve{edited_args: Some(a)}`。
/// 找不到这个调用是 `None`。只按事件种类找，不按下标取（不假定 `log[i]` 的 seq 是 `i + 1`）。
#[allow(dead_code, reason = "骨架")]
pub(crate) fn find_call(log: &[Event], call: &CallId) -> Option<FoundCall> {
    let _ = (log, call);
    todo!()
}
