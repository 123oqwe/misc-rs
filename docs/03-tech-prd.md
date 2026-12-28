# OpenAgent 技术 PRD

> 停止更新：这是一期的执行 PRD，历史档案。1.5 的产品要求看 `docs/01-product-prd.md`。

> 2026-12-10。读者：owner、以后的执行模型。
> 决定的来源只有架构总览 `docs/02-architecture.md`（下称“基线”）。本文件不做新的决定。P0-1 合并之后本文件是那时的快照，不再跟着改；之后的改动只在基线第 19 节和新的 ADR 里（基线第 16 节 SP2）。文件之间不一致时，以 `docs/02-architecture.md` 第 16 节 SP2 的权威顺序为准：骨架源码 > 向量和 golden 日志 > 参考模型 > spec > 任务卡 > ADR > 架构总览 > 技术 PRD（本文件排最后）。
> 出处写法：`§n` = `docs/02-architecture.md` 第 n 节；`3.7` 这类 = 它的小节；`T5`、`R14`、`G6`、`N44` 等 = 它里面的条目编号；`ADR-00nn` = `docs/03-adr/` 下同编号的文件；spec 写文件名加锚点。评审写成“评审 名字 条目”：设计阶段 10 份评审的条目编号，评审不进仓库，结论已落进 §19。
> 编号撞车的规矩照基线开头的图例：门槛写“门 G0–G3”，名字表和安全条目写“G1–G16”；验收写 A1–A8；总原则写“总原则 1–5”（§0）。

---

## 0 一页结论

### 0.1 这是什么
- Rust 写的可持久 agent harness。一份**结构只追加**的事件日志是唯一真相（§0、3.11）。
- 内核只做决定：不碰文件、网络、时钟、进程（§0、§2）。运行时只管执行。别的全是接口的实现或调用方（§0）。
- 四个数不变：11 种事件、6 个接口、13 张表、7 个调用（§0 总原则 4）。“13 张表”是 Phase 0–2 的数，不是上限；加表有门槛（5.2）。
- 内核只有两种“停”：被停下（调用方、预算、出错）和等批准。所有异步的东西都以“进来一条消息”的形式回来（§3 开头、总原则 2）。

### 0.2 每个 phase 做完是什么水平（§0 表）

| Phase | 做完是什么 | 谁用 | 出口 |
|---|---|---|---|
| 0 地基 | 仓库、约定成文、全部模块的存根和签名、测试资产（向量、运行器；主干上没有红的测试）、CI、三个系统上都能装上的发布包（仓库公开时一条命令，私有时两条；只有 `--version`、`--help`、`doctor` 能用，R0-5）；6 个串行小 PR（X1）。做完的水平：能装、能自检，还不能对话（对话、`list`、`sessions` 打印一行固定英文、退出码 1，§7） | 写代码的 agent | 门 G0，发 `v0.0.1` |
| 1 内核 + 默认扩展 | 命令行里能干活的小 harness：能停、能等批准、崩了接着跑 | 人、脚本 | 门 G1，版本改成 `0.1.0`、打 `v0.1.0`，不冻结 |
| 2 编程 agent | 加搜索工具、子 agent、角色、命令、包；能当工厂的一家工人（发布和安装 Phase 0 起就有，这一段经同一条路发 `0.2.x`） | 工厂、人 | 门 G2，打 `v0.2.0` |
| 3 个人常驻 agent | 常驻宿主、触发、记忆、主助手和检查助手、保险箱、沙箱、加密虚拟机 | 一个账户 | 门 G3，过了冻结 v1.0（版本改成 `1.0.0`、打 `v1.0.0`；Phase 3 期间是 `0.3.x`） |

### 0.3 相对 v1.1 改了什么（逐条，§19 N39–N141、§21、§19“恢复的清单”）

撤回、缩水、改了用户定过的：

| 编号 | 类别 | 改了什么 | 理由（出处） |
|---|---|---|---|
| N39 | 撤回 | 停放和唤醒整块撤回：R1-16、T8、`Suspended{Wait}`、`Resumed{Signal}`、`Resume{Signal}`、`ToolDone::Park`、`Exec{Wake}`、`Attempt`、`Tool::cancel`、`--signal`、退出码 3、对外状态 `Suspended(Wait)` | Phase 1 没有工具用它；评审里 2 个卡死、7 个高危出在它和父子会话的接线上；三件事都有更简单的做法（总原则 2） |
| N40 | 缩水 | 内核不藏状态；阶段 8 → 6（去掉 `Preparing`、`Gating`、`draining`）；调用状态 5 → 3；effect 回报带 epoch | 重放的状态和在跑的对不上（评审 kernel-model F1–F3，kernel-read F4） |
| N41 | 改 | `AssistantMessage.upto`；`CallModel{upto}`；VW4 改写 | 调模型期间来的消息排到了回答前面（kernel-read F3，kernel-model F5） |
| N42 | 改 | 每一波都过闸门；没有“已放行”状态 | 第二波永远不开（kernel-model F2，kernel-read F4） |
| N43 | 撤回 | 删掉 MaxTokens 特例 | 截断的调用没有结果，破 I9，下一次调模型 400（kernel-read F5，kernel-model F6） |
| N44 | 改 | 压缩切点由内核给（`cuts`）：只切在一批收尾处或不带调用的回答处，且前面没有模型没看过的消息 | 切进一批中间留下孤儿结果，永久 400（kernel-read F6，kernel-model F10） |
| N45 | 加 | `PrepareFailed` 输入；`FailClass` 加 `Prepare` | 钩子 1 和压缩器出错没有对应输入（kernel-read F8，kernel-model F13） |
| N46 | 改 | `Graceful` 不作废在途的事；`Now` 把没开始的记 `Skipped`；空闲和等批准时拒绝；没有“收尾中” | `draining` 清不掉，`Continue` 永远被拒（kernel-read F2、F11） |
| N47 | 缩水 | 预算只剩步数和花费、绝对值；`Ended` 没有 `Fatal`；没有 `Abort{Call}` | token 预算没有入口（overeng OE7）；`Fatal` 没规则产生（OE2）；`Abort{Call}` 没人发（kernel-model F14） |
| N48 | 恢复 | 截断函数放回内核包（撤回 N35） | 恢复用户 12-09 定的“截断放进内核”（carry-forward CF13） |
| N49 | 缩水 | 内容块按会话放、不共用、不自动清理、不带标签 | 共用时标签互相覆盖、按标签擦会擦到别的会话（OE4）；按会话放没有竞争（consumers C6）；“删会话时清内容块”指向不存在的操作（OE12） |
| N50 | 缩水 | 不可信层只能加新名字 | 仓库里一份同名条目就能盖掉可信层（security F2） |
| N51 | 恢复 + 加 | `SessionStarted.root`；调用方可指定会话编号 | 12-09 定的“项目路径记在第一条事件里”在 v1.1 丢了（CF3）；`-p` 重试会新开会话（kernel-read F13，consumers C9） |
| N52 | 缩水 | `Tool` 去掉 `attempt`、`cancel`；`HookCtx` 没有运行时句柄；句柄没有批准 | 只为停放服务；钩子调 `send` 会互相等死（R4）；批准只由调用方给（R3） |
| N53 | 改 | MCP 客户端和 SSE 解析自己写；不用 rmcp、eventsource-stream | 执行模型不熟 rmcp 新接口，且要走 Env 起进程（D4）；SSE 要单条大小上限（D3） |
| N54 | 替代 | 子 agent 同步内联（P2-A）；定时和后台走 `Inbound`（P3-A） | 替代停放和唤醒；Phase 1–2 没有定时（CF12） |
| N55 | 改了用户定过的 | Phase 0 从“一个 PR”改成 5 个串行小 PR；测试资产由强模型和参考模型出（后来由 N119 改成 6 个，第 6 个是发布和安装） | 一个 PR 几千行；用户要 PR 小、按依赖叠（X1） |
| N56 | 改了用户定过的 | 文档从“2 份 spec”改成“技术 PRD + ADR + spec + 任务和拓扑” | owner 12-10 明确要这几样；改了第十三问 owner 回过 OK 的“规格只要 2 份” |
| N57 | 缩水 | Phase 1 不支持 Windows，只要求能编过（后来由 N119 作废：三个系统从 Phase 0 起正式支持，每个 PR 三个系统都跑全套测试） | Windows 专用代码不测，路径归一不执行，能绕过 deny 规则（OE3） |
| N58 | 保留 | `edited_args`（Phase 1 命令行不开口子）；钩子 3；交互模式；`labels` 字段 | OE8、OE11、OE10、OE4 |
| N59 | 改名 | 3.2 的“内核做决定不读内容”从 K1 改叫 K0 | 和 3.7 的 K1–K4 重名 |
| N60 | 改名 + 保留 | `wire.rs` 留在内核；`types.rs` 按种类拆文件；`budget.rs` 并进 `decide/common.rs` | 上一稿第 17 节漏了 `wire.rs`；两处是改名不是丢 |
| N61 | 撤回 | Phase 3 去掉 `wait` 工具 | 只为停放存在；助手要“到点再来”改用 `schedule` 工具（P3-3） |
| N62 | 挪后 | `--pack` 挪到 Phase 2 | 包整块推到 Phase 2（G9） |
| N63 | 恢复 + 加 | `docs/00-direction.md`、`docs/00-assumptions.md` 恢复，内容恢复 v1.1 的条目；新加 `docs/02-architecture.md`（基线终稿原样拷入），都标 `[P0-1]` | 上一稿的文档清单漏列，不是有意去掉 |
| N64 | 缩水 | 原候选依赖 tracing 不在定稿里 | 第 18 节定稿清单没列；要用在 ADR 里加 |
| N65 | 撤回 | 说明文件（instructions 扩展）不支持 `@import` | AGENTS.md 的标准里没有；更早的方案写过“`@import` 防循环” |
| N66 | 改 | R1-11 的“无人值守时 ask 按 deny”改成权限档里的键 `ask = "suspend" \| "deny"`，默认 `suspend`；`-p` 遇到 `Ask` 一律停下、退出码 2；工厂用 `ask = "deny"` 的权限档；不加命令行开关 | 和 A3 的“等批准退出码 2、再 `--approve`”矛盾（consumers C8） |
| N67 | 改了用户定过的 | R0-4 和门 G0：v1.1 是“rust-pi 已写的模型调用和 4 个工具搬进 agent-std，原有测试照过”；现在默认按 spec 从零写，要搬在第 5 步、可选；门 G0 不依赖 rust-pi | 本机没有 rust-pi 的代码（CF15、X19） |
| N68 | 改 | Phase 0 五个 PR 的切法定成四条原则（§16 表下）：spec 不再全在 P0-1，按它 include 的文件分进 P0-1 到 P0-5；`check_elision.py`、`spec_include.py`、`usegraph.py` 从 P0-4 挪到 P0-1；`docs/06-topology.md` 从 P0-1 挪到 P0-4（任务卡、读任务卡的脚本和生成的四样后来由 N115 改到 P0-5） | P0-1 的 spec 会 include 到 P0-5 才有的文件，`spec_include.py --check` 没法从 P0-1 起跑；每个 PR 合并后主干要全绿（关掉 O11） |
| N69 | 撤回 | 设备批准的签名盖设备发来的那段字节本身，不再签“规范 JSON”；宿主先验签、再解析、再核对（P3-14） | 两边不需要各自重新序列化出同样的字节 |
| N70 | 改 | 闸门执行器按四步算（R11）：钩子 2 汇总是 `Ask`、调用在 `approved` 里就按放行，不管是哪个扩展问的；出现 `Deny` 就不再往后调；钩子不知道调用是否已批准 | 批准回答的是这个调用的所有 `Ask`，否则一个总是答 `Ask` 的扩展会让批准永远过不去 |
| N71 | 改 | no_std 的退出条件（§2）：同一类由 no_std 引起的编译错误，让便宜模型在 3 张以上的内核任务卡上各失败 2 次以上；由架构师或 owner 定，执行模型不许自己退；退的做法写明 | 原来的条件（一个文件多出 3 次编译往返）没写清 |
| N72 | 改 | 控制面只转发字节，不依赖内核；只需要内核收发类型的是远程客户端（远程命令行、各种前端、别的 harness 的适配层） | 控制面用不到内核的类型 |
| N73 | 改 | 接口里的出口不再是 `&dyn`：Provider 的增量出口按值放进 `ModelRequest`；`Env::exec` 的输出出口是具体类型、按值传（4.1、R1） | `&dyn` 出口要不要 `Send + Sync` 原来没写清 |
| N74 | 改 | 总原则 4 的“13 张表”是 Phase 0–2 的数，不是上限；加表有门槛（5.2） | 原来“四个数不变”和 CF8 的“出现第二个再提成表”说法打架 |
| N75 | 改 | MCP 握手只有对方回 `-32601` 或探测超时（3 秒）才退回 `initialize`；新规范自己定义的错误、服务起不来、握手超时都算装配失败，会话不开始（第 8 节 D4）（“只认 `-32601`”后来由 N120 改成照官方规范的兼容性条款：对方回的不是新规范定义的错误，不论哪个码，就退回） | 用户配了的服务器悄悄缺席，模型的行为会不一样而没人知道 |
| N76 | 改 | 给模型看的固定句子一律英文，逐字写在 spec 里（3.8）；VW8 那句改成 `[The approver changed the arguments to: <json>]` | 这些句子要逐字写进 spec、测试逐字比 |
| N77 | 改 | 依赖和工具链以骨架的文件为准（§18）：工具链钉 1.100.1；serde、serde_json、tokio 的特性以 `Cargo.toml` 为准；Phase 2 的依赖只在 ADR-0022 里记成候选；cargo-nextest、cargo-deny 的版本在 `ci.yml` 里钉死 | 原来写的“钉 GitHub runner 当时的 stable”没写清 |
| N78 | 加 | 擦除和收回对重放、视图、golden 的影响写明（3.11、I7、P3-9）：不加新的事件种类，也不加“内容被收回”的占位事件；视图是日志的纯函数，擦过的内容在视图里是占位话，I7 不加例外；派生内容按 P3-10 重做；擦除的审计记在宿主自己的库里，不进会话日志 | 状态不依赖内容（I6），重放的结果和擦之前完全一样；“内容没了”的记号就是 `Gone` 块 |
| N79 | 加 | 现成网关和故障切换说全（5.7 D8、STD1、§18）：OpenRouter、LiteLLM 代理、Bifrost 这类网关算第一档，只写配置；同一条目内只对 `Transient`、`Overloaded` 重试；跨条目的路由和故障切换 harness 不做 | 会话中途换厂商会丢思考块和缓存，自动切换等于悄悄降质量；要的话外面放网关，或者以后加一个按顺序试几个条目的 Provider，不动内核 |
| N80 | 改 | 入口文件（`lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、各包的 `Cargo.toml`）骨架阶段就是最终内容，之后冻结；要补函数体的代码放到同目录的具名文件。§17 入口文件的标签一律 `[P0-n]`（Phase 3 的标 `[P3-0]`），原来和别的文件挤在一个 `[P0-n→k]` 组里的 `mod.rs`、`main.rs` 拆出来单列（X2） | 原来 `mod.rs` 既冻结、又标着“第 k 步写实现”，两句话矛盾 |
| N81 | 改 | Phase 3 各步的依赖补全（P3-H、§16 Phase 3 的表）：原来只写了 18、19 依赖第 11 步，22b 依赖第 13 步；现在每一步都写了：19 等 17，21 等 20，22c 等 22b，23 等 17–21 和 22a，其余等 16 | 原来只列了 3 条，排不出 16 之后哪些步能并行 |
| N82 | 改 | 技术 PRD 里表示优先级写“必须 / 应该 / 可以”，不用 “P0/P1”（§0 编号说明） | 和 Phase 0 的 PR 编号 P0-1 撞名 |
| N83 | 撤回 | `ToolStarted.grant` 不再带批准序号：`by` 改成 `Rule \| Approval`，`Approval` 不带 `of`；两种情况 `reason` 都取 `Gated` 里这个调用的 `Allow{reason}`；闸门执行器第 3 步把 `Ask` 当 `Allow` 时，`reason` 填原来那次 `Ask` 的理由串（3.3、T5、R11；第 3 步的取法后来按 N110 改成“这一次钩子汇总出的”）。原来是 `Approval{of}`，`of` 是那条 `Suspended` 的 seq | 状态里的 `approved` 只有调用编号，为了把 `of` 抄进事件而往状态里再存一份，是把日志里已有的信息存两遍；是哪一次批准，从日志里的 `Resumed{Approval{of, decisions}}` 看 |
| N84 | 改 | 状态里不放出错文字（3.3、3.6、I6、R15、RT7）：新类型 `StopCause = Cancelled \| Crashed \| Failed{class}`，`StopWhy::Interrupted` 带它；对外状态改成 `Interrupted{cause: StopCause, of}`，`of = state.epoch`；事件里的 `InterruptCause` 不变；`Settled` 不再带出错文字，要的话用 `subscribe(of)` 取那条事件。原来对外状态的 `cause` 是完整的 `InterruptCause`（带 `message`） | 擦除是原地换内容，状态里留着出错文字，正在跑的会话内存里的状态就会和重放出来的不一样；I6 因此不留例外 |
| N85 | 改 | 用量不丢（T2、T2b、T9、T16、新规则 U、新不变量 I14、R7、R10、R21）：`PrepareFailed` 加 `usage`；T2 先落 `Usage`，切点不合法、强制压缩却没带结果，都直接落 `Suspended{Interrupted{Failed}}`（`message` 是固定的英文），注入的消息和压缩结果丢掉；作废的、过期的回报带用量时按 U 照样记用量（只落一条 `Usage`）。不变量从 13 条变 14 条（“13 张表”不变）。原来 T2 先落 `Compacted` 再判切点，切点不合法“按 `PrepareFailed` 处理”；过期回报一律拒绝，用量跟着丢 | 预算是安全上限，少记就会超支；子会话的预算也按父会话已花的算 |
| N86 | 改 | 系统自己写进事件的文字一律英文，逐字写在 spec（3.8、T2）：内核写的 T2 两句、运行时写的 VW8 那句。VW8 那句定在落盘前写进 `ToolDone` 的内容最前面，不管结果是什么；内核自己造的结果不加（`Unknown` 加在哪，后来按 N109 补全） | 原来没定写入时机；在视图里造句子，视图就不再只借用日志 |
| N87 | 加 | 非 `Ok` 的工具结果发给模型时加一行固定的英文（4.5 第 4 步、VW6）：`Denied`、`Skipped`、`Unknown` 各一句，`Error` 不加；不落盘；协议里有 `is_error` 的，这四种状态都置真 | 内核自己造的 `Skipped`、`Unknown` 内容是空的，模型不知道发生了什么；`Unknown` 要提醒别盲目重试；不落盘，以后改措辞不动日志 |
| N88 | 改 | 参考模型定下的其余做法写进内核规则（K3、K4、T5、T6、T7、T11、T13、T14、T16、3.6 的 evolve 表、内核自己造的结果的内容、VW4、I13、R10）：两种预算都超报 `Steps`；拒绝原因的检查顺序；“正好覆盖”的意思；都按批里的顺序处理；I13 的好状态和被截住的状态的抽样检查；被中止的模型调用也可以回 `ModelDone`。原来 VW4 写“参考模型和这条不一致的，改参考模型”，现在写明两种写法排出来一样、不用改实现；R10 原来只写模型回 `ModelFailed{Cancelled}` | 参考模型穷举时把原来没写清的地方各定了一种做法，照它写，spec、向量和 Rust 实现才对得上 |
| N89 | 改 | 冻结的文件里没有要补的函数体，范围从入口文件扩大到所有冻结的文件；`traits.rs` 只留 6 个 trait 和纯数据类型，带函数体的具体类型挪到新文件 `agent-runtime/src/handles.rs`；CI 从 P0-5 起查冻结文件里没有 `todo!()`、`unimplemented!()`；仓库里的文件不引用别处决定记录的编号和仓库外的目录（X2、M9、R1、§17） | 冻结文件里留着 `todo!()`，补它的卡就得改冻结文件；仓库里的文件要不靠仓库外的东西也能读懂 |
| N90 | 改 | 出口的语义（R1）：`DeltaSink`、`ProgressSink` 可以丢；`OutputSink` 不丢、满了就等，公开构造函数 `OutputSink::channel(capacity) -> (OutputSink, OutputReceiver)`，bash 工具自己把片段转给 `ProgressSink`。原来只写了“进度可以丢，事件不能丢”，没说进程输出 | MCP 走 stdio，一个字节都不能丢；界面上的进度丢几条没关系 |
| N91 | 改 | 运行时几处签名（4.1、4.2、R2、R7、R11、R21、STD6、G6、P2-A）：`AskMode` 定义在 agent-runtime，`SessionConfig.ask`、`Overrides.ask` 不记在日志里，闸门执行器第 4 步读它；`send`、`resume`、`cancel` 返回 `CallError = Rejected(Reject) \| Failed(RuntimeError)`；`CompactCtx` 加 `model: ModelCaller`；`SessionMeta` 带 `id`、`started_at_ms`、`root`；运行时 `Custom` 原来没定名的那种定为 `model_switch`；`add_usage` 可以调多次，加总成一条；骨架作者定的一批形状以骨架为准。原来 R11 第 4 步读权限档的 `ask` 键；`send` 等原来返回 `Reject` | 闸门执行器在 agent-runtime 里，读不到 agent-std 的权限档；钩子 3 在 `send` 上失败、会话已停这类错不是内核拒绝，原来的返回类型装不下 |
| N92 | 加 | 配置里原来没定的键（5.5、5.3 第 6 条）：顶层 `model`、`profile`；`[trust] projects`（只读全局层，按真实路径整项相等来比）；MCP 服务写在 `config.toml` 的 `[mcp.<名字>]` 里，不另设 `mcp.json`；握手超时不设键 | 通行的 `mcpServers` 格式把密钥明文写在文件里，和“配置里只写环境变量名”的做法冲突 |
| N93 | 加 | 命令行（§7）：`--max-cost` 是十进制的货币单位、精确换成百万分之一、最多 6 位小数；`--max-steps` 是整数；加 `--debug`，诊断只写 stderr，不改 stdout 和退出码；`--approve`、`--reject` 对那次停下的全部调用生效，只批原参数 | §11 已经把 `--debug` 列为观测手段，§7 的参数表漏了它 |
| N94 | 改 | Phase 1 的外部依赖加 `globset`、`regex`、`unicode-normalization`，只给 agent-std；不加 YAML 库，`SKILL.md` 开头手写解析一个子集；G7 的不分大小写用标准库的 `to_lowercase`，先 NFC 再转小写；`[workspace.dependencies]` 去掉 grep-searcher、grep-regex、grep-matcher、ignore、similar（§18、5.6、G8、STD5、P2-0、P2-1）。`globset` 原来是 Phase 2 的候选，现在 Phase 1 就用 | 拒绝规则是安全边界，通配匹配用久经使用的库，不手写；`regex` 和 `globset` 底下是同一批包，多一个几乎不加编译量 |
| N95 | 改 | Phase 3 的候选依赖不钉版本：`zeroize` 的 1.9.2 去掉，写“P3-0 定”（§18、P3-12、O10） | 和别的 Phase 3 候选一致；原来一处钉了版本、一处写“到时候定版本”，两处打架 |
| N96 | 加 | 测试不用固定端口：要监听的测试一律绑 `127.0.0.1:0`，由系统分配（§15、X13、spec `16-ci-and-gates.md`） | 8 条跑道在同一台机器上并行跑测试，固定端口会撞 |
| N97 | 加 | 评估过、现在不采用的 7 样工具（OpenSpec / Spec Kit、Buf + oasdiff、Nx / just、Tree-sitter 符号检查、写前钩子、SQLite 状态库 + flock、AOCI-CODE），记进 ADR-0024 的“考虑过的做法”，各带“什么时候再看”（§18） | owner 12-10 问过；每样的理由写在 §18 的表里 |
| N98 | 加 | 骨架期间“依赖还没用上”的警告（X15、门 G1、M9、X25）：不删依赖；根 `Cargo.toml` 的 `[workspace.lints.cargo]` 写 `unused_dependencies = "allow"`，每个 phase 的骨架 PR 加上、那个 phase 的门去掉，`check_rails.sh` 在门上查它不在了；钉死的 cargo 不认这张表就在桩文件里写一行真实的引用 | 本机第一次完整编译是 0 个错误、16 条警告，全是 cargo 对清单报的“依赖还没用上”；`Cargo.toml` 在骨架阶段就是最终内容，和 `#[allow(dead_code, reason = "骨架")]` 是同一个做法 |
| N99 | 改 | 更正 N89 的范围：内核的 `codec.rs` 和 `decide/mod.rs` 不是要补的文件，P0-2 写完整、冻结；`state.rs` 的 `owed()`、`resting()` 在骨架里写成真的（X2） | `codec_roundtrip` 在 Phase 0 要绿，分派和规则 U 在骨架阶段已经写完整 |
| N100 | 改 | PRD 五例里内核能测的四例（PROOF-02、AUTH-07、TASK-08、9.4）的数据定在一个文件 `vectors/prd.json`，每例至少一条；SAFE-03 是运行时的测试。§17 原来的 `vectors/prd_<例>.json` 换成 `vectors/prd.json` | 上一稿的文件名没有对应的数据；外形和别的 decide 向量文件一样，`run_decide_vectors("prd.json")` 直接能跑 |
| N101 | 改 | 更正 N90 的名字：`OutputSink::channel` 返回 `(OutputSink, OutputReceiver)`；`OutputStream`（`Stdout \| Stderr`）保留，只表示是哪一路输出（R1） | 骨架里早就有 `OutputStream` 这个枚举，接收端再叫这个名字会撞 |
| N102 | 改 | 仓库文件里能引用哪些编号说准（X2）：只能引用基线开头编号表里有的编号和基线的节号；不在编号表里的别处编号换成基线的节号或对应编号，查不到就删掉那个引用（范围后来由 N113 说准） | 上一稿只说了“不引用别处的编号”，没说能引用什么 |
| N103 | 改 | 出口类型、测试假件、Store 套件、假模型服务器在交付的骨架里就是真实现、冻结、不归卡：`handles.rs`、`agent-runtime/src/testkit/` 全部（含新文件 `ctx.rs`、`store_suite.rs`）、`agent-std/src/testkit/fake_server.rs`，各配一份自测（X2、R19、D9、SP3、SP4、§16 P0-3 到 P0-5、§17）。原来 `handles.rs` 标 `[P0-3→3]`、`store_suite.rs` 标 `[P0-5]`、`fake_server.rs` 标 `[P0-4→5]`，由“Phase 0 的 PR 补”函数体；现在 Phase 0 的 PR 不新写带逻辑的代码，要补的只剩配置和说明类文件（“要补的只剩配置和说明类文件”后来由 N115 改成没有要补的文件）。这些真实现本机只编译过，没有运行过（这是当时的情况；后来 `testkit_selfcheck`、`fake_server_selfcheck` 在本机运行过、全过，以第 8 节开头那一句为准，N122） | 骨架卡没有两段式提交，被依赖最多的代码会在没有测试的情况下写出来；`handles.rs` 要是归卡，几乎每张卡的测试都得等它；守住“测试经 testkit 造出来的东西不会走到 `todo!()`”，`needs_real` 就永远不用写 testkit 和 `handles.rs` |
| N104 | 改 | 模拟测试的数据和 SSE 样板（M2、M3、§16 P0-5 和第 5 步、§17、SP1、SP3）：模拟测试的生成器改成参考模型产出的数据——P0-5 给 `vectors/random.json`（参考模型从随机运行里抽出的深层的步，至少 200 条），`tests/sim.rs`（第 2 步，`strong`）自带固定种子的生成器；SSE 样板从“录音”改成数据文件 `crates/agent-std/tests/data/sse/doc_<名字>.sse` 和 `.json`，照官方文档手写，标明不是真机录制，真机录制在第 5 步加文件。原来写“生成器由 P0-5 给”“SSE 录音” | 数据由参考模型给，执行模型改不了、也削弱不了，不用另写一份没运行过的 Rust 生成器；真机录制要花钱，要 owner 批准 |
| N105 | 改 | 这一轮在本机做过的编译检查有三种跑法：`check`（整个工作区、全部目标）、`bin`（只查 agent-cli 的可执行文件这条链，`testkit` 关着）、`OVERLAY_DIR`（盖上试做的代码再查）；骨架定稿的标准是 `check` 和 `bin` 都 0 个错误、0 条警告。这是对 X8 的一次例外，经 owner 同意，X8 本身不变（§15） | 只查全部目标时，测试依赖会把 `testkit` 特性带上，抓不到“只因为测试把特性带上了才编得过”的代码 |
| N106 | 改 | 骨架对齐时收下的偏离（R1、4.4、R16、R19、RT1、STD1、3.8、§7、§18、§17）：`Env` 四个默认方法的函数体放在 `env_default.rs`（归卡）；`OutputSink::output` 是 `async`、参数 `Vec<u8>`；`assemble()` 多一个参数 `ext_config`，testkit 的 `compact_ctx` 多一个 `model`；构造运行时另有一样可选的诊断出口 `Diagnostics`，`--debug` 给它一个写 stderr 的实现；重试时运行时写诊断、发一条固定英文的 `Progress::Warning`；命令行提示词只有短参数 `-p`；工具链写明 `rust-version = "1.95"` 管到哪；新文件 `env_default.rs`、`ctx.rs`、`config/loader.rs`、`registration.rs`、`run.rs` 进 §17，除 `ctx.rs` 外都归卡（`env_default.rs` 和 `rust-version = "1.95"` 后来由 N122 改了：`Env` 没有默认实现、不再有这个文件；`rust-version = "1.100"`） | 骨架作者完整编译（`check` 0 个错误、0 条警告）时报上来的；诊断出口和时钟、编号生成器、秘密来源同类，不进名字表，“6 个接口”不变；重试的提示让各种前端不开 `--debug` 也看得到“在重试” |
| N107 | 改 | “本机做过什么”那句整句换掉（§15、SP4、§18、§21，原句见第 8 节开头）：原来写本机用 1.95、std 和 cli 去掉了没缓存的依赖，完整依赖第一次编译在 P0-1 的 CI 上；现在本机这一轮用完整依赖编过了：用钉死的 1.100.1 和完整依赖、锁文件把整个工作区的全部目标编过（0 个错误、0 条警告），内核和运行时另在 1.95 上编过 | 本机后来做了完整编译，原来那句已经不对；测试一次都没跑过，这一点不变 |
| N108 | 改 | VW4 的写法：“排在 seq 为 `end(A)` 的那一项之后”改成“排在 A 整块的后面”，附例子（3.8）；实现不用改 | 结果按调用顺序排（VW3），不按 seq；照原来的字面读，结果乱序回来、区间里又有 `Inbound` 时会把 A 的结果拆开，违反 VW3 和 I9。参考模型的自查对 3000 次随机运行里的 37320 个（日志，upto）：字面读法有 367 处和模型不同，按“整块之后”读 0 处不同 |
| N109 | 改 | VW8 那一句对 `Unknown` 怎么加、哪些结果不加（3.8）：`Unknown{note}` 没有内容字段，加在 `note` 最前面；内核自己造的结果不加，并把这个缺口写明。原来只写“不管结果是什么”，没说 `Unknown` 加在哪。没有改成由内核统一写：那要把参数放进状态 | 参考模型发现原来的写法在 `Unknown` 上做不到 |
| N110 | 改 | 闸门第 3 步的 `reason` 填这一次钩子汇总出的 `Ask` 理由串（R11）。原来写“原来那次 `Ask` 的理由串”（N83 的写法），没说从哪里取 | 钩子 2 能重复调用、结果一样，不用去日志里找 |
| N111 | 改 | I13 改写：停稳分好状态和被叫停的状态两类，被叫停的再给一个 `Resume{Continue}` 能到好状态（3.10）。原来写“没有 Cancel、没有崩溃时都能走到好状态”，没说被叫停之后的状态算什么 | 抽样检查里约四分之一的状态是被叫停的，它们不靠调用方的输入走不到好状态，这是设计本意，不是卡死 |
| N112 | 改 | 仓库按私有处理：`LICENSE` 等公开时再加，不属于 P0-1；四个包的清单写 `publish = false`（§16、§17）。原来 P0-1 的清单和目录里有 `LICENSE` | 用哪种许可证、公不公开是 owner 的决定，现在没定；不发布的包先标明，免得误发 |
| N113 | 改 | N102 的范围说准：给执行模型看的文件（spec、任务卡、`AGENTS.md`、runbook、脚本、源码注释）只引用编号表里的编号和节号；给人看的设计文档（基线、PRD、ADR）另外可以引用评审编号和 Anchor 产品 PRD 的问题编号 | 评审编号是“这条为什么改”的证据指针，删掉会丢来历；执行模型不读这三份文档 |
| N114 | 改 | I10 加严：停下之后四种干活的 effect（`Prepare`、`CallModel`、`Gate`、`Exec`）都不许再发，`Abort` 不算（3.10）。原来只管 `Exec` 和 `CallModel`；规则没改，只是把不变量写全 | 停下之后再发 `Prepare` 可能触发一次要花钱的压缩，再发 `Gate` 会重跑钩子；参考模型按新写法重跑穷举和随机运行，0 处违规 |
| N115 | 改 | Phase 0 的切法两处改动（§16）：任务卡、冻结清单、读任务卡的脚本（`plan.py`、`check_paths.py`、`check_tdd.py`、`lane.sh`）和 `plan.py write` 生成的四样（后来由 N122 减成一样：只生成 `docs/06-topology.md` 里的生成块）从 P0-4 改到 P0-5，对应的四项检查从 P0-5 起跑；各 PR 用 `plan.py slice` 从交付的目录里切，不手工拷，Phase 0 的卡没有要补的文件；`plan.py check` 也查点开头目录（`.github/`、`.cursor/`） | 任务卡引用的向量、生成文件里的文件总数要等 P0-5 的文件到齐；手工拷几十条 glob 是没必要的出错机会 |
| N116 | 加 | clippy 报的“类型形状”类问题：冻结的公开类型不为过 lint 改形状，带理由地 `allow`（`Update` 的 `large_enum_variant`）；`result_large_err` 在工作区 lint 表里整体放行；真毛病改代码；`16-ci-and-gates.md` 列例外表（X15、M9） | 装箱只会让每条事件多一次分配；`ModelError` 至少 160 字节，执行模型写模型接入时会一再撞上 |
| N117 | 加 | 测试目标和 `testkit` 特性的规矩（用到 testkit 的测试目标写 `required-features`，不许整文件 `cfg`）；`Table` 的三个只读方法在骨架里就是真的；`handles.rs` 补上 `DeltaReceiver`、`ProgressReceiver`、`RuntimeHandle`（R1、R19、§16） | 冻结的自测不该让不带 feature 的 `cargo test -p <包>` 编不过；整文件 `cfg` 会让忘带 feature 的命令跑 0 个测试还显示通过 |
| N118 | 改 | 钩子 2、3、4 返回 `Result`；“出错”是返回 `Err`、panic、超时三种；运行时调用外来代码的每一处都接住 panic，构建配置不许设 `panic = "abort"`；调用 `append` 前必须拿着 `WriterLock`；会话编号收窄成 `[a-z0-9][a-z0-9_-]{0,63}`；共用小函数 `guarded()`（`guard.rs`，交付时就是真实现）；testkit 加 `fake_tool.rs`，带脚本的假件都有 `remaining()`；Store 套件在多线程运行时里跑（4.1、R7、R10、R13、R19、G12） | 有意的失败要有一条不靠 panic 的路；macOS、Windows 默认不分大小写，只差大小写的两个编号会共用一份日志，`-` 开头会被当成开关 |
| N119 | 改了用户定过的 | 三个系统从 Phase 0 起正式支持，Phase 0 写完就能用一条命令装上（新需求 R0-5）；命令改名 `openagent`（包名 `agent-*`、`~/.open-agent`、`OPEN_AGENT_*`、Phase 2 的 `agent` 工具不改）；Phase 0 的程序 `--version`、`--help`、`doctor` 是真的，其余命令打印一行固定英文、退出码 1；Phase 0 从 5 个 PR 变 6 个，第 6 个是发布和安装；工作区版本 `0.0.1`；CI 每个 PR 三个系统都跑全套测试，另跑部署冒烟；平台专有的写法只在 `os.rs`、`os_*.rs`（X26）；写锁换成锁文件；目录落盘只在 Unix；Windows 改名按错误码 5、32、33 重试；`ExecSpec` 改成 `command: ExecCommand`；环境变量白名单按系统分、都加代理变量；Windows 路径三种写法、规范路径用 `dunce`；会话编号不许是保留设备名；新 G16（Unix 上目录 0700）；第 13 步成了空号；PowerShell 工具不做 | owner 12-10 要求三个系统正式支持、Phase 0 写完就能一条命令装上；原来 Phase 0 的程序一运行就 panic，发布包排在 Phase 2，Windows 在 Phase 1 不支持；owner 机器上 `agent` 已经是别家工具的命令；Windows 的文件锁是强制的，锁住日志别的句柄连读都读不了 |
| N120 | 改 | 二进制内容的路：`BlobReader` 改名 `Blobs`、加 `put`，二进制由产生它的一方先存，`ingest` 只存被截断的输出的完整版，两个内容块上限由 Store 把关（`BlobTooLarge`、总量照旧报错）；指令文件只读全局目录和会话根目录两处，加 `Config.instructions`、`Config.warnings`、`check_tools`、顶层 `compactor` 键；`CompactError.usage` 进 `PrepareFailed.usage`；截断并进参考模型，`truncate.json`（54 条）和 VW6–VW8 的 10 条向量由它生成，运行器加 `run_truncate_vectors`；内核测试去掉 `decide_common.rs`、加 `status.rs`；`ext/mcp.rs` 拆成四个文件；目录加 `tools/agent.rs`、`config/packs.rs`；模型接入认代理变量、回环不走代理、开 `socks`、缺根证书报固定英文、三个超时可配、`retry-after` 传到重试；MCP 退回照官方规范；运行时的四件事（事件先订阅方、再钩子 4、最后 effect；`Settled`；再 `open` 一律 `Locked`；驱动循环退出后的语义）；Phase 2 加 `close`；“接口不变”改成“只加可选的字段、枚举值和 `close`” | 第一波 spec 报上来的冲突和缺口、HTTP 客户端和假模型服务器的审读 |
| N121 | 改 | `doctor` 内置条目的密钥一个都没设只报 `warn`，`fail` 只留给装坏了的情况；上锁检查的第二个句柄也拿到了锁报 `warn`（先定的是 `fail`），锁文件打不开、第一把锁上不了才是 `fail`；输出顺序固定，Phase 0 四项永远排最前；冻结的测试只断言每个 phase 都成立的事；版本只在发版的 PR 里改，过门打的 tag 就是 `v` 加工作区版本（G1 `v0.1.0`、G2 `v0.2.0`、第 23 步过了 `v1.0.0`）；门槛的两条搜索只搜 `crates/` 下的 `.rs`；`mcp_echo.py` 三个系统都跑；MCP 客户端四个文件、三张卡；Phase 3 的四个包在 Windows 上全部排除；R14 那句改写，闸门第 1 步把 `CallInfo.paths` 换成规范路径、`Keyed` 的键转小写；驱动循环两种退出；`Env::resolve` 的完整顺序；Windows 路径只收三种写法、根目录必须在本机盘符下；找 shell 和程序一律绝对路径；保留设备名加 `CONIN$`、`CONOUT$`；子命令前写了对话开关是用法错；发布用 5 种机器、三个 action 钉到提交 SHA、占位地址两头都查、Restricted 策略下跑安装脚本；子会话的关闭；权限档的路径按 `/` 比 | 原来两条规矩撞在一起，Phase 1 一合并部署冒烟就红；`v0.1-kernel` 过不了 `release.yml` 的第一步；规范路径本来就和字面不同，照字面比会把正常调用全拒掉；`agent-personal` 依赖 `agent-vault`；不关的话子会话会在后台接着花钱 |
| N122 | 改 | 第二波 spec 报上来的冲突和缺口：订阅流加 `head()`、`settled()`；停稳通知改成“欠一条”的标记，每处理完一封信都检查，被拒的输入自己不引出 `Settled`，但不妨碍补发之前欠的；`send`、`resume`、`cancel` 返回接受点 `Result<Seq, CallError>`，调用方等“见过的 seq 不小于接受点之后的第一条 `Settled`”；`start` 接手日志为空的旧会话；`ModelRequest.images` 由运行时读好图片字节，Provider 不碰 Store；`Env::write` 一律建缺的上级目录，本地实现只重写 `write`；`EnvError` 的文字只出自 `Display`；模型条目加 `timeouts`、`compat.thinking_format`、`compat.stream_usage`、`compat.prefix_mismatch`、`price.above`，读配置时检查 `overflow_pattern`；一次请求最多 20 张最新的图，总字节和像素有上限；`Off` 档在 OpenAI 写法下发最低档；六个额度类错误码归 `Auth`，DeepSeek 的 `aborted` 归 `Overloaded`；用量和花费由一个共用函数算；文件存储没拿锁的追加返回 `Locked`，截半行只在拿锁后的恢复里做；命令行、运行时、模型接入、存储、本地 Env 拆文件；testkit 加四样冻结的替身；验收测试放 `agent-cli/tests/` 顶层；命令行报错一律带 `openagent: ` 前缀；不建 `clippy.toml`；四个包 `publish = false`；每晚的真模型作业要仓库变量 `NIGHTLY_LIVE` 为 `true` 才跑；执行机的 bash 要 3.2 及以上；仓库根加 `.gitignore`（4.1、4.2、4.3 的 RT7、RT8、4.5、5.7 的 G8、STD3、第 7 节、第 11 节、第 16 节、X2、第 17 节）。另：“本机做过什么”那句整句换成第 8 节开头的新原句（第 15 节），全文各处逐字相同；原来写本机只做过 `cargo check`、没有运行过任何测试、`clippy` 要等 CI，现在本机还查过 `clippy`（0 条警告）和 `cargo fmt --check`，运行了四个测试文件（共 114 个测试，全过），内核和运行时在 1.95 上重新编过。再另：Phase 2 的 `--agent` 碰到已有会话不再一律报错，改成核对角色；Phase 2 命令行的卡拆成 `P2-C01`、`P2-C03` 两张。又另：栏杆脚本多一条 `no-cfg-test`（X3）；`deny.toml` 禁 `openssl`、`openssl-sys`、`native-tls`（SEC10）；模型接入在 2xx 之后读响应体出错的三句话写死；`doctor` 的 `keys` 一项部分没设时的说明以任务卡的写法为准；spec 和任务卡的例子里 `args::parse` 的参数不再带程序名。再又另（终审两份审计“缺什么”“多什么”之后定的，采纳 22 件、不采纳 7 件）：`Env` 的七个方法都必须实现，本地的四个文件函数放 `agent-std/src/env/local_files.rs`，删 `env_default.rs`、卡 `P1-R02` 和它的两个测试文件，任务卡 109 → 108（96 + 13 → 95 + 13），本条前面定的“本地实现只重写 `write`”随之改了；`view` 的入参可以是从最后一次压缩边界起的后缀（3.8），向量不加条数；可信的配置目录进只读根（SEC1），`Loaded` 加 `trusted`；`rust-version = "1.100"`，删 `msrv` 作业，必过的检查 13 项 → 12 项；`plan.py write` 只生成 `docs/06-topology.md` 里的生成块，`docs/paths.json`、`docs/topology.json`、`docs/trace.json` 去掉；任务卡去掉 `forbid`、`on_ambiguity` 两个字段；每晚的参考模型穷举按日期换种子；任务卡里剩下的省写改成点名引用；Phase 3 改 Phase 1、2 的哪些文件写全（§16 P3-0 一行）；Phase 3 的配置不进 `config.toml` 的新段（`agentd.toml`、`[ext.limits] daily_cost_micros`、扩展 `remote_mcp`）；保险箱到模型密钥的路（`KeyRef::Vault`、`VaultSecrets`）；长会话（第 17 步：驱动只在内存里留最后一次压缩边界之后的事件）；来源标签由运行时在第 18 步填；擦除前先关掉含这个标签的会话；宿主命令表补九条；远程命令行挪到第 22a 步；助手自己写的 skill 和角色写进主助手会话根目录的项目层；检查助手是一个只读角色，删 `ext/checker.rs`；第 22b、22c 步的文件 P3-0 不建；Phase 3 的平台代码、帮手进程 `agent-helper`、两个系统服务单元进目录；Phase 4 的多 harness 两条接法写进 §14；计划模式一行改写；`decide/resume.rs` 标 `[P0-2→1]`（T12、T13 挪到第 1 步）；目录补 `docs/tasks/phase3-steps.md`、`docs/03-adr/README.md`，§17 和本文第 7 节开头写明机器认的归属在任务卡。不采纳的七件：去掉存储表；PRD 里的目录和步骤表换成指针；删 `tools/usegraph.py`；`offline` 并进 Linux 的 `test`；`KeyRef` 标 `#[non_exhaustive]`、现在就加 `Vault`；主助手的会话定期换新会话；宿主协议放进运行时或单独一个包。11 种事件、6 个接口、13 张表、7 个调用、14 条不变量不变。复核之后又定的：`AssembleCtx` 加 `ro_roots`，运行时的 `assemble` 加同名参数，子会话沿用父会话的只读根（`agents` 扩展装配时从 `AssembleCtx.ro_roots` 拿，`Agents::new` 不带它）；压缩器拿到的用量从日志末尾往前找，碰到 `Compacted` 就停、算 `None`；远程 MCP 的键改成 `[ext.remote_mcp.servers.<名字>]`；`background` 键不从配置文件生效（`agentd` 设好：配了每日上限设成 `true`，没配设成 `false`；命令行去掉）；`daily_cost_micros` 没写 = 不设每日上限；`VaultSecrets` 放 `agent-host/src/secrets.rs`（`[P3-0→20]`），`AttestedKeys` 放 `agent-host/src/keys_attested.rs`（`[22b]`）；Phase 3 各步改到别人已交付的文件由这一步的主干卡改、串行合并；三样默认清单放 `agent-std/src/config/defaults.rs`（`[P3-0]`）；九条宿主命令各归一步；设备通道上没签名的批准拒收，本机 socket 上的 `Resume{Approval}` 不带签名。最终验证之后又定的（§19 N122 末尾）：生成块不随工作树变，文件归属总数只留在 `plan.py check` 的输出里；`spec_include.py --check` 不比归卡文件的桩，冻结文件照旧逐字比；合并加 `direct` 方式（跑道脚本的环境变量 `LANE_MERGE_MODE`、`LANE_DIRECT_TRIES`），没有 merge queue 的仓库用它，Free 套餐的私有仓库不支持（后来由 N123、N126 改成只用乐观合并，这两个变量一个去掉、一个改名）；运行时转出 `LOG_VERSION`；骨架补 `find_call`、`FoundCall`；`P1-X04` 到 `P1-X10` 的 `needs_real` 去掉 `interactive.rs`，Phase 1 从 12 波变 11 波，关键路径 11 张、工作量 27；新增行数的默认上限 S 200、M 400、L 600；第一台设备配对带以开机码算的 `proof`，宿主回 `host_proof`；`AddDevice` 的签名盖六个键、防重放；不可信的层里不放角色，助手不写角色（收窄）；擦除连同挂起、批准事件里的拷贝，管不到的补上出错文字、诊断日志、整盘回滚之后被重做的外部动作；标签跟着内容进子会话、跟着结果回来；后台子会话的花费有上限；“全部停下”不打断已经开始执行的调用（收窄）；Phase 3 的保密分阶段说；安装校验和那句改对；“一条命令装上”加条件；`strong` 的规矩补全；补记 SEC9 的新说法、Phase 2 不做 `commands` 扩展（收窄）、检查助手缩成一个只读的角色文件（收窄）、Phase 3 各步都排在门 G2 和 P3-0 之后；复核之后又定的：后台子会话只许顶层会话开（收窄；花费合起来最多两倍，另加每个会话最后一步的超出）；“全部停下”也拒 `agent` 工具的调用（加严）；宿主给每个会话的扩展清单加 `stop`，配了每日上限时紧跟着加 `limits`（收尾时改成总是加）；`AddDevice` 加进来的设备核对介绍它的设备交来的 `host_pin`；配对的回答丢了可以在 15 分钟里重发；收尾时又定的：宿主不看配没配每日上限，都把 `limits` 紧跟在 `stop` 后面加进每个会话的扩展清单；宿主打开会话时不另查是不是自己开的（库里只有宿主开的会话和照抄清单的子会话，命令行用不了 db 存储，写不进这个库），第 17 步起换一个新的库，不接着用第 16 步的库；“本机做过什么”那句换成最后一次重跑的结果，去掉在 1.95 上编过的那半句 | 原来 X3 和 SEC10 的“TLS 用 rustls”只有规矩、没人查；原来读响应体出错只定了类别、没定原文；原来 `doctor` 那句 spec 和任务卡各写各的；原来例子带了程序名而代码自己补，照抄会解析失败；原来 `--agent` 加已有的 `--session-id` 一律是用法错，工厂“同一条命令重提”（R2-5）就一定失败；原来写“被拒绝的输入不发”，信箱里排着一个要被拒的命令时会漏发，等的人挂住；原来 `send` 返回空，只能等下一条，会把别的输入引出的 `Settled` 当成自己的；原来崩在建会话和落第一条事件之间，这个编号就永久不能用；原来“请求保持骨架的样子”，Provider 拿不到图片字节；原来价格只有一档；原来没拿锁的追加会截坏正在写的那一行；原来一个文件装不进一张卡；原来每晚建了就花钱。“本机做过什么”那句：这些是 owner 后来点名允许的，做了就要照实写；没变的是别的测试（含 `os_selfcheck`、`deploy_smoke`）一次都没运行过，Linux 和 Windows 上没编过，`cargo deny` 没跑过。没改的：七个调用、11 种事件、内核规则、Phase 2“接口只加不改”的约定（Phase 2 的命令行只加 `Feed::send_draft`、`with_commands`、`commands()`、`with_intro`、`role()` 和 `print::list_table_with`，Phase 1 的签名都不改）。集成卡交回后独立复核又补了一个漏洞：`start`、`open` 起驱动的第一步落盘失败时，原来不等收尾就返回，紧接着重开同一个编号可能碰到还没放掉的锁，或者新表项被旧驱动的收尾删掉；现在等收尾做完才返回，会话表的表项带代号、去掉之前核对；这个改法再复核时又补了两处：调用被中途取消时占位由守卫去掉，驱动中途落盘失败时 `send` 也等收尾做完才返回（4.3 的 RT11）。终审那一批：默认实现以进程自己的身份读写本机磁盘，远程或沙箱的 Env 少重写一个方法也编得过，然后悄悄读写宿主的盘；原来 `view` 的约定和长会话的内存打架；原来可信的配置目录模型用写文件的工具就能改，下次打开时带着权限生效；1.95 没有任何使用方要；三个生成的 JSON 没有任何脚本读；两个任务卡字段没有一张卡用到；原来每晚跑的是同一批；原来 Phase 3 改 Phase 1、2 的清单不全，`ConfigFile` 是严格的、不认识的段报错，标签没有一步认领，命令表缺九条，远程命令行要的设备通道到第 22a 步才有，账户层沙箱用户写不了，`checker` 扩展没有要做的事，22b、22c 的桩会让门 G3 的“没有 `todo!()`”永远过不了。不采纳的七件各自的理由写在 §19 N122。复核之后又定的那一批：原来扩展在 `register()` 里构造时命令行还没算出只读根，子会话的只读根写不出来；原来压缩前的用量会让刚压过的会话再压一次；原来服务名直接当键会和运行时读的 `timeout_ms` 撞；原来配置文件里写了 `background` 怎样没写；原来 `keys.rs` 归三步，“每个文件有且只有一张卡管”过不了；原来九条宿主命令没有归步；原来“没签名的批准拒收”不带条件，和本机 socket 上的批准对不上（各条的原来、现在、为什么见 §19 N122 末尾）。最终验证之后那一批（起因是 8 张卡的试做、在本机预演 CI、一次安全复核）：原来生成块和 include 检查让试做的卡几乎全红；原来只写了 merge queue，个人名下的公开仓库、Pro 或 Team 的私有仓库都没有它；原来试做的卡拿不到 `LOG_VERSION`、猜不出 `find_call` 的签名；原来七张卡白等交互模式；原来的行数上限让试做的 8 张卡里 4 张超限；原来开机码在没互相认证的连接上发，中间人能换上自己的证书；原来 `AddDevice` 的签名不盖名字和证书，还能重放；原来角色的“只能收窄”要逐项比才守得住，Phase 2 和 Phase 3 的写法还打架；原来来源被擦之后派生的拷贝还在；原来子会话不带标签；原来后台子会话的总花费没有上限（代价：父会话和它直接开的后台子会话各算一份，子会话再开的后台子会话不进这两份，没有固定的倍数，管总量的只有每日上限）；原来一刀全取消会丢掉正在做的只读工作；原来几处总述不带条件。复核之后又补的：原来每日上限的扩展到第 19 步才有，第 17 步开了后台子会话没人管总量；原来几处边界没写或写错（全部停下时模型仍能开子会话、闸门判不合法的调用的出错文字擦不掉、加进来的设备怎样钉住宿主证书、开机码写进运行日志、防重放表里记的是哪个时间、配对的回答丢了怎么恢复）；原来跑道第 9 步 `direct` 的合并失败后马上重试。复核之后又定的那一批：原来子会话也能开后台子会话，花费没有固定的倍数，孙会话的结果也没人接；原来全部停下时模型仍能开子会话；原来 `limits` 怎样进会话的扩展清单没写；原来加进来的设备第一次连宿主只能信它看到的证书；原来配对的回答丢了只能到虚拟机里删掉重配。收尾时那一批：原来配每日上限之前开的会话清单里没有 `limits`，配上之后重启 `agentd`，它和它的子会话不受每日上限管；原来没写宿主打开会话时为什么不用查扩展清单，第 16 步开的会话没有 `stop`、`limits`，接着用第 16 步的库就有不受全部停下和每日上限管的会话；原来那句还写着在 1.95 上编过，可现在只承诺 1.100.1。收窄的理由和各条的原来、现在见 §19 N122 末尾 |
| N123 | 改 | 合并改成乐观合并：PR 的必过检查（三个系统）全绿就合，不先合进最新主干、不再跑一遍 CI，去掉本机合并锁；`push` 到 `main` 也跑 CI 兜底；main 红了跑道全停下等它修好（第 1 步不开工、第 7 步不喂给模型、第 9 步不往上合，先让红的那遍重跑一次失败的作业），由强模型修；主干卡、骨架 PR 照旧先合最新主干、等 CI 再合；分支保护不勾“合并前分支必须是最新的” | 文件归属独占、入口冻结、`needs_real` 先合并，合起来红的缺口很小；原来一个一个合，8 条跑道一小时只合四五个（§19 N123、X7） |
| N124 | 加 | 红、绿、修的检查里，测试撞上本卡 `owns`、`tests` 以外的 `todo!()` 就马上标 blocked，原因写文件、归哪张卡、那张卡合没合并；绿通过了也看；交卡时 `owns` 里不许剩 `todo!(` | 模型改不了那个文件，喂回只会白烧轮数；多半是 `needs_real` 漏写，或那张卡留了桩（§19 N124、SP6） |
| N125 | 加 | 以后给六个接口加方法一律带默认实现；`Env` 现有七个方法照旧没有默认实现 | 包可以是外部 crate，加没有默认实现的方法会让别人的实现编不过（§19 N125、R1） |
| N126 | 改 | 合并只留乐观合并：去掉 `queue` 方式、自动判断和 `LANE_MERGE_MODE`，去掉 `MACOS_ONLY_IN_MERGE_QUEUE`，每遍 CI 三个系统都跑；main 红着时跑道第 1 步不开工、第 7、9 步等，只重跑一次；加本机模拟 `tools/lane_sim/` | 仓库在个人名下，没有 merge queue；两套并存只多出探测、设置和没核实的假设（§19 N126、X7） |
| N127 | 加 | summary 压缩器交给压缩模型的那份里，工具结果的文字过 `truncate` 截短（100 行、4096 字节）；不加按 token 数的阈值键 | 不截的话已经超长或小模型窗口更小时，压缩自己就超长（§19 N127） |
| N128 | 改 | bash 没给 `timeout` 按 600 秒算（pi 是不限时） | 没人看着跑时不会自己结束的命令让会话一直挂着（§19 N128、STD4） |
| N129 | 加 | 项目的 `.git` 进只读根，可信不可信都放 | 写文件的工具不该能在 git 钩子和配置里埋命令（§19 N129、SEC1） |
| N130 | 改 | 只读角色（写了 `tools`、没有 MCP 工具）的子会话不装 `mcp` 扩展 | 不然它拿得到全部 MCP 工具，还报 `Shared` 并发跑，每个子会话各起一遍服务（§19 N130、P2-A） |
| N131 | 加 | 说明补齐：工厂调用带 `--max-steps`、`--max-cost`；会话不自动删、删哪三样；write 直接覆盖；M11 只用 Bugbot 一个评审 | 已有的行为原来没写出来（§19 N131） |
| N132 | 改 | P0-1 合并之后本文件是快照、不再跟着改；旧 ADR 也不再改，改设计写新的 | 三处各改一遍迟早漏一处（§19 N132、SP2） |
| N133 | 不做 | 不按命令放行 bash；Bugbot 不对向量钉死的卡开例外；不缩小 `check_elision.py` 的范围；不挪 `usegraph.py` | 只省一点事，多一种例外（§19 N133、N25） |
| N134 | 改 | Phase 3 分成两类：需求 R3-1–R3-12 和 Phase 1–2 要照着做的六条（异步一律以 `Inbound` 进来；擦除只换内容；`labels` 先留着；`view` 收后缀；宿主只是又一个调用方；`agent-cli` 不依赖 Phase 3 的包、这四个包只承诺 Linux）现在定死；§13 其余的实现细节到 P3-0 开工之前由架构师复审，在那之前不再加细节（§13 开头、§16 P3-0） | Phase 3 最远、还卡着 Anchor 没定的事（O4、P3-11）；按现在的知识写的报文、公式、配置键当成定死的，到时不是照过时的设计做，就是没人敢改 |
| N135 | 加 | `docs/00-direction.md` 加“架构一览”；`docs/05-runbook.md` 1.5 加各 phase 大概花多少的估算，owner 的第 3 个问题指过去。不是新决定 | 基线没有一页能看懂的架构；三笔钱要 owner 批，原来只有单价、没有总数 |
| N136 | 改 | 驱动循环退出加第三种：会话的 `Session` 克隆和运行时的表都丢掉了、也没有在途的事，`message` 是 `the session was dropped`，收尾和另两种一样 | 不退出就要等进程退出才放写锁和 MCP 服务的进程；进程内走库的验收靠它放锁（§19 N136、RT11） |
| N137 | 改 | 全局那一处 `.agents/skills` 在主目录下（设了 `OPEN_AGENT_HOME` 也不变），和只读根里的是同一个目录；`config::load`、`open::load` 加参数 `home` | 原来按层目录的上一级算，设了 `OPEN_AGENT_HOME` 时读的目录不在只读根里（§19 N137、G5） |
| N138 | 加 | Phase 3：带 `background` 的 `child_started` 不算“待续”；`agentd` 里子会话的存储设成 `db` | 不然父会话重开时对后台子会话注入假的“被中断”提示；子会话进了 jsonl 就擦不掉（§19 N138） |
| N139 | 改 | 这一轮对齐，不是新决定：落后于 N 条和骨架、spec 的说法改过来（只读根的 `.git`、包和 `--pack`、钩子 1 看到什么、子 agent 的并发和步数、报错原文、Phase 3 的扩展表和开机恢复等，清单在 §19 N139）；P3-11 记成 O16 | 两处说法不一样，执行模型就会写出两种行为（§19 N139、SP2） |
| N140 | 改 | 做法这一类的对齐，不是新决定：X 号补一条“各在哪”（X11 作废）；“两种合并方式”和合并队列的遗留说法改成乐观合并（`docs/00-assumptions.md` 6.9 删掉）；机器账号的令牌 Actions 改成读写（main 红时重跑失败的作业要用），补上 Workflows 读写；拓扑第 1 波是 28 张，4.7 手抄的波次表删掉、指向生成的表；SP3 只写规矩（Phase 1 的叶子不依赖驱动和执行器，关键路径只经过内核、运行时、命令行、端到端和门槛 G1 的卡），实际的卡以 `docs/06-topology.md` 4.5 节为准；CI 作业表去掉“开关”，缓存的说法跟上合进 main 也跑的 CI；不批更强的模型时 `LANE_STRONG_PROVIDER`、`LANE_STRONG_MODEL` 也要填，跑道循环每取一张卡之前重读配置（清单在 §19 N140） | 说法和脚本、生成的表对不上，照着做会做错（§19 N140、SP2） |
| N141 | 改 | Phase 0 的六个骨架 PR 由强模型在 owner 的 Mac 上切，本机不跑 cargo，编译、格式、clippy、测试只看 CI；执行机、Bugbot、DeepSeek 的 key、机器账号挪到 Phase 1 跑道开工前；门 G0 第 1 条数去重后的卡号，各门槛的 tag 打在 `origin/main` 上；`release.yml` 里的 `OWNER/REPO` 不许改 | Phase 0 只是切交付目录，不写新代码，用不着执行机；先开云主机多花钱、推迟开工（§19 N141） |

