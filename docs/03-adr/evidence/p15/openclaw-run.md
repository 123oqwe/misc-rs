# OpenClaw 的“长期跑着干活”这一层（题目代号 openclaw-run）

调查日期 2026-12-22。文档取自 docs.openclaw.ai（网址后加 .md 读纯文本，页面未标日期）；源码固定在 main@0c0391f198c6（2026-12-22 14:10Z）；版本号最大的正式版是 v2026.12.17（2026-12-21 发布）。只读了网页和公开源码，没有安装或运行 OpenClaw，所以下面的行为都是“文档和源码这么写”，不是实测。

两个和题目预设不一样的地方：
1. 题目问的 tasks 账本和 task flow 现在已经删掉了（见 F50、F51）。
2. 心跳不再是单独机制，已并入定时任务（见 F38）。

## 一、事实表

| 编号 | 事实 | 网址 | 原句（逐字） | 日期或版本 | 问题 |
|---|---|---|---|---|---|
| F01 | 一个状态目录同时只允许一个网关；第二个先等再报错 | https://docs.openclaw.ai/gateway/gateway-lock | Only one Gateway can use a state directory at a time. A second one waits, then fails with an error. | 页面未标日期，2026-12-22 打开 | Q1 |
| F02 | 崩溃后由下次启动在确认旧进程消失后接管锁；官方警告不要手删锁文件 | https://docs.openclaw.ai/gateway/gateway-lock | After a crash, the next start takes it over once it can confirm that the old process is gone. | 页面未标日期，2026-12-22 打开 | Q1 |
| F03 | 容器替换场景靠静默超过 90 秒判断旧实例已死，暂停的旧容器恢复后会两个同时跑 | https://docs.openclaw.ai/gateway/gateway-lock | If it resumes later, both run at the same time for a while. | 页面未标日期，2026-12-22 打开 | Q1 |
| F04 | 状态存在一个共享库加每个 agent 一个库里，SQLite 是默认 | https://docs.openclaw.ai/reference/database-schemas | OpenClaw stores control-plane state in one shared state database and agent data in one database per agent. SQLite is the default | 页面未标日期，2026-12-22 打开 | Q1 |
| F05 | 迁移只向前；网关启动原地迁移，通常不备份 | https://docs.openclaw.ai/reference/database-schemas | Gateway startup migrates older SQLite and PostgreSQL stores in place, usually without a backup. | 页面未标日期，2026-12-22 打开 | Q1/Q6 |
| F06 | 启动和自动维护不做全库损坏扫描 | https://docs.openclaw.ai/reference/database-schemas/integrity-and-recovery | Gateway startup, updates, and automatic maintenance do not scan a whole database for corruption. | 页面未标日期，2026-12-22 打开 | Q1/Q6 |
| F07 | 重启会打断正在跑的 agent；下次启动给每个被打断的会话发一条消息让它检查现状后继续；不重放步骤，但可能重做已完成的动作 | https://docs.openclaw.ai/gateway/restart-recovery | The agent does not replay its earlier steps, but it can repeat an action that had already finished. | 页面未标日期，2026-12-22 打开 | Q1 |
| F08 | 五分钟内三次非正常启动触发崩溃环保护，被打断的会话只收到通知、不再续跑 | https://docs.openclaw.ai/gateway/restart-recovery | Three unclean starts within five minutes trip the crash-loop protection. | 页面未标日期，2026-12-22 打开 | Q1 |
| F09 | 待审批项和浏览器连接重启后不恢复 | https://docs.openclaw.ai/gateway/restart-recovery | Pending approvals and browser connections are not restored. | 页面未标日期，2026-12-22 打开 | Q1 |
| F10 | 优雅停机不等长回复或工具调用结束，只给约两秒 | https://docs.openclaw.ai/gateway/restart-recovery | Agents get about two seconds to send what they have, and the transcript is saved. | 页面未标日期，2026-12-22 打开 | Q1 |
| F11 | 主线程五分钟无进展则自杀，让服务管理器重启，阈值不可改 | https://docs.openclaw.ai/gateway/restart-recovery | If the Gateway makes no progress for five minutes, it kills itself so that the service manager can restart it. | 页面未标日期，2026-12-22 打开 | Q1 |
| F12 | 时间写法五种：at（一次，ISO 8601 或相对时间） | https://docs.openclaw.ai/automation/cron-jobs/schedules | \| `at`      \| `--at`             \| One-shot timestamp (ISO 8601 or relative like `20m`)                \| | 页面未标日期，2026-12-22 打开 | Q2 |
| F13 | cron 为 5 或 6 段表达式，可带时区 | https://docs.openclaw.ai/automation/cron-jobs/schedules | 5-field or 6-field cron expression with optional `--tz` | 页面未标日期，2026-12-22 打开 | Q2 |
| F14 | 另有固定间隔 every、on-exit（被监视命令退出）、stream（常驻命令输出行） | https://docs.openclaw.ai/automation/cron-jobs/schedules | Fire from batched lines produced by a supervised long-lived command | 页面未标日期，2026-12-22 打开 | Q2 |
| F15 | 不带时区的时间戳按 UTC；不带 --tz 的 cron 表达式按网关主机时区（两个默认不一致） | https://docs.openclaw.ai/automation/cron-jobs/schedules | Timestamps without a timezone are UTC. Cron expressions without `--tz` use the Gateway host timezone. | 页面未标日期，2026-12-22 打开 | Q2 |
| F16 | 整点类周期表达式默认错开最多 5 分钟，可用 --exact 关掉 | https://docs.openclaw.ai/automation/cron-jobs/schedules | Recurring top-of-hour expressions (minute `0` with a wildcard hour field) are staggered by up to 5 minutes. | 页面未标日期，2026-12-22 打开 | Q2 |
| F17 | 错开量由 job id 的 SHA-256 取模得出，稳定不漂 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/cron/service/jobs-scheduling.ts | const digest = crypto.createHash("sha256").update(jobId).digest(); | main@0c0391f1（提交于 2026-12-22） | Q2 |
| F18 | 任务和运行历史存在共享 SQLite 库里，要求经 CLI 或网关 API 改，不直接改文件 | https://docs.openclaw.ai/automation/cron-jobs/managing-jobs | Jobs and run history live in the shared SQLite state database. Change them through the CLI or Gateway API, not by editing files. | 页面未标日期，2026-12-22 打开 | Q2 |
| F19 | 网关启动时过期的 agent 任务改期而不是立刻跑；可配置跳过漏掉的周期槽 | https://docs.openclaw.ai/automation/cron-jobs/how-it-works | When the Gateway starts, overdue agent jobs are rescheduled instead of run at once. | 页面未标日期，2026-12-22 打开 | Q2 |
| F20 | 源码默认值：错过任务立即最多跑 5 个、其余按 5 秒错开、agent 类再推迟 2 分钟 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/cron/service/timer-constants.ts | export const DEFAULT_STARTUP_DEFERRED_MISSED_AGENT_JOB_DELAY_MS = 2 * 60_000; | main@0c0391f1（提交于 2026-12-22） | Q2 |
| F21 | 源码默认值：单次定时器最长睡 60 秒 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/cron/service/timer-constants.ts | export const MAX_CRON_TIMER_DELAY_MS = 60_000; | main@0c0391f1（提交于 2026-12-22） | Q2 |
| F22 | 源码用墙钟增量减单调钟增量判断时钟跳变（睡眠唤醒、改时间），再触发补跑 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/cron/store/scheduler-actor.worker.ts | const clockJumped = wallDeltaMs - elapsedMonotonicMs > MIN_REFIRE_GAP_MS; | main@0c0391f1（提交于 2026-12-22） | Q2 |
| F23 | 开始时间晚了超过三小时的运行，结果不投递 | https://docs.openclaw.ai/automation/cron-jobs/managing-jobs | If a run starts more than three hours late, its result is not delivered. | 页面未标日期，2026-12-22 打开 | Q2 |
| F24 | 一次性任务对限流、过载、网络、超时、5xx 在 30 秒、60 秒、5 分钟后重试；取消、登录失效、配置错误不重试 | https://docs.openclaw.ai/automation/cron-jobs/managing-jobs | rate limits, overload, network errors, timeouts and server errors retry after 30 seconds, 60 seconds and 5 minutes. | 页面未标日期，2026-12-22 打开 | Q2 |
| F25 | 周期任务连续出错按 30s、1m、5m、15m、60m 退避直到成功 | https://docs.openclaw.ai/automation/cron-jobs/managing-jobs | consecutive execution errors back off (30s, 60s, 5m, 15m, 60m) until the next success. | 页面未标日期，2026-12-22 打开 | Q2 |
| F26 | 投递失败不算执行失败：status 仍 ok，completionStatus 为 failed，退避不变 | https://docs.openclaw.ai/automation/cron-jobs/delivery | A required delivery failure is not an execution failure: the run records `status: "ok"` with `completionStatus: "failed"`, and retry backoff does not change. | 页面未标日期，2026-12-22 打开 | Q2 |
| F27 | 告警不会走刚失败的那条路 | https://docs.openclaw.ai/automation/cron-jobs/delivery | The alert is never sent to the route that just failed. | 页面未标日期，2026-12-22 打开 | Q2 |
| F28 | 同一个未解决的失败最多一天重复一次；不同失败在冷却后（默认 1 小时）可再告警 | https://docs.openclaw.ai/automation/cron-jobs/delivery | The same unresolved failure repeats at most once a day. A different failure can alert again after the cooldown (default 1 hour). | 页面未标日期，2026-12-22 打开 | Q2 |
| F29 | 投递结果不明（Unknown）不重试；重跑可能重做工作或发第二份 | https://docs.openclaw.ai/automation/cron-jobs/delivery | OpenClaw can’t tell whether the message arrived. Look in the destination first. Running the job again can repeat the work or send a second report. | 页面未标日期，2026-12-22 打开 | Q2 |
| F30 | 渠道投递只在确定没到达时重试；部分或含糊的发送不重发 | https://docs.openclaw.ai/automation/cron-jobs/delivery | Channel announcements retry temporary failures only when nothing may have reached the recipient. Partial or ambiguous sends are not repeated. | 页面未标日期，2026-12-22 打开 | Q2 |
| F31 | 可跑在主会话、独立会话、当前会话派生、指定长期会话四种里 | https://docs.openclaw.ai/automation/cron-jobs/payloads | \| Isolated        \| `isolated`          \| Dedicated `cron:<jobId>` | 页面未标日期，2026-12-22 打开 | Q2 |
| F32 | 崩溃时投递前的定时 agent 轮自动重试一次，第一次的工具动作可能发生两次 | https://docs.openclaw.ai/automation/cron-jobs/how-it-works | It gets one automatic retry, one-shots included. Tool actions from the first attempt can happen twice. | 页面未标日期，2026-12-22 打开 | Q1/Q2 |
| F33 | 命令、脚本类或可能已开始投递的运行不重试，标为中断、投递 Unknown | https://docs.openclaw.ai/automation/cron-jobs/how-it-works | It is not retried. History shows it as interrupted with delivery **Unknown**. | 页面未标日期，2026-12-22 打开 | Q2 |
| F34 | 默认并发：最多 8 个，空闲内存至少 1 GiB 时 16 个 | https://docs.openclaw.ai/automation/cron-jobs/how-it-works | Up to eight jobs run at once, or up to 16 if at least 1 GiB of memory is free. | 页面未标日期，2026-12-22 打开 | Q2 |
| F35 | 运行回执表：状态 running/ok/error/skipped/interrupted/superseded，另有投递尝试状态，记录属主 pid 和启动时间 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/state/openclaw-state-schema.sql | delivery_attempt_state TEXT NOT NULL DEFAULT 'unknown' CHECK (delivery_attempt_state IN ('unknown', 'not-started', 'started')), | main@0c0391f1（提交于 2026-12-22） | Q2/Q4 |
| F36 | 同上表的状态约束 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/state/openclaw-state-schema.sql | CHECK (status IN ('running', 'ok', 'error', 'skipped', 'interrupted', 'superseded')), | main@0c0391f1（提交于 2026-12-22） | Q2/Q4 |
| F37 | 定时运行的回执 id 由 (库键, job id, 计划槽时间[, 尝试号]) 确定性生成 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/cron/store/run-request-id.ts | JSON.stringify([storeKey, jobId, scheduledSlotMs, ...(attemptId ? [attemptId] : [])]), | main@0c0391f1（提交于 2026-12-22） | Q2 |
| F38 | 心跳已并入普通定时任务 | https://docs.openclaw.ai/gateway/heartbeat | Periodic check-ins are ordinary [automation jobs](/automation/cron-jobs). | 页面未标日期，2026-12-22 打开 | Q3 |
| F39 | 新装自带一个默认关闭的巡检任务；开启后默认 30 分钟、等 agent 空闲、笔记为空则跳过 | https://docs.openclaw.ai/gateway/heartbeat | A new install has one **Proactive check** job, turned off. | 页面未标日期，2026-12-22 打开 | Q3 |
| F40 | standing orders 是写在工作区 AGENTS.md 里的长期授权文本 | https://docs.openclaw.ai/automation/standing-orders | Put standing orders in `AGENTS.md` in your [agent workspace](/concepts/agent-workspace), which is loaded into every session. | 页面未标日期，2026-12-22 打开 | Q3 |
| F41 | standing orders 定义做什么，定时任务定义何时做 | https://docs.openclaw.ai/automation/standing-orders | Standing orders define **what** the agent is authorized to do. [Automations](/automation/cron-jobs) define **when** it happens. | 页面未标日期，2026-12-22 打开 | Q3 |
| F42 | standing intent 是事件触发的指令，在每次合适的回复前检查，不按钟点调度 | https://docs.openclaw.ai/concepts/standing-intents | OpenClaw saves it and checks it before each eligible reply. It does not schedule work for a clock time. | 页面未标日期，2026-12-22 打开 | Q3 |
| F43 | intent 只用关键词匹配，不用模型 | https://docs.openclaw.ai/concepts/standing-intents | Matching uses keywords only, not a model. | 页面未标日期，2026-12-22 打开 | Q3 |
| F44 | 内部 hooks 是跑在网关进程里的受信代码，不在沙箱 | https://docs.openclaw.ai/automation/hooks | Internal hooks are trusted code, not sandboxed scripts. | 页面未标日期，2026-12-22 打开 | Q3 |
| F45 | hooks 没有超时、自动重试和恰好一次保证 | https://docs.openclaw.ai/automation/hooks | There is no handler timeout, automatic retry, or exactly-once guarantee. A restart can lose work in progress. | 页面未标日期，2026-12-22 打开 | Q3 |
| F46 | 入站 webhook 默认关闭 | https://docs.openclaw.ai/automation/cron-jobs/webhooks | Gateway HTTP hooks are disabled by default. | 页面未标日期，2026-12-22 打开 | Q3 |
| F47 | webhook 返回 200 只表示收下，不表示模型跑完、工具成功或消息送到 | https://docs.openclaw.ai/automation/cron-jobs/webhooks | This means the run was accepted. It does **not** mean the model finished, a tool succeeded, or a message was delivered. | 页面未标日期，2026-12-22 打开 | Q3 |
| F48 | webhook 幂等键结果只记 5 分钟，重启即清，之后重试会跑第二次 | https://docs.openclaw.ai/gateway/config-hooks | Results are remembered for 5 minutes after the run ends. A Gateway restart clears them, so a retry after that can start a second run. | 页面未标日期，2026-12-22 打开 | Q3 |
| F49 | 条件脚本和脚本任务默认以该 agent 的完整工具权限（含 exec）无人值守运行 | https://docs.openclaw.ai/automation/cron-jobs/schedules | Condition-trigger scripts and `script` payloads run unattended by default with the owning agent's **full tool policy, including `exec`**. | 页面未标日期，2026-12-22 打开 | Q2/Q3 |
| F50 | 现在的版本已经没有 Tasks 和 TaskFlow 功能 | https://docs.openclaw.ai/reference/database-schemas/layout | OpenClaw no longer has a Tasks or TaskFlow feature. | 页面未标日期，2026-12-22 打开 | Q4 |
| F51 | 删除理由：Tasks 账本重复了别处已经拥有的执行和完成状态（PR #159179，2026-09-27 合并，+30275/-182793，1613 个文件） | https://github.com/openclaw/openclaw/pull/159179 | The Tasks ledger duplicated execution and completion state already owned elsewhere. | 2026-09-27 合并 | Q4 |
| F52 | 删除前 Tasks 的状态机：queued → running → succeeded/failed/timed_out/cancelled/lost（历史版本文档） | https://github.com/openclaw/openclaw/blob/44f67c2a7d3b1752de4d8998fcc85cab1afbc756/docs/automation/tasks.md | Each task moves through `queued → running → terminal` (succeeded, failed, timed_out, cancelled, or lost). | 删除前父提交 44f67c2a | Q4 |
| F53 | 删除前 TaskFlow：持久化只覆盖记录，不覆盖调用栈和自动调度 | https://github.com/openclaw/openclaw/blob/44f67c2a7d3b1752de4d8998fcc85cab1afbc756/docs/automation/taskflow.md | Durability covers records, not a JavaScript call stack or automatic scheduling. | 删除前父提交 44f67c2a | Q4 |
| F54 | 删除前 TaskFlow：写了等待元数据并不会注册定时器或事件监听 | https://github.com/openclaw/openclaw/blob/44f67c2a7d3b1752de4d8998fcc85cab1afbc756/docs/automation/taskflow.md | Waiting metadata alone does not register a timer or event listener. | 删除前父提交 44f67c2a | Q4 |
| F55 | 现在的多步流程用可选插件 Lobster：在副作用前暂停等审批，恢复时不重跑前面步骤 | https://docs.openclaw.ai/automation/taskflow | Resuming it does not run the earlier steps again. | 页面未标日期，2026-12-22 打开 | Q4 |
| F56 | Lobster 调用超时或发出后失败不重试，因为动作可能已执行 | https://docs.openclaw.ai/automation/taskflow | If a call times out or fails after it was sent, Lobster does not retry it, because the Gateway may already have performed the action. | 页面未标日期，2026-12-22 打开 | Q4 |
| F57 | Workboard 是默认关闭的看板插件 | https://docs.openclaw.ai/plugins/workboard | Workboard is bundled but disabled by default. | 页面未标日期，2026-12-22 打开 | Q4 |
| F58 | Workboard 卡片状态 9 个 | https://docs.openclaw.ai/plugins/workboard | `triage`, `backlog`, `todo`, `scheduled`, `ready`, `running`, `review`, `blocked`, `done` | 页面未标日期，2026-12-22 打开 | Q4 |
| F59 | Workboard 每轮默认最多起 3 个 worker，每个 agent 同时一张活动卡 | https://docs.openclaw.ai/plugins/workboard | Each pass starts **at most 3 workers by default** | 页面未标日期，2026-12-22 打开 | Q4 |
| F60 | Workboard 的验收记录只是证据，从不阻止完成 | https://docs.openclaw.ai/plugins/workboard | Verifications are evidence only. They never block completion, and a `disputed` one leaves a `done` card `done`. | 页面未标日期，2026-12-22 打开 | Q4 |
| F61 | 入站事件先落盘再处理 | https://docs.openclaw.ai/plugins/sdk-channel-plugins/durable-ingress | Save inbound events before you process them, so a crash or restart does not lose messages. | 页面未标日期，2026-12-22 打开 | Q5 |
| F62 | webhook 类渠道：存好才回成功，存失败让平台重投；轮询类：存好才推进游标 | https://docs.openclaw.ai/plugins/sdk-channel-plugins/durable-ingress | Return success only after the event is saved. If saving fails, let the platform retry. | 页面未标日期，2026-12-22 打开 | Q5 |
| F63 | 去重键：主键 (queue_name, event_id) | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/state/openclaw-state-schema.sql | PRIMARY KEY (queue_name, event_id) | main@0c0391f1（提交于 2026-12-22） | Q5 |
| F64 | queue_name 由 [channelId, accountId] 序列化而成 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/channels/message/ingress-queue.ts | const queueName = JSON.stringify([channelId, accountId]); | main@0c0391f1（提交于 2026-12-22） | Q5 |
| F65 | 同一消息可能换新 update_id 重来，Telegram 另查 chat_id:message_id | https://docs.openclaw.ai/plugins/sdk-channel-plugins/durable-ingress | because one message can arrive under a new `update_id`. | 页面未标日期，2026-12-22 打开 | Q5 |
| F66 | 每个对话一条队道，保证顺序 | https://docs.openclaw.ai/plugins/sdk-channel-plugins/durable-ingress | Use one lane per conversation, so its messages run in order. | 页面未标日期，2026-12-22 打开 | Q5 |
| F67 | 副作用之后、标记完成之前停机，事件会重跑、效果重复（至少一次） | https://docs.openclaw.ai/plugins/sdk-channel-plugins/durable-ingress | If the process stops after a side effect but before the event is marked complete, the event runs again and repeats the effect. | 页面未标日期，2026-12-22 打开 | Q5 |
| F68 | 完成和失败记录默认保留 30 天、各最多 20000 条 | https://docs.openclaw.ai/plugins/sdk-channel-plugins/durable-ingress | By default, the queue keeps completed and failed events for 30 days, up to 20,000 of each. | 页面未标日期，2026-12-22 打开 | Q5 |
| F69 | 可重试事件默认最多 8 次且年龄满 24 小时才进死信（两个条件都满足） | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/channels/message/ingress-retry-policy.ts | return attempt >= maxAttempts && now - event.receivedAt >= deadLetterMinAgeMs; | main@0c0391f1（提交于 2026-12-22） | Q5 |
| F70 | 出站也有持久队列；处在“已开始发送”或“发后未知”的条目先向渠道对账 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/infra/outbound/delivery-queue-reconciliation.ts | entry.recoveryState === "send_attempt_started" \|\| entry.recoveryState === "unknown_after_send" | main@0c0391f1（提交于 2026-12-22） | Q5 |
| F71 | 三组检查端点：health 只说明 HTTP 活着，startup 说明启动完，ready 说明能接活 | https://docs.openclaw.ai/gateway/health | \| `/ready`, `/readyz`     \| The Gateway can accept new chats, and the configured channel accounts work. | 页面未标日期，2026-12-22 打开 | Q6 |
| F72 | health 的 ok: true 不代表消息都送到了 | https://docs.openclaw.ai/gateway/health | `ok: true` does not mean that all messages were delivered. | 页面未标日期，2026-12-22 打开 | Q6 |
| F73 | doctor 默认会问后修复，也可能更新旧配置和状态；只读要用 --lint | https://docs.openclaw.ai/cli/doctor | Plain `openclaw doctor` can also update old config and state. Use `--lint` if nothing may change. | 页面未标日期，2026-12-22 打开 | Q6 |
| F74 | 备份可在网关运行时做；不许直接拷 sqlite/wal/shm 文件 | https://docs.openclaw.ai/install/backups | Never copy live `.sqlite`, `-wal`, `-shm`, or `-journal` files as a backup. The copy can be corrupt. | 页面未标日期，2026-12-22 打开 | Q6 |
| F75 | 备份包含凭证和会话历史，需要加密和限权 | https://docs.openclaw.ai/install/backups | Backups contain auth profiles, channel and provider credentials, and session history. | 页面未标日期，2026-12-22 打开 | Q6 |
| F76 | doctor 在 14 天没有成功备份时告警 | https://docs.openclaw.ai/install/backups | `openclaw doctor` warns when no backup succeeded in 14 days | 页面未标日期，2026-12-22 打开 | Q6 |
| F77 | 升级时新版本先对配置和数据的副本做测试，旧网关继续跑 | https://docs.openclaw.ai/gateway/restart-recovery | The new version is tested against a copy of your configuration and data while the old Gateway keeps running. | 页面未标日期，2026-12-22 打开 | Q6 |
| F78 | 只有配置和库结构没变时才能自动回退；否则保留新版本并尝试修复 | https://docs.openclaw.ai/gateway/restart-recovery | If those checks fail, the updater restores the previous version, and the run ends as `rolled-back`. It can do this only when your configuration and database schema did not change. | 页面未标日期，2026-12-22 打开 | Q6 |
| F79 | 恢复整库快照仍是手动步骤；只有升级后没人写过库才自动恢复 | https://docs.openclaw.ai/cli/update/repair-and-recovery | Automatic rollback restores databases only when nothing has written to them since the update started. | 页面未标日期，2026-12-22 打开 | Q6 |
| F80 | 网关自动更新默认关闭 | https://docs.openclaw.ai/install/updating/automatic-updates | Gateway automatic updates are off by default. | 页面未标日期，2026-12-22 打开 | Q6 |
| F81 | 后台服务：macOS 用 launchd、Linux 用 systemd、Windows 用任务计划程序 | https://docs.openclaw.ai/cli/gateway/service | Run the Gateway in the background with launchd (macOS), systemd (Linux), or Task Scheduler (Windows). | 页面未标日期，2026-12-22 打开 | Q6 |
| F82 | OpenClaw 的单元设 TimeoutStopSec=330、KillMode=mixed | https://docs.openclaw.ai/gateway/restart-recovery | OpenClaw's units set `TimeoutStopSec=330` and `KillMode=mixed`. | 页面未标日期，2026-12-22 打开 | Q6 |
| F83 | 引导顺序：先接模型并用一次真实补全验证，再配工作区、网关、服务、渠道等 | https://docs.openclaw.ai/start/onboarding | Onboarding connects an AI model first, verifies it with a real completion, and then configures the workspace, Gateway, Gateway service, channels, agents, and plugins. | 页面未标日期，2026-12-22 打开 | Q7 |
| F84 | 快速开始默认给完整访问权限 | https://docs.openclaw.ai/start/onboarding | **Quick start** records the security acknowledgment, uses full access | 页面未标日期，2026-12-22 打开 | Q7 |
| F85 | 控制台是管理员面（聊天、配置、执行审批），不要暴露公网 | https://docs.openclaw.ai/web/dashboard | The Control UI is an **admin surface** (chat, config, exec approvals). Do not expose it publicly. | 页面未标日期，2026-12-22 打开 | Q7 |
| F86 | 控制台设置页含身份、外观、模型、插件、技能、设备、配置、日志、更新、MCP、会议 | https://docs.openclaw.ai/web/control-ui | [Settings](/web/control-ui/settings): identity, appearance, models, plugins, skills, devices, configuration, logs, updates, MCP, and meetings. | 页面未标日期，2026-12-22 打开 | Q7 |
| F87 | 控制台面板含详情、子 agent、进程、文件、终端、桌面、浏览器 | https://docs.openclaw.ai/web/control-ui | [Panels and docks](/web/control-ui/panels): Details, Subagents, Processes, Files, Ask OpenClaw, the Home dock, the operator terminal, desktop, and the browser panel. | 页面未标日期，2026-12-22 打开 | Q7 |
| F88 | 控制台有系统健康通知（插件失败、渠道不可用、过载、磁盘不足等） | https://docs.openclaw.ai/web/control-ui | Admins can open **Notifications → System** to see problems with the running Gateway, | 页面未标日期，2026-12-22 打开 | Q7 |
| F89 | 漏跑一：常规 tick 上存的下次时间陈旧时，漏掉的槽被静默丢弃 | https://github.com/openclaw/openclaw/issues/179927 | the missed run is silently dropped on ordinary scheduler ticks | 2026-10-21 开，10-27 关 | Q8 |
| F90 | 漏跑二（槽钉死）：停机取消的槽留下终态回执，重启后同一确定性 id 被判 already-requested，任务永远不再跑且无日志 | https://github.com/openclaw/openclaw/issues/171896 | every scheduler tick re-requests the same deterministic slot receipt id | 2026-10-14 开并关 | Q8 |
| F91 | 上条修复：终态回执且等于 nextRunAtMs 的槽视为已消费，重算下一次（PR #171988） | https://github.com/openclaw/openclaw/pull/171988 | treats a scheduled slot whose existing receipt is terminal and equals the job's `nextRunAtMs` as consumed | 2026-10-14 合并 | Q8 |
| F92 | 启动补跑把命令任务内联串行执行，定时器没装上，一个长任务卡住整个调度器 | https://github.com/openclaw/openclaw/issues/170117 | The scheduler's timer is only armed after that batch finishes. | 2026-10-12 开并关 | Q8 |
| F93 | 重复投递：CLI 发送成功但进程不退出，超时后被自动重试，同一条发了两次 | https://github.com/openclaw/openclaw/issues/204338 | The retry delivered the same text again | 2026-11-24 开并关 | Q8 |
| F94 | 上条根因（协作者复现）：CLI 自己打开网关持有租约的库，触发整库 integrity_check 拖到超时 | https://github.com/openclaw/openclaw/issues/204338 | Because the running Gateway holds the live lease, the open runs a full `integrity_check` of the whole file | 2026-11-24 评论 | Q8 |
| F95 | 时区：报告者称重启补跑按 UTC 算、忽略任务 tz，任务提前触发（根因为报告者推测） | https://github.com/openclaw/openclaw/issues/61028 | The per-job `tz` field is respected during normal scheduled execution | 2026-04-04 开，04-25 关 | Q8 |
| F96 | 上条处理：维护者称补跑现在走共享的、按任务 tz 计算的调度函数 | https://github.com/openclaw/openclaw/issues/61028 | The restart catch-up path now uses the shared cron schedule helpers for previous/next run calculation | 2026-04-25 评论 | Q8 |
| F97 | 时区/编辑：改表达式或时区后 nextRunAtMs 不重算 | https://github.com/openclaw/openclaw/issues/27996 | `state.nextRunAtMs` remained pinned to an unexpected date | 2026-02-26 开，04-27 关 | Q8 |
| F98 | 卡死：8 个监控任务卡在 running 12.7 小时，只能靠重启清掉 | https://github.com/openclaw/openclaw/issues/155347 | stayed wedged for **12.7 hours** and were only cleared by a gateway restart | 2026-09-22 开，09-27 关 | Q8 |
| F99 | 上条根因（用户读源码分析，非维护者结论）：等待唤醒队列没有上界，截止时间还被移除 | https://github.com/openclaw/openclaw/issues/155347 | the run's wait on the wake queue has no upper bound | 2026-09-22 评论 | Q8 |
| F100 | 卡死：重启后 runningAtMs 残留，任务一直 already-running | https://github.com/openclaw/openclaw/issues/44920 | persists in `~/.openclaw/cron/jobs.json` across both SIGUSR1 and full stop/start | 2026-03-13 开，04-24 关 | Q8 |
| F101 | 状态文件坏：网关运行时 CLI 健康检查命令导致 state DB 报 malformed；原生 SQLite 对照不复现 | https://github.com/openclaw/openclaw/issues/101290 | vanilla-SQLite control experiment does not reproduce the failure | 2026-07-07 开，08-16 关 | Q8 |
| F102 | 状态文件坏（仍开着）：网关写着时 WAL 被删重建，之后重启循环 35 小时共 8190 次 | https://github.com/openclaw/openclaw/issues/222470 | the Gateway restart-looped for 35 hours (8,190 restarts) until the database was salvaged by hand | 2026-12-14 开，未关 | Q8 |
| F103 | 状态文件坏（今天刚开）：Docker Desktop 绑定挂载的文件系统类型没被识别，仍用 WAL，库损坏 | https://github.com/openclaw/openclaw/issues/229992 | so the cross-VM rollback-journal policy is skipped | 2026-12-22 开，未关 | Q8 |
| F104 | 升级后坏：迁到 SQLite 时 45 个定时任务丢了 44 个，无告警无备份 | https://github.com/openclaw/openclaw/issues/90072 | silently wiped 44 of 45 cron jobs during the SQLite migration | 2026-06-04 开，06-05 关 | Q8 |
| F105 | 上条现象（另一用户）：旧 jobs.json 完好，只是从没被导入新库 | https://github.com/openclaw/openclaw/issues/90072 | the scheduler just never imported it into the new SQLite store | 2026-06-05 评论 | Q8 |
| F106 | 升级后坏：新版还没验证就做不可逆迁移，回退的旧版打不开数据 | https://github.com/openclaw/openclaw/issues/157846 | migrates the state database (15 -> 18) and all per-agent databases (-> 23) before verifying the new build can serve | 2026-09-25 开，09-26 关 | Q8 |
| F107 | 上条修复：迁移前给每个库做快照，候选版本从未服务过就恢复（PR #158163） | https://github.com/openclaw/openclaw/issues/157846 | every database is snapshotted before migrations into the update's backup directory | 2026-09-25 评论 | Q8 |
| F108 | 锁误判（仍开着）：Windows 上短命 CLI 把活着的网关判为已死并回收锁文件 | https://github.com/openclaw/openclaw/issues/174895 | a short-lived `openclaw` CLI process in the same PID namespace classifies a **live** Gateway state owner as stale | 2026-10-17 开，未关 | Q8 |
| E1 | Rust 标准库 1.89.0 起有 File::try_lock，Unix 上用 flock，Windows 上用 LockFileEx；文件（及其复制出的句柄）关闭即释放 | https://doc.rust-lang.org/std/fs/struct.File.html#method.try_lock | This function currently corresponds to the flock function on Unix with the LOCK_EX and LOCK_NB flags | 页面为 1.100.1（2026-11-25）版文档，2026-12-22 打开 | Q1 |
| E2 | SQLite 官方：同进程任一线程 close() 同一文件会取消全部 POSIX 咨询锁 | https://www.sqlite.org/howtocorrupt.html | system call will cancel all POSIX advisory locks on the same file for all | 页面标注 last updated 2026-04-13 | Q8 |
| F109 | 运行历史保留 7 天、每个任务最新 2000 行 | https://docs.openclaw.ai/automation/cron-jobs/managing-jobs | Run history is kept for 7 days, up to the newest 2000 rows per job. | 页面未标日期，2026-12-22 打开 | Q2 |
| F110 | 源码默认值：重启后立即补跑的上限 5 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/cron/service/timer-constants.ts | export const DEFAULT_MAX_MISSED_JOBS_PER_RESTART = 5; | main@0c0391f1（提交于 2026-12-22） | Q2 |
| F111 | 源码默认值：补跑错开 5 秒 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/cron/service/timer-constants.ts | export const DEFAULT_MISSED_JOB_STAGGER_MS = 5_000; | main@0c0391f1（提交于 2026-12-22） | Q2 |
| F112 | 可配置跳过漏掉的周期槽 | https://docs.openclaw.ai/automation/cron-jobs/how-it-works | Set `cron.skipMissedJobs` to skip missed recurring slots. | 页面未标日期，2026-12-22 打开 | Q2 |
| F113 | 官方建议持久的工作用定时任务而不是 hooks | https://docs.openclaw.ai/automation/hooks | For durable jobs, use an [automation](/automation/cron-jobs). | 页面未标日期，2026-12-22 打开 | Q3 |
| F114 | 任务运行状态 ok/error/skipped，与投递状态分开记 | https://docs.openclaw.ai/automation/cron-jobs/managing-jobs | \| `status`           \| `ok`, `error`, `skipped`         \| Whether the job itself ran | 页面未标日期，2026-12-22 打开 | Q2/Q4 |
| F115 | 会话落盘状态 done/failed/killed/timeout/interrupted；running 和 queued 来自内存不落盘 | https://docs.openclaw.ai/reference/database-schemas/layout | The stored session `status` is `done`, `failed`, `killed`, `timeout`, or `interrupted`. `running` and `queued` come from live state and are not stored. | 页面未标日期，2026-12-22 打开 | Q4 |
| F116 | 删除前 flow 状态：queued/running/waiting/blocked/succeeded/failed/cancelled/lost（此处引 waiting 一行） | https://github.com/openclaw/openclaw/blob/44f67c2a7d3b1752de4d8998fcc85cab1afbc756/docs/automation/taskflow.md | \| `waiting`   \| Managed flow is parked on wait metadata (timer, external event)   \| | 删除前父提交 44f67c2a | Q4 |
| F117 | F89 的修复 PR #179928 已合并 | https://github.com/openclaw/openclaw/pull/179928 | fix(cron): a missed slot is silently dropped on normal ticks when the stored next run time is stale | 2026-10-27 合并 | Q8 |
| F118 | 维护者：当时落地的加固没有解决 F101 报告的第二打开者损坏路径 | https://github.com/openclaw/openclaw/issues/101290 | This does **not** resolve the reported live-gateway/CLI second-opener corruption vector | 2026-07-12 评论 | Q8 |

