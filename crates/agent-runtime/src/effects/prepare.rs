//! `Prepare` 的执行器（3.5、T2、T2b、R7、R21）：跑钩子 1 和压缩器。

use agent_kernel::{Effect, Input};

use crate::effect_ctx::EffectCtx;

/// 跑钩子 1（按顺序拼接，R6）和压缩器，回 `Prepared` 或 `PrepareFailed`（钩子 1、压缩器出错或超时，R7）。
pub async fn prepare(ctx: EffectCtx, effect: Effect) -> Input {
    let _ = (ctx, effect);
    todo!()
}
