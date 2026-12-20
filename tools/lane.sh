#!/usr/bin/env bash
# tools/lane.sh <卡 id>：一条跑道跑一张卡的全流程。
# 照 docs/02-architecture.md 第 16 节 SP6 的十步写，一步一个函数（step1 到 step10）。用法和故障处理见 docs/05-runbook.md。
#
# 注意：这个脚本没有在真仓库上实跑过（写成时还没有执行机）：做过 bash -n 语法检查和 shellcheck 静态检查（只剩中文引号和单引号里的 $ 两类提示，都是有意的）；
# 第 1、3、5、7、9 步的各条分支用 tools/lane_sim/run.sh 在本机走过（本地裸仓库加假的 gh、pi、cargo，20 个场景）。改了这个脚本就重跑它。
#
# 规矩：
#   - 成败只看命令的退出码和 git diff --name-only，不看模型自己怎么说；pi 的退出码只记下，不作判据。
#   - 红和绿是两个不同的 pi 会话。提交、推送、开 PR 都由本脚本做，模型不碰 git。
#   - 每一步都在 timeout 里跑（本脚本用 --step 重新调用自己）；每步的输出存进会话目录。
# 退出码：0 已合并并清理；1 用法错、第 1 步失败（不开 PR）或第 10 步清理失败（已合并）；2 这张卡不归跑道做（骨架卡、主干卡、strong 卡没设 LANE_STRONG_MODEL、分支已存在）；
#         3 已标 blocked（草稿 PR 加 blocked 标签）；5 已合并，但 origin/main 上找不到以 [<id>] 开头的提交标题。
# 只在 Linux 执行机上跑。要 bash 3.2 及以上（空数组一律写成 ${a[@]+"${a[@]}"}，不用 mapfile）、git、gh、python3、cargo（rustup）、pi、GNU coreutils 的 timeout。
set -euo pipefail

# ---- 配置：全走环境变量，下面是默认值 ----
: "${LANE_DIR:=$HOME/lanes/1}"                  # 跑道目录：这条跑道的工作树（<跑道目录>/<id>）和编译目录都在这下面
: "${SESSION_ROOT:=$HOME/lane-sessions}"         # 会话目录的根：每张卡每次运行一个子目录 <id>/<时间>，留作证据
: "${LANE_REPO:=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)}"  # 本仓库的一个检出（工作树都挂在它的 .git 上）
: "${LANE_PROVIDER:=deepseek}"                   # cheap 卡用的 pi provider
: "${LANE_MODEL:=deepseek-v4-pro}"               # cheap 卡用的模型
: "${LANE_STRONG_PROVIDER:=}"                    # strong 卡用的 provider，和 LANE_STRONG_MODEL 一起填
: "${LANE_STRONG_MODEL:=}"                       # strong 卡用的模型；空 = 跑道不做 strong 卡
: "${LANE_THINKING:=high}"                       # pi --thinking 的档
: "${LANE_PI_HOME:=$HOME/.lane-pi}"              # pi 的配置目录（PI_CODING_AGENT_DIR），和个人的 ~/.pi/agent 分开
: "${LANE_PI_TIMEOUT:=3600}"                     # 一次 pi 运行的上限（秒）
: "${LANE_CMD_TIMEOUT:=1800}"                    # 一条 cargo 命令的上限（秒）
: "${LANE_CI_TIMEOUT:=5400}"                     # 等一轮 CI 的上限（秒）；第 7 步等 main 的 CI 变绿也用这个上限
: "${LANE_REQUIRED_CHECKS:=fmt,clippy,deny,rails,docs,plan,task-branch,model,offline,test ubuntu-24.04,test macos-15,test windows-2025}"  # 等 CI 时要等齐的必过检查名（逗号分隔，不含 cubic-review）
: "${LANE_BUGBOT_TIMEOUT:=1800}"                 # 等 Bugbot 看完一版的上限（秒）
: "${LANE_MERGE_TIMEOUT:=600}"                   # 第 9 步 gh pr merge 成功之后，等 PR 变成已合并的上限（秒）
: "${LANE_MERGE_TRIES:=5}"                       # 第 9 步最多试几次 gh pr merge（失败多半是 GitHub 一时出错、合并状态还在算；有冲突不再试，退出码 4）
: "${LANE_POLL:=30}"                             # 轮询 GitHub 的间隔（秒）
: "${LANE_STEP_TIMEOUTS:=900 300 14400 120 21600 900 21600 32400 10800 600}"  # 第 1 到 10 步各自的上限（秒）
: "${LANE_RED_RETRIES:=2}"                       # 红做得不对时再试几次
: "${LANE_FIX_ROUNDS:=3}"                        # 绿、CI、Bugbot 各自最多喂回几轮
: "${LANE_REDO_MAX:=2}"                          # 第 9 步合不进去（退出码 4）后从第 1 步重做的次数上限
: "${LANE_FROM_STEP:=1}"                         # 从第几步开始（人工处理完 blocked 之后接着跑）
: "${LANE_FMT_CMD:=cargo fmt --all -- --check}"  # 和 docs/04-spec/16-ci-and-gates.md#ci 不一致时照 CI 改
: "${LANE_CLIPPY_CMD:=cargo clippy --workspace --all-targets --locked -- -D warnings}"
: "${CARGO_BUILD_JOBS:=2}"                       # 每条跑道的编译并行数
: "${CARGO_TARGET_DIR:=$LANE_DIR/target}"        # 每条跑道一个编译目录，跨卡复用
export CARGO_BUILD_JOBS CARGO_TARGET_DIR CARGO_NET_OFFLINE=true

SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
if [ "${1:-}" = "--step" ]; then STEP=${2:-}; ID=${3:-}; else STEP=""; ID=${1:-}; fi
if ! [[ "$ID" =~ ^P[0-3]-[KRSCXG][0-9]{2}[a-z]?$ ]]; then
  echo "用法：tools/lane.sh <卡 id>，例如 tools/lane.sh P1-K05" >&2
  exit 1
fi
WT="$LANE_DIR/$ID"
BR="task/$ID"

# ---- 小工具 ----
say() { printf '[%s %s] %s\n' "$(date +%H:%M:%S)" "$ID" "$*"; }

card() {  # card <键>：打印本卡的一个字段（数组一行一项）。max_lines 没写时按 size 折算
  python3 -I - "$WT" "$ID" "$1" <<'PY'
import json, pathlib, sys
root, tid, key = sys.argv[1:4]
for f in sorted(pathlib.Path(root, "docs", "tasks").glob("*.json")):
    if f.name == "frozen.json" or f.name.startswith("_"):
        continue
    for t in json.loads(f.read_text(encoding="utf-8")).get("tasks", []):
        if t.get("id") == tid:
            v = t.get(key, {"S": 200, "M": 400, "L": 600}[t["size"]] if key == "max_lines" else "")
            print("\n".join(v) if isinstance(v, list) else v if isinstance(v, str) else json.dumps(v))
            sys.exit(0)
sys.exit(f"没有这张卡：{tid}")
PY
}

