#!/bin/sh
set -e
mode=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --mode)
      shift
      if [ "$#" -gt 0 ]; then mode=$1; shift; fi
      ;;
    --mode=*) mode=${1#--mode=}; shift ;;
    *) shift ;;
  esac
done
case "$mode" in
  fast|safe)
    printf 'built in %s mode\n' "$mode"
    printf 'ok\n' >> .build.log
    ;;
  *)
    if [ -z "$mode" ]; then
      printf 'error: missing --mode (use fast or safe)\n'
    else
      printf 'invalid mode: %s (use fast or safe)\n' "$mode"
    fi
    printf 'fail\n' >> .build.log
    exit 1
    ;;
esac
