//! MCP 服务带来的工具（第 8 节、G13）：`McpTool` 的说明和 `inspect`、代调 `tools/call`、结果换算（图片、音频、
//! 带二进制的 resource 经 `ctx.blobs.put` 存成内容块）、取消和超时。连接用 `frame.rs`；`Server`、`ToolDef` 是
//! `handshake.rs` 的类型，本文件只用、不改。

use std::sync::Arc;
use std::time::Duration;

use async_trait::async_trait;

use agent_runtime::{
    Assembly, Blobs, Block, CallInfo, Concurrency, EffectClass, Json, Labels, Tool, ToolCtx,
    ToolOutcome, ToolSpec,
};

use super::frame::{with_meta, Response};
use super::handshake::{Server, ToolDef};

/// MCP 服务带来的一个工具（第 8 节、G13）：名字是 `<服务名>__<工具名>`（5.3 规矩 2）。拿着它所在的服务
/// （`Arc<Server>`）、自己的 `ToolDef` 和 `call_timeout_ms`；私有字段由本文件的卡定。
pub struct McpTool {
    server: Arc<Server>,
    tool: ToolDef,
    call_timeout_ms: u64,
}

impl McpTool {
    /// 新建（D4）：`server` 是它所在的服务，`tool` 是 `tools/list` 交来的那一项，`call_timeout_ms` 是
    /// `[ext.mcp] call_timeout_ms`。不发任何消息。
    pub fn new(server: Arc<Server>, tool: ToolDef, call_timeout_ms: u64) -> McpTool {
        McpTool {
            server,
            tool,
            call_timeout_ms,
        }
    }
}

/// 把握手完的服务交成装配结果（D4、R18）：按 `servers` 的顺序（`start_all` 已按服务名排好），每个服务包进一个 `Arc`，
/// 它的工具按 `tools` 的顺序各造一个 `McpTool`。返回 `Assembly{tools, prompt: None, redacts: false}`。
/// 没有工具的服务随即丢掉，也就关掉了。
pub fn assembly(servers: Vec<Server>, call_timeout_ms: u64) -> Assembly {
    let mut tools: Vec<Arc<dyn Tool>> = Vec::new();
    let mut warnings: Vec<String> = Vec::new();
    for mut server in servers {
        warnings.extend(std::mem::take(&mut server.skipped));
        if server.tools.is_empty() {
            continue;
        }
        let server = Arc::new(server);
        for tool in server.tools.iter().cloned() {
            tools.push(Arc::new(McpTool::new(
                server.clone(),
                tool,
                call_timeout_ms,
            )));
        }
    }
    Assembly {
        tools,
        prompt: None,
        redacts: false,
        warnings,
    }
}

fn base64_value(c: u8) -> Option<u32> {
    match c {
        b'A'..=b'Z' => Some((c - b'A') as u32),
        b'a'..=b'z' => Some((c - b'a' + 26) as u32),
        b'0'..=b'9' => Some((c - b'0' + 52) as u32),
        b'+' => Some(62),
        b'/' => Some(63),
        _ => None,
    }
}

/// 标准字母表（`A–Z a–z 0–9 + /`）的 base64 解码，末尾的 `=` 可有可无；解不开给 `None`。
fn base64_decode(input: &str) -> Option<Vec<u8>> {
    let bytes = input.as_bytes();
    let mut end = bytes.len();
    let mut padding = 0;
    while end > 0 && bytes[end - 1] == b'=' {
        end -= 1;
        padding += 1;
    }
    if padding > 2 {
        return None;
    }
    let data = &bytes[..end];
    if data.len() % 4 == 1 {
        return None;
    }
    if padding > 0 && !(data.len() + padding).is_multiple_of(4) {
        return None;
    }
    let mut out = Vec::with_capacity(data.len() / 4 * 3);
    let mut i = 0;
    while i < data.len() {
        let mut vals = [0u32; 4];
        let mut n = 0;
        while n < 4 && i + n < data.len() {
            vals[n] = base64_value(data[i + n])?;
            n += 1;
        }
        out.push(((vals[0] << 2) | (vals[1] >> 4)) as u8);
        if n >= 3 {
            out.push(((vals[1] << 4) | (vals[2] >> 2)) as u8);
        }
        if n >= 4 {
            out.push(((vals[2] << 6) | vals[3]) as u8);
        }
        i += 4;
    }
    Some(out)
}

