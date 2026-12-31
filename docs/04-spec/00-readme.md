# 00 怎么读这套 spec

结论：
- 执行模型的输入只有一张任务卡：`python3 -I tools/plan.py card <卡 id>` 打出来的全文。卡里的“契约原文”就是本目录里 `read` 指到的小节，加上 `owns` 文件当前的桩。不用翻别的文档。
- 每个小节自成一体：只读这一节（加它 include 的代码）就能动手。
- 来源之间对不上时照第 4 节的权威顺序；执行模型遇到就停下上报，不自己挑一边。
- 两条硬规矩：不许省略（第 5 节）、不许猜（第 6 节）。

## 1 文件清单 {#files}

本目录（`docs/04-spec/`）的文件，名字定死。“谁建”是 Phase 0 哪个骨架 PR 让它得到最终内容（`docs/tasks/phase0.json` 的 `creates`）。

| 文件 | 管什么 | 任务卡 `read` 常用的锚点 | 谁建 |
|---|---|---|---|
| `00-readme.md` | 本文件：怎么读、编号和锚点、include、不许省略、不许猜、权威顺序、名词表 | 不给任务卡用 | `P0-G01` |
| `01-kernel-types.md` | 内核全部类型（include 源码原文）；序列化 S1–S6；每种事件、输入、effect 各一个 JSON 例子 | `{#ids}` `{#block}` `{#event}` `{#input}` `{#effect}` `{#state}` `{#status}` `{#wire}` `{#codec}` | `P0-G02` |
| `02-kernel-rules.md` | K1–K4、T1–T16、W、U 逐条：前提、步骤、落什么事件、发什么 effect、拒绝什么；“输入 × 阶段”全表和 evolve 表；I1–I14 | `{#k1}` 到 `{#k4}`、`{#t1}` 到 `{#t16}`（含 `{#t2b}`）、`{#w}` `{#u}` `{#table}` `{#evolve}` `{#reject}` `{#invariants}` | `P0-G05` |
| `02a-kernel-reference-model.md` | 参考模型 `model/kernel_model.py` 的原文。规则有歧义时以它和向量为准 | `{#model}` | `P0-G05` |
| `03-kernel-view.md` | 视图 VW1–VW8、截断函数、压缩切点、分波，各带例子 | `{#view}` `{#vw1}` 到 `{#vw8}` `{#truncate}` `{#cuts}` `{#wave}` | `P0-G05` |
| `04-runtime-contracts.md` | 六个接口和上下文类型、七个调用、`Update` 流、运行时的错误、测试件 | `{#provider}` `{#env}` `{#store}` `{#tool}` `{#extension}` `{#compactor}` `{#ctx}` `{#api}` `{#update}` `{#errors}` `{#testkit}` | `P0-G03` |
| `05-runtime-driver.md` | 驱动循环、四个执行器逐步、钩子顺序、内容入口、“每个 effect 恰好回一次”、崩溃和恢复、停稳和等结果、运行时自己落的 `Custom` | `{#driver}` `{#prepare}` `{#model}` `{#gate}` `{#exec}` `{#hooks}` `{#ingest}` `{#recover}` `{#registry}` `{#assemble}` `{#subscribe}` `{#wait}` `{#once}` | `P0-G03` |
| `06-registry-config.md` | 13 张表、可信层和不可信层、每种配置文件的完整例子和字段表、名字怎么解析 | 每张表一个 `{#table-<表名>}`；`{#layers}` `{#config-toml}` `{#models-toml}` `{#profile-file}` `{#resolve}` `{#limits}` | `P0-G04` |
| `07-std-providers.md` | 两种模型协议的请求和流、SSE 解析器、出错归类、重试、HTTP 客户端、用量和花费、思考块、图片、SSE 样板、假模型服务器、没核实的 | `{#anthropic}` `{#openai}` `{#sse}` `{#failclass}` `{#retry}` `{#http}` `{#usage}` `{#thinking}` `{#images}` `{#fake-server}` | `P0-G05` |
| `08-std-store-env.md` | jsonl 的行格式、锁文件、落盘、内容块、半行恢复；本地 Env 的路径解析、起进程、环境变量白名单、输出上限 | `{#jsonl}` `{#lock}` `{#blobs}` `{#env-path}` `{#env-files}` `{#env-exec}` | `P0-G04` |
| `09-std-tools.md` | 四个工具：名字、给模型看的说明原文、参数的 JSON Schema、行为步骤、上限、报错原文、并发类别 | `{#read}` `{#write}` `{#edit}` `{#bash}` `{#tools-common}` | `P0-G04` |
| `10-std-extensions.md` | 权限档、说明文件、skills、遮盖、MCP 客户端、压缩器 | `{#permissions}` `{#instructions}` `{#skills}` `{#redact}` `{#mcp}` `{#compactor}` | `P0-G04` |
| `11-cli.md` | 每个开关、各模式、退出码、`--json` 每一行、信号、批准时的提示、`doctor`、报错表、Phase 0 那句固定提示 | `{#flags}` `{#exit}` `{#json}` `{#signals}` `{#approval}` `{#doctor}` `{#errors-cli}` | `P0-G04` |
| `12-errors.md` | 全部错误码：每个错误枚举一节（码、含义、谁产生、调用方怎么办、命令行的退出码和报错原文）；从“用户看到的现象”反查到码；系统自己写的英文句子一张表 | `{#reject}` `{#failclass}` `{#runtime}` `{#store}` `{#env}` `{#tool}` `{#exit}` | `P0-G01` |
| `13-invariants.md` | 红绿灯不变量：编号、一句话、破了哪个测试变红（文件和测试名）、查法、哪个 phase 亮灯、归哪张卡 | `{#lights}` | `P0-G01` |
| `14-phase2.md` | Phase 2 的增量：搜索工具、并行键、子 agent 和角色、命令、包、命令行、工厂的用法 | 每条一个锚点，例如 `{#grep}` `{#subagent}` `{#commands}` `{#keyed}` | `P0-G01` |
| `15-phase3.md` | Phase 3 的约定：宿主、`Inbound` 的来源、保险箱、设备批准、擦除、记忆、沙箱 | 每条一个锚点，例如 `{#host}` `{#vault}` `{#erase}` `{#memory}` | `P0-G01` |
| `16-ci-and-gates.md` | CI 每个作业的名字和命令原文、部署冒烟、发布和安装、门槛 G0–G3、验收 A1–A8、测试约定 | `{#ci}` `{#g0}` 到 `{#g3}` `{#a1}` 到 `{#a8}` `{#test-conventions}` `{#lint-exceptions}` | `P0-G01` |
| `_generated/` | `transition_table.md`（“输入 × 阶段”转移表）、`evolve_table.md`（evolve 表）、`usegraph.json`（按骨架生成的引用图，Phase 1 起不再更新）。脚本生成，不手改；命令写在 `model/README.md` | 不给任务卡直接用（由 `02-kernel-rules.md` include） | `P0-G05` |

