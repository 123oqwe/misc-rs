//! 输入（3.4）：11 种，以及它们用到的类型。

use crate::prelude::*;

/// 输入（3.4）：调用方给 3 种，运行时给 8 种。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Input {
    /// 调用方：发一条消息（T1）。
    Send {
        /// 要落成 `Inbound` 的消息。
        inbound: InboundDraft,
        /// 去重编号：见过就接受但不产生事件。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        request_id: Option<String>,
    },
    /// 调用方：继续（T6、T12、T13）。
    Resume {
        /// 怎么继续：`Continue`、`Approval{of, decisions}`、`Budget{limits}`。
        cause: ResumeCause,
    },
    /// 调用方：停（T9–T11）。
    Cancel {
        /// 怎么停。
        mode: CancelMode,
    },
    /// 运行时：打开会话时发（T14）。
    Recover,
    /// 运行时：钩子 1 和压缩器跑完了（T2）。
    Prepared {
        /// 发 `Prepare` 时的 epoch，原样带回。
        epoch: Seq,
        /// 发 `Prepare` 时的 force，原样带回。
        force: bool,
        /// 钩子 1 注入的消息，落成 `Inbound(origin=Extension)`。
        #[serde(default)]
        injected: Vec<InboundDraft>,
        /// 压缩结果；没压缩就没有。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        compaction: Option<Compaction>,
        /// 压缩花的用量。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        usage: Option<Usage>,
    },
    /// 运行时：准备失败（T2b）。
    PrepareFailed {
        /// 发 `Prepare` 时的 epoch，原样带回。
        epoch: Seq,
        /// 出错信息。
        message: String,
        /// 失败前已经花的用量（压缩器花了钱、之后钩子 1 失败时）。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        usage: Option<Usage>,
    },
    /// 运行时：模型回答了（T3）。
    ModelDone {
        /// 发 `CallModel` 时的 epoch，原样带回。
        epoch: Seq,
        /// 发 `CallModel` 时的 upto，原样带回。
        upto: Seq,
        /// 回答内容。
        #[serde(default)]
        content: Vec<Block>,
        /// 停下的原因。
        stop: StopReason,
        /// 用量。
        usage: Usage,
        /// 请求的模型条目。
        model: String,
        /// 实际服务的模型条目。
        served_by: String,
        /// 标签。
        #[serde(default)]
        labels: Labels,
    },
    /// 运行时：模型调用失败，重试已在 Provider 里做完（T4）。
    ModelFailed {
        /// 发 `CallModel` 时的 epoch，原样带回。
        epoch: Seq,
        /// 出错的种类。
        class: FailClass,
        /// 出错信息。
        message: String,
        /// 失败前已经花的用量。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        usage: Option<Usage>,
    },
    /// 运行时：闸门的结论（T5）。
    Gated {
        /// 发 `Gate` 时的 epoch，原样带回。
        epoch: Seq,
        /// 每个调用一条结论。
        #[serde(default)]
        outcomes: Vec<GateItem>,
    },
    /// 运行时：一个工具跑完了（T7）。
    ToolDone {
        /// 哪个调用。
        call: CallId,
        /// 结果。
        outcome: ToolOutcome,
        /// 工具报的用量（比如子 agent）。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        usage: Option<Usage>,
    },
    /// 运行时：扩展或运行时要记一条 `Custom`（T15）。
    CustomEmit {
        /// 由运行时填。
        owner: String,
        /// 种类。
        kind: String,
        /// 数据。
        data: Json,
    },
}

/// 还没落盘的一条进来的消息：`Inbound` 去掉 `request_id`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct InboundDraft {
    /// 是谁说的。
    pub origin: Origin,
    /// 内容。
    #[serde(default)]
    pub content: Vec<Block>,
    /// 标签。
    #[serde(default)]
    pub labels: Labels,
}

/// 怎么停（3.4、T9–T11）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum CancelMode {
    /// 做完这步再停：不作废在途的事（T9）。
    Graceful,
    /// 立刻停：没开始的记 `Skipped`，发 `Abort`（T10）。
    Now,
    /// 永久关闭（T11）。
    End,
}

/// 压缩结果（3.4）：`{ upto, summary, labels }`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Compaction {
    /// 摘要概括到哪条 seq（含）；必须在 `Prepare.cuts` 里。
    pub upto: Seq,
    /// 摘要内容。
    #[serde(default)]
    pub summary: Vec<Block>,
    /// 标签。
    #[serde(default)]
    pub labels: Labels,
}

/// 闸门对一个调用的结论（S4：列表里不用元组）：`{ call, outcome }`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GateItem {
    /// 哪个调用。
    pub call: CallId,
    /// 结论。
    pub outcome: GateOutcome,
}

/// 闸门的结论（3.4）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum GateOutcome {
    /// 放行。
    Allow {
        /// 工具自己报的这次调用的事实。
        info: CallInfo,
        /// 放行理由。
        reason: String,
    },
    /// 拒绝，落 `ToolResult{Denied}`。
    Deny {
        /// 拒绝理由。
        reason: String,
    },
    /// 要人工批准。
    Ask {
        /// 为什么要问。
        reason: String,
        /// 给批准人看的摘要。
        summary: String,
    },
    /// 根本跑不了（工具不存在、参数不合法、`inspect` 报错），落 `ToolResult{Error}`。
    Invalid {
        /// 出错文字。
        error: String,
    },
}

/// 工具的结果（3.4、R2）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum ToolOutcome {
    /// 成功。
    Ok {
        /// 结果内容。
        #[serde(default)]
        content: Vec<Block>,
        /// 标签。
        #[serde(default)]
        labels: Labels,
    },
    /// 出错。
    Error {
        /// 出错内容。
        #[serde(default)]
        content: Vec<Block>,
    },
    /// 结果不明。
    Unknown {
        /// 说明。
        note: String,
    },
}

/// 工具自己报的这次调用的事实（3.4 的 CallInfo）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CallInfo {
    /// 能不能和别的调用一起跑。
    pub concurrency: Concurrency,
    /// 会产生什么效果。
    pub effect: EffectClass,
    /// 碰到的路径。
    #[serde(default)]
    pub paths: Vec<PathAccess>,
    /// 给人看的一句话摘要。
    pub summary: String,
}

/// 并发性（3.4、W）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Concurrency {
    /// 和谁都不冲突。
    Shared,
    /// 两个键相同才冲突。
    Keyed {
        /// 键。
        key: String,
    },
    /// 和谁都冲突。
    Exclusive,
}

/// 效果的种类（3.4）：判断不了就是 `External`。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum EffectClass {
    /// 只读。
    ReadOnly,
    /// 写本地文件。
    LocalWrite,
    /// 执行命令。
    Exec,
    /// 对外部有影响。
    External,
}

/// 一次调用碰到的一个路径（3.4、G7、R14）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PathAccess {
    /// 路径，原样是工具报的写法。
    pub path: String,
    /// 读还是写。
    pub access: Access,
}

/// 对路径的访问方式（R14 的 `access`）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum Access {
    /// 读。
    Read,
    /// 写。
    Write,
}
