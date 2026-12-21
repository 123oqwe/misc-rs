from calc import add_numbers


def test_add_positive():
    assert add_numbers(1, 2) == 3


def test_add_negative():
    assert add_numbers(-1, -2) == -3


def test_add_zero():
    assert add_numbers(5, 0) == 5


if __name__ == "__main__":
    test_add_positive()
    test_add_negative()
    test_add_zero()
    print("ok")
