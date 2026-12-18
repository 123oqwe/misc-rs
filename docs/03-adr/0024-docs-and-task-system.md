# ADR-0024 文档和任务体系（PRD / ADR / spec / tasks / topology）

## 1 状态

- 已定，2026-12-10。
- 生效：Phase 0 起。文档和不等任务卡也能跑的脚本在 P0-1 进仓库，spec 按它 include 的最后一个文件分进 P0-1 到 P0-5；任务卡、冻结清单、`SCHEMA.md`、Phase 3 的步骤级先后表 `docs/tasks/phase3-steps.md`、`plan.py write` 生成的 `docs/06-topology.md` 和要读任务卡的脚本在 P0-5；`docs/04-spec/_generated/` 在 P0-5；发布和安装的文件在 P0-6；`docs/host.md` 在第 16 步（第 16 节切法原则、N68）。之后每个 phase 都按这套维护。

## 2 背景

- 执行者是便宜模型。没有固定格式的任务卡，它会去读整份基线、自己补决定（EX F8）。
- spec 里手抄的类型和签名会和代码各说各的；任务卡里抄的规则也会和 spec 各说各的。
- 之前 owner 批过“规格只要 2 份”（history `answer_02510.md` 第 81 行）；12-10 owner 明确要技术 PRD、ADR、spec、任务和拓扑这几样（N56）。
- v1.1 里 `tasks.json`、`trace.json`、`paths.json`、`plan.py` 全文没有一句定义（carry-forward.md 第三节）。
- 任务状态如果写进仓库文件，每张卡都要改它，成了热点文件（EX F6）。

## 3 决定

1. 文档的位置（第 17 节）：将来的仓库根目录 = `repo/`。文档在 `repo/docs/`，脚本在 `repo/tools/`，参考模型在 `repo/model/`。
2. 文档清单，每个文件一行定义（第 17 节）：

| 文件 | 是什么 | 谁写 | 建于 |
|---|---|---|---|
| `docs/00-direction.md` | 一页：方向和 phase 划分（Phase 0–3 各做什么、做完是什么水平、Phase 4 是 Anchor 且现在不落实、明确不做什么） | 强模型 | P0-1 |
| `docs/00-assumptions.md` | 假设和没核实的事实：每条写是什么、现在按什么做、怎么核实、在哪一步核实 | 强模型 | P0-1 |
| `docs/02-architecture.md` | 架构基线本身；PRD、ADR、spec、任务卡里写“基线第 N 节”的，指的都是它 | 终稿时原样拷入 | P0-1 |
| `docs/03-tech-prd.md` | 技术 PRD：做什么、不做什么、各 phase 的需求和门槛、安全边界 | 强模型 | P0-1 |
| `docs/03-adr/NNNN-名字.md` | 一个决定一份：选了什么、没选什么、为什么 | 强模型 | P0-1 |
| `docs/03-adr/README.md` | ADR 索引：按主题分组，每份一行（编号、题目、状态、一句话决定） | 强模型 | P0-1 |
| `docs/04-spec/` | 约定全文：类型、签名、规则表、报文形状；文件清单和锚点见 SP1 | 强模型 | P0-1 到 P0-5，和它 include 的最后一个文件同一个 PR |
| `docs/04-spec/_generated/` | 转移表（`model/` 生成）、evolve 表、引用图 `usegraph.json`（`tools/usegraph.py` 按骨架生成，Phase 1 起不再更新） | 脚本 | P0-5 |
| `docs/05-runbook.md` | 执行流程：跑道脚本、pi 的用法、两次提交、Bugbot | 强模型 | P0-1 |
| `docs/06-topology.md` | 任务的依赖拓扑和跑道，每次合并后重算；结构见 SP5 | 表由 `plan.py write` 生成 | P0-5 |
| `docs/tasks/*.json` | 任务卡，按领域分文件 | 手写 | P0-5 |
| `docs/tasks/frozen.json` | 冻结清单 | 手写 | P0-5 |
| `docs/tasks/SCHEMA.md` | 任务卡字段全表，以它为准（X24） | 手写 | P0-5 |
| `docs/tasks/phase3-steps.md` | Phase 3 的步骤级先后表（第 16–23 步，SP4），不是任务卡 | 强模型 | P0-5 |
| `install/README.md` | 安装说明：一条命令、参数、私有仓库的装法、已知限制 | 强模型 | P0-6 |
| `docs/host.md` | 宿主接口和运维：升级、恢复、停下；本机 socket 用 `socat` 手动连的例子（第 16 步到 22a 之间手动试宿主靠它） | 第 16 步的卡 | 16 |

