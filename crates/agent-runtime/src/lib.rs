//! agent-runtime：只管执行（第 2 节、第 4 节）。
//!
//! 六个接口和上下文类型（4.1）、运行时自己的小类型（R1、R3）、调外来代码的护栏（R7、R10）、名字表（5.1）、装配（4.4）、内容入口（RT9）、
//! 驱动循环（4.3）、四个执行器（R9）、订阅（RT8）、七个调用（4.2）、编译期断言（R20）、测试件（R19）。
//! 内核已有的类型一律从内核重新导出，不另定义（4.2、N60）。运行时不认识任何文件格式（第 2 节）。

mod assemble;
mod assert_send;
mod driver;
mod effect_ctx;
pub mod effects;
mod guard;
mod handles;
mod ingest;
mod links;
pub mod os;
mod registry;
mod runtime;
pub mod seam;
mod subscribe;
#[cfg(feature = "testkit")]
pub mod testkit;
mod traits;

pub use agent_kernel::{
    truncate, Access, Ask, BlobRef, Block, BudgetKind, CallDecision, CallId, CallInfo, CancelMode,
    Command, Concurrency, Decision, Effect, EffectClass, Event, EventBody, FailClass, GoneReason,
    InboundDraft, Input, InterruptCause, Json, Labels, Limits, Names, Origin, PathAccess, Progress,
    Reject, ResultStatus, ResumeCause, Seq, SessionId, State, Status, StopCause, StopReason,
    SuspendKind, SuspendReason, ToolOutcome, TruncateLimits, TruncateMode, Update, Usage,
    LOG_VERSION,
};

pub use effect_ctx::{EffectCtx, ExtSlot, ModelCallerFactory, ToolSlot};
pub use guard::{guarded, GuardFail, PANIC_NOT_TEXT};
pub use handles::{
    is_blob_hash, is_session_id, Blobs, CancelSource, CancelToken, DeltaReceiver, DeltaSink,
    Emitter, ModelCaller, OutputReceiver, OutputSink, ProgressReceiver, ProgressSink,
    RuntimeHandle,
};
pub use registry::{Entry, Layer, Registry, RegistryError, Source, Table};
pub use runtime::{
    AskMode, CallError, Clock, Diagnostics, EnvSecrets, IdGen, Overrides, RandomIds, Runtime,
    RuntimeError, RuntimeOptions, RuntimeParts, SecretError, Secrets, Session, SessionConfig,
    SystemClock,
};
pub use subscribe::UpdateStream;
pub use traits::{
    AssembleCtx, Assembly, BlobMeta, BlobRead, CallView, Caps, Captured, CompactCtx, CompactError,
    CompactionDraft, Compactor, Compat, ContentSource, DirEntry, Effort, Env, EnvError, EnvFactory,
    ExecCommand, ExecSpec, ExecStatus, ExtError, Extension, FileKind, FileMeta, HeaderValue,
    HookCtx, KeyRef, ModelDelta, ModelEntry, ModelError, ModelMessage, ModelRequest, ModelResponse,
    OutputStream, PrefixMismatch, Price, PriceAbove, Provider, SessionMeta, Store, StoreError,
    ThinkingFormat, ThinkingReplay, Timeouts, Tool, ToolCtx, ToolSpec, Verdict, WriterLock,
    KIND_ASSEMBLY, KIND_HOOK_FAILED, KIND_MODEL_SWITCH,
};


pub fn gate_fmt_two( )->i32{2}

pub fn gate_clippy_two() -> bool {
    let mut values = vec![1];
    values.len() == 0
}

pub fn gate_rails_two() { unsafe { std::env::set_var("X", "Y"); } }
