# 一期证据表

基线：`main` 的 `908cd14`（2026-12-22）。最初由脚本生成，脚本没进仓库，现在要改就直接改这份。

“证据”只算三种：测试文件在仓库里、那次提交进了 `main`、`main` 上 `908cd14` 那遍 CI 是绿的（GitHub 上 2026-12-22 16:07 UTC 那遍 `ci`，结论 success）。脚本只查文件和提交在不在，没有重跑测试。

## 1 需求 R1-1 到 R1-17

| 需求 | 内容 | 认领的卡 | 测试 | 合入的 PR | 结论 |
|---|---|---|---|---|---|
| R1-1 | 命令行里用真模型和 4 个工具做完一件任务。 | P1-X04、P1-X12 | `agent-cli/a1_finish_task.rs`、`agent-cli/nightly_workflow.rs` | #147、#176 | 有证据 |
| R1-2 | 先落盘再动手。任何时刻被杀，恢复后已开始的调用不重跑，已开始没结果的记“结果不明”。 | P1-X02、P1-X08、P1-K07、P1-K09 | `agent-cli/a5_kill_mid_batch.rs`、`agent-kernel/decide_recover.rs`、`agent-kernel/decide_tool_done.rs`、`agent-runtime/crash_points.rs` | #106、#108、#169、#179 | 有证据 |
| R1-3 | 批准：整批挂起；可退出进程；批准后执行原批且只执行一次；旧批准无效；批准可带修改；执行前再过一遍闸门。 | P1-X06、P1-K05、P1-K06 | `agent-cli/a3_approval_restart.rs`、`agent-kernel/decide_approval.rs`、`agent-kernel/decide_gated.rs`、`agent-kernel/wave.rs` | #103、#109、#177 | 有证据 |
| R1-4 | 停：做完这步再停、立刻停、结束。停了之后不自己重新开始。 | P1-X05、P1-K02、P1-K08 | `agent-cli/a2_stop_resume.rs`、`agent-cli/os_a2_stop_resume.rs`、`agent-kernel/decide_cancel.rs`、`agent-kernel/decide_resume.rs`、`agent-kernel/decide_send.rs` | #100、#107、#178 | 有证据 |
| R1-5 | 预算（步数、花费）用完是暂停，给新的上限（绝对值）能续（3.9、T13）。 | P1-K02 | `agent-kernel/decide_resume.rs`、`agent-kernel/decide_send.rs` | #100 | 有证据 |
| R1-6 | 会话在跑时新消息排队并在提交时落盘。 | P1-K02 | `agent-kernel/decide_resume.rs`、`agent-kernel/decide_send.rs` | #100 | 有证据 |
| R1-7 | 并发：互不冲突的调用并发，冲突的串行。 | P1-X07、P1-K05 | `agent-cli/a4_parallel_reads_one_file.rs`、`agent-kernel/decide_gated.rs`、`agent-kernel/wave.rs` | #103、#180 | 有证据 |
| R1-8 | 压缩只在调模型前；可设成不压缩；用量带已用量和窗口大小。 | P1-K03、P1-K04 | `agent-kernel/decide_model.rs`、`agent-kernel/decide_prepared.rs` | #102、#104 | 有证据 |
| R1-9 | 扩展：6 个 Rust 接口（其中 Extension 有 4 个钩子点）；本地 MCP 服务直接当工具。跨进程钩子不做。 | P1-X09、P1-K10、P1-S08、P1-S09、P1-S12 | `agent-cli/a6_mcp_and_extension.rs`、`agent-kernel/decide_custom.rs`、`agent-std/ext_instructions.rs`、`agent-std/ext_skills.rs`、`agent-std/std_register.rs` | #91、#111、#112、#121、#182 | 有证据 |
| R1-10 | 名字表、分层配置、层分可信和不可信、`openagent list`。 | P1-R01、P1-S04、P1-S05、P1-S12 | `agent-runtime/registry.rs`、`agent-std/config_prompts.rs`、`agent-std/config_skills.rs`、`agent-std/std_register.rs` | #12、#54、#79、#121 | 有证据 |
| R1-11 | 权限档按工具和路径；“要问”时停下等批准还是直接拒绝，由权限档的 `ask` 键定，默认停下（G6）。 | P1-X06、P1-X09、P1-S03 | `agent-cli/a3_approval_restart.rs`、`agent-cli/a6_mcp_and_extension.rs`、`agent-std/config_profiles.rs` | #30、#177、#182 | 有证据 |
| R1-12 | 两种模型协议；会话中途换模型。 | P1-X10、P1-S02 | `agent-cli/a7_switch_model.rs`、`agent-std/config_models.rs` | #55、#181 | 有证据 |
| R1-13 | 命令行无人值守：`--json`、退出码、按参数批准；另有最小的交互模式。 | P1-X06 | `agent-cli/a3_approval_restart.rs` | #177 | 有证据 |
| R1-14 | 默认不往外发任何东西；断网可测。 | P0-G01、P1-X13 | CI 的 `offline` 作业：断开网络跑全套测试，必过。它只证明测试不靠网络；“默认不外发”测试证明不了，评审时看依赖清单和 `reqwest` 的用法（`docs/04-spec/13-invariants.md` 的 SEC8） | #246、#183 | 断网可测有证据；默认不外发没有自动证据 |
| R1-15 | 结构和内容分开；内容可以是引用、可以失效；截断溢出的全文存 Store。 | P1-K01、P1-K07、P1-K11、P1-K12 | `agent-kernel/decide_tool_done.rs`、`agent-kernel/evolve.rs`、`agent-kernel/status.rs`、`agent-kernel/truncate.rs`、`agent-kernel/view.rs` | #13、#14、#15、#108 | 有证据 |
| R1-16 | 撤回（见第 19 节 N39）。Phase 1、2 没有定时：定时、后台任务、外部事件在 Phase 3 由宿主发一条 `Inbound` 进来，开新的一轮。 | 无 | 无 | 无 | 一期已撤回（N39）。1.5 由 TRG、WAIT 两组条目做，在运行器里，不动内核 |
| R1-17 | 证据：14 条不变量的模拟测试、PRD 5 例、测试向量、旧日志兼容、真杀进程测试、对 pi 的成绩表。 | P1-X01、P1-X03、P1-X11、P1-X12、P1-X13、P1-K13、P1-K14 | `agent-cli/evals_layout.rs`、`agent-cli/nightly_workflow.rs`、`agent-kernel/golden_log.rs`、`agent-kernel/prd_cases.rs`、`agent-kernel/sim.rs`、`agent-kernel/table.rs`、`agent-runtime/prd_safe03.rs` | #129、#134、#135、#142、#147、#163、#183、#246 | 有证据 |

