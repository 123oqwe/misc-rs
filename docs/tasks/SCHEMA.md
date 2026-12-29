# 任务卡格式（`docs/tasks/*.json`）

手写的只有两样：`docs/tasks/*.json`（任务卡）和 `docs/tasks/frozen.json`（冻结清单）。
`docs/06-topology.md` 里的表、发给执行模型的任务卡正文，由 `tools/plan.py` 生成，不手改。

## 1 文件形状

```json
{ "area": "kernel", "tasks": [ { 一张卡 }, { 一张卡 } ] }
```

1.5 的卡按批和领域放在 `docs/tasks/p15-<批>-<领域>.json`（例如 `p15-2a-tools.json`）；`_p15-scope.json`、`_p15-scenes.json`、`_p15-challenges.json` 是登记表，不是卡文件。

## 2 一张卡的字段

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `id` | 字符串 | 是 | Phase 0–3 沿用 `P1-K05` 这类编号；1.5 用 `P15-<字母><两位序号>`，字母取领域表（A B C D E F G K L M N P R S T V W X）。1.5 的批次从 `stage` 读，批次顺序是 0、1、2A、2B、3、4、5；整体阶段顺序是 0、1、15、2、3（1.5 的卡归阶段 15） |
| `title` | 字符串 | 是 | 一句话，说清做什么 |
| `phase` | 0–3 | 旧卡是 | 旧格式的所属 phase；1.5 的卡不写 `phase`，用 `stage` |
| `stage` | `0` `1` `2A` `2B` `3` `4` `5` | 1.5 是 | 批次。先由本批骨架卡建接口，再看门卡 |
| `kind` | 字符串 | 否 | 不写是普通卡；另有 `tests`、`outer`、`gate`、`docs`、`fix` |
| `what` | 字符串 | 1.5 是 | 这张卡做出来的东西一句话 |
| `how` | 对象 | 1.5 是 | 施工单：`say`、`use`、`change`、`write`、`steps`、`red`、`job`；1.5 的每条用例正好归一步，标了 `expect: "pass"` 的保护用例可以不归入步骤。P1-X44 的施工单还带 `rename_pairs`：75 对 `[旧路径, 新路径]`，由 `plan.py renames` 核每对是纯改名（内容、模式不变）；老测试里的帮手，返回的东西里有写死的值的，没在卡的 `how.change` 点名就不许改函数体，只许给结构体加新字段、在 `match` 最后加新分支；点了名、里面没有断言和 `panic!`、且没有 `#[test]` 标记的可以改，写在 `let` 里的数字和文字照旧不许动。许：给 `P { a: 1 }` 加 `b: 2`。不许：没点名就把 `P { a: 1 }` 改成 `P { a: 2 }`，或者先存变量再改。 |
| `edits` | 路径数组 | 1.5 是 | 要改的已有文件；同一文件两张卡可以都写，不同时领 |
| `os` | 字符串数组 | 否 | 哪些逻辑系统上跑（`linux` `macos` `windows`）；不写按 Linux，Rust 测试另跑 Windows（校验器按 `linux`、`windows` 两个默认逻辑系统核用例的 os 覆盖）；不写 runner 标签或机器名 |
| `fixtures` | 路径数组 | 否 | 用到的只读测试数据；新样本写到仓库根的 `tests/data/` |
| `benign` | 字符串数组 | 否 | 不许误伤的用例名单；`kind: benign` 的用例必须列在里面，名单可以多写 |
| `evidence` | 字符串数组 | 否 | 合并前要附的证据；未跑写真话如 `not run` |
| `notes` | 字符串 | 否 | 容易踩的坑 |
| `covers` | 字符串数组 | 1.5 是（可空） | 对应的范围条目 |
| `scenes` | 字符串数组 | 否 | 对应的场景编号 |
| `optional` | 布尔 | 否 | 可做可不做；不挡本批的门，也不挡编候选包的卡 |
| `by` | 字符串数组 | 否 | 外环卡用：哪些卡合完以后它的检查必须绿；别的卡写着等这张外环卡时连这些卡一起等 |
| `because` | 对象 | 否 | 同一版里等一张卡的缘由，值为文字；说得出哪条用例或施工单 `use` 的不用写 |
| `locks` | 字符串数组 | 否 | 不能并行的互斥锁 |
| `runs` | 字符串数组 | 否 | 试验卡要手动跑的目标，形如 `<脚本>@<系统>[+<开关>]` |
| `freezes` | 布尔 | 否 | 编候选包的那张写 `true`：同批除门卡和可选卡外都要排在它前面 |
| `replaces` | 数组 | 否 | 要换断言或删掉的老测试：`{"test": "<文件>::<测试名>", "by": "<接替用例>"}`；删的写 `"gone": true`，换了仍该绿写 `"expect": "pass"` |
| `done` | 不写 | — | 仅由受信历史的合并记录派生，不接受卡自填；卡上写了 `plan.py check` 报错 |
| `title` / `tier` / `size` | — | 是 | 旧卡 `tier` 用 `cheap` / `strong`，1.5 卡 `tier` 用 `light` / `normal` / `strong`；`size` 都认 `S` / `M` / `L`，实现行数上限 S 200、M 400、L 600 |
| `owns` | 路径数组 | 是（可空） | 这张卡能改的源码文件，全仓库只有它能改。文件必须已经存在（桩），或者匹配同一个 phase 某张骨架卡的 `creates`。骨架卡（G）和集成卡（X）的 `owns` 为空 |
| `creates` | glob 数组 | 只有骨架卡写 | 骨架卡（领域 G）这一个 PR 新建的全部文件。仓库里现有的每个文件必须恰好匹配一张骨架卡的 `creates`（这样每个文件都知道是哪个 PR 建的）。“现有的每个文件”含 `.github/`、`.cursor/` 这类以 `.` 开头的目录里的；不算 `.git`（目录或文件）、`target/`、`__pycache__/`、`.pi/`、`.claude/` 下的和 `.DS_Store`；列在任何一张卡 `tests` 里的文件除外。文件建好之后归谁：要么进某张任务卡的 `owns`，要么进冻结清单 |
| `tests` | 路径数组 | 是（可空） | 本卡测试提交要改或新建的测试文件（`crates/<包>/tests/<名字>.rs`）。按完整路径全仓库唯一；1.5 里可以列仓库已有的测试文件（作用例追加）。集成卡（X）新建的测试数据和工作流文件也列在这里 |
| `read` | 数组，最多 5 项 | 是 | 要读的 spec 小节（旧卡写路径和锚点；1.5 写 `area-节号` 锚点） |
| `needs_real` | 路径数组 | 旧卡是（可空） | 这张卡的测试要用到**真实现**（不是桩）的源码文件。先后顺序由它算出来 |
| `after` | id 数组 | 旧卡否；1.5 是（可空数组） | 写明的先后；同批可以写，跨批只许等已经排在它前面的批次 |
| `cases` | 数组或对象 | 是 | 测试用例。旧卡可以是对象 `{"vectors": "数据路径", "runner": "tests/common 里的函数名"}`；1.5 的卡必须是数组：`{name, kind, rule, given, when, then, expect, os, run, where}`，期望值写死；`expect: "pass"` 只给首轮就该绿的保护用例。用例可以带 `where`：`test:`、`self:`、`run:`、`gate:`、`batch:`；没有测试文件的卡必须写（写了 `run` 的除外） |
| `red_cmd` | 字符串 | 是 | 第一次提交后必须失败的命令（能编过、断言失败） |
| `green_cmd` | 字符串 | 是 | 第二次提交后必须通过的命令 |
| `max_lines` | 整数 | 否 | 实现提交新增行数上限。不写就按 `size`：S 200、M 400、L 600 |
| `network` | 布尔 | 否 | 测试要不要联网，默认 `false` |
| `reqs` | 字符串数组 | 否 | 这张卡交付的需求或不变量编号 |
| `contract` | 对象 | 1.5 是 | 行为契约：`accept`、`reject`、`groups`、`bad_samples`，门卡还可带 `carry`，外环卡可带 `verify` |
| `speed` | 数组 | 否 | 较快的版本要补的判据、步骤和证据 |

