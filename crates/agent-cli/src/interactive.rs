//! 交互模式（第 7 节、C5）：按行读、流式打印、遇到要批准就问 y/n；Ctrl-C 一次是立刻停，再按一次退出。
//!
//! 读更新、发命令、停止信号都经 `Feed`；提示和批准提示经 `feed.sink()` 写。标准输入由这里自己读。

use std::io::{IsTerminal, Write};
use std::time::{Duration, Instant};

use agent_runtime::{
    BudgetKind, CallDecision, Decision, Json, ResumeCause, Seq, SessionId, Status, SuspendKind,
};
use tokio::io::{AsyncBufReadExt, BufReader, Stdin};

use crate::errors::Failure;
use crate::exit::Exit;
use crate::feed::Feed;
use crate::print;

/// 跑交互模式（C5、`11-cli.md#interactive`）：不进 A1–A7，由命令行自己的测试守着。`feed` 是 `run.rs` 开好的（续开且停在
/// 预算上又给了上限时，`run.rs` 已经用它续过预算）。
pub async fn run(mut feed: Feed) -> Exit {
    let id = feed.id().clone();
    let mut reader = BufReader::new(tokio::io::stdin());

    match feed.status().clone() {
        Status::Ended => {
            let line = format!("session '{}' has ended", id.0);
            Failure::new(line, Exit::Ended).write(&mut *feed.sink().err);
            return Exit::Ended;
        }
        Status::Suspended {
            reason: SuspendKind::Budget { kind },
        } => {
            print_budget_hint(&mut feed, &id, kind);
            return Exit::Budget;
        }
        Status::Suspended {
            reason: SuspendKind::Approval { of },
        } => match approval(&mut feed, &mut reader, of).await {
            ApprovalResult::Continue => {
                if let Some(exit) = after_settled(&mut feed, &mut reader, &id).await {
                    return exit;
                }
            }
            ApprovalResult::Exit(exit) => return exit,
        },
        Status::Idle | Status::Suspended { .. } | Status::Interrupted { .. } | Status::Running => {}
    }

    loop {
        match prompt_and_read(&mut feed, &mut reader).await {
            PromptResult::Exit(exit) => return exit,
            PromptResult::Again => {}
            PromptResult::Line(line) => {
                let before = feed.status().clone();
                if let Err(failure) = feed.send(&line).await {
                    failure.write(&mut *feed.sink().err);
                    return failure.exit;
                }
                if !feed.signaled_in_last_wait()
                    && matches!(
                        before,
                        Status::Suspended {
                            reason: SuspendKind::Paused
                        } | Status::Interrupted { .. }
                    )
                {
                    if let Err(failure) = feed.resume(ResumeCause::Continue).await {
                        failure.write(&mut *feed.sink().err);
                        return failure.exit;
                    }
                }
                if let Some(exit) = after_settled(&mut feed, &mut reader, &id).await {
                    return exit;
                }
            }
        }
    }
}

/// 解析一行 y/n 回答（C5：批准只有 y/n）；认不出返回 `None`，再问一次。
pub fn yes_no(line: &str) -> Option<bool> {
    match line.trim().to_ascii_lowercase().as_str() {
        "y" | "yes" => Some(true),
        "n" | "no" => Some(false),
        _ => None,
    }
}

/// 这一行算不算对批准提示的回答。终端上，提示刚出来就读到的是提前打的字。
pub fn counts_as_answer(is_terminal: bool, since_prompt: Duration) -> bool {
    !is_terminal || since_prompt >= Duration::from_millis(100)
}

enum LineRead {
    Eof,
    Error(std::io::Error),
    Signal,
    Bytes(Vec<u8>),
}

enum PromptResult {
    Exit(Exit),
    Again,
    Line(String),
}

enum ApprovalResult {
    Continue,
    Exit(Exit),
}

fn strip_line_ending(text: &str) -> &str {
    match text.strip_suffix('\n') {
        Some(text) => text.strip_suffix('\r').unwrap_or(text),
        None => text,
    }
}

fn print_budget_hint(feed: &mut Feed, id: &SessionId, kind: BudgetKind) {
    let line = match kind {
        BudgetKind::Steps => format!(
            "session '{}' stopped at its step limit; continue with --resume {} --continue --max-steps <n>",
            id.0, id.0
        ),
        BudgetKind::Cost => format!(
            "session '{}' stopped at its cost limit; continue with --resume {} --continue --max-cost <amount>",
            id.0, id.0
        ),
    };
    Failure::new(line, Exit::Budget).write(&mut *feed.sink().err);
}

