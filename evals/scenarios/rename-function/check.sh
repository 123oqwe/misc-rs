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
PY
find . -name '*.py' -exec python3 -I -B -m py_compile {} +
python3 test_calc.py > /dev/null
