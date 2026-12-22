//! openai_compat 协议的流解析（STD1、D6、R12）：SSE 事件 → 增量和整条回答。不碰网络，不重试。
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

struct PartialCall {
    id: Option<String>,
    name: Option<String>,
    arguments: String,
}

/// 一次回答的流解析状态（STD1）。
pub struct OpenAiStream {
    model: String,
    entry: ModelEntry,
    models: Arc<Table<ModelEntry>>,
    done: bool,
    reported_id: Option<String>,
    text: String,
    thinking: String,
    calls: BTreeMap<u64, PartialCall>,
    finish_reason: Option<String>,
    raw_usage: Option<Value>,
}

impl OpenAiStream {
    /// `model` 是请求的条目名，`entry` 是它的内容，`models` 是全部条目（按 `served_by` 找价格，R12）。
    pub fn new(model: &str, entry: &ModelEntry, models: Arc<Table<ModelEntry>>) -> OpenAiStream {
        OpenAiStream {
            model: model.to_string(),
            entry: entry.clone(),
            models,
            done: false,
            reported_id: None,
            text: String::new(),
            thinking: String::new(),
            calls: BTreeMap::new(),
            finish_reason: None,
            raw_usage: None,
        }
    }

    fn error(&self, class: FailClass, message: String) -> ModelError {
        ModelError {
            class,
            message,
            usage: self.usage(),
        }
    }

    /// 没有 `index` 的工具调用分片按 `id` 定序号：非空 `id` 和已有调用相同就归它；没见过就新开，编号是现有最大编号加 1；
    /// 没有 `id` 或是空串就归编号最大的调用；一个都没有时新开第 0 个。
    fn call_index(&self, call: &Value) -> Option<u64> {
        let id = call
            .get("id")
            .and_then(Value::as_str)
            .filter(|id| !id.is_empty());
        match id {
            Some(id) => match self
                .calls
                .iter()
                .find(|(_, partial)| partial.id.as_deref() == Some(id))
            {
                Some((index, _)) => Some(*index),
                None => self
                    .calls
                    .keys()
                    .next_back()
                    .map_or(Some(0), |max| max.checked_add(1)),
            },
            None => Some(self.calls.keys().next_back().copied().unwrap_or(0)),
        }
    }

    /// 交一条 SSE 事件，返回它产生的增量；对方报错、事件不合法时返回 `Err`，带到此为止的用量。
    pub fn event(&mut self, event: &SseEvent) -> Result<Vec<ModelDelta>, ModelError> {
        if event.data == "[DONE]" {
            self.done = true;
            return Ok(Vec::new());
        }
        let value: Value = match serde_json::from_str(&event.data) {
            Ok(value) => value,
            Err(err) => {
                return Err(self.error(
                    FailClass::Transient,
                    format!("malformed stream event: {err}"),
                ));
            }
        };
        if let Some(error) = value.get("error") {
            let label = error
                .get("type")
                .and_then(Value::as_str)
                .or_else(|| error.get("code").and_then(Value::as_str));
            let message = error.get("message").and_then(Value::as_str).unwrap_or("");
            let text = match label {
                Some(label) => format!("stream error: {label}: {message}"),
                None => format!("stream error: {message}"),
            };
            let class = classify(
                200,
                &event.data,
                self.entry.compat.overflow_pattern.as_deref(),
            );
            return Err(self.error(class, text));
        }
        if let Some(model) = value.get("model").and_then(Value::as_str) {
            self.reported_id = Some(model.to_string());
        }
        if let Some(usage) = value.get("usage") {
            if usage.is_object() {
                self.raw_usage = Some(usage.clone());
            }
        }
        let mut deltas = Vec::new();
        if let Some(choices) = value.get("choices").and_then(Value::as_array) {
            for choice in choices {
                if let Some(index) = choice.get("index").and_then(Value::as_u64) {
                    if index != 0 {
                        return Err(self.error(
                            FailClass::Invalid,
                            format!(
                                "the stream has more than one candidate: choice index {index} is not supported"
                            ),
                        ));
                    }
                }
            }
        }
        if let Some(choice) = value
            .get("choices")
            .and_then(Value::as_array)
            .and_then(|choices| choices.first())
        {
            if let Some(delta) = choice.get("delta") {
                if let Some(text) = delta.get("content").and_then(Value::as_str) {
                    if !text.is_empty() {
                        self.text.push_str(text);
                        deltas.push(ModelDelta::Text {
                            text: text.to_string(),
                        });
                    }
                }
                if let Some(text) = delta.get("reasoning_content").and_then(Value::as_str) {
                    if !text.is_empty() {
                        self.thinking.push_str(text);
                        deltas.push(ModelDelta::Thinking {
                            text: text.to_string(),
                        });
                    }
                }
                if let Some(tool_calls) = delta.get("tool_calls").and_then(Value::as_array) {
                    for call in tool_calls {
                        let index = match call
                            .get("index")
                            .and_then(Value::as_u64)
                            .or_else(|| self.call_index(call))
                        {
                            Some(index) => index,
                            None => {
                                return Err(self.error(
                                    FailClass::Transient,
                                    "tool call index overflowed".to_string(),
                                ));
                            }
                        };
                        let partial = self.calls.entry(index).or_insert_with(|| PartialCall {
                            id: None,
                            name: None,
                            arguments: String::new(),
                        });
                        if partial.id.is_none() {
                            if let Some(id) = call.get("id").and_then(Value::as_str) {
                                partial.id = Some(id.to_string());
                            }
                        }
                        let function = call.get("function");
                        if partial.name.is_none() {
                            if let Some(name) =
                                function.and_then(|f| f.get("name")).and_then(Value::as_str)
                            {
                                partial.name = Some(name.to_string());
                            }
                        }
                        if let Some(args) = function
                            .and_then(|f| f.get("arguments"))
                            .and_then(Value::as_str)
                        {
                            partial.arguments.push_str(args);
                        }
                    }
                }
            }
            if let Some(reason) = choice.get("finish_reason").and_then(Value::as_str) {
                self.finish_reason = Some(reason.to_string());
            }
        }
        Ok(deltas)
    }

