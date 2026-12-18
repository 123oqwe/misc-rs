//! summary 压缩器（STD6、D12、R21）：到阈值就用 compact 提示词做摘要。

use async_trait::async_trait;

use agent_runtime::{CompactCtx, CompactError, CompactionDraft, Compactor};

/// summary 压缩器（STD6）：默认到窗口的 75% 触发，用 `[roles] small` 指的小模型（D12）；切点只从 `ctx.cuts` 里选，`cuts` 为空不压（R21、N44）。
pub struct SummaryCompactor {}

impl SummaryCompactor {
    /// 新建；`prompt` 是提示词表里的 `compact`（G3），`small_model` 是 `[roles] small`（D12），没写就用会话当前的模型。
    pub fn new(prompt: String, small_model: Option<String>) -> SummaryCompactor {
        let _ = (prompt, small_model);
        todo!()
    }
}

#[async_trait]
impl Compactor for SummaryCompactor {
    /// 没到阈值且 `force = false` 就不压；否则选一个切点，用 `ctx.model.call(small_model, prompt, 要概括的视图)` 做摘要，
    /// 回答的用量放进 `CompactionDraft.usage`（R21、STD6）。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let _ = ctx;
        todo!()
    }
}
