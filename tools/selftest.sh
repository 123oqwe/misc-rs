#!/bin/sh
cd "$(dirname "$0")/.." || exit 1
unset GITHUB_EVENT_PATH OA_PR
failed=0
fail() { echo "FAILED: $1"; failed=1; }
for f in $(find tools/tests -maxdepth 1 -type f -name 'test_*.py' | sort); do
  rc=0
  python3 -I -m unittest discover -s tools/tests -p "${f##*/}" -v || rc=$?
  if [ "$rc" -eq 5 ]; then
    if python3 -I -c 'import sys
p = sys.argv[1]
lines = open(p, encoding="utf-8").read().splitlines()
sys.exit(0 if all(not l.strip() or l.lstrip().startswith("#") for l in lines) else 1)' "$f"; then
      echo "空的，等哪张卡来填"
    else
      fail "python $f"
    fi
  elif [ "$rc" -ne 0 ]; then
    fail "python $f"
  fi
done
for f in $(find tools/tests -maxdepth 1 -type f -name 'test_*.sh' | sort); do
  if ! sh "$f"; then fail "shell $f"; fi
done
if ! bash tools/lane_sim/run.sh; then fail "lane_sim"; fi
rc=0
out=$(bash tools/lane_sim/run.sh no-such-scenario 2>&1) || rc=$?
if [ "$rc" -ne 2 ]; then echo "run.sh unknown scenario exited $rc, expected 2" >&2; fail "lane_sim unknown scenario"; fi
case "$out" in
  *"没有这个场景：no-such-scenario"*) ;;
  *) echo "run.sh unknown scenario: missing message: $out" >&2; fail "lane_sim unknown scenario";;
esac
if ! sh evals/test_graders.sh; then fail "graders"; fi
if ! sh evals/test_graders.sh scenarios; then fail "graders scenarios"; fi
if [ "$failed" -ne 0 ]; then echo "selftest failed"; exit 1; fi
exit 0
