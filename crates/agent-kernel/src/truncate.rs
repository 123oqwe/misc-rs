//! 截断（3.9）：纯函数，截断方式是封闭集合。由运行时的 ingest.rs 在落盘前调用；decide、evolve 不读内容。

use crate::prelude::*;

/// 截断的上限（3.9）：行数和字节数，哪个先到按哪个截。上限可配。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct TruncateLimits {
    /// 最多留几行。
    pub max_lines: u32,
    /// 最多留几个字节。
    pub max_bytes: u64,
}

/// 截断方式（3.9）：封闭集合。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum TruncateMode {
    /// 留头留尾，中间放一句固定的说明（3.9）。
    HeadTail,
}

/// 截断的结果。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Truncated {
    /// 截断后的文字；没截就是原文。
    pub text: String,
    /// 是否截过；截过时运行时把全文存成内容块，日志里放“截断后的文字 + 指向全文的 Ref”。
    pub truncated: bool,
}

/// 按上限和方式截断一段文字（3.9）。
pub fn truncate(text: &str, limits: &TruncateLimits, mode: TruncateMode) -> Truncated {
    match mode {
        TruncateMode::HeadTail => truncate_head_tail(text, limits),
    }
}

fn truncate_head_tail(text: &str, limits: &TruncateLimits) -> Truncated {
    let max_lines = usize::try_from(limits.max_lines).unwrap_or(usize::MAX);
    let max_bytes = usize::try_from(limits.max_bytes).unwrap_or(usize::MAX);
    let total_bytes = text.len();
    let total_lines = text.split_inclusive('\n').count();
    if total_lines <= max_lines && total_bytes <= max_bytes {
        return Truncated {
            text: String::from(text),
            truncated: false,
        };
    }
    let head_lines = max_lines / 2;
    let tail_lines = max_lines - head_lines;
    let head_bytes = max_bytes / 2;
    let tail_bytes = max_bytes - head_bytes;

    let mut head = String::new();
    let mut head_taken: usize = 0;
    let mut head_bytes_used: usize = 0;
    for line in text.split_inclusive('\n') {
        if head_taken >= head_lines || head_bytes_used + line.len() > head_bytes {
            break;
        }
        head.push_str(line);
        head_taken += 1;
        head_bytes_used += line.len();
    }
    let mut used: usize = head_taken;
    if head_taken == 0 && head_lines > 0 {
        let first = text.split_inclusive('\n').next().unwrap_or("");
        let mut limit = if head_bytes < first.len() {
            head_bytes
        } else {
            first.len()
        };
        while limit > 0 && !first.is_char_boundary(limit) {
            limit -= 1;
        }
        head.push_str(first.get(..limit).unwrap_or(""));
        used = 1;
    }

    let mut tail_parts: Vec<&str> = Vec::new();
    let mut tail_bytes_used: usize = 0;
    let mut tail_taken: usize = 0;
    for line in text.split_inclusive('\n').rev() {
        if tail_taken >= tail_lines
            || used + tail_taken >= total_lines
            || tail_bytes_used + line.len() > tail_bytes
        {
            break;
        }
        tail_parts.push(line);
        tail_taken += 1;
        tail_bytes_used += line.len();
    }
    let mut tail = String::new();
    if tail_taken > 0 {
        for part in tail_parts.iter().rev() {
            tail.push_str(part);
        }
    } else if tail_lines > 0 {
        let last = text.split_inclusive('\n').next_back().unwrap_or("");
        let mut start = last.len().saturating_sub(tail_bytes);
        while start < last.len() && !last.is_char_boundary(start) {
            start += 1;
        }
        tail.push_str(last.get(start..).unwrap_or(""));
    }

    let omitted = total_bytes - head.len() - tail.len();
    let marker = format!("[output truncated: {omitted} of {total_bytes} bytes omitted]");
    let mut out = String::new();
    out.push_str(&head);
    if !head.is_empty() && !head.ends_with('\n') {
        out.push('\n');
    }
    out.push_str(&marker);
    if !tail.is_empty() {
        out.push('\n');
    }
    out.push_str(&tail);
    Truncated {
        text: out,
        truncated: true,
    }
}
