#!/bin/sh
set -e
printf 'Hello, world!\n' | cmp -s - hello.txt || printf 'Hello, world!' | cmp -s - hello.txt