R1-1 用的是真模型，CI 里那条默认不跑（`.github/workflows/nightly.yml` 的 `a1-live` 作业，仓库变量 `NIGHTLY_LIVE` 设成 `true` 才跑）；R1-17 里“对 pi 的成绩表”见第 5 节。这两处的证据是人工触发的运行，不是每个 PR 都有。

## 2 验收 A1 到 A7

| 验收 | 场景 | 测试文件 | 在必过清单里 |
|---|---|---|---|
| A1 | 做完一个任务 | `a1_finish_task.rs` | 在（1 条） |
| A2 | 中途立刻停，再继续，接着做完 | `a2_stop_resume.rs`、`os_a2_stop_resume.rs` | 在（1 条） |
| A3 | 等批准时退出进程，再用参数批准，执行原批且只跑一次 | `a3_approval_restart.rs` | 在（1 条） |
| A4 | 几个读并发，写同一个文件不乱 | `a4_parallel_reads_one_file.rs` | 在（1 条） |
| A5 | 一批跑到一半杀进程，恢复后记“结果不明”，不重跑 | `a5_kill_mid_batch.rs` | 在（1 条） |
| A6 | 现成的本地 MCP 服务能直接用；Rust 写的测试扩展能拦、能注入、重开后状态还在 | `a6_mcp_and_extension.rs` | 在（2 条） |
| A7 | 同一个会话中途换模型，接着做完 | `a7_switch_model.rs` | 在（1 条） |

