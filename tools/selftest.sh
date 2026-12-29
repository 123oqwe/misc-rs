#!/bin/sh
cd "$(dirname "$0")/.." || exit 1
unset GITHUB_EVENT_PATH OA_PR
failed=0
fail() { echo "FAILED: $1"; failed=1; }

python3 -I - <<'PY' || failed=1
import ast
import pathlib
import re
import subprocess
import sys
import tempfile


def only_comments(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return all(not line.strip() or line.lstrip().startswith("#") for line in lines)


def class_rows(path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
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


def expected_count(name):
    script = (
        "import sys, unittest\n"
        "suite = unittest.defaultTestLoader.discover('tools/tests', pattern=sys.argv[1])\n"
        "print(suite.countTestCases())\n"
    )
    proc = subprocess.run(
        ["python3", "-I", "-c", script, name],
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        return None
    lines = proc.stdout.strip().splitlines()
    return int(lines[-1]) if lines and lines[-1].isdigit() else None


def ran_count(text):
    return sum(int(n) for n in re.findall(r"Ran (\d+) tests?", text))


def spawn(path, work):
    name = path.name
    runs = []
    groups = shards(path) if name == "test_checks.py" else []
    if groups:
        for i, group in enumerate(groups):
            out = work / f"{name}.{i}.out"
            fh = out.open("wb")
            proc = subprocess.Popen(
                ["python3", "-I", str(path), "-v", *group],
                stdout=fh,
                stderr=subprocess.STDOUT,
            )
            runs.append((proc, fh, out))
        return runs
    out = work / f"{name}.out"
    fh = out.open("wb")
    proc = subprocess.Popen(
        ["python3", "-I", "-m", "unittest", "discover", "-s", "tools/tests",
         "-p", name, "-v"],
        stdout=fh,
        stderr=subprocess.STDOUT,
    )
    runs.append((proc, fh, out))
    return runs


def main():
    files = sorted(pathlib.Path("tools/tests").glob("test_*.py"))
    pending = []
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        for path in files:
            pending.append((path, spawn(path, work)))
        chunks = []
        failures = []
        details = []
        total_ran = 0
        total_expected = 0
        for path, runs in pending:
            parts = []
            rc_any = 0
            counts = 0
            for proc, fh, out in runs:
                rc = proc.wait()
                fh.close()
                if rc != 0:
                    rc_any = rc
                text = out.read_text(encoding="utf-8", errors="replace")
                parts.append(text)
                counts += ran_count(text)
            expected = expected_count(path.name)
            if expected is None:
                ok_count = False
                details.append(f"python {path}: unittest 数不出条数")
            else:
                total_expected += expected
                total_ran += counts
                ok_count = counts == expected
                if not ok_count:
                    details.append(
                        f"python {path}: 跑了 {counts} 条，unittest 数是 {expected} 条"
                    )
            text = "".join(parts)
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
