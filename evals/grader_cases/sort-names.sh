# shellcheck shell=sh
case_correct() {
  printf 'Ann\nBen\nMia\nZoe\n' > sorted.txt
}

case_reverse_order() {
  printf 'Zoe\nMia\nBen\nAnn\n' > sorted.txt
}

case_extra_blank_line() {
  printf 'Ann\nBen\nMia\nZoe\n\n' > sorted.txt
}

# shellcheck disable=SC2034
samples="correct:pass reverse_order:fail extra_blank_line:fail"
