#!/usr/bin/env python3
"""CI 用：检查一张任务卡的分支只改了本卡该改的文件。"""
import argparse
import ast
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
FN_RE = re.compile(r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)")
LET_LIT_RE = re.compile(
    r"^\s*(?:"
    r"let\s+(?:mut\s+)?[A-Za-z_][A-Za-z0-9_]*(?:\s*:\s*[^=;]+)?"
    r"|(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+(?:mut\s+)?[A-Za-z_][A-Za-z0-9_]*\s*:\s*[^=;]+"
    r")\s*=\s*(?:-?[0-9][0-9_]*(?:\.[0-9][0-9_]*)?(?:[eE][+-]?[0-9][0-9_]*)?(?:[A-Za-z][A-Za-z0-9_]*)?|true|false|(?:br|r)(#*)\"[^\n]*\"\1|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')\s*;\s*(?://.*)?$")

DECL_RE = re.compile(r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+(?:mut\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*:")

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

def _module_paths(lines):  # 每一行：(站在哪几层大括号里, 这几层和自己头上的 cfg, 是不是测试)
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
            buf.append(re.sub(r"[^\w\n\"]", "_", src[i:j])); i = j; continue
        buf.append(c); i += 1
    def cfgs(t, bang=""):  # `cfg_attr(甲, cfg(乙))` 就是“不是甲，或者乙”
        t = re.sub(rf"#{bang}\[\s*cfg_attr\s*\(([^\[\]]*?),\s*cfg\s*\(([^\[\]]*?)\)\s*,?\s*\)\s*\]", rf"#{bang}[cfg(any(not(\1),\2))]".replace("\\!", "!"), t)
        return ["".join(x.split()) for x in re.findall(rf"#{bang}\[\s*cfg\s*\((.*?)\)\s*\]", t)]
    path, head, top, out = [], "", [], []
    for line in "".join(buf).split("\n"):  # 层名就是 `{` 前面那句，不带 cfg 和可见性
        text = head + line
        inner = cfgs(text, "!")  # `#![cfg]` 管它所在的那一层，写在最外面就管整个文件
        (path[-1][1] if path else top).extend(inner)
        out.append(("::".join(p for p, _ in path), (*top, *(c for _, cs in path for c in cs), *cfgs(text)),
                    bool(re.search(r"#\[(?:\w+::)*test\b", text) and re.search(r"\bfn\s", line))))
        if inner:
            head = ""; continue
        for c in line:
            if c == "{":
                name = re.sub(r"#!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]|\bpub\b(?:\s*\([^)]*\))?|\bunsafe\b", " ", head)
                path.append((" ".join(name.split()), cfgs(head))); head = ""
            elif c == "}":
                path = path[:-1]; head = ""
            elif c == ";" and head.count("[") <= head.count("]"):  # `[u8; 4]` 里的分号不算完
                head = ""
            else:
                head += c
        head += " "
    return out

def _cfg_tokenize(expr):
    return re.findall(r'"(?:\\.|[^"\\])*"|[A-Za-z0-9_]+|=|\(|\)|,', expr)

def _cfg_eval(expr, osname):
    toks = _cfg_tokenize(expr)
    if not toks:
        return True
    pos = [0]
    osname, _, arch = osname.partition("-")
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
        if t == "miri": return False
        if t == "unix": return unix
        if t == "windows": return win
        if peek() == "=":
            take()
            v = (take() or '""').strip('"')
            if t == "target_os": return v == tos
            if t == "target_family": return v == ("windows" if win else "unix")
            if t == "target_arch": return v == arch if arch else None
            if t == "target_endian": return v == "little"  # 五个目标都是小端、64 位
            if t == "target_pointer_width": return v == "64"
            if t == "target_env" and v not in ("gnu", "musl", "msvc", ""): return False
            return None
        return None
    try:
        return parse()
    except Exception:
        return None

OSES = ("linux-x86_64", "linux-aarch64", "macos-x86_64", "macos-aarch64", "windows-x86_64")  # 发布的五个目标
def _on(conds):  # 这几条 cfg 合起来，哪几个目标会编
    return [o for o in OSES if all(_cfg_eval(c, o) is not False for c in conds)]

def _never_built(lines):  # os_*.rs：哪个系统都不编的测试；一个测试都没有的文件看文件头
    where = _module_paths(lines)
    return [(w0, l.strip()) for l, (w0, conds, test) in zip(lines, where) if test and not _on(conds)] or \
        ([] if any(t for _, _, t in where) or not where else
         (lambda cs: [("", "#![cfg")] if cs and not _on(cs) else [])(
             re.findall(r"(?m)^\s*#!\[cfg\((.*?)\)\]", "\n".join(
                 l for l, w in zip(lines, where) if not w[0]), re.S)))

SKIPS = r"(?:unittest\.skip|unittest\.SkipTest|pytest\.mark\.skip|self\.skipTest\b|expectedFailure)"
def _switched_off(path, text):  # 一上来就把测试关掉的写法，交回行号（从 0 数）
    lines = text.splitlines()
    if path.endswith(".sh"):  # 头一句真的命令就是 exit 0
        for n, l in enumerate(lines):
            for s in ([] if l.strip().startswith("#") else re.split(r";|&&|\|\|", l)):
                s = s.strip()
                if s and not re.match(r"set\s+[-+]", s):
                    return {n} if re.match(r"exit(?:\s+0\b|\s*(?:$|[;#&|]|\d?[<>]))", s) else set()
        return set()
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return set()
    off, real = set(), {"pytest": "pytest", "unittest": "unittest"}  # 名字 -> 它真正是谁
    for n in ast.walk(tree):
        for a in n.names if isinstance(n, (ast.Import, ast.ImportFrom)) else []:
            full = a.name if isinstance(n, ast.Import) else f"{n.module}.{a.name}"
            if full in ("pytest", "unittest", "pytest.mark"):
                real[a.asname or a.name] = full
    def full_name(n):
        root, _, rest = ast.unparse(n).partition(".")
        return f"{real.get(root, root)}.{rest}"
    for i, n in enumerate(tree.body):  # 顶格退出：前面什么都没查，或者后面还有测试
        said = ast.unparse(n.value if isinstance(n, ast.Expr) else n.exc) if isinstance(n, ast.Expr) or isinstance(n, ast.Raise) and n.exc else ""
        if re.fullmatch(r"(?:sys\.exit|exit|quit)\((?:0|None|False)?\)|SystemExit(?:\((?:0|None|False)?\))?", said) and (
                i + 1 < len(tree.body)
                or not any(isinstance(y, (ast.Call, ast.Assert)) for x in tree.body[:i]
                           if not isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for y in ast.walk(x))):
            off.add(n.lineno - 1)
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and full_name(n.func) in ("pytest.skip", "pytest.importorskip") \
                or isinstance(n, ast.Attribute) and re.match(r"pytest\.mark\.skip|unittest\.(?:skip|SkipTest)", full_name(n)):
            off.add(n.lineno - 1)
        elif isinstance(n, ast.ImportFrom) and n.module in ("unittest", "pytest") and any(a.name.lower().startswith(("skip", "importorskip")) for a in n.names):
            off.update(k for a in n.names if a.name.lower().startswith(("skip", "importorskip"))
                       for k in range(n.lineno - 1, n.end_lineno) if re.search(rf"\b{a.name}\b", lines[k]))  # 3.9 没有 a.lineno
    return off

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
    blocks, n = {}, 0; masked = _code_mask("\n".join(lines)).splitlines()
    while n < len(lines):
        m = FN_RE.match(lines[n])
        if not m:
            n += 1
            continue
        j, depth, saw = n, 0, False
        while j < len(lines):
            c = masked[j] if j < len(masked) else ""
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
        c = text[i]; nxt = text[i + 1] if i + 1 < n else ""
        if depth:
            if c == "/" and nxt == "*": depth += 1; out.append("  "); i += 2
            elif c == "*" and nxt == "/": depth -= 1; out.append("  "); i += 2
            else: out.append("\n" if c == "\n" else " "); i += 1
            continue
        if c == "/" and nxt == "/":
            j = text.find("\n", i); j = n if j < 0 else j; out.append(text[i:j]); i = j; continue
        if c == "/" and nxt == "*": depth = 1; out.append("  "); i += 2; continue
        raw = (c == "r" and i + 1 < n and text[i + 1] in ('"', '#')) or (c == "b" and i + 1 < n and (text[i + 1] in ('"', "'") or text[i + 1] == "r"))
        if c in ('"', "'") or raw:
            j = _skip_lit(text, i); j = j if j > i else i + 1; out.append(text[i:j]); i = j; continue
        out.append(c); i += 1
    return "".join(out)
def _code_mask(text):
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i); i = n if j < 0 else j; continue
        if text.startswith("/*", i):
            depth = 1; out.append("  "); i += 2
            while i < n and depth:
                if text.startswith("/*", i): depth += 1; out.append("  "); i += 2
                elif text.startswith("*/", i): depth -= 1; out.append("  "); i += 2
                else: out.append("\n" if text[i] == "\n" else " "); i += 1
            continue
        c = text[i]; raw = (c == "r" and i + 1 < n and text[i + 1] in ('"', '#')) or (c == "b" and i + 1 < n and (text[i + 1] in ('"', "'") or text[i + 1] == "r"))
        if c in ('"', "'") or raw:
            j = _skip_lit(text, i); j = j if j > i else i + 1
            out.append(re.sub(r"[^\n]", " ", text[i:j])); i = j; continue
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
_EXCLUDED_RETURN = {"Output", "Child", "Command", "TempDir", "PathBuf", "JoinHandle"}
_RAW_DECL_RE = re.compile(r'(?ms)^[ \t]*(?:(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+(?:mut\s+)?|let\s+(?:mut\s+)?)([A-Za-z_][A-Za-z0-9_]*)\s*(?::[^=\n]+)?=\s*(?=(?:br|r)(#*)")')
_HELPER_LIT_RE = re.compile(r'(?:br|r)(#*)".*?"\1|b"(?:\\.|[^"\\])*"|"(?:\\.|[^"\\])*"|b?\'(?:\\.|[^\'\\])\'|\b(?:true|false)\b|(?<![A-Za-z0-9_])-?(?:0x[0-9a-fA-F_]+|0b[01_]+|0o[0-7_]+|[0-9][0-9_]*(?:\.[0-9_]+)?(?:[eE][+-]?[0-9_]+)?)(?:u(?:8|16|32|64|128|size)|i(?:8|16|32|64|128|size)|f(?:32|64))?(?![A-Za-z0-9_])', re.S)
def _return_excluded(lines_):
    head = " ".join(lines_); s0 = head.find("("); depth = 0; tail = head
    if s0 >= 0:
        i = s0
        while i < len(head):
            if head[i] == "(": depth += 1
            elif head[i] == ")":
                depth -= 1
                if depth == 0: tail = head[i + 1:]; break
            i += 1
    tail = tail.split("{", 1)[0]; k = tail.find("->")
    if k < 0: return True
    typ = tail[k + 2:].split(" where ", 1)[0].strip()
    return typ in ("()", "") or bool(re.search(r"\b(?:" + "|".join(_EXCLUDED_RETURN) + r")\b(?!\s*=)", typ))
def _hard_literals(lines_):
    text = _no_block_comments("\n".join(lines_)); toks = []; i = 0; n = len(text)
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i); i = n if j < 0 else j; continue
        c = text[i]; raw = (c == "r" and i + 1 < n and text[i + 1] in ('"', '#')) or (c == "b" and i + 1 < n and (text[i + 1] in ('"', "'") or (text[i + 1] == "r" and i + 2 < n and text[i + 2] in ('"', '#'))))
        if c in ('"', "'") or raw:
            j = _skip_lit(text, i); j = j if j > i else i + 1
            if not ((c in ('"', "'") and j == i + 1) or re.search(r"\.\s*expect(?:_err)?\s*\(\s*$", text[max(0, i - 80):i])): toks.append(text[i:j])
            i = j; continue
        m = _HELPER_LIT_RE.match(text, i)
        if m and not (i and text[i - 1] == "." and (i < 2 or text[i - 2] != ".") and m.group(0)[:1].isdigit()): toks.append(m.group(0)); i = m.end(); continue
        i += 1
    return toks
