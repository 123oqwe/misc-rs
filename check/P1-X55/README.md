# P1-X55 独立复核报告（第三轮）

复核对象：`c004ecaa2345e64222eb8091106fec218eb93a33`（`git rev-parse HEAD` 一致）。base 为 merge-base：`733b69a9e1d0bb401ec2a0d298329c2739074ca2`（HEAD 与最新 `origin/main` 的 merge-base）。工作树：`/Users/guanjieqiao/oa-lanes/L3-check`，复核分支 `check/P1-X55`。只跑静态脚本与工具自测，未跑 cargo。

结论：**PASS（通过）**。基线 `green_cmd` 三段全绿；15 条卡面用例全部通过；owner 21:58 口径的 6 处新增测试全部在 `440e5792` 失败、在 `c004ecaa` 通过；复核材料按《06》5.1 新格式放在本分支根目录 `check.json`（不是旧 `manifest.json`）。

## 一、基线与范围

| 检查 | 结果 |
|---|---|
| `python3 -I tools/tests/test_checks.py` | exit 0，`Ran 122 tests in 338.611s` / `OK` |
| `bash tools/selftest.sh` | exit 0（见文末基线日志） |
| `python3 -I tools/plan.py check --scope` | exit 0，`通过：750 张卡` |
| `git diff --name-only 733b69a9..c004ecaa` | 只有卡 `edits` 内 5 个文件：`tools/check_paths.py`、`tools/check_tdd.py`、`tools/plan.py`、`tools/selftest.sh`、`tools/tests/test_checks.py` |
| `tools/tests/test_checks.py` 相对 base | 701 行纯新增、0 删除；未删已有测试函数或改已有 assertion |

首测提交 `0400c6f4` 只有 `tools/tests/test_checks.py`（+539）；`440e5792` 只加 6 条新测试（+97）；`f90c85cc` 只改 `tools/check_paths.py`、`tools/check_tdd.py`。行数超 400 按 owner 口径豁免。

## 二、owner 21:58 六处补丁逐条

六条新测试在 `440e5792` 上单跑均 exit 1（断言红），在 `c004ecaa` 上均 exit 0：

| 口径 | 实现位置 | 新测试 | 红（440e5792） | 绿（c004ecaa） |
|---|---|---|---|---|
| replaces 放行 if/return | `tools/check_paths.py:317,330`（`allow_funcs` 跳过 if/return/属性检查） | `test_replaces_allows_if_and_return` | `1 != 0 : P15-A02: ... disabled branch added: if true { return; }` | exit 0 |
| 脚本最后一行 exit0 / #assert / docstring | `tools/check_paths.py:203-208,230-239`（exit 0 只有后面还有非空行才拦；注释/文档串不拦） | `test_new_shell_test_may_end_with_exit_zero` | `1 != 0 : ... line 3: disabled line added: exit 0` | exit 0（中间 exit 0 的反例 exit 1） |
| 老测试 let 字面量冻结 | `tools/check_paths.py:25,275-283`（`LET_LIT_RE` 逐函数冻结） | `test_old_test_let_literal_is_frozen` | `0 != 1 : P15-A02: 改了 1 个文件，越界 0 个` | exit 0；改 `let want = 5`→`6` 报 `let literal changed or removed` |
| 门卡 evals/evidence 证据 | `tools/check_tdd.py:180-187`（`gate_only`/`gate_ev` 前缀加 `evals/evidence/`） | `test_gate_evidence_dir_skips_first_commit` | `1 != 0 : P15-X09: 只有 1 个提交...` | exit 0 |
| `_gh` token 请求头 | `tools/check_paths.py:413-416`（urllib 回退请求加 Bearer 认证头） | `test_gh_fallback_sends_token_header` | `AssertionError: 'authorization' not found` | exit 0，头为 `bearer ...` |
| fix-main 首交带新卡 | `tools/check_tdd.py:188-189`（有效 `fix-main` 标签允许首交带 `docs/tasks/`） | `test_fix_main_first_commit_may_add_its_card` | `1 != 0 : P15-L90: 第 1 个提交 ... 只许动本卡 tests 里的文件，却改了 docs/tasks/x.json` | exit 0；无标签反例仍 exit 1 |

补充探针：新增测试文件里 `# assert` 注释与含 `assert` 的 docstring 均放行（exit 0）；原测试函数里追加 `# assert` 注释、单行 docstring、`exit 0` 最后一行均放行；旧测试里追加 `return`/裸三引号仍拦截。

## 三、15 条卡面用例

全部 15 条对应测试在 `P15GuardChecks` 内且全量 `test_checks.py`（122 tests）通过；逐条结论与证据：

