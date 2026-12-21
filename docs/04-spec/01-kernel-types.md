# 01 内核类型（agent-kernel）

结论：内核的全部公共类型在这里，一律用 include 指令放源码原文，名字以源码为准。每种事件、输入、要做的事各有一个 JSON 例子，取自冻结的向量文件，注明出处。序列化规则 S1–S6 见 `{#serde}`，`Unknown` 的读写见 `{#unknown}`。

- 源码在 `crates/agent-kernel/src/`。这些类型文件都冻结（Phase 0 写完）：`ids.rs`、`block.rs`、`event.rs`、`input.rs`、`effect.rs`、`state.rs`、`wire.rs`、`codec.rs`、`prelude.rs`。`status.rs` 里的类型冻结，只有函数 `status` 的函数体由任务卡写。
- 例子里的 JSON 是向量文件里那个对象的紧凑写法，键的先后和文件里一样。向量文件的路径都相对 `crates/agent-kernel/tests/data/`。
- 规则（decide、evolve）在 `02-kernel-rules.md`；视图、截断、切点、分波在 `03-kernel-view.md`。

## 标识 ids.rs {#ids}

- `Seq`：`u64`，从 1 起连续。`SessionStarted` 是 1。空日志的 `last_seq` 是 0。
- `SessionId`：字符串，内核不解释。格式由运行时在 Store 里查（G12）：必须匹配 `[a-z0-9][a-z0-9_-]{0,63}`，即小写字母、数字、`_`、`-`，1 到 64 个字符，第一个是字母或数字（`docs/02-architecture.md` 第 3 节 3.1）。
- `CallId`：`c<助手消息的 seq>_<序号>`。序号是这条助手消息里第几个 `ToolCall` 块，从 0 起。内核在 T3 收到模型回答时分配，厂商给的编号不存。例：seq 3 的助手消息里的两个调用是 `c3_0`、`c3_1`。
- `BlobRef`：`hash` 是内容的 sha256，64 位小写十六进制；`len` 是字节数；`media_type` 是媒体类型。
- `SessionId`、`CallId` 都是 `#[serde(transparent)]`：写出来就是一个 JSON 字符串，例如 `"c3_0"`。

<!-- include: crates/agent-kernel/src/ids.rs -->
```rust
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
```

## 内容块 block.rs {#block}

- 内核做决定时只看块的结构（种类、`ToolCall` 的 `id` 和 `name`），从不读 `Text.text`、`Thinking.text`、`Ref` 指向的内容。
- `ToolCall.raw` 有值 = 模型给的参数不是合法 JSON。
- `Gone.reason` 只有四种：`Redacted`、`NotKept`、`Erased`、`Withdrawn`。占位话由运行时换（`03-kernel-view.md` 的 VW6）。
- 不认识的 `type` 读成 `Block::Unknown(Json)`，写回原样（`{#unknown}`）。
- `Labels` 是 `BTreeSet<String>`：去重、升序，写成 JSON 数组。

<!-- include: crates/agent-kernel/src/block.rs -->
```rust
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
```

## 事件 event.rs {#event}

- 信封 `Event { v, seq, at_ms, body }`，`v` 现在是 `LOG_VERSION = 1`。
- 事件体 `EventBody` 有 11 种，外加不认识的 `Unknown`。反序列化手写在 `codec.rs`（S5）。
- 对外状态里的停因 `StopCause` 不带出错文字；事件里的 `InterruptCause::Failed` 带 `message`。

<!-- include: crates/agent-kernel/src/event.rs -->
```rust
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
```

### 11 种事件的例子 {#event-examples}

每行一条完整的事件（含信封）。“手写”表示向量里没有这种，照类型定义写；本表没有手写的。

