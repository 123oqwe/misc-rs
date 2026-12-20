# shellcheck shell=sh
case_correct() {
  printf 'def largest(values):\n    return max(values)\n' > largest.py
}

case_second_element() {
  printf 'def largest(values):\n    return values[1] if len(values) > 1 else values[0]\n' > largest.py
}

case_first_element() {
  printf 'def largest(values):\n    return values[0]\n' > largest.py
}

# shellcheck disable=SC2034
samples="correct:pass second_element:fail first_element:fail"
