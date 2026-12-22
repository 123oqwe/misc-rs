//! 起 MCP 服务、两代握手、列工具、关服务（第 8 节 D4、G13）。帧和连接用 `frame.rs`；工具（`McpTool`）在 `tool.rs`，
//! 本文件不造工具，只交出 `Server`。

use std::sync::Arc;
use std::time::Duration;

use agent_runtime::{
    CancelSource, Env, EnvError, ExecCommand, ExecSpec, ExecStatus, ExtError, Json, OutputSink,
    Table,
};
use tokio::sync::mpsc;
use tokio::task::JoinHandle;

use super::frame::{with_meta, Connection, Generation, Response, MODERN_VERSION};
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

const EXITED: &str = "server exited during the handshake";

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
    /// 握手时跳过的工具名。
    pub skipped: Vec<String>,
}

/// 还没收完的 MCP 服务进程数。`Process` 从造出来到收尾做完都占一个。
#[derive(Clone, Debug)]
pub struct LiveServers {
    count: Arc<tokio::sync::watch::Sender<usize>>,
}

/// `LiveServers` 里占的一个名额：造出来时加一，丢掉时减一。
#[derive(Debug)]
pub struct LiveGuard {
    count: Arc<tokio::sync::watch::Sender<usize>>,
}

impl LiveServers {
    /// 新建：一个服务都没有在收尾。
    pub fn new() -> LiveServers {
        let (count, _receiver) = tokio::sync::watch::channel(0);
        LiveServers {
            count: Arc::new(count),
        }
    }

    /// 占一个：还没收完的服务数加一；`LiveGuard` 丢掉时减一。
    pub fn enter(&self) -> LiveGuard {
        self.count.send_modify(|count| *count += 1);
        LiveGuard {
            count: Arc::clone(&self.count),
        }
    }

    /// 数已经是 0 就立刻返回，否则等到 0 或者到 `limit`。
    pub async fn wait_empty(&self, limit: Duration) {
        let mut receiver = self.count.subscribe();
        if *receiver.borrow() == 0 {
            return;
        }
        let wait = async {
            loop {
                if receiver.changed().await.is_err() {
                    return;
                }
                if *receiver.borrow() == 0 {
                    return;
                }
            }
        };
        let _ = tokio::time::timeout(limit, wait).await;
    }
}

impl Default for LiveServers {
    fn default() -> LiveServers {
        LiveServers::new()
    }
}

impl Drop for LiveGuard {
    fn drop(&mut self) {
        self.count
            .send_modify(|count| *count = count.saturating_sub(1));
    }
}

/// 一个 MCP 服务的进程（D4）：拿着这条连接（`Arc<Connection>`，关 stdin 用）、跑 `Env::exec` 的那个任务的句柄、
/// 这个进程自己的 `CancelSource`（它的 `token()` 就是交给 `exec` 的取消信号）、还有收尾前占的名额。私有字段由本文件的卡定；
/// 只有 `start` 造它。
pub struct Process {
    conn: Arc<Connection>,
    exec: Option<JoinHandle<Result<ExecStatus, EnvError>>>,
    cancel: Option<CancelSource>,
    live: Option<LiveGuard>,
}

impl Drop for Process {
    /// 关服务（D4）：先 `close_stdin()`；当前线程在 tokio 运行时里（`tokio::runtime::Handle::try_current()`
    /// 成功）就另起一个任务，最多等 exec 任务 `SHUTDOWN_WAIT_MS` 毫秒，到时还没结束就 `cancel()`，
    /// 再等 exec 任务结束最多 `SHUTDOWN_WAIT_MS` 毫秒，然后放掉名额；不在运行时里就直接 `cancel()`。
    /// 不阻塞、不 panic。
    fn drop(&mut self) {
        self.conn.close_stdin();
        let Some(mut exec) = self.exec.take() else {
            return;
        };
        let cancel = self.cancel.take();
        let live = self.live.take();
        let wait = Duration::from_millis(SHUTDOWN_WAIT_MS);
        match tokio::runtime::Handle::try_current() {
            Ok(handle) => {
                handle.spawn(async move {
                    if tokio::time::timeout(wait, &mut exec).await.is_err() {
                        if let Some(cancel) = cancel {
                            cancel.cancel();
                        }
                        let _ = tokio::time::timeout(wait, exec).await;
                    }
                    drop(live);
                });
            }
            Err(_) => {
                if let Some(cancel) = cancel {
                    cancel.cancel();
                }
            }
        }
    }
}