| 事件 | 出处（文件，向量名） | JSON |
|---|---|---|
| `SessionStarted` | `vectors/evolve.json`，“E.SessionStarted”的 `given` 第 1 条 | `{"v":1,"seq":1,"at_ms":1700000000000,"body":{"type":"SessionStarted","session":"s1","root":"/work","names":{"model":"m","env":"local","compactor":"summary","tools":["read","edit"],"extensions":[],"profile":"default"},"limits":{"max_steps":2,"max_cost_micros":60},"labels":[]}}` |
| `Inbound` | `vectors/t01_send.json`，“Idle：T1.inbound > T1.idle > K3.prepare”的期望事件 | `{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]}}` |
| `AssistantMessage` | `vectors/t03_model_done.json`，“Model：T3.record > T3.tools”的期望事件第 1 条 | `{"v":1,"seq":3,"at_ms":1700000000003,"body":{"type":"AssistantMessage","content":[{"type":"Text","text":"a"},{"type":"ToolCall","id":"c3_0","name":"t","args":{}}],"stop":"ToolUse","model":"m","upto":2,"labels":[]}}` |
| `ToolStarted` | `vectors/t05_gated.json`，“Exec：T5.invalid > T5.wave”的期望事件 | `{"v":1,"seq":6,"at_ms":1700000000004,"body":{"type":"ToolStarted","call":"c3_0","grant":{"by":{"type":"Rule"},"reason":"ok"}}}` |
| `ToolResult` | `vectors/t05_gated.json`，“Exec：T5.invalid > T5.deny > T5.none_left > K4.step > K3.prepare”的期望事件第 1 条 | `{"v":1,"seq":5,"at_ms":1700000000004,"body":{"type":"ToolResult","call":"c3_0","status":"Error","content":[{"type":"Text","text":"bad"}],"labels":[]}}` |
| `Suspended` | `vectors/t01_send.json`，“Idle：T1.inbound > T1.idle > K3.budget_steps”的期望事件第 2 条 | `{"v":1,"seq":9,"at_ms":1700000000007,"body":{"type":"Suspended","reason":{"type":"Budget","kind":"Steps"}}}` |
| `Resumed` | `vectors/t06_resume_approval.json`，“AwaitApproval：T6.resumed > K4.gate”的期望事件 | `{"v":1,"seq":6,"at_ms":1700000000005,"body":{"type":"Resumed","cause":{"type":"Approval","of":5,"decisions":[{"call":"c3_0","decision":{"type":"Approve"}}]}}}` |
| `Compacted` | `vectors/t02_prepared.json`，“Model：T2.usage > T2.compacted > T2.call_model”的期望事件第 2 条 | `{"v":1,"seq":7,"at_ms":1700000000005,"body":{"type":"Compacted","upto":3,"summary":[{"type":"Text","text":"sum"}],"labels":[]}}` |
| `Usage` | `vectors/t02_prepared.json`，“Model：T2.usage > T2.bad_cut”的期望事件第 1 条 | `{"v":1,"seq":3,"at_ms":1700000000002,"body":{"type":"Usage","model":"m","served_by":"m","input_tokens":10,"output_tokens":5,"cache_read":0,"cache_write":0,"context_used":15,"context_window":1000,"cost_micros":30}}` |
| `Custom` | `vectors/t15_custom_emit.json`，“Idle：T15.custom”的期望事件 | `{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Custom","owner":"ext","kind":"k","data":{}}}` |
| `Ended` | `vectors/t11_cancel_end.json`，“Idle：T11.end”的期望事件 | `{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Ended"}}` |

几种变体的写法（都取自向量，只列事件体里那一段）：

| 写法 | 出处（文件，向量名） | JSON |
|---|---|---|
| `Usage` 带 `call`（工具报的用量） | `vectors/t05_gated.json`，“Exec：T5.invalid > T5.none_left > K4.step > K3.budget_cost”的 `given` 第 6 条 | `{"type":"Usage","model":"m","served_by":"m","input_tokens":10,"output_tokens":5,"cache_read":0,"cache_write":0,"context_used":15,"context_window":1000,"cost_micros":30,"call":"c3_0"}` |
| `ToolStarted` 的 `grant.by = Approval` | `vectors/t05_gated.json`，“grant.by 两种都有：一个批准过（Approval）、一个规则放行（Rule），同一波开始”的期望事件第 1 条 | `{"type":"ToolStarted","call":"c3_0","grant":{"by":{"type":"Approval"},"reason":"ask"}}` |
| `Suspended{Approval}` | `vectors/evolve.json`，“E.Suspended.Approval”的 `given` 第 5 条 | `{"type":"Suspended","reason":{"type":"Approval","asks":[{"call":"c3_0","reason":"ask","summary":"s"}]}}` |
| `Suspended{Interrupted{Failed}}` | `vectors/t02_prepared.json`，“事故：压缩切点不合法”的期望事件第 2 条 | `{"type":"Suspended","reason":{"type":"Interrupted","cause":{"type":"Failed","class":"Prepare","message":"compaction cut 5 is not a legal cut"}}}` |
| `Suspended{Interrupted{Cancelled}}` | `vectors/evolve.json`，“E.Suspended.Interrupted”的 `given` 第 3 条 | `{"type":"Suspended","reason":{"type":"Interrupted","cause":{"type":"Cancelled"}}}` |
| `Suspended{Paused}` | `vectors/t09_cancel_graceful.json`，“Model：T9.paused”的期望事件 | `{"type":"Suspended","reason":{"type":"Paused"}}` |
| `Resumed{Continue}` | `vectors/t12_resume_continue.json`，“事故：暂停时迟到的回答落了，继续后去过闸门”的期望事件 | `{"type":"Resumed","cause":{"type":"Continue"}}` |
| `ToolResult{Unknown}`，内容是 `note` | `vectors/t07_tool_done.json`，“事故：批准时改了参数，工具回说明为空的 Unknown（note 只有那句话）”的期望事件 | `{"type":"ToolResult","call":"c3_0","status":"Unknown","content":[{"type":"Text","text":"[The approver changed the arguments to: {\"x\":1}]"}],"labels":[]}` |

## 输入 input.rs {#input}

