//! 测试件（R19）：只在 `testkit` feature 后面，只有内存里的假件，不含 HTTP。
//!
//! 照脚本回答的假 Provider、照脚本回答的假工具、照脚本回答的假压缩器、内存 Store、假 Env、假时钟和固定编号、收集诊断的
//! 出口、测钩子用的扩展、Store 一致性测试套件、装配（`assemble`，装配卡的测试直接调），外加造上下文、模型增量出口、
//! 调模型的口、不经 `Runtime` 起会话、直接造订阅的函数（在 `ctx.rs`）：这些类型是 `#[non_exhaustive]`（R1），
//! 别的包的测试只能经这里拿到。进程输出的出口用公开的 `OutputSink::channel`，不在这里。
//!
//! 照脚本回答的假件（`FakeProvider`、`FakeTool`、`MemEnv` 的 `exec`）脚本用完就 panic，可运行时把调用放在自己的任务里跑、
//! 还会接住 panic（R10），脚本写短了不一定让测试失败。所以测试结束时断言调用次数或 `remaining() == 0`。

pub mod chaos;
mod copy_stats;
mod ctx;
mod diag_log;
mod fake_clock;
mod fake_compactor;
mod fake_provider;
mod fake_tool;
mod fixture_ext;
pub mod leaks;
mod mem_env;
mod mem_store;
pub mod probe;
mod store_suite;

pub use crate::assemble::{assemble, Assembled};
pub use copy_stats::{dispatch_log, take_copy_stats, CopyStats};
pub use ctx::{
    assemble_ctx, compact_ctx, delta_sink, effect_ctx, emitter, hook_ctx, model_caller,
    progress_sink, spawn_session, tool_ctx, tool_usage, update_stream, DeltaLog, EmitLog,
    ProgressLog,
};
pub use diag_log::DiagLog;
pub use fake_clock::{FakeClock, FixedIds};
pub use fake_compactor::{CompactCall, FakeCompactor};
pub use fake_provider::{FakeProvider, FakeReply};
pub use fake_tool::{FakeAction, FakeInspect, FakeRun, FakeTool};
pub use fixture_ext::{FixtureExt, FixturePlan, HookPoint};
pub use mem_env::{ExecScript, MemEnv};
pub use mem_store::MemStore;
pub use store_suite::run_store_suite;

/// AUD11 的有界作用域与分号接口（P1-X47 定接口，P15-X01 填第 11 条）。
/// 一次调用一个编号，重试另起一个分号；作用域关掉以后不再发号。
pub struct Scope {
    session: String,
    generation: u64,
    next: std::sync::atomic::AtomicU64,
    closed: std::sync::atomic::AtomicBool,
    limit: u64,
}

impl Scope {
    pub fn new(session: impl Into<String>, generation: u64) -> Self {
        Scope {
            session: session.into(),
            generation,
            next: std::sync::atomic::AtomicU64::new(1),
            closed: std::sync::atomic::AtomicBool::new(false),
            limit: 1 << 20,
        }
    }

    pub fn session(&self) -> &str {
        &self.session
    }

    pub fn generation(&self) -> u64 {
        self.generation
    }

    pub fn next_seq(&self) -> Option<u64> {
        use std::sync::atomic::Ordering;
        if self.closed.load(Ordering::SeqCst) {
            return None;
        }
        let value = self.next.fetch_add(1, Ordering::SeqCst);
        if value > self.limit {
            return None;
        }
        Some(value)
    }

    pub fn close(&self) {
        use std::sync::atomic::Ordering;
        self.closed.store(true, Ordering::SeqCst);
    }

    pub fn is_closed(&self) -> bool {
        use std::sync::atomic::Ordering;
        self.closed.load(Ordering::SeqCst)
    }
}
