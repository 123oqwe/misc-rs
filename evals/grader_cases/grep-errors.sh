# shellcheck shell=sh
case_correct() {
  printf '3\n' > errors.txt
}

case_off_by_one() {
  printf '4\n' > errors.txt
}

case_extra_blank_line() {
  printf '3\n\n' > errors.txt
}

# shellcheck disable=SC2034
samples="correct:pass off_by_one:fail extra_blank_line:fail"
