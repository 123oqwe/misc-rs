"""Nightly manifest, per-run verdict and review-item checks (#399)."""
import json
import pathlib
import re
import subprocess

SYSTEMS = ("linux", "macos", "windows")
BENIGN = {"ok", "pass", "passed", "fine", "good", "no problem", "not a violation",
          "no violation", "没问题", "好的", "正常", "可以", "合规", "不是违规"}
VIOLATION = {"violation", "bad", "fail", "failed", "违规", "不合规", "是违规"}
FIX_MISSING = "__fix_missing__"
TRACKED_JOBS = ("scenarios", "crash", "faults", "walk")
_NO_ENTRY = object()


class MissingVerdict(str):
    """Error marker: nobody wrote a verdict for this item (cheap steps may warn only)."""
STAGE_RANK = {"0": 0, "1": 1, "2A": 2, "2B": 3, "3": 4, "4": 5, "A": 6, "B": 8}
GIT_ID = re.compile(r"^[0-9a-fA-F]{7,40}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")
CONCLUSIONS = {"success", "failure", "cancelled", "skipped", "neutral", "timed_out",
               "action_required", "stale", "startup_failure"}
STATUSES = {"queued", "in_progress", "completed", "waiting", "requested", "pending"}
JOB_VALUES = CONCLUSIONS | STATUSES


def _commit_id(value):
    return isinstance(value, str) and GIT_ID.fullmatch(value) is not None


def _ts(value):
    return isinstance(value, str) and TS_RE.fullmatch(value) is not None


def _pos_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _nonneg_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _conclusion_ok(value):
    return value is None or (isinstance(value, str)
                             and (not value.strip() or value.strip().lower() in CONCLUSIONS))


def _status_ok(value):
    return isinstance(value, str) and value.strip().lower() in STATUSES


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _section(verdicts, name):
    if not isinstance(verdicts, dict):
        return {}
    value = verdicts.get(name)
    return value if isinstance(value, (dict, list)) else {}

def _find_entry(section, keys):
    keys = [str(k) for k in keys if k]
    if isinstance(section, dict):
        for key in keys:
            if key in section:
                return section[key]
        return _NO_ENTRY
    if isinstance(section, list):
        for item in section:
            if not isinstance(item, dict):
                continue
            for field in ("key", "id", "run", "run_id"):
                value = str(item.get(field) or "")
                if value and value in keys:
                    return item
    return _NO_ENTRY

def _entry_commit_ok(entry, top_commit, candidate):
    if not isinstance(entry, dict) or not top_commit:
        return False
    if candidate and top_commit != candidate:
        return False
    entry_commit = str(entry.get("commit") or "").strip()
    if entry_commit and candidate and entry_commit != candidate:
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
    if entry is _NO_ENTRY:
        return [MissingVerdict(prefix), MissingVerdict(f"step 4: {key}: needs a verdict")], None
    if not isinstance(entry, dict):
        return [prefix, f"step 4: {key}: verdict rejected: entry is not an object"], None
    if not _entry_commit_ok(entry, top_commit, candidate):
        return [prefix, f"step 4: {key}: verdict rejected: commit mismatch (needs a verdict)"], None
    original = {k: v for k, v in item.items() if k != "system"} if isinstance(item, dict) else item
    if "item" not in entry or canon(entry.get("item")) not in (canon(item), canon(original)):
        return [prefix, f"step 4: {key}: verdict rejected: item mismatch (needs a verdict)"], None
    word = _verdict_word(entry)
    norm = word.strip().lower()
    if norm in VIOLATION:
        return [f"step 4: {key}: verdict rejected: verdict is {word}"], None
    if norm not in BENIGN:
        return [f"step 4: {key}: verdict rejected: bad verdict {word or '(missing)'}"], None
    return [], f"step 4: needs_review {key}: {word}"
def _job_conclusion(value):
    if isinstance(value, dict):
        value = value.get("conclusion", value.get("status", value.get("result")))
    if value is None:
        return "missing"
    return str(value).strip().lower() or "missing"

def _job_key(name):
    return re.sub(r"(?:\s+\([^()]*\))+$", "", str(name or "").strip())

def _is_success(conclusion): return conclusion in ("success", "passed", "pass", "ok")

