#!/bin/sh
# check_rails.sh 的自测（CI 的 rails 作业调；docs/04-spec/16-ci-and-gates.md#ci）。
# 每个用例在 HEAD 的一份临时 git worktree 里造一种违规，跑那里的 check_rails.sh，
# 断言退出码和输出；每个用例一份新副本，就是还原。全跑完再以非 0 退出。
set -u

cd "$(dirname "$0")/.." || exit 2

tmp=$(mktemp -d) || exit 2
cleanup() {
  git worktree prune >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 2' HUP INT TERM

status=0
n=0
wt=

# $1 用例名，$2 期望退出码，其余每个参数都是输出里必须有的文字。
check() {
  name=$1
  want_status=$2
  shift 2
  got_status=0
  out=$(cd "$wt" && sh tools/check_rails.sh 2>&1) || got_status=$?
  ok=1
  [ "$got_status" -eq "$want_status" ] || ok=0
  for want in "$@"; do
    case "$out" in
      *"$want"*) ;;
      *) ok=0 ;;
    esac
  done
  if [ "$ok" -eq 0 ]; then
    status=1
    echo "FAIL $name (exit $got_status, expected $want_status)"
    printf '%s\n' "$out"
  fi
  git worktree remove --force "$wt" >/dev/null 2>&1 || true
}

new_worktree() {
  n=$((n + 1))
  wt="$tmp/wt_$n"
  if ! git worktree add --detach "$wt" HEAD >/dev/null 2>&1; then
    echo "git worktree add failed" >&2
    exit 2
  fi
}

# 0. 正式文件里的裸编号仍报错，在规划目录中测试记忆规则编号。
new_worktree
printf '\n%s%s N-%s\n' 裁 决 35 >> "$wt/docs/05-runbook.md"
check ruling_ref_in_docs 1 "violation [no-ruling-refs]"
new_worktree
printf '\nN-%s\n' 35 >> "$wt/docs/05-runbook.md"
check bare_number_in_runbook 1 "violation [no-ruling-refs]"
new_worktree
mkdir -p "$wt/docs/proposals/p15"
printf '\nN-%s\n' 35 >> "$wt/docs/proposals/p15/number.md"
check rule_number_alone_ok 0
new_worktree
printf '\n%s%s：N-%s\n' 裁 决 35 >> "$wt/docs/proposals/p15/06-workflow.md"
check explicit_in_proposal 1 "violation [no-ruling-refs]"
new_worktree
printf '\nN-%s\n' 35 >> "$wt/docs/tasks/cross.json"
check bare_in_legacy_card 1 "violation [no-ruling-refs]"
new_worktree
printf '\n%s%s：N-%s\n' 裁 决 35 >> "$wt/docs/05-runbook.md"
check ruling_ref_fullwidth 1 "violation [no-ruling-refs]"

# blocks.json 是 1.5 卡的原文照抄，里面有规则号要放行；同目录别的文件照旧红。
new_worktree
printf '\n{"rule": "N-%s"}\n' 35 >> "$wt/docs/tasks/blocks.json"
check ruling_in_blocks_copy_ok 0
new_worktree
printf '{"rule": "N-%s"}\n' 35 > "$wt/docs/tasks/other-card.json"
check ruling_in_other_task_file_red 1 "violation [no-ruling-refs]"

