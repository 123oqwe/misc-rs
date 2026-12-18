//! 停止信号（C1）。和系统有关的写法只在这个文件里（X26）。
//!
//! - Unix：SIGINT（Ctrl-C）、SIGTERM，用 tokio 的 `signal::unix`。
//! - Windows：Ctrl-C 等同 SIGINT；Ctrl-Break、关控制台窗口、注销、关机等同 SIGTERM，用 tokio 的 `signal::windows`
//!   （`ctrl_c`、`ctrl_break`、`ctrl_close`、`ctrl_logoff`、`ctrl_shutdown`）。
//!
//! 收到以后怎么办由调用方定（C1）：SIGINT = `Cancel{Now}`，再来一次直接退出；SIGTERM = `Cancel{Graceful}`，再来一次 =
//! `Cancel{Now}`；停稳后按正常退出码退出。归卡，骨架里方法体是 `todo!()`；形状（`StopSignals::new`、`next`）定了，
//! 字段由写卡的人加。

use std::io;

/// 收到的是哪种停止信号（C1）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StopSignal {
    /// SIGINT：Ctrl-C。
    Interrupt,
    /// SIGTERM；Windows 上是 Ctrl-Break、关控制台窗口、注销、关机。
    Terminate,
}

/// 登记好的停止信号（C1）：`new` 时登记，之后一直留着，直到这个值被丢掉，所以两次 `next` 之间到的信号不会丢。
/// 字段是私有的，写卡的人换成 tokio 的监听：Unix 上 SIGINT、SIGTERM 各一个；Windows 上文件开头那五种各一个。
pub struct StopSignals {
    /// 占位：写卡时换成真的字段。
    _todo: (),
}

impl StopSignals {
    /// 登记全部停止信号。在 tokio 运行时里调（登记要用运行时的信号驱动）；登记失败是 `Err`。
    pub fn new() -> io::Result<StopSignals> {
        todo!()
    }

    /// 等下一个停止信号，说是哪一种。调用方在循环里一次次地等；可以放在 `select!` 里：没等到就被丢掉的那次调用不会
    /// 吞掉信号。监听断了（运行时在关）是 `Err`。
    pub async fn next(&mut self) -> io::Result<StopSignal> {
        todo!()
    }
}
