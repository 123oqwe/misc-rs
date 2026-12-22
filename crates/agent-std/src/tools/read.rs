//! read 工具（STD4、D1、G14）：行为照 pi（偏移、行数、图片）；也读本会话的 `blob:<hash>`。

use async_trait::async_trait;

use agent_runtime::{
    Access, BlobRead, Block, CallInfo, Concurrency, EffectClass, FileKind, Json, Labels,
    PathAccess, StoreError, Tool, ToolCtx, ToolOutcome, ToolSpec,
};

/// read 工具（STD4）：`inspect` 报 `Shared` / `ReadOnly` 加路径；有最大字节数，不读非普通文件（G14）；只认本会话日志里出现过的 `blob:<hash>`（D1）。
pub struct ReadTool {
    description: String,
    read_max_bytes: u64,
}

impl ReadTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）；`read_max_bytes` 是 `[limits] read_max_bytes`，比这大的文件直接返回 `Error`（G14、SEC12）。
    pub fn new(description: String, read_max_bytes: u64) -> ReadTool {
        ReadTool {
            description,
            read_max_bytes,
        }
    }

    async fn load(&self, ctx: &ToolCtx, path: &str) -> Result<Vec<u8>, String> {
        if let Some(hash) = path.strip_prefix("blob:") {
            return match ctx.blobs.get(hash, None).await {
                Ok(BlobRead::Bytes(bytes)) => {
                    if bytes.len() as u64 > self.read_max_bytes {
                        Err(too_large(path, bytes.len() as u64, self.read_max_bytes))
                    } else {
                        Ok(bytes)
                    }
                }
                Ok(BlobRead::Gone(_)) => Err(format!("blob not found in this session: {path}")),
                Err(StoreError::BadBlobHash { .. }) => Err(format!(
                    "not a valid blob reference: {path} (expected blob: followed by 64 lowercase hexadecimal digits)"
                )),
                Err(e) => Err(format!("cannot read {path}: {e:?}")),
            };
        }
        let real = ctx
            .env
            .resolve(path, Access::Read)
            .map_err(|e| e.to_string())?;
        let meta = ctx.env.metadata(&real).await.map_err(|e| e.to_string())?;
        if meta.kind != FileKind::File {
            return Err(format!("not a regular file: {path}"));
        }
        if meta.len > self.read_max_bytes {
            return Err(too_large(path, meta.len, self.read_max_bytes));
        }
        ctx.env.read(&real, None).await.map_err(|e| e.to_string())
    }
}

#[async_trait]
impl Tool for ReadTool {
    /// 名字 `read`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#read`）。
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "read".to_string(),
            description: self.description.clone(),
            parameters: schema(),
            annotations: None,
        }
    }

    /// 报 `Shared` / `ReadOnly` 加读的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let parsed = parse_args(args)?;
        let paths = if parsed.path.starts_with("blob:") {
            Vec::new()
        } else {
            vec![PathAccess {
                path: parsed.path.clone(),
                access: Access::Read,
            }]
        };
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths,
            summary: format!("read {}", parsed.path),
        })
    }

    /// 经 `ctx.env` 读文件，或经 `ctx.blobs` 读内容块（RT6、D1）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        if ctx.cancel.is_cancelled() {
            return error("cancelled");
        }
        let parsed = match parse_args(&args) {
            Ok(parsed) => parsed,
            Err(message) => return error(&message),
        };
        let bytes = match self.load(&ctx, &parsed.path).await {
            Ok(bytes) => bytes,
            Err(message) => return error(&message),
        };
        if let Some(media_type) = image_media_type(&bytes) {
            return match ctx.blobs.put(&bytes, media_type).await {
                Ok(blob) => ToolOutcome::Ok {
                    content: vec![
                        Block::Text {
                            text: format!("Read image file [{media_type}]"),
                        },
                        Block::Image { blob },
                    ],
                    labels: Labels::new(),
                },
                Err(StoreError::BlobTooLarge { limit }) => error(&format!(
                    "cannot store the image {}: it is {} bytes and one blob may be at most {} bytes",
                    parsed.path,
                    bytes.len(),
                    limit
                )),
                Err(StoreError::BlobQuota { limit }) => error(&format!(
                    "cannot store the image {}: this session's blob storage is full (limit {} bytes)",
                    parsed.path, limit
                )),
                Err(e) => error(&format!(
                    "cannot store the image {}: {:?}",
                    parsed.path, e
                )),
            };
        }
        let text = String::from_utf8_lossy(&bytes);
        let lines: Vec<&str> = text.split('\n').collect();
        let total = lines.len() as u64;
        let offset = parsed.offset.unwrap_or(1);
        let start = offset - 1;
        if start >= total {
            return error(&format!(
                "Offset {offset} is beyond end of file ({total} lines total)"
            ));
        }
        let end = match parsed.limit {
            Some(limit) => start.saturating_add(limit).min(total),
            None => total,
        };
        let mut body = lines[start as usize..end as usize].join("\n");
        if parsed.limit.is_some() && end < total {
            let remaining = total - end;
            let next = end + 1;
            body.push_str(&format!(
                "\n\n[{remaining} more lines in file. Use offset={next} to continue.]"
            ));
        }
        ToolOutcome::Ok {
            content: vec![Block::Text { text: body }],
            labels: Labels::new(),
        }
    }
}

