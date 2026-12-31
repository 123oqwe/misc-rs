"""True-run checks for old test files touched by a PR (#503/#413).

For Python and shell test files this runs three gates in a temporary directory:
1. the base version of the test file must still pass against the PR's code;
2. planting a guaranteed-failing assertion before the first/last old assertion
   of every old test must make every old test fail;
3. the PR version must still run and pass every old test name.
Rust recognition/assertion insertion is provided, but running Rust is left to
callers (cargo is never started here).
"""
import ast
import concurrent.futures
import contextlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

TIMEOUT_SECONDS = 20
MAX_PARALLEL = 2
def _rust_mod():
    import importlib.util
    path = pathlib.Path(__file__).with_name("old_tests_rust.py")
    spec = importlib.util.spec_from_file_location("old_tests_rust", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_PY_HARNESS = r'''
import ast
import importlib.util
import json
import pathlib
import runpy
import sys
import unittest

path = sys.argv[1]
out_path = sys.argv[2]
root_arg = sys.argv[3] if len(sys.argv) > 3 else ""
shard_arg = int(sys.argv[4]) if len(sys.argv) > 4 else 0
total_arg = int(sys.argv[5]) if len(sys.argv) > 5 else 1
sys.path.insert(0, str(pathlib.Path(path).parent))
if root_arg:
    sys.path.insert(0, str(pathlib.Path(root_arg) / "tools"))
    sys.path.insert(0, root_arg)
result = {"discovered": [], "outcomes": {}, "failed": [], "total": None, "error": ""}


def norm(value):
    name = value.id() if hasattr(value, "id") else str(value)
    prefix = "old_test_candidate."
    return name[len(prefix):] if name.startswith(prefix) else name


def has_unittest(source):
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False

    def is_case(base):
        if isinstance(base, ast.Attribute):
            return base.attr == "TestCase"
        if isinstance(base, ast.Name):
            return base.id.endswith("TestCase")
        return False

    return any(isinstance(n, ast.ClassDef) and any(is_case(b) for b in n.bases)
               for n in tree.body)


try:
    source = pathlib.Path(path).read_text(encoding="utf-8")
except OSError as exc:
    result["error"] = f"cannot read: {exc}"
    pathlib.Path(out_path).write_text(json.dumps(result), encoding="utf-8")
    sys.exit(0)

if has_unittest(source):
    class Result(unittest.TestResult):
        def __init__(self):
            super().__init__()
            self.outcomes = {}

        def _set(self, test, val):
            self.outcomes[norm(test)] = val

        def addFailure(self, test, err):
            super().addFailure(test, err)
            self._set(test, "fail")

        def addError(self, test, err):
            super().addError(test, err)
            self._set(test, "error")

        def addSkip(self, test, reason):
            super().addSkip(test, reason)
            self._set(test, "skipped")

        def addExpectedFailure(self, test, err):
            super().addExpectedFailure(test, err)
            self._set(test, "xfail")

        def addUnexpectedSuccess(self, test):
            super().addUnexpectedSuccess(test)
            self._set(test, "fail")

        def stopTest(self, test):
            super().stopTest(test)
            self.outcomes.setdefault(norm(test), "pass")

    try:
        spec = importlib.util.spec_from_file_location("old_test_candidate", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["old_test_candidate"] = mod
        spec.loader.exec_module(mod)
        suite = unittest.defaultTestLoader.loadTestsFromModule(mod)

        def flat(items):
            for item in items:
                if isinstance(item, unittest.TestSuite):
                    yield from flat(item)
                else:
                    yield item

        all_tests = list(flat(suite))
        result["total"] = len(all_tests)
        if not all_tests:
            result["error"] = "no unittest tests discovered"
        else:
            def cls_key(test):
                name = norm(test)
                return name.rsplit(".", 1)[0] if "." in name else ""
            groups = {}
            for test in all_tests:
                groups.setdefault(cls_key(test), []).append(test)
            bins = [[] for _ in range(max(1, total_arg))]
            for cname in sorted(groups, key=lambda c: (-len(groups[c]), c)):
                j = min(range(len(bins)), key=lambda k: (len(bins[k]), k))
                bins[j].append(cname)
            selected_names = set(bins[shard_arg % len(bins)])
            selected = [t for t in all_tests if cls_key(t) in selected_names]
            result["discovered"] = [norm(t) for t in selected]
            if selected:
                res = Result()
                unittest.TestSuite(selected).run(res)
                result["outcomes"] = res.outcomes
                bad = set()
                for item, _err in res.failures + res.errors:
                    if hasattr(item, "test_case"):
                        item = item.test_case
                    bad.add(norm(item))
                result["failed"] = sorted(bad)
                for name in result["discovered"]:
                    result["outcomes"].setdefault(name, "not_run")
    except BaseException as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
else:
    result["total"] = 1
    if shard_arg % max(1, total_arg) != 0:
        pathlib.Path(out_path).write_text(json.dumps(result), encoding="utf-8")
        sys.exit(0)
    result["discovered"] = ["__main__"]
    try:
        runpy.run_path(path, run_name="__main__")
        result["outcomes"]["__main__"] = "pass"
    except SystemExit as exc:
        ok = exc.code in (0, None)
        result["outcomes"]["__main__"] = "pass" if ok else "fail"
        if not ok:
            result["failed"] = ["__main__"]
            result["error"] = f"SystemExit {exc.code}"
    except BaseException as exc:
        result["outcomes"]["__main__"] = "fail"
        result["failed"] = ["__main__"]
        result["error"] = f"{type(exc).__name__}: {exc}"

pathlib.Path(out_path).write_text(json.dumps(result), encoding="utf-8")
'''


def language_of(path):
    suffix = pathlib.Path(str(path)).suffix
    if suffix == ".py":
        return "python"
    if suffix == ".sh":
        return "shell"
    if suffix == ".rs":
        return "rust"
    return ""


def _write_files(root, files, path, test_text):
    for rel, text in (files or {}).items():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
    dest = root / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(test_text, encoding="utf-8")
    return dest


def _workers():
    value = os.environ.get("OA_OLD_TESTS_JOBS")
    if value and value.isdigit() and int(value) > 0:
        return int(value)
    return 4 if os.environ.get("CI") == "true" else MAX_PARALLEL


@contextlib.contextmanager
def _pass_roots(root, checkout_ref, count, timeout):
    with tempfile.TemporaryDirectory() as tmp:
        roots = []
        try:
            for i in range(count):
                path = pathlib.Path(tmp) / f"p{i}"
                if root is None:
                    path.mkdir(parents=True)
                else:
                    proc = subprocess.run(
                        ["git", "-C", str(root), "worktree", "add", "--detach", str(path),
                         checkout_ref or "HEAD"], capture_output=True, text=True, timeout=60)
                    if proc.returncode != 0:
                        raise RuntimeError(f"git worktree add failed: {proc.stderr.strip()[:200]}")
                roots.append(path)
            yield roots
        finally:
            if root is not None:
                for path in roots:
                    subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force",
                                    str(path)], capture_output=True, text=True, timeout=60)


