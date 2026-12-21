use agent_cli::exit::Exit;
use agent_runtime::{
    BudgetKind, EnvError, FailClass, RuntimeError, SessionId, Status, StopCause, StoreError,
    SuspendKind,
};

fn s1() -> SessionId {
    SessionId("s1".to_string())
}

#[test]
fn status_table() {
    let cases = [
        (Status::Idle, Exit::Idle, 0),
        (Status::Running, Exit::Interrupted, 6),
        (
            Status::Suspended {
                reason: SuspendKind::Approval { of: 7 },
            },
            Exit::Approval,
            2,
        ),
        (
            Status::Suspended {
                reason: SuspendKind::Paused,
            },
            Exit::Paused,
            4,
        ),
        (
            Status::Suspended {
                reason: SuspendKind::Budget {
                    kind: BudgetKind::Steps,
                },
            },
            Exit::Budget,
            5,
        ),
        (
            Status::Suspended {
                reason: SuspendKind::Budget {
                    kind: BudgetKind::Cost,
                },
            },
            Exit::Budget,
            5,
        ),
    ];
    for (status, exit, code) in cases {
        assert_eq!(Exit::from_status(&status), exit);
        assert_eq!(Exit::from_status(&status).code(), code);
    }
}

#[test]
fn status_interrupted_and_ended() {
    let cases = [
        (
            Status::Interrupted {
                cause: StopCause::Cancelled,
                of: 3,
            },
            Exit::Interrupted,
            6,
        ),
        (
            Status::Interrupted {
                cause: StopCause::Crashed,
                of: 3,
            },
            Exit::Interrupted,
            6,
        ),
        (
            Status::Interrupted {
                cause: StopCause::Failed {
                    class: FailClass::Auth,
                },
                of: 9,
            },
            Exit::Interrupted,
            6,
        ),
        (Status::Ended, Exit::Ended, 8),
    ];
    for (status, exit, code) in cases {
        assert_eq!(Exit::from_status(&status), exit);
        assert_eq!(Exit::from_status(&status).code(), code);
    }
}

#[test]
fn store_usage_and_locked() {
    let cases = [
        (StoreError::Locked { id: s1() }, Exit::Locked, 7),
        (StoreError::UnsupportedLogVersion { v: 2 }, Exit::Usage, 1),
        (StoreError::NotFound { id: s1() }, Exit::Usage, 1),
        (
            StoreError::BadSessionId {
                id: "Bad".to_string(),
            },
            Exit::Usage,
            1,
        ),
        (StoreError::Exists { id: s1() }, Exit::Usage, 1),
    ];
    for (err, exit, code) in cases {
        let got = Exit::from_error(&RuntimeError::Store(err));
        assert_eq!(got, exit);
        assert_eq!(got.code(), code);
    }
}

#[test]
fn store_failures() {
    let cases = [
        StoreError::Conflict {
            expected: 3,
            actual: 4,
        },
        StoreError::Corrupt {
            message: "x".to_string(),
        },
        StoreError::BadBlobHash {
            hash: "x".to_string(),
        },
        StoreError::BlobTooLarge { limit: 1 },
        StoreError::BlobQuota { limit: 1 },
        StoreError::Io {
            message: "x".to_string(),
        },
    ];
    for err in cases {
        let got = Exit::from_error(&RuntimeError::Store(err));
        assert_eq!(got, Exit::Interrupted);
        assert_eq!(got.code(), 6);
    }
}

#[test]
fn env_names_assemble() {
    let cases = [
        RuntimeError::Env(EnvError::Unavailable {
            message: "no shell".to_string(),
        }),
        RuntimeError::Env(EnvError::Spawn {
            message: "x".to_string(),
        }),
        RuntimeError::UnknownName {
            table: "tools".to_string(),
            name: "x".to_string(),
        },
        RuntimeError::Assemble {
            name: "mcp".to_string(),
            message: "x".to_string(),
        },
    ];
    for err in cases {
        let got = Exit::from_error(&err);
        assert_eq!(got, Exit::Usage);
        assert_eq!(got.code(), 1);
    }
}

