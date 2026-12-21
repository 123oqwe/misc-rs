use std::path::Path;

use agent_cli::errors::{config, reject, runtime, Failure};
use agent_cli::exit::Exit;
use agent_runtime::{
    BudgetKind, EnvError, Reject, RuntimeError, SessionId, Status, StoreError, SuspendKind,
};
use agent_std::config::ConfigError;

fn s1() -> SessionId {
    SessionId("s1".to_string())
}

#[test]
fn failure_new_and_write() {
    let f = Failure::new("boom", Exit::Usage);
    assert_eq!(f.line, "boom");
    assert_eq!(f.exit, Exit::Usage);
    let mut buf: Vec<u8> = Vec::new();
    f.write(&mut buf);
    assert_eq!(buf, b"openagent: boom\n");
    let g = Failure::new("a\nb\tc\u{1b}d", Exit::Paused);
    assert_eq!(g.line, "a\\nb\\tc\\u{1b}d");
    assert_eq!(g.line.chars().count(), 14);
    assert_eq!(g.exit, Exit::Paused);
}

#[test]
fn config_lines() {
    let cases = [
        (
            ConfigError::Io {
                path: "/h/config.toml".to_string(),
                message: "denied".to_string(),
            },
            "config error: cannot read /h/config.toml: denied",
        ),
        (
            ConfigError::Parse {
                path: "/h/config.toml".to_string(),
                message: "line 2: bad".to_string(),
            },
            "config error: /h/config.toml: line 2: bad",
        ),
        (
            ConfigError::UnknownTool {
                profile: "p".to_string(),
                tool: "t".to_string(),
            },
            "config error: permission profile 'p' names unknown tool 't'",
        ),
    ];
    for (err, line) in cases {
        let failure = config(&err);
        assert_eq!(failure.line, line);
        assert_eq!(failure.exit, Exit::Usage);
    }
}

#[test]
fn runtime_store_lines() {
    let dir = Path::new("/h/sessions");
    let cases: Vec<(StoreError, String, Exit)> = vec![
        (
            StoreError::NotFound { id: s1() },
            format!(
                "session 's1' not found in {}",
                agent_runtime::os::display_path(dir)
            ),
            Exit::Usage,
        ),
        (
            StoreError::Exists { id: s1() },
            "session 's1' already exists".to_string(),
            Exit::Usage,
        ),
        (
            StoreError::Locked { id: s1() },
            "session 's1' is open in another process".to_string(),
            Exit::Locked,
        ),
        (
            StoreError::Conflict {
                expected: 4,
                actual: 5,
            },
            "the session log changed underneath (expected seq 4, found 5)".to_string(),
            Exit::Interrupted,
        ),
        (
            StoreError::Corrupt {
                message: "bad line 3".to_string(),
            },
            "the session log is corrupt: bad line 3".to_string(),
            Exit::Interrupted,
        ),
        (
            StoreError::UnsupportedLogVersion { v: 9 },
            "the session log has version 9, newer than this program supports; upgrade openagent"
                .to_string(),
            Exit::Usage,
        ),
        (
            StoreError::BadSessionId {
                id: "a/b".to_string(),
            },
            "invalid session id 'a/b'".to_string(),
            Exit::Usage,
        ),
        (
            StoreError::BadBlobHash {
                hash: "xyz".to_string(),
            },
            "bad content hash 'xyz'".to_string(),
            Exit::Interrupted,
        ),
        (
            StoreError::BlobTooLarge { limit: 10 },
            "the content is larger than the limit of 10 bytes".to_string(),
            Exit::Interrupted,
        ),
        (
            StoreError::BlobQuota { limit: 20 },
            "the session's stored content is over its limit of 20 bytes".to_string(),
            Exit::Interrupted,
        ),
        (
            StoreError::Io {
                message: "disk full".to_string(),
            },
            "storage error: disk full".to_string(),
            Exit::Interrupted,
        ),
    ];
    for (store, line, exit) in cases {
        let error = RuntimeError::Store(store);
        let failure = runtime(&error, dir);
        assert_eq!(failure.line, line);
        assert_eq!(failure.exit, exit);
        assert_eq!(exit, Exit::from_error(&error));
    }
}

