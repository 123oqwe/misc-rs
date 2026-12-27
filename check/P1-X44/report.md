# P1-X44 独立复核报告

复核对象：`c80008721c77889fc91a5f2b689adcd9a3bb0206`（`git rev-parse HEAD` 一字不差，父提交 `336d95f`）。
工作树：`~/oa-lanes/L1-check`，复核前后 `git status --porcelain` 为空。

结论：**不过（FAIL）**。基线 `green_cmd` 全绿，75 对改名与 29 个用例名对得上，但存在两个必杀变异存活、一处实现 bug，以及测试提交 `336d95f` 改弱了 `running_file_is_exclusive` 的断言。

## 一、提交与范围

| 提交 | 类型 | 改动 | 结论 |
|---|---|---|---|
| `ce5795a` | test | `tools/tests/test_checks.py` +919 | 只增测试，原有 27 个测试未动 |
| `2411c74` | test | `tools/tests/test_checks.py` +4 | 只补既有新测试的夹具/断言，均在新增块内 |
| `abd0b8a` | rename | 75 个文件纯改名 | 与卡 `how.rename_pairs` 75 对完全一致，全部 `R100`、`0 0` 增删、blob/mode 相同，无夹带；三份 `_p15-{scope,scenes,challenges}.json` 保留未改名 |
| `336d95f` | test | `tools/tests/test_checks.py` +44/-42 | 只改新加的 `P15PlanChecks` 夹具；其中 `test_running_file_is_exclusive` 的 r2 断言被改写（见三） |
| `c800087` | impl | `docs/00-direction.md`、`docs/tasks/SCHEMA.md`、`tools/check_challenges.py`、`tools/plan.py` | 均在卡允许范围内；未碰 `tools/tests/test_checks.py` |

改名逐对核对命令与结果（`git diff -M --numstat 2411c74..abd0b8a`）：75 行全部 `0\t0\t`，`--name-status` 75 个 `R100`，旧/新路径与 `docs/proposals/p15/batch0-cards.json` 中 `P1-X44.how.rename_pairs` 集合完全相等（extra=∅, missing=∅），每对两端 blob SHA 与 mode（`100644`）一致，旧路径在 `abd0b8a` 不存在、新路径在 `2411c74` 不存在。**PASS**。

## 二、绿命令实测

| 命令 | 结果 |
|---|---|
| `python3 -I tools/tests/test_checks.py` | `Ran 56 tests in 101.664s` / `OK` |
| `bash tools/selftest.sh` | `RC=0`，末行 `全部通过` |
| `python3 -I tools/plan.py check` | `RC=0`，`通过：750 张卡` |
| `python3 -I tools/plan.py check --scope` | `RC=0`，`通过：750 张卡` |
| `python3 -I tools/plan.py write --check` | `RC=0` |
| `python3 -I tools/check_challenges.py --selftest` | `selftest: 12 bad samples caught`，`RC=0` |
| `python3 -I tools/plan.py renames --base 2411c74 --head abd0b8a` | `ok renames`，`RC=0` |

29 个新测试名与卡 `cases` 逐项核对：`cases` 29，测试方法 29，missing=[]，extra=[]。**PASS**。

测试只增/锁住：`git diff ce5795a^ HEAD --numstat -- tools/tests/test_checks.py` 为 `925 0`，`origin/main..HEAD` 亦为 `925 0`；原有 27 个测试函数未改。**PASS（但见三的断言改写）**。

## 三、失败项

### 1. contract.reject 必杀变异存活（漏项）

补丁：`check/P1-X44/patches/break-01-slice-before-conflict.patch`
位置：`tools/plan.py:next_ready`，把 `ready[:slots]` 截取移到与 running 卡冲突过滤之前（先截八张再去冲突，导致空道/闲置）。
预期应失败：`P15PlanChecks.test_running_file_is_exclusive`（`P15-B01` 不出现、后卡补位）或等价的 >8 就绪卡补位断言；实际该用例 `OK`，且 `P15PlanChecks` 29/29 `OK`（`logs/break-01-target.log`、`logs/break-01-p15.log`）。
原因：`test_running_file_is_exclusive` 只有 3 张卡、`--lanes 8`，从不触发截断，因此“先截八张再滤冲突”与正确实现输出相同。**FAIL**。

### 2. 忽略改名源端的变异存活（违反 contract.verify）

补丁：`check/P1-X44/patches/break-02-ignore-rename-source-end.patch`
位置：`tools/plan.py:_files_of`，把 `out |= set(pair)` 改成只加 `pair[1]`（丢掉改名旧端/源端）。
预期应失败：`P15PlanChecks.test_running_file_is_exclusive` 的 `renames` 分支 `assertNotIn("P15-B01", lines)`；实际该用例 `OK`，`P15PlanChecks` 29/29 `OK`（`logs/break-02-target.log`、`logs/break-02-p15.log`）。
原因：夹具里 `P15-B01` 改的是目标端 `crates/x/new.rs`，不是源端 `crates/x/old.rs`；源端冲突没有任何断言。卡 `contract.verify` 明写“变异为忽略改名源端必须红”，实测不红。**FAIL**。

### 3. 实现 bug：只滤与 running 的冲突，不滤同批就绪卡彼此冲突

