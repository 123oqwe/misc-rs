# 01 附：扩展点总表

> 怎么来的：用脚本扫了 `origin/main` 的 908cd14，把四个包里每个 `enum`、每个 `trait`、每个写死的常量都列出来，再逐个判断“以后想加东西，会不会卡在这里”。文件路径省了 `crates/<包>/src/` 前缀，K、R、S、C 分别是 `agent-kernel`、`agent-runtime`、`agent-std`、`agent-cli`。
> “谁做”一栏的字母见《共同约定》第 4 节。

## 0 结论

1. 一期**接口层是开放的**：模型、工具、扩展、环境、存储、压缩器六个接口都能换实现。
2. 卡住人的是**接线处写死**：名单写在命令行里、只认环境变量的密钥、只收两个路径的环境工厂。这类有 17 处，1.5 全部打开。
3. 内核的 11 种事件、来源、停法、钩子点是**故意关死的**，1.5 不打开。每一处都有绕过的正路。
4. 1.5 另外新开 21 个扩展点，全在内核和运行时之外。
5. **每个口子都有人站在外面真加过一遍**：第 5 节的表写着哪批开、自带的第一个是谁、哪条用例证明。表由脚本生成，用例改名、换批、删掉就红。
6. **口子先开，功能后做。** 每批第一张骨架卡开口子，自带的实现和别人写的走同一个登记口 `Extra`；每批收尾第 2 步就是演练，`crates/` 一个文件都不许动，过不了不往下走。

## 1 现在就开着的：照着加，不改核心

| 扩展点 | 在哪 | 怎么加 | 1.5 用它加什么 | 谁做 |
|---|---|---|---|---|
| 模型协议 `Provider` | R `traits.rs:48`；登记在 S `registration.rs:39-45` | 不写 Rust：包里带一个小服务（`base.md` 第 9.8 节）；写 Rust：实现一个方法 `stream`，登记一个名字 | OpenAI Responses；不花钱的 `direct`（直接跑工具） | M、R |
| 模型条目 | `models.toml` | 加一段配置。地址、单价、窗口、能力都在里面 | 本地模型、兼容接口、向量和语音的条目 | M |
| 厂商的怪参数 | 条目里的 `options`，原样发出去（S `provider/anthropic.rs:34`、`openai_compat.rs:19` 只保留几个不许盖的键） | 写配置 | — | — |
| 工具 `Tool` | R `traits.rs:751` | 实现三个方法，登记名字 | 23 个新工具（《共同约定》第 11 节） | T、E、M |
| 扩展 `Extension` | R `traits.rs:783`，四个钩子点 | 实现要用的钩子 | 动作分级、标签、授权、刹车、脚本钩子 | P、L、B |
| 环境 `Env` | R `traits.rs:371`，七个方法 | 写一个环境文件（`box.md` 7.1）；或实现接口 | 系统沙箱、容器 | E |
| 存储 `Store` | R `traits.rs:575` | 实现接口，过 `store_suite` | 不加新实现，只加列表、删除、抹正文 | B |
| 压缩器 `Compactor` | R `traits.rs:901` | 实现接口 | 分段摘要 | M |
| 时钟、编号、密钥、诊断 | R `runtime.rs:37-63` 四个小接口 | 宿主传进来 | 换密钥来源、测试里换时钟 | B |
| 外部工具（MCP） | `[mcp.<名字>]` | 写配置 | 远程的、要登录的 | C |
| 技能、提示词、权限档、`AGENTS.md` | 文件 | 放文件 | 角色、命令、流程、能力包 | B、W |
| 扩展自己的配置 | `[ext.<名字>]`，开放表 | 写配置 | 各扩展的开关 | — |
| 扩展自己的记录 | 事件 `Custom{owner, kind, data}` | 工具里 `emit` | 换模型、注入、花费、改名单都记成它 | B |
| 会话上的标签 | `SessionConfig.labels` | 开会话时带 | 任务号、步骤号、父会话 | R |

## 2 关着，1.5 打开的 17 处

