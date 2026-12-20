# shellcheck shell=sh
case_correct() {
  printf '50\n' > sum.txt
}

case_off_by_one() {
  printf '51\n' > sum.txt
}

case_extra_blank_line() {
  printf '50\n\n' > sum.txt
}

# shellcheck disable=SC2034
samples="correct:pass off_by_one:fail extra_blank_line:fail"
