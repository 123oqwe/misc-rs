//! `Gate` 执行器的测试（4.5、T5、R6、R11、RT4、RT12）：直接构造 effect 调 `effects::gate::gate`，检查找调用、
//! 查工具和参数、`inspect`、解析路径、换 `Keyed` 键、过钩子 2 取最严、回 `Gated`。不联网、不读真实时间
//! （超时和宽限用暂停时钟）。

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

use serde_json::json;
use tokio::time::sleep;

use agent_kernel::{GateItem, GateOutcome};
use agent_runtime::effects::gate::gate;
use agent_runtime::testkit::{
    effect_ctx, emitter, DiagLog, FakeInspect, FakeTool, FixtureExt, FixturePlan, HookPoint,
    MemEnv, MemStore,
};
use agent_runtime::{
    Access, AskMode, Block, CallDecision, CallId, CallInfo, CallView, CancelSource, Concurrency,
    Decision, Effect, EffectClass, EffectCtx, Env, EnvError, Event, EventBody, ExtError, ExtSlot,
    Extension, HookCtx, Input, Json, Labels, PathAccess, ResumeCause, Seq, StopReason, Store, Tool,
    ToolCtx, ToolOutcome, ToolSlot, ToolSpec, Verdict, LOG_VERSION,
};

/// 用例 1 的调用：`t` 报一个 `Read` 的 `a.txt`，摘要是 `read a.txt`。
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

/// 按参数给出不同 `inspect` 结果的工具：`a.txt` 只读，`b.txt` 写。
struct ArgsTool;

#[async_trait::async_trait]
impl Tool for ArgsTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "t".to_string(),
            description: "t".to_string(),
            parameters: json!({}),
            annotations: None,
        }
    }

    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        match args["p"].as_str() {
            Some("a.txt") => Ok(case1_info()),
            Some("b.txt") => Ok(CallInfo {
                concurrency: Concurrency::Exclusive,
                effect: EffectClass::LocalWrite,
                paths: vec![PathAccess {
                    path: "b.txt".to_string(),
                    access: Access::Write,
                }],
                summary: "write b.txt".to_string(),
            }),
            _ => Err("bad args".to_string()),
        }
    }

    async fn run(&self, _ctx: ToolCtx, _args: Json) -> ToolOutcome {
        ToolOutcome::Ok {
            content: vec![],
            labels: Labels::new(),
        }
    }
}

/// 根目录是 `/w` 的假 Env，包在 `Arc<dyn Env>` 里。
fn env() -> Arc<dyn Env> {
    Arc::new(MemEnv::new(PathBuf::from("/w")))
}

/// 空的内存 Store。
fn store() -> Arc<dyn Store> {
    Arc::new(MemStore::new())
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
fn tool_call(id: &str, name: &str, args: serde_json::Value, raw: Option<String>) -> Block {
    Block::ToolCall {
        id: CallId(id.to_string()),
        name: name.to_string(),
        args,
        raw,
    }
}

/// 造一个带工具 `t` 的执行器上下文；`t` 的 `inspect` 答 `info`。
fn gate_ctx(tool_name: &str, info: CallInfo) -> EffectCtx {
    let (emit, _log) = emitter();
    let mut ctx = effect_ctx(env(), store());
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", tool_name, json!({"p": "a.txt"}), None)],
    )]);
    ctx.tools = Arc::new(BTreeMap::from([(
        tool_name.to_string(),
        ToolSlot {
            tool: Arc::new(FakeTool::new(
                tool_name,
                json!({}),
                FakeInspect::Info(info),
                Vec::new(),
            )),
            emit: emit.clone(),
        },
    )]));
    ctx
}

#[tokio::test]
async fn allow_no_ext_canonical_path() {
    let ctx = gate_ctx("t", case1_info());
    let expected_path = ctx.env.resolve("a.txt", Access::Read).unwrap();
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Allow {
                    info: CallInfo {
                        concurrency: Concurrency::Shared,
                        effect: EffectClass::ReadOnly,
                        paths: vec![PathAccess {
                            path: expected_path.to_str().unwrap().to_string(),
                            access: Access::Read,
                        }],
                        summary: "read a.txt".to_string(),
                    },
                    reason: String::new(),
                },
            }],
        }
    );
}