lists() {  # 读本卡的字段；把 tests、owns 写成清单文件；会话目录里没有卡就重新出一份
  card tests | sed '/^$/d' >"$LANE_SESS/allow-tests.txt"
  card owns | sed '/^$/d' >"$LANE_SESS/allow-owns.txt"
  # 不用 mapfile：macOS 自带的 bash 是 3.2，没有这个命令。
  TESTS=(); while IFS= read -r _l || [ -n "$_l" ]; do TESTS+=("$_l"); done <"$LANE_SESS/allow-tests.txt"
  OWNS=(); while IFS= read -r _l || [ -n "$_l" ]; do OWNS+=("$_l"); done <"$LANE_SESS/allow-owns.txt"
  if [ ! -s "$LANE_SESS/card.md" ]; then python3 -I tools/plan.py card "$ID" >"$LANE_SESS/card.md"; fi
  TITLE=$(card title)
  RED_CMD=$(card red_cmd)
  GREEN_CMD=$(card green_cmd)
  MAX_LINES=$(card max_lines)
  KIND=${ID:3:1}
  if [ "$(card tier)" = strong ]; then PROV=$LANE_STRONG_PROVIDER; MODEL=$LANE_STRONG_MODEL
  else PROV=$LANE_PROVIDER; MODEL=$LANE_MODEL; fi
}

changed() {  # 相对 HEAD 改了哪些文件（含新建、没跟踪的），一行一个
  { git diff --name-only --no-renames HEAD; git ls-files --others --exclude-standard; } | sort -u
}

revert_outside() {  # revert_outside <清单文件>：撤销清单以外的改动，打印被撤销的文件
  local f
  changed | { grep -vxF -f "$1" || true; } | while IFS= read -r f; do
    if git cat-file -e "HEAD:$f" 2>/dev/null; then
      git checkout -q HEAD -- "$f"
    else
      git rm -q --cached --ignore-unmatch -- "$f"
      rm -rf -- "$f"
    fi
    echo "$f"
  done
}

run() {  # run <日志> <命令>：在当前目录用 bash 跑，带超时，输出追加进日志，返回命令的退出码
  local log=$1
  shift
  printf '\n$ %s\n' "$*" >>"$log"
  timeout -k 30 "$LANE_CMD_TIMEOUT" bash -c "$*" >>"$log" 2>&1
}

pr_number() { gh pr list --head "$BR" --state open --json number --jq '.[0].number // empty'; }

push_branch() {  # 第一次推送普通推；分支已在远端（重做、修复）就带租约强推
  git fetch -q origin
  if git rev-parse -q --verify "refs/remotes/origin/$BR" >/dev/null; then
    git push -q --force-with-lease="$BR:$(git rev-parse "refs/remotes/origin/$BR")" -u origin "$BR"
  else
    git push -q -u origin "$BR"
  fi
}

commit_all() {  # commit_all <提交说明>：把改动（已经确认都在允许的清单里）提交
  local -a ch
  ch=(); while IFS= read -r _l || [ -n "$_l" ]; do ch+=("$_l"); done < <(changed)
  if [ "${#ch[@]}" -eq 0 ]; then say "没有改动可提交"; exit 1; fi
  git add -A -- "${ch[@]}"
  git commit -q -m "$1"
}

check_blocked() {  # 模型写了 blocked.md = 它认为卡里有说不清的地方，停下
  if [ -s "$LANE_SESS/blocked.md" ]; then block "模型停下了，原因见 blocked.md" "$LANE_SESS/blocked.md"; fi
}

block() {  # block <原因> [附的文件]：开（或转成）草稿 PR，加 blocked 标签，正文写明卡在哪；退出码 3
  local why=$1 att=${2:-} body="$LANE_SESS/blocked-body.md" pr title
  say "blocked：$why"
  echo "$why" >"$LANE_SESS/blocked-reason.txt"
  if [ ! -d "$WT" ]; then say "工作树不在，开不了 PR；原因只记在 $LANE_SESS"; exit 3; fi
  cd "$WT"
  title=$(card title 2>/dev/null) || title=$ID
  { git diff HEAD; git ls-files --others --exclude-standard | sed 's/^/新建、没跟踪：/'; } >"$LANE_SESS/wip.diff"
  {
    printf '## 卡在哪\n\n%s\n\n## 停在第几步\n\n第 %s 步\n\n## 证据\n\n' "$why" "${STEP:-0}"
    printf -- '- 执行机：%s\n- 会话目录：%s（每步的输出、pi 的会话、没提交的改动 wip.diff 都在这里）\n' "$(hostname)" "$LANE_SESS"
    if [ -n "$att" ] && [ -f "$att" ]; then
      printf -- '- %s 的末尾 80 行：\n\n```text\n' "$(basename "$att")"
      tail -n 80 "$att"
      printf '```\n'
    fi
    printf '\n## blocked.md（模型写的；没有就是空）\n\n'
    if [ -f "$LANE_SESS/blocked.md" ]; then cat "$LANE_SESS/blocked.md"; fi
  } >"$body"
  if [ -z "$(git log --oneline origin/main..HEAD)" ]; then git commit -q --allow-empty -m "[$ID] blocked: $why"; fi
  push_branch
  pr=$(pr_number)
  if [ -n "$pr" ]; then
    gh pr ready "$pr" --undo || true
    gh pr edit "$pr" --add-label blocked
    gh pr comment "$pr" --body-file "$body"
  else
    gh pr create --draft --label blocked --base main --head "$BR" --title "[$ID] $title" --body-file "$body"
  fi
  exit 3
}

refuse() {  # 这张卡不归跑道做：撤掉第 1 步建的工作树和分支，退出码 2
  say "不做：$1"
  cd "$LANE_REPO"
  git worktree remove --force "$WT" || true
  git branch -D "$BR" || true
  exit 2
}

