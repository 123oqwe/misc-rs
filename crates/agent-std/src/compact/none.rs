//! none 压缩器（STD6、R1-8）：从不压缩。

use async_trait::async_trait;

use agent_runtime::{CompactCtx, CompactError, CompactionDraft, Compactor};

/// none 压缩器（STD6）：会话可设成不压缩（R1-8）；`force = true` 时也不压，内核落 `Interrupted{Failed{ContextOverflow}}`（T2）。
#[derive(Debug, Clone, Copy, Default)]
pub struct NoneCompactor;

#[async_trait]
impl Compactor for NoneCompactor {
    /// 永远返回不压（STD6）。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let _ = ctx;
        Ok(None)
    }
}
