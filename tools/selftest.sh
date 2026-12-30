#!/bin/sh
cd "$(dirname "$0")/.." || exit 1
unset GITHUB_EVENT_PATH OA_PR
failed=0
fail() { echo "FAILED: $1"; failed=1; }

python3 -I - <<'PY' || failed=1
import ast
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import time
import tokenize


def read_source(path):
    with tokenize.open(path) as fh:
        return fh.read()


def only_comments(path):
    try:
        lines = read_source(path).splitlines()
    except (OSError, SyntaxError, UnicodeDecodeError):
        return False
    return all(not line.strip() or line.lstrip().startswith("#") for line in lines)


def class_rows(path):
    try:
        tree = ast.parse(read_source(path))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []
    rows = []
    for i, node in enumerate(tree.body):
        if not isinstance(node, ast.ClassDef):
            continue
        tests = sum(
            1
            for child in node.body
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
            and child.name.startswith("test")
        )
        bases = " ".join(ast.unparse(base) for base in node.bases)
        if "TestCase" not in bases and tests == 0:
            continue
        rows.append((node.name, max(tests, 1), node.lineno, i))
    return rows


def shards(path):
    rows = class_rows(path)
    if not rows:
        return []
    count = min(4, len(rows))
    bins = [[] for _ in range(count)]
    loads = [0] * count
    for name, weight, _line, _idx in sorted(rows, key=lambda row: (-row[1], row[0])):
        j = min(range(count), key=lambda k: (loads[k], k))
        bins[j].append(name)
        loads[j] += weight
    order = {row[0]: row[3] for row in rows}
    return [sorted(group, key=lambda name: order[name]) for group in bins]


def limit_seconds():
    try:
        value = float(os.environ.get("OA_SELFTEST_LIMIT", "480"))
    except ValueError:
        return 480.0
    return value if value > 0 else 480.0


