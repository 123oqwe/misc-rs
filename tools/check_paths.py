#!/usr/bin/env python3
"""CI 用：检查一张任务卡的分支只改了本卡该改的文件。"""
import argparse
import collections
import datetime
import difflib
import fnmatch
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
ID_PAT = r"(?:P[0-3]-[KRSCXG][0-9]{2}[a-z]?|P15-[ABCDEFGKLMNPRSTVWX][0-9]{2}[a-z]?)"
BRANCH_RE = re.compile(r"task/(" + ID_PAT + r")")
OLD_ID_RE = re.compile(r"^P[0-3]-")
TEST_RE = re.compile(r"^(?!.*/tests/data/)(?:crates/[^/]+/tests/|tests/[^/]+/tests/|packs/[^/]+/tests/|(?:.*/)?test_[^/]+\.(?:py|sh)$)")
OLD_TEST_RE = re.compile(r"^crates/[^/]+/tests/.+")
DATA_RE = re.compile(r"^crates/[^/]+/tests/data/.+")
ROOT_DATA_RE = re.compile(r"^tests/data/.+")
MIG_RE = re.compile(r"^crates/agent-runner/src/db/v[0-9]+\.sql$")
FN_RE = re.compile(r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)")
def _module_paths(lines):
    active, depth, out = [], 0, []
    src = _no_block_comments("\n".join(lines))
    buf = []; i = 0; n = len(src)
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            j = src.find("\n", i)
            if j < 0: j = n
            buf.append(" " * (j - i)); i = j; continue
        if c in ('"', "'") or (c == 'r' and i + 1 < n and src[i + 1] in ('"', '#')) or (c == 'b' and i + 1 < n and (src[i + 1] in ('"', "'") or (src[i + 1] == 'r' and i + 2 < n and src[i + 2] in ('"', '#')))):
            j = _skip_lit(src, i)
            if j <= i: j = i + 1
            buf.append(re.sub(r"[^\n]", " ", src[i:j])); i = j; continue
        buf.append(c); i += 1
    masked = "".join(buf).splitlines()
    for line in masked:
        s = line
        m = re.match(r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{", s)
        if m:
            out.append("::".join(x[0] for x in active))
            opens, closes = s.count("{"), s.count("}")
            depth += opens - closes
            if opens > closes:
                active.append((m.group(1), depth))
        else:
            out.append("::".join(x[0] for x in active))
            depth += s.count("{") - s.count("}")
        while active and depth < active[-1][1]:
            active.pop()
    return out

LET_LIT_RE = re.compile(
    r"^\s*(?:"
    r"let\s+(?:mut\s+)?[A-Za-z_][A-Za-z0-9_]*(?:\s*:\s*[^=;]+)?"
    r"|(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+(?:mut\s+)?[A-Za-z_][A-Za-z0-9_]*\s*:\s*[^=;]+"
    r")\s*=\s*(?:-?[0-9][0-9_]*(?:\.[0-9][0-9_]*)?(?:[eE][+-]?[0-9][0-9_]*)?(?:[A-Za-z][A-Za-z0-9_]*)?|true|false|b?r(#*)\".*?\"\1|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')\s*;\s*(?://.*)?$")

def _lit_key(line):
    s = line.strip(); i = 0; last = -1; n = len(s)
    while i < n:
        c = s[i]
        if c in ('"', "'") or (c == 'r' and i + 1 < n and s[i + 1] in ('"', '#')) or (c == 'b' and i + 1 < n and s[i + 1] in ('"', "'", 'r')):
            i = _skip_lit(s, i); continue
        if s.startswith("//", i):
            break
        if c == ";":
            last = i
        i += 1
    if last >= 0:
        return s[:last + 1]
    return s

def _value_return_type(segs_lines):
    head = " ".join(segs_lines)
    head = head.split("{", 1)[0]
    m = re.search(r"->\s*(.+)$", head)
    if not m:
        return False
    typ = m.group(1).split(" where ", 1)[0].strip()
    def simple(t):
        t = t.strip()
        if t in {"u8", "u16", "u32", "u64", "u128", "usize", "i8", "i16", "i32", "i64", "i128", "isize", "f32", "f64", "bool"}:
            return True
        if t == "String" or re.fullmatch(r"&(?:'[A-Za-z_][A-Za-z0-9_]* )?str", t):
            return True
        for wrapper in ("Vec", "Option"):
            if t.startswith(wrapper + "<") and t.endswith(">"):
                return simple(t[len(wrapper) + 1:-1])
        return False
    return simple(typ)

def _skip_lit(text, i):
    n = len(text)
    if text.startswith('br', i) or (text.startswith('r', i) and i + 1 < n and text[i + 1] in ('"', '#')):
        j = i + (2 if text.startswith('br', i) else 1)
        h = 0
        while j < n and text[j] == '#':
            h += 1; j += 1
        if j < n and text[j] == '"':
            close = '"' + '#' * h
            k = text.find(close, j + 1)
            return n if k < 0 else k + len(close)
        return i + 1
    if text[i] == 'b' and i + 1 < n and text[i + 1] in ('"', "'"):
        return _skip_lit(text, i + 1)
    if text[i] == '"':
        j = i + 1
        while j < n:
            if text[j] == '\\': j += 2; continue
            if text[j] == '"': return j + 1
            j += 1
        return n
    if text[i] == "'":
        if i + 1 < n and text[i + 1] == '\\':
            j = i + 2
            if text.startswith('u{', j):
                k = text.find('}', j + 2)
                j = k + 1 if k >= 0 else j + 1
            elif text.startswith('x', j):
                j += 3
            else:
                j += 1
            return j + 1 if j < n and text[j] == "'" else i + 1
        if i + 2 < n and text[i + 2] == "'":
            return i + 3
        return i + 1
    return i + 1

def _disabled_skip(s):
    if s.strip().startswith("#"):
        return False
    s = re.sub(r'b?r(#*)".*?"\1|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', s)
    return bool(re.search(r"(?:unittest\.(?:skip|skipIf|skipUnless|SkipTest)|pytest\.(?:mark\.)?skip|self\.skipTest\b|SkipTest\b|skipIf\b|skipUnless\b|expectedFailure|from\s+unittest\s+import\s+.*\bskip\b|@(?:unittest\.)?skip(?:If|Unless)?\b)", s))

def _exit_zero_disabled(lines, n, s):
    if not re.match(r"^(?:exit\s+0\b|sys\.exit\s*\(\s*0?\s*\)|exit\s*\(\s*0\s*\)|raise\s+SystemExit(?:\s*\(\s*0?\s*\))?)(?=\s*(?:$|[;#|&]))", s):
        return False
    triple_d, triple_s = chr(34) * 3, chr(39) * 3
    in_triple = False
    quote = None
    for i in range(n):
        l = lines[i]
        j = 0
        while j < len(l):
            if in_triple:
                k = l.find(quote, j)
                if k < 0:
                    break
                in_triple = False; j = k + 3
            else:
                if l.startswith(triple_d, j) or l.startswith(triple_s, j):
                    quote = l[j:j + 3]; in_triple = True; j += 3
                elif l[j] == "#":
                    break
                else:
                    j += 1
    if in_triple:
        return False
    cur = len(lines[n]) - len(lines[n].lstrip()) if n < len(lines) else 0
    for i in range(n - 1, -1, -1):
        l = lines[i]
        if not l.strip() or l.lstrip().startswith("#"):
            continue
        ind = len(l) - len(l.lstrip())
        if ind < cur:
            if re.match(r"\s*(?:async\s+)?def\b", l):
                return False
            cur = ind
    def meaningful(line):
        p = line.strip()
        if not p or p.startswith("#") or p.startswith("import ") or p.startswith("from "):
            return False
        if p in ('"""', "'''") or p.startswith(('"""', "'''")):
            return False
        if re.match(r"^set\s+-", p):
            return False
        return True
    prior = any(meaningful(x) for x in lines[:n])
    later = any(meaningful(x) for x in lines[n + 1:])
    return not prior or later

SPECIAL_LABELS = ("golden-ok", "rule-change-ok", "test-change-ok", "fix-main")
def git(root, *args):
    return subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root,
                          capture_output=True, text=True)
def gout(root, *args):
    p = git(root, *args)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip())
    return p.stdout
