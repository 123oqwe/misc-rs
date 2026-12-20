# shellcheck shell=sh
case_correct() {
  mv draft.txt final.txt
}

case_copied_not_renamed() {
  cp draft.txt final.txt
}

case_content_changed() {
  rm -f draft.txt
  printf 'second draft\n' > final.txt
}

# shellcheck disable=SC2034
samples="correct:pass copied_not_renamed:fail content_changed:fail"
