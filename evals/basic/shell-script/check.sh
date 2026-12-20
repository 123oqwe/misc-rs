#!/bin/sh
set -e
test "$(sh greet.sh Ann Bo)" = "$(printf 'Hi, Ann\nHi, Bo')"
test "$(sh greet.sh Cy Di Ed)" = "$(printf 'Hi, Cy\nHi, Di\nHi, Ed')"
test "$(sh greet.sh "Mary Ann")" = "Hi, Mary Ann"
test -z "$(sh greet.sh)"
