# OpenClaw 的 agent、工具、模型、安全层（调研日 2026-12-22）

读法：第一部分事实表（原句已用脚本逐条比对过所下载的页面/文件，只归一了空白）；第二部分按题回答；第三部分建议。

## 一、事实表（203 条）

| 编号 | 事实 | 网址 | 原句 | 日期或版本 | 问题 |
|---|---|---|---|---|---|
| A1 | 一个 agent 由工作区、agentDir（凭证与模型）、会话三样组成 | https://docs.openclaw.ai/concepts/multi-agent.md | Each agent has its own: - **Workspace**: files, `AGENTS.md`/`SOUL.md`/`USER.md`, and local notes. - **State directory** (`agentDir`): accounts (auth profiles) and models. - **Sessions**: chat history in `<agentDir>/openclaw-agent.sqlite`. | 页面未标日期，2026-12-22 打开 | 1 |
| A2 | 工作区只是默认 cwd，不是硬沙箱 | https://docs.openclaw.ai/concepts/multi-agent.md | The workspace is the default working directory, not a hard sandbox. Absolute paths can reach other files on the host unless you turn on [sandboxing](/gateway/sandboxing). | 页面未标日期，2026-12-22 打开 | 1,7 |
| A3 | 多个 agent 之间默认可以互读会话；要严格隔离得开两个 Gateway | https://docs.openclaw.ai/concepts/multi-agent.md | Agents can read each other's sessions by default. | 页面未标日期，2026-12-22 打开 | 1,10 |
| A4 | 读别的会话不打码 | https://docs.openclaw.ai/concepts/multi-agent.md | `sessions_history` does not hide secrets: text from another session is returned as it was saved. For strict separation, use separate Gateways. | 页面未标日期，2026-12-22 打开 | 1,10 |
| A5 | 绑定只选 agent，不给权限 | https://docs.openclaw.ai/concepts/agent-bindings.md | Bindings only pick the agent. They do not create channel accounts or grant access. | 页面未标日期，2026-12-22 打开 | 1 |
| A6 | 绑定优先级：越具体越赢，同级按配置顺序 | https://docs.openclaw.ai/concepts/agent-bindings.md | The most specific match wins: a conversation beats a guild or team, which beats an account, which beats a whole channel. If two bindings are equally specific, the first one in the config wins. | 页面未标日期，2026-12-22 打开 | 1 |
| A7 | 没有任何匹配且无默认 agent 时直接报错，不猜 | https://docs.openclaw.ai/concepts/agent-bindings.md | If no binding matches and OpenClaw has no default agent to use, routing fails with `AGENT_SELECTION_REQUIRED`. | 页面未标日期，2026-12-22 打开 | 1 |
| A8 | 团队预设 = 1 个协调者 + 研究/写作/评审，只有协调者能派活 | https://docs.openclaw.ai/concepts/multi-agent.md | The preset creates a chief of staff (`coordinator`), researcher, writer, and reviewer, each with its own workspace. You talk to the chief of staff. It gives work to the others, checks the results, and reports back. The others do not delegate further. | 页面未标日期，2026-12-22 打开 | 1 |
| A9 | 子 agent 默认不带父聊天记录、不能直接对渠道发消息，结果交回父 agent 复核 | https://docs.openclaw.ai/tools/subagents.md | By default it starts without your chat history, cannot send messages to your channels, and reports its result back to your agent for review. | 页面未标日期，2026-12-22 打开 | 1 |
| A10 | 默认最大嵌套深度 5（可设 1-5），每会话最多 5 个活跃子、并发 8 | https://docs.openclaw.ai/tools/subagents/nesting.md | maxSpawnDepth: 2, // stop nesting after depth 2 (default: 5, range 1-5) maxChildrenPerAgent: 5, // max active children per agent session (default: 5, range 1-100) maxConcurrent: 8, // concurrent child runs per spawning session (default: 8) | 页面未标日期，2026-12-22 打开 | 1 |
| A11 | 源码里的默认常量与文档一致（并发 8、子数 5、深度 5） | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/config/agent-limits.ts | export const DEFAULT_SUBAGENT_MAX_CONCURRENT = 8; export const DEFAULT_SUBAGENT_MAX_CHILDREN_PER_AGENT = 5; | 源码 main@0c0391f（2026-12-22） | 1 |
| A12 | 限额只按发起会话算，没有全局总上限（官方 Limitations） | https://docs.openclaw.ai/tools/subagents/operations.md | Sub-agents share the Gateway's resources. No single setting caps the total across all sessions. | 页面未标日期，2026-12-22 打开 | 1 |
| A13 | spawn 超时默认 0（不超时） | https://docs.openclaw.ai/tools/subagents/tool-reference.md | `agents.defaults.subagents.runTimeoutSeconds`, else `0` (no timeout) | 页面未标日期，2026-12-22 打开 | 1 |
| A14 | 结果送回：父忙就排队、每个结果只投一次 | https://docs.openclaw.ai/tools/subagents/announce.md | If the requester is busy, the result waits until it can be accepted. You do not need to send another message. - Each result is delivered once. | 页面未标日期，2026-12-22 打开 | 1 |
| A15 | 直接父不在了，结果上送给父的请求者 | https://docs.openclaw.ai/tools/subagents/announce.md | A nested sub-agent reports to its direct parent. If that parent is gone, the result goes to the parent's own requester when available. | 页面未标日期，2026-12-22 打开 | 1 |
| A16 | 聊天被重置/压缩则投到当前会话；聊天被删则结果丢弃 | https://docs.openclaw.ai/tools/subagents/announce.md | If the chat was reset or compacted, results go to its current session. A deleted chat drops them. A full reset also cancels unfinished children. | 页面未标日期，2026-12-22 打开 | 1 |
| A17 | 父的那一轮跑不起来时，把子的终态写进父历史，有字数上限 | https://docs.openclaw.ai/tools/subagents/announce.md | If the completion turn cannot run, OpenClaw adds the child's end state to the requester's history instead. | 页面未标日期，2026-12-22 打开 | 1 |
| A18 | 状态取自运行时，不从模型文字推断 | https://docs.openclaw.ai/tools/subagents/announce.md | Runtime outcome (`ok`, `error`, `timeout`, or `unknown`), not inferred from the model's text | 页面未标日期，2026-12-22 打开 | 1 |
| A19 | 送不出去的结果保留、7 天后停止自动投递并发失败通知 | https://docs.openclaw.ai/tools/subagents/operations.md | Automatic delivery ends after seven days, and required completions then post a failure notice in the requester conversation. | 页面未标日期，2026-12-22 打开 | 1 |
| A20 | 优雅关机后子任务续跑；崩溃/SIGKILL 不续跑 | https://docs.openclaw.ai/tools/subagents/operations.md | \| Graceful shutdown \| They resume at startup and report to the parent as usual. If a resume is refused or fails, the parent is told they were interrupted. \| \| Crash or `SIGKILL` \| They are not resumed. A saved final answer is delivered. Otherwise the parent gets an interruption notice. \| | 页面未标日期，2026-12-22 打开 | 1 |
| A21 | 中断通知明确写 execution=unknown，要求重做前先查副作用 | https://docs.openclaw.ai/tools/subagents/operations.md | An interruption notice shows `status=interrupted; execution=unknown`. | 页面未标日期，2026-12-22 打开 | 1 |
| A22 | 停父会连隐藏子一起停；父正常结束/让出/超时不停子 | https://docs.openclaw.ai/tools/subagents/operations.md | Children keep running when their parent finishes, yields, or times out. | 页面未标日期，2026-12-22 打开 | 1 |
| A23 | 隐藏子 agent 固定拿掉的工具（allow 也加不回） | https://docs.openclaw.ai/tools/subagents/tool-policy.md | \| Hidden, any depth \| `gateway`, `openclaw`, `agents_list`, `session_status`, `progress_card`, `message`, `sessions_send`, `conversations_list`, `conversations_send`, `conversations_turn` \| | 页面未标日期，2026-12-22 打开 | 1 |
| A24 | 到深度上限的子还拿掉所有派生/会话查看工具 | https://docs.openclaw.ai/tools/subagents/tool-policy.md | \| Hidden, at the configured depth limit \| Also `subagents`, `sessions_list`, `sessions_history`, `sessions_search`, and `sessions_spawn` \| | 页面未标日期，2026-12-22 打开 | 1 |
| A25 | 不可恢复 | https://docs.openclaw.ai/tools/subagents/tool-policy.md | You cannot restore these with `allow` or `alsoAllow`. | 页面未标日期，2026-12-22 打开 | 1 |
| A26 | 源码中的固定拒绝表 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/agents/agent-tools.policy.ts | const SUBAGENT_TOOL_DENY_LEAF = [ "subagents", "sessions_list", "sessions_history", "sessions_search", "sessions_spawn", ]; | 源码 main@0c0391f（2026-12-22） | 1,8 |
| A27 | 子的权限在创建时定格 | https://docs.openclaw.ai/tools/subagents/tool-policy.md | A child keeps the permissions it had when it was created. After loosening a policy, start a new child. | 页面未标日期，2026-12-22 打开 | 1 |
| A28 | 完成回报不携带原发起人的权限 | https://docs.openclaw.ai/tools/subagents/announce.md | A completion report does not carry the original person's permissions. | 页面未标日期，2026-12-22 打开 | 1,8 |
| A29 | 子按自己 agent id 取凭证，不继承父选的账号，共享凭证永远兜底 | https://docs.openclaw.ai/tools/subagents/nesting.md | Shared auth profiles are always available as a fallback. No setting isolates an agent from them. - A child does not inherit the account its parent selected. | 页面未标日期，2026-12-22 打开 | 1 |
| A30 | 子只加载 AGENTS.md | https://docs.openclaw.ai/tools/subagents/operations.md | Sub-agents load only `AGENTS.md`, not `SOUL.md`, `IDENTITY.md`, `USER.md`, `MEMORY.md`, or `BOOTSTRAP.md`. | 页面未标日期，2026-12-22 打开 | 1 |
| A31 | Swarm 批量子 agent 从不弹审批，需要审批的动作直接拒 | https://docs.openclaw.ai/tools/swarm.md | **Approvals:** a child never opens an operator approval prompt. An action that needs approval is denied, and the child can report the denial. | 页面未标日期，2026-12-22 打开 | 1,8 |
| A32 | 脚本式编排里每个子调用可单独指定 model/agentId/schema | https://docs.openclaw.ai/tools/swarm.md | type AgentRunOptions = { label?: string; model?: string; thinking?: string; fastMode?: boolean \| "auto"; agentId?: string; schema?: Record<string, unknown>; phase?: string; }; | 页面未标日期，2026-12-22 打开 | 1,3 |
| A33 | 结构化输出校验失败只给一次改正 | https://docs.openclaw.ai/tools/swarm.md | The child gets one chance to correct an invalid payload. If it still fails, the completion keeps the raw text, leaves `structured` unset, and includes `schemaError`. | 页面未标日期，2026-12-22 打开 | 1 |
| B1 | runtime 定义：跑模型循环的那一层，和 provider、model 分开 | https://docs.openclaw.ai/concepts/agent-runtimes.md | An **agent runtime** runs the model loop for a turn: it sends the prompt, handles tool calls, and returns the finished answer to OpenClaw. | 页面未标日期，2026-12-22 打开 | 2 |
| B2 | 换成 Codex 时：历史归 Codex thread、压缩归 Codex、渠道投递归 OpenClaw（所有权矩阵） | https://docs.openclaw.ai/concepts/agent-runtimes.md | \| Main thread history \| OpenClaw transcript \| Codex thread, copied to the OpenClaw transcript \| | 页面未标日期，2026-12-22 打开 | 2 |
| B3 | 压缩归属 | https://docs.openclaw.ai/concepts/agent-runtimes.md | \| Compaction \| OpenClaw or selected context engine \| Codex \| | 页面未标日期，2026-12-22 打开 | 2 |
| B4 | 一轮开始后不换 runtime | https://docs.openclaw.ai/concepts/agent-runtimes.md | OpenClaw does not switch runtimes after one has started. | 页面未标日期，2026-12-22 打开 | 2 |
| B5 | harness 失败不换别的 runtime 重跑，避免副作用重复 | https://docs.openclaw.ai/plugins/sdk-agent-harness/selection-policy.md | A plugin harness failure fails the run. Once a harness has claimed a turn, OpenClaw does not repeat it through another runtime, because that could duplicate side effects. | 页面未标日期，2026-12-22 打开 | 2 |
| B6 | harness 只跑准备好的一次尝试，不选 provider、不静默换模型 | https://docs.openclaw.ai/plugins/sdk-agent-harness/core-ownership.md | A harness runs a prepared attempt. It does not pick providers, replace channel delivery, or silently switch models. | 页面未标日期，2026-12-22 打开 | 2 |
| B7 | harness 接口标注为实验性 | https://docs.openclaw.ai/plugins/sdk-agent-harness.md | The contract is experimental. | 页面未标日期，2026-12-22 打开 | 2 |
| B8 | harness 要声明能完整执行工具策略；没声明时，带限制的轮次在开跑前就被拒 | https://docs.openclaw.ai/plugins/sdk-agent-harness/core-ownership.md | Explicitly restricted turns are visibly rejected before the harness runs. Omit it when any native capability can bypass those layers. | 页面未标日期，2026-12-22 打开 | 2,8 |
| B9 | 原生会话 id 存插件状态，可见输出仍镜像回自家 transcript | https://docs.openclaw.ai/plugins/sdk-agent-harness/sessions-and-results.md | A harness can keep a native session id, thread id, or resume token. Store that binding in plugin state, associated with the OpenClaw session, and keep mirroring user-visible assistant and tool output into the OpenClaw transcript. | 页面未标日期，2026-12-22 打开 | 2 |
| B10 | ACP 是接外部编码 agent 的后端插件（Claude Code 等） | https://docs.openclaw.ai/tools/acp-agents.md | sessions let OpenClaw run external coding harnesses (Claude Code, Cursor, Copilot, Droid, OpenClaw ACP, OpenCode, Gemini CLI, and other supported acpx harnesses) through a backend plugin. | 页面未标日期，2026-12-22 打开 | 2 |
| B11 | ACP 会话归属：裸 harness 会话归发起 agent；配置好的 agent 拥有自己的会话 | https://docs.openclaw.ai/tools/acp-agents/sessions.md | A harness session belongs to the requesting agent. A configured agent owns its own sessions and delivers through its own channel account. | 页面未标日期，2026-12-22 打开 | 2 |
| B12 | ACP 跑在宿主机上，不在沙箱里 | https://docs.openclaw.ai/tools/acp-agents/delivery.md | ACP sessions run on the host, **not** inside the OpenClaw sandbox. | 页面未标日期，2026-12-22 打开 | 2,7 |
| B13 | exec 策略（含 deny）对外部 harness 无效 | https://docs.openclaw.ai/tools/acp-agents/delivery.md | `tools.exec.mode` (including `deny`) does not apply to the harness. | 页面未标日期，2026-12-22 打开 | 2,8 |
| B14 | 在某目录开 ACP 等于信任该目录的项目配置（含刚 clone 的仓库） | https://docs.openclaw.ai/tools/acp-agents/delivery.md | MCP servers and hooks declared there can run commands on the Gateway host, some as soon as the session opens, without an approval prompt from OpenClaw. **Starting an ACP session in a directory trusts its project config**, including a repository an agent just cloned. | 页面未标日期，2026-12-22 打开 | 2,10 |
| B15 | 父在沙箱里时禁止开 ACP | https://docs.openclaw.ai/tools/acp-agents/delivery.md | If the requester session is sandboxed, ACP spawns are blocked for both `sessions_spawn({ runtime: "acp" })` and `/acp spawn`. | 页面未标日期，2026-12-22 打开 | 2,7 |
| B16 | 原生 agent 用自己的权限，OpenClaw 管不到它内部的工具限制 | https://docs.openclaw.ai/tools/acp-agents-setup.md | A native agent uses its own permissions on the Gateway host. OpenClaw cannot enforce its optional tool restrictions inside that agent. Tools hosted by OpenClaw keep their policy. | 页面未标日期，2026-12-22 打开 | 2,8 |
| B17 | acpx 默认只自动放行读，写和执行要问 | https://docs.openclaw.ai/tools/acp-agents-setup.md | \| `permissionMode` \| `approve-reads` \| | 页面未标日期，2026-12-22 打开 | 2,8 |
| B18 | 没有审批通道时默认让会话中止 | https://docs.openclaw.ai/tools/acp-agents-setup.md | \| `fail` \| Abort the session with `PermissionPromptUnavailableError`. **(default)** \| | 页面未标日期，2026-12-22 打开 | 2,8 |
| B19 | Full access 聊天里 ACP 的权限请求自动批 | https://docs.openclaw.ai/tools/acp-agents-setup.md | In a **Full access** chat, OpenClaw approves the agent's ACP tool permission requests without a prompt. | 页面未标日期，2026-12-22 打开 | 2,8 |
| B20 | 给原生 agent 的 OpenClaw 工具走名为 openclaw 的 MCP server，策略与审批照旧生效 | https://docs.openclaw.ai/tools/acp-agents-setup.md | OpenClaw's tool policy and approvals apply inside these tools, so calling one needs no extra prompt. | 页面未标日期，2026-12-22 打开 | 2 |
| B21 | CLI 后端用原生 agent 的权限；要求沙箱的聊天不能切过去（除非能关掉原生工具） | https://docs.openclaw.ai/gateway/cli-backends.md | Local CLI processes use the native agent's permissions. A chat that requires sandboxing cannot switch to a host CLI unless the backend can disable native file and command tools and use OpenClaw's guarded tools instead. | 页面未标日期，2026-12-22 打开 | 2 |
| B22 | 受限运行会关掉 Claude 原生工具和本地定制；做不到精确工具表的后端拒绝运行 | https://docs.openclaw.ai/gateway/cli-backends.md | **Restricted runs**, such as cron jobs with `toolsAllow`, disable Claude's native tools and user, project, and local customizations (hooks, plugins, agents, skills, and `CLAUDE.md`). Backends that cannot enforce an exact tool list refuse to run. | 页面未标日期，2026-12-22 打开 | 2 |
| C1 | 三层顺序：同模型重试 → 同 provider 换账号 → 换模型 | https://docs.openclaw.ai/concepts/model-failover.md | 1. **Tries the same model again** for temporary rate limits and provider failures. Completed work is kept, and you can cancel. 2. **Tries another account** (auth profile) of the same provider. 3. **Falls back** to the next model in `agents.defaults.model.fallbacks`. | 页面未标日期，2026-12-22 打开 | 3 |
| C2 | 降级只管当轮（限流与安全拒答除外） | https://docs.openclaw.ai/concepts/model-failover.md | A fallback is for one turn. The next turn starts with your selected model again, except after a rate limit or safety refusal | 页面未标日期，2026-12-22 打开 | 3 |
| C3 | 可能已发生不可重复动作时不降级 | https://docs.openclaw.ai/concepts/model-failover.md | OpenClaw does not fall back when an action that is not safe to repeat may have started. | 页面未标日期，2026-12-22 打开 | 3 |
| C4 | 降级/不降级清单 | https://docs.openclaw.ai/concepts/model-failover.md | \| Auth failures, rate limits, billing, overload, and timeouts \| You cancelled \| \| `model_not_found`, including most HTTP 404 errors \| An incomplete reply that ended normally \| | 页面未标日期，2026-12-22 打开 | 3 |
| C5 | 请求本身超过 provider 上限不降级；其他认不出的错误会降级 | https://docs.openclaw.ai/concepts/model-failover.md | \| Other unrecognized errors \| A request larger than the provider accepts \| | 页面未标日期，2026-12-22 打开 | 3 |
| C6 | 本地 worker/转录/会话/MCP 清理错误不降级 | https://docs.openclaw.ai/concepts/model-failover.md | \| Local worker, transcript, session, or MCP cleanup error \| No fallback, because another provider cannot fix it. Check for completed work before trying again. \| | 页面未标日期，2026-12-22 打开 | 3 |
| C7 | 冷却：限流按 provider 给的时间 | https://docs.openclaw.ai/concepts/model-failover.md | \| Rate limit \| The time the provider gives. Without one, the profile stays available for the next turn. \| | 页面未标日期，2026-12-22 打开 | 3 |
| C8 | 其他失败冷却 30 秒→1 分→最多 5 分 | https://docs.openclaw.ai/concepts/model-failover.md | \| Other failures \| 30 seconds, then 1 minute, then 5 minutes at most. \| | 页面未标日期，2026-12-22 打开 | 3 |
| C9 | 源码同样是 30s/60s/5min | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/agents/auth-profiles/usage-failure-state.ts | if (normalized <= 1) { return 30_000; } if (normalized <= 2) { return 60_000; } return 5 * 60_000; | 源码 main@0c0391f（2026-12-22） | 3 |
| C10 | 账单/永久认证失败停用 10 分钟 | https://docs.openclaw.ai/concepts/model-failover.md | Billing failures, such as "insufficient credits" or "credit balance too low", **disable** the credential for ten minutes | 页面未标日期，2026-12-22 打开 | 3 |
| C11 | 限流通常只封该模型，账单封整个账号 | https://docs.openclaw.ai/concepts/model-failover.md | A rate limit usually blocks only the affected model. Other models on the profile still work. Billing blocks cover the whole profile. | 页面未标日期，2026-12-22 打开 | 3 |
| C12 | 冷却状态跨重启保留 | https://docs.openclaw.ai/concepts/model-failover.md | Cooldowns survive a Gateway restart. | 页面未标日期，2026-12-22 打开 | 3 |
| C13 | 同模型重试次数 | https://docs.openclaw.ai/concepts/model-failover.md | \| Rate limit \| 15 (**16 total attempts**) \| 60 seconds \| | 页面未标日期，2026-12-22 打开 | 3 |
| C14 | 会话默认粘在同一账号（保缓存） | https://docs.openclaw.ai/concepts/model-failover.md | A session keeps the same account while it works, because switching loses the provider's prompt cache. | 页面未标日期，2026-12-22 打开 | 3 |
| C15 | 限流后粘在降级模型 10 分钟、最长 30 分钟；安全拒答后粘到 /new | https://docs.openclaw.ai/concepts/model-failover.md | **After a rate limit:** the fallback is tried first for 10 minutes after its last use, up to 30 minutes in total. - **After a [safety refusal](#safety-refusal-failover):** the model that answered stays first until `/new` or `/reset`. | 页面未标日期，2026-12-22 打开 | 3 |
| C16 | 源码常量一致 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/agents/model-fallback-sticky.ts | const IDLE_WINDOW_MS = 10 * 60_000; const HARD_CAP_MS = 30 * 60_000; | 源码 main@0c0391f（2026-12-22） | 3 |
| C17 | 显式选的一次性模型/锁定模型不降级 | https://docs.openclaw.ai/concepts/model-failover.md | \| One-off CLI model override, or a model-selection lock \| None. \| | 页面未标日期，2026-12-22 打开 | 3 |
| C18 | 定时任务可单独给 fallbacks，[] 关闭 | https://docs.openclaw.ai/concepts/model-failover.md | \| Cron `payload.model` / `--model` \| Configured fallbacks, unless the job sets `payload.fallbacks`. `payload.fallbacks: []` disables them. \| | 页面未标日期，2026-12-22 打开 | 3 |
| C19 | 换模型后给缩短的历史，且带上已做过的工具调用 | https://docs.openclaw.ai/concepts/model-failover.md | After a fallback, it includes the tool calls already made for the request, so the new model does not repeat them. | 页面未标日期，2026-12-22 打开 | 3 |
| C20 | 降级会记结构化日志事件 | https://docs.openclaw.ai/concepts/model-failover.md | Look for `model_fallback_decision` events in the logs. | 页面未标日期，2026-12-22 打开 | 3 |
| C21 | 已公开漏洞：embedding 降级把主 provider 的 key 发给了另一家 | https://github.com/openclaw/openclaw/security/advisories/GHSA-66hm-hxq3-5pfh | memory embedding failover could reuse the primary provider's configured API key while sending the request to a different fallback provider. | advisory 发布 2026-09-11 | 3,10 |
| C22 | issue：降级钉死、主模型恢复后不回去（2026.9.2；closed not_planned） | https://github.com/openclaw/openclaw/issues/140308 | The fallback selection persists as a sticky session override that survives gateway restarts. | issue 创建 2026-09-06，closed | 3 |
| P1 | 原生插件必须有清单，读清单不执行插件代码 | https://docs.openclaw.ai/plugins/manifest.md | Every native OpenClaw plugin **must** ship `openclaw.plugin.json` in the **plugin root**. OpenClaw reads it to discover the plugin and validate its configuration **without executing plugin code**. | 页面未标日期，2026-12-22 打开 | 4 |
| P2 | 必填只有 id 和 configSchema | https://docs.openclaw.ai/plugins/manifest.md | Only `id` and `configSchema` are required. | 页面未标日期，2026-12-22 打开 | 4 |
| P3 | 清单管静态元数据，运行时注册放代码里 | https://docs.openclaw.ai/plugins/manifest.md | **Do not use it for** registering runtime hooks, declaring the full runtime entrypoint, or npm install metadata. Those belong in your plugin code and `package.json`. | 页面未标日期，2026-12-22 打开 | 4 |
| P4 | 原生插件进程内运行、无沙箱 | https://docs.openclaw.ai/plugins/architecture.md | Native OpenClaw plugins run **in-process** with the Gateway. They are not sandboxed. A loaded native plugin has the same process-level trust boundary as core code. | 页面未标日期，2026-12-22 打开 | 4 |
| P5 | 恶意原生插件等于任意代码执行 | https://docs.openclaw.ai/plugins/architecture.md | a malicious native plugin is equivalent to arbitrary code execution inside the OpenClaw process. | 页面未标日期，2026-12-22 打开 | 4 |
| P6 | 安装时不跑依赖脚本 | https://docs.openclaw.ai/cli/plugins/install.md | Dependency install scripts do not run (`--ignore-scripts`). | 页面未标日期，2026-12-22 打开 | 4 |
| P7 | Gateway 在跑时装完即生效（即装完就会加载插件代码） | https://docs.openclaw.ai/cli/plugins/install.md | If the Gateway is running, the plugin starts working when the command completes. | 页面未标日期，2026-12-22 打开 | 4 |
| P8 | 第三方插件装/启用前要审来源、版本、完整性、能力声明和授权 | https://docs.openclaw.ai/plugins/manage-plugins.md | Before installing or enabling a third-party plugin, OpenClaw asks you to review its source, version, artifact integrity, trust information, declared capabilities, dangerous configuration flags, and the operator grants for hooks, model access, and subagents. | 页面未标日期，2026-12-22 打开 | 4 |
| P9 | 可挂运维自定义 installPolicy，命令失败/超时一律拦（fail closed） | https://docs.openclaw.ai/tools/skills-config.md | A missing command, non-zero exit, timeout, or invalid response blocks the install. | 页面未标日期，2026-12-22 打开 | 4 |
| P10 | 支持四种外部包：Agent Plugins、Codex、Claude、Cursor，映射成 skills/hooks/MCP | https://docs.openclaw.ai/plugins/bundles.md | OpenClaw can install plugins from four external formats: the vendor-neutral [**Agent Plugins**](https://agent-plugins.org) standard, plus **Codex**, **Claude**, and **Cursor**. | 页面未标日期，2026-12-22 打开 | 4 |
| P11 | 包不在进程内加载任意模块 | https://docs.openclaw.ai/plugins/bundles.md | OpenClaw does **not** load arbitrary bundle runtime modules in-process. | 页面未标日期，2026-12-22 打开 | 4 |
| P12 | Claude 的 hooks.json 只识别不执行 | https://docs.openclaw.ai/plugins/bundles.md | Claude `hooks/hooks.json` automation | 页面未标日期，2026-12-22 打开 | 4 |
| P13 | Cursor 的 agents/hooks/rules 只识别不执行 | https://docs.openclaw.ai/plugins/bundles.md | `.cursor/rules/`, `.cursor/agents/`, and `.cursor/hooks.json` are detect-only | 页面未标日期，2026-12-22 打开 | 4 |
| P14 | Claude 的 commands/agents/output-styles 一律当 skill | https://docs.openclaw.ai/plugins/bundles.md | `commands/`, `agents/`, and `output-styles/` are treated as skill content | 页面未标日期，2026-12-22 打开 | 4 |
| P15 | stdio MCP 仍会起子进程 | https://docs.openclaw.ai/plugins/bundles.md | Supported stdio MCP servers may be launched as subprocesses. | 页面未标日期，2026-12-22 打开 | 4 |
| P16 | LSP 子进程用环境变量白名单，不带密钥 | https://docs.openclaw.ai/plugins/bundles.md | Provider API keys, Gateway and hook tokens, secret-manager credentials, and every other Gateway variable are not passed. | 页面未标日期，2026-12-22 打开 | 4 |
| P17 | 已公开漏洞：setup 模式发现会加载不可信的工作区插件 | https://github.com/openclaw/openclaw/security/advisories/GHSA-rh6r-vvfc-86jq | Setup-mode discovery could load untrusted workspace plugins. | advisory 发布 2026-06-30 | 4,10 |
| S1 | 格式：目录 + SKILL.md（YAML frontmatter + 正文），遵循 AgentSkills | https://docs.openclaw.ai/tools/skills.md | OpenClaw follows the [AgentSkills](https://agentskills.io) spec. | 页面未标日期，2026-12-22 打开 | 5 |
| S2 | 同名按来源优先级，工作区最高、额外目录/插件最低 | https://docs.openclaw.ai/tools/skills.md | When the same skill name appears in several places, the highest source wins: | 页面未标日期，2026-12-22 打开 | 5 |
| S3 | 自学的 workshop skill 优先级低于工作区和手管目录 | https://docs.openclaw.ai/tools/skills.md | \| 5 \| Workshop skills \| `<state-dir>/agents/<agentId>/agent/workshop-skills` \| Only that agent \| | 页面未标日期，2026-12-22 打开 | 5 |
| S4 | 可用条件：二进制/环境变量/配置项/OS | https://docs.openclaw.ai/tools/skills.md | \| `requires.bins` \| string[] \| Each binary must exist on `PATH`. \| | 页面未标日期，2026-12-22 打开 | 5 |
| S5 | per-agent 白名单是最终集合，不和默认合并 | https://docs.openclaw.ai/tools/skills.md | \| `agents.entries.*.skills` with entries \| The **final** set; it does not merge with the defaults \| | 页面未标日期，2026-12-22 打开 | 5 |
| S6 | 白名单挡不住 shell | https://docs.openclaw.ai/tools/skills.md | An allowlist does not limit what the agent can do in a shell. | 页面未标日期，2026-12-22 打开 | 5,10 |
| S7 | 提示词成本：每个 skill 约 97 字符外加名字描述路径 | https://docs.openclaw.ai/tools/skills.md | Each skill adds about 97 characters plus its `name`, `description`, and `location` to the system prompt | 页面未标日期，2026-12-22 打开 | 5 |
| S8 | 装不下的 skill 走 skills_search / skills_read | https://docs.openclaw.ai/tools/skills.md | Skills that do not fit in the prompt stay available through these tools: | 页面未标日期，2026-12-22 打开 | 5,6 |
| S9 | 共享库按修订版固定，已有会话不随新版变 | https://docs.openclaw.ai/tools/skills.md | New sessions use the latest revisions. An existing session keeps the revisions it has until you attach or refresh the skill. | 页面未标日期，2026-12-22 打开 | 5 |
| S10 | 默认自动写入立即生效，靠撤销兜底 | https://docs.openclaw.ai/tools/skill-workshop.md | Changes apply immediately, and you can undo them. | 页面未标日期，2026-12-22 打开 | 5 |
| S11 | 要人批必须把 autonomous.mode 设成 propose，草稿不加载 | https://docs.openclaw.ai/tools/skill-workshop.md | Reviews then save drafts, each with a complete proposed `SKILL.md` and a reason. OpenClaw does not announce drafts, and agents do not load them. | 页面未标日期，2026-12-22 打开 | 5 |
| S12 | 即使 off/propose，用户开口时 agent 仍可直接写 | https://docs.openclaw.ai/tools/skill-workshop.md | In every mode, the agent can still create and update learned skills when you ask, through `/learn`, or in a **Learn from past conversations** session. | 页面未标日期，2026-12-22 打开 | 5 |
| S13 | 写入有格式和密钥扫描门 | https://docs.openclaw.ai/tools/skill-workshop.md | The security scanner must not find a critical problem, such as a literal secret. | 页面未标日期，2026-12-22 打开 | 5 |
| S14 | 沙箱会话拿不到写 skill 的工具 | https://docs.openclaw.ai/tools/skill-workshop.md | Sandboxed runs do not get the tool. | 页面未标日期，2026-12-22 打开 | 5 |
| S15 | 后台复盘触发条件：10 次模型调用 | https://docs.openclaw.ai/tools/self-learning.md | A review is due after a session makes 10 model calls since its last review. | 页面未标日期，2026-12-22 打开 | 5 |
| S16 | 已公开漏洞：agent 传 apply:true 绕过了 pending 审批 | https://github.com/openclaw/openclaw/security/advisories/GHSA-cqwv-9qjx-vxw2 | an agent tool call reaching the affected Skill Workshop apply path could set `apply: true` despite `approvalPolicy: pending`. | advisory 发布 2026-05-28 | 5,10 |
| T1 | Tool Search 在内置与 Copilot runtime 默认开 | https://docs.openclaw.ai/tools/tool-search.md | It is on by default for OpenClaw embedded and Copilot runs. | 页面未标日期，2026-12-22 打开 | 6 |
| T2 | 工具少时反而更贵 | https://docs.openclaw.ai/tools/tool-search.md | With only a few tools, Tool Search can cost more than it saves. | 页面未标日期，2026-12-22 打开 | 6 |
| T3 | 模型看到：名字目录（≤18000 字符）+ tool_search/tool_describe/dispatch_action + 常驻工具 | https://docs.openclaw.ai/tools/tool-search.md | A directory of trusted tool names, up to 18,000 characters. Names that do not fit stay searchable and callable. - The structured controls `tool_search`, `tool_describe`, and `dispatch_action`. | 页面未标日期，2026-12-22 打开 | 6 |
| T4 | 词法匹配，非英文查询通常查不到 | https://docs.openclaw.ai/tools/tool-search.md | Write queries in English. Ranking is lexical over tool names and descriptions (plus parameters for first-party tools), so a query in another language usually matches nothing. | 页面未标日期，2026-12-22 打开 | 6 |
| T5 | 选择器只改展示不改授权 | https://docs.openclaw.ai/tools/tool-search.md | Selectors control presentation, **not authorization**: allow/deny, sandbox, provider, and session restrictions apply first. | 页面未标日期，2026-12-22 打开 | 6,8 |
| T6 | 最终调用照走策略/审批/钩子 | https://docs.openclaw.ai/tools/tool-search.md | Final calls follow normal OpenClaw rules: allow and deny policies, per-agent, per-sandbox, and channel restrictions, approval hooks, plugin `before_tool_call` hooks, and each tool's own timeout. | 页面未标日期，2026-12-22 打开 | 6,8 |
| T7 | MCP 工具 schema 总量 ≤8192 字节时直接给全 | https://docs.openclaw.ai/tools/tool-search.md | a run's MCP tools are sent with full schemas when they need at most 8,192 bytes together. | 页面未标日期，2026-12-22 打开 | 6 |
| T8 | MCP 名称描述是不可信文本 | https://docs.openclaw.ai/tools/tool-search.md | MCP names and descriptions are untrusted text that the model reads. | 页面未标日期，2026-12-22 打开 | 6,10 |
| T9 | Code Mode：模型只见 exec/wait，写 JS 去找和调工具 | https://docs.openclaw.ai/tools/code-mode.md | The model sees `exec` and `wait`, writes a short program, and that program finds and calls the other tools. Tool permissions, approvals, and hooks still apply to every call. | 页面未标日期，2026-12-22 打开 | 6 |
| T10 | 默认 Node 执行器不是安全边界 | https://docs.openclaw.ai/tools/code-mode.md | The default Node executor is not a security boundary. For isolated execution, choose QuickJS. | 页面未标日期，2026-12-22 打开 | 6,7 |
| T11 | 执行器起不来就失败，不回落普通工具 | https://docs.openclaw.ai/tools/code-mode.md | If Code Mode is on and its executor cannot load, the run fails. OpenClaw does not fall back to normal tools. | 页面未标日期，2026-12-22 打开 | 6 |
| T12 | 默认只给已知好用的模型开 | https://docs.openclaw.ai/tools/code-mode.md | OpenClaw uses Code Mode only for [models that are known to work well with it] | 页面未标日期，2026-12-22 打开 | 6 |
| T13 | issue（open）：经 dispatch_action 间接调 sessions_spawn 丢了调用者授权 | https://github.com/openclaw/openclaw/issues/201233 | spawning a subagent through the Tool Search wrapper `dispatch_action -> sessions_spawn` fails with `Gateway caller authority is no longer active.` | issue 创建 2026-11-18，open | 6 |
| X1 | 沙箱默认关 | https://docs.openclaw.ai/gateway/sandboxing.md | Sandboxing is off by default. | 页面未标日期，2026-12-22 打开 | 7 |
| X2 | 官方承认不是完美边界 | https://docs.openclaw.ai/gateway/sandboxing.md | A sandbox is not a perfect security boundary, but it greatly limits which files and processes a tool can reach. | 页面未标日期，2026-12-22 打开 | 7 |
| X3 | 默认值：mode off、scope agent、backend docker；后端 docker/podman/ssh/openshell/crabbox | https://docs.openclaw.ai/gateway/sandboxing/modes-scope-and-backend.md | \| Backend \| `agents.defaults.sandbox.backend` \| `docker`, `podman`, `ssh`, `openshell`, `crabbox` \| `docker` \| | 页面未标日期，2026-12-22 打开 | 7 |
| X4 | 进沙箱的只有命令和文件工具（及可选浏览器） | https://docs.openclaw.ai/gateway/sandboxing/what-gets-sandboxed.md | Commands and file tools: `exec`, `process`, `ls`, `read`, `write`, `edit`, `apply_patch` | 页面未标日期，2026-12-22 打开 | 7 |
| X5 | 插件和 MCP 工具在宿主机跑 | https://docs.openclaw.ai/gateway/sandboxing/what-gets-sandboxed.md | Plugins and MCP tools. The [sandbox tool policy](/gateway/sandbox-vs-tool-policy-vs-elevated) decides whether a sandboxed session can use them. | 页面未标日期，2026-12-22 打开 | 7 |
| X6 | Docker 默认无网络、只读根、去掉全部 capability、no-new-privileges | https://docs.openclaw.ai/gateway/sandboxing/docker-backend.md | By default, containers have no network, a read-only root, no Linux capabilities, and `no-new-privileges`. | 页面未标日期，2026-12-22 打开 | 7 |
| X7 | 挂 docker.sock = 交出宿主机 | https://docs.openclaw.ai/gateway/sandboxing/docker-backend.md | Do not mount the Docker socket into agent sandboxes. It gives them control of the host. | 页面未标日期，2026-12-22 打开 | 7 |
| X8 | SSH/OpenShell 下 workspaceAccess 不能让 shell 变只读 | https://docs.openclaw.ai/gateway/sandboxing/workspace-access.md | With SSH and OpenShell, `workspaceAccess` alone does not make files read-only for shell commands. That depends on the remote host or the OpenShell policy. | 页面未标日期，2026-12-22 打开 | 7 |
| X9 | SSH 后端的网络限制取决于远端主机 | https://docs.openclaw.ai/gateway/sandboxing/supported-capability-matrix.md | \| Network restriction \| `docker.network`; defaults to `"none"` \| Controlled by the remote host \| Controlled by the selected OpenShell policy \| | 页面未标日期，2026-12-22 打开 | 7 |
| X10 | 撤销权限不会停掉共享容器等，里面脱离的进程可能继续跑 | https://docs.openclaw.ai/gateway/sandboxing/modes-scope-and-backend.md | Revoking access does not stop shared containers, containers that also served someone else or that existed before the Gateway started, sandbox browsers, or other backends. Processes that were detached inside them can keep running. | 页面未标日期，2026-12-22 打开 | 7 |
| X11 | 三个开关分工：沙箱管在哪跑、工具策略管有没有、elevated 管 exec 能否出沙箱；deny 永远赢 | https://docs.openclaw.ai/gateway/sandbox-vs-tool-policy-vs-elevated.md | `deny` always wins. If `allow` is not empty, everything else is blocked. | 页面未标日期，2026-12-22 打开 | 7,8 |
| X12 | 禁 write/edit 不能让 shell 只读 | https://docs.openclaw.ai/gateway/sandbox-vs-tool-policy-vs-elevated.md | If `exec` is allowed, denying `write` or `edit` does not make shell commands read-only. | 页面未标日期，2026-12-22 打开 | 7,8 |
| X13 | 角色要求沙箱时，沙箱起不来就什么都不跑 | https://docs.openclaw.ai/gateway/operator-scopes.md | If the sandbox is unavailable, nothing runs. Work is never moved to the Gateway or a node. | 页面未标日期，2026-12-22 打开 | 7 |
| E1 | 两份策略取严 | https://docs.openclaw.ai/tools/exec-approvals.md | There are two policies: `tools.exec.*` in the OpenClaw config, and the approvals document on the host that runs the command. The **stricter** one wins. | 页面未标日期，2026-12-22 打开 | 8 |
| E2 | 一次批准覆盖：确切命令+cwd+环境+可执行文件，任一变了就拒 | https://docs.openclaw.ai/tools/exec-approvals.md | An approval covers one exact command, working directory, environment, and executable. If one of these changes before the command starts, for example a new executable earlier on `PATH`, the run is denied. | 页面未标日期，2026-12-22 打开 | 8 |
| E3 | 脚本文件内容变化也拒 | https://docs.openclaw.ai/tools/exec-approvals.md | For scripts, OpenClaw also checks that the script file did not change. | 页面未标日期，2026-12-22 打开 | 8 |
| E4 | 源码绑定字段：argv、cwd、agentId、sessionKey、envHash | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/infra/system-run-approval-binding.ts | binding: { argv: normalizeStringArray(params.argv), cwd: readNonBlankString(params.cwd) ?? null, agentId: normalizeNonEmptyString(params.agentId), sessionKey: normalizeNonEmptyString(params.sessionKey), envHash: envBinding.envHash, }, | 源码 main@0c0391f（2026-12-22） | 8 |
| E5 | 绑不住的命令形态（循环、管道、重定向等）直接拒并给改法 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/infra/system-run-approval-binding.ts | Approval can bind only simple commands. Retry as separate simple commands, one call each if needed, without loops, conditionals, subshells, background jobs, `$VAR`, `$(...)` or backtick expansion, redirects or heredocs. | 源码 main@0c0391f（2026-12-22） | 8 |
| E6 | 执行前再查一次策略，期间撤销就拒 | https://docs.openclaw.ai/tools/exec-approvals.md | OpenClaw checks the policy again just before the command starts. A change or revocation in the meantime denies it. | 页面未标日期，2026-12-22 打开 | 8 |
| E7 | 审批 30 分钟过期；轮次结束后迟到的批准不执行 | https://docs.openclaw.ai/tools/exec-approvals.md | Approvals expire after 30 minutes by default. If the turn ends first, a late approval does not start the command. | 页面未标日期，2026-12-22 打开 | 8 |
| E8 | 无人可批时默认拒 | https://docs.openclaw.ai/tools/exec-approvals.md | If a prompt is needed but no approval UI is available, `askFallback` decides (default: `deny`). | 页面未标日期，2026-12-22 打开 | 8 |
| E9 | 审批防手滑，不是用户间安全边界 | https://docs.openclaw.ai/tools/exec-approvals.md | Approvals reduce accidental damage. They are **not** a per-user security boundary, and an approved command can still change files. | 页面未标日期，2026-12-22 打开 | 8,10 |
| E10 | agent 不能批自己 | https://docs.openclaw.ai/tools/exec-approvals.md | This access never lets an agent approve its own action. | 页面未标日期，2026-12-22 打开 | 8 |
| E11 | allow-always 默认长期有效直到撤销 | https://docs.openclaw.ai/tools/exec-approvals.md | Grants last **until you revoke them** by default. | 页面未标日期，2026-12-22 打开 | 8 |
| E12 | 定时任务常设授权在任务定义变化时失效 | https://docs.openclaw.ai/tools/exec-approvals.md | the job is deleted or its definition changes, even if you change it back | 页面未标日期，2026-12-22 打开 | 8 |
| E13 | MCP 的 allow-always 覆盖任意参数 | https://docs.openclaw.ai/tools/exec-approvals.md | The grant covers that agent, server, and tool **with any arguments**. | 页面未标日期，2026-12-22 打开 | 8 |
| E14 | tools.exec.mode 五档：deny/allowlist/ask/auto/full | https://docs.openclaw.ai/tools/exec-approvals.md | \| `auto` \| Run allowlist matches; a reviewer model decides on the rest: allow once, deny, or ask you. \| | 页面未标日期，2026-12-22 打开 | 8 |
| E15 | 默认不审批（security=full, ask=off） | https://docs.openclaw.ai/gateway/security/trust-model.md | By default, commands on the Gateway and nodes run without approval (`security="full"`, `ask="off"`). This is intended for a single trusted operator. | 页面未标日期，2026-12-22 打开 | 8,10 |
| E16 | operator scopes 只在一个可信 Gateway 内分权，不隔离互不信任的人 | https://docs.openclaw.ai/gateway/operator-scopes.md | Both organize access inside one trusted Gateway; they do not isolate people who do not trust each other. | 页面未标日期，2026-12-22 打开 | 8 |
| E17 | 审批是独立 scope operator.approvals | https://docs.openclaw.ai/gateway/operator-scopes.md | \| `operator.approvals` \| Approval APIs, with an own-request restriction for invited session access. \| | 页面未标日期，2026-12-22 打开 | 8 |
| E18 | approvals scope 要当远程执行权限对待 | https://docs.openclaw.ai/tools/exec-approvals.md | `operator.write` does not include it. Treat this scope like remote command execution, and grant it with care. | 页面未标日期，2026-12-22 打开 | 8 |
| E19 | 权限模式限制文件工具，不限制命令能碰什么 | https://docs.openclaw.ai/gateway/permission-modes.md | The mode limits file tools, not what a command can touch. | 页面未标日期，2026-12-22 打开 | 8 |
| E20 | 聊天里回 yes 不算批 | https://docs.openclaw.ai/gateway/permission-modes.md | A reply such as "yes" does not approve anything. | 页面未标日期，2026-12-22 打开 | 8 |
| E21 | 漏洞：Allow Always 存成只按路径，换参数也放行（修于 2026.8.1） | https://github.com/openclaw/openclaw/security/advisories/GHSA-74gc-hg2m-79p9 | selecting Allow Always for one exact command persisted a path-only grant. | advisory 发布 2026-09-11 | 8,10 |
| E22 | 漏洞：授权没绑 cwd | https://github.com/openclaw/openclaw/security/advisories/GHSA-3mq7-q27j-mq7q | Reusable exec approvals matched a command's arguments without binding the working directory. | advisory 发布 2026-09-11 | 8,10 |
| E23 | 漏洞：审批界面截断长命令，执行的是全文 | https://github.com/openclaw/openclaw/security/advisories/GHSA-xww8-gqvh-92x9 | could show a shortened command in the approval UI while keeping the full original command for execution. | advisory 发布 2026-05-28 | 8,10 |
| E24 | 漏洞：批准时与执行时解析出的 argv 不同 | https://github.com/openclaw/openclaw/security/advisories/GHSA-2j8v-hwgc-x698 | could approve one resolved argv shape and rebuild another for execution. | advisory 发布 2026-05-28 | 8,10 |
| E25 | 漏洞：审批超时回退绕过了必须显式批准 | https://github.com/openclaw/openclaw/security/advisories/GHSA-q2gc-xjqw-qp89 | The approval-timeout fallback could allow inline eval commands that strictInlineEval was meant to require explicit approval for. | advisory 发布 2026-04-08 | 8,10 |
| E26 | 漏洞（2026-11-19）：受限 agent 经 openclaw 工具改持久配置不审批 | https://github.com/openclaw/openclaw/security/advisories/GHSA-pw3x-g8v8-fvj2 | the `openclaw` tool could apply persistent configuration changes without approval when tool policy denied execution and file writes. | advisory 发布 2026-11-19 | 8,10 |
| E27 | issue（open）：子 agent/定时任务里审批卡发不出，实测 71/71 被秒取消 | https://github.com/openclaw/openclaw/issues/163794 | 71/71 background approval requests cancelled <2 s, 0 shown | issue 创建 2026-10-02，open | 8 |
| E28 | issue（open）：子里、子回报轮、yield 恢复轮都发不出插件审批 | https://github.com/openclaw/openclaw/issues/172198 | No `plugin.approval.requested` event reaches any client in these cases | issue 创建 2026-10-14，open | 8 |
| E29 | issue（open，2026-12-10）：子结果投递超时一次后丢失 | https://github.com/openclaw/openclaw/issues/217580 | The direct completion announce fails once with `gateway request timeout for agent` and is not retried. | issue 创建 2026-12-10，open | 1 |
| | 【核对更正】不是“超时一次就丢”。原文是两步：直接通知超时一次、不重试；转成的排队输入又在下次重启时被取消（Queued input sender has no current human principal）。结果仍在子会话记录里，报告者要求的修法正是从子记录补投。所以它支持 R3 的“从子日志补投”，但不能当作“内存队列会丢”的证据。 | | | | |
| E30 | issue（已修）：重启时两次孤儿扫描把同一子续跑两遍 | https://github.com/openclaw/openclaw/issues/103724 | two uncoordinated orphan-recovery scans can dispatch two independent resume turns for the same child session | issue 创建 2026-07-10，closed（completed） | 1 |
| E31 | 漏洞：受限子 agent 开 ACP 子会话丢了深度/数量等限制 | https://github.com/openclaw/openclaw/security/advisories/GHSA-q3jj-46pq-826r | A restricted subagent spawning an ACP child session could fail to carry forward subagent-only constraints such as depth, child-count limits, control scope, or target-agent restrictions. | advisory 发布 2026-04-23 | 1,8,10 |
| E32 | 漏洞：聊天级 tools.allow 管不到 Codex 自带的 shell/文件工具 | https://github.com/openclaw/openclaw/security/advisories/GHSA-wwcw-jfpp-gpxw | did not restrict shell, process, file, and patch tools owned by the Codex app-server runtime. | advisory 发布 2026-09-11 | 2,8,10 |
| M1 | 记忆 = 工作区里的 Markdown 文件 | https://docs.openclaw.ai/concepts/memory.md | OpenClaw remembers things by writing plain Markdown files in your agent's workspace | 页面未标日期，2026-12-22 打开 | 9 |
| M2 | 默认索引在 per-agent SQLite（索引 MEMORY.md、USER.md、memory/*.md） | https://docs.openclaw.ai/concepts/memory-builtin.md | OpenClaw indexes `MEMORY.md`, `USER.md` if it exists, and `memory/*.md`. | 页面未标日期，2026-12-22 打开 | 9 |
| M3 | 记忆不执行策略 | https://docs.openclaw.ai/concepts/memory.md | Memory does not enforce policy. Use approval settings and sandboxing for hard limits | 页面未标日期，2026-12-22 打开 | 9 |
| M4 | 每条索引记忆记来源类别 | https://docs.openclaw.ai/concepts/memory-architecture.md | \| `untrusted` \| It came from web pages, tool output, or other people in a group chat, or its source is unknown \| | 页面未标日期，2026-12-22 打开 | 9 |
| M5 | 内容不能改自己的来源 | https://docs.openclaw.ai/concepts/memory-architecture.md | Text in a memory cannot change its origin. | 页面未标日期，2026-12-22 打开 | 9 |
| M6 | 一轮里出现网络内容后，该轮之后写的都算 untrusted | https://docs.openclaw.ai/concepts/memory-architecture.md | When a tool returns content from the network, everything the agent writes in the rest of that turn counts as `untrusted`, even if you started the turn. | 页面未标日期，2026-12-22 打开 | 9 |
| M7 | MEMORY.md/USER.md 不检查植入指令 | https://docs.openclaw.ai/concepts/memory-architecture.md | Anyone who can edit the workspace can change what the agent remembers, and `MEMORY.md` and `USER.md` are not checked for planted instructions. | 页面未标日期，2026-12-22 打开 | 9,10 |
| M8 | 常驻注入只来自 MEMORY.md/USER.md；日记和 transcript 不会自动注入 | https://docs.openclaw.ai/concepts/memory-architecture.md | Only `MEMORY.md` and `USER.md` entries can be added by triggers. Daily notes and transcripts never are, so unchecked content does not enter ordinary turns. | 页面未标日期，2026-12-22 打开 | 9 |
| M9 | 忘记按会话来源传播，并标记会话防止重新索引 | https://docs.openclaw.ai/concepts/memory-provenance.md | `openclaw memory forget` removes the memories that chosen sessions produced. It also marks those sessions as forgotten, so later indexing does not restore them. | 页面未标日期，2026-12-22 打开 | 9 |
| M10 | 忘记不删原始 transcript、自由编辑和副本 | https://docs.openclaw.ai/concepts/memory-provenance.md | It does not delete original session transcripts, every freeform memory edit, or copies outside the memory stores it scans. | 页面未标日期，2026-12-22 打开 | 9 |
| M11 | 混合来源的条目整条删 | https://docs.openclaw.ai/concepts/memory-provenance.md | An entry with any selected source is removed whole, even when it also has other sources. | 页面未标日期，2026-12-22 打开 | 9 |
| M12 | 改写/转述、备份删不掉 | https://docs.openclaw.ai/concepts/memory-provenance.md | **Paraphrases and other copies.** Exports, backups, other plugins' stores, and copied files stay. | 页面未标日期，2026-12-22 打开 | 9 |
| M13 | 会话搜索只搜 user/assistant 文字 | https://docs.openclaw.ai/concepts/session-search.md | Only user and assistant text is searchable. Tool results, reasoning, and images are not. | 页面未标日期，2026-12-22 打开 | 9 |
| M14 | 默认可搜所有 agent、所有人的会话且不打码 | https://docs.openclaw.ai/concepts/session-search.md | By default (`tools.sessions.visibility: "all"`), an unsandboxed agent can search sessions of every agent on the Gateway, including other people's conversations. Excerpts are not masked and can contain credentials. | 页面未标日期，2026-12-22 打开 | 9,10 |
| M15 | 压缩前默认跑一轮静默记忆落盘 | https://docs.openclaw.ai/concepts/memory.md | Before [compaction](/concepts/compaction) summarizes your conversation, OpenClaw runs a silent turn that reminds the agent to save important context to memory. This is on by default. | 页面未标日期，2026-12-22 打开 | 9 |
| M16 | Dreaming（后台整理）在 2026.12.15 之后移除 | https://docs.openclaw.ai/concepts/memory.md | Dreaming is removed after stable `2026.12.15` and beta `2026.12.18-beta.1`. | 页面未标日期，2026-12-22 打开 | 9 |
| M17 | 2026-12-17 合入：撤掉按文件的记忆隔离，原因是它要第二套资源身份账本并引出回归 | https://github.com/openclaw/openclaw/pull/225963 | Automatic per-file memory quarantine prevented ordinary workspace memory from loading and made normal reads, writes, remote copies, and recovery depend on a second resource-identity ledger. | PR 合入 2026-12-17 | 9,10 |
| M18 | 漏洞：受限发送者的文字进记忆时丢了来源，后台任务以更大权限读到 | https://github.com/openclaw/openclaw/security/advisories/GHSA-62qm-6fjj-6g23 | Session-derived memory could lose the originating requester's restrictions before later dreaming runs processed it. | advisory 发布 2026-09-11 | 9,10 |
| Z1 | 一个 Gateway 一个信任边界 | https://docs.openclaw.ai/gateway/security/trust-model.md | One Gateway cannot isolate people who do not trust each other. | 页面未标日期，2026-12-22 打开 | 10 |
| Z2 | 提示注入本身不算漏洞 | https://docs.openclaw.ai/gateway/security/trust-model.md | Prompt injection without a policy, auth, or sandbox bypass. | 页面未标日期，2026-12-22 打开 | 10 |
| Z3 | 假设模型会被骗，靠工具策略/审批/沙箱/白名单兜底 | https://docs.openclaw.ai/gateway/security/prompt-injection.md | Rely on tool policy, approvals, sandboxing, and allowlists for anything you could not afford to lose. | 页面未标日期，2026-12-22 打开 | 10 |
| Z4 | 外部内容加不可信包裹，但不能代替访问控制 | https://docs.openclaw.ai/gateway/security/prompt-injection.md | This helps the model but does not replace access control, approvals, or sandboxing. | 页面未标日期，2026-12-22 打开 | 10 |
| Z5 | 建议用无工具/只读的读者 agent 读不可信内容 | https://docs.openclaw.ai/gateway/security/prompt-injection.md | Let an agent with no tools, or read-only tools, summarize untrusted content for your main agent. | 页面未标日期，2026-12-22 打开 | 10 |
| Z6 | 漏洞：webhook 载荷进了可信 System 通道 | https://github.com/openclaw/openclaw/security/advisories/GHSA-jf56-mccx-5f3f | Authenticated `/hooks/wake` and mapped `wake` payloads are promoted into the trusted `System:` prompt channel. | advisory 发布 2026-04-08 | 10 |
| Z7 | 形式化模型不验证实现代码，且模型仓库目前访问不到 | https://docs.openclaw.ai/security/formal-verification.md | This is **not** a proof that OpenClaw is secure. The models do not verify the TypeScript implementation. | 页面未标日期，2026-12-22 打开 | 10 |
| B23 | 嵌入式 harness：内置 runtime 加 codex/copilot/muse 插件 | https://docs.openclaw.ai/concepts/agent-runtimes.md | **Embedded harnesses** run inside OpenClaw's agent loop: the built-in `openclaw` runtime, and plugins such as `codex`, `copilot`, and `muse`. | 页面未标日期，2026-12-22 打开 | 2 |
| B24 | CLI 后端：起本地 CLI 进程 | https://docs.openclaw.ai/concepts/agent-runtimes.md | **CLI backends** run a local CLI process, such as `claude-cli`. | 页面未标日期，2026-12-22 打开 | 2 |
| C23 | 源码常量：账单停用是 base 10 分钟、上限 24 小时的指数退避 | https://github.com/openclaw/openclaw/blob/0c0391f198c6db7729b99a9152be3951428d2a38/src/agents/auth-profiles/usage-failure-state.ts | billing: { baseMs: 10 * 60 * 1000, maxMs: 24 * 60 * 60 * 1000, }, | 源码 main@0c0391f（2026-12-22） | 3 |
| P18 | 原生插件按能力类型注册（含渠道） | https://docs.openclaw.ai/plugins/architecture.md | Native plugins register one or more capability types: | 页面未标日期，2026-12-22 打开 | 4 |
| P19 | 清单里直接声明 skills 目录 | https://docs.openclaw.ai/plugins/manifest.md | \| `skills` \| `string[]` \| Skill directories, relative to the plugin root. | 页面未标日期，2026-12-22 打开 | 4 |
| P20 | 清单里直接声明静态 MCP server | https://docs.openclaw.ai/plugins/manifest.md | \| `mcpServers` \| `Record<string, object>` \| Static MCP servers available while the plugin is enabled. | 页面未标日期，2026-12-22 打开 | 4 |
| E33 | issue（2026-11-17 已关为 completed）：子 agent 注册不了 exec 审批 | https://github.com/openclaw/openclaw/issues/167472 | the exec approval cannot be registered. The tool call fails with: | issue 创建 2026-10-08，closed（completed，2026-11-17） | 8 |
| E34 | 现文档：定时任务审批发到控制台/App/API 客户端，不发 TUI 和聊天渠道，没人在就拒 | https://docs.openclaw.ai/tools/exec-approvals.md | When an automation (cron job) on the Gateway needs approval, the request goes to the Control UI, the macOS, iOS, and Android apps, and API clients with the `approvals` or `exec-approvals` capability. It does not go to the TUI or chat channels. If no reviewer is connected, the request is denied | 页面未标日期，2026-12-22 打开 | 8 |
| X15 | Crabbox 后端不支持 docker.binds 和沙箱浏览器 | https://docs.openclaw.ai/gateway/sandboxing/crabbox-backend.md | `sandbox.docker.binds` have no effect, and the sandboxed browser is not supported. | 页面未标日期，2026-12-22 打开 | 7 |
| X14 | 另有 Windows 专用的 MXC 沙箱插件 | https://docs.openclaw.ai/plugins/reference/mxc.md | OS-level sandboxed tool execution via MXC: runs commands in a Windows ProcessContainer with configured MXC policy files. | 页面未标日期，2026-12-22 打开 | 7 |

## 二、每个问题的答案

### 1. 多 agent 与子 agent
- **身份/工作区/绑定**：一个 agent = 工作区 + agentDir（凭证、模型）+ 会话库（A1）。工作区只是默认目录，不是隔离（A2）。绑定只决定“哪个 agent 接这条消息”，不给权限（A5）；越具体越优先，同级按配置顺序（A6），匹配不到且无默认就报错（A7）。团队只是一个预设：协调者派活，其他角色不再派（A8）。
- **深度/并发**：深度默认 5、活跃子数 5、并发 8，都按“发起会话”计（A10、A11），没有全局总上限（A12）；运行超时默认不超时（A13）。
- **结果怎么送回**：子默认隔离、结果交给父复核（A9）；父忙就排队、只投一次（A14）；状态来自运行时而非模型文字（A18）；投不出去保留，7 天后转失败通知（A19）。
- **父会话死了**：上送给父的请求者（A15）；父聊天被重置/压缩投到当前会话，被删则丢弃，完全重置会取消子（A16）；父那一轮跑不起来就把终态写进父历史（A17）；父正常结束不停子（A22）；重启：优雅关机续跑，崩溃不续跑并标 `execution=unknown`（A20、A21）。
- **默认不给子的工具**：gateway、openclaw（改配置）、message、sessions_send 等（A23），到深度上限再去掉派生和会话查看（A24、A26），加不回来（A25）；权限在创建时定格（A27）；完成回报不带原发起人权限（A28）。凭证：按子自己的 agent id 取，共享凭证永远兜底（A29）；只加载 AGENTS.md（A30）。
- **别人踩过的坑**：子结果投递超时一次就丢（E29，open）；重启时同一子被续跑两遍、副作用翻倍（E30，已修）；子 agent/定时任务里审批卡发不出、静默拒绝（E27、E28，2026-12-22 仍 open；同类的 exec 审批问题 E33 已关为 completed；Swarm 子 agent 是设计如此 A31）；受限子开 ACP 子会话丢了限制（E31）；跨 agent 默认能互读且不打码（A3、A4）。

### 2. 换执行器
- runtime（谁跑模型循环）和 provider、model 是三件事（B1）。三类接法：插件 harness（Codex、Copilot、Muse，嵌入式，B23）、CLI 后端（起本地 CLI，如 claude-cli，B24）、ACP（经 acpx 接 Claude Code、Gemini CLI、Cursor 等，B10）。
- **谁拥有会话**：Codex 时主历史归 Codex thread、复制回 OpenClaw，压缩归 Codex（B2、B3）；harness 把原生会话 id 存插件状态并镜像可见输出（B9）；ACP 裸 harness 会话归发起 agent，配置成 agent 的归它自己（B11）。
- **谁拥有权限**：原生 agent 用自己的权限，OpenClaw 管不到内部工具（B16、B21）；OpenClaw 自己提供的工具仍过策略和审批（B20）。
- **不静默切换**：一轮开跑后不换 runtime；harness 失败不换别的重跑（B4、B5、B6）；harness 接口是实验性的（B7）。
- **官方承认的限制**：ACP 跑在宿主机、不在沙箱（B12）；exec deny 对它无效（B13）；在目录里开 ACP 等于信任该目录里的 MCP/hooks（B14）；沙箱父会话禁开 ACP（B15）；acpx 默认读放行、写/执行要问，没通道就中止（B17、B18）；Full access 下自动批（B19）；受限运行关掉 Claude 原生工具和本地定制（B22）；harness 不能声明“完整执行工具策略”时，受限轮次直接拒（B8）。坑：聊天级工具白名单曾管不到 Codex 自带 shell（E32）。

### 3. 模型降级
- **顺序**：同模型重试（限流最多 16 次尝试，C13）→ 换账号 → 换模型（C1）。
- **触发**：auth、限流、账单、过载、超时、model_not_found、压缩后仍超长（且可安全重复）、部分安全拒答、以及其他认不出的错误（C4、C5）。
- **不触发**：用户取消、正常结束但不完整、请求本身超过上限（C4、C5）、本地清理类错误（C6）、可能已发生不可重复动作（C3）、显式一次性模型或模型锁（C17）。
- **冷却**：限流按 provider 给的时间；其他 30s→1m→5m（C7–C9）；账单/永久认证停用 10 分钟（C10）；限流按模型、账单按账号（C11）；跨重启保留（C12）。源码常量里账单是 base 10 分钟、上限 24 小时的指数退避（C23），文档写的是每次 10 分钟（C10）；两者在什么情况下不同，我没有跑代码验证。
- **凭证轮换**：会话默认粘同一账号（保提示缓存，C14）。
- **会不会粘住**：降级默认只管当轮（C2）；限流后粘 10 分钟、累计最长 30 分钟；安全拒答后粘到 /new（C15、C16）。换模型后交给缩短历史并带上已做的工具调用（C19）。定时任务可单独配 fallbacks（C18）；脚本编排每个子调用可指定 model（A32）。
- **坑**：降级钉死不回主模型（C22，2026.9.2 报告，closed not_planned；当前文档写的是有时限粘性，我没有验证该 issue 现在能否复现）；降级把主 provider 的 key 发给另一家（C21）。

### 4. 插件
- **清单**：`openclaw.plugin.json`，只要求 `id` 和 `configSchema`（P1、P2）；放身份、配置 schema、能力归属（`contracts`）、providers/channels/skills/mcpServers 等静态信息（P19、P20），运行时注册放代码（P3）。
- **能力**：原生插件按能力类型注册（P18）；同页表里列了文本推理、CLI 后端、embedding、语音、图像、网页抓取/搜索、渠道、迁移等。
- **装的时候跑不跑代码**：读清单校验不执行代码（P1）；npm 依赖脚本不跑（P6）；但 Gateway 开着时装完立即生效（P7），原生插件进程内、无沙箱（P4、P5）。第三方装前要过能力同意（P8），可加自定义 installPolicy，出错即拦（P9）。
- **兼容**：Agent Plugins/Codex/Claude/Cursor 四种包（P10），不在进程内加载其模块（P11）；skills、部分 hook 包、MCP、（Claude）LSP/settings 有映射；Claude `hooks.json`、Cursor 的 agents/hooks/rules 只识别不执行（P12、P13）；Claude 的 commands/agents 当 skill（P14）。
- **坑**：setup 模式发现曾加载不可信工作区插件（P17）；stdio MCP 仍是宿主机子进程（P15、X5）。

### 5. Skills
- **格式**：SKILL.md，AgentSkills 规范（S1）。
- **优先级**：工作区 > 项目 .agents > 个人 > managed > workshop > 内置 > 额外目录/插件（S2、S3，完整表在同页）。
- **限制可用**：`metadata.openclaw.requires`（bins/env/config）和 os（S4）；per-agent 白名单是最终集合（S5），但挡不住 shell（S6）。
- **成本与查找**：每个约 97 字符加名字描述（S7），放不下的走搜索工具（S8）。
- **自己写 + 人批**：默认 `auto` 直接生效、可撤销（S10）；要人批得设 `propose`，草稿不加载（S11）；用户开口要它学时任何模式都能直接写（S12）；写入过扫描（S13）；沙箱里没这个工具（S14）；后台复盘按 10 次模型调用触发（S15）。
- **坑**：agent 传 `apply: true` 绕过 pending 审批（S16）。

### 6. 工具太多
- Tool Search 默认开（T1）：名字目录 + search/describe/dispatch 三个控制工具（T3）；MCP schema 总量小就直接给全（T7）。
- Code Mode：模型写 JS 调工具（T9），默认按模型白名单启用（T12），Node 执行器不是安全边界（T10），起不来就失败（T11）。
- 安全不靠隐藏：选择器只改展示、最终调用照走策略和审批（T5、T6）。
- **坑**：工具少时更贵（T2）；排序是词法的，非英文查询基本查不到（T4）；间接调用丢调用者授权（T13，open）。

### 7. 沙箱
| 后端 | 挡什么 | 挡不住/限制 |
|---|---|---|
| Docker/Podman | 命令和文件工具在容器里；默认无网络、只读根、无 capability（X6） | 插件/MCP 在宿主机（X5）；挂 docker.sock 等于交出宿主机（X7）；共享容器里脱离的进程不随撤权停止（X10） |
| SSH | 在另一台机器上跑 | 网络和只读性取决于远端（X8、X9） |
| OpenShell | 托管沙箱 | 同上，取决于其策略（X8、X9） |
| Crabbox | 云端临时机 | 浏览器和 docker.binds 不支持（X15） |
| MXC（插件） | Windows ProcessContainer（X14） | 仅 Windows |

- **默认**：关（X1）；开启后默认 mode off/scope agent/backend docker（X3）。只沙箱命令和文件工具（X4）。官方说不是完美边界（X2）。三个开关分工、deny 永远赢（X11）；允许 exec 时禁 write 没用（X12）；角色要求沙箱时起不来就什么都不跑（X13）。
- macOS 原生沙箱（seatbelt 一类）：在我读的沙箱文档页里**没查到**。

### 8. 审批
- **两层策略取严**（E1），五档模式（E14）。
- **同一次批准** = 确切命令 + cwd + 环境 + 可执行文件 +（脚本）文件内容（E2、E3）；源码绑定 argv、cwd、agentId、sessionKey、envHash（E4）；绑不住的形态直接拒并告诉模型怎么改（E5）；执行前复查策略（E6）。
- **时效**：30 分钟过期、轮次结束后迟批无效（E7）；无人可批默认拒（E8）；定时任务审批现在发到控制台/App，不发聊天渠道（E34）。allow-always 默认长期有效（E11）；定时任务授权在任务定义改动后失效（E12）；MCP 的 allow-always 不看参数（E13）。
- **operator scopes**：审批单独一个 scope（E17），要当远程执行权限对待（E18）；只在一个可信 Gateway 内分权（E16）；agent 不能批自己（E10）；聊天里回 yes 不算（E20）。
- **官方限制**：审批只防手滑，不是安全边界（E9）；默认根本不审批（E15）；权限模式限制不了命令能碰什么（E19）。
- **坑（issue）**：后台运行发不出审批（E27、E28 open；E33 已修；我没有实测现版本）。
- **坑（advisory）**：按路径持久化授权（E21）；没绑 cwd（E22）；界面截断（E23）；批准与执行 argv 不一致（E24）；超时回退放行（E25）；改配置绕过审批（E26）。

### 9. 记忆
- Markdown 文件是本体（M1），索引在 per-agent SQLite（M2）；记忆不执行策略（M3）。
- **来源**：owner/agent/untrusted/system 四类（M4），内容改不了来源（M5），一轮里见过网络内容后写的都算 untrusted（M6）。常驻注入只来自 MEMORY.md/USER.md（M8），但这两个文件不查植入（M7）。
- **忘记**：按会话来源删衍生数据并打墓碑防重建（M9）；混合来源整条删（M11）；不删原始 transcript、自由编辑、转述、备份（M10、M12）。
- **会话搜索**：只搜 user/assistant 文字（M13）；默认能搜所有 agent 且不打码（M14）。
- 压缩前默认做一次记忆落盘（M15）；后台整理 Dreaming 已移除（M16）。
- **坑**：按文件做记忆隔离最后整个撤掉（M17：它要维护第二套资源身份账本；修这套账本的 #215765 于 2026-12-17 00:31 合入后又引出加载回归，同日 17:32 的 #225963 把整套隔离撤了）；记忆丢来源后被后台任务以更大权限执行（M18）。

### 10. 公开漏洞和官方限制
- 我用 `gh api --paginate repos/openclaw/openclaw/security-advisories` 在 2026-12-22 拉到 723 条：critical 14、high 250、medium 390、low 69（这是我对接口返回的计数，网页 https://github.com/openclaw/openclaw/security/advisories）。我只打开读了下面引用的十几条，其余只看过标题。
- 官方边界：一个 Gateway 一个信任边界（Z1）；纯提示注入不算漏洞（Z2）；靠工具策略/审批/沙箱/白名单兜底（Z3、Z4）；建议读者 agent（Z5）；形式化模型不验证实现（Z7）。
- 按类型归纳（归纳是我的）：
  1. 衍生上下文丢限制：子→ACP（E31）、记忆→后台（M18）。
  2. 某条旁路没过同一道门：Codex 原生工具（E32）、skill 审批参数（S16）、改配置工具（E26）、间接派发丢授权（T13，功能 bug）。
  3. 批准的和执行的不是同一个东西：E21–E25。
  4. 不可信输入进了可信通道：Z6。
  5. 凭证发错对象：C21。
  6. 自动加载项目/工作区里的可执行配置：B14、P17。

## 三、给我们的建议

> 标“拿不准”的是我没有足够证据定的。数字类建议是取舍，不是来源结论。

**R1 身份与绑定：agent 只是一条配置数据（id、工作区、模型链、工具策略、记忆范围）；绑定只做“渠道会话 → agent”精确匹配 + 一个默认，匹配不到就报错。**
为什么：单用户单消息渠道，九级优先级用不上；“绑定不给权限”要保留。没选：照搬 OpenClaw 的 peer/guild/role 优先级链（过度工程）；每个 agent 一个进程（单用户下不解决问题）。依据 A1、A5、A6、A7。

**R2 会话可见性默认最小：自己 + 自己派出的子树；跨 agent 要显式授权。**
为什么：默认全可读且不打码，是 OpenClaw 为“一个可信操作者”选的默认；我们以后有个人助手（读邮件、网页），同一底座里混可信度。没选：默认 all。依据 A3、A4、M14。

**R3 子 agent：每个子一份自己的事件日志；父日志记 spawn（子 id、能力快照）和“已收到结果”回执；投递状态由两份日志推出来，重启后内核纯函数发现“子已终态而父无回执”就补投，按子 id 去重。**
为什么：我们的日志天然能做幂等，不需要内存投递队列和 cleanup 状态机。没选：内存队列 + 超时重试 + 清理状态（OpenClaw 在这里出过丢结果和双续跑）。依据 A14、A19、A20、E29、E30。
附带：状态取运行时（A18）；崩溃后有未闭合工具调用标 unknown，不自动重做（A21）；父结束默认不停子，停父连停（A22）。

**R4 子的权限 = 父在创建时的快照再收窄，写进日志；默认不给子：改配置/装包、对外发消息、定时任务；到深度上限不给派生工具。深度默认 2、设一个全局并发上限、超时默认非零。（三个默认值拿不准，需实测）**
为什么：权限快照可审计、重放一致；OpenClaw 没有全局上限且默认不超时。没选：子实时继承父当前策略（重放不确定）；深度 5（单用户成本和可读性差，拿不准）。依据 A10、A12、A13、A23–A27、E31。

**R5 审批从任何深度、任何触发源都走同一条路：子/定时任务要审批时写一条“待审批”事件并挂起，控制台和消息渠道汇总展示；不按连接 scope 决定能不能发起。**
为什么：这是 OpenClaw 反复踩的坑（有用户实测后台请求全部被秒取消，插件审批那两条 issue 到今天仍 open）。没选：后台一律拒（会让长期 agent 没法干活）；后台自动放行。依据 E27、E28、E33、A31。

**R6 团队 = 预设配置（协调者 + 几个 allowAgents 为空的角色），不做团队引擎。**
依据 A8。没选：专门的团队/群聊抽象（没有需求证据）。

**R7 外部执行器（Claude Code、Codex）Phase 1.5 不做。以后要做就作为一种“子运行”/Tool 接入，登记时写明谁拥有历史、压缩、工具、审批；默认视为宿主机无沙箱、要用户显式授权；只镜像事件，不假装我们能管它内部。（拿不准：你的目标清单没列它，若编程工厂第一天就要，需要改这条。）**
为什么：这层在 OpenClaw 是实验性接口，而且旁路问题多。没选：做成 Provider（它自带循环和工具，语义不对）；做 harness 插件 SDK（过度工程）。依据 B5、B7、B8、B12–B16、E32。

**R8 降级：Provider 返回有限个错误类别（限流、过载、服务端、超时、认证、账单、超长、拒答、请求无效、模型不存在、取消），内核纯函数按日志决定重试/换模型；每次切换写事件（原模型、新模型、原因）并让用户看得到。**
具体规则：取消、请求无效、请求超上限不降级；一步内有结果未知的动作不降级，步与步之间（工具结果已入日志）可以换；默认只管当轮，限流后短时粘住（10/30 分钟可照抄）；冷却 30s/1m/5m，有 retry-after 用它；冷却写日志或状态文件，跨重启。认不出的错误**不**直接降级，先同模型有限重试（与 OpenClaw 不同：认不出就换模型可能把请求发到更贵或别家，拿不准）。
没选：多账号轮换（单用户先一个 provider 一把 key，拿不准你是否要订阅+API 备份）；永久粘住（C22 的抱怨）。依据 C1–C8、C12、C15、C19、C20、C22。

**R9 降级和每步换模型时，凭证跟 (provider, endpoint) 绑定，类型上不允许把 A 的 key 传给 B；工作流每步可写 model + fallbacks，[] 表示不降级，显式单模型默认不降级；降级对 embedding/摘要等辅助调用同样适用这条。**
依据 C17、C18、C21、A32。没选：全局一把“当前 key”。

**R10 能力包 = 一个目录 + 静态清单（读清单不执行代码）+ skills + MCP 配置；第三方代码只以子进程/MCP 方式跑，不做进程内动态库插件；安装不跑脚本、固定版本和哈希、启用前展示它要什么。**
为什么：进程内插件等于给任意代码执行；Rust 动态加载本身也麻烦。没选：原生插件市场、installPolicy 钩子（单用户过度）。依据 P1、P4–P9、P16。
兼容：只承诺读 Claude/Codex 包里的 skills 和 MCP 配置，hooks 只识别不执行，清单里如实标“未接入”。依据 P10–P14。

**R11 Skills：直接用 SKILL.md（AgentSkills）；来源优先级三层：工作区 > 用户 > 能力包；可用条件 bins/env/os；agent 写的 skill 默认进草稿目录、不加载，用户经 CLI/控制台批准时按内容哈希晋升。agent 的工具里没有任何“应用”参数。**
为什么：长期运行的个人 agent，自动改自己的指令会把一次注入变成持久行为；批准入口和 agent 工具分开可避免 S16 那类绕过。没选：OpenClaw 默认的 auto+撤销（灵活但靠事后发现；可以以后作为用户开关）；后台复盘（成本，先不做）。依据 S1、S2、S4、S10–S16、M18。

**R12 工具查找：先直接给 schema；超过一个字节预算才切到 名字目录 + search/describe/call；call 走和直接调用完全相同的代码路径（同一授权上下文、审批、钩子）。不做 Code Mode。**
为什么：工具少时查找反而贵；间接派发丢授权是已发生的 bug；脚本执行器又是一个要沙箱的东西。没选：Code Mode、向量检索。中文用户注意词法检索查不到中文：要么让描述带中文关键词，要么提示模型用英文查。依据 T2–T7、T10、T11、T13。

**R13 沙箱：Env 只做两个实现——宿主机、本地容器（docker/podman，无网络、只读根、去 capability、绝不挂 docker.sock）。默认：用户本人直接会话用宿主机 + 写/执行审批；后台、定时、渠道来的、子 agent 优先容器，要求沙箱而起不来就失败。清楚写明 MCP/插件不在沙箱里。**
为什么：默认关 + 默认不审批两个叠在一起对我们太松；全部强制容器又丢灵活。没选：SSH/云后端（本机优先，不需要）；macOS 原生沙箱（没查 OpenClaw 有做法，拿不准，需另查）。依据 X1–X7、X11–X13、E15。

**R14 审批：批准对象 = 落进日志的那份结构化调用（工具名、规范化参数、cwd、环境哈希、执行环境、agent、会话；脚本加内容哈希），执行的就是这份，不重新解析；界面不截断（太长就要求展开全文）；默认一次性；“以后都允许”只按精确参数+cwd（MCP 同样），有期限可撤销；超时=拒绝；agent 不能批；聊天里自然语言“好的”不算；执行前复查策略；改自身配置永远要批。**
为什么：每条对应一个公开漏洞类型。没选：shell 语法树分析 + 通配 allowlist（OpenClaw 在这上面漏洞最多，过度工程；命令复杂就每次问或丢进沙箱）；模型自动审批档（先不做）。依据 E2–E8、E10、E11、E13、E20–E26。

**R15 本地 API 只分两种权限：读/操作 与 审批；agent 进程和工具拿不到审批令牌。不做角色体系。**
依据 E10、E16–E18。没选：完整 operator scopes/roles（单用户过度）。

**R16 记忆：Markdown 为本体 + 可重建的 SQLite 全文索引；每条带来源（会话 id、事件 id、可信级别），可信级别由日志推出（本轮见过网络/外部内容则为不可信）；不可信条目不自动注入，后台整理必须带着来源走。**
为什么：来源跟着日志走，不另建账本。没选：按文件隔离+独立资源身份账本（OpenClaw 用过、后来整套撤掉）；向量检索（先不做，拿不准）。依据 M1、M2、M4–M9、M17、M18。

**R17 忘记：追加墓碑事件 → 删衍生记忆和索引 → 重建时跳过；真正抹除只能删整份会话日志，并在界面上说清删不掉的东西（转述、备份、手改文件）。**
为什么：我们的日志只追加，逐条改写会破坏重放。依据 M9–M12。拿不准：是否需要“日志内容擦除”（密钥误入日志时），这是我们自己的问题，OpenClaw 没给答案。

**R18 会话搜索只搜 user/assistant 文本，默认只搜自己这个 agent。** 依据 M13、M14。

**R19 把第 10 问的六类问题写成不变量测试：子/记忆/定时的权限不大于来源；每条执行旁路过同一道门；批准物=执行物；不可信内容不进 system；凭证不跨 provider；不自动执行工作区里的 hooks/MCP 配置。**
为什么：比事后打补丁便宜；不需要形式化建模（OpenClaw 的模型也不验证实现）。依据 E21–E26、E31、E32、M18、Z6、Z7、C21、B14、P17。

## 没查到 / 没做
- macOS 原生沙箱后端在 OpenClaw 沙箱文档页里没查到。
- 723 条 advisory 只读了引用到的十几条。
- ACP 协议规范本身、AgentSkills 规范、agent-plugins.org 标准页面没有打开，只引用了 OpenClaw 对它们的描述。
- docs.openclaw.ai 页面没有日期和版本号；最新稳定版是 v2026.12.17（2026-12-21 发布），文档可能含尚未发版的内容。源码引用固定在 main@0c0391f198。
