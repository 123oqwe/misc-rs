#!/usr/bin/env bash
set -euo pipefail
python3 -I tools/tests/test_checks.py P15D27TrialChecks.test_fallback_line_editor_is_tried_the_same_way >/dev/null
grep -q 'use_bracketed_paste(true)' tools/trial/line/src/main.rs
echo "hidden challenge fixture checked"
