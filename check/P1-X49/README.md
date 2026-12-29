# P1-X49 独立复核报告

复核对象：`a78d5512b38216b007833cc9453640e8aa78660e`（`git rev-parse HEAD` 一致）。base 为 merge-base：`46510cc37edb72cbe70bdbeba32fce8fbb1d2083`。工作树：`~/oa-lanes/L2-check`，复核分支 `check/P1-X49`。只跑静态脚本与工具自测，未跑 cargo。

结论：**复核材料合格（PASS）**。基线 `test_outer.py`、`test_checks.py` 全绿；`check.json` 的 `verify_materials`、`_patch_files`、日志断言解析逐项通过；22 个补丁在干净副本上使点名用例真失败，点名的断言原文与日志一致。另有 3 项非材料观察列在文末，供 owner/writer 合并前确认。

## 一、基线与提交

| 项 | 证据 |
|---|---|
| `python3 -I tools/tests/test_outer.py` | exit 0，`Ran 54 tests in 102.001s` / `OK`（`logs/baseline-test_outer.log`） |
| `python3 -I tools/tests/test_checks.py` | exit 0，`Ran 204 tests in 670.471s` / `OK`（`logs/baseline-test_checks.log`） |
| `tools/selftest.sh` 余下部分 | `lane_sim/run.sh` rc 0、未知场景 rc 2；`evals/test_graders.sh` 与 `scenarios` 均 rc 0（日志见 `logs/baseline-*.log`）；两个 unittest 文件即上两行 |
| 首个提交 `506ef886` | 只新增 `tools/tests/test_outer.py`（+1391），是 X49 首个提交 |
| `git diff --name-only 46510cc3..a78d5512` | 16 个文件，均在 X49 交付范围或 `#397` 补登文件内（见文末观察 3） |
| PR 同头 CI | `test ubuntu-24.04`、`test macos-15`、`test windows-2025`、`offline` 等 13 项通过；`block-status` main-only 跳过；`mutants` 当时因远端无 `check/P1-X49` 退 1；`cubic-review` 因该版尚无 Cubic 审查退 1 |

## 二、复核材料（根目录 `check.json`）

`base=46510cc3...`、`head=a78d5512...`。`tools/break.py` 的 `verify_materials` 返回 `[]`，22 个补丁内容两两不同且不碰测试文件。

### 改坏产品（2 处）

| 补丁 | 位置 | 点名用例 | 断言原文（截断） |
|---|---|---|---|
| `break1_fake_crossing` | `tools/outer.py:1232` | `one_fake_voids_the_crossing` | `0 != 1 : books-1  2 of 2 green` |
| `break2_unmerged_by` | `tools/outer.py:197` | `waiting_on_an_unmerged_card_is_not_due` | `'a needs P15-R12 too: add it to its "by" in this PR' not found in ...` |

### contract.reject 补丁（1 处）

| 补丁 | 位置 | 点名用例 | 断言原文（截断） |
|---|---|---|---|
| `reject_compile_as_red` | `tools/outer.py:248` | `outer_checks_must_be_red_when_registered` | `'red' == 'red' : compile` |

### 首绿（`kind: ok`）覆盖（5 条各一补丁）

| 补丁 | 位置 | 用例 | 断言原文（截断） |
|---|---|---|---|
| `fg1_early_green` | `tools/outer.py:1212` | `early_green_is_pointed_out` | `'green before its cards: "a" ... Is the check too loose?' not found in ...` |
| `fg2_block_state` | `tools/outer.py:2033` | `block_status_is_written_on_main` | `'state=pending' not found in ...` |
| `fg3_turns_green` | `tools/plan.py:1662` | `card_text_lists_what_it_turns_green` | `'turns_green' not found in ...` |
| `fg4_later_batch` | `tools/plan.py:432` | `later_batch_does_not_wait_for_a_file` | `'P15-X06' not found in {'P15-G05'}` |
| `fg5_next_order` | `tools/plan.py:1524` | `next_requires_merged_parents` | `2 not less than 0` |

### when: pr 挑战检查（14 条，与 `docs/tasks/_p15-challenges.json` 逐字对应）

12 条「放过本应拒绝的输入或拒绝正例 `<case>`」各一补丁，外加 JT02「替换错误结果仍然过关」与 1-half「只看正文已合或唯一绿项就判齐」：

| 补丁 | 用例 | 断言原文（截断） |
|---|---|---|
| `ch_due` | `due_check_still_red_blocks` | `'P15-L08 was to turn "a" green; it is still red' not found in ...` |
| `ch_green_back` | `green_check_may_not_go_back` | `0 != 1 : "a" is red again in block books (books-1)` |
| `ch_registered` | `registered_check_must_exist` | `'no test named "a"' not found in ...` |
| `ch_compiled` | `gate_counts_only_what_was_compiled` | `1 != 0 : "a" is red again in block books (books-1)` |
| `ch_systems` | `each_system_judges_its_own_checks` | `'b' not found in '(test(/(^|::)a$/) | test(/(^|::)d$/))'` |
| `ch_stub_red` | `outer_checks_must_be_red_when_registered` | `'too loose' not found in ...` |
| `ch_next_parents` | `next_requires_merged_parents` | `'P15-L09' unexpectedly found in ...` |
| `ch_own_cross` | `own_tests_do_not_count_as_a_crossing` | `0 != 1 : not crossed yet: runner/db -> budget::close` |
| `ch_call_nobody` | `a_call_nobody_crossed_holds_the_gate` | `0 != 1 : not crossed yet: verify/frame -> approve::later` |
| `ch_sql` | `sql_on_somebody_elses_table_is_red` | `0 != 1 : ok stubs_say_not_yet` |
| `ch_names` | `names_that_come_with_their_bodies` | `'P15-X33 is merged but there is no test named "a"' not found in ...` |
| `ch_red_assert` | `red_requires_assertion` | `'red' == 'red' : skipped line` |
| `ch_jt02` | `outer_checks_must_be_red_when_registered` | `'red' == 'red' : wrong_commit` |
| `ch_half` | `mine_answers_for_one_card` | `'these results are for ...' not found in 'stale results for ...'` |

每个补丁在干净副本上单独跑点名用例均为 exit 1；去掉补丁后同用例绿（日志在 `logs/<id>.patch-test.log`，全部经 `break.py._parse_failures` 复核，失败用例名与断言原文匹配）。

## 三、观察（不改变材料结论，合并前请 owner/writer 确认）

1. 卡面用例 `a_single_commit_of_tests_only_is_fine`（benign，#31）在 `tools/tests/test_outer.py` 里没有同名测试函数；其余 30 条都有。复核用临时独立夹具验证了 `outer.py single` 与 `check_tdd.py` 对「只有测试提交的外环卡」均 exit 0，但按「一个用例一个测试函数」仍缺一条正式用例。
2. `tools/tests/test_checks.py` 除 `ORIGINAL_CI_NORMALIZED_SHA` 外还改了一处 `test_hosted_reference` 的 `names` 夹具（加 `block-status`）；卡注只写了准改 SHA 这一处，请确认该夹具同步是否获准。
3. `docs/04-spec/13-invariants.md` 在 `46510cc3..a78d5512` 内改了一行（R1-14 的 offline 命令），但不在权威卡 P1-X49 的 `edits`；`check_paths.py` 因旧卡 `cross.json` 的 `trunk: true` 直接跳过归属检查。请 owner 确认这处冻结文件的同步是否获准。
