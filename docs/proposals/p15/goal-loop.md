# 自定义 Agent Loop 与独立的并发限制

[首页](goal.md) · [架构](goal-architecture.md) · [逐卡](goal-index.md) · [复核](goal-review.md)

**裁决建议**　保留一套会话内核、一套图规则、一个可信运行器。开发者今天能写自己的宿主驱动会话。按 1.5 原计划，可再把自己的一套做事循环登记为一个步骤的执行器，也可在图中组合多步的循环。没有证据表明在任意对话里改一项配置就能换掉内核，或不受信代码自行调用工具还能自动受宿主约束。标准宿主允许的组合、接入者另编程序能做的事、组件可信度须分开验收。

下文按 `c5a21d0` 静态审查。已有测试叫得出名字，仅证明有相应断言。所有 P15 用例均按计划解读，新增用例名为拟议，本轮不主张产品已过验收。

## 1. 找对控制点

| 层次及证据 | 真实边界、可插入或撤掉的动作 | 不能由此推得 |
|---|---|---|
| 已有会话 `crates/agent-kernel/src/decide/send.rs:7-30`、`crates/agent-kernel/src/decide/common.rs:7-69`、`crates/agent-kernel/src/decide/model.rs:13-90` | 请求号去重，忙时入队。模型消息落盘后为每个工具块生成调用号。可以选另一模型、另一工具集，发送补充材料，暂停后续做。 | 忙时插话不撤销已经发出的请求。`Limits.max_steps` 计 AssistantMessage，另有金额上限，均不能代替工具数量和并发限制。见 `crates/agent-kernel/src/event.rs:156-163`。 |
| 已有调用批 `crates/agent-runtime/src/effects/gate.rs:69-98`、`crates/agent-kernel/src/decide/gated.rs:10-120`、`crates/agent-kernel/src/wave.rs:6-28`、`crates/agent-kernel/src/decide/tool_done.rs:8-58` | 顺序检查所有待决调用。无效和拒绝有结果。若仍有 Ask，其余也等批准。允许项从头取最长无冲突前缀，同时开始这一批，跑完再过闸。Shared 可并行，Exclusive 独占，相同 Keyed 互斥。 | `写 A、写 A、写 B` 不得让 B 绕过第二个 A 拼进首批。当前 `crates/agent-std/src/tools/write.rs:38`、`crates/agent-std/src/tools/edit.rs:45` 仍是 Exclusive。`P15-T01` 的 read、write 和 edit 在 inspect 报原路径 Keyed，带 files 的多文件 edit 报 Exclusive。路径归一与小写处理已有 `crates/agent-runtime/src/effects/gate.rs:309–320`，见 `docs/tasks/p15-1-tools.json:20-35`。跨会话互斥还靠工作区、claims 和写者实际停稳。 |
| 已有中断和恢复 `crates/agent-kernel/src/decide/cancel.rs:7-65`、`crates/agent-kernel/src/decide/recover.rs:7-34`、`crates/agent-kernel/src/decide/resume.rs:8-53` | 优雅停在安全点，立即停跳过未启调用并发中止。恢复时在跑工具结论记 Unknown。Continue、预算续额和审批是不同入口。 | 正在等批准并无模型或工具可取消，直接发 Now 不能代替作废审批和取消任务。Unknown 不能当作没执行。 |
| 已有扩展 `crates/agent-runtime/src/traits.rs:794-819`、`crates/agent-runtime/src/driver.rs:436-494`、`crates/agent-runtime/src/driver.rs:553-578` | before_model 注入、before_tool 裁决、before_persist 处理待存内容、on_event 观察。先追加、折叠、发布，再按驱动顺序做后续工作。可替换或省去可选钩子。 | on_event 会被等待，不是可靠出站队列，不授予改图、重试或记账权。保留 `crates/agent-runtime/tests/driver.rs` 的 `publish_then_hook4_then_effects`、`hook4_blocks_and_hook_failed_once`、`tool_wave`、`cancel_with_returned_usage_counts_once`、`abort_tool_grace_unknown`。 |
| 拟议直接工具与嵌套调用 `docs/proposals/p15/design/runner.md:918-924`、`docs/proposals/p15/design/base.md:169-175` | `P15-R18` 用 direct 伪模型发一个工具调用，沿用闸门、批准、结果和恢复。内部 max_steps=20 给问答留空间。`P15-R44` 给脚本内部调用独立日志和批准，用 home、via 关联父链。`P15-T33` 的 gather 每批最多 16 个，`[tools] script_calls` 默认每段脚本 200 次，均不能替代根任务的累计额度，见 `docs/proposals/p15/design/tools.md:993-994`。 | 直接工具的驱动不付模型费。工具自己再问模型、另叫付费服务仍要结算。`uses` 仅供内部解析，不能把隐藏依赖当新增入口。 |
| 拟议对话与派工 `docs/proposals/p15/design/runner.md:429-432`、`docs/proposals/p15/design/runner.md:576-579`、`docs/proposals/p15/design/runner.md:1091` | 终端可直接驱动，网页和渠道的 chat 是常开任务，闲置可关会话。`agent` 在模型侧是工具，宿主调用 `agent::call` 得到有独立身份、账、取消、恢复的子任务。`task submit` 可另建任务。 | RT-F 已要求脚本不得借 task、openagent 或别名调度，见 `docs/proposals/p15/design/tools.md:990`。仅移除 agent 模型入口仍不能保证其他发起方都拒绝经通用命令、Workflow、消息唤醒或外部程序间接派活。需在建立、转交、唤醒及取工时按真实发起方核临时、指定岗位、自动选人的不同许可。禁临时且只许 writer 时，auto 无候选不得回落临时。 |
| 拟议运行器 `docs/proposals/p15/design/runner.md:695`、`docs/proposals/p15/design/runner.md:743-745`、`docs/proposals/p15/design/runner.md:781-787` | `P15-R11` 调度，`P15-R12` 准入提交后才派发，`P15-R13` 接事件并记账，`P15-R14` 接会话。可换执行器、工具和验收器。 | 执行器不能直接写状态表、自己重试这个步骤、决定下一个步骤，或把报告当支付回执。会话日志、任务事件及外部动作凭据各有依据。 |
| 拟议图 `docs/proposals/p15/design/flow.md:550`、`docs/proposals/p15/design/flow.md:567-581` | 工具回合、清单规划、验证返工、调研补证据、复核、等待、监控、重规划、人工参与九种可组合。单步内循环由执行器做，多步按图展开。长期监控可用触发器分次建任务。 | 一个步骤换执行器不会自动更换图规则。图内 until 有上限和无进展检查。没有证据表明第三方能替换整个状态机。 |

