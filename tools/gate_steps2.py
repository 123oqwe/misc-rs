import importlib.util
import json
import pathlib
import re
from gate_plan import (_commit_of, _disclosed_suites, _meta_common, _meta_load, _meta_raw_text,
    _not_run_disclosure, _raw_text_status, _stage_index, _task_cards
)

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
                if not str(meta.get("commit") or "").strip():
                    errors.append((9, f"{label}: meta has no commit"))
                    reg_ok = False
                    continue
                if candidate and _commit_of(meta) != candidate:
                    errors.append((9, f"{label}: result is for another commit"))
                    reg_ok = False
                    continue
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
    return (all(key in row for key in ("task", "agent", "run", "exit", "timed_out", "check", "seconds"))
            and row.get("exit") == 0 and row.get("timed_out") is False and row.get("check") == "pass"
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
    if re.search(r"(?<![a-z0-9_])(0|zero)\s+(?:[a-z]+\s+){0,3}(pass|passed|ok|success)(?![a-z0-9_])", low):
        return False
    if re.search(r"(?<![a-z0-9_])no\s+(?:[a-z]+\s+){0,2}tests?\s+passed(?![a-z0-9_])", low):
        return False
    return bool(re.search(r"(?<![a-z0-9_])(pass|passed|ok|success)(?![a-z0-9_])", low))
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