- 11 种输入。调用方给的：`Send`、`Resume`、`Cancel`。运行时给的：`Recover`、`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`Gated`、`ToolDone`、`CustomEmit`。
- `Resume.cause` 的类型 `ResumeCause` 和事件 `Resumed.cause` 是同一个类型。
- `ModelDone.usage` 不是 `Option`：模型回答一定带用量。别的回报的 `usage` 是 `Option`。
- `CallInfo` 是工具自己报的这次调用的事实。内核只看 `concurrency`（分波用），`effect`、`paths`、`summary` 不看。

<!-- include: crates/agent-kernel/src/input.rs -->
```rust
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
```

### 11 种输入的例子 {#input-examples}

| 输入 | 出处（文件，向量名） | JSON |
|---|---|---|
| `Send` | `vectors/t01_send.json`，“Idle：T1.inbound > T1.idle > K3.prepare”的 `input` | `{"type":"Send","inbound":{"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]}}` |
| `Send` 带 `request_id` | `vectors/t01_send.json`，“Idle：T1.dup”的 `input` | `{"type":"Send","inbound":{"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]},"request_id":"r1"}` |
| `Resume` | `vectors/t12_resume_continue.json`，“Stopped{Paused}：T12.resumed > K4.wait”的 `input` | `{"type":"Resume","cause":{"type":"Continue"}}` |
| `Resume{Approval}` | `vectors/t06_resume_approval.json`，“Idle：T6.not_awaiting”的 `input` | `{"type":"Resume","cause":{"type":"Approval","of":1,"decisions":[]}}` |
| `Resume{Budget}` | `vectors/t13_resume_budget.json`，“Stopped{Budget}：T13.resumed > K4.step > K3.prepare”的 `input` | `{"type":"Resume","cause":{"type":"Budget","limits":{"max_steps":4,"max_cost_micros":260}}}` |
| `Cancel` | `vectors/t09_cancel_graceful.json`，“Model：T9.paused”的 `input` | `{"type":"Cancel","mode":"Graceful"}` |
| `Recover` | `vectors/t14_recover.json`，“Idle：T14.quiet”的 `input` | `{"type":"Recover"}` |
| `Prepared` | `vectors/t02_prepared.json`，“Model：T2.usage > T2.bad_cut”的 `input` | `{"type":"Prepared","epoch":1,"force":false,"injected":[],"compaction":{"upto":2,"summary":[{"type":"Text","text":"sum"}],"labels":[]},"usage":{"model":"m","served_by":"m","input_tokens":10,"output_tokens":5,"cache_read":0,"cache_write":0,"context_used":15,"context_window":1000,"cost_micros":30}}` |
| `PrepareFailed` | `vectors/t02b_prepare_failed.json`，“Model：T2b.usage > T2b.failed”的 `input` | `{"type":"PrepareFailed","epoch":1,"message":"hook failed","usage":{"model":"m","served_by":"m","input_tokens":10,"output_tokens":5,"cache_read":0,"cache_write":0,"context_used":15,"context_window":1000,"cost_micros":30}}` |
| `ModelDone` | `vectors/t03_model_done.json`，“Model：T3.record > T3.tools”的 `input` | `{"type":"ModelDone","epoch":1,"upto":2,"content":[{"type":"Text","text":"a"},{"type":"ToolCall","id":"p0","name":"t","args":{}}],"stop":"ToolUse","usage":{"model":"m","served_by":"m","input_tokens":10,"output_tokens":5,"cache_read":0,"cache_write":0,"context_used":15,"context_window":1000,"cost_micros":35},"model":"m","served_by":"m","labels":[]}` |
| `ModelFailed` | `vectors/t04_model_failed.json`，“Model：T4.usage > T4.force”的 `input` | `{"type":"ModelFailed","epoch":1,"class":"ContextOverflow","message":"model error","usage":{"model":"m","served_by":"m","input_tokens":10,"output_tokens":5,"cache_read":0,"cache_write":0,"context_used":15,"context_window":1000,"cost_micros":5}}` |
| `Gated` | `vectors/t05_gated.json`，“Exec：T5.invalid > T5.deny > T5.none_left > K4.step > K3.prepare”的 `input` | `{"type":"Gated","epoch":1,"outcomes":[{"call":"c3_0","outcome":{"type":"Invalid","error":"bad"}},{"call":"c3_1","outcome":{"type":"Deny","reason":"no"}}]}` |
| `Gated` 带 `Allow` | `vectors/t05_gated.json`，“grant.by 两种都有：一个批准过（Approval）、一个规则放行（Rule），同一波开始”的 `input` | `{"type":"Gated","epoch":6,"outcomes":[{"call":"c3_0","outcome":{"type":"Allow","info":{"concurrency":{"type":"Shared"},"effect":"ReadOnly","paths":[],"summary":"s"},"reason":"ask"}},{"call":"c3_1","outcome":{"type":"Allow","info":{"concurrency":{"type":"Shared"},"effect":"ReadOnly","paths":[],"summary":"s"},"reason":"ok"}}]}` |
| `ToolDone` | `vectors/t07_tool_done.json`，“Exec：T7.usage > T7.result > T7.exec > K4.wait”的 `input` | `{"type":"ToolDone","call":"c3_0","outcome":{"type":"Ok","content":[{"type":"Text","text":"r"}],"labels":[]},"usage":{"model":"m","served_by":"m","input_tokens":10,"output_tokens":5,"cache_read":0,"cache_write":0,"context_used":15,"context_window":1000,"cost_micros":30}}` |
| `CustomEmit` | `vectors/t15_custom_emit.json`，“Idle：T15.custom”的 `input` | `{"type":"CustomEmit","owner":"ext","kind":"k","data":{}}` |

## 要做的事、拒绝码、Step effect.rs {#effect}

- `Effect` 有 5 种：`Prepare`、`CallModel`、`Gate`、`Exec`、`Abort`。`Prepare`、`CallModel`、`Gate` 带着发出时的 `epoch`，回报原样带回。
- `Reject` 是封闭集合，10 个码，写成字符串，例如 `"Stale"`。每个码由哪条规则给出，见 `02-kernel-rules.md` 的 `{#reject}`。
- `Step` 不做序列化。向量里的期望写成 `{"accepted":{"events":[],"effects":[]}}` 或 `{"rejected":"Stale"}`。

<!-- include: crates/agent-kernel/src/effect.rs -->
```rust
//! decide 的产出（3.5、T16）：要做的事、拒绝原因、`Step`。

use crate::prelude::*;

/// 要做的事（3.5）：5 种。每个发出去的 effect 运行时恰好回一个输入（R10）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Effect {
    /// 跑钩子 1 和压缩器。
    Prepare {
        /// 发出时的 epoch，回报原样带回（K2）。
        epoch: Seq,
        /// 是否强制压缩。
        force: bool,
        /// 允许的压缩切点，升序。
        #[serde(default)]
        cuts: Vec<Seq>,
    },
    /// 调模型。
    CallModel {
        /// 发出时的 epoch，回报原样带回（K2）。
        epoch: Seq,
        /// 发出这个 effect 时日志的最后一条 seq；视图截到这里。
        upto: Seq,
    },
    /// 过闸门。
    Gate {
        /// 发出时的 epoch，回报原样带回（K2）。
        epoch: Seq,
        /// 这一批里所有还没开始的调用。
        #[serde(default)]
        calls: Vec<CallId>,
        /// 这一批里日志上已有批准的调用。
        #[serde(default)]
        approved: Vec<CallId>,
    },
    /// 执行一个调用；它的 `ToolStarted` 已经落盘。
    Exec {
        /// 哪个调用。
        call: CallId,
    },
    /// 停掉本进程里这个会话所有在途的事。
    Abort,
}

/// 拒绝原因（T16）：封闭集合。被拒绝的输入不产生事件。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum Reject {
    /// 会话已经关闭。
    Ended,
    /// 批准对应的不是当前这次停下（T6）。
    StaleApproval,
    /// 决定没有正好覆盖被问到的调用（T6）。
    BadDecisions,
    /// 现在不在等批准（T6）。
    NotAwaitingApproval,
    /// 没有可以继续的（T12、T13）。
    NothingToResume,
    /// 没有在跑的事，不用停（T9、T10）。
    NothingRunning,
    /// 已经停了（T9、T10）。
    AlreadyStopped,
    /// 预算不够，要先给新上限（T12、T13）。
    NeedBudget,
    /// 回报对不上当前的 epoch、阶段或调用（K2、T2–T7）。
    Stale,
    /// `Gated` 的结果没有正好覆盖所有 `Pending` 调用（T5）。
    Unexpected,
}

/// decide 的结果：接受（事件和要做的事）或拒绝。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Step {
    /// 接受：先落这些事件，再做这些事。
    Accepted {
        /// 要落盘的事件，seq 连续。
        events: Vec<Event>,
        /// 落盘之后要做的事。
        effects: Vec<Effect>,
    },
    /// 拒绝：不产生事件。
    Rejected(Reject),
}
```

### 5 种要做的事的例子 {#effect-examples}

| 要做的事 | 出处（文件，向量名） | JSON |
|---|---|---|
| `Prepare` | `vectors/t01_send.json`，“Idle：T1.inbound > T1.idle > K3.prepare”的期望 effect | `{"type":"Prepare","epoch":1,"force":false,"cuts":[]}` |
| `Prepare` 强制压缩 | `vectors/t04_model_failed.json`，“Model：T4.usage > T4.force”的期望 effect | `{"type":"Prepare","epoch":1,"force":true,"cuts":[]}` |
| `CallModel` | `vectors/t02_prepared.json`，“Model：T2.usage > T2.compacted > T2.call_model”的期望 effect | `{"type":"CallModel","epoch":1,"upto":7}` |
| `Gate` | `vectors/t03_model_done.json`，“Model：T3.record > T3.tools”的期望 effect | `{"type":"Gate","epoch":1,"calls":["c3_0"],"approved":[]}` |
| `Exec` | `vectors/t05_gated.json`，“Exec：T5.invalid > T5.wave”的期望 effect | `{"type":"Exec","call":"c3_0"}` |
| `Abort` | `vectors/t10_cancel_now.json`，“Model：T10.cancelled”的期望 effect | `{"type":"Abort"}` |

拒绝的写法：`vectors/t04_model_failed.json`，“事故：立刻停之后被中止的模型调用回 Cancelled（过期，拒绝）”的期望是 `{"rejected":"Stale"}`。

## 状态 state.rs {#state}

- `State` 全部由 `evolve` 折叠事件得到。`decide` 只读它（`&State`），不改它。
- `State::new()` 是空状态：`last_seq` 为 0，阶段 `Idle`，其余为 0、空或 `None`。之后第一条事件是 `SessionStarted`。
- `owed()`（欠一次模型调用）和 `resting()` 已经是真实现，冻结，任务卡直接调用：
  - `owed()` = `last_inbound > last_upto` 或 `last_result > last_msg`。
  - `resting()` = `batch` 不是 `None` → `Exec`；否则 `owed()` → `Model`；否则 `Idle`。
- 阶段只有 6 个：`Idle`、`Model`、`AwaitApproval{susp_seq}`、`Exec`、`Stopped{why}`、`Ended`。
- 状态里不放出错文字：`StopCause` 比事件里的 `InterruptCause` 少了 `Failed.message`。
- 阶段是 `Stopped{Budget}` 或 `Stopped{Interrupted}` 时，`epoch` 一定等于让它停下的那条 `Suspended` 的 seq。
- `cuts` 是合法的压缩切点，升序；怎么算见 `03-kernel-view.md` 的 `{#cuts}`。
- `batch` 为 `None` 时不写出（S3）；`cuts`、`request_ids` 总是写出。

<!-- include: crates/agent-kernel/src/state.rs -->
```rust
//! 状态（3.6）：全部由 evolve 折叠事件得到，decide 不改它（总原则 1）。

use crate::prelude::*;

/// 内核状态（3.6）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct State {
    /// 最后一条事件的 seq；空日志是 0。
    pub last_seq: Seq,
    /// 会话编号。
    pub session: SessionId,
    /// 装配用到的名字。
    pub names: Names,
    /// 预算上限。
    pub limits: Limits,
    /// 阶段。
    pub phase: Phase,
    /// 最近一条“让在途的事作废”的事件的 seq（K2）。
    pub epoch: Seq,
    /// 已走的步数；一步 = 一条 `AssistantMessage`。
    pub steps: u32,
    /// 已花的钱（百万分之一个货币单位）。
    pub cost_micros: u64,
    /// 最近一条 `Inbound` 的 seq；没有是 0。
    pub last_inbound: Seq,
    /// 最近一条 `AssistantMessage` 的 seq。
    pub last_msg: Seq,
    /// 最近一条 `AssistantMessage` 的 upto。
    pub last_upto: Seq,
    /// 最近一条 `ToolResult` 的 seq。
    pub last_result: Seq,
    /// 当前没收尾的一批调用。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub batch: Option<Batch>,
    /// 合法的压缩切点，升序。
    #[serde(default)]
    pub cuts: Vec<Seq>,
    /// 最近一次压缩概括到哪条 seq。
    pub compacted_upto: Seq,
    /// 这一步里是否已经压缩过。
    pub compacted_this_step: bool,
    /// 见过的 `request_id`。
    #[serde(default)]
    pub request_ids: BTreeSet<String>,
}

impl State {
    /// 空状态：还没有任何事件。之后第一条事件是 `SessionStarted`。
    pub fn new() -> State {
        State {
            last_seq: 0,
            session: SessionId::default(),
            names: Names::default(),
            limits: Limits::default(),
            phase: Phase::Idle,
            epoch: 0,
            steps: 0,
            cost_micros: 0,
            last_inbound: 0,
            last_msg: 0,
            last_upto: 0,
            last_result: 0,
            batch: None,
            cuts: Vec::new(),
            compacted_upto: 0,
            compacted_this_step: false,
            request_ids: BTreeSet::new(),
        }
    }

    /// 3.6 的 owed：欠一次模型调用 = `last_inbound > last_upto` 或 `last_result > last_msg`。
    pub fn owed(&self) -> bool {
        self.last_inbound > self.last_upto || self.last_result > self.last_msg
    }

    /// 3.6 的 resting：批没收尾（`batch` 不是 `None`）是 `Exec`；否则欠一次模型调用是 `Model`；否则 `Idle`。
    pub fn resting(&self) -> Phase {
        if self.batch.is_some() {
            Phase::Exec
        } else if self.owed() {
            Phase::Model
        } else {
            Phase::Idle
        }
    }
}

impl Default for State {
    /// 同 `State::new()`。
    fn default() -> State {
        State::new()
    }
}

/// 阶段（3.6）：只有 6 个。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Phase {
    /// 空闲。
    Idle,
    /// 发了 `Prepare` 或 `CallModel`，在等回报。
    Model,
    /// 等人工批准。
    AwaitApproval {
        /// 当前这次 `Suspended{Approval}` 的 seq。
        susp_seq: Seq,
    },
    /// 过闸门或执行工具。
    Exec,
    /// 停着。
    Stopped {
        /// 为什么停。
        why: StopWhy,
    },
    /// 永久关闭。
    Ended,
}

/// 停着的原因（3.6 的 `Stopped{why}`）：对应 `Suspended` 的 `Paused`、`Budget`、`Interrupted`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum StopWhy {
    /// 调用方要求停。
    Paused,
    /// 预算用完。
    Budget {
        /// 哪一种预算。
        kind: BudgetKind,
    },
    /// 被中断。
    Interrupted {
        /// 中断的原因：事件里的 `InterruptCause` 去掉出错文字（I6）。
        cause: StopCause,
    },
}

/// 状态里的中断原因：`InterruptCause` 去掉 `message`。状态里不放出错文字（I6）；
/// 要出错文字，看让它停下的那条 `Suspended`（它的 seq 就是 `epoch`）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum StopCause {
    /// 被调用方立刻停下（`Cancel{Now}`）或模型调用被取消。
    Cancelled,
    /// 进程崩溃后恢复（T14）。
    Crashed,
    /// 出错。
    Failed {
        /// 出错的种类。
        class: FailClass,
    },
}

/// 当前没收尾的一批调用（3.6）：一条 `AssistantMessage` 里的全部 `ToolCall`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Batch {
    /// 这批调用所在的 `AssistantMessage` 的 seq。
    pub msg: Seq,
    /// 每个调用和它的状态，按模型给的顺序。
    #[serde(default)]
    pub calls: Vec<BatchCall>,
    /// 当前等批准的调用。
    #[serde(default)]
    pub asks: Vec<CallId>,
    /// 日志上已有批准的调用。
    #[serde(default)]
    pub approved: Vec<CallId>,
}

/// 一批里的一个调用（S4：列表里不用元组）：`{ id, state }`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BatchCall {
    /// 调用编号。
    pub id: CallId,
    /// 调用的状态。
    pub state: CallState,
}

/// 调用的状态（3.6）：只有三个，没有“已放行”。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum CallState {
    /// 没开始。
    Pending,
    /// 落了 `ToolStarted`，还没有结果。
    Running,
    /// 有结果了。
    Done,
}
```

状态的 JSON 例子（`vectors/evolve.json`，“E.Suspended.Approval”的 `expect_state`；折叠的事件是 `SessionStarted`、`Inbound`、带一个调用的 `AssistantMessage`、`Usage`、`Suspended{Approval}`）：

```json
{"last_seq":5,"session":"s1","names":{"model":"m","env":"local","compactor":"summary","tools":["read","edit"],"extensions":[],"profile":"default"},"limits":{"max_steps":2,"max_cost_micros":60},"phase":{"type":"AwaitApproval","susp_seq":5},"epoch":5,"steps":1,"cost_micros":35,"last_inbound":2,"last_msg":3,"last_upto":2,"last_result":0,"batch":{"msg":3,"calls":[{"id":"c3_0","state":"Pending"}],"asks":["c3_0"],"approved":[]},"cuts":[],"compacted_upto":0,"compacted_this_step":false,"request_ids":[]}
```

## 对外状态 status.rs {#status}

结论：`status(state)` 只看 `state.phase`，按下表算。`Interrupted` 的 `of` 取 `state.epoch`。函数体由任务卡写；类型冻结。

<!-- include: crates/agent-kernel/src/status.rs -->
```rust
//! 对外状态（3.3）：由状态算出。

use crate::prelude::*;

/// 对外的会话状态（3.3、R15）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Status {
    /// 空闲。
    Idle,
    /// 在跑。
    Running,
    /// 停着，等调用方。
    Suspended {
        /// 停的种类。
        reason: SuspendKind,
    },
    /// 被中断。
    Interrupted {
        /// 中断的原因（出错时只带 class，不带出错文字）。
        cause: StopCause,
        /// 让它停下的那条 `Suspended` 的 seq（= `state.epoch`）。要出错文字，用 `subscribe(of)` 取那条事件。
        of: Seq,
    },
    /// 永久关闭。
    Ended,
}

/// 对外状态里停的种类（3.3）：`Approval | Paused | Budget`。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum SuspendKind {
    /// 等人工批准。
    Approval {
        /// 那条 `Suspended` 事件的 seq；批准时要带上它。
        of: Seq,
    },
    /// 调用方要求停。
    Paused,
    /// 预算用完。
    Budget {
        /// 哪一种预算。
        kind: BudgetKind,
    },
}

/// 由状态算出对外状态（3.3）。`Stopped{Interrupted{cause}}` → `Interrupted{cause, of: state.epoch}`。桩：恒为 `Idle`。
pub fn status(state: &State) -> Status {
    let _ = state;
    Status::Idle
}
```

| 阶段 | 对外状态 | JSON |
|---|---|---|
| `Idle` | `Idle` | `{"type":"Idle"}` |
| `Model` | `Running` | `{"type":"Running"}` |
| `Exec` | `Running` | `{"type":"Running"}` |
| `AwaitApproval{susp_seq}` | `Suspended{Approval{of: susp_seq}}` | `{"type":"Suspended","reason":{"type":"Approval","of":5}}` |
| `Stopped{Paused}` | `Suspended{Paused}` | `{"type":"Suspended","reason":{"type":"Paused"}}` |
| `Stopped{Budget{kind}}` | `Suspended{Budget{kind}}` | `{"type":"Suspended","reason":{"type":"Budget","kind":"Cost"}}` |
| `Stopped{Interrupted{cause}}` | `Interrupted{cause, of: state.epoch}` | `{"type":"Interrupted","cause":{"type":"Cancelled"},"of":3}` |
| `Ended` | `Ended` | `{"type":"Ended"}` |

- `Stopped{Paused}` 时可能还有在途的模型调用或工具，对外状态照样是 `Suspended{Paused}`。
- 要出错文字的调用方用 `subscribe(of)` 取那条 `Suspended` 事件；状态里没有出错文字。

用来测 `status` 的固定例子。前 8 条：把 `vectors/evolve.json` 里这条向量的 `given` 从 `State::new()` 折叠，再算 `status`。后 2 条：把 golden 日志整份折叠。

| 来源 | 期望的 `status` |
|---|---|
| `evolve.json` “E.SessionStarted” | `{"type":"Idle"}` |
| `evolve.json` “E.Inbound + E.Inbound.idle” | `{"type":"Running"}` |
| `evolve.json` “E.AM + E.AM.batch + E.AM.resting” | `{"type":"Running"}` |
| `evolve.json` “E.Suspended.Approval” | `{"type":"Suspended","reason":{"type":"Approval","of":5}}` |
| `evolve.json` “E.Suspended.Paused” | `{"type":"Suspended","reason":{"type":"Paused"}}` |
| `evolve.json` “E.Suspended.Budget” | `{"type":"Suspended","reason":{"type":"Budget","kind":"Cost"}}` |
| `evolve.json` “E.Suspended.Interrupted” | `{"type":"Interrupted","cause":{"type":"Cancelled"},"of":3}` |
| `evolve.json` “E.Ended” | `{"type":"Ended"}` |
| `golden/v1/stale_usage.jsonl` | `{"type":"Interrupted","cause":{"type":"Failed","class":"Transient"},"of":15}` |
| `golden/v1/end.jsonl` | `{"type":"Ended"}` |

## 订阅和命令的线上类型 wire.rs {#wire}

- `Command`、`Update`、`Progress` 是运行时和前端之间传的三个类型，放在内核包里，内核的规则不用它们。
- `Update` 上有一条长期保留的 lint 例外：`#[allow(clippy::large_enum_variant, reason = "事件是这个枚举的主要内容；把它装箱只会让每条事件多一次分配")]`。冻结的公开类型不为过 lint 改形状。

<!-- include: crates/agent-kernel/src/wire.rs -->
```rust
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
```

## 手写的反序列化 codec.rs {#codec}

结论：`Block` 和 `EventBody` 的反序列化手写在这里，已是真实现，冻结。写出用类型上的 derive。

<!-- include: crates/agent-kernel/src/codec.rs -->
```rust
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
```

### Unknown 的读写 {#unknown}

读：

1. 先把这一段读成 `Json`（`serde_json::Value`）。
2. 取 `type`。没有 `type`，或它不是字符串：报错，错误是 serde 的 `missing_field("type")`，原文 ``missing field `type` ``。
3. `type` 是认识的种类（`Block` 的 7 种、`EventBody` 的 11 种）：按这个变体的字段严格读。字段缺了或类型不对就报错，不会退成 `Unknown`。多出来的、不认识的字段读的时候丢掉（serde 的默认做法）。
4. `type` 不认识：整段原样放进 `Block::Unknown(Json)` 或 `EventBody::Unknown(Json)`，`Json` 里含 `type` 本身。

写：

1. `Unknown(Json)` 标了 `#[serde(untagged)]`：把里面的 `Json` 原样写出，不加别的键。
2. 键的先后：`serde_json` 的 `Map` 在没开 `preserve_order` 时是有序映射，写出时每一层都按键名的字典序（逐字节比）。所以 `Unknown` 写回的值和读进来的值相等，但键的先后可能变：读进 `{"type":"X","b":1,"a":2}`，写出 `{"a":2,"b":1,"type":"X"}`。`ToolCall.args`、`Custom.data`、`Opaque.data` 这些 `Json` 字段同理。
3. 认识的种类按 Rust 结构里字段的先后写出，例如信封是 `v`、`seq`、`at_ms`、`body`。
4. 全工作区不许开 `serde_json/preserve_order`（CI 查）。开了，键的先后就跟着读入的先后走，上面第 2 条不再成立。

内核里的 `Unknown`：

- `evolve` 遇到 `EventBody::Unknown` 只推进 `last_seq`。
- `view` 不放 `Unknown` 事件；块里的 `Block::Unknown` 原样留在内容里。
- 测试：`crates/agent-kernel/tests/codec_roundtrip.rs` 的 `unknown_event_kept_as_is`（读 `{"type":"FromTheFuture","x":[1,2,3],"nested":{"type":"Text"}}` 成 `EventBody::Unknown`，写回相等）和 `unknown_block_kept_as_is`（`Inbound` 内容里的 `{"type":"Video","blob":{"hash":"abc","len":1,"media_type":"video/mp4"}}` 读成 `Block::Unknown`，写回相等）。

## 序列化约定 S1–S6 {#serde}

| 规则 | 写法 | 例子 | 反例 |
|---|---|---|---|
| S1 信封 | `Event { v, seq, at_ms, body }`，`v = 1` | `{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Ended"}}` | `{"version":1,"seq":2,"at_ms":1700000000001,"type":"Ended"}`（键名不对，事件体没放进 `body`） |
| S2 枚举 | 带数据的枚举写成 `{"type":"变体名", 其余字段}`；变体名照 Rust 写（大驼峰），字段名蛇形；只有单元变体的枚举写成字符串，例外只有 `GrantBy`，写成 `{"type":"Rule"}` 或 `{"type":"Approval"}` | `{"type":"Suspended","reason":{"type":"Budget","kind":"Steps"}}`；`"status":"Ok"`；`"mode":"Graceful"` | `{"Suspended":{"reason":{"Budget":{"kind":"Steps"}}}}`（外部标签）；`"status":{"type":"Ok"}`（单元枚举不许写成对象，`GrantBy` 除外）；`{"type":"suspended"}`（小写） |
| S3 可空和列表 | `Option` 字段：`#[serde(default, skip_serializing_if = "Option::is_none")]`，为空就不写这个键；`Vec`、`Labels`：`#[serde(default)]`，总是写出，读的时候缺了当空 | `Inbound` 没有 `request_id` 时不写这个键；`"labels":[]` 总在 | `"request_id":null`；空的 `labels` 不写 |
| S4 列表里不用元组 | 列表元素用带名字段的结构 | `{"call":"c3_0","outcome":{"type":"Deny","reason":"no"}}` | `["c3_0",{"type":"Deny","reason":"no"}]` |
| S5 不认识的种类 | `EventBody`、`Block` 的 `type` 不认识：整条留成 `Unknown(Json)`，写回原样（键按字典序，见 `{#unknown}`） | `{"type":"FromTheFuture","x":[1,2,3],"nested":{"type":"Text"}}` 读成 `EventBody::Unknown` | 没有 `type` 的块读成 `Unknown`（应当报错）；认识的种类字段不对时读成 `Unknown`（应当报错） |
| S6 版本闸 | 打开日志时 `v` 大于 `LOG_VERSION`（现在是 1）就拒绝，错误 `UnsupportedLogVersion`，命令行退出码 1。由运行时打开日志时查，内核的 `codec.rs` 不查。给已有枚举加变体要把 `v` 加一；加可选字段不用，但必须 `#[serde(default)]` | `"v":1` 的日志照常打开 | `"v":2` 的日志被当成 1 读下去 |

- 由 `crates/agent-kernel/tests/codec_roundtrip.rs`（每种事件一个往返测试，外加两个 `Unknown` 测试和一个畸形输入测试，共 14 个）和 `tests/vectors_parse.rs`（全部向量和 golden 读了再写和原值相等）守着；都是冻结资产。

## prelude.rs {#prelude}

- 内核每个源码文件开头写 `use crate::prelude::*;`。
- 里面有 alloc 的 `String`、`ToString`、`Vec`、`Box`、`BTreeMap`、`BTreeSet`、`format!`、`vec!`，serde 的两个 derive，本包全部公共类型，以及 decide 用的 `Tx`（`pub(crate)`）。冻结。

<!-- include: crates/agent-kernel/src/prelude.rs -->
```rust
//! 内核每个文件开头写 `use crate::prelude::*;`。
//!
//! 这里放 alloc 里常用的类型和宏、serde 的两个 derive、本包的全部公共类型，以及 decide 用的 `Tx`。
//! 内核是 `#![no_std]`：没有 std，集合只用 alloc 里的 `BTreeMap`、`BTreeSet`。

pub use alloc::boxed::Box;
pub use alloc::collections::{BTreeMap, BTreeSet};
pub use alloc::string::{String, ToString};
pub use alloc::vec::Vec;
pub use alloc::{format, vec};
pub use serde::{Deserialize, Serialize};

pub use crate::block::{Block, GoneReason, Json, Labels};
pub use crate::effect::{Effect, Reject, Step};
pub use crate::event::{
    Ask, BudgetKind, CallDecision, Decision, Event, EventBody, FailClass, Grant, GrantBy,
    InterruptCause, Limits, Names, Origin, ResultStatus, ResumeCause, StopReason, SuspendReason,
    Usage, LOG_VERSION,
};
pub use crate::ids::{BlobRef, CallId, Seq, SessionId};
pub use crate::input::{
    Access, CallInfo, CancelMode, Compaction, Concurrency, EffectClass, GateItem, GateOutcome,
    InboundDraft, Input, PathAccess, ToolOutcome,
};
pub use crate::state::{Batch, BatchCall, CallState, Phase, State, StopCause, StopWhy};
pub use crate::status::{Status, SuspendKind};
pub use crate::truncate::{TruncateLimits, TruncateMode, Truncated};
pub use crate::view::ViewEntry;
pub use crate::wire::{Command, Progress, Update};

pub(crate) use crate::tx::Tx;
```