恢复的（v1.1 悄悄丢了、这次找回）：

| 恢复了什么 | 出处 |
|---|---|
| 截断放进内核（N48） | 3.9，CF13 |
| 规矩 6 原话（项目目录、助手自己写的目录默认不可信）、规矩 3（Phase 3 账户层 = VM 里的全局目录） | G2，CF2 |
| 压缩默认值：窗口 75% 触发，用 `[roles] small`；本地 Env 原子写；bash 记住当前目录 | D12，CF19 |
| 内核 lint 栏杆（`forbid(unsafe_code)` 和 5 条 clippy `deny`） | X14，CF4 |
| 发布矩阵：macOS arm64/x64、Linux x64/arm64 musl 静态、Windows x64（后来由 N119 挪到 Phase 0 的 P0-6，P2-C 就是那张平台表） | P2-C，CF10 |
| Phase 3 约束：运行日志只在本机只记结构；OAuth 令牌只在保险箱；一个登录账号同时只给一个会话、最多 3 屏；个人版压缩保留必须留的；审计要求时保险箱拆进程 | P3-F，CF11 |
| Phase 3 需求出处：Anchor PRD 底座层 10.4、10.8、10.9、8.2、8.4、PRIV-02 | P3-G，CF17 |
| 内容块总量上限 | SEC12 |
| Phase 3 第 16–23 步的检查；Phase 1、2 漏掉的检查（`request_id` 去重、`Keyed` 并行写、压缩后原文还在） | X17，CF1 |
| PRD 五例和期望行为 | X20，CF5 |
| `docs/00-direction.md`、`docs/00-assumptions.md`（N63） | §17 |
| CF7（owner 最初 9 样 → 步骤）、CF8（明确不做、不会有的表、先写死、长大顺序）、CF9（退路） | §19 恢复的清单 |

§21 对三条“过度设计”意见的结论：

| 意见 | 结论 | 依据 |
|---|---|---|
| 内核去掉 `#![no_std]`，改成“允许 std，禁掉做 I/O 的库” | 不采纳 | §2；带这个属性、依赖 serde 和 serde_json 的内核骨架编得过（本机做过什么见第 8 节开头，§21 原句和它逐字相同）；不许用 HashMap 本来就是要的 |
| 内核和运行时合成一个包 | 不采纳 | §2；栏杆只能按包生效 |
| 跨进程钩子推后，Phase 1 只接标准 MCP | 采纳 | §8；理由是没人用、要自己定协议 |

- 10 份评审没有一份能推翻这三条。真正砍掉的是：停放唤醒、标签处理、Windows 代码、token 预算、包（推到 Phase 2）、`Store::caps`（§21）。其中 Windows 代码后来恢复了：三个系统从 Phase 0 起正式支持（§19 N119）。

---

## 1 目标、范围、明确不做

### 1.1 目标（§0）
1. 内核只做决定，可确定性重放：恢复 = 把日志从头过一遍 `evolve`（§3 开头）。
2. 先落盘再动手；崩了接着跑；结果不明的不重跑（R1-2、I1、I3）。
3. 内核在门 G1 之后不计划再改（总原则 3）。判断标准：影响转移规则的、内核要从输入抄到事件里的，现在定、Phase 1 做；只多带一个数据字段、内核不碰的，谁第一次产生它谁加（`#[serde(default)]`）。

### 1.2 范围
- 只讲这个 harness 的 Phase 0 到 Phase 3（基线开头）。
- 软件工厂是另一个仓库；Anchor 是 Phase 4。两者只在“衔接”里出现（基线开头）。

### 1.3 明确不做
§0 的不做：

| 不做 | 出处 |
|---|---|
| 界面（TUI、网页、手机端） | §0 |
| 插件市场和包管理 | §0 |
| 运行时加载 Rust 动态库、热重载 | §0 |
| 订阅额度登录（只用 API key） | §0 |
| 模型路由进内核 | §0、N19 |
| 工厂总控（在工厂仓库） | §0 |
| Anchor 的产品功能（Phase 4） | §0 |
| 跨进程的钩子协议（Phase 1 到 3 都不做） | §0、§8 |
| 遥测输出 | D13 |
| 网关内置 | D8 |
| PowerShell 工具（Windows 上的 `bash` 工具跑 Git 的 bash；三个系统从 Phase 0 起正式支持，D11） | STD2、R2-6 |
| Phase 3 的四个包（`agent-host`、`agent-vault`、`agent-control`、`agent-personal`）在 Windows 上编译 | R0-5、P3-0 |
| 包的安装命令、市场、版本解析 | 5.4 |
| 解析 bash 命令内容 | N25、5.6 |
| 子 agent 的工作树隔离 | P2-A |

CF8 的明确不做（§19）：
- Runtime 上的泛型参数（接口一律 trait 对象）。
- 动态加载插件、宏生成名字表。
- 自己抽象 async 运行时、actor 框架（就是一个任务加一个队列）。
- 状态快照（重放 5MB 日志才 3.8ms；§11 列为“先不做、位置留好”）。
- Phase 1 就上 SQLite。
- 每个工具一个 crate。
- 会话路径上加锁。

CF8 不会有的表（提过、不在 13 张里，§19）：

| 表 | 现在 | 理由 |
|---|---|---|
| 工人、检查命令、通知渠道 | 归工厂 | 工厂方案已设计 |
| 模型路由 | 不做 | 工厂方案暂缓（DF-2）；换模型是调用方的事 |
| 代码托管 | 不做 | 工厂已定只用 GitHub |
| 钩子命令 | 不做 | 工厂用不上 |
| 评测任务 | 是 `evals/` 目录 | 跑分脚本自己读，不进运行时 |
| 触发器种类 | 宿主里固定 3 种 | 外面来的新来源都走“进来的消息” |
| 触发器实例、账户 | 是数据，不是表 | 含个人内容，进加密的库；账户归控制面 |
| 凭证 | 在保险箱里 | 文件里只写名字 |

- 第二个实例出现前先写死：Phase 3 的通知渠道、记忆后端、虚拟机厂商、观测输出各只有一个，出现第二个再提成表（CF8）。
- 长大的顺序：文件 → 进程 → 包 → 调用方 → 内核（CF8）。

---
## 2 需求表

### 2.1 全表（§1；守门列取自 §14、§16）

| 编号 | 一句话 | Phase | 由什么守着 |
|---|---|---|---|
| R0-1 | 仓库骨架：4 个 crate、CI 三个系统都跑全套测试（M10）、内核依赖白名单检查、许可证和漏洞检查 | 0 | 门 G0；M9、M10；P0-1 |
| R0-2 | 约定成文：技术 PRD、ADR、spec、任务和拓扑进 `docs/`（N56） | 0 | 门 G0；`spec_include.py --check`、`check_elision.py`（X22、X25） |
| R0-3 | Phase 1 全部模块的存根和签名进主干；测试骨架写好但暂不运行（调用运行器的测试入口由 Phase 1 各规则卡的红提交加，Phase 0 的 CI 里没有红的测试）；分 6 个串行小 PR（X1；第 6 个是发布和安装，R0-5） | 0 | 门 G0；P0-4、P0-5 的检查；`vectors_parse`、`codec_roundtrip` 绿（§16 P0-5） |
| R0-4 | rust-pi 本机没有，默认按 spec 从零写；要搬在第 5 步做，属可选；门 G0 不依赖它（X19） | 0 | 门 G0 不依赖 rust-pi |
| R0-5 | 一条命令装上：Phase 0 的 PR 全部合并后，macOS（arm64、x64）、Linux（x64、arm64）、Windows（x64）上各用一条命令装上 `openagent`（仓库公开时是一条；私有时是两条：先 `gh release download`，再 `install.sh --from <目录>`，§16 P0-6）；`openagent --version`、`openagent --help`、`openagent doctor` 能跑，退出码 0；之后每个 phase 经同一条路发出去（§16 P0-6）。范围：Phase 3 的四个包只承诺 Linux，Windows 上用 `--exclude` 跳过，`agent-cli` 不许依赖它们 | 0 | 门 G0；部署冒烟（每个 PR 三个系统）；`release.yml` 手动跑通一次；`deploy_smoke.rs` |
| R1-1 | 命令行里用真模型和 4 个工具做完一件任务 | 1 | A1（含真模型版）；第 5 步检查 |
| R1-2 | 先落盘再动手；任何时刻被杀，已开始的不重跑，已开始没结果的记“结果不明” | 1 | A5；I1、I2、I3；M2、M5；PROOF-02 |
| R1-3 | 批准：整批挂起；可退出进程；批准后执行原批且只一次；旧批准无效；批准可带修改；执行前再过闸门 | 1 | A3；T5、T6、W；I4；AUTH-07；9.4 |
| R1-4 | 停：做完这步再停、立刻停、结束；停了之后不自己重新开始 | 1 | A2；T9–T12；TASK-08 |
| R1-5 | 预算（步数、花费）用完是暂停，给新上限（绝对值）能续 | 1 | K3、T13；`decide_send.rs`、`decide_resume.rs`；M3 |
| R1-6 | 会话在跑时新消息排队，提交时落盘 | 1 | T1；`decide_send.rs`；`request_id` 去重检查（X17） |
| R1-7 | 互不冲突的调用并发，冲突的串行 | 1 | A4；W；`wave.rs`、`decide_gated.rs` |
| R1-8 | 压缩只在调模型前；可设成不压缩；用量带已用量和窗口大小 | 1 | 第 8 步检查“压缩后原文还在日志里”；I11；`compact.rs` |
| R1-9 | 6 个 Rust 接口（Extension 有 4 个钩子点）；本地 MCP 服务直接当工具；跨进程钩子不做 | 1 | A6；第 7 步检查 |
| R1-10 | 名字表、分层配置、层分可信和不可信、`openagent list` | 1 | 第 6 步检查；`config_layers.rs`、`run_oneshot.rs` 的 `list_and_sessions` |
| R1-11 | 权限档按工具和路径；“要问”时停下还是拒绝由 `ask` 键定，默认停下（G6） | 1 | 第 6 步检查；`permissions.rs`；每条规则一个测试向量（G7） |
| R1-12 | 两种模型协议；会话中途换模型 | 1 | A7；第 8 步检查 |
| R1-13 | 命令行无人值守：`--json`、退出码、按参数批准；另有最小交互模式 | 1 | A3；`run_oneshot.rs` 的 `json_lines`；交互模式由 `interactive.rs` 守（C5） |
| R1-14 | 默认不往外发任何东西；断网可测 | 1 | M8（`ci.yml` 的 `offline` 作业，断网跑全套测试）；SEC8 |
| R1-15 | 结构和内容分开；内容可以是引用、可以失效；截断溢出的全文存 Store | 1 | I6；R8、RT9；SAFE-03；`truncate.rs` |
| R1-16 | 撤回（N39）。Phase 1、2 没有定时；定时、后台、外部事件在 Phase 3 由宿主发 `Inbound`（P3-A） | — | 无（已撤回） |
| R1-17 | 证据：14 条不变量的模拟测试、PRD 5 例、测试向量、旧日志兼容、真杀进程测试、对 pi 的成绩表 | 1 | 门 G1 |
| R2-1 | grep、find、ls；编程提示词 | 2 | 第 10 步检查；`tools_search.rs`；门 G2 |
| R2-2 | 子 agent 工具和角色文件：权限只能收窄、用量记父会话、深度上限、能并行、父被杀后能接上 | 2 | 第 11 步检查；A8；`agents.rs` |
| R2-3 | 命令模板 | 2 | 第 12 步；`commands.rs` |
| R2-4 | 不同文件的写并发（工具报并行键，内核不改） | 2 | 第 10 步检查（`Keyed`） |
| R2-5 | 命令行带 `--request-id`，重复提交不重复执行 | 2 | 第 12 步检查 |
| R2-6 | 发布和安装是 Phase 0 的事（R0-5、§16 P0-6），三个系统从 Phase 0 起正式支持，Windows x64 不再是预览（D11、G7）；Phase 2 不另搭发布，这一段加的东西经同一条路发出去，版本 `0.2.x`；PowerShell 工具不做（STD2） | 2 | 门 G0 的发布检查；门 G2 打 `v0.2.0`（第 13 步是空号） |
| R2-7 | 能接上工厂：`--agent`、`--profile`、`--session-dir`、退出码、JSON 输出稳定 | 2 | 门 G2；快照测试（§14 交接表）；工厂那边的冒烟在工厂仓库验 |
| R3-1 | 常驻宿主：一个进程管多个会话，对外接口，远程命令行 | 3 | 第 16 步检查（只走本机 socket）；远程命令行是一台设备，由第 22a 步的 `remote_cli.rs` 守（P3-1） |
| R3-2 | 触发：定时、外部消息、后台子会话停稳，都由宿主发一条 `Inbound` | 3 | 第 17 步检查 |
| R3-3 | 全部停下可持久；开机恢复不自动重跑结果不明的；看门；并发槽 | 3 | 第 17 步检查 |
| R3-4 | 数据库存储：账户内总顺序、擦除和收回 | 3 | 第 16 步（db）；第 18 步检查（擦除） |
| R3-5 | 脱敏、记忆、个人版压缩、助手自己写 skill（写进主助手会话根目录的项目层，这一层不可信，P3-2）；助手不写角色，不可信的层里不放角色（收窄，§19） | 3 | 第 18 步检查；第 19 步检查“写进项目层 `agents/` 的角色文件不会被加载” |
| R3-6 | 主助手、检查助手（一个只读角色，主助手用 `agent` 工具叫它复核；结论只是意见，不替人批准，P3-2）、每日上限 | 3 | 第 17 步检查（每日上限）；第 19 步检查 |
| R3-7 | 保险箱：按引用用、核对目的地、用一次记一笔；远程 MCP | 3 | 第 20 步检查（含泄露测试，P3-12） |
| R3-8 | 沙箱用户和浏览器 | 3 | 第 21 步检查 |
| R3-9 | 设备密钥、带签名的批准、直连加密通道、通知只带类别 | 3 | 第 22a 步检查 |
| R3-10 | 加密虚拟机、验明环境后拿钥匙、控制面四样、关机再开机接着跑 | 3 | 第 22b 步检查 |
| R3-11 | 加密环境里的模型（卡在 Anchor 的 Q-G1-13） | 3 | 第 22c 步检查 |
| R3-12 | 连跑 7 天、红队、升级演练，过了冻结 v1.0 | 3 | 第 23 步；门 G3；M13 |