# 同一轮要求报出每个命中文件及起始行，不能被同时发生的另一处命中掩盖。
new_worktree
printf 'phase N-%s，ASN-%s\n' 1 35 > "$wt/docs/number.md"
printf '记忆规则 N-%s；裁决另见正文。\n' 35 > "$wt/docs/proposals/p15/number.md"
printf '["N-%s"]\n' 35 > "$wt/docs/tasks/_p15-2a-memory-example.json"
printf '["N-%s"]\n' 35 > "$wt/docs/tasks/p15-challenges.json"
printf '> 规则 N-%s\n>\n> %s%s另述。\n' 35 裁 决 > "$wt/docs/proposals/p15/distinct.md"
check bare_planning_only 0
new_worktree
printf '依%s%s编号：\140N-%s\140\n' 裁 决 35 > "$wt/docs/proposals/p15/number.md"
printf '\n%s%s\n**N-%s**\n' 裁 决 35 > "$wt/docs/proposals/p15/wrap.md"
printf '["%s%s（Ｎ－３５）"]\n' 裁 决 > "$wt/docs/tasks/_p15-2a-memory-example.json"
printf '["%s%s第 N-%s 号"]\n' 裁 决 3 > "$wt/docs/tasks/p15-2a-memory-example.json"
printf '["%s%s #n-%s"]\n' 裁 决 35 > "$wt/docs/tasks/_p15-challenges.json"
printf '["\\u88c1\\u51b3见\\nN-%s"]\n' 35 > "$wt/docs/tasks/p15-challenges.json"
printf '第 N-%s 号%s%s\n' 35 裁 决 > "$wt/docs/proposals/p15/reverse.md"
printf '见%s%s文件 N-%s\n' 裁 决 35 > "$wt/docs/proposals/p15/file.md"
printf '%s%s N―%s\n' 裁 决 35 > "$wt/docs/proposals/p15/dash.md"
printf '\n第 __N-%s__ 号%s%s\n第 **N-%s** 号%s%s\n%s%s N\\-%s\n' 35 裁 决 35 裁 决 裁 决 35 > "$wt/docs/proposals/p15/visible.md"
check formatted_rulings 1 "violation [no-ruling-refs]" \
  "docs/proposals/p15/number.md:1:" "docs/proposals/p15/wrap.md:2:" \
  "docs/tasks/_p15-2a-memory-example.json:1:" "docs/tasks/p15-2a-memory-example.json:1:" \
  "docs/tasks/_p15-challenges.json:1:" "docs/tasks/p15-challenges.json:1:" \
  "docs/proposals/p15/reverse.md:1:" "docs/proposals/p15/file.md:1:" "docs/proposals/p15/dash.md:1:" "docs/proposals/p15/visible.md:2:" \
  "docs/proposals/p15/visible.md:3:" "docs/proposals/p15/visible.md:4:"

# 1. 删掉真正的 #![no_std] 那行（文档注释里还有同样的字样）。
new_worktree
sed -i.bak '/^#!\[no_std\]$/d' "$wt/crates/agent-kernel/src/lib.rs"
check no_std_line_deleted 1 "violation [kernel-lints]"

# 2. deny 块改成 allow。
new_worktree
sed -i.bak 's/^#!\[deny($/#![allow(/' "$wt/crates/agent-kernel/src/lib.rs"
check deny_changed_to_allow 1 "violation [kernel-lints]"

# 3. 从 deps.allow 删掉 itoa 那一行。
new_worktree
sed -i.bak '/^itoa$/d' "$wt/crates/agent-kernel/deps.allow"
check kernel_dep_not_allowed 1 "violation [kernel-deps]" "dependency not in deps.allow: itoa"

# 4. 工具里直接 use std::fs。
new_worktree
printf '%s\n' 'use std::fs;' >>"$wt/crates/agent-std/src/tools/read.rs"
check std_fs_in_tool 1 "violation [tools-ext-io]"

# 5. os.rs、os_*.rs 之外的 .rs 文件里按系统分的 cfg。
new_worktree
printf '%s\n' '#[cfg(windows)]' >>"$wt/crates/agent-std/src/lib.rs"
check cfg_windows_outside_os_file 1 "violation [os-only]"

# 6. consumer-check 开了 testkit 特性。
new_worktree
sed -i.bak 's|^agent-runtime = { workspace = true }$|agent-runtime = { workspace = true, features = ["testkit"] }|' "$wt/tests/consumer/Cargo.toml"
check consumer_enables_testkit 1 "violation [consumer-no-testkit]"

