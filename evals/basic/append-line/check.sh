#!/bin/sh
set -e
expected=$(printf 'buy milk\nwalk the dog\ncall mom')
test "$(cat todo.txt)" = "$expected"
