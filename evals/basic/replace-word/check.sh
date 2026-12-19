#!/bin/sh
set -e
expected=$(printf 'The dog sat on the mat.\nThe dog was happy.')
test "$(cat story.txt)" = "$expected"