/// 把 `content` 数组里的一项换成 `Block`；存内容块失败给 `Err`（整条调用算 `Error` 的正文）。
async fn content_block(item: &Json, blobs: &Blobs) -> Result<Block, String> {
    let kind = item.get("type").and_then(Json::as_str).unwrap_or("");
    match kind {
        "text" => Ok(Block::Text {
            text: item
                .get("text")
                .and_then(Json::as_str)
                .unwrap_or("")
                .to_string(),
        }),
        "image" | "audio" => {
            let data = item.get("data").and_then(Json::as_str);
            let Some(bytes) = data.and_then(base64_decode) else {
                return Ok(Block::Text {
                    text: format!("[{kind} content: invalid base64 data]"),
                });
            };
            let media_type = item
                .get("mimeType")
                .and_then(Json::as_str)
                .unwrap_or("application/octet-stream");
            let blob = blobs
                .put(&bytes, media_type)
                .await
                .map_err(|err| format!("mcp error: could not store {kind} content: {err:?}"))?;
            if kind == "image" {
                Ok(Block::Image { blob })
            } else {
                Ok(Block::Ref {
                    blob,
                    preview: Some(format!("audio {media_type}, {} bytes", bytes.len())),
                })
            }
        }
        "resource" => {
            let resource = item.get("resource");
            if let Some(text) = resource.and_then(|r| r.get("text")).and_then(Json::as_str) {
                return Ok(Block::Text {
                    text: text.to_string(),
                });
            }
            let data = resource.and_then(|r| r.get("blob")).and_then(Json::as_str);
            let Some(bytes) = data.and_then(base64_decode) else {
                return Ok(Block::Text {
                    text: "[resource content: invalid base64 data]".to_string(),
                });
            };
            let media_type = resource
                .and_then(|r| r.get("mimeType"))
                .and_then(Json::as_str)
                .unwrap_or("application/octet-stream");
            let blob = blobs
                .put(&bytes, media_type)
                .await
                .map_err(|err| format!("mcp error: could not store resource content: {err:?}"))?;
            Ok(Block::Ref {
                blob,
                preview: Some(format!("resource {media_type}, {} bytes", bytes.len())),
            })
        }
        "resource_link" => {
            let uri = item.get("uri").and_then(Json::as_str).unwrap_or("");
            match item.get("name").and_then(Json::as_str) {
                Some(name) => Ok(Block::Text {
                    text: format!("resource link: {name} {uri}"),
                }),
                None => Ok(Block::Text {
                    text: format!("resource link: {uri}"),
                }),
            }
        }
        other => Ok(Block::Text {
            text: format!("[unsupported mcp content type: {other}]"),
        }),
    }
}

/// 把 `tools/call` 的回答换成 `ToolOutcome`（第 8 节）：`error`、`resultType`、`isError`、`content` 逐项换算、
/// `structuredContent`。图片、音频、带二进制的 resource 先 `blobs.put` 存成内容块；有一项存不下，整个调用是 `Error`。
pub async fn outcome(response: Response, blobs: &Blobs) -> ToolOutcome {
    match response {
        Response::Error { code, message } => ToolOutcome::Error {
            content: vec![Block::Text {
                text: format!("mcp error {code}: {message}"),
            }],
        },
        Response::Result(result) => {
            if let Some(result_type) = result.get("resultType") {
                if result_type.as_str() == Some("input_required") {
                    return ToolOutcome::Error {
                        content: vec![Block::Text {
                            text: "mcp error: the server asked for user input, which this client does not support".to_string(),
                        }],
                    };
                }
                if result_type.as_str() != Some("complete") {
                    let shown = match result_type {
                        Json::String(text) => text.clone(),
                        other => {
                            serde_json::to_string(other).unwrap_or_else(|_| "null".to_string())
                        }
                    };
                    return ToolOutcome::Error {
                        content: vec![Block::Text {
                            text: format!("mcp error: unsupported resultType {shown}"),
                        }],
                    };
                }
            }

            let mut content: Vec<Block> = Vec::new();
            if let Some(items) = result.get("content").and_then(Json::as_array) {
                for item in items {
                    match content_block(item, blobs).await {
                        Ok(block) => content.push(block),
                        Err(message) => {
                            return ToolOutcome::Error {
                                content: vec![Block::Text { text: message }],
                            };
                        }
                    }
                }
            }
            if content.is_empty() {
                if let Some(structured) = result.get("structuredContent") {
                    if !structured.is_null() {
                        content.push(Block::Text {
                            text: serde_json::to_string(structured).unwrap_or_default(),
                        });
                    }
                }
            }

            if result.get("isError").and_then(Json::as_bool) == Some(true) {
                ToolOutcome::Error { content }
            } else {
                ToolOutcome::Ok {
                    content,
                    labels: Labels::new(),
                }
            }
        }
    }
}