3. 决定的来源：基线是唯一的决定来源。写技术 PRD、ADR、spec、任务的人不许自己加决定；基线没写到的，记成 OPEN 交回（基线开头）。撤回、缩水、改了用户定过的，都在基线第 19 节一条一行写明，带理由（总原则 5）。
4. spec 的写法（SP1、X22）：
   - 文件名定死（SP1 的 18 个文件加 `_generated/`）。
   - 标题行末尾写显式锚点，例如 `## T5 闸门回报 {#t5}`；一个文件里锚点不重名。任务卡的 `read` 用这些锚点。
   - Rust 类型和接口签名不手抄：写 `<!-- include: 路径 -->`，由 `tools/spec_include.py` 展开成原文；CI 用 `--check` 保证 spec 里引用冻结文件的代码和源码逐字一致。指向归卡文件（任务卡 `owns` 里的）的那段是骨架时的桩，`--check` 不比：桩给的签名和文件头说明是契约，实现是卡的事，执行模型从卡里看桩（X22）。
   - 执行模型要照着写出的字符串（报错原文、工具说明、提示原文、配置键名、JSON 键名）在 spec 里写原文，不写“类似这样”。
   - 每个小节自成一体：读这一节不用翻别的节就能动手。
5. 全部文档的权威顺序（SP2）：骨架源码里的签名和类型 > 内核的向量和 golden 日志 > 参考模型 `model/kernel_model.py` > spec（`docs/04-spec/`）的文字 > 任务卡 > ADR（已采纳的；编号大的盖编号小的）> 架构总览 `docs/02-architecture.md` > 技术 PRD。
   - 执行模型只读前五样。上面的和下面的不一致，以上面的为准，下面的算文档 bug；执行模型遇到就停下上报，不自己挑一边。
   - 以后改设计：先写新 ADR，同一个 PR 里改 spec、骨架和架构总览。
   - 这个顺序写进 `docs/04-spec/00-readme.md` 和本 ADR（见 ADR-0020）。
6. 不许省略：文档和代码里不许用省略记号或“见上一行”一类的省写代替内容，类型、签名、表格都写全。由 `tools/check_elision.py` 在 CI 里查（X25）。
7. 任务卡（X5、X24）：`depends_on` 由 `plan.py` 从 `needs_real` 和文件归属算出；`contract` 不存进 json，出卡时由 `plan.py card <id>` 把 spec 小节和桩文件原样抄进去。各 phase 写到多细（SP4）：

| phase | 任务卡 |
|---|---|
| 0 | 6 张骨架卡 `P0-G01`–`P0-G06`（`P0-G06` 是发布和安装）；没有要补的文件，PR 用 `plan.py slice` 从交付目录切 |
| 1 | 全部任务卡，文件级，能直接开工 |
| 2 | 任务卡，文件级，标“暂定”；`P2-G01` 建文件之后才能精确到签名 |
| 3 | 不出任务卡，只给步骤级的先后表 `docs/tasks/phase3-steps.md`（第 16–23 步，哪些串行、哪些并行、哪些要 owner 先批钱）；到 `P3-G01` 再出 |

