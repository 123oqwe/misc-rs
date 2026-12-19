#!/bin/sh
set -e
test "$(cat hello.txt)" = "Hello, world!"
