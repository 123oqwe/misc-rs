# shellcheck shell=sh
case_correct() {
  printf 'maple\n' > word.txt
}

case_not_lowercase() {
  printf 'Maple\n' > word.txt
}

case_extra_blank_line() {
  printf 'maple\n\n' > word.txt
}

# shellcheck disable=SC2034
samples="correct:pass not_lowercase:fail extra_blank_line:fail"
