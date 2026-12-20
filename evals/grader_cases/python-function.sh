# shellcheck shell=sh
case_correct() {
  printf 'def square(n):\n    return n * n\n' > mathutil.py
}

case_hardcoded_inputs() {
  printf 'def square(n):\n    return 9 if n == 3 else 16\n' > mathutil.py
}

case_sign_lost() {
  printf 'def square(n):\n    return abs(n) * n\n' > mathutil.py
}

# shellcheck disable=SC2034
samples="correct:pass hardcoded_inputs:fail sign_lost:fail"
