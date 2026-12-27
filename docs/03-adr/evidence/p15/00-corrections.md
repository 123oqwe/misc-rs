# 核对（2026-12-22）

独立核对八份资料，只查错。抽了 63 条，都是对设计影响大的：confirmed 54、misread 5、not_found 0、page_gone 4。

- 做法：重新打开原网址，逐字找原句，再读前后文。
- 另外用脚本把八份资料引用的网页重下了一遍，查引文在不在页上。没发现编造的引文；脚本没对上的那些我手工查了，都在页上或已搬家。这只证明“句子在”，没进下表的条目，我没逐条判断结论是否准确。
- misread 的已在原文件那一条后面补了“【核对更正】”。page_gone 的没改原文件，新网址写在下表。
- 建议的去留按“只做 Phase 1.5”判断。标“要定”的是取舍，不是事实问题。

| 题目 | 事实 | 网址 | 判定 | 更正或补充 |
|---|---|---|---|---|
| openclaw-run F07 | 重启会打断正在跑的 agent；下次启动给每个被打断的会话发一条消息让它检查现状后继续；不重放步骤，但可能重做已完成的动作 | https://docs.openclaw.ai/gateway/restart-recovery | confirmed | “每个会话发一条消息继续”在同页，原文是可能重复已完成的动作。 |
| openclaw-run F23 | 开始时间晚了超过三小时的运行，结果不投递 | https://docs.openclaw.ai/automation/cron-jobs/managing-jobs | confirmed | — |
| openclaw-run F32 | 崩溃时投递前的定时 agent 轮自动重试一次，第一次的工具动作可能发生两次 | https://docs.openclaw.ai/automation/cron-jobs/how-it-works | confirmed | 同一张表还写：命令、脚本或可能已开始投递的不重试（F33）。 |
| openclaw-run F80 | 网关自动更新默认关闭 | https://docs.openclaw.ai/install/updating/automatic-updates | confirmed | 只限网关；同页写无头节点默认会自动更新。 |
| openclaw-run F94 | 上条根因（协作者复现）：CLI 自己打开网关持有租约的库，触发整库 integrity_check 拖到超时 | https://github.com/openclaw/openclaw/issues/204338 | confirmed | 同一评论说 main 已修，随 2026.11.10-beta.3 发布；2026.11.7 及更早稳定版仍有。 |
| openclaw-run F104 | 升级后坏：迁到 SQLite 时 45 个定时任务丢了 44 个，无告警无备份 | https://github.com/openclaw/openclaw/issues/90072 | confirmed | 这是首位报告者的说法。同一 issue 里另外几位用户的旧 jobs.json 完好，只是没导入（F105）。对外引用时写“没导入新库、任务从调度器消失”，别写成数据都被删了。 |
| openclaw-run F118 | 维护者：当时落地的加固没有解决 F101 报告的第二打开者损坏路径 | https://github.com/openclaw/openclaw/issues/101290 | confirmed | 网页版折叠了这条，用 GitHub API 读到：2026-07-12，vincentkoc（MEMBER）。 |
| openclaw-agent A12 | 限额只按发起会话算，没有全局总上限（官方 Limitations） | https://docs.openclaw.ai/tools/subagents/operations.md | confirmed | — |
| openclaw-agent A19 | 送不出去的结果保留、7 天后停止自动投递并发失败通知 | https://docs.openclaw.ai/tools/subagents/operations.md | confirmed | — |
| openclaw-agent A20 | 优雅关机后子任务续跑；崩溃/SIGKILL 不续跑 | https://docs.openclaw.ai/tools/subagents/operations.md | confirmed | 和 OpenClaw 另一页说法不一致，见“矛盾”10。 |
| openclaw-agent E21 | 漏洞：Allow Always 存成只按路径，换参数也放行（修于 2026.8.1） | https://github.com/openclaw/openclaw/security/advisories/GHSA-74gc-hg2m-79p9 | confirmed | — |
| openclaw-agent E27 | issue（open）：子 agent/定时任务里审批卡发不出，实测 71/71 被秒取消 | https://github.com/openclaw/openclaw/issues/163794 | confirmed | 用户实测数字，不是官方统计。 |
| openclaw-agent E29 | issue（open，2026-12-10）：子结果投递超时一次后丢失 | https://github.com/openclaw/openclaw/issues/217580 | misread | 不是“超时一次就丢”。原文是两步：直接通知超时一次、不重试；转成的排队输入又在下次重启时被取消（Queued input sender has no current human principal）。结果仍在子会话记录里，报告者要求的修法正是从子记录补投。所以它支持 R3 的“从子日志补投”，但不能当作“内存队列会丢”的证据。 |
| openclaw-agent M6 | 一轮里出现网络内容后，该轮之后写的都算 untrusted | https://docs.openclaw.ai/concepts/memory-architecture.md | confirmed | 只管这一轮的剩余部分，下一条消息重新算。 |
| openclaw-agent M17 | 2026-12-17 合入：撤掉按文件的记忆隔离，原因是它要第二套资源身份账本并引出回归 | https://github.com/openclaw/openclaw/pull/225963 | confirmed | — |
| workflow 5 | 恢复按启动顺序匹配：第一个 prompt 变了的 agent 和它之后的全部重跑，即使已完成 | https://code.claude.com/docs/en/workflows | confirmed | — |
| workflow 8 | 超过 25 个 agent 或预计超 150 万 token 时只警告，不暂停不限制 | https://code.claude.com/docs/en/workflows | confirmed | — |
| workflow 24 | 坑：子 agent 的工具调用不返回就永远 running，没有超时（用户报告，未关） | https://github.com/anthropics/claude-code/issues/115031 | confirmed | 单个用户报告。 |
| workflow 82 | 坑：SQLite 驱动到认领 UPDATE 才开事务，计数在 autocommit 里，并发上限被突破（已修） | https://github.com/dbos-inc/dbos-transact-py/issues/940 | confirmed | — |
| workflow 85 | Inngest：waitForEvent 只看开始监听之后的事件，早到的不会唤醒 | https://www.inngest.com/docs-markdown/durable-execution/primitives/step-waitforevent | confirmed | — |
| workflow 87 | 恢复时用当前代码，按步骤 ID 复用结果 | https://www.inngest.com/docs-markdown/guides-and-advanced/versioning | page_gone | 原网址 404。原句在新网址：https://www.inngest.com/docs-markdown/durable-execution/guides-and-advanced/versioning 。结论不变。 |
| workflow 89 | 单机 inngest start：队列和运行状态用内嵌 Redis 兼容库，持久化在 SQLite | https://www.inngest.com/docs-markdown/self-host-inngest | page_gone | 原网址 404。原句在新网址：https://www.inngest.com/docs-markdown/platform-and-operations/self-host-inngest 。新页还写明队列和状态快照只是定期（含关机时）写进 SQLite，所以崩溃可能丢最近一段。 |
| workflow 101 | 早到的信号保留，睡下时立刻醒；一个 key 只用一次 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/durable/README.md | confirmed | — |
| models 1 | Anthropic：thinking 块和它之前的 system、tools、全部消息绑定，改了任何一个就可能 400 | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking | confirmed | 可用 prefix_mismatch_behavior 选“报 400”还是“丢掉失效的块”。 |
| models 33 | Anthropic：结果可检查时，最省的做法是先低 effort 跑全部、只把失败的用高 effort 重跑（同一模型）。页面表格：低+重跑高约 97%、$0.17；全部高 95.3%、$0.29 | https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence | misread | 数字对，但 Q5 答案里的“官方实测”不对。原文是 Anthropic 用 Opus 5.5 各档 effort 已有的跑分逐题算出来的（computed this policy task by task），没有真的按“先低后高”跑一遍；失败由基准自带的测试判定；页面还说这个策略是用来省钱的，别指望提分。 |
| models 48 | OpenAI：新旗舰模型在前缀改动后会丢掉后面的 reasoning item | https://developers.openai.com/api/docs/guides/prompt-caching/keep-prefix-unchanged | page_gone | 原网址 404。原句在新网址：https://developers.openai.com/api/docs/guides/keep-prefix-unchanged.md 。结论不变。 |
| models 61 | OpenAI：Priority 在 2026-08-30 前后改名 Fast mode（原文日期见引文） | https://developers.openai.com/api/docs/guides/priority-processing | misread | 日期写错：原文是 2026-07-30（July 30, 2026）改名，不是 2026-08-30 前后。 |
| models 92 | Claude Code：过载、不可用等才换备用模型；限流、传输错误、认证和请求大小错误、组织策略拒绝留在当前模型 | https://code.claude.com/docs/en/model-config | misread | 漏了例外：同一段写，如果是 LLM 网关自己返回 400/401/402/403，Claude Code 也可以换到备用模型。“留在当前模型”只适用于 Anthropic API 直接返回的认证和请求大小错误。 |
| models 119 | 论文：编码任务先小模型、不行再大模型：SWE-bench Verified 上 GPU 小时最多省 16.4%（全部任务口径） | https://arxiv.org/abs/2611.24324 | confirmed | — |
| models 147 | Claude Code：备用模型只用当轮，链最多三个 | https://code.claude.com/docs/en/model-config | confirmed | 是“当轮”，不是“这一次调用”，见“矛盾”5。 |
| models 160 | OpenAI：中途换工具集：用 additional_tools 条目追加，不改 tools 参数 | https://developers.openai.com/api/docs/guides/prompt-caching/keep-prefix-unchanged | page_gone | 原网址 404。原句在新网址：https://developers.openai.com/api/docs/guides/keep-prefix-unchanged.md 。结论不变。 |
| models 161 | Claude Code：认证和请求大小错误不触发换模型 | https://code.claude.com/docs/en/model-config | misread | 漏了限定：原文是 errors from the Anthropic API。网关自己返回的 400/401/402/403 可以触发换模型。 |
| sandbox 13 | Codex Linux 现在文件系统限制必须用 bubblewrap，旧的 Landlock 路径对这类策略直接拒绝（因为隔不住 Unix socket）。 | https://github.com/openai/codex/blob/main/codex-rs/linux-sandbox/README.md | confirmed | — |
| sandbox 47 | Claude Code 默认在沙箱不可用时照样无沙箱运行。 | https://code.claude.com/docs/en/sandbox-setup.md | confirmed | — |
| sandbox 58 | 自研代理是他们几层防护里出问题的那层；成熟原语没出事。 | https://www.anthropic.com/engineering/how-we-contain-claude | confirmed | — |
| sandbox 81 | Claude Code 默认只隐藏一批常见凭证目录；npm、gh、Git over HTTPS、Docker、k8s 凭证仍可读，环境变量和 Keychain 不管。 | https://code.claude.com/docs/en/sandbox-reference.md | confirmed | — |
| sandbox 94 | MCP 规范安全最佳实践要求客户端在沙箱里以最小默认权限执行 server 命令（SHOULD）。 | https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices.md | confirmed | — |
| sandbox 115 | 用户实际点了约 93% 的批准。 | https://www.anthropic.com/engineering/how-we-contain-claude | confirmed | — |
| sandbox 119 | Claude auto mode：整条管线在真实流量误拦 0.4%，真实越权动作漏掉 17%（n=52）。 | https://www.anthropic.com/engineering/claude-code-auto-mode | confirmed | 样本只有 52 条。 |
| memory A1 | Claude 阈值压缩默认 150,000 输入 token 触发 | https://platform.claude.com/docs/en/build-with-claude/compaction-threshold | confirmed | Messages API 上要主动开启（beta），不是默认就压缩；15 万是开启后的默认线。 |
| memory A24 | 论文：违反约束的比例从全文在场的 0% 升到压缩后的 30%（个别模型 59%） | https://arxiv.org/abs/2606.22528 | confirmed | 同一摘要还写：规则留在摘要里时违规仍是 0%。和 A25 结论不同，见“矛盾”9。 |
| memory A25 | 论文：规则多数还留在摘要里，照样被违反——只查“规则在不在”不够 | https://arxiv.org/abs/2611.03223 | confirmed | 和 A24 结论不同，见“矛盾”9。 |
| memory B2 | 失败的命令只给约 10,000 字符首尾节选，没有文件路径 | https://code.claude.com/docs/en/tools-reference | confirmed | — |
| memory F5 | OpenClaw：中日韩整词查不到时改按字面串重试 | https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/session-search.md | confirmed | — |
| memory G1 | FTS5 删除后旧索引项仍在库文件里，可还原原文 | https://sqlite.org/fts5.html | confirmed | 旧索引项留到合并操作清掉为止，不是永远在。 |
| memory G15 | 论文：只删原文约 20% 实例仍可从派生摘要恢复 | https://arxiv.org/abs/2606.10062 | confirmed | — |
| eval-ci F2 | 标准 runner 单价：Linux x64 2核 $0.006/分，arm64 2核 $0.005，slim 1核 $0.002，Windows $0.010，macOS $0.062 | https://docs.github.com/en/billing/reference/actions-runner-pricing | confirmed | 五个单价逐个对过。 |
| eval-ci F5 | 现在的免费额度是“金额”不是固定分钟：Free $12、Pro $18、Team $18、Enterprise $300；artifact Free 500MB / Pro 1GB；缓存每仓库 10GB | https://docs.github.com/en/billing/concepts/product-billing/github-actions | confirmed | — |
| eval-ci F16 | job 级 `if` 跳过算 Success；依赖的 job 失败导致下游跳过时，下游“可能不挡合并” | https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks | confirmed | — |
| eval-ci F20 | merge queue 只给“组织拥有的公开仓库”或“GHEC 组织的私有仓库” | https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue | confirmed | — |
| eval-ci F43 | **workspace 里每个变异默认只跑它所在包的测试**；要跨包抓得用 `--test-workspace=true` 或 `--test-package` | https://mutants.rs/workspaces.html | confirmed | — |
| eval-ci F57 | tokio 暂停时间：要 current_thread；空闲时自动快进；只有 `spawn_blocking` 在跑时才暂缓快进；std 的 Instant 不受影响 | https://docs.rs/tokio/latest/tokio/time/fn.pause.html | confirmed | 页面只点名 spawn_blocking；“只有它”是作者推断，合理。 |
| eval-ci F73 | 一次跑 TB 4.1 的钱：第三方榜单每题每次约 $1.13–$14.56（前 15 名），单题耗时 20 分到 1 小时 22 分 | https://vals.ai/benchmarks/terminal-bench-4-1 | confirmed | 是第三方榜单，用的是 Mini-SWE-agent。 |
| eval-ci F83 | Bugbot 按量计费，平均每次 $1.00–1.50；规则学习也计费；超大 PR 直接跳过 | https://cursor.com/blog/may-2026-bugbot-changes ；https://cursor.com/docs/bugbot.md | confirmed | 2026-05-11 的价格。 |
| eval-ci F86 | Claude Code Review（托管）只给 Team/Enterprise，按 token 从 usage credits 扣，平均 $15–25；每次 push 触发会乘上 push 次数 | https://claude.com/blog/code-review ；https://code.claude.com/docs/en/code-review-costs.md ；code-review.md | confirmed | — |
| protocols F11 | 权限请求只是建议性的：操作由 Agent 自己执行 | https://agentclientprotocol.com/protocol/v1/security.md | confirmed | — |
| protocols F24 | crates.io 上最新是 5.9.0（半年内从 1.0 到 5.9，大版本走得很快），MSRV 1.88 | https://crates.io/api/v1/crates/agent-client-protocol | confirmed | 1.0.0 发布于 2026-06-24，5.9.0 发布于 2026-12-11。 |
| protocols F57 | rmcp 实现 2026-07-28，并兼容 2025-11-25 及更早 | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/README.md | confirmed | — |
| protocols F90 | 重要变化：Cursor 已改名 Grok Build（cursor.com 插件文档 308 跳到 docs.grok.com） | https://grok.com/news/cursor-is-now-grok-build | confirmed | — |
| protocols F93 | Agent Plugins 规范现为 1.1.0 Published | https://agent-plugins.org/llms.txt | confirmed | — |
| protocols F126 | getUpdates 和 webhook 二选一；更新在服务器上最多保留 24 小时 | https://core.telegram.org/bots/api | confirmed | — |
| protocols F159 | rust-embed：release 时嵌进二进制，dev 时从磁盘读 | https://crates.io/crates/rust-embed | confirmed | 网页用 curl 是 404，原句从 crates.io API 读到。 |
| protocols F198 | Codex 的实验性人工命令检查点：审批时没有可用连接就直接拒绝 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/app-server/README.md | confirmed | 实验性功能。 |

