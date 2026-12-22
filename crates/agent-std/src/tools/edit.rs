//! edit 工具（STD4）：行为照 pi，保留换行符和 BOM；宽松匹配时也只动真正要换的那几个字节（N143）。

use std::ops::Range;

use async_trait::async_trait;
use unicode_normalization::UnicodeNormalization;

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
        let edits = parsed.edits;
        let file = View::new(&text, false);
        let mut loose_file: Option<View> = None;
        let mut loose: Vec<String> = Vec::new();
        let mut hits: Vec<Hit> = Vec::with_capacity(k);
        for (i, edit) in edits.iter().enumerate() {
            let mut found = locate(&file, edit, i, false);
            if matches!(found, Err(0)) {
                let file = loose_file.get_or_insert_with(|| View::new(&text, true));
                found = locate(file, edit, i, true);
                if found.is_ok() {
                    loose.push(format!("edits[{i}]"));
                }
            }
            match found {
                Ok(hit) => hits.push(hit),
                Err(0) => {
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
                Err(count) => {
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
            }
        }
        hits.sort_by_key(|hit| hit.whole.start);
        for w in hits.windows(2) {
            if w[0].whole.end > w[1].whole.start {
                return error(&format!(
                    "edits[{}] and edits[{}] overlap in {}. Merge them into one edit or target disjoint regions.",
                    w[0].index, w[1].index, parsed.path
                ));
            }
        }
        let mut new = text.clone();
        for hit in hits.iter().rev() {
            let ending = line_ending(&text, hit.change.start);
            new.replace_range(hit.change.clone(), &hit.text.replace('\n', ending));
        }
        if new == text {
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
        if has_bom {
            new.insert(0, '\u{feff}');
        }
        if let Err(e) = ctx.env.write(&real, new.as_bytes()).await {
            return error(&e.to_string());
        }
        let mut done = format!("Successfully replaced {} block(s) in {}.", k, parsed.path);
        if !loose.is_empty() {
            done.push_str(&format!(
                " {} matched only after ignoring trailing whitespace and look-alike characters such as quotes, dashes and full-width forms.",
                loose.join(", ")
            ));
        }
        ToolOutcome::Ok {
            content: vec![Block::Text { text: done }],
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

/// 一段文字换成用来比的样子，记着哪几处换过，两边的位置能互相换算。
struct View {
    text: String,
    /// 换过的地方，从前往后：在 `text` 里的起止、在原文里的起止。没记的地方两边的字节一样。
    changed: Vec<(Range<usize>, Range<usize>)>,
}

impl View {
    /// 换行符都换成 `\n`。`loose` 时再去掉换行符前面的空白，并把长得一样的字符换成同一个（照 pi）。
    fn new(source: &str, loose: bool) -> View {
        let mut view = View {
            text: String::with_capacity(source.len()),
            changed: Vec::new(),
        };
        let mut at = 0;
        while at < source.len() {
            let rest = &source[at..];
            let end = rest.find(['\n', '\r']).unwrap_or(rest.len());
            let line = &rest[..end];
            let kept = if loose && end < rest.len() {
                line.trim_end()
            } else {
                line
            };
            for (i, c) in kept.char_indices() {
                if !loose || c.is_ascii() {
                    view.text.push(c);
                } else {
                    let from = at + i;
                    view.push(source, from..from + c.len_utf8(), &look_alike(c));
                }
            }
            view.push(source, at + kept.len()..at + end, "");
            at += end;
            if end < rest.len() {
                let len = if rest[end..].starts_with("\r\n") {
                    2
                } else {
                    1
                };
                view.push(source, at..at + len, "\n");
                at += len;
            }
        }
        view
    }

    fn push(&mut self, source: &str, from: Range<usize>, shown: &str) {
        let start = self.text.len();
        self.text.push_str(shown);
        if source[from.clone()] != *shown {
            self.changed.push((start..self.text.len(), from));
        }
    }

    /// `text` 里的位置换成原文里的位置；落在换过的一处中间就是 `None`。
    fn source_at(&self, at: usize) -> Option<usize> {
        let before = self.changed.partition_point(|(shown, _)| shown.start < at);
        match self.changed[..before].last() {
            Some((shown, source)) => Some(source.end + at.checked_sub(shown.end)?),
            None => Some(at),
        }
    }

    /// 原文里的位置换成 `text` 里的位置；落在换过的一处中间，或者紧跟在去掉的空白后面，就是 `None`。
    fn shown_at(&self, at: usize) -> Option<usize> {
        let before = self
            .changed
            .partition_point(|(_, source)| source.start < at);
        match self.changed[..before].last() {
            Some((shown, source)) if shown.is_empty() && source.end == at => None,
            Some((shown, source)) => Some(shown.end + at.checked_sub(source.end)?),
            None => Some(at),
        }
    }
}

/// 宽松匹配时一个字符换成什么：先按 NFKD 拆开（全角变半角、特殊空格变空格、`…` 变 `...`），再把弯引号和各种横线换成 ASCII 的。
fn look_alike(c: char) -> String {
    std::iter::once(c)
        .nfkd()
        .map(|c| match c {
            '\u{2018}'..='\u{201b}' => '\'',
            '\u{201c}'..='\u{201f}' => '"',
            '\u{2010}'..='\u{2015}' | '\u{2212}' => '-',
            c => c,
        })
        .collect()
}

/// 一个编辑在原文里的位置。
struct Hit<'a> {
    index: usize,
    /// `oldText` 对上的整段，查重叠用。
    whole: Range<usize>,
    /// 真正要换掉的那一段，和换上去的文字。
    change: Range<usize>,
    text: &'a str,
}

/// 找 `oldText`，正好出现一次才算；不然返回出现的次数。`oldText` 和 `newText` 开头、结尾相同的部分不动，文件里那几段保持原样。
fn locate<'a>(file: &View, edit: &'a Edit, index: usize, loose: bool) -> Result<Hit<'a>, usize> {
    let (old, new) = (edit.old_text.as_str(), edit.new_text.as_str());
    let view = View::new(old, loose);
    if loose && view.text.trim().is_empty() {
        return Err(0);
    }
    let mut first = None;
    let mut count = 0;
    let mut from = 0;
    while let Some(i) = file.text[from..].find(&view.text) {
        let at = from + i;
        let end = at + view.text.len();
        if let (Some(start), Some(stop)) = (file.source_at(at), file.source_at(end)) {
            first.get_or_insert((at, start..stop));
            count += 1;
            from = end;
        } else {
            // 切开了一个字符，不算。只往后挪一个字符接着找：和它重叠的下一处可能是对的，漏数了会把两处当成一处。
            from = at + view.text.chars().next().map_or(1, char::len_utf8);
        }
    }
    let (at, whole) = match first {
        Some(first) if count == 1 => first,
        _ => return Err(count),
    };
    let place = |n: usize| {
        let at = at + view.shown_at(n)?;
        old.is_char_boundary(n).then(|| file.source_at(at))?
    };
    let same = same_bytes(old.bytes(), new.bytes());
    let (head, start) = (0..=same)
        .rev()
        .find_map(|n| Some((n, place(n)?)))
        .unwrap_or((0, whole.start));
    let same = same_bytes(old[head..].bytes().rev(), new[head..].bytes().rev());
    let (tail, end) = (0..=same)
        .rev()
        .find_map(|n| Some((n, place(old.len() - n)?)))
        .unwrap_or((0, whole.end));
    Ok(Hit {
        index,
        whole,
        change: start..end,
        text: &new[head..new.len() - tail],
    })
}

fn same_bytes(a: impl Iterator<Item = u8>, b: impl Iterator<Item = u8>) -> usize {
    a.zip(b).take_while(|(a, b)| a == b).count()
}

/// 照 pi 认三种走样的写法：`edits` 是一段 JSON 文字；`edits` 是单个对象；`oldText`、`newText` 写在最外层。别的原样返回，由后面的检查报错。
fn repair(args: &Json) -> Json {
    let mut args = args.clone();
    let Some(obj) = args.as_object_mut() else {
        return args;
    };
    if let Some(Json::String(text)) = obj.get("edits") {
        match serde_json::from_str(text) {
            Ok(edits @ (Json::Array(_) | Json::Object(_))) => {
                obj.insert("edits".to_string(), edits);
            }
            _ => return args,
        }
    }
    if let Some(edit @ Json::Object(_)) = obj.get("edits") {
        let edits = Json::Array(vec![edit.clone()]);
        obj.insert("edits".to_string(), edits);
    }
    if let (Some(Json::String(old)), Some(Json::String(new))) =
        (obj.get("oldText"), obj.get("newText"))
    {
        let edit = serde_json::json!({"oldText": old, "newText": new});
        let edits = obj
            .entry("edits")
            .or_insert_with(|| Json::Array(Vec::new()));
        if let Json::Array(edits) = edits {
            edits.push(edit);
            obj.remove("oldText");
            obj.remove("newText");
        }
    }
    args
}

fn parse_args(args: &Json) -> Result<Args, String> {
    let args = repair(args);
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

/// `at` 所在那一行的换行符；最后一行没有换行符时用上一行的。只有整个文件都没有 `\n` 时才把单个 `\r` 当换行符（照 pi）。
fn line_ending(text: &str, at: usize) -> &'static str {
    let line_feed = text[at..]
        .find('\n')
        .map(|i| at + i)
        .or_else(|| text[..at].rfind('\n'));
    match line_feed {
        Some(i) if text[..i].ends_with('\r') => "\r\n",
        Some(_) => "\n",
        None if text.contains('\r') => "\r",
        None => "\n",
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
