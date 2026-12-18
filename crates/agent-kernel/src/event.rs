//! 事件（3.3）：信封和 11 种事件体，以及它们用到的类型。
//!
//! `EventBody` 的序列化用 derive；反序列化手写在 codec.rs（S5）。

use crate::prelude::*;

/// 本程序写出、能读的日志版本（S1、S6）。打开日志时 `v` 比它大就拒绝（运行时报 `UnsupportedLogVersion`）。
pub const LOG_VERSION: u16 = 1;

/// 事件信封（S1）：`{ v, seq, at_ms, body }`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Event {
    /// 日志版本，现在是 1。
    pub v: u16,
    /// 序号，从 1 起连续。
    pub seq: Seq,
    /// 落盘时间（毫秒），由运行时传入。
    pub at_ms: u64,
    /// 事件体。
    pub body: EventBody,
}

/// 事件体：11 种（3.3、总原则 4），外加不认识的 `Unknown`（S5）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(tag = "type")]
pub enum EventBody {
    /// 1 会话开始，是第一条事件。
    SessionStarted {
        /// 会话编号。
        session: SessionId,
        /// 会话的工作目录（Env 的根）；`open()` 用它重建 Env，不许用 Overrides 改。
        root: String,
        /// 装配用到的名字，内核不解释。
        names: Names,
        /// 预算上限。
        limits: Limits,
        /// 标签。
        #[serde(default)]
        labels: Labels,
    },
    /// 2 进来一条消息（用户一侧）。
    Inbound {
        /// 是谁说的。
        origin: Origin,
        /// 内容。
        #[serde(default)]
        content: Vec<Block>,
        /// 标签。
        #[serde(default)]
        labels: Labels,
        /// 调用方给的去重编号。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        request_id: Option<String>,
    },
    /// 3 模型的一条回答。
    AssistantMessage {
        /// 内容；`ToolCall` 块就是这次要的工具调用。
        #[serde(default)]
        content: Vec<Block>,
        /// 模型停下的原因。
        stop: StopReason,
        /// 模型条目名。
        model: String,
        /// 这次调模型时，发出去的视图截到哪条 seq（含）。
        upto: Seq,
        /// 标签：Phase 1–2 恒为空，Phase 3 由运行时填。
        #[serde(default)]
        labels: Labels,
    },
    /// 4 一个调用开始执行；落盘之后才许执行。
    ToolStarted {
        /// 哪个调用。
        call: CallId,
        /// 凭什么放行。
        grant: Grant,
    },
    /// 5 一个调用的结果。
    ToolResult {
        /// 哪个调用。
        call: CallId,
        /// 结果种类。
        status: ResultStatus,
        /// 结果内容。
        #[serde(default)]
        content: Vec<Block>,
        /// 标签。
        #[serde(default)]
        labels: Labels,
    },
    /// 6 停下。
    Suspended {
        /// 停下的原因。
        reason: SuspendReason,
    },
    /// 7 继续。
    Resumed {
        /// 继续的原因。
        cause: ResumeCause,
    },
    /// 8 压缩。
    Compacted {
        /// 摘要概括到哪条 seq（含）；一定是当时的合法切点（I11）。
        upto: Seq,
        /// 摘要内容。
        #[serde(default)]
        summary: Vec<Block>,
        /// 标签。
        #[serde(default)]
        labels: Labels,
    },
    /// 9 用量（口径见 R12）。
    Usage(Usage),
    /// 10 扩展和运行时自己的状态。
    Custom {
        /// 由运行时填，扩展冒充不了别人；`runtime` 留给运行时。
        owner: String,
        /// 种类。
        kind: String,
        /// 数据。
        data: Json,
    },
    /// 11 永久关闭，之后任何输入都被拒绝。没有字段。
    Ended {},
    /// 不认识的 type：整条原样保留，写回时原样写出（S5）。
    #[serde(untagged)]
    Unknown(Json),
}

/// 装配用到的名字（3.3）：内核不解释。
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Names {
    /// 模型条目。
    pub model: String,
    /// 思考强度档位。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub effort: Option<String>,
    /// Env 的名字。
    pub env: String,
    /// 压缩器的名字。
    pub compactor: String,
    /// 工具表里的工具名（R18）。
    #[serde(default)]
    pub tools: Vec<String>,
    /// 扩展名，按配置里列的顺序（R6）。
    #[serde(default)]
    pub extensions: Vec<String>,
    /// 权限档。
    pub profile: String,
    /// 角色。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub role: Option<String>,
}

/// 预算上限（3.3、3.9）：两种，都可空，都是绝对值。
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Limits {
    /// 最多几步；一步 = 一条 `AssistantMessage`。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max_steps: Option<u32>,
    /// 最多花多少（百万分之一个货币单位）。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max_cost_micros: Option<u64>,
}

/// 消息是谁说的（3.3）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Origin {
    /// 用户。
    User,
    /// 另一个会话的助手（P3-A 后台子会话回报）。
    Assistant {
        /// 那个会话的编号。
        session: SessionId,
    },
    /// 定时触发（P3-A）。
    Trigger {
        /// 触发器名。
        name: String,
    },
    /// 外部来源。
    External {
        /// 来源。
        source: String,
    },
    /// 扩展的每轮注入（钩子 1）。
    Extension {
        /// 扩展名。
        name: String,
    },
}

