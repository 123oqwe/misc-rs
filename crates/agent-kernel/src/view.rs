//! 视图（3.8 的 VW1–VW8）：发给模型的那串消息，由日志算出。

use core::ops::Bound;

use crate::prelude::*;

/// 视图里的一条（VW1–VW3、VW5）：只有摘要、用户一侧的消息、助手消息、工具结果四种。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(tag = "type")]
pub enum ViewEntry<'a> {
    /// 最近一次压缩的摘要，排在最前（VW1）。
    Summary {
        /// 摘要概括到哪条 seq。
        upto: Seq,
        /// 摘要内容。
        summary: &'a [Block],
    },
    /// 用户一侧的消息，带着 origin（VW2）。
    Inbound {
        /// 这条 `Inbound` 的 seq。
        seq: Seq,
        /// 是谁说的。
        origin: &'a Origin,
        /// 内容；`Ref`、`Gone` 原样留着，由运行时在发之前换（VW6）。
        content: &'a [Block],
    },
    /// 助手消息。
    Assistant {
        /// 这条 `AssistantMessage` 的 seq。
        seq: Seq,
        /// 内容。
        content: &'a [Block],
    },
    /// 工具结果：紧跟在它的助手消息后面，按调用顺序排（VW3）。
    ToolResult {
        /// 这条 `ToolResult` 的 seq。
        seq: Seq,
        /// 哪个调用。
        call: &'a CallId,
        /// 结果种类。
        status: ResultStatus,
        /// 结果内容。
        content: &'a [Block],
    },
}

/// 按 VW1–VW7 从日志算出截到 `upto`（含）的视图。桩：恒为空。
///
/// `log` 是按 seq 升序、中间不缺的一段事件：或者从 seq 1 起；或者是一段后缀，它的第一条的 seq 不大于 `k + 1`，
/// `k` 是这段里 seq 不超过 `upto` 的最后一条 `Compacted` 的 `upto`（这条 `Compacted` 必须在这段里）。
/// 段里没有 seq 不超过 `upto` 的 `Compacted` 时，这段必须从 seq 1 起。两种给法算出的视图相同：`view` 只读 seq 大于 `k`
/// 的事件和这条 `Compacted` 本身（VW1）。实现不许把下标当 seq 用（`log[i].seq` 不一定是 `i + 1`）。
/// `view` 不检查这一条（它没有出错的出口）；给错是调用方的错。Phase 1、2 的运行时一直给从 seq 1 起的整段。
pub fn view(log: &[Event], upto: Seq) -> Vec<ViewEntry<'_>> {
    let evs: Vec<&Event> = log.iter().filter(|event| event.seq <= upto).collect();
    let mut base: Seq = 0;
    let mut summary_entry = None;
    for event in evs.iter().rev() {
        if let EventBody::Compacted {
            upto: compacted_upto,
            summary,
            ..
        } = &event.body
        {
            base = *compacted_upto;
            summary_entry = Some(ViewEntry::Summary {
                upto: *compacted_upto,
                summary,
            });
            break;
        }
    }
    let live: Vec<&Event> = evs
        .into_iter()
        .filter(|event| event.seq > base && !matches!(event.body, EventBody::Compacted { .. }))
        .collect();
    let mut results: BTreeMap<&CallId, &Event> = BTreeMap::new();
    for event in &live {
        if let EventBody::ToolResult { call, .. } = &event.body {
            results.entry(call).or_insert(event);
        }
    }
    let mut inbounds: BTreeMap<Seq, &Event> = BTreeMap::new();
    for event in &live {
        if matches!(event.body, EventBody::Inbound { .. }) {
            inbounds.insert(event.seq, event);
        }
    }
    let mut unowned: BTreeSet<Seq> = inbounds.keys().copied().collect();
    let mut owner: BTreeMap<Seq, Vec<Seq>> = BTreeMap::new();
    for event in &live {
        let EventBody::AssistantMessage {
            content, upto: lo, ..
        } = &event.body
        else {
            continue;
        };
        let mut ids: Vec<&CallId> = Vec::new();
        for block in content {
            if let Block::ToolCall { id, .. } = block {
                ids.push(id);
            }
        }
        let hi = if ids.is_empty() {
            event.seq
        } else if ids.iter().all(|id| results.contains_key(id)) {
            ids.iter()
                .filter_map(|id| results.get(id).map(|result| result.seq))
                .max()
                .unwrap_or(event.seq)
        } else {
            upto
        };
        let taken: Vec<Seq> = if *lo < hi {
            unowned
                .range((Bound::Excluded(*lo), Bound::Included(hi)))
                .copied()
                .collect()
        } else {
            Vec::new()
        };
        for seq in &taken {
            unowned.remove(seq);
        }
        owner.insert(event.seq, taken);
    }
    let mut entries = Vec::new();
    if let Some(summary) = summary_entry {
        entries.push(summary);
    }
    for event in &live {
        match &event.body {
            EventBody::Inbound {
                origin, content, ..
            } => {
                if unowned.contains(&event.seq) {
                    entries.push(ViewEntry::Inbound {
                        seq: event.seq,
                        origin,
                        content,
                    });
                }
            }
            EventBody::AssistantMessage { content, .. } => {
                entries.push(ViewEntry::Assistant {
                    seq: event.seq,
                    content,
                });
                for block in content {
                    if let Block::ToolCall { id, .. } = block {
                        if let Some(result) = results.get(&id) {
                            if let EventBody::ToolResult {
                                status, content, ..
                            } = &result.body
                            {
                                entries.push(ViewEntry::ToolResult {
                                    seq: result.seq,
                                    call: id,
                                    status: *status,
                                    content,
                                });
                            }
                        }
                    }
                }
                if let Some(seqs) = owner.get(&event.seq) {
                    for seq in seqs {
                        if let Some(inbound) = inbounds.get(seq) {
                            if let EventBody::Inbound {
                                origin, content, ..
                            } = &inbound.body
                            {
                                entries.push(ViewEntry::Inbound {
                                    seq: *seq,
                                    origin,
                                    content,
                                });
                            }
                        }
                    }
                }
            }
            EventBody::SessionStarted { .. }
            | EventBody::ToolStarted { .. }
            | EventBody::ToolResult { .. }
            | EventBody::Suspended { .. }
            | EventBody::Resumed { .. }
            | EventBody::Compacted { .. }
            | EventBody::Usage(_)
            | EventBody::Custom { .. }
            | EventBody::Ended {}
            | EventBody::Unknown(_) => {}
        }
    }
    entries
}
