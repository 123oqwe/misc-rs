#!/usr/bin/env bash
set -euo pipefail
python3 -I tools/tests/test_checks.py P15D01TrialChecks.test_trial_never_runs_by_itself
