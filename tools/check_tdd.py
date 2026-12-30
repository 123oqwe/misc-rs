#!/usr/bin/env python3
"""CI 用：检查一张任务卡的分支先红后绿、交过的测试只许增加。退出码：0 通过，1 违反规则，2 用法错或 git 出错。"""
import argparse
import ast
import builtins
import collections
import difflib
import fnmatch
import json
import os
import pathlib
import re
import runpy
import subprocess
import sys
DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
CP = runpy.run_path(str(pathlib.Path(__file__).resolve().with_name("check_paths.py")))
BRANCH_RE = CP["BRANCH_RE"]
TEST_RE = CP["TEST_RE"]
OLD_TEST_RE = CP["OLD_TEST_RE"]
find_card = CP["find_card"]
cards_at = CP["cards_at"]
gout = CP["gout"]
gbytes = CP["gbytes"]
growth_issues = CP["growth_issues"]
replaces_for = CP["replaces_for"]
check_labels = CP["check_labels"]
fn_blocks = CP["_fn_blocks"]
subseq = CP["_subseq"]
def exempt(tid, t):
    if tid.startswith("P15-"):
        return None
    if t.get("trunk") is True:
        return "主干卡"
    return {"G": "骨架卡", "X": "集成卡"}.get(tid.split("-", 1)[1][0])
def test_like(p):
    return bool(TEST_RE.match(p))
def p15_paths(card):
    allowed = {p for p in card.get("tests") or [] if isinstance(p, str)}
    for c in card.get("cases") or []:
        w = c.get("where") if isinstance(c, dict) else None
        if isinstance(w, str) and w.startswith("test:"):
            allowed.add(w[5:].split("::")[0])
    for p in list(card.get("creates") or []) + list(card.get("edits") or []) + list(card.get("owns") or []):
        if isinstance(p, str) and test_like(p):
            allowed.add(p)
    fixtures = [f for f in card.get("fixtures") or [] if isinstance(f, str)]
    return allowed, fixtures
def is_fixture(p, fixtures):
    return any(p == f or p.startswith(f.rstrip("/") + "/") or
               (any(ch in f for ch in "*?[") and fnmatch.fnmatchcase(p, f)) for f in fixtures)
def first_ok(p, allowed, fixtures):
    return p in allowed or is_fixture(p, fixtures)
HOOK = re.compile(r"^(?:setUp|tearDown|setUpClass|tearDownClass|setUpModule|tearDownModule|setUpTestData|setup_module|teardown_module|setup_class|teardown_class|setup_method|teardown_method|setup_function|teardown_function|pytest_(?:configure|sessionstart|sessionfinish|collection_modifyitems|addoption|cmdline_main|runtest_[a-z_]+)|load_tests|run|assert[A-Za-z0-9_]*|fail[A-Za-z0-9_]*|skipTest)$")  # 测试框架自己会去叫的名字
def single_ok(card, changes):
    kind = card.get("kind")
    gate_only = kind == "gate" and bool(changes) and all(
        p.startswith(("docs/gates/", "tests/data/", "evals/evidence/"))
        for files in changes for p in files)
    allowed, fixtures = p15_paths(card)
    raw_tests = {p for p in card.get("tests") or [] if isinstance(p, str)}
    for c in card.get("cases") or []:
        w = c.get("where") if isinstance(c, dict) else None
        if isinstance(w, str) and w.startswith("test:"):
            raw_tests.add(w[5:].split("::")[0])
    if kind in ("tests", "docs") or gate_only:
        return True
    return kind == "outer" and all(
        test_like(p) or p in raw_tests or first_ok(p, allowed, fixtures)
        for files in changes for p in files)



def _py_names(src):  # {(哪个类里, 名字): [(哪一类, 内容)…]}，没名字的语句记在 None 下；只看意思，不看空格、注释
    out = {}
    put = lambda scope, name, kind, what: out.setdefault((scope, name), []).append((kind, what))
    def walk(body, scope):
        for n in body:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                put(scope, n.name, "def", ast.dump(n))
            elif isinstance(n, ast.ClassDef):
                put(scope, n.name, "class", " ".join(map(ast.dump, n.bases + n.keywords + n.decorator_list)))
                walk(n.body, f"{scope}{n.name}.")
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    put(scope, a.asname or a.name, "import", f"{getattr(n, 'level', 0)} {getattr(n, 'module', '')} {a.name}")
            elif targets and all(isinstance(t, ast.Name) for t in targets):
                for t in targets:
                    put(scope, t.id, "value", ast.dump(n))
            elif not isinstance(n, ast.Pass) and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)):
                put(scope, None, "other", ast.dump(n))
    walk(ast.parse(src).body, "")
    return out
def _py_call_name(n):
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        base = _py_call_name(n.value)
        return f"{base}.{n.attr}" if base else n.attr
    return ""