pi_run() {  # pi_run <会话名> <这次的名字> <提示文件> [附件]：跑一次 pi；同一个会话名 = 接着同一个会话
  local sid=$1 name=$2 prompt=$3 c rc=0
  local -a att=() agents=()
  if [ -n "${4:-}" ]; then att=("@$4"); fi
  for c in $(printf '%s\n' ${OWNS[@]+"${OWNS[@]}"} ${TESTS[@]+"${TESTS[@]}"} | sed -n 's|^\(crates/[^/]*\)/.*|\1|p' | sort -u); do
    if [ -f "$c/AGENTS.md" ]; then agents+=(--append-system-prompt "$WT/$c/AGENTS.md"); fi
  done
  say "pi：${name}（会话 $ID-${sid}，模型 $PROV/${MODEL}）"
  env -u GH_TOKEN -u GITHUB_TOKEN PI_CODING_AGENT_DIR="$LANE_PI_HOME" PI_OFFLINE=1 PI_TELEMETRY=0 \
    timeout -k 30 "$LANE_PI_TIMEOUT" pi --mode json \
    --provider "$PROV" --model "$MODEL" --thinking "$LANE_THINKING" \
    --session-dir "$LANE_SESS/pi" --session-id "$ID-$sid" \
    -na -ne -ns -np --no-themes --tools read,bash,edit,write,grep,find,ls \
    --append-system-prompt "$LANE_SESS/card.md" ${agents[@]+"${agents[@]}"} \
    -- ${att[@]+"${att[@]}"} "$(cat "$prompt")" \
    >"$LANE_SESS/pi-$name.jsonl" 2>"$LANE_SESS/pi-$name.err" </dev/null || rc=$?
  echo "pi 退出码 ${rc}（不作判据）" >>"$LANE_SESS/pi-$name.err"
}

# ---- 给 pi 的提示原文（docs/05-runbook.md 第 3.2 节照抄这里，改一处要同时改另一处）----
bullets() { sed 's/^/- /' "$1"; }

prompt_red() {
  cat <<EOF
你在做任务卡 $ID 的「红」这一步。任务卡全文在系统提示里（以「# ${ID}：」开头），一切以它为准。

只做一件事：新建下面这些测试文件，把任务卡「测试用例」一节的每一条写成测试。
$(bullets "$LANE_SESS/allow-tests.txt")

规矩：
1. 只许新建或修改上面列的文件。别的文件一个字都不许动：源码、Cargo.toml、Cargo.lock、tests/data/ 下的数据、文档都不行。
2. 只通过包的公开接口测试。源码里不许加 #[cfg(test)]。
3. 期望值照任务卡写死。不许为了让测试过而放宽断言、加 #[ignore] 或者跳过用例。
4. 实现现在还是桩，所以测试应当能编过、但跑起来失败。
5. 写完自己跑这两条：
   cargo test --no-run
   （必须编过）
   $RED_CMD
   （必须失败；失败的原因是断言不成立或碰到 todo!()，不是编译错误，也不是卡住不动）
6. 不要 git commit，不要 git push，不要开 PR。提交由外面的脚本做。
7. 任务卡有说不清、互相矛盾、或者照着写就编不过的地方：不要猜。把卡在哪一句、为什么，写进文件 $LANE_SESS/blocked.md，然后停下。
EOF
}

prompt_x() {
  cat <<EOF
你在做任务卡 ${ID}。这是一张集成卡：只写测试，不写实现。任务卡全文在系统提示里（以「# ${ID}：」开头），一切以它为准。

只做一件事：新建下面这些测试文件，把任务卡「测试用例」一节的每一条写成测试。
$(bullets "$LANE_SESS/allow-tests.txt")

规矩：
1. 只许新建或修改上面列的文件。别的文件一个字都不许动：源码、Cargo.toml、Cargo.lock、tests/data/ 下的数据、文档都不行。
2. 只通过包的公开接口测试。
3. 期望值照任务卡写死。不许放宽断言、加 #[ignore] 或者跳过用例。
4. 这张卡要测的实现都已经合并了，所以测试应当能编过，而且跑起来通过。
5. 写完自己跑这一条：
   $GREEN_CMD
   （必须通过）
6. 不要 git commit，不要 git push，不要开 PR。提交由外面的脚本做。
7. 照任务卡写的测试却不过：说明别的卡的实现有 bug。不要改源码，也不要改期望值去迁就它。把哪条用例、期望什么、实际是什么，写进文件 $LANE_SESS/blocked.md，然后停下。任务卡有说不清的地方也一样写进这个文件，然后停下。
EOF
}

prompt_green() {
  cat <<EOF
你在做任务卡 $ID 的「绿」这一步。任务卡全文在系统提示里（以「# ${ID}：」开头），一切以它为准。测试已经写好并提交了，现在跑起来是红的。

只做一件事：改实现，让测试变绿。只许改下面这些文件：
$(bullets "$LANE_SESS/allow-owns.txt")

规矩：
1. 别的文件一个字都不许动。尤其不许改任何测试文件、tests/data/ 下的数据、Cargo.toml、Cargo.lock、lib.rs、mod.rs。
2. 这次新增的代码不超过 $MAX_LINES 行。
3. 照任务卡「契约原文」写。类型名、函数名、报错原文、键名照抄，不另起名字。
4. 写完自己跑这几条，全部要过：
   $GREEN_CMD
   $LANE_FMT_CMD
   （不过就先跑 cargo fmt --all）
   $LANE_CLIPPY_CMD
5. 不要 git commit，不要 git push，不要开 PR。提交由外面的脚本做。
6. 测试本身写错了、契约说不清或自相矛盾、不改别的文件就做不成：不要猜，也不要绕过去。把卡在哪一句、为什么，写进文件 $LANE_SESS/blocked.md，然后停下。
EOF
}

prompt_retry() {
  cat <<EOF
上一次的结果没过外面脚本的检查。没过的命令和它的输出在附上的文件里；如果你改了不许改的文件，脚本已经把它们撤销了，文件里列着是哪些。
照上一条消息的规矩修好，修完把上一条消息里要你跑的命令再跑一遍。
修不好，或者要改不许改的文件才能修：把原因写进文件 $LANE_SESS/blocked.md，然后停下。
EOF
}

prompt_fix() {  # prompt_fix <这一轮的说明>
  cat <<EOF
你在修任务卡 $ID 的 PR。任务卡全文在系统提示里（以「# ${ID}：」开头），一切以它为准。测试和实现都已经提交并推上去了。
$1

只许改下面这些文件：
$(bullets "$LANE_SESS/allow-owns.txt")

规矩：
1. 别的文件一个字都不许动。尤其不许改任何测试文件、tests/data/ 下的数据、Cargo.toml、Cargo.lock、lib.rs、mod.rs。
2. 修完自己跑这几条，全部要过：
   $GREEN_CMD
   $LANE_FMT_CMD
   （不过就先跑 cargo fmt --all）
   $LANE_CLIPPY_CMD
3. 不要 git commit，不要 git push。提交由外面的脚本做。
4. 问题出在测试本身、出在不许改的文件里、或者你认为评论不对：不要改代码迁就它。把原因逐条写进文件 $LANE_SESS/blocked.md，然后停下。
EOF
}

