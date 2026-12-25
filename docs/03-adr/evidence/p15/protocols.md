# protocols：对外接口和格式调研

打开日期 2026-12-22。引号里的原句是从打开过的页面逐字摘的，只去掉了 Markdown 记号（链接、反引号、加粗、引用前缀）和换行；全部用脚本对下载下来的原文核对过。下载件在 src_protocols/。

## 一、事实表


### Q1 ACP

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F1 | ACP 走 JSON-RPC 2.0，分 methods 和 notifications | https://agentclientprotocol.com/protocol/v1/overview.md | The protocol follows the JSON-RPC 2.0 specification with two types of messages: | 页面未标日期，2026-12-22 打开 |
| F2 | Agent 通常是 Client 拉起的子进程 | https://agentclientprotocol.com/protocol/v1/overview.md | They typically run as subprocesses of the Client. | 页面未标日期，2026-12-22 打开 |
| F3 | 一轮对话的消息：session/prompt、session/update 通知、权限请求、session/cancel、以 stop reason 结束 | https://agentclientprotocol.com/protocol/v1/overview.md | Turn ends and the Agent sends the session/prompt response with a stop reason | 页面未标日期，2026-12-22 打开 |
| F4 | v1 只定义了 stdio 一种传输；远程 HTTP 传输还在 RFD | https://agentclientprotocol.com/protocol/v1/transports.md | The protocol currently defines one transport mechanism for agent-client communication: stdio, communication over standard in and standard out. A remote transport based on Streamable HTTP is being specified in the transport RFD. | 页面未标日期，2026-12-22 打开 |
| F5 | 版本协商用整数，当前稳定版请求里是 protocolVersion 1；省略的能力一律按不支持处理 | https://agentclientprotocol.com/protocol/v1/initialization.md | Clients and Agents MUST treat all capabilities omitted in the initialize request as UNSUPPORTED. | 页面未标日期，2026-12-22 打开 |
| F6 | ACP v2 从 Draft 进到 Preview（还不是稳定版） | https://agentclientprotocol.com/announcements/acp-v2-preview.md | v2 is a Preview. We think v2 is ready to build on, and we will aim to avoid large breaking changes from here, but it is not frozen. | 2026-11-20 |
| F7 | v2 给 session/prompt 加了 idempotencyKey，重发不会插两条 | https://agentclientprotocol.com/announcements/acp-v2-preview.md | A Client that never got a response sends the prompt again with the same key. While the Agent retains the key, it returns the original messageId and doesn't insert a second message. | 2026-11-20 |
| F8 | 权限请求：Agent 调 Client 的 session/request_permission；选项种类 allow_once / allow_always / reject_once / reject_always | https://agentclientprotocol.com/protocol/v1/tool-calls.md | The Agent MAY request permission from the user before executing a tool call by calling the session/request_permission method: | 页面未标日期，2026-12-22 打开 |
| F9 | allow_always 的记忆归 Agent 管，范围由 Agent 决定 | https://agentclientprotocol.com/protocol/v1/tool-calls.md | The Agent owns remembered decisions. | 页面未标日期，2026-12-22 打开 |
| F10 | 回合被取消时 Client 必须用 cancelled 回掉挂着的权限请求（v1） | https://agentclientprotocol.com/protocol/v1/tool-calls.md | If the current prompt turn gets cancelled, the Client MUST respond with the "cancelled" outcome: | 页面未标日期，2026-12-22 打开 |
| F11 | 权限请求只是建议性的：操作由 Agent 自己执行 | https://agentclientprotocol.com/protocol/v1/security.md | Permission requests are advisory: the Agent performs its own operations and is responsible for honoring the user's decision. | 页面未标日期，2026-12-22 打开 |
| F12 | ACP 本身不做沙箱 | https://agentclientprotocol.com/protocol/v1/security.md | The Agent runs with whatever permissions its process is given. ACP itself does not sandbox it. | 页面未标日期，2026-12-22 打开 |
| F13 | 建会话时 Client 把 MCP 配置传给 Agent；所有 Agent 必须支持 stdio MCP，HTTP/SSE 可选 | https://agentclientprotocol.com/protocol/v1/session-setup.md | All Agents MUST support the stdio transport, while HTTP and SSE transports are optional capabilities that can be checked during initialization. | 页面未标日期，2026-12-22 打开 |
| F14 | 子 agent 会话（child session）在 v1 已稳定，v2 进基线 | https://agentclientprotocol.com/announcements/acp-v2-preview.md | Agents can expose the subagents they delegate work to as child sessions. Each child has its own sessionId | 2026-11-20 |
| F15 | Claude 走适配器 claude-agent-acp（基于 Claude Agent SDK），不是 Claude Code 原生 | https://agentclientprotocol.com/get-started/agents.md | claude-agent-acp adapter | 页面未标日期，2026-12-22 打开 |
| F16 | claude-agent-acp 有自带 claude CLI 的独立可执行文件，不需要 Node | https://raw.githubusercontent.com/agentclientprotocol/claude-agent-acp/main/README.md | They need no Node.js install. Each holds two files: claude-agent-acp, and the Claude CLI (claude) it runs. | README，main 分支；最新发布 v0.119.2 = 2026-12-22 |
| F17 | Codex 走 codex-acp 适配器：起 Codex App Server 再翻译 | https://raw.githubusercontent.com/agentclientprotocol/codex-acp/main/README.md | codex-acp is a stdio ACP agent server. It starts the Codex App Server, translates ACP requests into Codex operations, and maps Codex events back into the client. | 最新发布 v2.16.2 = 2026-12-21 |
| F18 | Gemini CLI 原生支持：gemini --acp | https://geminicli.com/docs/cli/acp-mode.md | To start Gemini CLI in ACP mode, use the --acp flag: | 页面未标日期，2026-12-22 打开 |
| F19 | pi 只有社区适配器 pi-acp，自称 MVP | https://raw.githubusercontent.com/svkozak/pi-acp/main/README.md | This is an MVP-style adapter intended to be useful today and easy to iterate on. Some ACP features may be not implemented or are not supported | 最新发布 v0.0.36 = 2026-12-09 |
| F20 | pi-acp 接收 MCP 配置但没接到 pi | https://raw.githubusercontent.com/svkozak/pi-acp/main/README.md | MCP servers are accepted in ACP params and stored in session state, but not wired through to pi in this adapter. | 最新发布 v0.0.36 = 2026-12-09 |
| F21 | 官方目录还列了 Cursor、Copilot CLI、OpenCode、Goose、Kimi、Qwen Code 等 | https://agentclientprotocol.com/get-started/agents.md | GitHub Copilot CLI | 页面未标日期，2026-12-22 打开 |
| F22 | 官方 Rust crate agent-client-protocol 同时实现 Agent 和 Client 两端 | https://agentclientprotocol.com/libraries/rust.md | crate provides implementations of both sides of the Agent Client Protocol | 页面未标日期，2026-12-22 打开 |
| F23 | Rust SDK 在 2026-06-25 到 1.0.0 | https://agentclientprotocol.com/announcements/sdk-1-0-releases.md | The releases are available as agent-client-protocol v1.0.0 | 2026-06-25 |
| F24 | crates.io 上最新是 5.9.0（半年内从 1.0 到 5.9，大版本走得很快），MSRV 1.88 | https://crates.io/api/v1/crates/agent-client-protocol | "max_stable_version":"5.9.0" | 5.9.0 发布于 2026-12-11 |
| F25 | Rust SDK 的 v2 在 unstable_protocol_v2 特性后面 | https://agentclientprotocol.com/announcements/acp-v2-preview.md | Rust has v2 behind the unstable_protocol_v2 feature | 2026-11-20 |
| F26 | 坑：codex app-server 进程中途死掉，codex-acp 永远不回 session/prompt | https://github.com/agentclientprotocol/codex-acp/issues/600 | If the `codex app-server` process dies while a turn is running | issue 建于 2026-10-09，2026-12-22 时仍 open |
| F27 | 坑：claude-agent-acp 0.85.1 下 session/prompt 被并进后台任务通知后永不返回 | https://github.com/agentclientprotocol/claude-agent-acp/issues/1445 | a `session/prompt` that the CLI folds into a running task-notification cycle never returns. | issue 建于 2026-10-27，仍 open |
| F28 | 坑：pi-acp 第一条 prompt 可能无限挂起（请求没超时） | https://github.com/svkozak/pi-acp/issues/94 | the **first prompt** after session creation consistently hangs indefinitely. | issue 建于 2026-08-01，仍 open |
| F29 | ACP 官方的定位：程序驱动 agent 且每一轮都参与时用 ACP，把整件事交给别的 agent 用 A2A | https://agentclientprotocol.com/get-started/related-protocols.md | Use ACP when a program drives an Agent and stays involved during each turn. Use A2A when an agent hands a task to another agent | 页面未标日期，2026-12-22 打开 |
| F30 | Anthropic：第三方开发者做产品应使用 API key，不许替用户走订阅额度 | https://code.claude.com/docs/en/legal-and-compliance.md | Anthropic does not permit third-party developers to offer Claude.ai login into their own applications, or to route requests through Free, Pro, Max, or Ultra plan credentials on behalf of their users. | 页面未标日期，2026-12-22 打开 |
| F31 | 同页例外：用户自己用订阅登录未经修改的 Claude Code 二进制不受限制 | https://code.claude.com/docs/en/legal-and-compliance.md | Nor does it prevent an end user from signing in to the unmodified Claude Code binary with their own Claude subscription | 页面未标日期，2026-12-22 打开 |

