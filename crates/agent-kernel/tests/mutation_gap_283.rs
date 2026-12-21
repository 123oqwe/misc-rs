//! #283 补测试：agent-kernel 边界和状态机（#205 变异测试存活的变异体）。

use agent_kernel::{
    evolve, truncate, Event, EventBody, Labels, State, TruncateLimits, TruncateMode,
};

#[test]
fn compacted_keeps_only_cuts_after_upto() {
    let mut state = State::new();
    state.cuts = vec![5, 7, 9, 12];
    let event = Event {
        v: 1,
        seq: 20,
        at_ms: 0,
        body: EventBody::Compacted {
            upto: 7,
            summary: Vec::new(),
            labels: Labels::new(),
        },
    };
    let next = evolve(state, &event);
    assert_eq!(
        next.cuts,
        vec![9, 12],
        "compacted_keeps_only_cuts_after_upto: cuts <= upto 要丢掉（含 upto 本身），> upto 要留"
    );
    assert_eq!(
        next.compacted_upto, 7,
        "compacted_keeps_only_cuts_after_upto"
    );
}

#[test]
fn truncate_head_line_exactly_at_head_bytes_allowed() {
    let text = "A00\nA01\nA02\nA03\nA04\nA05\nA06\n";
    let limits = TruncateLimits {
        max_lines: 6,
        max_bytes: 16,
    };
    let out = truncate(text, &limits, TruncateMode::HeadTail);
    assert!(
        out.truncated,
        "truncate_head_line_exactly_at_head_bytes_allowed"
    );
    // head_bytes = 8：A00\n + A01\n 恰好 8 字节，第二行必须留在头里。
    assert_eq!(
        out.text, "A00\nA01\n[output truncated: 12 of 28 bytes omitted]\nA05\nA06\n",
        "truncate_head_line_exactly_at_head_bytes_allowed"
    );
}

#[test]
fn truncate_tail_line_exactly_at_tail_bytes_allowed() {
    let text = "A00\nA01\nA02\nA03\nA04\nA05\nA06\n";
    let limits = TruncateLimits {
        max_lines: 6,
        max_bytes: 16,
    };
    let out = truncate(text, &limits, TruncateMode::HeadTail);
    assert!(
        out.truncated,
        "truncate_tail_line_exactly_at_tail_bytes_allowed"
    );
    // tail_bytes = 8：A05\n + A06\n 恰好 8 字节，尾里必须是两行。
    assert_eq!(
        out.text, "A00\nA01\n[output truncated: 12 of 28 bytes omitted]\nA05\nA06\n",
        "truncate_tail_line_exactly_at_tail_bytes_allowed"
    );
}

#[test]
fn truncate_head_and_tail_never_share_a_line() {
    // 总行数少、按字节截断：同一行不能既进头又进尾。
    let text = "A\nB\nC\n";
    let limits = TruncateLimits {
        max_lines: 2,
        max_bytes: 100,
    };
    let out = truncate(text, &limits, TruncateMode::HeadTail);
    assert!(out.truncated, "truncate_head_and_tail_never_share_a_line");
    assert_eq!(
        out.text, "A\n[output truncated: 2 of 6 bytes omitted]\nC\n",
        "truncate_head_and_tail_never_share_a_line"
    );
}

#[test]
fn owed_false_when_last_inbound_equals_last_upto() {
    let mut state = State::new();
    state.last_inbound = 5;
    state.last_upto = 5;
    state.last_msg = 0;
    state.last_result = 0;
    assert!(
        !state.owed(),
        "owed_false_when_last_inbound_equals_last_upto: 相等不算欠"
    );
    state.last_upto = 4;
    assert!(
        state.owed(),
        "owed_false_when_last_inbound_equals_last_upto: 大于才算欠"
    );
}