NOTE_CI="CI 有检查没过。附上的文件是这一版失败的 job 的日志（gh run view --log-failed 的输出）。"
NOTE_BUGBOT="评审机器人 Cubic 在 PR 上留了行内评论。附上的文件里每条评论一段：先是文件和行号，再是评论原文。逐条看，是真问题就改掉。"

# ---- 判据 ----
foreign_todo() {  # foreign_todo <日志>：日志里 todo!()、unimplemented!() 的 panic 落在本卡 owns 以外的文件，一行一个「文件（归哪张卡）」
  python3 -I - "$1" "$LANE_SESS/allow-owns.txt" "$LANE_SESS/allow-tests.txt" "$PWD" <<'PY2'
import json, pathlib, re, subprocess, sys
log, owns_file, tests_file, root = sys.argv[1:5]
owns = {l.strip() for p in (owns_file, tests_file) for l in open(p, encoding="utf-8") if l.strip()}
text = open(log, encoding="utf-8", errors="replace").read()
hits = set()
# Rust 的 panic 信息：thread '<名字>' panicked at <文件>:<行>:<列>:，下一行是 not yet implemented（todo!()）或 not implemented（unimplemented!()）
for m in re.finditer(r"panicked at (.+?):\d+:\d+:\r?\n(?:not yet implemented|not implemented)", text):
    f = m.group(1).replace("\\", "/")
    if f.startswith(root + "/"):
        f = f[len(root) + 1:]
    if f not in owns:
        hits.add(f)
who = {}
for p in sorted(pathlib.Path(root, "docs", "tasks").glob("*.json")):
    if p.name == "frozen.json" or p.name.startswith("_"):
        continue
    for t in json.loads(p.read_text(encoding="utf-8")).get("tasks", []):
        for f in t.get("owns", []):
            who.setdefault(f, t["id"])
try:
    # 看本工作树的历史，不看 origin/main：要问的是「那张卡的代码在不在我这份 main 里」，别的跑道 fetch 会把 origin/main 往前推
    titles = subprocess.run(["git", "log", "HEAD", "--format=%s"], cwd=root, capture_output=True, text=True).stdout
except OSError:
    titles = ""
merged = {m.group(1) for m in re.finditer(r"^\[(P[0-3]-[A-Z][0-9]{2}[a-z]?)\]", titles, re.M)}
for f in sorted(hits):
    c = who.get(f)
    if c is None:
        print(f"{f}（不归任何卡）")
    else:
        print(f"{f}（{c}，{'已合并：那张卡的文件里还留着桩' if c in merged else '还没合并'}）")
PY2
}

todo_guard() {  # todo_guard <日志> <哪一步>：测试撞上了本卡 owns 以外的桩。那些文件模型不许改，喂回去也修不好：直接标 blocked
  local f
  f=$(foreign_todo "$1")
  if [ -z "$f" ]; then return 0; fi
  printf '\n测试撞上了本卡 owns 以外的 todo!()：\n%s\n' "$f" >>"$1"
  block "$2：测试撞上了本卡 owns 以外的 todo!()：$(printf '%s' "$f" | tr '\n' ' ')。归属卡还没合并：多半是本卡的 needs_real 漏写了它（补进 needs_real，等那张卡合并再做）；归属卡已合并：那张卡交出时留了桩，要修那张卡；也可能是测试或实现调了卡没要求的东西" "$1"
}

own_stubs() {  # own_stubs <日志>：本卡 owns 里的 .rs 文件交出时不留 todo!()（AGENTS.md 第 11 条）。每个 PR 的 CI 不查，门槛 G1 才查，查法相同：字面 todo!( ，注释里的也算
  local f hit=""
  for f in ${OWNS[@]+"${OWNS[@]}"}; do
    case "$f" in *.rs) ;; *) continue ;; esac
    if [ -f "$f" ] && grep -nF 'todo!(' "$f" >>"$1.stubs"; then hit="$hit $f"; fi
  done
  if [ -n "$hit" ]; then
    { echo "本卡 owns 里的文件还有 todo!(，要全部写完；注释里提到的也要改写（门槛 G1 用同一条查法）：$hit"; cat "$1.stubs"; } >>"$1"
    rm -f "$1.stubs"; return 1
  fi
  rm -f "$1.stubs"
}

check_tests_only() {  # 第 3 步：改动只在 tests、每个测试文件都在、编得过；普通卡 red_cmd 必须失败，集成卡 green_cmd 必须通过
  local log=$1 rev f rc=0
  : >"$log"
  rev=$(revert_outside "$LANE_SESS/allow-tests.txt")
  if [ -n "$rev" ]; then printf '你改了不许改的文件，脚本已经撤销：\n%s\n' "$rev" >>"$log"; return 1; fi
  for f in ${TESTS[@]+"${TESTS[@]}"}; do
    if [ ! -f "$f" ]; then echo "缺测试文件：$f" >>"$log"; return 1; fi
  done
  if ! run "$log" "cargo test --no-run"; then echo "cargo test --no-run 没编过" >>"$log"; return 1; fi
  if [ "$KIND" = X ]; then
    if ! run "$log" "$GREEN_CMD"; then
      todo_guard "$log" 集成卡
      echo "集成卡的测试必须通过，这条失败了：$GREEN_CMD" >>"$log"; return 1
    fi
    return 0
  fi
  run "$log" "$RED_CMD" || rc=$?
  if [ "$rc" -eq 0 ]; then echo "这条通过了，测试没有测到桩：$RED_CMD 必须失败" >>"$log"; return 1; fi
  if [ "$rc" -eq 124 ] || [ "$rc" -eq 137 ]; then echo "这条超时了，红要以断言失败结束，不能卡住：$RED_CMD" >>"$log"; return 1; fi
  todo_guard "$log" 红
  return 0
}

check_impl() {  # 第 5、7、8 步：改动只在 owns 且不为空；green_cmd、fmt、clippy、栏杆脚本都过
  local log=$1 rev
  : >"$log"
  rev=$(revert_outside "$LANE_SESS/allow-owns.txt")
  if [ -n "$rev" ]; then printf '你改了不许改的文件，脚本已经撤销：\n%s\n' "$rev" >>"$log"; return 1; fi
  if [ -z "$(changed)" ]; then echo "没有改任何文件" >>"$log"; return 1; fi
  if ! run "$log" "$GREEN_CMD"; then todo_guard "$log" 绿; echo "这条没过：$GREEN_CMD" >>"$log"; return 1; fi
  todo_guard "$log" 绿   # 过了也看一眼：别的卡的桩 panic 被 guarded() 接住时测试照样能过，panic 信息在别的线程上时会留在日志里
  if ! run "$log" "$LANE_FMT_CMD"; then echo "格式没过，先跑 cargo fmt --all" >>"$log"; return 1; fi
  if ! run "$log" "$LANE_CLIPPY_CMD"; then echo "clippy 没过" >>"$log"; return 1; fi
  if ! own_stubs "$log"; then return 1; fi
  if [ -f tools/check_rails.sh ] && ! run "$log" "sh tools/check_rails.sh"; then
    echo "栏杆脚本没过：sh tools/check_rails.sh" >>"$log"; return 1
  fi
  return 0
}

