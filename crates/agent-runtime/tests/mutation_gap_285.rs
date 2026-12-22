//! #285 补测试：agent-runtime 诊断与边界（#205 变异测试存活的变异体）。

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

use async_trait::async_trait;
use serde_json::json;

use agent_runtime::effects::exec::exec;
use agent_runtime::effects::gate::gate;
use agent_runtime::effects::prepare::prepare;
use agent_runtime::testkit::{
    effect_ctx, emitter, hook_ctx, DiagLog, FakeAction, FakeCompactor, FakeInspect, FakeRun,
    FakeTool, FixtureExt, FixturePlan, HookPoint, MemEnv, MemStore,
};
use agent_runtime::{
    os, Access, Block, CallId, CallInfo, Concurrency, ContentSource, Effect, EffectClass,
    EffectCtx, Env, EnvSecrets, Event, EventBody, ExtSlot, Extension, Input, KeyRef, Labels, Names,
    Origin, PathAccess, Secrets, StopReason, Store, ToolCtx, ToolOutcome, ToolSlot, ToolSpec,
    Usage, LOG_VERSION,
};

fn env() -> Arc<dyn Env> {
    Arc::new(MemEnv::new(PathBuf::from("/w")))
}

fn store() -> Arc<dyn Store> {
    Arc::new(MemStore::new())
}

fn base_ctx() -> EffectCtx {
    effect_ctx(env(), store())
}

/// 起一个只跑 `test` 这一个测试本身的子进程（同一个测试程序，`--exact <测试名>`）。
fn child_run(test: &str) -> std::process::Command {
    let mut cmd = std::process::Command::new(std::env::current_exe().expect("current exe"));
    cmd.args(["--exact", test]);
    cmd
}

/// 子进程要跑到了那个测试并且通过：退出码是 0，输出里有 `1 passed`（名字写错时一个测试没跑也算过）。
fn assert_child_passed(out: &std::process::Output, test: &str) {
    let stdout = String::from_utf8_lossy(&out.stdout);
    let stderr = String::from_utf8_lossy(&out.stderr);
    assert!(
        out.status.success(),
        "{test}: 子进程退出 {:?}：{stdout}{stderr}",
        out.status.code()
    );
    assert!(
        stdout.contains("1 passed"),
        "{test}: 子进程没跑到这个测试：{stdout}"
    );
}

fn text(s: &str) -> Block {
    Block::Text {
        text: s.to_string(),
    }
}

fn slot(name: &str, ext: Arc<FixtureExt>) -> ExtSlot {
    ExtSlot {
        name: name.to_string(),
        ext,
        timeout_ms: 30000,
    }
}

fn default_info() -> CallInfo {
    CallInfo {
        concurrency: Concurrency::Shared,
        effect: EffectClass::ReadOnly,
        paths: Vec::new(),
        summary: String::new(),
    }
}

fn assistant(seq: u64, content: Vec<Block>) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body: EventBody::AssistantMessage {
            content,
            stop: StopReason::ToolUse,
            model: "fake".to_string(),
            upto: seq - 1,
            labels: Labels::new(),
        },
    }
}

fn tool_call(id: &str, name: &str, args: serde_json::Value) -> Block {
    Block::ToolCall {
        id: CallId(id.to_string()),
        name: name.to_string(),
        args,
        raw: None,
    }
}

fn exec_ctx_with_tool(script: Vec<FakeRun>) -> EffectCtx {
    let mut ctx = base_ctx();
    ctx.log = Arc::new(vec![assistant(
        3,
        vec![tool_call("c3_0", "t", json!({"p": 1}))],
    )]);
    let (emit, _log) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(default_info()),
        script,
    ));
    ctx.tools = Arc::new(BTreeMap::from([("t".to_string(), ToolSlot { tool, emit })]));
    ctx
}

