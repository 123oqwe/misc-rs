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
    masked = _strip_comments("\n".join(lines))
    masked = re.sub(r'b?r(#*)".*?"\1|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'',
                    lambda m: re.sub(r"[^\n]", " ", m.group(0)), masked, flags=re.S).splitlines()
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
    r")\s*=\s*(?:-?[0-9][0-9_]*(?:\.[0-9][0-9_]*)?(?:[eE][+-]?[0-9][0-9_]*)?(?:[A-Za-z][A-Za-z0-9_]*)?|true|false|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')\s*;\s*(?://.*)?$")

def _lit_key(line):
    return re.sub(r";\s*(?://.*)?$", ";", line.strip())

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

def _data_return(segs, structs):
    def data(t):
        t = t.strip()
        if re.search(r"\bwhere\b", t):
            t = re.split(r"\bwhere\b", t)[0].strip()
        scalars = {"u8","u16","u32","u64","u128","usize","i8","i16","i32","i64","i128","isize","f32","f64","bool","String"}
        if t in scalars or t in ("Value", "serde_json::Value") or t in structs:
            return True
        if re.fullmatch(r"&(?:'[A-Za-z_][A-Za-z0-9_]* )?str", t):
            return True
        m = re.fullmatch(r"\[\s*(.+?)\s*;\s*[0-9_]+\s*\]", t) or re.fullmatch(r"&(?:'[A-Za-z_][A-Za-z0-9_]* )?\[\s*(.+?)\s*\]", t)
        if m:
            return data(m.group(1))
        for wrap in ("Vec", "Option"):
            if t.startswith(wrap + "<") and t.endswith(">"):
                return data(t[len(wrap) + 1:-1])
        if t.startswith("(") and t.endswith(")"):
            inner = t[1:-1].strip()
            if not inner:
                return False
            parts, depth, start = [], 0, 0
            for i, ch in enumerate(inner):
                if ch in "<([": depth += 1
                elif ch in ">)]": depth -= 1
                elif ch == "," and depth == 0:
                    parts.append(inner[start:i]); start = i + 1
            parts.append(inner[start:])
            return all(data(p) for p in parts if p.strip())
        return False
    for _, lines_, _ in segs:
        head = " ".join(lines_).split("{", 1)[0]
        m = re.search(r"->\s*(.+)$", head)
        if m and data(m.group(1)):
            return True
    return False

_RAW_START = re.compile(r'b?r(#*)"')

def _strip_comments(text):
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i)
            if j < 0:
                break
            i = j
            continue
        if text.startswith("/*", i):
            depth, i = 1, i + 2
            while i < n and depth:
                if text.startswith("/*", i):
                    depth += 1; i += 2
                elif text.startswith("*/", i):
                    depth -= 1; i += 2
                else:
                    if text[i] == "\n":
                        out.append("\n")
                    i += 1
            continue
        m = _RAW_START.match(text, i)
        if m:
            close = '"' + m.group(1)
            j = text.find(close, m.end())
            if j < 0:
                out.append(text[i:]); break
            out.append(text[i:j + len(close)])
            i = j + len(close)
            continue
        if text[i] in ('"', "'"):
            j = _skip_lit(text, i)
            out.append(text[i:j]); i = j; continue
        out.append(text[i]); i += 1
    return "".join(out)

_LIT_RE = re.compile(r'''b?r(#*)"(?s:.*?)"\1|c"(?:\\[\s\S]|[^"\\])*"|b"(?:\\[\s\S]|[^"\\])*"|"(?:\\[\s\S]|[^"\\])*"|b?'(?:\\u\{[0-9a-fA-F]+\}|\\x[0-9a-fA-F]{2}|\\[\s\S]|[^'\\])'|\b(?:true|false)\b|(?<![A-Za-z0-9_])-?(?:0x[0-9a-fA-F_]+|0b[01_]+|0o[0-7_]+|[0-9][0-9_]*(?:\.[0-9_]+)?(?:[eE][+-]?[0-9_]+)?)(?:u(?:8|16|32|64|128|size)|i(?:8|16|32|64|128|size)|f(?:32|64))?(?![A-Za-z0-9_])''')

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

def _find_close(text, open_i):
    depth = 0; j = open_i; n = len(text)
    while j < n:
        c = text[j]
        if c in ('"', "'"):
            j = _skip_lit(text, j); continue
        if (c == 'r' and j + 1 < n and text[j + 1] in ('"', '#')) or (c == 'b' and j + 1 < n and text[j + 1] in ('"', "'", 'r')):
            k = _skip_lit(text, j)
            if k > j + 1:
                j = k; continue
        if c in '([{':
            depth += 1
        elif c in ')]}':
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return n