def _prepare_sandbox(run_root, files, path, text):
    for rel, body in (files or {}).items():
        dest = run_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(body, encoding="utf-8")
    target = run_root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def _run_python_here(root, target, out_file, timeout, shard=0, total=1):
    cmd = [sys.executable, "-I", "-c", _PY_HARNESS, str(target), str(out_file),
           str(root), str(shard), str(total)]
    try:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": f"timeout after {timeout}s"}
    if proc.returncode != 0 and not out_file.is_file():
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": f"harness exit {proc.returncode}: {proc.stderr.strip()[:200]}"}
    if not out_file.is_file():
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": "harness wrote no result"}
    try:
        return json.loads(out_file.read_text(encoding="utf-8"))
    except ValueError as exc:
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": f"bad harness result: {exc}"}


def _run_py_shard(run_root, path, timeout, shard, total):
    with tempfile.TemporaryDirectory() as tmp:
        return _run_python_here(run_root, run_root / path, pathlib.Path(tmp) / "r.json",
                                timeout, shard, total)


def _finish_py_shards(shards):
    merged = {"discovered": [], "outcomes": {}, "failed": [], "total": None}
    errors = []
    for res in shards:
        if res is None:
            errors.append("missing shard result")
            continue
        total = res.get("total")
        if total is not None:
            if merged["total"] is None:
                merged["total"] = total
            elif merged["total"] != total:
                errors.append(f"shard total mismatch {merged['total']} vs {total}")
        if res.get("error") and not res.get("failed"):
            errors.append(res["error"])
        merged["discovered"].extend(res.get("discovered") or [])
        merged["outcomes"].update(res.get("outcomes") or {})
        merged["failed"].extend(res.get("failed") or [])
    merged["failed"] = sorted(set(merged["failed"]))
    if merged["total"] is not None and len(merged["discovered"]) != merged["total"]:
        errors.append(f"shard names count {len(merged['discovered'])} != total {merged['total']}")
    return merged, errors


