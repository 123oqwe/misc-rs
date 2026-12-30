"""Step 4 audit verdicts, per-system sums and the nightly run manifest (#399)."""
import argparse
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
SYSTEMS = ("linux", "macos", "windows")
BENIGN = {"ok", "pass", "passed", "fine", "good", "no problem", "not a violation",
          "no violation", "没问题", "好的", "正常", "可以", "合规", "不是违规"}
VIOLATION = {"violation", "bad", "fail", "failed", "违规", "不合规", "是违规"}
TRACKED_JOBS = ("scenarios", "crash", "faults", "walk")
STAGE_RANK = {"0": 0, "1": 1, "2A": 2, "2B": 3, "3": 4, "4": 5, "A": 6, "B": 8}
WALK_NAME = "test_walk_from_nothing_to_delivery"
WALK_BROWSERS = ("chromium", "webkit", "firefox")
WALK_SIZES = ("1280x800", "390x844")
PREVIOUS_GATE = {"2A": "1", "2B": "2A", "3": "2B", "4": "3", "A": "4", "B": "A"}


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def commit_of(doc):
    if not isinstance(doc, dict):
        return ""
    for key in ("commit", "Commit", "candidate", "head_sha", "sha"):
        value = doc.get(key)
        if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", value.strip()):
            return value.strip()
    return ""


def is_new_audit(doc):
    if not isinstance(doc, dict):
        return False
    if isinstance(doc.get("systems"), dict):
        return True
    return any(name in doc for name in SYSTEMS)


def strict_mode(root, stage_dir, doc):
    if is_new_audit(doc):
        return True
    if (pathlib.Path(stage_dir) / "nightly.json").is_file():
        return True
    if (pathlib.Path(stage_dir) / "verdicts.json").is_file():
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
        if not isinstance(row, dict) or "bad" not in row:
            errors.append(f"audit.json: {system}: missing rule {key}")
            continue
        bad = row.get("bad")
        of = row.get("of")
        who = row.get("who")
        if not isinstance(bad, int) or isinstance(bad, bool):
            errors.append(f"audit.json: {system}: rule {key}: bad is not a number")
            continue
        if of is not None and (not isinstance(of, int) or isinstance(of, bool)):
            errors.append(f"audit.json: {system}: rule {key}: of is not a number or null")
        if not isinstance(who, list):
            errors.append(f"audit.json: {system}: rule {key}: who is not a list")
            who = []
        if bad != 0:
            detail = ""
            if who:
                first = who[0] if isinstance(who[0], dict) else {}
                what = first.get("what") or first.get("file") or canon(who[0])
                detail = f" ({what})"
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
        files.extend(p.name for p in directory.rglob("*") if p.is_file())
    return files


def _drill_present(linux, stage_dir):
    for item in walk_files_of(linux, stage_dir):
        name = pathlib.Path(str(item)).name.lower()
        if any(word in name for word in ("drill", "door", "consumer", "step2")):
            return True
    return False


def audit_doc_errors(doc, stage, candidate, stage_dir):
    errors = []
    if not isinstance(doc, dict):
        return ["audit: no result"]
    header = commit_of(doc)
    if candidate and header and header != candidate:
        errors.append("audit.json: result is for another commit")
    systems = doc.get("systems") if isinstance(doc.get("systems"), dict) else doc
    for name in SYSTEMS:
        sub = systems.get(name) if isinstance(systems, dict) else None
        if not isinstance(sub, dict):
            errors.append(f"audit.json: {name}: no result")
            continue
        errors.extend(_sum_errors(name, sub))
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
        return doc, ""
    return {}, ""


def _section(verdicts, name):
    if not isinstance(verdicts, dict):
        return {}
    value = verdicts.get(name)
    if isinstance(value, (dict, list)):
        return value
    return {}


def _find_entry(section, keys):
    keys = [str(k) for k in keys if k]
    if isinstance(section, dict):
        for key in keys:
            if key in section:
                return section[key]
        return None
    if isinstance(section, list):
        for item in section:
            if not isinstance(item, dict):
                continue
            for field in ("key", "id", "run", "run_id"):
                value = str(item.get(field) or "")
                if value and value in keys:
                    return item
    return None


def _entry_commit_ok(entry, top_commit, candidate):
    if not isinstance(entry, dict):
        return False
    entry_commit = str(entry.get("commit") or "").strip()
    if top_commit and candidate and top_commit != candidate:
        return False
    if entry_commit and candidate and entry_commit != candidate:
        return False
    if not entry_commit and not top_commit:
        return False
    return True