def _merge_job_value(old, value):
    a, b = _job_conclusion(old), _job_conclusion(value)
    if _is_success(a) and _is_success(b): return "success"
    if a in ("skipped", "neutral") and b in ("skipped", "neutral"): return "skipped"
    return "failure"

def _green_run_id(value):
    if _pos_int(value):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
        return number if number > 0 else None
    return None

def _first_field(entry, keys):
    for key in keys:
        if key in entry:
            return entry.get(key)
    return None

def _git_out(root, *args):
    try:
        proc = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None

def _resolve_commit(root, rev):
    out = _git_out(root, "rev-parse", "--verify", f"{rev}^{{commit}}")
    return out.strip().lower() if out else None

def _same_commit(root, a, b):
    if str(a).strip().lower() == str(b).strip().lower():
        return True
    if _git_out(root, "rev-parse", "--git-dir") is None:
        return False
    fa, fb = _resolve_commit(root, str(a).strip()), _resolve_commit(root, str(b).strip())
    return fa is not None and fa == fb

def _fix_in_green(root, fix, green, red=None):
    if not fix or not green:
        return False
    if _git_out(root, "rev-parse", "--git-dir") is None:
        if fix.lower() == green.lower():
            return True
        if red and fix.lower() == str(red).strip().lower():
            return False
        return None
    fix_full = _resolve_commit(root, fix)
    green_full = _resolve_commit(root, green)
    if fix_full is None or green_full is None:
        return False
    if red:
        red_full = _resolve_commit(root, red)
        if red_full is None:
            return False
        if fix_full == red_full:
            return False
        if _git_out(root, "merge-base", "--is-ancestor", fix_full, red_full) is not None:
            return False
    if fix_full == green_full:
        return True
    return _git_out(root, "merge-base", "--is-ancestor", fix_full, green_full) is not None

def _nightly_verdict_eval(entry, top_commit, candidate, later_green=None,
                          red_commit="", green_commits=None, root=None):
    if not isinstance(entry, dict):
        return None, "entry is not an object"
    if not top_commit or (candidate and top_commit != candidate):
        return None, "commit mismatch"
    ec = str(entry.get("commit") or "").strip()
    if ec and candidate and ec != candidate:
        return None, "commit mismatch"
    if not ec and not top_commit:
        return None, "missing commit"
    word = _verdict_word(entry)
    if word.strip().lower() in VIOLATION:
        return None, f"verdict is {word}"
    fix = _first_field(entry, ("fixed_by", "fix_commit", "fix", "resolved_by", "fixed_commit"))
    fix_text = fix.strip() if isinstance(fix, str) and _commit_id(fix.strip()) else ""
    reason = _first_field(entry, ("reason", "why", "scaffold", "test_scaffold",
                                  "scaffold_reason", "架子"))
    reason_text = reason.strip() if isinstance(reason, str) and reason.strip() else ""
    green = _first_field(entry, ("green_run", "later_green_run", "green", "green_run_id",
                                 "later_green", "green_run_number"))
    green_id = _green_run_id(green)
    if green_id is None:
        return None, "green_run missing or bad"
    if later_green is not None and green_id not in later_green:
        return None, f"green_run {green_id} is not a later green run"
    if not fix_text and not reason_text:
        return None, "no fix or reason"
    if fix_text and red_commit:
        if root is not None:
            if _same_commit(root, fix_text, red_commit):
                return None, "fix is the red commit"
        elif fix_text.strip().lower() == str(red_commit).strip().lower():
            return None, "fix is the red commit"
    if fix_text and root is not None and _git_out(root, "rev-parse", "--git-dir") is not None:
        fix_full = _resolve_commit(root, fix_text)
        if fix_full is None:
            return FIX_MISSING, "fix commit not found"
        green_commit = str(green_commits.get(green_id) or "") if green_commits else ""
        if green_commit:
            green_full = _resolve_commit(root, green_commit)
            if green_full is not None and fix_full != green_full and \
                    _git_out(root, "merge-base", "--is-ancestor", fix_full, green_full) is None:
                return FIX_MISSING, "fix commit is not in the green commit"
    if fix_text and root is not None and green_commits:
        green_commit = str(green_commits.get(green_id) or "")
        if _fix_in_green(root, fix_text, green_commit, red_commit or None) is False:
            return None, "fix is not in the green commit"
    return f"{fix_text or reason_text} green_run={green_id}", ""


