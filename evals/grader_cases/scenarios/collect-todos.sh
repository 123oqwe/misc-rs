# shellcheck shell=sh
case_correct() {
  printf 'src/app.py:2: wire the server\nsrc/main.py:5: parse arguments\nsrc/util/io.py:1: add error handling\nsrc/util/io.py:4: close files\nsrc/util/text.py:4: support unicode\n' > todos.txt
}

case_with_readme() {
  printf 'README.md:3: write the documentation\nsrc/app.py:2: wire the server\nsrc/main.py:5: parse arguments\nsrc/util/io.py:1: add error handling\nsrc/util/io.py:4: close files\nsrc/util/text.py:4: support unicode\n' > todos.txt
}

case_zero_based() {
  printf 'src/app.py:1: wire the server\nsrc/main.py:4: parse arguments\nsrc/util/io.py:0: add error handling\nsrc/util/io.py:3: close files\nsrc/util/text.py:3: support unicode\n' > todos.txt
}

case_sorted_by_line() {
  printf 'src/util/io.py:1: add error handling\nsrc/app.py:2: wire the server\nsrc/util/io.py:4: close files\nsrc/util/text.py:4: support unicode\nsrc/main.py:5: parse arguments\n' > todos.txt
}

case_missing_subdir() {
  printf 'src/app.py:2: wire the server\nsrc/main.py:5: parse arguments\n' > todos.txt
}

case_keeps_spaces() {
  printf 'src/app.py:2: wire the server\nsrc/main.py:5:  parse arguments\nsrc/util/io.py:1: add error handling\nsrc/util/io.py:4: close files\nsrc/util/text.py:4: support unicode\n' > todos.txt
}

# shellcheck disable=SC2034
samples="correct:pass with_readme:fail zero_based:fail sorted_by_line:fail missing_subdir:fail keeps_spaces:fail"