def _verdict_word(entry):
    for key in ("verdict", "conclusion", "result"):
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _request_line(item):
    item = item if isinstance(item, dict) else {}
    request = item.get("request") if isinstance(item.get("request"), dict) else item
    method = str(request.get("method") or "?")
    path = str(request.get("what") or request.get("path") or request.get("url") or "?")
    at = request.get("at_ms", request.get("at", request.get("time", "?")))
    return f"{method} {path} at {at}"


def _check_review_item(key, item, verdicts, top_commit, candidate):
    section = _section(verdicts, "needs_review")
    entry = _find_entry(section, [key])
    prefix = f"step 4: 1 request needs a verdict: {_request_line(item)}"
    if not isinstance(entry, dict) or not _entry_commit_ok(entry, top_commit, candidate):
        return [prefix, f"step 4: {key}: needs a verdict"], None
    original = {k: v for k, v in item.items() if k != "system"} if isinstance(item, dict) else item
    if "item" not in entry or canon(entry.get("item")) not in (canon(item), canon(original)):
        return [prefix, f"step 4: {key}: needs a verdict"], None
    word = _verdict_word(entry)
    norm = word.strip().lower()
    if norm in VIOLATION:
        return [f"step 4: {key}: verdict is {word}"], None
    if norm not in BENIGN:
        return [f"step 4: {key}: bad verdict {word or '(missing)'}"], None
    return [], f"step 4: needs_review {key}: {word}"


def _job_conclusion(value):
    if isinstance(value, dict):
        value = value.get("conclusion", value.get("status", value.get("result")))
    if value is None:
        return "missing"
    return str(value).strip().lower() or "missing"


def _job_key(name):
    low = str(name or "").strip().lower()
    if "walk" in low:
        return "walk"
    if "crash" in low or "断电" in low:
        return "crash"
    if "fault" in low or "故障" in low:
        return "faults"
    if "scenario" in low or "scene" in low or "场景" in low:
        return "scenarios"
    return low.replace(" ", "-")


def _is_success(conclusion):
    return conclusion in ("success", "passed", "pass", "ok")


def _nightly_verdict_ok(entry, top_commit, candidate):
    if not isinstance(entry, dict) or not _entry_commit_ok(entry, top_commit, candidate):
        return None
    word = _verdict_word(entry)
    if word.strip().lower() in VIOLATION:
        return None
    fix = str(entry.get("fixed_by") or entry.get("fix_commit") or entry.get("fix")
              or entry.get("resolved_by") or entry.get("fixed_commit") or "").strip()
    reason = (entry.get("reason") or entry.get("why") or entry.get("scaffold")
              or entry.get("test_scaffold") or entry.get("scaffold_reason") or entry.get("架子"))
    reason_text = str(reason or "").strip()
    green = (entry.get("green_run") or entry.get("later_green_run") or entry.get("green")
             or entry.get("green_run_id") or entry.get("later_green") or entry.get("green_run_number"))
    green_text = str(green if green is not None else "").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", fix) and not reason_text:
        return None
    if not green_text:
        return None
    return f"{fix or reason_text} green_run={green_text}"


def _nightly_review_items(run):
    items = run.get("needs_review") if isinstance(run.get("needs_review"), list) else []
    out = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            out.append((f"invalid#{index}", "linux", item))
            continue
        system = str(item.get("system") or "linux")
        ident = str(item.get("id") or f"night#{index}")
        out.append((ident, system, item))
    return out


