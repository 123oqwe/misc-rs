//! `Gate` 执行器的测试（3.5、T5、W、R11、RT12）：直接构造 effect 调 `effects::gate::gate`，检查查调用、查工具和参数、
//! `inspect`、解析路径、换 `Keyed` 键、过钩子 2 取最严、回 `Gated`。不联网、不读真实时间（超时和宽限用暂停时钟）。

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use serde_json::json;
use tokio::time::timeout;

use agent_kernel::{GateItem, GateOutcome};
use agent_runtime::effects::gate::gate;
use agent_runtime::testkit::{
    effect_ctx, emitter, DiagLog, FakeInspect, FakeTool, FixtureExt, FixturePlan, HookPoint,
    MemEnv, MemStore,
};
use agent_runtime::{
    Access, AskMode, Block, CallDecision, CallId, CallInfo, CancelSource, Concurrency, Decision,
    Effect, EffectClass, EffectCtx, EnvError, Event, EventBody, ExtSlot, Input, Json, Labels,
    PathAccess, ResumeCause, Seq, StopReason, Store, ToolSlot, Verdict, LOG_VERSION,
};

/// 一条调用编号。
fn call(id: &str) -> CallId {
    CallId(id.to_string())
}

/// 一条事件。
fn event(seq: Seq, body: EventBody) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body,
    }
}

/// 一条助手消息。
fn assistant(seq: Seq, stop: StopReason, content: Vec<Block>) -> Event {
    event(
        seq,
        EventBody::AssistantMessage {
            content,
            stop,
            model: "fake".to_string(),
            upto: seq - 1,
            labels: Labels::new(),
        },
    )
}

/// 一条带批准决定的 `Resumed`。
fn resumed_approval(seq: Seq, of: Seq, decisions: Vec<CallDecision>) -> Event {
    event(
        seq,
        EventBody::Resumed {
            cause: ResumeCause::Approval { of, decisions },
        },
    )
}

/// 一个工具调用块。
fn tool_call(id: &str, name: &str, args: Json, raw: Option<String>) -> Block {
    Block::ToolCall {
        id: CallId(id.to_string()),
        name: name.to_string(),
        args,
        raw,
    }
}

/// 用例 1 的事实：读 `a.txt`。
fn info_read_a_txt() -> CallInfo {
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

/// 用例 1 的事实，路径已换成规范路径。
fn info_read_a_txt_resolved() -> CallInfo {
    CallInfo {
        concurrency: Concurrency::Shared,
        effect: EffectClass::ReadOnly,
        paths: vec![PathAccess {
            path: "/w/a.txt".to_string(),
            access: Access::Read,
        }],
        summary: "read a.txt".to_string(),
    }
}

/// 根目录是 `/w` 的 `MemEnv` 和空 Store，配好用例 1 的日志和工具 `t`。
fn ctx_case1() -> EffectCtx {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": "a.txt"}), None)],
    )]);
    let (emit, _) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(info_read_a_txt()),
        Vec::new(),
    ));
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool,
            emit: emit.clone(),
        },
    )]));
    ctx
}

/// 一个只有工具 `t`（用例 1 的事实）的工具表。
fn tools_case1() -> Arc<BTreeMap<String, ToolSlot>> {
    let (emit, _) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(info_read_a_txt()),
        Vec::new(),
    ));
    Arc::new(BTreeMap::from([("t".to_string(), ToolSlot { tool, emit })]))
}

#[tokio::test]
async fn allow_no_ext_canonical_path() {
    let ctx = ctx_case1();

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: call("c3_0"),
                outcome: GateOutcome::Allow {
                    info: info_read_a_txt_resolved(),
                    reason: String::new(),
                },
            }],
        }
    );
}

#[tokio::test]
async fn unknown_call_and_tool() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "x", json!({}), None)],
    )]);

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c9_9"), call("c3_0")],
            approved: vec![],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![
                GateItem {
                    call: call("c9_9"),
                    outcome: GateOutcome::Invalid {
                        error: "unknown call: c9_9".to_string(),
                    },
                },
                GateItem {
                    call: call("c3_0"),
                    outcome: GateOutcome::Invalid {
                        error: "unknown tool: x".to_string(),
                    },
                },
            ],
        }
    );
}