## 二、每个问题的答案

### 1. 单实例、状态存哪、崩溃恢复
- 单实例靠状态目录上的锁文件，第二个网关等待后失败（F01）；崩溃后下次启动确认旧进程没了再接管（F02）。容器场景另用“静默 90 秒”判断，有双跑窗口（F03）。
- 状态在 SQLite：一个共享库加每个 agent 一个库（F04）。
- 恢复方式：不重放，给每个被打断的会话发一条“检查现状后继续”（F07）。定时任务走自己的补跑规则（F19、F32、F33）。崩溃环保护是 5 分钟 3 次（F08）。待审批不恢复（F09）。停机只给约 2 秒（F10）。主线程卡 5 分钟自杀重启（F11）。
- 踩过的坑：短命 CLI 把活网关判死并回收锁（F108，仍开着）；CLI 作为第二个打开库的进程，和库损坏、超时重发有关（F101、F94）。F101 的根因没有定论：“CLI 第二打开者导致损坏”是报告者的判断，维护者 2026-07-12 的评论说那一批加固并没有解决它（F118），issue 在 08-16 关闭，我没核到关闭时的根因。

### 2. 定时任务
- 时间写法：at、every、cron（5/6 段加时区）、on-exit、stream（F12–F14）。默认时区不一致：无时区时间戳按 UTC，cron 按主机时区（F15）。
- 存储：共享 SQLite，任务和运行历史（F18）；另有运行回执表（F35、F36）。运行历史保留 7 天、每任务最新 2000 行（F109）；运行状态 ok/error/skipped（F114）。
- 漏跑：启动时过期的 agent 任务改期不立刻跑（F19）；源码默认立即最多 5 个（F110）、5 秒错开（F111）、agent 类再推迟 2 分钟（F20）；定时器最长睡 60 秒（F21）并检测时钟跳变（F22）；晚超过 3 小时结果不投递（F23）；可配 cron.skipMissedJobs 跳过周期槽（F112）。
- 错开：整点类默认最多 5 分钟（F16），偏移由 job id 哈希得出（F17）。
- 重试：一次性任务 30s/60s/5m，仅暂时性错误（F24）；周期任务 30s/1m/5m/15m/60m（F25）。崩溃中断的 agent 轮重试一次，工具动作可能重复（F32）；命令/脚本或可能已投递的不重试（F33）。
- 告警：和投递分开（F26），不走失败的那条路（F27），去重和冷却（F28）。
- 投递与任务失败分开记（F26）；Unknown 不重试（F29）；渠道只在确定没到时重试（F30）。
- 会话：主会话、独立会话、当前会话派生、长期命名会话（F31）。
- 幂等：每个计划槽有确定性回执 id（F37）。
- 踩过的坑：F89、F90、F92、F93、F95、F97。