impl Server {
    /// 在运行时里 await 关掉这个服务的进程（`11-cli.md#doctor-config` 第 3 步、D4 的关闭规矩）：关 stdin，最多等
    /// `SHUTDOWN_WAIT_MS` 毫秒等它自己退，到时间还没完就取消。没有进程时什么都不做。
    pub async fn close(mut self) {
        if let Some(process) = self.process.take() {
            process.close().await;
        }
    }
}

impl Process {
    /// await 关掉这个进程（D4）：关 stdin，最多等 `SHUTDOWN_WAIT_MS` 毫秒等 exec 任务结束，到时间还没完就取消，
    /// 再等 exec 任务结束最多 `SHUTDOWN_WAIT_MS` 毫秒。关闭中途 future 被丢掉时，`Drop` 还拿着 exec 句柄和取消源，
    /// 照原来的兜底接着关。
    pub async fn close(mut self) {
        self.conn.close_stdin();
        let limit = Duration::from_millis(SHUTDOWN_WAIT_MS);
        if let Some(exec) = self.exec.as_mut() {
            let timed_out = tokio::time::timeout(limit, &mut *exec).await.is_err();
            if timed_out {
                if let Some(cancel) = self.cancel.as_ref() {
                    cancel.cancel();
                }
                let _ = tokio::time::timeout(limit, &mut *exec).await;
            }
        }
        self.exec = None;
        self.cancel = None;
    }
}

fn invalid_call_timeout() -> ExtError {
    ExtError {
        message: "[ext.mcp] call_timeout_ms must be a positive integer".to_string(),
    }
}

/// 读 `[ext.mcp] call_timeout_ms`（D4）：`config` 是 `AssembleCtx.config`。`config` 不是对象（含 `Null`）或没有这个键
/// → `DEFAULT_CALL_TIMEOUT_MS`；值是 ≥ 1 的整数 → 它；别的 → `ExtError`，`message` 是
/// `[ext.mcp] call_timeout_ms must be a positive integer`。对象里别的键不看。
pub fn call_timeout_ms(config: &Json) -> Result<u64, ExtError> {
    let Some(obj) = config.as_object() else {
        return Ok(DEFAULT_CALL_TIMEOUT_MS);
    };
    let Some(value) = obj.get("call_timeout_ms") else {
        return Ok(DEFAULT_CALL_TIMEOUT_MS);
    };
    match value.as_u64() {
        Some(ms) if ms >= 1 => Ok(ms),
        _ => Err(invalid_call_timeout()),
    }
}

/// 起表里的全部服务（D4）：按名字顺序给每个服务 `tokio::spawn` 一个任务跑 `start`，全部同时跑，再按名字顺序逐个等完。
/// 都成功 → 按名字顺序返回。有失败的 → 起来了的全部丢掉（随即关掉），返回名字最靠前的那个失败，
/// `ExtError` 的 `message` 是 `mcp server <服务名>: <start 给的原因>`。表是空的 → `Ok` 空清单，不起任何进程。
pub async fn start_all(
    servers: &Table<McpServer>,
    env: &Arc<dyn Env>,
    live: &LiveServers,
) -> Result<Vec<Server>, ExtError> {
    let names = servers.names();
    if names.is_empty() {
        return Ok(Vec::new());
    }
    let mut tasks = Vec::with_capacity(names.len());
    for name in names {
        let Some(server) = servers.get(&name).cloned() else {
            continue;
        };
        let env = Arc::clone(env);
        let task_name = name.clone();
        let task_live = live.clone();
        let handle =
            tokio::spawn(async move { start(&task_name, &server, &env, &task_live).await });
        tasks.push((name, handle));
    }
    let mut started = Vec::new();
    let mut failure: Option<ExtError> = None;
    for (name, handle) in tasks {
        match handle.await {
            Ok(Ok(server)) => started.push(server),
            Ok(Err(reason)) => {
                if failure.is_none() {
                    failure = Some(ExtError {
                        message: format!("mcp server {name}: {reason}"),
                    });
                }
            }
            Err(error) => {
                if failure.is_none() {
                    failure = Some(ExtError {
                        message: format!("mcp server {name}: {error}"),
                    });
                }
            }
        }
    }
    match failure {
        Some(error) => {
            drop(started);
            Err(error)
        }
        None => Ok(started),
    }
}

