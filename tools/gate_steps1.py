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
def _parse_test_log_entries(text):
    entries = []
    status = {}
    def keys_for(prog, name):
        keys = []
        full = (prog + "::" + name) if prog else name
        for key in (full, name, name.rsplit("::", 1)[-1]):
            if key and key not in keys:
                keys.append(key)
        return keys
    def record(prog, name, state):
        entries.append((prog, name, state))
        for key in keys_for(prog, name):
            prev = status.get(key)
            if prev == "fail":
                continue
            if prev == "skipped" and state == "pass":
                continue
            status[key] = state
    def split_name(rest):
        raw = re.sub(r"^\(\s*\d+/\d+\s*\)\s*", "", rest.strip())
        raw = re.sub(r"\s+\([^)]*\)\s*$", "", raw)
        first = raw.split(" ", 1)[0] if " " in raw else raw
        if " " in raw and "::" in first:
            prog, name = raw.split(" ", 1)
        elif "::" in raw:
            prog, name = raw.rsplit("::", 1)
            if " " in name:
                left, name = name.rsplit(" ", 1)
                prog = prog + "::" + left
        elif " " in raw:
            parts = raw.split(" ")
            prog = " ".join(parts[:-1])
            name = parts[-1]
        else:
            prog, name = "", raw
        return prog, name, raw
    current = []
    last = []
    for line in text.splitlines():
        line = re.sub(r"\x1b\[[0-9;]*m", "", line)
        m = re.match(r"^\s*START\s+\[[^\]]*\]\s+(.+?)\s*$", line)
        if m:
            prog, name, _raw = split_name(m.group(1))
            current = [(prog, name)]
            last = current
            continue
        if re.match(r"^\s*skipped:\s*no\b", line):
            for prog, name in (current or last):
                record(prog, name, "skipped")
            continue
        m = re.match(r"^\s*(PASS|FAIL|LEAK|TIMEOUT|SKIP)\s+\[[^\]]*\]\s+(.+?)\s*$", line)
        if m:
            state = ("pass" if m.group(1) in ("PASS", "LEAK") else ("skipped" if m.group(1) == "SKIP" else "fail"))
            prog, name, _raw = split_name(m.group(2))
            record(prog, name, state)
            last = [(prog, name)]
            current = []
            continue
        m = re.match(r"^(\S+\.py)::([\w.\[\]:-]+)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b", line)
        if m:
            tail = m.group(2).rsplit("::", 1)[-1]
            state = {"PASSED": "pass", "XFAIL": "pass", "FAILED": "fail", "ERROR": "fail", "XPASS": "fail", "SKIPPED": "skipped"}[m.group(3)]
            record(m.group(1), tail, state)
            last = [(m.group(1), tail)]
            current = []
            continue
        m = re.match(r"^FAILED\s+(\S+\.py)::([\w.\[\]:-]+)\b", line)
        if m:
            tail = m.group(2).rsplit("::", 1)[-1]
            record(m.group(1), tail, "fail")
            last = [(m.group(1), tail)]
            current = []
            continue
        m = re.match(r"^(test_\w+)\s+\(([^)]+)\)\s+\.\.\.\s+(.+?)\s*$", line)
        if m:
            rest = m.group(3).lower()
            state = "pass" if rest.startswith("ok") else ( "skipped" if rest.startswith("skipped") else "fail")
            record(m.group(2), m.group(1), state)
            last = [(m.group(2), m.group(1))]
            current = []
            continue
        m = re.match(r"^test\s+(\S+)\s+\.\.\.\s+(ok|FAILED|ignored)\s*$", line)
        if m:
            state = {"ok": "pass", "FAILED": "fail", "ignored": "skipped"}[m.group(2)]
            record("", m.group(1), state)
            last = [("", m.group(1))]
            current = []
    return status, entries
def _parse_test_log(text):
    return _parse_test_log_entries(text)[0]
def _entries_state(entries, fn, paths=None):
    states = []
    for prog, name, state in entries:
        if not _fn_matches(name, fn):
            continue
        if paths and not any(_prog_matches(prog, path) for path in paths):
            continue
        states.append(state)
    if not states:
        return None
    if "fail" in states:
        return "fail"
    if "skipped" in states:
        return "skipped"
    return "pass"
