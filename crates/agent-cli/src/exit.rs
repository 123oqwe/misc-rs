//! 退出码（第 7 节的退出码表、C4、S6、RT11）。

use agent_runtime::{RuntimeError, Status};

/// 退出码（第 7 节）。3 不再使用，也不挪作他用（N39），所以没有这个变体。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Exit {
    /// 0：停稳在 `Idle`。
    Idle = 0,
    /// 1：用法或配置错；日志版本比程序新（`UnsupportedLogVersion`，S6）。
    Usage = 1,
    /// 2：等批准。
    Approval = 2,
    /// 4：已暂停。
    Paused = 4,
    /// 5：预算用完。
    Budget = 5,
    /// 6：被中断或出错。
    Interrupted = 6,
    /// 7：会话被别的进程占着（RT11）。
    Locked = 7,
    /// 8：会话已结束（`Ended`，C4）。
    Ended = 8,
}

impl Exit {
    /// 退出码的数字（第 7 节）：就是变体的值。
    pub fn code(self) -> u8 {
        self as u8
    }

    /// 停稳时按对外状态取退出码（3.6 的对照表、第 7 节）。
    pub fn from_status(status: &Status) -> Exit {
        let _ = status;
        todo!()
    }

    /// 运行时出错时取退出码：`Locked` 是 7，`UnsupportedLogVersion` 是 1（第 7 节、S6、RT11）。
    pub fn from_error(err: &RuntimeError) -> Exit {
        let _ = err;
        todo!()
    }
}
