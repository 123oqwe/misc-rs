//! 读更新（第 7 节、C1、C4、RT7、RT8、`11-cli.md#updates`）：订阅一个会话、记查找表、按规矩打印、发命令再读到停稳、
//! 处理 `Lagged` 和停止信号。一次性和交互共用一个 `Feed`。
//!
//! 打印只经 `Sink`（测试换成内存缓冲）；不读环境变量。只用 `Session` 的 `send`、`resume`、`cancel`、`subscribe` 和订阅流的
//! `head()`、`settled()`，不调 `Session::status`。

use std::collections::BTreeMap;
use std::io::{self, Write};
use std::path::Path;

use agent_runtime::{
    Ask, Block, CallError, CallId, CancelMode, Event, EventBody, InboundDraft, Json, Labels,
    Limits, Origin, Reject, ResumeCause, RuntimeError, Seq, Session, SessionId, Status,
    SuspendReason, Update, UpdateStream,
};

use crate::errors::{self, Failure};
use crate::exit::Exit;
use crate::os_signals::{StopSignal, StopSignals};
use crate::print;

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
pub struct Feed {
    /// 会话。
    session: Session,
    /// 当前的订阅流。
    stream: UpdateStream,
    /// 停止信号。
    signals: StopSignals,
    /// 停止信号监听是否已经断开（断开后不再轮询，避免 busy-spin）。
    signals_closed: bool,
    /// 往哪儿写。
    sink: Sink,
    /// `start` 第一次订阅的 `head()`。
    h0: Seq,
    /// 这次运行新开的会话与否。
    fresh: bool,
    /// 处理过的最大 seq，去重用。
    max: Seq,
    /// 见过的最大 seq。
    seen: Seq,
    /// 这次等的接受点。
    target: Seq,
    /// 会话编号（第一条 `SessionStarted`）。
    id: SessionId,
    /// 最近知道的停稳状态。
    status: Status,
    /// 现在的上限。
    limits: Limits,
    /// `AssistantMessage` 查找表，键是 seq。
    assistant: BTreeMap<Seq, Vec<Block>>,
    /// `Suspended{Approval}` 查找表，键是 seq。
    approval: BTreeMap<Seq, Vec<Ask>>,
    /// 收到过停止信号没有。
    stopping: bool,
    /// 这一次等待里收到过停止信号没有。
    signaled_in_last_wait: bool,
    /// 这次等待里发过的取消：没有、`Graceful`、`Now`。
    cancel_sent: Option<CancelMode>,
    /// 给人看的输出用的打印机（`11-cli.md#human-lines`）。
    printer: print::HumanPrinter,
}

/// 等停稳时 `select!` 两边各自的结果。
enum WaitItem {
    Update(Box<Option<Result<Update, RuntimeError>>>),
    Signal(io::Result<StopSignal>),
}

impl Feed {
    /// 开始读一个会话（`11-cli.md#updates` 的 `Feed::start` 第 1 到 5 步）：登记停止信号（登记不了是 `Failure`
    /// `cannot listen for stop signals: <io 错误>`，退出码 1）；`subscribe(1)`；读到 `head()`，记进查找表；`fresh`（这次运行
    /// 新开的会话）时补发的事件也打印，续开的不打印；开始的状态取 `settled()`，它是 `None` 就接着读到第一条 `Settled`。
    /// 要在 tokio 运行时里调。
    pub async fn start(session: Session, sink: Sink, fresh: bool) -> Result<Feed, Failure> {
        let signals = StopSignals::new().map_err(|e| {
            Failure::new(format!("cannot listen for stop signals: {e}"), Exit::Usage)
        })?;
        let stream = session.subscribe(1);
        let h0 = stream.head();
        let mut feed = Feed {
            session,
            stream,
            signals,
            signals_closed: false,
            sink,
            h0,
            fresh,
            max: 0,
            seen: h0,
            target: 0,
            id: SessionId(String::new()),
            status: Status::Idle,
            limits: Limits::default(),
            assistant: BTreeMap::new(),
            approval: BTreeMap::new(),
            stopping: false,
            signaled_in_last_wait: false,
            cancel_sent: None,
            printer: print::HumanPrinter::new(),
        };
        feed.catch_up().await?;
        match feed.stream.settled().cloned() {
            Some(status) => feed.status = status,
            None => feed.status = feed.read_first_settled().await?,
        }
        Ok(feed)
    }

