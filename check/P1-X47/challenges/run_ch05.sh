#!/bin/sh
set -eu
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
git show origin/check/P1-X47:check/P1-X47/challenges/ch05_audit_reference.py > "$tmp"
X47_REPO_ROOT="$(pwd)" python3 -I "$tmp"
