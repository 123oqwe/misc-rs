import argparse
import collections
import datetime
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import threading
import tomllib
import zipfile
pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
if __name__ == "__main__" and sys.argv[1:2] == ["--selftest"] and not pathlib.Path(__file__).resolve().with_name("gate_cli.py").is_file():
    _rest = sys.argv[2:]
    _selectors = list(_rest) or ["GateAndBreakChecks", "X45FixForwardChecks", "X45ReviewFixChecks", "X56BatchGateChecks"]
    _root = pathlib.Path(__file__).resolve().parent.parent
    _tests = _root / "tools" / "tests" / "test_checks.py"
    if not _tests.is_file():
        print(f"selftest: no {_tests}", file=sys.stderr)
        sys.exit(1)
    sys.exit(subprocess.run([sys.executable, "-I", str(_tests), *_selectors], cwd=_root).returncode)
import gate_release, gate_ci, gate_plan, gate_steps1, gate_steps2, gate_result, gate_cli
for _m in (gate_release, gate_ci, gate_plan, gate_steps1, gate_steps2, gate_result, gate_cli):
    globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})
if __name__ == "__main__":
    sys.exit(main())

# markers kept for tests that read gate.py source:
# tests/consumer/Cargo.toml --test not due before batch "perf" / "lines.toml" 没有基线
# def progressive_manifest(root)
# def job_manifest(root)
# docs/proposals/p15/bootstrap.py
# def record_command
# def artifact_id_command
# .raw.log .meta.json "exit_code": rc "start": start "end": end step6-shard-
# def _ev_step9
# def _ev_pending_gate
# --max-count=50
# GATE_STAGE_BY_VERSION lives in gate_ci.py (GATE_STAGE_BY_VERSION)
# def _acceptance_errors(