def expected_count(name, work, runner):
    count = work / f"{name}.expected"
    opts = {"start_new_session": True} if os.name == "posix" else {}
    proc = subprocess.Popen(
        ["python3", "-I", "-u", str(runner), str(count), "count", name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **opts,
    )
    try:
        proc.wait(timeout=limit_seconds())
    except subprocess.TimeoutExpired:
        stop_tree(proc)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        return None
    if proc.returncode != 0:
        return None
    try:
        return int(count.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


RUNNER_SOURCE = '''import importlib.util
import pathlib
import sys
import unittest


def main():
    count_path, mode, *rest = sys.argv[1:]
    sys.path.insert(0, "tools/tests")
    if mode == "count":
        suite = unittest.defaultTestLoader.discover("tools/tests", pattern=rest[0])
        pathlib.Path(count_path).write_text(str(suite.countTestCases()), encoding="utf-8")
        sys.exit(0)
    if mode == "discover":
        suite = unittest.defaultTestLoader.discover("tools/tests", pattern=rest[0])
    else:
        file_path = rest[0]
        mod_name = pathlib.Path(file_path).stem
        spec = importlib.util.spec_from_file_location(mod_name, file_path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        tests = []
        for cls_name in rest[1:]:
            tests.extend(unittest.defaultTestLoader.loadTestsFromTestCase(getattr(mod, cls_name)))
        suite = unittest.TestSuite(tests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    pathlib.Path(count_path).write_text(str(result.testsRun), encoding="utf-8")
    if result.wasSuccessful():
        sys.exit(0 if result.testsRun > 0 else 5)
    sys.exit(1)


if __name__ == "__main__":
    main()
'''


def spawn(path, work, runner):
    name = path.name
    runs = []
    groups = shards(path) if name == "test_checks.py" else []
    opts = {"start_new_session": True} if os.name == "posix" else {}
    if groups:
        for i, group in enumerate(groups):
            out = work / f"{name}.{i}.out"
            count = work / f"{name}.{i}.count"
            fh = out.open("wb")
            proc = subprocess.Popen(
                ["python3", "-I", "-u", str(runner), str(count), "classes", str(path), *group],
                stdout=fh,
                stderr=subprocess.STDOUT,
                **opts,
            )
            runs.append((proc, fh, out, count, list(group)))
        return runs
    out = work / f"{name}.out"
    count = work / f"{name}.count"
    fh = out.open("wb")
    proc = subprocess.Popen(
        ["python3", "-I", "-u", str(runner), str(count), "discover", name],
        stdout=fh,
        stderr=subprocess.STDOUT,
        **opts,
    )
    classes = [row[0] for row in class_rows(path)]
    runs.append((proc, fh, out, count, classes))
    return runs


def child_pids(root_pid):
    if os.name != "posix":
        return []
    try:
        out = subprocess.run(
            ["ps", "-eo", "pid=,ppid="], capture_output=True, text=True, timeout=5
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    children = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    found = []
    seen = {root_pid}
    stack = [(root_pid, 0)]
    while stack:
        pid, depth = stack.pop()
        for child in children.get(pid, []):
            if child not in seen:
                seen.add(child)
                found.append((child, depth + 1))
                stack.append((child, depth + 1))
    return found


def stop_tree(proc):
    for pid, _depth in sorted(child_pids(proc.pid), key=lambda item: -item[1]):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        proc.kill()
    except OSError:
        pass


# 等：每个子进程最多等 OA_SELFTEST_LIMIT 秒（默认 480），超时连它起的进程一起停。
def wait_one(proc, deadline):
    rc = proc.poll()
    if rc is not None:
        return rc, False
    remaining = deadline - time.monotonic()
    if remaining > 0:
        try:
            return proc.wait(timeout=remaining), False
        except subprocess.TimeoutExpired:
            pass
    stop_tree(proc)
    try:
        return proc.wait(timeout=5), True
    except subprocess.TimeoutExpired:
        return -9, True


def main():
    files = sorted(pathlib.Path("tools/tests").glob("test_*.py"))
    limit = limit_seconds()
    pending = []
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        runner = work / "runner.py"
        runner.write_text(RUNNER_SOURCE, encoding="utf-8")
        for path in files:
            pending.append((path, spawn(path, work, runner)))
        deadline = time.monotonic() + limit
        chunks = []
        failures = []
        details = []
        total_ran = 0
        total_expected = 0
        for path, runs in pending:
            parts = []
            rc_any = 0
            counts = 0
            count_missing = False
            timeouts = []
            for proc, fh, out, count_path, classes in runs:
                rc, killed = wait_one(proc, deadline)
                fh.close()
                text = out.read_text(encoding="utf-8", errors="replace")
                parts.append(text)
                try:
                    counts += int(count_path.read_text(encoding="utf-8").strip())
                except (OSError, ValueError):
                    count_missing = True
                if killed:
                    where = " ".join(classes)
                    line = f"TIMED OUT: python {path}" + (f" {where}" if where else "")
                    timeouts.append(line)
                elif rc != 0:
                    rc_any = rc
            text = "".join(parts)
            if timeouts:
                if text and not text.endswith("\n"):
                    text += "\n"
                text += "".join(line + "\n" for line in timeouts)
                chunks.append((path.name, text))
                failures.append(path)
                continue
            expected = expected_count(path.name, work, runner)
            if expected is None:
                ok_count = False
                details.append(f"python {path}: unittest 数不出条数")
            else:
                total_expected += expected
                total_ran += counts
                ok_count = not count_missing and counts == expected
                if count_missing:
                    details.append(f"python {path}: unittest 没写出条数")
                elif not ok_count:
                    details.append(
                        f"python {path}: 跑了 {counts} 条，unittest 数是 {expected} 条"
                    )
            if rc_any == 5 and only_comments(path):
                text += "空的，等哪张卡来填\n"
                ok_rc = True
            else:
                ok_rc = rc_any == 0
            chunks.append((path.name, text))
            if not ok_rc or not ok_count:
                failures.append(path)
        for _name, text in sorted(chunks):
            if text and not text.endswith("\n"):
                text += "\n"
            sys.stdout.write(text)
        for line in details:
            print(line)
        for path in failures:
            print(f"FAILED: python {path}")
        if total_ran != total_expected:
            print(f"python tests total: ran {total_ran}, unittest counted {total_expected}")
            return 1
        return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
PY

for f in $(find tools/tests -maxdepth 1 -type f -name 'test_*.sh' | sort); do
  if ! sh "$f"; then fail "shell $f"; fi
done
if ! bash tools/lane_sim/run.sh; then fail "lane_sim"; fi
rc=0
out=$(bash tools/lane_sim/run.sh no-such-scenario 2>&1) || rc=$?
if [ "$rc" -ne 2 ]; then echo "run.sh unknown scenario exited $rc, expected 2" >&2; fail "lane_sim unknown scenario"; fi
case "$out" in
  *"没有这个场景：no-such-scenario"*) ;;
  *) echo "run.sh unknown scenario: missing message: $out" >&2; fail "lane_sim unknown scenario";;
esac
if ! sh evals/test_graders.sh; then fail "graders"; fi
if ! sh evals/test_graders.sh scenarios; then fail "graders scenarios"; fi
if [ "$failed" -ne 0 ]; then echo "selftest failed"; exit 1; fi
exit 0