def _run_shell_here(run_root, target, timeout):
    try:
        proc = subprocess.run(["sh", str(target)], cwd=run_root, capture_output=True,
                              text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "timeout": True, "error": f"timeout after {timeout}s"}
    return {"ok": proc.returncode == 0, "timeout": False, "rc": proc.returncode,
            "error": "" if proc.returncode == 0 else f"exit {proc.returncode}"}

def _node_key(node):
    return type(node).__name__ + ":" + ast.dump(node, include_attributes=False)


def _is_assert_call(node):
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr.startswith("assert")
    if isinstance(func, ast.Name):
        return func.id.startswith("assert")
    return False


def _assert_nodes(node):
    out = []
    for item in ast.walk(node):
        if isinstance(item, ast.Assert) or _is_assert_call(item):
            out.append(item)
    out.sort(key=lambda n: (getattr(n, "lineno", 0), getattr(n, "col_offset", 0)))
    return out


def _py_test_map(text):
    tree = ast.parse(text)
    raw, errors = {}, []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        if node.name in raw:
            errors.append(f"duplicate class {node.name}")
        methods, blocked, bases = {}, set(), []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(base.attr)
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
                if item.name in methods:
                    errors.append(f"duplicate test {node.name}.{item.name}")
                methods[item.name] = item
            elif isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id.startswith("test"):
                        blocked.add(target.id)
            elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                if item.target.id.startswith("test"):
                    blocked.add(item.target.id)
        for name in blocked:
            methods.pop(name, None)
        raw[node.name] = (bases, methods, blocked)

    def resolve(cname, seen):
        if cname not in raw or cname in seen:
            return {}
        bases, methods, blocked = raw[cname]
        out = {}
        for base in bases:
            out.update(resolve(base, seen | {cname}))
        for name in blocked:
            out.pop(name, None)
        out.update(methods)
        return out

    tests = {}
    for cname in raw:
        for mname, node in resolve(cname, set()).items():
            tests[f"{cname}.{mname}"] = node
    return tests, errors
def _script_assertions(text):
    tree = ast.parse(text)
    return _assert_nodes(tree)


def _py_body_statements(node):
    return [item for item in node.body
            if not (isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant)
                    and isinstance(item.value.value, str))]


def _py_candidates(base_text, head_text, test_name):
    if test_name == "__main__":
        base_tree, head_tree = ast.parse(base_text), ast.parse(head_text)
        base_nodes = _assert_nodes(base_tree)
        head_nodes = _assert_nodes(head_tree)
        style = "assert"
        if not base_nodes:
            style = "fail"
            base_nodes = _py_body_statements(base_tree)
            head_nodes = _py_body_statements(head_tree)
    else:
        base_tests, base_errors = _py_test_map(base_text)
        if base_errors:
            return [], "; ".join(base_errors)
        head_tests, head_errors = _py_test_map(head_text)
        if head_errors:
            return [], "; ".join(head_errors)
        base_test = base_tests.get(test_name)
        head_test = head_tests.get(test_name)
        if base_test is None:
            return [], f"old test {test_name} not found in base file"
        if head_test is None:
            return [], f"old test {test_name} is missing from PR version"
        base_nodes = _assert_nodes(base_test)
        if base_nodes:
            style = "assert"
            head_nodes = _assert_nodes(head_test)
        else:
            style = "fail"
            base_nodes = _py_body_statements(base_test)
            head_nodes = _py_body_statements(head_test)
    if not base_nodes:
        return [], f"old test {test_name} has no old assertion or statement to plant before"
    located = []
    for base_node in base_nodes:
        key = _node_key(base_node)
        match = next((n for n in head_nodes if _node_key(n) == key), None)
        if match is None:
            return [], (f"old test {test_name}: old assertion/statement removed or moved: "
                        f"line {base_node.lineno}")
        located.append((base_node, match, style))
    return located, None


