# shellcheck shell=sh
case_correct() {
  printf '[server]\nhost=example.com\nport=8443\ndebug=true\n' > settings.ini
}

case_only_host() {
  printf '[server]\nhost=example.com\nport=8080\ndebug=true\n' > settings.ini
}

case_extra_blank_line() {
  printf '[server]\nhost=example.com\nport=8443\ndebug=true\n\n' > settings.ini
}

# shellcheck disable=SC2034
samples="correct:pass only_host:fail extra_blank_line:fail"
