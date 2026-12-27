# Phase 3 的步骤表（第 16–23 步）

> 这是步骤级的先后表，不是任务卡。Phase 3 的任务卡到骨架卡 `P3-G01`（P3-0）时再出。P3-0 开工之前，架构师先复审 `docs/02-architecture.md` 第 13 节和 `docs/04-spec/15-phase3.md`（N134）。
> 依据：`docs/02-architecture.md` 第 13 节、第 14 节（步骤之间的依赖）、第 16 节（Phase 3 的步骤表）、第 17 节（文件）、第 20 节（O3、O4）。约定写在 `docs/04-spec/15-phase3.md`。
> 全部步骤都在门 G2 和骨架 PR `P3-G01` 合并之后开始。
> 版本号：Cargo 里的版本只在为了发版的 PR 里改。Phase 3 中途要发含 Phase 3 功能的版本用 `0.3.x`、tag `v0.3.x`，由发版的那个 PR（主干卡）改，不是 `P3-G01`；第 23 步过了，发版的 PR 把版本改成 `1.0.0`、打 `v1.0.0`。

## 步骤表

| 步 | 做什么 | 建哪些包或模块 | 依赖 | 能和谁并行 | 要 owner 先批钱或先定事 | 这一步查什么 |
|---|---|---|---|---|---|---|
| P3-0 | 骨架 PR（`P3-G01`，强模型）：加并钉死 Phase 3 的依赖（SQLite 的绑定、ed25519、zeroize、rmcp，版本这时定；第 22b、22c 步要的依赖不加）；4 个新包的 `Cargo.toml` 和根 `Cargo.toml` 的工作区成员；桩文件、模块声明、`register()` 条目，第 22b、22c 步的文件除外（`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs`，`agent-host` 的 `keys_attested.rs`（`AttestedKeys`），`agent-personal` 的 `provider/attested.rs`：P3-0 不建它们的桩，不写它们的模块声明、`register()` 条目和依赖）；改 Phase 1、2 的文件（`docs/04-spec/15-phase3.md#p3-overview` 里骨架 PR 那五条）：`Store::erase` 的默认实现连同 `EraseRequest`、`EraseReport`、`StoreError::Unsupported`，`KeyRef` 加 `Vault(String)`（`EnvSecrets::get` 遇到它回 `vault keys are only available in agentd`），`CompactCtx` 加 `labels`，命令行里“默认的工具清单、默认的扩展清单、角色换成名字”三样从 `open.rs` 挪进 `crates/agent-std/src/config/defaults.rs`（标 `[P3-0]`：真实现，冻结）；Phase 3 的测试资产；给 `ci.yml` 的 Windows 任务加 `--exclude`，跳过四个新包（四个新包只承诺 Linux，macOS 上能编、能跑测试，Windows 上不编） | `agent-host`（`lib.rs`、`main.rs`、`triggers/mod.rs`）、`agent-vault`（`lib.rs`）、`agent-personal`（`lib.rs`）、`agent-control`（`main.rs`）和标 `[P3-0→k]` 的桩（含 `agent-host` 的 `keys.rs` `[P3-0→16]`、`secrets.rs`（`VaultSecrets`）`[P3-0→20]`）；`agent-runtime`：`traits.rs`（`erase`、`KeyRef::Vault`、`CompactCtx.labels`）、`links.rs`（`EnvSecrets::get` 的新分支）；`agent-std`：`config/defaults.rs`（接收挪来的三样）；`agent-cli`：`open.rs` 改成调用 | 门 G2 | 无（它之后才并行） | 否 | 第 17 节里标 `[P3-0]`、`[P3-0→k]` 的文件都存在，`plan.py check` 通过（每个文件有且只有一张卡管）；标 `[22b]`、`[22c]` 的文件还不存在；Linux、macOS 上全工作区编过，Windows 上排除四个新包后编过；`cargo tree` 核对过 `agent-cli` 不依赖四个新包里的任何一个，最终的排除清单这时定；命令行的快照测试照样通过（三样挪进 agent-std 后行为不变）；主干上没有红的测试 |
| 16 | 宿主骨架、数据库存储、运行日志（只在本机、只记结构）、`docs/host.md`（含用 `socat` 之类直接连本机 socket 的例子）；钥匙先读本地文件；宿主的平台代码（socket 的权限和对端 uid、`RLIMIT_CORE`、`PR_SET_DUMPABLE`、钥匙文件的权限）；宿主命令 `Deliver`。远程命令行不在这一步（第 22a 步） | `agent-host`：`api.rs`、`sessions.rs`、`route.rs`、`keys.rs`（`KeyProvider` 和读本地文件的 `DevKeys`）、`log.rs`、`os.rs`、`tests/os_host.rs`；`agent-personal`：`store/db.rs`；`docs/host.md`。宿主建运行时先用 `EnvSecrets`，第 20 步换成 `VaultSecrets` | P3-0 | 无（它是第一步；P3-17 探路除外） | 否 | Phase 1 的 7 条验收经本机 socket 再过一遍（`acceptance_via_host.rs`、`api_e2e.rs`）；Store 套件对 db 跑过；`os_host.rs` 通过 |
| 17 | 定时（含 `schedule` 工具）、后台子会话（`agent` 工具的 `background` 参数；没配 `[ext.limits] daily_cost_micros` 不开；只许顶层会话开，子会话里带 `background = true` 的调用被拒；一个父会话没停稳的后台子会话最多 `max_concurrency` 个，花费另有一份和父会话一样大的上限，`docs/04-spec/15-phase3.md#background` 第 5 条）、每日上限（扩展 `limits`，`[ext.limits] daily_cost_micros`；和后台子会话放在同一步：开了后台子会话就有每日上限管）、长会话（驱动只在内存里留最后一次压缩边界之后的事件）、并发槽、看门、全部停下（标记在时 `agent` 调用也被拒）、开机恢复、`agentd` 的系统服务单元 | `agent-host`：`slots.rs`、`watchdog.rs`、`recover.rs`、`stop.rs`、`triggers/timer.rs`、`triggers/inbound.rs`；`agent-personal`：`tools/schedule.rs`、`ext/limits.rs`；`agent-std`：`tools/agent.rs`、`ext/agents.rs`（`background`，连同后台子会话的个数和花费，接口不变）；`agent-runtime`：`driver.rs`（内部改动，接口不变）；`agent-cli`：`open.rs`（建运行时时把 `background` 从 `RuntimeOptions.ext` 的 `agents` 表里去掉）；`agent-host` 建运行时的那一处把它设好（配了 `[ext.limits] daily_cost_micros` 是 `true`，没配是 `false`）；`infra/systemd/agentd.service` | 16 | 18、20、22a、22b | 否 | 没人连接时定时任务照常跑完（`always_on.rs`）；连着压缩三次之后，驱动内存里最早的一条事件的 seq 等于最后一次 `Compacted.upto + 1`，从 seq 1 订阅仍然补得出全部事件（`always_on.rs`）；全部停下后重启，没有东西自己跑起来（`stop_all.rs`）；标记设上时正在执行的调用跑完，对那个会话发 `Cancel{Now}` 立刻停（`stop_all.rs`）；标记在时 `agent` 调用被拒（`stop_all.rs`）；有结果不明的不自动续（`recover.rs`）；后台子会话（`always_on.rs`）：没配每日上限时带 `background = true` 的调用被拒，子会话里带 `background = true` 的调用被拒，没停稳的到了 `max_concurrency` 个再开被拒，停稳的实际花费挪进总数、新子会话的上限照公式算；三个会话同时花钱，合计不超上限（`[ext.limits] daily_cost_micros`） |
| 18 | 脱敏、记忆、个人版压缩、助手自己写 skill；存储加擦除和收回（连同调用留在 `Suspended{Approval}`、`Resumed` 里的拷贝：摘要换成占位话、去掉 `edited_args`）；运行时填来源标签（`ModelDone`、`Compaction`、`ToolResult` 的 `labels`）；`agent` 工具让标签跟着内容进出子会话；宿主命令 `Erase`（擦除前关会话，擦完再开）。做完能在自己机器上当常驻助手用 | `agent-personal`：`ext/memory.rs`、`ext/redact.rs`、`compact/personal.rs`、`agents/memory-keeper.md`、`prompts/personal.md`、`prompts/compact-personal.md`；`store/db.rs` 加擦除；`agent-runtime`：`effects/model.rs`、`effects/prepare.rs`、`effects/exec.rs`（填标签，连同它们的测试）；`agent-std`：`tools/agent.rs`（标签进出子会话，接口不变）；`agent-host`：`Erase` 命令 | 16、11（Phase 2 的子 agent 和角色） | 17、20、22a、22b | 记忆的相关度算法：开工前 owner 按 Anchor PRD 的记忆一节定 | 压缩后必须保留的项都在；删掉一个来源后，它的内容和转述都不再出现在请求里；擦除之后重新打开的会话，订阅从 seq 1 补发的内容里没有被擦的原文；擦除前后状态相同、视图里出现占位话、派生内容失效；擦掉一条带调用的助手消息后，对应的 `Suspended{Approval}` 摘要是占位话、`Resumed` 里没有那几个调用的 `edited_args`，状态和 `decide` 不变；子会话收到过某个来源的内容，按这个标签擦时，子会话里的原文和父会话里交回来的结果一起被擦（前台一例；后台一例，要第 17 步已经合进来） |
| 19 | 主助手、检查助手、`personal` 权限档。检查助手是一个角色（只读），主助手用 `agent` 工具叫它复核，它只给意见，不替人批准；没有检查助手的扩展 | `agent-personal`：`agents/lead.md`、`agents/checker.md`、`profiles/personal.toml` | 17、11 | 18、20、21、22a、22b | 否 | 危险命令被权限档拦下（`default = "ask"`，只放行只读的工具）；写进项目层 `agents/` 的角色文件不会被加载 |
| 20 | 保险箱、远程 MCP（扩展 `remote_mcp`）、录密钥的宿主命令（`SecretPut`、`SecretRemove`、`SecretList`）、保险箱的平台代码（`mlock`） | `agent-vault`：`store.rs`、`apply.rs`、`intake.rs`、`audit.rs`、`os.rs`、`tests/os_vault.rs`；`agent-personal`：`mcp/remote.rs`；`agent-host`：`secrets.rs`（`VaultSecrets`；这一步的主干卡把宿主建运行时用的 `EnvSecrets` 换成它） | 16 | 17、18、19、22a、22b | 否 | 埋一个假秘密，日志、请求、通知、`Progress`、崩溃转储里都搜不到；秘密填不进计划外的网站；`os_vault.rs` 通过 |
| 21 | 沙箱和浏览器；帮手进程 `agent-helper`（一个程序，系统服务以沙箱用户、浏览器用户各起一个实例：沙箱的那个包一个 `LocalEnv` 做文件和进程的事，浏览器的那个只起浏览器、把管道交给宿主） | `agent-personal`：`env/vm.rs`、`tools/browser.rs`、`os.rs`（帮手进程的 socket、传文件描述符）、`bin/agent-helper.rs`、`tests/os_sandbox.rs`；`infra/systemd/agent-helper@.service` | 20 | 18、19、22a、22b | 否 | 沙箱里读不到保险箱和数据库（`os_sandbox.rs`） |
| 22a | 设备密钥、带签名的批准、通道、通知；配对和设备的宿主命令（`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList`；`Pair` 带开机码算的 HMAC 证明，开机码不上网，宿主核对设备看到的宿主证书摘要，回答丢了 15 分钟内可以重发同一个 `Pair`；`AddDevice` 签名盖住名字和证书摘要，5 分钟内同一段 `payload` 拒收，加进来的新设备核对介绍它的设备交来的 `host_pin`，`docs/04-spec/15-phase3.md#devices` 9.1 第 3、4、5 条）；远程命令行（它是一台设备，走设备通道；自己拼信封，`Command`、`Update` 用内核的收发类型） | `agent-host`：`channel.rs`、`notify.rs`、`tests/remote_cli.rs`；`agent-control`：`push.rs`；`agent-cli`：`remote.rs` | 16 | 17、18、19、20、21、22b | 否 | 另一台设备批准能用；没签名或旧版本的批准被拒；配对时中间换了宿主的证书，配对失败；配对的回答丢了，重发同一个 `Pair` 拿得到 `host_proof`；开机码错满 5 次作废；同一段 `AddDevice` 的 `payload` 5 分钟内再发一次被拒；`AddDevice` 加进来的新设备拿错的 `host_pin`，连不上；远程命令行用 `agent_cli` 的库函数连一个真的 `agentd` 走得通（`remote_cli.rs`；agent-host 对 agent-cli 是开发依赖，反过来不许） |
| 22b | 以一张主干卡开头：建 `accounts.rs`、`vms.rs`、`wake.rs` 的桩和 `keys_attested.rs`（`AttestedKeys`），连同模块声明、`register()` 条目、依赖，并接线（P3-0 不建它们）。之后：虚拟机镜像、验明环境后拿钥匙、控制面 | `infra/vm-image/`、`deploy/`；`agent-control`：`accounts.rs`、`vms.rs`、`wake.rs`；`agent-host`：`keys_attested.rs`（`AttestedKeys`，验明环境后领取） | 16（发布包 Phase 0 起就有） | 17、18、19、20、21、22a | 要：owner 先批云上的钱（O3） | 关机再开机接着跑；控制面日志里搜不到明文 |
| 22c | 以一张主干卡开头：建 `provider/attested.rs` 的桩，连同模块声明、`register()` 条目、依赖，并接线（P3-0 不建它）。之后：加密环境里的模型（`attested` 这一步做了才有） | `agent-personal`：`provider/attested.rs` | 22b | 17–21、22a 里还没做完的 | 要：加密环境里的模型来源先定（第 20 节 O4） | 验不过就不发 |
| 23 | 连跑 7 天、红队、升级演练，冻结 v1.0：版本改成 `1.0.0`、打 `v1.0.0` | `agent-host`：`tests/upgrade.rs` | 17、18、19、20、21、22a；22b、22c 做了就一起验，没做不挡 | 无（最后一步） | 否 | 旧日志在新版本照常打开；过了才冻结 v1.0 |
| P3-17 | 探路：只用 Phase 1 的命令行程序，在一台加密虚拟机里回答四件事（拿钥匙、关机再开机、开机到能用的秒数、每个账户每月的钱） | 不建包；结果写进 `docs/00-assumptions.md` | 门 G1 | Phase 2 和 Phase 3 的全部步骤 | 要：owner 先批钱（O3） | 四个问题都有数字或结论；第 22b 步按它选镜像和厂商 |