### 3. 心跳、standing orders / intents、hooks、webhook，和定时怎么共用
- 心跳：现在就是一条默认关闭的定时任务（F38、F39）。
- standing orders：AGENTS.md 里的授权文本；定时任务的提示词引用它。“做什么”和“何时做”分开（F40、F41）。
- standing intents：事件条件指令，回复前关键词匹配，不按钟点，不归调度器（F42、F43）。
- 内部 hooks：网关进程内受信代码（F44），无超时、重试、恰好一次（F45）。官方建议持久的活用定时任务（F113）。
- webhook：默认关（F46）；200 只表示收下（F47）；幂等结果只在内存里 5 分钟（F48），这是一个已写明的限制。
- 共用点：webhook 的 wake 是往会话里塞事件（旧的 next-heartbeat 模式则等下一次定时轮，见 webhooks 页 /hooks/wake 一节，网址同 F46）；条件脚本挂在定时上，且默认全工具权限（F49）。

### 4. tasks 账本、task flow、workboard
- 现状：Tasks 和 TaskFlow 已删（F50），理由是账本重复了别处已有的状态（F51）。执行状态现在归定时回执（F35、F36）、子 agent 会话、后台命令表等各自的属主。
- 删除前：任务状态 queued/running/succeeded/failed/timed_out/cancelled/lost（F52）；flow 状态见 F116；会话层现在只落盘终态（F115）；flow 的持久化只管记录，重启后靠控制器自己恢复（F53），“waiting”不会自动注册唤醒（F54）。
- 现在的多步流程：Lobster 插件，审批处暂停、恢复不重跑（F55），含糊失败不重试（F56）。
- Workboard：默认关的看板（F57），9 个卡片状态（F58），默认每轮最多 3 个 worker（F59）。验收记录不拦完成（F60）——和我们要的“独立验收”不是一回事。

