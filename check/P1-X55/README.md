# P1-X55 独立复核报告（第二轮）

复核对象：`09a2f293566ed720c668b05ac0f97cff5cdd7103`（`git rev-parse HEAD` 一致）。base 为 merge-base：`339e029721565546430bf175203198b0a8b06f7b`（与 `origin/main` 相同）。工作树：`/Users/guanjieqiao/oa-lanes/L3-check`，复核分支 `check/P1-X55`。只跑静态脚本与工具自测，未跑 cargo。

结论：**PASS（通过）**。基线 `green_cmd` 三段全绿；15 条卡面用例逐条过；新补 3 条测试全过；按 owner 20:30 五条口径执行，上一轮阻断项均解除或明确豁免。复核材料按《06》5.1 新格式放在本分支根目录 `check.json`（不是旧 `manifest.json`）。

## 一、基线实测（头 09a2f293）

| 命令 | 结果 | 日志 |
|---|---|---|
| `python3 -I tools/tests/test_checks.py` | exit 0，`Ran 87 tests in 309.885s` / `OK` | `logs/baseline-test_checks.log` |
| `bash tools/selftest.sh` | exit 0，末行 `全部通过` | `logs/baseline-selftest.log` |
| `python3 -I tools/plan.py check --scope` | exit 0，`通过：750 张卡` | `logs/baseline-plan-check-scope.log` |

15 条卡面用例逐条单跑全部 exit 0（`logs/case-01..15-*.log`）。新增 3 条测试亦全部 exit 0：
- `test_reject_middle_delete_restored`：`logs/case-16-reject_middle_delete_restored.log`
- `test_gate_docs_only_skips_first_commit`：`logs/case-17-gate_docs_only_skips_first_commit.log`
- `test_gate_touching_code_is_checked_like_normal`：`logs/case-18-gate_touching_code_is_checked_like_normal.log`

## 二、15 条卡面用例逐条结论

| # | 用例 | 结论 | 证据 |
|---|---|---|---|
| 1 | normal_card_may_edit_old_file | 过 | 单测 exit 0；fg1 去掉 `edits` 后在 `test_normal_card_may_edit_old_file` 真红 `1 != 0 : P15-B11: 不许改 crates/agent-cli/src/open.rs`（`logs/fg1.patch-test.log`） |
| 2 | file_outside_the_card_is_refused | 过 | 单测 exit 0；b1、ch1 破坏后真红 `0 != 1 : P15-B11: 改了 3 个文件，越界 0 个`（`logs/b1.patch-test.log`、`logs/ch1.patch-test.log`） |
| 3 | skeleton_is_checked_too | 过 | 单测 exit 0：G01 首次越界点名 `install/install.sh`，G01a/L03a 均 exit 1，`real_cards()` 验真实编号且无 `P15-G01a` |
| 4 | regenerated_spec_is_in_bounds | 过 | 单测 exit 0；fg2 令 `spec_matches` 直接 False 后真红 `1 != 0 : P15-M01: 不许改 docs/04-spec/07-std-providers.md`（`logs/fg2.patch-test.log`） |
| 5 | hand_edited_spec_is_refused | 过 | 单测 exit 0，点名 `docs/04-spec/07-std-providers.md` 且不点名 `models.toml` |
| 6 | old_trunk_cards_still_pass | 过 | 单测 exit 0：旧格式 P1-X45 exit 0；P15 写 trunk 由 `plan.py check` exit 1 并写 `trunk is only for phase 0 and 1 cards` |
| 7 | p15_has_no_skeleton_bypass | 过 | 上轮门卡首交绕过已修。单测 exit 0 覆盖普通/骨架/门/测试卡仅实现或仅编译失败以及 expect:pass；`logs/gate-probe.log` 实测门卡两个纯实现提交 exit 1（`第 1 个提交没有改本卡 tests 里的文件`），门卡只动 `docs/gates/`+`tests/data/` 单提交 exit 0，碰代码单提交 exit 1；ch2 放过编译失败真红 `0 != 1 : P15-A02: 2 个提交，问题 0 处`（`logs/ch2.patch-test.log`） |
| 8 | old_tests_only_grow | 过 | 单测 exit 0：删/改断言/ignore/改名/cfg 五拒，纯追加通过，未授权改旧测试被拒；ch3 放过新增 `#[ignore]` 真红 `0 != 1 : P15-A02: 3 个提交，问题 0 处`；新用例 `test_reject_middle_delete_restored` exit 0，r1 补丁被它和新旧测试同时杀死（`logs/ch3.patch-test.log`、`logs/r1.patch-new-test.log`） |
| 9 | samples_belong_to_a_card | 过 | 单测 exit 0：fixtures 目录、新样本去 `tests/data/`、旧样本只读、golden-ok 带头 SHA 与过期标签拒绝、`plan.py check` 拒绝 crates 下 fixtures |
| 10 | old_trunk_cards_skip_tdd_too | 过 | 单测 exit 0：旧 P1-X45 exit 0 且写主干卡；P15 写 trunk 照查 exit 1；fg3 取消 exempt 后真红 `1 != 0 : P1-X45: 只有 1 个提交，至少要两个（先红后绿）`（`logs/fg3.patch-test.log`） |
| 11 | skeleton_may_fill_in_old_places | 过 | 单测 exit 0：骨架改老 .rs 与提议目录放行；删老测试 `assert_eq!` 被点名；fg4 去掉骨架老 .rs 放行后真红 `1 != 0 : P15-G02: 不许改 crates/agent-runtime/src/driver.rs`（`logs/fg4.patch-test.log`） |
| 12 | a_new_tool_test_runs_without_being_listed | 过 | 单测 exit 0：Python/Shell 自动发现、均红/仅 Python 红/仅 Shell 红/均绿=1/1/1/0、lane_sim 与评分器各两次、逐项破坏旧步骤均败、执行标记齐；ch4 放过 Python 失败真红 `0 != 1 : test_fail`（`logs/ch4.patch-test.log`） |
| 13 | fix_main_brings_its_own_card | 过 | 单测 exit 0，五场景通过与四条指定报错原文 |
| 14 | no_lane_scratch_in_main | 过 | 单测 exit 0：草稿越界，`RESULT.json` 与 `base:` 提交被拒 |
| 15 | provenance_before_impl | 过 | 单测 exit 0：先测后实现过，先实现后回滚在首提交拒，首绿/试验/门卡/外环/普通分类断言齐；b2 去掉首交纯测试检查真红 `0 != 1 : P15-A02: red evidence was not checked`，ch5 放过首绿失败真红 `0 != 1 : P15-A02: 2 个提交，问题 0 处`（`logs/b2.patch-test.log`、`logs/ch5.patch-test.log`） |