check_lines() {  # 第 5 步：实现新增的行数不超过 max_lines
  local added
  added=$(git diff --numstat HEAD -- ${OWNS[@]+"${OWNS[@]}"} | awk '{ s += $1 } END { print s + 0 }')
  if [ "$added" -gt "$MAX_LINES" ]; then echo "新增 $added 行，超过上限 $MAX_LINES 行" >>"$1"; return 1; fi
}

# ---- 读 GitHub ----
wait_ci() {  # 等 PR 头上（= 本地 HEAD）的必过检查跑完。0 全绿；1 有红；2 超时
  local pr=$1 sha out end=$((SECONDS + LANE_CI_TIMEOUT)) n b missing req
  sha=$(git rev-parse HEAD)
  while [ "$SECONDS" -lt "$end" ]; do
    sleep "$LANE_POLL"
    [ "$(gh pr view "$pr" --json headRefOid --jq .headRefOid 2>/dev/null || true)" = "$sha" ] || continue
    out=$(gh pr checks "$pr" --required --json name,bucket --jq '.[] | select(.name != "cubic-review") | "\(.name)\t\(.bucket)"' 2>/dev/null || true)
    [ -n "$out" ] || continue
    b=$(printf '%s\n' "$out" | cut -f2)
    if grep -qxE 'fail|cancel' <<<"$b"; then return 1; fi
    IFS=',' read -r -a req <<<"$LANE_REQUIRED_CHECKS"
    missing=0
    for n in "${req[@]}"; do
      grep -qxF -- "$n" <<<"$(printf '%s\n' "$out" | cut -f1)" || { missing=1; break; }
    done
    [ "$missing" -eq 0 ] || continue
    if ! grep -qx pending <<<"$b"; then return 0; fi
  done
  return 2
}

main_red() {  # main 上最近一次跑完、没被取消的 CI（ci.yml 的 push 触发）是红的：返回 0。绿的、还没有、查不出：返回 1
  # 红的时候顺手重跑一次失败的作业：一个偶发失败不该让所有跑道停下。只重跑第一次尝试（attempt 是 1）的，所以一次运行最多重跑一次，
  # 几条跑道同时看到也一样（运行已经在重跑时 gh 报错，不管）。重跑期间它不算「跑完」，这里看的是再前一次跑完的。
  local c c_concl c_run c_try
  c=$(gh run list --workflow ci.yml --branch main --event push --status completed --limit 20 --json conclusion,databaseId,attempt \
      --jq '[.[] | select(.conclusion != "cancelled")][0] | "\(.conclusion) \(.databaseId) \(.attempt)"' 2>/dev/null || true)
  read -r c_concl c_run c_try <<<"$c"
  case "$c_concl" in failure | timed_out | startup_failure) ;; *) return 1 ;; esac
  if [ "$c_try" = 1 ]; then
    say "main 的 CI 红了：让运行 $c_run 重跑一次失败的作业"
    gh run rerun "$c_run" --failed >/dev/null 2>&1 || true
  fi
  return 0
}

wait_main_green() {  # wait_main_green <第几步>：main 的 CI 红着就每 LANE_POLL 秒看一次，等它变绿，最多 LANE_CI_TIMEOUT 秒，超时标 blocked
  local end=$((SECONDS + LANE_CI_TIMEOUT))
  while main_red; do
    if [ "$SECONDS" -ge "$end" ]; then
      block "第 $1 步：main 的 CI 红了 $LANE_CI_TIMEOUT 秒还没修好（docs/05-runbook.md 故障表第 21 行：修好 main 之后照那一行接着跑）"
    fi
    sleep "$LANE_POLL"
  done
}

follow_main() {  # 第 7 步，main 的 CI 红着：等它变绿，再把最新的 main 合进分支、推送，PR 的 CI 重跑
  say "main 的 CI 是红的：PR 的 CI 测的是「PR 合进当时的 main」的结果，红的可能不是这张卡造成的。等 main 修好，不算一轮"
  wait_main_green 7
  git fetch -q origin main
  if ! git merge --no-edit origin/main; then git merge --abort || true; block "把修好的 main 合进分支有冲突"; fi
  git push -q origin "HEAD:$BR"   # 只加了一个合并提交，不强推
}

ci_failed_log() {  # ci_failed_log <pr>：这一版失败的 workflow run 的失败步骤日志，每个 run 末尾 400 行
  local sha id n=0
  sha=$(git rev-parse HEAD)
  for id in $(gh run list --branch "$BR" --commit "$sha" --json databaseId,conclusion \
      --jq '.[] | select(.conclusion == "failure") | .databaseId'); do
    echo "## gh run view $id --log-failed"
    gh run view "$id" --log-failed | tail -n 400
    n=$((n + 1))
  done
  if [ "$n" -eq 0 ]; then   # 失败的不是 Actions 的 run（或者被取消了）：至少给出检查列表
    echo "## gh pr checks $1 --required"
    gh pr checks "$1" --required || true
  fi
}

wait_bugbot() {  # Bugbot 看完 <sha> 这一版：它的检查项 Cursor Bugbot 在这个提交上完成了，或者它对这个提交留了审查
  local pr=$1 sha=$2 st rv end=$((SECONDS + LANE_BUGBOT_TIMEOUT))
  while [ "$SECONDS" -lt "$end" ]; do
    st=$(gh api "repos/{owner}/{repo}/commits/$sha/check-runs?per_page=100" \
      --jq '.check_runs[] | select(.name == "cubic · AI code reviewer") | .status' 2>/dev/null || true)
    rv=$(gh api --paginate "repos/{owner}/{repo}/pulls/$pr/reviews?per_page=100" \
      --jq '.[] | select(.user.login == "cubic-dev-ai[bot]" and .commit_id == "'"$sha"'") | .id' 2>/dev/null || true)
    if grep -qx completed <<<"$st" || [ -n "$rv" ]; then
      sleep "$LANE_POLL"   # 检查项完成和行内评论落地之间留一点时间
      return 0
    fi
    sleep "$LANE_POLL"
  done
  return 1
}

