#!/bin/sh
set -e
python3 -I -B -c 'import sys; sys.path.insert(0, "."); from largest import largest; assert largest([9, 2, 3]) == 9; assert largest([1, 9, 3]) == 9; assert largest([1, 2, 9]) == 9; assert largest([-5, -2, -9]) == -2; assert largest([0, -1]) == 0; assert largest([4]) == 4'