def _top_commas(text, open_i, close_i):
    out = []; j = open_i + 1; depth = 0; n = close_i
    while j < n:
        c = text[j]
        if c in ('"', "'"):
            j = _skip_lit(text, j); continue
        if (c == 'r' and j + 1 < n and text[j + 1] in ('"', '#')) or (c == 'b' and j + 1 < n and text[j + 1] in ('"', "'", 'r')):
            k = _skip_lit(text, j)
            if k > j + 1:
                j = k; continue
        if c in '([{': depth += 1
        elif c in ')]}': depth -= 1
        elif c == ',' and depth == 0: out.append(j)
        j += 1
    return out

def _is_text_tok(tok):
    return tok[:1] in ('"', "'", 'r', 'b', 'c') and tok not in ('true', 'false')

def _explanation_mask(text):
    mask = [False] * len(text)
    def mark(a, b):
        for m in _LIT_RE.finditer(text, a, b):
            t = m.group(0)
            if _is_text_tok(t):
                for k in range(m.start(), m.end()):
                    mask[k] = True
    str_ranges = [(m.start(), m.end()) for m in _LIT_RE.finditer(text) if _is_text_tok(m.group(0))]
    def in_str(pos):
        return any(a <= pos < b for a, b in str_ranges)
    for m in re.finditer(r'(?<![A-Za-z0-9_])(?:(?:[A-Za-z_][A-Za-z0-9_]*::)*)([A-Za-z_][A-Za-z0-9_]*)!\s*\(', text):
        if in_str(m.start()):
            continue
        name = m.group(1)
        if name not in {'println', 'eprintln', 'dbg', 'panic', 'assert', 'assert_eq', 'assert_ne',
                        'debug_assert', 'debug_assert_eq', 'debug_assert_ne',
                        'log', 'info', 'warn', 'debug', 'error', 'trace'}:
            continue
        op = text.find('(', m.start())
        cl = _find_close(text, op)
        if name in {'println', 'eprintln', 'dbg', 'log', 'info', 'warn', 'debug', 'error', 'trace', 'panic'}:
            mark(op + 1, cl)
        else:
            need = 2 if name.endswith(('eq', 'ne')) else 1
            cs = _top_commas(text, op, cl)
            if len(cs) >= need:
                mark(cs[need - 1] + 1, cl)
    for m in re.finditer(r'\.(?:expect|expect_err|log)\s*\(', text):
        if in_str(m.start()):
            continue
        op = m.end() - 1
        cl = _find_close(text, op)
        mark(op + 1, cl)
    return mask

def _mask_type_array_lengths(line):
    def repl(m):
        typ = re.sub(r"(\[[^\]\n;]*;\s*)([0-9_]+)(\])",
                     lambda mm: mm.group(1) + " " * len(mm.group(2)) + mm.group(3), m.group(2))
        return m.group(1) + typ
    return re.sub(r"(\b(?:let(?:\s+mut)?|const(?:\s+mut)?|static(?:\s+mut)?)\s+[A-Za-z_][A-Za-z0-9_]*\s*:)([^=\n]*)(?==)", repl, line)

def _literal_tokens(lines):
    text = _strip_comments("\n".join(lines))
    text = "\n".join(_mask_type_array_lengths(l) for l in text.splitlines())
    mask = _explanation_mask(text)
    return [m.group(0) for m in _LIT_RE.finditer(text) if not mask[m.start()]]

def _subseq_seq(old, new):
    pos = 0
    for tok in new:
        if pos < len(old) and tok == old[pos]:
            pos += 1
    return pos == len(old)