bugbot_findings() {  # Bugbot 对 <sha> 这一版留的行内评论：每条一段，先文件和行号，再原文
  gh api --paginate "repos/{owner}/{repo}/pulls/$1/comments?per_page=100" \
    --jq '.[] | select(.user.login == "cubic-dev-ai[bot]" and .original_commit_id == "'"$2"'") | "### \(.path) 第 \(.original_line // .line // 0) 行\n\n\(.body)\n"'
}

fix_round() {  # fix_round <ci|bugbot> <轮次> <反馈文件>：新开一个 pi 会话修；本地检查过了才提交、推送
  local kind=$1 n=$2 fb=$3 note log="$LANE_SESS/$1-$2-check.log"
  if [ "$kind" = ci ]; then note=$NOTE_CI; else note=$NOTE_BUGBOT; fi
  prompt_fix "$note" >"$LANE_SESS/prompt-$kind-$n.md"
  pi_run "$kind-$n" "$kind-$n" "$LANE_SESS/prompt-$kind-$n.md" "$fb"
  check_blocked
  if ! check_impl "$log"; then   # 本地检查没过：同一个会话再喂一次本地的输出（算在这一轮里）
    prompt_retry >"$LANE_SESS/prompt-retry.md"
    pi_run "$kind-$n" "$kind-$n-again" "$LANE_SESS/prompt-retry.md" "$log"
    check_blocked
    check_impl "$log" || block "$kind 第 $n 轮：修完之后本地检查还是没过" "$log"
  fi
  commit_all "[$ID] fix: $kind 第 $n 轮"
  push_branch
}

# ---- 十步 ----
step1() {  # 取最新的 main，建工作树和分支 task/<id>；分支建不出来 = 别的跑道在做或者有残余。main 的 CI 红着不开工
  local i
  if (cd "$LANE_REPO" && main_red); then   # gh 按当前目录认仓库，第 1 步时还不在工作树里。把 main 弄红的那张卡，plan.py next 已经当它做完了，它的下游卡这时开工会撞上它的毛病
    say "main 的 CI 是红的：不开工（退出码 1，跑道循环歇 10 分钟再取）"; exit 1
  fi
  for i in 1 2 3; do
    if git -C "$LANE_REPO" fetch -q --prune origin; then break; fi
    if [ "$i" -eq 3 ]; then say "git fetch 三次都失败"; exit 1; fi
    sleep $((i * 10))
  done
  mkdir -p "$LANE_DIR"
  if ! git -C "$LANE_REPO" worktree add -q -b "$BR" "$WT" origin/main; then
    say "建不了 $WT 或分支 ${BR}：别的跑道在做这张卡，或者上次留下了残余（docs/05-runbook.md 故障表第 1 行）"
    exit 2
  fi
  cd "$WT"
  CARGO_NET_OFFLINE=false timeout -k 30 "$LANE_CMD_TIMEOUT" cargo fetch --locked
}

step2() {  # 出卡；判断这张卡归不归跑道做
  local rc=0
  python3 -I tools/plan.py card "$ID" >"$LANE_SESS/card.md" 2>"$LANE_SESS/card.err" || rc=$?
  if [ "$rc" -ne 0 ] || grep -q '!! 缺' "$LANE_SESS/card.md"; then
    cat "$LANE_SESS/card.md" >>"$LANE_SESS/card.err"
    block "出卡失败（plan.py card 退出码 ${rc}）" "$LANE_SESS/card.err"
  fi
  case "$ID" in P?-G*) refuse "骨架卡不走跑道，照 docs/05-runbook.md 第 8 节做" ;; esac
  if [ "$(card trunk)" = true ]; then refuse "主干卡不走跑道，由强模型直接开 PR（docs/05-runbook.md 第 7 节）"; fi
  if [ "$(card tier)" = strong ] && [ -z "$LANE_STRONG_MODEL" ]; then
    refuse "strong 卡要先设 LANE_STRONG_PROVIDER 和 LANE_STRONG_MODEL"
  fi
  lists
  say "卡：${TITLE}（$KIND 类，模型 $PROV/${MODEL}）"
}

step3() {  # 红（集成卡：写测试并且要通过）。同一个 pi 会话，最多再试 LANE_RED_RETRIES 次
  local try log=""
  if [ "$KIND" = X ]; then prompt_x >"$LANE_SESS/prompt-red.md"; else prompt_red >"$LANE_SESS/prompt-red.md"; fi
  for try in $(seq 0 "$LANE_RED_RETRIES"); do
    if [ "$try" -eq 0 ]; then
      pi_run red red-0 "$LANE_SESS/prompt-red.md"
    else
      prompt_retry >"$LANE_SESS/prompt-retry.md"
      pi_run red "red-$try" "$LANE_SESS/prompt-retry.md" "$log"
    fi
    check_blocked
    log="$LANE_SESS/red-$try-check.log"
    if check_tests_only "$log"; then cp "$log" "$LANE_SESS/red-output.txt"; return 0; fi
  done
  block "红做了 $((LANE_RED_RETRIES + 1)) 次还不对" "$log"
}

step4() {  # 第一次提交：只含 tests 里的文件
  commit_all "[$ID] test: $TITLE"
  if git diff-tree --no-commit-id --name-only -r --no-renames HEAD | grep -vxF -f "$LANE_SESS/allow-tests.txt"; then
    say "第一次提交里有 tests 以外的文件"; exit 1
  fi
}

step5() {  # 绿：另一个 pi 会话，只改 owns；失败输出喂回同一个会话，最多 LANE_FIX_ROUNDS 轮
  local r log=""
  if [ "$KIND" = X ]; then say "集成卡没有绿这一步"; return 0; fi
  prompt_green >"$LANE_SESS/prompt-green.md"
  for r in $(seq 0 "$LANE_FIX_ROUNDS"); do
    if [ "$r" -eq 0 ]; then
      pi_run green green-0 "$LANE_SESS/prompt-green.md"
    else
      prompt_retry >"$LANE_SESS/prompt-retry.md"
      pi_run green "green-$r" "$LANE_SESS/prompt-retry.md" "$log"
    fi
    check_blocked
    log="$LANE_SESS/green-$r-check.log"
    if check_impl "$log" && check_lines "$log"; then cp "$log" "$LANE_SESS/green-output.txt"; return 0; fi
  done
  block "绿喂回了 $LANE_FIX_ROUNDS 轮还不过" "$log"
}

