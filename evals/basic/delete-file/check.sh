#!/bin/sh
set -e
test ! -e remove.log
test "$(cat keep.txt)" = "keep me"
