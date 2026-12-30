import importlib.util
import argparse
import collections
import datetime
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import zipfile
GATE_SELFTEST_CLASSES = ("GateAndBreakChecks", "X45FixForwardChecks", "X45ReviewFixChecks", "X56BatchGateChecks")

def selftest_command(argv):
    selectors = list(argv) or list(GATE_SELFTEST_CLASSES)
    root = pathlib.Path(__file__).resolve().parent.parent
    tests = root / "tools" / "tests" / "test_checks.py"
    if not tests.is_file():
        print(f"selftest: no {tests}", file=sys.stderr)
        return 1
    return subprocess.run([sys.executable, "-I", str(tests), *selectors], cwd=root).returncode
# 自测只用标准库，不加载 gate_*；只拷 gate.py 的旧测试也要能跑。
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--selftest":
    sys.exit(selftest_command(sys.argv[2:]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from gate_ci import (J_DUE_COUNTS, JOBS_PARITY, PROGRESSIVE_ROWS, STAGES_ORDER, STAGE_FILES, STAGE_RANK,
    _audit_mod, _parity_inspect, _parse_tag, _run_contains, _strip_yaml_comments, assign_slots, check_jobs_run, ci_jobs,
    compare_exports, compare_hosted, feature_tree, main_proof_errors, nextest_fail_fast_errors, provenance_errors,
    requeue_after_removal, route_table, run_nextest, secrets_reachable, testkit_errors, unchanged_errors,
    watch_offline, PACKAGES, BIG, SMALL, SKIP_PARITY, _AUDIT_MOD, _toml, _job_blocks, normalize_ci,
    _eval_runner, _display_name, _nightly_jobs, _steps, _job_parts, _github_expressions, _if_value,
    _live_guard, _main_guarded, _has_secret_usage, _secret_names, _parse_yaml_list, _job_matrix_oses,
    UX_BY_STAGE, RESULT_LABELS, EXCLUDED_PREFIXES, EXCLUDED_FILES, B_ONLY_SCENES, REAL_EVIDENCE_FILES
)
from gate_plan import (JUDGE_V1_SAMPLE, _commit_of, _disclosed_suites, _due, _due_scenes, _gh_api_result, _is_pass,
    _issue_lookup, _load_result, _meta_json_text, _meta_load, _parse_review, _read_acceptance, _repo_name,
    _review_file_errors, _scene_due_cases, _sections_ok, _stage_index, _validate_jobs_rows, report_step_errors,
    set_repo_override, _items_of, _gh, _gh_bytes, _REPO_OVERRIDE, _gh_api, _load_artifacts_mapping,
    _artifact_id, _step_for_name, _task_cards, _stage_review_cards, _section_value, _field_valid,
    _normalize_model, _model_recorded, _session_record_for, _judge_due, _validate_judge, _parse_slowdown,
    _meta_common, _meta_raw_text, _prog_matches, _fn_matches, _raw_text_status, _not_run_disclosure
)
from gate_release import (DRILL_FILES, _branch_contains, _ensure_commit, _gate_candidate,
    _git, _git_text, packaged_paths, tree_digest, digest_lines, _has_commit, _expected_gate_app, _accepted_status
)
from gate_steps2 import (_mutant_verdict_errors, _step9_ca_row, _step9_finish, _step9_j14_row, _step9_j16_row,
    _step9_judge, _step9_reg_rows, _step9_reg_suites, _step9_regular_row, _verdicts_doc, _verdicts_map,
    fin_run_pass, _raw_row_passed, _parse_finish_runs, _mutant_critical
)
from gate_steps1 import (_entries_state, _ev_step1, _ev_step2, _ev_step3, _ev_step4, _ev_step5, _parse_test_log,
    _parse_test_log_entries, _progressive_raw_states, _step6_collect, _step7_baseline_toml, _step7_collect_runs,
    _step7_ux, _ca_marker_states, _no_mutants_messages, _verdicts_entries
)
from gate_result import (_stage_artifacts_map, _stage_evidence_verify, _stage_finish_check, _stage_judge_check,
    _stage_merge_raw, _stage_real_models, _stage_report_tail, _stage_validate_steps
)
from gate_cli import (_build_parser, _cheap_steps_report, _dispatch_other, _expand_tokens, _last_nightly_file,
    _parse_duration_seconds, _print_errors, _record_last_segment, _record_not_run, _record_note_value,
    _record_notes, _utc_now, outer_eval_lines, due_python_command, session_record_command,
    _run_recorded, _last_nightly_segment
)

GATE_STAGE_BY_VERSION = { (0, 2): "1", (0, 3): "2B", (0, 4): "3", (0, 5): "4", (1, 0): "A", }

_BOOTSTRAP_CACHE = {}

def _bootstrap_module(root):
    path = pathlib.Path(root) / "docs/proposals/p15/bootstrap.py"
    if not path.is_file():
        return None
    key = str(path.resolve())
    if key in _BOOTSTRAP_CACHE:
        return _BOOTSTRAP_CACHE[key]
    try:
        spec = importlib.util.spec_from_file_location("p15_bootstrap", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception:
        mod = None
    _BOOTSTRAP_CACHE[key] = mod
    return mod

def progressive_manifest(root):
    mod = _bootstrap_module(root)
    if mod is not None:
        try:
            return mod.progressive_manifest()
        except Exception:
            return None
    return None

def job_manifest(root):
    mod = _bootstrap_module(root)
    if mod is not None:
        try:
            return mod.job_manifest("")
        except Exception:
            return None
    return None

def gate_stage_for_tag(tag):
    parsed = _parse_tag(tag)
    if parsed is None:
        return None
    major, minor = parsed[0], parsed[1]
    stage = GATE_STAGE_BY_VERSION.get((major, minor))
    if (major, minor) == (1, 0):
        stage = "A" if "-" in tag else "B"
    return stage

def _ca_manifest(root=None):
    mod = _bootstrap_module(root) if root is not None else None
    jobs = getattr(mod, "JOBS", None) if mod is not None else None
    out = {}
    if isinstance(jobs, dict):
        idx = 0
        for stage in STAGES_ORDER:
            if stage not in jobs:
                continue
            for group in jobs.get(stage) or ():
                idx += 1
                jid = f"J{idx:02d}"
                for token in str(group).split():
                    if not re.fullmatch(r"CA\d{2}", token):
                        continue
                    first, owners = out.get(token, (stage, []))
                    if 0 <= _stage_index(stage) < _stage_index(first):
                        first = stage
                    if jid not in owners:
                        owners.append(jid)
                    out[token] = (first, owners)
    if not out:
        out = {f"CA{i:02d}": ("2B", []) for i in range(1, 9)}
    return out

def _jobs_due(stage, root=None):
    due = []
    rows = job_manifest(root) if root is not None else None
    ordered = []
    if rows:
        for row in rows:
            if _due(stage, str(row.get("first_due") or "")):
                jid = str(row.get("id") or "")
                if jid and jid not in ordered:
                    ordered.append(jid)
    if ordered:
        for jid in ordered:
            due.append((jid, "job"))
    else:
        n = J_DUE_COUNTS.get(stage, 0)
        for i in range(1, n + 1):
            due.append(("J%02d" % i, "job"))
    for cid, (first, _owners) in sorted(_ca_manifest(root).items()):
        if _due(stage, str(first or "")):
            due.append((cid, "job"))
    return due

def _progressive_due(stage, root=None):
    wanted = []
    rows = progressive_manifest(root) if root is not None else None
    if rows:
        for row in rows:
            if not _due(stage, str(row.get("first_due") or "")):
                continue
            selector = str(row.get("selector") or "")
            path = str(row.get("file") or "")
            systems = row.get("systems") or []
            groups = row.get("groups") or []
            for sysname in systems:
                for group in groups:
                    wanted.append((selector, path, str(sysname), str(group)))
        return wanted
    for selector, first, author, target, systems, groups in PROGRESSIVE_ROWS:
        if not _due(stage, first):
            continue
        if target.endswith(".py"):
            path = target
        else:
            path = "tests/" + target + "/tests/outer_" + author.lower() + ".rs"
        for sysname in systems.split():
            for group in groups.split():
                wanted.append((selector, path, sysname, group))
    return wanted

def _validate_jobs(jobs_doc, stage, candidate, root=None):
    errors = []
    due_lines = []
    pending_lines = []
    expected_pkg = ""
    expected_crit = ""
    jobs = []
    if not isinstance(jobs_doc, dict):
        return ["jobs: no result"], due_lines, pending_lines, "", ""
    jc = _commit_of(jobs_doc)
    if candidate and jc != candidate:
        errors.append("jobs: result is for another commit")
    if jobs_doc.get("result") is not None and not _is_pass(jobs_doc.get("result")):
        errors.append(f"jobs: {jobs_doc.get('message') or jobs_doc.get('result')}")
    expected_pkg = str(jobs_doc.get("package") or "")
    expected_crit = str(jobs_doc.get("criteria") or "")
    if not expected_pkg:
        errors.append("jobs: missing package")
    if not expected_crit:
        errors.append("jobs: missing criteria")
    raw_jobs = jobs_doc.get("jobs")
    if not isinstance(raw_jobs, list):
        errors.append("jobs: no rows")
        return errors, due_lines, pending_lines, expected_pkg, expected_crit
    if len(raw_jobs) == 0:
        errors.append("jobs: 0 rows")
        return errors, due_lines, pending_lines, expected_pkg, expected_crit
    row_errors, _due, _pending, expected_pkg, expected_crit, jobs, packages, criteria, seen = _validate_jobs_rows(raw_jobs, candidate, expected_pkg, expected_crit, stage, root)
    errors.extend(row_errors)
    due_lines.extend(_due); pending_lines.extend(_pending)
    if len(packages) > 1:
        errors.append("same commit with another package")
    if len(criteria) > 1:
        errors.append("criteria version changed")
    for want_id, kind in _jobs_due(stage, root):
        if kind == "job":
            row = next((r for r in jobs if not r.get("selector") and (str(r.get("id") or "") == want_id)), None)
            if row is None:
                errors.append(f"{want_id}: no result")
            elif _is_pass(row.get("status")):
                due_lines.append((want_id, row))
            elif (want_id == "J16" and row.get("authorized") is False and row.get("disclosed")
                  and str(row.get("status")).strip().lower() in ("not run", "not_run", "missing")):
                pending_lines.append((want_id, row))
            else:
                errors.append(f"{want_id}: {row.get('status') or 'no result'}")
    seen_job_ids = set()
    for row in jobs:
        if row.get("selector"):
            continue
        rid = str(row.get("id") or "")
        if rid in seen_job_ids:
            errors.append(f"{rid}: duplicate result")
        seen_job_ids.add(rid)
    wanted = _progressive_due(stage, root)
    wanted_keys = {(s, sysname, grp) for s, _path, sysname, grp in wanted}
    for selector, path, sysname, grp in wanted:
        row = seen.get((selector, sysname, grp))
        if row is None:
            errors.append(f"{selector}/{sysname}/{grp}: no result")
        elif row.get("file") and row.get("file") != path:
            errors.append(f"{selector}/{sysname}/{grp}: wrong file")
        elif _is_pass(row.get("status")):
            due_lines.append((f"{selector}/{sysname}/{grp}", row))
        else:
            errors.append(f"{selector}/{sysname}/{grp}: {row.get('status') or 'no result'}")
    for key, row in seen.items():
        if key == "_jobs":
            continue
        if key not in wanted_keys:
            errors.append(f"{key[0]}/{key[1]}/{key[2]}: not due")
    return errors, due_lines, pending_lines, expected_pkg, expected_crit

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

def _stage_nightly_check(root, repo, candidate, add):
    if repo:
        data, nerr = _gh_api_result(root, "actions/workflows/nightly.yml/runs?per_page=100")
        if nerr: add(1, f"nightly: query failed: {nerr}")
        elif not isinstance(data, dict) or not isinstance(data.get("workflow_runs"), list) or not data.get("workflow_runs"):
            add(1, "nightly: no result")
        else:
            runs = [r for r in data["workflow_runs"] if isinstance(r, dict)]
            completed = [r for r in runs if str(r.get("status") or "completed").strip().lower() == "completed" and str(r.get("conclusion") or "").strip()]
            candidate_runs = [r for r in runs if candidate and str(r.get("head_sha") or "") == candidate]
            cand_completed = sorted([r for r in candidate_runs if r in completed], key=lambda r: str(r.get("updated_at") or r.get("created_at") or ""), reverse=True)
            if not candidate_runs or not cand_completed: add(1, f"nightly has not run on {candidate[:7] or candidate}")
            elif str(cand_completed[0].get("conclusion") or "").strip().lower() != "success":
                add(1, f"nightly is red since {str(cand_completed[0].get('head_sha') or candidate)[:7]}")

def _stage_jobs_check(stage_dir, stage, candidate, root, raw_docs, loaded, judge_doc, add):
    jobs_doc = None
    jobs_path = stage_dir / "jobs.json"
    jobs_summary = None
    raw_jobs = "jobs.json" in raw_docs
    if raw_jobs:
        jobs_doc, _ = raw_docs["jobs.json"]
        loaded["jobs.json"] = (jobs_doc, "")
        if jobs_path.is_file():
            jobs_summary, _ = _load_result(jobs_path)
    elif jobs_path.is_file():
        jobs_doc, _ = _load_result(jobs_path)
        loaded["jobs.json"] = (jobs_doc, "")
        if jobs_doc is None:
            add(9, "jobs: no result")
    elif isinstance(judge_doc, dict) and isinstance(judge_doc.get("jobs"), list):
        jobs_doc = {"commit": candidate, "package": judge_doc.get("package") or "pkg", "criteria": judge_doc.get("criteria") or "criteria", "jobs": judge_doc.get("jobs")}
    if jobs_doc is not None:
        jerrs, due_lines, pending_lines, pkg, crit = _validate_jobs(jobs_doc, stage, candidate, root)
        for e in jerrs:
            add(9, e)
        if raw_jobs and isinstance(jobs_summary, dict) and jerrs:
            srows = jobs_summary.get("jobs") if isinstance(jobs_summary.get("jobs"), list) else []
            spass = (_is_pass(jobs_summary.get("result")) if "result" in jobs_summary
                     else bool(srows) and all(isinstance(x, dict) and _is_pass(x.get("status")) for x in srows))
            if spass:
                add(9, "jobs: summary JSON says pass but raw output failed")
                add(9, "jobs.json: summary disagrees with raw log")
            elif isinstance(jobs_summary, dict) and "result" in jobs_summary and not _is_pass(jobs_summary.get("result")) and not jerrs:
                add(9, "jobs.json: summary disagrees with raw log")
        if isinstance(judge_doc, dict):
            jpkg = str(judge_doc.get("package") or "")
            jcrit = str(judge_doc.get("criteria") or "")
            if jpkg and pkg and jpkg != pkg:
                add(9, "jobs: package differs from judge-all")
            if jcrit and crit and jcrit != crit:
                add(9, "jobs: criteria differs from judge-all")
    else:
        due_lines, pending_lines, pkg, crit = [], [], "", ""
        if stage != "0":
            add(9, "jobs: no result")
    return due_lines, pending_lines, pkg, crit

def _stage_result_errors(root, stage):
    root = pathlib.Path(root)
    stage_dir = root / "target" / "gate" / stage
    docs_dir = root / "docs" / "gates"
    errors = []
    errors_by_step = collections.defaultdict(list)
    not_due_lines = []
    def add(step, msg):
        if msg and msg not in errors_by_step[step]:
            errors_by_step[step].append(msg)
    repo, candidate, loaded, due_scenes, raw_docs, raw_errors, raw_not_due, _raw_test_status = _stage_sources(root, stage, stage_dir, add)
    _stage_merge_raw(stage_dir, candidate, loaded, due_scenes, raw_docs, raw_errors, raw_not_due, add, not_due_lines)
    _stage_validate_steps(root, stage, stage_dir, raw_docs, loaded, candidate, add, not_due_lines)
    _stage_finish_check(stage_dir, stage, candidate, raw_docs, loaded, add)
    judge_doc = _stage_judge_check(stage_dir, stage, candidate, root, raw_docs, loaded, add)
    due_lines, pending_lines, pkg, crit = _stage_jobs_check(
        stage_dir, stage, candidate, root, raw_docs, loaded, judge_doc, add)
    artifacts_mapping = _stage_artifacts_map(stage_dir, add)
    real_verified = _stage_evidence_verify(root, stage_dir, stage, repo, candidate, loaded, artifacts_mapping, add)
    _stage_nightly_check(root, repo, candidate, add)
    _stage_reviews(root, stage, docs_dir, candidate, add)
    real_line = _stage_real_models(stage_dir, candidate, real_verified, add)
    ordered = []
    for step in sorted(errors_by_step):
        for msg in errors_by_step[step]:
            ordered.append(f"step {step}: {msg}")
    return ordered, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded, stage_dir

def _stage_reviews(root, stage, docs_dir, candidate, add):
    reviews = []
    if docs_dir.is_dir():
        for path in sorted(docs_dir.glob(f"{stage}-review-*.md")):
            for e in _review_file_errors(path):
                add(10, e)
            text, rerr = _read_acceptance(path)
            rev = _parse_review(text or "", path)
            rev["path_str"] = str(path.relative_to(root))
            reviews.append(rev)
    review_errors, section_errors = _acceptance_errors(root, stage, candidate, reviews, True)
    for name in section_errors:
        add(8, f"{name}: no result")
    for msg in review_errors:
        add(10, msg)

def _stage_sources(root, stage, stage_dir, add):
    repo = _repo_name(root)
    if not repo:
        add(0, "github repository is not configured (GH_REPO/GITHUB_REPOSITORY)")
    candidate = ""
    cand_doc, _ = _load_result(stage_dir / "candidate.json")
    if cand_doc:
        candidate = _commit_of(cand_doc)
    loaded = {}
    for sysname in ("linux", "macos", "windows"):
        path = stage_dir / f"{sysname}.json"
        doc, text = _load_result(path)
        loaded[path.name] = (doc, text)
        if not candidate and doc:
            candidate = _commit_of(doc)
    if not candidate:
        for path in sorted(stage_dir.glob("*.meta.json")):
            doc = _meta_load(path) if "_meta_load" in globals() else None
            if doc and _commit_of(doc):
                candidate = _commit_of(doc)
                break
    if not candidate:
        for path in sorted(stage_dir.glob("*")):
            if path.is_file() and path.suffix in (".json", ".txt"):
                doc, _ = _load_result(path)
                if doc and _commit_of(doc):
                    candidate = _commit_of(doc)
                    break
    due_scenes = _due_scenes(root, stage)
    raw_docs, raw_errors, raw_not_due, raw_test_status = _raw_stage_evidence(root, stage_dir, stage, candidate)
    return repo, candidate, loaded, due_scenes, raw_docs, raw_errors, raw_not_due, raw_test_status

def stage_report(root, stage):
    root = pathlib.Path(root)
    errors, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded, stage_dir = _stage_result_errors(root, stage)
    if errors:
        return errors, None
    lines = [ "Result: pass", f"Commit: {candidate}", f"Candidate: {candidate}", f"Batch: {stage}", f"Package: {pkg}", f"Criteria: {crit}", ]
    for step in range(1, 11):
        parts = []
        if step == 1:
            names = ["linux.json", "macos.json", "windows.json"]
        elif step in STAGE_FILES:
            names = list(STAGE_FILES[step])
            if step == 3 and _due(stage, "2A"):
                names.append("daily.json")
        elif step == 8:
            names = []
        elif step == 9:
            names = [f"finish-{stage}.json", "judge-all.json"]
            if (stage_dir / "jobs.json").is_file():
                names.append("jobs.json")
        elif step == 10:
            names = []
        else:
            names = []
        for name in names:
            path = stage_dir / name
            if not path.is_file() and name not in loaded:
                continue
            doc, _ = loaded.get(name, _load_result(path))
            run = ""
            art = ""
            if isinstance(doc, dict):
                run = str(doc.get("run") or doc.get("run_id") or "")
                if run:
                    run = f" run {run}"
                if doc.get("artifact"):
                    art = f" artifact {doc.get('artifact')}"
            parts.append(f"{name}{run}{art}")
        if step in (8, 10):
            reviews = sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md"))
            for p in reviews:
                parts.append(str(p.relative_to(root)))
        if parts:
            lines.append(f"step {step}: " + "; ".join(parts))
    lines = _stage_report_tail(lines, root, stage, stage_dir, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded)
    out = root / "docs" / "gates" / f"{stage}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [], out

def _ev_step6(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 6 mutants 8 shards (cargo-mutants --shard 0/8 .. 7/8)
    shard_metas = [stage_dir / f"step6-shard-{i}.meta.json" for i in range(0, 8)]
    if any(p.is_file() for p in shard_metas):
        survivors, mut_ok, mut_msgs, mut_runs = _step6_collect(
            root, stage, stage_dir, candidate, errors, shard_metas)
        for msg in _mutant_verdict_errors(root, stage, survivors):
            mut_ok = False
            mut_msgs.append(msg)
        docs["mutants.json"] = ({ "commit": candidate, "run": mut_runs[0] if mut_runs else "", "result": "pass" if mut_ok else "fail",
            "message": "; ".join(mut_msgs)[-1500:],
            "survivors": survivors,
        }, "")

def _ev_step7(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 7 perf 3 runs
    perf_metas = [stage_dir / f"step7-perf-{i}.meta.json" for i in range(1, 4)]
    if any(p.is_file() for p in perf_metas):
        perf_runs, perf_ok, perf_msg, perf_logs, perf_run_ids = _step7_collect_runs(stage_dir, candidate, errors)
        med = {}
        if perf_runs:
            keys = set().union(*(d.keys() for d in perf_runs))
            for k in sorted(keys):
                vals = sorted(d[k] for d in perf_runs if k in d)
                if vals:
                    med[k] = vals[len(vals) // 2]
        baseline_note, baseline_missing, slowdown, reason, perf_ok = _step7_baseline(
            root, stage, med, perf_ok, perf_msg)
        ux, observations, ux_ok = _step7_ux(stage, perf_logs)
        if not ux_ok:
            perf_ok = False
        docs["perf.json"] = ({ "commit": candidate, "run": perf_run_ids[0] if perf_run_ids else "", "result": "pass" if perf_ok else "fail",
            "message": "; ".join(perf_msg)[-2000:],
            "slowdown_percent": slowdown,
            "baseline": baseline_note,
            "baseline_missing": baseline_missing,
            "reason": reason,
            "metrics": med,
            "ux": ux,
            "observations": observations,
        }, "")

def _step7_baseline(root, stage, med, perf_ok, perf_msg):
    prev_map = {"1": None, "2A": "1", "2B": "2A", "3": "2B", "4": "3", "A": "4", "B": "A"}
    prev_batch = prev_map.get(stage)
    baseline_note = "没有基线"
    baseline_missing = True
    slowdown = None
    reason = ""
    lines_toml = pathlib.Path(root) / "docs" / "perf" / "lines.toml"
    if prev_batch is not None and lines_toml.is_file():
        perf_ok, baseline_note, baseline_missing, slowdown, reason = _step7_baseline_toml(
            stage, med, prev_batch, lines_toml, perf_ok, perf_msg)
    return baseline_note, baseline_missing, slowdown, reason, perf_ok

def _raw_stage_evidence(root, stage_dir, stage, candidate):
    docs = {}
    errors = []
    not_due = []
    test_status = {"linux": {}, "macos": {}, "windows": {}}
    prog_status = {"linux": {}, "macos": {}, "windows": {}}
    ca_marker = {"linux": {}, "macos": {}, "windows": {}}
    pending_gate = []
    if not stage_dir.is_dir():
        return docs, errors, not_due, test_status
    if (pathlib.Path(root) / "docs" / "proposals" / "p15").is_dir() and _bootstrap_module(root) is None:
        errors.append((1, "bootstrap manifest unreadable"))
    if (pathlib.Path(root) / "docs" / "proposals" / "p15").is_dir() and progressive_manifest(root) is None:
        errors.append((1, "progressive manifest unreadable"))
    ctx = {"docs": docs, "errors": errors, "not_due": not_due, "test_status": test_status, "prog": prog_status, "ca": ca_marker, "pending_gate": pending_gate}
    _ev_step1(root, stage_dir, stage, candidate, ctx)
    _ev_step2(root, stage, stage_dir, candidate, ctx)
    _ev_step3(stage, stage_dir, candidate, ctx)
    _ev_step4(stage_dir, candidate, ctx)
    _ev_step5(stage_dir, candidate, ctx)
    _ev_step6(root, stage, stage_dir, candidate, ctx)
    _ev_step7(root, stage, stage_dir, candidate, ctx)
    _ev_step9(root, stage, stage_dir, candidate, ctx)
    _ev_pending_gate(stage, ctx)
    return docs, errors, not_due, test_status

def _ev_pending_gate(stage, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    pending_gate = ctx["pending_gate"]
    if pending_gate and isinstance(docs.get("linux.json"), tuple):
        linux_doc = docs["linux.json"][0]
        scenes = linux_doc.setdefault("scenes", {})
        base_step1 = linux_doc.get("result") == "pass"
        def step_result(num):
            if num == 1:
                present = [docs.get(f"{s}.json", (None, ""))[0] for s in ("linux", "macos", "windows")]
                present = [d for d in present if isinstance(d, dict) and d]
                if present:
                    return "pass" if all(d.get("result") == "pass" for d in present) else "fail"
                return "pass" if base_step1 else "fail"
            if num == 9:
                f = docs.get(f"finish-{stage}.json", ({}, ""))[0]
                j = docs.get("judge-all.json", ({}, ""))[0]
                fin_ok = stage in ("A", "B") or (isinstance(f, dict) and f.get("result") == "pass")
                return "pass" if (fin_ok and isinstance(j, dict) and j.get("result") == "pass") else "fail"
            mapping = {2: "drill.json", 3: "usability.json", 4: "audit.json", 5: "coverage.json", 6: "mutants.json", 7: "perf.json"}
            name = mapping.get(num)
            d = docs.get(name, ({}, ""))[0] if name else None
            return "pass" if isinstance(d, dict) and d.get("result") == "pass" else "fail"
        for sid, _fn, where in pending_gate:
            try:
                num = int(where.split(":", 1)[1])
            except ValueError:
                num = 0
            state = step_result(num)
            scenes[sid] = state
            if state != "pass":
                linux_doc["result"] = "fail"
                errors.append((1, f"{sid}: gate:{num} is not pass"))

def _ev_step9(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 9 finish, judge-all, regression, jobs from raw step1 tests
    _step9_finish(stage_dir, stage, candidate, errors, docs)
    judge_doc = _step9_judge(stage_dir, stage, candidate, errors)
    if judge_doc is not None:
        docs["judge-all.json"] = (judge_doc, "")
    reg_rows, reg_present, reg_ok, reg_not_run = _step9_reg_rows(root, stage_dir, candidate, judge_doc, errors)
    _step9_reg_suites(root, stage_dir, candidate, judge_doc, docs, reg_rows, reg_present, reg_ok, reg_not_run)
    disclosed = _disclosed_suites(root)
    _step9_jobs_rows(root, stage, stage_dir, candidate, ctx, judge_doc, errors, disclosed, docs)

def _step9_jobs_rows(root, stage, stage_dir, candidate, ctx, judge_doc, errors, disclosed, docs):
    test_status = ctx["test_status"]
    prog_status, ca_marker = ctx["prog"], ctx["ca"]
    any_tests = any(test_status.get(s) for s in ("linux", "macos", "windows"))
    if not (any_tests or any((stage_dir / n).is_file() for n in ("step9-j16.meta.json",))):
        return
    jobs_rows = []
    package = ""
    criteria = ""
    if isinstance(judge_doc, dict):
        package = str(judge_doc.get("package") or "")
        criteria = str(judge_doc.get("criteria") or "")
    rows_manifest = job_manifest(root) or []
    by_id = {}
    for row in rows_manifest:
        by_id.setdefault(str(row.get("id") or ""), []).append(row)
    for jid, _kind in _jobs_due(stage, root):
        if jid.startswith("CA"):
            jobs_rows.append(_step9_ca_row(jid, candidate, package, criteria, ca_marker, test_status))
            continue
        parts = by_id.get(jid) or []
        if jid == "J16":
            row = _step9_j16_row(root, stage_dir, candidate, errors, disclosed)
        elif jid == "J14":
            row = _step9_j14_row(parts, candidate, package, criteria, test_status)
        else:
            row = _step9_regular_row(jid, parts, candidate, package, criteria, test_status)
        row.update({"commit": candidate, "package": package, "criteria": criteria, "step": "9"})
        if jid != "J16":
            row.setdefault("authorized", True)
            row.setdefault("disclosed", False)
        jobs_rows.append(row)
    if isinstance(judge_doc, dict):
        for row in judge_doc.get("jobs", []) if isinstance(judge_doc.get("jobs"), list) else []:
            if isinstance(row, dict) and row.get("id") in [r.get("id") for r in jobs_rows]:
                continue
            if isinstance(row, dict):
                jobs_rows.append(row)
    due_prog = _progressive_due(stage, root)
    for selector, path, sysname, group in due_prog:
        states = prog_status.get(sysname, {})
        if (selector, group) not in states:
            continue
        status = states[(selector, group)]
        jobs_rows.append({"kind": "progressive", "selector": selector, "file": path, "system": sysname, "group": group, "status": status,
                          "commit": candidate, "package": package, "criteria": criteria, "step": "9"})
    docs["jobs.json"] = ({"commit": candidate, "package": package, "criteria": criteria, "jobs": jobs_rows}, "")

def record_command(args):
    batch = os.environ.get("BATCH", "").strip()
    stage_dir = pathlib.Path(args.stage_dir) if args.stage_dir else None
    if stage_dir is None:
        if not batch or batch == "none":
            print("record needs BATCH or --dir", file=sys.stderr)
            return 2
        stage_dir = pathlib.Path("target") / "gate" / batch
    if not batch:
        batch = stage_dir.name
    commit = os.environ.get("GITHUB_SHA") or os.environ.get("GITHUB_COMMIT") or ""
    run_id = os.environ.get("GITHUB_RUN_ID") or ""
    if args.due_from:
        if batch in STAGES_ORDER and args.due_from in STAGES_ORDER:
            if STAGES_ORDER.index(batch) < STAGES_ORDER.index(args.due_from):
                print(f"not due before batch {args.due_from}")
                return 0
    for need in args.need:
        raw = str(need).replace("{batch}", batch)
        path, _sep, card = raw.rpartition(":")
        if not _sep:
            path, card = raw, ""
        if not pathlib.Path(path).exists():
            print(f"没有 {path}，等 {card}")
            return 0
    command = [str(x) for x in (args.command or [])]
    if command and command[0] == "--":
        command = command[1:]
    if args.drill:
        if batch in DRILL_FILES:
            card, relfile = DRILL_FILES[batch]
            entries = [(card, relfile)]
        elif batch in ("A", "B"):
            entries = [DRILL_FILES[k] for k in ("1", "2A", "2B", "3", "4")]
        else:
            print(f"没有扩展示例，等 P15-X27")
            return 0
        if not pathlib.Path("tests/consumer/Cargo.toml").exists():
            card = entries[0][0]
            print(f"没有 tests/consumer/Cargo.toml，等 {card}")
            return 0
        tests = []
        for card, relfile in entries:
            if not pathlib.Path(relfile).exists():
                print(f"没有 {relfile}，等 {card}")
                return 0
            tests.append(pathlib.Path(relfile).stem)
        command = [sys.executable, "-I", str(pathlib.Path(__file__).with_name("gate_audit.py")),
                   "run-drill", "--", "cargo", "nextest", "run", "--manifest-path", "tests/consumer/Cargo.toml"]
        command += [x for t in tests for x in ("--test", t)]
    if args.last_segment:
        rc = _record_last_segment(stage_dir, args, commit, _last_nightly_segment)
        if rc is not None:
            return rc
    if args.not_run:
        _record_not_run(stage_dir, args, commit, run_id)
        return 0
    name = args.name or f"step{args.step}"
    notes = _record_notes(args)
    if not command:
        print("record needs a command", file=sys.stderr)
        return 2
    timeout_seconds = _parse_duration_seconds(args.timeout)
    token_map = {"dir": str(stage_dir).replace("\\", "/"), "batch": batch}
    if args.repeat and args.repeat > 1:
        for i in range(1, args.repeat + 1):
            tm = dict(token_map)
            tm["i"] = i
            tm["shard"] = i
            _run_recorded(command, stage_dir, f"{name}-{i}", args.step, commit, run_id, timeout_seconds, notes, tm, args.split)
        return 0
    tm = dict(token_map)
    tm["i"] = 1
    tm["shard"] = 1
    _run_recorded(command, stage_dir, name, args.step, commit, run_id, timeout_seconds, notes, tm, args.split)
    return 0

def artifact_id_command(args):
    stage_dir = pathlib.Path(args.dir) if args.dir else pathlib.Path("target") / "gate" / args.stage
    if not stage_dir.is_dir():
        return 0
    repo = args.repo or _repo_name(".")
    if not repo:
        print("artifact-id: GH_REPO is not set", file=sys.stderr)
        return 1
    target_name = f"gate-{args.stage}"
    aid = None
    for page in range(1, 21):
        proc = subprocess.run( ["gh", "api", f"repos/{repo}/actions/runs/{args.run}/artifacts?per_page=100&page={page}"], capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stderr, file=sys.stderr)
            return 1
        try:
            doc = json.loads(proc.stdout)
        except ValueError as exc:
            print(f"artifact-id: bad JSON: {exc}", file=sys.stderr)
            return 1
        for art in doc.get("artifacts", []) if isinstance(doc, dict) else []:
            if isinstance(art, dict) and art.get("name") == target_name:
                aid = art.get("id")
                break
        if aid is not None or not isinstance(doc, dict) or len(doc.get("artifacts", [])) < 100:
            break
    if aid is None:
        print(f"artifact {target_name} not found after upload", file=sys.stderr)
        return 1
    mapping = {}
    for path in sorted(stage_dir.rglob("*")):
        if path.is_file() and path.name != "artifacts.json":
            mapping[str(path.relative_to(stage_dir)).replace("\\", "/")] = aid
    (stage_dir / "artifacts.json").write_text( json.dumps(mapping, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0

def _dispatch_command(a):
    if a.cmd == "record":
        return record_command(a)
    if a.cmd == "artifact-id":
        return artifact_id_command(a)
    if a.cmd == "cheap-steps":
        errs = cheap_steps_errors(a.root, a.stage)
        _print_errors(errs)
        return 1 if errs else 0
    if a.cmd == "release-check":
        if a.repo:
            set_repo_override(a.repo)
        errors = release_errors(a.root, a.tag, a.commit, a.repo)
        _print_errors(errors)
        return 1 if errors else 0
    if a.cmd == "fetch-candidate":
        if a.repo:
            set_repo_override(a.repo)
        parsed = _parse_tag(a.tag)
        errors = []
        if parsed is None:
            errors.append(f"bad tag {a.tag}")
        else:
            stage = gate_stage_for_tag(a.tag)
            if stage is not None:
                cand, _ = _gate_candidate(a.root, stage)
                if cand:
                    ok_fetch, fetch_reason = _ensure_commit(a.root, a.repo or _repo_name(a.root), cand)
                    if not ok_fetch:
                        errors.append(f"cannot fetch candidate {cand}: {fetch_reason}")
        _print_errors(errors)
        return 1 if errors else 0
    return _dispatch_other(a)

def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw and raw[0] in ("nightly", "audit-merge", "audit-systems"):
        ga = _audit_mod()
        return ga.cli_command(raw[0], raw[1:]) if ga else 2
    if raw and (raw[0] == "--stage" or raw[0] == "stage"):
        return _stage_command(raw)
    a = _build_parser().parse_args(argv)
    return _dispatch_command(a)

def _stage_command(raw):
    sp = argparse.ArgumentParser(description="批门九步核验")
    if raw[0] == "stage":
        sp.add_argument("stage", choices=STAGES_ORDER)
        args_in = raw[1:]
    else:
        sp.add_argument("--stage", required=True, choices=STAGES_ORDER)
        args_in = raw
    sp.add_argument("--root", default=".")
    sa = sp.parse_args(args_in)
    stage = getattr(sa, "stage", None)
    errors, report = stage_report(sa.root, stage)
    _print_errors(errors)
    return 1 if errors else 0

def cheap_steps_errors(root, stage):
    root = pathlib.Path(root)
    stage_dir = root / "target" / "gate" / stage
    if not stage_dir.is_dir():
        return ["step 1: no result"]
    candidate = ""
    for mpath in sorted(stage_dir.glob("step1-*.meta.json")):
        meta = _meta_load(mpath)
        if isinstance(meta, dict) and _commit_of(meta):
            candidate = _commit_of(meta)
            break
    if not candidate:
        for name in ("linux.json", "macos.json", "windows.json"):
            if (stage_dir / name).is_file():
                doc, _ = _load_result(stage_dir / name)
                if isinstance(doc, dict) and _commit_of(doc):
                    candidate = _commit_of(doc)
                    break
    docs, errors, _nd, _ts = _raw_stage_evidence(root, stage_dir, stage, candidate)
    out = _cheap_steps_report(root, stage, stage_dir, candidate, docs, errors)
    ga = _audit_mod()
    errs = ga.step4_errors(root, stage_dir, stage, candidate, docs.get("audit.json", (None, ""))[0])[0] if ga else ()
    for msg in errs:
        text = msg if msg.startswith("step ") else f"step 4: {msg}"
        if text not in out: out.append(text)
    return out

if __name__ == "__main__":
    sys.exit(main())
