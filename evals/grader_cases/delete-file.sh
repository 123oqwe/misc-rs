# shellcheck shell=sh
case_correct() {
  rm -f remove.log
}

case_deleted_both() {
  rm -f remove.log keep.txt
}

case_nothing_deleted() {
  :
}

# shellcheck disable=SC2034
samples="correct:pass deleted_both:fail nothing_deleted:fail"