### Q2 MCP

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F32 | 2026-07-28 版无状态：删掉 initialize 握手，每个请求带版本和能力 | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | Make MCP stateless: remove the initialize/notifications/initialized handshake. Every request now carries its protocol version and client capabilities in _meta | 规范版本 2026-07-28 |
| F33 | 删掉协议级会话和 Mcp-Session-Id；跨调用状态用服务器发的显式句柄 | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | Remove protocol-level sessions and the Mcp-Session-Id header from the Streamable HTTP transport. | 规范版本 2026-07-28 |
| F34 | 删掉 SSE 断点续传：流断了请求就丢了，要换新 ID 重发 | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | A broken response stream loses the in-flight request; clients MUST re-issue it as a new request with a new request ID | 规范版本 2026-07-28 |
| F35 | HTTP 上关掉 SSE 响应流就等于取消 | https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md | Closing the SSE response stream MUST be treated by the server as cancellation of that request. | 规范版本 2026-07-28 |
| F36 | Streamable HTTP 服务器必须校验 Origin 防 DNS rebinding，本地时应只绑 127.0.0.1 | https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http.md | Servers MUST validate the Origin header on all incoming connections to prevent DNS rebinding attacks. | 规范版本 2026-07-28 |
| F37 | 服务器要补充输入时返回 input_required，客户端带 inputResponses 重试原请求（MRTR） | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | Servers return an InputRequiredResult (resultType: "input_required") whose inputRequests field carries the requests for the additional information needed to process the request. | 规范版本 2026-07-28 |
| F38 | requestState 是服务器的不透明串，客户端原样回传，不许解析或改 | https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr.md | Clients MUST NOT inspect, parse, modify, or make any assumptions about its contents. | 规范版本 2026-07-28 |
| F39 | tasks 从核心移成官方扩展 io.modelcontextprotocol/tasks：用 tasks/get 轮询、tasks/update 补输入，删了 tasks/list | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | Move experimental tasks out of the core protocol and into an official extension (io.modelcontextprotocol/tasks). | 规范版本 2026-07-28 |
| F40 | task ID 是持久句柄，客户端重启后可继续轮询 | https://modelcontextprotocol.io/extensions/tasks/overview.md | A task ID is a durable handle. If the client disconnects or restarts, it can resume polling with the same ID. | 页面未标日期，2026-12-22 打开 |
| F41 | 取消是协作式的，服务器可以不停 | https://modelcontextprotocol.io/extensions/tasks/overview.md | Cancellation is cooperative — the server acknowledges the intent but is not obligated to stop the work. | 页面未标日期，2026-12-22 打开 |
| F42 | 官方支持表：Claude Code 勾了 Skills、Tasks（Events 支持 poll/push）；Cursor、VS Code 没勾 Tasks | https://raw.githubusercontent.com/modelcontextprotocol/modelcontextprotocol/main/docs/extensions/client-matrix.mdx | \| [Claude Code](https://claude.com/claude-code) \| \| \| \| <CHECK /> \| <CHECK /> \| | main 分支源文件，2026-12-22 打开（注意 .md 渲染页会丢掉勾） |
| F43 | Claude Code 作为客户端支持 MCP tasks，且要求 2026-07-28 版连接 | https://code.claude.com/docs/en/mcp.md | The server supports tasks and is an HTTP, stdio, or claude.ai connector server connected on protocol revision 2026-07-28 | 页面未标日期，2026-12-22 打开 |
| F44 | elicitation 分 form 和 url 两种；密码、API key、token、支付凭证禁止用 form | https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation.md | Servers MUST NOT use form mode elicitation to request sensitive information such as passwords, API keys, access tokens, or payment credentials | 规范版本 2026-07-28 |
| F45 | elicitation 结果三态 accept / decline / cancel | https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation.md | Cancel (action: "cancel"): User dismissed without making an explicit choice | 规范版本 2026-07-28 |
| F46 | structuredContent 可以是任意 JSON 值；应同时给一份文本序列化 | https://modelcontextprotocol.io/specification/2026-07-28/server/tools.md | Structured content is returned as a JSON value in the structuredContent field of a result. This can be any JSON value (object, array, string, number, boolean, or null) that conforms to the tool's outputSchema if one is defined. | 规范版本 2026-07-28 |
| F47 | 工具结果可以返回 resource_link，且不保证出现在 resources/list 里 | https://modelcontextprotocol.io/specification/2026-07-28/server/tools.md | Resource links returned by tools are not guaranteed to appear in the results of a resources/list request. | 规范版本 2026-07-28 |
| F48 | 工具注解默认不可信 | https://modelcontextprotocol.io/specification/2026-07-28/server/tools.md | clients MUST consider tool annotations to be untrusted unless they come from trusted servers. | 规范版本 2026-07-28 |
| F49 | Roots、Sampling、Logging 弃用，新实现不该再加 | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | Deprecate the Roots, Sampling, and Logging features | 规范版本 2026-07-28 |
| F50 | 动态客户端注册（DCR）弃用，改推 Client ID Metadata Documents；DCR 仍可兜底 | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | Deprecate the OAuth 2.0 Dynamic Client Registration Protocol | 规范版本 2026-07-28 |
| F51 | 用 CIMD 时客户端必须在 HTTPS 地址上托管自己的元数据文档 | https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration.md | Clients MUST host their metadata document at an HTTPS URL following RFC requirements | 规范版本 2026-07-28 |
| F52 | stdio 传输不该走这套 OAuth 规范 | https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/index.md | Implementations using an STDIO transport SHOULD NOT follow this specification | 规范版本 2026-07-28 |
| F53 | 客户端必须做 RFC 8707 Resource Indicators | https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/index.md | MCP clients MUST implement Resource Indicators for OAuth 2.0 as defined in RFC 8707 | 规范版本 2026-07-28 |
| F54 | 凭证按签发者（issuer）存，换了授权服务器不许复用 | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | clients MUST key persisted credentials by the issuer identifier | 规范版本 2026-07-28 |
| F55 | 新客户端对老服务器直接失败；要兼容得做“双时代”：先 server/discover，失败回退 initialize | https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning.md | the probe returns a non-modern error or times out, and the client falls back to initialize. | 规范版本 2026-07-28 |
| F56 | 官方 Rust SDK 是 Tier 1 | https://modelcontextprotocol.io/docs/2026-07-28/sdk.md | modelcontextprotocol/rust-sdk) \| Tier 1 | 页面未标日期，2026-12-22 打开 |
| F57 | rmcp 实现 2026-07-28，并兼容 2025-11-25 及更早 | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/README.md | This SDK implements the stable MCP 2026-07-28 specification while remaining fully compatible with the 2025-11-25 release and earlier versions. | README main 分支 |
| F58 | rmcp 最新 3.17.0，MSRV 1.88；3.9.0(11-05) 到 3.17.0(12-22) 约 7 周发了 9 版 | https://crates.io/api/v1/crates/rmcp | "max_stable_version":"3.17.0" | 2026-12-22 |
| F59 | rmcp 有 auth、elicitation 等 feature 开关（OAuth 现成） | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/crates/rmcp/Cargo.toml | auth = ["dep:async-trait", "dep:oauth2", "__reqwest", "dep:url"] | main 分支 |
| F60 | 坑：rmcp 1.4.0 之前 HTTP 服务端不校验 Host，可被 DNS rebinding（CVE-2026-42559） | https://github.com/advisories/GHSA-89vp-x53w-74fx | did not validate the incoming `Host` header. This allowed a malicious public website, via a DNS rebinding attack, to send authenticated requests to an MCP server | 发布 2026-05-06（全局公告库） |
| F61 | rmcp 服务端默认只放行 loopback Host，但 Origin 允许名单默认空=不校验 Origin | https://raw.githubusercontent.com/modelcontextprotocol/rust-sdk/main/crates/rmcp/src/transport/streamable_http_server/tower.rs | Defaults to an empty list, which disables Origin validation | main 分支 |
| F62 | 坑（未修）：客户端不读某条 SSE 流时，同会话其他请求被堵住 | https://github.com/modelcontextprotocol/rust-sdk/issues/1682 | if a client stops reading one SSE stream, the other requests in the same session stop getting answers | 2026-12-16，open |
| F63 | 另有官方扩展 Events（poll/push/webhook 订阅上游事件），SEP 已 Final、扩展仍是 Beta | https://modelcontextprotocol.io/extensions/events/overview.md | SEP-3415 is Final, and the extension is in Beta. | 页面未标日期，2026-12-22 打开 |

### Q3 A2A

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F64 | A2A v1.0 于 2026 年 3 月发布；2026-08 并入 Agentic AI Foundation | https://aaif.io/blog/a2a-joins-aaif | A2A v1.0, the first stable specification, shipped in March 2026. | 2026-08-17 |
| F65 | 最新正式发布 v1.0.1；另有 v1.1.0-rc 标签（2026-10-29 提交） | https://github.com/a2aproject/A2A/releases/tag/v1.0.1 | "tag_name":"v1.0.1" | 2026-05-28 |
| F66 | A2A 解决跨边界（别的团队、部门、伙伴）的 agent 协作 | https://raw.githubusercontent.com/a2aproject/A2A/main/docs/topics/a2a-and-mcp.md | It connects agents across that boundary. The other agent may belong to another team, another department, or a partner organization. | main 分支 |
| F67 | 有官方组织下的 Rust SDK（a2aproject/a2a-rs，面向 A2A v1） | https://raw.githubusercontent.com/a2aproject/a2a-rs/main/README.md | is a Rust workspace for the A2A v1 protocol. | main 分支；2026-12-17 有发布 |

