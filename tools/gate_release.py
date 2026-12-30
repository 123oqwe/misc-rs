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
import runpy
import subprocess
import sys
import tempfile
import threading
import tomllib
import zipfile

def _git(root, *args, timeout=30):
    try:
        proc = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None, b""
    if proc.returncode != 0:
        return proc.returncode, b""
    return 0, proc.stdout
def _git_text(root, *args):
    rc, out = _git(root, *args)
    if rc != 0:
        return None
    return out.decode("utf-8", "replace")
def packaged_paths(root, ref):
    text = _git_text(root, "ls-tree", "-r", "--name-only", ref)
    if text is None:
        return None
    out = []
    for name in text.splitlines():
        if not name:
            continue
        if any(name.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
            continue
        if pathlib.Path(name).name in EXCLUDED_FILES:
            continue
        out.append(name)
    return sorted(out)
def tree_digest(root, ref):
    paths = packaged_paths(root, ref)
    if paths is None:
        return None
    out = {}
    for name in paths:
        rc, data = _git(root, "cat-file", "-p", f"{ref}:{name}")
        if rc != 0:
            return None
        out[name] = hashlib.sha256(data).hexdigest()
    return out
def digest_lines(root, ref):
    dig = tree_digest(root, ref)
    if dig is None:
        return None
    return [f"{dig[name]}  {name}" for name in sorted(dig)]
def _has_commit(root, sha):
    rc, _ = _git(root, "cat-file", "-e", f"{sha}^{{commit}}")
    return rc == 0
def _ensure_commit(root, repo, sha):
    if not sha:
        return False, "no commit"
    if _has_commit(root, sha):
        return True, ""
    reasons = []
    for args in (["fetch", "--no-tags", "origin", sha], ["fetch", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*"]):
        try:
            proc = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            reasons.append(f"{' '.join(args)}: {exc}")
            continue
        if proc.returncode == 0 and _has_commit(root, sha):
            return True, ""
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        reasons.append(f"git {' '.join(args)}: exit {proc.returncode}" + (f": {detail[-1][:200]}" if detail else ""))
    return False, "; ".join(reasons) or "commit is not reachable after fetch"
def _gate_candidate(root, stage):
    gate_doc = pathlib.Path(root) / "docs" / "gates" / f"{stage}.md"
    if not gate_doc.is_file():
        return None, None
    text = gate_doc.read_text(encoding="utf-8")
    cand = ""
    for pattern in (r"(?m)^\s*Candidate\s*:\s*([0-9a-fA-F]{7,40})\s*$", r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$"):
        mm = re.search(pattern, text)
        if mm:
            cand = mm.group(1).strip()
            break
    if not cand:
        mm = re.search(r"[0-9a-fA-F]{40}", text)
        if mm:
            cand = mm.group(0)
    return cand, text
def _branch_contains(root, repo, branch, commit):
    data = _gh_api(root, f"compare/{branch}...{commit}")
    if isinstance(data, dict):
        return str(data.get("status") or "") in ("identical", "behind")
    rc, _ = _git(root, "merge-base", "--is-ancestor", commit, f"refs/heads/{branch}")
    if rc == 0:
        return True
    rc, _ = _git(root, "merge-base", "--is-ancestor", commit, f"refs/remotes/origin/{branch}")
    return rc == 0
def _expected_gate_app(root):
    plan = pathlib.Path(root) / "tools" / "soak" / "plan.toml"
    if not plan.is_file():
        return None
    try:
        data = _toml(plan)
    except Exception:
        return None
    for key in ("gate_app", "session_app", "real_clock_app", "clock_app"):
        value = data.get(key)
        if isinstance(value, dict):
            value = value.get("id") or value.get("app_id") or value.get("login") or value.get("slug")
        if value:
            return value
    return None
def _accepted_status(item, expected_app):
    if not isinstance(item, dict):
        return False
    if str(item.get("state") or "").lower() != "success":
        return False
    creator = item.get("creator") if isinstance(item.get("creator"), dict) else {}
    app = item.get("app") if isinstance(item.get("app"), dict) else {}
    login = str(creator.get("login") or "")
    cid = str(creator.get("id") or "")
    app_id = str(app.get("id") or item.get("app_id") or "")
    app_slug = str(app.get("slug") or "")
    app_login = f"{app_slug}[bot]" if app_slug else ""
    typ = str(creator.get("type") or "").lower()
    if expected_app is not None:
        wanted = str(expected_app)
        plain_login = login[:-5] if login.endswith("[bot]") else login
        if wanted in (cid, app_id, login, app_slug, app_login, plain_login):
            return True
        return False
    bots = {login, app_login}
    if not any(bots):
        return False
    if "github-actions[bot]" in bots or any(b in ("dependabot[bot]", "cubic-dev-ai[bot]") for b in bots):
        return False
    return any(re.fullmatch(r"[a-z0-9][a-z0-9-]*-session\[bot\]", b) for b in bots if b)
def _real_clock_ok(root, commit, gate_cand, version, patch, major, minor, errors):
    require_clock = False
    if (major, minor) == (0, 4):
        releases, rerr = _gh_api_result(root, "releases?per_page=100")
        tags = []
        if isinstance(releases, list):
            for rel in releases:
                if isinstance(rel, dict) and rel.get("tag_name"):
                    tags.append(str(rel.get("tag_name")))
        if version == "0.4.0":
            require_clock = True
        else:
            lower = []
            for t in tags:
                mm = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", t)
                if mm and (int(mm.group(1)), int(mm.group(2))) == (0, 4):
                    lower.append(int(mm.group(3)))
            if not lower or all(x >= patch for x in lower):
                require_clock = True
    if not require_clock:
        return
    status_commit = gate_cand if version == "0.4.0" else commit
    statuses, serr = _gh_api_result(root, f"commits/{status_commit}/statuses?per_page=100")
    if serr:
        errors.append("no two real days on this build yet")
        return
    expected_app = _expected_gate_app(root)
    latest = None
    if isinstance(statuses, list):
        items = [x for x in statuses if isinstance(x, dict) and x.get("context") == "gate/real-clock"]
        if any(x.get("created_at") for x in items):
            items.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
        if items:
            latest = items[0]
    if latest is None or not _accepted_status(latest, expected_app):
        errors.append("no two real days on this build yet")
def gate_passed_errors(root, stage, commit, repo=None):
    root = pathlib.Path(root)
    repo = repo or _repo_name(root)
    errors = []
    gate_doc = root / "docs" / "gates" / f"{stage}.md"
    if not gate_doc.is_file():
        errors.append(f"no docs/gates/{stage}.md")
        return errors
    text = gate_doc.read_text(encoding="utf-8", errors="replace")
    cand, _ = _gate_candidate(root, stage)
    if not cand:
        errors.append(f"no candidate in docs/gates/{stage}.md")
        return errors
    result_m = re.search(r"(?m)^\s*Result\s*:\s*(\S+)\s*$", text)
    result_val = result_m.group(1).strip().lower() if result_m else ""
    if result_val != "pass":
        errors.append(f"docs/gates/{stage}.md: result is {result_val or 'missing'}")
        return errors
    batch_m = re.search(r"(?m)^\s*Batch\s*:\s*(\S+)\s*$", text)
    if batch_m and batch_m.group(1).strip() != stage:
        errors.append(f"docs/gates/{stage}.md: batch is {batch_m.group(1).strip()}")
        return errors
    for e in report_step_errors(text, f"docs/gates/{stage}.md"):
        errors.append(e)
    ok_fetch, fetch_reason = _ensure_commit(root, repo, cand)
    if not ok_fetch:
        errors.append(f"cannot fetch candidate {cand}: {fetch_reason}")
    before = tree_digest(root, cand) if ok_fetch else None
    after = tree_digest(root, commit)
    if before is None or after is None:
        errors.append(f"cannot compare {cand} with {commit}")
    else:
        changed = sorted(set(before) ^ set(after) | {p for p in set(before) & set(after) if before[p] != after[p]})
        for path in changed:
            errors.append(f"changed after the gate: {path}")
    return errors
def release_errors(root, tag, commit, repo=None):
    root = pathlib.Path(root)
    repo = repo or _repo_name(root)
    errors = []
    parsed = _parse_tag(tag)
    if parsed is None:
        return [f"bad tag {tag}"]
    major, minor, patch = parsed
    version = f"{major}.{minor}.{patch}"
    stage = gate_stage_for_tag(tag)
    if stage is None:
        if (major, minor) in ((0, 0), (0, 1)):
            return errors
        errors.append(f"unknown version {version}: no batch gate mapping")
        return errors
    for path in sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md")):
        errors.extend(_review_file_errors(path))
    if patch > 0:
        branch = f"release/{major}.{minor}"
        on_branch = _branch_contains(root, repo, branch, commit)
        on_main = _branch_contains(root, repo, "main", commit)
        if not on_branch or on_main:
            errors.append((f"{version} must come from release/{major}.{minor}: main already has half of the next version"))
    gate_errs = gate_passed_errors(root, stage, commit, repo)
    if patch == 0:
        errors.extend(gate_errs)
    else:
        errors.extend(e for e in gate_errs if not e.startswith("changed after the gate: ") and not e.startswith("cannot fetch candidate ")
                      and not e.startswith("cannot compare "))
    cand, _ = _gate_candidate(root, stage)
    if not cand:
        return errors
    reviews = sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md"))
    parsed = [_parse_review(_read_acceptance(p)[0] or "", p) for p in reviews]
    rel_errors, _section_errors = _acceptance_errors(root, stage, cand, parsed, False)
    errors.extend(rel_errors)
    _real_clock_ok(root, commit, cand, version, patch, major, minor, errors)
    return errors
DRILL_FILES = { "1": ("P15-X27", "tests/consumer/tests/doors.rs"), "2A": ("P15-B29", "tests/consumer/tests/extra.rs"),
    "2B": ("P15-X28", "tests/consumer/tests/files_2b.rs"),
    "3": ("P15-X29", "tests/consumer/tests/outside_3.rs"),
    "4": ("P15-X30", "tests/consumer/tests/channel_4.rs"),
}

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
from gate_ci import BIG, B_ONLY_SCENES, EXCLUDED_FILES, EXCLUDED_PREFIXES, GATE_SELFTEST_CLASSES, GATE_STAGE_BY_VERSION, JOBS_PARITY, J_DUE_COUNTS, PACKAGES, PROGRESSIVE_ROWS, REAL_EVIDENCE_FILES, RESULT_LABELS, SKIP_PARITY, SMALL, STAGES_ORDER, STAGE_FILES, STAGE_RANK, UX_BY_STAGE, _AUDIT_MOD, _audit_mod, _display_name, _eval_runner, _github_expressions, _has_secret_usage, _if_value, _job_blocks, _job_matrix_oses, _job_parts, _live_guard, _main_guarded, _nightly_jobs, _parity_inspect, _parse_tag, _parse_yaml_list, _run_contains, _secret_names, _steps, _strip_yaml_comments, _toml, assign_slots, check_jobs_run, ci_jobs, compare_exports, compare_hosted, feature_tree, main_proof_errors, nextest_fail_fast_errors, normalize_ci, provenance_errors, requeue_after_removal, route_table, run_nextest, secrets_reachable, testkit_errors, unchanged_errors, watch_offline
from gate_plan import JUDGE_V1_SAMPLE, _BOOTSTRAP_CACHE, _REPO_OVERRIDE, _artifact_id, _bootstrap_module, _ca_manifest, _commit_of, _due, _due_scenes, _field_valid, _fn_matches, _gh, _gh_api, _gh_api_result, _gh_bytes, _is_pass, _issue_lookup, _items_of, _jobs_due, _judge_due, _load_artifacts_mapping, _load_result, _meta_common, _meta_json_text, _meta_load, _meta_raw_text, _model_recorded, _normalize_model, _parse_review, _parse_slowdown, _prog_matches, _progressive_due, _read_acceptance, _repo_name, _review_file_errors, _section_value, _sections_ok, _session_record_for, _stage_index, _stage_review_cards, _step_for_name, _task_cards, _validate_jobs, _validate_jobs_rows, _validate_judge, gate_stage_for_tag, job_manifest, progressive_manifest, report_step_errors, set_repo_override
from gate_steps1 import _ca_marker_states, _entries_state, _ev_step1, _ev_step2, _ev_step3, _ev_step4, _ev_step5, _ev_step6, _ev_step7, _parse_test_log, _parse_test_log_entries, _progressive_raw_states, _raw_stage_evidence, _raw_text_status, _scene_due_cases
from gate_steps2 import _disclosed_suites, _ev_pending_gate, _ev_step9, _mutant_critical, _mutant_verdict_errors, _no_mutants_messages, _not_run_disclosure, _parse_finish_runs, _raw_row_passed, _verdicts_doc, _verdicts_entries, _verdicts_map, fin_run_pass
from gate_cli import _expand_tokens, _last_nightly_segment, _parse_duration_seconds, _print_errors, _record_not_run, _record_note_value, _record_notes, _run_recorded, _utc_now, artifact_id_command, cheap_steps_errors, due_python_command, main, outer_eval_lines, record_command, selftest_command, session_record_command
