# ADR-0014 MCP：只接标准工具、客户端自己写、两代协议都支持

## 状态和日期
- 已定，2026-12-10。
- 生效：Phase 1（第 16 节第 7 步，本地 stdio）。远程 MCP 和 OAuth 在 Phase 3（第 20 步），那时再引官方 Rust SDK。

## 背景
1. 现成的本地 MCP 服务要能直接当工具用（R1-9、A6）。
2. 另一个进程能带进来的只有工具；跨进程钩子不做（ADR-0011）。
3. 现行 MCP 规范是 2026-07-28，删掉了 `initialize`；大量现存服务器还说 2025-11-25 或更早。
4. 工具和扩展不许直接起进程，都走 `Env`（D10）。
5. 服务给的工具注解不可信；客户端声明了 sampling，服务就能反过来用你的模型 key 和预算（security F13）。
6. 执行模型多是便宜模型，要照 spec 写得出来。

## 决定
### 1 客户端（D4）
- 自己写，只做 stdio、只做工具。不用官方 Rust SDK（rmcp）。
- 配置：MCP 服务写在 `config.toml` 里，`[mcp.<名字>]` 下写 `command`、`args`、`env`（要透传的环境变量名），只从可信层读；不另设 `mcp.json`，因为通行的 `mcpServers` 格式把密钥明文写在文件里，和“配置里只写环境变量名”的做法冲突（5.5，见 ADR-0012）。
- 握手：先发 `server/discover`（2026-07-28），探测超时 3 秒；整个握手（含退回）10 秒。这两个数写死，不设配置键（5.5）。退回 `initialize`（2025-11-25）照官方规范的兼容性条款：对方回的不是新规范自己定义的错误（不论哪个错误码），或者探测超时，就退回；对方回新规范定义的错误（例如版本不匹配）不退回，按第 3 节的握手失败处理。这一条已对着官方 2026-07-28 版的原文核过（D4）。
- 起服务用 `ExecCommand::Program`（不经 shell），Windows 上按 `PATHEXT` 找可执行文件（`npx` 实际是 `npx.cmd`；STD2）。
- `tools/list` 带游标翻页；`tools/call`；取消通知。
- `tools/call` 的结果怎么变成 `ToolOutcome`（第 8 节）：
  - 正常返回且 `isError` 不是 `true` → `Ok`；`isError: true` → `Error`；内容都按下面的规则转。
  - JSON-RPC 错误 → `Error`，文字是 `mcp error <code>: <message>`。
  - 调用发出后连接断了、服务器进程退出、或超时（超时先发取消通知）→ `Unknown`（结果不明，不重跑）。
  - 内容：`text` → `Text`；`image` → MCP 扩展先 `ctx.blobs.put` 存成内容块，`Image{blob}`；`audio` 和带二进制的 `resource` → 先 `ctx.blobs.put` 存成内容块，`Ref{blob, preview}`，`preview` 写类型和字节数；带文字的 `resource` → `Text`；`resource_link` → `Text`，写名字和 URI。`content` 是空的而 `structuredContent` 有值 → 把它序列化成 JSON 放进一个 `Text`；否则忽略 `structuredContent`。
  - 转完之后和别的工具输出一样，走采集封顶、钩子 3、截断。二进制在钩子 3 之前已经存成内容块（RT9，第 9 节如实写了这一点）；存不下的错误见 ADR-0015。
- 关闭顺序：关 stdin、等、再取消。取消靠 Env 整组杀进程（D5）：Unix 给进程组发信号；Windows 上本来就没有温和的信号，直接结束整个作业对象。
- 报文形状以官方规范为准，写进 spec `10-std-extensions.md` 的 mcp 一节。
- 文件：`ext/mcp/` 四个文件、三张卡（第 8 节、第 16 节第 7 步）。`mod.rs` 是入口文件，照 X2 冻结，在骨架里写完：模块声明、`Mcp` 这个类型和它的 `impl Extension`，方法体只转调另外三个文件里的函数，自己没有逻辑。`frame.rs`（stdio 帧）在前；`handshake.rs`（起服务、两代握手、列工具、关服务）和 `tool.rs`（`McpTool`：调用、结果换算、取消）都排在它后面，这两张可以并行。理由：入口文件归卡的话，并行的卡会同时改它。

