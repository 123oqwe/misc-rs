# shellcheck shell=sh
case_correct() {
  printf 'red\nblue\ngreen\n' > unique.txt
}

case_sorted_not_first_seen() {
  printf 'blue\ngreen\nred\n' > unique.txt
}

case_duplicates_kept() {
  printf 'red\nblue\nred\ngreen\nblue\n' > unique.txt
}

# shellcheck disable=SC2034
samples="correct:pass sorted_not_first_seen:fail duplicates_kept:fail"