def _subseq_seq(old, new):
    pos = 0
    for tok in new:
        if pos < len(old) and tok == old[pos]: pos += 1
    return pos == len(old)
def _reach(start, graph, allow):
    seen = set(); stack = list(start)
    while stack:
        x = stack.pop()
        for c in graph.get(x, ()):
            if c in graph and c not in seen and c not in allow: seen.add(c); stack.append(c)
    return seen
def _helper_value_issues(ob, nb, allow_funcs, helper_funcs, mods_old, mods_new, path):
    issues = []
    def cmap(blocks):
        return {n: {m.group(1) for _, ls, _ in segs for l in ls for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", l)} for n, segs in blocks.items()}
    oc, nc = cmap(ob), cmap(nb); tests = {n for n, segs in ob.items() if any(t for _, _, t in segs)}
    active = tests - set(allow_funcs); shared = "/common/" in path or not tests
    def bymod(blocks, mods):
        out = {}
        for n, segs in blocks.items():
            for st, ls, t in segs: out.setdefault((mods[st][0] if st < len(mods) else "", n), []).append((st, ls, t))
        return out
    obm, nbm = bymod(ob, mods_old), bymod(nb, mods_new)
    def body_ok(name, mod, old_toks):
        segs = nbm.get((mod, name)) or []
        if not segs:
            for (m2, n2), ss in nbm.items():
                if n2 == name and m2 != mod: segs = ss; break
        if not segs: return False
        nt = [x for _, nl, x2 in segs if not x2 for x in _hard_literals(nl)]
        if _subseq_seq(old_toks, nt): return True
        # moved body to new helper called from the same root handled by caller
        return False
    for (mod, name), segs in obm.items():
        if name in allow_funcs or name in tests: continue
        roots = {t for t in active if name in _reach({t}, oc, allow_funcs)}
        if not roots and not shared: continue
        for st, lines_, t in segs:
            if t or _return_excluded(lines_): continue
            body = "\n".join(lines_)
            if name in helper_funcs and not re.search(r"\bassert\w*!|\bpanic!|\.unwrap_err\(", body): continue
            old_toks = _hard_literals(lines_)
            if not old_toks: continue
            if not roots:
                cand = [_hard_literals(nl) for nn, ss in nb.items() if nn not in tests for _, nl, x2 in ss if not x2 and not _return_excluded(nl)]
                cand = cand + [_hard_literals(nl) for ss in nbm.values() for _, nl, x2 in ss if not x2]
                if not any(_subseq_seq(old_toks, x) for x in cand): issues.append(f"line {st + 1}: helper literal changed or removed in {name}")
                continue
            bad = False
            for r in roots:
                nr = _reach({r}, nc, allow_funcs)
                if name in nr and body_ok(name, mod, old_toks): continue
                cand = [_hard_literals(nl) for nn in nr for _, nl, x2 in nb.get(nn, []) if not x2 and not _return_excluded(nl)]
                if not any(_subseq_seq(old_toks, x) for x in cand): bad = True
            if bad: issues.append(f"line {st + 1}: helper literal changed or removed in {name}")
    return issues
def _raw_decl_issues(bl, al, mods_old, mods_new, ob, allow_funcs, helper_funcs, needed):
    def collect(lines, mods):
        text = "\n".join(lines); out = collections.Counter(); fnr = _fn_blocks(lines)
        fr = [(st, st + len(ls), nm, tested, ls) for nm, ss in fnr.items() for st, ls, tested in ss]
        for m in _RAW_DECL_RE.finditer(text):
            ln = text[:m.start()].count("\n"); fn, tested, fls = next(((nm, tested, ls) for a, b, nm, tested, ls in fr if a <= ln < b), (None, False, []))
            j = _skip_lit(text, m.end()); val = text[m.end():j]; fbody = "\n".join(fls)
            has_a = bool(re.search(r"\bassert\w*!|\bpanic!|\.unwrap_err\(", fbody))
            if fn:
                if fn in allow_funcs: continue
                if not tested and (fn in helper_funcs and not has_a): continue
                if not tested and (fn not in needed or _return_excluded(fls)): continue
            mod = mods[ln] if ln < len(mods) else ("", (), False)
            nm = "" if fn else m.group(1)
            for o in _on(mod[1]):
                out[(o, mod[0], fn, nm, val)] += 1
        return out
    old, new = collect(bl, mods_old), collect(al, mods_new)
    issues = []
    for (o, mod, fn, name, val), c in old.items():
        if new[(o, mod, fn, name, val)] >= c: continue
        same = any(o2 == o and m2 == mod and f2 == fn and n2 == name for o2, m2, f2, n2, v2 in new)
        if not same and sum(v for (o2, m2, f2, n2, v2), v in new.items() if o2 == o and n2 == name and v2 == val) >= c: continue
        issues.append(f"raw literal changed or removed in {name or fn}: {val.splitlines()[0][:40]}")
    return issues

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
            bad = _never_built(al)
            if bad:
                return ["test condition added: #![cfg: " + "; ".join(x[1] for x in bad)]
        if not os_file and (any(t.startswith(("#![cfg(", "#![cfg_attr(")) or t.startswith("#[cfg(")
                            for _, t, _ in spans.values()) or
                         any(t.startswith(("#![cfg(", "#![cfg_attr(", "#[cfg_attr(")) for _, t, _ in spans.values())):
            return ["test condition added: #![cfg"]
        if pythonish:
            off = _switched_off(path, after)
            for n, l in enumerate(al):
                s = l.strip()
                if re.search(SKIPS, s):
                    issues.append(f"line {n + 1}: disabled line added: {s}")
                elif n in off or re.match(r"^exit\s+0\b", s) and any(x.strip() for x in al[n + 1:]):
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
        cur_def, off = None, _switched_off(path, after)
        for n, l in enumerate(al):
            m = re.match(r"^\s*def (\w+)", l)
            if m:
                cur_def = m.group(1)
            s = l.strip()
            if n not in added:
                continue
            if re.search(SKIPS, s):
                issues.append(f"line {n + 1}: skip added: {s}")
            elif cur_def in old_defs and (re.match(r"^return\b", s) or re.match(r"^if\b", s) or
                                          s in ('"""', "'''")):
                issues.append(f"line {n + 1}: disabled line added: {s}")
            elif n in off or re.match(r"^exit\s+0\b", s) and any(x.strip() for x in al[n + 1:]):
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
    if os_file:
        new_bad = [x for x in _never_built(al) if x not in set(_never_built(bl))]
        if new_bad:
            issues.append("test condition added: #[cfg: " + "; ".join(x[1] for x in new_bad))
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
        alive = lambda lines, where: collections.Counter(  # 哪个系统都不编的不算数
            _lit_key(l) for l, w in zip(lines, where) if LET_LIT_RE.match(l) and _on(w[1]))
        base_all, new_all = alive(bl, mods_old), alive(al, mods_new)
        def at(lines, where, blocks, ranges):  # 每个系统编出来的样子：(哪几层, 名字) -> 那里的值；`""` 是不管 cfg 全算
            out = {o: collections.defaultdict(collections.Counter) for o in (*OSES, "")}
            tests = {o: set() for o in (*OSES, "")}
            cert = {o: collections.defaultdict(collections.Counter) for o in (*OSES, "")}
            here = [(n, "=" + m.group(1), [l], False) for n, l in enumerate(lines)
                    if (m := DECL_RE.match(l)) and not any(a <= n < b for a, b, _ in ranges)]
            here += [(n, name, ls, tested) for name, segs in blocks.items() for n, ls, tested in segs]
            for n, name, ls, tested in sorted(here, key=lambda x: x[0]):
                for o in (*_on(where[n][1]), ""):
                    there = out[o][(where[n][0], name)]
                    there.update(_lit_key(l) for l in ls)
                    there[None] += bool(o) and all(_cfg_eval(c, o) for c in where[n][1])  # 一定会编的有几份
                    if tested:
                        tests[o].add((where[n][0], name))
                    if o and all(_cfg_eval(c, o) is True for c in where[n][1]):
                        cert[o][(where[n][0], name)].update(_lit_key(l) for l in ls)
            return out, tests, cert
        was, tests_old, cert_old = at(bl, mods_old, ob, ranges_old)
        now, tests_new, cert_new = at(al, mods_new, nb, ranges_new)
        def lost(n, name, k, is_test=False):  # 老地方的值，在每个编它的系统上都要还在
            place = (mods_old[n][0], name)
            for o in _on(mods_old[n][1]) or [""]:
                if place in now[o] and (not is_test or place in tests_new[o]):
                    scope_name = place[0]
                    twice = (name[0] != "=" and "const _:" not in scope_name and "!" not in scope_name
                             and now[o][place][None] > max(1, was[o][place][None]))  # 同名函数两份都编，编译不过
                    oc = cert_old[o][place][k]; nc = cert_new[o][place][k]
                    if oc > nc and now[o][place][None] > 0:
                        return True
                    if twice or now[o][place][k] < was[o][place][k]:
                        return True
                else:  # 搬走了：只认同名的新块；测试只认带测试属性的
                    def ok(p):
                        return (p in tests_new[o]) == is_test
                    fresh = [v for p, v in now[o].items() if p[1] == name and p not in was[o] and ok(p)]
                    if fresh:
                        if name.startswith("="):
                            if not any(v[k] >= was[o][place][k] for v in fresh):
                                return True
                        else:  # 几个同名的一起搬走，按次序一个对一个
                            gone = [p for p in was[o] if p[1] == name and p not in now[o] and (p in tests_old[o]) == is_test]
                            if fresh[min(gone.index(place) if place in gone else 0, len(fresh) - 1)][k] < was[o][place][k]:
                                return True
                    elif name[0] != "=" and not any(place in now[x] for x in OSES):  # 在别的目标上还编的，是收窄了 cfg，不是换掉；常量看总数
                        fresh = [v for p, v in now[o].items() if p[1] == name and ok(p)]
                        if fresh and fresh[0][k] < was[o][place][k]:
                            return True
            return False
        for start, line in enumerate(bl):
            if not LET_LIT_RE.match(line):
                continue
            fn = next((name for a, b, name in ranges_old if a <= start < b), None)
            if fn in allow_funcs:
                continue
            if fn is None:
                k, m = _lit_key(line), DECL_RE.match(line)
                if new_all[k] < base_all[k] or m and lost(start, "=" + m.group(1), k):
                    issues.append(f"line {start + 1}: let literal changed or removed: {line.strip()}")
                continue
            old_segs = ob.get(fn, [])
            old_lines = [l for _, lines, _ in old_segs for l in lines]
            is_test = any(tested for _, _, tested in old_segs)
            if (not is_test and not any(_value_return_type(lines) for _, lines, _ in old_segs)
                    and not any("assert" in l for l in old_lines)):
                continue
            top, mine = next((a, t) for a, ls, t in old_segs if a <= start < a + len(ls))
            if lost(top, fn, _lit_key(line), mine):
                issues.append(f"line {start + 1}: let literal changed or removed: {line.strip()}")
        tests = {n for n, segs in ob.items() if any(t for _, _, t in segs)}
        active_t = tests - set(allow_funcs)
        cm = {n: {m.group(1) for _, ls, _ in segs for l in ls for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", l)} for n, segs in ob.items()}
        needed = set().union(*[_reach({t}, cm, allow_funcs) for t in active_t]) if active_t else set()
        if not tests or "/common/" in path: needed = {n for n, ss in ob.items() if any(not t for _, _, t in ss)}
        issues.extend(_helper_value_issues(ob, nb, allow_funcs, helper_funcs, mods_old, mods_new, path))
        issues.extend(_raw_decl_issues(bl, al, mods_old, mods_new, ob, allow_funcs, helper_funcs, needed))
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
    out = set(); how = card.get("how") if isinstance(card, dict) else None
    if not isinstance(how, dict): return out
    for x in how.get("change") or []:
        if not isinstance(x, dict) or not isinstance(x.get("file"), str): continue
        f = x["file"]
        if f != path and not (f.endswith("*") and path.startswith(f[:-1])): continue
        at = x.get("at")
        if isinstance(at, str) and not at.startswith("+"):
            ms = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", at)
            if ms: out.add(ms[-1])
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
                    names = "docs/proposals/p15/how-checked.json"  # 施工单点名的登记表：只许添自己那一行
                    if names in changed and names in base_files:
                        try:
                            reg_old, reg_new = (json.loads(gout(root, "show", f"{at}:{names}")) for at in (mb, head))
                            if not isinstance(reg_old, dict) or not isinstance(reg_new, dict):
                                raise ValueError("not object")
                        except (RuntimeError, ValueError):
                            reg_old = reg_new = None
                        if reg_old is not None and {i: v for i, v in reg_new.items() if i != new_ids[0]} == reg_old:
                            fix_paths.add(names)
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