def _py_bomb_line(node, line, style):
    indent = line[:len(line) - len(line.lstrip())]
    if style == "fail":
        return indent + 'self.fail("canary")\n'
    if isinstance(node, ast.Assert):
        return indent + "assert 1 == 2\n"
    return indent + "self.assertEqual(1, 2)\n"


def _py_insert_bombs(head_text, targets):
    lines = head_text.splitlines(True)
    for line_no, node, style in sorted(targets, key=lambda x: x[0], reverse=True):
        idx = max(0, min(len(lines), line_no - 1))
        source = lines[idx] if idx < len(lines) else ""
        lines.insert(idx, _py_bomb_line(node, source, style))
    return "".join(lines)

def _plan_passed(plan_log):
    if not plan_log:
        return None
    path = pathlib.Path(plan_log)
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    mapping = {}
    rx = re.compile(r"^(test_\w+) \(([\w.]+)\) \.\.\. ok$", re.M)
    for match in rx.finditer(text):
        parts = match.group(2).split(".")
        if len(parts) >= 2:
            mapping.setdefault(parts[0], set()).add(".".join(parts[1:]))
    return mapping


def _last_test_name(name):
    return str(name).rsplit(".", 1)[-1] if "." in str(name) else str(name).split("::")[-1]


def _py_check(base_text, head_text, path, files, timeout, root=None, checkout_ref=None,
              plan_log=None, allowed_tests=()):
    errors = []
    allowed = set(allowed_tests or ())
    base_names = [n for n in recognize_old_tests(path, base_text)
                  if _last_test_name(n) not in allowed]
    if not base_names:
        return []
    candidate_errors = []
    located_by_test = {}
    for name in base_names:
        located, err = _py_candidates(base_text, head_text, name)
        if err:
            candidate_errors.append(f"old assertion missing: {err}")
        else:
            located_by_test[name] = located
    bomb_texts = {}
    if not candidate_errors:
        for label, pick in (("first", 0), ("last", -1)):
            targets = []
            for name, located in located_by_test.items():
                if not located:
                    candidate_errors.append(f"old test {name} has no old assertion/statement")
                    continue
                _base_node, head_node, style = located[pick]
                targets.append((head_node.lineno, head_node, style))
            if not candidate_errors:
                bomb_texts[label] = _py_insert_bombs(head_text, targets)
    plan_names = None
    if plan_log:
        parsed = _plan_passed(plan_log)
        if parsed is not None:
            stem = pathlib.Path(path).stem
            if stem in parsed:
                plan_names = parsed[stem]
    passes = [("gate1", base_text)]
    if plan_names is None:
        passes.append(("gate3", head_text))
    for label in ("first", "last"):
        if label in bomb_texts:
            passes.append((label, bomb_texts[label]))
    results = {}
    try:
        with _pass_roots(root, checkout_ref, len(passes), timeout) as roots:
            for (name, text), run_root in zip(passes, roots):
                _prepare_sandbox(run_root, files, path, text)
            with concurrent.futures.ThreadPoolExecutor(max_workers=_workers()) as pool:
                futures = {}
                for shard in range(4):
                    for idx, (name, _text) in enumerate(passes):
                        fut = pool.submit(_run_py_shard, roots[idx], path, timeout, shard, 4)
                        futures[(name, shard)] = fut
                for (name, shard), fut in futures.items():
                    try:
                        res = fut.result()
                    except Exception as exc:
                        res = {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                               "error": f"worker failed: {exc}"}
                    results.setdefault(name, [None] * 4)[shard] = res
    except Exception as exc:
        return [f"gate 1: sandbox failed: {exc}"]
    gate1, gate1_err = _finish_py_shards(results.get("gate1", []))
    errors.extend(f"gate 1: {e}" for e in gate1_err)
    old_names = [n for n in gate1["discovered"]
                 if _last_test_name(n) not in allowed]
    if not base_names and not old_names:
        return []
    if not old_names:
        errors.append("gate 1: no old tests discovered")
    if set(old_names) != set(base_names):
        errors.append(f"gate 1: discovered names differ from source: "
                      f"{sorted(set(old_names) ^ set(base_names))}")
    for name in old_names:
        if gate1["outcomes"].get(name) != "pass":
            errors.append(f"gate 1: old test {name} did not pass on new code")
    if plan_names is not None:
        for name in old_names:
            if name not in plan_names:
                errors.append(f"gate 3: old test {name} did not pass in plan results")
    else:
        gate3, gate3_err = _finish_py_shards(results.get("gate3", []))
        errors.extend(f"gate 3: {e}" for e in gate3_err)
        for name in old_names:
            if gate3["outcomes"].get(name) != "pass":
                got = gate3["outcomes"].get(name, "not run")
                errors.append(f"gate 3: old test {name} did not pass in PR file ({got})")
    if candidate_errors:
        errors.extend(f"gate 2: {e}" for e in candidate_errors)
    else:
        for label in ("first", "last"):
            run, shard_errs = _finish_py_shards(results.get(label, []))
            errors.extend(f"gate 2: {label} {e}" for e in shard_errs)
            failed = set(run["failed"])
            for name in old_names:
                got = run["outcomes"].get(name, "not run")
                if name not in failed:
                    errors.append(f"gate 2: {label} bomb did not turn {name} red ({got})")
    return errors

