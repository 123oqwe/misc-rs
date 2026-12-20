//! 旧日志兼容（3.11）：golden/v1 的 11 份日志读得出，折叠出的状态、视图、对外状态和期望一致。

mod common;

#[test]
fn approval_edited_reject() {
    common::run_golden("approval_edited_reject");
}

#[test]
fn approval_exec() {
    common::run_golden("approval_exec");
}

#[test]
fn budget_raise() {
    common::run_golden("budget_raise");
}

#[test]
fn chat_plain() {
    common::run_golden("chat_plain");
}

#[test]
fn compaction() {
    common::run_golden("compaction");
}

#[test]
fn crash_recover() {
    common::run_golden("crash_recover");
}

#[test]
fn end() {
    common::run_golden("end");
}

#[test]
fn stale_usage() {
    common::run_golden("stale_usage");
}

#[test]
fn stop_graceful_continue() {
    common::run_golden("stop_graceful_continue");
}

#[test]
fn stop_now_continue() {
    common::run_golden("stop_now_continue");
}

#[test]
fn tools_two_waves() {
    common::run_golden("tools_two_waves");
}