### 2.2 给定 / 当 / 那么

基线没有给需求标优先级。门 G1 之前要交付的需求（R0-*、R1-*）在本表里都是“必须”，每条至少 2 条。每行末尾是出处。

| 需求 | 给定 | 当 | 那么 |
|---|---|---|---|
| R0-1 | 任一 PR | CI 在 Linux、macOS、Windows 上跑全套测试 | 三个系统都是绿的；有一个系统红，CI 就红（M10、§14 G0） |
| R0-1 | 内核的依赖树 | `cargo tree -p agent-kernel -e normal --prefix none --locked` 和 `crates/agent-kernel/deps.allow` 逐行比 | 正好是 11 个包；多一个或少一个 CI 变红（X14） |
| R0-1 | 任一 PR | cargo-deny 跑 | 许可证或漏洞不合规则时 CI 变红（M9、SEC10） |
| R0-2 | P0-1 合并 | 查 `docs/` | `00-direction.md`、`00-assumptions.md`、`02-architecture.md`、`03-tech-prd.md`、`03-adr/`、`05-runbook.md` 和不 include 任何文件的 spec（预期 `00-readme.md`、`12-errors.md`、`13-invariants.md`、`14-phase2.md`、`15-phase3.md`、`16-ci-and-gates.md`）都在；其余 spec 和它 include 的最后一个文件进同一个 PR，`06-topology.md` 进 P0-5（§16 P0-1 和表下的切法原则、§17、SP1） |
| R0-2 | P0-5 合并 | 查 `docs/04-spec/` | SP1 列的 18 个 spec 文件和 `_generated/` 都在（§16、SP1） |
| R0-2 | spec 里有 `<!-- include: 路径 -->` 指向冻结文件 | CI 跑 `tools/spec_include.py --check` | spec 里的代码和源码不逐字一致就变红；指向归卡文件（任务卡 `owns` 里的）、下面已有代码块的不比，那段是骨架时的桩（X22） |
| R0-3 | P0-4 合并 | 查第 17 节标 `[P0-1]` 到 `[P0-4]`（含这几个 PR 的 `[P0-n→k]`）的文件 | 全部存在（P0-4 检查）；每个文件有且只有一张卡管，由 P0-5 起的 `plan.py check` 查（门 G0、X18） |
| R0-3 | P0-5 合并 | CI 跑 | `vectors_parse`、`codec_roundtrip` 是绿的；CI 里没有红的测试（§16 P0-5、X15） |
| R0-4 | 本机没有 rust-pi 的代码 | 判门 G0 | 门 G0 不依赖 rust-pi（X19） |
| R0-4 | owner 给了 rust-pi 的仓库地址 | 要搬模型调用和 4 个工具 | 只在第 5 步搬，属可选（R0-4、X19） |
| R0-5 | Phase 0 的 6 个 PR 都已合并，`release.yml` 手动触发 | 五个 `build` 作业在各自系统（macOS arm64、x64，Linux x64、arm64，Windows x64）的 runner 上用安装脚本装上刚打的包（`--from <目录>`，和私有仓库用户的第二条命令相同）；不要求人在五种机器上手装，owner 想抽查可以自己照 `install/README.md` 装一次 | `openagent --version`、`openagent doctor` 都能跑，退出码 0（R0-5、门 G0 第 4 条） |
| R0-5 | 任一 PR | CI 跑部署冒烟（三个系统）：测试时编出来的 `openagent` 用 `tools/package.sh` 打包 → 安装脚本 `--from` 装进临时目录 → 跑 `--version`、`doctor`；Windows 另在 Restricted 策略下照用户的方式跑安装脚本 | 退出码都是 0；`deploy_smoke.rs` 只断言每个 phase 都成立的事：退出码 0、`doctor` 前四项都是 `ok`、没有 `fail`（§16 P0-6、X2） |
| R0-5 | Phase 0 的程序 | 运行对话、`list`、`sessions` | 打印一行固定英文 `openagent: this command is not available in this build yet (available: --version, --help, doctor)`，退出码 1；门 G1 查 `crates/` 下的 `.rs` 里搜不到这句（§7、X15） |
| R1-1 | 假模型服务按脚本回答 | `openagent -p "<话>"` 跑一个任务 | 做完，停稳在 Idle，退出码 0（A1、第 7 节退出码表） |
| R1-1 | 真模型的 key 已配 | 跑 A1 的真模型版 | 做完一个小任务（第 5 步检查、A1） |
| R1-2 | 一批调用跑到一半 | 杀进程再 `--resume` | 已开始没结果的每个调用恰好一条 `ToolResult{Unknown}`，不重跑（T14、I3、A5） |
| R1-2 | `ToolStarted` 还没落盘 | 进程被杀 | 这个调用没有执行过（I1） |
| R1-3 | 会话停在等批准 | 退出进程，再 `--resume <id> --approve <seq>` | 执行原批，只跑一次（A3、I2、I4） |
| R1-3 | 手里是旧的 `susp_seq` | 用它批准 | 拒绝 `StaleApproval`，不产生事件（T6、AUTH-07） |
| R1-3 | 会话停在等批准 | 用户 `Send` 一句“可以” | 只落一条 `Inbound` 排队，不算批准（SEC5、9.4） |
| R1-4 | 会话在 `Model` 或 `Exec` | `Cancel{Now}` | 所有 `Pending` 记 `ToolResult{Skipped}`，落 `Suspended{Interrupted{Cancelled}}`，发 `Abort`（T10、A2） |
| R1-4 | 会话停着 | `Send` 新消息 | 只落 `Inbound`，不自己继续；要调用方发 `Resume{Continue}`（T1、TASK-08） |
| R1-5 | `steps ≥ max_steps` | 走到 `step()` | 落 `Suspended{Budget{Steps}}`，命令行退出码 5（K3、C3） |
| R1-5 | 停在预算上 | `Resume{Budget{limits}}` 的新上限仍不够走一步 | 拒绝 `NeedBudget`，不落事件（T13） |
| R1-5 | 回报因 epoch 作废（`Stale`）却带着用量 | `ModelDone` 等五种回报 | 只落一条 `Usage`，不发任何事，阶段和 epoch 不动（U、I14） |
| R1-6 | `phase=Exec` | `Send` | 只落 `Inbound`；这批收尾后因 `owed` 再调模型（T1、3.6） |
| R1-6 | 同一个 `request_id` 已见过 | 再 `Send` | 接受但不产生事件（T1） |
| R1-7 | 一批 3 个 read（`Shared`） | 闸门全放行 | 一波并发执行（W） |
| R1-7 | 两个 write 写同一文件（`Exclusive`） | 闸门全放行 | 分两波串行，文件不乱（W、A4） |
| R1-8 | 压缩器是 `none` | `Prepare{force=false}` | 不压（STD6） |
| R1-8 | 这一步还没压过 | `ModelFailed{ContextOverflow}` | 发 `Prepare{force=true}`；压过后原文仍在日志里（T4、第 8 步检查） |
| R1-8 | 这一步已压过 | 又是 `ContextOverflow` | 落 `Suspended{Interrupted{Failed{ContextOverflow}}}`（T4） |
| R1-8 | 压缩结果的 `upto` 不在 `cuts` 里 | `Prepared` | 先落 `Usage`（有的话），再落 `Suspended{Interrupted{Failed{Prepare}}}`，`message` 是 `compaction cut <upto> is not a legal cut`；注入的消息和压缩结果丢掉（T2） |
| R1-8 | `Prepare{force=true}` | `Prepared` 没带压缩结果 | 先落 `Usage`（有的话），再落 `Suspended{Interrupted{Failed{ContextOverflow}}}`，`message` 是 `context overflow: compaction produced no result`；不调模型（T2） |
| R1-9 | `mcp_echo.py` 写进 MCP 配置 | 装配 | 它的工具可用，名字是 `<服务名>__<工具名>`（A6、5.3 规矩 2） |
| R1-9 | 一个 Rust 测试扩展在钩子 2 答 `Deny` | 模型发起调用 | 落 `ToolResult{Denied}`；重开会话后扩展状态还在（A6、R17） |
| R1-10 | 项目层有和全局层同名的 skill | `openagent list skills` | 可信层赢，项目层那条被标出，标注原文见 G1（G1、5.3 规矩 5） |
| R1-10 | 项目没有在全局配置里列为可信 | 读权限档、`config.toml`、`prompts/` | 不读项目层的这些文件（5.3 规矩 6、G3） |
| R1-11 | 权限档 `ask = "suspend"` | 规则答 `Ask` | 落 `Suspended{Approval}`；`-p` 退出码 2（G6） |
| R1-11 | 权限档 `ask = "deny"` | 规则答 `Ask` | 按拒绝处理（G6） |
| R1-11 | 权限档不许写某路径 | 模型调 write 写这个路径 | 被拦下（第 6 步检查） |
| R1-12 | 会话进行中 | 换模型 | 接着做完；运行时落一条 `Custom{owner="runtime", kind="model_switch"}` 记下（A7、N22、N91） |
| R1-12 | 历史里有别家模型的 `Thinking` | 发给另一家 | 不回给别家（D7、4.5 第 5 步） |
| R1-13 | `-p` 模式遇到 `Ask` | 停稳 | 退出码 2；`--json` 最后一行带完整状态（G6、C4） |
| R1-13 | `-p` 在跑 | 收到 SIGTERM | 发 `Cancel{Graceful}`；再来一次发 `Cancel{Now}`；停稳后按退出码退出（C1） |
| R1-14 | CI 在 `sudo unshare -n` 里（先 `ip link set lo up`） | 跑 `cargo test --offline` | M1–M6 全过（M8、X10） |
| R1-14 | 默认配置 | 运行 | 没有遥测、没有自动更新、只连配置里写的地址（SEC8） |
| R1-15 | 工具输出超过 2000 行或 50KB | 经内容入口 | 日志里是截断后的文字 + 指向全文的 `Ref`，全文在内容块里（3.9、RT9） |
| R1-15 | 内容块缺了或 sha256 对不上 | 读 | 读成 `Gone{NotKept}`（D1） |
| R1-15 | 把所有内容换成占位 | 重放 | 状态不变（I6） |
| R1-17 | 门 G1 之前 | 跑 M2 | I1–I14 全过（M2） |
| R1-17 | `tests/data/golden/v1/` 里的旧日志 | 新程序打开 | 照常读；`v` 大于支持的版本就拒绝，退出码 1（S6、M4） |

---

## 3 架构总览

### 3.1 四个包和各自的栏杆（§2）

```
agent-kernel   只做决定。依赖只有 serde、serde_json。#![no_std]
     ▲
agent-runtime  只管执行。6 个接口、名字表、装配、驱动循环、订阅、测试替身
     ▲
agent-std      6 个接口的默认实现和文件格式。没有特权
     ▲
agent-cli      一个调用方（可执行文件 openagent）

Phase 3 加：
agent-vault    保险箱（库）                依赖 zeroize，不依赖别的 agent-*
agent-personal 个人助手这一包的实现        依赖 runtime、std、vault
agent-host     常驻宿主（可执行文件 agentd） 依赖 runtime、std、personal、vault
agent-control  控制面（虚拟机外）          只转发字节，不依赖 kernel
```

| 包 | 栏杆 | 谁查 | 出处 |
|---|---|---|---|
| 全部 | 依赖只许从下往上 | CI | §2 |
| agent-kernel | 无条件 `#![no_std]`；`src/` 里不许出现 `extern crate std`，没有例外 | 编译器；`tools/check_rails.sh` | §2、X3、X25 |
| agent-kernel | 所有测试放 `tests/`，源码里不写 `#[cfg(test)]`（四个包都一样） | `tools/check_rails.sh`（规则 `no-cfg-test`） | X3 |
| agent-kernel | `#![forbid(unsafe_code)]`；clippy `deny`：`wildcard_enum_match_arm`、`unwrap_used`、`expect_used`、`panic`、`indexing_slicing` | clippy `-D warnings` | X14 |
| agent-kernel | 依赖白名单 11 个包：itoa、memchr、proc-macro2、quote、serde、serde_core、serde_derive、serde_json、syn、unicode-ident、zmij | `tools/check_rails.sh` 逐行比 `deps.allow` | X14、X25 |
| 全工作区 | 不许开 `serde_json/preserve_order` | `tools/check_rails.sh` | X14、X25 |
| agent-kernel | 不认识任何名字对应的实现；做决定不读内容（K0） | 向量测试、I6 | §2、K0 |
| agent-runtime | 不认识任何文件格式；testkit 只有内存假件，不含 HTTP | 代码评审；依赖 | §2、R19 |
| agent-std | 没有 runtime 不给第三方的能力；`tools/`、`ext/` 里不许 `std::fs`、`tokio::fs`、`std::process`，都走 `Env` | `tools/check_rails.sh` | §2、D10、RT6 |
| agent-cli | 只是一个调用方，说同一对“命令和更新” | — | §2、§10 |
| agent-control | 只转发字节，不依赖内核 | 依赖 | §2、N72 |
| 全工作区 | 平台专有的写法（`cfg(windows)`、`cfg(unix)`、带 `target_os` 或 `target_family` 的 `cfg`、`std::os::`）只许出现在文件名是 `os.rs` 或 `os_*.rs` 的文件里；现在四个：`agent-runtime/src/os.rs`（冻结、交付时就是真实现）、`agent-std/src/env/os_spawn.rs`、`agent-cli/src/os_signals.rs`、`agent-cli/src/os_box.rs`；不许在别的测试文件里用 `cfg` 按系统关掉测试，只在一个系统上成立的测试放 `tests/os_*.rs`，在那里用 `#[cfg(unix)]`、`#[cfg(windows)]` 标 | `tools/check_rails.sh` | X26 |
| agent-cli | 不许依赖 Phase 3 的四个包（`agent-host`、`agent-vault`、`agent-control`、`agent-personal`），否则 Windows 的 `openagent` 编不出来 | P3-0 用 `cargo tree` 核对 | R0-5 |

- 内核和运行时为什么分两个包：`#![no_std]` 和依赖白名单都只能按包生效（§2）。两个包之间没有转换层，运行时直接用内核的类型（§2）。远程客户端（远程命令行、各种前端、别的 harness 的适配层）只需要内核包里的收发类型（`Command`、`Update`、`Progress`、`Event`），不用带上运行时和 tokio（§2）。

### 3.2 数据怎么走（4.3、R8、RT9、R10）

```
调用方命令 ─┐
           ├─▶ 信箱 ─▶ kernel::decide(&state, input, now) ─▶ Rejected(r)：回复 r，不落事件
执行器回报 ─┘                         │
                                     ▼ Accepted{events, effects}
                    store.append(id, state.last_seq, &events)   先落盘；失败就停掉这个会话（R13）
                                     │
                    state = events.fold(state, evolve)           状态只由事件折叠（总原则 1）
                                     │
                    发布(events)：先订阅方（不等），再逐条等钩子 4
                                     │
                    for fx in effects: spawn(执行器(fx))
                                     │
        effects/{prepare,model,gate,exec}.rs：async fn(ctx, effect) -> Input
                                     │   每个 effect 恰好回一个输入（R10）
                                     └──────────────▶ 回到信箱
```

- R10：每个发出去的 effect 恰好回一个输入，被中止的也回：模型可以回 `ModelDone`，也可以回 `ModelFailed{Cancelled}`，两种都因 epoch 作废，带的用量按 U 照记；工具回它自己的结果或 `Unknown`。`Abort` 时先给工具发取消信号，等 `abort_grace_ms`（默认 2000），还没回就丢掉它、报 `Unknown`（§19 N88）。
- 发布的顺序（4.3）：一批事件落盘、折叠之后，先发给订阅方（不等）；再逐条调钩子 4（按 seq；每条事件按配置顺序逐个扩展调，等它返回、出错或超时）；最后才起这一批的 effect。保证：任何 effect 开始时，它那一批和之前所有事件的钩子 4 都已经调完，扩展在钩子 1、2、3 里看到的自己的状态不会落后于日志。代价：钩子 4 要快；一个每次都超时的扩展会让每条事件多等一个时限（R7），Phase 1 不做“连续超时就停用”。
- 外面来的内容进系统只有一个入口 `ingest.rs`，顺序固定：钩子 3（遮盖）→ 截断（调内核的截断函数）→ 被截断的输出的完整版存成内容块 → 落事件。内容块先写，引用它的事件后写（R8、RT9）。`ingest` 只负责“被截断的输出的完整版”这一样；图片和别的二进制由产生它的一方先存成内容块（工具用 `ctx.blobs.put`，调用方用 `Blobs::new(store, session).put`），再在内容里按引用放（`Block::Image{blob}` 或 `Block::Ref{blob, preview}`）。两个内容块上限由 Store 把关（D1、SEC12）。
- 上下文固定五步拼：系统提示词（装配时定）→ 历史（内核的视图）→ 每轮注入（钩子 1，落成 `Inbound(origin=Extension)`）→ 取内容（`Ref` 换内容，`Gone` 换占位话；非 `Ok` 的工具结果在最前面加一行固定的英文，不落盘）→ 按厂商整形（4.5）。图片块发不出去的，换成一行固定的占位文字，不让整次调用失败（4.5 第 5 步）。发不出去指：模型条目不收图；类型不在该协议的类型表里或单张超过该协议的字节上限；从文件头认不出类型和宽高、认出来的类型和内容块记的不一样、任何一条边超过 8000 像素；不在这次请求的图片窗口里。图片窗口：一次请求最多 20 张，取最新的，按 10 张一跳；窗口里从新往旧按字节数加，超过 15000000 字节的那一张和比它旧的都换占位。图片的字节由运行时在发调用前读好，放进请求的 `images`（键是内容块的 hash；`caps.images` 为真才读，读不到的不放）；Provider 只看请求里的数据，不碰 Store。
- 非 `Ok` 的工具结果加的那一行（4.5 第 4 步，§19 N87）：`Error` 不加；`Denied` 加 `[The call was not run: permission was denied.]`；`Skipped` 加 `[The call was not run: the run was stopped first.]`；`Unknown` 加 `[The call was started, but its outcome is unknown. It may or may not have taken effect. Check before retrying.]`。协议里有 `is_error` 的，这四种状态都置真。
- 视图规则 VW4、VW8 和固定句子（3.8 原文；§19 N86、N108、N109）：
  - VW4 对任何 `upto` 都有定义。对每条助手消息 A，记 `end(A)` = A 那一批工具调用在 `log[..=upto]` 里最后一条结果的 seq；A 没有工具调用，或一条结果都还没有，`end(A) = A.seq`。seq 落在 `(A.upto, end(A)]` 里的 `Inbound`，按 seq 顺序排在 A 整块的后面；A 整块 = A 和它在 `log[..=upto]` 里已有的全部结果（结果按 VW3 的调用顺序排，所以整块的最后一项不一定是 seq 为 `end(A)` 的那条）。别的 `Inbound` 留在原位。例：日志 `1 SessionStarted, 2 Inbound, 3 助手消息(调用 c0、c1；upto=2), 4 Usage, 5 Inbound, 6 ToolResult(c1), 7 ToolStarted(c0), 8 ToolResult(c0)`，`upto=8` → `Inbound 2，助手消息 3，c0 的结果（seq 8），c1 的结果（seq 6），Inbound 5`。内核只在一批结果都齐了之后才调模型，“一批还没完”只在测试和界面里出现。参考模型的写法和这条在“一批已收尾”“一批没收尾”两种视图上排出来的都一样，模型的 README 写明这一点，不用改实现。
  - VW8 改过的参数（`Approve{edited_args}`）不改 `ToolCall` 块。写入时机在落盘前：运行时给一个改过参数的调用造 `ToolDone` 时，加一句 `[The approver changed the arguments to: <json>]`，三种结果都加：`Ok`、`Error` 在 `content` 最前面加一个 `Text` 块；`Unknown{note}` 没有内容字段，加在 `note` 最前面，后面跟一个换行再接原来的说明（原来的说明是空的就只有这一句）。`<json>` 是 `serde_json::to_string` 的紧凑写法，键按字典序（`serde_json` 默认的映射是有序的；运行时的测试用一个多键的参数逐字比）。内核自己造的结果（`Denied`、`Skipped`、`Unknown`，以及 `Invalid` 变成的 `Error`）不加：内核的状态里不放参数（参数在日志里），造不出这一句。已知的缺口：立刻停、结束、崩溃恢复落下的 `Unknown`，以及批准人改完参数后被闸门判成不合法或拒绝的调用，模型看不到“参数被改过”；这几种情况下一步都有人在场（叫停的人、恢复后决定要不要继续的人、下一次批准的人），重试也还要过闸门，所以只是少一句说明，不是安全问题。视图只借用日志，不造句子。
  - 给模型看的固定句子、系统自己写进事件的文字（内核写的 T2 那两句、运行时写的 VW8 那句）、运行时发给调用方的固定提示（R16 重试那句），一律英文，逐字写在 spec 里，测试逐字比；spec `12-errors.md` 汇总成一张表。
  - 内核写的 T2 那两句是 `compaction cut <upto> is not a legal cut`、`context overflow: compaction produced no result`（3.7 T2）。

内核两个纯函数和骨架定下的签名（3 开头、3.7、3.8、3.9）：

```rust
pub fn decide(state: &State, input: Input, now_ms: u64) -> Step;   // Step = Accepted{events, effects} | Rejected(Reject)；Step 不做序列化
pub fn evolve(state: State, event: &Event) -> State;               // 全函数；不认识的事件只推进 seq
pub fn view(log: &[Event], upto: Seq) -> Vec<ViewEntry<'_>>;      // ViewEntry 只有四种：Summary、Inbound、Assistant、ToolResult
pub fn wave(calls: &[Concurrency]) -> usize;                       // 第一波的长度
pub fn conflicts(a: &Concurrency, b: &Concurrency) -> bool;        // 冲突规则（W）
pub fn truncate(text: &str, limits: &TruncateLimits, mode: TruncateMode) -> Truncated; // 方式只有 HeadTail 一种
// decide/ 下每条规则：fn(&mut Tx, 字段) -> Result<(), Reject>；decide/mod.rs 只做分派和分派之后的规则 U
pub enum Concurrency { Shared, Keyed { key: String }, Exclusive }
pub enum EffectClass { ReadOnly, LocalWrite, Exec, External }      // 判断不了就是 External
```

- 注：这几个签名和骨架源文件（`crates/agent-kernel/src/`）逐字一致；骨架里已有名字的类型一律用骨架的名字（SP2），spec 用 include 引用、不手抄（X22）。
- `view` 的入参约定（3.8 原文）：`log` 是按 seq 升序、中间不缺的一段事件：或者从 seq 1 起；或者是一段后缀，它的第一条的 seq 不大于 `k + 1`，`k` 是这段里 seq 不超过 `upto` 的最后一条 `Compacted` 的 `upto`（这条 `Compacted` 必须在这段里）。段里没有 seq 不超过 `upto` 的 `Compacted` 时，这段必须从 seq 1 起。两种给法算出的视图相同：`view` 只读 seq 大于 `k` 的事件和这条 `Compacted` 本身（VW1）。实现不许把下标当 seq 用（`log[i].seq` 不一定是 `i + 1`）。`view` 不检查这一条（它没有出错的出口）；给错是调用方的错。Phase 1、2 的运行时一直给从 seq 1 起的整段。
  - 向量不加条数，运行器 `run_view_vectors` 另守一条：每条向量先用整段日志算一遍。`given` 里有 seq 不超过 `upto` 的 `Compacted` 时，再用后缀算一遍：后缀从 seq 等于 `k + 1` 的那条起（`k` 是最后一条这样的 `Compacted` 的 `upto`）。两遍都必须等于 `expect_view`。
  - 理由：参考模型的 `view` 本来就只读压缩边界之后的事件，放宽不改任何结果。趁 `view` 还没写就把约定定准，Phase 3 做长会话时内核不用动（P3-1）。原来写“`log` 是从 seq 1 起的全部事件”，和第 11 节“长会话时驱动只留最后一次压缩边界之后的事件”打架（§19 N122）。

### 3.3 11 种事件（3.3）

信封 `Event { v: u16, seq: Seq, at_ms: u64, body }`，`v = 1`（S1）。

| # | 事件 | 一句话 |
|---|---|---|
| 1 | `SessionStarted { session, root, names, limits, labels }` | 会话开头：根目录、装配用的名字、预算上限（步数、花费）；Phase 2 加 `parent` |
| 2 | `Inbound { origin, content[], labels, request_id }` | 用户一侧进来的一条消息；来源 `User`、`Assistant{session}`、`Trigger{name}`、`External{source}`、`Extension{name}` |
| 3 | `AssistantMessage { content[], stop, model, upto, labels }` | 模型的一次回答；`upto` 是这次发出去的视图截到哪条 seq |
| 4 | `ToolStarted { call, grant }` | 一个调用开始；落盘之后才许执行；`grant = { by: Rule \| Approval, reason }`，`Approval` 不带 `of`（是哪一次批准，从日志里的 `Resumed{Approval{of, decisions}}` 看）；两种情况 `reason` 都取 `Gated` 里这个调用的 `Allow{reason}`（T5、§19 N83） |
| 5 | `ToolResult { call, status, content[], labels }` | 一个调用的结果；`status` 是 `Ok`、`Error`、`Denied`、`Skipped`、`Unknown` |
| 6 | `Suspended { reason }` | 停下：`Approval{asks}`、`Paused`、`Budget{kind}`、`Interrupted{cause}` |
| 7 | `Resumed { cause }` | 继续：`Approval{of, decisions}`、`Continue`、`Budget{limits}`（新上限，绝对值） |
| 8 | `Compacted { upto, summary[], labels }` | 压缩：`upto` 之前换成摘要；`upto` 一定是合法切点（I11） |
| 9 | `Usage { model, served_by, input_tokens, output_tokens, cache_read, cache_write, context_used, context_window, cost_micros, call }` | 一笔用量；`call` 有值表示是工具报的（R12 口径） |
| 10 | `Custom { owner, kind, data }` | 扩展和运行时自己的状态；`owner` 由运行时填（N29） |
| 11 | `Ended {}` | 永久关闭，之后任何输入都拒绝 |

输入 11 种（3.4）：调用方给 `Send`、`Resume{cause: ResumeCause}`、`Cancel{mode: CancelMode}`；运行时给 `Recover`、`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`Gated`、`ToolDone`、`CustomEmit`。
要做的事 5 种（3.5）：`Prepare{epoch, force, cuts}`、`CallModel{epoch, upto}`、`Gate{epoch, calls, approved}`、`Exec{call}`、`Abort`。
阶段 6 个（3.6）：`Idle | Model | AwaitApproval{susp_seq} | Exec | Stopped{why} | Ended`（`why` 的类型 `StopWhy` = `Paused | Budget{kind} | Interrupted{cause: StopCause}`）。状态里不放出错文字：`StopCause = Cancelled | Crashed | Failed{class}`，比事件里的 `InterruptCause` 少了 `Failed` 的 `message`；I6 不留例外（3.6、§19 N84）。调用状态 3 个（`CallState`）：`Pending | Running | Done`；`Batch { msg, calls: Vec<BatchCall>, asks, approved }`，`BatchCall { id, state }`。
对外状态（3.3、3.6）：`Status` = `Idle | Running | Suspended{reason} | Interrupted{cause, of} | Ended`；`reason`（`SuspendKind`）= `Approval{of} | Paused | Budget{kind}`；`Interrupted` 的 `cause` 是 `StopCause`，不带出错文字，`of` = `state.epoch`（让它停下的那条 `Suspended` 的 seq），要出错文字的调用方用 `subscribe(of)` 取那条事件。事件里的 `InterruptCause`（`Cancelled | Crashed | Failed{class, message}`）不变。
运行时给的输入 `PrepareFailed { epoch, message, usage: Option<Usage> }`：压缩器已经花了钱、之后失败的，用量放进 `usage`（3.4、R7）。
过期回报的用量（规则 U，3.7）：`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`ToolDone` 被规则以 `Stale` 拒绝而带着用量时，改为接受：只落一条 `Usage`（`ToolDone` 的带 `call`），不发任何事，阶段和 epoch 不动；别的拒绝原因（含 `Ended`）不变。规则 U 写在 `decide/mod.rs`，分派之后。对应不变量 I14：会话没 `Ended` 时，每个带用量的回报恰好落一条 `Usage`；记不到的只有两种：`Ended` 之后才回来的、进程崩溃时还在途的（3.10）。

### 3.4 6 个接口（4.1、R1–R5）

| 接口 | 一句话 |
|---|---|
| `Provider` | 发一次模型请求，流式回增量；重试、退避、错误归类在这里做（STD1） |
| `Env` | 根目录、路径解析（返回规范路径，出根就报错，只读根除外）、起进程（`ExecCommand` 两种：`Program`、`Shell`）；read/write/metadata/read_dir；七个方法都没有默认实现，每个 Env 都要自己写（R14、R1） |
| `Store` | 一个会话一个写入者（调用 `append` 前必须拿着 `WriterLock`）；按期望序号整批追加；读事件；按会话存取内容块，两个内容块上限由它把关（R13、D1） |
| `Tool` | `spec`、纯函数 `inspect`（报 `CallInfo`）、`run(ctx, args) -> ToolOutcome`（R2） |
| `Extension` | 装配时交工具和提示词段；4 个钩子：每轮注入、闸门、落盘前遮盖、只看事件；四个钩子和 `assemble` 都返回 `Result`；五个方法都有默认实现（R5、R7） |
| `Compactor` | 从内核给的 `cuts` 里选一个切点做摘要，或不压（R21） |

签名（4.1 原文；运行时的骨架定稿后以骨架和 spec `04-runtime-contracts.md` 为准）：

```rust
#[async_trait] pub trait Provider: Send + Sync {
    async fn stream(&self, req: ModelRequest, cancel: CancelToken) -> Result<ModelResponse, ModelError>;  // 增量的出口在 req 里（R1）
}
#[async_trait] pub trait Env: Send + Sync {
    fn root(&self) -> &Path;
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError>;
    async fn exec(&self, spec: ExecSpec, out: OutputSink, cancel: CancelToken) -> Result<ExecStatus, EnvError>;  // OutputSink 是具体类型，按值传（R1）
    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError>;
    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError>;
    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError>;
    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError>;
}
#[async_trait] pub trait Store: Send + Sync {
    async fn create(&self, id: &SessionId) -> Result<(), StoreError>;
    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError>;
    async fn append(&self, id: &SessionId, expected: Seq, batch: &[Event]) -> Result<(), StoreError>;
    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError>;
    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError>;
    async fn put_blob(&self, id: &SessionId, bytes: &[u8], meta: BlobMeta) -> Result<BlobRef, StoreError>;
    async fn get_blob(&self, id: &SessionId, r: &BlobRef, range: Option<Range<u64>>) -> Result<BlobRead, StoreError>;
}
#[async_trait] pub trait Tool: Send + Sync {
    fn spec(&self) -> ToolSpec;
    fn inspect(&self, args: &Json) -> Result<CallInfo, String>;
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome;
}
#[async_trait] pub trait Extension: Send + Sync {
    fn name(&self) -> &str;
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> { /* 默认：什么都不交 */ }
    async fn before_model(&self, ctx: &HookCtx) -> Result<Vec<InboundDraft>, ExtError> { /* 默认：不注入 */ }
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> { /* 默认：Ok(Allow) */ }
    async fn before_persist(&self, ctx: &HookCtx, src: ContentSource, content: Vec<Block>) -> Result<Vec<Block>, ExtError> { /* 默认：原样返回 */ }
    async fn on_event(&self, ctx: &HookCtx, event: &Event) -> Result<(), ExtError> { /* 默认：什么都不做 */ }
}
#[async_trait] pub trait Compactor: Send + Sync {
    async fn maybe_compact(&self, ctx: &CompactCtx) -> Result<Option<CompactionDraft>, CompactError>;
}
pub struct CallInfo { pub concurrency: Concurrency, pub effect: EffectClass, pub paths: Vec<PathAccess>, pub summary: String }
pub struct ExecSpec { pub command: ExecCommand, pub cwd: Option<String>, pub pass_env: Vec<String>, pub timeout_ms: Option<u64>, pub stdin: Option<mpsc::Receiver<Vec<u8>>> }
pub enum ExecCommand { Program { program: String, args: Vec<String> }, Shell { command: String } }
pub struct CompactError { pub message: String, pub usage: Option<Usage> }  // 出错之前已经花掉的用量，运行时放进 PrepareFailed.usage（R7、R21）
```

