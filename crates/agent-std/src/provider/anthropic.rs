//! `anthropic` 协议（STD1、D7）：`/v1/messages`，SSE。

use std::collections::BTreeMap;
use std::sync::Mutex;

use async_trait::async_trait;
use serde_json::{json, Map, Value};

use agent_runtime::{
    Block, CancelToken, DeltaSink, Effort, FailClass, HeaderValue, ModelEntry, ModelError,
    ModelMessage, ModelRequest, ModelResponse, PrefixMismatch, Provider, ResultStatus, Table,
    ToolSpec, Usage,
};

use crate::provider::anthropic_stream::AnthropicStream;
use crate::provider::classify::{classify, scrub};
use crate::provider::http::{self, ReadError, Reply};
use crate::provider::image::{image_info, pick_images, IMAGE_MAX_SIDE_PX};
use crate::provider::retry::{self, Failure, DEFAULT_RETRY};
use crate::provider::shape::{
    base64, image_fits, origin_prefix, replay_thinking, sent_tool_name, IMAGE_NOT_SENT,
    SUMMARY_PREFIX,
};
use crate::provider::sse::{SseError, SseEvent, SseParser};

const ANTHROPIC_VERSION: &str = "2026-10-21";
const THINKING_BETA: &str = "thinking-binding-controls-2026-08-01";
const PATH: &str = "/v1/messages";
const DEFAULT_MAX_TOKENS: u64 = 32000;
const ERROR_BODY_LIMIT: usize = 65536;
const SSE_EVENT_LIMIT: usize = 16_777_216;
const IMAGE_MAX_BYTES: u64 = 7_500_000;
const IMAGE_TYPES: [&str; 4] = ["image/jpeg", "image/png", "image/gif", "image/webp"];
const RESERVED_OPTIONS: [&str; 5] = ["model", "messages", "system", "tools", "stream"];

/// Anthropic 兼容的 Provider（STD1）。
pub struct Anthropic {
    clients: Mutex<BTreeMap<String, reqwest::Client>>,
}

impl Anthropic {
    /// 新建（STD1）。
    pub fn new() -> Anthropic {
        Anthropic {
            clients: Mutex::new(BTreeMap::new()),
        }
    }

    fn client(&self, model: &str, entry: &ModelEntry) -> Result<reqwest::Client, ModelError> {
        let key = format!("{model}\n{}\n{}", entry.base_url, entry.timeouts.connect_ms);
        let mut clients = match self.clients.lock() {
            Ok(guard) => guard,
            Err(poisoned) => poisoned.into_inner(),
        };
        if let Some(client) = clients.get(&key) {
            return Ok(client.clone());
        }
        let client = http::client(&entry.base_url, &entry.timeouts)?;
        clients.insert(key, client.clone());
        Ok(client)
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
        let entry = &req.entry;
        let key = match req.secrets.get(&entry.key) {
            Ok(key) => key,
            Err(error) => {
                return Err(plain_error(
                    FailClass::Auth,
                    format!("cannot read the API key: {}", error.message),
                    &[],
                ));
            }
        };
        let mut secrets = vec![key.clone()];
        let mut extra_headers: Vec<(String, String)> = Vec::new();
        for (name, value) in &entry.compat.headers {
            let resolved = match value {
                HeaderValue::Text(text) => text.clone(),
                HeaderValue::Secret(reference) => match req.secrets.get(reference) {
                    Ok(value) => {
                        secrets.push(value.clone());
                        value
                    }
                    Err(error) => {
                        return Err(plain_error(
                            FailClass::Auth,
                            format!("cannot read the value of header {name}: {}", error.message),
                            &secrets,
                        ));
                    }
                },
            };
            extra_headers.push((name.clone(), resolved));
        }
        for reserved in RESERVED_OPTIONS {
            if entry.options.contains_key(reserved) {
                return Err(plain_error(
                    FailClass::Invalid,
                    format!(
                        "options key {reserved} is set by the provider and cannot be overridden"
                    ),
                    &secrets,
                ));
            }
        }
        let body = build_body(&req).to_string().into_bytes();
        let client = match self.client(&req.model, entry) {
            Ok(client) => client,
            Err(error) => return Err(plain_error(error.class, error.message, &secrets)),
        };
        let attempt = Attempt {
            client,
            url: format!("{}{PATH}", entry.base_url.trim_end_matches('/')),
            headers: build_headers(entry, &key, extra_headers),
            body,
            entry: req.entry.clone(),
            model: req.model.clone(),
            models: std::sync::Arc::clone(&req.models),
            sink: req.sink.clone(),
            secrets,
            cancel: cancel.clone(),
        };
        retry::retry(&DEFAULT_RETRY, &cancel, &req.sink, move |_n| {
            let attempt = attempt.clone();
            async move { attempt.run().await }
        })
        .await
    }
}

