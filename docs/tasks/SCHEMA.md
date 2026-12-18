# 任务卡格式（`docs/tasks/*.json`）

手写的只有两样：`docs/tasks/*.json`（任务卡）和 `docs/tasks/frozen.json`（冻结清单）。
`docs/06-topology.md` 里的表、发给执行模型的任务卡正文，由 `tools/plan.py` 生成，不手改。

## 1 文件形状

```json
{ "area": "kernel", "tasks": [ { 一张卡 }, { 一张卡 } ] }
```

## 2 一张卡的字段

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `id` | 字符串 | 是 | 形如 `P1-K05`：`P` + phase（0–3）+ `-` + 领域字母 + 两位序号。领域：K 内核、R 运行时、S 默认实现、C 命令行、X 跨包的集成和门、G 骨架和基建 |
| `title` | 字符串 | 是 | 一句话，说清做什么 |
| `phase` | 0–3 | 是 | 属于哪个 phase |
| `tier` | `cheap` / `strong` | 是 | 谁来做。`strong` = 强模型（骨架、驱动、改测试、被升级上来的卡） |
| `size` | `S` / `M` / `L` | 是 | 实现提交的规模：S ≤ 200 行、M ≤ 400 行、L ≤ 600 行 |
| `owns` | 路径数组 | 是（可空） | 这张卡能改的源码文件，全仓库只有它能改。文件必须已经存在（桩），或者匹配同一个 phase 某张骨架卡的 `creates`。骨架卡（G）和集成卡（X）的 `owns` 为空 |
| `creates` | glob 数组 | 只有骨架卡写 | 骨架卡（领域 G）这一个 PR 新建的全部文件。仓库里现有的每个文件必须恰好匹配一张骨架卡的 `creates`（这样每个文件都知道是哪个 PR 建的）。“现有的每个文件”含 `.github/`、`.cursor/` 这类以 `.` 开头的目录里的；不算 `.git`（目录或文件）、`target/`、`__pycache__/` 下的和 `.DS_Store`；列在任何一张卡 `tests` 里的文件除外。文件建好之后归谁：要么进某张任务卡的 `owns`，要么进冻结清单。`plan.py slice <id>` 按它从交付目录拷出这张骨架卡的文件（`docs/05-runbook.md` 8.1） |
| `tests` | 路径数组 | 是（可空） | 这张卡新建的测试文件（`crates/<包>/tests/<名字>.rs`）。按完整路径全仓库唯一。集成卡（X）新建的测试数据和工作流文件也列在这里（`P1-X11` 的 `evals/` 下的题目和 `evals/run.sh`，`P1-X12` 的 `.github/workflows/nightly.yml`）：集成卡只有一次提交，改动的文件必须都在它的 `tests` 里 |
| `fixtures` | 路径数组 | 否 | 用到的只读测试数据（`crates/<包>/tests/data/` 或 `crates/<包>/tests/fixtures/` 下，冻结，任务卡不许改） |
| `read` | 数组，最多 5 项 | 是 | 要读的 spec 小节，形如 `docs/04-spec/02-kernel-rules.md#t5`（`#` 后面是标题里的锚点）。不写 `#` 表示整个文件，少用 |
| `needs_real` | 路径数组 | 是（可空） | 这张卡的测试要用到**真实现**（不是桩）的源码文件。先后顺序由它算出来 |
| `after` | id 数组 | 否 | 同一领域里写明的先后（少用） |
| `cases` | 数组或对象 | 是 | 测试用例。数组：`{name, given, when, then}`，期望值写死。对象：`{"vectors": "数据路径", "runner": "tests/common 里的函数名"}`，表示用例来自冻结的向量文件。一个用例一个测试函数：`name` 是 `[a-z][a-z0-9_]*` 的（Phase 1 的任务卡都是），测试函数就叫这个名字，`docs/04-spec/13-invariants.md` 的总表按这个名字点测试；`name` 是中文的（Phase 2 的卡），执行模型起一个 `snake_case` 的函数名，并在函数上面一行写注释 `// 用例：<name>`。三种例外不对应测试函数：骨架卡（G）的用例是这个 PR 的检查项；`P1-K14` 的用例是随机模拟里的检查名，函数名照 `docs/04-spec/02-kernel-rules.md#sim`；集成卡（X）在 `notes` 里写明“测试函数一个”并给出函数名的（验收 A1–A7 那几张），用例是这个函数里依次的检查点，每个检查点的断言消息以用例名开头。一个用例要沿用别的用例的内容时点名写（“同用例 `<name>` 的 given”），不写“见上一条”这类省写：`tools/check_elision.py` 会查任务卡 |
| `red_cmd` | 字符串 | 是 | 第一次提交后必须失败的命令（能编过、断言失败） |
| `green_cmd` | 字符串 | 是 | 第二次提交后必须通过的命令 |
| `max_lines` | 整数 | 否 | 实现提交新增行数上限。不写就按 `size`：S 200、M 400、L 600 |
| `trunk` | 布尔 | 否 | 默认 `false`。`true` = 主干卡：由强模型做、不查两次提交（例如改冻结文件的修复卡） |
| `network` | 布尔 | 否 | 测试要不要联网，默认 `false` |
| `reqs` | 字符串数组 | 否 | 这张卡交付的需求或不变量编号，例如 `["R1-5", "I3"]`。`plan.py card` 出卡时写在卡的开头（`交付：` 那一行）。哪些需求有卡认领由终审核对，脚本不查 |
| `notes` | 字符串 | 否 | 容易踩的坑 |

