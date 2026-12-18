//! 起 MCP 服务、两代握手、列工具、关服务（第 8 节 D4、G13）。帧和连接用 `frame.rs`；工具（`McpTool`）在 `tool.rs`，
//! 本文件不造工具，只交出 `Server`。

use std::sync::Arc;

use agent_runtime::{Env, ExtError, Json, Table};

use super::frame::{Connection, Generation};
use crate::config::mcp::McpServer;

/// 探测 `server/discover` 等回答的最长时间（毫秒）：过了按旧一代处理（D4）。
pub const PROBE_TIMEOUT_MS: u64 = 3_000;

/// 一个服务从起进程到列完工具的总时限（毫秒），探测和退回都算在里面（D4）。
pub const HANDSHAKE_TIMEOUT_MS: u64 = 10_000;

/// 关服务时关了 stdin 以后等进程自己退出的最长时间（毫秒），过了就取消（Env 整组杀，D4、D5）。
pub const SHUTDOWN_WAIT_MS: u64 = 2_000;

/// `tools/list` 最多翻这么多页，再多算失败。
pub const MAX_LIST_PAGES: usize = 1_000;

/// `[ext.mcp] call_timeout_ms` 没写时的值（毫秒）。
pub const DEFAULT_CALL_TIMEOUT_MS: u64 = 300_000;

/// 退回旧一代时 `initialize` 请求里写的版本号。
pub const LEGACY_VERSION: &str = "2025-11-25";

/// 旧一代握手接受的、服务在 `initialize` 回答里给的 `protocolVersion`。
pub const LEGACY_ACCEPTED: [&str; 4] = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];

/// 新规范（2026-07-28）自己定义的错误码（D4）：探测回的是这几个，说明对方是新一代，不退回，按握手失败处理。
/// `-32020` HeaderMismatch、`-32021` MissingRequiredClientCapability、`-32022` UnsupportedProtocolVersion。
pub const MODERN_ERROR_CODES: [i64; 3] = [-32_020, -32_021, -32_022];

/// `tools/list` 交来的一个工具（D4），名字已经查过（格式对、同一个服务里不重名）。`tool.rs` 的 `McpTool::new` 用它。
#[derive(Debug, Clone, PartialEq)]
pub struct ToolDef {
    /// 服务自己的工具名（不带 `<服务名>__` 前缀）。
    pub name: String,
    /// `tools/list` 里这一项的原样 JSON 对象；`description`、`inputSchema`、`annotations` 由 `McpTool` 从这里取。
    pub raw: Json,
}

/// 一个握手完、列完工具的服务（D4）。`tool::assembly` 把它包进 `Arc` 交给它的每个 `McpTool`；最后一个 `Arc` 丢掉时
/// `process` 跟着丢掉，服务就关掉了。
pub struct Server {
    /// 服务名（`[mcp.<名字>]` 的名字）。
    pub name: String,
    /// 握手定下的一代。
    pub generation: Generation,
    /// 和它的连接。
    pub conn: Arc<Connection>,
    /// `tools/list` 交来的工具，按出现的顺序（跨页接起来）。
    pub tools: Vec<ToolDef>,
    /// 服务的进程，由 `start` 造；丢掉它就关服务。`None` 表示这条连接后面没有进程（测试直接用内存通道造连接时）。
    pub process: Option<Process>,
}

/// 一个 MCP 服务的进程（D4）：拿着这条连接（`Arc<Connection>`，关 stdin 用）、跑 `Env::exec` 的那个任务的句柄、
/// 这个进程自己的 `CancelSource`（它的 `token()` 就是交给 `exec` 的取消信号）。私有字段由本文件的卡定；
/// 只有 `start` 造它。
pub struct Process {}

impl Drop for Process {
    /// 关服务（D4）：先 `close_stdin()`；当前线程在 tokio 运行时里（`tokio::runtime::Handle::try_current()`
    /// 成功）就另起一个任务，最多等 exec 任务 `SHUTDOWN_WAIT_MS` 毫秒，到时还没结束就 `cancel()`；
    /// 不在运行时里就直接 `cancel()`。不阻塞、不 panic。
    fn drop(&mut self) {
        todo!()
    }
}

/// 读 `[ext.mcp] call_timeout_ms`（D4）：`config` 是 `AssembleCtx.config`。`config` 不是对象（含 `Null`）或没有这个键
/// → `DEFAULT_CALL_TIMEOUT_MS`；值是 ≥ 1 的整数 → 它；别的 → `ExtError`，`message` 是
/// `[ext.mcp] call_timeout_ms must be a positive integer`。对象里别的键不看。
pub fn call_timeout_ms(config: &Json) -> Result<u64, ExtError> {
    let _ = config;
    todo!()
}

/// 起表里的全部服务（D4）：按名字顺序给每个服务 `tokio::spawn` 一个任务跑 `start`，全部同时跑，再按名字顺序逐个等完。
/// 都成功 → 按名字顺序返回。有失败的 → 起来了的全部丢掉（随即关掉），返回名字最靠前的那个失败，
/// `ExtError` 的 `message` 是 `mcp server <服务名>: <start 给的原因>`。表是空的 → `Ok` 空清单，不起任何进程。
pub async fn start_all(
    servers: &Table<McpServer>,
    env: &Arc<dyn Env>,
) -> Result<Vec<Server>, ExtError> {
    let _ = (servers, env);
    todo!()
}

/// 起一个服务（D4）：`env.exec` 起进程（`ExecCommand::Program`，不经 shell）、接上 `Connection`、造 `Process`，
/// 再 `handshake`、`list_tools`，造 `Server`。从起进程到列完工具不超过 `HANDSHAKE_TIMEOUT_MS`。失败返回原因（不带
/// `mcp server <服务名>: ` 前缀，由 `start_all` 加）；这时 `Process` 随之丢掉，进程照常关掉。
pub async fn start(name: &str, server: &McpServer, env: &Arc<dyn Env>) -> Result<Server, String> {
    let _ = (name, server, env);
    todo!()
}

/// 握手（D4）：先发 `server/discover` 探测，按 `PROBE_TIMEOUT_MS` 内的回答定是新一代，还是退回旧一代的 `initialize`。
/// 返回定下的一代；失败返回原因。本身不设总时限（由 `start` 包在外面）。
pub async fn handshake(conn: &Connection) -> Result<Generation, String> {
    let _ = conn;
    todo!()
}

/// 列工具（D4）：`tools/list` 带游标翻页，最多 `MAX_LIST_PAGES` 页；新一代每页的 `params` 过 `with_meta`。
/// 查工具名的格式和重名，返回按出现顺序（跨页接起来）的工具；失败返回原因。
pub async fn list_tools(conn: &Connection, generation: Generation) -> Result<Vec<ToolDef>, String> {
    let _ = (conn, generation);
    todo!()
}
