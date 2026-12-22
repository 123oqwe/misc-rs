//! edit 工具（STD4）：行为照 pi，保留换行符和 BOM。

use async_trait::async_trait;

use agent_runtime::{
    Access, Block, CallInfo, Concurrency, EffectClass, FileKind, Json, Labels, PathAccess, Tool,
    ToolCtx, ToolOutcome, ToolSpec,
};

/// edit 工具（STD4）：`inspect` 报 `Exclusive` / `LocalWrite` 加路径（Phase 2 改报 `Keyed{key=路径}`，P2-4）。
pub struct EditTool {
    description: String,
    read_max_bytes: u64,
}

impl EditTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）；`read_max_bytes` 是 `[limits] read_max_bytes`，比这大的文件直接返回 `Error`（G14、SEC12）。
    pub fn new(description: String, read_max_bytes: u64) -> EditTool {
        EditTool {
            description,
            read_max_bytes,
        }
    }
}

#[async_trait]
impl Tool for EditTool {
    /// 名字 `edit`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#edit`）。
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "edit".to_string(),
            description: self.description.clone(),
            parameters: schema(),
            annotations: None,
        }
    }

    /// 报 `Exclusive` / `LocalWrite` 加改的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let parsed = parse_args(args)?;
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::LocalWrite,
            paths: vec![PathAccess {
                path: parsed.path.clone(),
                access: Access::Write,
            }],
            summary: format!("edit {}", parsed.path),
        })
    }

    /// 经 `ctx.env` 读、改、原子地写回，保留换行符和 BOM（STD4、D12）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        if ctx.cancel.is_cancelled() {
            return error("cancelled");
        }
        let parsed = match parse_args(&args) {
            Ok(parsed) => parsed,
            Err(message) => return error(&message),
        };
        let k = parsed.edits.len();
        for (i, edit) in parsed.edits.iter().enumerate() {
            if edit.old_text.is_empty() {
                return error(&if k == 1 {
                    format!("oldText must not be empty in {}.", parsed.path)
                } else {
                    format!("edits[{}].oldText must not be empty in {}.", i, parsed.path)
                });
            }
        }
        let real = match ctx.env.resolve(&parsed.path, Access::Write) {
            Ok(real) => real,
            Err(e) => return error(&e.to_string()),
        };
        let meta = match ctx.env.metadata(&real).await {
            Ok(meta) => meta,
            Err(e) => return error(&e.to_string()),
        };
        if meta.kind != FileKind::File {
            return error(&format!("not a regular file: {}", parsed.path));
        }
        if meta.len > self.read_max_bytes {
            return error(&format!(
                "file is too large to edit: {} is {} bytes and the limit is {} bytes; use bash to change it, for example with sed",
                parsed.path, meta.len, self.read_max_bytes
            ));
        }
        let bytes = match ctx.env.read(&real, None).await {
            Ok(bytes) => bytes,
            Err(e) => return error(&e.to_string()),
        };
        let mut text = match String::from_utf8(bytes) {
            Ok(text) => text,
            Err(_) => {
                return error(&format!(
                    "cannot edit {}: the file is not valid UTF-8",
                    parsed.path
                ));
            }
        };
        let has_bom = text.starts_with('\u{feff}');
        if has_bom {
            text = text[3..].to_string();
        }
        let crlf = detect_line_ending(&text);
        let base = normalize_line_endings(&text);
        let edits = parsed.edits;
        let mut positions: Vec<(usize, usize, usize, &str)> = Vec::with_capacity(k);
        for (i, edit) in edits.iter().enumerate() {
            let count = base.matches(&edit.old_text).count();
            if count == 0 {
                return error(&if k == 1 {
                    format!(
                        "Could not find the exact text in {}. The old text must match exactly including all whitespace and newlines.",
                        parsed.path
                    )
                } else {
                    format!(
                        "Could not find edits[{}] in {}. The oldText must match exactly including all whitespace and newlines.",
                        i, parsed.path
                    )
                });
            }
            if count > 1 {
                return error(&if k == 1 {
                    format!(
                        "Found {} occurrences of the text in {}. The text must be unique. Please provide more context to make it unique.",
                        count, parsed.path
                    )
                } else {
                    format!(
                        "Found {} occurrences of edits[{}] in {}. Each oldText must be unique. Please provide more context to make it unique.",
                        count, i, parsed.path
                    )
                });
            }
            let start = base.find(&edit.old_text).expect("count is one");
            positions.push((start, start + edit.old_text.len(), i, &edit.new_text));
        }
        positions.sort_by_key(|(start, _, _, _)| *start);
        for w in positions.windows(2) {
            let (_, prev_end, prev_i, _) = w[0];
            let (next_start, _, next_i, _) = w[1];
            if prev_end > next_start {
                return error(&format!(
                    "edits[{}] and edits[{}] overlap in {}. Merge them into one edit or target disjoint regions.",
                    prev_i, next_i, parsed.path
                ));
            }
        }
        let mut new = base.clone();
        for (start, end, _, new_text) in positions.iter().rev() {
            new.replace_range(*start..*end, new_text);
        }
        if new == base {
            return error(&if k == 1 {
                format!(
                    "No changes made to {}. The replacement produced identical content. This might indicate an issue with special characters or the text not existing as expected.",
                    parsed.path
                )
            } else {
                format!(
                    "No changes made to {}. The replacements produced identical content.",
                    parsed.path
                )
            });
        }
        if crlf {
            new = new.replace('\n', "\r\n");
        }
        if has_bom {
            new.insert(0, '\u{feff}');
        }
        if let Err(e) = ctx.env.write(&real, new.as_bytes()).await {
            return error(&e.to_string());
        }
        ToolOutcome::Ok {
            content: vec![Block::Text {
                text: format!("Successfully replaced {} block(s) in {}.", k, parsed.path),
            }],
            labels: Labels::new(),
        }
    }
}

