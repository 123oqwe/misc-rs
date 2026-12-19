#!/bin/sh
set -e
python3 -I -B -c 'import sys; sys.path.insert(0, "."); import mathutil; assert mathutil.square(3) == 9; assert mathutil.square(-4) == 16'