## 矛盾

1. **外部执行器（Claude Code、Codex）做不做。** openclaw-agent R7：1.5 不做。protocols A1：用 ACP v1 接，只做 client。
   - 事实上 protocols 站得住：ACP v1 可用，官方 Rust 库带 client 端（F22），Claude、Codex、pi 都有适配器；但三个适配器都有“prompt 永不返回”的未修问题（F26–F28），要自己加超时。R7 的理由来自 OpenClaw 自己的实验性接口，不能推到 ACP。做不做**要定**。
   - 隔离也说反了：R7 按“宿主机无沙箱”，A1 要求放进 Env 沙箱。A1 对：ACP 的权限请求只是建议性的（protocols F11），隔离得由启动它的一方来做。
2. **沙箱用什么。** openclaw-agent R13：只做宿主机和 Docker/Podman，本人会话跑在宿主机。sandbox R1、R3：默认就进沙箱，macOS 用 sandbox-exec，Linux 用 bwrap，不要求 Docker。
   - sandbox 对，有 Codex、Claude Code 的直接证据（sandbox 13、29）。R13 自己也标了“macOS 原生没查，拿不准”。
3. **MCP server 进不进沙箱。** openclaw-agent R13：写明不在沙箱里。sandbox R6、protocols：stdio MCP 默认进沙箱。
   - sandbox 对：MCP 安全最佳实践要求在沙箱里以最小权限运行（SHOULD，sandbox 94）。要连本机服务的，逐个放行。
