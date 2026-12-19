//! `CallModel` 的执行器（3.5、T3、T4、4.5、R10）：按视图拼请求，调 Provider。

use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;
use std::time::Duration;

use agent_kernel::{
    view, Block, Effect, FailClass, GoneReason, Input, Labels, Progress, ResultStatus, Seq, Update,
    ViewEntry,
};

use crate::effect_ctx::EffectCtx;
use crate::guard::{guarded, GuardFail};
use crate::handles::{Blobs, DeltaReceiver, DeltaSink};
use crate::traits::{
    BlobRead, ModelDelta, ModelEntry, ModelError, ModelMessage, ModelRequest, ModelResponse,
};

/// 按 4.5 的五步拼请求、调 Provider，回 `ModelDone` 或 `ModelFailed`；被中止回 `ModelFailed{Cancelled}`（R10）。
pub async fn model(ctx: EffectCtx, effect: Effect) -> Input {
    let Effect::CallModel { epoch, upto } = effect else {
        unreachable!("model: not a CallModel effect");
    };
    let start = tokio::time::Instant::now();
    if let Some(diagnostics) = &ctx.diagnostics {
        diagnostics.line(&format!("effect start model epoch={epoch} upto={upto}"));
    }

    let messages = messages(&ctx, upto);
    let tools: Vec<_> = ctx.tools.values().map(|slot| slot.tool.spec()).collect();
    let images = load_images(
        &Blobs::new(ctx.store.clone(), ctx.session.clone()),
        &ctx.entry,
        &messages,
    )
    .await;
    let (sink, rx) = DeltaSink::channel(256);
    let req = ModelRequest {
        sink,
        model: ctx.model.clone(),
        entry: ctx.entry.clone(),
        models: ctx.models.clone(),
        secrets: ctx.secrets.clone(),
        effort: ctx.effort,
        system: ctx.system.clone(),
        tools,
        messages,
        images,
    };

    let ctx_work = ctx.clone();
    let mut work = tokio::spawn(async move { run_provider(ctx_work, req, rx, epoch, upto).await });

    let finished_first = tokio::select! {
        joined = &mut work => Some(joined),
        _ = ctx.cancel.cancelled() => None,
    };
    let input = match finished_first {
        Some(joined) => join_to_input(joined, epoch),
        None => {
            match tokio::time::timeout(Duration::from_millis(ctx.abort_grace_ms), &mut work).await {
                Ok(joined) => join_to_input(joined, epoch),
                Err(_) => {
                    work.abort();
                    Input::ModelFailed {
                        epoch,
                        class: FailClass::Cancelled,
                        message: "cancelled".to_string(),
                        usage: None,
                    }
                }
            }
        }
    };

    if let Some(diagnostics) = &ctx.diagnostics {
        let kind = match &input {
            Input::ModelDone { .. } => "ModelDone",
            _ => "ModelFailed",
        };
        let ms = start.elapsed().as_millis();
        diagnostics.line(&format!(
            "effect done model epoch={epoch} upto={upto} -> {kind} in {ms} ms"
        ));
    }
    input
}

/// 调 Provider、转发增量、回输入（4.5 第 6–7 步）。
async fn run_provider(
    ctx: EffectCtx,
    req: ModelRequest,
    mut rx: DeltaReceiver,
    epoch: Seq,
    upto: Seq,
) -> Input {
    let provider = ctx.provider.clone();
    let cancel = ctx.cancel.clone();
    let stream = guarded(async move { provider.stream(req, cancel).await }, None);
    tokio::pin!(stream);
    let stream_result = loop {
        tokio::select! {
            result = &mut stream => break result,
            delta = rx.recv() => {
                if let Some(delta) = delta {
                    forward_delta(&ctx, delta);
                }
            }
        }
    };
    loop {
        tokio::select! {
            biased;
            delta = rx.recv() => {
                match delta {
                    Some(delta) => forward_delta(&ctx, delta),
                    None => break,
                }
            }
            _ = std::future::ready(()) => break,
        }
    }
    map_result(stream_result, &ctx, epoch, upto)
}

/// 把工作任务的 `JoinHandle` 结果换成输入；任务被取消按运行时关闭算。
fn join_to_input(joined: Result<Input, tokio::task::JoinError>, epoch: Seq) -> Input {
    match joined {
        Ok(input) => input,
        Err(_) => Input::ModelFailed {
            epoch,
            class: FailClass::Invalid,
            message: "the runtime is shutting down".to_string(),
            usage: None,
        },
    }
}

/// 把 Provider 的结果换成输入（4.5 第 7 步）。
fn map_result(
    outcome: Result<Result<ModelResponse, ModelError>, GuardFail>,
    ctx: &EffectCtx,
    epoch: Seq,
    upto: Seq,
) -> Input {
    match outcome {
        Ok(Ok(response)) => Input::ModelDone {
            epoch,
            upto,
            content: response.content,
            stop: response.stop,
            usage: response.usage,
            model: ctx.model.clone(),
            served_by: response.served_by,
            labels: Labels::new(),
        },
        Ok(Err(error)) => Input::ModelFailed {
            epoch,
            class: error.class,
            message: error.message,
            usage: error.usage,
        },
        Err(GuardFail::Panicked { message }) => Input::ModelFailed {
            epoch,
            class: FailClass::Invalid,
            message: format!("the provider panicked: {message}"),
            usage: None,
        },
        Err(GuardFail::TimedOut) => unreachable!("model: guarded(stream, None) cannot time out"),
        Err(GuardFail::Cancelled) => Input::ModelFailed {
            epoch,
            class: FailClass::Invalid,
            message: "the runtime is shutting down".to_string(),
            usage: None,
        },
    }
}