#[tokio::test]
async fn unknown_call_and_tool() {
    let mut ctx = effect_ctx(env(), store());
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![tool_call("c3_0", "x", json!({}), None)],
    )]);
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c9_9".to_string()), CallId("c3_0".to_string())],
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
                    call: CallId("c9_9".to_string()),
                    outcome: GateOutcome::Invalid {
                        error: "unknown call: c9_9".to_string(),
                    },
                },
                GateItem {
                    call: CallId("c3_0".to_string()),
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
    let (emit, _log) = emitter();
    let mut ctx = effect_ctx(env(), store());
    ctx.log = Arc::new(vec![
        assistant(
            3,
            StopReason::MaxTokens,
            vec![tool_call(
                "c3_0",
                "t",
                serde_json::Value::Null,
                Some("{\"p\":".to_string()),
            )],
        ),
        assistant(
            5,
            StopReason::ToolUse,
            vec![tool_call(
                "c5_0",
                "t",
                serde_json::Value::Null,
                Some("x".to_string()),
            )],
        ),
    ]);
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: Arc::new(FakeTool::new(
                "t",
                json!({}),
                FakeInspect::Panic,
                Vec::new(),
            )),
            emit: emit.clone(),
        },
    )]));
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 5,
            calls: vec![CallId("c3_0".to_string()), CallId("c5_0".to_string())],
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
                    call: CallId("c3_0".to_string()),
                    outcome: GateOutcome::Invalid {
                        error: "the output hit the token limit before the arguments were complete; send the call again in smaller pieces".to_string(),
                    },
                },
                GateItem {
                    call: CallId("c5_0".to_string()),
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
    let (emit, _log) = emitter();
    let mut ctx = effect_ctx(env(), store());
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![
            tool_call("c3_0", "e", json!({}), None),
            tool_call("c3_1", "p", json!({}), None),
        ],
    )]);
    let tool = |name: &str, inspect: FakeInspect| ToolSlot {
        tool: Arc::new(FakeTool::new(name, json!({}), inspect, Vec::new())),
        emit: emit.clone(),
    };
    ctx.tools = Arc::new(BTreeMap::from([
        (
            "e".to_string(),
            tool("e", FakeInspect::Error("bad p".to_string())),
        ),
        ("p".to_string(), tool("p", FakeInspect::Panic)),
    ]));
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string()), CallId("c3_1".to_string())],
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
                    call: CallId("c3_0".to_string()),
                    outcome: GateOutcome::Invalid {
                        error: "bad p".to_string(),
                    },
                },
                GateItem {
                    call: CallId("c3_1".to_string()),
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
    let env: Arc<dyn Env> = Arc::new(MemEnv::with_ro_roots(
        PathBuf::from("/w"),
        vec![PathBuf::from("/w/ro")],
    ));
    let (emit, _log) = emitter();
    let mut ctx = effect_ctx(env, store());
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![
            tool_call("c3_0", "a", json!({}), None),
            tool_call("c3_1", "b", json!({}), None),
        ],
    )]);
    let tool = |name: &str, paths: Vec<PathAccess>| ToolSlot {
        tool: Arc::new(FakeTool::new(
            name,
            json!({}),
            FakeInspect::Info(CallInfo {
                concurrency: Concurrency::Shared,
                effect: EffectClass::ReadOnly,
                paths,
                summary: "s".to_string(),
            }),
            Vec::new(),
        )),
        emit: emit.clone(),
    };
    ctx.tools = Arc::new(BTreeMap::from([
        (
            "a".to_string(),
            tool(
                "a",
                vec![PathAccess {
                    path: "../etc/x".to_string(),
                    access: Access::Read,
                }],
            ),
        ),
        (
            "b".to_string(),
            tool(
                "b",
                vec![PathAccess {
                    path: "ro/f".to_string(),
                    access: Access::Write,
                }],
            ),
        ),
    ]));
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string()), CallId("c3_1".to_string())],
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
                    call: CallId("c3_0".to_string()),
                    outcome: GateOutcome::Invalid {
                        error: "path is outside the allowed roots: ../etc/x".to_string(),
                    },
                },
                GateItem {
                    call: CallId("c3_1".to_string()),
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
    let ctx = effect_ctx(env(), store());
    let expected_path = ctx.env.resolve("Src/A.rs", Access::Write).unwrap();
    let (emit, _log) = emitter();
    let mut ctx = ctx;
    ctx.log = Arc::new(vec![assistant(
        3,
        StopReason::ToolUse,
        vec![
            tool_call("c3_0", "k", json!({}), None),
            tool_call("c3_1", "o", json!({}), None),
        ],
    )]);
    let paths = || {
        vec![PathAccess {
            path: "Src/A.rs".to_string(),
            access: Access::Write,
        }]
    };
    ctx.tools = Arc::new(BTreeMap::from([
        (
            "k".to_string(),
            ToolSlot {
                tool: Arc::new(FakeTool::new(
                    "k",
                    json!({}),
                    FakeInspect::Info(CallInfo {
                        concurrency: Concurrency::Keyed {
                            key: "Src/A.rs".to_string(),
                        },
                        effect: EffectClass::LocalWrite,
                        paths: paths(),
                        summary: "edit".to_string(),
                    }),
                    Vec::new(),
                )),
                emit: emit.clone(),
            },
        ),
        (
            "o".to_string(),
            ToolSlot {
                tool: Arc::new(FakeTool::new(
                    "o",
                    json!({}),
                    FakeInspect::Info(CallInfo {
                        concurrency: Concurrency::Keyed {
                            key: "lock-1".to_string(),
                        },
                        effect: EffectClass::LocalWrite,
                        paths: paths(),
                        summary: "edit".to_string(),
                    }),
                    Vec::new(),
                )),
                emit: emit.clone(),
            },
        ),
    ]));
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string()), CallId("c3_1".to_string())],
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
                    call: CallId("c3_0".to_string()),
                    outcome: GateOutcome::Allow {
                        info: CallInfo {
                            concurrency: Concurrency::Keyed {
                                key: expected_path.to_str().unwrap().to_lowercase(),
                            },
                            effect: EffectClass::LocalWrite,
                            paths: vec![PathAccess {
                                path: expected_path.to_str().unwrap().to_string(),
                                access: Access::Write,
                            }],
                            summary: "edit".to_string(),
                        },
                        reason: String::new(),
                    },
                },
                GateItem {
                    call: CallId("c3_1".to_string()),
                    outcome: GateOutcome::Allow {
                        info: CallInfo {
                            concurrency: Concurrency::Keyed {
                                key: "lock-1".to_string(),
                            },
                            effect: EffectClass::LocalWrite,
                            paths: vec![PathAccess {
                                path: expected_path.to_str().unwrap().to_string(),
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
    let extensions = |e1: Arc<FixtureExt>, e2: Arc<FixtureExt>| {
        Arc::new(vec![
            ExtSlot {
                name: "e1".to_string(),
                ext: e1,
                timeout_ms: 30000,
            },
            ExtSlot {
                name: "e2".to_string(),
                ext: e2,
                timeout_ms: 30000,
            },
        ])
    };
    let expected_path = {
        let ctx = gate_ctx("t", case1_info());
        ctx.env.resolve("a.txt", Access::Read).unwrap()
    };

    let mut ctx = gate_ctx("t", case1_info());
    ctx.extensions = extensions(e1.clone(), e2.clone());
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Ask {
                    reason: "check".to_string(),
                    summary: "read a.txt".to_string(),
                },
            }],
        }
    );

    let mut ctx = gate_ctx("t", case1_info());
    ctx.extensions = extensions(e1.clone(), e2.clone());
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![CallId("c3_0".to_string())],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Allow {
                    info: CallInfo {
                        concurrency: Concurrency::Shared,
                        effect: EffectClass::ReadOnly,
                        paths: vec![PathAccess {
                            path: expected_path.to_str().unwrap().to_string(),
                            access: Access::Read,
                        }],
                        summary: "read a.txt".to_string(),
                    },
                    reason: "check".to_string(),
                },
            }],
        }
    );

    let mut ctx = gate_ctx("t", case1_info());
    ctx.extensions = extensions(e1.clone(), e2.clone());
    ctx.ask = AskMode::Deny;
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Deny {
                    reason: "approval is not available in this session".to_string(),
                },
            }],
        }
    );

    assert_eq!(
        e2.tool_views()[0].info.paths,
        vec![PathAccess {
            path: expected_path.to_str().unwrap().to_string(),
            access: Access::Read,
        }]
    );
}