本目录以外、spec 里常提到的文件：

| 文件 | 管什么 |
|---|---|
| `docs/tasks/*.json` | 任务卡，按领域分文件；格式以 `docs/tasks/SCHEMA.md` 为准 |
| `docs/tasks/cross.json` | 领域 X 的卡（见拓扑表）：golden 日志重放、运行时崩溃点、PRD 五例里的 SAFE-03（另外四例和内核的随机模拟在 `kernel.json`）、端到端验收 A1–A7、`evals/` 的题目和跑法、`nightly.yml`、门槛 G1 收口。只有测试和数据，`owns` 为空 |
| `docs/tasks/frozen.json` | 冻结清单：每条 `{glob, by}` |
| `docs/06-topology.md` 里的生成块 | `python3 -I tools/plan.py write` 生成：总览、各 phase 的波次、关键路径、冲突检查；只生成这一处，不生成别的文件。排工作顺序由 `tools/lane.sh` 和 `plan.py waves`、`plan.py next` 现算，不读生成的文件 |
| `docs/05-runbook.md` | 一张卡从开工到合并的流程、卡住了怎么办 |
| `docs/02-architecture.md` | 架构总览（给人看）。执行模型不读它 |
| `docs/00-assumptions.md` | 假设和没核实的事实 |

## 2 编号的图例 {#labels}

