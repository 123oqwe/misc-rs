//! 对外状态（3.3）：由阶段算出。

use agent_kernel::{status, BudgetKind, Phase, State, Status, StopCause, StopWhy, SuspendKind};

fn with_phase(phase: Phase) -> State {
    let mut state = State::new();
    state.phase = phase;
    state
}

#[test]
fn status_idle() {
    assert_eq!(status(&with_phase(Phase::Idle)), Status::Idle);
}

#[test]
fn status_running_model() {
    assert_eq!(status(&with_phase(Phase::Model)), Status::Running);
}

#[test]
fn status_running_exec() {
    assert_eq!(status(&with_phase(Phase::Exec)), Status::Running);
}

#[test]
fn status_approval() {
    assert_eq!(
        status(&with_phase(Phase::AwaitApproval { susp_seq: 7 })),
        Status::Suspended {
            reason: SuspendKind::Approval { of: 7 }
        }
    );
}

#[test]
fn status_paused() {
    assert_eq!(
        status(&with_phase(Phase::Stopped {
            why: StopWhy::Paused
        })),
        Status::Suspended {
            reason: SuspendKind::Paused
        }
    );
}

#[test]
fn status_budget() {
    assert_eq!(
        status(&with_phase(Phase::Stopped {
            why: StopWhy::Budget {
                kind: BudgetKind::Cost
            }
        })),
        Status::Suspended {
            reason: SuspendKind::Budget {
                kind: BudgetKind::Cost
            }
        }
    );
}

#[test]
fn status_interrupted() {
    let mut state = with_phase(Phase::Stopped {
        why: StopWhy::Interrupted {
            cause: StopCause::Cancelled,
        },
    });
    state.epoch = 5;
    assert_eq!(
        status(&state),
        Status::Interrupted {
            cause: StopCause::Cancelled,
            of: 5
        }
    );
}

#[test]
fn status_ended() {
    assert_eq!(status(&with_phase(Phase::Ended)), Status::Ended);
}
