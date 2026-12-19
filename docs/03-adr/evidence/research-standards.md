# 外部标准与事实核验笔记（research-standards）

核验日期：2026-12-10。方法：只读一手来源（官方规范、官方文档、官方仓库、GitHub/crates.io/npm API、真实公开 PR）。每行带 URL 与所见版本/日期。打不开或文档没写的，一律标「未核实」，不凭记忆补。未运行 cargo。未把任何人名、邮箱、公司或私有项目名放进请求。

状态记号：`已核` = 本次打开原文确认；`未核实` = 没有一手证据。

---

## 0. 先说结论（对"三处是否过度设计"的相关证据）

本次研究只提供外部事实，不直接裁决 crate 怎么划分。但有三条外部事实与那三处建议直接相关：

| 议题 | 外部事实 | URL | 含义 |
|---|---|---|---|
| no_std | 官方 Rust MCP SDK `rmcp` 的 tokio、futures、serde_json、sha2、tracing、indexmap、jiff、unicode-normalization 都是**非可选**依赖；MSRV 1.88，edition 2024 | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/crates/rmcp/Cargo.toml （main，2026-12-10 读取） | 任何要依赖 `rmcp` 的 crate 都不可能 no_std（不依赖 rmcp、手写协议实现的不受此限）；只有"不碰 I/O 的纯决策内核"才有可能 no_std，而外部标准对这点没有任何要求。外部事实没有支持"内核必须 no_std"。 |
| 自定义 JSON-RPC 钩子 | MCP 2026-07-28 **没有**"调用前拦截"这类方法；它只有 tools/list、tools/call 等。拦截类钩子在 Claude Code、Codex、Cursor、Gemini CLI 都是"命令钩子"：stdin 收 JSON，exit 2 或 stdout JSON 返回决定 | 见第 5 节 | 若以后要做进程外钩子，已有四家几乎同形的现成形状可抄（`permissionDecision` / `updatedInput` / exit 2），不需要自创协议。"Phase 1 只接标准 MCP"与外部现状一致。 |
| MCP 版本 | 现行规范是 **2026-07-28**，它删掉了 `initialize` 握手与协议级会话；但大量现存服务器仍说 2025-11-25 及更早 | 见第 1 节 | "只做 initialize" 的最小客户端会连不上新服务器；"只做 discover" 会连不上旧服务器。需要双时代探测。 |

合并 agent-kernel 与 agent-runtime 为一个 crate：本次没有外部证据可引，不下结论。

---

## 1. MCP

| 项 | 事实 | 来源 URL | 版本/日期 | 状态 |
|---|---|---|---|---|
| 现行规范版本 | 页面标 "Version 2026-07-28 (latest)"；GitHub 目录有 2024-11-05、2025-03-26、2025-06-18、2025-11-25、2026-07-28、draft | https://modelcontextprotocol.io/specification/2026-07-28 ；https://api.github.com/repos/modelcontextprotocol/modelcontextprotocol/contents/docs/specification | 2026-12-10 读取 | 已核 |
| 2026-07-28 重大变化 | 1) 删除协议级会话与 `Mcp-Session-Id`；2) 删除 `initialize`/`notifications/initialized`，每个请求在 `_meta` 带 `io.modelcontextprotocol/protocolVersion` 与 `clientCapabilities`（建议带 `clientInfo`）；3) 新增必须实现的 `server/discover`；4) `subscriptions/listen` 取代 GET 端点与 `resources/subscribe`；5) 删除 `ping`、`logging/setLevel`、`notifications/roots/list_changed`；6) tasks 移到扩展 `io.modelcontextprotocol/tasks`；7) 服务器发起的请求（roots/sampling/elicitation）改为 MRTR：返回 `resultType:"input_required"`，客户端带 `inputResponses` 重试；8) 所有结果必带 `resultType`（旧服务器缺省视为 `"complete"`）；9) 删除 SSE 断点续传与 `Last-Event-ID` | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | 2026-12-10 | 已核 |
| 版本不符 | 返回 `UnsupportedProtocolVersionError`，错误码 -32022，`data.supported` 列出支持版本；客户端选共同版本重试 | https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning.md | 同上 | 已核 |
| 错误码分配 | -32000..-32019 实现自定；-32020..-32099 归规范保留；HeaderMismatch -32020，MissingRequiredClientCapability -32021，UnsupportedProtocolVersion -32022；资源不存在改为 -32602 | 同 changelog | 同上 | 已核 |
| stdio 成帧 | 一行一个 JSON-RPC 消息，换行分隔，消息内不得含换行；服务器 stdout 只能写合法 MCP 消息；stderr 可写日志，客户端不应把 stderr 当错误；新时代服务器不得向 stdout 写 JSON-RPC 请求；关闭：关 stdin → 等退出 → SIGTERM → SIGKILL；服务器意外退出时客户端应重启并重发 | https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio.md ；旧版同一条 https://modelcontextprotocol.io/specification/2025-11-25/basic/transports.md | 两版均核 | 已核 |
| stdio 双时代探测 | 同时支持新旧的客户端应先发 `server/discover`：返回 DiscoverResult = 新服务器；返回已知新时代错误（如 UnsupportedProtocolVersion）= 新服务器但版本不合，不得回退；其他任何错误或超时 = 旧服务器，回退 `initialize`。回退不得绑定某个具体错误码 | 同 stdio 页 "Backward Compatibility" | 同上 | 已核 |
| 旧时代握手（2025-11-25） | 客户端发 `initialize{protocolVersion,capabilities,clientInfo}`；服务器同版本则回同版本，否则回自己支持的另一版本（应为其最新）；客户端不支持则应断开；之后发 `notifications/initialized`；HTTP 上须带 `MCP-Protocol-Version` 头 | https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle.md | 2026-12-10 | 已核 |
| tools/list 分页 | 不透明 cursor；`nextCursor` 存在即有下一页；页大小由服务器定，客户端不得假设固定页大小 | https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/pagination.md | 同上 | 已核 |
| tools/list 其他 | 结果必须带 `ttlMs`、`cacheScope`；工具集不得随连接变化（可随授权变化）；服务器应按确定顺序返回；`inputSchema` 默认 JSON Schema 2020-12；工具名应为 1–128 字符，字符集 A-Z a-z 0-9 _ - .；多服务器聚合时可能重名，应加服务器前缀；不要依赖 serverInfo.name 做消歧 | https://modelcontextprotocol.io/specification/2026-07-28/server/tools.md | 同上 | 已核 |
| tools/call 结果内容类型 | `content[]` 可含 `text`、`image`（base64+mimeType）、`audio`、`resource_link`、`resource`（内嵌资源）；均可带 annotations | 同 tools.md | 同上 | 已核 |
| structuredContent | 2026-07-28：可为任意 JSON 值（旧版 2025-11-25 仅 JSON 对象）；有 outputSchema 时服务器必须符合，客户端应校验；为兼容，应同时把序列化 JSON 放进一个 text 块 | 同 tools.md；旧版 https://modelcontextprotocol.io/specification/2025-11-25/server/tools.md | 同上 | 已核 |
| isError 与协议错误 | 协议错误（未知工具、请求畸形）= JSON-RPC error（如 -32602）；工具执行错误（API 失败、参数校验、业务错误）= 正常结果里 `isError:true`；客户端应把后者交给模型自我纠错 | 同 tools.md "Error Handling" | 同上 | 已核 |
| list_changed | 旧版：服务器声明 `tools.listChanged` 后发 `notifications/tools/list_changed`；新版：客户端先开 `subscriptions/listen`（`toolsListChanged:true`），通知经该流下发并带 `subscriptionId`；收到后重新 `tools/list` | 同 tools.md；旧版 2025-11-25 tools.md 第 150–156 行 | 同上 | 已核 |
| 工具注解 | `ToolAnnotations`：`title`、`readOnlyHint`（默认 false）、`destructiveHint`（默认 true，仅 readOnly=false 时有意义）、`idempotentHint`（默认 false）、`openWorldHint`。规范原文：客户端**必须**把注解视为不可信，除非来自可信服务器 | https://modelcontextprotocol.io/specification/2026-07-28/schema.md （ToolAnnotations）；tools.md 的 WARNING | 同上 | 已核 |
| 取消 | 客户端发 `notifications/cancelled` 引用请求 ID；服务器应尽快停止且不得再为其发消息 | stdio 页 "Cancellation" | 同上 | 已核 |
| 远程传输 | Streamable HTTP：单一 MCP 端点；每条客户端消息一次 POST；`Accept` 必须同时列 `application/json` 与 `text/event-stream`；服务器必须校验 `Origin`（无效回 403）；POST 必带 `Mcp-Method`、`Mcp-Name` 等请求元数据头；2026-07-28 起无 GET 流、无会话。旧版有 `MCP-Session-Id` 与 GET | https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md ；旧版 https://modelcontextprotocol.io/specification/2025-11-25/basic/transports.md | 同上 | 已核 |
| 远程鉴权 | MCP 服务器是 OAuth 2.1 资源服务器（引用 draft-ietf-oauth-v2-1-13）；服务器**必须**实现 RFC 9728 受保护资源元数据，客户端**必须**据此发现授权服务器；用 RFC 8707 resource 参数、PKCE；授权响应应带 RFC 9207 `iss`，客户端须校验；凭据按签发者隔离 | https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/index.md | 同上 | 已核 |
| 客户端注册 | 推荐 Client ID Metadata Documents；动态客户端注册（RFC 7591）已标为 Deprecated，仅为兼容保留 | https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration.md ；deprecated 登记表 | 同上 | 已核 |
| 已弃用清单 | Roots、Sampling、Logging（SEP-2577，最早移除：2027-07-28 之后的首个修订）；动态客户端注册；HTTP+SSE 传输（自 2025-03-26）；`includeContext` 的 thisServer/allServers。弃用窗口至少 12 个月。没有任何功能已被移除 | https://modelcontextprotocol.io/specification/2026-07-28/deprecated.md | 同上 | 已核 |
| 追踪上下文 | `_meta` 里约定 `traceparent`、`tracestate`、`baggage`（SEP-414） | changelog 第 2 条 minor | 同上 | 已核 |

