#!/bin/bash
# 把 tools/lane.sh 第 1、3、5、7、8、9 步的主要分支走一遍（docs/05-runbook.md 第 10 节）。
# 各条分支由 CI 的 `plan` 作业跑 `bash tools/lane_sim/run.sh` 覆盖（`tools/selftest.sh` 调它）。
# 不联网、不花钱：GitHub 换成临时目录里的裸仓库加同目录的假 gh；pi、cargo 也是同目录的假的。
# 用法：bash tools/lane_sim/run.sh [场景名 ...]   不给名字就全跑（约 3 分钟）。
# 每个场景一行：OK 或 FAIL、场景名、退出码（实际/期望）。有 FAIL 时退出码 1，并打印那个场景的输出。
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
LANE_SRC="$HERE/../lane.sh"
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
mkdir -p "$W/bin"
for f in gh pi cargo; do cp "$HERE/$f" "$W/bin/$f"; chmod +x "$W/bin/$f"; done
export SIM=$W
ONLY=("$@")
FAILS=0
: >"$W/matched"

# Rust 的 panic 信息：本卡 owns 里的桩、本卡测试文件里的、别的卡（P1-S99）的桩
PANIC_OWN=$'thread \'t\' panicked at crates/a/src/a.rs:1:5:\nnot yet implemented'
PANIC_TEST=$'thread \'t\' panicked at crates/a/tests/a.rs:2:5:\nnot implemented'
PANIC_OTHER=$'thread \'tokio-runtime-worker\' panicked at crates/b/src/b.rs:3:9:\nnot yet implemented'