| # | 用例 | 结论 | 证据 |
|---|---|---|---|
| 1 | normal_card_may_edit_old_file | 过 | 单测 green；fg1 补丁真红 `1 != 0 : P15-B11: 不许改 crates/agent-cli/src/open.rs` |
| 2 | file_outside_the_card_is_refused | 过 | 单测 green；b1/ch1 补丁真红 `0 != 1 : P15-B11: 改了 3 个文件，越界 0 个` |
| 3 | skeleton_is_checked_too | 过 | 单测 green；G01 首份点名越界，G01a/L03a 拒绝不存在的卡号；`real_cards()` 验真实编号 |
| 4 | regenerated_spec_is_in_bounds | 过 | 单测 green；fg2 补丁真红 `1 != 0 : P15-M01: 不许改 docs/04-spec/07-std-providers.md` |
| 5 | hand_edited_spec_is_refused | 过 | 单测 green，点名规格且不点名 `models.toml` |
| 6 | old_trunk_cards_still_pass | 过 | 单测 green；P1-X45 pass，`plan.py check` 报 `trunk is only for phase 0 and 1 cards` |
| 7 | p15_has_no_skeleton_bypass | 过 | 单测 green；ch2 补丁真红 `0 != 1 : P15-A02: 2 个提交，问题 0 处`；门卡首交证据/代码分支已测 |
| 8 | old_tests_only_grow | 过 | 单测 green；ch3 补丁真红 `0 != 1 : P15-A02: 3 个提交，问题 0 处`；新 `test_reject_middle_delete_restored` green |
| 9 | samples_belong_to_a_card | 过 | 单测 green：fixtures、新样本归属、旧样本冻结、golden-ok 头 SHA/过期拒绝、plan 拒绝 crates fixtures |
| 10 | old_trunk_cards_skip_tdd_too | 过 | 单测 green；fg3 补丁真红 `1 != 0 : P1-X45: 只有 1 个提交，至少要两个（先红后绿）` |
| 11 | skeleton_may_fill_in_old_places | 过 | 单测 green；fg4 补丁真红 `1 != 0 : P15-G02: 不许改 crates/agent-runtime/src/driver.rs` |
| 12 | a_new_tool_test_runs_without_being_listed | 过 | 单测 green；ch4 补丁真红 `0 != 1 : test_fail (test_x.T.test_fail) ... FAIL` |
| 13 | fix_main_brings_its_own_card | 过 | 单测 green；新 `test_fix_main_first_commit_may_add_its_card` green，无标签反例 exit 1 |
| 14 | no_lane_scratch_in_main | 过 | 单测 green：草稿越界，`RESULT.json`/`base:` 提交被拒 |
| 15 | provenance_before_impl | 过 | 单测 green；b2 补丁真红 `0 != 1 : P15-A02: red evidence was not checked (--proof not given); wiring is P1-X49's job`；ch5 真红 `0 != 1 : P15-A02: 2 个提交，问题 0 处` |

## 四、contract 三项

- `contract.accept`：**过**。只改卡内 5 个文件；首测提交纯测试；补测 `440e5792` 纯测试且六条在 `440e5792` 真红；实现只改检查脚本。行数超 400 已豁免。
- `contract.reject`（中途删断言再补回）：**过**。`test_reject_middle_delete_restored` 在 head exit 0；`r1_only_final_state.patch` 应用到干净 head 后它真红 `0 != 1 : P15-A02: 3 个提交，问题 0 处`（`old_tests_only_grow` 同样真红）。
- `contract.verify`：**过**。`check_tdd.py` 逐提交 `growth_issues` + `first_frozen`/`first_lines` 复核；r1 补丁只核对首提交后被上述测试杀死。

## 五、复核材料（根目录 `check.json`）

base=`733b69a9e1d0bb401ec2a0d298329c2739074ca2`，head=`c004ecaa2345e64222eb8091106fec218eb93a33`。`tools/break.py` 的 `verify_materials` 对清单返回 `[]`。

- 改坏产品不同位置（2 处）：`b1_allow_outside_file`（`tools/check_paths.py:665`，点名 `file_outside_the_card_is_refused`，断言 `0 != 1 : P15-B11: 改了 3 个文件，越界 0 个`）；`b2_skip_first_commit_purity`（`tools/check_tdd.py:183`，点名 `provenance_before_impl`，断言 `0 != 1 : P15-A02: red evidence was not checked (--proof not given); wiring is P1-X49's job`）。
- contract.reject 补丁：`r1_only_final_state`（`tools/check_tdd.py:232`，`reject: true`，点名 `old_tests_only_grow`，断言 `0 != 1 : P15-A02: 3 个提交，问题 0 处`；同时杀死 `test_reject_middle_delete_restored`）。
- 首绿覆盖（4 条 `kind: ok` 用例各一补丁）：`fg1_drop_edits`、`fg2_spec_rejected`、`fg3_trunk_not_exempt`、`fg4_skeleton_old_rs_refused`。
- when:pr 挑战（5 条，`catches` 与 `docs/tasks/_p15-challenges.json` 登记表逐字一致）：`ch1_allow_outside`、`ch2_accept_compile_failure`、`ch3_allow_ignore`、`ch4_selftest_ignore_python`、`ch5_accept_first_green_failed`；每个补丁在干净副本上使点名的该用例真失败，并有对应断言原文。
- 12 个补丁内容两两不同，且都不改测试文件；均能干净 apply 到 `c004ecaa`，声明的 `file:line` 与实际改动行一致。

## 六、观察（按 owner 口径留批末，不阻断本轮）

- 骨架卡仍跳过 let 字面量冻结（`growth_issues(..., skeleton=True)`）。
- `replaces` 的 if/return 放行目前只在 Rust 旧测试分支生效；Python 旧测试分支未用 `allow_funcs`。
- 新增测试只覆盖了 `#assert`/docstring 的放行路径（已手工探针确认），未单列这两条断言用例。
