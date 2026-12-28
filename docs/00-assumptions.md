# 00 假设和没核实的事实

结论：
1. 本机验证做到哪一步，以 `docs/02-architecture.md` 第 15 节那一句为准（第 1 节原样照抄）。
2. 要 owner 定的事在第 2 节，没定之前照“现在按什么做”一栏走。
3. 模型厂商的行为单列在第 3 节，主要靠真机对照卡 `P1-S29` 核实（要 owner 批真模型的钱）。
4. 每条都写了现在按什么做；核实之后和现在的写法不符，按 `docs/04-spec/00-readme.md` 第 4 节的顺序改：先 ADR，再 spec、骨架、架构总览同一个 PR 改。
5. 已经核实的不再列在这里（第 8 节只列名字，便于查重）。

每张表的列：编号（本文件自己的行号，只在本文件里用）、是什么、现在按什么做、怎么核实、在哪一步或哪张卡核实。

## 1 本机验证到哪一步 {#local-verification}

原话（`docs/02-architecture.md` 第 15 节，不改写）：

本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。

那次编译之后（2026-12-14）又改过 4 个代码文件（N127、N137），没在本机编过，由 Phase 0 的 CI 验（`docs/02-architecture.md` 第 15 节）。

## 2 要 owner 定的 {#owner}

出处：`docs/02-architecture.md` 第 20 节（O 编号）和文末给 owner 的三个问题。

| 编号 | 是什么 | 现在按什么做 | 怎么核实 | 在哪一步或哪张卡核实 |
|---|---|---|---|---|
| 2.1 | 仓库放哪、公开还是私有、执行机放哪（O1） | 仓库已定：GitHub，个人名下的私有仓库（Pro 套餐）；CI、Cubic 都按 GitHub 写（2026-12-27：Bugbot 改用 Cubic）。合并只走乐观合并（PR 的 CI 全绿就合，合并后主干上跑 CI 兜底；`docs/05-runbook.md` 1.1、第 5 节），不用 merge queue（个人名下的仓库没有，6.10）。私有时装机是两条命令（先 `gh release download`，再 `install.sh --from <目录>`）。执行机是一台能跑 cargo 的 Linux 云主机，放哪还没定；Phase 1 的跑道开工前要有，Phase 0 不用它（N141） | 执行机放哪 owner 定 | Phase 1 跑道开工前 |
| 2.2 | CI 里的模型 key、成绩表的花费（O2） | 每晚的真模型作业只在仓库变量 `NIGHTLY_LIVE` 为 `true` 时跑；没开就没有成绩表的数 | owner 批 | 门槛 G1 的“对 pi 的成绩表”那一项 |
| 2.3 | 探路和第 22b 步的云上花费（O3） | 不花；22b 没做不挡第 23 步 | owner 批 | Phase 1 之后的探路、第 22b 步 |
| 2.4 | Anchor 的模型来源（O4） | 第 22c 步不开工 | Anchor 那边定 | 第 22c 步 |
| 2.5 | 本机不跑 cargo 的测试和构建（O5） | 规矩不变；合并的证据只认 CI | 不需要核 | 一直如此 |
| 2.6 | rust-pi 的现有代码（O6） | 本机没有这份代码；全部照 spec 从零写，一行不搬 | owner 给仓库地址才搬；搬了哪些文件记进 `THIRD_PARTY.md` | Phase 1 第 5 步（可选） |
| 2.7 | `strong` 卡用比 DeepSeek 更强的模型（O7） | 骨架卡、主干卡、标 `strong` 的卡按用强模型写；张数和占比见 `docs/06-topology.md` | owner 批 | Phase 1 开工前 |
| 2.8 | 加密虚拟机和加密推理选哪家（O8） | 没定；Phase 3 之前不需要 | 资料核实后在 ADR 里定 | 第 22 步之前 |
| 2.9 | 先花几美元试跑（pi 加 DeepSeek 做 2–3 张内核卡） | 没跑；用来确认任务卡的粒度、DeepSeek 的行为（第 3 节）、`no_std` 要不要退 | owner 批 | Phase 1 开工前 |
| 2.10 | M10 的钱：macOS 那一路要不要省（O14 剩下的一件） | 已作废（2026-12-27）：`ci.yml` 的 `changes` 作业决定，PR 默认只跑 Linux，改到跨平台路径、探测失败或带 `os-matrix` 标签才跑三个系统；合进 `main` 后三个系统都跑 | 不用再定 | — |
| 2.11 | `.github/CODEOWNERS` 里的 `OWNER_GITHUB_USERNAME` | 占位 | owner 填 | 合并 `P0-G05` 之前 |
| 2.12 | `install/README.md` 里的 `OWNER/REPO`：换成仓库名（README 里的安装命令要照抄），在 P0-G06 的 PR 里换、PR 正文交代。`install/install.sh`、`install/install.ps1` 源码里的占位留着，发布作业用 `$GITHUB_REPOSITORY` 替换；`release.yml` 里的 `OWNER/REPO` 是替换和检查用的匹配串，不许改，改了发布作业必失败 | 占位 | owner 给仓库名；只换 README 这一处 | `P0-G06` |
| 2.13 | 许可证 | 仓库按私有处理，没有 `LICENSE` | 公开时 owner 定，再加文件 | 仓库公开之前 |
| 2.14 | Phase 3 记忆的细节（O16）：相关度的算法；memory-keeper 读、写记忆的工具；谁往记忆表里写条目 | 相关度用 `docs/04-spec/15-phase3.md` 12.1 节写的默认做法，不挡第 18 步；另外两件现在不定 | 相关度由 owner 按 Anchor PRD 6.2 定；另外两件在 P3-0 开工前的复审里定（N134） | 第 18 步开工前；P3-0 开工前 |