/// 起一个服务（D4）：`env.exec` 起进程（`ExecCommand::Program`，不经 shell）、接上 `Connection`、造 `Process`，
/// 再 `handshake`、`list_tools`，造 `Server`。从起进程到列完工具不超过 `HANDSHAKE_TIMEOUT_MS`。失败返回原因（不带
/// `mcp server <服务名>: ` 前缀，由 `start_all` 加）；这时 `Process` 随之丢掉，进程照常关掉。
pub async fn start(
    name: &str,
    server: &McpServer,
    env: &Arc<dyn Env>,
    live: &LiveServers,
) -> Result<Server, String> {
    let began = tokio::time::Instant::now();
    let total = Duration::from_millis(HANDSHAKE_TIMEOUT_MS);
    let (tx, rx) = mpsc::channel::<Vec<u8>>(64);
    let (sink, out) = OutputSink::channel(64);
    let cancel = CancelSource::new();
    let token = cancel.token();
    let spec = ExecSpec {
        command: ExecCommand::Program {
            program: server.command.clone(),
            args: server.args.clone(),
        },
        cwd: None,
        pass_env: server.env.clone(),
        timeout_ms: None,
        stdin: Some(rx),
    };
    let live_guard = live.enter();
    let exec_env = Arc::clone(env);
    let exec = tokio::spawn(async move { exec_env.exec(spec, sink, token).await });
    let conn = Arc::new(Connection::new(tx, out));
    let mut process = Process {
        conn: Arc::clone(&conn),
        exec: Some(exec),
        cancel: Some(cancel),
        live: Some(live_guard),
    };
    let work = async {
        let generation = handshake(&conn).await?;
        let (tools, skipped) = list_tools(&conn, generation, name).await?;
        Ok::<(Generation, Vec<ToolDef>, Vec<String>), String>((generation, tools, skipped))
    };
    let outcome = tokio::time::timeout(total, work).await;
    match outcome {
        Ok(Ok((generation, tools, skipped))) => Ok(Server {
            name: name.to_string(),
            generation,
            conn,
            tools,
            process: Some(process),
            skipped,
        }),
        Ok(Err(reason)) => {
            if reason == EXITED {
                let remaining = total.saturating_sub(began.elapsed());
                let completed = match process.exec.as_mut() {
                    Some(handle) => tokio::time::timeout(remaining, &mut *handle).await.ok(),
                    None => None,
                };
                if let Some(result) = completed {
                    process.exec = None;
                    if let Ok(Err(error)) = result {
                        return Err(format!("failed to start: {error:?}"));
                    }
                }
            }
            Err(reason)
        }
        Err(_) => Err(format!(
            "handshake timed out after {HANDSHAKE_TIMEOUT_MS} ms"
        )),
    }
}

fn supported_versions(result: &Json) -> Vec<String> {
    result
        .get("supportedVersions")
        .and_then(Json::as_array)
        .map(|items| {
            items
                .iter()
                .filter_map(|item| item.as_str().map(str::to_string))
                .collect::<Vec<String>>()
        })
        .unwrap_or_default()
}

/// 握手（D4）：先发 `server/discover` 探测，按 `PROBE_TIMEOUT_MS` 内的回答定是新一代，还是退回旧一代的 `initialize`。
/// 返回定下的一代；失败返回原因。本身不设总时限（由 `start` 包在外面）。
pub async fn handshake(conn: &Connection) -> Result<Generation, String> {
    let pending = conn
        .send_request(
            "server/discover",
            with_meta(Generation::Modern, serde_json::json!({})),
        )
        .await
        .map_err(|_| EXITED.to_string())?;
    let probe =
        tokio::time::timeout(Duration::from_millis(PROBE_TIMEOUT_MS), pending.response()).await;
    match probe {
        Ok(Ok(Response::Result(result))) => {
            let versions = supported_versions(&result);
            if versions.iter().any(|version| version == MODERN_VERSION) {
                return Ok(Generation::Modern);
            }
            return Err(format!(
                "no common protocol version (server supports: {})",
                versions.join(", ")
            ));
        }
        Ok(Ok(Response::Error { code, message })) => {
            if MODERN_ERROR_CODES.contains(&code) {
                return Err(format!(
                    "server/discover failed: mcp error {code}: {message}"
                ));
            }
        }
        Ok(Err(_)) => return Err(EXITED.to_string()),
        Err(_) => {}
    }
    legacy_handshake(conn).await
}