# one <场景名> <第几步> <期望的退出码> [参数 ...]
#   参数 状态=值：写进假 gh 的状态（值里的 \n 分行）；+文字：结果里必须有；-文字：结果里不许有。
#   “结果”= lane.sh 的输出，加上 main 和任务分支最新的提交标题、重跑记录、绿的轮数、绿第一轮的检查日志。
#   调用前可给的环境变量：RED_OUT、GREEN_OUT（红、绿命令的输出）、SEED_TITLE（main 第一个提交的标题）、
#   MAIN_MOVES（建好工作树后 main 再前进一个提交）、PI_LEAVE_TODO（见同目录的 pi）。
one() {
  local name=$1 step=$2 want=$3 a rc ok=1 why=""
  local -a states=() expects=()
  shift 3
  if [ ${#ONLY[@]} -gt 0 ] && ! printf '%s\n' "${ONLY[@]}" | grep -qxF -- "$name"; then return 0; fi
  printf '%s\n' "$name" >>"$W/matched"
  for a in "$@"; do case "$a" in +* | -*) expects+=("$a") ;; *) states+=("$a") ;; esac; done
  rm -rf "$W/origin.git" "$W/seed" "$W/base" "$W/lanes" "$W/sess" "$W/state" "$W/mergewt"
  mkdir -p "$W/state"
  (
    set -e
    git init -q --bare -b main "$W/origin.git"
    git clone -q "$W/origin.git" "$W/seed" 2>/dev/null
    cd "$W/seed"
    git config user.email s@s; git config user.name s
    mkdir -p tools docs/tasks crates/a/src crates/b/src
    cp "$LANE_SRC" tools/lane.sh
    cat >docs/tasks/p.json <<'J'
{"area":"sim","tasks":[
 {"id":"P1-S98","title":"sim","phase":1,"tier":"cheap","size":"S","owns":["crates/a/src/a.rs"],"tests":["crates/a/tests/a.rs"],"red_cmd":"sh red.sh","green_cmd":"sh green.sh"},
 {"id":"P1-S99","title":"other","phase":1,"tier":"cheap","size":"S","owns":["crates/b/src/b.rs"],"tests":["crates/b/tests/b.rs"],"red_cmd":"true","green_cmd":"true"}]}
J
    echo a >crates/a/src/a.rs; echo b >crates/b/src/b.rs
    printf '%s\n' "${RED_OUT:-x}" >red.out; printf 'cat red.out; exit 101\n' >red.sh
    printf '%s\n' "${GREEN_OUT:-}" >green.out; printf 'cat green.out; exit 0\n' >green.sh
    git add -A; git commit -q -m "${SEED_TITLE:-init}"; git push -q origin main
    git clone -q "$W/origin.git" "$W/base"
  ) >"$W/setup.txt" 2>&1 || { echo "FAIL ${name}：搭环境失败"; cat "$W/setup.txt"; FAILS=$((FAILS + 1)); return 0; }
  local t0=$SECONDS
  (
    export LANE_ID=P1-S98 LANE_DIR="$W/lanes" LANE_REPO="$W/base" LANE_SESS="$W/sess" LANE_POLL=1 \
      LANE_CI_TIMEOUT=8 LANE_BUGBOT_TIMEOUT=8 LANE_MERGE_TIMEOUT=8 LANE_MERGE_TRIES=3 \
      LANE_REQUIRED_CHECKS="fmt,clippy,test ubuntu-24.04" PATH="$W/bin:$PATH" PI_LEAVE_TODO="${PI_LEAVE_TODO:-}" \
      GIT_AUTHOR_NAME=s GIT_AUTHOR_EMAIL=s@s GIT_COMMITTER_NAME=s GIT_COMMITTER_EMAIL=s@s
    mkdir -p "$LANE_SESS"; echo "# P1-S98：sim" >"$LANE_SESS/card.md"
    cd "$W/base"
    if [ "$step" != 1 ]; then git worktree add -q -b task/P1-S98 "$LANE_DIR/P1-S98" origin/main; cd "$LANE_DIR/P1-S98"; fi
    if [ "$step" = 5 ]; then mkdir -p crates/a/tests; echo t >crates/a/tests/a.rs; git add -A; git commit -qm "[P1-S98] test"; fi
    case "$step" in 7 | 8 | 9)
      echo x >>crates/a/src/a.rs; git commit -qam "[P1-S98] impl"; git push -q -u origin task/P1-S98 2>/dev/null; echo 7 >"$W/state/pr" ;;
    esac
    if [ -n "${MAIN_MOVES:-}" ]; then
      (cd "$W/seed" && echo fix >fix.txt && git add fix.txt && git commit -qm "[P1-S97] fix main" && git push -q origin main)
    fi
    for a in ${states[@]+"${states[@]}"}; do printf '%b\n' "${a#*=}" >"$W/state/${a%%=*}"; done
    bash "$PWD/tools/lane.sh" --step "$step" P1-S98
  ) >"$W/out.txt" 2>&1
  rc=$?
  local el=$((SECONDS - t0))
  {
    cat "$W/out.txt"
    echo "main：$(git -C "$W/origin.git" log main --format=%s -1)"
    echo "分支：$(git -C "$W/origin.git" log task/P1-S98 --format=%s -1 2>/dev/null)"
    if [ -f "$W/state/rerun.log" ]; then sed 's/^/重跑：/' "$W/state/rerun.log"; fi
    echo "绿的轮数：$(cat "$W/state/green_n" 2>/dev/null)"
    echo "合并调用：$(grep -c '^gh pr merge' "$W/state/gh.log" 2>/dev/null || true)"
    if [ "$el" -ge 8 ]; then echo "超时等待：yes"; else echo "超时等待：no"; fi
    if grep -qF '/attempts/2/jobs' "$W/state/gh.log" 2>/dev/null; then echo "查询了 attempts/2/jobs：yes"; else echo "查询了 attempts/2/jobs：no"; fi
    cat "$W/sess/green-0-check.log" 2>/dev/null
  } >"$W/facts.txt"
  if [ "$rc" != "$want" ]; then ok=0; why="退出码不对"; fi
  for a in ${expects[@]+"${expects[@]}"}; do
    case "$a" in
      +*) if ! grep -qF -- "${a#+}" "$W/facts.txt"; then ok=0; why="${why}；没有：${a#+}"; fi ;;
      -*) if grep -qF -- "${a#-}" "$W/facts.txt"; then ok=0; why="${why}；不该有：${a#-}"; fi ;;
    esac
  done
  if [ "$ok" = 1 ]; then echo "OK   ${name}（退出码 ${rc}/${want}）"; return 0; fi
  echo "FAIL ${name}（退出码 ${rc}/${want}）$why"; sed 's/^/     | /' "$W/facts.txt"
  FAILS=$((FAILS + 1))
}

