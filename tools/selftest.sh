#!/bin/sh
# 检查脚本的自测（CI 的 plan 作业调；docs/04-spec/16-ci-and-gates.md#ci）。
# 以后 P1-X18 加跑道模拟器、P1-X19 加评分器反例，都往这个脚本里加一行，不再改 ci.yml。
set -eu
cd "$(dirname "$0")/.." || exit 1
python3 -I -m unittest discover -s tools/tests -p 'test_*.py' -v
bash tools/lane_sim/run.sh
if bash tools/lane_sim/run.sh no-such-scenario >/dev/null 2>&1; then echo "run.sh accepted an unknown scenario" >&2; exit 1; fi
