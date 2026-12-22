//! `openai_compat` 协议（STD1、D6、D7）：`/chat/completions`，SSE。
use crate::provider::classify::{classify, scrub};
use crate::provider::http::{self, ReadError};
use crate::provider::image::{self, ImageInfo};
use crate::provider::openai_stream::OpenAiStream;
use crate::provider::retry::{self, Failure};
use crate::provider::shape;
use crate::provider::sse::{SseError, SseEvent, SseParser};
use agent_runtime::{
    Block, CancelToken, DeltaSink, Effort, FailClass, HeaderValue, Json, ModelEntry, ModelError,
    ModelMessage, ModelRequest, ModelResponse, Provider, Table, ThinkingFormat, Timeouts, Usage,
};
use async_trait::async_trait;
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use std::sync::{Arc, Mutex};
const OPENAI_IMAGE_TYPES: [&str; 4] = ["image/png", "image/jpeg", "image/webp", "image/gif"];
const OPENAI_IMAGE_MAX_BYTES: u64 = 20_971_520;
const RESERVED_OPTIONS: [&str; 4] = ["model", "messages", "tools", "stream"];
type ImageCandidate<'a> = ((usize, usize), ImageInfo, &'a Arc<Vec<u8>>);
/// OpenAI 兼容的 Provider（STD1）：任何 OpenAI 兼容的地址只写配置就能接（5.7 的第一档）。
pub struct OpenAiCompat {
    clients: Mutex<BTreeMap<String, reqwest::Client>>,
}
impl OpenAiCompat {
    /// 新建（STD1）。
    pub fn new() -> OpenAiCompat {
        OpenAiCompat {
            clients: Mutex::new(BTreeMap::new()),
        }
    }

    fn client(&self, req: &ModelRequest) -> Result<reqwest::Client, ModelError> {
        let key = format!(
            "{}\n{}\n{}",
            req.model, req.entry.base_url, req.entry.timeouts.connect_ms
        );
        let mut clients = self
            .clients
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        if let Some(client) = clients.get(&key) {
            return Ok(client.clone());
        }
        let client = http::client(&req.entry.base_url, &req.entry.timeouts)?;
        clients.insert(key, client.clone());
        Ok(client)
    }