### 5. 渠道消息“先存再确认”
- 先落盘再处理（F61）；存好才 ACK 或推进游标（F62）。
- 去重键：(queue_name, event_id)，queue_name = [channelId, accountId]（F63、F64）；个别渠道还要第二把键（F65）。
- 每对话一条队道（F66）；至少一次语义（F67）；保留 30 天/2 万条（F68）；8 次且满 24 小时进死信（F69）。
- 出站有自己的持久队列，发到一半的先对账（F70）。
- 官方写明的限制：没有重投的 socket 类平台只能防本地崩溃；按钮等直接交互不落盘，进程停了就丢（durable-ingress 页 Transport classes 一节，同 F62）。

### 6. 健康、doctor、备份、升级回退、系统服务
- 健康：health/startup/ready 三层（F71）；ok 不代表消息送到（F72）。
- doctor：默认会改，只读用 --lint（F73）。启动不扫损坏（F06）。
- 备份：在线可做，禁止直接拷库文件（F74），含凭证（F75），14 天没成功会提醒（F76）。
- 升级：先在副本上验证（F77）；库或配置变了就不自动回退（F78、F79）；启动迁移通常不备份（F05）；自动更新默认关（F80）。
- 服务：launchd / systemd / 任务计划程序（F81）；停止超时 330 秒（F82）。
- 踩过的坑：F104、F106、F102、F103。

