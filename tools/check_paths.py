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
import itertools
import re
import runpy
import shlex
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
    r")\s*=\s*(?:-?[0-9][0-9_]*(?:\.[0-9][0-9_]*)?(?:[eE][+-]?[0-9][0-9_]*)?(?:[A-Za-z][A-Za-z0-9_]*)?|true|false|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')\s*;\s*(?://.*)?$")

DECL_RE = re.compile(r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+(?:mut\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*:")

def _lit_key(line):
    m = re.match(r"""((?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])[^']{0,8}'|'(?=\w)|[^"'])*?);\s*(?://.*)?$""", line.strip())
    return m[1] + ";" if m else line.strip()  # 字符串里的 `; //` 不是注释

def _plain(text):  # 原始字符串、跨行的字符串都换成一行写完的普通字符串，行数不变：下面的检查只用认一种写法
    out, i, owe = [], 0, 0
    while i < len(text):
        raw = re.compile(r'b?r(#*)"').match(text, i) if i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_") else None
        if text.startswith("//", i):
            j = text.find("\n", i) if "\n" in text[i:] else len(text)
        elif text.startswith("/*", i):  # 块注释原样留着，里面的引号不算
            j, deep = i + 2, 1
            while j < len(text) and deep:
                deep += text.startswith("/*", j) - text.startswith("*/", j)
                j += 2 if text[j:j + 2] in ("/*", "*/") else 1
        elif raw:
            j = _skip_lit(text, i)
        else:
            j = max(_skip_lit(text, i), i + 1) if text[i] in "\"'" else i + 1
        part = text[i:j]
        if raw:
            part = '"' + part[raw.end() - i:len(part) - 1 - len(raw.group(1))].replace("\\", "\\\\").replace('"', '\\"') + '"'
        if len(part) > 1 and "\n" in part and not part.startswith("/*"):
            owe += part.count("\n")
            if not raw:  # 行尾的 `\` 把换行和下一行的缩进都吃掉
                part = re.sub(r"((?<!\\)(?:\\\\)*)\\\n\s*", r"\1", part)
            part = part.replace("\n", "\\n")
        out.append(part if part != "\n" else "\n" * (1 + owe)); owe = 0 if part == "\n" else owe
        i = j
    return re.sub(r'(?m)^([ \t]*(?:let|const|static|pub)\b[^\n;{"]*=)[ \t]*\n[ \t]*(b?"(?:\\.|[^"\\\n])*"[ \t]*;[^\n]*)', r"\1 \2\n", "".join(out))  # 值折到下一行的，接回来

WORD_RE = re.compile(r"""//[^\n]*|/\*.*?\*/|b?"(?:\\.|[^"\\])*"|b?'(?:\\[^']{1,8}|[^'\\])'|\w+|::|=>|\.\.|[^\s\w]""", re.S)
VALUE_RE = re.compile(r"""b?["']|\d|[A-Z]|(?:true|false|null)$""")
UNIT_IDS = itertools.count()

def _is_struct_brace(words, k):
    if not k:
        return False
    prev = words[k - 1]
    before = words[k - 2] if k >= 2 else ""
    ctl = {"!", "=>", "=", "|", ",", ";", "{", "}", "(", ")", "[", "]", ":",
           "if", "else", "while", "for", "loop", "match", "fn", "unsafe",
           "const", "async", "move", "return"}
    if prev in ctl or not (prev == ">" or prev.isidentifier()):
        return False
    if before in ("if", "while", "for", "in", "impl", "trait", "mod", "struct",
                  "enum", "union", "fn", "match"):
        return False
    j, depth = k - 2, 0
    while j >= 0 and words[j] not in (";", "{", "}", "=>"):
        w = words[j]
        if w in "([":
            if depth == 0:
                return True
            depth -= 1
        elif w in ")]":
            depth += 1
        elif depth == 0 and w in ("if", "while", "for", "match", "else", "loop"):
            return False
        j -= 1
    return True

def _words(lines):
    """函数体拆成一个个词，注释、换行、行尾逗号、`expect` 的说明不算。每个词带着它在哪几个“能整个新加”的东西里。
    能整个新加的只有两样：结构体里的新字段（同一层没有同名的、也没有 `..`），`match` 最后面的新分支。"""
    body = "\n".join(lines).partition("{")[2]
    body = re.sub(r'(\.\s*expect(?:_err)?\s*\()\s*"(?:\\.|[^"\\])*"\s*\)', r"\1)", body[:body.rfind("}")] if "}" in body else body)
    words = [w for w in WORD_RE.findall(body) if not w.startswith(("//", "/*"))]
    out, stack, pending = [], [["block", None, {}, [], False]], 0  # 每层：[哪种括号, 现在在哪个单元, 见过的字段名, 这层的单元, 宏大括号]
    for k, w in enumerate(words):
        top, after = stack[-1], words[k + 1:k + 3]
        if w in ")]}":
            shut = stack.pop() if len(stack) > 1 else top
            top = stack[-1]
            if shut[0] == "{" and (".." in shut[2] or after[:1] and after[0] in ("=", "=>", "|", "if")):  # 有 `..别的`，加字段就是盖掉它给的值；模式里加字段，认的东西就变了
                dead = set(shut[3])
                out = [(x, tuple(u for u in where if u not in dead)) for x, where in out]
        if w == "," and top[0] in ("{", "match") or w == "," and after[:1] and after[0] in ")]":
            if top[0] in ("{", "match"):
                top[1] = None
            continue
        starts = top[1] is None and k and words[k - 1] in "{,}"
        if top[0] == "{" and w == "..":
            top[2][".."] = True
        elif top[0] == "{" and starts and w.isidentifier() and w not in top[2] and not top[4] and (after[:1] == [":"] or after[:1] in ([","], ["}"])):
            top[1] = (next(UNIT_IDS), None); top[2][w] = True; top[3].append(top[1])
        elif top[0] == "match" and starts and w != "}":
            top[1] = (next(UNIT_IDS), top[2].setdefault("match", next(UNIT_IDS))); top[3].append(top[1])
        out.append((w, tuple(u for u in (s[1] for s in stack) if u)))
        if w == "match":
            pending = len(stack)
        elif w in "([{":
            arms = w == "{" and pending == len(stack)
            if arms:
                kind = "match"
            elif w == "{":
                kind = "{" if _is_struct_brace(words, k) else "block"
            else:
                kind = w
            stack.append([kind, None, {}, [], False])
            pending = 0 if arms else pending
        elif w == "}" and top[0] == "match":  # `=> { … }` 后面可以没有逗号
            top[1] = None
    return out

def _values(words):
    return [w for (w, _), (after, _) in zip(words, words[1:] + [("", ())]) if VALUE_RE.match(w) and after != "::"]

def _holds(new, old):
    """拿掉整个新加的字段和 `match` 最后面的新分支，剩下的要和原来一字不差。"""
    want, left, kept = [w for w, _ in old], list(new), set()
    units = list(dict.fromkeys(u for _, where in new for u in where))
    for u in sorted(units, key=lambda u: -u[0]):  # 从后往前拿；分支后面还有老分支的，不拿
        if u[1] in kept:
            continue
        rest = [x for x in left if u not in x[1]]
        it = iter([w for w, _ in rest])
        if all(w in it for w in want):
            left = rest
        elif u[1]:
            kept.add(u[1])
    return [w for w, _ in left] == want

def _gives_value(lines):  # 有返回值，而且不是进程、文件夹这类东西
    head = " ".join(lines).partition("{")[0]
    head = head[re.search(r"\bfn\s+\w+\s*", head).end():]
    for opened, closed in ("<>", "()"):  # 跳过 `<…>` 和参数表，里面的箭头不算
        deep = 0
        for k, c in enumerate(head if head.startswith(opened) else ""):
            deep += (c == opened) - (c == closed and head[k - 1:k + 1] != "->")
            if not deep:
                head = head[k + 1:].lstrip()
                break
    m = re.match(r"->\s*(.+?)\s*(?:\bwhere\b.*)?$", head)
    if not m or re.match(r"(?:(?:\w+::)*Result<\s*)?\(\)", m[1]):
        return False
    made = r"(?:(?:std|tokio|io|tempfile)::[\w:]*|Result<|Option<|\(|&(?:'\w+ )?)*(?:Output|Child|" + ("Command|" if re.search(r"(?:std|tokio)::process::Command", "\n".join(lines)) else "") + r"TempDir|PathBuf|Path|JoinHandle)\b"
    return not re.match(made, m[1]) or bool(re.match(r"(?:(?:\w+::)*(?:Result|Option)<\s*)*\(", m[1])) and bool(re.search(r"\b(?:[iuf]\d+|[iu]size|bool|char|str|String|Value)\b", m[1]))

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

def _module_paths(lines, raw=False):  # 每一行：(站在哪几层大括号里, 这几层和自己头上的 cfg, 是不是测试)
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
        (path[-1][1] if path else top).extend(inner); layers = (tuple if raw else "::".join)(p for p, _ in path)
        out.append((layers, (*top, *(c for _, cs in path for c in cs), *cfgs(text)),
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
            if t == "target_env":
                if v not in ("gnu", "musl", "msvc", ""): return False
                return v == {"linux": "musl", "macos": "", "windows": "msvc"}[osname]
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
def _switched_off_base(path, text):  # 一上来就把测试关掉的写法，交回行号（从 0 数）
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
    off, real = set(), {"pytest": "pytest", "unittest": "unittest", "sys": "sys", "os": "os", "builtins": "builtins"}  # 名字 -> 它真正是谁
    roots = ("pytest", "unittest", "sys", "os", "builtins")
    for n in ast.walk(tree):
        for a in n.names if isinstance(n, (ast.Import, ast.ImportFrom)) else []:
            full = a.name if isinstance(n, ast.Import) else f"{n.module}.{a.name}"
            if full.split(".")[0] in roots:
                real[a.asname or a.name] = full
    def full_name(n):
        root, _, rest = ast.unparse(n).partition(".")
        base = real.get(root, root)
        return f"{base}.{rest}" if rest else base
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                v = full_name(n.value.func if isinstance(n.value, ast.Call) else n.value)
            except Exception:
                v = ""
            if v.split(".")[0] in roots or v in ("exit", "quit"):
                real[n.targets[0].id] = v
    parents = {}
    for p in ast.walk(tree):
        for c in ast.iter_child_nodes(p):
            parents[c] = p
    def zero_args(expr):
        if not isinstance(expr, ast.Call):
            return True
        if not expr.args and not expr.keywords:
            return True
        if len(expr.args) == 1 and not expr.keywords and isinstance(expr.args[0], ast.Constant) and expr.args[0].value in (0, None, False):
            return True
        if not expr.args and len(expr.keywords) == 1 and expr.keywords[0].arg in ("code", "status") and isinstance(expr.keywords[0].value, ast.Constant) and expr.keywords[0].value.value in (0, None, False):
            return True
        return False
    EXIT_CALLS = ("sys.exit", "os._exit", "exit", "quit")
    def exit_name(expr):
        if isinstance(expr, ast.Call):
            return full_name(expr.func).rstrip(".")
        if isinstance(expr, (ast.Name, ast.Attribute)):
            return full_name(expr).rstrip(".")
        return ""
    def is_exit_name(fn):
        return fn in EXIT_CALLS or fn.rsplit(".", 1)[-1] == "SystemExit"
    def is_zero_exit(expr):
        fn = exit_name(expr)
        if not is_exit_name(fn):
            return False
        return zero_args(expr) if isinstance(expr, ast.Call) else True
    def in_test_function(node):
        cur = parents.get(node)
        while cur is not None:
            if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)) and cur.name.startswith("test_"):
                return True
            cur = parents.get(cur)
        return False
    def catches_system_exit(expr):
        if expr is None:
            return True
        if isinstance(expr, ast.Tuple):
            return any(catches_system_exit(x) for x in expr.elts)
        if isinstance(expr, (ast.Name, ast.Attribute)):
            return full_name(expr).rstrip(".").rsplit(".", 1)[-1] in ("SystemExit", "BaseException")
        return False
    def caught(node):
        child, cur = node, parents.get(node)
        while cur is not None:
            if isinstance(cur, (ast.With, ast.AsyncWith)):
                for item in cur.items:
                    ce = item.context_expr
                    if isinstance(ce, ast.Call) and full_name(ce.func).rstrip(".").rsplit(".", 1)[-1] in ("assertRaises", "assertRaisesRegex", "raises") and any(catches_system_exit(a) for a in ce.args):
                        return True
            elif isinstance(cur, ast.ExceptHandler):
                if catches_system_exit(cur.type):
                    return True
            elif isinstance(cur, (ast.Try, getattr(ast, "TryStar", ast.Try))):
                if child in cur.body and any(catches_system_exit(h.type) for h in cur.handlers):
                    return True
            child, cur = cur, parents.get(cur)
        return False
    def direct_top_call(node):
        p = parents.get(node)
        return isinstance(p, ast.Expr) and p in tree.body
    def direct_top_raise(node):
        return node in tree.body
    for i, n in enumerate(tree.body):  # 顶格退出：前面什么都没查，或者后面还有测试
        expr = n.value if isinstance(n, ast.Expr) else n.exc if isinstance(n, ast.Raise) and n.exc else None
        if expr is not None and is_zero_exit(expr) and (
                i + 1 < len(tree.body)
                or not any(isinstance(y, (ast.Call, ast.Assert)) for x in tree.body[:i]
                           if not isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for y in ast.walk(x))):
            off.add(n.lineno - 1)
    skip_names = ("pytest.skip", "pytest.importorskip", "pytest.mark.skip", "unittest.skip",
                  "unittest.skipIf", "unittest.skipUnless", "unittest.SkipTest", "unittest.case.SkipTest",
                  "unittest.expectedFailure")
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            fn = full_name(n.func).rstrip(".")
            if fn in EXIT_CALLS:
                if not direct_top_call(n) and is_zero_exit(n) and not in_test_function(n) and not caught(n):
                    off.add(n.lineno - 1)
            elif fn.startswith(skip_names) or fn == "self.skipTest":
                if fn not in ("unittest.skipTest",):
                    off.add(n.lineno - 1)
        elif isinstance(n, ast.Attribute) and re.match(r"pytest\.mark\.skip|unittest\.(?:skip|SkipTest)", full_name(n)):
            off.add(n.lineno - 1)
        elif isinstance(n, ast.ImportFrom) and (n.module or "").startswith(("unittest", "pytest", "sys")) and any(a.name.lower().startswith(("skip", "importorskip")) for a in n.names):
            off.update(k for a in n.names if a.name.lower().startswith(("skip", "importorskip"))
                       for k in range(n.lineno - 1, n.end_lineno) if re.search(rf"\b{a.name}\b", lines[k]))
        elif isinstance(n, ast.Raise) and n.exc is not None:
            fn = full_name(n.exc.func if isinstance(n.exc, ast.Call) else n.exc).rstrip(".")
            if is_exit_name(fn):
                if not direct_top_raise(n) and is_zero_exit(n.exc) and not in_test_function(n) and not caught(n):
                    off.add(n.lineno - 1)
            elif fn.startswith(skip_names):
                off.add(n.lineno - 1)
    return off

def _switched_off(path, text):
    return _switched_off_base(path, text) | _switched_off_more(path, text)

def _switched_off_more(path, text):
    if path.endswith(".sh"):
        return _switched_off_shell(text)
    return _switched_off_python(path, text)

def _shell_split_cmds(t):
    out, buf, quote, op, i = [], [], None, ";", 0
    def flush(next_op):
        nonlocal buf, op
        cmd = "".join(buf).strip()
        if cmd:
            out.append((op, cmd))
        buf, op = [], next_op
    while i < len(t):
        c = t[i]
        if quote:
            buf.append(c)
            if c == "\\" and quote == '"' and i + 1 < len(t):
                buf.append(t[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in "'\"":
            quote = c
            buf.append(c)
            i += 1
            continue
        if c == "\\" and i + 1 < len(t):
            buf += [c, t[i + 1]]
            i += 2
            continue
        if c == "#" and (i == 0 or t[i - 1].isspace() or t[i - 1] in ";|&()<>{}"):
            j = t.find("\n", i)
            i = len(t) if j < 0 else j
            continue
        if t.startswith(("&&", "||"), i):
            flush(t[i:i + 2])
            i += 2
            continue
        if c in ";\n":
            flush(";")
            i += 1
            continue
        buf.append(c)
        i += 1
    flush(";")
    return out

def _shell_first_real(t):
    parts = [(op, cmd) for op, cmd in _shell_split_cmds(t)
             if cmd and not re.match(r"^set\s+[-+]", cmd)]
    while len(parts) > 1 and parts[0][1] in ("false", "! true") and parts[1][0] == "||":
        parts = parts[1:]
    return parts[0][1] if parts else ""

def _shell_exit_stmt(cmd):
    try:
        t = shlex.split(cmd, posix=True, comments=True)
    except ValueError:
        return False
    if not t or t[0] != "exit":
        return False
    if len(t) == 1:
        return True
    if t[1] != "0":
        return False
    return all(re.match(r"^\d*[<>]", x) for x in t[2:])

def _switched_off_shell(text):
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        s0 = lines[i].strip()
        if not s0 or s0.startswith("#"):
            i += 1
            continue
        m = re.match(r"^if\s+(true|:)\s*;\s*then\b(.*)$", s0)
        if m:
            rest = m.group(2)
            first = _shell_first_real(rest) if rest.strip() else ""
            j = i + 1
            if not rest.strip():
                while j < len(lines):
                    t = lines[j].strip()
                    if not t or t.startswith("#"):
                        j += 1
                        continue
                    if re.match(r"^(?:fi\b|else\b|elif\b)", t):
                        break
                    first = _shell_first_real(t)
                    break
            if first and _shell_exit_stmt(first):
                return {i}
            if re.search(r"\bfi\b", rest):
                i += 1
                continue
            while j < len(lines) and not re.search(r"\bfi\b", lines[j]):
                j += 1
            i = j + 1
            continue
        cmd = _shell_first_real(s0)
        return {i} if cmd and _shell_exit_stmt(cmd) else set()
    return set()

def _py_scope_parts(stmts):
    imports, assigns = [], []
    def go(ss, uncertain):
        for st in ss:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(st, (ast.Import, ast.ImportFrom)):
                imports.append(st)
            elif isinstance(st, ast.Assign):
                for t in st.targets:
                    if isinstance(t, ast.Name):
                        assigns.append((st, t.id, uncertain))
            elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name) and st.value is not None:
                assigns.append((st, st.target.id, uncertain))
            else:
                for field, val in ast.iter_fields(st):
                    if isinstance(val, list) and val and all(isinstance(x, ast.stmt) for x in val):
                        go(val, True)
                    elif isinstance(val, ast.stmt):
                        go([val], True)
    go(stmts, False)
    return imports, assigns

def _py_resolve(node, env):
    if isinstance(node, ast.Call):
        return _py_resolve(node.func, env)
    if isinstance(node, ast.Name):
        return set(env.get(node.id, {node.id}))
    if isinstance(node, ast.Attribute):
        return {f"{base}.{node.attr}" for base in _py_resolve(node.value, env)}
    try:
        text_n = ast.unparse(node)
    except Exception:
        return set()
    root, _, rest = text_n.partition(".")
    bases = env.get(root, {root})
    return {b + "." + rest if rest else b for b in bases}

def _py_build_env(stmts, parent, state):
    alias_values = state["alias_values"]
    env = dict(parent)
    imports, assigns = _py_scope_parts(stmts)
    for n in imports:
        if isinstance(n, ast.Import):
            for a in n.names:
                root = a.name.split(".")[0]
                key = a.asname or root
                vals = {a.name if a.asname else root} & alias_values
                if vals:
                    env[key] = vals
                elif root in alias_values:
                    env[key] = {root}
        else:
            for a in n.names:
                full = f"{n.module}.{a.name}" if n.module else a.name
                if full in alias_values:
                    env[a.asname or a.name] = {full}
                elif n.module == "unittest" and a.name == "case":
                    env[a.asname or a.name] = {"unittest.case"}
    prev = None
    for _ in range(len(assigns) + 3):
        for node, target, uncertain in assigns:
            vals = {v for v in _py_resolve(node.value, env) if v in alias_values}
            env[target] = (set(env.get(target, set())) | vals) if uncertain else vals
        state_key = tuple((k, tuple(sorted(v))) for k, v in sorted(env.items()))
        if state_key == prev:
            break
        prev = state_key
    return env

def _py_zero_args(expr):
    if not isinstance(expr, ast.Call):
        return True
    if not expr.args and not expr.keywords:
        return True
    if (len(expr.args) == 1 and not expr.keywords and isinstance(expr.args[0], ast.Constant)
            and expr.args[0].value in (0, None, False)):
        return True
    if (not expr.args and len(expr.keywords) == 1 and expr.keywords[0].arg in ("code", "status")
            and isinstance(expr.keywords[0].value, ast.Constant)
            and expr.keywords[0].value.value in (0, None, False)):
        return True
    return False

def _py_is_exit_name(fn, exit_calls):
    return fn in exit_calls or fn.rsplit(".", 1)[-1] == "SystemExit"

def _py_is_zero_exit(expr, env, exit_calls):
    names = _py_resolve(expr.func if isinstance(expr, ast.Call) else expr, env)
    if not any(_py_is_exit_name(fn, exit_calls) for fn in names):
        return False
    return _py_zero_args(expr) if isinstance(expr, ast.Call) else True

def _py_in_test_function(node, parents):
    cur = parents.get(node)
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)) and cur.name.startswith("test_"):
            return True
        cur = parents.get(cur)
    return False

def _py_catches_system_exit(expr, env):
    if expr is None:
        return True
    if isinstance(expr, ast.Tuple):
        return any(_py_catches_system_exit(x, env) for x in expr.elts)
    return any(fn.rsplit(".", 1)[-1] in ("SystemExit", "BaseException") for fn in _py_resolve(expr, env))

def _py_caught(node, env, parents):
    child, cur = node, parents.get(node)
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)) and child in cur.body:
            return False
        if isinstance(cur, (ast.With, ast.AsyncWith)):
            for item in cur.items:
                ce = item.context_expr
                if isinstance(ce, ast.Call) and any(
                        fn.rsplit(".", 1)[-1] in ("assertRaises", "assertRaisesRegex", "raises")
                        for fn in _py_resolve(ce.func, env)) and any(
                            _py_catches_system_exit(a, env) for a in ce.args):
                    return True
        elif isinstance(cur, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            if child in cur.body and any(_py_catches_system_exit(h.type, env) for h in cur.handlers):
                return True
        child, cur = cur, parents.get(cur)
    return False

def _py_const_bool(n):
    if isinstance(n, ast.Constant):
        return bool(n.value)
    if isinstance(n, ast.Name) and n.id in ("True", "False", "None"):
        return n.id == "True"
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
        v = _py_const_bool(n.operand)
        return None if v is None else not v
    if isinstance(n, ast.BoolOp):
        vals = [_py_const_bool(x) for x in n.values]
        if isinstance(n.op, ast.And):
            return False if False in vals else (True if all(v is True for v in vals) else None)
        if isinstance(n.op, ast.Or):
            return True if True in vals else (False if all(v is False for v in vals) else None)
    return None

def _py_call_name(n):
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        base = _py_call_name(n.value)
        return f"{base}.{n.attr}" if base else n.attr
    return ""

def _py_disables(body):
    for st in body:
        for x in ast.walk(st):
            if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) and x.name.startswith("test_"):
                return True
            if isinstance(x, ast.ClassDef):
                if any(m.name.startswith("test_") for m in x.body
                       if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))):
                    return True
                if any(_py_call_name(b).split(".")[-1] == "TestCase" for b in x.bases):
                    return True
    return False

