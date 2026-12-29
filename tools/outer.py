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
SKIP_LINE_RE = re.compile(r"(?m)^\s*skipped:\s*no\b")
FAKE_OK = re.compile(r"(^|::)(model|provider|world|clock|time|os_service|guard)(::|$)")
def load_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
def registry_path(root):
    for rel in ("docs/tasks/blocks.json", "docs/proposals/p15/blocks.json"):
        p = root / rel
        if p.is_file():
            return p
    return None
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
def history_state(root, main_only=False):
    """返回 (merged_ids, error)。只认第一父链上真正编进去的卡；浅历史拒绝。"""
    rc, count, _ = git(root, "rev-list", "--count", "HEAD")
    n = int(count) if count.isdigit() else 0
    rc_sh, shallow, _ = git(root, "rev-parse", "--is-shallow-repository")
    if n == 0:
        return set(), "git history is cut off; set fetch-depth: 0"
    if shallow.strip() == "true":
        return set(), "git history is cut off; set fetch-depth: 0"
    if n == 1 and load_registry(root).get("outer") and not branch_card(root):
        return set(), "git history is cut off; set fetch-depth: 0"
    _, parents, _ = git(root, "rev-list", "--parents", "-n", "1", "HEAD")
    parts = parents.split()
    base = parts[1] if len(parts) > 2 else "HEAD"
    rc, log, _ = git(root, "log", "--first-parent", "--format=%s", base)
    merged = set()
    def collect(log_text):
        for line in log_text.splitlines():
            m = TITLE_RE.match(line)
            if m:
                merged.add(m.group(1))
    has_origin = git(root, "rev-parse", "--verify", "origin/main")[0] == 0
    if rc == 0 and not (main_only and has_origin):
        collect(log)
    rc_mb, mb_sha, _ = git(root, "merge-base", "HEAD", "origin/main")
    if rc_mb == 0 and mb_sha.strip():
        rc2, log2, _ = git(root, "log", "--first-parent", "--format=%s", mb_sha.strip())
        if rc2 == 0:
            collect(log2)
    else:
        rc_rem, remotes, _ = git(root, "remote")
        if rc_rem == 0 and "origin" in remotes.split():
            return set(), "取不到 origin/main"
    bc = branch_card(root)
    if bc:
        merged.add(bc)
    return merged, None
def history_at(root, sha):
    merged = set()
    has_origin = git(root, "rev-parse", "--verify", "origin/main")[0] == 0
    ref = sha
    rc_mb, mb, _ = git(root, "merge-base", sha, "origin/main")
    if rc_mb == 0 and mb.strip():
        ref = mb.strip()
    rc, out, _ = git(root, "log", "--first-parent", "--format=%s", ref)
    if rc == 0:
        for line in out.splitlines():
            m = TITLE_RE.match(line)
            if m:
                merged.add(m.group(1))
    if not has_origin:
        rc2, out2, _ = git(root, "log", "--first-parent", "--format=%s", sha)
        if rc2 == 0:
            for line in out2.splitlines():
                m = TITLE_RE.match(line)
                if m:
                    merged.add(m.group(1))
    return merged
def entry_lane(e):
    if e.get("level") == "eval":
        return "eval"
    on = e.get("on") or []
    if on == ["hand"] or "hand" in on:
        return "hand"
    if on == ["nightly"] or "nightly" in on:
        return "nightly"
    if on:
        return "ci"
    return "ci"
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
    py = python_test_for(root, e.get("name"))
    if py is not None and python_is_browser(py[0]):
        return ["linux"]  # 浏览器那几条只在 Linux 上跑
    return entry_systems(e, cards)
def run_by(card, name):
    """用例写着 `where: run:…` 的，由那条命令判；外环卡自己的不算。"""
    for c in (card.get("cases") or []) if card.get("kind") != "outer" else []:
        if isinstance(c, dict) and c.get("name") == name and str(c.get("where") or "").startswith("run:"):
            return c["where"][4:]
    return ""
def judged_here(root, cards, e, system, runner_os=None):
    on = judged_on(root, cards, e)
    if system == "nightly" and entry_lane(e) == "ci":
        return bool(on) and (not runner_os or runner_os in on)
    return system in on
def outer_due(root, cards, e, system, merged, runner_os=None):
    """到期了没有：在这儿判，而且 `by` 里的都合了。"""
    return judged_here(root, cards, e, system, runner_os) and all(x in merged for x in e.get("by") or [])