**逐轮控制**　`P15-R14` 以 `#start`、`#r<n>` 标记轮次，按日志位置与停稳事件续接，先 send 再 Resume。故障、批准、预算不足、临时失败、磁盘满各走专门分支，见 `docs/proposals/p15/design/runner.md:751-778`。`P15-R15` 的 `silent_finish_is_asked_once` 只补问一次，再空才 bad_output。保留待办和未验证改动合并提醒、交互对话不催办、必交结构缺失另算。`P15-L01` 比相同调用和结果，默认第三次后提醒，第二十次拒绝，跳过在等的工具。保留 `polling_with_new_output_runs_thirty_times`、`edit_and_test_thirty_rounds`，不能把重复刹车当总调用上限。静默 30 分钟先救一次、再卡交失败，挂等不计时，有命令期限按期限加 60 秒，见 `docs/proposals/p15/design/runner.md:947-949`。持续输出仅说明有动静，硬预算和 graph 的 stall 仍要单独核。同步脚本不得递归控制同一会话，见 `docs/proposals/p15/design/runner.md:358`。执行前重查不能再跑有副作用的脚本，保留 `P15-B26` 的 `recheck_does_not_run_scripts`。

## 2. 接一个“收集证据，够了就停”的执行器

**接入者怎么做**　仅需固定多轮时优先用 `loop { find, judge(on_fail=report) }`，让 `until` 看 `judge.pass`，明写最大轮数。若要自己控制检索、采样、早停、纠偏和单位成本，再选以下分支。三者可出现在同一张图。