fn plain_error(class: FailClass, message: String, secrets: &[String]) -> ModelError {
    ModelError {
        class,
        message: scrub(&message, secrets),
        usage: None,
    }
}

fn build_headers(
    entry: &ModelEntry,
    key: &str,
    extra: Vec<(String, String)>,
) -> Vec<(String, String)> {
    let mut headers = vec![
        ("content-type".to_string(), "application/json".to_string()),
        ("accept".to_string(), "text/event-stream".to_string()),
        ("x-api-key".to_string(), key.to_string()),
        (
            "anthropic-version".to_string(),
            ANTHROPIC_VERSION.to_string(),
        ),
    ];
    let mut rest = extra;
    if beta_active(entry) {
        let mut beta = THINKING_BETA.to_string();
        let mut kept = Vec::new();
        for (name, value) in rest {
            if name.eq_ignore_ascii_case("anthropic-beta") {
                beta.push(',');
                beta.push_str(&value);
            } else {
                kept.push((name, value));
            }
        }
        headers.push(("anthropic-beta".to_string(), beta));
        rest = kept;
    }
    for (name, value) in rest {
        match headers
            .iter_mut()
            .find(|(existing, _)| existing.eq_ignore_ascii_case(&name))
        {
            Some(existing) => existing.1 = value,
            None => headers.push((name, value)),
        }
    }
    headers
}

fn beta_active(entry: &ModelEntry) -> bool {
    entry.compat.prefix_mismatch.is_some() && entry.caps.thinking
}
fn build_body(req: &ModelRequest) -> Value {
    let entry = &req.entry;
    let messages = replay_thinking(req.messages.clone(), &req.model, entry, &|name| {
        req.models.get(name).cloned()
    });
    let plans = plan_images(req, &messages);
    let mut body = Map::new();
    body.insert("model".to_string(), Value::String(entry.id.clone()));
    body.insert("max_tokens".to_string(), json!(DEFAULT_MAX_TOKENS));
    body.insert("stream".to_string(), Value::Bool(true));
    body.insert("cache_control".to_string(), json!({"type": "ephemeral"}));
    if !req.system.is_empty() {
        body.insert("system".to_string(), Value::String(req.system.clone()));
    }
    if !req.tools.is_empty() {
        let tools: Vec<Value> = req.tools.iter().map(tool_json).collect();
        body.insert("tools".to_string(), Value::Array(tools));
        if !entry.caps.parallel_tools {
            body.insert(
                "tool_choice".to_string(),
                json!({"type": "auto", "disable_parallel_tool_use": true}),
            );
        }
    }
    if let Some(thinking) = thinking_json(entry, req.effort) {
        body.insert("thinking".to_string(), thinking);
    }
    if let (true, Some(effort)) = (entry.caps.thinking, req.effort) {
        body.insert(
            "output_config".to_string(),
            json!({"effort": effort_level(effort)}),
        );
    }
    body.insert("messages".to_string(), build_messages(&messages, &plans));
    for (key, value) in &entry.options {
        body.insert(key.clone(), value.clone());
    }
    Value::Object(body)
}