/// 模型停下的原因（3.3）。有没有工具调用只看内容，和它无关（T3）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum StopReason {
    /// 正常说完。
    EndTurn,
    /// 要调用工具。
    ToolUse,
    /// 到了输出上限。
    MaxTokens,
    /// 拒绝回答。
    Refusal,
    /// 其他。
    Other,
}

/// 放行凭据（3.3）：`{ by, reason }`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Grant {
    /// 凭规则还是凭批准。
    pub by: GrantBy,
    /// 放行理由。
    pub reason: String,
}

/// 放行来源（3.3、T5）：调用在 `batch.approved` 里是 `Approval`，否则是 `Rule`。
/// 写出来是 `{"type":"Rule"}` 或 `{"type":"Approval"}`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum GrantBy {
    /// 权限规则放行。
    Rule,
    /// 人工批准放行。是哪一次批准，看日志里批准这个调用的那条 `Resumed{Approval{of, decisions}}`。
    Approval,
}

/// 工具结果的种类（3.3）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum ResultStatus {
    /// 成功。
    Ok,
    /// 出错，包括根本没跑（工具不存在、参数不合法）。
    Error,
    /// 被拒绝。
    Denied,
    /// 没开始就被取消。
    Skipped,
    /// 结果不明：开始了，不知道做没做成。
    Unknown,
}

/// 停下的原因（3.3）。没有 `Wait`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum SuspendReason {
    /// 等人工批准；这条事件的 seq 就是批准凭证。
    Approval {
        /// 被问到的调用。
        #[serde(default)]
        asks: Vec<Ask>,
    },
    /// 调用方要求停（`Cancel{Graceful}`）。
    Paused,
    /// 预算用完。
    Budget {
        /// 哪一种预算。
        kind: BudgetKind,
    },
    /// 被中断。
    Interrupted {
        /// 中断的原因。
        cause: InterruptCause,
    },
}

/// 一个被问到的调用（3.3）：`{ call, reason, summary }`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Ask {
    /// 哪个调用。
    pub call: CallId,
    /// 为什么要问。
    pub reason: String,
    /// 给批准人看的摘要。
    pub summary: String,
}

/// 预算的种类（3.3、3.9）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum BudgetKind {
    /// 步数。
    Steps,
    /// 花费。
    Cost,
}

/// 中断的原因（3.3）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum InterruptCause {
    /// 被调用方立刻停下（`Cancel{Now}`）或模型调用被取消。
    Cancelled,
    /// 进程崩溃后恢复（T14）。
    Crashed,
    /// 出错。
    Failed {
        /// 出错的种类。
        class: FailClass,
        /// 出错信息。
        message: String,
    },
}

/// 出错的种类（3.3）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum FailClass {
    /// 上下文超长。
    ContextOverflow,
    /// 临时错误。
    Transient,
    /// 厂商过载。
    Overloaded,
    /// 认证失败。
    Auth,
    /// 请求不合法。
    Invalid,
    /// 厂商拒绝。
    Refused,
    /// 被取消。
    Cancelled,
    /// 调模型之前的准备失败（钩子 1 或压缩器）。
    Prepare,
}

/// 继续的原因（3.3、3.4）。`Resumed` 事件和 `Resume` 输入共用。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum ResumeCause {
    /// 人工批准。
    Approval {
        /// 批准对应的 `Suspended{Approval}` 的 seq。
        of: Seq,
        /// 每个被问到的调用一条决定。
        #[serde(default)]
        decisions: Vec<CallDecision>,
    },
    /// 从 `Paused` 或 `Interrupted` 接着做。
    Continue,
    /// 换预算上限后接着做。
    Budget {
        /// 新的上限（绝对值，不是增量）。
        limits: Limits,
    },
}

/// 对一个调用的决定（S4：列表里不用元组）：`{ call, decision }`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CallDecision {
    /// 哪个调用。
    pub call: CallId,
    /// 决定。
    pub decision: Decision,
}

/// 批准人的决定（3.3）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Decision {
    /// 批准；可以带改过的参数（VW8、R11）。
    Approve {
        /// 改过的参数；没改就没有。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        edited_args: Option<Json>,
    },
    /// 拒绝。
    Reject {
        /// 给模型看的说明。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        note: Option<String>,
    },
}

/// 用量（3.3，口径见 R12）。既是事件体，也是输入里的字段。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Usage {
    /// 请求的模型条目。
    pub model: String,
    /// 实际服务的模型条目。
    pub served_by: String,
    /// 不走缓存的输入 token。
    pub input_tokens: u64,
    /// 输出 token，含思考。
    pub output_tokens: u64,
    /// 缓存读的 token。
    pub cache_read: u64,
    /// 缓存写的 token。
    pub cache_write: u64,
    /// 已用的上下文。
    pub context_used: u64,
    /// 上下文窗口大小。
    pub context_window: u64,
    /// 花费（百万分之一个货币单位）。
    pub cost_micros: u64,
    /// 有值表示这笔是某个工具报的（比如子 agent）。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub call: Option<CallId>,
}