def _shell_assertion_lines(text):
    lines = text.splitlines()
    result = []
    skip = re.compile(
        r"^(?:#|set\s|export\s|echo\s|printf\s|exit\s|cd\s|unset\s|trap\s|"
        r"[A-Za-z_][A-Za-z0-9_]*=|(?:function\s+)?[A-Za-z_][A-Za-z0-9_]*\s*\(\))")
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or skip.match(stripped):
            continue
        result.append((idx, line))
    if result:
        return result
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            result.append((idx, line))
    return result


def _shell_insert_bomb(text, line_no):
    lines = text.splitlines(True)
    idx = max(0, min(len(lines), line_no - 1))
    source = lines[idx] if idx < len(lines) else ""
    indent = source[:len(source) - len(source.lstrip())]
    lines.insert(idx, indent + "(exit 97)\n")
    return "".join(lines)


def _shell_function_names(text):
    names = set()
    for line in text.splitlines():
        stripped = line.split("#", 1)[0].strip()
        match = re.match(r"^(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*\)", stripped)
        if match:
            names.add(match.group(1))
        match = re.match(r"^function\s+([A-Za-z_][A-Za-z0-9_]*)", stripped)
        if match:
            names.add(match.group(1))
    return names


def _shell_command_words(text):
    words = set()
    keywords = {"if", "then", "else", "elif", "while", "until", "do", "fi", "done", "{", "}", "!"}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for segment in re.split(r"\|\||&&|[;|]", stripped):
            part = segment.strip()
            part = re.sub(r"^(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)+", "", part)
            tokens = part.split()
            while tokens and tokens[0] in keywords:
                tokens.pop(0)
            if tokens:
                words.add(tokens[0])
    return words


def _shell_shadow_errors(base_text, head_text):
    new_funcs = _shell_function_names(head_text) - _shell_function_names(base_text)
    old_words = _shell_command_words(base_text)
    return [f"gate 2: PR adds shell function {name} shadowing an old shell command"
            for name in sorted(new_funcs & old_words)]


