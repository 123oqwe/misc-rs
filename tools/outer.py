#!/usr/bin/env python3
"""外环登记与实跑核对：gate scan mine due report filter。
只读登记（docs/tasks/blocks.json，缺时退到提案）和源码/记录，不改业务代码。
"""
import argparse
import ast
import functools
import fnmatch
import json
import os
import pathlib
import re
import runpy
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
ID_RE = re.compile(r"^(?:P[0-3]-[A-Z]\d\d|P15-[A-Z]\d\d)$")
TITLE_RE = re.compile(r"^\[((?:P[0-3]-[A-Z]\d\d|P15-[A-Z]\d\d))\]")
STAGE_ORDER = {"0": 0, "1": 1, "2A": 2, "2B": 3, "3": 4, "4": 5, "5": 6}
ALL_OS = ("linux", "macos", "windows")
SQL_RE = re.compile(r"""\b(?:
    INSERT\s+(?:OR\s+\w+\s+)?INTO |
    REPLACE\s+INTO |
    UPDATE(?:\s+OR\s+\w+)? |
    DELETE\s+FROM
)\s+(?:(?:main|temp)\.)?["'`]?([A-Za-z_]\w*)["'`]?""", re.I | re.X)
SQL_EXCEPTIONS = {"crates/agent-runner/src/task/scrub.rs", "crates/agent-runner/src/ops/chats.rs"}
SKIP_LINE_RE = re.compile(r"(?m)^(?:\s*skipped:\s*no\b|test_?\w+\s*\([^)]*\)\s*\.\.\.\s*"
                          r"(?:skipped|expected failure|unexpected success)\b|(?:SKIPPED|XFAIL|XPASS)\s+\S+::\S+"
                          r"|\S+::test_\w+\S*\s+(?:SKIPPED|XFAIL|XPASS)\b)")
def _py_summary(line):
    body = line.strip().strip("=").strip()
    return {m.group(1) for part in body.split(",") for m in [re.match(r"[1-9]\d*\s+(failed|skipped|xfailed|xpassed)\b", part.strip())] if m} if re.search(r"\bin\s+\d+(?:\.\d+)?s\b", body) else set()
def _skip_line(text):
    return bool(SKIP_LINE_RE.search(text)) or any(_py_summary(line) & {"skipped", "xfailed", "xpassed"} for line in text.splitlines())
FAKE_OK = re.compile(r"(^|::)(model|provider|world|clock|time|os_service|guard)(::|$)")
def load_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
def registry_path(root):
    return next((root / rel for rel in ("docs/tasks/blocks.json", "docs/proposals/p15/blocks.json") if (root / rel).is_file()), None)
def load_registry(root):
    p = registry_path(root)
    if p is None:
        return {"outer": [], "blocks": [], "pieces": [], "no_block": [], "areas": {}, "tables": {}}
    data = load_json(p) or {}
    if not isinstance(data, dict):
        data = {}
    for k, d in (("outer", []), ("blocks", []), ("pieces", []), ("no_block", []), ("areas", {}), ("tables", {})):
        data.setdefault(k, d)
    return data
def load_cards(root):
    cards = {}
    tdir = root / "docs/tasks"
    if not tdir.is_dir():
        return cards
    for f in sorted(tdir.glob("*.json")):
        if f.name.startswith("_") or f.name in ("frozen.json", "blocks.json"):
            continue
        data = load_json(f)
        if not isinstance(data, dict):
            continue
        for t in data.get("tasks") or []:
            if isinstance(t, dict) and isinstance(t.get("id"), str):
                cards[t["id"]] = t
    return cards
def git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout.strip(), r.stderr.strip()
def git_head(root):
    rc, out, _ = git(root, "rev-parse", "HEAD")
    return out if rc == 0 else ""
def git_tree(root):
    rc, out, _ = git(root, "rev-parse", "HEAD^{tree}")
    return out if rc == 0 else ""
def branch_card(root):
    rc, out, _ = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    ref = out.strip() if rc == 0 else ""
    if not ref or ref == "HEAD":
        ref = os.environ.get("GITHUB_HEAD_REF") or ""
    m = re.fullmatch(r"task/((?:P[0-3]-[A-Z]\d\d|P15-[A-Z]\d\d))", ref.strip())
    return m.group(1) if m else None
def _history_titles(root, sha):
    merged = set()
    def collect(text):
        for line in text.splitlines():
            m = TITLE_RE.match(line)
            if m:
                merged.add(m.group(1))
    has_origin = git(root, "rev-parse", "--verify", "origin/main")[0] == 0
    if has_origin:
        rc_mb, mb, _ = git(root, "merge-base", sha, "origin/main")
        if rc_mb == 0 and mb.strip():
            rc, out, _ = git(root, "log", "--first-parent", "--format=%s", mb.strip())
            if rc == 0:
                collect(out)
        else:
            rc_rem, remotes, _ = git(root, "remote")
            if rc_rem == 0 and "origin" in remotes.split():
                return set(), "取不到 origin/main"
    else:
        rc, out, _ = git(root, "log", "--first-parent", "--format=%s", sha)
        if rc == 0:
            collect(out)
    return merged, None
def history_state(root, main_only=False):
    """返回 (merged_ids, error)。只认第一父链上真正编进去的卡；浅历史拒绝。"""
    rc, count, _ = git(root, "rev-list", "--count", "HEAD")
    n = int(count) if count.isdigit() else 0
    rc_sh, shallow, _ = git(root, "rev-parse", "--is-shallow-repository")
    if n == 0 or shallow.strip() == "true":
        return set(), "git history is cut off; set fetch-depth: 0"
    if n == 1 and load_registry(root).get("outer") and not branch_card(root):
        return set(), "git history is cut off; set fetch-depth: 0"
    merged, err = _history_titles(root, "HEAD")
    if err:
        return set(), err
    bc = branch_card(root)
    if bc and not main_only:
        merged.add(bc)
    return merged, None
def history_at(root, sha):
    return _history_titles(root, sha)[0]
def entry_lane(e):
    if e.get("level") == "eval": return "eval"
    on = e.get("on") or []
    return "hand" if "hand" in on else ("nightly" if "nightly" in on else "ci")
def entry_systems(e, cards):
    on = e.get("on") or []
    if on:
        return [x for x in on if x in ALL_OS]
    card = cards.get(e.get("card"))
    oses = [x for x in ((card or {}).get("os") or []) if x in ALL_OS]
    return oses or ["linux"]
def judged_on(root, cards, e):
    """这条在哪几个系统上判：CI 的给系统名，每晚、手工的给那一种，真模型的和 `where: run:` 的给空。四个命令都只问它。"""
    lane, card = entry_lane(e), cards.get(e.get("card")) or {}
    if lane == "eval" or run_by(card, e.get("name")):
        return []
    if lane != "ci":
        return [lane]
    py = python_test_for(root, e.get("name"), case_files(cards.get(e.get("card")), e.get("name")))
    if py is not None and python_is_browser(py[0]):
        return ["linux"]  # 浏览器那几条只在 Linux 上跑
    return entry_systems(e, cards)
def run_by(card, name):
    """用例写着 `where: run:…` 的，由那条命令判；外环卡自己的不算。"""
    return next((c["where"][4:] for c in ((card.get("cases") or []) if card.get("kind") != "outer" else []) if isinstance(c, dict) and c.get("name") == name and str(c.get("where") or "").startswith("run:")), "")
def judged_here(root, cards, e, system, runner_os=None):
    on = judged_on(root, cards, e)
    return (bool(on) and (not runner_os or runner_os in on)) if system == "nightly" and entry_lane(e) == "ci" else system in on
def outer_due(root, cards, e, system, merged, runner_os=None):
    """到期了没有：在这儿判，而且 `by` 里的都合了。"""
    return judged_here(root, cards, e, system, runner_os) and all(x in merged for x in e.get("by") or [])
def passed(res):
    return isinstance(res, dict) and res.get("status") == "passed" and not _skip_line(res.get("output") or "")
def stub_says(e, stubs, merged, cards):
    """占位的那几句对不对，逐个给 (是不是错, 怎么说)。"""
    name, out = e.get("name"), []
    for z in sorted(stubs):
        stage, own = (cards.get(z) or {}).get("stage"), str(e.get("stage"))
        if z == e.get("card"):
            out.append((True, f'"{name}": the body is not written yet ({z})'))
        elif z in merged:
            out.append((True, f'"{name}": {z} is merged but its stub is still there'))
        elif z in (e.get("by") or []):
            out.append((False, f'"{name}" waits for {z}'))
        elif stage in STAGE_ORDER and own in STAGE_ORDER and STAGE_ORDER[stage] > STAGE_ORDER[own]:
            out.append((True, f'"{name}": {z} is in batch {stage}'))
        else:
            out.append((True, f'{name} needs {z} too: add it to its "by" in this PR'))
    return out
def result_now(root, tests, e, system, cards=None):
    """这条的结果：先看收来的，没有又是 Python 写的就当场跑一遍。"""
    name = e.get("name")
    paths = case_files((cards or {}).get(e.get("card")), name) if cards else None
    py = python_test_for(root, name, paths) if tests.get(name) is None else None
    if py is not None:
        tests[name], _ = run_python_test(root, py[0], py[1], py[2], system, name=name)
    return tests.get(name)
def pieces_of(reg):
    """(块, 批) -> 分块。一条外环归它的 `card`、`by` 落进去的那几块；哪块都不落的归最后一块；没登记过的现补一块。"""
    pieces = [dict(p) for p in reg.get("pieces") or [] if isinstance(p, dict)]
    for p in pieces:
        p["entries"] = []
    for e in reg.get("outer") or []:
        if not isinstance(e, dict):
            continue
        same = [p for p in pieces if p.get("block") == e.get("block") and str(p.get("stage")) == str(e.get("stage"))]
        if not same:
            same = [{"id": piece_id(e), "block": e.get("block"), "stage": e.get("stage"), "cards": [], "entries": []}]
            pieces.append(same[0])
        cards = {e.get("card"), *(e.get("by") or [])}
        for p in [p for p in same if cards & set(p.get("cards") or [])] or same[-1:]:
            p["entries"].append(e)
    return pieces
def piece_id(e):
    stage = str(e.get("stage", "")).replace("-", "")
    return f"{e.get('block')}-{stage}"
def classify_result(res, name, commit=None, expected_commit=None, root=None, first_sha=None):
    """逐条核对测试名、阶段、提交和失败类型；只有真实断言失败算红。"""
    if not isinstance(res, dict):
        return {"state": "blocked", "reason": "not collected: no result"}
    rcommit = res.get("commit")
    if rcommit and expected_commit and rcommit != expected_commit:
        return {"state": "blocked", "reason": f"result is for another commit {str(rcommit)[:7]}"}
    if commit is not None and expected_commit is not None and commit != expected_commit:
        return {"state": "blocked", "reason": "result is for another commit"}
    rname = res.get("name")
    if rname != name and not (isinstance(rname, str) and rname.endswith("::" + name)):
        return {"state": "blocked", "reason": "result is for another test"}
    status = res.get("status")
    output = res.get("output") or ""
    if status in ("ignored", "skipped"):
        return {"state": "blocked", "reason": "test was ignored or skipped"}
    if status == "failed":
        if _skip_line(output):
            return {"state": "blocked", "reason": "test printed skipped"}
        assertion = res.get("assertion")
        if assertion is True:
            return {"state": "red", "reason": "assertion failed"}
        if assertion is False:
            return {"state": "blocked", "reason": "compile failure or no assertion failure"}
        if re.search(r"not built yet:\s*P15-", output):
            return {"state": "red", "reason": "stub"}
        got, why = _proof_assertion_reason(output, root, first_sha)
        if got:
            return {"state": "red", "reason": "assertion failed"}
        return {"state": "blocked", "reason": why or "no assertion failure recorded"}
    if status == "passed":
        if _skip_line(output):
            return {"state": "blocked", "reason": "test printed skipped"}
        return {"state": "blocked", "reason": "passed"}
    return {"state": "blocked", "reason": f"unknown status {status}"}
def classify_red(res, name, commit=None, expected_commit=None):
    return classify_result(res, name, commit, expected_commit)
def due_eval_entries(root, stage):
    ranks = {"0": 0, "1": 1, "2A": 2, "2B": 3, "3": 4, "4": 5, "A": 6, "5": 7, "B": 8}
    current = ranks.get(stage)
    if current is None:
        return []
    bp = pathlib.Path(root) / "docs/tasks/blocks.json"
    if not bp.is_file():
        return []
    reg = json.loads(bp.read_text(encoding="utf-8"))
    if not isinstance(reg, dict):
        raise ValueError("blocks.json is not an object")
    cards = load_cards(pathlib.Path(root))
    out = []
    for o in reg.get("outer") or []:
        if not isinstance(o, dict) or o.get("level") != "eval":
            continue
        sr = ranks.get(str(o.get("stage") or ""))
        if sr is None or sr > current or not isinstance(o.get("name"), str):
            continue
        cid, fn = o.get("card"), o["name"]
        card = cards.get(cid) or {}
        tests = [str(t) for t in (card.get("tests") or []) if isinstance(t, str)]
        case = next((c for c in card.get("cases") or [] if isinstance(c, dict) and c.get("name") == fn), {})
        where = str(case.get("where") or (f"test:{tests[0]}" if tests else "test:"))
        out.append((f"outer:{cid}", fn, cid, tests, where))
    return out
