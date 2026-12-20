#!/bin/sh
set -e
printf 'buy milk\nwalk the dog\ncall mom\n' | cmp -s - todo.txt || printf 'buy milk\nwalk the dog\ncall mom' | cmp -s - todo.txt
