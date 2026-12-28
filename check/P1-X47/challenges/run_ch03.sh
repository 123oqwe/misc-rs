#!/bin/sh
set -eu
git show origin/check/P1-X47:check/P1-X47/challenges/ch03_seen_lock.rs > crates/agent-runtime/tests/challenge_seen_lock.rs
trap 'rm -f crates/agent-runtime/tests/challenge_seen_lock.rs' EXIT
cargo nextest run -p agent-runtime --features testkit --test challenge_seen_lock seen_nested_and_panic_do_not_deadlock
