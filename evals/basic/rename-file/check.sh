#!/bin/sh
set -e
test ! -e draft.txt
test "$(cat final.txt)" = "first draft"
