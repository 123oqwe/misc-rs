//! 测钩子用的扩展（R19、R6、R7）：按计划回答四个钩子点，记下每次被调到时看到的东西。

use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::{Block, Event, GoneReason, InboundDraft};

use crate::handles::lock_unpoisoned;
use crate::traits::{
    AssembleCtx, Assembly, CallView, ContentSource, ExtError, Extension, HookCtx, Verdict,
};

/// 钩子点（4.1、R6）：`before_model`、`before_tool`、`before_persist`、`on_event`。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HookPoint {
    /// 钩子 1。
    BeforeModel,
    /// 钩子 2。
    BeforeTool,
    /// 钩子 3。
    BeforePersist,
    /// 钩子 4。
    OnEvent,
}

/// 测钩子用的扩展要怎么回答（R6、R7）。`FixturePlan::default()` 是“什么都不做”：交空的装配、不注入、放行、原样返回。
#[derive(Clone, Default)]
pub struct FixturePlan {
    /// `assemble` 交出什么（每次交一份克隆）。
    pub assembly: Assembly,
    /// 钩子 1 每轮注入什么（每次交一份克隆）。
    pub inject: Vec<InboundDraft>,
    /// 钩子 2 答什么；没有就放行，`Allow{reason: ""}`。
    pub verdict: Option<Verdict>,
    /// 钩子 3：true 就把内容里的每一块都换成一块 `Gone{Redacted}`（块数不变；空内容还是空的）。
    pub redact: bool,
    /// 这些钩子点报错（R7）：返回 `Err(ExtError{message: "fixture <名字>: <方法名> failed"})`，不 panic
    /// （`<方法名>` 是 `before_model`、`before_tool`、`before_persist`、`on_event`）。
    pub fail: Vec<HookPoint>,
    /// 这些钩子点一直不回，直到调用方超时把它丢掉（R7）。同一个钩子点同时在 `hang` 和 `fail` 里，按 `hang` 算。
    pub hang: Vec<HookPoint>,
}

/// 测钩子用的扩展（R19）。`Send + Sync`，放进 `Arc` 同时交给运行时（扩展表）和测试自己。
///
/// 每个钩子点被调到时，先记下来（`hook_calls` 和各自的记录），再照计划处理 `hang`、`fail`，最后照计划回答。
/// 所以超时、报错的那几次也在记录里。它从不 panic。
#[non_exhaustive]
pub struct FixtureExt {
    /// 扩展名。
    name: String,
    /// 计划。
    plan: FixturePlan,
    /// 被调到的钩子点，按顺序。
    hook_calls: Mutex<Vec<HookPoint>>,
    /// `assemble` 收到的上下文，按顺序。
    assembled: Mutex<Vec<AssembleCtx>>,
    /// 钩子 2 收到的调用，按顺序。
    tool_views: Mutex<Vec<CallView>>,
    /// 钩子 3 收到的来源和内容，按顺序。
    persist_inputs: Mutex<Vec<(ContentSource, Vec<Block>)>>,
    /// 钩子 4 收到的事件，按顺序。
    seen: Mutex<Vec<Event>>,
}

impl FixtureExt {
    /// 用名字和计划造一个扩展（R19）。名字就是 `Extension::name` 的返回值，也出现在报错消息里。
    pub fn new(name: &str, plan: FixturePlan) -> FixtureExt {
        FixtureExt {
            name: name.to_string(),
            plan,
            hook_calls: Mutex::new(Vec::new()),
            assembled: Mutex::new(Vec::new()),
            tool_views: Mutex::new(Vec::new()),
            persist_inputs: Mutex::new(Vec::new()),
            seen: Mutex::new(Vec::new()),
        }
    }

    /// 钩子 4 看到的全部事件，按顺序（R6）。
    pub fn seen(&self) -> Vec<Event> {
        lock_unpoisoned(&self.seen).clone()
    }

    /// 四个钩子点被调到的顺序（R6），每调一次记一条，含报错和不回的那几次。`assemble` 不在里面（见 `assembled`）。
    pub fn hook_calls(&self) -> Vec<HookPoint> {
        lock_unpoisoned(&self.hook_calls).clone()
    }