`tools/plan.py:next_ready` 只检查 `any(... _conflict(c, cards[j]) for j in running)`，对同一 `selected` 内的卡不做 `_conflict` 过滤。复现（`logs/repro-pairwise-conflict.log`）：两张卡同改 `crates/x/src/a.rs`，第三张改 `crates/y/src/c.rs`，`next --lanes 2` 输出 `P15-A01\nP15-B01\n`，两张冲突卡同时被列出、第三张未补位。这违反卡 `contract.accept` “只列已解锁且不冲突的任务”。
原首测 `ce5795a` 的 r2 断言是 `assertFalse("P15-A01" in ready and "P15-B01" in ready, ready)`；测试提交 `336d95f` 把它改成只测 `--running P15-A01,P15-C01` 下 `P15-B01` 不出现，从而掩盖了该 bug。**FAIL**。

### 4. 测试期望被测试提交改弱

`336d95f` 在 rename 之后、impl 之前改写了已加入的新测试断言（不是 `c800087` 改的）：
- `test_running_file_is_exclusive` r2：删除“两张同文件未领卡不能同时被列出”的断言（见上，导致实现 bug 漏网）。
- `test_two_gates_in_one_batch`：删掉夹具 `P15-D22`，并把 `P15-X22` 的直接依赖断言改为 `closure(deps, "P15-D40")`（该条按“等”的传递语义可接受）。
- `test_case_needs_a_later_card`：新增 `crates/a/Cargo.toml` 与 `by["P15-A04"]["tests"].append(...)`，属于修夹具。
整体对 `origin/main` 仍是纯增（925+/0-），但 r2 的改写让测试不再锁住卡要求的冲突语义。**FAIL（记录为测试期望被削弱）**。

## 四、可被测试杀死的破坏补丁（对照）

| 补丁 | 位置 | 目标用例与断言 | 结果 |
|---|---|---|---|
| `patches/break-03-phase-order.patch` | `p15_basic_errors` 关掉旧相位先后检查 | `test_phase_order_is_explicit:757` `assertEqual(r.returncode, 1)`，实测 `0 != 1` | KILLED；还原后 `OK`（`logs/break-03-*.log`） |
| `patches/break-04-wait-why.patch` | `p15_custom_errors` 关掉“等要说出为什么” | `test_every_wait_says_why:1051` `assertEqual(r.returncode, 1)`，实测 `0 != 1` | KILLED；还原后 `OK`（`logs/break-04-*.log`） |
| `patches/break-05-fix-card-waits-skeleton.patch` | `p15_deps` 取消失修复卡对骨架的豁免 | `test_fix_cards_do_not_wait_for_a_skeleton:1224` `assertEqual(r.returncode, 0)`，实测 `1 != 0`，报 `dependency cycle: P15-G05 -> P15-B01 -> P15-G05` | KILLED；还原后 `OK`（`logs/break-05-*.log`） |
| `patches/break-06-overlap-no-conflict-filter.patch` | `next_ready` 去掉 running 冲突过滤（同文件重叠） | `test_running_file_is_exclusive:834` `assertNotIn("P15-B01", lines)`，实测 `AssertionError: 'P15-B01' unexpectedly found in ['P15-B01', 'P15-C01']` | KILLED；还原后 `OK`（`logs/break-06-*.log`） |

## 五、逐项结论

| 检查项 | 结论 |
|---|---|
| 提交顺序/类型与只改允许文件 | PASS |
| 75 对纯改名（0 行增删、两端 blob/mode 一致、无夹带） | PASS |
| 测试只增/不碰旧断言（对原 main） | PASS |
| 29 个新测试与卡 cases 一一对应 | PASS |
| 基线 `check`/`check --scope`/`write --check`/`check_challenges --selftest`/`renames` | PASS |
| 实现未篡改测试期望（`c800087` 不碰测试） | PASS；但 `336d95f` 改弱 r2 断言（见三.4） |
| contract.reject 必杀补丁 | **FAIL（存活）** |
| contract.verify 忽略改名源端必杀补丁 | **FAIL（存活）** |
| 实现无 bug | **FAIL（就绪卡彼此冲突未过滤）** |

## 复现命令

```sh
cd ~/oa-lanes/L1-check
# 存活变异 1（contract.reject）
git apply check/P1-X44/patches/break-01-slice-before-conflict.patch
python3 -I tools/tests/test_checks.py P15PlanChecks.test_running_file_is_exclusive
git checkout -- tools/plan.py
# 存活变异 2（忽略改名源端）
git apply check/P1-X44/patches/break-02-ignore-rename-source-end.patch
python3 -I tools/tests/test_checks.py P15PlanChecks.test_running_file_is_exclusive
git checkout -- tools/plan.py
# 实现 bug（同文件两张就绪卡同时列出）
python3 -I - <<'PY'
import sys, tempfile
sys.path.insert(0, 'tools/tests')
import test_checks as T
with tempfile.TemporaryDirectory() as tmp:
    a = T.mkcard("P15-A01", stage="1", edits=["crates/x/src/a.rs"])
    b = T.mkcard("P15-B01", stage="1", edits=["crates/x/src/a.rs"])
    c = T.mkcard("P15-C01", stage="1", edits=["crates/y/src/c.rs"])
    root = T.base_root(tmp, {"p15-1-x.json": [a, b, c]})
    r = T.run_plan(root, "next", "--lanes", "2")
    print(r.returncode, repr(r.stdout))
PY
```
