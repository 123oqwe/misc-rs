//! jsonl 日志的文件名、行的编码、扫描（STD3、D2、N12）：纯函数，不碰文件。
//!
//! 内容块 hash 的格式检查用 `agent_runtime::is_blob_hash`，本包不另写一份。

use std::path::{Path, PathBuf};

use agent_runtime::{Event, Seq, SessionId};

/// 扫描整个日志的结果（spec `08-std-store-env.md#jsonl-scan`）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LogScan {
    /// 全部事件，按文件里的顺序。
    pub events: Vec<Event>,
    /// 最后一条的 seq；没有事件是 0。
    pub last_seq: Seq,
    /// 完整的行一共占多少字节（结尾的半行不算）。
    pub valid_len: u64,
}

/// 会话的日志文件：`dir.join(format!("{}.jsonl", id.0))`。
pub fn log_file(dir: &Path, id: &SessionId) -> PathBuf {
    let _ = (dir, id);
    todo!()
}

/// 会话的锁文件：`dir.join(format!("{}.lock", id.0))`。
pub fn lock_file(dir: &Path, id: &SessionId) -> PathBuf {
    let _ = (dir, id);
    todo!()
}

/// 会话的内容块目录：`dir.join(format!("{}.blobs", id.0))`。
pub fn blob_dir(dir: &Path, id: &SessionId) -> PathBuf {
    let _ = (dir, id);
    todo!()
}

/// 一批事件编码成的一行：`serde_json::to_vec(&JsonlLine{v: LOG_VERSION, first, events})` 再接一个 `\n`；`first` 是这一批
/// 第一条的 seq。`LOG_VERSION` 是 `agent_runtime::LOG_VERSION`（运行时从内核重新导出的那一个；本包不直接依赖内核，不另写
/// 一个常量）。
pub fn encode_line(first: Seq, events: &[Event]) -> Vec<u8> {
    let _ = (first, events);
    todo!()
}

/// 扫描整个日志（spec `08-std-store-env.md#jsonl-scan`）：结尾的半行不解析、不算数；完整的行里第一处不合格（空行、解析失败、
/// 没有事件、`first` 或事件的 seq 不连续）返回 `Err(原文)`，原文见 spec。不查 `v`。
pub fn scan(bytes: &[u8]) -> Result<LogScan, String> {
    let _ = bytes;
    todo!()
}

/// `sha2::Sha256` 的结果写成 64 位小写十六进制（D1）。
pub fn sha256_hex(bytes: &[u8]) -> String {
    let _ = bytes;
    todo!()
}