- 上下文类型没有生命周期参数、可克隆（里面是 `Arc`）、标 `#[non_exhaustive]`；`ToolCtx` 按值传，`&HookCtx`、`&AssembleCtx`、`&CompactCtx` 按引用传（R1）。
- 接口里的出口（`ToolCtx.progress`、Provider 的增量出口、`Env::exec` 的输出出口）都是运行时自己的具体类型（包一个 tokio 的发送端），可克隆、`Send + Sync + 'static`、按值传；接口方法的参数里不出现 `&dyn`（R1）。
- 三种出口的语义（R1、§19 N90、N101）：
  - `DeltaSink`（模型增量）、`ProgressSink`（工具进度）可以丢：接收方慢了就丢（满了丢最旧的），不等，不阻塞工具。
  - `OutputSink`（`Env::exec` 的输出）不丢，满了就等（有背压）；公开构造函数 `OutputSink::channel(capacity) -> (OutputSink, OutputReceiver)`，工具和 MCP 客户端自己建；`OutputSink::output` 是 `async`、参数 `Vec<u8>`（有背压就得等，不能跨等待借用）；`OutputStream`（`Stdout | Stderr`）只表示是哪一路输出，不是接收端；bash 工具自己把读到的片段转给 `ProgressSink`。
  - 事件不能丢。理由：MCP 走 stdio，一个字节都不能丢；界面上的进度丢几条没关系。
- 钩子“出错”指三种情况，处理一样：返回 `Err`、这次调用 panic、超时（R7）。钩子 4 在处理 `hook_failed` 事件时再出错，不再记新的 `hook_failed`，只写诊断出口（R7）。
- `ExecCommand`：`Program` 直接起程序、不经 shell（MCP 服务、技能脚本用）；`Shell` 把一行命令交给这个环境的 shell（bash 工具用）。用哪个 shell、程序怎么找，只有 Env 自己知道；只有 `Shell` 命令会改 Env 记住的目录（R1、D12、STD2）。
- 带函数体的具体类型放在 `agent-runtime/src/handles.rs`：`DeltaSink`、`DeltaReceiver`、`OutputSink`、`OutputReceiver`、`ProgressSink`、`ProgressReceiver`、`Blobs`（本会话的内容块口，R3）、`Emitter`、`CancelToken`、`CancelSource`、`ModelCaller`、运行时句柄 `RuntimeHandle`，以及 `impl ToolCtx { add_usage }`；另有会话编号的检查函数 `is_session_id`（G12）。三种出口各有一个 `channel(容量)` 构造函数，返回出口和它的接收端。`handles.rs` 在交付的骨架里就是真实现、冻结、不归卡（X2）；`traits.rs` 只留 6 个 trait、纯数据类型、trait 里真实的默认实现；`lib.rs` 里 `pub use` 出来，对外路径不变（R1、§19 N89、N103、N117）。
- `agent-runtime/src/guard.rs` 的 `guarded(call, limit)`（交付时就是真实现、冻结，配自测）：单独开一个 tokio 任务跑这次调用，接住 panic，`limit` 到了就中止任务，返回的 future 被丢掉时里面的任务一起中止；失败分三种 `GuardFail`：`Panicked{message}`、`TimedOut`、`Cancelled`（只在 tokio 运行时关停时出现）。运行时调用外来代码的每一处（工具的 `inspect` 和 `run`、四个钩子、`assemble`、压缩器、Provider 的 `stream`）都只经它调用；工具 `run` panic 记 `Unknown`，`inspect` panic 记 `Invalid`，Provider panic 回 `ModelFailed{class=Invalid}`；工作区的构建配置不许设 `panic = "abort"`（R10）。
- `agent-runtime/src/os.rs`（交付时就是真实现、冻结，X26）：平台相关的全部写法：主目录和全局目录、真实路径（含还不存在的路径，`real_path_or_new`）、路径写法（`display_path`）、Windows 名字检查和保留设备名、Windows 上根目录的检查（`root_problem`）、找 shell、找可执行文件（`find_program`）、目录落盘、改名重试、环境变量白名单的默认清单。`Env::resolve` 用到的各步（`user_path`、`path_problem`、`real_path_or_new`、`real_path_problem`）都在这里（G7、STD2、§17）。
- `Env::resolve` 的完整顺序（STD2、R14）：`os::expand_home` → `os::user_path` → `os::path_problem` → 相对路径接到会话根目录后面 → `os::real_path_or_new` → `os::real_path_problem` → 和会话根目录、只读根按路径段比。还不存在的路径由 `os::real_path_or_new` 取最深的已存在的那一段的真实路径、再接上后面各段，其中出现 `..` 或那一段是悬空的符号链接都是错。
- 找 shell（本地 Env 建的时候，STD2）：Unix 是配置 `[env.local] shell` → PATH 里的 `bash` → `/bin/sh`；Windows 是配置 → Git 的几个安装位置的 `bin\bash.exe` → PATH 里放着 `git.exe` 的目录往上一层和两层的 `bin\bash.exe` → scoop 的 Git → PATH 里的 `bash.exe`（跳过 `\Windows\System32`、`\Windows\Sysnative`、`\WindowsApps`，那是 WSL 的入口）。找 shell 和找程序的结果一律是绝对路径，`PATH` 里的空段、`.`、相对目录都跳过；`os::find_program` 在 Windows 上按 `PATHEXT` 找，名字带扩展名时先按原样找；收到带分隔符的相对名字返回 `None`，本地 Env 先把它接到会话根目录后面再查。找不到 shell，本地 Env 起不来（`EnvError::Unavailable`）。
- jsonl Store（D1、D2）：写锁是日志旁边另放的锁文件 `<会话目录>/<session_id>.lock`（`File::try_lock` 上在它上面，不锁日志本身），建了就不删，放锁时显式解锁再关文件（Windows 上只关不解，锁由系统稍后解开；被杀的进程留下的锁同样稍后才解开，紧跟着拿锁可能还拿到一次 `Locked`），三个系统同一种做法；理由是 Windows 的文件锁是强制的，锁住日志别的句柄连读都读不了。目录落盘只在 Unix；Windows 上改名失败、原始错误码是 5、32、33 的重试，最多 5 次，间隔 10、20、40、80、160 毫秒。两个内容块上限在建 Store 时给：`JsonlStore::new(dir, blob_max_bytes, blob_session_max_bytes)`；单块超限报 `StoreError::BlobTooLarge{limit}`，总量超限报 `BlobQuota`。本进程没拿着这个会话的写锁时，`append` 返回 `Locked`、什么都不写；截掉日志末尾的半行只在拿到锁之后的恢复里做。理由：别的进程可能正拿着锁在写那一行，不拿锁就截会截坏它（D2）。文件分开：入口 `store/jsonl.rs`（字段、构造、七行转调，交付时就是真实现、冻结）加 `jsonl_line.rs`（行格式）、`jsonl_lock.rs`（写锁和截半行）、`jsonl_log.rs`（建、追加、读、列）、`jsonl_blobs.rs`（内容块），各归一张卡（§17）。
- `Env` 的七个方法都必须实现，没有默认实现（R1、§19 N122）。四个文件方法（`read`、`write`、`metadata`、`read_dir`）的约定每个实现都一样，其中 `write` 一律把缺的上级目录建好（`write` 工具靠它，`Env` 没有单独的建目录方法）。本地的四个函数放在 `agent-std/src/env/local_files.rs`：`read(path, range)`、`write(path, bytes)`、`metadata(path)`、`read_dir(path)`，都是 `pub(crate) async fn`；`LocalEnv` 的四个方法各一行转调。`write` 先建目录、写临时文件、落盘、保住原来的权限、改名、同步目录。要本地行为的 Env 自己包一个 `LocalEnv` 转调。本地 Env 分三个文件、各归一张卡：`env/local.rs`（建、`resolve`）、`local_files.rs`（四个文件方法）、`local_exec.rs`（`exec`）（R1、STD2）。理由：默认实现以进程自己的身份读写本机磁盘。远程或沙箱的 Env 少重写一个方法也编得过，然后悄悄读写宿主的盘。改成必须实现，漏写就编不过。原来四个方法有默认实现、函数体在 `agent-runtime/src/env_default.rs`，`LocalEnv` 只重写 `write`（§19 N106 定的，N122 改了）。
- `EnvError` 给模型看的文字只有一个出处：它的 `Display`（六句，原文在 `05-runtime-driver.md` 的闸门一节）。闸门、所有工具和命令行给人看的报错都用它；要补上下文写成“上下文: 原文”，不另写一套（R1、§19 N122）。
- 执行器的上下文 `EffectCtx` 放在 `agent-runtime/src/effect_ctx.rs`（只有类型，交付时就是真实现、冻结）。执行器读日志只有三种读法：经 `agent_kernel::view`、经 `find_call`、从后往前按事件种类找（例如 `Prepare` 找最后一次 `Usage`），不按下标取；理由：Phase 3 第 17 步做长会话时，驱动只在内存里留最后一次压缩边界之后的事件，执行器不用跟着改（第 11 节、P3-1）。句柄背后在真运行时这一侧的实现（`Emitter`、`ModelCaller` 的 `LiveEmitLink`、`LiveModelLink`，以及默认的时钟、编号生成器、秘密来源）在 `links.rs`（归卡）；`LiveModelLink` 自己带一个 `Blobs`，给请求读图片字节。
- `ToolCtx { session, call, env, blobs, cancel, progress, emit, rt }`；`blobs` 的类型是 `Blobs`：`get(hash, range)` 只读本会话日志里引用过的内容块，`put(bytes, media_type)` 存一个内容块到本会话（产生图片或别的二进制的工具先 `put`，再在结果里引用）（R3、RT9）。加方法 `add_usage(usage)`：可以调多次，运行时加总成一条（token 数和 `cost_micros` 相加，`model`、`served_by`、`context_used`、`context_window` 取最后一次的；R2）；`rt` 只有 `start`、`open`、`send`、`continue_`、`cancel`、`subscribe`、`status`，没有批准、没有加预算（R3、RT6）。
- `HookCtx`：会话编号、只读状态、`env`；没有运行时句柄（R4）。
- `AssembleCtx`：`session`、`config`（这个扩展在配置里的那张表）、`env`、`ro_roots`（这个会话的只读根，和建 `env` 时交给 `EnvFactory` 的那一份相同；要再开同一个根目录的子会话的扩展，把它原样传给子会话，G5）、`own_events`（这个扩展以前落过的 `Custom` 事件，按 seq 排）；没有运行时句柄（R17）运行时的 `assemble()`（运行时自己的装配函数，不是 `Extension::assemble`）带参数 `ext_config: &BTreeMap<String, Json>`（配置里各扩展的 `[ext.<名字>]` 表），每个扩展拿到自己那张（4.4、§19 N106）；另带参数 `ro_roots: &[PathBuf]`（放在 `env` 后面、`log` 前面；`start` 传 `cfg.ro_roots`，`open` 传 `over.ro_roots`），原样填进每个扩展的 `AssembleCtx.ro_roots`；testkit 的 `assemble_ctx(env, config, own_events)` 签名不变，`ro_roots` 填空的（4.4、§19 N122）。
- `CompactCtx`：`cuts`（内核给的合法切点，升序）、`force`、当前视图和用量；`cuts` 为空就不压；另带 `model: ModelCaller`（R21）。用量 = 从日志末尾往前找到的第一条 `call` 为 `None` 的 `Usage` 事件的内容；往前找的路上先碰到 `Compacted` 就停，算没有（`None`）；找不到也是 `None`。理由：最后一次压缩之前的用量说的是压缩前的上下文（紧挨在 `Compacted` 前面的那条还是压缩器自己那次调用的用量，T2 先落 `Usage` 再落 `Compacted`），拿它判断会让刚压过的会话再压一次；这样找，在整段日志和压缩边界之后的后缀上结果一样（R21、§19 N122）。
- `ModelCaller`（`handles.rs`）一个方法：`async fn call(&self, model: Option<&str>, system: String, messages: Vec<ModelMessage>) -> Result<ModelResponse, ModelError>`；`model = None` 用会话当前的模型条目；不带工具；密钥、取消、条目查找都由运行时在里面做。summary 压缩器用它调 `[roles] small`（STD6）；压缩花的用量放进 `CompactionDraft.usage`（R21）。
- 构造运行时要给的三样之外，另有一样可选的诊断出口 `Diagnostics`（一个方法 `fn line(&self, text: &str)`；`RuntimeParts.diagnostics: Option<Arc<dyn Diagnostics>>`），和时钟、编号生成器、秘密来源同类，不进名字表；“6 个接口”不变。`--debug` 时命令行给一个写 stderr 的实现（RT1、第 7 节、§19 N106）。

### 3.5 13 张表（5.2）

| # | 表 | 类 | 一句话（Phase 1 / 2 加 / 3 加） |
|---|---|---|---|
| 1 | 模型协议 | 代码 | `openai_compat`、`anthropic` / — / `attested`（第 22c 步做了才有） |
| 2 | 工具 | 代码或进程 | read、write、edit、bash / grep、find、ls、agent / browser、schedule（schedule 见 P3-3） |
| 3 | 扩展 | 代码 | instructions、skills、permissions、mcp / agents / memory、redact、limits、remote_mcp、stop（stop 由宿主登记，见 P3-4） |
| 4 | 执行环境 | 代码 | local / — / vm |
| 5 | 存储 | 代码 | jsonl / — / db |
| 6 | 压缩器 | 代码 | summary、none / — / personal |
| 7 | 模型 | 文件 | 内置 `models.toml` / — / 加密环境里的那一条 |
| 8 | skills | 文件 | 机制 / — / 助手自己写的 |
| 9 | 提示词 | 文件 | system、compact、4 个工具说明 / coding、4 个工具说明 / personal、compact-personal |
| 10 | 权限档 | 文件 | default、readonly / — / personal |
| 11 | MCP 服务 | 文件 | 本地进程 / — / —（远程 MCP 是扩展 `remote_mcp`，配置在 `[ext.remote_mcp.servers.<名字>]`，P3-1） |
| 12 | 角色 | 文件 | — / 机制 + 一个示例 / lead、checker、memory-keeper |
| 13 | 命令 | 文件 | — / 机制 + 一个示例 / — |

- 代码类 6 张在 `agent-runtime/src/registry.rs` 的通用 `Table<T>` 里；文件类 7 张由 `agent-std/src/config/` 按层读（5.1）。内核里没有名字表（5.1）。
- 存储表不去掉（5.2）：六个接口的实现都经名字表接进来，存储单独走一条路反而多一种写法；Phase 3 有第二个实现（db），和 jsonl 之间搬会话时要两个都在。
- 六条规矩（5.3）：一种东西一张表、按名字排序；来源三种（编译进来的 Rust 每包一个 `register`、md 或 toml 文件、另一个进程，进程带来的工具名 `<服务名>__<工具名>`）；文件类按层覆盖（内置 < 全局 < 包 < 项目），代码类重名报错；会话只引用名字；`openagent list <表>` 列来源和覆盖；层分可信和不可信。

### 3.6 7 个调用（4.2、R15）

| # | 调用 | 一句话 |
|---|---|---|
| 1 | `Runtime::start(cfg: SessionConfig)` | 开新会话；`SessionConfig` 可带调用方指定的会话编号和 `ro_roots` |
| 2 | `Runtime::open(store, id, over: Overrides)` | 重开已有会话：按 `SessionStarted` 的名字重新装配，走 `Recover`；`Overrides` 改不了根目录 |
| 3 | `Runtime::list(store)` | 列会话：返回 `SessionMeta { id, started_at_ms, root }`（`#[non_exhaustive]`），三项都取自第一条事件 |
| 4 | `Session::send(inbound, request_id)` | 发一条消息 → `Input::Send`（T1） |
| 5 | `Session::resume(cause: ResumeCause)` | `ResumeCause` = `Continue`、`Approval{of, decisions}`、`Budget{limits}`，和 `Resumed` 事件的 `cause` 同一个类型（T6、T12、T13） |
| 6 | `Session::cancel(mode: CancelMode)` | `Graceful`、`Now`、`End`（T9–T11） |
| 7 | `Session::subscribe(from: Seq)` | 给出 `seq >= from` 的事件再接实时；`from = 1` 从头；慢了收到 `Lagged{resume_from}`，原样传回；订阅流另有两个只读的取值 `head()`、`settled()`（RT8） |

- `status()` 是只读查询，不算在七个里（R15）。
- `start` 遇到编号已经在的会话不立刻报错：照常拿锁（被占是 `Locked`），拿到后读日志，空的（上次 `start` 做到一半进程没了，`SessionStarted` 还没落）当新会话接着开，不空才是 `Store(Exists{id})`。`open` 遇到空会话报 `Corrupt`。理由：不这样，崩在那一步的编号就永久不能用了，而自己定会话编号的调用方（工厂按任务编号开会话）会拿同一个编号重试（4.2、§19 N122）。
- 主动关掉一个没结束的会话 Phase 1 不提供；Phase 2 在骨架 PR 里加 `close`，和 `status` 一样不经过内核、不算在七个里：`Session::close(&self)`（异步，没有返回值）、`RuntimeHandle::close(&self, id) -> Result<(), RuntimeError>`（没打开是 `NotOpen{id}`）；收尾全部做完才返回，再关一次什么都不做；关掉以后 `send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`，`message` 是固定的 `session closed`，`subscribe` 的第一项是 `Err(Stopped{同一句})`（R15、RT11、P2-A）。
- 再 `open` 一个已经打开着的会话（不管是本进程还是别的进程打开着）一律返回 `Store(Locked)`；本进程里要共用就克隆 `Session`，或者用运行时句柄按编号发命令（RT11）。
- 驱动循环退出有三种情况：落盘失败（R13）；驱动任务自己 panic（Store panic 就是这种）；这个会话的 `Session` 克隆和运行时的表都丢掉了、也没有在途的事（`message` 是 `the session was dropped`）。`Ended` 之后不退出。三种退出走同一套收尾、同一个顺序：中止在途的事 → 放掉写锁、关掉这个会话装配出来的东西（MCP 服务的进程等）、从本进程的表里去掉 → 订阅流收到 `Err(Stopped{message})` 然后结束。循环体跑在 `guarded(call, None)` 里，外面一层等它返回再收尾。退出以后 `status()` 照旧能用，`send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`（RT11、R10）。`start`、`open` 起驱动的第一步落盘失败或 panic 时走同一套收尾，而且等收尾做完才把错误返回：返回的那一刻写锁已经放掉、表里已经去掉，同一个进程里接着再 `start`、`open` 这个编号不会碰到还没放掉的锁。从表里去掉一项时要核对它是不是自己放的那一项（表项带代号），不是就不动：收尾和下一次 `open` 可以交错，只按编号去掉会删掉后一次放的表项。`send`、`resume`、`cancel` 因为驱动停了返回 `Failed(Stopped)` 时也一样：收尾做完才返回（驱动落盘失败时不直接回复那条命令）。`start`、`open` 的调用没做完就被调用方丢掉（超时、取消）时，占位由一个守卫去掉，这个编号不会一直锁着。
- `send`、`resume`、`cancel`（以及运行时句柄上对应的三个）返回 `Result<Seq, CallError>`：成功时给接受点（这个输入被接受那一刻日志里最后一条已落盘事件的 seq；怎么用它等结果见下面的 `Settled`）。`CallError = Rejected(Reject) | Failed(RuntimeError)`。`Rejected` 是内核拒绝，什么都没落；`Failed` 是钩子 3 在 `send` 上失败（`Withheld{message}`，什么都没落）、会话已经停掉（R13）这类（R15、§19 N91、N122）。原来返回 `Result<(), CallError>`，调用方只能等“下一条 `Settled`”，会把别的输入引出的 `Settled` 当成自己的（§19 N122）。
- `SessionConfig.ask`、`Overrides.ask`：类型 `AskMode = Suspend | Deny`（默认 `Suspend`），定义在 agent-runtime；不记在日志里，重新打开时重新给（和 `ro_roots` 一样）。闸门执行器第 4 步读它（R11）。agent-std 的 `Profile.ask` 用同一个类型，命令行把权限档里的值传进来（G6）；Phase 2 的子会话直接给 `Deny`（P2-A）（4.2）。
- 下面这些形状以骨架为准，基线不另写：`EnvFactory`、`register(reg, cfg, session_dir)`、`RuntimeParts`、`RuntimeOptions.ext`、`LimitsSection` 的默认值、`ExecSpec`、`ExecStatus`、`WriterLock`、`UpdateStream::next` 的返回类型（4.2）。`ModelRequest` 以骨架为准（带 `models`、`secrets`，以及运行时读好的图片字节 `images`，见 4.5 第 5 步），R12 不变。
- 命令和更新是内核 `wire.rs` 里的类型，库、`--json`、Phase 3 宿主接口共用（4.2、N60）：

```rust
pub enum Command {
    Send { inbound: InboundDraft, request_id: Option<String> },   // → Input::Send（T1）
    Resume { cause: ResumeCause },                                 // → Input::Resume（T6、T12、T13）
    Cancel { mode: CancelMode },                                   // → Input::Cancel（T9–T11）
}
pub enum Update { Event { event: Event }, Progress { progress: Progress }, Settled { status: Status }, Lagged { resume_from: Seq } }
```

- `Settled`：运行时记一个标记“欠一条停稳通知”：任何输入被接受（命令、effect 的回报、扩展和工具的 `emit`、运行时自己的内部输入；不管它产没产生事件）就置成欠。驱动循环每处理完一封信（不管这封信是被接受还是被拒）都检查一次：欠着，而且这时停稳了（钩子 4 已经调完、信箱空、没有在跑的事），就把标记清掉并发一条 `Settled{当前状态}`。所以重复 `request_id` 的 `send` 之后也发，同一个状态的 `Settled` 可能连着出现，调用方把它当成“此刻停稳了”。被拒的输入自己不引出 `Settled`（它不置标记），但不妨碍补发之前欠的：最后一个回报被接受时信箱里正排着一个会被拒的 `cancel`，那一刻信箱不空所以没发，`cancel` 被拒之后的这次检查把它补上；`Cancel{Now}` 之后回来的回报被内核拒掉（T4）时，也靠这次检查发出。原来写“被拒绝的输入不发”，照着做会在信箱里排着一个要被拒的命令时漏发，等的人挂住（RT7、§19 N122）。`start`、`open` 返回之前，第一步（落 `SessionStarted`，或 `Recover`）已经整个处理完，包括钩子 4 和那条 `Settled`；`subscribe` 补完落盘事件之后不补发 `Settled`。带对外状态 `Status`（`Interrupted` 带 `StopCause` 和 `of`，不带出错文字，要的话用 `subscribe(of)` 取那条事件）（RT7、RT8、R15）。
- 订阅流的两个只读取值（RT8），都是登记这次订阅那一刻、同一时刻取的：`head()` 是那一刻日志里最后一条已落盘事件的 seq（这次补发的事件 seq 都不大于它）；`settled()` 说那一刻会话是不是停稳的：是就给 `Some(那一刻的对外状态)`，之后收到的每条 `Settled` 都属于登记之后才被接受的输入；不是就给 `None`，这一轮停稳时的那条 `Settled` 一定会到这个订阅上（除非先收到 `Lagged`）。不用对外状态是不是 `Running` 来判断：给暂停着的会话发消息只是排队，状态一直是暂停，可停稳的 `Settled` 照样会发。运行时把 `head`、“停稳没有”连同状态、广播的发送端放在同一把锁后面；驱动停下时取走广播发送端也在这把锁里做。驱动停了以后这两个值照同样的规矩取（快照还在）：停下时还欠着一条 `Settled` 就是 `None`，调用方接着读流会读到 `Stopped`，按出错处理；不许因为驱动停了就一律给 `Some`，那样一轮中途停下会被当成停稳。用处：调用方按 `head()` 分开补发的历史和新事件（命令行续会话时只打印新的；Phase 2 的 `agent` 工具拿它当 `base`）（RT8、§19 N122）。
- 等一条命令的结果（只有这一条规矩，RT8）：接受点就是这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内，因它落的 `hook_failed` 也算在内；一条没落就是原来的最后一条）。调用方记“见过的最大 seq”，取读到的事件的 seq 和这条订阅的 `head()` 里大的；见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才是这条命令的结果，之前读到的 `Settled` 丢掉。`Lagged` 重新订阅之后，新的 `head()` 一定不小于接受点，先看 `settled()`：`Some` 就已经停稳，`None` 就接着读到 `Settled`。一次等待里又发了被接受的命令（收到停止信号时发的 `cancel`），接受点取大的。理由：`Settled` 不带归属，扩展在会话空闲时 `emit`、自己发的 `cancel`、Phase 3 的多个输入来源都会多出 `Settled`，只等“下一条”会把上一轮的当成这一轮的。命令行的 `Feed` 和 Phase 2 的 `agent` 工具都照这一条等。
- 重试的提示：Provider 要重试时经增量出口报 `ModelDelta::Retry{attempt, class, delay_ms}`（STD1）；运行时给诊断出口写一行，再发一条 `Progress::Warning`，原文 `model call failed (<class>); retrying in <秒，一位小数>s (attempt <n>)`，不落盘。理由：各种前端不开 `--debug` 也看得到“在重试”，不像卡死（R16）。`Progress` 不落盘、不过钩子 3；有扩展声明 `redacts=true` 时不发工具输出的 `Progress`（R16）。

---

## 4 四组架构细节的结论

写法：4.0 是总表，owner 提的四组问题（B1–B4）每个小问一行：结论（做 / 不做 / 推到哪个 phase）、理由一句、在基线哪一节、对应哪份 ADR。内容只取自基线。4.1–4.4 是细节，每个细问一行；证据列写评审的条目编号（评审不进仓库），基线列写节号或条目。

### 4.0 结论总表

| 组 | 小问 | 结论 | 理由 | 基线 | ADR |
|---|---|---|---|---|---|
| B1 | 内核保持无 I/O（没有网络、文件、时间、进程） | 做，Phase 0 起。时间由运行时传入（`decide` 的 `now_ms`），编号由运行时给 | 恢复只能靠重放，内核碰了 I/O，重放就和现场对不上（I5） | §0、§2、§3 开头 | ADR-0004、ADR-0003 |
| B1 | CI 查依赖白名单 | 做，P0-1 起每个 PR 查。`cargo tree -p agent-kernel -e normal --prefix none --locked` 和 `deps.allow` 逐行比，现在 11 个包；脚本 `tools/check_rails.sh` | 白名单列到间接依赖，供应链上多一个包就红 | §9 X14、§15 M9 | ADR-0022、ADR-0003 |
| B1 | 放弃 no_std、改受限 std（允许 HashMap、String） | 不做。内核是无条件的 `#![no_std]`，`String`、`Vec`、`BTreeMap` 照用；退出条件已写定，由架构师或 owner 判，执行模型不许自己退 | 编译器直接挡住文件、网络、时钟、线程，不用维护禁用名单；HashMap 遍历顺序不固定，退了也不许用；完整依赖和钉死的工具链下，带 `#![no_std]`、依赖 serde 和 serde_json 的内核编过（本机做过什么见第 8 节开头） | §2、§15、§21、§19 N71、N107 | ADR-0003 |
| B1 | 怎么降低执行模型的编译报错率 | 做，Phase 0。每个内核文件开头 `use crate::prelude::*;`；内核目录放 `AGENTS.md` 讲 no_std 写法；骨架一次写全签名和桩，出卡时原样抄进 `contract` | 剩下的代价只有一行 prelude 和内核里不能打印调试 | §2、X24 | ADR-0003、ADR-0024 |
| B2 | 名字表之外还有哪些可扩展点 | 做，按层：调用方、包（Phase 2）、6 个接口、进程、文件、字段、内核；封闭集合（11 种事件、4 个钩子点、7 个调用等）不做成可扩展的 | 封闭的集合编译器才能查漏、模拟测试才能测全 | §10 | ADR-0010、ADR-0012 |
| B2 | 多个扩展的钩子谁先谁后 | 做，Phase 1。按配置里列的顺序；钩子 2 按顺序调、取最严 `Deny > Ask > Allow`，出现 `Deny` 就不再往后调 | 一个扩展放行盖不掉另一个的拒绝 | 4.1 R6、4.3 R11 | ADR-0011 |
| B2 | 扩展能不能改参数 | 不做。钩子 2 只答放行、询问、拒绝；能改参数的只有批准人（`Approve{edited_args}`），改过的重新 `inspect`、照样过闸门 | 改参数会破坏“批准绑内容” | 4.1 R6、3.8 VW8、§9 SEC5 | ADR-0006、ADR-0011 |
| B2 | 闸门、遮盖、截断谁先 | 做，Phase 1。过闸门 → `ToolStarted` 落盘 → 执行 → 钩子 3 遮盖 → 截断 → 被截断的输出的完整版存成内容块 → 落 `ToolResult` | 先遮掉秘密再截断；全文存内容块之前已遮过 | 3.7 W、3.9、4.3 R8、RT9 | ADR-0019、ADR-0006 |
| B2 | Provider 的路由和故障切换 | 内核和运行时不做路由；跨条目的故障切换 harness 不做。同一条目内只对 `Transient`、`Overloaded` 重试 | 会话中途换厂商会丢思考块和缓存，自动切换等于悄悄降质量；要的话外面放网关，或以后加一个“按顺序试几个条目”的 Provider 实现 | §10 路由表、§6 STD1、5.7 D8 | ADR-0013 |
| B2 | 复用 LiteLLM、OpenRouter 这类网关 | 能用，不内置、不依赖。OpenRouter、LiteLLM 代理、Bifrost 都算第一档：只写配置，当成一个 OpenAI 兼容的模型条目（`base_url` 指过去）；自己要架网关先看 Bifrost，其次 LiteLLM | 不写代码就能接；`served_by` 记实际应答的模型，花费按它算 | 5.7 D8、R12 | ADR-0013 |
| B2 | Env 的组合和降级 | 组合做（一个 Env 包另一个）；降级不做：指定的 Env 起不来，会话就不开 | 降级会让会话在比配置更松的环境里跑 | 4.1 R14 | ADR-0016、ADR-0010 |
| B2 | 跨进程协议：标准 MCP 工具 | 做。Phase 1 本地 stdio、只做工具、客户端自己写；Phase 3 加远程 MCP | 执行模型不熟 rmcp 的新接口，且要走 `Env` 起进程 | §8 D4、G13 | ADR-0014 |
| B2 | 跨进程协议：4 个自定义钩子 | 不做（Phase 1 到 3）。以后真要：加 `ext/hooks.rs`，照 Claude Code / Codex 的命令钩子写法，内核、运行时、日志格式都不动 | 没人用；要自己定上下文怎么传、状态怎么还原、超时怎么算 | §8、C6、§21 | ADR-0011 |
| B3 | 一批并行调用中途遇到等批准或取消 | 做，Phase 1。有一个 `Ask` 整批挂起、一个都不开始；凭证是 `susp_seq`；每一波开始前都过闸门；`Cancel{Now}` 把没开始的记 `Skipped`；崩溃后已开始没结果的记 `Unknown`，不重跑；作废、过期的回报带用量时按规则 U 照样落一条 `Usage` | 历史合法（I9、I12）；批准后恰好执行一次（I1、I2、I4）；结果不明的绝不重跑（I3）；用量不丢（I14） | 3.7 T5–T14、U、3.10 | ADR-0006、ADR-0007 |
| B3 | Phase 3 擦除、收回和重放、golden 日志；要不要 `BlobRevoked` | 擦除和收回在 Phase 3 第 18 步做；`BlobRevoked` 不做。能擦除的 Store 原地把内容换成 `Gone{Erased}` 或 `Gone{Withdrawn}`，结构不动；golden 日志不含擦除，另有一条性质测试守 I6 | 状态不依赖内容（I6），重放 `decide`、`evolve` 的结果不变；`Gone` 块已经是“内容没了”的记号；I6 不再有例外：状态里不放出错文字，擦除后重放出来的状态和在跑的一致 | 3.6、3.10 I6、3.11、§13 P3-9、P3-10 | ADR-0015、ADR-0005 |
| B3 | 会话中途换厂商和厂商私有的思考块 | 做，Phase 1 第 8 步。思考块记产生它的模型条目；条目还在、`protocol` 和 `base_url` 相同、`thinking_replay` 允许才回放，否则整块丢掉；`redacted_thinking` 存成 `Opaque` 原样回放 | `Thinking`、`Opaque` 是某一家的块（3.2），只回给同一家 | §6 D7、3.2、G8 | ADR-0013 |
| B3 | 外部进程扩展（hello.py）的状态崩溃后怎么恢复 | 不做进程扩展：外部进程在 Phase 1–3 只能是 MCP 服务器，收不到事件流、状态自己存；harness 只保证调用途中它崩了记 `Unknown` 不重跑、下一次装配重新握手。Rust 扩展靠装配时给的 `own_events` 重建状态 | 跨进程钩子不做，就没有要替外部进程还原的状态 | 4.4 R17、§8 | ADR-0011、ADR-0014 |
| B4 | 物理上隔离公共入口文件（`Cargo.toml`、`lib.rs`、`registry.rs`） | 做，Phase 0 起。`lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、各包的 `Cargo.toml` 在骨架阶段写成最终内容后冻结，要填函数体的代码放同目录的具名文件；冻结文件里没有 `todo!()`、`unimplemented!()`（CI 从 P0-5 起查）；Phase 0 的 PR 不新写任何文件（用 `plan.py slice` 从交付的目录里切），`handles.rs`、`guard.rs`、`os.rs`、testkit、假模型服务器、`doctor.rs` 在交付的骨架里就是真实现、冻结、不归卡；登记条目在各包 `register()` 里，`registry.rs` 只是通用 `Table<T>`；只有骨架卡和主干卡能动冻结文件 | 每个文件只归一张卡，并行的 PR 不改同一个文件；补函数体的卡不用碰冻结文件；任务卡的 `needs_real` 永远不用写 testkit 和 `handles.rs` | §16 X2、X21、SP3、5.1、R19 | ADR-0021 |
| B4 | 很多并行 worktree 怎么跑 | 做，Phase 1 起。一张卡一个 worktree、分支 `task/<id>`；红绿两个 pi 会话、两次提交由脚本查；`check_paths.py` 按任务卡的 `owns`、`tests` 拒绝越界；8 条跑道共用一台执行机；合并是乐观合并（PR 的 CI 全绿就合，合并后主干上跑 CI 兜底） | 成败只看命令退出码和 diff，不看模型自己怎么说；不用 merge queue（个人名下的仓库没有） | §14 跑道的隔离、§16 X4、X7、SP6 | ADR-0021、ADR-0024 |

### 4.1 第一组：内核的纯度和工程摩擦

| 小问 | 结论 | 理由 | 证据在哪 | 基线条目 |
|---|---|---|---|---|
| 1a 内核保持 Sans-I/O 吗 | 保持。内核没有网络、文件、时间、进程；时间由运行时传入（`decide` 的 `now_ms`），编号由运行时的编号生成器给 | 恢复只能靠重放：`decide` 只是（状态、输入、时间）的函数（I5）；内核碰了 I/O，重放就和现场对不上 | 评审 kernel-read §1 第 1 条：`SystemTime::now`、`HashMap` 都会破坏重放确定性 | §0、§3 开头、I5、RT1 |
| 1b CI 怎么查依赖白名单 | `cargo tree -p agent-kernel -e normal --prefix none --locked` 的输出和 `crates/agent-kernel/deps.allow` 逐行比；现在 11 个包；全工作区不许开 `serde_json/preserve_order`。脚本是 `tools/check_rails.sh`，每个 PR 都跑 | 白名单列到间接依赖，供应链上多一个包就红 | — | X14、SEC10、M9、X25 |
| 1c 放弃 no_std、改受限 std 吗 | **现在不改**。内核是无条件的 `#![no_std]`；`String`、`Vec`、`BTreeMap`、`alloc::format!` 照用 | ① 编译器直接挡住文件、网络、时钟、环境变量、线程、`println!`，不用维护禁用名单；② 受限 std 只能靠 clippy 禁用名单，漏一项就是一个洞；③ HashMap 的随机种子让遍历顺序随进程变，破 I5 和向量逐字节比对，no_std 下根本写不出来；④ `core::error::Error` 从 Rust 1.81 起稳定，“错误类型要绕弯子”不成立；⑤ 对便宜模型反而有利：编译错误确定、马上报出来；⑥ 完整依赖和钉死的工具链下，带 `#![no_std]` 的内核编过（本机做过什么见第 8 节开头） | overeng A1；executor §0 的 no_std 一条；extensibility §0 第 1 条；research-rust §0 第 1 条；kernel-model §4 的 no_std 一段；§21 第 1 行（10 份评审没有一份能推翻） | §2、§21、X3 |
| 1d 降低执行模型编译报错率的办法 | 不靠退 std，靠这几样：每个内核文件开头一行 `use crate::prelude::*;`（Phase 0 存根里先写好）；内核目录放 `AGENTS.md` 讲 no_std 写法；骨架把签名和桩一次写全，任务卡出卡时原样抄进 `contract` | 剩下的真实代价只有一行 prelude，以及内核里不能打印调试 | executor §0 的 no_std 一条 | §2、X3、X24 |
| 1e 什么时候退到受限 std | 触发：试跑或 Phase 1 里，同一类由 no_std 引起的编译错误，让便宜模型在 3 张以上的内核任务卡上各失败 2 次以上。是否触发由架构师或 owner 定，执行模型不许自己退。退的做法：去掉 `#![no_std]` 和 `extern crate alloc`；在 `clippy.toml`（现在仓库里没有这个文件，退的时候新建）里用 `disallowed-types`、`disallowed-methods` 逐项禁掉文件、网络、进程、时间、环境变量、线程、标准输入输出、`HashMap`、`HashSet`；其余栏杆（依赖白名单、`forbid(unsafe_code)`、5 条 clippy `deny`）不动；禁用名单在退出的那个 PR 里写，现在不写 | 试跑是 owner 问题 3 的一部分；原来的条件（一个文件多出 3 次编译往返）没写清 | §19 N71、CF9；owner 问题 3 | §2、§19 N71、CF9 |

