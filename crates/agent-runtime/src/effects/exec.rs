//! `Exec` 的执行器（3.5、T7、R10、R14、VW8）：跑工具，结果经内容入口落盘。

use std::sync::{Arc, Mutex};
use std::time::Duration;

use agent_kernel::{
    Block, CallId, Effect, GoneReason, Input, Progress, ToolOutcome, Update, Usage,
};
use tokio::sync::broadcast;

use crate::effect_ctx::EffectCtx;
use crate::effects::gate::find_call;
use crate::guard::{guarded, GuardFail};
use crate::handles::{lock_unpoisoned, Blobs, ProgressReceiver, ProgressSink};
use crate::ingest::{ingest, IngestError};
use crate::traits::{ContentSource, StoreError, ToolCtx};

/// 跑一个调用（`ToolStarted` 已落盘，I1），结果经 `ingest` 处理后回 `ToolDone`；被中止、宽限期到了回 `Unknown`（R10、RT10）。
pub async fn exec(ctx: EffectCtx, effect: Effect) -> Input {
    let Effect::Exec { call } = effect else {
        unreachable!("exec: not an Exec effect");
    };
    let start = tokio::time::Instant::now();
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!("effect start exec call={}", call.0));
    }

    let Some(found) = find_call(&ctx.log, &call) else {
        let outcome = ToolOutcome::Error {
            content: vec![Block::Text {
                text: format!("unknown call: {}", call.0),
            }],
        };
        return finish(&ctx, call, outcome, None, start);
    };
    let Some(slot) = ctx.tools.get(&found.name) else {
        let outcome = ToolOutcome::Error {
            content: vec![Block::Text {
                text: format!("unknown tool: {}", found.name),
            }],
        };
        return finish(&ctx, call, outcome, None, start);
    };
    let tool = slot.tool.clone();
    let emit = slot.emit.clone();

    let (progress_sink, mut progress_rx) = if ctx.redacts {
        (ProgressSink::channel(1).0, None)
    } else {
        let (sink, rx) = ProgressSink::channel(256);
        (sink, Some(rx))
    };
    let tool_ctx = ToolCtx {
        session: ctx.session.clone(),
        call: call.clone(),
        env: ctx.env.clone(),
        blobs: Blobs::new(ctx.store.clone(), ctx.session.clone()),
        cancel: ctx.cancel.clone(),
        progress: progress_sink,
        emit,
        rt: ctx.rt.clone(),
        usage: Arc::new(Mutex::new(None)),
    };
    let usage = tool_ctx.usage.clone();

    let args = found.args.clone();
    let work = guarded(async move { tool.run(tool_ctx, args).await }, None);
    tokio::pin!(work);

    let grace = Duration::from_millis(ctx.abort_grace_ms);
    let updates = ctx.updates.clone();

    let outcome: ToolOutcome = {
        let guarded_result = loop {
            tokio::select! {
                biased;
                result = &mut work => {
                    drain_progress(&mut progress_rx, &updates, &call).await;
                    break Some(result);
                }
                _ = ctx.cancel.cancelled() => {
                    match tokio::time::timeout(grace, &mut work).await {
                        Ok(result) => {
                            drain_progress(&mut progress_rx, &updates, &call).await;
                            break Some(result);
                        }
                        Err(_) => break None,
                    }
                }
                maybe = recv_progress(&mut progress_rx) => {
                    match maybe {
                        Some(text) => forward_progress(&updates, &call, text),
                        None => progress_rx = None,
                    }
                }
            }
        };
        match guarded_result {
            None => ToolOutcome::Unknown {
                note: format!(
                    "the tool did not stop within {} ms after it was cancelled",
                    ctx.abort_grace_ms
                ),
            },
            Some(Ok(outcome)) => outcome,
            Some(Err(GuardFail::Panicked { message })) => ToolOutcome::Unknown {
                note: format!("the tool panicked: {message}"),
            },
            Some(Err(GuardFail::Cancelled)) => ToolOutcome::Unknown {
                note: "the runtime is shutting down".to_string(),
            },
            Some(Err(GuardFail::TimedOut)) => unreachable!("exec: guarded has no timeout"),
        }
    };

    let source = ContentSource::ToolResult {
        call: call.clone(),
        name: found.name.clone(),
    };
    let outcome = match outcome {
        ToolOutcome::Ok { content, labels } => match ingest(&ctx, source.clone(), content).await {
            Ok(content) => ToolOutcome::Ok { content, labels },
            Err(error) => ingest_error(error),
        },
        ToolOutcome::Error { content } => match ingest(&ctx, source.clone(), content).await {
            Ok(content) => ToolOutcome::Error { content },
            Err(error) => ingest_error(error),
        },
        ToolOutcome::Unknown { note } => {
            match crate::ingest::redact(&ctx, &source, vec![Block::Text { text: note }]).await {
                Ok(blocks) => ToolOutcome::Unknown {
                    note: note_from_blocks(blocks),
                },
                Err(_) => ToolOutcome::Unknown {
                    note: "output withheld".to_string(),
                },
            }
        }
    };

    let outcome = if found.edited {
        let note = format!(
            "[The approver changed the arguments to: {}]",
            serde_json::to_string(&found.args).unwrap_or_default()
        );
        add_note(outcome, note)
    } else {
        outcome
    };

    let usage = lock_unpoisoned(&usage).clone();
    finish(&ctx, call, outcome, usage, start)
}