### 7. 首次引导和网页控制台
- 引导：先接模型并真实补全验证（F83），再配工作区、网关、服务、渠道；快速开始默认全权限（F84）。
- 控制台：管理员面（F85）；会话和聊天、面板（F87）、设置（F86）、系统健康通知（F88）；另有 Automations 和 Usage 页（web/control-ui 页末尾，同 F86）。

### 8. 真实毛病、根因、我们怎么避免
| 类别 | 案例 | 根因（来源可靠度） | 我们怎么避免 |
|---|---|---|---|
| 漏跑 | F89 | 只有启动和时钟跳变时才看“上次跑到哪”，平时维护直接把下次时间推到未来（issue 原文；修复已合并 F117） | 一个纯函数算“该不该跑”，平时和启动同一条路 |
| 漏跑/钉死 | F90、F91 | 停机取消留下终态回执，下一次时间没前移（评论确认，修复 PR 已合并） | 任何终态回执都视为该槽已消费，并记日志 |
| 调度器被堵 | F92 | 补跑内联执行，定时器后装 | 补跑只入队，先装定时器 |
| 重复投递 | F93、F94 | CLI 开了网关占用的库，整库检查拖到超时，超时被当暂时错误重试（协作者复现） | CLI 不直接开状态；可能有副作用的超时不自动重试，记 unknown |
| 时区 | F95、F96、F97 | F95 根因是报告者推测，维护者称已统一走带 tz 的函数（F96）；F97 是改 tz 后不重算，根因在 issue 里只是假设 | tz 存在任务上；只有一个算下次时间的函数；改任务即重算 |
| 卡死 | F98、F99、F100 | F99：等待队列无上界（用户分析；一条自动评审评论把它归到修复 PR #148333）；F100：落盘的 running 标记重启后没清（关闭评论称现在启动时会清） | 每个等待有截止时间；启动时把上一代的 running 一律记 interrupted |
| 状态文件坏 | F101、F102、F103 | F103 是文件系统类型识别漏了（报告者分析）；F101、F102 触发原因没有定论 | 单写进程；数据目录只支持本地盘；坏了能从备份或日志恢复，不进无限重启 |
| 升级后坏 | F104、F105、F106、F107 | 迁移没导入旧数据；不可逆迁移早于验证 | 迁移前快照、迁移后核对条数、失败自动还原 |