# 7. 测试直接调 set_var。
new_worktree
printf '%s\n' 'fn bad() { std::env::set_var("OA_SETVAR_SELFTEST", "1"); }' >>"$wt/crates/agent-std/src/env/local.rs"
check set_var_called 1 "violation [no-set-var]"

# 8. use 引进 set_var 再调用。
new_worktree
printf '%s\n' 'use std::env::{remove_var, set_var};' >>"$wt/crates/agent-std/src/env/local.rs"
check set_var_imported 1 "violation [no-set-var]"

# 9. 跨行 use 导入 set_var。
new_worktree
printf 'use std::env::{\n    set_var,\n};\n' >>"$wt/crates/agent-std/src/env/local.rs"
check set_var_imported_multiline 1 "violation [no-set-var]"

# 10. 块注释里提到 set_var 不算违反。
new_worktree
printf '%s\n' '/* set_var is forbidden in crates/ */' >>"$wt/crates/agent-std/src/env/local.rs"
check set_var_in_block_comment_ok 0 "check_rails: all checks passed"

# 扫描设计期路径时，正常无命中、真实命中、诊断与读错分开核。
new_worktree
printf '%s%s\n' _wo rk >>"$wt/docs/05-runbook.md"
check design_path 1 "violation [no-design-paths]"
mkdir "$tmp/scanbin" || exit 2
real_grep=$(command -v grep) || exit 2
export real_grep
cat >"$tmp/scanbin/grep" <<'END'
#!/bin/sh
case "$*" in
  *']work'*) echo scan-unreadable >&2; exit "$scan_code" ;;
esac
exec "$real_grep" "$@"
END
chmod +x "$tmp/scanbin/grep" || exit 2
scan_saved_path=$PATH
for scan_code in 0 1 2; do
  export scan_code
  new_worktree
  PATH="$tmp/scanbin:$scan_saved_path"
  check "design_scan_$scan_code" 2 "scan-unreadable"
  PATH=$scan_saved_path
done

# 12. 假断言宏与改名导入。
new_worktree
printf '%s\n' 'macro_rules! assert_eq { ($($t:tt)*) => {} }' >> "$wt/crates/agent-std/src/env/local.rs"
check fake_assert_macro 1 "violation [no-fake-assert]" "crates/agent-std/src/env/local.rs:"
new_worktree
printf 'macro_rules !\n    r#assert {\n    ($($t:tt)*) => {};\n}\n' > "$wt/tests/consumer/tests/fake_assert.rs"
check fake_assert_raw_multiline 1 "violation [no-fake-assert]" "tests/consumer/tests/fake_assert.rs:"
new_worktree
mkdir -p "$wt/evals"
printf '%s\n' 'use crate::x::assert as assert_eq;' > "$wt/evals/fake.rs"
check fake_assert_renamed_import 1 "violation [no-fake-assert]" "evals/fake.rs:"
new_worktree
printf '%s\n' '// macro_rules! assert_eq { ($($t:tt)*) => {} }' 'const S: &str = "use x as assert;";' 'macro_rules! assert_sorted { ($($t:tt)*) => {} }' >> "$wt/crates/agent-std/src/env/local.rs"
check fake_assert_comments_strings_suffix_ok 0 "check_rails: all checks passed"

# 13. 入库文件里的钥匙（拼接写，别让本脚本自己命中）。
new_worktree
printf '\n%s%s%s\n' 'sk-' 'ant-' 'AAAAAAAAAAAAAAAAAAAAAAAA' >>"$wt/README.md"
check no_secrets_tracked_file 1 "violation [no-secrets]" "README.md:"
new_worktree
printf '\n%s%s\n' 'sk-' 'ant-test' >>"$wt/README.md"
check no_secrets_short_example_ok 0 "check_rails: all checks passed"

# 11. 干净副本全过。
new_worktree
check clean_copy_passes 0 "check_rails: all checks passed"

if [ "$status" -eq 0 ]; then
  echo "rails_selftest: all cases passed"
fi
exit "$status"
