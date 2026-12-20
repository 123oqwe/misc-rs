#!/bin/sh
set -e
test "$(cat errors.txt)" = "3"
