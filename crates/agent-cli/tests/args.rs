use std::path::PathBuf;

use agent_cli::args::{cost_micros, parse, version_text, Args, ArgsError, Parsed, Sub};

fn argv(items: &[&str]) -> Vec<String> {
    items.iter().map(|item| item.to_string()).collect()
}

fn err_message(items: &[&str]) -> String {
    match parse(&argv(items)) {
        Err(ArgsError { message }) => message,
        other => panic!("expected error, got {other:?}"),
    }
}

#[test]
fn cost_ok() {
    let cases = [
        ("2.5", 2500000u64),
        ("3", 3000000),
        ("0.000001", 1),
        ("007.10", 7100000),
        ("0", 0),
        ("18446744073709.551615", 18446744073709551615),
    ];
    for (text, want) in cases {
        assert_eq!(cost_micros(text), Ok(want), "input {text:?}");
    }
}

#[test]
fn cost_too_many_decimals() {
    assert_eq!(
        cost_micros("1.0000001"),
        Err(ArgsError {
            message:
                "openagent: --max-cost has more than 6 decimal places: 1.0000001 (see 'openagent --help')"
                    .to_string(),
        })
    );
}

#[test]
fn cost_not_decimal() {
    for text in ["abc", "-1", "1e3", ".5", "2.", "", " 1"] {
        assert_eq!(
            cost_micros(text),
            Err(ArgsError {
                message: format!(
                    "openagent: --max-cost must be a decimal number such as 2.5: {text} (see 'openagent --help')"
                ),
            }),
            "input {text:?}"
        );
    }
}

#[test]
fn cost_overflow() {
    for text in ["18446744073709.551616", "99999999999999999999"] {
        assert_eq!(
            cost_micros(text),
            Err(ArgsError {
                message: format!(
                    "openagent: --max-cost is too large: {text} (see 'openagent --help')"
                ),
            }),
            "input {text:?}"
        );
    }
}

#[test]
fn conversation_flag_before_subcommand() {
    let cases: [(&[&str], &str); 4] = [
        (
            &["--json", "doctor"],
            "openagent: --json cannot be used with the doctor command (see 'openagent --help')",
        ),
        (
            &["-p", "x", "doctor"],
            "openagent: -p cannot be used with the doctor command (see 'openagent --help')",
        ),
        (
            &["--session-dir", "d", "list", "models"],
            "openagent: --session-dir cannot be used with the list command (see 'openagent --help')",
        ),
        (
            &["--debug", "sessions"],
            "openagent: --debug cannot be used with the sessions command (see 'openagent --help')",
        ),
    ];
    for (items, want) in cases {
        assert_eq!(err_message(items), want, "argv {items:?}");
    }
    match parse(&argv(&["--session-dir", "d", "sessions"])) {
        Ok(Parsed::Run(args)) => {
            assert_eq!(args.command, Some(Sub::Sessions));
            assert_eq!(args.session_dir, Some(PathBuf::from("d")));
        }
        other => panic!("expected run, got {other:?}"),
    }
}

#[test]
fn pairs() {
    let cases: [(&[&str], &str); 5] = [
        (
            &["--resume", "a", "--session-id", "b"],
            "openagent: --resume and --session-id cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--approve", "3", "--reject", "3"],
            "openagent: --approve and --reject cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--continue", "-p", "x"],
            "openagent: --continue and -p cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--end", "--max-steps", "5"],
            "openagent: --end and --max-steps cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--end", "--profile", "default"],
            "openagent: --end and --profile cannot be used together (see 'openagent --help')",
        ),
    ];
    for (items, want) in cases {
        assert_eq!(err_message(items), want, "argv {items:?}");
    }
}

#[test]
fn all_pairs() {
    let cases: [(&[&str], &str); 8] = [
        (
            &["--resume", "a", "--continue", "--approve", "3"],
            "openagent: --continue and --approve cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--continue", "--reject", "3"],
            "openagent: --continue and --reject cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--end", "-p", "x"],
            "openagent: --end and -p cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--end", "--approve", "3"],
            "openagent: --end and --approve cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--end", "--reject", "3"],
            "openagent: --end and --reject cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--end", "--continue"],
            "openagent: --end and --continue cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--end", "--max-cost", "1"],
            "openagent: --end and --max-cost cannot be used together (see 'openagent --help')",
        ),
        (
            &["--resume", "a", "--end", "--model", "m"],
            "openagent: --end and --model cannot be used together (see 'openagent --help')",
        ),
    ];
    for (items, want) in cases {
        assert_eq!(err_message(items), want, "argv {items:?}");
    }
}

#[test]
fn prompt_with_approve_allowed() {
    assert!(matches!(
        parse(&argv(&["--resume", "a", "-p", "x", "--approve", "3"])),
        Ok(Parsed::Run(_))
    ));
}

