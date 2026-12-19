#!/bin/sh
set -e
expected=$(printf '[server]\nhost=example.com\nport=8443\ndebug=true')
test "$(cat settings.ini)" = "$expected"