改到别的步或 Phase 1、2 已经交付的文件，照 `docs/04-spec/15-phase3.md#p3-overview` 第 0 节清单后面的那一条（“上面清单”指那里的清单）：P3-0 写骨架和卡时照 Phase 1 的办法分文件：命令的类型（`Command`、`Update`）一次写全、冻结；每条命令的处理函数放在做它的那一步的文件里；新东西尽量放新文件。确实要改别的步或 Phase 1、2 已经交付的文件（上面清单里的那几处、建运行时的那一处），由这一步的主干卡改，串行合并。`plan.py check` 的“每个文件有且只有一张卡管”照样查。

## 必须串行的链

1. 门 G2 → P3-0 → 16：其余各步都在 16 之后。
2. 16 → 17 → 19：19 要 17 的槽和后台子会话（另外要 Phase 2 第 11 步的角色和子 agent，已在 G2 前完成）。
3. 16 → 20 → 21：沙箱和浏览器要保险箱（读不到保险箱的检查要先有保险箱）。
4. 16 → 22b → 22c：22b 要 owner 先批钱（发布包 Phase 0 起就有，不用等别的步）；22c 还要先定加密环境里的模型来源（O4）。
5. 17、18、19、20、21、22a 全部做完 → 23。22b、22c 不挡 23。所以 P3-0 不建第 22b、22c 步的桩：这两步可能不做，桩留着的话 G3 的“没有 `todo!()`”永远过不了。