def _py_owner_fn(node, parents):
    cur = parents.get(node)
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return cur
        cur = parents.get(cur)
    return None

def _py_direct_top_call(node, parents, tree):
    p = parents.get(node)
    return isinstance(p, ast.Expr) and p in tree.body

def _py_matches_skip(fn, skip_names):
    if fn == "unittest.skipTest":
        return False
    return fn.startswith(skip_names) or fn == "self.skipTest"

def _py_is_decorator(n, parents):
    p = parents.get(n)
    return isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n in p.decorator_list

def _py_marker_in(node, env, skip_names):
    if isinstance(node, ast.Call) and any(_py_matches_skip(fn, skip_names) for fn in _py_resolve(node.func, env)):
        return True
    if isinstance(node, (ast.Name, ast.Attribute)) and any(
            _py_matches_skip(fn, skip_names) for fn in _py_resolve(node, env)):
        return True
    return any(_py_marker_in(c, env, skip_names) for c in ast.iter_child_nodes(node))

def _py_effective_name(node, name, parents):
    cur, fn = parents.get(node), None
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn = cur
            break
        if isinstance(cur, ast.ClassDef):
            return True
        cur = parents.get(cur)
    if fn is None:
        return True
    stack = list(fn.body)
    while stack:
        x = stack.pop()
        if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(x, ast.Global) and name in x.names:
            return True
        stack.extend(ast.iter_child_nodes(x))
    return False