不手写的两样：
- `depends_on`：由 `plan.py` 算。= `needs_real` 里每个文件归属的卡 ∪ `after` ∪（非骨架卡）本 phase 的全部骨架卡 ∪（phase 1 的卡）phase 0 的全部卡 ∪（phase N 的骨架卡）phase N-1 的全部卡。同一个 phase 的几张骨架卡之间的先后用 `after` 写明。phase 2 以后只要有卡，就必须有骨架卡。一张卡不许依赖更晚 phase 的卡。
- `contract`（签名和规则原文）：由 `plan.py card <id>` 在出卡时现抄 —— 把 `read` 指向的 spec 小节和 `owns` 文件当前的桩内容原样放进卡里。所以卡和 spec、代码不会各说各的。

## 3 冻结清单（`docs/tasks/frozen.json`）

```json
{ "frozen": [ { "glob": "crates/*/src/lib.rs", "by": "P0-G02" } ] }
```

- 冻结 = Phase 0 建好之后，普通任务卡不许改。要改只能由强模型另开一个主干 PR。
- 每条写明是哪张骨架卡建的（`by`）。这样仓库里每个文件都能对到一张卡：要么在某张卡的 `owns` 或 `tests` 里，要么匹配一条冻结 glob。

## 4 两次提交

| 提交 | 只许动 | 之后必须 |
|---|---|---|
| 第一次（红） | 本卡 `tests` 里的文件 | `cargo test --no-run` 能编过，`red_cmd` 失败 |
| 第二次（绿） | 本卡 `owns` 里的文件 | `green_cmd` 通过，fmt 和 clippy 干净，新增行数不超过 `max_lines` |
| 之后的修复提交 | 本卡 `owns` 里的文件 | `green_cmd` 通过，fmt 和 clippy 干净。便宜模型不许再改测试；要改测试就升级给强模型 |

例外：骨架卡（G）不查两次提交，也不查文件归属（它是串行的主干 PR；`creates` 记的是“文件在哪个 PR 里得到最终内容”）。集成卡（X）只有测试、没有实现，一次提交，只查改动的文件都在它的 `tests` 里。`trunk: true` 的卡不查两次提交。

分支名 `task/<id>`；合并用 squash，标题以 `[<id>]` 开头。任务做没做完，从 `origin/main` 的提交标题里读，不存进仓库文件。