def _old_test_classes(src):
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return set()
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    by_name = collections.defaultdict(list)
    for n in classes:
        by_name[n.name].append(n)
    memo = {}
    def has_tests(cls, seen):
        if id(cls) in memo:
            return memo[id(cls)]
        if any(isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name.startswith("test_")
               for m in cls.body):
            memo[id(cls)] = True
            return True
        for base in cls.bases:
            bn = _py_call_name(base).split(".")[-1]
            if bn in by_name and bn not in seen:
                if any(has_tests(x, seen | {cls.name}) for x in by_name[bn]):
                    memo[id(cls)] = True
                    return True
        memo[id(cls)] = False
        return False
    return {n.name for n in classes if has_tests(n, set())}

def _bad_py_calls_base(src):
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return set()
    bad = set()
    def hits(node):
        for x in ast.walk(node):
            if isinstance(x, ast.Call):
                parts = _py_call_name(x.func).split(".")
                if "setattr" in parts or "patch" in parts:
                    return True
        return False
    def walk(body, scope):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if hits(n):
                    bad.add((scope, n.name))
                walk(n.body, scope)
            elif isinstance(n, ast.ClassDef):
                if hits(n):
                    bad.add((scope, n.name))
                walk(n.body, f"{scope}{n.name}.")
    walk(tree.body, "")
    return bad