def _py_analyze(n, env, state):
    parents, tree, path, off = state["parents"], state["tree"], state["path"], state["off"]
    skip_names, exit_calls = state["skip_names"], state["exit_calls"]
    if isinstance(n, ast.If):
        if (_py_owner_fn(n, parents) is None and _py_const_bool(n.test) is False
                and _py_disables(n.body)):
            off.add(n.lineno - 1)
    elif isinstance(n, ast.Assign):
        names = [t.id for t in n.targets if isinstance(t, ast.Name)]
        if "__test__" in names and _py_const_bool(n.value) is False \
                and _py_effective_name(n, "__test__", parents):
            off.add(n.lineno - 1)
        if path.rsplit("/", 1)[-1] == "conftest.py" and any(
                x in names for x in ("collect_ignore", "collect_ignore_glob")):
            v = n.value
            if (any(_py_effective_name(n, x, parents) for x in names
                    if x in ("collect_ignore", "collect_ignore_glob"))
                    and not ((isinstance(v, (ast.List, ast.Tuple, ast.Set)) and not v.elts)
                             or (isinstance(v, ast.Constant) and not v.value))):
                off.add(n.lineno - 1)
        if "pytestmark" in names and _py_marker_in(n.value, env, skip_names):
            off.add(n.lineno - 1)
    elif isinstance(n, ast.AugAssign):
        if isinstance(n.target, ast.Name) and n.target.id == "pytestmark" \
                and _py_marker_in(n.value, env, skip_names):
            off.add(n.lineno - 1)
    elif isinstance(n, ast.Call):
        names = _py_resolve(n.func, env)
        if any(fn == "os._exit" for fn in names):
            if _py_is_zero_exit(n, env, exit_calls):
                off.add(n.lineno - 1)
        elif any(fn in exit_calls for fn in names):
            if not _py_direct_top_call(n, parents, tree) \
                    and _py_is_zero_exit(n, env, exit_calls) \
                    and not _py_in_test_function(n, parents) and not _py_caught(n, env, parents):
                off.add(n.lineno - 1)
        elif any(_py_matches_skip(fn, skip_names) for fn in names):
            off.add(n.lineno - 1)
    elif isinstance(n, ast.Attribute):
        if _py_is_decorator(n, parents) and any(
                _py_matches_skip(fn, skip_names) for fn in _py_resolve(n, env)):
            off.add(n.lineno - 1)
    elif isinstance(n, ast.Name):
        if _py_is_decorator(n, parents) and any(
                _py_matches_skip(fn, skip_names) for fn in _py_resolve(n, env)):
            off.add(n.lineno - 1)
    elif isinstance(n, ast.Raise) and n.exc is not None:
        names = _py_resolve(n.exc.func if isinstance(n.exc, ast.Call) else n.exc, env)
        if any(_py_is_exit_name(fn, exit_calls) for fn in names):
            if (not (n in tree.body) and _py_is_zero_exit(n.exc, env, exit_calls)
                    and not _py_in_test_function(n, parents) and not _py_caught(n, env, parents)):
                off.add(n.lineno - 1)
        elif any(_py_matches_skip(fn, skip_names) for fn in names):
            off.add(n.lineno - 1)

def _py_visit(n, env, state):
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        for d in n.decorator_list:
            _py_visit(d, env, state)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in list(n.args.defaults) + [x for x in n.args.kw_defaults if x is not None]:
                _py_visit(d, env, state)
        if isinstance(n, ast.ClassDef):
            for b in n.bases:
                _py_visit(b, env, state)
        local = _py_build_env(n.body, env, state)
        for st in n.body:
            _py_visit(st, local, state)
        return
    _py_analyze(n, env, state)
    for c in ast.iter_child_nodes(n):
        _py_visit(c, env, state)

def _switched_off_python(path, text):
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return set()
    parents = {}
    for p in ast.walk(tree):
        for c in ast.iter_child_nodes(p):
            parents[c] = p
    skip_names = ("pytest.skip", "pytest.exit", "pytest.importorskip", "pytest.mark.skip",
                  "pytest.mark.skipif", "pytest.mark.xfail", "unittest.skip", "unittest.skipIf",
                  "unittest.skipUnless", "unittest.SkipTest", "unittest.case.SkipTest",
                  "unittest.expectedFailure")
    roots = ("pytest", "unittest", "sys", "os", "builtins", "exit", "quit", "SystemExit")
    alias_values = set(roots) | set(skip_names) | {
        "sys.exit", "os._exit", "builtins.exit", "builtins.quit", "pytest.mark",
        "unittest.case", "self.skipTest"}
    exit_calls = ("sys.exit", "os._exit", "exit", "quit", "builtins.exit", "builtins.quit")
    state = {"path": path, "parents": parents, "tree": tree, "off": set(),
             "skip_names": skip_names, "alias_values": alias_values,
             "exit_calls": exit_calls}
    init_env = {r: {r} for r in roots}
    _py_visit(tree, _py_build_env(tree.body, init_env, state), state)
    return state["off"]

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
_RUST_RAW_RE = re.compile(r'(?:b|c)?r(#*)"')
_RUST_CHAR_RE = re.compile(r"'(?:\\(?:x..|u\{[^}]*\}|.)|[^\\'\n])'")
def _rust_blank(text):
    return "".join("\n" if c == "\n" else " " for c in text)
