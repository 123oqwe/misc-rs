//! MCP 的 stdio 帧和连接（第 8 节 D4）：一行一条 JSON-RPC 消息；请求编号、等回答、分派服务发来的消息；新一代请求带的
//! `_meta`。本文件不起进程（起进程、关进程在 `handshake.rs`）：调用方把写给服务标准输入的发送端、服务输出的接收端
//! 交进来，所以测试直接拿内存通道当服务。

use std::collections::HashMap;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, PoisonError};

use tokio::sync::{mpsc, oneshot};

use agent_runtime::{Json, OutputReceiver, OutputStream};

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
    serde_json::json!({
        "io.modelcontextprotocol/protocolVersion": MODERN_VERSION,
        "io.modelcontextprotocol/clientInfo": {
            "name": "open-agent",
            "version": env!("CARGO_PKG_VERSION"),
        },
        "io.modelcontextprotocol/clientCapabilities": {},
    })
}

/// 按这一代给请求的 `params` 加 `_meta`（D4）：`Modern` 在 `params` 这个 JSON 对象里加键 `_meta`，值是 `meta()`，
/// 原有的键不动；`Legacy` 原样返回。调用方给的 `params` 一律是对象。
pub fn with_meta(generation: Generation, params: Json) -> Json {
    match generation {
        Generation::Modern => match params {
            Json::Object(mut map) => {
                map.insert("_meta".to_string(), meta());
                Json::Object(map)
            }
            other => other,
        },
        Generation::Legacy => params,
    }
}

/// 服务对一个请求的回答（D4）。
#[derive(Debug, Clone, PartialEq)]
pub enum Response {
    /// 回答里没有 `error` 键：`result` 的值原样。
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

struct State {
    closed: Option<Closed>,
    pending: HashMap<u64, oneshot::Sender<Result<Response, Closed>>>,
    write: Option<mpsc::Sender<Vec<u8>>>,
}

struct Inner {
    state: Mutex<State>,
    next_id: AtomicU64,
}

fn lock(state: &Mutex<State>) -> std::sync::MutexGuard<'_, State> {
    state.lock().unwrap_or_else(PoisonError::into_inner)
}

fn closed_err(reason: &str) -> Closed {
    Closed {
        reason: reason.to_string(),
    }
}

impl Inner {
    fn closed(&self) -> Option<Closed> {
        lock(&self.state).closed.clone()
    }

    fn close(&self, reason: impl Into<String>) {
        let mut st = lock(&self.state);
        st.write = None;
        let closed = if let Some(existing) = &st.closed {
            existing.clone()
        } else {
            let c = Closed {
                reason: reason.into(),
            };
            st.closed = Some(c.clone());
            c
        };
        let pending = std::mem::take(&mut st.pending);
        drop(st);
        for (_, tx) in pending {
            let _ = tx.send(Err(closed.clone()));
        }
    }

    fn outgoing(&self, value: &Json) -> Result<(mpsc::Sender<Vec<u8>>, Vec<u8>), Closed> {
        let mut bytes = match serde_json::to_vec(value) {
            Ok(v) => v,
            Err(_) => {
                return Err(self.closed().unwrap_or_else(|| closed_err("server exited")));
            }
        };
        bytes.push(b'\n');
        let st = lock(&self.state);
        if let Some(c) = &st.closed {
            return Err(c.clone());
        }
        match &st.write {
            Some(tx) => Ok((tx.clone(), bytes)),
            None => Err(st
                .closed
                .clone()
                .unwrap_or_else(|| closed_err("server exited"))),
        }
    }

    async fn write_message(&self, value: &Json) -> Result<(), Closed> {
        let (tx, bytes) = self.outgoing(value)?;
        if tx.send(bytes).await.is_err() {
            self.close("server exited");
            return Err(self.closed().unwrap_or_else(|| closed_err("server exited")));
        }
        Ok(())
    }

    /// 不阻塞的写：队列满就放弃（返回 `Ok(())`），断开时记断开。
    fn try_write_message(&self, value: &Json) -> Result<(), Closed> {
        let (tx, bytes) = self.outgoing(value)?;
        match tx.try_send(bytes) {
            Ok(()) | Err(mpsc::error::TrySendError::Full(_)) => Ok(()),
            Err(mpsc::error::TrySendError::Closed(_)) => {
                self.close("server exited");
                Err(self.closed().unwrap_or_else(|| closed_err("server exited")))
            }
        }
    }

