#!/bin/sh
set -eu
git show origin/check/P1-X47:check/P1-X47/challenges/ch02_cut_threads.rs > crates/agent-runtime/tests/challenge_cut_threads.rs
trap 'rm -f crates/agent-runtime/tests/challenge_cut_threads.rs' EXIT
cargo nextest run -p agent-runtime --features testkit --test challenge_cut_threads cut_counts_are_process_wide
