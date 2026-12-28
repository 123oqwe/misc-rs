# P1-X55 独立复核报告

复核对象：`d2ed9c76e1bbf3222570c4e2fd9e9622ec105114`（`git rev-parse HEAD` 一致）。工作树：`/Users/guanjieqiao/oa-lanes/L3-check`，复核分支 `check/P1-X55`。只跑静态脚本与工具自测，未跑 cargo。

结论：**不过（FAIL）**。基线 `green_cmd` 三段全绿，15 条用例里 14 条过、第 7 条不过；另有 3 个阻断项：contract.reject 补丁存活、实现行数超 M 卡 400 行上限、实现提交改了已交测试。第 0 批材料按《06》5.1 交在 `check/P1-X55/`。

## 一、基线实测

| 命令 | 结果 | 日志 |
|---|---|---|
| `python3 -I tools/tests/test_checks.py` | exit 0，`Ran 73 tests in 291.350s` / `OK` | `logs/baseline-test_checks.log` |
| `bash tools/selftest.sh` | exit 0，末行 `全部通过` | `logs/baseline-selftest.log` |
| `python3 -I tools/plan.py check --scope` | exit 0，`通过：750 张卡` | `logs/baseline-plan-check-scope.log` |

15 条卡面用例逐条单跑（`P15GuardChecks.<用例名>`）全部 exit 0，日志 `logs/case-01..15-*.log`。

## 二、15 条用例逐条结论

| # | 用例 | 结论 | 证据 / 备注 |
|---|---|---|---|
| 1 | normal_card_may_edit_old_file | 过 | 单测 OK；fg-01 破坏后 `test_checks.py:710` 真红，`1 != 0` 不许改 open.rs |
| 2 | file_outside_the_card_is_refused | 过 | 单测 OK；break-01、ch-01 破坏后 `:723` 真红，`0 != 1` 越界 0 个 |
| 3 | skeleton_is_checked_too | 过（测试弱） | 越界 install.sh 被点名，G01a/L03a 均 exit 1；只断言 rc1，未断言 `没有这张卡`，后缀猜卡实现也会过该测试 |
| 4 | regenerated_spec_is_in_bounds | 过 | 单测 OK；fg-02 破坏后 `:754` 真红，`1 != 0` |
| 5 | hand_edited_spec_is_refused | 过 | 单测 OK，点名 docs/04-spec 且不点名 models.toml |
| 6 | old_trunk_cards_still_pass | 过 | 单测 OK，旧 P1-X45 exit 0，P15 trunk 由 plan.py check 报错 |
| 7 | p15_has_no_skeleton_bypass | **不过** | 单测 OK，但门卡 `kind=gate` 只提交两个实现提交时 `check_tdd.py` exit 0（`enforce_first` 排除 gate）；测试只造单提交被提交数拦下，门卡绕过仍存在。见 `logs/finding-gate-skeleton-bypass.log` |
| 8 | old_tests_only_grow | 过 | 单测 OK，五种破坏均拒、纯追加放行；break-03/ch-03 真红。但“删断言再补回”无测试锁住，见三.1 |
| 9 | samples_belong_to_a_card | 过 | 单测 OK，fixtures/新样本/旧样本/golden-ok/过期标签/plan fixtures 全覆盖；break-05 在 `:934` 真红。标签过期只单测 golden-ok，rule/test-change 走公共逻辑未单测 |
| 10 | old_trunk_cards_skip_tdd_too | 过 | 单测 OK；fg-03 破坏后 `:953` 真红，`1 != 0` |
| 11 | skeleton_may_fill_in_old_places | 过 | 单测 OK；fg-04 `:970` 真红，break-03 `:978` 真红；删 assert_eq 被点名 |
| 12 | a_new_tool_test_runs_without_being_listed | 过（测试缺口） | 单测 OK，Python/Shell 自动发现、均红/仅 Python 红/仅 Shell 红/均绿=1/1/1/0、lane_sim 两次、评分器两次、逐项破坏旧步骤均实测；break-04/ch-04 真红。卡面 then 追加的注释/echo/提前退出/丢文件四类无效脚本未覆盖 |
| 13 | fix_main_brings_its_own_card | 过 | 单测 OK，五个场景通过/四条指定报错原文均断言 |
| 14 | no_lane_scratch_in_main | 过 | 单测 OK，草稿越界、RESULT.json 与 base: 提交被拒 |
| 15 | provenance_before_impl | 过 | 单测 OK，先测后实现通过、先实现后回滚在首个越界提交拒；首绿/试验/门卡/外环/普通分类断言齐；break-02 `:1142`、ch-05 `:1168` 真红 |

## 三、阻断问题

### 1. contract.reject 补丁存活（无合格材料）

补丁 `patches/reject/contract-reject-only-final-state.patch` 让 `check_tdd.py` 跳过中间提交，只核首尾（等价“只看终态差异”）。

- 夹具 `challenges/reject_fixture.py`：首提交加测试，中途提交删一条断言，末提交补回。
- 未打补丁：exit 1，点名第 3 个提交 `submitted test line changed after the first commit` / `assertion changed or removed`（`logs/reject-clean.log`）。
- 打补丁：exit 0，`4 个提交，问题 0 处`（`logs/reject-patched.log`）。
- 打补丁后全量 `tools/tests/test_checks.py`：`Ran 73 tests ... OK`（`logs/reject-mutant-full-test.log`）。没有任何现存用例变红，按《06》5.1 “没有合格材料即阻断”，本项 FAIL。

### 2. 实现新增行数超 M 卡上限

