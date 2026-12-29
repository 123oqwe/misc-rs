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
def history_state(root):
    """返回 (merged_ids, error)。只认第一父链上真正编进去的卡；浅历史拒绝。"""
    rc, count, _ = git(root, "rev-list", "--count", "HEAD")
    n = int(count) if count.isdigit() else 0
    rc_sh, shallow, _ = git(root, "rev-parse", "--is-shallow-repository")
    if n == 0:
        return set(), "git history is cut off; set fetch-depth: 0"
    if shallow.strip() == "true":
        return set(), "git history is cut off; set fetch-depth: 0"
    # 只有一个提交且有外环要判，不把它当成“一条都没到期”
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
    if rc == 0:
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
def outer_due(root, cards, e, system, merged, runner_os=None):
    """One shared rule for whether an outer check is due in this run."""
    lane = entry_lane(e)
    by_done = all(b in merged for b in e.get("by") or [])
    if lane == "ci":
        systems = entry_systems(e, cards)
        if system == "nightly":
            if runner_os and runner_os not in systems:
                return False
        elif system not in systems:
            return False
        if not by_done:
            return False
        py = python_test_for(root, e.get("name"))
        if py is not None and python_is_browser(py[0]) and system not in ("linux", "nightly"):
            return False
        return True
    if lane == "nightly":
        return system == "nightly" and by_done
    if lane == "hand":
        return system == "hand" and by_done
    return False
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
def _read_seam_log(seam_dir, name):
    if not seam_dir:
        return None
    d = pathlib.Path(seam_dir)
    if not d.is_dir():
        return None
    candidates = [d / f"{name}.log"]
    norm = name.replace("::", ".").replace("/", ".")
    candidates.append(d / f"{norm}.log")
    for p in candidates:
        if p.is_file():
            return p.read_text(encoding="utf-8", errors="replace")
    for p in sorted(d.glob("*.log")):
        if p.stem == name or ("__" in p.stem and p.stem.split("__", 1)[1] == name) or p.stem.replace(".", "::") == name:
            try:
                return p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
    return None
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
            # 字符字面量；不误吞生命周期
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
        # 去掉 #[cfg(test)] 后紧跟的 mod/块，粗略配对花括号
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
    marked = {}      # symbol -> defining rel
    for rel, text in texts:
        code = _strip_code(text, keep_strings=True)
        stem = pathlib.PurePosixPath(rel).stem
        parent = pathlib.PurePosixPath(rel).parent.name
        modname = parent if stem == "mod" else stem
        for m in re.finditer(r'\b(?:mark|hit)!\s*\(\s*"([^"]+)"', code):
            raw = m.group(1)
            sym = raw if "::" in raw else f"{modname}::{raw}"
            marked.setdefault(sym, rel)
            if raw != sym:
                marked.setdefault(raw, rel)
        for m in re.finditer(r'\bvia!\s*\(\s*([A-Za-z_]\w*)', code):
            before = code[:m.start()]
            fm = list(re.finditer(r"\bfn\s+([A-Za-z_]\w*)\s*\(", before))
            fn = fm[-1].group(1) if fm else ""
            if fn:
                marked.setdefault(f"{modname}::{fn}", rel)
    calls = []       # (caller rel, target symbol)
    for rel, text in texts:
        code = _strip_code(text, keep_strings=False)
        for lineno, line in enumerate(code.splitlines(), 1):
            for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)::([a-z_][A-Za-z0-9_]*)\s*\(", line):
                mod, fn = m.group(1), m.group(2)
                prefix = line[:m.start()]
                if re.search(r"\b(std|core|alloc|tokio|serde|serde_json)::$", prefix):
                    continue
                if mod in ("std", "core", "alloc", "tokio", "serde", "serde_json", "self", "super", "crate"):
                    continue
                calls.append((rel, f"{mod}::{fn}", lineno))
    return marked, calls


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
    uses = re.findall(r'\buse\s+([^;]+);', caller_text)
    if not uses:
        return False
    crate_norm = marker.get("crate", "").replace("-", "_")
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
    # unqualified call / method call / table reference counts where module matches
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
    _, calls = _func_calls_and_marked(root)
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
            disp = f"{_caller_short(caller_rel)} -> {target}"
            if disp not in ambiguous_calls:
                ambiguous_calls.append(disp)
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
    # stubs / empty fn
    for rel, p in src_files(root):
        text = p.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            raw = line.split("//", 1)[0]
            for m in re.finditer(r'stub!\s*\(\s*"([^"]+)"', raw):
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
        for m in re.finditer(r"\bfn\s+[A-Za-z_][A-Za-z0-9_]*\s*(?:<[^{}]*?>)?\s*\([^)]*\)[^{]*\{([^{}]*)\}", text, re.S):
            body = m.group(1).strip()
            if re.fullmatch(r"todo!\s*\([^)]*\)\s*;?", body):
                ln = text[:m.start()].count("\n") + 1
                errors.append(f"{rel}:{ln}: empty function uses todo!()")
                stub_errors += 1
            elif re.fullmatch(r"panic!\s*\(.*\)\s*;?", body, re.S):
                ln = text[:m.start()].count("\n") + 1
                errors.append(f"{rel}:{ln}: empty function panics instead of saying not built yet")
                stub_errors += 1
    # empty shell scripts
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
    # SQL writes on somebody else's table
    tables = reg.get("tables") or {}
    for rel, p in src_files(root):
        if "/src/" not in rel:
            continue
        if rel in SQL_EXCEPTIONS:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        code = _strip_code(text, keep_strings=True)
        for m in SQL_RE.finditer(code):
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

def run_python_test(root, path, cls, func, system, name=None):
    if python_is_browser(path) and system != "linux":
        return None, "judged on linux"
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    use_pytest = ("unittest" not in text) and (cls is None)
    if use_pytest:
        cmd = [sys.executable, "-I", "-m", "pytest", "-v", f"{path}::{func}"]
    else:
        cmd = [sys.executable, "-I", str(path), "-v"]
        if cls:
            cmd.append(f"{cls}.{func}")
    try:
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=300,
                           encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"name": name or func, "status": "failed", "output": f"python test failed: {e}"}, None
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

