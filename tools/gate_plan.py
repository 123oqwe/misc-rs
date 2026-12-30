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
def gate_stage_for_tag(tag):
    parsed = _parse_tag(tag)
    if parsed is None:
        return None
    major, minor = parsed[0], parsed[1]
    stage = GATE_STAGE_BY_VERSION.get((major, minor))
    if (major, minor) == (1, 0):
        stage = "A" if "-" in tag else "B"
    return stage
def report_step_errors(text, label):
    errors = []
    found = []
    for line in text.splitlines():
        m = re.match(r"^\s*step\s+(\d+)\s*:\s*(.*?)\s*$", line)
        if m:
            found.append((int(m.group(1)), m.group(2).strip()))
    counts = collections.Counter(n for n, _ in found)
    for n in sorted(counts):
        if n < 1 or n > 10:
            errors.append(f"{label}: step {n}: unexpected step line")
        elif counts[n] > 1:
            errors.append(f"{label}: step {n}: duplicate step line")
        elif not next(d for k, d in found if k == n):
            errors.append(f"{label}: step {n}: no content")
    for i in range(1, 10):
        if counts.get(i, 0) == 0:
            errors.append(f"{label}: step {i}: no result")
    if not errors:
        expected = list(range(1, 10)) + ([10] if counts.get(10) else [])
        if [n for n, _ in found] != expected:
            errors.append(f"{label}: step lines out of order")
    return errors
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
def _stage_index(stage):
    return STAGES_ORDER.index(stage) if stage in STAGES_ORDER else -1
def _due(stage, first):
    a, b = _stage_index(stage), _stage_index(first)
    return a >= 0 and b >= 0 and a >= b
def _load_result(path):
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, ""
    if not text.strip():
        return None, text
    try:
        doc = json.loads(text)
        if isinstance(doc, dict):
            return doc, text
    except ValueError:
        pass
    if str(path).endswith((".raw.log", ".stdout.log")):
        return None, text
    doc = {}
    for i, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        m = re.match(r"^\s*(?:commit|Commit)\s*[:=]\s*([0-9a-fA-F]{7,40})\s*$", line)
        if m:
            doc["commit"] = m.group(1)
            continue
        if i == 0 and re.fullmatch(r"\s*[0-9a-fA-F]{7,40}\s*", line):
            doc["commit"] = line.strip()
            continue
        m = re.match(r"^\s*([A-Za-z0-9_-]+)\s*:\s*(.*?)\s*$", line)
        if m:
            doc[m.group(1).lower()] = m.group(2)
    return (doc if doc else None), text
def _commit_of(doc):
    if not isinstance(doc, dict):
        return ""
    for key in ("commit", "Commit", "candidate", "head_sha", "sha"):
        value = doc.get(key)
        if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", value.strip()):
            return value.strip()
    return ""
def _items_of(doc):
    if not isinstance(doc, dict):
        return None
    for key in ("scenes", "results", "rows", "items", "cases", "entries", "checks", "questions", "runs", "files"):
        value = doc.get(key)
        if isinstance(value, (list, dict)):
            return value
    return None
def _is_pass(value):
    if value is True:
        return True
    if isinstance(value, dict):
        value = value.get("status", value.get("result"))
    return str(value).strip().lower() in ("pass", "passed", "ok", "success", "green", "done")
