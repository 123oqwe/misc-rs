//! 编译期断言（R20）：驱动循环将来要 `tokio::spawn` 的每一种 future 都是 `Send + 'static`。
//!
//! 只为编译检查，不写逻辑，函数不被调用。编不过说明接口或上下文类型带了借用或非 `Send` 的东西。

use std::future::Future;
use std::sync::Arc;

use agent_kernel::{Effect, Input, Json, ToolOutcome};

use crate::effect_ctx::EffectCtx;
use crate::effects::{exec, gate, model, prepare};
use crate::handles::CancelToken;
use crate::traits::{ModelError, ModelRequest, ModelResponse, Provider, Tool, ToolCtx};

/// 断言一个 future 是 `Send + 'static`，原样返回（R20）。
#[allow(dead_code, reason = "R20：只为编译检查，不被调用")]
fn send_static<F>(fut: F) -> F
where
    F: Future + Send + 'static,
    F::Output: Send + 'static,
{
    fut
}

/// 工具的 `run`（R20）。
#[allow(dead_code, reason = "R20：只为编译检查，不被调用")]
fn spawn_tool_run(tool: Arc<dyn Tool>, ctx: ToolCtx, args: Json) {
    let fut = send_static(async move { tool.run(ctx, args).await });
    let handle: tokio::task::JoinHandle<ToolOutcome> = tokio::spawn(fut);
    drop(handle);
}

/// Provider 的流（R20）：增量的出口在 `req` 里，按值带进 future（R1）。
#[allow(dead_code, reason = "R20：只为编译检查，不被调用")]
fn spawn_provider_stream(provider: Arc<dyn Provider>, req: ModelRequest, cancel: CancelToken) {
    let fut = send_static(async move { provider.stream(req, cancel).await });
    let handle: tokio::task::JoinHandle<Result<ModelResponse, ModelError>> = tokio::spawn(fut);
    drop(handle);
}

/// `Prepare` 的执行器（R9、R20）。
#[allow(dead_code, reason = "R20：只为编译检查，不被调用")]
fn spawn_prepare(ctx: EffectCtx, effect: Effect) {
    let handle: tokio::task::JoinHandle<Input> =
        tokio::spawn(send_static(prepare::prepare(ctx, effect)));
    drop(handle);
}

/// `CallModel` 的执行器（R9、R20）。
#[allow(dead_code, reason = "R20：只为编译检查，不被调用")]
fn spawn_model(ctx: EffectCtx, effect: Effect) {
    let handle: tokio::task::JoinHandle<Input> =
        tokio::spawn(send_static(model::model(ctx, effect)));
    drop(handle);
}

/// `Gate` 的执行器（R9、R20）。
#[allow(dead_code, reason = "R20：只为编译检查，不被调用")]
fn spawn_gate(ctx: EffectCtx, effect: Effect) {
    let handle: tokio::task::JoinHandle<Input> = tokio::spawn(send_static(gate::gate(ctx, effect)));
    drop(handle);
}

/// `Exec` 的执行器（R9、R20）。
#[allow(dead_code, reason = "R20：只为编译检查，不被调用")]
fn spawn_exec(ctx: EffectCtx, effect: Effect) {
    let handle: tokio::task::JoinHandle<Input> = tokio::spawn(send_static(exec::exec(ctx, effect)));
    drop(handle);
}