4. **审批没人答怎么办。** openclaw-agent R14：超时=拒绝。同一份的 R5、protocols A7、sandbox R2：一直挂起。openclaw-run 建议 11 和 workflow A4：每个等待都有截止时间，到点走指定的边。
   - 没有唯一正确答案：Codex 的实验功能是没人连就拒（protocols F198）。**要定**一条。建议：持久挂起，截止时间可配，到点不执行并走 on_timeout。
5. **换到备用模型后管多久。** workflow A9：只管这一次调用。models A5：管当轮。openclaw-agent R8：当轮，限流后再粘 10/30 分钟。
   - models 对：Claude Code 和 OpenClaw 的文档都写“当轮”（models 147、102）。“这一次调用”没有来源，而且一轮里来回换会反复重写缓存。
6. **认证和账单错误换不换模型。** openclaw-agent R8 的“不降级”清单没列它们，依据的 OpenClaw 是会换的（C4）。models A5：默认停下报人，可显式打开。
   - 各家做法不同，两边引用都对。单用户下 models 的默认更稳：key 失效要让人马上看到。
7. **日志能不能删内容。** openclaw-agent R17：真正抹除只能删整份会话日志。memory 建议 9：原地涂抹正文、保留事件号。models A1：不改日志。
   - **要定**。如果允许涂抹，还要加一条：涂抹点之后的 Claude thinking 块要一起作废，否则前缀检查不过（models 1）。
