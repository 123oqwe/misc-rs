//! `openai_compat` 协议（STD1、D6、D7）：`/chat/completions`，SSE。

use async_trait::async_trait;

use agent_runtime::{CancelToken, ModelError, ModelRequest, ModelResponse, Provider};

/// OpenAI 兼容的 Provider（STD1）：任何 OpenAI 兼容的地址只写配置就能接（5.7 的第一档）。
pub struct OpenAiCompat {}

impl OpenAiCompat {
    /// 新建（STD1）。
    pub fn new() -> OpenAiCompat {
        todo!()
    }
}

impl Default for OpenAiCompat {
    /// 同 `OpenAiCompat::new()`（STD1）。
    fn default() -> OpenAiCompat {
        OpenAiCompat::new()
    }
}

#[async_trait]
impl Provider for OpenAiCompat {
    /// 发请求、解析 SSE、增量交给 `req.sink`、归类错误、按 R12 算用量和花费；`reasoning_content` 存成 `Thinking` 块（D6）。
    /// 图片能不能发、挑哪几张见 `image.rs`。
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        let _ = (req, cancel);
        todo!()
    }
}