| # | 现在写死成什么 | 在哪 | 打开成什么 | 谁做 |
|---|---|---|---|---|
| 1 | 工具只有四个，扩展只有四个 | C `open.rs:149-152,399-411`；`doctor_config.rs:174-179` | 默认名单放进库，配置、角色、能力包都能改 | B |
| 2 | 环境只有 `local`，存储只有 `jsonl`，角色和思考强度没有键 | C `open.rs:221,245,394,400`；`run.rs:193` | `[defaults]` 里都有键 | B |
| 3 | 装配（读配置、判可信、算只读目录）只在命令行包里 | C `open.rs:55-320` | 搬进 S `setup/`，谁都能用 | B |
| 4 | 密钥只能来自环境变量 | R `traits.rs:223` `KeyRef::Env` | 再加两种：只有你能读的文件；外部命令（能接系统钥匙串、1Password） | B |
| 5 | 环境工厂只收两个路径 | R `traits.rs:400-402` | 收一份 `EnvSpec`：可写、网络、限额、镜像、准备命令、密钥引用 | E、B |
| 6 | 配置层只有三层，没有能力包 | R `registry.rs:134` `Layer` | 加 `Pack{name}` | B |
| 7 | 扩展和外部工具不受可见名单管 | R `assemble.rs:173-197` | 所有来源过同一张表 | B |
| 8 | 重开会话只能换模型 | R `runtime.rs:549-566` | 工具、扩展、环境、强度、角色、权限档都能换 | B |
| 9 | 钩子看不到要发的内容，不能留记录，注入不带来源 | R `traits.rs:955-965` | 能看、能记、注入必须带来源 | B |
| 10 | 只有压缩器能调模型 | R `traits.rs:932-1000` | 工具、扩展、宿主共用一个口子 | B |
| 11 | 落盘前的钩子只看两种来源 | R `traits.rs:873` `ContentSource` | 加思考、压缩摘要、扩展记录三种 | B |
| 12 | 外部工具的进程每个会话各起一套，坏一个全打不开 | S `ext/mcp/mod.rs:53-57` | 共用连接池，能标“可选” | C |
| 13 | 主提示词固定叫 `system`，偏编程 | R `assemble.rs:208-213`；S `prompts/system.md` | 角色和岗位能换主提示词，内置通用版 | B |
| 14 | 命令行子命令只有三个 | C `args.rs:98` `Sub` | 每组命令一个文件，互不影响 | 各领域 |
| 15 | 说明文件只认三个名字、32 KB | S `ext/instructions.rs:8-14` | 照旧；子目录里的按需加载归 `CTX` | M |
| 16 | 四种步骤选择都没有：模型、工具、角色、环境都是开会话那一刻定死 | — | 模型、岗位、渠道走 `agent-flow/choose`；角色、环境、工具由 `App::plan` 逐层取，都记下理由（F-103） | M |
| 17 | 计划工具只认 0 到 3 期 | `tools/plan.py:35,40` 等 | 认 1.5 和批次 | D |

## 3 关着，1.5 也不打开的

打开它们要改内核、参考模型和旧日志。每一处都有别的路，所以不值得。

| 关死的集合 | 在哪 | 想加东西走哪条路 |
|---|---|---|
| 11 种事件 | K `event.rs:26` | 会话里的用 `Custom`；任务、图、等待、花费记在运行器自己的事件里 |
| 五种来源（用户、别的会话、触发器、外部、扩展） | K `event.rs:168` | 够用：手机消息 = 用户，回调 = 外部，定时 = 触发器，别的 agent = 别的会话。从哪个渠道来写进标签 `via:` |
| 会话的停法：暂停、到预算、被打断、等批准 | K `event.rs:246`、`state.rs:98-141` | 等人回答、等回调、等时间，都是**任务**在等，会话正常结束这一轮 |
| 两种预算：步数、花费 | K `event.rs:280` | 时长、token、任务树总额在运行器里管；到了就停会话 |
| 四个钩子点 | R `traits.rs:783` | 执行前再查一遍复用第二个钩子（ACT-03）；外部脚本挂在这四个点上 |
| 工具副作用四类（只读、改本地、跑命令、对外） | K `input.rs:250` | 细分（发消息、花钱、发布、删）由扩展 `actions` 分，不进内核 |
| 并行三类（共享、按键、独占） | K `input.rs:236` | 跨会话的资源冲突由 `agent-flow/claims` 管 |
| 失败八类 | K `event.rs:306` | 运行器用自己的 16 种失败，把这八类归进去 |
| 工具结果五种状态 | K `event.rs:230` | “结果不明”已经有了，够用 |
| 命令行退出码八个 | C `exit.rs:7` | 含义不改；机器要细分就读 `--json` |
| 思考强度六档（1.5 加了 `XHigh`、`Max`，M-59） | R `traits.rs:178` `Effort` | 厂商再多出来的写进条目的 `options`；还不够时在 R 里加一个变体，不动内核 |
| 13 张名字表 | R `registry.rs:158`、S `config/` | 运行器自己的四个接口另有登记处，不进这 13 张 |

