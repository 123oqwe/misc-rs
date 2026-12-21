//! `wire.rs` 的对外命令和更新：`Command` 到 `Input` 的转换，`Update`、`Progress` 的 `--json` 序列化与反序列化。

use agent_kernel::{
    Block, CallDecision, CallId, CancelMode, Command, Decision, Event, InboundDraft, Input, Json,
    Labels, Limits, Origin, Progress, ResumeCause, Status, Update,
};
use serde_json::json;

fn inbound(text: &str) -> InboundDraft {
    InboundDraft {
        origin: Origin::User,
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        labels: Labels::new(),
    }
}

fn roundtrip<T>(value: &T) -> T
where
    T: serde::Serialize + serde::de::DeserializeOwned + PartialEq + std::fmt::Debug,
{
    let text = serde_json::to_string(value).expect("serialize to JSON");
    serde_json::from_str(&text).expect("deserialize from JSON")
}

#[test]
fn command_send_branches_convert_to_input_send() {
    let without_id = Command::Send {
        inbound: inbound("hi"),
        request_id: None,
    };
    assert_eq!(
        Input::from(without_id.clone()),
        Input::Send {
            inbound: inbound("hi"),
            request_id: None,
        },
        "command_send_branches_convert_to_input_send: request_id None"
    );
    assert_eq!(
        serde_json::to_value(&without_id).expect("serialize Send without request_id"),
        json!({"type":"Send","inbound":{"origin":{"type":"User"},"content":[{"type":"Text","text":"hi"}],"labels":[]}}),
        "command_send_branches_convert_to_input_send: request_id None omits the field"
    );

    let with_id = Command::Send {
        inbound: inbound("hi"),
        request_id: Some("r-1".to_string()),
    };
    assert_eq!(
        Input::from(with_id.clone()),
        Input::Send {
            inbound: inbound("hi"),
            request_id: Some("r-1".to_string()),
        },
        "command_send_branches_convert_to_input_send: request_id Some"
    );
    assert_eq!(
        serde_json::to_value(&with_id).expect("serialize Send with request_id"),
        json!({"type":"Send","inbound":{"origin":{"type":"User"},"content":[{"type":"Text","text":"hi"}],"labels":[]},"request_id":"r-1"}),
        "command_send_branches_convert_to_input_send: request_id present"
    );
    assert_eq!(
        roundtrip(&with_id),
        with_id,
        "command_send_branches_convert_to_input_send: roundtrip"
    );
}

#[test]
fn command_resume_branches_convert_to_input_resume() {
    let causes = vec![
        ResumeCause::Continue,
        ResumeCause::Approval {
            of: 7,
            decisions: vec![CallDecision {
                call: CallId("c6_0".to_string()),
                decision: Decision::Approve { edited_args: None },
            }],
        },
        ResumeCause::Budget {
            limits: Limits {
                max_steps: Some(4),
                max_cost_micros: Some(250_000),
            },
        },
    ];
    for cause in causes {
        let command = Command::Resume {
            cause: cause.clone(),
        };
        assert_eq!(
            Input::from(command.clone()),
            Input::Resume {
                cause: cause.clone()
            },
            "command_resume_branches_convert_to_input_resume: {cause:?}"
        );
        let value = serde_json::to_value(&command).expect("serialize Resume");
        assert_eq!(
            value["type"], "Resume",
            "command_resume_branches_convert_to_input_resume: tag for {cause:?}"
        );
        assert_eq!(
            value["cause"]["type"],
            serde_json::to_value(&cause).expect("serialize cause")["type"],
            "command_resume_branches_convert_to_input_resume: cause tag for {cause:?}"
        );
        assert_eq!(
            roundtrip(&command),
            command,
            "command_resume_branches_convert_to_input_resume: roundtrip for {cause:?}"
        );
    }
}

