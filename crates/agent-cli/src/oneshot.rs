//! 一次性运行（第 7 节、C2–C4、G6、`11-cli.md#oneshot`）：`-p`、`--continue`、`--approve`、`--reject`、`--end`，跑到停稳就
//! 按状态退出。命令都经 `Feed` 发；提示、批准提示、报错都经 `feed.sink()` 写，不直接碰 stdout、stderr。

use std::io::Write;

use agent_runtime::{
    BudgetKind, CallDecision, CancelMode, Decision, Limits, ResumeCause, Status, SuspendKind,
    Update,
};

use crate::args::Args;
use crate::errors::Failure;
use crate::exit::Exit;
use crate::feed::Feed;
use crate::print;

/// 跑一次性流程（`11-cli.md#oneshot` 第 1 到 6 步），返回退出码。`fresh`：会话是这次运行新开的（走的是 `start`）。
pub async fn run(mut feed: Feed, args: &Args, fresh: bool) -> Exit {
    let id = feed.id().clone();
    let s0 = feed.status().clone();
    let mut sent = false;
    let mut budget_sent = false;

    if args.end && !feed.stopping() {
        return match cancel_with(&mut feed, CancelMode::End, &mut sent).await {
            Ok(status) => Exit::from_status(&status),
            Err(exit) => exit,
        };
    }

    if args.continue_ && !feed.stopping() {
        match &s0 {
            Status::Suspended {
                reason: SuspendKind::Paused,
            }
            | Status::Interrupted { .. } => {
                if let Err(exit) = resume_with(&mut feed, ResumeCause::Continue, &mut sent).await {
                    return exit;
                }
            }
            Status::Suspended {
                reason: SuspendKind::Budget { .. },
            } => {
                if let Some(limits) = budget_limits(args, feed.limits()) {
                    budget_sent = true;
                    if let Err(exit) =
                        resume_with(&mut feed, ResumeCause::Budget { limits }, &mut sent).await
                    {
                        return exit;
                    }
                }
            }
            Status::Suspended {
                reason: SuspendKind::Approval { .. },
            }
            | Status::Running => {}
            Status::Idle => {
                let line = format!("session '{}' has nothing to continue", id.0);
                Failure::new(line, Exit::Idle).write(&mut *feed.sink().err);
                return finish(&mut feed, sent, Exit::Idle);
            }
            Status::Ended => {
                let line = format!("session '{}' has ended", id.0);
                Failure::new(line, Exit::Ended).write(&mut *feed.sink().err);
                return finish(&mut feed, sent, Exit::Ended);
            }
        }
    }

    if let Some(prompt) = &args.prompt {
        if !feed.stopping() {
            if let Err(exit) = send_with(&mut feed, prompt, &mut sent).await {
                return exit;
            }
            if !feed.stopping() {
                match &s0 {
                    Status::Suspended {
                        reason: SuspendKind::Paused,
                    }
                    | Status::Interrupted { .. } => {
                        if let Err(exit) =
                            resume_with(&mut feed, ResumeCause::Continue, &mut sent).await
                        {
                            return exit;
                        }
                    }
                    Status::Suspended {
                        reason: SuspendKind::Budget { .. },
                    } => {
                        if let Some(limits) = budget_limits(args, feed.limits()) {
                            budget_sent = true;
                            if let Err(exit) =
                                resume_with(&mut feed, ResumeCause::Budget { limits }, &mut sent)
                                    .await
                            {
                                return exit;
                            }
                        }
                    }
                    _ => {}
                }
            }
        }
    }

    if !feed.stopping() {
        if let Some(n) = args.approve.or(args.reject) {
            let approve = args.approve.is_some();
            match feed.status().clone() {
                Status::Suspended {
                    reason: SuspendKind::Approval { of },
                } => {
                    if of == n {
                        let cause = ResumeCause::Approval {
                            of,
                            decisions: decisions(&feed, of, approve),
                        };
                        if let Err(exit) = resume_with(&mut feed, cause, &mut sent).await {
                            return exit;
                        }
                    } else {
                        let line = format!(
                            "session '{}' is waiting for approval at seq {of}, not {n}",
                            id.0
                        );
                        Failure::new(line, Exit::Approval).write(&mut *feed.sink().err);
                        return finish(&mut feed, sent, Exit::Approval);
                    }
                }
                other => {
                    let line = format!("session '{}' is not waiting for approval", id.0);
                    let exit = Exit::from_status(&other);
                    Failure::new(line, exit).write(&mut *feed.sink().err);
                    return finish(&mut feed, sent, exit);
                }
            }
        }
    }

    loop {
        if feed.stopping() || fresh || budget_sent {
            break;
        }
        match feed.status().clone() {
            Status::Suspended {
                reason: SuspendKind::Budget { .. },
            } => match budget_limits(args, feed.limits()) {
                Some(limits) => {
                    budget_sent = true;
                    if let Err(exit) =
                        resume_with(&mut feed, ResumeCause::Budget { limits }, &mut sent).await
                    {
                        return exit;
                    }
                }
                None => break,
            },
            _ => break,
        }
    }

    let last = feed.status().clone();
    if !feed.sink().json {
        print_hint(&mut feed, &id, &last);
    }
    finish(&mut feed, sent, Exit::from_status(&last))
}