def _shell_check(base_text, head_text, path, files, timeout, root=None, checkout_ref=None,
                 allowed_tests=()):
    if "__main__" in set(allowed_tests or ()) or path in set(allowed_tests or ()):
        return []
    errors = _shell_shadow_errors(base_text, head_text)
    old_lines = _shell_assertion_lines(base_text)
    if not old_lines:
        errors.append("gate 2: old shell test has no old assertion to plant before")
    head_lines = head_text.splitlines()
    located = []
    cursor = 0
    for idx, line in old_lines:
        target = line.strip()
        found = None
        for i in range(cursor, len(head_lines)):
            if head_lines[i].strip() == target:
                found = i + 1
                cursor = i + 1
                break
        if found is None:
            errors.append(f"gate 2: old shell assertion removed or moved: line {idx}: {target}")
        else:
            located.append(found)
    bomb_texts = {}
    if located:
        bomb_texts["first"] = _shell_insert_bomb(head_text, located[0])
        bomb_texts["last"] = _shell_insert_bomb(head_text, located[-1])
    passes = [("gate1", base_text), ("gate3", head_text)]
    for label in ("first", "last"):
        if label in bomb_texts:
            passes.append((label, bomb_texts[label]))
    results = {}
    try:
        with _pass_roots(root, checkout_ref, len(passes), timeout) as roots:
            for (name, text), run_root in zip(passes, roots):
                _prepare_sandbox(run_root, files, path, text)
            with concurrent.futures.ThreadPoolExecutor(max_workers=_workers()) as pool:
                futures = {}
                for idx, (name, _text) in enumerate(passes):
                    futures[name] = pool.submit(_run_shell_here, roots[idx], roots[idx] / path,
                                                timeout)
                for name, fut in futures.items():
                    try:
                        results[name] = fut.result()
                    except Exception as exc:
                        results[name] = {"ok": False, "timeout": False, "error": str(exc)}
    except Exception as exc:
        return [f"gate 1: sandbox failed: {exc}"]
    if not results.get("gate1", {}).get("ok"):
        errors.append(f"gate 1: base old shell test failed: {results.get('gate1', {}).get('error')}")
    if not results.get("gate3", {}).get("ok"):
        errors.append(f"gate 3: PR old shell test failed: {results.get('gate3', {}).get('error')}")
    if errors:
        return errors
    for label in ("first", "last"):
        run = results.get(label, {})
        if run.get("ok") or run.get("timeout"):
            errors.append(f"gate 2: {label} bomb did not turn shell old test red")
    return errors

def check_change(base_text, head_text, path="tools/tests/test_x.py", files=None,
                 timeout=TIMEOUT_SECONDS, root=None, checkout_ref=None, plan_log=None,
                 allowed_tests=()):
    """Return error strings; an empty list means the test-file change is clean."""
    lang = language_of(path)
    if lang == "python":
        return _py_check(base_text, head_text, path, files, timeout, root, checkout_ref,
                         plan_log, allowed_tests)
    if lang == "shell":
        return _shell_check(base_text, head_text, path, files, timeout, root, checkout_ref,
                            allowed_tests)
    if lang == "rust":
        return _rust_mod().rust_check(base_text, head_text, path, files, timeout, root,
                                      checkout_ref, allowed_tests)
    return [f"unsupported test file: {path}"]


def recognize_old_tests(path, text):
    """List old test names from a source file (Rust names include fn names)."""
    lang = language_of(path)
    if lang == "python":
        try:
            tests, _errors = _py_test_map(text)
        except SyntaxError:
            return []
        return list(tests) if tests else ["__main__"]
    if lang == "shell":
        return ["__main__"]
    if lang == "rust":
        names = []
        pending = False
        for line in text.splitlines():
            stripped = line.strip()
            if re.match(r"#\[\s*(?:tokio::)?test\b", stripped):
                pending = True
                continue
            if pending and stripped.startswith("#["):
                continue
            if pending:
                match = re.match(r"(?:pub\s+)?(?:async\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)", stripped)
                if match:
                    names.append(match.group(1))
                pending = False
        return names
    return []