最小客户端要点（两种时代都要）：
- 旧时代：initialize → initialized → tools/list（翻页）→ tools/call；处理 `notifications/tools/list_changed`。
- 新时代：每个请求带 `_meta` 三件套；遇 -32022 按 `supported` 重试；list_changed 需要 `subscriptions/listen` 长流。
- 都要：处理 `isError`、`structuredContent`、5 种内容类型；注解不可信；工具名前缀消歧；取消通知；关闭顺序。
- 本地 stdio 场景可以不实现：Roots、Sampling、Logging（均已弃用）、Elicitation/MRTR（仅当要支持需要用户输入的工具）。

---

## 2. 官方 Rust MCP SDK（rmcp）

| 项 | 事实 | 来源 URL | 版本/日期 | 状态 |
|---|---|---|---|---|
| crate 与版本 | `rmcp` 3.13.0，发布于 2026-12-09；此前 3.12.1（12-02）、3.12.0（11-26）、3.11.0（11-17）、3.10.0（11-12）；累计下载 62,286,485 | https://crates.io/api/v1/crates/rmcp ；https://github.com/modelcontextprotocol/rust-sdk/releases/tag/rmcp-v3.13.0 | 2026-12-10 | 已核 |
| 仓库 | modelcontextprotocol/rust-sdk；4213 星；未归档；最近推送 2026-12-10；开放 issue 98 | https://api.github.com/repos/modelcontextprotocol/rust-sdk | 同上 | 已核 |
| 许可证 | crates.io 与工作区 `Cargo.toml` 均为 Apache-2.0；但 LICENSE 文件写明项目正在从 MIT 迁到 Apache-2.0，**未取得再许可同意的旧贡献仍为 MIT**，GitHub 因此显示 NOASSERTION | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/LICENSE ；https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/Cargo.toml | 同上 | 已核 |
| 协议覆盖 | README：实现稳定的 2026-07-28 规范，同时兼容 2025-11-25 及更早；客户端 `ClientLifecycleMode::{Initialize, Discover{preferred_versions}, Auto{preferred_versions, legacy_version}}`；Auto 先探测 discover，旧服务器报未实现或 10 秒无响应则回退 | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/README.md | 同上 | 已核 |
| 语义化版本 | 遵循 SemVer；核心 crate ≥1.0；公共结构体尽量 `#[non_exhaustive]`；提升 MSRV 算破坏性变更。现在已到 3.x，说明 1.0 之后已发生两次主版本破坏性升级 | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/VERSIONING.md | 同上 | 已核 |
| MSRV / edition | rust-version 1.88，edition 2024 | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/Cargo.toml | 同上 | 已核 |
| 仅客户端的特性组合 | 默认特性 = `base64, chrono, macros, server`，所以纯客户端要 `default-features = false`。客户端特性：`client`；子进程 stdio：`transport-child-process`（= client + transport-async-rw + tokio/process + process-wrap）；远程：`transport-streamable-http-client-reqwest`；OAuth：`auth`。`transport-child-process` 不依赖 `server` | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/crates/rmcp/Cargo.toml （`[features]` 段） | 同上 | 已核（组合由 Cargo.toml 推得，**未编译验证**） |
| 依赖重量（非可选） | futures、indexmap、jiff、libc（仅 unix）、percent-encoding、pin-project-lite、serde、serde_json、sha2、thiserror、tokio（sync, macros, rt, time）、tokio-util、tracing、unicode-general-category、unicode-normalization；共 15 个直接依赖。可选依赖共 28 个（reqwest、oauth2、jsonwebtoken、hyper、schemars、rand、uuid 等）。传递闭包总数**未核实**（不得跑 cargo） | https://crates.io/api/v1/crates/rmcp/3.13.0/dependencies | 同上 | 已核（直接依赖）；传递总数未核实 |
| 与本项目相关的额外项 | Cargo.toml 注释出现 SEP-2640 skill digests 与 `skills-fs` 特性（用 yaml_serde 读 SKILL.md 目录并暴露为目录）；SEP-2322 requestState 完整性封印 `request-state` 特性 | 同 Cargo.toml | 同上 | 已核（仅读注释，未读 SEP-2640 正文） |

