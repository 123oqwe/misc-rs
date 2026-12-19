#!/bin/sh
set -e
expected=$(printf '# Project\n\nThis project prints a greeting.')
test "$(cat README.md)" = "$expected"