另外：OpenClaw 的锁回收逻辑自己出过错（F108），见建议 1。

## 三、给我们的建议

下面“依据”里没有事实编号支撑的部分是我的设计判断。

### 1. 单实例：数据目录里放一个锁文件，进程一直持有 std 的 File::try_lock
- 为什么：内核在进程结束时放锁（E1），不需要“判断旧进程死没死”的代码。
- 没选：PID 文件加心跳/超时接管。OpenClaw 为容器和多平台做了这套，仍有误判（F03、F108）；我们是单用户单机，用不上。
- 依据：E1、F02、F03、F108。
- 拿不准：网络盘和容器绑定挂载上的锁语义没核实，建议明说不支持。子进程如果继承了锁的句柄，锁不会随主进程释放（E1 页面原文“duplicated or inherited”），要写一个测试。

### 2. 运行器状态：先用它自己的一份只追加日志（复用 Store 接口），只有运行器写；CLI 和控制台一律走本地 API
- 为什么：我们已经有“日志折叠出状态”的内核，调度决定可以是同一套纯函数；单写进程由建议 1 保证，唯一性（槽回执、入站去重）在内存索引里查即可。
- 没选：SQLite。OpenClaw 用它是因为多 agent、多进程、量大（F04、F18）；对我们多一套迁移和损坏处理（F05、F06、F101–F103）。没选：一个可变 JSON 文件，OpenClaw 从 jobs.json 迁走过（F100、F105 里能看到旧格式和迁移事故）。
- 依据：F04、F18、F94、F101。
- 拿不准：这是最没有外部依据的一条。要做日志压缩、尾部半行处理和 fsync 策略；如果控制台要按条件查大量历史，再换 SQLite。