def nightly_errors(nightly, verdicts, stage, candidate):
    errors = []
    lines = []
    if nightly is None:
        return ["nightly.json: no result: nobody collected the nightly runs"], []
    if not isinstance(nightly, dict):
        return ["nightly.json: no result: nobody collected the nightly runs"], []
    header = commit_of(nightly)
    if candidate and header and header != candidate:
        errors.append("nightly.json: result is for another commit")
    runs = nightly.get("runs")
    if not isinstance(runs, list) or not runs:
        return errors + ["nightly.json: no result: nobody collected the nightly runs"], lines
    top_commit = str(verdicts.get("commit") or "") if isinstance(verdicts, dict) else ""
    if top_commit and candidate and top_commit != candidate:
        errors.append(f"{stage}-verdicts.json: verdicts are for another commit")
    last_green = str(nightly.get("last_green") or "")
    if not last_green:
        for item in runs:
            if isinstance(item, dict) and not bool(item.get("skip")):
                jobs = item.get("jobs") if isinstance(item.get("jobs"), dict) else {}
                relevant = [jobs[k] for k in TRACKED_JOBS if k in jobs]
                if relevant and all(_is_success(_job_conclusion(v)) for v in relevant):
                    last_green = str(item.get("commit") or last_green)
                elif not relevant and _is_success(str(item.get("conclusion") or "").lower()):
                    last_green = str(item.get("commit") or last_green)
    section = _section(verdicts, "nightly")
    for run in runs:
        if not isinstance(run, dict):
            errors.append("nightly.json: bad run row")
            continue
        rid = str(run.get("run", run.get("id", "")))
        if not rid:
            errors.append("nightly.json: run has no id")
            continue
        if bool(run.get("skip")):
            sha = str(run.get("commit") or "")
            if not sha or sha != last_green:
                errors.append(f"nightly: run {rid} says skip but {sha[:7] or sha} is not the last green commit")
        else:
            jobs = run.get("jobs")
            if isinstance(jobs, list):
                jobs = {row.get("name"): row.get("conclusion") for row in jobs if isinstance(row, dict)}
            jobs = jobs if isinstance(jobs, dict) else {}
            by_key = {}
            for name, value in jobs.items():
                by_key[_job_key(name)] = _job_conclusion(value)
            need_walk = STAGE_RANK.get(str(stage), 0) >= STAGE_RANK.get("4", 5)
            for job in TRACKED_JOBS:
                if job == "walk":
                    if job not in by_key:
                        if need_walk and run.get("walk_due") is not False:
                            conclusion = "missing"
                        else:
                            continue
                    else:
                        conclusion = by_key[job]
                else:
                    if job not in by_key:
                        continue
                    conclusion = by_key[job]
                if _is_success(conclusion):
                    continue
                entry = _find_entry(section, [f"{rid}/{job}", rid])
                ok = _nightly_verdict_ok(entry, top_commit, candidate)
                if not ok:
                    errors.append(f"nightly: run {rid} {job}: {conclusion} has no verdict")
                    continue
                lines.append(f"step 4: nightly {rid}/{job}: {conclusion} {ok}")
        for ident, system, item in _nightly_review_items(run):
            key = f"{rid}/{system}/{ident}"
            errs, line = _check_review_item(key, item, verdicts, top_commit, candidate)
            errors.extend(errs)
            if line:
                lines.append(line)
    return errors, lines


def _nightly_from_disk(stage_dir):
    path = pathlib.Path(stage_dir) / "nightly.json"
    if not path.is_file():
        return None, ""
    try:
        return json.loads(path.read_text(encoding="utf-8")), ""
    except (OSError, ValueError) as exc:
        return None, f"nightly.json: cannot read: {exc}"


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
        nerrs, nlines = nightly_errors(nightly, verdicts, stage, candidate)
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


def _base_commit(root, stage):
    if str(stage) == "1":
        tag = _git_text(root, "rev-parse", "--verify", "v0.1.2^{commit}")
        return tag or ""
    prev = PREVIOUS_GATE.get(str(stage))
    return _previous_candidate(root, prev) if prev else ""


def _candidate_commit(root, stage, explicit):
    if explicit:
        return explicit
    env_sha = os.environ.get("GITHUB_SHA") or os.environ.get("GITHUB_COMMIT") or ""
    if env_sha:
        return env_sha
    cand = pathlib.Path(root) / "target" / "gate" / str(stage) / "candidate.json"
    if cand.is_file():
        try:
            found = commit_of(json.loads(cand.read_text(encoding="utf-8")))
            if found:
                return found
        except (OSError, ValueError):
            pass
    return _git_text(root, "rev-parse", "HEAD") or ""


def _range_set(root, base, candidate):
    if not base or not candidate:
        return None
    if _git_text(root, "cat-file", "-e", f"{base}^{{commit}}") is None:
        return None
    if _git_text(root, "cat-file", "-e", f"{candidate}^{{commit}}") is None:
        return None
    revs = _git_text(root, "rev-list", f"{base}..{candidate}")
    if revs is None:
        return None
    allowed = {line.strip() for line in revs.splitlines() if line.strip()}
    allowed.update((base, candidate))
    return allowed


def _fetch_runs(root, repo):
    runs = []
    for page in range(1, 21):
        data, err = _gh_json(root, repo, f"actions/workflows/nightly.yml/runs?per_page=100&page={page}")
        if err:
            return None, err
        if not isinstance(data, dict) or not isinstance(data.get("workflow_runs"), list):
            return None, "nightly: query failed: response has no workflow_runs"
        chunk = [row for row in data["workflow_runs"] if isinstance(row, dict)]
        runs.extend(chunk)
        if len(chunk) < 100:
            break
    runs.sort(key=lambda r: str(r.get("created_at") or r.get("updated_at") or ""))
    return runs, ""