---

## 3. Agent Skills

| 项 | 事实 | 来源 URL | 版本/日期 | 状态 |
|---|---|---|---|---|
| 规范位置 | https://agentskills.io/specification ；仓库 agentskills/agentskills，Apache-2.0，最近推送 2026-11-04；有参考校验库 `skills-ref` | https://agentskills.io/specification.md ；https://api.github.com/repos/agentskills/agentskills | 2026-12-10 | 已核 |
| 目录结构 | `skill-name/SKILL.md`（必需）+ 可选 `scripts/`、`references/`、`assets/` | 同规范页 | 同上 | 已核 |
| 前置字段 | `name`（必填，1–64，小写字母数字与连字符，不得首尾或连续连字符，必须与父目录同名）；`description`（必填，1–1024，写明做什么与何时用）；`license`；`compatibility`（≤500）；`metadata`（字符串到字符串的映射）；`allowed-tools`（空格分隔，实验性） | 同规范页 | 同上 | 已核 |
| 渐进披露 | 1) 元数据（约 100 token）启动时全部加载；2) SKILL.md 正文在激活时加载（建议 <5000 token，<500 行）；3) scripts/references/assets 按需加载；文件引用相对路径、离 SKILL.md 只深一层 | 同规范页 "Progressive disclosure" | 同上 | 已核 |
| 客户端实现指南 | 扫描项目级与用户级；每个作用域同时扫客户端自有目录与 `.agents/skills/`（跨客户端约定，规范本身不强制位置）；有的实现也扫 `.claude/skills/`；同名冲突：**项目级覆盖用户级**，同级任选先到或后到但要一致，并告警；项目级技能来自可能不可信的仓库，建议加信任检查；目录写进系统提示或工具描述；激活用"读文件"或专用工具 | https://agentskills.io/client-implementation/adding-skills-support.md | 同上 | 已核 |
| 哪些 harness 读 | Claude Code（文档："遵循 Agent Skills 开放标准"）；Codex（扫 `.agents/skills`，从 cwd 到仓库根每层）；Gemini CLI（用户级 `~/.gemini/skills/` 或 `~/.agents/skills/`，工作区 `.gemini/skills/` 或 `.agents/skills/`）；pi（文档："实现 Agent Skills 规范"）。完整客户端名单在 https://agentskills.io/clients.md，页面为动态渲染，本次无法读出名单 | https://code.claude.com/docs/en/skills.md ；https://developers.openai.com/codex/skills.md ；https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/skills.md ；https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/docs/skills.md | 同上 | 4 家已核；完整名单未核实 |

---

## 4. AGENTS.md

| 项 | 事实 | 来源 URL | 版本/日期 | 状态 |
|---|---|---|---|---|
| 规范位置 | https://agents.md ；现由 Linux Foundation 下的 Agentic AI Foundation 托管；无必填字段，就是普通 Markdown | https://agents.md | 2026-12-10 | 已核 |
| 通用发现/优先级 | 嵌套 AGENTS.md：agent 读目录树里**最近**的一个，最近者优先；冲突时离被编辑文件最近的赢，用户聊天里的明确指令压过一切。规范没有给出更细的算法（例如是否合并祖先文件） | https://agents.md（FAQ） | 同上 | 已核 |
| Codex 的具体算法 | 全局：`$CODEX_HOME`（默认 `~/.codex`）下取 `AGENTS.override.md`，没有才取 `AGENTS.md`，只用第一个非空文件。项目：从项目根（通常是 Git 根）逐层走到 cwd，每层按 `AGENTS.override.md` → `AGENTS.md` → `project_doc_fallback_filenames` 取至多一个。**从根向下拼接**，用空行连接，越靠近 cwd 的越靠后因此"覆盖"前文；累计达 `project_doc_max_bytes`（默认 32 KiB）即停止 | https://developers.openai.com/codex/guides/agents-md.md | 同上 | 已核 |
| 与通用说法的差异 | agents.md 说"最近的赢"，Codex 实际是"拼接，最近的放最后" | 上两行 | 同上 | 已核（差异为我的比较） |
| Claude Code | 仓库没有 CLAUDE.md 时直接读 AGENTS.md | https://code.claude.com/docs/en/memory.md （"AGENTS.md" 小节） | 同上 | 已核 |
| Gemini CLI | 上下文文件名可配置，示例 `"fileName": ["AGENTS.md","CONTEXT.md","GEMINI.md"]`，默认是否含 AGENTS.md 本次未核 | https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/gemini-md.md | 同上 | 部分已核 |
| 支持者名单 | agents.md 列出：Codex、Jules、Factory、Aider、goose、opencode、Zed、Warp、VS Code、Devin、Junie、Amp、Cursor、RooCode、Gemini CLI、Kilo Code、Semgrep、GitHub Copilot coding agent、Windsurf、Augment Code 等 | https://agents.md | 同上 | 已核（自述名单，未逐家验证） |

---

## 5. 现有 harness 的钩子约定

四家形状高度趋同：配置为 `{事件: [{matcher, hooks:[{type:"command", command, timeout}]}]}`；命令钩子从 **stdin 收一个 JSON 对象**；**exit 0** 且 stdout 为单个 JSON 对象时按字段生效；**exit 2** = 阻断，**stderr 是理由**；其他退出码 = 非阻断错误（Cursor 可用 `failClosed` 改成阻断）。

