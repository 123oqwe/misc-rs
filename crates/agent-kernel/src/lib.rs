//! agent-kernel：只做决定的内核。
//!
//! 两个纯函数：`decide`（状态、输入、时间 → 事件和要做的事）和 `evolve`（状态、事件 → 新状态）。
//! 另有四个纯函数：`view`（发给模型的视图）、`truncate`（截断）、`wave`（分波）、`status`（对外状态）。
//! 栏杆：无条件 `#![no_std]`，不许 unsafe，clippy 禁 `_ =>`、unwrap、expect、panic、下标（X3、X14）。
//! 写法见本包的 AGENTS.md。

#![no_std]
#![forbid(unsafe_code)]
#![deny(
    clippy::wildcard_enum_match_arm,
    clippy::unwrap_used,
    clippy::expect_used,
    clippy::panic,
    clippy::indexing_slicing
)]

extern crate alloc;

mod block;
mod codec;
mod decide;
mod effect;
mod event;
mod evolve;
mod ids;
mod input;
pub mod prelude;
mod state;
mod status;
mod truncate;
mod tx;
mod view;
mod wave;
mod wire;

pub use block::{Block, GoneReason, Json, Labels};
pub use decide::decide;
pub use effect::{Effect, Reject, Step};
pub use event::{
    Ask, BudgetKind, CallDecision, Decision, Event, EventBody, FailClass, Grant, GrantBy,
    InterruptCause, Limits, Names, Origin, ResultStatus, ResumeCause, StopReason, SuspendReason,
    Usage, LOG_VERSION,
};
pub use evolve::evolve;
pub use ids::{BlobRef, CallId, Seq, SessionId};
pub use input::{
    Access, CallInfo, CancelMode, Compaction, Concurrency, EffectClass, GateItem, GateOutcome,
    InboundDraft, Input, PathAccess, ToolOutcome,
};
pub use state::{Batch, BatchCall, CallState, Phase, State, StopCause, StopWhy};
pub use status::{status, Status, SuspendKind};
pub use truncate::{truncate, TruncateLimits, TruncateMode, Truncated};
pub use view::{view, ViewEntry};
pub use wave::{conflicts, wave};
pub use wire::{Command, Progress, Update};