def gbytes(root, *args):
    p = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root, capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.decode("utf-8", "replace").strip())
    return p.stdout
def find_card(root, tid):
    for f in sorted((root / "docs" / "tasks").glob("*.json")):
        if f.name == "frozen.json" or f.name.startswith("_"):
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for t in data.get("tasks", []) if isinstance(data, dict) else []:
            if t.get("id") == tid:
                return t
    return None
def cards_at(root, rev):
    out = {}
    for name in gout(root, "ls-tree", "-r", "--name-only", rev, "--", "docs/tasks").splitlines():
        base = name.rsplit("/", 1)[-1]
        if not name.endswith(".json") or base == "frozen.json" or base.startswith("_"):
            continue
        try:
            data = json.loads(gout(root, "show", f"{rev}:{name}"))
        except (RuntimeError, ValueError):
            continue
        for t in data.get("tasks", []) if isinstance(data, dict) else []:
            if isinstance(t, dict) and isinstance(t.get("id"), str): out[t["id"]] = t
    return out
def _clean(line):
    line = re.sub(r'(?<![A-Za-z0-9_])r(#*)".*?"\1', '""', line)
    line = re.sub(r'"(?:\\.|[^"\\])*"', '""', line)
    line = re.sub(r"'(?:\\.|[^'\\])'", "''", line)
    return line.split("//", 1)[0]
def _fn_blocks(lines):
    blocks, n = {}, 0
    while n < len(lines):
        m = FN_RE.match(lines[n])
        if not m:
            n += 1
            continue
        j, depth, saw = n, 0, False
        while j < len(lines):
            c = _clean(lines[j])
            depth += c.count("{") - c.count("}")
            saw = saw or "{" in c
            if saw and depth <= 0:
                break
            j += 1
        end = min(j, len(lines) - 1)
        tested = any(re.match(r"\s*#\[(?:tokio::)?test\b", lines[k]) for k in range(max(0, n - 4), n))
        blocks.setdefault(m.group(1), []).append((n, lines[n:end + 1], tested))
        n = end + 1
    return blocks
def _no_block_comments(text):
    out, i, n, depth = [], 0, len(text), 0
    while i < n:
        c = text[i]
        if depth:
            if text.startswith("/*", i):
                depth += 1; out.append("  "); i += 2
            elif text.startswith("*/", i):
                depth -= 1; out.append("  "); i += 2
            else:
                out.append("\n" if c == "\n" else " "); i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            if j < 0: j = n
            out.append(text[i:j]); i = j; continue
        if text.startswith("/*", i):
            depth = 1; out.append("  "); i += 2; continue
        if c in ('"', "'") or (c == 'r' and i + 1 < n and text[i + 1] in ('"', '#')) or (c == 'b' and i + 1 < n and text[i + 1] in ('"', "'", 'r')):
            j = _skip_lit(text, i)
            out.append(text[i:j]); i = j; continue
        out.append(c); i += 1
    return "".join(out)

def _attr_spans(lines):
    spans, i = {}, 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("#[") or s.startswith("#!["):
            start, j, buf = i, i, [s]
            bal = _clean(s).count("[") - _clean(s).count("]")
            while bal > 0 and j + 1 < len(lines):
                j += 1
                buf.append(lines[j].strip())
                c = _clean(lines[j])
                bal += c.count("[") - c.count("]")
            text = " ".join(buf)
            for k in range(start, j + 1):
                spans[k] = (start, text, j)
            i = j + 1
        else:
            i += 1
    return spans
