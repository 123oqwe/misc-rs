# shellcheck shell=sh
case_correct() {
  printf 'b.txt\n' > largest.txt
}

case_wrong_file() {
  printf 'c.txt\n' > largest.txt
}

case_extra_blank_line() {
  printf 'b.txt\n\n' > largest.txt
}

# shellcheck disable=SC2034
samples="correct:pass wrong_file:fail extra_blank_line:fail"
