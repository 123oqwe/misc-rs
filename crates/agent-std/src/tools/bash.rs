//! bash 工具（STD4）：行为照 pi（超时、输出流）。不解析命令内容（N25）。

use async_trait::async_trait;

use agent_runtime::{
    Block, CallInfo, Concurrency, EffectClass, ExecCommand, ExecSpec, Json, Labels, OutputSink,
    Tool, ToolCtx, ToolOutcome, ToolSpec,
};

/// bash 工具（STD4）：`inspect` 报 `Exclusive` / `Exec`，不带路径（G7）。
pub struct BashTool {
    description: String,
}

impl BashTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）。
    pub fn new(description: String) -> BashTool {
        BashTool { description }
    }
}

#[async_trait]
impl Tool for BashTool {
    /// 名字 `bash`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#bash`）。
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "bash".to_string(),
            description: self.description.clone(),
            parameters: schema(),
            annotations: None,
        }
    }

    /// 报 `Exclusive` / `Exec`，不带路径（STD4、N25）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let parsed = parse_args(args)?;
        let first = parsed.command.lines().next().unwrap_or("");
        let line: String = first.chars().take(200).collect();
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::Exec,
            paths: Vec::new(),
            summary: format!("bash: {line}"),
        })
    }

    /// 经 `ctx.env.exec` 跑命令：自己用 `OutputSink::channel` 建出口，边跑边把读到的片段转给 `ctx.progress`（RT6、R1、R16）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        if ctx.cancel.is_cancelled() {
            return error("cancelled");
        }
        let parsed = match parse_args(&args) {
            Ok(parsed) => parsed,
            Err(message) => return error(&message),
        };
        let timeout = parsed.timeout.unwrap_or(600);
        let (sink, mut rx) = OutputSink::channel(64);
        let spec = ExecSpec {
            command: ExecCommand::Shell {
                command: parsed.command,
            },
            cwd: None,
            pass_env: Vec::new(),
            timeout_ms: Some(timeout * 1000),
            stdin: None,
        };
        let env = ctx.env.clone();
        let cancel = ctx.cancel.clone();
        let progress = ctx.progress.clone();
        let forward = async move {
            while let Some((_stream, chunk)) = rx.recv().await {
                progress.output(&String::from_utf8_lossy(&chunk));
            }
        };
        let (result, ()) = tokio::join!(env.exec(spec, sink, cancel), forward);
        let status = match result {
            Ok(status) => status,
            Err(e) => return error(&e.to_string()),
        };
        let head = String::from_utf8_lossy(&status.output.head);
        let tail = String::from_utf8_lossy(&status.output.tail);
        let out = if tail.is_empty() {
            head.to_string()
        } else {
            let omitted = status
                .output
                .total_bytes
                .saturating_sub(status.output.head.len() as u64)
                .saturating_sub(status.output.tail.len() as u64);
            if omitted == 0 {
                let mut all = status.output.head.clone();
                all.extend_from_slice(&status.output.tail);
                String::from_utf8_lossy(&all).into_owned()
            } else {
                format!(
                    "{head}\n[output capture limit: {omitted} of {} bytes omitted]\n{tail}",
                    status.output.total_bytes
                )
            }
        };
        if status.timed_out {
            return error(&with_status(
                &out,
                &format!("Command timed out after {timeout} seconds"),
            ));
        }
        if status.cancelled {
            return error(&with_status(&out, "Command aborted"));
        }
        match status.code {
            Some(0) => {
                if out.is_empty() {
                    ok("(no output)")
                } else {
                    ok(&out)
                }
            }
            Some(code) => error(&with_status(
                &out,
                &format!("Command exited with code {code}"),
            )),
            None => error(&with_status(&out, "Command was killed by a signal")),
        }
    }
}

struct Args {
    command: String,
    timeout: Option<u64>,
}

fn parse_args(args: &Json) -> Result<Args, String> {
    let obj = args
        .as_object()
        .ok_or_else(|| "arguments must be a JSON object".to_string())?;
    if let Some(key) = obj
        .keys()
        .filter(|key| !matches!(key.as_str(), "command" | "timeout"))
        .min()
    {
        return Err(format!("unknown argument: {key}"));
    }
    let command_value = obj
        .get("command")
        .ok_or_else(|| "missing required argument: command".to_string())?;
    let command = command_value
        .as_str()
        .ok_or_else(|| "command must be a string".to_string())?
        .to_string();
    let timeout = match obj.get("timeout") {
        None => None,
        Some(value) if value.is_null() => None,
        Some(value) => {
            if let Some(n) = value.as_i64() {
                if (1..=86400).contains(&n) {
                    Some(n as u64)
                } else {
                    return Err("timeout must be between 1 and 86400".to_string());
                }
            } else if let Some(n) = value.as_u64() {
                if (1..=86400).contains(&n) {
                    Some(n)
                } else {
                    return Err("timeout must be between 1 and 86400".to_string());
                }
            } else {
                return Err("timeout must be an integer".to_string());
            }
        }
    };
    Ok(Args { command, timeout })
}

fn schema() -> Json {
    serde_json::json!({
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Command line to run in bash."
            },
            "timeout": {
                "type": "integer",
                "minimum": 1,
                "maximum": 86400,
                "description": "Optional time limit in seconds. Default 600."
            }
        },
        "required": ["command"],
        "additionalProperties": false
    })
}

fn with_status(out: &str, message: &str) -> String {
    if out.is_empty() {
        message.to_string()
    } else {
        format!("{out}\n\n{message}")
    }
}

fn ok(text: &str) -> ToolOutcome {
    ToolOutcome::Ok {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        labels: Labels::new(),
    }
}

fn error(message: &str) -> ToolOutcome {
    ToolOutcome::Error {
        content: vec![Block::Text {
            text: message.to_string(),
        }],
    }
}
