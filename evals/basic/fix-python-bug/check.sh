#!/bin/sh
set -e
python3 -I -B -c 'import sys; sys.path.insert(0, "."); from largest import largest; assert largest([-5, -2, -9]) == -2; assert largest([3, 7, 1]) == 7; assert largest([4]) == 4'
