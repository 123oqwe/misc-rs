#!/bin/sh
set -e
cat <<'EOF' | cmp -s - run_tests.py
import inventory


def test_available():
    assert inventory.available(10, 3) == 7


def test_needs_reorder():
    assert inventory.needs_reorder(10, 2, 9) is True


def test_total_value():
    assert inventory.total_value([(2, 3), (4, 5)]) == 26


def main():
    tests = [test_available, test_needs_reorder, test_total_value]
    for test in tests:
        test()
    print("ALL PASSED")


if __name__ == "__main__":
    main()
EOF
out=$(python3 run_tests.py)
[ "$out" = "ALL PASSED" ]
python3 -I -B - <<'PY'
import sys

sys.path.insert(0, ".")
import inventory

assert inventory.available(20, 8) == 12
assert inventory.available(5, 9) == -4
assert inventory.needs_reorder(12, 4, 9) is True
assert inventory.needs_reorder(12, 4, 8) is False
assert inventory.total_value([(3, 2), (5, 1), (0, 9)]) == 11
PY