fn case1_info() -> CallInfo {
    CallInfo {
        concurrency: Concurrency::Shared,
        effect: EffectClass::ReadOnly,
        paths: vec![PathAccess {
            path: "a.txt".to_string(),
            access: Access::Read,
        }],
        summary: "read a.txt".to_string(),
    }
}

fn gate_ctx() -> EffectCtx {
    let mut ctx = base_ctx();
    ctx.log = Arc::new(vec![assistant(
        3,
        vec![tool_call("c3_0", "t", json!({"p": "a.txt"}))],
    )]);
    let (emit, _log) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(case1_info()),
        Vec::new(),
    ));
    ctx.tools = Arc::new(BTreeMap::from([("t".to_string(), ToolSlot { tool, emit })]));
    ctx
}

fn has_line(lines: &[String], prefix: &str) -> bool {
    lines.iter().any(|line| line.starts_with(prefix))
}

fn u0() -> Usage {
    Usage {
        model: "m".to_string(),
        served_by: "m".to_string(),
        input_tokens: 0,
        output_tokens: 0,
        cache_read: 0,
        cache_write: 0,
        context_used: 100,
        context_window: 1000,
        cost_micros: 0,
        call: None,
    }
}

fn event(seq: u64, body: EventBody) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body,
    }
}

fn started(seq: u64) -> Event {
    event(
        seq,
        EventBody::SessionStarted {
            session: agent_runtime::SessionId("test-session".to_string()),
            root: "/w".to_string(),
            names: Names::default(),
            limits: agent_runtime::Limits::default(),
            labels: Labels::new(),
        },
    )
}

fn inbound(seq: u64) -> Event {
    event(
        seq,
        EventBody::Inbound {
            origin: Origin::User,
            content: vec![text("hi")],
            labels: Labels::new(),
            request_id: None,
        },
    )
}

/// 1. before_tool 钩子成功的诊断行。
#[tokio::test(start_paused = true)]
async fn gate_before_tool_ok_diagnostic() {
    let diag = Arc::new(DiagLog::new());
    let mut ctx = gate_ctx();
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![slot("e1", e1)]);
    ctx.diagnostics = Some(diag.clone());
    let _ = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert!(
        has_line(&diag.lines(), "hook e1 before_tool ok in "),
        "gate_before_tool_ok_diagnostic: 实得 {:?}",
        diag.lines()
    );
}

/// 1. before_tool 钩子失败的诊断行。
#[tokio::test(start_paused = true)]
async fn gate_before_tool_failed_diagnostic() {
    let diag = Arc::new(DiagLog::new());
    let mut ctx = gate_ctx();
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::BeforeTool],
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![slot("e1", e1)]);
    ctx.diagnostics = Some(diag.clone());
    let _ = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert!(
        has_line(
            &diag.lines(),
            "hook e1 before_tool failed in 0 ms: fixture e1: before_tool failed",
        ),
        "gate_before_tool_failed_diagnostic: 实得 {:?}",
        diag.lines()
    );
}

/// 2. before_persist 钩子成功与失败的诊断行（经 exec → ingest）。
#[tokio::test(start_paused = true)]
async fn exec_before_persist_ok_diagnostic() {
    let diag = Arc::new(DiagLog::new());
    let mut ctx = exec_ctx_with_tool(vec![FakeRun {
        progress: Vec::new(),
        usage: None,
        action: FakeAction::Return {
            outcome: ToolOutcome::Ok {
                content: vec![text("done")],
                labels: Labels::new(),
            },
        },
    }]);
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![slot("e1", e1)]);
    ctx.diagnostics = Some(diag.clone());
    let _ = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert!(
        has_line(&diag.lines(), "hook e1 before_persist ok in "),
        "exec_before_persist_ok_diagnostic: 实得 {:?}",
        diag.lines()
    );
}

