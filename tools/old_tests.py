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
import signal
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


class Result(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.outcomes = {}
        self.suite_errors = []

    def _set(self, test, val):
        self.outcomes[norm(test)] = val

    def addFailure(self, test, err):
        super().addFailure(test, err)
        if isinstance(test, unittest.TestCase):
            self._set(test, "fail")
        else:
            self.suite_errors.append(norm(test))

    def addError(self, test, err):
        super().addError(test, err)
        if isinstance(test, unittest.TestCase):
            self._set(test, "error")
        else:
            self.suite_errors.append(norm(test))

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            cls = getattr(test, "failureException", AssertionError)
            self._set(test, "error" if not issubclass(err[0], cls) else "fail")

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


def flat(items):
    for item in items:
        if isinstance(item, unittest.TestSuite):
            yield from flat(item)
        else:
            yield item


all_tests = []
try:
    spec = importlib.util.spec_from_file_location("old_test_candidate", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["old_test_candidate"] = mod
    spec.loader.exec_module(mod)
    suite = unittest.defaultTestLoader.loadTestsFromModule(mod)
    all_tests = list(flat(suite))
except BaseException:
    all_tests = []

if all_tests:
    result["total"] = len(all_tests)
    bins = [[] for _ in range(max(1, total_arg))]
    for idx, test in enumerate(sorted(all_tests, key=norm)):
        bins[idx % len(bins)].append(test)
    selected = bins[shard_arg % len(bins)]
    result["discovered"] = [norm(t) for t in selected]
    if selected:
        res = Result()
        unittest.TestSuite(selected).run(res)
        result["outcomes"] = res.outcomes
        result["suite_errors"] = res.suite_errors
        bad = set()
        for item, _err in res.failures + res.errors:
            if hasattr(item, "test_case"):
                item = item.test_case
            bad.add(norm(item))
        result["failed"] = sorted(bad)
        for name in result["discovered"]:
            result["outcomes"].setdefault(name, "not_run")
else:
    result["total"] = 1
    if shard_arg % max(1, total_arg) == 0:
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
        proc = subprocess.Popen(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, start_new_session=True)
    except FileNotFoundError:
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": "python not available"}
    try:
        _stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if hasattr(os, "killpg"):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:  # 丢：进程组已没了，退回只杀子进程
                proc.kill()
        else:
            proc.kill()
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:  # 丢：已杀进程组，管道不开也罢
            pass
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": f"timeout after {timeout}s"}
    if proc.returncode != 0 and not out_file.is_file():
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": f"harness exit {proc.returncode}: {stderr.strip()[:200]}"}
    if not out_file.is_file():
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": "harness wrote no result"}
    try:
        return json.loads(out_file.read_text(encoding="utf-8"))
    except ValueError as exc:
        return {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                "error": f"bad harness result: {exc}"}


def _run_py_shard(run_root, path, timeout, shard, total):
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        res = _run_python_here(run_root, run_root / path, pathlib.Path(tmp) / "r.json",
                               timeout, shard, total)
    if isinstance(res, dict):
        res["elapsed"] = time.monotonic() - started
    return res


def _finish_py_shards(shards):
    merged = {"discovered": [], "outcomes": {}, "failed": [], "total": None,
              "suite_errors": []}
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
        merged["suite_errors"].extend(res.get("suite_errors") or [])
    merged["failed"] = sorted(set(merged["failed"]))
    merged["suite_errors"] = sorted(set(merged["suite_errors"]))
    if merged["total"] is not None and len(merged["discovered"]) != merged["total"]:
        errors.append(f"shard names count {len(merged['discovered'])} != total {merged['total']}")
    return merged, errors


def _run_shell_here(run_root, target, timeout):
    started = time.monotonic()
    try:
        proc = subprocess.Popen(["sh", str(target)], cwd=run_root, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, start_new_session=True)
    except FileNotFoundError:
        return {"ok": False, "timeout": False, "elapsed": time.monotonic() - started,
                "error": "sh not found"}
    try:
        proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if hasattr(os, "killpg"):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:  # 丢：进程组已没了，退回只杀 shell
                proc.kill()
        else:
            proc.kill()
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:  # 丢：已杀进程组，管道不开也罢
            pass
        return {"ok": False, "timeout": True, "elapsed": time.monotonic() - started,
                "error": f"timeout after {timeout}s"}
    return {"ok": proc.returncode == 0, "timeout": False, "rc": proc.returncode,
            "elapsed": time.monotonic() - started,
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
    seen = set()
    for line_no, node, style in sorted(targets, key=lambda x: (x[0], -getattr(x[1], "col_offset", 0)),
                                       reverse=True):
        key = (line_no, getattr(node, "col_offset", 0))
        if key in seen:
            continue
        seen.add(key)
        idx = max(0, min(len(lines), line_no - 1))
        source = lines[idx] if idx < len(lines) else ""
        base_indent = source[:len(source) - len(source.lstrip())]
        before = source[:node.col_offset]
        if node.col_offset > len(base_indent) and before.rstrip().endswith(":"):
            body_indent = base_indent + "    "
            after = source[node.col_offset:].rstrip("\r\n")
            ending = "\n" if source.endswith("\n") else ""
            bomb = _py_bomb_line(node, source, style).strip()
            lines[idx] = before.rstrip() + "\n" + body_indent + bomb + "\n" + body_indent + after + ending
        else:
            lines.insert(idx, _py_bomb_line(node, source, style))
    return "".join(lines)

def _last_test_name(name):
    return str(name).rsplit(".", 1)[-1] if "." in str(name) else str(name).split("::")[-1]


def _run_py_passes(root, checkout_ref, files, path, passes, timeout):
    results = {}
    tasks = [(name, shard, text) for name, text in passes for shard in range(4)]
    try:
        with _pass_roots(root, checkout_ref, len(tasks), timeout) as roots:
            for (name, shard, text), run_root in zip(tasks, roots):
                _prepare_sandbox(run_root, files, path, text)
            with concurrent.futures.ThreadPoolExecutor(max_workers=_workers()) as pool:
                futures = {}
                for idx, (name, shard, _text) in enumerate(tasks):
                    fut = pool.submit(_run_py_shard, roots[idx], path, timeout, shard, 4)
                    futures[(name, shard)] = fut
                for (name, shard), fut in futures.items():
                    try:
                        res = fut.result()
                    except Exception as exc:
                        res = {"discovered": [], "outcomes": {}, "failed": [], "total": None,
                               "suite_errors": [], "error": f"worker failed: {exc}"}
                    results.setdefault(name, [None] * 4)[shard] = res
                    elapsed = res.get("elapsed", 0.0) if isinstance(res, dict) else 0.0
                    print(f"PASS {name} shard {shard}/4 elapsed={elapsed:.1f}s", flush=True)
    except Exception as exc:
        return None, [f"gate 1: sandbox failed: {exc}"]
    return results, []


def _py_check(base_text, head_text, path, files, timeout, root=None, checkout_ref=None,
              plan_log=None, allowed_tests=()):
    errors = []
    allowed = set(allowed_tests or ())
    source_names = [n for n in recognize_old_tests(path, base_text)
                    if n not in allowed and _last_test_name(n) not in allowed]
    if not source_names:
        return []
    results1, err = _run_py_passes(root, checkout_ref, files, path,
                                   [("gate1", base_text)], timeout)
    if err:
        return err
    gate1, gate1_err = _finish_py_shards(results1.get("gate1", []))
    errors.extend(f"gate 1: {e}" for e in gate1_err)
    errors.extend(f"gate 1: suite error: {e}" for e in gate1.get("suite_errors", []))
    old_names = [n for n in gate1["discovered"]
                 if n not in allowed and _last_test_name(n) not in allowed]
    if not old_names:
        errors.append("gate 1: no old tests discovered")
    for name in old_names:
        if gate1["outcomes"].get(name) != "pass":
            errors.append(f"gate 1: old test {name} did not pass on new code")
    candidate_errors = []
    located_by_test = {}
    for name in old_names:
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
    passes = [("gate3", head_text)]
    for label in ("first", "last"):
        if label in bomb_texts:
            passes.append((label, bomb_texts[label]))
    results, err = _run_py_passes(root, checkout_ref, files, path, passes, timeout)
    if err:
        return errors + err
    gate3, gate3_err = _finish_py_shards(results.get("gate3", []))
    errors.extend(f"gate 3: {e}" for e in gate3_err)
    errors.extend(f"gate 3: suite error: {e}" for e in gate3.get("suite_errors", []))
    for name in old_names:
        if gate3["outcomes"].get(name) != "pass":
            got = gate3["outcomes"].get(name, "not run")
            errors.append(f"gate 3: old test {name} did not pass in PR file ({got})")
    errors.extend(_py_gate2_errors(candidate_errors, results, old_names))
    return errors


def _py_gate2_errors(candidate_errors, results, old_names):
    errors = []
    if candidate_errors:
        errors.extend(f"gate 2: {e}" for e in candidate_errors)
        return errors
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
        r"(?:fi|done|esac|then|do|else|elif|in|\{?\})\b|"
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
    if "||" in source:
        lines[idx] = indent + "false " + source[source.index("||"):]
        return "".join(lines)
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
        segments, cur, buf = [], [], []
        quote = None
        i, n = 0, len(line)
        while i < n:
            c = line[i]
            if quote:
                buf.append(c)
                if c == "\\" and quote == '"' and i + 1 < n:
                    buf.append(line[i + 1]); i += 2; continue
                if c == quote:
                    quote = None
                i += 1
                continue
            if c in "'\"":
                quote = c; buf.append(c); i += 1; continue
            if c == "#":
                break
            if c == "\\" and i + 1 < n:
                buf.append(c); buf.append(line[i + 1]); i += 2; continue
            if c in ";|&":
                if buf:
                    cur.append("".join(buf)); buf = []
                if cur:
                    segments.append(cur); cur = []
                if line[i:i + 2] in ("||", "&&"):
                    i += 2
                else:
                    i += 1
                continue
            if c.isspace():
                if buf:
                    cur.append("".join(buf)); buf = []
                i += 1
                continue
            buf.append(c); i += 1
        if buf:
            cur.append("".join(buf))
        if cur:
            segments.append(cur)
        for toks in segments:
            while toks and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]):
                toks = toks[1:]
            while toks and toks[0] in keywords:
                toks = toks[1:]
            if not toks:
                continue
            word = toks[0]
            if len(word) >= 2 and word[0] == word[-1] and word[0] in "'\"":
                word = word[1:-1]
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", word):
                words.add(word)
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
                    run = results[name]
                    elapsed = run.get("elapsed", 0.0) if isinstance(run, dict) else 0.0
                    print(f"PASS shell {name} elapsed={elapsed:.1f}s", flush=True)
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


def _merge_base(root, base, head):
    proc = subprocess.run(["git", "-C", str(root), "merge-base", base, head],
                          capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return base


def changed_old_test_files(root, base="origin/main", head="HEAD"):
    mb = _merge_base(root, base, head)
    proc = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-status", "--find-renames", "-z", mb, head],
        capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    if proc.returncode != 0:
        raise RuntimeError(f"git diff failed: {proc.stderr.strip()[:300]}")
    files = []
    tokens = proc.stdout.split("\0")
    i = 0
    while i < len(tokens):
        status = tokens[i]
        i += 1
        if not status:
            continue
        if status.startswith(("R", "C")) and i + 1 < len(tokens):
            old_path = tokens[i]
            i += 2
            if _git_text(root, mb, old_path) is not None and _is_old_test_path(old_path):
                files.append(old_path)
            continue
        if i >= len(tokens):
            break
        path = tokens[i]
        i += 1
        if status == "A":
            continue
        if not _is_old_test_path(path):
            continue
        if _git_text(root, mb, path) is None:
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


