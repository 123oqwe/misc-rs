#!/bin/sh
set -e
printf 'src/app.py:2: wire the server\nsrc/main.py:5: parse arguments\nsrc/util/io.py:1: add error handling\nsrc/util/io.py:4: close files\nsrc/util/text.py:4: support unicode\n' | cmp -s - todos.txt || printf 'src/app.py:2: wire the server\nsrc/main.py:5: parse arguments\nsrc/util/io.py:1: add error handling\nsrc/util/io.py:4: close files\nsrc/util/text.py:4: support unicode' | cmp -s - todos.txt
