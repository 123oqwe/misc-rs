//! HTTP（STD1 的 D5）：建客户端只有这一个地方，两种协议都用；发请求、等响应头、按块读响应体，三个超时都在这里。

use agent_runtime::{CancelToken, ModelError, Timeouts};

use crate::provider::retry::Failure;

/// 建不出 HTTP 客户端时报错信息的后半句（D5）。
pub const NO_ROOT_CERTS_HINT: &str =
    "If this system has no root certificates, install the ca-certificates package or set SSL_CERT_FILE to a file of PEM certificates.";

/// `base_url` 的主机是不是本机回环地址：`localhost`、`127.0.0.0/8`、`::1`（5.7）；解析不了算不是。
pub fn is_loopback(base_url: &str) -> bool {
    let _ = base_url;
    todo!()
}

/// 给一个模型条目建客户端（D5）：建连接超时用 `timeouts.connect_ms`；回环地址 `no_proxy()`；其余用 reqwest 的默认。
pub fn client(base_url: &str, timeouts: &Timeouts) -> Result<reqwest::Client, ModelError> {
    let _ = (base_url, timeouts);
    todo!()
}

/// 从响应头里取等多久再试（毫秒）：`retry-after-ms` 优先，其次 `retry-after`（秒）；没有或认不出是 `None`。
pub fn retry_after_ms(headers: &reqwest::header::HeaderMap) -> Option<u64> {
    let _ = headers;
    todo!()
}

/// 拿到了响应头的一次应答。
pub struct Reply {
    /// 状态码。
    pub status: u16,
    /// 见 `retry_after_ms`。
    pub retry_after_ms: Option<u64>,
    /// 响应头 `x-should-retry`。
    pub should_retry: Option<bool>,
    /// 还没读的响应体。
    #[allow(dead_code, reason = "骨架：chunk、text 补上之后读它")]
    response: reqwest::Response,
}

/// 读响应体出错。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ReadError {
    /// 两次收到字节之间超过了 `idle_ms`。
    Idle {
        /// 上限（毫秒）。
        ms: u64,
    },
    /// 连接断了或读出错。
    Broken {
        /// reqwest 的错误。
        message: String,
    },
    /// 收到取消。
    Cancelled,
}

/// POST `url`，等到响应头（D5）；出错的三种见 spec `07-std-providers.md#http`。
pub async fn post(
    client: &reqwest::Client,
    url: &str,
    headers: &[(String, String)],
    body: Vec<u8>,
    timeouts: &Timeouts,
    cancel: &CancelToken,
) -> Result<Reply, Failure> {
    let _ = (client, url, headers, body, timeouts, cancel);
    todo!()
}

impl Reply {
    /// 读下一块响应体；读完是 `Ok(None)`。
    pub async fn chunk(
        &mut self,
        idle_ms: u64,
        cancel: &CancelToken,
    ) -> Result<Option<Vec<u8>>, ReadError> {
        let _ = (idle_ms, cancel);
        todo!()
    }

    /// 读完响应体，只留前 `max_bytes` 字节，按 UTF-8 解；出错时返回已读到的部分。
    pub async fn text(self, max_bytes: usize, idle_ms: u64, cancel: &CancelToken) -> String {
        let _ = (max_bytes, idle_ms, cancel);
        todo!()
    }
}
