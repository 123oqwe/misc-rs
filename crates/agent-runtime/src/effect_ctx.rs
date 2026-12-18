//! 四个执行器共用的上下文（R9）：`EffectCtx`，和它用到的两个小类型 `ToolSlot`、`ExtSlot`、一个别名 `ModelCallerFactory`。
//!
//! 驱动每发一个 effect，就把一份 `EffectCtx` 克隆交给执行器；自己持有数据、可克隆，交给 `tokio::spawn`（R20）。

use std::collections::BTreeMap;
use std::sync::Arc;

use agent_kernel::{Event, SessionId, State, TruncateLimits, Update};
use tokio::sync::broadcast;

use crate::handles::{CancelToken, Emitter, ModelCaller, RuntimeHandle};
use crate::registry::Table;
use crate::runtime::{AskMode, Diagnostics, Secrets};
use crate::traits::{Compactor, Effort, Env, Extension, ModelEntry, Provider, Store, Tool};

/// 给一个取消信号，造一个 `ModelCaller`（压缩器用，R21）。
pub type ModelCallerFactory = Arc<dyn Fn(CancelToken) -> ModelCaller + Send + Sync>;

/// 一个工具和它的 `emit` 口（R3、T15）。
#[derive(Clone)]
pub struct ToolSlot {
    /// 工具本身。
    pub tool: Arc<dyn Tool>,
    /// 已经带好 `owner` 的 `Emitter`：工具表里的工具是工具名，扩展交出的工具是扩展名。
    pub emit: Emitter,
}

/// 一个扩展和它的钩子时限（R7、R17）。
#[derive(Clone)]
pub struct ExtSlot {
    /// 名字表里的键。
    pub name: String,
    /// 扩展本身。
    pub ext: Arc<dyn Extension>,
    /// 钩子时限（毫秒）。
    pub timeout_ms: u64,
}

/// 四个执行器共用的上下文（R9）：自己持有数据、可克隆，交给 `tokio::spawn`（R20）。驱动每发一个 effect 克隆一份。
#[derive(Clone)]
#[non_exhaustive]
pub struct EffectCtx {
    /// 会话编号。
    pub session: SessionId,
    /// 会话的存储。
    pub store: Arc<dyn Store>,
    /// 会话的 Env。
    pub env: Arc<dyn Env>,
    /// 发这个 effect 那一刻的整份日志（含刚落的这一批）。只许三种读法：经 `agent_kernel::view`、经 `find_call`、从后往前按事件种类找；不许按下标取。
    pub log: Arc<Vec<Event>>,
    /// 同一刻折叠出的状态。
    pub state: Arc<State>,
    /// 装配好的系统提示词。
    pub system: String,
    /// 这次装配的全部工具，键是工具名（`spec().name`）。
    pub tools: Arc<BTreeMap<String, ToolSlot>>,
    /// 扩展，按 `names.extensions` 的顺序。
    pub extensions: Arc<Vec<ExtSlot>>,
    /// 压缩器。
    pub compactor: Arc<dyn Compactor>,
    /// 当前模型条目的 `protocol` 对应的 Provider。
    pub provider: Arc<dyn Provider>,
    /// 当前模型条目名。
    pub model: String,
    /// 当前模型条目。
    pub entry: ModelEntry,
    /// 全部模型条目。
    pub models: Arc<Table<ModelEntry>>,
    /// 秘密来源。
    pub secrets: Arc<dyn Secrets>,
    /// `names.effort` 解析出的档位。
    pub effort: Option<Effort>,
    /// 给一个取消信号，造一个 `ModelCaller`（压缩器用）。
    pub model_caller: ModelCallerFactory,
    /// 运行时句柄（交给 `ToolCtx.rt`）。
    pub rt: RuntimeHandle,
    /// 发 `Progress` 给订阅方的口；由 `driver::spawn` 换成会话自己的。
    pub updates: broadcast::Sender<Update>,
    /// 诊断出口，`None` 不写。
    pub diagnostics: Option<Arc<dyn Diagnostics>>,
    /// 这一代的取消信号。
    pub cancel: CancelToken,
    /// 中止宽限（毫秒），默认 2000。
    pub abort_grace_ms: u64,
    /// 截断上限。
    pub truncate: TruncateLimits,
    /// `SessionConfig.ask` 或 `Overrides.ask`。
    pub ask: AskMode,
    /// 装配结果里有扩展声明 `redacts`。
    pub redacts: bool,
}
