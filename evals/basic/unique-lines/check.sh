#!/bin/sh
set -e
printf 'red\nblue\ngreen\n' | cmp -s - unique.txt || printf 'red\nblue\ngreen' | cmp -s - unique.txt