#[test]
fn stopped_not_open() {
    let cases = [
        RuntimeError::Stopped {
            message: "append failed".to_string(),
        },
        RuntimeError::NotOpen { id: s1() },
    ];
    for err in cases {
        assert_eq!(Exit::from_error(&err), Exit::Interrupted);
        assert_eq!(Exit::from_error(&err).code(), 6);
    }
}

#[test]
fn withheld() {
    let err = RuntimeError::Withheld {
        message: "hook 3 failed".to_string(),
    };
    assert_eq!(Exit::from_error(&err), Exit::Usage);
    assert_eq!(Exit::from_error(&err).code(), 1);
}

#[test]
fn wrong_root() {
    let err = RuntimeError::WrongRoot {
        session_root: "a".to_string(),
        cwd_root: "b".to_string(),
    };
    assert_eq!(Exit::from_error(&err), Exit::Usage);
    assert_eq!(Exit::from_error(&err).code(), 1);
}

#[test]
fn never_three() {
    let allowed = [0, 1, 2, 4, 5, 6, 7, 8];
    let statuses = [
        Status::Idle,
        Status::Running,
        Status::Suspended {
            reason: SuspendKind::Approval { of: 1 },
        },
        Status::Suspended {
            reason: SuspendKind::Paused,
        },
        Status::Suspended {
            reason: SuspendKind::Budget {
                kind: BudgetKind::Steps,
            },
        },
        Status::Suspended {
            reason: SuspendKind::Budget {
                kind: BudgetKind::Cost,
            },
        },
        Status::Interrupted {
            cause: StopCause::Cancelled,
            of: 3,
        },
        Status::Interrupted {
            cause: StopCause::Crashed,
            of: 3,
        },
        Status::Interrupted {
            cause: StopCause::Failed {
                class: FailClass::Transient,
            },
            of: 3,
        },
        Status::Ended,
    ];
    for status in statuses {
        let code = Exit::from_status(&status).code();
        assert!(allowed.contains(&code), "status code {code}");
    }
    let errors = [
        RuntimeError::Store(StoreError::Locked { id: s1() }),
        RuntimeError::Store(StoreError::UnsupportedLogVersion { v: 2 }),
        RuntimeError::Store(StoreError::NotFound { id: s1() }),
        RuntimeError::Store(StoreError::BadSessionId {
            id: "Bad".to_string(),
        }),
        RuntimeError::Store(StoreError::Exists { id: s1() }),
        RuntimeError::Store(StoreError::Conflict {
            expected: 3,
            actual: 4,
        }),
        RuntimeError::Store(StoreError::Corrupt {
            message: "x".to_string(),
        }),
        RuntimeError::Store(StoreError::BadBlobHash {
            hash: "x".to_string(),
        }),
        RuntimeError::Store(StoreError::BlobTooLarge { limit: 1 }),
        RuntimeError::Store(StoreError::BlobQuota { limit: 1 }),
        RuntimeError::Store(StoreError::Io {
            message: "x".to_string(),
        }),
        RuntimeError::Env(EnvError::Unavailable {
            message: "no shell".to_string(),
        }),
        RuntimeError::Env(EnvError::Spawn {
            message: "x".to_string(),
        }),
        RuntimeError::UnknownName {
            table: "tools".to_string(),
            name: "x".to_string(),
        },
        RuntimeError::Assemble {
            name: "mcp".to_string(),
            message: "x".to_string(),
        },
        RuntimeError::Stopped {
            message: "append failed".to_string(),
        },
        RuntimeError::NotOpen { id: s1() },
        RuntimeError::Withheld {
            message: "hook 3 failed".to_string(),
        },
    ];
    for err in errors {
        let code = Exit::from_error(&err).code();
        assert!(allowed.contains(&code), "error code {code}");
    }
}