## 3 模型厂商的行为 {#vendors}

出处：`docs/04-spec/07-std-providers.md` 第 13 节和正文标“未核实”的地方、模型接入的事实核查（2026-12-10，逐条对着三家官方文档）。

| 编号 | 是什么 | 现在按什么做 | 怎么核实 | 在哪一步或哪张卡核实 |
|---|---|---|---|---|
| 3.1 | DeepSeek 上下文超长时的 HTTP 状态码、`error.code` 和文案（错误码页没有这一条） | `overflow_pattern = "(?i)context length\|too long"` | 真机发一个超长请求，看回的错误 | `P1-S29` 的 `deepseek_overflow` |
| 3.2 | OpenAI 兼容服务里的错误词 `context_length_exceeded`（OpenAI 的错误码页、Chat 参考、OpenAPI 文件里都没有） | 错误词表里有它，归 `ContextOverflow` | 真机（只测 DeepSeek） | `P1-S29` 的 `deepseek_overflow` |
| 3.3 | DeepSeek 两个模型 `deepseek-flash` 和 `deepseek-v4-pro` 之间，能不能收对方的 `reasoning_content`（思考模式页、API 参考、工具调用页都没写） | 同 `protocol`、同 `base_url` 就回放（D7） | 真机：一个会话中途换模型 | 试跑时（第 2 节 2.9）；`P1-S29` 不测 |
| 3.4 | DeepSeek 历史里 `reasoning_content` 是空串、思考开着，会不会被放行（缺思考的助手消息补空串靠它） | 缺思考的助手消息补一个空的 `reasoning_content`，思考照常开着 | 真机 | `P1-S29` 的 `deepseek_replay_without_thinking` |
| 3.5 | OpenAI 兼容服务、DeepSeek 在流里出错时发什么（Chat 参考只给了正常块的结构） | 一块只有 `error` 对象的数据（`doc_openai_compat_error.sse` 是按错误体的形状推的） | 真机上没法有意让流在中途出错 | 暂不确认；`P1-S29` 不测 |
| 3.6 | 错误词 `content_policy_violation`、作为错误词的 `content_filter`、HTTP 451（三家文档里都没有） | 归 `Refused` | 读文档 | 厂商文档更新时 |
| 3.7 | 错误词 `invalid_api_key`、`server_error` 的出处（OpenAI 错误码页没有这个 code，也没写 500 的 `type`） | 分别归 `Auth`、`Transient`；按状态码也落在同一类，结果不变 | 读文档 | 厂商文档更新时 |
| 3.8 | DeepSeek 的 `parallel_tool_calls` 参数（API 参考里没有它） | 只在 `caps.parallel_tools = false` 时发；内置 DeepSeek 条目是 `true`，不发 | 读文档；有人把条目改成 `false` 时真机看效果 | 文档 |
| 3.9 | DeepSeek 关掉思考时 `max_tokens` 能设多大（默认 8K 已核实，上限没核实） | 不发最大输出；要长输出在条目的 `options` 里设 `max_tokens` | 读文档或真机 | 试跑时 |
| 3.10 | OpenAI 单张图片的大小上限（文档只给了整个请求 512 MB） | 定为 20 MiB | 读文档 | 文档 |
| 3.11 | DeepSeek 的 413 归 `ContextOverflow`（文档里的 408、413 讲的是上传文件的接口，用在聊天接口上是推断） | 413 一律归 `ContextOverflow` | 真机发超大请求 | `P1-S29` 的 `deepseek_overflow` |
| 3.12 | Anthropic 2026-10-21 版下请求带 `temperature`、`top_p`、`top_k` 回 400 | 这三个不是保留键，条目 `options` 里写了就原样发；厂商回 400 归 `Invalid`，不重试 | 读文档；真机 | 改不改由 ADR 定；`P1-S29` 不测 |
| 3.13 | 价格最多两档（`Price` 加 `above`：提示超过门槛时整次按高价算）；按时段打折（DeepSeek 非高峰半价）不建模 | 按不打折算，花费多算，在安全一侧 | 看厂商账单 | 要算准时加按时段的价格（写 ADR） |
| 3.14 | 手写的 SSE 样板：anthropic 的第二个 `tool_use` 和缓存字段、`redacted_thinking` 块、thinking 样板里的用量数字；openai 样板里的 DeepSeek 问答和数字 | 照文档格式手写，没有真机录制（`doc_` 前缀） | 真机录制，加文件，不替换 `doc_` 样板 | `P1-S29`；Phase 1 第 5 步 |
| 3.15 | DeepSeek 的模型 id `deepseek-v4-pro`（pi 两个版本的内置目录里都有；DeepSeek 定价页那一条没有亲自打开） | 内置条目照这个 id 写 | 真机调一次 | 试跑时 |
| 3.20 | Anthropic 的历史里有 `tool_use` / `tool_result`、请求里没有 `tools` 时会不会回 400（官方文档没写这条规则；Portkey 的错误库收了 `Requests which include tool_use or tool_result blocks must define tools`） | 照现在的写法：`links.rs` 调压缩模型时 `tools: Vec::new()`，不补占位工具。已核实（2026-12-22）：真机 `anthropic_compact_shape` 通过，没回 400 | 真机：`provider_live.rs` 的 `anthropic_compact_shape` | 已核实（2026-12-22，https://github.com/123oqwe/openagent/actions/runs/50998068598 ，`P1-X36`） |
| 3.21 | DeepSeek 的历史里只有思考内容、`content: null` 加 `reasoning_content` 的回答（没有文字也没有工具调用）会不会回 400（文档只写 `content` 可以是 `null`） | 照现在的写法：`content` 仍发 `null`。已核实（2026-12-22）：真机 `deepseek_thinking_only_replay` 通过，没回 400 | 真机：`provider_live.rs` 的 `deepseek_thinking_only_replay` | 已核实（2026-12-22，https://github.com/123oqwe/openagent/actions/runs/50998068598 ，`P1-X36`） |

