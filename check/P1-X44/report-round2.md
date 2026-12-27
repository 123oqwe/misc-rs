# P1-X44 独立复核报告（第二轮）

复核对象：`4f5cebac6950f23a67f70aa0064b0630896f07a6`（`git rev-parse HEAD` 一字不差）。
父链：`336d95f` → `f84442f`（只改 `tools/tests/test_checks.py`）→ `4f5ceba`（只改实现允许文件）。
工作树：`~/oa-lanes/L1-check`，复核前后 `git status --porcelain` 为空（写入 check/ 前）。

结论：**FAIL**。旧报告的两处必杀变异现已被新增断言杀死，但 `4f5ceba` 的 `next_ready` 同批冲突过滤引入基线回归：`P15PlanChecks` 29 条中 1 条失败（`test_stopped_cards_never_ready`）。

## 一、提交范围

`git show --name-status` 实测：
- `4f5ceba`（父 `f84442f`）：`docs/00-direction.md`、`docs/tasks/SCHEMA.md`、`tools/check_challenges.py`、`tools/plan.py`，只在实现允许范围内，未碰测试文件。
- `f84442f`（父 `336d95f`）：只有 `tools/tests/test_checks.py`（`M`，+9/-5）。

## 二、旧报告两处必杀变异复验

| 补丁 | 位置 | 目标用例 | 实际失败 | 还原后 |
|---|---|---|---|---|
| `patches/r2-break-01-slice-before-conflict.patch` | `tools/plan.py:next_ready` 把 `ready[:slots]` 截取移到冲突过滤之前（保留同批两两冲突过滤），等价旧报告 break-01 | `P15PlanChecks.test_running_file_is_exclusive` | `test_checks.py:839: self.assertIn("P15-C01", ready)` → `AssertionError: 'P15-C01' not found in ['P15-A01']`（新增 `--lanes 2` 断言） | `Ran 1 test ... OK`（`logs/r2-break-01-restore.log`） |
| `patches/break-02-ignore-rename-source-end.patch`（原补丁在 4f5ceba 上仍干净可用） | `tools/plan.py:_files_of` 只保留改名 `pair[1]` | `P15PlanChecks.test_running_file_is_exclusive` | `test_checks.py:835: self.assertNotIn("P15-B01", lines)` → `AssertionError: 'P15-B01' unexpectedly found in ['P15-B01', 'P15-C01']`（`rename_source` 分支） | `Ran 1 test ... OK`（`logs/r2-break-02-restore.log`） |

旧 break-01 补丁按 `c800087` 生成，在 `4f5ceba` 上上下文不匹配；已重生成最小等价补丁（只改 `for i in ready[:slots]` 截断顺序），语义仍是“先截 lanes 再滤冲突”。

## 三、必跑命令实测

| 命令 | 结果 |
|---|---|
| `python3 -I tools/plan.py check --scope` | `RC=0`，`通过：750 张卡`，`没人管 0 个` |
| `python3 -I tools/plan.py write --check` | `RC=0` |
| `python3 -I tools/check_challenges.py --selftest` | `selftest: 12 bad samples caught`，`RC=0` |
| `python3 -I tools/tests/test_checks.py P15PlanChecks` | **失败**：`Ran 29 tests in 133.428s` / `FAILED (failures=1)` |
| `python3 -I tools/plan.py renames --base 2411c74 --head abd0b8a` | `ok renames`，`RC=0` |

## 四、残余失败项

`P15PlanChecks.test_stopped_cards_never_ready`（`logs/r2-baseline-p15.log`）：

```
FAIL: test_stopped_cards_never_ready (__main__.P15PlanChecks.test_stopped_cards_never_ready)
Traceback (most recent call last):
  File ".../tools/tests/test_checks.py", line 1432, in test_stopped_cards_never_ready
    self.assertIn("P15-D27", selected)
AssertionError: 'P15-D27' not found in ['P1-X55', 'P15-E01']
```

根因（实测）：该夹具里 ready 卡为 `['P15-E01', 'P15-D27', 'P1-X55']`；`P1-X55` 与 `P15-D27` 都改 `tools/tests/test_checks.py`，`_conflict == True`。`next_ready` 排序后 `behind`：P1-X55=1353、P15-D27=1350、P15-E01=1351；新实现先选 `P1-X55`，随后两两冲突过滤跳过 `P15-D27`，返回 `['P1-X55', 'P15-E01']`，不再包含 `P15-D27`。旧实现 `c800087` 没有同批冲突过滤，因此该用例上一轮绿；本轮 `4f5ceba` 的修复使基线 29 条不再全绿。

注：复核时工作树内不能留 `check/P1-X44/`（`plan.py check` 会报“没人管：check/...”，`test_stopped_cards_never_ready` 的 `self.assertFalse(P.errors)` 也会因此失败）。以上基线失败在干净工作树（无 `check/`）下复现两次，非环境噪声。

## 五、结论与证据路径

- 结论：**FAIL**。残余失败：`test_stopped_cards_never_ready` 的 `assertIn("P15-D27", selected)`。
- 材料：`check/P1-X44/report-round2.md`、`manifest-round2.json`、`patches/r2-break-01-slice-before-conflict.patch`、`logs/r2-*.log`。
