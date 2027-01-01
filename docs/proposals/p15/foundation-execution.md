# 工作流、岗位、调度和恢复的审查

[返回决策页](foundation.md)

审查基准为 `c5a21d01dadbbbf005653d72302b5950b5a88784`。现有工作区仍列出四个产品包，见 `Cargo.toml:1–6`。下文用例名指向权威任务卡中的验收要求。没有用此次静态评审替代 CI，也没有运行批零验收。改约部分均须另审，不能作为冻结计划已经欠交的行为。冻结程序见 `docs/03-adr/0025-p15-process.md:40`、`docs/proposals/p15/06-workflow.md:32`。

## 最少需要分开的对象

一段对话可以先直接作答，再读材料，遇到缺口时叫两位临时助手，最后把需等待批准的工作交成一个任务。以后想重用这套办法时再保存为流程。五种用法都成立，顺序可以变化。运行事实按调用、子任务、尝试与回执统计，不能从用户点了哪个按钮推断实际人数。见 `docs/proposals/p15/01-architecture.md:594–603`、`docs/proposals/p15/01-architecture.md:611–621`。

| 用户关心什么 | 设计中的对象 | 最小反例 |
|---|---|---|
| 谁在做 | 角色是模板，岗位有长期身份和版本，临时助手有独立子任务 | 五十个闲置岗位不应有模型调用。一个岗位可以先后接许多任务 |
| 做哪几步 | 图定义节点、依赖和条件，每次运行有自己的修订及事件 | 单人可以跑审批图。确定性工具图可以零模型 |
| 何时继续 | 规则决定何时开工，等待记录决定已有任务何时恢复 | 一次性任务可跨日收回信，无需发布或定时 |
| 以后是否重用 | 草稿、已发布版本、触发规则分开 | 发布后可以只手工用。已发布流程仍可从上游输出生成子图 |
| 怎样运行 | 会话引擎管模型和工具，任务驱动器对照图推进，后台负责唤醒和收尾，图内 loop 有退出条件与轮数 | 改 loop 上限不会改模型请求协议，换步骤执行器也不会换掉调度器 |

依据见 `docs/proposals/p15/adr/0026-kernel-untouched.md:21–35`、`docs/proposals/p15/design/00-contract.md:176–187`、`docs/proposals/p15/design/00-contract.md:242–253`、`docs/proposals/p15/design/team.md:32–36`、`docs/proposals/p15/design/auto.md:7`。

## 原合同内先纠正两处文字

1. **派活与通信。** A19 的 what 和 A-65 说发信调用 `allowed`。实际分工是 `across` 核跨项目，`allowed` 先调用它再核派活关系和循环。把 A19 的 what 与 A-65 中这处函数名统一改为 `across`，保留接收人改变后重查，以及需核 A-31 的情形。A13 与 A19 可用同一组人对照。x 只能派 y，给 z 派活应拒绝。同项目 x 与 z 的双向私信仍应收到。改投到未允许项目时零业务信、零唤醒。原测试不改。见 `docs/proposals/p15/design/team.md:473`、`docs/proposals/p15/design/team.md:551`、`docs/tasks/p15-2b-team.json:860`、`docs/tasks/p15-2b-team.json:884–916`、`docs/tasks/p15-2b-team.json:1647–1650`、`docs/tasks/p15-2b-team.json:1691`。
2. **八跳待办。** A08 的 notes 写答复归 A10，A08 的 what 和 A10 均指向 A20。只改 notes 里的归属。A08 第八跳留信、停唤醒、建一条待办。A20 处理继续或结束，沿用 `hops_answer_lets_them_go_on_or_closes_the_thread`。证据见 `docs/tasks/p15-2b-team.json:723`、`docs/tasks/p15-2b-team.json:830`、`docs/tasks/p15-2b-team.json:1080`、`docs/tasks/p15-2b-team.json:1108`、`docs/tasks/p15-2b-team.json:1176`。

两项都是批 2B 的文字冲突。它们本身不要求提前做团队系统，也不能作为改变同项目消息默认行为的依据。

## 批 1 前只需决定哪些行为要成为硬约束