    async fn run(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
        prepared: &Prepared,
    ) -> Result<ModelResponse, ModelError> {
        check_options(&req.entry.options)?;
        let filtered =
            shape::replay_thinking(req.messages.clone(), &req.model, &req.entry, &|name| {
                req.models.get(name).cloned()
            });
        let body = build_body(&req, &filtered);
        let body = match serde_json::to_vec(&body) {
            Ok(body) => body,
            Err(error) => {
                return Err(ModelError {
                    class: FailClass::Invalid,
                    message: format!("cannot serialize the request body: {error}"),
                    usage: None,
                });
            }
        };
        let client = self.client(&req)?;
        let template = Attempt {
            client,
            url: format!(
                "{}/chat/completions",
                req.entry.base_url.trim_end_matches('/')
            ),
            headers: prepared.headers.clone(),
            body,
            timeouts: req.entry.timeouts,
            sink: req.sink.clone(),
            model: req.model.clone(),
            entry: req.entry.clone(),
            models: Arc::clone(&req.models),
            overflow_pattern: req.entry.compat.overflow_pattern.clone(),
        };
        let sink = req.sink.clone();
        retry::retry(&retry::DEFAULT_RETRY, &cancel, &sink, |_attempt| {
            let attempt = template.clone();
            let cancel = cancel.clone();
            async move { attempt.run(&cancel).await }
        })
        .await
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
        let prepared = prepare(&req)?;
        let result = self.run(req, cancel, &prepared).await;
        result.map_err(|mut error| {
            error.message = scrub(&error.message, &prepared.secret_values);
            error
        })
    }
}
struct Prepared {
    headers: Vec<(String, String)>,
    secret_values: Vec<String>,
}
fn prepare(req: &ModelRequest) -> Result<Prepared, ModelError> {
    let key = req
        .secrets
        .get(&req.entry.key)
        .map_err(|error| ModelError {
            class: FailClass::Auth,
            message: format!("cannot read the API key: {}", error.message),
            usage: None,
        })?;
    let mut secret_values = vec![key.clone()];
    let mut headers = vec![
        ("content-type".to_string(), "application/json".to_string()),
        ("accept".to_string(), "text/event-stream".to_string()),
        ("authorization".to_string(), format!("Bearer {key}")),
    ];
    for (name, value) in &req.entry.compat.headers {
        let text = match value {
            HeaderValue::Text(text) => text.clone(),
            HeaderValue::Secret(key_ref) => {
                let text = req.secrets.get(key_ref).map_err(|error| ModelError {
                    class: FailClass::Auth,
                    message: format!("cannot read the value of header {name}: {}", error.message),
                    usage: None,
                })?;
                secret_values.push(text.clone());
                text
            }
        };
        match headers
            .iter_mut()
            .find(|(existing, _)| existing.eq_ignore_ascii_case(name))
        {
            Some((_, existing_value)) => *existing_value = text,
            None => headers.push((name.clone(), text)),
        }
    }
    Ok(Prepared {
        headers,
        secret_values,
    })
}
fn check_options(options: &BTreeMap<String, Json>) -> Result<(), ModelError> {
    for key in options.keys() {
        if RESERVED_OPTIONS.contains(&key.as_str()) {
            return Err(ModelError {
                class: FailClass::Invalid,
                message: format!(
                    "options key {key} is set by the provider and cannot be overridden"
                ),
                usage: None,
            });
        }
    }
    if let Some(n) = options.get("n") {
        if n.as_u64() != Some(1) {
            return Err(ModelError {
                class: FailClass::Invalid,
                message: "options key n must be 1: only one candidate is supported".to_string(),
                usage: None,
            });
        }
    }
    Ok(())
}
#[derive(Clone)]
struct Attempt {
    client: reqwest::Client,
    url: String,
    headers: Vec<(String, String)>,
    body: Vec<u8>,
    timeouts: Timeouts,
    sink: DeltaSink,
    model: String,
    entry: ModelEntry,
    models: Arc<Table<ModelEntry>>,
    overflow_pattern: Option<String>,
}
impl Attempt {
    async fn run(&self, cancel: &CancelToken) -> Result<ModelResponse, Failure> {
        let mut reply = http::post(
            &self.client,
            &self.url,
            &self.headers,
            self.body.clone(),
            &self.timeouts,
            cancel,
        )
        .await?;
        let idle_ms = self.timeouts.idle_ms;
        if !(200..=299).contains(&reply.status) {
            let status = reply.status;
            let retry_after_ms = reply.retry_after_ms;
            let should_retry = reply.should_retry;
            let text = reply.text(65536, idle_ms, cancel).await;
            if cancel.is_cancelled() {
                return Err(Failure {
                    error: ModelError {
                        class: FailClass::Cancelled,
                        message: "model call cancelled".to_string(),
                        usage: None,
                    },
                    retry_after_ms: None,
                    retry: false,
                });
            }
            let class = classify(status, &text, self.overflow_pattern.as_deref());
            return Err(Failure {
                error: ModelError {
                    class,
                    message: http_error_message(status, &text),
                    usage: None,
                },
                retry_after_ms,
                retry: should_retry != Some(false),
            });
        }
        let mut parser = SseParser::new(16_777_216);
        let mut stream = OpenAiStream::new(&self.model, &self.entry, Arc::clone(&self.models));
        let mut done = false;
        while !done {
            match reply.chunk(idle_ms, cancel).await {
                Ok(None) => {
                    match parser.finish() {
                        Ok(Some(event)) => deliver(&mut stream, &event, &self.sink)?,
                        Ok(None) => {}
                        Err(error) => {
                            return Err(stream_failure(sse_error(&error, stream.usage())));
                        }
                    }
                    done = true;
                }
                Ok(Some(chunk)) => match parser.push(&chunk) {
                    Ok(events) => {
                        for event in &events {
                            deliver(&mut stream, event, &self.sink)?;
                            if stream.done() {
                                done = true;
                                break;
                            }
                        }
                        let leftover = if done { None } else { parser.error() };
                        if let Some(error) = leftover {
                            return Err(stream_failure(sse_error(&error, stream.usage())));
                        }
                    }
                    Err(error) => {
                        return Err(stream_failure(sse_error(&error, stream.usage())));
                    }
                },
                Err(error) => {
                    return Err(stream_failure(read_error(&error, stream.usage())));
                }
            }
        }
        stream.finish().map_err(stream_failure)
    }
}
fn deliver(stream: &mut OpenAiStream, event: &SseEvent, sink: &DeltaSink) -> Result<(), Failure> {
    let deltas = stream.event(event).map_err(stream_failure)?;
    for delta in deltas {
        sink.delta(delta);
    }
    Ok(())
}
fn stream_failure(error: ModelError) -> Failure {
    Failure {
        error,
        retry_after_ms: None,
        retry: false,
    }
}
fn json_error_message(status: u16, body: &str) -> Option<String> {
    let value: Value = serde_json::from_str(body).ok()?;
    let error = value.get("error")?;
    let message = error.get("message")?.as_str()?;
    let label = error
        .get("type")
        .and_then(Value::as_str)
        .or_else(|| error.get("code").and_then(Value::as_str));
    Some(match label {
        Some(label) => format!("HTTP {status}: {label}: {message}"),
        None => format!("HTTP {status}: {message}"),
    })
}
fn http_error_message(status: u16, body: &str) -> String {
    if let Some(message) = json_error_message(status, body) {
        return message;
    }
    if body.is_empty() {
        return format!("HTTP {status}");
    }
    let preview: String = body.chars().take(1000).collect();
    format!("HTTP {status}: {preview}")
}
fn read_error(error: &ReadError, usage: Option<Usage>) -> ModelError {
    match error {
        ReadError::Idle { ms } => ModelError {
            class: FailClass::Transient,
            message: format!("no data from the server for {ms} ms"),
            usage,
        },
        ReadError::Broken { message } => ModelError {
            class: FailClass::Transient,
            message: format!("connection lost: {message}"),
            usage,
        },
        ReadError::Cancelled => ModelError {
            class: FailClass::Cancelled,
            message: "model call cancelled".to_string(),
            usage,
        },
    }
}
fn sse_error(error: &SseError, usage: Option<Usage>) -> ModelError {
    match error {
        SseError::EventTooLarge { limit } => ModelError {
            class: FailClass::Invalid,
            message: format!("stream event larger than {limit} bytes"),
            usage,
        },
        SseError::NotUtf8 => ModelError {
            class: FailClass::Invalid,
            message: "stream is not valid UTF-8".to_string(),
            usage,
        },
    }
}
fn build_body(req: &ModelRequest, messages: &[ModelMessage]) -> Value {
    let entry = &req.entry;
    let format = entry
        .compat
        .thinking_format
        .unwrap_or(ThinkingFormat::Openai);
    let caps_thinking = entry.caps.thinking;
    let forced_off = caps_thinking
        && format == ThinkingFormat::Deepseek
        && !req.tools.is_empty()
        && req.effort != Some(Effort::Off)
        && !shape::every_assistant_has_thinking(messages);
    let replay_thinking = caps_thinking
        && format == ThinkingFormat::Deepseek
        && !forced_off
        && req.effort != Some(Effort::Off);

    let sent = plan_images(req, messages);

    let mut body = Map::new();
    body.insert("model".to_string(), Value::String(entry.id.clone()));
    body.insert("stream".to_string(), Value::Bool(true));
    if entry.compat.stream_usage != Some(false) {
        body.insert("stream_options".to_string(), json!({"include_usage": true}));
    }
    if caps_thinking {
        match format {
            ThinkingFormat::Openai => {
                if let Some(effort) = req.effort {
                    let value = match effort {
                        Effort::Off | Effort::Low => "low",
                        Effort::Medium => "medium",
                        Effort::High => "high",
                    };
                    body.insert(
                        "reasoning_effort".to_string(),
                        Value::String(value.to_string()),
                    );
                }
            }
            ThinkingFormat::Deepseek => {
                if forced_off {
                    body.insert("thinking".to_string(), json!({"type": "disabled"}));
                } else {
                    match req.effort {
                        None => {}
                        Some(Effort::Off) => {
                            body.insert("thinking".to_string(), json!({"type": "disabled"}));
                        }
                        Some(effort) => {
                            let value = match effort {
                                Effort::Low => "low",
                                Effort::Medium => "high",
                                Effort::High => "max",
                                Effort::Off => "low",
                            };
                            body.insert("thinking".to_string(), json!({"type": "enabled"}));
                            body.insert(
                                "reasoning_effort".to_string(),
                                Value::String(value.to_string()),
                            );
                        }
                    }
                }
            }
            ThinkingFormat::None => {}
        }
    }
    if !req.tools.is_empty() {
        let tools: Vec<Value> = req
            .tools
            .iter()
            .map(|tool| {
                json!({
                    "type": "function",
                    "function": {
                        "name": tool.name.clone(),
                        "description": tool.description.clone(),
                        "parameters": tool.parameters.clone(),
                    }
                })
            })
            .collect();
        body.insert("tools".to_string(), Value::Array(tools));
        if !entry.caps.parallel_tools {
            body.insert("parallel_tool_calls".to_string(), Value::Bool(false));
        }
    }
    body.insert(
        "messages".to_string(),
        Value::Array(build_messages(req, messages, &sent, replay_thinking)),
    );
    for (key, value) in &entry.options {
        body.insert(key.clone(), value.clone());
    }
    Value::Object(body)
}
fn message_blocks(message: &ModelMessage) -> &[Block] {
    match message {
        ModelMessage::Summary { summary, .. } => summary,
        ModelMessage::Inbound { content, .. } => content,
        ModelMessage::Assistant { content, .. } => content,
        ModelMessage::ToolResult { content, .. } => content,
    }
}
fn plan_images(req: &ModelRequest, messages: &[ModelMessage]) -> BTreeMap<(usize, usize), String> {
    let mut sent = BTreeMap::new();
    if !req.entry.caps.images {
        return sent;
    }
    let mut candidates: Vec<ImageCandidate<'_>> = Vec::new();
    for (message_index, message) in messages.iter().enumerate() {
        if matches!(
            message,
            ModelMessage::Assistant { .. } | ModelMessage::ToolResult { .. }
        ) {
            continue;
        }
        for (block_index, block) in message_blocks(message).iter().enumerate() {
            let Block::Image { blob } = block else {
                continue;
            };
            if !shape::image_fits(blob, &OPENAI_IMAGE_TYPES, OPENAI_IMAGE_MAX_BYTES) {
                continue;
            }
            let Some(bytes) = req.images.get(&blob.hash) else {
                continue;
            };
            let Some(info) = image::image_info(bytes) else {
                continue;
            };
            if info.media_type != blob.media_type.to_ascii_lowercase()
                || info.width == 0
                || info.height == 0
                || info.width > image::IMAGE_MAX_SIDE_PX
                || info.height > image::IMAGE_MAX_SIDE_PX
            {
                continue;
            }
            candidates.push(((message_index, block_index), info, bytes));
        }
    }
    let sizes: Vec<u64> = candidates
        .iter()
        .map(|(_, _, bytes)| bytes.len() as u64)
        .collect();
    let keep = image::pick_images(&sizes);
    for ((key, info, bytes), keep) in candidates.into_iter().zip(keep) {
        if keep {
            let url = format!(
                "data:{};base64,{}",
                info.media_type,
                shape::base64(bytes.as_slice())
            );
            sent.insert(key, url);
        }
    }
    sent
}
fn build_messages(
    req: &ModelRequest,
    messages: &[ModelMessage],
    sent: &BTreeMap<(usize, usize), String>,
    replay_thinking: bool,
) -> Vec<Value> {
    let mut out = Vec::new();
    if !req.system.is_empty() {
        out.push(json!({
            "role": "system",
            "content": req.system.clone(),
        }));
    }
    for (index, message) in messages.iter().enumerate() {
        match message {
            ModelMessage::Summary { summary, .. } => {
                let content = user_content(summary, Some(shape::SUMMARY_PREFIX), index, sent);
                out.push(json!({"role": "user", "content": content}));
            }
            ModelMessage::Inbound {
                origin, content, ..
            } => {
                let prefix = shape::origin_prefix(origin);
                let content = user_content(content, prefix.as_deref(), index, sent);
                out.push(json!({"role": "user", "content": content}));
            }
            ModelMessage::Assistant { content, .. } => {
                if let Some(message) = assistant_message(content, replay_thinking) {
                    out.push(message);
                }
            }
            ModelMessage::ToolResult { call, content, .. } => {
                out.push(json!({
                    "role": "tool",
                    "tool_call_id": call.0.clone(),
                    "content": tool_content(content),
                }));
            }
        }
    }
    out
}
fn user_content(
    blocks: &[Block],
    prefix: Option<&str>,
    message_index: usize,
    sent: &BTreeMap<(usize, usize), String>,
) -> Value {
    enum Segment {
        Text(String),
        Image(String),
    }
    let mut segments: Vec<Segment> = Vec::new();
    if let Some(prefix) = prefix {
        segments.push(Segment::Text(prefix.to_string()));
    }
    for (block_index, block) in blocks.iter().enumerate() {
        match block {
            Block::Text { text } => segments.push(Segment::Text(text.clone())),
            Block::Image { .. } => match sent.get(&(message_index, block_index)) {
                Some(url) => segments.push(Segment::Image(url.clone())),
                None => segments.push(Segment::Text(shape::IMAGE_NOT_SENT.to_string())),
            },
            _ => {}
        }
    }
    let has_image = segments
        .iter()
        .any(|segment| matches!(segment, Segment::Image(_)));
    if has_image {
        let parts: Vec<Value> = segments
            .into_iter()
            .map(|segment| match segment {
                Segment::Text(text) => json!({"type": "text", "text": text}),
                Segment::Image(url) => {
                    json!({"type": "image_url", "image_url": {"url": url}})
                }
            })
            .collect();
        Value::Array(parts)
    } else {
        let texts: Vec<String> = segments
            .into_iter()
            .map(|segment| match segment {
                Segment::Text(text) => text,
                Segment::Image(url) => url,
            })
            .collect();
        Value::String(texts.join("\n\n"))
    }
}
fn assistant_message(content: &[Block], replay_thinking: bool) -> Option<Value> {
    let mut text_parts: Vec<String> = Vec::new();
    let mut tool_calls: Vec<Value> = Vec::new();
    let mut thinking = String::new();
    for block in content {
        match block {
            Block::Text { text } => text_parts.push(text.clone()),
            Block::Image { .. } => text_parts.push(shape::IMAGE_NOT_SENT.to_string()),
            Block::ToolCall { id, name, args, .. } => {
                let arguments = serde_json::to_string(args).unwrap_or_else(|_| "{}".to_string());
                tool_calls.push(json!({
                    "id": id.0.clone(),
                    "type": "function",
                    "function": {"name": shape::sent_tool_name(name), "arguments": arguments},
                }));
            }
            Block::Thinking { text, .. } if replay_thinking => thinking.push_str(text),
            _ => {}
        }
    }
    let content_value = if text_parts.is_empty() {
        Value::Null
    } else {
        Value::String(text_parts.join("\n\n"))
    };
    if content_value.is_null() && tool_calls.is_empty() && thinking.is_empty() {
        return None;
    }
    let mut message = Map::new();
    message.insert("role".to_string(), Value::String("assistant".to_string()));
    message.insert("content".to_string(), content_value);
    if !thinking.is_empty() {
        message.insert("reasoning_content".to_string(), Value::String(thinking));
    }
    if !tool_calls.is_empty() {
        message.insert("tool_calls".to_string(), Value::Array(tool_calls));
    }
    Some(Value::Object(message))
}
fn tool_content(content: &[Block]) -> String {
    let mut parts: Vec<String> = Vec::new();
    for block in content {
        match block {
            Block::Text { text } => parts.push(text.clone()),
            Block::Image { .. } => parts.push(shape::IMAGE_NOT_SENT.to_string()),
            _ => {}
        }
    }
    parts.join("\n\n")
}