## 三、contract 三项

- `contract.accept`：**过**。分支相对 merge-base 只改 5 个卡 `edits` 内文件（`logs/scope.log`）；首提交 `0400c6f4` 只有 `tools/tests/test_checks.py` +539；`fe3cf076` 按 owner 要求只追加 3 条测试 +40；`6b3d3518` 改已交测试夹具属 owner 19:49 要求的证据带提交号（见下）。
- `contract.reject`（中途删断言再补回）：**过**。`r1_only_final_state.patch` 把 `check_tdd.py` 改为只核对首提交与终态、跳过所有后续提交；应用到干净树后新用例 `test_reject_middle_delete_restored` 真红（`AssertionError: 0 != 1 : P15-A02: 3 个提交，问题 0 处`，`logs/r1.patch-new-test.log`），`old_tests_only_grow` 亦真红（`logs/r1.patch-old-tests.log`）；干净树两用例均 exit 0。
- `contract.verify`（逐提交判断，不能只看终态差异）：**过**。`check_tdd.py` 逐提交核 `first_frozen`/`first_lines`/`growth_issues` 并做 head 复核；r1 补丁被上述测试杀死，证明测试锁住逐提交语义。

## 四、owner 20:30 五条口径落实

1. 中途删断言再补回反例：`fe3cf076` 的 `test_reject_middle_delete_restored` 存在且 exit 0；本轮 contract.reject 补丁被该新用例杀死（见上）。
2. 门卡首交：只有全部改动落在 `docs/gates/`、`tests/data/` 才跳过首交检查；碰其他文件按普通卡。新增 `test_gate_docs_only_skips_first_commit`、`test_gate_touching_code_is_checked_like_normal` 均过；`logs/gate-probe.log` 三组实测一致。
3. 行数超 400：owner 已豁免，本轮不再作为阻断项（实现非测试文件 base..HEAD 新增 911 行仅供记录）。
4. `--proof` 接线与标签例外归 P1-X49，不在本卡范围，本轮不以未接 `--proof` 或标签例外阻断本卡。
5. `6b3d3518` 修改已交测试夹具（4 处 proof 加 commit 字段并新增 `test_proof_is_for_this_commit`）为 owner 19:49 要求证据带提交号，已在 PR 正文说明，本轮不再阻断。

## 五、复核材料（根目录 `check.json`）

base=`339e029721565546430bf175203198b0a8b06f7b`，head=`09a2f293566ed720c668b05ac0f97cff5cdd7103`。所有补丁只改交付脚本/规则，不改测试文件；12 个补丁文件内容互不重复。

### 改坏产品不同位置的补丁（break，2 处不同位置）

