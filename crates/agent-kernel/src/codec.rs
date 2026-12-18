//! 手写的反序列化（S5）：`Block` 和 `EventBody` 里 `type` 不认识的整条留成 `Unknown(Json)`。
//!
//! 写出用类型上的 derive：`Unknown` 标了 `untagged`，原样写出。
//! 读入分两步：先读成 `Json`，看 `type`；认识的交给下面两个镜像类型（serde 的 remote 写法，字段和正身逐一对应，
//! 对不上编译不过），不认识的整条放进 `Unknown`。没有 `type` 或它不是字符串，报错。

use crate::prelude::*;
use serde::de::Error as _;
use serde::Deserializer;

/// 认识的块种类：和 `Block` 除 `Unknown` 外的变体一一对应。
const BLOCK_TYPES: [&str; 7] = [
    "Text", "Image", "ToolCall", "Thinking", "Ref", "Gone", "Opaque",
];

/// 认识的事件种类：和 `EventBody` 除 `Unknown` 外的 11 个变体一一对应。
const EVENT_TYPES: [&str; 11] = [
    "SessionStarted",
    "Inbound",
    "AssistantMessage",
    "ToolStarted",
    "ToolResult",
    "Suspended",
    "Resumed",
    "Compacted",
    "Usage",
    "Custom",
    "Ended",
];

/// 看 `type` 是不是在认识的种类里；没有 `type` 或它不是字符串就报错。
fn is_known<E: serde::de::Error>(value: &Json, known: &[&str]) -> Result<bool, E> {
    match value.get("type").and_then(Json::as_str) {
        Some(name) => Ok(known.contains(&name)),
        None => Err(E::missing_field("type")),
    }
}

/// `Block` 认识的变体的读法（S2、S3）。
#[derive(Deserialize)]
#[serde(remote = "Block", tag = "type")]
enum KnownBlock {
    Text {
        text: String,
    },
    Image {
        blob: BlobRef,
    },
    ToolCall {
        id: CallId,
        name: String,
        args: Json,
        #[serde(default)]
        raw: Option<String>,
    },
    Thinking {
        text: String,
        #[serde(default)]
        sig: Option<String>,
        provider: String,
    },
    Ref {
        blob: BlobRef,
        #[serde(default)]
        preview: Option<String>,
    },
    Gone {
        reason: GoneReason,
    },
    Opaque {
        provider: String,
        data: Json,
    },
}

/// `EventBody` 认识的 11 个变体的读法（S2、S3）。
#[derive(Deserialize)]
#[serde(remote = "EventBody", tag = "type")]
enum KnownEventBody {
    SessionStarted {
        session: SessionId,
        root: String,
        names: Names,
        limits: Limits,
        #[serde(default)]
        labels: Labels,
    },
    Inbound {
        origin: Origin,
        #[serde(default)]
        content: Vec<Block>,
        #[serde(default)]
        labels: Labels,
        #[serde(default)]
        request_id: Option<String>,
    },
    AssistantMessage {
        #[serde(default)]
        content: Vec<Block>,
        stop: StopReason,
        model: String,
        upto: Seq,
        #[serde(default)]
        labels: Labels,
    },
    ToolStarted {
        call: CallId,
        grant: Grant,
    },
    ToolResult {
        call: CallId,
        status: ResultStatus,
        #[serde(default)]
        content: Vec<Block>,
        #[serde(default)]
        labels: Labels,
    },
    Suspended {
        reason: SuspendReason,
    },
    Resumed {
        cause: ResumeCause,
    },
    Compacted {
        upto: Seq,
        #[serde(default)]
        summary: Vec<Block>,
        #[serde(default)]
        labels: Labels,
    },
    Usage(Usage),
    Custom {
        owner: String,
        kind: String,
        data: Json,
    },
    Ended {},
}

impl<'de> Deserialize<'de> for Block {
    /// S5：认识的 `type` 按字段读；不认识的整条留成 `Block::Unknown`。
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Block, D::Error> {
        let value = Json::deserialize(deserializer)?;
        if is_known::<D::Error>(&value, &BLOCK_TYPES)? {
            KnownBlock::deserialize(value).map_err(D::Error::custom)
        } else {
            Ok(Block::Unknown(value))
        }
    }
}

impl<'de> Deserialize<'de> for EventBody {
    /// S5：认识的 `type` 按字段读；不认识的整条留成 `EventBody::Unknown`。
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<EventBody, D::Error> {
        let value = Json::deserialize(deserializer)?;
        if is_known::<D::Error>(&value, &EVENT_TYPES)? {
            KnownEventBody::deserialize(value).map_err(D::Error::custom)
        } else {
            Ok(EventBody::Unknown(value))
        }
    }
}
