#!/bin/sh
set -e
printf 'alpha\nbeta\ngamma\nDELTA\n' | cmp -s - notes.txt || printf 'alpha\nbeta\ngamma\nDELTA' | cmp -s - notes.txt
