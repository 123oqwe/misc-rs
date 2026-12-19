//! `Gate` 的执行器（3.5、T5、W、R11、RT12）：每个调用先 `inspect`，再过钩子 2。

use std::time::Duration;

use agent_kernel::{
    Block, CallId, CallInfo, Concurrency, Decision, Effect, Event, EventBody, GateItem,
    GateOutcome, Input, Json, ResumeCause, Seq, StopReason,
};

use crate::effect_ctx::EffectCtx;
use crate::guard::{guarded, GuardFail};
use crate::runtime::AskMode;
use crate::traits::{CallView, HookCtx, Verdict};

/// 对每个没开始的调用：查工具、`inspect`（不合法答 `Invalid`，R11、RT12），再过钩子 2 取最严（R6、RT4），回 `Gated`。
pub async fn gate(ctx: EffectCtx, effect: Effect) -> Input {
    let Effect::Gate {
        epoch,
        calls,
        approved,
    } = effect
    else {
        unreachable!("gate: not a Gate effect");
    };
    let start = tokio::time::Instant::now();
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "effect start gate epoch={epoch} calls={}",
            calls.len()
        ));
    }

    let input = {
        let work = run_work(&ctx, epoch, &calls, &approved);
        tokio::pin!(work);
        tokio::select! {
            input = &mut work => input,
            _ = ctx.cancel.cancelled() => {
                match tokio::time::timeout(Duration::from_millis(ctx.abort_grace_ms), &mut work).await {
                    Ok(input) => input,
                    Err(_) => Input::Gated {
                        epoch,
                        outcomes: calls
                            .iter()
                            .map(|call| GateItem {
                                call: call.clone(),
                                outcome: GateOutcome::Invalid {
                                    error: "cancelled".to_string(),
                                },
                            })
                            .collect(),
                    },
                }
            }
        }
    };

    if let Some(diagnostics) = &ctx.diagnostics {
        let ms = start.elapsed().as_millis();
        diagnostics.line(&format!(
            "effect done gate epoch={epoch} calls={} -> Gated in {ms} ms",
            calls.len()
        ));
    }
    input
}

/// 第 3 步：按顺序算出全部调用的结果，回 `Gated`。
async fn run_work(ctx: &EffectCtx, epoch: Seq, calls: &[CallId], approved: &[CallId]) -> Input {
    let mut outcomes = Vec::with_capacity(calls.len());
    for call in calls {
        outcomes.push(GateItem {
            call: call.clone(),
            outcome: gate_one(ctx, call, approved).await,
        });
    }
    Input::Gated { epoch, outcomes }
}

/// 第 3 步里对一个调用：找调用、查工具和参数、`inspect`、解析路径、换 `Keyed` 键、过钩子 2、汇总。
async fn gate_one(ctx: &EffectCtx, call: &CallId, approved: &[CallId]) -> GateOutcome {
    let Some(found) = find_call(&ctx.log, call) else {
        return GateOutcome::Invalid {
            error: format!("unknown call: {}", call.0),
        };
    };
    let Some(slot) = ctx.tools.get(&found.name) else {
        return GateOutcome::Invalid {
            error: format!("unknown tool: {}", found.name),
        };
    };
    if !found.edited && found.raw.is_some() {
        return match found.stop {
            StopReason::MaxTokens => GateOutcome::Invalid {
                error: "the output hit the token limit before the arguments were complete; send the call again in smaller pieces".to_string(),
            },
            _ => GateOutcome::Invalid {
                error: "the arguments are not valid JSON".to_string(),
            },
        };
    }
    let tool = slot.tool.clone();
    let args = found.args.clone();
    let info = match guarded(async move { tool.inspect(&args) }, None).await {
        Ok(Ok(info)) => info,
        Ok(Err(text)) => {
            return GateOutcome::Invalid { error: text };
        }
        Err(GuardFail::Panicked { message }) => {
            return GateOutcome::Invalid {
                error: format!("the tool panicked while checking the arguments: {message}"),
            };
        }
        Err(GuardFail::TimedOut) => unreachable!("gate: inspect has no timeout"),
        Err(GuardFail::Cancelled) => {
            return GateOutcome::Invalid {
                error: "the runtime is shutting down".to_string(),
            };
        }
    };
    let original_paths: Vec<String> = info.paths.iter().map(|p| p.path.clone()).collect();
    let info = match resolve_paths(ctx, info) {
        Ok(info) => info,
        Err(error) => {
            return GateOutcome::Invalid { error };
        }
    };
    let info = rewrite_key(info, &original_paths);
    match hooks(ctx, call, &found.name, &found.args, &info).await {
        HookOutcome::Deny(reason) => GateOutcome::Deny { reason },
        HookOutcome::Verdicts { allows, asks } => {
            summarize(ctx, call, approved, &info, allows, asks)
        }
    }
}

