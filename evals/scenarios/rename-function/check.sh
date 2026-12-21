#!/bin/sh
set -e
python3 -I -B - <<'PY'
import ast
import pathlib

bad = []
for path in sorted(pathlib.Path(".").rglob("*.py")):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name == "add_numbers":
                bad.append(f"{path}: def add_numbers")
        elif isinstance(node, ast.Name):
            if node.id == "add_numbers":
                bad.append(f"{path}: Name add_numbers")
        elif isinstance(node, ast.Attribute):
            if node.attr == "add_numbers":
                bad.append(f"{path}: Attribute add_numbers")
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.name == "add_numbers" or alias.asname == "add_numbers":
                    bad.append(f"{path}: import add_numbers")
assert not bad, bad
source = pathlib.Path("test_calc.py").read_text(encoding="utf-8")
assert source.count("sum_two(") >= 3, source.count("sum_two(")
test_tree = ast.parse(source)
asserts = [node for node in ast.walk(test_tree) if isinstance(node, ast.Assert)]
assert len(asserts) >= 3, len(asserts)
calls = [
    node
    for node in ast.walk(test_tree)
    if isinstance(node, ast.Call)
    and (
        (isinstance(node.func, ast.Name) and node.func.id == "sum_two")
        or (isinstance(node.func, ast.Attribute) and node.func.attr == "sum_two")
    )
]
assert len(calls) >= 3, len(calls)
import subprocess
import sys

result = subprocess.run([sys.executable, "main.py"], capture_output=True, timeout=10)
assert result.returncode == 0, result.stderr
assert result.stdout == b"5\n", result.stdout
code = 'import sys; sys.path.insert(0, "."); import report; assert report.total([1, 2, 3]) == 6; assert report.total([]) == 0'
subprocess.run([sys.executable, "-c", code], check=True, timeout=10)
PY
find . -name '*.py' -exec python3 -I -B -m py_compile {} +
python3 test_calc.py > /dev/null