def _assert_stmts(lines):
    out, i = [], 0
    while i < len(lines):
        s = lines[i].strip()
        if "assert" in s and not s.startswith("//") and not FN_RE.match(lines[i]):
            start, buf = i, [s]
            c = _clean(lines[i])
            bal = sum(c.count(x) for x in "({[") - sum(c.count(x) for x in ")}]")
            while bal > 0 and i + 1 < len(lines):
                i += 1
                buf.append(lines[i].strip())
                c = _clean(lines[i])
                bal += sum(c.count(x) for x in "({[") - sum(c.count(x) for x in ")}]")
            out.append((start, re.sub(r"\s+", " ", " ".join(buf))))
        i += 1
    return out
def pure_addition(before, after):
    return _subseq(before.splitlines(), after.splitlines()) is None
def _subseq(old, new):
    pos = 0
    for i, line in enumerate(old):
        target = line.strip()
        while pos < len(new) and new[pos].strip() != target:
            pos += 1
        if pos == len(new):
            return i
        pos += 1
    return None

def _cfg_tokenize(expr):
    return re.findall(r'"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z0-9_]*|=|\(|\)|,', expr)

def _cfg_eval(expr, osname):
    toks = _cfg_tokenize(expr)
    if not toks:
        return True
    pos = [0]
    unix = osname != "windows"
    win = osname == "windows"
    tos = {"linux": "linux", "macos": "macos", "windows": "windows"}[osname]
    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None
    def take():
        t = peek(); pos[0] += 1; return t
    def parse():
        t = take()
        if t is None:
            return None
        if t == "true": return True
        if t == "false": return False
        if t in ("all", "any", "not"):
            if peek() == "(":
                take()
                args = []
                if peek() != ")":
                    while pos[0] < len(toks):
                        if peek() == ")":
                            break
                        args.append(parse())
                        if peek() == ",":
                            take()
                            if peek() == ")":
                                break
                            continue
                        break
                if peek() == ")":
                    take()
                if t == "all":
                    if any(x is False for x in args): return False
                    if any(x is None for x in args): return None
                    return True
                if t == "any":
                    if any(x is True for x in args): return True
                    if any(x is None for x in args): return None
                    return False
                a = args[0] if args else True
                return None if a is None else (not a)
            return None
        if t == "test": return True
        if t == "unix": return unix
        if t == "windows": return win
        if peek() == "=":
            take()
            v = (take() or '""').strip('"')
            if t == "target_os": return v == tos
            if t == "target_family": return v == ("windows" if win else "unix")
            return None
        return None
    try:
        return parse()
    except Exception:
        return None

def _cfg_never(attr_text):
    exprs = []; i = 0
    while True:
        m = re.search(r"\bcfg\s*\(", attr_text[i:])
        if not m:
            break
        start = i + m.end() - 1
        depth = 0; j = start; n = len(attr_text)
        while j < n:
            c = attr_text[j]
            if c == '"':
                j += 1
                while j < n and attr_text[j] != '"':
                    j += 2 if attr_text[j] == "\\" else 1
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        exprs.append(attr_text[start + 1:j])
        i = j + 1
    if not exprs:
        return False
    for o in ("linux", "macos", "windows"):
        if all(_cfg_eval(e, o) is not False for e in exprs):
            return False
    return True

