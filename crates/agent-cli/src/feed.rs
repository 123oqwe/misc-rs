//! 读更新（第 7 节、C1、C4、RT7、RT8、`11-cli.md#updates`）：订阅一个会话、记查找表、按规矩打印、发命令再读到停稳、
//! 处理 `Lagged` 和停止信号。一次性和交互共用一个 `Feed`。
//!
//! 打印只经 `Sink`（测试换成内存缓冲）；不读环境变量。只用 `Session` 的 `send`、`resume`、`cancel`、`subscribe` 和订阅流的
//! `head()`、`settled()`，不调 `Session::status`。

use std::io::{self, Write};

use agent_runtime::{
    Ask, CallId, CancelMode, Json, Limits, ResumeCause, Seq, Session, SessionId, Status,
};

use crate::errors::Failure;
use crate::os_signals::StopSignal;

/// 往哪儿写（第 7 节）：程序里是 stdout、stderr；测试换成内存缓冲。
pub struct Sink {
    /// 打印的输出：人看的文字，或 `--json` 的行。
    pub out: Box<dyn Write + Send>,
    /// 报错和提示。
    pub err: Box<dyn Write + Send>,
    /// `--json`：`out` 上每行一个 `Update`（`print::json_line`），否则写 `print::human` 的文字。
    pub json: bool,
}

/// 一个会话的订阅和它的查找表（`11-cli.md#updates`）。
///
/// 字段是私有的，写卡的人换成真的：会话、当前的订阅流、`StopSignals`、`Sink`、这次运行开始时的 `head()`、新开的会话与否、
/// 已经处理过的最大 seq、会话编号、最近一次停稳的状态、现在的上限、查找表（`AssistantMessage` 和
/// `Suspended{Approval}`，键是 seq）、收到过停止信号没有、这次等待里发过的是 `Cancel{Graceful}` 还是 `Cancel{Now}`。
pub struct Feed {
    /// 占位：写卡时换成真的字段。
    _todo: (),
}

impl Feed {
    /// 开始读一个会话（`11-cli.md#updates` 的 `Feed::start` 第 1 到 5 步）：登记停止信号（登记不了是 `Failure`
    /// `cannot listen for stop signals: <io 错误>`，退出码 1）；`subscribe(1)`；读到 `head()`，记进查找表；`fresh`（这次运行
    /// 新开的会话）时补发的事件也打印，续开的不打印；开始的状态取 `settled()`，它是 `None` 就接着读到第一条 `Settled`。
    /// 要在 tokio 运行时里调。
    pub async fn start(session: Session, sink: Sink, fresh: bool) -> Result<Feed, Failure> {
        let _ = (session, sink, fresh);
        todo!()
    }

    /// 会话编号：第 1 条事件 `SessionStarted` 里的。
    pub fn id(&self) -> &SessionId {
        todo!()
    }

    /// 最近知道的停稳状态：开始时是 `start` 取到的；之后是最近一次等到的 `Settled`（或 `Lagged` 以后 `settled()` 给的）。
    pub fn status(&self) -> &Status {
        todo!()
    }

    /// 日志里现在的上限：`SessionStarted.limits`，之后每条 `Resumed{cause: Budget{limits}}` 整个换掉它。
    pub fn limits(&self) -> &Limits {
        todo!()
    }

    /// seq 是 `of` 的那条 `Suspended{reason: Approval{asks}}` 的 `asks`，按原来的顺序；查不到是空的。
    pub fn asks(&self, of: Seq) -> &[Ask] {
        let _ = of;
        todo!()
    }

    /// 一个调用的工具名和参数：调用编号 `c<seq>_<n>` 里的 seq 那条 `AssistantMessage` 里 `id == call` 的 `ToolCall`；
    /// 查不到是 `None`（调用方写 `unknown` 和 `null`）。
    pub fn tool_call(&self, call: &CallId) -> Option<(&str, &Json)> {
        let _ = call;
        todo!()
    }

    /// 这次运行收到过停止信号（在等 `Settled` 时，或经 `stop_signal`）。
    pub fn stopping(&self) -> bool {
        todo!()
    }

    /// 往哪儿写：一次性、交互的提示和批准提示都经它写。
    pub fn sink(&mut self) -> &mut Sink {
        todo!()
    }

    /// 发一条消息（`Send`，内容是一个 `Text` 块，`text` 原样；`request_id` 是 `None`），再按 `11-cli.md#updates` 的等法读到这条命令对应的那条 `Settled`（见过的最大 seq 不小于命令返回的接受点之后的第一条），返回它的状态。
    /// 被拒、出错都是 `Err(Failure)`（`11-cli.md#updates` 的“等停稳”第 2 步）；等的时候照 `11-cli.md#signals-rules` 处理停止信号。
    pub async fn send(&mut self, text: &str) -> Result<Status, Failure> {
        let _ = text;
        todo!()
    }

    /// 发 `Resume{cause}`，再按 `11-cli.md#updates` 的等法读到这条命令对应的那条 `Settled`（见过的最大 seq 不小于命令返回的接受点之后的第一条），返回它的状态；被拒、出错、停止信号同 `send`。
    pub async fn resume(&mut self, cause: ResumeCause) -> Result<Status, Failure> {
        let _ = cause;
        todo!()
    }

    /// 发 `Cancel{mode}`，再按 `11-cli.md#updates` 的等法读到这条命令对应的那条 `Settled`（见过的最大 seq 不小于命令返回的接受点之后的第一条），返回它的状态；被拒、出错、停止信号同 `send`。
    pub async fn cancel(&mut self, mode: CancelMode) -> Result<Status, Failure> {
        let _ = mode;
        todo!()
    }

    /// 等下一个停止信号（交互模式在提示符上和读输入一起 `select!`）；收到了，`stopping()` 以后是 `true`。监听断了是 `Err`。
    pub async fn stop_signal(&mut self) -> io::Result<StopSignal> {
        todo!()
    }
}