### 3. 每个计划槽一条回执，先落盘再执行
- 做法：键 (job_id, 计划槽时间[, 尝试号])；状态 running/ok/error/skipped/interrupted；另记 delivery_attempt = not_started/started/unknown。启动时把上一代的 running 全记 interrupted。任何终态都让下一次时间前移。
- 为什么：同一槽不会跑两次，也不会钉死。
- 没选：只在任务上放一个 runningAtMs 标记（F100 就是残留标记）。OpenClaw 记属主 pid 和启动时间（F35），我们有单实例锁，不需要。
- 依据：F35–F37、F90、F91、F100。

### 4. 时间写法只做 at、every、cron+IANA 时区
- 做法：at 必须带偏移或时区；cron 的 tz 在创建时写进任务（默认取本机时区并固化）；平时和补跑用同一个函数；改任务即重算；算不出来时保留任务、退避再算并告警，不静默停。
- 没选：on-exit、stream、条件脚本。Phase 1.5 用不到，而且后者默认是无人值守的全权限代码执行（F49）。
- 依据：F12–F15、F49、F95–F97。

### 5. 漏跑：每个周期任务最多补一次，一次性任务照补，可按任务关掉
- 做法：补跑只入队；定时器最长睡 60 秒并比较墙钟和单调钟（笔记本睡眠）；晚太久（例如超过 3 小时，可配）的结果不推送、只进控制台。
- 没选：补所有漏掉的槽（开机后一串重复报告）。没选：默认全跳过（会丢提醒）。
- 依据：F19–F23、F89、F92。“最多补一次”是我的取舍，不是 OpenClaw 原文。