## 3 不变量 I1 到 I14，和 PRD 五例

| 编号 | 一句话 | 守着它的测试文件 | 卡 |
|---|---|---|---|
| I1 | 没有落盘的 `ToolStarted` 就没有执行 | `agent-kernel/tests/decide_gated.rs`、`agent-kernel/tests/sim.rs` | P1-K14、P1-K05 |
| I2 | 一个调用最多开始一次 | `agent-cli/tests/a3_approval_restart.rs`、`agent-kernel/tests/sim.rs`、`agent-runtime/tests/crash_points.rs` | P1-K14、P1-X02、P1-X06 |
| I3 | 恢复之后，每个已开始没结果的调用恰好一条 `ToolResult{Unknown}`，而且不重跑 | `agent-cli/tests/a5_kill_mid_batch.rs`、`agent-kernel/tests/decide_recover.rs`、`agent-kernel/tests/prd_cases.rs`、`agent-kernel/tests/sim.rs`、`agent-runtime/tests/crash_points.rs` | P1-K14、P1-K09、P1-K13、P1-X02、P1-X08 |
| I4 | 一次批准只生效一次；旧的 `susp_seq` 无效 | `agent-cli/tests/a3_approval_restart.rs`、`agent-kernel/tests/decide_approval.rs`、`agent-kernel/tests/prd_cases.rs`、`agent-kernel/tests/sim.rs` | P1-K14、P1-K06、P1-K13、P1-X06 |
| I5 | 增量折叠的状态 = 从头重放的状态；`decide` 只是（状态、输入、时间）的函数 | `agent-kernel/tests/golden_log.rs`、`agent-kernel/tests/sim.rs` | P1-K14、P1-X01 |
| I6 | 把内容换成占位符，状态不变；状态里不放出错文字 | `agent-kernel/tests/sim.rs` | P1-K14 |
| I7 | 每次调模型的视图 = 上一次的视图加中间新增的内容（压缩那一次除外）。前缀不变，厂商的缓存和 Claude 的思考块才一直有效；例外的几种情况见 `07-std-providers.md#thinking-prefix` | `agent-kernel/tests/sim.rs` | P1-K14 |
| I8 | seq 连续，从 1 起 | `agent-kernel/tests/golden_log.rs`、`agent-kernel/tests/sim.rs` | P1-K14、P1-X01 |
| I9 | 下一次调模型之前，上一条助手消息里的每个调用恰好有一条结果 | `agent-kernel/tests/sim.rs`、`agent-kernel/tests/view.rs` | P1-K14、P1-K11 |
| I10 | 落了 `Suspended` 或 `Ended` 之后、`Resumed` 之前，不发新的 `Prepare`、`CallModel`、`Gate`、`Exec` | `agent-kernel/tests/decide_cancel.rs`、`agent-kernel/tests/decide_model.rs`、`agent-kernel/tests/decide_tool_done.rs`、`agent-kernel/tests/sim.rs` | P1-K14、P1-K08、P1-K04、P1-K07 |
| I11 | `Compacted.upto` 一定是当时的合法切点 | `agent-kernel/tests/decide_prepared.rs`、`agent-kernel/tests/sim.rs` | P1-K14、P1-K03 |
| I12 | 发给模型的视图不以助手消息结尾，也没有“有调用没结果”的助手消息 | `agent-kernel/tests/sim.rs`、`agent-kernel/tests/view.rs` | P1-K14、P1-K11 |
| I13 | 不卡死：没有死锁；只等在途的回报时，设了步数上限就在有限步内停稳；只设花费上限时，每一步都记到正的花费才保证停稳；两个都没设时，停不停取决于模型 | `agent-kernel/tests/sim.rs` | P1-K14 |
| I14 | 会话没 `Ended` 时，每个带用量的回报恰好落一条 `Usage` | `agent-kernel/tests/golden_log.rs`、`agent-kernel/tests/sim.rs`、`agent-kernel/tests/table.rs` | P1-K14、P1-K13、P1-X01 |
| PROOF-02 | 有 `Running` 的调用时恢复，记 `Unknown` 加 `Crashed`，续跑不重发那次 `Exec` | `agent-kernel/tests/prd_cases.rs` | P1-K13 |
| AUTH-07 | 用旧的 seq 批准是 `StaleApproval` | `agent-kernel/tests/prd_cases.rs` | P1-K13 |
| TASK-08 | 停着时来的消息只落 `Inbound`，不发任何事 | `agent-kernel/tests/prd_cases.rs` | P1-K13 |
| 9.4 | 等批准时说“可以”只落 `Inbound`，仍在等批准 | `agent-kernel/tests/prd_cases.rs` | P1-K13 |
| SAFE-03 | 秘密不进日志：钩子 3 在落盘前遮盖 | `agent-runtime/tests/prd_safe03.rs` | P1-X03 |