/// 钩子 2 的汇总结果：要么已定 `Deny`，要么是一串 `Allow`/`Ask` 的理由。
enum HookOutcome {
    Deny(String),
    Verdicts {
        allows: Vec<String>,
        asks: Vec<String>,
    },
}

/// 第 3.5 步：按扩展顺序过钩子 2；`Deny` 和出错不再调后面的（R6、R7）。
async fn hooks(
    ctx: &EffectCtx,
    call: &CallId,
    name: &str,
    args: &Json,
    info: &CallInfo,
) -> HookOutcome {
    let hook_ctx = HookCtx {
        session: ctx.session.clone(),
        state: ctx.state.clone(),
        env: ctx.env.clone(),
    };
    let view = CallView {
        call: call.clone(),
        name: name.to_string(),
        args: args.clone(),
        info: info.clone(),
    };
    let mut allows = Vec::new();
    let mut asks = Vec::new();
    for slot in ctx.extensions.iter() {
        let ext = slot.ext.clone();
        let timeout = Duration::from_millis(slot.timeout_ms);
        let hook_ctx = hook_ctx.clone();
        let view = view.clone();
        let began = tokio::time::Instant::now();
        let result = guarded(
            async move { ext.before_tool(&hook_ctx, &view).await },
            Some(timeout),
        )
        .await;
        match result {
            Ok(Ok(verdict)) => {
                hook_ok(ctx, &slot.name, began);
                match verdict {
                    Verdict::Allow { reason } => allows.push(reason),
                    Verdict::Ask { reason } => asks.push(reason),
                    Verdict::Deny { reason } => return HookOutcome::Deny(reason),
                }
            }
            Ok(Err(error)) => {
                hook_failed(ctx, &slot.name, began, &error.message);
                return HookOutcome::Deny(format!(
                    "extension {}: before_tool failed: {}",
                    slot.name, error.message
                ));
            }
            Err(GuardFail::Panicked { message }) => {
                hook_failed(ctx, &slot.name, began, &format!("panicked: {message}"));
                return HookOutcome::Deny(format!(
                    "extension {}: before_tool panicked: {message}",
                    slot.name
                ));
            }
            Err(GuardFail::TimedOut) => {
                hook_failed(
                    ctx,
                    &slot.name,
                    began,
                    &format!("timed out after {} ms", slot.timeout_ms),
                );
                return HookOutcome::Deny(format!(
                    "extension {}: before_tool timed out after {} ms",
                    slot.name, slot.timeout_ms
                ));
            }
            Err(GuardFail::Cancelled) => {
                hook_failed(ctx, &slot.name, began, "the runtime is shutting down");
                return HookOutcome::Deny(format!(
                    "extension {}: before_tool failed: the runtime is shutting down",
                    slot.name
                ));
            }
        }
    }
    HookOutcome::Verdicts { allows, asks }
}

/// 钩子 2 成功的诊断行。
fn hook_ok(ctx: &EffectCtx, name: &str, began: tokio::time::Instant) {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "hook {name} before_tool ok in {} ms",
            began.elapsed().as_millis()
        ));
    }
}

/// 钩子 2 出错的诊断行；`reason` 是 spec `#hooks` 表右列的文字。
fn hook_failed(ctx: &EffectCtx, name: &str, began: tokio::time::Instant, reason: &str) {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "hook {name} before_tool failed in {} ms: {reason}",
            began.elapsed().as_millis()
        ));
    }
}