| 维度 | Claude Code | Codex CLI | Cursor | Gemini CLI |
|---|---|---|---|---|
| 配置位置 | settings 的 `hooks` 键（用户/项目/本地/插件/技能） | `hooks.json`：`/etc/codex/`、`$CODEX_HOME/`、受信项目的 `.codex/`；也可写在 `config.toml` 的 `[hooks]` | `.cursor/hooks.json` 或 `~/.cursor/hooks.json`，`"version":1` | `settings.json` 的 `hooks` |
| 工具前事件 | `PreToolUse`（另有 `PermissionRequest`） | `PreToolUse`、`PermissionRequest` | `preToolUse`，另有 `beforeShellExecution`、`beforeMCPExecution`、`beforeReadFile` | `BeforeTool` |
| 工具后事件 | `PostToolUse`、`PostToolUseFailure`、`PostToolBatch` | `PostToolUse` | `postToolUse`、`postToolUseFailure`、`afterShellExecution`、`afterMCPExecution`、`afterFileEdit` | `AfterTool` |
| 其他事件（节选） | `SessionStart/End`、`UserPromptSubmit`、`Stop`、`SubagentStart/Stop`、`PreCompact/PostCompact`、`Notification`、`PreModelSwitch` 等，文档共约 34 个 | `SessionStart/End`、`UserPromptSubmit`、`Stop`、`SubagentStart/Stop`、`PreCompact/PostCompact`、`PreModelRequest/PostModelRequest`、`Interrupt` | `sessionStart/End`、`beforeSubmitPrompt`、`stop`、`subagentStart/Stop`、`preCompact`、`afterAgentResponse` 等 | `BeforeAgent`、`AfterAgent`、`BeforeModel`、`AfterModel`、`BeforeToolSelection`、`SessionStart/End`、`Notification`、`PreCompress` |
| 处理器类型 | command、http、mcp_tool、prompt、agent | command（另有 MCP tool 钩子） | command、prompt | 目前只有 command |
| stdin 公共字段 | `session_id`、`transcript_path`、`cwd`、`permission_mode`、`hook_event_name`、`prompt_id` 等；PreToolUse 另有 `tool_name`、`tool_input`、`tool_use_id` | `session_id`、`transcript_path`、`cwd`、`hook_event_name`、`model`、`permission_mode`；PreToolUse 另有 `turn_id`、`tool_name`、`tool_use_id`、`tool_input` | `conversation_id`、`generation_id`、`model`、`hook_event_name`、`workspace_roots`、`transcript_path` 等；preToolUse 另有 `tool_name`、`tool_input`、`tool_use_id`、`cwd` | `session_id`、`transcript_path`、`cwd`、`hook_event_name`、`timestamp`；BeforeTool 另有 `tool_name`、`tool_input`、`mcp_context` |
| 阻断决定（JSON） | `hookSpecificOutput:{hookEventName,"permissionDecision":"allow|deny|ask|defer","permissionDecisionReason","updatedInput","additionalContext"}`；多钩子优先级 deny > defer > ask > allow；顶层 `decision/reason` 对 PreToolUse 已弃用 | 同样的 `hookSpecificOutput.permissionDecision`（支持 deny；allow 必须配 `updatedInput` 才有改写意义）；也接受旧式 `{"decision":"block","reason"}`；`ask`、`continue:false` 对 PreToolUse 暂不支持，会标记该钩子失败并**放行** | `{"permission":"allow|deny","user_message","agent_message","updated_input"}`；`ask` 被接受但不执行 | `{"decision":"deny"|"block","reason", "hookSpecificOutput":{"tool_input":{...}}}`；`tool_input` 与模型参数**合并覆盖** |
| 改写入参 | `updatedInput`（整体替换，须带未改字段） | `updatedInput`（Bash 须含字符串 `command`；MCP 为替换后的参数对象） | `updated_input` | `hookSpecificOutput.tool_input`（合并） |
| 退出码 | 0 成功；2 阻断（stderr 为理由）；其他非阻断 | 0 成功；2 阻断；PreToolUse 的普通 stdout 文本被忽略 | 0 用 JSON；2 阻断（"与 Claude Code 行为一致"）；其他 fail-open，`failClosed:true` 可改；权限类钩子的无效 JSON 直接阻断 | 0 解析 JSON；2 阻断（stderr 为理由，回合继续）；其他仅警告 |
| 全局停止 | `continue:false` + `stopReason` | `continue:false`（部分事件） | — | `continue:false` 杀掉整个 agent 循环 |
| stdout 纪律 | 只能有一个 JSON 对象，否则按纯文本/解析失败处理 | 同左 | 同左 | "必须不输出 JSON 以外的任何文本" |
| 默认超时 | command 600 秒 | 600 秒（SessionEnd/Interrupt 为 1 秒） | 终端 UI 5 秒；其余平台默认 | 60000 毫秒 |
| 信任/安全 | 工作区信任 | 非托管钩子须先审阅并按哈希信任，否则跳过 | 终端 UI 项目钩子需 `/hooks-trust` | — |
| 来源 URL | https://code.claude.com/docs/en/hooks.md | https://developers.openai.com/codex/hooks.md | https://cursor.com/docs/hooks.md | https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/hooks/reference.md |
| 版本/日期 | 2026-12-10 读取，无版本号页头 | 同 | 同 | 同 |
| 状态 | 已核 | 已核 | 已核；**注意**：该页内容把产品称作 "Grok Build" 并区分 "Agents Window / Terminal UI" 两个面，与我记忆中的 Cursor 文档不同；我按页面原文记录，未交叉验证品牌变化 | 已核 |

实现建议见第 12 节。

---

## 6. DeepSeek API（2026-12-10 读取）

| 项 | 事实 | 来源 URL | 状态 |
|---|---|---|---|
| 模型 id | `deepseek-flash`（版本 DeepSeek-V4.1-Flash-1017）、`deepseek-v4-pro`（DeepSeek-V4-Pro-0813）。旧名 `deepseek-v4-flash`、`deepseek-v4-flash-vision-exp` 仍被接受，但对应模型已退役，请求由 Flash-1017 服务并按 Flash 计价。我没有在这些页面上看到 `deepseek-chat`、`deepseek-reasoner`，其现状**未核实** | https://api-docs.deepseek.com/quick_start/pricing | 已核 |
| 上下文与输出 | 两个模型上下文 1M，最大输出 384K | 同上 | 已核 |
| 价格（美元/百万 token，高峰/非高峰） | Flash：缓存命中 0.006/0.003；未命中 0.3/0.15；输出 1.2/0.6。V4-Pro：命中 0.044/0.022；未命中 1.32/0.66；输出 3.96/1.98。非高峰为高峰的一半；高峰 = 周一至周五（不含中国法定假日）UTC 01:00–04:00 与 06:00–10:00 | 同上 | 已核 |
| 端点 | OpenAI 格式 `https://api.deepseek.com`；Anthropic 格式 `https://api.deepseek.com/anthropic`；Beta（严格工具模式等）`https://api.deepseek.com/beta`；另有 Responses API | 同上；https://api-docs.deepseek.com/guides/tool_calls | 已核 |
| 并发上限 | 账户级：Flash 2500、V4-Pro 500；超出返回 429；`user_id`（OpenAI 路径放顶层/extra_body，Anthropic 路径放 `metadata.user_id`）可做缓存隔离与调度隔离 | https://api-docs.deepseek.com/quick_start/rate_limit | 已核 |
| 工具调用 | 两个模型都支持；思考模式下也支持（自 V3.2 起）；`strict` 严格模式为 Beta，须用 `/beta` 基址且所有函数都设 `strict:true` | https://api-docs.deepseek.com/guides/tool_calls | 已核 |
| 并行工具调用 | 我读到的 Chat Completions / 思考模式 / 工具调用页面**都没有**说明模型是否会在一条回复里返回多个 `tool_calls`；Anthropic 兼容页只说 `disable_parallel_tool_use` 被忽略 | https://api-docs.deepseek.com/guides/anthropic_api | **未核实**（须实测） |
| 思考模式开关 | 默认开启，默认强度 high。OpenAI 格式：`{"thinking":{"type":"enabled|disabled"}}`（用 SDK 时放 `extra_body`）与 `reasoning_effort: low|high|max`；Anthropic 格式：`thinking` + `output_config.effort`；强度映射：minimal/low→low，medium/high/xhigh→high，max/ultra→max。思考模式下 temperature、presence/frequency penalty 无效（不报错） | https://api-docs.deepseek.com/guides/thinking_mode | 已核 |
| 推理内容回传 | 思考内容在 `reasoning_content`，与 `content` 同级。**请求带 `tools` 时：此前所有轮次的 `reasoning_content` 必须全部回传（包括没有发生工具调用的轮次），否则 API 返回 400**；请求不带 `tools` 时：回传会被忽略、不拼入上下文 | 同上 | 已核 |
| Anthropic 兼容端点 | 有。认证 `x-api-key` 或 `Authorization: Bearer`；`anthropic-version` 被忽略；`claude-opus*` 映射到 `deepseek-v4-pro`，其他 `claude*` 映射到 `deepseek-flash`，非 claude 的不支持名称返回 400；`thinking` 支持 enabled/disabled（adaptive 视为 enabled，`budget_tokens` 被忽略）；`cache_control`、`mcp_servers`、`top_k`、`service_tier` 被忽略；思考模式下续接工具调用须**原样回传完整 content 数组（含 thinking 与 tool_use 块）**，省略时服务端可能按 tool-call id 恢复，恢复失败则 400，文档明说"不要依赖自动恢复"；思考模式下 `tool_choice` 的 any/tool 在只有客户端工具时返回 400；`type:"custom"` 的客户端工具返回 422 | https://api-docs.deepseek.com/guides/anthropic_api | 已核 |
| 流式细节 | 非流式在等待期间持续返回空行；流式返回 SSE 注释 `: keep-alive`。用量放在**最后一个内容块**里，**不另发**只含 usage 的块（与 OpenAI 的 `include_usage` 行为不同） | https://api-docs.deepseek.com/quick_start/rate_limit ；https://api-docs.deepseek.com/api/create-chat-completion | 已核 |
| finish_reason | `stop`、`length`、`content_filter`、`tool_calls`、`insufficient_system_resource`、`aborted` | https://api-docs.deepseek.com/api/create-chat-completion | 已核 |
| 用量字段 | `prompt_tokens = prompt_cache_hit_tokens + prompt_cache_miss_tokens`；另有 `cached_tokens`（同命中数）与 `reasoning_tokens` | 同上 | 已核 |
| 上下文缓存 | 默认开启，磁盘级前缀缓存；只有完整匹配已持久化的前缀单元才算命中（请求边界、检测到的公共前缀、固定 token 间隔三种持久化点） | https://api-docs.deepseek.com/guides/kv_cache | 已核 |
| 错误码 | 400 格式错误；401 认证失败；402 余额不足；408 请求超时（上传慢）；413 请求过大；422 参数无效；429 限速/并发；500 服务器错误；503 过载；504 网关超时 | https://api-docs.deepseek.com/quick_start/error_codes | 已核 |
| 上下文超长怎么报 | 错误码页没有专门条目，应属 400；具体 `error.code` 文案**未核实** | 同上 | 未核实 |
| 状态页 | https://status.deepseek.com/ | 导航栏链接 | 已见链接 |
| 最近变更 | 2026-11-13：开放搜索、文件、URL 读取、安全审查、ASR/TTS 等应用 API；2026-10-17：Flash 升级为 1017 版；文中提到 "DeepSeek Harness" 为优化目标之一 | https://api-docs.deepseek.com/updates/ | 已核 |