#[tokio::test]
async fn raw_args() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![
        assistant(
            3,
            StopReason::MaxTokens,
            vec![tool_call(
                "c3_0",
                "t",
                json!(null),
                Some("{\"p\":".to_string()),
            )],
        ),
        assistant(
            5,
            StopReason::ToolUse,
            vec![tool_call("c5_0", "t", json!({}), Some("x".to_string()))],
        ),
    ]);
    let (emit, _) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Panic,
        Vec::new(),
    ));
    ctx.tools = Arc::new(BTreeMap::from([("t".to_string(), ToolSlot { tool, emit })]));

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 5,
            calls: vec![call("c3_0"), call("c5_0")],
            approved: vec![],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Gated {
            epoch: 5,
            outcomes: vec![
                GateItem {
                    call: call("c3_0"),
                    outcome: GateOutcome::Invalid {
                        error: "the output hit the token limit before the arguments were complete; send the call again in smaller pieces".to_string(),
                    },
                },
                GateItem {
                    call: call("c5_0"),
                    outcome: GateOutcome::Invalid {
                        error: "the arguments are not valid JSON".to_string(),
                    },
                },
            ],
        }
    );
}

#[tokio::test]
async fn inspect_error_and_panic() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![
            tool_call("c3_0", "e", json!({}), None),
            tool_call("c3_1", "p", json!({}), None),
        ],
    )]);
    let (emit, _) = emitter();
    let e = Arc::new(FakeTool::new(
        "e",
        json!({}),
        FakeInspect::Error("bad p".to_string()),
        Vec::new(),
    ));
    let p = Arc::new(FakeTool::new(
        "p",
        json!({}),
        FakeInspect::Panic,
        Vec::new(),
    ));
    ctx.tools = Arc::new(BTreeMap::from([
        (
            "e".to_string(),
            ToolSlot {
                tool: e,
                emit: emit.clone(),
            },
        ),
        ("p".to_string(), ToolSlot { tool: p, emit }),
    ]));

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0"), call("c3_1")],
            approved: vec![],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![
                GateItem {
                    call: call("c3_0"),
                    outcome: GateOutcome::Invalid {
                        error: "bad p".to_string(),
                    },
                },
                GateItem {
                    call: call("c3_1"),
                    outcome: GateOutcome::Invalid {
                        error: "the tool panicked while checking the arguments: FakeTool p: scripted inspect panic".to_string(),
                    },
                },
            ],
        }
    );
}

#[tokio::test]
async fn resolve_errors() {
    let env = Arc::new(MemEnv::with_ro_roots(
        PathBuf::from("/w"),
        vec![PathBuf::from("/w/ro")],
    ));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![
            tool_call("c3_0", "a", json!({}), None),
            tool_call("c3_1", "b", json!({}), None),
        ],
    )]);
    let (emit, _) = emitter();
    let a = Arc::new(FakeTool::new(
        "a",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![PathAccess {
                path: "../etc/x".to_string(),
                access: Access::Read,
            }],
            summary: "s".to_string(),
        }),
        Vec::new(),
    ));
    let b = Arc::new(FakeTool::new(
        "b",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::LocalWrite,
            paths: vec![PathAccess {
                path: "ro/f".to_string(),
                access: Access::Write,
            }],
            summary: "s".to_string(),
        }),
        Vec::new(),
    ));
    ctx.tools = Arc::new(BTreeMap::from([
        (
            "a".to_string(),
            ToolSlot {
                tool: a,
                emit: emit.clone(),
            },
        ),
        ("b".to_string(), ToolSlot { tool: b, emit }),
    ]));

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0"), call("c3_1")],
            approved: vec![],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![
                GateItem {
                    call: call("c3_0"),
                    outcome: GateOutcome::Invalid {
                        error: "path is outside the allowed roots: ../etc/x".to_string(),
                    },
                },
                GateItem {
                    call: call("c3_1"),
                    outcome: GateOutcome::Invalid {
                        error: "path is in a read-only root: ro/f".to_string(),
                    },
                },
            ],
        }
    );
}