def _scene_due_cases(root, stage):
    path = pathlib.Path(root) / "docs" / "tasks" / "_p15-scenes.json"
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    scenes = doc.get("scenes") if isinstance(doc, dict) else doc
    if not isinstance(scenes, list):
        return None
    current = STAGE_RANK.get(stage)
    if current is None:
        return None
    cards = _task_cards(root) or {}
    def rank(value):
        return STAGE_RANK.get(str(value or ""))
    result = {"linux": [], "macos": [], "windows": []}
    ids = {"linux": [], "macos": [], "windows": []}
    excluded = {"linux": [], "macos": [], "windows": []}
    real_model = {"linux": set(), "macos": set(), "windows": set()}
    cases_meta = {}
    not_due = []
    for item in scenes:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        sid = str(item["id"])
        batch_raw = item.get("batch")
        batch_rank = rank(batch_raw)
        if stage == "A" and str(batch_raw) == "5" and sid not in B_ONLY_SCENES:
            batch_rank = current
        if batch_rank is None or batch_rank > current:
            not_due.append(sid)
            continue
        for sysname in ("linux", "macos", "windows"):
            cases = []
            other_os = False
            for case in item.get("cases") or []:
                if not isinstance(case, str):
                    continue
                card_id, _sep, fn = case.partition("/")
                card = cards.get(card_id) or {}
                card_raw = card.get("stage") or "1"
                card_rank = rank(card_raw)
                if stage == "A" and str(card_raw) == "5" and sid not in B_ONLY_SCENES:
                    card_rank = current
                if card_rank is not None and card_rank > current:
                    continue
                card_case = next((c for c in card.get("cases", []) if isinstance(c, dict) and c.get("name") == fn), {})
                tests = [str(t) for t in (card.get("tests") or []) if isinstance(t, str)]
                raw_os = card_case.get("os") or card.get("os")
                if raw_os:
                    oses = [str(raw_os)] if isinstance(raw_os, str) else [str(x) for x in raw_os]
                elif any(t.endswith(".rs") for t in tests):
                    oses = ["linux", "windows"]
                else:
                    oses = ["linux"]
                if sysname not in oses:
                    other_os = True
                    continue
                where = str(card_case.get("where") or item.get("where") or "").strip()
                if stage == "A" and card_id == "P15-X25":
                    continue
                given = str(card_case.get("given") or "")
                pys = [t for t in tests if t.endswith(".py")]
                rs = [t for t in tests if t.endswith(".rs")]
                if where.startswith("test:") and where[5:].endswith(".py"):
                    pys.append(where[5:])
                where_py = where.endswith(".py")
                if where_py or (pys and not rs):
                    is_python = True
                elif pys and rs:
                    def _defines(path, name):
                        try:
                            return re.search(r"\b" + re.escape(name) + r"\b",
                                             (pathlib.Path(root) / path).read_text(encoding="utf-8", errors="replace")) is not None
                        except OSError:
                            return False
                    is_python = any(_defines(p, fn) for p in pys) and not any(_defines(p, fn) for p in rs)
                else:
                    is_python = False
                cases.append((sid, fn))
                cases_meta[(sid, fn)] = {"card": card_id, "tests": tests, "where": where, "python": is_python}
                if (where.startswith("batch:") or given.startswith("〔真模型")):
                    real_model[sysname].add((sid, fn))
            if cases:
                result[sysname].extend(cases)
                if sid not in ids[sysname]:
                    ids[sysname].append(sid)
            elif other_os:
                excluded[sysname].append(sid)
    if (pathlib.Path(root) / "docs/tasks/blocks.json").is_file():
        runpy.run_path(str(pathlib.Path(__file__).resolve().with_name("outer.py")))["add_due_eval"](root, stage, result, ids, real_model, cases_meta)
    return {"due": result, "scene_ids": ids, "not_due": not_due, "not_applicable": excluded, "real_model": real_model, "cases": cases_meta}