# 长：#485 放松只走一张准放表，其余照主干拦
def _bad_py_calls(src, old_test_classes=None):
    import unittest
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return set()
    old_classes = _old_test_classes(src) if old_test_classes is None else set(old_test_classes)
    class_names = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)} | old_classes
    unittest_attrs = set(dir(unittest.TestCase))
    parents = {}
    for p in ast.walk(tree):
        for c in ast.iter_child_nodes(p):
            parents[c] = p
    imports, assigned = set(), set()
    imported_modules, imported_from = set(), {}
    top_ids = {id(n) for n in tree.body}
    bindings = collections.defaultdict(list)
    import_star = False
    def add_binding(name, node):
        if not name:
            return
        bindings[name].append((id(node) in top_ids and isinstance(node, (ast.Import, ast.ImportFrom)), node))
    def args_bind(fn):
        for a in list(getattr(fn.args, "posonlyargs", [])) + list(fn.args.args) + \
                 list(fn.args.kwonlyargs) + [fn.args.vararg, fn.args.kwarg]:
            if a is not None:
                add_binding(a.arg, a)
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                key = a.asname or a.name.split(".")[0]
                imports.add(key)
                imported_modules.add(key)
                add_binding(key, n)
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                if a.name == "*":
                    import_star = True
                else:
                    key = a.asname or a.name
                    imports.add(key)
                    imported_from[key] = n.module or ""
                    add_binding(key, n)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            add_binding(n.id, n)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add_binding(n.name, n)
            args_bind(n)
        elif isinstance(n, ast.Lambda):
            args_bind(n)
        elif isinstance(n, ast.ClassDef):
            add_binding(n.name, n)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            add_binding(n.name, n)
    def import_source(node, name):
        if isinstance(node, ast.Import):
            for a in node.names:
                if (a.asname or a.name.split(".")[0]) == name:
                    return a.name if a.asname else a.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if (a.asname or a.name) == name:
                    return f"{node.module or ''}.{a.name}"
        return ""
    def safe_name(name, expected=None):
        if import_star:
            return False
        bs = bindings.get(name, [])
        if name == "object":
            return not bs
        if len(bs) != 1 or not bs[0][0]:
            return False
        src = import_source(bs[0][1], name)
        if expected is not None:
            return src in expected
        root = src.split(".")[0]
        return bool(root) and root not in ("unittest", "pytest", "_pytest", "__main__",
                                           "types", "os", "sys", "helpers", "mock")
    mock_aliases = {"mock"}
    for name, bs in bindings.items():
        for is_top, node in bs:
            if isinstance(node, (ast.Import, ast.ImportFrom)) and \
                    import_source(node, name) in ("mock", "unittest.mock"):
                mock_aliases.add(name)
    changed = True
    while changed:
        changed = False
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                val = n.value
                if (isinstance(val, ast.Name) and val.id in mock_aliases) or \
                        (isinstance(val, ast.Attribute) and _py_call_name(val) == "unittest.mock"):
                    if n.targets[0].id not in mock_aliases:
                        mock_aliases.add(n.targets[0].id); changed = True
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                assigned.update(x.id for x in ast.walk(t) if isinstance(x, ast.Name))
        elif isinstance(n, (ast.AnnAssign, ast.AugAssign)) and isinstance(n.target, ast.Name):
            assigned.add(n.target.id)
        elif isinstance(n, (ast.For, ast.AsyncFor)):
            assigned.update(x.id for x in ast.walk(n.target) if isinstance(x, ast.Name))
        elif isinstance(n, ast.withitem) and n.optional_vars is not None:
            assigned.update(x.id for x in ast.walk(n.optional_vars) if isinstance(x, ast.Name))
    def dangerous(call):
        parts = _py_call_name(call.func).split(".")
        return "setattr" in parts or "delattr" in parts or "patch" in parts
    def is_decorator(call):
        child, cur = call, parents.get(call)
        while cur is not None:
            if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                return child in cur.decorator_list or (isinstance(child, ast.Call) and child in cur.decorator_list)
            child, cur = cur, parents.get(cur)
        return False
    def enclosing_fn(call):
        child, cur = call, parents.get(call)
        while cur is not None:
            if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return cur if child in cur.body else None
            if isinstance(cur, ast.Lambda):
                return None
            child, cur = cur, parents.get(cur)
        return None
    def in_with(call):
        p = parents.get(call)
        return isinstance(p, ast.withitem) and getattr(p, "context_expr", None) is call
    def chained_start(call):
        p = parents.get(call)
        return isinstance(p, ast.Attribute) and p.attr == "start"
    test_dunders = {"__test__", "__unittest_skip__", "__unittest_skip_why__",
                    "__unittest_expecting_failure__", "__code__", "__defaults__",
                    "__kwdefaults__", "__class__", "__bases__", "__base__", "__mro__",
                    "__subclasses__", "__dict__", "__slots__", "__call__", "__new__",
                    "__init__", "__init_subclass__", "__getattr__", "__getattribute__",
                    "__setattr__", "__delattr__"}
    def attr_ok(name):
        if not isinstance(name, str) or not name:
            return False
        if name.startswith("test_") or name.startswith("assert") or HOOK.match(name):
            return False
        if re.fullmatch(r"__[A-Za-z0-9_]+__", name):
            return name not in test_dunders
        if name in unittest_attrs or name == "main":
            return False
        return True
    def arg_attr(call, index):
        if len(call.args) <= index or call.keywords:
            return None
        node = call.args[index]
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None
    def path_ok(path):
        if not isinstance(path, str) or not path:
            return False
        for seg in path.split("."):
            if not seg:
                return False
            if seg in ("unittest", "pytest", "_pytest", "__main__", "main"):
                return False
            if seg.startswith("test_") or HOOK.match(seg) or re.fullmatch(r"__[A-Za-z0-9_]+__", seg):
                return False
            if seg in class_names:
                return False
        return True
    def rhs_bad(expr):
        for y in ast.walk(expr):
            if isinstance(y, ast.Name):
                if y.id in {"self", "cls", "type", "globals", "vars", "getattr", "unittest",
                            "pytest", "TestCase"} or y.id in class_names:
                    return True
            elif isinstance(y, ast.Attribute):
                full = _py_call_name(y)
                if (full == "sys.modules" or full.startswith("sys.modules.")
                        or y.attr in class_names or y.attr == "TestCase"):
                    return True
            elif isinstance(y, ast.Call):
                full = _py_call_name(y.func)
                if full in {"getattr", "type", "vars", "globals"} or full.startswith("sys.modules"):
                    return True
                if any(part in class_names for part in full.split(".")):
                    return True
        return False
    def scope_children(fn):
        out = []
        def rec(node):
            for ch in ast.iter_child_nodes(node):
                if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                out.append(ch)
                rec(ch)
        for st in fn.body:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            out.append(st)
            rec(st)
        return out
    def own_rhs_ok(expr):
        fn = _py_call_name(expr.func)
        if fn == "object":
            return safe_name("object")
        if fn == "SimpleNamespace":
            return safe_name("SimpleNamespace", {"types.SimpleNamespace"})
        if fn in ("Mock", "MagicMock"):
            return safe_name(fn, {f"unittest.mock.{fn}", f"mock.{fn}"})
        if fn == "types.SimpleNamespace":
            return safe_name("types", {"types"})
        if fn in ("mock.Mock", "mock.MagicMock"):
            return safe_name("mock", {"unittest.mock", "mock"})
        if fn in ("unittest.mock.Mock", "unittest.mock.MagicMock"):
            return safe_name("unittest", {"unittest"})
        parts = fn.split(".")
        if len(parts) == 1 and fn[:1].isupper():
            return safe_name(fn)
        if len(parts) == 2 and parts[1][:1].isupper():
            return safe_name(parts[0])
        return False
    def own_var_ok(fn, call, var):
        if any(a.arg == var for a in list(fn.args.args) + list(fn.args.kwonlyargs) +
               [fn.args.vararg, fn.args.kwarg] if a is not None):
            return False
        nodes = scope_children(fn)
        stores = [x for x in nodes if isinstance(x, ast.Name) and x.id == var and isinstance(x.ctx, ast.Store)]
        if len(stores) != 1:
            return False
        st = stores[0]
        p = parents.get(st)
        if not isinstance(p, ast.Assign) or p.targets != [st] or not isinstance(p.value, ast.Call):
            return False
        if p.lineno > call.lineno:
            return False
        if rhs_bad(p.value) or not own_rhs_ok(p.value):
            return False
        return True
    def patch_object_ok(call):
        if call.keywords or len(call.args) < 2:
            return False
        target, attr = call.args[0], call.args[1]
        if not isinstance(target, ast.Name) or target.id not in imports:
            return False
        if target.id in ("unittest", "pytest", "_pytest", "__main__", "mock"):
            return False
        if target.id in assigned or not (safe_name(target.id, {"os"}) or safe_name(target.id)):
            return False
        name = attr.value if isinstance(attr, ast.Constant) and isinstance(attr.value, str) else None
        return attr_ok(name)
    def call_allowed(call):
        fn = _py_call_name(call.func)
        parts = fn.split(".")
        while len(parts) > 1 and parts[-1] == "start":
            return False
        if chained_start(call):
            return False
        if fn in ("patch", "mock.patch"):
            if import_star:
                return False
            if fn == "patch" and not safe_name("patch", {"unittest.mock.patch", "mock.patch"}):
                return False
            if fn == "mock.patch" and not safe_name("mock", {"unittest.mock", "mock"}):
                return False
            if not (in_with(call) or is_decorator(call)):
                return False
            if call.keywords or len(call.args) < 1:
                return False
            arg = call.args[0]
            return isinstance(arg, ast.Constant) and isinstance(arg.value, str) and path_ok(arg.value)
        if fn in ("mock.patch.object", "patch.object"):
            if import_star:
                return False
            if fn == "mock.patch.object" and not safe_name("mock", {"unittest.mock", "mock"}):
                return False
            if fn == "patch.object" and not safe_name("patch", {"unittest.mock.patch", "mock.patch"}):
                return False
            return (in_with(call) or is_decorator(call)) and patch_object_ok(call)
        if fn in ("mock.patch.dict", "patch.dict"):
            if import_star:
                return False
            if fn == "mock.patch.dict" and not safe_name("mock", {"unittest.mock", "mock"}):
                return False
            if fn == "patch.dict" and not safe_name("patch", {"unittest.mock.patch", "mock.patch"}):
                return False
            if not (in_with(call) or is_decorator(call)):
                return False
            if not call.args or _py_call_name(call.args[0]) != "os.environ":
                return False
            if not safe_name("os", {"os"}):
                return False
            return not call.keywords and len(call.args) >= 1
        if fn == "setattr":
            fn_ctx = enclosing_fn(call)
            if fn_ctx is None or call.keywords or len(call.args) != 3:
                return False
            target, attr = call.args[0], call.args[1]
            if not isinstance(target, ast.Name):
                return False
            name = attr.value if isinstance(attr, ast.Constant) and isinstance(attr.value, str) else None
            if not attr_ok(name):
                return False
            return own_var_ok(fn_ctx, call, target.id)
        if "patch" in parts and parts[-1] == "patch":
            if import_star or chained_start(call) or enclosing_fn(call) is None:
                return False
            if not call.args or call.keywords:
                return False
            if any(part in mock_aliases for part in parts[:-1]):
                return False
            arg = call.args[0]
            return isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("/")
        return False
    def all_allowed(node):
        for x in ast.walk(node):
            if isinstance(x, ast.Call) and dangerous(x):
                if not call_allowed(x):
                    return False
        return True
    def has_danger(node):
        return any(isinstance(x, ast.Call) and dangerous(x) for x in ast.walk(node))
    bad = set()
    def walk_scope(body, scope):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if has_danger(n) and not all_allowed(n):
                    bad.add((scope, n.name))
            elif isinstance(n, ast.ClassDef):
                if has_danger(n) and not all_allowed(n):
                    bad.add((scope, n.name))
                walk_scope(n.body, f"{scope}{n.name}.")
    walk_scope(tree.body, "")
    return bad