def _freeze_issues(bl, al, ob, nb, mods_old, mods_new, allow_funcs, helper_funcs):
    issues = []
    def by_mod(blocks, mods):
        out = {}
        for name, segs in blocks.items():
            for seg in segs:
                mod = mods[seg[0]] if seg[0] < len(mods) else ""
                out.setdefault((mod, name), []).append(seg)
        return out
    old_fns, new_fns = by_mod(ob, mods_old), by_mod(nb, mods_new)
    named_ok = set()
    for (mod0, name0), segs0 in old_fns.items():
        has_a0 = any(("assert" in l or "panic!(" in l or ".unwrap_err(" in l)
                      for _, lines0, _ in segs0 for l in lines0)
        is_t0 = any(t0 for _, _, t0 in segs0)
        if name0 in helper_funcs and not is_t0 and not has_a0:
            named_ok.add(name0)
    def exempt_lines(lines_):
        raw = "\n".join(lines_)
        cleaned = _strip_comments(raw)
        def blank(m):
            t = m.group(0)
            if _is_text_tok(t):
                return re.sub(r"[^\n]", " ", t)
            return t
        cleaned = _LIT_RE.sub(blank, cleaned)
        clines = cleaned.split("\n")
        out = []; skip = 0
        for l, cl in zip(lines_, clines):
            if skip > 0:
                skip += cl.count("(") - cl.count(")")
                if skip < 0: skip = 0
                continue
            if "open::load" in cl or "open::session" in cl:
                skip = max(0, cl.count("(") - cl.count(")"))
                continue
            is_def = bool(re.match(r"\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?fn\b", cl))
            called = (not is_def) and any(re.search(r"\b" + re.escape(h) + r"\s*\(", cl) for h in named_ok)
            if called:
                skip = max(0, cl.count("(") - cl.count(")"))
                continue
            out.append(l)
        return out
    def toks(segs):
        out = []
        for _, lines_, _ in segs:
            out.extend(_literal_tokens(exempt_lines(lines_)))
        return out
    for (mod, name), segs in old_fns.items():
        if name in allow_funcs:
            continue
        is_test = any(tested for _, _, tested in segs)
        has_assert = any(("assert" in l or "panic!(" in l or ".unwrap_err(" in l)
                          for _, lines_, _ in segs for l in lines_)
        structs = set(re.findall(r"\b(?:struct|enum)\s+([A-Za-z_][A-Za-z0-9_]*)", "\n".join(bl)))
        data_ret = _data_return(segs, structs)
        new_segs = new_fns.get((mod, name), [])
        if not new_segs:
            moved = [(m, n) for (m, n), ss in new_fns.items()
                     if n == name and m != mod and ss and (m, n) not in old_fns]
            if moved:
                new_segs = new_fns[moved[0]]
        old_tokens = toks(segs)
        if not is_test:
            if not has_assert and not data_ret:
                continue
            if name in helper_funcs and not has_assert:
                continue
            if name in helper_funcs:
                old_prot = collections.Counter()
                for _, lines_, _ in segs:
                    for l in lines_:
                        t = l.strip()
                        if (re.match(r"^(?:debug_)?assert(?:_eq|_ne)?!", t)
                                or "panic!(" in t or ".unwrap_err(" in t):
                            old_prot[t] += 1
                new_lines = collections.Counter(l.strip() for _, lines_, _ in new_segs for l in lines_ if l.strip())
                for t, n in old_prot.items():
                    if new_lines[t] < n:
                        issues.append(f"line {segs[0][0] + 1}: helper assertion changed or removed in {mod or name}: {t}")
        if not new_segs:
            if is_test:
                continue
            old_names = {n for (m, n) in old_fns if m == mod}
            new_helpers = [n for (m, n), ss in new_fns.items()
                           if m == mod and n not in old_names and any(not t for _, _, t in ss)]
            if not new_helpers:
                if old_tokens and not _subseq_seq(old_tokens, _literal_tokens(al)):
                    issues.append(f"line {segs[0][0] + 1}: helper literal changed or removed in {(mod + chr(58)*2 + name) if mod else name}")
                continue
            if old_tokens and not any(_subseq_seq(old_tokens, toks(new_fns[(mod, n)])) for n in new_helpers):
                issues.append(f"line {segs[0][0] + 1}: helper literal changed or removed in {(mod + chr(58)*2 + name) if mod else name}")
            continue
        new_tokens = toks(new_segs)
        if not _subseq_seq(old_tokens, new_tokens):
            where = f"{mod}::{name}" if mod else name
            missing = next((tok for tok in old_tokens if tok not in new_tokens), old_tokens[0] if old_tokens else "")
            issues.append(f"line {segs[0][0] + 1}: literal changed or removed in {where}: {missing}")
    # top-level literals (outside functions), compared by module and order
    ranges_old = [(st, st + len(ls)) for _, segs in ob.items() for st, ls, _ in segs]
    ranges_new = [(st, st + len(ls)) for _, segs in nb.items() for st, ls, _ in segs]
    def top_tokens(lines, mods, ranges):
        out = {}
        attrs = _attr_spans(lines)
        for i, l in enumerate(lines):
            if any(a <= i < b for a, b in ranges) or i in attrs:
                continue
            mod = mods[i] if i < len(mods) else ""
            out.setdefault(mod, []).append(l)
        return {m: _literal_tokens(ls) for m, ls in out.items()}
    ot, nt = top_tokens(bl, mods_old, ranges_old), top_tokens(al, mods_new, ranges_new)
    for mod, old in ot.items():
        new = nt.get(mod, [])
        if not _subseq_seq(old, new):
            missing = next((tok for tok in old if tok not in new), old[0] if old else "")
            issues.append(f"literal changed or removed in {mod or 'top level'}: {missing}")
    return issues