### 6. 不做默认错开，只设全局并发上限和排队
- 为什么：单用户任务少，用户写 9:00 就期望 9:00；供应商限流靠并发上限加退避。
- 没选：整点错开 5 分钟（F16、F17）。将来要做就照它用 job id 哈希。
- 拿不准：默认并发数没有依据，建议从 2–4 起量。

### 7. 执行结果和投递结果是两个字段；含糊就停
- 做法：出站先写进日志再发；状态 pending/sending/sent/failed/unknown；崩溃时停在 sending 的记 unknown，渠道能对账就对账，否则给用户看。只对“确定没发出/没产生副作用”的暂时错误自动重试，退避用 30s/1m/5m/15m/60m。告警首次就发、同一失败一天一次、不走失败的那条路。
- 没选：按错误字符串判断是否暂时错误后直接重试（F93 的重复发帖就是超时被重试）。
- 依据：F24–F30、F32、F33、F56、F70、F93。

### 8. 渠道入站：先落盘再 ACK，键 (渠道, 账号, 平台事件 id)，每对话一条队道
- 做法：至少一次；不可重复的副作用另记“已做”；重试有上限，超限进可见的死信。
- 没选：内存去重（webhook 那 5 分钟内存幂等重启就丢，F48）。没选：恰好一次（做不到，F67）。
- 依据：F48、F61–F69。
- Phase 1.5 只接一个渠道，保留期、队道并发先写死，不做每渠道配置。

### 9. 心跳、standing orders、intents、hooks、webhook
- 心跳：不单做，就是一条默认关闭的定时任务（F38、F39）。
- standing orders：就是一份进上下文的文本文件，定时任务引用它（F40、F41）。不做新数据结构。
- standing intents：1.5 不做。关键词匹配能力有限（F42、F43），我们的记忆层以后能覆盖。
- hooks：只保留现有 4 个 Extension 钩子，不再加脚本 hook 系统（F44、F45）。
- 入站 webhook：1.5 的清单里没有，建议先不做；要做就默认关、独立令牌、幂等键落盘（F46–F48）。

### 10. 不建通用任务账本和第二套状态
- 做法：定时回执归调度器，子 agent 的状态归它自己的会话日志，动态工作流归它自己的事件日志；“活动列表”只是只读投影。
- 工作流的“等待”必须在运行器里登记真实的定时器或事件订阅，重启后从日志重建（F54 是反例）。
- 没选：仿照旧 Tasks/TaskFlow 做统一账本；OpenClaw 删了它（F50、F51）。没选：Workboard 式看板，不在 1.5 范围，而且它的验收不拦完成（F60），我们的独立验收应当能拦。
- 依据：F50–F54、F57–F60。

### 11. 恢复：比 OpenClaw 多保两样——待审批和外部回执要活过重启
- 做法：审批请求和外部动作回执进日志；重启后待审批还在。被打断的会话发一条“先核对现状”的消息，不重放工具调用；5 分钟内 3 次非正常启动就停止自动续跑。所有等待带截止时间。
- 没选：OpenClaw 的“待审批不恢复”（F09），和我们“审批与外部回执”的目标冲突。没选：主线程看门狗自杀（F11）——我们先用每次运行和每个等待的超时，够用再说。
- 依据：F07–F11、F98、F99。

### 12. 健康、doctor、备份、升级、服务
- health（活着）和 ready（能接活）两个端点（F71）；startup 单独那个不做。
- doctor 默认只读，--fix 才改。没选 OpenClaw 的默认会改（F73）。
- 备份：由运行器给出一致的拷贝点并校验；含密钥要限权（F74–F76）。
- 升级：日志带 schema 版本；旧版遇到新版本直接拒绝；迁移前整目录快照、迁移后核对条数、失败自动还原（F77–F79、F104–F107）。不做自动更新（F80）。
- 服务：1.5 只做 launchd 用户代理和 systemd 用户单元；Windows 任务计划程序后做（F81）。理由：本机优先、单用户，先覆盖开发用的系统。
- 拿不准：“失败自动还原”在只追加日志上可能简化为“保留旧目录改名”，实现时定。

### 13. 引导和控制台
- 引导：接模型并做一次真实调用（F83）→ 工作区 → 装服务（可跳过）→ 渠道（可跳过）。
- 不照搬“快速开始默认全权限”（F84）：我们默认有沙箱和审批，放开要用户显式选。
- 控制台最小集：会话、定时任务和运行历史（执行、投递两列）、待审批、交付物和验收、健康通知、用量。只绑本机回环地址（F85）。终端、桌面、浏览器面板不做（F87）。

## 没查到 / 没核实的
- 没有实测任何行为。
- F101、F102 的库损坏触发原因没有定论。
- 网关锁的实现只看了文档和部分源码（gateway-lock.ts 等），没有通读接管逻辑。
- Windows 安装细节只看了 platforms/windows 开头部分。
- 网页控制台只看了总览页，没逐个打开子页面。