#[tokio::test]
async fn keyed_key_rewritten() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![
            tool_call("c3_0", "k", json!({}), None),
            tool_call("c3_1", "o", json!({}), None),
        ],
    )]);
    let (emit, _) = emitter();
    let k = Arc::new(FakeTool::new(
        "k",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Keyed {
                key: "Src/A.rs".to_string(),
            },
            effect: EffectClass::LocalWrite,
            paths: vec![PathAccess {
                path: "Src/A.rs".to_string(),
                access: Access::Write,
            }],
            summary: "edit".to_string(),
        }),
        Vec::new(),
    ));
    let o = Arc::new(FakeTool::new(
        "o",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Keyed {
                key: "lock-1".to_string(),
            },
            effect: EffectClass::LocalWrite,
            paths: vec![PathAccess {
                path: "Src/A.rs".to_string(),
                access: Access::Write,
            }],
            summary: "edit".to_string(),
        }),
        Vec::new(),
    ));
    ctx.tools = Arc::new(BTreeMap::from([
        (
            "k".to_string(),
            ToolSlot {
                tool: k,
                emit: emit.clone(),
            },
        ),
        ("o".to_string(), ToolSlot { tool: o, emit }),
    ]));

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0"), call("c3_1")],
            approved: vec![],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![
                GateItem {
                    call: call("c3_0"),
                    outcome: GateOutcome::Allow {
                        info: CallInfo {
                            concurrency: Concurrency::Keyed {
                                key: "/w/src/a.rs".to_string(),
                            },
                            effect: EffectClass::LocalWrite,
                            paths: vec![PathAccess {
                                path: "/w/Src/A.rs".to_string(),
                                access: Access::Write,
                            }],
                            summary: "edit".to_string(),
                        },
                        reason: String::new(),
                    },
                },
                GateItem {
                    call: call("c3_1"),
                    outcome: GateOutcome::Allow {
                        info: CallInfo {
                            concurrency: Concurrency::Keyed {
                                key: "lock-1".to_string(),
                            },
                            effect: EffectClass::LocalWrite,
                            paths: vec![PathAccess {
                                path: "/w/Src/A.rs".to_string(),
                                access: Access::Write,
                            }],
                            summary: "edit".to_string(),
                        },
                        reason: String::new(),
                    },
                },
            ],
        }
    );
}

#[tokio::test]
async fn strictest_wins() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": "a.txt"}), None)],
    )]);
    ctx.tools = tools_case1();
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            verdict: Some(Verdict::Allow {
                reason: "ok1".to_string(),
            }),
            ..FixturePlan::default()
        },
    ));
    let e2 = Arc::new(FixtureExt::new(
        "e2",
        FixturePlan {
            verdict: Some(Verdict::Ask {
                reason: "check".to_string(),
            }),
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![
        ExtSlot {
            name: "e1".to_string(),
            ext: e1.clone(),
            timeout_ms: 30000,
        },
        ExtSlot {
            name: "e2".to_string(),
            ext: e2.clone(),
            timeout_ms: 30000,
        },
    ]);

    let r1 = gate(
        ctx.clone(),
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        r1,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: call("c3_0"),
                outcome: GateOutcome::Ask {
                    reason: "check".to_string(),
                    summary: "read a.txt".to_string(),
                },
            }],
        }
    );

    let r2 = gate(
        ctx.clone(),
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![call("c3_0")],
        },
    )
    .await;
    assert_eq!(
        r2,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: call("c3_0"),
                outcome: GateOutcome::Allow {
                    info: info_read_a_txt_resolved(),
                    reason: "check".to_string(),
                },
            }],
        }
    );

    ctx.ask = AskMode::Deny;
    let r3 = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        r3,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: call("c3_0"),
                outcome: GateOutcome::Deny {
                    reason: "approval is not available in this session".to_string(),
                },
            }],
        }
    );

    assert_eq!(
        e2.tool_views()[0].info.paths,
        vec![PathAccess {
            path: "/w/a.txt".to_string(),
            access: Access::Read,
        }]
    );
}

#[tokio::test]
async fn deny_stops_chain() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": "a.txt"}), None)],
    )]);
    ctx.tools = tools_case1();
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            verdict: Some(Verdict::Deny {
                reason: "no".to_string(),
            }),
            ..FixturePlan::default()
        },
    ));
    let e2 = Arc::new(FixtureExt::new("e2", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![
        ExtSlot {
            name: "e1".to_string(),
            ext: e1.clone(),
            timeout_ms: 30000,
        },
        ExtSlot {
            name: "e2".to_string(),
            ext: e2.clone(),
            timeout_ms: 30000,
        },
    ]);

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![],
        },
    )
    .await;

    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: call("c3_0"),
                outcome: GateOutcome::Deny {
                    reason: "no".to_string(),
                },
            }],
        }
    );
    assert_eq!(e1.hook_calls(), vec![HookPoint::BeforeTool]);
    assert!(e2.hook_calls().is_empty());
}

#[tokio::test(start_paused = true)]
async fn hook_error_and_timeout() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": "a.txt"}), None)],
    )]);
    ctx.tools = tools_case1();

    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::BeforeTool],
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1,
        timeout_ms: 30000,
    }]);
    let r1 = gate(
        ctx.clone(),
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        r1,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: call("c3_0"),
                outcome: GateOutcome::Deny {
                    reason: "extension e1: before_tool failed: fixture e1: before_tool failed"
                        .to_string(),
                },
            }],
        }
    );

    let e2 = Arc::new(FixtureExt::new(
        "e2",
        FixturePlan {
            hang: vec![HookPoint::BeforeTool],
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e2".to_string(),
        ext: e2,
        timeout_ms: 1000,
    }]);
    let r2 = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        r2,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: call("c3_0"),
                outcome: GateOutcome::Deny {
                    reason: "extension e2: before_tool timed out after 1000 ms".to_string(),
                },
            }],
        }
    );
}

