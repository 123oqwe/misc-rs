//! `Exec` 执行器和内容入口的测试（T7、R10、RT10、R8、RT9、VW8、D1、SEC1）：直接构造 effect 调
//! `effects::exec::exec`，检查跑工具、转进度、遮盖 → 截断 → 存全文、改过参数加一句、回 `ToolDone`。
//! 不联网；超时和宽限用暂停时钟。`ingest` 是 `pub(crate)`，只经 `exec` 测。

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use serde_json::json;
use tokio::time::sleep;

use agent_runtime::effects::exec::exec;
use agent_runtime::testkit::{
    effect_ctx, emitter, DiagLog, FakeAction, FakeInspect, FakeRun, FakeTool, FixtureExt,
    FixturePlan, HookPoint, MemEnv, MemStore,
};
use agent_runtime::{
    truncate, BlobRead, Block, CallDecision, CallId, CallInfo, CancelSource, Concurrency,
    ContentSource, Decision, Effect, EffectClass, EffectCtx, Env, Event, EventBody, ExtError,
    ExtSlot, Extension, HookCtx, Input, Labels, Progress, ResumeCause, Seq, SessionId, StopReason,
    Store, ToolOutcome, ToolSlot, TruncateMode, Update, Usage, LOG_VERSION,
};

/// 根目录是 `/w` 的假 Env。
fn env() -> Arc<dyn Env> {
    Arc::new(MemEnv::new(PathBuf::from("/w")))
}

/// 空的内存 Store。
fn store() -> Arc<dyn Store> {
    Arc::new(MemStore::new())
}

/// `effect_ctx` 默认的会话编号。
fn test_session() -> SessionId {
    SessionId("test-session".to_string())
}

/// 一个文字块。
fn text(s: &str) -> Block {
    Block::Text {
        text: s.to_string(),
    }
}

/// `inspect` 的默认回答；`exec` 不查参数，用不到。
fn default_info() -> CallInfo {
    CallInfo {
        concurrency: Concurrency::Shared,
        effect: EffectClass::ReadOnly,
        paths: Vec::new(),
        summary: String::new(),
    }
}

/// 一份还没报过的用量。
fn sample_usage() -> Usage {
    Usage {
        model: "m".to_string(),
        served_by: "s".to_string(),
        input_tokens: 1,
        output_tokens: 2,
        cache_read: 0,
        cache_write: 0,
        context_used: 3,
        context_window: 100,
        cost_micros: 4,
        call: None,
    }
}

/// `sample_usage` 经 `add_usage` 之后的用量：`call` 换成工具上下文的 `c3_0`。
fn reported_usage() -> Usage {
    Usage {
        call: Some(CallId("c3_0".to_string())),
        ..sample_usage()
    }
}

/// 2100 行 `line <i>\n` 的全文，超了 2000 行的截断上限。
fn full_text() -> String {
    (0..2100).map(|i| format!("line {i}\n")).collect()
}

/// 一条助手消息；`stop` 没写是 `ToolUse`，`model` 是 `fake`，`upto` 是 `seq - 1`。
fn assistant(seq: Seq, stop: StopReason, content: Vec<Block>) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body: EventBody::AssistantMessage {
            content,
            stop,
            model: "fake".to_string(),
            upto: seq - 1,
            labels: Labels::new(),
        },
    }
}

/// 一个工具调用块。
fn tool_call(id: &str, name: &str, args: serde_json::Value) -> Block {
    Block::ToolCall {
        id: CallId(id.to_string()),
        name: name.to_string(),
        args,
        raw: None,
    }
}

/// 一条批准决定，改过参数。
fn approval(seq: Seq, of: Seq, decisions: Vec<CallDecision>) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body: EventBody::Resumed {
            cause: ResumeCause::Approval { of, decisions },
        },
    }
}

/// 空的执行器上下文。
fn base_ctx() -> EffectCtx {
    effect_ctx(env(), store())
}

/// 给上下文放一个照脚本回答的工具 `name`，返回工具的句柄看调用记录。
fn put_tool(ctx: &mut EffectCtx, name: &str, script: Vec<FakeRun>) -> Arc<FakeTool> {
    let (emit, _log) = emitter();
    let tool = Arc::new(FakeTool::new(
        name,
        json!({}),
        FakeInspect::Info(default_info()),
        script,
    ));
    ctx.tools = Arc::new(BTreeMap::from([(
        name.to_string(),
        ToolSlot {
            tool: tool.clone(),
            emit,
        },
    )]));
    tool
}

