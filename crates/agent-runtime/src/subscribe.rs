//! 订阅（RT8）：先补 `seq >= from` 的落盘事件，再接实时的；太慢就收到 `Lagged{resume_from}`。
//!
//! 一个订阅另有两个只读的取值，都是订阅登记那一刻、同一时刻取的：`head()`（那一刻日志里最后一条已落盘事件的 seq）和
//! `settled()`（那一刻会话停稳没有，停稳了是什么状态）。调用方靠它们分开“补发的历史”和“订阅之后的新事件”，判断还会不会
//! 收到 `Settled`，不看事件的 `at_ms`（时钟会被调），也不另调 `Session::status`（两次读不是同一时刻）。
//!
//! # 等一条命令的结果
//!
//! `Session::send`、`resume`、`cancel`（和 `RuntimeHandle` 的 `send`、`continue_`、`cancel`）成功时返回接受点：这个输入被
//! 接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后一条）。`Settled` 不带归属，
//! 扩展在会话空闲时 `emit`、调用方自己发的 `cancel` 都会多出 `Settled`，所以调用方等结果的唯一规矩是：
//!
//! 1. 在订阅流上读，记“见过的最大 seq”= max（读到的事件的 seq，这条订阅的 `head()`）。
//! 2. 见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才算数；之前读到的 `Settled` 丢掉。
//! 3. `Lagged` 之后重新订阅：新订阅的 `head()` 一定不小于接受点，这时先看 `settled()`，`Some` 就是结果，`None` 接着读到
//!    第一条 `Settled`。
//! 4. 一次等待里又发了命令（例如收到停止信号时发的 `cancel`）被接受：接受点取大的那个。
//!
//! 没落事件的命令拿到的可能是它被接受之前的那条 `Settled`，但那时状态没变（状态只由事件决定），结果等价。

use std::sync::{Arc, OnceLock};

use agent_kernel::{Event, Seq, Status, Update};
use tokio::sync::broadcast;

use crate::runtime::RuntimeError;

/// 一个订阅（4.2 `subscribe`、RT8）：`Update` 是内核 `wire.rs` 的类型（4.2、N60）。
///
/// 运行时要守的三条（RT7、RT8）：
/// 1. 一把锁同时管三样：`head`、“停稳没有”的标记连同对外状态、广播的发送端。接受一条输入时把标记改成“没停稳”，发
///    `Settled` 时改回“停稳”，各自和对应的那次广播在同一个临界区里做；`subscribe` 在同一把锁里读 `head()`、`settled()`
///    的值并登记接收端。被拒绝的输入不碰标记。所以订阅不会插在“已经停稳”和“发出那条 `Settled`”之间。
/// 2. `settled()` 是 `None` 时，这一轮的 `Settled` 一定会到这个订阅上（除非先收到 `Lagged`）；是 `Some` 时，登记之前接受
///    的输入该发的 `Settled` 都已经发过，这个订阅收到的每条 `Settled` 都属于登记之后才被接受的输入。
/// 3. `subscribe` 仍然不补发 `Settled`：补发的只有落盘的事件。
#[non_exhaustive]
pub struct UpdateStream {
    warnings: std::collections::VecDeque<Update>,
    backlog: std::collections::VecDeque<Event>,
    live: Option<broadcast::Receiver<Update>>,
    stopped: Arc<OnceLock<String>>,
    head: Seq,
    settled: Option<Status>,
    next_seq: Seq,
    finished: bool,
}

impl UpdateStream {
    /// 造一个订阅（RT8）：先按顺序给 `backlog`（`seq >= max(from, 1)` 的落盘事件），再接 `live`；`live` 是 `None`（驱动已停）
    /// 时第一次 `next` 就结束，给 `Err(Stopped{message: <stopped 的值>})`。`head`、`settled` 是登记那一刻在同一把锁里取的值，
    /// 原样由 `head()`、`settled()` 返回。`Core::subscribe` 和测试件的 `update_stream` 调它。
    pub(crate) fn new(
        backlog: Vec<Event>,
        from: Seq,
        live: Option<broadcast::Receiver<Update>>,
        stopped: Arc<OnceLock<String>>,
        head: Seq,
        settled: Option<Status>,
    ) -> UpdateStream {
        let next_seq = from.max(1);
        let backlog = backlog
            .into_iter()
            .filter(|event| event.seq >= next_seq)
            .collect();
        UpdateStream {
            warnings: std::collections::VecDeque::new(),
            backlog,
            live,
            stopped,
            head,
            settled,
            next_seq,
            finished: false,
        }
    }

