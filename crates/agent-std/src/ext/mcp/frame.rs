//! MCP 的 stdio 帧和连接（第 8 节 D4）：一行一条 JSON-RPC 消息；请求编号、等回答、分派服务发来的消息；新一代请求带的
//! `_meta`。本文件不起进程（起进程、关进程在 `handshake.rs`）：调用方把写给服务标准输入的发送端、服务输出的接收端
//! 交进来，所以测试直接拿内存通道当服务。

use tokio::sync::mpsc;

use agent_runtime::{Json, OutputReceiver};

/// 新一代协议的版本号（D4）：探测 `server/discover` 和新一代每个请求的 `_meta` 都写它。
pub const MODERN_VERSION: &str = "2026-07-28";

/// 服务发来的一行最多这么多字节（不含行尾的 `\n`）：切出来的一行比这长，或者切完之后缓冲里剩下的（还没见到 `\n`）
/// 比这长，连接断开。
pub const MAX_LINE_BYTES: usize = 16_777_216;

/// 一条连接用哪一代协议（D4）：由握手定（`handshake::handshake`），决定请求带不带 `_meta`。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Generation {
    /// 新一代（2026-07-28）：没有 `initialize`；每个请求的 `params` 里带 `_meta`（`with_meta`）。
    Modern,
    /// 旧一代（2025-11-25 及更早）：先 `initialize` 再用；请求不带 `_meta`。
    Legacy,
}

/// 新一代每个请求都带的 `_meta`（D4）：一个对象，正好三个键：
/// - `io.modelcontextprotocol/protocolVersion`：`MODERN_VERSION`；
/// - `io.modelcontextprotocol/clientInfo`：`{"name": "open-agent", "version": <agent-std 的 CARGO_PKG_VERSION>}`；
/// - `io.modelcontextprotocol/clientCapabilities`：`{}`（不声明 roots、sampling、elicitation，G13）。
pub fn meta() -> Json {
    todo!()
}

/// 按这一代给请求的 `params` 加 `_meta`（D4）：`Modern` 在 `params` 这个 JSON 对象里加键 `_meta`，值是 `meta()`，
/// 原有的键不动；`Legacy` 原样返回。调用方给的 `params` 一律是对象。
pub fn with_meta(generation: Generation, params: Json) -> Json {
    let _ = (generation, params);
    todo!()
}

/// 服务对一个请求的回答（D4）。
#[derive(Debug, Clone, PartialEq)]
pub enum Response {
    /// 回答里没有 `error` 键：`result` 的值原样（没有 `result` 键是 `Json::Null`）。
    Result(Json),
    /// 回答里有 `error` 键。
    Error {
        /// `error.code`；不是整数时是 0。
        code: i64,
        /// `error.message`；不是字符串时是空串。
        message: String,
    },
}

/// 连接断开了（D4）：之后发请求、发通知都返回它；断开时还在等回答的请求也都收到它。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Closed {
    /// 第一次断开时的原因，之后不变：`server exited`、`stdin closed`、
    /// `invalid message from server: <serde_json 错误>`、`message from server is larger than 16777216 bytes` 之一。
    pub reason: String,
}

/// 和一个服务的连接（D4）：写请求和通知，读回答。方法都只要 `&self`，几个任务可以同时用；放进 `Arc` 共用。
/// 私有字段由本文件的卡定。
pub struct Connection {}

impl Connection {
    /// 接上一个服务：`stdin` 是写给服务标准输入的发送端（一条消息一次 `send`），`out` 是服务输出的接收端。
    /// 立刻 `tokio::spawn` 一个读任务（切行、解析、分派），所以要在 tokio 运行时里调。写端只放在连接里这一处，
    /// 读任务回服务发来的请求时也从这里取；断开时丢掉它，服务就读到文件结束。断开以后读任务照样收输出、丢掉，
    /// 直到 `out` 收完（免得服务写满管道卡住、退不了）。
    pub fn new(stdin: mpsc::Sender<Vec<u8>>, out: OutputReceiver) -> Connection {
        let _ = (stdin, out);
        todo!()
    }

    /// 发一个请求（D4）：先分配编号（每条连接从 1 起，每个请求加 1）并登记等回答，再写一行
    /// `{"jsonrpc":"2.0","id":<编号>,"method":<method>,"params":<params>}`。`params` 原样
    /// （要带 `_meta` 的，调用方先过 `with_meta`）。
    /// 已经断开，或者写的时候发现断开：`Err(Closed)`。
    pub async fn send_request(&self, method: &str, params: Json) -> Result<PendingRequest, Closed> {
        let _ = (method, params);
        todo!()
    }

    /// 发一个通知（D4）：写一行 `{"jsonrpc":"2.0","method":<method>,"params":<params>}`；`params` 是 `None` 时
    /// 没有 `params` 这个键。
    /// 已经断开，或者写的时候发现断开：`Err(Closed)`。
    pub async fn notify(&self, method: &str, params: Option<Json>) -> Result<(), Closed> {
        let _ = (method, params);
        todo!()
    }

    /// 断开了没有：断开了给第一次断开时的原因，没断开是 `None`。不等。
    pub fn closed(&self) -> Option<Closed> {
        todo!()
    }

    /// 关 stdin（D4 关服务的第一步，`handshake.rs` 关服务时调）：丢掉写端，服务读到文件结束；连接随即算断开，原因
    /// `stdin closed`（已经断开的不改原因）。调多次和调一次一样。
    pub fn close_stdin(&self) {
        todo!()
    }
}

/// 一个发出去、还在等回答的请求（D4）。丢掉它就不再等：之后才到的这个编号的回答丢掉。私有字段由本文件的卡定。
pub struct PendingRequest {
    /// 请求的编号（`notifications/cancelled` 的 `requestId` 写它）。
    pub id: u64,
}

impl PendingRequest {
    /// 等回答（D4）：收到这个编号的回答就是 `Ok(Response)`；连接先断开就是 `Err(Closed)`。本身不设时限，时限由调用方
    /// 包在外面（探测 3 秒、整个握手 10 秒、`call_timeout_ms`）。
    pub async fn response(self) -> Result<Response, Closed> {
        let _ = self;
        todo!()
    }
}