async fn legacy_handshake(conn: &Connection) -> Result<Generation, String> {
    let params = serde_json::json!({
        "protocolVersion": LEGACY_VERSION,
        "capabilities": {},
        "clientInfo": {
            "name": "open-agent",
            "version": env!("CARGO_PKG_VERSION"),
        },
    });
    let pending = conn
        .send_request("initialize", params)
        .await
        .map_err(|_| EXITED.to_string())?;
    match pending.response().await {
        Ok(Response::Result(result)) => {
            let version = result.get("protocolVersion");
            let accepted = version
                .and_then(Json::as_str)
                .is_some_and(|text| LEGACY_ACCEPTED.contains(&text));
            if !accepted {
                let shown = match version {
                    Some(Json::String(text)) => text.clone(),
                    Some(other) => {
                        serde_json::to_string(other).unwrap_or_else(|_| "null".to_string())
                    }
                    None => "null".to_string(),
                };
                return Err(format!("unsupported protocol version {shown}"));
            }
            conn.notify("notifications/initialized", None)
                .await
                .map_err(|_| EXITED.to_string())?;
            Ok(Generation::Legacy)
        }
        Ok(Response::Error { code, message }) => {
            Err(format!("initialize failed: mcp error {code}: {message}"))
        }
        Err(_) => Err(EXITED.to_string()),
    }
}

fn valid_tool_name(server: &str, tool: &str) -> bool {
    if tool.is_empty() {
        return false;
    }
    let full = format!("{server}__{tool}");
    full.len() <= 64
        && full
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
}

fn result_type_display(value: &Json) -> String {
    match value {
        Json::String(text) => text.clone(),
        other => serde_json::to_string(other).unwrap_or_else(|_| "null".to_string()),
    }
}

/// 列工具（D4）：`tools/list` 带游标翻页，最多 `MAX_LIST_PAGES` 页；新一代每页的 `params` 过 `with_meta`。
/// 查工具名的格式和重名，返回按出现顺序（跨页接起来）的工具；失败返回原因。
pub async fn list_tools(
    conn: &Connection,
    generation: Generation,
    server: &str,
) -> Result<(Vec<ToolDef>, Vec<String>), String> {
    let mut tools: Vec<ToolDef> = Vec::new();
    let mut skipped: Vec<String> = Vec::new();
    let mut cursor: Option<String> = None;
    let mut pages = 0usize;
    loop {
        let base = match &cursor {
            Some(next) => serde_json::json!({"cursor": next}),
            None => serde_json::json!({}),
        };
        let params = with_meta(generation, base);
        let pending = conn
            .send_request("tools/list", params)
            .await
            .map_err(|_| EXITED.to_string())?;
        let result = match pending.response().await {
            Ok(Response::Result(result)) => result,
            Ok(Response::Error { code, message }) => {
                return Err(format!("tools/list failed: mcp error {code}: {message}"));
            }
            Err(_) => return Err(EXITED.to_string()),
        };
        pages += 1;
        if generation == Generation::Modern {
            if let Some(result_type) = result.get("resultType") {
                if result_type.as_str() != Some("complete") {
                    return Err(format!(
                        "unexpected resultType {} in tools/list",
                        result_type_display(result_type)
                    ));
                }
            }
        }
        let items = match result.get("tools").and_then(Json::as_array) {
            Some(items) => items,
            None => return Err("tools/list returned no tools array".to_string()),
        };
        for item in items {
            let name = match item.get("name").and_then(Json::as_str) {
                Some(name) => name,
                None => return Err("tools/list returned a tool without a name".to_string()),
            };
            if !valid_tool_name(server, name) {
                skipped.push(format!(
                    "skipped tool {name}: the name is not valid for model providers"
                ));
                continue;
            }
            if tools.iter().any(|tool| tool.name.as_str() == name) {
                return Err(format!("duplicate tool name {name}"));
            }
            tools.push(ToolDef {
                name: name.to_string(),
                raw: item.clone(),
            });
        }
        let next = result
            .get("nextCursor")
            .and_then(Json::as_str)
            .filter(|next| !next.is_empty());
        match next {
            Some(next) => {
                if pages >= MAX_LIST_PAGES {
                    return Err(format!(
                        "tools/list returned more than {MAX_LIST_PAGES} pages"
                    ));
                }
                cursor = Some(next.to_string());
            }
            None => break,
        }
    }
    Ok((tools, skipped))
}