    /// 会话编号：第 1 条事件 `SessionStarted` 里的。
    pub fn id(&self) -> &SessionId {
        &self.id
    }

    /// 最近知道的停稳状态：开始时是 `start` 取到的；之后是最近一次等到的 `Settled`（或 `Lagged` 以后 `settled()` 给的）。
    pub fn status(&self) -> &Status {
        &self.status
    }

    /// 日志里现在的上限：`SessionStarted.limits`，之后每条 `Resumed{cause: Budget{limits}}` 整个换掉它。
    pub fn limits(&self) -> &Limits {
        &self.limits
    }

    /// seq 是 `of` 的那条 `Suspended{reason: Approval{asks}}` 的 `asks`，按原来的顺序；查不到是空的。
    pub fn asks(&self, of: Seq) -> &[Ask] {
        self.approval
            .get(&of)
            .map(|asks| asks.as_slice())
            .unwrap_or(&[])
    }

    /// 一个调用的工具名和参数：调用编号 `c<seq>_<n>` 里的 seq 那条 `AssistantMessage` 里 `id == call` 的 `ToolCall`；
    /// 查不到是 `None`（调用方写 `unknown` 和 `null`）。
    pub fn tool_call(&self, call: &CallId) -> Option<(&str, &Json)> {
        let text = call.0.strip_prefix('c')?;
        let (seq_text, _) = text.split_once('_')?;
        let seq: Seq = seq_text.parse().ok()?;
        for block in self.assistant.get(&seq)? {
            if let Block::ToolCall { id, name, args, .. } = block {
                if id == call {
                    return Some((name.as_str(), args));
                }
            }
        }
        None
    }

    /// 这次运行收到过停止信号（在等 `Settled` 时，或经 `stop_signal`）。
    pub fn stopping(&self) -> bool {
        self.stopping
    }

    /// 这一次等待里收到过停止信号没有（`send`、`resume`、`cancel` 开头清零，等 `Settled` 收到信号时置 true）。
    pub fn signaled_in_last_wait(&self) -> bool {
        self.signaled_in_last_wait
    }

    /// 往哪儿写：一次性、交互的提示和批准提示都经它写。
    pub fn sink(&mut self) -> &mut Sink {
        &mut self.sink
    }

    /// 发一条消息（`Send`，内容是一个 `Text` 块，`text` 原样；`request_id` 是 `None`），再按 `11-cli.md#updates` 的等法读到
    /// 这条命令对应的那条 `Settled`，返回它的状态。被拒、出错、停止信号同 `resume`。
    pub async fn send(&mut self, text: &str) -> Result<Status, Failure> {
        self.signaled_in_last_wait = false;
        let inbound = InboundDraft {
            origin: Origin::User,
            content: vec![Block::Text {
                text: text.to_string(),
            }],
            labels: Labels::new(),
        };
        match self.session.send(inbound, None).await {
            Ok(seq) => {
                self.target = seq;
                self.wait_settled().await
            }
            Err(CallError::Rejected(reject)) => self.print_rejected(&reject),
            Err(CallError::Failed(error)) => Err(errors::runtime(&error, Path::new(""))),
        }
    }

    /// 发 `Resume{cause}`，再按 `11-cli.md#updates` 的等法读到这条命令对应的那条 `Settled`，返回它的状态；被拒、出错、
    /// 停止信号同 `send`。
    pub async fn resume(&mut self, cause: ResumeCause) -> Result<Status, Failure> {
        self.signaled_in_last_wait = false;
        match self.session.resume(cause).await {
            Ok(seq) => {
                self.target = seq;
                self.wait_settled().await
            }
            Err(CallError::Rejected(reject)) => self.print_rejected(&reject),
            Err(CallError::Failed(error)) => Err(errors::runtime(&error, Path::new(""))),
        }
    }

    /// 发 `Cancel{mode}`，再按 `11-cli.md#updates` 的等法读到这条命令对应的那条 `Settled`，返回它的状态；被拒、出错、
    /// 停止信号同 `send`。
    pub async fn cancel(&mut self, mode: CancelMode) -> Result<Status, Failure> {
        self.signaled_in_last_wait = false;
        match self.session.cancel(mode).await {
            Ok(seq) => {
                self.target = seq;
                self.wait_settled().await
            }
            Err(CallError::Rejected(reject)) => self.print_rejected(&reject),
            Err(CallError::Failed(error)) => Err(errors::runtime(&error, Path::new(""))),
        }
    }

