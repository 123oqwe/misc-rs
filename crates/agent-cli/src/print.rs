//! 打印（第 7 节、C4、G15、5.3 规矩 5）：`--json` 每行一个 `Update`；给人看的流式输出；批准提示；`list`、`sessions`。

use agent_runtime::{
    Block, CallId, EventBody, FailClass, Json, Layer, Progress, ResultStatus, SessionMeta, Source,
    SuspendReason, Table, Update,
};

use crate::{is_unsafe_for_terminal, one_line};

/// `--json` 的一行（第 7 节）：一个 `Update`，带 `"v":1`；`Settled` 那一行带完整状态，含失败的 `class`（C4）。
pub fn json_line(update: &Update) -> String {
    match serde_json::to_string(update) {
        Ok(text) => match text.strip_prefix('{') {
            Some(rest) => format!("{{\"v\":1,{rest}"),
            None => "{\"v\":1}".to_string(),
        },
        Err(_) => "{\"v\":1}".to_string(),
    }
}

/// 给人看的流式输出（第 7 节）：返回要打印的文字；这条更新不用打印时返回 `None`。
pub fn human(update: &Update) -> Option<String> {
    match update {
        Update::Event { event } => match &event.body {
            EventBody::AssistantMessage { content, .. } => assistant_message(content),
            EventBody::ToolResult {
                call,
                status,
                content,
                ..
            } => Some(tool_result(call, *status, content)),
            EventBody::Suspended { reason } => suspended(reason),
            EventBody::Compacted { upto, .. } => {
                Some(format!("[context compacted up to seq {upto}]\n"))
            }
            EventBody::Ended {} => Some("[session ended]\n".to_string()),
            EventBody::SessionStarted { .. }
            | EventBody::Inbound { .. }
            | EventBody::ToolStarted { .. }
            | EventBody::Resumed { .. }
            | EventBody::Usage(_)
            | EventBody::Custom { .. }
            | EventBody::Unknown(_) => None,
        },
        Update::Progress { progress } => match progress {
            Progress::ModelDelta { text, thinking } => {
                if *thinking || text.is_empty() {
                    None
                } else {
                    Some(human_text(text))
                }
            }
            Progress::Warning { message } => Some(format!("[warning] {}\n", human_text(message))),
            Progress::ToolOutput { .. } | Progress::Custom { .. } => None,
            _ => None,
        },
        Update::Settled { .. } | Update::Lagged { .. } => None,
        _ => None,
    }
}

/// 批准提示的一条（G15）：显示工具名和完整的有效参数，不只是 `summary`。
pub fn approval_prompt(call: &CallId, name: &str, args: &Json, reason: &str) -> String {
    let mut out = format!(
        "[approval] call {} wants to run {}\n  reason: {}\n  args:\n",
        one_line(&call.0),
        one_line(name),
        one_line(reason)
    );
    let pretty = serde_json::to_string_pretty(args).unwrap_or_else(|_| "null".to_string());
    for line in pretty.lines() {
        out.push_str("    ");
        out.push_str(&human_text(line));
        out.push('\n');
    }
    out
}

/// `openagent list <表>` 的输出（5.3 规矩 5）：每个名字一行，写来自哪一层、盖掉了谁；不可信的同名条目标“不可信的同名条目已忽略”（G1）。
pub fn list_table<T>(table: &Table<T>) -> String {
    let mut out = String::new();
    for name in table.names() {
        let Some(entry) = table.entry(&name) else {
            continue;
        };
        out.push_str(&one_line(&name));
        out.push_str("  ");
        out.push_str(&one_line(&source_text(&entry.source)));
        if !entry.shadowed.is_empty() {
            out.push_str("  overrides: ");
            out.push_str(&source_list(&entry.shadowed));
        }
        if !entry.ignored.is_empty() {
            out.push_str("  ignored untrusted: ");
            out.push_str(&source_list(&entry.ignored));
        }
        out.push('\n');
    }
    out
}

/// `openagent sessions` 的输出（第 7 节）。
pub fn sessions(metas: &[SessionMeta]) -> String {
    let mut out = String::new();
    for meta in metas {
        out.push_str(&one_line(&meta.id.0));
        out.push_str("  ");
        out.push_str(&utc_timestamp(meta.started_at_ms));
        out.push_str("  ");
        out.push_str(&one_line(&meta.root));
        out.push('\n');
    }
    out
}

fn assistant_message(content: &[Block]) -> Option<String> {
    let mut out = String::new();
    if content
        .iter()
        .any(|block| matches!(block, Block::Text { .. }))
    {
        out.push('\n');
    }
    out.push_str(&tool_lines(content));
    if out.is_empty() {
        None
    } else {
        Some(out)
    }
}

/// 助手消息里的 `[tool` 行：每个 `ToolCall` 一行。
fn tool_lines(content: &[Block]) -> String {
    let mut out = String::new();
    for block in content {
        if let Block::ToolCall { id, name, args, .. } = block {
            let json = serde_json::to_string(args).unwrap_or_else(|_| "null".to_string());
            out.push_str(&format!(
                "[tool {}] {} {}\n",
                one_line(&id.0),
                one_line(name),
                one_line(&json)
            ));
        }
    }
    out
}

