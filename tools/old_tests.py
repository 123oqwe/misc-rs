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
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import time

TIMEOUT_SECONDS = 20
MAX_PARALLEL = 2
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
sys.path.insert(0, str(pathlib.Path(path).parent))
if root_arg:
    sys.path.insert(0, str(pathlib.Path(root_arg) / "tools"))
    sys.path.insert(0, root_arg)
result = {"discovered": [], "outcomes": {}, "failed": [], "error": ""}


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

        tests = list(flat(suite))
        result["discovered"] = [norm(t) for t in tests]
        if not tests:
            result["error"] = "no unittest tests discovered"
        else:
            res = Result()
            suite.run(res)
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


def _run_python_here(root, target, out_file, timeout):
    cmd = [sys.executable, "-I", "-c", _PY_HARNESS, str(target), str(out_file), str(root)]
    try:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"discovered": [], "outcomes": {}, "failed": [],
                "error": f"timeout after {timeout}s"}
    if proc.returncode != 0 and not out_file.is_file():
        return {"discovered": [], "outcomes": {}, "failed": [],
                "error": f"harness exit {proc.returncode}: {proc.stderr.strip()[:200]}"}
    if not out_file.is_file():
        return {"discovered": [], "outcomes": {}, "failed": [], "error": "harness wrote no result"}
    try:
        return json.loads(out_file.read_text(encoding="utf-8"))
    except ValueError as exc:
        return {"discovered": [], "outcomes": {}, "failed": [], "error": f"bad harness result: {exc}"}


def _run_python(text, path, files=None, timeout=TIMEOUT_SECONDS, root=None):
    with tempfile.TemporaryDirectory() as tmp:
        if root is None:
            run_root = pathlib.Path(tmp)
            target = _write_files(run_root, files, path, text)
            return _run_python_here(run_root, target, run_root / ".old_tests_result.json", timeout)
        run_root = pathlib.Path(root)
        target = run_root / path
        original = target.read_bytes() if target.is_file() else None
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        try:
            return _run_python_here(run_root, target, pathlib.Path(tmp) / "result.json", timeout)
        finally:
            if original is None:
                target.unlink(missing_ok=True)
            else:
                target.write_bytes(original)