8. **清旧工具结果。** memory 建议 3② 把它当压缩前的常规一步。models A2：只有 Compactor 能改历史，改完要丢掉后面的推理块。
   - models 对。Anthropic 的 context-editing 页写明，客户端改早先的轮次会让后面每一轮的 thinking 块失效，服务端做则不会。
   - 省钱效果也没保证：Anthropic 成本页的实测里，context editing 在短任务上贵 73%，长任务上没变化。
9. **规则留在摘要里还会不会违反。** memory A24 的论文：留着就仍是 0%，把约束钉住能恢复到 0%。A25 的论文：多数违规发生时规则还在，留着规则的压缩后运行，违规仍是全文在场时的两倍以上。
   - 两篇场景不同，都是真的。memory 建议 5 只写了“照样会违反”，没说有相反结果。结论不用改：钉住规则，硬约束放审批和沙箱。
10. **OpenClaw 崩溃后子 agent 续不续跑，它自己的两页不一致。** restart-recovery 页的表写“运行中的子 agent 会继续”，也说崩溃后网关会继续已接受的工作；subagents/operations 页写崩溃或 SIGKILL 后“不续跑”。
    - openclaw-agent A20 引的是后者，更具体，以它为准。别说成“OpenClaw 崩溃后子 agent 都能恢复”。