/// 续预算用的新上限（C3、T13）：`--max-steps`、`--max-cost` 都没写是 `None`；否则写了的那一项用新值（`--max-cost` 经
/// `args::cost_micros` 换算），没写的那一项沿用 `current`（日志里现在的上限），不会变成不限。新的上限是绝对值。
pub fn budget_limits(args: &Args, current: &Limits) -> Option<Limits> {
    if args.max_steps.is_none() && args.max_cost.is_none() {
        return None;
    }
    let max_steps = args.max_steps.or(current.max_steps);
    let max_cost_micros = match &args.max_cost {
        Some(text) => match crate::args::cost_micros(text) {
            Ok(value) => Some(value),
            Err(_) => current.max_cost_micros,
        },
        None => current.max_cost_micros,
    };
    Some(Limits {
        max_steps,
        max_cost_micros,
    })
}

async fn send_with(feed: &mut Feed, text: &str, sent: &mut bool) -> Result<Status, Exit> {
    *sent = true;
    match feed.send(text).await {
        Ok(status) => Ok(status),
        Err(failure) => Err(write_failure(feed, failure)),
    }
}

async fn resume_with(feed: &mut Feed, cause: ResumeCause, sent: &mut bool) -> Result<Status, Exit> {
    *sent = true;
    match feed.resume(cause).await {
        Ok(status) => Ok(status),
        Err(failure) => Err(write_failure(feed, failure)),
    }
}

async fn cancel_with(feed: &mut Feed, mode: CancelMode, sent: &mut bool) -> Result<Status, Exit> {
    *sent = true;
    match feed.cancel(mode).await {
        Ok(status) => Ok(status),
        Err(failure) => Err(write_failure(feed, failure)),
    }
}

fn write_failure(feed: &mut Feed, failure: Failure) -> Exit {
    failure.write(&mut *feed.sink().err);
    failure.exit
}

fn decisions(feed: &Feed, of: agent_runtime::Seq, approve: bool) -> Vec<CallDecision> {
    feed.asks(of)
        .iter()
        .map(|ask| CallDecision {
            call: ask.call.clone(),
            decision: if approve {
                Decision::Approve { edited_args: None }
            } else {
                Decision::Reject { note: None }
            },
        })
        .collect()
}

fn print_hint(feed: &mut Feed, id: &agent_runtime::SessionId, status: &Status) {
    match status {
        Status::Suspended {
            reason: SuspendKind::Approval { of },
        } => {
            let asks = feed.asks(*of).to_vec();
            for ask in &asks {
                let (name, args) = match feed.tool_call(&ask.call) {
                    Some((name, args)) => (name.to_string(), args.clone()),
                    None => ("unknown".to_string(), agent_runtime::Json::Null),
                };
                let text = print::approval_prompt(&ask.call, &name, &args, &ask.reason);
                let _ = write!(feed.sink().out, "{text}");
            }
            let line = format!(
                "waiting for approval at seq {of}; continue with --resume {} --approve {of} or --reject {of}",
                id.0
            );
            Failure::new(line, Exit::Approval).write(&mut *feed.sink().err);
        }
        Status::Suspended {
            reason: SuspendKind::Paused,
        } => {
            let line = format!(
                "session '{}' is paused; continue with --resume {} --continue",
                id.0, id.0
            );
            Failure::new(line, Exit::Paused).write(&mut *feed.sink().err);
        }
        Status::Suspended {
            reason: SuspendKind::Budget { kind },
        } => {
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
        Status::Interrupted { .. } => {
            let line = format!(
                "session '{}' was interrupted; continue with --resume {} --continue",
                id.0, id.0
            );
            Failure::new(line, Exit::Interrupted).write(&mut *feed.sink().err);
        }
        Status::Idle | Status::Ended | Status::Running => {}
    }
}

fn finish(feed: &mut Feed, sent: bool, exit: Exit) -> Exit {
    if !sent && feed.sink().json {
        let line = print::json_line(&Update::Settled {
            status: feed.status().clone(),
        });
        let _ = writeln!(feed.sink().out, "{line}");
    }
    exit
}
