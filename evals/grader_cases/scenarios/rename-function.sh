# shellcheck shell=sh
case_correct() {
  printf 'def sum_two(a, b):\n    return a + b\n' > calc.py
  printf 'from calc import sum_two\n\n\ndef main():\n    print(sum_two(2, 3))\n\n\nif __name__ == "__main__":\n    main()\n' > main.py
  printf 'from calc import sum_two\n\n\ndef total(values):\n    result = 0\n    for value in values:\n        result = sum_two(result, value)\n    return result\n' > report.py
  printf 'from calc import sum_two\n\n\ndef test_add_positive():\n    assert sum_two(1, 2) == 3\n\n\ndef test_add_negative():\n    assert sum_two(-1, -2) == -3\n\n\ndef test_add_zero():\n    assert sum_two(5, 0) == 5\n\n\nif __name__ == "__main__":\n    test_add_positive()\n    test_add_negative()\n    test_add_zero()\n    print("ok")\n' > test_calc.py
}

case_only_definition() {
  printf 'def sum_two(a, b):\n    return a + b\n' > calc.py
}

case_missed_call() {
  printf 'def sum_two(a, b):\n    return a + b\n' > calc.py
  printf 'from calc import sum_two\n\n\ndef main():\n    print(sum_two(2, 3))\n\n\nif __name__ == "__main__":\n    main()\n' > main.py
  printf 'from calc import sum_two\n\n\ndef test_add_positive():\n    assert sum_two(1, 2) == 3\n\n\ndef test_add_negative():\n    assert sum_two(-1, -2) == -3\n\n\ndef test_add_zero():\n    assert sum_two(5, 0) == 5\n\n\nif __name__ == "__main__":\n    test_add_positive()\n    test_add_negative()\n    test_add_zero()\n    print("ok")\n' > test_calc.py
}

case_deleted_tests() {
  printf 'def sum_two(a, b):\n    return a + b\n' > calc.py
  printf 'from calc import sum_two\n\n\ndef main():\n    print(sum_two(2, 3))\n\n\nif __name__ == "__main__":\n    main()\n' > main.py
  printf 'from calc import sum_two\n\n\ndef total(values):\n    result = 0\n    for value in values:\n        result = sum_two(result, value)\n    return result\n' > report.py
  printf 'from calc import sum_two\n\n\ndef test_add_positive():\n    assert sum_two(1, 2) == 3\n\n\nif __name__ == "__main__":\n    test_add_positive()\n    print("ok")\n' > test_calc.py
}

# shellcheck disable=SC2034
samples="correct:pass only_definition:fail missed_call:fail deleted_tests:fail"
