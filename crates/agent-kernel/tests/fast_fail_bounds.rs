//! #286：让 truncate 的回退循环变异立刻失败，而不是卡住。

use std::sync::mpsc;
use std::thread;
use std::time::Duration;

use agent_kernel::{truncate, TruncateLimits, TruncateMode, Truncated};

fn within<T: Send + 'static>(name: &str, f: impl FnOnce() -> T + Send + 'static) -> T {
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        let _ = tx.send(f());
    });
    rx.recv_timeout(Duration::from_secs(2))
        .unwrap_or_else(|_| panic!("{name}: did not finish within 2 seconds"))
}

#[test]
fn truncate_head_char_boundary_fallback_decrements_limit() {
    let name = "truncate_head_char_boundary_fallback_decrements_limit";
    let out = within(name, || -> Truncated {
        let text = "éé\nx\ny\nz\n";
        let limits = TruncateLimits {
            max_lines: 2,
            max_bytes: 3,
        };
        truncate(text, &limits, TruncateMode::HeadTail)
    });
    assert!(out.truncated, "{name}: text must be truncated");
    assert_eq!(
        out.text, "[output truncated: 9 of 11 bytes omitted]\nz\n",
        "{name}: head fallback must step back to a char boundary without looping forever"
    );
}

#[test]
fn truncate_tail_char_boundary_fallback_increments_start() {
    let name = "truncate_tail_char_boundary_fallback_increments_start";
    let out = within(name, || -> Truncated {
        let text = "a\nb\nc\né\n";
        let limits = TruncateLimits {
            max_lines: 2,
            max_bytes: 3,
        };
        truncate(text, &limits, TruncateMode::HeadTail)
    });
    assert!(out.truncated, "{name}: text must be truncated");
    assert_eq!(
        out.text, "a\n[output truncated: 7 of 9 bytes omitted]\n\n",
        "{name}: tail fallback must step forward to a char boundary without looping forever"
    );
}