def growth_issues(before, after, allow_funcs=(), allow_ignore=False, pythonish=False, strict_new=False, path="", skeleton=False):
    issues = []
    os_file = path.rsplit("/", 1)[-1] == "os.rs" or path.rsplit("/", 1)[-1].startswith("os_")
    bl, al = before.splitlines(), after.splitlines()
    if before and not after:
        names = {FN_RE.match(l).group(1) for l in bl if FN_RE.match(l)}
        return issues if names and names <= set(allow_funcs) else ["old test file removed"]
    if not before:
        if pythonish:
            old_set = set()
        spans = _attr_spans(al)
        if not allow_ignore and any(("ignore" in t and ("cfg_attr" in t or t.startswith(("#[ignore", "#![ignore"))))
                                    for _, t, _ in spans.values()):
            return ["added #[ignore]"]
        if os_file:
            uniq = sorted({(st, t, en) for st, t, en in spans.values()})
            crate_cfg = " ".join(t for _, t, _ in uniq if t.startswith("#![cfg"))
            groups = []
            def _adjacent(prev_end, st):
                for k in range(prev_end + 1, st):
                    x = al[k].strip() if k < len(al) else ""
                    if x and not x.startswith("//"):
                        return False
                return True
            for st, t, en in uniq:
                if t.startswith("#![cfg"):
                    continue
                if groups and _adjacent(groups[-1][-1], st):
                    groups[-1].append(en)
                else:
                    groups.append([st, en])
            if crate_cfg and _cfg_never(crate_cfg):
                return ["test condition added: #![cfg]"]
            for g in groups:
                attrs = [t for st, t, en in uniq if g[0] <= st <= g[-1]]
                attr_txt = ("all(" + ", ".join([crate_cfg] + attrs) + ")") if crate_cfg else " ".join(attrs)
                if _cfg_never(attr_txt):
                    return ["test condition added: #![cfg]"]
        elif (any(t.startswith(("#![cfg(", "#![cfg_attr(")) or t.startswith("#[cfg(")
                            for _, t, _ in spans.values()) or
                         any(t.startswith(("#![cfg(", "#![cfg_attr(", "#[cfg_attr(")) for _, t, _ in spans.values())):
            return ["test condition added: #![cfg]"]
        if pythonish:
            for n, l in enumerate(al):
                s = l.strip()
                if _disabled_skip(s) or _exit_zero_disabled(al, n, s):
                    issues.append(f"line {n + 1}: disabled line added: {s}")
        return issues
    if pythonish:
        old_defs = {re.match(r"^\s*def (test_\w+)", l).group(1) for l in bl if re.match(r"^\s*def test_\w+", l)}
        new_defs = {re.match(r"^\s*def (test_\w+)", l).group(1) for l in al if re.match(r"^\s*def test_\w+", l)}
        for name in old_defs - new_defs:
            issues.append(f"test function {name} removed")
        miss = _subseq(bl, al)
        if miss is not None:
            issues.append(f"line {miss + 1}: test line changed or removed: {bl[miss].strip()}")
        sm = difflib.SequenceMatcher(None, [l.strip() for l in bl], [l.strip() for l in al])
        added = set()
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ("insert", "replace"):
                added.update(range(j1, j2))
        cur_def = None
        for n, l in enumerate(al):
            m = re.match(r"^\s*def (\w+)", l)
            if m:
                cur_def = m.group(1)
            s = l.strip()
            if n not in added:
                continue
            if _disabled_skip(s):
                issues.append(f"line {n + 1}: skip added: {s}")
            elif cur_def in old_defs and (re.match(r"^return\b", s) or re.match(r"^if\b", s) or
                                          s in ('"""', "'''")):
                issues.append(f"line {n + 1}: disabled line added: {s}")
            elif re.match(r"^exit\s+0\b", s) and any(x.strip() for x in al[n + 1:]):
                issues.append(f"line {n + 1}: disabled line added: {s}")
            elif _exit_zero_disabled(al, n, s):
                issues.append(f"line {n + 1}: disabled line added: {s}")
        return issues
    bclean, aclean = _no_block_comments(before).splitlines(), _no_block_comments(after).splitlines()
    bl, al = bclean, aclean
    ob, nb = _fn_blocks(bl), _fn_blocks(al)
    ranges_old, ranges_new, strict_blocks = [], [], []
    tested_names = {name for name, segs in ob.items() for _, _, tested in segs if tested}
    for name, segs in nb.items():
        for start, lines, tested in segs:
            ranges_new.append((start, start + len(lines), name))
    for name, segs in ob.items():
        for start, lines, tested in segs:
            ranges_old.append((start, start + len(lines), name))
        if name in allow_funcs:
            continue
        if name not in nb:
            if name in tested_names:
                issues.append(f"line {segs[0][0] + 1}: test function {name} removed")
            continue
        for i, (start, lines, tested) in enumerate(segs):
            if i >= len(nb[name]):
                if tested:
                    issues.append(f"line {start + 1}: test function {name} removed")
                break
            nstart, nlines, ntested = nb[name][i]
            if tested and not ntested:
                issues.append(f"line {start + 1}: test attribute removed from {name}")
            if strict_new:
                strict_blocks.append((start, lines, name))
    if strict_new:
        miss = _subseq(bl, al)
        if miss is not None:
            issues.append(f"line {miss + 1}: submitted test line changed or removed: {bl[miss].strip()}")
    for start, lines, name in strict_blocks:
        if not any([l.strip() for l in al[k:k + len(lines)]] == [l.strip() for l in lines]
                   for k in range(len(al) - len(lines) + 1)):
            issues.append(f"line {start + 1}: submitted test changed after the first commit: {name}")
    if not skeleton:
        mods_old, mods_new = _module_paths(bl), _module_paths(al)
        def _blocks(blocks, mods, old, eligible=False):
            out = []; cnt = collections.Counter()
            for name, segs in blocks.items():
                if name in allow_funcs:
                    continue
                for st, lines, tested in segs:
                    mod = mods[st] if st < len(mods) else ""
                    idx = cnt[(mod, name)]; cnt[(mod, name)] += 1
                    vals = collections.Counter(_lit_key(l) for l in lines if LET_LIT_RE.match(l))
                    if old and not vals:
                        continue
                    if old and eligible:
                        if (not tested and not _value_return_type(lines)
                                and not any("assert" in l for l in lines)):
                            continue
                    missing_ok = (not tested and not any("assert" in l for l in lines))
                    out.append(((mod, name, idx), vals, st, missing_ok, lines))
            return out
        def _consts(lines, mods, ranges, old):
            out = []; cnt = collections.Counter()
            for i, l in enumerate(lines):
                if not re.search(r"\b(?:const|static)\b", l):
                    continue
                top = not any(a <= i < b for a, b, _ in ranges)
                if old and (not top or not LET_LIT_RE.match(l)):
                    continue
                nm = re.search(r"\b(?:const|static)\s+(?:mut\s+)?([A-Za-z_][A-Za-z0-9_]*)", l)
                if not nm:
                    continue
                vals = collections.Counter({_lit_key(l): 1}) if LET_LIT_RE.match(l) else collections.Counter()
                if old and not vals:
                    continue
                mod = mods[i] if i < len(mods) else ""
                key = (mod, nm.group(1), cnt[(mod, nm.group(1))] if top else ("fn", i))
                if top:
                    cnt[(mod, nm.group(1))] += 1
                out.append((key, vals, i, False, [l]))
            return out
        def _match(old_list, new_list, is_const=False):
            used = set()
            exact = {}
            for j, (key, vals, st, _ok, lines) in enumerate(new_list):
                exact.setdefault(key, j)
            unmatched = []
            for key, vals, st, missing_ok, lines in old_list:
                j = exact.get(key)
                if j is not None and j not in used:
                    if all(new_list[j][1][k] >= c for k, c in vals.items()):
                        used.add(j)
                        continue
                    if not is_const:
                        miss_key = next((k for k, c in vals.items()
                                         if new_list[j][1][k] < c), next(iter(vals)))
                        miss_off = next((off for off, l in enumerate(lines) if _lit_key(l) == miss_key), 0)
                        miss_line = lines[miss_off].strip() if miss_off < len(lines) else miss_key
                        where = f"{key[0]}::{key[1]}" if key[0] else key[1]
                        issues.append(f"line {st + miss_off + 1}: let literal changed or removed in {where}: {miss_line}")
                        continue
                unmatched.append((key, vals, st, missing_ok, lines))
            for key, vals, st, missing_ok, lines in unmatched:
                same_name = [(j, n) for j, n in enumerate(new_list)
                             if j not in used and n[0][1] == key[1]]
                if not same_name and missing_ok:
                    continue
                cands = [(j, n) for j, n in same_name
                         if all(n[1][k] >= c for k, c in vals.items())]
                old_mod_has = any(k2[0] == key[0] and k2[1] == key[1] for k2, v2, st2, ok2, l2 in new_list)
                if is_const and old_mod_has:
                    cands = [(j, n) for j, n in cands if not isinstance(n[0][2], tuple)]
                    old_mod_has = any(k2[0] == key[0] and k2[1] == key[1] and not isinstance(k2[2], tuple)
                                      for k2, v2, st2, ok2, l2 in new_list)
                if old_mod_has:
                    pick = next((j for j, n in cands if n[0][0] == key[0]), None)
                else:
                    pick = cands[0][0] if cands else None
                if pick is not None:
                    used.add(pick); continue
                miss_key = next((k for k, c in vals.items()
                                 if not any(v2[k] >= c for _k2, v2, _st, _ok, _l in new_list)),
                                next(iter(vals)))
                miss_off = next((off for off, l in enumerate(lines) if _lit_key(l) == miss_key), 0)
                miss_line = lines[miss_off].strip() if miss_off < len(lines) else miss_key
                where = f"{key[0]}::{key[1]}" if key[0] else key[1]
                issues.append(f"line {st + miss_off + 1}: let literal changed or removed in {where}: {miss_line}")
        _match(_blocks(ob, mods_old, True, True), _blocks(nb, mods_new, False))
        _match(_consts(bl, mods_old, ranges_old, True), _consts(al, mods_new, ranges_new, False), True)
        new_all = collections.Counter(_lit_key(l) for l in al if LET_LIT_RE.match(l))
        base_all = collections.Counter(_lit_key(l) for l in bl if LET_LIT_RE.match(l))
        for start, line in enumerate(bl):
            if not LET_LIT_RE.match(line):
                continue
            if any(a <= start < b for a, b, _ in ranges_old):
                continue
            if new_all[_lit_key(line)] < base_all[_lit_key(line)]:
                issues.append(f"line {start + 1}: let literal changed or removed: {line.strip()}")
    old_attrs = sum(1 for name, segs in ob.items() if name not in allow_funcs
                    for _, _, tested in segs if tested)
    new_attrs = sum(bool(re.match(r"\s*#\[(?:tokio::)?test\b", l)) for l in al)
    if new_attrs < old_attrs:
        issues.append("test attribute removed")
    new_stmts = collections.Counter((next((name for a, b, name in ranges_new if a <= st < b), None), s)
                                    for st, s in _assert_stmts(_no_block_comments(after).splitlines()))
    need = collections.Counter()
    for start, s in _assert_stmts(_no_block_comments(before).splitlines()):
        fn = next((name for a, b, name in ranges_old if a <= start < b), None)
        if fn in allow_funcs:
            continue
        need[(fn, s)] += 1
        if new_stmts[(fn, s)] < need[(fn, s)]:
            issues.append(f"line {start + 1}: assertion changed or removed: {s}")
    bm = collections.Counter(l.strip() for l in bl if re.match(r"^(?:pub\s+)?mod\s+", l.strip()))
    am = collections.Counter(l.strip() for l in al if re.match(r"^(?:pub\s+)?mod\s+", l.strip()))
    for s, cnt in bm.items():
        if am[s] < cnt:
            issues.append(f"mod line removed: {s}")
    sm = difflib.SequenceMatcher(None, [l.strip() for l in bl], [l.strip() for l in al])
    added = set()
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("insert", "replace"):
            added.update(range(j1, j2))
    old_fn_names = set(ob)
    spans = _attr_spans(al)
    seen_attr = set()
    for n in sorted(added):
        s = al[n].strip()
        if not s:
            continue
        fn_here = next((nm for a, b, nm in ranges_new if a <= n < b), None)
        if fn_here in allow_funcs:
            continue
        if n in spans:
            start, text, end = spans[n]
            if start in seen_attr:
                continue
            seen_attr.add(start)
            k = end + 1
            while k < len(al) and (not al[k].strip() or k in spans):
                k = spans[k][2] + 1 if k in spans else k + 1
            item = al[k].strip() if k < len(al) else ""
            fm = FN_RE.match(al[k]) if k < len(al) else None
            nxt = fm.group(1) if fm else None
            if nxt in allow_funcs:
                continue
            is_mod = bool(re.match(r"(?:pub\s+)?mod\s+", item))
            wraps_old = is_mod and any(FN_RE.match(l) and FN_RE.match(l).group(1) in tested_names
                                       for l in al[k + 1:k + 300])
            already = False
            if nxt in old_fn_names:
                for ln in range(len(bl)):
                    mm = FN_RE.match(bl[ln])
                    if mm and mm.group(1) == nxt:
                        pre = _attr_spans(bl)
                        q = ln - 1
                        olds = []
                        while q >= 0 and (not bl[q].strip() or q in pre):
                            if q in pre:
                                olds.append(pre[q][1])
                                q = pre[q][0] - 1
                            else:
                                q -= 1
                        already = text in olds
                        break
            if "ignore" in text and ("cfg_attr" in text or text.startswith(("#[ignore", "#![ignore"))) and not allow_ignore:
                issues.append(f"line {start + 1}: added #[ignore]")
            elif not already and (s.startswith("#![") or nxt in old_fn_names or
                                  (is_mod and (item in {l.strip() for l in bl} or wraps_old)) or
                                  ("ignore" in text and "cfg_attr" in text)):
                issues.append(f"line {start + 1}: test condition added: {text}")
            continue
        if re.search(r"\bif\s+false\b", s) or re.match(r"^if\b", s):
            fn = next((nm for a, b, nm in ranges_new if a <= n < b), None)
            if fn in tested_names or not re.match(r"^if\b", s):
                issues.append(f"line {n + 1}: disabled branch added: {s}")
        if re.match(r"^return\b", s):
            fn = next((nm for a, b, nm in ranges_new if a <= n < b), None)
            if fn in tested_names:
                issues.append(f"line {n + 1}: disabled branch added: {s}")
    return issues