### 4.2 第二组：可扩展性从大到小有没有死角

#### 4.2.1 扩展点从大到小（§10）

| 层 | 想加什么 | 怎么加 | 要不要重新编译 |
|---|---|---|---|
| 调用方 | 新入口：界面、工厂适配、宿主、别的协议（ACP、A2A、把自己当 MCP 服务） | 说同一对“命令和更新” | 各自的程序 |
| 包（Phase 2，G9） | 一个领域的全套（编程、个人助手） | 一层目录，或一个带 `register` 的 crate | 目录不用，crate 要 |
| 6 个接口 | 模型协议、执行环境、存储、压缩器、工具、扩展 | 实现接口并登记；新的执行环境要实现 `Env` 的全部七个方法（没有默认实现，R1），要本地的文件行为就包一个 `LocalEnv` 转调 | 要（只编那个包） |
| 进程 | 工具（MCP 服务），任何语言 | 配置里加一行 | 不用 |
| 文件 | 模型、skills、提示词、权限档、MCP 服务、角色、命令 | 加一个文件 | 不用 |
| 字段 | 模型怪癖、厂商参数、工具 annotations、扩展自己的配置、标签 | `compat`、`options`、`annotations`、`[ext.*]`、`Labels` | 不用 |
| 内核 | 新的会话行为 | `decide`、`evolve` 加分支 | 要，而且走 3.11 |

- 封闭集合，不做成可扩展的：11 种事件、会话状态、挂起原因、消息来源、块的种类、拒绝原因、4 个钩子点、7 个调用、3 种触发器种类。封闭才能让编译器查漏、模拟测试测全（§10）。
- 已知死角（要动内核的，§11）：手动压缩（内核加一个输入）、提问工具（等回答的机制随总原则 2 撤回，要做走“新事件变体 + 版本号加一”）。别的“先不做”的都不用动内核。

#### 4.2.2 四个小问

| 小问 | 结论 | 理由 | 证据在哪 | 基线条目 |
|---|---|---|---|---|
| 2a 多个扩展的钩子谁先谁后 | 按配置里列的顺序（记在第一条事件的 `names.extensions`）。钩子 1（每轮注入）：按顺序拼接。钩子 2（闸门）：按顺序调，取最严 `Deny > Ask > Allow`，出现 `Deny` 就不再往后调；`Ask` 的理由按注册顺序用 `; ` 连起来。钩子 3（落盘前遮盖）：按顺序串起来，只能删或遮。钩子 4（只看）：按顺序逐个调 | 闸门取最严，一个扩展放行盖不掉另一个的拒绝 | extensibility 发现 13（钩子超时）；security F10 | R6、R11、RT4、SEC4、N70 |
| 2b 扩展能改参数吗 | **不做**。扩展不能改参数。唯一改参数的路是批准人给的 `Approve{edited_args}`：不改 `ToolCall` 块，运行时在结果最前面加一句固定的话；有效参数 = 这一批里最新的 `edited_args`；改过的参数重新 `inspect` | 改参数会破坏“批准绑内容”；遮盖只能删不能改，否则 SEC4 破 | extensibility D 表“改写上下文、请求体、参数的钩子：不做”；kernel-read F12 | R6、RT4、VW8、R11、SEC5 |
| 2c 闸门、截断谁先 | 一个调用的固定顺序：过闸门（每一波开始前都过）→ `ToolStarted` 落盘 → 执行 → 钩子 3 遮盖 → 截断 → 被截断的输出的完整版存成内容块 → 落 `ToolResult` | 截断在遮盖之后：先遮掉秘密再算截断；全文存内容块之前已遮过 | consumers C4（每一波重新过闸门） | W、I1、R8、RT9、3.9 |
| 2d 钩子出错或超时 | 默认 30 秒，`[ext.名字] timeout_ms` 可改。钩子 2 → `Deny`；钩子 1 和压缩器 → `PrepareFailed`（压缩器已经花了钱、之后钩子 1 失败的，压缩的用量放进 `PrepareFailed.usage`）；钩子 3 在工具输出上 → 这次调用记 `ToolResult{Error, "output withheld"}`，这一轮不停；钩子 3 在 `send` 上 → 这次 `send` 失败，什么都不落；钩子 4 → 记一条 `Custom{owner="runtime", kind="hook_failed"}`（`data = {ext, hook, message}`），这一轮照常；钩子 4 在处理这条 `hook_failed` 时再出错，不再记新的，只写诊断出口。“出错”指三种情况，处理一样：返回 `Err(ExtError)`、这次调用 panic、超时；压缩器自己出错时已经花掉的用量在 `CompactError.usage` 里，也放进 `PrepareFailed.usage` | 一律从严（N28）；不再记新的 `hook_failed`，是因为一个总出错的扩展会让日志无限增长 | kernel-read F8；kernel-model F13 | R7、R10、RT3、N28 |
| 2e 批准过的调用遇到规则 | 闸门执行器按四步算：找不到工具或参数不合法 → `Invalid`；按注册顺序跑钩子 2、取最严，出现 `Deny` 就停；汇总是 `Ask` 而调用在 `approved` 里 → 按放行算，`reason` 填这一次钩子汇总出的 `Ask` 理由串（`; ` 连起来的那串；不去日志里找上一次的），不管是哪个扩展问的，`Deny` 不受批准影响；汇总是 `Ask` 而会话的 `ask` 是 `Deny`（`SessionConfig.ask`，类型 `AskMode`；命令行从权限档的 `ask` 键传进来）→ `Deny`，理由固定为 `approval is not available in this session`。钩子不知道调用是否已批准（`CallView` 里没有 `approved`）；`before_tool` 要能被重复调用、不带副作用 | 每一波都要重新过闸门；批准回答的是这个调用的所有 `Ask`，否则一个总是答 `Ask` 的扩展会让批准永远过不去；闸门执行器在 agent-runtime 里，读不到 agent-std 的权限档；钩子 2 能重复调用、结果一样，不用去日志里找上一次的理由串 | security F10 | W、R11、G6、STD5 permissions、N70、N83、N91、N110 |
| 2f Provider 路由和故障切换 | **内核和运行时不做路由；跨条目的故障切换 harness 不做**。重试只在同一个条目内、只对 `Transient`、`Overloaded` 做（次数和退避写在 spec `07-std-providers.md`）；错误按固定表归到 `FailClass`。要“挂了换谁”有两条路：外面放网关（`served_by` 会记下实际是谁答的）；或者以后写一个“按顺序试几个条目”的 Provider 实现，在模型协议表里加一行，不动内核。用户手动换模型一直可以（N22） | 会话中途换厂商会丢思考块和缓存（D7），自动切换等于悄悄降质量；路由一个都不进内核和运行时 | extensibility B 表第 1 行、C 表 M3 行；research-standards §12 第 6 条 | §10 路由表、N19、STD1、D7、D8 |
| 2g 复用 LiteLLM、OpenRouter 这类网关吗 | **能用，不内置、不依赖**。OpenRouter、LiteLLM 代理、Bifrost 这类网关都算第一档：只写配置，当成一个 OpenAI 兼容协议的模型条目（`base_url` 指过去），不写代码。接别的模型三档：只写配置（任何 OpenAI 兼容或 Anthropic 兼容的地址，含网关或本地模型服务）；外面放网关转成这两种协议；写新的 Rust Provider。自己要架网关时先看 Bifrost，其次 LiteLLM | 不写代码就能接；网关回退到别的模型时，`served_by` 记实际应答的模型，花费按 `served_by` 对应的条目算，预算不会算少 | research-standards §8 网关表（LiteLLM、Bifrost、OpenRouter 三行）；extensibility 发现 9 | 5.7、D8、R12、§18 |
| 2h Env 怎么组合、怎么降级 | 组合靠一个 Env 包另一个。**不降级**：指定的 Env 起不来，会话就不开。本地 Env 找不到 shell、Windows 上根目录不在本机盘符下也算起不来。`resolve(path, access)` 返回规范路径，出根报错，只读根且 `access=Read` 除外；只读根放在根目录里面时只读根优先，写回 `ReadOnly`（可信的配置目录靠这一条挡住写文件的工具，SEC1）；子会话的只读根沿用父会话的那一份（运行时把会话的只读根放进 `AssembleCtx.ro_roots`）。闸门第 1 步把每个路径换成 `resolve` 之后的规范路径，报错的调用是 `Invalid`；路径检查一律对解析后的真实路径做，符号链接可以走，指到允许的根之外就拒绝；工具执行时再 `resolve` 一次（批准和执行之间路上的目录被换成链接、落到根里的另一处，Phase 1–2 挡不住，已知限制）。`Env` 的七个方法都没有默认实现，每个 Env 都要自己写（R1）。Phase 3 沙箱里的文件和进程以沙箱用户身份跑：帮手进程 `agent-helper` 以沙箱用户起一个实例，包一个 `LocalEnv` 做文件和进程的事（P3-13） | 降级会让会话在比配置更松的环境里跑；默认实现以进程自己的身份读写本机磁盘，远程或沙箱的 Env 少重写一个方法也编得过，然后悄悄读写宿主的盘 | security F4 | R1、R14、G5、P3-E、P3-13 |
| 2i 跨进程协议：标准 MCP 工具 + 4 个自定义钩子 | 只做**标准 MCP 工具**（本地 stdio、只做工具、客户端自己写）。**4 个自定义钩子不做**（Phase 1 到 3 都不做）。以后真有人要：在 agent-std 加 `ext/hooks.rs`，照 Claude Code / Codex 的写法：一个事件一条命令、标准输入给一个 JSON、退出码 2 表示拦下、只从可信层读、失败算拦下；内核、运行时、日志格式都不动 | Phase 1 到 3 没人用（工厂靠权限档和系统账户，个人助手的记忆、脱敏、检查都是 Rust）；自己定协议要定上下文怎么传、状态怎么还原、超时怎么算，是最没想透的一块。12-09 第十三问曾定“MCP 格式加工具，4 个钩子当自定义方法，hello.py 手写”，已由 N34 撤回 | extensibility §0 第 3 条；carry-forward 2.2 表“跨进程钩子、hello.py、A6 的 Python 拦截：改了，已写明”；history `merged_checklist_and_rounds.md` 第十三问 | §8、N34、C6、§21 第 3 行 |
| 2j MCP 工具进闸门怎么报 | 一律 `External` + `Exclusive`、不带路径；服务器给的标注只进 `summary`。客户端不声明 roots、sampling、elicitation；服务器发来的请求一律答 method-not-found | 防 `readOnlyHint` 被当成 `ReadOnly` 自动放行；防服务借用模型 key | security F13 | G13、SEC6 |

### 4.3 第三组：状态机的极端情况和确定性重放的边界

#### 4.3.1 一批并行调用中途遇到等批准或取消

一批 = 一条带 `ToolCall` 块的 `AssistantMessage` 里的全部调用（3.6 `Batch`）。

| 情况 | 内核怎么走 | 基线条目 |
|---|---|---|
| 闸门结论里有 `Invalid`、`Deny` | 先落 `ToolResult{Error}`、`ToolResult{Denied}` | T5 |
| 剩下的里有一个 `Ask` | 落 `Suspended{Approval{asks}}`，这批**一个都不开始**（整批挂起） | T5、R1-3 |
| 没有 `Ask` | 按模型给的顺序取尽量长的一段互不冲突的作为第一波，落 `ToolStarted`，发 `Exec`；其余保持 `Pending`，这一波完了**再过一次闸门** | T5、W、N42 |
| 批准 | `of` 必须等于当前 `susp_seq`（否则 `StaleApproval`）；`decisions` 必须正好覆盖 `asks`（否则 `BadDecisions`）；落 `Resumed{Approval}`，被否的按批里的顺序落 `ToolResult{Denied}`；按 K4 带着 `approved` 再过闸门。之后开始的调用 `ToolStarted.grant.by = Approval`，不带 `of`，是哪一次批准从这条 `Resumed{Approval{of, decisions}}` 看 | T5、T6、K4 |
| 等批准时 `Cancel{Graceful}` 或 `Cancel{Now}` | 拒绝 `NothingRunning`；要放弃这批用 `Reject` 决定，或 `Cancel{End}` | T9、T10 |
| 等批准时 `Cancel{End}` | `Pending` 落 `Skipped`，落 `Ended`，发 `Abort` | T11 |
| 执行中 `Cancel{Now}` | 所有 `Pending` 落 `ToolResult{Skipped}`，落 `Suspended{Interrupted{Cancelled}}`，发 `Abort`；`Running` 的结果回来照记（T7）；运行时先发取消信号，等 `abort_grace_ms`（默认 2000），还没回就报 `Unknown` | T10、T7、R10、RT10 |
| 执行中 `Cancel{Graceful}` | 落 `Suspended{Paused}`，不动 epoch；在途的照常跑完、照常记结果；晚到的 `Gated` 因阶段不对被拒，继续时重做 | T9 |
| `Cancel{End}` 时有 `Running` | 按批里的顺序，`Pending` 落 `Skipped`，`Running` 落 `Unknown`，落 `Ended`，发 `Abort`；`Ended` 之后才回来的用量记不到（I14 写明的例外） | T11、I14 |
| 停着时继续 | `Resume{Continue}`：还有 `Running` 就等它们回来；否则对剩下的 `Pending` 再过闸门。没有“收尾没完就拒绝” | T12、K4 |
| 崩溃 | `Recover`：每个 `Running` 落 `ToolResult{Unknown}`（任何阶段）；之前在 `Model` 或 `Exec` 就再落 `Suspended{Interrupted{Crashed}}`；重复发不产生事件；`Pending` 不动，继续后再过闸门 | T14、I3 |
| 等批准时崩溃 | 阶段是 `AwaitApproval`，没有 `Running`，`Recover` 不产生事件；重启后同一个 `susp_seq` 照样能批（A3 就是这个场景） | T14、A3 |

三条保证和守着它们的东西：

| 保证 | 怎么做到 | 守着它的 |
|---|---|---|
| 历史合法 | 下一次调模型之前，上一条助手消息的每个调用恰好一条结果；视图里结果按调用顺序排；调模型期间进来的 `Inbound` 排在那条助手消息整块（它和它已有的全部结果）的后面，不把结果拆开；视图不以助手消息结尾 | I9、I12、VW3、VW4；M2 |
| 批准后恰好执行一次 | `ToolStarted` 先落盘才执行；一个调用最多开始一次；一次批准只生效一次；幂等键 `<SessionId>:<CallId>` | I1、I2、I4、3.1；A3 |
| 不卡死 | 任何可达状态，不再给调用方的输入、只等在途的回报，有限步内停稳。停稳分两类：好状态（`Idle`、等批准、`Stopped{Budget}`、`Stopped{Interrupted{Failed}}`、`Ended`）和被叫停的状态（`Stopped{Paused}`、`Stopped{Interrupted{Cancelled}}`、`Stopped{Interrupted{Crashed}}`）。没有 `Cancel`、没有崩溃的运行只会停在好状态；被叫停的状态再给一个 `Resume{Continue}`，只等回报又能走到好状态。边界：参考模型穷举里被状态数上限截住的状态，按固定种子抽一批做抽样检查（3.10 I13 的边界一条） | I13、§19 N88、N111；M2 |
| 用量不丢 | 作废、过期的回报带用量时按 U 只落一条 `Usage`，不发任何事，阶段和 epoch 不动；记不到的只有 `Ended` 之后才回来的、进程崩溃时还在途的 | U、I14；M2、M3 `u_stale_usage.json` |
| 结果不明的绝不重跑 | 恢复时只记 `Unknown`，不重跑；宿主开机恢复时这次产生了 `Unknown` 就不自动继续，只通知；子 agent 的父进程被杀，这个调用也是 `Unknown` | T14、I3、P3-5、P2-A；A5、PROOF-02 |

- 证据：kernel-model F2（第二波永远不开）、F3（回报没有身份）、F8（继续时先重过闸门）、F11（收尾中崩溃）；kernel-read F2、F4、F11；consumers C4（每一波重新过闸门）、C11（继续时带 `approved`）。
- 代价写明：`Paused` 之后、模型还没回就 `Continue`，那次回答因 epoch 变了作废，多花一次调用（T9）。

#### 4.3.2 Phase 3 擦除、收回和重放、golden 日志的关系

| 小问 | 结论 | 理由 | 证据在哪 | 基线条目 |
|---|---|---|---|---|
| 3a 擦除怎么做 | 擦除或收回 = 能擦除的 Store（Phase 3 的 db，第 18 步）原地把**内容**换成 `Gone{Erased}` 或 `Gone{Withdrawn}`，**结构不动**：事件条数、seq、种类、调用编号、状态字段都不变。收回 = 标记不可用但先留着，读出来是 `Gone{Withdrawn}`。“内容”指：各种块的正文、`ToolCall.args` 和 `raw`、`Thinking`、`Opaque.data`、`Compacted.summary`、`Custom.data`、出错信息。jsonl Store 不支持擦除 | 结构只追加；状态只看结构 | security F8；consumers C3 | 3.11、P3-9、P3-D |
| 3b 要不要 `BlobRevoked` 这类占位事件 | **不做**。不加新的事件种类，11 种事件不变；占位就是已有的块种类 `Gone{reason}`，原因封闭四种：`Redacted`、`NotKept`、`Erased`、`Withdrawn` | 状态不依赖内容（I6），重放 `decide`、`evolve` 的结果和擦之前完全一样；需要的只是“内容没了”的记号，`Gone` 块已经是这个记号 | — | 总原则 4、3.2、I6 |
| 3c 擦除后重放还确定吗 | 确定：把所有内容换成占位，`evolve` 折出来的状态不变，`decide` 的结果不变（I6）；内核做决定不读内容（K0）。I6 没有例外：状态里不放出错文字，停下的原因在状态里是 `StopCause`（`Failed` 只带 `class`），出错文字只在事件里，所以擦除后重放出来的状态和正在跑的会话内存里的一致；参考模型查 I6 时不排除任何字段。`Gone` 是已有块种类，旧程序照读 | 状态只由结构折叠 | — | I6、K0、S5、3.6、§19 N84 |
| 3d 擦除后发给模型的视图 | `view` 是日志的纯函数：日志里的内容换了，算出来的视图里就是占位话，由运行时在发之前按原因换成固定的四句：`[content removed by a filter]`、`[content was too large to keep]`、`[content erased at the user's request]`、`[content withdrawn by its source]`。I7（视图只增）是对同一份日志说的，对换过内容的日志照样成立，不加例外。变的只是这一次发给模型的前缀和上次发的不一样，厂商的缓存失效一次 | 视图不另存，跟着日志走 | — | 3.8 VW6、VW7、I7 |
| 3e 和 golden 日志的关系 | Phase 0–2 的 golden 日志（`tests/data/golden/v1/`，jsonl 格式）不含擦除。内核测试里有一条覆盖 I6 的性质测试：把每条 golden 日志里的全部内容换成 `Gone`，`evolve` 折出来的状态不变，`decide` 的结果不变。Phase 3 第 18 步给 db Store 加测试：擦除前后状态相同、视图里出现占位话、派生内容失效。Store 一致性测试同一套跑 jsonl 和 db | 擦除不改日志格式，golden 只管格式兼容和状态 | — | 3.11、I6、M4、M12、§14 交接表 |
| 3f 擦除管到哪 | 按标签擦：看 `Inbound`、`ToolResult`、`AssistantMessage`、`Compacted` 上的 `labels`。标签由运行时在第 18 步填（`effects/model.rs`、`effects/prepare.rs`、`effects/exec.rs`），Provider 和压缩器不经手：`ModelDone.labels`（落成 `AssistantMessage.labels`）= 这次发给模型的视图里每一条的来源事件的 `labels` 的并集；`Compaction.labels` = 被概括的那些条的来源事件的 `labels` 的并集；`ToolResult.labels` = 工具给的标签，并上发起这次调用的 `AssistantMessage.labels`，出错的结果（`ToolOutcome::Error` 不带标签）只有后一半；Phase 1、2 的输入都不带标签，并集是空。派生内容（摘要、记忆条目）带来源标签：来源被擦或收回，引用它的摘要和记忆条目一起换成 `Gone`，下一次调模型前压缩器重做摘要，落一条新的 `Compacted`。Phase 3 之前的会话不能按标签擦 | 转述的内容也要能擦；原来没有一步认领填标签，`05-runtime-driver.md` 里一直是空，没人填就擦不到 | security F8；consumers C3 | P3-9、P3-10 |
| 3f2 擦除和开着的会话 | 擦除前，宿主对每个含这个标签的会话：在跑的先 `Cancel{Now}`，等停稳，`close`；然后 `Store::erase`；原来开着的再 `open`（回来是 `Interrupted{Cancelled}` 的不自动续）。会话开着时 `erase` 拿不到这个会话的锁，返回 `Locked`。第 18 步查：擦除之后重新打开的会话，订阅从 seq 1 补发的内容里没有被擦的原文 | 驱动内存里、订阅的补发里还留着原文，不关掉就擦不干净 | — | P3-9、§16 第 18 步 |
| 3g 模型当时看到了什么、谁擦的 | 擦过的内容按设计还原不出来，还原出来是占位话。审计（谁在什么时候按哪个标签擦了哪些会话）记在宿主自己的库里，不进会话日志 | 擦掉的内容本来就不该再能读出来；宿主自己的状态存在宿主库里自己的表里，不是内核事件（P3-1） | — | P3-1、P3-9 |
| 3h 擦除管不到的 | 厂商那边的副本、磁盘上的残留、整盘回滚（连同回滚之后被重做的外部动作）、别的事件里出错的文字、闸门判不合法的调用的出错文字（可能带参数的片段）、诊断日志；挂起、批准事件里由被擦消息得出的拷贝管得到，一起擦 | 写明，不说过头 | security F8 | P3-9、P3-D |
| 3i 内容块被擦或丢了 | 读时核对 sha256；缺了或对不上读成 `Gone{NotKept}`；db 的 blobs 表“内容可为空 + 失效原因” | 读的一侧兜住 | — | D1、P3-9 |

#### 4.3.3 会话中途换厂商和厂商私有的思考块

| 小问 | 结论 | 基线条目 |
|---|---|---|
| 4a 思考块怎么存 | `Thinking { text, sig: Option<String>, provider }`，只存有明文的思考块；`provider` 记产生它的模型条目名；`sig` 存签名 | 3.2、D7 |
| 4b 换厂商后回不回 | 发请求时三条都满足才回放：记下的条目在现在的模型表里还查得到；它和当前条目的 `protocol`、`base_url` 都相同；当前条目的 `thinking_replay` 允许。否则这个块不发（整块丢掉，不转成文字）。`thinking_replay = "all" \| "last_turn" \| "none"` 写在模型条目的 `compat` 里。同一家换了一个模型、厂商收不收别的模型的思考块，由写 `07-std-providers.md` 的人按官方文档核实，核实不了的记进 `docs/00-assumptions.md` | D7、G8、4.5 第 5 步 |
| 4c 对方要求历史每轮都有它自己的思考块 | 仅在 `thinking_format = "deepseek"`、`caps.thinking` 为真且 `effort` 不是 `Some(Off)` 时，缺思考块的助手消息补一个空的 `reasoning_content`；不因缺思考关闭思考 | D7 |
| 4d 别家特有的块 | `Opaque { provider, data }`：Anthropic 的 `redacted_thinking` 存成它，`data` 是厂商给的那个对象原样；回放按 4b 的三条判断，回放时原样发回、在消息里的位置不变。不认识的块种类留成 `Unknown(Json)` 原样写回 | 3.2、D7、S5 |
| 4d2 思考块绑着前缀 | 模型条目的 `compat.prefix_mismatch = "drop_block" \| "error"`，只有 `anthropic` 协议看，不写就什么都不发；写了并且 `caps.thinking` 为真时，请求带 `anthropic-beta: thinking-binding-controls-2026-08-01` 和 `thinking.block_binding.prefix_mismatch_behavior`。内置的三个 Claude 条目写 `"drop_block"`：前缀对不上的思考块由厂商丢掉，请求照常成功；`"error"` 给测试用。会变前缀的情况：压缩、图片窗口滑动、内容被擦除或读不到、重新打开会话时系统提示词或工具表变了。没有采用“自己算出压缩前的思考块不回放”：要动内核的视图、参考模型和向量，而且只管得了压缩一种情况 | G8、4.5 第 5 步、§19 N122 |
| 4e 换模型留痕 | 运行时落 `Custom{owner="runtime"}` 记下；`Usage.served_by` 记实际应答的模型 | N22、R12 |
| 4f DeepSeek | 每条助手消息的 `reasoning_content` 存成 `Thinking`，带工具时全部带回（`thinking_replay = "all"`） | D6 |
| 4g 谁守着 | A7：同一个会话中途换模型，接着做完 | §14 |

- 证据：extensibility C 表 M2 行（加密 reasoning 放 `Thinking.sig`，item id 放 `Opaque`）。

#### 4.3.4 外部进程扩展（hello.py）的轻量状态崩溃后怎么恢复

| 小问 | 结论 | 基线条目 |
|---|---|---|
| 5a hello.py 这类进程扩展 | **不做**。跨进程的钩子 Phase 1–3 都不做；外部进程的扩展在 Phase 1–3 只能是 MCP 服务器（只提供工具）；`examples/ext-hello/hello.py` 已随跨进程钩子撤回 | §8、5.2 注、N34 |
| 5b 进程内（Rust）扩展的状态怎么恢复 | 装配时把这个扩展自己以前落过的 `Custom` 事件按 seq 放进 `AssembleCtx.own_events` 交给它，用来重建状态（新会话是空的）；`Custom.owner` 由运行时填，扩展冒充不了别人 | R17、N29、SEC3 |
| 5c MCP 服务器的状态和崩溃 | MCP 服务器收不到事件流，也不收 `own_events`，状态自己存。harness 对它只保证两件事：调用途中它崩了，这次调用记成 `Unknown`、不重跑；下一次装配时重新握手。每次装配重新起服务、重新取工具清单，写进装配记录；旧调用指向的工具不在了，闸门答 `Invalid`；工具清单一次装配内固定 | R17、R18、§8 |
| 5d 子 agent 被中断的线索 | `agents` 扩展在子会话开始时发 `Custom{kind="child_started", data={call, child}}`；恢复后在钩子 1 里注入“调用 X 的子会话 Y 被中断，可用 `agent(resume=Y)` 接着做” | P2-A |
| 5e 以后做跨进程钩子时 | 照 C6：一个事件一条命令、标准输入给一个 JSON；内核、运行时、日志格式都不动 | C6 |

- 运行时不替 MCP 服务器恢复它自己的状态；本地 MCP 服务器是完全可信的代码，自己管自己（R17、G13）。

### 4.4 第四组：并行开发怎么避免冲突

| 小问 | 结论 | 基线条目 |
|---|---|---|
| 6a 公共入口文件怎么隔离 | Phase 0 冻结：`Cargo.toml`、`Cargo.lock`、各包的 `lib.rs`（agent-cli 的 `main.rs`）、每个 `mod.rs`、`register()` 所在的文件、`deps.allow`、CI 配置；P0-4 的 Phase 1 资产、P0-5 的 `tests/common/mod.rs`、`tests/vectors_parse.rs` 和测试数据也冻结。这些入口文件在骨架阶段就是最终内容（只有模块声明、`pub use`、已经写完的分发或注册代码），里面不许有 `todo!()`；要在 Phase 1 填函数体的代码不放在这些文件里，挪到同目录的具名文件（例如 `effects/common.rs`）。所有冻结的文件（第 7 节标 `[P0-n]` 的）里都没有 `todo!()`、`unimplemented!()`，CI 从 P0-5 起查（`check_rails.sh` 读 `docs/tasks/frozen.json`）。内核的 `codec.rs`、`decide/mod.rs`（分派和规则 U）P0-2 写完整、冻结；`state.rs` 的 `owed()`、`resting()` 在骨架里写成真的。之后普通任务卡不许碰。冻结清单在 `docs/tasks/frozen.json`，每条写明是哪张骨架卡建的。冻结的测试文件只许断言每个 phase 都成立的事，会随 phase 变的断言放进归卡的文件 | X2、X25、`docs/tasks/SCHEMA.md` §3 |
| 6b 谁能动冻结文件 | 只有各 phase 的骨架卡（`P2-G01`、`P3-G01`）和 `trunk: true` 的主干卡（强模型做）。骨架卡加这个 phase 的模块声明、`register()` 条目、新包的 `Cargo.toml` 和工作区成员，并钉死自己的依赖；也可以改 `ci.yml`，只许加这个 phase 要的任务和参数（P3-0 要加 `--exclude`，R0-5）。P3-0 另改 Phase 1、2 的几处文件，清单以 §16 P3-0 一行为准（`Store::erase` 连同它的类型、`KeyRef::Vault` 连同匹配它的地方、`CompactCtx.labels`、命令行的三样默认清单挪进 agent-std），清单以外的不改。第 22b、22c 步开头建桩并接线的卡也是主干卡（P3-I） | X2、X21、§18 |
| 6c 为什么骨架之后能并行 | 每个 phase 开头一个骨架 PR 建全部桩文件；之后编译依赖全部满足，先后只剩两样：测试要用到谁的真实现（`needs_real`），和文件归属 | X21、X23、SP5 第 2 条 |
| 6d 文件级怎么拆 | 内核：类型按种类各一个文件；`decide/` 一条规则一个文件，各配一个向量测试入口文件；`decide/mod.rs` 只做分派（真实现，冻结）。运行时：`driver.rs` 只管循环，四个执行器各一个文件 | §17、X6、K1、R9 |
| 6e `registry.rs` 会不会成热点 | 不会。登记条目写在各包 `lib.rs` 的 `register()` 里，冻结，只由骨架卡加；`agent-runtime/src/registry.rs` 是通用 `Table<T>` 的实现，归第 3 步的一张卡 | 5.1、5.3 规矩 2、X2、§17 |
| 6f 怎么查越界 | 任务卡的 `owns`、`tests` 记每个文件归哪张卡，每个文件有且只有一张卡管，`plan.py check` 查（没人管 0 个，X18）；`tools/check_paths.py` 按任务卡拒绝碰了别人文件的 PR；`tools/check_tdd.py` 查：至少两个提交；第一个提交只动这张卡 `tests` 里的文件；之后的提交不动任何测试文件（`crates/*/tests/**`）；改了卡管不到的文件由 `check_paths.py` 拒。不生成 `docs/paths.json`：没有任何脚本读它（§19 N122） | X2、X4、X18、X25 |
| 6g 骨架里“没人用”的警告 | `#[expect(dead_code)]` 只放在“第一个调用者和它归同一张卡”的条目上；其余用 `#[allow(dead_code, reason = "骨架")]`，免得一张卡为删别人文件里的一行而越界；门 G1 查全仓库不再有带“骨架”字样的 `allow(dead_code)`。cargo 对清单报的“依赖还没用上”（`unused_dependencies`）：不删依赖，根 `Cargo.toml` 的 `[workspace.lints.cargo]` 写 `unused_dependencies = "allow"`，每个 phase 的骨架 PR 加上、那个 phase 的门（G1、G2、G3）的收口卡去掉，`check_rails.sh` 在门上查它不在了；钉死的 cargo 不认这张表时，在各自的桩文件里写一行真实的引用。目标不变：完整编译 0 个错误、0 条警告。长期保留的 lint 例外（不带“骨架”字样，门不清它们）：冻结的公开类型不为过 lint 改形状，带真理由地 `allow`；现有五处：`agent-kernel/src/wire.rs` 的 `Update`（`large_enum_variant`）、`agent-kernel/src/decide/model.rs` 的 `model_done`（`too_many_arguments`）、`agent-cli/src/args.rs` 的 `Parsed`（`large_enum_variant`）、`agent-runtime/src/assemble.rs` 的 `assemble`（`too_many_arguments`）、根 `Cargo.toml` 的 `[workspace.lints.clippy]` 里 `result_large_err = "allow"`；`16-ci-and-gates.md` 列一张例外表 | X15、§19 N98、N116 |
| 6h 任务卡文件本身会不会撞 | 不会。任务卡按领域分文件 `docs/tasks/<领域>.json`；`plan.py write` 只生成 `docs/06-topology.md` 里的生成块，不手改；排工作顺序由 `tools/lane.sh` 和 `plan.py waves`、`plan.py next` 现算，不读生成的文件；任务状态从 git 和 GitHub 推出来，不存仓库文件 | X5、X25、X2、`SCHEMA.md` |
| 6i 资产文件会不会撞 | Phase 1 的资产（`models.toml`、提示词、权限档）在 P0-4 写出真内容后冻结；spec 用 include 引用它们 | §16 P0-4、X2 |
| 6j worktree 和跑道 | 一张卡一个 `git worktree`、分支 `task/<id>`；红、绿是两个不同的 pi 会话；成败只看命令退出码和 diff；并行上限 8 条跑道；每次合并后重算拓扑；合并是乐观合并（PR 的 CI 全绿就 `gh pr merge --squash --match-head-commit`，不勾“合并前分支必须是最新的”，合并后主干上跑 CI 兜底；主干红了跑道全停下等它修好：第 1 步不开工、第 7、9 步等；主干卡、骨架 PR 照旧先合最新主干、等 CI 再合；不用 merge queue；Free 私有仓库不支持，表在 `docs/05-runbook.md` 1.1 节）；冲突退回第 1 步基于新的 main 重做；测试撞上本卡 `owns`、`tests` 以外的 `todo!()` 马上标 blocked，交卡时 `owns` 里不许剩 `todo!(`。8 条跑道共用一台专用执行机、一个系统用户、一个克隆下的 8 个 worktree；隔离单位是整台机器：机器上只放这个仓库、一把模型 key、一个只能动这个仓库的 GitHub 令牌，令牌不传给模型进程；取下一张卡用 `plan.py next --lanes 8 --running <正在做的>` | SP6、X7、X12、§14 跑道的隔离 |
| 6k pi + DeepSeek 的用法 | 外面包 `timeout`；任务卡用文件传；每张卡单独的会话目录；每个开关对着本机 pi 文档核实并注明版本（本机 0.85.1，最新 1.9.0）；Bugbot 修复最多 3 轮，之后升级给强模型；DeepSeek 上下文超长的报错没核实，试跑时确认 | X12、X13、D6、owner 问题 3 |
| 6l 哪些卡给强模型 | 只有：各 phase 骨架卡、内核主干（evolve、K1 小工具、K3/K4）、驱动和四个执行器、内核的模拟测试 `sim.rs`（M2）、jsonl 的落盘和锁、起进程和杀进程组、命令行的接线和读更新（`run.rs`、`feed.rs`）、MCP 握手、`agent` 工具（`tools/agent.rs`，`P2-S09`）、主干卡（`trunk: true`）、跨包集成和门；Phase 1 是 29/85（集成和门 13 张全是，其余 72 张里 16 张），Phase 2 是 10/17 | SP3 |
| 6m Phase 0 的 PR 写什么 | 不新写任何文件：每个 PR 的每个文件都已经在交付的目录里（配置和说明类文件 `ci.yml`、`deny.toml`、根目录的说明文件也是这一轮写好的；`clippy.toml` 没有要配的项，不建），用 `plan.py slice` 切出来提交；卡的 `notes` 只写这个 PR 让哪些 CI 检查第一次运行、红了在这个 PR 里修。出口类型（`handles.rs`）、`guard.rs`、`os.rs`、测试假件（`agent-runtime/src/testkit/` 全部，含 `ctx.rs`、`store_suite.rs`）、假模型服务器（`agent-std/src/testkit/fake_server.rs`）、`agent-cli/src/doctor.rs`、执行器的上下文 `agent-runtime/src/effect_ctx.rs`（只有类型）、存储的入口 `agent-std/src/store/jsonl.rs`、`agent-cli/src/lib.rs`、MCP 的测试夹具 `agent-cli/tests/fixtures/mcp_echo.py` 在交付的骨架里就是真实现、冻结、不归卡，配自测（`testkit_selfcheck.rs`、`os_selfcheck.rs`、`fake_server_selfcheck.rs`）和验收测试 `deploy_smoke.rs`；这些测试在本机运行到哪一步，以 §15 本机验证的那一句为准（第 8 节开头原样引了它）。理由：骨架卡没有两段式提交，被依赖最多的代码不能在没有测试的情况下当场补；`handles.rs` 要是归卡，几乎每张卡的测试都得等它 | X2、X21、R19、§19 N103、N115 |
| 6n `needs_real` 要不要写假件 | 永远不写 testkit 和 `handles.rs`：要守住的性质是，在只合了 Phase 0 的仓库里，测试经 testkit 造出来的上下文、出口和假件，怎么调用都不会走到 `todo!()`；这层依赖不靠写卡的人记得写 | R19、SP3 |

