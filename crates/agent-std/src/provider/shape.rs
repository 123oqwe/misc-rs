//! 两种协议共用的整形（第 4.5 节第 5 步、D7、VW2）：思考块回放、来源标注、摘要、图片能不能发、base64。纯函数，不碰网络。

use agent_runtime::{BlobRef, ModelEntry, ModelMessage, Origin};

/// 发不出去的图片换成的一行字（第 4.5 节第 5 步）。
pub const IMAGE_NOT_SENT: &str = "[An image was here but could not be sent to this model.]";

/// `Summary` 发给模型时第一个文字块（VW1）。
pub const SUMMARY_PREFIX: &str = "Summary of the earlier conversation:";

/// 按 D7 的三条过滤 `Thinking`、`Opaque` 块；`lookup` 按条目名查现在的模型表。
pub fn replay_thinking(
    messages: Vec<ModelMessage>,
    current_name: &str,
    current: &ModelEntry,
    lookup: &dyn Fn(&str) -> Option<ModelEntry>,
) -> Vec<ModelMessage> {
    let _ = (messages, current_name, current, lookup);
    todo!()
}

/// 每条 `Assistant` 消息里都至少有一个 `Thinking` 块；没有 `Assistant` 消息也是 `true`。
pub fn every_assistant_has_thinking(messages: &[ModelMessage]) -> bool {
    let _ = messages;
    todo!()
}

/// `Inbound` 的来源标注（VW2）；不加是 `None`。
pub fn origin_prefix(origin: &Origin) -> Option<String> {
    let _ = origin;
    todo!()
}

/// 图片的类型在 `types` 里（不分大小写）且 `blob.len ≤ max_bytes`。
pub fn image_fits(blob: &BlobRef, types: &[&str], max_bytes: u64) -> bool {
    let _ = (blob, types, max_bytes);
    todo!()
}

/// 标准 base64，带 `=` 补齐（RFC 4648 第 4 节）。
pub fn base64(bytes: &[u8]) -> String {
    let _ = bytes;
    todo!()
}
