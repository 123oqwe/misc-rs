//! 内容进系统的入口（RT9、R8）：钩子 3 → 截断（内核的 `truncate`，3.9）→ 被截断的输出的完整版存成内容块 → 交给内核。
//! 图片和别的二进制不经这里存：产生它的一方先用 `Blobs::put` 存成内容块（D1），这里只看到引用它的块。
//!
//! 内容块的两个上限（单块、每个会话的总量）由 Store 把关，这里不另查（D1、SEC12）。存完整版时 `put_blob` 报错，两种结果：
//! - `BlobTooLarge`（超了单块上限）：不存，记 `Gone{NotKept}`，不算出错。
//! - `BlobQuota`（超了这个会话的总量上限）和别的 Store 错误：算出错，返回 `IngestError::Store`。工具输出上那次工具结果记成
//!   `Error`；`send` 进来的内容，那次 `send` 失败（D1）。

use agent_kernel::Block;

use crate::effect_ctx::EffectCtx;
use crate::traits::{ContentSource, StoreError};

/// 内容入口的错误（R7、D1）。
#[allow(dead_code, reason = "骨架")]
pub(crate) enum IngestError {
    /// 钩子 3 出错或超时（R7）：工具输出上记 `ToolResult{Error, "output withheld"}`；`send` 上这次失败。
    Withheld {
        /// 原因。
        message: String,
    },
    /// 存内容块失败（D1）：超了总量上限的 `BlobQuota`，或别的 Store 错误（例如读写出错）。工具输出上那次工具结果记成 `Error`；
    /// `send` 上这次失败。超了单块上限的 `BlobTooLarge` 不走这里：不存，记 `Gone{NotKept}`（见文件开头）。
    Store(StoreError),
}

/// 处理一段进来的内容（RT9）：内容块先写，引用它的事件后写。
#[allow(dead_code, reason = "骨架")]
pub(crate) async fn ingest(
    ctx: &EffectCtx,
    src: ContentSource,
    content: Vec<Block>,
) -> Result<Vec<Block>, IngestError> {
    let _ = (ctx, src, content);
    todo!()
}
