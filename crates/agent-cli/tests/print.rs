use agent_cli::print::{approval_prompt, human, json_line, list_table, sessions, HumanPrinter};
use agent_runtime::{
    Block, BudgetKind, CallId, Event, EventBody, FailClass, InterruptCause, Layer, Limits, Names,
    Origin, Progress, ResultStatus, SessionId, SessionMeta, Source, Status, StopCause, StopReason,
    SuspendReason, Table, Update, Usage,
};
use serde_json::json;

fn call(id: &str) -> CallId {
    CallId(id.to_string())
}

fn event(seq: u64, body: EventBody) -> Update {
    Update::Event {
        event: Event {
            v: 1,
            seq,
            at_ms: 1000,
            body,
        },
    }
}

fn meta(id: &str, started_at_ms: u64, root: &str) -> SessionMeta {
    let event = Event {
        v: 1,
        seq: 1,
        at_ms: started_at_ms,
        body: EventBody::SessionStarted {
            session: SessionId(id.into()),
            root: root.into(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Default::default(),
        },
    };
    SessionMeta::from_first_event(&event).unwrap()
}

#[test]
fn json_settled_idle() {
    let update = Update::Settled {
        status: Status::Idle,
    };
    assert_eq!(
        json_line(&update),
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Idle\"}}"
    );
}

#[test]
fn json_settled_failed() {
    let update = Update::Settled {
        status: Status::Interrupted {
            cause: StopCause::Failed {
                class: FailClass::Auth,
            },
            of: 7,
        },
    };
    assert_eq!(
        json_line(&update),
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Interrupted\",\"cause\":{\"type\":\"Failed\",\"class\":\"Auth\"},\"of\":7}}"
    );
}

#[test]
fn json_event_and_progress() {
    let inbound = Update::Event {
        event: Event {
            v: 1,
            seq: 2,
            at_ms: 1000,
            body: EventBody::Inbound {
                origin: Origin::User,
                content: vec![Block::Text {
                    text: "a\nb".into(),
                }],
                labels: Default::default(),
                request_id: None,
            },
        },
    };
    assert_eq!(
        json_line(&inbound),
        "{\"v\":1,\"type\":\"Event\",\"event\":{\"v\":1,\"seq\":2,\"at_ms\":1000,\"body\":{\"type\":\"Inbound\",\"origin\":{\"type\":\"User\"},\"content\":[{\"type\":\"Text\",\"text\":\"a\\nb\"}],\"labels\":[]}}}"
    );
    let delta = Update::Progress {
        progress: Progress::ModelDelta {
            text: "He".into(),
            thinking: false,
        },
    };
    assert_eq!(
        json_line(&delta),
        "{\"v\":1,\"type\":\"Progress\",\"progress\":{\"type\":\"ModelDelta\",\"text\":\"He\",\"thinking\":false}}"
    );
}

#[test]
fn human_delta() {
    let cases = [
        (
            Progress::ModelDelta {
                text: "Hello\n".into(),
                thinking: false,
            },
            Some("Hello\n".to_string()),
        ),
        (
            Progress::ModelDelta {
                text: "x".into(),
                thinking: true,
            },
            None,
        ),
        (
            Progress::ModelDelta {
                text: String::new(),
                thinking: false,
            },
            None,
        ),
        (
            Progress::ModelDelta {
                text: "a\u{1b}[31mb\tc".into(),
                thinking: false,
            },
            Some("a\\u{1b}[31mb\tc".to_string()),
        ),
    ];
    for (progress, expected) in cases {
        assert_eq!(human(&Update::Progress { progress }), expected);
    }
}

#[test]
fn human_assistant_message() {
    let with_call = event(
        4,
        EventBody::AssistantMessage {
            content: vec![
                Block::Text { text: "ok".into() },
                Block::ToolCall {
                    id: call("c5_0"),
                    name: "write".into(),
                    args: json!({"path": "a.txt", "content": "hi"}),
                    raw: None,
                },
            ],
            stop: StopReason::ToolUse,
            model: "m".into(),
            upto: 4,
            labels: Default::default(),
        },
    );
    assert_eq!(
        human(&with_call),
        Some("\n[tool c5_0] write {\"content\":\"hi\",\"path\":\"a.txt\"}\n".to_string())
    );
    let text_only = event(
        4,
        EventBody::AssistantMessage {
            content: vec![Block::Text { text: "ok".into() }],
            stop: StopReason::EndTurn,
            model: "m".into(),
            upto: 4,
            labels: Default::default(),
        },
    );
    assert_eq!(human(&text_only), Some("\n".to_string()));
    let empty = event(
        4,
        EventBody::AssistantMessage {
            content: Vec::new(),
            stop: StopReason::EndTurn,
            model: "m".into(),
            upto: 4,
            labels: Default::default(),
        },
    );
    assert_eq!(human(&empty), None);
}

#[test]
fn human_tool_result() {
    let cases = [
        (
            ResultStatus::Ok,
            vec![Block::Text {
                text: "done".into(),
            }],
            Some("[result c5_0] ok\n"),
        ),
        (
            ResultStatus::Error,
            vec![Block::Text {
                text: "no such file\nmore".into(),
            }],
            Some("[result c5_0] error: no such file\n"),
        ),
        (
            ResultStatus::Denied,
            Vec::new(),
            Some("[result c5_0] denied\n"),
        ),
        (
            ResultStatus::Skipped,
            vec![Block::Text {
                text: "skipped".into(),
            }],
            Some("[result c5_0] skipped: skipped\n"),
        ),
    ];
    for (status, content, expected) in cases {
        let update = event(
            5,
            EventBody::ToolResult {
                call: call("c5_0"),
                status,
                content,
                labels: Default::default(),
            },
        );
        assert_eq!(human(&update).as_deref(), expected);
    }
}

#[test]
fn human_tool_result_unknown() {
    let update = event(
        5,
        EventBody::ToolResult {
            call: call("c5_0"),
            status: ResultStatus::Unknown,
            content: vec![Block::Text {
                text: "lost\nmore".into(),
            }],
            labels: Default::default(),
        },
    );
    assert_eq!(
        human(&update).as_deref(),
        Some("[result c5_0] unknown: lost\n")
    );
}

#[test]
fn human_stops() {
    let cases = [
        (SuspendReason::Paused, Some("[paused]\n")),
        (
            SuspendReason::Budget {
                kind: BudgetKind::Steps,
            },
            Some("[stopped: step limit reached]\n"),
        ),
        (
            SuspendReason::Budget {
                kind: BudgetKind::Cost,
            },
            Some("[stopped: cost limit reached]\n"),
        ),
        (
            SuspendReason::Interrupted {
                cause: InterruptCause::Cancelled,
            },
            Some("[interrupted: cancelled]\n"),
        ),
        (
            SuspendReason::Interrupted {
                cause: InterruptCause::Crashed,
            },
            Some("[interrupted: the previous run crashed]\n"),
        ),
        (
            SuspendReason::Interrupted {
                cause: InterruptCause::Failed {
                    class: FailClass::Auth,
                    message: "401 invalid key".into(),
                },
            },
            Some("[error Auth] 401 invalid key\n"),
        ),
        (
            SuspendReason::Approval {
                asks: vec![agent_runtime::Ask {
                    call: call("c5_0"),
                    reason: "needs approval".into(),
                    summary: "write a.txt".into(),
                }],
            },
            None,
        ),
    ];
    for (reason, expected) in cases {
        let update = event(6, EventBody::Suspended { reason });
        assert_eq!(human(&update).as_deref(), expected);
    }
}

#[test]
fn human_others() {
    let ended = event(12, EventBody::Ended {});
    assert_eq!(human(&ended), Some("[session ended]\n".to_string()));
    let compacted = event(
        9,
        EventBody::Compacted {
            upto: 9,
            summary: Vec::new(),
            labels: Default::default(),
        },
    );
    assert_eq!(
        human(&compacted),
        Some("[context compacted up to seq 9]\n".to_string())
    );
    let warning = Update::Progress {
        progress: Progress::Warning {
            message: "slow".into(),
        },
    };
    assert_eq!(human(&warning), Some("[warning] slow\n".to_string()));
    let settled = Update::Settled {
        status: Status::Idle,
    };
    assert_eq!(human(&settled), None);
    let lagged = Update::Lagged { resume_from: 3 };
    assert_eq!(human(&lagged), None);
    let started = event(
        1,
        EventBody::SessionStarted {
            session: SessionId("s1".into()),
            root: "/w".into(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Default::default(),
        },
    );
    assert_eq!(human(&started), None);
    let usage = event(
        4,
        EventBody::Usage(Usage {
            model: "deepseek-flash".into(),
            served_by: "deepseek-flash".into(),
            input_tokens: 900,
            output_tokens: 40,
            cache_read: 0,
            cache_write: 0,
            context_used: 940,
            context_window: 1000000,
            cost_micros: 318,
            call: None,
        }),
    );
    assert_eq!(human(&usage), None);
    let tool_output = Update::Progress {
        progress: Progress::ToolOutput {
            call: call("c5_0"),
            text: "x".into(),
        },
    };
    assert_eq!(human(&tool_output), None);
}

#[test]
fn approval_prompt_text() {
    let text = approval_prompt(
        &call("c3_0"),
        "write",
        &json!({"path": "a.txt", "content": "hi"}),
        "write needs approval",
    );
    assert_eq!(
        text,
        "[approval] call c3_0 wants to run write\n  reason: write needs approval\n  args:\n    {\n      \"content\": \"hi\",\n      \"path\": \"a.txt\"\n    }\n"
    );
}

#[test]
fn list_table_lines() {
    let mut t: Table<u8> = Table::new();
    t.add(
        "a",
        1,
        Source::Code {
            package: "agent-std".into(),
        },
    )
    .unwrap();
    assert_eq!(list_table(&t), "a  code agent-std\n");

    let mut f: Table<u8> = Table::new();
    f.overlay(
        "m",
        1,
        Source::File {
            layer: Layer::Builtin,
            path: "builtin:models.toml".into(),
        },
    );
    f.overlay(
        "m",
        2,
        Source::File {
            layer: Layer::Global,
            path: "/g/models.toml".into(),
        },
    );
    f.overlay(
        "m",
        3,
        Source::File {
            layer: Layer::Project { trusted: false },
            path: "/p/.open-agent/skills/m/SKILL.md".into(),
        },
    );
    f.overlay(
        "x",
        4,
        Source::Process {
            server: "gh".into(),
        },
    );
    assert_eq!(
        list_table(&f),
        "m  global /g/models.toml  overrides: builtin:models.toml  ignored untrusted: untrusted project /p/.open-agent/skills/m/SKILL.md\nx  mcp server gh\n"
    );

    let e: Table<u8> = Table::new();
    assert_eq!(list_table(&e), "");
}

#[test]
fn sessions_lines() {
    let metas = [
        meta("s1", 0, "/w"),
        meta("b2", 1765366496123, "/x y"),
        meta("c3", 951782400000, "/a\nb"),
    ];
    assert_eq!(
        sessions(&metas),
        "s1  1970-01-01T00:00:00Z  /w\nb2  2025-12-10T11:34:56Z  /x y\nc3  2000-02-29T00:00:00Z  /a\\nb\n"
    );
    assert_eq!(sessions(&[]), "");
}

#[test]
fn sessions_year_end() {
    let metas = [meta("z9", 4102444799999, "/z")];
    assert_eq!(sessions(&metas), "z9  2099-12-31T23:59:59Z  /z\n");
}

#[test]
fn approval_prompt_escapes_control_characters() {
    let text = approval_prompt(
        &call("c3_0"),
        "write",
        &json!({"path": "a\u{7f}b\u{9b}c"}),
        "write needs approval",
    );
    assert!(
        text.chars().all(|c| c == '\n' || !c.is_control()),
        "control characters reached the approval prompt: {text:?}"
    );
    assert!(text.contains("a\\u{7f}b\\u{9b}c"), "{text:?}");
}

#[test]
fn approval_prompt_escapes_reason_name_call() {
    let text = approval_prompt(
        &call("c\u{1b}0\n"),
        "wri\tte",
        &json!({"path": "a.txt"}),
        "needs\napproval\u{1b}",
    );
    assert!(
        text.lines().all(|line| !line.chars().any(char::is_control)),
        "control characters reached the approval prompt: {text:?}"
    );
    assert_eq!(
        text,
        "[approval] call c\\u{1b}0\\n wants to run wri\\tte\n  reason: needs\\napproval\\u{1b}\n  args:\n    {\n      \"path\": \"a.txt\"\n    }\n"
    );
}

#[test]
fn tool_result_error_first_line_escaped() {
    let update = event(
        5,
        EventBody::ToolResult {
            call: call("c5_0"),
            status: ResultStatus::Error,
            content: vec![Block::Text {
                text: "\u{1b}[31mboom\tthere\nmore".into(),
            }],
            labels: Default::default(),
        },
    );
    let text = human(&update).expect("a result line");
    assert!(
        text.chars().all(|c| c == '\n' || !c.is_control()),
        "control characters reached the result line: {text:?}"
    );
    assert_eq!(text, "[result c5_0] error: \\u{1b}[31mboom\\tthere\n");
}

#[test]
fn failed_and_warning_escaped() {
    let failed = event(
        6,
        EventBody::Suspended {
            reason: SuspendReason::Interrupted {
                cause: InterruptCause::Failed {
                    class: FailClass::Auth,
                    message: "invalid\u{1b}[31m key".into(),
                },
            },
        },
    );
    assert_eq!(
        human(&failed).as_deref(),
        Some("[error Auth] invalid\\u{1b}[31m key\n")
    );
    let warning = Update::Progress {
        progress: Progress::Warning {
            message: "slow\u{1b}[1m".into(),
        },
    };
    assert_eq!(
        human(&warning).as_deref(),
        Some("[warning] slow\\u{1b}[1m\n")
    );
}

#[test]
fn list_table_escaped() {
    let mut t: Table<u8> = Table::new();
    t.add(
        "a\nb",
        1,
        Source::File {
            layer: Layer::Builtin,
            path: "x\u{1b}y".into(),
        },
    )
    .unwrap();
    assert_eq!(list_table(&t), "a\\nb  x\\u{1b}y\n");
}

#[test]
fn approval_prompt_plain_arguments_unchanged() {
    let text = approval_prompt(
        &call("c3_0"),
        "write",
        &json!({"path": "目录\\文件", "text": "你好"}),
        "write needs approval",
    );
    assert_eq!(
        text,
        "[approval] call c3_0 wants to run write\n  reason: write needs approval\n  args:\n    {\n      \"path\": \"目录\\\\文件\",\n      \"text\": \"你好\"\n    }\n"
    );
}

fn delta(text: &str) -> Update {
    Update::Progress {
        progress: Progress::ModelDelta {
            text: text.to_string(),
            thinking: false,
        },
    }
}

fn assistant_text(text: &str) -> Update {
    event(
        4,
        EventBody::AssistantMessage {
            content: vec![Block::Text {
                text: text.to_string(),
            }],
            stop: StopReason::EndTurn,
            model: "m".to_string(),
            upto: 4,
            labels: Default::default(),
        },
    )
}

fn printed(printer: &mut HumanPrinter, updates: &[Update]) -> String {
    let mut screen = String::new();
    for update in updates {
        if let Some(text) = printer.print(update) {
            screen.push_str(&text);
        }
    }
    screen
}

#[test]
fn no_deltas_prints_whole_message() {
    let mut printer = HumanPrinter::new();
    let screen = printed(&mut printer, &[assistant_text("The answer is 42.")]);
    assert_eq!(screen.trim_end(), "The answer is 42.");
    assert_eq!(screen.matches("The answer is 42.").count(), 1, "{screen:?}");
}

#[test]
fn burst_of_deltas_then_message() {
    let mut printer = HumanPrinter::new();
    let mut updates: Vec<Update> =
        vec![delta("The "), delta("answer "), delta("is "), delta("42.")];
    updates.extend((0..196).map(|_| delta("")));
    updates.push(assistant_text("The answer is 42."));
    let screen = printed(&mut printer, &updates);
    assert!(screen.contains("The answer is 42."), "{screen:?}");
    assert_eq!(screen.matches("The answer is 42.").count(), 1, "{screen:?}");
}

#[test]
fn lagged_deltas_prints_the_rest() {
    let mut printer = HumanPrinter::new();
    let screen = printed(
        &mut printer,
        &[
            delta("The "),
            delta("answer "),
            Update::Lagged { resume_from: 3 },
            assistant_text("The answer is 42."),
        ],
    );
    assert_eq!(screen.trim_end(), "The answer is 42.");
    assert_eq!(screen.matches("The answer is 42.").count(), 1, "{screen:?}");
}

#[test]
fn mismatched_prefix_prints_all_again() {
    let mut printer = HumanPrinter::new();
    let screen = printed(
        &mut printer,
        &[delta("Xhe answer"), assistant_text("The answer is 42.")],
    );
    assert!(
        screen.contains("\n[full text]\nThe answer is 42."),
        "{screen:?}"
    );
    let without_marker = screen.replace("[full text]\n", "");
    assert!(without_marker.contains("The answer is 42."), "{screen:?}");
    assert_eq!(
        without_marker.matches("The answer is 42.").count(),
        1,
        "{screen:?}"
    );
}

#[test]
fn approval_prompt_escapes_bidi() {
    let text = approval_prompt(
        &call("c3_0"),
        "write",
        &json!({"path": "a\u{202e}b\u{2066}c"}),
        "write needs approval",
    );
    assert!(
        !text.contains('\u{202e}'),
        "bidi control reached the prompt: {text:?}"
    );
    assert!(
        !text.contains('\u{2066}'),
        "bidi control reached the prompt: {text:?}"
    );
    assert!(text.contains("\\u{202e}"), "{text:?}");
    assert!(text.contains("\\u{2066}"), "{text:?}");
}

#[test]
fn emoji_zwj_is_kept() {
    let emoji = "👨\u{200d}👩\u{200d}👧";
    let text = approval_prompt(
        &call("c3_0"),
        "write",
        &json!({"path": emoji}),
        "write needs approval",
    );
    assert!(
        text.contains(emoji),
        "the emoji should be kept as is: {text:?}"
    );
    assert!(!text.contains("\\u{200d}"), "{text:?}");
}

#[test]
fn settled_clears_shown_prefix() {
    let mut printer = HumanPrinter::new();
    let screen = printed(
        &mut printer,
        &[
            delta("par"),
            Update::Settled {
                status: Status::Idle,
            },
            delta("hello"),
            assistant_text("hello"),
        ],
    );
    assert_eq!(screen.matches("hello").count(), 1, "{screen:?}");
    assert!(!screen.contains("[full text]"), "{screen:?}");
}
