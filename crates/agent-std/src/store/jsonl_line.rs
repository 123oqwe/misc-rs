//! jsonl 日志的文件名、行的编码、扫描（STD3、D2、N12）：纯函数，不碰文件。
//!
//! 内容块 hash 的格式检查用 `agent_runtime::is_blob_hash`，本包不另写一份。

use std::fmt::Write as _;
use std::path::{Path, PathBuf};

use agent_runtime::{Event, Seq, SessionId, LOG_VERSION};
use sha2::{Digest, Sha256};

use super::jsonl::JsonlLine;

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
    dir.join(format!("{}.jsonl", id.0))
}

/// 会话的锁文件：`dir.join(format!("{}.lock", id.0))`。
pub fn lock_file(dir: &Path, id: &SessionId) -> PathBuf {
    dir.join(format!("{}.lock", id.0))
}

/// 会话的内容块目录：`dir.join(format!("{}.blobs", id.0))`。
pub fn blob_dir(dir: &Path, id: &SessionId) -> PathBuf {
    dir.join(format!("{}.blobs", id.0))
}

/// 一批事件编码成的一行：`serde_json::to_vec(&JsonlLine{v: LOG_VERSION, first, events})` 再接一个 `\n`；`first` 是这一批
/// 第一条的 seq。`LOG_VERSION` 是 `agent_runtime::LOG_VERSION`（运行时从内核重新导出的那一个；本包不直接依赖内核，不另写
/// 一个常量）。
pub fn encode_line(first: Seq, events: &[Event]) -> Vec<u8> {
    let line = JsonlLine {
        v: LOG_VERSION,
        first,
        events: events.to_vec(),
    };
    let mut bytes = serde_json::to_vec(&line).expect("serialize jsonl line");
    bytes.push(b'\n');
    bytes
}

/// 扫描整个日志（spec `08-std-store-env.md#jsonl-scan`）：结尾的半行不解析、不算数；完整的行里第一处不合格（空行、解析失败、
/// 没有事件、`first` 或事件的 seq 不连续）返回 `Err(原文)`，原文见 spec。不查 `v`。
pub fn scan(bytes: &[u8]) -> Result<LogScan, String> {
    let valid_len = bytes
        .iter()
        .rposition(|&byte| byte == b'\n')
        .map_or(0, |last| last + 1);
    let mut events = Vec::new();
    let mut want: Seq = 1;
    if valid_len > 0 {
        let complete = &bytes[..valid_len - 1];
        for (index, line) in complete.split(|&byte| byte == b'\n').enumerate() {
            let n = index + 1;
            if line.is_empty() {
                return Err(format!("line {n} is empty"));
            }
            let parsed: JsonlLine = serde_json::from_slice(line)
                .map_err(|err| format!("line {n} is not a valid log line: {err}"))?;
            if parsed.events.is_empty() {
                return Err(format!("line {n} has no events"));
            }
            if parsed.first != want {
                return Err(format!(
                    "line {n}: expected first = {want}, found {}",
                    parsed.first
                ));
            }
            for (i, event) in parsed.events.iter().enumerate() {
                let expected = parsed.first + i as Seq;
                if event.seq != expected {
                    return Err(format!(
                        "line {n}: event {i} has seq {}, expected {expected}",
                        event.seq
                    ));
                }
            }
            want = parsed.first + parsed.events.len() as Seq;
            events.extend(parsed.events);
        }
    }
    let last_seq = events.last().map_or(0, |event| event.seq);
    Ok(LogScan {
        events,
        last_seq,
        valid_len: valid_len as u64,
    })
}

/// `sha2::Sha256` 的结果写成 64 位小写十六进制（D1）。
pub fn sha256_hex(bytes: &[u8]) -> String {
    let digest = Sha256::digest(bytes);
    let mut hex = String::with_capacity(64);
    for byte in digest {
        let _ = write!(hex, "{byte:02x}");
    }
    hex
}