    /// `assemble` 每次收到的上下文，按顺序（4.4、R17）：看运行时交了哪张配置表、哪些自己以前落过的事件。
    pub fn assembled(&self) -> Vec<AssembleCtx> {
        lock_unpoisoned(&self.assembled).clone()
    }

    /// 钩子 2 每次收到的调用，按顺序（R6、R11）：看有效参数、`inspect` 报的事实，以及取最严时后面的扩展有没有被调到。
    pub fn tool_views(&self) -> Vec<CallView> {
        lock_unpoisoned(&self.tool_views).clone()
    }

    /// 钩子 3 每次收到的来源和内容（遮盖之前的），按顺序（R6、R8）：看钩子 3 是不是按顺序串起来的。
    pub fn persist_inputs(&self) -> Vec<(ContentSource, Vec<Block>)> {
        lock_unpoisoned(&self.persist_inputs).clone()
    }

    /// 记下一次钩子点调用；照计划，`hang` 就一直不回，否则 `fail` 时返回 true。
    async fn enter(&self, point: HookPoint) -> bool {
        lock_unpoisoned(&self.hook_calls).push(point);
        if self.plan.hang.contains(&point) {
            std::future::pending::<()>().await;
        }
        self.plan.fail.contains(&point)
    }

    /// 计划里要报错的那个钩子点返回的错误：`fixture <名字>: <方法名> failed`。
    fn failure(&self, method: &str) -> ExtError {
        ExtError {
            message: format!("fixture {}: {method} failed", self.name),
        }
    }
}

#[async_trait]
impl Extension for FixtureExt {
    /// 扩展名（5.3）：`new` 时给的名字。
    fn name(&self) -> &str {
        &self.name
    }

    /// 记下上下文，交出计划里的装配（4.4）。不报错、不挂起（`hang`、`fail` 管不到它）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        lock_unpoisoned(&self.assembled).push(ctx.clone());
        Ok(self.plan.assembly.clone())
    }

    /// 钩子 1：按计划不回、报错，或注入 `plan.inject`（R6、R7）。
    async fn before_model(&self, ctx: &HookCtx) -> Result<Vec<InboundDraft>, ExtError> {
        let _ = ctx;
        if self.enter(HookPoint::BeforeModel).await {
            return Err(self.failure("before_model"));
        }
        Ok(self.plan.inject.clone())
    }

    /// 钩子 2：记下调用；按计划不回、报错，或答 `plan.verdict`（没有就 `Allow{reason: ""}`）（R6、R7）。
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> {
        let _ = ctx;
        lock_unpoisoned(&self.tool_views).push(call.clone());
        if self.enter(HookPoint::BeforeTool).await {
            return Err(self.failure("before_tool"));
        }
        Ok(self.plan.verdict.clone().unwrap_or(Verdict::Allow {
            reason: String::new(),
        }))
    }

    /// 钩子 3：记下来源和内容；按计划不回、报错，或遮盖（`redact`）、原样返回（R8、R7）。
    async fn before_persist(
        &self,
        ctx: &HookCtx,
        src: ContentSource,
        content: Vec<Block>,
    ) -> Result<Vec<Block>, ExtError> {
        let _ = ctx;
        lock_unpoisoned(&self.persist_inputs).push((src, content.clone()));
        if self.enter(HookPoint::BeforePersist).await {
            return Err(self.failure("before_persist"));
        }
        if self.plan.redact {
            Ok(vec![
                Block::Gone {
                    reason: GoneReason::Redacted,
                };
                content.len()
            ])
        } else {
            Ok(content)
        }
    }

    /// 钩子 4：记下事件；按计划不回、报错（R6、R7）。
    async fn on_event(&self, ctx: &HookCtx, event: &Event) -> Result<(), ExtError> {
        let _ = ctx;
        lock_unpoisoned(&self.seen).push(event.clone());
        if self.enter(HookPoint::OnEvent).await {
            return Err(self.failure("on_event"));
        }
        Ok(())
    }
}
