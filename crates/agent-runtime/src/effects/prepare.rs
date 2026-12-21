//! `Prepare` 的执行器（3.5、T2、T2b、R7、R21）：跑钩子 1 和压缩器。

use std::sync::{Arc, Mutex};
use std::time::Duration;

use agent_kernel::{
    Compaction, Effect, Event, EventBody, InboundDraft, Input, Labels, Origin, Seq, Usage,
};

use crate::effect_ctx::EffectCtx;
use crate::guard::{guarded, GuardFail};
use crate::handles::lock_unpoisoned;
use crate::ingest::{ingest, IngestError};
use crate::traits::{CompactCtx, ContentSource, HookCtx};

/// 跑钩子 1（按顺序拼接，R6）和压缩器，回 `Prepared` 或 `PrepareFailed`（钩子 1、压缩器出错或超时，R7）。
pub async fn prepare(ctx: EffectCtx, effect: Effect) -> Input {
    let Effect::Prepare { epoch, force, cuts } = effect else {
        unreachable!("prepare: not a Prepare effect");
    };
    let start = tokio::time::Instant::now();
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!("effect start prepare epoch={epoch}"));
    }

    let input = {
        let known_usage: Arc<Mutex<Option<Usage>>> = Arc::new(Mutex::new(None));
        let work = run_work(&ctx, epoch, force, &cuts, &known_usage);
        tokio::pin!(work);
        tokio::select! {
            input = &mut work => input,
            _ = ctx.cancel.cancelled() => {
                match tokio::time::timeout(Duration::from_millis(ctx.abort_grace_ms), &mut work).await {
                    Ok(input) => input,
                    Err(_) => Input::PrepareFailed {
                        epoch,
                        message: "cancelled".to_string(),
                        usage: lock_unpoisoned(&known_usage).clone(),
                    },
                }
            }
        }
    };

    if let Some(diagnostics) = &ctx.diagnostics {
        let kind = match &input {
            Input::Prepared { .. } => "Prepared",
            _ => "PrepareFailed",
        };
        let ms = start.elapsed().as_millis();
        diagnostics.line(&format!(
            "effect done prepare epoch={epoch} -> {kind} in {ms} ms"
        ));
    }
    input
}

/// 第 3–7 步：压缩、钩子 1、注入的内容过内容入口。这份 future 丢掉时，`guarded` 会中止在跑的外来代码；
/// 压缩拿到的用量要先记到 `known_usage`，取消宽限到了也能带走。
async fn run_work(
    ctx: &EffectCtx,
    epoch: Seq,
    force: bool,
    cuts: &[Seq],
    known_usage: &Arc<Mutex<Option<Usage>>>,
) -> Input {
    let cctx = CompactCtx {
        session: ctx.session.clone(),
        cuts: cuts.to_vec(),
        force,
        view: crate::effects::model::messages(ctx, ctx.state.last_seq),
        usage: find_usage(&ctx.log),
        model: (ctx.model_caller)(ctx.cancel.clone()),
    };

    // 压缩（第 4 步）。
    let (compaction, usage) = match guard_compact(ctx, epoch, cctx).await {
        Ok((compaction, usage)) => (compaction, usage),
        Err(failed) => return failed,
    };
    *lock_unpoisoned(known_usage) = usage.clone();

    // 钩子 1（第 5 步）。
    let injected = match run_hooks(ctx, epoch, usage.clone()).await {
        Ok(injected) => injected,
        Err(failed) => return failed,
    };

    // 注入的内容过内容入口（第 6 步）。
    match ingest_injected(ctx, epoch, usage.clone(), injected).await {
        Ok(injected) => Input::Prepared {
            epoch,
            force,
            injected,
            compaction,
            usage,
        },
        Err(failed) => failed,
    }
}

/// 调压缩器（第 4 步），回 `(compaction, usage)`；出错回 `PrepareFailed`。
async fn guard_compact(
    ctx: &EffectCtx,
    epoch: Seq,
    cctx: CompactCtx,
) -> Result<(Option<Compaction>, Option<Usage>), Input> {
    let compactor = ctx.compactor.clone();
    match guarded(async move { compactor.maybe_compact(&cctx).await }, None).await {
        Ok(Ok(Some(draft))) => Ok((
            Some(Compaction {
                upto: draft.upto,
                summary: draft.summary,
                labels: Labels::new(),
            }),
            draft.usage,
        )),
        Ok(Ok(None)) => Ok((None, None)),
        Ok(Err(error)) => Err(Input::PrepareFailed {
            epoch,
            message: format!("compaction failed: {}", error.message),
            usage: error.usage,
        }),
        Err(GuardFail::Panicked { message }) => Err(Input::PrepareFailed {
            epoch,
            message: format!("the compactor panicked: {message}"),
            usage: None,
        }),
        Err(GuardFail::TimedOut) => {
            unreachable!("prepare: guarded(compact, None) cannot time out")
        }
        Err(GuardFail::Cancelled) => Err(Input::PrepareFailed {
            epoch,
            message: "the runtime is shutting down".to_string(),
            usage: None,
        }),
    }
}