### 2 安全边界（G13）
- MCP 工具在 `inspect` 里一律报 `External` + `Exclusive`、不带路径。服务器给的注解只进 `summary`。
- 客户端不声明 roots、sampling、elicitation。服务器发来的请求一律答 method-not-found。
- 本地 MCP 服务器是完全可信的代码（第 9 节）。它通过 `Env` 起进程。
- 服务的子进程也走环境变量白名单（G11）；要用的变量在配置里逐个写明。
- MCP 服务这张表只从可信层读（ADR-0012 规矩 6）。

### 3 装配和名字（第 8 节、R18、5.3）
- 工具名一律是 `<服务名>__<工具名>`；服务名只许 `[A-Za-z0-9-]{1,64}`（不含下划线，见 `06-registry-config.md#table-mcp`），所以第一个 `__` 一定是分隔符，不会因名字拼接撞名。
- 工具清单在一次装配内固定。服务中途说清单变了也不理，下次装配才生效（SEC7）。
- `names.tools` 只记工具表里的名字。MCP 工具每次装配重新取，写进装配记录。旧调用指向的工具不在了，闸门答 `Invalid`。
- 握手失败只有一种处理，不分新旧：服务起不来、握手超时（整个握手默认 10 秒）、对方回新规范自己定义的错误（例如版本不匹配），都算装配失败，报出是哪个服务和错误原文，会话不开始。理由：用户配了的服务器悄悄缺席，模型的行为会不一样而没人知道。以后要允许“可有可无的服务器”，给 MCP 服务表加一个带默认值的键（例如 `required = false`），现在不加。调用超时由 MCP 工具自己按 `call_timeout_ms` 管：先发取消通知，再记 `Unknown`（D4）。
- 外部进程的扩展在 Phase 1–3 只能是 MCP 服务器：它收不到事件流，也不收 `own_events`，状态自己存。harness 对它只保证两件事：调用途中它崩了，这次调用记成 `Unknown`、不重跑；下一次装配时重新握手（R17、第 8 节）。

### 4 测试（D9、第 8 节）
- 客户端单元测试：内存管道接一个按脚本应答的假服务。
- 真起子进程只在验收 A6 里测一次，夹具是 `crates/agent-cli/tests/fixtures/mcp_echo.py`（只用 Python 3 标准库，三个系统都跑，D9）。夹具在交付的骨架里就写好、由 P0-4 提交，冻结（第 16 节 P0-4、X2）。
  - 测试按顺序试 `python3`、`python`（`os::find_program`），用 `<它> -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)"` 能以 0 退出的第一个；都不行就失败并说明要装 Python 3，不跳过。
  - 脚本用二进制方式读写标准输入输出，行尾只写 `\n`，每条写完就 flush。
  - 理由：Windows 正式支持，MCP 在 Windows 上起子进程的那条路（按 `PATHEXT` 找程序、作业对象、管道）必须有一个真测试守着；X26 也不许按系统关掉测试。

## 候选
| 方案 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|
| A 用 rmcp 3.13.0（`client` + `transport-child-process`） | 两代协议现成，自带 `Auto` 探测模式 | 4 周 5 个版本，已到 3.x；tokio、tracing 等硬依赖；LICENSE 写明还在从 MIT 迁到 Apache-2.0；它自己起子进程，不走 `Env` | 执行模型不熟它的新接口，且要走 `Env` 起进程（D4、N53） |
| B 只做 `initialize`（2025-11-25） | 最简单 | 连不上只说新协议的服务器 | 规范变了 |
| C 只做 `server/discover`（2026-07-28） | 跟上最新 | 连不上大量现存旧服务器 | 现存服务器还在旧版 |
| D 进程扩展协议（12-09 第十三问） | 一套协议同时加工具和钩子 | 4 个钩子是自定义方法，要自己定协议 | N34；ADR-0011 |
| E 接 resources、prompts、sampling、elicitation | 功能全 | sampling 能借用模型 key 和预算；Roots、Sampling、Logging 已在规范里弃用 | G13；没有使用方 |
| F 什么都不做（不接 MCP） | 少一块 | A6 过不了；不写 Rust 就加不了工具 | 不可接受 |