11. **本地 API 的令牌。** openclaw-agent R15：审批权限单独一种，agent 进程拿不到。protocols A7：启动时生成一个 token 存 0600 文件，CLI 的 Unix socket 只靠文件权限。
    - R15 对。agent 起的命令和用户是同一个系统账号，0600 和 socket 权限都挡不住它，它能自己批自己。要么审批单独一个令牌，要么沙箱同时挡住 token 文件和控制 socket；sandbox 的建议里也没提控制 socket。
12. **“读过不可信内容”的标记管多久。** memory 建议 8 按回合（和 OpenClaw M6 一样）。sandbox R7 按整个会话。
    - 用途不同，可以并存：前者给记忆标来源，后者决定外发要不要人批。内核里要分成两个名字。
13. **父任务结束，子任务怎么办。** openclaw-agent R3：默认不停。Temporal 默认终止子执行（workflow 67）。
    - 是取舍。工作流里建议默认跟着取消，普通子 agent 可以继续，规则写明就行。
14. **入站 webhook。** openclaw-run 建议 9：1.5 不做。protocols A9：先做接口和测试。
    - openclaw-run 对，理由见下节第 1 条。
15. **Cursor 的名字。** protocols F90：2026-11-30 起已改名 Grok Build。sandbox、eval-ci、memory 仍写 Cursor。以 protocols 为准，旧文档网址会跳转。