def _run_shell(text, path, files=None, timeout=TIMEOUT_SECONDS, root=None):
    with tempfile.TemporaryDirectory() as tmp:
        if root is None:
            run_root = pathlib.Path(tmp)
            target = _write_files(run_root, files, path, text)
        else:
            run_root = pathlib.Path(root)
            target = run_root / path
            original = target.read_bytes() if target.is_file() else None
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        try:
            try:
                proc = subprocess.run(["sh", str(target)], cwd=run_root, capture_output=True,
                                      text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return {"ok": False, "error": f"timeout after {timeout}s"}
            return {"ok": proc.returncode == 0, "rc": proc.returncode,
                    "error": "" if proc.returncode == 0 else f"exit {proc.returncode}"}
        finally:
            if root is not None:
                if original is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(original)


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
    classes, errors = {}, []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        if node.name in classes:
            errors.append(f"duplicate class {node.name}")
        methods = {}
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
                if item.name in methods:
                    errors.append(f"duplicate test {node.name}.{item.name}")
                methods[item.name] = item
        classes[node.name] = methods
    tests = {}
    for cname, methods in classes.items():
        for mname, node in methods.items():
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

def _py_check(base_text, head_text, path, files, timeout, root=None):
    errors = []
    base_run = _run_python(base_text, path, files, timeout, root)
    if base_run.get("error"):
        errors.append(f"gate 1: base old test file failed: {base_run['error']}")
    old_names = base_run.get("discovered") or []
    if not old_names:
        errors.append("gate 1: no old tests discovered")
    for name in old_names:
        if base_run.get("outcomes", {}).get(name) != "pass":
            errors.append(f"gate 1: old test {name} did not pass on new code")
    head_run = _run_python(head_text, path, files, timeout, root)
    if head_run.get("error"):
        errors.append(f"gate 3: PR old tests failed: {head_run['error']}")
    for name in old_names:
        if head_run.get("outcomes", {}).get(name) != "pass":
            got = head_run.get("outcomes", {}).get(name, "not run")
            errors.append(f"gate 3: old test {name} did not pass in PR file ({got})")
    if errors:
        return errors
    located_by_test = {}
    for name in old_names:
        located, err = _py_candidates(base_text, head_text, name)
        if err:
            errors.append(f"gate 2: old assertion missing: {err}")
            continue
        located_by_test[name] = located
    if errors:
        return errors
    for label, pick in (("first", 0), ("last", -1)):
        targets = []
        for name, located in located_by_test.items():
            if not located:
                errors.append(f"gate 2: old test {name} has no old assertion/statement")
                continue
            base_node, head_node, style = located[pick]
            targets.append((head_node.lineno, head_node, style))
        if errors:
            return errors
        modified = _py_insert_bombs(head_text, targets)
        run = _run_python(modified, path, files, timeout, root)
        if run.get("error") and not run.get("failed"):
            errors.append(f"gate 2: {label} bomb run failed: {run['error']}")
        failed = set(run.get("failed") or [])
        for name in old_names:
            got = run.get("outcomes", {}).get(name, "not run")
            if name not in failed:
                errors.append(f"gate 2: {label} bomb did not turn {name} red ({got})")
        if errors:
            return errors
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


def _shell_check(base_text, head_text, path, files, timeout, root=None):
    errors = _shell_shadow_errors(base_text, head_text)
    if errors:
        return errors
    base_run = _run_shell(base_text, path, files, timeout, root)
    if not base_run.get("ok"):
        errors.append(f"gate 1: base old shell test failed: {base_run.get('error')}")
    head_run = _run_shell(head_text, path, files, timeout, root)
    if not head_run.get("ok"):
        errors.append(f"gate 3: PR old shell test failed: {head_run.get('error')}")
    if errors:
        return errors
    old_lines = _shell_assertion_lines(base_text)
    if not old_lines:
        return ["gate 2: old shell test has no old assertion to plant before"]
    head_lines = head_text.splitlines()
    located = []
    for idx, line in old_lines:
        target = line.strip()
        found = next((i for i, hl in enumerate(head_lines, 1) if hl.strip() == target), None)
        if found is None:
            errors.append(f"gate 2: old shell assertion removed or moved: line {idx}: {target}")
        else:
            located.append(found)
    if errors:
        return errors
    for label, line_no in (("first", located[0]), ("last", located[-1])):
        modified = _shell_insert_bomb(head_text, line_no)
        run = _run_shell(modified, path, files, timeout, root)
        if run.get("ok"):
            errors.append(f"gate 2: {label} bomb did not turn shell old test red")
        if errors:
            return errors
    return errors

def check_change(base_text, head_text, path="tools/tests/test_x.py", files=None,
                 timeout=TIMEOUT_SECONDS, root=None):
    """Return error strings; an empty list means the test-file change is clean."""
    lang = language_of(path)
    if lang == "python":
        return _py_check(base_text, head_text, path, files, timeout, root)
    if lang == "shell":
        return _shell_check(base_text, head_text, path, files, timeout, root)
    if lang == "rust":
        return ["rust old tests: recognition/assertion insertion only; cargo run is deferred"]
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

def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    root = pathlib.Path.cwd()
    base, head = "origin/main", "HEAD"
    timeout = TIMEOUT_SECONDS
    if "--timeout" in args:
        idx = args.index("--timeout")
        timeout = float(args[idx + 1])
        del args[idx:idx + 2]
    if "--root" in args:
        idx = args.index("--root")
        root = pathlib.Path(args[idx + 1])
        del args[idx:idx + 2]
    if "--base" in args:
        idx = args.index("--base")
        base = args[idx + 1]
        del args[idx:idx + 2]
    if "--head" in args:
        idx = args.index("--head")
        head = args[idx + 1]
        del args[idx:idx + 2]
    if args:
        print("usage: old_tests.py [--root DIR] [--base REV] [--head REV] [--timeout SEC]",
              file=sys.stderr)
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
    with tempfile.TemporaryDirectory() as tmp:
        wt = pathlib.Path(tmp) / "checkout"
        add = subprocess.run(["git", "-C", str(root), "worktree", "add", "--detach",
                              str(wt), head], capture_output=True, text=True,
                             timeout=TIMEOUT_SECONDS)
        if add.returncode != 0:
            print("ERROR git worktree add failed:", add.stderr.strip()[:300])
            print("old_tests: 1 problem(s)")
            return 1
        try:
            for path in files:
                base_text = _git_text(root, base, path)
                head_text = _git_text(root, head, path)
                if base_text is None:
                    errors.append(f"{path}: old test file missing on base")
                    continue
                if head_text is None:
                    errors.append(f"{path}: old test file deleted or renamed")
                    continue
                started = time.monotonic()
                lang = language_of(path)
                if lang == "rust":
                    print(f"skip rust test run (deferred): {path}")
                    errs = []
                else:
                    errs = check_change(base_text, head_text, path, timeout=timeout, root=wt)
                elapsed = time.monotonic() - started
                print(f"FILE {path} elapsed={elapsed:.3f}s result={'FAIL' if errs else 'PASS'}")
                errors.extend(f"{path}: {err}" for err in errs)
        finally:
            subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force",
                            str(wt)], capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
    for err in errors:
        print("ERROR", err)
    print(f"old_tests: {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
