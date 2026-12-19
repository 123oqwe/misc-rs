#!/bin/sh
set -e
expected=$(printf 'Ann\nBen\nMia\nZoe')
test "$(cat sorted.txt)" = "$expected"