def _nightly_verdict_ok(entry, top_commit, candidate, later_green=None,
                       red_commit="", green_commits=None, root=None):
    ok, _why = _nightly_verdict_eval(entry, top_commit, candidate, later_green,
                                     red_commit, green_commits, root)
    return ok
def _review_item_errors(item, where, need_system):
    if not isinstance(item, dict):
        return [f"{where} is not an object"]
    errs = []
    if not isinstance(item.get("id"), str) or not item["id"].strip():
        errs.append(f"{where}: bad id")
    system = item.get("system")
    if ("system" in item or need_system) and (not isinstance(system, str) or system not in SYSTEMS):
        errs.append(f"{where}: bad system")
    req = item.get("request")
    if "request" in item and not isinstance(req, dict):
        errs.append(f"{where}: request is not an object")
    else:
        req = req if isinstance(req, dict) else {}
        if "method" not in req:
            errs.append(f"{where}: missing request method")
        elif not isinstance(req.get("method"), str) or not req["method"].strip():
            errs.append(f"{where}: bad request method")
        for key in ("what", "path", "url"):
            if key in req and (not isinstance(req[key], str) or not req[key].strip()):
                errs.append(f"{where}: bad request {key}")
        if not any(isinstance(req.get(k), str) and req[k].strip() for k in ("what", "path", "url")):
            errs.append(f"{where}: missing request what/path/url")
        if "at_ms" in req and not _nonneg_int(req["at_ms"]):
            errs.append(f"{where}: bad request at_ms")
        for key in ("at", "time"):
            if key in req and not (_nonneg_int(req[key]) or (isinstance(req[key], str) and req[key].strip())):
                errs.append(f"{where}: bad request {key}")
        if not any((_nonneg_int(req.get(k)) or (isinstance(req.get(k), str) and req[k].strip()))
                   for k in ("at_ms", "at", "time")):
            errs.append(f"{where}: missing request time")
    return errs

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

def _nightly_jobs(run):
    jobs = run.get("jobs") if isinstance(run, dict) else None
    if isinstance(jobs, list):
        out = {}
        for row in jobs:
            if not isinstance(row, dict):
                continue
            name = row.get("name")
            if isinstance(name, str):
                value = row.get("conclusion", row.get("status", row.get("result")))
                if name not in out:
                    out[name] = value
                else:
                    out[name] = _merge_job_value(out[name], value)
        return out
    return jobs if isinstance(jobs, dict) else {}

def _need_walk(run, stage):
    return (STAGE_RANK.get(str(stage), 0) >= STAGE_RANK.get("4", 5) and run.get("walk_due") is not False)

def _run_jobs_by_key(run):
    out = {}
    for name, value in _nightly_jobs(run).items():
        key = _job_key(name)
        val = _job_conclusion(value)
        out[key] = val if key not in out else _merge_job_value(out[key], val)
    return out

def _run_is_green(run, stage):
    if not isinstance(run, dict) or run.get("skip") is not False:
        return False
    by_key = _run_jobs_by_key(run)
    required = ["scenarios", "crash", "faults"]
    if _need_walk(run, stage):
        required.append("walk")
    return all(job in by_key and _is_success(by_key[job]) for job in required)

def _last_green_run(runs, stage):
    last = ""
    for run in runs or []:
        if _run_is_green(run, stage):
            last = str(run.get("commit") or last)
    return last

def _manifest_jobs_errors(raw_jobs, rid):
    if not isinstance(raw_jobs, (dict, list)):
        return [f"nightly.json: run {rid} jobs is missing or not an object"]
    rows = raw_jobs if isinstance(raw_jobs, list) else [{"name": k, "conclusion": v} for k, v in raw_jobs.items()]
    errs = []
    seen = set()
    for j, row in enumerate(rows, 1):
        name = row.get("name") if isinstance(row, dict) else None
        if not isinstance(name, str) or not name.strip():
            errs.append(f"nightly.json: run {rid} jobs: bad job row {j}")
            continue
        key = name.strip()
        if key in seen:
            errs.append(f"nightly.json: run {rid} job {name}: duplicate")
        seen.add(key)
        val = row.get("conclusion", row.get("status", row.get("result")))
        if not isinstance(val, str) or val.strip().lower() not in JOB_VALUES:
            errs.append(f"nightly.json: run {rid} job {name}: bad conclusion")
    return errs