def _gh(root, args, timeout=60):
    try:
        proc = subprocess.run(["gh", *args], cwd=root, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None, None
    if proc.returncode != 0:
        return proc.returncode, None
    return 0, proc.stdout
def _gh_bytes(root, args, timeout=120):
    try:
        proc = subprocess.run(["gh", *args], cwd=root, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None, "gh unavailable or timed out"
    if proc.returncode != 0:
        msg = proc.stderr.decode("utf-8", "replace").strip()[-300:]
        return None, f"gh exit {proc.returncode}: {msg}"
    return proc.stdout, ""
_REPO_OVERRIDE = None
def set_repo_override(repo):
    global _REPO_OVERRIDE
    _REPO_OVERRIDE = repo or None
def _repo_name(root):
    if _REPO_OVERRIDE:
        return _REPO_OVERRIDE
    return os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY") or ""
def _gh_api_result(root, endpoint):
    repo = _repo_name(root)
    if not repo:
        return None, "GH_REPO/GITHUB_REPOSITORY is not set"
    rc, out = _gh(root, ["api", f"repos/{repo}/{endpoint}"])
    if rc is None:
        return None, "gh is not available"
    if rc != 0 or out is None:
        return None, f"gh api {endpoint} failed (exit {rc})"
    try:
        return json.loads(out), ""
    except ValueError as e:
        return None, f"gh api {endpoint}: invalid JSON: {e}"
def _gh_api(root, endpoint):
    data, _ = _gh_api_result(root, endpoint)
    return data
def _load_artifacts_mapping(path):
    """返回 (mapping, duplicate_keys)；重复键不静默合并。"""
    if not path.is_file():
        return None, []
    duplicates = []
    def hook(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                duplicates.append(key)
            out[key] = value
        return out
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=hook)
    except (OSError, ValueError):
        return None, duplicates
    if not isinstance(data, dict):
        return None, duplicates
    return data, duplicates
def _artifact_id(root, stage_dir, filename, doc):
    """只按精确相对路径认 artifact id，同一 basename 的别的路径不算。"""
    data, _dups = _load_artifacts_mapping(stage_dir / "artifacts.json")
    rel = str(filename).replace("\\", "/")
    value = None
    if isinstance(data, dict):
        for key, val in data.items():
            if str(key).replace("\\", "/") == rel:
                value = val
                break
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return str(value)
def _step_for_name(name):
    rel = str(name).replace("\\", "/")
    base = pathlib.Path(rel).name
    sm = re.match(r"^step(\d+)[.-]", base)
    if sm:
        return min(10, int(sm.group(1)))
    if base in ("linux.json", "macos.json", "windows.json"):
        return 1
    if base.startswith("step1-"):
        return 1
    if base == "drill.json" or base.startswith("step2-"):
        return 2
    if base in ("usability.json", "daily.json") or base.startswith("step3-"):
        return 3
    if base in ("audit.json", "nightly.json", "verdicts.json") or base.startswith("step4-"):
        return 4
    if base == "coverage.json" or base.startswith("step5-"):
        return 5
    if base == "mutants.json" or base.startswith("step6-"):
        return 6
    if base == "perf.json" or base.startswith("step7-"):
        return 7
    if base.startswith("finish-") or base in ("judge-all.json", "jobs.json") or base.startswith("step9-"):
        return 9
    if base.startswith("step8-"):
        return 8
    if base.startswith("step10-"):
        return 10
    return 9
def _parse_review(text, path):
    doc = {"path": path, "text": text, "commit": "", "round": None, "token": "", "issue": None, "result": ""}
    m = re.search(r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$", text)
    if m:
        doc["commit"] = m.group(1).strip()
    m = re.search(r"(?m)^\s*Round\s*:\s*(\d+)\s*$", text)
    doc["round_explicit"] = bool(m)
    if m:
        doc["round"] = int(m.group(1))
    if doc["round"] is None:
        fm = re.search(r"-review-(\d+)\.md$", path.name)
        if fm:
            doc["round"] = int(fm.group(1))
    m = re.search(r"(?m)^\s*Token\s*:\s*(\S+)\s*$", text)
    if m:
        doc["token"] = m.group(1).strip()
    m = re.search(r"(?m)^\s*Issue\s*:\s*#?(\d+)\s*$", text)
    if m:
        doc["issue"] = int(m.group(1))
    m = re.search(r"(?m)^\s*Result\s*:\s*(\S+)\s*$", text)
    if m:
        doc["result"] = m.group(1).strip().lower()
    return doc
def _read_acceptance(path):
    try:
        return path.read_text(encoding="utf-8"), ""
    except UnicodeDecodeError:
        return None, f"bad acceptance file {path.name}: not utf-8"
    except OSError:
        return None, f"bad acceptance file {path.name}: cannot read"
def _review_file_errors(path):
    text, err = _read_acceptance(path)
    if err:
        return [err]
    missing = []
    if not re.search(r"(?m)^\s*Commit\s*:\s*[0-9a-fA-F]{40}\s*$", text):
        missing.append("commit is not 40 hex")
    if not re.search(r"(?m)^\s*Round\s*:\s*\d+\s*$", text):
        missing.append("no Round")
    if not re.search(r"(?m)^\s*Result\s*:\s*\S+\s*$", text):
        missing.append("no Result")
    return [f"bad acceptance file {path.name}: {', '.join(missing)}"] if missing else []
def _issue_lookup(root, stage, candidate):
    repo = _repo_name(root)
    owner = repo.split("/", 1)[0] if "/" in repo else ""
    issues = []
    page = 1
    while page <= 50:
        data, err = _gh_api_result(root, f"issues?state=all&per_page=100&page={page}")
        if err:
            return None, f"acceptance issue lookup failed: {err}"
        if not isinstance(data, list):
            return None, "acceptance issue lookup returned no list"
        for item in data:
            if not isinstance(item, dict) or item.get("pull_request"):
                continue
            body = item.get("body") or ""
            info = {"number": item.get("number"), "body": body, "state": item.get("state"), "round": None, "token": "", "commit": "", "batch": "", "author": ""}
            user = item.get("user") if isinstance(item.get("user"), dict) else {}
            info["author"] = str(user.get("login") or "")
            m = re.search(r"(?m)^\s*Round\s*:\s*(\d+)\s*$", body)
            if m:
                info["round"] = int(m.group(1))
            m = re.search(r"(?m)^\s*Token\s*:\s*(\S+)\s*$", body)
            if m:
                info["token"] = m.group(1).strip()
            m = re.search(r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$", body)
            if m:
                info["commit"] = m.group(1).strip()
            m = re.search(r"(?m)^\s*Batch\s*:\s*(\S+)\s*$", body)
            if m:
                info["batch"] = m.group(1).strip()
            if info["author"] and owner and info["author"] != owner:
                continue
            if candidate and info["commit"] and info["commit"] != candidate:
                continue
            if candidate and not info["commit"] and candidate not in body:
                continue
            if info["batch"] and info["batch"] != stage:
                continue
            issues.append(info)
        if len(data) < 100:
            break
        page += 1
    if not issues:
        return None, ""
    issues.sort(key=lambda x: (x.get("round") or 0, x.get("number") or 0))
    return issues[-1], ""
def _task_cards(root):
    tasks_dir = pathlib.Path(root) / "docs" / "tasks"
    if not tasks_dir.is_dir():
        return None
    cards = {}
    for card_file in sorted(tasks_dir.glob("*.json")):
        try:
            doc = json.loads(card_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict):
            continue
        for card in doc.get("tasks", []):
            if isinstance(card, dict) and card.get("id"):
                cards[str(card["id"])] = card
    return cards or None
def _stage_review_cards(cards, stage):
    mapped = {"A": "5", "B": "5"}.get(str(stage), str(stage))
    skeleton = {cid for cid, card in cards.items() if str(cid).startswith("P15-G") and str(card.get("stage") or "") == mapped}
    critical = set()
    for cid, card in cards.items():
        if str(card.get("stage") or "") != mapped:
            continue
        parts = str(cid).split("-")
        letter = parts[1][0] if len(parts) > 1 and parts[1] else ""
        crashes = any(isinstance(case, dict) and case.get("kind") == "crash" for case in (card.get("cases") or []))
        if letter in ("F", "L", "P") or (letter == "R" and crashes):
            critical.add(str(cid))
    return skeleton | critical
def _section_value(body, key, others):
    for line in body.splitlines():
        m = re.search(r"\b" + key + r"\s*:\s*(.*)$", line)
        if not m:
            continue
        value = m.group(1)
        for other in others:
            value = re.split(r"\s+" + other + r"\s*:", value, maxsplit=1)[0]
        return value.strip()
    return ""
def _field_valid(value):
    if not value or len(value) <= 1:
        return False
    return value.strip().lower() not in ("x", "?", "-", "none", "null", "todo", "tbd", "n/a")
def _normalize_model(value):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", str(value or "").lower())).strip()
def _model_recorded(model, models):
    if not isinstance(models, dict):
        return False
    wanted = _normalize_model(model)
    if not wanted:
        return False
    for key, count in models.items():
        try:
            if int(count) <= 0:
                continue
        except (TypeError, ValueError):
            continue
        name = _normalize_model(key)
        if name and (wanted == name or wanted in name or name in wanted):
            return True
    return False
def _session_record_for(root, stage, session):
    if root is None or not re.fullmatch(r"[A-Za-z0-9._-]+", str(session or "")):
        return None
    dirs = [str(stage)] + (["5"] if str(stage) in ("A", "B") else [])
    for name in dirs:
        path = pathlib.Path(root) / "docs" / "evidence" / "gates" / name / f"{session}.json"
        if not path.is_file():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return doc if isinstance(doc, dict) else None
    return None
def _sections_ok(text, root=None, stage=None, candidate=None):
    lines = text.splitlines()
    headings = []
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s*(.*)$", line)
        if m:
            headings.append((i, len(m.group(1)), m.group(2).strip()))
    wanted = [ ("总体通读", r"^总体通读(?:（Opus 5\.6）)?$", ("Opus 5.6",), False), ("状态机", r"^(?:状态机、事务、权限通读|状态机/事务/权限通读)(?:（Fable 5\.2）)?$", ("Fable 5.2",), True),
        ("管得太死的", r"^校验[“\"']管得太死(?:的)?[”\"']?(?:（不过度限制）的通读)?$", ("Opus 5.6", "Fable 5.2"), False),
        ("证据与未运行项", r"^证据与未运行项$", (), False),
    ]
    checks = {name: False for name, _, _, _ in wanted}
    card_sets = {}
    found = {}
    for name, pattern, models, need_cards in wanted:
        for idx, (line_no, level, title) in enumerate(headings):
            if not re.match(pattern, title):
                continue
            end = len(lines)
            for next_no, next_level, _ in headings[idx + 1:]:
                if next_level <= level:
                    end = next_no
                    break
            body = "\n".join(lines[line_no + 1:end])
            if name == "证据与未运行项" and body.strip().lower() == "none":
                checks[name] = True
                break
            session = _section_value(body, "Session", ("Model", "Cards"))
            model = _section_value(body, "Model", ("Session", "Cards"))
            if not _field_valid(session) or not _field_valid(model):
                continue
            if models and model.strip() not in models:
                continue
            cm = re.search(r"(?m)\bCards\s*:\s*(.+)$", body)
            cards = set(re.findall(r"\bP1\d*-[A-Z]\d+\b", cm.group(1))) if cm else set()
            if need_cards:
                if not cards:
                    continue
                card_sets[name] = cards
            found[name] = (session, model, cards)
            checks[name] = True
            break
    if candidate:
        m = re.search(r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{40})\s*$", text)
        commit = m.group(1).strip() if m else ""
        if not commit or commit != candidate:
            checks["总体通读"] = False
    if root is not None and stage is not None:
        cards = _task_cards(root)
        if cards is None:
            checks["状态机"] = False
        else:
            expected = _stage_review_cards(cards, stage)
            if expected and not expected.issubset(card_sets.get("状态机", set())):
                checks["状态机"] = False
        for name, ok in list(checks.items()):
            if not ok or name not in found:
                continue
            session, model, section_cards = found[name]
            record = _session_record_for(root, stage, session)
            if not isinstance(record, dict) or str(record.get("session") or "") != session:
                checks[name] = False
                continue
            if not _model_recorded(model, record.get("models")):
                checks[name] = False
                continue
            rec_cards = {str(x) for x in (record.get("cards") or [])}
            if section_cards and not section_cards.issubset(rec_cards):
                checks[name] = False
                continue
            rec_commit = str(record.get("commit") or "")
            if not rec_commit or (candidate and rec_commit != candidate):
                checks[name] = False
    return checks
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
def _validate_jobs_rows(raw_jobs, candidate, expected_pkg, expected_crit, stage, root):
    errors, due_lines, pending_lines = [], [], []
    jobs, packages, criteria, seen, ids = [], set(), set(), {}, set()
    packages = set()
    criteria = set()
    seen = {}
    ids = set()
    for row in raw_jobs:
        if not isinstance(row, dict):
            errors.append("jobs: bad row")
            continue
        jobs.append(row)
        row_id = str(row.get("id") or "")
        kind = str(row.get("kind") or ("progressive" if row.get("selector") else "job"))
        if kind == "progressive":
            selector = str(row.get("selector") or row_id)
            sysname = str(row.get("system") or "")
            group = str(row.get("group") or "")
            key = (selector, sysname, group)
            if key in seen:
                errors.append(f"{selector}/{sysname}/{group}: duplicate result")
            seen[key] = row
            files = set()
            for sel, _first, author, target, _systems, _groups in PROGRESSIVE_ROWS:
                if sel != selector:
                    continue
                files.add(target if target.endswith(".py") else "tests/" + target + "/tests/outer_" + author.lower() + ".rs")
            if row.get("file") and row.get("file") not in files:
                errors.append(f"{selector}: wrong file")
            if not _is_pass(row.get("status")):
                errors.append(f"{selector}/{sysname}/{group}: {row.get('result') or row.get('status') or 'no result'}")
        else:
            job_id = row_id or str(row.get("selector") or "")
            if not job_id:
                errors.append("jobs: row without id")
                continue
            ids.add(job_id)
            if job_id in seen.get("_jobs", set()):
                errors.append(f"{job_id}: duplicate result")
            seen.setdefault("_jobs", set()).add(job_id)
            status = row.get("status")
            authorized = row.get("authorized", True)
            disclosed = row.get("disclosed", False)
            if job_id == "J16" and not _is_pass(status):
                if not authorized and disclosed and str(status).strip().lower() in ("not run", "not_run", "missing"):
                    pending_lines.append((job_id, row))
                else:
                    errors.append(f"{job_id}: {status or 'no result'}")
            elif job_id == "J16" and _is_pass(status) and not authorized:
                errors.append("J16: ran without authorization")
            elif not _is_pass(status):
                errors.append(f"{job_id}: {status or 'no result'}")
            if job_id == "J14":
                groups = row.get("groups") or []
                if "UX04" not in groups or row.get("full_load") is not True:
                    errors.append("J14: missing UX04 full load")
        for field, val, allowed in ( ("commit", _commit_of(row) or str(row.get("commit") or ""), {candidate} if candidate else set()),
            ("package", str(row.get("package") or ""), {expected_pkg} if expected_pkg else set()),
            ("criteria", str(row.get("criteria") or ""), {expected_crit} if expected_crit else set()),
            ("step", str(row.get("step") or ""), {"9"}),
        ):
            if not val:
                errors.append(f"{row_id or row.get('selector')}: missing {field}")
            elif allowed and val not in allowed:
                errors.append(f"{row_id or row.get('selector')}: {field} mismatch")
        if row.get("package"):
            packages.add(str(row.get("package")))
        if row.get("criteria"):
            criteria.add(str(row.get("criteria")))
    return errors, due_lines, pending_lines, expected_pkg, expected_crit, jobs, packages, criteria, seen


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
    errors, _due, _pending, expected_pkg, expected_crit, jobs, packages, criteria, seen = _validate_jobs_rows(raw_jobs, candidate, expected_pkg, expected_crit, stage, root)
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
def _judge_due(root, stage):
    if root is None:
        return {"regression": 32}, []
    path = pathlib.Path(root) / "evals" / "lines.toml"
    if not path.is_file():
        return {"regression": 32}, []
    try:
        doc = _toml(path)
    except Exception:
        return {"regression": 32}, []
    current = STAGE_RANK.get(stage)
    reg_count = 32
    required = []
    for name, val in doc.items():
        if not isinstance(val, dict):
            continue
        if name == "regression":
            n = val.get("n")
            if type(n) is int and n > 0:
                reg_count = n
            continue
        if not any(k in val for k in ("from", "to", "n", "pass", "runs")):
            continue
        if current is None:
            continue
        frm = STAGE_RANK.get(str(val.get("from") or "1"), 1)
        to = val.get("to")
        to_rank = STAGE_RANK.get(str(to), STAGE_RANK["B"]) if to is not None else STAGE_RANK["B"]
        if frm <= current <= to_rank:
            required.append(name)
    return {"regression": reg_count}, required
# judge-v1: keys are format="judge-v1", commit, stage, result, package, criteria,
# suites (map name -> {"result"/"status","questions","runs","authorized","disclosed"}),
# and not_run (list of disclosed not-run entries). finish-<batch> is not part of
# judge-v1; it is checked separately from step9-finish-<batch>.
JUDGE_V1_SAMPLE = { "format": "judge-v1", "commit": "0" * 40, "stage": "1", "result": "pass", "package": "pkg", "criteria": "criteria-v1", "suites": {
        "regression": {"questions": {f"q{i:02d}": ["pass", "pass", "pass"] for i in range(32)}},
    },
    "not_run": [],
}
def _validate_judge(doc, stage, candidate, label, root=None):
    errors = []
    if not isinstance(doc, dict):
        return [f"{label}: no result"]
    if doc.get("format") != "judge-v1":
        return [f"{label}: judge-all.json is not judge-v1"]
    jc = _commit_of(doc)
    if candidate and jc != candidate:
        errors.append(f"{label}: result is for another commit")
    if doc.get("result") is not None and not _is_pass(doc.get("result")):
        errors.append(f"{label}: {doc.get('message') or doc.get('result')}")
    allowed_stage = {str(stage)} | ({"5"} if stage in ("A", "B") else set())
    if doc.get("stage") and str(doc.get("stage")) not in allowed_stage:
        errors.append(f"{label}: result is for another batch")
    if not str(doc.get("package") or "").strip():
        errors.append(f"{label}: missing package")
    if not str(doc.get("criteria") or "").strip():
        errors.append(f"{label}: missing criteria")
    suites = doc.get("suites")
    if not isinstance(suites, dict):
        suites = {}
    reg = suites.get("regression")
    counts, required = _judge_due(root, stage)
    expected_n = counts.get("regression", 32)
    reg_unauth = (isinstance(reg, dict) and str(reg.get("result", reg.get("status")) or "").strip().lower() in ("not run", "not_run", "missing")
                  and reg.get("authorized") is False
                  and _not_run_disclosure(root, reg, ("regression",)))
    if reg is None:
        errors.append(f"{label}: regression: no result")
    elif reg_unauth:
        pass
    else:
        questions = reg.get("questions") if isinstance(reg, dict) else reg
        if not isinstance(questions, dict) or len(questions) == 0:
            errors.append(f"{label}: regression: 0 rows")
        else:
            if len(questions) != expected_n:
                errors.append(f"{label}: regression: missing rows")
            wrong = 0
            whole_failed = False
            not_run_entries = doc.get("not_run") or []
            disclosed_map = {}
            if isinstance(not_run_entries, list):
                for e in not_run_entries:
                    if isinstance(e, dict) and e.get("question"):
                        disclosed_map[str(e.get("question"))] = e
            for qid, runs in questions.items():
                if not isinstance(runs, list) or len(runs) != 3:
                    errors.append(f"{label}: regression: {qid}: missing runs")
                    continue
                statuses = [str(x).strip().lower() if not isinstance(x, dict) else str(x.get("status", "")).strip().lower() for x in runs]
                if all(s in ("not run", "not_run", "missing") for s in statuses):
                    entry = disclosed_map.get(str(qid))
                    if (not entry or entry.get("authorized") is not False or not _not_run_disclosure(root, entry, ("regression", str(qid)))):
                        errors.append(f"{label}: regression: {qid}: failure rewritten as not run")
                    continue
                if any(s in ("not run", "not_run", "missing") for s in statuses):
                    errors.append(f"{label}: regression: {qid}: failure rewritten as not run")
                    continue
                fails = sum(1 for s in statuses if s != "pass" and s not in ("passed", "ok", "success"))
                wrong += fails
                if fails == 3:
                    whole_failed = True
            if wrong > 3:
                errors.append(f"{label}: regression: below the line")
            if whole_failed:
                errors.append(f"{label}: regression: a whole question failed")
    reg_entries = None
    src = None
    if root is not None:
        try:
            src = _toml(pathlib.Path(root) / "evals" / "lines.toml")
        except Exception:
            src = None
    for name in required:
        entries = None
        if isinstance(src, dict) and isinstance(src.get(name), dict):
            entries = src[name].get("entries")
        keys = [f"{name}.{e}" for e in entries] if isinstance(entries, list) and entries else [name]
        for k in keys:
            if k not in suites:
                errors.append(f"{label}: {k}: no result")
                continue
            v = suites.get(k)
            if isinstance(v, dict):
                status = v.get("result", v.get("status"))
                if status is None:
                    errors.append(f"{label}: {k}: no result")
                elif _is_pass(status):
                    continue
                elif (str(status).strip().lower() in ("not run", "not_run", "missing") and v.get("authorized") is False and _not_run_disclosure(root, v, (k, name))):
                    continue
                else:
                    errors.append(f"{label}: {k}: {v.get('message') or status}")
            else:
                if not _is_pass(v):
                    errors.append(f"{label}: {k}: {v or 'no result'}")
    return errors
def _due_scenes(root, stage):
    info = _scene_due_cases(root, stage)
    return None if info is None else info["scene_ids"]
def _parse_slowdown(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    m = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*%?", text)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None
def _meta_load(path):
    try:
        doc = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None
def _meta_common(meta, candidate, step, label, errors):
    if not isinstance(meta, dict):
        errors.append((step, f"{label}: meta is not readable"))
        return False
    ok = True
    commit = _commit_of(meta) or str(meta.get("commit") or "")
    if not commit:
        errors.append((step, f"{label}: meta has no commit"))
        ok = False
    elif candidate and commit != candidate:
        errors.append((step, f"{label}: result is for another commit"))
        ok = False
    for key in ("start", "end"):
        if not str(meta.get(key) or "").strip():
            errors.append((step, f"{label}: meta has no {key} time"))
            ok = False
    if not isinstance(meta.get("exit_code"), int):
        errors.append((step, f"{label}: meta has no exit code"))
        ok = False
    return ok
def _meta_raw_text(stage_dir, meta, default_name):
    raw = meta.get("raw")
    names = []
    if isinstance(raw, list):
        names = [str(x) for x in raw if str(x).strip()]
    elif isinstance(raw, str) and raw.strip():
        names = [raw.strip()]
    if not names:
        names = [default_name]
    texts = []
    for name in names:
        path = stage_dir / name
        if not path.is_file():
            return None, names
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return None, names
    return "\n".join(texts), names
def _meta_json_text(stage_dir, meta, default_name):
    raw = meta.get("raw") if isinstance(meta, dict) else ""
    stdout = meta.get("stdout") if isinstance(meta, dict) else ""
    candidates = []
    raw_s = raw.strip() if isinstance(raw, str) and raw.strip() else ""
    if raw_s and not raw_s.endswith(".raw.log"):
        candidates.append(raw_s)
    if isinstance(stdout, str) and stdout.strip():
        candidates.append(stdout.strip())
    if raw_s:
        if raw_s.endswith(".raw.log"):
            candidates.append(raw_s[:-8] + ".stdout.log")
        candidates.append(raw_s)
    if not candidates:
        candidates = [default_name, default_name.replace(".raw.log", ".stdout.log"), default_name.replace(".raw.json", ".stdout.log")]
    seen = []
    for name in candidates:
        if name in seen:
            continue
        seen.append(name)
        path = stage_dir / name
        if path.is_file():
            try:
                return path.read_text(encoding="utf-8", errors="replace"), name
            except OSError:
                continue
    return None, candidates
def _prog_matches(prog, path):
    if not prog:
        return False
    pr = str(prog).replace("\\", "/").lower()
    p = str(path).replace("\\", "/").lower()
    base = p.rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0]
    cands = {p, base, stem}
    for mark in ("/tests/", "tests/"):
        if mark in p:
            tail = p.split(mark, 1)[1]
            cands.add(tail)
            cands.add(tail.rsplit(".", 1)[0])
            cands.add(tail.split("/", 1)[0].rsplit(".", 1)[0])
            if p.startswith("crates/") and mark == "/tests/":
                pkg = p.split("/", 1)[1].split("/", 1)[0]
                first = tail.split("/", 1)[0].rsplit(".", 1)[0]
                cands.add(pkg + "::" + first)
    cands.discard("")
    for c in cands:
        if pr == c or pr.endswith("/" + c) or pr.endswith("::" + c) or pr.endswith(" " + c):
            return True
        if pr.startswith(c + ".") or ("." + c + ".") in pr or pr.endswith("." + c):
            return True
    return False
def _fn_matches(name, fn):
    names = {str(name), str(name).rsplit("::", 1)[-1]}
    wanted = {str(fn), "test_" + str(fn)}
    for n in names:
        if n in wanted or n.rsplit("::", 1)[-1] in wanted:
            return True
    return False

from gate_ci import BIG, B_ONLY_SCENES, EXCLUDED_FILES, EXCLUDED_PREFIXES, GATE_SELFTEST_CLASSES, GATE_STAGE_BY_VERSION, JOBS_PARITY, J_DUE_COUNTS, PACKAGES, PROGRESSIVE_ROWS, REAL_EVIDENCE_FILES, RESULT_LABELS, SKIP_PARITY, SMALL, STAGES_ORDER, STAGE_FILES, STAGE_RANK, UX_BY_STAGE, _AUDIT_MOD, _audit_mod, _display_name, _eval_runner, _github_expressions, _has_secret_usage, _if_value, _job_blocks, _job_matrix_oses, _job_parts, _live_guard, _main_guarded, _nightly_jobs, _parity_inspect, _parse_tag, _parse_yaml_list, _run_contains, _secret_names, _steps, _strip_yaml_comments, _toml, assign_slots, check_jobs_run, ci_jobs, compare_exports, compare_hosted, feature_tree, main_proof_errors, nextest_fail_fast_errors, normalize_ci, provenance_errors, requeue_after_removal, route_table, run_nextest, secrets_reachable, testkit_errors, unchanged_errors, watch_offline
from gate_steps1 import _ca_marker_states, _entries_state, _ev_step1, _ev_step2, _ev_step3, _ev_step4, _ev_step5, _ev_step6, _ev_step7, _parse_test_log, _parse_test_log_entries, _progressive_raw_states, _raw_stage_evidence, _raw_text_status, _scene_due_cases
from gate_steps2 import _disclosed_suites, _ev_pending_gate, _ev_step9, _mutant_critical, _mutant_verdict_errors, _no_mutants_messages, _not_run_disclosure, _parse_finish_runs, _raw_row_passed, _verdicts_doc, _verdicts_entries, _verdicts_map, fin_run_pass
from gate_result import DRILL_FILES, _accepted_status, _branch_contains, _ensure_commit, _expected_gate_app, _gate_candidate, _git, _git_text, _has_commit, _real_clock_ok, _stage_report_tail, _stage_result_errors, digest_lines, gate_passed_errors, packaged_paths, release_errors, stage_report, tree_digest
from gate_cli import _expand_tokens, _last_nightly_segment, _parse_duration_seconds, _print_errors, _record_not_run, _record_note_value, _record_notes, _run_recorded, _utc_now, artifact_id_command, cheap_steps_errors, due_python_command, main, outer_eval_lines, record_command, selftest_command, session_record_command