def _disabled_skip(s):
    if s.strip().startswith("#"):
        return False
    return bool(re.search(r"(?:unittest\.(?:skip|skipIf|skipUnless|SkipTest)|pytest\.(?:mark\.)?skip|self\.skipTest\b|SkipTest\b|skipIf\b|skipUnless\b|expectedFailure|from\s+unittest\s+import\s+.*\bskip\b|@(?:unittest\.)?skip(?:If|Unless)?\b)", s))

def _exit_zero_disabled(lines, n, s):
    if not re.match(r"^(?:exit\s+0\b|sys\.exit\s*\(\s*0\s*\))", s):
        return False
    if s.startswith("sys.exit") and lines[n][:1] in (" ", "\t"):
        return False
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
def growth_issues(before, after, allow_funcs=(), allow_ignore=False, pythonish=False, strict_new=False, path="", skeleton=False, helper_funcs=()):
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
            if any(re.search(r"cfg\s*\(\s*(?:any\s*\(\s*\)|false)\s*\)", t) for _, t, _ in spans.values()):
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
        issues.extend(_freeze_issues(bl, al, ob, nb, mods_old, mods_new, allow_funcs, helper_funcs))
        new_all = collections.Counter(_lit_key(l) for l in al if LET_LIT_RE.match(l))
        base_all = collections.Counter(_lit_key(l) for l in bl if LET_LIT_RE.match(l))
        def _keyed(blocks, mods):
            out = {}
            for name, segs in blocks.items():
                for seg in segs:
                    mod = mods[seg[0]] if seg[0] < len(mods) else ""
                    out.setdefault((mod, name), []).append(seg)
            return out
        kold, knew = _keyed(ob, mods_old), _keyed(nb, mods_new)
        for start, line in enumerate(bl):
            if not LET_LIT_RE.match(line):
                continue
            fn = next((name for a, b, name in ranges_old if a <= start < b), None)
            if fn in allow_funcs:
                continue
            if fn is None:
                if new_all[_lit_key(line)] < base_all[_lit_key(line)]:
                    issues.append(f"line {start + 1}: let literal changed or removed: {line.strip()}")
                continue
            mod = mods_old[start] if start < len(mods_old) else ""
            old_segs = kold.get((mod, fn), [])
            old_lines = [l for _, lines, _ in old_segs for l in lines]
            is_test = any(tested for _, _, tested in old_segs)
            if fn in helper_funcs and not is_test and not any("assert" in l for l in old_lines):
                continue
            if (not is_test and not any(_value_return_type(lines) for _, lines, _ in old_segs)
                    and not any("assert" in l for l in old_lines)):
                continue
            new_segs = knew.get((mod, fn), [])
            if not new_segs:
                for (m2, n2), ss in knew.items():
                    if n2 == fn and (m2, n2) not in kold:
                        new_segs = ss; break
            if not new_segs:
                continue
            new_lines = [l for _, lines, _ in new_segs for l in lines]
            old_c = collections.Counter(_lit_key(l) for l in old_lines if LET_LIT_RE.match(l))
            new_c = collections.Counter(_lit_key(l) for l in new_lines if LET_LIT_RE.match(l))
            k = _lit_key(line)
            if old_c[k] > new_c[k] and not any(x.startswith(f"line {start + 1}:") for x in issues):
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
        if _no_block_comments(s) != s:
            issues.append(f"line {n + 1}: comment block added: {s}")
    return issues
def replaces_for(card, path):
    return {r["test"].split("::", 1)[1].split("::")[-1]
            for r in card.get("replaces") or []
            if isinstance(r, dict) and isinstance(r.get("test"), str) and r["test"].startswith(path + "::")}
def scaffold_for(card, path):
    out = set()
    how = card.get("how") if isinstance(card, dict) else None
    if not isinstance(how, dict):
        return out
    for x in how.get("change") or []:
        if not isinstance(x, dict) or not isinstance(x.get("file"), str):
            continue
        f = x["file"]
        if f != path and not (f.endswith("*") and path.startswith(f[:-1])):
            continue
        at = x.get("at")
        if isinstance(at, str) and not at.startswith("+"):
            ms = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", at)
            if ms:
                out.add(ms[-1])
    return out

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
                                       skeleton=str(card.get("id", "")).startswith("P15-G"),
                                       helper_funcs=scaffold_for(card, p))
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
