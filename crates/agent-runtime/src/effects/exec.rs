//! `Exec` 的执行器（3.5、T7、R10、R14、VW8）：跑工具，结果经内容入口落盘。

use agent_kernel::{Effect, Input};

use crate::effect_ctx::EffectCtx;

/// 跑一个调用（`ToolStarted` 已落盘，I1），结果经 `ingest` 处理后回 `ToolDone`；被中止、宽限期到了回 `Unknown`（R10、RT10）。
pub async fn exec(ctx: EffectCtx, effect: Effect) -> Input {
    let _ = (ctx, effect);
    todo!()
}
