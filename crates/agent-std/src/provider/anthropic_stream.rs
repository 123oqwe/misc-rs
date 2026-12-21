//! anthropic 协议的流解析（STD1、D7、R12）：SSE 事件 → 增量和整条回答。不碰网络，不重试。
//! 按 R12 算用量和花费：四个数取好之后调 `usage::usage`。

use std::collections::BTreeMap;
use std::sync::Arc;

use agent_runtime::{
    Block, CallId, FailClass, Json, ModelDelta, ModelEntry, ModelError, ModelResponse, StopReason,
    Table, Usage,
};
use serde_json::Value;

use crate::provider::classify::classify;
use crate::provider::shape::{json_depth, TOOL_ARGS_MAX_DEPTH};
use crate::provider::sse::SseEvent;
use crate::provider::usage::{usage as build_usage, Tokens};

enum BlockState {
    Text(String),
    Thinking { text: String, sig: String },
    ToolUse { name: String, json: String },
    Opaque(Value),
}

/// 一次回答的流解析状态（STD1）。
pub struct AnthropicStream {
    model: String,
    entry: ModelEntry,
    models: Arc<Table<ModelEntry>>,
    done: bool,
    started: bool,
    reported_id: Option<String>,
    input: u64,
    output: u64,
    cache_read: u64,
    cache_write: u64,
    blocks: BTreeMap<u64, BlockState>,
    stop_reason: Option<String>,
}

impl AnthropicStream {
    /// `model` 是请求的条目名，`entry` 是它的内容，`models` 是全部条目（按 `served_by` 找价格，R12）。
    pub fn new(model: &str, entry: &ModelEntry, models: Arc<Table<ModelEntry>>) -> AnthropicStream {
        AnthropicStream {
            model: model.to_string(),
            entry: entry.clone(),
            models,
            done: false,
            started: false,
            reported_id: None,
            input: 0,
            output: 0,
            cache_read: 0,
            cache_write: 0,
            blocks: BTreeMap::new(),
            stop_reason: None,
        }
    }

    fn error(&self, class: FailClass, message: String) -> ModelError {
        ModelError {
            class,
            message,
            usage: self.usage(),
        }
    }

