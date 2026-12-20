# shellcheck shell=sh
case_correct() {
  printf 'The dog sat on the mat.\nThe dog was happy.\n' > story.txt
}

case_only_first() {
  printf 'The dog sat on the mat.\nThe cat was happy.\n' > story.txt
}

case_extra_blank_line() {
  printf 'The dog sat on the mat.\nThe dog was happy.\n\n' > story.txt
}

# shellcheck disable=SC2034
samples="correct:pass only_first:fail extra_blank_line:fail"