#[async_trait]
impl Tool for McpTool {
    /// 名字 `<服务名>__<工具名>`、服务给的说明和参数 Schema、标注原样；服务给的标注只进 `summary`（G13）。
    fn spec(&self) -> ToolSpec {
        let name = format!("{}__{}", self.server.name, self.tool.name);
        let description = self
            .tool
            .raw
            .get("description")
            .and_then(Json::as_str)
            .unwrap_or("")
            .to_string();
        let parameters = self
            .tool
            .raw
            .get("inputSchema")
            .cloned()
            .unwrap_or_else(|| serde_json::json!({"type": "object"}));
        let annotations = match self.tool.raw.get("annotations") {
            Some(value) if value.is_object() => Some(value.clone()),
            _ => None,
        };
        ToolSpec {
            name,
            description,
            parameters,
            annotations,
        }
    }

    /// 一律报 `External` + `Exclusive`、不带路径（G13、SEC6）；参数必须是 JSON 对象。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        if !args.is_object() {
            return Err("arguments must be a JSON object".to_string());
        }
        let mut summary = format!("mcp {}/{}", self.server.name, self.tool.name);
        if let Some(annotations) = self.tool.raw.get("annotations").and_then(Json::as_object) {
            if let Some(title) = annotations.get("title").and_then(Json::as_str) {
                summary.push_str(&format!(" \"{title}\""));
            }
            for key in [
                "readOnlyHint",
                "destructiveHint",
                "idempotentHint",
                "openWorldHint",
            ] {
                if let Some(value) = annotations.get(key).and_then(Json::as_bool) {
                    summary.push_str(&format!(" {key}={value}"));
                }
            }
        }
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::External,
            paths: vec![],
            summary,
        })
    }

    /// 代调 `tools/call`（D4）：同时等回答、`ctx.cancel`、`call_timeout_ms`；取消和超时先发 `notifications/cancelled`；
    /// 连接断了、服务退出、取消、超时都记 `Unknown`，不重跑（第 8 节、R17）；回答经 `outcome` 换算。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        if self.server.conn.closed().is_some() {
            return ToolOutcome::Error {
                content: vec![Block::Text {
                    text: format!("mcp server {} is not running", self.server.name),
                }],
            };
        }

        let params = with_meta(
            self.server.generation,
            serde_json::json!({"name": self.tool.name, "arguments": args}),
        );
        let timeout = tokio::time::sleep(Duration::from_millis(self.call_timeout_ms));
        tokio::pin!(timeout);
        let send = self.server.conn.send_request("tools/call", params);
        tokio::pin!(send);
        let pending = tokio::select! {
            biased;
            _ = ctx.cancel.cancelled() => {
                return ToolOutcome::Unknown {
                    note: "mcp call cancelled before the server answered".to_string(),
                };
            }
            _ = &mut timeout => {
                return ToolOutcome::Unknown {
                    note: format!("mcp call timed out after {} ms", self.call_timeout_ms),
                };
            }
            result = &mut send => match result {
                Ok(pending) => pending,
                Err(_) => {
                    return ToolOutcome::Error {
                        content: vec![Block::Text {
                            text: format!("mcp server {} is not running", self.server.name),
                        }],
                    };
                }
            },
        };
        let request_id = pending.id;

        tokio::select! {
            biased;
            response = pending.response() => match response {
                Ok(response) => outcome(response, &ctx.blobs).await,
                Err(_) => ToolOutcome::Unknown {
                    note: format!("mcp server {} exited during the call", self.server.name),
                },
            },
            _ = ctx.cancel.cancelled() => {
                let _ = self.server.conn.try_notify(
                    "notifications/cancelled",
                    Some(serde_json::json!({"requestId": request_id, "reason": "cancelled"})),
                );
                ToolOutcome::Unknown {
                    note: "mcp call cancelled before the server answered".to_string(),
                }
            }
            _ = &mut timeout => {
                let _ = self.server.conn.try_notify(
                    "notifications/cancelled",
                    Some(serde_json::json!({"requestId": request_id, "reason": "timeout"})),
                );
                ToolOutcome::Unknown {
                    note: format!("mcp call timed out after {} ms", self.call_timeout_ms),
                }
            }
        }
    }
}