### Q4 Skills/插件

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F68 | SKILL.md frontmatter：name、description 必填 | https://agentskills.io/specification.md | \| name \| Yes \| Max 64 characters. Lowercase letters, numbers, and hyphens only. Must not start or end with a hyphen. \| | 页面未标日期，2026-12-22 打开 |
| F69 | 可选字段：license、compatibility、metadata、allowed-tools（实验性） | https://agentskills.io/specification.md | \| allowed-tools \| No \| Space-separated string of pre-approved tools the skill may use. (Experimental) \| | 页面未标日期，2026-12-22 打开 |
| F70 | 渐进加载：启动只读 name+description，激活时读全文，资源按需 | https://agentskills.io/specification.md | Agents load skills progressively, pulling in more detail only as a task calls for it. | 页面未标日期，2026-12-22 打开 |
| F71 | 客户端指南：.agents/skills 是广泛采用的跨客户端目录约定 | https://agentskills.io/client-implementation/adding-skills-support.md | The .agents/skills/ paths have emerged as a widely-adopted convention for cross-client skill sharing. | 页面未标日期，2026-12-22 打开 |
| F72 | 指南建议宽松校验：名字不合规只告警仍加载；缺 description 才跳过 | https://agentskills.io/client-implementation/adding-skills-support.md | Name doesn't match the parent directory name → warn, load anyway | 页面未标日期，2026-12-22 打开 |
| F73 | 项目级 skill 可能不可信，建议按目录信任门控 | https://agentskills.io/client-implementation/adding-skills-support.md | Consider gating project-level skill loading on a trust check | 页面未标日期，2026-12-22 打开 |
| F74 | 指南说的惯例：项目级覆盖用户级 | https://agentskills.io/client-implementation/adding-skills-support.md | The universal convention across existing implementations: project-level skills override user-level skills. | 页面未标日期，2026-12-22 打开 |
| F75 | 但 Claude Code 实际相反：enterprise > personal > project | https://code.claude.com/docs/en/skills.md | Enterprise over personal, and personal over project. | 页面未标日期，2026-12-22 打开 |
| F76 | Claude Code 在标准外扩展了很多 frontmatter；标准路径只认 6 个字段 | https://code.claude.com/docs/en/skills.md | Claude Code extends the standard with additional features like invocation control, subagent execution, and dynamic context injection. | 页面未标日期，2026-12-22 打开 |
| F77 | Codex 扫 .agents/skills（当前目录一路到仓库根）和 $HOME/.agents/skills | https://developers.openai.com/codex/skills.md | For repositories, Codex scans .agents/skills in every directory from your current working directory up to the repository root. | 页面未标日期，2026-12-22 打开 |
| F78 | Claude 插件清单 .claude-plugin/plugin.json 可省略 | https://code.claude.com/docs/en/plugins-reference.md | The manifest is optional. Without it, Claude Code loads the components it finds in the standard layout. | 页面未标日期，2026-12-22 打开 |
| F79 | Claude 清单唯一必填是 name | https://code.claude.com/docs/en/plugins-reference.md | name is the only required key. | 页面未标日期，2026-12-22 打开 |
| F80 | Claude 插件的 MCP 默认放插件根的 .mcp.json | https://code.claude.com/docs/en/plugins-reference.md | \| MCP servers \| .mcp.json \| MCP server definitions \| | 页面未标日期，2026-12-22 打开 |
| F81 | Claude 插件变量 ${CLAUDE_PLUGIN_ROOT}、${CLAUDE_PLUGIN_DATA} | https://code.claude.com/docs/en/plugins-reference.md | \| ${CLAUDE_PLUGIN_ROOT} \| Absolute path of the plugin's installed version \| | 页面未标日期，2026-12-22 打开 |
| F82 | .mcp.json 支持 ${VAR} 和 ${VAR:-default} | https://code.claude.com/docs/en/mcp.md | ${VAR:-default}: expands to the value of VAR if VAR is set, or to default if it is unset | 页面未标日期，2026-12-22 打开 |
| F83 | 有 url 没 type 是配置错误（无 type 按 stdio 读） | https://code.claude.com/docs/en/mcp.md | A JSON entry that has a url but no type is a configuration error, because Claude Code reads an entry with no type as a stdio server. | 页面未标日期，2026-12-22 打开 |
| F84 | type 里 streamable-http 是 http 的别名 | https://code.claude.com/docs/en/mcp.md | the type field accepts streamable-http as an alias for http. | 页面未标日期，2026-12-22 打开 |
| F85 | 项目里的 .mcp.json 要用户批准后才用 | https://code.claude.com/docs/en/mcp.md | For security reasons, Claude Code prompts for approval in interactive sessions before using project-scoped servers from .mcp.json files. | 页面未标日期，2026-12-22 打开 |
| F86 | Codex/ChatGPT 现在推荐根目录 plugin.json（Agent Plugins 可移植格式），.codex-plugin/plugin.json 只作兼容兜底 | https://developers.openai.com/plugins/build/plugins.md | Existing .codex-plugin/plugin.json files remain supported as a compatibility fallback. | 页面未标日期，2026-12-22 打开 |
| F87 | OpenAI 也接受旧格式和 Claude 兼容清单 | https://developers.openai.com/plugins/build/plugins.md | OpenAI also accepts legacy and Claude-compatible manifests, but new packages should use this format. | 页面未标日期，2026-12-22 打开 |
| F88 | 可移植插件：根 plugin.json + skills/ + mcp.json | https://developers.openai.com/plugins/build/plugins.md | A portable plugin has a plugin.json manifest at its root. It can also include a skills/ directory, an mcp.json file for bundled MCP servers, and assets. | 页面未标日期，2026-12-22 打开 |
| F89 | Codex 自己的 MCP 配置是 config.toml 里的 [mcp_servers.<name>]，不是 JSON | https://developers.openai.com/codex/mcp.md | Configure each MCP server with a [mcp_servers.<server-name>] table in the configuration file. | 页面未标日期，2026-12-22 打开 |
| F90 | 重要变化：Cursor 已改名 Grok Build（cursor.com 插件文档 308 跳到 docs.grok.com） | https://grok.com/news/cursor-is-now-grok-build | Cursor becomes the Grok Build desktop app | 2026-11-30 |
| F91 | 原 Cursor 支持两种格式：根 plugin.json（Agent Plugins，仅 skills+MCP）和 .cursor-plugin/plugin.json（全量） | https://docs.grok.com/build/agents-window/reference/plugins.md | \| Grok Build Plugins \| .cursor-plugin/plugin.json \| Skills, MCP servers, rules, agents, commands, hooks, variables \| | 页面未标日期，2026-12-22 打开 |
| F92 | 它展开 ${CURSOR_PLUGIN_ROOT}、${CLAUDE_PLUGIN_ROOT}，但不展开标准的 ${PLUGIN_ROOT}/${PLUGIN_DATA} | https://docs.grok.com/build/agents-window/reference/plugins.md | It does not expand the standard's ${PLUGIN_ROOT} and ${PLUGIN_DATA} variables | 页面未标日期，2026-12-22 打开 |
| F93 | Agent Plugins 规范现为 1.1.0 Published | https://agent-plugins.org/llms.txt | This specification defines version 1.1.0 of the Agent Plugins format. | 页面未标日期，2026-12-22 打开 |
| F94 | 可移植组件类型：skills、MCP servers、hooks | https://agent-plugins.org/llms.txt | The portable component types defined by this specification are skills, MCP servers, and hooks. | 页面未标日期，2026-12-22 打开 |
| F95 | 客户端可以忽略不支持的组件类型 | https://agent-plugins.org/llms.txt | Clients MUST ignore component types they do not support. | 页面未标日期，2026-12-22 打开 |
| F96 | 支持 MCP 的客户端至少支持 stdio 或 streamable-http 之一 | https://agent-plugins.org/llms.txt | A client that supports Agent Plugins MCP servers MUST support at least one of stdio or streamable-http and SHOULD support both. | 页面未标日期，2026-12-22 打开 |
| F97 | 插件包路径解析后必须留在插件根内（含软链接） | https://agent-plugins.org/llms.txt | clients MUST reject package paths that resolve outside it. | 页面未标日期，2026-12-22 打开 |
| F98 | 对这种 mcp.json，除两个插件变量外不许做任何别的展开 | https://agent-plugins.org/llms.txt | Unrecognized placeholder-like text MUST remain literal. Clients MUST NOT perform any other placeholder or environment-variable expansion. | 页面未标日期，2026-12-22 打开 |

