//! 重试（STD1）：在 Provider 里做，退避，认取消；重试完还不行才交给内核（T4）。

use std::future::Future;
use std::time::Duration;

use agent_runtime::{CancelToken, DeltaSink, FailClass, ModelDelta, ModelError};

/// 重试的参数（STD1）：数字写在 spec `07-std-providers.md`。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RetryPolicy {
    /// 最多试几次（含第一次）。
    pub max_attempts: u32,
    /// 第一次退避（毫秒）。
    pub base_delay_ms: u64,
    /// 退避的上限（毫秒）。
    pub max_delay_ms: u64,
}

/// 两种协议都用的重试参数（STD1）：最多试 6 次，退避从 500 毫秒起翻倍，上限 8000 毫秒。
pub const DEFAULT_RETRY: RetryPolicy = RetryPolicy {
    max_attempts: 6,
    base_delay_ms: 500,
    max_delay_ms: 8_000,
};

/// 前几次尝试不看总时间。
const ALWAYS_ATTEMPTS: u32 = 3;
/// 再往后，从第一次尝试开始算满这么久就不再试。
const EXTRA_ATTEMPTS_WITHIN: Duration = Duration::from_secs(60);

/// 服务器给的 retry-after 最多认多久（毫秒）；更长的不认，改用退避。
pub const MAX_RETRY_AFTER_MS: u64 = 120_000;

/// 一次尝试的失败（STD1）：错误本身，加重试要用的两条信息。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Failure {
    /// 这次的错误。
    pub error: ModelError,
    /// 服务器给的等多久再试（毫秒）；没有或认不出是 None。
    pub retry_after_ms: Option<u64>,
    /// 还能不能重试：拿到 2xx 之后的失败、x-should-retry: false、取消都是 false。
    pub retry: bool,
}

impl RetryPolicy {
    /// 第 `attempt` 次失败之后等多久（毫秒），从 1 数起（STD1：退避）。
    pub fn delay_ms(&self, attempt: u32) -> u64 {
        let shift = attempt.saturating_sub(1);
        if shift >= 64 {
            return self.max_delay_ms;
        }
        match self.base_delay_ms.checked_mul(1u64 << shift) {
            Some(delay) => delay.min(self.max_delay_ms),
            None => self.max_delay_ms,
        }
    }

    /// 第 attempt 次失败之后实际等多久（毫秒）：retry_after_ms 不超过 MAX_RETRY_AFTER_MS 就用它，否则用 delay_ms。
    pub fn wait_ms(&self, attempt: u32, retry_after_ms: Option<u64>) -> u64 {
        match retry_after_ms {
            Some(wait) if wait <= MAX_RETRY_AFTER_MS => wait,
            Some(_) | None => self.delay_ms(attempt),
        }
    }
}

/// 这一类失败要不要重试（STD1）。
pub fn retryable(class: FailClass) -> bool {
    matches!(class, FailClass::Transient | FailClass::Overloaded)
}

/// 按策略重试 `attempt`（参数是第几次尝试，从 1 数起）；每次决定重试前往 `sink` 交一条 `ModelDelta::Retry`
/// （第 7 节 `--debug` 的诊断用）；退避期间收到取消就返回 `class = Cancelled` 的错误（STD1、R10）。
/// 第 `n` 次尝试的失败 `f` 只有 `f.retry && retryable(f.error.class) && n < max_attempts`，
/// 并且 `n < ALWAYS_ATTEMPTS` 或从第一次尝试开始算不满 `EXTRA_ATTEMPTS_WITHIN` 才重试，
/// 等 `wait_ms(n, f.retry_after_ms)`；否则返回 `f.error`。
pub async fn retry<T, F, Fut>(
    policy: &RetryPolicy,
    cancel: &CancelToken,
    sink: &DeltaSink,
    mut attempt: F,
) -> Result<T, ModelError>
where
    F: FnMut(u32) -> Fut,
    Fut: Future<Output = Result<T, Failure>>,
{
    let mut n: u32 = 1;
    let started = tokio::time::Instant::now();
    loop {
        if cancel.is_cancelled() {
            return Err(cancelled_error());
        }
        match attempt(n).await {
            Ok(value) => return Ok(value),
            Err(failure) => {
                let within_extra = n < ALWAYS_ATTEMPTS || started.elapsed() < EXTRA_ATTEMPTS_WITHIN;
                let should_retry = failure.retry
                    && retryable(failure.error.class)
                    && n < policy.max_attempts
                    && within_extra;
                if !should_retry {
                    return Err(failure.error);
                }
                let delay = policy.wait_ms(n, failure.retry_after_ms);
                sink.delta(ModelDelta::Retry {
                    attempt: n,
                    class: failure.error.class,
                    delay_ms: delay,
                });
                tokio::select! {
                    () = tokio::time::sleep(Duration::from_millis(delay)) => {}
                    () = cancel.cancelled() => return Err(cancelled_error()),
                }
                if n + 1 >= ALWAYS_ATTEMPTS && started.elapsed() >= EXTRA_ATTEMPTS_WITHIN {
                    return Err(failure.error);
                }
                n += 1;
            }
        }
    }
}

fn cancelled_error() -> ModelError {
    ModelError {
        class: FailClass::Cancelled,
        message: "model call cancelled".to_string(),
        usage: None,
    }
}