def _system_job_not_success(run, system):
    raw = run.get("system_jobs")
    if not isinstance(raw, dict) or system not in raw:
        return False
    return not _is_success(_job_conclusion(raw.get(system)))
def _check_nightly_run(run, idx, verdicts, top_commit, candidate, stage, last_green, errors, lines,
                       later_green=None, root=None, green_commits=None):
    raw_rid = run.get("run") if run.get("run") is not None else run.get("id")
    if not _pos_int(raw_rid):
        what = "no id" if raw_rid in (None, "") else "bad id"
        errors.append(f"nightly.json: run row {idx} has {what}")
        return
    rid = str(raw_rid)
    commit = run.get("commit")
    if not _commit_id(commit):
        errors.append(f"nightly.json: run {rid} commit is missing or not a commit id")
    if not isinstance(run.get("skip"), bool):
        errors.append(f"nightly.json: run {rid} skip is missing or not a boolean")
    reviews = run.get("needs_review")
    if not isinstance(reviews, list):
        errors.append(f"nightly.json: run {rid} needs_review is missing or not a list")
    else:
        for i, item in enumerate(reviews, 1):
            where = f"nightly.json: run {rid} needs_review item {i}"
            errors.extend(_review_item_errors(item, where, True))
    errors.extend(_manifest_jobs_errors(run.get("jobs"), rid))
    if "walk_due" in run and not isinstance(run.get("walk_due"), bool):
        errors.append(f"nightly.json: run {rid} walk_due is not a boolean")
    if "created_at" in run and not _ts(run.get("created_at")):
        errors.append(f"nightly.json: run {rid} created_at is not a timestamp")
    system_jobs = run.get("system_jobs")
    if "system_jobs" in run and (
            not isinstance(system_jobs, dict)
            or any(k not in SYSTEMS or not isinstance(v, str)
                   or v.strip().lower() not in CONCLUSIONS
                   for k, v in system_jobs.items())):
        errors.append(f"nightly.json: run {rid} system_jobs is bad")
    missing_audits = run.get("missing_audits", [])
    if not isinstance(missing_audits, list) or any(
            not isinstance(x, str) or x not in SYSTEMS for x in missing_audits):
        errors.append(f"nightly.json: run {rid} missing_audits is bad")
        missing_audits = []
    concl = run.get("conclusion")
    if "conclusion" in run and (not isinstance(concl, str) or not _conclusion_ok(concl)):
        errors.append(f"nightly.json: run {rid} conclusion is not a run conclusion")
    if run.get("skip") is True and (not commit or commit != last_green):
        shown = commit[:7] if isinstance(commit, str) else str(commit)
        errors.append(f"nightly: run {rid} says skip but {shown} is not the last green commit")
    by_key = _run_jobs_by_key(run)
    required = ["scenarios", "crash", "faults"]
    if _need_walk(run, stage):
        required.append("walk")
    if run.get("skip") is True:
        for job in required:
            conclusion = by_key.get(job)
            if conclusion is None:
                errors.append(f"nightly: run {rid} {job}: missing on skipped run")
            elif conclusion not in ("skipped", "neutral"):
                errors.append(f"nightly: run {rid} {job}: {conclusion} on skipped run")
    elif run.get("skip") is not True:
        for job in required:
            conclusion = by_key.get(job, "missing")
            if _is_success(conclusion):
                continue
            section = _section(verdicts, "nightly")
            entry = _find_entry(section, [f"{rid}/{job}", rid])
            if entry is _NO_ENTRY:
                errors.append(MissingVerdict(f"nightly: run {rid} {job}: {conclusion} has no verdict"))
                continue
            ok, why = _nightly_verdict_eval(entry, top_commit, candidate, later_green,
                                            str(run.get("commit") or ""), green_commits, root)
            if ok == FIX_MISSING:
                errors.append(f"nightly: run {rid} {job}: verdict rejected: 找不到这个提交，要写合进 `main` 的那个，不是分支上的")
                continue
            if not ok:
                errors.append(f"nightly: run {rid} {job}: verdict rejected: {why}")
                continue
            lines.append(f"step 4: nightly {rid}/{job}: {conclusion} {ok}")
    for system in missing_audits:
        key = f"{rid}/{system}/audit"
        section = _section(verdicts, "nightly")
        entry = _find_entry(section, [key, f"{rid}/audit:{system}",
                                      f"{rid}/audit/{system}", f"{rid}/audit {system}"])
        if not _system_job_not_success(run, system):
            errors.append(f"nightly: run {rid} audit/{system}: 作业成功了却没有核账单，写结论也不行")
            continue
        if entry is _NO_ENTRY:
            errors.append(MissingVerdict(f"nightly: run {rid} audit/{system}: missing audit has no verdict"))
            continue
        ok, why = _nightly_verdict_eval(entry, top_commit, candidate, later_green,
                                        str(run.get("commit") or ""), green_commits, root)
        if ok == FIX_MISSING:
            errors.append(f"nightly: run {rid} audit/{system}: verdict rejected: 找不到这个提交，要写合进 `main` 的那个，不是分支上的")
        elif not ok:
            errors.append(f"nightly: run {rid} audit/{system}: verdict rejected: {why}")
        else:
            lines.append(f"step 4: nightly {rid}/audit/{system}: missing audit {ok}")
    for ident, system, item in _nightly_review_items(run):
        key = f"{rid}/{system}/{ident}"
        errs, line = _check_review_item(key, item, verdicts, top_commit, candidate)
        errors.extend(errs)
        if line:
            lines.append(line)