def _late_py(before, after, mine, scaffold, add):  # 开始写实现以后，这次改动里不许的名字
    try:
        old, new = _py_names(before), _py_names(after)
    except (SyntaxError, ValueError):
        return ["解析不了"]
    bad_calls = _bad_py_calls(after, _old_test_classes(before))
    bad = []
    for key in sorted(set(old) | set(new), key=str):
        (scope, name), was, now = key, old.get(key, []), new.get(key, [])
        if was == now:
            continue
        kinds, root = {k for k, _ in was + now}, (name or "").split(".")[0]
        hook, home = HOOK.match(name or ""), scope and scope in {s for s, _ in mine}  # home：自己交的测试就在这个类里
        if scope and ("", scope.split(".")[0]) not in old:  # 整个新加的类
            ok = add and name is not None
        elif was or name is None or len(now) != 1:  # 改了、删了、重名了、没名字的语句
            ok = scaffold and kinds == {"def"} and len(was) == len(now) and key not in mine and not hook
        elif hook or (not scope and hasattr(builtins, root)):  # 新名字盖住框架的、Python 自带的
            ok = False
        elif kinds == {"class"} or (kinds == {"def"} and name.startswith("test_")):
            ok = add and (kinds == {"def"} or not scope) and key not in bad_calls
        elif kinds == {"import"} and add:
            same = [x for (s, n), v in old.items() if not s and n and n.split(".")[0] == root for x in v]
            if same:
                old_ok = all(k == "import" and w.startswith("0  ") and w[3:].split()[0].startswith(root) for k, w in same)
                nw = now[0][1]
                new_ok = nw.startswith("0  ") and nw[3:].split()[0].startswith(root)
                ok = not scope and old_ok and new_ok
            else:
                ok = not scope and bool(name) and name not in ("*", "load_tests")
        else:
            ok = scaffold and not home
        if not ok:
            bad.append(f"{scope}{name or '顶层语句' if not scope else name or '类里的语句'}")
    return bad
