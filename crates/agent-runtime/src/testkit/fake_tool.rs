//! 照脚本回答的假工具（R19）：名字、参数 Schema、`inspect` 怎么答都是给定的，`run` 按顺序一次调用用掉一条脚本，
//! 记下每次调用的编号和参数。驱动、闸门、执行器、并行分波、崩溃点的测试都用它，不用各自手写工具。

use std::collections::VecDeque;
use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::{CallId, CallInfo, Json, ToolOutcome, Usage};

use crate::handles::lock_unpoisoned;
use crate::traits::{Tool, ToolCtx, ToolSpec};

/// 假工具的 `inspect` 怎么答（R11、RT12）：每次调用都一样，不看参数。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FakeInspect {
    /// 返回 `Ok(这份事实)`。要测分波，就造几个 `CallInfo` 不同的假工具（例如一个 `Exclusive`、一个 `Shared`、两个
    /// `Keyed` 键相同或不同）。
    Info(CallInfo),
    /// 返回 `Err(这段文字)`：参数不合法，闸门答 `Invalid`（R11）。
    Error(String),
    /// panic，消息是 `FakeTool <名字>: scripted inspect panic`：测运行时接住 `inspect` 的 panic。
    Panic,
}

/// 假工具这一次怎么回答（R19、R10）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FakeAction {
    /// 直接返回这个结果，不看取消。
    Return {
        /// 结果。
        outcome: ToolOutcome,
    },
    /// 一直等到取消信号（`ctx.cancel`），再返回这个结果；调用时已经取消了就立刻返回。`CancelSource` 被丢掉而没取消过，
    /// 就永远不回。
    UntilCancelled {
        /// 取消以后返回的结果。
        outcome: ToolOutcome,
    },
    /// 不理取消，永远不返回：测中止时宽限期满、丢掉它报 `Unknown`（R10）。
    IgnoreCancel,
    /// panic，消息是 `FakeTool <名字>: scripted panic (call <n>)`，`<n>` 是这是第几次 `run`，从 1 数起：测运行时接住工具的
    /// panic、记 `Unknown`（R10）。
    Panic,
}

/// 假工具一次 `run` 的脚本（R19）：先按顺序交 `progress`，再报 `usage`，最后照 `action` 回答。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FakeRun {
    /// 按顺序交给 `ctx.progress` 的进度片段（R16）；不要就空着。每交一段就让出一次（`tokio::task::yield_now`），给同一个
    /// 运行时里的接收端一个取走的机会；出口还是可丢的（R1）。
    pub progress: Vec<String>,
    /// 经 `ctx.add_usage` 报的用量（R2）；不报是 `None`。
    pub usage: Option<Usage>,
    /// 怎么回答。
    pub action: FakeAction,
}

/// 照脚本回答的假工具（R19）。`Send + Sync`，放进 `Arc` 同时交给运行时（工具表或扩展的装配）和测试自己。
///
/// - `spec()`：`name` 和 `parameters` 是 `new` 时给的，`description` 是 `fake tool <名字>`，`annotations` 是 `None`。
/// - `inspect(args)`：不看参数，照 `new` 时给的 `FakeInspect` 答，不记录、不用脚本。
/// - `run(ctx, args)`：先记下 `(ctx.call, args)`，再取脚本的下一条，照 `FakeRun` 的说明做。所以 panic、不回的那几次也在
///   记录里。脚本用完再被调用算测试写错：panic，消息是 `FakeTool <名字>: script exhausted (call <n>)`。
///
/// 运行时把工具放在自己的任务里跑，还会接住 panic（R10），所以脚本写短了不一定让测试失败：测试结束时要断言调用次数
/// （`runs().len()`）或 `remaining() == 0`。
#[non_exhaustive]
pub struct FakeTool {
    /// 工具名。
    name: String,
    /// 参数的 JSON Schema。
    parameters: Json,
    /// `inspect` 怎么答。
    inspect: FakeInspect,
    /// 脚本和调用记录。
    state: Mutex<FakeToolState>,
}

/// `FakeTool` 里会变的东西。
struct FakeToolState {
    /// 还没用掉的脚本。
    script: VecDeque<FakeRun>,
    /// 每次 `run` 的调用编号和参数，按顺序。
    runs: Vec<(CallId, Json)>,
}

impl FakeTool {
    /// 用名字、参数 Schema、`inspect` 怎么答和一份脚本造一个假工具（R19）。
    pub fn new(
        name: &str,
        parameters: Json,
        inspect: FakeInspect,
        script: Vec<FakeRun>,
    ) -> FakeTool {
        FakeTool {
            name: name.to_string(),
            parameters,
            inspect,
            state: Mutex::new(FakeToolState {
                script: script.into(),
                runs: Vec::new(),
            }),
        }
    }

    /// 到现在为止每次 `run` 的调用编号和参数，按调用顺序（R19），含 panic、不回、脚本用完的那几次。
    pub fn runs(&self) -> Vec<(CallId, Json)> {
        lock_unpoisoned(&self.state).runs.clone()
    }

    /// 脚本里还没用掉的条数（R19）。测试结束时断言它是 0，就知道脚本正好用完。
    pub fn remaining(&self) -> usize {
        lock_unpoisoned(&self.state).script.len()
    }
}

#[async_trait]
impl Tool for FakeTool {
    /// 名字、`fake tool <名字>`、参数 Schema，没有 annotations（4.1）。
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: self.name.clone(),
            description: format!("fake tool {}", self.name),
            parameters: self.parameters.clone(),
            annotations: None,
        }
    }

    /// 不看参数，照 `new` 时给的 `FakeInspect` 答（R11）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        match &self.inspect {
            FakeInspect::Info(info) => Ok(info.clone()),
            FakeInspect::Error(text) => Err(text.clone()),
            FakeInspect::Panic => panic!("FakeTool {}: scripted inspect panic", self.name),
        }
    }

    /// 记下这次调用，取脚本的下一条：交进度、报用量，再照 `action` 回答（R2、R10）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let (next, call_number) = {
            let mut state = lock_unpoisoned(&self.state);
            state.runs.push((ctx.call.clone(), args));
            (state.script.pop_front(), state.runs.len())
        };
        let Some(script) = next else {
            panic!(
                "FakeTool {}: script exhausted (call {call_number})",
                self.name
            );
        };
        for chunk in &script.progress {
            ctx.progress.output(chunk);
            tokio::task::yield_now().await;
        }
        if let Some(usage) = script.usage {
            ctx.add_usage(usage);
        }
        match script.action {
            FakeAction::Return { outcome } => outcome,
            FakeAction::UntilCancelled { outcome } => {
                ctx.cancel.cancelled().await;
                outcome
            }
            FakeAction::IgnoreCancel => std::future::pending::<ToolOutcome>().await,
            FakeAction::Panic => panic!(
                "FakeTool {}: scripted panic (call {call_number})",
                self.name
            ),
        }
    }
}