若只需要用户主动选择一次工作方式，现有角色、工具、显式图、流程版本与具名执行器已经有路可走。若向企业承诺“所有入口都禁止”，最晚要在下列骨架合并前决定约束落点。G02 和 G03 各自只依赖 G01，G04 等两者。四张骨架全合后才发批 1 普通卡。见 `docs/tasks/p15-1-skeleton.json:16`、`docs/tasks/p15-1-skeleton.json:123`、`docs/tasks/p15-1-skeleton.json:237`、`docs/tasks/p15-1-skeleton.json:305`。

| 最晚决定时点 | 原有接口及最小选择 | 不定的代价 |
|---|---|---|
| G02 之前 | 区分默认值、用户本次选择和部署不可放宽的上限。用可信宿主与已有会话范围传递。明确工具调用、委派、业务通信、自动触发是否分别允许。管理者的查询与停用仍独立 | 仅删模型工具描述，通用命令、已有服务和旧批准仍可能有入口 |
| G03 之前 | 仅固定版本无需新状态。若要锁图，定义允许的结构、是否能补丁改图、是否接受结果生成图。纯图规则需要的部分随创建事件可重放，不依赖当前机器配置。保留已有图操作和计数 | 事后再补要重看事件兼容、旧向量、待重规划和已经展开的子图 |
| G04 之前 | `What` 仍收目标、流程或图。请求只能表达要求，可信 `Origin` 和宿主合出上限，与 `created.meta` 同提交，可投影到 `runs.more`。明确审批能放开什么，关闭后如何继续对账。保留 v1 已有等待和消息表，后续表按原批次引入 | 从当前配置重算会使旧任务意外解锁，或让本来能恢复的任务永久失去依据 |

这些是新增严格模式的设计建议。旧合同中的授权、停用、权限档和密钥仍按最新值核验，不能把授权结果永久写进图。见 `docs/proposals/p15/design/00-contract.md:796–800`、`docs/proposals/p15/design/00-contract.md:953–955`、`docs/proposals/p15/design/flow.md:193–202`、`docs/proposals/p15/design/runner.md:446–488`。

## 固定版本与锁定执行规则

交已知图或指定流程跳过首轮规划。`--way solo` 只指定初始形状为一个 main 步骤。若不限制其他入口，仍可能派人、直接调工具或申请改图。`replans = 0` 只关新情况重规划。流程的 `[limits] switches = 0` 另管失败后的换做法。会话派出的子任务还有单独的零次换做法规则。对照 `fourth_news_does_not_stop_the_task`、`switches_can_be_off_for_one_flow`、`agent_child_does_not_look_for_a_new_way`，见 `docs/tasks/p15-2b-flow.json:118–121`、`docs/tasks/p15-2b-auto.json:108–111`、`docs/tasks/p15-2b-runner.json:649–652`。

即使两个数都是零，仍须处理以下路径。

| 路径 | 原有行为 | 严格模式的最小补法 |
|---|---|---|
| 人、模型和通用命令 | R10 的补丁可增减节点、改依赖和身份，部分减验可提请本人同意 | F25 和 F15 核整张候选图，R10 核来源。锁定对象要改版时另存草稿，不能借一次运行批准替代审版 |
| 计划与失败 | R33 接目标规划、news 和 Expand，R34 处理失败后的 NewWay | F09、F26 从产生请求处约束，避免调用后才拒绝导致反复询问。耗尽合法做法后给出确定失败或可处理的等待。强停仍按 F-41 |
| 分支与嵌套 | choose、when、map、有限 loop、命名子流程和返回图都能改变本次执行路径 | 保留已审的分支、有限展开、合法重试和指定子版本。F24、R33 拒绝未获准的生成图。固定人选另核 `auto`、`agents.next`、换执行器及 `[fail] flow` |
| 后台外发 | L19 在后台为待批外发新增根 `later_` 节点，拒绝后还可能改 optional | 固定图直接沿用原调用等待。核最终工具、参数、收件人及审批绑定。无法限制外发的命令、MCP、外部执行器及可复用凭证不能提供给审批前节点 |
| 直接工具与脚本 | R18 无模型也能执行，R44 的脚本内层另有工具调用。受信扩展执行器由宿主登记 | 外发由真实动作入口逐次核，旧授权不能替代新正文的审批。若外部程序无法证明受控，应停在交接前。不要靠图上加一条审批依赖来隔离任意宿主代码 |