#[test]
fn runtime_other_lines() {
    let dir = Path::new("/h/sessions");
    let cases = [
        (
            RuntimeError::Env(EnvError::Unavailable {
                message: "no shell".to_string(),
            }),
            "cannot set up the session environment: no shell",
            Exit::Usage,
        ),
        (
            RuntimeError::Env(EnvError::Io {
                message: "x".to_string(),
            }),
            "cannot set up the session environment: i/o error: x",
            Exit::Usage,
        ),
        (
            RuntimeError::UnknownName {
                table: "tools".to_string(),
                name: "zap".to_string(),
            },
            "unknown name 'zap' in table tools (see openagent list tools)",
            Exit::Usage,
        ),
        (
            RuntimeError::Assemble {
                name: "mcp".to_string(),
                message: "server exited".to_string(),
            },
            "extension mcp failed to start: server exited",
            Exit::Usage,
        ),
        (
            RuntimeError::Stopped {
                message: "panic\nat x".to_string(),
            },
            "the session stopped: panic\\nat x",
            Exit::Interrupted,
        ),
        (
            RuntimeError::NotOpen { id: s1() },
            "session 's1' is not open",
            Exit::Interrupted,
        ),
        (
            RuntimeError::WrongRoot {
                session_root: "/a".to_string(),
                cwd_root: "/b".to_string(),
            },
            "the session was started in /a; run openagent from that directory (current: /b)",
            Exit::Usage,
        ),
    ];
    for (error, line, exit) in cases {
        let failure = runtime(&error, dir);
        assert_eq!(failure.line, line);
        assert_eq!(failure.exit, exit);
        assert_eq!(failure.exit, Exit::from_error(&error));
    }
}

#[test]
fn runtime_withheld_line() {
    let dir = Path::new("/h/sessions");
    let error = RuntimeError::Withheld {
        message: "redact\nfailed".to_string(),
    };
    let failure = runtime(&error, dir);
    assert_eq!(failure.line, "message withheld: redact\\nfailed");
    assert_eq!(failure.exit, Exit::Usage);
    assert_eq!(failure.exit, Exit::from_error(&error));
}

#[test]
fn reject_lines() {
    let id = s1();
    let cases = [
        (Reject::Ended, "session 's1' has ended"),
        (
            Reject::StaleApproval,
            "that approval is stale; the session is no longer waiting at that seq",
        ),
        (
            Reject::BadDecisions,
            "the approval does not cover exactly the calls that are waiting",
        ),
        (
            Reject::NotAwaitingApproval,
            "session 's1' is not waiting for approval",
        ),
        (
            Reject::NothingToResume,
            "session 's1' has nothing to continue",
        ),
        (Reject::NothingRunning, "nothing is running in session 's1'"),
        (Reject::AlreadyStopped, "session 's1' is already stopping"),
        (
            Reject::NeedBudget,
            "the new limits must be higher than what session 's1' has already used",
        ),
        (Reject::Stale, "the command is stale"),
        (
            Reject::Unexpected,
            "session 's1' did not expect this command",
        ),
    ];
    for (r, line) in cases {
        let failure = reject(&r, &id, &Status::Idle);
        assert_eq!(failure.line, line);
        assert_eq!(failure.exit, Exit::Idle);
    }
}

#[test]
fn reject_exit_follows_status() {
    let id = s1();
    let budget = Status::Suspended {
        reason: SuspendKind::Budget {
            kind: BudgetKind::Steps,
        },
    };
    let approval = Status::Suspended {
        reason: SuspendKind::Approval { of: 7 },
    };
    let need = reject(&Reject::NeedBudget, &id, &budget);
    assert_eq!(need.exit, Exit::Budget);
    assert_eq!(
        need.line,
        "the new limits must be higher than what session 's1' has already used"
    );
    let ended = reject(&Reject::Ended, &id, &Status::Ended);
    assert_eq!(ended.exit, Exit::Ended);
    assert_eq!(ended.line, "session 's1' has ended");
    let stale = reject(&Reject::StaleApproval, &id, &approval);
    assert_eq!(stale.exit, Exit::Approval);
    assert_eq!(
        stale.line,
        "that approval is stale; the session is no longer waiting at that seq"
    );
}