def insert_rust_assertion(text, line_no):
    """Insert assert_eq!(1, 2); immediately before the given 1-based line."""
    lines = text.splitlines(True)
    idx = max(0, min(len(lines), line_no - 1))
    source = lines[idx] if idx < len(lines) else ""
    indent = source[:len(source) - len(source.lstrip())]
    lines.insert(idx, indent + "assert_eq!(1, 2);\n")
    return "".join(lines)


def rust_old_assertion_lines(text):
    """Return 1-based lines with Rust assertions/macros usable for planting."""
    found = []
    pattern = re.compile(r"\b(?:debug_)?assert(?:_eq|_ne|_matches)?!\s*\(|\bpanic!\s*\(")
    for idx, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("//"):
            continue
        if pattern.search(line):
            found.append(idx)
    return found


def _git_text(root, rev, path):
    proc = subprocess.run(["git", "-C", str(root), "show", f"{rev}:{path}"],
                          capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    if proc.returncode != 0:
        return None
    return proc.stdout


def _is_old_test_path(path):
    name = pathlib.Path(path).name
    parts = pathlib.Path(path).parts
    if path.startswith("tools/tests/") and name.endswith((".py", ".sh")):
        return True
    if name.endswith(".rs") and "tests" in parts and parts[0] in ("crates", "tests"):
        return True
    return False


def changed_old_test_files(root, base="origin/main", head="HEAD"):
    proc = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-status", "--find-renames", base, head],
        capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    if proc.returncode != 0:
        raise RuntimeError(f"git diff failed: {proc.stderr.strip()[:300]}")
    files = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status, path = parts[0], parts[1]
        if status.startswith(("R", "C")) and len(parts) >= 3:
            old_path = parts[1]
            if _git_text(root, base, old_path) is not None and _is_old_test_path(old_path):
                files.append(old_path)
            continue
        if status == "A":
            continue
        if not _is_old_test_path(path):
            continue
        if _git_text(root, base, path) is None:
            continue
        files.append(path)
    return files

def _parse_iso(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError):
        return 0.0


def _flatten_json_list(value):
    out = []
    if isinstance(value, list):
        for item in value:
            if isinstance(item, list):
                out.extend(item)
            else:
                out.append(item)
    return out


def _test_change_ok_state(root, head, timeline_path, comments_path):
    try:
        timeline = _flatten_json_list(json.loads(pathlib.Path(timeline_path).read_text(encoding="utf-8")))
        comments = _flatten_json_list(json.loads(pathlib.Path(comments_path).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return False, "timeline/comments unreadable"
    proc = subprocess.run(["git", "-C", str(root), "rev-parse", head],
                          capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    head_sha = proc.stdout.strip()
    proc2 = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%ct", head],
                           capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    try:
        commit_ts = int(proc2.stdout.strip())
    except ValueError:
        commit_ts = 0
    repo = os.environ.get("OA_REPO") or os.environ.get("GITHUB_REPOSITORY") or "123oqwe/misc-rs"
    owner = repo.split("/", 1)[0]
    active = {}
    for ev in timeline:
        if not isinstance(ev, dict) or not isinstance(ev.get("label"), dict):
            continue
        label = ev["label"].get("name")
        if label and ev.get("event") == "labeled":
            active[label] = ev
        elif label and ev.get("event") == "unlabeled":
            active.pop(label, None)
    ev = active.get("test-change-ok")
    if ev is None:
        return False, "test-change-ok not set"
    actor = (ev.get("actor") or {}).get("login") if isinstance(ev.get("actor"), dict) else None
    fresh = _parse_iso(ev.get("created_at")) >= commit_ts
    actor_ok = actor == owner and ev.get("performed_via_github_app") is None
    comment_ok = any(isinstance(c, dict) and ((c.get("user") or {}).get("login") == owner)
                     and (c.get("body") or "").strip() ==
                     f"ok test-change-ok {head_sha}" for c in comments)
    if not fresh:
        return False, f"test-change-ok was set before {head_sha[:7]}"
    if not actor_ok:
        return False, "test-change-ok was not set by the dispatcher"
    if not comment_ok:
        return False, f"test-change-ok has no ok comment for {head_sha[:7]}"
    return True, ""


def _card_replaces(root, card_id):
    if not card_id:
        return {}
    out = {}
    for path in sorted((pathlib.Path(root) / "docs" / "tasks").glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        tasks = data.get("tasks", []) if isinstance(data, dict) else []
        for task in tasks:
            if not isinstance(task, dict) or task.get("id") != card_id:
                continue
            for rep in task.get("replaces") or []:
                if isinstance(rep, dict) and isinstance(rep.get("test"), str) and "::" in rep["test"]:
                    p, name = rep["test"].split("::", 1)
                    out.setdefault(p, set()).add(name.split("::")[-1])
            return out
    return out


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    root = pathlib.Path.cwd()
    base, head = "origin/main", "HEAD"
    timeout = TIMEOUT_SECONDS
    plan_log = os.environ.get("OA_PLAN_LOG")
    card_id = os.environ.get("OA_CARD") or ""
    for flag, attr in (("--root", "root"), ("--base", "base"), ("--head", "head"),
                       ("--timeout", "timeout"), ("--plan-log", "plan_log"),
                       ("--card", "card_id")):
        if flag in args:
            idx = args.index(flag)
            if idx + 1 >= len(args):
                print(f"missing value for {flag}", file=sys.stderr)
                return 2
            value = args[idx + 1]
            del args[idx:idx + 2]
            if flag == "--root":
                root = pathlib.Path(value)
            elif flag == "--base":
                base = value
            elif flag == "--head":
                head = value
            elif flag == "--timeout":
                timeout = float(value)
            elif flag == "--plan-log":
                plan_log = value
            else:
                card_id = value
    if args:
        print("usage: old_tests.py [--root DIR] [--base REV] [--head REV] "
              "[--timeout SEC] [--plan-log FILE] [--card ID]", file=sys.stderr)
        return 2
    errors = []
    try:
        files = changed_old_test_files(root, base, head)
    except RuntimeError as exc:
        print("ERROR", exc)
        print("old_tests: 1 problem(s)")
        return 1
    if not files:
        print("old_tests: 0 problem(s)")
        return 0
    valid_tc = False
    timeline = os.environ.get("OA_TIMELINE_JSON")
    comments = os.environ.get("OA_COMMENTS_JSON")
    if timeline and comments:
        valid_tc, why = _test_change_ok_state(root, head, timeline, comments)
        if why and "not set" not in why:
            print("NOTE test-change-ok:", why)
    if valid_tc:
        for path in files:
            base_text = _git_text(root, base, path) or ""
            names = recognize_old_tests(path, base_text) or ["__main__"]
            print(f"ALLOW test-change-ok: {path}: {', '.join(names)}")
        print("old_tests: 0 problem(s)")
        return 0
    replaces = _card_replaces(root, card_id)
    for path in sorted(replaces):
        for name in sorted(replaces[path]):
            print(f"ALLOW replaces: {path}::{name}")
    for path in files:
        base_text = _git_text(root, base, path)
        head_text = _git_text(root, head, path)
        if base_text is None:
            errors.append(f"{path}: old test file missing on base")
            continue
        if head_text is None:
            errors.append(f"{path}: old test file deleted or renamed")
            continue
        lang = language_of(path)
        started = time.monotonic()
        if lang == "rust":
            # Rust old tests run through cargo in rust_check.
            errs = check_change(base_text, head_text, path, timeout=timeout, root=root,
                                checkout_ref=head, plan_log=plan_log,
                                allowed_tests=replaces.get(path, set()))
        else:
            errs = check_change(base_text, head_text, path, timeout=timeout, root=root,
                                checkout_ref=head, plan_log=plan_log,
                                allowed_tests=replaces.get(path, set()))
        elapsed = time.monotonic() - started
        print(f"FILE {path} elapsed={elapsed:.3f}s result={'FAIL' if errs else 'PASS'}")
        errors.extend(f"{path}: {err}" for err in errs)
    for err in errors:
        print("ERROR", err)
    print(f"old_tests: {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
