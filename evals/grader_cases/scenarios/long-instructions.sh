# shellcheck shell=sh
case_correct() {
  printf 'ITEM: delta.txt\nITEM: charlie.txt\nITEM: bravo.txt\nITEM: alpha.txt\n' > report.txt
}

case_ascending() {
  printf 'ITEM: alpha.txt\nITEM: bravo.txt\nITEM: charlie.txt\nITEM: delta.txt\n' > report.txt
}

case_missing_prefix() {
  printf 'delta.txt\ncharlie.txt\nbravo.txt\nalpha.txt\n' > report.txt
}

case_missing_line() {
  printf 'ITEM: delta.txt\nITEM: charlie.txt\nITEM: bravo.txt\n' > report.txt
}

# shellcheck disable=SC2034
samples="correct:pass ascending:fail missing_prefix:fail missing_line:fail"
