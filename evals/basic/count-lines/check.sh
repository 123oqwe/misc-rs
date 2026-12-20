#!/bin/sh
set -e
printf '7\n' | cmp -s - count.txt || printf '7' | cmp -s - count.txt