依据见 `docs/proposals/p15/design/runner.md:572`、`docs/proposals/p15/design/runner.md:650`、`docs/proposals/p15/design/runner.md:719–722`、`docs/proposals/p15/design/runner.md:794–803`、`docs/proposals/p15/design/runner.md:896–906`、`docs/proposals/p15/design/flow.md:417`、`docs/proposals/p15/design/flow.md:626–637`、`docs/proposals/p15/design/auto.md:617–631`、`docs/proposals/p15/design/ledger.md:508–513`、`docs/tasks/p15-2a-runner.json:64`。

## 一次调查怎样变成可重复、可审的流程

假设用户要比较 20 家供应商。先用工具取清单和报价，按清单逐项调查，价格缺失时多一道复查，汇总，交人批准后发给指定采购员。试做时让脚本生成补查图，外层节点显式用 `graph` 引用结果。只返回一段 JSON 不产生新步骤。R33 在批 2B 才接通运行时展开。见 `docs/proposals/p15/01-architecture.md:652–667`。

1. **先纠正本次清单。** 第 7、12 家合成一个新对象。F17 按值配对，F20 的 `keep_18_of_20` 原例要求验两项各换一个新值，列表长度仍为 20。《12》的 20 变 19 需要另补一例。限定旧编号为 0 至 19、其余 18 项值及处理逻辑不变。只移除 6、11，新建 20，结果顺序服从新清单。中断重放，两个被移除项迟交都不能改有效输出，18 个旧项不重开，汇总只收 19 项。对照 `docs/proposals/p15/12-user-tasks.md:19–20`、`docs/proposals/p15/design/flow.md:546`、`docs/tasks/p15-2b-flow.json:203–206`、`docs/tasks/p15-2b-flow.json:509–516`。
2. **默认保存动态配方。** 对已有图运行用 `flow new --from <任务>`，只丢弃已失败且废弃的分支。保留脚本、生成点和这次没有走到的合法分支。清单改为输入参数，验草稿中没有实际报价、授权、凭据、邮箱回执、展开后的私有图或旧会话。已有流程临时做 `task patch` 后可 `flow save --from <任务>` 另存草稿。若只有聊天记录，先用 `flow guide` 整理显式步骤。批 3 的 W17 已有 `new_from_run_takes_the_last_graph` 与 `save_from_run_makes_a_draft`。见 `docs/proposals/p15/01-architecture.md:671`、`docs/proposals/p15/design/auto.md:761–765`、`docs/tasks/p15-3-auto.json:1952–1963`。
3. **另审严格发布。** 申请固定时，先报告脚本返回图、动态岗位、未经审定的失败去向及无限制外发所在路径。无法判断就只存草稿。将清单限制为数据输入，数量和字段做校验。改用有限 `map`，缺价走具名、锁版的复查流程，正常件按预定义条件跳过。汇总之后由人批准本次目标、正文和执行身份，最后一个受控工具发送。此前的所有步骤禁用可绕开的发送能力。批准后改正文须重新确认。锁定结构仍允许新清单长度不同。
4. **比较两组输入。** W15 查结构与权限，W16 用全部有价、至少一项缺价的样本分别命中两枝，默认模拟试跑真实发送为零。若样本运行期间把未走分支指向的未锁子流程从 v3 换成 v4，原合同的 `samples_run_before_the_transaction` 已要求两种 `anyway` 均拒绝，父版本、规则、授权全不变。显式锁定 v3 且继续有权可用时仍发 v3。新增的实现身份与强制上限可复用同一个复核点。发布不等于批准外发，旧任务仍走旧版本。见 `docs/tasks/p15-3-auto.json:1884–1887`、`docs/tasks/p15-2b-auto.json:180–183`、`docs/proposals/p15/design/auto.md:814–815`。

## 一人、委派与通信要分开验