struct Args {
    path: String,
    offset: Option<u64>,
    limit: Option<u64>,
}

fn parse_args(args: &Json) -> Result<Args, String> {
    let obj = args
        .as_object()
        .ok_or_else(|| "arguments must be a JSON object".to_string())?;
    if let Some(key) = obj
        .keys()
        .filter(|key| !matches!(key.as_str(), "path" | "offset" | "limit"))
        .min()
    {
        return Err(format!("unknown argument: {key}"));
    }
    let path = obj
        .get("path")
        .ok_or_else(|| "missing required argument: path".to_string())?
        .as_str()
        .ok_or_else(|| "path must be a string".to_string())?
        .to_string();
    let offset = match obj.get("offset") {
        Some(value) if !value.is_null() => Some(parse_line("offset", value)?),
        _ => None,
    };
    let limit = match obj.get("limit") {
        Some(value) if !value.is_null() => Some(parse_line("limit", value)?),
        _ => None,
    };
    Ok(Args {
        path,
        offset,
        limit,
    })
}

fn parse_line(name: &str, value: &Json) -> Result<u64, String> {
    if !(value.is_i64() || value.is_u64()) {
        return Err(format!("{name} must be an integer"));
    }
    match value.as_u64() {
        Some(n) if (1..=4294967295).contains(&n) => Ok(n),
        _ => Err(format!("{name} must be between 1 and 4294967295")),
    }
}

fn schema() -> Json {
    serde_json::json!({
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "File to read, relative to the project root, or blob:<hash> for stored full output."
            },
            "offset": {
                "type": "integer",
                "minimum": 1u64,
                "maximum": 4294967295u64,
                "description": "Line number to start from, counting from 1."
            },
            "limit": {
                "type": "integer",
                "minimum": 1u64,
                "maximum": 4294967295u64,
                "description": "Maximum number of lines to return."
            }
        },
        "required": ["path"],
        "additionalProperties": false
    })
}

fn image_media_type(bytes: &[u8]) -> Option<&'static str> {
    if bytes.starts_with(&[0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A]) {
        Some("image/png")
    } else if bytes.starts_with(&[0xFF, 0xD8, 0xFF]) {
        Some("image/jpeg")
    } else if bytes.starts_with(b"GIF87a") || bytes.starts_with(b"GIF89a") {
        Some("image/gif")
    } else if bytes.starts_with(b"RIFF") && bytes.get(8..12) == Some(b"WEBP".as_slice()) {
        Some("image/webp")
    } else {
        None
    }
}

fn too_large(path: &str, len: u64, limit: u64) -> String {
    format!(
        "file is too large to read: {path} is {len} bytes and the limit is {limit} bytes; use bash to read part of it, for example with head, tail or sed -n"
    )
}

fn error(text: &str) -> ToolOutcome {
    ToolOutcome::Error {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
    }
}