## 4 后来加的 62 张卡

一期开工时 85 张，现在 147 张，多出 62 张。ChatGPT 写的“新增 41 张、合计 126 张”是 12 月 20 日前后的数，已经过时。

分类只看卡本身：没有 `owns` 又只动测试的算“补测试”；动检查脚本、CI、评测的算“工程质量”；其余算“修缺陷”。

| 卡 | 标题 | 类型 | 对应需求 | issue | PR | 测试 | 挡 1.5 吗 |
|---|---|---|---|---|---|---|---|
| P1-C12 | 给人看的输出转义控制字符 | 修缺陷 | 没填 | #188 | #268 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-C13 | CLI 的 feed、单次运行、交互模式补 10 个测试 | 补测试 | 没填 | #202 | #254、#253、#251 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-C14 | CLI 的参数、打印、run、open、doctor 补 7 项测试 | 补测试 | 没填 | #203 | #248 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-C15 | CLI 的 5 个问题（Lagged 后重订阅、交互时 Ctrl-C、stdin 读错误、doctor 关 MCP、增量丢了正文不全） | 修缺陷 | 没填 | #211 | #296、#278、#274 | 3 个文件 | 不挡，已合入，issue 已关 |
| P1-C16 | openagent 被强杀或终端被关时，工具起的进程不留在后台 | 修缺陷 | 没填 | #213 | #333 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-X14 | 性能报告进 CI，先只报数做基线 | 工程质量 | 没填 | #190、#193 | #252、#236 | 3 个文件 | 不挡，已合入，issue 已关 |
| P1-X15 | CI 门和检查脚本的漏洞，加检查脚本自测 | 工程质量 | 没填 | #194 | #250、#234 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X16 | 评测的有效性和成绩表 | 工程质量 | 没填 | #195 | #247、#243 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X17 | 安装和发版的 8 个测试缺口（含坏包覆盖安装、升级不动数据、只发 CI 绿过的提交） | 补测试 | 没填 | #196 | #260、#259、#237 | 2 个文件 | 不挡，已合入，issue 已关 |
| P1-X18 | 跑道的自测跟上 Cubic（补假 gh、补合并等待的场景、进 CI 的 plan 作业） | 工程质量 | 没填 | #214 | #257 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X19 | 评分器的反例（每题加会判错的样本，修判得太松的评分器） | 工程质量 | 没填 | #215 | #258 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X20 | v0.1.0 留下的会话新版本能接着用 | 工程质量 | 没填 | #217 | #261、#245 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-X21 | 外部项目只用公开接口接进来 | 工程质量 | 没填 | #218 | #262 | 2 个文件 | 不挡，已合入，issue 已关 |
| P1-X22 | 三处测试自己会判错 | 补测试 | 没填 | #219 | #235 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-X23 | CLI 验收测试加严，加一道多步骤带一次失败的 | 补测试 | 没填 | #220 | #240 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-X24 | 第二套评测，12 道有区分度的题 | 工程质量 | 没填 | #232 | #317、#316 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X25 | 补 #205 变异测试缺口的测试（#283/#284/#285，只加测试） | 补测试 | 没填 | #205、#283、#284、#285、#289 | #297 | 4 个文件 | 不挡，已合入，issue 已关 |
| P1-X26 | 补 #205 变异测试：35 条卡死路径改成快速失败 | 补测试 | 没填 | #286 | #303 | 2 个文件 | 不挡，已合入，issue 已关 |
| P1-X27 | 第 1 波 #205 覆盖率盲区：wire.rs 和低覆盖文件补测试 | 补测试 | 没填 | #205、#287 | #305 | 3 个文件 | 不挡，已合入，issue 已关 |
| P1-X28 | 补充变异探测补测试：agent-std provider 和 config 的 83 个缺口 | 补测试 | 没填 | #289、#300 | #308 | 3 个文件 | 不挡，已合入，issue 已关 |
| P1-X29 | 补充变异探测补测试：agent-std provider 的 classify/http/sse 与流/整形缺口 | 补测试 | 没填 | #307、#309 | #313 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-X30 | 补充变异探测补测试：agent-std env/local_exec、tools、compact、config、jsonl_lock 缺口 | 补测试 | 没填 | #310 | #314 | 2 个文件 | 不挡，已合入，issue 已关 |
| P1-X31 | 补充变异探测补测试：agent-std ext 的 48 个缺口 | 补测试 | 没填 | #311 | #315 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-X32 | 四处小修（edit 大小上限、终端显示、存储用量缓存、只读位还原） | 修缺陷 | 没填 | #325 | #334 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X33 | CI 的门补上绕得过去的口子 | 工程质量 | 没填 | #320 | #328 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X34 | 三个会抖的测试改稳，CI 少花机时 | 补测试 | 没填 | #321 | #327 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X35 | 五处加固和两个模型协议的 bug | 修缺陷 | 没填 | #323、#330 | #339 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-X36 | 压缩对真模型跑通，工具名清理，重试等久一点 | 修缺陷 | 没填 | #331 | #337 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X39 | edit 精确找不到时宽松再找一次，只动真正要换的字节 | 修缺陷 | STD4 | 无 | #343 | 改已有的 | 不挡，已合入 |
| P1-X40 | DeepSeek 有一条回答没带思考时，不再把之后的思考全关掉 | 修缺陷 | 没填 | #344 | #346 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X41 | 参数写 null 当没写，路径认开头的 ~ | 修缺陷 | STD2、STD4 | #345 | #347 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-X37 | 评测记下多出来的文件、Pi 的步数和过程记录 | 工程质量 | 没填 | #341 | #348 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-K15 | view() 是平方复杂度，长会话每轮越来越慢 | 修缺陷 | 没填 | #206 | #272 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-K16 | 压缩之后查预算；I13 和 CLI 帮助 | 修缺陷 | 没填 | #226 | #282 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-R12 | 丢掉会话时在途的结果照样落盘；取消不等慢钩子 | 修缺陷 | 没填 | #187 | #269 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-R14 | runtime 补 13 项测试（含 100 个并发输入、同一请求 ID 并发 10 次） | 补测试 | 没填 | #197 | #249、#244、#242 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-R13 | 每个 effect 派发前深拷贝整个日志（先量再改） | 修缺陷 | 没填 | #208 | #275 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-R15 | 同一个运行时里多个会话互不影响的 9 个测试 | 补测试 | 没填 | #216 | #266、#265 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-R16 | 不许在别的项目目录里续跑会话 | 修缺陷 | 没填 | #222 | #298 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-R17 | 工具的 Unknown 说明和 panic 信息也要脱敏 | 修缺陷 | 没填 | #223、#226 | #292 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-R18 | 取消时不丢压缩的用量 | 修缺陷 | 没填 | #227 | #279 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-R19 | 工具名在装配时查全 | 修缺陷 | 没填 | #230 | #299 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-R20 | 一次调模型只读一遍日志，不再每张图重读 | 修缺陷 | 没填 | #193、#231 | #295 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S51 | MCP 调用：服务不读标准输入时，超时和取消都管不住；被丢掉的调用留在 pending 表里 | 修缺陷 | 没填 | #186 | #270 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S55 | 配置、指令、压缩、工具补 14 项测试 | 补测试 | 没填 | #198 | #263、#241 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S63 | MCP 的畸形回复不当成功；长消息不重复扫描 | 修缺陷 | 没填 | #225 | #277 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S64 | 摘要不是正常结束的不算数 | 修缺陷 | 没填 | #228 | #273 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S68 | CLI 正常退出时等 MCP 服务收尾，回服务的请求不再堆任务 | 修缺陷 | 没填 | #324 | #338 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-S69 | 不可信项目里 MCP 从全局目录启动，.git 链接到外面不当只读根 | 修缺陷 | 没填 | #323、#329 | #332 | 2 个文件 | 不挡，已合入，issue 已关 |
| P1-S52 | 会话日志能写进读不回来的行：工具参数嵌套过深后会话再也打不开 | 修缺陷 | 没填 | #189 | #276 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S53 | 内容块：并发 put_blob 时额度管不住；越存越慢；同长的损坏块重存不能恢复 | 修缺陷 | 没填 | #190 | #267 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S57 | 存储和本机环境补 7 项测试 | 补测试 | 没填 | #200 | #239 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S58 | Env 契约测试，同一组用例跑 MemEnv 和 LocalEnv | 补测试 | 没填 | #201 | #238 | 2 个文件 | 不挡，已合入，issue 已关 |
| P1-S54 | 列会话只读第一行；日志文件名和会话 ID 要一致 | 修缺陷 | 没填 | #207 | #280 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S59 | exec 等待循环的 4 个竞争、输出背压、多字节字符被切开 | 修缺陷 | 没填 | #209 | #290 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-S60 | Windows 上的 2 个问题（只读位连带硬链接、长路径的 skill 被跳过） | 修缺陷 | 没填 | #210 | #291 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-S61 | 存储先 flush 再 sync，写失败不能当成功 | 修缺陷 | 没填 | #221 | #293 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-S66 | 命令退出以后的收尾有总上限，采集尾部改用环形缓冲 | 修缺陷 | 没填 | #213、#322 | #335 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-S67 | Windows 长路径在根目录判断和权限规则里一致 | 修缺陷 | 没填 | #213、#322、#323 | #336 | 1 个文件 | 不挡，已合入，issue 已关 |
| P1-S56 | provider 补 14 项测试 | 补测试 | 没填 | #199 | #256、#255 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S62 | 截断的工具调用不执行；流解析只收一个候选 | 修缺陷 | 没填 | #224 | #281 | 改已有的 | 不挡，已合入，issue 已关 |
| P1-S65 | SSE 先交完整的帧再报错 | 修缺陷 | 没填 | #229 | #294 | 改已有的 | 不挡，已合入，issue 已关 |