    /// 等下一个停止信号（交互模式在提示符上和读输入一起 `select!`）；收到了，`stopping()` 以后是 `true`。监听断了是 `Err`。
    pub async fn stop_signal(&mut self) -> io::Result<StopSignal> {
        match self.signals.next().await {
            Ok(signal) => {
                self.stopping = true;
                Ok(signal)
            }
            Err(error) => Err(error),
        }
    }

    /// 命令被拒：什么都没落，`--json` 时先补打一行现在的状态，再按报错表返回。
    fn print_rejected(&mut self, reject: &Reject) -> Result<Status, Failure> {
        if self.sink.json {
            self.print_update(&Update::Settled {
                status: self.status.clone(),
            });
        }
        Err(errors::reject(reject, &self.id, &self.status))
    }

    /// 处理一条事件（`11-cli.md#updates` 的四步）。
    fn handle_event(&mut self, event: &Event) {
        self.seen = self.seen.max(event.seq);
        if event.seq <= self.max {
            return;
        }
        self.max = event.seq;
        match &event.body {
            EventBody::SessionStarted {
                session, limits, ..
            } => {
                self.id = session.clone();
                self.limits = limits.clone();
            }
            EventBody::Resumed {
                cause: ResumeCause::Budget { limits },
            } => {
                self.limits = limits.clone();
            }
            EventBody::AssistantMessage { content, .. } => {
                self.assistant.insert(event.seq, content.clone());
            }
            EventBody::Suspended {
                reason: SuspendReason::Approval { asks },
            } => {
                self.approval.insert(event.seq, asks.clone());
            }
            _ => {}
        }
        if self.fresh || event.seq > self.h0 {
            self.print_update(&Update::Event {
                event: event.clone(),
            });
        }
    }

    /// 打印一条更新：`--json` 写一行 `json_line` 加换行，否则写 `HumanPrinter` 的文字；写完 flush，写失败不管。
    fn print_update(&mut self, update: &Update) {
        if self.sink.json {
            let line = print::json_line(update);
            let _ = writeln!(self.sink.out, "{line}");
        } else if let Some(text) = self.printer.print(update) {
            let _ = write!(self.sink.out, "{text}");
        }
        let _ = self.sink.out.flush();
    }

    /// 读到 `max >= 当前订阅的 head()`：把补发的事件都处理完；`Lagged` 时重订阅。
    async fn catch_up(&mut self) -> Result<(), Failure> {
        loop {
            if self.max >= self.stream.head() {
                return Ok(());
            }
            match self.stream.next().await {
                Some(Ok(Update::Event { event })) => self.handle_event(&event),
                Some(Ok(Update::Progress { progress })) => {
                    self.print_update(&Update::Progress { progress });
                }
                Some(Ok(Update::Lagged { resume_from })) => {
                    self.resubscribe(resume_from).await?;
                }
                Some(Ok(Update::Settled { status })) => {
                    let _ = self.printer.print(&Update::Settled { status });
                }
                Some(Ok(_)) => {}
                Some(Err(error)) => return Err(errors::runtime(&error, Path::new(""))),
                None => return Err(Failure::new("the session stopped", Exit::Interrupted)),
            }
        }
    }

    /// `Lagged{resume_from}`：从 `resume_from` 重新订阅，读到 `max >= 新订阅的 head()`（`Lagged` 第 1、2 步）。
    async fn resubscribe(&mut self, mut from: Seq) -> Result<(), Failure> {
        loop {
            self.stream = self.session.subscribe(from);
            self.seen = self.seen.max(self.stream.head());
            loop {
                if self.max >= self.stream.head() {
                    return Ok(());
                }
                match self.stream.next().await {
                    Some(Ok(Update::Event { event })) => self.handle_event(&event),
                    Some(Ok(Update::Progress { progress })) => {
                        self.print_update(&Update::Progress { progress });
                    }
                    Some(Ok(Update::Lagged { resume_from })) => {
                        from = resume_from;
                        break;
                    }
                    Some(Ok(Update::Settled { status })) => {
                        let _ = self.printer.print(&Update::Settled { status });
                    }
                    Some(Ok(_)) => {}
                    Some(Err(error)) => {
                        if self.stream.settled().is_none() {
                            return Err(errors::runtime(&error, Path::new("")));
                        }
                        return Ok(());
                    }
                    None => return Err(Failure::new("the session stopped", Exit::Interrupted)),
                }
            }
        }
    }