8. 对照：任务卡可选字段 `reqs` 写这张卡交付的需求或不变量编号，例如 `["R1-5", "I3"]`，不生成别的文件。不加“哪些需求没人认领”的机器检查：需求清单没有机器可读的来源，为它造一份是多出来的工程；覆盖情况由终审核对（X5）。`plan.py write` 只生成 `docs/06-topology.md` 里的生成块，只由任务卡和冻结清单算出，不随工作树里有哪些文件而变（SP5）；文件归属由 `plan.py check` 直接查任务卡，文件数的总数只在它的输出里；排工作顺序由 `tools/lane.sh` 和 `plan.py waves`、`plan.py next` 现算，不读生成的文件（X18、X25）。
9. 任务状态从 git 和 GitHub 推出来，不存在仓库文件里（X2）。
10. 每次动约定：改 spec，往 `tests/data/golden/` 加一份旧日志（3.11）。
11. `docs/00-direction.md`、`docs/00-assumptions.md` 列在第 17 节 `docs/` 下，标 `[P0-1]`，内容恢复 v1.1 的条目；另加 `docs/02-architecture.md`（N63）。

## 4 候选

| 方案 | 是什么 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|---|
| A 两份规格 + 一份 decisions.md | owner 第十三问批过的写法：`architecture.md`、`extension-protocol.md`，决定记在 `decisions.md` | 文档少，不会互相重复 | 便宜模型拿到的是整份长文档，自己挑要读的；没有任务卡和归属表，并行做不起来 | owner 12-10 明确要 PRD、ADR、spec、任务和拓扑（N56） |
| B 单个 `docs/tasks.json`，状态写进仓库 | 上一稿的写法 | 一个文件看全部 | 每张卡都改它，成了热点；状态和 git 各说各的 | 第 17 节改成按领域分文件加 `frozen.json`；EX F6 |
| C spec 手抄类型和签名 | 文档里直接贴代码 | 读起来不依赖脚本 | 骨架一改，spec 就过期，任务卡跟着抄错 | X22 |
| D 什么都不做 | 代码就是文档 | 零成本 | 便宜模型没有能照着做的合同；没有需求到测试的对照 | 违反 R0-2 |

**评估过、现在不采用的 7 样工具**（owner 12-10 问过；第 18 节）：

| 工具 | 结论 | 理由 | 什么时候再看 |
|---|---|---|---|
| OpenSpec / Spec Kit | 不用 | 依赖、写入范围已在任务卡里，由 `plan.py check` 校验；再加一套是同一份信息写两遍 | 不计划 |
| Buf + oasdiff | 不用 | 仓库里没有 `.proto`、OpenAPI；契约是 Rust 类型和日志格式，已由编译器、冻结文件、golden、spec 引用检查把关 | 出现非 Rust 客户端时（Phase 3 控制面、Phase 4 各端）：从 Rust 类型导出 schema 再比 |
| Nx / just | 不用 | cargo 就是构建图；受影响的测试是 `cargo test -p <包>`；每条跑道 `CARGO_BUILD_JOBS=2`、各用各的编译目录 | 仓库里出现第二种语言时 |
| Tree-sitter 符号检查 | 不用 | 签名在冻结文件里；入口文件真调用每个构造函数，改签名编不过；`check_paths.py` 不让卡改不归它的文件 | 真出现一次“卡改了没被引用的公开签名、害了后面的卡”：加 `cargo semver-checks`，不手写 AST 脚本 |
| worktree + 无头 CLI + 写前钩子 | worktree 已用；钩子不加 | 执行器是 owner 定的 pi + DeepSeek；写入范围在开 PR 前和 CI 里各查一遍，不绑某个 CLI | 试跑发现模型大量时间花在越界修改上 |
| SQLite 状态库 + flock | 不用 | 状态只在 git：建分支 `task/<id>` 就是认领（已存在会失败），合并的 PR 标题是完成记录；乐观合并，合并后在主干上跑 CI 兜底（ADR-0021） | 不计划 |
| AOCI-CODE | 不用 | 0.1 的 rc 阶段、许可证各处写的不一致；卡里写明要读什么，红线靠门禁不靠模型的记忆；代码量小 | Phase 2 以后卡里出现 grep 不够用的“找全部调用方”需求 |

## 5 理由和证据