### Q5 AGENTS.md

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F99 | 嵌套 AGENTS.md：离被编辑文件最近的赢，用户对话指令高于一切 | https://agents.md | The closest AGENTS.md to the edited file wins; explicit user chat prompts override everything. | 页面未标日期，2026-12-22 打开 |
| F100 | 没有必填字段，就是普通 Markdown | https://agents.md | No. AGENTS.md is just standard Markdown. | 页面未标日期，2026-12-22 打开 |
| F101 | AGENTS.md 由 Linux Foundation 下的 Agentic AI Foundation 托管 | https://agents.md | AGENTS.md is now stewarded by the Agentic AI Foundation under the Linux Foundation. | 页面未标日期，2026-12-22 打开 |
| F102 | Codex：先读全局 ~/.codex 的 AGENTS.override.md，否则 AGENTS.md | https://developers.openai.com/codex/guides/agents-md.md | Codex reads AGENTS.override.md if it exists. Otherwise, Codex reads AGENTS.md. | 页面未标日期，2026-12-22 打开 |
| F103 | Codex：从项目根到当前目录拼接，越近越靠后 | https://developers.openai.com/codex/guides/agents-md.md | Codex concatenates files from the root down, joining them with blank lines. | 页面未标日期，2026-12-22 打开 |
| F104 | Codex：合计默认上限 32 KiB，超了停止追加 | https://developers.openai.com/codex/guides/agents-md.md | stops adding files once the combined size reaches the limit defined by project_doc_max_bytes (32 KiB by default). | 页面未标日期，2026-12-22 打开 |
| F105 | Claude Code 默认：只有工作目录及以上没有 CLAUDE.md 时才读 AGENTS.md | https://code.claude.com/docs/en/memory.md | By default, Claude reads AGENTS.md only when you have no CLAUDE.md in your working directory or above it. | 页面未标日期，2026-12-22 打开 |
| F106 | 子目录的 AGENTS.md 在读到那里的文件时才加载 | https://code.claude.com/docs/en/memory.md | As Claude works in subdirectories: a subdirectory's AGENTS.md, when Claude opens a file there with the Read tool | 页面未标日期，2026-12-22 打开 |

### Q6 本地控制接口

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F107 | Codex app-server：JSON-RPC 2.0 双向，线上省掉 jsonrpc 头 | https://learn.chatgpt.com/docs/app-server.md | supports bidirectional communication using JSON-RPC 2.0 messages (with the "jsonrpc":"2.0" header omitted on the wire). | 页面未标日期，2026-12-22 打开 |
| F108 | 传输：stdio JSONL（默认）、WebSocket、Unix socket（走 HTTP Upgrade 的 WebSocket） | https://learn.chatgpt.com/docs/app-server.md | Unix socket (--listen unix:// or --listen unix://PATH): WebSocket connections over Codex's default app-server control socket or a custom Unix socket path | 页面未标日期，2026-12-22 打开 |
| F109 | WebSocket 传输是实验性且不受支持 | https://learn.chatgpt.com/docs/app-server.md | WebSocket transport is experimental and unsupported. | 页面未标日期，2026-12-22 打开 |
| F110 | 坑：非 loopback 的 WebSocket 监听当前默认不鉴权 | https://learn.chatgpt.com/docs/app-server.md | Non-loopback WebSocket listeners currently allow unauthenticated connections by default during rollout | 页面未标日期，2026-12-22 打开 |
| F111 | 鉴权：握手时 Authorization: Bearer，在 JSON-RPC initialize 之前生效 | https://learn.chatgpt.com/docs/app-server.md | app-server enforces auth before JSON-RPC initialize. | 页面未标日期，2026-12-22 打开 |
| F112 | 带 Origin 头的请求直接 403（健康检查端点） | https://learn.chatgpt.com/docs/app-server.md | Requests with an Origin header are rejected with 403 Forbidden. | 页面未标日期，2026-12-22 打开 |
| F113 | 入口队列有界，满了回 -32001 让客户端退避重试 | https://learn.chatgpt.com/docs/app-server.md | the server rejects new requests with JSON-RPC error code -32001 | 页面未标日期，2026-12-22 打开 |
| F114 | 每个连接先 initialize 一次 | https://learn.chatgpt.com/docs/app-server.md | Clients must send a single initialize request per transport connection before invoking any other method on that connection | 页面未标日期，2026-12-22 打开 |
| F115 | 实验接口要客户端显式声明 experimentalApi | https://learn.chatgpt.com/docs/app-server.md | Some app-server methods and fields are intentionally gated behind experimentalApi capability. | 页面未标日期，2026-12-22 打开 |
| F116 | 审批是服务器向客户端发请求，之后用 serverRequest/resolved 通知已解决 | https://learn.chatgpt.com/docs/app-server.md | serverRequest/resolved confirms that the pending request has been answered or cleared. | 页面未标日期，2026-12-22 打开 |
| F117 | 订阅模型；最后一个订阅者走后默认空闲 60 秒卸载线程 | https://learn.chatgpt.com/docs/app-server.md | After the last subscriber leaves, app-server unloads the thread once it has been idle for 60 seconds by default. | 页面未标日期，2026-12-22 打开 |
| F118 | 重连回放是尽力而为，命令输出只补最近 20000 字符 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/app-server/README.md | These notifications arrive before new live events and include streamed assistant text and the latest 20,000 characters of command output. | main 分支 |
| F119 | 官方原话：回放 best effort | https://raw.githubusercontent.com/openai/codex/main/codex-rs/app-server/README.md | Replay is best effort. | main 分支 |
| F120 | Claude Code 后台会话由独立 supervisor 进程托管，关终端仍在跑 | https://code.claude.com/docs/en/agent-view.md | A separate supervisor process runs them, so you can close agent view, close your shell, or start a new interactive session and your dispatched work keeps going. | 页面未标日期，2026-12-22 打开 |
| F121 | 做完且一小时以上没人连的会话进程会被停掉，再连时从盘上恢复 | https://code.claude.com/docs/en/agent-view.md | Finished or waiting for your next message, and unattached for an hour or more: the supervisor can stop the process to free resources. | 页面未标日期，2026-12-22 打开 |
| F122 | 关机重启会停掉后台会话 | https://code.claude.com/docs/en/agent-view.md | Shutting down or restarting your machine stops running background sessions. | 页面未标日期，2026-12-22 打开 |
| F123 | 状态文件不是稳定接口，要读走 claude agents --json | https://code.claude.com/docs/en/agent-view.md | The files under ~/.claude/jobs/<id>/ are not a stable interface. | 页面未标日期，2026-12-22 打开 |
| F124 | Remote Control 只出站 HTTPS，不开入站端口 | https://code.claude.com/docs/en/remote-control.md | Your local Claude Code session makes outbound HTTPS requests only and never opens inbound ports on your machine. | 页面未标日期，2026-12-22 打开 |
| F125 | server 模式断网约 10 分钟后放弃并退出 | https://code.claude.com/docs/en/remote-control.md | Claude Code gives up after roughly 10 minutes and the claude remote-control process exits. | 页面未标日期，2026-12-22 打开 |

### Q7 Telegram

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F126 | getUpdates 和 webhook 二选一；更新在服务器上最多保留 24 小时 | https://core.telegram.org/bots/api | Incoming updates are stored on the server until the bot receives them either way, but they will not be kept longer than 24 hours. | 页面顶部最新条目 2026-11-22（Bot API 10.5） |
| F127 | getUpdates 就是长轮询（出站请求） | https://core.telegram.org/bots/api | Use this method to receive incoming updates using long polling | Bot API 10.5，2026-11-22 |
| F128 | 用大于已收 update_id 的 offset 调用即视为确认 | https://core.telegram.org/bots/api | An update is considered confirmed as soon as getUpdates is called with an offset higher than its update_id. | Bot API 10.5 |
| F129 | update_id 递增；一周没有更新后下一个是随机值 | https://core.telegram.org/bots/api | If there are no new updates for at least a week, then the identifier of the next update will be chosen randomly instead of sequentially. | Bot API 10.5 |
| F130 | sendMessage 文本 1-4096 字符（实体解析后） | https://core.telegram.org/bots/api | Text of the message to be sent, 1-4096 characters after entities parsing | Bot API 10.5 |
| F131 | 按钮 callback_data 1-64 字节 | https://core.telegram.org/bots/api | Data to be sent in a callback query to the bot when the button is pressed, 1-64 bytes | Bot API 10.5 |
| F132 | 按钮按下后必须 answerCallbackQuery，否则客户端一直转圈 | https://core.telegram.org/bots/api | It is, therefore, necessary to react by calling answerCallbackQuery even if no notification to the user is needed | Bot API 10.5 |
| F133 | 单聊别超过每秒 1 条，超了会 429 | https://core.telegram.org/bots/faq | In a single chat, avoid sending more than one message per second. We may allow short bursts that go over this limit, but eventually you'll begin receiving 429 errors. | 页面未标日期，2026-12-22 打开 |
| F134 | 群里每分钟不超过 20 条 | https://core.telegram.org/bots/faq | In a group, bots are not be able to send more than 20 messages per minute. | 页面未标日期，2026-12-22 打开 |
| F135 | 群发约 30 条/秒 | https://core.telegram.org/bots/faq | For bulk notifications, bots are not able to broadcast more than about 30 messages per second | 页面未标日期，2026-12-22 打开 |
| F136 | 同一 token 两个进程轮询会报 409 Conflict | https://raw.githubusercontent.com/tdlib/telegram-bot-api/master/telegram-bot-api/Client.cpp | Conflict: terminated by other getUpdates request; make sure that only one bot instance is running | 官方 Bot API server 源码 master 分支 |
| F137 | 同类产品做法：OpenClaw 对陌生私聊默认要配对码批准 | https://docs.openclaw.ai/channels/pairing.md | Their messages are not processed until you approve the code. | 页面未标日期，2026-12-22 打开 |
| F138 | Telegram 端到端加密只在 Secret Chats；普通（云）聊天是客户端-服务器加密 | https://telegram.org/faq | Server-client encryption is used in Cloud Chats (private and group chats), Secret Chats use an additional layer of client-client encryption. | 页面未标日期，2026-12-22 打开 |
| F139 | Rust 库：teloxide 最新 0.17.0（2025-07-11），之后没发版 | https://crates.io/api/v1/crates/teloxide | "max_stable_version":"0.17.0" | 2025-07-11 |
| F140 | Rust 库 frankenstein 跟到 Bot API 10.5 | https://raw.githubusercontent.com/ayrat555/frankenstein/master/README.md | up-to-date with version 10.5 of the API. | master 分支；0.54.0 = 2026-11-28 |