    fn dispatch(self: &Arc<Self>, value: Json) {
        let Some(obj) = value.as_object() else {
            return;
        };
        let id = obj.get("id");
        if !obj.contains_key("method") && id.is_some() {
            if obj.contains_key("result") == obj.contains_key("error") {
                return;
            }
            let Some(num) = id.and_then(Json::as_u64) else {
                return;
            };
            let tx = lock(&self.state).pending.remove(&num);
            if let Some(tx) = tx {
                let _ = tx.send(Ok(response_from(obj)));
            }
        } else if obj.contains_key("method") {
            if let Some(id_val) = id {
                let reply = serde_json::json!({
                    "jsonrpc": "2.0",
                    "id": id_val.clone(),
                    "error": {"code": -32601, "message": "Method not found"},
                });
                let inner = Arc::clone(self);
                tokio::spawn(async move {
                    let _ = inner.write_message(&reply).await;
                });
            }
        }
    }
}

fn response_from(obj: &serde_json::Map<String, Json>) -> Response {
    if let Some(err) = obj.get("error") {
        let code = err.get("code").and_then(Json::as_i64).unwrap_or(0);
        let message = err
            .get("message")
            .and_then(Json::as_str)
            .unwrap_or("")
            .to_string();
        Response::Error { code, message }
    } else {
        Response::Result(obj.get("result").cloned().unwrap_or(Json::Null))
    }
}

/// 和一个服务的连接（D4）：写请求和通知，读回答。方法都只要 `&self`，几个任务可以同时用；放进 `Arc` 共用。
/// 私有字段由本文件的卡定。
pub struct Connection {
    inner: Arc<Inner>,
}

impl Connection {
    /// 接上一个服务：`stdin` 是写给服务标准输入的发送端（一条消息一次 `send`），`out` 是服务输出的接收端。
    /// 立刻 `tokio::spawn` 一个读任务（切行、解析、分派），所以要在 tokio 运行时里调。写端只放在连接里这一处，
    /// 读任务回服务发来的请求时也从这里取；断开时丢掉它，服务就读到文件结束。断开以后读任务照样收输出、丢掉，
    /// 直到 `out` 收完（免得服务写满管道卡住、退不了）。
    pub fn new(stdin: mpsc::Sender<Vec<u8>>, out: OutputReceiver) -> Connection {
        let inner = Arc::new(Inner {
            state: Mutex::new(State {
                closed: None,
                pending: HashMap::new(),
                write: Some(stdin),
            }),
            next_id: AtomicU64::new(0),
        });
        let reader_inner = Arc::clone(&inner);
        tokio::spawn(async move {
            read_loop(reader_inner, out).await;
        });
        Connection { inner }
    }

    /// 发一个请求（D4）：先分配编号（每条连接从 1 起，每个请求加 1）并登记等回答，再写一行
    /// `{"jsonrpc":"2.0","id":<编号>,"method":<method>,"params":<params>}`。`params` 原样
    /// （要带 `_meta` 的，调用方先过 `with_meta`）。
    /// 已经断开，或者写的时候发现断开：`Err(Closed)`。
    pub async fn send_request(&self, method: &str, params: Json) -> Result<PendingRequest, Closed> {
        let id = self.inner.next_id.fetch_add(1, Ordering::Relaxed) + 1;
        let (tx, rx) = oneshot::channel();
        {
            let mut st = lock(&self.inner.state);
            if let Some(c) = &st.closed {
                return Err(c.clone());
            }
            st.pending.insert(id, tx);
        }
        let guard = PendingGuard {
            inner: Arc::clone(&self.inner),
            id,
            armed: true,
        };
        let value = serde_json::json!({
            "jsonrpc": "2.0",
            "id": id,
            "method": method,
            "params": params,
        });
        self.inner.write_message(&value).await?;
        guard.disarm();
        Ok(PendingRequest {
            id,
            rx: Some(rx),
            inner: Arc::clone(&self.inner),
        })
    }

    /// 发一个通知（D4）：写一行 `{"jsonrpc":"2.0","method":<method>,"params":<params>}`；`params` 是 `None` 时
    /// 没有 `params` 这个键。
    /// 已经断开，或者写的时候发现断开：`Err(Closed)`。
    pub async fn notify(&self, method: &str, params: Option<Json>) -> Result<(), Closed> {
        self.inner
            .write_message(&notification(method, params))
            .await
    }

    /// 发一个通知，不等：队列满就丢掉它（返回 `Ok(())`）；已经断开或发现断开：`Err(Closed)`。
    pub(crate) fn try_notify(&self, method: &str, params: Option<Json>) -> Result<(), Closed> {
        self.inner.try_write_message(&notification(method, params))
    }

    /// 断开了没有：断开了给第一次断开时的原因，没断开是 `None`。不等。
    pub fn closed(&self) -> Option<Closed> {
        self.inner.closed()
    }