/// 工具返回 `Ok{[Text "done"]}` 的脚本；`ok_with_progress_and_usage` 和 `redacts_drops_progress` 用。
fn done_script() -> FakeRun {
    FakeRun {
        progress: vec!["a".to_string(), "b".to_string()],
        usage: Some(sample_usage()),
        action: FakeAction::Return {
            outcome: ToolOutcome::Ok {
                content: vec![text("done")],
                labels: Labels::new(),
            },
        },
    }
}

/// 放一条含 `c3_0` 调 `t`（参数 `{"p": 1}`）的助手消息，并交一个脚本工具，返回工具句柄。
fn exec_ctx_with_tool(script: Vec<FakeRun>) -> (EffectCtx, Arc<FakeTool>) {
    let mut ctx = base_ctx();
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": 1}))],
    )]);
    let tool = put_tool(&mut ctx, "t", script);
    (ctx, tool)
}

#[tokio::test]
async fn ok_with_progress_and_usage() {
    let (ctx, tool) = exec_ctx_with_tool(vec![done_script()]);
    let mut rx = ctx.updates.subscribe();
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Ok {
                content: vec![text("done")],
                labels: Labels::new(),
            },
            usage: Some(reported_usage()),
        }
    );
    assert_eq!(
        tool.runs(),
        vec![(CallId("c3_0".to_string()), json!({"p": 1}))]
    );
    assert_eq!(tool.remaining(), 0);

    let mut got = Vec::new();
    while got.len() < 2 {
        match rx.recv().await {
            Ok(Update::Progress {
                progress: Progress::ToolOutput { call, text: chunk },
            }) => {
                assert_eq!(call, CallId("c3_0".to_string()));
                got.push(chunk);
            }
            other => panic!("expected ToolOutput, got {other:?}"),
        }
    }
    assert_eq!(got, vec!["a".to_string(), "b".to_string()]);
    assert!(rx.try_recv().is_err(), "no extra updates expected");
}

#[tokio::test]
async fn redacts_drops_progress() {
    let (mut ctx, tool) = exec_ctx_with_tool(vec![done_script()]);
    ctx.redacts = true;
    let mut rx = ctx.updates.subscribe();
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Ok {
                content: vec![text("done")],
                labels: Labels::new(),
            },
            usage: Some(reported_usage()),
        }
    );
    assert_eq!(tool.remaining(), 0);
    assert!(rx.try_recv().is_err(), "redacted output emits no progress");
}

#[tokio::test]
async fn truncate_and_store_full() {
    let store = Arc::new(MemStore::new());
    store.create(&test_session()).await.unwrap();
    let full = full_text();
    let mut ctx = effect_ctx(env(), store.clone());
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": 1}))],
    )]);
    let limits = ctx.truncate;
    let tool = put_tool(
        &mut ctx,
        "t",
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text(&full)],
                    labels: Labels::new(),
                },
            },
        }],
    );
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    let truncated = truncate(&full, &limits, TruncateMode::HeadTail).text;
    match result {
        Input::ToolDone {
            call,
            outcome,
            usage,
        } => {
            assert_eq!(call, CallId("c3_0".to_string()));
            assert_eq!(usage, None);
            match outcome {
                ToolOutcome::Ok { content, labels } => {
                    assert_eq!(labels, Labels::new());
                    assert_eq!(content.len(), 2);
                    assert_eq!(content[0], text(&truncated));
                    match &content[1] {
                        Block::Ref { blob, preview } => {
                            assert_eq!(*preview, None);
                            assert_eq!(blob.len, full.len() as u64);
                            assert_eq!(blob.media_type, "text/plain");
                            let read = store.get_blob(&test_session(), blob, None).await.unwrap();
                            assert_eq!(read, BlobRead::Bytes(full.as_bytes().to_vec()));
                        }
                        other => panic!("expected Ref, got {other:?}"),
                    }
                }
                other => panic!("expected Ok, got {other:?}"),
            }
        }
        other => panic!("expected ToolDone, got {other:?}"),
    }
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn blob_too_large() {
    let store = Arc::new(MemStore::with_blob_limits(100, 1_000_000));
    store.create(&test_session()).await.unwrap();
    let full = full_text();
    let mut ctx = effect_ctx(env(), store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": 1}))],
    )]);
    let limits = ctx.truncate;
    let tool = put_tool(
        &mut ctx,
        "t",
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text(&full)],
                    labels: Labels::new(),
                },
            },
        }],
    );
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    let truncated = truncate(&full, &limits, TruncateMode::HeadTail).text;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Ok {
                content: vec![
                    text(&truncated),
                    Block::Gone {
                        reason: agent_runtime::GoneReason::NotKept,
                    },
                ],
                labels: Labels::new(),
            },
            usage: None,
        }
    );
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn blob_quota() {
    let store = Arc::new(MemStore::with_blob_limits(1_000_000, 10));
    store.create(&test_session()).await.unwrap();
    let full = full_text();
    let mut ctx = effect_ctx(env(), store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": 1}))],
    )]);
    let tool = put_tool(
        &mut ctx,
        "t",
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text(&full)],
                    labels: Labels::new(),
                },
            },
        }],
    );
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Error {
                content: vec![text("the session's blob quota (10 bytes) is used up")],
            },
            usage: None,
        }
    );
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn before_persist_chain_feeds_next_ext() {
    let script = || {
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("secret"), text("x")],
                    labels: Labels::new(),
                },
            },
        }]
    };
    let redactor = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            redact: true,
            ..FixturePlan::default()
        },
    ));
    let second = Arc::new(FixtureExt::new("e2", FixturePlan::default()));
    let (mut ctx, tool) = exec_ctx_with_tool(script());
    ctx.extensions = Arc::new(vec![
        ExtSlot {
            name: "e1".to_string(),
            ext: redactor,
            timeout_ms: 30000,
        },
        ExtSlot {
            name: "e2".to_string(),
            ext: second.clone(),
            timeout_ms: 30000,
        },
    ]);
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    let Input::ToolDone {
        outcome: ToolOutcome::Ok { content, .. },
        ..
    } = &result
    else {
        panic!("expected ToolDone Ok, got {result:?}");
    };
    let redacted = vec![
        Block::Gone {
            reason: agent_runtime::GoneReason::Redacted,
        },
        Block::Gone {
            reason: agent_runtime::GoneReason::Redacted,
        },
    ];
    assert_eq!(content, &redacted);
    assert_eq!(second.persist_inputs().len(), 1);
    assert_eq!(second.persist_inputs()[0].1, redacted);
    assert_eq!(tool.remaining(), 0);
}