## 4 1.5 新开的 21 个

| 扩展点 | 加一个要做什么 | 不用改什么 | 怎么保证加的东西靠谱 | 谁做 |
|---|---|---|---|---|
| 执行方式 `Executor` | 实现启动、纠偏、停、收结果；会说 ACP 的外部 agent 写一个文件就行 | 图、预算、验收 | 契约测试：不能取消、不能记账的不许接受限写任务 | R、C |
| 验收器 `Verifier`，或一条命令 | 写一个函数，或写一条能跑的命令 | 循环、返工 | 必须带一份“应该不通过”的样本 | V |
| 渠道 `Channel` | 实现发、收、配对；只会推消息的平台再实现 `hook` | 待办、通知规则 | 契约测试：重复、乱序、断线 | C |
| 外部数据源 | 连接文件里写清怎么拉、按什么对账、怎么查回执、怎么问版本 | 触发、等待、外部动作账本 | 重复、提前到、重启后不丢 | C、W |
| 资料来源 `FindSource` | Rust 登记一个；或配置里写一个小程序；或连接文件里加一段 `[find]` | 切词、索引、合并、谁能看、`lookup` 工具 | 每一路过同一套十二条公共测试；一路慢、一路坏不拖住别的；换掉自带的记忆查找写一行 `replaces` | K |
| 外面的事件 | 往 `/hook/<名字>` 投，写一条规则；有六种验签，第六种 `hmac` 的头名自己填 | 任何代码 | 先存再回，重复的只算一次 | W、S |
| 步骤种类 | 包里写一个 `[[tool]]`，图里用 `tool` 步骤，不叫模型；自己编程序的人还能登记 `ext:<名字>` | `agent-flow` 一行不动 | 未知步骤在发布前就拒绝 | F、T、R |
| 流程文件 | 写一个 TOML 或 JSON | 任何代码 | 发布前检查：无环、有终止、有验收 | W |
| 角色 | 写一个 `.md` | 任何代码 | 改角色文件不能给自己加权限 | B、A |
| 岗位、团队 | 一条命令，或一个文件 | 任何代码 | 权限不能超过创建它的人 | A |
| 斜杠命令 | 写一个 `.md`；MCP 服务给的提示模板也算 | 任何代码 | 只带文字，不能带权限、不能执行脚本 | B、C |
| 能力包 | 一个目录加 `pack.toml`；`pack new` 抄一份样板 | 主程序不用重新编译 | 有系统隔离时，它的程序只拿到清单写明的（没有隔离、放手档、你点过头在隔离外跑的管不住，装的时候写明）；没点头的本事不生效；`pack check --run` 跑公共测试；坏包只停它自己 | B |
| 包带的常驻服务 | `[serve.<名>]` 写一条命令，说现成的 HTTP 接口 | 模型协议、渠道 | 起不来照重试、换备用；关在自己一间，闲了就停 | B |
| 能力包的数据区 | 键和值，带版本号；大文件放 `${DATA}` | 数据库的表 | 数据的样子要变就换键名，旧版包照读旧的 | R |
| 外部脚本钩子 | `[[hook]]` 写一条命令 | — | 出错只拦这一次，有时限；`pack check --run` 自测 | B |
| 上下文做法 | `[context] engine` 写一条命令，或一个包名：换材料的挑选和排序；压缩也要换，再加一行 `compactor = "command"` | 任何代码 | 必须带的材料它拿不掉；出错这一次用自带的 | M |
| 自己写的工具 `make_tool` | agent 写一个脚本，当场试跑、当场用 | — | 在隔离里跑，默认只在这个任务里有效 | T |
| 连接 | `connections/<名字>.toml` | — | `connect test` | C |
| 向量、语音、图像 | `models.toml` 里配条目 | — | 向量没配，用自带的本机小模型；语音、图像没配，照实说缺什么 | M |
| 远程机器 | `[remote.<名字>]` 一行 ssh；ssh 不进去的，让它自己连出来：`openagent node`，或照 `docs/protocol/node.md` 用什么语言都行 | — | 连不上算“离线”，不算失败；自己写的设备端过一遍 `run_node_suite` | C |
| 界面 | 用 `agent-client` 的 `Control`，或直接调本地接口 | 服务端一行不动 | 断线重连后不重不漏 | R、S |