## 建议里站不住的

**1.5 该砍或该推后的**

1. protocols A9 入站 webhook 的接口、两个验签器和测试：同一条里就写了单机没有公网入口、默认用轮询。没人调用的接口先不写。
2. protocols A5 一次读四种插件清单，各走各的展开规则：没有用户需求支撑。先支持 Agent Plugins 1.1.0 加一种最常用的旧格式。
3. protocols A2 一次做完两代 MCP、三种 OAuth 路径，还预留 tasks 记录：先做 stdio 和手工填凭证。两代兼容由 rmcp 自带（F57），不用自己写。
4. protocols A12 OTel 导出：规范还是 Development（F190），它自己也写日志才是事实来源。推后。
5. models A8 的优先级队列、错峰：单用户先要一个并发上限，加上遵守 retry-after。
6. models A9 给每个任务打数据标签：先做到“备用、摘要、验收模型也受同一份 provider 允许名单约束”就够了。

**没有依据，或和自己的依据冲突的**

7. sandbox R7 要“读过不可信内容”和“接触过私有数据”两个标记都亮才强制人批。它自己引的第 127 条正好说：没有私有数据时，“不可信输入+能改状态”照样不安全。同页后来补了澄清：第二项指任何要紧的系统，不只私有数据。所以 R7 的第二个标记太窄；改外部状态这一类，只看“读过不可信内容”就该问。
8. sandbox R5 让 npm、git、docker 凭证默认可读，说“靠断网兜底”。但 R4 允许放行域名，放行一个能上传的域名，兜底就没了。至少要在放行时提示，或同时把这些凭证设为不可读。
9. sandbox R4 不拆 TLS 可以接受，但要补一条：沙箱里不要放行模型厂商的 API 域名。Anthropic 出过的事就是数据经 api.anthropic.com 用攻击者的 key 传走，他们最后是靠拆包代理修的。
10. memory 建议 3② 把“清旧工具结果”当默认步骤：见矛盾 8。先做“大结果落文件”和摘要，清理等有自己的数据再开。
11. workflow A9 “降级只管这一次调用”：引的几条都没这么说，见矛盾 5。
12. workflow A7 “连续 2 轮指纹相同就停”：没有来源，它自己也写可能很少触发。留轮数、费用、时长三个硬上限就够。
13. workflow A6 按依赖作废（下游 generation+1）：它自己写明没查到现成做法。可以做，但它是全套里风险最高的一块，要先写参考模型对拍，别当成有先例。
14. workflow A1 选数据图不选脚本：没有质量对比数据，它自己标了拿不准。先做它说的那个小实验再定稿。
15. openclaw-run 建议 2 调度状态也用 JSONL：它自己写“这是最没有外部依据的一条”。和 workflow A10 方向一致，可以采用，但要先定好 fsync 和半行处理。
16. openclaw-agent R3 的理由“OpenClaw 的内存队列丢过结果”引错了，见 E29 的更正。建议本身（从子日志推出未投递再补投）站得住。
17. models A7 的 cascade 引“官方实测”，其实是用已有跑分算的，见 models 33 的更正。只能当“值得试”，不能当预期收益。
18. eval-ci 的几条线（5 分钟、15 分钟、30 题左右、每题 5 次）是作者自己定的。都标明了，但写进计划时别当成行业标准。
