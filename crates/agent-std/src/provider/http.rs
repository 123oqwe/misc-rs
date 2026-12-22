//! HTTP（STD1 的 D5）：建客户端只有这一个地方，两种协议都用；发请求、等响应头、按块读响应体，三个超时都在这里。

use std::time::Duration;

use agent_runtime::{CancelToken, FailClass, ModelError, Timeouts};
use reqwest::header::HeaderMap;

use crate::provider::retry::Failure;

/// 建不出 HTTP 客户端时报错信息的后半句（D5）。
pub const NO_ROOT_CERTS_HINT: &str =
    "If this system has no root certificates, install the ca-certificates package or set SSL_CERT_FILE to a file of PEM certificates.";

/// `base_url` 的主机是不是本机回环地址：`localhost`、`127.0.0.0/8`、`::1`（5.7）；解析不了算不是。
pub fn is_loopback(base_url: &str) -> bool {
    let Ok(url) = reqwest::Url::parse(base_url) else {
        return false;
    };
    let Some(host) = url.host_str() else {
        return false;
    };
    if host.eq_ignore_ascii_case("localhost") {
        return true;
    }
    let host = host
        .strip_prefix('[')
        .and_then(|rest| rest.strip_suffix(']'))
        .unwrap_or(host);
    if let Ok(ip) = host.parse::<std::net::Ipv4Addr>() {
        return ip.is_loopback();
    }
    if let Ok(ip) = host.parse::<std::net::Ipv6Addr>() {
        return ip.is_loopback();
    }
    false
}

/// 给一个模型条目建客户端（D5）：建连接超时用 `timeouts.connect_ms`；回环地址 `no_proxy()`；不跟着跳转走；其余用 reqwest 的默认。
pub fn client(base_url: &str, timeouts: &Timeouts) -> Result<reqwest::Client, ModelError> {
    let mut builder = reqwest::Client::builder().redirect(reqwest::redirect::Policy::none());
    if timeouts.connect_ms != 0 {
        builder = builder.connect_timeout(Duration::from_millis(timeouts.connect_ms));
    }
    if is_loopback(base_url) {
        builder = builder.no_proxy();
    }
    builder.build().map_err(|error| ModelError {
        class: FailClass::Invalid,
        message: format!("cannot create the HTTP client: {error}. {NO_ROOT_CERTS_HINT}"),
        usage: None,
    })
}

/// 读一个十进制数的头：头不在、转不出文字、解析不了、不是有限数或者小于 0 都算没有。
fn number_header(headers: &HeaderMap, name: &str) -> Option<f64> {
    let value = headers
        .get(name)?
        .to_str()
        .ok()?
        .trim()
        .parse::<f64>()
        .ok()?;
    if !value.is_finite() || value < 0.0 {
        return None;
    }
    Some(value)
}

/// 从响应头里取等多久再试（毫秒）：`retry-after-ms` 优先，其次 `retry-after`（秒）；没有或认不出是 `None`。
pub fn retry_after_ms(headers: &HeaderMap) -> Option<u64> {
    if let Some(ms) = number_header(headers, "retry-after-ms") {
        return Some(ms.floor() as u64);
    }
    let seconds = number_header(headers, "retry-after")?;
    Some((seconds * 1000.0).floor() as u64)
}

/// 响应头 `x-should-retry` 的 `true`、`false`，别的或没有是 `None`。
fn should_retry(headers: &HeaderMap) -> Option<bool> {
    match headers.get("x-should-retry")?.to_str().ok()?.trim() {
        "true" => Some(true),
        "false" => Some(false),
        _ => None,
    }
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

/// 等响应头的结果。
enum SendOutcome {
    /// 拿到了响应头。
    Response(reqwest::Response),
    /// 连接或发请求出错。
    Failed(reqwest::Error),
    /// 超过 `headers_ms` 还没拿到响应头。
    TimedOut,
}

/// 发请求并等响应头；`headers_ms` 是 0 就不设上限。
async fn send_request(request: reqwest::RequestBuilder, headers_ms: u64) -> SendOutcome {
    if headers_ms == 0 {
        return match request.send().await {
            Ok(response) => SendOutcome::Response(response),
            Err(error) => SendOutcome::Failed(error),
        };
    }
    match tokio::time::timeout(Duration::from_millis(headers_ms), request.send()).await {
        Ok(Ok(response)) => SendOutcome::Response(response),
        Ok(Err(error)) => SendOutcome::Failed(error),
        Err(_) => SendOutcome::TimedOut,
    }
}

/// 一次失败的三种固定信息。
fn failure(class: FailClass, message: String, retry: bool) -> Failure {
    Failure {
        error: ModelError {
            class,
            message,
            usage: None,
        },
        retry_after_ms: None,
        retry,
    }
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
    let mut request = client.post(url).body(body);
    for (name, value) in headers {
        request = request.header(name.as_str(), value.as_str());
    }
    let outcome = tokio::select! {
        () = cancel.cancelled() => {
            return Err(failure(
                FailClass::Cancelled,
                "model call cancelled".to_string(),
                false,
            ));
        }
        outcome = send_request(request, timeouts.headers_ms) => outcome,
    };
    let response = match outcome {
        SendOutcome::Response(response) => response,
        SendOutcome::Failed(error) => {
            return Err(failure(
                FailClass::Transient,
                format!("connection failed: {error}"),
                true,
            ));
        }
        SendOutcome::TimedOut => {
            return Err(failure(
                FailClass::Transient,
                format!("no response headers within {} ms", timeouts.headers_ms),
                true,
            ));
        }
    };
    let status = response.status().as_u16();
    let retry_after_ms = retry_after_ms(response.headers());
    let should_retry = should_retry(response.headers());
    Ok(Reply {
        status,
        retry_after_ms,
        should_retry,
        response,
    })
}

impl Reply {
    /// 读下一块响应体；读完是 `Ok(None)`。
    pub async fn chunk(
        &mut self,
        idle_ms: u64,
        cancel: &CancelToken,
    ) -> Result<Option<Vec<u8>>, ReadError> {
        let next = if idle_ms == 0 {
            tokio::select! {
                () = cancel.cancelled() => return Err(ReadError::Cancelled),
                piece = self.response.chunk() => piece,
            }
        } else {
            tokio::select! {
                () = cancel.cancelled() => return Err(ReadError::Cancelled),
                piece = tokio::time::timeout(
                    Duration::from_millis(idle_ms),
                    self.response.chunk(),
                ) => match piece {
                    Ok(result) => result,
                    Err(_) => return Err(ReadError::Idle { ms: idle_ms }),
                },
            }
        };
        match next {
            Ok(Some(bytes)) => Ok(Some(bytes.to_vec())),
            Ok(None) => Ok(None),
            Err(error) => Err(ReadError::Broken {
                message: error.to_string(),
            }),
        }
    }

    /// 读完响应体，只留前 `max_bytes` 字节，按 UTF-8 解；出错时返回已读到的部分。
    pub async fn text(self, max_bytes: usize, idle_ms: u64, cancel: &CancelToken) -> String {
        let mut reply = self;
        let mut bytes: Vec<u8> = Vec::new();
        while bytes.len() < max_bytes {
            match reply.chunk(idle_ms, cancel).await {
                Ok(Some(piece)) => {
                    let room = max_bytes - bytes.len();
                    let take = piece.len().min(room);
                    bytes.extend_from_slice(&piece[..take]);
                }
                Ok(None) | Err(_) => break,
            }
        }
        String::from_utf8_lossy(&bytes).into_owned()
    }
}