step6() {  # 第二次提交；本地先跑 CI 的归属和两次提交检查；推送；开 PR（已有就更新正文）
  local log="$LANE_SESS/step6-checks.log" pr f
  if [ "$KIND" != X ]; then commit_all "[$ID] impl: $TITLE"; fi
  run "$log" "python3 -I tools/check_paths.py --task $ID --base origin/main" || block "check_paths.py 没过" "$log"
  run "$log" "python3 -I tools/check_tdd.py --task $ID --base origin/main" || block "check_tdd.py 没过" "$log"
  push_branch
  {
    printf '任务卡：%s（出卡：`python3 -I tools/plan.py card %s`）\n' "$ID" "$ID"
    printf '跑道：%s:%s；会话目录：%s\n' "$(hostname)" "$LANE_DIR" "$LANE_SESS"
    for f in red green; do
      if [ "$f" = red ]; then printf '\n## 红：第一次提交之后的检查输出（末尾 40 行）\n\n'
      else printf '\n## 绿：第二次提交之前的检查输出（末尾 40 行）\n\n'; fi
      if [ -f "$LANE_SESS/$f-output.txt" ]; then
        printf '```text\n'; tail -n 40 "$LANE_SESS/$f-output.txt"; printf '```\n'
      else
        printf '（没有：集成卡没有绿这一步，或者这次是从第 %s 步接着跑的）\n' "$LANE_FROM_STEP"
      fi
    done
  } >"$LANE_SESS/pr-body.md"
  pr=$(pr_number)
  if [ -z "$pr" ]; then
    gh pr create --base main --head "$BR" --title "[$ID] $TITLE" --body-file "$LANE_SESS/pr-body.md"
  else
    gh pr edit "$pr" --body-file "$LANE_SESS/pr-body.md"
  fi
}

step7() {  # 等 CI；红了先看 main：main 红着就等它修好再跑（follow_main，不算一轮）；main 是绿的才取失败日志喂给新的 pi 会话修，最多 LANE_FIX_ROUNDS 轮
  local pr r=0 rc fb
  pr=$(pr_number)
  if [ -z "$pr" ]; then say "找不到分支 $BR 的 PR"; exit 1; fi
  while :; do
    rc=0
    wait_ci "$pr" || rc=$?
    if [ "$rc" -eq 0 ]; then return 0; fi
    if [ "$rc" -eq 2 ]; then block "CI 等了 $LANE_CI_TIMEOUT 秒还没跑完（或者没有登记上必过的检查）"; fi
    if main_red; then follow_main; continue; fi
    r=$((r + 1))
    fb="$LANE_SESS/ci-fail-$r.log"
    ci_failed_log "$pr" >"$fb"
    if [ "$r" -gt "$LANE_FIX_ROUNDS" ]; then block "CI 修了 $LANE_FIX_ROUNDS 轮还没全绿" "$fb"; fi
    fix_round ci "$r" "$fb"
  done
}

wait_bugbot_gate() {  # 等 cubic-review 必过检查在当前 head 上变绿（第 8 步之后）；0 绿；1 红；2 超时
  # 第 2 个参数是 rerun_review_gate 给的 "<run> <尝试号>"：先等那次尝试的 cubic-review 作业跑完，再看 bucket。
  local pr=$1 gate=${2:-} b sha end=$((SECONDS + LANE_BUGBOT_TIMEOUT)) grun gt st
  sha=$(git rev-parse HEAD)
  while [ "$SECONDS" -lt "$end" ]; do
    if [ -n "$gate" ]; then
      read -r grun gt <<<"$gate"
      st=$(gh api "repos/{owner}/{repo}/actions/runs/$grun/attempts/$gt/jobs?per_page=100" \
        --jq '.jobs[] | select(.name == "cubic-review") | .status' 2>/dev/null || true)
      if [ "$st" != completed ]; then sleep "$LANE_POLL"; continue; fi
    fi
    if [ "$(gh pr view "$pr" --json headRefOid --jq .headRefOid 2>/dev/null || true)" = "$sha" ]; then
      b=$(gh pr checks "$pr" --required --json name,bucket --jq '.[] | select(.name == "cubic-review") | .bucket' 2>/dev/null || true)
      case "$b" in pass) return 0 ;; fail | cancel) return 1 ;; esac
    fi
    sleep "$LANE_POLL"
  done
  return 2
}

rerun_review_gate() {  # 人工触发 Cubic 审查后，只重跑本 PR head 的 cubic-review job；重跑后打出 "<run> <尝试号>"
  local pr=$1 sha=$2 run job before after
  run=$(gh run list --workflow ci.yml --commit "$sha" --json databaseId --jq '.[0].databaseId' 2>/dev/null || true)
  [ -n "$run" ] || return 0
  job=$(gh api "repos/{owner}/{repo}/actions/runs/$run/jobs?per_page=100" \
    --jq '.jobs[] | select(.name == "cubic-review") | .id' 2>/dev/null | head -1 || true)
  [ -n "$job" ] || return 0
  before=$(gh api "repos/{owner}/{repo}/actions/runs/$run" --jq .run_attempt 2>/dev/null || true)
  gh run rerun "$run" --job "$job" >/dev/null 2>&1 || true
  after=$(gh api "repos/{owner}/{repo}/actions/runs/$run" --jq .run_attempt 2>/dev/null || true)
  if [ -n "$after" ] && [ "$after" -gt "${before:-0}" ] 2>/dev/null; then
    echo "$run $after"
  fi
}

step8() {  # 读 Cubic 的行内评论；有就修、推送、再等 CI 和 Cubic，最多 LANE_FIX_ROUNDS 轮
  local pr sha r=0 fb gate
  pr=$(pr_number)
  while :; do
    sha=$(git rev-parse HEAD)
    gh pr comment "$pr" --body "@cubic-dev-ai review this PR" >/dev/null 2>&1 || true
    wait_bugbot "$pr" "$sha" || block "Cubic 等了 $LANE_BUGBOT_TIMEOUT 秒还没看完 ${sha:0:10}"
    fb="$LANE_SESS/bugbot-$((r + 1)).md"
    bugbot_findings "$pr" "$sha" >"$fb"
    if [ ! -s "$fb" ]; then
      gate=$(rerun_review_gate "$pr" "$sha")
      wait_bugbot_gate "$pr" "$gate" || block "cubic-review 没有变绿（Cubic 审查不算数或还有行内发现没处理）"
      say "Cubic 对 ${sha:0:10} 没有行内评论，cubic-review 通过"
      return 0
    fi
    r=$((r + 1))
    if [ "$r" -gt "$LANE_FIX_ROUNDS" ]; then block "Bugbot 修了 $LANE_FIX_ROUNDS 轮还有评论" "$fb"; fi
    fix_round bugbot "$r" "$fb"
    step7
  done
}

pr_state() {  # pr_state <PR 号>：打印 OPEN、CLOSED 或 MERGED；查不出打印空
  gh pr view "$1" --json state --jq .state 2>/dev/null || true
}