/// 第 3.6 步：没有 `Deny` 时按 `Ask`/`Allow` 汇总。
fn summarize(
    ctx: &EffectCtx,
    call: &CallId,
    approved: &[CallId],
    info: &CallInfo,
    allows: Vec<String>,
    asks: Vec<String>,
) -> GateOutcome {
    if !asks.is_empty() {
        let reason = join(&asks);
        if approved.contains(call) {
            GateOutcome::Allow {
                info: info.clone(),
                reason,
            }
        } else if ctx.ask == AskMode::Deny {
            GateOutcome::Deny {
                reason: "approval is not available in this session".to_string(),
            }
        } else {
            GateOutcome::Ask {
                reason,
                summary: info.summary.clone(),
            }
        }
    } else {
        GateOutcome::Allow {
            info: info.clone(),
            reason: join(&allows),
        }
    }
}

/// 理由串：按顺序用 `; ` 连起来，空串跳过。
fn join(reasons: &[String]) -> String {
    reasons
        .iter()
        .filter(|reason| !reason.is_empty())
        .cloned()
        .collect::<Vec<_>>()
        .join("; ")
}

/// 第 3.3 步：逐个解析路径，换成规范路径的文字；报错就停。
fn resolve_paths(ctx: &EffectCtx, mut info: CallInfo) -> Result<CallInfo, String> {
    for access in &mut info.paths {
        match ctx.env.resolve(&access.path, access.access) {
            Ok(path) => match path.to_str() {
                Some(text) => access.path = text.to_string(),
                None => {
                    return Err(format!(
                        "the resolved path is not valid UTF-8: {}",
                        path.to_string_lossy()
                    ));
                }
            },
            Err(error) => return Err(error.to_string()),
        }
    }
    Ok(info)
}

/// 第 3.4 步：`Keyed` 的键和某个路径原文逐字节相同时，换成那个路径的规范路径再小写。
fn rewrite_key(mut info: CallInfo, original_paths: &[String]) -> CallInfo {
    let Concurrency::Keyed { key } = &info.concurrency else {
        return info;
    };
    let Some(index) = original_paths.iter().position(|p| p == key) else {
        return info;
    };
    let canonical = info.paths[index].path.to_lowercase();
    let Concurrency::Keyed { key } = &mut info.concurrency else {
        unreachable!();
    };
    *key = canonical;
    info
}

/// `find_call` 找到的调用（本文件和 `Exec` 执行器用）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) struct FoundCall {
    /// 工具名：`ToolCall.name`。
    pub(crate) name: String,
    /// 有效参数：批准人改过的参数（见 `edited`），没改过就是 `ToolCall.args`。
    pub(crate) args: Json,
    /// `ToolCall.raw`：有值表示模型给的参数不是合法 JSON，这里是原文。
    pub(crate) raw: Option<String>,
    /// 参数被批准人改过：这条助手消息之后的 `Resumed{cause: Approval{decisions}}` 里有对这个调用的
    /// `Approve{edited_args: Some(a)}`，`args` 是最后一个的 `a`。
    pub(crate) edited: bool,
    /// 含这个调用的那条 `AssistantMessage` 的 `stop`。
    pub(crate) stop: StopReason,
}

/// 在日志里找调用（spec `05-runtime-driver.md#gate` 第 3.1 步）：含 `ToolCall{id == call}` 的 `AssistantMessage`，
/// 有效参数取它之后的 `Resumed{cause: Approval{decisions}}` 里对这个调用的最后一个 `Approve{edited_args: Some(a)}`。
/// 找不到这个调用是 `None`。只按事件种类找，不按下标取（不假定 `log[i]` 的 seq 是 `i + 1`）。
pub(crate) fn find_call(log: &[Event], call: &CallId) -> Option<FoundCall> {
    let mut found = None;
    for event in log {
        if found.is_none() {
            if let EventBody::AssistantMessage { content, stop, .. } = &event.body {
                if let Some(Block::ToolCall {
                    name, args, raw, ..
                }) = content
                    .iter()
                    .find(|block| matches!(block, Block::ToolCall { id, .. } if id == call))
                {
                    found = Some(FoundCall {
                        name: name.clone(),
                        args: args.clone(),
                        raw: raw.clone(),
                        edited: false,
                        stop: *stop,
                    });
                }
            }
        } else if let EventBody::Resumed {
            cause: ResumeCause::Approval { decisions, .. },
        } = &event.body
        {
            for decision in decisions {
                if &decision.call == call {
                    if let Decision::Approve {
                        edited_args: Some(args),
                    } = &decision.decision
                    {
                        if let Some(fc) = &mut found {
                            fc.args = args.clone();
                            fc.edited = true;
                        }
                    }
                }
            }
        }
    }
    found
}