def _merged_ok(root, c, parents, p, text):  # 合并主干：和 git 自己合出来的一样；这个文件真有冲突，就每条都得来自一边、两边新加的都在
    r = subprocess.run(["git", "-c", "core.quotePath=false", "merge-tree", "--write-tree", "--name-only", *parents[:2]],
                       cwd=root, capture_output=True, text=True)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"git merge-tree: {r.stderr.strip()}")
    lines = r.stdout.split("\n\n")[0].splitlines()
    if p not in lines[1:]:
        return text(c, p) == text(lines[0], p)
    if not p.endswith(".py"):
        return False
    base = gout(root, "merge-base", *parents[:2]).split()[0]
    try:
        o, a, b, m = (_py_names(text(rev, p)) for rev in (base, *parents[:2], c))
    except (SyntaxError, ValueError):
        return False
    most = lambda k: max(len(a.get(k, [])), len(b.get(k, []))) if k[1] else len(a.get(k, [])) + len(b.get(k, [])) - len(o.get(k, []))
    return all(len(v) <= most(k) and all(x in a.get(k, []) + b.get(k, []) for x in v)
               for k, v in m.items()) and \
        all(x in m.get(k, []) for side in (a, b) for k, v in side.items() for x in v if x not in o.get(k, []))
def late_changes(root, commits, changes, guarded, scaffold, is_impl, text):  # 开始写实现以后，交过的 Python、shell 测试不许动
    bad, mine, started = [], {}, False
    for idx, (c, files) in enumerate(zip(commits, changes), 1):
        parents = gout(root, "rev-list", "--parents", "-n1", c).split()[1:]
        say = lambda p, what="": bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the first implementation commit: {p} {what}".rstrip())
        impl = idx > 1 and any(is_impl(p) for p in files)  # 头一个提交归上面那条管
        started = started or impl
        if len(parents) > 1:
            for p in sorted(guarded) if started else []:
                if not _merged_ok(root, c, parents, p, text):
                    say(p, "（合并时另改了；真要改，请 owner 贴 test-change-ok）")
            continue
        for p in sorted(guarded & set(files)):
            before, after = text(c + "^", p), text(c, p)
            if started and (impl or before):
                if not p.endswith(".py") or (impl and (p not in scaffold or not before)):
                    say(p)
                else:
                    for name in _late_py(before, after, mine.get(p, set()), p in scaffold, not impl):
                        say(p, name)
            if not impl and p.endswith(".py"):
                try:
                    old, new = _py_names(before), _py_names(after)
                    mine.setdefault(p, set()).update(k for k in new if old.get(k) != new[k])
                except (SyntaxError, ValueError):
                    pass
    return bad
def check_proof(card, proof):
    if not isinstance(proof, dict) or not isinstance(proof.get("cases"), dict):
        return ["proof is not a JSON object with cases"]
    errs, kind = [], card.get("kind")
    skeleton = str(card.get("id", "")).startswith("P15-G") or card.get("id") is None
    cases = [c for c in card.get("cases") or [] if isinstance(c, dict)]
    entries = proof["cases"]
    bad_idx = set((card.get("contract") or {}).get("bad_samples") or [])
    bad_names = {cases[i - 1].get("name") for i in bad_idx if isinstance(i, int) and 1 <= i <= len(cases)}
    red_text = str((card.get("how") or {}).get("red", ""))
    case_names = {c.get("name") for c in cases}
    required = {m for m in re.findall(r"`([a-z][a-z0-9_]*)`", red_text.split("先看它红的是", 1)[1])
                if m in case_names} if "先看它红的是" in red_text else set()
    strict_skel = "骨架卡不要求先红" not in red_text
    skel_red = False
    for c in cases:
        name, e = c.get("name"), entries.get(c.get("name"))
        where = c.get("where") if isinstance(c.get("where"), str) else ""
        if kind == "docs" or (kind == "gate" and name not in bad_names) or where.startswith("batch:"):
            continue
        if skeleton and (where.startswith("self:") or where.startswith("run:")):
            continue
        if (not skeleton) and where.startswith("run:"):
            continue
        if skeleton and kind != "gate" and not c.get("run") and c.get("expect") != "pass":
            if not isinstance(e, dict):
                errs.append(f"{name}: no first-round result")
                continue
            red = e.get("status") == "failed" and bool(e.get("assertion"))
            if name in required and not red:
                errs.append(f"{name}: named skeleton behaviour must fail on an assertion first")
            elif e.get("status") not in ("passed", "failed"):
                errs.append(f"{name}: skipped or timed out is not proof")
            elif e.get("status") == "failed" and not e.get("assertion"):
                errs.append(f"{name}: compile failure or no assertion failure is not red")
            if red:
                skel_red = True
            continue
        if c.get("expect") == "pass":
            if not isinstance(e, dict) or e.get("status") != "passed":
                errs.append(f"{name}: expect: pass must be green on the first round")
            elif not e.get("red_after_break"):
                errs.append(f"{name}: expect: pass needs an assertion red after a directed break")
        elif c.get("run"):
            if not isinstance(e, dict) or not e.get("run_ok"):
                errs.append(f"{name}: trial run case needs a successful run result")
        elif kind == "tests" and isinstance(e, dict) and e.get("status") == "passed" and e.get("red_after_break"):
            pass
        elif kind == "outer" and (proof.get("by_all_merged") or (isinstance(e, dict) and e.get("by_all_merged"))):
            if not isinstance(e, dict) or e.get("status") != "passed":
                errs.append(f"{name}: outer check with all by merged must be green first")
            elif not e.get("red_after_break"):
                errs.append(f"{name}: outer first green needs an assertion red after a directed break")
        elif not isinstance(e, dict):
            errs.append(f"{name}: no first-round result")
        elif e.get("status") == "passed":
            errs.append(f"{name}: passed on the first round; only expect: pass, gate bad samples, outer all-by-merged or trials may pass")
        elif e.get("status") != "failed":
            errs.append(f"{name}: first round must fail on an assertion, got {e.get('status')}")
        elif not e.get("assertion"):
            errs.append(f"{name}: compile failure or no assertion failure is not red")
    if skeleton and kind != "gate" and (required and any(f"{n}: named skeleton" in e for n in required for e in errs) or
                                        (strict_skel and not required and not skel_red)):
        if not required or strict_skel:
            errs.append("skeleton needs at least one named behaviour red; others passed on the first round")
    return errs