    /// 交一条 SSE 事件，返回它产生的增量；对方报错、事件不合法、上下文用完时返回 `Err`，带到此为止的用量。
    pub fn event(&mut self, event: &SseEvent) -> Result<Vec<ModelDelta>, ModelError> {
        let value: Value = match serde_json::from_str(&event.data) {
            Ok(value) => value,
            Err(err) => {
                return Err(self.error(
                    FailClass::Transient,
                    format!("malformed stream event: {err}"),
                ));
            }
        };
        let kind = value.get("type").and_then(Value::as_str).unwrap_or("");
        match kind {
            "message_start" => {
                let message = value.get("message");
                if let Some(id) = message.and_then(|m| m.get("model")).and_then(Value::as_str) {
                    self.reported_id = Some(id.to_string());
                }
                let usage = message.and_then(|m| m.get("usage"));
                self.input = usage
                    .and_then(|u| u.get("input_tokens"))
                    .and_then(Value::as_u64)
                    .unwrap_or(0);
                self.cache_write = usage
                    .and_then(|u| u.get("cache_creation_input_tokens"))
                    .and_then(Value::as_u64)
                    .unwrap_or(0);
                self.cache_read = usage
                    .and_then(|u| u.get("cache_read_input_tokens"))
                    .and_then(Value::as_u64)
                    .unwrap_or(0);
                self.output = usage
                    .and_then(|u| u.get("output_tokens"))
                    .and_then(Value::as_u64)
                    .unwrap_or(0);
                self.started = true;
                Ok(Vec::new())
            }
            "content_block_start" => {
                let index = value.get("index").and_then(Value::as_u64).unwrap_or(0);
                let block = value.get("content_block").cloned().unwrap_or(Value::Null);
                match block.get("type").and_then(Value::as_str) {
                    Some("text") => {
                        let text = block
                            .get("text")
                            .and_then(Value::as_str)
                            .unwrap_or("")
                            .to_string();
                        self.blocks.insert(index, BlockState::Text(text.clone()));
                        if text.is_empty() {
                            Ok(Vec::new())
                        } else {
                            Ok(vec![ModelDelta::Text { text }])
                        }
                    }
                    Some("thinking") => {
                        self.blocks.insert(
                            index,
                            BlockState::Thinking {
                                text: String::new(),
                                sig: String::new(),
                            },
                        );
                        Ok(Vec::new())
                    }
                    Some("tool_use") => {
                        let name = block
                            .get("name")
                            .and_then(Value::as_str)
                            .unwrap_or("")
                            .to_string();
                        self.blocks.insert(
                            index,
                            BlockState::ToolUse {
                                name,
                                json: String::new(),
                            },
                        );
                        Ok(Vec::new())
                    }
                    Some("redacted_thinking") => {
                        self.blocks.insert(index, BlockState::Opaque(block));
                        Ok(Vec::new())
                    }
                    _ => Ok(Vec::new()),
                }
            }
            "content_block_delta" => {
                let index = value.get("index").and_then(Value::as_u64).unwrap_or(0);
                let delta = value.get("delta").cloned().unwrap_or(Value::Null);
                let delta_type = delta.get("type").and_then(Value::as_str).unwrap_or("");
                match delta_type {
                    "text_delta" => {
                        let text = delta.get("text").and_then(Value::as_str).unwrap_or("");
                        match self.blocks.get_mut(&index) {
                            Some(BlockState::Text(current)) => {
                                current.push_str(text);
                                if text.is_empty() {
                                    Ok(Vec::new())
                                } else {
                                    Ok(vec![ModelDelta::Text {
                                        text: text.to_string(),
                                    }])
                                }
                            }
                            _ => Ok(Vec::new()),
                        }
                    }
                    "thinking_delta" => {
                        let text = delta.get("thinking").and_then(Value::as_str).unwrap_or("");
                        match self.blocks.get_mut(&index) {
                            Some(BlockState::Thinking { text: current, .. }) => {
                                current.push_str(text);
                                if text.is_empty() {
                                    Ok(Vec::new())
                                } else {
                                    Ok(vec![ModelDelta::Thinking {
                                        text: text.to_string(),
                                    }])
                                }
                            }
                            _ => Ok(Vec::new()),
                        }
                    }
                    "signature_delta" => {
                        let signature =
                            delta.get("signature").and_then(Value::as_str).unwrap_or("");
                        if let Some(BlockState::Thinking { sig, .. }) = self.blocks.get_mut(&index)
                        {
                            sig.push_str(signature);
                        }
                        Ok(Vec::new())
                    }
                    "input_json_delta" => {
                        let partial = delta
                            .get("partial_json")
                            .and_then(Value::as_str)
                            .unwrap_or("");
                        if let Some(BlockState::ToolUse { json, .. }) = self.blocks.get_mut(&index)
                        {
                            json.push_str(partial);
                        }
                        Ok(Vec::new())
                    }
                    _ => Ok(Vec::new()),
                }
            }
            "content_block_stop" => Ok(Vec::new()),
            "message_delta" => {
                if let Some(reason) = value
                    .get("delta")
                    .and_then(|d| d.get("stop_reason"))
                    .and_then(Value::as_str)
                {
                    self.stop_reason = Some(reason.to_string());
                }
                if let Some(usage) = value.get("usage") {
                    if let Some(v) = usage.get("input_tokens").and_then(Value::as_u64) {
                        self.input = v;
                    }
                    if let Some(v) = usage.get("output_tokens").and_then(Value::as_u64) {
                        self.output = v;
                    }
                    if let Some(v) = usage.get("cache_read_input_tokens").and_then(Value::as_u64) {
                        self.cache_read = v;
                    }
                    if let Some(v) = usage
                        .get("cache_creation_input_tokens")
                        .and_then(Value::as_u64)
                    {
                        self.cache_write = v;
                    }
                }
                Ok(Vec::new())
            }
            "message_stop" => {
                self.done = true;
                Ok(Vec::new())
            }
            "error" => {
                let error = value.get("error");
                let error_type = error
                    .and_then(|e| e.get("type"))
                    .and_then(Value::as_str)
                    .unwrap_or("");
                let message = error
                    .and_then(|e| e.get("message"))
                    .and_then(Value::as_str)
                    .unwrap_or("");
                let class = classify(
                    200,
                    &event.data,
                    self.entry.compat.overflow_pattern.as_deref(),
                );
                Err(self.error(class, format!("stream error: {error_type}: {message}")))
            }
            _ => Ok(Vec::new()),
        }
    }