已核实、照样不改的（不是没核实，列在这里提醒用的人）：

| 编号 | 是什么 | 现在按什么做 | 出处 |
|---|---|---|---|
| 3.16 | DeepSeek 关掉思考（`effort = Some(Off)`）时默认最大输出只有 8K，长回答会以 `length` 截断 | 不发最大输出；要长输出在 `options` 里设 `max_tokens` | https://api-docs.deepseek.com/api/create-chat-completion |
| 3.17 | OpenAI 的流被打断时，最后那块用量可能收不到 | 有 `finish_reason`、没有 `[DONE]` 的流算完整，这时用量记 0，花费少算 | https://developers.openai.com/api/reference/resources/chat |
| 3.18 | Anthropic 主要的认证方式是 `Authorization: Bearer`，`x-api-key` 是旧的兜底写法、仍可用；组织范围的密钥要另带 `anthropic-workspace-id` 头 | 照现在的写法；`anthropic-workspace-id` 用 `compat.headers` 配 | https://platform.claude.com/docs/en/api/overview |
| 3.19 | `prefix_mismatch_behavior = "drop_block"` 时厂商丢掉的思考块不计费，但丢块会让后面的提示缓存失效、可能多花输出 token | 照现在的写法 | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/prefix-checks |

## 4 平台、依赖和系统的行为 {#platform}