fn tool_json(tool: &ToolSpec) -> Value {
    json!({"name": tool.name, "description": tool.description, "input_schema": tool.parameters})
}
fn thinking_json(entry: &ModelEntry, effort: Option<Effort>) -> Option<Value> {
    if !entry.caps.thinking {
        return None;
    }
    let behavior = match entry.compat.prefix_mismatch {
        Some(PrefixMismatch::DropBlock) => Some("drop_block"),
        Some(PrefixMismatch::Error) => Some("error"),
        None => None,
    };
    let off = matches!(effort, Some(Effort::Off));
    if off && behavior.is_none() {
        return None;
    }
    let display = if off { "omitted" } else { "summarized" };
    let mut thinking = json!({"type": "adaptive", "display": display});
    if let Some(value) = behavior {
        thinking["block_binding"] = json!({"prefix_mismatch_behavior": value});
    }
    Some(thinking)
}

fn effort_level(effort: Effort) -> &'static str {
    match effort {
        Effort::Off | Effort::Low => "low",
        Effort::Medium => "medium",
        Effort::High => "high",
    }
}
enum ImagePlan {
    Send {
        media_type: &'static str,
        data: String,
    },
    Placeholder,
}

fn plan_images(req: &ModelRequest, messages: &[ModelMessage]) -> Vec<ImagePlan> {
    let mut plans: Vec<ImagePlan> = Vec::new();
    let mut candidates: Vec<(usize, &'static str, &[u8], u64)> = Vec::new();
    for message in messages {
        let assistant = matches!(message, ModelMessage::Assistant { .. });
        for block in blocks_of(message) {
            let Block::Image { blob } = block else {
                continue;
            };
            let index = plans.len();
            plans.push(ImagePlan::Placeholder);
            if assistant || !req.entry.caps.images {
                continue;
            }
            if !image_fits(blob, &IMAGE_TYPES, IMAGE_MAX_BYTES) {
                continue;
            }
            let Some(bytes) = req.images.get(&blob.hash) else {
                continue;
            };
            let Some(info) = image_info(bytes) else {
                continue;
            };
            if info.media_type != blob.media_type.to_ascii_lowercase() {
                continue;
            }
            if info.width == 0 || info.height == 0 {
                continue;
            }
            if info.width > IMAGE_MAX_SIDE_PX || info.height > IMAGE_MAX_SIDE_PX {
                continue;
            }
            candidates.push((index, info.media_type, bytes.as_slice(), bytes.len() as u64));
        }
    }
    let sizes: Vec<u64> = candidates.iter().map(|(_, _, _, len)| *len).collect();
    let keep = pick_images(&sizes);
    for ((index, media_type, bytes, _), send) in candidates.into_iter().zip(keep) {
        if send {
            plans[index] = ImagePlan::Send {
                media_type,
                data: base64(bytes),
            };
        }
    }
    plans
}

fn blocks_of(message: &ModelMessage) -> &[Block] {
    match message {
        ModelMessage::Summary { summary, .. } => summary,
        ModelMessage::Inbound { content, .. } => content,
        ModelMessage::Assistant { content, .. } => content,
        ModelMessage::ToolResult { content, .. } => content,
    }
}
fn build_messages(messages: &[ModelMessage], plans: &[ImagePlan]) -> Value {
    let mut merged: Vec<(&'static str, Vec<Value>)> = Vec::new();
    let mut cursor = 0usize;
    for message in messages {
        let (role, blocks) = match message {
            ModelMessage::Summary { summary, .. } => {
                let mut out = vec![text_block(SUMMARY_PREFIX)];
                for block in summary {
                    push_block(&mut out, block, false, plans, &mut cursor);
                }
                ("user", out)
            }
            ModelMessage::Inbound {
                origin, content, ..
            } => {
                let mut out = Vec::new();
                if let Some(prefix) = origin_prefix(origin) {
                    out.push(text_block(&prefix));
                }
                for block in content {
                    push_block(&mut out, block, false, plans, &mut cursor);
                }
                ("user", out)
            }
            ModelMessage::Assistant { content, .. } => {
                let mut out = Vec::new();
                for block in content {
                    push_block(&mut out, block, true, plans, &mut cursor);
                }
                if out.is_empty() {
                    continue;
                }
                ("assistant", out)
            }
            ModelMessage::ToolResult {
                call,
                status,
                content,
                ..
            } => {
                let mut results = Vec::new();
                for block in content {
                    push_block(&mut results, block, false, plans, &mut cursor);
                }
                let mut object = Map::new();
                object.insert("type".to_string(), json!("tool_result"));
                object.insert("tool_use_id".to_string(), Value::String(call.0.clone()));
                if !results.is_empty() {
                    object.insert("content".to_string(), Value::Array(results));
                }
                object.insert(
                    "is_error".to_string(),
                    Value::Bool(*status != ResultStatus::Ok),
                );
                ("user", vec![Value::Object(object)])
            }
        };
        match merged.last_mut() {
            Some((last_role, last_blocks)) if *last_role == role => last_blocks.extend(blocks),
            _ => merged.push((role, blocks)),
        }
    }
    Value::Array(
        merged
            .into_iter()
            .map(|(role, blocks)| json!({"role": role, "content": blocks}))
            .collect(),
    )
}

fn push_block(
    out: &mut Vec<Value>,
    block: &Block,
    assistant: bool,
    plans: &[ImagePlan],
    cursor: &mut usize,
) {
    match block {
        Block::Image { .. } => {
            let sent = match plans.get(*cursor) {
                Some(ImagePlan::Send { media_type, data }) => Some((*media_type, data.as_str())),
                _ => None,
            };
            *cursor += 1;
            if assistant {
                out.push(text_block(IMAGE_NOT_SENT));
            } else if let Some((media_type, data)) = sent {
                out.push(json!({
                    "type": "image",
                    "source": {"type": "base64", "media_type": media_type, "data": data},
                }));
            } else {
                out.push(text_block(IMAGE_NOT_SENT));
            }
        }
        Block::Text { text } if !text.is_empty() => out.push(text_block(text)),
        Block::ToolCall { id, name, args, .. } if assistant => {
            out.push(json!({"type": "tool_use", "id": id.0, "name": sent_tool_name(name), "input": args}));
        }
        Block::Thinking {
            text,
            sig: Some(sig),
            ..
        } if assistant => {
            out.push(json!({"type": "thinking", "thinking": text, "signature": sig}));
        }
        Block::Opaque { data, .. }
            if assistant
                && data.get("type").and_then(Value::as_str) == Some("redacted_thinking") =>
        {
            out.push(data.clone());
        }
        _ => {}
    }
}

fn text_block(text: &str) -> Value {
    json!({"type": "text", "text": text})
}
fn http_error_message(status: u16, body: &str) -> String {
    if let Ok(value) = serde_json::from_str::<Value>(body) {
        if let Some(error) = value.get("error") {
            if let Some(message) = error.get("message").and_then(Value::as_str) {
                let tag = error
                    .get("type")
                    .and_then(Value::as_str)
                    .or_else(|| error.get("code").and_then(Value::as_str));
                return match tag {
                    Some(tag) => format!("HTTP {status}: {tag}: {message}"),
                    None => format!("HTTP {status}: {message}"),
                };
            }
        }
    }
    if body.is_empty() {
        return format!("HTTP {status}");
    }
    let head: String = body.chars().take(1000).collect();
    format!("HTTP {status}: {head}")
}

#[derive(Clone)]
struct Attempt {
    client: reqwest::Client,
    url: String,
    headers: Vec<(String, String)>,
    body: Vec<u8>,
    entry: ModelEntry,
    model: String,
    models: std::sync::Arc<Table<ModelEntry>>,
    sink: DeltaSink,
    secrets: Vec<String>,
    cancel: CancelToken,
}

impl Attempt {
    async fn run(&self) -> Result<ModelResponse, Failure> {
        let reply = http::post(
            &self.client,
            &self.url,
            &self.headers,
            self.body.clone(),
            &self.entry.timeouts,
            &self.cancel,
        )
        .await
        .map_err(|failure| self.scrub_failure(failure))?;
        if !(200..=299).contains(&reply.status) {
            return Err(self.status_failure(reply).await);
        }
        self.read_stream(reply).await
    }

    fn model_error(&self, class: FailClass, message: &str, usage: Option<Usage>) -> ModelError {
        ModelError {
            class,
            message: scrub(message, &self.secrets),
            usage,
        }
    }

    fn scrub_failure(&self, failure: Failure) -> Failure {
        Failure {
            error: ModelError {
                class: failure.error.class,
                message: scrub(&failure.error.message, &self.secrets),
                usage: failure.error.usage,
            },
            retry_after_ms: failure.retry_after_ms,
            retry: failure.retry,
        }
    }

    async fn status_failure(&self, reply: Reply) -> Failure {
        let status = reply.status;
        let retry_after_ms = reply.retry_after_ms;
        let should_retry = reply.should_retry;
        let body = reply
            .text(ERROR_BODY_LIMIT, self.entry.timeouts.idle_ms, &self.cancel)
            .await;
        if self.cancel.is_cancelled() {
            return Failure {
                error: self.model_error(FailClass::Cancelled, "model call cancelled", None),
                retry_after_ms: None,
                retry: false,
            };
        }
        let class = classify(status, &body, self.entry.compat.overflow_pattern.as_deref());
        Failure {
            error: self.model_error(class, &http_error_message(status, &body), None),
            retry_after_ms,
            retry: should_retry != Some(false),
        }
    }

    async fn read_stream(&self, mut reply: Reply) -> Result<ModelResponse, Failure> {
        let mut parser = SseParser::new(SSE_EVENT_LIMIT);
        let mut stream = AnthropicStream::new(&self.model, &self.entry, self.models.clone());
        let mut finished = false;
        loop {
            match reply.chunk(self.entry.timeouts.idle_ms, &self.cancel).await {
                Ok(Some(piece)) => {
                    let events = match parser.push(&piece) {
                        Ok(events) => events,
                        Err(error) => return Err(self.sse_failure(error, &stream)),
                    };
                    for event in events {
                        self.dispatch(&mut stream, &event)?;
                        if stream.done() {
                            finished = true;
                            break;
                        }
                    }
                    if finished {
                        break;
                    }
                    if let Some(error) = parser.error() {
                        return Err(self.sse_failure(error, &stream));
                    }
                }
                Ok(None) => {
                    match parser.finish() {
                        Ok(Some(event)) => self.dispatch(&mut stream, &event)?,
                        Ok(None) => {}
                        Err(error) => return Err(self.sse_failure(error, &stream)),
                    }
                    break;
                }
                Err(error) => return Err(self.read_failure(error, &stream)),
            }
        }
        match stream.finish() {
            Ok(response) => Ok(response),
            Err(error) => Err(self.stream_failure(error)),
        }
    }

    fn dispatch(&self, stream: &mut AnthropicStream, event: &SseEvent) -> Result<(), Failure> {
        let deltas = stream
            .event(event)
            .map_err(|error| self.stream_failure(error))?;
        for delta in deltas {
            self.sink.delta(delta);
        }
        Ok(())
    }

    fn stream_failure(&self, error: ModelError) -> Failure {
        Failure {
            error: self.model_error(error.class, &error.message, error.usage),
            retry_after_ms: None,
            retry: false,
        }
    }

    fn read_failure(&self, error: ReadError, stream: &AnthropicStream) -> Failure {
        let (class, message) = match error {
            ReadError::Idle { ms } => (
                FailClass::Transient,
                format!("no data from the server for {ms} ms"),
            ),
            ReadError::Broken { message } => {
                (FailClass::Transient, format!("connection lost: {message}"))
            }
            ReadError::Cancelled => (FailClass::Cancelled, "model call cancelled".to_string()),
        };
        Failure {
            error: self.model_error(class, &message, stream.usage()),
            retry_after_ms: None,
            retry: false,
        }
    }

    fn sse_failure(&self, error: SseError, stream: &AnthropicStream) -> Failure {
        let (class, message) = match error {
            SseError::EventTooLarge { limit } => (
                FailClass::Invalid,
                format!("stream event larger than {limit} bytes"),
            ),
            SseError::NotUtf8 => (FailClass::Invalid, "stream is not valid UTF-8".to_string()),
        };
        Failure {
            error: self.model_error(class, &message, stream.usage()),
            retry_after_ms: None,
            retry: false,
        }
    }
}