struct Args {
    path: String,
    edits: Vec<Edit>,
}

struct Edit {
    old_text: String,
    new_text: String,
}

fn parse_args(args: &Json) -> Result<Args, String> {
    let obj = args
        .as_object()
        .ok_or_else(|| "arguments must be a JSON object".to_string())?;
    if let Some(key) = obj
        .keys()
        .filter(|key| !matches!(key.as_str(), "path" | "edits"))
        .min()
    {
        return Err(format!("unknown argument: {key}"));
    }
    let path_value = obj
        .get("path")
        .ok_or_else(|| "missing required argument: path".to_string())?;
    let edits_value = obj
        .get("edits")
        .ok_or_else(|| "missing required argument: edits".to_string())?;
    let path = path_value
        .as_str()
        .ok_or_else(|| "path must be a string".to_string())?
        .to_string();
    let edits = parse_edits(edits_value)?;
    Ok(Args { path, edits })
}

fn parse_edits(value: &Json) -> Result<Vec<Edit>, String> {
    let arr = value
        .as_array()
        .ok_or_else(|| "edits must be an array".to_string())?;
    if arr.is_empty() {
        return Err("edits must contain at least one replacement".to_string());
    }
    let mut edits = Vec::with_capacity(arr.len());
    for (i, item) in arr.iter().enumerate() {
        let item = item
            .as_object()
            .ok_or_else(|| format!("edits[{i}] must be an object"))?;
        if let Some(key) = item
            .keys()
            .filter(|key| !matches!(key.as_str(), "oldText" | "newText"))
            .min()
        {
            return Err(format!("unknown argument: edits[{i}].{key}"));
        }
        let old = item
            .get("oldText")
            .ok_or_else(|| format!("missing required argument: edits[{i}].oldText"))?;
        let new = item
            .get("newText")
            .ok_or_else(|| format!("missing required argument: edits[{i}].newText"))?;
        let old_text = old
            .as_str()
            .ok_or_else(|| format!("edits[{i}].oldText must be a string"))?
            .to_string();
        let new_text = new
            .as_str()
            .ok_or_else(|| format!("edits[{i}].newText must be a string"))?
            .to_string();
        edits.push(Edit {
            old_text: normalize_line_endings(&old_text),
            new_text: normalize_line_endings(&new_text),
        });
    }
    Ok(edits)
}

fn normalize_line_endings(text: &str) -> String {
    text.replace("\r\n", "\n").replace('\r', "\n")
}

fn detect_line_ending(text: &str) -> bool {
    match text.find('\n') {
        Some(pos) if pos > 0 => text.as_bytes()[pos - 1] == b'\r',
        Some(_) => false,
        None => false,
    }
}

fn schema() -> Json {
    serde_json::json!({
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "File to edit, relative to the project root."
            },
            "edits": {
                "type": "array",
                "minItems": 1,
                "description": "Replacements, each matched against the file as it was before this call.",
                "items": {
                    "type": "object",
                    "properties": {
                        "oldText": {
                            "type": "string",
                            "description": "Exact text to replace; it must appear exactly once."
                        },
                        "newText": {
                            "type": "string",
                            "description": "Text to put in its place."
                        }
                    },
                    "required": ["oldText", "newText"],
                    "additionalProperties": false
                }
            }
        },
        "required": ["path", "edits"],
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
