#!/usr/bin/env bash
set -euo pipefail
python3 -I tools/tests/test_checks.py P15D27TrialChecks.test_what_the_library_cannot_do_is_written_by_hand >/dev/null
grep -q 'poll_write' tools/trial/mcp/src/main.rs
echo "fault challenge fixture checked"
