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
