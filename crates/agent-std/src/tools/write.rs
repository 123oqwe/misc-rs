//! write 工具（STD4）：行为照 pi。

use async_trait::async_trait;

use agent_runtime::{
    Access, Block, CallInfo, Concurrency, EffectClass, EnvError, FileKind, Json, Labels,
    PathAccess, Tool, ToolCtx, ToolOutcome, ToolSpec,
};

/// write 工具（STD4）：`inspect` 报 `Exclusive` / `LocalWrite` 加路径（Phase 2 改报 `Keyed{key=路径}`，P2-4）。
pub struct WriteTool {
    description: String,
}

impl WriteTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）。
    pub fn new(description: String) -> WriteTool {
        WriteTool { description }
    }
}

#[async_trait]
impl Tool for WriteTool {
    /// 名字 `write`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#write`）。
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "write".to_string(),
            description: self.description.clone(),
            parameters: schema(),
            annotations: None,
        }
    }

    /// 报 `Exclusive` / `LocalWrite` 加写的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let parsed = parse_args(args)?;
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::LocalWrite,
            paths: vec![PathAccess {
                path: parsed.path.clone(),
                access: Access::Write,
            }],
            summary: format!("write {}", parsed.path),
        })
    }

    /// 经 `ctx.env` 原子地写文件（RT6、D12）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        if ctx.cancel.is_cancelled() {
            return error("cancelled");
        }
        let parsed = match parse_args(&args) {
            Ok(parsed) => parsed,
            Err(message) => return error(&message),
        };
        let real = match ctx.env.resolve(&parsed.path, Access::Write) {
            Ok(real) => real,
            Err(e) => return error(&e.to_string()),
        };
        match ctx.env.metadata(&real).await {
            Ok(meta) if meta.kind != FileKind::File => {
                return error(&format!("not a regular file: {}", parsed.path));
            }
            Ok(_) | Err(EnvError::NotFound { .. }) => {}
            Err(e) => return error(&e.to_string()),
        }
        if let Err(e) = ctx.env.write(&real, parsed.content.as_bytes()).await {
            return error(&e.to_string());
        }
        ToolOutcome::Ok {
            content: vec![Block::Text {
                text: format!("Successfully wrote to {}", parsed.path),
            }],
            labels: Labels::new(),
        }
    }
}

struct Args {
    path: String,
    content: String,
}

fn parse_args(args: &Json) -> Result<Args, String> {
    let obj = args
        .as_object()
        .ok_or_else(|| "arguments must be a JSON object".to_string())?;
    if let Some(key) = obj
        .keys()
        .filter(|key| !matches!(key.as_str(), "path" | "content"))
        .min()
    {
        return Err(format!("unknown argument: {key}"));
    }
    let path = match obj.get("path") {
        Some(value) => value
            .as_str()
            .ok_or_else(|| "path must be a string".to_string())?
            .to_string(),
        None => return Err("missing required argument: path".to_string()),
    };
    let content = match obj.get("content") {
        Some(value) => value
            .as_str()
            .ok_or_else(|| "content must be a string".to_string())?
            .to_string(),
        None => return Err("missing required argument: content".to_string()),
    };
    Ok(Args { path, content })
}

fn schema() -> Json {
    serde_json::json!({
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "File to write, relative to the project root."
            },
            "content": {
                "type": "string",
                "description": "The complete new content of the file."
            }
        },
        "required": ["path", "content"],
        "additionalProperties": false
    })
}

fn error(message: &str) -> ToolOutcome {
    ToolOutcome::Error {
        content: vec![Block::Text {
            text: message.to_string(),
        }],
    }
}