对照：ChatGPT 正式版里的“扩展指南”有 8 行（模型和协议、工具和技能、角色和团队、循环和外部 agent、动态流程、回调和外部来源、记忆和上下文、界面和设备），上面都有。检索有 `FindSource`：批 2A 有文件夹、项目文档两路，2B 加连着的服务和你写的小程序，批 4 加记忆、旧对话、读过的网页。拼材料和压缩只能有一个说了算，仍是 `[context] engine` 和 `Compactor`；记忆怎么存先只有一种，等出现第二种真实的记忆后端再开（ADR-0012 的加表门槛）。

## 5 站在外面真加过一遍的证明

这张表就是可扩展性的验收标准。**怎么算过**：① 每个口子至少有一条从外面加的用例；② 演练五张卡（P15-X27、B29、X28、X29、X30）只用公开接口和文件，`crates/` 不动；③ 十种 Rust 接口各有一套公共测试，别人写的实现能拿去自测；④ 《怎么自己加东西》里的代码就是演练真跑的那些文件。哪几节、谁写，都数下面这张表的最后一列：不写 Rust 就加得上的（靠“放一个文件”“一条命令”“另一个进程”），每一行都要有一节，由那一列的卡写，两张卡的各写自己加的那种；只能写 Rust 的，演练卡真加过的才有一节。少一节、多一节都红，点名是哪个口子。理由：原来只数演练卡证明过的，别的卡证明的（外面的命令行程序、一个文件的环境、包带的常驻服务……）没人写，检查还是绿的。节名就是“口子”那一格，写三样：放哪个文件、最少写几行、怎么看它生效没有。代码块第一行是 `# file: <路径>`（JSON 写成 `// file: <路径>`），只贴一段的写 `# file: <路径> (part)`：整份的逐字节相同；一段的，必须是那个文件里连着的几行，一行都不许改。不是演练卡证明的那几节，代码块指到证明它的那条用例真跑的样例，也放在 `tests/data/drill/` 下。`guide_shows_exactly_what_ran` 就照这几句查。

`P15-X27` 这样的编号是任务卡，后面是用例名。