`trunk` 已去掉。主干卡或旧格式卡按旧编号的既有规则处理；1.5 的卡写 `trunk` 或认不得的字段，`plan.py check` 点名报错。

不手写的两样：
- `depends_on`：由 `plan.py` 算。旧卡沿用原来的 phase 规则；1.5 按批推：普通卡等本批全部骨架卡；骨架按 `after` 写的前一批骨架等，并按批次表等前几版的门卡（2A 等批 1 门、3 等 2A 和 2B 门、4 等批 3 门、5 等批 4 门；2B 骨架只按 `after` 等 2A 骨架）；门卡等这一批其余全部的卡（`optional: true` 的除外），`fix` 只等自己 `after` 里写的。写着等外环卡的，等它的检查绿了，连 `by` 一起等；外环卡等另一张外环卡时只等那张自己（`P15-X01`、`P15-X07` 的例外）。批 1 的骨架依赖第 0 批最后一张和四张试验卡。同一版里等一张卡要说得出为什么。
- `contract`（签名和规则原文）：旧卡由 `plan.py card <id>` 在出卡时现抄；1.5 的卡片必须手写 `contract`，`plan.py card` 原样渲染它（不会自动生成或补齐）。

## 2.4 分块和外环登记（`docs/tasks/blocks.json`）

