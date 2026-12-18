//! 分波（W）：决定这一波同时开始哪些调用。

use crate::prelude::*;

/// W：按模型给的顺序，从放行的调用里从头取尽量长的一段互不冲突的作为一波，返回这一段的长度。桩：恒为 0。
pub fn wave(calls: &[Concurrency]) -> usize {
    let _ = calls;
    0
}

/// W 的冲突规则：`Exclusive` 和谁都冲突；两个 `Keyed` 键相同才冲突；`Shared` 和谁都不冲突。桩：恒为 false。
pub fn conflicts(a: &Concurrency, b: &Concurrency) -> bool {
    let _ = (a, b);
    false
}