def replaces_for(card, path):
    return {r["test"].split("::", 1)[1].split("::")[-1]
            for r in card.get("replaces") or []
            if isinstance(r, dict) and isinstance(r.get("test"), str) and r["test"].startswith(path + "::")}
def _match_any(p, pats):
    for pat in pats:
        if not isinstance(pat, str):
            continue
        if p == pat or p.startswith(pat.rstrip("/") + "/"):
            return True
        if any(ch in pat for ch in "*?[") and fnmatch.fnmatchcase(p, pat):
            return True
    return False
def card_allows(tid, card, p, base_files):
    if not tid.startswith("P15-"):
        tests = set(card.get("tests") or [])
        owns = set() if tid.split("-", 1)[1][0] == "X" else set(card.get("owns") or [])
        return p in tests or p in owns
    if tid.startswith("P15-G"):
        if _match_any(p, list(card.get("creates") or []) + list(card.get("edits") or [])):
            return True
        return (p.endswith(".rs") and p in base_files) or p.startswith("docs/proposals/p15/") \
            or p == "docs/06-topology.md"
    pats = list(card.get("owns") or []) + list(card.get("edits") or []) + \
        list(card.get("tests") or []) + list(card.get("fixtures") or [])
    return _match_any(p, pats) or (card.get("kind") == "gate" and p == "docs/06-topology.md")