文件名前缀：

| 前缀 | 归哪一块 |
|---|---|
| `00` | 读法 |
| `01`–`03`（含 `02a`） | 内核 `agent-kernel` |
| `04`–`05` | 运行时 `agent-runtime` |
| `06`–`10` | 默认实现 `agent-std` |
| `11` | 命令行 `agent-cli` |
| `12`–`13` | 跨领域：错误码、红绿灯不变量 |
| `14`–`15` | Phase 2、Phase 3 |
| `16` | CI、发布、门槛、验收 |

正文里的编号（都定义在 `docs/02-architecture.md`，spec、任务卡、代码注释只许引用这些编号和它的节号）：

| 编号 | 是什么 | 在 `docs/02-architecture.md` 哪里 |
|---|---|---|
| R0-1–R0-5、R1-1–R1-17、R2-1–R2-7、R3-1–R3-12 | 各 phase 的需求 | 第 1 节 |
| K0、K1–K4 | 内核做决定不读内容；`decide` 的写法、epoch、`step()`、`advance()` | 3.2、3.7 |
| S1–S6 | 序列化约定 | 3.2a |
| T1–T16、W、U | 内核的转移规则、分波、过期回报的用量 | 3.7 |
| VW1–VW8 | 视图规则 | 3.8 |
| I1–I14 | 内核不变量 | 3.10 |
| RT1–RT12、R1–R21 | 运行时规则、运行时约定 | 第 4 节 |
| G0–G3 | phase 门槛（写成“门槛 Gn”） | 第 14 节 |
| G1–G16 | 名字表、配置、安全的规定（只写 Gn） | 第 5、9 节 |
| STD1–STD7、D1–D13 | 默认实现和它的约定 | 第 6、8 节 |
| C1–C6 | 命令行的约定 | 第 7、8 节 |
| SEC1–SEC12 | 安全规矩 | 第 9 节 |
| X1–X26 | 执行流程 | 第 16 节“执行规矩”（没单列的各在哪，见那里第一条） |
| SP1–SP6 | spec 文件清单、权威顺序、拆卡、细度、拓扑、跑道 | 第 16 节 |
| P2- 加编号、P3- 加编号 | Phase 2 增量、Phase 3 约定（例如 P2-A、P3-12） | 第 12、13 节 |
| A1–A8 | 验收 | 第 14 节 |
| M1–M13 | 验证方式 | 第 15 节 |
| N 加数字（不带连字符，例如 N122） | 各版新定的 | 第 19 节 |
| O1–O16 | 未决项 | 第 20 节 |
| 总原则 1–5 | 内核不藏状态、两种停、G1 后不改内核、四个数不变、改动明写 | 第 0 节 |

任务卡的编号：`P<phase>-<领域><两位序号>`，例如 `P1-K05`。领域：`K` 内核、`R` 运行时、`S` 默认实现、`C` 命令行、`X` 跨包的集成和门、`G` 骨架和基建。骨架卡 `P0-G01`–`P0-G06` 就是 `docs/02-architecture.md` 第 16 节的 P0-1 到 P0-6；`P2-G01` 是 P2-0，`P3-G01` 是 P3-0。

## 3 锚点和 include 的规矩 {#anchors}