<!-- 口子表：开始，随卡受审，按《06》第 10 节校验 -->
| 口子 | 靠什么加 | 哪批开 | 自带的第一个 | 证明它的用例 | 公共测试 | 说明书里谁写 |
|---|---|---|---|---|---|---|
| 模型协议 `Provider` | 写 Rust，自己编 | 1 | `anthropic`、`openai_compat`（一期就有）；2B 加 `openai_responses` | P15-X27 `nine_doors_are_listed_with_their_owner`；P15-X27 `public_suites_run_from_outside` | P15-D25 `defaults_pass_all_four` | P15-X27 |
| 模型条目 | 放一个文件 | 1 | 自带的模型表 | P15-X27 `new_model_is_one_entry`；P15-M18 `new_vendor_by_config_only` | — | P15-X27 |
| 厂商的怪参数 | 放一个文件 | 2B | OpenRouter 的写法 | P15-M18 `router_options_are_passed_and_no_model_list` | — | P15-X28 |
| 工具 `Tool` | 写 Rust，自己编 | 1 | `read` `write` `edit` `bash`（一期就有） | P15-X27 `same_tool_works_in_chat_and_in_a_task` | P15-D25 `defaults_pass_all_four` | P15-X27 |
| 扩展 `Extension` | 写 Rust，自己编 | 1 | `permissions`（一期就有） | P15-X27 `same_tool_works_in_chat_and_in_a_task` | P15-D25 `defaults_pass_all_four` | P15-X27 |
| 环境 `Env` | 写 Rust，自己编 | 1 | `local`（一期就有）；批 1 加 `sandbox`、`container` | P15-X27 `own_env_store_compactor_are_really_used` | P15-D30 `every_builtin_env_passes` | P15-X27 |
| 环境，不写 Rust | 放一个文件 | 2B | 没有自带的，样例里一份 `docker exec` | P15-E37 `two_line_file_is_enough`；P15-E37 `os_docker_exec_prefix_works` | P15-E37 `file_env_passes_the_env_suite` | P15-X28 |
| 外面的命令行程序 | 放一个文件；或一条命令 | 2A | `@playwright/cli` | P15-B29 `program_from_one_declaration`；P15-B45 `known_program_gets_its_declaration` | — | P15-B29 |
| 存储 `Store` | 写 Rust，自己编 | 1 | `jsonl`（一期就有） | P15-X27 `own_env_store_compactor_are_really_used` | P15-D30 `store_suite_now_covers_delete_and_erase` | P15-X27 |
| 压缩器 `Compactor` | 写 Rust，自己编；或一条命令 | 1 | `summary`；2B 加 `command` | P15-X27 `own_env_store_compactor_are_really_used`；P15-X28 `own_compact_and_context_commands_are_used` | P15-M32 `command_compactor_passes_the_contract` | P15-X27、P15-X28 |
| 时钟、编号、密钥、诊断 | 写 Rust，自己编 | 1 | 本机时钟、随机编号、文件里的密钥 | P15-X27 `embeds_in_somebody_elses_program` | — | P15-X27 |
| 密钥来源 | 放一个文件；或一条命令 | 1 | 环境变量、只有你能读的文件、外部命令 | P15-B15 `three_sources` | — | P15-X27 |
| 外部工具（MCP） | 另一个进程 | 2A | 一期就能接本机的；2A 加远程的、要登录的 | P15-B29 `own_mcp_server_from_config` | — | P15-B29 |
| 技能、提示词、权限档、`AGENTS.md` | 放一个文件 | 1 | 三档预设、自带提示词 | P15-X27 `files_only_pack_needs_no_rebuild`；P15-B24 `subdir_agents_md_loaded_once` | — | P15-X27 |
| 斜杠命令 | 放一个文件 | 2A | 演练包里的 `/hello` | P15-X28 `pack_command_works_in_the_chat`；P15-B28 `slash_table` | — | P15-X28 |
| 扩展自己的配置 | 放一个文件 | 1 | `[ext.breaker]` | P15-X27 `same_tool_works_in_chat_and_in_a_task`；P15-L01 `process_task_agent_and_listed_tools_are_not_counted` | — | P15-X27 |
| 扩展自己的记录 | 写 Rust，自己编 | 1 | `actions` 记的结论 | P15-D25 `extension_state_survives_reopen` | — | — |
| 会话上的标签 | 写 Rust，自己编 | 1 | `root:` `cap:` | P15-P05 `strictest_of_all_caps`；P15-P04 `child_session_uses_parent_grant` | — | — |
| 执行方式 `Executor` | 写 Rust，自己编；外部 agent 放一个文件 | 1 | `session`、`direct`；批 3 加 `claude`、`codex`、ACP | P15-X27 `ext_step_and_own_verifier_run_in_a_graph`；P15-X29 `acp_agent_from_one_file`；P15-X29 `executor_that_cannot_stop_is_refused_for_writes` | P15-D26 `both_builtin_executors_pass` | P15-X27、P15-X29 |
| 验收器 `Verifier`，或一条命令 | 一条命令；或写 Rust，自己编 | 1 | `command` | P15-X27 `ext_step_and_own_verifier_run_in_a_graph`；P15-V02 `pack_check_by_name` | P15-V03 `suite_passes_the_builtin_checkers`；P15-V02 `command_and_pack_pass_the_verifier_suite` | P15-X27 |
| 渠道 `Channel` | 另一个进程；或写 Rust，自己编 | 4 | Telegram；飞书、企业微信、Slack、Discord 可选 | P15-X30 `channel_from_a_script_needs_no_rebuild`；P15-X30 `own_channel_receives_and_answers`；P15-X30 `platform_that_calls_us_back_works` | P15-C39 `script_channel_passes_the_channel_suite` | P15-X30 |
| 外部数据源 | 放一个文件 | 2A | Google 网盘 | P15-B29 `connection_file_is_enough`；P15-C10 `every_template_lists`；P15-C09 `three_pages_then_new_start`；P15-C09 `a_script_can_be_pulled_like_an_api` | — | P15-B29 |
| 资料来源 `FindSource` | 写 Rust，自己编；或一条命令；连接 放一个文件 | 2A | 你指的文件夹、项目文档；2B 加小程序和连着的服务，批 4 加记忆、旧对话、网页 | P15-K02 `source_that_only_searches_is_enough`；P15-K11 `program_source_answers_the_same_questions`；P15-K11 `empty_find_table_fits_search_and_fetch` | P15-K02 `every_source_passes_the_same_suite` | P15-X28 |
| 外面的事件 | 放一个文件 | 3 | `POST /hook/<名字>` | P15-X29 `shop_sends_an_event_and_a_flow_starts`；P15-W09 `five_known_signatures_pass`；P15-W09 `hmac_with_a_header_you_name` | — | P15-X29 |
| 步骤种类 | 放一个文件；`ext` 要写 Rust，自己编 | 1 | 包里的 `[[tool]]` 加 `tool` 步骤 | P15-X27 `files_only_pack_needs_no_rebuild`；P15-X27 `ext_step_and_own_verifier_run_in_a_graph` | — | P15-X27 |
| 流程文件 | 放一个文件 | 2B | 三份样例；批 3 加模板库 | P15-X28 `flow_from_a_file_runs`；P15-W03 `three_examples_compile` | — | P15-X28 |
| 角色 | 放一个文件 | 1 | 自带七个 | P15-X27 `files_only_pack_needs_no_rebuild` | — | P15-X27 |
| 岗位、团队 | 放一个文件 | 2B | 没有自带的，样例里两份 | P15-X28 `team_from_two_files_hands_over`；P15-X28 `each_step_picks_its_own_model` | — | P15-X28 |
| 能力包 | 放一个文件 | 1 | 演练用的那份；2A 加五个官方包 | P15-X27 `files_only_pack_needs_no_rebuild`；P15-B29 `foreign_plugin_comes_in` | — | P15-B29、P15-X27 |
| 包带的常驻服务 | 放一个文件 | 2B | 样板里的假模型服务 | P15-B51 `service_starts_once_and_stops_when_idle`；P15-B52 `every_kind_passes_its_own_check` | P15-B52 `model_service_is_asked_a_real_question` | P15-X28 |
| 记忆的种类和关系 | 放一个文件 | 4 | 自带十种、六种关系 | P15-N27 `pack_kind_is_saved_changed_and_forgotten`；P15-N06 `my_own_kind_from_config` | — | P15-X30 |
| 能力包的数据区 | 放一个文件 | 2A | 规则自己的记事本 | P15-R26 `versions_count_up_and_guard_writes`；P15-R26 `old_key_still_serves_the_old_version` | — | P15-X28 |
| 外部脚本钩子 | 一条命令 | 2A | 没有自带的，样例里一个 | P15-B29 `script_hook_from_outside` | — | P15-B29 |
| 挑法：模型、做法、工具 | 一条命令 | 2A | 2A 先开工具这一种；2B 开模型、做法和包带的，自带四种策略 | P15-X28 `own_chooser_is_used`；P15-T06 `own_chooser_ranks_the_tools`；P15-M23 `own_chooser_orders_the_candidates` | — | P15-X28 |
| 名额、预算、禁令 | 放一个文件 | 2B | `[run]`、`[budget]` 的默认值，三档预设 | P15-X28 `pack_brings_its_own_lanes_budget_and_bans`；P15-L17 `a_limit_on_a_role_stops_that_role`；P15-P05 `never_label_denies_only_that_class` | — | P15-X28 |
| 上下文做法 | 一条命令 | 2B | `builtin` | P15-X28 `own_compact_and_context_commands_are_used`；P15-X28 `broken_script_does_not_stop_work` | — | P15-X28 |
| 自己写的工具 `make_tool` | 放一个文件 | 2B | agent 当场写的那个 | P15-T26 `write_try_use_in_same_task`；P15-T27 `keep_then_new_task_same_project` | — | P15-X28 |
| 连接 | 放一个文件，自己测再加一份样本 | 2A | 十一份模板 | P15-B29 `connection_file_is_enough`；P15-C10 `every_template_lists`；P15-T40 `a_new_connector_needs_only_two_files` | P15-T40 `nine_services_pass_the_connector_suite` | P15-B29 |
| 向量、语音、图像 | 放一个文件 | 4 | 向量自带本机小模型；语音、图像没有默认的，配了才有 | P15-X30 `own_picture_model_is_one_entry` | — | P15-X30 |
| 远程机器 | 放一个文件；或另一个进程 | 3 | 另一台机器上的 `openagent`；`openagent node` | P15-X29 `remote_machine_from_one_line`；P15-C47 `new_tool_needs_no_change_here` | P15-C47 `sample_device_passes_the_suite` | P15-X29 |
| 界面 | 另一个进程 | 4 | 网页控制台、命令行 | P15-X30 `small_ui_lists_answers_and_stops`；P15-X30 `old_clients_still_understood` | — | P15-X30 |
<!-- 口子表：结束 -->