    /// `start` 第 4 步：订阅时没停稳，读到第一条 `Settled`（这一条不打印）。
    async fn read_first_settled(&mut self) -> Result<Status, Failure> {
        loop {
            match self.stream.next().await {
                Some(Ok(Update::Event { event })) => self.handle_event(&event),
                Some(Ok(Update::Progress { progress })) => {
                    self.print_update(&Update::Progress { progress });
                }
                Some(Ok(Update::Settled { status })) => {
                    let _ = self.printer.print(&Update::Settled {
                        status: status.clone(),
                    });
                    return Ok(status);
                }
                Some(Ok(Update::Lagged { resume_from })) => {
                    self.resubscribe(resume_from).await?;
                    if let Some(status) = self.stream.settled().cloned() {
                        let _ = self.printer.print(&Update::Settled {
                            status: status.clone(),
                        });
                        return Ok(status);
                    }
                }
                Some(Ok(_)) => {}
                Some(Err(error)) => return Err(errors::runtime(&error, Path::new(""))),
                None => return Err(Failure::new("the session stopped", Exit::Interrupted)),
            }
        }
    }

    /// 等停稳（`send`、`resume`、`cancel` 共用）：读到算数的 `Settled`；同时等停止信号（`11-cli.md#signals-rules`）。
    async fn wait_settled(&mut self) -> Result<Status, Failure> {
        loop {
            let item = {
                let update = self.stream.next();
                let signals_closed = self.signals_closed;
                let signals = &mut self.signals;
                let signal = async move {
                    if signals_closed {
                        std::future::pending::<io::Result<StopSignal>>().await
                    } else {
                        signals.next().await
                    }
                };
                tokio::select! {
                    biased;
                    s = signal => WaitItem::Signal(s),
                    u = update => WaitItem::Update(Box::new(u)),
                }
            };
            match item {
                WaitItem::Update(u) => match *u {
                    Some(Ok(Update::Event { event })) => {
                        self.handle_event(&event);
                    }
                    Some(Ok(Update::Progress { progress })) => {
                        self.print_update(&Update::Progress { progress });
                    }
                    Some(Ok(Update::Settled { status })) => {
                        if self.seen >= self.target {
                            self.status = status.clone();
                            self.print_update(&Update::Settled {
                                status: status.clone(),
                            });
                            self.cancel_sent = None;
                            return Ok(status);
                        }
                    }
                    Some(Ok(Update::Lagged { resume_from })) => {
                        self.resubscribe(resume_from).await?;
                        if let Some(status) = self.stream.settled().cloned() {
                            self.status = status.clone();
                            self.print_update(&Update::Settled {
                                status: status.clone(),
                            });
                            self.cancel_sent = None;
                            return Ok(status);
                        }
                    }
                    Some(Err(error)) => {
                        return Err(errors::runtime(&error, Path::new("")));
                    }
                    None => {
                        return Err(Failure::new("the session stopped", Exit::Interrupted));
                    }
                    Some(Ok(_)) => {}
                },
                WaitItem::Signal(Ok(signal)) => {
                    self.stopping = true;
                    self.signaled_in_last_wait = true;
                    self.handle_signal(signal).await?;
                }
                WaitItem::Signal(Err(_)) => {
                    self.signals_closed = true;
                }
            }
        }
    }

    /// 等停稳时收到停止信号：照 `11-cli.md#signals-rules` 直接调 `Session::cancel`，不另起一次等待。
    async fn handle_signal(&mut self, signal: StopSignal) -> Result<(), Failure> {
        let mode = match (self.cancel_sent, signal) {
            (Some(CancelMode::Now), _) => {
                let _ = self.sink.out.flush();
                let _ = self.sink.err.flush();
                std::process::exit(6);
            }
            (None, StopSignal::Interrupt) => CancelMode::Now,
            (None, StopSignal::Terminate) => CancelMode::Graceful,
            (Some(_), _) => CancelMode::Now,
        };
        match self.session.cancel(mode).await {
            Ok(seq) => {
                self.target = self.target.max(seq);
                self.cancel_sent = Some(mode);
                Ok(())
            }
            Err(CallError::Rejected(_)) => {
                self.cancel_sent = Some(mode);
                Ok(())
            }
            Err(CallError::Failed(error)) => Err(errors::runtime(&error, Path::new(""))),
        }
    }
}