    /// 把装配警告放到最前面（`05-runtime-driver.md#subscribe` 第 3 步）：`next` 先给这些，再给补发的事件。
    pub(crate) fn prepend_warnings(&mut self, warnings: Vec<Update>) {
        self.warnings.extend(warnings);
    }

    fn stopped_error(stopped: &Arc<OnceLock<String>>) -> RuntimeError {
        let message = stopped
            .get()
            .cloned()
            .unwrap_or_else(|| "the session stopped".to_string());
        RuntimeError::Stopped { message }
    }

    /// 取下一条更新；驱动停掉时（落盘失败、驱动 panic、会话被丢掉）给错误（R13、RT11）；会话关掉、流结束时给 `None`。
    pub async fn next(&mut self) -> Option<Result<Update, RuntimeError>> {
        if self.finished {
            return None;
        }
        if self.live.is_none() {
            self.finished = true;
            return Some(Err(Self::stopped_error(&self.stopped)));
        }
        if !self.warnings.is_empty() {
            if self.stopped.get().is_some() {
                self.finished = true;
                return Some(Err(Self::stopped_error(&self.stopped)));
            }
            if let Some(warning) = self.warnings.pop_front() {
                return Some(Ok(warning));
            }
        }
        if let Some(event) = self.backlog.pop_front() {
            self.next_seq = event.seq.saturating_add(1);
            return Some(Ok(Update::Event { event }));
        }
        while let Some(live) = self.live.as_mut() {
            let update = live.recv().await;
            match update {
                Ok(Update::Event { event }) => {
                    if event.seq < self.next_seq {
                        continue;
                    }
                    self.next_seq = event.seq.saturating_add(1);
                    return Some(Ok(Update::Event { event }));
                }
                Ok(update) => return Some(Ok(update)),
                Err(broadcast::error::RecvError::Lagged(_)) => {
                    self.finished = true;
                    return Some(Ok(Update::Lagged {
                        resume_from: self.next_seq,
                    }));
                }
                Err(broadcast::error::RecvError::Closed) => {
                    self.finished = true;
                    return Some(Err(Self::stopped_error(&self.stopped)));
                }
            }
        }
        None
    }

    /// 订阅登记那一刻，日志里最后一条已落盘事件的 seq（RT8）。会话至少有 `SessionStarted`，所以不小于 1。
    ///
    /// 和 `settled()` 是同一时刻取的。这次订阅补发的事件 seq 都不大于它；seq 比它大的事件都是登记之后才落盘的。
    /// 命令行用它分开补发的历史和这次运行的新事件；Phase 2 的 `agent` 工具用它当 `base`。
    pub fn head(&self) -> Seq {
        self.head
    }

    /// 订阅登记那一刻会话停稳没有（RT7、RT8），和 `head()` 同一时刻取。
    ///
    /// - `Some(状态)`：那一刻会话停稳着（RT7 说的停稳：接受了的输入都处理完了，信箱是空的，没有在跑的事）。登记之前接受的
    ///   输入该发的 `Settled` 都已经发过，所以这个订阅收到的每条 `Settled` 都属于登记之后才被接受的输入。`状态` 是那一刻的
    ///   对外状态。
    /// - `None`：有已经接受的输入还没处理到停稳；这一轮的 `Settled` 一定会到这个订阅上（除非先收到 `Lagged`）。
    ///
    /// 只看对外状态是不是 `Running` 判断不了：给暂停着的会话发消息只是排队，状态一直是 `Suspended{Paused}`，之后照样有一条
    /// `Settled`。
    pub fn settled(&self) -> Option<&Status> {
        self.settled.as_ref()
    }
}
