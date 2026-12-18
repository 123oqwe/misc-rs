//! 标识（3.1）：序号、会话编号、调用编号、内容块引用。

use crate::prelude::*;

/// 序号：u64，从 1 起连续；`SessionStarted` 是 1（3.1）。
pub type Seq = u64;

/// 会话编号：字符串，运行时生成，内核不解释（3.1）。格式由运行时查（G12）。
#[derive(Debug, Clone, Default, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(transparent)]
pub struct SessionId(pub String);

/// 调用编号：`c<助手消息的 seq>_<序号>`，内核收到模型回答时分配；`<SessionId>:<CallId>` 是幂等键（3.1）。
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(transparent)]
pub struct CallId(pub String);

/// 内容块引用（3.1）：指向 Store 里按会话存放的一块内容。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BlobRef {
    /// 内容的 sha256，64 位小写十六进制（G12）。
    pub hash: String,
    /// 内容的字节数。
    pub len: u64,
    /// 内容的媒体类型。
    pub media_type: String,
}