/// 从日志末尾往前找第一条 `call` 为 `None` 的 `Usage` 事件；先碰到 `Compacted` 就停，算没有（R21、T2）。
fn find_usage(log: &[Event]) -> Option<Usage> {
    for event in log.iter().rev() {
        match &event.body {
            EventBody::Compacted { .. } => return None,
            EventBody::Usage(usage) if usage.call.is_none() => return Some(usage.clone()),
            _ => {}
        }
    }
    None
}

/// 钩子 1：按扩展顺序注入，`origin` 换成扩展名；出错回 `PrepareFailed`（R6、R7）。
async fn run_hooks(
    ctx: &EffectCtx,
    epoch: Seq,
    usage: Option<Usage>,
) -> Result<Vec<InboundDraft>, Input> {
    let mut injected: Vec<InboundDraft> = Vec::new();
    let hook_ctx = HookCtx {
        session: ctx.session.clone(),
        state: ctx.state.clone(),
        env: ctx.env.clone(),
    };
    for slot in ctx.extensions.iter() {
        let name = slot.name.clone();
        let timeout_ms = slot.timeout_ms;
        let ext = slot.ext.clone();
        let hook_ctx = hook_ctx.clone();
        let began = tokio::time::Instant::now();
        let result = guarded(
            async move { ext.before_model(&hook_ctx).await },
            Some(Duration::from_millis(timeout_ms)),
        )
        .await;
        match result {
            Ok(Ok(drafts)) => {
                hook_ok(ctx, &name, began);
                for mut draft in drafts {
                    draft.origin = Origin::Extension { name: name.clone() };
                    injected.push(draft);
                }
            }
            Ok(Err(error)) => {
                let reason = error.message.clone();
                hook_failed(ctx, &name, began, &reason);
                return Err(Input::PrepareFailed {
                    epoch,
                    message: format!("extension {name}: before_model failed: {}", error.message),
                    usage,
                });
            }
            Err(GuardFail::Panicked { message }) => {
                let reason = format!("panicked: {message}");
                hook_failed(ctx, &name, began, &reason);
                return Err(Input::PrepareFailed {
                    epoch,
                    message: format!("extension {name}: before_model panicked: {message}"),
                    usage,
                });
            }
            Err(GuardFail::TimedOut) => {
                let reason = format!("timed out after {timeout_ms} ms");
                hook_failed(ctx, &name, began, &reason);
                return Err(Input::PrepareFailed {
                    epoch,
                    message: format!(
                        "extension {name}: before_model timed out after {timeout_ms} ms"
                    ),
                    usage,
                });
            }
            Err(GuardFail::Cancelled) => {
                hook_failed(ctx, &name, began, "the runtime is shutting down");
                return Err(Input::PrepareFailed {
                    epoch,
                    message: format!(
                        "extension {name}: before_model failed: the runtime is shutting down"
                    ),
                    usage,
                });
            }
        }
    }
    Ok(injected)
}

/// 注入的内容过内容入口（第 6 步，RT9）；出错回 `PrepareFailed`。
async fn ingest_injected(
    ctx: &EffectCtx,
    epoch: Seq,
    usage: Option<Usage>,
    mut injected: Vec<InboundDraft>,
) -> Result<Vec<InboundDraft>, Input> {
    for draft in injected.iter_mut() {
        match ingest(
            ctx,
            ContentSource::Inbound {
                origin: draft.origin.clone(),
            },
            std::mem::take(&mut draft.content),
        )
        .await
        {
            Ok(content) => draft.content = content,
            Err(IngestError::Withheld { message }) => {
                return Err(Input::PrepareFailed {
                    epoch,
                    message,
                    usage,
                });
            }
            Err(IngestError::Store(error)) => {
                return Err(Input::PrepareFailed {
                    epoch,
                    message: format!("storage error: {error:?}"),
                    usage,
                });
            }
        }
    }
    Ok(injected)
}

/// 钩子 1 成功的诊断行。
fn hook_ok(ctx: &EffectCtx, name: &str, began: tokio::time::Instant) {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "hook {name} before_model ok in {} ms",
            began.elapsed().as_millis()
        ));
    }
}

/// 钩子 1 出错的诊断行；`reason` 是 spec `#hooks` 表右列的文字。
fn hook_failed(ctx: &EffectCtx, name: &str, began: tokio::time::Instant, reason: &str) {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "hook {name} before_model failed in {} ms: {reason}",
            began.elapsed().as_millis()
        ));
    }
}