def _rust_strip_lines(lines):
    if not lines:
        return []
    s = "\n".join(lines)
    out, i, n = [], 0, len(s)
    while i < n:
        if s.startswith("//", i):
            j = s.find("\n", i)
            if j < 0:
                j = n
            out.append(" " * (j - i)); i = j; continue
        if s.startswith("/*", i):
            depth, j = 1, i + 2
            while j < n and depth:
                if s.startswith("/*", j):
                    depth += 1; j += 2
                elif s.startswith("*/", j):
                    depth -= 1; j += 2
                else:
                    j += 1
            out.append(_rust_blank(s[i:j])); i = j; continue
        m = _RUST_RAW_RE.match(s, i)
        if m and not (i and (s[i - 1].isalnum() or s[i - 1] == "_")):
            close = '"' + m.group(1)
            j = s.find(close, m.end())
            j = n if j < 0 else j + len(close)
            out.append(_rust_blank(s[i:j])); i = j; continue
        if s[i] == '"':
            j = i + 1
            while j < n and s[j] != '"':
                j += 2 if s[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(_rust_blank(s[i:j])); i = j; continue
        m = _RUST_CHAR_RE.match(s, i)
        if m:
            out.append(" " * len(m.group(0))); i = m.end(); continue
        out.append(s[i]); i += 1
    return "".join(out).split("\n")
def _clean(line):
    line = re.sub(r'(?<![A-Za-z0-9_])(?:b|c)?r(#*)".*?"\1', '""', line)
    line = re.sub(r'"(?:\\.|[^"\\])*"', '""', line)
    line = re.sub(r"'(?:\\.|[^'\\])'", "''", line)
    return line.split("//", 1)[0]
def _fn_blocks(lines):
    blocks, clean, n = {}, _rust_strip_lines(lines), 0
    while n < len(lines):
        m = FN_RE.match(lines[n])
        if not m:
            n += 1
            continue
        j, depth, saw = n, 0, False
        while j < len(lines):
            c = clean[j]
            if not saw and ";" in re.sub(r"\[[^\]]*\]|<[^>]*>|\([^)]*\)", "", c):
                break
            depth += c.count("{") - c.count("}")
            saw = saw or "{" in c
            if saw and depth <= 0:
                break
            j += 1
        end = min(j, len(lines) - 1)
        above = next((k + 1 for k in range(n - 1, max(0, n - 4) - 1, -1) if lines[k].strip().endswith("}")), max(0, n - 4))
        tested = any(re.match(r"\s*#\[(?:tokio::)?test\b", lines[k]) for k in range(above, n))  # 上一个函数的不算
        blocks.setdefault(m.group(1), []).append((n, lines[n:end + 1], tested))
        n = end + 1
    return blocks
def _no_block_comments(text):
    out, i, n, depth = [], 0, len(text), 0
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if depth:
            if c == "/" and nxt == "*":
                depth += 1
                out.append("  ")
                i += 2
            elif c == "*" and nxt == "/":
                depth -= 1
                out.append("  ")
                i += 2
            else:
                out.append("\n" if c == "\n" else " ")
                i += 1
            continue
        if c == "/" and nxt == "/":
            j = text.find("\n", i)
            if j < 0:
                j = n
            out.append(text[i:j])
            i = j
            continue
        if c == "/" and nxt == "*":
            depth = 1
            out.append("  ")
            i += 2
            continue
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            out.append(text[i:j])
            i = j
            continue
        if c == "'" and i + 2 < n and text[i + 1] != "\\" and text[i + 2] == "'":
            out.append(text[i:i + 3])
            i += 3
            continue
        out.append(c)
        i += 1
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
_ASSERT_HEAD_RE = re.compile(r"\b(?:\w+_)?assert(?:_\w+)?\s*(?:::?\s*<[^\n]*>)?\s*[!(]")
_ASSERT_END_RE = re.compile(r"\b(?:\w+_)?assert(?:_\w+)?\s*(?:::?\s*<[^\n]*>)?\s*$")
def _assert_generic_end(lines, start):
    clean = _clean(lines[start])
    m = re.search(r"\b(?:\w+_)?assert(?:_\w+)?\s*::?\s*<", clean)
    if not m:
        return None
    depth, braces = 0, 0
    for j in range(start, len(lines)):
        c = _clean(lines[j])
        seg = c[m.end() - 1:] if j == start else c
        for k, ch in enumerate(seg):
            if braces:
                braces += (ch == "{") - (ch == "}")
            elif ch == "{":
                braces = 1
            elif ch == "<":
                depth += 1
            elif ch == ">" and not (k > 0 and seg[k - 1] == "-"):
                depth -= 1
                if depth == 0:
                    return None if j == start else j
    return None

def _assert_stmts(lines):
    out, i = [], 0
    while i < len(lines):
        start = i
        s = lines[i].strip()
        if s.startswith("//") or FN_RE.match(lines[i]):
            i += 1
            continue
        gen_end = _assert_generic_end(lines, i)
        if gen_end is not None:
            buf = [lines[k].strip() for k in range(i, gen_end + 1)]
            i = gen_end
            joined = " ".join(buf)
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            head_ok = bool(_ASSERT_HEAD_RE.search(joined))
            end_ok = bool(_ASSERT_END_RE.search(joined) and re.match(r"^\s*[!(]", nxt))
            if not (head_ok or end_ok):
                i = start + 1
                continue
            if not head_ok and i + 1 < len(lines):
                i += 1
                buf.append(lines[i].strip())
            c = " ".join(_clean(x) for x in buf)
            bal = sum(c.count(x) for x in "({[") - sum(c.count(x) for x in ")}]")
            while bal > 0 and i + 1 < len(lines):
                i += 1
                buf.append(lines[i].strip())
                c = _clean(lines[i])
                bal += sum(c.count(x) for x in "({[") - sum(c.count(x) for x in ")}]")
            out.append((start, re.sub(r"\s+", " ", " ".join(buf))))
        else:
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if not (_ASSERT_HEAD_RE.search(s) or (_ASSERT_END_RE.search(s)
                                                    and re.match(r"^\s*[!(]", nxt))):
                i += 1
                continue
            buf = [s]
            c = _clean(lines[i])
            bal = sum(c.count(x) for x in "({[") - sum(c.count(x) for x in ")}]")
            if not re.search(r"[!(]", c) and i + 1 < len(lines):
                i += 1
                buf.append(lines[i].strip())
                c = _clean(lines[i])
                bal += sum(c.count(x) for x in "({[") - sum(c.count(x) for x in ")}]")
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
def scaffold_for(card, path):  # 卡的 `how.change` 在这个文件里点了名的老函数
    out, how = set(), card.get("how") if isinstance(card, dict) else None
    for x in (how.get("change") or [] if isinstance(how, dict) else []):
        f, at = (x.get("file"), x.get("at")) if isinstance(x, dict) else (None, None)
        if isinstance(f, str) and isinstance(at, str) and fnmatch.fnmatchcase(path, f):
            for part in re.split(r"[、，,](?![^(]*\))", at):
                m = re.match(r"\s*`?(?:(?:pub(?:\([^)]*\))?|async|const|fn|unsafe)\s+)*(?:[A-Za-z_]\w*::)*([A-Za-z_]\w*)", part)
                if m and not part.strip().startswith("+"):
                    out.add(m[1])
    return out

def _helper_kind(scope):
    return (re.findall(r"\bimpl\b(?:<[^{}]*?>)?\s+(?:[^{}]*?\bfor\s+)?&?(\w+)", scope)
            or [None])[-1]

def _helper_uses(text):
    owpat = (r"\blet\s+(?:mut\s+)?(\w+)|\blet\s*\(([^)]*)\)|"
             r"\|([^|\n]*)\|" "|" r"\bfor\s+(\w+)\s+in\b")
    own = " ".join(a or b or c or d for a, b, c, d in re.findall(owpat, text))
    own = set(re.findall(r"\w+", own)) | set(re.findall(r"(\w+)\s*:(?!:)", text.partition("{")[0]))
    free = {w for w, end in re.findall(
        r"(?:(?<![\w.:])|(?<=\.\.))([A-Za-z_]\w*)\b(?!\s*:(?!:))\s*(\(|::)?", text)
        if end or w not in own}
    free |= set(re.findall(r"(?<![\w:])((?:[A-Za-z_]\w*::)+[A-Za-z_]\w*)", text))
    return free, set(re.findall(r"(?:\.|::)\s*(\w+)", text))


def _helper_near(blocks, where, noise, stop=()):
    words, tests, named = collections.defaultdict(lambda: (set(), set())), set(), collections.defaultdict(set)
    for name, segs in blocks.items():
        for n, ls, tested in segs:
            f = (where[n][0], name)
            for have, new in zip(words[f], _helper_uses(
                    noise.sub(" ", "\n".join(ls)).partition("fn " + name)[2])):
                have |= new
            named[_helper_kind(f[0]) or name].add(f)
            if f[0]:
                short = re.sub(r"(^|::)mod ", r"\1", f[0])
                named[f"{short}::{name}"].add(f)
            if tested:
                tests.add(f)
    def reach(t):
        seen, free, dot, more = {t}, set(), set(), [t]
        while more:
            for f in more:
                if f[1] not in stop:
                    free |= words[f][0]
                    dot |= words[f][1]
            more = [f for f in {f for w in free & named.keys() for f in named[w]} - seen
                    if not _helper_kind(f[0]) or " for " in f[0] or f[1] in dot]
            seen |= set(more)
        return seen - {t}
    return {t: reach(t) for t in tests}


def _helper_given(blocks, where):
    out = {o: collections.defaultdict(list) for o in (*OSES, "")}
    for name, segs in blocks.items():
        for n, ls, tested in segs:
            vals = _words(ls)
            for o in () if tested else (*_on(where[n][1]), ""):
                out[o][(where[n][0], name)] += vals
    return out


def _helper_outer(bl, ob, ranges_old, noise):
    inside = {n for a, z, _ in ranges_old for n in range(a, z)}
    top = noise.sub(" ", "\n".join(l for n, l in enumerate(bl) if n not in inside))
    outer = set()
    for m in re.finditer(r"\b\w+!\s*\w*\s*[({\[]|\b(?:const|static)\s+(?:mut\s+)?\w+\s*:[^=]*=", top):
        deep, k, ends = int(m[0][-1] != "="), m.end(), ")}]" if m[0][-1] != "=" else ""
        while k < len(top) and (deep if ends else deep or top[k] != ";"):
            deep += (top[k] in "({[") - (top[k] in ")}]")
            k += 1
        outer |= set(re.findall(r"\w+", top[m.end():k]))
    more = set(outer)
    while more:
        more = {w for n in more & ob.keys() for _, ls, _ in ob[n]
                for w in re.findall(r"\w+", noise.sub(" ", "\n".join(ls)))} - outer
        outer |= more
    return outer


def _helper_more_state(bl, ob, nb, mods_old, mods_new, ranges_old, allow_funcs, scaffold):
    noise = re.compile(r"""/\*.*?\*/|//[^\n]*|b?"(?:\\.|[^"\\])*"|b?'(?:\\[^']{1,8}|[^'\\])'""", re.S)
    near_old, near_new, direct = (_helper_near(ob, mods_old, noise),
                                  _helper_near(nb, mods_new, noise),
                                  _helper_near(ob, mods_old, noise, scaffold))
    tests = {t: [t] if t in near_new else sorted(
                 x for x in near_new if x[1] == t[1] and x not in near_old)
             for t in near_old}
    users = {(mods_old[n][0], name): set() for name, segs in ob.items() for n, _, _ in segs}
    for t, seen in near_old.items():
        for f in seen if t[1] not in allow_funcs else ():
            users[f].add(t)
    given_old, given_new = _helper_given(ob, mods_old), _helper_given(nb, mods_new)
    outer = _helper_outer(bl, ob, ranges_old, noise)
    fresh_fns = [n for n, segs in nb.items() if n not in ob and not any(t for _, _, t in segs)]
    return {"noise": noise, "ob": ob, "nb": nb, "mods_old": mods_old, "mods_new": mods_new,
            "allow_funcs": allow_funcs, "scaffold": scaffold, "near_old": near_old,
            "near_new": near_new, "direct": direct, "tests": tests, "users": users,
            "given_old": given_old, "given_new": given_new, "outer": outer,
            "fresh_fns": fresh_fns, "said_new": given_new[""]}


def _helper_extra_bad(p_extra, v_extra, old_same, used, st):
    if p_extra[0].strip().startswith("impl "):
        return False
    for t, nts in st["tests"].items():
        if t not in used:
            continue
        for nt in nts:
            if nt[0] == t[0]:
                continue
            if p_extra in st["near_new"].get(nt, set()):
                if not any(_holds(v_extra, w) for w in old_same):
                    return True
    return False


def _helper_kept_mods(used, tests, ob, nb, mo, mn):
    def lines(blocks, where, at):
        return [l for s, ls, _ in blocks.get(at[1], []) if where[s][0] == at[0] for l in ls]
    def nts(t, v):
        return (v if isinstance(v, list) else ([v] if v else [])) + \
            [(mn[s][0], n) for n, segs in nb.items() for s, _, tested in segs if tested and n == t[1]]
    return {nt[0] for t in used for nt in nts(t, tests.get(t)) if _subseq(lines(ob, mo, t), lines(nb, mn, nt)) is None}

def _helper_fresh_ok(n, o, gone_wants, used, go, gn, tests, ob, nb, mo, mn):
    fresh = [(p, v) for p, v in gn[o].items() if p[1] == n and p not in go[o]] or \
        [(p, v) for p, v in gn[o].items() if p[1] == n]
    if not fresh or not gone_wants: return False
    pick = [(p, v) for p, v in fresh if p[0] in _helper_kept_mods(used, tests, ob, nb, mo, mn)]
    fresh = pick if pick and fresh and pick[0] == fresh[0] else fresh
    return all(any(_holds(v, w) for w in gone_wants) for _, v in fresh) and \
        all(any(_holds(v, w) for _, v in fresh) for w in gone_wants)

def _helper_got(name, place, o, want, ls, used, st):
    given_old, given_new, nb = st["given_old"], st["given_new"], st["nb"]
    def body(c):
        return [x for _, l, t in nb[c] if not t for x in _words(l)]
    if place in given_new[o]:
        own = given_new[o][place]
        old_same = [v for p, v in given_old[o].items() if p[1] == name]
        extras = [(p, v) for p, v in given_new[o].items() if p[1] == name and p not in given_old[o]]
        inner = ({f[1] for t in st["near_new"] for f in st["near_new"][t]} & set(st["fresh_fns"])
                 & set(re.findall(r"\w+", " ".join(x for _, l, _ in nb[name] for x in l))))
        got = [] if any(_helper_extra_bad(p, v, old_same, used, st) for p, v in extras) else [own]
        if got:
            for c in inner:
                pat = rf"\b{c}\s*\((?:[^()]|\([^()]*\))*\)"
                rest = _words([re.sub(pat, "", "\n".join(l)) for _, l, _ in nb[name]])
                got += [body(c) + rest, rest + body(c)]
    elif name in nb:
        gone = [given_old[o][p] for p in given_old[o] if p[1] == name and p not in given_new[o]]
        got = [want] if _helper_fresh_ok(name, o, gone, used, given_old, given_new,
                                         st["tests"], st["ob"], nb, st["mods_old"], st["mods_new"]) else []
    elif used:
        got = [want]
    else:
        tail = lambda l: re.sub(r"\s+", "", " ".join(l).partition("{")[0].rpartition("->")[2])
        got = [body(c) for c in st["fresh_fns"]
               if any(tail(l) == tail(ls) for _, l, _ in nb[c])] or [want]
    return got


def _helper_used_got(name, place, want, got, used, st):
    ob, nb = st["ob"], st["nb"]
    mods_old, mods_new = st["mods_old"], st["mods_new"]
    tests, near_new, direct = st["tests"], st["near_new"], st["direct"]
    def mine(blocks, where, at):
        return [x for m, l, _ in blocks[at[1]] if where[m][0] == at[0]
                for x in _values(_words(l))]
    for t in used if got and set(_values(want)) - {"None", "Some", "Ok", "Err"} else ():
        for nt in tests[t]:
            now = near_new[nt]
            if (place in now or place not in direct[t]
                    or " for " in place[0] and not any(f[1] == name for f in now)):
                continue
            was = collections.Counter(mine(ob, mods_old, t))
            now_own = collections.Counter(mine(nb, mods_new, nt))
            if (not any(_holds(st["said_new"][f], want) for f in now)
                    and collections.Counter(_values(want)) - (now_own - was)):
                got = []
    return got


def _helper_segment(name, n, ls, tested, st, issues):
    place = (st["mods_old"][n][0], name)
    used = st["users"][place]
    if st["near_old"] and not (name in st["outer"]
            and (_helper_kind(place[0]) or name) in st["outer"]) \
            and not used and not re.match(r"\s*pub\b", ls[0]):
        return
    clean = lambda lines: st["noise"].sub(" ", "\n".join(lines))
    has_assert = lambda text: bool(re.search(r"\b(?:debug_|prop_)?assert(?:_eq|_ne|_matches)?!|\bpanic!", text))
    blocked_named = name in st["scaffold"] and (
        has_assert(clean(ls)) or any(has_assert(clean(nl)) for _, nl, _ in st["nb"].get(name, [])))
    if tested or not _gives_value(ls):
        return
    if name in st["scaffold"] and not blocked_named:
        old_lets = [l for l in ls if re.match(r"\s*let\b", l)]
        new_lets = [l for _, nl, _ in st["nb"].get(name, []) for l in nl if re.match(r"\s*let\b", l)]
        kept = collections.Counter(_values(_words(["fn x() {"] + new_lets + ["}"])))
        gone = collections.Counter(_values(_words(["fn x() {"] + old_lets + ["}"]))) - kept
        issues += [f"line {n + 1}: let literal changed or removed: {k}" for k in gone]
        return
    for o in _on(st["mods_old"][n][1]) or [""]:
        want = st["given_old"][o][place]
        if not _values(want) and not _values(st["given_new"][o].get(place, [])):
            continue
        got = _helper_got(name, place, o, want, ls, used, st)
        got = _helper_used_got(name, place, want, got, used, st)
        if not any(_holds(v, want) for v in got):
            if blocked_named:
                issues.append(f"line {n + 1}: 点了名也不行：这个帮手里有断言或 `panic!`，改它走 owner 准许")
            else:
                issues.append(
                    f"line {n + 1}: helper value changed or removed in {name}"
                    "（没点名的帮手只许给结构体加新字段、在 match 最后加新分支；要改别的，先写进卡的 how.change）")
            break


def _helper_issues_more(bl, ob, nb, mods_old, mods_new, ranges_old, allow_funcs, scaffold):
    st = _helper_more_state(bl, ob, nb, mods_old, mods_new, ranges_old, allow_funcs, scaffold)
    issues = []
    for name, segs in ob.items():
        if name in allow_funcs:
            continue
        for n, ls, tested in segs:
            _helper_segment(name, n, ls, tested, st, issues)
    return issues

def _helper_issues(bl, ob, nb, mods_old, mods_new, ranges_old, allow_funcs, scaffold):
    issues = []
    # 帮手函数直接返回的值（#389）：谁在叫它，按名字往上找到测试。一个函数记成 (站在哪几层, 名字)
    kind = lambda scope: (re.findall(r"\bimpl\b(?:<[^{}]*?>)?\s+(?:[^{}]*?\bfor\s+)?&?(\w+)", scope) or [None])[-1]
    noise = re.compile(r"""/\*.*?\*/|//[^\n]*|b?"(?:\\.|[^"\\])*"|b?'(?:\\[^']{1,8}|[^'\\])'""", re.S)
    def uses(text):  # 点到的函数和类型，还有 `.x`、`::x` 点到的方法；和帮手同名的局部变量、字段名不算
        own = " ".join(a or b or c or d for a, b, c, d in re.findall(r"\blet\s+(?:mut\s+)?(\w+)|\blet\s*\(([^)]*)\)|\|([^|\n]*)\||\bfor\s+(\w+)\s+in\b", text))
        own = set(re.findall(r"\w+", own)) | set(re.findall(r"(\w+)\s*:(?!:)", text.partition("{")[0]))
        free = {w for w, end in re.findall(r"(?:(?<![\w.])|(?<=\.\.))([A-Za-z_]\w*)\b(?!\s*:(?!:))\s*(\(|::)?", text) if end or w not in own}
        return free, set(re.findall(r"(?:\.|::)\s*(\w+)", text))
    def near(blocks, where, stop=()):  # 每条测试 -> 它一路叫到的函数；`stop` 里的不往下找
        words, tests, named = collections.defaultdict(lambda: (set(), set())), set(), collections.defaultdict(set)
        for name, segs in blocks.items():
            for n, ls, tested in segs:
                f = (where[n][0], name)
                for have, new in zip(words[f], uses(noise.sub(" ", "\n".join(ls)).partition("fn " + name)[2])):
                    have |= new
                named[kind(f[0]) or name].add(f)
                if tested:
                    tests.add(f)
        def reach(t):  # 用了一个假东西，就算叫了它照接口写的方法；它自己的方法要点到名字
            seen, free, dot, more = {t}, set(), set(), [t]
            while more:
                for f in more:
                    if f[1] not in stop:
                        free |= words[f][0]; dot |= words[f][1]
                more = [f for f in {f for w in free & named.keys() for f in named[w]} - seen
                        if not kind(f[0]) or " for " in f[0] or f[1] in dot]
                seen |= set(more)
            return seen - {t}
        return {t: reach(t) for t in tests}
    near_old, near_new, direct = near(ob, mods_old), near(nb, mods_new), near(ob, mods_old, scaffold)
    tests = {t: t if t in near_new else next(
        (x for x in near_new if x[1] == t[1] and x not in near_old), None)
        for t in near_old}  # 搬了家的测试按名字认
    users = {(mods_old[n][0], name): set() for name, segs in ob.items() for n, _, _ in segs}
    for t, seen in near_old.items():
        for f in seen if t[1] not in allow_funcs else ():
            users[f].add(t)
    def helpers(blocks, where):  # 每个系统编出来的帮手：(哪几层, 名字) -> 写死的值
        out = {o: collections.defaultdict(list) for o in (*OSES, "")}
        for name, segs in blocks.items():
            for n, ls, tested in segs:
                vals = _words(ls)
                for o in () if tested else (*_on(where[n][1]), ""):
                    out[o][(where[n][0], name)] += vals
        return out
    given_old, given_new = helpers(ob, mods_old), helpers(nb, mods_new)
    inside = {n for a, z, _ in ranges_old for n in range(a, z)}
    top = noise.sub(" ", "\n".join(l for n, l in enumerate(bl) if n not in inside))
    outer = set()  # 顶上的 `const`、宏里叫的，连同它们叫的；注释、字段名不算
    for m in re.finditer(r"\b\w+!\s*\w*\s*[({\[]|\b(?:const|static)\s+(?:mut\s+)?\w+\s*:[^=]*=", top):
        deep, k, ends = int(m[0][-1] != "="), m.end(), ")}]" if m[0][-1] != "=" else ""
        while k < len(top) and (deep if ends else deep or top[k] != ";"):
            deep += (top[k] in "({[") - (top[k] in ")}]"); k += 1
        outer |= set(re.findall(r"\w+", top[m.end():k]))
    more = set(outer)
    while more:
        more = {w for n in more & ob.keys() for _, ls, _ in ob[n] for w in re.findall(r"\w+", noise.sub(" ", "\n".join(ls)))} - outer
        outer |= more
    fresh_fns = [n for n, segs in nb.items() if n not in ob and not any(t for _, _, t in segs)]
    said_new = given_new[""]
    for name, segs in ob.items():
        if name in allow_funcs:
            continue
        for n, ls, tested in segs:
            place = (mods_old[n][0], name); used = users[place]
            if near_old and not (name in outer and (kind(place[0]) or name) in outer) and not used and not re.match(r"\s*pub\b", ls[0]):  # `pub` 的，别的文件会叫
                continue
            clean = lambda lines: noise.sub(" ", "\n".join(lines))
            has_assert = lambda text: bool(re.search(r"\b(?:debug_|prop_)?assert(?:_eq|_ne|_matches)?!|\bpanic!", text))
            blocked_named = name in scaffold and (has_assert(clean(ls))
                                                 or any(has_assert(clean(nl)) for _, nl, _ in nb.get(name, [])))
            if tested or not _gives_value(ls):
                continue
            if name in scaffold and not blocked_named:  # 点了名的能改，`let` 里写死的数字和文字照旧不许动
                old_lets = [l for l in ls if re.match(r"\s*let\b", l)]
                new_lets = [l for _, nl, _ in nb.get(name, []) for l in nl if re.match(r"\s*let\b", l)]
                kept = collections.Counter(_values(_words(["fn x() {"] + new_lets + ["}"])))
                gone = collections.Counter(_values(_words(["fn x() {"] + old_lets + ["}"]))) - kept
                issues += [f"line {n + 1}: let literal changed or removed: {k}" for k in gone]
                continue
            for o in _on(mods_old[n][1]) or [""]:
                want, body = given_old[o][place], lambda c: [x for _, l, t in nb[c] if not t for x in _words(l)]
                if not _values(want) and not _values(given_new[o].get(place, [])):  # 本来就没有写死的值，搬走、改名都不管；还在原处的，不许变出值来
                    continue
                if place in given_new[o]:
                    own = given_new[o][place]
                    extras = [v for p, v in given_new[o].items() if p[1] == name and p not in given_old[o]]
                    inner = {f[1] for t in near_new for f in near_new[t]} & set(fresh_fns) & set(re.findall(r"\w+", " ".join(x for _, l, _ in nb[name] for x in l)))
                    got = [own] + ([] if all(_holds(v, want) for v in extras) else [])
                    for c in inner:  # 函数体挪进了新帮手：外壳里除了叫它的那句，别的值照样要对得上
                        rest = _words([re.sub(rf"\b{c}\s*\((?:[^()]|\([^()]*\))*\)", "", "\n".join(l)) for _, l, _ in nb[name]])
                        got += [body(c) + rest, rest + body(c)]
                elif name in nb:
                    gone = [p for p in given_old[o] if p[1] == name and p not in given_new[o]]
                    new_at = [(p, v) for p, v in given_new[o].items() if p[1] == name and p not in given_old[o]] or \
                        [(p, v) for p, v in given_new[o].items() if p[1] == name]
                    pick = [(p, v) for p, v in new_at
                            if p[0] in _helper_kept_mods(used, tests, ob, nb, mods_old, mods_new)]
                    new_at = pick or new_at
                    new_vals = [v for _, v in new_at]
                    if not new_vals:
                        got = []
                    elif len(new_vals) == len(gone):
                        got = [new_vals[gone.index(place) if place in gone else 0]]
                    else:
                        got = [] if any(not _holds(v, want) for v in new_vals) else new_vals
                elif used:  # 换了名字，看下面那条
                    got = [want]
                else:  # `common/` 里的、顶上的 `const` 叫的：有返回值一样的新帮手，就当是它换了名；没有就是删了
                    tail = lambda l: re.sub(r"\s+", "", " ".join(l).partition("{")[0].rpartition("->")[2])
                    got = [body(c) for c in fresh_fns if any(tail(l) == tail(ls) for _, l, _ in nb[c])] or [want]
                for t in used if got and set(_values(want)) - {"None", "Some", "Ok", "Err"} else ():  # 每条不再叫它的测试，新叫的帮手里、或者自己新写的值里，要有原来的
                    now = tests[t] and near_new[tests[t]]
                    if now is None or place in now or place not in direct[t] or " for " in place[0] and not any(f[1] == name for f in now):  # 整个假东西都不用了，不算
                        continue
                    mine = lambda blocks, where, at: [x for m, l, _ in blocks[at[1]] if where[m][0] == at[0] for x in _values(_words(l))]
                    was, now_own = collections.Counter(mine(ob, mods_old, t)), collections.Counter(mine(nb, mods_new, tests[t]))
                    if not any(_holds(said_new[f], want) for f in now) and collections.Counter(_values(want)) - (now_own - was):
                        got = []
                if not any(_holds(v, want) for v in got):
                    if blocked_named:
                        issues.append(f"line {n + 1}: 点了名也不行：这个帮手里有断言或 `panic!`，改它走 owner 准许")
                    else:
                        issues.append(f"line {n + 1}: helper value changed or removed in {name}（没点名的帮手只许给结构体加新字段、在 match 最后加新分支；要改别的，先写进卡的 how.change）")
                    break
    return issues

SH_FN_HEAD = re.compile(r"^\s*(?:function\s+[A-Za-z_]\w*(?:\s*\(\s*\))?|[A-Za-z_]\w*\s*\(\s*\))\s*\{")


def _sh_brace_delta(line):
    depth, quote, i = 0, None, 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 2
                continue
            if c == quote:
                quote = None
        elif c == "\\":
            i += 2
            continue
        elif c in "'\"":
            quote = c
        elif c == "#":
            break
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    return depth


def _sh_top_level_lines(lines):
    out, depth = [], 0
    for i, line in enumerate(lines):
        if depth == 0:
            out.append((i, line))
            if SH_FN_HEAD.match(line):
                depth = max(0, _sh_brace_delta(line))
            continue
        depth += _sh_brace_delta(line)
        if depth <= 0:
            depth = 0
            out.append((i, line))
    return out


def _cfg_single(e):
    e = re.sub(r'("(?:\\.|[^"\\])*")|\s+', lambda m: m[1] or "", e)
    m = re.fullmatch(r"(?:all|any)\((.*)\)", e); p = _split_cfg_args(m.group(1)) if m else []
    return re.sub(r'("(?:\\.|[^"\\])*")|\s+', lambda m: m[1] or "", p[0]) if len(p) == 1 else e

def _attr_same(a, b):
    if a.replace("\n", " ") == b.replace("\n", " "): return True
    m = [re.fullmatch(r"#!?\[\s*cfg\s*\((.*)\)\s*\]", x.strip(), re.S) for x in (a, b)]
    return bool(m[0] and m[1] and _cfg_single(m[0].group(1)) == _cfg_single(m[1].group(1)))

def _sh_top_level_missing(bl, al):
    new_top = [line.strip() for _, line in _sh_top_level_lines(al)]
    pos = 0
    for i, line in _sh_top_level_lines(bl):
        target = line.strip()
        while pos < len(new_top) and new_top[pos] != target:
            pos += 1
        if pos == len(new_top):
            return i
        pos += 1
    return None


def _growth_issues_base(before, after, allow_funcs=(), allow_ignore=False, pythonish=False,
                        strict_new=False, path="", skeleton=False, scaffold=()):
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
        if path.endswith(".sh"):
            top_miss = _sh_top_level_missing(bl, al)
            if top_miss is not None and top_miss != miss:
                issues.append(f"line {top_miss + 1}: test line changed or removed: {bl[top_miss].strip()}")
        issues.extend(_py_test_function_issues(bl, al))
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
    before, after = _plain(before), _plain(after)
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
        issues += _helper_issues(bl, ob, nb, mods_old, mods_new, ranges_old, allow_funcs, scaffold)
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
                        already = any(t == text or len(ob.get(nxt, [])) == 1 and _attr_same(text, t) for t in olds)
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
    if not os_file and path.endswith(".rs"):
        issues += _new_test_cfg_issues(al, ranges_new, old_fn_names, spans, added)
    return issues

def _py_test_function_issues(bl, al):
    try:
        old_tree, new_tree = ast.parse("\n".join(bl)), ast.parse("\n".join(al))
    except (SyntaxError, ValueError):
        return []
    def blocks(tree):
        out = collections.defaultdict(list)
        def walk(body, cls, nested=False):
            for n in body:
                if isinstance(n, ast.ClassDef):
                    walk(n.body, n.name, nested or cls is not None)
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if n.name.startswith("test_"):
                        start = min([n.lineno] + [d.lineno for d in n.decorator_list]) - 1
                        out[(cls, n.name)].append((start, n.end_lineno, not nested))
                    walk(n.body, cls, True)
        walk(tree.body, None)
        return out
    old_blocks, new_blocks = blocks(old_tree), blocks(new_tree)
    issues = []
    for key, segs in old_blocks.items():
        for start, end, _ in segs:
            old_seg = bl[start:end]
            same = new_blocks.get(key)
            if same:
                if not any(_subseq(old_seg, al[s:e]) is None for s, e, _ in same):
                    issues.append(f"line {start + 1}: test line changed or removed: {old_seg[0].strip()}")
            else:
                cands = [(s, e) for (c, n), bs in new_blocks.items() if n == key[1] for s, e, d in bs if d]
                if cands and not any(_subseq(old_seg, al[s:e]) is None for s, e in cands):
                    issues.append(f"line {start + 1}: test line changed or removed: {old_seg[0].strip()}")
    return issues

def _split_cfg_args(text):
    out, cur, depth, quote = [], [], 0, None
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in ("\"", "'"):
            quote = ch
            cur.append(ch)
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            item = "".join(cur).strip()
            if item:
                out.append(item)
            cur = []
            continue
        cur.append(ch)
    item = "".join(cur).strip()
    if item:
        out.append(item)
    return out


def _new_test_cfg_issues(al, ranges_new, old_names, spans, added):
    issues = []
    seen = set()
    for start, end, name in ranges_new:
        if name in old_names or start in seen: continue
        if not any(k in added for k in range(start, end)): continue
        seen.add(start); attrs, j = [], start - 1
        while j >= 0 and (not al[j].strip() or j in spans):
            if j in spans:
                s0, text, _s1 = spans[j]
                attrs.insert(0, text)
                j = s0 - 1
            else:
                j -= 1
        joined = " ".join(attrs)
        plain_test = bool(re.search(r"#\[(?:\w+::)*test\b", joined))
        cfg_test = bool(re.search(r"cfg_attr\s*\([^\]]*\btest\b", joined))
        simple_cfgs, cfg_pairs, test_preds, multi = [], [], [], []
        for attr in attrs:
            attr = attr.strip()
            m = re.fullmatch(r"#\[cfg\((.*)\)\]", attr, re.S)
            if m:
                simple_cfgs.append(m.group(1))
                continue
            m = re.fullmatch(r"#\[cfg_attr\((.*)\)\]", attr, re.S)
            if not m:
                continue
            parts = _split_cfg_args(m.group(1))
            if not parts: continue
            pred, rest = parts[0], parts[1:]
            qs = [q.group(1) for part in rest if (q := re.fullmatch(r"cfg\s*\((.*)\)", part.strip(), re.S))]
            cfg_pairs += [(pred, q) for q in qs]
            if len(qs) >= 2: multi.append((pred, qs))
            if not plain_test and any(re.fullmatch(r"(?:\w+::)*test", p.strip()) for p in rest):
                test_preds.append(pred)
        plain_skip = not cfg_test or (simple_cfgs and all(c.replace(" ", "") == "not(test)" for c in simple_cfgs))
        if not plain_test and not test_preds and plain_skip: continue
        if not plain_test and test_preds and not any(_on([p]) for p in test_preds):
            issues.append(f"line {start + 1}: test condition added: {joined[:160]}"); continue
        if not simple_cfgs and not cfg_pairs and not test_preds: continue
        built = False
        for o in OSES:
            if not all(_cfg_eval(c, o) is not False for c in simple_cfgs):
                continue
            if not all(not (_cfg_eval(p, o) is True) or _cfg_eval(q, o) is not False
                       for p, q in cfg_pairs):
                continue
            if test_preds and not any(_cfg_eval(p, o) is not False for p in test_preds):
                continue
            built = True
            break
        if multi and not all(any(_cfg_eval(p, o) is True and all(_cfg_eval(q, o) is not False for q in qs)
                                 for o in OSES) for p, qs in multi):
            built = False
        if not built: issues.append(f"line {start + 1}: test condition added: {joined[:160]}")
    return issues




def _rust_strip_comments(text):
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j; continue
        if text.startswith("/*", i):
            start, depth, j = i, 0, i
            while j < n:
                if text.startswith("/*", j):
                    depth += 1; j += 2
                elif text.startswith("*/", j):
                    depth -= 1; j += 2
                    if depth == 0:
                        break
                else:
                    j += 1
            out.append("".join("\n" if c == "\n" else " " for c in text[start:j]))
            i = j; continue
        c = text[i]
        if c in "\"'" or (c == "r" and i + 1 < n and text[i + 1] in "\"#") or (
                c == "b" and i + 1 < n and (text[i + 1] in "\"'" or
                (text[i + 1] == "r" and i + 2 < n and text[i + 2] in "\"#"))):
            j = _skip_lit(text, i)
            if j <= i:
                j = i + 1
            out.append(text[i:j]); i = j; continue
        out.append(c); i += 1
    return "".join(out)

def _split_attr_text(text):
    b, out = "\n".join(_rust_strip_lines(text.splitlines())), []
    for m in re.finditer(r"#\s*!?\s*\[", b):
        k, d = m.end(), 1
        while k < len(b) and d: d += (b[k] == "[") - (b[k] == "]"); k += 1
        out.append(text[m.start():k])
    return out
def _external_mod_issues(before, after):
    bare = lambda s: re.sub(r'("(?:\\.|[^"\\])*")|\s+', lambda m: m[1] or "", s)  # 去掉引号外面的空白
    text_or_path = re.compile(r'(\b(?:path|doc|note|reason)\s*=\s*)?(?:r(#*)".*?"\2|"(?:\\.|[^"\\])*")', re.S)
    def sign(attr):  # 带 path 的属性整条比：别的文字说明换成空的，空白去掉。不解析，认不出的写法也比得到
        keep = bare(text_or_path.sub(lambda m: m[1] + '""' if m[1] and not m[1].strip().startswith("path")
                                     else m[0], attr)).replace("r#path=", "path=")
        keep = re.sub(r",(?=[)\]])", "", keep)
        return re.sub(r',?\bdoc=""', "", keep)
    def decls(text):
        lines = _rust_strip_comments(text).splitlines()
        mods, spans, out = _module_paths(lines), _attr_spans(lines), collections.Counter()
        for n, line in enumerate(lines):
            m = re.match(r"\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+(r#)?(\w+)\s*;", line)
            attrs, j = [], n - 1
            while m and j >= 0 and (not lines[j].strip() or j in spans):
                start, attr, _end = spans.get(j, (j, "", j))
                attrs, j = [attr, *attrs], start - 1
            if not m:
                continue
            first = re.search(r'\bpath\s*=\s*("(?:\\.|[^"\\])*")', "\n".join(attrs))  # 主干原来的判法，留着
            signs = tuple(sign(a) for x in attrs for a in _split_attr_text(x)
                          if re.search(r"\bpath\s*=", _rust_strip_lines([a])[0]))
            out[(mods[n][0], first and first.group(1), signs, (m.group(1) or "") + m.group(2))] += 1
        return out
    gone = decls(before) - decls(after)
    return [f"external mod moved or removed: mod {key[-1]};" for key in gone.elements()]

def _macro_norm(t):
    out, i, n = [], 0, len(t)
    joinable = {"::", "==", "!=", "<=", ">=", "&&", "||", "<<", ">>", "..",
                "->", "=>", "+=", "-=", "*=", "/=", "%=", "^=", "&=", "|=",
                "//", "/*", ".="}
    while i < n:
        c = t[i]
        if c.isspace():
            j = i
            while j < n and t[j].isspace():
                j += 1
            prev = out[-1][-1] if out else ""
            nxt = t[j] if j < n else ""
            if prev and nxt:
                word = bool(re.match(r"\w", prev))
                if ((word and bool(re.match(r"\w", nxt)))
                        or (word and nxt in "\"\'#") or prev + nxt in joinable):
                    out.append(" ")
            i = j
            continue
        if c in "\"'" or (c == "r" and i + 1 < n and t[i + 1] in "\"#") or (
                c == "b" and i + 1 < n and (t[i + 1] in "\"'" or
                (t[i + 1] == "r" and i + 2 < n and t[i + 2] in "\"#"))):
            j = _skip_lit(t, i)
            if j <= i:
                j = i + 1
            out.append(t[i:j])
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _macro_is_lit(code, j):
    n = len(code)
    c = code[j]
    return c in "\"'" or (c == "r" and j + 1 < n and code[j + 1] in "\"#") or (
        c == "b" and j + 1 < n and (code[j + 1] in "\"'" or
        (code[j + 1] == "r" and j + 2 < n and code[j + 2] in "\"#")))


def _macro_skip_str(code, j):
    k = _skip_lit(code, j)
    return k if k > j else j + 1


def _macro_ws(code, i, end):
    while i < end and code[i].isspace():
        i += 1
    return i


def _macro_match_pair(code, pos, end):
    opener = code[pos]
    closer = {"(": ")", "[": "]", "{": "}"}[opener]
    depth, i = 0, pos
    while i < end:
        if _macro_is_lit(code, i):
            i = _macro_skip_str(code, i)
            continue
        if code[i] == opener:
            depth += 1
        elif code[i] == closer:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def _macro_scan(code, start, end, out):
    i = start
    while i < end:
        i = _macro_ws(code, i, end)
        if i >= end:
            break
        if code.startswith(("#[", "#!["), i):
            j = i + (3 if code.startswith("#![", i) else 2)
            depth = 1
            while j < end and depth:
                if _macro_is_lit(code, j):
                    j = _macro_skip_str(code, j)
                    continue
                if code[j] == "[":
                    depth += 1
                elif code[j] == "]":
                    depth -= 1
                j += 1
            i = j if j > i else i + 1
            continue
        m = re.match(r"(?:pub(?:\s*\([^)]*\))?\s+)?mod\s+[A-Za-z_]\w*\s*\{", code[i:end])
        if m:
            brace = i + m.end() - 1
            close = _macro_match_pair(code, brace, end)
            if close is None:
                return
            _macro_scan(code, brace + 1, close, out)
            i = close + 1
            continue
        m = re.match(r"((?:::)?[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*!", code[i:end])
        if m and m.group(1) != "macro_rules":
            pos = _macro_ws(code, i + m.end(), end)
            if pos < end and code[pos] in "([{":
                close = _macro_match_pair(code, pos, end)
                if close is None:
                    return
                call = _macro_norm(code[i:close + 1])
                nxt = _macro_ws(code, close + 1, end)
                if nxt < end and code[nxt] == ";":
                    call += ";"
                    close = nxt
                out.append(call)
                i = close + 1
                continue
        j = i
        while j < end:
            if _macro_is_lit(code, j):
                j = _macro_skip_str(code, j)
                continue
            c = code[j]
            if c == "{":
                close = _macro_match_pair(code, j, end)
                j = end if close is None else close + 1
                k = _macro_ws(code, j, end)
                if k < end and code[k] == ";":
                    j = k + 1
                break
            if c == ";":
                j += 1
                break
            j += 1
        if j <= i:
            j = i + 1
        i = j


def _macro_calls(text):
    code = _rust_strip_comments(text)
    out = []
    _macro_scan(code, 0, len(code), out)
    return collections.Counter(out)


def _macro_call_issues(before, after):
    oldc, newc = _macro_calls(before), _macro_calls(after)
    issues = []
    for call, cnt in oldc.items():
        if newc[call] < cnt:
            issues.append(f"macro call changed or removed: {call}")
    return issues

def _moved_assertion_extra(bl, al, ob, nb, mods_old, mods_new, allow_funcs=()):
    issues = []
    def norm_stmt(stmt):
        t = stmt.strip()
        m = re.search(r"(?:^|[;{}]\s*)((?:\w+_)?assert(?:_\w+)?\b.*)$", t)
        if m:
            t = m.group(1)
        out, depth, quote, esc = [], 0, None, False
        for ch in t:
            out.append(ch)
            if quote:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == quote:
                    quote = None
                continue
            if ch in "\"'":
                quote = ch; continue
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth = max(0, depth - 1)
            elif ch == ";" and depth == 0:
                break
        t = "".join(out).strip()
        if t.endswith("}") and "{" not in t:
            t = t[:-1].rstrip()
        return re.sub(r"\s+", " ", t)
    def seg_stmts(seg_lines):
        prepared = []
        for line in seg_lines:
            m = re.match(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+\w+[^{]*(\{.*)$", line)
            prepared.append(" " * line.find("{") + m.group(1) if m and "{" in line else line)
        return collections.Counter(norm_stmt(s) for _, s in _assert_stmts(prepared))
    def blocks(blocks_map, mods):
        out = collections.defaultdict(list)
        for name, segs in blocks_map.items():
            for start, seg_lines, tested in segs:
                if not tested: continue
                out[name].append((mods[start][0], start, seg_stmts(seg_lines), seg_lines))
        return out
    def own_helper(p, ls):
        words = set(re.findall(r"\w+", "\n".join(ls)))
        return any(not tested and mods_new[st][0] == p and name in words and name in ob
                   for name, segs in nb.items() for st, _sl, tested in segs)
    oldb, newb = blocks(ob, mods_old), blocks(nb, mods_new)
    for name, old_segs in oldb.items():
        if name in allow_funcs:
            continue
        new_segs = newb.get(name, [])
        old_places = {p for p, _, _, _ in old_segs}; new_places = {p for p, _, _, _ in new_segs}
        gone = [(p, s, c, ls) for p, s, c, ls in old_segs if p not in new_places]
        fresh = [(p, s, c, ls) for p, s, c, ls in new_segs if p not in old_places]
        if not any(c for _, _, c, _ in gone) or not fresh:
            continue
        def covers(fc, oc): return all(fc[k] >= v for k, v in oc.items())
        for _, s, oc, _ in gone:
            if not any(covers(fc, oc) for _, _, fc, _ in fresh):
                for stmt in oc:
                    issues.append(f"line {s + 1}: assertion changed or removed: {stmt}")
        covered = False
        for p, s, fc, _ in fresh:
            if any(covers(fc, oc) if oc else not fc for _, _, oc, _ in gone):
                covered = True; continue
            if covered and any(oc and own_helper(p, ol) for _, _, oc, ol in gone):
                continue
            for stmt in fc:
                issues.append(f"line {s + 1}: assertion changed or removed: {stmt}")
            if not fc:
                issues.append(f"line {s + 1}: assertion changed or removed")
    return issues

def _header_attrs(lines, spans, start):
    attrs = []
    q = start - 1
    while q >= 0:
        s = lines[q].strip()
        if not s or s.startswith("//"):
            q -= 1
            continue
        if q not in spans:
            break
        attr_start, text, _end = spans[q]
        attrs.append(text)
        q = attr_start - 1
    return attrs


def _assert_at_place_issues(bl, al, ob, nb, mods_old, mods_new, allow_funcs):
    old_blocks = [(start, start + len(ls), name, tested)
                  for name, segs in ob.items() for start, ls, tested in segs]
    new_blocks = [(start, start + len(ls), name)
                  for name, segs in nb.items() for start, ls, _tested in segs]
    new_places = {(mods_new[start][0], name) for start, _end, name in new_blocks}
    new_by_name, new_by_place = collections.Counter(), collections.Counter()
    for st, s in _assert_stmts(al):
        blk = next(((start, name) for start, end, name in new_blocks
                    if start <= st < end), None)
        if blk is None:
            new_by_name[(None, s)] += 1
            continue
        start, name = blk
        new_by_name[(name, s)] += 1
        new_by_place[((mods_new[start][0], name), s)] += 1
    need_name, need_place = collections.Counter(), collections.Counter()
    issues = []
    for st, s in _assert_stmts(bl):
        blk = next(((start, name, tested) for start, end, name, tested in old_blocks
                    if start <= st < end), None)
        if blk is None:
            name, tested, place = None, False, None
        else:
            start, name, tested = blk
            place = (mods_old[start][0], name)
        if name in allow_funcs:
            continue
        if tested and place in new_places:
            need_place[(place, s)] += 1
            if new_by_place[(place, s)] < need_place[(place, s)]:
                issues.append(f"line {st + 1}: assertion changed or removed: {s}")
        else:
            need_name[(name, s)] += 1
            if new_by_name[(name, s)] < need_name[(name, s)]:
                issues.append(f"line {st + 1}: assertion changed or removed: {s}")
    return issues


def _should_panic_issues(bl, al, ob, nb, mods_old, mods_new, allow_funcs):
    def heads(lines, blocks):  # 每个函数头上的属性：注释、字符串抹掉的一份拿来认，只去注释的一份拿来比
        out = []
        for clean in (_rust_strip_lines(lines), _rust_strip_comments("\n".join(lines)).split("\n")):
            spans = _attr_spans(clean)
            out.append({s: "".join(_header_attrs(clean, spans, s)) for segs in blocks.values() for s, *_x in segs})
        return {s: re.sub(r"\s+", "", v) for s, v in out[0].items()}, out[1]
    (head_old, full_old), (head_new, full_new) = heads(bl, ob), heads(al, nb)
    panics = lambda head: bool(re.search(r"#\[(?:\w+::)*(?:r#)?should_panic\b", head))
    old_all = [(s, name, tested) for name, segs in ob.items() for s, _ls, tested in segs]
    new_all = [(s, name) for name, segs in nb.items() for s, _ls, _t in segs]
    old_places, issues = {(mods_old[s][0], name) for s, name, _t in old_all}, []
    for start, name, tested in old_all:
        tested = tested or re.search(r"#\[(?:\w+::)*(?:r#)?test\b", head_old[start])  # 中间隔几行注释也算测试
        if name in allow_funcs or not tested or not panics(head_old[start]):
            continue
        # 同名的写了几份：带 should_panic 的连头上的属性一份没少、不带的一份没多，才放；不然照主干原来的判
        was = collections.Counter((mods_old[s], full_old[s], panics(head_old[s])) for s, n, _t in old_all if n == name)
        now = collections.Counter((mods_new[s], full_new[s], panics(head_new[s])) for s, n in new_all if n == name)
        if not any(k[2] for k in was - now) and all(k[2] for k in now - was):
            continue
        same = [s for s, n in new_all if n == name and mods_new[s][0] == mods_old[start][0]]
        dests = same or [s for s, n in new_all if n == name and (mods_new[s][0], n) not in old_places]
        if any(not panics(head_new[s]) for s in dests):
            issues.append(f"should_panic removed: {name}")
    return issues

def _assert_place_and_panic_issues(bl, al, ob, nb, mods_old, mods_new, allow_funcs):
    issues = _assert_at_place_issues(bl, al, ob, nb, mods_old, mods_new, allow_funcs)
    issues += _should_panic_issues(bl, al, ob, nb, mods_old, mods_new, allow_funcs)
    return issues


def _growth_issues_more(before, after, allow_funcs=(), pythonish=False,
                        path="", skeleton=False, scaffold=()):
    issues = []
    if path.endswith(".sh") and not pythonish and not before:
        al = after.splitlines()
        off = _switched_off(path, after)
        for n, l in enumerate(al):
            s = l.strip()
            if re.search(SKIPS, s):
                issues.append(f"line {n + 1}: disabled line added: {s}")
            elif n in off or (re.match(r"^exit\s+0\b", s) and any(x.strip() for x in al[n + 1:])):
                issues.append(f"line {n + 1}: disabled line added: {s}")
    if not skeleton and not pythonish and not path.endswith(".sh"):
        before2, after2 = _plain(before), _plain(after)
        bl, al = _no_block_comments(before2).splitlines(), _no_block_comments(after2).splitlines()
        ob, nb = _fn_blocks(bl), _fn_blocks(al)
        mods_old, mods_new = _module_paths(bl), _module_paths(al)
        ranges_old = [(s, s + len(ls), name) for name, segs in ob.items() for s, ls, _t in segs]
        ranges_new = [(s, s + len(ls), name) for name, segs in nb.items() for s, ls, _t in segs]
        alive = lambda lines, where: collections.Counter(
            _lit_key(l) for l, w in zip(lines, where) if LET_LIT_RE.match(l) and _on(w[1]))
        base_all, new_all = alive(bl, mods_old), alive(al, mods_new)
        def at(lines, where, blocks, ranges):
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
                    there[None] += bool(o) and all(_cfg_eval(c, o) for c in where[n][1])
                    if tested:
                        tests[o].add((where[n][0], name))
                    if o and all(_cfg_eval(c, o) is True for c in where[n][1]):
                        cert[o][(where[n][0], name)].update(_lit_key(l) for l in ls)
            return out, tests, cert
        was, tests_old, cert_old = at(bl, mods_old, ob, ranges_old)
        now, tests_new, cert_new = at(al, mods_new, nb, ranges_new)
        def lost(n, name, k, is_test=False):
            place = (mods_old[n][0], name)
            for o in _on(mods_old[n][1]) or [""]:
                if place in now[o] and (not is_test or place in tests_new[o]):
                    scope_name = place[0]
                    twice = (name[0] != "=" and "const _:" not in scope_name and "!" not in scope_name
                             and now[o][place][None] > max(1, was[o][place][None]))
                    oc, nc = cert_old[o][place][k], cert_new[o][place][k]
                    if oc > nc and now[o][place][None] > 0:
                        return True
                    if twice or now[o][place][k] < was[o][place][k]:
                        return True
                else:
                    def ok(p):
                        return (p in tests_new[o]) == is_test
                    fresh = [v for p, v in now[o].items() if p[1] == name and p not in was[o] and ok(p)]
                    if fresh:
                        gone = [p for p in was[o] if p[1] == name and p not in now[o]
                                and (p in tests_old[o]) == is_test]
                        def cover(v, gv):
                            return all(v[kk] >= cnt for kk, cnt in gv.items()
                                       if kk is not None and cnt and LET_LIT_RE.match(kk))
                        if not all(any(cover(v, was[o][gp]) for gp in gone) for v in fresh):
                            return True
                        if not all(any(cover(v, was[o][gp]) for v in fresh) for gp in gone):
                            return True
                    elif name[0] != "=" and not any(place in now[x] for x in OSES):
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
        issues += _helper_issues_more(bl, ob, nb, mods_old, mods_new, ranges_old, allow_funcs, scaffold)
        issues += _moved_assertion_extra(bl, al, ob, nb, mods_old, mods_new, allow_funcs)
        if path.endswith(".rs"):
            issues += _macro_call_issues(before2, after2)
            issues += _external_mod_issues(before2, after2)
            issues += _assert_place_and_panic_issues(bl, al, ob, nb, mods_old, mods_new, allow_funcs)
    return issues

def growth_issues(before, after, allow_funcs=(), allow_ignore=False, pythonish=False,
                  strict_new=False, path="", skeleton=False, scaffold=()):
    base = _growth_issues_base(before, after, allow_funcs, allow_ignore, pythonish,
                               strict_new, path, skeleton, scaffold)
    more = _growth_issues_more(before, after, allow_funcs, pythonish,
                               path, skeleton, scaffold)
    seen = set(base)
    return base + [x for x in more if x not in seen]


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
    repo = os.environ.get("GITHUB_REPOSITORY") or "123oqwe/misc-rs"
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
def card_merged_at_base(root, mb, tid):
    if tid == "P1-X25":
        return True  # #297：这张卡合的时候标题没带卡号
    out = gout(root, "log", "--format=%s", mb)
    return any(line.startswith(f"[{tid}]") for line in out.splitlines())

def old_test_line_errors(root, mb, head):
    changed = [p for p in gout(root, "diff", "--name-only", "--no-renames", f"{mb}...{head}").splitlines() if p]
    base_files = set(gout(root, "ls-tree", "-r", "--name-only", mb).splitlines())
    head_files = set(gout(root, "ls-tree", "-r", "--name-only", head).splitlines())
    errors = []
    for p in changed:
        if TEST_RE.match(p) and p in base_files:
            before_b = gbytes(root, "show", f"{mb}:{p}")
            after_b = gbytes(root, "show", f"{head}:{p}") if p in head_files else b""
            issues = growth_issues(before_b.decode("utf-8", "replace"),
                                   after_b.decode("utf-8", "replace"), (), False,
                                   p.endswith((".py", ".sh")), path=p)
            errors.extend(f"{p}: {x}" for x in issues)
    return errors

def _rust_stub_cards(root, head, cards):
    gl = subprocess.run(["git", "grep", "-l", "stub!", head, "--", ":(glob)crates/*/src/**"],
                        cwd=root, capture_output=True, text=True)
    blobs = []
    for ln in gl.stdout.splitlines():
        f = ln.split(":", 1)[1] if ":" in ln else ln
        sh = subprocess.run(["git", "show", f"{head}:{f}"], cwd=root,
                            capture_output=True, text=True, errors="replace")
        if sh.returncode == 0:
            blobs.append(sh.stdout)
    found = set()
    outer_mod = runpy.run_path(str(pathlib.Path(__file__).with_name("outer.py")))
    for txt in blobs:
        code = outer_mod["_strip_code"](txt, keep_strings=True)
        def mask(m):
            pre = code[max(0, m.start() - 80):m.start()]
            return m.group(0) if re.search(r"stub!\s*\(\s*$", pre) else " " * len(m.group(0))
        code = re.sub(r'r#*".*?"#*|"(?:\\.|[^"\\])*"', mask, code, flags=re.S)
        for z in cards:
            if re.search(r'stub!\s*\(\s*r?#*"\s*' + re.escape(z) + r'\s*"#*\s*(?:\)|,)', code):
                found.add(z)
    return found

def _outer_registry_errors(root, mb, head, tid, card):
    """blocks.json 只许外环作者补 by，而且记录里真有新卡的空函数。返回 (errors, allowed)。"""
    errors = []
    p = "docs/tasks/blocks.json"
    try:
        old = json.loads(gout(root, "show", f"{mb}:{p}"))
    except (RuntimeError, ValueError):
        return ["blocks.json: 基线上没有登记"], False
    try:
        new = json.loads(gout(root, "show", f"{head}:{p}"))
    except (RuntimeError, ValueError):
        return ["blocks.json: 本分支删掉或改坏了登记"], False
    if not isinstance(old, dict) or not isinstance(new, dict):
        return ["blocks.json: 顶层不是对象"], False
    touched_outer = False
    added = []
    added_cards = set()
    for c in gout(root, "rev-list", "--reverse", f"{mb}..{head}").splitlines():
        ps = gout(root, "rev-list", "--parents", "-n1", c).split()
        files = gout(root, "diff-tree", "--no-commit-id", "--name-only", "-r", f"{c}^", c).splitlines()
        if p not in files:
            continue
        if len(ps) > 2:
            mr = subprocess.run(["git", "merge-tree", "--write-tree", "--name-only", ps[1], ps[2]],
                                cwd=root, capture_output=True, text=True)
            if mr.returncode == 0:
                tree = mr.stdout.splitlines()[0].strip() if mr.stdout.strip() else ""
                same = False
                if tree:
                    try:
                        same = subprocess.run(["git", "show", f"{tree}:{p}"], cwd=root,
                                              capture_output=True).stdout == subprocess.run(
                            ["git", "show", f"{c}:{p}"], cwd=root, capture_output=True).stdout
                    except OSError:
                        pass
                if same:
                    continue

        body = gout(root, "log", "-1", "--format=%b", c).splitlines()
        first = next((l.strip() for l in body if l.strip()), "")
        if first != "Role: outer" or (len(ps) <= 2 and set(files) != {p}):
            errors.append("the registry is changed by the outer author, not the writer")
        else:
            touched_outer = True
    old_entries = old.get("outer") or []
    new_entries = new.get("outer") or []
    if len(old_entries) != len(new_entries):
        errors.append('the registry change may only add a card to "by"')
        return errors, False
    for oe, ne in zip(old_entries, new_entries):
        if not isinstance(oe, dict) or not isinstance(ne, dict):
            errors.append('the registry change may only add a card to "by"')
            return errors, False
        if {k: v for k, v in oe.items() if k != "by"} != {k: v for k, v in ne.items() if k != "by"}:
            errors.append('the registry change may only add a card to "by"')
            return errors, False
        ob, nb = list(oe.get("by") or []), list(ne.get("by") or [])
        if any(x not in nb for x in ob) or len(nb) < len(ob):
            errors.append('the registry change may only add a card to "by"')
        for x in nb:
            if x not in ob:
                added.append(x)
                added_cards.add(x)
    if not touched_outer and added:
        errors.append("the registry is changed by the outer author, not the writer")
    if added_cards:
        found = _rust_stub_cards(root, head, added_cards)
        for z in sorted(added_cards):
            if z not in found:
                errors.append(f"no stub {z} in this run")
    for k in set(old) | set(new):
        if k == "outer":
            continue
        if old.get(k) != new.get(k):
            errors.append('the registry change may only add a card to "by"')
    if not added and not errors:
        errors.append('the registry change may only add a card to "by"')
    try:
        head_cards = cards_at(root, head)
    except Exception:
        head_cards = {}
    for f in [root / "docs/proposals/p15/batch0-cards.json"]:
        if f.is_file():
            try:
                for t in json.loads(f.read_text(encoding="utf-8")).get("tasks") or []:
                    if isinstance(t, dict) and isinstance(t.get("id"), str):
                        head_cards.setdefault(t["id"], t)
            except (OSError, ValueError):
                pass
    base_log = gout(root, "log", "--first-parent", "--format=%s", mb)
    merged_on_main = set()
    for line in base_log.splitlines():
        mm = re.match(r"^\[([^\]]+)\]", line)
        if mm:
            merged_on_main.add(mm.group(1))
    for cid in sorted(set(added)):
        if cid not in head_cards:
            errors.append(f"unknown card added to by: {cid}")
        elif cid in merged_on_main:
            errors.append(f"card added to by is already merged: {cid}")
    return errors, not errors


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
            if card_merged_at_base(root, mb, tid):
                print(f"{tid}: 这张卡合过了，修补请用 fix/ 分支", file=sys.stderr)
                return 1
            line_errors = old_test_line_errors(root, mb, head)
            if line_errors and "test-change-ok" not in check_labels(root, head)[1]:
                for e in line_errors:
                    print(f"{tid}: {e}")
                return 1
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
        outer_registry_ok = False
        if "docs/tasks/blocks.json" in changed:
            reg_errors, outer_registry_ok = _outer_registry_errors(root, mb, head, tid, card)
            errors.extend(reg_errors)
        card_files = [p for p in changed if p.startswith("docs/tasks/")
                      and p.endswith(".json") and not p.endswith("/blocks.json")]
        bad, fix_paths = [], None
        if card_files:
            ensure_labels()
            if "fix-main" in valid:
                base_cards, head_cards = cards_at(root, mb), cards_at(root, head)
                new_ids = sorted(set(head_cards) - set(base_cards))
                modified = [i for i in head_cards if i in base_cards and head_cards[i] != base_cards[i]]
                registry_bad, fix_registry_ok = [], set()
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
                            fix_registry_ok.add(p)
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
                    ok_cards = set(fix_registry_ok)
                    for p in card_files:
                        if p in fix_registry_ok:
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
                (p.startswith("docs/04-spec/") and p.endswith(".md") and spec_matches(root, p, mb, head)) or \
                (p == "docs/tasks/blocks.json" and outer_registry_ok)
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
                                       scaffold=scaffold_for(card, p))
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
