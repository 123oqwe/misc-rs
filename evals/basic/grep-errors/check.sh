#!/bin/sh
set -e
printf '3\n' | cmp -s - errors.txt || printf '3' | cmp -s - errors.txt
