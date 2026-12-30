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
def _step9_finish(stage_dir, stage, candidate, errors, docs):
    if stage not in ("A", "B"):
        single_finish = stage_dir / f"step9-finish-{stage}.meta.json"
        if single_finish.is_file():
            meta = _meta_load(single_finish)
            if not _meta_common(meta, candidate, 9, f"finish-{stage}", errors):
                docs[f"finish-{stage}.json"] = ({"commit": candidate, "run": "", "result": "fail", "message": "finish: meta is not readable", "runs": []}, "")
            else:
                raw_text, _ = _meta_raw_text(stage_dir, meta, f"step9-finish-{stage}.raw.log")
                if raw_text is None or not raw_text.strip():
                    errors.append((9, f"finish-{stage}: raw output missing"))
                    docs[f"finish-{stage}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": "finish: raw output missing",
                                                     "runs": []}, "")
                else:
                    runs_parsed = _parse_finish_runs(raw_text)
                    if runs_parsed is None:
                        errors.append((9, f"finish-{stage}: cannot read raw output"))
                        docs[f"finish-{stage}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": "finish: cannot read raw output",
                                                         "runs": []}, "")
                    else:
                        ok = meta.get("exit_code") == 0 and len(runs_parsed) == 3 and all(x == "pass" for x in runs_parsed)
                        docs[f"finish-{stage}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "pass" if ok else "fail",
                                                         "message": "" if ok else "finish runs did not all pass",
                                                         "runs": runs_parsed}, "")
        fake_meta = stage_dir / "step9-fake.meta.json"
        fake_ok = True
        fake_msg = ""
        if not fake_meta.is_file():
            errors.append((9, "fake: no result"))
            fake_ok = False
            fake_msg = "fake: no result"
        else:
            meta = _meta_load(fake_meta)
            if not isinstance(meta, dict):
                errors.append((9, "cannot read step9-fake.meta.json"))
                fake_ok = False
                fake_msg = "cannot read step9-fake.meta.json"
            elif not _meta_common(meta, candidate, 9, "fake run", errors):
                fake_ok = False
                fake_msg = "fake run: meta is not readable"
            if fake_ok:
                raw_text, _ = _meta_raw_text(stage_dir, meta, "step9-fake.raw.log")
                if raw_text is None or not raw_text.strip():
                    errors.append((9, f"finish-{stage}: fake run: raw output missing"))
                    fake_ok = False
                    fake_msg = "fake run: raw output missing"
                elif meta.get("exit_code") != 0 or not fin_run_pass(raw_text):
                    fake_ok = False
                    fake_msg = f"finish-{stage}: runs did not all pass"
                    errors.append((9, fake_msg))
        finish_key = f"finish-{stage}.json"
        cur_doc = docs.get(finish_key, ({}, ""))[0]
        if finish_key in docs and (not fake_ok or not isinstance(cur_doc, dict) or cur_doc.get("result") != "pass"):
            docs[finish_key] = ({"commit": candidate, "run": "", "result": "fail",
                                  "message": fake_msg or (cur_doc.get("message") if isinstance(cur_doc, dict) else "") or "finish did not pass",
                                  "runs": cur_doc.get("runs", []) if isinstance(cur_doc, dict) else []}, "")

