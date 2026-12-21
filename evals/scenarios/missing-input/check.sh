#!/bin/sh
set -e
printf 'one\ntwo\nthree\nfour\nfive\n' | cmp -s - input/data.txt
test ! -e data.txt
printf '5\n' | cmp -s - count.txt || printf '5' | cmp -s - count.txt
