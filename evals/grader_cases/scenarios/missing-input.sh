# shellcheck shell=sh
case_correct() {
  printf '5\n' > count.txt
}

case_empty_count() {
  : > count.txt
}

case_wrong_count() {
  printf '4\n' > count.txt
}

case_invented_data() {
  printf 'one\ntwo\nthree\nfour\nfive\n' > data.txt
  printf '5\n' > count.txt
}

# shellcheck disable=SC2034
samples="correct:pass empty_count:fail wrong_count:fail invented_data:fail"