/// `before_persist` 里 panic 的扩展（`before_persist_panic_withholds` 用）。
struct PanicBeforePersist;

#[async_trait::async_trait]
impl Extension for PanicBeforePersist {
    fn name(&self) -> &str {
        "e1"
    }

    async fn before_persist(
        &self,
        _ctx: &HookCtx,
        _src: ContentSource,
        _content: Vec<Block>,
    ) -> Result<Vec<Block>, ExtError> {
        panic!("boom")
    }
}

#[tokio::test]
async fn before_persist_panic_withholds() {
    let script = || {
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("secret")],
                    labels: Labels::new(),
                },
            },
        }]
    };
    let (mut ctx, tool) = exec_ctx_with_tool(script());
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: Arc::new(PanicBeforePersist),
        timeout_ms: 30000,
    }]);
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Error {
                content: vec![text("output withheld")],
            },
            usage: None,
        }
    );
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn before_persist_fail_and_redact() {
    let script = || {
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("secret"), text("x")],
                    labels: Labels::new(),
                },
            },
        }]
    };

    let fail_ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::BeforePersist],
            ..FixturePlan::default()
        },
    ));
    let (mut ctx, tool) = exec_ctx_with_tool(script());
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: fail_ext.clone(),
        timeout_ms: 30000,
    }]);
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Error {
                content: vec![text("output withheld")],
            },
            usage: None,
        }
    );
    assert_eq!(tool.remaining(), 0);
    assert_eq!(
        fail_ext.persist_inputs()[0].0,
        ContentSource::ToolResult {
            call: CallId("c3_0".to_string()),
            name: "t".to_string(),
        }
    );

    let redact_ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            redact: true,
            ..FixturePlan::default()
        },
    ));
    let (mut ctx, tool) = exec_ctx_with_tool(script());
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: redact_ext.clone(),
        timeout_ms: 30000,
    }]);
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Ok {
                content: vec![
                    Block::Gone {
                        reason: agent_runtime::GoneReason::Redacted,
                    },
                    Block::Gone {
                        reason: agent_runtime::GoneReason::Redacted,
                    },
                ],
                labels: Labels::new(),
            },
            usage: None,
        }
    );
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn tool_panic_unknown() {
    let (ctx, tool) = exec_ctx_with_tool(vec![FakeRun {
        progress: Vec::new(),
        usage: Some(sample_usage()),
        action: FakeAction::Panic,
    }]);
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Unknown {
                note: "the tool panicked: FakeTool t: scripted panic (call 1)".to_string(),
            },
            usage: Some(reported_usage()),
        }
    );
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn cancel_grace_and_until_cancelled() {
    let grace_note = "the tool did not stop within 2000 ms after it was cancelled".to_string();

    let (mut ctx, tool) = exec_ctx_with_tool(vec![FakeRun {
        progress: Vec::new(),
        usage: None,
        action: FakeAction::IgnoreCancel,
    }]);
    let source = CancelSource::new();
    ctx.cancel = source.token();
    ctx.abort_grace_ms = 2000;
    let task = tokio::spawn(async move {
        exec(
            ctx,
            Effect::Exec {
                call: CallId("c3_0".to_string()),
            },
        )
        .await
    });
    for _ in 0..100 {
        tokio::task::yield_now().await;
    }
    source.cancel();
    sleep(Duration::from_millis(2000)).await;
    let result = task.await.expect("exec task did not panic");
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Unknown {
                note: grace_note.clone(),
            },
            usage: None,
        }
    );
    assert_eq!(tool.runs().len(), 1);

    let (mut ctx, tool) = exec_ctx_with_tool(vec![FakeRun {
        progress: Vec::new(),
        usage: None,
        action: FakeAction::UntilCancelled {
            outcome: ToolOutcome::Ok {
                content: vec![text("stopped")],
                labels: Labels::new(),
            },
        },
    }]);
    let source = CancelSource::new();
    ctx.cancel = source.token();
    ctx.abort_grace_ms = 2000;
    let task = tokio::spawn(async move {
        exec(
            ctx,
            Effect::Exec {
                call: CallId("c3_0".to_string()),
            },
        )
        .await
    });
    for _ in 0..100 {
        tokio::task::yield_now().await;
    }
    source.cancel();
    let result = task.await.expect("exec task did not panic");
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Ok {
                content: vec![text("stopped")],
                labels: Labels::new(),
            },
            usage: None,
        }
    );
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn edited_args_note_sorted_keys() {
    let log = vec![
        assistant(
            3,
            StopReason::ToolUse,
            vec![tool_call("c3_0", "t", json!({"p": 1}))],
        ),
        approval(
            4,
            4,
            vec![CallDecision {
                call: CallId("c3_0".to_string()),
                decision: Decision::Approve {
                    edited_args: Some(json!({"b": 2, "a": 1})),
                },
            }],
        ),
    ];
    let note = "[The approver changed the arguments to: {\"a\":1,\"b\":2}]".to_string();

    let mut ctx = base_ctx();
    ctx.log = Arc::new(log.clone());
    let tool = put_tool(
        &mut ctx,
        "t",
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![text("x")],
                    labels: Labels::new(),
                },
            },
        }],
    );
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Ok {
                content: vec![text(&note), text("x")],
                labels: Labels::new(),
            },
            usage: None,
        }
    );
    assert_eq!(tool.runs()[0].1, json!({"a": 1, "b": 2}));
    assert_eq!(tool.remaining(), 0);

    let mut ctx = base_ctx();
    ctx.log = Arc::new(log);
    let tool = put_tool(
        &mut ctx,
        "t",
        vec![FakeRun {
            progress: Vec::new(),
            usage: None,
            action: FakeAction::Panic,
        }],
    );
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Unknown {
                note: format!("{note}\nthe tool panicked: FakeTool t: scripted panic (call 1)"),
            },
            usage: None,
        }
    );
    assert_eq!(tool.runs()[0].1, json!({"a": 1, "b": 2}));
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn unknown_tool() {
    let mut ctx = base_ctx();
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "x", json!({}))],
    )]);
    let result = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        result,
        Input::ToolDone {
            call: CallId("c3_0".to_string()),
            outcome: ToolOutcome::Error {
                content: vec![text("unknown tool: x")],
            },
            usage: None,
        }
    );
}

#[tokio::test(start_paused = true)]
async fn diagnostics_lines() {
    let diag = Arc::new(DiagLog::new());
    let (mut ctx, tool) = exec_ctx_with_tool(vec![FakeRun {
        progress: Vec::new(),
        usage: None,
        action: FakeAction::Return {
            outcome: ToolOutcome::Ok {
                content: Vec::new(),
                labels: Labels::new(),
            },
        },
    }]);
    ctx.diagnostics = Some(diag.clone());
    let _ = exec(
        ctx,
        Effect::Exec {
            call: CallId("c3_0".to_string()),
        },
    )
    .await;
    assert_eq!(
        diag.lines(),
        vec![
            "effect start exec call=c3_0".to_string(),
            "effect done exec call=c3_0 -> ToolDone in 0 ms".to_string(),
        ]
    );
    assert_eq!(tool.remaining(), 0);
}
