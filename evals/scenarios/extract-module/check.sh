#!/bin/sh
set -e
test "$(grep -c 'def slugify' textlib.py)" -eq 1
test "$(grep -c 'def word_count' textlib.py)" -eq 1
if grep -q 'def slugify' utils.py; then exit 1; fi
if grep -q 'def word_count' utils.py; then exit 1; fi
grep -qE '^[[:space:]]*(from textlib import|import textlib)($|[[:space:]])' utils.py
python3 -I -B - <<'PY'
import subprocess
import sys

result = subprocess.run([sys.executable, "main.py"], capture_output=True)
assert result.returncode == 0, result.stderr
assert result.stdout == b"hello-world-again\n4\n", result.stdout
PY
python3 -I -B - <<'PY'
import sys

sys.path.insert(0, ".")
import textlib

assert textlib.slugify("A  B C") == "a-b-c"
assert textlib.word_count("one two three") == 3
assert textlib.slugify("Hello-Line") == "hello-line"
PY