merge_pr() {  # merge_pr <PR 号>：直接 squash 合并（乐观合并），不在最新的 main 上再跑一遍 CI。不用 merge queue：个人名下的仓库开不了（docs/05-runbook.md 第 5 节）。
  # 依据：PR 的必过检查已经全绿（第 7、8 步），pull_request 的 CI 测的是「PR 合进当时的 main」的结果；每个文件只归一张卡、
  # 入口文件冻结、卡开工前它的测试要的实现已经合并，所以两张卡各自是绿的、合在一起变红的情况很少。万一出了，
  # 合并之后 main 上的 CI（ci.yml 的 push 触发）会红，各条跑道的第 7 步看到 main 红了就等它修好（follow_main）。
  # 分支保护不勾「合并前分支必须是最新的」（docs/05-runbook.md 1.1 第 5 项）。有冲突：退出码 4，从第 1 步重做。
  local pr=$1 try sha st="" end mg
  sha=$(git rev-parse HEAD)
  wait_bugbot_gate "$pr" || block "cubic-review 还没有通过，不许合并"
  # main 的 CI 红着先不合：push 的那遍只测最新的 main，红着还往上合，红的区间越拉越长，越难找出是哪张卡弄红的
  wait_main_green 9
  for try in $(seq 1 "$LANE_MERGE_TRIES"); do
    if gh pr merge "$pr" --squash --match-head-commit "$sha"; then
      end=$((SECONDS + LANE_MERGE_TIMEOUT))
      while [ "$SECONDS" -lt "$end" ]; do
        st=$(pr_state "$pr")
        case "$st" in
          MERGED) return 0 ;;
          CLOSED) block "PR 被关掉了，没有合并" ;;
        esac
        sleep "$LANE_POLL"
      done
      block "gh pr merge 成功了，可是等了 $LANE_MERGE_TIMEOUT 秒 PR 还不是已合并"
    fi
    say "gh pr merge 失败（第 $try 次，最多 $LANE_MERGE_TRIES 次）"
    # 不马上重试：GitHub 一时出错、合并状态还在算时，马上重试会在几秒内把次数用完
    sleep "$LANE_POLL"
    # 命令报错、合并其实已经做完（例如网络断在回答上）
    st=$(pr_state "$pr")
    if [ "$st" = MERGED ]; then say "PR 其实已经合并了"; return 0; fi
    mg=$(gh pr view "$pr" --json mergeable --jq .mergeable 2>/dev/null || true)
    if [ "$mg" = CONFLICTING ]; then say "和 main 有冲突"; exit 4; fi
  done
  block "直接合并试了 $LANE_MERGE_TRIES 次都没合进去"
}

step9() {  # 合并，等到合并（merge_pr）。和 main 有冲突：退出码 4，主流程从第 1 步重做
  local pr
  pr=$(pr_number)
  merge_pr "$pr"
  git -C "$LANE_REPO" fetch -q origin
  # grep 不加 -q：-q 看到第一行就退出，git log 再写就收到 SIGPIPE（退出码 141），pipefail 会把它当成没找到
  if ! git -C "$LANE_REPO" log origin/main --format=%s | grep "^\[$ID\]" >/dev/null; then
    say "PR 已合并，但 origin/main 上没有以 [$ID] 开头的提交标题：plan.py next 认不出它（查仓库的 squash 标题设置）"
    exit 5
  fi
  say "已合并"
}

step10() {  # 清理工作树和本地分支；重算现在能开工的卡
  cd "$LANE_REPO"
  git worktree remove --force "$WT"
  git branch -D "$BR"
  git fetch -q --prune origin || true
  python3 -I tools/plan.py next --from-git --lanes 8 | tee "$LANE_SESS/next.txt"
}

# ---- 主流程：每一步在 timeout 里重新调用本脚本 ----
main() {
  local n=$LANE_FROM_STEP redo=0 rc t
  local -a ts
  read -r -a ts <<<"$LANE_STEP_TIMEOUTS"
  export LANE_SESS="${LANE_SESS:-$SESSION_ROOT/$ID/$(date +%Y%m%d-%H%M%S)}"
  mkdir -p "$LANE_SESS"
  say "会话目录：$LANE_SESS"
  while [ "$n" -le 10 ]; do
    t=${ts[$((n - 1))]}
    say "第 $n 步开始（上限 $t 秒）"
    set +e
    timeout -k 60 "$t" "$SELF" --step "$n" "$ID" 2>&1 | tee -a "$LANE_SESS/step-$n.log"
    rc=${PIPESTATUS[0]}
    set -e
    case "$rc" in
      0) n=$((n + 1)); continue ;;
      2 | 3 | 5) exit "$rc" ;;
    esac
    if [ "$n" -eq 1 ]; then   # 取 main、建工作树、拉依赖失败：是环境问题，不开 PR；撤掉建了一半的工作树
      say "第 1 步失败（退出码 ${rc}），不开 PR"
      cd "$LANE_REPO"
      if [ -d "$WT" ]; then git worktree remove --force "$WT" || true; git branch -D "$BR" || true; fi
      exit 1
    fi
    if [ "$n" -eq 10 ]; then  # 已经合并了：不能再开 PR，留给人清理
      say "第 10 步（清理）失败（退出码 ${rc}）：卡已合并，工作树 $WT 和本地分支 $BR 留给人清理"
      exit 1
    fi
    case "$rc" in
      4)
        redo=$((redo + 1))
        if [ "$redo" -gt "$LANE_REDO_MAX" ]; then STEP=9 block "第 9 步合不进去，从第 1 步重做了 $LANE_REDO_MAX 次还是合不进去"; fi
        say "从第 1 步重做（第 $redo 次），基于新的 main"
        cd "$LANE_REPO"
        git worktree remove --force "$WT"
        git branch -D "$BR"
        export LANE_SESS="$LANE_SESS/redo-$redo"
        mkdir -p "$LANE_SESS"
        n=1 ;;
      124 | 137) STEP=$n block "第 $n 步超过 $t 秒" "$LANE_SESS/step-$n.log" ;;
      *) STEP=$n block "第 $n 步出错（退出码 ${rc}）" "$LANE_SESS/step-$n.log" ;;
    esac
  done
  say "完成"
}

if [ -n "$STEP" ]; then
  case "$STEP" in
    1) step1 ;;
    2) cd "$WT"; step2 ;;
    3 | 4 | 5 | 6 | 7 | 8 | 9 | 10) cd "$WT"; lists; "step$STEP" ;;
    *) echo "没有第 $STEP 步" >&2; exit 1 ;;
  esac
  exit 0
fi
main