1. 纯确定性计算可登记工具并用 tool 步骤。只读、可重试且能限制出站的扩展步骤可登记 `Extra::executor`，名字 `ext:score`，图中 ext 的 use 写 `score`。它不开会话，不占会话名额，不能把发信塞进这里。`P15-X27` 的 `ext:upper` 只覆盖这类入口。
2. 自编 Rust 宿主实现 `Executor::name/caps/start` 与 `Live::next/say/answer/stop/close`，登记名字 `evidence`，把 Extra 传给 RunnerParts 或 `main_with`。步骤指定 `who.executor = "evidence"`。`P15-R37` 合并内建和自带登记，重名拒启动。运行 `P15-D26` 的 `run_executor_suite`，再用 `P15-X29` 的真实仓外消费者测试。该通路需要编译自己的宿主。`P15-X45` 的 `sixty_line_cloud_executor_passes_the_same_suite` 已要求单次 POST、重接、取消、拒绝越权。见 `docs/proposals/p15/design/00-contract.md:509-520`、`docs/proposals/p15/design/00-contract.md:572-601`、`docs/proposals/p15/design/runner.md:69-75`。
3. 标准宿主用支持的进程协议和执行器声明。`P15-C11`、`P15-C28`、`P15-C12` 分别接 Claude Code、Codex、ACP。包可声明已支持协议。`P15-C40` 只给当次步骤开调用通道，受同一批准和账本约束，不开放全局控制。`docs/proposals/p15/design/connect.md:765-773`、`docs/proposals/p15/design/connect.md:826-832`、`docs/proposals/p15/design/connect.md:1743-1749` 区分能问宿主、能阻止本地命令、能报用量、能停、能续。自报能力不等于已证明。未知能力按不支持。

| 一次尝试的边界 | 已定义的介质 | 建议补明的断言 |
|---|---|---|
| 输入 | `docs/proposals/p15/design/runner.md:736-740` 的 Job 带 epoch、session、run、path、gen、attempt、round、plan、first、submit、root、prior。目标和材料来自 first。SessionPlan 的 cfg、over、why 等承接配置、权限档、可见名及 limits，见 `docs/proposals/p15/design/00-contract.md:799-804`。 | 输入不是授权凭证。实际能力按当前来源、真实主体、任务禁令、工具绑定、隔离和可用余额重验。向外部只投递必要且允许的材料。 |
| 输出 | LiveEvent 含 Progress、Spent、NeedsAnswer、Parked、Stopped。Report 只有 outcome、spent、upto。`docs/proposals/p15/design/00-contract.md:318-326` 的 Outcome 交结果、产物、阻塞、失败、未知动作或取消。 | 不能把自述“已发出”当宿主回执。动作台账、已查外部回执、接手单独立关联。用量未知不能补零，重复 Stopped 不能再结一次。 |
| 续接与替换 | 同 session 重入，原轮次开场白不重复。`P15-C48` 接手单，`P15-C49` 原会话、换人、从头三种处理。`docs/proposals/p15/13-features.md:800-814` 示范 `openagent task retry <编号> --executor openagent`。 | 同一实现只在版本仍可用、权限仍有效、未决动作已按规则核清时续接。换实现走显式重试，保留可交接材料、费用和外部凭据，重新验权，不沿用旧进程句柄及特定实现的批准。换模型是 R-65 的安全点操作，不能等同于热换执行器。 |

**建议修订原条文**　`docs/proposals/p15/design/runner.md:695` 的 R-49 已有停用预查。保留 `P15-R12` 的 `switched_off_executor_keeps_the_step_queued`。明确写入 R-49、R-53、R-87 与 `P15-R12`、`P15-R13`、`P15-R14` 的 contract 及 how，作为待审补强。

> 显式点名、默认选中、ext 及恢复均先解析实际执行器并记录来源、稳定身份、实现版本或摘要及当次限制。预查后若映射或停用代次变化，撤销本次准入并重算。派发前与恢复前再验，缺失、停用、失配时阻止新调用并说明原因，不自动换成同名实现。已发出的动作继续查证和结算。尚在执行者发停令并核实停稳。能力不足以满足任务硬约束时拒交。用户改选后按新尝试处理。已完成的报告和产物仍可读取。