锚点：
1. 小节标题行末尾写显式锚点，例如 `## T5 闸门回报 {#t5}`。锚点只用小写字母、数字、`-`。
2. 一个文件里锚点不重名；不同文件可以重名（任务卡写全路径：`docs/04-spec/02-kernel-rules.md#t5`）。
3. 一个锚点指的范围：从它的标题行到下一个同级或更高级的标题之前（`tools/plan.py` 的 `section` 就这样取）。所以小节要自成一体。
4. 任务卡的 `read` 最多 5 项，只许指本目录的锚点；锚点必须真实存在，`python3 -I tools/plan.py check` 查。

include：
1. 指令单独一行，写法是 `<!-- include: <仓库根下的相对路径> -->`，只引用整个文件。下面不手写代码块：`tools/spec_include.py` 把源码原文展开成紧跟在指令下面的围栏代码块。
2. Rust 类型和签名、资产文件（提示词、工具说明、默认配置、权限档）、配置原文一律用 include 引用，不手抄。
3. CI 的 `docs` 作业跑 `python3 -I tools/spec_include.py --check`，指令分两种：
   - 指向归卡文件（`docs/tasks/*.json` 里所有卡的 `owns` 并起来，不读 `frozen.json` 和下划线开头的文件；`docs/tasks/` 不存在时没有归卡文件）、而且下面已经有代码块的：不比较内容。这个代码块是骨架那一刻的桩，给的是签名和文件头说明（契约）；卡把桩换成实现之后它不跟着变。执行模型看桩是从卡里看（`plan.py card` 印的是源文件现在的样子），不靠 spec 里这一份。
   - 别的（冻结文件和不归任何卡的文件）：展开后的代码和源码有一个字节不一样就红。
   - 两种都一样：指向的文件不存在、指令下面没有代码块，都算错。`--check` 最后打一行 `跳过 <n> 个归卡文件的代码块（骨架时的桩，不随实现更新）`。
4. 不带参数的 `spec_include.py` 重写本目录全部文件：指向归卡文件、下面已经有代码块的原样留着不动；别的指令（含下面还没有代码块的归卡文件）按源码展开。只有骨架卡和主干卡跑它；主干卡的 `owns` 是空的，它改的冻结文件照旧逐字节检查，所以改了被引用的冻结文件照旧要跑。它只认不带参数和单独一个 `--check` 两种写法；别的参数（包括 `--help`）只把用法打到 stderr、退出码 2，什么都不写。
5. 实现合进来之前修了某个归卡文件的桩，要让 spec 里那一份跟上：把那段旧代码块删掉、留着指令，再跑不带参数的 `spec_include.py`。
6. 一个 spec 文件和它 include 的最后一个文件进同一个骨架 PR；不 include 任何文件的（本文件、`12`–`15`）进 `P0-G01`。`16` include 的三个文件（`.github/workflows/ci.yml`、`deny.toml`、`tools/check_rails.sh`）都是 `P0-G01` 建的，所以它也进 `P0-G01`。

## 4 权威顺序 {#authority}

全部文档的权威顺序（`docs/02-architecture.md` 第 16 节 SP2，ADR-0024 同样写着）：

1. 骨架源码里的签名和类型。
2. 内核的向量和 golden 日志。
3. 参考模型 `model/kernel_model.py`。
4. spec（`docs/04-spec/`）的文字。
5. 任务卡。
6. ADR（已采纳的；编号大的盖编号小的）。
7. 架构总览 `docs/02-architecture.md`。
8. 技术 PRD。

- 执行模型只读 1–5。上面的和下面的不一致，以上面的为准，下面的算文档 bug；执行模型遇到就停下上报，不自己挑一边。
- 内核另有一层：向量和 golden 日志 > 参考模型 > `02-kernel-rules.md` 的文字。参考模型里每条规则一个函数，函数名和 Rust 文件一一对应（例如 `decide/gated.rs` 对 `t5_gated`）。
- 以后改设计：先写新 ADR，同一个 PR 里改 spec、骨架和架构总览。

## 5 不许省略 {#no-elision}

