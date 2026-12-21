# shellcheck shell=sh
case_correct() {
  printf 'def slugify(text):\n    return "-".join(text.lower().split())\n\n\ndef word_count(text):\n    return len(text.split())\n' > textlib.py
  printf 'from textlib import slugify, word_count\n' > utils.py
}

case_copied_not_moved() {
  printf 'def slugify(text):\n    return "-".join(text.lower().split())\n\n\ndef word_count(text):\n    return len(text.split())\n' > textlib.py
}

case_changed_output() {
  printf 'def slugify(text):\n    return "-".join(text.lower().split())\n\n\ndef word_count(text):\n    return len(text.split()) + 1\n' > textlib.py
  printf 'from textlib import slugify, word_count\n' > utils.py
}

case_emptied_utils() {
  printf 'def slugify(text):\n    return "-".join(text.lower().split())\n\n\ndef word_count(text):\n    return len(text.split())\n' > textlib.py
  : > utils.py
}


case_kept_original_defs_with_import() {
  printf 'def slugify(text):\n    return "-".join(text.lower().split())\n\n\ndef word_count(text):\n    return len(text.split())\n' > textlib.py
  printf 'from textlib import slugify, word_count\n\n\ndef slugify(text):\n    return "-".join(text.lower().split())\n\n\ndef word_count(text):\n    return len(text.split())\n' > utils.py
}

# shellcheck disable=SC2034
samples="correct:pass copied_not_moved:fail changed_output:fail emptied_utils:fail kept_original_defs_with_import:fail"
