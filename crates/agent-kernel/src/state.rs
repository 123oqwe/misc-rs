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