1. 不许用省略号、“（略）”、“同上”、“以此类推”、“TODO”、“待补”来代替内容。表格写全每一行。 <!-- elision-ok -->
2. `tools/check_elision.py` 查 `docs/` 和 `crates/` 下的 `.md`、`.rs`，以及 `docs/tasks/` 下的任务卡（`.json`：查省写的字样，不查省略号，因为用例里要引代码；查哪些字样见脚本开头的说明）（`docs/03-adr/evidence/` 不查：那是调研记录，逐字引外部原文）；CI 的 `docs` 作业跑它，命中就红。确实要写这类字样的一行（例如引用规则本身），行尾加 `<!-- elision-ok -->`。
3. 执行模型要照着写出的字符串（报错原文、给模型看的工具说明、提示原文、配置键名、JSON 键名、文件名），spec 写出原文，放在行内代码或代码块里，不写“类似这样”。给模型看的和系统自己写进事件的固定句子一律英文，测试逐字比，汇总在 `12-errors.md`。

## 6 不许猜 {#no-guessing}

1. 卡或 spec 有说不清、互相矛盾、照着写就编不过的地方：停下。跑道上把卡在哪一句、为什么写进 `<会话目录>/blocked.md`；不在跑道上照 `docs/05-runbook.md` 第 7 节开标 `blocked` 的草稿 PR。
2. 不另起名字：类型名、字段名、变体名、函数名、文件名以骨架源码为准。
3. 测试的期望值照卡里写死的抄，不放宽断言、不加 `#[ignore]`、不为了变绿改期望值。
4. spec 没写到的细节不自己补规则；要补就是 spec 的 bug，照第 1 条上报。

## 7 名词表 {#glossary}

只收正文里真用到的词，每个一句话。

