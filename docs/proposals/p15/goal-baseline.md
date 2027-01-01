# 开工核账 · 证据可用到哪一步

[决策首页](goal.md) · [卡清单](goal-index.md) · [逐份来源](goal-files.md) · [追溯](goal-trace.md)

取证仓 [123oqwe/misc-rs](https://github.com/123oqwe/misc-rs)。从远端 main 的 [c5a21d01dadbbbf005653d72302b5950b5a88784](https://github.com/123oqwe/misc-rs/tree/c5a21d01dadbbbf005653d72302b5950b5a88784) 新建 docs/p15-goal-review，起点 HEAD 与 origin/main 相等，工作树干净，历史非浅克隆，853 条跟踪路径。附件的参照 3d6f110 到这里多 5 个一父提交，27 个文件有变化，含 #505 审查切换、#507 与 #499、#514 守卫修正、#510 评测和必过项。P15-B20 必须读 [新三条线](../../tasks/p15-1-base.json#L2302)。原工作树 docs/p15-foundation-audit 的 [#526](https://github.com/123oqwe/misc-rs/pull/526) 头 608f210 单独保留，未计入基线。本次新增文件只在本规划分支。另有历史本地快照 2d0191e 的 main，未用作本次主干。共享资料里的 OpenAgent-PreBatch1.md 第 5 行明确基于 923cfab1，OpenAgent-PreBatch1-Claude.txt 也是其第 8 节的同源问题单，不能算第二份审查意见。旧文的 replans、骨架决策与 A-65 已按原件重核。923cfab1 之后新增 #514，限 check_code.py、test_code_rules.py、test_guards_left.py，收尾依据以本页更正为准。

[ADR 0025 第 9–16 条](../../03-adr/0025-p15-process.md) 和 [现行流程](06-workflow.md) 优先。规划三片 #350 06daa82、#355 438fbd3、#354 6c77c2f，取首次齐备 6c77c2f7e1ff88b83d6a900b3c2eca6c16136170 为冻结点，保留当时结论和附带条件。计划号本身不代替原会话确认、交接包、恢复及逐项验收。提议不能直接驱动实现，只有现行读卡明确列出的 proposal 例外。正式迁移后源处留跳转。

## 集合怎样相交

从仓库外读取 [Plan](../../../tools/plan.py) 的 p15_all、p15_deps 和登记，另按 git ls-tree、第一父链、合并 SHA 与 actions/jobs 独立对照。完整 ID 是键。例 P1-X49 与 P15-X49 是两张，DW08、RT03、E-26 都不是卡号。

- 历史评审 606 减 [封存 9](archive/stopped.json) 得 597，见[评审第 3 项](review-2026-12-24.md#L144)。停用 P1-X46、P1-X50、P1-X51、P1-X52、P1-X53、P1-X54、P1-X57、P1-X58、P15-D45。保留史料，不复活自动派工、旧预写、复跑队列。old-ids.json 的 120、10、100、17、12 是五类历史映射，不能相加进现役。
- [批零原件](batch0-cards.json) 9 张 P1-X 与 [cross](../../tasks/cross.json) 49 项只交叉这 9 个 ID。投影字段、阶段和正文不等价，不能并算。P1-X44 的 36e044d 对上一提交以 -M100% 看是 75 对 R100、4 M、1 A。改名前 docs/tasks/_p15-*.json，改后无前导下划线，范围、场景、挑战特表仍留 _p15- 前缀，逐路径见该卡 how.rename_pairs。[README](README.md) 旧名提示需局部更正。
- 76 个 p15-*.json 共 592 张，含 P15-L92 至 P15-L95 四张另批修复，588 + 9 是原模块框架，592 + 9 是当前 601。17 张批零 ＝ 9 工程 + 4 试验 + 4 修复。已合 17，剩 584（其中可选 6，必做 578），未能归属合并状态的活动卡 0。待做取“无符合现行合入规则的主干提交”，未判断他人本地草稿。没有把 706 条外环加到卡数或另加到 cases。
- 6c77c2f 的 9,591 条 cases 和 702 外环，到 2d1b51d 记为 9,615 和 706。之后 P15-B40 增 1、P15-B38 增 3、P15-E20 和 P15-E33 各增 1，修复卡另 10，现为 9,631。原《00》《10》是旧批量。两份 blocks.json 字节相同，27 块、75 片，与《10》17 个领域、98 模块分开。706 个登记逐一按 (card,name) 命中，scene 367、joint 289、eval 50。by 3,685 个引用，late 245、on 49 是可重叠属性。具体见[外环](goal-outer.md)。

|阶段|无 kind|tests|outer|gate|fix|合计|其中可选|已合|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|0|10|3|0|0|4|17|0|17|
|1|178|6|10|1|0|195|0|0|
|2A|105|1|7|1|0|114|0|0|
|2B|85|5|7|1|0|98|0|0|
|3|45|2|6|1|0|54|0|0|
|4|95|3|9|1|0|108|5|0|
|5|10|2|1|2|0|15|1|0|
|合计|528|22|40|7|4|601|6|17|

## 十二项逐门核验

全部取《06》§7.1。下表“有”只指右列对应范围。范围外一律不作通过结论。前十一项须附原始件，非本人签发。

|项|本次能证实|仍须取得及否决条件|
|---|---|---|
|1 历史十组|《08》《09》与旧评审可溯源|逐组原处置、责任人、修复头与复测日志，缺一保持未验|
|2 后七组|停卡清单与过程替代路径在，§2/4/5 是现规|用当时七组问题原件逐项联到新规实证，不能只引用已撤脚本|
|3 活动图|597 原框架加 4 修复均重排，无环无悬空，见[排程](goal-schedule.md)|实际领取冲突和异常释放仍须日志与反例|
|4 外环|两份静态登记与卡名逐一匹配|逐条核追加组、独立作者、到期真模块记录和已绿历史。正文未写的按原阶段验，不能称已跑|
|5 三片|一父历史、三片顺序和冻结 SHA 有据|还需包外 manifest、三片补丁原始核验、恢复记录和早合例外，如无原件不签|
|6 冻结|0025 记载会话、模型和两条件|请 owner 关联可回读确认，覆盖职责、失败处理权限和适用版本|
|7 一期与机器|当前主干托管矩阵见下|托管与两机同头逐例多重集、作业、标签故障回退、PR 特有条件。无证据限托管|
|8 道与费用|四道、八道规则和隔离规范在|四道实占、冲突、断网接回、实际费用和凭据隔离记录，未核不得升档|
|9 首测与复核|能定位各 PR 和当前门，早期有未开 mutants 的头|须逐提交首红、冻结、check 分支、补验各补丁的断言红与还原、合后红阻合、Codex 和 Cubic 负例。先解 #524|
|10 试验|见下 16 个目标与 P15-E01 的三平台逐例|需按版本保留增例、原始输出、挑战和批准的例外。不同 SHA 不拼成同一轮|
|11 开工债|#399 已关，#524、#503 未关；#413 看单独时点|须带起效修正、三系统核账、agent-flow 与测试接口裁决、判卷证据、开工项逐一关单|
|12 结论|基线无 docs/gates/0-review-*.md|前十一项齐后由 owner 发起 Claude 批零验收。对应同候选 pass 并满足其他开工约束才领 P15-G01。规划 PR 审查不能代签|

## 合入与运行

下表按 PR 号列 19 个一父合入。逐个比对 PR.merged、merge_commit_sha 和 main 的 push 头，三系统指 test ubuntu-24.04、test macos-15、test windows-2025 三个实际 success。PR 作业列只写对应头 test 作业范围和 mutants 结论。没有该作业不作豁免。P1-X47 与 P15-E01 各两次，后续修正不重复计完成量。PR 早期的机器人名称按当时事实留档。

|主记录|PR 及头|PR 运行|测试系统数 / mutants|主干提交|同头三系统通过的 push|
|---|---|---|---|---|---|
|[P1-X42](goal-cards-batch0.md#p1-x42)|[#350](https://github.com/123oqwe/misc-rs/pull/350) 52eca106bf|[52076583672](https://github.com/123oqwe/misc-rs/actions/runs/52076583672)|3 / 无|[06daa8215a](https://github.com/123oqwe/misc-rs/commit/06daa8215a26056cb931be2698b0b830d2023b35)|[52078260758](https://github.com/123oqwe/misc-rs/actions/runs/52078260758)|
|[P1-X44](goal-cards-batch0.md#p1-x44)|[#357](https://github.com/123oqwe/misc-rs/pull/357) ad8ccd42f3|[52161300234](https://github.com/123oqwe/misc-rs/actions/runs/52161300234)|3 / 无|[36e044df3c](https://github.com/123oqwe/misc-rs/commit/36e044df3c6b7296a0473c11a12f925327ffb350)|[52162436431](https://github.com/123oqwe/misc-rs/actions/runs/52162436431)|
|[P1-X47](goal-cards-batch0.md#p1-x47)|[#360](https://github.com/123oqwe/misc-rs/pull/360) 5dc017dfc3|[52126579469](https://github.com/123oqwe/misc-rs/actions/runs/52126579469)|3 / 无|[f7c686d76c](https://github.com/123oqwe/misc-rs/commit/f7c686d76c4472aa54ca4aa4edc87fa426aeb884)|[52128126430](https://github.com/123oqwe/misc-rs/actions/runs/52128126430)|
|[P1-X45](goal-cards-batch0.md#p1-x45)|[#361](https://github.com/123oqwe/misc-rs/pull/361) 539011924b|[52206862696](https://github.com/123oqwe/misc-rs/actions/runs/52206862696)|3 / success|[733b69a9e1](https://github.com/123oqwe/misc-rs/commit/733b69a9e1d0bb401ec2a0d298329c2739074ca2)|[52209445731](https://github.com/123oqwe/misc-rs/actions/runs/52209445731)|
|[P1-X48](goal-cards-batch0.md#p1-x48)|[#362](https://github.com/123oqwe/misc-rs/pull/362) eda8d3179f|[52196323862](https://github.com/123oqwe/misc-rs/actions/runs/52196323862)|3 / 无|[4696a1c4b3](https://github.com/123oqwe/misc-rs/commit/4696a1c4b3e87b656e3ed292bb1eed955ad32d86)|[52197772062](https://github.com/123oqwe/misc-rs/actions/runs/52197772062)|
|[P1-X43](goal-cards-batch0.md#p1-x43)|[#364](https://github.com/123oqwe/misc-rs/pull/364) 5387ca86b4|[52198574121](https://github.com/123oqwe/misc-rs/actions/runs/52198574121)|3 / 无|[339e029721](https://github.com/123oqwe/misc-rs/commit/339e029721565546430bf175203198b0a8b06f7b)|[52200309939](https://github.com/123oqwe/misc-rs/actions/runs/52200309939)|
|[P1-X55](goal-cards-batch0.md#p1-x55)|[#365](https://github.com/123oqwe/misc-rs/pull/365) c004ecaa23|[52217421792](https://github.com/123oqwe/misc-rs/actions/runs/52217421792)|3 / success|[9788eda014](https://github.com/123oqwe/misc-rs/commit/9788eda01409598867dc927adb1ef42b36ab3244)|[52227577419](https://github.com/123oqwe/misc-rs/actions/runs/52227577419)|
|[P15-D01](goal-cards-dev.md#p15-d01)|[#366](https://github.com/123oqwe/misc-rs/pull/366) 48d89b0295|[52232683428](https://github.com/123oqwe/misc-rs/actions/runs/52232683428)|3 / success|[09d389b213](https://github.com/123oqwe/misc-rs/commit/09d389b21359e49d26e486a7f685940f6c844be9)|[52235199667](https://github.com/123oqwe/misc-rs/actions/runs/52235199667)|
|[P15-E01](goal-cards-box.md#p15-e01)|[#368](https://github.com/123oqwe/misc-rs/pull/368) 03f691351d|[52235368427](https://github.com/123oqwe/misc-rs/actions/runs/52235368427)|3 / success|[1daf2da93a](https://github.com/123oqwe/misc-rs/commit/1daf2da93a886e008cf68f9f401902c355017a6c)|[52237445081](https://github.com/123oqwe/misc-rs/actions/runs/52237445081)|
|[P1-X47](goal-cards-batch0.md#p1-x47)|[#371](https://github.com/123oqwe/misc-rs/pull/371) ae9d053767|[52298740606](https://github.com/123oqwe/misc-rs/actions/runs/52298740606)|3 / success|[50478affa2](https://github.com/123oqwe/misc-rs/commit/50478affa2d607c2bc00c3bcdb1f6d04603ddba5)|[52301730507](https://github.com/123oqwe/misc-rs/actions/runs/52301730507)|
|[P1-X56](goal-cards-batch0.md#p1-x56)|[#373](https://github.com/123oqwe/misc-rs/pull/373) 24b0832644|[52495876364](https://github.com/123oqwe/misc-rs/actions/runs/52495876364)|3 / success|[9f93836fea](https://github.com/123oqwe/misc-rs/commit/9f93836feaab30a779dba19f385046500cceb45e)|[52500835784](https://github.com/123oqwe/misc-rs/actions/runs/52500835784)|
|[P15-D27](goal-cards-dev.md#p15-d27)|[#374](https://github.com/123oqwe/misc-rs/pull/374) 3815236d0b|[52322583874](https://github.com/123oqwe/misc-rs/actions/runs/52322583874)|3 / success|[4be7ebc8e0](https://github.com/123oqwe/misc-rs/commit/4be7ebc8e08ca7f8fac8e5937dbebf001cb1eefd)|[52327925664](https://github.com/123oqwe/misc-rs/actions/runs/52327925664)|
|[P15-E33](goal-cards-box.md#p15-e33)|[#376](https://github.com/123oqwe/misc-rs/pull/376) 0129ab6a6f|[52312440795](https://github.com/123oqwe/misc-rs/actions/runs/52312440795)|3 / success|[d4f1d771c6](https://github.com/123oqwe/misc-rs/commit/d4f1d771c63e7d459b37ea847d95d2639680a52b)|[52314994764](https://github.com/123oqwe/misc-rs/actions/runs/52314994764)|
|[P1-X49](goal-cards-batch0.md#p1-x49)|[#379](https://github.com/123oqwe/misc-rs/pull/379) 7e7073a692|[52739408473](https://github.com/123oqwe/misc-rs/actions/runs/52739408473)|3 / success|[52e4469d1d](https://github.com/123oqwe/misc-rs/commit/52e4469d1d5a77dc186862a825d58609a1264567)|[52750770354](https://github.com/123oqwe/misc-rs/actions/runs/52750770354)|
|[P15-E01](goal-cards-box.md#p15-e01)|[#406](https://github.com/123oqwe/misc-rs/pull/406) 8d53814527|[52336826320](https://github.com/123oqwe/misc-rs/actions/runs/52336826320)|3 / success|[7a8c8c8d98](https://github.com/123oqwe/misc-rs/commit/7a8c8c8d98bc51c628f10d608e0ccb1ba279400a)|[52339787800](https://github.com/123oqwe/misc-rs/actions/runs/52339787800)|
|[P15-L93](goal-cards-ledger.md#p15-l93)|[#445](https://github.com/123oqwe/misc-rs/pull/445) 94eafc65e1|[52669930855](https://github.com/123oqwe/misc-rs/actions/runs/52669930855)|3 / success|[aff1786e35](https://github.com/123oqwe/misc-rs/commit/aff1786e350b7c27615cc58294c040fa35e6f883)|[52672234500](https://github.com/123oqwe/misc-rs/actions/runs/52672234500)|
|[P15-L92](goal-cards-ledger.md#p15-l92)|[#449](https://github.com/123oqwe/misc-rs/pull/449) ef8e848170|[52668820866](https://github.com/123oqwe/misc-rs/actions/runs/52668820866)|3 / success|[1d57243a5d](https://github.com/123oqwe/misc-rs/commit/1d57243a5d6318279f690ad2d51e453536172a2f)|[52670665339](https://github.com/123oqwe/misc-rs/actions/runs/52670665339)|
|[P15-L94](goal-cards-ledger.md#p15-l94)|[#462](https://github.com/123oqwe/misc-rs/pull/462) a4b67f6221|[52684299920](https://github.com/123oqwe/misc-rs/actions/runs/52684299920)|3 / success|[bef419639e](https://github.com/123oqwe/misc-rs/commit/bef419639eec2f8c15e51564899b905e87e38cf9)|[52687781215](https://github.com/123oqwe/misc-rs/actions/runs/52687781215)|
|[P15-L95](goal-cards-ledger.md#p15-l95)|[#465](https://github.com/123oqwe/misc-rs/pull/465) 68ca0e2918|[52702139942](https://github.com/123oqwe/misc-rs/actions/runs/52702139942)|3 / success|[2d0191ec75](https://github.com/123oqwe/misc-rs/commit/2d0191ec75e615bc0ee085afa73a24b26e894892)|[52704196350](https://github.com/123oqwe/misc-rs/actions/runs/52704196350)|

当前 main [52977589695](https://github.com/123oqwe/misc-rs/actions/runs/52977589695) 同头三系统、clippy、fmt、docs、plan、offline、changes、deny、model、rails、block-status 成功，bot-review、task-branch、mutants 为 skipped。#361 的 mutants 日志可见拉取旧 check 分支和 break.py 调用，不足以证明每一张历史卡每一处定向破坏都已执行。请按《06》§2 追 P1-X45 切换前的逐卡补验、未合分支合主干后再验。

## 原始试验复核

按最终 PR 头列 Actions，读取日志中运行输出的 script、system、userns、commit、arch 与 RESULT，排除脚本回显。条数按此目标在当时卡面应有的用例，不把挑战行计入。所有试验均为既有历史，未重跑。

|卡|目标|头|同头作业|成功的登记名数|
|---|---|---|---|---:|
|[P15-D01](goal-cards-dev.md#p15-d01)|sqlite@ubuntu-24.04 x86_64|48d89b029|[52232806685](https://github.com/123oqwe/misc-rs/actions/runs/52232806685)|4|
|[P15-D01](goal-cards-dev.md#p15-d01)|sqlite@macos-15 arm64|48d89b029|[52232819908](https://github.com/123oqwe/misc-rs/actions/runs/52232819908)|4|
|[P15-D01](goal-cards-dev.md#p15-d01)|sqlite@macos-15-intel x86_64|48d89b029|[52232834483](https://github.com/123oqwe/misc-rs/actions/runs/52232834483)|4|
|[P15-D01](goal-cards-dev.md#p15-d01)|sqlite@ubuntu-24.04-arm aarch64|48d89b029|[52232848523](https://github.com/123oqwe/misc-rs/actions/runs/52232848523)|4|
|[P15-D01](goal-cards-dev.md#p15-d01)|sqlite@windows-2025 x86_64|48d89b029|[52232862142](https://github.com/123oqwe/misc-rs/actions/runs/52232862142)|4|
|[P15-D27](goal-cards-dev.md#p15-d27)|line@ubuntu-24.04 x86_64|3815236d0|[52322627969](https://github.com/123oqwe/misc-rs/actions/runs/52322627969)|4|
|[P15-D27](goal-cards-dev.md#p15-d27)|line@ubuntu-24.04-arm aarch64|3815236d0|[52322635936](https://github.com/123oqwe/misc-rs/actions/runs/52322635936)|4|
|[P15-D27](goal-cards-dev.md#p15-d27)|line@macos-15 arm64|3815236d0|[52322640557](https://github.com/123oqwe/misc-rs/actions/runs/52322640557)|4|
|[P15-D27](goal-cards-dev.md#p15-d27)|line@macos-15-intel x86_64|3815236d0|[52322643761](https://github.com/123oqwe/misc-rs/actions/runs/52322643761)|4|
|[P15-D27](goal-cards-dev.md#p15-d27)|line@windows-2025 x86_64|3815236d0|[52322647811](https://github.com/123oqwe/misc-rs/actions/runs/52322647811)|4|
|[P15-D27](goal-cards-dev.md#p15-d27)|mcp@ubuntu-24.04 x86_64|3815236d0|[52322653372](https://github.com/123oqwe/misc-rs/actions/runs/52322653372)|6|
|[P15-D27](goal-cards-dev.md#p15-d27)|mcp@macos-15 arm64|3815236d0|[52322658281](https://github.com/123oqwe/misc-rs/actions/runs/52322658281)|6|
|[P15-D27](goal-cards-dev.md#p15-d27)|mcp@windows-2025 x86_64|3815236d0|[52322662693](https://github.com/123oqwe/misc-rs/actions/runs/52322662693)|6|
|[P15-E33](goal-cards-box.md#p15-e33)|box@macos-15 arm64|0129ab6a6|[52312430111](https://github.com/123oqwe/misc-rs/actions/runs/52312430111)|4|
|[P15-E33](goal-cards-box.md#p15-e33)|box@ubuntu-24.04+open x86_64|0129ab6a6|[52312441225](https://github.com/123oqwe/misc-rs/actions/runs/52312441225)|3|
|[P15-E33](goal-cards-box.md#p15-e33)|box@ubuntu-24.04+locked x86_64|0129ab6a6|[52312450478](https://github.com/123oqwe/misc-rs/actions/runs/52312450478)|1|

P15-D01 是五目标同四名，含 backup_while_writing_is_whole。P15-D27 行编辑五次各四名，MCP 三次各六名，含 both_handshakes_even_slow 和 dropped_call_sends_cancel。早先另一组 trial 不重计。P15-D27 试成 reedline 的历史与 [#442](https://github.com/123oqwe/misc-rs/pull/442) 改用 crossterm + unicode-segmentation + unicode-width 的决策分开，现行 [P15-B38](goal-cards-base.md#p15-b38) 仍要重新验证粘贴、松键、折行。

P15-E33 的 #376 描述指向 dabdd2 和 05a0db 的旧运行。上表改取 0129ab6 的 4+3+1。后来 ee63faf 加 trial_macos_own_session_stays_visible，#442 的 [52575426157](https://github.com/123oqwe/misc-rs/actions/runs/52575426157) 在 fe3d4e26 的 Mac 原始输出中有五个登记名及两条挑战 ok。看 [run.sh](../../../tools/trial/box/run.sh#L342) 的同隔离正控和跨隔离拒绝。**现行活动卡为九条，《06》§5 仍写八条**。拟把“八条”改为“按当前 cases 的 run 和 os 展开，含同隔离可见正控”，历史按各自版本保留。后来 #487 改脚本，不能把旧结果推为当前全矩阵通过。owner 验收须明确按历史变更头验还是要求同一新头重验，后者需另授权实际试验。

P15-E01 不用 trial 链。逐个解包 #368 的 [52235368427 首次尝试](https://github.com/123oqwe/misc-rs/actions/runs/52235368427/attempts/1) 与 #406 的 [52336826320 首次尝试](https://github.com/123oqwe/misc-rs/actions/runs/52336826320/attempts/1) 的 test 作业，Linux、Mac 四条 PASS，Windows 适用三条 PASS。hidden_exec_passes_program_through 仅前两平台，另三条 hidden_commands_do_not_read_config、hidden_commands_not_in_help、prompt_text_that_looks_like_subcommand_still_chats 逐平台在。不能只下载最后一次只含局部作业的重试包。

## 议题按最新评论取舍

### [#524](https://github.com/123oqwe/misc-rs/issues/524) · open · 2026-12-31T14:14:33Z

批零总验前。#514 已处理 1、2，保留证据。需要独立修复与负例的是编译与 nextest 配置禁跑、守卫自身测试、作用域计数和帮手提前退出。两个“第 9 条”分开，流程意见留档，技术漏洞要验。

- [8254001079](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8254001079) 第 3 条最初复现，只改配置即可令旧测试消失。按后续更正界定四种漏拦。
- [8254110782](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8254110782) 第 1、2 条已在 #514 处理。保留外层 impl 归属以及 100/101 行分界的原始验证。
- [8254413299](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8254413299) 第 3 条由 L4 收口。按删除测试项、关闭 harness 等配置路径检查测试集合确实未缩小，同时保留合法配置变化。
- [8254466016](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8254466016) 第 4 条拆开 dropped、crash、sleep 和放行、拦截两侧，保留每条原断言，单项失败不能盖掉其余。
- [8255085087](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8255085087) 第 5 条接收 #503 第 34 条。精确断言 test condition added，旧测保护与标签照规执行。
- [8255630569](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8255630569) 第 6 条区分外层 cfg 中连字符和下划线，合法的两个条件不能因为归一化相互抢占。
- [8255630843](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8255630843) 第 7 条单独查同标签新 cfg 伙伴，不能把旧函数较小的上限套给未超新规的另一函数。
- [8255631130](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8255631130) 第 8 条在改坏 _scope_key 的 mod 分量时要求独立样本点名失败，原 73 条通过不足以证明。
- [8255948208](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8255948208) 第 9 条之一是实现后重排测试的流程意见。保留既有提交，未来新增项进首测或独立测试提交。
- [8256315556](https://github.com/123oqwe/misc-rs/issues/524#issuecomment-8256315556) 第 9 条之二是老帮手在断言前提前返回的漏拦。Rust 与 Python 都验，断言后返回和不含断言帮手作合法对照。

### [#503](https://github.com/123oqwe/misc-rs/issues/503) · open · 2026-12-31T14:29:08Z

按最后更正，#521 已关未合，列明不改的误拦走原审批。33、34 归 #524，待同收尾并核甲类关闭，不复活被撤项。

- [8252535188](https://github.com/123oqwe/misc-rs/issues/503#issuecomment-8252535188) 第 6 条按 CI 实际 Linux gnu 环境更正，不改。
- [8254953762](https://github.com/123oqwe/misc-rs/issues/503#issuecomment-8254953762) 第 15、16 条维持现规，不接受额外放行。
- [8255622893](https://github.com/123oqwe/misc-rs/issues/503#issuecomment-8255622893) 第 23 条搬类、改名可能改变执行顺序，不改保护，走现有审批。
- [8256712470](https://github.com/123oqwe/misc-rs/issues/503#issuecomment-8256712470) 第 7、9、19、29、32 条不改，#521 关闭未合。33 的条件字符串漏拦与 34 的精确断言移入 #524，不能重复派。

### [#413](https://github.com/123oqwe/misc-rs/issues/413) · open · 2026-12-31T10:35:23Z

2A 前单列。#499 自动关闭后重开，#512 未合，不能用作主干能力。若 owner 将具体验收前移，以新记录为准。

- [8251544225](https://github.com/123oqwe/misc-rs/issues/413#issuecomment-8251544225) #499 的自动关闭无效，实际修复 #512 还未合。

### [#399](https://github.com/123oqwe/misc-rs/issues/399) · closed · 2026-12-30T13:25:43Z

已关闭。各系统加总、每晚清单与结论文件须从候选证据查，关单不足以替代。

- [8163002874](https://github.com/123oqwe/misc-rs/issues/399#issuecomment-8163002874) verdicts 文件头须绑定候选提交，逐条保留需复核项，不用另一版本报告填空。