重查不能消除提交到外部生效之间的故障窗口。先落动作意图与稳定键，再发送并查证，不能证明时按 L-68、R-62、R-87 处理，阻断相关动作或等待核清。`docs/proposals/p15/design/runner.md:758` 的本地命令提示只能提醒，不能保证安全重放。原任务读不到旧身份时，能从锁定配置和来源唯一还原才接，不能还原则停并请确认。严格要求旧工作只能沿原版本继续属于**改约**，应由 owner 决定，并与 `Apps::reopen` 的旧配置缺失回退分开处理。

**签名结论**　`P15-G04` 前确认绑定和限制能从 `attempts.plan` 及宿主可信状态还原，`Executor/Live` 的现有方法足够承载单次尝试。不能靠 `ExecCaps.our_tools=true` 让任意 Rust 代码自动得到一个安全调用代理，Job 没有该句柄。同进程任意代码属于可信宿主。最小做法为需要不受信执行的扩展复用受限进程和 `P15-C40`，无法约束时拒派。若要求第三方 Rust 执行器独立取得宿主代理，先用仓外例证明现有构造器注入不能满足，再单审只读能力句柄和调用代理的公开契约、调用键、防伪、取消及回收。切勿把原始 Core、数据库写权限或永久密钥当短路。若要替换任意聊天的内核或图裁决器，须另审，当前不改 `crates/agent-kernel`。

## 3. 计数口径，逐项独立

依据 `docs/proposals/p15/design/00-contract.md:855-859`、`docs/proposals/p15/design/runner.md:512`、`docs/proposals/p15/design/runner.md:662-683`、`docs/proposals/p15/design/team.md:175-196`、`docs/proposals/p15/design/flow.md:458-460`、`docs/proposals/p15/design/flow.md:611`。**拟议**列的独立数字上限须另行裁决，不能当现有配置键。未开新策略时保留现有值和行为。

| 计数 | 原口径 | 满额、释放和恢复，含建议 |
|---|---|---|
| 选了几种工具 | `P15-B11`、`P15-B12`、`P15-B30` 负责选择、装配和展示。选一种 read 可请求十次。 | 严格集合为拟议。分别列真实可调用集合、仅内部依赖、当轮呈现，空集时三方装配不能自动扩大。由当前策略重算，无槽可还。 |
| 累计调用数 | 现有会话步数、重复刹车、按日模型次数、预算和图 starts 各管不同事，没有统一累计工具硬上限的证据。 | **拟议** 每个用户指定的任务树或独立会话计实际准入的逻辑工具调用。以任务/会话、调用号和嵌套路径去重。发现器转发与真实目标合计一次，脚本外壳一次、内部真正调用各一次。准入前拒绝不计，准入后失败或未知不退，同键恢复不重复扣，额度用尽拒绝新调用。未开启保持本地只读不写 runner.db。 |
| 模型单轮多请求 | 一条 AssistantMessage 可含多 ToolCall。模型能生成几条与实际同时跑几条无固定换算。 | **拟议** 对整条模型消息的原始调用块计数，超限整批给逐项拒绝结果并保留计费，零次执行。回看原消息，重过闸不能用剩余队列冒充新轮。下一条消息重算，已落盘同一条恢复不重给额度。direct 伪模型和脚本内部请求不能逃掉累计额度。 |
| 单会话工具执行并发 | 内核按波次，无通用 N 的配置证据。 | **拟议** 先只开放串行或原有冲突规则。串行由可信运行时在过闸后收紧成 Exclusive，留存原资源键与本来裁决。完成才开下一批，崩溃时核清 Unknown。若另要任意 N，需区分“已写 ToolStarted”与“实际进入工具体”，单在 run 前放信号量不能承诺日志还没开始。 |
| 是否允许派生 | `P15-A04` 校验委派、深度、子数、总停，岗位与临时助手不同。 | **拟议** 独立约束主动派生及允许的去向，禁止时拒绝建子。转交、消息唤醒、恢复、流程、外部接管都不得变相新建。不能阻止已获准任务的回执和取消。 |
| 累计创建数 | A-13 只限未完成，图 max_starts 限步骤开始。可串行叫满二十个后再叫第二十一。 | **拟议** 每个发起根的派生总数在创建事务计新子任务号，追问同号、相同请求重投不增。终态、换会话、重启不退，授权 keep 不抹历史。另起新号须重新计，包括代为派生的子链。 |
| 未完成的子 Agent | `[run] children = 20`，每个调用会话同时未完，含排队。A-72 的内部 check 除外。 | 第 21 个阻止建子，已有任务进入终态还位。`P15-A04` 补明确同号追问使已停任务再次占位，原子核余额和未完数。保留已在运行的合法追问。keep 真脱离后不再挂父等待，归属变化时用同一事务重算。 |
| 实际并发 Agent | `sessions = 8` 限普通运行尝试，`heavy = 4` 管重环境，另受账号与资源限制。priority=0 可有额外一席，sessions=1 或低内存无额外席。chat 与 ext 不占 sessions。 | 超额按原因排队。挂等还逻辑位，回来可暂超额，超额期间不启新工作。heavy 真停才还，回来重争。重启先恢复占用和写者隔离。这不是全系统同时有几个 Agent 在工作的硬上限，若需硬上限，须另审包含 chat、外接执行器、跨进程占用和归队规则的同一仲裁者。 |
| 委派深度 | `depth = 3`，沿 parent_run 计，第 4 层 over_limit，内部 check 例外。 | 深度按祖先链核，不消耗并发令牌，恢复回读原链。业务消息往返另受 A-63 的 8 跳、无人参与 40 条限制。不可把二者互相替代。 |
| 任务并发 | `active = 10000` 限未完成任务数，含等待，内部 check 不算。另有 R-146 最多四个同时想做法，不占 sessions。 | 未完数超限拒绝创建，完成才释放，重启按库重建。若需“同时有几棵任务树在运行”的硬上限，须另审。建议按有实际运行者的根计，同根父子共享，整树全等待让位，恢复重新争位。 |
| 工作流步骤并发 | `parallel = 4` 每任务，map 另有 `at_once` 限处在 running、checking、stopping 的项数。 | 缩小时在跑的先做完。Parked 让出任务并行位但步骤仍 running，不能凭此释放 map 项或文件。重启由事件恢复项状态，由 runner 重建名额。`max_starts` 与 `max_nodes` 默认各 20000，超限暂停，非吞掉未做工作。 |

