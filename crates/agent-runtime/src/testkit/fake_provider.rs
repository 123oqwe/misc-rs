//! 照脚本回答的假 Provider（R19）：不联网，按顺序一次调用用掉一条应答，记下收到的每个请求。

use std::collections::VecDeque;
use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::FailClass;

use crate::handles::{lock_unpoisoned, CancelToken, DeltaSink};
use crate::traits::{ModelDelta, ModelError, ModelRequest, ModelResponse, Provider};

/// 假 Provider 的一次应答（R19）：按顺序一次调用用掉一条。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FakeReply {
    /// 先把这些增量按顺序交给请求里的 `sink`，再交这条回答。不看取消：已经取消了也照样回答（R10 允许被中止的调用回 `ModelDone`）。
    /// 每交一条增量就让出一次（`tokio::task::yield_now`），给同一个运行时里的接收端一个取走的机会，像真的流一样一条条到；
    /// 出口还是可丢的（R1），接收端不取，攒满了照样丢最旧的。
    Respond {
        /// 增量。
        deltas: Vec<ModelDelta>,
        /// 回答。
        response: ModelResponse,
    },
    /// 立刻返回这个错误（`class` 可以是任何一种，用来测各种 `ModelError`）。
    Fail {
        /// 错误。
        error: ModelError,
    },
    /// 一直不回，直到收到取消，然后返回 `ModelError{class: Cancelled, message: "cancelled", usage: None}`（测 R10）。
    /// 调用时已经取消了就立刻返回这个错误。`CancelSource` 被丢掉而没取消过，就永远不回。
    UntilCancelled,
    /// 永远不回（`std::future::pending`），也不看取消：测运行时自己的时限和中止宽限（R10），例如 Provider 不理取消时
    /// 驱动等满 `abort_grace_ms` 就当它被中止。请求照常先记下。
    Hang,
}

/// 照脚本回答的假 Provider（R19）。`Send + Sync`，放进 `Arc` 同时交给运行时（或 `testkit::model_caller`）和测试自己。
///
/// 每次 `stream` 先记下请求，再取脚本的下一条应答（两步在同一把锁里做，并发调用也是第 k 个请求配第 k 条应答）。
/// 脚本用完再被调用算测试写错：panic，消息是 `FakeProvider: script exhausted (call <n>)`，`<n>` 是这是第几次调用，从 1 数起。
///
/// 运行时把调用放在自己的任务里跑，还会接住 panic（R10），所以脚本写短了不一定让测试失败。测试结束时要断言调用次数
/// （`requests().len()`）或 `remaining() == 0`。
#[non_exhaustive]
pub struct FakeProvider {
    /// 脚本和收到的请求。
    state: Mutex<ProviderState>,
}

/// `FakeProvider` 里会变的东西。
struct ProviderState {
    /// 还没用掉的应答。
    script: VecDeque<FakeReply>,
    /// 收到的请求，按顺序。
    requests: Vec<ModelRequest>,
}

impl FakeProvider {
    /// 用一份脚本造一个假 Provider（R19）。
    pub fn new(script: Vec<FakeReply>) -> FakeProvider {
        FakeProvider {
            state: Mutex::new(ProviderState {
                script: script.into(),
                requests: Vec::new(),
            }),
        }
    }

    /// 到现在为止收到的全部请求，按顺序（R19），含脚本用完那一次。记下的请求里 `sink` 换成了一个不连任何接收端的出口：
    /// 记录不拖住调用方的 `DeltaReceiver`（调用一返回，原来的 `sink` 就随请求丢掉，接收端能收到 `None`）。别的字段原样。
    pub fn requests(&self) -> Vec<ModelRequest> {
        lock_unpoisoned(&self.state).requests.clone()
    }

    /// 脚本里还没用掉的应答条数（R19）。测试结束时断言它是 0，就知道脚本正好用完。
    pub fn remaining(&self) -> usize {
        lock_unpoisoned(&self.state).script.len()
    }
}

#[async_trait]
impl Provider for FakeProvider {
    /// 先记下请求，再取脚本的下一条应答，照 `FakeReply` 的说明回答（R19）。
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        let mut recorded = req.clone();
        recorded.sink = DeltaSink::channel(1).0;
        let (reply, call_number) = {
            let mut state = lock_unpoisoned(&self.state);
            state.requests.push(recorded);
            (state.script.pop_front(), state.requests.len())
        };
        let Some(reply) = reply else {
            panic!("FakeProvider: script exhausted (call {call_number})");
        };
        match reply {
            FakeReply::Respond { deltas, response } => {
                for delta in deltas {
                    req.sink.delta(delta);
                    tokio::task::yield_now().await;
                }
                Ok(response)
            }
            FakeReply::Fail { error } => Err(error),
            FakeReply::UntilCancelled => {
                cancel.cancelled().await;
                Err(ModelError {
                    class: FailClass::Cancelled,
                    message: "cancelled".to_string(),
                    usage: None,
                })
            }
            FakeReply::Hang => std::future::pending::<Result<ModelResponse, ModelError>>().await,
        }
    }
}