`docs/tasks/blocks.json` 不写任务卡，是分块、施工片和外环检查的登记。

| 字段 | 类型 | 含义 |
|---|---|---|
| `blocks` | 数组 | 每块 `{id, name, line, floor, does, gives, takes, cards}`；`floor` 为底、中、上三层 |
| `pieces` | 数组 | 每片的 `{id, block, stage, cards, needs}`；同一批里下层片不直接等上层片 |
| `no_block` | 字符串数组 | 本来不归块的卡：骨架、场景、题集，以及一期卡不查 |
| `outer` | 数组 | 外环检查 `{name, level, block, stage, card, real, by, given, when, then, why, late?, on?}`；`level` 是 `scene`/`joint`/`eval`，`card` 是写正文的卡，`by` 是到期前必须合齐的卡，`on` 限制系统或 `nightly`/`hand` |
| `areas` | 对象 | 每个领域能改的源文件路径，用于跨块调用核对 |
| `tables` | 对象 | 每张表归哪个领域写，别家只读不写 |

`outer` 里的 `given`/`when`/`then` 必须和 `card` 同名用例逐字一致；卡里只在 `given` 前多用一段 `〔在哪跑〕` 标在哪跑。`plan.py check` 校验块内卡归属、同批下层不等上层、`by` 不指向未知或可选卡，并保证每条检查的 `by` 不是全在更早的批。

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

例外：骨架卡（G）不查两次提交，也不查文件归属（它是串行的主干 PR；`creates` 记的是“文件在哪个 PR 里得到最终内容”）。集成卡（X）只有测试、没有实现，一次提交，只查改动的文件都在它的 `tests` 里；P1-X44 是批 0 工具卡，按权威卡的 `how.rename_pairs` 另准 75 对纯改名独立提交，并用 `plan.py renames` 核内容与模式不变。`trunk: true` 的旧卡不查两次提交。

分支名 `task/<id>`；合并用 squash，标题以 `[<id>]` 开头。任务做没做完，从 `origin/main` 的提交标题里读；未带卡号的 P1-X25 由受信历史的唯一映射派生。状态不存进仓库文件。
