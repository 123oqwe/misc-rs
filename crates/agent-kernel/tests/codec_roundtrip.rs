//! 序列化往返（S1–S6）：11 种事件各一条往返；不认识的事件、不认识的块各一条原样保留。

use agent_kernel::{
    Ask, BlobRef, Block, BudgetKind, CallDecision, CallId, Decision, Event, EventBody, FailClass,
    GoneReason, Grant, GrantBy, InterruptCause, Json, Labels, Limits, Names, Origin, ResultStatus,
    ResumeCause, SessionId, StopReason, SuspendReason, Usage, LOG_VERSION,
};
use serde_json::json;

type TestResult = Result<(), serde_json::Error>;

/// 包成信封，写成 JSON 再读回来，必须和原来一样。
fn roundtrip(seq: u64, body: EventBody) -> TestResult {
    let event = Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_700_000_000_000,
        body,
    };
    let text = serde_json::to_string(&event)?;
    let back: Event = serde_json::from_str(&text)?;
    assert_eq!(back, event);
    Ok(())
}

fn labels(items: &[&str]) -> Labels {
    items.iter().map(|item| String::from(*item)).collect()
}

fn call(id: &str) -> CallId {
    CallId(String::from(id))
}

fn usage(call: Option<CallId>) -> Usage {
    Usage {
        model: String::from("deepseek-flash"),
        served_by: String::from("deepseek-flash"),
        input_tokens: 120,
        output_tokens: 45,
        cache_read: 300,
        cache_write: 0,
        context_used: 465,
        context_window: 128_000,
        cost_micros: 37,
        call,
    }
}

#[test]
fn session_started_roundtrip() -> TestResult {
    roundtrip(
        1,
        EventBody::SessionStarted {
            session: SessionId(String::from("s_01")),
            root: String::from("/work/project"),
            names: Names {
                model: String::from("deepseek-flash"),
                effort: Some(String::from("medium")),
                env: String::from("local"),
                compactor: String::from("summary"),
                tools: vec![String::from("read"), String::from("bash")],
                extensions: vec![String::from("permissions")],
                profile: String::from("default"),
                role: None,
            },
            limits: Limits {
                max_steps: Some(50),
                max_cost_micros: None,
            },
            labels: labels(&["project:demo"]),
        },
    )
}

#[test]
fn inbound_roundtrip() -> TestResult {
    roundtrip(
        2,
        EventBody::Inbound {
            origin: Origin::User,
            content: vec![
                Block::Text {
                    text: String::from("读一下 README"),
                },
                Block::Image {
                    blob: BlobRef {
                        hash: String::from(
                            "0000000000000000000000000000000000000000000000000000000000000000",
                        ),
                        len: 2048,
                        media_type: String::from("image/png"),
                    },
                },
            ],
            labels: Labels::new(),
            request_id: Some(String::from("r-1")),
        },
    )
}

#[test]
fn assistant_message_roundtrip() -> TestResult {
    roundtrip(
        3,
        EventBody::AssistantMessage {
            content: vec![
                Block::Thinking {
                    text: String::from("先读文件"),
                    sig: None,
                    provider: String::from("deepseek-flash"),
                },
                Block::ToolCall {
                    id: call("c3_0"),
                    name: String::from("read"),
                    args: json!({"path": "README.md"}),
                    raw: None,
                },
                Block::ToolCall {
                    id: call("c3_1"),
                    name: String::from("write"),
                    args: Json::Null,
                    raw: Some(String::from("{\"path\": \"a.txt\", \"content\": \"unfinis")),
                },
                Block::Opaque {
                    provider: String::from("anthropic"),
                    data: json!({"kind": "redacted_thinking", "data": "abc"}),
                },
            ],
            stop: StopReason::ToolUse,
            model: String::from("deepseek-flash"),
            upto: 2,
            labels: Labels::new(),
        },
    )
}

#[test]
fn tool_started_roundtrip() -> TestResult {
    roundtrip(
        4,
        EventBody::ToolStarted {
            call: call("c3_0"),
            grant: Grant {
                by: GrantBy::Approval,
                reason: String::from("approved"),
            },
        },
    )
}

#[test]
fn tool_result_roundtrip() -> TestResult {
    roundtrip(
        5,
        EventBody::ToolResult {
            call: call("c3_0"),
            status: ResultStatus::Ok,
            content: vec![
                Block::Text {
                    text: String::from("# README"),
                },
                Block::Ref {
                    blob: BlobRef {
                        hash: String::from(
                            "1111111111111111111111111111111111111111111111111111111111111111",
                        ),
                        len: 90_000,
                        media_type: String::from("text/plain"),
                    },
                    preview: Some(String::from("# READ")),
                },
                Block::Gone {
                    reason: GoneReason::NotKept,
                },
            ],
            labels: labels(&["source:file"]),
        },
    )
}

