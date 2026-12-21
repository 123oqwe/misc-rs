#!/bin/sh
# 检查脚本的自测（CI 的 plan 作业调；docs/04-spec/16-ci-and-gates.md#ci）。
# 以后 P1-X18 加跑道模拟器、P1-X19 加评分器反例，都往这个脚本里加一行，不再改 ci.yml。
set -eu
cd "$(dirname "$0")/.." || exit 1
python3 -I -m unittest discover -s tools/tests -p 'test_*.py' -v
bash tools/lane_sim/run.sh
rc=0
out=$(bash tools/lane_sim/run.sh no-such-scenario 2>&1) || rc=$?
if [ "$rc" -ne 2 ]; then echo "run.sh unknown scenario exited $rc, expected 2" >&2; exit 1; fi
case "$out" in
  *"没有这个场景：no-such-scenario"*) ;;
  *) echo "run.sh unknown scenario: missing message: $out" >&2; exit 1 ;;
esac
sh evals/test_graders.sh
sh evals/test_graders.sh scenarios
