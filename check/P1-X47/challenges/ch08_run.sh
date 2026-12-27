#!/bin/sh
set -eu
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$ROOT"
PATCH=check/P1-X47/patches/challenges/ch08-first-remote-world-reverse.patch
LOG=$(mktemp)
trap 'rm -f "$LOG"' EXIT
python3 -I tests/world/test_world.py WorldTest.first_remote_world_red
git apply "$PATCH"
if python3 -I tests/world/test_world.py WorldTest.first_remote_world_red >"$LOG" 2>&1; then
  echo "challenge 8 red: reversed branch survived" >&2
  git apply -R "$PATCH"
  exit 1
fi
grep -q "每次仅见预设结果" "$LOG"
git apply -R "$PATCH"
python3 -I tests/world/test_world.py WorldTest.first_remote_world_red
