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

def _acceptance_errors(root, stage, candidate, reviews, batch_mode):
    out = []
    missing = f"no acceptance for batch {stage}" if batch_mode else "no acceptance for this commit"
    if not reviews:
        return [missing], []
    issue, issue_err = _issue_lookup(root, stage, candidate)
    if issue_err:
        return [issue_err], []
    if issue is None:
        return [f"no acceptance issue for batch {stage}" if batch_mode else missing], []
    expected_round = issue.get("round") if isinstance(issue, dict) else None
    expected_token = (issue.get("token") if isinstance(issue, dict) else "") or ""
    if expected_round is None:
        out.append("acceptance issue has no round")
    if not expected_token:
        out.append("acceptance issue has no token")
    if expected_round is None or not expected_token:
        return out, []
    same = [r for r in reviews if r["commit"] and candidate and (candidate.startswith(r["commit"]) or r["commit"] == candidate)]
    if not same:
        return out + ["acceptance is for another commit" if batch_mode else missing], []
    current = []
    round_matches = []
    report_errors = []
    token_bad = False
    for r in same:
        if not r.get("round_explicit"):
            out.append(f"{r.get('path_str', 'review')}: acceptance review has no round")
        if r["round"] != expected_round:
            continue
        round_matches.append(r)
        for e in report_step_errors(r["text"], r.get("path_str", "review")):
            if e not in report_errors:
                report_errors.append(e)
        if not r["token"] or r["token"] != expected_token:
            token_bad = True
            continue
        current.append(r)
    if token_bad:
        out.append("token does not match the issue")
    if not round_matches or not current:
        if not report_errors:
            out.append(missing)
        return out + report_errors, []
    verdicts = {r["result"] for r in current}
    if len(current) > 1 and (len(verdicts) > 1 or "fix-first" in verdicts):
        out.append("two verdicts for one commit: the worst counts")
    elif any(r["result"] == "fix-first" or r["result"] not in ("pass",) for r in current):
        if batch_mode:
            out.append("acceptance says fix-first")
        elif "fix-first" in verdicts:
            out.append(missing)
        else:
            non = [r["result"] for r in current if r["result"] != "pass"]
            out.append(f"acceptance says {non[0] or 'missing'}")
    else:
        failed = []
        for r in current:
            checks = _sections_ok(r["text"], root=root, stage=stage, candidate=candidate)
            failed.extend(name for name, ok in checks.items() if not ok)
        if batch_mode:
            return out + report_errors, failed
        if failed:
            out.append(missing)
    return out + report_errors, []
import gate_ci, gate_plan, gate_steps1, gate_steps2, gate_result, gate_cli
for _m in (gate_ci, gate_plan, gate_steps1, gate_steps2, gate_result, gate_cli):
    globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})
if __name__ == "__main__":
    sys.exit(main())
# markers: tests/consumer/Cargo.toml --test not due before batch "perf" / "lines.toml" 没有基线
