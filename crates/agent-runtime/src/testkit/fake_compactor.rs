//! 照脚本回答的假压缩器（R19、R21）：不调模型，按顺序一次调用用掉一个返回值，记下每次收到的数据。

use std::collections::VecDeque;
use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::{Seq, SessionId, Usage};

use crate::handles::lock_unpoisoned;
use crate::traits::{CompactCtx, CompactError, CompactionDraft, Compactor, ModelMessage};

/// `FakeCompactor` 记下的一次调用（R19）：`CompactCtx` 里除了调模型的口（`model`）之外的字段，原样克隆。可以直接拿
/// `==` 和期望值比。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CompactCall {
    /// 会话编号。
    pub session: SessionId,
    /// 合法切点，升序。
    pub cuts: Vec<Seq>,
    /// 是否强制压缩。
    pub force: bool,
    /// 当前视图。
    pub view: Vec<ModelMessage>,
    /// 最近一次用量。
    pub usage: Option<Usage>,
}

/// 照脚本回答的假压缩器（R19、R21）。`Send + Sync`，放进 `Arc` 同时交给运行时（`EffectCtx.compactor`）和测试自己。
///
/// 每次 `maybe_compact` 先记下收到的数据（见 `CompactCall`），再取脚本的下一个返回值原样交回（两步在同一把锁里做）。
/// 脚本用完之后每次都回 `Ok(None)`（不压），不 panic。它不看 `cuts`：脚本里写了不在 `cuts` 里的 `upto`，就原样交回，
/// 用来测运行时怎么处理不守约定的压缩器。不调 `ctx.model`。
#[non_exhaustive]
pub struct FakeCompactor {
    /// 脚本和收到的调用。
    state: Mutex<CompactorState>,
}

/// `FakeCompactor` 里会变的东西。
struct CompactorState {
    /// 还没用掉的返回值。
    script: VecDeque<Result<Option<CompactionDraft>, CompactError>>,
    /// 收到的调用，按顺序。
    calls: Vec<CompactCall>,
}

impl FakeCompactor {
    /// 用一份脚本造一个假压缩器（R19）：脚本是一串 `maybe_compact` 的返回值，按顺序一次调用用掉一个。
    pub fn new(script: Vec<Result<Option<CompactionDraft>, CompactError>>) -> FakeCompactor {
        FakeCompactor {
            state: Mutex::new(CompactorState {
                script: script.into(),
                calls: Vec::new(),
            }),
        }
    }

    /// 到现在为止每次调用收到的数据，按顺序（R19），含脚本用完之后的调用。
    pub fn calls(&self) -> Vec<CompactCall> {
        lock_unpoisoned(&self.state).calls.clone()
    }
}

#[async_trait]
impl Compactor for FakeCompactor {
    /// 先记下收到的数据，再取脚本的下一个返回值；脚本用完回 `Ok(None)`（R19）。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let mut state = lock_unpoisoned(&self.state);
        state.calls.push(CompactCall {
            session: ctx.session.clone(),
            cuts: ctx.cuts.clone(),
            force: ctx.force,
            view: ctx.view.clone(),
            usage: ctx.usage.clone(),
        });
        state.script.pop_front().unwrap_or(Ok(None))
    }
}
