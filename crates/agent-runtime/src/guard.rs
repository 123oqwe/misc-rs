//! 调外来代码的护栏（R7、R10）：把一次调用放进自己的 tokio 任务里跑，接住 panic，可选地限时。
//!
//! 运行时调工具、钩子、压缩器、Provider 的每一处都经 `guarded`：那次调用 panic 了、超时了，都变成一个 `GuardFail`，
//! 交给调用方照 R7（钩子、压缩器）或 R10（工具记 `Unknown`）处理，会话不会挂住，effect 不会不回报。
//! 这个文件是真实现，冻结。

use std::any::Any;
use std::future::Future;
use std::time::Duration;

use tokio::task::{JoinError, JoinHandle};

/// panic 带的东西既不是 `&'static str` 也不是 `String` 时，`GuardFail::Panicked` 里用的固定文字。
pub const PANIC_NOT_TEXT: &str = "panic with a non-text payload";

/// `guarded` 没拿到结果的原因（R7、R10）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum GuardFail {
    /// 这次调用 panic 了。`message` 是 panic 带的文字；不是文字时是 `PANIC_NOT_TEXT`。
    Panicked {
        /// panic 的消息。
        message: String,
    },
    /// 在限时内没做完；它的任务已经中止。
    TimedOut,
    /// 任务没做完就被运行时取消了（只在 tokio 运行时关闭的时候发生）。
    Cancelled,
}

/// 包着任务句柄：自己被丢掉时中止任务（光丢掉 `JoinHandle` 不会中止任务）。
struct AbortOnDrop<T>(JoinHandle<T>);

impl<T> Drop for AbortOnDrop<T> {
    /// 中止任务；任务已经做完时什么都不做。
    fn drop(&mut self) {
        self.0.abort();
    }
}

/// 护着调一次外来代码（R7、R10），等它的结果：
/// 1. 把 `call` 当成自己的 tokio 任务放在当前运行时上跑，然后等它（要在 tokio 运行时里调）。
/// 2. `limit = Some(d)`：用 tokio 的时间计时，所以暂停时钟的测试能直接快进过去，不用真等；到点就中止任务，返回
///    `Err(TimedOut)`。`limit = None`：要多久等多久。
/// 3. 任务里的 panic 变成 `Err(Panicked{message})`，不会传到调用方。panic 照样经进程的 panic hook 打出来：这里不把它静音。
/// 4. `guarded` 返回的 future 自己没做完就被丢掉时，里面的任务也中止。R10 说的宽限期满“丢掉它、报 `Unknown`”靠的就是这条。
/// 5. 同步的调用包一层就能护：`guarded(async move { tool.inspect(&args) }, None)`。
///
/// 中止只是请求：被中止的任务要到它下一个 `.await` 才真停下；一直不 `.await` 的同步代码停不下来。
pub async fn guarded<F>(call: F, limit: Option<Duration>) -> Result<F::Output, GuardFail>
where
    F: Future + Send + 'static,
    F::Output: Send + 'static,
{
    let mut task = AbortOnDrop(tokio::spawn(call));
    let joined = match limit {
        None => (&mut task.0).await,
        Some(limit) => match tokio::time::timeout(limit, &mut task.0).await {
            Ok(joined) => joined,
            Err(_elapsed) => {
                task.0.abort();
                return Err(GuardFail::TimedOut);
            }
        },
    };
    joined.map_err(fail_of)
}

/// 任务没正常做完：panic 了是 `Panicked`，否则是被取消了。
fn fail_of(error: JoinError) -> GuardFail {
    match error.try_into_panic() {
        Ok(payload) => GuardFail::Panicked {
            message: panic_text(payload),
        },
        Err(_cancelled) => GuardFail::Cancelled,
    }
}

/// panic 带的文字：`String` 或 `&'static str` 原样取出，别的是 `PANIC_NOT_TEXT`。
fn panic_text(payload: Box<dyn Any + Send>) -> String {
    match payload.downcast::<String>() {
        Ok(text) => *text,
        Err(payload) => match payload.downcast_ref::<&'static str>() {
            Some(text) => (*text).to_string(),
            None => PANIC_NOT_TEXT.to_string(),
        },
    }
}
