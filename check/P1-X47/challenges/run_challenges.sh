#!/bin/sh
set -eu
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$ROOT"
cp check/P1-X47/challenges/ch02_cut_threads.rs crates/agent-runtime/tests/challenge_cut_threads.rs
cp check/P1-X47/challenges/ch03_seen_lock.rs crates/agent-runtime/tests/challenge_seen_lock.rs
cp check/P1-X47/challenges/ch04_log_file.rs crates/agent-runtime/tests/challenge_log_file.rs
trap 'rm -f crates/agent-runtime/tests/challenge_cut_threads.rs crates/agent-runtime/tests/challenge_seen_lock.rs crates/agent-runtime/tests/challenge_log_file.rs' EXIT
cargo nextest run -p agent-runtime --features testkit --test challenge_cut_threads cut_counts_are_process_wide
cargo nextest run -p agent-runtime --features testkit --test challenge_seen_lock seen_nested_and_panic_do_not_deadlock
cargo nextest run -p agent-runtime --features testkit --test challenge_log_file concurrent_writers_keep_lines_whole
python3 -I check/P1-X47/challenges/ch05_audit_reference.py
sh check/P1-X47/challenges/ch06_run.sh
python3 -I check/P1-X47/challenges/ch07_acceptance_gate.py
sh check/P1-X47/challenges/ch08_run.sh
