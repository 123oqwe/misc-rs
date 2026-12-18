//! anthropic 协议的流解析（STD1、D7、R12）：SSE 事件 → 增量和整条回答。不碰网络，不重试。
//! 按 R12 算用量和花费：四个数取好之后调 `usage::usage`。

use std::sync::Arc;

use agent_runtime::{ModelDelta, ModelEntry, ModelError, ModelResponse, Table, Usage};

use crate::provider::sse::SseEvent;

/// 一次回答的流解析状态（STD1）。
pub struct AnthropicStream {}

impl AnthropicStream {
    /// `model` 是请求的条目名，`entry` 是它的内容，`models` 是全部条目（按 `served_by` 找价格，R12）。
    pub fn new(model: &str, entry: &ModelEntry, models: Arc<Table<ModelEntry>>) -> AnthropicStream {
        let _ = (model, entry, models);
        todo!()
    }

    /// 交一条 SSE 事件，返回它产生的增量；对方报错、事件不合法、上下文用完时返回 `Err`，带到此为止的用量。
    pub fn event(&mut self, event: &SseEvent) -> Result<Vec<ModelDelta>, ModelError> {
        let _ = event;
        todo!()
    }

    /// 收没收到 `message_stop`。
    pub fn done(&self) -> bool {
        todo!()
    }

    /// 到此为止的用量；还没收到 `message_start` 是 `None`。
    pub fn usage(&self) -> Option<Usage> {
        todo!()
    }

    /// 流结束：整条回答；没收到 `message_stop` 是 `Transient` 的错误。
    pub fn finish(self) -> Result<ModelResponse, ModelError> {
        todo!()
    }
}