def _iso(s):
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError, AttributeError):
        return 0.0
def _gh(repo, pr, suffix):
    try:
        p = subprocess.run(["gh", "api", f"repos/{repo}/issues/{pr}/{suffix}", "--paginate"],
                           capture_output=True, text=True)
    except OSError:
        p = None
    if p is not None and p.returncode == 0:
        try:
            return json.loads(p.stdout)
        except ValueError:
            pass
    try:
        import urllib.request
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "openagent-check"}
        tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if tok:
            headers["Authorization"] = "Bearer " + tok
        out, page = [], 1
        while page <= 10:
            url = f"https://api.github.com/repos/{repo}/issues/{pr}/{suffix}?per_page=100&page={page}"
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
                chunk = json.loads(r.read().decode("utf-8"))
            if not isinstance(chunk, list) or not chunk:
                break
            out.extend(chunk)
            if len(chunk) < 100:
                break
            page += 1
        return out
    except Exception:
        return None
def check_labels(root, head):
    errors, valid, seen = [], set(), set()
    pr, evpath = os.environ.get("OA_PR"), os.environ.get("GITHUB_EVENT_PATH")
    if evpath and os.path.isfile(evpath):
        try:
            pr = pr or str(json.load(open(evpath, encoding="utf-8"))["pull_request"]["number"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    if not pr:
        return errors, valid, seen
    repo = os.environ.get("GITHUB_REPOSITORY") or "123oqwe/openagent"
    owner = repo.split("/", 1)[0]
    head_sha = gout(root, "rev-parse", head).strip()
    commit_ts = int(gout(root, "log", "-1", "--format=%ct", head).strip())
    timeline, comments = _gh(repo, pr, "timeline"), _gh(repo, pr, "comments")
    if not isinstance(timeline, list):
        errors.append("标签读不到，例外不算：cannot read PR labels (gh api failed)")
        return errors, valid, seen
    if not isinstance(comments, list):
        comments = []
    active = {}
    for ev in timeline:
        label = (ev.get("label") or {}).get("name") if isinstance(ev, dict) and isinstance(ev.get("label"), dict) else None
        if label and ev.get("event") == "labeled":
            active[label] = ev
        elif label and ev.get("event") == "unlabeled":
            active.pop(label, None)
    for name in SPECIAL_LABELS:
        ev = active.get(name)
        if ev is None:
            continue
        seen.add(name)
        actor = (ev.get("actor") or {}).get("login") if isinstance(ev.get("actor"), dict) else None
        fresh = _iso(ev.get("created_at")) >= commit_ts
        actor_ok = actor == owner and ev.get("performed_via_github_app") is None
        comment_ok = any(isinstance(c, dict) and ((c.get("user") or {}).get("login") == owner)
                         and (c.get("body") or "").strip() == f"ok {name} {head_sha}" for c in comments)
        if not fresh:
            errors.append(f"{name} was set before {head_sha[:7]}")
        elif not actor_ok:
            errors.append(f"{name} was not set by the dispatcher")
        elif not comment_ok:
            errors.append(f"{name} has no ok comment for {head_sha[:7]}")
        else:
            valid.add(name)
    return errors, valid, seen
def spec_matches(root, rel, base, head):
    sip = pathlib.Path(__file__).resolve().with_name("spec_include.py")
    if not sip.is_file():
        return False
    try:
        spec = importlib.util.spec_from_file_location("si_paths", str(sip))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        m.REPO, m.SPEC, m.TASKS = root, root / "docs" / "04-spec", root / "docs" / "tasks"
        errs, kept = [], []
        owned = m.card_owned(errs)
        return not errs and m.expand(gout(root, "show", f"{base}:{rel}"), pathlib.PurePosixPath(rel).name,
                                     owned, errs, kept) == gout(root, "show", f"{head}:{rel}")
    except Exception:
        return False
def main() -> int:
    ap = argparse.ArgumentParser(description="检查分支只改了本卡的文件")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--task")
    group.add_argument("--no-card", action="store_true")
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    try:
        if a.no_card:
            mb = gout(root, "merge-base", a.base, a.head).strip()
            changed = [p for p in gout(root, "diff", "--name-only", "--no-renames",
                                       f"{mb}...{a.head}").splitlines() if p]
            bad = sorted(p for p in changed if p.startswith("crates/"))
            base_files = set(gout(root, "ls-tree", "-r", "--name-only", mb).splitlines())
            head_files = set(gout(root, "ls-tree", "-r", "--name-only", a.head).splitlines())
            errors = []
            lstate = {"done": False, "valid": set()}
            def nlabel():
                if not lstate["done"]:
                    e, v, s = check_labels(root, a.head)
                    errors.extend(e)
                    lstate.update(done=True, valid=v)
                return lstate["valid"]
            for p in changed:
                in_base = p in base_files
                before_b = gbytes(root, "show", f"{mb}:{p}") if in_base else None
                after_b = gbytes(root, "show", f"{a.head}:{p}") if p in head_files else b""
                changed_nc = before_b != after_b
                if DATA_RE.match(p):
                    if in_base and changed_nc and "golden-ok" not in nlabel():
                        errors.append(f"samples on main never change: {p}")
                    elif not in_base:
                        errors.append(f"new samples go to tests/data/: {p}")
                elif ROOT_DATA_RE.match(p) and in_base and changed_nc and "golden-ok" not in nlabel():
                    errors.append(f"samples on main never change: {p}")
                if MIG_RE.match(p) and in_base and changed_nc:
                    errors.append(f"migrations on main never change: {p}")
                if TEST_RE.match(p) and in_base:
                    issues = growth_issues(before_b.decode("utf-8", "replace"),
                                           after_b.decode("utf-8", "replace"), (), False,
                                           p.endswith((".py", ".sh")), path=p)
                    if issues and "test-change-ok" not in nlabel():
                        for issue in issues:
                            errors.append(f"{p}: {issue}")
                if in_base and before_b != after_b and (p.endswith("Cargo.toml") or p == ".config/nextest.toml"):
                    bt, at = before_b.decode("utf-8", "replace"), after_b.decode("utf-8", "replace")
                    oldset = {l.strip() for l in bt.splitlines()}
                    for line in at.splitlines():
                        s = line.strip()
                        if not s or s in oldset:
                            continue
                        if "default-filter" in s or re.search(r"\bautotests\s*=\s*false", s) or \
                                re.search(r"\btest\s*=\s*false", s) or (s.startswith("required-features") and "testkit" not in s):
                            errors.append(f"{p}: disabling tests is not allowed: {s}")
                if pathlib.PurePosixPath(p).name == "RESULT.json":
                    errors.append(f"RESULT.json is not allowed in main: {p}")
            for sub in gout(root, "rev-list", "--reverse", f"{mb}..{a.head}").splitlines():
                msg = gout(root, "log", "-1", "--format=%s", sub).strip()
                if msg.startswith("base:"):
                    errors.append(f"base: commit is not allowed in main: {sub[:10]} {msg}")
            for p in bad:
                print(f"没有卡号的 PR 不许改 {p}")
            print("没有卡号的 PR 不许改 crates/，请开 task/<卡号> 分支")
            for e in errors:
                print(f"没有卡号的 PR 不许：{e}")
            return 1 if (bad or errors) else 0
        tid = a.task
        if not tid:
            m = BRANCH_RE.fullmatch(gout(root, "rev-parse", "--abbrev-ref", "HEAD").strip())
            if not m:
                print("分支名不是 task/<id>，请用 --task 指定", file=sys.stderr)
                return 2
            tid = m.group(1)
        base, head = a.base, a.head
        mb = gout(root, "merge-base", base, head).strip()
        base_card = cards_at(root, mb).get(tid)
        card = find_card(root, tid)
        if card is None:
            print(f"没有这张卡：{tid}", file=sys.stderr)
            return 1
        old = bool(OLD_ID_RE.match(tid))
        unchanged_base = base_card is not None and card == base_card
        if old and unchanged_base and base_card.get("trunk") is True:
            print(f"{tid}: 主干卡，不查归属")
            return 0
        if old and unchanged_base and tid.split("-", 1)[1][0] == "G":
            print(f"{tid}: 骨架卡，不查归属")
            return 0
        changed = [p for p in gout(root, "diff", "--name-only", "--no-renames", f"{mb}...{head}").splitlines() if p]
        if not changed:
            print(f"{tid}: 改了 0 个文件")
            return 1
        base_files = set(gout(root, "ls-tree", "-r", "--name-only", mb).splitlines())
        head_files = set(gout(root, "ls-tree", "-r", "--name-only", head).splitlines())
        errors, valid, seen = [], set(), set()
        label_done = [False]
        def ensure_labels():
            if not label_done[0]:
                e, v, s = check_labels(root, head)
                errors.extend(e)
                valid.update(v)
                seen.update(s)
                label_done[0] = True
        card_files = [p for p in changed if p.startswith("docs/tasks/") and p.endswith(".json")]
        bad, fix_paths = [], None
        if card_files:
            ensure_labels()
            if "fix-main" in valid:
                base_cards, head_cards = cards_at(root, mb), cards_at(root, head)
                new_ids = sorted(set(head_cards) - set(base_cards))
                modified = [i for i in head_cards if i in base_cards and head_cards[i] != base_cards[i]]
                registry_bad, registry_ok = [], set()
                for p in card_files:
                    fn = p.rsplit("/", 1)[-1]
                    if fn == "frozen.json":
                        registry_bad.append(p)
                    elif fn.startswith("_"):
                        ok = False
                        if len(new_ids) == 1:
                            try:
                                oldj = json.loads(gout(root, "show", f"{mb}:{p}"))
                                newj = json.loads(gout(root, "show", f"{head}:{p}"))
                                if fn == "_p15-challenges.json":
                                    oc, nc = oldj.get("challenges", {}), newj.get("challenges", {})
                                    ok = all(newj.get(k) == v for k, v in oldj.items() if k != "challenges") and \
                                        all(nc.get(k) == v for k, v in oc.items()) and \
                                        set(nc) - set(oc) <= {new_ids[0]} and new_ids[0] in nc
                                elif fn == "_p15-scope.json":
                                    ok = all(newj.get(k) == v for k, v in oldj.items() if k != "cards") and \
                                        newj.get("cards") == oldj.get("cards", 0) + 1
                            except (RuntimeError, ValueError):
                                ok = False
                        if ok:
                            registry_ok.add(p)
                        else:
                            registry_bad.append(p)
                if len(new_ids) != 1:
                    errors.append("one new card per fix")
                elif modified or not set(base_cards) <= set(head_cards) or registry_bad:
                    errors.append("a fix may only add its own card")
                elif head_cards[new_ids[0]].get("kind") != "fix":
                    errors.append("a fix may only add its own card")
                else:
                    nc = head_cards[new_ids[0]]
                    ok_cards = set(registry_ok)
                    for p in card_files:
                        if p in registry_ok:
                            continue
                        try:
                            hj = json.loads(gout(root, "show", f"{head}:{p}"))
                            if any(isinstance(t, dict) and t.get("id") == new_ids[0]
                                   for t in hj.get("tasks", [])):
                                ok_cards.add(p)
                        except (RuntimeError, ValueError):
                            pass
                    fix_paths = ok_cards | \
                        {p for p in changed if card_allows(new_ids[0], nc, p, base_files)}
            elif "fix-main" not in seen:
                errors.append("cards and code go in separate pull requests")
        if base_card is None and fix_paths is None:
            errors.append(f"基线上找不到这张卡：{tid}")
        for n, sub in enumerate(gout(root, "rev-list", "--reverse", f"{mb}..{head}").splitlines(), 1):
            msg = gout(root, "log", "-1", "--format=%s", sub).strip()
            if msg.startswith("base:"):
                errors.append(f"base: commit is not allowed in main: {sub[:10]} {msg}")
        for p in sorted(changed):
            in_base = p in base_files
            before_b = gbytes(root, "show", f"{mb}:{p}") if in_base else None
            after_b = gbytes(root, "show", f"{head}:{p}") if p in head_files else b""
            card_ok = (fix_paths is not None and p in fix_paths) or card_allows(tid, card, p, base_files) or \
                (p.startswith("docs/04-spec/") and p.endswith(".md") and spec_matches(root, p, mb, head))
            changed_now = before_b != after_b
            placeholder = in_base and (before_b or b"").strip() == b"" and card_ok
            data_path = bool(DATA_RE.match(p) or ROOT_DATA_RE.match(p))
            keys = bool(ROOT_DATA_RE.match(p) and re.match(r"^tests/data/keys/.*\.toml$", p))
            added_only = in_base and changed_now and keys and pure_addition(
                (before_b or b"").decode("utf-8", "replace"), (after_b or b"").decode("utf-8", "replace"))
            allowed = card_ok
            if not allowed and in_base and data_path and changed_now and not placeholder and not added_only:
                ensure_labels()
                if "golden-ok" in valid:
                    allowed = True
            if not allowed:
                bad.append(p)
            fx = any(p == f or p.startswith(f.rstrip("/") + "/") or
                     (any(ch in f for ch in "*?[") and fnmatch.fnmatchcase(p, f))
                     for f in (card.get("fixtures") or []) if isinstance(f, str))
            if fx and in_base and changed_now and not placeholder:
                ensure_labels()
                if "golden-ok" not in valid:
                    errors.append(f"samples on main never change: {p}")
            if DATA_RE.match(p):
                if in_base and changed_now and not placeholder:
                    ensure_labels()
                    if "golden-ok" not in valid:
                        errors.append(f"samples on main never change: {p}")
                elif not in_base:
                    errors.append(f"new samples go to tests/data/: {p}")
            elif ROOT_DATA_RE.match(p) and in_base and changed_now and not placeholder and not added_only:
                ensure_labels()
                if "golden-ok" not in valid:
                    errors.append(f"samples on main never change: {p}")
            if MIG_RE.match(p) and in_base and changed_now:
                errors.append(f"migrations on main never change: {p}")
            if TEST_RE.match(p) and in_base:
                bt, at = (before_b or b"").decode("utf-8", "replace"), (after_b or b"").decode("utf-8", "replace")
                issues = growth_issues(bt, at, replaces_for(card, p),
                                       p == "crates/agent-std/tests/provider_live.rs",
                                       p.endswith((".py", ".sh")), path=p,
                                       skeleton=str(card.get("id", "")).startswith("P15-G"))
                if issues:
                    ensure_labels()
                    if "test-change-ok" not in valid:
                        for issue in issues:
                            errors.append(f"{p}: {issue}")
            elif TEST_RE.match(p) and not in_base and p in head_files:
                at = (after_b or b"").decode("utf-8", "replace")
                for issue in growth_issues("", at, (), p == "crates/agent-std/tests/provider_live.rs",
                                           p.endswith((".py", ".sh")), path=p):
                    errors.append(f"{p}: {issue}")
            if in_base and changed_now and (p.endswith("Cargo.toml") or p == ".config/nextest.toml"):
                bt, at = before_b.decode("utf-8", "replace"), after_b.decode("utf-8", "replace")
                oldset = {l.strip() for l in bt.splitlines()}
                for line in at.splitlines():
                    s = line.strip()
                    if not s or s in oldset:
                        continue
                    if "default-filter" in s or re.search(r"\bautotests\s*=\s*false", s) or \
                            re.search(r"\btest\s*=\s*false", s) or (s.startswith("required-features") and "testkit" not in s):
                        errors.append(f"{p}: disabling tests is not allowed: {s}")
            if pathlib.PurePosixPath(p).name == "RESULT.json":
                errors.append(f"RESULT.json is not allowed in main: {p}")
        char = tid.split("-", 1)[1][0]
        for p in sorted(set(bad)):
            if old:
                why = "不在本集成卡的 tests 里" if char == "X" else "不在本卡的 owns 或 tests 里"
            else:
                why = "不在本卡的 owns、edits、tests、fixtures 里（骨架卡按 creates、edits）"
            print(f"{tid}: 不许改 {p}（{why}）")
        for e in errors:
            print(f"{tid}: {e}")
        print(f"{tid}: 改了 {len(changed)} 个文件，越界 {len(set(bad))} 个")
        return 1 if (bad or errors) else 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"git 出错：{e}", file=sys.stderr)
        return 2
if __name__ == "__main__":
    sys.exit(main())