def main() -> int:
    ap = argparse.ArgumentParser(description="检查先红后绿的两次提交")
    ap.add_argument("--task")
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    ap.add_argument("--proof", nargs="?", const="target/tdd/proof.json", default=None)
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    try:
        tid = a.task
        if not tid:
            m = BRANCH_RE.fullmatch(gout(root, "rev-parse", "--abbrev-ref", "HEAD").strip())
            if not m:
                print("分支名不是 task/<id>，请用 --task 指定", file=sys.stderr)
                return 2
            tid = m.group(1)
        base, head = a.base, a.head
        p15 = tid.startswith("P15-")
        mb = gout(root, "merge-base", base, head).strip()
        rev_base = mb
        commits = gout(root, "rev-list", "--reverse", f"{rev_base}..{head}").split()
        def files_of(c):
            ps = gout(root, "rev-list", "--parents", "-n1", c).split()
            if len(ps) > 2:
                a = set(gout(root, "diff", "--name-only", "--no-renames", ps[1], c).splitlines())
                b = set(gout(root, "diff", "--name-only", "--no-renames", ps[2], c).splitlines())
                return sorted(a & b)
            return gout(root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r",
                        "--no-renames", c).splitlines()
        changes = [files_of(c) for c in commits]
        bad = []
        base_card = cards_at(root, mb).get(tid)
        card = find_card(root, tid)
        if card is None:
            print(f"没有这张卡：{tid}", file=sys.stderr)
            return 1
        if not p15 and base_card is not None and card == base_card:
            reason = exempt(tid, base_card)
            if reason:
                if reason == "主干卡":
                    if CP["card_merged_at_base"](root, mb, tid):
                        print(f"{tid}: 这张卡合过了，修补请用 fix/ 分支", file=sys.stderr)
                        return 1
                    line_errors = CP["old_test_line_errors"](root, mb, head)
                    if line_errors and "test-change-ok" not in check_labels(root, head)[1]:
                        for e in line_errors:
                            print(f"{tid}: {e}")
                        return 1
                print(f"{tid}: {reason}，不查两次提交")
                return 0
        if base_card is None:
            labels_early = check_labels(root, head)[1]
            fix_ok = (card.get("kind") == "fix"
                      and "fix-main" in labels_early
                      and any(p.startswith("docs/tasks/") for files in changes for p in files))
            if not fix_ok:
                bad.append(f"基线上找不到这张卡：{tid}")
        if not p15:
            tests = set(card["tests"])
            if tests and not (changes and tests & set(changes[0])):
                bad.append("第 1 个提交没有改本卡 tests 里的任何文件（空提交也不行）")
            if len(commits) < 2:
                bad.append(f"只有 {len(commits)} 个提交，至少要两个（先红后绿）")
            for n, (c, files) in enumerate(zip(commits, changes), 1):
                for p in files:
                    if n == 1 and p not in tests:
                        bad.append(f"第 1 个提交 {c[:10]}: 只许动本卡 tests 里的文件，却改了 {p}")
                    elif n > 1 and OLD_TEST_RE.fullmatch(p):
                        bad.append(f"第 {n} 个提交 {c[:10]}: 不许再动测试文件，却改了 {p}")
            for b in bad:
                print(f"{tid}: {b}")
            print(f"{tid}: {len(commits)} 个提交，问题 {len(bad)} 处")
            return 1 if bad else 0
        allowed, fixtures = p15_paths(card)
        raw_tests = {p for p in card.get("tests") or [] if isinstance(p, str)}
        for c in card.get("cases") or []:
            w = c.get("where") if isinstance(c, dict) else None
            if isinstance(w, str) and w.startswith("test:"):
                raw_tests.add(w[5:].split("::")[0])
        base_files = set(gout(root, "ls-tree", "-r", "--name-only", mb).splitlines())
        labels = check_labels(root, head)[1]
        if not commits:
            bad.append("没有提交")
        kind = card.get("kind")
        gate_changed = {p for files in changes for p in files}
        net_changed = set(gout(root, "diff", "--name-only", "--no-renames", f"{mb}...{head}").splitlines())
        owned_gates = [p for p in (card.get("owns") or [])
                       if isinstance(p, str) and p.startswith("docs/gates/")]
        named_gates = [p for k in ("owns", "edits", "creates") for p in (card.get(k) or [])
                       if isinstance(p, str) and p.startswith("docs/gates/")]
        candidates = (owned_gates or named_gates or
                      [p for p in gate_changed if p.startswith("docs/gates/")])
        gate_conclusion = any(
            p in net_changed and p in gate_changed and
            bool(gout(root, "ls-tree", "-r", "--name-only", head, "--", p))
            for p in candidates)
        if kind == "gate" and not gate_conclusion:
            bad.append("门卡没有改 docs/gates/ 下的结论文件")
        gate_only = (kind == "gate" and bool(gate_changed) and gate_conclusion
                     and all(p.startswith(("docs/gates/", "tests/data/", "evals/evidence/"))
                             for p in gate_changed))
        enforce_first = (kind not in ("gate", "docs") and bool(allowed or fixtures)) or \
            (kind == "gate" and not gate_only)
        if commits:
            first = changes[0]
            gate_ev = lambda p: kind == "gate" and p.startswith(("docs/gates/", "tests/data/", "evals/evidence/"))
            first_allowed = lambda p: first_ok(p, allowed, fixtures) or gate_ev(p) or \
                ("fix-main" in labels and (p.startswith("docs/tasks/") or p == "docs/proposals/p15/how-checked.json"))
            if enforce_first:
                if not any(first_allowed(p) for p in first) or \
                        (allowed and not any(p in allowed or gate_ev(p) for p in first)):
                    bad.append("第 1 个提交没有改本卡 tests 里的文件（空提交也不行）")
                for p in first:
                    if not first_allowed(p):
                        bad.append(f"第 1 个提交 {commits[0][:10]}: 只许动本卡 tests 里的文件，却改了 {p}")
            if not single_ok(card, changes) and len(commits) < 2:
                bad.append(f"只有 {len(commits)} 个提交，至少要两个（先红后绿）")
        def raw(rev, p):
            try:
                return gbytes(root, "show", f"{rev}:{p}")
            except (RuntimeError, ValueError):
                return b""
        def has_file(rev, p):
            try:
                gbytes(root, "cat-file", "-e", f"{rev}:{p}")
                return True
            except (RuntimeError, ValueError):
                return False
        def content(rev, p):
            return raw(rev, p).decode("utf-8", "replace")
        guarded = {p for p in allowed if p.endswith((".py", ".sh")) and not (p in base_files and "test-change-ok" in labels)}
        scaffold = {p for k in ("edits", "owns") for p in card.get(k) or [] if isinstance(p, str) and p in base_files}
        is_impl = lambda p: not (test_like(p) or first_ok(p, raw_tests, fixtures) or
                                 (kind == "gate" and p.startswith(("docs/gates/", "tests/data/", "evals/evidence/"))) or
                                 ("fix-main" in labels and p.startswith("docs/tasks/")))
        if kind not in ("tests", "docs") and not gate_only:  # 这几种没有“写实现”这一步，一个提交交完也行
            bad += late_changes(root, commits, changes, guarded, scaffold, is_impl, content)
        first_frozen, first_lines = {}, {}  # test-change-ok gates the checks below
        submitted_tests, submitted_samples = {}, {}
        if commits:
            for p in changes[0]:
                if not (test_like(p) or p in raw_tests):
                    continue
                ft, bt = content(commits[0], p), content(commits[0] + "^", p)
                fb, bb = fn_blocks(ft.splitlines()), fn_blocks(bt.splitlines()) if bt else {}
                frozen = {}
                for name, segs in fb.items():
                    old = bb.get(name, [])
                    for i, (st, lines, tested) in enumerate(segs):
                        if i >= len(old) or old[i][1] != lines:
                            frozen[(name, i)] = [l.strip() for l in lines]
                if frozen:
                    first_frozen[p] = frozen
                sm = difflib.SequenceMatcher(None, [l.strip() for l in bt.splitlines()],
                                             [l.strip() for l in ft.splitlines()])
                added = []
                for tag, i1, i2, j1, j2 in sm.get_opcodes():
                    if tag in ("insert", "replace"):
                        added.extend(l.strip() for l in ft.splitlines()[j1:j2])
                if added:
                    first_lines[p] = added
        for idx, (c, files) in enumerate(zip(commits, changes), 1):
            prev = c + "^"
            is_merge = len(gout(root, "rev-list", "--parents", "-n1", c).split()) > 2
            if not is_merge:
                for p in files:
                    if test_like(p) or p in raw_tests:
                        fb = fn_blocks(content(c, p).splitlines())
                        pb = fn_blocks(content(prev, p).splitlines()) if content(prev, p) else {}
                        mb_text = content(mb, p)
                        mb_blocks = fn_blocks(mb_text.splitlines()) if mb_text else {}
                        mb_names = set(mb_blocks)
                        for name, segs in fb.items():
                            if name in mb_names:
                                continue
                            old_segs = {tuple(l.strip() for l in s[1]) for s in pb.get(name, [])}
                            for st, lines, tested in segs:
                                tup = tuple(l.strip() for l in lines)
                                if tested and tup not in old_segs:
                                    submitted_tests.setdefault(p, set()).add((name, tup))
                    elif is_fixture(p, fixtures):
                        try:
                            gbytes(root, "cat-file", "-e", f"{c}:{p}")
                        except (RuntimeError, ValueError):
                            continue
                        submitted_samples.setdefault(p, raw(c, p))
            if is_merge:
                continue
            for p in files:
                if idx > 1 and p in first_frozen:
                    cur = fn_blocks(content(c, p).splitlines())
                    for (name, i), lines in first_frozen[p].items():
                        segs = cur.get(name, [])
                        if not any([l.strip() for l in s[1]] == lines for s in segs):
                            bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the first commit: {p} {name}")
                if idx > 1 and p in first_lines:
                    if subseq(first_lines[p], [l.strip() for l in content(c, p).splitlines()]) is not None:
                        bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test line changed after the first commit: {p}")
                if not (test_like(p) or p in raw_tests):
                    if idx > 1 and is_fixture(p, fixtures):
                        try:
                            had = gbytes(root, "cat-file", "-e", f"{prev}:{p}") is not None
                        except (RuntimeError, ValueError):
                            had = False
                        if had and raw(prev, p) != raw(c, p):
                            bad.append(f"第 {idx} 个提交 {c[:10]}: fixture changed after the first commit: {p}")
                    continue
                if p in base_files and "test-change-ok" in labels:
                    continue
                allow = replaces_for(card, p)
                for issue in growth_issues(content(prev, p), content(c, p), allow,
                                           p == "crates/agent-std/tests/provider_live.rs",
                                           p.endswith((".py", ".sh")), p not in base_files, path=p,
                                           skeleton=str(card.get("id", "")).startswith("P15-G"),
                                           scaffold=CP["scaffold_for"](card, p) if idx > 1 or p in base_files else ()):
                    bad.append(f"第 {idx} 个提交 {c[:10]}: {p}: {issue}")
        if first_frozen or first_lines:
            for p in sorted(set(first_frozen) | set(first_lines)):
                cur_text = content(head, p)
                cur = fn_blocks(cur_text.splitlines())
                if p in first_frozen:
                    for (name, i), lines in first_frozen[p].items():
                        segs = cur.get(name, [])
                        if not any([l.strip() for l in s[1]] == lines for s in segs):
                            bad.append(f"head {head[:10]}: submitted test changed after the first commit: {p} {name}")
                if p in first_lines and subseq(first_lines[p], [l.strip() for l in cur_text.splitlines()]) is not None:
                    bad.append(f"head {head[:10]}: submitted test line changed after the first commit: {p}")
        for p in sorted(submitted_tests):
            if p in base_files and "test-change-ok" in labels:
                continue
            cur = fn_blocks(content(head, p).splitlines())
            allow = replaces_for(card, p)
            for name, lines in sorted(submitted_tests[p]):
                if name in allow:
                    continue
                segs = cur.get(name, [])
                if not any([l.strip() for l in s[1]] == list(lines) for s in segs):
                    bad.append(f"head {head[:10]}: submitted test changed or removed: {p} {name}")
        for p in sorted(submitted_samples):
            head_has = has_file(head, p)
            if not head_has:
                bad.append(f"head {head[:10]}: submitted sample changed or removed: {p}")
            elif p.startswith("tests/data/keys/"):
                before_lines = submitted_samples[p].decode("utf-8", "replace").splitlines()
                after_lines = raw(head, p).decode("utf-8", "replace").splitlines()
                from collections import Counter
                cb, ca = Counter(before_lines), Counter(after_lines)
                if any(ca[k] < n for k, n in cb.items()):
                    bad.append(f"head {head[:10]}: submitted sample changed or removed: {p}")
            elif raw(head, p) != submitted_samples[p]:
                bad.append(f"head {head[:10]}: submitted sample changed or removed: {p}")
        if a.proof is not None:
            proof_path = pathlib.Path(a.proof)
            if not proof_path.is_absolute() and not proof_path.exists():
                proof_path = root / proof_path
            try:
                data = json.loads(proof_path.read_text(encoding="utf-8"))
                head_sha = gout(root, "rev-parse", head).strip()
                if not isinstance(data, dict) or data.get("commit") != head_sha:
                    bad.append(f"proof is for another commit: expected {head_sha[:7]}")
                else:
                    if data.get("by_all_merged") and card.get("by"):
                        hist = gout(root, "log", "--format=%s", mb).splitlines()
                        if not all(any(line.startswith(f"[{b}]") for line in hist) for b in card["by"]):
                            data["by_all_merged"] = False
                    bad.extend(check_proof(card, data))
            except (OSError, ValueError) as e:
                bad.append(f"proof unreadable: {e}")
        elif p15:
            print(f"{tid}: red evidence is checked in mutants")
        for b in bad:
            print(f"{tid}: {b}")
        print(f"{tid}: {len(commits)} 个提交，问题 {len(bad)} 处")
        return 1 if bad else 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"git 出错：{e}", file=sys.stderr)
        return 2
if __name__ == "__main__":
    sys.exit(main())