### Q8 Webhook

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F141 | Standard Webhooks 三个头：webhook-id、webhook-timestamp、webhook-signature | https://raw.githubusercontent.com/standard-webhooks/standard-webhooks/main/spec/standard-webhooks.md | webhook-signature: the signature(s) of this webhook. | main 分支，页面未标日期 |
| F142 | 对称签名内容是 msg_id.timestamp.payload，HMAC-SHA256，密钥是 whsec_ 后面的 base64 解码 | https://raw.githubusercontent.com/standard-webhooks/standard-webhooks/main/spec/standard-webhooks.md | The signature is the HMAC-SHA256 of the signed content, using the signing secret (the base64 decoded part after whsec_) as the key | main 分支 |
| F143 | 签名头是空格分隔的列表，用于无停机轮换密钥 | https://raw.githubusercontent.com/standard-webhooks/standard-webhooks/main/spec/standard-webhooks.md | The signature header is a space delimited list of signatures associated with this webhook. | main 分支 |
| F144 | 校验时间戳容差防重放 | https://raw.githubusercontent.com/standard-webhooks/standard-webhooks/main/spec/standard-webhooks.md | Make sure to verify the webhook-timestamp header has a timestamp that is within some allowable tolerance of the current timestamp to prevent replay attacks. | main 分支 |
| F145 | webhook-id 当幂等键 | https://raw.githubusercontent.com/standard-webhooks/standard-webhooks/main/spec/standard-webhooks.md | Use the webhook-id header as an idempotency key to prevent accidentally processing the same webhook more than once | main 分支 |
| F146 | 坑：先解析 JSON 再序列化会导致验签失败 | https://raw.githubusercontent.com/standard-webhooks/standard-webhooks/main/spec/standard-webhooks.md | many webhook consumers often accidentally parse the body as json, and then serialize it again, which can cause for failed verification | main 分支 |
| F147 | 非对称签名现为 v2a（把 endpoint ID 签进去），v1a 弃用 | https://raw.githubusercontent.com/standard-webhooks/standard-webhooks/main/spec/standard-webhooks.md | It has been deprecated in favor of v2a | main 分支 |
| F148 | 官方仓库有 Rust crate standardwebhooks 1.4.2 | https://crates.io/api/v1/crates/standardwebhooks | "max_stable_version":"1.4.2" | 2026-12-04 |
| F149 | GitHub 用 X-Hub-Signature-256，签的是密钥+payload 内容 | https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries | The hash signature is generated using your webhook's secret token and the payload contents. | 页面未标日期，2026-12-22 打开 |
| F150 | 必须常数时间比较 | https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries | Never use a plain == operator. | 页面未标日期，2026-12-22 打开 |
| F151 | GitHub 防重放靠 X-GitHub-Delivery；重投时 ID 不变 | https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks | To protect against replay attacks, you can use the X-GitHub-Delivery header to ensure that each delivery is unique per event. | 页面未标日期，2026-12-22 打开 |
| F152 | 10 秒内要回 2xx | https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks | Your server should respond with a 2XX response within 10 seconds of receiving a webhook delivery. | 页面未标日期，2026-12-22 打开 |
| F153 | GitHub 不自动重投失败的投递 | https://docs.github.com/en/webhooks/using-webhooks/handling-failed-webhook-deliveries | GitHub does not automatically redeliver failed deliveries. | 页面未标日期，2026-12-22 打开 |
| F154 | Stripe 库默认时间戳容差 5 分钟 | https://docs.stripe.com/webhooks.md | Our libraries have a default tolerance of 5 minutes between the timestamp and the current time. | 页面未标日期，2026-12-22 打开 |
| F155 | 容差设 0 等于关掉时效检查 | https://docs.stripe.com/webhooks.md | Using a tolerance value of 0 disables the recency check entirely. | 页面未标日期，2026-12-22 打开 |
| F156 | Stripe 重试最长三天 | https://docs.stripe.com/webhooks.md | Stripe attempts to deliver events to your destination for up to three days with an exponential back off in live mode. | 页面未标日期，2026-12-22 打开 |
| F157 | Stripe 不保证顺序 | https://docs.stripe.com/webhooks.md | Stripe doesn’t guarantee the delivery of events in the order that they’re generated. | 页面未标日期，2026-12-22 打开 |
| F158 | 记下处理过的 event ID 去重 | https://docs.stripe.com/webhooks.md | You can guard against duplicated event receipts by logging the event IDs you’ve processed | 页面未标日期，2026-12-22 打开 |

### Q9 本机网页安全

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F159 | rust-embed：release 时嵌进二进制，dev 时从磁盘读 | https://crates.io/crates/rust-embed | loads files into the rust binary at compile time during release and loads the file from the fs during dev. | 8.14.0 = 2026-11-11 |
| F160 | 事故：MCP Inspector <0.14.1 本地代理无鉴权→RCE（CVE-2025-49596） | https://github.com/advisories/GHSA-7f8r-222p-6f5g | are vulnerable to remote code execution due to lack of authentication between the Inspector client and proxy | 2025-06-13 |
| F161 | 事故续集：补了 token 和 Origin 检查仍可被绕——没有 Origin 头时放行 | https://github.com/modelcontextprotocol/inspector/security/advisories/GHSA-vcc9-3xgm-p9v4 | Browsers omit `Origin` on **same-origin GET** requests, so after a rebind these pass. | 2026-10-21 |
| F162 | 同一公告：没有任何 Host 校验（DNS rebinding 防御的另一半） | https://github.com/modelcontextprotocol/inspector/security/advisories/GHSA-vcc9-3xgm-p9v4 | There is no `Host` header validation anywhere | 2026-10-21 |
| F163 | 事故：OpenCode 本地 HTTP 服务无鉴权 + CORS *，任意网页可执行 shell（CVE-2026-22812） | https://github.com/advisories/GHSA-vxw4-wv6m-9hhh | OpenCode automatically starts an unauthenticated HTTP server that allows any local process—or any website via permissive CORS—to execute arbitrary shell commands | 2026-01-13 |
| F164 | 事故：OpenClaw 控制台信任 URL 里的 gatewayUrl 并自动连接，token 被带走；只绑 loopback 也中招（CVE-2026-25253） | https://github.com/advisories/GHSA-g8p2-7wf7-98mq | This vulnerability is exploitable even on instances configured to listen on loopback only, since the victim's browser initiates the outbound connection. | 2026-02-02 |
| F165 | CORS 和浏览器的 Local Network Access 都不拦顶层导航（表单提交能打到 127.0.0.1） | https://securitylabs.datadoghq.com/articles/opencode-upgrade-remote-code-execution.md | CORS and Local Network Access do not currently block top-level navigations, by design. | 2026-09-24 |
| F166 | Chrome 142 / Firefox 151 / Edge 143 起跨源访问 localhost 会弹权限框（多一层，不是替代） | https://securitylabs.datadoghq.com/articles/opencode-upgrade-remote-code-execution.md | released in Chrome 142, Firefox 151, and Edge 143, prompts users before allowing cross-origin requests to localhost | 2026-09-24 |
| F167 | tower-http 0.7 新增 CsrfLayer（Sec-Fetch-Site + Origin，移植 Go 1.25 做法） | https://raw.githubusercontent.com/tower-rs/tower-http/main/tower-http/CHANGELOG.md | csrf: add cross-site request forgery (CSRF) protection middleware, porting the cross-origin protection scheme introduced in Go 1.25 | tower-http 0.7.x，crates.io 最新 0.7.1 = 2026-08-31 |
| F168 | 它放行所有 GET/HEAD/OPTIONS | https://raw.githubusercontent.com/tower-rs/tower-http/main/tower-http/src/csrf/mod.rs | The method is GET, HEAD, or OPTIONS. | main 分支 |
| F169 | 它在 Origin 的主机端口等于请求 Host 时放行——rebinding 时两者正好相等 | https://raw.githubusercontent.com/tower-rs/tower-http/main/tower-http/src/csrf/mod.rs | The Origin's authority (host and any port) matches the request's effective | main 分支 |
| F170 | cookie 不按端口隔离 | https://www.rfc-editor.org/rfc/rfc6265.txt | Cookies do not provide isolation by port. | RFC 6265，2011-04 |
| F171 | 渲染 agent 内容的官方建议：不跑脚本、禁或净化原始 HTML | https://agentclientprotocol.com/protocol/v1/security.md | Clients SHOULD NOT run scripts from Agent content, and SHOULD disable or sanitize raw HTML when rendering Markdown. | 页面未标日期，2026-12-22 打开 |

