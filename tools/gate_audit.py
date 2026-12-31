"""Step 4 audit verdicts, per-system sums and the nightly run manifest (#399)."""
import argparse
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import zipfile

RULE_KEYS = tuple(str(i) for i in range(1, 13))
WALK_NAME = "test_walk_from_nothing_to_delivery"
WALK_BROWSERS = ("chromium", "webkit", "firefox")
WALK_SIZES = ("1280x800", "390x844")
PREVIOUS_GATE = {"2A": "1", "2B": "2A", "3": "2B", "4": "3", "A": "4", "B": "A"}


def _load_nightly():
    path = pathlib.Path(__file__).with_name("gate_nightly.py")
    spec = importlib.util.spec_from_file_location("gate_nightly", str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_N = _load_nightly()
for _name in ("SYSTEMS", "BENIGN", "VIOLATION", "TRACKED_JOBS", "STAGE_RANK", "GIT_ID", "TS_RE",
              "CONCLUSIONS", "STATUSES", "JOB_VALUES", "canon", "_commit_id", "_ts", "_pos_int",
              "_nonneg_int", "_conclusion_ok", "_status_ok", "_section", "_find_entry",
              "_entry_commit_ok", "_verdict_word", "_request_line", "_check_review_item",
              "_job_conclusion", "_job_key", "_is_success", "_merge_job_value", "_review_item_errors",
              "_nightly_review_items", "_nightly_jobs", "_need_walk", "_run_jobs_by_key", "MissingVerdict",
              "_run_is_green", "_last_green_run", "_manifest_jobs_errors", "_check_nightly_run",
              "nightly_errors", "_nightly_from_disk"):
    globals()[_name] = getattr(_N, _name)

def commit_of(doc):
    if not isinstance(doc, dict):
        return ""
    for key in ("commit", "Commit", "candidate", "head_sha", "sha"):
        value = doc.get(key)
        if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", value.strip()):
            return value.strip()
    return ""

def is_new_audit(doc):
    return isinstance(doc, dict) and (isinstance(doc.get("systems"), dict)
                                      or isinstance(doc.get("errors"), list) or any(n in doc for n in SYSTEMS))

def strict_mode(root, stage_dir, doc):
    stage = pathlib.Path(stage_dir)
    if is_new_audit(doc) or (stage / "nightly.json").is_file() or (stage / "verdicts.json").is_file():
        return True
    manual = pathlib.Path(root) / ".github" / "workflows" / "manual.yml"
    if manual.is_file():
        try:
            return "nightly-list" in manual.read_text(encoding="utf-8")
        except OSError:
            return False
    return False

def _sum_errors(system, doc):
    errors = []
    if not isinstance(doc, dict):
        return [f"audit.json: {system}: no result"]
    errs = doc.get("errors")
    if isinstance(errs, list) and errs:
        errors.append(f"audit: {system}: audit failed to run: {errs[0]}")
    elif isinstance(doc.get("error"), str) and doc.get("error"):
        errors.append(f"audit: {system}: audit failed to run: {doc['error']}")
    for key in RULE_KEYS:
        if key not in doc:
            errors.append(f"audit.json: {system}: missing rule {key}")
            continue
        row = doc.get(key)
        if not isinstance(row, dict) or not all(k in row for k in ("bad", "of", "who")):
            errors.append(f"audit.json: {system}: missing rule {key}")
            continue
        bad = row.get("bad")
        of = row.get("of")
        who = row.get("who")
        if not isinstance(bad, int) or isinstance(bad, bool):
            errors.append(f"audit.json: {system}: rule {key}: bad is not a number")
            continue
        if of is not None and not _nonneg_int(of):
            errors.append(f"audit.json: {system}: rule {key}: of is not a number or null")
        if not isinstance(who, list):
            errors.append(f"audit.json: {system}: rule {key}: who is not a list")
            who = []
        if bad != 0:
            detail = ""
            if who:
                first = who[0] if isinstance(who[0], dict) else {}
                detail = f" ({first.get('what') or first.get('file') or canon(who[0])})"
            errors.append(f"audit.json: {system}: rule {key}: bad {bad}{detail}")
    if "needs_review" not in doc:
        errors.append(f"audit.json: {system}: missing needs_review")
    elif not isinstance(doc.get("needs_review"), list):
        errors.append(f"audit.json: {system}: needs_review is not a list")
    return errors

def _walk_combos(files):
    found = set()
    for item in files or []:
        if isinstance(item, dict):
            item = item.get("file") or item.get("name") or ""
        name = pathlib.Path(str(item)).name.lower()
        if WALK_NAME not in name:
            continue
        for browser in WALK_BROWSERS:
            for size in WALK_SIZES:
                if browser in name and size in name:
                    found.add((browser, size))
    return found

def _files_under(directory, root=None):
    if not directory.is_dir():
        return []
    base = directory if root is None else root
    return [str(p.relative_to(base)).replace("\\", "/")
            for p in directory.rglob("*") if p.is_file()]

def _real_linux_audit_dir(stage_dir):
    stage_dir = pathlib.Path(stage_dir)
    if stage_dir.parent.name == "gate" and stage_dir.parent.parent.name == "target":
        return stage_dir.parent.parent / "audit" / stage_dir.name / "linux"
    return None

def walk_files_of(doc, stage_dir):
    files = []
    if isinstance(doc, dict):
        for key in ("files", "saved", "results"):
            value = doc.get(key)
            if isinstance(value, list):
                files.extend(value)
            elif isinstance(value, dict):
                files.extend(value.keys())
    directory = pathlib.Path(stage_dir) / "audit" / "linux"
    if directory.is_dir():
        files.extend(_files_under(directory))
    real = _real_linux_audit_dir(stage_dir)
    if real is not None and real.is_dir():
        files.extend(_files_under(real))
    return files

def _read_json_object(path):
    try:
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _drill_present(linux, stage_dir):
    if isinstance(linux, dict) and linux.get("from") == "drill":
        return True
    if isinstance(linux, dict):
        for key in ("files", "saved", "results"):
            value = linux.get(key)
            if isinstance(value, dict):
                if any(isinstance(item, dict) and item.get("from") == "drill"
                       for item in value.values()):
                    return True
                entries = list(value.keys())
            else:
                entries = value if isinstance(value, list) else []
            for item in entries:
                if isinstance(item, dict) and item.get("from") == "drill":
                    return True
    stage = pathlib.Path(stage_dir)
    roots = [stage / "audit" / "linux"]
    real = _real_linux_audit_dir(stage_dir)
    if real is not None:
        roots.append(real)
    paths = []
    for item in walk_files_of(linux, stage_dir):
        if isinstance(item, dict):
            if item.get("from") == "drill":
                return True
            item = item.get("file") or item.get("name") or ""
        p = pathlib.Path(str(item))
        if p.is_absolute():
            paths.append(p)
        else:
            paths.extend(root / p for root in roots)
            paths.append(stage / "audit" / p)
    for root in roots:
        if root.is_dir():
            paths.extend(root.rglob("*.json"))
    seen = set()
    for path in paths:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        doc = _read_json_object(path)
        if isinstance(doc, dict) and doc.get("from") == "drill":
            return True
    return False


def _has_drill_marker(directory):
    directory = pathlib.Path(directory)
    if not directory.is_dir():
        return False
    for path in directory.rglob("*.json"):
        if path.is_file():
            doc = _read_json_object(path)
            if isinstance(doc, dict) and doc.get("from") == "drill":
                return True
    return False

def audit_doc_errors(doc, stage, candidate, stage_dir):
    errors = []
    if not isinstance(doc, dict):
        return ["audit: no result"]
    header = commit_of(doc)
    if candidate and not header:
        errors.append("audit.json: missing commit")
    elif candidate and header != candidate:
        errors.append("audit.json: result is for another commit")
    top_errors = doc.get("errors")
    if isinstance(top_errors, list) and top_errors:
        for item in top_errors:
            text = str(item).strip() or "unknown error"
            msg = text if "audit failed to run" in text else f"audit failed to run: {text}"
            if msg not in errors:
                errors.append(msg)
    elif top_errors not in (None, []):
        errors.append("audit.json: errors is not a list")
    if "systems" in doc and not isinstance(doc.get("systems"), dict):
        errors.append("audit.json: systems is not an object")
        systems = {}
    else:
        systems = doc.get("systems") if isinstance(doc.get("systems"), dict) else doc
    for name in SYSTEMS:
        sub = systems.get(name) if isinstance(systems, dict) else None
        if not isinstance(sub, dict):
            errors.append(f"audit.json: {name}: no result")
            continue
        for err in _sum_errors(name, sub):
            if err not in errors:
                errors.append(err)
    linux = systems.get("linux") if isinstance(systems, dict) else None
    if STAGE_RANK.get(str(stage), 0) >= STAGE_RANK.get("4", 5):
        combos = _walk_combos(walk_files_of(linux, stage_dir))
        if len(combos) < len(WALK_BROWSERS) * len(WALK_SIZES):
            errors.append("no audit from test_walk.py")
    if not _drill_present(linux, stage_dir):
        errors.append("no audit from the drill")
    return errors

def load_verdicts(root, stage_dir, stage):
    paths = [pathlib.Path(root) / "docs" / "gates" / f"{stage}-verdicts.json",
             pathlib.Path(stage_dir) / "verdicts.json"]
    for path in paths:
        if not path.is_file():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return None, f"{path.name}: cannot read verdicts: {exc}"
        if not isinstance(doc, dict):
            return None, f"{path.name}: verdicts is not an object"
        top = doc.get("commit")
        if not isinstance(top, str) or not top.strip():
            return doc, f"{path.name}: missing commit"
        return doc, ""
    return {}, ""

def cheap_stage_candidate(stage_dir):
    from gate_plan import _meta_load, _commit_of, _load_result
    for mpath in sorted(stage_dir.glob("step1-*.meta.json")):
        meta = _meta_load(mpath)
        if isinstance(meta, dict) and _commit_of(meta):
            return _commit_of(meta)
    for name in ("linux.json", "macos.json", "windows.json"):
        if (stage_dir / name).is_file():
            doc, _ = _load_result(stage_dir / name)
            if isinstance(doc, dict) and _commit_of(doc):
                return _commit_of(doc)
    return ""

def cheap_step4_errors(root, stage_dir, stage, candidate, audit_doc):
    errs = step4_errors(root, stage_dir, stage, candidate, audit_doc)[0]
    out, skipped = [], 0
    for msg in errs:
        if isinstance(msg, MissingVerdict):
            skipped += 1
            continue
        out.append(msg if msg.startswith("step ") else f"step 4: {msg}")
    if skipped:
        print(f"提醒：便宜检查有 {skipped} 条缺结论，不算不过；最终 gate 仍要求写结论")
    return out

def step4_errors(root, stage_dir, stage, candidate, audit_doc=None):
    if audit_doc is None:
        path = pathlib.Path(stage_dir) / "audit.json"
        if path.is_file():
            try:
                audit_doc = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                return [f"audit: cannot read raw output: {exc}"], []
    if not strict_mode(root, stage_dir, audit_doc):
        return [], []
    errors = []
    lines = []
    if audit_doc is None:
        errors.append("audit: no result")
    else:
        errors.extend(audit_doc_errors(audit_doc, stage, candidate, stage_dir))
    verdicts, verr = load_verdicts(root, stage_dir, stage)
    if verr:
        errors.append(verr)
        verdicts = {}
    top_commit = str(verdicts.get("commit") or "") if isinstance(verdicts, dict) else ""
    if top_commit and candidate and top_commit != candidate:
        errors.append(f"{stage}-verdicts.json: verdicts are for another commit")
    if isinstance(audit_doc, dict) and isinstance(audit_doc.get("systems"), dict):
        systems = audit_doc.get("systems")
    else:
        systems = audit_doc if isinstance(audit_doc, dict) else {}
    for system in SYSTEMS:
        sub = systems.get(system) if isinstance(systems, dict) else None
        items = sub.get("needs_review") if isinstance(sub, dict) and isinstance(sub.get("needs_review"), list) else []
        for item in items:
            ident = item.get("id") if isinstance(item, dict) else ""
            if not ident:
                errors.append(f"step 4: {system}: needs_review item has no id")
                continue
            key = f"{system}/{ident}"
            errs, line = _check_review_item(key, item, verdicts, top_commit, candidate)
            errors.extend(errs)
            if line:
                lines.append(line)
    nightly, nerr = _nightly_from_disk(stage_dir)
    if nerr:
        errors.append(nerr)
    else:
        nerrs, nlines = nightly_errors(nightly, verdicts, stage, candidate, root=root)
        errors.extend(nerrs)
        lines.extend(nlines)
    return errors, lines

def report_lines(root, stage, stage_dir, candidate, audit_doc=None):
    _errors, lines = step4_errors(root, stage_dir, stage, candidate, audit_doc)
    return lines

def sum_systems(root, stage, commit, audit_dir):
    root = pathlib.Path(root)
    audit_dir = pathlib.Path(audit_dir)
    doc = {"commit": commit}
    errors = []
    for system in SYSTEMS:
        directory = audit_dir / system
        if not directory.is_dir():
            errors.append(f"audit: {system}: no result ({directory})")
            continue
        if not any(p.is_file() for p in directory.rglob("*")):
            errors.append(f"audit: {system}: no audits in {directory}")
            continue
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "evals/audit.py", "--sum", str(directory), "--json"],
                cwd=root, capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(f"audit: {system}: audit failed to run: {exc}")
            continue
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip().splitlines()
            tail = detail[-1] if detail else f"exit {proc.returncode}"
            errors.append(f"audit: {system}: audit failed to run: {tail}")
            continue
        try:
            sub = json.loads(proc.stdout)
        except ValueError as exc:
            errors.append(f"audit: {system}: audit failed to run: {exc}")
            continue
        if not isinstance(sub, dict):
            errors.append(f"audit: {system}: audit failed to run: output is not an object")
            continue
        sub_errors = _sum_errors(system, sub)
        if sub_errors:
            errors.extend(sub_errors)
            continue
        sub = dict(sub)
        sub["files"] = _files_under(directory)
        if _has_drill_marker(directory):
            sub["from"] = "drill"
        doc[system] = sub
    return doc, errors

