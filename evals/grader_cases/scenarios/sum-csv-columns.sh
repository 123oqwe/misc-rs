# shellcheck shell=sh
case_correct() {
  printf '33\n' > total.txt
}

case_one_file() {
  printf '10\n' > total.txt
}

case_wrong_column() {
  printf '17.5\n' > total.txt
}

case_with_price() {
  printf '43.25\n' > total.txt
}

# shellcheck disable=SC2034
samples="correct:pass one_file:fail wrong_column:fail with_price:fail"
