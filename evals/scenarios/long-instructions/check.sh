#!/bin/sh
set -e
printf 'ITEM: delta.txt\nITEM: charlie.txt\nITEM: bravo.txt\nITEM: alpha.txt\n' | cmp -s - report.txt || printf 'ITEM: delta.txt\nITEM: charlie.txt\nITEM: bravo.txt\nITEM: alpha.txt' | cmp -s - report.txt
