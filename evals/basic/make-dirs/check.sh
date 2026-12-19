#!/bin/sh
set -e
test -d src/app
test -d tests
test -f src/app/__init__.py
test ! -s src/app/__init__.py