- 证据：executor F6（热点文件清单：`Cargo.toml`、`Cargo.lock`、`state.rs`、`evolve`、`decide/mod.rs`、`sim.rs`、`args.rs`、`models.toml`、快照文件、`docs/tasks.json`；N 个并行 PR 要 rebase 约 N² 轮），F5（Send 和生命周期问题会在并行任务里同时冒出来 → R20 编译期断言），F7（pi 挡不住 bash 改文件 → 两次提交由外层脚本查）。

---

## 5 harness 零件清单和接缝

### 5.1 零件清单（§11）

| 零件 | 在哪 | 哪个 phase | 以后怎么长 |
|---|---|---|---|
| agent 循环 | 内核 decide/evolve + 运行时驱动循环 | 1 | 内核加分支 |
| 模型接入 | 模型协议表 + 模型表；建 HTTP 客户端只有一个函数、每个模型条目一个客户端；认标准的代理环境变量（`HTTPS_PROXY`、`HTTP_PROXY`、`ALL_PROXY`、`NO_PROXY`，HTTP 和 SOCKS 代理都认），`base_url` 的主机是本机回环地址时 `no_proxy()`；没有系统根证书时报一句固定英文（装 `ca-certificates` 或设 `SSL_CERT_FILE`）；三个超时（建连接、等响应头、流里的空闲）能按模型条目配（`timeouts`：`connect_ms` 默认 5000、`headers_ms` 默认 600000、`idle_ms` 默认 300000）；服务器给的 `retry-after` 传到重试逻辑；`compat` 是封闭的六个键（`headers`、`thinking_replay`、`overflow_pattern`、`thinking_format`、`stream_usage`、`prefix_mismatch`），`overflow_pattern` 在读配置时就编译检查；价格可以有第二档 `price.above`（提示超过门槛的那一档）；用量和花费由 `provider/usage.rs` 的一个共用函数算，图片的类型、宽高和窗口在 `provider/image.rs`；另有 `http.rs`（建客户端、发请求）、`shape.rs`（按厂商整形）、`anthropic_stream.rs`、`openai_stream.rs`（两种流解析），各归一张卡（5.7 的 G8、STD1、§19 N122） | 1 | 5.7 的三档 |
| 工具 | Tool 接口 + 工具表 + inspect、闸门、执行 | 1（4 个），2（+4） | 进程、MCP、新包 |
| 上下文 | 4.5 的五步 | 1 | 新压缩器、新注入扩展 |
| 压缩 | Compactor 接口 | 1 | personal（3）；清工具结果式的压缩：Phase 1–2 不做，代价是 `Compacted{upto, summary}` 表达不了它，到时要给 `Compacted` 加一个带默认值的字段（例如 `cleared: [CallId]`）和一条视图规则，旧日志照样能读（§11） |
| 截断 | 内核纯函数 | 1 | 上限可配 |
| 会话持久化和恢复 | 事件日志 + Store（jsonl：入口 `store/jsonl.rs` 加四个文件，见 3.4） | 1 | db（3） |
| 权限和批准 | permissions 扩展 + 权限档 + 内核的批准流程 | 1 | 检查助手（Phase 3，只读的角色，只给意见，不是扩展）；别的规则引擎当扩展 |
| 钩子 | 4 个钩子点（Rust 接口） | 1 | 跨进程钩子（第 8 节） |
| 插件（包） | 一层目录 | 2（G9） | 5.4 |
| skills | skills 扩展 | 1 | 助手自己写（3） |
| 说明文件 | instructions 扩展：只读全局目录和会话根目录两处，各按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 的顺序取第一个能用的，不沿目录往上找；全局那份的原文在 `Config.instructions`；总量上限 32 KiB；不跟符号链接出项目根（STD5、G4） | 1 | — |
| MCP | mcp 扩展（`ext/mcp/` 四个文件、三张卡：`mod.rs` 冻结、只转调；`frame.rs`、`handshake.rs`、`tool.rs`）。握手先发 `server/discover`，探测 3 秒、整个握手 10 秒；退回 `initialize` 照官方规范的兼容性条款：对方回的不是新规范自己定义的错误（不论哪个错误码）或探测超时就退回，回新规范定义的错误（例如版本不匹配）不退回、算握手失败；起服务用 `ExecCommand::Program`，Windows 上按 `PATHEXT` 找可执行文件（§8 D4、STD2） | 1 本地，3 远程 | — |
| 配置分层和可信 | `config/`；`config.toml` 里四组只从可信层读的键：顶层 `model`、`profile`（默认用哪个，命令行 `--model`、`--profile` 盖过它；`profile` 没写用 `default`；`model` 哪里都没给就报用法错 `no model selected: pass --model or set model in config.toml`）；`[trust] projects`（可信的项目目录，只读全局层，按解析后的真实路径整项相等来比，不做前缀匹配）；`[mcp.<名字>]`（`command`、`args`、`env` 只写要透传的环境变量名，不另设 `mcp.json`）；MCP 握手超时不设键（探测 3 秒、整个握手 10 秒写死，D4）；顶层 `compactor = "<压缩器名>"`，没写是 `summary`，配成 `none` 就不压缩；`Config.warnings` 记跳过的 skill、被忽略的不可信文件，`openagent list` 和 `doctor` 把它打出来；权限档里写到的工具名查不到报错，由 `config::profiles::check_tools(profile_name, profile, tools, mcp)` 查（5.5、5.3 第 4、6 条、§19 N92、N120） | 1 | 入口程序给层 |
| 排队和打断 | 内核 | 1 | — |
| 预算和花费 | 内核 + 模型表价格 | 1 | 每日上限（3） |
| 定时和后台 | Phase 1–2 没有；宿主发 `Inbound{origin=Trigger\|Assistant}`（P3-A） | 3 | — |
| 命令行和无人值守 | agent-cli（可执行文件 `openagent`）；`openagent -p "<话>"`（提示词只有短参数 `-p`）；子命令 `openagent list <表>`、`openagent sessions`、`openagent doctor [--json]`（子命令前面写了只对对话有意义的开关是用法错，退出码 1）；`openagent --version` 输出一行 `openagent <版本号> (<系统> <CPU>[, <提交>])`；常用参数 `--json`、`--resume <id>`、`--session-id <id>`、`--session-dir <目录>`、`--profile <名字>`、`--model <名字>`、`--approve <seq>`、`--reject <seq>`、`--continue`、`--end`、`--max-steps <整数>`、`--max-cost <数>`、`--debug`。`--approve`、`--reject` 对那次停下的全部调用生效，只批原参数；`--max-cost` 是十进制的货币单位，精确换成百万分之一，最多 6 位小数，多了报用法错；`--debug` 的诊断按行写 stderr，不改 stdout 和退出码。报错每条一行写到 stderr，一律是 `openagent: <原文>`，配置错误也一样（以 `openagent: config error: ` 开头）。续会话停在 `Budget` 时只带了 `--max-steps`、`--max-cost` 中的一个，另一个沿用会话现在的上限（命令行从补发的事件里算：`SessionStarted.limits` 和之后每条 `Resumed{Budget}`），没有去掉上限的开关。续会话时 `ask` 取这一次运行的权限档（`--profile` > 配置的 `profile` > `default`）里的值，不看会话当初用的档；理由：`ask` 说的是这一次运行有没有人能批准，两种取值都不会让没批准的工具跑起来（G6）。新开的会话从第 1 条打印；续开的会话只打印订阅之后的事件（按订阅流的 `head()` 分，RT8），不按事件上的时间分。文件的分工：`run.rs` 只接线（读环境、分派、`list`、`sessions`）；`open.rs` 读配置、建名字表、开或续会话；`feed.rs` 读更新，一次性和交互共用；`oneshot.rs`、`interactive.rs` 各管一种方式；`errors.rs` 是报错的原文；测试经 `lib.rs`（冻结）调函数，源码里不写 `#[cfg(test)]`（§7、§19 N93、N122） | 1 | Phase 2 加 `--agent`、`--request-id`、`--pack`，只加不改：`Feed` 加 `send_draft`、`with_commands`、`commands()`、`with_intro`、`role()`，`print.rs` 加 `list_table_with`，Phase 1 的签名都不改。`--agent` 碰到已有会话只核对角色：和开会话时记下的一样就接着做，不一样（或那个会话没用角色）报用法错；所以工厂用同一条命令重提照常能用。角色的那段话只加在会话的第一条用户消息前面（`14-phase2.md`） |
| 测试替身和评测 | testkit、`evals/` | 1 | — |
| 子 agent | agents 扩展 + `agent` 工具（同步内联，P2-A） | 2 | 图工程 |
| 角色 | 角色表 | 2 | — |
| 命令模板 | 命令表 + agent-std 的展开函数（调用方在 `send` 前调，P2-B） | 2 | — |
| 计划模式 | 只读权限档 readonly（Phase 1 就有：--profile readonly），不加机制；要专门的提示词就写一个角色文件（Phase 2 的 --agent），不内置 | 1 就能用 | — |
| 常驻、触发、通知 | agent-host | 3 | — |
| 跨会话记忆 | memory 扩展 | 3 | — |
| 秘密 | Secrets 来源；保险箱 | 1 环境变量，3 保险箱 | — |
| 沙箱 | Env 的一个实现 | 3（vm） | 本机沙箱环境 |
| 观测 | 事件日志 + 用量 + `--debug`（运行时的可选诊断出口 `Diagnostics`，RT1）；重试时运行时发一条固定英文的 `Progress::Warning`（`model call failed (<class>); retrying in <秒，一位小数>s (attempt <n>)`，不落盘，R16）；不做遥测输出（D13） | 1 | 按 OpenTelemetry GenAI 的名字做一层映射（D13） |
| 思考强度 | 模型请求里的一个档位（off、low、medium、high，RT1b） | 1 | 各家怎么映射写在 `compat` |
| 装配记录 | 运行时的 `Custom` 事件 + 内容块 | 1 | — |

- Phase 1 agent-std 另用三个外部库（§18，版本由锁文件解析出来再钉死）：`globset` 0.4.22（权限档 `paths` 的通配，G7；Phase 2 的 grep、find、ls 也用它）、`regex` 1.13.2（`overflow_pattern`，G8）、`unicode-normalization` 0.1.26（G7 路径比对前的 NFC）。不用 YAML 库，`SKILL.md` 开头手写解析一个子集。ripgrep 的那几个库（grep-searcher、grep-regex、grep-matcher、ignore）和 similar 是 Phase 2 的候选，不放进 `[workspace.dependencies]`（§19 N94）。
- agent-runtime 另直接依赖 `dunce` 1.0.5（已经在 lockfile 里，是别的依赖带进来的）：`os.rs` 的规范路径在 Windows 上能写成普通路径就不带 `\\?\` 前缀（G7）；理由是 `std::fs::canonicalize` 在 Windows 上永远返回 `\\?\` 开头的路径（§18）。
- reqwest 0.13.5（`default-features = false`）开 `rustls`、`stream`、`json`、`socks`；`socks` 不带新依赖，lockfile 不变；不开的话，设了 `ALL_PROXY=socks5://<地址>` 的机器上请求直接失败（§18、STD1 的 D5）。
- TLS 库的退路（aws-lc 在某个目标上编不过时才用，编得过就不用）：换成 ring，三处一起改：reqwest 的特性换成 `rustls-no-provider`；加一个直接依赖 `rustls`（开 `ring`）；在建 HTTP 客户端的那一个函数里先装默认的加密实现（不装的话建客户端时 panic）（§18）。
- 版本号跟着 Phase 走（`0.0.x` 到 `0.3.x`，第 23 步过了是 `1.0.0`），工作区现在是 `0.0.1`；规则见 8.2 的“发布和安装”（§16 P0-6、§18）。

### 5.2 没做、但留了接缝的（§11“先不做、位置留好的”）

| 没做的 | 接缝在哪 | 动不动内核 |
|---|---|---|
| 跨进程钩子 | agent-std 加一个扩展 `ext/hooks.rs`（C6） | 不动 |
| 手动压缩 | 内核加一个输入 | **要动** |
| 子目录里的 AGENTS.md 按需加载 | instructions 扩展用钩子 1 注入 | 不动 |
| 命令行带附件 | 命令行 | 不动 |
| 长会话的状态快照 | 位置是 Store 加一个缓存；不做：打开时从 seq 1 边读边折，实测 5 MB 的日志折一遍 3.8 毫秒，一年的量是秒级，到分钟级之前不做 | 不动 |
| 长会话的内存 | Phase 3 第 17 步做：驱动只留最后一次压缩边界之后的事件，更早的补发从 Store 读；内核 `view` 的约定已经允许这样的后缀（3.8），内核不用动；执行器读日志只有三种读法（经 `view`、经 `find_call`、从后往前按事件种类找，不按下标取），到时不用动它们 | 不动 |
| 钩子 1 看压缩后的视图 | `HookCtx` 加一个字段 | 不动 |
| 进程死在中途留下的临时文件的清理 | 拿到写锁时顺手清 | 不动 |
| 把厂商报的“丢了哪些思考块”写进诊断 | `ModelDelta` 加一个变体 | 不动 |
| 按模型条目配图片的张数和像素上限 | `compat` 加键；内置的 DeepSeek 条目因此先不开图片 | 不动 |
| 会话分叉和回退 | 到时加字段，旧日志照读 | 不动 |
| 文件快照撤销 | 用 git | 不动 |
| 后台进程 | 一组工具 | 不动 |
| 待办清单工具 | 一个工具 | 不动 |
| 联网搜索 | 走 MCP | 不动 |
| 工具太多时按需加载 | 两个工具：找工具、代调工具 | 不动 |
| 写代码批量调工具 | 位置留好；约束：脚本里每一次调工具都照样过闸门、照样落盘；远程 MCP 接上后调用次数真的多了再做（CF7） | 不动 |
| 提问工具 | 等回答的机制随 总原则 2 撤回；要做走“新事件变体 + 版本号加一” | **要动** |
| 订阅额度登录 | — | 不动 |
| TUI | 调用方 | 不动 |

- 出处：§11 末段原话“除了手动压缩和提问工具，这些都不用动内核”。

### 5.3 三样接缝各在哪

循环工程（§10）：

| 要做的 | 接缝 | 现在 |
|---|---|---|
| 会话内自己接着干 | 以后给 `Extension` 加一个带默认实现的方法（例如“要停稳时”）；`HookCtx` 不带运行时句柄，钩子调 `send` 会互相等死 | 不做（R4） |
| 会话外反复跑 | 调用方用 7 个调用加 `request_id` | 能用 |
| 定时再来 | Phase 3 宿主的定时器到点发 `Inbound{origin=Trigger{name}}`；助手要“到点再来”用 `schedule` 工具向宿主登记定时、立刻返回 | Phase 3（P3-A、P3-3） |
| 改提示词和 skill 再评测 | 它们都是文件，`evals/` 出分数 | 能用 |

图工程（§10、P2-A）：

| 要做的 | 接缝 | 现在 |
|---|---|---|
| 模型自己拆 | 一条助手消息里几个 `agent` 调用；角色写了 `tools`、每一项都是只读的内置工具（`read`、`grep`、`find`、`ls`）的报 `Shared` 并发跑，别的（能写的、带 MCP 工具的、没写 `tools` 的角色，不带角色，`resume`）报 `Exclusive` 串行；不做工作树隔离 | Phase 2 |
| 固定的图 | 像工厂那样在调用方里自己记账 | 调用方 |
| 节点之间传东西 | 子会话最后一条回答作为 `agent` 工具的结果交回父会话；内容块按会话放，不跨会话引用（D1） | Phase 2 |
| 带格式的结果 | 做成一个工具，子会话必须调它交结果，工具参数的格式就是要的格式；不给内核或运行时加字段 | 能用 |
| 后台子会话 | `agent` 工具带 `background=true`（第 17 步加这个参数，改 `tools/agent.rs`、`ext/agents.rs`）立刻返回子会话编号；子会话停稳后宿主给父会话发 `Inbound{origin=Assistant{session}}`。`background` 这个键不从配置文件生效：`agentd` 建运行时时在 `RuntimeOptions.ext` 的 `agents` 表里把它设好（不管文件里怎么写）：配了 `[ext.limits] daily_cost_micros` 设成 `true`，没配设成 `false`（这时 `inspect` 报 `background is only available when [ext.limits] daily_cost_micros is set`）；命令行建运行时时把它从 `agents` 表里去掉（`11-cli.md#open` 第 11 步多一行，第 17 步的主干卡改 `crates/agent-cli/src/open.rs`）。所以 `config.toml` 里写了也没用，命令行下 `inspect` 照旧报 `background is only available in agentd`。理由：`openagent` 和 `agentd` 读同一份 `config.toml`，命令行没有人替后台子会话送回结果。花费有上限：同时没停稳的后台子会话最多 `max_concurrency` 个，新子会话的上限扣掉已停稳的实际花费和在跑的上限之和；`agentd` 只有配了 `[ext.limits] daily_cost_micros` 才开后台子会话，管每日上限的扩展 `limits` 和后台子会话同在第 17 步做，宿主把它加进每个会话的扩展清单（紧跟在 `stop` 后面，不看配没配每日上限，没配时它什么都不拦；子会话照抄父会话的清单）；后台子会话只许顶层会话开（子会话里带 `background=true` 的调用答 `Error`）；父会话的上限（含前台子会话经 `add_usage` 记进来的）和它开的后台子会话的总花费各算一份，合起来最多两倍，另加每个会话最后一步的超出，管总量的仍是每日上限；备忘只在进程里，`agentd` 重启后从零记起，这一段只靠每日上限（§13 P3-3）。 | Phase 3（P3-A） |

接别的模型（5.7、D8）：

| 档 | 做法 | 改不改代码 |
|---|---|---|
| 1 | 只写配置：任何 OpenAI 兼容或 Anthropic 兼容的地址，包括本机起的网关或本地模型服务；OpenRouter、LiteLLM 代理、Bifrost 这类网关当成一个 OpenAI 兼容协议的模型条目（`base_url` 指过去）；怪癖写进封闭键清单 `compat`（六个键：`headers`、`thinking_replay`、`overflow_pattern`、`thinking_format`、`stream_usage`、`prefix_mismatch`，G8） | 不改 |
| 2 | 外面放一个网关，把别的协议转成这两种 | 不改 |
| 3 | 写一个新的 Rust Provider，登记进模型协议表 | 要编 agent-std 或新包 |

- 留好的口子：`served_by`、`FailClass`、`Thinking{sig, provider}`、`Opaque{provider, data}`、`options`（原样带给厂商）、思考强度档位（§10 路由表、3.2、5.7、RT1b）。

---

## 6 安全边界

### 6.1 每个 phase 的威胁模型（§9、G10）

| Phase | 防什么 | 不防什么 |
|---|---|---|
| 1、2 | 模型犯错；被网页内容带偏 | 放开 bash 之后，恶意仓库里的代码：它能改 `~/.open-agent`、能往 jsonl 里写、能留后台进程。同一台机器上的恶意进程 |
| 1、2（工厂） | 防恶意代码靠隔离：一个工人一个容器或系统账户；令牌权限收窄；不共用会话目录（§14 工厂的隔离约定） | 权限档和批准本身不防恶意代码 |
| 3 | 加沙箱用户、保险箱、脱敏、设备签名、加密虚拟机；目标是员工、云厂商、模型厂商都看不到内容，分阶段做到：第 22b 步之前钥匙是本机文件（P3-8），拿得到这台机器的员工和云厂商就拿得到钥匙；第 22c 步之前模型厂商看得到发给模型的全部内容（§9） | 擦除管不到厂商那边的副本、磁盘上的残留、整盘回滚（连同回滚之后被重做的外部动作）、别的事件里出错的文字（`Interrupted{Failed{message}}`、`Custom` 里 `hook_failed` 的 `message`）、闸门判不合法的调用的出错文字（内核落的 `ToolResult{Error}`，标签是空的，可能带参数的片段）、诊断日志（P3-9）；本地 MCP 服务器是完全可信的代码（G13） |

- 已知缺口：子进程自己 `setsid` 逃出进程组，超时或取消时整组杀进程杀不到它（D5）。Phase 1 不支持命令结束后留后台进程（D5）。
- 已知限制（权限是护栏不是沙箱）：批准的是根里的甲，执行前有人把路上的目录换成了链接、落到根里的乙，Phase 1–2 挡不住；要挡住得靠 Phase 3 的沙箱用户和虚拟机（R14、P3-13、P3-I）。
- 这一轮新加的几条和它们的代价（逐条在 6.2 的表里）：
  1. 安装脚本只防下载传坏，不防发布源被换：包和 `SHA256SUMS` 从同一个发布页取，包没有签名和公证（§16 P0-6）。
  2. 代理变量会被模型跑的命令看到：环境变量白名单里有代理变量，代理地址里如果带账号密码，模型跑的命令能读到（SEC2）。
  3. 钩子 3 看不到二进制内容：图片和别的二进制在钩子 3 之前已经由产生它的一方落成内容块（RT9、§9）。
  4. 目录权限：全局目录和会话目录在 Unix 上新建时是 0700；Windows 靠用户目录自带的访问控制（G16）。
  5. 会话不能被两个进程同时打开，在锁按进程算的文件系统上（一些网络文件系统）只能尽力而为；`doctor` 的上锁检查在这种情况报 `warn`（§7）。
- 擦除后重放：I6 没有例外。状态里不放出错文字（停下的原因在状态里是 `StopCause`，出错文字只在事件里），所以擦除后重放出来的状态和正在跑的会话内存里的一致；不加新的事件种类，擦除的审计记在宿主自己的库里，不进会话日志（3.6、3.11、4.3.2 的 3c、§19 N78、N84）。
- 工厂的隔离约定管的是产品拿去处理不可信仓库的部署。造 OpenAgent 自己的 8 条跑道另算：仓库是自己的，隔离单位是整台执行机（§14 跑道的隔离，见 4.4 的 6j）。

### 6.2 SEC 规矩全表（§9）

| 编号 | 规矩 |
|---|---|
| SEC1 | 层分可信和不可信（5.3 规矩 6）；不可信的层只能加新名字（G1）；提示词表只从可信层读（G3）。可信的配置目录进只读根，写文件的工具写不了：这些目录里的东西下次打开时带着权限生效（`config.toml` 里要启动的进程、权限档、角色）。它们本来就在根目录里面、读得到；列进只读根只多一个效果：`Env::resolve` 对它们的写一律回 `ReadOnly`（只读根放在根目录里面时只读根优先，R14），模型不能用写文件的工具给自己加权限。命令行开会话时按这个顺序放进 `ro_roots`（每一项都要是目录，各取真实路径，出错就跳过；和前面放过的路径相同就不再放）：全局目录下的 `skills`；主目录下的 `.agents/skills`（没有主目录就跳过）；全局目录本身，条件是它在项目目录里面；项目被列为可信时，项目的 `.open-agent`、`.agents`；项目的 `.git`，可信不可信都列（下一次跑 git 命令时，git 会执行 `.git` 里的钩子和 `config` 里的 `core.hooksPath`、`core.fsmonitor`、过滤器，跑的人是用户或跑道，不经过审批；模型不该能用写文件的工具在那里埋命令；工作树里 `.git` 是个文件，不是目录，跳过，它指的 git 目录本来就在根目录外面）。不可信项目的 `.open-agent` 不列：那一层本来就带不了权限。子会话的只读根沿用父会话的那一份（运行时把会话的只读根放进 `AssembleCtx.ro_roots`，`agents` 扩展从那里拿，P2-A），命令行只给主会话算。bash 能写这些目录，属于已写明的边界（G10：放开 bash 之后不防恶意代码）。原来只放 skill 目录：全局目录落在根目录里时、可信项目的 `.open-agent`、`.agents`，模型用写文件的工具就能改，下次打开时带着权限生效；机制不用加，`MemEnv`、`LocalEnv` 的 `resolve` 本来就是只读根优先（§19 N122） |
| SEC2 | 子进程的环境变量用白名单，按系统分（默认清单在 `os.rs`），加可信配置里 `[env.local] pass_env` 列的，别的一律不传：Unix 是 `PATH HOME LANG LC_* TERM TMPDIR USER SHELL`；Windows 另有一份（名字不分大小写，含 `SystemRoot`、`PATHEXT`、`ComSpec`、`USERPROFILE` 等，全文见 STD2 的 G11）；两个系统都加代理变量，大小写两种写法（`HTTP_PROXY HTTPS_PROXY ALL_PROXY NO_PROXY http_proxy https_proxy all_proxy no_proxy`）。代价：代理地址里如果带账号密码，模型跑的命令能读到。模型的 key 只在 Provider 里用；Provider 把密钥从任何出错信息里抹掉（G11、STD2） |
| SEC3 | `Custom.owner` 由运行时填 |
| SEC4 | 闸门取最严，出错超时算拒绝；钩子 3 只能删 |
| SEC5 | 批准绑内容：凭证是 `susp_seq`，批准的是日志里记下的那份参数（或 `Resumed` 里记的改过的版本）；用过就失效；执行前再过闸门。对话里说“可以”只是一条排队的消息 |
| SEC6 | 判断不了的调用按 `External` 处理，默认要问；MCP 工具一律 `External` + `Exclusive`、不带路径，标注只进 `summary`（G13） |
| SEC7 | 工具清单和系统提示词在一次装配内固定，防服务中途改说明 |
| SEC8 | 默认不外发：没有遥测、没有自动更新、只连配置里写的地址；CI 里断网跑测试 |
| SEC9 | 外面来的内容带 `origin`：模型看得到来源（消息前缀）；做规则的扩展从钩子 4 收到每条 `Inbound`（带 `origin`），可以据此在钩子 2 收紧；闸门本身不看 `origin`。标签字段保留，Phase 1–2 恒为空，标签的处理推到 Phase 3（D1） |
| SEC10 | 供应链：依赖白名单（内核列到间接依赖）、cargo-deny、锁文件、钉死工具链、TLS 用 rustls（`deny.toml` 禁 `openssl`、`openssl-sys`、`native-tls` 三个包；系统的根证书照用） |
| SEC11 | 子会话（全文在 §12 P2-A）：闸门 = 父会话权限档 + 角色权限档取最严；角色的工具必须是父会话工具的子集；一律无人值守：开子会话时 `SessionConfig.ask` 直接给 `Deny`（4.2）；根会话深度 0，子会话深度 = 父 + 1，深度等于上限（默认 2）的会话不能再开子会话；用量 `ctx.add_usage` 算进父会话预算；子会话的 `max_cost_micros`：父会话有上限时 =（父的上限 − 父已花的）÷ 并发上限（默认 4），父会话没有上限时子会话也没有；`max_steps` 不设（配置里没有步数的默认值，G6），和父会话无关 |
| SEC12 | 资源：输出在采集时就封顶（留头 `capture_head_bytes`、留尾 `capture_tail_bytes`，默认各 1048576 字节，带总字节数）；超过单个内容块上限（`blob_max_bytes`，默认 16777216）的不存（Store 报 `BlobTooLarge`，`ingest` 记 `Gone{NotKept}`）；read 有最大字节数（`read_max_bytes`，默认 10485760）、不读非普通文件；单条输出截断（`tool_output_max_lines` 2000、`tool_output_max_bytes` 51200）；每个会话的内容块总量有上限（`blob_session_max_bytes`，默认 1073741824 即 1 GiB，可配，超了 `put_blob` 报 `BlobQuota`，那次工具结果记 `Error`，经 `send` 进来的则这次 `send` 失败）；两个内容块上限都由 Store 把关，建 Store 时给（D1）；订阅方慢了让它重读，不让它拖住会话。这些键都在配置表 `[limits]` 里，键名定死 |

§9 里另列的条目：

| 条目 | 规矩 |
|---|---|
| G15 | 批准提示显示工具名和完整的有效参数，不只是 `summary` |
| G13 | 本地 MCP 服务器是完全可信的代码；通过 `Env` 起进程；客户端不声明 roots、sampling、elicitation；服务器发来的请求一律答 method-not-found |
| X14 | 内核 `#![forbid(unsafe_code)]`；5 条 clippy `deny`；依赖白名单 11 个包；全工作区不许开 `serde_json/preserve_order`；serde 和 serde_json 用默认特性 |
| G12 | `SessionId` 必须匹配 `[a-z0-9][a-z0-9_-]{0,63}`（1 到 64 个字符，第一个是字母或数字），而且不是 Windows 的保留设备名（三个系统都查）：`con prn aux nul`、`com0`–`com9`、`lpt0`–`lpt9`，加 `COM¹ COM² COM³ LPT¹ LPT² LPT³`、`CONIN$ CONOUT$`；清单整个仓库只有一份（`os.rs` 的一个函数），格式检查只写一处（`handles.rs` 的 `is_session_id`）；内容块 hash 必须是 64 位小写十六进制 |
| R14 | `Env` 不降级：本地 Env 找不到 shell、Windows 上根目录不在本机盘符下也算起不来；出根报错（只读根且 `access=Read` 除外）；只读根在根目录里面时只读根优先，写回 `ReadOnly`（SEC1）；闸门第 1 步把每个路径换成 `resolve` 之后的规范路径，报错的调用是 `Invalid`；路径检查一律对解析后的真实路径做（先 realpath，根本身也先 realpath），符号链接可以走，指到允许的根之外就拒绝，可信层的 skill 目录也一样；工具执行时再 `resolve` 一次。已知限制：批准和执行之间路上的目录被换成链接、落到根里的另一处，Phase 1–2 挡不住 |
| D5 | 已知缺口：子进程 `setsid` 逃出进程组；Phase 1 不支持命令结束后留后台进程。进程树整组杀：Unix 用进程组，Windows 用作业对象（只写在 `env/os_spawn.rs`，X26） |
| G7 | 路径比对前 NFC 归一（`unicode-normalization`）、不分大小写（所有平台，标准库的 `to_lowercase`，先 NFC 再转小写，规则里的写法和路径两边都这么做）；`paths` 的通配用 `globset`（`literal_separator(true)`，`*` 不跨目录）；每个路径单独匹配取最严；没有路径的调用（bash）只匹配不带 `paths` 的规则；权限档的路径一律按 `/` 比：钩子 2 把闸门给的规范路径换成相对会话根目录的路径，用 `os::display_path` 写成文字（Windows 上 `\` 变成 `/`）再匹配。Windows 专有的路径处理从 Phase 0 起就做：用户和模型给的路径只收三种写法（相对路径、盘符加分隔符、Git Bash 写法 `/c/a/b`），两个分隔符开头的（含 UNC 和设备路径）、盘符后面不跟分隔符的、一个分隔符开头的一律拒绝，各有一句固定的英文；会话的根目录和只读根必须在本机盘符下（`os::root_problem`）；规范路径不带 `\\?\` 前缀（`dunce`）；路径的每一段都查名字合法性（结尾的点或空格、`< > : " \| ? *`、控制字符、保留设备名），规范化的结果再查一遍 |
| D1 | read 只认本会话日志里出现过的 `blob:<hash>` |
| R16 | 有扩展声明 `redacts=true` 时不发工具输出的 `Progress` |
| G11 测试 | 两种协议各用自己的头（`authorization`、`x-api-key`）：假服务器把这个头原样回显，日志和 `--json` 输出里不许出现密钥 |
| 二进制和钩子 3 | 钩子 3（遮盖）管的是文字；图片和别的二进制在钩子 3 之前已经由产生它的一方落成内容块（RT9）。钩子 3 删掉引用它的块以后，那个内容块没有人引用、读不出来（`Blobs::get` 只给日志里引用过的），但字节还在盘上，要等 Phase 3 的擦除和清理。工具被取消或进程崩溃也会留下没人引用的内容块，只占配额 |
| G16 | 全局目录和会话目录在 Unix 上新建时权限是 0700（已有的不改；已有的、别的用户能进的，`doctor` 报 `warn`）；Windows 靠用户目录自带的访问控制，把全局目录指到共享位置是用户自己的事（已知限制，§16 P0-6） |
| 安装和发布（§16 P0-6） | 安装脚本下载包和 `SHA256SUMS`、核对 sha256，不对就停、不安装；两样从同一个发布页取，包没有签名和公证，所以只防下载传坏，不防发布源被换（签名和公证公开发行之前要补）。源码树里两个脚本的下载地址是占位符：发布工作流换掉，换完还有占位符就失败；脚本自己见到占位符、又没另给 `--base-url` 或 `--from` 时一行报错退出。不盖别人的程序：安装目录里已有同名文件、它的 `--version` 不以 `openagent ` 开头就停下（加 `--force` 才盖）。三个 action 钉到完整的提交 SHA |
| 会话锁（D2、§7） | 写锁是日志旁边单独的锁文件 `<会话目录>/<session_id>.lock`，建了就不删；`doctor` 另开第二个句柄查锁：它拿不到锁是 `ok`；它也拿到了锁报 `warn`（同一个进程里分不出“锁完全不起作用”和“锁按进程算”，一些网络文件系统是后一种，单个 `openagent` 照常能用）；锁文件打不开、第一把锁上不了才是 `fail`。已知限制：在这种文件系统上，“同一个会话不能被两个进程同时打开”只能尽力而为 |

### 6.3 保险箱的内存防泄露和 VM 隔离（§13 P3-12、P3-13、P3-I，逐条）

| # | 规矩 |
|---|---|
| 1 | 密钥类型：自己的薄包装（底层用 zeroize，版本 P3-0 定），drop 时清零；不实现 `Debug`、`Display`、`Serialize`、`Clone`。不用 secrecy（两年没发版） |
| 2 | 保险箱从不把明文交给会话。只提供“代办”操作：往浏览器字段里填、带着密钥发一次 HTTP（目的地在白名单里、不跟重定向）、签名。明文只存在于这些调用的内部。核对目的地；用一次记一笔 |
| 3 | 进程加固（agentd 启动时做，做不到就不启动）：关 core dump（`RLIMIT_CORE=0`）；Linux 上 `PR_SET_DUMPABLE=0`，同 uid 的进程不能 ptrace；密钥所在的页 `mlock`；VM 不配交换区，或者交换区加密。平台相关的这几样只写在 `agent-host/src/os.rs`、`agent-vault/src/os.rs`（X26） |
| 4 | 沙箱用户和宿主用户分开：沙箱用户读不到保险箱的文件、库、socket（0600 + 查对端 uid） |
| 5 | 泄露测试：种一个假密钥，在日志、发给模型的请求、通知、`Progress`、崩溃转储里搜，都不许出现。归第 20 步的检查（P3-12） |
| 6 | VM 隔离：一个账户一台 VM，不共用磁盘；宿主接口只走本地 socket 或钉住证书的通道；控制面只看得到结构，看不到明文；22a、22b、22c 的拆分不变；22b（机密 VM 探查）要 owner 先批钱 |