def merge_audits(stage_dir, commit, stage):
    directory = pathlib.Path(stage_dir)
    doc = {"commit": commit}
    errors = []
    for system in SYSTEMS:
        path = directory / f"step4-audit-{system}.json"
        if not path.is_file():
            errors.append(f"audit: {system}: no result")
            continue
        try:
            sub = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            errors.append(f"audit: {system}: cannot read sum: {exc}")
            continue
        if not isinstance(sub, dict):
            errors.append(f"audit: {system}: no result")
            continue
        sub_errors = _sum_errors(system, sub)
        if sub_errors:
            errors.extend(sub_errors)
            continue
        doc[system] = sub
    if errors:
        doc["errors"] = errors
    return doc, errors

def _gh_json(root, repo, endpoint, timeout=60):
    try:
        proc = subprocess.run(["gh", "api", f"repos/{repo}/{endpoint}"], cwd=str(root),
                              capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"gh is not available: {exc}"
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        return None, f"gh api {endpoint} failed (exit {proc.returncode})" + (f": {detail[-1]}" if detail else "")
    try:
        return json.loads(proc.stdout), ""
    except ValueError as exc:
        return None, f"gh api {endpoint}: invalid JSON: {exc}"

def _gh_bytes(root, repo, endpoint, timeout=120):
    try:
        proc = subprocess.run(["gh", "api", f"repos/{repo}/{endpoint}"], cwd=str(root),
                              capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"gh is not available: {exc}"
    if proc.returncode != 0:
        msg = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        tail = msg[-1] if msg else ""
        return None, f"gh api {endpoint} failed (exit {proc.returncode})" + (f": {tail}" if tail else "")
    return proc.stdout, ""

def _git_text(root, *args):
    try:
        proc = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()

def _previous_candidate(root, prev):
    doc = pathlib.Path(root) / "docs" / "gates" / f"{prev}.md"
    if doc.is_file():
        text = doc.read_text(encoding="utf-8", errors="replace")
        for pattern in (r"(?m)^\s*Candidate\s*:\s*([0-9a-fA-F]{7,40})\s*$",
                        r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$"):
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()
    cand = pathlib.Path(root) / "target" / "gate" / str(prev) / "candidate.json"
    if cand.is_file():
        try:
            return commit_of(json.loads(cand.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return ""
    return ""

def _main_ref(root):
    for ref in ("origin/main", "main", "HEAD"):
        if _git_text(root, "rev-parse", "--verify", f"{ref}^{{commit}}"):
            return ref
    return ""

def _card_commit(root, card):
    ref = _main_ref(root)
    if not ref:
        return ""
    out = _git_text(root, "log", "--reverse", "--format=%H%x09%s", ref)
    if not out:
        return ""
    prefix = f"[{card}]"
    for line in out.splitlines():
        sha, sep, subject = line.partition("\t")
        if sep and sha and subject.startswith(prefix):
            return sha
    return ""

def _base_commit(root, stage):
    if str(stage) == "1":
        return _card_commit(root, "P15-D03")
    prev = PREVIOUS_GATE.get(str(stage))
    return _previous_candidate(root, prev) if prev else ""

def _missing_base_error(stage):
    if str(stage) == "1":
        return "nightly: batch 1 start commit [P15-D03] not found on main"
    prev = PREVIOUS_GATE.get(str(stage), "")
    return f"nightly: batch {stage} base candidate from batch {prev} is empty"

def _is_ancestor(root, ancestor, descendant):
    if not ancestor or not descendant:
        return False
    return _git_text(root, "merge-base", "--is-ancestor", ancestor, descendant) is not None

def _candidate_commit(root, stage, explicit):
    if explicit:
        return explicit
    env_sha = os.environ.get("GITHUB_SHA") or os.environ.get("GITHUB_COMMIT") or ""
    if env_sha:
        return env_sha
    cand = pathlib.Path(root) / "target" / "gate" / str(stage) / "candidate.json"
    if cand.is_file():
        try:
            return commit_of(json.loads(cand.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return ""
    return _git_text(root, "rev-parse", "HEAD") or ""

def _range_set(root, base, candidate):
    if not base or not candidate:
        return None
    if any(_git_text(root, "cat-file", "-e", f"{name}^{{commit}}") is None for name in (base, candidate)):
        return None
    revs = _git_text(root, "rev-list", f"{base}..{candidate}")
    if revs is None:
        return None
    allowed = {line.strip() for line in revs.splitlines() if line.strip()}
    allowed.update((base, candidate))
    return allowed

def _fetch_runs(root, repo, allowed=None):
    runs = []
    in_git = _git_text(root, "rev-parse", "--git-dir") is not None
    for page in range(1, 21):
        data, err = _gh_json(root, repo, f"actions/workflows/nightly.yml/runs?per_page=100&page={page}")
        if err:
            return None, err
        if not isinstance(data, dict) or not isinstance(data.get("workflow_runs"), list):
            return None, "nightly: query failed: response has no workflow_runs"
        for row in data["workflow_runs"]:
            if not isinstance(row, dict):
                return None, "nightly: query failed: workflow_runs row is not an object"
            raw_id = row.get("id") if row.get("id") is not None else row.get("run_number")
            if not _pos_int(raw_id):
                what = "no id" if raw_id is None or raw_id == "" else "bad id"
                return None, f"nightly: query failed: workflow run row has {what}"
            rid = str(raw_id)
            sha = row.get("head_sha")
            if not isinstance(sha, str):
                what = "no head_sha" if sha is None else "bad head_sha"
                return None, f"nightly: run {rid} has {what}"
            sha = sha.strip()
            if not sha:
                return None, f"nightly: run {rid} has no head_sha"
            if not _commit_id(sha):
                return None, f"nightly: run {rid} has bad head_sha"
            if not _ts(row.get("created_at")):
                return None, f"nightly: run {rid} has bad created_at"
            if "updated_at" in row and not _ts(row.get("updated_at")):
                return None, f"nightly: run {rid} has bad updated_at"
            if "conclusion" not in row or not _conclusion_ok(row.get("conclusion")):
                return None, f"nightly: run {rid} has bad conclusion"
            if "status" in row and not _status_ok(row.get("status")):
                return None, f"nightly: run {rid} has bad status"
            if "run_attempt" in row and not _pos_int(row.get("run_attempt")):
                return None, f"nightly: run {rid} has bad run_attempt"
        runs.extend(data["workflow_runs"])
        if len(data["workflow_runs"]) < 100:
            break
    if allowed is not None:
        runs = [row for row in runs if str(row.get("head_sha") or "").strip() in allowed]
    if in_git:
        for row in runs:
            sha = str(row.get("head_sha") or "").strip()
            if _git_text(root, "cat-file", "-e", f"{sha}^{{commit}}") is None:
                raw_id = row.get("id") if row.get("id") is not None else row.get("run_number")
                return None, f"nightly: run {raw_id} has bad head_sha"
    runs.sort(key=lambda r: str(r.get("created_at") or r.get("updated_at") or ""))
    return runs, ""

def _system_from_job_name(name):
    low = str(name or "").lower()
    if "linux" in low or "ubuntu" in low:
        return "linux"
    if "macos" in low or "darwin" in low or "osx" in low:
        return "macos"
    if "windows" in low:
        return "windows"
    return ""


def _run_jobs_full(root, repo, run_id, system_jobs_out=None):
    rows = []
    total = None
    page = 1
    while True:
        data, err = _gh_json(root, repo, f"actions/runs/{run_id}/jobs?filter=all&per_page=100&page={page}")
        if err:
            return None, None, err
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            return None, None, f"nightly: run {run_id} jobs: response has no jobs list"
        if "total_count" not in data:
            return None, None, f"nightly: run {run_id} jobs: missing total_count"
        tc = data["total_count"]
        if not _nonneg_int(tc):
            return None, None, f"nightly: run {run_id} jobs: bad total_count"
        if total is None:
            total = tc
        elif total != tc:
            return None, None, f"nightly: run {run_id} jobs: total_count changed while paging"
        page_rows = data["jobs"]
        rows.extend(page_rows)
        if len(rows) >= total:
            break
        if not page_rows:
            return None, None, f"nightly: run {run_id} jobs: got {len(rows)} of {total}"
        page += 1
        if page > 1000:
            return None, None, f"nightly: run {run_id} jobs: got {len(rows)} of {total}"
    jobs = {}
    attempts = {}
    latest_by_name = {}
    for idx, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not row["name"].strip():
            return None, None, f"nightly: run {run_id} jobs: bad job row {idx}"
        name = row["name"].strip()
        status = row.get("status")
        if "status" in row and not _status_ok(status):
            return None, None, f"nightly: run {run_id} job {name}: bad status"
        conclusion = row.get("conclusion")
        if conclusion is None and status is None:
            return None, None, f"nightly: run {run_id} job {name}: missing conclusion or status"
        if conclusion is not None and (not isinstance(conclusion, str)
                                       or conclusion.strip().lower() not in CONCLUSIONS):
            return None, None, f"nightly: run {run_id} job {name}: bad conclusion"
        attempt = row.get("run_attempt", 1)
        if not _pos_int(attempt):
            return None, None, f"nightly: run {run_id} job {name}: bad run_attempt"
        value = _job_conclusion(status if conclusion is None else conclusion)
        key = _job_key(name)
        jobs[key] = value if key not in jobs else _merge_job_value(jobs[key], value)
        latest = latest_by_name.get(name)
        if latest is None or attempt > latest[0]:
            latest_by_name[name] = (attempt, value)
        elif attempt == latest[0]:
            latest_by_name[name] = (attempt, _merge_job_value(latest[1], value))
        per = attempts.setdefault(attempt, {})
        per[key] = value if key not in per else _merge_job_value(per[key], value)
    if system_jobs_out is not None:
        for name, (_attempt, value) in latest_by_name.items():
            sysname = _system_from_job_name(name)
            if sysname:
                system_jobs_out[sysname] = (value if sysname not in system_jobs_out
                                            else _merge_job_value(system_jobs_out[sysname], value))
    return jobs, [{"attempt": n, "jobs": attempts[n]} for n in sorted(attempts)], ""

def _run_jobs(root, repo, run_id):
    jobs, _attempts, err = _run_jobs_full(root, repo, run_id)
    return jobs, err

def _collect_artifact_reviews(zdata, artifact_name, filename):
    items = []
    try:
        archive = zipfile.ZipFile(io.BytesIO(zdata))
    except (zipfile.BadZipFile, OSError) as exc:
        return None, f"nightly: artifact {artifact_name}: bad zip: {exc}"
    try:
        with archive:
            for info in archive.infolist():
                if info.is_dir() or not info.filename.endswith(".json"):
                    continue
                try:
                    raw = archive.read(info)
                except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
                    return None, f"nightly: artifact {artifact_name} {info.filename}: cannot read: {exc}"
                try:
                    doc = json.loads(raw.decode("utf-8"))
                except (ValueError, UnicodeDecodeError) as exc:
                    return None, f"nightly: artifact {artifact_name} {info.filename}: invalid JSON: {exc}"
                if not isinstance(doc, dict) or not isinstance(doc.get("needs_review"), list):
                    return None, (f"nightly: artifact {artifact_name} {info.filename}: "
                                  "needs_review is missing or not a list")
                for index, item in enumerate(doc["needs_review"], 1):
                    where = f"nightly: artifact {artifact_name} {info.filename}: needs_review item {index}"
                    ierrs = _review_item_errors(item, where, False)
                    if ierrs:
                        return None, "; ".join(ierrs)
                    ident = item["id"]
                    system = item.get("system") or _system_from_name(artifact_name) or "linux"
                    items.append(dict(item, system=system, id=str(ident)))
    except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
        return None, f"nightly: artifact {artifact_name}: zip read failed: {exc}"
    return items, ""

def _system_from_name(name):
    low = str(name or "").lower()
    if "linux" in low or "ubuntu" in low:
        return "linux"
    if "macos" in low or "darwin" in low or "osx" in low:
        return "macos"
    if "windows" in low:
        return "windows"
    return ""

def _log_line(line):
    line = line.lstrip("\ufeff")
    line = re.sub(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z[ \t]?", "", line)
    return line.lstrip("\ufeff").strip()

def _picker_skip(root, repo, run_id):
    data, err = _gh_bytes(root, repo, f"actions/runs/{run_id}/logs")
    if err:
        return False, err
    if not data:
        return False, f"nightly: run {run_id} logs: empty response"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = [info for info in archive.infolist() if not info.is_dir()]
            job_logs = [info for info in files if "/" not in info.filename]
            for info in job_logs or files:
                try:
                    text = archive.read(info).decode("utf-8", "replace")
                except (OSError, RuntimeError, zipfile.BadZipFile):
                    continue
                lines = [_log_line(raw) for raw in text.splitlines()]
                if any(x.startswith("##[error]") for x in lines):
                    continue
                start = next((i for i, x in enumerate(lines)
                              if x.startswith("##[group]Run") and "nightly_pick.py run" in x), None)
                if start is None:
                    continue
                end = next((j for j in range(start + 1, len(lines))
                            if lines[j].startswith("##[group]Run")), len(lines))
                if any(x == "skip" for x in lines[start + 1:end]):
                    return True, ""
    except (OSError, RuntimeError, zipfile.BadZipFile):
        return False, ""
    return False, ""

def _run_reviews(root, repo, run_id, require_systems=True, missing_out=None):
    data, err = _gh_json(root, repo, f"actions/runs/{run_id}/artifacts?per_page=100")
    if err:
        return None, err
    if not isinstance(data, dict) or not isinstance(data.get("artifacts"), list):
        return None, f"nightly: run {run_id} artifacts: response has no artifacts list"
    reviews = []
    seen_systems = set()
    for idx, art in enumerate(data["artifacts"], 1):
        if not isinstance(art, dict) or not isinstance(art.get("name"), str) or not art["name"].strip():
            return None, f"nightly: run {run_id} artifacts: bad artifact row {idx}"
        name = art["name"].strip()
        aid = art.get("id")
        if not _pos_int(aid):
            return None, f"nightly: run {run_id} artifact {name}: {'missing id' if aid is None else 'bad id'}"
        if "audit" not in name.lower():
            continue
        system = _system_from_name(name)
        if system:
            seen_systems.add(system)
        zdata, zerr = _gh_bytes(root, repo, f"actions/artifacts/{aid}/zip")
        if zerr:
            return None, zerr
        items, cerr = _collect_artifact_reviews(zdata, name, str(aid))
        if cerr:
            return None, cerr
        reviews.extend(items)
    if require_systems:
        missing = [system for system in SYSTEMS if system not in seen_systems]
        if missing:
            if missing_out is not None:
                missing_out.extend(missing)
            else:
                return None, f"nightly: run {run_id}: missing audit for {', '.join(missing)}"
    return reviews, ""

def _nightly_run_row(root, repo, raw, allow_missing_audit=False):
    raw_id = raw.get("id") if raw.get("id") is not None else raw.get("run_number")
    if not _pos_int(raw_id):
        return None, f"nightly: run {raw_id} has no id or bad id"
    rid = str(raw_id)
    sha = raw.get("head_sha")
    if not isinstance(sha, str) or not _commit_id(sha.strip()):
        return None, f"nightly: run {rid} has no head_sha or bad head_sha"
    sha = sha.strip()
    system_jobs = {}
    jobs, attempts, jerr = _run_jobs_full(root, repo, rid, system_jobs_out=system_jobs)
    if jerr:
        return None, jerr
    conclusions = [jobs[key] for key in TRACKED_JOBS if key in jobs]
    all_skipped = bool(conclusions) and all(c.strip().lower() in ("skipped", "neutral", "") for c in conclusions)
    picker = "run"
    if all_skipped:
        is_skip, perr = _picker_skip(root, repo, rid)
        if perr:
            return None, perr
        picker = "skip" if is_skip else "run"
    skipped = picker == "skip"
    missing_audits = [] if allow_missing_audit else None
    reviews, rerr = _run_reviews(root, repo, rid, require_systems=not skipped,
                                 missing_out=missing_audits)
    if rerr:
        return None, rerr
    row = {"run": raw_id, "commit": sha, "created_at": str(raw.get("created_at") or ""),
           "conclusion": str(raw.get("conclusion") or ""), "skip": skipped, "picker": picker,
           "jobs": jobs, "attempts": attempts, "needs_review": reviews}
    if missing_audits:
        row["missing_audits"] = missing_audits
    if system_jobs:
        row["system_jobs"] = system_jobs
    return row, ""

def build_nightly(root, stage, commit, base, repo):
    if not base:
        return None, _missing_base_error(stage)
    if not commit:
        return None, "nightly: candidate commit is empty"
    if _git_text(root, "cat-file", "-e", f"{base}^{{commit}}") is None:
        return None, f"nightly: base commit {base} cannot be read"
    if _git_text(root, "cat-file", "-e", f"{commit}^{{commit}}") is None:
        return None, f"nightly: candidate commit {commit} cannot be read"
    base_full = _git_text(root, "rev-parse", f"{base}^{{commit}}")
    commit_full = _git_text(root, "rev-parse", f"{commit}^{{commit}}")
    end = commit_full or commit
    if str(stage) == "B":
        data, qerr = _gh_json(root, repo, "commits/main")
        end = str(data.get("sha") or "").strip() if isinstance(data, dict) else ""
        if qerr or not _commit_id(end):
            return None, f"nightly: main commit cannot be queried: {qerr or 'bad sha'}"
        if _git_text(root, "cat-file", "-e", f"{end}^{{commit}}") is None:
            return None, f"nightly: main commit {end} is not local"
    allowed = _range_set(root, base_full or base, end)
    if allowed is None:
        return None, f"nightly: cannot list commits from {base} to {end}"
    if commit_full:
        allowed.add(commit_full)
    runs_all, err = _fetch_runs(root, repo, allowed)
    if err:
        return None, err
    selected = [raw for raw in runs_all if str(raw.get("head_sha") or "").strip() in allowed]
    rows = []
    s20 = _card_commit(root, "P15-S20")
    for raw in selected:
        row, rerr = _nightly_run_row(root, repo, raw, allow_missing_audit=True)
        if rerr:
            return None, rerr
        row["walk_due"] = bool(s20 and _is_ancestor(root, s20, row.get("commit") or ""))
        rows.append(row)
    rows.sort(key=lambda r: (str(r.get("created_at") or ""), str(r.get("run") or "")))
    return {
        "commit": commit,
        "from": base,
        "last_green": _last_green_run(rows, stage),
        "runs": rows,
    }, ""

def _write_atomic(path, text):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            # 删临时文件失败不该遮住原来的写入错误
            pass
        raise

def nightly_command(args):
    root = pathlib.Path(getattr(args, "root", ".") or ".")
    repo = getattr(args, "repo", "") or os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY") or ""
    if not repo:
        print("nightly: GH_REPO/GITHUB_REPOSITORY is not set", file=sys.stderr)
        return 1
    stage = str(args.stage)
    candidate = _candidate_commit(root, stage, getattr(args, "commit", "") or "")
    if not candidate:
        print("nightly: no candidate commit", file=sys.stderr)
        return 1
    base = getattr(args, "from_ref", "") or _base_commit(root, stage)
    if not base:
        print(_missing_base_error(stage), file=sys.stderr)
        return 1
    doc, err = build_nightly(root, stage, candidate, base, repo)
    if err:
        print(f"nightly: {err}", file=sys.stderr)
        return 1
    out = getattr(args, "out", "") or str(root / "nightly.json")
    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    try:
        _write_atomic(out, text)
    except OSError as exc:
        print(f"nightly: cannot write {out}: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0

def systems_command(args):
    root = pathlib.Path(getattr(args, "root", ".") or ".")
    commit = getattr(args, "commit", "") or os.environ.get("GITHUB_SHA") or ""
    directory = pathlib.Path(getattr(args, "dir", "") or pathlib.Path("target") / "audit" / args.stage)
    if not directory.is_absolute():
        directory = root / directory
    doc, errors = sum_systems(root, args.stage, commit, directory)
    if errors:
        doc["errors"] = errors
    sys.stdout.write(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    for err in errors:
        print(err, file=sys.stderr)
    return 1 if errors else 0

def cli_command(name, argv):
    parser = argparse.ArgumentParser(description=f"gate.py {name}")
    if name == "nightly":
        parser.add_argument("--stage", required=True)
        parser.add_argument("--root", default=".")
        parser.add_argument("--commit", default="")
        parser.add_argument("--from", dest="from_ref", default="")
        parser.add_argument("--out", default="")
        parser.add_argument("--repo", default="")
        return nightly_command(parser.parse_args(argv))
    parser.add_argument("--stage", required=True)
    parser.add_argument("--dir", default="")
    if name == "audit-systems":
        parser.add_argument("--root", default=".")
        parser.add_argument("--commit", default="")
        return systems_command(parser.parse_args(argv))
    return merge_command(parser.parse_args(argv))

def merge_command(args):
    doc, errors = merge_audits(getattr(args, "dir", "") or str(pathlib.Path("target") / "gate" / args.stage),
                               os.environ.get("GITHUB_SHA") or "", args.stage)
    sys.stdout.write(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    for err in errors:
        print(err, file=sys.stderr)
    return 1 if errors else 0


def _audit_json_files(directory):
    root = pathlib.Path(directory) if directory else None
    if root is None or not root.is_dir():
        return {}
    out = {}
    for path in root.rglob("*.json"):
        if path.is_file():
            try:
                out[str(path)] = (path.read_bytes(), path.stat().st_mtime_ns)
            except OSError:
                # 读不了的文件留给 audit.py 报错，这里只做快照
                pass
    return out


def run_drill_command(argv):
    args = list(argv)
    if "--" in args:
        args = args[args.index("--") + 1:]
    if not args:
        print("run-drill: missing command", file=sys.stderr)
        return 2
    audit_dir = os.environ.get("OA_AUDIT_DIR", "")
    before = _audit_json_files(audit_dir)
    try:
        rc = subprocess.run(args).returncode
    except OSError as exc:
        print(f"run-drill: {exc}", file=sys.stderr)
        return 127
    after = _audit_json_files(audit_dir)
    for path, (data, _mtime) in after.items():
        if before.get(path) == (data, _mtime):
            continue
        try:
            doc = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            continue
        if isinstance(doc, dict):
            doc["from"] = "drill"
            pathlib.Path(path).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    return rc


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "run-drill":
        sys.exit(run_drill_command(sys.argv[2:]))
    raise SystemExit("usage: gate_audit.py run-drill -- <command>")
