# shellcheck shell=sh
case_correct() {
  printf '# Project\n\nThis project prints a greeting.\n' > README.md
}

case_lowercase_only() {
  printf '# Projcet\n\nThis project prints a greeting.\n' > README.md
}

case_changed_other() {
  printf '# project\n\nThis project prints a greeting.\n' > README.md
}

# shellcheck disable=SC2034
samples="correct:pass lowercase_only:fail changed_other:fail"