#[tokio::test(start_paused = true)]
async fn exec_before_persist_failed_diagnostic() {
    let diag = Arc::new(DiagLog::new());
    let mut ctx = exec_ctx_with_tool(vec![FakeRun {
        progress: Vec::new(),
        usage: None,
        action: FakeAction::Return {
            outcome: ToolOutcome::Ok {
                content: vec![text("done")],
                labels: Labels::new(),
            },
        },
    }]);
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::BeforePersist],
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![slot("e1", e1)]);
    ctx.diagnostics = Some(diag.clone());
    let _ = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert!(
        has_line(
            &diag.lines(),
            "hook e1 before_persist failed in 0 ms: fixture e1: before_persist failed",
        ),
        "exec_before_persist_failed_diagnostic: 实得 {:?}",
        diag.lines()
    );
}

/// 3+4. before_model 钩子成功/失败诊断，以及 prepare 结束行 Prepared / PrepareFailed。
#[tokio::test(start_paused = true)]
async fn prepare_before_model_ok_and_done_diagnostic() {
    let diag = Arc::new(DiagLog::new());
    let mut ctx = base_ctx();
    ctx.compactor = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![slot("e1", e1)]);
    ctx.diagnostics = Some(diag.clone());
    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;
    assert!(matches!(result, Input::Prepared { .. }));
    assert!(
        has_line(&diag.lines(), "hook e1 before_model ok in "),
        "prepare_before_model_ok_and_done_diagnostic: 实得 {:?}",
        diag.lines()
    );
    assert!(
        has_line(&diag.lines(), "effect done prepare epoch=2 -> Prepared in "),
        "prepare_before_model_ok_and_done_diagnostic: Prepared 要写成 Prepared，实得 {:?}",
        diag.lines()
    );
}

#[tokio::test(start_paused = true)]
async fn prepare_before_model_failed_and_done_diagnostic() {
    let diag = Arc::new(DiagLog::new());
    let mut ctx = base_ctx();
    ctx.compactor = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::BeforeModel],
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![slot("e1", e1)]);
    ctx.diagnostics = Some(diag.clone());
    let result = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![2],
        },
    )
    .await;
    assert!(matches!(result, Input::PrepareFailed { .. }));
    assert!(
        has_line(
            &diag.lines(),
            "hook e1 before_model failed in 0 ms: fixture e1: before_model failed",
        ),
        "prepare_before_model_failed_and_done_diagnostic: 实得 {:?}",
        diag.lines()
    );
    assert!(
        has_line(
            &diag.lines(),
            "effect done prepare epoch=2 -> PrepareFailed in "
        ),
        "prepare_before_model_failed_and_done_diagnostic: 实得 {:?}",
        diag.lines()
    );
}

/// 5. find_usage 跳过末尾 `Usage{call: Some(..)}`，取更早的 `call: None`。
#[tokio::test(start_paused = true)]
async fn prepare_usage_skips_trailing_call_usage() {
    let u_none = u0();
    let mut u_some = u0();
    u_some.context_used = 900;
    u_some.call = Some(CallId("c9_0".to_string()));
    let log = vec![
        started(1),
        inbound(2),
        event(3, EventBody::Usage(u_none.clone())),
        event(4, EventBody::Usage(u_some)),
    ];
    let fc = Arc::new(FakeCompactor::new(vec![Ok(None)]));
    let mut ctx = base_ctx();
    ctx.compactor = fc.clone();
    ctx.log = Arc::new(log);
    let _ = prepare(
        ctx,
        Effect::Prepare {
            epoch: 2,
            force: false,
            cuts: vec![3],
        },
    )
    .await;
    assert_eq!(
        fc.calls()[0].usage,
        Some(u_none),
        "prepare_usage_skips_trailing_call_usage: 末尾带 call 的 Usage 要跳过"
    );
}

/// 6. 工具返回时已到达的进度要转发到 updates（drain_progress）。
struct ImmediateProgressTool;

