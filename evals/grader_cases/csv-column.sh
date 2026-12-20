# shellcheck shell=sh
case_correct() {
  printf 'Ann\nBen\nCid\n' > names.txt
}

case_with_header() {
  printf 'name\nAnn\nBen\nCid\n' > names.txt
}

case_wrong_order() {
  printf 'Cid\nBen\nAnn\n' > names.txt
}

# shellcheck disable=SC2034
samples="correct:pass with_header:fail wrong_order:fail"