def batch_real_state(root, stage, candidate, case_name):
    base = pathlib.Path(root) / "target" / "gate" / str(stage)
    rows = []
    for name in ("real.json", "real.jsonl"):
        p = base / name
        if not p.is_file():
            continue
        try: text = p.read_text(encoding="utf-8")
        except OSError: continue
        try:
            whole = json.loads(text)
            items = [whole] if isinstance(whole, dict) else whole if isinstance(whole, list) else []
        except ValueError:
            items = []
            for line in text.splitlines() if name.endswith(".jsonl") else []:
                try: items.append(json.loads(line))
                except ValueError: pass
        rows.extend(x for x in items if isinstance(x, dict))
    states = []
    for row in rows:
        c = row.get("commit") or row.get("candidate") or row.get("head")
        nm = row.get("case") or row.get("name") or row.get("test")
        if c != candidate or nm != case_name: continue
        vals = [row[k] for k in ("result", "status") if k in row]
        vals += [sub.get("status", sub.get("result")) if isinstance(sub, dict) else sub for k in ("runs", "results") for sub in (row.get(k) or [] if isinstance(row.get(k), list) else [])]
        norm = []
        for v in vals:
            t = str(v or "").strip().lower()
            if t in ("pass", "passed", "ok", "success"): norm.append("pass")
            elif t in ("not run", "not_run", "missing", "notrun") or "not run" in t: norm.append("not_run")
            elif t: norm.append("fail")
        if not norm: continue
        states.append("fail" if "fail" in norm else "pass" if norm and all(x == "pass" for x in norm) else "not_run")
    return "fail" if "fail" in states else "pass" if "pass" in states else "not_run" if "not_run" in states else None
def add_due_eval(root, stage, result, ids, real_model, cases_meta):
    for sid, fn, cid, tests, where in due_eval_entries(root, stage):
        for sn in ("linux", "macos", "windows"):
            if (sid, fn) not in result[sn]:
                result[sn].append((sid, fn))
            if sid not in ids[sn]:
                ids[sn].append(sid)
            real_model[sn].add((sid, fn))
            cases_meta[(sid, fn)] = {"card": cid, "tests": tests, "where": where, "python": False}

def eval_lines(root, merged=None):
    root = pathlib.Path(root)
    bp = root / "docs/tasks/blocks.json"
    if bp.is_file() and not isinstance(json.loads(bp.read_text(encoding="utf-8")), dict):
        raise ValueError("blocks.json is not an object")
    reg = load_registry(root)
    out = []
    for e in reg.get("outer", []):
        if not isinstance(e, dict) or e.get("level") != "eval":
            continue
        if merged is not None:
            by = e.get("by") or []
            if any(b not in merged for b in by):
                continue
        out.append(f"judged at the batch gate: {e.get('name')} (real model)")
    return out
