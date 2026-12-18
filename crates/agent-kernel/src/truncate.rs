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

/// 按上限和方式截断一段文字（3.9）。桩：原文照抄，`truncated = false`。
pub fn truncate(text: &str, limits: &TruncateLimits, mode: TruncateMode) -> Truncated {
    let _ = (limits, mode);
    Truncated {
        text: String::from(text),
        truncated: false,
    }
}
