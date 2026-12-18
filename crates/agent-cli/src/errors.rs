//! 报错（第 7 节、C4）：一次失败是 stderr 上的一行加一个退出码；三张报错表（配置、运行时的错误、命令被拒）的原文在这里。
//!
//! 纯函数：不打印、不读环境。打印由调用方拿到 `Failure` 以后调 `Failure::write`。每一行都以 `openagent: ` 开头，配置错误
//! 也一样（调用方按一个前缀就能筛出全部报错）；`06-registry-config.md` 的表是不带前缀的原文，前缀由这里加。

use std::io::Write;
use std::path::Path;

use agent_runtime::{Reject, RuntimeError, SessionId, Status};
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
        let _ = (line, exit);
        todo!()
    }

    /// 往 `err` 写一行 `openagent: <line>\n`；写失败不管，不 panic。
    pub fn write(&self, err: &mut dyn Write) {
        let _ = err;
        todo!()
    }
}

/// 配置错误（`ConfigError`）的那一行，退出码 1（`11-cli.md#errors-config` 的前三行）：`Io` 是
/// `config error: cannot read <path>: <message>`，`Parse` 是 `config error: <path>: <message>`，`UnknownTool` 是
/// `config error: permission profile '<profile>' names unknown tool '<tool>'`。
pub fn config(error: &ConfigError) -> Failure {
    let _ = error;
    todo!()
}

/// 运行时的错误（`RuntimeError`）的那一行（`11-cli.md#errors-runtime` 整张表），退出码是 `Exit::from_error(error)`。
/// `session_dir` 只用在 `Store(NotFound)` 那一行，写成 `agent_runtime::os::display_path(session_dir)`。
pub fn runtime(error: &RuntimeError, session_dir: &Path) -> Failure {
    let _ = (error, session_dir);
    todo!()
}

/// 命令被拒（`CallError::Rejected`）的那一行（`11-cli.md#errors-reject` 整张表）。被拒时什么都没落盘，退出码看会话现在的
/// 状态：`Exit::from_status(status)`。`id` 是会话编号。
pub fn reject(reject: &Reject, id: &SessionId, status: &Status) -> Failure {
    let _ = (reject, id, status);
    todo!()
}