相关的 Phase 3 规矩：
- 带密钥的请求不跟重定向；遮盖扩展向保险箱问“这段内容里有没有本会话用过的密钥”（P3-E）。
- 浏览器用单独的系统用户，CDP 只有宿主能连；或者填密钥的会话不给 exec 类工具（P3-E）。
- 沙箱里的文件和进程以沙箱用户身份跑（P3-E）：帮手进程是 `agent-helper` 一个程序（`agent-personal/src/bin/agent-helper.rs`，平台相关的在 `agent-personal/src/os.rs`），系统服务以沙箱用户、浏览器用户各起一个实例（`infra/systemd/agent-helper@.service`）；沙箱的那个包一个 `LocalEnv` 做文件和进程的事，浏览器的那个只起浏览器、把管道交给宿主。细节到第 21 步的卡再定（P3-13）。
- 模型的密钥是单独的一条路：模型条目写 `key = { vault = "名字" }`，`VaultSecrets` 取出明文交给 Provider（只有 Provider 调 `Secrets::get`）。能走这条路的密钥由可信层的模型条目点名，沙箱里的会话改不了那份配置。明文在 Provider 里是普通的 `String`，用完就丢；HTTP 客户端里的那份副本清不掉，这一点写进用户能看到的说明。写法：P3-0 给 `KeyRef` 加 `Vault(String)`；命令行用的 `EnvSecrets::get` 遇到它回 `Err(SecretError{message: "vault keys are only available in agentd"})`；宿主里实现 `Secrets` 的是 `VaultSecrets`（`agent-host/src/secrets.rs`，`[P3-0→20]`）：`KeyRef::Vault(名字)` 从保险箱取，`KeyRef::Env(..)` 照 `EnvSecrets` 取；第 16–19 步宿主建运行时用 `EnvSecrets`，第 20 步的主干卡把它换成 `VaultSecrets`（P3-12）。钥匙的接口 `KeyProvider` 和第 16 步的那一种来源（先读本地文件）在 `agent-host/src/keys.rs`；验明环境后领钥匙的 `AttestedKeys` 放 `agent-host/src/keys_attested.rs`，属第 22b 步，P3-0 不建（P3-8）。一个文件只归一步。
- 保险箱条目的三条宿主命令 `SecretPut`、`SecretRemove`、`SecretList` 只许设备通道和本机 socket；会话里的工具以沙箱用户身份跑，连不上这两条路；`value` 不进任何日志（P3-1）。
- 远程 MCP 的 OAuth 令牌只在保险箱；外部审计要求时保险箱拆成单独进程（P3-F）。
- 设备和批准：设备清单只在宿主的库里；新设备要已登记设备签名（第一台用开机码：`devices` 表是空的时候宿主生成，即第一次启动，或者设备删光之后）；证书在配对时钉住（`AddDevice` 加进来的设备，由介绍它的那台设备把宿主的地址和自己钉住的 `host_pin` 交给它，它第一次连宿主时核对，不等就不连）；本地 socket 0600 并查对端 uid；设备通道上没签名的批准拒收；本机 socket（权限 0600，并查对端 uid）上的 `Resume{Approval}` 不带签名，能连上它的只有宿主用户；签名盖的是设备发来的那段字节本身：一个 JSON 对象，字段 `account`、`session`、`of`（等批准的那条 `Suspended` 的 seq）、`decisions`（整份，含 `edited_args`）；宿主先对这段字节验签，再解析，再核对 `account`、`session`、`of` 和当前等批准的那一条一致，不一致拒收；不引入“规范 JSON”；内核事件里不记签名；没有“只改不批”这个操作（P3-C、P3-14、N69）。
- 第一台设备的配对不是“谁先来信谁”（P3-14）：开机码是 16 个 base32 字符（80 比特），15 分钟有效，只能用一次，连错 5 次作废，不上网；`Pair` 带 `payload`（设备在这条连接上看到的宿主证书公钥摘要、设备号、名字、公钥、证书摘要）和以开机码为密钥算的 `proof`，宿主核对摘要和 `proof` 再回 `host_proof`，设备验不过就放弃。配对的回答丢了，设备在开机码原定的 15 分钟里重发逐字节相同的 `Pair`，宿主不改任何状态、再回同一个 `host_proof`（重发之前设备核对新连接上宿主证书的摘要等于 `payload` 里的那个）；过了 15 分钟经本机 socket `RemoveDevice` 再重配。中间人换了证书，摘要就对不上；不知道开机码，改不了 `payload`，也造不出 `host_proof`。加设备（`AddDevice`）签名盖六个键 `account`、`device`、`name`、`public_key`、`cert_pin`、`at_ms`，宿主拒收 5 分钟内收到过的同一段内容和已经登记的设备号。键名和报错原文在 `docs/04-spec/15-phase3.md` 9.1 节。
- 通知只带类别，不带内容（P3-15）。控制面看不到明文，没有钥匙（P3-16）。

### 6.4 可信层和不可信层（5.3 规矩 3、6，G1–G5，§17 运行时目录）

| 层 | 可信 | 能放什么 |
|---|---|---|
| 内置（编进程序） | 是 | 全部 |
| 全局 `~/.open-agent/` | 是 | 全部：`config.toml`、`AGENTS.md`、skills、prompts、profiles、agents、commands、packs（Phase 2）、sessions |
| 全局 `~/.agents/skills/` | 是 | skill（G5）；作为只读根交给 Env |
| 包 `~/.open-agent/packs/<名字>/` 或 `--pack <目录>`（Phase 2） | 是 | 一层目录；同一层多个包按配置里列的顺序。命令行把每个包存在的 `skills/` 目录加进主会话的只读根（位置在全局和主目录的 skill 目录后面；子会话沿用，SEC1）。 |
| 项目 `<项目>/.open-agent/` | 否 | 只能放内容：skills、commands；只能加新名字。`agents/`、`prompts/`、`config.toml`、`profiles/` 只在项目被列为可信时才读（不可信层里不放角色：角色带权限档和模型名，5.3 规矩 6） |
| 项目 `<项目>/.agents/skills/` | 否 | skill，只能加新名字 |
| 助手自己写的 skill（Phase 3） | 否 | 写进主助手会话根目录的项目层：`<根目录>/.open-agent/skills/<名字>/SKILL.md`，下一次装配生效；只能加新名字，盖不掉可信层的同名项；带不了要启动的进程、权限档和角色。助手不写角色：写进项目层 `agents/` 的角色文件不会被加载，要新角色由用户放进可信的层。宿主从不把账户的工作目录列为可信（P3-2） |
| Phase 3 账户层 | 是 | = VM 里的全局目录，不另加一层；`~/.open-agent` 属于宿主用户，沙箱用户写不了 |

- 覆盖顺序：内置 < 全局 < 包 < 项目；不可信层和可信层重名时可信层赢（5.3 规矩 3、G1）。
- 权限档、要启动的进程、模型条目、默认选哪个档、角色，只从可信层读；角色只能把权限收窄；想让某个项目可信，在全局配置里把它的目录列出来：`[trust] projects = ["<绝对路径>"]`，只读全局那一层的，按解析后的真实路径整项相等来比，不做前缀匹配（5.3 规矩 6、5.5、§19 N92）。
- 提示词表（系统提示词、压缩提示词、工具描述）只从可信层读；`AGENTS.md` 例外：从项目读，按 G4 的取法（只读全局目录和会话根目录两处，各取 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 里第一个能用的，不沿目录往上找），不跟符号链接出项目根，总量上限 32 KiB（G3、G4、STD5）。
- 管权限的文件严格（不认识的键报错），管内容的文件宽松（N16、5.5）。
- 可信的配置目录（全局目录落在项目里面时的全局目录本身；可信项目的 `.open-agent`、`.agents`）、项目的 `.git`（可信不可信都列）和可信层的 skill 目录一起作为只读根交给 Env，写文件的工具写不了；清单和顺序见 6.2 的 SEC1（R14、G5）。子会话的只读根沿用父会话的那一份（运行时把会话的只读根放进 `AssembleCtx.ro_roots`）。

---

## 7 完整的结构化目录（Phase 0 → Phase 3）

机器认的归属在任务卡（owns、creates），plan.py check 查；这里的目录是给人看的同一份内容，各 phase 的骨架卡改卡时一起改。

规则（§17 原文）：
- 机器认的归属在任务卡（owns、creates），plan.py check 查；这里的目录是给人看的同一份内容，各 phase 的骨架卡改卡时一起改。
- 仓库根目录在下面写成 `repo/`：交付包里是 `repo/` 这个目录，仓库建好之后就是仓库的根。
- 方括号是建它的那一步（第 16 节）。`P0-n` 是 Phase 0 的第 n 个 PR，数字是步号。
- 各包 `tests/` 下的测试文件按任务卡列，方括号里是写它的那张卡的编号（`P1-K05`、`P2-S01` 这样的；`docs/tasks/*.json` 里卡的 `tests`）。标签和卡号的对应：`P0-1` 到 `P0-6` 是骨架卡 `P0-G01` 到 `P0-G06`，`P2-0` 是 `P2-G01`，`P3-0` 是 `P3-G01`。
- `[P0-n]`：这个 PR 里写完，之后冻结。`[P0-n→k]`：P0-n 建桩，第 k 步写实现。只有一个数字：那一步新建并写完。
- 入口文件（`lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、各包的 `Cargo.toml`）一律标 `[P0-n]`（Phase 3 的标 `[P3-0]`），不写 `[P0-n→k]`；标 `[P0-n]` 的文件里没有 `todo!()`、`unimplemented!()`（X2）。agent-std 的各个子目录有没有 `mod.rs` 以骨架实际的文件为准。
- 四个包的 `lib.rs`（agent-cli 另有 `main.rs`）P0-1 先放占位（空的 `lib.rs`，和只有 `fn main() {}` 的 `main.rs`），方括号里标的是它得到 Phase 0 最终内容的那个 PR。
- `[P2-0]`、`[P2-0→k]`、`[P3-0]`、`[P3-0→k]`：这个 phase 的骨架 PR 里写完，或骨架 PR 建桩、第 k 步写实现（X21）。`[P3-0]` 写完的有：模块声明、`register()`、Phase 3 新包的 `Cargo.toml` 和根 `Cargo.toml` 的工作区成员（X2 的例外）。
- 资产文件：Phase 1 的（agent-std 的 `models.toml`、`prompts/system.md`、`prompts/compact.md`、`prompts/tools/{read,write,edit,bash}.md`、`profiles/default.toml`、`profiles/readonly.toml`）标 `[P0-4]`，按 spec 写出真内容，之后冻结，spec 用 include 引用它们；Phase 2 的（`prompts/coding.md`、`prompts/tools/{grep,find,ls,agent}.md`）标 `[P2-0]`。Phase 3 的提示词、角色、权限档和测试文件仍写“那一步新建并写完”。
- 下面三段照 §17 原样抄，是一棵树逐步长大：7.1 是 Phase 0–2 的全部文件，7.2 是 Phase 3 往同一棵树上加的，7.3 是运行时目录。一行写几个文件的，方括号对那一行的文件都适用。

### 7.1 Phase 0–2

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
```

### 7.2 Phase 3 加的

```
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
```

### 7.3 运行时目录

```
~/.open-agent/        config.toml  AGENTS.md  skills/  prompts/  profiles/  agents/  commands/  packs/（Phase 2，G9）  sessions/
~/.agents/skills/     （可信层的 skill，G5）
<项目>/.open-agent/   skills/  commands/        （不可信，只能加新名字，G1）
                      agents/、prompts/、config.toml、profiles/ 只在项目被列为可信时才读（G3、5.3 第 6 条）
<项目>/.agents/skills/（不可信，G5）
全局目录和会话根目录各一处：AGENTS.override.md、AGENTS.md、CLAUDE.md 取第一个能用的；不往上找（G4）
sessions/<id>.jsonl   sessions/<id>.blobs/<sha256>   sessions/<id>.lock   （内容块按会话放，D1；锁文件建了就不删，D2）
（全局目录 = 环境变量 OPEN_AGENT_HOME，没设就是 <主目录>/.open-agent，5.3；Unix 上新建时权限 0700，G16）
```

---

## 8 每个 phase 怎么做、怎么接

- 名字对照：P0-1 到 P0-6 就是任务卡 `P0-G01` 到 `P0-G06`；P2-0 = `P2-G01`；P3-0 = `P3-G01`（§16）。
- 每个 phase 开头有一个骨架 PR（强模型做），合并之后这个 phase 的任务才并行；Phase 0 的六个 PR 就是 Phase 1 的骨架（P0-6 是发布和安装）；Phase 0 的六个 PR 不手工拷文件，用 `python3 -I tools/plan.py slice <骨架卡> --bundle <交付目录>` 从交付的目录里切（X21）。
- 本机做过什么（§15 原句；本文件别处说到本机验证的，都以这一句为准）：本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。
- 这次本机编译检查是设计期间对 X8 的一次例外，经 owner 同意，用来验证交付的骨架；X8 本身不变，从现在起本机不跑 cargo。检查脚本在仓库外，不属于交付的仓库；骨架定稿的标准是它的 `check`（整个工作区、全部目标）和 `bin`（只查 agent-cli 的可执行文件这条链，`testkit` 关着）两种跑法都是 0 个错误、0 条警告（§15、§19 N105）。
- 仓库按私有处理：`LICENSE` 等仓库公开时再加，不属于 P0-1；四个包的清单写 `publish = false`。用哪种许可证、公不公开是 owner 的决定，现在没定；不发布的包先标明，免得误发（§16 P0-1、§17、§19 N112）。
- owner 的 Mac 不跑 cargo 的测试和构建；执行模型要一台能跑 `cargo test -p 包 --test 名` 的机器，机器上的 bash 要 3.2 及以上（`tools/lane.sh` 不用 bash 4 才有的写法，空数组展开也用老版 bash 认的写法）；合并证据只认 CI（X8、§15、§19 N122）。
- 测试不用固定端口：要监听的测试一律绑 `127.0.0.1:0`，由系统分配；8 条跑道在同一台机器上并行跑测试，固定端口会撞（§15、X13、§19 N96）。

### 8.1 验证方式（§15，M1–M13；脚本名见 X25）

| 编号 | 方式 | 跑在哪 |
|---|---|---|
| M1 | 单元和集成测试（都在各包 `tests/`），cargo-nextest；doctest 另跑 `cargo test --doc` | CI：每个 PR 在 Linux、macOS、Windows 上都跑（M10） |
| M2 | 内核模拟：随机输入 × 每个落盘和动手之间的点模拟崩溃，查 14 条不变量（I1–I14）。`tests/sim.rs`（第 2 步，`strong`）自带固定种子的生成器和 I1–I14 的检查；P0-5 给的是数据：参考模型从固定种子的随机运行里抽出深层的步，写成 `vectors/random.json`（`run_decide_vectors("random.json")` 直接跑，至少 200 条），两者互补 | CI |
| M3 | 测试向量：输入序列 → 期望的事件和 effect；含 T16 全表；数据 `crates/agent-kernel/tests/data/vectors/*.json`（每条规则一个 `tNN_<名字>.json`，从 `t01_send.json` 到 `t15_custom_emit.json`；U 的 `u_stale_usage.json`；另有 `table.json`、`evolve.json`、`view.json`、截断的 `truncate.json`（3.9）、PRD 四例的 `prd.json`、M2 用的 `random.json`），由参考模型（`model/gen_vectors.py`）生成；运行器 `run_decide_vectors`、`run_evolve_vectors`、`run_view_vectors`、`run_truncate_vectors` | CI |
| M4 | 旧日志兼容；`v` 大于支持的版本就拒绝；`golden/v1/` 每个场景一份 `<场景>.jsonl` 加 `<场景>.expect.json`（场景名见第 7 节，由 `model/gen_golden.py` 生成）；运行器 `run_golden` | CI |
| M5 | 真杀进程：测试工具先写标记文件再阻塞，测试看到标记再杀；定时器用 tokio 暂停时钟 | CI：三个系统每个 PR（M10） |
| M6 | 验收脚本：真命令行 + 假模型服务 | CI |
| M7 | 真模型验收和成绩表（`evals/`） | 每晚，要 key；只有仓库变量 `NIGHTLY_LIVE` 等于 `true` 时才跑，默认不跑：每晚调真模型要花钱，owner 批准后才在仓库设置里把它设成 `true`，不用改文件（`16-ci-and-gates.md`） |
| M8 | 断网：先 `cargo fetch`，再 `sudo unshare -n`（里面先 `ip link set lo up`）跑 `cargo test --offline`，覆盖 M1–M6 | CI（Linux），`ci.yml` 里单独一个作业 `offline` |
| M9 | 依赖白名单、cargo-deny、rustfmt、clippy `-D warnings`、`tools/check_rails.sh`（每个 PR 查依赖白名单、`preserve_order`、`extern crate std`、`tools/` 和 `ext/` 里的 `std::fs`、`tokio::fs`、`std::process`；从 P0-5 起另查 `docs/tasks/frozen.json` 列的冻结文件里没有 `todo!()`、`unimplemented!()`；平台专有的写法只在 `os.rs`、`os_*.rs`（X26）；`--gate g1` 时加查 `crates/` 下 `.rs` 里的 `todo!()`、Phase 0 那句固定提示、带“骨架”字样的 `allow(dead_code)` 和根 `Cargo.toml` 里的 `unused_dependencies = "allow"`）、`check_paths.py`、`check_tdd.py`、`check_elision.py`、`spec_include.py --check`（引用冻结文件的代码逐字比；归卡文件的代码块是骨架时的桩，不比，X22） | CI |
| M10 | 三个系统全套测试；部署冒烟；发布构建 | 每个 PR：Linux、macOS、Windows 都跑全套测试；栏杆、clippy、deny、参考模型这些只需要跑一次的检查只在 Linux 上跑；部署冒烟三个系统都跑（§16 P0-6）。发布构建（release 配置、musl、静态 C 运行库，`release.yml`）只在 tag、手动、每周定时的时候跑 |
| M11 | 另一个模型评审每个 PR：Bugbot（和写代码的 DeepSeek 不是同一家的模型；只用它一个，不另加评审） | PR |
| M12 | Store 一致性测试，同一套跑每种 Store | CI |
| M13 | 连跑 7 天、红队、升级演练 | Phase 3 |

- M10 的钱：私有仓库里 macOS 和 Windows 的 runner 按分钟计费、有倍率。每遍 CI（每个 PR、每次合进 main）三个系统都跑全套测试，没有省掉哪一路的开关（owner 定，O14，§15）。
- 断网（M8）单独一个作业，不并进 Linux 的 `test`：`unshare` 那套在托管机上没验证过，单独一个作业坏了不连累主测试；Phase 0 的 CI 证明它能用之后再考虑合并（§15）。
- 参考模型的完整穷举每晚跑一次（`nightly.yml` 的 `explore` 作业，不调模型、不要 key），每晚换种子，在 `model/` 里跑：`python3 -I -B explore.py --seed "$(date -u +%Y%m%d)000000" --json "$RUNNER_TEMP/explore_full.json"`。理由：`--seed` 是随机运行的起始种子，一次最多 1000000 次、种子连着取；日期后面补六个 0，相邻两晚的种子段不重叠。不换种子每晚跑的是同一批；花一个参数，把一项白跑的作业换成对冻结的内核设计的持续抽查。每晚大约 10 分钟 Linux（§15、§19 N122）。
- 如实说明：模型接入的 spec 在第一波没有逐条对着三家官方文档核过；`compat.prefix_mismatch`、一次最多 20 张图和像素检查、`Off` 档在 OpenAI 写法下发最低档、六个额度类错误码归 `Auth`、DeepSeek 的 `aborted` 归 `Overloaded`、共用的用量函数这一批，是事后逐条核对时才发现的（§19 N122）。

### 8.2 Phase 0：6 个串行的小 PR，不含业务逻辑，由强模型做（X1；第 6 个是发布和安装，R0-5；§16 的表和 X2 原文）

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
  - 签名和公证现在不做（要 owner 的开发者账号和钱）。用安装命令装的不会被系统拦，从浏览器下载再双击的会被拦；但没有签名，装的人也就没法核对包是不是我们发的。安装脚本核对的 `SHA256SUMS` 和包来自同一个发布页：只防下载坏了，防不了发布源被换（§9）。公开发行之前要补。
  - 版本号跟着 Phase 走：Phase 0 是 `0.0.x`，Phase 1 是 `0.1.x`，Phase 2 是 `0.2.x`，Phase 3 是 `0.3.x`。工作区的版本从 `0.1.0` 改成 `0.0.1`。
    - 版本号什么时候改：Cargo 里的版本只在为了发版的 PR 里改。现在是 `0.0.1`，G0 发的就是它；过 G1 的 PR 改成 `0.1.0`；过 G2 的 PR 改成 `0.2.0`；第 23 步（G3）过了改成 `1.0.0`。一个 phase 中途要发修补版，由发版的那个 PR（主干卡）加补丁号；Phase 3 中途要发含 Phase 3 功能的版本用 `0.3.x`，同样由发版的那个 PR 改。所以开发中的主干报的是上一次发布的版本号，`--version` 另带提交号可以区分。
    - 发布的 tag 必须正好是 `v` 加 Cargo 里的版本号（`release.yml` 第一步查）；过门时打的就是这个 tag（第 14 节）。每个 phase 的功能都经这同一条路发出去，不另搭一套（R0-5）。
  - 已知限制（各条的出处在括号里）：Windows 上没装 Git for Windows、也没在 `[env.local] shell` 里配别的 shell 的，开不了本地会话（STD2）；锁按进程算的文件系统（一些网络文件系统）上，“同一个会话不能被两个进程同时打开”只能尽力而为，`doctor` 报 `warn`（第 7 节）；bash 记住的当前目录在进程重启后回到根目录（D12）；Phase 1 不支持命令结束后留后台进程（D5）；包没有签名和公证（上面）；中文 Windows 上有些程序往管道里写 GBK，子进程输出会成乱码（STD2）；仍要 `\\?\` 前缀的路径不能当进程的工作目录（G7）；Windows 上刚建的文件断电时可能丢目录项（D2）；操作系统设置里配的代理（不是环境变量）不认（5.7）；命令行参数必须是合法 UTF-8，所以 Unix 上名字不是 UTF-8 的路径没法当参数传（第 7 节）；Windows 上会话的根目录和只读根必须在本机盘符下，网络共享、映射的网络盘、超长的根目录开不了本地会话（G7）；Windows 上把全局目录指到共享位置是用户自己的事（G16）；Windows 上 `doctor` 的 shell 检查超时只杀得掉外层的 `bin\bash.exe`，整组杀要等 Phase 1 的 `os_spawn.rs`（第 7 节）；批准和执行之间路上的目录被换成链接、落到根里的另一处，Phase 1–2 挡不住（R14）；`powershell -ExecutionPolicy Bypass -c "irm <地址>/install.ps1 | iex"` 这种一条命令的写法，安装失败时也返回 0（只打印那一行报错；在交互窗口里用 `exit` 会把用户的窗口关掉，所以不用），脚本里要看退出码，就先下载再用 `-File` 跑；很老的 Windows（TLS 1.2 没默认开）要先手动开，`install/README.md` 里写了。
  - 没核实的（进 `docs/00-assumptions.md`，Phase 0 的 CI 第一次跑就会见分晓）：aws-lc 在 musl 和 MSVC 上能不能编（编不过的退路见第 18 节）；Windows PowerShell 5.1 上的全部行为（Restricted 下那几个命令能不能用、参数透传、改名正在运行的 exe、PATH 的写入和广播；本机只有 macOS 上的 PowerShell 7）；Restricted 那一步在 `windows-2025` 上是否真的生效（被组策略盖掉时这一步会以 2 退出并写明原因）；`macos-15-intel` 能不能排上、aws-lc 在上面编多久；GNU tar 的属主参数；`gh release` 那几个子命令在 runner 上的行为；GitHub 对 `releases/latest` 的 HEAD 请求是否重定向到 `/tag/<tag>`；wget 和 BusyBox 那条路；`ubuntu-24.04-arm` 上的 rustup；`readelf` 对真的静态程序的检查；GitHub 三种 runner 的镜像都带 Python（D9）；Windows 上查静态链接用的 `dumpbin` 路径写法；GitHub runner 的标签和计费倍率（标签已对着 GitHub 现行文档核过，没在真的 CI 上跑过）；Windows 上读被锁范围时返回的错误码（预计 33）；`FlushFileBuffers` 对目录句柄管不管用（设计已经不依赖）；`canonicalize("NUL")` 的确切错误；arm64 的 Ubuntu runner 上 `musl-tools` 带不带 `aarch64-linux-musl-gcc`（已用 `CC_<目标>` 绕开）；`WindowsApps` 下有没有 `bash.exe` 的别名（已按有处理）；Git 安装器的“可选 Unix 工具”把哪个 `git.exe` 放在 PATH 前面（两种都覆盖了）；子进程在 Windows 上最少需要哪些环境变量没有微软的权威清单（G11 的清单取 Codex 的核心集合的超集）；`process-wrap` 在 Windows 上未公开的坑；假模型服务器自测里“相邻两块的到达间隔不小于延迟的一半”在忙的 CI 机器上会不会误报（误报就把延迟调大，STD7）。
  - 已经核实、不再列为没核实的：MCP 握手退回的规则和官方 2026-07-28 版的原文一致（D4）；`File::lock` 从 1.89 起稳定，Windows 上是强制锁、同一进程的第二个句柄也读不了被锁的范围（单独的锁文件是对的，D2）；`std::env::home_dir` 没有弃用，Windows 上读 `USERPROFILE`；`Command` 不认 `PATHEXT`，`.cmd`、`.bat` 由标准库经 `cmd.exe` 安全转义后运行；SQLite 在 Windows 上不同步目录；Git 的 `bin\bash.exe` 是对的入口（它设好 `MSYSTEM`、`HOME`、`PATH`，不带登录选项也找得到常用工具）；Claude Code 和 pi 在 Windows 上也是找 Git Bash；Windows 上 aws-lc 用 cc 构建，不需要 CMake；dist 生成的安装器下不了私有仓库的发布包。

冻结文件（§16 X2 原文）：
- X2 Phase 0 冻结公共入口文件：`Cargo.toml`、`Cargo.lock`、各包的 `lib.rs`、`mod.rs`、`register()`、`deps.allow`、CI 配置。之后的任务不许碰。P0-4 写的 Phase 1 资产文件、P0-5 的 `tests/common/mod.rs`、`tests/vectors_parse.rs` 和测试数据也冻结。冻结的清单写在 `docs/tasks/frozen.json`。例外只有两种：各 phase 的骨架卡（P2-0、P3-0，领域 G 的卡）按 X21 改这些文件，加这个 phase 的依赖（加并钉死）、模块声明、`register()` 条目、新包的 `Cargo.toml` 和工作区成员，Phase 3 的 4 个新包的 `Cargo.toml` 和根 `Cargo.toml` 的工作区成员归 P3-0（第 17 节），也可以改 `ci.yml`，只许加这个 phase 要的任务和参数（P3-0 要加 `--exclude`，R0-5）；P3-0 另改 Phase 1、2 的几处文件，清单以第 16 节 P3-0 一行为准（`Store::erase` 连同它的类型、`KeyRef::Vault` 连同匹配它的地方、`CompactCtx.labels`、命令行的三样默认清单挪进 agent-std），清单以外的不改；`trunk: true` 的卡（主干卡，强模型做，例如改冻结文件的修复卡；第 22b、22c 步开头建桩并接线的卡也是，P3-I）。任务卡的 `owns`、`tests` 记每个文件归哪个任务，`check_paths.py` 按它拒绝碰了别人文件的 PR。任务状态从 git 和 GitHub 推出来，不存在仓库文件里。
  - 冻结的测试文件只许断言每个 phase 都成立的事；会随 phase 变的断言放进归卡的文件（例如 `deploy_smoke.rs`，第 7 节）。
  - 冻结的文件里没有要补的函数体。入口文件（`lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、各包的 `Cargo.toml`）骨架阶段就是最终内容：只有模块声明、`pub use`、已经写完的分发或注册代码。所有冻结的文件（第 17 节标 `[P0-n]` 的）不许有 `todo!()`、`unimplemented!()`；有函数体要补的东西，放进恰好归一张卡的同目录具名文件（标 `[P0-n→k]`，例如 `effects/common.rs`），入口文件里是对它的真实调用。第 17 节里入口文件的标签一律是 `[P0-n]`，不写 `[P0-n→k]`。
  - 内核同理：纯类型文件冻结；`decide/` 下各规则的文件、`evolve.rs`、`view.rs`、`truncate.rs`、`wave.rs`、`status.rs` 是要补的文件。`codec.rs`（手写序列化，`codec_roundtrip` 在 Phase 0 要绿）和 `decide/mod.rs`（分派和规则 U）不是要补的文件，P0-2 写完整、冻结。`state.rs` 里的 `owed()`、`resting()` 在骨架里写成真的（和参考模型里的同名函数一致）。
  - 交付的骨架里就是真实现、冻结、不归卡的：`agent-runtime/src/handles.rs`、`agent-runtime/src/guard.rs`、`agent-runtime/src/os.rs`（X26）、`agent-runtime/src/effect_ctx.rs`（执行器的上下文，只有类型）、`agent-std/src/store/jsonl.rs`（存储的入口：字段、构造、七行转调）、`agent-runtime/src/testkit/` 全部（含 `ctx.rs`、`store_suite.rs`）、`agent-std/src/testkit/fake_server.rs`、`agent-cli/src/doctor.rs`（第 7 节）、`agent-cli/src/lib.rs`（模块声明和控制字符转义的 `one_line`）、MCP 的测试夹具 `agent-cli/tests/fixtures/mcp_echo.py`（D9），以及它们的自测 `agent-runtime/tests/testkit_selfcheck.rs`、`agent-runtime/tests/os_selfcheck.rs`、`agent-std/tests/fake_server_selfcheck.rs` 和验收测试 `agent-cli/tests/deploy_smoke.rs`。要守住的性质见 R19。P0-G03、P0-G04 的 `green_cmd` 各跑自己那份自测。如实说明（本机做过什么以第 8 节开头那一句为准）：自测里 `testkit_selfcheck`、`fake_server_selfcheck` 在本机运行过、全过；`os_selfcheck`、`deploy_smoke` 没有运行过，第一次运行在 Phase 0 的 CI 上，不过就在那个 PR 里修（那时文件还没冻结）。理由：骨架卡没有两段式提交，被依赖最多的代码不能在没有测试的情况下由 Phase 0 的 PR 当场补；`handles.rs` 要是归卡，运行时、std、cli 几乎每张卡的测试都得等它，这层依赖又全靠写卡的人记得写。
  - Phase 0 的 PR 不新写任何文件：每个 PR 的每个文件都已经在交付的目录里（配置和说明类文件 `ci.yml`、`deny.toml`、根目录的说明文件也是这一轮写好的；`clippy.toml` 没有要配的项，不建），用 `plan.py slice` 切出来提交（X21）。卡的 `notes` 只写两件事：这个 PR 让哪些 CI 检查第一次运行；红了在这个 PR 里修（骨架卡可以改冻结文件）。
  - CI 从 P0-5（卡 `P0-G05`）起查这一条：脚本放进 `check_rails.sh`，读 `docs/tasks/frozen.json`。
  - 仓库里的文件（代码注释、清单、README）只能引用本文件开头编号表里有的编号（R、RT、G、SEC、STD、D、K、T、U、VW、I、X、M、S、C、P2-、P3-、第 19 节不带连字符的 N 编号等）和本文件的节号。不在编号表里的别处编号（例如骨架注释里现在的 B1、B4、B7，和带连字符的 `N-数字`）一律换成本文件的节号或对应编号，查不到对应的就删掉那个引用；也不引用仓库外的工作目录。

### 8.3 Phase 1

| 步 | 做什么 | 查什么 |
|---|---|---|
| 1 | 内核主干：状态、`evolve`、视图、截断函数、K1 的小工具、公共函数（K3、K4）、分波（W）；再加 T1–T4（含 T2b），和 T12、T13（继续和预算，和 K3、K4 同一张卡）。主干先做，之后各规则并行（X6） | M3（T1–T4、T12、T13 的向量，含 T1 的 `request_id` 去重：见过的接受但不产生事件）；M4（golden 日志 v1）。M2 在第 2 步查（`sim.rs` 在第 2 步建） |
| 2 | 内核其余规则：T5、T6、T7、T9–T11、T14、T15 | M2（14 条不变量，I1–I14）；M3（含 T16 全表）；PRD 五例（X20） |
| 3 | 运行时：名字表、装配（会话的只读根原样放进每个扩展的 `AssembleCtx.ro_roots`，4.4）、内容入口（调内核的截断函数）、驱动循环（`driver.rs` + 四个执行器）、订阅 | agent-runtime 的 `tests/` 全绿；SAFE-03（钩子 3 在落盘前遮盖） |
| 4 | jsonl 存储（内容块按会话放，D1；锁和一次写入，D2） | M5、M12 |
| 5 | 真模型、本地环境、4 个工具接上接口；要搬 rust-pi 就在这一步，属可选（X19）。真机录制的 SSE 在这一步补进 `crates/agent-std/tests/data/sse/`（要花钱，owner 批准后）：是加文件，不替换手写的 `doc_` 样板 | 真模型做完一个小任务；密钥回显测试，两种协议各用自己的头（`authorization`、`x-api-key`）：假服务器把这个头原样回显，日志和 `--json` 输出里不出现密钥（G11） |
| 6 | 配置分层、7 张文件类表里 Phase 1 的 5 张、可信标记、权限扩展、`openagent list`；`ext/instructions.rs`、`ext/skills.rs` | 越权的写被拦住；不可信层的同名条目被忽略（G1）；每条权限规则一个测试向量（G7） |
| 7 | 本地 MCP（mcp 扩展，客户端自己写，D4）：`ext/mcp/` 四个文件、三张卡，`mod.rs` 冻结（在骨架里写完、只转调）；`frame.rs` 在前，`handshake.rs` 和 `tool.rs` 排在它后面、可以并行 | 接上一个现成的本地 MCP 服务（`mcp_echo.py` 夹具，三个系统都跑：测试按顺序试 `python3`、`python`，用第一个确实是 Python 3 的，都不行就失败、不跳过；D9） |
| 8 | 压缩器、第二种模型协议、中途换模型 | 会话中途换模型；压缩后原文还在日志里 |
| 9 | 命令行：交互、无人值守、退出码；7 条验收；断网；成绩表；打标签；`nightly.yml` | 7 条验收（M6）；断网（M8）；成绩表第一次跑（M7）；交互模式由命令行自己的测试守着（C5） |

- Phase 1 的关键路径只经过内核、运行时、命令行、端到端和门 G1 的卡，不经过叶子；实际是哪几张卡见 `docs/06-topology.md` 4.5 节（SP3）。
- 默认实现的叶子（模型接入、存储、Env、各工具、各扩展）和命令行的纯函数不依赖驱动和执行器，从第 1 波起就和内核主干同时开工，不在关键路径上（SP3）。
- 被 X17 要求恢复的 Phase 1 检查：`request_id` 去重（T1）、压缩后原文还在日志里（第 8 步）。
- 探路：Phase 1 过了之后做 P3-17（要花钱，先问 owner）。

### 8.4 Phase 2（任务卡文件级，标“暂定”，`P2-G01` 建文件之后才能精确到签名，SP4）

