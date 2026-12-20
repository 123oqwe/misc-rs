#!/bin/sh
set -e
printf 'maple\n' | cmp -s - word.txt || printf 'maple' | cmp -s - word.txt