#[tokio::test]
async fn deny_stops_chain() {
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
    let mut ctx = gate_ctx("t", case1_info());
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
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Deny {
                    reason: "no".to_string(),
                },
            }],
        }
    );
    assert_eq!(e1.hook_calls(), vec![HookPoint::BeforeTool]);
    assert!(e2.hook_calls().is_empty());
}

/// `before_tool` 里 panic 的扩展（`before_tool_panic_denies` 用）。
struct PanicBeforeTool;

#[async_trait::async_trait]
impl Extension for PanicBeforeTool {
    fn name(&self) -> &str {
        "e1"
    }

    async fn before_tool(&self, _ctx: &HookCtx, _call: &CallView) -> Result<Verdict, ExtError> {
        panic!("boom")
    }
}

#[tokio::test]
async fn before_tool_panic_denies() {
    let mut ctx = gate_ctx("t", case1_info());
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: Arc::new(PanicBeforeTool),
        timeout_ms: 30000,
    }]);
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Deny {
                    reason: "extension e1: before_tool panicked: boom".to_string(),
                },
            }],
        }
    );
}

#[tokio::test(start_paused = true)]
async fn hook_error_and_timeout() {
    let fail_ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            fail: vec![HookPoint::BeforeTool],
            ..FixturePlan::default()
        },
    ));
    let mut ctx = gate_ctx("t", case1_info());
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: fail_ext,
        timeout_ms: 30000,
    }]);
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Deny {
                    reason: "extension e1: before_tool failed: fixture e1: before_tool failed"
                        .to_string(),
                },
            }],
        }
    );

    let hang_ext = Arc::new(FixtureExt::new(
        "e2",
        FixturePlan {
            hang: vec![HookPoint::BeforeTool],
            ..FixturePlan::default()
        },
    ));
    let mut ctx = gate_ctx("t", case1_info());
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e2".to_string(),
        ext: hang_ext,
        timeout_ms: 1000,
    }]);
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![],
        },
    )
    .await;
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Deny {
                    reason: "extension e2: before_tool timed out after 1000 ms".to_string(),
                },
            }],
        }
    );
}