#[test]
fn needs_session() {
    let cases: [(&[&str], &str); 4] = [
        (
            &["--approve", "3"],
            "openagent: --approve needs --resume or --session-id (see 'openagent --help')",
        ),
        (
            &["--reject", "3"],
            "openagent: --reject needs --resume or --session-id (see 'openagent --help')",
        ),
        (
            &["--continue"],
            "openagent: --continue needs --resume or --session-id (see 'openagent --help')",
        ),
        (
            &["--end"],
            "openagent: --end needs --resume or --session-id (see 'openagent --help')",
        ),
    ];
    for (items, want) in cases {
        assert_eq!(err_message(items), want, "argv {items:?}");
    }
}

#[test]
fn json_needs_action() {
    let need = "openagent: --json needs -p, --continue, --approve, --reject or --end (see 'openagent --help')";
    assert_eq!(err_message(&["--json"]), need);
    assert_eq!(err_message(&["--json", "--resume", "a"]), need);
    for items in [
        &["--json", "-p", "hi"][..],
        &["--json", "--resume", "a", "--end"][..],
    ] {
        assert!(
            matches!(parse(&argv(items)), Ok(Parsed::Run(_))),
            "argv {items:?}"
        );
    }
}

#[test]
fn empty_prompt_and_bad_id() {
    let empty_prompt = "openagent: -p needs a non-empty prompt (see 'openagent --help')";
    assert_eq!(err_message(&["-p", ""]), empty_prompt);
    assert_eq!(err_message(&["-p", "  "]), empty_prompt);
    assert_eq!(
        err_message(&["--resume", "Bad"]),
        "openagent: invalid session id 'Bad' (see 'openagent --help')"
    );
    assert_eq!(
        err_message(&["--session-id", "con"]),
        "openagent: invalid session id 'con' (see 'openagent --help')"
    );
    assert!(matches!(
        parse(&argv(&["--session-id", "s-1"])),
        Ok(Parsed::Run(_))
    ));
}

#[test]
fn limit_values() {
    let cases: [(&[&str], &str); 4] = [
        (
            &["--max-steps", "0"],
            "openagent: --max-steps must be at least 1 (see 'openagent --help')",
        ),
        (
            &["--max-cost", "0"],
            "openagent: --max-cost must be greater than 0 (see 'openagent --help')",
        ),
        (
            &["--max-cost", "0.0"],
            "openagent: --max-cost must be greater than 0 (see 'openagent --help')",
        ),
        (
            &["--max-cost", "x"],
            "openagent: --max-cost must be a decimal number such as 2.5: x (see 'openagent --help')",
        ),
    ];
    for (items, want) in cases {
        assert_eq!(err_message(items), want, "argv {items:?}");
    }
    match parse(&argv(&["-p", "x", "--max-cost", "0.5", "--max-steps", "1"])) {
        Ok(Parsed::Run(args)) => {
            assert_eq!(args.max_cost, Some("0.5".to_string()));
            assert_eq!(args.max_steps, Some(1));
        }
        other => panic!("expected run, got {other:?}"),
    }
}

#[test]
fn rule_order() {
    assert_eq!(
        err_message(&["--json", "--resume", "a", "--session-id", "b", "doctor"]),
        "openagent: --json cannot be used with the doctor command (see 'openagent --help')"
    );
    assert_eq!(
        err_message(&["--approve", "1", "--reject", "2"]),
        "openagent: --approve and --reject cannot be used together (see 'openagent --help')"
    );
}

#[test]
fn structure_unchanged() {
    assert_eq!(parse(&[]), Ok(Parsed::Run(Args::default())));
    assert_eq!(
        parse(&argv(&["--version"])),
        Ok(Parsed::Print(format!("{}\n", version_text())))
    );
    let message = err_message(&["--bogus"]);
    assert!(message.starts_with("openagent: "), "message {message:?}");
    assert!(
        message.ends_with(" (see 'openagent --help')"),
        "message {message:?}"
    );
    assert!(message.contains("--bogus"), "message {message:?}");
    assert!(!message.contains('\n'), "message {message:?}");
}

#[test]
fn usage_error_escapes_control_characters() {
    assert_eq!(
        cost_micros("1\n\u{1b}[31m2"),
        Err(ArgsError {
            message:
                "openagent: --max-cost must be a decimal number such as 2.5: 1\\n\\u{1b}[31m2 (see 'openagent --help')"
                    .to_string(),
        })
    );

    let message = err_message(&["--session-id", "s\u{1b}1"]);
    assert!(
        message.chars().all(|c| !c.is_control()),
        "control characters in message: {message:?}"
    );
    assert!(
        message.contains("invalid session id"),
        "message {message:?}"
    );

    let message = err_message(&["--x\u{7f}y"]);
    assert!(
        message.chars().all(|c| !c.is_control()),
        "control characters in message: {message:?}"
    );
}
