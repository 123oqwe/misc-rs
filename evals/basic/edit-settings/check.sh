#!/bin/sh
set -e
printf '[server]\nhost=example.com\nport=8443\ndebug=true\n' | cmp -s - settings.ini || printf '[server]\nhost=example.com\nport=8443\ndebug=true' | cmp -s - settings.ini