---

## 7. Anthropic Messages 与 OpenAI Chat Completions（带工具的流式）

### 7.1 Anthropic Messages

| 项 | 事实 | 来源 URL | 状态 |
|---|---|---|---|
| 流事件顺序 | `message_start` → 每个内容块 `content_block_start` / 若干 `content_block_delta` / `content_block_stop`（`index` 对应最终 content 数组下标；`redacted_thinking`、服务器工具结果等整块到达不带 delta）→ 一个或多个 `message_delta` → `message_stop`；穿插 `ping`；可出现 `event: error`（如 `overloaded_error`，此时 HTTP 已是 200）；规范要求容忍未知事件类型 | https://platform.claude.com/docs/en/build-with-claude/streaming.md | 已核 |
| 工具入参怎么流 | `tool_use` 块的 delta 是 `input_json_delta`，`partial_json` 是**部分 JSON 字符串**；累加后在 `content_block_stop` 时解析；最终 `input` 总是对象；API 逐键值缓冲，所以事件间可能有停顿 | 同上 | 已核 |
| thinking 与签名 | `thinking_delta`；`signature_delta` 在 `content_block_stop` 之前发出；`display:"omitted"` 时 thinking 为空串但仍有签名；`signature` 是不透明的，不要解析 | 同上；https://platform.claude.com/docs/en/build-with-claude/thinking.md | 已核 |
| 必须原样回传 | 返回工具结果时，必须把助手消息里的 thinking 块**完整且未修改**地连同 `tool_use` 回传；最新助手消息里连续的 thinking 块序列必须与原响应一致，不得重排/编辑/部分丢弃，包括 `redacted_thinking`（只按 `type=="thinking"` 过滤会悄悄丢掉它）；被改动会 400 | https://platform.claude.com/docs/en/build-with-claude/thinking.md | 已核 |
| stop_reason | `end_turn`、`max_tokens`、`stop_sequence`、`tool_use`、`pause_turn`、`refusal`、`model_context_window_exceeded`；`message_delta` 里的 usage 是**累计值** | https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons.md | 已核 |
| usage 字段 | `input_tokens`、`cache_creation_input_tokens`、`cache_read_input_tokens`、`output_tokens`（在 message_start 与 message_delta 的示例里可见） | 流式文档的示例载荷 | 已核（来自示例，非字段表） |
| HTTP 状态分类 | 400 `invalid_request_error`；401 `authentication_error`；402 `billing_error`；403 `permission_error`；404；409 `conflict_error`；413 `request_too_large`；429 `rate_limit_error`（也用于用量上限，此时没有 retry-after）；500 `api_error`；504 `timeout_error`；**529 `overloaded_error`**。重试：遵循 `x-should-retry` 头，否则重试连接错误与 408/409/429/5xx；等待遵循 `retry-after`，否则 0.5–8 秒指数退避；SDK 默认最多重试 2 次；SDK 不重试流内错误 | https://platform.claude.com/docs/en/api/errors.md | 已核 |
| 上下文超长 | Claude 4.5 及更新：输入 + max_tokens 超过窗口时 API **接受**请求，生成触顶后以 `stop_reason:"model_context_window_exceeded"` 结束；更早模型返回校验错误。"输入本身就超窗"时返回的确切错误类型和文案**未核实** | https://platform.claude.com/docs/en/build-with-claude/context-windows.md | 部分已核 |
| 流中断恢复 | 工具与 thinking 块无法部分恢复，只能从最近的文本块续；4.5 及以前可把部分回复放进助手消息续写，4.6+ 改为用 user 消息要求续写 | streaming.md "Error recovery" | 已核 |

### 7.2 OpenAI 兼容 Chat Completions