def gate_outcome(root, system, results_path, seam_dir, merged, runner_os=None):
    reg = load_registry(root)
    cards = load_cards(root)
    entries = [e for e in reg.get("outer", []) if isinstance(e, dict)]
    errors, infos, early = [], [], []
    scan_errs, _ = scan_errors(root, reg, cards, merged)
    errors.extend(scan_errs)
    green_entries = []
    waiting_by_piece = {}
    pieces = reg.get("pieces") or []
    piece_order = [p.get("id") for p in pieces if isinstance(p, dict) and p.get("id")]
    status = {"green": {}, "total": {}, "waits": {}}

    data = None
    if results_path:
        data, err = load_results(results_path, root)
        if err:
            errors.append(err)
        if data:
            expect_commit = git_head(root)
            if data.get("commit") and expect_commit and data.get("commit") != expect_commit:
                errors.append(f"these results are for {str(data.get('commit'))[:7]}")
            expect_tree = git_tree(root)
            if data.get("tree") and expect_tree and data.get("tree") != expect_tree:
                errors.append("results are from a different tree")
            if data.get("system") and data.get("system") not in (system, None) and system not in ("nightly", "hand"):
                if data.get("system") != system:
                    errors.append(f"results are for another system: {data.get('system')}")
    def _entry_paths(e):
        card = cards.get(e.get("card"))
        if not isinstance(card, dict):
            return None
        name = e.get("name")
        paths = []
        for c in card.get("cases") or []:
            if isinstance(c, dict) and c.get("name") == name:
                w = c.get("where")
                if isinstance(w, str) and w.startswith("test:"):
                    paths.append(w[5:].split("::")[0])
        paths.extend(p for p in card.get("tests") or [] if isinstance(p, str))
        return paths or None
    tests = {e.get("name"): matched_result(data, e.get("name"), root, paths=_entry_paths(e))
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
                lane_chk = entry_lane(e)
                if lane_chk != "ci":
                    errors.append(f'"{name}": change its by in a plan PR')
                elif system not in entry_systems(e, cards):
                    pass
                else:
                    chk = tests.get(name)
                    out_chk = (chk or {}).get("output") or ""
                    seam_chk = _read_seam_log(seam_dir, name) or ""
                    ok_added = (chk or {}).get("status") == "failed" and all(
                        z in stub_cards(out_chk, seam_chk) for z in extra)
                    if not ok_added:
                        for z in extra:
                            errors.append(f"no stub {z} in this run")
        pid = piece_id(e)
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
        card_obj = cards.get(e.get("card"))
        if isinstance(card_obj, dict):
            run_case = next((cc for cc in card_obj.get("cases") or []
                             if isinstance(cc, dict) and cc.get("name") == name
                             and isinstance(cc.get("where"), str) and cc["where"].startswith("run:")
                             and card_obj.get("kind") != "outer"), None)
            if run_case is not None:
                infos.append(f"judged by {run_case['where'][4:]}")
                continue
        if e.get("late") and e.get("card") not in merged:
            if not _body_present(root, name):
                infos.append(f'"{name}" comes with {e.get("card")}')
                continue
        if e.get("card") in merged and tests.get(name) is None and not _body_present(root, name) and not python_test_for(root, name):
            errors.append(f'{e.get("card")} is merged but there is no test named "{name}"')
            continue
        systems = entry_systems(e, cards)
        if lane == "ci":
            if system == "nightly":
                if runner_os and runner_os not in systems:
                    if not missing:
                        infos.append(f'"{name}" judged on {", ".join(systems)}')
                    continue
            elif system not in systems:
                if not missing:
                    infos.append(f'"{name}" judged on {", ".join(systems)}')
                continue
            if missing:
                waiting_by_piece.setdefault(pid, []).append((name, missing))
                continue
        elif lane in ("nightly", "hand"):
            if system != lane:
                continue
            if missing:
                waiting_by_piece.setdefault(pid, []).append((name, missing))
                continue
        # due now
        res = tests.get(name)
        if res is None:
            py = python_test_for(root, name)
            if py is not None:
                path, cls, func = py
                pres, why = run_python_test(root, path, cls, func, system, name=name)
                if why:
                    infos.append(f'"{name}" {why}')
                    continue
                res = pres
                tests[name] = res
            else:
                if data is None:
                    errors.append(f'no results yet: "{name}" did not run')
                else:
                    errors.append(f'no test named "{name}"')
                continue
        run_commit = data.get("commit") if isinstance(data, dict) else None
        cr = classify_result(dict(res, commit=run_commit), name, run_commit, git_head(root))
        if res.get("status") == "passed" and not SKIP_LINE_RE.search(res.get("output") or ""):
            status["green"][pid] = status["green"].get(pid, 0) + 1
            green_entries.append((e, res))
            continue
        if res.get("status") == "failed":
            output = res.get("output") or ""
            seam_text = _read_seam_log(seam_dir, name) or ""
            stubs = stub_cards(output, seam_text)
            handled = False
            if not stubs and cr.get("state") != "red":
                hard_bad = (res.get("assertion") is False or bool(SKIP_LINE_RE.search(output))
                            or bool(re.search(r"error\[E\d+\]|could not compile|Compilation failed|panicked at", output)))
                if hard_bad:
                    errors.append(f'"{name}": {cr.get("reason")}')
                    continue
            for stub in sorted(stubs):
                if stub == e.get("card"):
                    errors.append(f'"{name}": the body is not written yet ({stub})')
                    handled = True
                elif stub in merged:
                    errors.append(f'"{name}": {stub} is merged but its stub is still there')
                    handled = True
                elif stub not in by:
                    stage = (cards.get(stub) or {}).get("stage")
                    estage = str(e.get("stage"))
                    if stage in STAGE_ORDER and estage in STAGE_ORDER and STAGE_ORDER[stage] > STAGE_ORDER[estage]:
                        errors.append(f'"{name}": {stub} is in batch {stage}')
                    else:
                        errors.append(f'{name} needs {stub} too: add it to its "by" in this PR')
                    handled = True
                else:
                    infos.append(f'"{name}" waits for {stub}')
                    handled = True
            if handled:
                continue
            cur = branch_card(root)
            if cur and cur in by:
                errors.append(f'{cur} was to turn "{name}" green; it is still red')
            else:
                errors.append(f'"{name}" is red again in block {e.get("block")} ({pid})')
            continue
        # not passed: missing/ignored/skip output
        if res.get("status") in ("ignored", "skipped") or SKIP_LINE_RE.search(res.get("output") or ""):
            errors.append(f'"{name}" did not run (skipped)')
        else:
            errors.append(f'"{name}" did not run')
    # early green detection on waiting entries with passed results
    for e in entries:
        if not isinstance(e, dict) or entry_lane(e) != "ci":
            continue
        name = e.get("name")
        by = e.get("by") or []
        missing = [b for b in by if b not in merged]
        if not missing or system not in entry_systems(e, cards):
            continue
        res = tests.get(name)
        if res and res.get("status") == "passed" and not SKIP_LINE_RE.search(res.get("output") or ""):
            early.append(f'green before its cards: "{name}" (waits for {", ".join(missing)}). Is the check too loose?')
    # seam/cut/fake checks for green entries
    for e, res in green_entries:
        name = e.get("name")
        text = _read_seam_log(seam_dir, name)
        if text is None:
            continue
        log = _parse_log(text)
        for w in sorted(log["want"]):
            if w not in log["cut"]:
                errors.append(f'the cut in "{name}" was never reached')
        bad_fakes = [f for f in log["fake"] if not FAKE_OK.search(f)]
        if bad_fakes:
            log["real"] = []
            for f in bad_fakes:
                errors.append(f'the crossing in "{name}" replaced {f} with a fake')
        res["_seam"] = log
    # cross & uncalled marked
    uncovered, ambiguous_calls, ambiguous_areas, nobody, marked = compute_cross(root, reg, cards, merged)
    for msg in ambiguous_calls:
        infos.append(f"ambiguous cross-block call: {msg}")
    for msg in ambiguous_areas:
        infos.append(msg)
    errors.extend(marker_removed_errors(root))
    green_logs = []
    for e, res in green_entries:
        log = res.get("_seam") or _parse_log(_read_seam_log(seam_dir, e.get("name")) or "")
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
        covered = False
        target_rel_cov = marked.get(target, "")
        async_marker = _file_has_via_async(root, target_rel_cov, target)
        for name, log in green_logs:
            for sym, loc in log.get("real", []):
                if sym == target and (loc.startswith(caller_rel) or loc == "?" or
                                      (async_marker and str(loc).startswith(target_rel_cov))):
                    covered = True
                    break
            if covered:
                break
        if covered:
            continue
        disp = f"{_caller_short(caller_rel)} -> {target}"
        target_rel = marked.get(target, "")
        def _own_test_loc(loc):
            loc = str(loc)
            if not target_rel or "/tests/" not in loc:
                return False
            pp = pathlib.PurePosixPath(target_rel)
            stem = pp.stem
            parent = pp.parent.name
            base = pathlib.PurePosixPath(loc).stem
            return base in (stem, f"{parent}_{stem}") or base.endswith("_" + stem)
        attempted = any(sym == target and (str(loc).startswith(caller_rel) or loc == "?" or
                                           (target_rel and str(loc).startswith(target_rel)) or
                                           _own_test_loc(loc))
                        for _n, log in green_logs for sym, loc in log.get("real", []))
        if attempted:
            errors.append(f"no green outer test crosses {disp} with both sides real")
        elif gate_card or last_all:
            errors.append(f"not crossed yet: {disp}")
        else:
            infos.append(f"not crossed yet: {disp}")

    if nobody:
        if last_all:
            for sym in sorted(nobody):
                errors.append(f"nobody calls {sym}")
        elif gate_card:
            for sym in sorted(nobody):
                infos.append(f"nobody calls yet: {sym}")
    # summary lines per piece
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
        if isinstance(rs, dict) and e is not None and outer_due(root, cards, e, system, merged, runner_os):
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
        op.write_text(json.dumps({"system": system, "commit": git_head(root), "tree": git_tree(root),
                                  "tests": list(LAST_GATE_TESTS.values())},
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

def cmd_due(a, root):
    system = a.on
    if getattr(a, "merged", None):
        merged = {x for x in a.merged.split(",") if x}
    else:
        merged, err = history_state(root)
        if err:
            print(err)
            return 1
    reg = load_registry(root)
    cards = load_cards(root)
    due = [e.get("name") for e in reg.get("outer", [])
           if isinstance(e, dict) and outer_due(root, cards, e, system, merged, getattr(a, "runner_os", None))]
    for n in due:
        print(n)
    return 0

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
    if getattr(a, "not_due", False) or getattr(a, "due", False):
        if getattr(a, "merged", None):
            merged = {x for x in a.merged.split(",") if x}
        else:
            merged, err = history_state(root)
            if err:
                print(err, file=sys.stderr)
                return 1
        judged, excluded = _judged_now(root, reg, cards, system, merged, getattr(a, "runner_os", None))
        print(f"登记 {len(entries)} 条，这一遍判 {len(judged)} 条，排除 {len(excluded)} 条", file=sys.stderr)
        names = excluded if getattr(a, "not_due", False) else judged
        expr = (" | ".join(f"test(/(^|::){re.escape(n)}$/)" for n in sorted(set(names)))) if names else "none()"
        cfg_out = getattr(a, "config_out", None)
        cfg_block = getattr(a, "config_blocking_out", None)
        if cfg_out:
            write_nextest_config(root, cfg_out, expr)
        if cfg_block:
            block_expr = "all()" if expr == "none()" else f"not ({expr})"
            write_nextest_config(root, cfg_block, block_expr)
        if getattr(a, "cargo_skip", False):
            print(" ".join(f"--skip {n}" for n in sorted(set(names))))
        else:
            print(expr)
        return 0
    names = []
    for e in entries:
        lane = entry_lane(e)
        if lane == "eval":
            continue
        if lane == "ci" and system in entry_systems(e, cards):
            names.append(e.get("name"))
        elif lane == system:
            names.append(e.get("name"))
    if names:
        print("(" + " | ".join(f"test({n})" for n in names) + ")")
    else:
        print("all()")
    return 0


_BODY_CACHE = {}

def _body_present(root, name):
    key = (str(root), name)
    if key in _BODY_CACHE:
        return _BODY_CACHE[key]
    if name in _test_file_index(root):
        _BODY_CACHE[key] = True
        return True
    for base in (root / "tests", root / "crates", root / "tools"):
        if not base.is_dir():
            continue
        for p in list(base.rglob("*.rs")) + list(base.rglob("*.py")):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if re.search(rf"\b(?:fn|def)\s+(?:test_)?{re.escape(name)}\s*\(", text):
                _BODY_CACHE[key] = True
                return True
    _BODY_CACHE[key] = False
    return False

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

def _proof_assertion_reason(out, root=None, first_sha=None):
    if not out or not out.strip():
        return "", "no test output"
    if re.search(r"(?m)^error\[E\d+\]|error: could not compile", out) and not re.search(r"(?m)^(?:test\s|FAIL:|ERROR:)", out):
        return "", "compile failure"
    if re.search(r"(?m)^ERROR:", out):
        return "", "ERROR line is not an assertion"
    mfail = re.search(r"(?m)^FAIL:\s+test_\S*.*$", out)
    if mfail:
        return mfail.group(0)[:2000], ""
    mpy = re.search(r"(?m)^FAILED\s+\S+::test_\S*\s+-\s*(?:AssertionError|assert |Failed:).*$", out)
    if mpy:
        return mpy.group(0)[:2000], ""
    if re.search(r"(?m)^(?:ERROR:|FAILED\s+\S+::)", out):
        return "", "python error is not an assertion"
    ms = list(re.finditer(r"panicked at (.+):(\d+):(\d+):", out))
    if not ms:
        if "AssertionError" in out:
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
        if token in ("unwrap", "expect", "unwrap_err", "expect_err"):
            return "", f"{token} at {rel}:{line_no}:{col_no}"
    else:
        # without repo text, still reject obvious method names at column if provided? keep message check
        pass
    for pref in ("index out of bounds", "attempt to ", "already borrowed", "already mutably borrowed",
                 "called `Result::unwrap()`", "called `Option::unwrap()`", "called `Result::expect()`", "called `Option::expect()`"):
        if msg.startswith(pref):
            return "", f"{pref.strip()} at {rel}:{line_no}:{col_no}"
    return (msg or f"panicked at {rel}:{line_no}:{col_no}")[:2000], ""

def _python_log_results(first_dir):
    out = {}
    if not first_dir.is_dir():
        return out
    for p in sorted(list(first_dir.rglob("*.log")) + list(first_dir.rglob("*.txt"))):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            mp = re.match(r"^test_?([A-Za-z_]\w*)\s*(?:\([^)]*\))?\s+\.\.\.\s+ok\b", line)
            if mp:
                out.setdefault(mp.group(1), []).append(("passed", "", ""))
                continue
            mp2 = re.match(r"^PASSED\s+\S+::test_?([A-Za-z_]\w*)", line) or \
                re.match(r"^\S+::(?:\w+::)?test_?([A-Za-z_]\w*)(?:\[[^\]]*\])?\s+PASSED\b", line)
            if mp2:
                out.setdefault(mp2.group(1), []).append(("passed", "", ""))
                continue
            m = re.match(r"^(FAIL|ERROR):\s+test_?([A-Za-z_]\w*)", line)
            if m:
                kind, fn = m.group(1), m.group(2)
                out.setdefault(fn, [])
                if kind == "FAIL" and "AssertionError" in text:
                    out[fn].append((True, line[:2000], ""))
                elif kind == "FAIL":
                    out[fn].append((False, "", "unittest FAIL without AssertionError"))
                else:
                    out[fn].append((False, "", f"unittest ERROR at {line.split(' ', 2)[0]}"))
                continue
            m2 = re.match(r"^FAILED\s+(\S+?)::test_?([A-Za-z_]\w*)(?:\[[^\]]*\])?\s*-\s*(.*)$", line)
            if m2:
                path, fn, reason = m2.group(1), m2.group(2), m2.group(3)
                out.setdefault(fn, [])
                if reason.startswith(("AssertionError", "assert ", "Failed:")):
                    out[fn].append((True, line[:2000], ""))
                else:
                    out[fn].append((False, "", f"pytest {reason.strip()} at {path}::{fn}"))
                continue
            m3 = re.match(r"^ERROR\s+(\S+?)::test_?([A-Za-z_]\w*)(?:\[[^\]]*\])?\s*-?\s*(.*)$", line)
            if m3:
                path, fn, reason = m3.group(1), m3.group(2), m3.group(3)
                out.setdefault(fn, [])
                out[fn].append((False, "", f"pytest ERROR {reason.strip()} at {path}::{fn}"))
    return out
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
            if sha != head:
                continue
            try:
                logs = subprocess.run(["gh", "run", "view", str(run_id), "--repo", repo, "--log"],
                                      capture_output=True, text=True, timeout=120)
            except Exception:
                continue
            if logs.returncode == 0 and f"RESULT {name} ok" in (logs.stdout or ""):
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


def run_tests_now(root, names, system):
    dyn = []
    rust_names = []
    for nm in names:
        py = python_test_for(root, nm)
        if py is not None:
            pres, why = run_python_test(root, py[0], py[1], py[2], system, name=nm)
            if pres is not None and not why:
                out = pres.get("output") or ""
                if out:
                    sys.stdout.write(out)
                    sys.stdout.flush()
                dyn.append(pres)
        elif find_test_file(root, nm):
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
        return max(filt, key=lambda t: rank.get(t.get("status"), 1)), False
    if len({(t.get("binary"), t.get("name")) for t in cands}) > 1:
        return None, True
    return cands[0], False


def cmd_proof(a, root):
    cards = load_cards(root)
    card = cards.get(a.card)
    if not isinstance(card, dict):
        print(f"unknown card {a.card}")
        return 1
    first_dir = None
    if getattr(a, "first", None):
        first_dir = pathlib.Path(a.first)
        if not first_dir.is_absolute():
            first_dir = root / first_dir
        fdata, _ = load_results(first_dir, root)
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
        merged, _err = history_state(root)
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
            current_outer_tests, run_err = run_tests_now(root, names_run, "linux")
            if run_err:
                print(run_err)
                return 1
    card_paths = set(p for p in card.get("tests") or [] if isinstance(p, str))
    for c in card.get("cases") or []:
        w = c.get("where") if isinstance(c, dict) else None
        if isinstance(w, str) and w.startswith("test:"):
            card_paths.add(w[5:].split("::")[0])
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
                found = matched_result({"tests": current_outer_tests}, name, root)
                if found is None:
                    ent = {"status": "failed", "assertion": "", "red_after_break": False}
                elif found.get("status") == "passed":
                    ent = {"status": "passed", "assertion": "", "red_after_break": False}
                elif found.get("status") == "failed":
                    out = found.get("output") or ""
                    stubs = re.findall(r"not built yet:\s*(P15-[A-Z]\d\d)", out)
                    good_stub = next((s for s in stubs if s in (e.get("by") or []) and s not in merged), "")
                    if not good_stub:
                        seam_txt = _read_seam_log(str(root / "target/outer/seam-mine"), name) or ""
                        for z in (e.get("by") or []):
                            if z not in merged and f"stub {z}" in seam_txt:
                                good_stub = z
                                break
                    if good_stub:
                        line = next((ln for ln in out.splitlines() if good_stub in ln), f"not built yet: {good_stub}")
                        ent = {"status": "failed", "assertion": line[:2000], "red_after_break": False}
                    elif "not built yet:" in out:
                        print(f"{a.card} {name}: not an assertion: stub not in by")
                        ent = {"status": "failed", "assertion": "", "red_after_break": False}
                    else:
                        ass, why = _proof_assertion_reason(out, root, _first_commit_sha(root))
                        if not ass and why:
                            print(f"{a.card} {name}: not an assertion: {why}")
                        ent = {"status": "failed", "assertion": ass, "red_after_break": False}
                else:
                    ent = {"status": "skipped", "assertion": "", "red_after_break": False}
                if c.get("run"):
                    ent["run_ok"] = _trial_run_ok(root, name, _pr_body(root), c.get("run") if isinstance(c.get("run"), str) else "", card.get("runs") if isinstance(card.get("runs"), list) else None)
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
            if c.get("run"):
                ent["run_ok"] = _trial_run_ok(root, name, _pr_body(root), c.get("run") if isinstance(c.get("run"), str) else "", card.get("runs") if isinstance(card.get("runs"), list) else None)
            cases_out[name] = ent
            continue
        case_paths = None
        if where.startswith("test:"):
            case_paths = [where[5:].split("::")[0]]
        elif card_paths:
            case_paths = sorted(card_paths)
        found, ambiguous = _proof_lookup(first_tests, name, case_paths, root)
        reason = ""
        if ambiguous:
            status, assertion = "failed", ""
            reason = f"ambiguous: {name}"
            print(f"{a.card} {name}: ambiguous: {name}")
            found = None
            cases_out[name] = {"status": status, "assertion": "", "red_after_break": name in red_after}
            continue
        if found is None:
            pylog = _python_log_results(first_dir)
            log = pylog.get(name)
            if log:
                if all(x[0] == "passed" for x in log):
                    found = {"name": name, "status": "passed", "output": ""}
                else:
                    ok_red, txt, why = next(x for x in log if x[0] != "passed")
                    if ok_red:
                        found = {"name": name, "status": "failed", "output": txt, "_assertion": txt}
                    else:
                        found = {"name": name, "status": "failed", "output": "", "_reason": why}
        if found is None:
            status, assertion = "failed", ""
            reason = "not in the first round"
            print(f"{a.card} {name}: not in the first round")
        elif found["status"] == "passed":
            status, assertion = "passed", ""
        elif found["status"] == "skipped":
            status, assertion = "skipped", ""
        else:
            status = "failed"
            out_f = found.get("output") or ""
            if found.get("_assertion"):
                assertion, reason = found["_assertion"], ""
            elif found.get("_reason"):
                assertion, reason = "", found["_reason"]
            elif "not built yet:" in out_f and entry_by_name.get(name) is not None:
                stubs = stub_cards(out_f)
                ent_e = entry_by_name.get(name) or {}
                good_stub = next((z for z in sorted(stubs) if z in (ent_e.get("by") or []) and z not in merged), "")
                if good_stub:
                    assertion, reason = out_f[:2000], ""
                else:
                    assertion, reason = "", f"stub {sorted(stubs)[0] if stubs else '?'} not in by"
            elif str(a.card) in stub_cards(out_f):
                assertion, reason = out_f[:2000], ""
            else:
                assertion, reason = _proof_assertion_reason(out_f, root, _first_commit_sha(root))
        if status == "failed" and not assertion and reason:
            print(f"{a.card} {name}: not an assertion: {reason}")
        ent = {"status": status, "assertion": assertion,
               "red_after_break": name in red_after}
        if case_by_all.get(name):
            ent["by_all_merged"] = True
        if c.get("run"):
            ent["run_ok"] = _trial_run_ok(root, name, _pr_body(root), c.get("run") if isinstance(c.get("run"), str) else "", card.get("runs") if isinstance(card.get("runs"), list) else None)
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
    if data is None and not a.results:
        e_names = []
        for e in reg.get("outer", []):
            if not isinstance(e, dict) or not isinstance(e.get("name"), str):
                continue
            if not (e.get("card") == a.card or a.card in (e.get("by") or [])):
                continue
            lane = entry_lane(e)
            if lane == "eval":
                continue
            if lane in ("nightly", "hand") and a.on != lane:
                continue
            if lane == "ci" and a.on not in entry_systems(e, cards):
                continue
            e_names.append(e["name"])
        dyn_tests, run_err = run_tests_now(root, e_names, a.on)
        if run_err:
            print(run_err)
            return 1
        if dyn_tests:
            data = {"tests": dyn_tests}
    if a.results and not data:
        print(f"no results yet: run python3 -I tools/outer.py gate --on {a.on}")
        return 1
    if data is None:
        print(f"no results yet: run python3 -I tools/outer.py gate --on {a.on}")
        return 1
    head_sha = git_head(root)
    if data.get("commit") and head_sha and data.get("commit") != head_sha:
        print(f"these results are for {str(data.get('commit'))[:7]}")
        return 1
    errors, infos = [], []
    tid = a.card
    bc_mine = branch_card(root)
    own_unmerged = (bc_mine == tid)
    tests = {e.get("name"): matched_result(data, e.get("name"), root)
             for e in reg.get("outer", []) if isinstance(e, dict) and isinstance(e.get("name"), str)} if data else {}
    for e in reg.get("outer", []):
        if not isinstance(e, dict):
            continue
        name = e.get("name")
        by = e.get("by") or []
        relevant = e.get("card") == tid or tid in by
        if not relevant:
            continue
        lane = entry_lane(e)
        if lane == "eval":
            continue
        if lane in ("nightly", "hand") and a.on != lane:
            continue
        if lane == "ci" and a.on not in entry_systems(e, cards):
            continue
        py = python_test_for(root, name)
        if py is not None and python_is_browser(py[0]) and a.on != "linux":
            continue
        if e.get("card") == tid and tests.get(name) is None:
            if not _body_present(root, name):
                if e.get("late") or not any(x in merged for x in by):
                    errors.append(f'"{name}": the body is not written yet')
                    continue
                if tid not in merged:
                    infos.append(f'"{name}" comes with {tid}')
                    continue
                errors.append(f'{tid} is merged but there is no test named "{name}"')
                continue
        missing = [b for b in by if b not in merged]
        res = tests.get(name)
        if res is None and py is not None:
            pres, why = run_python_test(root, py[0], py[1], py[2], a.on, name=name)
            if why:
                continue
            if pres and pres.get("output"):
                sys.stdout.write(pres["output"]); sys.stdout.flush()
            res = pres
        if e.get("card") == tid and (own_unmerged or tid not in merged) and res is not None:
            run_commit = data.get("commit") if isinstance(data, dict) else None
            cr = classify_result(dict(res, commit=run_commit), name, run_commit, head_sha)
            output = res.get("output") or ""
            stubs_m = stub_cards(output, _read_seam_log(str(root / "target/outer/seam-mine"), name))
            if res.get("status") == "passed":
                if missing:
                    errors.append(f'"{name}": green before its card {tid} is merged')
                    continue
            if res.get("status") == "failed":
                if not stubs_m and cr.get("state") != "red":
                    errors.append(f'"{name}": {cr.get("reason")}')
                    continue
                bad_stub = False
                for stub in sorted(stubs_m):
                    if stub == tid:
                        errors.append(f'"{name}": the body is not written yet ({stub})')
                        bad_stub = True
                    elif stub not in by:
                        errors.append(f'{name} needs {stub} too: add it to its "by" in this PR')
                        bad_stub = True
                if bad_stub:
                    continue
        if missing:
            if res is None:
                if not _body_present(root, name) and e.get("card") == tid and not e.get("late"):
                    errors.append(f'"{name}": the body is not written yet')
                else:
                    infos.append(f'"{name}" waits for {", ".join(missing)}')
            elif res.get("status") == "failed":
                infos.append(f'"{name}" waits for {", ".join(missing)}')
            elif res.get("status") == "passed" and e.get("card") == tid:
                infos.append(f'"{name}" waits for {", ".join(missing)}')
            else:
                infos.append(f'"{name}" waits for {", ".join(missing)}')
            continue
        if res is None and py is not None:
            pres, why = run_python_test(root, py[0], py[1], py[2], a.on, name=name)
            if why:
                continue
            if pres and pres.get("output"):
                sys.stdout.write(pres["output"]); sys.stdout.flush()
            res = pres
        if res is None:
            errors.append(f'"{name}" did not run')
            continue
        if res.get("status") == "passed" and not SKIP_LINE_RE.search(res.get("output") or ""):
            continue
        if res.get("status") == "failed":
            output = res.get("output") or ""
            stubs = set(re.findall(r"not built yet:\s*(P15-[A-Z]\d\d)", output))
            stubs |= set(re.findall(r"(?m)^\s*stub\s+(P15-[A-Z]\d\d)", output))
            stub_done = False
            for stub in stubs:
                if stub not in by and stub not in merged:
                    errors.append(f'{name} needs {stub} too: add it to its "by" in this PR')
                    stub_done = True
                elif stub in by and stub not in merged:
                    infos.append(f'"{name}" waits for {stub}')
                    stub_done = True
            if stub_done:
                continue
            errors.append(f'"{name}" is red')
        else:
            errors.append(f'"{name}" did not run')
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
        # scan can still inspect source without history
        merged = set()
    errors, stub_errors = scan_errors(root, reg, cards, merged)
    for line in errors:
        print(line)
    if stub_errors == 0:
        print("ok stubs_say_not_yet")
    return 1 if errors else 0


def _bridge_rows(root):
    p = pathlib.Path(__file__).resolve().parent.parent / "docs/proposals/p15/check_how.py"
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
        merged = set()
    if getattr(a, "merged", None):
        merged = {x for x in a.merged.split(",") if x}
    rp = a.results or str(root / "target/outer" / f"results-{a.on}.json")
    data, _ = load_results(rp, root)
    rp_path = pathlib.Path(rp)
    if not rp_path.is_absolute():
        rp_path = root / rp_path
    sys_data = {}
    exp_commit, exp_tree = (a.sha or git_head(root)), git_tree(root)
    files = sorted(rp_path.rglob("*.json")) if rp_path.is_dir() else ([rp_path] if rp_path.is_file() else [])
    for cp in files:
        try:
            d = json.loads(cp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict):
            continue
        miss = next((k for k in ("system", "commit", "tree") if not d.get(k)), None)
        if miss:
            print(f"results file {cp.name} has no {miss}")
            continue
        if d.get("commit") != exp_commit or d.get("tree") != exp_tree:
            print(f"results file {cp.name} is for another commit or tree")
            continue
        if isinstance(d.get("tests"), list):
            sys_data.setdefault(d["system"], []).extend(d["tests"])
    sha = a.sha or git_head(root)
    repo = os.environ.get("GITHUB_REPOSITORY") or "123oqwe/openagent"
    pieces = [p for p in (reg.get("pieces") or []) if isinstance(p, dict)]
    seen = {p.get("id"): p for p in pieces}
    for e in reg.get("outer", []):
        if isinstance(e, dict):
            pid = piece_id(e)
            if pid not in seen:
                p = {"id": pid, "block": e.get("block"), "stage": str(e.get("stage")), "cards": []}
                pieces.append(p); seen[pid] = p
    ret = 0
    for p in pieces:
        pid, block = p.get("id"), p.get("block")
        stage = str(p.get("stage"))
        entries = [e for e in reg.get("outer", []) if isinstance(e, dict)
                   and e.get("block") == block and str(e.get("stage")) == stage]
        lane_entries = [e for e in entries if entry_lane(e) == "ci"]
        waiting = [e for e in entries if entry_lane(e) == "ci"
                   and any(b not in merged for b in e.get("by") or [])]
        due = [e for e in entries if entry_lane(e) == "ci"
               and outer_due(root, cards, e, a.on, merged, getattr(a, "runner_os", None))]
        names = [e.get("name") for e in due]
        required = []
        if not lane_entries:
            pcards = set(p.get("cards") or [])
            for row in _bridge_rows(root):
                if row.get("owner") in pcards or any(x in pcards for x in row.get("providers") or []):
                    required.append(row.get("selector"))
            if not required:
                continue
        else:
            required = names
        total = len(required)
        if total == 0:
            continue
        entry_by_nm = {e.get("name"): e for e in entries if isinstance(e, dict)}
        bridge_sys = {}
        if not lane_entries:
            for row in _bridge_rows(root):
                if row.get("owner") in set(p.get("cards") or []) or any(
                        x in set(p.get("cards") or []) for x in row.get("providers") or []):
                    bridge_sys[row.get("selector")] = row.get("systems") or list(ALL_OS)
        no_res = set()
        resolved = {}
        for n in required:
            e = entry_by_nm.get(n)
            systems_n = entry_systems(e, cards) if e is not None else bridge_sys.get(n, list(ALL_OS))
            if e is not None and "linux" in systems_n:
                py_n = python_test_for(root, n)
                if py_n is not None and python_is_browser(py_n[0]):
                    systems_n = ["linux"]
            results_n = []
            for sys in systems_n:
                if sys not in sys_data:
                    no_res.add(sys)
                    results_n = None
                    break
                r = matched_result({"tests": sys_data[sys]}, n, root)
                if r is None:
                    no_res.add(sys)
                    results_n = None
                    break
                results_n.append(r)
            if results_n:
                bad_r = next((r for r in results_n if not (r.get("status") == "passed" and not SKIP_LINE_RE.search(r.get("output") or ""))), None)
                resolved[n] = {"status": "passed", "output": ""} if bad_r is None else bad_r
            elif results_n is not None:
                resolved[n] = None
        green = [n for n in required if (resolved.get(n) or {}).get("status") == "passed"]
        missing = [n for n in required if n not in green]
        wait_cards = sorted({b for e in waiting for b in e.get("by") or [] if b not in merged})
        state = "success" if not missing else "pending"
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
            p.add_argument("--due", action="store_true")
            p.add_argument("--config-out", default=None)
            p.add_argument("--config-blocking-out", default=None)
            p.add_argument("--cargo-skip", action="store_true")
        if name in ("gate", "mine", "report"):
            p.add_argument("--results", default=None)
        if name == "gate":
            p.add_argument("--seam-log", default=None)
        if name == "mine":
            p.add_argument("card")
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
    root = pathlib.Path(a.root).resolve()
    if a.cmd == "gate":
        return cmd_gate(a, root)
    if a.cmd == "due":
        return cmd_due(a, root)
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
