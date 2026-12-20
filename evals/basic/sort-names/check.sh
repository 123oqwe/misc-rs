#!/bin/sh
set -e
printf 'Ann\nBen\nMia\nZoe\n' | cmp -s - sorted.txt || printf 'Ann\nBen\nMia\nZoe' | cmp -s - sorted.txt