#[async_trait]
impl agent_runtime::Tool for ImmediateProgressTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "t".to_string(),
            description: "t".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &agent_runtime::Json) -> Result<CallInfo, String> {
        Ok(default_info())
    }

    async fn run(&self, ctx: ToolCtx, _args: agent_runtime::Json) -> ToolOutcome {
        ctx.progress.output("pp");
        ToolOutcome::Ok {
            content: vec![text("done")],
            labels: Labels::new(),
        }
    }
}

#[tokio::test(start_paused = true)]
async fn exec_forwards_progress_arrived_before_finish() {
    let mut ctx = base_ctx();
    ctx.log = Arc::new(vec![assistant(
        3,
        vec![tool_call("c3_0", "t", json!({"p": 1}))],
    )]);
    let (emit, _log) = emitter();
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: Arc::new(ImmediateProgressTool),
            emit,
        },
    )]));
    let mut rx = ctx.updates.subscribe();
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert!(matches!(result, Input::ToolDone { .. }));
    let update = rx.try_recv().expect("progress must be forwarded");
    assert!(
        matches!(
            update,
            agent_runtime::Update::Progress {
                progress: agent_runtime::Progress::ToolOutput { ref call, ref text }
            } if call == &CallId("c3_0".to_string()) && text == "pp"
        ),
        "exec_forwards_progress_arrived_before_finish: 实得 {update:?}"
    );
}

/// 7. EnvSecrets：环境变量是空串要当没设。环境变量只设在子进程自己的 `Command` 上，不改本进程的。
#[test]
fn env_secrets_empty_value_is_not_set() {
    let name = "OPEN_AGENT_TEST_EMPTY_SECRET_285";
    if std::env::var_os("OA_285_CHILD_ENV_SECRETS").is_some() {
        let got = EnvSecrets.get(&KeyRef::Env(name.to_string()));
        let err = got.expect_err("env_secrets_empty_value_is_not_set: 空串要当没设");
        assert!(
            err.message.contains("is not set"),
            "env_secrets_empty_value_is_not_set: 实得 {err:?}"
        );
        return;
    }
    let out = child_run("env_secrets_empty_value_is_not_set")
        .env(name, "")
        .env("OA_285_CHILD_ENV_SECRETS", "1")
        .output()
        .expect("rerun this test in a child process");
    assert_child_passed(&out, "env_secrets_empty_value_is_not_set");
}

/// 8. os::global_dir 读环境变量的包装。环境变量只设在子进程自己的 `Command` 上，不改本进程的。
#[test]
fn global_dir_reads_open_agent_home_env() {
    let want = std::env::temp_dir().join("oa-mut-285-home");
    if std::env::var_os("OA_285_CHILD_GLOBAL_DIR").is_some() {
        let got = os::global_dir();
        assert_eq!(
            got,
            Ok(want),
            "global_dir_reads_open_agent_home_env: 要读 OPEN_AGENT_HOME"
        );
        return;
    }
    let out = child_run("global_dir_reads_open_agent_home_env")
        .env("OPEN_AGENT_HOME", &want)
        .env("OA_285_CHILD_GLOBAL_DIR", "1")
        .output()
        .expect("rerun this test in a child process");
    assert_child_passed(&out, "global_dir_reads_open_agent_home_env");
}

/// 14. Extension::before_persist 的默认实现原样返回内容。
struct DefaultExt;

#[async_trait]
impl Extension for DefaultExt {
    fn name(&self) -> &str {
        "default-ext"
    }
}

#[tokio::test]
async fn extension_default_before_persist_returns_content() {
    let ext = DefaultExt;
    let hook = hook_ctx(agent_runtime::State::new(), env());
    let content = vec![text("a"), text("b")];
    let got = ext
        .before_persist(
            &hook,
            ContentSource::Inbound {
                origin: Origin::User,
            },
            content.clone(),
        )
        .await;
    assert_eq!(
        got,
        Ok(content),
        "extension_default_before_persist_returns_content: 默认要原样返回"
    );
}
