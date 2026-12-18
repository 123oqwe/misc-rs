//! `anthropic` 协议（STD1、D7）：`/v1/messages`，SSE。

use async_trait::async_trait;

use agent_runtime::{CancelToken, ModelError, ModelRequest, ModelResponse, Provider};

/// Anthropic 兼容的 Provider（STD1）。
pub struct Anthropic {}

impl Anthropic {
    /// 新建（STD1）。
    pub fn new() -> Anthropic {
        todo!()
    }
}

impl Default for Anthropic {
    /// 同 `Anthropic::new()`（STD1）。
    fn default() -> Anthropic {
        Anthropic::new()
    }
}

#[async_trait]
impl Provider for Anthropic {
    /// 发请求、解析 SSE、增量交给 `req.sink`、归类错误、按 R12 算用量和花费；思考块按 D7 的三条回放，`redacted_thinking` 存成 `Opaque`（D7）。
    /// `compat.prefix_mismatch` 写了就带上 `anthropic-beta` 头和 `thinking.block_binding`（spec `07-std-providers.md#thinking-prefix`）。
    /// 挑图见 `image::pick_images`。
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        let _ = (req, cancel);
        todo!()
    }
}
