//! MCP 服务表（5.2、第 8 节、G13）：本地进程，只从可信层读（5.3 规矩 6：要启动的进程）。

use serde::{Deserialize, Serialize};

/// 一个本地 MCP 服务（第 8 节）：通过 `Env` 起进程，只做 stdio、只做工具（D4、G13）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct McpServer {
    /// 要起的程序。
    pub command: String,
    /// 参数。
    #[serde(default)]
    pub args: Vec<String>,
    /// 白名单之外要传给服务的环境变量名，逐个写明（第 8 节、G11）。
    #[serde(default)]
    pub env: Vec<String>,
}