#[test]
fn command_cancel_branches_convert_to_input_cancel() {
    for mode in [CancelMode::Graceful, CancelMode::Now, CancelMode::End] {
        let command = Command::Cancel { mode };
        assert_eq!(
            Input::from(command.clone()),
            Input::Cancel { mode },
            "command_cancel_branches_convert_to_input_cancel: {mode:?}"
        );
        assert_eq!(
            serde_json::to_value(&command).expect("serialize Cancel"),
            json!({"type":"Cancel","mode":mode}),
            "command_cancel_branches_convert_to_input_cancel: JSON for {mode:?}"
        );
        assert_eq!(
            roundtrip(&command),
            command,
            "command_cancel_branches_convert_to_input_cancel: roundtrip for {mode:?}"
        );
    }
}

#[test]
fn update_progress_json_roundtrip() {
    let cases = vec![
        (
            Progress::ModelDelta {
                text: "think".to_string(),
                thinking: true,
            },
            json!({"type":"Progress","progress":{"type":"ModelDelta","text":"think","thinking":true}}),
        ),
        (
            Progress::ToolOutput {
                call: CallId("c2_0".to_string()),
                text: "out".to_string(),
            },
            json!({"type":"Progress","progress":{"type":"ToolOutput","call":"c2_0","text":"out"}}),
        ),
        (
            Progress::Warning {
                message: "careful".to_string(),
            },
            json!({"type":"Progress","progress":{"type":"Warning","message":"careful"}}),
        ),
        (
            Progress::Custom {
                owner: "ext".to_string(),
                kind: "tick".to_string(),
                data: json!({"n":2}),
            },
            json!({"type":"Progress","progress":{"type":"Custom","owner":"ext","kind":"tick","data":{"n":2}}}),
        ),
    ];
    for (progress, want) in cases {
        let update = Update::Progress { progress };
        assert_eq!(
            serde_json::to_value(&update).expect("serialize Progress update"),
            want,
            "update_progress_json_roundtrip: {want}"
        );
        assert_eq!(
            roundtrip(&update),
            update,
            "update_progress_json_roundtrip: roundtrip {want}"
        );
    }
}

fn event() -> Event {
    serde_json::from_value(json!({
        "v": 1,
        "seq": 2,
        "at_ms": 1700000000001u64,
        "body": {
            "type": "Inbound",
            "origin": {"type": "User"},
            "content": [{"type": "Text", "text": "u"}],
            "labels": []
        }
    }))
    .expect("parse event")
}

#[test]
fn update_event_settled_lagged_json_roundtrip() {
    let event_update = Update::Event { event: event() };
    let event_value = serde_json::to_value(&event_update).expect("serialize Event update");
    assert_eq!(
        event_value["type"], "Event",
        "update_event_settled_lagged_json_roundtrip: Event tag"
    );
    assert_eq!(
        event_value["event"]["body"]["type"], "Inbound",
        "update_event_settled_lagged_json_roundtrip: event body"
    );
    assert_eq!(
        roundtrip(&event_update),
        event_update,
        "update_event_settled_lagged_json_roundtrip: Event roundtrip"
    );

    let settled = Update::Settled {
        status: Status::Idle,
    };
    assert_eq!(
        serde_json::to_value(&settled).expect("serialize Settled"),
        json!({"type":"Settled","status":{"type":"Idle"}}),
        "update_event_settled_lagged_json_roundtrip: Settled JSON"
    );
    assert_eq!(
        roundtrip(&settled),
        settled,
        "update_event_settled_lagged_json_roundtrip: Settled roundtrip"
    );

    let lagged = Update::Lagged { resume_from: 9 };
    assert_eq!(
        serde_json::to_value(&lagged).expect("serialize Lagged"),
        json!({"type":"Lagged","resume_from":9}),
        "update_event_settled_lagged_json_roundtrip: Lagged JSON"
    );
    assert_eq!(
        roundtrip(&lagged),
        lagged,
        "update_event_settled_lagged_json_roundtrip: Lagged roundtrip"
    );

    let custom: Json = json!({"nested":{"k":[1,2]}});
    assert_eq!(
        serde_json::from_value::<Progress>(
            json!({"type":"Custom","owner":"o","kind":"k","data":custom})
        )
        .expect("parse Custom progress"),
        Progress::Custom {
            owner: "o".to_string(),
            kind: "k".to_string(),
            data: custom,
        },
        "update_event_settled_lagged_json_roundtrip: Custom data"
    );
}