**最小落点**　不要先给 Kernel 加一批配置。若批准独立上限，`P15-G02` 前定运行时私有策略载体与缺省语义，`P15-G04` 前定可信归属键、持久计数与原子准入。可从不可重复的已提交事实派生就不再造第二套真相。若要求本地与跨进程共享累计硬额，单凭 `on_event` 或事后读日志不能防止两个进程一起拿到最后一席。要在实际派发前持久保留，用原键对账，待确认也占额。它会改变 `P15-R16` 的 `read_only_calls_never_write_db` 与 `P15-R44` 的 `reading_script_writes_no_rows` 所在路径。原断言在默认策略下保留，明确优先选择只在启用严格策略且有可信协调者时提供跨会话硬额，缺协调者拒绝开启。未批准则保持原状。用累计工具数做无限循环防护还须并用模型步数，拒绝的调用本身不消耗前者。

**等待、取消、恢复**　工具串行只管父会话自身。要让两个助手同时工作，父可分两轮各发一个 `wait=false`，每个助手自己的工具仍串行。也可在一次调用批中并行派活，但不是前提。`-p` 的 agent 强制等待，`task submit` 对一次性模式另有限制。父同步等子时让出 session、parallel、账号位。重环境或写者真实占用须按 RT-B 分辨，只有本链正等该委派的祖先可按 R-49 例外，兄弟或其他任务互斥依旧。若多个等待共享同一父尝试，不能重复借出同一席，也不能让还在执行其他实质工作的父伪装成全挂等。