### Q10 系统服务/睡眠

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F172 | launchd StartCalendarInterval：睡着时错过的，醒来补跑；关机错过就没了 | https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/ScheduledJobs.html | If you schedule a launchd job by setting the StartCalendarInterval key and the computer is asleep when the job should have run, your job will run when the computer wakes up. However, if the machine is off when the job should have run, the job does not execute until the next designated time occurs. | 2016-09-13（归档文档） |
| F173 | 睡眠期间多次错过会合并成一次 | https://keith.github.io/xcode-man-pages/launchd.plist.5.html | If multiple intervals transpire before the computer is woken, those events will be coalesced into one event upon wake from sleep. | man 页日期 2019-07-30（镜像；本机 man launchd.plist 同文） |
| F174 | launchd StartInterval 在睡眠时错过就丢 | https://keith.github.io/xcode-man-pages/launchd.plist.5.html | If the system is asleep during the time of the next scheduled interval firing, that interval will be missed | man 页 2019-07-30 |
| F175 | systemd 日历定时器：睡眠期间到点的醒来后补，多次只启动一次 | https://raw.githubusercontent.com/systemd/systemd/main/man/systemd.timer.xml | When a calendar timer elapses while the system is sleeping it will not be acted on immediately, but once the system is later resumed it will catch up and process all timers that triggered while the system was sleeping. | main 分支 |
| F176 | 挂起时单调时钟一般会停 | https://raw.githubusercontent.com/systemd/systemd/main/man/systemd.timer.xml | If the computer is temporarily suspended, the monotonic clock generally pauses, too. | main 分支 |
| F177 | Persistent=true：定时器未激活期间错过的，激活时立即补 | https://raw.githubusercontent.com/systemd/systemd/main/man/systemd.timer.xml | the service unit is triggered immediately if it would have been triggered at least once during the time when the timer was inactive. | main 分支 |
| F178 | WakeSystem= 能唤醒机器但需要权限 | https://raw.githubusercontent.com/systemd/systemd/main/man/systemd.timer.xml | Note that this functionality requires privileges | main 分支 |
| F179 | loginctl enable-linger 让用户服务开机即起、注销不停 | https://raw.githubusercontent.com/systemd/systemd/main/man/loginctl.xml | If enabled for a specific user, a user manager is spawned for the user at boot and kept around after logouts. | main 分支 |
| F180 | Windows 服务都在 session 0，不能直接和用户交互 | https://learn.microsoft.com/en-us/windows/win32/services/interactive-services | All services run in Terminal Services session 0. | ms.date 2018-05-31 |
| F181 | 计划任务 StartWhenAvailable 默认 False | https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-startwhenavailable | The default is False. | ms.date 2018-05-31 |
| F182 | 计划任务可设 WakeToRun 唤醒机器 | https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-waketorun | indicates that the Task Scheduler will wake the computer when it is time to run the task. | ms.date 2018-05-31 |
| F183 | Rust crate service-manager 0.11.0，支持 sc.exe、WinSW、launchd、systemd（无计划任务） | https://crates.io/api/v1/crates/service-manager | "max_stable_version":"0.11.0" | 2026-02-18 |
| F184 | 坑：macOS 上 status() 对运行中的服务返回 Stopped | https://github.com/chipsenkbeil/service-manager-rs/issues/41 | returns `ServiceStatus::Stopped(None)` for services that are actively running with a PID. | 2026-01-21，open |
| F185 | 坑：仍用 Apple 已弃用的 launchctl load/unload | https://github.com/chipsenkbeil/service-manager-rs/issues/47 | Apple has deprecated `load/unload` (since Yosemite) | 2026-10-13，open |
| F186 | Claude 桌面版：合盖照样睡眠 | https://code.claude.com/docs/en/desktop-scheduled-tasks.md | Closing the laptop lid still puts it to sleep. | 页面未标日期，2026-12-22 打开 |
| F187 | Claude 桌面版补跑策略：7 天内只补最近错过的一次，更早丢弃 | https://code.claude.com/docs/en/desktop-scheduled-tasks.md | Desktop starts exactly one catch-up run for the most recently missed time and discards anything older. | 页面未标日期，2026-12-22 打开 |
| F188 | 同页提醒：9 点的任务可能晚上 11 点才跑 | https://code.claude.com/docs/en/desktop-scheduled-tasks.md | A task scheduled for 9am might run at 11pm if your computer was asleep all day. | 页面未标日期，2026-12-22 打开 |

### Q11 OTel

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F189 | GenAI 语义约定已搬出主仓库到 semantic-conventions-genai | https://raw.githubusercontent.com/open-telemetry/semantic-conventions/main/docs/gen-ai/README.md | GenAI semantic conventions have moved to the OpenTelemetry GenAI semantic conventions repository. | main 分支 |
| F190 | 整体状态仍是 Development（不稳定） | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/README.md | Status: Development | main 分支 |
| F191 | 默认不该采集指令、输入、输出内容 | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/README.md | OpenTelemetry instrumentations SHOULD NOT capture them by default, but SHOULD provide an option for users to opt in. | main 分支 |
| F192 | 新仓库首个发布 v0.1.0；schema URL 带 -dev | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/README.md | Use https://opentelemetry.io/schemas/semconv-genai-dev/X.Y.Z-dev as the schema URL in telemetry that follows release vX.Y.Z. | v0.1.0 发布于 2026-11-21（GitHub releases） |
| F193 | 有 invoke_agent（含进程内 agent/workflow 入口）等 span，均 development | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/invoke-agent.md | Describes an in-process GenAI agent, workflow, or framework entrypoint invocation. | main 分支 |
| F194 | MCP 2026-07-28 规定了 _meta 里传 traceparent 等的约定 | https://modelcontextprotocol.io/specification/2026-07-28/changelog.md | Document OpenTelemetry trace context propagation conventions for _meta keys (traceparent, tracestate, baggage) | 规范版本 2026-07-28 |

### Q10 系统服务/睡眠

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F195 | 坑：macOS 上后台会话读不到 Desktop/Documents/Downloads（Claude Code 文档的已知问题标题） | https://code.claude.com/docs/en/agent-view.md | Background sessions can't read Desktop, Documents, or Downloads on macOS | 页面未标日期，2026-12-22 打开 |

### Q6 本地控制接口

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F196 | 睡眠时正在出回答的会话，醒来可能没反应 | https://code.claude.com/docs/en/agent-view.md | A session that was mid-response when the machine slept can come back unresponsive. | 页面未标日期，2026-12-22 打开 |

### Q11 OTel

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F197 | 约定里有 invoke_workflow 操作名（development） | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/registry/spans/gen_ai.client.inference.md | \| `invoke_workflow` \| Invoke GenAI workflow \| | main 分支 |

### Q6 本地控制接口

| 编号 | 事实 | 网址 | 原句 | 日期/版本 |
|---|---|---|---|---|
| F198 | Codex 的实验性人工命令检查点：审批时没有可用连接就直接拒绝 | https://raw.githubusercontent.com/openai/codex/main/codex-rs/app-server/README.md | With no capable connection when approval is requested, the command is rejected. | main 分支 |

（每张表的小标题就是它和哪个问题有关。末尾几条是后补的，会单独成表。）

## 二、每个问题的答案

## Q1 ACP

版本和状态
- 稳定版是 v1（握手里 protocolVersion 1）[F5]；v2 在 2026-11-20 进 Preview，没冻结[F6]。Rust SDK 1.0 于 2026-06 发布[F23]，现在 5.9.0[F24]，v2 在 unstable 特性后[F25]。crate 版本号和协议版本号是两回事。
- v1 只有 stdio 传输（换行分隔）[F4]；远程传输还是 RFD。

消息种类
- JSON-RPC 2.0 的 methods + notifications[F1]。主线：initialize → (authenticate) → session/new|load → session/prompt → 多条 session/update → session/request_permission（agent 反向请求）→ session/cancel → 带 stop reason 的回复[F3]。子 agent 以子会话暴露[F14]。建会话时可把 MCP 配置交给 agent[F13]。

权限怎么走
- agent 发 session/request_permission，带四类选项[F8]；allow_always 的记忆和范围归 agent[F9]；v1 取消时 client 要回 cancelled[F10]。

谁支持
- Claude：适配器[F15]，有免 Node 的单文件版[F16]。Codex：适配器，内部起 app-server[F17]。Gemini CLI：原生 --acp[F18]。pi：社区 MVP 适配器[F19]，MCP 没接通[F20]。其他见官方目录[F21]。
- pi-acp 会不会把工具权限转成 session/request_permission：README 里没查到。

能不能当“外部执行器”的进程间协议
- 能。官方定位就是“一个程序驱动 agent 并每轮参与”[F29]，agent 通常是子进程[F2]，Rust 官方库同时给 client 端[F22]。
- 三个限制必须写进设计：权限是建议性的[F11]；不做沙箱[F12]；v1 没有 prompt 幂等键，v2 才有[F7]。

别人踩过的坑
- 适配器挂死三例，都还 open：codex 子进程死后不回[F26]；claude 适配器在后台任务通知时不回[F27]；pi 冷启动第一条不回[F28]。
- Claude 订阅条款：第三方产品不许替用户走订阅额度[F30]，但用户用订阅登录未改动的官方二进制不受限[F31]。经 claude-agent-acp（Agent SDK）用个人订阅算哪一种：拿不准，上述两句没有直接回答。

## Q2 MCP

