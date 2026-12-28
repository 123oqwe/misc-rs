#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cp "$here/ch06_aud11_scope.rs" crates/agent-runtime/tests/challenge_aud11_scope.rs
trap 'rm -f crates/agent-runtime/tests/challenge_aud11_scope.rs' EXIT
cargo nextest run -p agent-runtime --features testkit --test challenge_aud11_scope interleaved_scopes_keep_their_own_session_and_seq