### 做不到时怎么办

| 演练卡住的样子 | 说明什么 | 怎么改 |
|---|---|---|
| 要改 `crates/` 里的文件才加得上 | 这个口子没开对 | 停下来改《共同约定》和设计，给接口加带默认实现的方法，或给 `Extra` 加一个方法；不许在演练里绕 |
| 加得上，公共测试过不了 | 接口的规矩没写清，或者测试只认自带的 | 把规矩写进接口的说明，测试改成只看 `caps` 里说的 |
| 加得上，改一次配置或重启以后没了 | 登记只做了一次 | 照 `doors_survive_a_config_change` 查：每次重建都要从头登记 |
| 二期、三期要的东西一种口子都套不上 | 真漏了 | 记进这张表，开新口子要先有两个真实的实现（ADR-0012 的门槛） |

## 6 二期、三期会用到哪些

| 以后要做的 | 只用上面这些就够 |
|---|---|
| 软件工厂 | 能力包（角色、流程、验收命令、`tool` 步骤、数据区）、连接（代码托管的回调）、`Control` |
| 个人助手 Anchor | 岗位、记忆、`Channel`、`Control`、宿主自己的 `Extension` 和密钥来源 |
| 都不需要 | 改内核、改运行时、改 `agent-flow` |

发现哪一样非改这三个包不可，就说明 1.5 漏了一个口子，记回这张表，不许在领域包里绕。