/// `redact` 回来的块换回 `Unknown` 的说明：`Text` 块原样连起来，`Gone` 块换成脱敏占位话，别的块跳过。
fn note_from_blocks(blocks: Vec<Block>) -> String {
    let mut note = String::new();
    for block in blocks {
        match block {
            Block::Text { text } => note.push_str(&text),
            Block::Gone { .. } => note.push_str(crate::effects::model::gone_placeholder(
                GoneReason::Redacted,
            )),
            _ => {}
        }
    }
    note
}

/// 内容入口报错换成 `Error` 内容块（spec `05-runtime-driver.md#ingest` 的调用方表）。
fn ingest_error(error: IngestError) -> ToolOutcome {
    match error {
        IngestError::Withheld { .. } => ToolOutcome::Error {
            content: vec![Block::Text {
                text: "output withheld".to_string(),
            }],
        },
        IngestError::Store(StoreError::BlobQuota { limit }) => ToolOutcome::Error {
            content: vec![Block::Text {
                text: format!("the session's blob quota ({limit} bytes) is used up"),
            }],
        },
        IngestError::Store(other) => ToolOutcome::Error {
            content: vec![Block::Text {
                text: format!("storage error: {other:?}"),
            }],
        },
    }
}

/// 改过参数那一句（spec `05-runtime-driver.md#exec` 第 6 步）。
fn add_note(outcome: ToolOutcome, note: String) -> ToolOutcome {
    match outcome {
        ToolOutcome::Ok {
            mut content,
            labels,
        } => {
            content.insert(0, Block::Text { text: note });
            ToolOutcome::Ok { content, labels }
        }
        ToolOutcome::Error { mut content } => {
            content.insert(0, Block::Text { text: note });
            ToolOutcome::Error { content }
        }
        ToolOutcome::Unknown { note: mut original } => {
            if original.is_empty() {
                original = note;
            } else {
                original = format!("{note}\n{original}");
            }
            ToolOutcome::Unknown { note: original }
        }
    }
}

/// 写完结束诊断，回 `ToolDone`。
fn finish(
    ctx: &EffectCtx,
    call: CallId,
    outcome: ToolOutcome,
    usage: Option<Usage>,
    start: tokio::time::Instant,
) -> Input {
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!(
            "effect done exec call={} -> ToolDone in {} ms",
            call.0,
            start.elapsed().as_millis()
        ));
    }
    Input::ToolDone {
        call,
        outcome,
        usage,
    }
}

/// 转发一段工具进度给订阅方。
fn forward_progress(updates: &broadcast::Sender<Update>, call: &CallId, text: String) {
    let _ = updates.send(Update::Progress {
        progress: Progress::ToolOutput {
            call: call.clone(),
            text,
        },
    });
}

/// 取下一段进度；没有接收端（`redacts`）时永不就绪。
async fn recv_progress(rx: &mut Option<ProgressReceiver>) -> Option<String> {
    match rx.as_mut() {
        Some(rx) => rx.recv().await,
        None => std::future::pending::<Option<String>>().await,
    }
}

/// 工作做完后把已经到的进度取完，不等待新的，也不等通道关闭。
async fn drain_progress(
    rx: &mut Option<ProgressReceiver>,
    updates: &broadcast::Sender<Update>,
    call: &CallId,
) {
    let Some(rx) = rx.as_mut() else {
        return;
    };
    loop {
        tokio::select! {
            biased;
            maybe = rx.recv() => match maybe {
                Some(text) => forward_progress(updates, call, text),
                None => break,
            },
            _ = std::future::ready(()) => break,
        }
    }
}
