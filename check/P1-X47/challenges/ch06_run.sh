#!/bin/sh
set -eu
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$ROOT"
PATCH=check/P1-X47/patches/challenges/ch06-aud11-global.patch
TEST=check/P1-X47/challenges/ch06_aud11_scope.rs
TARGET=crates/agent-runtime/tests/challenge_aud11_scope.rs
cp "$TEST" "$TARGET"
cleanup() {
  rm -f "$TARGET"
  if git apply -R --check "$PATCH" >/dev/null 2>&1; then
    git apply -R "$PATCH"
  fi
}
trap cleanup EXIT
cargo nextest run -p agent-runtime --features testkit --test challenge_aud11_scope
git apply "$PATCH"
if cargo nextest run -p agent-runtime --features testkit --test challenge_aud11_scope; then
  echo "challenge 6 red: global-session mutation survived" >&2
  exit 1
fi
git apply -R "$PATCH"
cargo nextest run -p agent-runtime --features testkit --test challenge_aud11_scope
out=$(python3 -I evals/audit.py)
printf '%s\n' "$out" | grep -q "11 model call while waiting: not checked: no runner.db"
printf '%s\n' "$out" | grep -c "not checked: no runner.db" | grep -qx 8
