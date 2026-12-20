#!/bin/sh
set -e
expected=$(printf 'red\nblue\ngreen')
test "$(cat unique.txt)" = "$expected"