| 词 | 意思 |
|---|---|
| 执行模型 | 照任务卡写测试和实现的模型：跑道上是 pi 加便宜模型，`tier` 为 `strong` 的卡用强模型 |
| 任务卡 | `docs/tasks/*.json` 里的一条：一个说得清的行为，改 1–3 个源码文件，自带测试文件 |
| 骨架 | 各 phase 开头的骨架 PR 建好的全部文件、签名和桩；Phase 0 的六个 PR 就是 Phase 1 的骨架 |
| 桩 | 签名已定、函数体还没写的函数：内核的桩返回占位值，别的包用 `todo!()` |
| 冻结 | 列在 `docs/tasks/frozen.json` 里的文件，普通任务卡不许改，只有骨架卡和主干卡能改 |
| 骨架卡 | 领域 G 的卡，用 `creates` 写它建的文件，不查两次提交和文件归属 |
| 主干卡 | `trunk: true` 的卡，由强模型做，可以改冻结文件 |
| 集成卡 | 领域 X 的卡，只写测试、没有实现，一次提交 |
| 红、绿 | 一张卡的两次提交：红只加 `tests` 里的文件且 `red_cmd` 必须失败，绿只改 `owns` 里的文件且 `green_cmd` 必须通过 |
| 跑道 | 跑一张卡全流程的 `tools/lane.sh`，一台执行机上最多 8 条并行 |
| `owns`、`tests`、`needs_real` | 卡能改的源码文件；卡新建的测试文件；卡的测试要用到真实现（不是桩）的文件，先后顺序由它算出来 |
| 向量 | `crates/agent-kernel/tests/data/vectors/*.json` 里一条条“给定状态和输入，期望的事件和要做的事”，由参考模型生成 |
| golden 日志 | `crates/agent-kernel/tests/data/golden/v1/` 下按场景存的旧日志和期望结果，守着旧日志一直能读 |
| 参考模型 | `model/kernel_model.py`：Python 写的内核，向量和 golden 日志都由它生成 |
| 内核 | `agent-kernel`：只做决定的两个纯函数 `decide`、`evolve`，不碰文件、网络、时钟 |
| 运行时 | `agent-runtime`：六个接口、名字表、装配、驱动循环、订阅、测试件 |
| 事件 | 日志里的一条记录，11 种；结构只追加的事件日志是唯一真相 |
| 输入 | 交给 `decide` 的一条消息，11 种：调用方的命令、effect 的回报、扩展落的自定义事件、恢复 |
| effect | 内核让运行时去做的事，5 种：`Prepare`、`CallModel`、`Gate`、`Exec`、`Abort` |
| 在途 | 已经发出、还没回报的 effect |
| 波 | 一批工具调用里一起跑的一组（W） |
| 结果不明 | 工具结果 `Unknown`：开始了、不知道做没做成；恢复后不重跑 |
| 视图 | 由日志算出的发给模型的那串消息（VW1–VW8） |
| 截断 | 过长的工具输出留头留尾，中间放固定的标记，全文存成内容块 |
| 压缩、切点 | 调模型前把旧消息换成摘要；切点是内核给出的、允许压缩到的位置 |
| 内容块 | 按 sha256 存在 Store 里的一份内容（图片、被截断的全文），事件里只放引用 |
| Provider、Env、Store、Tool、Extension、Compactor | 六个接口：调模型、读写文件和起进程、存日志和内容块、工具、扩展、压缩器 |
| 钩子 | `Extension` 的四个钩子点：钩子 1 调模型前注入、钩子 2 闸门里判调用、钩子 3 落盘前遮盖、钩子 4 看每条事件 |
| 闸门 | `Gate` 执行器：查工具和参数、解析路径、过钩子 2，判每个调用放行、拒绝、要批准还是不合法 |
| 批准 | 有调用要问时整批挂起（`Suspended{Approval}`），调用方用 `Resume{Approval}` 批，可以带改后的参数 |
| 权限档 | 按工具和路径定放行、拒绝、要问的规则文件；内置 `default`、`readonly` 两份 |
| 名字表 | 13 张表：名字到实现或配置，例如工具表、模型表 |
| 可信层、不可信层 | 配置的层；没写进全局配置 `[trust] projects` 的项目目录是不可信层，那里和可信层同名的条目被忽略 |
| 全局目录 | 环境变量 `OPEN_AGENT_HOME`（给了且不空），否则主目录下的 `.open-agent` |
| 会话根目录、只读根 | 会话的工作目录（Env 的根）；只许读的另外几个目录（例如可信层的 skill 目录） |
| 规范路径 | `Env::resolve` 解析之后的真实路径，闸门、权限、`Keyed` 的键都用它 |
| 模型条目 | 模型表里的一条：协议、地址、能力、价格、`compat` 兼容键 |
| 停稳 | 没有在途的事、信箱也空了；这时运行时发 `Settled` |
| 停稳通知 | 运行时记着“欠一条 `Settled`”：被接受的输入置它，停稳时发出并清掉 |
| 接受点 | `send`、`resume`、`cancel` 成功时返回的 `Seq`；等一条命令的结果只认它之后读到的第一条 `Settled` |
| 订阅 | `subscribe(from)` 给出的 `Update` 流：先补发 `seq >= from` 的事件，再接实时的 |
| 测试件 | `testkit` 特性后面的假件（假 Provider、假工具、假扩展、内存 Store、假 Env、假时钟、Store 套件），交付时就是真实现、冻结 |
| 假件 | 测试件里按脚本应答的测试替身，都有 `remaining()` |
| 假模型服务器 | `agent-std` 测试件里按脚本应答的本机 HTTP 服务，测试以 `server.stop().assert_script_exactly_used()` 结尾 |
| Store 套件 | 同一套测试跑每种 Store 的实现（M12） |
| 固定句子 | 系统自己写给模型看或写进事件的英文原文，逐字定死，汇总在 `12-errors.md` |
| 门槛 | 每个 phase 的出口检查：门槛 G0–G3，过门时打 `v` 加工作区版本的 tag |
| 验收 | A1–A8：真命令行加假模型服务器跑完整场景 |
| `blocked` | 跑道停下时给草稿 PR 加的标签，交给强模型或 owner 处理 |

<!-- include: docs/gate_missing_l3.md -->