#[tokio::test]
async fn edited_args_reinspect() {
    let (emit, _log) = emitter();
    let mut ctx = effect_ctx(env(), store());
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
        Event {
            v: LOG_VERSION,
            seq: 4,
            at_ms: 1_004,
            body: EventBody::Resumed {
                cause: ResumeCause::Approval {
                    of: 4,
                    decisions: vec![CallDecision {
                        call: CallId("c3_0".to_string()),
                        decision: Decision::Approve {
                            edited_args: Some(json!({"p": "b.txt"})),
                        },
                    }],
                },
            },
        },
    ]);
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: Arc::new(ArgsTool),
            emit: emit.clone(),
        },
    )]));
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1.clone(),
        timeout_ms: 30000,
    }]);
    let expected = ctx.env.resolve("b.txt", Access::Write).unwrap();
    let result = gate(
        ctx,
        Effect::Gate {
            epoch: 3,
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![CallId("c3_0".to_string())],
        },
    )
    .await;
    let outcomes = match result {
        Input::Gated { epoch: 3, outcomes } => outcomes,
        other => panic!("expected Gated epoch 3, got {other:?}"),
    };
    assert_eq!(outcomes.len(), 1);
    let info = match &outcomes[0].outcome {
        GateOutcome::Allow { info, .. } => info,
        other => panic!("expected Allow, got {other:?}"),
    };
    assert_eq!(info.summary, "write b.txt");
    assert_eq!(info.effect, EffectClass::LocalWrite);
    let expected_paths = vec![PathAccess {
        path: expected.to_str().unwrap().to_string(),
        access: Access::Write,
    }];
    assert_eq!(info.paths, expected_paths);
    assert_eq!(e1.tool_views()[0].args, json!({"p": "b.txt"}));
    assert_eq!(e1.tool_views()[0].info.paths, expected_paths);
}

