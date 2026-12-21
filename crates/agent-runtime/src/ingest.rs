//! 内容进系统的入口（RT9、R8）：钩子 3 → 截断（内核的 `truncate`，3.9）→ 被截断的输出的完整版存成内容块 → 交给内核。
//! 图片和别的二进制不经这里存：产生它的一方先用 `Blobs::put` 存成内容块（D1），这里只看到引用它的块。
//!
//! 内容块的两个上限（单块、每个会话的总量）由 Store 把关，这里不另查（D1、SEC12）。存完整版时 `put_blob` 报错，两种结果：
//! - `BlobTooLarge`（超了单块上限）：不存，记 `Gone{NotKept}`，不算出错。
//! - `BlobQuota`（超了这个会话的总量上限）和别的 Store 错误：算出错，返回 `IngestError::Store`。工具输出上那次工具结果记成
//!   `Error`；`send` 进来的内容，那次 `send` 失败（D1）。

use std::time::Duration;

use agent_kernel::{truncate, Block, GoneReason, TruncateMode};

use crate::effect_ctx::EffectCtx;
use crate::guard::{guarded, GuardFail};
use crate::traits::{BlobMeta, ContentSource, HookCtx, StoreError};

/// 内容入口的错误（R7、D1）。
#[allow(dead_code, reason = "message 由 send 和 Prepare 读，exec 只匹配变体")]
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
pub(crate) async fn ingest(
    ctx: &EffectCtx,
    src: ContentSource,
    content: Vec<Block>,
) -> Result<Vec<Block>, IngestError> {
    let content = redact(ctx, &src, content).await?;
    let content = if matches!(src, ContentSource::ToolResult { .. }) {
        truncate_and_store(ctx, content).await?
    } else {
        content
    };
    Ok(content)
}

/// 钩子 3：按扩展顺序遮盖；出错、panic、超时、被取消都算 `Withheld`，不再调后面的。
pub(crate) async fn redact(
    ctx: &EffectCtx,
    src: &ContentSource,
    content: Vec<Block>,
) -> Result<Vec<Block>, IngestError> {
    let hook_ctx = HookCtx {
        session: ctx.session.clone(),
        state: ctx.state.clone(),
        env: ctx.env.clone(),
    };
    let mut content = content;
    for slot in ctx.extensions.iter() {
        let ext = slot.ext.clone();
        let timeout = Duration::from_millis(slot.timeout_ms);
        let hook_ctx = hook_ctx.clone();
        let src = src.clone();
        let name = slot.name.clone();
        let timeout_ms = slot.timeout_ms;
        let began = tokio::time::Instant::now();
        let result = guarded(
            async move { ext.before_persist(&hook_ctx, src, content).await },
            Some(timeout),
        )
        .await;
        match result {
            Ok(Ok(new_content)) => {
                hook_ok(ctx, &name, began);
                content = new_content;
            }
            Ok(Err(error)) => {
                let reason = error.message.clone();
                hook_failed(ctx, &name, began, &reason);
                return Err(IngestError::Withheld {
                    message: format!("extension {name}: before_persist failed: {}", error.message),
                });
            }
            Err(GuardFail::Panicked { message }) => {
                let reason = format!("panicked: {message}");
                hook_failed(ctx, &name, began, &reason);
                return Err(IngestError::Withheld {
                    message: format!("extension {name}: before_persist panicked: {message}"),
                });
            }
            Err(GuardFail::TimedOut) => {
                let reason = format!("timed out after {timeout_ms} ms");
                hook_failed(ctx, &name, began, &reason);
                return Err(IngestError::Withheld {
                    message: format!(
                        "extension {name}: before_persist timed out after {timeout_ms} ms"
                    ),
                });
            }
            Err(GuardFail::Cancelled) => {
                hook_failed(ctx, &name, began, "the runtime is shutting down");
                return Err(IngestError::Withheld {
                    message: format!(
                        "extension {name}: before_persist failed: the runtime is shutting down"
                    ),
                });
            }
        }
    }
    Ok(content)
}

/// 只对工具结果：逐个 `Text` 块截断；截了的把全文存成内容块，换成 `[截断后的, Ref]` 或 `[截断后的, Gone]`。
async fn truncate_and_store(
    ctx: &EffectCtx,
    content: Vec<Block>,
) -> Result<Vec<Block>, IngestError> {
    let mut out = Vec::with_capacity(content.len());
    for block in content {
        match block {
            Block::Text { text } => {
                let truncated = truncate(&text, &ctx.truncate, TruncateMode::HeadTail);
                if !truncated.truncated {
                    out.push(Block::Text { text });
                    continue;
                }
                match ctx
                    .store
                    .put_blob(
                        &ctx.session,
                        text.as_bytes(),
                        BlobMeta {
                            media_type: "text/plain".to_string(),
                        },
                    )
                    .await
                {
                    Ok(blob) => {
                        out.push(Block::Text {
                            text: truncated.text,
                        });
                        out.push(Block::Ref {
                            blob,
                            preview: None,
                        });
                    }
                    Err(StoreError::BlobTooLarge { .. }) => {
                        out.push(Block::Text {
                            text: truncated.text,
                        });
                        out.push(Block::Gone {
                            reason: GoneReason::NotKept,
                        });
                    }
                    Err(error) => return Err(IngestError::Store(error)),
                }
            }
            other => out.push(other),
        }
    }
    Ok(out)
}

/// 钩子 3 成功的诊断行。
fn hook_ok(ctx: &EffectCtx, name: &str, began: tokio::time::Instant) {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "hook {name} before_persist ok in {} ms",
            began.elapsed().as_millis()
        ));
    }
}

/// 钩子 3 出错的诊断行；`reason` 是 spec `#hooks` 表右列的文字。
fn hook_failed(ctx: &EffectCtx, name: &str, began: tokio::time::Instant, reason: &str) {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "hook {name} before_persist failed in {} ms: {reason}",
            began.elapsed().as_millis()
        ));
    }
}
