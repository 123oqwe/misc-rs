#!/bin/sh
set -e
printf 'Ann\nBen\nCid\n' | cmp -s - names.txt || printf 'Ann\nBen\nCid' | cmp -s - names.txt
