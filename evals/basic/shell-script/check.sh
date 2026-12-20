#!/bin/sh
set -e
expected=$(printf 'Hi, Ann\nHi, Bo')
test "$(sh greet.sh Ann Bo)" = "$expected"
