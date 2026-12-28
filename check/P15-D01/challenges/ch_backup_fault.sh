#!/usr/bin/env bash
set -euo pipefail
python3 -I tools/tests/test_checks.py P15D01TrialChecks.test_older_sqlite_is_tried_the_same_way