/// 把一条增量转发给订阅方（R16）；`Retry` 再写一行诊断（第 15 节）。
fn forward_delta(ctx: &EffectCtx, delta: ModelDelta) {
    match delta {
        ModelDelta::Text { text } => {
            let _ = ctx.updates.send(Update::Progress {
                progress: Progress::ModelDelta {
                    text,
                    thinking: false,
                },
            });
        }
        ModelDelta::Thinking { text } => {
            let _ = ctx.updates.send(Update::Progress {
                progress: Progress::ModelDelta {
                    text,
                    thinking: true,
                },
            });
        }
        ModelDelta::Retry {
            attempt,
            class,
            delay_ms,
        } => {
            if let Some(diagnostics) = &ctx.diagnostics {
                diagnostics.line(&format!(
                    "model retry: attempt {attempt}, class {class:?}, delay {delay_ms} ms"
                ));
            }
            let t = (delay_ms + 50) / 100;
            let message = format!(
                "model call failed ({class:?}); retrying in {}.{}s (attempt {attempt})",
                t / 10,
                t % 10
            );
            let _ = ctx.updates.send(Update::Progress {
                progress: Progress::Warning { message },
            });
        }
    }
}

/// 按 VW1–VW7 从日志算出截到 `upto` 的视图，再换成 `ModelMessage`（4.5 第 2–4 步、VW6）。
pub(crate) fn messages(ctx: &EffectCtx, upto: Seq) -> Vec<ModelMessage> {
    view(&ctx.log, upto)
        .into_iter()
        .map(|entry| match entry {
            ViewEntry::Summary { upto, summary } => ModelMessage::Summary {
                upto,
                summary: replace_blocks(summary),
            },
            ViewEntry::Inbound {
                seq,
                origin,
                content,
            } => ModelMessage::Inbound {
                seq,
                origin: origin.clone(),
                content: replace_blocks(content),
            },
            ViewEntry::Assistant { seq, content } => ModelMessage::Assistant {
                seq,
                content: replace_blocks(content),
            },
            ViewEntry::ToolResult {
                seq,
                call,
                status,
                content,
            } => ModelMessage::ToolResult {
                seq,
                call: call.clone(),
                status,
                content: tool_result_content(status, replace_blocks(content)),
            },
        })
        .collect()
}

/// 换块（4.5 第 3 步）：`Ref`、`Gone` 换成文字，别的原样。
fn replace_blocks(blocks: &[Block]) -> Vec<Block> {
    blocks.iter().map(replace_block).collect()
}

fn replace_block(block: &Block) -> Block {
    match block {
        Block::Ref { blob, preview } => Block::Text {
            text: match preview {
                Some(preview) => format!(
                    "{preview}\n[full content: blob:{}, {} bytes; read it with the read tool]",
                    blob.hash, blob.len
                ),
                None => format!(
                    "[full content: blob:{}, {} bytes; read it with the read tool]",
                    blob.hash, blob.len
                ),
            },
        },
        Block::Gone { reason } => Block::Text {
            text: gone_placeholder(*reason).to_string(),
        },
        other => other.clone(),
    }
}

fn gone_placeholder(reason: GoneReason) -> &'static str {
    match reason {
        GoneReason::Redacted => "[content removed by a filter]",
        GoneReason::NotKept => "[content was too large to keep]",
        GoneReason::Erased => "[content erased at the user's request]",
        GoneReason::Withdrawn => "[content withdrawn by its source]",
    }
}

/// 工具结果的前缀（4.5 第 3 步）：`Ok`、`Error` 不加，别的加一行 `Text`。
fn tool_result_content(status: ResultStatus, blocks: Vec<Block>) -> Vec<Block> {
    let prefix = match status {
        ResultStatus::Denied => Some("[The call was not run: permission was denied.]"),
        ResultStatus::Skipped => Some("[The call was not run: the run was stopped first.]"),
        ResultStatus::Unknown => Some(
            "[The call was started, but its outcome is unknown. It may or may not have taken effect. Check before retrying.]",
        ),
        ResultStatus::Ok | ResultStatus::Error => None,
    };
    match prefix {
        Some(text) => {
            let mut out = Vec::with_capacity(blocks.len() + 1);
            out.push(Block::Text {
                text: text.to_string(),
            });
            out.extend(blocks);
            out
        }
        None => blocks,
    }
}

/// 读好请求里图片的字节（`ModelRequest.images`），键是内容块的 hash。
///
/// `entry.caps.images` 为真时，`messages` 里每个 `Image` 块经 `blobs` 读出来放进去，读不到的不放；为假一个都不读，返回
/// 空表。没拿到字节的图片由 Provider 换成占位行。这个执行器和 `LiveModelLink`（`links.rs`）都用它填 `images`。
pub(crate) async fn load_images(
    blobs: &Blobs,
    entry: &ModelEntry,
    messages: &[ModelMessage],
) -> BTreeMap<String, Arc<Vec<u8>>> {
    if !entry.caps.images {
        return BTreeMap::new();
    }
    let mut images = BTreeMap::new();
    let mut seen = BTreeSet::new();
    for message in messages {
        let blocks: &[Block] = match message {
            ModelMessage::Summary { summary, .. } => summary,
            ModelMessage::Inbound { content, .. }
            | ModelMessage::Assistant { content, .. }
            | ModelMessage::ToolResult { content, .. } => content,
        };
        for block in blocks {
            let Block::Image { blob } = block else {
                continue;
            };
            if !seen.insert(blob.hash.clone()) {
                continue;
            }
            if let Ok(BlobRead::Bytes(bytes)) = blobs.get(&blob.hash, None).await {
                images.insert(blob.hash.clone(), Arc::new(bytes));
            }
        }
    }
    images
}