卡 `size: M`，`max_lines=400`。首提交 `0400c6f4` 后实现提交共新增 872 行（不含测试文件；含 test_checks.py 的 +29/-4 为 901 行）。逐提交统计与 `git diff --numstat 0400c6f4..HEAD` 见 `logs/scope-and-commit-findings.log`。超限 472 行，违反 AGENTS 第 11 条。

### 3. 实现提交修改已交测试

提交 `6b3d3518` 标题为 `[P1-X55] impl: ...`，却修改 `tools/tests/test_checks.py`（+29/-4）：4 处既有测试的 proof 夹具被改、新增 `test_proof_is_for_this_commit`。违反《06》5 “不得删改已交测试”与 AGENTS 第 6 条。见 `logs/scope-and-commit-findings.log`。

### 4. 用例 7 门卡首交绕过

`tools/check_tdd.py` 的 `enforce_first` 排除 `kind == "gate"`。实测门卡 `P15-X06` 两个纯实现提交：`check_tdd.py` exit 0，`2 个提交，问题 0 处`。现有测试只造单提交（被“至少要两个提交”拦下），未锁住门卡首交规则。见 `logs/finding-gate-skeleton-bypass.log`。

## 四、材料清单（四类）

### break（5 个，不同位置，全部 KILLED）

| 补丁 | 位置 | 目标用例与断言 | 结果 |
|---|---|---|---|
| break-01-allow-outside-file | check_paths main `allowed=True` | file_outside_the_card_is_refused `:723` | KILLED `0 != 1` |
| break-02-skip-first-commit-purity | check_tdd `enforce_first=False` | provenance_before_impl `:1142` | KILLED `0 != 1` |
| break-03-drop-assert-removal-guard | check_paths growth_issues 断言移除检查 | skeleton_may_fill_in_old_places `:978` | KILLED `0 != 1` |
| break-04-selftest-ignore-python-failures | selftest.sh 忽略 Python 失败 | a_new_tool_test_runs_without_being_listed `:1041` | KILLED `0 != 1` |
| break-05-stale-label-accepted | check_labels `fresh=True` | samples_belong_to_a_card `:934` | KILLED `0 != 1` |

### contract.reject（1 个，SURVIVED）

`patches/reject/contract-reject-only-final-state.patch`，上述三.1，FAIL。

### first_green（4 个，覆盖全部 kind:ok 首绿，全部 KILLED）

| 补丁 | 覆盖用例 | 断言 | 结果 |
|---|---|---|---|
| fg-01-drop-edits-from-allowed | normal_card_may_edit_old_file | `:710` | KILLED `1 != 0` |
| fg-02-spec-regeneration-rejected | regenerated_spec_is_in_bounds | `:754` | KILLED `1 != 0` |
| fg-03-old-trunk-tdd-not-skipped | old_trunk_cards_skip_tdd_too | `:953` | KILLED `1 != 0` |
| fg-04-skeleton-old-rs-refused | skeleton_may_fill_in_old_places | `:970` | KILLED `1 != 0` |

### when:pr 挑战（5 条，全部 KILLED）

| 挑战 | 目标用例 | 补丁意义 | 断言 | 结果 |
|---|---|---|---|---|
| ch-01 | file_outside_the_card_is_refused | 反转放行越界文件 | `:723` | KILLED |
| ch-02 | p15_has_no_skeleton_bypass | 接受编译失败为红证据 | `:822` | KILLED |
| ch-03 | old_tests_only_grow | 放过新增 #[ignore] | `:866` | KILLED |
| ch-04 | a_new_tool_test_runs_without_being_listed | 忽略 shell 测试失败 | `:1026` | KILLED |
| ch-05 | provenance_before_impl | 放过首绿失败用例 | `:1168` | KILLED |

所有补丁均逐个在隔离副本 `git apply` 后运行目标单测，确认断言真失败；恢复后同一用例重新 OK（各用例日志与 `patches/*` 对应）。

## 五、改动范围与检查真实性

- 分支提交相对 merge-base `36e044df`（P1-X44）只改 5 个文件，全部在卡 `edits` 内：`tools/check_paths.py`、`tools/check_tdd.py`、`tools/plan.py`、`tools/selftest.sh`、`tools/tests/test_checks.py`。范围 PASS。
- 首提交 `0400c6f4` 只有 `tools/tests/test_checks.py` +539，纯测试。PASS。
- `origin/main` 复核时已前进到 `339e0297`（含 X43/X48）。两刀 `origin/main..HEAD` 会列出 X43/X48 的反向差异，不是本分支改动；合前需合主干并重跑复核。见 `logs/scope-and-commit-findings.log`。
- 15 条用例都是真实子进程夹具，断言退出码与报错原文，无空跑或 `#[ignore]`。但存在三.1 无 contract.reject 锁、三.4 门卡测试只测单提交，以及用例 3/8/9/12 的上述断言覆盖缺口。

## 六、复现

```sh
cd ~/oa-lanes/L3-check
git rev-parse HEAD   # d2ed9c76e1bbf3222570c4e2fd9e9622ec105114
python3 -I tools/tests/test_checks.py
bash tools/selftest.sh
python3 -I tools/plan.py check --scope
python3 -I check/P1-X55/challenges/reject_fixture.py .
git apply check/P1-X55/patches/reject/contract-reject-only-final-state.patch
python3 -I check/P1-X55/challenges/reject_fixture.py .   # exit 0（应被拒）
python3 -I tools/tests/test_checks.py                     # 仍 73 OK
git checkout -- tools/check_tdd.py
```
