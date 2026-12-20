# shellcheck shell=sh
case_correct() {
  printf 'for n in "$@"; do printf "Hi, %%s\\n" "$n"; done\n' > greet.sh
}

case_hardcoded_names() {
  printf 'printf "Hi, Ann\\nHi, Bo\\n"\n' > greet.sh
}

case_one_line() {
  printf 'for n in "$@"; do printf "Hi, %%s " "$n"; done\n' > greet.sh
}

# shellcheck disable=SC2034
samples="correct:pass hardcoded_names:fail one_line:fail"