| 项 | 事实 | 来源 URL | 状态 |
|---|---|---|---|
| 工具调用流式块 | `choices[].delta.tool_calls[]`，每项有必填 `index`，以及 `id`、`type:"function"`、`function.name`、`function.arguments`（字符串片段，需按 `index` 累加）；规范明说模型生成的参数**不一定是合法 JSON**，调用前必须校验 | https://raw.githubusercontent.com/openai/openai-openapi/manual_spec/openapi.yaml （`ChatCompletionMessageToolCallChunk`，OpenAPI 文件 version 2.3.0；该分支可能落后于线上） | 已核（来自 OpenAPI 文件） |
| finish_reason | `stop`、`length`、`content_filter`、`tool_calls`，以及已弃用的 `function_call` | 同上 | 已核 |
| 用量 | 设 `stream_options:{"include_usage":true}` 后，在 `data: [DONE]` 之前多发一个块，`usage` 是整次请求统计，`choices` 为空数组。`usage` 内含 `cached_tokens`、`reasoning_tokens`（OpenAPI 示例） | 同上 | 已核 |
| HTTP 状态分类 | 401（密钥/组织无效）；429（请求过快，遵循 `Retry-After`；另有 credit/spend/usage 上限类 429，不应重试）；500；503 `server_is_overloaded`（模型暂时过载，遵循 `Retry-After`） | https://developers.openai.com/api/docs/guides/error-codes.md | 已核 |
| 上下文超长 | 我在错误码页和 OpenAPI 文件里**搜不到** `context_length_exceeded`；各"OpenAI 兼容"实现的具体 `error.code`/状态码**未核实**，须逐家实测 | 同上 | 未核实 |

---

## 8. 开源模型网关

| 网关 | 许可证 | 语言 | 最新版本/活跃度 | OpenAI 兼容端点 | 回退/路由 | 响应里能否看出实际上游 | 来源 URL | 状态 |
|---|---|---|---|---|---|---|---|---|
| LiteLLM | LICENSE：除 `litellm/enterprise/` 目录外为 MIT（GitHub 显示 NOASSERTION）。企业目录另有许可证 | Python（仓库描述称 "Rust core with Python SDK"） | v1.113.1（2026-12-09）；main 的 pyproject 为 1.114.0；64,880 星；2026-12-10 有推送 | 是（代理服务器，OpenAI 格式） | 重试后回退到另一模型组；路由策略默认 `simple-shuffle`，另有 latency-based；usage-based 文档说"不建议生产用" | 是：响应头 `x-litellm-model-id`（部署 id）、`x-litellm-model-group`、`x-litellm-model-api-base`（透传端点上可用）、`x-litellm-attempted-fallbacks`、`x-litellm-attempted-retries`、`x-litellm-call-id`；回退原因头仅在本地限流引起回退时发送 | https://raw.githubusercontent.com/BerriAI/litellm/main/LICENSE ；https://docs.litellm.ai/docs/proxy/response_headers ；https://docs.litellm.ai/docs/proxy/reliability ；https://docs.litellm.ai/docs/routing | 已核 |
| Portkey gateway | MIT | TypeScript | v1.15.2（2026-01-12）；13,500 星；2026-11-20 有推送；README 提示 "Gateway 2.0" 预发布分支，企业网关能力将并入开源 | 是（`npx @portkey-ai/gateway`，`http://localhost:8787/v1`） | 重试、回退、负载均衡、条件路由、护栏；另有 MCP Gateway | 源码 `src/globals.ts` 定义响应头常量 `x-portkey-last-used-option-index`、`x-portkey-retry-attempt-count`、`x-portkey-last-used-option-params`；**运行时是否实际发出未核实** | https://raw.githubusercontent.com/Portkey-AI/gateway/main/README.md ；https://raw.githubusercontent.com/Portkey-AI/gateway/main/src/globals.ts ；https://portkey.ai/docs/product/ai-gateway/fallbacks.md | 已核（头部为源码层面） |
| Bifrost | Apache-2.0 | Go | 最新 release 标签 ent-v2.9.0-base（2026-12-08）；10,329 星；2026-12-10 有推送 | 是（`/v1/chat/completions`，模型名形如 `openai/gpt-4o-mini`） | 自动故障转移、负载均衡、语义缓存；重试与回退文档详细（错误分类、`retry_after_ms`） | 是：`extra_fields.routing_info` 说明实际由哪个 provider 服务以及是否回退；在无 `extra_fields` 的直通路由上用响应头。自适应负载均衡、集群、护栏、MCP 网关等属企业版 | https://raw.githubusercontent.com/maximhq/bifrost/main/README.md ；https://docs.getbifrost.ai/features/fallbacks | 已核 |
| Helicone AI Gateway | **冲突**：仓库 LICENSE 是 GPL-3.0，README 徽章写 Apache | Rust | 650 星；最后推送 2025-11-21（已一年未动）；README 标 Public Beta。同组织另有 Helicone/helicone（Apache-2.0，TypeScript，可观测平台，2026-12-10 仍活跃） | 是（`https://ai-gateway.helicone.ai/ai` 或自托管） | 未核（未读文档） | 未核 | https://raw.githubusercontent.com/Helicone/ai-gateway/main/README.md ；https://raw.githubusercontent.com/Helicone/ai-gateway/main/LICENSE | 部分已核 |
| OpenRouter（托管） | 托管服务；源码许可证未核 | — | — | 是 | `models` 列表与 `fallbacks` 参数；Anthropic Messages 端点也接受 `fallbacks`；按最终使用的模型计价 | 是：响应体 `model` 为最终使用的模型，示例里还有 `provider` 字段（如 "OpenAI"） | https://openrouter.ai/docs/guides/routing/model-fallbacks.md ；https://openrouter.ai/docs/api-reference/overview.md | 已核 |
| 其他可点名 | Kong（Apache-2.0，Lua，44k 星）、Apache APISIX（Apache-2.0，Lua，17k 星）、vllm-project/semantic-router（Apache-2.0，Go）、traceloop/hub（Apache-2.0，Rust，235 星）。envoyproxy/ai-gateway 的 GitHub API 返回永久重定向，新仓库名显示为 theagentrouter/agent-router（Apache-2.0，Go），**身份与关系未核实** | — | — | — | — | — | https://api.github.com/repos/Kong/kong ；https://api.github.com/repos/apache/apisix ；https://api.github.com/repos/vllm-project/semantic-router ；https://api.github.com/repos/traceloop/hub | 仅核了许可证/语言/活跃度 |

---

## 9. OpenTelemetry GenAI 语义约定

