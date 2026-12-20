# shellcheck shell=sh
case_correct() {
  printf 'buy milk\nwalk the dog\ncall mom\n' > todo.txt
}

case_extra_blank_lines() {
  printf 'buy milk\nwalk the dog\ncall mom\n\n\n\n' > todo.txt
}

case_replaced_file() {
  printf 'call mom\n' > todo.txt
}

# shellcheck disable=SC2034
samples="correct:pass extra_blank_lines:fail replaced_file:fail"
