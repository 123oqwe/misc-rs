mod common;

use agent_kernel::{
    decide, Block, BudgetKind, Compaction, Effect, Event, EventBody, Input, Labels, Step,
    SuspendReason, Usage,
};
use common::Mode;
use serde_json::json;

#[test]
fn prepared() {
    common::run_decide_vectors("t02_prepared.json");
}

#[test]
fn prepare_failed() {
    common::run_decide_vectors("t02b_prepare_failed.json");
}

/// 照 `t02_prepared.json` 里 `Model：T2.usage > T2.compacted > T2.call_model` 那条向量的 `given` 写死的 5 条事件。
fn past_cost_given() -> Vec<Event> {
    let values = [
        json!({"v": 1, "seq": 1, "at_ms": 1700000000000_u64, "body": {
            "type": "SessionStarted",
            "session": "s1",
            "root": "/work",
            "names": {"model": "m", "env": "local", "compactor": "summary",
                      "tools": ["read", "edit"], "extensions": [], "profile": "default"},
            "limits": {"max_steps": 2, "max_cost_micros": 60},
            "labels": []
        }}),
        json!({"v": 1, "seq": 2, "at_ms": 1700000000001_u64, "body": {
            "type": "Inbound",
            "origin": {"type": "User"},
            "content": [{"type": "Text", "text": "u"}],
            "labels": []
        }}),
        json!({"v": 1, "seq": 3, "at_ms": 1700000000003_u64, "body": {
            "type": "AssistantMessage",
            "content": [{"type": "Text", "text": "a"}],
            "stop": "EndTurn",
            "model": "m",
            "upto": 2,
            "labels": []
        }}),
        json!({"v": 1, "seq": 4, "at_ms": 1700000000003_u64, "body": {
            "type": "Usage",
            "model": "m",
            "served_by": "m",
            "input_tokens": 10,
            "output_tokens": 5,
            "cache_read": 0,
            "cache_write": 0,
            "context_used": 15,
            "context_window": 1000,
            "cost_micros": 35
        }}),
        json!({"v": 1, "seq": 5, "at_ms": 1700000000004_u64, "body": {
            "type": "Inbound",
            "origin": {"type": "User"},
            "content": [{"type": "Text", "text": "u"}],
            "labels": []
        }}),
    ];
    values
        .iter()
        .enumerate()
        .map(|(i, value)| {
            common::read_event(Mode::Read, &format!("given[{i}]"), value)
                .unwrap_or_else(|err| panic!("{err}"))
        })
        .collect()
}

/// 一条带压缩和用量的 `Prepared`，压缩花的钱是 `cost_micros`。
fn prepared_input(cost_micros: u64) -> Input {
    Input::Prepared {
        epoch: 1,
        force: false,
        injected: Vec::new(),
        compaction: Some(Compaction {
            upto: 3,
            summary: vec![Block::Text {
                text: "sum".to_string(),
            }],
            labels: Labels::new(),
        }),
        usage: Some(Usage {
            model: "m".to_string(),
            served_by: "m".to_string(),
            input_tokens: 10,
            output_tokens: 5,
            cache_read: 0,
            cache_write: 0,
            context_used: 15,
            context_window: 1000,
            cost_micros,
            call: None,
        }),
    }
}

#[test]
fn compaction_cost_reaching_the_limit_stops() {
    let state = common::fold(&past_cost_given());

    for cost in [30, 25] {
        match decide(&state, prepared_input(cost), 1_700_000_000_010) {
            Step::Accepted { events, effects } => {
                assert_eq!(events.len(), 3, "cost {cost}: Usage, Compacted, Suspended");
                match &events[0].body {
                    EventBody::Usage(usage) => assert_eq!(usage.cost_micros, cost),
                    other => panic!("cost {cost}: expected Usage, got {other:?}"),
                }
                assert!(
                    matches!(&events[1].body, EventBody::Compacted { upto: 3, .. }),
                    "cost {cost}: expected Compacted, got {:?}",
                    events[1].body
                );
                assert!(
                    matches!(
                        &events[2].body,
                        EventBody::Suspended {
                            reason: SuspendReason::Budget {
                                kind: BudgetKind::Cost
                            }
                        }
                    ),
                    "cost {cost}: expected Suspended{{Budget{{Cost}}}}, got {:?}",
                    events[2].body
                );
                assert!(effects.is_empty(), "cost {cost}: no CallModel");
            }
            other => panic!("cost {cost}: expected Accepted, got {other:?}"),
        }
    }

    match decide(&state, prepared_input(20), 1_700_000_000_010) {
        Step::Accepted { events, effects } => {
            assert_eq!(events.len(), 2, "cost 20: Usage, Compacted");
            match &events[0].body {
                EventBody::Usage(usage) => assert_eq!(usage.cost_micros, 20),
                other => panic!("cost 20: expected Usage, got {other:?}"),
            }
            assert!(
                matches!(&events[1].body, EventBody::Compacted { upto: 3, .. }),
                "cost 20: expected Compacted, got {:?}",
                events[1].body
            );
            assert_eq!(
                effects,
                vec![Effect::CallModel { epoch: 1, upto: 7 }],
                "cost 20: one CallModel"
            );
        }
        other => panic!("cost 20: expected Accepted, got {other:?}"),
    }
}
