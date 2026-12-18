//! 对外的命令和更新：库、命令行 `--json`、以后的宿主接口共用一套。

use crate::prelude::*;

/// 调用方能发的命令。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Command {
    /// 发一条消息，对应 `Input::Send`。
    Send {
        /// 要落成 `Inbound` 的消息。
        inbound: InboundDraft,
        /// 去重编号：见过就接受但不产生事件。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        request_id: Option<String>,
    },
    /// 继续，对应 `Input::Resume`。
    Resume {
        /// 怎么继续：`Continue`、`Approval{of, decisions}`、`Budget{limits}`。
        cause: ResumeCause,
    },
    /// 停，对应 `Input::Cancel`。
    Cancel {
        /// 怎么停。
        mode: CancelMode,
    },
}

impl From<Command> for Input {
    /// 三个命令一一对应调用方的三种输入。
    fn from(command: Command) -> Input {
        match command {
            Command::Send {
                inbound,
                request_id,
            } => Input::Send {
                inbound,
                request_id,
            },
            Command::Resume { cause } => Input::Resume { cause },
            Command::Cancel { mode } => Input::Cancel { mode },
        }
    }
}

/// 订阅方收到的更新。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
#[non_exhaustive]
#[allow(
    clippy::large_enum_variant,
    reason = "事件是这个枚举的主要内容；把它装箱只会让每条事件多一次分配"
)]
pub enum Update {
    /// 已落盘的事件。
    Event {
        /// 那条事件。
        event: Event,
    },
    /// 不落盘的进度。
    Progress {
        /// 进度内容。
        progress: Progress,
    },
    /// 会话停稳了。
    Settled {
        /// 停稳时的对外状态。
        status: Status,
    },
    /// 订阅方太慢，丢了更新。
    Lagged {
        /// 自己从这个序号重读。
        resume_from: Seq,
    },
}

/// 不落盘的进度。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
#[non_exhaustive]
pub enum Progress {
    /// 模型的增量。
    ModelDelta {
        /// 增量文字。
        text: String,
        /// true 表示是思考内容。
        thinking: bool,
    },
    /// 工具的输出片段。
    ToolOutput {
        /// 哪个调用。
        call: CallId,
        /// 输出片段。
        text: String,
    },
    /// 警告。
    Warning {
        /// 警告内容。
        message: String,
    },
    /// 扩展自己的进度。
    Custom {
        /// 哪个扩展。
        owner: String,
        /// 种类。
        kind: String,
        /// 数据。
        data: Json,
    },
}
