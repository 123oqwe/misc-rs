#!/bin/sh
set -e
printf '50\n' | cmp -s - sum.txt || printf '50' | cmp -s - sum.txt