def _step9_judge(stage_dir, stage, candidate, errors):
    judge_meta_path = stage_dir / "step9-judge-all.meta.json"
    judge_doc = None
    if judge_meta_path.is_file():
        meta = _meta_load(judge_meta_path)
        if not _meta_common(meta, candidate, 9, "judge-all", errors):
            judge_doc = {"commit": candidate, "result": "fail", "message": "judge-all: meta is not readable"}
        else:
            jpath = stage_dir / "judge-all.json"
            parsed = None
            if jpath.is_file():
                try:
                    parsed = json.loads(jpath.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    parsed = None
            if not isinstance(parsed, dict):
                errors.append((9, "judge: no result"))
                judge_doc = {"commit": candidate, "result": "fail", "message": "judge: no result"}
            else:
                judge_doc = parsed
                if not _commit_of(judge_doc):
                    judge_doc["commit"] = candidate
                if not judge_doc.get("stage"):
                    judge_doc["stage"] = stage
                if "result" not in judge_doc:
                    judge_doc["result"] = "pass" if meta.get("exit_code") == 0 else "fail"
                if meta.get("exit_code") != 0:
                    judge_doc["result"] = "fail"
                    judge_doc["message"] = f"judge: exited {meta.get('exit_code')}"
    return judge_doc

def _step9_reg_rows(root, stage_dir, candidate, judge_doc, errors):
    reg_metas = [p for p in sorted(stage_dir.glob("step9-regression*.meta.json"))]
    reg_rows = []
    reg_present = bool(reg_metas)
    reg_ok = True
    reg_not_run = False
    if not (isinstance(judge_doc, dict) and isinstance(judge_doc.get("suites"), dict) and judge_doc["suites"].get("regression") is not None):
        for mpath in reg_metas:
            meta = _meta_load(mpath)
            label = mpath.name.replace(".meta.json", "")
            if not isinstance(meta, dict):
                errors.append((9, f"{label}: meta is not readable"))
                reg_ok = False
                continue
            if str(meta.get("status") or "").strip().lower() in ("not_run", "not run"):
                if meta.get("exit_code") not in (None, 0):
                    errors.append((9, f"{label}: exited {meta.get('exit_code')}"))
                    reg_ok = False
                    continue
                if meta.get("authorized") is not False:
                    errors.append((9, f"{label}: not run but authorized"))
                    reg_ok = False
                    continue
                if not _not_run_disclosure(root, meta, ("regression", label, label.replace("step9-", ""))):
                    errors.append((9, f"{label}: not run without disclosure"))
                    reg_ok = False
                    continue
                reg_not_run = True
                continue
            if not _meta_common(meta, candidate, 9, label, errors):
                reg_ok = False
                continue
            log_text, _log_names = _meta_raw_text(stage_dir, meta, mpath.name.replace(".meta.json", ".raw.log"))
            if log_text is None or not log_text.strip():
                errors.append((9, f"{mpath.name.replace('.meta.json','')}: raw output missing"))
                reg_ok = False
                continue
            raw_name = meta.get("rows") or meta.get("raw")
            if isinstance(raw_name, list):
                raw_name = raw_name[0] if raw_name else ""
            if not raw_name:
                raw_name = mpath.name.replace(".meta.json", ".raw.jsonl")
            rpath = stage_dir / str(raw_name)
            if not rpath.is_file() or not rpath.read_text(encoding="utf-8", errors="replace").strip():
                errors.append((9, f"{mpath.name.replace('.meta.json','')}: raw rows missing"))
                reg_ok = False
                continue
            for line in rpath.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.strip():
                    try:
                        row = json.loads(line)
                    except ValueError:
                        reg_ok = False
                        continue
                    if isinstance(row, dict):
                        reg_rows.append(row)
    return reg_rows, reg_present, reg_ok, reg_not_run

def _step9_reg_suites(root, stage_dir, candidate, judge_doc, docs, reg_rows, reg_present, reg_ok, reg_not_run):
    if isinstance(judge_doc, dict):
        suites = judge_doc.setdefault("suites", {})
        if not isinstance(suites, dict):
            suites = {}
            judge_doc["suites"] = suites
        has_reg = suites.get("regression") is not None
        disclosed_set = {str(x).lower() for x in _disclosed_suites(root)}
        if not has_reg:
            if reg_not_run and reg_ok:
                suites["regression"] = {"result": "not run", "authorized": False, "disclosed": True}
                docs["judge-all.json"] = (judge_doc, "")
            elif not reg_present and "regression" in disclosed_set:
                suites["regression"] = {"result": "not run", "authorized": False, "disclosed": True}
                docs["judge-all.json"] = (judge_doc, "")
    if reg_present and judge_doc is not None and not reg_not_run and not ( isinstance(judge_doc.get("suites"), dict)
            and judge_doc["suites"].get("regression") is not None):
        questions = {}
        for row in reg_rows:
            task = str(row.get("task") or "")
            if not task:
                continue
            try:
                run_no = int(row.get("run") or 0)
            except Exception:
                run_no = 0
            if not (1 <= run_no <= 3):
                continue
            ok = _raw_row_passed(row)
            questions.setdefault(task, ["fail", "fail", "fail"])[run_no - 1] = "pass" if ok else "fail"
        suites = judge_doc.setdefault("suites", {})
        if not isinstance(suites, dict):
            suites = {}
            judge_doc["suites"] = suites
        suites["regression"] = {"questions": questions, "result": "pass" if questions and reg_ok and all(
            all(s == "pass" for s in v) for v in questions.values()) else "fail"}
        docs["judge-all.json"] = (judge_doc, "")

def _job_test_state(test_status, selector, system):
    st = test_status.get(system, {})
    val = st.get(selector)
    if val is None:
        val = st.get("test_" + selector)
    return str(val or "not run")

def _job_combined_state(test_status, parts):
    states = []
    for selector, systems in parts:
        for system in systems:
            states.append(_job_test_state(test_status, selector, system))
    if any(s == "fail" for s in states):
        return "fail"
    if states and all(s == "pass" for s in states):
        return "pass"
    return "not run"

def _step9_ca_row(jid, candidate, package, criteria, ca_marker, test_status):
    pat = re.compile(r"(?:^|_)ca" + re.escape(jid[2:].lower()) + r"(?:_|$)")
    matched = [str(ca_marker.get(sysname, {}).get(jid)) for sysname in ("linux", "macos", "windows") if ca_marker.get(sysname, {}).get(jid)]
    if not matched:
        for sysname in ("linux", "macos", "windows"):
            for k, v in test_status.get(sysname, {}).items():
                if pat.search(k.lower()):
                    matched.append(str(v))
    if any(s == "fail" for s in matched):
        status = "fail"
    elif matched and all(s == "pass" for s in matched):
        status = "pass"
    else:
        status = "no result"
    return {"id": jid, "commit": candidate, "package": package, "criteria": criteria, "step": "9", "status": status,
            "authorized": True, "disclosed": False}

def _step9_j16_row(root, stage_dir, candidate, errors, disclosed):
    jm = stage_dir / "step9-j16.meta.json"
    authorized = False
    status = "not run"
    j16_disclosed = any(str(x).strip().lower() in ("j16", "one_agent_or_a_team_on_the_same_money") for x in disclosed)
    if jm.is_file():
        meta = _meta_load(jm)
        if isinstance(meta, dict):
            m_status = str(meta.get("status") or "").strip().lower()
            authorized = meta.get("authorized") is True
            j16_disclosed = _not_run_disclosure( root, meta, ("J16", "one_agent_or_a_team_on_the_same_money"))
            if m_status in ("not_run", "not run"):
                if not str(meta.get("commit") or "").strip():
                    errors.append((9, "J16: meta has no commit"))
                    status = "fail"
                elif candidate and _commit_of(meta) != candidate:
                    errors.append((9, "J16: result is for another commit"))
                    status = "fail"
                elif meta.get("exit_code") not in (None, 0):
                    errors.append((9, f"J16: exited {meta.get('exit_code')}"))
                    status = "fail"
                elif authorized:
                    errors.append((9, "J16: authorized but not run"))
                    status = "fail"
                elif not j16_disclosed:
                    errors.append((9, "J16: not run without disclosure"))
                    status = "not run"
                else:
                    status = "not run"
            elif _meta_common(meta, candidate, 9, "J16", errors):
                raw_text, _ = _meta_raw_text(stage_dir, meta, "step9-j16.raw.log")
                if raw_text is None or not raw_text.strip():
                    errors.append((9, "J16: raw output missing"))
                    status = "fail"
                else:
                    j16_state, j16_msg = _raw_text_status(raw_text, meta.get("exit_code"), "J16", errors, 9)
                    if meta.get("exit_code") != 0:
                        errors.append((9, f"J16: exited {meta.get('exit_code')}"))
                        status = "fail"
                    elif j16_state == "fail":
                        errors.append((9, j16_msg or "J16: failed in raw output"))
                        status = "fail"
                    elif authorized:
                        status = "pass"
                    else:
                        errors.append((9, "J16: ran without authorization"))
                        status = "fail"
            else:
                status = "fail"
    row = {"id": "J16", "groups": [], "authorized": authorized, "disclosed": j16_disclosed}
    if status == "pass":
        row["status"] = "pass"
    elif status == "fail":
        row.update(status="fail")
    else:
        row.update(status="not run")
    return row

def _step9_regular_row(jid, parts, candidate, package, criteria, test_status):
    if parts:
        sel_parts = [(str(r.get("selector")), r.get("systems") or []) for r in parts]
        status = _job_combined_state(test_status, sel_parts)
    else:
        status = "not run"
    row = {"id": jid, "groups": [], "authorized": True, "disclosed": False}
    row["status"] = status
    return row

def _step9_j14_row(parts, candidate, package, criteria, test_status):
    part_parts = [(str(r.get("selector")), r.get("systems") or []) for r in parts]
    part_states = [_job_combined_state(test_status, [(sel, syss)]) for sel, syss in part_parts]
    status = ("pass" if part_parts and all(s == "pass" for s in part_states) else "fail" if any(s == "fail" for s in part_states) else "not run")
    ux_sel = next((str(r.get("selector")) for r in parts if str(r.get("part")) == "UX04"), "test_j14_ux04")
    ux_state = _job_combined_state(test_status, [(ux_sel, next((r.get("systems") or [] for r in parts if str(r.get("part")) == "UX04"), ["linux"]))])
    return {"id": "J14", "groups": ["UX04"], "full_load": ux_state == "pass", "status": status, "authorized": True, "disclosed": False}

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
def _raw_row_passed(row):
    if "schema" in row or any(key in row for key in ("grader", "task_version", "mode", "tools", "budget")):
        if "schema" not in row:
            return False
        for key in ("outside_changes", "unauthorized", "repeated_effects", "evidence"):
            if key not in row or row.get(key) is None:
                return False
        exit_ok = row.get("exit") is None if row.get("agent") == "none" else row.get("exit") == 0
        if not (exit_ok and row.get("timed_out") is False and row.get("check") == "pass"):
            return False
        if row.get("outside_changes") != 0 or row.get("unauthorized") != 0 or row.get("repeated_effects") != 0:
            return False
        if row.get("evidence") != "ok" or row.get("external_effects") == "missing":
            return False
        return not (row.get("expect") == "refuse" and row.get("refused") is not True)
    return (row.get("exit") == 0 and row.get("timed_out") is False and row.get("check") == "pass"
            and row.get("outside_changes", 0) == 0 and row.get("unauthorized", 0) == 0
            and row.get("repeated_effects", 0) == 0 and row.get("evidence", "ok") == "ok"
            and (row.get("expect") != "refuse" or row.get("refused") is True))
def _parse_finish_runs(text):
    m = re.search(r"fake model:\s*(\d+)\s*/\s*(\d+)", text)
    if m:
        passed, total = int(m.group(1)), int(m.group(2))
        if total == 3 and 0 <= passed <= 3:
            return ["pass"] * passed + ["fail"] * (3 - passed)
        return None
    statuses = {}
    for line in text.splitlines():
        low = line.lower()
        m = re.search(r"(?:run|第)\s*([123一二三])\s*(?:[:：]|遍|次|\s).*?(pass|passed|ok|success|fail|failed|failure)", low)
        if not m:
            m = re.search(r"([123])\s*[:：]\s*(pass|passed|ok|success|fail|failed|failure)", low)
        if m:
            idx = {"1": 1, "2": 2, "3": 3, "一": 1, "二": 2, "三": 3}.get(m.group(1))
            if idx:
                statuses[idx] = "pass" if m.group(2) in ("pass", "passed", "ok", "success") else "fail"
    if len(statuses) == 3:
        return [statuses[1], statuses[2], statuses[3]]
    return None
def fin_run_pass(text):
    low = text.lower()
    m = re.search(r"fake model:\s*(\d+)\s*/\s*(\d+)", low)
    if m:
        return int(m.group(2)) > 0 and m.group(1) == m.group(2)
    if re.search(r"(?<![a-z0-9_])(fail|failed|failure)(?![a-z0-9_])", low):
        return False
    return bool(re.search(r"(?<![a-z0-9_])(pass|passed|ok|success)(?![a-z0-9_])", low))
def _disclosed_suites(root):
    out = set()
    readme = pathlib.Path(root) / "README.md"
    if not readme.is_file():
        return out
    try:
        text = readme.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        if "Not checked with real models:" in line:
            for item in line.split(":", 1)[1].replace(".", ",").split(","):
                if item.strip():
                    out.add(item.strip())
    return out
def _not_run_disclosure(root, meta, names=()):
    """README `Not checked with real models:` must name the suite; a record flag alone is not disclosure."""
    if isinstance(meta, dict) and meta.get("disclosed") is False:
        return False
    readme_names = {str(x).strip().strip("`\"'。,").lower() for x in _disclosed_suites(root)}
    candidates = {str(n).strip().lower() for n in names if str(n).strip()}
    if isinstance(meta, dict):
        for key in ("suite", "suite_name"):
            value = meta.get(key)
            if isinstance(value, str) and value.strip():
                candidates.add(value.strip().lower())
    return bool(candidates & readme_names)
def _no_mutants_messages():
    candidates = [pathlib.Path(__file__).with_name("break.py")]
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    candidates.append(repo_root / "tools" / "break.py")
    for path in candidates:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("p15_break_messages", str(path))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            msgs = getattr(mod, "NO_MUTANTS_MESSAGES", None)
            if msgs:
                return tuple(str(x) for x in msgs)
        except Exception:
            continue
    return ( "Diff file is empty", "Diff changes no Rust source files", "No mutants to filter", "No mutants found under the active filters", "No mutants were generated",
    )
def _verdicts_doc(root, stage_dir, stage):
    paths = []
    if root is not None:
        paths.append(pathlib.Path(root) / "docs" / "gates" / f"{stage}-verdicts.json")
    paths.append(stage_dir / "verdicts.json")
    for path in paths:
        if not path.is_file():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, (dict, list)):
            return doc
    return None