| 项 | 事实 | 来源 URL | 状态 |
|---|---|---|---|
| 状态 | **Development（实验性），不是 Stable**。每个页面与每个属性的徽章都是 development | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/README.md | 已核 |
| 位置变化 | GenAI 约定已从 open-telemetry/semantic-conventions 迁出；旧仓库（v1.45.0，2026-11-02）里的页面只剩 "Moved" 指针。新仓库 open-telemetry/semantic-conventions-genai，Apache-2.0，首个 release v0.1.0（2026-11-21），2026-12-10 仍有推送；README 里 Schema URL 仍是 TODO | https://github.com/open-telemetry/semantic-conventions-genai ；https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/docs/gen-ai/gen-ai-spans.md | 已核 |
| 文档结构 | `client-inference`、`client-embeddings`、`execute-tool`、`retrieval`、`client-invoke-agent`、`gen-ai-agent-spans`、`gen-ai-events`、`gen-ai-exceptions`、`gen-ai-metrics`、`gen-ai-token-metrics`、`gen-ai-realtime`、`mcp`、`a2a`，以及 anthropic/openai/aws-bedrock/azure-ai-inference 专页 | 仓库 docs/gen-ai 目录 | 已核 |
| 工具调用 span | `gen_ai.operation.name = execute_tool`；span 名应为 `{gen_ai.operation.name} {gen_ai.tool.name}`；必需属性 `gen_ai.operation.name`、`gen_ai.tool.name`；条件必需 `gen_ai.tool.call.id`、`gen_ai.agent.name`、`gen_ai.conversation.id`、`error.type`；推荐 `gen_ai.tool.description`、`gen_ai.tool.type`；可选开启（Opt-In，可能含敏感数据）`gen_ai.tool.call.arguments`、`gen_ai.tool.call.result`；有 Agent Skills、命令执行、agent-as-tool 三种细化 | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/execute-tool.md | 已核 |
| agent span | `create_agent`、`invoke_agent` 两种操作；span 名优先 `{gen_ai.operation.name} {gen_ai.agent.name}`，否则 `{gen_ai.operation.name}`；属性含 `gen_ai.agent.id/name/description/version`、`gen_ai.conversation.id`、`gen_ai.provider.name`、`gen_ai.request.model`、`gen_ai.response.finish_reasons`、`gen_ai.usage.input_tokens/output_tokens`、`gen_ai.tool.definitions`、`gen_ai.system_instructions`、`gen_ai.input.messages`、`gen_ai.output.messages`（后几项为 Opt-In） | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/gen-ai-agent-spans.md ；.../client-invoke-agent.md | 已核 |
| 推理 span 属性（节选） | `gen_ai.operation.name`（如 chat）、`gen_ai.provider.name`、`gen_ai.request.model`、`gen_ai.response.model`、`gen_ai.response.id`、`gen_ai.response.finish_reasons`、`gen_ai.request.max_tokens/temperature/top_p/stream`、`gen_ai.usage.input_tokens`、`gen_ai.usage.output_tokens`、`gen_ai.usage.cache_read.input_tokens`、`gen_ai.usage.cache_write.input_tokens`、`gen_ai.usage.reasoning.output_tokens`、`gen_ai.response.time_to_first_chunk` | .../client-inference.md | 已核 |
| 指标 | `gen_ai.client.inference.duration`、`gen_ai.client.inference.time_to_first_chunk`、`gen_ai.client.inference.time_per_output_chunk`、`gen_ai.execute_tool.duration` | .../client-inference.md ；.../execute-tool.md | 已核 |
| MCP | `mcp.md`：span 名 `{mcp.method.name} {gen_ai.tool.name}`（或 prompt 名）；与 MCP 规范里 `_meta` 的 `traceparent/tracestate/baggage` 传播对应 | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/mcp.md | 已核 |
| 稳定性开关 | 例如 `OTEL_SEMCONV_STABILITY_OPT_IN` 的具体取值：**未核实** | — | 未核实 |

---

## 10. Cursor Bugbot 与 GitHub Actions

### 10.1 Bugbot

| 项 | 事实 | 来源 URL | 状态 |
|---|---|---|---|
| 启用 | 在 Cursor 控制台连接仓库；GitHub 上连接后，对授权的仓库默认开启（企业团队由非管理员连接、或团队已开启 Bugbot 时，仓库保持关闭）；GitLab、Bitbucket、Azure DevOps 需按仓库手动开启；之后在 Automations 里管理要审查的仓库 | https://cursor.com/docs/bugbot.md | 已核 |
| 触发 | 每次 PR 更新自动审查；手动评论 `cursor review` 或 `bugbot run`（加 `verbose=true` 得到详细日志、所用规则与 request ID）；**机器人账号或 GitHub App 发的这两条命令会被忽略**；企业团队可调 API `POST https://api.cursor.com/bugbot/review`（需 `admin:*` 密钥，每团队每分钟 30 次） | 同上 | 已核 |
| 规则文件 | `.cursor/BUGBOT.md`（根目录那份总会加载，再从变更文件所在目录向上找嵌套的）；**不识别仓库根下的 BUGBOT.md**；其中用 Markdown 链接引用的 `.md`/`.mdc` 也会加载；每条规则截断于 30,000 字符，合计上限 100,000 字符；合并顺序：团队规则 → 项目 BUGBOT.md → 学到的规则 → 手动规则；`.cursor/rules/*.mdc` 不会自动生效 | 同上 | 已核 |
| 仓库配置 | `.cursor/config/bugbot.yaml`（`triggers.drafts`、`triggers.frequency: everyPush|oncePerPr`、`review.effort: low|default|high|smart`、`prSummary`、`autofix.mode`）；从 **PR 基线分支**读取，所以 PR 不能改自己的审查配置；文件 >64 KB 被忽略；优先级：作者个人设置 > 该文件 > 团队/组织设置 | 同上 | 已核 |
| 限制 | 超过默认大小上限的 PR 会被跳过并评论要求拆分；`.gitattributes` 标 `linguist-generated` 的文件不计入；机器人作者的 PR 有每团队的审查次数上限；公共仓库有"Public repositories"开关（2026-10-22 之前创建的团队默认开，之后默认关） | 同上 | 已核 |
| 评论形态（实测） | 在真实公开 PR 上读到：内联评论由用户 `cursor[bot]`（`user.type=="Bot"`）发出；正文是 `### 标题`、`**High Severity**`，随后是 `<!-- DESCRIPTION START --> … <!-- DESCRIPTION END -->`、`<!-- BUGBOT_BUG_ID: <uuid> -->`、`<!-- LOCATIONS START path#Lx-Ly LOCATIONS END -->`，并带 "Fix in Cursor" 链接；整体审查是 `cursor[bot]` 的 PR review（state `COMMENTED`），无问题时正文为 "Bugbot reviewed your changes and found no bugs!" | 实测：https://github.com/ian-cursor-demo/nopCommerce/pull/61 、https://github.com/MesaqAssociation/mesaqplatform/pull/1 | 已核 |
| 用 gh 读取 | 内联：`gh api repos/{owner}/{repo}/pulls/{n}/comments --jq '.[] \| select(.user.login=="cursor[bot]")'`；整体审查：`gh api repos/{owner}/{repo}/pulls/{n}/reviews`；检查项：`gh api repos/{owner}/{repo}/commits/{sha}/check-runs`。文档称检查项名为 `Cursor Bugbot`，结论 `success`（无问题且无未解决旧评论）/`neutral`（有发现，默认）/`failure`（仅在配置了"未解决则失败"时）；`neutral` 不会拦合并，要拦须开该选项并设必需检查 | 同上；check-runs 的名称我在样例 PR 上**没有**读到结果 | 评论路径已实测；检查项名称仅来自文档 |
| 价格 | 2026 年 5 月起按用量计费，个人与团队均含包含额度，超出走预付额度；**具体单价页面未写，只链到定价页** | https://cursor.com/docs/bugbot.md "Pricing" | 单价未核实 |
| 页面品牌 | 该页多处把 Cursor 产品写成 "Grok Build"（如 "Fix in Grok Build"、grok.com 控制台链接）。我按页面原文记录，未交叉验证 | 同上 | 已记录 |

