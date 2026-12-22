//! 停止信号（C1）。和系统有关的写法只在这个文件里（X26）。
//!
//! - Unix：SIGINT（Ctrl-C）、SIGTERM、SIGHUP，用 tokio 的 `signal::unix`。SIGHUP 只在 stderr 是终端时登记
//!   （`nohup` 会改掉 stderr 并让 SIGHUP 被忽略），收到等同 SIGTERM。
//! - Windows：Ctrl-C 等同 SIGINT；Ctrl-Break、关控制台窗口、注销、关机等同 SIGTERM，用 tokio 的 `signal::windows`
//!   （`ctrl_c`、`ctrl_break`、`ctrl_close`、`ctrl_logoff`、`ctrl_shutdown`）。
//!
//! 收到以后怎么办由调用方定（C1）：SIGINT = `Cancel{Now}`，再来一次直接退出；SIGTERM = `Cancel{Graceful}`，再来一次 =
//! `Cancel{Now}`；停稳后按正常退出码退出。归卡；形状（`StopSignals::new`、`next`）定了，
//! 字段由写卡的人加。

use std::io;
use std::io::IsTerminal;

#[cfg(unix)]
use tokio::signal::unix::{signal, Signal, SignalKind};

#[cfg(windows)]
use tokio::signal::windows::{
    ctrl_break, ctrl_c, ctrl_close, ctrl_logoff, ctrl_shutdown, CtrlBreak, CtrlC, CtrlClose,
    CtrlLogoff, CtrlShutdown,
};

/// 收到的是哪种停止信号（C1）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StopSignal {
    /// SIGINT：Ctrl-C。
    Interrupt,
    /// SIGTERM、SIGHUP；Windows 上是 Ctrl-Break、关控制台窗口、注销、关机。
    Terminate,
}

/// 登记好的停止信号（C1）：`new` 时登记，之后一直留着，直到这个值被丢掉，所以两次 `next` 之间到的信号不会丢。
/// 字段是私有的：Unix 上 SIGINT、SIGTERM 各一个，还有可选听 SIGHUP 的 `hangup`；Windows 上文件开头那五种各一个。
pub struct StopSignals {
    #[cfg(unix)]
    interrupt: Signal,
    #[cfg(unix)]
    terminate: Signal,
    #[cfg(unix)]
    hangup: Option<Signal>,
    #[cfg(windows)]
    ctrl_c: CtrlC,
    #[cfg(windows)]
    ctrl_break: CtrlBreak,
    #[cfg(windows)]
    ctrl_close: CtrlClose,
    #[cfg(windows)]
    ctrl_logoff: CtrlLogoff,
    #[cfg(windows)]
    ctrl_shutdown: CtrlShutdown,
}

impl StopSignals {
    /// 登记全部停止信号；Unix 上只在 stderr 是终端时登记 SIGHUP。在 tokio 运行时里调（登记要用运行时的信号驱动）；
    /// 登记失败是 `Err`。
    pub fn new() -> io::Result<StopSignals> {
        StopSignals::with_hangup(std::io::stderr().is_terminal())
    }

    /// `hangup`：要不要听 SIGHUP。Windows 上不看它（关窗口本来就在听）。
    pub fn with_hangup(hangup: bool) -> io::Result<StopSignals> {
        #[cfg(unix)]
        {
            let interrupt = signal(SignalKind::interrupt())?;
            let terminate = signal(SignalKind::terminate())?;
            let hangup = if hangup {
                Some(signal(SignalKind::hangup())?)
            } else {
                None
            };
            Ok(StopSignals {
                interrupt,
                terminate,
                hangup,
            })
        }
        #[cfg(windows)]
        {
            let _ = hangup;
            Ok(StopSignals {
                ctrl_c: ctrl_c()?,
                ctrl_break: ctrl_break()?,
                ctrl_close: ctrl_close()?,
                ctrl_logoff: ctrl_logoff()?,
                ctrl_shutdown: ctrl_shutdown()?,
            })
        }
    }

    /// 等下一个停止信号，说是哪一种。调用方在循环里一次次地等；可以放在 `select!` 里：没等到就被丢掉的那次调用不会
    /// 吞掉信号。监听断了（运行时在关）是 `Err`。
    pub async fn next(&mut self) -> io::Result<StopSignal> {
        #[cfg(unix)]
        {
            tokio::select! {
                received = self.interrupt.recv() => match received {
                    Some(()) => Ok(StopSignal::Interrupt),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.terminate.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = hangup_signal(&mut self.hangup) => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
            }
        }
        #[cfg(windows)]
        {
            tokio::select! {
                received = self.ctrl_c.recv() => match received {
                    Some(()) => Ok(StopSignal::Interrupt),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.ctrl_break.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.ctrl_close.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.ctrl_logoff.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.ctrl_shutdown.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
            }
        }
    }
}

#[cfg(unix)]
async fn hangup_signal(hangup: &mut Option<Signal>) -> Option<()> {
    match hangup {
        Some(signal) => signal.recv().await,
        None => std::future::pending().await,
    }
}