#[test]
fn suspended_roundtrip() -> TestResult {
    roundtrip(
        6,
        EventBody::Suspended {
            reason: SuspendReason::Approval {
                asks: vec![Ask {
                    call: call("c3_1"),
                    reason: String::from("writes outside allow list"),
                    summary: String::from("write a.txt"),
                }],
            },
        },
    )?;
    roundtrip(
        7,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Failed {
                    class: FailClass::Overloaded,
                    message: String::from("529"),
                },
            },
        },
    )?;
    roundtrip(
        8,
        EventBody::Suspended {
            reason: SuspendReason::Budget {
                kind: BudgetKind::Steps,
            },
        },
    )?;
    roundtrip(
        9,
        EventBody::Suspended {
            reason: SuspendReason::Paused,
        },
    )
}

#[test]
fn resumed_roundtrip() -> TestResult {
    roundtrip(
        10,
        EventBody::Resumed {
            cause: ResumeCause::Approval {
                of: 6,
                decisions: vec![
                    CallDecision {
                        call: call("c3_1"),
                        decision: Decision::Approve {
                            edited_args: Some(json!({"path": "b.txt"})),
                        },
                    },
                    CallDecision {
                        call: call("c3_2"),
                        decision: Decision::Reject { note: None },
                    },
                ],
            },
        },
    )?;
    roundtrip(
        11,
        EventBody::Resumed {
            cause: ResumeCause::Budget {
                limits: Limits {
                    max_steps: Some(80),
                    max_cost_micros: Some(2_000_000),
                },
            },
        },
    )?;
    roundtrip(
        12,
        EventBody::Resumed {
            cause: ResumeCause::Continue,
        },
    )
}

#[test]
fn compacted_roundtrip() -> TestResult {
    roundtrip(
        13,
        EventBody::Compacted {
            upto: 9,
            summary: vec![Block::Text {
                text: String::from("之前读了 README，写了 b.txt"),
            }],
            labels: Labels::new(),
        },
    )
}

#[test]
fn usage_roundtrip() -> TestResult {
    roundtrip(14, EventBody::Usage(usage(None)))?;
    roundtrip(15, EventBody::Usage(usage(Some(call("c3_0")))))
}

#[test]
fn custom_roundtrip() -> TestResult {
    roundtrip(
        16,
        EventBody::Custom {
            owner: String::from("runtime"),
            kind: String::from("assembly"),
            data: json!({"system": "blob:abc", "tools": ["read", "bash"]}),
        },
    )
}

#[test]
fn ended_roundtrip() -> TestResult {
    roundtrip(17, EventBody::Ended {})
}

#[test]
fn malformed_known_or_untyped_events_are_rejected() {
    for value in [json!({"text": "x"}), json!({"type": 7})] {
        let error = serde_json::from_value::<Block>(value)
            .expect_err("a block without a string type must be rejected");
        assert!(
            error.to_string().contains("missing field `type`"),
            "unexpected block error: {error}"
        );
    }
    for value in [json!({"x": 1}), json!({"type": 7})] {
        let error = serde_json::from_value::<EventBody>(value)
            .expect_err("an event body without a string type must be rejected");
        assert!(
            error.to_string().contains("missing field `type`"),
            "unexpected event error: {error}"
        );
    }
    for value in [json!({"type": "Text"}), json!({"type": "Text", "text": 5})] {
        assert!(
            serde_json::from_value::<Block>(value.clone()).is_err(),
            "malformed known block must fail: {value}"
        );
    }
    let value = json!({"type": "ToolResult", "call": "c1"});
    assert!(
        serde_json::from_value::<EventBody>(value.clone()).is_err(),
        "malformed known event must fail: {value}"
    );
}

#[test]
fn unknown_event_kept_as_is() -> TestResult {
    let original = json!({
        "v": 1,
        "seq": 18,
        "at_ms": 1_700_000_000_000_u64,
        "body": {"type": "FromTheFuture", "x": [1, 2, 3], "nested": {"type": "Text"}}
    });
    let event: Event = serde_json::from_value(original.clone())?;
    assert!(matches!(event.body, EventBody::Unknown(_)));
    assert_eq!(serde_json::to_value(&event)?, original);
    Ok(())
}

#[test]
fn unknown_block_kept_as_is() -> TestResult {
    let original = json!({
        "v": 1,
        "seq": 19,
        "at_ms": 1_700_000_000_000_u64,
        "body": {
            "type": "Inbound",
            "origin": {"type": "User"},
            "content": [
                {"type": "Text", "text": "看这个视频"},
                {"type": "Video", "blob": {"hash": "abc", "len": 1, "media_type": "video/mp4"}}
            ],
            "labels": []
        }
    });
    let event: Event = serde_json::from_value(original.clone())?;
    let EventBody::Inbound { content, .. } = &event.body else {
        panic!("expected Inbound, got {:?}", event.body);
    };
    assert!(matches!(content.get(1), Some(Block::Unknown(_))));
    assert_eq!(serde_json::to_value(&event)?, original);
    Ok(())
}