| 编号 | 是什么 | 现在按什么做 | 怎么核实 | 在哪一步或哪张卡核实 |
|---|---|---|---|---|
| 4.1 | bash 和 dash 在 `-c` 脚本里设了 EXIT trap 后，最后一条命令会不会被 exec 优化掉（那样 trap 不跑，当前目录记不下） | 认为设了 trap 就不会优化 | 三个系统上跑测试 | `P1-S46` |
| 4.2 | Windows Git Bash 下 `pwd -W` 的输出，加上写成单引号路径的探针文件，能不能写进去、再读回来 | 照这个写 | Windows 上跑测试 | `P1-S46` 在 `test windows-2025` 上 |
| 4.3 | process-wrap 11.1.0：只包一层时 `inner_mut()` 就是 tokio 的 `Child`；`start_kill` 用 `killpg` 或 `TerminateJobObject`；`JobObjectChild::wait` 会等作业清空（读源码得出，没运行过） | 照源码写 | 三个系统上跑测试 | `P0-G04` 只编过（`os_spawn.rs` 里是桩）；真跑在 `P1-S46` |
| 4.4 | process-wrap 在 Windows 上没公开的坑 | 没有已知的 | Windows 上跑测试 | `P1-S46` 在 `test windows-2025` 上 |
| 4.5 | `std::fs::File::try_lock` 在同一进程的两个句柄之间也互斥（Unix 上是 flock 语义，Windows 上是 `LockFileEx`）；网络文件系统上的行为 | 按标准库文档推断；网络文件系统不支持 | 三个系统上跑测试 | `P1-S43` |
| 4.6 | flock 锁在进程退出时释放（man 页没有明写） | 按释放写；锁在单独的锁文件上 | 杀进程后再拿锁的测试 | `P1-S43` |
| 4.7 | Windows 上读被锁的范围时返回的错误码 | 预计 33 | Windows 上跑测试 | `P0-G03` 的 `os_selfcheck` |
| 4.8 | Windows 上新建文件或改名之后要不要、能不能同步目录；`FlushFileBuffers` 对目录句柄管不管用 | Windows 不做目录落盘，写成已知限制；设计不依赖它 | 不需要核 | 不核 |
| 4.9 | `canonicalize("NUL")` 的确切错误 | 照 `os.rs` 的写法 | Windows 上跑测试 | `P0-G03` 的 `os_selfcheck` |
| 4.10 | Windows 上 `dunce::canonicalize` 是否返回盘上的真实大小写；`..` 是否按字面消掉（后者来自 `os.rs` 的文档） | 照 `docs/04-spec/08-std-store-env.md#env-path` 的例子表 | Windows 上跑测试 | `P1-S44` 在 `test windows-2025` 上 |
| 4.11 | `WindowsApps` 下有没有 `bash.exe` 的别名 | 按有处理：跳过它，找 Git 的 `bin\bash.exe` | Windows 上跑测试 | `P1-S44` |
| 4.12 | Git 安装器的“可选 Unix 工具”把哪个 `git.exe` 放在 PATH 前面 | 两种都覆盖了 | Windows 上跑测试 | `P1-S44` |
| 4.13 | 子进程在 Windows 上最少需要哪些环境变量（微软没有权威清单） | G11 的清单取 Codex 的核心集合的超集 | Windows 上跑测试 | `P1-S46` |
| 4.14 | `cargo test` 运行测试程序时，环境里有没有 `CARGO_PKG_NAME` | 用例 `env_whitelist` 依赖它 | 跑测试 | `P1-S46` |
| 4.15 | tokio 用 `start_paused` 时，等真实子进程期间时钟会不会自动前进、让超时立刻触发 | 用例 `timeout_kills` 依赖它 | 跑测试 | `P1-S46` |
| 4.16 | tokio 1.54.1 的几个接口（`mpsc::Receiver::is_empty`、`Sender::downgrade` 和 `WeakSender::upgrade`、`JoinSet::shutdown` 和 `try_join_next`）是读源码确认的 | 照这些写 | 编译 | 用到它们的运行时卡的 CI |
| 4.17 | 假模型服务器自测里“相邻两块的到达间隔不小于延迟的一半”在忙的 CI 机器上会不会误报 | 照现在的延迟 | 看 CI | `P0-G04`；误报就把延迟调大（STD7） |
| 4.18 | Windows 上被杀的进程留下的文件锁什么时候解开（`LockFileEx` 的文档只说由系统解开，多久取决于系统资源）；显式 `unlock()` 之后是不是立刻就能再拿到 | 守卫丢掉时显式解锁；杀掉进程之后再拿锁的测试都重试（每 100 毫秒一次，最多 50 次） | 看 `windows-2025` 上的 `test` 作业有没有因为退出码 7 或 `Locked` 偶发变红 | `P1-S43`、`P1-X08` |

## 5 CI、发布和安装 {#ci}

出处：`docs/04-spec/16-ci-and-gates.md` 1.11、`docs/02-architecture.md` 第 16 节 P0-6“没核实的”。本机不跑 CI，下面全部第一次在 Phase 0 的 PR 上跑。