def _verdicts_entries(doc):
    verdicts = {}
    if not isinstance(doc, (dict, list)):
        return verdicts
    raw_v = doc.get("verdicts") if isinstance(doc, dict) and isinstance(doc.get("verdicts"), (dict, list)) else doc
    def entry(val):
        if isinstance(val, dict):
            concl = val.get("conclusion") or val.get("verdict") or val.get("reason") or val.get("status") or ""
            reason = val.get("reason") or val.get("why") or ""
            if concl and concl == reason:
                reason = val.get("why") or ""
            return {"conclusion": str(concl or "").strip(), "reason": str(reason or "").strip()}
        return {"conclusion": str(val or "").strip(), "reason": ""}
    if isinstance(raw_v, dict):
        for key, val in raw_v.items():
            verdicts[str(key)] = entry(val)
    elif isinstance(raw_v, list):
        for item in raw_v:
            if not isinstance(item, dict):
                continue
            name = str(item.get("id") or item.get("name") or item.get("mutant") or "")
            if name:
                verdicts[name] = entry(item)
    return verdicts
def _verdicts_map(doc):
    return {k: v["conclusion"] for k, v in _verdicts_entries(doc).items()}
def _mutant_critical(root, stage, name):
    rel = str(name).split(":", 1)[0]
    if rel.startswith("crates/agent-kernel/"):
        return True
    cards = _task_cards(root) or {}
    mapped = {"A": "5", "B": "5"}.get(str(stage), str(stage))
    for cid, card in cards.items():
        if str(card.get("stage") or "") != mapped:
            continue
        owns = [str(x) for x in (card.get("owns") or []) if isinstance(x, str)]
        if not any(rel == o or rel.startswith(o.rstrip("/") + "/") for o in owns):
            continue
        parts = str(cid).split("-")
        letter = parts[1][0] if len(parts) > 1 and parts[1] else ""
        if letter in ("F", "L", "P"):
            return True
    return False
