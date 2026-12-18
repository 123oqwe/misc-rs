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