#[tokio::test]
async fn edited_args_none_uses_original() {
    let (emit, _log) = emitter();
    let mut ctx = effect_ctx(env(), store());
    ctx.log = Arc::new(vec![
        assistant(
            3,
            StopReason::ToolUse,
            vec![tool_call("c3_0", "t", json!({"p": "a.txt"}), None)],
        ),
        Event {
            v: LOG_VERSION,
            seq: 4,
            at_ms: 1_004,
            body: EventBody::Resumed {
                cause: ResumeCause::Approval {
                    of: 4,
                    decisions: vec![CallDecision {
                        call: CallId("c3_0".to_string()),
                        decision: Decision::Approve { edited_args: None },
                    }],
                },
            },
        },
    ]);
    ctx.tools = Arc::new(BTreeMap::from([(
        "t".to_string(),
        ToolSlot {
            tool: Arc::new(ArgsTool),
            emit: emit.clone(),
        },
    )]));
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
            calls: vec![CallId("c3_0".to_string())],
            approved: vec![CallId("c3_0".to_string())],
        },
    )
    .await;
    let outcomes = match result {
        Input::Gated { epoch: 3, outcomes } => outcomes,
        other => panic!("expected Gated epoch 3, got {other:?}"),
    };
    assert_eq!(outcomes.len(), 1);
    let info = match &outcomes[0].outcome {
        GateOutcome::Allow { info, .. } => info,
        other => panic!("expected Allow, got {other:?}"),
    };
    assert_eq!(info.summary, "read a.txt");
    assert_eq!(info.effect, EffectClass::ReadOnly);
    assert_eq!(e1.tool_views()[0].args, json!({"p": "a.txt"}));
}

#[tokio::test(start_paused = true)]
async fn cancel_grace() {
    let hang_ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            hang: vec![HookPoint::BeforeTool],
            ..FixturePlan::default()
        },
    ));
    let source = CancelSource::new();
    let mut ctx = gate_ctx("t", case1_info());
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: hang_ext,
        timeout_ms: 30000,
    }]);
    ctx.cancel = source.token();
    ctx.abort_grace_ms = 2000;

    let task = tokio::spawn(async move {
        gate(
            ctx,
            Effect::Gate {
                epoch: 3,
                calls: vec![CallId("c3_0".to_string())],
                approved: vec![],
            },
        )
        .await
    });
    for _ in 0..100 {
        tokio::task::yield_now().await;
    }
    source.cancel();
    sleep(std::time::Duration::from_millis(2000)).await;
    let result = task.await.expect("gate task did not panic");
    assert_eq!(
        result,
        Input::Gated {
            epoch: 3,
            outcomes: vec![GateItem {
                call: CallId("c3_0".to_string()),
                outcome: GateOutcome::Invalid {
                    error: "cancelled".to_string(),
                },
            }],
        }
    );
}

#[tokio::test(start_paused = true)]
async fn diagnostics_lines() {
    let diag = Arc::new(DiagLog::new());
    let mut ctx = gate_ctx("t", case1_info());
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    ctx.extensions = Arc::new(vec![ExtSlot {
        name: "e1".to_string(),
        ext: e1,
        timeout_ms: 30000,
    }]);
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
    assert_eq!(
        diag.lines(),
        vec![
            "effect start gate epoch=3 calls=1".to_string(),
            "hook e1 before_tool ok in 0 ms".to_string(),
            "effect done gate epoch=3 calls=1 -> Gated in 0 ms".to_string(),
        ]
    );
}

#[tokio::test]
async fn env_error_text() {
    let values = [
        EnvError::OutsideRoot {
            path: "p".to_string(),
        },
        EnvError::ReadOnly {
            path: "p".to_string(),
        },
        EnvError::NotFound {
            path: "p".to_string(),
        },
        EnvError::Unavailable {
            message: "m".to_string(),
        },
        EnvError::Spawn {
            message: "m".to_string(),
        },
        EnvError::Io {
            message: "m".to_string(),
        },
    ];
    let texts: Vec<String> = values.iter().map(|v| v.to_string()).collect();
    assert_eq!(
        texts,
        vec![
            "path is outside the allowed roots: p".to_string(),
            "path is in a read-only root: p".to_string(),
            "path not found: p".to_string(),
            "the environment is unavailable: m".to_string(),
            "could not start a process: m".to_string(),
            "i/o error: m".to_string(),
        ]
    );
}
