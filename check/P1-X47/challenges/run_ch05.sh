#!/bin/sh
set -eu
ROOT="$(pwd)"
mkdir -p "$ROOT/target/x/y"
tmp="$ROOT/target/x/y/ch05.py"
git show origin/check/P1-X47:check/P1-X47/challenges/ch05_audit_reference.py > "$tmp"
X47_REPO_ROOT="$ROOT" python3 -I "$tmp"
rm -f "$tmp"
