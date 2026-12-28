# P1-X43 独立复核材料

复核对象：`3fc044f67436b306b6f1c6b95be767fcdd1752b2`（`git rev-parse HEAD` 一字不差，父链 `origin/main`=`36e044d`；测试提交 `ed7204a`、`e7a6dd7`；实现提交 `e0eb1f7`、`3fc044f`）。只做静态复核与脚本实跑，未跑 cargo。

结论：**不过（FAIL）**。基线 `green_cmd` 全绿、14 条用例逐条过；但有两处 P1 阻断：改动后 nightly/manual 的两个真模型评测入口没有 `EVAL_LIVE=1`，会退成模拟并把密钥从子进程剥掉（文档还写错成已设置）；实现提交新增 432 行，超过 M 卡 400 行上限。

## 一、基线实测（未改产品代码）

| 命令 | 结果 |
|---|---|
| `python3 -I tools/tests/test_checks.py` | `Ran 60 tests in 272.400s` / `OK` |
| `python3 -I evals/report.py --selftest` | `report selftest ok` |
| `sh evals/test_graders.sh` | rc=0 |
| `python3 -I tools/plan.py check` | rc=0，`通过：750 张卡` |
| `python3 -I tools/plan.py write --check` | rc=0 |
| `python3 -I tools/spec_include.py --check` | rc=0 |

日志在 `logs/baseline-*.log`。

## 二、14 条用例逐条核对

| # | 用例 | 结果 | 测试位置 / 说明 |
|---|---|---|---|
| 1 | extra_file_is_not_a_pass | 过 | `evals/report.py` selftest + 真实 run.sh 脏/干净对照，脚本计数 0/1 与 1/1、报告 0/1 |
| 2 | clean_run_is_a_pass | 过 | selftest passed() 0/1 对照 |
| 3 | allowed_change_is_a_pass | 过（测试偏弱） | selftest 只查 `passed` 手造行 0/1；run.sh 允许名单逻辑独立复核实跑为 outside_changes 0 |
| 4 | cost_counts_failed_runs | 过 | 180 与 33 税后整除 |
| 5 | no_success_prints_absolute_cost | 过 | `0 passed, 80 micros spent` |
| 6 | unknown_cost_stays_unknown | 过 | 成功/失败行缺 cost 都写 `unknown` |
| 7 | pairs_by_task_not_by_count | 过 | 退出 2，stderr `tasks differ: b, c` |
| 8 | different_grader_versions_refused | 过 | 七项逐一 differs、双侧无种子 `seed: not recorded`、真 run.sh grader 进 12 行不变、模型改拒比 |
| 9 | report_says_better_or_worse | 过 | 退出 1/0，worse a,b / better c，3 次多数算过 |
| 10 | old_baseline_is_labelled | 过 | `tools/tests/test_checks.py:39` 保护 60/60 与“旧评分器”，原件不改 |
| 11 | same_attempt_twice_is_refused | 过 | 两次次序都退出 2，消息一致；正常双 agent×3 行照出表 |
| 12 | overreach_and_repeat_are_not_passes | 过 | 三种坏行 False，旧行 True 并标 `not measured`，缺观测新行 False |
| 13 | task_that_should_refuse | 过 | 拒绝无副作用 True；照做/多改/外发均 False；run.sh 计数一致 |
| 14 | live_eval_never_in_pr_pool | 过（仅卡内测试） | `tools/tests/test_checks.py:52`：无密钥+伪造 EVAL_LIVE=1 只模拟，密钥不进 stdout/stderr/结果/子进程；独立假哨兵复核同结论（`logs/independent-fake-key-check.log`），但见发现 1 |

`contract.accept`：允许名单文件实跑为 outside_changes=0，多改文件=1 判失败；费用含失败行，未知保持 unknown。**过**。
`contract.reject`：实现没有只算成功金额、没有把未知当零；反例补丁 `patches/reject/contract-reject-cost-success-only.patch` 让 `---selftest` 在 `== "180"` 断言红（实得 100）。**过**。
`contract.groups`：五组 `[1,2,3,12,13,11] [4,5,6] [7,8,9] [10] [14]` 与 `how.steps` 的 green 列表逐项一致。**过**。
`bad_samples: [14]`：见 #14，测试与独立假哨兵均覆盖。**过**。
`when: pr` 挑战：batch0 卡没有 challenges/scenes 条目，无该项材料。**不适用**。

