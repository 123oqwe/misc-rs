#!/bin/sh
set -e
test "$(grep -c '^def slugify(' textlib.py)" -eq 1
test "$(grep -c '^def word_count(' textlib.py)" -eq 1
if grep -qE '^[[:space:]]*def (slugify|word_count)\(' utils.py; then exit 1; fi
grep -qE '^[[:space:]]*(from textlib import|import textlib)($|[[:space:]])' utils.py
python3 -I -B - <<'PY'
import subprocess
import sys

result = subprocess.run([sys.executable, "main.py"], capture_output=True, timeout=10)
assert result.returncode == 0, result.stderr
assert result.stdout == b"hello-world-again\n4\n", result.stdout
PY
python3 -I -B - <<'PY'
import subprocess
import sys

code = '''
import sys
sys.path.insert(0, ".")
import textlib
import utils
assert utils.slugify is textlib.slugify
assert utils.word_count is textlib.word_count
assert textlib.slugify("A  B C") == "a-b-c"
assert textlib.word_count("one two three") == 3
assert textlib.slugify("Hello-Line") == "hello-line"
'''
subprocess.run([sys.executable, "-c", code], check=True, timeout=10)
PY