### 10.2 GitHub Actions 托管运行器

| 项 | 事实 | 来源 URL | 状态 |
|---|---|---|---|
| 标签 | `ubuntu-latest` = Ubuntu 26.04（也有 24.04、22.04 与各自 arm64）；`macos-latest` = macOS 26 arm64；`windows-latest` = Windows Server 2025 | https://raw.githubusercontent.com/actions/runner-images/main/README.md | 已核 |
| python3 预装 | Ubuntu 26.04 镜像：Python 3.14.4；macOS 26 arm64 镜像：Python3 3.15.2；Windows Server 2025 镜像：Python 3.12.10。三者都预装 Rust/Cargo 1.100.1。Windows 上命令名叫 `python3` 还是只有 `python`，镜像 README 没写，**未核实**（脚本应写成可回退到 `python`/`py`） | https://raw.githubusercontent.com/actions/runner-images/main/images/ubuntu/Ubuntu2604-Readme.md ；.../macos/macos-26-arm64-Readme.md ；.../windows/Windows2025-VS2026-Readme.md | 已核（版本）；Windows 命令名未核实 |
| 断网运行 | 官方没有"禁用网络"的托管运行器选项。容器作业的 `container.options` 里 **`--network` 明确不支持** | https://raw.githubusercontent.com/github/docs/main/content/actions/reference/workflows-and-actions/workflow-syntax.md | 已核 |
| 可行替代 | Linux/macOS 托管运行器有免密 `sudo`（文档原文）；Linux 上可用 `unshare -n <命令>` 在新网络命名空间里运行（`unshare(1)` 的 `-n/--net`），命名空间内没有外联接口；Windows 无已核实的等价手段。要"证明"无出站流量：用 StepSecurity Harden-Runner（Apache-2.0，2026-12-02 仍有推送），README 里的 `egress-policy` 示例为 `audit`；我没有在 README 里找到 `block` 与允许列表的说明，**block 模式未核实** | https://raw.githubusercontent.com/github/docs/main/content/actions/reference/runners/github-hosted-runners.md ；https://man7.org/linux/man-pages/man1/unshare.1.html ；https://github.com/step-security/harden-runner | 部分已核 |

---

## 11. pi coding agent

| 项 | 事实 | 来源 URL | 状态 |
|---|---|---|---|
| 包与版本 | npm `@earendil-works/pi-coding-agent` latest = 1.9.0（2026-12-09），另有 `legacy-node20` = 0.74.2；MIT；Node ≥22.19.0；可执行名 `pi`；上游 github.com/earendil-works/pi（`packages/coding-agent`），最近推送 2026-12-10，release v1.9.0 | https://registry.npmjs.org/@earendil-works%2fpi-coding-agent ；https://api.github.com/repos/earendil-works/pi | 已核 |
| 无头模式 | `pi --print "…"`（跑一次，最终助手文本写 stdout 后退出；也读管道 stdin）；`pi --mode json "…"`（JSONL 事件流，首条为会话头，跑完退出）；`pi --mode rpc`（stdin 读 JSONL 命令，stdout 写响应与事件，长驻）；JSON/RPC 模式下 stdout 保留给协议，诊断走 stderr；另有进程内 SDK；JSONL 必须只按 LF 切分（Node `readline` 不适用） | https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/docs/cli.md ；.../docs/json.md ；.../docs/rpc.md | 已核 |
| 选 DeepSeek | 内置 provider id `deepseek`，基址 `https://api.deepseek.com`，走 `openai-completions` 接口，密钥环境变量 `DEEPSEEK_API_KEY`；选择方式 `--provider deepseek --model <id>` 或 `--model deepseek/<id>[:thinking]`；`--thinking off|minimal|low|medium|high|xhigh|max`；`--list-models [search]` 列出目录。兼容项里有 `requiresReasoningContentOnAssistantMessages` 与 `thinkingFormat:"deepseek"`。pi 内置目录里 DeepSeek 的具体模型 id：生成文件我没能读到，**未核实**；本机 pi 的版本也**未核实** | https://raw.githubusercontent.com/earendil-works/pi/main/packages/ai/src/providers/deepseek.ts ；.../docs/providers.md ；.../docs/models-configuration.md | 部分已核 |
| 扩展模型 | 扩展是 TypeScript 模块，**在 pi 进程内运行，权限与 pi 相同**，可读提示词、工具调用、文件、凭据与会话历史，只能装信任来源；放在 `~/.pi/agent/extensions/` 或 `.pi/extensions/` 自动发现，可 `/reload` 热加载，`pi -e ./x.ts` 临时试；能力：`pi.registerTool()` 注册模型可调用工具、事件拦截（阻断或修改工具调用、注入上下文、自定义压缩）、命令、`ctx.ui` 交互、会话状态持久化、注册模型 provider 与 MCP 服务器。另外 pi 自身是 MCP 客户端（stdio 与 streamable HTTP，`pi mcp add …`），并实现 Agent Skills 规范 | https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/docs/extensions.md ；.../docs/mcp.md ；.../docs/skills.md | 已核 |

---

## 12. 给架构师的决策点（与结构化输出一致）

1. MCP 客户端目标时代：同时支持 2026-07-28 与 2025-11-25（stdio 先 `server/discover` 探测，失败回退 `initialize`）。依据：规范原文的兼容流程；rmcp 已提供 `Auto` 模式。
2. 是否直接依赖 `rmcp`：Phase 1 建议依赖，`default-features=false` + `client` + `transport-child-process`。备选自写。风险：3.x 主版本更替快（4 周 5 个版本）、tokio 为硬依赖、LICENSE 中有未完成再许可的 MIT 部分。
3. no_std：外部事实不要求；依赖 `rmcp` 的 MCP 客户端不可能 no_std（手写实现不受此限）。把"无 I/O"作为内核约束即可。
4. 钩子：Phase 1 不做；将来做时复用 Claude Code/Codex 的 `permissionDecision` + `updatedInput` + exit 2 形状，不自创 JSON-RPC。
5. DeepSeek 适配：以"带 tools 时必须回传全部 reasoning_content"为硬约束写进会话存储；不假设并行工具调用；usage 取最后一个内容块。
6. 网关：不引入网关，直接接两种协议；若以后要，Bifrost（Apache-2.0，Go，响应带 routing_info）或 LiteLLM（MIT+企业目录，响应头暴露部署 id）。
7. 可观测：采用 OTel GenAI 的名字但视为实验性，内部字段与之解耦并加映射层。
8. AGENTS.md：采用 Codex 的"根→cwd 拼接 + 32 KiB 上限"算法；Skills 扫 `.agents/skills/`，项目级覆盖用户级，项目级需信任门。
9. Bugbot：规则放 `.cursor/BUGBOT.md`；pi 或其他机器人账号发出的 `bugbot run` 会被忽略，触发评论必须由人类账号发；读评论用 `cursor[bot]` 过滤。
10. CI 断网证明：Linux 作业里 `sudo unshare -n` 跑测试；"证明无出站"另配 Harden-Runner audit；Windows/macOS 不承诺。