def _progressive_raw_states(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*PG\s+(\S+)\s+(\S+)\s+(\S+)\s*$", line)
        if m:
            state = "pass" if m.group(3).lower() in ( "pass", "passed", "ok", "success", "green", "done") else "fail"
            out[(m.group(1), m.group(2))] = state
    return out
def _ca_marker_states(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(?:CA\s+)?(CA\d{2})\s+(\S+)\s*$", line)
        if m:
            state = "pass" if m.group(2).lower() in ( "pass", "passed", "ok", "success", "green", "done") else "fail"
            if out.get(m.group(1)) != "fail":
                out[m.group(1)] = state
    return out
def _raw_text_status(text, exit_code, label, errors, step):
    if exit_code != 0:
        return "fail", f"{label}: exited {exit_code}"
    if not text.strip():
        errors.extend([(step, f"{label}: cannot read raw output")])
        return "fail", f"{label}: cannot read raw output"
    low = text.lower()
    low = re.sub(r"\b0\s+(?:failed|failures?|errors?)\b", " ", low)
    low = re.sub(r"\b(?:failed|failures?|errors?|fail)\s*[:=]\s*0\b", " ", low)
    if re.search(r"(?<![a-z0-9_])(fail|failed|failure|error)(?![a-z0-9_])", low):
        return "fail", f"{label}: failed in raw output"
    if re.search(r"(?<![a-z0-9_])(pass|passed|ok|success|green|done)(?![a-z0-9_])", low):
        return "pass", ""
    if re.search(r"\b\d+\s+(?:faults?|kinds?)\b|\bdaily\s+\d+/\d+\b|\bmust-ask\s+\d+/\d+\b|\bnext door\s+\d+\b", low):
        return "pass", ""
    errors.extend([(step, f"{label}: cannot read raw output")])
    return "fail", f"{label}: cannot read raw output"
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
def _step1_scene_states(root, scene_info, sysname, statuses, entries, python_entries, python_status, errors, not_due, pending_gate):
    scenes = {}
    not_run_entries = []
    scene_pass = True
    if scene_info is not None:
        real_set = scene_info.get("real_model", {}).get(sysname, set())
        for sid in sorted({sid for sid, _fn in scene_info["due"].get(sysname, [])}):
            fns = sorted({fn for s, fn in scene_info["due"].get(sysname, []) if s == sid})
            states = []
            real_states = []
            for fn in fns:
                cm = (scene_info.get("cases") or {}).get((sid, fn), {})
                where = str(cm.get("where") or "")
                if where.startswith("gate:"):
                    pending_gate.append((sid, fn, where))
                    continue
                state = None
                if not where.startswith("batch:"):
                    paths = cm.get("tests") or []
                    py_paths = [p for p in paths if p.endswith(".py")] or None
                    if cm.get("python"):
                        state = _entries_state(python_entries, fn, py_paths)
                        if state is None and not paths:
                            state = python_status.get(fn) or python_status.get("test_" + fn)
                        if state is None and python_status.get("__error__"):
                            state = "fail"
                    else:
                        rs_paths = [p for p in paths if p.endswith(".rs")] or None
                        state = _entries_state(entries, fn, rs_paths)
                        if state is None and not paths:
                            state = statuses.get(fn) or statuses.get("test_" + fn)
                if (sid, fn) in real_set and (state is None or state == "skipped"):
                    disclosed = _not_run_disclosure(root, {}, (sid, fn, f"{sid}/{fn}"))
                    if disclosed:
                        state = "not_run"
                        not_run_entries.append({"scene": sid, "case": fn, "status": "not_run", "authorized": False, "disclosed": True})
                    else:
                        state = "missing"
                        errors.append((1, f"{sid}: not disclosed in README (Not checked with real models)"))
                if state is None:
                    state = "missing"
                states.append(state)
                if (sid, fn) in real_set:
                    real_states.append(state)
            if any(s == "fail" for s in states):
                scenes[sid] = "fail"
                scene_pass = False
            elif any(s == "skipped" for s in states):
                scenes[sid] = "skipped"
                scene_pass = False
            elif all(s == "pass" for s in states):
                scenes[sid] = "pass"
            elif real_states and all(s in ("pass", "not_run") for s in states):
                if all(s == "not_run" for s in states):
                    scenes[sid] = {"status": "not run", "authorized": False, "disclosed": True}
                else:
                    scenes[sid] = "pass"
            elif fns and any(where_gate := (scene_info.get("cases") or {}).get((sid, f), {}).get("where", "").startswith("gate:") for f in fns):
                continue
            else:
                scenes[sid] = "missing"
                scene_pass = False
        for sid in scene_info.get("not_due", []):
            if f"{sid}: not_due" not in " ".join(not_due):
                not_due.append(f"{sid}: not_due before its batch")
        for sid in scene_info.get("not_applicable", {}).get(sysname, []):
            not_due.append(f"{sid}: not_applicable on {sysname}")
    else:
        scenes = {str(k): str(v) for k, v in statuses.items() if "::" not in str(k)}
        scene_pass = all(str(v) == "pass" for v in scenes.values()) if scenes else False
    return scenes, not_run_entries, scene_pass


def _ev_step1(root, stage_dir, stage, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    not_due, test_status = ctx["not_due"], ctx["test_status"]
    prog_status, ca_marker, pending_gate = ctx["prog"], ctx["ca"], ctx["pending_gate"]
    python_status = {}
    python_entries = []
    test_entries = {"linux": [], "macos": [], "windows": []}
    # step 1: raw logs + meta per system
    scene_info = _scene_due_cases(root, stage)
    for sysname in ("linux", "macos", "windows"):
        mpath = stage_dir / f"step1-{sysname}.meta.json"
        if not mpath.is_file():
            continue
        meta = _meta_load(mpath)
        if not _meta_common(meta, candidate, 1, f"{sysname}", errors):
            docs[f"{sysname}.json"] = ({"commit": candidate, "run": meta.get("run") if isinstance(meta, dict) else "",
                                       "result": "fail", "message": f"{sysname}: meta is not readable",
                                       "scenes": {}}, "")
            continue
        raw_text, raw_names = _meta_raw_text(stage_dir, meta, f"step1-{sysname}.raw.log")
        if raw_text is None:
            errors.append((1, f"{sysname}: raw output missing"))
            docs[f"{sysname}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": f"{sysname}: raw output missing", "scenes": {}}, "")
            continue
        if not raw_text.strip():
            errors.append((1, f"{sysname}: raw output is empty"))
            docs[f"{sysname}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": f"{sysname}: raw output is empty", "scenes": {}}, "")
            continue
        statuses, entries = _parse_test_log_entries(raw_text)
        test_status[sysname] = statuses
        test_entries[sysname] = entries
        if sysname == "linux":
            py_meta_path = stage_dir / "step1-python.meta.json"
            py_due = bool(scene_info and any( (scene_info.get("cases") or {}).get((sid, fn), {}).get("python") for sid, fn in scene_info["due"].get("linux", [])))
            if py_meta_path.is_file():
                pmeta = _meta_load(py_meta_path)
                if not _meta_common(pmeta, candidate, 1, "python", errors):
                    python_status = {"__error__": "fail"}
                else:
                    ptext, _pnames = _meta_raw_text(stage_dir, pmeta, "step1-python.raw.log")
                    if ptext is None or (not ptext.strip() and py_due):
                        errors.append((1, "python: raw output missing"))
                        python_status = {"__error__": "fail"}
                    elif ptext.strip():
                        python_status, python_entries = _parse_test_log_entries(ptext)
                        if pmeta.get("exit_code") != 0:
                            python_status["__error__"] = "fail"
            elif py_due:
                errors.append((1, "python: no result"))
        prog_status[sysname] = _progressive_raw_states(raw_text)
        ca_marker[sysname] = _ca_marker_states(raw_text)
        if not statuses:
            errors.append((1, f"{sysname}: cannot read raw test output"))
            docs[f"{sysname}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": f"{sysname}: cannot read raw test output",
                                       "scenes": {}}, "")
            continue
        scenes, not_run_entries, scene_pass = _step1_scene_states(root, scene_info, sysname, statuses, entries, python_entries, python_status, errors, not_due, pending_gate)
        exit_ok = meta.get("exit_code") == 0
        result = "pass" if exit_ok and scene_pass and scenes else "fail"
        msg = ""
        if not exit_ok:
            msg = f"{sysname}: tests exited {meta.get('exit_code')}"
        elif not scenes:
            msg = f"{sysname}: no scenes"
        docs[f"{sysname}.json"] = ({ "commit": candidate, "run": meta.get("run"), "system": sysname, "result": result, "message": msg, "scenes": scenes,
            "not_run": not_run_entries,
            "tests": {k: v for k, v in statuses.items() if "::" not in k},
        }, raw_text)