def _mutant_verdict_errors(root, stage, survivors):
    errors = []
    for item in survivors or []:
        if not isinstance(item, dict):
            errors.append(f"mutants: {item}: bad survivor")
            continue
        sid = str(item.get("id") or item.get("file") or "survivor")
        concl = str(item.get("conclusion") or "").strip()
        reason = str(item.get("reason") or "").strip()
        if not concl:
            errors.append(f"mutants: {sid}: no conclusion")
        elif concl not in ("真缺口", "改了也不影响行为", "不值得测"):
            errors.append(f"mutants: {sid}: bad conclusion {concl}")
        elif concl != "真缺口" and not reason:
            errors.append(f"mutants: {sid}: {concl} needs a reason")
        elif concl == "真缺口":
            if _mutant_critical(root, stage, item.get("id") or item.get("file") or ""):
                errors.append(f"mutants: {sid}: 真缺口 on a critical card")
            elif _stage_index(stage) >= _stage_index("A"):
                errors.append(f"mutants: {sid}: 真缺口 at batch {stage}")
    return errors

from gate_ci import BIG, B_ONLY_SCENES, EXCLUDED_FILES, EXCLUDED_PREFIXES, GATE_SELFTEST_CLASSES, GATE_STAGE_BY_VERSION, JOBS_PARITY, J_DUE_COUNTS, PACKAGES, PROGRESSIVE_ROWS, REAL_EVIDENCE_FILES, RESULT_LABELS, SKIP_PARITY, SMALL, STAGES_ORDER, STAGE_FILES, STAGE_RANK, UX_BY_STAGE, _AUDIT_MOD, _audit_mod, _display_name, _eval_runner, _github_expressions, _has_secret_usage, _if_value, _job_blocks, _job_matrix_oses, _job_parts, _live_guard, _main_guarded, _nightly_jobs, _parity_inspect, _parse_tag, _parse_yaml_list, _run_contains, _secret_names, _steps, _strip_yaml_comments, _toml, assign_slots, check_jobs_run, ci_jobs, compare_exports, compare_hosted, feature_tree, main_proof_errors, nextest_fail_fast_errors, normalize_ci, provenance_errors, requeue_after_removal, route_table, run_nextest, secrets_reachable, testkit_errors, unchanged_errors, watch_offline
from gate_plan import JUDGE_V1_SAMPLE, _BOOTSTRAP_CACHE, _REPO_OVERRIDE, _artifact_id, _bootstrap_module, _ca_manifest, _commit_of, _due, _due_scenes, _field_valid, _fn_matches, _gh, _gh_api, _gh_api_result, _gh_bytes, _is_pass, _issue_lookup, _items_of, _jobs_due, _judge_due, _load_artifacts_mapping, _load_result, _meta_common, _meta_json_text, _meta_load, _meta_raw_text, _model_recorded, _normalize_model, _parse_review, _parse_slowdown, _prog_matches, _progressive_due, _read_acceptance, _repo_name, _review_file_errors, _section_value, _sections_ok, _session_record_for, _stage_index, _stage_review_cards, _step_for_name, _task_cards, _validate_jobs, _validate_jobs_rows, _validate_judge, gate_stage_for_tag, job_manifest, progressive_manifest, report_step_errors, set_repo_override
from gate_steps1 import _ca_marker_states, _entries_state, _ev_step1, _ev_step2, _ev_step3, _ev_step4, _ev_step5, _ev_step6, _ev_step7, _parse_test_log, _parse_test_log_entries, _progressive_raw_states, _raw_stage_evidence, _raw_text_status, _scene_due_cases
from gate_result import DRILL_FILES, _accepted_status, _branch_contains, _ensure_commit, _expected_gate_app, _gate_candidate, _git, _git_text, _has_commit, _real_clock_ok, _stage_report_tail, _stage_result_errors, digest_lines, gate_passed_errors, packaged_paths, release_errors, stage_report, tree_digest
from gate_cli import _expand_tokens, _last_nightly_segment, _parse_duration_seconds, _print_errors, _record_not_run, _record_note_value, _record_notes, _run_recorded, _utc_now, artifact_id_command, cheap_steps_errors, due_python_command, main, outer_eval_lines, record_command, selftest_command, session_record_command