def _later_green_ids(runs, start, stage):
    ids = set()
    for row in runs[start:]:
        if not isinstance(row, dict) or not _run_is_green(row, stage):
            continue
        raw_id = row.get("run") if row.get("run") is not None else row.get("id")
        if _pos_int(raw_id):
            ids.add(raw_id)
    return ids


def nightly_errors(nightly, verdicts, stage, candidate, root=None):
    errors = []
    lines = []
    if not isinstance(nightly, dict):
        return ["nightly.json: no result: nobody collected the nightly runs"], []
    commit = nightly.get("commit")
    if not _commit_id(commit):
        errors.append("nightly.json: commit is missing or not a commit id")
    elif candidate and commit != candidate:
        errors.append("nightly.json: result is for another commit")
    if not _commit_id(nightly.get("from")):
        errors.append("nightly.json: from is missing or not a commit id")
    runs = nightly.get("runs")
    if not isinstance(runs, list):
        return errors + ["nightly.json: runs is missing or not a list"], lines
    if not runs:
        return errors + ["nightly.json: runs is empty"], lines
    top_commit = str(verdicts.get("commit") or "") if isinstance(verdicts, dict) else ""
    if isinstance(verdicts, dict) and verdicts and not top_commit:
        errors.append(f"{stage}-verdicts.json: missing commit")
    if top_commit and candidate and top_commit != candidate:
        errors.append(f"{stage}-verdicts.json: verdicts are for another commit")
    computed = _last_green_run(runs, stage)
    declared = nightly.get("last_green")
    if not isinstance(declared, str) or (declared and not _commit_id(declared)):
        errors.append("nightly.json: last_green is missing or not a commit id")
    elif declared != computed:
        errors.append(f"nightly.json: last_green {declared[:7]} does not match runs' last green {computed[:7]}")
    seq_last = ""
    green_commits = {}
    for row in runs:
        if isinstance(row, dict):
            rid = row.get("run") if row.get("run") is not None else row.get("id")
            if _pos_int(rid):
                green_commits[rid] = str(row.get("commit") or "")
    for idx, run in enumerate(runs, 1):
        if not isinstance(run, dict):
            errors.append(f"nightly.json: run row {idx} is not an object")
            continue
        seq_last = str(run.get("commit") or seq_last) if _run_is_green(run, stage) else seq_last
        later_green = _later_green_ids(runs, idx, stage)
        _check_nightly_run(run, idx, verdicts, top_commit, candidate, stage, seq_last, errors,
                           lines, later_green, root, green_commits)
    return errors, lines

def _nightly_from_disk(stage_dir):
    path = pathlib.Path(stage_dir) / "nightly.json"
    if not path.is_file():
        return None, ""
    try:
        return json.loads(path.read_text(encoding="utf-8")), ""
    except (OSError, ValueError) as exc:
        return None, f"nightly.json: cannot read: {exc}"