#[tokio::test]
async fn edited_args_reinspect() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![
        assistant(
            3,
            StopReason::ToolUse,
            vec![tool_call(
                "c3_0",
                "t",
                json!({"p": "a.txt"}),
                Some("x".to_string()),
            )],
        ),
        resumed_approval(
            4,
            4,
            vec![CallDecision {
                call: call("c3_0"),
                decision: Decision::Approve {
                    edited_args: Some(json!({"p": "b.txt"})),
                },
            }],
        ),
    ]);
    let (emit, _) = emitter();
    let tool = Arc::new(FakeTool::new(
        "t",
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: "ok".to_string(),
        }),
        Vec::new(),
    ));
    ctx.tools = Arc::new(BTreeMap::from([("t".to_string(), ToolSlot { tool, emit })]));
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1.clone(),
        timeout_ms: 30000,
    }]);

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![call("c3_0")],
        },
    )
    .await;

    match result {
        Input::Gated { epoch, outcomes } => {
            assert_eq!(epoch, 3);
            assert_eq!(outcomes.len(), 1);
            assert_eq!(outcomes[0].call, call("c3_0"));
            assert!(matches!(outcomes[0].outcome, GateOutcome::Allow { .. }));
        }
        other => panic!("unexpected result: {other:?}"),
    }
    assert_eq!(e1.tool_views()[0].args, json!({"p": "b.txt"}));
}

#[tokio::test(start_paused = true)]
async fn cancel_grace() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": "a.txt"}), None)],
    )]);
    ctx.tools = tools_case1();
    let e1 = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            hang: vec![HookPoint::BeforeTool],
            ..FixturePlan::default()
        },
    ));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1.clone(),
        timeout_ms: 30000,
    }]);
    let source = CancelSource::new();
    ctx.cancel = source.token();
    ctx.abort_grace_ms = 2000;

    let task = tokio::spawn(async move {
        gate(
            ctx,
            Effect::Gate {
                epoch: 3,
                calls: vec![call("c3_0")],
                approved: vec![],
            },
        )
        .await
    });
    for _ in 0..100 {
        if e1.hook_calls().len() == 1 {
            break;
        }
        tokio::task::yield_now().await;
    }
    assert_eq!(e1.hook_calls(), vec![HookPoint::BeforeTool]);

    source.cancel();
    let result = timeout(Duration::from_millis(3000), task)
        .await
        .expect("gate returns after the grace window")
        .expect("gate task did not panic");
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: call("c3_0"),
                outcome: GateOutcome::Invalid {
                    error: "cancelled".to_string(),
                },
            }],
        }
    );
}

#[tokio::test(start_paused = true)]
async fn diagnostics_lines() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/w")));
    let store: Arc<dyn Store> = Arc::new(MemStore::new());
    let mut ctx = effect_ctx(env, store);
    let diag = Arc::new(DiagLog::new());
    ctx.diagnostics = Some(diag.clone());
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "t", json!({"p": "a.txt"}), None)],
    )]);
    ctx.tools = tools_case1();
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1,
        timeout_ms: 30000,
    }]);

    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![call("c3_0")],
            approved: vec![],
        },
    )
    .await;

    assert!(matches!(result, Input::Gated { .. }));
    assert_eq!(
        diag.lines(),
        vec![
            "effect start gate epoch=3 calls=1".to_string(),
            "hook e1 before_tool ok in 0 ms".to_string(),
            "effect done gate epoch=3 calls=1 -> Gated in 0 ms".to_string(),
        ]
    );
}

#[test]
fn env_error_text() {
    assert_eq!(
        EnvError::OutsideRoot {
            path: "p".to_string()
        }
        .to_string(),
        "path is outside the allowed roots: p"
    );
    assert_eq!(
        EnvError::ReadOnly {
            path: "p".to_string()
        }
        .to_string(),
        "path is in a read-only root: p"
    );
    assert_eq!(
        EnvError::NotFound {
            path: "p".to_string()
        }
        .to_string(),
        "path not found: p"
    );
    assert_eq!(
        EnvError::Unavailable {
            message: "m".to_string()
        }
        .to_string(),
        "the environment is unavailable: m"
    );
    assert_eq!(
        EnvError::Spawn {
            message: "m".to_string()
        }
        .to_string(),
        "could not start a process: m"
    );
    assert_eq!(
        EnvError::Io {
            message: "m".to_string()
        }
        .to_string(),
        "i/o error: m"
    );
}