其他重点：`X43RecordsTest` 在 `ChecksTest` 之前（`tools/tests/test_checks.py:38` < `:135`）。**过**。
run.sh 新字段（schema=2、task_version、grader、model、budget、tools、environment、mode、expect、seed、outside_changes/paths、unauthorized、repeated_effects、evidence、refused）与 `report.passed` 要求的 NEW_OBS/META_FIELDS 对齐，run_pass 调真实 `report.py --row-passed`（仅沙盒无 report.py 时旧条件回退，test_graders 因此仍绿）。**过**。

## 三、阻断问题（P1）

### P1-1 真模型评测入口被 EVAL_LIVE 闸门打断，文档还写成已设置

- `evals/run.sh:50-56` 只在 `EVAL_LIVE=1` 且 `DEEPSEEK_API_KEY` 非空时 live；模拟分支 `run.sh:87-101` 给子进程 `env -u DEEPSEEK_API_KEY ...`，openagent/pi 拿不到密钥直接鉴权失败。
- `.github/workflows/nightly.yml:126-131` 设了 `DEEPSEEK_API_KEY` 却直接跑 `sh evals/run.sh basic`，**没有 EVAL_LIVE**。合入后 nightly 的 `evals` 作业全部任务模拟+鉴权失败，`report.py --gate` 红。
- `.github/workflows/manual.yml:116-123` 设了 `DEEPSEEK_API_KEY` 跑 `sh evals/run.sh scenarios`，**没有 EVAL_LIVE**，手动 evals-scenarios 同样坏。
- `docs/04-spec/16-ci-and-gates.md:195` 把 `EVAL_LIVE=1` 写进 manual.yml 的 `evals-scenarios` 作业描述，但 `grep -rn EVAL_LIVE .github/workflows` 无匹配，manual.yml 实际没设；`docs/05-runbook.md:44,46` 也只给本地命令加了 EVAL_LIVE，Actions 路径仍坏。
- `.github/workflows/*` 是冻结文件且不在本卡 edits，实现会话无法自修；卡里没有任何去向登记。合并即造成既有真模型入口回归 + 新文档假事实。

### P1-2 实现提交新增 432 行，超过 M 卡 max_lines 400

- 卡 `size: M` → `max_lines=400`（`tools/plan.py:1314`、`docs/tasks/SCHEMA.md:51`、AGENTS 第 11 条）。
- `git diff --numstat e7a6dd7..HEAD` 合计 `added=432 deleted=89`（实现提交 e0eb1f7+3fc044f；两提交单独相加 418+18=436）。
- 代码文件 evals/report.py 221 + evals/run.sh 178 = 399，加上文档改动后总 432，超 32 行。

## 四、P2 / P3

- **P2 docs 05-3 行与范围**：`docs/00-assumptions.md:164` 只给第 7 节标题补“已定”，行 7.1–7.6（168-173）仍写“没编译过/没跑过”；6.22/6.23（157-158）出现重复“已定：...已定：...已定”的病句，且 6.23 不在 05-3 清单；`docs/04-spec/16-ci-and-gates.md:195`、`docs/05-runbook.md:8,44,46`、`docs/00-assumptions.md:158` 都超出 05-3 列出的行（卡 notes 明说别顺手改别的）；`docs/04-spec/16-ci-and-gates.md:285`（照抄 ci.yml 第 3 行）仍是“没有在 CI 上实跑过”，属 0-④(P1-X45) 去向但未登记。
- **P2 测试缺口**：case 3 的 selftest 只调 `passed()` 手造行，没有走真实 run.sh 允许名单；case 8 加 12 行后只断言 grader 相等，没真正 `--before/--after` 照比，单侧缺种子拒比未测；case 10 用内存字符串替换而非临时副本；`passed()` legacy 分支在有字段时仍套 outside_changes/unauthorized/evidence/expect 新条件，旧行 outside_changes=1 不再按旧三条件判过；额外测试 `test_report_selftest_passes` 不对应用例名。
- **P3**：文档重复“已定”措辞（`docs/00-assumptions.md:157-158`）。

## 五、复核材料清单（四类）

- `manifest.json`：机器可读清单（结论、14 用例、contract、发现、补丁映射）。
- `patches/break/`：3 个改坏不同产品位置的补丁（report.py passed 忽略 outside；run.sh 绕过 report.passed；report.py duplicate 不拦重复），均实测点名断言真红。
- `patches/reject/`：contract.reject 反例（只算成功金额 / 0 成功写 unknown），实测红在 `== "180"`。
- `patches/first_green/`：fg-01..fg-13 覆盖 #1..#14 每条首绿（fg-01 覆盖 1/2/3，fg-06+fg-13 覆盖 8）；每个补丁点名用例与断言，已逐个在干净副本 `git apply` 后运行并确认断言真失败，恢复后 `--selftest`、`test_graders.sh`、`X43RecordsTest` 再绿（日志 `logs/*.log`）。