    /// 收没收到 `data: [DONE]`。
    pub fn done(&self) -> bool {
        self.done
    }

    /// 到此为止的用量；还没收到带 `usage` 的块是 `None`。
    pub fn usage(&self) -> Option<Usage> {
        let raw = self.raw_usage.as_ref()?;
        let get = |key: &str| raw.get(key).and_then(Value::as_u64).unwrap_or(0);
        let prompt_tokens = get("prompt_tokens");
        let completion = get("completion_tokens");
        let (input, cache_read) = if raw
            .get("prompt_cache_miss_tokens")
            .and_then(Value::as_u64)
            .is_some()
        {
            (
                get("prompt_cache_miss_tokens"),
                get("prompt_cache_hit_tokens"),
            )
        } else {
            let cached = raw
                .get("prompt_tokens_details")
                .and_then(|details| details.get("cached_tokens"))
                .and_then(Value::as_u64)
                .unwrap_or(0);
            (prompt_tokens.saturating_sub(cached), cached)
        };
        let tokens = Tokens {
            input,
            output: completion,
            cache_read,
            cache_write: 0,
        };
        Some(build_usage(
            &self.model,
            &self.entry,
            &self.models,
            self.reported_id.as_deref(),
            tokens,
        ))
    }

    /// 流结束：整条回答；没收到 `finish_reason` 是 `Transient` 的错误。
    pub fn finish(self) -> Result<ModelResponse, ModelError> {
        let Some(reason) = self.finish_reason.clone() else {
            return Err(self.error(
                FailClass::Transient,
                "stream ended before finish_reason".to_string(),
            ));
        };
        let stop = match reason.as_str() {
            "stop" => StopReason::EndTurn,
            "tool_calls" | "function_call" => StopReason::ToolUse,
            "length" => StopReason::MaxTokens,
            "content_filter" => StopReason::Refusal,
            "insufficient_system_resource" | "aborted" => {
                return Err(self.error(
                    FailClass::Overloaded,
                    format!("the model stopped: {reason}"),
                ));
            }
            _ => StopReason::Other,
        };
        let mut content = Vec::new();
        if !self.thinking.is_empty() {
            content.push(Block::Thinking {
                text: self.thinking.clone(),
                sig: None,
                provider: self.model.clone(),
            });
        }
        if !self.text.is_empty() {
            content.push(Block::Text {
                text: self.text.clone(),
            });
        }
        for (k, call) in self.calls.values().enumerate() {
            let arguments = call.arguments.clone();
            let (args, raw) = if arguments.is_empty() {
                if stop == StopReason::MaxTokens && k + 1 == self.calls.len() {
                    (Json::Object(Default::default()), Some(String::new()))
                } else {
                    (Json::Object(Default::default()), None)
                }
            } else {
                match serde_json::from_str::<Value>(&arguments) {
                    Ok(Value::Object(map)) => {
                        let args = Json::Object(map);
                        if json_depth(&args) > TOOL_ARGS_MAX_DEPTH {
                            (Json::Object(Default::default()), Some(arguments))
                        } else {
                            (args, None)
                        }
                    }
                    _ => (Json::Object(Default::default()), Some(arguments)),
                }
            };
            content.push(Block::ToolCall {
                id: CallId(format!("p{k}")),
                name: call.name.clone().unwrap_or_default(),
                args,
                raw,
            });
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