最新版 2026-07-28
- 无状态化：没有 initialize 握手和 session id[F32,F33]；没有 SSE 续传，断了用新 ID 重发[F34]（对有副作用的工具，重发等于可能执行两次，这是我的推断）；HTTP 上关流即取消[F35]。
- 反向请求改成 MRTR：返回 input_required，客户端带答案重试[F37]；requestState 不透明[F38]。
- tasks 变扩展，轮询式[F39]，ID 持久[F40]，取消不保证停[F41]。Claude Code 支持[F42,F43]。
- elicitation：form/url，秘密必须走 url[F44]，三态结果[F45]。
- 结构化输出任意 JSON[F46]；resource_link[F47]；注解不可信[F48]。
- 弃用 Roots/Sampling/Logging[F49]、DCR[F50]。另有 Events 扩展（Beta）[F63]。
- 远程授权：OAuth，Resource Indicators 必做[F53]，凭证按 issuer 存[F54]，stdio 不走这套[F52]。
- 兼容：新旧两代要自己探测回退[F55]。

rmcp
- Tier 1[F56]，支持 2026-07-28 并兼容旧版[F57]，3.17.0、发版很快[F58]，带 OAuth 等特性[F59]。

坑
- CIMD 要求客户端在 HTTPS 上托管元数据[F51]，本机单文件程序自己做不到（推断）。
- rmcp 出过 DNS rebinding 漏洞[F60]；现在默认查 Host 但默认不查 Origin[F61]；另有未修的流阻塞[F62]。

## Q3 A2A

- v1.0 在 2026-03 发布，2026-08 进 AAIF[F64]；最新正式版 v1.0.1[F65]；Rust SDK 存在[F67]。
- 它解决跨团队/跨组织协作[F66]。单用户、本机、子 agent 都在自己运行时里，没有要接的对端，Phase 1.5 不必接（这是判断，不是规范原文）。

## Q4 Agent Skills 和插件清单

Agent Skills 字段：name、description 必填[F68]；license、compatibility、metadata、allowed-tools 可选[F69]；渐进加载[F70]。规范页面没看到版本号。

三家（加开放规范）清单
- Agent Plugins 1.1.0[F93]：根 plugin.json（$schema、name 必填），skills/、mcp.json、hooks.json[F94]。
- Claude Code：.claude-plugin/plugin.json 可省[F78]，只有 name 必填[F79]，.mcp.json[F80]，变量 ${CLAUDE_PLUGIN_ROOT}[F81]。插件文档里没查到它支持 Agent Plugins。
- Codex：推荐根 plugin.json，.codex-plugin 兜底[F86,F88]，也收 Claude 兼容清单[F87]；用户级 MCP 是 TOML[F89]。
- Cursor（现名 Grok Build[F90]）：两种格式[F91]。

“别人的 skill 和 MCP 配置直接能用”的坑
- 目录：.agents/skills 是跨客户端约定[F71]，Codex 用它[F77]；Claude 用户的 skill 在 .claude/skills。
- 同名优先级互相矛盾：指南说项目覆盖用户[F74]，Claude Code 相反[F75]。
- Claude 扩展了大量 frontmatter[F76]，读到不认识的字段不能报错。
- 两种 MCP JSON 规则不同：.mcp.json 做 ${VAR} 展开[F82]、无 type 即 stdio[F83]、streamable-http 是别名[F84]；Agent Plugins 的 mcp.json 禁止其他展开[F98]。
- 变量名不通用：原 Cursor 不展开标准的 ${PLUGIN_ROOT}[F92]。
- 安全：项目级 skill 要信任门控[F73]，项目 .mcp.json 要批准[F85]，路径不许逃出插件根[F97]。

## Q5 AGENTS.md

- 纯 Markdown、无必填字段[F100]；嵌套时最近者赢，用户指令最高[F99]；AAIF 托管[F101]。
- Codex 的具体实现：全局[F102] + 根到 cwd 拼接[F103] + 32 KiB 上限[F104]。
- 坑：各家行为不一致。Claude Code 有 CLAUDE.md 时默认不读 AGENTS.md[F105]，子目录按需加载[F106]。超上限的内容会被静默丢掉的风险是我从 [F104] 推断的。

## Q6 本地控制接口

Codex app-server
- JSON-RPC 双向[F107]；stdio / WebSocket / UDS[F108]；每连接先 initialize[F114]；实验接口显式开启[F115]；审批是反向请求[F116]（某实验路径无人可批时直接拒[F198]）；订阅和卸载[F117]；有界队列[F113]；带 Origin 的请求拒绝[F112]；Bearer 鉴权在握手层[F111]。
- 断线续传是尽力回放[F118,F119]。文档里没查到按事件序号续传或 prompt 幂等键。
- 坑：WebSocket 实验性不受支持[F109]，非 loopback 默认无鉴权[F110]。

Claude Code
- supervisor 托管后台会话[F120]，空闲回收[F121]，重启即停[F122]，睡眠后可能卡住[F196]，内部状态文件不是接口[F123]。
- Remote Control 只出站[F124]，经 Anthropic 中转，断网超时退出[F125]。

## Q7 Telegram

- 长轮询不需要公网地址：getUpdates 是客户端出站请求[F127]（“不需要公网地址”是由此推出的）；与 webhook 互斥[F126]。
- 限制：文本 4096[F130]；callback_data 64 字节[F131]；按钮要应答[F132]。
- 去重：offset 确认[F128]，update_id[F129]。限流[F133,F134,F135]。
- 适合当第一个渠道：出站即可、有按钮做审批、接口是简单 HTTPS（判断）。
- 坑：离线超 24 小时消息丢[F126]；一周无消息后 id 跳成随机，不能用“大于上次最大值”去重[F129]；双实例 409[F136]；要配对/白名单挡陌生人（陌生人能给 bot 发私聊是我的推断；同类产品做法[F137]）；bot 聊天不是端到端加密（由[F138]推断，没找到直接讲 bot 的官方句子）。
- Rust 库：teloxide 一年多没发版[F139]；frankenstein 跟得紧[F140]。

## Q8 Webhook 签名

- Standard Webhooks：三个头[F141]，签 id.timestamp.payload[F142]，多签名轮换[F143]，时间容差[F144]，id 幂等[F145]；非对称 v2a[F147]；Rust crate[F148]。
- GitHub：签 payload[F149]，常数时间比较[F150]，用 delivery id 防重放[F151]。签名内容不含时间戳和 delivery id（由[F149]推断），所以去重表要持久化。
- Stripe：t + v1，默认 5 分钟[F154]，别设 0[F155]，重试三天[F156]，乱序[F157]，重复[F158]。
- 坑：先解析再序列化会验签失败[F146]；GitHub 10 秒超时且不自动重投[F152,F153]（本机常睡眠会直接丢事件，推断）。

## Q9 本机网页

- 打包：rust-embed[F159]。
- 真实事故：MCP Inspector 无鉴权 RCE[F160]，补丁又被绕[F161,F162]；OpenCode 无鉴权 + CORS *[F163]；OpenClaw 自动连 URL 参数里的地址[F164]；rmcp 不查 Host[F60]。
- 只绑 127.0.0.1 不够[F164]。表单顶层提交绕过 CORS 和 LNA[F165]；浏览器 LNA 只是附加层[F166]。
- tower-http 有 CsrfLayer[F167]，但放行所有 GET[F168]，且按 Origin==Host 放行[F169]，所以挡不住 rebinding（推断）。必须另加 Host 白名单。
- cookie 不隔端口[F170]，本机别的端口服务能读到（按同一主机名时），优先用 Authorization 头。
- 渲染模型输出要净化[F171]。

## Q10 系统服务和睡眠

- launchd：日历触发醒来补跑且合并[F172,F173]，间隔触发会丢[F174]，关机错过不补[F172]。
- systemd：日历定时器醒来补一次[F175]，单调时钟挂起时停[F176]，Persistent[F177]，唤醒要权限[F178]，linger[F179]。
- Windows：服务在 session 0[F180]；计划任务默认不补跑[F181]，可唤醒[F182]。
- 合盖会睡[F186]。产品做法：只补最近一次[F187]，并告诉模型/用户可能迟到[F188]。
- service-manager：[F183]；两个 open issue[F184,F185]。
- 坑：macOS 后台进程的目录权限[F195]。苹果现行文档里关于合盖与 launchd 的说明没查到。

## Q11 OpenTelemetry GenAI

- 搬到独立仓库[F189]，整体 Development[F190]，首个发布 v0.1.0[F192]。
- 有 invoke_agent[F193]、invoke_workflow[F197]；默认不采内容[F191]；MCP 侧约定了 trace 上下文传递[F194]。


## 三、给我们的建议

下面的“接口”指我们的 6 个接口。“选/不选”是我的判断，事实以编号为准。

### A1. 外部执行器用 ACP v1 + stdio，我们只做 client 端
- 选什么：官方 crate agent-client-protocol（process 特性），锁死版本号。一个 ACP 会话包成一个长时运行的 Tool（工作流节点可调用），不要做成 Provider。会话 id、每条 update、权限请求和答复都写进我们的日志。
- 为什么：它有自己的循环和工具，Provider 表达不了（判断）。一套代码接 Claude/Codex/Gemini/pi。
- 复用：协议类型、传输、适配器。自己写：进程监管（超时、杀进程组、崩溃判定）、权限请求到我们审批系统的映射、日志映射。
- 必须做：子进程放进 Env 沙箱（权限请求不是安全边界）；崩溃后不自动重发 prompt，记为“结果未知”让人或验收器判断（v1 没幂等键）。
- 不选：v2（Preview）；逐家解析 claude -p stream-json 或直连 app-server（每家一套，且都有现成适配器）；自定义协议；A2A。
- 测试：写一个假的 ACP agent（脚本化：挂住、中途退出、乱序 update、不回权限），CI 不依赖真模型。
- 依据：[F29,F22,F24,F6,F11,F12,F7,F26,F27,F28]
- 拿不准：个人 Claude 订阅能否经适配器使用[F30,F31]。默认按 API key 设计，不做任何登录流程。把我们自己暴露成 ACP agent（让编辑器驱动）1.5 不做。

