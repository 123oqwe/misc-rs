//! 假时钟和固定编号（RT1、R19）：构造运行时（`RuntimeParts.clock`、`RuntimeParts.ids`）时替换系统时间和随机编号，
//! 让事件的 `at_ms` 和会话编号在测试里是定值。都不读真实时间。

use std::collections::VecDeque;
use std::sync::Mutex;

use agent_kernel::SessionId;

use crate::handles::lock_unpoisoned;
use crate::runtime::{Clock, IdGen};

/// 假时钟（RT1、R19）：只在测试调 `advance` 时才走，不读真实时间。可以放进 `Arc` 同时交给运行时和测试自己：
/// 测试拿着 `Arc<FakeClock>` 拨，运行时经 `Arc<dyn Clock>` 读。
///
/// 它只管事件的 `at_ms` 和内核的 `now_ms`；钩子超时、中止宽限这类“等多久”用的是 tokio 的时间，
/// 测试用 `#[tokio::test(start_paused = true)]` 暂停、快进，和这个时钟无关。
#[non_exhaustive]
pub struct FakeClock {
    /// 现在的毫秒数。
    now: Mutex<u64>,
}

impl FakeClock {
    /// 从 `start_ms` 开始的假时钟（RT1、R19）。
    pub fn new(start_ms: u64) -> FakeClock {
        FakeClock {
            now: Mutex::new(start_ms),
        }
    }

    /// 往前走 `ms` 毫秒（R19）；加到 `u64::MAX` 为止，不回绕。
    pub fn advance(&self, ms: u64) {
        let mut now = lock_unpoisoned(&self.now);
        *now = now.saturating_add(ms);
    }
}

impl Clock for FakeClock {
    /// 现在的假时间（RT1）：`start_ms` 加上到现在为止 `advance` 的总和。
    fn now_ms(&self) -> u64 {
        *lock_unpoisoned(&self.now)
    }
}

/// 固定编号（RT1、R19）：按给定的顺序一个个发。
#[non_exhaustive]
pub struct FixedIds {
    /// 还没发出去的编号。
    ids: Mutex<VecDeque<SessionId>>,
}

impl FixedIds {
    /// 用一串编号造一个生成器（RT1、R19）。编号原样发，不查格式（格式由 Store 查，G12）。
    pub fn new(ids: Vec<SessionId>) -> FixedIds {
        FixedIds {
            ids: Mutex::new(ids.into()),
        }
    }
}

impl IdGen for FixedIds {
    /// 发下一个编号（RT1）。用完了再要算测试写错：panic，消息是 `FixedIds: no session ids left`。
    fn session_id(&self) -> SessionId {
        let next = lock_unpoisoned(&self.ids).pop_front();
        next.expect("FixedIds: no session ids left")
    }
}