| 编号 | 是什么 | 现在按什么做 | 怎么核实 | 在哪一步或哪张卡核实 |
|---|---|---|---|---|
| 5.1 | 已定：`ci.yml`、`deny.toml`、`tools/check_rails.sh` 已在 CI 上跑过 800 多遍（最初只做过 `sh -n` 和结构检查） | 照写的 | 看 CI | `P0-G01` |
| 5.2 | `cargo deny --locked check`：键名照 2026-12-10 的官方文档写；`--locked` 写在子命令前面；advisories 的 `unmaintained`、`unsound` 默认 `workspace`、`yanked` 默认 `warn` | 照文档 | 看 `deny` 作业 | `P0-G01` |
| 5.3 | 锁文件里约 49 个只在 Windows、Android、wasm 上用的包本机没有源码，许可证没核过；`[graph] targets` 限了 6 个目标后它们还剩多少在图里没核过 | 缺的许可证加进 `allow` | 看 `deny` 作业 | `P0-G01` |
| 5.4 | `cargo nextest run` 的 `--no-tests` 默认是 `fail`、没有测试时退出码 4；`--all-targets` 受支持 | 已定：现在 CI 用 `--no-tests=fail`（Phase 0 时的 `warn` 是历史） | 看 `test` 作业 | `P0-G01` |
| 5.5 | `cargo test --workspace --doc --locked` 在 agent-cli 只有可执行文件时会不会报“没有库” | 认为只有所有选中的包都没有库时才报 | 看 `test` 作业 | `P0-G01` |
| 5.6 | `offline` 作业：runner 上有没有 `runuser`；`CARGO_HOME`、`RUSTUP_HOME` 是不是镜像设的那两个目录；网络命名空间里 rustup 会不会想联网 | 照 Ubuntu 镜像写 | 看 `offline` 作业 | `P0-G01` |
| 5.7 | Windows 上 Git Bash 跑 cargo、`--features testkit` 的写法和 Linux 一样（只按镜像清单推断） | 三个系统一套命令 | 看 `test windows-2025` | `P0-G03` |
| 5.8 | runner 镜像都带 Python 3；Windows 上有没有 `python3` 这个命令 | 缺了就加 `actions/setup-python`；MCP 夹具 `python3`、`python` 都试 | 看作业里打印的版本 | `P0-G01` |
| 5.9 | GitHub 的价钱（2026-12-10 查的：每分钟 Linux $0.006、Windows $0.010、macOS $0.062）；倍率是按单价算的；公开仓库用标准 runner 不计费这一点那一页没写 | 按私有仓库算 | owner 看账单 | 第一个月 |
| 5.10 | `push` 到 `main` 时整个作业跳过（`task-branch`）算通过 | 照 GitHub 文档 | 第一次合并后看 main 上那遍 | `P0-G02` |
| 5.11 | `hashFiles('<文件>')` 在文件不在时返回空串，用来挡步骤（`jobs.<id>.if` 不能用它，只挡步骤） | 照 GitHub 文档 | 被挡的步骤显示为跳过 | `P0-G01` |
| 5.12 | `model` 作业：生成器在 runner 的 Python（Ubuntu 24.04 系统自带的 3.12.3；本机生成时是 3.15）上和本机的输出逐字节相同 | 认为结果确定 | 看 `model` 作业 | `P0-G05` |
| 5.13 | `taiki-e/install-action` v2.90.19 在三个系统上能装 `cargo-nextest` 0.9.152、`cargo-deny` 0.22.3 | 照那个提交里的工具清单 | 看作业 | `P0-G01` |
| 5.14 | `Swatinem/rust-cache` v2.9.3 和 rustup 装的钉版工具链一起用没问题；`push` 到 `main` 那遍存的缓存之后的 PR 能取到（GitHub 文档这么写） | 照 `action.yml` | 看第二次推送、合并后下一个 PR 的作业时间 | `P0-G01`、`P0-G02` |
| 5.15 | 部署冒烟四步照现成步骤抄的；Windows PowerShell 5.1 上的行为、Restricted 策略是否生效只用假程序演练过 | 照写的 | 看三个系统的 `test` 作业 | `P0-G06` |
| 5.16 | aws-lc 在 musl 和 MSVC 上能不能编 | 用 rustls 的默认（aws-lc）；编不过就按 ADR-0022 换 ring | `release.yml` 手动跑一次 | `P0-G06`（门槛 G0） |
| 5.17 | Windows PowerShell 5.1 上的全部行为：Restricted 下那几个命令能不能用、参数透传、改名正在运行的 exe、PATH 的写入和广播（本机只有 macOS 上的 PowerShell 7） | 照写的 | Windows 上跑安装脚本 | `P0-G06` |
| 5.18 | Restricted 那一步在 `windows-2025` 上是否真的生效 | 被组策略盖掉时这一步以 2 退出并写明原因 | 看部署冒烟 | `P0-G06` |
| 5.19 | `macos-15-intel` 能不能排上、aws-lc 在上面编多久 | 照写的 | `release.yml` 手动跑一次 | `P0-G06` |
| 5.20 | GNU tar 的属主参数 | 照写的 | 解开发布包看属主 | `P0-G06` |
| 5.21 | `gh release` 那几个子命令在 runner 上的行为 | 照 gh 手册 | 推 tag 触发 `release.yml`（手动触发不跑 `release` 作业） | 门 G0 第 5 条推 `v0.0.1` 那次 |
| 5.22 | GitHub 对 `releases/latest` 的 HEAD 请求是否重定向到 `/tag/<tag>` | 照写的；安装脚本下载用的是 `/latest/download/<包名>` | 公开仓库上跑安装脚本 | 仓库公开时 |
| 5.23 | 安装脚本 wget 和 BusyBox 那条路 | 照写的 | 在只有 wget 的系统上跑 | 仓库公开时（私有仓库只走 `--from`，不下载） |
| 5.24 | `ubuntu-24.04-arm` 上的 rustup | 照写的 | `release.yml` 手动跑一次 | `P0-G06` |
| 5.25 | `readelf` 对真的静态程序的检查 | 照写的 | `release.yml` 手动跑一次 | `P0-G06` |
| 5.26 | Windows 上查静态链接用的 `dumpbin` 路径写法 | 照写的 | `release.yml` 手动跑一次 | `P0-G06` |
| 5.27 | GitHub runner 的标签和计费倍率（标签已对着 GitHub 现行文档核过，没在真的 CI 上跑过） | 照写的 | 看作业能否排上 | `P0-G01`、`P0-G06` |
| 5.28 | arm64 的 Ubuntu runner 上 `musl-tools` 带不带 `aarch64-linux-musl-gcc` | 已用 `CC_<目标>` 绕开 | `release.yml` 手动跑一次 | `P0-G06` |
| 5.29 | `nightly.yml` 从没跑过：`actions/setup-node` v7.2.0 的 `with:` 写法（版本号对应的提交已核过，输入的键名是照旧版本写的）；`evals` 作业 300 分钟够不够（20 题 × 3 遍 × 2 个程序，每次上限 600 秒）；真模型版 A1 里内联的检查脚本没对真实输出跑过 | 照写的；要花模型钱的作业由仓库变量 `NIGHTLY_LIVE` 挡着，默认不跑 | owner 批准花钱后手动触发一次 `nightly`，看三个作业 | `P1-X12`；门槛 G1 之前 |
| 5.30 | `ubuntu-24.04` 的 runner 镜像带 `python3` 和 `timeout`（照镜像清单，没在真的 runner 上看过） | 照写的 | 看 `nightly` 和 `model` 作业 | `P0-G01`、`P1-X12` |