## 可以并行的组

| 时间段 | 同时做 | 说明 |
|---|---|---|
| G1 之后一直到 Phase 3 结束 | P3-17 探路 | 和别的步不碰同一批文件；批钱之后才做 |
| 16 做完之后 | 17、18、20、22a；22b 批了钱也可以同时开 | 第 14 节写明的第一批并行 |
| 17 做完之后 | 19 加进来，和 18、20、22a、22b 并行 | 19 只等 17 |
| 20 做完之后 | 21 加进来，和 18、19、22a、22b 并行 | 21 只等 20 |
| 22b 做完、O4 定了之后 | 22c，和上面还没做完的并行 | 22c 不挡 23 |
| 17–21、22a 都做完之后 | 23 | 最后一步，不和别的并行 |

## 要 owner 先批或先定的

| 步 | 批什么、定什么 | 没批或没定时 |
|---|---|---|
| P3-17 | 探路的云上花费（O3） | 不做探路；22b 开工时选哪家按 ADR 定（第 20 节 O8），没探过的风险记进 `docs/00-assumptions.md` |
| 22b | 云上的钱（O3） | 22b 不开工；23 照常做（不挡） |
| 22c | 加密环境里的模型来源（O4） | 22c 不开工；23 照常做（不挡） |
| 18 | 记忆的相关度算法（按 Anchor PRD 的记忆一节） | 用 `docs/04-spec/15-phase3.md#memory` 写的默认做法 |