def load_results(path, root, validate_meta=True):
    p = pathlib.Path(path)
    if not p.is_absolute():
        p = root / p
    if p.is_dir():
        merged = []
        meta = {}
        systems = set()
        for cp in sorted(list(p.rglob("*.xml")) + list(p.rglob("*.json"))):
            rawd = None
            if cp.suffix == ".json":
                try:
                    rawd = json.loads(cp.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    return None, f"unreadable results file: {cp.name}"
                if isinstance(rawd, dict):
                    miss = next((k for k in ("commit", "tree", "system") if not rawd.get(k)), None)
                    if miss:
                        return None, f"results file {cp.name} has no {miss}"
                    h, t = git_head(root), git_tree(root)
                    if validate_meta and h and rawd.get("commit") != h:
                        return None, f"results file {cp.name} is for another commit"
                    if validate_meta and t and rawd.get("tree") != t:
                        return None, f"results file {cp.name} is from a different tree"
                    systems.add(str(rawd.get("system")))
            d, err = load_results(cp, root, validate_meta)
            if err:
                return None, err
            if d:
                merged.extend(d.get("tests") or [])
            if isinstance(rawd, dict):
                meta.setdefault("commit", rawd.get("commit"))
                meta.setdefault("tree", rawd.get("tree"))
        if not merged:
            return None, None
        out = {"tests": merged}
        if meta:
            out.update(meta)
            out["system"] = next(iter(systems)) if len(systems) == 1 else "mixed"
        return out, None
    if not p.is_file():
        return None, None
    if p.suffix == ".xml":
        try:
            tests = []
            for tc in ET.parse(p).getroot().iter("testcase"):
                cls, name = tc.get("classname", ""), tc.get("name", "")
                if not cls or not name: raise ValueError("testcase needs classname and name")
                ok, skipped_tc, out = True, False, ""
                for child in tc:
                    if child.tag in ("failure", "error"):
                        ok = False
                        out = (child.text or child.get("message") or "")
                    elif child.tag == "skipped":
                        ok = False
                        skipped_tc = True
                        out = "skipped: " + (child.get("message") or "")
                    elif child.tag in ("system-out", "system-err"):
                        out += (child.text or "")
                entry = {"name": name, "binary": cls, "status": "skipped" if skipped_tc else ("passed" if ok else "failed"), "output": out}
                tests.append(entry)
            return {"tests": tests}, None
        except Exception as exc:
            return None, f"unreadable results file: {p}"
    data = load_json(p)
    if not isinstance(data, dict):
        return None, f"unreadable results file: {p}"
    if p.suffix == ".json":
        miss = next((k for k in ("commit", "tree", "system") if not data.get(k)), None)
        if miss:
            return None, f"results file {p.name} has no {miss}"
    return data, None
_TEST_FILE_CACHE = {}
def _test_file_index(root):
    key = str(root)
    if key in _TEST_FILE_CACHE:
        return _TEST_FILE_CACHE[key]
    idx = {}
    for base in (root / "tests", root / "crates", root / "tools" / "tests"):
        if not base.is_dir():
            continue
        for p in list(base.rglob("*.rs")) + list(base.rglob("*.py")):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = p.relative_to(root).as_posix()
            if "/tests/" in "/" + rel or rel.startswith("tests/") or rel.startswith("tools/tests/"):
                for m in re.finditer(r'\b(?:fn|def)\s+(?:test_)?([A-Za-z_]\w*)\s*\(', text):
                    idx.setdefault(m.group(1), rel)
    _TEST_FILE_CACHE[key] = idx
    return idx
def find_test_file(root, name):
    if not name:
        return None
    return _test_file_index(root).get(name)
_PKG_CACHE = {}
def _nearest_package(root, rel):
    p = (root / rel).parent
    root = root.resolve()
    while True:
        cf = p / "Cargo.toml"
        if cf.is_file():
            try:
                txt = cf.read_text(encoding="utf-8", errors="replace")
            except OSError:
                txt = ""
            if "[package]" in txt:
                m = re.search(r'(?m)^name\s*=\s*"([^"]+)"', txt)
                if m:
                    return p.resolve(), m.group(1), txt
        if p == root or p.parent == p:
            break
        p = p.parent
    return None, None, ""
def _binary_candidates(root, rel):
    if not rel:
        return set()
    pkgroot, pkg, cargo = _nearest_package(root, rel)
    out = set()
    if pkgroot is not None:
        try:
            sub = (root / rel).resolve().relative_to(pkgroot).as_posix()
        except ValueError:
            sub = rel
        parts = sub.split("/")
        mapped = None
        for blk in re.findall(r"(?ms)^\[\[test\]\](.*?)(?=^\[|\Z)", cargo):
            nm = re.search(r'(?m)^name\s*=\s*"([^"]+)"', blk)
            pm = re.search(r'(?m)^path\s*=\s*"([^"]+)"', blk)
            if not nm:
                continue
            want = (pm.group(1) if pm else f"tests/{nm.group(1)}.rs").lstrip("./")
            if sub == want or sub.startswith(want.rstrip("/") + "/"):
                mapped = nm.group(1)
                break
        if mapped is not None:
            out.add(f"{pkg}::{mapped}")
            out.add(mapped)
        elif parts and parts[0] == "tests" and len(parts) >= 2:
            if len(parts) == 2 and parts[1].endswith(".rs"):
                target = parts[1][:-3]
            elif len(parts) >= 3 and parts[-1] == "main.rs":
                target = parts[1]
            else:
                target = parts[1]
            if target:
                out.add(f"{pkg}::{target}")
                out.add(target)
        elif parts and parts[0] == "src":
            stem = pathlib.PurePosixPath(parts[-1]).stem
            out.add(pkg)
            out.add(f"{pkg}::bin/{stem}")
            out.add(f"{pkg}::bin/{pkg}")
    else:
        parts = pathlib.PurePosixPath(rel).parts
        if len(parts) > 2 and parts[0] == "crates":
            pkg = parts[1]
            if "tests" in parts:
                i = parts.index("tests")
                after = list(parts[i + 1:])
                if after:
                    target = after[0][:-3] if len(after) == 1 and after[0].endswith(".rs") else after[0]
                    out.add(f"{pkg}::{target}")
                    out.add(target)
    out.add(rel)
    return out
def matched_result(data, name, root, paths=None):
    if not data or not name:
        return None
    if paths:
        bins = set()
        for p in paths:
            bins |= _binary_candidates(root, p)
        tf = None
    else:
        tf = find_test_file(root, name)
        bins = _binary_candidates(root, tf) if tf else None
    rank = {"passed": 1, "skipped": 2, "failed": 3}
    best = None
    for t in data.get("tests") or []:
        if not isinstance(t, dict):
            continue
        tname = t.get("name")
        if not isinstance(tname, str):
            continue
        if tname != name and not tname.endswith("::" + name):
            continue
        b = t.get("binary")
        if b:
            if bins is not None and b not in bins:
                continue
        if best is None or rank.get(t.get("status"), 3) > rank.get(best.get("status"), 1):
            best = t
        if best is not None and best.get("status") == "failed":
            break
    return best
def case_files(card, name):
    """用例写了 `where: test:…` 就是那个文件；没写就是卡的 `tests`，加上 `edits` 里的测试文件。查不到给 None。"""
    card = card or {}
    for c in card.get("cases") or []:
        if isinstance(c, dict) and c.get("name") == name and str(c.get("where") or "").startswith("test:"):
            return [c["where"][5:].split("::")[0]]
    edits = [p for p in card.get("edits") or [] if isinstance(p, str) and re.search(r"(?:^|/)tests/.*\.(?:rs|py)$", p)]
    return sorted({p for p in card.get("tests") or [] if isinstance(p, str)} | set(edits)) or None
def _read_seam_log(seam_dir, name, res=None):
    if not seam_dir:
        return None
    d = pathlib.Path(seam_dir)
    if not d.is_dir():
        return None
    files = []
    want = None
    if isinstance(res, dict) and res.get("binary"):
        san = lambda x: str(x).replace("::", ".").replace("/", ".")
        full = res.get("name") or name
        want = f"{san(res.get('binary'))}__{san(full)}.log"
    for p in sorted(d.glob("*.log")):
        if want is not None:
            if p.name == want:
                files.append(p)
            continue
        tail = p.stem.split("__", 1)[1] if "__" in p.stem else p.stem
        if p.stem == name or tail == name or tail.replace(".", "::") == name:
            files.append(p)
    if len(files) > 1 and len({p.stem.split("__", 1)[0] for p in files}) > 1:
        return None
    if not files:
        return None
    out = []
    for p in files:
        try:
            out.append(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            pass
    return "\n".join(out) if out else None
def _parse_log(text):
    if text:
        text = text.replace("\\", "/")
    real, fake, want, cut, stubs = [], [], set(), set(), set()
    if not text:
        return {"real": real, "fake": fake, "want": want, "cut": cut, "stubs": stubs}
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"fn\s+(\S+)\s+real(?:\s+(\S+))?", s)
        if m:
            real.append((m.group(1), m.group(2) or "?"))
            continue
        m = re.match(r"fn\s+(\S+)\s+fake", s)
        if m:
            fake.append(m.group(1))
            continue
        if s.startswith("want "):
            want.add(s[5:].strip())
        elif s.startswith("cut "):
            cut.add(s[4:].strip())
        elif s.startswith("stub "):
            stubs.add(s[5:].strip().split()[0])
    return {"real": real, "fake": fake, "want": want, "cut": cut, "stubs": stubs}
@functools.lru_cache(maxsize=1024)
def _strip_code(text, keep_strings=False, drop_cfg_test=True):
    """去掉注释/字符串（可选保留字符串内容），并去掉 #[cfg(test)] 块。"""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and nxt == "*":
            depth, i = 1, i + 2
            while i < n and depth:
                if text.startswith("/*", i):
                    depth += 1
                    i += 2
                elif text.startswith("*/", i):
                    depth -= 1
                    i += 2
                else:
                    if text[i] == "\n":
                        out.append("\n")
                    i += 1
            continue
        raw_start = None
        if c == "r" and nxt in ('"', "#"):
            raw_start = i + 1
        elif c == "b" and nxt == "r":
            raw_start = i + 2
        if raw_start is not None:
            k = raw_start
            hashes = 0
            while k < n and text[k] == "#":
                hashes += 1
                k += 1
            if k < n and text[k] == '"':
                close = '"' + "#" * hashes
                j = k + 1
                while j < n:
                    if text.startswith(close, j):
                        j += len(close)
                        break
                    j += 1
                if keep_strings:
                    out.append(text[i:j])
                else:
                    out.append(" " * (j - i))
                i = j
                continue
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    break
                j += 1
            if keep_strings:
                out.append(text[i:j + 1])
            else:
                out.append(" " * (j + 1 - i))
            i = j + 1
            continue
        if c == "'" and i + 2 < n:
            j = i + 1
            if text[j] == "\\":
                j += 2
            else:
                j += 1
            if j < n and text[j] == "'":
                out.append(text[i:j + 1] if keep_strings else " " * (j + 1 - i))
                i = j + 1
                continue
        out.append(c)
        i += 1
    s = "".join(out)
    if drop_cfg_test:
        blank = _strip_code(text, keep_strings=False, drop_cfg_test=False)
        res = []
        pos = 0
        while True:
            m = re.search(r"#\[cfg\(test\)\]", blank[pos:])
            if not m:
                res.append(s[pos:])
                break
            start = pos + m.start()
            res.append(s[pos:start])
            k = pos + m.end()
            semi = blank.find(";", k)
            brace = blank.find("{", k)
            if semi != -1 and (brace == -1 or semi < brace):
                pos = semi + 1
                continue
            if brace < 0:
                pos = k
                continue
            depth = 0; j = brace
            while j < len(blank):
                if blank[j] == "{":
                    depth += 1
                elif blank[j] == "}":
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                j += 1
            pos = j
        s = "".join(res)
    return s
def _blanked_code(text):
    return _strip_code(text, keep_strings=False), _strip_code(text, keep_strings=True)
def _brace_pairs(text):
    stack, pairs = [], {}
    for i, ch in enumerate(text):
        if ch == "{": stack.append(i)
        elif ch == "}" and stack: pairs[stack.pop()] = i
    return pairs
def _fn_body_open(text, start):
    paren = bracket = angle = brace = skip = 0
    for i, ch in enumerate(text[start:], start):
        if skip: skip = False; continue
        if brace: brace += (ch == "{") - (ch == "}"); continue
        if text[i:i + 2] in ("->", "=>") or text[i - 1:i + 3] in (" << ", " >> "):
            skip = True; continue
        if ch in "([<": paren += ch == "("; bracket += ch == "["; angle += ch == "<"
        elif ch in ")]>":
            paren, bracket, angle = (max(0, n - (ch == c)) for n, c in zip((paren, bracket, angle), ")]>"))
        elif ch == "{" and not (paren or bracket or angle): return i
        elif ch == "{": brace = 1
        elif ch == ";" and not (paren or bracket or angle): return -1
    return -1
def area_patterns(reg):
    return reg.get("areas") or {}
def area_of(path, reg):
    rel = path if isinstance(path, str) else str(path)
    areas = area_patterns(reg)
    for area, pats in areas.items():
        for pat in pats or []:
            if not any(ch in pat for ch in "*?[") and rel == pat:
                return area
    for area, pats in areas.items():
        for pat in pats or []:
            if fnmatch.fnmatchcase(rel, pat):
                return area
            if pat.endswith("/*") and rel.startswith(pat[:-1]):
                return area
    return None
def src_files(root):
    out = []
    base = root / "crates"
    if not base.is_dir():
        return out
    for p in sorted(base.rglob("*.rs")):
        rel = p.relative_to(root).as_posix()
        parts = rel.split("/")
        if "tests" in parts or "testkit" in parts or "/data/" in rel:
            continue
        out.append((rel, p))
    return out
_SRC_TEXT_CACHE = {}
def source_texts(root):
    key = str(root)
    cached = _SRC_TEXT_CACHE.get(key)
    if cached is not None:
        return cached
    out = [(rel, p.read_text(encoding="utf-8", errors="replace")) for rel, p in src_files(root)]
    _SRC_TEXT_CACHE[key] = out
    return out
def _use_tree(code):
    imports, aliases, wild = {}, {}, []
    def walk(pre, body):
        body = body.strip()
        if "{" in body:
            head, rest = body.split("{", 1); pre = pre + [x for x in head.split("::") if x]
            depth, cur = 0, ""
            for ch in rest.rsplit("}", 1)[0] + ",":
                depth += (ch == "{") - (ch == "}")
                if ch == "," and not depth: walk(pre, cur); cur = ""
                else: cur += ch
            return
        bits = body.rsplit(" as ", 1) if " as " in body else [body]
        path = [x for x in pre + bits[0].split("::") if x not in ("crate", "self", "super")]
        if not path: return
        if path[-1] == "*": wild.append(path[-2] if len(path) > 1 else ""); return
        name = bits[1].strip() if len(bits) > 1 else path[-1]
        if len(path) == 1 or len(bits) > 1: aliases[name] = path[-1]
        if len(path) == 1: imports[name] = path[0]
        else: imports[name] = "::".join(path[-2:])
    for m in re.finditer(r"\buse\s+([^;]+);", code): walk([], m.group(1))
    return imports, aliases, wild
def _func_calls_and_marked(root, markers=None):
    texts = source_texts(root)
    if markers is None: markers = _collect_markers_from_texts(texts)
    calls = []
    for rel, text in texts:
        code = _strip_code(text, keep_strings=False)
        imports, aliases, wild = _use_tree(code)
        for lineno, line in enumerate(code.splitlines(), 1):
            for m in re.finditer(r"\b([a-z_][A-Za-z0-9_]*)\s*\(", line):
                name = m.group(1)
                if re.search(r"\bfn\s+$", line[:m.start()]): continue
                if name in imports and (m.start() == 0 or line[m.start()-1] != ":"):
                    tgt = imports[name]
                    calls.append((rel, tgt if "::" in tgt else f"{tgt}::{name}", lineno))
                elif wild and (m.start() == 0 or line[m.start()-1] not in ".:"):
                    for wm in wild:
                        if any(mk["fn"] == name and wm in mk["mods"] for mk in markers):
                            calls.append((rel, f"{wm}::{name}", lineno))
            for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)::([a-z_][A-Za-z0-9_]*)\s*(?:::\s*<[^;()]*>)?\(", line):
                rawmod, fn = m.group(1), m.group(2); mod = aliases.get(rawmod, rawmod)
                prefix = line[:m.start()]
                if re.search(r"\b(std|core|alloc|tokio|serde|serde_json)::$", prefix):
                    continue
                if rawmod in ("std", "core", "alloc", "tokio", "serde", "serde_json", "self", "super", "crate"):
                    continue
                calls.append((rel, f"{mod}::{fn}", lineno))
    return calls
def _caller_short(caller_rel):
    parts = caller_rel.split("/"); tail = parts[parts.index("src") + 1:] if "src" in parts else parts
    if tail and tail[0] == "db": return "runner/db"
    return f'{tail[0]}/{tail[-1].rsplit(".", 1)[0]}' if len(tail) >= 2 else (tail[0].rsplit(".", 1)[0] if tail else caller_rel)
def _seam_decls(texts):
    seams = {}
    for rel, text in texts:
        code = _strip_code(text, keep_strings=True)
        for m in re.finditer(r'\bseam!\s*\(\s*([A-Za-z_]\w*)\s*:\s*(?:"([^"]+)"|(?:async\s+)?fn)', code):
            seams[m.group(1)] = m.group(2) or m.group(1)
    return seams
def _collect_markers_from_texts(texts, seams=None):
    seams = _seam_decls(texts) if seams is None else seams
    out = []
    for rel, text in texts:
        blank, code = _blanked_code(text)
        pairs = _brace_pairs(blank)
        fns = []
        for m in re.finditer(r'\bfn\s+([A-Za-z_]\w*)\s*[<(]', blank):
            j = _fn_body_open(blank, m.end() - 1)
            if j >= 0 and j in pairs: fns.append((m.start(), pairs[j], m.group(1)))
        def enclosing(pos):
            hit = max(((p, fn) for p, end, fn in fns if p < pos < end), default=(0, ""))[1]
            return hit or max(((m.start(), m.group(1)) for m in re.finditer(r'\bfn\s+([A-Za-z_]\w*)\s*[<(]', blank) if m.start() < pos), default=(0, ""))[1]
        pp = pathlib.PurePosixPath(rel); stem, parent = pp.stem, pp.parent.name
        parts = rel.split("/")
        crate = parts[1] if rel.startswith("crates/") and len(parts) > 1 else ""
        crate_short = crate.split("-")[-1] if crate else ""
        moddirs = (set(parts[parts.index("src") + 1:-1]) if "src" in parts else set()) | {stem, parent, crate_short}
        moddirs.discard(""); moddirs.discard("src")
        modname = parent if stem == "mod" else stem
        def rec(log, fn, pos, qualify=False, asyn=False, raw=None):
            if not fn and "::" in log: fn = log.split("::")[-1]
            if qualify and "::" not in log and modname:
                log = f"{modname}::{log}"
            out.append({"log": log, "file": rel, "fn": fn, "raw": log if raw is None else raw, "mods": moddirs | {log.split("::")[0]}, "crate": crate, "async": asyn})
        for m in re.finditer(r'\b(mark|hit|via|via_async)!', blank):
            kind = m.group(1)
            if kind in ("via", "via_async"):
                q = re.match(r'\s*\(\s*([A-Za-z_]\w*)', blank[m.end():])
                if q: rec(seams.get(q.group(1), q.group(1)), enclosing(m.start()), m.start(), asyn=kind == "via_async")
                continue
            q = re.match(r'\s*\(\s*"([^"]+)"', code[m.end():])
            if not q: continue
            raw = q.group(1)
            if kind == "mark": rec(raw, enclosing(m.start()), m.start(), qualify=True, raw=raw)
            elif "::" not in raw and crate_short:
                rec(f"{crate_short}::{raw}", enclosing(m.start()), m.start(), qualify=False)
            else: rec(raw, enclosing(m.start()), m.start(), qualify=True)
    return out
def _reach(root):
    """包 → 顺着 Cargo.toml 的依赖表一路够得着的包，改过名、patch 过的也认。依赖里没有，就一定调不到。"""
    load = lambda p: tomllib.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    deps = lambda t: [v if k.endswith("dependencies") else deps(v) for k, v in t.items() if isinstance(v, dict)]
    said, top = {}, load(pathlib.Path(root, "Cargo.toml"))
    for p in pathlib.Path(root).glob("crates/*/Cargo.toml"): said[p.parent.name] = str(deps(load(p)))
    for table in (top.get("workspace", {}).get("dependencies", {}), *top.get("patch", {}).values()):
        for name, dep in table.items(): said[name] = said.get(name, "") + f" {dep}"
    near = {p: {q for q in said if q == p or re.search(rf"(?<![\w-]){re.escape(q)}(?![\w-])", t)}
            for p, t in said.items()}
    for _ in said: near = {p: n.union(*(near[q] for q in n)) for p, n in near.items()}
    return near
def _far(rel, marker, reach):
    """这个文件的包，依赖里够不着标记所在的包。没有清单的包不知道，不算。"""
    return marker.get("crate") not in (reach or {}).get((rel + "/").split("/")[1], [marker.get("crate")])
def _uses_target(caller_text, caller_rel, marker, reach=None):
    """不给 reach：查跨区调用，宁可多算；给了：查标记有没有人用，那个包够不着就一定没用到。"""
    caller_crate = caller_rel.split("/")[1] if caller_rel.startswith("crates/") else ""
    if caller_crate and caller_crate == marker.get("crate"): return True
    if _far(caller_rel, marker, reach): return False
    cn = marker.get("crate", "").replace("-", "_")
    if cn and re.search(rf"\b{re.escape(cn)}\s*::", caller_text): return True
    names = "|".join([re.escape(x) for x in marker.get("mods") or []] + ([r"\*"] if reach is None else []))
    return any((cn and cn in u) or (names and re.search(rf"(?<!\w)(?:{names})(?!\w)", u))
               for u in re.findall(r"\buse\s+([^;]+);", caller_text))
def _call_matches_marker(mod, fn, caller_rel, caller_text, marker, reach=None):
    return (fn == marker.get("fn") and mod in (marker.get("mods") or set())
            and _uses_target(caller_text, caller_rel, marker, reach))
def _marker_called(marker, texts, calls, text_by_rel, codes, reach):
    for caller_rel, target, _ln in calls:
        mod, _, fn = target.partition("::")
        if _call_matches_marker(mod, fn, caller_rel, codes.get(caller_rel, ""), marker, reach): return True
    fn = marker.get("fn", "")
    for rel, code in codes.items() if fn else ():
        if _far(rel, marker, reach): continue
        if marker.get("log", "")[:1].isupper() and re.search(rf"\.{re.escape(fn)}\s*\(", code): return True
        for mod in marker.get("mods") or []:
            if re.search(rf"\b{re.escape(mod)}::{re.escape(fn)}\b", code) and _uses_target(code, rel, marker, reach):
                return True
        if rel == marker.get("file"):
            for m in re.finditer(rf"(?<![\w.]){re.escape(fn)}\s*\(", code):
                before = code[max(0, m.start() - 12):m.start()]
                if not re.search(r"\bfn\s+$", before):
                    return True
    return False
def _git_lines(root, args):
    r = subprocess.run(["git"] + args, cwd=root, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""
def marker_removed_errors(root):
    errs = []
    base = ""
    for ref in ("main", "origin/main"):
        b = _git_lines(root, ["merge-base", ref, "HEAD"]).strip()
        if b:
            base = b
            break
    if not base:
        return errs
    changed = [x for x in _git_lines(root, ["diff", "--name-only", base, "HEAD", "--", "crates"]).splitlines() if x.endswith(".rs")]
    if not changed:
        return errs
    current_texts = source_texts(root)
    current_by_rel = dict(current_texts)
    seams = _seam_decls(current_texts)
    current_markers = _collect_markers_from_texts(current_texts, seams)
    current_logs = {(mk["file"], mk["fn"], mk["log"]) for mk in current_markers}
    for rel in changed:
        if rel not in current_by_rel:
            continue
        base_text = _git_lines(root, ["show", f"{base}:{rel}"])
        if not base_text:
            continue
        base_markers = _collect_markers_from_texts([(rel, base_text)], seams)
        cur_text = current_by_rel[rel]
        for mk in base_markers:
            fn = mk.get("fn", "")
            if not fn:
                continue
            if not re.search(rf'\bfn\s+{re.escape(fn)}\s*[<(]', cur_text):
                continue
            if (rel, fn, mk.get("log")) not in current_logs:
                errs.append(f'跨块的函数记号没了: {mk.get("log")} ({rel}::{fn})')
    return list(dict.fromkeys(errs))
def compute_cross(root, reg, cards, merged):
    """返回 (uncovered_edges, ambiguous_calls, ambiguous_areas, nobody, marked)."""
    texts = source_texts(root)
    text_by_rel = dict(texts)
    markers = _collect_markers_from_texts(texts)
    calls = _func_calls_and_marked(root, markers)
    ambiguous_calls = []
    codes = {rel: _strip_code(t, keep_strings=False) for rel, t in texts}
    for mk in [m for m in markers if m["fn"] and m["log"][:1].isupper()]:  # 方法：调的地方只写 `x.refresh(`，看不出是谁的
        only = sum(len(re.findall(rf"\bfn\s+{re.escape(mk['fn'])}\s*[<(]", c)) for c in codes.values()) == 1
        for rel in [r for r, c in codes.items() if re.search(rf"\.{re.escape(mk['fn'])}\s*\(", c)]:
            if only or re.search(rf"\b{re.escape(mk['log'].split('::')[0])}\b", codes[rel]):
                calls.append((rel, mk["log"], 0))
            elif rel != mk["file"]:
                ambiguous_calls.append(f"{_caller_short(rel)} -> .{mk['fn']}( (is it {mk['log']}?)")
    owner = {}
    for cid, c in cards.items():
        for k in ("owns", "creates"):
            for p in c.get(k) or []:
                if isinstance(p, str) and p != "**":
                    owner.setdefault(p, cid)
    def card_for(rel):
        if rel in owner:
            return owner[rel]
        for pat, cid in owner.items():
            if any(ch in pat for ch in "*?[") and fnmatch.fnmatchcase(rel, pat):
                return cid
        return None
    explicit_areas = {}
    for rel, _ in texts:
        a = area_of(rel, reg)
        if a:
            explicit_areas[rel] = a
    resolved_cache = {}
    ambiguous_areas = []
    def resolved_area(rel):
        if rel in resolved_cache:
            return resolved_cache[rel]
        if rel in explicit_areas:
            resolved_cache[rel] = explicit_areas[rel]
            return resolved_cache[rel]
        d = pathlib.PurePosixPath(rel).parent
        peers = {a for r, a in explicit_areas.items() if pathlib.PurePosixPath(r).parent == d}
        if len(peers) == 1:
            resolved_cache[rel] = next(iter(peers))
            return resolved_cache[rel]
        if len(peers) > 1:
            msg = f"area ambiguous: {rel} ({', '.join(sorted(peers))})"
            if msg not in ambiguous_areas:
                ambiguous_areas.append(msg)
        resolved_cache[rel] = None
        return None
    uncovered = []
    seen = set()
    for caller_rel, target, _ln in calls:
        if "::" not in target:
            continue
        mod, fn = target.split("::", 1)
        caller_text = text_by_rel.get(caller_rel, "")
        matches = [mk for mk in markers if _call_matches_marker(mod, fn, caller_rel, caller_text, mk)]
        if not matches:
            continue
        if len(matches) > 1:
            matches = [mk for mk in matches if mk["log"] == target] or matches
        if len(matches) > 1:
            disp, here = f"{_caller_short(caller_rel)} -> {target}", resolved_area(caller_rel)
            if disp not in ambiguous_calls:
                ambiguous_calls.append(disp)
            if here and any(resolved_area(mk["file"]) not in (None, here) for mk in matches) and (caller_rel, target) not in seen:
                seen.add((caller_rel, target))
                uncovered.append((caller_rel, target))
            continue
        mk = matches[0]
        target_rel = mk["file"]
        target_sym = mk["log"]
        ca, ta = resolved_area(caller_rel), resolved_area(target_rel)
        if ca is None or ta is None:
            continue
        if ca == ta:
            continue
        caller_card, target_card = card_for(caller_rel), card_for(target_rel)
        if caller_card and caller_card not in merged:
            continue
        if target_card and target_card not in merged:
            continue
        key = (caller_rel, target_sym)
        if key in seen:
            continue
        seen.add(key)
        uncovered.append((caller_rel, target_sym))
    marked = {}
    for mk in markers:
        marked.setdefault(mk["log"], mk["file"])
    nobody, reach = [], _reach(root)
    for mk in markers:
        if not _marker_called(mk, texts, calls, text_by_rel, codes, reach):
            if mk["log"] not in nobody:
                nobody.append(mk["log"])
    return uncovered, ambiguous_calls, ambiguous_areas, nobody, marked
def scan_errors(root, reg, cards, merged):
    errors = []
    stub_errors = 0
    for rel, p in src_files(root):
        text = p.read_text(encoding="utf-8", errors="replace")
        code_expr, code_all = _blanked_code(text)
        for m in re.finditer(r"\bstub!", code_expr):
            qa = re.match(r'\s*(?:\(\s*)?(?:"([^"]+)")?', code_all[m.end():])
            lineno = code_all.count("\n", 0, m.start()) + 1
            cid = (qa.group(1) if qa and qa.group(1) else 'here: write stub!("P15-...")')
            if not ID_RE.fullmatch(cid) or cid not in cards:
                errors.append(f"{rel}:{lineno}: no such card {cid}")
                stub_errors += 1
                continue
            c = cards[cid]
            allowed = set(c.get("owns") or []) | set(c.get("edits") or [])
            if rel not in allowed:
                errors.append(f"{rel}:{lineno}: {cid} does not own {rel}")
                stub_errors += 1
            if cid in merged:
                errors.append(f"{rel}:{lineno}: {cid} is merged but its stub is still there")
                stub_errors += 1
        for m in re.finditer(r"\bfn\s+[A-Za-z_][A-Za-z0-9_]*\s*(?:<[^{}]*?>)?\s*\([^)]*\)[^{]*\{([^{}]*)\}", code_expr, re.S):
            body = m.group(1).strip()
            if re.fullmatch(r"todo!\s*\([^)]*\)\s*;?", body):
                ln = code_expr[:m.start()].count("\n") + 1
                errors.append(f"{rel}:{ln}: empty function uses todo!()")
                stub_errors += 1
            elif re.fullmatch(r"panic!\s*\(.*\)\s*;?", body, re.S):
                ln = code_expr[:m.start()].count("\n") + 1
                errors.append(f"{rel}:{ln}: empty function panics instead of saying not built yet")
                stub_errors += 1
    for rel in ("tools", "scripts"):
        d = root / rel
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*.sh")):
            try:
                lines = [l.strip() for l in p.read_text(encoding="utf-8", errors="replace").splitlines()
                         if l.strip() and not l.strip().startswith("#")]
            except OSError:
                continue
            if lines in ([], ["exit 0"], [":", "exit 0"], [":"]):
                rp = p.relative_to(root).as_posix()
                errors.append(f"{rp}:1: empty script exits 0 without saying not built yet")
                stub_errors += 1
    tables = reg.get("tables") or {}
    for rel, p in src_files(root):
        if "/src/" not in rel:
            continue
        if rel in SQL_EXCEPTIONS:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        code = re.sub(r"\\\s*\n", " \n", _strip_code(text, keep_strings=True))
        for m in SQL_RE.finditer(code):
            if m.group(0).lstrip().upper().startswith("UPDATE") and not re.match(r"\s+(?:AS\s+\w+\s+)?SET\b", code[m.end():], re.I):
                continue
            table = m.group(1).lower().strip("\"'`")
            table_lookup = next((t for t in tables if t.lower() == table), None)
            if table_lookup is None:
                continue
            owner_area = tables[table_lookup]
            a = area_of(rel, reg)
            if a is None:
                d = pathlib.PurePosixPath(rel).parent
                peers = set()
                for pr, _ in src_files(root):
                    if pathlib.PurePosixPath(pr).parent == d:
                        pa = area_of(pr, reg)
                        if pa:
                            peers.add(pa)
                if len(peers) == 1:
                    a = next(iter(peers))
            lineno = code[:m.start()].count("\n") + 1
            if a is None:
                errors.append(f"{rel}:{lineno}: not in any area, writes {table_lookup}")
            elif a != owner_area:
                errors.append(f"{rel}:{lineno}: {table_lookup} belongs to {owner_area}; call its function")
    return errors, stub_errors
_PY_TEST_CACHE = {}
def _python_test_index(root):
    key = str(root)
    if key in _PY_TEST_CACHE:
        return _PY_TEST_CACHE[key]
    idx = {}
    roots = [root / "tests", root / "crates", root / "tools" / "tests"]
    for base in roots:
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.py")):
            try:
                tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
            except (OSError, SyntaxError):
                continue
            def visit(node, cls=None):
                for n in getattr(node, "body", []) or []:
                    if isinstance(n, ast.ClassDef):
                        visit(n, n.name)
                    elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        nm = n.name[5:] if n.name.startswith("test_") else n.name
                        idx.setdefault(nm, []).append((p, cls, n.name))
            visit(tree, None)
    _PY_TEST_CACHE[key] = idx
    return idx
def stub_cards(*texts):
    out = set()
    for t in texts:
        if t:
            out.update(m.group(1) for m in re.finditer(r"(?:not built yet:\s*|\bstub\s+)(P15-[A-Z]\d\d)", t))
    return out
def python_test_for(root, name, paths=None):
    """Find a Python test function in tests/, crates/, tools/tests/ using ast."""
    if not name:
        return None
    cands = _python_test_index(root).get(name) or []
    if paths:
        rels = {str(x).replace("\\", "/").lstrip("./") for x in paths}
        hit = [c for c in cands if pathlib.Path(c[0]).as_posix().lstrip("./") in rels or any(pathlib.Path(c[0]).as_posix().endswith("/" + r) for r in rels)]
        return hit[0] if hit else None
    return cands[0] if cands else None
def python_is_browser(path):
    return "crates/agent-gateway/tests/ui/" in pathlib.Path(path).as_posix()
def python_cmd(path, cls, func, text):
    """真是 unittest 的类才当脚本跑，别的（顶上的函数、普通的类）都交给 pytest。"""
    if cls and re.search(rf"(?m)^class\s+{re.escape(cls)}\s*\([^)]*TestCase", text):
        return [sys.executable, "-I", str(path), "-v", f"{cls}.{func}"]
    return [sys.executable, "-I", "-m", "pytest", "-v", "::".join([str(path), *([cls] if cls else []), func])]
def run_python_test(root, path, cls, func, system, name=None):
    if python_is_browser(path) and system not in ("linux", "nightly"):
        return None, "judged on linux"
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    cmd = python_cmd(path, cls, func, text)
    try:
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=300,
                           encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"name": name or func, "status": "error", "output": f"python test failed: {e}"}, None
    out = (r.stdout or "") + (r.stderr or "")
    no_tests = (not out.strip()) or bool(re.search(r"Ran 0 tests|NO TESTS RAN|no tests ran", out, re.I))
    unittest_mode = bool(cls and re.search(rf"(?m)^class\s+{re.escape(cls)}\s*\([^)]*TestCase", text))
    skip_out = "\n".join(line for line in out.splitlines() if not (_py_summary(line) & {"failed", "skipped", "xfailed"})) if unittest_mode else out
    skipped = _skip_line(skip_out) or bool(re.search(r"skipped=[1-9]\d*", out))
    if unittest_mode:
        err = r.stderr or ""
        selected_ran = bool(re.search(r"(?m)^Ran 1 test in ", err)) and bool(re.search(r"(?m)^OK\s*$", err))
    else:
        selected_ran = bool(re.search(r"(?m)(?:^|=+\s*)[1-9]\d* passed(?:, \d+ warnings?)?(?: in |\s*$)", (r.stdout or "") + "\n"))
    ok = r.returncode == 0 and not no_tests and not skipped and selected_ran
    bad_run = re.search(r"(?m)_FailedTest|^(?:OK \((?:skipped|expected failures)=|FAILED \(unexpected successes=)", out)
    ran = not bad_run and (bool(re.search(r"(?m)^Ran 1 test in ", out)) or any("failed" in _py_summary(line) for line in out.splitlines()))
    return {"name": name or func, "status": "passed" if ok else "failed" if ran else "error", "output": out}, None
def _file_has_via_async(root, rel, target):
    if not rel:
        return False
    fp = root / rel
    try:
        text = fp.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return any(mk.get("async") and mk.get("log") == target
               for mk in _collect_markers_from_texts([(rel, text)]))
LAST_GATE_TESTS = {}
LAST_GATE_BAD = set()
def gate_outcome(root, system, results_path, seam_dir, merged, runner_os=None):
    LAST_GATE_BAD.clear()
    reg = load_registry(root)
    cards = load_cards(root)
    entries = [e for e in reg.get("outer", []) if isinstance(e, dict)]
    errors, infos, early = [], [], []
    scan_errs, _ = scan_errors(root, reg, cards, merged)
    if scan_errs: errors.extend(scan_errs); LAST_GATE_BAD.add("*")
    green_entries = []
    waiting_by_piece = {}
    pieces = reg.get("pieces") or []
    piece_order = [p.get("id") for p in pieces if isinstance(p, dict) and p.get("id")]
    status = {"green": {}, "total": {}, "waits": {}}
    data = None
    bad_results = False
    if results_path:
        data, err = load_results(results_path, root)
        if err:
            errors.append(err)
            bad_results = True
        exp_c, exp_t = git_head(root), git_tree(root)
        if data:
            if data.get("commit") and exp_c and data.get("commit") != exp_c:
                errors.append(f"these results are for {str(data.get('commit'))[:7]}")
                bad_results = True
            if data.get("tree") and exp_t and data.get("tree") != exp_t:
                errors.append("results are from a different tree")
                bad_results = True
            if data.get("system") and data.get("system") not in (system, None) and system not in ("nightly", "hand"):
                if data.get("system") != system:
                    errors.append(f"results are for another system: {data.get('system')}")
                    bad_results = True
        rp = pathlib.Path(results_path)
        if not rp.is_absolute():
            rp = root / rp
        if rp.is_dir():
            for cp in sorted(rp.rglob("*.json")):
                try:
                    d = json.loads(cp.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if not isinstance(d, dict):
                    continue
                bad = any(k not in d or not d.get(k) for k in ("commit", "tree", "system"))
                bad = bad or (exp_c and d.get("commit") != exp_c) or (exp_t and d.get("tree") != exp_t)
                if d.get("system") and d.get("system") != system and system not in ("nightly", "hand"):
                    bad = True
                if bad:
                    errors.append(f"results file {cp.name} does not match this run")
                    bad_results = True
        if bad_results:
            data = None
    tests = {e.get("name"): matched_result(data, e.get("name"), root, case_files(cards.get(e.get("card")), e.get("name")))
             for e in entries if isinstance(e.get("name"), str)} if data else {}
    eval_out = eval_lines(root, merged)
    for line in eval_out:
        infos.append(line)
    base_by = {}
    for rel in ("docs/tasks/blocks.json", "docs/proposals/p15/blocks.json"):
        for ref in ("origin/main", "main"):
            txt = _git_lines(root, ["show", f"{ref}:{rel}"])
            if txt:
                try:
                    bd = json.loads(txt)
                except ValueError:
                    continue
                for oe in bd.get("outer") or []:
                    if isinstance(oe, dict) and isinstance(oe.get("name"), str):
                        base_by[oe["name"]] = list(oe.get("by") or [])
                break
        if base_by:
            break
    added_by_seen = set()
    bc_gate = branch_card(root)
    for e in entries:
        name = e.get("name")
        if not isinstance(name, str):
            continue
        lane = entry_lane(e)
        by = [b for b in (e.get("by") or []) if isinstance(b, str)]
        missing = [b for b in by if b not in merged]
        if name in base_by and name not in added_by_seen and bc_gate:
            added_by_seen.add(name)
            extra = [b for b in by if b not in base_by[name]]
            if extra:
                if lane != "ci":
                    errors.append(f'"{name}": change its by in a plan PR')
                elif judged_here(root, cards, e, system, runner_os):
                    chk = result_now(root, tests, e, system, cards) or {}
                    said = stub_cards(chk.get("output"), _read_seam_log(seam_dir, name, chk))
                    errors.extend(f"no stub {z} in this run" for z in extra if chk.get("status") != "failed" or z not in said)
        pid = piece_id(e)
        if judged_here(root, cards, e, system, runner_os):
            status["total"][pid] = status["total"].get(pid, 0) + 1
        if lane == "eval":
            continue
        if lane == "nightly":
            if system != "nightly" and not missing:
                infos.append(f'"{name}" judged nightly')
            if lane != system and system != "nightly":
                continue
        if lane == "hand" and system != "hand":
            infos.append(f'"{name}" judged by hand')
            continue
        by_run = run_by(cards.get(e.get("card")) or {}, name)
        if by_run:
            infos.append(f"judged by {by_run}")
            continue
        if e.get("late") and e.get("card") not in merged:
            if not _body_present(root, name):
                infos.append(f'"{name}" comes with {e.get("card")}')
                continue
        if e.get("card") in merged and tests.get(name) is None and not _body_present(root, name) and not python_test_for(root, name):
            errors.append(f'{e.get("card")} is merged but there is no test named "{name}"')
            continue
        if not judged_here(root, cards, e, system, runner_os):
            if not missing:
                infos.append(f'"{name}" judged on {", ".join(judged_on(root, cards, e))}')
            continue
        if missing:
            got = result_now(root, tests, e, system, cards) or ({} if tests and _body_present(root, name) else None)
            if got is not None and (got.get("status") not in ("passed", "failed") or _skip_line(got.get("output") or "")):
                errors.append(f'"{name}" did not run')
            waiting_by_piece.setdefault(pid, []).append((name, missing))
            continue
        res = result_now(root, tests, e, system, cards)
        if res is None:
            errors.append(f'no results yet: "{name}" did not run' if data is None else f'no test named "{name}"')
            continue
        run_commit = data.get("commit") if isinstance(data, dict) else None
        cr = classify_result(dict(res, commit=run_commit), name, run_commit, git_head(root), root=root, first_sha=git_head(root))
        if passed(res):
            status["green"][pid] = status["green"].get(pid, 0) + 1
            green_entries.append((e, res))
            continue
        if res.get("status") == "failed":
            output = res.get("output") or ""
            seam_text = _read_seam_log(seam_dir, name, res) or ""
            stubs = stub_cards(output, seam_text)
            if not stubs and cr.get("state") != "red":
                hard_bad = (res.get("assertion") is False or _skip_line(output)
                            or bool(re.search(r"error\[E\d+\]|could not compile|Compilation failed|panicked at", output)))
                if hard_bad:
                    errors.append(f'"{name}": {cr.get("reason")}')
                    LAST_GATE_BAD.add(name)
                    continue
            for wrong, line in stub_says(e, stubs, merged, cards):
                (errors if wrong else infos).append(line)
                if wrong:
                    LAST_GATE_BAD.add(name)
            if stubs:
                continue
            LAST_GATE_BAD.add(name)
            if bc_gate and bc_gate in by:
                errors.append(f'{bc_gate} was to turn "{name}" green; it is still red')
            else:
                errors.append(f'"{name}" is red again in block {e.get("block")} ({pid})')
            continue
        LAST_GATE_BAD.add(name)
        if res.get("status") in ("ignored", "skipped") or _skip_line(res.get("output") or ""):
            errors.append(f'"{name}" did not run (skipped)')
        else:
            errors.append(f'"{name}" did not run')
    for e in entries:
        if not isinstance(e, dict) or entry_lane(e) != "ci":
            continue
        name = e.get("name")
        by = e.get("by") or []
        missing = [b for b in by if b not in merged]
        if missing and judged_here(root, cards, e, system, runner_os) and passed(tests.get(name)):
            early.append(f'green before its cards: "{name}" (waits for {", ".join(missing)}). Is the check too loose?')
    for e, res in green_entries:
        name = e.get("name")
        text = _read_seam_log(seam_dir, name, res)
        if text is None:
            continue
        log = _parse_log(text)
        for wrong, line in stub_says(e, log["stubs"], merged, cards):
            if wrong:
                errors.append(line)
                LAST_GATE_BAD.add(name)
        for w in sorted(log["want"]):
            if w not in log["cut"]:
                errors.append(f'the cut in "{name}" was never reached')
                LAST_GATE_BAD.add(name)
        card_e = cards.get(e.get("card")) or {}
        case_e = next((c for c in card_e.get("cases") or [] if isinstance(c, dict) and c.get("name") == name), {})
        given_e = str(case_e.get("given") or "")
        bad_fakes = [f for f in log["fake"] if not FAKE_OK.search(f)]
        for f in [x for x in bad_fakes if x in given_e]:
            infos.append(f'"{name}" replaces {f} as its given allows; that crossing is not counted')
            log["real"] = [r for r in log["real"] if f not in r]
        bad_fakes = [x for x in bad_fakes if x not in given_e]
        if bad_fakes:
            log["real"] = []
            LAST_GATE_BAD.add(name)
            for f in bad_fakes:
                errors.append(f'the crossing in "{name}" replaced {f} with a fake')
        res["_seam"] = log
    uncovered, ambiguous_calls, ambiguous_areas, nobody, marked = compute_cross(root, reg, cards, merged)
    for msg in ambiguous_calls:
        infos.append(f"ambiguous cross-block call: {msg}")
    for msg in ambiguous_areas:
        infos.append(msg)
    if gone := marker_removed_errors(root): errors.extend(gone); LAST_GATE_BAD.add("*")
    green_logs = []
    for e, res in green_entries:
        log = res.get("_seam") or _parse_log(_read_seam_log(seam_dir, e.get("name"), res) or "")
        green_logs.append((e.get("name"), log))
    cur = branch_card(root)
    gate_card = cur is not None and (cards.get(cur) or {}).get("kind") == "gate"
    merged_known = set(merged)
    last_all = False
    if cur and cur in cards:
        others = [cid for cid, c in cards.items()
                  if cid != cur and not cid.startswith("P1-") and c.get("stage") in STAGE_ORDER
                  and not c.get("optional")]
        last_all = bool(others) and all(o in merged_known for o in others)
    for caller_rel, target in uncovered:
        target_rel = marked.get(target, "")
        if target_rel and any(m["log"] == target and m["raw"] != target
                              for m in _collect_markers_from_texts([(target_rel, dict(source_texts(root)).get(target_rel, ""))])):
            errors.append(f'记号要写全：mark!("{target}")'); LAST_GATE_BAD.add("*"); continue
        covered = False
        target_rel_cov = target_rel
        async_marker = _file_has_via_async(root, target_rel_cov, target)
        for name, log in green_logs:
            for sym, loc in log.get("real", []):
                if sym == target and (loc.startswith(caller_rel) or ((cr := any(marked.get(y) == caller_rel or str(l).startswith(caller_rel) for y, l in log.get("real", []) if y != target)) and (loc == "?" or (async_marker and str(loc).startswith(target_rel_cov))))):
                    covered = True
                    break
            if covered:
                break
        if covered:
            continue
        disp = f"{_caller_short(caller_rel)} -> {target}"
        def _own_test_loc(loc):
            loc = str(loc)
            if not target_rel or "/tests/" not in loc:
                return False
            pp, base = pathlib.PurePosixPath(target_rel), pathlib.PurePosixPath(loc).stem
            return base in (pp.stem, f"{pp.parent.name}_{pp.stem}") or base.endswith("_" + pp.stem)
        attempted = any(sym == target and (str(loc).startswith(caller_rel) or loc == "?" or
                                           (target_rel and str(loc).startswith(target_rel)) or
                                           _own_test_loc(loc))
                        for _n, log in green_logs for sym, loc in log.get("real", []))
        if attempted:
            add = f"; 在 {caller_rel} 加 mark!" if any(
                (target, "?") in [tuple(x) for x in lg.get("real", [])] for _, lg in green_logs) else ""
            errors.append(f"no green outer test crosses {disp} with both sides real" + add)
            LAST_GATE_BAD.update(n for n, lg in green_logs if any(y == target for y, _ in lg.get("real", [])))
        elif (gate_card or last_all) and system == "linux":
            errors.append(f"not crossed yet: {disp}"); LAST_GATE_BAD.add("*")
        else:
            infos.append(f"not crossed yet: {disp}")
    if nobody:
        if last_all:
            for sym in sorted(nobody):
                errors.append(f"nobody calls {sym}"); LAST_GATE_BAD.add("*")
        elif gate_card:
            for sym in sorted(nobody):
                infos.append(f"nobody calls yet: {sym}")
    pids = []
    for pid in piece_order:
        if pid not in pids and pid in status["total"]:
            pids.append(pid)
    for pid in status["total"]:
        if pid not in pids:
            pids.append(pid)
    for pid in pids:
        total = status["total"].get(pid, 0)
        green = status["green"].get(pid, 0)
        waits = waiting_by_piece.get(pid, [])
        line = f"{pid}  {green} of {total} green"
        for wname, missing in waits:
            line += f'; "{wname}" waits for {", ".join(missing)}'
        infos.append(line)
    for line in early:
        infos.append(line)
    LAST_GATE_TESTS.clear()
    entry_by_name = {e.get("name"): e for e in entries if isinstance(e, dict)}
    for nm, rs in tests.items():
        e = entry_by_name.get(nm)
        if isinstance(rs, dict) and e is not None and not bad_results and outer_due(root, cards, e, system, merged, runner_os):
            LAST_GATE_TESTS[nm] = dict(rs)
    if isinstance(data, dict):
        for row in _bridge_rows(root):
            nm = row.get("selector")
            rs = matched_result(data, nm, root) if nm else None
            if isinstance(rs, dict) and system in (row.get("systems") or ALL_OS):
                LAST_GATE_TESTS[nm] = dict(rs)
    return errors, infos
def cmd_gate(a, root):
    system = a.on
    if getattr(a, "merged", None):
        merged = {x for x in a.merged.split(",") if x}
    else:
        merged, err = history_state(root)
        if err:
            print(err)
            return 1
    rp = a.results or str(root / "target/outer" / f"results-{system}.json")
    seam = a.seam_log or os.environ.get("OA_SEAM_LOG")
    errors, infos = gate_outcome(root, system, rp, seam, merged, getattr(a, "runner_os", None))
    try:
        op = root / "target" / "outer" / f"outer-results-{system}.json"
        op.parent.mkdir(parents=True, exist_ok=True)
        exported = []
        for nm, v in LAST_GATE_TESTS.items():
            row = dict(v)
            if nm in LAST_GATE_BAD and passed(row):
                row["status"] = "failed"
                row["output"] = row.get("output") or "gate rejected"
            exported.append(row)
        op.write_text(json.dumps({"system": system, "commit": git_head(root), "tree": git_tree(root),
                                  "gate_failed": "*" in LAST_GATE_BAD, "tests": exported},
                                 ensure_ascii=False,
                                 default=lambda o: sorted(o) if isinstance(o, (set, frozenset)) else str(o)),
                      encoding="utf-8")
    except OSError:
        pass
    for line in errors:
        print(line)
    for line in infos:
        print(line)
    return 1 if errors else 0
def _judged_now(root, reg, cards, system, merged, runner_os=None):
    judged, excluded = [], []
    for e in reg.get("outer", []):
        if not isinstance(e, dict) or not isinstance(e.get("name"), str):
            continue
        name = e.get("name")
        ok = outer_due(root, cards, e, system, merged, runner_os)
        if ok:
            judged.append(name)
        else:
            excluded.append(name)
    return judged, excluded
def write_nextest_config(root, path, default_filter):
    base = (root / ".config/nextest.toml").read_text(encoding="utf-8")
    line = "default-filter = " + json.dumps(default_filter)
    lines = base.splitlines()
    out = []
    inserted = False
    for i, ln in enumerate(lines):
        out.append(ln)
        if ln.strip() == "[profile.ci]":
            out.append(line)
            inserted = True
    if not inserted:
        out += ["", "[profile.ci]", line]
    p = pathlib.Path(path)
    if not p.is_absolute():
        p = root / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
def cmd_filter(a, root):
    system = a.on
    reg = load_registry(root)
    cards = load_cards(root)
    entries = [e for e in reg.get("outer", []) if isinstance(e, dict)]
    if getattr(a, "not_due", False):
        if getattr(a, "merged", None):
            merged = {x for x in a.merged.split(",") if x}
        else:
            merged, err = history_state(root)
            if err:
                print(err, file=sys.stderr)
                return 1
        judged, excluded = _judged_now(root, reg, cards, system, merged, getattr(a, "runner_os", None))
        print(f"登记 {len(entries)} 条，这一遍判 {len(judged)} 条，排除 {len(excluded)} 条", file=sys.stderr)
        names = excluded
        if getattr(a, "not_due", False):
            names = [n for n in excluded if any(e.get("name") == n and judged_here(root, cards, e, system, getattr(a, "runner_os", None)) for e in entries)]
        if names:
            expr = " | ".join(f"test(/(^|::){re.escape(n)}$/)" for n in sorted(set(names)))
        elif getattr(a, "not_due", False):
            expr = "test(/(^|::)__none__$/)"
        else:
            expr = "none()"
        cfg_out = getattr(a, "config_out", None)
        cfg_block = getattr(a, "config_blocking_out", None)
        if cfg_out:
            write_nextest_config(root, cfg_out, expr)
        if cfg_block:
            block_expr = "not (" + " | ".join(f"test(/(^|::){re.escape(n)}$/)" for n in sorted(set(excluded))) + ")" if excluded else "all()"
            write_nextest_config(root, cfg_block, block_expr)
        print(expr)
        return 0
    names = []
    for e in entries:
        if system in judged_on(root, cards, e):
            names.append(e.get("name"))
    if names:
        print("(" + " | ".join(f"test(/(^|::){re.escape(n)}$/)" for n in names) + ")")
    else:
        print("none()")
    return 0
_BODY_CACHE = {}
def _body_present(root, name):
    """有没有写正文：`tests/`、`crates/`、`tools/` 里所有函数名只扫一遍。"""
    if str(root) not in _BODY_CACHE:
        files = [p for d in ("tests", "crates", "tools") for ext in ("*.rs", "*.py") for p in (root / d).rglob(ext)]
        _BODY_CACHE[str(root)] = {re.sub("^test_", "", n) for p in files if p.is_file()
                                  for n in re.findall(r"\b(?:fn|def)\s+(\w+)\s*[(<]", p.read_text(encoding="utf-8", errors="replace"))}
    return re.sub("^test_", "", name) in _BODY_CACHE[str(root)]
def _first_commit_sha(root):
    sha = os.environ.get("first_sha") or os.environ.get("FIRST_SHA")
    if sha:
        return sha.strip()
    for ref in ("origin/main", "main"):
        r = subprocess.run(["git", "merge-base", ref, "HEAD"], cwd=root,
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            rr = subprocess.run(["git", "rev-list", "--reverse", f"{r.stdout.strip()}..HEAD"],
                                cwd=root, capture_output=True, text=True)
            lines = rr.stdout.splitlines()
            if lines:
                return lines[0].strip()
    return ""
def _git_show_text(root, sha, rel):
    if not sha:
        return None
    r = subprocess.run(["git", "show", f"{sha}:{rel}"], cwd=root,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else None
def blocks_copy_errors(prop, task, real_cards):
    errs = []
    if set(prop) != set(task):
        errs.append("blocks.json keys differ")
    for k in prop:
        if k != "outer" and prop.get(k) != task.get(k):
            errs.append(f"blocks.json {k} differs")
    if len(prop.get("outer") or []) != len(task.get("outer") or []):
        errs.append("blocks.json outer count differs")
    for a, b in zip(prop.get("outer") or [], task.get("outer") or []):
        if {k: v for k, v in a.items() if k != "by"} != {k: v for k, v in b.items() if k != "by"}:
            errs.append(f"blocks.json entry differs: {a.get('name')}")
        ab, bb = list(a.get("by") or []), list(b.get("by") or [])
        if len(bb) < len(ab):
            errs.append(f"blocks.json by shorter: {a.get('name')}")
        if ab != [x for x in bb if x in set(ab)]:
            errs.append(f"blocks.json by order differs: {a.get('name')}")
        for x in bb:
            if x not in ab and x not in real_cards:
                errs.append(f"blocks.json unknown by card: {a.get('name')} {x}")
    return errs
def _proof_assertion_reason(out, root=None, first_sha=None):
    if not out or not out.strip():
        return "", "no test output"
    if re.search(r"(?m)^error\[E\d+\]|error: could not compile", out) and not re.search(r"(?m)^(?:test\s|FAIL:|ERROR:)", out):
        return "", "compile failure"
    mfail = re.search(r"(?m)^FAIL:\s+test_\S*.*$", out)
    if mfail:
        return mfail.group(0)[:2000], ""
    mpy = re.search(r"(?m)^FAILED\s+\S+::test_\S*\s+-\s*(?:AssertionError|assert |Failed:).*$", out)
    if mpy:
        return mpy.group(0)[:2000], ""
    if re.search(r"(?m)^(?:ERROR:|FAILED\s+\S+::)", out) and "panicked at" not in out:
        return "", "python error is not an assertion"
    ms = list(re.finditer(r"panicked at (.+):(\d+):(\d+):", out))
    if not ms:
        if "AssertionError" in out or "assertion failed" in out.lower():
            return out[:2000], ""
        return "", "no panic location"
    m = ms[-1]
    rel, line_no, col_no = m.group(1).replace("\\", "/"), int(m.group(2)), int(m.group(3))
    after = out[m.end():].splitlines()
    msg = ""
    if after and after[0].strip():
        msg = after[0].strip()
    elif len(after) > 1:
        msg = next((ln.strip() for ln in after[1:] if ln.strip()), "")
    if root is not None:
        if first_sha is None:
            first_sha = _first_commit_sha(root)
        src = _git_show_text(root, first_sha, rel)
        if src is None:
            return "", f"panic file not in repo at {rel}:{line_no}:{col_no}"
        lines = src.splitlines()
        if line_no < 1 or line_no > len(lines):
            return "", f"line out of range at {rel}:{line_no}:{col_no}"
        text = lines[line_no - 1]
        token_part = text[col_no - 1:] if col_no >= 1 else ""
        tm = re.match(r"[\s.]*([A-Za-z_]\w*)", token_part)
        token = tm.group(1) if tm else ""
        if token in ("assert", "assert_eq", "assert_ne", "debug_assert", "debug_assert_eq", "debug_assert_ne"):
            return (msg or f"panicked at {rel}:{line_no}:{col_no}")[:2000], ""
        if token in ("panic", "unreachable", "todo", "unimplemented"):
            return "", f"{token} at {rel}:{line_no}:{col_no}"
        if token in ("unwrap", "expect", "unwrap_err", "expect_err"):
            return "", f"{token} at {rel}:{line_no}:{col_no}"
    for pref in ("index out of bounds", "attempt to ", "already borrowed", "already mutably borrowed",
                 "called `Result::unwrap()`", "called `Option::unwrap()`", "called `Result::expect()`", "called `Option::expect()`"):
        if msg.startswith(pref):
            return "", f"{pref.strip()} at {rel}:{line_no}:{col_no}"
    if "assertion" in msg.lower():
        return (msg or f"panicked at {rel}:{line_no}:{col_no}")[:2000], ""
    return "", f"panic is not an assertion: {msg[:120]}"
_py_line_file = lambda text, pos: (re.search(r"(\S+\.py)::test_", text[pos:].split("\n", 1)[0]) or ["", ""])[1]
def _python_log_results(first_dir):
    """首轮日志里每条 Python 用例：[(passed / failed, 那一段原文, 不算断言红的理由)]。"""
    out, ok = {}, r"(?:\[[^\]]*\])?"
    for p in sorted([*first_dir.rglob("*.log"), *first_dir.rglob("*.txt")]) if first_dir.is_dir() else []:
        text = p.read_text(encoding="utf-8", errors="replace")
        add = lambda m, n, *x: out.setdefault(n, []).append((*x, _py_line_file(text, m.start())))
        for m in re.finditer(rf"(?m)^(?:test_?(\w+)\s*(?:\([^)]*\))?\s+\.\.\.\s+ok\b|PASSED\s+\S+::test_?(\w+){ok}|\S+::test_?(\w+){ok}\s+PASSED\b)", text):
            add(m, next(g for g in m.groups() if g), "passed", "", "")
        for m in re.finditer(rf"(?m)^(?:(?:SKIPPED|XFAIL|XPASS)\s+\S+::test_?(\w+){ok}|\S+::test_?(\w+){ok}\s+(?:SKIPPED|XFAIL|XPASS)\b|test_?(\w+)\s*\([^)]*\).*\.\.\. (?:skipped|expected failure|unexpected success)\b)", text):
            add(m, next(g for g in m.groups() if g), "skipped", "", "")
        for m in re.finditer(r"(?ms)^test_?(\w+) \([^)\n]*\)(.*?)(?=^test_?\w+ \(|^[=-]{20,}$|\Z)", text):  # 说明文字占第二行的、中间印过东西的
            if re.search(r"\bok\s*\Z", m[2]) and not re.search(r"\.\.\. (?:FAIL|ERROR|skipped)", m[2]) and m[1] not in out:
                add(m, m[1], "skipped" if _skip_line(m[2]) else "passed", "", "")
        for m in re.finditer(r"(?ms)^(FAIL|ERROR): test_?(\w+)(.*?)(?=^={20,}$|^-{20,}\nRan |\Z)", text):  # unittest 的一段
            real = m[1] == "FAIL" and "AssertionError" in m[3]
            add(m, m[2], "failed", m[0][:2000], "" if real else f"unittest {m[1]}: no AssertionError")
        for m in re.finditer(rf"(?m)^(FAILED|ERROR)\s+(\S+?)::test_?(\w+){ok}\s*-?\s*(.*)$", text):  # pytest 的一行
            real = m[1] == "FAILED" and m[4].startswith(("AssertionError", "assert ", "Failed:"))
            add(m, m[3], "failed", m[0][:2000], "" if real else f"pytest {m[1]} {m[4].strip()} at {m[2]}::{m[3]}")
    return out
def red_reason(root, e, res, tid, merged, cards, seam=""):
    """这次红算不算“该红的红”：(断言原文, 不算的理由)。占位的话先过 `stub_says`。"""
    out = res.get("output") or ""
    stubs = stub_cards(out, seam)
    if stubs and e is not None:
        bad = [line for wrong, line in stub_says(e, stubs, merged, cards) if wrong]
        return ("", bad[0]) if bad else (next((x for x in out.splitlines() if "not built yet" in x), out or f"stub {sorted(stubs)[0]}")[:2000], "")
    if tid in stubs:
        return out[:2000], ""
    if "_why" in res:
        return ("", res["_why"]) if res["_why"] else (out[:2000], "")
    return _proof_assertion_reason(out, root, _first_commit_sha(root))
def _pr_body(root):
    bf = os.environ.get("PR_BODY_FILE")
    if bf:
        p = pathlib.Path(bf)
        if not p.is_absolute():
            p = root / p
        try:
            return p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
    return os.environ.get("OA_PR_BODY", "")
def _trial_run_ok(root, name, body, run_spec="", card_runs=None):
    trials = {}
    for ln in body.splitlines():
        m = re.match(r"^\s*trial:\s*(\S+)\s+(\S+)\s*$", ln)
        if m:
            trials.setdefault(m.group(1), []).append(m.group(2))
    targets = []
    spec = run_spec or ""
    if "@" in spec:
        targets = [spec]
    elif spec:
        targets = [t for t in (card_runs or []) if t == spec or t.startswith(spec + "@")]
        if not targets:
            targets = [spec]
    if not targets:
        return False
    repo = os.environ.get("GITHUB_REPOSITORY") or "123oqwe/openagent"
    head = git_head(root) or ""
    def one_ok(target):
        urls = trials.get(target) or []
        if not urls:
            return False
        for url in urls:
            m = re.search(r"/actions/runs/(\d+)", url)
            if not m:
                continue
            run_id = int(m.group(1))
            try:
                r = subprocess.run(["gh", "api", f"repos/{repo}/actions/runs/{run_id}",
                                    "--jq", "[.name,.path,.conclusion,.head_sha] | @tsv"],
                                   capture_output=True, text=True, timeout=30)
            except Exception:
                continue
            if r.returncode != 0:
                continue
            parts = (r.stdout or "").strip().split("\t")
            if len(parts) < 4:
                parts = (r.stdout or "").strip().split()
            if len(parts) < 4:
                continue
            name_run, path_run, conclusion, sha = parts[0], parts[1], parts[2], parts[3]
            if conclusion != "success":
                continue
            if "trial" not in name_run.lower() and not path_run.endswith("trial.yml"):
                continue
            base, _, rest = target.partition("@")
            sys_t, _, flags = rest.partition("+")
            try:
                arts = subprocess.run(["gh", "api", f"repos/{repo}/actions/runs/{run_id}/artifacts"],
                                      capture_output=True, text=True, timeout=30)
                want_art = f"trial-{base}-{sys_t}-{sha}"
                try:
                    ad = json.loads(arts.stdout or "{}")
                    names = [a.get("name") for a in ad.get("artifacts", []) if isinstance(a, dict)]
                except ValueError:
                    names = (arts.stdout or "").split()
                if arts.returncode != 0 or want_art not in names:
                    continue
            except Exception:
                continue
            if sha != head:
                paths = [base if (pathlib.Path(root) / base).exists() else f"tools/trial/{base}",
                         "crates", "Cargo.toml", "Cargo.lock", "rust-toolchain.toml", ".github/workflows/trial.yml"]
                if subprocess.run(["git", "diff", "--quiet", sha, head, "--", *paths], cwd=root).returncode != 0:
                    continue
            try:
                logs = subprocess.run(["gh", "run", "view", str(run_id), "--repo", repo, "--log"],
                                      capture_output=True, text=True, timeout=120)
            except Exception:
                continue
            if logs.returncode == 0 and f"RESULT {name} ok" in (logs.stdout or "") and (not flags or re.search(rf"(?m)\buserns:\s*{re.escape(flags)}\s*$", logs.stdout or "")):
                return True
        return False
    return all(one_ok(t) for t in targets)
def cmd_single(a, root):
    ct = runpy.run_path(str(pathlib.Path(__file__).with_name("check_tdd.py")))
    ct_gout = ct["gout"]
    card = ct["find_card"](root, a.card)
    if not isinstance(card, dict):
        return 1
    base = a.base
    mb = ct_gout(root, "merge-base", base, "HEAD").strip()
    commits = ct_gout(root, "rev-list", "--reverse", f"{mb}..HEAD").split()
    def files_of(c):
        ps = ct_gout(root, "rev-list", "--parents", "-n1", c).split()
        if len(ps) > 2:
            aa = set(ct_gout(root, "diff", "--name-only", "--no-renames", ps[1], c).splitlines())
            bb = set(ct_gout(root, "diff", "--name-only", "--no-renames", ps[2], c).splitlines())
            return sorted(aa & bb)
        return ct_gout(root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r",
                       "--no-renames", c).splitlines()
    changes = [files_of(c) for c in commits]
    return 0 if ct["single_ok"](card, changes) else 1
def cmd_red_cmd(a, root):
    card = load_cards(root).get(a.card)
    print((card or {}).get("red_cmd") or "" if isinstance(card, dict) else "")
    return 0
def run_tests_now(root, names, system, python_only=False, paths=None):
    dyn = []
    rust_names = []
    for nm in names:
        py = python_test_for(root, nm, paths.get(nm) if isinstance(paths, dict) else paths)
        if py is not None:
            pres, why = run_python_test(root, py[0], py[1], py[2], system, name=nm)
            if pres is not None and not why:
                out = pres.get("output") or ""
                if out:
                    sys.stdout.write(out)
                    sys.stdout.flush()
                dyn.append(dict(pres, file=str(py[0])))
        elif not python_only and find_test_file(root, nm):
            rust_names.append(nm)
    if rust_names:
        expr = " | ".join(f"test(/(^|::){re.escape(n)}$/)" for n in rust_names)
        try:
            (root / "target/nextest/ci/junit.xml").unlink()
        except OSError:
            pass
        seam_dir = root / "target/outer/seam-mine"
        if seam_dir.is_dir():
            for sp in seam_dir.glob("*.log"):
                try:
                    sp.unlink()
                except OSError:
                    pass
        env = dict(os.environ)
        env["OA_SEAM_LOG"] = str(seam_dir)
        try:
            subprocess.run(["cargo", "nextest", "run", "--workspace", "--all-targets",
                            "--no-tests=fail", "--profile", "ci", "-E", expr],
                           cwd=root, env=env, timeout=1800)
        except Exception as e:
            return None, f"cargo nextest failed to start: {e}"
        jd, _ = load_results(root / "target/nextest/ci/junit.xml", root)
        if jd:
            for t in jd.get("tests") or []:
                if isinstance(t, dict):
                    dyn.append(t)
    return dyn, None
def _proof_lookup(first_tests, name, paths, root):
    cands = [t for t in first_tests
             if t.get("name") == name or (isinstance(t.get("name"), str) and t["name"].endswith("::" + name))]
    if not cands:
        return None, False
    if paths:
        bins = set()
        for p in paths:
            bins |= _binary_candidates(root, p)
        filt = [t for t in cands if not t.get("binary") or t.get("binary") in bins]
        if not filt:
            return None, False
        rank = {"passed": 1, "skipped": 2, "failed": 3}
        return max(filt, key=lambda t: rank.get(t.get("status"), 4)), False
    if len({(t.get("binary"), t.get("name")) for t in cands}) > 1:
        return None, True
    rank = {"passed": 1, "skipped": 2, "failed": 3}
    return max(cands, key=lambda t: rank.get(t.get("status"), 4)), False
def cmd_proof(a, root):
    cards = load_cards(root)
    card = cards.get(a.card)
    if not isinstance(card, dict):
        print(f"unknown card {a.card}")
        return 1
    trial = lambda name, c: _trial_run_ok(root, name, _pr_body(root), c.get("run") if isinstance(c.get("run"), str) else "",
                                          card.get("runs") if isinstance(card.get("runs"), list) else None)
    first_dir = None
    if getattr(a, "first", None):
        first_dir = pathlib.Path(a.first)
        if not first_dir.is_absolute():
            first_dir = root / first_dir
        expected_first = os.environ.get("first_sha") or os.environ.get("FIRST_SHA") or ""
        for jp in sorted(first_dir.rglob("*.json")) if first_dir.is_dir() else []:
            try:
                jd = json.loads(jp.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(jd, dict):
                continue
            cj, tj = jd.get("commit"), jd.get("tree")
            if not cj or not tj:
                continue
            tr = subprocess.run(["git", "rev-parse", f"{cj}^{{tree}}"], cwd=root, capture_output=True, text=True)
            if tr.returncode != 0 or tr.stdout.strip() != tj:
                print(f"first-round result {jp.name} metadata does not match its commit")
                return 1
            if expected_first:
                et = subprocess.run(["git", "rev-parse", f"{expected_first}^{{tree}}"], cwd=root, capture_output=True, text=True)
                if cj != expected_first or (et.returncode == 0 and tj != et.stdout.strip()):
                    print(f"first-round result {jp.name} is for another commit")
                    return 1
        fdata, _ = load_results(first_dir, root, validate_meta=False)
        first_tests = (fdata or {}).get("tests") or []
        head = git_head(root) or ""
        if not first_tests:
            print(f"no first-round run for {head[:7]}")
            return 1
    else:
        first_tests = []
        head = git_head(root) or ""
    breaks = {}
    if a.breaks:
        bp = pathlib.Path(a.breaks)
        if not bp.is_absolute():
            bp = root / bp
        try:
            breaks = json.loads(bp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            breaks = {}
    if a.breaks:
        if not isinstance(breaks, dict):
            print("breaks missing head")
            return 1
        if not (set(breaks) <= {"skip"} and "skip" in breaks):
            if not breaks.get("head"):
                print("breaks missing head")
                return 1
            if breaks.get("head") != git_head(root):
                print("breaks are for another head")
                return 1
            for rec in breaks.get("results") or []:
                if not isinstance(rec, dict):
                    continue
                if not rec.get("commit"):
                    print("break record missing commit")
                    return 1
                if rec.get("commit") != git_head(root):
                    print("break record is for another commit")
                    return 1
    red_after = set()
    break_cases = {}
    for rec in (breaks.get("results") or []) if isinstance(breaks, dict) else []:
        if isinstance(rec, dict) and rec.get("status") == "caught":
            fc = rec.get("failed_cases") or []
            if not fc and rec.get("failed_test"):
                fc = [rec.get("failed_test")]
            for c in fc:
                red_after.add(c)
                fm = rec.get("failed_messages") if isinstance(rec.get("failed_messages"), dict) else {}
                break_cases[c] = (rec.get("message") or fm.get(c) or str(rec.get("message") or ""), True)
    reg = load_registry(root)
    case_by_all = {}
    entry_by_name = {}
    merged = set()
    if card.get("kind") == "outer":
        merged, _err = history_state(root, main_only=True)
        first_sha = None
        if getattr(a, "first", None) or first_dir is not None:
            first_sha = _first_commit_sha(root)
        merged_first = history_at(root, first_sha) if first_sha else merged
        entries = [e for e in reg.get("outer") or [] if isinstance(e, dict) and e.get("card") == a.card]
        for e in entries:
            entry_by_name[e.get("name")] = e
            case_by_all[e.get("name")] = all(b in merged_first for b in (e.get("by") or []))
        merged = merged_first
    current_outer_tests = []
    if first_dir is None and card.get("kind") == "outer":
        names_run = [n for n, ok in case_by_all.items() if not ok]
        if names_run:
            current_outer_tests, run_err = run_tests_now(root, names_run, "linux", paths={n: case_files(card, n) for n in names_run})
            if run_err:
                print(run_err)
                return 1
    cases_out = {}
    for c in card.get("cases") or []:
        if not isinstance(c, dict) or not c.get("name"):
            continue
        name = c.get("name")
        where = c.get("where") if isinstance(c.get("where"), str) else ""
        if card.get("kind") not in ("outer",) and where.startswith("self:"):
            if name in break_cases:
                msg = break_cases[name][0]
                cases_out[name] = {"status": "failed", "assertion": msg or "assertion failed",
                                   "red_after_break": True}
            else:
                cases_out[name] = {"status": "failed", "assertion": "", "red_after_break": False}
                print(f"{a.card} {name}: needs a directed break")
            continue
        if where.startswith("run:") and not str(a.card).startswith("P15-G"):
            print(f"judged by {where[4:]}")
            continue
        if first_dir is None:
            e = entry_by_name.get(name)
            if card.get("kind") == "outer" and e is not None and not case_by_all.get(name):
                found = matched_result({"tests": current_outer_tests}, name, root, case_files(card, name))
                if found is None:
                    ent = {"status": "failed", "assertion": "", "red_after_break": False}
                elif found.get("status") == "passed":
                    ent = {"status": "passed", "assertion": "", "red_after_break": False}
                elif found.get("status") == "failed":
                    ass, why = red_reason(root, e, found, a.card, merged, cards,
                                          _read_seam_log(str(root / "target/outer/seam-mine"), name, found) or "")
                    if why:
                        print(f"{a.card} {name}: not an assertion: {why}")
                    ent = {"status": "failed", "assertion": ass, "red_after_break": False}
                else:
                    ent = {"status": "skipped", "assertion": "", "red_after_break": False}
                if c.get("run"): ent["run_ok"] = trial(name, c)
                cases_out[name] = ent
                continue
            red_ok = name in break_cases
            msg = break_cases[name][0] if red_ok else ""
            green_first = (c.get("expect") == "pass") or bool(case_by_all.get(name))
            if green_first:
                ent = {"status": "passed", "assertion": "", "red_after_break": red_ok}
            else:
                ent = {"status": "failed", "assertion": msg or ("assertion failed" if red_ok else ""),
                       "red_after_break": red_ok}
            if case_by_all.get(name):
                ent["by_all_merged"] = True
            if c.get("run"): ent["run_ok"] = trial(name, c)
            cases_out[name] = ent
            continue
        found, ambiguous = _proof_lookup(first_tests, name, case_files(card, name), root)
        reason = ""
        if ambiguous:
            status, assertion = "failed", ""
            reason = f"ambiguous: {name}"
            print(f"{a.card} {name}: ambiguous: {name}")
            found = None
            cases_out[name] = {"status": status, "assertion": "", "red_after_break": name in red_after}
            continue
        if found is None:
            log = _python_log_results(first_dir).get(name) or []
            if case_files(card, name): log = [e for e in log if not e[3] or e[3] in case_files(card, name)]
            if log:  # 同名的几种参数，有一种没过就看没过的；没过的里有不算断言红的，先看它
                st, txt, why, _src = min(log, key=lambda x: (x[0] != "skipped", x[0] == "passed", not x[2]))
                found = {"name": name, "status": st, "output": txt, "_why": why}
        if found is None:
            status, assertion = "failed", ""
            reason = "not in the first round"
            print(f"{a.card} {name}: not in the first round")
        elif found["status"] == "failed":
            status = "failed"
            assertion, reason = red_reason(root, entry_by_name.get(name), found, a.card, merged, cards)
        elif passed(found):
            status, assertion = "passed", ""
        else:
            status, assertion = "skipped", ""
        if status == "failed" and not assertion and reason:
            print(f"{a.card} {name}: not an assertion: {reason}")
        ent = {"status": status, "assertion": assertion,
               "red_after_break": name in red_after}
        if case_by_all.get(name):
            ent["by_all_merged"] = True
        if c.get("run"): ent["run_ok"] = trial(name, c)
        cases_out[name] = ent
    out_path = pathlib.Path(a.out)
    if not out_path.is_absolute():
        out_path = root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    data = {"commit": head, "cases": cases_out}
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0
def cmd_mine(a, root):
    reg = load_registry(root)
    cards = load_cards(root)
    merged = {x for x in (a.merged or "").split(",") if x} if getattr(a, "merged", None) else None
    if merged is None:
        merged, err = history_state(root)
        if err:
            print(err)
            return 1
    rp = a.results or str(root / "target/outer" / f"results-{a.on}.json")
    data, rerr = load_results(rp, root)
    if data is None and not a.results and not rerr:
        es = [e for e in reg.get("outer", []) if isinstance(e, dict) and isinstance(e.get("name"), str)
              and a.card in (e.get("card"), *(e.get("by") or [])) and judged_here(root, cards, e, a.on, a.runner_os)]
        dyn_tests, run_err = run_tests_now(root, [e["name"] for e in es], a.on, a.python_only, {e["name"]: case_files(cards.get(e.get("card")), e["name"]) for e in es})
        if run_err:
            print(run_err)
            return 1
        if dyn_tests:
            data = {"tests": dyn_tests}
    if data is None or rerr or (a.results and not all(data.get(k) for k in ("commit", "tree", "system"))):
        cd_red = (cards.get(a.card) or {}).get("red_cmd") if cards else None
        print(rerr or ("results file has no commit, tree or system" if data is not None else
                       f"no results yet: run {cd_red or 'cargo nextest run --profile ci ...'}"))
        return 1
    head_sha = git_head(root)
    if data.get("commit") and head_sha and data.get("commit") != head_sha:
        print(f"these results are for {str(data.get('commit'))[:7]}")
        return 1
    if data.get("tree") and data.get("tree") != git_tree(root):
        print("these results are for another tree")
        return 1
    if data.get("system") and data.get("system") != a.on:
        print(f"these results are for another system: {data.get('system')}")
        return 1
    errors, infos = [], []
    tid = a.card
    bc_mine = branch_card(root)
    own_unmerged = (bc_mine == tid)
    tests = {e.get("name"): matched_result(data, e.get("name"), root, case_files(cards.get(e.get("card")), e.get("name")))
             for e in reg.get("outer", []) if isinstance(e, dict) and isinstance(e.get("name"), str)} if data else {}
    for e in reg.get("outer", []):
        if not isinstance(e, dict) or tid not in (e.get("card"), *(e.get("by") or [])) \
                or not judged_here(root, cards, e, a.on, a.runner_os):
            continue
        name, by, own = e.get("name"), e.get("by") or [], e.get("card") == tid
        missing = [x for x in by if x not in merged]
        ran = tests.get(name) is not None
        res = result_now(root, tests, e, a.on, cards)
        if not ran and (res or {}).get("output"):
            sys.stdout.write(res["output"]); sys.stdout.flush()
        if res is None:
            if own and not _body_present(root, name):
                errors.append(f'{tid} is merged but there is no test named "{name}"' if tid in merged and not own_unmerged
                              else f'"{name}": the body is not written yet')
            elif missing:
                infos.append(f'"{name}" waits for {", ".join(missing)}')
            else:
                errors.append(f'"{name}" did not run')
            continue
        writing = own and (own_unmerged or tid not in merged)
        if passed(res):
            if missing:
                (errors if writing else infos).append(f'"{name}": green before its card {tid} is merged' if writing
                                                      else f'"{name}" waits for {", ".join(missing)}')
            continue
        if res.get("status") != "failed":
            errors.append(f'"{name}" did not run')
            continue
        stubs = stub_cards(res.get("output"), _read_seam_log(str(root / "target/outer/seam-mine"), name, res))
        said = stub_says(e, stubs, merged, cards)
        why = classify_result(dict(res, commit=data.get("commit")), name, data.get("commit"), head_sha, root=root, first_sha=git_head(root))
        if any(wrong for wrong, _ in said):
            errors.extend(line for wrong, line in said if wrong)
        elif writing and not stubs and why.get("state") != "red":
            errors.append(f'"{name}": {why.get("reason")}')
        elif missing:
            infos.append(f'"{name}" waits for {", ".join(missing)}')
        else:
            errors.append(f'"{name}" is red')
    if tid == "P15-X26":
        if tid not in merged:
            infos.append("P15-X26 is not merged yet")
        else:
            half = list((root / "docs" / "gates").glob("1-half-review-*.md"))
            if half:
                infos.append("already looked")
            elif str((cards.get(tid) or {}).get("stage")) != "1":
                infos.append("only batch 1 has a halfway look")
    for line in errors:
        print(line)
    for line in infos:
        print(line)
    return 1 if errors else 0
def cmd_scan(a, root):
    reg = load_registry(root)
    cards = load_cards(root)
    merged, err = history_state(root)
    if err:
        print(err, file=sys.stderr)
        return 1
    errors, stub_errors = scan_errors(root, reg, cards, merged)
    for line in errors:
        print(line)
    if stub_errors == 0:
        print("ok stubs_say_not_yet")
    return 1 if errors else 0
def _bridge_rows(root):
    p = pathlib.Path(root) / "docs/proposals/p15/check_how.py"
    if p.is_file():
        try:
            ch = runpy.run_path(str(p))
            return ch["bridge_jobs"]()
        except Exception:
            pass
    names = ["published", "unpublished", "resume_once", "callback", "receipt", "cost"]
    return [dict(suite="bridge", owner="P15-X45", providers=["P15-T37"],
                 first_due="3", selector=f"test_bridge_{n}", file="tests/scenarios/tests/outer_x45.rs",
                 systems=list(ALL_OS), groups=["real"], goal="g", negative="n", evidence_schema="job-v2")
            for n in names]
def cmd_report(a, root):
    reg = load_registry(root)
    cards = load_cards(root)
    merged, err = history_state(root)
    if err:
        print(err, file=sys.stderr)
        return 1
    if getattr(a, "merged", None):
        merged = {x for x in a.merged.split(",") if x}
    rp = a.results or str(root / "target/outer" / f"results-{a.on}.json")
    rp_path = pathlib.Path(rp)
    if not rp_path.is_absolute():
        rp_path = root / rp_path
    sys_data = {}
    exp_commit, exp_tree = (a.sha or git_head(root)), git_tree(root)
    files = sorted(rp_path.rglob("*.json")) if rp_path.is_dir() else ([rp_path] if rp_path.is_file() else [])
    gate_failed, bad_files = False, []
    for cp in files:
        try:
            d = json.loads(cp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            bad_files.append(cp.name); print(f"results file {cp.name} is unreadable"); continue
        if not isinstance(d, dict):
            bad_files.append(cp.name); print(f"results file {cp.name} is unreadable"); continue
        miss = next((k for k in ("system", "commit", "tree") if not d.get(k)), None)
        if miss:
            bad_files.append(cp.name); print(f"results file {cp.name} has no {miss}"); continue
        if d.get("commit") != exp_commit or d.get("tree") != exp_tree:
            bad_files.append(cp.name); print(f"results file {cp.name} is for another commit or tree"); continue
        gate_failed = gate_failed or bool(d.get("gate_failed"))
        if isinstance(d.get("tests"), list):
            sys_data.setdefault(d["system"], []).extend(d["tests"])
    sha = a.sha or git_head(root)
    repo = os.environ.get("GITHUB_REPOSITORY") or "123oqwe/openagent"
    ret, bridges = 0, _bridge_rows(root)
    for p in pieces_of(reg):
        pid, mine = p.get("id"), set(p.get("cards") or [])
        ci = [e for e in p["entries"] if entry_lane(e) == "ci" and judged_on(root, cards, e)]
        waiting = [e for e in ci if any(x not in merged for x in e.get("by") or [])]
        where = {e.get("name"): judged_on(root, cards, e) for e in ci if e not in waiting}
        files = {e.get("name"): case_files(cards.get(e.get("card")), e.get("name")) for e in ci}
        if not ci:
            files = {row.get("selector"): [row["file"]] for row in bridges if row.get("file")}
            where = {row.get("selector"): row.get("systems") or list(ALL_OS) for row in bridges
                     if STAGE_ORDER.get(str(row.get("first_due")), 0) == STAGE_ORDER.get(str(p.get("stage")), -1)
                     and mine & {row.get("owner"), *(row.get("providers") or [])}}
        required = list(where)
        total = len(required)
        if total == 0:
            continue
        no_res, resolved = set(), {}
        for n, systems in where.items():  # 该判的系统一个都不能少，少了就不算绿
            got = {s: matched_result({"tests": sys_data[s]}, n, root, files.get(n)) if s in sys_data else None for s in systems}
            no_res |= {s for s, x in got.items() if x is None}
            if got and all(passed(x) for x in got.values()):
                resolved[n] = {"status": "passed"}
        green = [n for n in required if (resolved.get(n) or {}).get("status") == "passed"]
        missing = [n for n in required if n not in green]
        wait_cards = sorted({b for e in waiting for b in e.get("by") or [] if b not in merged})
        state = "success" if not missing and not gate_failed and not bad_files else "pending"
        def fit(prefix, items, sep=", "):
            shown = []
            for nm in items:
                trial = prefix + sep.join(shown + [nm])
                if len(trial) <= 140:
                    shown.append(nm)
                else:
                    break
            out = prefix + sep.join(shown)
            rest = len(items) - len(shown)
            if rest:
                suffix = f" +{rest} more"
                if len(out) + len(suffix) > 140:
                    out = out[:140 - len(suffix)]
                out += suffix
            return out
        desc = f"{len(green)} of {total}"
        if wait_cards:
            desc += f", {len(waiting)} waits for {fit('', wait_cards)}"
        if missing:
            desc += "; not green: " + fit("", missing)
        if no_res:
            desc += "; no result from " + ", ".join(sorted(no_res))
        if gate_failed: desc += "; gate failed"
        if bad_files: desc += "; bad results: " + ", ".join(sorted(set(bad_files)))
        if len(desc) > 140:
            desc = desc[:139] + "…"
        args = ["gh", "api", "--method", "POST", f"repos/{repo}/statuses/{sha}",
                "-f", f"state={state}", "-f", f"context=block/{pid}", "-f", f"description={desc}"]
        if not a.dry_run:
            r = subprocess.run(args, capture_output=True, text=True)
            if r.returncode != 0:
                print(f"gh failed for block/{pid}: {(r.stderr or r.stdout).strip()}")
                ret = 1
        print(f"block/{pid} {state} {desc}")
    return ret
def main(argv=None):
    ap = argparse.ArgumentParser(description="外环检查核对")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    ap.add_argument("--merged", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("gate", "due", "filter", "mine", "scan", "report", "proof", "red-cmd", "single"):
        p = sub.add_parser(name)
        p.add_argument("--merged", default=argparse.SUPPRESS)
        if name in ("gate", "due", "filter", "mine", "report"):
            p.add_argument("--on", default="linux")
            p.add_argument("--runner-os", default=None)
        if name == "filter":
            p.add_argument("--not-due", action="store_true")
            p.add_argument("--config-out", default=None)
            p.add_argument("--config-blocking-out", default=None)
        if name in ("gate", "mine", "report"):
            p.add_argument("--results", default=None)
        if name == "gate":
            p.add_argument("--seam-log", default=None)
        if name == "mine":
            p.add_argument("card")
            p.add_argument("--python-only", action="store_true")
        if name == "proof":
            p.add_argument("--card", required=True)
            p.add_argument("--first", default=None)
            p.add_argument("--breaks", default=None)
            p.add_argument("--out", default="target/tdd/proof.json")
        if name == "red-cmd":
            p.add_argument("--card", required=True)
        if name == "single":
            p.add_argument("card")
            p.add_argument("--base", required=True)
        if name == "report":
            p.add_argument("--sha", default=None)
            p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    for out in (sys.stdout, sys.stderr):
        if hasattr(out, "reconfigure"):
            out.reconfigure(encoding="utf-8", errors="replace")
    root = pathlib.Path(a.root).resolve()
    reg = registry_path(root)
    if reg is not None and not isinstance(load_json(reg), dict):
        print(f"cannot read {reg.relative_to(root)}")
        return 1
    if a.cmd == "due":
        merged = {x for x in (a.merged or "").split(",") if x}
        if not merged:
            merged, err = history_state(root)
            if err:
                print(err, file=sys.stderr); return 1
        reg, cards = load_registry(root), load_cards(root)
        for e in reg.get("outer", []):
            if isinstance(e, dict) and outer_due(root, cards, e, a.on, merged, a.runner_os):
                print(e.get("name"))
        return 0
    if a.cmd == "gate":
        return cmd_gate(a, root)
    if a.cmd == "filter":
        return cmd_filter(a, root)
    if a.cmd == "mine":
        return cmd_mine(a, root)
    if a.cmd == "scan":
        return cmd_scan(a, root)
    if a.cmd == "report":
        return cmd_report(a, root)
    if a.cmd == "proof":
        return cmd_proof(a, root)
    if a.cmd == "red-cmd":
        return cmd_red_cmd(a, root)
    if a.cmd == "single":
        return cmd_single(a, root)
    return 2
if __name__ == "__main__":
    sys.exit(main())