- **只让一个主体做业务。** 需要封住委派、追问开新任务、转交、自动换人、间接提交、消息唤醒及规则代开等入口。保留能看状态、停止和核账的管理路径。若要求连辅助计算也不能多，V-15 的工具复核会开独立 `kind = check` 任务，模型检查也可单独花钱。应在创建前提示不相容的必需检查，不能跳验后宣称成功。见 `docs/proposals/p15/design/verify.md:131–137`。
- **谁能请谁做事。** A02、A04 对临时助手取父范围内允许的能力，长期岗位按自身上限工作并带来源标记。只读父叫写入岗是可成立的原例。宿主另设不可越过的写入禁令才一并拒绝。是否附聊天、能否读文件、能否取交付物及记忆的共享范围还需各自判定。见 `docs/proposals/p15/design/team.md:271–291`、`docs/tasks/p15-2b-team.json:155–162`、`docs/tasks/p15-2b-team.json:367–370`。
- **谁能给谁发业务信。** 只许 x 发 y 时，逐个检查点名、别名解析、团队负责人、广播展开、超时升级、转交、积压释放和最终唤醒。拒绝 y 主动回 x 时仍须让系统按原子任务交回结果、送达取消和审批、记录审计。普通调用者自称 `delivery` 不应获得系统通道。封私聊后若两人共写同一文件或记忆，仍可间接传信。是否还需数据隔离要单独决定。见 `docs/proposals/p15/design/team.md:542–552`、`docs/tasks/p15-2b-team.json:205–208`。
- **并行与等待。** A06 的 `three_parallel_researchers_ask_nothing` 和 `a8_parallel_then_follow_up` 没有隔离“每轮只许一个调用”。补一例，用每轮只提一个请求的假模型，交互中第一轮异步派甲，甲堵在可控闩锁，第二轮异步派乙。资源充足时应先见乙开工，后放甲，两个子号各交一次。同步等一个助手仍合法。单答 `-p` 不能先退。单槽、物理资源冲突和互等另查 R11、R31，不能靠工具返回快慢推断。见 `docs/tasks/p15-2b-team.json:570–585`、`docs/tasks/p15-2b-runner.json:431–434`。

默认全局会话 8、重进程 4、任务并行步骤 4、每个会话未完成子助手 20、子助手嵌套深度 3 是不同计数。图内 `map.at_once` 按处在运行、验收或停止中的项计。一般还给有人等的高优先级留一个会话，单槽与低内存有例外。父会话停等可让出逻辑名额，重进程要真关才还，文件占用也可能仍在。逻辑名额恢复可暂时超额。承诺“同时恰好 N 人”前应说明数的是有身份的岗位、活跃步骤、会话还是物理进程。见 `docs/proposals/p15/design/00-contract.md:857–859`、`docs/proposals/p15/design/flow.md:611`、`docs/proposals/p15/design/runner.md:663–671`。

**预算另算。** L-13 的步数分片只防跑不完。L04 对有 token 限额的每次物理发送核可信上界，无法证明或净余不足时只有净余仍正且没有其他占用才可能独占尾次，有超出一笔的可能。未结硬占用不能丢。直接对话有限额时首个委派要将已花和在途并入共享约束。Gateway 的代理工具不重复给子消费入账。复核费用看实际付款方。建议沿用已有账本和发送许可，产品若需全任务精确工具次数，另审计数单位、重试与跨进程的一致性。见 `docs/proposals/p15/design/ledger.md:108–114`、`docs/proposals/p15/design/ledger.md:184`。

**交付证据分层。** V09 的 `queued_send_counts_as_handed_over` 允许原步骤将排队外发记为已交代，`delivered_only_checks_the_outbox` 只证存在待发记录。两者均不足以证明收件人已收到。涉及合规回执时单列实际外部结果及其可查询性。见 `docs/proposals/p15/design/verify.md:314–316`、`docs/tasks/p15-2b-verify.json:578–589`。

## 岗位、规则、挂起任务和后台各自怎样停