def _ev_step2(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 2 drill
    mpath = stage_dir / "step2.meta.json"
    if mpath.is_file():
        meta = _meta_load(mpath)
        if not _meta_common(meta, candidate, 2, "drill", errors):
            docs["drill.json"] = ({"commit": candidate, "run": meta.get("run") if isinstance(meta, dict) else "",
                                   "result": "fail", "message": "drill: meta is not readable",
                                   "crates_changed": -1}, "")
        else:
            raw_text, _ = _meta_raw_text(stage_dir, meta, "step2.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((2, "drill: raw output missing"))
                docs["drill.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": "drill: raw output missing", "crates_changed": -1}, "")
            else:
                changed = 0
                verified = False
                if stage in DRILL_FILES:
                    cards = [DRILL_FILES[stage][0]]
                elif stage in ("A", "B"):
                    cards = [DRILL_FILES[k][0] for k in DRILL_FILES]
                else:
                    cards = []
                commits = []
                for card in cards:
                    rc_log, log_out = _git(root, "log", "--format=%H", "--grep", f"\\[{card}\\]")
                    if rc_log == 0 and log_out:
                        commits.extend(x.strip() for x in log_out.decode("utf-8", "replace").splitlines() if x.strip())
                commits = sorted(set(commits))
                verified = bool(commits)
                for commit in commits:
                    rc_d, files_out = _git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", commit)
                    if rc_d != 0:
                        verified = False
                        break
                    changed += sum(1 for f in files_out.decode("utf-8", "replace").splitlines() if f.strip().startswith("crates/"))
                raw_state, raw_msg = _raw_text_status(raw_text, meta.get("exit_code"), "drill", errors, 2)
                msg = raw_msg
                result = raw_state
                if not verified:
                    result = "fail"
                    msg = "drill: cannot verify crates unchanged"
                elif changed:
                    result = "fail"
                    msg = "drill: crates changed"
                docs["drill.json"] = ({"commit": candidate, "run": meta.get("run"), "result": result, "message": msg,
                                       "crates_changed": changed if verified else -1}, raw_text)
def _ev_step3(stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    not_due = ctx["not_due"]
    # step 3 usability and asks
    usab_meta_path = stage_dir / "step3-usability.meta.json"
    asks_meta_path = stage_dir / "step3-asks.meta.json"
    if usab_meta_path.is_file() or asks_meta_path.is_file():
        usab_meta = _meta_load(usab_meta_path) if usab_meta_path.is_file() else None
        asks_meta = _meta_load(asks_meta_path) if asks_meta_path.is_file() else None
        if usab_meta_path.is_file() and not _meta_common(usab_meta, candidate, 3, "usability", errors):
            usab_state = "fail"
            usab_msg = "usability: meta is not readable"
            usab_run = usab_meta.get("run") if isinstance(usab_meta, dict) else ""
        elif usab_meta_path.is_file():
            raw_text, _ = _meta_raw_text(stage_dir, usab_meta, "step3-usability.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((3, "usability: raw output missing"))
                usab_state = "fail"
                usab_msg = "usability: raw output missing"
            else:
                usab_state, usab_msg = _raw_text_status(raw_text, usab_meta.get("exit_code"), "usability", errors, 3)
            usab_run = usab_meta.get("run")
        else:
            usab_state = "not due"
            usab_msg = ""
            usab_run = ""
        asks_state = "not due"
        asks_msg = ""
        asks_run = ""
        asks_ok = False
        if _due(stage, "2A"):
            if asks_meta_path.is_file():
                if not _meta_common(asks_meta, candidate, 3, "asks", errors):
                    asks_state = "fail"
                    asks_msg = "asks: meta is not readable"
                    asks_run = asks_meta.get("run") if isinstance(asks_meta, dict) else ""
                else:
                    raw_text, _ = _meta_raw_text(stage_dir, asks_meta, "step3-asks.raw.log")
                    if raw_text is None or not raw_text.strip():
                        errors.append((3, "asks: raw output missing"))
                        asks_state = "fail"
                        asks_msg = "asks: raw output missing"
                    else:
                        asks_state, asks_msg = _raw_text_status(raw_text, asks_meta.get("exit_code"), "asks", errors, 3)
                        asks_run = asks_meta.get("run")
                    asks_ok = asks_state == "pass"
            else:
                asks_state = "fail"
                asks_msg = "asks: no result"
        else:
            not_due.append("asks: not due before batch 2A")
        result = "pass" if usab_state == "pass" and (asks_state in ("pass", "not due")) else "fail"
        docs["usability.json"] = ({ "commit": candidate, "run": usab_run, "result": result, "message": usab_msg or asks_msg,
            "gates": {"usability": usab_state, "asks": asks_state},
        }, "")
        if _due(stage, "2A") and asks_meta_path.is_file():
            docs["daily.json"] = ({ "commit": candidate, "run": asks_run, "result": "pass" if asks_ok else "fail", "gates": {"usability": usab_state, "asks": asks_state},
                "message": asks_msg,
            }, "")
def _ev_step4(stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    audit_meta_path = stage_dir / "step4-audit.meta.json"
    inject_meta_path = stage_dir / "step4-inject.meta.json"
    if not (audit_meta_path.is_file() or inject_meta_path.is_file()): return
    audit_meta = _meta_load(audit_meta_path) if audit_meta_path.is_file() else None
    inject_meta = _meta_load(inject_meta_path) if inject_meta_path.is_file() else None
    counts = {}; audit_ok = False; audit_msg = ""; audit_run = ""; audit_doc = None
    if audit_meta_path.is_file():
        if not _meta_common(audit_meta, candidate, 4, "audit", errors):
            audit_msg = "audit: meta is not readable"
        else:
            audit_run = audit_meta.get("run")
            raw_text, _ = _meta_json_text(stage_dir, audit_meta, "step4-audit.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((4, "audit: raw output missing")); audit_msg = "audit: raw output missing"
            else:
                try: parsed = json.loads(raw_text)
                except ValueError as exc: parsed = None; audit_msg = f"audit: cannot read raw output: {exc}"
                ga = _audit_mod()
                if ga is None and (pathlib.Path(stage_dir).parents[2] / ".github/workflows/manual.yml").is_file() and "nightly-list" in (pathlib.Path(stage_dir).parents[2] / ".github/workflows/manual.yml").read_text(encoding="utf-8", errors="replace"):
                    errors.append((4, "audit: cannot read tools/gate_audit.py")); audit_msg = "audit: cannot read tools/gate_audit.py"
                elif isinstance(parsed, dict) and ga and ga.is_new_audit(parsed):
                    audit_doc = parsed
                    errs = ga.audit_doc_errors(parsed, stage_dir.name, candidate, stage_dir)
                    for msg in errs:
                        if (4, msg) not in errors: errors.append((4, msg))
                    audit_ok = not errs and audit_meta.get("exit_code") == 0
                    audit_msg = "" if audit_ok else "audit: " + (errs[0] if errs else "failed")
                elif isinstance(parsed, dict):
                    if isinstance(parsed.get("counts"), dict): counts = dict(parsed["counts"])
                    elif isinstance(parsed.get("rules"), dict):
                        for key, row in parsed["rules"].items():
                            counts[str(key)] = row.get("count") if isinstance(row, dict) else row
                    bad = [k for k, v in counts.items() if not isinstance(v, int) or v != 0]
                    if not counts: audit_msg = "audit: raw output has no counts"
                    elif bad: audit_msg = "audit: " + ", ".join(f"{k}: {counts[k]}" for k in sorted(bad))
                    elif audit_meta.get("exit_code") != 0: audit_msg = f"audit: exited {audit_meta.get('exit_code')}"
                    elif parsed.get("ok") is False: audit_msg = "audit: ok is false"
                    else: audit_ok = True
    faults_state = "no result"; faults_run = ""
    if inject_meta_path.is_file():
        if not _meta_common(inject_meta, candidate, 4, "inject", errors):
            faults_state = "fail"
        else:
            faults_run = inject_meta.get("run")
            raw_text, _ = _meta_raw_text(stage_dir, inject_meta, "step4-inject.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((4, "faults: raw output missing")); faults_state = "fail"
            else: faults_state, _faults_msg = _raw_text_status(raw_text, inject_meta.get("exit_code"), "faults", errors, 4)
    result = "pass" if audit_ok and faults_state == "pass" else "fail"
    message = audit_msg or ("" if faults_state == "pass" else f"faults: {faults_state}")
    if audit_doc is not None:
        audit_doc.update({"commit": candidate, "run": audit_run, "result": result, "message": message, "faults": faults_state})
        docs["audit.json"] = (audit_doc, "")
    else:
        docs["audit.json"] = ({ "commit": candidate, "run": audit_run, "result": result, "message": message, "counts": counts, "faults": faults_state }, "")
def _ev_step5(stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 5 coverage
    cov_meta_path = stage_dir / "step5-coverage.meta.json"
    if cov_meta_path.is_file():
        meta = _meta_load(cov_meta_path)
        files = 0
        msg = ""
        if not _meta_common(meta, candidate, 5, "coverage", errors):
            msg = "coverage: meta is not readable"
        else:
            raw_text, raw_names = _meta_json_text(stage_dir, meta, "step5-coverage.raw.json")
            if raw_text is None or not raw_text.strip():
                errors.append((5, "coverage: raw output missing"))
                msg = "coverage: raw output missing"
            else:
                try:
                    parsed = json.loads(raw_text)
                    for data in parsed.get("data", []) if isinstance(parsed, dict) else []:
                        if isinstance(data, dict) and isinstance(data.get("files"), list):
                            files += len(data["files"])
                    if files <= 0:
                        msg = "coverage: no files in raw output"
                    elif meta.get("exit_code") != 0:
                        msg = f"coverage: exited {meta.get('exit_code')}"
                except ValueError as exc:
                    msg = f"coverage: cannot read raw output: {exc}"
        docs["coverage.json"] = ({ "commit": candidate, "run": meta.get("run") if isinstance(meta, dict) else "", "result": "pass" if files > 0 and not msg else "fail",
            "message": msg, "files": files,
        }, "")
def _ev_step6(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 6 mutants 8 shards (cargo-mutants --shard 0/8 .. 7/8)
    shard_metas = [stage_dir / f"step6-shard-{i}.meta.json" for i in range(0, 8)]
    if any(p.is_file() for p in shard_metas):
        survivors = []
        mut_ok = True
        mut_msgs = []
        verdicts = _verdicts_entries(_verdicts_doc(root, stage_dir, stage))
        no_mutants_messages = _no_mutants_messages()
        mut_runs = []
        for i, mpath in enumerate(shard_metas, 0):
            if not mpath.is_file():
                mut_ok = False
                mut_msgs.append(f"mutants: missing shard {i}")
                continue
            meta = _meta_load(mpath)
            if not _meta_common(meta, candidate, 6, f"mutants shard {i}", errors):
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: meta is not readable")
                continue
            if meta.get("timed_out") is True or meta.get("exit_code") == 124:
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: timed out")
                continue
            raw_text, _ = _meta_raw_text(stage_dir, meta, f"step6-shard-{i}.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((6, f"mutants: shard {i}: raw output missing"))
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: raw output missing")
                continue
            if meta.get("run") not in (None, ""):
                mut_runs.append(str(meta.get("run")))
            outcomes_name = meta.get("outcomes") or f"mutants-shard-{i}/mutants.out/outcomes.json"
            opath = stage_dir / str(outcomes_name)
            if not opath.is_file():
                zero_mutants = any(msg in raw_text for msg in no_mutants_messages)
                if meta.get("exit_code") == 0 and zero_mutants:
                    continue
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: no outcomes.json")
                continue
            odoc = _meta_load(opath)
            outcomes = odoc.get("outcomes") if isinstance(odoc, dict) else None
            if not isinstance(outcomes, list):
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: cannot read outcomes.json")
                continue
            for item in outcomes:
                if not isinstance(item, dict):
                    mut_ok = False
                    mut_msgs.append(f"mutants: shard {i}: bad outcome row")
                    continue
                scen = item.get("scenario")
                summary = str(item.get("summary") or "")
                if scen == "Baseline":
                    if summary != "Success":
                        mut_ok = False
                        mut_msgs.append(f"mutants: shard {i}: baseline failed")
                    continue
                if not isinstance(scen, dict) or not isinstance(scen.get("Mutant"), dict):
                    mut_ok = False
                    mut_msgs.append(f"mutants: shard {i}: unknown scenario")
                    continue
                name = str(scen["Mutant"].get("name") or "")
                if summary in ("CaughtMutant", "Success"):
                    continue
                if summary in ("MissedMutant", "Timeout"):
                    entry = verdicts.get(name) or verdicts.get(name.rsplit(":", 1)[-1]) or {}
                    concl = str(entry.get("conclusion") or "").strip()
                    reason = str(entry.get("reason") or "").strip()
                    if not concl and summary == "Timeout":
                        mut_ok = False
                        mut_msgs.append(f"mutants: shard {i}: timeout without conclusion")
                    survivors.append({"id": name, "file": name, "conclusion": concl, "reason": reason})
                elif summary == "Unviable":
                    continue
                else:
                    mut_ok = False
                    mut_msgs.append(f"mutants: shard {i}: unknown result {summary}")
            if meta.get("exit_code") not in (0, 2, 3):
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: exited {meta.get('exit_code')}")
        for msg in _mutant_verdict_errors(root, stage, survivors):
            mut_ok = False
            mut_msgs.append(msg)
        docs["mutants.json"] = ({ "commit": candidate, "run": mut_runs[0] if mut_runs else "", "result": "pass" if mut_ok else "fail",
            "message": "; ".join(mut_msgs)[-1500:],
            "survivors": survivors,
        }, "")
def _perf_metrics_from_lines(lines):
    metrics = {}
    for line in lines:
        parts = line.split()
        label = parts[1] if len(parts) > 1 else "perf"
        config = []
        measured = []
        for tok in parts[2:]:
            if "=" not in tok:
                continue
            k, v = tok.split("=", 1)
            if (k == "ms" or k.endswith("_ms") or k.endswith("_s") or k.endswith("_mb") or k.startswith("us_per_") or k.startswith("copies_per_")
                    or k.startswith("copy_bytes_per_")):
                measured.append((k, v))
            else:
                config.append(tok)
        bracket = f"[{','.join(config)}]" if config else ""
        for k, v in measured:
            try:
                val = float(v)
            except ValueError:
                continue
            key = f"{label}{bracket}.{k}"
            metrics[key] = max(metrics[key], val) if key in metrics else val
    return metrics

def _step7_collect_runs(stage_dir, candidate, errors):
    perf_runs = []
    perf_ok = True
    perf_msg = []
    perf_logs = []
    perf_run_ids = []
    perf_metas = [stage_dir / f"step7-perf-{i}.meta.json" for i in range(1, 4)]
    for i, mpath in enumerate(perf_metas, 1):
        if not mpath.is_file():
            perf_ok = False
            perf_msg.append(f"run {i}: no result")
            continue
        meta = _meta_load(mpath)
        if not _meta_common(meta, candidate, 7, f"perf run {i}", errors):
            perf_ok = False
            perf_msg.append(f"run {i}: meta is not readable")
            continue
        if meta.get("run") not in (None, ""):
            perf_run_ids.append(str(meta.get("run")))
        raw_text, _ = _meta_raw_text(stage_dir, meta, f"step7-perf-{i}.raw.log")
        if raw_text is None or not raw_text.strip():
            errors.append((7, f"perf: run {i}: raw output missing"))
            perf_ok = False
            perf_msg.append(f"run {i}: raw output missing")
            continue
        perf_logs.append(raw_text)
        lines = [l for l in raw_text.splitlines() if l.startswith("PERF ")]
        if not lines:
            perf_ok = False
            perf_msg.append(f"run {i}: no PERF lines")
            continue
        if meta.get("exit_code") != 0:
            perf_ok = False
            perf_msg.append(f"run {i}: exited {meta.get('exit_code')}")
            continue
        metrics = _perf_metrics_from_lines(lines)
        if not metrics:
            perf_ok = False
            perf_msg.append(f"run {i}: cannot read PERF values")
            continue
        perf_runs.append(metrics)
    return perf_runs, perf_ok, perf_msg, perf_logs, perf_run_ids

def _step7_baseline(root, stage, med, perf_ok, perf_msg):
    prev_map = {"1": None, "2A": "1", "2B": "2A", "3": "2B", "4": "3", "A": "4", "B": "A"}
    prev_batch = prev_map.get(stage)
    baseline_note = "没有基线"
    baseline_missing = True
    slowdown = None
    reason = ""
    lines_toml = pathlib.Path(root) / "docs" / "perf" / "lines.toml"
    if prev_batch is not None and lines_toml.is_file():
        try:
            tdoc = _toml(lines_toml)
            def section_for(name):
                for key in (name, f"batch_{name}", f"stage_{name}"):
                    sec = tdoc.get(key)
                    if isinstance(sec, dict):
                        return sec
                for parent in ("batch", "batches", "stages"):
                    sub = tdoc.get(parent)
                    if isinstance(sub, dict) and isinstance(sub.get(name), dict):
                        return sub[name]
                return None
            prev_sec = section_for(prev_batch)
            if isinstance(prev_sec, dict):
                base = prev_sec.get("metrics") if isinstance(prev_sec.get("metrics"), dict) else prev_sec
                pct = []
                for k in sorted(base):
                    if isinstance(base.get(k), (int, float)) and k not in med:
                        perf_ok = False
                        perf_msg.append(f"missing metric from baseline: {k}")
                for k, v in med.items():
                    if isinstance(base.get(k), (int, float)) and base.get(k) > 0:
                        pct.append((v - base.get(k)) / base.get(k) * 100.0)
                if pct:
                    slowdown = max(pct)
                    baseline_missing = False
                    baseline_note = f"compared with batch {prev_batch}"
            cur_sec = section_for(stage)
            if isinstance(cur_sec, dict) and isinstance(cur_sec.get("reason"), str):
                reason = cur_sec["reason"].strip()
        except Exception as exc:
            baseline_note = "没有基线"
            baseline_missing = True
    elif prev_batch is None:
        baseline_note = "没有基线"
        baseline_missing = True
    return baseline_note, baseline_missing, slowdown, reason, perf_ok

def _step7_ux(stage, perf_logs):
    ux = {}
    observations = {}
    due_ux = UX_BY_STAGE.get(stage, [])
    all_ok = True
    for key in due_ux:
        findings = []
        for run_no, text in enumerate(perf_logs, 1):
            matches = [line.strip() for line in text.splitlines() if re.search(r"(?<![A-Za-z0-9_])" + re.escape(key) + r"(?![A-Za-z0-9_])", line)]
            if not matches:
                findings.append(("fail", f"run {run_no}: no {key} line"))
                continue
            for line in matches:
                low = line.lower()
                if re.search(r"(?<![a-z0-9_])(fail|failed|failure|error)(?![a-z0-9_])", low):
                    findings.append(("fail", line))
                elif re.search(r"(?<![a-z0-9_])(pass|passed|ok|success|green)(?![a-z0-9_])", low):
                    findings.append(("pass", line))
                else:
                    findings.append(("fail", line))
        ok = bool(findings) and all(state == "pass" for state, _line in findings)
        ux[key] = "pass" if ok else "fail"
        obs = "; ".join(line[:300] for _state, line in findings if line)
        observations[key] = obs if obs else f"no {key} observation recorded"
        if not ok:
            all_ok = False
    return ux, observations, all_ok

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

from gate_ci import BIG, B_ONLY_SCENES, EXCLUDED_FILES, EXCLUDED_PREFIXES, GATE_SELFTEST_CLASSES, GATE_STAGE_BY_VERSION, JOBS_PARITY, J_DUE_COUNTS, PACKAGES, PROGRESSIVE_ROWS, REAL_EVIDENCE_FILES, RESULT_LABELS, SKIP_PARITY, SMALL, STAGES_ORDER, STAGE_FILES, STAGE_RANK, UX_BY_STAGE, _AUDIT_MOD, _audit_mod, _display_name, _eval_runner, _github_expressions, _has_secret_usage, _if_value, _job_blocks, _job_matrix_oses, _job_parts, _live_guard, _main_guarded, _nightly_jobs, _parity_inspect, _parse_tag, _parse_yaml_list, _run_contains, _secret_names, _steps, _strip_yaml_comments, _toml, assign_slots, check_jobs_run, ci_jobs, compare_exports, compare_hosted, feature_tree, main_proof_errors, nextest_fail_fast_errors, normalize_ci, provenance_errors, requeue_after_removal, route_table, run_nextest, secrets_reachable, testkit_errors, unchanged_errors, watch_offline
from gate_plan import JUDGE_V1_SAMPLE, _BOOTSTRAP_CACHE, _REPO_OVERRIDE, _artifact_id, _bootstrap_module, _ca_manifest, _commit_of, _due, _due_scenes, _field_valid, _fn_matches, _gh, _gh_api, _gh_api_result, _gh_bytes, _is_pass, _issue_lookup, _items_of, _jobs_due, _judge_due, _load_artifacts_mapping, _load_result, _meta_common, _meta_json_text, _meta_load, _meta_raw_text, _model_recorded, _normalize_model, _parse_review, _parse_slowdown, _prog_matches, _progressive_due, _read_acceptance, _repo_name, _review_file_errors, _section_value, _sections_ok, _session_record_for, _stage_index, _stage_review_cards, _step_for_name, _task_cards, _validate_jobs, _validate_jobs_rows, _validate_judge, gate_stage_for_tag, job_manifest, progressive_manifest, report_step_errors, set_repo_override
from gate_steps2 import _disclosed_suites, _ev_pending_gate, _ev_step9, _mutant_critical, _mutant_verdict_errors, _no_mutants_messages, _not_run_disclosure, _parse_finish_runs, _raw_row_passed, _verdicts_doc, _verdicts_entries, _verdicts_map, fin_run_pass
from gate_result import DRILL_FILES, _accepted_status, _branch_contains, _ensure_commit, _expected_gate_app, _gate_candidate, _git, _git_text, _has_commit, _real_clock_ok, _stage_report_tail, _stage_result_errors, digest_lines, gate_passed_errors, packaged_paths, release_errors, stage_report, tree_digest
from gate_cli import _expand_tokens, _last_nightly_segment, _parse_duration_seconds, _print_errors, _record_not_run, _record_note_value, _record_notes, _run_recorded, _utc_now, artifact_id_command, cheap_steps_errors, due_python_command, main, outer_eval_lines, record_command, selftest_command, session_record_command
