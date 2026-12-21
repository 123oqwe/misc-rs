//! summary 压缩器（STD6、D12、R21）：到阈值就用 compact 提示词做摘要。

use async_trait::async_trait;

use agent_runtime::{
    truncate, Block, CompactCtx, CompactError, CompactionDraft, Compactor, ModelMessage, Origin,
    StopReason, TruncateLimits, TruncateMode,
};

/// summary 压缩器（STD6）：默认到窗口的 75% 触发，用 `[roles] small` 指的小模型（D12）；切点只从 `ctx.cuts` 里选，`cuts` 为空不压（R21、N44）。
pub struct SummaryCompactor {
    prompt: String,
    small_model: Option<String>,
}

impl SummaryCompactor {
    /// 新建；`prompt` 是提示词表里的 `compact`（G3），`small_model` 是 `[roles] small`（D12），没写就用会话当前的模型。
    pub fn new(prompt: String, small_model: Option<String>) -> SummaryCompactor {
        SummaryCompactor {
            prompt,
            small_model,
        }
    }
}

#[async_trait]
impl Compactor for SummaryCompactor {
    /// 没到阈值且 `force = false` 就不压；否则选一个切点，用 `ctx.model.call(small_model, prompt, 要概括的视图)` 做摘要，
    /// 回答的用量放进 `CompactionDraft.usage`（R21、STD6）。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let Some(cut) = ctx.cuts.last().copied() else {
            return Ok(None);
        };
        let should_compact = ctx.force
            || match &ctx.usage {
                Some(u) if u.context_window > 0 => {
                    u128::from(u.context_used) * 4 >= u128::from(u.context_window) * 3
                }
                Some(_) | None => false,
            };
        if !should_compact {
            return Ok(None);
        }
        let limits = TruncateLimits {
            max_lines: 100,
            max_bytes: 4096,
        };
        let mut messages = Vec::new();
        for message in &ctx.view {
            match message {
                ModelMessage::Summary { upto, summary } => {
                    messages.push(ModelMessage::Summary {
                        upto: *upto,
                        summary: summary.clone(),
                    });
                }
                ModelMessage::Inbound {
                    seq,
                    origin,
                    content,
                } if *seq <= cut => {
                    messages.push(ModelMessage::Inbound {
                        seq: *seq,
                        origin: origin.clone(),
                        content: content.clone(),
                    });
                }
                ModelMessage::Assistant { seq, content } if *seq <= cut => {
                    messages.push(ModelMessage::Assistant {
                        seq: *seq,
                        content: content.clone(),
                    });
                }
                ModelMessage::ToolResult {
                    seq,
                    call,
                    status,
                    content,
                } if *seq <= cut => {
                    let content = content
                        .iter()
                        .map(|block| match block {
                            Block::Text { text } => Block::Text {
                                text: truncate(text, &limits, TruncateMode::HeadTail).text,
                            },
                            _other => block.clone(),
                        })
                        .collect();
                    messages.push(ModelMessage::ToolResult {
                        seq: *seq,
                        call: call.clone(),
                        status: *status,
                        content,
                    });
                }
                ModelMessage::Inbound { .. }
                | ModelMessage::Assistant { .. }
                | ModelMessage::ToolResult { .. } => {}
            }
        }
        messages.push(ModelMessage::Inbound {
            seq: cut,
            origin: Origin::User,
            content: vec![Block::Text {
                text: "Summarize the conversation above now, following your instructions."
                    .to_string(),
            }],
        });
        let response = match ctx
            .model
            .call(self.small_model.as_deref(), self.prompt.clone(), messages)
            .await
        {
            Ok(response) => response,
            Err(error) => {
                let class = match serde_json::to_value(error.class) {
                    Ok(serde_json::Value::String(name)) => name,
                    Ok(_) | Err(_) => String::new(),
                };
                return Err(CompactError {
                    message: format!("compaction model call failed ({class}): {}", error.message),
                    usage: error.usage,
                });
            }
        };
        if response.stop != StopReason::EndTurn {
            let stop = match serde_json::to_value(response.stop) {
                Ok(serde_json::Value::String(name)) => name,
                Ok(_) | Err(_) => String::new(),
            };
            return Err(CompactError {
                message: format!("compaction model did not finish normally ({stop})"),
                usage: Some(response.usage),
            });
        }
        let mut lines: Vec<&str> = Vec::new();
        for block in &response.content {
            if let Block::Text { text } = block {
                lines.push(text.as_str());
            }
        }
        let summary = lines.join("\n").trim().to_string();
        if summary.is_empty() {
            return Err(CompactError {
                message: "compaction model returned no text".to_string(),
                usage: Some(response.usage),
            });
        }
        Ok(Some(CompactionDraft {
            upto: cut,
            summary: vec![Block::Text { text: summary }],
            usage: Some(response.usage),
        }))
    }
}
