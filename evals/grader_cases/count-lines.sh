# shellcheck shell=sh
case_correct() {
  printf '7\n' > count.txt
}

case_extra_blank_line() {
  printf '7\n\n' > count.txt
}

case_off_by_one() {
  printf '6\n' > count.txt
}

case_with_text() {
  printf '7 lines\n' > count.txt
}

# shellcheck disable=SC2034
samples="correct:pass extra_blank_line:fail off_by_one:fail with_text:fail"
