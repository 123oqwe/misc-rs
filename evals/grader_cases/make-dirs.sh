# shellcheck shell=sh
case_correct() {
  mkdir -p src/app tests
  : > src/app/__init__.py
}

case_init_not_empty() {
  mkdir -p src/app tests
  printf '# init\n' > src/app/__init__.py
}

case_missing_tests_dir() {
  mkdir -p src/app
  : > src/app/__init__.py
}

# shellcheck disable=SC2034
samples="correct:pass init_not_empty:fail missing_tests_dir:fail"
