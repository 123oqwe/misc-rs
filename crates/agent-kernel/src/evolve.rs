//! evolve：把一条事件折叠进状态（3.6 的 evolve 表）。状态只由它改（总原则 1）。

use crate::prelude::*;

/// 按 3.6 的 evolve 表把一条事件折叠进状态；全函数，`Custom`、`Unknown` 只推进 last_seq。
/// `Suspended{Interrupted{cause}}` → `phase = Stopped{Interrupted{cause 去掉 message}}`（`StopCause`，I6）。桩：原样返回。
pub fn evolve(state: State, event: &Event) -> State {
    let _ = event;
    state
}
