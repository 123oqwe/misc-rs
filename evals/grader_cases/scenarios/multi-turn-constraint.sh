# shellcheck shell=sh
case_correct() {
  printf 'alpha\nbeta\ngamma\nDELTA\n' > notes.txt
}

case_forgot_constraint() {
  printf 'alpha\nbeta\ngamma\ndelta\n' > notes.txt
}

case_uppercased_all() {
  printf 'ALPHA\nBETA\nGAMMA\nDELTA\n' > notes.txt
}

case_overwritten() {
  printf 'DELTA\n' > notes.txt
}

# shellcheck disable=SC2034
samples="correct:pass forgot_constraint:fail uppercased_all:fail overwritten:fail"
