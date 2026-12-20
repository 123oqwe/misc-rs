# shellcheck shell=sh
case_correct() {
  printf 'Hello, world!\n' > hello.txt
}

case_extra_line() {
  printf 'Hello, world!\nBye\n' > hello.txt
}

case_no_bang() {
  printf 'Hello, world\n' > hello.txt
}

# shellcheck disable=SC2034
samples="correct:pass extra_line:fail no_bang:fail"