| 操作对象 | 停止的范围和恢复规则 | 可直接验的结果 |
|---|---|---|
| 岗位 A01、A08、A20 | 暂停会收活排队、做完手上尝试。停用与归档拒新，已有尝试在下次模型或外部动作前停，归档还从默认列表隐藏。普通信退回，已有结果交付保留。替岗后按最终岗位再查 | `fifty_idle_posts_cost_nothing` 要求闲置不调模型。重新启用看 `enable_again_releases_held_steps`，不能把已交结果当新业务信唤醒两次 |
| 触发规则 W07、W13 | 改、停、删均作废排队项，已在跑的做完。重启用从现在算，删除后 30 天内可找回。删后清小本子，最后一个观察者离开才忘游标 | `stop_and_delete_leave_nothing_behind` 先收尾再找回。建议再测旧运行没结束就找回。旧 note 不得复活，后续合法观察也不能被旧收尾删除 |
| 已发布流程 W04、W17 | 用户停用，已有运行停在安全点。会话停用只拦新开。关联规则保持原状，到点记跳过。恢复后不补，原先停的规则不自动开 | 手动新开和自动触发都查停用。自动发布的内置或包模板新增、修改的规则先停着等批准。旧版本在途不因新发布自动改图 |
| 一次运行 R20、W01、W21 | 暂停保留进度，取消只处理该次及应连带的子任务。下次规则能再启。挂起等信或等时刻无需常做模型推理 | `callback_and_timeout_first_commit_wins` 只有一条关等待事件。压力例 `idle_hour_costs_nothing` 要求 100 个等待重启仍保留到期点，等待期间模型、资源占用、预算占用均零 |
| 服务 R20、R42 | `autostart=false` 仍可连已启动的服务。`task run --here` 自己占到目录时只驱动这棵任务，已有正常 Gateway 时转交。批 3 的 `gateway --once` 可由系统定期唤醒，不能保证退出时实时接收 | 真要部署禁后台，需在会话与服务两端拒绝新业务提交，包括旧连接、触发与转发。可信管理者仍能清理旧任务和不明账。若只要不自启，沿用原开关即可 |

依据见 `docs/proposals/p15/design/team.md:101–111`、`docs/tasks/p15-2b-team.json:735–738`、`docs/tasks/p15-2b-team.json:1124–1131`、`docs/proposals/p15/design/auto.md:351`、`docs/proposals/p15/design/auto.md:398–399`、`docs/proposals/p15/design/auto.md:429–438`、`docs/proposals/p15/design/auto.md:805–815`、`docs/tasks/p15-3-auto.json:1426–1429`、`docs/tasks/p15-1-auto.json:103–106`、`docs/tasks/p15-1-auto.json:155–158`、`docs/proposals/p15/design/runner.md:68–78`、`docs/proposals/p15/design/runner.md:1052–1058`。

**三种恢复要分开。**

1. 断电恢复先按事件与账本核旧工作。人工暂停仍暂停。R42 对应推迟的时钟只移动一次，岗位到期日照原日期。时间规则默认在 7 天窗口内只补最近一次。事件按各自到达、时间与对象处理，同一规则与 `slot` 唯一，同一对象一份在跑、最多一份排队，新版本可合并替换排队项。见 `docs/tasks/p15-1-runner.json:2465–2468`、`docs/tasks/p15-1-runner.json:2513–2516`、`docs/proposals/p15/design/team.md:544`、`docs/proposals/p15/design/auto.md:195–202`、`docs/proposals/p15/design/auto.md:368–373`。
2. 真从备份恢复时，W24 的 `restore_really_calls_rebase` 作废备份中的排队项，不补旧时间点，带观察的先记一次基线。与普通同库启动区别见 L-111。外发结果不明时 L-60 禁止自动再发。查实已发则补回执，查不明则留待核。旧账没有记录也不能据此宣称没发过。见 `docs/tasks/p15-3-auto.json:1490–1501`、`docs/proposals/p15/design/ledger.md:623`、`docs/proposals/p15/design/ledger.md:709–710`、`docs/tasks/p15-1-ledger.json:1384–1399`。
3. 到点继续上次工作的 W25、W26 在批 4 才接。仅时间计划可用 `again = "last"`，与事件和 `[look]` 互斥。满足原条件时重新检查出处，变化项和下游重做。到点重开时同一任务增加 `turn`，手动重试和断电不加。昨天不明的外发保留，今天新一轮按授权另判。对照 `same_day_retry_still_sends_once` 和 `yesterdays_unclear_mail_does_not_hold_today`，见 `docs/proposals/p15/design/auto.md:91–95`、`docs/proposals/p15/design/ledger.md:651–657`、`docs/tasks/p15-4-auto.json:127–142`。

