//! 日志拷贝的计数（`testkit` feature）：`driver.rs` 里在派发和发布时累加，`take_copy_stats` 读并清零。

use crate::driver::copy_stats;

/// 一段测试里日志拷贝的计数（`take_copy_stats` 读并清零）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct CopyStats {
    /// `dispatch_effects` 里给 `effect_ctx.log` 深拷贝的次数。
    pub dispatch_copies: u64,
    /// 这些深拷贝的字节数（每次是日志条数 × `size_of::<Event>()` 的槽位估算，不含事件里 `String`、`Vec` 的堆数据）。
    pub dispatch_bytes: u64,
    /// 这些深拷贝的累计耗时（纳秒）。
    pub dispatch_nanos: u64,
    /// 调用 `dispatch_effects` 并且派发了至少一个非 `Abort` effect 的次数。
    pub waves: u64,
    /// `publish` 里 `Arc::make_mut` 真的发生拷贝的次数。
    pub publish_copies: u64,
    /// 这些拷贝的字节数（每次是日志条数 × `size_of::<Event>()` 的槽位估算，不含事件里 `String`、`Vec` 的堆数据）。
    pub publish_bytes: u64,
}

/// 读并清零 `driver.rs` 里累计的日志拷贝计数。
pub fn take_copy_stats() -> CopyStats {
    let (dispatch_copies, dispatch_bytes, dispatch_nanos, waves, publish_copies, publish_bytes) =
        copy_stats::take();
    CopyStats {
        dispatch_copies,
        dispatch_bytes,
        dispatch_nanos,
        waves,
        publish_copies,
        publish_bytes,
    }
}
