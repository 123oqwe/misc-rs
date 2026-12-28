#!/bin/sh
set -eu
git show origin/check/P1-X47:check/P1-X47/challenges/ch04_log_file.rs > crates/agent-runtime/tests/challenge_log_file.rs
trap 'rm -f crates/agent-runtime/tests/challenge_log_file.rs' EXIT
cargo nextest run -p agent-runtime --features testkit --test challenge_log_file concurrent_writers_keep_lines_whole