    /// 收没收到 `message_stop`。
    pub fn done(&self) -> bool {
        self.done
    }

    /// 到此为止的用量；还没收到 `message_start` 是 `None`。
    pub fn usage(&self) -> Option<Usage> {
        if !self.started {
            return None;
        }
        let tokens = Tokens {
            input: self.input,
            output: self.output,
            cache_read: self.cache_read,
            cache_write: self.cache_write,
        };
        Some(build_usage(
            &self.model,
            &self.entry,
            &self.models,
            self.reported_id.as_deref(),
            tokens,
        ))
    }

    /// 流结束：整条回答；没收到 `message_stop` 是 `Transient` 的错误。
    pub fn finish(self) -> Result<ModelResponse, ModelError> {
        if self.stop_reason.as_deref() == Some("model_context_window_exceeded") {
            return Err(self.error(
                FailClass::ContextOverflow,
                "model context window exceeded".to_string(),
            ));
        }
        if !self.done {
            return Err(self.error(
                FailClass::Transient,
                "stream ended before message_stop".to_string(),
            ));
        }
        let stop = match self.stop_reason.as_deref() {
            Some("end_turn") | Some("stop_sequence") => StopReason::EndTurn,
            Some("tool_use") => StopReason::ToolUse,
            Some("max_tokens") => StopReason::MaxTokens,
            Some("refusal") => StopReason::Refusal,
            _ => StopReason::Other,
        };
        let mut content = Vec::new();
        let mut tool_index = 0usize;
        let last_index = self
            .blocks
            .iter()
            .rev()
            .find(|(_, block)| !matches!(block, BlockState::Text(text) if text.is_empty()))
            .map(|(index, _)| *index);
        for (index, block) in &self.blocks {
            match block {
                BlockState::Text(text) => {
                    if !text.is_empty() {
                        content.push(Block::Text { text: text.clone() });
                    }
                }
                BlockState::Thinking { text, sig } => {
                    content.push(Block::Thinking {
                        text: text.clone(),
                        sig: if sig.is_empty() {
                            None
                        } else {
                            Some(sig.clone())
                        },
                        provider: self.model.clone(),
                    });
                }
                BlockState::ToolUse { name, json } => {
                    let (args, raw) = if json.is_empty() {
                        if stop == StopReason::MaxTokens && Some(*index) == last_index {
                            (Json::Object(Default::default()), Some(String::new()))
                        } else {
                            (Json::Object(Default::default()), None)
                        }
                    } else {
                        match serde_json::from_str::<Value>(json) {
                            Ok(Value::Object(map)) => {
                                let args = Json::Object(map);
                                if json_depth(&args) > TOOL_ARGS_MAX_DEPTH {
                                    (Json::Object(Default::default()), Some(json.clone()))
                                } else {
                                    (args, None)
                                }
                            }
                            _ => (Json::Object(Default::default()), Some(json.clone())),
                        }
                    };
                    content.push(Block::ToolCall {
                        id: CallId(format!("p{tool_index}")),
                        name: name.clone(),
                        args,
                        raw,
                    });
                    tool_index += 1;
                }
                BlockState::Opaque(data) => {
                    content.push(Block::Opaque {
                        provider: self.model.clone(),
                        data: data.clone(),
                    });
                }
            }
        }
        let usage = self.usage().unwrap_or_else(|| {
            build_usage(
                &self.model,
                &self.entry,
                &self.models,
                self.reported_id.as_deref(),
                Tokens::default(),
            )
        });
        let served_by = usage.served_by.clone();
        Ok(ModelResponse {
            content,
            stop,
            served_by,
            usage,
        })
    }
}
