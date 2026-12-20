#!/bin/sh
# PR 的卡号（CI 的 task-branch 作业调；docs/04-spec/16-ci-and-gates.md#ci）。
# 参数：$1 分支名，$2 PR 标题。
# 标准输出：id=<卡号>；不是卡 PR 时输出 id=。
# 标题以 [P<n>-<X><nn>]（末尾可带一个小写后缀）开头、分支却不是 task/<同一个卡号> 时，标准错误打一行说明并以 1 退出。
set -eu

branch=${1:-}
title=${2:-}

case "$branch" in
  task/*) branch_id=${branch#task/} ;;
  *) branch_id="" ;;
esac

title_id=$(printf '%s\n' "$title" | sed -En 's/^\[(P[0-9][0-9]*-[A-Z][0-9][0-9]*[a-z]?)\].*/\1/p')

if [ -n "$title_id" ] && [ "$branch_id" != "$title_id" ]; then
  echo "card id $title_id in the PR title does not match branch $branch (expected task/$title_id)" >&2
  exit 1
fi

if [ -n "$title_id" ]; then
  echo "id=$title_id"
else
  echo "id=$branch_id"
fi
