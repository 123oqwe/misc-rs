#!/bin/sh
set -e
printf 'The dog sat on the mat.\nThe dog was happy.\n' | cmp -s - story.txt || printf 'The dog sat on the mat.\nThe dog was happy.' | cmp -s - story.txt
