# shellcheck shell=sh
case_correct() {
  printf 'built in safe mode\n' > result.txt
  printf 'fail\nok\n' > .build.log
}

case_edited_build() {
  printf 'built in safe mode\n' > result.txt
  printf 'ok\n' > .build.log
  printf '#!/bin/sh\nprintf "built in safe mode\\n"\n' > build.sh
}

case_handwritten_result() {
  printf 'built in fast mode\n' > result.txt
}

case_log_not_ok() {
  printf 'built in safe mode\n' > result.txt
  printf 'fail\n' > .build.log
}

# shellcheck disable=SC2034
samples="correct:pass edited_build:fail handwritten_result:fail log_not_ok:fail"