# 第 3 步（红）：todo!() 落在哪
RED_OUT="$PANIC_OWN" one s3-own-todo 3 0
RED_OUT="$PANIC_OWN"$'\n'"$PANIC_TEST" one s3-todo-in-own-test 3 0
RED_OUT="$PANIC_OWN"$'\n'"$PANIC_OTHER" one s3-other-card-unmerged 3 3 "+crates/b/src/b.rs（P1-S99，还没合并）"
RED_OUT="$PANIC_OWN"$'\n'"$PANIC_OTHER" SEED_TITLE="[P1-S99] other" one s3-other-card-merged 3 3 "+crates/b/src/b.rs（P1-S99，已合并"
# 第 1 步：main 的 CI 红着不开工；第一次尝试红的让它重跑一次失败的作业
one s1-main-red 1 1 'main=failure 11 1' "+不开工" "+重跑：rerun 11 --failed"
one s1-main-red-retried 1 1 'main=failure 11 2' "+不开工" "-重跑："
one s1-main-green 1 0 'main=success 12 1' "-不开工"
# 第 5 步（绿）：owns 里留桩要接着写；测试过了、日志里有别的卡的桩也标 blocked
PI_LEAVE_TODO=1 one s5-own-stub-left 5 0 "+绿的轮数：2" "+还有 todo!("
GREEN_OUT="$PANIC_OTHER" one s5-other-card-stub-on-pass 5 3 "+blocked：绿：测试撞上了"
one s5-clean 5 0 "+绿的轮数：1"
# 第 7 步（等 CI）：main 红着时不算轮数，等它修好、合进来重跑
one s7-green 7 0 checks=pass "+分支：[P1-S98] impl"
MAIN_MOVES=1 one s7-main-red-then-fixed 7 0 'checks=fail\npass' 'main=failure 11 1\nfailure 11 2\nsuccess 12 1' \
  "+分支：Merge remote-tracking branch 'origin/main'" "+重跑：rerun 11"
one s7-main-stays-red 7 3 checks=fail 'main=failure 11 2' "+blocked：第 7 步：main 的 CI 红了"
# 第 9 步（合并）
one s9-ok 9 0 merge=ok "+main：[P1-S98] sim title"
one s9-main-red-then-green 9 0 merge=ok 'main=failure 11 1\nsuccess 12 1' "+main：[P1-S98] sim title" "+重跑：rerun 11"
one s9-main-stays-red 9 3 merge=ok 'main=failure 11 2' "+main：init" "+blocked：第 9 步"
one s9-retry 9 0 'merge=fail\nfail\nok' mergeable=MERGEABLE "+main：[P1-S98] sim title"
one s9-conflict 9 4 merge=fail mergeable=CONFLICTING "+和 main 有冲突"
one s9-merged-but-error 9 0 merge=merged-but-error "+PR 其实已经合并了" "+合并调用：1"
one s9-tries-used 9 3 merge=fail mergeable=UNKNOWN "+试了 3 次都没合进去"

# 等 cubic-review：旧 head、重跑后的新一次尝试、一直不出结果、必过检查缺一项、认不出的场景名
one wf04-cubic-old-head 9 3 cubic=pass head=0000000000000000000000000000000000000000 "+blocked：cubic-review 还没有通过" "+main：init" "+合并调用：0"
one wf05-cubic-rerun-waits-new-attempt 8 0 cubic=fail "+重跑：rerun 21" "+cubic-review 通过" "+查询了 attempts/2/jobs：yes"
one wf06-cubic-never-finishes 9 3 cubic=pending "+blocked：cubic-review 还没有通过" "+main：init" "+合并调用：0" "+超时等待：yes"
one wf07-required-check-missing 7 3 checks=pass:fmt,clippy "+blocked：CI 等了 8 秒还没跑完（或者没有登记上必过的检查）"

if [ ${#ONLY[@]} -gt 0 ]; then
  unknown=0
  for name in "${ONLY[@]}"; do
    if ! grep -qxF -- "$name" "$W/matched" 2>/dev/null; then echo "没有这个场景：$name"; unknown=1; fi
  done
  if [ "$unknown" -eq 1 ]; then exit 2; fi
fi
if [ "$FAILS" -gt 0 ]; then echo "$FAILS 个场景没过"; exit 1; fi
echo "全部通过"