- 给父发新话仅打断等待，交互对话 Ctrl-C 取消在等的孩子，最多等 10 秒，异步孩子不受牵连。仅关闭终端不取消。看运行任务时的 Ctrl-C 通常只是停止观看，`--here` 为停机，见 `docs/proposals/p15/design/runner.md:1219`。
- 工人叫停或换做法先释放等待。父尝试作废、父任务结束或删除会话时按 A-37 取消未保留的孩子。已获准转交和切分预算的 keep 例外。只关闭会话不同于删除。必须另核实际停稳和结算。
- 子完成写 `result:<子任务>:<结束事件序号>`，接收方在工具首行、`msg:<编号>` 或开场材料中见过就只补 Ack。在等且调用未落结果时 Later，Unknown 或提前返回则走信箱。父导致的取消与内部 check 免投递，不免结算。见 `docs/proposals/p15/design/team.md:187-196`、`docs/proposals/p15/design/team.md:209-246`、`docs/proposals/p15/design/team.md:300-302`。此处“一次”指同一结束事件在接收日志只呈现一次，不含第三方外部动作保证。

## 4. 拟改字段与复验入口

以下用例的三栏依次为 Given、When、Then。新场景不改原输入、期望或评分。行为卡作者用真所属模块加假模型、假时钟和故障开关，仓外消费者与独立外环作者用公开入口和真实模块接缝。凡表内有外部动作，计收件端实际请求与生效数，不能仅查打印。沿各卡原 tests、red_cmd、green_cmd、平台及挑战，执行前将新增名字登记到相应 steps 和测试组，独立审查者定向移除最后一次重查、同键去重或让位逻辑，须只因预期断言失败。新增严格功能未获批准时不发行为卡，不将其计入原合同失败。

| 拟议落点及用例 | 准备 | 动作 | 观察与失败判据 |
|---|---|---|---|
| `P15-R12` admit 与 crash_drive，`executor_off_between_plan_and_start` | 明选 A，独立步骤 B，预查 A 通过 | plan 后停用 A，提交前后分别断，重开 | 提交前切换无 started、hold、claim。已提交尚未派发则先对账并阻止 A 首次外呼，不伪造未提交。两组 A 新调用 0，B 成功，恢复 A 后重新核权。 |
| `P15-R13` worker、`P15-R14` exec_session，`stop_during_reopen_keeps_receipt` | 旧 A 已有花费与一条未决最终动作 | 恢复时停用 A，重送旧报告，再批准换 B | A 不再获新调用，同笔费用一行，未决动作未查清前 B 不重发。回执证明已成时动作累计一次，B 仍可做无关本地分析。 |
| `P15-R11` drive，`env_park_releases_only_closed_resources` | 现有 `parked_step_keeps_heavy_and_files` 只列五种，R-130 另有 Env | 容器引擎不可用，确认关闭，推进假钟 60 秒，恢复后重争 | 逻辑名额归还，确认关闭后才还 heavy，同文件对手仍被 claims 挡住。恢复时不能透支 heavy。 |
| `P15-A06` tool_agent，`one_call_per_turn_can_leave_two_children_running` | 父为持续 chat 或另占一席，每轮仅一个请求，给两个子留两席。两个子各先 read 再处理，假模型以屏障停住 | 两轮各派一名后台助手，再换一次性模式跑对照 | 两个不同子号都先抵达屏障，每子工具体峰值 1。一次性对照返回成品，未完成数 0。保留同批 `three_parallel_researchers_ask_nothing`。 |
| `P15-A06` tool_agent、`P15-A05` 子结束，`parent_wait_borrowed_once` | sessions=1、父是任务会话、两个 wait，另有异步子 | 在 29999、30000、60000 毫秒观察。新消息、交互取消、关闭终端、删除会话分组，落结果后 Ack 前断电 | 普通位只借一次，子可先后开工。每个等待 0、1、2 条，两个同时持续等待合计 0、2、4。新话不杀子，Ctrl-C 各取消正在同步等的子，关闭不杀，删除按 keep 分组。每个应送终态只出现一次，无订阅或计时器泄漏。保留 `docs/tasks/p15-2b-team.json:550` 的 heavy 与写者反例。 |
| `P15-A04` agent_call、crash_call，`two_requests_share_last_child_slot` | children=1，已停子可追问 | 新建与追问旧号竞争，提交两侧断电，同键重投 | 仅一个进入未完，另一条可解释拒绝。追问在跑同号不多占，落过的预算和任务号均不重复。 |
| `P15-R18` exec_direct、`P15-C40` exec_side、`P15-C49` exec_carry，`same_ban_after_executor_switch` | 工具步骤及外接步骤，禁止发布，保留只读 | 重开后用同名工具、侧通道、本机命令分别请求发布。另跑只读和命令守卫不能证明生效的断网组 | 发布实际次数 0，合法读 1。断网不能免本地命令检查。沿用 `outside_calls_take_the_same_gate_and_ledger` 与 `another_executor_gets_the_sheet_and_the_files`。 |
| 仓外 `P15-X29` 与 `P15-X45`，`custom_loop_hands_back_once` | 自写执行器接受材料、停限、撤权，可故意双报 Stopped | 检索两轮早停，分别正常、断线重接、取消、恶意双报 | 两轮在一次尝试内，正确产物仅交一次，同号恢复只一次创建，取消不留进程，双报须被契约套件判错，不能发起下一步骤。 |
| 另审严格上限，`per_turn_serial_and_total_are_independent` | 串行、累计 3，单轮最多 2 | read → edit → write，再请求第 4 次。另跑一条消息 3 个 read 与允许十次 read 的宽松对照 | 顺序组依次完成后第 4 次拒绝。超单轮组执行 0，3 条拒绝。宽松组用十个不同规范键，十个工具体都入屏障，释放前零完成，释放后十个完成。核实重启不刷新累计，重过闸不重复扣。 |
| 原合同接缝，`P15-A06`、`P15-T01` 分组 `research_write_review_in_order` | 三助手互有成果依赖，另组同一人并发三读和两次同路径写 | 依次等待研究、写作、审核，另组让第二个写提前竞争 | 前组后一助手只拿授权前序产物，实际活动峰值 1。后组三读用不同规范键与屏障证真并行，第二写在第一写结果后开始。保留 `crates/agent-cli/tests/a4_parallel_reads_one_file.rs:319-415` 的日志断言。 |