## 6 执行流程（pi、gh、Cubic；原 Bugbot 假设已作废 2026-12-27） {#lane}

出处：`docs/05-runbook.md` 第 10 节；6.10、6.28 另有 GitHub 文档和 gh 源码的出处，写在各自那一行。6.8、6.9、6.11、6.12、6.27 原来是 merge queue 的未核实项，不用 merge queue 以后删了，编号不再用。

| 编号 | 是什么 | 现在按什么做 | 怎么核实 | 在哪一步或哪张卡核实 |
|---|---|---|---|---|
| 6.1 | pi 的开关：对过 0.85.1 和 1.9.0 的文档，没真跑过一次 pi 会话 | 照 `docs/05-runbook.md` 3.3 的表 | 用一张内核卡试跑 | 试跑时（第 2 节 2.9） |
| 6.2 | `--session-id` 加 `--session-dir`：同名再跑是不是接着同一个会话 | 照两个版本的文档 | 看 `<会话目录>/pi` 下是不是只有一个 `red` 会话文件 | 试跑时 |
| 6.3 | `@<绝对路径>` 附件（文档说按当前目录解析） | 用绝对路径 | 试跑 | 试跑时 |
| 6.4 | pi 的退出码（1.9.0 说 JSON 模式下回答失败不会让退出码非 0） | 不作判据，只看测试和 `git diff --name-only` | 不需要核 | 不核 |
| 6.5 | `PI_TELEMETRY=0` 在 1.9.0 是否还有效 | 同时设 `PI_OFFLINE=1` | 不影响流程 | 不核 |
| 6.6 | `gh pr checks --required --json name,bucket`；需要的 gh 最低版本 | 照官方手册 | Phase 0 在 owner 的 Mac 上第一次用时看 | `P0-G02` |
| 6.7 | `gh run list --commit`、`gh run view --log-failed` | 照官方手册 | Phase 0 在 owner 的 Mac 上第一次用时看 | Phase 0 第一次 CI 红 |
| 6.10 | merge queue、分支保护在哪些仓库里有 | 已核实（GitHub 文档的原文）：merge queue 只在组织名下的公开仓库、Enterprise Cloud 的组织的私有仓库里有；分支保护在公开仓库（Free 也有）和 Pro、Team、Enterprise 的私有仓库里有，Free 的私有仓库没有。所以不用 merge queue（仓库在个人名下），私有的 Free 仓库不支持（`docs/05-runbook.md` 1.1） | 已核实，出处：`https://raw.githubusercontent.com/github/docs/main/data/reusables/gated-features/merge-queue.md`、`https://raw.githubusercontent.com/github/docs/main/data/reusables/gated-features/protected-branches.md` | 不用再核 |
| 6.13（作废 2026-12-27） | Bugbot 的检查项名 `Cursor Bugbot`（只来自 Bugbot 文档） | 照这个名字等 | 跑 `docs/05-runbook.md` 第 4 节的命令 | 第一张卡的 PR |
| 6.14（作废 2026-12-27） | Bugbot 审查的 `commit_id`、行内评论的 `original_commit_id` 等于它看的那一版 | 推断 | 跑 `docs/05-runbook.md` 第 4 节的命令 | 第一张卡的 PR |
| 6.15（作废 2026-12-27） | Bugbot 的增量审查会不会对没修好的旧问题再评一次；修好后会不会自动标成已解决 | 不依赖这两点 | 故意不修一条，看下一版 | 试跑时 |
| 6.16（作废 2026-12-27） | 机器账号开的 PR 算不算“机器人作者的 PR”（Bugbot 对这类 PR 有每团队的次数上限，数字没写） | 照普通 PR 算 | 看 Cursor 控制台的用量 | 第一周 |
| 6.17（作废 2026-12-27） | Bugbot 的价格、PR 大小上限的数字 | 不知道 | owner 看 Cursor 的定价页 | Phase 1 第一条跑道开跑前（`docs/05-runbook.md` 1.1 第 11 项） |
| 6.18 | “需要 Code Owners 批准”在批准数为 0 时的行为 | 照 `docs/05-runbook.md` 1.1 设 | 试一个改了 `tests/data/` 的 PR | 第一个改 `tests/data/` 的 PR（按现在的卡是 `P2-G01`：`tests/data/` 冻结，Phase 1 的卡不改它，Phase 0 里 P0-G05 之后也没有 PR 改它） |
| 6.19 | 机器账号细粒度令牌的权限够不够（加标签、合并、推工作流文件、重跑失败的作业） | 照 `docs/05-runbook.md` 1.1 给 | 看有没有 403；重跑失败的作业看不到 403（`lane.sh` 不留它的输出），main 第一次红时看那遍运行有没有第 2 次尝试 | 第一张卡；重跑等 main 第一次红 |
| 6.20 | `gh pr ready --undo`（把 PR 转回草稿）要看账户的套餐 | 不支持时 `lane.sh` 忽略这一步的失败，只加 `blocked` 标签 | 看第一次标 `blocked` | 第一次标 `blocked` 时 |
| 6.21 | 执行机的规模（估计） | 一台机最多 8 条跑道 | 先开 2 条跑道看内存和磁盘 | 执行机装好后 |
| 6.22 | 已定：`tools/lane.sh` 已定：跑过，合了 200 个 PR；做过 `bash -n`、shellcheck，第 1、3、5、7、8、9 步的主要分支由 CI 的 `plan` 作业跑 `bash tools/lane_sim/run.sh` 覆盖（`tools/selftest.sh` 调它；24 个场景，假的 `gh`、`pi`、`cargo`） | 照写的 | 用一张 S 号的 cheap 卡试跑 | 执行机装好后 |
| 6.23 | `tools/plan.py slice`：六个 PR 的切法在本机模拟过（2026-12-13）：空目录里依次切六张卡，切完和交付目录 `diff -r` 没有差异；前五棵中间树各编过（只编译），都是 0 个错误、0 条警告（`docs/06-topology.md` 4.1）。中间树上没运行过测试；CI 上没跑过 | 照 `docs/05-runbook.md` 8.1 | 开 `P0-G01` 之前再切一遍，和交付目录 `diff -rq`，应当没有输出；六个骨架 PR 的 CI 各自全绿 | `P0-G01` 之前 |
| 6.24 | `tools/plan.py` 在 Python 3.9 上能不能跑（只按 3.9 的语法解析过） | `docs/05-runbook.md` 1.3 要求 3.9 以上 | 执行机上用它装的 python3 跑 `plan.py check` | 执行机装好后 |
| 6.25 | CI 的作业名、clippy 和 fmt 的确切写法和 `docs/05-runbook.md` 1.1、`LANE_FMT_CMD`、`LANE_CLIPPY_CMD` 一致 | 以 `docs/04-spec/16-ci-and-gates.md#ci` 为准 | 对一遍 | `P0-G01` |
| 6.26 | 对 pi 的成绩表两边的思考档是不是一样：openagent 在 Phase 1 不发思考参数（用厂商的默认），`evals/run.sh` 也没给 pi 传思考档，pi 用它自己的默认 | 先照默认跑 | 第一次跑成绩表时把 pi 实际用的档打出来；不一样就给 pi 传一个和厂商默认相同的档再比 | `P1-X13`（门槛 G1 第 5 条） |
| 6.28 | 已定：乐观合并（PR 的 CI 全绿就 `gh pr merge --squash --match-head-commit`，失败后查 `mergeable`；合并后 `push` 到 `main` 的 CI 兜底，main 红了跑道第 1 步不开工、第 7、9 步等它修好）整条路跑过，合了 200 个 PR；`gh pr merge` 的 `--squash`、`--match-head-commit` 对着 gh 的源码核过，出处 `https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/pr/merge/merge.go`；各条分支只在本机用 `tools/lane_sim/run.sh` 走过 | 照 `docs/05-runbook.md` 第 5 节 | 看第一张卡合并 | 第一张卡合并时 |

