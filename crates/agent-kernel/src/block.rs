//! 内容块（3.2）。序列化用 derive；反序列化手写在 codec.rs（S5）。

use crate::prelude::*;

/// 任意 JSON 值：内核只带着走，不解释。
pub type Json = serde_json::Value;

/// 标签集合：内核不解释，原样带着走（3.2）。
pub type Labels = BTreeSet<String>;

/// 内容块（3.2）。内核做决定只看块的种类和 `ToolCall` 的 id、name，从不读正文（3.2 的 K0）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(tag = "type")]
pub enum Block {
    /// 文字。
    Text {
        /// 正文。
        text: String,
    },
    /// 图片，内容在内容块里。
    Image {
        /// 指向图片内容。
        blob: BlobRef,
    },
    /// 工具调用。
    ToolCall {
        /// 内核分配的调用编号。
        id: CallId,
        /// 工具名。
        name: String,
        /// 参数。
        args: Json,
        /// 有值表示模型给的参数不是合法 JSON，这里是原文。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        raw: Option<String>,
    },
    /// 思考块：只回给同一家（D7）。
    Thinking {
        /// 思考正文。
        text: String,
        /// 厂商给的签名。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        sig: Option<String>,
        /// 产生它的模型条目。
        provider: String,
    },
    /// 指向内容块的引用：大内容、可擦除的内容（N11）。
    Ref {
        /// 指向的内容块。
        blob: BlobRef,
        /// 预览文字。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        preview: Option<String>,
    },
    /// 内容已经不在，只留原因。
    Gone {
        /// 不在的原因。
        reason: GoneReason,
    },
    /// 某一家特有的块，原样带回。
    Opaque {
        /// 哪一家。
        provider: String,
        /// 原样的数据。
        data: Json,
    },
    /// 不认识的 type：整条原样保留，写回时原样写出（S5）。
    #[serde(untagged)]
    Unknown(Json),
}

/// 内容不在的原因（3.2、3.11、G14）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum GoneReason {
    /// 被钩子 3 遮掉。
    Redacted,
    /// 没有存下来，或存的内容缺了、对不上。
    NotKept,
    /// 被擦除。
    Erased,
    /// 被收回。
    Withdrawn,
}
