//! 分波（W）：决定这一波同时开始哪些调用。

use crate::prelude::*;

/// W：按模型给的顺序，从放行的调用里从头取尽量长的一段互不冲突的作为一波，返回这一段的长度。
pub fn wave(calls: &[Concurrency]) -> usize {
    let mut taken: Vec<&Concurrency> = Vec::new();
    for call in calls {
        if taken.iter().any(|prev| conflicts(prev, call)) {
            break;
        }
        taken.push(call);
    }
    taken.len()
}

/// W 的冲突规则：`Exclusive` 和谁都冲突；两个 `Keyed` 键相同才冲突；`Shared` 和谁都不冲突。
pub fn conflicts(a: &Concurrency, b: &Concurrency) -> bool {
    match (a, b) {
        (Concurrency::Exclusive, Concurrency::Exclusive)
        | (Concurrency::Exclusive, Concurrency::Keyed { .. })
        | (Concurrency::Exclusive, Concurrency::Shared)
        | (Concurrency::Keyed { .. }, Concurrency::Exclusive)
        | (Concurrency::Shared, Concurrency::Exclusive) => true,
        (Concurrency::Keyed { key: x }, Concurrency::Keyed { key: y }) => x == y,
        (Concurrency::Keyed { .. }, Concurrency::Shared)
        | (Concurrency::Shared, Concurrency::Keyed { .. })
        | (Concurrency::Shared, Concurrency::Shared) => false,
    }
}
