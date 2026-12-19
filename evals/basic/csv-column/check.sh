#!/bin/sh
set -e
expected=$(printf 'Ann\nBen\nCid')
test "$(cat names.txt)" = "$expected"