## 理由和证据
1. 现行规范 2026-07-28 删除了 `initialize` 和 `notifications/initialized`，新增必须实现的 `server/discover`。证据：research-standards §1，已核（规范 changelog，2026-12-10 读取）。
2. 同时支持两代的 stdio 客户端应先发 `server/discover`，失败或超时回退 `initialize`；规范的兼容流程同时说，对方回已知的新规范错误（例如 `UnsupportedProtocolVersion`）时不得回退。证据：research-standards §1“stdio 双时代探测”，已核。基线照这条兼容性条款写退回规则，并已对着官方 2026-07-28 版的原文核过（第 8 节 D4、第 16 节 P0-6“已经核实”、N120）。
3. stdio 关闭顺序：规范写的是关 stdin → 等退出 → SIGTERM → SIGKILL。证据：research-standards §1“stdio 成帧”，已核。基线的“再取消”靠 Env 整组杀进程，Windows 上没有温和的信号（第 8 节 D4、D5）。
4. 规范要求客户端把工具注解视为不可信。证据：research-standards §1“工具注解”，已核；security F13。
5. Roots、Sampling、Logging 已弃用，最早 2027-07-28 之后移除。证据：research-standards §1“已弃用清单”，已核。
6. rmcp 3.13.0 发布于 2026-12-09，此前 4 周内 3.10.0 到 3.12.1；直接依赖 15 个且 tokio、tracing 等非可选；许可证在迁移。证据：research-standards §2，已核。传递依赖总数未核实。
7. research-standards §12 第 2 条原本建议 Phase 1 依赖 rmcp；基线没采纳，理由是执行模型不熟它的新接口、要走 `Env` 起进程。证据：基线 D4、N53；判断，无实证（没有试过便宜模型写 rmcp 的成功率）。
8. MCP 工具名记进 `names.tools`，服务升级去掉某个工具后旧会话打不开。证据：extensibility 第 14 条；基线 R18。
9. 握手失败不悄悄跳过：用户配了的服务器悄悄缺席，模型的行为会不一样而没人知道。证据：基线第 8 节、N75。

## 后果
- 好：现成本地 MCP 服务直接能用；新旧服务器都连得上；服务进程受 `Env` 和环境变量白名单管。
- 坏：协议细节要自己维护；新协议的 `subscriptions/listen` 不做，中途改清单不生效。
- 安全上：本地 MCP 服务是用户权限下的任意代码，权限档防不住它（第 9 节写明）。
- 对后面 phase：Phase 3 接远程 MCP 和 OAuth 时引 rmcp（第 18 节 Phase 3 的候选，由 P3-0 定版本、加并钉死，O10）；远程 MCP 的 OAuth 令牌只在保险箱（P3-F）。
- 撤回或改掉的旧决定：12-09 第十三问的“进程扩展用 MCP 格式加工具，4 个钩子是自定义方法；hello.py 手写”（N34）；v1.1 的 MCP 注解“当参考”（改成 G13 只进 `summary`）；握手原来是“出错或超时就退回 `initialize`”，后来收窄成“只有对方回 `-32601` 或探测超时才退回”（N75）。
- 这一轮改掉的（先写原来的说法）：
  - 握手退回原来是“只有对方回 `-32601` 或探测超时才退回”，现在照官方规范的兼容性条款：对方回的不是新规范定义的错误（不论哪个码）或探测超时就退回，本意不变。理由：有现成标准照标准；旧服务器对不认识的方法回什么码并不统一（D4、N120）。
  - `mcp_echo.py` 原来“只在 Linux 和 macOS 上跑”，现在三个系统都跑。理由：Windows 从 Phase 0 起正式支持（D9、N121）。
  - `mcp_echo.py` 原来标的是第 7 步才建；现在进骨架并冻结（第 16 节 P0-4、N122）。
  - MCP 客户端原来是一个文件 `ext/mcp.rs`，现在拆成四个文件、三张卡（N120、N121）。
  - 关闭顺序原来写“关 stdin、等、SIGTERM、SIGKILL”，现在写“关 stdin、等、再取消”，取消靠 Env 整组杀进程。理由：Windows 上没有温和的信号，直接结束作业对象（D4、N119）。
  - 图片、音频、二进制资源原来写“存成内容块”，没说谁存；现在 MCP 扩展先 `ctx.blobs.put`（RT9、N120）。
- 原来交回架构师的三条，基线第 8 节已答：新规范自己定义的错误不退回、算装配失败（N75、D4）；探测超时 3 秒，整个握手 10 秒；`tools/call` 结果的映射见第 1 节。

## 什么时候重新考虑
1. Phase 3 要接远程 MCP 和 OAuth 时（已定那时引 rmcp）。
2. MCP 规范下一版改了 stdio 握手、或真正移除了 2025-11-25 时。
3. 有使用方需要 resources、prompts 或要用户输入的工具（elicitation）时。
4. 自己写的客户端在试跑或 A6 里反复出协议错误、修复成本超过引 rmcp 时。