调度、预算、安全规矩怎么加，看《01》第 8 节那张表。

**已经按这个要求走过一遍**：把二期、三期可能要的 30 件事逐件对着设计走（`工作底稿/撑不撑得住/可扩展.md`）。第一遍 21 件不用动八个包，其中 14 件连重新编译都不用；有一处会逼着三期改核心（渠道、验收器没有登记口），另有 10 处小问题。口子已经改好，最后验收时换一个人再走一遍。

## 7 十二种选择各能换到什么程度

每一种都记着选了谁、为什么、没选谁（`flow.md` F-103）。换的是“怎么排先后”，最后点头的永远是核心：没权限、没钱、停用了的，排第一也不用。除记忆、渠道以外十种的理由由 P15-X44 `every_choice_left_a_reason` 守着，记忆、渠道两种在 P15-X46 `where_it_went_and_what_it_recalled_have_reasons_too`。

| 哪种 | 平常谁挑 | 挑法能不能换成自己的 | 不换挑法，能调什么 | 怎么加候选 | 核心最后把关什么 | 哪批 | 证明 |
|---|---|---|---|---|---|---|---|
| 模型 | `route.md` 2.1 的规则 | **能**：`[route] policy` 写 `command` 或包名（M-158） | 规则、权重、允许名单、备用、`[roles]` | `models.toml` 一段 | 七条硬条件先过（M-11）；你点了名的不问它；一次尝试里不变 | 点名批 1，挑法 2B | P15-M23 `own_chooser_orders_the_candidates` |
| 做法 | 任务照表（M-29）；对话里主模型自己定（M-28） | **能，只在够格的几种里排**；对话里不走这里 | `[route.way]`、`[[route.rules]] way` | 不能，就四种；别的画成流程 | 没权限、超预算的先去掉；要等的不问它；要审查的照问，那条 `review` 检查它去不掉 | 2B | P15-M21 `own_chooser_picks_the_way` |
| 工具 | 主模型自己挑；找工具时程序排 | **能换“找工具”的先后**；最后叫哪个还是模型定 | 各层 `tools` 的 `+` 和 `-` | `[[tool]]`、MCP、连接文件 | 停用的、写死拒绝的先去掉；每次叫都过闸门 | 2A | P15-T06 `own_chooser_ranks_the_tools` |
| 材料 | 自带的材料包 | **能整个换**：`[context] engine`（M-118） | 超时、要不要摘要 | 你的程序自己加 | 不许做的、要交什么那几段拿不掉；材料级别再过一遍（M-120） | 2B | P15-M32 `engine_cannot_drop_must` |
| 记忆 | 自带的查找 | **能换“找”**：`[find.source.<名>] replaces = ["memory"]`（`find.md` K-4）；不能换“存” | 带不带、检索用什么模型 | 多一路来源、多一种种类 | 谁看得到、什么级别再过一遍；你立的规矩、你改过的仍由自带的给 | 批 4 | P15-X46 `replaced_memory_is_asked_everywhere` |
| 流程 | 说得出名字就用它；相近的问一次小模型（M-162） | 不能：认错了会把别的流程原样跑一遍 | `--flow` 点名 | `flows/` 里放一个文件，或装包 | 发布前的检查、停用、参数格式 | 2B | P15-X28 `flow_from_a_file_runs` |
| 技能 | 点名的先；没点名模型看说明挑 | 不能：看说明挑，模型比程序准 | 步骤、角色写 `skills` 点名 | `SKILL.md` 或包 | 停用、缺依赖的不推荐；技能不带权限 | 2A | P15-T06 `named_skill_first` |
| agent | 点名，或 `auto` 照活和记录挑（`team.md` A-53、A-54） | 不能；前一步算出名字填进 `who.agent` 也行 | 谁能派给谁 | 一个岗位文件 | 停用、权限、今天的钱、不绕圈 | 2B | P15-A13 `auto_gives_the_task_to_the_post_and_says_why` |
| 环境 | 谁写了听谁的；写一串用第一个能用的 | 不能 | 各层 `env`、`preset` | `environments/` 里放一个文件 | 子 agent 不超过父；起不来不悄悄退回本机 | 批 1，文件 2B | P15-B11 `env_list_takes_first_usable` |
| 执行器 | 谁写了听谁的，没写就是自带的 | 不能，也不自动挑 | 步骤、岗位、角色、任务、流程里点名 | `executors/` 里放一个文件；`[remote.<名>]` | 停得住、限得住、报得出花费（`connect.md` C-56） | 批 1，外部的批 3 | P15-X29 `acp_agent_from_one_file` |
| 验收 | 你写的检查；没写照真发生的事加（`verify.md` V-16） | 不能换自动加的那张表；自己把 `checks` 写全就不靠它 | 每条必不必需、说不清怎么办、返工几轮 | 包里一条命令 | 写了不许做的一定补查；结论由运行器记 | 批 1，全表 2B | P15-V02 `pack_check_by_name` |
| 渠道 | 第一个写了的，只发一处（`connect.md` C-89） | 不能；流程写 `deliver.to` 点名 | 静默时段、哪种事发到哪 | 一个连 Gateway 的小程序 | 配过对的才发；私人的不进群；同一条不重发 | 批 4 | P15-C16 `flow_result_goes_where_the_flow_says` |

不给换的七种，理由归起来三类：环境、执行器、验收是“写了听谁的”，多一套挑法只会说不清听了谁的；流程、技能靠看说明认，认错的代价大，模型又比程序认得准；agent、渠道由程序照写死的规则排（`team.md` A-54、`connect.md` C-89），想自己定就点名，或者由前一步算出名字填进去。
