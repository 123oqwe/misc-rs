//! 模型协议（STD1）：`openai_compat`（/chat/completions，SSE）和 `anthropic`（/v1/messages，SSE）。
//!
//! 重试在 Provider 里做，退避，认取消（`retry`）；HTTP 结果按固定的表归类（`classify`）；SSE 解析自己写（`sse`，D3）。
//! HTTP 客户端只在 `http` 里建；流解析在 `*_stream`；两种协议共用的整形在 `shape`。

pub mod anthropic;
pub mod anthropic_stream;
pub mod classify;
pub mod http;
pub mod image;
pub mod openai_compat;
pub mod openai_stream;
pub mod retry;
pub mod shape;
pub mod sse;
pub mod usage;