def _run_jobs(root, repo, run_id):
    data, err = _gh_json(root, repo, f"actions/runs/{run_id}/jobs?per_page=100")
    if err:
        return None, err
    if isinstance(data, dict) and isinstance(data.get("jobs"), list):
        rows = data["jobs"]
    else:
        rows = []
    jobs = {}
    for row in rows:
        if isinstance(row, dict) and row.get("name"):
            jobs[_job_key(row.get("name"))] = str(row.get("conclusion") or row.get("status") or "")
    return jobs, ""


def _collect_artifact_reviews(zdata, artifact_name, filename):
    items = []
    try:
        with zipfile.ZipFile(io.BytesIO(zdata)) as archive:
            for info in archive.infolist():
                if info.is_dir() or not info.filename.endswith(".json"):
                    continue
                try:
                    doc = json.loads(archive.read(info).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    continue
                if isinstance(doc, dict) and isinstance(doc.get("needs_review"), list):
                    for index, item in enumerate(doc["needs_review"], 1):
                        if not isinstance(item, dict):
                            continue
                        ident = item.get("id") or f"{pathlib.Path(info.filename).name}#{index}"
                        system = str(item.get("system") or _system_from_name(artifact_name) or "linux")
                        copy = dict(item)
                        copy["system"] = system
                        copy["id"] = str(ident)
                        items.append(copy)
    except zipfile.BadZipFile:
        return []
    return items


def _system_from_name(name):
    low = str(name or "").lower()
    for system in SYSTEMS:
        if system in low:
            return system
    return ""


def _run_reviews(root, repo, run_id):
    data, err = _gh_json(root, repo, f"actions/runs/{run_id}/artifacts?per_page=100")
    if err:
        return None, err
    artifacts = data.get("artifacts") if isinstance(data, dict) else []
    if not isinstance(artifacts, list):
        artifacts = []
    reviews = []
    for art in artifacts:
        if not isinstance(art, dict):
            continue
        name = str(art.get("name") or "")
        if "audit" not in name.lower():
            continue
        aid = art.get("id")
        if aid is None:
            continue
        zdata, zerr = _gh_bytes(root, repo, f"actions/artifacts/{aid}/zip")
        if zerr:
            return None, zerr
        reviews.extend(_collect_artifact_reviews(zdata, name, str(aid)))
    return reviews, ""


def _nightly_run_row(root, repo, raw):
    rid = str(raw.get("id") or raw.get("run_number") or "")
    if not rid:
        return None, "nightly: run has no id"
    jobs, jerr = _run_jobs(root, repo, rid)
    if jerr:
        return None, jerr
    reviews, rerr = _run_reviews(root, repo, rid)
    if rerr:
        return None, rerr
    conclusions = [jobs[key] for key in TRACKED_JOBS if key in jobs]
    skipped = bool(conclusions) and all(c.strip().lower() in ("skipped", "neutral", "") for c in conclusions)
    return {
        "run": raw.get("id") or rid,
        "commit": str(raw.get("head_sha") or ""),
        "created_at": str(raw.get("created_at") or ""),
        "conclusion": str(raw.get("conclusion") or ""),
        "skip": skipped,
        "jobs": jobs,
        "needs_review": reviews,
    }, ""


def _last_green_run(runs):
    last = ""
    for run in runs:
        if run.get("skip"):
            continue
        jobs = run.get("jobs") if isinstance(run.get("jobs"), dict) else {}
        relevant = [jobs[k] for k in TRACKED_JOBS if k in jobs]
        if relevant and all(_is_success(_job_conclusion(v)) for v in relevant):
            last = str(run.get("commit") or last)
        elif not relevant and _is_success(str(run.get("conclusion") or "").lower()):
            last = str(run.get("commit") or last)
    return last


def build_nightly(root, stage, commit, base, repo):
    runs_all, err = _fetch_runs(root, repo)
    if err:
        return None, err
    allowed = _range_set(root, base, commit)
    selected = []
    for raw in runs_all:
        sha = str(raw.get("head_sha") or "")
        if allowed is not None:
            if sha not in allowed:
                continue
        elif commit and sha != commit:
            continue
        selected.append(raw)
    rows = []
    for raw in selected:
        row, rerr = _nightly_run_row(root, repo, raw)
        if rerr:
            return None, rerr
        rows.append(row)
    rows.sort(key=lambda r: (str(r.get("created_at") or ""), str(r.get("run") or "")))
    return {
        "commit": commit,
        "from": base,
        "last_green": _last_green_run(rows),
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