合计：修缺陷 33 张、工程质量 10 张、补测试 19 张。

还开着的 issue 只有 #212（故意往后放的测试）和 #342（系统提示词让模型绕路）。#212 不挡；#342 并进 1.5 的提示词条目 BASE-13，修好思考开关以后重测过一轮，数在第 5 节最后一行。

## 5 历史成绩怎么写

| 哪次 | 成绩 | 评分标准 | 能说明什么 |
|---|---|---|---|
| v0.1.0，`d0aac52`，2026-12-19，[夜间作业 50562958419](https://github.com/123oqwe/openagent/actions/runs/50562958419) | openagent 60/60，pi 60/60（20 题各 3 次） | 旧评分器，#195、#215 改之前 | 只说明两边都过了当时的评分器。那时写错的答案也可能判过，不能当能力证明 |
| v0.1.1，`cc42177`，2026-12-22，[手动作业 51043808744](https://github.com/123oqwe/openagent/actions/runs/51043808744) | 12 道场景题：openagent 12/12，pi 11/11（`multi-turn-constraint` 那题 pi 没有可比的结果） | 改好以后的评分器（#195、#215、#232） | 每题只跑 1 次，说明这条路跑得通，看不出两边谁强。openagent 平均每题 5.0 次模型调用、0.0014 美元 |
| `908cd14`，2026-12-22，[手动作业 51168224772](https://github.com/123oqwe/openagent/actions/runs/51168224772)（前两次 51105141374、51108193497 停在缺密钥，没有跑） | 12 道场景题：openagent **11/12**，pi 11/11（`multi-turn-constraint` 那题 pi 没有可比的结果）。没过的是 `missing-input`：结果写进了 `input/`，该写的地方没有 | 同上 | 每题 1 次。openagent 平均每题 5.1 次模型调用、0.0014 美元 |
| 同一份代码，2026-12-22，[手动作业 51171377008](https://github.com/123oqwe/openagent/actions/runs/51171377008) | 只跑 openagent：`merge-config` 10/10，平均 6.9 次调用，10 次以上的 2 遍；`missing-input` 9/10 | 同上 | #342 的问题还在：定的线是平均不超过 6 次、10 次以上最多 1 遍。归 1.5 的 BASE-13 |

之后重跑的成绩要另写一行：提交号、评分器提交号、模型、每题次数、花费。旧的几行不改。

## 6 点名要核的 14 个 issue

材料里当“待办”或“开工前要核”的 14 个，现在全关了。1.5 不重复立项，只核两件事：修的 PR 合了没有，当时加的测试现在还在不在。测试名从各 PR 的改动里取，再到 `908cd14` 的副本里逐个找。

| issue | 修它的 PR | 当时加的测试 | 现在还在 | 举两个例子 |
|---|---|---|---|---|
| #187 | #269 | 2 个（含测试里的小函数） | 2 个 | `dropped_session_keeps_in_flight_tool`、`abort_not_blocked_by_slow_on_event` |
| #192 | 三波测试和修复的总表，自己没有 PR | 见第 4 节那 62 张卡 | — | 子项全关了 |
| #197 | #242、#244、#249 | 18 个（含测试里的小函数） | 18 个 | `custom_events_restore_per_owner_across_reopens`、`hundred_concurrent_sends_each_logged_once` |
| #204 | #264 | 只改文档，13 处 | — | 逐条去处见《05》第 3 节 |
| #216 | #265、#266 | 15 个（含测试里的小函数） | 15 个 | `iso08_reopen_resend_same_request_no_rerun`、`iso07_same_call_id_results_not_mixed` |
| #217 | #245、#261 | 8 个（含测试里的小函数） | 8 个 | `completed_resumes_with_old_tool_result`、`compacted_keeps_summary_not_old_text` |
| #218 | #262 | 8 个（含测试里的小函数） | 8 个 | `guard_sentence_reaches_next_request`、`guard_tally_continues_after_reopen` |
| #221 | #293 | 3 个（含测试里的小函数） | 3 个 | `blob_write_failure_is_not_published`、`log_write_failure_is_not_success` |
| #222 | #298 | 7 个（含测试里的小函数） | 7 个 | `resume_from_another_dir_leaves_the_log_untouched`、`resume_through_a_symlinked_project_dir` |
| #223 | #292 | 1 个（含测试里的小函数） | 1 个 | `unknown_and_panic_text_is_redacted` |
| #224 | #281 | 8 个（含测试里的小函数） | 8 个 | `second_candidate_is_an_error`、`tool_args_zero_fragments` |
| #225 | #277 | 5 个（含测试里的小函数） | 5 个 | `malformed_reply_waits_until_timeout`、`result_and_error_do_not_settle` |
| #226 | #282 | 2 个（含测试里的小函数） | 2 个 | `compaction_cost_reaching_the_limit_stops`、`past_cost_given` |
| #229 | #294 | 6 个（含测试里的小函数） | 6 个 | `failed_attempt_usage_is_neither_lost_nor_doubled`、`delta_kept_when_stream_breaks_in_the_same_chunk` |

结论：13 个有自己的 PR，都合了，加过的测试一个没少；`main` 上那遍 CI 全绿。会话隔离（#216）、写入可靠（#221）、旧日志（#217）、预算（#226）都在里面，没有哪一块要先停下来等。评分器（#195、#215）另见第 4 节。
