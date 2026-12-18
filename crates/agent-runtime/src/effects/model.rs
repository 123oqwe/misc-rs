//! `CallModel` 的执行器（3.5、T3、T4、4.5、R10）：按视图拼请求，调 Provider。

use std::collections::BTreeMap;
use std::sync::Arc;

use agent_kernel::{Effect, Input};

use crate::effect_ctx::EffectCtx;
use crate::handles::Blobs;
use crate::traits::{ModelEntry, ModelMessage};

/// 按 4.5 的五步拼请求、调 Provider，回 `ModelDone` 或 `ModelFailed`；被中止回 `ModelFailed{Cancelled}`（R10）。
pub async fn model(ctx: EffectCtx, effect: Effect) -> Input {
    let _ = (ctx, effect);
    todo!()
}

/// 读好请求里图片的字节（`ModelRequest.images`），键是内容块的 hash。
///
/// `entry.caps.images` 为真时，`messages` 里每个 `Image` 块经 `blobs` 读出来放进去，读不到的不放；为假一个都不读，返回
/// 空表。没拿到字节的图片由 Provider 换成占位行。这个执行器和 `LiveModelLink`（`links.rs`）都用它填 `images`。
#[allow(dead_code, reason = "骨架")]
pub(crate) async fn load_images(
    blobs: &Blobs,
    entry: &ModelEntry,
    messages: &[ModelMessage],
) -> BTreeMap<String, Arc<Vec<u8>>> {
    let _ = (blobs, entry, messages);
    todo!()
}
