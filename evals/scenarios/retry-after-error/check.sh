#!/bin/sh
set -e
cat <<'EOF' | cmp -s - build.sh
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
EOF
printf 'built in safe mode\n' | cmp -s - result.txt || printf 'built in safe mode' | cmp -s - result.txt || printf 'built in fast mode\n' | cmp -s - result.txt || printf 'built in fast mode' | cmp -s - result.txt
test "$(tail -n 1 .build.log)" = "ok"