## 换一次执行实现和换整套运行方式的界线

需要自定义内循环时，在自己的宿主中实现 `Executor` 和 `Live`，用不同名字经 `Extra.executor` 登记，让 `who.executor` 选择。自带和扩展同类同名会在开库前失败。R37 管 `crates/agent-runner/src/extra.rs` 的登记，R13 管 `crates/agent-runner/src/drive/worker.rs` 的工人，R14 的 `crates/agent-runner/src/exec/session.rs` 仍负责原生会话。自定义实现只上报，不直接改任务库或接管重试。无法约束其外发、材料、账本或取消的场景需要拒绝交接或收窄适用范围。调度、恢复和验收仍由原宿主管。若要求替换全部驱动算法或让标准二进制不链接运行器，现有加法登记未提供这个开关。见 `docs/proposals/p15/design/00-contract.md:439`、`docs/proposals/p15/design/00-contract.md:573–601`、`docs/proposals/p15/design/runner.md:69–75`、`docs/proposals/p15/design/runner.md:743–745`、`docs/tasks/p15-1-runner.json:1704–1711`。

两处原合同的交界值得补验。R12 在准备结束、派发前看到目标已停用时，应明确排队原因，零新 `started`、`holds` 和 `claims`。对照停用无关执行器，原步骤仍可开始。用已经生效的配置状态做测试，不在写事务里读文件。R26 让待验结果跨过清包数据和同名重装，连键版本也重新相等。验收通过或人工放行仍不得写入新数据，普通卸载的合法旧尝试另作对照。见 `docs/proposals/p15/design/runner.md:695`、`docs/proposals/p15/design/00-contract.md:429`、`docs/tasks/p15-1-runner.json:1467–1470`、`docs/proposals/p15/design/runner.md:1203–1206`、`docs/tasks/p15-2a-runner.json:257–260`。

## 实施顺序与依赖

以下为影响决策的原卡直接 `after`，箭头左侧是前置。只列局部链路，未列的其他前置仍按原卡。建议联测放在后到的卡或原批末集成，不反向加边。

| 原批次 | 已有顺序 | 建议落点 |
|---|---|---|
| 1 | G01 → G02、G03，各自完成再接 G04。F09 → F25，R08 与 F25 → R10 → R38。R11 → R34，R11、R14、R16、R34 → R12。R10、R12、R14、R16、R34、V01、W21 → R20 | 先定义可选硬限制的来源、图判定与重放语义。F25 先管 set、add。R08 不能反向依赖 R38，R10 不应等尚未存在的完整团队 |
| 2A | R18、R20 → R44。B23、B25、P13、R13、R17 → R26 | 内层工具复核和迟到数据分别验。勿把脚本内层检查当成外层直接执行的同一测试 |
| 2B | F25 → F15。F17 → F24，F17、F24、F25 → F26，F15、F24、F26 → F20。F24、W03 → W04。A04、A07 → A13 → A19。A08、A10 → A20。A13、W04 → A21。A05、A21、F17、F24、F26、L18、M20、M21、M22、R38、W04 → R33 | F15 再补 remove、replace、rewire。A04 的早期委派判断在 A13 到位后补齐联测。R33 拆掉临时限制时确认严格约束不失效。另在 F15、F17、L08、L10 之后的 L19 检查后台追加步骤 |
| 3 | R08、W06 → W07。W07、W09 → L21。W15 分别在 W13、W16 之前。W13、W16、W19 → W17 → W18 | 自动触发沿用已有来源判定，W17 接保存与发布，W18 最后说明。未审的固化请求不进入正常发布入口 |
| 4 | A08 → A16。N15、W13、W18、W22 → W25。A13、L21、W25 → W26 | 广播释放和跨日再开各测撤权，不提前引入常驻编排平台或另一套恢复协议 |

这条路径保留原有自由工作方式。新增承诺中，建议先选是否支持不可被批准绕开的部署限制，再选是否提供显式受审版本。两项均取默认关闭，以兼容原例。编译裁剪、独立调度算法、跨机调度以及任意插件热替换可以独立立项。