### A2. MCP 用 rmcp，做 client，stdio + Streamable HTTP，兼容两代
- 选什么：2026-07-28 + 2025-11-25 回退；elicitation（form/url）接到同一个审批系统；MRTR 的 requestState 原样存日志，重启后能接着答；structuredContent 当任意 JSON；resource_link 按引用存。
- OAuth：用 rmcp 的 auth；顺序为手工预置凭证 → DCR 兜底 → CIMD（要先有一个托管的 HTTPS 元数据文件）。token 不进只追加日志（删不掉，推断）。
- tasks：日志里现在就留“外部句柄 + 轮询”的记录类型（审批与外部回执本来就要），等接到真正返回 task 的服务器再开扩展。拿不准：rmcp 已实现，早开成本也不高。
- 不做：Roots、Sampling、Logging（弃用）；Events 扩展（Beta，触发器先用自己的）；把我们做成 MCP server。
- 不选：自己写 MCP（rmcp 是 Tier 1）。
- 注意：有副作用的工具断流后不自动重发；锁版本。
- 依据：[F57,F56,F55,F44,F38,F34,F51,F50,F39,F49,F63,F62]

### A3. A2A：1.5 不接
- 为什么：没有跨组织对端。以后要接是在 Tool 或渠道边上加适配，不影响内核。不为它预留抽象。
- 依据：[F66,F29,F64]

### A4. Skills 按开放规范，宽松读取
- 选什么：扫 项目和用户的 .agents/skills、.claude/skills；提示里只放 name+description，激活才读全文；压缩时保住已激活内容；不认识的 frontmatter 忽略；缺 description 才跳过。
- 优先级：项目 > 用户（随指南和跨客户端惯例），重名时打告警。和 Claude Code 相反，要写进文档。拿不准。
- 安全与灵活：项目级只做一次“信任此目录”，不逐次询问。allowed-tools 是实验字段，只当提示，不能用它放宽我们的权限。
- 依据：[F68,F69,F70,F71,F72,F73,F74,F75,F76]

### A5. 插件：原生格式就用 Agent Plugins 1.1.0，不发明清单
- 最低支持面：读根 plugin.json、.claude-plugin、.codex-plugin、.cursor-plugin 四种清单；只取 skills 和 MCP。.mcp.json 与 mcp.json 各走各的展开规则；认 ${CLAUDE_PLUGIN_ROOT}/${PLUGIN_ROOT}/${CURSOR_PLUGIN_ROOT}；.mcp.json 认 ${VAR}、${VAR:-default}、type 缺省 stdio、http/streamable-http 同义。
- hooks/commands/agents/LSP：不执行，安装时明确列出“这些没启用”（规范允许忽略）。
- 项目里带来的 MCP 服务器首次启用要批准。插件路径含软链接解析后不许逃出根目录。
- 可选：从 Codex config.toml 导入一次 [mcp_servers]。
- 不选：自定义清单；第一版映射别家 hooks（事件语义不同，和我们 4 个钩子对不上的风险，推断）。
- 依据：[F93,F95,F78,F82,F83,F84,F98,F92,F86,F87,F89,F85,F97]

### A6. AGENTS.md 照 Codex 的做法
- 全局一份 + 项目根到 cwd 拼接，越近越靠后；读到子目录文件时再补载；合计上限默认 32 KiB，超出要明说不能静默丢；某层没有 AGENTS.md 时可回退读 CLAUDE.md。不做 @import。
- 依据：[F99,F102,F103,F104,F105,F106]

### A7. 本地控制接口：一套 JSON-RPC 语义，两种传输，按日志序号续传
- 选什么：CLI 走 Unix socket（换行 JSON，靠文件权限）；网页走 127.0.0.1 的 HTTP（POST 发命令，流式响应读事件，带 after=seq）。订阅从任意 seq 补齐再转实时。
- 多客户端：审批是日志里的待办，任一客户端先答先得，其余收到已解决；没人在线就保持挂起（持久），不像 Codex 的实验性命令检查点那样直接拒[F198]。
- 命令带幂等键；每客户端有界队列，慢客户端直接断开，让它按 seq 重连。
- 鉴权：启动生成 token 存 0600 文件，网页用 Authorization 头，不用 cookie，不放进 query。浏览器原生 EventSource 能否带自定义头我没打开规范核实，所以写成 fetch 读流。
- 不选：照抄 app-server 协议（跟着 OpenAI 变）；把 ACP 当控制面（管不了触发器、审批队列、工作流图，推断）；依赖 WebSocket（app-server 自己标实验性；我们单向推送够用）；公网中继。
- 我们比它们省事的地方：只追加日志天然给出续传游标，不必“尽力回放”（推断）。
- 依据：[F107,F108,F116,F119,F113,F109,F112,F7,F170,F62]

### A8. 第一个真实渠道 Telegram 长轮询
- 做法：单实例锁；先把 update 落日志再推进 offset；按 update_id 查已处理集合去重（不假设递增）；只认配对过的 user id；callback_data 放短的服务器端 id；先 answerCallbackQuery；超 4096 分段或发文件；发送队列按 1 条/秒并服从 retry_after；token 放密钥存储。
- 审批分级：默认手机可批；列一个很短的“只能在本机控制台批”的清单（例如花钱、对外发送凭据），可配置。拿不准，是取舍。
- 库：frankenstein（跟到 10.5）。也可只手写五六个方法。不选 teloxide：发版停在 2025-07。拿不准。
- 不选 webhook：要公网。
- 依据：[F126,F128,F129,F131,F132,F130,F133,F136,F137,F140,F139]

### A9. Webhook：出站按 Standard Webhooks，入站给一个可插的验签器
- 做法：原始字节验签 → 时间容差 → 按 id 去重并落日志 → 回 2xx → 再处理。验签器只做两个：standard（用官方 crate）和 github。
- 单机没有公网入口，1.5 默认用轮询拿 GitHub 事件，webhook 入站可以只做接口和测试。拿不准。
- 不选：自定义签名；现在做 Stripe（1.5 用不到）。
- 依据：[F142,F144,F145,F146,F148,F149,F151,F152,F153]

### A10. 控制台：rust-embed + 四道检查
- Host 白名单（127.0.0.1/localhost/[::1] 加端口，含 GET 和事件流）；有 Origin 就必须匹配；所有接口要 token；不发任何 CORS 放行头。GET 无副作用；不从 URL 参数决定连哪里；Markdown 净化、不渲染原始 HTML。
- tower-http CsrfLayer 可以叠加，但不能代替 Host 检查。用 rmcp 服务端时记得设 allowed_origins。
- 灵活性：这些都不弹框、不打扰人，只是服务端校验。
- 测试（每条要有负例）：伪造 Host、外站 Origin、无 Origin 的 GET、缺 token、text/plain 表单 POST。
- 依据：[F161,F162,F163,F164,F165,F168,F169,F36,F61,F171,F159]

### A11. 系统服务只负责“保活”，定时由常驻进程自己管
- 做法：下次触发时间写进日志，按墙钟比较；醒来后每个触发器最多补一次，记录跳过了几次；告诉模型“本次迟到”。不唤醒机器，不阻止睡眠（用户可自己开）。
- 安装：macOS LaunchAgent + KeepAlive；Linux systemd --user（linger 可选）；plist/unit 模板自己写。Windows 1.5 可以只支持前台运行，要做就用登录时启动的计划任务。
- 不选：用 launchd/systemd 定时器表达每个任务（三套语义不同）；Windows 服务（session 0）；service-manager（有两个未修问题）。拿不准：它的问题若修了可以换回。
- 醒来后把挂着的模型流按超时处理并重试（推断）。必须在服务环境下实测文件访问权限。
- 依据：[F172,F173,F174,F175,F176,F180,F187,F184,F185,F195,F196]

### A12. 可观测：日志是事实来源，OTel 只做可选导出
- 做法：从事件日志生成 span（invoke_workflow / invoke_agent / chat / execute_tool），锁 v0.1.0，默认不带内容；traceparent 传给 MCP。
- 不选：把 OTel 属性名当内部数据结构（还是 Development，会改）。
- 依据：[F190,F191,F192,F193,F197,F194]


## 没查到 / 没核实

- Claude Code 支持 Agent Plugins 规范：它的插件文档里没查到。
- Agent Skills 规范的版本号和发布日期：页面上没有。
- 官方直接写明 bot 聊天不能用 Secret Chat 的句子：没查到，只能从端到端加密只在 Secret Chat 推断。
- pi-acp 是否把 pi 的工具权限转成 session/request_permission：README 没写。
- 经 claude-agent-acp 使用个人 Claude 订阅是否合规：条款没有直接回答。
- Codex app-server 的按事件序号续传和 prompt 幂等键：打开的文档里没查到。
- 苹果现行文档里关于合盖睡眠与 launchd 定时任务的说明：没查到（只有 2016 归档页和 man 页）。
- Chrome Local Network Access 是否已覆盖 WebSocket：没打开原始页面，不下结论。