async fn read_line(feed: &mut Feed, reader: &mut BufReader<Stdin>) -> LineRead {
    let mut buf = Vec::new();
    tokio::select! {
        result = reader.read_until(b'\n', &mut buf) => match result {
            Ok(0) => LineRead::Eof,
            Ok(_) => LineRead::Bytes(buf),
            Err(error) => LineRead::Error(error),
        },
        result = feed.stop_signal() => match result {
            Ok(_) | Err(_) => LineRead::Signal,
        },
    }
}

async fn prompt_and_read(feed: &mut Feed, reader: &mut BufReader<Stdin>) -> PromptResult {
    let _ = write!(feed.sink().out, "> ");
    let _ = feed.sink().out.flush();
    match read_line(feed, reader).await {
        LineRead::Eof | LineRead::Signal => PromptResult::Exit(Exit::from_status(feed.status())),
        LineRead::Error(error) => {
            Failure::new(format!("cannot read input: {error}"), Exit::Usage)
                .write(&mut *feed.sink().err);
            PromptResult::Exit(Exit::Usage)
        }
        LineRead::Bytes(bytes) => {
            let raw = match std::str::from_utf8(&bytes) {
                Ok(raw) => raw,
                Err(_) => {
                    Failure::new("input is not valid UTF-8", Exit::Usage)
                        .write(&mut *feed.sink().err);
                    return PromptResult::Again;
                }
            };
            let line = strip_line_ending(raw);
            if line.trim().is_empty() {
                return PromptResult::Again;
            }
            PromptResult::Line(line.to_string())
        }
    }
}

async fn approval(feed: &mut Feed, reader: &mut BufReader<Stdin>, of: Seq) -> ApprovalResult {
    let asks = feed.asks(of).to_vec();
    let is_terminal = std::io::stdin().is_terminal();
    let mut decisions = Vec::with_capacity(asks.len());
    for ask in &asks {
        let (name, args) = match feed.tool_call(&ask.call) {
            Some((name, args)) => (name.to_string(), args.clone()),
            None => ("unknown".to_string(), Json::Null),
        };
        let text = print::approval_prompt(&ask.call, &name, &args, &ask.reason);
        let _ = write!(feed.sink().out, "{text}");

        let approved = loop {
            let _ = write!(feed.sink().out, "approve? [y/n] ");
            let _ = feed.sink().out.flush();
            let prompted = Instant::now();
            match read_line(feed, reader).await {
                LineRead::Eof | LineRead::Signal => return ApprovalResult::Exit(Exit::Approval),
                LineRead::Error(error) => {
                    Failure::new(format!("cannot read input: {error}"), Exit::Usage)
                        .write(&mut *feed.sink().err);
                    return ApprovalResult::Exit(Exit::Usage);
                }
                LineRead::Bytes(bytes) => {
                    let line = match std::str::from_utf8(&bytes) {
                        Ok(text) => strip_line_ending(text),
                        Err(_) => {
                            Failure::new("input is not valid UTF-8", Exit::Usage)
                                .write(&mut *feed.sink().err);
                            continue;
                        }
                    };
                    match yes_no(line) {
                        Some(value) if counts_as_answer(is_terminal, prompted.elapsed()) => {
                            break value
                        }
                        _ => continue,
                    }
                }
            }
        };
        decisions.push(CallDecision {
            call: ask.call.clone(),
            decision: if approved {
                Decision::Approve { edited_args: None }
            } else {
                Decision::Reject { note: None }
            },
        });
    }

    match feed.resume(ResumeCause::Approval { of, decisions }).await {
        Ok(_) => ApprovalResult::Continue,
        Err(failure) => {
            failure.write(&mut *feed.sink().err);
            ApprovalResult::Exit(failure.exit)
        }
    }
}

async fn after_settled(
    feed: &mut Feed,
    reader: &mut BufReader<Stdin>,
    id: &SessionId,
) -> Option<Exit> {
    loop {
        match feed.status().clone() {
            Status::Idle
            | Status::Suspended {
                reason: SuspendKind::Paused,
            }
            | Status::Interrupted { .. } => return None,
            Status::Suspended {
                reason: SuspendKind::Approval { of },
            } => match approval(feed, reader, of).await {
                ApprovalResult::Continue => {}
                ApprovalResult::Exit(exit) => return Some(exit),
            },
            Status::Suspended {
                reason: SuspendKind::Budget { kind },
            } => {
                print_budget_hint(feed, id, kind);
                return Some(Exit::Budget);
            }
            Status::Ended => return Some(Exit::Ended),
            Status::Running => return Some(Exit::from_status(feed.status())),
        }
    }
}
