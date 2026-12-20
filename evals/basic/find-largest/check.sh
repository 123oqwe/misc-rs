#!/bin/sh
set -e
printf 'b.txt\n' | cmp -s - largest.txt || printf 'b.txt' | cmp -s - largest.txt