1. 从 2 份规格改成这一套，是 owner 的新要求。证据：基线 N56；carry-forward.md 第四节第 6 条（CF6：文档结构变化要写进第 19 节，并给 `tasks.json`、`trace.json`、`paths.json`、`plan.py` 各一句定义）。
2. 文档多了会各说各的，所以签名用 include、状态不进仓库。证据：history `answer_02510.md` 第 81 行（近三十个文档“一行逻辑还没写，内容互相重复，以后会各说各的”）；executor.md F6 和第 3 节（`docs/tasks.json`、`trace.json` 是热点，状态由 `plan.py` 重新生成）。
3. 任务卡只放原文、写死字段。证据：executor.md F8 和第 4 节的卡片模板（“卡片里直接摘抄相关约定的原文，不写‘见第 x 节’”）。
4. 需求到测试要有对照。证据：基线 R0-2、X5（卡上写 `reqs`，覆盖情况由终审核对）。
5. 按领域分任务卡文件、冻结清单单独一份：判断，无实证（基线第 17 节；评审里只有 executor.md F6 指出单个文件是热点）。
6. 三个生成的 JSON（`paths.json`、`topology.json`、`trace.json`）去掉。证据：没有任何脚本读它们，每次改卡却都要重新生成、CI 还要查它们是不是最新（基线 X25、N122）。

## 6 后果

- 好的：每张卡的合同是现抄的，和 spec、代码一致；需求、卡、测试能互相查到；并行的卡不会改同一个状态文件。
- 坏的：文档数量比 owner 当初批的多；`plan.py`、`spec_include.py`、`check_elision.py` 是要维护的脚本；spec 的 include 依赖骨架文件先存在。
- 对后面 phase：Phase 2、3 的任务卡在各自的骨架卡合并之后才能精确；`docs/host.md` 在第 16 步写。
- 改掉的旧决定：owner 第十三问回过 OK 的“规格只要 2 份”（N56 明写）；原来的单个 `docs/tasks.json`（第 17 节）；`check_elision.py`、`spec_include.py`、`usegraph.py` 从 P0-4 挪到 P0-1，`docs/06-topology.md` 从 P0-1 挪到 P0-4，spec 不再全在 P0-1（N68）。上一稿漏列的 `docs/00-direction.md`、`docs/00-assumptions.md` 已恢复（N63）。这一轮又改了（先写原来的说法）：任务卡、冻结清单、`SCHEMA.md`、读卡的脚本和 `plan.py write` 生成的四样原来在 P0-4，现在在 P0-5，理由是任务卡引用的向量数据、生成文件里的文件总数都要等 P0-5 的文件到齐，放在 P0-4 `plan.py write --check` 必然报过期（N115）；Phase 0 原来 5 张骨架卡，现在 6 张（N119）。`plan.py write` 原来生成四样（`docs/paths.json`、`docs/topology.json`、`docs/trace.json` 和 `docs/06-topology.md` 里的生成块）；现在只生成 `06-topology.md` 里的生成块，三个 JSON 去掉，没人认领的需求不再由 `trace.json` 列出，覆盖情况由终审核对（X5、X25、N122），理由见第 5 节第 6 条。文档清单原来没有 `docs/03-adr/README.md`、`docs/tasks/phase3-steps.md`，`docs/host.md` 原来不写手动连宿主的例子；现在补上（第 17 节、N122）。评估过的 7 样工具现在都不采用，各自的理由和“什么时候再看”写在第 4 节的表里（第 18 节）。最终验证之后又改的（N122 末尾）：`spec_include.py --check` 原来对所有 include 逐字比；现在指向归卡文件、下面已有代码块的不比，冻结文件照旧逐字比（X22）。理由：卡把桩换成实现，spec 里那段就对不上，卡又不许改 spec，在本机预演 CI 时试做的 8 张卡里 7 张红。`plan.py write` 的生成块原来有一行文件归属的总数；现在去掉，只在 `plan.py check` 的输出里（SP5）。理由：那行随工作树里有哪些文件而变，`--check` 在任务 PR 上必红。

## 7 什么时候重新考虑

- 任务卡出来的合同和 spec 或代码对不上（说明 `plan.py card` 或 include 有洞）。
- 执行模型经常因为 `read` 只给 5 处 spec 小节不够而停下。
- owner 觉得文档太多、要再减。
- 终审核对时发现有需求长期没人认领，靠人核对不过来（现在没有机器检查，X5）。
- 第 4 节表里 7 样工具的“什么时候再看”有一条成立时，重看那一样。