| 步 | 做什么 | 查什么 |
|---|---|---|
| P2-0 | 骨架 PR（强模型）：加并钉死 Phase 2 的依赖（grep-searcher、grep-regex、grep-matcher、ignore；globset 在 Phase 1 已有）；第 7 节标 `[P2-0→k]` 的全部桩文件（桩用 `todo!()`）、模块声明、`register()` 条目，运行时加 `close`；标 `[P2-0]` 的 Phase 2 资产（`prompts/coding.md`、`prompts/tools/{grep,find,ls,agent}.md`）；Phase 2 的测试资产 | M10；M9 的检查脚本跑通；这些文件都存在，且每个文件有且只有一张卡管（`plan.py check` 查，X18） |
| 10 | grep、find、ls，并行键（write、edit 的 `inspect` 改报 `Keyed{key=路径}`：工具只管把同一个字面路径既放进 `paths` 又放进 `key`；闸门把键换成规范路径再转小写，同一个文件写法不同也是同一个键，P2-4、R11 第 1 步） | 不同文件并发写、同一文件串行（`Keyed`） |
| 11 | 子 agent 和角色（P2-A）；子会话的只读根沿用父会话的那一份（`agents` 扩展装配时从 `AssembleCtx.ro_roots` 拿） | 子会话越权被拒（父会话的只读根里有 `<R>/.open-agent` 时，子会话写 `<R>/.open-agent/x` 得到 `ReadOnly`）；A8 |
| 12 | 命令模板（P2-B）、包（G9），`--agent`、`--request-id`、`--pack` | 重复提交只执行一次（`--request-id`） |
| 14 | `evals/coding` 和成绩表 | `evals/coding` 出成绩表 |

- 第 13 步是空号：历史稿里它是“发布包（P2-C）”，发布和安装已挪到 Phase 0（P0-6、R2-6），Phase 2 的版本经同一条路发出去；后面的步号不跟着改（§16）。
- 第 15 步是空号：历史稿里它是“做工厂操作界面，再做干跑那道题”（查：掉线演练、对 pi 的成绩表），属于工厂，已挪到工厂仓库；Phase 3 的步号不跟着改（§16）。
- 内核和运行时的接口只加可选的字段和枚举值，已有的不改：`SessionStarted.parent`、`SessionConfig.parent`、`HookCtx.parent`、`Layer::Pack`；运行时另加一个方法 `close`（R15，不算在七个调用里）。内核只多一个数据字段 `SessionStarted.parent`（`#[serde(default)]`，加可选字段版本号不用加一）（§12、S6）。
- 子会话的关闭：`agent` 工具保证这次调用不管怎么结束子会话都会被关掉（正常结束停稳后关；收到取消信号先发 `Cancel{Now}`、停稳再关；工具自己的 future 被丢掉时由丢弃时执行的守卫另起一个任务去 `close`）。不关的话，子会话的驱动循环会在后台接着跑、接着花钱（P2-A）。
- 子会话的只读根 = 父会话的只读根，原样：`agents` 扩展在 `assemble` 里把 `AssembleCtx.ro_roots` 记进这个父会话的状态（和它记“待续的子会话”放在一起）；`agent` 工具开子会话时的 `SessionConfig.ro_roots`、续子会话时的 `Overrides.ro_roots` 都用这一份，所以孙会话也一样。命令行不用另算、也不用传给扩展，`Agents::new` 不带 `ro_roots`。理由：只读根是这个会话的事，源头只有一个（开会话时给的那一份）；扩展在 `register()` 里构造时，命令行还没算出只读根（P2-A、§19 N122）。

### 8.5 Phase 3（不出任务卡，只给步骤级先后表，到 `P3-G01` 时再出卡，SP4）

- 先后表在仓库里是 `docs/tasks/phase3-steps.md`（第 16–23 步，哪些串行、哪些并行、哪些要 owner 先批钱），不是任务卡；下表和它是同一份内容（SP4、§17）。
- 现在定死的只有需求 R3-1–R3-12 和 Phase 1–2 要照着做的六条；§13 其余的实现细节到 P3-0 开工之前复审，在那之前不再加细节（§13 开头，N134）。

| 步 | 做什么 | 查什么 | 先后 |
|---|---|---|---|
| P3-0 | 骨架 PR（强模型）：加并钉死 Phase 3 的依赖（候选：SQLite 的绑定、ed25519 签名、zeroize、rmcp，版本到时候定，§18）；第 7 节标 `[P3-0]`、`[P3-0→k]` 的全部文件、4 个新包的 `Cargo.toml`、根 `Cargo.toml` 的工作区成员、模块声明、`register()` 条目、Phase 3 测试资产；按当时的情况确认 R0-5 的范围：四个 Phase 3 的包 `agent-host`、`agent-vault`、`agent-control`、`agent-personal` 只承诺 Linux，`ci.yml` 的 Windows 任务加 `--exclude` 跳过这四个包；用 `cargo tree` 核对 `agent-cli` 不依赖其中任何一个，并定最终清单。改 Phase 1、2 的文件只有这几处（X2 的例外）：`Store` 加带默认实现的 `erase`，连同 `EraseRequest`、`EraseReport`、`StoreError::Unsupported`；`KeyRef` 加 `Vault(String)`（配置写法 `key = { vault = "名字" }`；`EnvSecrets::get` 遇到它回 `Err(SecretError{message: "vault keys are only available in agentd"})`，P3-12）；`CompactCtx`（已经是 `#[non_exhaustive]`）加 `labels: BTreeMap<Seq, Labels>`，视图里每条的来源标签；命令行里“默认的工具清单、默认的扩展清单、角色换成名字”这三样从 `agent-cli/src/open.rs` 挪进 `agent-std/src/config/defaults.rs`（真实现，冻结），命令行改成调用，行为不变，命令行的快照测试守着，宿主用同一份；`ci.yml` 给 Windows 的任务加 `--exclude`。第 22b、22c 步的文件（`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs`，`agent-host/src/keys_attested.rs`，`provider/attested.rs`）不建桩，不写它们的模块声明、`register()` 条目和依赖（P3-I）。内核（事件 11 种、输入 11 种、effect 5 种）、`ConfigFile`、`McpServer`、七个调用、六个接口的其余方法都不改 | M10；M9 的检查脚本跑通；文件都存在，且每个文件有且只有一张卡管（`plan.py check` 查，X18） | 第一个 |
| 16 | 宿主骨架（平台相关的 `agent-host/src/os.rs`：socket 的权限和对端 uid、`RLIMIT_CORE`、`PR_SET_DUMPABLE`、钥匙文件的权限，X26）、数据库存储、运行日志（只在本机、只记结构）、`docs/host.md`（含用 `socat` 手动连本机 socket 的例子：第 16 步到 22a 之间手动试宿主靠它）；钥匙先读本地文件（`agent-host/src/keys.rs`），宿主建运行时用 `EnvSecrets`；宿主命令 `Deliver` | Phase 1 的 7 条验收经宿主接口再过一遍，只走本机 socket（`acceptance_via_host.rs`、`api_e2e.rs`）；`os_host.rs` | P3-0 之后（门 G2 之后） |
| 17 | 定时（含 `schedule` 工具）、后台子会话（P3-A；`agent` 工具加 `background` 参数，改 `tools/agent.rs`、`ext/agents.rs`（连同后台子会话的个数和花费）；命令行建运行时时把 `background` 键从 `agents` 表里去掉，改 `agent-cli/src/open.rs`；花费上限见 P3-3）、每日上限（扩展 `limits`，`agent-personal/src/ext/limits.rs`，`[ext.limits] daily_cost_micros`；和后台子会话同一步，开了后台子会话就有它管）、并发槽、看门、全部停下（P3-B）、开机恢复；长会话的内存：驱动只在内存里留最后一次压缩边界之后的事件（改 `agent-runtime/src/driver.rs`，接口不变，P3-1）；`agentd` 的系统服务单元 `infra/systemd/agentd.service` | 没人连接时定时任务照常跑完；全部停下后重启，没有东西自己跑起来；标记设上时正在执行的调用跑完，对那个会话发 `Cancel{Now}` 立刻停；标记在时 `agent` 调用被拒；有结果不明的不自动续；`always_on.rs`：连着压缩三次之后，驱动内存里最早的一条事件的 seq 等于最后一次 `Compacted.upto + 1`；从 seq 1 订阅仍然补得出全部事件；后台子会话：没配每日上限时带 `background = true` 的调用被拒，子会话里带 `background = true` 的调用被拒，没停稳的到了 `max_concurrency` 个再开被拒，停稳的实际花费挪进总数、新子会话的上限照公式算；三个会话同时花钱，合计不超上限 | 依赖第 16 步 |
| 18 | 脱敏、记忆、个人版压缩、助手自己写 skill（写进主助手会话根目录的项目层；助手不写角色，P3-2）；存储加擦除和收回（擦除前先关掉含这个标签的会话；连同被擦的消息留在挂起、批准事件里的拷贝，P3-9）；运行时填来源标签（`effects/model.rs`、`effects/prepare.rs`、`effects/exec.rs` 连同它们的测试；标签跟着内容进子会话、跟着结果回父会话，改 `agent` 工具，P3-9）；宿主命令 `Erase`。做完能在自己机器上当常驻助手用 | 压缩后必须保留的项都在；删掉一个来源后，它的内容和转述都不再出现在请求里；擦除之后重新打开的会话，订阅从 seq 1 补发的内容里没有被擦的原文；擦掉一条带调用的助手消息后，对应的 `Suspended{Approval}` 摘要是占位话、`Resumed` 里没有那几个调用的 `edited_args`；按标签擦时，收到过这份内容的子会话也在含这个标签的会话里 | 依赖第 16 步（和第 11 步） |
| 19 | 主助手、检查助手（一个只读角色 `agents/checker.md`，主助手用 `agent` 工具叫它复核，只给意见，P3-2）、personal 权限档（`default = "ask"`，只放行只读的工具） | 危险命令被权限档拦下，等人批准（设备通道第 22a 步才有，在那之前批准只从本机 socket 来）；写进项目层 `agents/` 的角色文件不会被加载 | 依赖第 17 步（和第 11 步） |
| 20 | 保险箱（平台相关的 `agent-vault/src/os.rs`：`mlock`）、远程 MCP（扩展 `remote_mcp`，`[ext.remote_mcp.servers.<名字>]`）；模型密钥经 `VaultSecrets`（`agent-host/src/secrets.rs`）交给 Provider，这一步的主干卡把宿主建运行时用的 `EnvSecrets` 换成它（P3-12）；宿主命令 `SecretPut`、`SecretRemove`、`SecretList` | 埋一个假秘密，日志、请求、通知里都搜不到；秘密填不进计划外的网站。泄露测试另加两处（P3-I）：`Progress`、崩溃转储里也搜不到；`os_vault.rs` | 依赖第 16 步 |
| 21 | 沙箱和浏览器：帮手进程 `agent-helper`（`agent-personal/src/bin/agent-helper.rs`，平台相关的在 `agent-personal/src/os.rs`），系统服务单元 `infra/systemd/agent-helper@.service` 以沙箱用户、浏览器用户各起一个实例（P3-13） | 沙箱里读不到保险箱和数据库；`os_sandbox.rs` | 依赖第 20 步 |
| 22a | 设备密钥、带签名的批准、通道、通知；远程命令行 `agent-cli/src/remote.rs`（一台设备，走设备通道；自己拼信封，里面的 `Command`、`Update` 用内核的收发类型，P3-1）；宿主命令 `Pair`、`AddDevice`、`RemoveDevice`、`DeviceList` | 另一台设备批准；设备通道上没签名或旧版本的批准被拒；配对中途换了证书，配对失败；配对的回答丢了，重发同一个 `Pair` 拿得到 `host_proof`；开机码错满 5 次作废；同一段 `AddDevice` 的 `payload` 5 分钟内再发一次被拒；`AddDevice` 加进来的新设备拿错的 `host_pin`，连不上；`agent-host/tests/remote_cli.rs` 用 `agent_cli` 的库函数连一个真的 `agentd`（agent-host 对 agent-cli 是开发依赖，反过来不许） | 依赖第 16 步 |
| 22b | 先由一张主干卡建桩并接线（`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs`，`agent-host/src/keys_attested.rs` 里的 `AttestedKeys`；P3-0 不建，P3-I），再做镜像、验明环境后拿钥匙、控制面 | 关机再开机接着跑；控制面日志里搜不到明文 | 依赖第 16 步（原来另依赖的第 13 步发布包，现在 Phase 0 起就有，P0-6）；要 owner 先批云上的钱 |
| 22c | 先由一张主干卡建 `agent-personal/src/provider/attested.rs` 的桩并接线（P3-0 不建，P3-I），再做加密环境里的模型 | 验不过就不发 | 依赖 22b；要 Q-G1-13 先定 |
| 23 | 连跑 7 天、红队、升级演练，冻结 v1.0 | 旧日志在新版本照常打开；过了才冻结 v1.0 | 依赖第 17–21 步和 22a；22b、22c 做了就和第 23 步一起验，没做不挡第 23 步 |

- P3-0 写骨架和卡时照 Phase 1 的办法分文件：命令的类型（`Command`、`Update`）一次写全、冻结；每条命令的处理函数放在做它的那一步的文件里；新东西尽量放新文件。确实要改别的步或 Phase 1、2 已经交付的文件（上面清单里的那几处、建运行时的那一处），由这一步的主干卡改，串行合并。`plan.py check` 的“每个文件有且只有一张卡管”照样查。
- 步骤之间的依赖（P3-H 和上表“先后”列）：全部在门 G2 和 P3-0 之后。第 16 步做完，第 17、18、20、22a 步（22b 批了钱之后也算）可以并行；第 19 步等第 17 步，第 21 步等第 20 步；第 23 步最后。跨 phase 的两条：第 18 步、第 19 步依赖第 11 步（22b 原来依赖的第 13 步发布包，现在 Phase 0 起就有，P0-6）。
- Phase 3 的配置（P3-1）：`config.toml` 的格式 Phase 3 一个键都不加，`openagent` 和 `agentd` 读同一份。宿主自己的设置放 `~/.open-agent/agentd.toml`（只有 `agentd` 读，严格）：`watchdog_minutes`（默认 30）、`max_running`（默认 4）；`agentd.toml` 不存在时两个键都取默认值。每日上限是扩展 `limits` 自己的配置：`[ext.limits] daily_cost_micros`；没写 = 不设每日上限（`limits` 扩展什么都不拦）。远程 MCP 是扩展 `remote_mcp`（`agent-personal/src/mcp/remote.rs`）：`[ext.remote_mcp.servers.<名字>]`，键 `url`、`secret`（保险箱里那条令牌的名字）；多一层 `servers`，是因为 `[ext.<扩展名>]` 这张表里的 `timeout_ms` 归运行时读（钩子超时，R7），服务名直接当键会和它撞。理由：命令行不依赖 Phase 3 的包，不该认识宿主的键；扩展的配置本来就走 `[ext.<名字>]`。
- 宿主命令表（P3-1）另有九条：`Deliver`（不指名会话的消息，按 P3-2 找会话再 `send`）、`Erase`（按标签擦，P3-9）、`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList`（设备，P3-14）、`SecretPut`、`SecretRemove`、`SecretList`（保险箱条目；只许设备通道和本机 socket，`value` 不进任何日志）。字段和 `ok` 的内容写在 spec `15-phase3.md`。各归哪一步：`Deliver` 第 16 步；`Erase` 第 18 步；`SecretPut`、`SecretRemove`、`SecretList` 第 20 步；`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList` 第 22a 步。

### 8.6 门 G0–G3（§14）

| 门 | 过门条件 |
|---|---|
| G0 | Phase 0 的 6 个 PR（P0-1 到 P0-6）都已合并；CI 全绿：三个系统（Linux、macOS、Windows）的全套测试是绿的（M10；Phase 0 没有红的测试）；部署冒烟是绿的（P0-6）；`release.yml` 手动触发跑通一次：五个包和 `SHA256SUMS` 都产出，Linux 的两个包是静态的，Windows 的包不依赖 `VCRUNTIME140.dll`，每个包在对应系统上用安装脚本装上后 `--version`、`doctor` 通过（R0-5）；内核带 `#![no_std]` 编过、`crates/agent-kernel/src/` 里没有 `extern crate std`；lint 栏杆和依赖白名单通过；断网 CI 跑通；`Send + 'static` 断言编过；Phase 1 的全部 `.rs` 源码（桩）和 Phase 1 的资产文件都存在，且有一张卡管（X18）；测试入口文件（`crates/*/tests/*.rs`）和 `evals/` 不在 G0 里，由各自的任务卡建，只要求有一张卡管；P0-5 的测试资产已进仓库；不依赖 rust-pi；发 `v0.0.1` |
| G1 | 7 条验收在 CI 里通过（三个系统，D11、M10）；14 条不变量（I1–I14）、PRD 五例、测试向量（含 T16 全表）、旧日志、真杀进程测试通过；断网测试通过；`tools/check_rails.sh --gate g1` 通过：`crates/` 下的 `.rs` 文件里没有 `todo!()`，搜不到 Phase 0 那句固定提示，也没有带“骨架”字样的 `allow(dead_code)`，根 `Cargo.toml` 里没有 `unused_dependencies = "allow"`（X15）；对 pi 的成绩表同模型不少于 20 个小任务、通过数不低于 pi 的 90%；需求的覆盖情况由终审对着卡上的 `reqs` 核对，不设机器检查（X5）；版本改成 `0.1.0`、打 `v0.1.0`，不冻结 |
| G2 | 新工具、子 agent、命令的测试通过；子会话越权被拒；父会话被杀后接上（A8）；三个系统的部署冒烟通过，版本经 P0-6 的同一条路发出去（P2-5）；`evals/coding` 出成绩表；版本改成 `0.2.0`、打 `v0.2.0`。工厂那边的冒烟、AC-1 到 AC-5、9 道工序在工厂仓库验 |
| G3 | 第 16–22a 步和第 23 步的检查都过（第 22b、22c 步做了才查）；第 23 步过了冻结 v1.0（版本改成 `1.0.0`、打 `v1.0.0`） |

- 过门时打的 tag 就是发布用的 tag：`v` 加工作区版本（G0 是 `v0.0.1`，G1 是 `v0.1.0`，G2 是 `v0.2.0`；Phase 3 期间是 `v0.3.x`；第 23 步过了打 `v1.0.0`）。`v0.1-kernel` 这种名字不再用：`release.yml` 由 `v*` 的 tag 触发，第一步就查 tag 等不等于 `v` 加 Cargo 里的版本（§14、§16 P0-6）。
- 门槛的两条搜索只搜源码：`crates/` 下的 `.rs` 文件里没有 `todo!()`、没有 Phase 0 那句固定提示；文档可以引用这两样（`11-cli.md` 要逐字写这句话）。G1、G2、G3 都这样（§14）。

PRD 五例（门 G1，X20）：

| 例 | 期望 | 对应 |
|---|---|---|
| PROOF-02 | 结果不明的不重发 | T14、I3 |
| AUTH-07 | 旧卡片不能批 | T6 `StaleApproval` |
| TASK-08 | 停下之后不自己跑 | T1、T12 |
| SAFE-03 | 秘密不进日志 | R8，运行时测试 |
| 9.4 | 嘴上说“可以”不算批准 | 等批准时 `Send` 只排队 |

- 内核能测的四例（PROOF-02、AUTH-07、TASK-08、9.4）的数据由参考模型生成，放在一个文件 `crates/agent-kernel/tests/data/vectors/prd.json`，外形和别的 decide 向量文件一样，`run_decide_vectors("prd.json")` 直接跑；每例至少一条，名字以例的编号开头。SAFE-03 是运行时的测试，不用内核数据（§14、§19 N100）。

### 8.7 验收 A1–A8（§14：真命令行 + 假模型服务，A1 另加真模型版）

| 编号 | 场景 | 测试文件 |
|---|---|---|
| A1 | 做完一个任务 | 见下面第 1 条 |
| A2 | 中途立刻停，再继续，接着做完 | 见下面第 1 条；进程内经命令行的库跑，三个系统都跑；只在 Unix 上另有一份真程序加真信号的 |
| A3 | 等批准时退出进程，再用参数批准，执行原批且只跑一次 | 见下面第 1 条 |
| A4 | 几个读并发，写同一个文件不乱 | 见下面第 1 条 |
| A5 | 一批跑到一半杀进程，恢复后记“结果不明”，不重跑 | 见下面第 1 条 |
| A6 | 现成的本地 MCP 服务能直接用；一个 Rust 写的测试扩展能拦调用、能注入、重开后状态还在 | 见下面第 1 条；第二部分进程内经命令行的库跑 |
| A7 | 同一个会话中途换模型，接着做完 | 见下面第 1 条 |
| A8（G2 加） | 父会话带着两个子会话在跑时被杀，`--resume` 之后接着做完（照脚本回答的假模型） | `a8_subagents_kill.rs` |

1. A1–A7 的测试文件名以 `16-ci-and-gates.md` 的验收一节为准（第 9 步的卡建）。验收测试都放在 `crates/agent-cli/tests/` 顶层，不进子目录、不加 `[[test]]`；跑法是 `cargo test -p agent-cli --test <文件名>`。
2. A2 的第一段和 A6 的第二部分在进程内走命令行的库（`lib.rs`），理由：Windows 上没法不写 `unsafe` 给子进程发 Ctrl-C；真信号的版本只在 Unix 上（第 7 节、§19 N122）。原来写在 `agent-cli/tests/acceptance/` 子目录里。

### 8.8 phase 之间的交接（§14、P3-H）

| 交什么 | 谁交 | 谁接 | 怎么保证不走样 |
|---|---|---|---|
| 事件日志格式 | 1 | 2、3、4 | golden 旧日志测试；版本号和版本闸（S6） |
| 命令和更新的 JSON | 1 | 工厂适配器、宿主接口、以后的各端 | 快照测试；`"v"` |
| 运行时库接口（7 个调用、6 个接口） | 1 | agent-host、agent-personal | 编译器 |
| Store 约定（`append` 的期望序号） | 1 定义 | 3 实现；3 另给 `Store` 加带默认实现的 `erase`（默认不支持），db 实现它 | 同一套 Store 一致性测试，jsonl 和 db 都跑 |
| 配置的层 | 1 | 包（2）、账户目录（3） | `openagent list` 的快照测试 |
| 7 条验收 | 1 | 3 的宿主照原样再过一遍 | 同一批脚本换入口 |
| 退出码、`--json` | 1 | 工厂 | 快照测试 |
| 角色和子 agent（`agent` 工具、`parent` 字段） | 2 | 3（主助手；检查助手是一个只读角色，主助手用 `agent` 工具叫它；第 17 步给 `agent` 工具加 `background`） | 门 G2 的子 agent 测试（含 A8）钉住 |

Phase 4 的多 harness 怎么接（§14 原文）：

Phase 4 要把 Claude Code、Codex 这类别的 harness 放进同一个工作台，有两条接法，Phase 0–3 都不用为它预留接口：
1. 当工具用：把它包成一个 `Tool`（或者经 MCP），在子进程里跑，输出走 `Progress`。会话还是 OpenAgent 的，批准、重放、擦除照常。
2. 当另一种会话来源：在宿主之上加一层适配，把它的事件流翻成同一套 `Command`、`Update` 的 JSON 交给前端。这种会话不经内核，没有重放和批准，前端要标明。

命令行退出码（第 7 节；交接给工厂的部分）：

| 码 | 含义 |
|---|---|
| 0 | 停稳在 Idle；`--version`、`--help` 正常结束；`doctor` 没有 `fail` |
| 1 | 用法或配置错（含命令行参数不是合法 UTF-8；子命令前面写了只对对话有意义的开关）；日志版本比程序新（`UnsupportedLogVersion`，S6）；`doctor` 有 `fail`；Phase 0 的包里还没做的命令 |
| 2 | 等批准 |
| 3 | 不再使用，也不挪作他用（原来是停放，N39） |
| 4 | 已暂停 |
| 5 | 预算用完 |
| 6 | 被中断或出错 |
| 7 | 会话被别的进程占着 |
| 8 | 会话已结束（`Ended`，C4） |

`openagent doctor [--json]`（第 7 节；Phase 0 就是真的，冻结）：

| 项 | 做什么 | 结果 |
|---|---|---|
| 总则 | 只查这台机器具不具备跑起来的条件，不联网、不花钱；退出码只回答“装得对不对”，不回答“配没配好” | 每样一行 `ok\|warn\|fail <名字>: <说明>`，说明文字里的控制字符转义；有 `fail` 退出码 1，否则 0；`--json` 输出 `{"v":1,"ok":<布尔>,"checks":[{"name","status","detail"}]}` |
| 顺序 | Phase 0 的四项 `version`、`home`、`sessions`、`shell` 永远排最前，后面各 phase 加的接在后面；`--json` 的 `checks` 同序 | — |
| `version` | 版本号、系统、CPU、提交 | — |
| `home`、`sessions` | 全局目录能不能写；会话目录能不能写和上锁。上锁的检查另开第二个句柄，要求它拿不到锁 | Unix 上目录已经存在、别的用户能进的报 `warn`（G16）；第二个句柄也拿到了锁报 `warn`（同一个进程里分不出“锁完全不起作用”和“锁按进程算”，一些网络文件系统是后一种）；锁文件打不开、第一把锁上不了才是 `fail` |
| `shell` | 配置了 `[env.local] shell` 就只查配置的那个（`doctor_config::configured_shell()`，Phase 0 是返回 `None` 的桩，Phase 1 的卡填；配置了却找不到报 `fail`，说明是 `os::CONFIGURED_SHELL_NOT_FOUND`），没配置按 STD2 的顺序找。找到了跑一次 `echo`，10 秒超时；读输出放在另一个线程、和等待共用这 10 秒；子进程的环境变量用 G11 的白名单 | 找不到报 `fail`，说明怎么装（STD2）。10 秒的理由：Windows 上 Git Bash 冷启动加杀毒扫描可能接近 5 秒 |
| Phase 1 加的（`doctor_config.rs`，骨架里是桩、返回空清单） | 配置、模型条目和密钥、MCP 服务；`tls`（建一次 HTTP 客户端）；打出 `Config.warnings` | 内置条目的密钥变量一个都没设也只报 `warn`，说明里列出可以设的变量名；`fail` 只留给装坏了的情况：全局目录或会话目录不能用、找不到 shell、配置文件读不了或不合法、`tls` 建不出客户端、配置了的 MCP 服务起不来 |

- 冻结的验收测试 `deploy_smoke.rs` 每个 phase 都要过，只断言不随 phase 变的事：退出码 0；前四行是这四项且都是 `ok`；后面的行没有 `fail`；JSON 里 `ok` 为真、`checks` 不少于四项、前四项是这四项且都是 `ok`、没有一项是 `fail`（第 7 节、X2）。理由：R0-5 的部署冒烟每个 phase 都在没有密钥的机器上跑，要求 `doctor` 退出码 0。另有一条守“没做的命令不 panic”：`openagent sessions` 的退出码是 0 或 1，stderr 里没有 `panicked`（Phase 0 是那句固定提示，Phase 1 起是真的列表）；它替掉了原来 `run.rs` 里的 `#[cfg(test)]`（§19 N122）。
- 已知限制：在锁按进程算的文件系统上，“同一个会话不能被两个进程同时打开”只能尽力而为；Windows 上 `shell` 检查超时只杀得掉外层的 `bin\bash.exe`，整组杀要等 Phase 1 的 `os_spawn.rs`（第 7 节、D5）。
- 信号（C1）：SIGINT = `Cancel{Now}`，再来一次直接退出；SIGTERM = `Cancel{Graceful}`，再来一次 = `Cancel{Now}`；停稳后按正常退出码退出。Windows 上 Ctrl-C 等同 SIGINT，Ctrl-Break、关窗口、注销、关机等同 SIGTERM，接法写在 `agent-cli/src/os_signals.rs`（X26）。
- `openagent --version` 输出一行 `openagent <版本号> (<系统> <CPU>[, <提交>])`：提交由发布作业经环境变量 `OPEN_AGENT_BUILD_COMMIT` 在编译时给，没有就不显示（第 7 节）。
- 命令行参数不是合法 UTF-8 时报用法错误（退出码 1），不 panic；已知限制：Unix 上名字不是 UTF-8 的路径没法当参数传（第 7 节）。

---

## 9 风险、退路、改主意的条件

### 9.1 未决项（§20）

- 还没定的（O1–O4、O6–O9、O16）不在本文件另列：每条是什么、现在按什么做、怎么核实，收在 `docs/00-assumptions.md`；其中要 owner 拍板的是第 10 节的三个问题，和 O16 里记忆相关度的算法（第 18 步开工前定，没定不挡）。
- 下表只列已定的，和定在基线哪里。

| 编号 | 内容 | 定在哪 |
|---|---|---|
| O5 | 本机不跑 cargo 的测试和构建；签名由 Phase 0 的 CI 验 | X8，规矩不变 |
| O10 | Phase 3 的 SQLite 库和签名库 | §18：依赖按 phase 钉，Phase 3 的依赖由 P3-0 加并钉死；候选是 SQLite 的绑定（P3-9）、ed25519 签名（P3-14、P3-C）、zeroize、rmcp，到时候定版本；P0-1 不钉 |
| O11 | P0-1 怎么保持 CI 绿 | §16 P0-1：四个包先各放一个占位（清单里声明了的两个自测文件也各放一个），P0-2 到 P0-4 再换成真内容；骨架卡不查文件归属。§16 表下的切法原则：spec 文件和它 include 的最后一个文件进同一个 PR（例如 include `model/kernel_model.py` 的 `02a-kernel-reference-model.md` 进 P0-5），所以 `spec_include.py --check` 从 P0-1 起就在 CI 里跑 |
| O12 | `agent` 工具的 `inspect` 报什么 effect | §12 P2-A：报最低一档 `ReadOnly`（它本身不碰外部；子会话里的每个调用各自过子会话的闸门）；自带的权限档对 `agent` 默认放行 |
| O13 | 泄露测试归哪一步 | §13 P3-12：第 20 步的检查 |
| O14 | Windows 支持到什么程度、发布包的冒烟查什么 | 已定，改过一次（§19 N119）：三个系统从 Phase 0 起正式支持，Windows x64 不再是预览（D11、R0-5）；发布和安装见 §16 P0-6（本文 8.2）。M10 的钱也定了：每遍 CI 三个系统都跑，不设省掉 macOS 的开关（owner 12-13 定，§15） |
| O15 | `docs/04-spec/_generated/` 里的 evolve 表由哪个脚本生成 | §17：转移表和 evolve 表都由 `model/` 里的脚本生成，命令写在 `model/README.md`；引用图由 `tools/usegraph.py` 生成（`_generated/usegraph.json`，按骨架生成，Phase 1 起不再更新） |

### 9.2 风险（基线里写明的）

| 风险 | 后果 | 现在怎么兜 | 出处 |
|---|---|---|---|
| 本机只跑过一部分测试 | 本机没跑过的，第一次结果要等 Phase 0 的 CI；本机做过什么、哪些没做，以 §15 那一句为准（第 8 节开头是它的原样拷贝） | 合并证据只认 CI；交付时就是真实现的自测第一次运行出问题，就在那个 PR 里修（那时文件还没冻结） | §15、§16 X2、§21 |
| DeepSeek 行为没核实 | 超长报错和预期不同 | `overflow_pattern` 兜；试跑时确认 | D6、O9 |
| pi 版本差：本机 0.85.1，最新 1.9.0 | 开关的行为对不上 | 每个开关对着本机 pi 文档核实并注明版本 | X12 |
| Bugbot 的检查默认不拦合并 | 评论被跳过 | 跑道脚本自己读 `cursor[bot]` 的行内评论再决定；机器人账号发的 `bugbot run` 不算数 | X13 |
| 子进程 `setsid` 逃出进程组 | 超时或取消时杀不到 | 写进安全边界，已知缺口 | D5 |
| 发布和安装只在真的 CI 上验得了 | `release.yml`、安装脚本、5 种 runner、PowerShell 5.1 和 Restricted 策略下的行为都没在真的 CI 上跑过（没核实的清单见 8.2） | P0-6 这张卡是 `strong`，允许它改这几个文件直到门 G0 过；没核实的进 `docs/00-assumptions.md`，Phase 0 的 CI 第一次跑就会见分晓 | §16 P0-6 |
| Windows 上的平台代码没在 Windows 上跑过 | 路径、锁、改名、找 shell 的行为和预期不同 | 平台专有的写法只在 `os.rs`、`os_*.rs`（X26），每个 PR 三个系统都跑全套测试（M10）；只在某个系统上失败时照失败日志改代码，不许用 `cfg` 把测试关掉 | X26、M10、SP6 |
| `Paused` 后模型还没回就 `Continue` | 多花一次模型调用 | 写明代价 | T9 |
| 放开 bash 后恶意仓库代码 | 改配置、写 jsonl、留后台进程 | 权限档不防；靠隔离（一个工人一个容器或系统账户） | G10、§14 |
| 擦除说过头 | 用户以为全删了 | 写明管不到厂商副本、磁盘残留、整盘回滚（连同回滚之后被重做的外部动作）、别的事件里出错的文字、闸门判不合法的调用的出错文字、诊断日志 | P3-9 |

### 9.3 没说清、没核实的地方

- 不在本文件另列。没核实的事实和还没定的事收在 `docs/00-assumptions.md`（§17）；要 owner 定的是第 10 节的三个问题，和 O16 里记忆相关度的算法（见 9.1）。

### 9.4 退路（CF9，§19）

| 条件 | 退路 |
|---|---|
| 内核约 3 周过不了验收 | 把 pi-durable 包在同样 7 个调用后面顶上 |
| Rust 编译错误卡住头两周 | 重新考虑语言 |
| 试跑或 Phase 1 里，同一类由 no_std 引起的编译错误，让便宜模型在 3 张以上的内核任务卡上各失败 2 次以上；由架构师或 owner 判，执行模型不许自己退 | 内核改成受限 std：去掉 `#![no_std]` 和 `extern crate alloc`，用 clippy 的 `disallowed-types`、`disallowed-methods` 禁掉文件、网络、进程、时间、环境变量、线程、标准输入输出、`HashMap`、`HashSet`；其余栏杆不动（§2、§19 N71；做法见 4.1 第 1e 行） |

### 9.5 改主意的条件（基线里写明的）

| 想改的 | 条件和做法 | 出处 |
|---|---|---|
| 内核加新的“停” | 新事件变体 + 版本号加一，旧日志照样能读 | 总原则 2、S6 |
| 内核加字段 | 只多带一个数据字段、内核不碰的：谁第一次产生谁加，`#[serde(default)]`，版本号不加一 | 总原则 3、S6 |
| 给已有枚举加变体 | 版本号加一；改 spec；往 `tests/data/golden/` 加一份旧日志 | 3.11、S6 |
| 自己架网关 | 先看 Bifrost，其次 LiteLLM；harness 不内置、不依赖任何网关，接入只写配置 | D8 |
| 跨条目自动切换模型 | 真要时：外面放网关，或者写一个“按顺序试几个条目”的 Provider 实现，在模型协议表里加一行，不动内核 | D8、§10 |
| 用 rmcp | Phase 3 接远程 MCP 和 OAuth 时 | D4 |
| 跨进程钩子 | 真有人要时（例如开源后别人不写 Rust 想加拦截规则）：`ext/hooks.rs`，照 C6 | §8、C6 |
| PowerShell 工具 | 现在不做（三个系统从 Phase 0 起正式支持，Windows 上的 `bash` 工具跑 Git 的 bash）；以后要加，是工具表里加一行，不动别的 | STD2、D11、R2-6 |
| 用 dist（cargo-dist） | 现在不用：仓库是私有的、放哪还没定，它的安装器下不了私有仓库的发布包；仓库公开以后再看 | §16 P0-6 |
| 签名和公证 | 现在不做（要 owner 的开发者账号和钱）；公开发行之前要补 | §16 P0-6 |
| 提一张新表 | 到了加表的门槛：第二个真实实现、并且要在配置里按名字选；加表要写 ADR（例如通知渠道、记忆后端、虚拟机厂商、观测输出）。“13 张表”是 Phase 0–2 的数，不是上限 | 总原则 4、5.2、CF8、§19 N74 |
| 保险箱拆成单独进程 | 外部审计要求时 | P3-F |
| 子会话等批准放开 | Phase 3 由宿主跨会话列出等批准的 | P2-A |
| 遥测输出 | 按 OpenTelemetry GenAI 的名字做一层映射，不直接当内部格式 | D13 |
| 改测试 | 交给强模型；便宜模型不许改测试 | X4、`SCHEMA.md` §4 |

---

## 10 给 owner 的三个问题（`docs/02-architecture.md` 最后一节原文）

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