**依赖和文件**　`P15-R11` 的 `drive/pass.rs`、`drive/slots.rs` 可用假准入先测，`P15-R12` 在 `drive/admit.rs` 测真实准入。`P15-R13` 的 `drive/worker.rs`、`drive/sync.rs` 和 `P15-R14` 的 `exec/session.rs` 只用已给可信判定，不倒等后来者。`P15-A06` 在 `tools/agent.rs` 用假 Host，真正接线的跨会话对照放到已等它的 `P15-B32`。原图 `P15-X28` 未等 `P15-B32`，不把真实终端 Host 行为夹进那张演练。`P15-X45` 是先写外环，按其登记 by 到期，不能把被验实现变成外环写测前置。原图 `P15-X29` 未传递依赖 `P15-C49`，真实接手留在后者的 exec_carry 测试并由已登记外环按期接缝验证。原卡路径以 `docs/tasks/p15-1-runner.json`、`docs/tasks/p15-2b-team.json`、`docs/tasks/p15-3-connect.json` 的 owns、edits、tests 为限。启用新硬额度涉及数据库或公开约定时须另申文件和测试归属，不把共享文件写入藏到原卡。

**应请 owner 核清的原文差异**　`docs/proposals/p15/02a-items.md:1981-1998` 把厂商原生执行器列在 LOOP-02 并允许扩展条件和终止策略。`docs/proposals/p15/13-features.md:766-782` 数五种，`docs/proposals/p15/design/runner.md:791-804` 把外接与厂商原生列同一行，自动选做法到 2B，真实外接到批 3。`docs/proposals/p15/14-traceability.md:170-179` 的映射不足以证明有另一个厂商原生动作执行验收。请明确是同一门内已支持的实例，还是另有必须交付的协议。前者在 `P15-D26`、`P15-C11`、`P15-X29` 指出具体实例并补一项原生调用越权拒绝。后者先补原需求的实现归属、批次和外环，不能用模型 Provider 接通代替。LOOP-03 可用有界图、ext 或 tool 产出新条件、Verifier 给结论，仍由宿主判断 until 与上限。如要求插入新语法和终止裁决器，现有 Extra 未列这一注册口，应在 `P15-G03` 前另裁决。`02a-items.md` 的 LOOP-04 断网例外按 EX01 逐效果解释，保留合法的受限只读和受控副本。新证据若能给出明确卡、公开接口和实际否决用例，则相应项可降为补追溯。