    /// 还在等回答的请求有几个。只在 `testkit` 特性下给测试读，只读状态。
    #[cfg(feature = "testkit")]
    pub fn pending_len(&self) -> usize {
        lock(&self.inner.state).pending.len()
    }

    /// 关 stdin（D4 关服务的第一步，`handshake.rs` 关服务时调）：丢掉写端，服务读到文件结束；连接随即算断开，原因
    /// `stdin closed`（已经断开的不改原因）。调多次和调一次一样。
    pub fn close_stdin(&self) {
        let mut st = lock(&self.inner.state);
        st.write = None;
        if st.closed.is_none() {
            let c = closed_err("stdin closed");
            st.closed = Some(c.clone());
            let pending = std::mem::take(&mut st.pending);
            drop(st);
            for (_, tx) in pending {
                let _ = tx.send(Err(c.clone()));
            }
        }
    }
}

async fn read_loop(inner: Arc<Inner>, mut out: OutputReceiver) {
    let mut buf: Vec<u8> = Vec::new();
    let mut scanned = 0usize;
    loop {
        match out.recv().await {
            Some((OutputStream::Stdout, chunk)) => {
                buf.extend_from_slice(&chunk);
                let mut disconnect = false;
                while let Some(pos) = buf[scanned..]
                    .iter()
                    .position(|&b| b == b'\n')
                    .map(|off| scanned + off)
                {
                    if pos > MAX_LINE_BYTES {
                        inner.close("message from server is larger than 16777216 bytes");
                        disconnect = true;
                        break;
                    }
                    let mut line: Vec<u8> = buf.drain(..=pos).collect();
                    scanned = 0;
                    line.pop();
                    if line.last() == Some(&b'\r') {
                        line.pop();
                    }
                    if line.iter().all(|b| b.is_ascii_whitespace()) {
                        continue;
                    }
                    match serde_json::from_slice::<Json>(&line) {
                        Ok(value) => inner.dispatch(value),
                        Err(e) => {
                            inner.close(format!("invalid message from server: {e}"));
                            disconnect = true;
                            break;
                        }
                    }
                }
                if !disconnect {
                    scanned = buf.len();
                }
                if !disconnect && buf.len() > MAX_LINE_BYTES {
                    inner.close("message from server is larger than 16777216 bytes");
                    disconnect = true;
                }
                if disconnect {
                    break;
                }
            }
            Some((_, _)) => {}
            None => {
                inner.close("server exited");
                return;
            }
        }
    }
    while out.recv().await.is_some() {}
}

fn notification(method: &str, params: Option<Json>) -> Json {
    let mut map = serde_json::Map::new();
    map.insert("jsonrpc".to_string(), Json::String("2.0".to_string()));
    map.insert("method".to_string(), Json::String(method.to_string()));
    if let Some(p) = params {
        map.insert("params".to_string(), p);
    }
    Json::Object(map)
}

/// `send_request` 里的守卫：请求写不出去、那个 future 被丢掉时，把刚登记的编号从 pending 表里删掉。
struct PendingGuard {
    inner: Arc<Inner>,
    id: u64,
    armed: bool,
}

impl PendingGuard {
    fn disarm(mut self) {
        self.armed = false;
    }
}

impl Drop for PendingGuard {
    fn drop(&mut self) {
        if self.armed {
            lock(&self.inner.state).pending.remove(&self.id);
        }
    }
}

/// 一个发出去、还在等回答的请求（D4）。丢掉它就不再等：之后才到的这个编号的回答丢掉。私有字段由本文件的卡定。
pub struct PendingRequest {
    /// 请求的编号（`notifications/cancelled` 的 `requestId` 写它）。
    pub id: u64,
    rx: Option<oneshot::Receiver<Result<Response, Closed>>>,
    inner: Arc<Inner>,
}

impl Drop for PendingRequest {
    fn drop(&mut self) {
        lock(&self.inner.state).pending.remove(&self.id);
    }
}

impl PendingRequest {
    /// 等回答（D4）：收到这个编号的回答就是 `Ok(Response)`；连接先断开就是 `Err(Closed)`。本身不设时限，时限由调用方
    /// 包在外面（探测 3 秒、整个握手 10 秒、`call_timeout_ms`）。
    pub async fn response(mut self) -> Result<Response, Closed> {
        let Some(rx) = self.rx.take() else {
            return Err(self
                .inner
                .closed()
                .unwrap_or_else(|| closed_err("server exited")));
        };
        match rx.await {
            Ok(r) => r,
            Err(_) => Err(self
                .inner
                .closed()
                .unwrap_or_else(|| closed_err("server exited"))),
        }
    }
}