| id | 位置 | 点名用例 | 断言原文 | 结果与日志 |
|---|---|---|---|---|
| b1_allow_outside_file | `tools/check_paths.py:619` `allowed=card_ok`→`True` | file_outside_the_card_is_refused | `0 != 1 : P15-B11: 改了 3 个文件，越界 0 个` | KILLED `logs/b1.patch-test.log` |
| b2_skip_first_commit_purity | `tools/check_tdd.py:177` `enforce_first=False` | provenance_before_impl | `0 != 1 : P15-A02: red evidence was not checked (--proof not given); wiring is P1-X49's job` | KILLED `logs/b2.patch-test.log` |

### contract.reject 补丁（1 个）

| id | 位置 | 点名用例 | 断言原文 | 结果与日志 |
|---|---|---|---|---|
| r1_only_final_state | `tools/check_tdd.py:225` 只遍历首提交，只比终态 | old_tests_only_grow（并另验新用例 reject_middle_delete_restored） | `0 != 1 : P15-A02: 3 个提交，问题 0 处` | KILLED；新用例日志 `logs/r1.patch-new-test.log`，旧用例日志 `logs/r1.patch-old-tests.log` |

### 首绿覆盖（覆盖全部 kind: ok 用例）

| id | 位置 | 覆盖用例 | 断言原文 | 结果与日志 |
|---|---|---|---|---|
| fg1_drop_edits | `tools/check_paths.py:359` 去掉 `edits` | normal_card_may_edit_old_file | `1 != 0 : P15-B11: 不许改 crates/agent-cli/src/open.rs` | KILLED `logs/fg1.patch-test.log` |
| fg2_spec_rejected | `tools/check_paths.py:447` `spec_matches` 直接 False | regenerated_spec_is_in_bounds | `1 != 0 : P15-M01: 不许改 docs/04-spec/07-std-providers.md` | KILLED `logs/fg2.patch-test.log` |
| fg3_trunk_not_exempt | `tools/check_tdd.py:29` `exempt` 返回 None | old_trunk_cards_skip_tdd_too | `1 != 0 : P1-X45: 只有 1 个提交，至少要两个（先红后绿）` | KILLED `logs/fg3.patch-test.log` |
| fg4_skeleton_old_rs_refused | `tools/check_paths.py:357` 去掉骨架老 .rs 放行 | skeleton_may_fill_in_old_places | `1 != 0 : P15-G02: 不许改 crates/agent-runtime/src/driver.rs` | KILLED `logs/fg4.patch-test.log` |

### when: pr 挑战（5 条，catches 与登记表逐字一致）

| id | catches（登记表原文） | 点名用例 | 断言原文 | 结果与日志 |
|---|---|---|---|---|
| ch1_allow_outside | 放过本应拒绝的输入或拒绝正例 file_outside_the_card_is_refused | file_outside_the_card_is_refused | `0 != 1 : P15-B11: 改了 3 个文件，越界 0 个` | KILLED `logs/ch1.patch-test.log` |
| ch2_accept_compile_failure | 放过本应拒绝的输入或拒绝正例 p15_has_no_skeleton_bypass | p15_has_no_skeleton_bypass | `0 != 1 : P15-A02: 2 个提交，问题 0 处` | KILLED `logs/ch2.patch-test.log` |
| ch3_allow_ignore | 放过本应拒绝的输入或拒绝正例 old_tests_only_grow | old_tests_only_grow | `0 != 1 : P15-A02: 3 个提交，问题 0 处` | KILLED `logs/ch3.patch-test.log` |
| ch4_selftest_ignore_python | 放过本应拒绝的输入或拒绝正例 a_new_tool_test_runs_without_being_listed | a_new_tool_test_runs_without_being_listed | `0 != 1 : test_fail` | KILLED `logs/ch4.patch-test.log` |
| ch5_accept_first_green_failed | 放过本应拒绝的输入或拒绝正例 provenance_before_impl | provenance_before_impl | `0 != 1 : P15-A02: 2 个提交，问题 0 处` | KILLED `logs/ch5.patch-test.log` |

## 六、改动范围与复现

- `git diff --name-only 339e0297..09a2f293` 只有 5 个文件，全部在卡 `edits` 内：`tools/check_paths.py`、`tools/check_tdd.py`、`tools/plan.py`、`tools/selftest.sh`、`tools/tests/test_checks.py`；`origin/main` 与本分支 merge-base 相同，无反向改动。
- 首提交 `0400c6f4` 纯测试（`tools/tests/test_checks.py` +539）；实现提交只改工具文件；`fe3cf076` 只追加测试；`6b3d3518` 测试夹具改动按 owner 口径 5 已说明。

```sh
cd ~/oa-lanes/L3-check
git rev-parse HEAD   # 09a2f293566ed720c668b05ac0f97cff5cdd7103
python3 -I tools/tests/test_checks.py
bash tools/selftest.sh
python3 -I tools/plan.py check --scope
```