def passed(res):
    return isinstance(res, dict) and res.get("status") == "passed" and not SKIP_LINE_RE.search(res.get("output") or "")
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
def result_now(root, tests, e, system):
    """这条的结果：先看收来的，没有又是 Python 写的就当场跑一遍。"""
    name = e.get("name")
    py = python_test_for(root, name) if tests.get(name) is None else None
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
def classify_result(res, name, commit=None, expected_commit=None):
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
        if SKIP_LINE_RE.search(output):
            return {"state": "blocked", "reason": "test printed skipped"}
        assertion = res.get("assertion")
        if assertion is True:
            return {"state": "red", "reason": "assertion failed"}
        if assertion is False:
            return {"state": "blocked", "reason": "compile failure or no assertion failure"}
        if re.search(r"not built yet:\s*P15-", output):
            return {"state": "red", "reason": "stub"}
        got, why = _proof_assertion_reason(output, None, None)
        if got:
            return {"state": "red", "reason": "assertion failed"}
        return {"state": "blocked", "reason": why or "no assertion failure recorded"}
    if status == "passed":
        if SKIP_LINE_RE.search(output):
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
def load_results(path, root):
    p = pathlib.Path(path)
    if not p.is_absolute():
        p = root / p
    if p.is_dir():
        merged = []
        for cp in sorted(list(p.rglob("*.xml")) + list(p.rglob("*.json"))):
            if cp.suffix == ".json":
                try:
                    rawd = json.loads(cp.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    return None, f"unreadable results file: {cp.name}"
                if isinstance(rawd, dict):
                    miss = next((k for k in ("commit", "tree", "system") if not rawd.get(k)), None)
                    if miss:
                        return None, f"results file {cp.name} has no {miss}"
            d, err = load_results(cp, root)
            if d:
                merged.extend(d.get("tests") or [])
        return ({"tests": merged}, None) if merged else (None, None)
    if not p.is_file():
        return None, None
    if p.suffix == ".xml":
        try:
            tests = []
            for tc in ET.parse(p).getroot().iter("testcase"):
                cls = tc.get("classname", "")
                name = tc.get("name", "")
                short = name.split("::")[-1] if "::" in name else name
                full = name
                ok = True
                skipped_tc = False
                out = ""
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
                entry = {"name": full, "binary": cls, "status": "skipped" if skipped_tc else ("passed" if ok else "failed"), "output": out}
                tests.append(entry)
            return {"tests": tests}, None
        except Exception as exc:
            return None, f"unreadable results file: {p}"
    data = load_json(p)
    if not isinstance(data, dict):
        return None, f"unreadable results file: {p}"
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
        if parts and parts[0] == "tests" and len(parts) >= 2:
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
def _read_seam_log(seam_dir, name):
    if not seam_dir:
        return None
    d = pathlib.Path(seam_dir)
    if not d.is_dir():
        return None
    files = []
    for p in sorted(d.glob("*.log")):
        tail = p.stem.split("__", 1)[1] if "__" in p.stem else p.stem
        last = tail.rsplit(".", 1)[-1]
        if p.stem == name or tail == name or tail.replace(".", "::") == name or last == name or tail.replace(".", "::").endswith("::" + name):
            files.append(p)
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
                    out.append("")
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
                out.append('""')
            i = j + 1
            continue
        if c == "'" and i + 2 < n:
            j = i + 1
            if text[j] == "\\":
                j += 2
            else:
                j += 1
            if j < n and text[j] == "'":
                out.append("''" if not keep_strings else text[i:j + 1])
                i = j + 1
                continue
        out.append(c)
        i += 1
    s = "".join(out)
    if drop_cfg_test:
        res = []
        pos = 0
        while True:
            m = re.search(r"#\[cfg\(test\)\]", s[pos:])
            if not m:
                res.append(s[pos:])
                break
            start = pos + m.start()
            res.append(s[pos:start])
            k = pos + m.end()
            brace = s.find("{", k)
            if brace < 0:
                pos = k
                continue
            depth = 0
            j = brace
            while j < len(s):
                if s[j] == "{":
                    depth += 1
                elif s[j] == "}":
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                j += 1
            pos = j
        s = "".join(res)
    return s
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
def _func_calls_and_marked(root):
    texts = source_texts(root)
    calls = []       # (caller rel, target symbol)
    for rel, text in texts:
        code = _strip_code(text, keep_strings=False)
        imports = {}
        for mm in re.finditer(r"\buse\s+([^;]+);", code):
            txt = mm.group(1).strip()
            if "{" in txt:
                pre, rest = txt.split("{", 1)
                mod = [x for x in pre.split("::") if x][-1] if pre.strip() else ""
                for item in rest.rsplit("}", 1)[0].split(","):
                    bits = item.strip().split(" as ")
                    if bits[0].strip().isidentifier():
                        imports[bits[-1].strip()] = mod or bits[0].strip()
            else:
                parts = [x.strip() for x in txt.split("::")]
                if len(parts) >= 2 and parts[-1].isidentifier() and parts[-1] != "*":
                    imports[parts[-1]] = parts[-2]
        for mm in re.finditer(r"\buse\s+([\w:]+)::(\w+)\s+as\s+(\w+);", code):
            imports[mm.group(3)] = mm.group(2)
        for lineno, line in enumerate(code.splitlines(), 1):
            for m in re.finditer(r"\b([a-z_][A-Za-z0-9_]*)\s*\(", line):
                if m.group(1) in imports and (m.start() == 0 or line[m.start()-1] != ":"):
                    calls.append((rel, f"{imports[m.group(1)]}::{m.group(1)}", lineno))
            for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)::([a-z_][A-Za-z0-9_]*)\s*\(", line):
                mod, fn = m.group(1), m.group(2)
                prefix = line[:m.start()]
                if re.search(r"\b(std|core|alloc|tokio|serde|serde_json)::$", prefix):
                    continue
                if mod in ("std", "core", "alloc", "tokio", "serde", "serde_json", "self", "super", "crate"):
                    continue
                calls.append((rel, f"{mod}::{fn}", lineno))
    return calls
def _caller_short(caller_rel):
    parts = caller_rel.split("/")
    if "src" in parts:
        tail = parts[parts.index("src") + 1:]
    else:
        tail = parts
    if tail and tail[0] == "db":
        return "runner/db"
    if len(tail) >= 2:
        stem = tail[-1].rsplit(".", 1)[0]
        if len(tail) == 2:
            return f"{tail[0]}/{stem}"
        return f"{tail[0]}/{stem}"
    if tail:
        return tail[0].rsplit(".", 1)[0]
    return caller_rel
def _seam_decls(texts):
    seams = {}
    for rel, text in texts:
        code = _strip_code(text, keep_strings=True)
        for m in re.finditer(r'\bseam!\s*\(\s*([A-Za-z_]\w*)\s*:\s*(?:"([^"]+)"|(?:async\s+)?fn)', code):
            seams[m.group(1)] = m.group(2) or m.group(1)
    return seams
def _collect_markers_from_texts(texts, seams=None):
    if seams is None:
        seams = _seam_decls(texts)
    out = []
    for rel, text in texts:
        code = _strip_code(text, keep_strings=True)
        fns = [(m.start(), m.group(1)) for m in re.finditer(r'\bfn\s+([A-Za-z_]\w*)\s*[<(]', code)]
        def enclosing(pos):
            prev = [fn for p, fn in fns if p < pos]
            return prev[-1] if prev else ""
        pp = pathlib.PurePosixPath(rel)
        stem = pp.stem
        parent = pp.parent.name
        parts = rel.split("/")
        crate = parts[1] if rel.startswith("crates/") and len(parts) > 1 else ""
        crate_short = crate.split("-")[-1] if crate else ""
        moddirs = set()
        if "src" in parts:
            i = parts.index("src")
            moddirs.update(parts[i + 1:-1])
        moddirs.add(stem)
        if stem == "mod":
            moddirs.add(parent)
        moddirs.add(parent)
        moddirs.discard("")
        moddirs.discard("src")
        if crate_short:
            moddirs.add(crate_short)
        modname = parent if stem == "mod" else stem
        def rec(log, fn, pos, qualify=False, asyn=False):
            if not fn and "::" in log:
                fn = log.split("::")[-1]
            if qualify and "::" not in log and modname:
                log = f"{modname}::{log}"
            out.append({"log": log, "file": rel, "fn": fn, "mods": set(moddirs), "crate": crate, "async": asyn})
        for m in re.finditer(r'\bmark!\s*\(\s*"([^"]+)"', code):
            rec(m.group(1), enclosing(m.start()), m.start(), qualify=True)
        for m in re.finditer(r'\bhit!\s*\(\s*"([^"]+)"', code):
            raw = m.group(1)
            if "::" not in raw and crate_short:
                rec(f"{crate_short}::{raw}", enclosing(m.start()), m.start(), qualify=False)
            else:
                rec(raw, enclosing(m.start()), m.start(), qualify=True)
        for m in re.finditer(r'\bvia!\s*\(\s*([A-Za-z_]\w*)', code):
            ident = m.group(1)
            rec(seams.get(ident, ident), enclosing(m.start()), m.start())
        for m in re.finditer(r'\bvia_async!\s*\(\s*([A-Za-z_]\w*)', code):
            ident = m.group(1)
            rec(seams.get(ident, ident), enclosing(m.start()), m.start(), asyn=True)
    return out
def _uses_target(caller_text, caller_rel, marker):
    caller_crate = caller_rel.split("/")[1] if caller_rel.startswith("crates/") else ""
    if caller_crate and caller_crate == marker.get("crate"):
        return True
    crate_norm = marker.get("crate", "").replace("-", "_")
    if crate_norm and re.search(rf"\b{re.escape(crate_norm)}\s*::", caller_text):
        return True
    uses = re.findall(r'\buse\s+([^;]+);', caller_text)
    if not uses:
        return False
    for u in uses:
        if crate_norm and crate_norm in u:
            return True
        for mod in marker.get("mods") or []:
            if re.search(rf"\b{re.escape(mod)}\b", u):
                return True
    return False
def _call_matches_marker(mod, fn, caller_rel, caller_text, marker):
    if fn != marker.get("fn"):
        return False
    if mod not in (marker.get("mods") or set()):
        return False
    return _uses_target(caller_text, caller_rel, marker)
def _marker_called(marker, texts, calls, text_by_rel):
    for caller_rel, target, _ln in calls:
        if "::" not in target:
            continue
        mod, fn = target.split("::", 1)
        if _call_matches_marker(mod, fn, caller_rel, text_by_rel.get(caller_rel, ""), marker):
            return True
    fn = marker.get("fn", "")
    for rel, text in texts:
        code = _strip_code(text, keep_strings=False)
        if not fn:
            continue
        if marker.get("log", "").split("::")[0][:1].isupper():
            if re.search(rf"\.{re.escape(fn)}\s*\(", code):
                return True
        for mod in marker.get("mods") or []:
            if re.search(rf"\b{re.escape(mod)}::{re.escape(fn)}\b", code):
                if _uses_target(text, rel, marker):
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
    current_by_file_fn = {}
    for mk in current_markers:
        current_by_file_fn.setdefault((mk["file"], mk["fn"]), []).append(mk)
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
            if not current_by_file_fn.get((rel, fn)):
                errs.append(f'跨块的函数记号没了: {mk.get("log")} ({rel}::{fn})')
    return list(dict.fromkeys(errs))
def compute_cross(root, reg, cards, merged):
    """返回 (uncovered_edges, ambiguous_calls, ambiguous_areas, nobody, marked)."""
    texts = source_texts(root)
    text_by_rel = dict(texts)
    markers = _collect_markers_from_texts(texts)
    calls = _func_calls_and_marked(root)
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
    ambiguous_calls = []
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
    nobody = []
    for mk in markers:
        if not _marker_called(mk, texts, calls, text_by_rel):
            if mk["log"] not in nobody:
                nobody.append(mk["log"])
    return uncovered, ambiguous_calls, ambiguous_areas, nobody, marked
def scan_errors(root, reg, cards, merged):
    errors = []
    stub_errors = 0
    for rel, p in src_files(root):
        text = p.read_text(encoding="utf-8", errors="replace")
        code_all = _strip_code(text, keep_strings=True)
        code_expr = _strip_code(text, keep_strings=False)
        for lineno, line in enumerate(code_all.splitlines(), 1):
            for m in re.finditer(r'stub!\s*\(\s*"([^"]+)"', line):
                cid = m.group(1)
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
            if lines in (["exit 0"], [":", "exit 0"], [":"]):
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
                        idx.setdefault(nm, (p, cls, n.name))
            visit(tree, None)
    _PY_TEST_CACHE[key] = idx
    return idx
def stub_cards(*texts):
    out = set()
    for t in texts:
        if t:
            out.update(m.group(1) for m in re.finditer(r"(?:not built yet:\s*|\bstub\s+)(P15-[A-Z]\d\d)", t))
    return out
def python_test_for(root, name):
    """Find a Python test function in tests/, crates/, tools/tests/ using ast."""
    if not name:
        return None
    return _python_test_index(root).get(name)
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
    skipped = (bool(SKIP_LINE_RE.search(out)) or bool(re.search(r"skipped=[1-9]\d*", out))
               or bool(re.search(r"\b[1-9]\d*\s+skipped\b", out)))
    ok = r.returncode == 0 and not no_tests and not skipped
    return {"name": name or func, "status": "passed" if ok else "failed", "output": out}, None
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