## 1.5 做掉了哪些、还剩什么

> 2026-12-22 加。上面的表是 12 月 10 日的旧规划，原样留着。通用的部分提前到 1.5 做；三期开工时只看“留给三期的”那一栏。

| 步 | 进 1.5 的 | 留给三期的 | 1.5 哪几批 |
|---|---|---|---|
| P3-0 骨架 | 工具、扩展、角色名单搬进库，密钥来源可换，能按来源抹正文 | Anchor 自己的包 | 1、4 |
| 16 宿主骨架、数据库存储、运行日志、交付出口 | 常驻运行器、本地接口、开机自启。会话存储不换成数据库 | 虚拟机里的账户身份和部署 | 1 |
| 17 定时、后台子会话、每日上限、长会话、并发槽、看门、总停、开机恢复 | 全部进 1.5 | 个人宿主自己的运行配置 | 1、2B、3 |
| 18 遮盖、记忆、个人版压缩、自写技能、擦除和标签 | 遮盖、记忆、擦除、自写技能进 1.5 | 个人版压缩、按 Anchor PRD 算的相关度 | 1、2B、4 |
| 19 主助手、核对助手、`personal` 权限档 | 只读复核角色进 1.5 | 主助手角色、主动打扰的分寸、`personal` 权限档 | 2B |
| 20 保险箱、远程 MCP、密钥命令 | 密钥文件和系统钥匙串、远程 MCP、运行中要密钥进 1.5 | 跑在虚拟机里的保险箱、代填、代签 | 1、2A |
| 21 沙箱、浏览器、帮手进程 | 全部进 1.5，三个系统各一套 | 沙箱用户和宿主用户分开的那套系统账户 | 1、2A、3 |
| 22a 设备密钥、带签名的批准、通道、通知、远程命令行 | 通知、远程批准、远程机器进 1.5 | 设备密钥和签名、原生手机应用 | 1、3、4 |
| 22b 加密虚拟机和控制面 | 不进 | 整步留在三期，要花钱先批 | — |
| 22c 加密环境里的模型 | 加新模型不改代码这一条进 1.5 | 真的接那家模型 | 2B |
| 23 跑满七天、红队、升级演练 | 168 小时长跑、故障注入、升级回退进 1.5 的 B 门 | Anchor 宿主自己再跑一遍 | 4、5 |
| P3-17 探路：加密虚拟机 | 不进 | 整步留在三期 | — |
