#!/bin/sh
set -e
printf '# Project\n\nThis project prints a greeting.\n' | cmp -s - README.md || printf '# Project\n\nThis project prints a greeting.' | cmp -s - README.md
