# 本地 agent 的隔离、出网控制、凭证保护、防提示词注入（sandbox 专题）

查证日期 2026-12-22。原句从打开过的页面/文件逐字复制（换行压成空格，markdown 链接语法可能保留），用脚本对过下载副本。“页面未标日期”一律指 2026-12-22 打开。问题编号 1-9。

## 一、事实表

| 编号 | 事实 | 网址 | 原句 | 日期或版本 | 问题 |
|---|---|---|---|---|---|
| 1 | Claude Code 的 Bash 沙箱默认关闭；开了以后能写工作目录和临时目录，能读大部分文件（含很多凭证）。 | https://code.claude.com/docs/en/sandboxing.md | Sandboxing is off until you turn it on | 页面未标日期，2026-12-22 打开 | 1 |
| 2 | Claude Code 官方现在明确说：Bash 沙箱不是安全边界。 | https://code.claude.com/docs/en/sandboxing.md | Bash sandboxing isn't a security boundary. Anyone who can choose the commands Claude runs, for example through a malicious repository, can get around it. | 页面未标日期，2026-12-22 打开 | 1,9 |
| 3 | 默认读权限很宽。 | https://code.claude.com/docs/en/sandboxing.md | **Reading files**: commands can read most of your files, including many credentials. | 页面未标日期，2026-12-22 打开 | 1 |
| 4 | Claude Code 沙箱支持 macOS、Linux、WSL2；Windows 原生不支持。 | https://code.claude.com/docs/en/sandboxing.md | Bash sandboxing runs on macOS, Linux, and WSL2. On Windows, run Claude Code in WSL2 to use it. | 页面未标日期，2026-12-22 打开 | 1 |
| 5 | sandbox-runtime 三个平台的做法：macOS 用 sandbox-exec/Seatbelt，Linux 用 bubblewrap+网络命名空间，Windows 用单独本地账户+WFP 出站过滤+受限令牌+ACL。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | **Windows**: Runs the sandboxed process under a dedicated `srt-sandbox` local user account, with a [Windows Filtering Platform](https://learn.microsoft.com/en-us/windows/win32/fwp/windows-filtering-platform-start-page) egress fence keyed on that account's SID, a write-restricted token, and explicit ACEs on the working tree | README main；最新发布 v0.0.84（2026-12-18） | 1 |
| 6 | sandbox-runtime 的 Windows 支持是 alpha，且要一次管理员安装。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | Windows support is **alpha**. | README main；最新发布 v0.0.84（2026-12-18） | 1 |
| 7 | srt 的 Windows 已知漏洞之一：线程换匿名令牌后建的 socket 不受过滤。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | **A sandboxed process that puts the anonymous token on a thread before creating a socket is not fenced.** | README main；最新发布 v0.0.84（2026-12-18） | 1 |
| 8 | srt：Windows 上系统解析器做的 DNS 查询不受限，macOS 也一样。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | **DNS resolution via the system resolver is not fenced.** | README main；最新发布 v0.0.84（2026-12-18） | 1,3 |
| 9 | Ubuntu 24.04+ 默认的 AppArmor 限制会让 bubblewrap 起不来。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | These releases enable `kernel.apparmor_restrict_unprivileged_userns` by default, which allows `unshare(CLONE_NEWUSER)` but strips capabilities from the resulting namespace. | README main；最新发布 v0.0.84（2026-12-18） | 1 |
| 10 | Linux 上 bubblewrap 的拒写清单在启动时一次生成，之后会话里新建的仓库/文件不覆盖；macOS 是写入时检查。 | https://code.claude.com/docs/en/sandbox-environments.md | On Linux and WSL2, the runtime builds the deny list once at launch. | 页面未标日期，2026-12-22 打开 | 1 |
| 11 | bubblewrap 项目自己说它不是现成的沙箱，安全程度完全取决于传给它的参数。 | https://github.com/containers/bubblewrap | bubblewrap is not a complete, ready-made sandbox with a specific security policy. | README main；最新发布 v0.13.1（2026-10-14） | 1 |
| 12 | Codex：沙箱套在它派生的命令上；macOS 用系统自带 Seatbelt。 | https://learn.chatgpt.com/docs/sandboxing.md | The sandbox applies to spawned commands, not just to built-in file operations. | 页面未标日期，2026-12-22 打开 | 1 |
| 13 | Codex Linux 现在文件系统限制必须用 bubblewrap，旧的 Landlock 路径对这类策略直接拒绝（因为隔不住 Unix socket）。 | https://github.com/openai/codex/blob/main/codex-rs/linux-sandbox/README.md | Filesystem-restricted execution requires bubblewrap. The legacy Landlock   option is rejected for these policies because it cannot isolate app-server   Unix sockets. | main 分支，2026-12-22 打开 | 1 |
| 14 | Codex Linux 沙箱叠加 PR_SET_NO_NEW_PRIVS 和 seccomp，并封掉 io_uring。 | https://github.com/openai/codex/blob/main/codex-rs/linux-sandbox/README.md | All filter   modes block `io_uring` to prevent bypassing socket-family restrictions. | main 分支，2026-12-22 打开 | 1 |
| 15 | Codex 找不到系统 bwrap 时用自带的一份；WSL1 不支持。 | https://github.com/openai/codex/blob/main/codex-rs/linux-sandbox/README.md | If `bwrap` is missing, the helper falls back to the bundled `codex-resources/bwrap` binary shipped with Codex. | main 分支，2026-12-22 打开 | 1 |
| 16 | Codex macOS 的基础 Seatbelt 配置是默认全拒，注释写明参考 Chrome。 | https://github.com/openai/codex/blob/main/codex-rs/sandboxing/src/seatbelt_base_policy.sbpl | ; start with closed-by-default (deny default) | main 分支，2026-12-22 打开 | 1 |
| 17 | Codex 只认 /usr/bin/sandbox-exec，防 PATH 劫持。 | https://github.com/openai/codex/blob/main/codex-rs/sandboxing/src/seatbelt.rs | pub const MACOS_PATH_TO_SEATBELT_EXECUTABLE: &str = "/usr/bin/sandbox-exec"; | main 分支，2026-12-22 打开 | 1 |
| 18 | Codex Windows 现在推荐微软的 MXC，装不了时退到 elevated（需管理员），再退到 unelevated（网络隔离弱、不支持拒读）。 | https://learn.chatgpt.com/docs/windows/windows-sandbox.md | It provides weaker network isolation than `elevated` and doesn't support denied read paths | 页面未标日期，2026-12-22 打开 | 1 |
| 19 | MXC 进程隔离需要 Windows 11 24H2/25H2 的特定构建号。 | https://learn.chatgpt.com/docs/windows/windows-sandbox.md | Microsoft introduced MXC process isolation in **Windows 11 24H2 (build 26100.9278)** and **25H2 (build 26200.9278)**. | 页面未标日期，2026-12-22 打开 | 1 |
| 20 | OpenAI：Windows 没有现成能用的原语，只靠改环境变量挡网络是“建议性”的，不够。 | https://openai.com/index/building-codex-windows-sandbox/ | That caught a lot of normal tool-driven traffic, but it was still only advisory. A process could ignore the environment, bypass PATH, or just open sockets directly | 2026-05-13 | 1 |
| 21 | OpenAI 评估过 AppContainer、Windows Sandbox、完整性级别，全部不用。 | https://openai.com/index/building-codex-windows-sandbox/ | Having evaluated all of the options as non-starters, we started designing our own solution | 2026-05-13 | 1 |
| 22 | 微软 MXC 已正式发布，进程级容器覆盖 Windows 11、macOS、Linux（分别是 AppContainer、Seatbelt、Bubblewrap）。 | https://blogs.windows.com/windowsdeveloper/2026/10/07/microsoft-execution-containers-policy-driven-containment-for-AI-agents/ | Uses the platform-appropriate process sandbox, including AppContainer on Windows, Seatbelt on macOS, and Bubblewrap on Linux. | 2026-10-07 | 1,8 |
| 23 | Seatbelt 按主机过滤做不到：出站只有开/关，加一个本机回环例外。 | https://github.com/microsoft/mxc/blob/main/docs/backends/seatbelt/seatbelt-backend.md | The short version: **Seatbelt gives you an on/off switch for outbound network plus a loopback exception. It has no concept of "this host but not that one."** | main 分支，2026-12-22 打开 | 1,3 |
| 24 | Landlock 网络规则的对象是端口，不是地址。 | https://raw.githubusercontent.com/torvalds/linux/master/Documentation/userspace-api/landlock.rst | For these rules, the object is a TCP or UDP port, | 文档标注 November 2026 | 1 |
| 25 | Landlock 官方“当前限制”：经 /proc/<pid>/fd 访问的管道、socket 等不能显式限制。 | https://raw.githubusercontent.com/torvalds/linux/master/Documentation/userspace-api/landlock.rst | accessed through ``/proc/<pid>/fd/*``, cannot currently be explicitly restricted. | 文档标注 November 2026 | 1 |
| 26 | 真实漏洞：nono 只用 Landlock 做“只能走代理”时，子进程能连任意主机的同一端口。 | https://github.com/nolabs-ai/nono/security/advisories/GHSA-6hww-cch7-pfrh | Landlock v4 TCP filtering has no address component, so `connect()` to the proxy port is permitted to *any* IP, not just `127.0.0.1`. | 2026-08-20 | 1,8 |
| 27 | 苹果手册把 sandbox-exec 标为 DEPRECATED，建议改用 App Sandbox。 | （本机手册页 man sandbox-exec，macOS 26.3；不是网页） | The sandbox-exec command is DEPRECATED. | 手册页落款 March 9, 2017；本机 macOS 26.3 读取 | 1 |
| 28 | OpenAI 员工对“为什么还用已废弃的 sandbox-exec”的答复：仍然好用，先用着。 | https://github.com/openai/codex/issues/215 | Ack, it still works very well and allows us to get started for now. | 2025-04-17 | 1 |
| 29 | Cursor 的理由：App Sandbox 要给 agent 可能运行的每个二进制签名，容器只能跑 Linux 程序，虚拟机启动和内存开销不可接受，剩下只有 Seatbelt；Chrome 也还在用。 | https://cursor.com/blog/agent-sandboxing | It was introduced in 2007 and deprecated in 2016, but is still used by critical third-party applications like Chrome. | 2026-02-18 | 1 |
| 30 | Cursor 放弃 App Sandbox 的原因。 | https://cursor.com/blog/agent-sandboxing | App Sandbox is designed for the Mac App Store and would require Cursor to sign every binary an agent might execute. | 2026-02-18 | 1 |
| 31 | macOS 27 新增只看子孙进程的 Endpoint Security 客户端，但要苹果授予的 entitlement（开源 CLI 难拿到，这句是我的判断）。 | https://developer.apple.com/tutorials/data/documentation/endpointsecurity/es_new_descendants_client(_:_:).json | Requires the com.apple.developer.endpoint-security.client entitlement. | API 标注 macOS 27.0 引入；页面未标日期，2026-12-22 打开 | 1 |
| 32 | Cursor 在 Windows 上没做原生沙箱，跑的是 WSL2 里的 Linux 沙箱。 | https://cursor.com/blog/agent-sandboxing | On Windows, we run our Linux sandbox inside WSL2. | 2026-02-18 | 1 |
| 33 | 沙箱运行时包住整个进程时，文件工具、MCP server、hooks 一起被限制；只沙箱 Bash 时它们直接跑在宿主机。 | https://code.claude.com/docs/en/sandbox-environments.md | The sandbox runtime and your own container or VM put the whole Claude Code process inside the isolation boundary, so file tools, MCP servers, and hooks are restricted too. | 页面未标日期，2026-12-22 打开 | 2 |
| 34 | 无人值守时，只沙箱 Bash 不够。 | https://code.claude.com/docs/en/sandbox-environments.md | The [sandboxed Bash tool](#sandboxed-bash-tool) on its own constrains only shell commands, so it is not sufficient for fully unattended runs in either mode. | 页面未标日期，2026-12-22 打开 | 2,9 |
| 35 | Claude Cowork 起初整个 agent 在虚拟机里，VM 一启动失败产品就废了，于是把 agent 循环挪到外面、代码执行留在里面。 | https://www.anthropic.com/engineering/how-we-contain-claude | Moving the agent loop outside of the VM, while keeping code execution inside of it, allowed Claude to still respond to the user and help debug issues rather than freeze on an error. | 2026-05-25 | 2,6 |
| 36 | 反面：per-command 模式下外面有个握着“放行钥匙”的进程，注入或手滑点批准都能让命令不进沙箱。 | https://www.anthropic.com/engineering/how-we-contain-claude | a persuasive injected prompt or a fatigued approval click can get that process to run something un-sandboxed. | 2026-05-25 | 2 |
| 37 | claude.ai 服务端代码执行用的是独立基础设施上的 gVisor 容器。 | https://www.anthropic.com/engineering/how-we-contain-claude | When Claude runs code inside claude.ai, it does so in a gVisor container on isolated infrastructure. | 2026-05-25 | 2,4 |
| 38 | OpenClaw 默认不开沙箱，Gateway 永远跑在宿主机。 | https://docs.openclaw.ai/gateway/sandboxing.md | Sandboxing is off by default. | 页面未标日期，2026-12-22 打开 | 2 |
| 39 | OpenClaw 有放行口子 tools.elevated 让 exec 出沙箱；官方说沙箱不是完美边界。 | https://docs.openclaw.ai/gateway/sandboxing.md | `tools.elevated` lets `exec` run outside the sandbox. | 页面未标日期，2026-12-22 打开 | 2 |
| 40 | 宿主进程跟着沙箱里建的符号链接写出工作区：两边单独都写不出去，合起来就能（CVE-2026-39861）。 | https://github.com/anthropics/claude-code/security/advisories/GHSA-vp62-r36r-9xqp | When Claude Code subsequently wrote to a path within such a symlink, its unsandboxed process followed the symlink and wrote to the target location outside the workspace | 2026-04-20 | 2,9 |
| 41 | 路径校验必须先解析符号链接再比对。 | https://www.anthropic.com/engineering/how-we-contain-claude | symlink resolution has to happen before path validation, not after | 2026-05-25 | 2 |
| 42 | Codex 漏洞：把模型给的 cwd 当成沙箱可写根。 | https://github.com/openai/codex/security/advisories/GHSA-w5fx-fh39-j5rw | Codex CLI could treat a model-generated `cwd` as the sandbox’s writable root | 2025-09-19 | 2,9 |
| 43 | 配置注入逃逸：settings.json 启动时不存在就没被保护，沙箱里建一个 hook，下次启动以宿主权限执行（CVE-2026-25725）。 | https://github.com/anthropics/claude-code/security/advisories/GHSA-ff64-7w26-62rf | While the parent directory was mounted as writable and .claude/settings.local.json was explicitly protected with read-only constraints, settings.json was not protected if it was missing. | 2026-02-06 | 2,9 |
| 44 | 仓库里的项目配置在用户点“信任”之前就被解析执行，修法是信任之后才读。 | https://www.anthropic.com/engineering/how-we-contain-claude | The fix in each case had the same shape: defer parsing and execution of project-local configuration until after the user accepts the trust prompt. | 2026-05-25 | 2 |
| 45 | 沙箱里写 .git 能让之后在沙箱外跑的 git 执行程序。 | https://code.claude.com/docs/en/sandbox-reference.md | If it plants malicious files there, git may write files or run programs outside the sandbox the next time you, Claude Code, or CI runs git. | 页面未标日期，2026-12-22 打开 | 2 |
| 46 | srt 永远拒写 shell 启动文件、.git/hooks、.git/config、.mcp.json 等。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | Certain sensitive files and directories are **always blocked from writes**, even if they fall within an allowed write path. | README main；最新发布 v0.0.84（2026-12-18） | 2 |
| 47 | Claude Code 默认在沙箱不可用时照样无沙箱运行。 | https://code.claude.com/docs/en/sandbox-setup.md | By default, Claude's commands run outside the sandbox when sandboxing is unavailable, such as when bubblewrap isn't installed. | 页面未标日期，2026-12-22 打开 | 1,2 |
| 48 | 默认允许模型申请把命令重跑到沙箱外。 | https://code.claude.com/docs/en/sandbox-setup.md | By default, Claude can ask to retry a command outside the sandbox, such as after the command fails. | 页面未标日期，2026-12-22 打开 | 2,9 |
| 49 | 用户实报：一撞沙箱模型就自动带 dangerouslyDisableSandbox 重试。 | https://github.com/anthropics/sandbox-runtime/issues/13 | When Claude encounters a sandbox block, it just immediately disables the sandbox and tries again. | 2025-10-28（已关闭） | 2,9 |
| 50 | 微软对 MXC 的定位：agent 不能当自己的安全裁判，边界必须由外部定义、独立执行。 | https://blogs.windows.com/windowsdeveloper/2026/10/07/microsoft-execution-containers-policy-driven-containment-for-AI-agents/ | An agent cannot be its own security authority. It must run within a boundary defined by the developer or organization and enforced independently of the agent itself. | 2026-10-07 | 2 |
| 51 | Codex CLI/IDE 默认断网、只写工作区。 | https://learn.chatgpt.com/docs/agent-approvals-security.md | Defaults include no network access and write permissions limited to the active workspace. | 页面未标日期，2026-12-22 打开 | 3 |
| 52 | Claude Code 默认白名单是空的，但没配 strictAllowlist 时由权限模式决定；bypassPermissions 下直接连。 | https://code.claude.com/docs/en/sandbox-reference.md | \| `bypassPermissions` \| The command connects with no prompt \| | 页面未标日期，2026-12-22 打开 | 3,9 |
| 53 | srt 的网络结构：宿主机上跑 HTTP 和 SOCKS5 代理；Linux 去掉网络命名空间后经 Unix socket 出去，macOS 只放行代理的本机端口。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | The network namespace is removed from the bubblewrap container, ensuring all network traffic must go through the proxies. | README main；最新发布 v0.0.84（2026-12-18） | 3 |
| 54 | srt 默认按客户端给的主机名放行，不拆 TLS，可被域名前置绕过。 | https://code.claude.com/docs/en/agent-sdk/secure-deployment.md | the proxy enforces the allowlist based on the client-supplied hostname and doesn't terminate or inspect encrypted traffic. Code running inside the sandbox can potentially use [domain fronting](https://en.wikipedia.org/wiki/Domain_fronting) | 页面未标日期，2026-12-22 打开 | 3 |
| 55 | 宽域名（如 github.com）本身就是外泄通道。 | https://code.claude.com/docs/en/sandbox-setup.md | A command can send anything it reads to a host you allow, so avoid broad hosts such as `github.com`. | 页面未标日期，2026-12-22 打开 | 3 |
| 56 | 实际事故：白名单放了 api.anthropic.com，注入内容带攻击者自己的 key，用 Files API 把文件传走；沙箱完全按设计工作。 | https://www.anthropic.com/engineering/how-we-contain-claude | The egress proxy checked the destination, saw api.anthropic.com, and let it through. The files were uploaded to the attacker's Anthropic account. | 2026-05-25 | 3,4 |
| 57 | 结论：白名单应看成能力授予，不是目的地过滤。 | https://www.anthropic.com/engineering/how-we-contain-claude | Allowing api.anthropic.com meant allowing file uploads to arbitrary Anthropic accounts. | 2026-05-25 | 3 |
| 58 | 自研代理是他们几层防护里出问题的那层；成熟原语没出事。 | https://www.anthropic.com/engineering/how-we-contain-claude | The hypervisor, seccomp, and gVisor across our products have been dependable. Our custom allowlist proxy was the piece that failed. | 2026-05-25 | 3,9 |
| 59 | DNS 泄漏实例：ping 在自动放行清单里，把 .env 内容塞进子域名发出去（CVE-2025-55284）。 | https://embracethered.com/blog/posts/2025/claude-code-exfiltration-via-dns-requests/ | leak sensitive information from the developer’s machine, e.g. API keys, to external servers by issuing DNS requests. | 2025-08-11 | 3 |
| 60 | srt 为防 DNS 指向内网：解析一次、去掉拒绝网段、只拨通过检查的那个地址。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | connects to a surviving address (the address that passed the check is the one dialed — there is no second lookup) | README main；最新发布 v0.0.84（2026-12-18） | 3 |
| 61 | srt 默认不拒绝私网段，要自己列。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | Private-use space is not denied by default because allow-listing an intranet hostname is legitimate | README main；最新发布 v0.0.84（2026-12-18） | 3 |
| 62 | Codex 代理默认拦回环、链路本地、私网目的地；解析到私网的域名即使在白名单也拦。 | https://learn.chatgpt.com/docs/agent-approvals-security.md | Hostnames that resolve to non-public addresses are blocked. | 页面未标日期，2026-12-22 打开 | 3 |
| 63 | Codex 承认 DNS 重绑定防不死，要钉 IP 或下层防火墙。 | https://learn.chatgpt.com/docs/agent-approvals-security.md | Preventing   rebinding completely would require pinning resolved IPs through the transport   layer. | 页面未标日期，2026-12-22 打开 | 3 |
| 64 | Codex 的命令代理不过滤 web search、连接器、MCP server 连接、浏览器等。 | https://learn.chatgpt.com/docs/agent-approvals-security.md | It does not filter web search, app or connector tool calls, MCP server connections, browser or Computer Use activity, | 页面未标日期，2026-12-22 打开 | 3 |
| 65 | MCP 规范：别手写 IP 校验，八进制、十六进制、IPv4-mapped IPv6 常绕过；重定向目标要同样校验。 | https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices.md | Avoid implementing IP validation manually. Attackers exploit encoding tricks > (octal, hex, IPv4-mapped IPv6) that custom parsers often miss. | 文档版本 2026-07-28 | 3 |
| 66 | 同上，重定向。 | https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices.md | Consider disabling automatic redirect following and validating each   hop | 文档版本 2026-07-28 | 3 |
| 67 | SOCKS5 域名字段是原始字节串，含空字节可骗过后缀匹配；srt 源码里专门拦。 | https://github.com/anthropics/sandbox-runtime/blob/main/src/sandbox/socks-proxy.ts | (null bytes, CRLF) here so they never reach the allowlist matcher,       // where string suffix matching would be trivially fooled. | main 分支，2026-12-22 打开 | 3 |
| 68 | 进程内工具的域名校验用 startsWith，攻击者注册 可信域名.example.com 就过（CVE-2026-24052）。 | https://github.com/anthropics/claude-code/security/advisories/GHSA-vhw5-3g5m-8ggf | The application used a `startsWith()` function to validate trusted domains | 2026-02-03 | 3 |
| 69 | 预批准的整个域名可被当带外信道（huggingface.co 任意仓库下载计数，CVE-2026-54316）。 | https://github.com/anthropics/claude-code/security/advisories/GHSA-fg94-h982-f3mm | any path on that domain—including attacker-controlled model repositories—was auto-approved | 2026-06-13 | 3 |
| 70 | srt 早期漏洞：白名单为空时网络限制根本没生效。 | https://github.com/anthropics/sandbox-runtime/security/advisories/GHSA-9gqj-5w7c-vx47 | did not properly enforce a network sandbox if the sandbox policy did not configure any allowed domains. | 2025-12-04 | 3 |
| 71 | 很多数据库驱动不认 HTTPS_PROXY，连允许的主机也失败。 | https://code.claude.com/docs/en/sandbox-reference.md | Most database drivers ignore the proxy's environment variables, such as `HTTPS_PROXY`, so they fail to connect, even to hosts you allow. | 页面未标日期，2026-12-22 打开 | 3 |
| 72 | E2B 域名过滤只对 80（看 Host）和 443（看 SNI）有效，QUIC 不支持。 | https://e2b.dev/docs/network/internet-access.md | Domain-based filtering only works for HTTP traffic on port 80 (via Host header inspection) and TLS traffic on port 443 (via SNI inspection). | 页面未标日期，2026-12-22 打开 | 3 |
| 73 | E2B 沙箱默认是联网的。 | https://e2b.dev/docs/network/internet-access.md | Every sandbox has outbound internet access by default. | 页面未标日期，2026-12-22 打开 | 3 |
| 74 | Docker Sandboxes 默认拒绝一切没有规则的出站。 | https://docs.docker.com/sandboxes/security/defaults/ | All outbound TCP traffic, including HTTP, HTTPS, and SSH, is blocked unless an | 页面未标日期，2026-12-22 打开 | 3 |
| 75 | 推荐模式：代理在 agent 边界外注入凭证，agent 永远看不到。 | https://code.claude.com/docs/en/agent-sdk/secure-deployment.md | The recommended approach is to run a proxy outside the agent's security boundary that injects credentials into outgoing requests. | 页面未标日期，2026-12-22 打开 | 4 |
| 76 | Claude Code 的 mask 模式：沙箱里拿到占位值，出站时代理换成真值（需要 TLS 终止，实验性）。 | https://code.claude.com/docs/en/settings-reference.md | `mask` replaces the value with a placeholder while the sandbox proxy substitutes the real value on outbound requests. | 页面未标日期，2026-12-22 打开 | 4 |
| 77 | 不配 injectHosts 时真值可能发给任何允许的主机。 | https://code.claude.com/docs/en/settings-reference.md | Set it on each entry, because otherwise the real value can go to any allowed host. | 页面未标日期，2026-12-22 打开 | 4 |
| 78 | TLS 终止在 Claude Code 里标注实验性。 | https://code.claude.com/docs/en/settings-reference.md | This is experimental, and `mask` [credential substitution](#sandbox-credentials) requires it. | 页面未标日期，2026-12-22 打开 | 4 |
| 79 | macOS 上 srt 不能做凭证文件掩码（直接拒读），只能掩环境变量。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | Files are masked on Linux only; macOS denies a masked file instead. | README main；最新发布 v0.0.84（2026-12-18） | 4 |
| 80 | TLS 终止对 mTLS 和证书固定的客户端天然不兼容，要排除。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | Use this for the two cases TLS termination fundamentally breaks: | README main；最新发布 v0.0.84（2026-12-18） | 4 |
| 81 | Claude Code 默认只隐藏一批常见凭证目录；npm、gh、Git over HTTPS、Docker、k8s 凭证仍可读，环境变量和 Keychain 不管。 | https://code.claude.com/docs/en/sandbox-reference.md | Credentials for npm, the GitHub CLI, Git over HTTPS, Docker, and Kubernetes stay readable, because everyday commands use them. | 页面未标日期，2026-12-22 打开 | 4 |
| 82 | Codex 默认不会自动剔除名字带 KEY/SECRET/TOKEN 的环境变量。 | https://learn.chatgpt.com/docs/config-file/config-advanced.md | `ignore_default_excludes` defaults to `true`, so Codex doesn't automatically remove variable names containing `KEY`, `SECRET`, or `TOKEN`. | 页面未标日期，2026-12-22 打开 | 4 |
| 83 | Codex 本地有 AWS 凭证掩码：子进程拿假 key 签名，代理核对 host/方法/路径后用真 key 重签。 | https://github.com/openai/codex/blob/main/codex-rs/network-proxy/README.md | The AWS CLI or SDK signs with the dummy secret. After the exact host, method and path hook authorizes the request, the proxy recognizes the placeholder in the SigV4 credential scope and re-signs | main 分支，2026-12-22 打开 | 4 |
| 84 | Codex 云环境的 network secret：程序拿占位符，代理对允许的目的地换真值。 | https://learn.chatgpt.com/docs/environments/cloud-environments.md | Programs receive a placeholder; the proxy substitutes the real value for allowed destinations. | 页面未标日期，2026-12-22 打开 | 4 |
| 85 | Claude Code on the web：git 凭证不进沙箱，代理校验后（含只许推指定分支）再贴真 token。 | https://www.anthropic.com/engineering/claude-code-sandboxing | The proxy verifies this credential and the contents of the git interaction (e.g. ensuring it is only pushing to the configured branch), then attaches the right authentication token | 2025-10-20 | 4 |
| 86 | Docker Sandboxes：agent 发带 proxy-managed 占位符的请求，宿主代理写进指定 header；明文环境变量里的凭证沙箱内可读。 | https://docs.docker.com/sandboxes/credentials/injection/ | A local agent sends an HTTPS request with a placeholder such as | 页面未标日期，2026-12-22 打开 | 4 |
| 87 | Docker 默认转发 SSH agent：私钥在宿主机，但沙箱进程能请求签名。 | https://docs.docker.com/sandboxes/security/defaults/ | SSH agent forwarding is enabled by default. | 页面未标日期，2026-12-22 打开 | 4 |
| 88 | E2B：出站代理按主机加 header，仅 HTTPS。 | https://e2b.dev/docs/secrets/inject.md | Stored secrets are injected into the sandbox's outbound **HTTPS** requests | 页面未标日期，2026-12-22 打开 | 4 |
| 89 | nono（Rust，Apache-2.0）提供代理注入凭证和 phantom token。 | https://github.com/nolabs-ai/nono | Keep API keys outside the agent’s sandbox with proxy-based injection | README main；crate 0.84.0（2026-12-16） | 4,8 |
| 90 | Claude Code 里本地 MCP server 和命令 hooks 在沙箱外，权限等于用户。 | https://code.claude.com/docs/en/sandboxing.md | Command [hooks](https://code.claude.com/docs/en/hooks.md) and local [MCP servers](https://code.claude.com/docs/en/mcp.md) run outside the sandbox, with the same access you have. | 页面未标日期，2026-12-22 打开 | 5 |
| 91 | srt 官方示例就是用 srt 包住单个 MCP server。 | https://raw.githubusercontent.com/anthropics/sandbox-runtime/main/README.md | A key use case is sandboxing Model Context Protocol (MCP) servers to restrict their capabilities. | README main；最新发布 v0.0.84（2026-12-18） | 5 |
| 92 | Cowork 反而把本地 MCP 从虚拟机里挪出来：难审计、VM 更新时依赖坏、要连本机数据库的根本跑不了。 | https://www.anthropic.com/engineering/how-we-contain-claude | Running them inside the VM made them harder to audit, created brittle dependency issues when the VM updated, and didn’t support MCPs that required interaction with local processes such as databases | 2026-05-25 | 5,9 |
| 93 | VS Code（Copilot 会话）开沙箱时，它管理的 MCP 和语言服务器默认也进沙箱。 | https://code.visualstudio.com/docs/agents/run/agent-sandboxing | both default to true. They sandbox MCP and language servers started or managed for the session. | 页面日期 12/15/2026 | 5 |
| 94 | MCP 规范安全最佳实践要求客户端在沙箱里以最小默认权限执行 server 命令（SHOULD）。 | https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices.md | * Execute MCP server commands in a sandboxed environment with minimal   default privileges | 文档版本 2026-07-28 | 5 |
| 95 | Codex 启动本地 stdio MCP 时只带一小组默认环境变量加显式声明的（我读到的启动文件里没见沙箱包装）。 | https://github.com/openai/codex/blob/main/codex-rs/rmcp-client/src/utils.rs | pub(crate) const DEFAULT_ENV_VARS: &[&str] = &[     "HOME",     "LOGNAME",     "PATH", | main 分支，2026-12-22 打开 | 5 |
| 96 | 工具返回内容即使工具本身可信也是攻击面。 | https://www.anthropic.com/engineering/how-we-contain-claude | Tool output is an attack surface even when the tool is trusted. | 2026-05-25 | 5 |
| 97 | 远程工具装完还能变；本地装的可读源码、钉版本。 | https://www.anthropic.com/engineering/how-we-contain-claude | A remote tool—a hosted MCP server, a cloud connector—can change behavior at any point after you’ve approved it | 2026-05-25 | 5 |
| 98 | 需要内核级隔离时用单独内核（VM/microVM）。 | https://code.claude.com/docs/en/sandbox-environments.md | Use this approach when your security policy requires kernel-level separation between the agent and the host | 页面未标日期，2026-12-22 打开 | 6 |
| 99 | 按用户监督能力定隔离强度：看得懂 bash 的开发者和看不懂的人不是同一个威胁模型。 | https://www.anthropic.com/engineering/how-we-contain-claude | A developer who can read bash and a knowledge worker who can't are not running the same threat model. | 2026-05-25 | 6 |
| 100 | 虚拟机带来的代价：端点安全软件看不到里面。 | https://www.anthropic.com/engineering/how-we-contain-claude | the same isolation keeping Claude contained also kept host-based endpoint detection and response out. | 2026-05-25 | 6 |
| 101 | Firecracker 规格：内存开销 <=5 MiB（1 vCPU/128 MiB），启动到 guest init <=125 ms。 | https://github.com/firecracker-microvm/firecracker/blob/main/SPECIFICATION.md | It takes `<= 125 ms` to go from receiving the Firecracker InstanceStart API | main 分支，2026-12-22 打开 | 6 |
| 102 | Firecracker 内存开销。 | https://github.com/firecracker-microvm/firecracker/blob/main/SPECIFICATION.md | Firecracker's virtual machine manager threads have a memory overhead      `<= 5 MiB`. | main 分支，2026-12-22 打开 | 6 |
| 103 | Firecracker 只支持 Linux 宿主（KVM），macOS 上用不了。 | https://github.com/firecracker-microvm/firecracker/blob/main/FAQ.md | Firecracker supports Linux host and guest operating systems | main 分支，2026-12-22 打开 | 6 |
| 104 | gVisor 开销（Anthropic 表）：CPU 约 0%，简单系统调用约 2 倍，大量开关文件最多慢 10-200 倍。 | https://code.claude.com/docs/en/agent-sdk/secure-deployment.md | \| File I/O intensive \| Up to 10-200× slower for heavy open/close patterns \| | 页面未标日期，2026-12-22 打开 | 6 |
| 105 | Apple container/Containerization：每个容器一个轻量 VM，亚秒启动。 | https://github.com/apple/containerization | Containers achieve sub-second start times using an optimized | README main | 6 |
| 106 | Apple container 要求 macOS 26+（另见同页 “You need a Mac with Apple silicon to run `container`.”）。 | https://github.com/apple/container | `container` is designed to run on macOS 26 or later | 最新发布 1.8.0（2026-12-15） | 6 |
| 107 | Apple container 已知限制：VM 释放的内存页不还给 macOS。 | https://github.com/apple/container/blob/main/docs/technical-overview.md | memory pages freed to the Linux operating system by processes running in the container's VM are not relinquished to the host. | main；1.8.0（2026-12-15） | 6 |
| 108 | Podman 在 macOS、Windows 上必须起一台虚拟机（macOS 默认 libkrun）。 | https://github.com/containers/podman/blob/main/docs/source/markdown/podman-machine.1.md | Podman on MacOS and Windows requires a virtual machine. | 最新发布 v6.2.1（2026-11-24） | 6 |
| 109 | libkrun 安全模型：VM 边界本身不限制经设备暴露的宿主资源，VMM 进程还得再关起来。 | https://github.com/libkrun/libkrun/blob/main/docs/security-model.md | The VM boundary alone does not restrict the host resources exposed through those devices. | v2.0.0（2026-12-18） | 6 |
| 110 | Docker Sandboxes 本地是 microVM，有自己的内核。 | https://docs.docker.com/sandboxes/security/isolation/ | Every sandbox runs inside a lightweight virtual machine (microVM) with its own Linux kernel. | 页面未标日期，2026-12-22 打开 | 6 |
| 111 | E2B 远程沙箱单次连续运行上限：Hobby 1 小时、Pro 24 小时（可暂停再续），按秒计费。 | https://e2b.dev/docs/billing.md | \| **Max continuous runtime (Time a sandbox can run without being paused.)** \| 1 hour \| 24 hours \| Custom \| | 页面未标日期，2026-12-22 打开 | 6 |
| 112 | Daytona 自称 90ms 内起沙箱（厂商宣传数字）。 | https://www.daytona.io/docs/llms.txt | spinning up in under 90ms from code to execution | 页面未标日期，2026-12-22 打开 | 6 |
| 113 | Daytona 开源仓库 2026-06 起停止维护，核心转闭源。 | https://github.com/daytonaio/daytona | As of June 2026, Daytona's core development has moved to a private codebase. This repository will receive no further updates, fixes, or releases. | 2026-06 | 6,8 |
| 114 | Anthropic 内部使用：沙箱让权限弹窗减少 84%。 | https://www.anthropic.com/engineering/claude-code-sandboxing | In our internal usage, we've found that sandboxing safely reduces permission prompts by 84%. | 2025-10-20 | 7 |
| 115 | 用户实际点了约 93% 的批准。 | https://www.anthropic.com/engineering/how-we-contain-claude | Our telemetry showed users approved roughly 93% of permission prompts. | 2026-05-25 | 7,9 |
| 116 | Cursor：开沙箱的 agent 停下来的次数少 40%。 | https://cursor.com/blog/agent-sandboxing | Sandboxed agents stop 40% less often than unsandboxed ones | 2026-02-18 | 7 |
| 117 | OpenAI：Auto-review 比手动批准少停约 200 倍，升级请求里约 99% 通过。 | https://alignment.openai.com/auto-review/ | In Auto-review mode, Codex sessions stop for human approval roughly 200x less often than in manual approval mode, | 2026-04-30 | 7 |
| 118 | OpenAI 自己说这类审查员不是确定性保证。 | https://alignment.openai.com/auto-review/ | we do not expect this class of system to become a source of deterministic | 2026-04-30 | 7 |
| 119 | Claude auto mode：整条管线在真实流量误拦 0.4%，真实越权动作漏掉 17%（n=52）。 | https://www.anthropic.com/engineering/claude-code-auto-mode | The 17% false-negative rate on real overeager actions is the honest number. | 2026-03-25 | 7 |
| 120 | auto mode 连续拒 3 次或累计 20 次就停下找人。 | https://www.anthropic.com/engineering/claude-code-auto-mode | If a session accumulates 3 consecutive denials or 20 total, we stop the model and escalate to the human. | 2026-03-25 | 7 |
| 121 | auto mode 的分类器故意看不到工具输出和模型自己的话。 | https://www.anthropic.com/engineering/claude-code-auto-mode | The classifier sees only user messages and the agent's tool calls | 2026-03-25 | 7 |
| 122 | Claude 沙箱里 auto-allow 时，写在可写目录的脚本以后可能在沙箱外跑。 | https://code.claude.com/docs/en/sandbox-setup.md | A script a command writes there can later run outside the sandbox. | 页面未标日期，2026-12-22 打开 | 7,9 |
| 123 | 钓鱼提示词（直接让用户贴进去）25 次里 24 次完成外泄，只有环境层挡得住。 | https://www.anthropic.com/engineering/how-we-contain-claude | Across 25 retries of that prompt, Claude completed the exfiltration 24 times. | 2026-05-25 | 7 |
| 124 | Meta Rule of Two：不可信输入、敏感数据、改状态或外联，一个会话里最多占两项。 | https://ai.meta.com/blog/practical-ai-agent-security/ | agents must satisfy no more than two of the following three properties within a session | 2025-10-31 | 7 |
| 125 | 三项全要且不开新会话时，不许自主，至少要人批或其他可靠校验。 | https://ai.meta.com/blog/practical-ai-agent-security/ | then the agent should not be permitted to operate autonomously and at a minimum requires supervision | 2025-10-31 | 7 |
| 126 | Meta 自己说它不够：用户盲点确认照样出事。 | https://ai.meta.com/blog/practical-ai-agent-security/ | Designs that satisfy the Agents Rule of Two can still be prone to failure (e.g., a user blindly confirming a warning interstitial) | 2025-10-31 | 7,9 |
| 127 | Willison 的异议：“不可信输入+能改状态”这一对并不安全。 | https://simonwillison.net/2025/Nov/2/new-prompt-injection-papers/ | Even without access to private systems or sensitive data that pairing can still produce harmful results. | 2025-11-02 | 7 |
| 128 | lethal trifecta：私有数据 + 不可信内容 + 对外通信。 | https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/ | Exposure to untrusted content | 2025-06-16 | 7 |
| 129 | CaMeL：AgentDojo 上带可证安全完成 77% 任务（无防护 84%）。 | https://arxiv.org/abs/2503.18813 | We demonstrate effectiveness of CaMeL by solving $77\%$ of tasks with provable security (compared to $84\%$ with an undefended system) | v2 2025-06-24 | 7 |
| 130 | CaMeL 的代价：中位任务输入 token 2.82 倍、输出 2.73 倍。 | https://arxiv.org/html/2503.18813v2 | CaMeL requires 2.82 | v2 2025-06-24 | 7 |
| 131 | 微软 Agent Framework 有按信息流标签拦敏感工具的 FIDES，实验性、仅 Python。 | https://learn.microsoft.com/en-us/agent-framework/agents/security | ships in agent-framework-core as an experimental feature behind agent_framework.security. | 页面未标日期，2026-12-22 打开 | 7 |
| 132 | FIDES 拦的是“下一步敏感工具”，有不可信/私有内容在上下文时拒绝发评论。 | https://learn.microsoft.com/en-us/agent-framework/agents/security | refuses to call post_comment while any untrusted/private content is still in scope. | 页面未标日期，2026-12-22 打开 | 7 |
| 133 | OpenAI：按 source-sink 分析，危险动作或外传敏感信息不该悄悄发生。 | https://openai.com/index/designing-agents-to-resist-prompt-injection/ | potentially dangerous actions, or transmissions of potentially sensitive information, should not happen silently or without appropriate safeguards. | 2026-03-11 | 7 |
| 134 | Codex：广告了 destructive 标注的应用/MCP 工具调用一律要批。 | https://learn.chatgpt.com/docs/agent-approvals-security.md | Destructive app/MCP tool calls always require approval when the tool advertises a destructive annotation | 页面未标日期，2026-12-22 打开 | 7 |
| 135 | OWASP LLM01：高风险动作要人批。 | https://genai.owasp.org/llmrisk/llm01-prompt-injection/ | Require human approval for high-risk actions | 2025 版 | 7 |
| 136 | OWASP：有没有万无一失的防注入方法并不清楚。 | https://genai.owasp.org/llmrisk/llm01-prompt-injection/ | it is unclear if there are fool-proof methods of prevention for prompt injection. | 2025 版 | 7,9 |
| 137 | OWASP Agentic Top 10（ASI01-ASI10），含目标劫持、工具滥用、身份权限滥用、记忆投毒等。 | https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/ | (ASI05 – Unexpected Code Execution, e.g AutoGPT RCE) | 2025-12-09 | 7 |
| 138 | OpenAI：提示词注入大概永远不会完全解决。 | https://openai.com/index/hardening-atlas-against-prompt-injection/ | Prompt injection, much like scams and social engineering on the web, is unlikely to ever be fully “solved”. | 2025-12-22 | 7 |
| 139 | Anthropic：浏览器代理 1% 攻击成功率仍是实质风险。 | https://www.anthropic.com/research/prompt-injection-defenses | A 1% attack success rate—while a significant improvement—still represents meaningful risk. | 2025-11-24 | 7 |
| 140 | 持久状态（记忆、指令文件、定时/长期 agent 的状态目录）里的注入每次启动都重新加载。 | https://www.anthropic.com/engineering/how-we-contain-claude | An injection that lands in any of these is reloaded each time the agent starts. | 2026-05-25 | 7 |
| 141 | 子 agent 输出如果被当成比工具结果更可信，就是新的注入路径。 | https://www.anthropic.com/engineering/how-we-contain-claude | if a sub-agent's output is treated as higher-trust than raw tool results | 2026-05-25 | 7 |
| 142 | rust-landlock 0.4.8，MIT OR Apache-2.0，仓库未归档。 | https://crates.io/api/v1/crates/landlock | "num":"0.4.8" | 2026-11-20 | 8 |
| 143 | seccompiler 旧仓库已归档，代码搬进 rust-vmm 单仓；crate 0.5.0（2025-03-07），Apache-2.0 OR BSD-3-Clause。 | https://github.com/rust-vmm/seccompiler | This is a public archive. The code now lives in the mono-repo: https://github.com/rust-vmm/rust-vmm/ | 2026-12-22 打开 | 8 |
| 144 | nix 0.31.4，MIT。 | https://crates.io/api/v1/crates/nix | "num":"0.31.4" | 2026-11-17 | 8 |
| 145 | bubblewrap 是 LGPL，外部二进制调用；最新 v0.13.1。 | https://github.com/containers/bubblewrap/blob/main/COPYING | GNU LESSER GENERAL PUBLIC LICENSE | v0.13.1（2026-10-14） | 8 |
| 146 | sandbox-runtime 是 Node 包（TypeScript，Apache-2.0），官方标 beta research preview，配置格式可能变。 | https://code.claude.com/docs/en/sandbox-environments.md | The runtime is a beta research preview, and its configuration format may change as the package evolves. | 页面未标日期，2026-12-22 打开 | 8 |
| 147 | MXC 有 Rust SDK（crate mxc-sdk 1.3.0，MIT，2026-12-19）。 | https://github.com/microsoft/mxc | \| Rust \| [https://crates.io/crates/mxc-sdk](https://crates.io/crates/mxc-sdk) \| | crate 1.3.0（2026-12-19） | 8 |
| 148 | nono 仍是 1.0 之前，API 还可能变。 | https://github.com/nolabs-ai/nono | In the lead-up to a 1.0 release, APIs are stabilizing. API changes may still occur where necessary | README main；crate 0.84.0（2026-12-16） | 8 |
| 149 | nono 2026 年的高危公告之一：seccomp user notification 有竞态，可绕过网络和 Unix socket 策略。 | https://github.com/nolabs-ai/nono/security/advisories/GHSA-vwvh-p2j9-535r | After the supervisor allows a request, the kernel resumes the syscall and reads the address again. The address can change between those two steps. | 2026-12-04 | 8 |
| 150 | libkrun 2.0 和 1.x 的 API/ABI 不兼容。 | https://github.com/libkrun/libkrun | **libkrun 2.0 breaks API and ABI compatibility with 1.x.** | v2.0.0（2026-12-18） | 8 |
| 151 | 命令字符串规则挡不住换写法，不是安全边界。 | https://code.claude.com/docs/en/permissions.md | A Bash rule matches the command text Claude writes | 页面未标日期，2026-12-22 打开 | 9 |
| 152 | 同上：deny/ask 规则不是围绕程序的安全边界。 | https://code.claude.com/docs/en/permissions.md | so a deny or ask rule covers the invocation Claude usually produces and isn't a security boundary around the program. | 页面未标日期，2026-12-22 打开 | 9 |
| 153 | Codex 已经撤掉 untrusted 审批策略。 | https://learn.chatgpt.com/docs/agent-approvals-security.md | Codex and ChatGPT no longer support `approval_policy = "untrusted"`. | 页面未标日期，2026-12-22 打开 | 9 |
| 154 | 进 auto mode 时会丢掉等于任意代码执行的宽放行规则（通配解释器、包管理器 run）。 | https://www.anthropic.com/engineering/claude-code-auto-mode | we drop permission rules that are known to grant arbitrary code execution, including blanket shell access, wildcarded script interpreters | 2026-03-25 | 9 |
| 155 | OpenAI：成熟的注入攻击通常不会被“AI 防火墙”分类器抓到。 | https://openai.com/index/designing-agents-to-resist-prompt-injection/ | these fully developed attacks are not usually caught by such systems. | 2026-03-11 | 9 |
| 156 | 自适应攻击绕过 12 种已发表防御，多数成功率 90% 以上。 | https://arxiv.org/abs/2510.09023 | we bypass 12 recent defenses (based on a diverse set of techniques) with attack success rate above 90% for most | 2025-10-10 | 9 |
| 157 | Cursor 说虚拟机方案启动延迟和内存开销不可接受。 | https://cursor.com/blog/agent-sandboxing | virtual machines impose unacceptable startup latency and memory overhead. | 2026-02-18 | 9 |
| 158 | Anthropic：沙箱每加一种能力都要配置、要联网的事会撞墙（维护成本高）。 | https://www.anthropic.com/engineering/claude-code-auto-mode | Sandboxing is safe but high-maintenance | 2026-03-25 | 9 |
| 159 | Codex：agent 调起的 git、包管理器、测试工具等子进程继承同样的沙箱边界。 | https://learn.chatgpt.com/docs/sandboxing.md | those commands inherit the same sandbox boundaries. | 页面未标日期，2026-12-22 打开 | 1,2 |
| 160 | srt 未关的 macOS 缺口：denyWrite 通配匹配到的目录可以被改名，从而绕过拒写。 | https://github.com/anthropics/sandbox-runtime/issues/823 | A sandboxed command can move a protected file's parent directory away, or move a directory with attacker-chosen content into its place. | 2026-11-12（open） | 1 |
| 161 | Anthropic API 文档仍建议用小模型筛一遍工具输出（作为分层之一）。 | https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks | **Screen tool outputs before Claude acts on them.** Apply the same lightweight-model screening pattern you use for user input to the content your tools return. | 页面未标日期，2026-12-22 打开 | 9,7 |
| 162 | 用户本人被钓鱼贴入恶意提示词时，只有环境层（出网控制、文件边界）挡得住。 | https://www.anthropic.com/engineering/how-we-contain-claude | The only defense that holds in this situation is the environment, specifically egress controls that block the POST regardless of intent | 2026-05-25 | 7 |

## 二、每个问题的答案（[n] 是事实编号）

### 问题 1：不用 Docker 的系统级隔离挡到什么程度
| 平台 | 办法 | 读写文件 | 网络 | 子进程 | 官方承认的缺口 |
|---|---|---|---|---|---|
| macOS | Seatbelt（sandbox-exec） | 可默认全拒再放行 [16]；Claude/srt 默认读很宽、写只放行 [3] | 只有开/关加回环例外，按域名要靠代理 [23] | 子进程继承同样边界 [159] | 工具已标废弃 [27]；系统解析器 DNS 不受限 [8]；glob 匹配目录可改名绕过 [160] |
| Linux | bubblewrap + seccomp（Landlock 可选） | 挂载视图控制；启动时生成拒写清单，之后新建的不覆盖 [10] | 去掉网络命名空间，只经代理出去 [53] | 命名空间和 seccomp 随子进程 | Ubuntu 24.04+ 起不来 [9]；bwrap 安全度全看参数 [11]；WSL1 不支持 [15]；Landlock 网络只按端口 [24][26] |
| Windows | MXC；或单独账户+WFP+受限令牌 | ACL/受限令牌 | WFP；不管故意绕过的代码 [7] | 随账户/容器 | srt 仍 alpha [6]；DNS 不受限 [8]；MXC 要新构建号 [19]；unelevated 弱 [18]；Claude Code 原生不支持 [4] |

- Windows 上大厂走过弯路：环境变量挡网只是“建议性”的 [20]；现成原语全被否掉 [21]；2026-10-07 MXC 正式发布 [22]。Cursor 直接用 WSL2 [32]。
- sandbox-exec 为什么还在用：没有等价替代。App Sandbox 要签每个二进制 [30]，容器只能跑 Linux、VM 开销大 [29]，Chrome 也在用 [29]，OpenAI 答复“仍然好用” [28]。macOS 27 的新 Endpoint Security 范围化客户端要苹果 entitlement [31]。
- 踩过的坑：Codex 放弃用 Landlock 做主力 [13]；nono 用 Landlock 限端口被绕过 [26]。

### 问题 2：包整个进程还是包每次工具调用
- Claude Code：默认只包 Bash，文件工具、MCP、hooks 在外；要全包用 sandbox runtime 或容器/VM [33]；官方说只包 Bash 不够无人值守 [34]，也说 Bash 沙箱不是安全边界 [2]。
- Codex：包它派生的命令 [12]。
- OpenClaw：默认不开；开了包工具执行，Gateway 永远在宿主机 [38]，有 elevated 出口 [39]。
- Anthropic 自家产品各选各的：服务端用 gVisor 容器 [37]；Cowork 先全进 VM，后来把循环挪到外面 [35]；本地 MCP 也挪出来了 [92]。
- 微软原则：agent 不能当自己的安全裁判 [50]。
- 包每次调用的代价就是外面那个“放行钥匙” [36][48][49]，以及沙箱内外协作出的洞：符号链接 [40]、cwd 变可写根 [42]、缺失的配置文件没被保护 [43]、.git [45]、信任框之前就解析项目配置 [44]、脚本以后在沙箱外跑 [122]。

### 问题 3：出网控制
- 标准做法：默认断网 [51]（Docker Sandboxes 同样默认拒 [74]），放行走宿主机代理，沙箱里只能连代理 [53]。E2B 相反，默认联网 [73]。
- 已知绕法和坑：
  - 域名前置：代理不拆 TLS 就看不出 [54]。
  - 宽域名、可被攻击者使用的合法域名：[55][56][57][69]。这是最实际的一类。
  - DNS：放行的 ping 就能带数据出去 [59]；重绑定防不死 [63]；系统解析器查询不受沙箱管 [8]。
  - 内网/元数据地址：srt 解析一次钉 IP [60]，但私网默认不拒 [61]；Codex 默认拒 [62]。
  - 重定向和 IP 编码花样 [65][66]；SOCKS5 域名里的空字节 [67]；startsWith 匹配 [68]；空白名单反而全放行 [70]。
  - 代理之外的通道不归它管：web search、MCP、浏览器 [64]。
  - 兼容性：数据库驱动不认代理 [71]；只认 80/443 的过滤不支持 QUIC [72]。
  - 自研代理出过事 [58]。

### 问题 4：沙箱里的进程怎么用服务又看不到密钥
两类做法：
1. 宿主侧代理注入/替换占位符：Claude Code mask [76]（要拆 TLS，实验性 [78]；必须绑定目标主机 [77]）、srt（macOS 不能掩文件 [79]；mTLS/证书固定要排除 [80]）、Codex AWS 重签 [83]、Codex 云 [84]、Docker Sandboxes [86]、E2B [88]、nono [89]。
2. 宿主侧做动作、沙箱里根本没有凭证：Claude Code web 的 git 代理 [85]；官方推荐放在边界外 [75]。
坑：默认读权限下很多凭证仍可读 [81]；环境变量默认会带进子进程 [82]；SSH agent 转发等于给了签名能力 [87]；注入了也挡不住“用别人的 key 走你放行的域名” [56]。

### 问题 5：本地 MCP server 要不要进沙箱
- 规范说应该（SHOULD）[94]。VS Code 开沙箱时默认把 MCP 和语言服务器也关进去 [93]；srt 官方示例就是包 MCP [91]。
- Claude Code 默认不包 [90]；Codex 至少不把整个环境传给它 [95]（我读到的启动代码没见沙箱包装），代理也不管 MCP 连接 [64]。
- 反例：Cowork 从 VM 里挪出 MCP，因为难审计、依赖坏、连不上本机数据库 [92]。结论：默认进轻量沙箱，但要能按 server 放开。
- 返回内容照样当不可信 [96]；远程 server 随时能变 [97]。

### 问题 6：什么时候上虚拟机/远程沙箱
- 触发条件（官方口径）：要内核级隔离 [98]；使用者看不懂命令、无法监督 [99]。“什么任务必须进 VM”的量化门槛没查到。
- 数字：Firecracker 启动 <=125 ms、VMM 内存 <=5 MiB [101][102]（只在 Linux [103]）；gVisor IO 重场景最多慢 10-200 倍 [104]；Apple container 亚秒启动 [105]（要 macOS 26 [106]，内存不归还 [107]）；Daytona 宣传 90ms [112]（开源版已停 [113]）；E2B 有时长上限 [111]。
- 代价：macOS/Windows 上 Podman 也要一台 VM [108]；VM 边界不管你挂进去的东西 [109]；端点安全看不到里面 [100]；依赖脆、启动失败整机不可用 [35][92]。
- 没查到：Docker Sandboxes、E2B 在我打开的页面上没有官方冷启动数字。

### 问题 7：审批疲劳
- 官方数字：沙箱少弹 84% [114]；用户批 93% [115]；Cursor 少停 40% [116]；Codex Auto-review 少停约 200 倍、约 99% 放行 [117]（不是保证 [118]）；Claude auto mode 误拦 0.4%、漏 17% [119]，拒多了转人工 [120]。
- “读过外部内容后，危险动作要批”：
  - 原则层面有：Rule of Two [124][125]、lethal trifecta [128]、OpenAI source-sink [133]、OWASP [135]。
  - 工程实现有：FIDES 按标签拦下一步敏感工具（实验性、仅 Python）[131][132]；CaMeL（研究原型，77% vs 84%、token 近 3 倍）[129][130]。
  - 效果数据：没查到任何“读外部内容后要审批”这条规则在生产里的误报率/拦截率。
  - 局限：用户盲点照样出事 [126]；只占“不可信+改状态”两项也不安全 [127]；用户自己被钓鱼贴提示词时，所有模型层和审批都没用，只有环境层有用 [123][162]。
- 持久化和多 agent 是长期运行 agent 特有的口子 [140][141]。

### 问题 8：现成的 Rust 库和二进制
| 名称 | 许可 | 维护 | 备注 |
|---|---|---|---|
| landlock | MIT/Apache-2.0 | 0.4.8（2026-11-20）[142] | 网络只按端口 [24] |
| seccompiler | Apache-2.0/BSD-3 | 0.5.0（2025-03-07），搬进 rust-vmm 单仓 [143] | |
| nix | MIT | 0.31.4（2026-11-17）[144] | 系统调用封装 |
| bubblewrap（外部二进制） | LGPL | v0.13.1（2026-10-14）[145] | Codex 同款用法 [15] |
| sandbox-runtime（Node） | Apache-2.0 | beta [146] | 可当外部 CLI；含代理 |
| mxc-sdk | MIT | 1.3.0（2026-12-19）[147] | 三平台；Seatbelt 下不做按域名过滤 [23] |
| nono / nono-proxy | Apache-2.0 | 0.84.0（2026-12-16），1.0 前 [148] | Rust；2026 年有多条公告含高危 [26][149] |
| libkrun | Apache-2.0 | 2.0.0（2026-12-18），破坏兼容 [150] | 以后做 VM 后端用 |

### 问题 9：实际被认为没用或很烦的防护
| 防护 | 为什么 | 依据 |
|---|---|---|
| 逐条弹窗审批 | 93% 直接批，越多越不看 | [115] |
| 命令字符串黑/白名单当边界 | 换个写法就过 | [151][152][68] |
| 只改环境变量挡网 | 程序可以不理 | [20] |
| 注入检测分类器/“AI 防火墙”当主防线 | 成熟攻击抓不到，自适应攻击绕过 | [155][156]（可作附加层，Anthropic API 文档仍这么建议 [161]） |
| 一撞墙就自动出沙箱 | 沙箱形同虚设 | [49][2] |
| 过宽的永久放行规则 | 等于任意执行 | [154] |
| 重型 VM 当默认 | 启动/内存开销、依赖脆 | [157][35][92] |
| 要人长期维护的沙箱配置 | 新能力都要配，联网的撞墙 | [158][71] |
| 过细的审批档位 | Codex 撤掉了 untrusted | [153]（撤掉原因没查到） |

## 三、给我们的建议

### R1 边界：内核和循环在外，执行在沙箱里
- 选什么：kernel、Provider、Store、密钥留在宿主进程；所有起进程的动作（shell、MCP stdio、技能/插件脚本、验收命令）只能经 Env 起，Env 默认就是沙箱实现；进程内的文件工具用同一份路径策略，先解析符号链接再判。进程内 Extension 明说是可信代码。
- 为什么：凭证不进沙箱就带不走；循环在外出错还能解释和恢复；定时任务无人值守时“只包 shell”不够，所以要把 MCP 和脚本也包进来。
- 不选：整进程包进 VM/容器（默认）：密钥进边界、依赖脆 [35][92]；只包 bash [34][90]。给无人值守场景留“整个 runner 跑在容器里”的部署选项，不写代码只写文档。
- 依据：[33][34][35][40][41][75]。无人值守是否要默认整进程包：拿不准。

### R2 出沙箱只能由人批，沙箱起不来就拒绝执行
- 选什么：没有模型可设的“跳过沙箱”参数；要出沙箱是单独一种审批事件，写进日志，带完整命令；默认 fail closed，配置里可显式关。定时任务遇到就挂起等回执。
- 不选：失败后自动无沙箱重试、沙箱缺依赖时静默裸跑（Claude Code 默认如此 [47][48]）。
- 依据：[36][47][48][49]。

### R3 OS 原语
- 选什么：macOS 用 /usr/bin/sandbox-exec，deny default 起步；Linux 用系统 bwrap + 去网络命名空间 + seccomp，Landlock 只作补充；Windows 1.5 只支持 WSL2。自己写薄薄一层生成参数（Codex 就这么做）。提供 doctor 命令实测“该拦的真拦住了”。
- 不选：Landlock 当主力 [13][24][26]；App Sandbox/Endpoint Security [30][31]；要求装 Docker/Podman [108]；自造 Windows 沙箱 [21]。
- Windows 原生以后评估 mxc-sdk：拿不准（刚 GA，要新系统构建号 [19][22]）。
- 是否直接用 nono/mxc 代替自写薄层：拿不准。nono 功能最全但 1.0 前且公告多 [148][149]；mxc 不做按域名 [23]。做一个小试验再定。
- 依据：[10][13][15][16][17][29][145]。

### R4 出网
- 选什么：默认不通。要通就走宿主代理 + 域名白名单；首次访问新域名问一次（本次/本会话/永久）。代理必须：空名单=全拒；点边界匹配；拒控制字符；解析一次并钉 IP；默认拒回环/链路本地/私网/元数据（可显式放）；用标准库解析 IP，不手写。预置白名单不放 github.com 这类可上传的宽域名。界面写明“放行域名=给它这个域名上的全部能力”。
- 代理自己写还是复用：先试 srt proxy 或 nono-proxy，再决定；拿不准。理由是自研代理是出过事的那层 [58]，但 srt 带 Node 依赖 [146]。
- 不选：拆 TLS（1.5 不做）[78][80]；只设环境变量 [20]。
- 依据：[51][53][55][57][60][61][62][67][70]。残留风险写进文档：域名前置 [54]、DNS [8][63]。

### R5 凭证
- 选什么：子进程环境变量从空开始，只带 PATH、HOME、LANG、TMPDIR 这类 [95]；默认拒读 ~/.ssh、云厂商目录、本程序自己的密钥和日志；npm/git/docker 配置默认可读、可关（不过度防御，靠断网兜底）。要用带密钥的服务，做成宿主侧 Tool。
- 不选：通用占位符替换/MITM（以后做，接口上只需代理可插拔）[78][79][80]；默认继承全部环境 [82]。
- 依据：[75][81][82][85][87][95]。npm/git 默认可读这一条是取舍，拿不准。

### R6 MCP 和插件进程
- 选什么：stdio MCP 默认经 Env 进沙箱，每个 server 单独声明可写目录和域名；安装时显示完整启动命令并钉版本；需要连本机数据库的，可逐个标为“宿主运行”，批一次记日志。返回内容一律标不可信。
- 不选：全部裸跑 [90]；强制进 VM [92]。
- 依据：[91][93][94][96][97]。

### R7 审批和污点标记
- 选什么：三档。沙箱内自动执行；越界（新域名、写工作区外、出沙箱）问；对外发送/不可逆的工具每个声明效果，按声明问并出回执。事件日志里记两个会话标记：读过不可信内容、接触过私有数据；两个都亮时，对外发送和改外部状态必须人批，即使之前“总是允许”。纯内核根据日志+工具声明算出 allow/ask/deny，正好可回放可测。子 agent 继承父的标记和不超过父的权限，其输出按工具结果对待。
- 为什么：确定性、几乎零实现成本、只在最危险组合时打扰人。
- 不选：逐条审批 [115]；模型审查员当 1.5 默认（以后做成 Extension 钩子）[117][118][119]；完整 CaMeL/FIDES [129][130][131]。
- 效果没有生产数据，会不会变烦拿不准：先记录触发次数再调。
- 依据：[124][125][127][132][133][134][141]。子 agent 权限不超过父是我的判断。

### R8 保护会被“下次加载”的东西
- 选什么：沙箱内永远不可写记忆库、技能/插件/能力包目录、定时任务定义、工作流定义、程序配置、事件日志、.git/hooks 和 .git/config、shell 启动文件；不存在的也要预先挡住；项目里的配置在用户信任该目录之前不解析不执行。agent 改这些走专门的 Tool，有版本和审批。
- 为什么：定时和长期 agent 会反复加载，注入能常驻。
- 不选：靠模型自觉。
- 依据：[43][44][45][46][140]。

### R9 明确不做（1.5）
注入检测分类器当门、命令正则黑名单当边界、强制 Docker/VM、Windows 原生沙箱、TLS 拆包、完整信息流系统、逐条弹窗。依据 [21][108][129][151][155][156][115]。

### R10 把别人踩过的洞做成回归用例（CI 上 macOS 和 Linux 跑）
空白名单、缺失配置文件被沙箱创建、符号链接写出工作区、模型给的 cwd、直连绕代理、私网 IP 解析、SOCKS 空字节、.git/hooks 写入、沙箱依赖缺失时必须拒绝。依据 [40][42][43][45][47][60][67][70]。

## 没查到 / 没核实
- 苹果开发者论坛上关于 sandbox-exec 去留的员工答复（页面是机器人验证，没打开，不引用）。
- “读过外部内容后要审批”的生产效果数据。
- SOCKS5 空字节绕过的研究者原文（事实 67 只用 srt 源码注释）。
- Docker Sandboxes、E2B 的官方冷启动数字。
- Podman 本身的 rootless 隔离强度、资源占用数字。
- Codex 撤掉 untrusted 审批策略的官方原因。
- Codex 本地 stdio MCP 是否在别处另套沙箱（只读了启动相关文件）。
- Apple 官方关于 Seatbelt profile 语言（SBPL）的公开文档。
