//! 报错（第 7 节、C4）：一次失败是 stderr 上的一行加一个退出码；三张报错表（配置、运行时的错误、命令被拒）的原文在这里。
//!
//! 纯函数：不打印、不读环境。打印由调用方拿到 `Failure` 以后调 `Failure::write`。每一行都以 `openagent: ` 开头，配置错误
//! 也一样（调用方按一个前缀就能筛出全部报错）；`06-registry-config.md` 的表是不带前缀的原文，前缀由这里加。

use std::io::Write;
use std::path::Path;

use agent_runtime::{EnvError, Reject, RuntimeError, SessionId, Status, StoreError};
use agent_std::config::ConfigError;

use crate::exit::Exit;

/// 一次失败（第 7 节）：stderr 上那一行和退出码。用 `Failure::new` 造。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Failure {
    /// 那一行的原文：不带 `openagent: ` 前缀、不带换行，控制字符已经转义（`crate::one_line`）。
    pub line: String,
    /// 退出码。
    pub exit: Exit,
}

impl Failure {
    /// 造一个失败：`line` 过一遍 `crate::one_line`（保证是一行）再放进去，不加前缀。
    pub fn new(line: impl Into<String>, exit: Exit) -> Failure {
        Failure {
            line: crate::one_line(&line.into()),
            exit,
        }
    }

    /// 往 `err` 写一行 `openagent: <line>\n`；写失败不管，不 panic。
    pub fn write(&self, err: &mut dyn Write) {
        let _ = writeln!(err, "openagent: {}", self.line);
    }
}

/// 配置错误（`ConfigError`）的那一行，退出码 1（`11-cli.md#errors-config` 的前三行）：`Io` 是
/// `config error: cannot read <path>: <message>`，`Parse` 是 `config error: <path>: <message>`，`UnknownTool` 是
/// `config error: permission profile '<profile>' names unknown tool '<tool>'`。
pub fn config(error: &ConfigError) -> Failure {
    let line = match error {
        ConfigError::Io { path, message } => {
            format!("config error: cannot read {path}: {message}")
        }
        ConfigError::Parse { path, message } => format!("config error: {path}: {message}"),
        ConfigError::UnknownTool { profile, tool } => {
            format!("config error: permission profile '{profile}' names unknown tool '{tool}'")
        }
    };
    Failure::new(line, Exit::Usage)
}

/// 运行时的错误（`RuntimeError`）的那一行（`11-cli.md#errors-runtime` 整张表），退出码是 `Exit::from_error(error)`。
/// `session_dir` 只用在 `Store(NotFound)` 那一行，写成 `agent_runtime::os::display_path(session_dir)`。
pub fn runtime(error: &RuntimeError, session_dir: &Path) -> Failure {
    let line = match error {
        RuntimeError::Store(StoreError::NotFound { id }) => format!(
            "session '{}' not found in {}",
            id.0,
            agent_runtime::os::display_path(session_dir)
        ),
        RuntimeError::Store(StoreError::Exists { id }) => {
            format!("session '{}' already exists", id.0)
        }
        RuntimeError::Store(StoreError::Locked { id }) => {
            format!("session '{}' is open in another process", id.0)
        }
        RuntimeError::Store(StoreError::Conflict { expected, actual }) => {
            format!("the session log changed underneath (expected seq {expected}, found {actual})")
        }
        RuntimeError::Store(StoreError::Corrupt { message }) => {
            format!("the session log is corrupt: {message}")
        }
        RuntimeError::Store(StoreError::UnsupportedLogVersion { v }) => format!(
            "the session log has version {v}, newer than this program supports; upgrade openagent"
        ),
        RuntimeError::Store(StoreError::BadSessionId { id }) => {
            format!("invalid session id '{id}'")
        }
        RuntimeError::Store(StoreError::BadBlobHash { hash }) => {
            format!("bad content hash '{hash}'")
        }
        RuntimeError::Store(StoreError::BlobTooLarge { limit }) => {
            format!("the content is larger than the limit of {limit} bytes")
        }
        RuntimeError::Store(StoreError::BlobQuota { limit }) => {
            format!("the session's stored content is over its limit of {limit} bytes")
        }
        RuntimeError::Store(StoreError::Io { message }) => format!("storage error: {message}"),
        RuntimeError::Env(EnvError::Unavailable { message }) => {
            format!("cannot set up the session environment: {message}")
        }
        RuntimeError::Env(other) => {
            format!("cannot set up the session environment: {other}")
        }
        RuntimeError::UnknownName { table, name } => {
            format!("unknown name '{name}' in table {table} (see openagent list {table})")
        }
        RuntimeError::Assemble { name, message } => {
            format!("extension {name} failed to start: {message}")
        }
        RuntimeError::Withheld { message } => format!("message withheld: {message}"),
        RuntimeError::Stopped { message } => format!("the session stopped: {message}"),
        RuntimeError::NotOpen { id } => format!("session '{}' is not open", id.0),
        RuntimeError::WrongRoot {
            session_root,
            cwd_root,
        } => format!(
            "the session was started in {session_root}; run openagent from that directory (current: {cwd_root})"
        ),
    };
    Failure::new(line, Exit::from_error(error))
}

/// 命令被拒（`CallError::Rejected`）的那一行（`11-cli.md#errors-reject` 整张表）。被拒时什么都没落盘，退出码看会话现在的
/// 状态：`Exit::from_status(status)`。`id` 是会话编号。
pub fn reject(reject: &Reject, id: &SessionId, status: &Status) -> Failure {
    let id = &id.0;
    let line = match reject {
        Reject::Ended => format!("session '{id}' has ended"),
        Reject::StaleApproval => {
            "that approval is stale; the session is no longer waiting at that seq".to_string()
        }
        Reject::BadDecisions => {
            "the approval does not cover exactly the calls that are waiting".to_string()
        }
        Reject::NotAwaitingApproval => format!("session '{id}' is not waiting for approval"),
        Reject::NothingToResume => format!("session '{id}' has nothing to continue"),
        Reject::NothingRunning => format!("nothing is running in session '{id}'"),
        Reject::AlreadyStopped => format!("session '{id}' is already stopping"),
        Reject::NeedBudget => {
            format!("the new limits must be higher than what session '{id}' has already used")
        }
        Reject::Stale => "the command is stale".to_string(),
        Reject::Unexpected => format!("session '{id}' did not expect this command"),
    };
    Failure::new(line, Exit::from_status(status))
}