fn tool_result(call: &CallId, status: ResultStatus, content: &[Block]) -> String {
    let status_text = match status {
        ResultStatus::Ok => "ok",
        ResultStatus::Error => "error",
        ResultStatus::Denied => "denied",
        ResultStatus::Skipped => "skipped",
        ResultStatus::Unknown => "unknown",
    };
    let mut out = format!("[result {}] {status_text}", one_line(&call.0));
    if status != ResultStatus::Ok {
        let first_text = content.iter().find_map(|block| match block {
            Block::Text { text } => Some(text),
            _ => None,
        });
        if let Some(text) = first_text {
            let first_line = text.split('\n').next().unwrap_or("");
            out.push_str(": ");
            out.push_str(&one_line(first_line));
        }
    }
    out.push('\n');
    out
}

fn suspended(reason: &SuspendReason) -> Option<String> {
    match reason {
        SuspendReason::Approval { .. } => None,
        SuspendReason::Paused => Some("[paused]\n".to_string()),
        SuspendReason::Budget { kind } => {
            let text = match kind {
                agent_runtime::BudgetKind::Steps => "step",
                agent_runtime::BudgetKind::Cost => "cost",
            };
            Some(format!("[stopped: {text} limit reached]\n"))
        }
        SuspendReason::Interrupted { cause } => match cause {
            agent_runtime::InterruptCause::Cancelled => {
                Some("[interrupted: cancelled]\n".to_string())
            }
            agent_runtime::InterruptCause::Crashed => {
                Some("[interrupted: the previous run crashed]\n".to_string())
            }
            agent_runtime::InterruptCause::Failed { class, message } => Some(format!(
                "[error {}] {}\n",
                fail_class_name(*class),
                one_line(message)
            )),
        },
    }
}

fn fail_class_name(class: FailClass) -> &'static str {
    match class {
        FailClass::ContextOverflow => "ContextOverflow",
        FailClass::Transient => "Transient",
        FailClass::Overloaded => "Overloaded",
        FailClass::Auth => "Auth",
        FailClass::Invalid => "Invalid",
        FailClass::Refused => "Refused",
        FailClass::Cancelled => "Cancelled",
        FailClass::Prepare => "Prepare",
    }
}

fn human_text(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for c in text.chars() {
        if is_unsafe_for_terminal(c) && c != '\n' && c != '\t' {
            out.extend(c.escape_default());
        } else {
            out.push(c);
        }
    }
    out
}

fn source_text(source: &Source) -> String {
    match source {
        Source::Code { package } => format!("code {package}"),
        Source::File { layer, path } => match layer {
            Layer::Builtin => path.clone(),
            Layer::Global => format!("global {path}"),
            Layer::Project { trusted: true } => format!("project {path}"),
            Layer::Project { trusted: false } => format!("untrusted project {path}"),
        },
        Source::Process { server } => format!("mcp server {server}"),
    }
}

fn source_list(sources: &[Source]) -> String {
    sources
        .iter()
        .map(|source| one_line(&source_text(source)))
        .collect::<Vec<_>>()
        .join(", ")
}

fn utc_timestamp(started_at_ms: u64) -> String {
    let total_secs = started_at_ms / 1000;
    let secs_of_day = total_secs % 86_400;
    let days = total_secs / 86_400;
    let hour = secs_of_day / 3600;
    let minute = (secs_of_day % 3600) / 60;
    let second = secs_of_day % 60;

    let z = days + 719_468;
    let era = z / 146_097;
    let doe = z % 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let mut year = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = doy - (153 * mp + 2) / 5 + 1;
    let month = if mp < 10 { mp + 3 } else { mp - 9 };
    if month <= 2 {
        year += 1;
    }
    format!("{year:04}-{month:02}-{day:02}T{hour:02}:{minute:02}:{second:02}Z")
}

/// 增量丢了以后补全正文的打印机（`11-cli.md#human-lines`）：非 `--json` 的 `Feed` 用它。
pub struct HumanPrinter {
    /// 已经经 `ModelDelta` 显示出来的文字。
    shown: String,
}

#[allow(
    clippy::new_without_default,
    reason = "构造器只有 new 一个，不给别的入口"
)]
impl HumanPrinter {
    /// 还没显示过文字。
    pub fn new() -> HumanPrinter {
        HumanPrinter {
            shown: String::new(),
        }
    }

    /// 打印一条更新：返回要写的文字；这条更新不用打印时返回 `None`。
    pub fn print(&mut self, update: &Update) -> Option<String> {
        match update {
            Update::Progress {
                progress: Progress::ModelDelta { text, thinking },
            } if !*thinking => {
                if text.is_empty() {
                    return None;
                }
                self.shown.push_str(text);
                Some(human_text(text))
            }
            Update::Event { event } => match &event.body {
                EventBody::AssistantMessage { content, .. } => {
                    Some(self.assistant_message(content))
                }
                _ => human(update),
            },
            Update::Settled { .. } => {
                self.shown.clear();
                None
            }
            _ => human(update),
        }
    }

    /// 一条 `AssistantMessage`：补全完整文字，再打换行和 `[tool` 行；处理完清空前缀。
    fn assistant_message(&mut self, content: &[Block]) -> String {
        let full: String = content
            .iter()
            .filter_map(|block| match block {
                Block::Text { text } => Some(text.as_str()),
                _ => None,
            })
            .collect();
        let mut out = String::new();
        if full.starts_with(self.shown.as_str()) {
            out.push_str(&human_text(&full[self.shown.len()..]));
            if content
                .iter()
                .any(|block| matches!(block, Block::Text { .. }))
            {
                out.push('\n');
            }
            out.push_str(&tool_lines(content));
        } else {
            out.push_str("\n[full text]\n");
            out.push_str(&human_text(&full));
            out.push('\n');
            out.push_str(&tool_lines(content));
        }
        self.shown.clear();
        out
    }
}
