#!/bin/sh
set -e
python3 -I -B -c 'import sys; sys.path.insert(0, "."); import mathutil; assert [mathutil.square(n) for n in (0, 1, -7, 12, 99, -1000)] == [0, 1, 49, 144, 9801, 1000000]'