## 7 写 spec 和任务卡时没跑过的（已定：一期 147 张卡都做完，CI 全绿） {#authoring}

| 编号 | 是什么 | 现在按什么做 | 怎么核实 | 在哪一步或哪张卡核实 |
|---|---|---|---|---|
| 7.1 | 任务卡里写的测试写法没编译过（骨架编过，见第 1 节；卡里的测试由红那一步写成文件） | 照卡写 | 红那一步 `cargo test --no-run` 必须编过 | 各卡的红 |
| 7.2 | 运行时卡里用到的内核行为是对着 `02-kernel-rules.md` 的文字推的，没对参考模型或向量跑过：普通对话的事件序列、工具一波的事件、`Cancel{Now}` 之后 `ModelFailed` 被拒成 `Stale`、T7 在停下时记 `Unknown`、`Recover` 的输出、`Ended` 时三个输入都被拒 | 照文字 | 以参考模型和向量为准（`docs/04-spec/00-readme.md` 第 4 节）；对不上就停下上报 | `P1-R01` 到 `P1-R11` 的红 |
| 7.3 | 运行时测试件自检的断言只抽查过几条文字和文档注释一致，没有逐条比对全部测试 | 自检已跑过、全部通过（第 1 节） | 逐条对 | 改测试件的主干卡 |
| 7.4 | `docs/04-spec/` 里 include 展开的代码要在集成时刷新；写 spec 时多份文件的 `spec_include.py --check` 报过期 | 展开由骨架卡和主干卡做 | CI 的 `docs` 作业 | 各 spec 所在的骨架 PR |
| 7.5 | `python3 -I tools/plan.py card` 在全局检查不过时拒绝出卡；写卡时绕过全局检查单独出过卡 | 卡全部写完后全局检查要过 | `python3 -I tools/plan.py check` 0 个问题 | `P0-G05` |
| 7.6 | 13 张集成卡（`P1-X01` 到 `P1-X13`）的期望值是照 spec 和骨架源码推的，另请两个人独立各推过一遍；没编译过、没跑过。`evals/basic` 的 20 道题只在本机用假的工作目录模拟过检查脚本 | 照卡写 | 各卡的测试第一次在 CI 上跑；不绿先看是不是期望值写错了，改期望值要走主干卡 | 各集成卡；`P1-X13` 收门 |

