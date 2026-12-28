# OpenAgent 架构基线 v2

> 这是 Phase 0–1 的基线，编号继续有效，代码注释里引的就是它。两份冲突的，以 `02b` 和编号 0025 以后、状态写着“已定”的 ADR 为准；还写着“提议中”的不算。
> 1.5 的架构另写一份 `docs/02b-architecture-p15.md`（第 1 批骨架放进来）。
> 下面写 Phase 2、Phase 3 的部分（R2-1 到 R3-12、第 12 和 13 节）只留着查旧编号，不再照着做；每条去了哪见 `docs/proposals/p15/old-ids.json`。

> 给人看的总览。执行模型不读它；它和 spec 或骨架源码不一致时，以骨架源码和 spec 为准，并报 bug。
> 2026-12-10，评审后的版本：在 v1.1 上按 10 份评审的结论改过，改了什么见第 19 节 N39–N141。v1.1 已并入对三条“过度设计”意见的结论（第 21 节）。
> 这份文件是唯一的决定来源。写技术 PRD、ADR、spec、任务的人不许自己加决定；这里没写到的，记成 OPEN 交回。文件之间不一致时以谁为准，见第 16 节 SP2。
> 范围：只讲这个 harness（Phase 0 到 Phase 3）。软件工厂是另一个仓库，Anchor 是 Phase 4，两者只在“衔接”里出现。
> 编号见下表。同一个字母有两种用法的，按所在的节区分。

| 编号 | 是什么 | 在哪 |
|---|---|---|
| R0-1–R0-5、R1-1–R1-17、R2-1–R2-7、R3-1–R3-12 | 各 phase 的需求 | 第 1 节 |
| K0 | 内核做决定不读内容 | 3.2 |
| K1–K4 | `decide` 的写法、epoch、`step()`、`advance()` | 3.7 |
| S1–S6 | 序列化约定 | 3.2a |
| T1–T16、W、U | 内核的转移规则、分波、过期回报的用量 | 3.7 |
| VW1–VW8 | 视图规则 | 3.8 |
| I1–I14 | 内核不变量 | 3.10 |
| RT1–RT12 | 运行时规则 | 第 4 节 |
| R1–R21 | 运行时约定 | 第 4 节 |
| G0–G3 | phase 门槛 | 第 14 节 |
| G1–G16（条目） | 名字表、配置、安全的规定 | 第 5、9 节 |
| STD1–STD7 | 默认实现 | 第 6 节 |
| D1–D13 | 默认实现的约定 | 第 6、8 节 |
| C1–C6 | 命令行的约定 | 第 7、8 节 |
| SEC1–SEC12 | 安全规矩 | 第 9 节 |
| X | 扩展点 | 第 10 节（5.7 里的“（X）”） |
| X1–X26 | 执行流程 | 第 16 节“执行规矩”（没单列的各在哪，见那里第一条） |
| SP1–SP6 | spec 文件清单、权威顺序、任务卡拆法、各 phase 的细度、拓扑文档、跑道流程（叫 SP，避开验证方式 M1–M13） | 第 16 节 |
| P2-1–P2-6、P2-A–P2-C | Phase 2 增量 | 第 12 节 |
| P3-1–P3-17、P3-A–P3-G、P3-I | Phase 3 约定 | 第 13 节 |
| P3-H | Phase 2→3 的交接和步骤依赖 | 第 14 节 |
| A1–A8 | 验收 | 第 14 节 |
| M1–M13 | 验证方式 | 第 15 节 |
| N1–N145 | 各版新定的 | 第 19 节 |
| O1–O16 | 未决项；后来定了的留号不删，标“已定” | 第 20 节 |
| 评审编号（KM、KR、OE、SEC、CF 加条目号，“使用方评审 C 几”） | 设计阶段 10 份评审的发现；只说明一条是为什么改的，执行时用不到 | 评审记录随方案交付，不进仓库；只在第 19 节的理由里出现 |
| Q-G1-数字 | Anchor 产品 PRD 里还没定的问题 | Anchor 产品 PRD（另一份文档，不在仓库里） |
| 总原则 1–5 | 1 内核不藏状态；2 内核只有两种“停”；3 内核在门槛 G1 之后不计划再改；4 四个数不变；5 撤回、缩水、改了用户定过的都在第 19 节明写 | 第 0 节 |

- G0–G3（门槛）和 G1–G16（条目）同号。正文里指门槛时写成“门槛 Gn”；第 0 节的 phase 表、第 14 节的门槛清单、第 15–16 节的“门 Gn”本来就是门槛，不另加。只写 Gn 的指条目。
- 验收 A1–A8 只写 A 加数字；总原则一律写“总原则”加数字，两者不混用。
- 技术 PRD 里表示优先级不用 “P0/P1”（和 Phase 0 的 PR 编号 P0-1 撞名），写“必须 / 应该 / 可以”。
- 正文只引用本文件自己的节号和条目号，不靠别的文件也能读懂。
- 第 19 节理由里的 OE、KR、KM、SEC、EXT、EX、C、CF（以及后面跟的 F 编号）指各份评审的条目编号，评审原文不在本文件里，也不在仓库里。其中 C 指使用方评审的条目，和本文件的命令行约定 C1–C6 不是一回事。
- 给 owner 的三个问题在文件最后。

## 0 总览

- **是什么**：Rust 写的可持久 agent harness。一份结构只追加的事件日志是唯一真相（3.11）。内核只做决定，不碰文件、网络、时钟；运行时只管执行；别的全是接口的实现或调用方。
- **四个 phase**：

| Phase | 做完是什么 | 谁用 | 出口门槛 |
|---|---|---|---|
| 0 地基 | 仓库、约定成文、全部模块的存根和签名、测试资产（向量、运行器；主干上没有红的测试）、CI、三个系统上都能装上的发布包（仓库公开时一条命令，私有时两条；只有 `--version`、`--help`、`doctor` 能用，R0-5） | 写代码的 agent | G0 |
| 1 内核 + 默认扩展 | 命令行里能干活的小 harness：能停、能等批准、崩了接着跑 | 人、脚本 | G1 |
| 2 编程 agent | 加搜索工具、子 agent、角色、命令、包；能当工厂的一家工人 | 工厂、人 | G2 |
| 3 个人常驻 agent | 常驻宿主、触发、记忆、主助手和检查助手、保险箱、沙箱、加密虚拟机 | 一个账户 | G3，过了才冻结 v1.0 |

- **总原则**（别处引用写“总原则 n”）：
  1. 内核不藏状态。`decide` 不改状态。状态只由 `evolve` 折叠事件得到。规则里要用的任何东西都必须能从日志推出。推不出的，要么不算状态，要么给事件加字段。内核里没有“临时状态”这一类。
  2. 内核只有两种“停”：被停下（调用方、预算、出错）和等批准。所有异步的东西都以“进来一条消息”的形式回来：Phase 2 的子 agent 是同步内联的工具调用（P2-A）；Phase 3 的定时、后台任务、外部事件由宿主发一条 `Inbound{origin=Trigger|Assistant|External}` 进来，开新的一轮（P3-A）。人工批准是另一套（`Suspended{Approval}`）。以后真要加别的“停”：新事件变体 + 版本号加一，旧日志照样能读。撤回了什么、为什么，见第 19 节 N39。
  3. 内核在门槛 G1 之后不计划再改。判断一样东西现在做不做：影响转移规则的、内核要从输入抄到事件里的，现在定、Phase 1 做；只是多带一个数据字段、内核不碰的，谁第一次产生它谁加（`#[serde(default)]`）。
  4. 四个数不变：11 种事件、6 个接口、13 张表、7 个调用。其中“13 张表”是 Phase 0–2 的数，不是上限；加表有门槛，见 5.2。
  5. 凡是撤回、缩水、改了用户定过的，都在第 19 节明写，一条一行，带理由。
- **不做**：界面（TUI、网页、手机端）、插件市场和包管理、运行时加载 Rust 动态库、热重载、订阅额度登录（只用 API key）、模型路由进内核、工厂总控（在工厂仓库）、Anchor 的产品功能（Phase 4）、跨进程的钩子协议（Phase 1 到 3 都不做，位置见第 8 节）。

## 1 需求基线

Phase 0
- R0-1 仓库骨架：4 个 crate、CI 三个系统都跑全套测试（M10）、内核依赖白名单检查、许可证和漏洞检查。
- R0-2 约定成文：技术 PRD、ADR、spec、任务和拓扑进仓库 `docs/`（N56）。
- R0-3 Phase 1 全部模块的存根和签名进主干；测试骨架（向量运行器、测试数据）写好但暂不运行：调用运行器的测试入口文件由 Phase 1 各规则卡的红提交加（第 16 节 P0-5），Phase 0 的 CI 里没有红的测试。Phase 0 分 6 个串行的小 PR 做（X1；第 6 个是发布和安装，R0-5）。
- R0-4 rust-pi：本机没有它的代码，默认全部按 spec 从零写。要搬它已写的模型调用和 4 个工具，在第 5 步做，属可选；门槛 G0 不依赖 rust-pi（X19）。
- R0-5 一条命令装上：Phase 0 的 PR 全部合并后，在 macOS（arm64、x64）、Linux（x64、arm64）、Windows（x64）上各用一条命令能装上 `openagent`（仓库公开时是一条；私有时是两条：先 `gh release download`，再 `install.sh --from <目录>`；第 16 节 P0-6、文末问题 1）；装好后 `openagent --version`、`openagent --help`、`openagent doctor` 能跑，退出码 0。之后每个 phase 的功能经同一条路发出去，不另搭一套（第 16 节 P0-6）。
  - 范围：管的是 `openagent` 这个程序：Phase 0–2 的功能在三个系统上不退化；“Phase 3 里跑在用户自己机器上的那部分”就是 `openagent` 本身。Phase 3 新增的四个包（`agent-host`、`agent-vault`、`agent-control`、`agent-personal`）跑在服务器或虚拟机里，只承诺 Linux；macOS 上要能编译、能跑测试（开发用）；Windows 上不出包，CI 的 Windows 任务用 `--exclude` 跳过这四个包。排除清单按依赖关系闭合：`agent-personal` 依赖 `agent-vault`，所以四个一起排除。`agent-cli` 不许依赖这四个包里的任何一个（否则 Windows 的 `openagent` 编不出来）。P3-0 用 `cargo tree` 核对并定最终清单。理由：本地 socket 的权限和对端 uid 检查、每个账户一台虚拟机，都是 Linux 上的机制。

Phase 1
- R1-1 命令行里用真模型和 4 个工具做完一件任务。
- R1-2 先落盘再动手。任何时刻被杀，恢复后已开始的调用不重跑，已开始没结果的记“结果不明”。
- R1-3 批准：整批挂起；可退出进程；批准后执行原批且只执行一次；旧批准无效；批准可带修改；执行前再过一遍闸门。
- R1-4 停：做完这步再停、立刻停、结束。停了之后不自己重新开始。
- R1-5 预算（步数、花费）用完是暂停，给新的上限（绝对值）能续（3.9、T13）。
- R1-6 会话在跑时新消息排队并在提交时落盘。
- R1-7 并发：互不冲突的调用并发，冲突的串行。
- R1-8 压缩只在调模型前；可设成不压缩；用量带已用量和窗口大小。
- R1-9 扩展：6 个 Rust 接口（其中 Extension 有 4 个钩子点）；本地 MCP 服务直接当工具。跨进程钩子不做。
- R1-10 名字表、分层配置、层分可信和不可信、`openagent list`。
- R1-11 权限档按工具和路径；“要问”时停下等批准还是直接拒绝，由权限档的 `ask` 键定，默认停下（G6）。
- R1-12 两种模型协议；会话中途换模型。
- R1-13 命令行无人值守：`--json`、退出码、按参数批准；另有最小的交互模式。
- R1-14 默认不往外发任何东西；断网可测。
- R1-15 结构和内容分开；内容可以是引用、可以失效；截断溢出的全文存 Store。
- R1-16 撤回（见第 19 节 N39）。Phase 1、2 没有定时：定时、后台任务、外部事件在 Phase 3 由宿主发一条 `Inbound` 进来，开新的一轮（P3-A）。
- R1-17 证据：14 条不变量的模拟测试、PRD 5 例、测试向量、旧日志兼容、真杀进程测试、对 pi 的成绩表。

Phase 2
- R2-1 grep、find、ls；编程提示词。
- R2-2 子 agent 工具和角色文件：权限只能收窄，用量记到父会话，有深度上限，能并行，父会话被杀后能接上。
- R2-3 命令模板。
- R2-4 不同文件的写并发（工具报并行键，内核不改）。
- R2-5 命令行带 `--request-id`，重复提交不重复执行。
- R2-6 发布和安装是 Phase 0 的事（R0-5、第 16 节 P0-6），三个系统从 Phase 0 起正式支持，Windows x64 不再是预览（D11、G7）。Phase 2 不另搭发布：这一段加的东西（命令行的 `--agent`、`--request-id`、`--pack`，R2-5、R2-7、G9）经 Phase 0 那条路发出去，版本 `0.2.x`（P0-6 的版本规则）。PowerShell 工具不做（STD2）。
- R2-7 能接上工厂：`--agent`、`--profile`、`--session-dir`、退出码、JSON 输出稳定。适配器和插件在工厂仓库，不在本仓库。

Phase 3
- R3-1 常驻宿主：一个进程管多个会话，对外接口，远程命令行。
- R3-2 触发：定时、外部消息、后台子会话停稳，都由宿主给会话发一条 `Inbound`，开新的一轮（P3-A）。
- R3-3 全部停下可持久；开机恢复不自动重跑结果不明的；看门；并发槽。
- R3-4 数据库存储：账户内总顺序、擦除和收回。
- R3-5 脱敏、记忆、个人版压缩、助手自己写 skill（写进主助手会话根目录的项目层，这一层不可信，P3-2）。助手不写角色：不可信的层里不放角色，要新角色由用户放进可信的层（收窄，见第 19 节）。
- R3-6 主助手、检查助手（一个只读角色，主助手用 `agent` 工具叫它复核；结论只是意见，不替人批准，P3-2）、每日上限。
- R3-7 保险箱：按引用用、核对目的地、用一次记一笔；远程 MCP。
- R3-8 沙箱用户和浏览器。
- R3-9 设备密钥、带签名的批准、直连加密通道、通知只带类别。
- R3-10 加密虚拟机、验明环境后拿钥匙、控制面四样、关机再开机接着跑。
- R3-11 加密环境里的模型（卡在 Anchor 的 Q-G1-13）。
- R3-12 连跑 7 天、红队、升级演练，过了冻结 v1.0。

## 2 总体结构

```
agent-kernel   只做决定。依赖只有 serde、serde_json。#![no_std]（只约束本包自己的代码，在普通电脑目标上编译）
     ▲
agent-runtime  只管执行。6 个接口、名字表、装配、驱动循环、订阅、测试替身
     ▲
agent-std      6 个接口的默认实现和文件格式。没有特权
     ▲
agent-cli      一个调用方（可执行文件 openagent）

Phase 3 加：
agent-vault    保险箱（库）              依赖 zeroize，不依赖别的 agent-*
agent-personal 个人助手这一包的实现      依赖 runtime、std、vault
agent-host     常驻宿主（可执行文件 agentd） 依赖 runtime、std、personal、vault
agent-control  控制面（虚拟机外）        只转发字节，不依赖 kernel
```

- 依赖只许从下往上，CI 检查。内核不认识任何名字对应的实现；运行时不认识任何文件格式；std 里没有任何 runtime 不给第三方的能力。
- N24 **存根进主干**：Phase 0 就把 Phase 1 的每个源码文件（第 17 节标 `[P0-n]` 或 `[P0-n→k]` 的 `.rs`）建好（签名加桩：内核的桩返回占位值，别的包用 `todo!()`，X15），`lib.rs`、`register()`、`Cargo.toml` 一次写全，之后冻结（X2）。之后的任务各改各的文件，才能开多个 worktree 并行而不撞。Phase 2、Phase 3 也一样：各由一个骨架 PR（P2-0、P3-0）先建这个 phase 的全部桩文件（X21）。
- **内核为什么带 `#![no_std]`**：不是为了上单片机，是拿它当栏杆。带上之后，文件、网络、时钟、环境变量、线程、`println!` 在这个包里根本不存在，写了就编译不过，不用维护禁用名单。代价：每个文件开头一行 `use crate::prelude::*;`（Phase 0 的存根里先写好）；内核里不能打印调试，只能从测试里看（测试是普通程序）。CI 另查一条：`crates/agent-kernel/src/` 里不许出现 `extern crate std`，没有例外；所有测试都放在 `tests/` 目录，源码里不写 `#[cfg(test)]`，所以内核是无条件的 `#![no_std]`（X3）。内核目录放一份 `AGENTS.md` 讲 no_std 的写法。serde 和 serde_json 用默认特性就行，不用关 std（本机做过什么见第 15 节）。
- **no_std 的退出条件**（写进 ADR）：试跑或 Phase 1 里，同一类由 no_std 引起的编译错误，让便宜模型在 3 张以上的内核任务卡上各失败 2 次以上。退的做法：去掉 `#![no_std]` 和 `extern crate alloc`；在 `clippy.toml` 里用 `disallowed-types`、`disallowed-methods` 逐项禁掉文件、网络、进程、时间、环境变量、线程、标准输入输出、`HashMap`、`HashSet`；其余栏杆（依赖白名单、`forbid(unsafe_code)`、5 条 clippy `deny`）不动。禁用名单在退出的那个 PR 里写，现在不写。是否触发由架构师或 owner 定，执行模型不许自己退。
- **内核和运行时为什么是两个包**：`#![no_std]` 和依赖白名单都只能按包生效，合成一个包这两道栏杆就没了。两个包之间没有转换层：运行时直接用内核的类型。远程客户端（远程命令行、各种前端、别的 harness 的适配层）只需要内核包里的收发类型（`Command`、`Update`、`Progress`、`Event`），不用带上运行时和 tokio。控制面（Phase 3）只转发字节，不依赖内核。

## 3 内核约定（agent-kernel）

两个纯函数：
```rust
pub fn decide(state: &State, input: Input, now_ms: u64) -> Step;   // Step = Accepted{events, effects} | Rejected(Reject)；Step 不做序列化
pub fn evolve(state: State, event: &Event) -> State;               // 全函数；不认识的事件只推进 seq
```
恢复没有单独的逻辑：把日志从头过一遍 `evolve` 就是当前状态。时间和编号由运行时传入。
- 内核守第 0 节的总原则 1–3：不藏状态；只有两种“停”；门槛 G1 之后不计划再改。

### 3.1 标识
- `SessionId`：字符串；调用方可以指定，不指定由运行时生成；内核不解释；格式见 G12：必须匹配 `[a-z0-9][a-z0-9_-]{0,63}`（小写字母、数字、`_`、`-`，1 到 64 个字符，第一个是字母或数字），且不是 Windows 的保留设备名。
- `Seq`：u64，从 1 起连续。`SessionStarted` 是 1。
- `CallId`：`c<助手消息的 seq>_<序号>`，内核收到模型回答时分配。发给模型时就用它；厂商给的编号不存。`<SessionId>:<CallId>` 是这次调用的幂等键。
- `BlobRef { hash, len, media_type }`：hash 是内容的 sha256。

### 3.2 内容块
```rust
#[serde(tag = "type")]
pub enum Block {
    Text { text: String },
    Image { blob: BlobRef },
    ToolCall { id: CallId, name: String, args: Json, raw: Option<String> }, // raw 有值 = 模型给的参数不是合法 JSON
    Thinking { text: String, sig: Option<String>, provider: String },       // 只存有明文的思考块；回放规则见 D7
    Ref { blob: BlobRef, preview: Option<String> },                         // 大内容、可擦除的内容
    Gone { reason: GoneReason },                                            // Redacted | NotKept | Erased | Withdrawn
    Opaque { provider: String, data: Json },                                // 某一家特有的块（含 Anthropic 的 redacted_thinking），原样带回
    Unknown(Json),                                                          // 不认识的 type，原样保留
}
pub type Labels = BTreeSet<String>;   // 内核不解释，原样带着走
```
- K0 内核做决定从不读 `Text.text`、`Ref` 指向的内容、`Thinking.text`。只看结构：块的种类、`ToolCall` 的 id 和 name。
- N11 `Ref` 只指向 Store 里的内容块，不带 scheme，不做“解析器表”。
- `Thinking.provider` 和 `Opaque.provider` 记产生它的模型条目名。`Thinking` 只存有明文的思考块；Anthropic 的 `redacted_thinking` 存成 `Opaque { provider, data }`，`data` 是厂商给的那个对象原样。两种块什么时候回放给厂商见 D7（第 6 节）。

### 3.2a 序列化约定
- S1 信封 `Event { v, seq, at_ms, body }`，`v = 1`。
- S2 带数据的枚举一律 `#[serde(tag = "type")]`，变体名就是 Rust 里的名字（大驼峰），字段名蛇形。只有单元变体的枚举序列化成字符串，例外只有 `GrantBy`：它也带 `#[serde(tag = "type")]`，写成 `{"type":"Rule"}` 或 `{"type":"Approval"}`（`Approval` 原来带 `of`，去掉以后写法不变，向量和 golden 日志都按这个写）。
- S3 `Option` 字段：`#[serde(default, skip_serializing_if = "Option::is_none")]`。`Vec`、`Labels`：`#[serde(default)]`，总是写出来。
- S4 列表里不用元组，用带名字段的结构（例如 `{call, outcome}`）。
- S5 `EventBody` 和 `Block` 手写反序列化：`type` 不认识的整条留成 `Unknown(Json)`，写回时原样写出。
- S6 打开日志时 `v` 大于本程序支持的版本就拒绝（错误 `UnsupportedLogVersion`，命令行退出码 1）。给已有枚举加变体要把 `v` 加一；加可选字段不用。以后加的字段必须 `#[serde(default)]`，由 golden 日志测试守着。

### 3.3 事件（11 种）
信封：`Event { v: u16, seq: Seq, at_ms: u64, body }`，`v = 1`（S1）。
1. `SessionStarted { session, root, names, limits, labels }`
   - `root`：这个会话的工作目录（Env 的根）。`open()` 用它重建 Env，不许用 Overrides 改。
   - `names { model, effort, env, compactor, tools[], extensions[], profile, role }`：内核不解释。
   - `limits { max_steps, max_cost_micros }`，都可空。
   - 父会话的编号 `parent` 由 Phase 2 加（`#[serde(default)]`，P2-A）。
2. `Inbound { origin, content[], labels, request_id }`
   - `origin`：`User | Assistant{session} | Trigger{name} | External{source} | Extension{name}`（N5：最后一种给“每轮注入”用）。
3. `AssistantMessage { content[], stop, model, upto, labels }`，`stop`：`EndTurn | ToolUse | MaxTokens | Refusal | Other`。
   - `upto`：这次调模型时，发出去的视图截到哪条 seq（含）。
   - `labels`：Phase 1–2 恒为空，Phase 3 由运行时填。
4. `ToolStarted { call, grant: { by: Rule | Approval, reason } }`：落盘之后才许执行。`Approval` 不带 `of`；是哪一次批准，从日志看（T5）。
5. `ToolResult { call, status, content[], labels }`，`status`：`Ok | Error | Denied | Skipped | Unknown`。
   - `Error` 包含“根本没跑”的情况：工具不存在、参数不合法。
   - `Unknown` = 结果不明：开始了，不知道做没做成。
6. `Suspended { reason }`
   - `Approval { asks: [{call, reason, summary}] }`：这条事件的 seq 就是批准凭证。
   - `Paused`：做完这步再停。
   - `Budget { kind: Steps | Cost }`
   - `Interrupted { cause: Cancelled | Crashed | Failed{class, message} }`（N2）
7. `Resumed { cause }`：`Approval{of, decisions} | Continue | Budget{limits}`。
   - `decisions`：每个被问到的调用一条，`Approve{edited_args}` 或 `Reject{note}`。
   - `Budget{limits}` 是新的上限（绝对值），不是增量。
8. `Compacted { upto: Seq, summary[], labels }`
9. `Usage { model, served_by, input_tokens, output_tokens, cache_read, cache_write, context_used, context_window, cost_micros, call }`（`call` 有值表示这笔是某个工具报的，比如子 agent）。口径见 R12。
10. `Custom { owner, kind, data }`：扩展和运行时自己的状态。`owner` 由运行时填，扩展冒充不了别人（N29）。`owner="runtime"` 留给运行时（N22：记中途换模型）。
11. `Ended {}`：没有字段。永久关闭，之后任何输入都被拒绝。

对外的会话状态 `Status` 由状态算出（`status(state)`）：`Idle | Running | Suspended{reason} | Interrupted{cause, of} | Ended`。`reason`（类型 `SuspendKind`）带数据：`Approval{of}`（那条 `Suspended` 的 seq，批准时要带）、`Paused`、`Budget{kind}`。`Interrupted` 的 `cause` 是 `StopCause` = `Cancelled | Crashed | Failed{class}`，不带出错文字（3.6）；`of` = `state.epoch`，就是让它停下的那条 `Suspended` 的 seq，要出错文字的调用方用 `subscribe(of)` 取那条事件。事件里的 `InterruptCause`（`Failed` 带 `message`）不变。和阶段的对照表见 3.6。

`FailClass`（一个枚举）：`ContextOverflow | Transient | Overloaded | Auth | Invalid | Refused | Cancelled | Prepare`。`Prepare` = 调模型之前的准备失败（钩子 1 或压缩器）。

### 3.4 输入（11 种）
调用方给的：
- `Send { inbound, request_id }`
- `Resume { cause }`：`cause` 的类型是 `ResumeCause` = `Continue | Approval{of, decisions} | Budget{limits}`，和 `Resumed` 事件的 `cause` 是同一个类型
- `Cancel { mode }`：`mode` 的类型是 `CancelMode` = `Graceful | Now | End`（N4）

运行时给的：
- `Recover`（打开会话时）
- `Prepared { epoch, force, injected[], compaction: Option<{upto, summary[], labels}>, usage: Option<Usage> }`
- `PrepareFailed { epoch, message, usage: Option<Usage> }`（`usage`：`#[serde(default, skip_serializing_if = "Option::is_none")]`）
- `ModelDone { epoch, upto, content[], stop, usage, model, served_by, labels }`
- `ModelFailed { epoch, class: FailClass, message, usage: Option<Usage> }`（N9、N45）
- `Gated { epoch, outcomes: [{call, outcome: Allow{info, reason} | Deny{reason} | Ask{reason, summary} | Invalid{error}}] }`
- `ToolDone { call, outcome: Ok{content, labels} | Error{content} | Unknown{note}, usage: Option<Usage> }`
- `CustomEmit { owner, kind, data }`

`info` 是工具自己报的这次调用的事实（N7）：
```rust
pub struct CallInfo { pub concurrency: Concurrency, pub effect: EffectClass, pub paths: Vec<PathAccess>, pub summary: String }
pub enum Concurrency { Shared, Keyed { key: String }, Exclusive }   // S2：带数据的变体用带名字段，不写成 Keyed(String)
pub enum EffectClass { ReadOnly, LocalWrite, Exec, External }   // 判断不了就是 External
```

### 3.5 要做的事（5 种）
- `Prepare { epoch, force, cuts: Vec<Seq> }`：跑钩子 1 和压缩器。`cuts` 是允许的压缩切点。
- `CallModel { epoch, upto }`：`upto` = 发出这个 effect 时日志的最后一条 seq。
- `Gate { epoch, calls: Vec<CallId>, approved: Vec<CallId> }`：`calls` 永远是这一批里所有还没开始的调用；`approved` 是这一批里日志上已有批准的调用。
- `Exec { call }`
- `Abort`：停掉本进程里这个会话所有在途的事。

### 3.6 状态（全部由 evolve 维护）
```
State {
  last_seq, session, names, limits,
  phase: Idle | Model | AwaitApproval{susp_seq} | Exec | Stopped{why} | Ended,
  epoch: Seq,                    // 见 K2
  steps: u32, cost_micros: u64,
  last_inbound: Seq,             // 最近一条 Inbound 的 seq，没有是 0
  last_msg: Seq,                 // 最近一条 AssistantMessage 的 seq
  last_upto: Seq,                // 它的 upto
  last_result: Seq,              // 最近一条 ToolResult 的 seq
  batch: Option<Batch>,          // 当前没收尾的一批
  cuts: Vec<Seq>,                // 合法切点，升序
  compacted_upto: Seq,
  compacted_this_step: bool,
  request_ids: BTreeSet<String>,
}
Batch { msg: Seq, calls: Vec<BatchCall>, asks: Vec<CallId>, approved: Vec<CallId> }
BatchCall { id: CallId, state: CallState }     // CallState = Pending | Running | Done
```
- 阶段只有 6 个。发了 `Prepare` 和发了 `CallModel` 都是 `Model`；过闸门和执行都是 `Exec`。`Stopped{why}` 的 `why`（类型 `StopWhy`）取自让它停下的那条 `Suspended`：`Paused`、`Budget{kind}` 或 `Interrupted{cause: StopCause}`。
- 状态里不放出错文字（I6 不留例外）：`StopCause = Cancelled | Crashed | Failed{class: FailClass}`（`state.rs`，`#[serde(tag = "type")]`），比事件里的 `InterruptCause` 少了 `Failed` 的 `message`。evolve 把 `Suspended{Interrupted{cause}}` 折成 `Stopped{Interrupted{cause 去掉 message}}`。阶段是 `Stopped{Budget}` 或 `Stopped{Interrupted}` 时，`epoch` 一定等于让它停下的那条 `Suspended` 的 seq（参考模型查这一条）。理由：擦除是原地换内容（3.11），状态里留着出错文字，正在跑的会话内存里的状态就会和重放出来的不一样。
- 调用只有三个状态：`Pending`（没开始）、`Running`（落了 `ToolStarted`、没结果）、`Done`。
- `owed`（欠一次模型调用）= `last_inbound > last_upto` 或 `last_result > last_msg`。
- `resting(state)` = 批没收尾 → `Exec`；否则 `owed` → `Model`；否则 `Idle`。
- 对外状态（`status(state)`，`status.rs`）只看阶段：

| 阶段 | 对外状态 |
|---|---|
| `Idle` | `Idle` |
| `Model`、`Exec` | `Running` |
| `AwaitApproval{susp_seq}` | `Suspended{Approval{of = susp_seq}}` |
| `Stopped{Paused}` | `Suspended{Paused}` |
| `Stopped{Budget{kind}}` | `Suspended{Budget{kind}}` |
| `Stopped{Interrupted{cause}}` | `Interrupted{cause, of = epoch}` |
| `Ended` | `Ended` |

- `Stopped{Paused}` 时可能还有在途的模型调用或工具（T9），对外状态照样是 `Suspended{Paused}`。在途的事收完没有，由 RT7 的 `Settled` 管；命令行等到 `Settled` 才按这张表和退出码表退出（C1、RT7）。

evolve 表（spec 里照这张写成完整的表）：

| 事件 | 状态变化 |
|---|---|
| SessionStarted | 填 session、names、limits；`phase=Idle`；`epoch=seq` |
| Inbound | `last_inbound=seq`；记 `request_id`；`phase` 是 `Idle` 就变 `Model` |
| AssistantMessage | `steps+=1`；`last_msg=seq`；`last_upto=upto`；`compacted_this_step=false`；有 `ToolCall` 块就开一批（都 `Pending`）；没有工具调用且 `last_inbound ≤ upto` 就把 seq 加进 `cuts`；`phase` 是 `Model` 就变 `resting()`，是 `Stopped` 就不动 |
| ToolStarted | 该调用 `Running` |
| ToolResult | 该调用 `Done`；`last_result=seq`；这一批全 `Done` 就收尾（`batch=None`），且 `last_inbound ≤ last_upto` 时把 seq 加进 `cuts`；`phase` 是 `Exec` 且批已收尾就变 `Model` |
| Suspended{Approval} | `phase=AwaitApproval{seq}`；记 `asks`；`epoch=seq`；`compacted_this_step=false` |
| Suspended{Paused} | `phase=Stopped{Paused}`；**不动 epoch** |
| Suspended{Budget}、Suspended{Interrupted} | `phase=Stopped{Budget{kind}}` 或 `phase=Stopped{Interrupted{cause 去掉 message}}`；`epoch=seq`；`compacted_this_step=false` |
| Resumed{Approval} | 批准的调用按批里的顺序记进 `approved`；清 `asks`；`epoch=seq`；`phase=Exec` |
| Resumed{Continue} | `epoch=seq`；`phase=resting()` |
| Resumed{Budget} | `limits` 换成新的；`epoch=seq`；`phase=resting()` |
| Compacted | `compacted_upto=upto`；`cuts` 只留大于 `upto` 的；`compacted_this_step=true` |
| Usage | `cost_micros += cost_micros` |
| Custom、Unknown | 只推进 `last_seq` |
| Ended | `phase=Ended` |

### 3.7 转移规则
- K1 `decide` 的写法：用一个小工具一边产生事件（分配 seq、填 `at_ms=now_ms`）一边在草稿状态上折叠 `evolve`；规则只读这份草稿状态。这样 `decide` 看到的和重放看到的永远一样。
  - 小工具叫 `Tx`（`tx.rs`）。`decide/mod.rs` 是真实现，只做分派（按输入种类交给一条规则）和分派之后的规则 U。每条规则的函数形状是 `fn(&mut Tx, <这个输入的各个字段>) -> Result<(), Reject>`；返回 `Err` 就整体拒绝，不产生任何事件。
- K2 **epoch**：最近一条“让在途的事作废”的事件的 seq。会改它的事件：`SessionStarted`、`Suspended`（`Paused` 除外）、`Resumed`（全部）。`Prepare`、`CallModel`、`Gate` 带着发出时的 epoch，回报原样带回，对不上就拒绝（`Stale`），不落事件。
- K3 `step()`（公共）：预算超了（`steps ≥ max_steps` 或 `cost_micros ≥ max_cost_micros`）落 `Suspended{Budget{kind}}`（两种都超，报 `Steps`）；没超发 `Prepare{epoch, force=false, cuts}`。预算在这里查，T2 压缩之后再查一次花费（T2.budget_cost）。一步 = 一条 `AssistantMessage`。
- K4 `advance()`（公共）：批没收尾时，有 `Running` 的就什么都不发（等它们回来），否则发 `Gate{epoch, 所有 Pending, approved}`（`approved` 是整个 `batch.approved`）；批已收尾时，`owed` 就 `step()`，否则回 `Idle`。
- T1 `Send`：`request_id` 见过，接受但不产生事件。否则落 `Inbound`。之前是 `Idle` 就接着 `step()`。别的阶段只落这一条。停着的时候来消息不会自己继续（R1-4），要调用方再发 `Resume{Continue}`（停在预算上是 `Resume{Budget}`，见 T12、T13）。
- T2 `Prepared`：`phase=Model` 且 epoch 对得上才收，否则 `Stale`。按这个顺序：
  1. 落 `Usage`（有的话）。
  2. 带了压缩结果但 `upto` 不在 `cuts` 里 → 落 `Suspended{Interrupted{Failed{Prepare, message}}}`，`message` 是 `compaction cut <upto> is not a legal cut`（`<upto>` 写十进制数）。到此为止。
  3. `force=true` 却没带压缩结果 → 落 `Suspended{Interrupted{Failed{ContextOverflow, message}}}`，`message` 是 `context overflow: compaction produced no result`。到此为止，不调模型。
  4. 落 `Compacted`（有的话）、注入的 `Inbound(origin=Extension)`。
  5. `limits.max_cost_micros` 是 `Some(m)` 且 `cost_micros >= m` → 落 `Suspended{Budget{Cost}}`，不发 `CallModel`（T2.budget_cost）；否则发 `CallModel{epoch, upto=此刻最后一条 seq}`。
  - 第 2、3 种情况下，注入的消息和压缩结果都丢掉。
- T2b `PrepareFailed`：`phase=Model` 且 epoch 对得上才收。先落 `Usage`（有的话），再落 `Suspended{Interrupted{Failed{Prepare, message}}}`。
- T3 `ModelDone`：epoch 对得上、`owed`、`phase` 是 `Model` 或 `Stopped{Paused}` 才收，否则 `Stale`。落 `AssistantMessage`（分配 CallId）和 `Usage`。之前是 `Stopped{Paused}`：到此为止。否则：有工具调用就发 `Gate{epoch, 全部调用, approved=[]}`；没有工具调用，`owed` 就 `step()`，否则回 `Idle`。
  - 有没有工具调用只看内容里有没有 `ToolCall` 块，和 `stop` 无关。`MaxTokens` 没有特例（N43）。被截断的参数 `raw` 有值，过闸门时是 `Invalid`，落 `ToolResult{Error}`。
- T4 `ModelFailed`：`phase=Model` 且 epoch 对得上才收，否则 `Stale`。先落 `Usage`（有的话）。`ContextOverflow` 且 `compacted_this_step=false`：发 `Prepare{epoch, force=true, cuts}`，不落别的。`ContextOverflow` 且已压缩过：落 `Interrupted{Failed{ContextOverflow}}`。`Cancelled`：落 `Interrupted{Cancelled}`。其余：落 `Interrupted{Failed{class, message}}`。重试是 Provider 的事。
- T5 `Gated`：`phase=Exec`、epoch 对得上、`outcomes` 正好覆盖当前所有 `Pending` 调用才收（对不上是 `Unexpected`）。“正好覆盖”= 调用的集合相等、没有重复；`outcomes` 的顺序不管，处理和落盘按批里的顺序。`Invalid` 落 `ToolResult{Error}`，`Deny` 落 `ToolResult{Denied}`。剩下的有一个 `Ask` 就落 `Suspended{Approval{asks}}`，什么都不开始。没有 `Ask`：按 W 取第一波，落 `ToolStarted`，发 `Exec`；其余的保持 `Pending`，等这一波完了再过闸门。一个都不剩就按 K4。
  - `ToolStarted.grant`：开始一个调用时，它在 `batch.approved` 里 → `by = Approval`；否则 `by = Rule`。两种情况 `reason` 都取 `Gated` 里这个调用的 `Allow{reason}`。是哪一次批准，从日志看：批准这个调用的那条 `Resumed{Approval{of, decisions}}`。`Approval` 不带 `of` 的理由：状态里的 `approved` 只有调用编号，为了把 `of` 抄进事件而往状态里再存一份，是把日志里已有的信息存两遍。
  - 内核自己造的结果的内容：`Invalid` → `Error` + `[Text(error)]`；`Deny` → `Denied` + `[Text(reason)]`；T6 的 `Reject{note}` → `Denied` + `[Text(note)]`，没 `note` 是 `[]`；T7 的 `Unknown{note}` → `[Text(note)]`；T10、T11、T14 造的 `Skipped`、`Unknown` → `[]`。
  - 闸门怎么汇总、批准过的调用怎么算，都在运行时的闸门执行器里（R11），内核 T5 不变。
- T6 `Resume{Approval}`：不在 `AwaitApproval` 是 `NotAwaitingApproval`；`of` 不等于当前 `susp_seq` 是 `StaleApproval`；`decisions` 没正好覆盖 `asks` 是 `BadDecisions`。落 `Resumed{Approval}`，被否的按批里的顺序落 `ToolResult{Denied}`。然后按 K4（还有 `Pending` 就带着 `approved` 再过闸门）。
- T7 `ToolDone`：该调用是 `Running` 才收，否则 `Stale`。落 `Usage{call}`（有的话，`call` 是这个调用的编号）和 `ToolResult`；先看阶段再落结果。`phase=Exec`：按 K4。停着的时候：只落结果，不发任何事。
- T8 撤回（见第 19 节 N39）。
- T9 `Cancel{Graceful}`：`phase` 是 `Model` 或 `Exec` 才收，落 `Suspended{Paused}`，不发任何事。在途的模型调用和工具照常跑完、照常记结果；`Prepared`、`Gated` 晚到会因为阶段不对被拒，继续时重做。`Idle`、`AwaitApproval` 是 `NothingRunning`；已停是 `AlreadyStopped`。
  - 代价：`Paused` 之后、模型还没回就 `Continue`，那次回答会因 epoch 变了作废，多花一次调用。作废的那次回答，用量照记（U）。
- T10 `Cancel{Now}`：`phase` 是 `Model`、`Exec` 或 `Stopped{Paused}` 才收。所有 `Pending` 调用落 `ToolResult{Skipped}`，落 `Suspended{Interrupted{Cancelled}}`，发 `Abort`。之后工具回来的结果照记（T7），模型、准备、闸门的回报因 epoch 作废，带的用量按 U 照记。别的阶段同 T9 的拒绝。
- T11 `Cancel{End}`：除 `Ended` 外都收。按批里的顺序，`Pending` 落 `Skipped`，`Running` 落 `Unknown`，落 `Ended`，发 `Abort`。之后任何输入都是 `Ended`。
- T12 `Resume{Continue}`：`Stopped{Paused}` 或 `Stopped{Interrupted}` 才收。落 `Resumed{Continue}`，按 K4。`Stopped{Budget}` 是 `NeedBudget`；`AwaitApproval` 和没停的是 `NothingToResume`。**没有“收尾没完就拒绝”**：还有在途的调用就等它们回来。
- T13 `Resume{Budget{limits}}`：只在 `Stopped{Budget}` 收（否则 `NothingToResume`）。新上限下 `steps ≥ max_steps` 或 `cost_micros ≥ max_cost_micros`，就是 `NeedBudget`，不落事件。否则落 `Resumed{Budget}`，按 K4。
- T14 `Recover`：每个 `Running` 调用落 `ToolResult{Unknown}`（任何阶段）。之前的阶段是 `Model` 或 `Exec` 就再落 `Suspended{Interrupted{Crashed}}`。别的不动。重复发不产生事件。`Ended` 之后的 `Recover` 是 `Ended`。是否自动继续由调用方定。
- T15 `CustomEmit`：除 `Ended` 外都落一条 `Custom`。
- T16 拒绝原因（封闭）：`Ended | StaleApproval | BadDecisions | NotAwaitingApproval | NothingToResume | NothingRunning | AlreadyStopped | NeedBudget | Stale | Unexpected`。被拒的输入不产生事件；过期的回报带用量时不算被拒，按 U 接受。spec 里给一张“11 种输入 × 6 个阶段”的全表，每格写走哪条规则或哪个拒绝原因，由参考模型生成；U 管到的格子写成“`Stale`；带用量走 U”。
  - 拒绝原因的检查顺序：先 `Ended`；再阶段（`Stale`）；再 epoch（`Stale`）；T3 再查 `owed`（`Stale`）；T5 最后查覆盖（`Unexpected`）；T6 依次 `NotAwaitingApproval`、`StaleApproval`、`BadDecisions`。
- U **过期回报的用量**（写在 `decide/mod.rs`，分派之后）：`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`ToolDone` 被规则以 `Stale` 拒绝，而它带着用量（`ModelDone` 一定带；别的是 `Some`）→ 改为接受：只落一条 `Usage`（`ToolDone` 的带 `call`），不发任何事，阶段和 epoch 不动。别的拒绝原因（含 `Ended`）不变。理由：预算是安全上限，少记就会超支；子会话的预算也按父会话已花的算（P2-A）。
- W **分波**：按模型给的顺序，从这次 `Gated` 里放行的调用中取尽量长的一段互不冲突的作为一波。**每一波开始前都过一次闸门**；`approved` 里的调用，钩子 2 汇总是 `Ask` 就按放行算（不管是哪个扩展问的），汇总是 `Deny` 仍是拒绝；算法见 R11。`before_tool` 钩子要能被重复调用、不带副作用。
  - 函数（`wave.rs`）：`wave(calls: &[Concurrency]) -> usize` 返回第一波的长度；`conflicts(a: &Concurrency, b: &Concurrency) -> bool` 是下面的冲突规则。
  - 冲突规则（不变）：`Exclusive` 和谁都冲突；两个 `Keyed{key}` 的 `key` 相同才冲突；`Shared` 和谁都不冲突。Phase 1 的工具只报 `Shared` 和 `Exclusive`。

### 3.8 视图（发给模型的那串消息）
函数（`view.rs`）：`view(log: &[Event], upto: Seq) -> Vec<ViewEntry<'_>>`，算出截到 `upto`（含）的视图。`ViewEntry` 只有四种：`Summary`、`Inbound`、`Assistant`、`ToolResult`。
- 入参约定：`log` 是按 seq 升序、中间不缺的一段事件：或者从 seq 1 起；或者是一段后缀，它的第一条的 seq 不大于 `k + 1`，`k` 是这段里 seq 不超过 `upto` 的最后一条 `Compacted` 的 `upto`（这条 `Compacted` 必须在这段里）。段里没有 seq 不超过 `upto` 的 `Compacted` 时，这段必须从 seq 1 起。两种给法算出的视图相同：`view` 只读 seq 大于 `k` 的事件和这条 `Compacted` 本身（VW1）。实现不许把下标当 seq 用（`log[i].seq` 不一定是 `i + 1`）。`view` 不检查这一条（它没有出错的出口）；给错是调用方的错。Phase 1、2 的运行时一直给从 seq 1 起的整段。
  - 向量不加条数，运行器 `run_view_vectors` 另守一条：每条向量先用整段日志算一遍。`given` 里有 seq 不超过 `upto` 的 `Compacted` 时，再用后缀算一遍：后缀从 seq 等于 `k + 1` 的那条起（`k` 是最后一条这样的 `Compacted` 的 `upto`）。两遍都必须等于 `expect_view`。
  - 理由：参考模型的 `view` 本来就只读压缩边界之后的事件，放宽不改任何结果。趁 `view` 还没写就把约定定准，Phase 3 做长会话时内核不用动（P3-1）。
- VW1 从最近一次 `Compacted` 开始：先是摘要，再是 `upto` 之后的事件。
- VW2 `Inbound` 是用户一侧的消息，带着 `origin`；怎么把“外部内容”“触发”标出来由 Provider 层按固定写法做。
- VW3 每条带工具调用的助手消息后面紧跟每个调用一条结果，按调用顺序排，不按完成顺序。
- VW4 对任何 `upto` 都有定义。对每条助手消息 A，记 `end(A)` = A 那一批工具调用在 `log[..=upto]` 里最后一条结果的 seq；A 没有工具调用，或一条结果都还没有，`end(A) = A.seq`。seq 落在 `(A.upto, end(A)]` 里的 `Inbound`，按 seq 顺序排在 A 整块的后面；A 整块 = A 和它在 `log[..=upto]` 里已有的全部结果（结果按 VW3 的调用顺序排，所以整块的最后一项不一定是 seq 为 `end(A)` 的那条）。别的 `Inbound` 留在原位。例：日志 `1 SessionStarted, 2 Inbound, 3 助手消息(调用 c0、c1；upto=2), 4 Usage, 5 Inbound, 6 ToolResult(c1), 7 ToolStarted(c0), 8 ToolResult(c0)`，`upto=8` → `Inbound 2，助手消息 3，c0 的结果（seq 8），c1 的结果（seq 6），Inbound 5`。内核只在一批结果都齐了之后才调模型，“一批还没完”只在测试和界面里出现。参考模型的写法和这条在“一批已收尾”“一批没收尾”两种视图上排出来的都一样，模型的 README 写明这一点，不用改实现。
- VW5 `ToolStarted`、`Suspended`、`Resumed`、`Usage`、`Custom`、`SessionStarted`、`Ended` 不进视图。
- VW6 `Ref` 和 `Gone` 原样留在视图里，由运行时在发之前换成内容或占位话。占位话按原因固定，一共四句：`Redacted` → `[content removed by a filter]`；`NotKept` → `[content was too large to keep]`；`Erased` → `[content erased at the user's request]`；`Withdrawn` → `[content withdrawn by its source]`。非 `Ok` 的工具结果，运行时在同一层另加一行固定的话（4.5 第 4 步），也不落盘。
- VW7 每次调模型发出去的视图，等于上一次发出去的视图加上中间新增的内容（压缩那一次除外）。
- VW8 改过的参数（`Approve{edited_args}`）不改 `ToolCall` 块。写入时机在落盘前：运行时给一个改过参数的调用造 `ToolDone` 时，加一句 `[The approver changed the arguments to: <json>]`，三种结果都加：`Ok`、`Error` 在 `content` 最前面加一个 `Text` 块；`Unknown{note}` 没有内容字段，加在 `note` 最前面，后面跟一个换行再接原来的说明（原来的说明是空的就只有这一句）。`<json>` 是 `serde_json::to_string` 的紧凑写法，键按字典序（`serde_json` 默认的映射是有序的；运行时的测试用一个多键的参数逐字比）。内核自己造的结果（`Denied`、`Skipped`、`Unknown`，以及 `Invalid` 变成的 `Error`）不加：内核的状态里不放参数（参数在日志里），造不出这一句。已知的缺口：立刻停、结束、崩溃恢复落下的 `Unknown`，以及批准人改完参数后被闸门判成不合法或拒绝的调用，模型看不到“参数被改过”；这几种情况下一步都有人在场（叫停的人、恢复后决定要不要继续的人、下一次批准的人），重试也还要过闸门，所以只是少一句说明，不是安全问题。视图只借用日志，不造句子。
- 给模型看的固定句子、系统自己写进事件的文字（内核写的 T2 那两句、运行时写的 VW8 那句）、运行时发给调用方的固定提示（R16 重试那句），一律英文，逐字写在 spec 里，测试逐字比；spec `12-errors.md` 汇总成一张表。

### 3.9 截断和预算
- 截断函数放在内核包（`agent-kernel/src/truncate.rs`，纯函数 `truncate(text, limits, mode) -> Truncated`；截断方式 `TruncateMode` 是封闭集合，只有 `HeadTail` 一种），由运行时的 `ingest.rs` 在落盘前调用（summary 压缩器给压缩模型的那份消息里，工具结果也用它截短，上限写死 100 行、4096 字节，见 `10-std-extensions.md#compact-summary` 第 4 步）。`decide`、`evolve` 仍不读内容。这是恢复用户 12-09 定的“截断放进内核”（撤回 N35，见 N48）。上限是配置 `[limits]` 的 `tool_output_max_lines`（默认 2000）和 `tool_output_max_bytes`（默认 51200），对应 `TruncateLimits` 的 `max_lines`、`max_bytes`（键表见第 9 节 SEC12）；留头留尾，中间放一句固定的说明。全文存成内容块，日志里是“截断后的文字 + 指向全文的 `Ref`”。模型要看全文，用 read 工具读 `blob:<hash>`。
- 截断的测试期望也由参考模型生成：截断并进了参考模型（`model/` 里的函数，照 spec 的步骤另写了一遍，spec 的 15 个例子和任务卡的 12 个用例全部对上），由 `gen_vectors.py` 生成 `vectors/truncate.json`（54 条）；`view.json` 里视图 VW6、VW7、VW8 的 10 条也由它生成。两个文件归同一张骨架卡（P0-5），运行器 `run_truncate_vectors`。截断那张卡的用例和 `03-kernel-view.md` 的例子引用生成的向量。理由：别的规则的例子都是机器生成的，这两处原来是手算的，是全仓库唯一没有机器来源的测试期望。
  - 两个字面读法就此定下，不改算法：`max_lines = 1` 时没有头部（头部的字节额度不用）；`\r` 当普通字节（切点可以落在 `\r` 和 `\n` 之间）。
- 预算两种：步数、花费。在 `step()`（K3）里查，花费还在 T2 压缩之后再查一次（T2.budget_cost）。

### 3.10 不变量（模拟测试逐条查）
- I1 没有落盘的 `ToolStarted` 就没有执行。
- I2 一个调用最多开始一次。
- I3 恢复之后，每个已开始没结果的调用恰好有一条 `Unknown`，而且不重跑。
- I4 一次批准只生效一次；旧的 `susp_seq` 无效。
- I5 增量折叠的状态 = 从头重放的状态；`decide` 只是（状态、输入、时间）的函数。
- I6 把所有内容换成占位符，状态不变。没有例外：状态里不放出错文字（3.6）；参考模型查 I6 时不排除任何字段。
- I7 每次调模型发出去的视图，等于上一次发出去的视图加上中间新增的内容（压缩那一次除外）。这条是对同一份日志说的，对擦过内容的日志照样成立，不加例外（擦除对视图的影响见 3.11）。
- I8 seq 连续。
- I9 下一次调模型之前，上一条助手消息里的每个工具调用恰好有一条结果。
- I10 落了 `Suspended` 或 `Ended` 之后、对应的 `Resumed` 之前，不发新的 `Prepare`、`CallModel`、`Gate`、`Exec`（`Abort` 不算，它是叫停在途的；`Paused` 时已经在途的照常收尾）。
- I11 `Compacted.upto` 一定是当时的合法切点。
- I12 发给模型的视图不以助手消息结尾，也没有“有调用没结果”的助手消息。
- I13 不卡死：没有死锁；任何可达状态，不再给调用方的输入、只等在途的回报时，设了步数上限就在有限步内停稳；只设花费上限时，只有每一步都记到正的花费才保证停稳；两个都没设时，停不停取决于模型。停稳分两类：好状态（`Idle`、等批准、`Stopped{Budget}`、`Stopped{Interrupted{Failed}}`、`Ended`）和被叫停的状态（`Stopped{Paused}`、`Stopped{Interrupted{Cancelled}}`、`Stopped{Interrupted{Crashed}}`）。没有 `Cancel`、没有崩溃的运行只会停在好状态；被叫停的状态再给一个 `Resume{Continue}`，只等回报又能走到好状态。
  - 边界：参考模型的穷举里，被状态数上限截住的状态没展开过。v2.1 加一项抽样检查：从被截住的状态里按固定种子抽一批，只让在途的事按“正常结果”回来、不再发调用方输入，看能不能有限步内停稳；停在被叫停的状态的再给一个 `Resume{Continue}`，只等回报，看能不能走到好状态；抽多少、覆盖到哪一层，写进模型的 README。
- I14 会话没 `Ended` 时，每个带用量的回报恰好落一条 `Usage`（U）。两种情况记不到：`Ended` 之后才回来的；进程崩溃时还在途的。

### 3.11 兼容
- 读的时候：不认识的字段忽略；不认识的事件种类和块种类留成 `Unknown`，原样带着（S5）。版本闸见 S6。
- **结构只追加**：能擦除的 Store（Phase 3）可以把某条事件里的内容原地换成 `Gone{Erased|Withdrawn}`，结构不动（事件条数、序号、种类、调用编号、状态字段都不变）；I6 保证状态不变。jsonl Store 不支持擦除。“内容”指：各种块的正文、`ToolCall.args` 和 `raw`、`Thinking`、`Opaque.data`、`Compacted.summary`、`Custom.data`、出错信息。因此不预留“以后可能用”的字段，也不放 `extra` 口袋，要用的时候再加。
- 擦除和收回对重放、视图的影响（Phase 3）：
  - 不加新的事件种类（11 种不变），也不加“内容被收回”的占位事件：状态不依赖内容（I6），重放 `decide`、`evolve` 的结果和擦之前完全一样；“内容没了”的记号就是 `Gone` 块。
  - `view` 是日志的纯函数：日志里的内容换了，算出来的视图里就是 VW6 的占位话。I7 对换过内容的日志照样成立；变的只是这一次发给模型的前缀和上次发的不一样，厂商的缓存失效一次。
  - 派生内容按 P3-10：来源被擦，引用它的摘要和记忆条目一起换成 `Gone`；下一次调模型前压缩器重做摘要，落一条新的 `Compacted`。
  - “模型当时看到了什么”：擦过的内容按设计还原不出来，还原出来是占位话。
  - 测试：Phase 0–2 的 golden 日志不含擦除。内核测试里有一条覆盖 I6 的性质测试：把每条 golden 日志里的全部内容换成 `Gone`，`evolve` 折出来的状态不变，`decide` 的结果不变。Phase 3 第 18 步给数据库 Store 加测试：擦除前后状态相同、视图里出现占位话、派生内容失效。
  - 审计：谁在什么时候按哪个标签擦了哪些会话，记在宿主自己的库里，不进会话日志。
- 每次动约定：改 spec、往 `tests/data/golden/` 加一份旧日志。给已有枚举加变体要把版本号加一；加可选字段不用（S6）。
- 内核在门槛 G1 之后不计划再改。Phase 2 只给 `SessionStarted` 加 `parent` 字段（`#[serde(default)]`，内核不碰）；并行键和 `request_id` 去重已经在 Phase 1 的内核里（N31）。Phase 3 结束才冻结。

## 4 运行时（agent-runtime）

### 4.1 六个接口（都是 trait 对象）
```rust
#[async_trait] pub trait Provider: Send + Sync {
    async fn stream(&self, req: ModelRequest, cancel: CancelToken) -> Result<ModelResponse, ModelError>;  // 增量的出口在 req 里（R1）
}
#[async_trait] pub trait Env: Send + Sync {
    fn root(&self) -> &Path;
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError>;  // 返回规范路径；出了根目录就报错，除非是只读根且 access=Read（R14）
    async fn exec(&self, spec: ExecSpec, out: OutputSink, cancel: CancelToken) -> Result<ExecStatus, EnvError>;  // OutputSink 是具体类型，按值传（R1）
    // 下面四个文件方法也没有默认实现：每个 Env 都要自己写（R1）
    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError>;
    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError>;
    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError>;
    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError>;
}
#[async_trait] pub trait Store: Send + Sync {
    async fn create(&self, id: &SessionId) -> Result<(), StoreError>;
    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError>;          // 一个会话一个写入者
    async fn append(&self, id: &SessionId, expected: Seq, batch: &[Event]) -> Result<(), StoreError>;  // 整批要么都在要么都不在；约定见 R13
    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError>;
    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError>;
    async fn put_blob(&self, id: &SessionId, bytes: &[u8], meta: BlobMeta) -> Result<BlobRef, StoreError>;  // 内容块按会话放（D1）
    async fn get_blob(&self, id: &SessionId, r: &BlobRef, range: Option<Range<u64>>) -> Result<BlobRead, StoreError>; // Bytes | Gone(reason)
}
#[async_trait] pub trait Tool: Send + Sync {
    fn spec(&self) -> ToolSpec;                                          // 名字、说明、参数的 JSON Schema、annotations
    fn inspect(&self, args: &Json) -> Result<CallInfo, String>;          // 纯函数；Err = 参数不合法
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome;        // ToolOutcome = Ok{content, labels} | Error{content} | Unknown{note}
}
#[async_trait] pub trait Extension: Send + Sync {
    fn name(&self) -> &str;
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> { /* 默认：什么都不交 */ }          // 装配时交出：工具、系统提示词的一段
    async fn before_model(&self, ctx: &HookCtx) -> Result<Vec<InboundDraft>, ExtError> { /* 默认：不注入 */ } // 钩子 1：每轮注入
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> { /* 默认：Ok(Allow) */ } // 钩子 2：Allow | Ask | Deny
    async fn before_persist(&self, ctx: &HookCtx, src: ContentSource, content: Vec<Block>) -> Result<Vec<Block>, ExtError> { /* 默认：Ok(原样返回) */ } // 钩子 3：只能删或遮
    async fn on_event(&self, ctx: &HookCtx, event: &Event) -> Result<(), ExtError> { /* 默认：Ok(()) */ }               // 钩子 4：只看
}
#[async_trait] pub trait Compactor: Send + Sync {
    async fn maybe_compact(&self, ctx: &CompactCtx) -> Result<Option<CompactionDraft>, CompactError>;  // force 在 ctx 里（R21）
}
```
- R1 六个接口都用 `async-trait 0.1.92`。接口方法的参数里不出现生命周期：上下文结构（`ToolCtx`、`HookCtx`、`AssembleCtx`、`CompactCtx`）都是自己持有数据的、可克隆的（里面是 `Arc`），标 `#[non_exhaustive]`。意思是“类型上没有生命周期参数”，不是“禁止引用”：`ToolCtx` 按值传（R3）；`&HookCtx`、`&AssembleCtx`、`&CompactCtx` 可以按引用传。
  - 所有接口里的出口（进度出口 `ToolCtx.progress`、Provider 交增量的出口、`Env::exec` 交进程输出的出口）都不是 `&dyn` 接口，是运行时自己的具体类型（里面包一个 tokio 的发送端），可克隆，`Send + Sync + 'static`，按值传：进度出口放在 `ToolCtx` 里，增量出口放在 Provider 的请求（`ModelRequest`）里，进程输出的出口是 `exec` 的参数。接口方法的参数里不出现 `&dyn`。骨架和这条不一致的，改骨架。
  - 出口的语义：`DeltaSink`（模型增量）、`ProgressSink`（工具进度）可以丢，接收方慢了就丢（出口满了丢最旧的），不等，不阻塞工具。`OutputSink`（`Env::exec` 的输出）不丢，满了就等（有背压）；公开构造函数 `OutputSink::channel(capacity) -> (OutputSink, OutputReceiver)`，工具和 MCP 客户端自己建；`OutputSink::output` 是 `async`，参数是 `Vec<u8>`（有背压就得等，不能跨等待借用）；`OutputStream`（`Stdout | Stderr`）只表示是哪一路输出，不是接收端；bash 工具自己把读到的片段转给 `ProgressSink`。事件不能丢。理由：MCP 走 stdio，一个字节都不能丢；界面上的进度丢几条没关系。
  - 这些带函数体的具体类型放在 `agent-runtime/src/handles.rs`：`DeltaSink`、`DeltaReceiver`、`OutputSink`、`OutputReceiver`、`ProgressSink`、`ProgressReceiver`、`Blobs`（本会话的内容块口，R3）、`Emitter`、`CancelToken`、`CancelSource`、`ModelCaller`（R21）、运行时句柄 `RuntimeHandle`（R3 的 `rt`），以及 `impl ToolCtx { add_usage }`；另有会话编号的检查函数 `is_session_id`（G12）。三种出口各有一个 `channel(容量)` 构造函数，返回出口和它的接收端。`handles.rs` 在交付的骨架里就是真实现、冻结（X2）：要真运行时才能做的事，经包内私有的接口转过去，真运行时那一侧的实现留在归卡的文件里。`traits.rs` 只留 6 个 trait、纯数据类型、trait 里真实的默认实现。`lib.rs` 里 `pub use` 出来，对外路径不变。
  - `Env` 的七个方法都必须实现，没有默认实现。四个文件方法（`read`、`write`、`metadata`、`read_dir`）的约定每个实现都一样，其中 `write` 要把缺的上级目录建好（`write` 工具靠它，`Env` 没有单独的建目录方法）。本地的四个函数放在 `agent-std/src/env/local_files.rs`：`read(path, range)`、`write(path, bytes)`、`metadata(path)`、`read_dir(path)`，都是 `pub(crate) async fn`；`LocalEnv` 的四个方法各一行转调。`write` 先建目录、写临时文件、落盘、保住原来的权限、改名、同步目录。要本地行为的 Env 自己包一个 `LocalEnv` 转调。理由：默认实现以进程自己的身份读写本机磁盘。远程或沙箱的 Env 少重写一个方法也编得过，然后悄悄读写宿主的盘。改成必须实现，漏写就编不过。
  - `EnvError` 给模型看的文字只有一个出处：它的 `Display`（六句，原文在 `05-runtime-driver.md` 的闸门一节）。闸门和所有工具都用它；要补上下文写成“上下文: 原文”，不另写一套。
  - `Env::exec` 的参数 `ExecSpec` 用 `command: ExecCommand` 说起什么，封闭的两种：`Program{program, args}`（直接起程序，不经 shell，参数原样交给程序；MCP 服务、技能脚本用）和 `Shell{command}`（把一行命令交给这个环境的 shell 跑；bash 工具用）。用哪个 shell、程序怎么找，只有 Env 自己知道（STD2）：工具不自己写“程序是 bash”，远程环境用它那边的 shell。只有 `Shell` 命令会改 Env 记住的目录（D12）。六个接口、Env 的方法数不变；`ExecSpec` 的其余字段以骨架为准（4.2）。
  - 以后给这六个接口加方法，一律带默认实现（默认做最保守的事：不交、放行、答“不支持”）。理由：Phase 2 起包可以是一个带 `register` 的 crate（5.4、G9），接口加了没有默认实现的方法，别人写的实现全部编不过。`Env` 现有的七个方法没有默认实现是有意的（每个 Env 自己定文件行为），不在此列；`Extension` 的五个方法本来就都有默认实现（R5）。
- R21 压缩器怎么拿到切点：`CompactCtx` 带 `cuts: Vec<Seq>`（内核在 `Prepare` 里给的合法切点，升序）、`force`、当前视图和用量。用量 = 从日志末尾往前找到的第一条 `call` 为 `None` 的 `Usage` 事件的内容；往前找的路上先碰到 `Compacted` 就停，算没有（`None`）；找不到也是 `None`。理由：最后一次压缩之前的用量说的是压缩前的上下文（紧挨在 `Compacted` 前面的那条还是压缩器自己那次调用的用量，T2 先落 `Usage` 再落 `Compacted`），拿它判断会让刚压过的会话再压一次；这样找，在整段日志和最后一次压缩边界之后的后缀上结果一样（P3-1 的长会话）。压缩器返回的 `upto` 必须是 `cuts` 里的一个；不是的话内核按 T2 第 2 步落 `Suspended{Interrupted{Failed{Prepare, message}}}`。`cuts` 为空时压缩器必须返回“不压”。`force` 放进 `CompactCtx`，不单独传。
  - `CompactCtx` 另带 `model: ModelCaller`。`ModelCaller`（`handles.rs`）一个方法：`async fn call(&self, model: Option<&str>, system: String, messages: Vec<ModelMessage>) -> Result<ModelResponse, ModelError>`；`model = None` 用会话当前的模型条目；不带工具；密钥、取消、条目查找都由运行时在里面做。summary 压缩器用它调 `[roles] small`（STD6）。压缩花的用量放进 `CompactionDraft.usage`；压缩器出错时，出错之前已经花掉的用量放在 `CompactError.usage`（没花是 `None`），运行时把它放进 `PrepareFailed.usage`（I14）。
- R2 `Tool`：`spec`、`inspect`、`run(ctx, args) -> ToolOutcome`。`ToolOutcome` = `Ok{content, labels} | Error{content} | Unknown{note}`。工具要报用量（子 agent）用 `ctx.add_usage(usage)`，任何结果都能带。`add_usage` 可以调多次，运行时加总成一条：token 数和 `cost_micros` 相加，`model`、`served_by`、`context_used`、`context_window` 取最后一次的。`ToolCtx` 为此带一个不公开的字段。
- R3 `ToolCtx` 有（字段名见 RT6，两处是同一份清单）：会话和调用编号（`session`、`call`）、`env`、内容块口 `blobs`（类型 `Blobs`，D1、RT9：`get` 只读本会话日志里引用过的内容块，read 工具读 `blob:<hash>` 用；`put` 存一个内容块到本会话，产生图片或别的二进制的工具先 `put`，再在结果里引用）、取消信号 `cancel`（运行时自己的小类型，包一个 `tokio::sync::watch`，不引 tokio-util）、进度出口 `progress`、`emit`（发 `CustomEmit`）、运行时句柄 `rt`。句柄只有：`start`、`open`、`send`、`continue_`、`cancel`、`subscribe`、`status`。**没有批准、没有加预算。**
- R4 `HookCtx` 有：会话编号、只读状态、`env`。**没有运行时句柄**（钩子在驱动循环里同步等，调 `send` 会互相等死）。进程内“循环工程”的接缝改成：以后给 `Extension` 加一个带默认实现的方法（例如“要停稳时”），现在不做。
- R5 `Extension` 的五个方法都有默认实现（什么都不做 / 放行 / 原样返回）。钩子 3（`before_persist`）留在 Phase 1。
- R6 钩子顺序：按配置里列的顺序（记在第一条事件的 `names.extensions`）。钩子 1 的产出按顺序拼接；钩子 2 按顺序调、取最严（`Deny > Ask > Allow`），出现 `Deny` 就不再往后调（R11）；钩子 3 按顺序串起来；钩子 4 按顺序逐个调。扩展不能改参数：钩子 2 的返回值只有放行、询问、拒绝，没有参数；能改参数的只有批准人（`edited_args`）。
- R7 钩子超时默认 30 秒，可在 `[ext.名字] timeout_ms` 改。四个钩子和 `assemble` 都返回 `Result`，有意的失败走 `Err(ExtError)`。“出错”指三种情况，处理一样：返回 `Err`、这次调用 panic（R10）、超时。出错时：钩子 2 算 `Deny`；钩子 1 和压缩器 → `PrepareFailed`（压缩器已经花了钱、之后钩子 1 失败的，把压缩的用量放进 `PrepareFailed.usage`；压缩器自己出错时，出错之前已经花掉的用量在 `CompactError.usage` 里，也放进 `PrepareFailed.usage`，R21）；钩子 3 在工具输出上 → 这次调用记 `ToolResult{Error, "output withheld"}`，这一轮不停；钩子 3 在 `send` 上 → 这次 `send` 失败，什么都不落；钩子 4 → 记一条 `Custom{owner="runtime", kind="hook_failed"}`，忽略（钩子 4 在处理这条 `hook_failed` 事件时再出错，不再记新的 `hook_failed`，只写诊断出口 RT1；理由：否则一个总出错的扩展会让日志无限增长）；`assemble` → 装配失败，会话不开始，报出是哪个扩展和错误原文。 <!-- elision-ok -->
- 运行时自己落的 `Custom` 事件：`owner = "runtime"`，`kind` 是封闭清单，写在 spec `05-runtime-driver.md`，加新的 `kind` 要改这份清单。Phase 1 有三个：`assembly`（装配记录，4.4）、`model_switch`（中途换模型的记录，N22）、`hook_failed`（钩子出错）；三个名字的常量放在 agent-runtime。`hook_failed` 的 `data = { "ext": 扩展名, "hook": 方法名, "message": 错误文字 }`。`runtime`、`kernel` 两个名字保留，扩展不许叫这两个名字。
- R12 `Usage` 口径：`input_tokens` 只算不走缓存的；`cache_read`、`cache_write` 单列；`output_tokens` 含思考。花费由 Provider 按 `served_by` 对应的模型条目的价格算，找不到用请求的条目。
- R13 Store 约定：`append(session, expected, batch)`，`expected` = 日志里最后一条的 seq（空日志是 0），要求 `batch[0].seq == expected + 1` 且连续，否则 `Conflict`。调用 `append` 之前必须拿着这个会话的 `WriterLock`（RT11）；没拿着就调，接口上行为不保证（jsonl Store 的做法定死：返回 `Locked`、什么都不写；内存里的测试替身照常追加，见第 6 节 STD3）。任何一次 append 失败，这个会话立刻停（驱动循环退出，按 RT11 的顺序收尾，订阅流收到 `Err(Stopped)`），只能重新 `open`（走 `Recover`）。
- R14 `Env` 不降级：指定的 Env 起不来，会话就不开。本地 Env 找不到 shell 也算起不来（`EnvError::Unavailable`，STD2），不管权限档里有没有 bash 工具；Windows 上会话的根目录或只读根不在本机盘符下也算（G7）。组合靠一个 Env 包另一个。`Env::resolve(path, access)` 返回规范路径；出了根目录就报错，除非是只读根（见 G5）且 `access=Read`；只读根放在根目录里面时只读根优先，对它的写一律回 `ReadOnly`（可信的配置目录靠这一条挡住写文件的工具，第 9 节 SEC1）。子会话的只读根沿用父会话的那一份（运行时把会话的只读根放进 `AssembleCtx.ro_roots`，4.4 R17、P2-A）。本地 Env 的完整顺序见 STD2。
  - 路径检查（G4、G5、read、write、edit）一律对解析后的真实路径做：先 realpath，再看它在不在允许的根下面；根本身也先 realpath。允许的根 = 工作目录加 `ro_roots`（只读）。符号链接可以走：只看解析后的真实路径在不在允许的根里（`Env::resolve`）；指到允许的根之外就拒绝，可信层的 skill 目录也一样。
  - 闸门里用规范路径（R11 第 1 步）：`inspect` 成功后，对 `CallInfo.paths` 的每一项按顺序调 `Env::resolve(path, access)`。有一项报错，这个调用就是 `Invalid`，文字是这种 `EnvError` 的固定英文原文（收进 `12-errors.md`）；都成功，就把 `path` 换成规范路径的文字（系统原生写法；规范路径不是合法 UTF-8 的也算 `Invalid`）。钩子 2 看到的、内核记下的、批准时给人看的，都是规范路径。参数被改过（`edited_args`）重新 `inspect` 之后，同样再做一遍。理由：用字面路径，同一个文件会因为写法不同算成两个（Phase 2 的 `Keyed{key}` 直接受益，P2-4）。Phase 1 就这么做，细节写在运行时的 spec `05-runtime-driver.md`。
  - 工具执行时自己再 `resolve` 一次（工具只经 Env 碰文件），出了根目录照样被挡住。挡不住的只有一种：批准的是根里的甲，执行前有人把路上的目录换成了链接，落到了根里的乙。Phase 1–2 不防这一种（已知限制，第 9 节）：权限是护栏不是沙箱，要挡住得靠 Phase 3 的沙箱用户和虚拟机。
- R19 runtime 的测试件放在 `testkit` feature 后面，只有内存里的假件：照脚本回答的假 Provider、照脚本回答的假工具、照计划答复或出错的假扩展、内存 Store（能照计划让第 n 次 `append` 出错）、假 Env（命令能挂到取消为止，能用别名模拟符号链接：别名指到根外面 → `Invalid`；指到根里面 → 放行，内核看到的是真实路径）、假时钟、Store 一致性测试套件。不含 HTTP。
  - 假件的脚本用完时 panic，消息是固定的英文。运行时会把这种 panic 接住（R10），所以光靠 panic 测试不一定失败：每个带脚本的假件都有 `remaining()`，测试结束时要断言脚本正好用完，或者断言调用次数。agent-std 的假模型服务器也有同名的 `remaining()`，另由 `stop()` 交一份汇总（STD7）。
  - Store 套件要在多线程的 tokio 运行时里跑（套件开头自己断言）：调用它的测试写 `#[tokio::test(flavor = "multi_thread", worker_threads = 2)]`。理由：抢锁那项检查在单线程运行时里其实是一个接一个跑的，查不出“先查后设”的锁。
  - `testkit/` 全部（含造上下文的 `ctx.rs` 和 `store_suite.rs`）在交付的骨架里就是真实现，冻结（X2）。要守住的性质：在只合了 Phase 0 的仓库里，测试经 testkit 造出来的上下文、出口和假件，怎么调用都不会走到 `todo!()`。所以任务卡的 `needs_real` 永远不用写 testkit、`handles.rs` 和 `guard.rs`（SP3）。testkit 的 `compact_ctx` 带 `model: ModelCaller`（R21）。为了这条性质没有例外，骨架里 `registry.rs` 的 `Table` 三个只读方法（`get`、`entry`、`names`）也是真的（testkit 给出的模型表是空表）；带规矩的 `add`、`overlay` 归注册表的卡。
  - 测试目标和 `testkit` 特性：两个自测在各自的 `Cargo.toml` 里声明 `[[test]]`、`required-features = ["testkit"]`（不带 feature 跑 `cargo test -p <包>` 时跳过；点名跑而没开 feature，cargo 直接报错）。任务卡写的测试文件不加 `cfg`、不进 `Cargo.toml`（自动发现）；用到测试件的卡，`red_cmd`、`green_cmd` 里凡是 `-p agent-runtime`、`-p agent-std` 的命令都带 `--features testkit`，忘了带是编译错误，不会假绿。不许用 `#![cfg(feature = "testkit")]` 包整个测试文件（忘了带 feature 会跑 0 个测试还显示通过）。CI 里两条自测点名各跑一次。
  - 自测（冻结资产）：`crates/agent-runtime/tests/testkit_selfcheck.rs`，每个假件、每个出口各走一遍，`MemStore` 跑一遍 Store 套件。
- RT1 构造运行时要给三样（不是名字表，是构造参数）：时钟、编号生成器、秘密来源 `Secrets`（N15）。默认的秘密来源读环境变量；Phase 3 换成保险箱。测试替身用假时钟和固定编号。
  - 三样必给，另有一样可选：诊断出口 `Diagnostics`（一个方法 `fn line(&self, text: &str)`；`RuntimeParts.diagnostics: Option<Arc<dyn Diagnostics>>`），和前三样同类，不进名字表；“6 个接口”不变。`--debug` 时命令行给一个写 stderr 的实现（第 7 节）。
- RT1b 模型请求带一个统一的“思考强度”档位（off、low、medium、high），各 Provider 按模型条目里的 `compat` 换成那一家的参数。
- RT2 钩子 3 管所有从外面进来的内容：`Inbound` 和 `ToolResult`（N6）。
- RT3 钩子出错或超时按 R7 处理（N28：一律从严）。
- RT4 几个闸门的结论取最严：`Deny > Ask > Allow`。扩展不能改参数。
- RT5 `HookCtx` 见 R4：能只读地看会话的状态，不带运行时句柄。
- RT6 `ToolCtx { session, call, env, blobs, cancel, progress, emit, rt }`，加方法 `add_usage(usage)`（R2、R3；和 R3 是同一份清单）。`cancel` 是 R3 说的取消信号（类型 `CancelToken`）。工具和扩展不许直接碰文件系统、不许直接起进程，只经 `env`：CI 的 grep 脚本查 `tools/`、`ext/` 两个目录里不许出现 `std::fs`、`tokio::fs`、`std::process`（clippy 配置管不到目录这一级，D10）。

### 4.2 七个调用
```rust
impl Runtime {
    pub async fn start(&self, cfg: SessionConfig) -> Result<Session, RuntimeError>;
    pub async fn open(&self, store: &str, id: &SessionId, over: Overrides) -> Result<Session, RuntimeError>;
    pub async fn list(&self, store: &str) -> Result<Vec<SessionMeta>, RuntimeError>;
}
impl Session {
    pub async fn send(&self, inbound: InboundDraft, request_id: Option<String>) -> Result<Seq, CallError>;
    pub async fn resume(&self, cause: ResumeCause) -> Result<Seq, CallError>;
    pub async fn cancel(&self, mode: CancelMode) -> Result<Seq, CallError>;
    pub fn subscribe(&self, from: Seq) -> UpdateStream;
    pub fn status(&self) -> Status;
}
```
- R15 七个调用不变：`start`、`open`、`list`、`send`、`resume`、`cancel`、`subscribe`。`status` 是只读查询，不算在七个里。主动关掉一个没结束的会话 Phase 1 不提供；Phase 2 在骨架 PR 里加 `close`（`Session` 上一个，运行时句柄上按编号一个；只加不改），和 `status` 一样不经过内核，不算在七个里（RT11、P2-A）。`Settled` 带对外状态 `Status`（3.3；`Interrupted` 带 `StopCause` 和 `of`，不带出错文字，要的话用 `subscribe(of)` 取那条事件）。`SessionConfig` 可以带调用方指定的会话编号。
  - `send`、`resume`、`cancel`（以及运行时句柄上对应的三个）返回 `Result<Seq, CallError>`：成功时给接受点（这个输入被接受那一刻日志里最后一条已落盘事件的 seq；怎么用它等结果见 RT8）。`CallError = Rejected(Reject) | Failed(RuntimeError)`。`Rejected` 是内核拒绝，什么都没落；`Failed` 是钩子 3 在 `send` 上失败（`Withheld{message}`，什么都没落）、会话已经停掉（R13）这类。
  - `start` 遇到编号已经在的会话不立刻报错：照常拿锁（被占是 `Locked`），拿到后读日志，空的（上次 `start` 做到一半进程没了，`SessionStarted` 还没落）当新会话接着开，不空才是 `Store(Exists{id})`。`open` 遇到空会话报 `Corrupt`。理由：不这样，崩在那一步的编号就永久不能用了，而自己定会话编号的调用方（工厂按任务编号开会话）会拿同一个编号重试。
  - `list` 返回 `SessionMeta { id, started_at_ms, root }`，`#[non_exhaustive]`；三项都取自第一条事件。
- `SessionConfig` 另带 `ro_roots`：可信层的 skill 目录、可信的配置目录和项目的 `.git`（清单和顺序见第 9 节 SEC1），作为只读根交给 Env，也原样放进各扩展的 `AssembleCtx.ro_roots`（`open` 时是 `Overrides.ro_roots`，同样；4.4 R17），由调用方按可信层算出，不记在日志里（G5）。`open()` 用 `SessionStarted.root` 重建 Env，`Overrides` 改不了根目录。
- `SessionConfig.ask`、`Overrides.ask`：类型 `AskMode = Suspend | Deny`（默认 `Suspend`），定义在 agent-runtime；不记在日志里，重新打开时重新给（和 `ro_roots` 一样）。闸门执行器第 4 步读它（R11）。agent-std 的 `Profile.ask` 用同一个类型，命令行把权限档里的值传进来（G6）。Phase 2 的子会话直接给 `Deny`（P2-A）。
- 下面这些形状以骨架为准，基线不另写：`EnvFactory`、`register(reg, cfg, session_dir)`、`RuntimeParts`、`RuntimeOptions.ext`、`LimitsSection` 的默认值、各构造函数带上它要执行的 `[limits]` 值、`ExecSpec` 除 `command` 以外的字段（`command` 见 4.1 R1）、`ExecStatus`、`WriterLock`、`UpdateStream::next` 的返回类型、`FakeTurn.echo_header`。`ModelRequest` 以骨架为准（带 `models`、`secrets`，以及运行时读好的图片字节 `images`，见 4.5 第 5 步），R12 不变。
- 命令和更新是内核 `agent-kernel/src/wire.rs` 里的类型（N60）：`Command`、`Update`、`Progress`，全部可序列化。库、命令行 `--json`、Phase 3 宿主接口共用；运行时从内核重新导出，不另定义。
  ```rust
  pub enum Command {                                              // 调用方的三种命令，可转成 Input
      Send { inbound: InboundDraft, request_id: Option<String> }, // → Input::Send（T1）
      Resume { cause: ResumeCause },                              // Continue | Approval{of, decisions} | Budget{limits} → Input::Resume（T6、T12、T13）
      Cancel { mode: CancelMode },                                // Graceful | Now | End → Input::Cancel（T9–T11）
  }
  pub enum Update { Event { event: Event }, Progress { progress: Progress }, Settled { status: Status }, Lagged { resume_from: Seq } }
  ```
- `Update`：`Event{event} | Progress{progress} | Settled{status} | Lagged{resume_from}`。`Progress` 不落盘：模型的增量、工具的输出片段、警告、扩展自己的进度（Phase 1 没有接口产生它，运行时不发）。
- R16 `Progress`（流式输出）不落盘、不过钩子 3。装配结果里任何一个扩展声明了 `redacts=true`，运行时就不发工具输出的 `Progress`（模型文字照发）。
  - 重试的提示：Provider 要重试时经增量出口报 `ModelDelta::Retry{attempt, class, delay_ms}`（STD1）。运行时做两件事：给诊断出口（RT1）写一行；发一条 `Progress::Warning`，原文 `model call failed (<class>); retrying in <秒，一位小数>s (attempt <n>)`，`<class>` 用 `FailClass` 序列化出来的名字。不落盘。理由：各种前端不开 `--debug` 也看得到“在重试”，不像卡死。
- RT7 `Settled`：运行时记一个标记“欠一条停稳通知”：任何输入被接受（命令、effect 的回报、扩展和工具的 `emit`、运行时自己的内部输入；不管它产没产生事件）就置成欠。驱动循环每处理完一封信（不管这封信是被接受还是被拒）都检查一次：欠着，而且这时停稳了（钩子 4 按 4.3 已经调完、信箱空、没有在跑的事），就把标记清掉并发一条 `Settled{当前状态}`。所以重复 `request_id` 的 `send`（T1：接受但不产生事件）之后也发；同一个状态的 `Settled` 可能连着出现，调用方把它当成“此刻停稳了”，不当成“状态变了”。被拒的输入自己不引出 `Settled`（它不置标记），但不妨碍补发之前欠下的那条：最后一个回报被接受时信箱里正排着一个会被拒的 `cancel`，那一刻信箱不空所以没发，`cancel` 被拒之后的这次检查把它补上；`Cancel{Now}` 之后回来的回报被内核拒掉（T4）时，也靠这次检查发出。一次性运行的调用方等它才退出。`Settled` 带对外状态（R15）。理由：工厂用同一个 `request_id` 重试时要能等到一条 `Settled`、拿到原来那次的结果，否则会一直等。
  - `start`、`open` 返回之前，第一步（落 `SessionStarted`，或 `Recover`）已经整个处理完，包括钩子 4 和那条 `Settled`（这时还没有订阅方，没人收到）；所以调用方“先 `subscribe`、再发命令、读到第一条 `Settled` 为止”不会读到早先留下的 `Settled`。`subscribe` 补完落盘事件之后不补发 `Settled`（RT8）。
- RT8 `subscribe(from)` 先补 `seq >= from` 的落盘事件（含 `from` 这一条；`from = 1` 表示从头），再接实时的。订阅方太慢就收到 `Lagged{resume_from}`：`resume_from` 就是下一次该传给 `subscribe` 的 `from`，原样传回去即可。订阅流另给两个只读的取值，都是登记这次订阅那一刻、同一时刻取的：`head()` 是那一刻日志里最后一条已落盘事件的 seq（这次补发的事件 seq 都不大于它，比它大的都发生在登记之后）；`settled()` 说那一刻会话是不是停稳的（RT7 的意思）：是就给 `Some(那一刻的对外状态)`，登记之前接受的输入该发的 `Settled` 都发过了，这个订阅之后收到的每条 `Settled` 都属于登记之后才被接受的输入；不是就给 `None`，这一轮停稳时的那条 `Settled` 一定会到这个订阅上（除非先收到 `Lagged`）。不用对外状态是不是 `Running` 来判断：给暂停着的会话发消息只是排队，状态一直是暂停，可停稳的 `Settled` 照样会发（RT7）。运行时的做法：`head`、“停稳没有”连同状态、广播的发送端放在同一把锁后面；接受一条输入时标成没停稳、发 `Settled` 时标回停稳，各自和对应的广播在同一个临界区里；`subscribe` 在同一把锁里读这两个值并登记接收端；被拒绝的输入不碰这个标记。用处：调用方按 `head()` 分开“补发的历史”和“新事件”（命令行续会话时只打印新的；Phase 2 的 `agent` 工具拿它当 `base`）；收到 `Lagged` 重新订阅后，先读到新的 `head()`，再看新的 `settled()`，是 `Some` 就已经停稳，是 `None` 就接着读到 `Settled`。驱动停了以后这两个值照同样的规矩取（快照还在）：停下时还欠着一条 `Settled` 就是 `None`，调用方接着读流会读到 `Stopped`，按出错处理；不许因为驱动停了就一律给 `Some`，那样一轮中途停下会被当成停稳。
  - 等一条命令的结果：`send`、`resume`、`cancel` 成功时返回接受点，就是这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内，因它落的 `hook_failed` 也算在内；一条没落就是原来的最后一条）。调用方记“见过的最大 seq”，取读到的事件的 seq 和这条订阅的 `head()` 里大的；见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才是这条命令的结果，之前读到的 `Settled` 丢掉。`Lagged` 重新订阅之后，新的 `head()` 一定不小于接受点，照上面先看 `settled()`。一次等待里又发了被接受的命令（收到停止信号时发的 `cancel`），接受点取大的。理由：`Settled` 不带归属，扩展在会话空闲时 `emit`、自己发的 `cancel`、Phase 3 的多个输入来源都会多出 `Settled`，只等“下一条”会把上一轮的当成这一轮的。没落事件的命令拿到的可能是它被接受之前的那条，但那时状态没变（状态只由事件决定），结果一样。命令行的 `Feed` 和 Phase 2 的 `agent` 工具都照这一条等。

### 4.3 驱动循环（一个会话一个任务，一个信箱）
```
loop {
    input = 信箱.recv()                       // 调用方的命令 + 各件事做完的回报
    step  = kernel::decide(&state, input, now)
    Rejected(r)               => 回复 r
    Accepted{events, effects} =>
        store.append(id, state.last_seq, &events)  // 先落盘；失败就停掉这个会话（R13）
        state = events.fold(state, evolve)
        发布(events)                          // 先订阅方（不等），再逐条等钩子 4
        for fx in effects { spawn(执行器(fx)) }   // 做完把回报丢回信箱；每个 effect 恰好回一个输入（R10）
}
```
- 发布的顺序：一批事件落盘、折叠之后，驱动循环按这个顺序做三件事：先发给订阅方（不等）；再逐条调钩子 4（按 seq；每条事件按配置顺序逐个扩展调，等它返回、出错或超时）；最后才起这一批的 effect。钩子 4 跑着的时候驱动循环不收别的输入，取消也要等它。这一批自己带的 `Abort` 例外，在发布之前执行；排在信箱里的取消命令仍然要等前面的钩子 4。
  - 保证：除 `Abort` 以外，任何 effect 开始时，它那一批和之前所有事件的钩子 4 都已经调完，所以扩展在钩子 1、2、3 里看到的自己的状态不会落后于日志（下面“看日志里有没有自己注入过的消息”靠的就是这一条）。理由：Phase 1–3 的钩子都在进程内（R17），调一次很快，不值得为它另开一条队列再加一道等待。
  - 代价：钩子 4 要快，慢事由扩展自己起任务；一个每次都超时的扩展会让每条事件多等一个时限（R7）。Phase 1 不做“连续超时就停用”。以后要改成不挡驱动循环，只要守住上面那条保证，接口和日志都不用动。
- R8 落盘前的顺序：钩子 3（遮盖）→ 截断 → 被截断的输出的完整版存成内容块 → 落事件。图片和别的二进制在这之前已由产生它的一方存成内容块（RT9）。
- R9 驱动循环拆开：`driver.rs` 只管循环、信箱、落盘、发布、中止、停稳；四个执行器各一个文件 `effects/{prepare,model,gate,exec}.rs`，每个是 `async fn(ctx, effect) -> Input`，可以不带内核单独测。
- `Prepare` 执行器里的顺序：先算要不要压缩（`force`，或超预算；超没超由压缩器按自己的阈值判断，STD6），要就跑压缩器；再按注册顺序跑钩子 1（`before_model`），钩子看到的是发 `Prepare` 时的状态，看不到压缩的结果和前面的钩子已经注入的内容（`HookCtx` 没有视图字段，R4；加这个字段第 11 节列为“先不做、位置留好”）。任何一步出错或超时 → `PrepareFailed`（R7），已经得到的压缩结果丢掉、不落日志，压缩的用量放进 `PrepareFailed.usage`。
  - 钩子 1 注入的消息以落盘为准：T2 的第 2、3 种情况会把注入的消息丢掉，所以扩展不要用内存里的标记记“已经注入过”，要看日志里有没有自己的 `Inbound(origin=Extension)`（钩子 4 会收到）。
- R10 运行时保证：每个发出去的 effect 恰好回一个输入，被中止的也回（模型可以回 `ModelDone`，也可以回 `ModelFailed{Cancelled}`，两种都因 epoch 作废，带的用量按 U 照记；工具回它自己的结果或 `Unknown`）。`Abort` 时先给工具发取消信号，等 `abort_grace_ms`（默认 2000），还没回就丢掉它、报 `Unknown`。
  - 接住 panic：运行时调用外来代码的每一处（工具的 `inspect` 和 `run`、四个钩子、`assemble`、压缩器、Provider 的 `stream`）都要接得住 panic，那次调用按出错算，会话不能挂住，effect 不能不回报。钩子和压缩器照 R7；`assemble` 照装配失败；工具 `run` 记 `Unknown`（副作用可能已经发生）；工具 `inspect` 记 `Invalid`（R11 第 1 步）；Provider 回 `ModelFailed{class=Invalid}`。各自的固定英文原文写在 spec `12-errors.md`。Store 的调用不单独包：它在驱动循环自己的任务里，Store panic 就是驱动任务 panic，按 RT11 的第二种退出处理（和 R13 的 append 失败走同一套收尾），这个会话的调用方得到 `Stopped`，只能重新 `open`。工作区的构建配置不许设 `panic = "abort"`（设了就接不住）。
  - 这件事只有一种做法：运行时里的 `guarded(call, limit)`（`guard.rs`，交付的骨架里就是真实现、冻结，配自测）。它单独开一个 tokio 任务跑这次调用，接住 panic，`limit` 到了就中止任务（用 tokio 的时间，测试能用暂停的时钟），返回的 future 被丢掉时里面的任务一起中止；失败分三种 `GuardFail`：`Panicked{message}`、`TimedOut`、`Cancelled`（只在 tokio 运行时关停时出现）。上面列的每一处都只经它调用外来代码；R7 的钩子超时用它的 `limit`；运行时不给工具 `run` 设时限，超时由工具自己管（STD4 的 bash、D4 的 MCP 调用）。驱动循环的循环体也跑在 `guarded(call, None)` 里（RT11）。Provider panic 记 `Invalid` 而不是 `Transient`：`FailClass` 是封闭的，没有“内部错误”一类，调用方按类别自动处理时，`Transient` 会让它反复重试一个确定性的 bug。
- R11 闸门执行器（`effects/gate.rs`）对每个调用按这个顺序算结果，四步都在运行时里，内核 T5 不变：
  1. 找不到工具，或参数不合法（不是合法 JSON，或工具的 `inspect` 报错）→ `Invalid`。助手消息的 `stop=MaxTokens` 且 `raw` 有值时，错误文字是一句固定的英文（意思是“输出在上限处被截断，参数不完整；请分小块重发”），原文写在 spec `12-errors.md`。`inspect` 成功后，对 `CallInfo.paths` 的每一项按顺序调 `Env::resolve(path, access)`：有一项报错 → `Invalid`，文字是这种 `EnvError` 的固定英文原文；都成功就把路径换成规范路径（4.1 的 R14）。路径都解析成功以后，如果工具报的并发性是 `Keyed{key}`，而且 `key` 和它报的某一个 `paths[i].path`（工具原来的写法）逐字节相同，就把 `key` 换成那个路径的规范路径文字再转成小写（`str::to_lowercase`）；对不上任何一个路径的键原样不动。Phase 1 的闸门就做，写进运行时的 spec `05-runtime-driver.md`。理由：转小写是为了让不分大小写的文件系统上写法不同的同一个文件得到同一个键；在分大小写的文件系统上只会多排队，不会少排。
  2. 按扩展的注册顺序（R6）跑钩子 2（`before_tool`）。汇总取最严：`Deny` > `Ask` > `Allow`。出现 `Deny` 就不再往后跑。
  3. 汇总是 `Ask`，而这个调用在 `approved` 里 → 按 `Allow` 算，`reason` 填这一次钩子汇总出的 `Ask` 理由串（下面说的 `; ` 连起来的那串；不去日志里找上一次的），不管是哪个扩展问的（批准回答的是这个调用的所有 `Ask`；否则一个总是答 `Ask` 的扩展会让批准永远过不去）。`Deny` 不受批准影响。
  4. 汇总是 `Ask`，会话的 `ask` 是 `Deny`（`SessionConfig.ask`，4.2；命令行从权限档的 `ask` 键传进来）→ 变成 `Deny`，理由固定为 `approval is not available in this session`（G6）。
  - `Ask` 的 `reason`：所有答 `Ask` 的扩展给的理由，按注册顺序用 `; ` 连起来。`summary` 取工具 `inspect` 给的那一句。
  - 钩子不知道调用是否已批准：`CallView` 里不放 `approved` 字段。权限扩展照常答 `Ask`，由第 3 步统一按放行算，只有这一种做法。钩子 2 必须能被重复调用、不带副作用。
  - 有效参数 = 这一批里最新的 `edited_args`，没有就是原参数；改过的参数重新 `inspect`，再按第 1 步换一遍规范路径。
- R20 Phase 0 的骨架里放一个编译期断言文件：对驱动循环将来要 `tokio::spawn` 的每一种 future（工具的 `run`、Provider 的流、四个执行器）断言 `Send + 'static`。不写逻辑。
- RT9 内容进系统的唯一入口（`ingest.rs`）：先过钩子 3，再截断（调内核的截断函数，3.9），再把被截断的输出的完整版存成内容块，最后才交给内核。**内容块先写，引用它的事件后写。** `ingest` 只负责“被截断的输出的完整版”这一样。图片和别的二进制由产生它的一方先存成内容块，再在内容里按引用放：工具（read 读图片；MCP 的图片、音频、二进制资源）先 `ctx.blobs.put`，结果里放 `Block::Image{blob}` 或 `Block::Ref{blob, preview}`；调用方要随消息带图片，用 `Blobs::new(store, session).put` 存好再 `send`。七个调用不变。两个上限由 Store 把关，存不下时怎么记见 D1。Phase 1 没有擦除操作（jsonl Store 不支持）。尺寸上限见第 9 节 SEC12 的 `[limits]`。
- RT10 立刻停的宽限期 2 秒：到时工具还没回来，运行时替它报 `Unknown`。
- RT11 排队只在同一个进程里。一个会话同一时刻只有一个驱动循环：对已经打开的会话再 `open`，不管是本进程还是别的进程打开着，都返回 `Store(Locked)`（N13）。本进程里要共用就克隆 `Session`，或者用运行时句柄按编号发命令。运行时先查自己的表，查到就直接返回，不去碰锁文件。`Overrides` 只在真正打开时生效。
  - 会话什么时候不再“打开着”：驱动循环退出的时候。退出有三种情况：落盘失败（R13）；驱动任务自己 panic（R10 说了 Store 的调用不单独包，Store panic 就是这种）；这个会话的 `Session` 克隆和运行时的表都丢掉了、也没有在途的事（信箱的发送端都没了，`message` 是 `the session was dropped`）。`Ended` 之后驱动循环不退出，之后的输入照常由内核拒绝成 `Ended`。三种退出走同一套收尾、同一个顺序，`Stopped{message}` 带原因：中止在途的事 → 放掉写锁、关掉这个会话装配出来的东西（MCP 服务的进程等）、从本进程的表里去掉 → 订阅流收到 `Err(Stopped)` 然后结束。所以订阅流一结束就可以立刻重新 `open`（测试靠这一点）。`start`、`open` 起驱动的第一步落盘失败或 panic 时走同一套收尾，而且等收尾做完才把错误返回：返回的那一刻写锁已经放掉、表里已经去掉，同一个进程里接着再 `start`、`open` 这个编号不会碰到还没放掉的锁。从表里去掉一项时要核对它是不是自己放的那一项（表项带代号），不是就不动：收尾和下一次 `open` 可以交错，只按编号去掉会删掉后一次放的表项。`send`、`resume`、`cancel` 因为驱动停了返回 `Failed(Stopped)` 时也一样：收尾做完才返回（驱动落盘失败时不直接回复那条命令）。`start`、`open` 的调用没做完就被调用方丢掉（超时、取消）时，占位由一个守卫去掉，这个编号不会一直锁着。
    - 做法定死：循环体跑在 `guarded(call, None)` 里（R10），外面一层等它返回再收尾；panic 时循环体里的东西（写锁、MCP 进程的句柄）随任务一起丢掉，表项和订阅流由外面这层处理，`message` 用 `guard.rs` 取出的 panic 文字。
  - 驱动循环退出之后还拿着 `Session` 的：`status()` 照旧返回最后一次折叠出来的状态，不出错、不等（它不是“还活着吗”的探针）；`send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`；`subscribe` 的流第一项就是 `Err(Stopped)`，然后结束（不补事件，要读就重新 `open`）。运行时句柄按编号查不到的会话是 `NotOpen`。`Ended` 的会话 `status()` 是 `Ended`。
  - 主动关掉一个没结束的会话，Phase 1 不提供：命令行一次运行一个进程，进程退出就都放掉了。Phase 2 加 `close`（R15、P2-A）。
    - `close` 的细节：`Session::close(&self)`（异步，没有返回值）和 `RuntimeHandle::close(&self, id) -> Result<(), RuntimeError>`（没打开是 `NotOpen{id}`）；收尾全部做完才返回，所以返回后可以立刻重新 `open`；再关一次什么都不做。关掉以后还拿着的 `Session`：`status()` 返回最后的状态；`send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`，`message` 是固定的 `session closed`；`subscribe` 的第一项是 `Err(Stopped{同一句})`，然后结束。关的那一刻已经在读的订阅流正常结束，不带错误（P2-A）。
- RT12 工具名查不到、参数不合法：闸门直接答 `Invalid`。

### 4.4 装配（`assemble.rs`）
- 按 `SessionConfig` 里的名字从名字表取实现，记进 `SessionStarted.names`。运行时的 `assemble()` 带参数 `ext_config: &BTreeMap<String, Json>`（配置里各扩展的 `[ext.<名字>]` 表），每个扩展拿到自己那张（R17 的 `AssembleCtx.config`）；另带参数 `ro_roots: &[PathBuf]`（放在 `env` 后面、`log` 前面；`start` 传 `cfg.ro_roots`，`open` 传 `over.ro_roots`），给每个扩展造 `AssembleCtx` 时原样填进 `ro_roots`。testkit 的 `assemble_ctx(env, config, own_events)` 签名不变，`ro_roots` 填空的，要用的测试自己改字段。
- 每个扩展的 `assemble` 交出工具和系统提示词的一段。系统提示词 = 提示词表里的 system + 各扩展交的段 + 工具说明，**一次装配内固定不变**（N17）。工具清单按名字排序。装配好的系统提示词和工具说明各存成一个内容块，记进一条 `Custom{owner:"runtime", kind:"assembly"}`。这样“模型当时看到了什么”只凭日志就能还原。
- 重新打开时按记下的名字重新装配；任何一个名字找不到就报错不开。中途只有模型能换。
- R17 扩展的状态恢复：装配时把这个扩展自己发过的 `Custom` 事件给它，用来重建状态。`AssembleCtx` 的字段：`session`、`config`（这个扩展自己在配置里的那张表，`Json`）、`env`、`ro_roots`（这个会话的只读根，和建 `env` 时交给 `EnvFactory` 的那一份相同；要再开同一个根目录的子会话的扩展，把它原样传给子会话，G5）、`own_events`（这个扩展自己以前落过的 `Custom` 事件，按 seq 排；新会话是空的）。`#[non_exhaustive]`。没有运行时句柄。骨架多出来的字段，要在 spec 里逐个说明用途，说明不了的删掉。跨进程的钩子 Phase 1–3 都不做（第 8 节）；外部进程的扩展在 Phase 1–3 只能是 MCP 服务器（只提供工具）：它收不到事件流，也不收 `own_events`，状态自己存；harness 对它只保证两件事：调用途中它崩了，这次调用记成 `Unknown`、不重跑；下一次装配时重新握手。
- R18 `names.tools` 只记工具表里的名字。扩展交出来的工具（MCP）每次装配重新取，写进装配记录。旧调用指向的工具不在了，闸门答 `Invalid`。

### 4.5 上下文是怎么拼出来的（固定五步）
1. 系统提示词：装配时定（提示词表 + AGENTS.md + skills 的名字、一句话和路径 + 工具说明）。
2. 历史：内核的视图（3.8）。
3. 每轮注入：钩子 1 的返回，落成 `Inbound(origin=Extension)`，所以也只在末尾增长。
4. 取内容：`Ref` 换成内容或预览，`Gone` 换成占位话。非 `Ok` 的工具结果，在最前面加一行固定的话（和 VW6 同一层；不落盘，所以以后改措辞不动日志），后面接日志里存的内容（有的话）：

   | 状态 | 加在最前面的一行 |
   |---|---|
   | `Error` | 不加 |
   | `Denied` | `[The call was not run: permission was denied.]` |
   | `Skipped` | `[The call was not run: the run was stopped first.]` |
   | `Unknown` | `[The call was started, but its outcome is unknown. It may or may not have taken effect. Check before retrying.]` |

   协议里有 `is_error` 的，这四种状态都置真。理由：内核自己造的 `Skipped`、`Unknown` 内容是空的，模型不知道发生了什么；`Unknown` 要提醒别盲目重试。这四句也收进 spec `12-errors.md` 的表（3.8）。
5. 按厂商整形：Provider 自己加缓存标记、丢别家的 thinking。图片块发不出去的，换成一行固定的占位文字（英文原文写在 spec `12-errors.md`，3.8），不让整次调用失败。发不出去指：模型条目不收图；类型不在该协议的类型表里或单张超过该协议的字节上限；从文件头认不出类型和宽高、认出来的类型和内容块记的不一样、任何一条边超过 8000 像素；不在这次请求的图片窗口里。图片窗口：一次请求最多发 20 张，取最新的，按 10 张一跳（候选图片 `n ≤ 20` 全发；否则从 `((n - 1) / 10 - 1) × 10` 号开始），窗口里再从新往旧按字节数加，加到超过 15000000 字节（编码前）的那一张和比它旧的都换占位。理由：厂商对张数多的请求像素上限更严，整个请求也有字节上限；截图循环里有用的是最新的图；按 10 张一跳是为了不每来一张新图就让厂商的缓存和后面的思考块失效一次；文件头认不出来或太大的图，厂商会拒掉整个请求。各协议的类型表和单张字节上限、文件头怎么认，由 `07-std-providers.md` 写明。图片的字节由运行时在发调用前读好，放进请求的 `images`（键是内容块的 hash；模型条目的 `caps.images` 为真才读，读不到的不放）；Provider 只看请求里的数据，不碰 Store，表里没有字节的图片同样换成占位文字。理由：图片现在能由工具和调用方直接存进来（RT9），一张发不出去的图片会让这个会话以后每一次模型调用都失败。

## 5 名字表和配置

### 5.1 代码在哪
- 内核里没有名字表。
- `agent-runtime/src/registry.rs`：通用的 `Table<T>`（名字 → 条目 + 来源），加 6 张代码类的表。
- `agent-std/src/config/`：按层读文件，7 张文件类的表。

### 5.2 十三张表

| 表 | 类 | Phase 1 | Phase 2 加 | Phase 3 加 |
|---|---|---|---|---|
| 模型协议 | 代码 | openai_compat、anthropic | — | attested（第 22c 步做了才有） |
| 工具 | 代码或进程 | read、write、edit、bash | grep、find、ls、agent | browser、schedule |
| 扩展 | 代码 | instructions、skills、permissions、mcp | agents | memory、redact、limits、remote_mcp、stop（宿主登记，P3-4） |
| 执行环境 | 代码 | local | — | vm |
| 存储 | 代码 | jsonl | — | db |
| 压缩器 | 代码 | summary、none | — | personal |
| 模型 | 文件 | 内置 models.toml | — | 加密环境里的那一条 |
| skills | 文件 | 机制 | — | 助手自己写的 |
| 提示词 | 文件 | system、compact、4 个工具说明 | coding、4 个工具说明 | personal、compact-personal |
| 权限档 | 文件 | default、readonly | — | personal |
| MCP 服务 | 文件 | 本地进程 | — | —（远程 MCP 是扩展 `remote_mcp`，配置在 `[ext.remote_mcp.servers.<名字>]`，P3-1） |
| 角色 | 文件 | — | 机制 + 一个示例 | lead、checker、memory-keeper |
| 命令 | 文件 | — | 机制 + 一个示例 | — |

- “13 张表”是 Phase 0–2 的数，不是上限（总原则 4）。加表的门槛：同一类东西出现第二个真实实现、并且要在配置里按名字选，才加表；加表要写 ADR，并更新这个数。Phase 3 的通知渠道、记忆后端、虚拟机厂商、观测出口先写死，到了门槛再加。
  - 存储表不去掉：六个接口的实现都经名字表接进来，存储单独走一条路反而多一种写法；Phase 3 有第二个实现（db），和 jsonl 之间搬会话时要两个都在。
- 另一个进程只能带来工具（MCP 服务）。带钩子的进程扩展不做，见第 8 节。
- 工厂的 9 份角色、4 份权限档、start 命令在工厂仓库的包里，不在本仓库。
- P2-B 命令只留文件表，没有 commands 扩展。`/名字 参数` 的展开由调用方在 `send` 之前做，用 agent-std 提供的纯函数，日志里加标签 `command:<名字>`。
- Phase 3 的定时：宿主有定时器表，到点给会话发 `Inbound{origin=Trigger{name}}`（P3-A）。助手要“到点再来”，用 `schedule` 工具向宿主登记一个定时，工具立刻返回（P3-3）。

### 5.3 六条规矩
1. 一种东西一张表，按名字登记、按名字取；遍历按名字排序。
2. 来源三种：编译进来的 Rust（每个包一个 `register` 函数）、md 或 toml 文件、另一个进程。进程带进来的工具名一律是 `<服务名>__<工具名>`。
3. 文件类按层覆盖，层的清单由入口程序给：内置 < 全局 `~/.open-agent` < 包（Phase 2，G9） < 项目 `<项目>/.open-agent`。Phase 3 的账户层 = VM 里的全局目录，不另加一层（G2）。代码类重名直接报错。
   - 全局目录 = 环境变量 `OPEN_AGENT_HOME`（给了且不空），否则 `<主目录>/.open-agent`；`~/.agents/skills` 的 `~` 也是主目录。主目录用 `std::env::home_dir()`（Windows 上读 `USERPROFILE`）。验收测试同时设 `HOME` 和 `USERPROFILE` 指到临时目录。新建时的权限见 G16。
   - G1 不可信的层只能**加新名字**。和可信层重名的，可信层赢。对七张文件表都适用。
4. 会话只引用名字（见 4.4）。权限档里写到的工具名在表里查不到也报错：由 `config::profiles::check_tools(profile_name, profile, tools, mcp)` 查；已知工具名的清单由调用方给，Phase 2 开了 agents 扩展时把 `agent` 也放进去（这样权限档能点名它）；MCP 的名字按 `<服务名>__` 前缀认服务。
5. `openagent list <表>` 列出有什么、来自哪一层、盖掉了谁、哪些因为不可信被忽略。不可信层和可信层重名的条目标“不可信的同名条目已忽略”（G1）。 <!-- elision-ok -->
   - `Config.warnings`（`Vec<String>`）记跳过的 skill、被忽略的不可信文件，`openagent list` 和 `doctor` 把它打出来（第 7 节）。
6. 层分可信和不可信。项目目录、助手自己写的目录默认不可信，只能放内容：skills、命令、AGENTS.md；不可信层里的 `agents/`（角色）不读。权限档、要启动的进程、模型条目、默认选哪个档、角色，只从可信的层读。角色只能把权限收窄。想让某个项目可信，在全局配置里把它的目录列出来（`[trust] projects`，5.5）。
   - 角色为什么也只从可信层读：角色带权限档和模型名，“只能收窄”要逐项比才守得住；skill 已经够助手积累做法；要给角色，由用户放进可信的层。
   - G2 助手自己写的 skill 放在一个不可信的层，不能给自己加权限；助手不写角色。
   - G3 提示词表（系统提示词、压缩提示词、工具描述）只从可信层读。`AGENTS.md` 例外：它本来就是项目给的说明，从项目读，读法见 G4（STD5）。

### 5.4 包（plugin）
- G9 包整块推到 Phase 2。Phase 1 不读包、没有 `--pack`。
- 一个包就是一层目录：`skills/`、`prompts/`、`profiles/`、`agents/`、`commands/`、`config.toml`，外加一个 `pack.toml`（名字、版本、说明）。放在 `~/.open-agent/packs/<名字>/`，或者由调用方用 `--pack <目录>` 指定。包算可信的层。命令行把每个包存在的 `skills/` 目录加进主会话的只读根（位置在全局和主目录的 skill 目录后面；子会话沿用，SEC1）。
- 同一层多个包的先后按配置里列的顺序。
- 目录写法尽量和现成的一致：skills 用 Agent Skills 的 `SKILL.md`；角色文件的开头字段和 Claude Code 的 agents 文件对得上。
- 不做安装命令、市场、版本解析。

### 5.5 文件格式的两条原则（N16）
- 管权限的文件严格：`config.toml`、权限档、`models.toml` 里有不认识的键就报错。
- `config.toml` 里的这几个键都只从可信层读：
  - 顶层 `model = "<模型条目名>"`、`profile = "<权限档名>"`：默认用哪个。命令行的 `--model`、`--profile` 盖过它。`profile` 没写用 `default`；`model` 哪里都没给就报用法错：`no model selected: pass --model or set model in config.toml`。
  - `[trust] projects = ["<绝对路径>"]`：可信的项目目录。只读全局那一层的；按解析后的真实路径整项相等来比，不做前缀匹配。
  - MCP 服务：`[mcp.<名字>]` 下写 `command = "<程序>"`、`args = ["<参数>"]`、`env = ["<要透传的环境变量名>"]`。不另设 `mcp.json`。理由：通行的 `mcpServers` 格式把密钥明文写在文件里，和“配置里只写环境变量名”的做法冲突。
  - MCP 握手超时不设键（第 8 节 D4 写死探测 3 秒、整个握手 10 秒）。
- 顶层 `compactor = "<压缩器名>"`（`ConfigFile.compactor`）：用哪个压缩器，没写是 `summary`；配成 `none` 就不压缩（R1-8、STD6）。
- 管内容的文件宽松：skills、角色、命令开头有不认识的字段就忽略；角色（Phase 2）忽略了哪些键在 `openagent list roles` 里提示一下，skills 和命令的不提示。
- 扩展自己的配置放在 `[ext.<名字>]` 下面，原样交给那个扩展。钩子超时也在这里改：`[ext.<名字>] timeout_ms`，默认 30 秒（R7）。
- 尺寸上限放在 `[limits]` 下面，键名定死，键表见第 9 节 SEC12。

### 5.6 权限档
```toml
default = "ask"            # allow | ask | deny
ask = "suspend"            # suspend | deny；规则答 ask 时：停下等批准，或按拒绝
[[rule]]
tools  = ["read", "grep"]  # 工具名，可用 * 结尾
effect = ["ReadOnly"]      # 可选，按 CallInfo.effect
paths  = ["**"]            # 可选，按 CallInfo.paths，相对会话根目录；分隔符一律按 / 比（Windows 上的 \ 先换成 /）
access = ["read"]          # read | write
verdict = "allow"
```
- G6 `ask` 默认 `suspend`。`-p` 模式遇到 `Ask` 一律停下、退出码 2。工厂用 `ask = "deny"` 的权限档，每次调用还要带 `--max-steps`、`--max-cost`：配置里没有这两项的默认值，不带就不设上限，没人看着时一张卡能一直花下去（第 7 节）。不加命令行开关。`ask = "deny"` 时，钩子 2 汇总是 `Ask` 的调用变成 `Deny`，理由固定为 `approval is not available in this session`（R11 第 4 步）。这个键的值由命令行传给运行时的 `SessionConfig.ask`（类型 `AskMode`，4.2），不记在日志里。重新打开时由 `Overrides.ask` 重新给：命令行取这一次运行的权限档（`--profile` > 配置的 `profile` > `default`）里的值，不看会话当初用的档；会话的规则以日志里记的权限档为准。理由：`ask` 说的是这一次运行有没有人能批准，两种取值都不会让没批准的工具跑起来。
- G7 一次调用把所有匹配到的规则都找出来，取最严的；一条都没匹配到用 `default`。`paths` 的通配用 `globset`（`literal_separator(true)`，`*` 不跨目录）。调用带几个路径，每个路径单独匹配，再取最严的结果。没有路径的调用（bash）只匹配不带 `paths` 的规则。
- 不解析 bash 的命令内容（N25）。bash 只能整体放行、要问或拒绝。“能跑命令但不能推送”靠不给凭据做到，不靠解析命令。理由（以后有人再提“按命令放行”先看这里）：按命令前缀放行挡不住东西，`cargo test` 跑的就是仓库里的代码，`git status` 会照 `.git/config` 起别的程序（`core.fsmonitor`；解压来的、别人给的目录里这个文件不归用户管），`sh -c`、别名、`git -c` 都绕得开前缀；按命令拒绝（例如“不许 `git push`”）同样绕得开。拆命令拆到可靠，等于再写一个 shell。嫌每条都问：人看着用默认档，或者在隔离的机器上用放行 bash 的档（工厂就是这样）；本机沙箱是以后的路（第 11 节“沙箱”一行）。
- G7 路径比对前先统一写法：NFC 归一（`unicode-normalization`）、不分大小写（所有平台）。不分大小写用标准库的 `to_lowercase`：先 NFC 再转小写，规则里的写法和路径两边都这么做。每条规则配一个测试向量。Windows 专有的处理从 Phase 0 起就做，不再往后推（D11）；纯函数写在 `os.rs`，每个系统都编译，macOS 和 Linux 的 CI 上也测（X26）：
  - 用户和模型给的路径只收三种写法：相对路径；盘符加分隔符开头的（`C:\a\b`、`C:/a/b`）；Git Bash 写法（`/c/a/b`，Git bash 里 `pwd` 打出来的写法，模型会照抄；只在第一段是单个英文字母时算这种写法，先换算成盘符）。别的开头一律拒绝，各有一句固定的英文：两个分隔符开头的（`\\.\`、`\\?\`、UNC、`//` 开头的，不管哪种斜杠）；盘符后面不跟分隔符的（`C:`、`C:foo`）；一个分隔符开头的（`\Windows`、`/tmp/x`，指向哪里跟着进程当前所在的盘变）。理由：前一类能打开裸盘、命名管道、控制台、卷影副本；后两类指向哪里不确定。模型从 bash 习惯里带来的 `/tmp/x` 会得到明确的报错。给模型和用户看的路径、工具结果里的路径一律用 `/`。
  - 会话的根目录和只读根必须在本机盘符下，真实路径要能写成不带 `\\?\` 前缀的样子；否则本地 Env 起不来（一句固定的英文，`os::root_problem`；R14）。网络共享、映射的网络盘、超长的根目录都算在内（已知限制）。根目录里面的超长路径照常能读写。理由：带前缀的路径不能当子进程的工作目录；回环共享名（`\\localhost\c$`）是本机文件的别名，收了就得另写一套别名规则；这部分代码没在 Windows 上跑过，面越小越稳。以后放开不用改接口。
  - 规范路径用 `dunce` 库（包在 `std::fs::canonicalize` 外面）：能写成普通路径就不带 `\\?\` 前缀。超长的仍带前缀，读写照常，不能当进程的工作目录（已知限制）。UNC、某一段名字不合法（保留名、结尾带点或空格）、不是合法 UTF-8 的也保留前缀；这几种工具本来就碰不了（UNC 不收，名字不合法的被拒，不是合法 UTF-8 的在闸门里是 `Invalid`），所以显示时去掉前缀不会让人指到另一个文件。短文件名（8.3）不用专门处理：规范路径里已经是长名字。
  - Windows 上路径里的每一段都先查名字合法性，不只是最后一段，不管这一段存不存在；不合法的直接拒绝，不交给系统去“修”：结尾是点或空格；含 `< > : " | ? *` 或控制字符；是保留设备名（清单见 G12，带不带扩展名都算）。理由：系统会悄悄去掉每一段结尾的点和空格（`sub.\secret.txt` 打开的是 `sub\secret.txt`，写 `secret.txt.` 实际打开的是 `secret.txt`）、把设备名接到设备上、把冒号后面当成另一条数据流（ADS），权限规则就被绕过了。规范化的结果再查一遍每一段的名字（`os::real_path_problem`，防链接指向保留名；顺序见 STD2 的路径解析）。
  - 三种写法、每一种被拒的开头、每一种不合法的名字各配测试向量。

### 5.7 模型条目
```toml
[models.deepseek]
vendor = "deepseek"
protocol = "openai_compat"
id = "<厂商的模型 id>"
base_url = "https://api.deepseek.com"
key = { env = "DEEPSEEK_API_KEY" }        # Phase 3 另有 { vault = "名字" }：只在 agentd 里能用（P3-12）
window = 0                                 # 上下文窗口
price = { input = 0, output = 0, cache_read = 0, cache_write = 0 }   # 每百万 token，微元
caps = { images = false, parallel_tools = true, thinking = true }
compat = { thinking_replay = "all" }       # 这家的怪癖写成数据；键是封闭清单（G8）
options = { }                              # 原样带给厂商
```
- G8 `compat` 是封闭的键清单，一共六个键，不认识的键报错。挑的时候对过 pi 的 openai-completions compat：用得上的并进了下面的 `thinking_format`、`stream_usage`，别的不收（逐个的理由在 spec `07-std-providers.md`）。六个键：
  - `headers`：额外的请求头，值可写 `{env="名字"}`。
  - `thinking_replay = "all" | "last_turn" | "none"`：历史里的思考块回给厂商的范围（D7）。
  - `overflow_pattern`：判“上下文超长”的正则，给错误码不标准的厂商用；用 `regex`（线性时间）。读配置时就检查它能不能编译，编不过是配置错误（写错的正则不能悄悄失效）。
  - `thinking_format = "openai" | "deepseek" | "none"`：`openai_compat` 的思考参数和 `reasoning_content` 的写法，不写是 `openai`。
  - `stream_usage`：`openai_compat` 发不发 `stream_options.include_usage`，不写是发。
  - `prefix_mismatch = "drop_block" | "error"`：只有 `anthropic` 协议看，不写就什么都不发。Claude 5.5 这一代的思考块绑在它前面的全部内容上（`system`、`tools`、之前每条消息），前面变了，带着这些思考块的请求可能被 400 拒掉。写了这个键并且 `caps.thinking` 为真时，请求带上 `anthropic-beta: thinking-binding-controls-2026-08-01` 和 `thinking.block_binding.prefix_mismatch_behavior`。内置的三个 Claude 条目写 `"drop_block"`：对不上的思考块由厂商丢掉，请求照常成功，模型少了那一段推理；`"error"` 给测试用。我们这边会变前缀的情况：压缩、图片窗口滑动（4.5 第 5 步）、内容被擦除或读不到、重新打开会话时系统提示词或工具表变了；除此之外视图只在末尾增长（I7）。回答里厂商报的“丢了哪些块”Phase 1 不解析。没有采用“自己算出压缩前的思考块不回放”：那要让 Provider 知道压缩事件的 seq（动内核的视图、参考模型和向量），而且只管得了压缩一种情况。
- 模型条目另有两样可选的：`timeouts = { connect_ms, headers_ms, idle_ms }`（建连接、等响应头、流空闲；默认 5000、600000、300000，0 是不设上限；STD1 的 D5）；`price.above = { prompt_tokens, input, output, cache_read, cache_write }`，一次调用的提示 token（输入加缓存读、缓存写）大于 `prompt_tokens` 时，这一次调用四项都按这一档算。理由：有的模型提示超过一个门槛就整次按高价算，不建这一档，大提示时花费会少算几倍，预算上限就不准了；按时段打折不建模，多算在安全一侧。
- **接别的模型有三档**（X）：只写配置（任何 OpenAI 兼容或 Anthropic 兼容的地址，包括本机起的网关或本地模型服务）；外面放一个网关把别的协议转成这两种；写一个新的 Rust Provider。怪癖写在 `compat` 里，不写进代码分支。
  - OpenRouter、LiteLLM 代理、Bifrost 这类现成网关都算第一档：只写配置，当成一个 OpenAI 兼容协议的模型条目（`base_url` 指过去），不写代码。
- D8 harness 不内置、不依赖任何网关，三层接法不变。自己要架网关时先看 Bifrost，其次 LiteLLM。
- 重试：同一个条目内，只对 `Transient`、`Overloaded` 重试，次数和退避写在 spec `07-std-providers.md`（STD1）。服务器给的 `retry-after` 要传到重试逻辑。
- 超时：三个，都能在模型条目里配（毫秒）：建连接、等响应头、流里两次收到字节之间的空闲。键名和默认值见上面的 `timeouts`，默认值的出处写在 spec `07-std-providers.md`；测试里配成几百毫秒，别更短（假模型服务器建议的下限）。
- 代理：认标准的代理环境变量（`HTTPS_PROXY`、`HTTP_PROXY`、`ALL_PROXY`、`NO_PROXY`），这是 reqwest 的默认行为，不另写代码；HTTP 代理和 SOCKS 代理都认（STD1 的 D5）。`base_url` 的主机是本机回环地址（`localhost`、`127.0.0.0/8`、`::1`）时不走代理。理由：本机的网关（LiteLLM、Ollama 这类）和测试用的假模型服务器都在回环地址上；环境里设了代理的机器（执行机、CI、owner 自己的机器）上，这些请求不该被送去代理。操作系统设置里配的代理（不是环境变量）不认（已知限制，第 16 节 P0-6）。
- 跨条目的路由和故障切换 harness 不做。理由：会话中途换厂商会丢思考块和缓存（D7），自动切换等于悄悄降质量。要的话两条路：外面放网关（`served_by` 会记下实际是谁答的）；或者以后写一个“按顺序试几个条目”的 Provider 实现，在 Provider 表里加一行，不动内核。用户手动换模型一直可以（N22）。

## 6 默认实现（agent-std）

- STD1 Provider 两种：`openai_compat`（/chat/completions，SSE）和 `anthropic`（/v1/messages，SSE）。重试在 Provider 里做，退避，认取消；同一个条目内只对 `Transient`、`Overloaded` 重试，次数和退避写在 spec `07-std-providers.md`（5.7）；每次要重试前经增量出口报 `ModelDelta::Retry{attempt, class, delay_ms}`（R16）。HTTP 结果按一张固定的表归到 `FailClass` 里除 `Prepare` 外的七类；`overflow_pattern` 命中的归 `ContextOverflow`（G8）。回来的 `served_by` 记实际应答的模型。
  - R12 用量口径：`input_tokens` 只算不走缓存的；`cache_read`、`cache_write` 单列；`output_tokens` 含思考。花费由 Provider 按 `served_by` 对应的模型条目的价格算，找不到用请求的条目。
  - D3 SSE 解析自己写（`provider/sse.rs`，带单条事件大小上限），不用现成的库。
  - D5 HTTP 用 reqwest 0.13.5（`default-features = false`，开 `rustls`、`stream`、`json`、`socks`）。
    - agent-std 里建 HTTP 客户端只有一个函数，两种协议都用它。每个模型条目建一个客户端：回环地址的条目建客户端时 `no_proxy()`（5.7），它是整个客户端的开关，不是按目的地的。
    - `socks` 特性不带新依赖，lockfile 不变。理由：不开的话，环境里设了 `ALL_PROXY=socks5://<地址>` 的机器上请求不是直连而是直接失败。
    - 根证书用系统的。没有系统根证书时（精简容器）HTTP 客户端建不出来，连发往本机 `http://` 地址的也一样：Provider 把它报成一句固定的英文，说明装 `ca-certificates` 或设 `SSL_CERT_FILE`（原文由 `07-std-providers.md` 定）；Phase 1 的 `doctor` 有一项 `tls`（第 7 节）。
    - TLS 库编不过时的退路见第 18 节。
  - 退避：服务器给的 `retry-after` 传到重试逻辑；退避时长的计算是纯函数，用暂停的时钟、不经套接字单测。经假模型服务器的测试只用真实时间和很小的数（D9）。
  - G11 Provider 把密钥从任何出错信息里抹掉。测试两种协议各用自己的头（`authorization`、`x-api-key`）：假服务器把这个头原样回显，日志和 `--json` 输出里不许出现密钥。
  - D6 DeepSeek：走 OpenAI 格式的端点；模型名 `deepseek-flash`、`deepseek-v4-pro`；每条助手消息的 `reasoning_content` 存成 `Thinking` 块，请求里带工具时全部带回（`thinking_replay = "all"`）。一次回答可以带多个工具调用（对着官方文档核过，所以 `caps.parallel_tools = true`）。还有一件事没核实，试跑时确认：上下文超长的报错长什么样（先用 `overflow_pattern` 兜）。
  - D7 思考块：`Thinking.provider` 和 `Opaque.provider` 记产生它的模型条目名。发请求时三条都满足才回放：记下的条目在现在的模型表里还查得到；它和当前条目的 `protocol`、`base_url` 都相同；当前条目的 `thinking_replay` 允许。否则这个块不发（整块丢掉，不转成文字）。Anthropic 的 `redacted_thinking` 存成 `Opaque`（3.2），也按这三条判断回放，回放时原样发回、在消息里的位置不变。同一家换了一个模型：Anthropic 的官方文档写明，目标模型读不了的思考块由厂商自己丢掉，不报错、不计费，所以照发、不在我们这边删；DeepSeek 两个模型之间收不收对方的没核实，记在 `docs/00-assumptions.md`。思考块前面的内容变了的情况另见 G8 的 `prefix_mismatch`。换了厂商、对方又要求历史里每一轮都有它自己的思考块时（只有 `thinking_format = "deepseek"`），`effort` 不是 `Some(Off)` 的请求给缺思考块的助手消息补一个空的 `reasoning_content`，思考照常开着（N144）。
  - 模型因为上下文窗口用完而中断（Claude 的 `stop_reason = "model_context_window_exceeded"`；别家对应的报错或 `overflow_pattern` 命中）：Provider 一律报 `FailClass::ContextOverflow`，这次不完整的输出不落日志，用量照记。内核按 `ContextOverflow` 的规则强制压缩再重试（T4）。`StopReason` 不加新值；输出长度到顶（`max_tokens`、`length`）仍是 `MaxTokens`。
- STD2 `env/local`：根目录 + 起进程 + 四个文件方法（`env/local_files.rs` 放四个函数，`LocalEnv` 各一行转调，R1）。
  - shell：三个系统的 `bash` 工具都跑 bash，提示词和工具说明只有一套。本地 Env 建的时候按下面的顺序找 shell（查找写在 `os.rs`，X26）；起 shell 一律用找到的绝对路径。理由：`Command::new("bash")` 在 Windows 上先搜 System32，会找到 WSL 的启动器。
    - Unix：配置 `[env.local] shell` → PATH 里的 `bash` → `/bin/sh`。
    - Windows：配置 `[env.local] shell`；`%ProgramFiles%\Git\bin\bash.exe`、`%ProgramFiles(x86)%\Git\bin\bash.exe`、`%LOCALAPPDATA%\Programs\Git\bin\bash.exe`；PATH 里每个放着 `git.exe` 的目录，往上一层和往上两层的 `bin\bash.exe`（覆盖 `Git\cmd` 和 `Git\mingw64\bin`）；`%SCOOP%\apps\git\current\bin\bash.exe`（没设 `SCOOP` 用 `%USERPROFILE%\scoop`）；最后是 PATH 里的 `bash.exe`，跳过路径里含 `\Windows\System32`、`\Windows\Sysnative`、`\WindowsApps` 的（那是 WSL 的入口，看到的是另一套文件系统；比较前先整理分隔符和 `.` 段）。
    - 找 shell 和找程序（下面）的结果一律是绝对路径；`PATH` 里的空段、`.`、相对目录都跳过（会话的当前目录是模型能写的地方，不能从那里起 shell 或程序）。配置的 `shell` 写名字的，Windows 上照样跳过 WSL 启动器所在的目录；写成带分隔符的，必须是绝对路径，不是就当找不到。
    - 找不到：本地 Env 起不来（`EnvError::Unavailable`），会话不开（R14），不管权限档里有没有 bash 工具；报错原文告诉怎么办（装 Git for Windows，或者配 `shell`）。`doctor` 报 `fail`。已知限制：Windows 上没装 Git for Windows、也没配 `[env.local] shell` 的，开不了本地会话（第 16 节 P0-6）。
    - PowerShell 工具不做；以后要加，是工具表里加一行，不动别的。
  - 找可执行文件（`ExecCommand::Program`，例如 MCP 服务的 `command`）：Windows 上按 `PATHEXT` 找（`npx` 实际是 `npx.cmd`）。名字带扩展名时先按原样找，再依次加 `PATHEXT` 里的扩展名找（`python3.11` 要能找到 `python3.11.exe`）；不带扩展名的只加扩展名找。标准库的 `Command` 不认 `PATHEXT`；找到的 `.cmd`、`.bat` 由标准库经 `cmd.exe` 安全转义后运行。`os::find_program` 收到带分隔符的相对名字返回 `None`：本地 Env 先把它接到会话根目录后面再查，不靠进程的当前目录（`08-std-store-env.md`）。
  - 子进程输出按 UTF-8 解，解不了的字节换成替换字符。已知限制：中文 Windows 上有些程序往管道里写的是 GBK，会成乱码，先不处理。
  - G11 起子进程时环境变量用白名单，按系统分（默认清单在 `os.rs`），加可信配置里 `[env.local] pass_env` 列的。别的一律不传。
    - Unix：`PATH HOME LANG LC_* TERM TMPDIR USER SHELL`。
    - Windows（名字不分大小写）：`PATH PATHEXT SystemRoot SystemDrive windir ComSpec TEMP TMP USERPROFILE HOMEDRIVE HOMEPATH APPDATA LOCALAPPDATA ProgramData ProgramFiles ProgramFiles(x86) ProgramW6432 CommonProgramFiles CommonProgramFiles(x86) CommonProgramW6432 NUMBER_OF_PROCESSORS PROCESSOR_ARCHITECTURE OS USERNAME USERDOMAIN COMPUTERNAME HOME LANG LC_* TERM`。理由：少了 `SystemRoot`，Windows 上很多程序连网络都初始化不了。
    - 两个系统都加代理变量，大小写两种写法：`HTTP_PROXY HTTPS_PROXY ALL_PROXY NO_PROXY http_proxy https_proxy all_proxy no_proxy`。理由：不传的话，agent 跑的 git、npm、pip、cargo、curl 在代理后面全都连不上网，而 harness 自己调模型却是通的。代价见第 9 节 SEC2。
  - D5 进程树：起进程用 process-wrap 11.1.0（`tokio1`、`process-group`、`job-object`、`kill-on-drop`）。Unix 用进程组，Windows 用作业对象；process-wrap 的类型按系统分、调用处必须带 `cfg`，所以只写在 `env/os_spawn.rs` 里（X26）。
    - 任何路径下（正常结束、取消、超时、所在的任务被中止）都整组杀掉。process-wrap 在 Unix 上“丢掉就杀”只杀直接子进程、孙进程活着，所以本地 Env 自己包一层。取消和超时：Unix 给进程组发信号；Windows 没有温和的信号，直接结束整个作业对象。
    - shell 一退出，这条命令就算结束；组里（Windows 是作业对象里）还活着的进程一并杀掉。只等领头的进程，不用 process-wrap 那个等整组退出的 `wait`。Phase 1 不支持命令结束后留后台进程（已知限制）。
    - 子进程自己 `setsid` 逃出进程组是已知缺口（第 9 节）。
  - D12 写文件是原子的（临时文件 + 改名；Windows 上改名按 D2 重试）。记住当前目录做在本地 Env 里，只对 `Shell` 命令：命令跑完后取 shell 最后所在的目录（Unix `pwd -P`，Windows 的 Git bash `pwd -W`），还在根目录里就记下，出了根目录就回到根目录。只记在内存里：进程重启后回到根目录（已知限制）。
  - 路径解析（`Env::resolve`）的完整顺序，每一步配测试向量（`08-std-store-env.md`）：`os::expand_home`（开头的 `~` 换成主目录，没有就不换）→ `os::user_path`（Windows 上收哪几种写法见 G7）→ `os::path_problem`（不合法就拒绝，G7）→ 相对路径接到会话根目录后面 → `os::real_path_or_new` → `os::real_path_problem`（规范化的结果再查一遍每一段的名字，防链接指向保留名）→ 和会话根目录、只读根比（按路径段比，两边都是规范路径；只读根只许 `access=Read`；只读根放在根目录里面时只读根优先，写回 `ReadOnly`，R14）。
    - 还不存在的路径（写新文件）：`os::real_path_or_new` 从后往前找最深的、已经存在的那一段，对它取真实路径，再把后面还不存在的各段接上。不存在的那几段里出现 `..` 是错（操作系统本来也会报不存在）；已经存在的那一段是悬空的符号链接（链接在、目标不在）也是错（否则会经链接把文件建到根外面）。这个函数放在运行时包冻结的 `os.rs` 里，由强模型写、带测试；本地 Env 只管调。
  - G5 只读根：`SessionConfig.ro_roots` 里的目录只许读（`Env::resolve(path, access)` 见 R14），放在根目录里面的也一样（只读根优先）。`ro_roots` 里除了可信层的 skill 目录，还有可信的配置目录和项目的 `.git`（第 9 节 SEC1）。路径检查对解析后的真实路径做，符号链接指到允许的根之外就拒绝，可信层的 skill 目录也一样（R14）。子会话的只读根沿用父会话的那一份（运行时把会话的只读根放进 `AssembleCtx.ro_roots`，P2-A）。
  - G14 输出在采集时就封顶：留头 `capture_head_bytes`、留尾 `capture_tail_bytes`（默认各 1048576 字节），中间的丢掉，带总字节数（`[limits]`，第 9 节 SEC12）。
  - D11 三个系统（macOS、Linux、Windows x64）从 Phase 0 起正式支持，每个 PR 三个系统都跑全套测试（M10）。平台专有的写法只在 `os.rs`、`os_*.rs` 里（X26）；Windows 上的 shell 见上面，路径见 G7。
- STD3 `store/jsonl`：
  ```
  <会话目录>/<session_id>.jsonl            # 一次追加写一行：{"v":1,"first":<seq>,"events":[<这一批的事件>]}
  <会话目录>/<session_id>.blobs/<sha256>   # 内容块，按会话放，不跨会话共用
  <会话目录>/<session_id>.lock             # 写锁用的锁文件，建了就不删
  ```
  - 已知限制：会话不会自动删，Store 没有删除操作（N49），会话目录只增不减；跑道和工厂每张卡一个会话，会越攒越多。要删就在没有进程打开它时删掉 `<id>.jsonl`、`<id>.blobs/`、`<id>.lock` 三样（`openagent sessions` 列出有哪些）；删了的会话不能再续。
  - 一批一行，所以一批要么都在要么都不在（N12）。
  - D2 日志用读 + 追加方式打开。写锁是日志旁边另放的锁文件 `<会话目录>/<session_id>.lock`：用读写方式打开（Windows 上只用追加方式打开不能上锁），`std::fs::File::try_lock` 上在它上面，不锁日志本身。锁文件建了就不删：占着锁的是系统的锁，不是文件在不在；进程退出系统自动放锁，不会有残留。放锁时显式解锁再关文件：Windows 上只关文件、不解锁时锁由系统稍后解开（`LockFileEx` 的文档），同一个进程里紧接着重新 `open` 可能拿到一次不该有的 `Locked`；被杀的进程来不及自己解锁，别的进程紧跟着拿锁可能还拿到一次 `Locked`，隔一会儿再试。三个系统同一种做法。理由：Windows 的文件锁是强制的，日志被写的那个句柄锁住以后，别的句柄（另一个进程列会话、读日志，甚至同一个进程里另开的句柄）连读都读不了；Unix 上是劝告锁，所以原来没暴露。
    - 一批事件拼成一个缓冲、一次 `write_all`、一次 `sync_data`，然后才发 effect。
    - 本进程没拿着这个会话的写锁时，`append` 返回 `Locked`、什么都不写；截掉日志末尾的半行只在拿到锁之后的恢复里做。理由：别的进程可能正拿着锁在写那一行，不拿锁就截会截坏它。接口上“没拿锁就调”仍是行为不保证，内存里的测试替身照常追加。
    - 目录落盘：新建文件、改名之后，Unix 上 fsync 目录；Windows 上不做（SQLite 在 Windows 上也不做）。已知限制：Windows 上刚建的文件断电时可能丢目录项；已有文件里的数据和 Unix 一样可靠。
    - 改名重试：Windows 上改名失败、原始错误码是 5（拒绝访问）、32（共享冲突）、33（锁冲突）的（杀毒软件正在扫），重试，最多 5 次，间隔 10、20、40、80、160 毫秒。32 和 33 在标准库里没有对应的 `ErrorKind`，按原始错误码认。Unix 不重试。目录落盘和改名重试写在 `os.rs`（X26）。
  - 拿到写锁时先扫一遍：最后一行残缺就截掉；中间有坏行就报 `Corrupt` 不开。
  - 追加时核对期望序号。
  - D1 内容块的写法：临时文件 → fsync → 改名 → fsync 目录（Unix，D2）→ 然后才落引用它的事件。读的时候核对 sha256；缺了或对不上读成 `Gone{NotKept}`。两个上限都由 Store 把关（谁写盘谁把关），在建 Store 时给（`JsonlStore::new(dir, blob_max_bytes, blob_session_max_bytes)`，不在 `RuntimeConfig` 里），什么都不存就报错：单个内容块的上限是 `[limits] blob_max_bytes`（默认 16777216），超了 `put_blob` 报 `StoreError::BlobTooLarge{limit}`，`ingest` 遇到它不存，记 `Gone{NotKept}`；每个会话的内容块总量上限是 `[limits] blob_session_max_bytes`（默认 1073741824，即 1 GiB），超了 `put_blob` 报 `StoreError::BlobQuota{limit}`，那次工具结果记成 `Error`，经 `send` 进来的内容则这次 `send` 失败（键表见第 9 节 SEC12）。工具和调用方经 `Blobs::put` 拿到这两种错误，自己处理。没有自动清理。内容块上不带标签（标签的处理整块推到 Phase 3，事件里的 `labels` 字段保留、恒为空）。
  - G12 `SessionId` 必须匹配 `[a-z0-9][a-z0-9_-]{0,63}`（小写字母、数字、`_`、`-`，1 到 64 个字符，第一个是字母或数字），而且不是 Windows 的保留设备名，三个系统都这么查，这样同一个编号在哪都能用。保留设备名的清单：`con prn aux nul`、`com0`–`com9`、`lpt0`–`lpt9`，加 `COM¹ COM² COM³ LPT¹ LPT² LPT³`、`CONIN$ CONOUT$`（`com0`、`lpt0` 是从严：微软的文档前后版本说法不一）。整个仓库只有一份清单（`os.rs` 的一个函数），G7 的名字检查和会话编号的检查都调它。会话编号的格式检查只写一处：运行时包里的公开函数 `is_session_id`，测试替身和真 Store 都调它。内容块的 hash 必须是 64 位小写十六进制。
  - jsonl Store 不支持擦除（3.11）。
- STD4 工具行为照 pi：read（偏移、行数、图片）、write、edit（保留换行符和 BOM）、bash（超时、输出流）。和 pi 不同的一处：bash 没给 `timeout` 按 600 秒算，不是不限时（没人看着跑时，不会自己结束的命令会让会话一直挂着）。已知限制（和 pi 一样）：write 直接覆盖，不查文件在模型读过之后有没有被别人改过；edit 按原文找要换的那段，找不到就报错，不会悄悄盖掉别人的改动；先精确找，一处都没有时照 pi 宽松地再找一次（忽略行尾空白、弯引号、横线、全角这类差别），只动真正要换的那几个字节（N143）。`inspect` 报：read 是 `Shared/ReadOnly`；write、edit 是 `Exclusive/LocalWrite` 加路径（Phase 2 改报 `Keyed{key=路径}`）；bash 是 `Exclusive/Exec`。
  - read 只认本会话日志里出现过的 `blob:<hash>`（D1）。
  - read 读到图片：先 `ctx.blobs.put` 存成内容块，结果里放 `Block::Image{blob}`（RT9）；存不下的错误见 D1。
  - G14 read 有最大字节数 `[limits] read_max_bytes`（默认 10485760）：比这大的文件 read 直接返回 `Error`，文字提示改用 bash 取片段。不读非普通文件。
  - 路径检查（read、write、edit）对解析后的真实路径做，见 R14。
  - D10 工具（`tools/`）和扩展（`ext/`）里不许直接用 `std::fs`、`std::process`，都走 `Env`。用 CI 的 grep 脚本查这两个目录（clippy 配置管不到目录这一级）。
- STD5 扩展 4 个：
  - instructions（G4）：指令文件只读两处：全局目录的和会话根目录的，各按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 的顺序取第一个能用的（是普通文件、合法 UTF-8、去掉首尾空白后不为空）；不沿目录往上找。全局那份的原文在 `Config.instructions`（`Option<String>`）。总量上限 32 KiB。不跟符号链接出项目根（路径检查对解析后的真实路径做，R14）。不支持 `@import`。交进系统提示词。
  - skills（G5）：按 agentskills.io 的格式。扫描 `.open-agent/skills`、`.agents/skills`（项目层，不可信）和对应的全局目录（可信）。可信层的 skill 目录作为**只读根**交给 Env（`SessionConfig` 带 `ro_roots`，由调用方按可信层算出，不记在日志里；只读根的完整清单见第 9 节 SEC1），模型用 read 读 `SKILL.md` 和附带文件；skill 目录里的符号链接指到允许的根之外就拒绝，可信层的也一样（R14）。系统提示词里只列“名字 + 一句话 + 路径”。和标准的客户端指南不同的一点：不可信的项目层和全局的重名，项目层的被忽略，盖不掉全局的（G1 不变）；可信的项目可以盖。理由：安全优先，和 agentskills.io 的建议不同。
    - `SKILL.md` 开头不用 YAML 库，手写解析，只认这个子集：`键: 值` 的单行标量（可带单引号或双引号）、`|` 和 `>` 开头的多行块、缩进的子项整体跳过。只取 `name`、`description`。超出子集的，这个 skill 跳过，记进 `Config.warnings`，`openagent list` 和 `doctor` 把它打出来（5.3）。
  - permissions：按权限档当闸门，匹配规则见 5.6（G6、G7）。它不知道调用是否已批准；批准过的调用答 `Ask` 怎么算、`ask = "deny"` 怎么算，由闸门执行器管（R11）。`before_tool` 能被重复调用、不带副作用（每一波开始前都过一次闸门）。
  - mcp：起配置里列的 MCP 服务，握手、列工具、代调工具。客户端自己写，细节见第 8 节（D4、G13）。
- STD6 压缩器：summary（到阈值就用 compact 提示词做摘要）、none。阈值由压缩器自己判断。
  - D12 默认值：到窗口的 75% 触发，用 `[roles] small` 指的小模型，经 `CompactCtx.model` 调（R21）。
  - 切点只从内核给的 `cuts` 里选（N44）；`cuts`、`force` 都在 `CompactCtx` 里，`cuts` 为空就不压（R21）。
  - 摘要上的 `labels` 在 Phase 1–2 恒为空；标签的处理推到 Phase 3（D1）。
- STD7 测试用的假模型服务：一个按脚本应答的本机 OpenAI 兼容服务，命令行的验收脚本用它，不花钱、不联网（N18）。
  - D9 用 tokio `TcpListener` 手写（能分块、能中途断、能慢速），放在 agent-std 的 `testkit` feature 里，agent-std 的测试和 agent-cli 的验收测试共用。`testkit/fake_server.rs` 在交付的骨架里就是真实现，冻结（X2）；自测 `crates/agent-std/tests/fake_server_selfcheck.rs`，三个系统上都要过，不依赖某个系统才有的错误种类。
    - 服务器跑在自己的系统线程和自己的单线程 tokio 运行时上，`start`、`stop` 是同步函数：同步测试、任何 flavor 的异步测试、测试线程在等子进程（验收测试起真的 `openagent`）时都能用。理由：跑在调用方的运行时里，测试线程一阻塞就挂住。
    - 回显：`start()` 时查，块里有占位符而没给 `echo_header`，或者给了 `echo_header` 而哪一块都没有占位符，都报 `InvalidInput`。请求里没有那个头：记一次“回显落空”，从 `stop()` 的结果里报出来。
    - `remaining()`：没用掉的脚本条数（和运行时那几个测试替身同名，R19）。`stop()` 返回带 `#[must_use]` 的 `FakeSummary { served, unserved, exhausted, echo_missing, bad_requests }`，配一个 `assert_script_exactly_used()`：`unserved`、`exhausted`、`echo_missing` 有一个不是 0 就 panic，固定英文，带各项数字。写卡的规矩：每个测试以 `server.stop().assert_script_exactly_used()` 结尾，故意测“脚本用完”的除外；不许只靠 `Drop` 结束，必须调 `stop()` 并检查汇总。
    - 结束方式是一个封闭的枚举 `FakeEnd { Clean, CutAfter(usize), StallAfter(usize), CloseBeforeHead }`：发完正常结束；发完前 n 块就断开（0 = 只发响应头）；发完前 n 块就不再发、连接一直开着直到服务器停；读完请求就关连接、什么都不回。理由：冻结以后再加字段会弄坏所有写好的测试；传输层失败的重试、流的空闲超时都要靠它测。
    - 块是字节（`Vec<Vec<u8>>`）：保留用 `&str` 的构造函数，另有按字节给块的构造函数。理由：一个汉字被拆在两次读里是流式解析最常见的 bug。另有 `with_header`、`with_end`、`with_delays` 三个链式小函数；文档里说明不要用结构体更新语法去改 `headers`。
    - 文档写明：不要和暂停的时钟一起用（时钟暂停时 tokio 一空闲就把时间往前跳，客户端的超时会在服务器读到请求之前触发）；被客户端放弃的那次尝试照样用掉一条脚本；并发请求谁拿到哪一条不保证；请求没发完而连接开着时服务器一直等，`stop()` 会结束它。
    - 自测里“延迟”那条要能查出“睡够总时长再一起发”：逐块断言到达时刻的下限，再断言相邻两块的到达间隔不小于延迟的一半；不断言上限。这条在忙的 CI 机器上可能误报，误报就把延迟调大（记进没核实的清单，第 16 节 P0-6）。
  - D9 MCP 的测试服务器是 Python 3 标准库脚本 `crates/agent-cli/tests/fixtures/mcp_echo.py`，三个系统都跑。理由：Windows 正式支持，MCP 在 Windows 上起子进程的那条路（按 `PATHEXT` 找程序、作业对象、管道）必须有一个真测试守着；X26 也不许按系统关掉测试。
    - 测试按顺序试 `python3`、`python`（`os::find_program`），用 `<它> -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)"` 能以 0 退出的第一个（躲开 Windows 上指向应用商店的空壳和老系统上的 Python 2）；都不行就失败并说明要装 Python 3，不跳过。
    - 脚本用二进制方式读写标准输入输出（`sys.stdin.buffer`、`sys.stdout.buffer`），行尾只写 `\n`，每条写完就 flush。
    - 仓库的工具本来就要 Python 3（`plan.py`、参考模型），不算新依赖。GitHub 三种 runner 的镜像都带 Python：没在真的 CI 上核过（没核实的清单，第 16 节 P0-6）。
- D13 不做遥测输出。以后按 OpenTelemetry GenAI 的名字做一层映射（那套约定还是 Development 状态，不直接当内部格式）。

## 7 命令行（agent-cli）

- `openagent`：交互模式（按行读、流式打印、遇到要批准就问 y/n）。Ctrl-C 一次是立刻停，再按一次退出。从标准输入读一行时去掉行尾的 `\r\n` 或 `\n`。
  - C5 交互模式留在 Phase 1（行模式，批准只有 y/n），不进 A1–A7，由命令行自己的测试守着。
- `openagent -p "<话>"`：跑到停稳就退出。遇到 `Ask` 一律停下、退出码 2（G6）。提示词只有短参数 `-p`。
- 常用参数：`--json`、`--resume <id>`、`--session-id <id>`、`--session-dir <目录>`、`--profile <名字>`、`--model <名字>`、`--approve <seq>`、`--reject <seq>`、`--continue`、`--end`、`--max-steps <整数>`、`--max-cost <数>`、`--debug`。Phase 2 加 `--agent <角色>`、`--request-id <id>`、`--pack <目录>`（G9）。
  - N58 Phase 1 命令行不开改参数的口子：`--approve` 只批原参数。`edited_args` 内核带着走、运行时处理。
  - `--approve <seq>`、`--reject <seq>`：对那次停下（seq 为 `<seq>` 的那条 `Suspended{Approval}`）的全部调用生效；只批原参数。
  - `--max-cost <数>`：十进制的货币单位（例如 `2.5`），精确换成百万分之一（`cost_micros`），最多 6 位小数，多了报用法错。`--max-steps <整数>`。
  - `--debug`：命令行给运行时一个写 stderr 的诊断出口（RT1 的 `Diagnostics`），运行时的诊断（每件事的开始和结束、重试、钩子耗时）按行写到 stderr，不改 stdout 和退出码。细节由命令行 spec 定。
  - C2 `--session-id <id>`：不存在就用这个编号新开；已存在就等于 `--resume <id>`。编号格式见 G12。`--request-id` 是 Phase 2 加的开关（R2-5、P2-5）；Phase 2 起两个配着用，工厂重试不会开出第二个会话。Phase 2 的 `--agent` 碰到已有会话时只核对角色：和开会话时的一样就接着做，不一样（或那个会话没用角色）报用法错；所以工厂用同一条命令重提照常能用。角色的那段话只加在会话的第一条用户消息前面。内核的 `request_id` 去重 Phase 1 就有（T1），Phase 1 的命令行没有开关去传它。
  - C3 `--resume <id> -p "话"` = `Send`，然后：
    - 停在 `Paused` 或 `Interrupted`：发 `Resume{Continue}`。
    - 停在 `Budget`：带了 `--max-steps` 或 `--max-cost` 就发 `Resume{Budget}`（值是新的上限，绝对值），没带就退出码 5。只带了一个时，另一个沿用会话现在的上限（命令行从补发的事件里算：`SessionStarted.limits` 和之后每条 `Resumed{Budget}`）；命令行没有去掉上限的开关。
    - 在等批准：带了 `--approve`/`--reject` 就发批准，没带就退出码 2。
  - C4 `--end`：发 `Cancel{End}`。
- C1 进程收到 SIGINT、SIGTERM（Unix 还听 SIGHUP）时：
  - SIGINT = `Cancel{Now}`，再来一次直接退出。
  - SIGTERM = `Cancel{Graceful}`，再来一次 = `Cancel{Now}`。
  - 停稳后按正常退出码退出。
  - Unix 上 SIGHUP 等同 SIGTERM；只在 stderr 是终端时登记（`nohup` 靠启动前忽略 SIGHUP，会把 stderr 改到别处，程序自己再登记会盖掉它）。
  - Windows 上：Ctrl-C 等同 SIGINT；Ctrl-Break、关窗口、注销、关机等同 SIGTERM。信号的接法写在 `agent-cli/src/os_signals.rs`（X26）。
- 子命令 `openagent list <表>`、`openagent sessions`、`openagent doctor [--json]`。`--continue`、`list`、`sessions` 和 `-p` 的其余细节由命令行 spec 定。子命令前面写了只对对话有意义的开关，是用法错（退出码 1）；Phase 1 的卡照这个做，写进 `11-cli.md`。
- `openagent --version` 输出一行 `openagent <版本号> (<系统> <CPU>[, <提交>])`：提交由发布作业经环境变量 `OPEN_AGENT_BUILD_COMMIT` 在编译时给，没有就不显示。版本号的规则见第 16 节 P0-6。
- `openagent doctor [--json]`：只查这台机器具不具备跑起来的条件，不联网、不花钱。退出码只回答“装得对不对”，不回答“配没配好”。
  - Phase 0 查四样，名字固定：`version`（版本号、系统、CPU、提交）、`home`（全局目录能不能写）、`sessions`（会话目录能不能写和上锁）、`shell`（找不找得到 shell）。
    - `home`、`sessions`：Unix 上目录已经存在、别的用户能进的，报 `warn`（G16）。上锁的检查另开第二个句柄，要求它拿不到锁；它也拿到了锁，报 `warn`（同一个进程里分不出“锁完全不起作用”和“锁按进程算”，一些网络文件系统是后一种；单个 `openagent` 照常能用）；锁文件打不开、第一把锁上不了才是 `fail`。已知限制：在这种文件系统上，“同一个会话不能被两个进程同时打开”只能尽力而为。
    - `shell`：配置了 `[env.local] shell` 就只查配置的那个（`doctor_config::configured_shell()`，Phase 0 是返回 `None` 的桩，Phase 1 的卡填；配置了却找不到报 `fail`，说明是 `os::CONFIGURED_SHELL_NOT_FOUND`），没配置按 STD2 的顺序找。找到了跑一次 `echo`，10 秒超时；读输出放在另一个线程，和等待共用这 10 秒（不会挂住）；子进程的环境变量用 G11 的白名单（`os::env_allowed`），和真正的会话一致。找不到报 `fail`，说明怎么装（STD2）。时限 10 秒的理由：Windows 上 Git Bash 冷启动加杀毒扫描可能接近 5 秒。已知限制：Windows 上超时只杀得掉外层的 `bin\bash.exe`，里层的活到 `echo` 跑完（整组杀要等 Phase 1 的 `os_spawn.rs`，D5），现在不改。
  - 输出顺序固定：Phase 0 的四项永远排最前，后面各 phase 加的接在后面；`--json` 的 `checks` 同序。每样一行 `ok|warn|fail <名字>: <说明>`，说明文字里的控制字符转义，保证一项一行；有 `fail` 退出码 1，否则 0。`--json` 输出一个对象 `{"v":1,"ok":<布尔>,"checks":[{"name","status","detail"}]}`。
  - Phase 1 的卡在 `doctor_config.rs` 里加：配置、模型条目和密钥、MCP 服务的检查；`tls`（建一次 HTTP 客户端，STD1）；打出 `Config.warnings`（5.3）。装好以后不写配置文件也能跑：内置的模型条目编在程序里，设了对应的密钥环境变量就能用；哪个内置条目的密钥变量没设报 `warn`；一个都没设也只报 `warn`，说明里列出可以设的变量名，退出码仍是 0。`fail` 只留给装坏了的情况：全局目录或会话目录不能用、找不到 shell、配置文件读不了或不合法、`tls` 建不出客户端、配置了的 MCP 服务起不来。理由：R0-5 的部署冒烟每个 phase 都在没有密钥的机器上跑，要求 `doctor` 退出码 0。骨架里 `doctor_config.rs` 是桩，返回空清单，不 panic。
  - 冻结的验收测试 `deploy_smoke.rs` 每个 phase 都要过，所以只断言不随 phase 变的事：退出码 0；前四行是这四项且都是 `ok`；后面的行没有 `fail`；JSON 里 `ok` 为真、`checks` 不少于四项、前四项是这四项且都是 `ok`、没有一项是 `fail`（通则见 X2）。另有一条守“没做的命令不 panic”：`openagent sessions` 的退出码是 0 或 1，stderr 里没有 `panicked`（Phase 0 是那句固定提示，Phase 1 起是真的列表）。
- Phase 0 的包能做什么：交付的骨架里就是真实现的有 `--version`、`--help`、`doctor`、参数解析（`args::parse`）、退出码的数字（`Exit::code`）、入口的分派（`main.rs`）。其余命令（对话、`list`、`sessions`）在 Phase 1 对应的卡合并之前不许 panic：打印固定的一行英文 `openagent: this command is not available in this build yet (available: --version, --help, doctor)`，退出码 1。骨架里 `run::main` 就是这个函数体（不是 `todo!()`），Phase 1 的卡整个替换（X15）；门槛 G1 查 `crates/` 下的 `.rs` 文件里搜不到这句话（文档可以引用它，`11-cli.md` 要逐字写这句话；第 14 节）。
- 输出和输入：Phase 1 不输出颜色和光标控制码。命令行参数不是合法 UTF-8 时报用法错误（退出码 1），不 panic。已知限制：Unix 上名字不是 UTF-8 的路径没法当参数传。
- `--json` 每行一个 `Update`，带 `"v":1`。C4 最后一行带完整状态（含失败的 `class`），工厂靠它区分“密钥过期”和“过载”。
- 打印哪些事件：这次运行新开的会话从第 1 条打印；续开的会话只打印订阅之后的事件（按订阅流的 `head()` 分，RT8），不按事件上的时间分。
- 报错：每条一行写到 stderr，一律是 `openagent: <原文>`，配置错误也一样（以 `openagent: config error: ` 开头）。
- 文件的分工（第 17 节）：`run.rs` 只接线（读环境、分派、`list`、`sessions`）；`open.rs` 读配置、建名字表、开或续会话（`list`、`sessions` 只做到建名字表，不查权限档和模型）；`feed.rs` 读更新，一次性和交互共用；`oneshot.rs`、`interactive.rs` 各管一种方式；`errors.rs` 是报错的原文。测试经库（`lib.rs`）调函数，源码里不写 `#[cfg(test)]`。
- 退出码：

| 码 | 含义 |
|---|---|
| 0 | 停稳在 Idle；`--version`、`--help` 正常结束；`doctor` 没有 `fail` |
| 1 | 用法或配置错（含命令行参数不是合法 UTF-8）；日志版本比程序新（`UnsupportedLogVersion`，S6）；`doctor` 有 `fail`；Phase 0 的包里还没做的命令 |
| 2 | 等批准 |
| 3 | 不再使用，也不挪作他用（撤回了什么见第 19 节 N39） |
| 4 | 已暂停 |
| 5 | 预算用完 |
| 6 | 被中断或出错 |
| 7 | 会话被别的进程占着 |
| 8 | 会话已结束（`Ended`，C4） |

## 8 MCP 接入和跨进程钩子

- D4 MCP 客户端自己写，只做 stdio、只做工具：
  - 先发 `server/discover`（2026-07-28），探测超时 3 秒；整个握手（含退回）10 秒。退回 `initialize`（2025-11-25）照官方规范的兼容性条款：对方回的不是新规范自己定义的错误（不论哪个错误码），或者探测超时，就退回；对方回新规范定义的错误（例如版本不匹配）不退回，按下面的握手失败处理。理由：有现成标准照标准；旧服务器对不认识的方法回什么码并不统一。这一条已对着官方 2026-07-28 版的原文核过。
  - `tools/list` 带游标翻页；`tools/call`；取消通知。
  - 关闭顺序：关 stdin、等、再取消。取消靠 Env 整组杀进程（STD2 的 D5）：Unix 给进程组发信号；Windows 上本来就没有温和的信号，直接结束整个作业对象。
  - 起服务用 `ExecCommand::Program`（不经 shell），Windows 上按 `PATHEXT` 找可执行文件（STD2）。
  - 报文形状以官方规范为准，写进 spec。
  - 不用官方 Rust SDK。Phase 3 接远程 MCP 和 OAuth 时再用它（那部分不适合手写）。
  - 文件：`ext/mcp/` 四个文件、三张卡。`mod.rs` 是入口文件，照 X2 冻结，在骨架里写完：模块声明、`Mcp` 这个类型和它的 `impl Extension`，方法体只转调另外三个文件里的函数，自己没有逻辑。三张卡各占一个文件：`frame.rs`（stdio 帧）在前；`handshake.rs`（起服务、两代握手、列工具、关服务）和 `tool.rs`（`McpTool`：调用、结果换算、取消）都排在它后面，这两张可以并行。理由：入口文件归卡的话，并行的卡会同时改它。
- 服务带来的只有工具。外部进程的扩展在 Phase 1–3 只能是 MCP 服务器：它收不到事件流，状态自己存；harness 对它只保证两件事：调用途中它崩了，这次调用记成 `Unknown`、不重跑；下一次装配时重新握手（R17）。
- `tools/call` 的结果怎么变成 `ToolOutcome`：
  - 正常返回且 `isError` 不是 `true` → `Ok`；`isError: true` → `Error`；内容都按下面的规则转。
  - JSON-RPC 错误 → `Error`，文字是 `mcp error <code>: <message>`。
  - 调用发出后连接断了、服务器进程退出、或超时（超时先发取消通知）→ `Unknown`（结果不明，不重跑）。
  - 内容：`text` → `Text`；`image` → MCP 扩展先 `ctx.blobs.put` 存成内容块，`Image{blob}`；`audio` 和带二进制的 `resource` → 先 `ctx.blobs.put` 存成内容块，`Ref{blob, preview}`，`preview` 写类型和字节数；带文字的 `resource` → `Text`；`resource_link` → `Text`，写名字和 URI。`content` 是空的而 `structuredContent` 有值 → 把它序列化成 JSON 放进一个 `Text`；否则忽略 `structuredContent`。
  - 转完之后和别的工具输出一样，走采集封顶、钩子 3、截断。二进制在钩子 3 之前已经存成内容块（第 9 节如实写了这一点）；存不下的错误见 STD3 的 D1。
- G13 MCP 工具一律报 `External` + `Exclusive`、不带路径；服务器给的标注只进 `summary`。客户端不声明 roots、sampling、elicitation；服务器发来的请求一律答 method-not-found。MCP 服务器通过 `Env` 起进程。
- 工具清单在一次装配内固定；服务中途说清单变了也不理，下次装配才生效。
- R18 扩展交出来的工具（MCP）每次装配重新取，写进装配记录。旧调用指向的工具不在了，闸门答 `Invalid`。
- 握手失败只有一种处理，不分新旧：服务起不来、握手超时（整个握手默认 10 秒）、对方回新规范自己定义的错误（例如版本不匹配），都算装配失败，报出是哪个服务和错误原文，会话不开始。理由：用户配了的服务器悄悄缺席，模型的行为会不一样而没人知道。以后要允许“可有可无的服务器”，给 MCP 服务表加一个带默认值的键（例如 `required = false`），现在不加。调用超时由 MCP 工具自己按 `call_timeout_ms` 管：先发取消通知，再记 `Unknown`（D4）。
- 服务的子进程也走环境变量白名单（STD2、G11），要用的变量在配置里逐个写明。
- 测试：客户端的单元测试用内存管道接一个按脚本应答的假服务；真起子进程只在验收 A6 里测一次，夹具是 `crates/agent-cli/tests/fixtures/mcp_echo.py`（只用 Python 3 标准库，三个系统都跑，D9）。
- **跨进程钩子现在不做。** 钩子只有 Rust 的 `Extension` 接口这一种写法。原因：Phase 1 到 3 没有人用（工厂靠权限档和系统账户，个人助手的记忆、脱敏、检查都是 Rust）；自己定一套协议要定上下文怎么传、状态怎么还原、超时怎么算，是整份设计里最没想透的一块。
- C6 以后真有人要（比如开源后别人想不写 Rust 就加拦截规则）：在 agent-std 里加一个扩展 `ext/hooks.rs`，照 Claude Code / Codex 已有的写法：
  - 一个事件一条命令，标准输入给一个 JSON。
  - 退出码 2 表示拦下。
  - 配置只从可信层读。
  - 失败算拦下。
  - 内核、运行时、日志格式都不用动。

## 9 安全模型

**每个 phase 防什么，不防什么：**
- Phase 1、2（G10）：
  - 权限档和批准只防模型犯错和被网页内容带偏。
  - 放开 bash 之后，不防恶意仓库里的代码：它能改 `~/.open-agent`、能往 jsonl 里写、能留后台进程。同一台机器上的恶意进程也不防。
  - 要防恶意代码靠隔离。工厂的隔离约定见第 14 节：一个工人一个容器或系统账户、令牌权限收窄、不共用会话目录。
- Phase 3：加沙箱用户、保险箱、脱敏、设备签名、加密虚拟机；目标是员工、云厂商、模型厂商都看不到内容，分阶段做到：第 22b 步之前钥匙是本机文件（P3-8），拿得到这台机器的员工和云厂商就拿得到钥匙；第 22c 步之前模型厂商看得到发给模型的全部内容（O4）。
- 安装（Phase 0 起）：安装脚本核对的 `SHA256SUMS` 和包来自同一个发布页，只防下载坏了，防不了发布源被换；包也没有签名（第 16 节 P0-6）。

**规矩：**
- SEC1 层分可信和不可信（5.3 第 6 条）。不可信的层只能加新名字（G1）。提示词表只从可信层读（G3）。
  - 可信的配置目录进只读根，写文件的工具写不了。这些目录里的东西下次打开时带着权限生效（`config.toml` 里要启动的进程、权限档、角色）。它们本来就在根目录里面、读得到；列进只读根只多一个效果：`Env::resolve` 对它们的写一律回 `ReadOnly`（只读根放在根目录里面时只读根优先，R14），模型不能用写文件的工具给自己加权限。命令行开会话时按这个顺序放进 `ro_roots`（和前面放过的路径相同就不再放；前 3 项每一项都要是目录，各取真实路径，出错就跳过；项目的 `.open-agent`、`.agents`、`.git` 是目录时取真实路径，不存在或是文件时放 `<项目真实路径>/<名字>`）：全局目录下的 `skills`；主目录下的 `.agents/skills`（没有主目录就跳过）；全局目录本身，条件是它在项目目录里面；项目被列为可信时，项目的 `.open-agent`、`.agents`；项目的 `.git`，可信不可信都列，条件是真实路径在项目里面、又不是项目本身（`open::git_ro_root`；下一次跑 git 命令时，git 会执行 `.git` 里的钩子和 `config` 里的 `core.hooksPath`、`core.fsmonitor`、过滤器，跑的人是用户或跑道，不经过审批；模型不该能用写文件的工具在那里埋命令；链接到项目外的目录会让外面的文件不经审批就能读，链接到项目本身会把整个项目变成只读；工作树里 `.git` 是文件时能改成指向别的 git 目录，不存在时能写出 `.git/config`，所以这两种情况也列 `<项目真实路径>/.git`，悬空的链接不列）。不可信项目的 `.open-agent` 不列：那一层本来就带不了权限。不可信项目的目录不当 MCP 服务的启动目录。子会话的只读根沿用父会话的那一份（运行时把会话的只读根放进 `AssembleCtx.ro_roots`，`agents` 扩展从那里拿，P2-A），命令行只给主会话算。bash 能写这些目录，属于已写明的边界（G10：放开 bash 之后不防恶意代码）。
- SEC2 子进程的环境变量用白名单，按系统分（STD2、G11）；模型的 key 只在 Provider 里用；Provider 把密钥从任何出错信息里抹掉（G11）。白名单里有代理变量（两个系统，大小写两种写法），代价如实写在这里：代理地址里如果带账号密码，模型跑的命令能读到。
- SEC3 `Custom.owner` 由运行时填。
- SEC4 闸门取最严，出错超时算拒绝；钩子 3 只能删。
- SEC5 批准绑内容：凭证是 `susp_seq`，批准的是日志里记下的那份参数（或 `Resumed` 里记的改过的版本）；用过就失效；执行前再过闸门。用户在对话里说“可以”只是一条排队的消息，不算批准。
- G15 批准提示显示工具名和完整的有效参数，不只是 `summary`。
- SEC6 判断不了的调用按 `External` 处理，默认要问。MCP 工具一律报 `External` + `Exclusive`、不带路径，服务器给的标注只进 `summary`（G13）。
- G13 本地 MCP 服务器是完全可信的代码。它通过 `Env` 起进程；客户端不声明 roots、sampling、elicitation，服务器发来的请求一律答 method-not-found。
- SEC7 工具清单和系统提示词在一次装配内固定，防服务中途改说明。
- SEC8 默认不外发：没有遥测（D13）、没有自动更新、只连配置里写的地址。CI 里断网跑测试。
- SEC9 外面来的内容带 `origin`：模型看得到来源（消息前缀）；策略扩展从钩子 4 收到每条 `Inbound`（带 `origin`），可以据此在钩子 2 收紧。闸门本身不看 `origin`。标签字段保留，Phase 1–2 恒为空，标签的处理推到 Phase 3（D1）。
- SEC10 供应链：依赖白名单（内核列到间接依赖）、cargo-deny、锁文件、钉死工具链、TLS 用 rustls（`deny.toml` 禁 `openssl`、`openssl-sys`、`native-tls` 三个包；系统的根证书照用）。
- X14 内核的 lint 栏杆和依赖白名单（P0-1 建，CI 查；依赖白名单从 P0-1 起比（P0-1 的包是占位，依赖已写全），lint 栏杆写在内核的 `lib.rs` 里，从 P0-2 起生效）：
  - `crates/agent-kernel/src/lib.rs` 带 `#![forbid(unsafe_code)]`。
  - clippy 在内核里 `deny` 这 5 条：`wildcard_enum_match_arm`、`unwrap_used`、`expect_used`、`panic`、`indexing_slicing`。
  - 依赖白名单：`cargo tree -p agent-kernel -e normal --prefix none --locked` 的输出和 `crates/agent-kernel/deps.allow` 逐行比。现在是 11 个包：itoa、memchr、proc-macro2、quote、serde、serde_core、serde_derive、serde_json、syn、unicode-ident、zmij。
  - 全工作区不许开 `serde_json/preserve_order`，CI 查。
  - serde 和 serde_json 用默认特性（本机做过什么见第 15 节）。
- SEC11 子会话的闸门、无人值守、深度、用量和预算：见第 12 节 P2-A，全文只在那里写一份。
- SEC12 资源：
  - G14 输出在采集时就封顶：留头留尾，带总字节数。超过单个内容块上限的不存（Store 报 `BlobTooLarge`；`ingest` 记 `Gone{NotKept}`，STD3 的 D1）。read 有最大字节数，不读非普通文件。
  - 单条输出截断（3.9）；每个会话的内容块总量有上限，超了 `put_blob` 报 `BlobQuota`，那次工具结果记成 `Error`，经 `send` 进来的内容则这次 `send` 失败（STD3 的 D1）；订阅方慢了让它重读，不让它拖住会话。
  - 两个内容块上限都由 Store 把关，建 Store 时给（D1）。存成内容块的：被截断的输出的完整版（`ingest` 存）；图片和别的二进制（产生它的一方经 `Blobs::put` 存，RT9）。Phase 1 没有擦除操作。
  - 这些上限都在配置表 `[limits]` 里，键名定死，默认值如下（别处提到的默认值以这张表为准）：

| 键 | 默认值 | 管什么 |
|---|---|---|
| `tool_output_max_bytes` | 51200 | 给模型看的截断，对应内核 `TruncateLimits` 的 `max_bytes`（3.9） |
| `tool_output_max_lines` | 2000 | 给模型看的截断，对应内核 `TruncateLimits` 的 `max_lines`（3.9） |
| `capture_head_bytes` | 1048576 | 采集进程输出时留头的字节数，中间的丢掉，记总字节数（G14） |
| `capture_tail_bytes` | 1048576 | 采集进程输出时留尾的字节数（G14） |
| `blob_max_bytes` | 16777216 | 单个内容块的上限，超过的不存（Store 报 `BlobTooLarge`，`ingest` 记 `Gone{NotKept}`；STD3 的 D1） |
| `blob_session_max_bytes` | 1073741824 | 每个会话内容块总量上限，超了 `put_blob` 报 `BlobQuota`，那次工具结果记成 `Error`，经 `send` 进来的这次 `send` 失败（STD3 的 D1） |
| `read_max_bytes` | 10485760 | 比这大的文件 read 直接返回 `Error`，文字提示改用 bash 取片段（STD4） |

- 二进制内容和钩子 3（如实写）：钩子 3（遮盖）管的是文字；图片和别的二进制在钩子 3 之前已经由产生它的一方落成内容块（RT9）。钩子 3 删掉引用它的块以后，那个内容块没有人引用、读不出来（`Blobs::get` 只给日志里引用过的），但字节还在盘上，要等 Phase 3 的擦除和清理。工具被取消或进程崩溃也会留下没人引用的内容块，只占配额。
- G12 `SessionId` 必须匹配 `[a-z0-9][a-z0-9_-]{0,63}`（小写字母、数字、`_`、`-`，1 到 64 个字符，第一个是字母或数字），而且不是 Windows 的保留设备名（三个系统都查；清单和检查函数各只有一份，见 STD3 的 G12）。内容块的 hash 必须是 64 位小写十六进制。
- R14 `Env` 不降级：指定的 Env 起不来，会话就不开；本地 Env 找不到 shell 也算（STD2），Windows 上根目录不在本机盘符下也算（G7）。`Env::resolve(path, access)` 出了根目录就报错，除非是只读根（G5）且 `access=Read`；只读根在根目录里面时只读根优先，写回 `ReadOnly`（SEC1）。闸门第 1 步把每个路径换成 `resolve` 之后的规范路径，报错的调用是 `Invalid`（4.1 的 R14、R11）。路径检查一律对解析后的真实路径做；符号链接可以走，指到允许的根之外就拒绝（4.1 的 R14）。工具执行时再 `resolve` 一次。
  - 已知限制：批准的是根里的甲，执行前有人把路上的目录换成了链接，落到了根里的乙，Phase 1–2 挡不住。权限是护栏不是沙箱，要挡住得靠 Phase 3 的沙箱用户和虚拟机（P3-13、P3-I）。
- D5 已知缺口：子进程自己 `setsid` 逃出进程组，超时或取消时整组杀进程杀不到它。Phase 1 不支持命令结束后留后台进程（STD2 的 D5）。
- 已知缺口：macOS、Linux 上 openagent 被 `kill -9`，正在跑的命令会留在后台。
- G7 Windows 专有的路径处理从 Phase 0 起就做（5.6 的 G7）：用户和模型给的路径只收三种写法（相对路径、盘符加分隔符、Git Bash 写法），别的开头都拒绝（两个分隔符开头的，含 UNC 和设备路径；盘符后面不跟分隔符的；一个分隔符开头的）；会话的根目录和只读根必须在本机盘符下；规范路径不带 `\\?\` 前缀；路径的每一段都查名字合法性（结尾的点或空格、`< > : " | ? *`、控制字符、保留设备名），规范化的结果再查一遍，不合法的直接拒绝。
- G16 全局目录和会话目录在 Unix 上新建时权限是 0700（已有的不改；已有的、别的用户能进的，`doctor` 报 `warn`，第 7 节）；Windows 靠用户目录自带的访问控制，把全局目录指到共享位置是用户自己的事（已知限制，第 16 节 P0-6）。

## 10 扩展点目录（从大到小）

| 层 | 想加什么 | 怎么加 | 要不要重新编译 |
|---|---|---|---|
| 调用方 | 新的入口：界面、工厂适配、宿主、别的协议（ACP、A2A、把自己当 MCP 服务） | 说同一对“命令和更新” | 各自的程序 |
| 包（Phase 2，G9） | 一个领域的全套东西（编程、个人助手） | 一层目录，或一个带 `register` 的 crate | 目录不用，crate 要 |
| 6 个接口 | 模型协议、执行环境、存储、压缩器、工具、扩展 | 实现接口并登记；新的执行环境要实现 `Env` 的全部七个方法（没有默认实现，R1），要本地的文件行为就包一个 `LocalEnv` 转调 | 要（只编那个包） |
| 进程 | 工具（MCP 服务），任何语言 | 配置里加一行 | 不用 |
| 文件 | 模型、skills、提示词、权限档、MCP 服务、角色、命令 | 加一个文件 | 不用 |
| 字段 | 模型怪癖、厂商参数、工具 annotations、扩展自己的配置、标签 | 写进留好的口子：`compat`、`options`、`annotations`、`[ext.*]`、`Labels` | 不用 |
| 内核 | 新的会话行为 | 在 `decide`、`evolve` 里加分支 | 要，而且要走 3.11 |

**封闭集合，不做成可扩展的**：11 种事件、会话状态、挂起原因、消息来源、块的种类、拒绝原因、4 个钩子点、7 个调用、3 种触发器种类。它们封闭，编译器才能查漏，模拟测试才能测全。

**路由（router）的结论：一个都不进内核和运行时。**

| 要“选一个”的地方 | 做法 |
|---|---|
| 选哪个模型、挂了换谁 | 一个 Provider 实现，或者外面放网关。留好的口子：`served_by`、失败分类 |
| 进来的消息给哪个会话 | 宿主里的固定规则（Phase 3） |
| 调用走哪个工具 | 名字表 |
| 谁来批准 | 调用方 |
| 任务派给哪个 harness | 工厂 |

**循环工程和图工程要用的接缝（现在留好，现在不做）：**
- 循环：
  - 会话内自己接着干：`HookCtx` 没有运行时句柄（R4，钩子在驱动循环里同步等，调 `send` 会互相等死）。以后给 `Extension` 加一个带默认实现的方法（例如“要停稳时”），现在不做。
  - 会话外反复跑：调用方用 7 个调用加 `request_id`。
  - 定时再来：Phase 3 宿主的定时器到点给会话发 `Inbound{origin=Trigger{name}}`（P3-A）。Phase 1–2 没有定时。
  - 改提示词和 skill 再评测：它们都是文件，`evals/` 出分数。
- 图：
  - 模型自己拆：一条助手消息里几个 `agent` 调用。角色写了 `tools`、每一项都是只读的内置工具（`read`、`grep`、`find`、`ls`）的报 `Shared`，并发跑；别的（能写的、带 MCP 工具的、没写 `tools` 的角色，不带角色，`resume`）报 `Exclusive`，串行。不做工作树隔离（P2-A）。
  - 固定的图：像工厂那样在调用方里自己记账。
  - 节点之间传东西：子会话最后一条回答作为 `agent` 工具的结果交回父会话（P2-A）。内容块按会话放，不跨会话引用（D1）。
  - 带格式的结果：做成一个工具（子会话必须调它来交结果，工具参数的格式就是要的格式），不给内核或运行时加字段。
- P2-A 子 agent 是**同步内联**的工具调用，全文只在第 12 节 P2-2 下写一份，这里不重复。Phase 3 的后台子会话见 P3-3（P3-A）。

## 11 harness 零件清单

| 零件 | 在哪 | 哪个 phase | 以后怎么长 |
|---|---|---|---|
| agent 循环 | 内核 decide/evolve + 运行时驱动循环 | 1 | 内核加分支 |
| 模型接入 | 模型协议表 + 模型表 | 1 | 5.7 的三档 |
| 工具 | Tool 接口 + 工具表 + inspect/闸门/执行 | 1（4 个），2（+4） | 进程、MCP、新包 |
| 上下文 | 4.5 的五步 | 1 | 新压缩器、新注入扩展 |
| 压缩 | Compactor 接口 | 1 | personal（3）、清工具结果式的压缩 |
| 截断 | 内核纯函数 | 1 | 上限可配 |
| 会话持久化和恢复 | 事件日志 + Store | 1 | db（3） |
| 权限和批准 | permissions 扩展 + 权限档 + 内核的批准流程 | 1 | 检查助手（Phase 3，只读的角色，只给意见，不是扩展）；别的规则引擎当扩展 |
| 钩子 | 4 个钩子点（Rust 接口） | 1 | 跨进程钩子（第 8 节） |
| 插件（包） | 一层目录 | 2（G9） | 5.4 |
| skills | skills 扩展 | 1 | 助手自己写（3） |
| 说明文件 | instructions 扩展 | 1 | — |
| MCP | mcp 扩展 | 1 本地，3 远程 | — |
| 配置分层和可信 | config/ | 1 | 入口程序给层 |
| 排队和打断 | 内核 | 1 | — |
| 预算和花费 | 内核 + 模型表价格 | 1 | 每日上限（3） |
| 定时和后台 | Phase 1–2 没有；宿主发 `Inbound{origin=Trigger\|Assistant}`（P3-A） | 3 | — |
| 命令行和无人值守 | agent-cli | 1 | — |
| 测试替身和评测 | testkit、evals/ | 1 | — |
| 子 agent | agents 扩展 + agent 工具（同步内联，P2-A） | 2 | 图工程 |
| 角色 | 角色表 | 2 | — |
| 命令模板 | 命令表 + agent-std 的展开函数（调用方在 `send` 前调，P2-B） | 2 | — |
| 计划模式 | 只读权限档 readonly（Phase 1 就有：--profile readonly），不加机制；要专门的提示词就写一个角色文件（Phase 2 的 --agent），不内置 | 1 就能用 | — |
| 常驻、触发、通知 | agent-host | 3 | — |
| 跨会话记忆 | memory 扩展 | 3 | — |
| 秘密 | Secrets 来源；保险箱 | 1 环境变量，3 保险箱 | — |
| 沙箱 | Env 的一个实现 | 3（vm） | 本机沙箱环境 |
| 观测 | 事件日志 + 用量 + `--debug`；不做遥测输出（D13） | 1 | 按 OpenTelemetry GenAI 的名字做一层映射（D13） |
| 思考强度 | 模型请求里的一个档位 | 1 | 各家怎么映射写在 compat |
| 装配记录 | 运行时的 Custom 事件 + 内容块 | 1 | — |

- 压缩一行里“清工具结果式的压缩”这条生长路径照留，但有代价：`Compacted{upto, summary}` 表达不了它，到时要给 `Compacted` 加一个带默认值的字段（例如 `cleared: [CallId]`）和一条视图规则；加带默认值的字段旧日志照样能读。Phase 1–2 不做。

**先不做、位置留好的**：跨进程钩子（一个扩展）、手动压缩（内核加一个输入）、子目录里的 AGENTS.md 按需加载（instructions 扩展用钩子 1 注入）、命令行带附件、长会话的状态快照（位置是 Store 加一个缓存；不做：打开时从 seq 1 边读边折，实测 5 MB 的日志折一遍 3.8 毫秒，一年的量是秒级，到分钟级之前不做）、长会话的内存（Phase 3 第 17 步做：驱动只留最后一次压缩边界之后的事件，更早的补发从 Store 读；内核 `view` 的约定已经允许这样的后缀（3.8），内核不用动；执行器读日志只有三种读法：经 `view`、经 `find_call`、从后往前按事件种类找，不按下标取，所以到时不用动它们）、钩子 1 看压缩后的视图（`HookCtx` 加一个字段）、进程死在中途留下的临时文件的清理（拿到写锁时顺手清）、把厂商报的“丢了哪些思考块”写进诊断（`ModelDelta` 加一个变体）、按模型条目配图片的张数和像素上限（`compat` 加键；内置的 DeepSeek 条目因此先不开图片）、会话分叉和回退（到时加字段，旧日志照读）、文件快照撤销（用 git）、后台进程（一组工具）、待办清单工具、联网搜索（走 MCP）、工具太多时按需加载（两个工具：找工具、代调工具）、写代码批量调工具、提问工具（等回答的机制随总原则 2 撤回，要做时走总原则 2 的“以后真要加”：新事件变体 + 版本号加一）、订阅额度登录、TUI。除了手动压缩和提问工具，这些都不用动内核。

## 12 Phase 2 增量

- P2-1 `tools/grep.rs find.rs ls.rs`，用 Rust 库实现，不依赖外部程序。库用 ripgrep 的库：grep-searcher、grep-regex、grep-matcher、ignore，加上 Phase 1 已有的 globset（见第 18 节）。
- P2-2 `ext/agents.rs`：登记 `agent` 工具；读 `agents/*.md`（开头字段：name、description、model、tools、profile、effort、skills）。子 agent 按 P2-A 做：
  - P2-A 子 agent 是**同步内联**的工具调用：
    - `agent` 工具是普通的同步工具：开子会话、发任务、等它停稳、把最后一条回答作为结果返回。用量用 `ctx.add_usage` 报给父会话。父会话的这个调用一直是 `Running`。
    - 子会话的第一条事件带 `parent { session, call, depth }`（Phase 2 加的字段，`#[serde(default)]`）。根会话深度 0，子会话深度 = 父 + 1；深度等于上限（默认 2）的会话不能再开子会话（`agents` 扩展在钩子 2 里 `Deny`）。
    - 父被 `Cancel{Now}`：工具收到取消信号，对子会话发 `Cancel{Now}`，自己返回 `Unknown`。父被 `Cancel{Graceful}`：工具对子会话发 `Cancel{Graceful}`，子会话停稳后返回 `Error`，文字带子会话编号，说明可用 `resume` 参数接着做；这句英文原文逐字定在 spec `14-phase2.md`。
    - 父进程被杀：恢复时这个调用是 `Unknown`（规则不变，不重跑）。`agents` 扩展在子会话开始时发一条 `Custom{kind="child_started", data={call, child}}`；恢复后它在钩子 1 里注入一句固定的英文（意思是“调用 X 的子会话 Y 被中断，可用 `agent(resume=Y)` 接着做”，原文写在 spec `14-phase2.md`）。`agent` 工具带 `resume` 参数时打开已有子会话并 `continue_`。
    - 子会话在每次 `agent` 调用结束时就关掉（`close`，R15）：否则长时间运行的父会话会攒下一堆子会话和它们的 MCP 进程。所以 `agent` 带 `resume` 参数时总是重新 `open`；碰到 `Locked`，说明这个子会话正被另一个调用用着，工具返回 `Error`。`close` 的效果和 RT11 的收尾一样，只是订阅流正常结束、不带 `Stopped`；不落任何事件，在途的事等同进程被杀（下次 `open` 走 `Recover`），所以调用方应该先等停稳再关。Phase 3 的宿主卸掉空闲会话也用它。`14-phase2.md`、`15-phase3.md` 照这条写。
      - `agent` 工具保证这次调用不管怎么结束，子会话都会被关掉，分三种情况。正常：子会话停稳后关。收到取消信号：先对子会话发 `Cancel{Now}`，等它停稳再关。工具自己的 future 被丢掉（宽限期到了，RT10）：靠一个丢弃时执行的守卫另起一个任务去 `close`（在途的事等同崩溃，下次 `open` 走 `Recover`）。理由：不关的话，子会话的驱动循环会在后台接着跑、接着花钱。
    - 子会话一律无人值守：开子会话时 `SessionConfig.ask` 直接给 `Deny`（4.2）。Phase 3 由宿主跨会话列出等批准的，那时再放开。
    - 子会话的只读根 = 父会话的只读根，原样：`agents` 扩展在 `assemble` 里把 `AssembleCtx.ro_roots` 记进这个父会话的状态（和它记“待续的子会话”放在一起）；`agent` 工具开子会话时的 `SessionConfig.ro_roots`、续子会话时的 `Overrides.ro_roots` 都用这一份。子会话装配时拿到的 `AssembleCtx.ro_roots` 就是这一份，所以孙会话也一样。命令行不用另算、也不用传给扩展，`Agents::new` 不带 `ro_roots`。理由：只读根是这个会话的事，源头只有一个（开会话时给的那一份）；扩展在 `register()` 里构造时，命令行还没算出只读根。
    - 子会话的闸门 = 父会话的权限档 + 角色的权限档，取最严。角色的工具必须是父会话工具的子集。
    - 子会话的扩展 = 父会话的，只有一处例外：角色写了 `tools`、里面没有 MCP 工具（名字不含 `__`）时去掉 `mcp`。理由：MCP 工具不按会话的工具清单筛，`mcp` 扩展装配时把每个服务的工具都交出来；不去掉，只读角色的子会话也拿得到全部 MCP 工具（`inspect` 却报 `Shared`、会和别的子 agent 同时跑），每个子会话还各起一遍所有 MCP 服务的进程。
    - 预算：子会话的 `max_cost_micros`：父会话有上限时 =（父的上限 − 父已花的）÷ 并发上限（默认 4）；父会话没有上限时，子会话也没有。并发超过上限的由 `agents` 扩展在钩子 2 里 `Deny`。
    - 步数：子会话的 `max_steps` 不设，和没带 `--max-steps` 的普通会话一样（配置里没有步数的默认值，G6），和父会话的步数无关。角色文件不加预算字段。
    - `inspect`：角色写了 `tools`、每一项都是只读的内置工具（`read`、`grep`、`find`、`ls`）才报 `Shared`；别的（能写的、带 MCP 工具的、没写 `tools` 的角色，不带角色，`resume`）报 `Exclusive`。不做工作树隔离。`effect` 报最低一档 `ReadOnly`：`agent` 工具本身不碰外部，子会话里的每个调用各自过子会话的闸门。`summary` 和别的工具一样是给人看的一句话，原文写在 spec `14-phase2.md`（`agent` 是 Phase 2 的工具）。
    - 自带的权限档对 `agent` 工具默认放行，所以 `default = "ask"` 的父会话开子 agent 不会停下等批准。
    - 门槛 G2 加验收 A8：父会话带着两个子会话在跑时被杀，`--resume` 之后接着做完（用照脚本回答的假模型）。
- P2-3 命令（P2-B）：`/名字 参数` 的展开由调用方在 `send` 之前做，用 agent-std 提供的纯函数（放在 `config/commands.rs`），日志里加标签 `command:<名字>`。没有 commands 扩展。命令只留文件表。
- P2-4 write、edit 的 `inspect` 改报 `Keyed{key=路径}`：工具只管把同一个字面路径既放进 `paths` 又放进 `key`，不用自己算统一写法；闸门把键换成规范路径再转小写（R11 第 1 步），同一个文件写法不同也是同一个键。Phase 2 不另加卡，`P2-S03` 的用例照这个写。
- P2-5 命令行加 `--agent`、`--request-id`、`--pack`（G9）。发布和安装不在这里做：Phase 0 起就有（R0-5、第 16 节 P0-6），这一段的功能经同一条路发出去，版本 `0.2.x`。发布目标（P2-C）就是 P0-6 那张平台表：三个系统都正式支持，Windows x64 不再是预览（D11）；链接方式、TLS 库的退路也都在 P0-6 和第 18 节。
- P2-6 `prompts/coding.md` 和 4 个新工具说明；`evals/coding/`。
- 内核和运行时的接口只加可选的字段和枚举值，已有的不改：`SessionStarted.parent`、`SessionConfig.parent`、`HookCtx.parent`、`Layer::Pack`；运行时另加一个方法 `close`（R15，不算在七个调用里）。内核这边只多一个数据字段：`SessionStarted.parent`（`#[serde(default)]`，内核不碰，谁第一次产生谁加，见总原则 3；加可选字段版本号不用加一，见 S6）。

## 13 Phase 3 约定

Phase 3 的需求取自 Anchor PRD 的底座层（10.4、10.8、10.9、8.2、8.4、PRIV-02）（P3-G）。

- 哪些现在定死、哪些 P3-0 开工前复审（N134）：
  - 现在定死：需求 R3-1–R3-12；以及 Phase 1–2 要照着做、到时改了就得回头改 Phase 1–2 的六条：所有异步的东西都以一条 `Inbound` 进来，内核不为 Phase 3 加“停”（总原则 2、P3-A）；擦除只换内容、不动结构（3.11、I6），`Store::erase` 以带默认实现的方法加（P3-9）；事件上的 `labels` 字段 Phase 1 就有、恒为空（3.3）；`view` 收最后一次压缩边界之后的后缀（3.8）；宿主只是又一个调用方，用七个调用和内核的收发类型（4.2、P3-1）；`agent-cli` 不依赖 Phase 3 的四个包，这四个包只承诺 Linux（R0-5）。
  - P3-0 开工前复审：本节其余的实现细节（宿主的命令表和配置键、后台子会话的预算算法、配对和设备的报文、数据库的表、进程加固的清单、通知、控制面）是按现在知道的写的。P3-0 开工之前，架构师按 Phase 1–2 的实际把本节和 `docs/04-spec/15-phase3.md` 复审一遍，要改的照 SP2 记新的 N 条、写新的 ADR。在那之前不再往 Phase 3 加细节。
  - 理由：Phase 3 离现在最远，还卡着 Anchor 没定的事（O4、P3-11）；Phase 1–2 做完会知道得更多。
- P3-1 **宿主 agentd**：一个进程，链接 runtime。对外是本机 socket 上的按行 JSON：`{id, cmd}` / `{id, ok|err}` / `{sub, update}`。宿主命令 = 会话命令外面包一层，再加：开会话、列会话、订阅、列等批准的、全部停下、解除停下、定时的增删列、状态。宿主自己的状态（定时、停下标记、设备）存在同一个库里自己的表里，不是内核事件。宿主运行日志只在本机、只记结构（P3-F）。
  - 命令表另有九条：`Deliver`（不指名会话的消息，按 P3-2 找会话再 `send`）、`Erase`（按标签擦，P3-9）、`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList`（设备，P3-14）、`SecretPut`、`SecretRemove`、`SecretList`（保险箱条目；只许设备通道和本机 socket，`value` 不进任何日志）。字段和 `ok` 的内容写在 spec `15-phase3.md`。各归哪一步：`Deliver` 第 16 步；`Erase` 第 18 步；`SecretPut`、`SecretRemove`、`SecretList` 第 20 步；`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList` 第 22a 步。
  - 配置：`config.toml` 的格式 Phase 3 一个键都不加，`openagent` 和 `agentd` 读同一份。宿主自己的设置放 `~/.open-agent/agentd.toml`（只有 `agentd` 读，严格）：`watchdog_minutes`（默认 30）、`max_running`（默认 4）；`agentd.toml` 不存在时两个键都取默认值。每日上限是扩展 `limits` 自己的配置：`[ext.limits] daily_cost_micros`；没写 = 不设每日上限（`limits` 扩展什么都不拦）。远程 MCP 是扩展 `remote_mcp`（`agent-personal/src/mcp/remote.rs`）：`[ext.remote_mcp.servers.<名字>]`，键 `url`、`secret`（保险箱里那条令牌的名字）；多一层 `servers`，是因为 `[ext.<扩展名>]` 这张表里的 `timeout_ms` 归运行时读（钩子超时，R7），服务名直接当键会和它撞。理由：命令行不依赖 Phase 3 的包，不该认识宿主的键；扩展的配置本来就走 `[ext.<名字>]`。
  - 远程命令行（`agent-cli/src/remote.rs`）是一台设备，走设备通道，第 22a 步做。它自己拼信封（`v`、`id`、`cmd`），里面的 `Command`、`Update` 用内核的收发类型；不设共享的协议包，也不往运行时里放宿主的类型，会不会走样由第 22a 步的端到端测试守。第 16 步到 22a 之间手动试宿主：本机 socket 是按行的 JSON，`socat` 之类直接连，`docs/host.md` 写一个例子。
  - 长会话：主助手的会话不换编号、不分段，日志格式和内核都不动。驱动只在内存里留最后一次压缩边界之后的事件（从 `Compacted.upto + 1` 那条起），更早的事件订阅补发时从 Store 读；内核 `view` 的入参约定允许这样的后缀（3.8）；`Prepare` 找最近一次用量时碰到 `Compacted` 就停，只看后缀结果也一样（R21）。这是第 17 步对 `agent-runtime/src/driver.rs` 的内部改动，接口不变。打开时照旧从 seq 1 边读边折，不把整段留在内存里；实测 5 MB 的日志折一遍 3.8 毫秒，一年的量（1 到 2 GB）是秒级，到分钟级之前不做状态快照。日志不自动删，用户按来源擦（P3-9）。
- P3-2 **进来的消息给谁**：带任务标签的给那个任务的会话；否则给这个账户的主助手会话，没有就开一个。
  - 检查助手是一个角色（`agent-personal/agents/checker.md`，只读）：主助手在交付前或做有风险的事之前用 `agent` 工具叫它复核；它的结论只是意见，不替人批准。拦危险命令靠权限档 `profiles/personal.toml`（`default = "ask"`，只放行只读的工具；Exec、External 的调用都要批准）；设备通道上没签名的批准拒收；本机 socket（权限 0600，并查对端 uid）上的 `Resume{Approval}` 不带签名，能连上它的只有宿主用户。理由：不做“模型替人批准”。被网页内容带偏的模型不能给另一个模型放行。
  - 助手自己写的 skill：经写工具写进主助手会话根目录的项目层（`<根目录>/.open-agent/skills/<名字>/SKILL.md`），下一次装配生效。这一层不可信：只能加新名字，盖不掉可信层的同名项；带不了要启动的进程、权限档和角色（G1、G2）。助手不写角色：不可信层的 `agents/` 不读（5.3 第 6 条），写进去的角色文件不会被加载；主助手要新角色，由用户放进可信的层。理由：角色带权限档和模型名，“只能收窄”要逐项比才守得住；skill 已经够助手积累做法。宿主从不把账户的工作目录列为可信。账户层 `~/.open-agent` 属于宿主用户，沙箱用户写不了。
- P3-3 **触发器 3 种**（P3-A）：内核里没有“等”。所有异步的东西都以“进来一条消息”的形式回来，开新的一轮。
  - 定时：宿主有定时器表。到点给目标会话发 `Inbound{origin=Trigger{name}}`。助手要“到点再来”，用 `schedule` 工具（`agent-personal/src/tools/schedule.rs`）向宿主登记一个定时，工具立刻返回；到点由宿主照上面发 `Inbound{origin=Trigger}`。
  - 外部消息：验过身份后发 `Inbound(origin=External)`。
  - 后台子会话：`agent` 工具带 `background=true` 时（第 17 步加这个参数，改 `tools/agent.rs`、`ext/agents.rs`）立刻返回子会话编号；子会话停稳后宿主给父会话发 `Inbound{origin=Assistant{session}}`。宿主把它的结果作为 `Inbound` 交给父会话之后关掉它（`close`，R15）；别的情况由空闲卸载兜底。
    - 花费有上限：一个父会话同时没停稳的后台子会话最多 `max_concurrency` 个（`agents` 扩展现成的键），超了 `agent` 工具答 `Error`。父会话的备忘里记每个在跑的后台子会话的上限，和已经停稳的后台子会话实际花掉的总数；开新的之前先对在跑的逐个问状态，停稳的把实际花费挪进总数。新子会话的上限 =（父会话上限 − 父会话已花 − 已停稳的后台子会话花掉的总数 − 在跑的后台子会话的上限之和）÷ `max_concurrency`，是 0 就照同步子会话那句报错。`agentd` 只有配了 `[ext.limits] daily_cost_micros` 才开后台子会话，没配时带 `background=true` 的调用答 `Error`，不替用户编一个默认数；管每日上限的扩展 `limits`（`agent-personal/src/ext/limits.rs`）和后台子会话同在第 17 步做，开了后台子会话就有它管。宿主开的每个会话，扩展清单最前面加 `stop`（P3-4），紧跟着加 `limits`，不看配没配 `[ext.limits] daily_cost_micros`（没配时它什么都不拦）；用户不用自己列，列了不重复加；子会话照抄父会话的清单，所以也有。理由：会话的扩展清单在第一条事件里定死，配了才加的话，配每日上限之前开的会话和它的子会话，在配上之后重启 `agentd` 时就不受每日上限管。宿主的库里只有宿主开的会话和照抄清单的子会话，所以打开会话时不用再查清单（理由见第 19 节 N122）。后台子会话只许顶层会话开：这个会话自己是子会话（有 `parent`，深度不小于 1）时，带 `background=true` 的调用答 `Error`（`agent` 工具在 `run` 里读到深度之后查，`inspect` 拿不到会话）；理由：后台子会话的结果由宿主交回开它的会话，而子会话一停稳就被关，孙会话的结果没人接。代价（如实写）：父会话自己的上限数的是自己的用量（含前台子会话经 `add_usage` 记进来的），它开的后台子会话合起来另有同样大小的上限，合起来最多两倍，另加每个会话最后一步的超出（预算在每一步之前查）；管总量的仍是每日上限。备忘只在进程里，`agentd` 重启后从零记起，重启前开的、还在跑的后台子会话不算进去，这一段只靠每日上限。报错原文和备忘的写法在 `docs/04-spec/15-phase3.md`。
    - `background` 这个键不从配置文件生效：`agentd` 建运行时时在 `RuntimeOptions.ext` 的 `agents` 表里把它设好（不管文件里怎么写）：配了 `[ext.limits] daily_cost_micros` 设成 `true`，没配设成 `false`（这时 `inspect` 报 `background is only available when [ext.limits] daily_cost_micros is set`）；命令行建运行时时把它从 `agents` 表里去掉（`11-cli.md#open` 第 11 步多一行，第 17 步的主干卡改 `crates/agent-cli/src/open.rs`）。所以 `config.toml` 里写了也没用，命令行下 `inspect` 照旧报 `background is only available in agentd`。理由：`openagent` 和 `agentd` 读同一份 `config.toml`，命令行没有人替后台子会话送回结果。
- P3-4 **全部停下**（P3-B）：落一个持久标记。标记在的时候，闸门对所有非 `ReadOnly` 的调用和 `agent` 工具的调用答 `Deny`（开子会话也是“开”）；不对所有会话发 `Cancel{Now}`；只读的事照常跑（对应 Anchor TASK-08）。标记在的时候不开、不续、不触发。重启后仍然停着。边界：已经开始执行的调用不打断，跑完为止；要立刻打断某个会话，对它发 `Cancel{Now}`。标记设上之前已经开着的子会话照样调模型、花钱，它们要写的调用和 `agent` 调用照样被拒。理由：只读的事要照常能看；一刀全取消会丢掉正在做的只读工作。
- P3-5 **开机恢复**：有停下标记时不打开任何会话，只通知。没有标记时，状态不是 `Idle`、`Ended` 的会话逐个 `Recover`；自动 `Resume{Continue}` 的条件：这次恢复没有产生 `Unknown`、恢复后的状态是 `Interrupted{Crashed}`。不满足的只通知。
- P3-6 **看门**：会话在跑但 `watchdog_minutes` 分钟（`agentd.toml`，默认 30）没有新的落盘事件，就 `Cancel{Now}` 并通知。
- P3-7 **并发槽**：按会话占用（同时在跑的会话数，上限是 `agentd.toml` 的 `max_running`，默认 4；屏幕数），空闲时放掉（N21）。一个登录账号同一时间只给一个会话用；最多 3 个屏（P3-F）。
- P3-8 **钥匙**：`KeyProvider` 接口，开发模式读本地文件（接口和这一种来源在 `agent-host/src/keys.rs`，第 16 步），22b 换成验明环境后领取（`AttestedKeys`，放 `agent-host/src/keys_attested.rs`，属第 22b 步，P3-0 不建）。一个文件只归一步。
- P3-9 **数据库存储 db**：SQLite 放在加密盘上。宿主开的会话和它们的子会话都存在这里：`agentd` 建运行时时在 `RuntimeOptions.ext` 的 `agents` 表里把 `store` 设成 `db`（不管文件里怎么写）。表：sessions、events（主键 session+seq）、feed（账户内总顺序）、blobs（内容可为空 + 失效原因）。开安全删除。
  - 擦除（P3-D、3.11）：Phase 3 的骨架 PR P3-0 给 `Store` 加带默认实现的 `erase`（连同 `EraseRequest`、`EraseReport`、`StoreError::Unsupported`），默认“不支持”；个人 Store（db）实现它。jsonl Store 不支持擦除。Phase 1 的 `Store`（4.1）里没有 `erase`；加的是带默认实现的方法，已有的 Store 不用改。
  - 按标签擦：看 `Inbound`、`ToolResult`、`AssistantMessage`、`Compacted` 上的 `labels`。命中的事件里的内容原地换成 `Gone{Erased}`，结构不动（I6 保证状态不变）。
  - 派生出来的拷贝一起擦：一条 `AssistantMessage` 被擦掉时，它里面那些调用留在别的事件里的拷贝也处理：`Suspended{Approval}` 里对应调用的 `summary` 换成一句固定的话，`Resumed` 里对应调用的 `edited_args` 去掉。要求重放不因此坏掉；具体步骤、重放时读到这些占位怎么办，见 `docs/04-spec/15-phase3.md` 8.2 节。
  - 收回 = 标记不可用但先留着，读出来是 `Gone{Withdrawn}`。
  - 擦除和收回对重放、视图、golden 的影响见 3.11：不加新的事件种类，也不加“内容被收回”的占位事件；审计（谁在什么时候按哪个标签擦了哪些会话）记在宿主自己的库里，不进会话日志。
  - “内容”指：各种块的正文、`ToolCall.args` 和 `raw`、`Thinking`、`Opaque.data`、`Compacted.summary`、`Custom.data`、出错信息。Store 的 `erase` 换得掉出错文字，但出错文字不带标签，按标签选不中它（见下面“管不到的”）。
  - 标签由运行时在第 18 步填（`effects/model.rs`、`effects/prepare.rs`、`effects/exec.rs`），Provider 和压缩器不经手：`ModelDone.labels`（落成 `AssistantMessage.labels`）= 这次发给模型的视图里每一条的来源事件的 `labels` 的并集；`Compaction.labels` = 被概括的那些条的来源事件的 `labels` 的并集；`ToolResult.labels` = 工具给的标签，并上发起这次调用的 `AssistantMessage.labels`，出错的结果（`ToolOutcome::Error` 不带标签）只有后一半。Phase 1、2 的输入都不带标签，并集是空。
  - 标签跟着内容进子会话、跟着结果回来（第 18 步）：开子会话时，第一条消息的 `labels` = 发起这次调用的那条助手消息的 `labels`（Phase 2 写的是空集，第 18 步改）；子会话交回来的结果（前台是 `agent` 工具的结果，后台是宿主发给父会话的那条 `Inbound`）带上子会话最后一条助手消息的 `labels`。这样按标签擦的时候，收到过这份内容的子会话也在“含这个标签的会话”里。改到的已交付文件（`agent` 工具等）和标签怎么交到工具手里，见 `docs/04-spec/15-phase3.md` 的改动清单。
  - Phase 3 之前的会话不能按标签擦。
  - 擦除和开着的会话：擦除前，宿主对每个含这个标签的会话：在跑的先 `Cancel{Now}`，等停稳，`close`；然后 `Store::erase`；原来开着的再 `open`（回来是 `Interrupted{Cancelled}` 的不自动续）。会话开着时 `erase` 拿不到这个会话的锁，返回 `Locked`。理由：驱动内存里、订阅的补发里还留着原文，不关掉就擦不干净。
  - 管不到的：厂商那边的副本、磁盘上的残留、整盘回滚（连同回滚之后被重做的外部动作）；别的事件里出错的文字（`Interrupted{Failed{message}}`、`Custom` 里 `hook_failed` 的 `message`）；闸门判不合法的调用，结果里的出错文字（内核落的 `ToolResult{Error}`，标签是空的）可能带参数的片段；诊断日志。
- P3-10 **派生内容**：摘要和记忆条目都带着来源标签；来源被擦除或收回，它们一起失效；摘要下次调模型前重做。
  - 个人版压缩保留“必须留”的条目（P3-F），靠 `CompactCtx.labels`（P3-0 加：视图里每条的来源标签）认出它们。
- P3-11 **记忆**：条目只存指向和提炼出的一句话，放在库里；钩子 1 里按相关度取几条注入；memory-keeper 角色在后台整理。（细节等 Anchor PRD 6.2 的摘录，见第 20 节 O16）
- P3-12 **保险箱**（库，在宿主进程里；P3-I）：
  - 密钥类型：自己的薄包装（底层用 zeroize，版本 P3-0 定），drop 时清零；不实现 `Debug`、`Display`、`Serialize`、`Clone`。不用 secrecy（两年没发版）。
  - 保险箱从不把明文交给会话。它只提供“代办”的操作：往浏览器字段里填、带着密钥发一次 HTTP（目的地在白名单里、不跟重定向）、签名。明文只存在于这些调用的内部。核对目的地；用一次记一笔。
  - 带密钥的请求不跟重定向（P3-E）。
  - 遮盖扩展向保险箱问“这段内容里有没有本会话用过的密钥”（P3-E）。
  - 进程加固（agentd 启动时做，做不到就不启动）：关掉 core dump（`RLIMIT_CORE=0`）；Linux 上 `PR_SET_DUMPABLE=0`，同 uid 的进程不能 ptrace；密钥所在的页 `mlock`；VM 不配交换区，或者交换区加密。平台相关的这几样只写在 `agent-host/src/os.rs`、`agent-vault/src/os.rs`（X26）。
  - 远程 MCP 的 OAuth 令牌只在保险箱（P3-F）。
  - 模型的密钥是单独的一条路：模型条目写 `key = { vault = "名字" }`，`VaultSecrets` 取出明文交给 Provider（只有 Provider 调 `Secrets::get`）。能走这条路的密钥由可信层的模型条目点名，沙箱里的会话改不了那份配置。明文在 Provider 里是普通的 `String`，用完就丢；HTTP 客户端里的那份副本清不掉，这一点写进用户能看到的说明。
    - 写法：P3-0 给 `KeyRef` 加 `Vault(String)`；命令行用的 `EnvSecrets::get` 遇到它回 `Err(SecretError{message: "vault keys are only available in agentd"})`；宿主里实现 `Secrets` 的是 `VaultSecrets`（`agent-host/src/secrets.rs`，`[P3-0→20]`）：`KeyRef::Vault(名字)` 从保险箱取，`KeyRef::Env(..)` 照 `EnvSecrets` 取。第 16–19 步宿主建运行时用 `EnvSecrets`；第 20 步的主干卡把它换成 `VaultSecrets`。
  - 外部审计要求时，保险箱拆成单独进程（P3-F）。
  - 泄露测试是第 20 步的检查（见第 16 节）。
- P3-13 **沙箱**：工具在另一个系统用户下跑，读不到保险箱和数据库。
  - 沙箱用户和宿主用户分开：沙箱用户读不到保险箱的文件、库、socket（0600 + 查对端 uid）（P3-I）。
  - 浏览器用单独的系统用户，CDP 只有宿主能连；或者填密钥的会话不给 exec 类工具（P3-E）。
  - 沙箱里的文件和进程以沙箱用户身份跑（P3-E）：帮手进程是 `agent-helper` 一个程序（`agent-personal/src/bin/agent-helper.rs`，平台相关的在 `agent-personal/src/os.rs`），系统服务以沙箱用户、浏览器用户各起一个实例（`infra/systemd/agent-helper@.service`）；沙箱的那个包一个 `LocalEnv` 做文件和进程的事，浏览器的那个只起浏览器、把管道交给宿主。细节到第 21 步的卡再定。
- P3-14 **通道**（22a，P3-C）：设备直接连宿主，不经控制面中转。双向认证的 TLS（rustls）；证书在配对时钉住。
  - 设备清单只在宿主的库里。新设备要已登记设备的签名（第一台用开机码：`devices` 表是空的时候宿主生成，即第一次启动，或者设备删光之后）。
  - 第一台设备的配对不是“谁先来信谁”：开机码是 16 个 base32 字符（80 比特），15 分钟有效，只能用一次，连错 5 次作废；开机码不上网。`Pair` 带 `payload`（设备在这条连接上看到的宿主证书公钥摘要、设备号、名字、公钥、证书摘要）和 `proof`（以开机码为密钥、对 `payload` 原始字节算的 HMAC-SHA256）；宿主核对摘要等于自己证书的、`proof` 对得上，再回一个同样以开机码算出的 `host_proof`，设备验不过就放弃这次配对。理由：中间人换了证书，摘要就对不上；中间人不知道开机码，改不了 `payload`，也造不出 `host_proof`。键名、报错原文见 `docs/04-spec/15-phase3.md` 9.1 节。配对的回答丢了可以重发：开机码用掉之后、它原定的 15 分钟有效期之内，宿主收到和登记时逐字节相同的 `payload` 和 `proof`，不改任何状态，再回同一个 `host_proof`（宿主为此记下登记时那段 `payload` 的摘要，到期就删；别的 `payload` 仍答 `Unauthorized`，不记错）；设备重发之前核对新连接上宿主证书的摘要等于 `payload` 里的那个，不等不发。过了 15 分钟，经本机 socket `RemoveDevice` 再重配兜底。
  - 加设备（`AddDevice`）：已登记的设备签名的内容是六个键 `account`、`device`、`name`、`public_key`、`cert_pin`、`at_ms`，名字和证书都签进去；宿主拒收 5 分钟内收到过的同一段内容（按摘要记），也拒收已经登记的设备号。理由：防重放，防签名之外的字段被换。新设备也钉住宿主：介绍它的那台设备把宿主的地址和自己钉住的宿主证书摘要（`host_pin`）一起交给新设备（怎么交是客户端的事，例如二维码），新设备第一次连接时核对宿主证书的摘要等于它，不等就不连，相等就钉住。
  - 本地 socket 权限 0600，并查对端 uid。
  - 设备通道上的批准要带设备的签名，宿主验过才交给内核；设备通道上没签名的批准拒收；本机 socket（权限 0600，并查对端 uid）上的 `Resume{Approval}` 不带签名，能连上它的只有宿主用户。签名盖的是设备发来的那段字节本身。那段字节是一个 JSON 对象，字段 `account`、`session`、`of`（等批准的那条 `Suspended` 的 seq）、`decisions`（整份，含 `edited_args`）。宿主先对这段字节验签，再解析，再核对 `account`、`session`、`of` 和当前等批准的那一条一致，不一致拒收。不引入“规范 JSON”：两边不需要各自重新序列化出同样的字节。内核事件里不记签名。
  - 没有“只改不批”这个操作。
  - 22b 再把服务端证书和运行环境的证明绑在一起。（N20）
- P3-15 **通知**：只带类别，不带内容，经控制面推送。
- P3-16 **控制面**：账户、虚拟机开关、叫醒虚拟机、推送。看不到明文，没有钥匙。
- P3-17 **探路**（Phase 1 过了就做，和后面并行）：只用 Phase 1 的命令行程序，在一台加密虚拟机里回答四件事：验明环境后拿钥匙走不走得通；关机再开机能不能接着跑；从开机到能用多少秒（Anchor 要 30 秒内）；每个账户每月多少钱。要花钱，做之前先问 owner。
- P3-I **VM 隔离**：
  - 一个账户一台 VM，不共用磁盘。
  - 宿主接口只走本地 socket 或钉住证书的通道。
  - 控制面只看得到结构，看不到明文。
  - 22a/22b/22c 的拆分不变；22b（机密 VM 探查）要 owner 先批钱。
  - 第 22b、22c 步的文件 P3-0 不建：`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs` 和 `agent-host/src/keys_attested.rs`（`AttestedKeys`）属第 22b 步，`agent-personal/src/provider/attested.rs` 属第 22c 步。P3-0 不写它们的桩、模块声明、`register()` 条目和依赖；这两步各自以一张主干卡开头，建桩并接线。理由：这两步要等 owner 批云上的钱、等 Anchor 的 Q-G1-13，可能不做；桩留着的话门槛 G3 的“没有 `todo!()`”永远过不了，和“22b、22c 没做不挡 23”矛盾。
  - 技术 PRD 的安全边界一节照 P3-12、P3-13、P3-I 写。

## 14 phase 之间怎么接

| 交什么 | 谁交 | 谁接 | 怎么保证不走样 |
|---|---|---|---|
| 事件日志格式 | 1 | 2、3、4 | golden 旧日志测试；版本号和版本闸（S6） |
| 命令和更新的 JSON | 1 | 工厂适配器、宿主接口、以后的各端 | 快照测试；`"v"` |
| 运行时库接口（7 个调用、6 个接口） | 1 | agent-host、agent-personal | 编译器 |
| Store 约定（`append` 的期望序号） | 1 定义 | 3 实现；3 另给 `Store` 加带默认实现的 `erase`（默认不支持），db 实现它（P3-9） | 同一套 Store 一致性测试，jsonl 和 db 都跑 |
| 配置的层 | 1 | 包（2）、账户目录（3） | `openagent list` 的快照测试 |
| 7 条验收 | 1 | 3 的宿主照原样再过一遍 | 同一批脚本换入口 |
| 退出码、`--json` | 1 | 工厂 | 快照测试 |
| 角色和子 agent（`agent` 工具、`parent` 字段） | 2 | 3（主助手；检查助手是一个只读角色，主助手用 `agent` 工具叫它；第 17 步给 `agent` 工具加 `background`） | 门槛 G2 的子 agent 测试（含 A8）钉住（P3-H） |

**步骤之间的依赖（P3-H）：** 第 16–23 步都在 Phase 2 的门 G2 和骨架 PR P3-0 之后。17 依赖 16；18 依赖 16（和第 11 步）；19 依赖 17（和第 11 步）；20 依赖 16；21 依赖 20；22a 依赖 16；22b 依赖 16（原来另依赖的第 13 步发布包，现在 Phase 0 起就有，P0-6），要 owner 先批钱；22c 依赖 22b，要 Q-G1-13 先定；23 依赖 17–21 和 22a，22b、22c 做了就一起验，没做不挡 23。所以 16 之后能并行的是 17、18、20、22a（22b 批了也可以同时做）；19 等 17，21 等 20。

**Phase 4 的多 harness 怎么接：**

Phase 4 要把 Claude Code、Codex 这类别的 harness 放进同一个工作台，有两条接法，Phase 0–3 都不用为它预留接口：
1. 当工具用：把它包成一个 `Tool`（或者经 MCP），在子进程里跑，输出走 `Progress`。会话还是 OpenAgent 的，批准、重放、擦除照常。
2. 当另一种会话来源：在宿主之上加一层适配，把它的事件流翻成同一套 `Command`、`Update` 的 JSON 交给前端。这种会话不经内核，没有重放和批准，前端要标明。

**工厂的隔离约定（G10）：**
- 这条管的是产品拿去处理不可信仓库的工厂部署。造 OpenAgent 自己的 8 条跑道是另一回事，见本节末尾的“跑道的隔离”。
- 放开 bash 之后，权限档和批准只防模型犯错，不防恶意仓库里的代码（它能改 `~/.open-agent`、能往 jsonl 里写、能留后台进程）。防恶意代码靠隔离。
- 一个工人一个容器或系统账户。
- 令牌权限收窄。
- 不共用会话目录。

**跑道的隔离（造 OpenAgent 自己用，X7、SP6）：** 仓库是自己的，模型会犯错但不是对手。8 条跑道共用一台专用执行机、一个系统用户、一个克隆下的 8 个 worktree（认领一张卡 = 建出分支 `task/<id>`）。隔离单位是整台机器：机器上只放这个仓库、一把模型 key、一个只能动这个仓库的 GitHub 令牌，令牌不传给模型进程。跑道循环取下一张卡用 `plan.py next --lanes 8 --running <正在做的>`，不用 `--lanes 100`。

**门槛：**
- 版本号什么时候改（规则全文在第 16 节 P0-6）：Cargo 里的版本只在为了发版的 PR 里改。现在是 `0.0.1`，G0 发的就是它；过 G1 的 PR 改成 `0.1.0`；过 G2 的 PR 改成 `0.2.0`；第 23 步（G3）过了改成 `1.0.0`。各 phase 的版本都经 P0-6 的同一条路发出去。
- 过门时打的 tag 就是发布用的 tag：`v` 加工作区版本（G0 是 `v0.0.1`，G1 是 `v0.1.0`，G2 是 `v0.2.0`；Phase 3 期间是 `v0.3.x`；第 23 步过了打 `v1.0.0`，这就是“冻结 v1.0”）。`v0.1-kernel` 这种名字不再用。理由：`release.yml` 由 `v*` 的 tag 触发，第一步就查 tag 等不等于 `v` 加 Cargo 里的版本。
- 门槛的两条搜索只搜源码：`crates/` 下的 `.rs` 文件里没有 `todo!()`、没有 Phase 0 那句固定提示（第 7 节）。文档可以引用这两样（`11-cli.md` 要逐字写这句话）。G1、G2、G3 都这样。
- G0：Phase 0 的 6 个 PR（P0-1 到 P0-6）都已合并；CI 全绿：三个系统（Linux、macOS、Windows）的全套测试是绿的（M10；Phase 0 没有红的测试，见 P0-5）；部署冒烟是绿的（P0-6）；`release.yml` 手动触发跑通一次：五个包和 `SHA256SUMS` 都产出，Linux 的两个包是静态的，Windows 的包不依赖 `VCRUNTIME140.dll`，每个包在对应系统上用安装脚本装上后 `--version`、`doctor` 通过（R0-5）；内核带 `#![no_std]` 编译通过，`crates/agent-kernel/src/` 里没有 `extern crate std`（X3）；内核的 lint 栏杆和依赖白名单检查通过（X14）；断网 CI 在 Phase 0 的 CI 里跑通过（X10）；`Send + 'static` 断言编过（R20）；第 17 节里标 `[P0-n]` 或 `[P0-n→k]` 的每个文件都已存在，且有一张卡管（X18）：Phase 1 的全部 `.rs` 源码（桩）和 Phase 1 的资产文件（`crates/agent-std/` 下的 `models.toml`、`prompts/system.md`、`prompts/compact.md`、`prompts/tools/{read,write,edit,bash}.md`、`profiles/default.toml`、`profiles/readonly.toml`，按 spec 写的真内容）；只标步号的 Phase 1 文件（第 17 节里方括号不带 `P0-` 的：测试入口文件 `crates/*/tests/*.rs` 和 `evals/` 等，由各自的任务卡建）这时还不存在，不在 G0 里，只要求有一张卡管；P0-5 的测试资产已进仓库。G0 不依赖 rust-pi（X19）。
- G1：7 条验收在 CI 里通过（三个系统，D11、M10）；14 条不变量（I1–I14）、PRD 5 例、测试向量（含 T16 全表）、旧日志、真杀进程测试通过；断网测试通过；`tools/check_rails.sh --gate g1` 通过：`crates/` 下的 `.rs` 文件里没有 `todo!()`，搜不到 Phase 0 那句固定提示（第 7 节、X15），也没有带“骨架”字样的 `allow(dead_code)`，根 `Cargo.toml` 里没有 `unused_dependencies = "allow"`（X15）；对 pi 的成绩表同模型不少于 20 个小任务、通过数不低于 pi 的 90%；版本改成 `0.1.0`、打 `v0.1.0`，不冻结。
  - PRD 5 例和期望的行为（X20）：
    - PROOF-02 结果不明的不重发（T14、I3）。
    - AUTH-07 旧卡片不能批（T6 `StaleApproval`）。
    - TASK-08 停下之后不自己跑（T1、T12）。
    - SAFE-03 秘密不进日志（R8，运行时测试）。
    - 9.4 嘴上说“可以”不算批准（等批准时 `Send` 只排队）。
    - 内核能测的四例（PROOF-02、AUTH-07、TASK-08、9.4）的数据由参考模型生成，放在一个文件 `crates/agent-kernel/tests/data/vectors/prd.json`，外形和别的 decide 向量文件一样，`run_decide_vectors("prd.json")` 直接跑；每例至少一条，名字以例的编号开头。PROOF-02：有一个 `Running` 的调用时来 `Recover`，落 `ToolResult{Unknown}` 和 `Suspended{Interrupted{Crashed}}`，不发 `Exec`；再来 `Resume{Continue}`，发出的事里没有这个调用的 `Exec`。AUTH-07：`Resume{Approval{of = 旧的 seq}}` 是 `StaleApproval`。TASK-08：停着（`Stopped{Paused}`、`Stopped{Interrupted}` 各一条）时来 `Send`，只落 `Inbound`，不发任何事。9.4：等批准时来 `Send`（内容是一句“可以”），只落 `Inbound`，阶段仍是等批准，不发任何事。SAFE-03 是运行时的测试，不用内核数据。
- G2：新工具、子 agent、命令的测试通过；子会话越权被拒；父会话被杀后接上（A8）；三个系统的部署冒烟通过，版本经 P0-6 的同一条路发出去（P2-5）；`evals/coding` 出成绩表。工厂那边的冒烟、AC-1..5、9 道工序在工厂仓库验。
- G3：第 16–22a 步和第 23 步的检查都过（第 22b、22c 步做了才查；各步的检查见第 16 节）；第 23 步过了冻结 v1.0。

**7 条验收（真命令行 + 假模型服务，A1 另加真模型版）：**
A1 做完一个任务。A2 中途立刻停，再继续，接着做完。A3 等批准时退出进程，再用参数批准，执行原批且只跑一次。A4 几个读并发，写同一个文件不乱。A5 一批跑到一半杀进程，恢复后记“结果不明”，不重跑。A6 现成的本地 MCP 服务能直接用（加工具）；一个 Rust 写的测试扩展能拦调用、能注入、重开后状态还在。A7 同一个会话中途换模型，接着做完。

**G2 另加 1 条（P2-A）：** A8 父会话带着两个子会话在跑时被杀，`--resume` 之后接着做完（用照脚本回答的假模型）。

## 15 验证方式表

编号 M1–M13（X16；原来和视图规则都叫 V，视图规则现在是 VW1–VW8）。

| 编号 | 方式 | 工具 | 跑在哪 |
|---|---|---|---|
| M1 | 单元测试和集成测试（都在各包的 `tests/` 里，源码里不写 `#[cfg(test)]`，X3） | cargo-nextest；doctest 另跑 `cargo test --doc` | CI：每个 PR 在 Linux、macOS、Windows 上都跑（M10） |
| M2 | 内核模拟：随机输入 × 每个落盘和动手之间的点模拟崩溃，查 14 条不变量（I1–I14）。逐点的崩溃覆盖放在这里（进程内，X9） | `tests/sim.rs`（第 2 步，`strong`）自带固定种子的生成器和 I1–I14 的检查，查 Rust 实现自己在“随机输入 × 崩溃点”下的性质。P0-5 给的是数据：参考模型从固定种子的随机运行里抽出深层的步，写成 `vectors/random.json`（外形和别的 decide 向量文件一样，`run_decide_vectors("random.json")` 直接跑；至少 200 条，取自广度搜索完整展开的深度之外，尽量铺满“输入种类 × 阶段”的格子，和已有向量重复的不要），两者互补 | CI |
| M3 | 测试向量：输入序列 → 期望的事件和要做的事；含“11 种输入 × 6 个阶段”全表（T16） | `crates/agent-kernel/tests/data/vectors/*.json`（每条规则一个 `tNN_<名字>.json`，从 `t01_send.json` 到 `t15_custom_emit.json`；U 的 `u_stale_usage.json`；另有 `table.json`、`evolve.json`、`view.json`、截断的 `truncate.json`（3.9）、PRD 四例的 `prd.json`、M2 用的 `random.json`），由参考模型（`repo/model/` 的 `gen_vectors.py`）生成；运行器 `run_decide_vectors`、`run_evolve_vectors`、`run_view_vectors`、`run_truncate_vectors`（`tests/common/mod.rs`） | CI |
| M4 | 旧日志兼容；`v` 大于支持的版本就拒绝（S6） | `crates/agent-kernel/tests/data/golden/v1/`（每个场景一份 `<场景>.jsonl` 加 `<场景>.expect.json`，场景名见第 17 节；由 `model/gen_golden.py` 生成）；运行器 `run_golden` | CI |
| M5 | 真杀进程：测试工具先写一个标记文件再阻塞，测试看到标记再杀进程（X9） | 集成测试起子进程再杀；定时器用 tokio 的暂停时钟 | CI：三个系统每个 PR（M10） |
| M6 | 验收脚本：真命令行 + 假模型服务（D9，agent-std 的 `testkit`） | agent-cli 的集成测试 | CI |
| M7 | 真模型验收和成绩表 | `evals/` | 每晚，要 key；`nightly.yml` 里调真模型的作业只有仓库变量 `NIGHTLY_LIVE` 是 `true` 时才跑，默认不跑（要花模型的钱，owner 批准后才开） |
| M8 | 断网：先 `cargo fetch`，再 `sudo unshare -n`（里面先 `ip link set lo up`）跑 `cargo test --offline`，覆盖 M1–M6（X10） | `ci.yml` 里单独一个作业 `offline` | CI（Linux） |
| M9 | 依赖白名单、cargo-deny、格式、lint、仓库检查脚本 | `cargo tree -p agent-kernel -e normal --prefix none --locked` 对 `deps.allow` 逐行比；全工作区不许开 `serde_json/preserve_order`；内核的 lint 栏杆（X14，第 9 节）；cargo-deny；rustfmt；clippy `-D warnings`；`repo/tools/` 里的检查脚本：`check_rails.sh`（全部 grep 类栏杆加内核依赖白名单对比。每个 PR 查：依赖白名单、`preserve_order`、`extern crate std`、tools/ 和 ext/ 里的 `std::fs`、`tokio::fs`、`std::process`、`crates/*/src/` 里按 `test` 分的 `cfg`（X3）；从 P0-5 起另查 `docs/tasks/frozen.json` 列的冻结文件里没有 `todo!()`、`unimplemented!()`（X2）。`--gate g1` 时加查 `todo!()`、带“骨架”字样的 `allow(dead_code)` 和根 `Cargo.toml` 里的 `unused_dependencies = "allow"`，只在门槛 G1 的检查里跑，不在每个 PR 的 CI 里跑，因为 Phase 0 到 Phase 1 结束前非内核的桩都是 `todo!()`，X15）、`check_paths.py`（文件归属）、`check_tdd.py`（两次提交）、`check_elision.py`（文档和代码里没有省略）、`spec_include.py --check`（spec 里引用冻结文件的代码和源码逐字一致；归卡文件的代码块是骨架时的桩，不查，X22） | CI |
| M10 | 三个系统全套测试；部署冒烟；发布构建 | 每个 PR：Linux、macOS、Windows 都跑全套测试；栏杆、clippy、deny、参考模型这些只需要跑一次的检查只在 Linux 上跑；部署冒烟三个系统都跑（第 16 节 P0-6）。发布构建（release 配置、musl、静态 C 运行库，`release.yml`）只在 tag、手动、每周定时的时候跑 | CI：每个 PR；发布构建见左 |
| M11 | 另一个模型评审每个 PR | Bugbot（和写代码的 DeepSeek 不是同一家的模型；只用它一个，不另加评审，X13） | PR |
| M12 | Store 一致性测试 | 同一套测试跑每种 Store（agent-runtime 的 `testkit`，R19） | CI |
| M13 | 连跑 7 天、红队、升级演练 | 脚本加记录 | Phase 3 |

- M10 的钱：私有仓库里 macOS 和 Windows 的 runner 按分钟计费、有倍率。每遍 CI（每个 PR、每次合进 main）三个系统都跑全套测试，没有省掉哪一路的开关（owner 定，O14）。
- 断网（M8）单独一个作业，不并进 Linux 的 `test`：`unshare` 那套在托管机上没验证过，单独一个作业坏了不连累主测试；Phase 0 的 CI 证明它能用之后再考虑合并。
- 参考模型的完整穷举每晚跑一次（`nightly.yml` 的 `explore` 作业，不调模型、不要 key），每晚换种子，在 `model/` 里跑：`python3 -I -B explore.py --seed "$(date -u +%Y%m%d)000000" --json "$RUNNER_TEMP/explore_full.json"`。理由：`--seed` 是随机运行的起始种子，一次最多 1000000 次、种子连着取；日期后面补六个 0，相邻两晚的种子段不重叠。不换种子每晚跑的是同一批；花一个参数，把一项白跑的作业换成对冻结的内核设计的持续抽查。每晚大约 10 分钟 Linux。
- owner 的 Mac 不跑 cargo 的测试和构建（规矩不变）。
- 本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。
- 这一轮（设计期间）经 owner 同意，在本机限速做过编译检查、`clippy`，并运行了上面那四个测试文件（owner 点名允许的只有这四个），用来验证交付的骨架；这是对 X8 的一次例外，不是今后的做法。脚本 `full-check.sh` 在仓库外，不属于交付的仓库，执行模型用不到。它另有 `clippy`、`test` 两种跑法（单线程、后台优先级、内存不够就不跑）。早先 `rust-version` 还是 1.95 的时候，另用同一个脚本换工具链在 1.95 上编过内核和运行时；现在只承诺 1.100.1，不再做。只编译不运行的有三种跑法（都用仓库钉的工具链和完整依赖）：`check` 查整个工作区、全部目标（含测试），测试依赖会把 `testkit` 特性带上；`bin` 只查 agent-cli 的可执行文件这条链，不带测试依赖，`testkit` 是关的，用来抓“只因为测试把特性带上了才编得过”的代码和这种配置下才出现的警告；`OVERLAY_DIR` 把一个目录盖到仓库副本上再查，试做代码用。骨架定稿的标准：`check` 和 `bin` 都是 0 个错误、0 条警告，`clippy` 0 条警告，`cargo fmt --check` 没有要改的，四个测试文件全过。
- 全文说到本机做过什么的地方（第 2、9、18、21 节和 SP4）都以上面这一句为准。从现在起照 X8，本机不跑 cargo。那次编译之后（2026-12-14）又改过 4 个代码文件：`config::load`、`open::load` 加参数 `home`（N137），agent-runtime 从内核多转出 `truncate`、`TruncateMode`（N127）；这几处没在本机编过，由 Phase 0 的 CI 验。
- 执行模型需要一台能跑 `cargo test -p 包 --test 名` 的机器（Linux 云主机或容器）。放哪要 owner 定，见文末问题 1（X8）。Phase 0 不用它：六个骨架 PR 由强模型在 owner 的 Mac 上切，本机不跑 cargo，编译和测试只看 CI（N141，runbook 8.1）；执行机在 Phase 1 跑道开工前要有。
- 合并证据只认 CI。
- 测试不用固定端口：要监听的测试一律绑 `127.0.0.1:0`，由系统分配。理由：8 条跑道（X7）在同一台机器上并行跑测试，固定端口会撞。这条写进 spec `16-ci-and-gates.md` 和 Bugbot 规则（X13）。

## 16 步骤

每一步都写“查什么”（X17）。第 17 节的每个文件都能在这里找到是哪一步建的；每个文件有且只有一张卡管，plan.py check 查（没人管 0 个）（X18）。

名字对照：P0-1 到 P0-6 就是任务卡 `P0-G01` 到 `P0-G06`；P2-0 = `P2-G01`；P3-0 = `P3-G01`。正文两种写法都可以出现。

**Phase 0：6 个串行的小 PR，不含业务逻辑，由强模型做（X1）。第 6 个是发布和安装（R0-5）。**

| 步 | 做什么 | 查什么 |
|---|---|---|
| P0-1 | 工作区、Phase 0–1 的依赖钉死版本（`Cargo.toml`、`Cargo.lock`、各包的 `Cargo.toml`；Phase 2、3 的依赖由 P2-0、P3-0 加并钉死）、工具链文件（`rust-toolchain.toml`）、`deny.toml`、CI（`ci.yml`，从这个 PR 起就是三个系统，M10）、`.gitattributes`（`* text=auto eol=lf`，二进制另标；测试数据目录不转行尾，`.bat`、`.cmd` 用 CRLF；理由：Windows 上 git 默认把换行改成 CRLF，逐字节比对的向量、旧日志、SSE 样板会全部对不上）、`.gitignore`（编译目录、Python 字节码缓存、`.DS_Store`；`tools/lane.sh` 把没被忽略的新文件都算成这张卡的改动，清单以外的会被撤销并记一次失败）、`.cargo/config.toml`（给 `x86_64-pc-windows-msvc` 加 `-C target-feature=+crt-static`，P0-6）、lint 栏杆（X14）、`crates/agent-kernel/deps.allow`；没有输入依赖的脚本 `tools/check_rails.sh`、`tools/spec_include.py`、`tools/check_elision.py`、`tools/usegraph.py`；四个包各放一个占位：`Cargo.toml` 写全依赖，加空的 `lib.rs`（agent-cli 是只有 `fn main() {}` 的 `main.rs`），清单里声明了 `[[test]]`、文件还没到的两个自测（`agent-runtime/tests/testkit_selfcheck.rs`、`agent-std/tests/fake_server_selfcheck.rs`）也各放一个一行的占位，这样工作区能加载、三个系统上能把全部依赖编一遍、内核的依赖白名单能比，P0-2 到 P0-4 再把占位换成真内容；根目录的 `AGENTS.md`、`CLAUDE.md`、`README.md`、`THIRD_PARTY.md`（`LICENSE` 等仓库公开时再加，在此之前按私有处理；四个包的清单写 `publish = false`）；`.cursor/BUGBOT.md`；文档 `docs/00-direction.md`、`docs/00-assumptions.md`、`docs/02-architecture.md`、`docs/03-tech-prd.md`、`docs/03-adr/`、`docs/05-runbook.md`；不 include 任何文件的 spec（预期是 `00-readme.md`、`12-errors.md`、`13-invariants.md`、`14-phase2.md`、`15-phase3.md`、`16-ci-and-gates.md`，以 Phase 0 的卡（`docs/tasks/phase0.json` 的 `creates`）为准，见表下的切法原则） | M9 里这个 PR 就有的检查（`check_rails.sh`、`spec_include.py --check`、`check_elision.py`、cargo-deny、rustfmt、clippy）；M10；断网 CI 在这个 PR 的 CI 里跑通一次（X10）；依赖白名单是 X14 列的 11 个包 |
| P0-2 | 内核的全部类型和函数签名（桩返回占位值，不 panic）、手写的序列化和它的测试 `tests/codec_roundtrip.rs`、prelude（本包全部公共类型，含 `wire.rs` 的三个类型）、`wire.rs`（`Command`、`Update`、`Progress`，4.2）；`crates/agent-kernel/AGENTS.md`（no_std 的写法，X3；压警告的写法和骨架现在的写法一致，X15）；include 内核源码的 spec（预期是 `01-kernel-types.md`；`03-kernel-view.md` 还 include 了测试数据，进 P0-5） | M10；内核带 `#![no_std]` 编过；`extern crate std` 检查、lint 栏杆（`#![forbid(unsafe_code)]` 和 5 条 clippy `deny`）、依赖白名单通过（X3、X14，第 9 节） |
| P0-3 | 运行时的六个接口、上下文类型、`Send + 'static` 断言；交付时就是真实现的 `handles.rs`、`guard.rs` 和 `testkit/` 全部（含 `ctx.rs`、`store_suite.rs`、`fake_tool.rs`，`testkit/mod.rs` 声明了它们，不能晚到）、自测 `tests/testkit_selfcheck.rs`（X2、R19）；交付时就是真实现的 `os.rs`（主目录和全局目录、真实路径、还不存在的路径的真实路径（`real_path_or_new`）、显示用的路径写法、Windows 文件名合法性和保留设备名、Windows 上根目录的检查（`root_problem`）、找 shell、找可执行文件、目录落盘、改名重试、子进程环境变量白名单的默认清单；只用标准库和 tokio，X26）和自测 `tests/os_selfcheck.rs`；include 运行时源码的 spec（预期是 `04-runtime-contracts.md`、`05-runtime-driver.md`） | M10；`Send + 'static` 断言编过（R20）；`testkit_selfcheck` 和 `os_selfcheck` 三个系统上都是绿的（卡 `P0-G03` 的 `green_cmd`） |
| P0-4 | agent-std 和 agent-cli 的全部模块文件（桩用 `todo!()`；入口文件里不许有，X2）、`register()`；交付时就是真实现的 `agent-std/src/testkit/fake_server.rs` 和自测 `agent-std/tests/fake_server_selfcheck.rs`（X2、D9）；命令行里交付时就是真的那几样（第 7 节）：`main.rs` 的分派、`args::parse`、`Exit::code`、`doctor.rs`，桩 `doctor_config.rs`（返回空清单）、桩 `os_signals.rs`，`run::main` 是 Phase 0 那句固定提示（X15）；冻结的验收测试 `agent-cli/tests/deploy_smoke.rs`（跑编出来的程序：`--version`、`--help`、`doctor`、一个不认识的参数、`sessions` 不 panic；只断言每个 phase 都成立的事，第 7 节、X2）；MCP 的测试夹具 `agent-cli/tests/fixtures/mcp_echo.py`（D9，冻结）；Phase 1 的资产文件，按 spec 写出真内容，之后冻结：`crates/agent-std/` 下的 `models.toml`、`prompts/system.md`、`prompts/compact.md`、`prompts/tools/{read,write,edit,bash}.md`、`profiles/default.toml`、`profiles/readonly.toml`（spec 用 include 引用它们，不另抄一份）；include 这些包的源码或资产的 spec（预期是 `06-registry-config.md`、`08-std-store-env.md` 到 `11-cli.md`；`07-std-providers.md` 还 include 了 SSE 样板，进 P0-5） | `fake_server_selfcheck`、`deploy_smoke` 三个系统上都是绿的（卡 `P0-G04` 的 `green_cmd`）；第 17 节里标 `[P0-1]` 到 `[P0-4]`（含这几个 PR 的 `[P0-n→k]`）的文件都存在，其中有上面这批 Phase 1 的资产文件 |
| P0-5 | 测试资产：参考模型 `model/README.md`、`model/kernel_model.py`、`model/explore.py`、`model/corpus.py`、`model/gen_vectors.py`、`model/gen_tables.py`、`model/gen_golden.py`；参考模型生成的规则向量；向量运行器 `tests/common/mod.rs`（函数名定死：`run_decide_vectors`、`run_evolve_vectors`、`run_view_vectors`、`run_truncate_vectors`、`run_golden`）和 `tests/vectors_parse.rs`，这两个是 Phase 0 的冻结资产；golden 日志 v1、Provider 的 SSE 样板和期望结果（`crates/agent-std/tests/data/sse/doc_<名字>.sse` 和 `doc_<名字>.json`，照官方文档手写，不是真机录制）、M2 用的随机深层向量 `vectors/random.json`、PRD 里内核能测的四例的数据 `vectors/prd.json`；`docs/04-spec/_generated/` 里的“输入 × 阶段”转移表和 evolve 表（都由 `model/` 里的脚本生成，命令写在 `model/README.md`）和引用图 `usegraph.json`（由 `tools/usegraph.py` 按骨架生成，Phase 1 起不再更新，X25）；include 参考模型、生成文件和测试数据的 spec（预期是 `02-kernel-rules.md`、`02a-kernel-reference-model.md`、`03-kernel-view.md`、`07-std-providers.md`）；`.github/CODEOWNERS`，`tests/data/` 归它管；任务卡 `docs/tasks/*.json`（按领域分）、冻结清单 `docs/tasks/frozen.json`、`docs/tasks/SCHEMA.md`；`plan.py write` 生成的 `docs/06-topology.md`（只生成里面的生成块）；要读任务卡的脚本（X25）：`tools/plan.py`（子命令 `check`、`waves`、`card`、`write`、`next`、`slice`）、`tools/lane.sh`、`tools/lane_sim/`（`lane.sh` 的本机模拟：`run.sh` 加假的 `gh`、`pi`、`cargo`）、`tools/check_paths.py`、`tools/check_tdd.py` | `plan.py check`、`plan.py write --check`、`check_paths.py`、`check_tdd.py` 从这个 PR 起在 CI 里跑；第 17 节里标 `[P0-5]` 的文件都存在，Phase 1 的每个文件（含只标步号、还没建的）都有且只有一张卡管（`plan.py check` 查，X2、X18）；资产都在各包的 `tests/data/` 下、归 CODEOWNERS；`vectors_parse` 和 `codec_roundtrip` 是绿的（数据和类型对得上）；M3、M4、M12 的运行器编得过。调用运行器跑规则的测试入口文件不在这个 PR 里，由第 1、2 步各规则卡在红提交里才加进来，所以主干上不留红的测试，Phase 0 结束时 CI 是全绿的，门槛 G0 的“CI 全绿”成立 |
| P0-6 | 发布和安装（R0-5）：`.github/workflows/release.yml`、`install/install.sh`、`install/install.ps1`、`install/README.md`、`tools/package.sh`、CI 里的部署冒烟。内容这次写好交付；工作流只有在真的 CI 上才验得了，所以这张卡是 `strong`，允许它改这几个文件直到门 G0 过。细节见表下的“发布和安装” | 部署冒烟三个系统都绿；`release.yml` 手动触发跑通一次（G0 第 4 条），推 tag `v0.0.1` 发出 Phase 0 的版本（G0 第 5 条） |

- 切法原则（P0-1 到 P0-6 每个文件、每项 CI 检查进哪个 PR，照这四条）：
  1. 一个文件进“它依赖的东西都已经在主干上”的最早那个 PR。spec 文件按它 include 的文件算：不 include 任何东西的进 P0-1；include 了别的文件的，和它 include 的最后一个文件进同一个 PR。预期（按文件名前缀，见 SP1）：`01` 进 P0-2；`04`、`05` 进 P0-3；`06`、`08`–`11` 进 P0-4；`02`、`02a`、`03`、`07`、`_generated/` 进 P0-5；其余进 P0-1。以 Phase 0 的卡（`docs/tasks/phase0.json` 的 `creates`）为准。发布和安装的文件（`release.yml`、`install/` 下的三个文件、`tools/package.sh`）和 CI 里的部署冒烟进 P0-6。
  2. 一项 CI 检查从“它要读的输入第一次全都存在”的那个 PR 起跑。不等任务卡也能跑的脚本（`tools/spec_include.py`、`tools/check_elision.py`、`tools/check_rails.sh`、`tools/usegraph.py`）进 P0-1，`spec_include.py --check` 和 `check_elision.py` 从 P0-1 起就在 CI 里跑（`spec_include.py` 会读 `docs/tasks/*.json` 算归卡文件，没有时当空集）。要读任务卡的脚本（`tools/plan.py`、`tools/check_paths.py`、`tools/check_tdd.py`、`tools/lane.sh`）和任务卡一起进 P0-5（生成块只由任务卡和冻结清单算出，任务卡引用的向量数据也要等 P0-5 的文件到齐），`plan.py check`、`plan.py write --check`、`check_paths.py`、`check_tdd.py` 从 P0-5 起跑。
  3. `plan.py write` 生成的 `docs/06-topology.md`（只生成里面的生成块）进 P0-5。
  4. 每个 PR 合并后主干的 CI 必须全绿；Phase 0 结束时全部检查都已在跑。
- 这是对“Phase 0 一个 PR”的改动。理由：一个 PR 会有几千行；用户自己的要求是 PR 要小、按依赖叠起来。
- 骨架卡（P0-1 到 P0-6、P2-0、P3-0）不查两次提交，也不查文件归属。骨架卡的 `creates` 记的是“文件在哪个 PR 里得到最终内容”（Phase 0 的文件指 Phase 0 的最终内容）。
- 向量和 golden 数据的写法（`tests/vectors_parse.rs` 按“读进来再写出去、值相等”严格检查）：值为空的可选字段省掉，不写 `null`；带默认值的字段一律写出来（例如 `"labels": []`）；键名、`type` 标签和 Rust 类型的 serde 属性逐字一致；数据里不许出现内核不认识的事件种类或块种类。
  - 向量文件的外形：`{generated_by, rule, model_fn, rust_file, branches, vectors}`，每条向量 `{name, rule, given, input, now_ms, expect}`；另有 T16 全表 `table.json`；golden 日志每个场景一份（场景名见第 17 节）。
- 运行时其余模块文件（`registry.rs`、`assemble.rs`、`ingest.rs`、`driver.rs`、`effects/`、`subscribe.rs`、`runtime.rs`）的桩随 P0-3 建。
- 发布和安装（P0-6，R0-5；`docs/04-spec/16-ci-and-gates.md` 写全）：
  - 平台：

| 目标 | 每个 PR 的测试 | 发布包 |
|---|---|---|
| `x86_64-unknown-linux-gnu` | 全套 | 没有（Linux 发 musl 的） |
| `x86_64-unknown-linux-musl`、`aarch64-unknown-linux-musl` | 发布构建时冒烟 | 有，静态链接 |
| `aarch64-apple-darwin` | 全套 | 有 |
| `x86_64-apple-darwin` | 发布构建时冒烟 | 有 |
| `x86_64-pc-windows-msvc` | 全套 | 有，静态链接 C 运行库 |

  - ARM 版 Windows 不单独出包，x64 的包靠系统自带的转译跑（Windows 11 on ARM）。Windows 10 on ARM 只能转译 32 位的 x86 程序，跑不了 x64 的包，安装脚本在那里提前一行报错。
  - `release.yml`：tag `v*`、手动触发、每周一次定时。第一步查 tag 正好是 `v` 加 Cargo 里的版本号，不一致就失败。每个目标在对应系统的 runner 上编；`x86_64-apple-darwin` 在 `macos-15-intel` 上原生构建并执行（去掉经 Rosetta 的那条路，每个发布的包都在对应的机器上执行过）。产物：`openagent-<目标>.tar.gz`（Windows 是 `.zip`，里面是 `openagent.exe`），包里只有可执行文件；一份 `SHA256SUMS`；两个安装脚本也作为附件：工作流把上传的两个安装脚本里的占位地址换成本仓库的地址，换完还有占位符就失败。包名不带版本号，“最新版”的地址就是固定的。只有 tag 触发才建 Release；手动和定时触发只留作业产物。
    - 都是普通发布，Phase 0 的也一样；tag 里带 `-` 的才标预发布。理由：一条命令安装默认取“最新的正式发布”，标成预发布就取不到。发布说明里写明这个版本只有哪几个命令能用。
    - 构建设置：作业里不设 `RUSTFLAGS` 环境变量（它会盖掉 `.cargo/config.toml` 里的设置）；设 `AWS_LC_SYS_USE_SYSTEM=0`（不去链系统里装的 AWS-LC，保证是静态的）；两个 musl 目标显式设 `CC_<目标>=musl-gcc`（arm64 上 cc 只找 `aarch64-linux-musl-gcc`，找不到就失败）；Windows 只要 MSVC，不用装 NASM 和 CMake（预编译的汇编目标文件已经随依赖开着）。
    - Windows 的包静态链接 C 运行库：`.cargo/config.toml` 里给 `x86_64-pc-windows-msvc` 加 `-C target-feature=+crt-static`。理由：否则干净的机器上缺 `VCRUNTIME140.dll`。发布作业里查包不依赖它。
    - runner 和 action 的版本：发布用的机器是 5 种，各出一个包：`ubuntu-24.04`、`ubuntu-24.04-arm`、`macos-15`（arm64）、`macos-15-intel`（x64）、`windows-2025`。runner 的标签以写的为准：已经对着 GitHub 现行文档核过（`macos-15-intel` 对着 runner-images 的 README 和 GitHub 文档核过，2026-12-10），没在真的 CI 上跑过（没核实的清单，下面）。action 是 `actions/checkout`（v7）、`actions/upload-artifact`（v7）、`actions/download-artifact`（v8），钉到完整的提交 SHA（三个都是用 `gh api` 查出来的，不是凭记忆写的）。
    - 发布工作流和 PR 的部署冒烟各有一步：在 Windows 上把执行策略设成 Restricted（Windows 客户端机器的默认值），照用户的方式跑安装脚本。
  - 安装脚本 `install/install.sh`（POSIX sh，macOS 和 Linux）、`install/install.ps1`（PowerShell 5.1 起，Windows）。做的事：认系统和 CPU 选包；下载包和 `SHA256SUMS`；核对 sha256，不对就停、不安装；解到安装目录；看 PATH；跑一次 `openagent --version`。
    - `install.ps1` 的校验和解包用 .NET 自带的类，不依赖脚本模块。理由：Windows 默认的执行策略（Restricted）不让加载脚本模块，`irm | iex` 会在校验或解包那一步失败。
    - 源码树里的两个脚本，下载地址是占位符（发布时由工作流换掉）。脚本自己发现下载地址还是占位符、又没另给地址（`--base-url`）或本地目录（`--from`）时，一行报错退出。
    - 参数（两个脚本同义）：`--version <tag>`（默认最新）、`--dir <安装目录>`、`--from <本地目录>`（不下载，用目录里现成的包和 `SHA256SUMS`；CI 冒烟和私有仓库用）、`--base-url <地址>`（镜像；环境变量 `OPEN_AGENT_DOWNLOAD_BASE` 同义）、`--force`。PowerShell 里是 `-Version`、`-Dir`、`-From`、`-BaseUrl`、`-Force`。`install.ps1` 另有 `-NoModifyPath`：Windows 上默认把安装目录加进用户的 PATH，这个开关不加（CI 冒烟用）；Unix 上的脚本从不改 shell 的配置文件，只打印要加的那一行，所以没有对应的开关。
    - 安装目录默认：Unix `~/.local/bin`；Windows `%LOCALAPPDATA%\Programs\open-agent\bin`。Unix 不改 shell 的配置文件，目录不在 PATH 里就打印要加的那一行；Windows 把目录加进当前用户的 PATH。都不要管理员权限。
    - 不盖别人的程序：安装目录里已经有同名文件时，先运行它的 `--version`，输出不是以 `openagent ` 开头就停下并说明（加 `--force` / `-Force` 才盖）。命令叫 `openagent` 不叫 `agent` 的理由：owner 这台机器上 `agent` 已经是别家工具的命令，照原名装到 `~/.local/bin` 会把它盖掉。
    - 重复运行就是升级。Windows 上正在运行的 `openagent.exe` 不能覆盖，先把旧的改名成 `openagent.exe.old` 再放新的。卸载就是删掉那个文件；`~/.open-agent` 是数据，不动。
    - `install.ps1` 整个文件只用 ASCII，注释用英文（别的文件的注释照旧用中文）。理由：Windows PowerShell 5.1 按系统代码页读不带 BOM 的脚本，`irm` 按响应的字符集解码，非 ASCII 字节只有风险没有好处。
    - 有一个只给 CI 用的环境变量 `OPEN_AGENT_TARGET`（指定装哪个目标的包），不写进给用户的说明。现在只用在一处：PR 里用测试时编出来的 gnu 版程序走一遍安装流程（x64 的 macOS 包改在 `macos-15-intel` 上验，不再用它）。
  - 一条命令长什么样（地址取决于仓库放哪、公不公开，owner 定，O1）：
    - 公开或有镜像：`curl -fsSL <地址>/install.sh | sh`；Windows：`powershell -ExecutionPolicy Bypass -c "irm <地址>/install.ps1 | iex"`。安装脚本从发布页取（`<发布页>/latest/download/install.sh`），不从源码树取。
    - 私有仓库（现在的默认）：`gh release download -R <owner>/<repo> -D <目录>`，再 `sh <目录>/install.sh --from <目录>`。
    - 有 Rust 工具链的机器任何时候都能从源码装：`cargo install --locked --git <仓库地址> --tag <tag> agent-cli`。
  - 打包只有一个脚本 `tools/package.sh`（发布作业和 CI 冒烟共用），保证冒烟测的就是发布用的那套格式。
  - 部署冒烟（每个 PR，三个系统）：把测试时编出来的 `openagent` 用 `tools/package.sh` 打成包 → 用安装脚本的 `--from` 装进临时目录 → 跑 `openagent --version`、`openagent doctor`，退出码都是 0。Windows 上另加一步：在 Restricted 策略下、照用户的方式跑安装脚本。不多编一次。
  - 不用 dist（cargo-dist）。理由：仓库现在是私有的、放哪还没定，它的安装脚本默认从公开的 GitHub Release 下载（dist 生成的安装器下不了私有仓库的发布包）；手写的发布流程只有“各系统上编、打包、算校验和、上传”四步，执行模型看得懂、改得动。仓库公开以后再看（记进 ADR 的“什么时候再看”）。
  - 签名和公证现在不做（要 owner 的开发者账号和钱）。用安装命令装的不会被系统拦，从浏览器下载再双击的会被拦；但没有签名，装的人也就没法核对包是不是我们发的。安装脚本核对的 `SHA256SUMS` 和包来自同一个发布页：只防下载坏了，防不了发布源被换（第 9 节）。公开发行之前要补。
  - 版本号跟着 Phase 走：Phase 0 是 `0.0.x`，Phase 1 是 `0.1.x`，Phase 2 是 `0.2.x`，Phase 3 是 `0.3.x`。工作区的版本从 `0.1.0` 改成 `0.0.1`。
    - 版本号什么时候改：Cargo 里的版本只在为了发版的 PR 里改。现在是 `0.0.1`，G0 发的就是它；过 G1 的 PR 改成 `0.1.0`；过 G2 的 PR 改成 `0.2.0`；第 23 步（G3）过了改成 `1.0.0`。一个 phase 中途要发修补版，由发版的那个 PR（主干卡）加补丁号；Phase 3 中途要发含 Phase 3 功能的版本用 `0.3.x`，同样由发版的那个 PR 改。所以开发中的主干报的是上一次发布的版本号，`--version` 另带提交号可以区分。
    - 发布的 tag 必须正好是 `v` 加 Cargo 里的版本号（`release.yml` 第一步查）；过门时打的就是这个 tag（第 14 节）。每个 phase 的功能都经这同一条路发出去，不另搭一套（R0-5）。
  - 已知限制（各条的出处在括号里）：Windows 上没装 Git for Windows、也没在 `[env.local] shell` 里配别的 shell 的，开不了本地会话（STD2）；锁按进程算的文件系统（一些网络文件系统）上，“同一个会话不能被两个进程同时打开”只能尽力而为，`doctor` 报 `warn`（第 7 节）；bash 记住的当前目录在进程重启后回到根目录（D12）；Phase 1 不支持命令结束后留后台进程（D5）；包没有签名和公证（上面）；中文 Windows 上有些程序往管道里写 GBK，子进程输出会成乱码（STD2）；仍要 `\\?\` 前缀的路径不能当进程的工作目录（G7）；Windows 上刚建的文件断电时可能丢目录项（D2）；操作系统设置里配的代理（不是环境变量）不认（5.7）；命令行参数必须是合法 UTF-8，所以 Unix 上名字不是 UTF-8 的路径没法当参数传（第 7 节）；Windows 上会话的根目录和只读根必须在本机盘符下，网络共享、映射的网络盘、超长的根目录开不了本地会话（G7）；Windows 上把全局目录指到共享位置是用户自己的事（G16）；Windows 上 `doctor` 的 shell 检查超时只杀得掉外层的 `bin\bash.exe`，整组杀要等 Phase 1 的 `os_spawn.rs`（第 7 节）；批准和执行之间路上的目录被换成链接、落到根里的另一处，Phase 1–2 挡不住（R14）；`powershell -ExecutionPolicy Bypass -c "irm <地址>/install.ps1 | iex"` 这种一条命令的写法，安装失败时也返回 0（只打印那一行报错；在交互窗口里用 `exit` 会把用户的窗口关掉，所以不用），脚本里要看退出码，就先下载再用 `-File` 跑；很老的 Windows（TLS 1.2 没默认开）要先手动开，`install/README.md` 里写了。
  - 没核实的（进 `docs/00-assumptions.md`，Phase 0 的 CI 第一次跑就会见分晓）：aws-lc 在 musl 和 MSVC 上能不能编（编不过的退路见第 18 节）；Windows PowerShell 5.1 上的全部行为（Restricted 下那几个命令能不能用、参数透传、改名正在运行的 exe、PATH 的写入和广播；本机只有 macOS 上的 PowerShell 7）；Restricted 那一步在 `windows-2025` 上是否真的生效（被组策略盖掉时这一步会以 2 退出并写明原因）；`macos-15-intel` 能不能排上、aws-lc 在上面编多久；GNU tar 的属主参数；`gh release` 那几个子命令在 runner 上的行为；GitHub 对 `releases/latest` 的 HEAD 请求是否重定向到 `/tag/<tag>`；wget 和 BusyBox 那条路；`ubuntu-24.04-arm` 上的 rustup；`readelf` 对真的静态程序的检查；GitHub 三种 runner 的镜像都带 Python（D9）；Windows 上查静态链接用的 `dumpbin` 路径写法；GitHub runner 的标签和计费倍率（标签已对着 GitHub 现行文档核过，没在真的 CI 上跑过）；Windows 上读被锁范围时返回的错误码（预计 33）；`FlushFileBuffers` 对目录句柄管不管用（设计已经不依赖）；`canonicalize("NUL")` 的确切错误；arm64 的 Ubuntu runner 上 `musl-tools` 带不带 `aarch64-linux-musl-gcc`（已用 `CC_<目标>` 绕开）；`WindowsApps` 下有没有 `bash.exe` 的别名（已按有处理）；Git 安装器的“可选 Unix 工具”把哪个 `git.exe` 放在 PATH 前面（两种都覆盖了）；子进程在 Windows 上最少需要哪些环境变量没有微软的权威清单（G11 的清单取 Codex 的核心集合的超集）；`process-wrap` 在 Windows 上未公开的坑；假模型服务器自测里“相邻两块的到达间隔不小于延迟的一半”在忙的 CI 机器上会不会误报（误报就把延迟调大，STD7）。
  - 已经核实、不再列为没核实的：MCP 握手退回的规则和官方 2026-07-28 版的原文一致（D4）；`File::lock` 从 1.89 起稳定，Windows 上是强制锁、同一进程的第二个句柄也读不了被锁的范围（单独的锁文件是对的，D2）；`std::env::home_dir` 没有弃用，Windows 上读 `USERPROFILE`；`Command` 不认 `PATHEXT`，`.cmd`、`.bat` 由标准库经 `cmd.exe` 安全转义后运行；SQLite 在 Windows 上不同步目录；Git 的 `bin\bash.exe` 是对的入口（它设好 `MSYSTEM`、`HOME`、`PATH`，不带登录选项也找得到常用工具）；Claude Code 和 pi 在 Windows 上也是找 Git Bash；Windows 上 aws-lc 用 cc 构建，不需要 CMake；dist 生成的安装器下不了私有仓库的发布包。

**Phase 1**

| 步 | 做什么 | 查什么 |
|---|---|---|
| 1 | 内核主干：状态、`evolve`、视图、截断函数、K1 的小工具、公共函数（K3、K4）、分波（W）；再加 T1–T4 的规则（含 T2b），和 T12、T13（继续和预算，和 K3、K4 同一张卡）。主干先做，之后各规则并行（X6） | M3（T1–T4、T12、T13 的向量，含 T1 的 `request_id` 去重：见过的 `request_id` 接受但不产生事件）；M4（golden 日志 v1）。M2 在第 2 步查（`sim.rs` 在第 2 步建） |
| 2 | 内核其余规则：T5（闸门和分波）、T6（批准）、T7、T9–T11（三种停）、T14（恢复）、T15 | M2（14 条不变量）；M3（含 T16 全表）；PRD 5 例（X20） |
| 3 | 运行时：名字表、装配（会话的只读根原样放进每个扩展的 `AssembleCtx.ro_roots`，4.4）、内容入口（调内核的截断函数）、驱动循环（`driver.rs` 加四个执行器 `effects/{prepare,model,gate,exec}.rs`，R9）、订阅 | agent-runtime 的 `tests/` 全绿；SAFE-03（钩子 3 在落盘前遮盖） |
| 4 | jsonl 存储（内容块按会话放，D1；锁和一次写入，D2） | M5、M12 |
| 5 | 真模型、本地环境、4 个工具接上接口。要搬 rust-pi 的代码，就在这一步搬，属可选（X19）。真机录制的 SSE 在这一步补进 `crates/agent-std/tests/data/sse/`（要花钱，owner 批准后）：是加文件，不替换手写的 `doc_` 样板 | 真模型做完一个小任务；密钥回显测试，两种协议各用自己的头（`authorization`、`x-api-key`）：假服务器把这个头原样回显，日志和 `--json` 输出里不出现密钥（G11） |
| 6 | 配置分层、7 张文件类表里 Phase 1 的 5 张、可信标记、权限扩展、`openagent list`；`ext/instructions.rs`、`ext/skills.rs` | 越权的写被拦住；不可信层的同名条目被忽略（G1）；每条权限规则一个测试向量（G7） |
| 7 | 本地 MCP（mcp 扩展，客户端自己写，D4）：`ext/mcp/` 四个文件、三张卡，`mod.rs` 冻结（第 8 节）；`frame.rs` 在前，`handshake.rs` 和 `tool.rs` 排在它后面、可以并行 | 接上一个现成的本地 MCP 服务（`mcp_echo.py` 夹具，三个系统都跑，D9） |
| 8 | 压缩器、第二种模型协议、中途换模型 | 会话中途换模型；压缩后原文还在日志里 |
| 9 | 命令行：交互、无人值守、退出码；7 条验收；断网；成绩表；打标签；`nightly.yml` | 7 条验收（M6）；断网测试（M8）；成绩表第一次跑（M7）；交互模式由命令行自己的测试守着（C5） |

探路：Phase 1 过了之后，见 P3-17。

**Phase 2**

| 步 | 做什么 | 查什么 |
|---|---|---|
| P2-0 | Phase 2 的骨架 PR（强模型，X21）：加并钉死 Phase 2 的依赖（grep-searcher、grep-regex、grep-matcher、ignore，第 18 节）；第 17 节里标 `[P2-0→k]` 的全部桩文件（桩用 `todo!()`）、模块声明、`register()` 条目；第 17 节里标 `[P2-0]` 的 Phase 2 资产文件（`prompts/coding.md`、`prompts/tools/{grep,find,ls,agent}.md`）；Phase 2 的测试资产。合并之后 Phase 2 的任务才并行 | M10；M9 的检查脚本跑通；第 17 节里标 `[P2-0]`、`[P2-0→k]` 的文件都存在，且每个文件有且只有一张卡管（`plan.py check` 查，X18） |
| 10 | grep、find、ls，并行键 | 不同文件并发写、同一文件串行（`Keyed`） |
| 11 | 子 agent 和角色（P2-A）；子会话的只读根沿用父会话的那一份（`agents` 扩展装配时从 `AssembleCtx.ro_roots` 拿） | 子会话越权被拒（父会话的只读根里有 `<R>/.open-agent` 时，子会话写 `<R>/.open-agent/x` 得到 `ReadOnly`）；A8 |
| 12 | 命令模板（P2-B）、包（G9），`--agent`、`--request-id`、`--pack` | 重复提交只执行一次（`--request-id`） |
| 14 | `evals/coding` 和成绩表 | `evals/coding` 出成绩表 |

- 第 13 步是空号：历史稿里它是“发布包（P2-C）”，发布和安装已挪到 Phase 0（P0-6、R2-6），Phase 2 的版本经同一条路发出去；后面的步号不跟着改。
- 第 15 步是空号：历史稿里它是“做工厂操作界面，再做干跑那道题”（查：掉线演练、对 pi 的成绩表），属于工厂，已挪到工厂仓库；Phase 3 的步号不跟着改。
- （工厂仓库里的适配器、插件、9 道工序验收不在这里。）

**Phase 3**（检查照历史稿原样恢复，X17）

| 步 | 做什么 | 查什么 |
|---|---|---|
| P3-0 | 开工之前，架构师按 Phase 1–2 的实际复审第 13 节和 `docs/04-spec/15-phase3.md`（N134）。Phase 3 的骨架 PR（强模型，X21）：加并钉死 Phase 3 的依赖（候选见第 18 节）；第 17 节里标 `[P3-0]`、`[P3-0→k]` 的全部桩文件（桩用 `todo!()`）、4 个新包的 `Cargo.toml`、根 `Cargo.toml` 的工作区成员（X2 的例外）、模块声明、`register()` 条目、Phase 3 的测试资产。改 Phase 1、2 的文件只有这几处（X2 的例外）：`Store` 加带默认实现的 `erase`，连同 `EraseRequest`、`EraseReport`、`StoreError::Unsupported`；`KeyRef` 加 `Vault(String)`（配置写法 `key = { vault = "名字" }`；`EnvSecrets::get` 遇到它回 `Err(SecretError{message: "vault keys are only available in agentd"})`，P3-12）；`CompactCtx`（已经是 `#[non_exhaustive]`）加 `labels: BTreeMap<Seq, Labels>`，视图里每条的来源标签；命令行里“默认的工具清单、默认的扩展清单、角色换成名字”这三样从 `agent-cli/src/open.rs` 挪进 `agent-std/src/config/defaults.rs`（真实现，冻结），命令行改成调用，行为不变，命令行的快照测试守着，宿主用同一份；`ci.yml` 给 Windows 的任务加 `--exclude`。按当时的情况确认 R0-5 的范围（四个 Phase 3 的包 `agent-host`、`agent-vault`、`agent-control`、`agent-personal` 只承诺 Linux，`ci.yml` 的 Windows 任务加 `--exclude` 跳过这四个包；用 `cargo tree` 核对 `agent-cli` 不依赖其中任何一个，并定最终清单）。第 22b、22c 步的文件（`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs`，`agent-host/src/keys_attested.rs`，`provider/attested.rs`）不建桩，不写它们的模块声明、`register()` 条目和依赖（P3-I）。内核（事件 11 种、输入 11 种、effect 5 种）、`ConfigFile`、`McpServer`、七个调用、六个接口的其余方法都不改。合并之后 Phase 3 的任务才并行 | M10；M9 的检查脚本跑通；第 17 节里标 `[P3-0]`、`[P3-0→k]` 的文件都存在，且每个文件有且只有一张卡管（`plan.py check` 查，X18） |
| 16 | 宿主骨架（平台相关的 `agent-host/src/os.rs`：socket 的权限和对端 uid、`RLIMIT_CORE`、`PR_SET_DUMPABLE`、钥匙文件的权限，X26）、数据库存储、运行日志（只在本机、只记结构）、`docs/host.md`（含用 `socat` 手动连本机 socket 的例子：第 16 步到 22a 之间手动试宿主靠它）；钥匙先读本地文件（`agent-host/src/keys.rs`），宿主建运行时用 `EnvSecrets`；宿主命令 `Deliver` | Phase 1 的 7 条验收经宿主接口再过一遍，只走本机 socket（`acceptance_via_host.rs`、`api_e2e.rs`）；`os_host.rs` |
| 17 | 定时（含 `schedule` 工具）、后台子会话（P3-A；`agent` 工具加 `background` 参数，改 `tools/agent.rs`、`ext/agents.rs`（连同后台子会话的个数和花费）；命令行建运行时时把 `background` 键从 `agents` 表里去掉，改 `agent-cli/src/open.rs`；花费上限见 P3-3）、每日上限（扩展 `limits`，`agent-personal/src/ext/limits.rs`，`[ext.limits] daily_cost_micros`；和后台子会话同一步，开了后台子会话就有它管）、并发槽、看门、全部停下（P3-B）、开机恢复；长会话的内存：驱动只在内存里留最后一次压缩边界之后的事件（改 `agent-runtime/src/driver.rs`，接口不变，P3-1）；`agentd` 的系统服务单元 `infra/systemd/agentd.service` | 没人连接时定时任务照常跑完；全部停下后重启，没有东西自己跑起来；标记设上时正在执行的调用跑完，对那个会话发 `Cancel{Now}` 立刻停；标记在时 `agent` 调用被拒；有结果不明的不自动续；`always_on.rs`：连着压缩三次之后，驱动内存里最早的一条事件的 seq 等于最后一次 `Compacted.upto + 1`；从 seq 1 订阅仍然补得出全部事件；后台子会话：没配每日上限时带 `background = true` 的调用被拒，子会话里带 `background = true` 的调用被拒，没停稳的到了 `max_concurrency` 个再开被拒，停稳的实际花费挪进总数、新子会话的上限照公式算；三个会话同时花钱，合计不超上限 |
| 18 | 脱敏、记忆、个人版压缩、助手自己写 skill（写进主助手会话根目录的项目层；助手不写角色，P3-2）；存储加擦除和收回（擦除前先关掉含这个标签的会话；连同被擦的消息留在挂起、批准事件里的拷贝，P3-9）；运行时填来源标签（`effects/model.rs`、`effects/prepare.rs`、`effects/exec.rs` 连同它们的测试；标签跟着内容进子会话、跟着结果回父会话，改 `agent` 工具，P3-9）；宿主命令 `Erase`。做完能在自己机器上当常驻助手用。依赖第 16 步和第 11 步 | 压缩后必须保留的项都在；删掉一个来源后，它的内容和转述都不再出现在请求里；擦除之后重新打开的会话，订阅从 seq 1 补发的内容里没有被擦的原文；擦掉一条带调用的助手消息后，对应的 `Suspended{Approval}` 摘要是占位话、`Resumed` 里没有那几个调用的 `edited_args`；按标签擦时，收到过这份内容的子会话也在含这个标签的会话里 |
| 19 | 主助手、检查助手（一个只读角色 `agents/checker.md`，主助手用 `agent` 工具叫它复核，只给意见，P3-2）、personal 权限档（`default = "ask"`，只放行只读的工具）。依赖第 17 步和第 11 步 | 危险命令被权限档拦下，等人批准（设备通道第 22a 步才有，在那之前批准只从本机 socket 来）；写进项目层 `agents/` 的角色文件不会被加载 |
| 20 | 保险箱（平台相关的 `agent-vault/src/os.rs`：`mlock`）、远程 MCP（扩展 `remote_mcp`，`[ext.remote_mcp.servers.<名字>]`）；模型密钥经 `VaultSecrets`（`agent-host/src/secrets.rs`）交给 Provider，这一步的主干卡把宿主建运行时用的 `EnvSecrets` 换成它（P3-12）；宿主命令 `SecretPut`、`SecretRemove`、`SecretList` | 埋一个假秘密，日志、请求、通知里都搜不到；秘密填不进计划外的网站。泄露测试另加两处（P3-I）：`Progress`、崩溃转储里也搜不到；`os_vault.rs` |
| 21 | 沙箱和浏览器：帮手进程 `agent-helper`（`agent-personal/src/bin/agent-helper.rs`，平台相关的在 `agent-personal/src/os.rs`），系统服务单元 `infra/systemd/agent-helper@.service` 以沙箱用户、浏览器用户各起一个实例（P3-13） | 沙箱里读不到保险箱和数据库；`os_sandbox.rs` |
| 22a | 设备密钥、带签名的批准、通道、通知；远程命令行 `agent-cli/src/remote.rs`（一台设备，走设备通道；自己拼信封，里面的 `Command`、`Update` 用内核的收发类型，P3-1）；宿主命令 `Pair`、`AddDevice`、`RemoveDevice`、`DeviceList` | 另一台设备批准；设备通道上没签名或旧版本的批准被拒；配对中途换了证书，配对失败；配对的回答丢了，重发同一个 `Pair` 拿得到 `host_proof`；开机码错满 5 次作废；同一段 `AddDevice` 的 `payload` 5 分钟内再发一次被拒；`AddDevice` 加进来的新设备拿错的 `host_pin`，连不上；`agent-host/tests/remote_cli.rs` 用 `agent_cli` 的库函数连一个真的 `agentd`（agent-host 对 agent-cli 是开发依赖，反过来不许） |
| 22b | 先由一张主干卡建桩并接线（`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs`，`agent-host/src/keys_attested.rs` 里的 `AttestedKeys`；P3-0 不建，P3-I），再做镜像、验明环境后拿钥匙、控制面。要 owner 先批云上的钱。依赖第 16 步（发布包 Phase 0 起就有，P0-6） | 关机再开机接着跑；控制面日志里搜不到明文 |
| 22c | 先由一张主干卡建 `agent-personal/src/provider/attested.rs` 的桩并接线（P3-0 不建，P3-I），再做加密环境里的模型。依赖 22b；要 Q-G1-13 先定 | 验不过就不发 |
| 23 | 连跑 7 天、红队、升级演练，冻结 v1.0。依赖 17–21 和 22a；22b、22c 做了就一起验，没做不挡 23 | 旧日志在新版本照常打开；过了才冻结 v1.0 |

- P3-0 写骨架和卡时照 Phase 1 的办法分文件：命令的类型（`Command`、`Update`）一次写全、冻结；每条命令的处理函数放在做它的那一步的文件里；新东西尽量放新文件。确实要改别的步或 Phase 1、2 已经交付的文件（上面清单里的那几处、建运行时的那一处），由这一步的主干卡改，串行合并。`plan.py check` 的“每个文件有且只有一张卡管”照样查。

**执行规矩**
- 下面没单列的 X 号已经写进正文或者作废，各在哪：X1 在第 16 节 Phase 0 那段（6 个串行的小 PR，由强模型做）；X3 在第 2 节（测试都放在 `tests/`，内核无条件 `#![no_std]`）；X8 在第 15 节（本机不跑 cargo，另要一台执行机，合并证据只认 CI）；X9 在第 15 节 M2、M5（逐点模拟崩溃、真杀进程）；X10 在第 15 节 M8（断网 CI）；X11 作废（原来的 CI 形状，N119 起以第 15 节 M10 为准）；X14 在第 9 节（内核的 lint 栏杆和依赖白名单）；X16 在第 15 节开头（验证方式编号 M1–M13）；X17、X18 在第 16 节开头（每一步写“查什么”；第 17 节的每个文件有且只有一张卡管）；X19 在第 1 节和第 16 节第 5 步（门槛 G0 不依赖 rust-pi）；X20 在第 14 节门槛 G1（PRD 5 例）；X24 是 X5 的细化，见下面 X5。
- X2 Phase 0 冻结公共入口文件：`Cargo.toml`、`Cargo.lock`、各包的 `lib.rs`、`mod.rs`、`register()`、`deps.allow`、CI 配置。之后的任务不许碰。P0-4 写的 Phase 1 资产文件、P0-5 的 `tests/common/mod.rs`、`tests/vectors_parse.rs` 和测试数据也冻结。冻结的清单写在 `docs/tasks/frozen.json`。例外只有两种：各 phase 的骨架卡（P2-0、P3-0，领域 G 的卡）按 X21 改这些文件，加这个 phase 的依赖（加并钉死）、模块声明、`register()` 条目、新包的 `Cargo.toml` 和工作区成员，Phase 3 的 4 个新包的 `Cargo.toml` 和根 `Cargo.toml` 的工作区成员归 P3-0（第 17 节），也可以改 `ci.yml`，只许加这个 phase 要的任务和参数（P3-0 要加 `--exclude`，R0-5）；P3-0 另改 Phase 1、2 的几处文件，清单以第 16 节 P3-0 一行为准（`Store::erase` 连同它的类型、`KeyRef::Vault` 连同匹配它的地方、`CompactCtx.labels`、命令行的三样默认清单挪进 agent-std），清单以外的不改；`trunk: true` 的卡（主干卡，强模型做，例如改冻结文件的修复卡；第 22b、22c 步开头建桩并接线的卡也是，P3-I）。任务卡的 `owns`、`tests` 记每个文件归哪个任务，`check_paths.py` 按它拒绝碰了别人文件的 PR。任务状态从 git 和 GitHub 推出来，不存在仓库文件里。
  - 冻结的测试文件只许断言每个 phase 都成立的事；会随 phase 变的断言放进归卡的文件（例如 `deploy_smoke.rs`，第 7 节）。
  - 冻结的文件里没有要补的函数体。入口文件（`lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、各包的 `Cargo.toml`）骨架阶段就是最终内容：只有模块声明、`pub use`、已经写完的分发或注册代码。所有冻结的文件（第 17 节标 `[P0-n]` 的）不许有 `todo!()`、`unimplemented!()`；有函数体要补的东西，放进恰好归一张卡的同目录具名文件（标 `[P0-n→k]`，例如 `effects/common.rs`），入口文件里是对它的真实调用。第 17 节里入口文件的标签一律是 `[P0-n]`，不写 `[P0-n→k]`。
  - 内核同理：纯类型文件冻结；`decide/` 下各规则的文件、`evolve.rs`、`view.rs`、`truncate.rs`、`wave.rs`、`status.rs` 是要补的文件。`codec.rs`（手写序列化，`codec_roundtrip` 在 Phase 0 要绿）和 `decide/mod.rs`（分派和规则 U）不是要补的文件，P0-2 写完整、冻结。`state.rs` 里的 `owed()`、`resting()` 在骨架里写成真的（和参考模型里的同名函数一致）。
  - 交付的骨架里就是真实现、冻结、不归卡的：`agent-runtime/src/handles.rs`、`agent-runtime/src/guard.rs`、`agent-runtime/src/os.rs`（X26）、`agent-runtime/src/effect_ctx.rs`（执行器的上下文，只有类型）、`agent-std/src/store/jsonl.rs`（存储的入口：字段、构造、七行转调）、`agent-runtime/src/testkit/` 全部（含 `ctx.rs`、`store_suite.rs`）、`agent-std/src/testkit/fake_server.rs`、`agent-cli/src/doctor.rs`（第 7 节）、`agent-cli/src/lib.rs`（模块声明和控制字符转义的 `one_line`）、MCP 的测试夹具 `agent-cli/tests/fixtures/mcp_echo.py`（D9），以及它们的自测 `agent-runtime/tests/testkit_selfcheck.rs`、`agent-runtime/tests/os_selfcheck.rs`、`agent-std/tests/fake_server_selfcheck.rs` 和验收测试 `agent-cli/tests/deploy_smoke.rs`。要守住的性质见 R19。P0-G03、P0-G04 的 `green_cmd` 各跑自己那份自测。如实说明（本机做过什么以第 15 节那一句为准）：自测里 `testkit_selfcheck`、`fake_server_selfcheck` 在本机运行过、全过；`os_selfcheck`、`deploy_smoke` 没有运行过，第一次运行在 Phase 0 的 CI 上，不过就在那个 PR 里修（那时文件还没冻结）。理由：骨架卡没有两段式提交，被依赖最多的代码不能在没有测试的情况下由 Phase 0 的 PR 当场补；`handles.rs` 要是归卡，运行时、std、cli 几乎每张卡的测试都得等它，这层依赖又全靠写卡的人记得写。
  - Phase 0 的 PR 不新写任何文件：每个 PR 的每个文件都已经在交付的目录里（配置和说明类文件 `ci.yml`、`deny.toml`、根目录的说明文件也是这一轮写好的；`clippy.toml` 没有要配的项，不建），用 `plan.py slice` 切出来提交（X21）。卡的 `notes` 只写两件事：这个 PR 让哪些 CI 检查第一次运行；红了在这个 PR 里修（骨架卡可以改冻结文件）。
  - CI 从 P0-5（卡 `P0-G05`）起查这一条：脚本放进 `check_rails.sh`，读 `docs/tasks/frozen.json`。
  - 仓库里的文件（代码注释、清单、README）只能引用本文件开头编号表里有的编号（R、RT、G、SEC、STD、D、K、T、U、VW、I、X、M、S、C、P2-、P3-、第 19 节不带连字符的 N 编号等）和本文件的节号。不在编号表里的别处编号（例如骨架注释里现在的 B1、B4、B7，和带连字符的 `N-数字`）一律换成本文件的节号或对应编号，查不到对应的就删掉那个引用；也不引用仓库外的工作目录。
- X4 两次提交由外层脚本做，不靠执行模型自觉：第一次只含测试文件且必须是红的，第二次不含测试文件且必须变绿。CI 里 `tools/check_tdd.py` 查：至少两个提交；第一个提交只动这张卡 `tests` 里的文件；之后的提交不动任何测试文件（`crates/*/tests/**`）。改了卡管不到的文件由 `tools/check_paths.py` 拒。快照类的期望值在任务卡里写死。以后要改测试的，交给强模型。
- X5（X24 细化后）任务卡的字段。字段全表、类型、必填与否见 `repo/docs/tasks/SCHEMA.md`，以它为准；这里只列名字：
  - 手写的文件只有两种：`docs/tasks/*.json`（按领域分，一个文件 `{area, tasks}`）和 `docs/tasks/frozen.json`（冻结清单，每条 `{glob, by}`）。
  - 一张卡手写的字段：`id`、`title`、`phase`、`tier`（cheap/strong）、`size`（S/M/L）、`owns`、`creates`（只有骨架卡写）、`tests`、`fixtures`、`read`（最多 5 处 spec 小节）、`needs_real`（这张卡的测试要用到真实现的源文件，X23）、`after`（同一领域内写明的先后，X23）、`cases`、`red_cmd`、`green_cmd`、`max_lines`（不写就按 `size`：S 200、M 400、L 600；上限是拦失控的，不是逼执行模型压行数）、`trunk`（主干卡，默认 `false`）、`network`、`reqs`（可选：这张卡交付的需求或不变量编号，例如 `["R1-5", "I3"]`）、`notes`。禁区就是冻结清单，不另设字段；“说明没写清就停下，开一个标 blocked 的草稿 PR”是固定的一句，`plan.py card` 照旧渲染进每张卡，也不设字段。
  - 不手写：`depends_on` 由 `tools/plan.py` 算出来（已合并才算）；`contract` 不存进 json，出卡时由 `plan.py card <id>` 把 spec 小节和桩文件原样抄进去。
  - 卡上的 `reqs` 照旧，不生成别的文件。不加“哪些需求没人认领”的机器检查：需求清单没有机器可读的来源，为它造一份是多出来的工程；覆盖情况由终审核对。
- X6 内核的 `decide` 一条规则一个文件，各配一个向量测试文件。先有主干任务“状态 + evolve + 公共函数（K1、K3、K4、W）”，之后各规则并行。
- X7 并行上限 8 条跑道（跑道怎么隔离见第 14 节“跑道的隔离”）。每次合并后重算拓扑。合并只有一种方式，乐观合并：
  - PR 自己的必过检查（三个系统）全绿就 `gh pr merge --squash --match-head-commit`，不先合进最新的主干、不再跑一遍；`gh pr merge` 失败、没冲突就隔 30 秒再试，最多 `LANE_MERGE_TRIES` 次（默认 5），有冲突退回第 1 步重做。依据：每个文件只归一张卡、入口文件冻结、卡的测试要的实现开工前已合并，`pull_request` 的 CI 测的又是“PR 合进当时的主干”，两张卡各自绿、合起来红的缺口只剩“CI 跑完到合并之间”合进来的那几个。换来的：合并不排队；一个一个合、每合一个在最新主干上再跑一遍 CI 的话，8 条跑道一小时只合四五个。
  - 兜底：`ci.yml` 在 `push` 到 `main` 时也跑（三个系统；连着合几个只测最新的）。main 红了，跑道全停在原地等它修好，不把失败喂给模型：第 1 步不开工（把 main 弄红的那张卡，`plan.py next` 已经当它做完了，它的下游这时开工会撞上它的毛病）；第 7 步等 main 修好、合进来再跑，不算一轮；第 9 步等 main 变绿再合（红着还往上合，红的区间越拉越长，越难找出是哪张卡弄红的）。看到红的跑道先让那遍运行重跑一次失败的作业（只对第一次尝试），一个偶发失败不至于让所有跑道停 90 分钟。修 main 归强模型，不 revert：被撤回的卡标题还在 main 上，`plan.py next --from-git` 会当它做完了。
  - 主干卡和骨架 PR 改已有的文件，不在这个保证里，照旧先合进最新的主干、等 CI 再绿一遍才合。分支保护不勾“合并前分支必须是最新的”。
  - 不用 merge queue：个人名下的仓库没有这一项（O1 定的仓库就在个人名下）；有 merge queue 的仓库上乐观合并照样能用，不另写一套。私有仓库只有 Free 套餐时没有分支保护，必过检查拦不住合并，不支持（表在 `docs/05-runbook.md` 1.1 节）。步骤在 runbook 3.1 节第 9 步和第 5 节。
- X12 pi 的用法写进 runbook：外面包 `timeout`；成败只看 `cargo test` 和 diff；任务卡用文件传；每个任务单独的会话目录；每个开关都要对着本机 pi 文档核实并注明版本（本机 0.85.1，最新 1.9.0）。Bugbot 修复最多 3 轮，之后升级给强模型。
- X13 Bugbot：规则放 `.cursor/BUGBOT.md`；每次推送自动触发；机器人账号发的 `bugbot run` 不算数；用 `gh api repos/{o}/{r}/pulls/{n}/comments` 读 `cursor[bot]` 的行内评论；它的检查默认不拦合并，所以跑道脚本要自己读评论再决定。规则里有一条：测试里写死监听端口的要指出来（要绑 `127.0.0.1:0`，第 15 节）。还有一条：任务卡新加的 `#[allow(<lint>)]`、`#[expect(<lint>)]` 没带 `reason` 的要指出来（X15）；执行模型不写 PR 正文（正文由跑道脚本生成），所以理由只写在属性里，不另要求“写进 PR 说明”。
- X15 桩的约定：内核的桩返回占位值；别的包用 `todo!()`。例外一处：agent-cli 的 `run::main` 在骨架里是 Phase 0 那句固定提示（打印一行英文，退出码 1，第 7 节），不是 `todo!()`，Phase 1 的卡整个替换。门槛 G1 检查 `crates/` 下的 `.rs` 文件里没有 `todo!()`，也搜不到那句提示（`tools/check_rails.sh --gate g1`；文档可以引用这两样，第 14 节）；这一项不在每个 PR 的 CI 里查（见 M9）。
  - 骨架里压“没人用”警告的写法：`#[expect(dead_code)]` 只许放在“第一个调用者和它归同一张任务卡”的条目上（那张卡接上调用时自己删掉这一行）；其余一律用 `#[allow(dead_code, reason = "骨架")]`，免得一张卡为了删别人文件里的一行而越界。骨架必须 0 警告（CI 里 clippy 是 `-D warnings`）。门槛 G1 的 `check_rails.sh --gate g1` 查全仓库不再有带“骨架”字样的 `allow(dead_code)`，由收尾的主干卡统一清掉。
  - 骨架期间“依赖还没用上”的警告（cargo 对清单报的 `unused_dependencies`）：不删依赖，`Cargo.toml` 在骨架阶段就是最终内容，这个 phase 要用的依赖必须已经列着。根 `Cargo.toml` 的 `[workspace.lints.cargo]` 里写 `unused_dependencies = "allow"`，上面一行注释“骨架期间；本 phase 的门去掉”。每个 phase 的骨架 PR 加上这一行，那个 phase 的门（G1、G2、G3）的收口卡去掉它；`check_rails.sh` 在门上查它不在了。和 `#[allow(dead_code, reason = "骨架")]` 是同一个做法。钉死的 cargo 不认这张表时，退而在各自的桩文件里写一行真实的引用，不许为了消警告删依赖。cargo 对 `[workspace.dependencies]` 报的“列了但没有成员用”不该出现（Phase 2 的候选不放进去，第 18 节）。目标不变：完整编译 0 个错误、0 条警告。
  - 长期保留的 lint 例外（不带“骨架”字样，门不清它们）：冻结的公开类型不为了过 lint 改形状，在那个条目上写 `#[allow(clippy::<名字>, reason = "<理由>")]`，理由要是真的（为什么这里照 lint 的建议改反而不好）；lint 指出的是真毛病就改代码，不压。现有五处：`agent-kernel/src/wire.rs` 的 `Update`（`large_enum_variant`：事件是这个枚举的主要内容，装箱只会让每条事件多一次分配）；`agent-kernel/src/decide/model.rs` 的 `model_done`（`too_many_arguments`：参数和 `Input::ModelDone` 的字段一一对应）；`agent-runtime/src/assemble.rs` 的 `assemble`（`too_many_arguments`：参数是一次装配的全部输入，各从运行时的不同地方来；为这条 lint 包成结构体，两处调用反而各要多造一个只用一次的值）；`agent-cli/src/args.rs` 的 `Parsed`（`large_enum_variant`：每个进程只造一个，装箱换不来什么）；根 `Cargo.toml` 的 `[workspace.lints.clippy]` 里 `result_large_err = "allow"`（`ModelError` 这类错误类型出现在很多函数的返回值里，只走出错这条冷路径，不逐个压）。`docs/04-spec/16-ci-and-gates.md` 列一张表（条目、lint 名、理由），照仓库里的实际内容写。任务卡里 clippy 报了警告先改代码；确实要压，必须带 `reason`，并在 PR 说明里写出来。
- X21 每个 phase 开头有一个骨架 PR（强模型做）：加这个 phase 的全部桩文件、模块声明、`register()` 条目和测试资产；合并之后这个 phase 的任务才并行。Phase 0 的六个 PR 就是 Phase 1 的骨架（P0-6 是发布和安装）；Phase 2 的骨架 PR 叫 P2-0；Phase 3 的叫 P3-0。有了骨架，编译依赖在 phase 开头就全部满足，决定先后的只剩两样：测试依赖（一张卡的测试要用到的真实现）和文件归属。Phase 0 的六个 PR 不手工拷文件：交付的仓库目录就是 P0-6 合并之后的样子，`python3 -I tools/plan.py slice <骨架卡> --bundle <交付目录>` 把这张卡 `creates` 里的文件拷进工作树，并给还没有入口文件的包、清单里声明了而文件还没到的测试写占位（P0-1 的占位）；做法见 `docs/05-runbook.md` 8.1。
- X22 spec 里的 Rust 类型和接口签名不手抄：用 `<!-- include: 路径 -->` 指令引用骨架文件，由 `repo/tools/spec_include.py` 展开成原文；CI 用 `--check` 保证文档和代码逐字一致（M9）。只有冻结文件逐字比：指向归卡文件（任务卡 `owns` 里的）的代码块是骨架那一刻的桩，是签名和文件头说明这份契约，实现合进来之后不跟着变、`--check` 也不比；卡不改 spec，执行模型从卡里看桩（卡印的是源文件现在的样子）。实现合进来之前要重新取一个桩：删掉那段旧代码块、留着指令，再跑不带参数的 `spec_include.py`。主干卡的 `owns` 是空的，它改的冻结文件照旧逐字比、照旧要重跑。
- X23 任务卡不写“依赖哪张卡”，写 `needs_real`（这张卡的测试要用到真实现的那些源文件）；`tools/plan.py` 按“文件归哪张卡”把它换算成卡与卡的依赖，再算波次、跑道和关键路径。同一个领域内部可以用 `after` 写明先后。
- X25 脚本的名字（第 17 节以这些为准）：
  - `tools/plan.py`：校验任务卡（`plan.py check`）、算波次（`plan.py waves`）、出卡（`plan.py card <id>`）、生成 `docs/06-topology.md` 里的生成块（`plan.py write`，不生成别的文件；`write --check` 只查它是不是最新的，SP5）、取下一张卡（`plan.py next`，SP6）。
  - `tools/check_paths.py`：PR 只动了自己卡的文件。
  - `tools/check_tdd.py`：两次提交。
  - `tools/check_elision.py`：文档和代码里没有省略。 <!-- elision-ok -->
  - `tools/spec_include.py`：spec 里引用冻结文件的代码和源码逐字一致（归卡文件的代码块是骨架时的桩，不查，X22）。
  - `tools/usegraph.py`：从源码扫出文件之间的引用，只作附录和提醒。输出是 `docs/04-spec/_generated/usegraph.json`，按骨架生成，Phase 1 起不再更新；它是拓扑文档的文件级依据，所以留着。
  - `tools/lane.sh`：一条跑道跑一张卡的全流程（SP6）。排工作顺序：`tools/lane.sh` 和 `plan.py waves`、`plan.py next` 现算，不读生成的文件。macOS 自带的 bash 3.2 也能跑（不用 bash 4 才有的 `mapfile`）；Windows 上的执行机用 WSL2，不另外支持。
  - `tools/lane_sim/run.sh`：把 `lane.sh` 第 1、3、5、7、8、9 步的主要分支走一遍（24 个场景：乐观合并的成功、重试、冲突、被关；main 红时不开工、等它变绿、只重跑一次；旧的 Cubic 结果、重跑后的新一次尝试、一直不出结果、必过检查缺一项、认不出的场景名；认别的卡和自己留的 `todo!()`），用本地裸仓库和假的 `gh`、`pi`、`cargo`，不花钱、不联网。各条分支由 CI 的 `plan` 作业跑 `bash tools/lane_sim/run.sh` 覆盖（`tools/selftest.sh` 调它）。
  - `tools/package.sh`：打包，发布作业和 CI 的部署冒烟共用（P0-6）。
  - `tools/check_rails.sh`：全部 grep 类栏杆（`extern crate std`、`crates/*/src/` 里的 `cfg(test)`、tools/ 和 ext/ 里的 `std::fs`/`tokio::fs`/`std::process`、`preserve_order`，X3、D10、X14；冻结文件里的 `todo!()`、`unimplemented!()`，X2）加内核依赖白名单对比（X14）；平台专有的写法只在 `os.rs`、`os_*.rs` 里（X26）；`--gate g1` 时加查 `todo!()`、Phase 0 那句固定提示、带“骨架”字样的 `allow(dead_code)` 和 `unused_dependencies = "allow"`（X15）。
- X26 平台专有的写法（`cfg(windows)`、`cfg(unix)`、带 `target_os` 或 `target_family` 的 `cfg`、`std::os::`）只许出现在文件名是 `os.rs` 或 `os_*.rs` 的文件里，`check_rails.sh` 查（X25）。现在四个：`agent-runtime/src/os.rs`（交付时就是真实现、冻结，X2；放运行时包而不放 std 包的理由：`doctor` 在 Phase 0 就要用；运行时包不依赖 reqwest，在一台机器上就能替另外两个系统做编译检查，这个检查现在不另做，见下面“写法”）；`agent-std/src/env/os_spawn.rs`（起进程时选进程组还是作业对象，归卡，`strong`）；`agent-cli/src/os_signals.rs`（信号，归卡）；`agent-cli/src/os_box.rs`（隔离用的三个隐藏子命令，P15-E01）。一期的 `docs/03-tech-prd.md`、ADR-0002、ADR-0021 写的是当时的三个，那几份不再跟着改，以这里为准。
  - 写法：尽量写成“每个系统都编译的纯函数 + 很薄的按系统分支”，这样 Windows 的逻辑（路径换算、保留名、shell 的查找顺序、`PATHEXT`、环境变量白名单）在 macOS 和 Linux 的 CI 上也有测试。平台分支能写成 `if cfg!(windows)` 的都这样写（两边在每个系统上都过编译器）；只有离不开系统专有接口的几处用 `#[cfg]`：`os.rs` 的三个小函数、`os_spawn.rs` 的进程组和作业对象、`os_signals.rs` 的信号、`os_box.rs` 的 `exec`。所以不另做“下载 Windows 目标做一次只编译的检查”：只有这几处本机的编译器看不全，Windows 上的编译和测试都在 CI 上。
  - 测试同理：只在某个系统上有意义的测试写进 `tests/os_*.rs`，在那里用 `#[cfg(unix)]`、`#[cfg(windows)]` 标；别的测试文件三个系统上都要过。测试里的路径从临时目录拼，不写死 `/tmp`，不写死分隔符；测试里的 shell 命令只用 spec 列出的那几个（Git Bash 里也有的）。
  - 只在某个系统上失败时，照失败日志改代码；不许用 `cfg` 把测试在那个系统上关掉（栏杆和 Bugbot 查）。

**spec、任务卡、拓扑、跑道的结构（SP1–SP6）**

编号叫 SP，是为了不和第 15 节的验证方式 M1–M13 重名。

SP1 spec 的文件清单（`repo/docs/04-spec/`，名字定死）：

| 文件 | 内容 | 小节锚点（任务卡的 `read` 用） |
|---|---|---|
| `00-readme.md` | 怎么读、编号和锚点的规矩、include 的规矩、不许省略的规矩、名词表 | — |
| `01-kernel-types.md` | 内核全部类型（include 源码原文）；序列化 S1–S6；每种事件、输入、effect 各一个 JSON 例子（取自向量） | `{#ids}` `{#block}` `{#event}` `{#input}` `{#effect}` `{#state}` `{#status}` `{#codec}` |
| `02-kernel-rules.md` | K1–K4、T1–T16、W 逐条：前提、步骤（编号）、落什么事件、发什么 effect、拒绝什么；“输入 × 阶段”全表和 evolve 表（include 生成的文件）；I1–I14 | `{#k1}` 到 `{#k4}`、`{#t1}` 到 `{#t16}`、`{#w}` `{#table}` `{#evolve}` `{#invariants}` |
| `02a-kernel-reference-model.md` | 参考模型 `model/kernel_model.py` 的原文（include）。规则有歧义时以它和向量为准 | `{#model}` |
| `03-kernel-view.md` | 视图 VW1–VW8、截断函数、压缩切点，各带例子 | `{#view}` `{#truncate}` `{#cuts}` |
| `04-runtime-contracts.md` | 六个接口和上下文类型（include）、七个调用、`Update` 流、运行时的错误 | `{#provider}` `{#env}` `{#store}` `{#tool}` `{#extension}` `{#compactor}` `{#ctx}` `{#api}` `{#update}` |
| `05-runtime-driver.md` | 驱动循环、四个执行器逐步、钩子顺序、内容入口的顺序、“每个 effect 恰好回一次”的对照表、崩溃和恢复、运行时自己落的 `Custom` 的 `kind` 清单（R7） | `{#driver}` `{#prepare}` `{#model}` `{#gate}` `{#exec}` `{#hooks}` `{#ingest}` `{#recover}` `{#registry}` `{#assemble}` `{#subscribe}` |
| `06-registry-config.md` | 13 张表、可信层和不可信层、每种配置文件的完整例子和字段表、名字怎么解析 | 每张表、每种文件一个锚点 |
| `07-std-providers.md` | 两种协议的请求和流的逐字段对照、SSE 解析器、SSE 样板（include `tests/data/sse/doc_*`，标明“照文档手写，不是真机录制”）、错误到 `FailClass` 的对照表、同一条目内重试的次数和退避、`retry-after`、三个超时和默认值的出处、代理、HTTP 客户端和根证书（5.7、STD1）、各协议支持的图片类型和大小上限（4.5）、思考块规则、假模型服务器 | `{#anthropic}` `{#openai}` `{#sse}` `{#failclass}` `{#thinking}` `{#fake-server}` |
| `08-std-store-env.md` | jsonl 的行格式、锁文件、落盘（目录落盘、改名重试）、内容块、半行恢复；本地 Env 的路径解析（含 Windows 的三种写法和名字检查，G7）、符号链接、找 shell、起进程（`ExecCommand`、进程树）、记住当前目录、环境变量白名单（按系统分）、输出上限 | `{#jsonl}` `{#blobs}` `{#lock}` `{#env-path}` `{#env-exec}` |
| `09-std-tools.md` | 每个工具：名字、给模型看的说明原文、参数的 JSON Schema、行为步骤、上限、报错原文、并发类别 | 每个工具一个锚点（工具名） |
| `10-std-extensions.md` | 权限档、说明文件（AGENTS.md）、skills、遮盖、MCP 客户端、压缩器 | 每个扩展一个锚点 |
| `11-cli.md` | 每个开关（含 `--debug` 的输出细节）、各模式、退出码、`--json` 每一行的形状、信号（含 Windows 的对应）、批准时的提示原文、`--version` 的输出、`doctor` 的各项检查和输出、Phase 0 那句固定提示 | `{#flags}` `{#exit}` `{#json}` `{#signals}` `{#approval}` |
| `12-errors.md` | 全部错误码一张总表：码、含义、谁产生、调用方该怎么办、对应的退出码；给模型看的固定句子和系统自己写进事件的文字（英文原文，3.8、4.5）一张表 | `{#reject}` `{#failclass}` `{#runtime}` `{#store}` `{#env}` `{#tool}` `{#exit}` |
| `13-invariants.md` | 红绿灯不变量：编号、一句话、**破了哪个测试变红**（文件和测试名）、查法（向量/模拟/编译期/CI 脚本）、哪个 phase 亮灯、归哪张卡 | `{#lights}` |
| `14-phase2.md` | Phase 2 的增量约定（同步内联的子 agent、命令、工厂的 worker 用法）；发布不在这里（P0-6） | 每条一个锚点 |
| `15-phase3.md` | Phase 3 的约定（宿主、`Inbound` 的来源、保险箱、设备批准、擦除、记忆） | 每条一个锚点 |
| `16-ci-and-gates.md` | CI 每个 job 的名字和命令原文（三个系统，M10）；部署冒烟；发布和安装（`release.yml`、安装脚本、`package.sh`、版本规则，P0-6）；门 G0–G3 各查什么、用什么命令；验收 A1–A8 的脚本说明；测试约定（要监听的测试绑 `127.0.0.1:0`，第 15 节；只在某个系统上有意义的测试，X26） | `{#ci}`、`{#g0}` 到 `{#g3}`、`{#a1}` 到 `{#a8}` |
| `_generated/` | 转移表、evolve 表、引用图 `usegraph.json`（都是脚本生成的；引用图按骨架生成，Phase 1 起不再更新） | — |

- 锚点写法：标题行末尾写显式锚点，例如 `## T5 闸门回报 {#t5}`。一个文件里锚点不重名。
- 类型和签名一律用 include 指令引用源码（X22），不手抄。规则用编号步骤和表格。每个小节自成一体：读这一节不用翻别的节才能动手。
- 凡是“执行模型要照着写出字符串”的东西（报错原文、给模型看的工具说明、提示原文、配置键名、JSON 键名），spec 里写出原文，不写“类似这样”。

SP2 全部文档的权威顺序（写进 `docs/04-spec/00-readme.md` 和 ADR-0024）：
1. 骨架源码里的签名和类型。
2. 内核的向量和 golden 日志。
3. 参考模型 `model/kernel_model.py`。
4. spec（`docs/04-spec/`）的文字。
5. 任务卡。
6. ADR（已采纳的；编号大的盖编号小的）。
7. 架构总览 `docs/02-architecture.md`。
8. 技术 PRD。

- 执行模型只读 1–5。
- P0-1 合并之后，技术 PRD 是那时的快照，不再跟着改；已有的 ADR 也不再改，改设计写新的一份（下面一条）。理由：技术 PRD 只是基线换个排法，排在最后、执行模型不读，每改一处设计都要在三个地方各改一遍，迟早有一处漏改；ADR 本来就是编号大的盖编号小的，不用回头改旧的。上面的和下面的不一致，以上面的为准，下面的算文档 bug；执行模型遇到就停下上报，不自己挑一边。
- 以后改设计：先写新 ADR，同一个 PR 里改 spec、骨架和架构总览。
- 参考模型里每条规则一个函数，函数名和 Rust 文件一一对应（例如 `decide/gated.rs` ↔ `t5_gated`），spec 的每条规则写明对应的函数名。

SP3 任务卡怎么拆：
- 一张卡 = 一个说得清的行为，改 1–3 个源码文件，实现一般不超过 300 行（拆卡时的目标；拦失控的新增行数上限按 `size` 另定，见 X5），自带测试文件。
- `tier` 定 `strong` 的只有：各 phase 的骨架卡（G）、内核主干（evolve、K1 小工具、K3/K4 公共函数）、驱动和四个执行器、内核的模拟测试 `sim.rs`（M2）、jsonl 存储的落盘和锁、起进程和杀进程组、命令行的接线和读更新（`run.rs`、`feed.rs`）、MCP 握手、`agent` 工具（`tools/agent.rs`，`P2-S09`）、主干卡（`trunk: true`）、跨包的集成和门（X）。其余都是 `cheap`。`strong` 的卡数以 `docs/06-topology.md` 4.0 节的表为准：Phase 1 是 29/85（13 张集成和门的卡按这条规矩全是 `strong`，其余 72 张里 16 张），Phase 2 是 10/17。
- `needs_real` 只写测试真正要用到真实现的文件。能用 testkit 假件（Phase 0 就是真的）代替的，不写。testkit、`handles.rs` 和 `guard.rs` 永远不写（R19 的性质）。
- 领域 G（骨架卡）：`owns` 为空，用 `creates`（glob）写这一个 PR 新建的全部文件，文件可以还不存在；一次或多次提交都行，不查两次提交，也不查文件归属。
- 领域 X（集成和门）：只有测试、没有实现（`owns` 为空），一次提交，不查两次提交。测试失败说明前面某张卡有 bug，另开修复卡。
- 内核规则卡的测试来自冻结的向量文件（`cases` 写成向量对象）。红提交只加一个十来行的测试入口文件；便宜模型不许碰向量。
- Phase 1 里，默认实现的叶子（模型接入、存储、Env、各工具、各扩展）和命令行的纯函数（解析参数、渲染输出）不依赖驱动和执行器，从第 1 波起就和内核主干同时开工，不在关键路径上。
- Phase 1 的关键路径应当只经过内核、运行时、命令行、端到端和门 G1 的卡，不经过叶子（上一条）；实际是哪几张卡由 `plan.py` 按工作量算，以 `docs/06-topology.md` 4.5 节为准。

SP4 各 phase 的任务卡写到多细：

| phase | 任务卡 | 说明 |
|---|---|---|
| 0 | 6 张骨架卡 `P0-G01`–`P0-G06`，写明 `repo/` 里现有的每个文件进哪个 PR（没有要补的文件，X2） | 骨架文件这次已经写好。本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。Phase 0 是“用 `plan.py slice` 切成 6 个 PR 提交 + CI 跑绿” |
| 1 | 全部任务卡，文件级，能直接开工 | 骨架已在，编译依赖已满足 |
| 2 | 任务卡，文件级，标“暂定”：骨架卡 `P2-G01` 建文件之后才能精确到签名 | 文件还不存在，所以这一层的拓扑来自设计，不来自编译器 |
| 3 | 不出任务卡，只给步骤级的先后表 `docs/tasks/phase3-steps.md`（第 16–23 步，哪些串行、哪些并行、哪些要 owner 先批钱） | 到 `P3-G01` 时再出卡 |

SP5 拓扑文档 `repo/docs/06-topology.md` 的结构：
1. 方法和证据分三类，明说：**编译器给的**（包与包的依赖，来自 `cargo metadata`；骨架整体 `cargo check` 通过；`Send + 'static` 断言通过；每个源码文件都在编译产物的依赖清单里）；**源码扫描给的**（文件之间的引用图，启发式；按骨架生成，Phase 1 起不再更新）；**声明的**（`needs_real`，由卡写明，靠“红必须红、绿必须绿”在跑的时候自己验出错）。
2. 结论一句话：骨架合并之后，任务之间没有编译先后；先后只来自“测试要用谁的真实现”和文件归属。
3. 主干（必须串行）的清单。
4. 每个 phase 的波次表、关键路径、冲突检查（`plan.py write` 生成）。手写的说明不另抄这些表，说到其中的数写明以哪一块为准。生成块的内容只由任务卡和冻结清单算出来，不看工作树里有哪些文件；文件归属的总数（共几个文件、冻结几个、归卡几个）只在 `plan.py check` 的输出里。理由：任务 PR 会加测试文件，骨架 PR 的中间树文件也不全，生成块要是随之变，`plan.py write --check` 在几乎每个 PR 上都会红。
5. 一张卡从开工到合并的流程表（每步的命令、成功的判据、失败怎么办、几次之后升级）。
6. 没验证的东西（本机只运行过四个测试文件，别的测试没运行过；Linux 和 Windows 上的编译、`cargo deny` 在 Phase 0 的 CI 上；pi 的开关按哪个版本核的）。

SP6 一张卡的流程（`tools/lane.sh <id>` 照这个写）：

| 步 | 做什么 | 判据 | 失败 |
|---|---|---|---|
| 1 | `git fetch`；`git worktree add <跑道目录>/<id> -b task/<id> origin/main` | 目录建好 | 退出 |
| 2 | `python3 tools/plan.py card <id> > <会话目录>/card.md` | 退出码 0（没有 `!! 缺`） | 标 blocked |
| 3 | 红：新开一个 pi 会话，只写 `tests` 里的文件 | 改动只在 `tests`；`cargo test --no-run` 过；`red_cmd` 失败 | 重试 2 次，再不行标 blocked |
| 4 | 提交 `[<id>] test: <说明>` | — | — |
| 5 | 绿：另开一个 pi 会话，只改 `owns` 里的文件 | 改动只在 `owns`；`green_cmd` 过；fmt、clippy 干净；新增行数不超上限 | 把失败输出喂回去，最多 3 轮，再不行升级给强模型 |
| 6 | 提交 `[<id>] impl: <说明>`；推送；`gh pr create`（标题 `[<id>] 标题`，正文带红和绿的输出片段） | PR 建好 | 退出 |
| 7 | 等 CI | 全绿 | 取失败日志喂回去修（只改 `owns`），最多 3 轮 |
| 8 | 读 Bugbot 的行内评论 | 没有未处理的评论 | 修、推送、再等，最多 3 轮，再不行升级 |
| 9 | 合并：main 的 CI 红着先等它变绿；PR 的 CI 全绿就 `gh pr merge --squash --match-head-commit`（乐观合并，X7） | 已合并 | 冲突：退回第 1 步重做（基于新的 main）；重试次数用完、main 红了 90 分钟还没修好：标 blocked |
| 10 | `git worktree remove`；删本地分支；`plan.py next --lanes 8 --running <正在做的>` 取下一张 | — | — |

- 红和绿是两个不同的会话（互相看不到对方的对话）。成败只看命令的退出码和 diff，不看模型自己怎么说。
- 跑道在执行机上只跑本机系统的测试；另外两个系统的结果从 PR 的 CI 看（第 7 步）。只在某个系统上失败时，照失败日志改代码，不许用 `cfg` 把测试关掉（X26）。
- 每一步外面包超时。每张卡一个独立的会话目录，留作证据。

## 17 结构化目录（全量）

- 机器认的归属在任务卡（owns、creates），plan.py check 查；这里的目录是给人看的同一份内容，各 phase 的骨架卡改卡时一起改。
- 仓库根目录在下面写成 `repo/`：交付包里是 `repo/` 这个目录，仓库建好之后就是仓库的根。
- 方括号是建它的那一步（第 16 节）。`P0-n` 是 Phase 0 的第 n 个 PR，数字是步号。
- 各包 `tests/` 下的测试文件按任务卡列，方括号里是写它的那张卡的编号（`P1-K05`、`P2-S01` 这样的；`docs/tasks/*.json` 里卡的 `tests`）。标签和卡号的对应：`P0-1` 到 `P0-6` 是骨架卡 `P0-G01` 到 `P0-G06`，`P2-0` 是 `P2-G01`，`P3-0` 是 `P3-G01`。
- `[P0-n]`：这个 PR 里写完，之后冻结。`[P0-n→k]`：P0-n 建桩，第 k 步写实现。只有一个数字：那一步新建并写完。
- 入口文件（`lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、各包的 `Cargo.toml`）一律标 `[P0-n]`（Phase 3 的标 `[P3-0]`），不写 `[P0-n→k]`；标 `[P0-n]` 的文件里没有 `todo!()`、`unimplemented!()`（X2）。agent-std 的各个子目录有没有 `mod.rs` 以骨架实际的文件为准。
- 四个包的 `lib.rs`（agent-cli 另有 `main.rs`）P0-1 先放占位（空的 `lib.rs`，和只有 `fn main() {}` 的 `main.rs`），方括号里标的是它得到 Phase 0 最终内容的那个 PR。
- `[P2-0]`、`[P2-0→k]`、`[P3-0]`、`[P3-0→k]`：这个 phase 的骨架 PR 里写完，或骨架 PR 建桩、第 k 步写实现（X21）。`[P3-0]` 写完的有：模块声明、`register()`、Phase 3 新包的 `Cargo.toml` 和根 `Cargo.toml` 的工作区成员（X2 的例外）。
- 资产文件：Phase 1 的（agent-std 的 `models.toml`、`prompts/system.md`、`prompts/compact.md`、`prompts/tools/{read,write,edit,bash}.md`、`profiles/default.toml`、`profiles/readonly.toml`）标 `[P0-4]`，按 spec 写出真内容，之后冻结，spec 用 include 引用它们；Phase 2 的（`prompts/coding.md`、`prompts/tools/{grep,find,ls,agent}.md`）标 `[P2-0]`。Phase 3 的提示词、角色、权限档和测试文件仍写“那一步新建并写完”。

```
repo/
├── Cargo.toml  Cargo.lock  rust-toolchain.toml  deny.toml                       [P0-1]
├── AGENTS.md  CLAUDE.md  README.md  THIRD_PARTY.md                               [P0-1]
├── .gitattributes              # * text=auto eol=lf，二进制另标；测试数据目录不转行尾，.bat、.cmd 用 CRLF   [P0-1]
├── .gitignore                  # 编译目录、Python 字节码缓存、.DS_Store；执行脚本把没忽略的新文件都算成卡的改动   [P0-1]
├── .cargo/config.toml          # 给 x86_64-pc-windows-msvc 静态链接 C 运行库（P0-6）   [P0-1]
├── LICENSE                         # 仓库公开时再加；在此之前按私有处理，不属于 P0-1
├── .github/
│   ├── workflows/  ci.yml [P0-1]  nightly.yml [9，卡 P1-X12]  release.yml [P0-6]
│   └── CODEOWNERS                                                                [P0-5]
├── .cursor/BUGBOT.md                                                             [P0-1]
├── install/  install.sh  install.ps1  README.md   # 安装脚本（P0-6）            [P0-6]
├── docs/
│   ├── 00-direction.md         # 方向、架构一览（四层、一次输入怎么走、六个方面靠什么、定了就难改的）和 phase 划分（Phase 0–3 各做什么、做完是什么水平、Phase 4 是 Anchor 且现在不落实、明确不做什么）  [P0-1]
│   ├── 00-assumptions.md       # 假设和没核实的事实：每条写是什么、现在按什么做、怎么核实、在哪一步核实；第 20 节的未决项和各文档里标“未核实”的都收进来  [P0-1]
│   ├── 02-architecture.md      # 架构基线本身（终稿时由本文件原样拷入）；PRD、ADR、spec、任务卡里写“基线第 N 节”的，指的都是它  [P0-1]
│   ├── 03-tech-prd.md          # 技术 PRD：做什么、不做什么、各 phase 的需求和门槛、安全边界     [P0-1]
│   ├── 03-adr/NNNN-名字.md     # 一个决定一份：选了什么、没选什么、为什么                      [P0-1]
│   ├── 03-adr/README.md        # ADR 索引：按主题分组，每份一行（编号、题目、状态、一句话决定）   [P0-1]
│   ├── 03-adr/evidence/        # ADR 引的两份调研记录（research-rust.md、research-standards.md），原样存档，省略检查不查它  [P0-1]
│   ├── 04-spec/                # 约定全文：类型、签名、规则表、报文形状；任务卡的 contract 从这里原样抄（每个文件的内容和锚点见 SP1）；
│   │                           # 每个文件进哪个 PR 按第 16 节的切法原则（和它 include 的最后一个文件同一个 PR）；下面的标签和 Phase 0 的卡（`docs/tasks/phase0.json` 的 `creates`）一致
│   │   ├── 00-readme.md  12-errors.md  13-invariants.md  14-phase2.md  15-phase3.md  16-ci-and-gates.md   [P0-1]
│   │   ├── 01-kernel-types.md                                                   [P0-2]
│   │   ├── 04-runtime-contracts.md  05-runtime-driver.md                        [P0-3]
│   │   ├── 06-registry-config.md  08-std-store-env.md  09-std-tools.md  10-std-extensions.md  11-cli.md   [P0-4]
│   │   ├── 02-kernel-rules.md  02a-kernel-reference-model.md  03-kernel-view.md  07-std-providers.md   [P0-5]
│   │   └── _generated/  transition_table.md  evolve_table.md   # “输入 × 阶段”转移表和 evolve 表（由 model/gen_tables.py 生成，命令写在 model/README.md）；另有引用图 usegraph.json（usegraph.py 按骨架生成，Phase 1 起不再更新）   [P0-5]
│   ├── 05-runbook.md           # 执行流程：跑道脚本、pi 的用法、两次提交、Bugbot               [P0-1]
│   ├── 06-topology.md          # 任务的依赖拓扑和跑道，每次合并后重算；结构见 SP5；里面的表由 plan.py write 生成   [P0-5]
│   ├── tasks/*.json            # 任务卡，按领域分，一个文件 {area, tasks}（X5、X24 的字段）     [P0-5]
│   ├── tasks/frozen.json       # 冻结清单：每条 {glob, by}，by 是建它的骨架卡（X2）            [P0-5]
│   ├── tasks/SCHEMA.md         # 任务卡字段全表，以它为准（X24）                               [P0-5]
│   └── tasks/phase3-steps.md   # Phase 3 的步骤级先后表（第 16–23 步，SP4），不是任务卡        [P0-5]
├── tools/
│   ├── plan.py                 # 校验任务卡（check）、算波次（waves）、出卡（card <id>）、生成 06-topology.md 里的生成块（write，--check 只查是不是最新的）、取下一张卡（next）、从交付的目录切出一个骨架 PR 的文件（slice）  [P0-5]
│   ├── lane.sh                 # 一条跑道跑一张卡的全流程（SP6）：包 pi、做两次提交、读 Bugbot 的评论；bash 3.2 也能跑  [P0-5]
│   ├── lane_sim/  run.sh  gh  pi  cargo   # `lane.sh` 的本机模拟：本地裸仓库加假的 `gh`、`pi`、`cargo`，走第 1、3、5、7、9 步的各条分支，不花钱、不联网   [P0-5]
│   ├── package.sh              # 打包，发布作业和 CI 的部署冒烟共用（P0-6）        [P0-6]
│   ├── check_tdd.py            # 两次提交：第一次只含测试且是红的，第二次不含测试且变绿        [P0-5]
│   ├── check_paths.py          # 文件归属：PR 只动了自己卡的文件                               [P0-5]
│   ├── check_elision.py        # 文档和代码里没有省略                                          [P0-1]
│   ├── spec_include.py         # 展开 spec 里的 include 指令；--check 查 spec 里引用冻结文件的代码和源码逐字一致（归卡文件的桩不查，X22）  [P0-1]
│   ├── usegraph.py             # 从源码扫出文件之间的引用，只作附录和提醒；输出按骨架生成，Phase 1 起不再更新   [P0-1]
│   └── check_rails.sh          # 全部 grep 类栏杆加内核依赖白名单对比；平台专有的写法只在 os.rs、os_*.rs（X26）；--gate g1 时加查 todo!()、Phase 0 那句固定提示、带“骨架”字样的 allow(dead_code) 和 unused_dependencies = "allow"（X15）  [P0-1]
├── model/                      # 参考模型（Python），只用来生成向量和转移表，不随产品发布
│   ├── README.md  kernel_model.py  explore.py                                    [P0-5]
│   ├── corpus.py               # 样本收集，给 gen_vectors.py、gen_tables.py 用   [P0-5]
│   └── gen_vectors.py  gen_tables.py  gen_golden.py   # 生成向量、转移表和 evolve 表、golden 日志   [P0-5]
├── crates/
│   ├── agent-kernel/
│   │   ├── Cargo.toml  deps.allow                                                [P0-1]
│   │   ├── AGENTS.md               # no_std 的写法                               [P0-2]
│   │   ├── src/
│   │   │   ├── lib.rs                  # P0-1 放占位                             [P0-2]
│   │   │   ├── prelude.rs              # 本包全部公共类型（含 wire.rs 的三个）和 decide 用的 Tx   [P0-2]
│   │   │   ├── ids.rs  block.rs  event.rs  input.rs  effect.rs  state.rs         [P0-2]
│   │   │   ├── status.rs               # 对外状态                                [P0-2→1]
│   │   │   ├── codec.rs                # 手写的序列化（S5）                      [P0-2]
│   │   │   ├── wire.rs                 # Command、Update、Progress（4.2，N60）    [P0-2]
│   │   │   ├── evolve.rs  view.rs  truncate.rs  wave.rs                          [P0-2→1]
│   │   │   ├── tx.rs                   # K1 的小工具                             [P0-2→1]
│   │   │   └── decide/
│   │   │       ├── mod.rs              # 真实现：分派（K1）和分派之后的规则 U       [P0-2]
│   │   │       ├── common.rs           # K3 step、K4 advance                     [P0-2→1]
│   │   │       ├── send.rs             # T1                                      [P0-2→1]
│   │   │       ├── prepared.rs         # T2、T2b                                 [P0-2→1]
│   │   │       ├── model.rs            # T3、T4                                  [P0-2→1]
│   │   │       ├── gated.rs            # T5                                      [P0-2→2]
│   │   │       ├── approval.rs         # T6                                      [P0-2→2]
│   │   │       ├── tool_done.rs        # T7                                      [P0-2→2]
│   │   │       ├── cancel.rs           # T9–T11                                  [P0-2→2]
│   │   │       ├── resume.rs           # T12、T13                                [P0-2→1]
│   │   │       ├── recover.rs          # T14                                     [P0-2→2]
│   │   │       └── custom.rs           # T15                                     [P0-2→2]
│   │   └── tests/
│   │       ├── common/mod.rs           # 向量运行器：run_decide_vectors、run_evolve_vectors、run_view_vectors、run_truncate_vectors、run_golden   [P0-5]
│   │       ├── vectors_parse.rs        # 读完全部向量和 golden 数据，读写一致                    [P0-5]
│   │       ├── codec_roundtrip.rs      # 序列化往返（S1–S6）                     [P0-2]
│   │       ├── evolve.rs [P1-K01]  status.rs [P1-K01]  decide_send.rs [P1-K02]  decide_resume.rs [P1-K02]
│   │       ├── decide_prepared.rs [P1-K03]  decide_model.rs [P1-K04]  decide_gated.rs [P1-K05]  wave.rs [P1-K05]
│   │       ├── decide_approval.rs [P1-K06]  decide_tool_done.rs [P1-K07]  decide_cancel.rs [P1-K08]
│   │       ├── decide_recover.rs [P1-K09]  decide_custom.rs [P1-K10]  view.rs [P1-K11]  truncate.rs [P1-K12]
│   │       ├── table.rs [P1-K13]  prd_cases.rs [P1-K13]  sim.rs [P1-K14]  golden_log.rs [P1-X01]
│   │       ├── golden_parent.rs [P2-X01]
│   │       └── data/
│   │           ├── vectors/  t01_send.json  t02_prepared.json  t02b_prepare_failed.json  t03_model_done.json
│   │           │             t04_model_failed.json  t05_gated.json  t06_resume_approval.json  t07_tool_done.json
│   │           │             t09_cancel_graceful.json  t10_cancel_now.json  t11_cancel_end.json  t12_resume_continue.json
│   │           │             t13_resume_budget.json  t14_recover.json  t15_custom_emit.json   # decide 向量，一条规则一个   [P0-5]
│   │           ├── vectors/  u_stale_usage.json   # U                            [P0-5]
│   │           ├── vectors/  table.json  evolve.json  view.json  truncate.json   # truncate.json 和视图向量由参考模型生成（3.9）   [P0-5]
│   │           ├── vectors/prd.json            # PRD 里内核能测的四例（PROOF-02、AUTH-07、TASK-08、9.4）   [P0-5]
│   │           ├── vectors/random.json         # M2：参考模型的随机运行里抽出的深层的步   [P0-5]
│   │           └── golden/v1/  chat_plain  tools_two_waves  approval_exec  approval_edited_reject
│   │                           stop_graceful_continue  stop_now_continue  crash_recover  budget_raise
│   │                           compaction  end  stale_usage   # 每个场景一份 <场景>.jsonl 加 <场景>.expect.json   [P0-5]
│   ├── agent-runtime/
│   │   ├── Cargo.toml                                                            [P0-1]
│   │   ├── src/
│   │   │   ├── lib.rs                  # P0-1 放占位                             [P0-3]
│   │   │   ├── traits.rs               # 6 个 trait、纯数据类型、trait 里真实的默认实现   [P0-3]
│   │   │   ├── handles.rs              # 带函数体的具体类型：出口、取消、ModelCaller、add_usage（R1）；交付时就是真实现   [P0-3]
│   │   │   ├── guard.rs                # guarded()：单独开任务跑外来代码，接住 panic、带超时（R10）；交付时就是真实现   [P0-3]
│   │   │   ├── os.rs                   # 平台相关的全部写法：主目录和全局目录、真实路径（含还不存在的路径，real_path_or_new）、路径写法、Windows 名字检查和保留设备名、Windows 上根目录的检查、找 shell、找可执行文件、目录落盘、改名重试、环境变量白名单的默认清单（X26）；交付时就是真实现   [P0-3]
│   │   │   ├── assert_send.rs          # Send + 'static 的编译期断言（R20）      [P0-3]
│   │   │   ├── effect_ctx.rs           # 执行器拿到的上下文，字段定死                 [P0-3]
│   │   │   ├── registry.rs  assemble.rs  ingest.rs  driver.rs  subscribe.rs  runtime.rs  links.rs   [P0-3→3]
│   │   │   ├── effects/  mod.rs                                                  [P0-3]
│   │   │   │             prepare.rs  model.rs  gate.rs  exec.rs                  [P0-3→3]
│   │   │   └── testkit/  mod.rs  ctx.rs  fake_provider.rs  fake_tool.rs  fake_compactor.rs  mem_store.rs  mem_env.rs  fake_clock.rs  fixture_ext.rs  diag_log.rs
│   │   │                 store_suite.rs          # 交付时就是真实现（R19）        [P0-3]
│   │   └── tests/
│   │       ├── testkit_selfcheck.rs    # 每个假件、每个出口各走一遍；MemStore 跑一遍 Store 套件   [P0-3]
│   │       ├── os_selfcheck.rs         # os.rs 的自测，三个系统上都跑   [P0-3]
│   │       ├── registry.rs [P1-R01]  subscribe.rs [P1-R03]  exec_model.rs [P1-R04]  exec_gate.rs [P1-R05]
│   │       ├── exec_tool.rs [P1-R06]  exec_prepare.rs [P1-R07]  assemble.rs [P1-R08]  driver.rs [P1-R09]
│   │       ├── runtime.rs [P1-R10]  links.rs [P1-R11]  crash_points.rs [P1-X02]  prd_safe03.rs [P1-X03]
│   │       └── parent_field.rs [P2-R01]  session_close.rs [P2-R01]
│   ├── agent-std/
│   │   ├── Cargo.toml                                                            [P0-1]
│   │   ├── models.toml                                                           [P0-4]
│   │   ├── prompts/  system.md  compact.md  tools/{read,write,edit,bash}.md      [P0-4]
│   │   │             coding.md  tools/{grep,find,ls,agent}.md                    [P2-0]
│   │   ├── profiles/  default.toml  readonly.toml                                [P0-4]
│   │   ├── src/
│   │   │   ├── lib.rs                      # register()；P0-1 放占位             [P0-4]
│   │   │   ├── registration.rs             # register() 的函数体                 [P0-4→6]
│   │   │   ├── config/  mod.rs                                                   [P0-4]
│   │   │   │            loader.rs          # config::load 的函数体                [P0-4→6]
│   │   │   │            layers.rs  models.rs  profiles.rs  mcp.rs  skills.rs  prompts.rs   [P0-4→6]
│   │   │   │            roles.rs                                                 [P2-0→11]
│   │   │   │            packs.rs           # 包（G9）                            [P2-0→12]
│   │   │   │            commands.rs        # 命令表和展开用的纯函数（P2-B）      [P2-0→12]
│   │   │   ├── provider/  mod.rs                                                 [P0-4]
│   │   │   │              sse.rs  http.rs  shape.rs  image.rs  usage.rs  retry.rs  classify.rs  openai_compat.rs  openai_stream.rs   [P0-4→5]
│   │   │   │              anthropic.rs  anthropic_stream.rs                      [P0-4→8]
│   │   │   ├── env/local.rs  local_exec.rs                                      [P0-4→5]
│   │   │   ├── env/local_files.rs          # 本地 Env 的四个文件方法：读、写（原子写）、取元数据、列目录   [P0-4→5]
│   │   │   ├── env/os_spawn.rs             # 起进程时选进程组还是作业对象（D5、X26）   [P0-4→5]
│   │   │   ├── store/jsonl.rs              # 入口：字段、构造、七行转调             [P0-4]
│   │   │   │         jsonl_line.rs  jsonl_log.rs  jsonl_blobs.rs  jsonl_lock.rs   [P0-4→4]
│   │   │   ├── tools/  read.rs  write.rs  edit.rs  bash.rs                       [P0-4→5]
│   │   │   │           grep.rs  find.rs  ls.rs                                   [P2-0→10]
│   │   │   │           agent.rs                                                  [P2-0→11]
│   │   │   ├── ext/    instructions.rs  skills.rs  permissions.rs                [P0-4→6]
│   │   │   │           mcp/  mod.rs                                              [P0-4]
│   │   │   │                 frame.rs  handshake.rs  tool.rs                     [P0-4→7]
│   │   │   │           agents.rs                                                 [P2-0→11]
│   │   │   ├── compact/  summary.rs  none.rs                                     [P0-4→8]
│   │   │   └── testkit/  mod.rs                                                  [P0-4]
│   │   │                 fake_server.rs    # 假模型服务器（D9）；交付时就是真实现   [P0-4]
│   │   └── tests/
│   │       ├── fake_server_selfcheck.rs   # 假模型服务器的自测（D9）   [P0-4]
│   │       ├── config_layers.rs [P1-S01]  config_models.rs [P1-S02]  config_profiles.rs [P1-S03]
│   │       ├── config_skills.rs [P1-S04]  config_prompts.rs [P1-S05]  config_load.rs [P1-S06]
│   │       ├── ext_permissions.rs [P1-S07]  ext_instructions.rs [P1-S08]  ext_skills.rs [P1-S09]  compact.rs [P1-S11]
│   │       ├── std_register.rs [P1-S12]  mcp_frame.rs [P1-S13]  mcp_handshake.rs [P1-S14]  mcp_tool.rs [P1-S15]
│   │       ├── provider_sse.rs [P1-S20]  provider_classify.rs [P1-S21]  provider_retry.rs [P1-S22]
│   │       ├── provider_http.rs [P1-S23]  provider_anthropic_stream.rs [P1-S24]  provider_anthropic.rs [P1-S25]
│   │       ├── provider_openai_stream.rs [P1-S26]  provider_openai_compat.rs [P1-S27]  provider_shape.rs [P1-S28]
│   │       ├── provider_live.rs [P1-S29]  provider_image.rs [P1-S30]  provider_usage.rs [P1-S31]
│   │       ├── store_line.rs [P1-S40]  store_jsonl.rs [P1-S41]  os_store_jsonl.rs [P1-S41]  store_blobs.rs [P1-S42]
│   │       ├── store_jsonl_suite.rs [P1-S42]  store_lock.rs [P1-S43]  store_kill.rs [P1-S43]
│   │       ├── env_local_path.rs [P1-S44]  os_env_local_path.rs [P1-S44]  env_local_files.rs [P1-S45]
│   │       ├── os_env_local_files.rs [P1-S45]  env_local.rs [P1-S46]  tools_read.rs [P1-S47]  tools_write.rs [P1-S48]
│   │       ├── tools_edit.rs [P1-S49]  tools_bash.rs [P1-S50]  tools_search.rs [P2-S01]  tools_grep.rs [P2-S02]
│   │       ├── tools_keyed.rs [P2-S03]  roles.rs [P2-S04]  commands.rs [P2-S05]  packs.rs [P2-S06]
│   │       ├── config_phase2.rs [P2-S07]  agents.rs [P2-S08]  agent_tool.rs [P2-S09]
│   │       └── data/sse/doc_<名字>.sse  data/sse/doc_<名字>.json   # SSE 样板和期望结果：照官方文档手写，不是真机录制   [P0-5]
│   │           data/sse/<名字>.sse  data/sse/<名字>.json       # 真机录制，加文件，不替换手写的   [P1-S29]
│   └── agent-cli/
│       ├── Cargo.toml                                                            [P0-1]
│       ├── src/  main.rs           # 入口的分派，交付时就是真的；P0-1 放只有 fn main() {} 的占位   [P0-4]
│       │         doctor.rs           # doctor 的 Phase 0 四项（第 7 节）；交付时就是真实现   [P0-4]
│       │         lib.rs              # 模块声明和 one_line（控制字符转义）；测试经它调函数；冻结   [P0-4]
│       │         run.rs              # 接线：读环境、分派、list、sessions；骨架里是 Phase 0 那句固定提示（X15）   [P0-4→9]
│       │         open.rs             # 读配置、建名字表、开或续会话              [P0-4→9]
│       │         feed.rs             # 读更新：订阅、打印、发命令再等停稳、信号；一次性和交互共用   [P0-4→9]
│       │         oneshot.rs          # 一次性流程                                [P0-4→9]
│       │         errors.rs           # 报错的原文                                [P0-4→9]
│       │         args.rs  print.rs  interactive.rs  exit.rs   # args::parse、Exit::code 交付时就是真的   [P0-4→9]
│       │         doctor_config.rs    # doctor 在 Phase 1 加的检查；骨架里返回空清单   [P0-4→9]
│       │         os_signals.rs       # 信号（C1、X26）                            [P0-4→9]
│       │         os_box.rs           # 隔离用的三个隐藏子命令（X26）               [P15-E01]
│       └── tests/
│           ├── deploy_smoke.rs     # 跑编出来的程序：--version、--help、doctor、一个不认识的参数、sessions 不 panic；只断言每个 phase 都成立的事   [P0-4]
│           ├── args.rs [P1-C01]  exit_codes.rs [P1-C02]  print.rs [P1-C03]  os_signals.rs [P1-C04]
│           ├── doctor_config.rs [P1-C05]  run_oneshot.rs [P1-C06]  os_run_signals.rs [P1-C06]
│           ├── interactive.rs [P1-C07]  os_interactive_signals.rs [P1-C07]  errors.rs [P1-C08]  open.rs [P1-C09]
│           ├── feed.rs [P1-C10]  oneshot.rs [P1-C11]  a1_finish_task.rs [P1-X04]  a2_stop_resume.rs [P1-X05]
│           ├── os_a2_stop_resume.rs [P1-X05]  a3_approval_restart.rs [P1-X06]  a4_parallel_reads_one_file.rs [P1-X07]
│           ├── a5_kill_mid_batch.rs [P1-X08]  a6_mcp_and_extension.rs [P1-X09]  a7_switch_model.rs [P1-X10]
│           ├── evals_layout.rs [P1-X11]  nightly_workflow.rs [P1-X12]  phase2_flags.rs [P2-C01]
│           ├── phase2_send.rs [P2-C03]  a8_subagents_kill.rs [P2-X02]
│           └── fixtures/mcp_echo.py   # MCP 的测试服务器（Python 3 标准库，D9）；冻结   [P0-4]
└── evals/  run.sh  basic/<任务>/{task.md, check.sh, files/}   # 20 道小题；files/ 是开始时的工作目录，可有可无；卡 P1-X11   [9]
            coding/<任务>/{task.md, check.sh, files/}          # 3 道编程题，骨架 PR 照 spec 抄进来，冻结；成绩表在第 14 步出   [P2-0]

Phase 3 加：
repo/
├── Cargo.toml                  # 工作区成员加上下面 4 个包（X2 的例外，X21）               [P3-0]
├── .github/workflows/ci.yml    # Windows 的任务加 --exclude 跳过下面 4 个包（X2 的例外，R0-5）   [P3-0]
├── docs/host.md                # 宿主接口和运维：升级、恢复、停下；本机 socket 用 socat 手动连的例子   [16]
├── crates/
│   ├── agent-host/
│   │   ├── Cargo.toml                                                            [P3-0]
│   │   ├── src/  lib.rs  main.rs                                                 [P3-0]
│   │   │         api.rs  sessions.rs  route.rs  log.rs                           [P3-0→16]
│   │   │         keys.rs       # 钥匙的接口 KeyProvider 和第 16 步的那一种来源（先读本地文件）   [P3-0→16]
│   │   │         secrets.rs    # VaultSecrets：KeyRef::Vault 从保险箱取，KeyRef::Env 照 EnvSecrets 取   [P3-0→20]
│   │   │         keys_attested.rs  # AttestedKeys：验明环境后领钥匙；P3-0 不建，第 22b 步开头的主干卡建   [22b]
│   │   │         os.rs         # socket 的权限和对端 uid、RLIMIT_CORE、PR_SET_DUMPABLE、钥匙文件的权限   [P3-0→16]
│   │   │         slots.rs  watchdog.rs  recover.rs  stop.rs                      [P3-0→17]
│   │   │         triggers/  mod.rs                                               [P3-0]
│   │   │                    timer.rs  inbound.rs                                 [P3-0→17]
│   │   │         channel.rs  notify.rs                                           [P3-0→22a]
│   │   └── tests/  api_e2e.rs  acceptance_via_host.rs  os_host.rs                [16]
│   │               always_on.rs  stop_all.rs  recover.rs                         [17]
│   │               remote_cli.rs                                                 [22a]
│   │               upgrade.rs                                                    [23]
│   ├── agent-vault/
│   │   ├── Cargo.toml                                                            [P3-0]
│   │   ├── src/  lib.rs                                                          [P3-0]
│   │   │         store.rs  apply.rs  intake.rs  audit.rs                         [P3-0→20]
│   │   │         os.rs         # mlock                                           [P3-0→20]
│   │   └── tests/  os_vault.rs                                                   [20]
│   ├── agent-personal/
│   │   ├── Cargo.toml                                                            [P3-0]
│   │   ├── agents/  memory-keeper.md                                             [18]
│   │   │            lead.md  checker.md                                          [19]
│   │   ├── prompts/  personal.md  compact-personal.md                            [18]
│   │   ├── profiles/personal.toml                                                [19]
│   │   ├── src/  lib.rs                                                          [P3-0]
│   │   │         store/db.rs           # 擦除和收回在第 18 步加                  [P3-0→16]
│   │   │         env/vm.rs                                                       [P3-0→21]
│   │   │         provider/attested.rs  # P3-0 不建，第 22c 步开头的主干卡建桩    [22c]
│   │   │         tools/  browser.rs                                              [P3-0→21]
│   │   │                 schedule.rs   # 向宿主登记定时，立刻返回（P3-3）        [P3-0→17]
│   │   │         mcp/remote.rs                                                   [P3-0→20]
│   │   │         compact/personal.rs                                             [P3-0→18]
│   │   │         ext/  memory.rs  redact.rs                                      [P3-0→18]
│   │   │               limits.rs                                                 [P3-0→17]
│   │   │         os.rs                 # 帮手进程的 socket、传文件描述符         [P3-0→21]
│   │   │         bin/agent-helper.rs   # 帮手进程：沙箱用户、浏览器用户各起一个实例   [P3-0→21]
│   │   └── tests/  os_sandbox.rs                                                 [21]
│   └── agent-control/
│       ├── Cargo.toml                                                            [P3-0]
│       └── src/  main.rs                                                         [P3-0]
│                 accounts.rs  vms.rs  wake.rs   # P3-0 不建，第 22b 步开头的主干卡建桩   [22b]
│                 （wake.rs 是控制面叫醒虚拟机，不是会话的事）
│                 push.rs                                                         [P3-0→22a]
├── crates/agent-std/src/config/defaults.rs   # 默认的工具清单、默认的扩展清单、角色换成名字（从 agent-cli/src/open.rs 挪来）；冻结   [P3-0]
├── crates/agent-cli/src/remote.rs                                                [P3-0→22a]
└── infra/  vm-image/  deploy/                                                    [22b]
            systemd/agentd.service                                                [17]
            systemd/agent-helper@.service                                         [21]

运行时目录：
~/.open-agent/        config.toml  AGENTS.md  skills/  prompts/  profiles/  agents/  commands/  packs/（Phase 2，G9）  sessions/
~/.agents/skills/     （可信层的 skill，G5）
<项目>/.open-agent/   skills/  commands/        （不可信，只能加新名字，G1）
                      agents/、prompts/、config.toml、profiles/ 只在项目被列为可信时才读（G3、5.3 第 6 条）
<项目>/.agents/skills/（不可信，G5）
全局目录和会话根目录各一处：AGENTS.override.md、AGENTS.md、CLAUDE.md 取第一个能用的；不往上找（G4）
sessions/<id>.jsonl   sessions/<id>.blobs/<sha256>   sessions/<id>.lock   （内容块按会话放，D1；锁文件建了就不删，D2）
（全局目录 = 环境变量 OPEN_AGENT_HOME，没设就是 <主目录>/.open-agent，5.3；Unix 上新建时权限 0700，G16）
```

## 18 现成标准和工具（定稿）

**协议和格式：**
- MCP：本地 stdio，只做工具；客户端自己写（D4）。
- Agent Skills（`SKILL.md`，按 agentskills.io，G5）。
- AGENTS.md（只读全局目录和会话根目录两处，不往上找，G4）。
- OpenAI 兼容的 chat completions、Anthropic messages。
- JSON Schema：工具参数的说明用它；不引校验库。

**Rust 依赖（版本钉死）：**

| 包 | 版本和特性 | 用在哪 | 不选别的的理由 |
|---|---|---|---|
| async-trait | 0.1.92 | 六个接口（R1） | 原生 `async fn` 写在 trait 里还不能做 trait 对象；手写 `Pin<Box<dyn Future>>` 啰嗦；它生态最广，默认 `Send` |
| tokio | 1.54.1，特性以 `Cargo.toml` 为准 | 运行时、子进程、定时 | 事实标准运行时；不引 tokio-util，取消用运行时自己的小类型包一个 `tokio::sync::watch`（R3） |
| serde | 1.0.230，特性以 `Cargo.toml` 为准（默认特性加 `derive`） | 全部序列化 | 事实标准；默认特性放进 no_std 的内核能编过（本机做过什么见第 15 节；X14） |
| serde_json | 1.0.157，特性以 `Cargo.toml` 为准（默认特性） | 事件、配置以外的 JSON | 默认的 Map 是 BTreeMap，顺序固定；全工作区不开 `preserve_order`（X14） |
| toml | 1.2.3 | 配置文件 | 已到 1.x |
| clap | 4.6.10，开 `derive` | 命令行参数 | 事实标准；`derive` 默认关，要显式开 |
| reqwest | 0.13.5，`default-features = false`，开 `rustls`、`stream`、`json`、`socks` | HTTP（Provider）；agent-std 里建客户端只有一个函数，每个模型条目一个客户端（STD1） | TLS 用 rustls（SEC10）；SSE 自己解析，不叠别的库（D3）；`socks` 不带新依赖，lockfile 不变（5.7） |
| process-wrap | 11.1.0，开 `tokio1`、`process-group`、`job-object`、`kill-on-drop` | 整组杀进程（Unix 进程组，Windows 作业对象）；类型按系统分，只在 `env/os_spawn.rs` 里用（X26） | 三个系统的进程树都包好了，不用自己调系统接口；它在 Unix 上“丢掉就杀”只杀直接子进程，本地 Env 自己包一层整组杀（D5）；子进程自己 `setsid` 逃出进程组是已知缺口，写进第 9 节（D5） |
| sha2 | 0.11.3 | 内容块的 hash | RustCrypto，纯 Rust |
| globset | 0.4.22，Phase 1，只给 agent-std（版本由锁文件解析出来再钉死） | 权限档 `paths` 的通配，`literal_separator(true)`（G7）；Phase 2 的 grep、find、ls 也用它 | 拒绝规则是安全边界，通配匹配用久经使用的库，不手写 |
| regex | 1.13.2，Phase 1，只给 agent-std（版本由锁文件解析出来再钉死） | `overflow_pattern`（G8） | 线性时间；和 `globset` 底下是同一批包，多一个几乎不加编译量 |
| unicode-normalization | 0.1.26，Phase 1，只给 agent-std（版本由锁文件解析出来再钉死） | G7 路径比对前的 NFC | 标准库没有 NFC |
| dunce | 1.0.5，只给 agent-runtime（已经在 lockfile 里，是别的依赖带进来的；现在给运行时包直接用） | `os.rs` 的规范路径：Windows 上能写成普通路径就不带 `\\?\` 前缀（G7） | `std::fs::canonicalize` 在 Windows 上永远返回 `\\?\` 开头的路径 |
| grep-searcher、grep-regex、grep-matcher、ignore | Phase 2 的候选，只在 ADR-0022 里记，不放进 `[workspace.dependencies]`；P2-0 取能在选定工具链上编过的版本，加并钉死 | grep、find、ls（P2-1） | ripgrep 的库，认 `.gitignore`，不依赖外部程序 |
| similar | Phase 2 的候选（看过的版本 3.2.1），只在 ADR-0022 里记，不放进 `[workspace.dependencies]`；用到才加 | 文本 diff | 用到时再引，不预先加 |
| zeroize | Phase 3 的候选，版本 P3-0 定 | 保险箱的密钥类型（P3-12） | 不用 secrecy：两年没发版（P3-I） |

**只在 CI 里用：** cargo-nextest（每个测试一个进程；doctest 另跑 `cargo test --doc`）、cargo-deny（许可证、漏洞、禁用依赖；按包的白名单另用 `cargo tree` 对 `deps.allow`，X14）。两者的版本在 `ci.yml` 里钉死：写 CI 的人给出版本，核实不了的记进 `docs/00-assumptions.md`。

**不引：**

| 不引什么 | 理由 |
|---|---|
| rmcp | Phase 1 的 MCP 客户端自己写：执行模型不熟它的新接口，且要走 `Env` 起进程（D4）。Phase 3 接远程 MCP 和 OAuth 时再引 |
| eventsource-stream | SSE 解析自己写，带单条事件大小上限（D3） |
| tokio-util | 取消用运行时自己的小类型（R3） |
| thiserror（内核里） | 内核不引 |
| 任何 JSON Schema 库 | 内置工具用 serde 解析参数，解析不过就是参数不合法；MCP 工具由服务自己校验 |
| 任何 actor 框架 | 驱动循环就是一个任务加一个信箱 |
| secrecy | 见 zeroize 一行（P3-I） |
| YAML 库 | `SKILL.md` 开头只认一个子集，手写解析（STD5） |

- 原候选里的 tracing 不在定稿里（N64）。
- 依赖和工具链的细节以骨架的文件（`Cargo.toml`、`rust-toolchain.toml`）为准，这一节和 ADR-0022 跟着改。`[workspace.dependencies]` 只留 Phase 0–1 用到的。
- TLS 库的退路（aws-lc 在某个目标上编不过时才用，编得过就不用）：换成 ring，三处一起改：reqwest 的特性换成 `rustls-no-provider`；加一个直接依赖 `rustls`（开 `ring`）；在建 HTTP 客户端的那一个函数里先装默认的加密实现（不装的话建客户端时 panic）。
- 版本号跟着 Phase 走（`0.0.x` 到 `0.3.x`，第 23 步过了是 `1.0.0`），工作区现在是 `0.0.1`；规则见第 16 节 P0-6。
- 依赖按 phase 钉：P0-1 只钉 Phase 0–1 的依赖；Phase 2 的（ripgrep 的那几个库）由 P2-0 加并钉死；Phase 3 的由 P3-0 加并钉死。Phase 3 的候选，到时候定版本：SQLite 的绑定（P3-9）、ed25519 签名（P3-14）、zeroize（P3-12）、rmcp（远程 MCP 和 OAuth）。
- 模型接入：harness 不内置、不依赖任何网关。OpenRouter、LiteLLM 代理、Bifrost 这类网关当成一个 OpenAI 兼容协议的模型条目接（只写配置）；自己要架网关时先看 Bifrost，其次 LiteLLM。跨条目的路由和故障切换不做（5.7 D8）。
- 工具链：仓库钉 1.100.1（`rust-toolchain.toml`）；`rust-version = "1.100"`：只承诺仓库钉的 1.100.1，不另承诺更老的版本，CI 也不另在更老的版本上编。理由：原来的 1.95 来由只是本机原来的 rustc 是 1.95，没有任何使用方要它；没人要的兼容承诺会一直卡住内核和运行时能用的写法，还多一个执行模型要过的作业。本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。
- 流程：GitHub Actions（不用 merge queue，乐观合并，X7）、cargo-deny、cargo-nextest、Cursor Bugbot（X13）。
- 评估过、现在不采用的 7 样工具（写进 ADR-0024 的“考虑过的做法”）：

| 工具 | 结论 | 理由 | 什么时候再看 |
|---|---|---|---|
| OpenSpec / Spec Kit | 不用 | 依赖、写入范围已在任务卡里，由 `plan.py check` 校验；再加一套是同一份信息写两遍 | 不计划 |
| Buf + oasdiff | 不用 | 仓库里没有 `.proto`、OpenAPI；契约是 Rust 类型和日志格式，已由编译器、冻结文件、golden、spec 引用检查把关 | 出现非 Rust 客户端时（Phase 3 控制面、Phase 4 各端）：从 Rust 类型导出 schema 再比 |
| Nx / just | 不用 | cargo 就是构建图；受影响的测试是 `cargo test -p <包>`；每条跑道 `CARGO_BUILD_JOBS=2`、各用各的编译目录 | 仓库里出现第二种语言时 |
| Tree-sitter 符号检查 | 不用 | 签名在冻结文件里；入口文件真调用每个构造函数，改签名编不过；`check_paths.py` 不让卡改不归它的文件 | 真出现一次“卡改了没被引用的公开签名、害了后面的卡”：加 `cargo semver-checks`，不手写 AST 脚本 |
| worktree + 无头 CLI + 写前钩子 | worktree 已用；钩子不加 | 执行器是 owner 定的 pi + DeepSeek；写入范围在开 PR 前和 CI 里各查一遍，不绑某个 CLI | 试跑发现模型大量时间花在越界修改上 |
| SQLite 状态库 + flock | 不用 | 状态只在 git：建分支 `task/<id>` 就是认领（已存在会失败），合并的 PR 标题是完成记录；乐观合并，合并后在主干上跑 CI 兜底（X7） | 不计划 |
| AOCI-CODE | 不用 | 0.1 的 rc 阶段、许可证各处写的不一致；卡里写明要读什么，红线靠门禁不靠模型的记忆；代码量小 | Phase 2 以后卡里出现 grep 不够用的“找全部调用方”需求 |

- 加密虚拟机和加密推理选哪家：还没定，见第 20 节 O8。

## 19 这一版新定的（相对 12-10 上一轮的合并清单）

N1 `decide` 拆成目录，按输入种类分文件。
N2 “被中断”并进 `Suspended` 的原因里，对外状态不变。
N3 停是“先记下停，再收尾”。（v2：没有“收尾中”这个阶段，见 N46。）
N4 停分三种：Graceful、Now、End。
N5 消息来源加 `Extension`。
N6 钩子 3 管 `Inbound` 和 `ToolResult`。
N7 工具用 `inspect` 报 `CallInfo`；并行键是其中一个字段，不是 Phase 2 的新方法。
N8 工具能报用量；上限加花费。
N9 模型失败分 7 类；上下文超了自动强制压缩一次；记 `served_by`。（v2：加 `Prepare` 成 8 类，见 N45。）
N10 工具调用的参数不是合法 JSON 时原样留在 `raw` 里，按 `Invalid` 处理。
N11 `Ref` 不带 scheme；内容块按 sha256 取名，会话之间共用。（v2：“会话之间共用”改了，见 N49。）
N12 jsonl 一批一行；内容块先写；拿写锁时截掉残尾。
N13 排队只在进程内；跨进程是 `Locked`。
N14 子进程环境变量清洗；工具只经 Env 碰文件。（v2：清洗改为白名单，见 G11。）
N15 时钟、编号、秘密来源是运行时的构造参数。
N16 权限档取最严；管权限的文件严格，管内容的宽松。
N17 装配时的贡献点明确写出；系统提示词一次装配内固定。
N18 假模型服务。
N19 路由都不进内核和运行时。
N20 设备直连宿主，双向认证 TLS 加设备签名。
N21 并发槽按会话。
N22 运行时用 `owner="runtime"` 的 Custom 记中途换模型。
N23 不变量加 I9、I10。
N24 存根进主干。
N25 不解析 bash 命令内容。
N26 子会话深度上限。
N27 可压缩的边界由内核给。（v2：细化见 N44。）
N28 钩子失败一律从严。
N29 `Custom.owner` 由运行时填。
N30 停放可以同时有多条；子会话一律“开了就停放”。（v2：撤回，见 N39。）
N31 并行键和 `request_id` 去重提前进 Phase 1 的内核，Phase 2 不动内核。（v2：保留，不属于撤回的范围，并行键和去重仍在 Phase 1 的内核里。只有“Phase 2 不动内核”半句改了：Phase 2 给 `SessionStarted` 加可选字段 `parent`，见总原则 3、N54。）
N32 `Settled` 更新。
N33（撤回）不预留字段。原来想留 `forked_from`、`prev`、`result_schema`、几处 `extra`，现在都不留：日志规则本来就允许以后加字段。
N34 跨进程钩子不做（第 8 节）。相对上一轮是缩水：A6 里“Python 扩展能拦调用”没有了；不重新编译能加的只剩工具、skills、提示词、权限档、角色、命令。
N35 截断从内核挪到运行时的内容入口。（v2：撤回，见 N48。）
N36 每次装配记一条装配记录。
N37 思考强度是模型请求里的统一档位。
N38 交互模式的批准只有 y/n，要改参数用 `--approve`。（v2：“要改参数用 `--approve`”改了，Phase 1 命令行不开改参数的口子，见 N58。）

**v2 新加（2026-12-10 评审之后，一条一行，带理由）：**

N39 撤回停放和唤醒（总原则 2）：去掉 R1-16、N30、T8、`Suspended{Wait}`、`Resumed{Signal}`、`Resume{Signal}`、`ToolDone::Park`、`Exec{Wake}`、`Attempt`、`Tool::cancel`、`--signal`、退出码 3、对外状态 `Suspended(Wait)`。理由：Phase 1 没有工具用它；评审里 2 个卡死、7 个高危都出在它和父子会话的接线上；它要解决的三件事都有更简单的做法（子 agent 同步内联、定时和后台走 `Inbound`、人工批准本来就是另一套）。以后真要加：新事件变体 + 版本号加一，旧日志照样能读。
N40 内核不藏状态；阶段从 8 个减到 6 个（去掉 `Preparing`、`Gating`、`draining`）；调用状态从 5 个减到 3 个（去掉“已放行”和停放中）；effect 回报带 epoch（总原则 1、K2）。理由：可执行模型查出 T2 不落事件就改阶段、后几波的放行只在内存里、回报没有身份，三处都让重放的状态和在跑的对不上（KM F1–F3，KR F4）。
N41 `AssistantMessage.upto`；`CallModel{upto}`；VW4 改写。理由：模型调用的边界原来不在日志里，调模型期间发来的消息在视图里排到了回答前面（KR F3，KM F5）。
N42 每一波都过闸门；没有“已放行”状态。理由：后几波的放行结论只在内存里，第二波永远不开（KM F2，KR F4）。
N43 删掉 MaxTokens 特例。理由：被截断的工具调用留在助手消息里却没有结果，破 I9，下一次调模型 400（KR F5，KM F6）；现在过闸门时是 `Invalid`，落 `ToolResult{Error}`（T3、R11）。
N44 压缩切点由内核给（`cuts`），只能切在一批收尾处或不带调用的回答处，且前面没有模型还没看过的消息。理由：原来只查 `≤ compactable_upto`，切进一批中间会留下孤儿结果，永久 400（KR F6，KM F10）；每批收尾处都能切，长任务中途才压得动。
N45 `PrepareFailed` 输入；`FailClass` 加 `Prepare`。理由：钩子 1 和压缩器出错时原来没有对应的内核输入（KR F8，KM F13）。
N46 `Cancel` 的语义：`Graceful` 不作废在途的事；`Now` 把没开始的记 `Skipped`；空闲和等批准时拒绝。没有“收尾中”。理由：`draining` 清不掉，`Continue` 永远被拒（KR F2）；各阶段停的效果原来没定义（KR F11）。
N47 预算两种、绝对值；`Ended` 没有 `Fatal`；没有 `Abort{Call}`。理由：token 预算没有入口能设，“加预算”是加上还是设成没写（OE7）；`Fatal` 没有规则会产生它（OE2）；`Abort{Call}` 没人发（KM F14）。
N48 截断函数放回内核包（撤回 N35）。理由：恢复用户 12-09 定的“截断放进内核”；N35 没写理由就推翻了它（CF13）。函数是纯的，`decide`、`evolve` 仍不读内容。
N49 内容块按会话放、不共用、不自动清理、不带标签。理由：会话之间共用时，同样的字节带不同标签会互相覆盖，按标签擦会擦到别的会话（OE4）；按会话放就没有竞争（使用方评审 C6）；Store 没有删除操作，“删会话时清内容块”指向不存在的操作（OE12）。
N50 不可信层只能加名字。理由：仓库里放一份同名条目就能盖掉可信层的（SEC F2）。
N51 `SessionStarted.root`；调用方可指定会话编号。理由：12-09 定的“项目路径记在第一条事件里”在 v1.1 丢了（CF3）；`-p` 重试会新开会话，任务做两遍，固定会话编号才能防住（KR F13，使用方评审 C9）。
N52 `Tool` 接口去掉 `attempt` 和 `cancel`；`HookCtx` 没有运行时句柄；句柄没有批准。理由：`attempt`、`cancel` 只为停放服务（总原则 2）；钩子在驱动循环里同步等，调 `send` 会互相等死（R4）；批准只由调用方给（R3）。
N53 MCP 客户端和 SSE 解析自己写；不用 rmcp、eventsource-stream。理由：执行模型不熟 rmcp 的新接口，且要走 Env 起进程（D4）；SSE 要有单条事件大小上限（D3）。
N54 子 agent 同步内联（P2-A）；定时和后台走 `Inbound`（P3-A）。理由：替代停放和唤醒（总原则 2）。Phase 1–2 没有定时（CF12）。
N55 Phase 0 改成 5 个串行小 PR；测试资产由强模型和参考模型出。理由：一个 PR 会有几千行；用户自己的要求是 PR 要小、按依赖叠起来（X1）。这是对“Phase 0 一个 PR”的改动。
N56 文档从“2 份 spec”改成“技术 PRD + ADR + spec + 任务和拓扑”。理由：owner 12-10 明确要这几样。这改了第十三问 owner 回过 OK 的“规格只要 2 份”。第 17 节里每个文档文件写了一行定义。
N57 Phase 1 不支持 Windows，只要求能编过。理由：Windows 专用的代码写进 Phase 1 却从来不测，路径统一写法一次都不会被执行，发出去就能绕过 deny 规则（OE3）。Git Bash、PowerShell 工具、Windows 路径归一推到 R2-6“按需”。
N58 保留并说明：`edited_args`（内核只带着走，运行时处理，Phase 1 命令行不开口子）；钩子 3；交互模式；`labels` 字段。理由：`signer` 去掉、`edited_args` 留着（OE8）；遮盖必须在落盘前，晚加风险更大（OE11）；交互模式成本小、手上能用（OE10）；标签的处理推后、字段保留（OE4）。

**v2 补充决定的记录（改名、撤回、去掉的，一条一行）：**

N59 3.2 里“内核做决定从不读内容”那条从 K1 改叫 K0。理由：和 3.7 的 K1–K4 重名。只是改名，内容不变。
N60 `wire.rs` 留在内核：`Command`、`Update`、`Progress`（4.2）。v1.1 的 `types.rs` 拆成按种类分的文件（标识、内容块、事件、输入、effect、状态、对外状态各一个，文件名见第 17 节内核的 `src/`）；`budget.rs` 并进 `decide/common.rs`（K3）。理由：上一稿第 17 节内核的文件清单漏了 `wire.rs`；这两处是改名，不是丢。
N61 Phase 3 去掉 `wait` 工具（原 P3-3 第 4 种、第 17 步、`agent-personal/src/tools/wait.rs`）。理由：它只为停放存在，随总原则 2 一起撤回。P3-3 的触发器回到 3 种。替代：助手要“到点再来”用 `schedule` 工具（`agent-personal/src/tools/schedule.rs`，第 17 步），向宿主登记一个定时，立刻返回；到点由宿主发 `Inbound{origin=Trigger}`（P3-3）。
N62 `--pack` 从 Phase 1 挪到 Phase 2，随包一起（G9）。理由：包整块推到 Phase 2，Phase 1 不读包。
N63 `docs/00-direction.md`、`docs/00-assumptions.md` 已恢复：列在第 17 节 `docs/` 下，标 `[P0-1]`，内容恢复 v1.1 的条目。另新加 `docs/02-architecture.md`：架构基线本身（终稿时由本文件原样拷入），也标 `[P0-1]`。理由：上一稿的文档清单漏列了这两份，不是有意去掉。
N64 原候选依赖 tracing 不在第 18 节的定稿里。理由：第 18 节的定稿清单没列它。这是缩水：v1.1 列了它，评审结论没明说去掉；要用的话在 ADR 里加。
N65 说明文件（instructions 扩展，G4）不支持 `@import`。理由：AGENTS.md 的标准里没有这种写法。这是撤回：更早的一版方案写过“`@import` 防循环”，v1.1 没提，现在明说不支持。
N66 R1-11 里“无人值守时 ask 按 deny”改成权限档里的键 `ask = "suspend" | "deny"`，默认 `suspend`；`-p` 模式遇到 `Ask` 一律停下、退出码 2；工厂用 `ask = "deny"` 的权限档；不加命令行开关（G6）。理由：原来那句和“等批准退出码 2、再用 `--approve` 批准”（A3）说的是同一个 `-p` 模式，互相矛盾（使用方评审 C8）。
N67 R0-4 和门槛 G0 改了：v1.1 的 R0-4 是“rust-pi 已写的模型调用和 4 个工具搬进 agent-std，原有测试照过”；现在默认全部按 spec 从零写，要搬的话在第 5 步做，属可选；门槛 G0 不依赖 rust-pi（X19）。理由：本机没有 rust-pi 的代码（CF15）。

**v2 第二批补充决定的记录（改了的、撤回的，一条一行）：**

N68 Phase 0 五个 PR 的切法定成四条原则（第 16 节表下）。改了：spec 不再全在 P0-1，按它 include 的文件分进 P0-1 到 P0-5；`check_elision.py`、`spec_include.py`、`usegraph.py` 从 P0-4 挪到 P0-1；`docs/06-topology.md` 从 P0-1 挪到 P0-4。理由：P0-1 的 spec 会 include 到 P0-5 才有的文件，`spec_include.py --check` 就没法从 P0-1 起跑；每个 PR 合并后主干要全绿（关掉 O11 剩下的一点）。（任务卡、读任务卡的脚本和生成的四样后来由 N115 改到 P0-5。）
N69 设备批准的签名盖设备发来的那段字节本身，宿主先验签、再解析、再核对（P3-14）。这是撤回：原来写的是签“规范 JSON”。理由：两边不需要各自重新序列化出同样的字节。
N70 闸门执行器按四步算（R11）。改了：原来写的是“`approved` 里的调用，权限规则答 `Ask` 按放行算”，现在是钩子 2 汇总是 `Ask` 就按放行算，不管是哪个扩展问的；钩子 2 出现 `Deny` 就不再往后调（原来是全部调用）；钩子不知道调用是否已批准。理由：批准回答的是这个调用的所有 `Ask`，否则一个总是答 `Ask` 的扩展会让批准永远过不去。
N71 no_std 的退出条件（第 2 节）。改了：原来的退路（CF9）是“试跑时 no_std 让一个内核文件多出 3 次以上编译往返，就改成受限 std”；现在触发是“同一类由 no_std 引起的编译错误，让便宜模型在 3 张以上的内核任务卡上各失败 2 次以上”，由架构师或 owner 定，执行模型不许自己退；退的做法也写明了。理由：写 ADR 时报的没写清。
N72 第 2 节“控制面只依赖内核的 wire 类型”改了：控制面只转发字节，不依赖内核；只需要内核收发类型的是远程客户端（远程命令行、各种前端、别的 harness 的适配层）。理由：控制面只转发字节，用不到内核的类型。
N73 接口里的出口不再是 `&dyn`：Provider 交增量的出口从 `stream` 的 `&dyn DeltaSink` 参数改成运行时自己的具体类型，按值放进 `ModelRequest`；`Env::exec` 的 `&dyn OutputSink` 改成具体类型、按值传（4.1、R1）；进度可以丢，事件不能丢。理由：写 ADR 时报的没写清（`&dyn` 出口要不要 `Send + Sync`）。
N74 总原则 4 的“13 张表”是 Phase 0–2 的数，不是上限；加表有门槛（5.2）。理由：原来“四个数不变”和 CF8 的“出现第二个再提成表”说法打架。
N75 MCP 握手的退回改窄（第 8 节 D4）。改了：原来是“出错或超时就退回 `initialize`”，现在只有对方回 `-32601` 或探测超时（3 秒）才退回；新规范自己定义的错误（例如版本不匹配）不退回，和服务起不来、握手超时一样算装配失败，会话不开始。理由：用户配了的服务器悄悄缺席，模型的行为会不一样而没人知道。
N76 给模型看的固定句子一律英文，逐字写在 spec 里（3.8）。改了：VW8 那句原来是中文“参数已由批准人改为：<json>”，现在是 `[The approver changed the arguments to: <json>]`；R11、P2-A 里原来写成中文原文的几句，现在只写意思，英文原文在 spec。理由：这些句子要逐字写进 spec、测试逐字比，原来没定用哪种语言。
N77 依赖和工具链的细节以骨架的文件为准（第 18 节）。改了：工具链从“钉 GitHub runner 当时的 stable”改成钉 1.100.1；serde、serde_json、tokio 的特性以 `Cargo.toml` 为准；`[workspace.dependencies]` 只留 Phase 0–1 用到的，Phase 2 的只在 ADR-0022 里记成候选；cargo-nextest、cargo-deny 的版本在 `ci.yml` 里钉死。理由：写 ADR 时报的没写清。

**v2 第三批补充决定的记录（改了的、撤回的、新加的，一条一行）：**

N78 擦除和收回对重放、视图、golden 的影响写明（3.11、I7、P3-9）：不加新的事件种类，也不加“内容被收回”的占位事件；视图是日志的纯函数，擦过的内容在视图里是占位话，I7 不加例外；派生内容按 P3-10 重做；擦除的审计记在宿主自己的库里，不进会话日志。理由：状态不依赖内容（I6），重放的结果和擦之前完全一样；“内容没了”的记号已经有了，就是 `Gone` 块。
N79 现成网关和故障切换说全（5.7 D8、STD1、第 18 节）：OpenRouter、LiteLLM 代理、Bifrost 这类网关算第一档，只写配置；同一条目内只对 `Transient`、`Overloaded` 重试；跨条目的路由和故障切换 harness 不做。理由：会话中途换厂商会丢思考块和缓存，自动切换等于悄悄降质量；要的话外面放网关，或者以后加一个按顺序试几个条目的 Provider，不动内核。
N80 入口文件（`lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、各包的 `Cargo.toml`）骨架阶段就是最终内容，之后冻结；要补函数体的代码放到同目录的具名文件。第 17 节入口文件的标签一律 `[P0-n]`（Phase 3 的标 `[P3-0]`），原来和别的文件挤在一个 `[P0-n→k]` 组里的 `mod.rs`、`main.rs` 拆出来单列（X2、第 17 节）。理由：原来 `mod.rs` 既冻结、又标着“第 k 步写实现”，两句话矛盾。
N81 Phase 3 各步的依赖补全（P3-H、第 16 节 Phase 3 的表）。改了：原来只写了 18、19 依赖第 11 步，22b 依赖第 13 步；现在每一步都写了：19 等 17，21 等 20，22c 等 22b，23 等 17–21 和 22a，其余等 16。理由：原来只列了 3 条，排不出 16 之后哪些步能并行。
N82 技术 PRD 里表示优先级写“必须 / 应该 / 可以”，不用 “P0/P1”（本文件开头的编号说明）。理由：和 Phase 0 的 PR 编号 P0-1 撞名。
N83 `ToolStarted.grant` 的 `by` 改成 `Rule | Approval`，`Approval` 不带 `of`；两种情况 `reason` 都取 `Gated` 里这个调用的 `Allow{reason}`；闸门执行器第 3 步把 `Ask` 当 `Allow` 时，`reason` 填原来那次 `Ask` 的理由串（3.3、T5、R11）。这是撤回：原来是 `Approval{of}`，`of` 是那条 `Suspended` 的 seq。理由：状态里的 `approved` 只有调用编号，为了把 `of` 抄进事件而往状态里再存一份，是把日志里已有的信息存两遍；是哪一次批准，从日志里的 `Resumed{Approval{of, decisions}}` 看。（取理由串的地方后来由 N110 说准：填这一次钩子汇总出的。）
N84 状态里不放出错文字（3.3、3.6、I6、R15、RT7）：新类型 `StopCause = Cancelled | Crashed | Failed{class}`，`StopWhy::Interrupted` 带它；对外状态改成 `Interrupted{cause: StopCause, of}`，`of = state.epoch`；事件里的 `InterruptCause` 不变；`Settled` 不再带出错文字，要的话用 `subscribe(of)` 取那条事件。改了：原来对外状态的 `cause` 是完整的 `InterruptCause`（带 `message`）。理由：擦除是原地换内容，状态里留着出错文字，正在跑的会话内存里的状态就会和重放出来的不一样；I6 因此不留例外。
N85 用量不丢（T2、T2b、T9、T16、新规则 U、新不变量 I14、R7、R10、R21）：`PrepareFailed` 加 `usage`；T2 先落 `Usage`，切点不合法、强制压缩却没带结果，都直接落 `Suspended{Interrupted{Failed}}`（`message` 是固定的英文），注入的消息和压缩结果丢掉；过期的回报带用量时按 U 只落一条 `Usage`。不变量从 13 条变 14 条（“13 张表”不变）。改了：原来 T2 先落 `Compacted` 再判切点，切点不合法“按 `PrepareFailed` 处理”；过期回报一律拒绝，用量跟着丢。理由：预算是安全上限，少记就会超支；子会话的预算也按父会话已花的算。
N86 系统自己写进事件的文字一律英文，逐字写在 spec（3.8、T2）：内核写的 T2 两句、运行时写的 VW8 那句。VW8 那句定在落盘前写进 `ToolDone` 的内容最前面，不管结果是什么；内核自己造的结果不加。理由：原来没定写入时机；在视图里造句子，视图就不再只借用日志。（`Unknown` 加在哪、哪些结果不加，后来由 N109 说准。）
N87 非 `Ok` 的工具结果发给模型时加一行固定的英文（4.5 第 4 步、VW6）：`Denied`、`Skipped`、`Unknown` 各一句，`Error` 不加；不落盘；协议里有 `is_error` 的，这四种状态都置真。理由：内核自己造的 `Skipped`、`Unknown` 内容是空的，模型不知道发生了什么；`Unknown` 要提醒别盲目重试；不落盘，以后改措辞不动日志。
N88 参考模型定下的其余做法写进内核规则（K3、K4、T5、T6、T7、T11、T13、T14、T16、3.6 的 evolve 表、内核自己造的结果的内容、VW4、I13、R10）：两种预算都超报 `Steps`；拒绝原因的检查顺序；“正好覆盖”的意思；都按批里的顺序处理；I13 的好状态和被截住的状态的抽样检查；被中止的模型调用也可以回 `ModelDone`。改了：VW4 原来写“参考模型和这条不一致的，改参考模型”，现在写明两种写法排出来一样、不用改实现；R10 原来只写模型回 `ModelFailed{Cancelled}`。理由：参考模型穷举时把这些原来没写清的地方各定了一种做法，照它写，spec、向量和 Rust 实现才对得上。
N89 冻结的文件里没有要补的函数体，范围从入口文件扩大到所有冻结的文件；`traits.rs` 只留 6 个 trait 和纯数据类型，带函数体的具体类型挪到新文件 `agent-runtime/src/handles.rs`；CI 从 P0-5 起查冻结文件里没有 `todo!()`、`unimplemented!()`；仓库里的文件不引用别处决定记录的编号和仓库外的目录（X2、M9、R1、第 17 节）。本文件第 19 节原来各条的来历说明和开头对它的解释一并去掉，正文只用本文件的编号。理由：冻结文件里留着 `todo!()`，补它的卡就得改冻结文件；仓库里的文件要不靠仓库外的东西也能读懂。
N90 出口的语义（R1）：`DeltaSink`、`ProgressSink` 可以丢；`OutputSink` 不丢、满了就等，公开构造函数 `OutputSink::channel(capacity) -> (OutputSink, OutputReceiver)`，bash 工具自己把片段转给 `ProgressSink`。改了：原来只写了“进度可以丢，事件不能丢”，没说进程输出。理由：MCP 走 stdio，一个字节都不能丢；界面上的进度丢几条没关系。
N91 运行时几处签名（4.1、4.2、R2、R7、R11、R21、STD6、G6、P2-A）：`AskMode` 定义在 agent-runtime，`SessionConfig.ask`、`Overrides.ask` 不记在日志里，闸门执行器第 4 步读它；`send`、`resume`、`cancel` 返回 `CallError = Rejected(Reject) | Failed(RuntimeError)`；`CompactCtx` 加 `model: ModelCaller`；`SessionMeta` 带 `id`、`started_at_ms`、`root`；运行时 `Custom` 原来没定名的那种定为 `model_switch`；`add_usage` 可以调多次，加总成一条；骨架作者定的一批形状以骨架为准。改了：R11 第 4 步原来写读权限档的 `ask` 键；`send` 等原来返回 `Reject`。理由：写骨架时报的未定点；闸门执行器在 agent-runtime 里，读不到 agent-std 的权限档；钩子 3 在 `send` 上失败、会话已停这类错不是内核拒绝，原来的返回类型装不下。
N92 配置里原来没定的键（5.5、5.3 第 6 条）：顶层 `model`、`profile`；`[trust] projects`（只读全局层，按真实路径整项相等来比）；MCP 服务写在 `config.toml` 的 `[mcp.<名字>]` 里，不另设 `mcp.json`；握手超时不设键。理由：写骨架时报的未定点；通行的 `mcpServers` 格式把密钥明文写在文件里，和“配置里只写环境变量名”的做法冲突。
N93 命令行（第 7 节）：`--max-cost` 是十进制的货币单位、精确换成百万分之一、最多 6 位小数；`--max-steps` 是整数；加 `--debug`，诊断只写 stderr，不改 stdout 和退出码；`--approve`、`--reject` 对那次停下的全部调用生效，只批原参数。理由：写骨架时报的未定点；第 11 节已经把 `--debug` 列为观测手段，第 7 节的参数表漏了它。
N94 Phase 1 的外部依赖加 `globset`、`regex`、`unicode-normalization`，只给 agent-std；不加 YAML 库，`SKILL.md` 开头手写解析一个子集；G7 的不分大小写用标准库的 `to_lowercase`，先 NFC 再转小写；`[workspace.dependencies]` 去掉 grep-searcher、grep-regex、grep-matcher、ignore、similar（第 18 节、5.6、G8、STD5、P2-0、P2-1）。改了：`globset` 原来是 Phase 2 的候选，现在 Phase 1 就用。理由：拒绝规则是安全边界，通配匹配用久经使用的库，不手写；`regex` 和 `globset` 底下是同一批包，多一个几乎不加编译量。
N95 Phase 3 的候选依赖不钉版本：`zeroize` 的 1.9.2 去掉，写“P3-0 定”（第 18 节、P3-12、O10）。理由：和别的 Phase 3 候选一致；原来一处钉了版本、一处写“到时候定版本”，两处打架。
N96 测试不用固定端口：要监听的测试一律绑 `127.0.0.1:0`，由系统分配（第 15 节、X13、spec `16-ci-and-gates.md`）。理由：8 条跑道在同一台机器上并行跑测试，固定端口会撞。
N97 评估过、现在不采用的 7 样工具（OpenSpec / Spec Kit、Buf + oasdiff、Nx / just、Tree-sitter 符号检查、写前钩子、SQLite 状态库 + flock、AOCI-CODE），记进 ADR-0024 的“考虑过的做法”，各带“什么时候再看”（第 18 节）。理由：owner 12-10 问过；每样的理由写在第 18 节的表里。

**v2 第四批补充决定的记录（改了的、更正的、新加的，一条一行）：**

N98 骨架期间“依赖还没用上”的警告（X15、门槛 G1、M9、X25）：不删依赖；根 `Cargo.toml` 的 `[workspace.lints.cargo]` 写 `unused_dependencies = "allow"`，每个 phase 的骨架 PR 加上、那个 phase 的门去掉，`check_rails.sh` 在门上查它不在了；钉死的 cargo 不认这张表就在桩文件里写一行真实的引用。理由：本机第一次完整编译是 0 个错误、16 条警告，全是 cargo 对清单报的“依赖还没用上”；`Cargo.toml` 在骨架阶段就是最终内容，Phase 1 要用的依赖必须已经列着，和 `#[allow(dead_code, reason = "骨架")]` 是同一个做法。
N99 更正 N89 的范围：内核的 `codec.rs` 和 `decide/mod.rs` 不是要补的文件，P0-2 写完整、冻结；`state.rs` 的 `owed()`、`resting()` 在骨架里写成真的（X2）。理由：`codec_roundtrip` 在 Phase 0 要绿，分派和规则 U 在骨架阶段已经写完整；上一稿照“要补的文件”清单写会和 P0-2 的写法打架。
N100 PRD 的五例里内核能测的四例（PROOF-02、AUTH-07、TASK-08、9.4）的数据定在一个文件 `vectors/prd.json`，每例至少一条，写明各例期望；SAFE-03 是运行时的测试（门槛 G1 的 PRD 5 例、第 16 节 P0-5、第 17 节）。改了：第 17 节原来的 `vectors/prd_<例>.json` 换成 `vectors/prd.json`。理由：上一稿的文件名没有对应的数据，参考模型的说明也写了没覆盖；外形和别的 decide 向量文件一样，`run_decide_vectors("prd.json")` 直接能跑。
N101 更正 N90 的名字：`OutputSink::channel` 返回 `(OutputSink, OutputReceiver)`；`OutputStream`（`Stdout | Stderr`）保留，只表示是哪一路输出（R1）。理由：骨架里早就有 `OutputStream` 这个枚举，接收端再叫这个名字会撞。
N102 仓库文件里能引用哪些编号说准（X2）：只能引用本文件开头编号表里有的编号和本文件的节号；不在编号表里的别处编号一律换成本文件的节号或对应编号，查不到就删掉那个引用。理由：上一稿只说了“不引用别处的编号”，没说能引用什么；骨架注释里还留着几处别处的节内编号。（范围后来由 N113 说准。）
N103 出口类型、测试假件、Store 套件、假模型服务器在交付的骨架里就是真实现、冻结、不归卡：`handles.rs`、`agent-runtime/src/testkit/` 全部（含新文件 `ctx.rs`、`store_suite.rs`）、`agent-std/src/testkit/fake_server.rs`，各配一份自测（X2、R19、D9、SP3、SP4、第 16 节 P0-3 到 P0-5、第 17 节）。改了：上一稿 `handles.rs` 标 `[P0-3→3]`、`store_suite.rs` 标 `[P0-5]`、`fake_server.rs` 标 `[P0-4→5]`，由 Phase 0 的 PR 当场补函数体；现在 Phase 0 的 PR 不新写带逻辑的代码，要补的只剩配置和说明类文件。这些真实现本机只编译过，没有运行过。理由：骨架卡没有两段式提交，被依赖最多的代码会在没有测试的情况下写出来；`handles.rs` 要是归卡，运行时、std、cli 几乎每张卡的测试都得等它，这层依赖又全靠写卡的人记得写。守住“测试经 testkit 造出来的东西不会走到 `todo!()`”，`needs_real` 就永远不用写 testkit 和 `handles.rs`。（“要补的只剩配置和说明类文件”后来由 N115 改成没有要补的文件。）
N104 模拟测试的数据和 SSE 样板（M2、M3、第 16 节 P0-5 和第 5 步、第 17 节、SP1、SP3）：P0-5 给的是数据 `vectors/random.json`（参考模型从随机运行里抽出的深层的步，至少 200 条），`tests/sim.rs`（第 2 步，`strong`）自带固定种子的生成器；SSE 样板是数据文件 `crates/agent-std/tests/data/sse/doc_<名字>.sse` 和 `.json`，照官方文档手写，标明不是真机录制，真机录制在第 5 步加文件。改了：原来写“生成器由 P0-5 给”“SSE 录音”。理由：数据由参考模型给，执行模型改不了、也削弱不了，不用另写一份没运行过的 Rust 生成器；两者互补；真机录制要花钱，要 owner 批准。
N105 这一轮在本机做过的编译检查的三种跑法（第 15 节；对 X8 的一次例外，经 owner 同意，X8 本身不变）：`check`（整个工作区、全部目标，`testkit` 跟着测试依赖打开）、`bin`（只查 agent-cli 的可执行文件这条链，`testkit` 关着）、`OVERLAY_DIR`（盖上试做的代码再查）；骨架定稿的标准是 `check` 和 `bin` 都 0 个错误、0 条警告。理由：只查全部目标时，测试依赖会把 `testkit` 特性带上，抓不到“只因为测试把特性带上了才编得过”的代码。
N106 骨架对齐时收下的偏离（R1、4.4、R16、R19、RT1、STD1、3.8、第 7 节、第 18 节、第 17 节）：`Env` 四个默认方法的函数体放在 `env_default.rs`（归卡）；`OutputSink::output` 是 `async`、参数 `Vec<u8>`；`assemble()` 多一个参数 `ext_config`，testkit 的 `compact_ctx` 多一个 `model`；构造运行时另有一样可选的诊断出口 `Diagnostics`，`--debug` 给它一个写 stderr 的实现；重试时运行时写诊断、发一条固定英文的 `Progress::Warning`；命令行提示词只有短参数 `-p`；工具链写明 `rust-version = "1.95"` 管到哪；新文件 `env_default.rs`、`ctx.rs`、`config/loader.rs`、`registration.rs`、`run.rs` 进第 17 节，除 `ctx.rs` 外都归卡。理由：骨架作者完整编译（`check` 0 个错误、0 条警告）时报上来的；诊断出口和时钟、编号生成器、秘密来源同类，不进名字表，“6 个接口”不变；重试的提示让各种前端不开 `--debug` 也看得到“在重试”，不像卡死；`OutputSink` 有背压就得等，不能跨等待借用。
N107 全文说“本机做过什么”的那句统一换掉，四处逐字相同：第 15 节、SP4 的 Phase 0 一行、第 21 节 no_std 一行原来就有这句；第 18 节工具链那条原来只写“见第 15 节”，现在也写全句。另把 SP5 第 6 条“没验证的东西”跟着改。改了：原来写的是本机用 1.95、std 和 cli 去掉了没缓存的依赖，完整依赖第一次编译在 P0-1 的 CI 上；现在本机已用钉死的 1.100.1 和完整依赖、锁文件把整个工作区的全部目标编过（0 个错误、0 条警告），内核和运行时另在 1.95 上编过。理由：本机后来做了完整编译，原来那句已经不对；测试一次都没跑过，这一点不变。
N108 VW4 的写法：“排在 seq 为 `end(A)` 的那一项之后”改成“排在 A 整块的后面”，附例子（3.8）。实现不用改。理由：结果按调用顺序排（VW3），不按 seq；照原来的字面读，结果乱序回来、区间里又有 `Inbound` 时会把 A 的结果拆开，违反 VW3 和 I9。参考模型的自查对 3000 次随机运行里的 37320 个（日志，upto）：字面读法有 367 处和模型不同，按“整块之后”读 0 处不同。
N109 VW8 那一句对 `Unknown` 怎么加、哪些结果不加（3.8）：`Unknown{note}` 没有内容字段，加在 `note` 最前面；内核自己造的结果不加，并把这个缺口写明。改了：原来只写“不管结果是什么”，没说 `Unknown` 加在哪。没有改成由内核统一写：那要把参数放进状态。理由：参考模型发现原来的写法在 `Unknown` 上做不到。
N110 闸门第 3 步的 `reason` 填这一次钩子汇总出的 `Ask` 理由串（R11）。改了：原来写“原来那次 `Ask` 的理由串”，没说从哪里取。理由：钩子 2 能重复调用、结果一样，不用去日志里找。
N111 I13 改写：停稳分好状态和被叫停的状态两类，被叫停的再给一个 `Resume{Continue}` 能到好状态（3.10）。改了：原来写“没有 Cancel、没有崩溃时都能走到好状态”，没说被叫停之后的状态算什么。理由：抽样检查里约四分之一的状态是被叫停的，它们不靠调用方的输入走不到好状态，这是设计本意，不是卡死。
N112 仓库按私有处理：`LICENSE` 等公开时再加，不属于 P0-1；四个包的清单写 `publish = false`（第 16、17 节）。改了：原来 P0-1 的清单和目录里有 `LICENSE`。理由：用哪种许可证、公不公开是 owner 的决定，现在没定；不发布的包先标明，免得误发。
N113 N102 的范围说准：给执行模型看的文件（spec、任务卡、`AGENTS.md`、runbook、脚本、源码注释）只引用编号表里的编号和节号；给人看的设计文档（本文件、PRD、ADR）另外可以引用评审编号和 Anchor 产品 PRD 的问题编号，编号表加了两行说明它们指向的记录不在仓库里。改了：N65 里的草稿文件名删掉；两处只写了“C 几”的使用方评审编号写全，免得和命令行约定 C1–C6 混。理由：评审编号是“这条为什么改”的证据指针，删掉会丢来历；执行模型不读这三份文档。
N114 I10 加严：停下之后四种干活的 effect（`Prepare`、`CallModel`、`Gate`、`Exec`）都不许再发，`Abort` 不算（3.10）。改了：原来只管 `Exec` 和 `CallModel`。规则没有改，只是把不变量写全。理由：停下之后再发 `Prepare` 可能触发压缩（一次要花钱的模型调用），再发 `Gate` 会重跑钩子，“停了就是停了”应该对四种都成立；参考模型里“暂停时多发一个 `Gate`”这种错原来只有向量能抓，穷举和随机模拟抓不到。依据：参考模型按加严后的写法重跑完整穷举和随机运行，0 处违规，那个变异现在在穷举里被 I10 抓到。
N115 Phase 0 的切法两处改动（第 16 节 P0 表和表下原则、X2、X21、SP4、第 17 节）。一、任务卡、冻结清单、读任务卡的脚本（`plan.py`、`check_paths.py`、`check_tdd.py`、`lane.sh`）和 `plan.py write` 生成的四样从 P0-4 改到 P0-5，对应的四项检查从 P0-5 起跑。理由：任务卡引用的向量数据、生成文件里的文件总数都要等 P0-5 的文件到齐，放在 P0-4，`plan.py write --check` 在那个 PR 上必然报过期，这是把切法原则第 2 条用对。二、五个 PR 用新的子命令 `plan.py slice` 从交付的目录里切，不手工拷；Phase 0 的卡没有要补的文件（上一稿还留着配置和说明类文件）。理由：文件这一轮全部写好了，照几十条 glob 手工拷是没有必要的出错机会。`plan.py check` 同时补了一个盲区：点开头目录（`.github/`、`.cursor/`）下的文件也必须恰好被一张骨架卡的 `creates` 盖住。
N116 clippy 报的“类型形状”类问题怎么处理，和两处长期保留的 lint 例外（X15、M9）：冻结的公开类型不为过 lint 改形状，带理由地 `allow`；真毛病改代码；`result_large_err` 在工作区的 lint 表里整体放行；`16-ci-and-gates.md` 列例外表。理由：本机第一次跑 clippy，内核 1 条、运行时 3 条：`Update` 里事件这一项比别的大，装箱只会让每条事件多一次分配；`ModelError` 至少 160 字节，凡是直接返回 `Result<_, ModelError>` 的函数都会报，执行模型写模型接入时会一再撞上；测试假件里手写 SHA-256 的两处写法是真建议，已改代码。
N117 测试目标和 `testkit` 特性的规矩；`Table` 的三个只读方法在骨架里就是真的；`handles.rs` 的清单补上 `DeltaReceiver`、`ProgressReceiver`、`RuntimeHandle`（R1、R19、第 16 节 P0-3、P0-4）。理由：冻结的自测不该让一条不带 feature 的 `cargo test -p <包>` 编不过；整文件 `cfg` 会让忘带 feature 的命令跑 0 个测试还显示通过；testkit 的 `model_caller` 给出空的模型表，只读方法是真的，R19 的性质就没有例外；三个类型是把出口和句柄写成真实现时加的或挪过来的，对外路径不变。
N118 运行时真实现的独立审读之后改的（4.1、R7、R10、R13、R19、G12、第 17 节）：钩子 2、3、4 改成返回 `Result`（`before_tool -> Result<Verdict, ExtError>`、`before_persist -> Result<Vec<Block>, ExtError>`、`on_event -> Result<(), ExtError>`）；“出错”写明是返回 `Err`、panic、超时三种；运行时调用外来代码的每一处都要接住 panic，各自算成什么写进 R10，构建配置不许设 `panic = "abort"`；调用 `append` 前必须拿着 `WriterLock`；会话编号收窄成 `[a-z0-9][a-z0-9_-]{0,63}`；运行时加一个共用的小函数 `guarded()`（`guard.rs`，交付时就是真实现）；testkit 加假工具 `fake_tool.rs`，内存 Store 能照计划出错，假 Env 能挂到取消、能模拟符号链接，带脚本的假件都有 `remaining()`；Store 套件要在多线程运行时里跑。改了：钩子 2、3、4 原来不返回 `Result`，出错只能靠 panic；会话编号原来允许大写字母和以 `-`、`_` 开头。理由：有意的失败（规则读不了、遮盖做不了）要有一条不靠 panic 的路，接口冻结以后就改不了了；会话文件按编号命名，macOS、Windows 默认不分大小写，只差大小写的两个编号会悄悄共用一份日志，`-` 开头的名字会被命令行工具当成开关；四个执行器、装配、钩子 4 都要“接住 panic、带超时”，放一个现成的函数，各卡就不会写出几种不同的消息，也不会多出先后关系；驱动、闸门、执行器、分波的测试都要用到工具，各卡手写既重复又容易把 `CallInfo` 用错；运行时接住 panic 以后，假件“脚本用完就 panic”的保护会失效，所以要有 `remaining()`。
N119 三个系统都正式支持，Phase 0 写完就能用一条命令装上（第 0 节、R0-1、R0-3、新 R0-5、R2-6、3.1、R14、5.3、G7、STD1–STD3、D1、D2、D5、D11、D12、G11、G12、新 G16、第 7 节、C1、第 9 节、P2-5、第 14 节 G0–G2、M1、M5、M10、第 16 节 P0 表和新的 P0-6、第 13 步、X2、X15、X21、X25、新 X26、SP1、SP4、SP6、第 17、18 节、O14、第 21 节）。定了什么：新需求 R0-5，Phase 0 的 PR 全部合并后，macOS（arm64、x64）、Linux（x64、arm64）、Windows（x64）上各用一条命令装上，`--version`、`--help`、`doctor` 能跑，之后每个 phase 经同一条路发出去；Phase 3 的服务端包（`agent-host`、`agent-vault`、`agent-control`）只承诺 Linux，P3-0 按当时的情况确认。命令改名 `openagent`（包名 `agent-*`、`~/.open-agent`、`OPEN_AGENT_*`、Phase 2 的 `agent` 工具不改）。Phase 0 的程序：`--version`、`--help`、`doctor`、参数解析、退出码、入口分派是真的，其余命令打印一行固定英文、退出码 1；G1 查这句话已经不在。Phase 0 从 5 个 PR 变 6 个，第 6 个是发布和安装（`release.yml`、两个安装脚本、`package.sh`、部署冒烟），都是普通发布，tag 带 `-` 的才是预发布；版本号跟着 Phase 走，工作区从 `0.1.0` 改成 `0.0.1`。CI 每个 PR 三个系统都跑全套测试，另跑部署冒烟；发布构建只在 tag、手动、每周定时跑；macOS 那一路要不要只在合并队列里跑是 owner 的决定。（后来 owner 定了不设这个开关，每遍三个系统都跑，见 O14、N126。）平台专有的写法只在 `os.rs`、`os_*.rs`（X26），尽量写成每个系统都编译的纯函数。因为 Windows 而改的：写锁换成锁文件；目录落盘只在 Unix；Windows 上改名按错误码 5、32、33 重试；`bash` 工具三个系统都跑 bash，Windows 上按固定顺序找 Git 的 bash、一律用绝对路径起，找不到本地 Env 起不来；`ExecSpec` 改成 `command: ExecCommand`（`Program` 和 `Shell`），“记住当前目录”做在本地 Env 里、只对 `Shell`；进程树整组杀、只等领头的进程；环境变量白名单按系统分、两个系统都加代理变量；Windows 路径收三种写法、规范路径用 `dunce`、路径每一段查名字；会话编号不许是保留设备名，清单整个仓库只有一份；G16 新建目录在 Unix 上是 0700。改了（先写原来的说法）：D11 和 N57 原来是“Phase 1 不支持 Windows，只要求三个系统都能 `cargo check`；Git Bash、PowerShell 工具、Windows 路径归一推到 R2-6‘按需’”，现在三个系统从 Phase 0 起正式支持，PowerShell 工具不做。R2-6、P2-5、P2-C、O14 原来是发布包在 Phase 2、Windows x64 标“预览”、冒烟只测 `--version` 和一次不带工具的对话，现在发布和安装是 Phase 0 的事，Phase 2 只加 `--agent`、`--request-id`，第 13 步成了空号。N55 和 X21 原来是 Phase 0 五个 PR，现在六个。M10 原来是三个系统只编译（M1、M5 的 macOS 部分每晚跑），现在每个 PR 全套测试。G0 原来是 Windows 和 macOS 上只 `cargo check`，G1 的验收只在 macOS、Linux，G2 带 Windows 预览的冒烟，现在见第 14 节。G7 原来是“Windows 专有的归一（8.3 短名、结尾的点、ADS）推到支持 Windows 的时候”。D2 原来是“`try_lock` 上在日志本身，不用锁文件”。G11 原来只有一份清单 `PATH HOME LANG LC_* TERM TMPDIR USER SHELL`。C1 原来只写了 SIGINT、SIGTERM。G12 原来只管格式。第 21 节砍掉的“Windows 代码”恢复。草稿里两处没有采用：规范路径“必须是盘符或 UNC 路径”（`std::fs::canonicalize` 在 Windows 上永远返回 `\\?\` 开头的路径，照字面会把所有结果拒掉）；TLS 库的退路“只改根 `Cargo.toml` 一处”（要三处一起改，第 18 节）。理由：owner 12-10 要求三个系统都正式支持、Phase 0 写完就能用一条命令装上；查下来原来没做到：Phase 0 的程序一运行就 panic，发布包排在 Phase 2，哪个 phase 都没有安装命令，Windows 在 Phase 1 不支持。N57 当时的理由是“Windows 的代码写了却从来不测，等于留洞”；现在 Windows 从 Phase 0 起每个 PR 跑全套测试，平台专有的代码只在四个文件里，这个理由不再成立。锁文件：Windows 的文件锁是强制的，锁住日志别的句柄连读都读不了。命令改名：owner 机器上 `agent` 已经是别家工具的命令，照原名装会把它盖掉。平台事实按本机的 crate 源码、Rust 1.100.1 的标准库源码和官方文档核过；核过的和没核过的列在第 16 节 P0-6。（“Phase 2 只加 `--agent`、`--request-id`”漏了 `--pack`（G9），后来由 N139 说准。）
N120 第一波 spec 报上来的冲突和缺口、模型接入的 HTTP 客户端、假模型服务器的审读、运行时的四件事（3.9、4.1 的 R1、R3、R7、R13、R14、R15、R19、R21、RT7、RT9、RT11、4.3、4.5、5.3、5.5、5.7、STD1、STD4、STD5、STD7、D1、D4、第 8、9 节、P2-4、P2-A、第 12 节“接口不变”那句、M3、第 16 节、第 17、18 节）。定了什么：二进制内容的路，`BlobReader` 改名 `Blobs`，加 `put`；图片和别的二进制由产生它的一方先存成内容块，`ingest` 只存被截断的输出的完整版；两个内容块上限都由 Store 把关，单块超限报 `BlobTooLarge`（`ingest` 记 `Gone{NotKept}`），总量超限照旧报错（工具结果记 `Error`，或这次 `send` 失败）；安全一节如实写了二进制在钩子 3 之前已经落盘。闸门里把路径换成 `Env::resolve` 之后的规范路径，R14 的比对和 Phase 2 的 `Keyed` 都用它。指令文件只读全局目录和会话根目录两处，加 `Config.instructions`、`Config.warnings`；`check_tools`；顶层 `compactor` 键；`CompactError.usage` 进 `PrepareFailed.usage`；不可信的项目层盖不掉全局的 skill。截断并进参考模型，`truncate.json`（54 条）和 VW6–VW8 的 10 条向量由它生成，运行器加 `run_truncate_vectors`；`max_lines = 1` 时没有头部、`\r` 当普通字节。内核测试去掉 `decide_common.rs`、加 `status.rs`；`ext/mcp.rs` 拆成四个文件；目录加 Phase 2 的 `tools/agent.rs`、`config/packs.rs`。模型接入：认标准的代理环境变量，回环地址不走代理，建客户端只有一个函数、每个模型条目一个客户端，开 `socks`；没有系统根证书时报一句固定英文；三个超时能按模型条目配；`retry-after` 传到重试逻辑；密钥回显测试两种协议各用自己的头。图片发不出去时换成一行占位文字。假模型服务器：自己的线程和运行时、同步的 `start`、`stop`，回显检查，`remaining()`，带 `#[must_use]` 的汇总，`FakeEnd` 枚举，按字节给块，测试以 `stop().assert_script_exactly_used()` 结尾、不许只靠 `Drop`。运行时的四件事：一批事件先发订阅方、再逐条等钩子 4、最后才起 effect；钩子 4 处理 `hook_failed` 时再出错不再记新的；每处理完一个被接受的输入、停稳了就发 `Settled`（重复的 `request_id` 之后也发），`start`、`open` 返回前第一步已经处理完；再 `open` 打开着的会话一律 `Locked`；驱动循环只在落盘失败时退出，按固定顺序收尾，之后 `status()` 照旧、三个命令返回 `Stopped`；Phase 2 加 `close`（不算在七个调用里），子会话在每次 `agent` 调用结束时关掉。Phase 2“接口不变”改成“只加可选的字段、枚举值和 `close`，已有的不改”。`doctor` 的 shell 检查 10 秒；Windows 上带扩展名的程序名先按原样找。改了（先写原来的说法）：N75 和 D4 原来是“只有对方回 `-32601` 或探测超时才退回 `initialize`”，现在照官方规范的兼容性条款，对方回的不是新规范定义的错误（不论哪个码）或探测超时就退回，本意不变；这一条已对着官方 2026-07-28 版的原文核过。RT9 原来是“Phase 1 存成内容块的只有三样”，都由 `ingest` 存。D1 原来没说上限由谁把关、单块超限是什么错误。STD5 原来“按 Codex 的算法，从仓库根到当前目录每层一份”。STD5 的 skills 原来只写“项目里和可信层重名的被忽略”。第 12 节原来是“内核和运行时的接口不变”。RT7 原来只写“停稳了才发”，没说重复的 `request_id` 之后发不发。RT11 和 N13 原来只写“跨进程是 `Locked`”，本进程里再 `open` 没定。R13 原来写“订阅者收到错误”，没说收尾的顺序。STD1 原来 reqwest 只开 `rustls`、`stream`、`json`；草稿里“`socks` 现在不开”没有采用。G11 的测试原来只回显 `Authorization`。4.5 第 5 步原来是“按模型能力丢图片”。3.9 原来没说截断的测试期望从哪来。D9 原来没写假服务器的这些规矩。理由：二进制原来的接口里没有路；“先存内容、再按 hash 引用”是通行做法，没选“工具交草稿、由 `ingest` 统一存”，那要给 `Tool`、`send`、钩子 3 都换一套带字节的内容类型，冻结接口和测试替身都得重做。用字面路径，同一个文件会算成两个键。代理：本机网关和假模型服务器都在回环地址上，设了代理的机器上这些请求不该送去代理；不开 `socks`，设了 `ALL_PROXY=socks5` 代理的机器上请求直接失败。一张发不出去的图片会让这个会话以后每一次模型调用都失败。假服务器跑在调用方的运行时里，测试线程一阻塞就挂住；回显可能悄悄什么都没测；冻结以后再加字段会弄坏写好的测试。钩子 4 的先后：4.3 让扩展“看日志里有没有自己注入过的消息”，没有这个保证这句话不成立。`Settled`：工厂用同一个 `request_id` 重试时要能等到一条 `Settled`。`close`：长时间运行的父会话会攒下一堆子会话和它们的 MCP 进程。截断和 VW6–VW8 原来是全仓库唯一没有机器来源的测试期望。
N121 改写基线时查到的矛盾、平台代码和命令行的审读、安装和发布文件的审读、Phase 2–3 文档补改时报上来的问题（R0-5、4.1 的 R14、R19、4.3 的 R10、R11、RT11、5.6 的 G7、STD2、STD3 的 G12、STD7 的 D9、第 7 节、第 8 节的 D4、第 9 节的 R14、G7、G16、P2-4、P2-A、P3-3、第 14 节、第 16 节 P0 表、P0-6、第 7 步、P3-0、X2、X15、第 17、18 节）。定了什么：`doctor` 的退出码只回答“装得对不对”，不回答“配没配好”：内置条目的密钥变量一个都没设只报 `warn`，退出码仍是 0；`fail` 只留给装坏了的情况（全局目录或会话目录不能用、找不到 shell、配置文件读不了或不合法、`tls` 建不出客户端、配置了的 MCP 服务起不来）。`doctor` 的输出顺序固定，Phase 0 的四项 `version`、`home`、`sessions`、`shell` 永远排最前，JSON 的 `checks` 同序；锁的检查另开第二个句柄，要求它拿不到锁，它也拿到了锁报 `warn`（先定的是 `fail`，后来改的：同一个进程里分不出锁完全不起作用还是按进程算，网络文件系统上的家目录会被误报成装坏了）；Unix 上目录已经存在、别的用户能进的报 `warn`；shell 检查读输出放在另一个线程、和等待共用 10 秒，子进程的环境变量用 G11 的白名单；说明文字里的控制字符转义。冻结的测试文件只许断言每个 phase 都成立的事，会随 phase 变的断言放进归卡的文件（X2）；`deploy_smoke.rs` 照这条只断言退出码 0、前四项都是 `ok`、没有 `fail`。版本和 tag：Cargo 里的版本只在为了发版的 PR 里改；G0 发的就是现在的 `0.0.1`，过 G1 的 PR 改成 `0.1.0`，过 G2 的 PR 改成 `0.2.0`，第 23 步过了改成 `1.0.0`；一个 phase 中途要发修补版，由发版的那个 PR（主干卡）加补丁号，Phase 3 中途的版本用 `0.3.x`；过门时打的 tag 就是发布用的 tag（`v` 加工作区版本，第 23 步过了打 `v1.0.0`，这就是“冻结 v1.0”）。门槛的两条搜索只搜 `crates/` 下的 `.rs` 文件，G1、G2、G3 都这样，文档可以引用 `todo!()` 和 Phase 0 那句固定提示。`mcp_echo.py` 三个系统都跑：测试按顺序试 `python3`、`python`，用第一个确实是 Python 3 的，都不行就失败、不跳过；脚本用二进制方式读写、行尾只写 `\n`、每条写完就 flush。MCP 客户端 `ext/mcp/` 是四个文件、三张卡：`mod.rs` 是入口文件，冻结，在骨架里写完、只转调；`frame.rs` 在前，`handshake.rs` 和 `tool.rs` 排在它后面、可以并行。Phase 3 的四个包（`agent-host`、`agent-vault`、`agent-control`、`agent-personal`）在 Windows 上全部排除（排除清单按依赖关系闭合），`agent-cli` 不许依赖其中任何一个，P3-0 用 `cargo tree` 核对并定最终清单；R0-5 里“Phase 3 跑在用户自己机器上的那部分”就是 `openagent` 本身；X2 的例外加一样：各 phase 的骨架卡可以改 `ci.yml`，只许加这个 phase 要的任务和参数。闸门第 1 步多一件事：`inspect` 成功后，对 `CallInfo.paths` 的每一项按顺序调 `Env::resolve`，有一项报错这个调用就是 `Invalid`（文字是这种 `EnvError` 的固定英文原文），都成功就把路径换成规范路径的文字（不是合法 UTF-8 的也算 `Invalid`）；钩子 2、内核、批准时给人看的都是规范路径；参数被改过重新 `inspect` 之后再做一遍。符号链接可以走，只看解析后的真实路径在不在允许的根里；工具执行时自己再 `resolve` 一次；批准和执行之间路上的目录被换成链接、落到根里的另一处，Phase 1–2 不防（已知限制）。测试替身的别名两种用法：指到根外面 → `Invalid`，指到根里面 → 放行。路径都解析成功以后，`Keyed{key}` 的 `key` 和某一个 `paths[i].path` 逐字节相同时，闸门把 `key` 换成那个路径的规范路径文字再转成小写，对不上的原样不动；Phase 1 的闸门就做。驱动循环退出有两种情况：落盘失败（R13）；驱动任务自己 panic（Store panic 就是这种）；两种走同一套收尾、同一个顺序，`Stopped{message}` 带原因；循环体跑在 `guarded(call, None)` 里，外面一层等它返回再收尾。`Env::resolve` 的完整顺序：`os::user_path` → `os::path_problem` → 相对路径接到会话根目录后面 → `os::real_path_or_new` → `os::real_path_problem` → 和会话根目录、只读根按路径段比；还不存在的路径由 `os::real_path_or_new` 取最深的已存在的那一段的真实路径、再接上后面各段，其中出现 `..` 或那一段是悬空的符号链接都是错；这个函数放在冻结的 `os.rs` 里，由强模型写、带测试。Windows 上用户和模型给的路径只收三种写法（相对路径、盘符加分隔符、Git Bash 写法），两个分隔符开头的、盘符后面不跟分隔符的、一个分隔符开头的一律拒绝，各有一句固定的英文；会话的根目录和只读根必须在本机盘符下、真实路径能写成不带 `\\?\` 前缀的样子，否则本地 Env 起不来（`os::root_problem`）；`dunce` 保留前缀的情况补全（超长、UNC、名字不合法、不是合法 UTF-8）。找 shell 和找程序：结果一律是绝对路径，`PATH` 里的空段、`.`、相对目录都跳过；配置的 `shell` 写名字的，Windows 上照样跳过 WSL 启动器所在的目录，写成带分隔符的必须是绝对路径；`os::find_program` 收到带分隔符的相对名字返回 `None`，本地 Env 先把它接到会话根目录后面再查；比较 WSL 目录前先整理分隔符和 `.` 段。保留设备名加 `CONIN$`、`CONOUT$`。子命令前面写了只对对话有意义的开关是用法错（退出码 1）。发布和安装：x64 的 macOS 包在 `macos-15-intel` 上原生构建并执行，发布用的机器是 5 种（`ubuntu-24.04`、`ubuntu-24.04-arm`、`macos-15`、`macos-15-intel`、`windows-2025`）；三个 action 钉到完整的提交 SHA；发布工作流把上传的两个安装脚本里的占位地址换成本仓库的地址，换完还有占位符就失败，脚本自己见到占位符又没另给地址或本地目录时一行报错退出；安装脚本从发布页取，不从源码树取；`install.ps1` 的校验和解包用 .NET 自带的类；Windows 的一条命令改成 `powershell -ExecutionPolicy Bypass -c "irm <地址>/install.ps1 | iex"`；发布工作流和 PR 的部署冒烟各加一步：在 Restricted 策略下、照用户的方式跑安装脚本；Windows 10 on ARM 上安装脚本提前一行报错；`.gitattributes` 里测试数据目录不转行尾，`.bat`、`.cmd` 用 CRLF；`OPEN_AGENT_TARGET` 只剩 PR 冒烟一处用途。子会话的关闭：`agent` 工具保证这次调用不管怎么结束子会话都会被关掉（正常结束停稳后关；收到取消信号先发 `Cancel{Now}`、停稳再关；工具自己的 future 被丢掉时由丢弃时执行的守卫另起一个任务去 `close`）；Phase 3 宿主把后台子会话的结果作为 `Inbound` 交给父会话之后关掉它，别的情况由空闲卸载兜底；`close` 的细节：`Session::close(&self)`（异步，没有返回值）、`RuntimeHandle::close(&self, id) -> Result<(), RuntimeError>`（没打开是 `NotOpen{id}`），收尾全部做完才返回，再关一次什么都不做，关掉以后 `send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`、`message` 是固定的 `session closed`，`subscribe` 的第一项是 `Err(Stopped{同一句})`。改了（先写原来的说法）：第 7 节原来是“哪个内置条目的密钥变量没设报 `warn`，全都没设报 `fail` 并打印要设的变量名”，现在一个都没设也只报 `warn`。第 14 节和 P0-6 原来是“每过一道 Phase 的门，由过门的那个 PR 把版本改成下一段的 `.0`”，没说 tag 打在改版本之前还是之后；G1 原来是“打 `v0.1-kernel`”。G1、X15 和第 7 节原来是“全仓库没有 `todo!()`、搜不到 Phase 0 那句固定提示”（“G1 查仓库里搜不到这句话”）。D9 和第 8 节原来是 `mcp_echo.py` “只在 Linux 和 macOS 上跑”。R0-5、P3-0 和 N119 原来是“Phase 3 的服务端包（`agent-host`、`agent-vault`、`agent-control`）只承诺 Linux”，Windows 上只跳过这三个。4.1 和第 9 节的 R14 原来是“运行时如果规范路径和 `inspect` 报的路径不一样（中间有符号链接），这次调用直接 `Error`”，“R14 的比对也对这个规范路径做”；N120 原来是“R14 的比对和 Phase 2 的 `Keyed` 都用它”；P2-4 原来是工具自己报 `Keyed{key=统一写法后的路径}`。RT11 和 N120 原来是“Phase 1 只有落盘失败（R13）会让它退出”（“驱动循环只在落盘失败时退出”）；R10 原来是“Store panic 时驱动任务结束”，没说算哪种退出、怎么收尾。G7 原来是“收三种写法：`C:\a\b`、`C:/a/b`、`/c/a/b`”，别的写法收不收没说；`dunce` 那句原来是“仍带前缀的（超长或含保留名）”。G12 的清单原来没有 `CONIN$`、`CONOUT$`。STD2 原来没说 `PATH` 里的空段、`.`、相对目录和带分隔符的相对名字怎么办。P0-6 原来是“`x86_64-apple-darwin` 在 arm64 的 macOS runner 上加 target 编”，runner 是四种（“`macos-15`（arm64，x64 的包在它上面加目标构建）”），action 只写到大版本（`@v7`、`@v7`、`@v8`），`OPEN_AGENT_TARGET` “用在两处”（含 arm64 的 macOS runner 上验 x64 的包），Windows 的一条命令是 `irm <地址>/install.ps1 | iex`，没核实的清单里有“`macos-15` 上有没有 Rosetta 2”。理由：R0-5 的部署冒烟每个 phase 都在没有密钥的机器上跑，要求 `doctor` 退出码 0，原来两条规矩撞在一起，Phase 1 一合并 CI 就红；冻结的部署冒烟原来按“恰好四行、全是 `ok`”写，到 Phase 1 也会红。`release.yml` 由 `v*` 的 tag 触发，第一步就查 tag 等不等于 `v` 加 Cargo 里的版本，`v0.1-kernel` 这种名字过不了这一步；原来“改成下一段的 `.0`”和“G0 发 `v0.0.1`”放在一起，tag 打在哪个提交上说不清。文档要逐字引用那句固定提示，搜全仓库会把文档也算进去。Windows 正式支持，MCP 在 Windows 上起子进程的那条路（按 `PATHEXT` 找程序、作业对象、管道）必须有一个真测试守着，X26 也不许按系统关掉测试。MCP 的入口文件归卡的话，并行的卡会同时改它。`agent-personal` 依赖 `agent-vault`，只排除三个包，Windows 上照样要编 `agent-vault`。`inspect` 报的是字面写法，在不分大小写的文件系统、macOS 的 `/tmp`、Windows 的三种写法下，规范路径本来就和字面不同，照字面比会把正常的调用全拒掉；闸门改用规范路径做决定以后，那句话要防的事（看着是甲、实际是乙）已经防住了；权限是护栏不是沙箱。`Keyed` 的键转小写，是让不分大小写的文件系统上写法不同的同一个文件得到同一个键，在分大小写的文件系统上只会多排队，不会少排；工具只管把同一个字面路径既放进 `paths` 又放进 `key`。R10 原来说 Store panic 时驱动任务结束，和“只有落盘失败会让它退出”对不上，收尾也没说。照原来的写法写任何新文件都会失败（取真实路径要求路径存在）。Windows 上两个分隔符开头的能打开裸盘、命名管道、控制台、卷影副本，另两类指向哪里不确定；带前缀的路径不能当子进程的工作目录，回环共享名是本机文件的别名，这部分代码没在 Windows 上跑过，面越小越稳。会话的当前目录是模型能写的地方，不能从那里起 shell 或程序。Windows 默认的执行策略（Restricted）不让加载脚本模块，`irm | iex` 原来会在校验或解包那一步失败；经 Rosetta 验 x64 的包，发布的包里有一个没在对应的机器上执行过。不关的话，子会话的驱动循环会在后台接着跑、接着花钱。 另补一条（5.6 权限档、STD5 权限扩展）：权限档的路径一律按 `/` 比，钩子 2 里把闸门给的规范路径换成相对路径后，用 `os::display_path` 写成文字（Windows 上分隔符变成 `/`）再匹配。原来没写分隔符怎么办；闸门改交规范路径以后，Windows 上带路径的规则会全部匹配不上、落到 `default`。 再补两条（STD2、第 7 节的 `shell`、5.3）：骨架补上 `[env.local] shell` 这个键（`LocalEnvSection.shell`、`LocalEnv::new` 的 `shell` 参数），`doctor` 的 `shell` 一项认它；原来基线和报错的句子都让用户设这个键，骨架里却没有，严格解析会把它当成不认识的键。取真实路径一律调 `os::real_path`，spec 里不写标准库的那个函数；原来可信项目的比较、skill 的路径、只读根写的是标准库的，在 Windows 上会给出带 `\\?\` 前缀的路径。（驱动循环退出的情况后来由 N136 改成三种。）

N122 第二波 spec（命令行领域）报上来的冲突和缺口（4.3 的 RT8、5.6 的 G6、第 7 节、第 16 节 P0-4、X2、第 17 节）。定了什么：订阅流多两个只读的取值 `head()`、`settled()`，调用方靠它分开补发的历史和新事件、处理 `Lagged`（原来命令行的草稿按事件上的时间比，时钟一调就错；Phase 2 的 `base` 没有来源；`Lagged` 之后看 `status()` 有竞态）；命令行的报错一律带 `openagent: ` 前缀（原来配置错误不带）；续预算时没写的那一项沿用现在的上限（原来草稿是变成不限）；续会话时 `ask` 取这一次运行的权限档，写明理由（原来没写）；命令行主流程拆成 `open.rs`、`feed.rs`、`oneshot.rs`、`errors.rs`，`run.rs` 只接线，加 `lib.rs` 让测试经库调函数（原来只有一个 `run.rs`，一张卡装不下，交互模式还要把读更新再写一遍）；`run.rs` 里的 `#[cfg(test)]` 删掉，换成 `deploy_smoke.rs` 的一条断言；MCP 的测试夹具进骨架并冻结（原来标的是第 7 步才建）。 第二波另外四个领域（运行时、模型接入、读写工具、CI）报上来的冲突和缺口（4.1 的 R1、4.2 的 R15、4.3 的 RT7、RT8、4.5 第 5 步、5.7 的 G8、STD3 的 D2、第 7 节、第 12 节“先不做”、第 14 节、第 16 节 P0-1、X2、第 17 节）。定了什么：停稳通知改成“欠一条”的标记、每处理完一封信都检查（原来写“被拒绝的输入不发”，照着做会在信箱里排着一个要被拒的命令时漏发，等的人挂住）；`send`、`resume`、`cancel` 返回接受点，调用方等“见过的 seq 不小于接受点之后的第一条 `Settled`”（原来返回空，只能等下一条，会把别的输入引出的 `Settled` 当成自己的）；`start` 接手空会话（原来崩在建会话和落第一条事件之间，这个编号就永久不能用）；模型请求带运行时读好的图片字节 `images`（原来写“请求保持骨架的样子”，Provider 拿不到字节，图片发不出去）；`Env::write` 一律建缺的上级目录，本地实现只重写 `write`（原来默认实现不建、本地实现建，读文件还写了两份）；`EnvError` 的文字只出自它的 `Display`（原来闸门和 Phase 2 的搜索工具各写一套，同一种错两种说法）；模型条目加 `timeouts`、`thinking_format`、`stream_usage`、`price.above`，读配置时检查 `overflow_pattern`（原来价格只有一档，提示超过门槛的那一档表达不了）；文件存储在没拿锁时拒绝追加（原来写手的做法是重新扫日志并截半行，会截坏正在写的那一行）；存储拆成一个入口加四个文件、模型接入加四个文件、运行时加 `effect_ctx.rs` 和 `links.rs`，各自一张卡（原来一个文件装不进一张卡）；testkit 加假压缩器、会 panic 的追加、不回的模型、收集诊断四样（原来让每张卡的测试自己写）；验收测试放 `tests/` 顶层、不加 `[[test]]`，A2 的第一段和 A6 的第二部分在进程内走命令行的库（原来写 `acceptance/` 子目录；Windows 上没法不写 unsafe 给子进程发 Ctrl-C）；不建 `clippy.toml`；四个包标成不发布。每晚的真模型作业加一个默认关着的仓库变量开关（原来建了就每晚花钱）；`tools/lane.sh` 两处空数组展开改成老版 bash 也认的写法，执行机的 bash 要求统一成 3.2 及以上（原来 runbook 写 4.4、脚本注释写 3.2，两处对不上）。 仓库根加 `.gitignore`（原来没有：执行脚本把没被忽略的新文件都算成卡的改动，一个 Python 缓存文件就会让一张卡被记成“改了不许改的文件”）。 文档落完之后独立复核又报上来几条：驱动停了以后 `settled()` 照标记取（原来一律给 `Some`，一轮中途停下会被等结果的调用方当成停稳）；取走广播发送端在快照锁里做；执行器读日志是三种读法（原来只写了两种，可压缩前要从日志里找最后一次用量）；命令行给人看的 `EnvError` 也用 `Display`；Phase 2 的命令行卡跟上命令行的拆分，`--request-id` 经 `Feed` 新加的方法 `send_draft` 传下去（`Feed::send` 的签名不变）。 模型接入的 spec 对着三家官方文档逐条核过之后又改了一批（这一批是晚发现的）：`compat` 加 `prefix_mismatch`，内置的 Claude 条目设成 `drop_block`（原来不知道 Claude 5.5 这一代的思考块绑着前缀，压缩之后带着旧思考块的请求可能被拒，会话就调不通了）；一次请求最多发 20 张最新的图、总字节有上限、每张先从文件头认类型和宽高（原来 anthropic 发前 100 张、另一种协议不限，没查像素；一张厂商不收的图留在历史里，之后每次调用都失败）；`Off` 档在 OpenAI 写法下发最低档（原来什么都不发，服务器默认的中档比 `Low` 还高）；六个额度类的错误码归到不重试的 `Auth`（原来当限流反复重试）；DeepSeek 的 `aborted` 报 `Overloaded`（原来把半截回答当正常结束）；用量和花费由一个共用的纯函数算（原来两种协议的流解析各算一遍）；图片和用量各一个新文件、各一张卡。存储四张卡的先后改成行格式、写锁、日志、内容块，截半行归写锁那张卡（原来截半行和追加在日志那张卡，可它自己的测试拿不到锁，测不到自己写的代码）。 另：“本机做过什么”那句再换一次，全文各处逐字相同（第 15 节、SP4 的 Phase 0 一行、第 18 节工具链那条、第 21 节 no_std 一行），第 15 节讲脚本的那条和 SP5 第 6 条跟着改。改了：原来写本机只做过 `cargo check`、没有运行过任何测试、`clippy` 要等 CI；现在本机还查过 `clippy`（整个工作区 0 条警告）、`cargo fmt --check`（骨架已经按 rustfmt 排过，`tools/lane.sh` 和 CI 的 `fmt` 作业才不会在第一张卡上就红），运行了四个测试文件（内核两个、运行时和 agent-std 的测试件自检各一个，共 114 个测试，全过），内核和运行时在 1.95 上重新编过（1.95 的 cargo 还不认清单里的 `[lints.cargo]`，打 5 条提示，不影响编译）。理由：这些是 owner 后来点名允许的，做了就要照实写；没变的是别的测试（含 `os_selfcheck`、`deploy_smoke`）一次都没运行过，Linux 和 Windows 上没编过。 再另：Phase 2 命令行的两处（C2）：`--agent` 碰到已有会话不再一律报错，改成核对角色（原来的写法让工厂“同一条命令重提”一定失败，和 C2、R2-5 自己矛盾）；Phase 2 的命令行对 Phase 1 的文件只做加法（`Feed` 加方法，不改已有签名），命令行那张卡拆成两张。 又另：补四处原来只有规矩、没有检查或原文的地方：栏杆脚本多一条 `no-cfg-test`（X3 的“源码里不写 `#[cfg(test)]`”原来没人查）；`deny.toml` 禁 `openssl`、`openssl-sys`、`native-tls`（SEC10 的“TLS 用 rustls”原来没人查）；模型接入在 2xx 之后读响应体出错的三句话写死（空闲超时、连接中途断、取消；原来只定了类别，没定原文）；`doctor` 的 `keys` 一项部分没设时的说明以任务卡的写法为准（原来 spec 和任务卡各写各的）。另改一处错：spec 和任务卡的例子里 `args::parse` 的参数带了程序名，代码是自己补程序名的，例子都改成不带。 又另（集成卡交回后请两个人独立复核查出来的，4.3 的 RT11、STD3、第 17 节）：补一个漏洞，`start`、`open` 起驱动的第一步落盘失败时，原来不等收尾就把错误返回，调用方紧接着重开同一个编号可能碰到还没放掉的锁，或者刚放进表里的新表项被旧驱动的收尾按编号删掉（会话还活着、拿着写锁，却再也查不到）；现在等收尾做完才返回，表项带代号、去掉之前核对。这个改法又请人独立复核，查出两处一并补了：`start`、`open` 的调用被中途取消时占位没人去掉（加了占位守卫）；驱动中途落盘失败时 `send` 先拿到错误、收尾后做（改成收尾做完才返回）。扩展写 `Custom` 的口写明只有一个：它在 `assemble` 交出的工具的 `emit`（钩子的上下文没有写事件的口；验收 A6 的测试扩展照这个写）。文件锁补一句：Windows 上被杀进程的锁由系统稍后解开，紧跟着拿锁可能还拿到一次 `Locked`，测试里杀掉进程之后再拿锁的地方都重试。测试函数怎么起名写进任务卡的格式说明（Phase 2 的卡用例名是中文，原来没说函数叫什么；验收那几张卡一个文件一个测试函数，用例是函数里的检查点）。运行手册补一条：GitHub 令牌要有改工作流文件的权限。第 17 节的目录树里测试文件按任务卡重列。 再又另（终审两份审计“缺什么”“多什么”之后定的，采纳 22 件、不采纳 7 件；3.8、4.1 的 R1、R14、4.2、5.2、5.7、STD2、STD5、第 9、10、11、13、14、15 节、第 16 节、X2、X4、X5、X18、X25、SP1、SP4、SP5、第 17、18 节、第 20 节 O15）。采纳的：（1）`Env` 的四个文件方法（`read`、`write`、`metadata`、`read_dir`）现在没有默认实现，七个方法都必须实现；本地的四个函数放在 `agent-std/src/env/local_files.rs`（`pub(crate) async fn`），`LocalEnv` 的四个方法各一行转调，读、取元数据、列目录的步骤和错误换算搬进 `08-std-store-env.md#env-files`；删掉 `agent-runtime/src/env_default.rs`、卡 `P1-R02` 和它的两个测试文件，它的六个用例原名搬进 `P1-S45`（`write_overwrite`、`write_creates_parents` 不搬，原子写的用例已经盖住），`P1-S45` 的 `size` 改 `M`；任务卡 109 → 108（96 + 13 → 95 + 13）。原来四个方法有默认实现、函数体在 `env_default.rs`，`LocalEnv` 只重写 `write`：N106 定的“函数体放在 `env_default.rs`”和本条前面定的“本地实现只重写 `write`”都改了。理由：默认实现以进程自己的身份读写本机磁盘，远程或沙箱的 Env 少重写一个方法也编得过，然后悄悄读写宿主的盘；改成必须实现，漏写就编不过，顺带少一个文件、一张卡、两个测试文件。“6 个接口”不变。（2）`view` 的入参约定放宽（3.8）：现在 `log` 是按 seq 升序、中间不缺的一段，可以从 seq 1 起，也可以是从最后一次压缩边界起的后缀，两种算出的视图相同；向量不加条数，由运行器 `run_view_vectors` 守（有压缩的向量再用后缀算一遍，见 3.8），`P1-K11` 的 view 测试调它，参考模型生成 view 向量时加同样的自检，生成的文件逐字节不变。原来写“`log` 是从 seq 1 起的全部事件”，和第 11 节“长会话时驱动只留最后一次压缩边界之后的事件”打架。理由：参考模型的 `view` 本来就只读压缩边界之后的事件，放宽不改任何结果；趁 `view` 还没写把约定定准，Phase 3 做长会话时内核不用动。（3）可信的配置目录进只读根（第 9 节 SEC1、R14、G5、4.2）：命令行开会话时 `ro_roots` 按顺序放全局目录下的 `skills`、主目录下的 `.agents/skills`、落在项目里面的全局目录、可信项目的 `.open-agent` 和 `.agents`；`Loaded` 加字段 `trusted`，卡 `P1-C09` 加三个用例。原来只放 skill 目录：全局目录落在根目录里时、可信项目的 `.open-agent`、`.agents`，模型用写文件的工具就能改，下次打开时带着权限生效（要启动的进程、权限档）。理由：这是安全漏洞；机制不用加，`MemEnv`、`LocalEnv` 的 `resolve` 本来就是只读根优先。bash 能写这些目录，是已写明的边界。（4）不再承诺 1.95（第 18 节）：根 `Cargo.toml` 写 `rust-version = "1.100"`，`ci.yml` 删 `msrv` 作业，必过的检查 13 项 → 12 项。原来 `rust-version = "1.95"`，内核和运行时要能在 1.95 上编过：N106 写明的“`rust-version = "1.95"` 管到哪”改了。理由：来由只是本机原来的 rustc 是 1.95，没有任何使用方要它；没人要的兼容承诺会一直卡住内核和运行时能用的写法，还多一个执行模型要过的作业。只承诺仓库钉的 1.100.1。“本机做过的”那句话这一轮不动，另行统一换。（5）三个生成的 JSON 不要了（X2、X4、X5、X18、X25、门槛 G0、第 16 节 P0-5、P2-0、P3-0、SP 切法原则、第 17 节）：`plan.py write` 只生成 `docs/06-topology.md` 里的生成块，`docs/paths.json`、`docs/topology.json`、`docs/trace.json` 连同生成它们的三个函数去掉；每个文件有且只有一张卡管，`plan.py check` 查（没人管 0 个）；`check_tdd.py` 查至少两个提交、第一个提交只动这张卡 `tests` 里的文件、之后的提交不动任何测试文件（`crates/*/tests/**`），改了卡管不到的文件由 `check_paths.py` 拒；排工作顺序由 `tools/lane.sh` 和 `plan.py waves`、`plan.py next` 现算。原来三个文件每次改卡都要重新生成，CI 还要查它们是不是最新。理由：没有任何脚本读它们。不加“哪些需求没人认领”的机器检查：需求清单没有机器可读的来源，为它造一份是多出来的工程；覆盖情况由终审核对，卡上的 `reqs` 照旧。（6）任务卡去掉 `forbid`、`on_ambiguity` 两个字段（X5）。原来有这两个字段，没有一张卡用到。理由：禁区就是冻结清单；“说明没写清就停下”是固定的一句，`plan.py` 照旧渲染。（7）每晚的参考模型穷举换种子（第 15 节）：命令定成 `python3 -I -B explore.py --seed "$(date -u +%Y%m%d)000000" --json "$RUNNER_TEMP/explore_full.json"`。原来每晚用同一个种子，跑的是同一批；审计建议删掉这一项，改法和建议不同。理由：`--seed` 是随机运行的起始种子，一次最多 1000000 次、种子连着取，日期后面补六个 0，相邻两晚的种子段不重叠；花一个参数，把一项白跑的作业换成对冻结的内核设计的持续抽查，每晚大约 10 分钟 Linux。（8）任务卡里剩下的省写改成点名引用（“同用例 `<名字>` 的 given”）：`P1-S41` `locked_append_conflict_keeps_log`、`P1-S42` `range`、`P1-S45` `write_overwrites_no_temp_left`、`P1-S46` `cwd_outside_resets` 四处，以及 `P1-S13` 第 2 到 10 个用例；`tools/check_elision.py` 对任务卡加上能抓住这类写法的字样，不误伤“上一条事件”这种正常说法。原来这几处靠沿用前一个用例的准备，检查脚本抓不到。理由：执行模型只读这一张卡，省写要它去猜。基线正文不受影响。（9）Phase 3 改 Phase 1、2 的哪些文件写全（第 16 节 P3-0、X2）：骨架 PR 改 `Store`（加 `erase` 连同 `EraseRequest`、`EraseReport`、`StoreError::Unsupported`）、`KeyRef`（加 `Vault(String)`）、`CompactCtx`（加 `labels`）、命令行的三样默认清单挪进 agent-std、`ci.yml` 和工作区成员；各步另改 `agent` 工具的 `background`（第 17 步）、驱动只留压缩边界之后的事件（第 17 步）、运行时填来源标签（第 18 步）；内核、`ConfigFile`、`McpServer`、七个调用、六个接口的其余方法都不改。原来只写了 `Store::erase` 和 `background` 两样。理由：清单不全，骨架 PR 和各步的卡会改到冻结文件而不自知。（10）Phase 3 的配置不进 `config.toml` 的新段（P3-1、P3-6、P3-7、5.2）：宿主的设置放 `~/.open-agent/agentd.toml`（`watchdog_minutes` 默认 30、`max_running` 默认 4），每日上限是 `[ext.limits] daily_cost_micros`，远程 MCP 是扩展 `remote_mcp`（`[ext.remote_mcp.servers.<名字>]`，键 `url`、`secret`）；5.2 的扩展一行 Phase 3 加 `remote_mcp`，MCP 服务一行 Phase 3 不加东西。原来 spec 用了 `[host]`、`[personal]` 两个新段，而 `ConfigFile` 是严格的、不认识的段报错；远程 MCP 要的 `url`，`McpServer` 装不下；5.2 的 MCP 服务一行写着“远程地址”。理由：命令行不依赖 Phase 3 的包，不该认识宿主的键；扩展的配置本来就走 `[ext.<名字>]`。（11）保险箱到模型密钥的路（P3-12、5.7）：模型条目写 `key = { vault = "名字" }`，`VaultSecrets`（`agent-host/src/secrets.rs`，第 20 步的主干卡把宿主原来用的 `EnvSecrets` 换成它）取出明文交给 Provider；`EnvSecrets::get` 遇到它报错。原来只在 5.7 的注释里写了这种写法，谁取、怎么交、命令行遇到怎么办都没写。理由：能走这条路的密钥由可信层的模型条目点名，沙箱里的会话改不了；HTTP 客户端里那份副本清不掉，要写进用户能看到的说明。（12）长会话（P3-1、第 11 节）：主助手的会话不换编号、不分段；驱动只在内存里留最后一次压缩边界之后的事件，第 17 步做；打开照旧从 seq 1 边读边折，不做状态快照。原来这两项都列在“先不做”里，内存那一项和 `view` 的入参约定打架。理由：日志格式和内核都不动就撑得住；实测 5 MB 的日志折一遍 3.8 毫秒，一年的量是秒级，状态快照到分钟级之前不值得做。（13）来源标签谁填（P3-9、第 16 节第 18 步）：运行时在第 18 步填 `ModelDone`、`Compaction`、`ToolResult` 的标签，Provider 和压缩器不经手；个人版压缩器靠 `CompactCtx.labels` 认“必须留”的条目。原来没有一步认领，`05-runtime-driver.md` 里一直是空。理由：按标签擦、派生内容失效都靠它，没人填就擦不到。（14）擦除和开着的会话（P3-9、第 18 步）：擦除前先停下、关掉含这个标签的会话，擦完再打开；会话开着时 `erase` 返回 `Locked`；第 18 步加检查“擦除之后重新打开的会话，订阅从 seq 1 补发的内容里没有被擦的原文”。原来没写。理由：驱动内存里、订阅的补发里还留着原文，不关掉就擦不干净。（15）宿主命令表补全（P3-1、P3-14）：加 `Deliver`、`Erase`、`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList`、`SecretPut`、`SecretRemove`、`SecretList` 九条；开机码改成 `devices` 表是空的时候生成。原来命令表缺这九条，开机码写“`agentd` 第一次启动时生成”，设备删光之后就配不上。理由：这几样功能早已定了，缺命令就没有入口。（16）远程命令行挪到第 22a 步（P3-1、第 16 节第 16、22a 步、第 17 节）：`agent-cli/src/remote.rs` 标 `[P3-0→22a]`，第 16 步的验收只走本机 socket，第 22a 步加 `agent-host/tests/remote_cli.rs`；不设共享的协议包。原来标 `[P3-0→16]`，第 16 步的内容里有远程命令行。理由：它是一台设备，走设备通道，通道到第 22a 步才有；第 16 步到 22a 之间用 `socat` 手动试，`docs/host.md` 写例子。（17）助手自己写的 skill 和角色写进主助手会话根目录的项目层（R3-5、P3-2）。原来写进账户层。理由：账户层是可信的，而且沙箱用户本来就写不了，两头都不通。（18）检查助手是一个只读角色（R3-6、P3-2、5.2、第 14 节、第 16 节第 19 步、第 17 节）：主助手用 `agent` 工具叫它复核，结论只是意见；拦危险命令靠权限档 `personal`，批准只来自人（设备通道上要带设备的签名，本机 socket 上的不带签名、只有宿主用户连得上）；删掉 `agent-personal/src/ext/checker.rs`，5.2 的扩展一行去掉 `checker`。原来另有一个 `checker` 扩展，没有它要做的事。理由：不做“模型替人批准”。被网页内容带偏的模型不能给另一个模型放行。（19）第 22b、22c 步的文件 P3-0 不建（P3-I、5.2、第 16 节、第 17 节）：`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs` 标 `[22b]`，`provider/attested.rs` 标 `[22c]`，`AttestedKeys` 属第 22b 步；这两步各以一张主干卡开头建桩并接线；5.2 的 `attested` 写“第 22c 步做了才有”。原来 P3-0 建桩，标 `[P3-0→22b]`、`[P3-0→22c]`。理由：这两步要等 owner 批钱、等 Q-G1-13，可能不做；桩留着的话门槛 G3 的“没有 `todo!()`”永远过不了，和“22b、22c 没做不挡 23”矛盾。（20）Phase 3 的平台代码、帮手进程、服务单元进目录（P3-12、P3-13、第 16 节、第 17 节）：加 `agent-host/src/os.rs`、`agent-vault/src/os.rs`、`agent-personal/src/os.rs`、`agent-personal/src/bin/agent-helper.rs`、测试 `os_host.rs`、`os_vault.rs`、`os_sandbox.rs`、`remote_cli.rs`、`infra/systemd/agentd.service`、`infra/systemd/agent-helper@.service`，`docs/host.md` 从 Phase 0–2 那一块挪到 Phase 3 那一块；P3-13 的“沙箱 Env 必须自己实现四个文件方法”改成帮手进程的写法。原来目录里没有这些文件，P3-13 那句在（1）之后已经是每个 Env 的事。理由：X26 要平台相关的代码只放 `os.rs`、`os_*.rs`；帮手进程是 `agent-helper` 一个程序，系统服务以沙箱用户、浏览器用户各起一个实例，细节到第 21 步的卡再定。（21）Phase 4 的多 harness 怎么接（第 14 节）：两条接法，当工具用，或当另一种会话来源，Phase 0–3 都不为它预留接口。原来没写。理由：写明了才能确定现在不用为它加东西。（22）小处：计划模式一行写成“只读权限档 readonly，不加机制；要专门的提示词就写一个角色文件，不内置”，原来写“一份只读权限档 + 一段提示词”，没说提示词放哪；`decide/resume.rs` 标 `[P0-2→1]`，和管它的卡 `P1-K02`（第 1 步的内核主干卡）对上，第 16 节第 1 步加 T12、T13、第 2 步去掉，原来标 `[P0-2→2]`；第 17 节补 `docs/tasks/phase3-steps.md`、`docs/03-adr/README.md`，开头加一句“机器认的归属在任务卡（owns、creates），plan.py check 查”，原来目录里没有这两个文件，也没说目录和任务卡谁为准。理由：对不上的地方执行模型会照错的那份做。不采纳的：去掉存储表（13 张表 → 12）不采纳：六个接口的实现都经名字表接进来，存储单独走一条路反而多一种写法；Phase 3 有第二个实现（db），和 jsonl 之间搬会话时要两个都在（5.2 补了这句）。PRD 里的目录和步骤表换成指针不采纳：owner 点名要 PRD 带完整的结构化目录；改成在第 17 节和 PRD 第 7 节开头写明机器认的归属在任务卡。删 `tools/usegraph.py` 不采纳：它是拓扑那份交付物的文件级依据，输出留在 `docs/04-spec/_generated/usegraph.json`，标明“按骨架生成，Phase 1 起不再更新”。`offline` 并进 Linux 的 `test` 不采纳：`unshare` 那套在托管机上没验证过，单独一个作业坏了不连累主测试；Phase 0 的 CI 证明它能用之后再考虑合并（第 15 节补了这句）。`KeyRef` 标 `#[non_exhaustive]`、现在就加 `Vault` 不采纳：骨架卡加变体连同匹配它的地方，是已有的做法（`Layer` 在 P2-0 加一种也是这样）。主助手的会话定期换新会话（代替上面（12）的做法）不采纳：换会话会丢掉压缩边界之后那段原文。宿主协议放进运行时或单独一个包不采纳：理由见（16）。数：任务卡 109 → 108，必过的检查 13 → 12；11 种事件、6 个接口、13 张表、7 个调用、14 条不变量不变。 复核之后又定的（4.2、4.4 的 R17、R14、R21、G5、第 9 节 SEC1、P2-A、P3-1、P3-2、P3-3、P3-8、P3-12、P3-14、P3-I、5.2、第 16 节、第 17 节）：（一）子会话的只读根：`AssembleCtx` 加字段 `ro_roots`（这个会话的只读根，和交给 `EnvFactory` 的那一份相同），运行时的 `assemble` 加参数 `ro_roots`，`agents` 扩展装配时从 `AssembleCtx.ro_roots` 拿，开子会话、续子会话都用这一份，孙会话也一样；`Agents::new` 不带 `ro_roots`。原来写成 `agents` 扩展的只读根是命令行开会话时算出的清单、经 `Agents::new` 传进去，可扩展是在 `register()` 里构造的，那时命令行还没算只读根，手里也没有主目录和可信标记，写不出来。理由：只读根是这个会话的事，源头只有一个（开会话时给的那一份）；扩展从装配上下文拿，子会话和父会话就不可能不一样，命令行不用算两遍，Phase 3 宿主里每个会话各有各的根也照样对；六个接口的方法不变，`AssembleCtx` 本来就是 `#[non_exhaustive]`。（二）压缩器拿到的用量（R21）：从日志末尾往前找第一条 `call` 为 `None` 的 `Usage`，路上先碰到 `Compacted` 就停，算 `None`。原来只说找最后一次用量，会越过 `Compacted` 拿到压缩前的用量（紧挨在 `Compacted` 前面的还是压缩器自己那次调用的）。理由：那说的是压缩前的上下文，拿它判断会让刚压过的会话再压一次；这样找，在整段日志和压缩边界之后的后缀上结果一样。（三）远程 MCP 的配置键改成 `[ext.remote_mcp.servers.<名字>]`，键还是 `url`、`secret`。原来是 `[ext.remote_mcp.<名字>]`。理由：`[ext.<扩展名>]` 这张表里的 `timeout_ms` 归运行时读（钩子超时，R7），服务名直接当键会和它撞。（四）`background` 这个键不从配置文件生效：`agentd` 建运行时时在 `agents` 表里把它设成 `true`（后来改成配了 `[ext.limits] daily_cost_micros` 才设成 `true`、没配设成 `false`，见下面（十三）、P3-3），命令行建运行时时把它去掉（第 17 步的主干卡改 `agent-cli/src/open.rs`）。原来没写配置文件里写了这个键会怎样。理由：`openagent` 和 `agentd` 读同一份 `config.toml`，命令行没有人替后台子会话送回结果。（五）`[ext.limits] daily_cost_micros` 没写 = 不设每日上限，`limits` 扩展什么都不拦。原来没写缺省时怎样。理由：执行模型要照着写缺省的行为，不写就得猜。（六）两种钥匙各放各的文件：`VaultSecrets` 放 `agent-host/src/secrets.rs`（`[P3-0→20]`；第 16–19 步宿主用 `EnvSecrets`，第 20 步的主干卡换成它），`AttestedKeys` 放 `agent-host/src/keys_attested.rs`（`[22b]`，P3-0 不建），`keys.rs` 只留接口和第 16 步的那一种来源。原来三样都写在 `keys.rs`（标 `[P3-0→16]`）。理由：一个文件只归一步；第 16、20、22b 三步都改同一个文件，“每个文件有且只有一张卡管”就过不了。（七）Phase 3 各步改到别人已经交付的文件：P3-0 照 Phase 1 的办法分文件（命令的类型一次写全、冻结；每条命令的处理函数放在做它的那一步的文件里；新东西尽量放新文件），确实要改的由这一步的主干卡改、串行合并（第 16 节 Phase 3 的表下面）。原来没写。理由：不写明，两步的卡会改同一个文件，或者改了冻结的文件而不自知。（八）命令行的三样默认清单挪进 `agent-std/src/config/defaults.rs`（`[P3-0]`，真实现、冻结），第 17 节加这一行。原来只写“`config/roles.rs` 旁边”，没有文件名，目录里也没有。理由：骨架 PR 要知道建哪个文件，目录要和卡对上。（九）宿主命令归哪一步：`Deliver` 第 16 步；`Erase` 第 18 步；`SecretPut`、`SecretRemove`、`SecretList` 第 20 步；`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList` 第 22a 步；`agentd.toml` 不存在时两个键都取默认值。原来这九条命令没有归步，缺文件时怎样也没写。理由：每条命令的处理函数放在做它的那一步的文件里（上面第七条），不归步就没人做。（十）不带签名的批准只在本机 socket 上认：设备通道上没签名的批准拒收；本机 socket（权限 0600，并查对端 uid）上的 `Resume{Approval}` 不带签名。原来第 13 节写“没签名的批准拒收”“批准只认设备的签名”，不带条件，和本机 socket 上的批准对不上。理由：能连上本机 socket 的只有宿主用户；签名防的是别的设备冒充，本机上没有这一层。`strong` 卡的占比原来写“15% 左右”，和实际的卡对不上（Phase 1 是 29/85，Phase 2 是 10/17），改成写实际的数；哪几类卡是 `strong` 的规矩没变。Phase 0 的切片工具给清单里声明了、文件还没到的测试写占位（原来前三个骨架 PR 合并后读清单就报错）。 最终验证之后又定的（第 0 节、R0-5、R3-5、5.3、第 9 节、第 10 节、P3-2、P3-3、P3-4、P3-9、P3-14、第 15 节 M9、M10、第 16 节 P0-6 和第 17、18、19、22a 步、X5、X7、X22、X25、SP3、SP5、SP6、第 17、18 节、第 20 节 O1、O7、O14、文末问题 1、恢复的清单 CF7；起因是 8 张卡的试做、在本机预演 CI、一次安全复核）：（一）生成块不随工作树变（SP5）：`plan.py write` 的生成块里去掉文件归属总数那一行，它只留在 `plan.py check` 的输出里；生成块只由任务卡和冻结清单算出。原来那行数字随工作树里有哪些文件而变，加了测试文件的任务 PR、骨架 PR 的中间树上 `plan.py write --check` 都红（预演的 8 张卡全红）。（二）include 检查对归卡文件只在骨架时成立（X22、M9、X25）：`spec_include.py` 读任务卡的 `owns`，指向归卡文件、下面已有代码块的指令，`--check` 不比、重写时原样留着；冻结文件照旧逐字比，主干卡改的冻结文件照旧要重跑重写。原来卡把桩换成实现，spec 里那段就对不上，卡又不许改 spec（冻结文件，同一波的卡还会改同一个 spec 文件），预演的 8 张卡里 7 张红。理由：桩给的签名和文件头说明是契约，实现是卡的事；执行模型从卡里看桩，不靠 spec 那一份。（三）合并方式（X7、SP6 第 9 步、M10、O1、O14、第 18 节、文末问题 1）：`LANE_MERGE_MODE` 有 `auto`（默认，按 `main` 有没有 merge queue 选）、`queue`、`direct` 三种；没有 merge queue 的仓库走 `direct`：本机合并锁、在本地合最新主干再等 CI、`gh pr merge --squash --match-head-commit`，分支保护勾上“合并前分支必须是最新的”，`MACOS_ONLY_IN_MERGE_QUEUE` 必须是 `false`；Free 套餐的私有仓库没有分支保护，不支持。原来只写了 merge queue，而它只在组织名下的公开仓库和 Enterprise Cloud 组织的私有仓库里有（对着 GitHub 文档核过），别的仓库第 9 步走不通。代价：`direct` 一个一个合、每合一个在最新主干上再跑一遍 CI，跑道多时合并是瓶颈；`direct` 整条路没在真仓库上跑过（记进 `docs/00-assumptions.md`）。（合并方式后来由 N123 改成乐观合并，N126 只留这一种。）（四）`agent-runtime` 的根转出内核的 `LOG_VERSION`，agent-std 写日志、读日志用 `agent_runtime::LOG_VERSION`。原来 agent-std 不直接依赖内核，试做的卡拿不到这个常量；从运行时转出是现成的做法。（五）骨架补桩 `find_call` 和 `FoundCall`（`agent-runtime/src/effects/gate.rs`，`pub(crate)`），字段类型写进 `05-runtime-driver.md#gate`。原来执行器读日志的三种读法里有“经 `find_call`”，骨架里却没有这个函数，卡只能猜签名。（六）Phase 1 的拓扑：`P1-X04` 到 `P1-X10` 七张卡的 `needs_real` 去掉 `crates/agent-cli/src/interactive.rs`（这七张卡的用例都走 `-p`、`--resume` 或进程内的 oneshot，不走交互模式）。Phase 1 仍是 85 张，波次从 12 波变成 11 波，关键路径从 12 张、工作量 29 变成 11 张、工作量 27，数以 `docs/06-topology.md` 为准。审查报告里另外几条“多列的 `needs_real`”和拆卡的建议不采纳：把握不大，多列只是晚开工，少列会让卡永远红。（七）新增行数的默认上限翻倍（X5）：不写 `max_lines` 时按 `size` 是 S 200、M 400、L 600（原来 100、200、300），写了 `max_lines` 的卡不动。试做的 8 张卡有 4 张超了上限。理由：上限是拦失控的，不是逼执行模型压行数；卡得太紧会让一半的卡停在人这里。（八）第一台设备的配对（P3-14、第 22a 步）：开机码 16 个 base32 字符（80 比特）、15 分钟有效、只能用一次、连错 5 次作废、不上网；`Pair` 带 `payload`（含设备在这条连接上看到的宿主证书公钥摘要）和以开机码算的 `proof`，宿主回 `host_proof`；第 22a 步加检查“配对中途换了证书，配对失败”。原来配对在还没互相认证的连接上发开机码，主动中间人读到它就能换上自己的证书和公钥，之后全程转发、自己签批准。（九）`AddDevice` 防重放（P3-14）：签名盖六个键 `account`、`device`、`name`、`public_key`、`cert_pin`、`at_ms`，命令只带 `by`、`payload`、`signature`；宿主拒收 5 分钟内收到过的同一段内容和已登记的设备号。原来 `name`、`cert_pin` 不在签名里，也能重放，截到那段字节的人能配上自己的证书登记成设备。（十）不可信的层里不放角色（5.3 第 6 条、G2、R3-5、P3-2、第 18、19 步、第 17 节）：不可信的层（项目目录、助手自己写的目录）只有 skill、命令、`AGENTS.md`，`agents/` 不读；Phase 3 的“助手自己写角色”撤掉，第 19 步的检查改成“写进项目层 `agents/` 的角色文件不会被加载”。这是收窄：原来基线和 Phase 3 的 spec 写助手能写角色、下一次装配生效，Phase 2 的 spec 却写不可信层的角色不读，照它做那一项永远不生效。理由：角色带权限档和模型名，“只能收窄”要逐项比才守得住；skill 已经够助手积累做法；要给角色，由用户放进可信的层。CF7 “动态专家图”一行跟着改。（十一）擦除盖住派生出来的拷贝（P3-9）：一条 `AssistantMessage` 被擦掉时，`Suspended{Approval}` 里对应调用的 `summary` 换成一句固定的话、`Resumed` 里对应调用的 `edited_args` 去掉，要求重放不因此坏掉；“管不到的”老实补上别的事件里出错的文字（`Interrupted{Failed{message}}`、`hook_failed` 的 `message`）、诊断日志、整盘回滚之后被重做的外部动作。原来擦除只改四种事件，这些拷贝在来源被擦之后仍带着由它得出的文字，限制里也没写。（十二）标签跟着内容进子会话、跟着结果回来（P3-9、第 18 步）：子会话第一条消息的 `labels` 取发起这次调用的那条助手消息的，交回的结果（前台是 `agent` 工具的结果，后台是宿主发给父会话的 `Inbound`）带子会话最后一条助手消息的；第 18 步加对应的检查。原来子会话的第一条消息不带标签、后台回传也不带，按标签擦时子会话里的任务文字和全部输出都留着。（十三）后台子会话的花费有上限（P3-3）：一个父会话同时没停稳的后台子会话最多 `max_concurrency` 个；新子会话的上限 =（父会话上限 − 父会话已花 − 已停稳的后台子会话花掉的总数 − 在跑的后台子会话的上限之和）÷ `max_concurrency`；`agentd` 只有配了 `[ext.limits] daily_cost_micros` 才开后台子会话，不替用户编默认数。原来后台子会话的用量不进父会话的“已花”，每条回答都能再开几个、每个拿同样的额度，总数没有上限。代价：父会话的上限只数自己的用量，它直接开的后台子会话合起来另有同样大小的上限；子会话深度没到 `max_depth` 时还能再开后台子会话，那些的花费不进这两份，每个会话又可能超出最后一步的花费，所以没有固定的倍数；管总量的只有每日上限（后来改成只许顶层会话开，合起来最多两倍，见（二十一））。（十四）“全部停下”的边界写明（P3-4）：做法不改（持久标记，闸门对非 `ReadOnly` 的调用答 `Deny` 或 `Ask`，不开、不续、不触发，只读的照常），补一句：已经开始执行的调用不打断，跑完为止；要立刻打断某个会话，对它发 `Cancel{Now}`；标记在的时候模型仍能用 `agent` 工具开子会话（它的效果是 `ReadOnly`），子会话照样调模型、花钱，要写的调用照样被拒（后来改了：标记在时 `agent` 调用也被拒，闸门只答 `Deny`，见（二十二））。这是对最早“落标记再对所有会话发 `Cancel{Now}`”那一版的改写，是收窄（不再一下子打断所有在跑的调用）。理由：只读的事要照常能看；一刀全取消会丢掉正在做的只读工作。（十五）Phase 3 的保密分阶段说（第 9 节）：第 22b 步之前钥匙是本机文件，第 22c 步之前模型厂商看得到发给模型的全部内容。原来写成不带条件的“员工、云厂商、模型厂商都看不到”。安装的那句（第 9 节、第 16 节 P0-6）改对：安装脚本核对的校验和和包来自同一个发布页，只防下载坏了，防不了发布源被换；原来 P0-6 写“用安装命令装的不受影响”，读起来像没签名也没关系。（十六）“一条命令装上”加条件（第 0 节、R0-5、文末问题 1）：仓库公开时一条；私有时两条（先 `gh release download`，再 `install.sh --from <目录>`）。原来几处总述不带条件，而现在按私有写。（十七）`tier` 定 `strong` 的规矩补全（SP3、O7）：加上命令行的接线和读更新（`run.rs`、`feed.rs`）、MCP 握手、主干卡；O7 的“约一成”改成指向 `docs/06-topology.md` 4.0 节。原来规矩里漏了这几类，实际的卡早已是 `strong`。（十八）补记以前改了、这里没记的四件。SEC9 现在是：闸门不看来源（K0）；模型从消息前缀看到来源；策略扩展从钩子 4 收到每条带 `origin` 的 `Inbound`，可以据此在钩子 2 收紧。原来写闸门看得到来源。Phase 2 不做 `commands` 扩展（P2-B）：命令只是一张文件表加一个纯函数，调用方在 `send` 之前展开。这是收窄（原来有 commands 扩展），理由：命令只是用户自己敲的一段字，不带权限，展开不用进运行时。检查助手缩成一个只读的角色文件（`agent-personal/agents/checker.md`，没有 `ext/checker.rs`），主助手用 `agent` 工具叫它复核，结论只是意见。这是收窄：owner 最初要的“critic 循环”不再是扩展、也不强制，CF7 那一行跟着改；理由：不做“模型替人批准”，被网页内容带偏的模型不能给另一个模型放行。Phase 3 第 16–23 步都排在门 G2 和骨架 PR P3-0 之后（P3-H）：P3-0 要改 Phase 1、2 的文件（`Store::erase`、`KeyRef::Vault`、`CompactCtx.labels`、命令行的三样默认清单），早于它开工的步会撞上这些改动。（十九）每日上限的扩展 `limits`（`agent-personal/src/ext/limits.rs`）从第 19 步挪到第 17 步，和后台子会话同一步（P3-3、第 16 节、第 17 节）。原来第 17 步合进来之后、第 19 步之前，配了 `[ext.limits] daily_cost_micros` 就开后台子会话，每日上限却还没人管。理由：管总量的是每日上限，开后台子会话的那一步就要有它。（二十）复核之后改对、补上的说法：（十三）的代价原来写“合起来最多两倍”，漏了子会话再开的后台子会话和每个会话最后一步的超出；全部停下时模型仍能用 `agent` 工具开子会话（P3-4，原来边界里没写）；擦除管不到闸门判不合法的调用的出错文字（P3-9）；`AddDevice` 加进来的设备怎样钉住宿主证书没写，第一次连宿主时只能信它看到的证书（P3-14，写成边界）；开机码只打到虚拟机控制台，不进运行日志（原来两处都写，和“运行日志只记结构”打架）；`device_payloads` 的 `at_ms` 存 `payload` 里的时间，一段 `payload` 还认的整段时间里都记着（原来没说是哪个时间，按收到的时间记会有几分钟的空档）；第一台设备配对的回答丢了，在本机 socket 上 `RemoveDevice` 再重配；跑道第 9 步 `direct` 的 `gh pr merge` 失败后先等 `LANE_POLL` 秒、再查是不是其实已经合并（原来马上重试，几秒内就把次数用完，合上了却报错时还会把主干合回分支）。除了开机码那条（去掉运行日志这一处）和第 9 步那条（改跑道脚本），这几条都没改做法，只是把原来没写或写错的说清楚；其中四条后来又改了做法，见（二十一）、（二十二）、（二十四）、（二十五）。（二十一）后台子会话只许顶层会话开（P3-3、第 16 节第 17 步）：这个会话自己是子会话（有 `parent`，深度不小于 1）时，带 `background=true` 的 `agent` 调用答 `Error`（`background sub-agents can only be started by a top-level session`；`agent` 工具在 `run` 里读到深度之后查，`inspect` 拿不到会话）。原来子会话深度没到 `max_depth` 时也能开后台子会话，那些的花费不进父会话的两份，（十三）的代价只能写成没有固定的倍数（见（二十））。理由：后台子会话的结果由宿主交回开它的会话，而子会话一停稳就被关，孙会话的结果没人接；花费也因此有了界：父会话自己的上限（含前台子会话经 `add_usage` 记进来的）加上它开的后台子会话那一份，合起来最多两倍，另加每个会话最后一步的超出，管总量的仍是每日上限。这是收窄（子会话不再能开后台子会话）。（二十二）“全部停下”也拦开子会话（P3-4、第 16 节第 17 步）：标记在的时候，`stop` 扩展的钩子 2 对非 `ReadOnly` 的调用和 `agent` 工具的调用都答 `Deny`（原因用现有的那一句 `all work is stopped by the user`）；P3-4 原来写“答 `Deny` 或 `Ask`”，改成只有 `Deny`，和 spec、报错表一致。原来 `agent` 的效果是 `ReadOnly`，标记在时模型仍能开子会话，子会话照样调模型、花钱（（二十）把它写成了边界，这句边界删掉）。这是对“全部停下”的加严，盖掉（十四）里“做法不改”对 `agent` 工具的那部分。理由：开子会话也是“开”；标记设上之前已经开着的子会话照样跑完，但不该再开新的。（二十三）每日上限的扩展由宿主加（P3-3）：宿主开的每个会话，扩展清单最前面加 `stop`，配了 `[ext.limits] daily_cost_micros` 时紧跟着加 `limits`（后来改成不看配没配都加，见（二十七））；用户不用自己列，列了不重复加；子会话照抄父会话的清单，所以也有。原来只写了 `stop` 怎样进清单，`limits` 没写，不在清单里的会话不受每日上限管。理由：管总量的是每日上限，它得管到每个会话。（二十四）`AddDevice` 加进来的设备也钉住宿主（P3-14、第 16 节第 22a 步）：介绍它的那台设备把宿主的地址和自己钉住的 `host_pin` 一起交给新设备（怎么交是客户端的事，例如二维码；spec 只定交什么），新设备第一次连接时核对宿主证书的公钥摘要等于它，不等就不连，相等就钉住。原来（（二十））写成边界：第一次连宿主时只能信它看到的那张证书，主动中间人可以冒充宿主。理由：介绍它的设备已经钉住了宿主，把这个摘要交过去就关上了这个口子，宿主不用多做什么。（二十五）配对的回答丢了可以重发（P3-14、第 16 节第 22a 步）：开机码用掉之后、它原定的 15 分钟有效期之内，宿主收到和登记时逐字节相同的 `payload` 和 `proof`，不改任何状态、不记错，再回同一个 `host_proof`；宿主为此记下登记时那段 `payload` 的摘要，到期就删；别的 `payload` 仍答 `Unauthorized`（`bad pairing code`）。重发时那台设备已经登记，出示的是登记过的证书，所以这种连接上也认 `Pair`；设备重发之前核对新连接上宿主证书的摘要等于 `payload` 里的那个，不等不发（不核的话，中间人可以把重发转给宿主、把 `host_proof` 转回来）。原来（（二十））只能经本机 socket `RemoveDevice` 再重配，这条留作过了 15 分钟之后的兜底。理由：断一次网就要到虚拟机里收拾，太重；只认逐字节相同的内容、不改状态、用过的开机码不记错，所以重发探不出开机码，也登记不了第二台设备。（二十六）同一次复核顺手改对的：`tier` 定 `strong` 的规矩再补上 `agent` 工具（`tools/agent.rs`，`P2-S09`，早已是 `strong`，张数不变）；第 10 节“权限和批准”一行的“以后怎么长”改成“检查助手（Phase 3，只读的角色，只给意见，不是扩展）；别的规则引擎当扩展”（原来读起来像检查助手是挂在批准流程上的扩展）；第 16 节切法原则第 2 条的理由换成现在的（生成块只由任务卡和冻结清单算出；`spec_include.py` 会读 `docs/tasks/*.json`，没有时当空集），结论不变；P3-9 写明 Store 的 `erase` 换得掉出错文字，但出错文字不带标签，按标签选不中它；spec 的配对加两句边界（不知道开机码的人可以让开机码一再作废，只妨碍配上、不妨碍安全，第一台设备在信得过的网络里配；已登记的设备不分主次，丢了设备要尽快从另一台删掉它）。（二十七）每日上限的扩展宿主总是加（P3-3）：宿主开的每个会话，扩展清单最前面加 `stop`，紧跟着加 `limits`，不看配没配 `[ext.limits] daily_cost_micros`；没配时 `limits` 什么都不拦（spec 的配置那一节本来就这样写）。这一条盖掉（二十三）里“配了才加”。理由：会话的扩展清单在第一条事件里定死；先开会话、后配每日上限、再重启 `agentd` 时，后台子会话开了，而那个早先开的会话清单里没有 `limits`，它和它的子会话就不受每日上限管。（二十八）宿主打开会话时不另查是不是它自己开的（P3-3、P3-9）：宿主只用 db 存储；db 在 `agent-personal` 里，`agent-cli` 不许依赖它，所以命令行写不进宿主的库。库里的会话只有两种：宿主自己开的，和照抄父会话扩展清单的子会话；宿主开的每个会话扩展清单都以 `stop`、`limits` 开头（（二十七）），子会话照抄，所以每个会话都有这两个扩展，打开时不用再查。例外是第 16 步开的会话（那时还没有这两个扩展）：第 17 步起换一个新的库，不接着用第 16 步的库（第 16 步的库里的会话不迁移）。理由：库里不会有清单不以这两个开头的会话（第 16 步的库不接着用），再查一遍防的是不会出现的情况，还要每次打开会话把日志多读一遍。（二十九）“本机做过什么”那句换了（第 15 节；18 处原样拷贝一起换，就是上面（4）说的“另行统一换”）：去掉了“内核和运行时另在 1.95 上编过”那半句（连同括号里说 cargo 有 5 条提示的话）；别的数字是 2026-12-13 对交付的这份源码最后重跑一遍得到的。第 15 节紧跟着的那一条里“1.95 那一次用的是同一个脚本换了工具链”跟着改成：早先 `rust-version` 还是 1.95 的时候，另用同一个脚本换工具链在 1.95 上编过内核和运行时；现在只承诺 1.100.1，不再做。理由：`rust-version` 已经是 1.100，只承诺仓库钉的 1.100.1（见（4）），在 1.95 上编过不再是要守的东西，留在那句里会让人以为还承诺。数：任务卡 108 张、Phase 1 85 张不变；11 种事件、6 个接口、13 张表、7 个调用、14 条不变量不变；新加的配置只有跑道脚本的两个环境变量 `LANE_MERGE_MODE`、`LANE_DIRECT_TRIES`（前一个后来由 N126 去掉，后一个改名 `LANE_MERGE_TRIES`）。
N123 合并改成乐观合并（X7、第 16 节第 9 步、第 18 节）。定了什么：PR 自己的必过检查（三个系统）全绿后直接 `gh pr merge --squash --match-head-commit`，不先合进最新的主干、不再跑一遍 CI，去掉本机合并锁；`gh pr merge` 失败、没冲突就隔 30 秒再试，有冲突退回第 1 步；`ci.yml` 加 `push` 到 `main` 的触发作兜底（三个系统照样全跑；同一组最多一遍在跑、一遍在等，连着合几个只测最新的）；main 红了，跑道全停在原地等：第 1 步不开工、第 7 步不把失败喂给模型、第 9 步不往上合，看到红的先让那遍运行重跑一次失败的作业（只对第一次尝试）；修 main 归强模型（不用 revert：被撤回的卡标题还在 main 上，`plan.py next --from-git` 会当它做完了）；主干卡和骨架 PR 改已有的文件，照旧先合进最新的主干、等 CI 再合；分支保护改成不勾“合并前分支必须是最新的”。理由：文件归属独占、入口文件冻结、`needs_real` 开工前已合并，`pull_request` 的 CI 测的又是“PR 合进当时的主干”，两张卡各自绿、合起来红的缺口只剩“CI 跑完到合并之间”合进来的那几个；原来一个一个合、每合一个在最新主干上再跑一遍 CI，8 条跑道一小时只合四五个，85 张卡光排队合并就要十几个小时，排在后面的等过 2 小时还会被误标 blocked。main 红着时第 1 步还开工，下游卡会撞上弄红 main 的那张卡的毛病，喂几轮后以说不清的原因 blocked；第 9 步还往上合，红的区间越拉越长，难找出是哪张卡弄红的；不重跑，一个偶发失败就让所有跑道停 90 分钟。CI 的遍数不比原来多（原来每张卡合并前重跑一遍，现在主干上的那遍连着合几个只跑一次）。代价：漏过去的组合要合并之后才发现，发现时主干已经红了，靠强模型修。Linux、macOS、Windows 每一遍都跑，没有只跑 Linux 的省钱档（owner 定）。
N124 跑道认出测试撞上的桩（第 16 节第 3、5、7、8 步）。定了什么：红、绿、修的检查里，从测试输出认 `todo!()`、`unimplemented!()` 的 panic 位置（`panicked at <文件>:<行>:<列>:`，下一行 `not yet implemented`），落在本卡 `owns`、`tests` 以外的文件就马上标 blocked，原因里写是哪个文件、归哪张卡、那张卡在本工作树的历史里合没合并，不喂回模型；绿测试通过了也看一遍输出。另外第 5 步交卡前查本卡 `owns` 的 `.rs` 文件里不剩字面的 `todo!(`（注释里的也算，和门槛 G1 同一条查法），剩了喂回模型接着写。理由：别的卡的文件模型不许改，喂回去只会白烧绿和修的轮数，最后以“修了 3 轮还不过”这种说不清的原因升级；撞上还没合并的卡的桩多半是 `needs_real` 漏写（`docs/06-topology.md` 1.3 说过“写少了会在跑的时候自己暴露”，这条让它暴露得早、说得清），撞上已合并的卡的桩说明那张卡留了桩，要修的是那张卡；`guarded()` 会把工具、钩子、Provider 里的 panic 接住，测试照样能过，所以通过了也要看；“交卡不留 `todo!()`”是 AGENTS.md 第 11 条，原来每个 PR 的 CI 不查、要到门槛 G1 才查，留下的桩会让下游卡撞上。
N125 接口只加带默认实现的方法（4.1 的 R1）。定了什么：以后给六个接口加方法，一律带默认实现；`Env` 现有七个方法没有默认实现照旧。理由：Phase 2 起包可以是外部 crate，加一个没有默认实现的方法，别人写的实现全部编不过。原来只在 R4、R5 和第 10 节里对 `Extension` 一处说过“以后加带默认实现的方法”，没有写成六个接口共同的规矩。
N126 合并只留乐观合并，跑道在 main 红时全停（X7、第 15 节 M10、第 16 节 SP6 第 1、7、9 步、第 18 节 O1、O14）。定了什么：去掉 `queue` 方式、自动判断用的 GraphQL 查询和 `LANE_MERGE_MODE`，`LANE_DIRECT_TRIES` 改名 `LANE_MERGE_TRIES`、`LANE_QUEUE_TIMEOUT` 改名 `LANE_MERGE_TIMEOUT`；`ci.yml` 去掉 `merge_group` 触发和 `MACOS_ONLY_IN_MERGE_QUEUE` 开关，每遍 CI 三个系统都跑；main 的 CI 红着时第 1 步不开工（退出码 1）、第 9 步等它变绿再合，看到红的先让那遍运行重跑一次失败的作业（只对第一次尝试）；`tools/lane_sim/run.sh` 在本机走第 1、3、5、7、9 步的 20 个场景。N123、N124 已经改写成现在的做法；原来的 N123 是“有 merge queue 的仓库进队列，没有的走 `direct`”，main 红了只有第 7 步等，不重跑。理由：仓库已定在个人名下，没有 merge queue；两套并存多出一套探测、一套设置、四条没核实的假设（`docs/00-assumptions.md` 6.8、6.11、6.12、6.27，已删）和故障表三行，换不来什么，乐观合并在有队列的仓库上照样能用。省 macOS 的开关只在有队列的仓库能开，又和 owner 定的“每遍三个系统都跑”冲突。第 1、9 步不停的话，下游卡撞上弄红 main 的那张卡的毛病，红的区间越拉越长；不重跑，一个偶发失败就让所有跑道停 90 分钟。本机模拟是因为 `lane.sh` 只做过 `bash -n` 和 shellcheck，几条新分支没人走过；故意改坏三处，对应场景都报 FAIL。代价：以后真要用 merge queue，得重写第 9 步。
N127 summary 压缩器把工具结果截短再交给压缩模型（`10-std-extensions.md#compact-summary` 第 4 步、3.9）。定了什么：发给压缩模型的那份消息里，`ToolResult` 的每个 `Text` 块过内核的 `truncate`（`HeadTail`，上限写死 100 行、4096 字节），别的块、日志和视图都不动；`agent-runtime` 多导出 `truncate`、`TruncateMode`，压缩器不自己写截断；卡 `P1-S11` 加一个用例，`needs_real` 加 `truncate.rs`。没做：按 token 数设压缩阈值的键（现在写死窗口的 75%，100 万的窗口要到 75 万才压），以后加一个可选键不破坏什么，等真有人嫌贵再加。理由：上下文的大头是工具输出（每条最多 51200 字节），摘要只要要点和结尾的报错；不截的话，`force` 为真（已经超长）或 `[roles] small` 的窗口比会话的模型小时，压缩这一次自己就超长，会话卡在上下文超长上。
N128 bash 没给 `timeout` 按 600 秒算（STD4、`09-std-tools.md#bash` 第 3 步）。定了什么：`timeout_ms = Some(timeout.unwrap_or(600) * 1000)`；给模型看的说明和参数 Schema 写明默认 600；卡 `P1-S50` 改一个期望、加一个用例。和 pi 不同（pi 没给就不限时），写明在 STD4。理由：没人看着跑时（`openagent run`、跑道），一条不会自己结束的命令（起了服务、等输入）会让会话一直挂着，步数和花费的上限都管不到它；要更久，模型自己给 `timeout`。（`openagent run` 应为 `openagent -p`，后来由 N139 说准。）
N129 项目的 `.git` 进只读根（第 9 节 SEC1、G5、`11-cli.md#open` 第 10 步）。定了什么：命令行开会话时把 `project/.git` 放在只读根的最后一项，可信不可信都放，条件是真实路径要在项目里面、又不是项目本身（`open::git_ro_root`）；`.git` 是目录时用真实路径，不存在或是文件时用 `<项目真实路径>/.git`；链接到项目外或项目本身、悬空的链接都是 `None`；卡 `P1-C09` 加一个用例，`P1-X35` 把文件和不存在的两种情况也列进来。理由：下一次跑 git 命令时，git 会执行 `.git` 里的钩子和配置里的 `core.hooksPath`、`core.fsmonitor`、过滤器，跑的人是用户或跑道，不经过审批；写文件的工具不该能在那里埋命令，文件自己也能被改写（改成指向别的 git 目录），不存在时还能写出 `.git/config`，所以文件和不存在的路径也要列。bash 照样能写，那是已写明的边界（G10）。
N130 只读角色的子会话不装 `mcp` 扩展（第 12 节 P2-A、`14-phase2.md#agent-tool` 第 5 步）。定了什么：子会话的扩展 = 父会话的，只有一处例外：角色写了 `tools`、里面没有一项含 `__` 时去掉 `mcp`；`inspect` 的规则不变（只有工具全是 `read`、`grep`、`find`、`ls` 的角色报 `Shared`），基线 P2-A 里那句改成和 spec 一样的说法；卡 `P2-S09` 加一个用例。理由：MCP 工具不按会话的工具清单筛，`mcp` 扩展装配时把每个服务的工具都交出来；不去掉的话，只读角色的子会话也拿得到全部 MCP 工具，`inspect` 却报 `Shared`、让它和别的子 agent 同时跑，每个子会话还各起一遍所有 MCP 服务的进程。
N131 几处说明补齐（G6、STD3、STD4、M11）。定了什么：工厂每次调用带 `--max-steps`、`--max-cost`（配置里没有这两项的默认值）；会话不会自动删，写明删哪三样；write 直接覆盖、不查别人改过没有（和 pi 一样），edit 找不到原文就报错；M11 原来写“Bugbot 加一个异厂模型”，没有任何地方落地，改成“Bugbot（和写代码的 DeepSeek 不是同一家的模型），只用它一个”。理由：都是已有的行为，原来没写出来，用的人会踩；M11 那半句会让人以为还要接第二个评审。
N132 P0-1 合并之后技术 PRD 不再跟着改，旧的 ADR 也不再改（第 16 节 SP2）。定了什么：技术 PRD 从那时起是快照；改设计照 SP2 写新的 ADR，同一个 PR 里改 spec、骨架和基线，旧 ADR 不回头改。理由：技术 PRD 只是基线换个排法，排在权威顺序最后、执行模型不读，每改一处设计都要在三个地方各改一遍，迟早漏一处；ADR 本来就是编号大的盖编号小的。
N133 这一轮审视里没采纳的（以后有人再提先看这里）。定了什么：不按命令内容放行 bash（N25 原样）；Bugbot 不对向量钉死的卡开例外（一套流程，不分两种卡）；不缩小 `check_elision.py` 查的范围；`usegraph.py` 不挪位置。理由：第一条的理由在 N25；后三条改了只省一点事，却多一种要记住的例外。
N134 Phase 3 分成“现在定死的”和“P3-0 开工前复审的”（第 13 节开头、第 16 节 P3-0、`15-phase3.md`、`docs/tasks/phase3-steps.md`）。定了什么：需求 R3-1–R3-12 和 Phase 1–2 要照着做的六条（异步一律以 `Inbound` 进来；擦除只换内容；`labels` 字段先留着；`view` 收后缀；宿主只是又一个调用方；`agent-cli` 不依赖 Phase 3 的包、这四个包只承诺 Linux）现在定死；第 13 节其余的实现细节到 P3-0 开工之前由架构师按 Phase 1–2 的实际复审，在那之前不再往 Phase 3 加细节。理由：Phase 3 离现在最远，还卡着 Anchor 没定的事（O4、P3-11）；把按现在的知识写的报文、公式、配置键当成定死的，到时不是照过时的设计做，就是没人敢改；再往里加细节，是在最不确定的地方花最多的工夫。
N135 补两样给人看的，不是新决定：`docs/00-direction.md` 加“架构一览”（四层、一次输入怎么走、从轻到重的扩展方式、六个方面靠什么、定了就难改的）；`docs/05-runbook.md` 1.5 加各 phase 大概花多少的估算（Phase 1 的固定大头是 CI，CI 的大头是 macOS），给 owner 的第 3 个问题指过去。理由：基线两千行，没有一页能看懂的架构；三笔钱要 owner 批，原来只有单价、没有总数。
N136 会话被丢掉时驱动循环也退出（4.3 的 RT11、`05-runtime-driver.md#driver` 第 4 步）。定了什么：驱动循环退出有三种情况，多的一种是这个会话的 `Session` 克隆和运行时的表都丢掉了、也没有在途的事：驱动只留信箱的弱发送端，这时第 4 步收到 `None`，`message` 是 `the session was dropped`；三种走同一套收尾、同一个顺序。改了（先写原来的说法）：RT11 和 N121 原来是“驱动循环退出有两种情况：落盘失败（R13）；驱动任务自己 panic”，ADR-0004、ADR-0007、技术 PRD、`04-runtime-contracts.md` 两处、`14-phase2.md` 1.7 照它写，`11-cli.md` 读更新那一节也只写这两种，骨架 `subscribe.rs` 的注释只写了落盘失败；骨架 `links.rs`、`05-runtime-driver.md`、`12-errors.md` 和卡 `P1-R09` 的用例 `dropped_session_exits` 本来就是三种。理由：不退出的话，运行时和句柄都丢掉以后，写锁和 MCP 服务的进程要等进程退出才放；进程内走库的验收（A2、A6，`11-cli.md`）丢掉句柄和运行时、读完订阅流以后要能放锁，接着起的真程序才不会碰到 `Locked`。
N137 全局那一处 `.agents/skills` 在主目录下，`config::load` 和 `open::load` 各加参数 `home`（5.3、第 9 节 SEC1、`06-registry-config.md`、`11-cli.md#open`）。定了什么：读 skill 的全局那一处就是只读根里的那一处：主目录下的 `.agents/skills`，设了 `OPEN_AGENT_HOME` 也不变；项目那一处还是 `<项目>/.agents/skills`。主目录由入口程序传进来：`config::load(layers, home: Option<&Path>)`、`open::load(global, project, cwd, home, args)`，是 `None` 就不扫全局那一处；`run.rs` 传它取的主目录，`doctor` 传 `std::env::home_dir()`；卡 `P1-S06` 的用例 `agents_dir_second` 改用主目录，加一个用例 `agents_dir_from_home`。改了（先写原来的说法）：`06-registry-config.md` 原来写“skill 目录在每层另有一处：`<层目录的上一级>/.agents/skills`”，设了 `OPEN_AGENT_HOME` 时读的是它的上一级，和只读根里的那一处（N122 采纳的（3），主目录下的）不是同一个目录。理由：读进来的 skill 要让模型能用 `read` 读、写文件的工具写不了（G5），两处必须是同一个目录；5.3 已写明 `~/.agents/skills` 的 `~` 是主目录，这是按 agentskills.io 的格式放 skill 的用户目录，挪 OpenAgent 自己的目录不该让它读不到；主目录当参数传，测试不用改自己进程的环境变量（`16-ci-and-gates.md#test-conventions` 第 5 条）。
N138 Phase 3 的后台子会话补两条规则（`15-phase3.md#background`、`#host`，P3-9）。定了什么：带 `"background": true` 的 `child_started` 不记进 `agents` 扩展的 `started`：结果由宿主交回，不算“待续”，钩子 1 不对它提示；`agentd` 建运行时时在 `agents` 表里把 `store` 设成 `"db"`，和 `background` 一样不管文件里怎么写，命令行照旧。改了（先写原来的说法）：原来 `15-phase3.md` 只给 `child_started` 加了 `background` 键，没说 `agents` 扩展怎么对待它；子会话的存储取文件里的 `[ext.agents] store`（默认 `jsonl`）。理由：照原来的写法，宿主卸掉父会话再打开时，会对已经交回结果或还在跑的后台子会话注入“被中断”的提示；宿主只用 db（N122 最终验证之后（二十八）），子会话落进 jsonl 就擦不掉，第 18 步的检查过不了。这两条是让两份 spec 对上，不是往 Phase 3 加细节（N134），P3-0 复审时一起看。
N139 这一轮对齐，不是新决定：照已有的 N 条改落后的说法；没有 N 条定的，照第 16 节 SP2 的权威顺序（骨架、向量、参考模型、spec 在前）。改了（先写原来的说法）：（一）ADR-0012、ADR-0016、技术 PRD 6.2 和 6.4 列只读根时没有项目的 `.git`，`11-cli.md`、`13-invariants.md` 只列卡 `P1-C09` 的三个只读根用例（N129）。（二）N128 和 `09-std-tools.md` 写的 `openagent run` 是没有的命令，应为 `openagent -p`。（三）ADR-0018 写 `agentd` 把 `background`“设成 `true`（不管文件里怎么写）”，技术 PRD 0.3 节 N122 那一行写“`agentd` 设成 `true`”，照 N122 最终验证之后（十三）改成配了每日上限才设；N122（四）加了一句指向（十三）。（四）基线第 10 节、技术 PRD、ADR-0017 写子 agent“工具里有 `LocalWrite`/`Exec` 才报 `Exclusive`”（N130）。（五）第 0 节的表、R2-6、P2-5、第 16 节第 12 步、技术 PRD、`docs/00-direction.md`、ADR-0023 漏了包和 `--pack`（G9）；N119 那句“Phase 2 只加 `--agent`、`--request-id`”同样漏了。（六）P3-11 记忆的细节只写 OPEN、不在未决项里，现在是 O16；技术 PRD 9.1、9.3 原来说要 owner 定的是第 10 节的三个问题和 O14 的 M10 的钱，改成三个问题和 O16 里记忆相关度的算法（O14 已定）。（七）ADR-0020 写 10 份 golden 日志，实为 11 份。（八）技术 PRD 9.2、ADR-0013 还把“并行工具调用”列为没核实（O9 已核实能）。（九）基线 4.3、ADR-0011 写钩子看到“压缩之后的视图加上前面的钩子已经注入的内容”；`HookCtx` 没有视图字段（R4），看到的是发 `Prepare` 时的状态。（十）`11-cli.md` 有 `Custom` 进度的 `--json` 示例；Phase 1 没有接口产生它，运行时不发。（十一）基线 P2-A、技术 PRD、ADR-0017 写子会话的 `max_steps`“取配置里的默认值”；配置里没有这个默认值（G6），不设。（十二）内核：`12-errors.md` 和 `effect.rs` 的注释把 `Unexpected` 写成“输入和现在的阶段对不上”，实为 T5 的覆盖不对；`GrantBy` 是“只有单元变体的枚举写成字符串”的例外，基线 3.2a、`01-kernel-types.md`、ADR-0005、内核的 `AGENTS.md`、参考模型的说明没写；ADR-0005 说运行时和内核写的句子“现在有三句”，漏了截断那句，ADR-0019、`03-kernel-view.md` 漏了压缩器也调截断（N127）；`block.rs` 的注释写 K1，应为 K0。（十三）超时：R10 写“R7 的钩子超时和工具超时都用它的 `limit`”，运行时不给工具 `run` 设时限（第 8 节和 ADR-0014 那句“调用超时按工具超时处理”跟着改成由 MCP 工具自己按 `call_timeout_ms` 管）；`12-errors.md` 的 `GuardFail` 漏了 `TimedOut`；5.7 还说超时的键名没定、骨架没地方放、测试配几十毫秒（键名 N120、N122 已定；假模型服务器的下限是几百毫秒）。（十四）配置：G4 的说明文件取“第一个存在的”，骨架和 spec 是“第一个能用的”；STD5、ADR-0022、`skills.rs` 说跳过的 skill“在装配记录里提示”，实为记进 `Config.warnings`（N120）；5.5 说 skills 和命令开头不认识的字段“`openagent list` 里提示”，骨架类型没地方记，只有角色提示。（十五）命令行和报错：`12-errors.md` 写不认识的开关“照 clap 的原文，退出码照 clap”，实为一行、退出码 1；写“子命令前后”，N121 只管前面；写 `Loaded.warnings`，应为 `Config.warnings`；写 `StopCause::Failed{class, message}`，N84 只有 `class`；写 `EnvError` 五句，实为六句；第 7 节和 `14-phase2.md` 的配置报错照字面是双前缀 `openagent: config error: config error:`；工厂续预算的命令缺 `--continue`、`--session-dir`、`--profile`，预算写成“可选”（G6、N131）。（十六）Phase 2、3：ADR-0006 写“子会话的权限档强制 `ask = "deny"`”，实为开子会话时直接给 `SessionConfig.ask`（N91）；ADR-0010 说 `agent` 工具只用七个方法，漏了 `close`（N120、N121）；ADR-0013 和 ADR 索引还把 G8 的 `compat` 键名列为没定；`docs/00-direction.md` 写“停下、批准、继续都会换 epoch”，“做完这步再停”不换（K2、N46）；基线 3.10、ADR-0020 和参考模型 `explore.py` 的注释照 N110、N111 改；ADR-0018 第 22a 步的检查补上 N122 后加的配对检查；`12-errors.md` 说 Phase 1–3 的原文都已定死、收全，实际漏了 Phase 2 搜索工具、角色、子 agent 的一批，Phase 3 的按 N134 改成 P3-0 开工前复审；5.2 等四处的扩展表漏了 Phase 3 的 `stop`；P3-5 开机恢复照 `15-phase3.md` 5.1；P3-9 的 `blob_labels` 没有写入方，删掉（N49）。理由：执行模型照文字写代码，两处说法不一样就会写出两种行为。
N140 做法这一类的对齐，不是新决定：照已有的 N 条和脚本的实际行为（`plan.py` 算出的波次和关键路径，`lane.sh` 的第 2、9 步和 main 红时的重跑）改落后的说法，另给 X 号补一条“各在哪”。改了（先写原来的说法）：（一）第 16 节“执行规矩”只单列了一部分 X 号，X1、X3、X8–X10、X16–X20、X24 在正文、ADR、spec、任务卡和代码注释里引用了，全文却没有单列的一条（X14 单列在第 9 节）；X11 哪里都没引用，只在开头编号表的 X1–X26 里。“执行规矩”开头加一条，写这些号各在哪一节，X11 作废（N119 起以 M10 为准）；开头编号表和 `docs/04-spec/00-readme.md` 里同一行原来写 X 号在“第 14–17 节”，改成指向这一条。（二）ADR-0021 的标题和 `docs/05-runbook.md` 开头的“依据”写“两种合并方式”，runbook 1.2 第 5 步写“照 1.1 开头那张表定下的合并方式设”；runbook 3.4 的 `LANE_REDO_MAX` 和第 7 节的升级表写第 9 步会“被移出队列”；runbook 第 10 节和 `docs/00-assumptions.md` 6.19 写令牌要能“进队”，6.9 还在等核“被移出队列怎么认出来”。N126 之后只有乐观合并，没有队列，1.1 那张表也不再定合并方式；照乐观合并改，6.9 删掉、编号不再用。N119 那句“macOS 那一路要不要只在合并队列里跑是 owner 的决定”、N122 最终验证之后的（三）和 N122 末尾那两个变量名、技术 PRD 0.3 节 N122 那一行，加上后来由哪条改的指针。（三）runbook 1.1 第 12 项给机器账号的令牌 Actions 只读，也没有 Workflows。N126 定了 main 红时先让失败的作业重跑一次，这要 Actions 读写（对着 GitHub 文档核过），只读的话重跑不成，`lane.sh` 也不报，一个偶发失败照样让所有跑道停 90 分钟；推 `.github/workflows/` 下的文件要 Workflows 读写，runbook 1.3 写了，1.1 漏了。改成 Actions 读写、加上 Workflows 读写；6.19 和 runbook 第 10 节写明重跑失败看不到 403，等 main 第一次红时看那遍运行有没有第 2 次尝试。（四）`docs/06-topology.md` 4.2 写第 1 波 29 张，4.7 手抄的表也写 29 张、把 `P1-S11` 排在第 1 波；N127 给 `P1-S11` 的 `needs_real` 加了 `truncate.rs` 以后，`plan.py` 算的是第 1 波 28 张、`P1-S11` 在第 2 波。4.2 改成 28 张；4.7 那张表是 4.1–4.3 生成的表换个排法抄的，删掉，改成指过去；SP5 和拓扑文档开头加一句：手写的说明不另抄生成块里的表，说到其中的数写明以哪一块为准；4.0 那张 strong 占比的表跟着注明卡数以生成块为准。（五）SP3 和技术 PRD 8.3 写叶子只依赖冻结的接口和假件、全部排在第 1 波，`plan.py` 把它们排在第 1 到第 5 波（叶子之间有先后，有几张要名字表或截断的真实现）；写关键路径是“内核主干 → 内核规则 → 驱动 → 七个调用 → 命令行接线 → 端到端 → 门 G1”，算出来的是从截断起（`P1-K12` → `P1-R06` → `P1-R07` → `P1-R09`，后面见拓扑文档 4.5 节），两条链在驱动汇合；ADR-0002 也写默认实现“只依赖冻结的接口”。改成只写规矩，并限定在 Phase 1（Phase 2 的 `agent` 工具要驱动）：叶子不依赖驱动和执行器，从第 1 波起开工、不在关键路径上；关键路径只经过内核、运行时、命令行、端到端和门槛 G1 的卡，实际是哪几张以拓扑文档 4.5 节为准。拓扑文档 4.2 那句“和第 3 节的预期差在开头”跟着改。（六）`16-ci-and-gates.md` 作业表 macOS 那一行写“开关见 {#ci-cost}”；N126 之后没有这个开关（每遍三个系统都跑，O14），“开关”改成“花费”。同一个文件的 1.11 节和 `docs/00-assumptions.md` 5.14 还写缓存只在同一个 PR 的重跑里命中、主干上没有缓存（“没有 `push` 触发”）；N123 起合进 main 也跑 CI，那遍存的缓存之后的 PR 能取到（GitHub 文档写的），跟着改。（七）runbook 1.5 写“不批更强的模型、strong 卡也用 v4-pro 的话约 $30–90”，没说这时也要填 `LANE_STRONG_PROVIDER`、`LANE_STRONG_MODEL`：空着的话 `lane.sh` 第 2 步拒做 strong 卡（只看 `LANE_STRONG_MODEL`）。3.4 和 `lane.sh` 开头的注释写 provider 空就不做，几处写“没配强模型的 strong 卡”；跑道循环只在开头读一次 `/etc/openagent-lanes.env`，填好变量、清空 `refused.txt` 以后，在跑的循环拿的还是空值，又把 strong 卡拒一遍。runbook 1.5 和 3.4 补上要填，说法改成“没设 `LANE_STRONG_MODEL`”；循环改成每取一张卡之前读一遍这个文件，runbook 1.4 写明要撤掉一项写成空值（删掉那一行，循环里还留着旧值），每条跑道各一个的 `LANE_DIR`、`CARGO_TARGET_DIR` 和临时的 `LANE_FROM_STEP` 不写进去；`lane.sh` 只改注释。脚本不自己退到便宜模型：strong 卡用哪个模型是 owner 定的（文末问题 3）。理由：说法和脚本、生成的表对不上，照着做会做错；数和路径以生成的地方为准，别处只写规矩、指过去。
N141 Phase 0 在 owner 的 Mac 上做，本机不跑 cargo（X1、X8、第 15 节、第 16 节 Phase 0、第 20 节 O1；runbook 1.2、1.3、1.5、8.1、8.2，`16-ci-and-gates.md#gates`、`#g0`，`AGENTS.md`，`00-assumptions.md` 2.1）。定了什么：六个骨架 PR 由强模型的会话在 owner 的 Mac 上，用 owner 自己的 `gh` 和 git 身份，从交付目录的一份快照切；本机只跑不用 cargo 的检查，编译、格式、clippy、测试只看 CI，PR 正文写明；CI 红了照日志改（格式照差异手改；新漏洞先在 `deny.toml` 里带理由地忽略；换依赖版本手改 `Cargo.toml` 的钉版和 `Cargo.lock`，依赖清单变了就停下交给 owner）。会话能做到哪一步、在哪停下等 owner、断了怎么接，写在 runbook 8.1。执行机到 Phase 1 跑道开工前才要，Bugbot、DeepSeek 的 key、机器账号也挪到那时。理由：X8 不变；Phase 0 只是把交付目录切成六个 PR，不写新代码，用不着执行机。为它先开一台云主机要多花钱、推迟开工，换来的只是在本机先看到 CI 会报的错。代价：CI 红了不能在本机复现，每修一轮是一遍完整 CI（约 $0.8–1.5），已在 runbook 1.5 的估算里。改了（先写原来的说法）：（一）runbook 8.1 只写了在执行机上做，命令块里的合并少了 `--squash` → 加“在 owner 的 Mac 上做”一段，合并命令补上 `--squash`；（二）1.2 第 2 步要开工前做第 11、12、13 项 → 只要第 1、2、10 项和 Billing（确认 Pro、绑付款方式、设预算）；（三）门 G0 第 1 条用 `grep -c` 数标题，发布修复 PR 仍用 `[P0-G06]`，一修就数出 7 → 数去重后的卡号；第 5 条的 tag 没写打在哪个提交上 → 打在 `origin/main` 上，并写了发布修复 PR 怎么开、怎么重打 tag；G1、G2、G3 和卡 `P1-X13` 的打 tag 同样改成打在 `origin/main` 上；（四）`00-assumptions.md` 2.12、技术 PRD 和本文件文末让 owner 把 `release.yml` 里的 `OWNER/REPO` 也填掉，照做发布作业必失败 → 拿掉，写明它是替换和检查用的匹配串；`install/README.md` 的占位在 P0-G06 的 PR 里换成仓库名；（五）`AGENTS.md` 的第 4–8、11–14 条和第 9 条里不声明 `[[test]]` 那半句对骨架卡也照字面成立 → 加一段骨架卡照 runbook 第 8 节做，卡住了照第 15 条；（六）runbook 1.5 的 Phase 0 没算门 G0 的发布构建 → 补上两次约 $3–5，和修一轮的钱。顺手对齐的：runbook 8.1 的 `diff -rq` 那行只看输出、比较时排除 `.DS_Store`、PR 正文可写“见 PR #”、CI 红了的第 5、6 条（spec 引用前面 PR 改过的文件；`model` 作业按停因处理）、判据里 owner 填的占位和过门 G0；8.2 写明只管 `P2-G01`、`P3-G01`；`16-ci-and-gates.md` 的共同规矩分开 G0 和 G1 起的门槛在哪跑；第 15 节、`00-assumptions.md` 第 1 节、`16-ci-and-gates.md` 1.10 记下 12-14 之后改过、没在本机编过的 4 个代码文件；第 16 节、技术 PRD 的 P0-6 一行和卡 `P0-G06` 的 `notes` 写明 G0 第 4、5 条；第 17 节目录和技术 PRD 7.1 的拷贝补上 `tools/lane_sim/`；拓扑 4.1 和两张骨架卡里的文件数；技术 PRD 里 Phase 0 的三行（`06-topology.md` 进 P0-5，R0-5 以门 G0 第 4 条为准）；`00-assumptions.md` 2.1、4.3、5.12、5.21、5.23、6.6、6.7、6.17、6.18 的核实时机和 CI 上 Python 的版本；runbook 第 10 节两条 gh 命令的核实时机。

N142 不可信项目里不跑对方的代码、不读项目外的文件（第 9 节 SEC1、G5、STD2、STD5、5.2、5.3、`08-std-store-env.md#env-new`、`#env-exec`、`10-std-extensions.md#mcp-handshake`、`11-cli.md#open`、`#doctor-config`、`06-registry-config.md#register`）。定了什么：`Config` 加 `program_dir: Option<PathBuf>`，`config::load` 在 `layers` 里有 `Layer::Project{trusted: false}` 时填全局层的 `dir`、其余是 `None`；`LocalEnv` 加 `pub(crate) program_dir` 和 `with_program_dir`，`registration` 的环境工厂和 `doctor` 的 `mcp_check` 都接上；`local_exec::exec` 只对 `ExecCommand::Program` 用 `program_dir`：`cwd` 是 `None` 且有值时工作目录用它，带分隔符的相对路径有值时接在它后面、没有才接在会话根后面；`open.rs` 加 `git_ro_root(project)`，`session` 只在 `.git` 的真实路径在项目里、又不是项目本身时放进只读根（目录用真实路径，不存在或是文件时用 `<项目真实路径>/.git`，悬空的链接不列；N129 的说法为准）；`docs` 同步。理由：不可信项目的目录里起 `npx`、`python -m` 会读对方的 `.npmrc`、`node_modules` 或模块，以用户的全部权限跑对方的代码；`.git` 链接到项目外时，外面的目录会整个变成只读根，默认权限档的 `read` 不用审批就能读。已知限制：全局目录自己就在这个项目里面时（`11-cli.md#open` 第 10 步第 3 项那种），`npx` 往上找仍会找到项目，这种放法由用户自己负责。卡 `P1-S69`。
N143 edit 精确找不到时照 pi 宽松地再找一次，写进文件的只有真正要换的那几个字节（STD4、`09-std-tools.md#edit`、`12-errors.md`）。定了什么：先精确找，出现一次就用它；一次都没有才宽松找，比之前两边都去掉换行符前面的空白，按 NFKD 拆开（全角变半角、特殊空格变空格、U+2026 变三个点），再把弯引号和各种横线换成 ASCII 的。宽松找到的也必须正好一处，不许切开一个字符，`oldText` 只有空白时不算；开头的缩进不忽略。`oldText` 和 `newText` 开头、结尾相同的部分不动，文件里那几段保持原样；没改到的行保留自己的换行符，插进去的换行用所在那一行的（原来是照文件的第一个换行符把整个文件统一换掉）。用了宽松匹配，结果里多说一句是哪几个。参数照 pi 认三种走样的写法，`inspect` 和 `run` 用同一个解析函数，批准的和执行的是同一个路径。路径检查、`LocalWrite`、大小上限、UTF-8、不重叠、出错不动文件都不变；给模型看的说明和参数 Schema 不变，仍要求它照抄原文。和 pi 不同的四处：pi 宽松匹配时把碰到的整行换成比较用的样子写回去，这里不换（中文文件里的“”和全角逗号会被改成英文的）；pi 数重复时按宽松的数，这里精确找到一处就用；最后一行行尾的空白 pi 也忽略，这里不忽略（忽略了会让后面的缩进多出一份）；用了宽松匹配 pi 不说，这里说。理由：owner 要 edit 和 pi 一样宽松好用、安全不降；这个工具要给通用 agent 用，改的不只是代码，还有文档。改的是 N131 里“edit 找不到原文就报错”那半句的前一步，找不到仍然报错。卡 `P1-X39`。
N144 DeepSeek 有一条助手回答没带思考时，之后的思考不再全关掉（STD1、D6、D7、`07-std-providers.md#thinking-vendors`、`#openai-request`、`00-assumptions.md` 3.4、3.16）。定了什么：`build_body` 删掉缺思考就关掉思考的分支；`replay_thinking` 只看 `caps.thinking` 为真、`thinking_format = "deepseek"`、`effort` 不是 `Some(Off)`，思考参数只按 `effort` 发；`replay_thinking` 为真时助手消息一定写 `reasoning_content`，没有思考就写空串，没有文字、工具调用和思考的消息照旧不发；`shape.rs` 里检查每条助手消息有没有思考的函数连同它的测试删掉。从别家换到 DeepSeek 的会话走同一条路，不留特例；`effort = Some(Off)` 仍然不发 `reasoning_content`。改了（先写原来的说法）：`#thinking-vendors` 最后一条和 `#openai-request` 的关掉思考那条原来是“缺思考就这一次请求关掉思考”，第 13 节“没核实的”那一行和 `00-assumptions.md` 3.4 原来是“历史缺 `reasoning_content` 会不会被放行，缺了就关掉思考再发”，3.16 和 `#openai-request` 最大输出那条的 8K 原来写着含关掉思考的情况。理由：DeepSeek 经常不带思考直接回答，关掉之后回答更没有思考，下一次还成立，到会话结束也不会再打开；修法照 pi 1.9.0（`requiresReasoningContentOnAssistantMessages`），缺思考的助手消息补一个空 `reasoning_content`，思考照常开着；DeepSeek 收不收空串还没真机验证，记在 `00-assumptions.md`。卡 `P1-X40`。
N145 参数写 `null` 当没写，路径认开头的 `~`（STD2、STD4、`09-std-tools.md#tools-args`、`08-std-store-env.md#env-path`）。定了什么：`read`、`bash` 的 `parse_args` 对可选的键，值是 `null` 就当没写（必填的键是 `null` 照旧报错，字符串、小数、不认识的键照旧报错）；`agent_runtime::os` 加纯函数 `expand_home(text, home)`，正好是 `~` 或以 `~/` 开头（Windows 上也认 `~\`）时把 `~` 换成 `home`，别的写法、没有 `home`、`home` 不是 UTF-8 都回 `None`；`LocalEnv::resolve` 开头用 `std::env::home_dir()` 调它，有结果就换好的文字走后面各步（包括 `path_problem`），错误里的 `path` 仍是模型写的原文。安全边界不变：换完以后照样过项目根目录和只读根的检查；`~别人的用户名/x` 不管，照旧当普通名字。不改参数 Schema、`prompts/tools/` 下的文件和测试用的 `MemEnv`。理由：模型的写法稍微偏一点，pi 能认我们不认；`~` 被当成相对路径时会在项目里建一个名叫 `~` 的目录还报成功，一出现就写错地方。卡 `P1-X41`。

**恢复的清单（CF7、CF8、CF9）**

CF7 owner 最初要的 9 样 → 落在哪一步（9 样都找到了，出处：合并清单第 1 条，第十四问）：

| owner 最初要的 | 落在哪 |
|---|---|
| 每账户一台 VM | 22b |
| 触发和心跳 | 17 |
| 挂起 + 手机批准 | 22a。缩水：Phase 3 只做到另一台设备上用命令行批准，手机界面在 Phase 4 |
| 双层记忆 | 18 |
| 凭证代理（保险箱，库） | 20 |
| 写代码批量调工具 | 先不做，留位置。约束：脚本里每一次调工具都照样过闸门、照样落盘；远程 MCP 接上后调用次数真的多了再做 |
| 动态专家图 | 19（主助手用子 agent 工具，新专家 = 新角色文件，由用户放进可信的层。缩水：助手自己不写角色，P3-2） |
| critic 循环 | 19（检查助手：一个只读的角色文件，主助手用 `agent` 工具叫它复核，结论只是意见；不是扩展，不强制，P3-2） |
| 自进化 playbook | 18（助手自己写 skill） |

CF8 明确不做、不会有的表、先写死、长大的顺序：
- 明确不做：
  - Runtime 上的泛型参数（接口一律用 trait 对象）。
  - 动态加载插件、宏生成名字表。
  - 自己抽象 async 运行时、actor 框架（就是一个任务加一个队列）。
  - 状态快照（重放 5MB 日志才 3.8ms；第 11 节列为“先不做、位置留好”）。
  - Phase 1 就上 SQLite。
  - 每个工具一个 crate。
  - 会话路径上加锁。
- 不会有的表（提过、不在 13 张里）：

| 表 | 现在 | 理由 |
|---|---|---|
| 工人、检查命令、通知渠道 | 归工厂 | 工厂方案里已经设计好 |
| 模型路由 | 不做 | 工厂方案暂缓（DF-2）；换模型是调用方的事 |
| 代码托管 | 不做 | 工厂已定只用 GitHub |
| 钩子命令 | 不做 | 工厂用不上 |
| 评测任务 | 是 `evals/` 目录 | 跑分脚本自己读，不进运行时 |
| 触发器种类 | 宿主里固定 3 种 | 外面来的新来源都走“进来的消息” |
| 触发器实例、账户 | 是数据，不是表 | 运行时建的，含个人内容，进加密的库；账户归控制面 |
| 凭证 | 在保险箱里 | 文件里只写它的名字 |

- 第二个实例出现前先写死：Phase 3 的通知渠道、记忆后端、虚拟机厂商、观测输出，各只有一个，到了加表的门槛（5.2：第二个真实实现、并且要在配置里按名字选；加表要写 ADR）再提成表。判断标准：名字表放“有哪些可用的东西”，由代码和文件定义；用户的数据不放。
- 长大的顺序：文件 → 进程 → 包 → 调用方 → 内核。

CF9 退路：
- 内核约 3 周过不了验收，就把 pi-durable 包在同样 7 个调用后面顶上。
- Rust 编译错误卡住头两周，就重新考虑语言。
- 退出 no_std、改成受限 std 的条件和做法见第 2 节（由架构师或 owner 定，执行模型不许自己退）。

## 20 未决项

- O1 仓库放哪、执行机放哪。CI、合并（乐观合并，X7）和 Bugbot 都按 GitHub 写；执行模型要一台能跑 cargo 的机器（X8）。仓库已定（个人名下的私有仓库，Pro 套餐）；执行机放哪要 owner 定，见下面问题 1；Phase 1 的跑道开工前要有，Phase 0 不用它（N141）。
- O2 CI 里的模型 key 和成绩表的花费。要 owner 批。
- O3 探路和 22b 的云上花费。要 owner 批。
- O4 Anchor 的 Q-G1-13（模型来源）。卡 22c。
- O5 本机不跑 cargo 的测试和构建（X8，规矩不变）。签名由 Phase 0 的 CI 验。
- O6 rust-pi 现有代码没看到。默认全部按 spec 从零写；要搬的话在第 5 步做，属可选（X19）。见下面问题 2。
- O7 Phase 0 由强模型做（X1）。之后的任务交给 pi 加便宜模型；标成 `strong` 的卡（哪几类见 SP3，张数和占比见 `docs/06-topology.md` 4.0 节）是否允许用更强的模型，见下面问题 3。
- O8 加密虚拟机和加密推理选哪家。等资料核实后在 ADR 里定。
- O9 DeepSeek 还有一件事没核实：上下文超长的报错长什么样（先用 `overflow_pattern` 兜）。试跑时确认（D6），见下面问题 3。原来一起列着的“一次回答能不能带多个工具调用”已经对着官方文档核实：能。
- O10 已定，见第 18 节：依赖按 phase 钉，Phase 3 的依赖由 P3-0 加并钉死；候选是 SQLite 的绑定（P3-9）、ed25519 签名（P3-14、P3-C）、zeroize、rmcp，到时候定版本。P0-1 不钉它们。
- O11 已定，见第 16 节 P0-1：四个包先各放一个占位（`Cargo.toml` 写全依赖，加空的 `lib.rs` 或只有 `fn main() {}` 的 `main.rs`；清单里声明了的两个自测文件也各放一个占位），P0-2 到 P0-4 再换成真内容；骨架卡不查文件归属。原来一并提的另一点也已定，见第 16 节表下的切法原则：spec 文件和它 include 的最后一个文件进同一个 PR（例如 include `model/kernel_model.py` 的 `02a-kernel-reference-model.md` 进 P0-5），所以 `spec_include.py --check` 从 P0-1 起就在 CI 里跑。
- O12 已定，见第 12 节 P2-A：`agent` 工具的 `effect` 报最低一档 `ReadOnly`，自带的权限档对它默认放行。
- O13 已定，见第 13 节 P3-12：泄露测试是第 20 步的检查。
- O14 已定，改过一次（第 19 节 N119）：三个系统从 Phase 0 起正式支持，Windows x64 不再是预览（D11、R0-5）；发布和安装见第 16 节 P0-6。M10 的钱也定了：每遍 CI 三个系统都跑，不设省掉 macOS 的开关（owner 12-13 定，第 15 节）。
- O15 已定，见第 17 节 `docs/04-spec/_generated/`：“输入 × 阶段”转移表和 evolve 表都由 `model/` 里的脚本生成，命令写在 `model/README.md`；引用图由 `tools/usegraph.py` 生成（`_generated/usegraph.json`，按骨架生成，Phase 1 起不再更新）。
- O16 Phase 3 记忆（P3-11）的细节，等 Anchor PRD 6.2 的摘录：相关度的算法；memory-keeper 读、写记忆的工具（哪里都还没定义：进工具表，还是由扩展 `memory` 交出）；谁往记忆表里写条目。相关度的算法第 18 步开工前由 owner 定，没定时用 `docs/04-spec/15-phase3.md` 12.1 节写的默认做法，不挡第 18 步；另外两件在 P3-0 开工前的复审里定（N134）。
- 给 owner 的三个问题在文件最后（第 21 节之后）。

## 21 对三条“过度设计”意见的结论（2026-12-10）

| 意见 | 结论 | 依据 |
|---|---|---|
| 内核去掉 `#![no_std]`，改成“允许 std，禁掉做 I/O 的库” | 不采纳 | 见第 2 节。带这个属性、依赖 serde 和 serde_json 的内核骨架编得过。本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。不许用 HashMap 本来就是要的（遍历顺序要固定）。 |
| 内核和运行时合成一个包 | 不采纳 | 见第 2 节。合并省掉的是一个 Cargo.toml；`Input`、`Effect` 是 `decide` 的签名，合不合都在。 |
| 跨进程钩子推后，Phase 1 只接标准 MCP | 采纳 | 见第 8 节。理由不是慢（本机一来一回是毫秒级，模型一次是秒级），是没人用、而且要自己定协议。 |

10 份评审里没有一份能推翻这三条结论；真正砍掉的是停放唤醒、标签处理、Windows 代码、token 预算、包、`Store::caps`。其中 Windows 代码后来恢复了：三个系统从 Phase 0 起正式支持（第 19 节 N119）。

## 给 owner 的三个问题

1. **仓库公开还是私有、放在哪。** 仓库已经建好：个人名下的私有仓库（Pro 套餐），下面的比较留作记录；还没定的是执行机放哪（Phase 1 的跑道要用；Phase 0 在 owner 的 Mac 上做，不用它）。整套流程是照 GitHub 写的（Actions、分支保护、Bugbot），执行模型在一台 Linux 云主机上跑 pi 和 cargo。几种选法的差别（全表在 `docs/05-runbook.md` 1.1 节）：
   - 公开：装机是一条命令；标准 runner 不收钱；要先定一个许可证。
   - 私有（现在按这个写）：装机是两条命令（先 `gh release download`，再 `install.sh --from <目录>`）；套餐要钱，CI 分钟超出套餐后按分钟收费（Linux $0.006、Windows $0.010、macOS $0.062）。Free 套餐的私有仓库没有分支保护，必过检查拦不住合并，不支持。
   - 合并：只走乐观合并（X7）：PR 的 CI 全绿就合，不在最新主干上再跑一遍，合并之后主干上跑一遍兜底；不用 merge queue，个人名下的仓库也没有这一项。每遍 CI 三个系统都跑。
   - 不管选哪种：发布包都没有签名；云主机和 Bugbot 另外收钱。不放 GitHub 的话，请说放哪，CI 和合并流程要跟着改。
2. **rust-pi 的现有代码搬不搬。** 本机没有这份代码，现在的默认是全部照 spec 从零写，一行不搬。要搬的话请给仓库地址，搬哪些文件会记在 `THIRD_PARTY.md` 里（第 16 节第 5 步，X19）。
3. **三笔钱批不批。**
   - 试跑：用 pi + DeepSeek 先做 2–3 张内核任务卡，几美元。用来确认任务卡的粒度够不够细、DeepSeek 的几处没核实的行为（`docs/00-assumptions.md`）、`no_std` 要不要退。
   - 更强的模型：标成 `strong` 的卡（内核的判定、驱动循环、模拟测试这些；张数和占比见 `docs/06-topology.md`）用比 DeepSeek 更强的模型做。
   - 真模型：真机对照那张卡（P1-S29，两家真实接口各跑几次，确认手写的样板流和几件没核实的事，录下真机的流）和每晚的真模型作业（仓库变量 `NIGHTLY_LIVE` 设成 `true` 才跑）。门槛 G1 里“对 pi 的成绩表”那一项要这个开关开着才有数据：不批的话这一项过不了，G1 的其余各项照常验。
   - 加起来大概多少：估算在 `docs/05-runbook.md` 1.5。Phase 1 约 $300–1200，差得最多的是 strong 卡用哪个模型；不含执行机、Bugbot 和每晚的真模型作业。固定的大头是 CI，约 $200–500，其中六成以上是 macOS。

另有几处要 owner 自己填，不是问题：`.github/CODEOWNERS` 里的 `OWNER_GITHUB_USERNAME`；仓库根的 `LICENSE`（公开才需要）；`install/README.md` 里的 `OWNER/REPO`（换成仓库名，README 里的安装命令要照抄；在 P0-G06 的 PR 里换）。`install/install.sh`、`install/install.ps1` 源码里的占位留着，发布作业用 `$GITHUB_REPOSITORY` 替换；`release.yml` 里的 `OWNER/REPO` 是替换和检查用的匹配串，不许改。