## 8 已核实、不再列的 {#verified}

只列名字，详细出处在各自 spec 的正文：
- 模型接入：Anthropic 输入本身超窗的 400 文案 `prompt is too long`；DeepSeek 一次回答能带多个工具调用（“one or more tools”）；DeepSeek `finish_reason = "aborted"` 是生成被打断（改报 `Overloaded`）；OpenAI 用过错误词 `rate_limit_exceeded`；Anthropic 的 `tool_choice.disable_parallel_tool_use`；Anthropic `tool_use.id` 的字符要求；两家 SDK 都先读 `retry-after-ms`；`x-api-key` 的出处页；Anthropic SDK 的流空闲 300 秒常量。
- 平台：MCP 握手退回的规则和官方 2026-07-28 版一致；`File::lock` 从 1.89 起稳定、Windows 上是强制锁；`std::env::home_dir` 没有弃用、Windows 上读 `USERPROFILE`；`Command` 不认 `PATHEXT`，`.cmd`、`.bat` 经 `cmd.exe` 安全转义；Git 的 `bin\bash.exe` 是对的入口；Claude Code 和 pi 在 Windows 上也找 Git Bash；Windows 上 aws-lc 用 cc 构建、不要 CMake；dist 生成的安装器下不了私有仓库的发布包。
