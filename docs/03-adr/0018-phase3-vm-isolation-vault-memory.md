# ADR-0018 Phase 3 隔离：一个账户一台 VM、保险箱内存防泄露、设备签名批准

## 1 状态

- 已定，2026-12-10。
- 生效：Phase 3。骨架卡 P3-G01 建桩（第 22b、22c 步的文件除外，见第 3 节第 10 条）；第 20 步（保险箱、远程 MCP）、第 21 步（沙箱和浏览器）、22a（设备和带签名的批准）、22b（镜像、验明环境后拿钥匙、控制面）、22c（加密环境里的模型）实现。探路 P3-17 在 Phase 1 过了就做，和后面并行，花钱前先问 owner。

## 2 背景

- Phase 3 的目标：员工、云厂商、模型厂商都看不到内容（第 9 节）。这是分阶段做到的：第 22b 步之前钥匙是本机文件（P3-8），拿得到这台机器的员工和云厂商就拿得到钥匙；第 22c 步之前模型厂商看得到发给模型的全部内容。需求取自 Anchor PRD 底座层 10.4、10.8、10.9、8.2、8.4、PRIV-02（P3-G）。
- Phase 1、2 的安全边界只防模型犯错；放开 bash 之后不防恶意代码，防恶意代码靠隔离（G10）。Phase 3 要把这层隔离做进产品。
- 保险箱和宿主在同一个进程里，是已知的残余风险（history `answer_04013.md` 第 14 行）。
- 批准凭证是 `susp_seq`（SEC5）。Phase 3 的批准从另一台设备来，要防伪造、防中间人。
- 加密虚拟机选哪家、加密推理选哪家都还没定（O8）；22b 要 owner 先批钱（O3）；22c 卡在 Anchor 的 Q-G1-13（O4）。

## 3 决定

0. 支持哪些系统（R0-5、P3-0）：
   - Phase 3 新增的四个包（`agent-host`、`agent-vault`、`agent-control`、`agent-personal`）跑在服务器或虚拟机里，只承诺 Linux。macOS 上要能编译、能跑测试（开发用）。Windows 上不出包，CI 的 Windows 任务用 `--exclude` 跳过这四个包。
   - 排除清单按依赖关系闭合：`agent-personal` 依赖 `agent-vault`，所以四个一起排除。
   - `agent-cli` 不许依赖这四个包里的任何一个，否则 Windows 的 `openagent` 编不出来。P3-0 用 `cargo tree` 核对，并定最终清单；`ci.yml` 的 `--exclude` 由 P3-0 加（X2 的例外）。
   - “Phase 3 里跑在用户自己机器上的那部分”就是 `openagent` 本身，三个系统都不退化。
   - 理由：本地 socket 的权限和对端 uid 检查、每个账户一台虚拟机、`PR_SET_DUMPABLE`，都是 Linux 上的机制。
   - 代价：Windows 用户和 macOS 用户自己跑不了宿主、保险箱、控制面，只能连服务器上的。

1. VM 隔离（P3-I）：
   - 一个账户一台 VM，不共用磁盘。内核、日志、保险箱都在账户自己的 VM 里（这半句的出处是 history，见第 5 节第 1 条；基线 P3-I、P3-16 与它一致）。
   - 宿主接口只走本地 socket 或钉住证书的通道。
   - 控制面只管账户、VM 开关、唤醒、推送；只看得到结构，看不到明文，没有钥匙（P3-16）。
   - 通知只带类别，不带内容，经控制面推送（P3-15）。
   - 22a、22b、22c 的拆分不变。22b（机密 VM 探查）要 owner 先批钱。
2. 保险箱（P3-12、P3-I）是库，跑在宿主进程里：
   - 密钥类型是自己的薄包装，底层用 zeroize（版本 P3-0 定）；drop 时清零；不实现 `Debug`、`Display`、`Serialize`、`Clone`。不用 secrecy。
   - 从不把明文交给会话。只提供三种“代办”：往浏览器字段里填；带着密钥发一次 HTTP（目的地在白名单里、不跟重定向）；签名。明文只在这些调用内部。
   - 核对目的地；用一次记一笔。
   - 远程 MCP 的 OAuth 令牌只在保险箱（P3-F）。
   - 遮盖扩展向保险箱问“这段内容里有没有本会话用过的密钥”（P3-E）。
   - 外部审计要求时，保险箱拆成单独进程（P3-F）。
   - 模型的密钥是单独的一条路：模型条目写 `key = { vault = "名字" }`，`VaultSecrets` 取出明文交给 Provider（只有 Provider 调 `Secrets::get`）。能走这条路的密钥由可信层的模型条目点名，沙箱里的会话改不了那份配置。明文在 Provider 里是普通的 `String`，用完就丢；HTTP 客户端里的那份副本清不掉，这一点写进用户能看到的说明。写法：P3-0 给 `KeyRef` 加 `Vault(String)`；命令行用的 `EnvSecrets::get` 遇到它回 `Err(SecretError{message: "vault keys are only available in agentd"})`；宿主里实现 `Secrets` 的是 `VaultSecrets`（`agent-host/src/secrets.rs`，`[P3-0→20]`）：`KeyRef::Vault(名字)` 从保险箱取，`KeyRef::Env(..)` 照 `EnvSecrets` 取；第 16–19 步宿主建运行时用 `EnvSecrets`，第 20 步的主干卡把它换成 `VaultSecrets`（P3-12、5.7）。
   - 保险箱条目经宿主命令 `SecretPut`、`SecretRemove`、`SecretList` 管，只许设备通道和本机 socket；会话里的工具以沙箱用户身份跑，连不上这两条路；`value` 不进任何日志（P3-1）。
   - 钥匙（P3-8）：接口 `KeyProvider` 和第 16 步的那一种来源（先读本地文件）在 `agent-host/src/keys.rs`；验明环境后领钥匙的 `AttestedKeys` 放 `agent-host/src/keys_attested.rs`，属第 22b 步，P3-0 不建。一个文件只归一步。
3. 进程加固：agentd 启动时做，做不到就不启动（P3-I）：

| 项 | 做法 |
|---|---|
| core dump | `RLIMIT_CORE=0` |
| 同 uid 调试 | Linux 上 `PR_SET_DUMPABLE=0`，同 uid 的进程不能 ptrace |
| 换页 | 密钥所在的页 `mlock` |
| 交换区 | VM 不配交换区，或者交换区加密 |

   - 平台相关的这几样只写在 `agent-host/src/os.rs`（socket 的权限和对端 uid、`RLIMIT_CORE`、`PR_SET_DUMPABLE`、钥匙文件的权限，第 16 步）、`agent-vault/src/os.rs`（`mlock`，第 20 步）；测试 `os_host.rs`、`os_vault.rs`（X26）。

4. 沙箱（P3-13、P3-E）：
   - 工具在沙箱系统用户下跑。沙箱用户和宿主用户分开，读不到保险箱的文件、库、socket（socket 权限 0600，查对端 uid）。
   - 浏览器用单独的系统用户，CDP 只有宿主能连；或者填过密钥的会话不给 exec 类工具。
   - 沙箱里的文件和进程以沙箱用户身份跑：帮手进程是 `agent-helper` 一个程序（`agent-personal/src/bin/agent-helper.rs`，平台相关的帮手进程的 socket、传文件描述符在 `agent-personal/src/os.rs`），系统服务单元 `infra/systemd/agent-helper@.service` 以沙箱用户、浏览器用户各起一个实例；沙箱的那个包一个 `LocalEnv` 做文件和进程的事，浏览器的那个只起浏览器、把管道交给宿主。细节到第 21 步的卡再定（P3-13、X26）。`Env` 本来就没有默认实现（R1），不会在宿主进程里替沙箱读写。
5. 设备和带签名的批准（P3-C、P3-14、22a）：
   - 设备直接连宿主，不经控制面中转。双向认证的 TLS（rustls），证书在配对时钉住。22b 再把服务端证书和运行环境的证明绑在一起（N20）。
   - 设备清单只在宿主的库里。新设备要已登记设备的签名；第一台用开机码：`devices` 表是空的时候宿主生成（第一次启动，或者设备删光之后）。
   - 第一台的配对不是“谁先来信谁”：开机码 16 个 base32 字符（80 比特），15 分钟有效，只能用一次，连错 5 次作废，从不经网络发送。`Pair` 带 `payload`（设备在这条连接上看到的宿主证书公钥摘要、设备号、名字、公钥、证书摘要）和以开机码为密钥算的 `proof`；宿主核对摘要和 `proof`，再回以开机码算的 `host_proof`，设备验不过就放弃。回答丢了，设备在开机码原定的 15 分钟里重发逐字节相同的 `Pair`，宿主不改任何状态、再回同一个 `host_proof`（重发之前设备核对新连接上宿主证书的摘要等于 `payload` 里的那个）；过了 15 分钟经本机 socket `RemoveDevice` 再重配。中间人换了证书，摘要就对不上；不知道开机码，改不了 `payload`，也造不出 `host_proof`。键名和报错原文在 `docs/04-spec/15-phase3.md` 9.1 节。
   - 设备的宿主命令：`Pair`（只在还没配对的连接上认，这种连接上也只认它一个命令；例外：第一台设备配对回答丢失后，在开机码原定的 15 分钟内用逐字节相同的 payload/proof 重发，见下文第 3 条和 `15-phase3.md#devices`；没有能用的开机码（过期、用过、作废）→ `Unauthorized` `bad pairing code`，`proof` 或证书摘要不对 → `Unauthorized` `bad pairing proof`）、`AddDevice`（`by` 是签名的那台已登记设备；签名盖六个键 `account`、`device`、`name`、`public_key`、`cert_pin`、`at_ms`，宿主拒收 5 分钟内收到过的同一段内容和已登记的设备号；新设备由介绍它的那台设备交给宿主的地址和 `host_pin`，第一次连宿主时核对宿主证书的摘要等于它，不等就不连）、`RemoveDevice`（删掉之后那台设备的通道立刻断开，丢了设备靠它收回）、`DeviceList`（P3-1、P3-14）。
   - 远程命令行（`agent-cli/src/remote.rs`）是一台设备，走设备通道，第 22a 步做。它自己拼信封（`v`、`id`、`cmd`），里面的 `Command`、`Update` 用内核的收发类型；不设共享的协议包，也不往运行时里放宿主的类型。会不会走样由第 22a 步的端到端测试 `agent-host/tests/remote_cli.rs` 守（用 `agent_cli` 的库函数连一个真的 `agentd`；agent-host 对 agent-cli 是开发依赖，反过来不许）。第 16 步到 22a 之间手动试宿主：本机 socket 是按行的 JSON，`socat` 之类直接连，`docs/host.md` 写一个例子（P3-1）。
   - 设备通道上的批准要带设备的签名，宿主验过才交给内核；设备通道上没签名的批准拒收；本机 socket（权限 0600，并查对端 uid）上的 `Resume{Approval}` 不带签名，能连上它的只有宿主用户。签名盖的是设备发来的那段字节本身：一个 JSON 对象，字段 `account`、`session`、`of`（等批准的那条 `Suspended` 的 seq）、`decisions`（整份，含 `edited_args`）。宿主先对这段字节验签，再解析，再核对 `account`、`session`、`of` 和当前等批准的那一条一致，不一致拒收。不引入“规范 JSON”：两边不需要各自重新序列化出同样的字节。内核事件里不记签名。
   - 没有“只改不批”这个操作。
6. 检查（第 16 节；泄露测试归第 20 步，P3-12、O13）：

| 步 | 查什么 |
|---|---|
| 20 | 埋一个假秘密，日志、请求、通知、`Progress`、崩溃转储里都搜不到；秘密填不进计划外的网站；`os_vault.rs` |
| 21 | 沙箱里读不到保险箱和数据库；`os_sandbox.rs` |
| 22a | 另一台设备批准；设备通道上没签名或旧版本的批准被拒；配对中途换了证书，配对失败；配对的回答丢了，重发同一个 `Pair` 拿得到 `host_proof`；开机码错满 5 次作废；同一段 `AddDevice` 的 `payload` 5 分钟内再发一次被拒；`AddDevice` 加进来的新设备拿错的 `host_pin`，连不上；`remote_cli.rs` 用 `agent_cli` 的库函数连一个真的 `agentd` |
| 22b | 关机再开机接着跑；控制面日志里搜不到明文 |
| 22c | 验不过就不发 |

7. 依赖：Phase 3 的依赖由 P3-0（`P3-G01`）定版本、加并钉死，P0-1 不钉它们（第 18 节、O10）。候选：SQLite 的绑定（P3-9）、ed25519 签名（P3-14）、zeroize（P3-12）、rmcp（远程 MCP 和 OAuth）。和别的 Phase 3 候选一样，zeroize 不先写版本（第 18 节）。第 22b、22c 步要的依赖 P3-0 不加，由这两步开头的主干卡加（第 10 条）。
8. 宿主的配置（P3-1）：`config.toml` 的格式 Phase 3 一个键都不加，`openagent` 和 `agentd` 读同一份。宿主自己的设置放 `~/.open-agent/agentd.toml`（只有 `agentd` 读，严格）：`watchdog_minutes`（默认 30）、`max_running`（默认 4）；`agentd.toml` 不存在时两个键都取默认值。每日上限是扩展 `limits` 自己的配置：`[ext.limits] daily_cost_micros`；没写 = 不设每日上限（`limits` 扩展什么都不拦）。远程 MCP 是扩展 `remote_mcp`（`agent-personal/src/mcp/remote.rs`）：`[ext.remote_mcp.servers.<名字>]`，键 `url`、`secret`（保险箱里那条令牌的名字）；多一层 `servers`，是因为 `[ext.<扩展名>]` 这张表里的 `timeout_ms` 归运行时读（钩子超时，R7），服务名直接当键会和它撞。`background` 这个键不从配置文件生效：`agentd` 建运行时时在 `RuntimeOptions.ext` 的 `agents` 表里把它设好（不管文件里怎么写）：配了 `[ext.limits] daily_cost_micros` 设成 `true`，没配设成 `false`（这时 `inspect` 报 `background is only available when [ext.limits] daily_cost_micros is set`）；命令行建运行时时把它从 `agents` 表里去掉（`11-cli.md#open` 第 11 步多一行，第 17 步的主干卡改 `crates/agent-cli/src/open.rs`）。所以 `config.toml` 里写了也没用，命令行下 `inspect` 照旧报 `background is only available in agentd`。理由：`openagent` 和 `agentd` 读同一份 `config.toml`，命令行没有人替后台子会话送回结果。九条宿主命令各归一步：`Deliver` 第 16 步；`Erase` 第 18 步；`SecretPut`、`SecretRemove`、`SecretList` 第 20 步；`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList` 第 22a 步。`agentd` 由系统服务单元 `infra/systemd/agentd.service` 起（第 17 步）。
9. 骨架 PR P3-0 改 Phase 1、2 的文件只有这几处（X2 的例外，第 16 节 P3-0）：`Store` 加带默认实现的 `erase`，连同 `EraseRequest`、`EraseReport`、`StoreError::Unsupported`；`KeyRef` 加 `Vault(String)`；`CompactCtx`（已经是 `#[non_exhaustive]`）加 `labels: BTreeMap<Seq, Labels>`；命令行里“默认的工具清单、默认的扩展清单、角色换成名字”这三样从 `agent-cli/src/open.rs` 挪进 `agent-std/src/config/defaults.rs`（真实现，冻结），命令行改成调用，行为不变，宿主用同一份；`ci.yml` 给 Windows 的任务加 `--exclude`，根 `Cargo.toml` 加工作区成员。各步另改的：第 17 步 `agent` 工具的 `background` 参数（`tools/agent.rs`、`ext/agents.rs`）、命令行建运行时时去掉 `background` 键（`agent-cli/src/open.rs`）和驱动只在内存里留最后一次压缩边界之后的事件（`agent-runtime/src/driver.rs`）；第 18 步运行时填来源标签（`effects/model.rs`、`effects/prepare.rs`、`effects/exec.rs`）。不改的：内核（事件 11 种、输入 11 种、effect 5 种）、`ConfigFile`、`McpServer`、七个调用、六个接口的其余方法。P3-0 写骨架和卡时照 Phase 1 的办法分文件：命令的类型（`Command`、`Update`）一次写全、冻结；每条命令的处理函数放在做它的那一步的文件里；新东西尽量放新文件。确实要改别的步或 Phase 1、2 已经交付的文件（上面清单里的那几处、建运行时的那一处），由这一步的主干卡改，串行合并。`plan.py check` 的“每个文件有且只有一张卡管”照样查。
10. 第 22b、22c 步的文件 P3-0 不建（P3-I）：`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs` 和 `agent-host/src/keys_attested.rs`（`AttestedKeys`）属第 22b 步，`agent-personal/src/provider/attested.rs` 属第 22c 步。P3-0 不写它们的桩、模块声明、`register()` 条目和依赖；这两步各自以一张主干卡开头，建桩并接线。5.2 的模型协议表里 `attested` 写“第 22c 步做了才有”。

## 4 候选

| 方案 | 是什么 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|---|
| A 内核和日志放控制面，VM 只当 Env | 12-09 第六问的说法 | 控制面统一管，VM 简单 | 员工和云厂商能看到内容 | 违反 PRIV-02；架构师已自己推翻（history `merged_checklist_and_rounds.md` 第 204 行） |
| B secrecy + zeroize | `answer_04013.md` 采纳过的写法 | 现成的“打印不出来”包装 | 多一个依赖 | secrecy 0.10.3 最后发布 2024-10-09，两年没发版（P3-I） |
| C 保险箱一开始就是单独进程 | 进程间调用代办操作 | 宿主被攻破时多挡一层 | 多一套进程间协议和部署 | 只多挡“宿主进程被攻破”一种情况；明文不出保险箱，以后拆只改这一个包（history `answer_04013.md`） |
| D 设备经控制面登记、批准经控制面转发 | 控制面管设备和地址 | 设备配对简单 | 员工能加一台自己的设备，或者做中间人 | security.md F7 和 2.8 |
| E 什么都不做 | Phase 3 沿用 Phase 1 的安全模型（环境变量里的密钥、没有沙箱） | 零代码 | Phase 3 的目标做不到 | 不满足 R3-7 到 R3-10 |

## 5 理由和证据

1. 内核、日志、保险箱都放账户自己的 VM。证据：history `answer_03599.md` 第 18 行；`merged_checklist_and_rounds.md` 第 204 行（PRIV-02 要求员工和云服务商都看不到）；CF7 第 1 行“每账户一台 VM”是 owner 最初要的 9 样之一。
2. 自己包 zeroize、不用 secrecy。证据：research-rust.md 第 3 节表（secrecy 0.10.3 最后发布 2024-10-09；zeroize 1.9.2 发布 2026-11-17；来源 `cargo info` 和 crates.io API，查询日 2026-12-10）。
3. 明文不出保险箱、只做代办。证据：history `answer_04013.md` 第 41 行（PRD S153：证件号只填进计划卡写明的那个网站那一栏）。
4. 浏览器分用户、带密钥不跟重定向、遮盖问保险箱。证据：security.md F9 和 2.8（浏览器和 bash 同一个沙箱用户时，bash 能经 CDP 拿到填进网页的密码；跨域跳转时自定义头照带）。
5. 沙箱里的文件操作以沙箱用户身份做，不在宿主进程里替它做。证据：security.md F4 和 2.5（默认实现在宿主进程里执行，沙箱用户建一个指向数据库的软链接，宿主替它读出来）。基线 N122 之后 `Env` 没有默认实现（R1），漏写一个方法就编不过；沙箱的帮手进程包一个 `LocalEnv`，以沙箱用户身份做文件和进程的事（P3-13）。
6. 设备清单只在宿主、配对时钉证书、没签名就拒收、签整份 `decisions`。证据：security.md F7。
7. 没有“只改不批”。证据：consumers.md 第 12 条提了一种映射；基线不加这个操作（P3-14、P3-C）。
8. 签名盖设备发来的字节本身，不签“规范 JSON”：两边不需要各自重新序列化出同样的字节。证据：基线 P3-14、N69。
9. 进程加固四项（core dump、ptrace、mlock、交换区）：判断，无实证。评审和调研都没有核实这四项在选定 VM 上的效果。
10. 宿主运行日志只在本机、只记结构；同一登录账号同时只给一个会话、最多 3 个屏。证据：carry-forward.md 2.3（CF11，原出处 `answer_04013.md`、`answer_03756.md`）。
11. Phase 3 的四个包只承诺 Linux、Windows 上四个一起排除。证据：基线 R0-5、P3-0、N121（`agent-personal` 依赖 `agent-vault`）。这四个包现在还不存在，依赖关系以 P3-0 的 `cargo tree` 为准。
12. Phase 3 的配置不进 `config.toml` 的新段。证据：`ConfigFile` 是严格的，不认识的段报错；远程 MCP 要 `url`，`McpServer` 装不下（基线 P3-1、N122）。命令行不依赖 Phase 3 的包，不该认识宿主的键；扩展的配置本来就走 `[ext.<名字>]`（判断）。
13. 远程命令行在第 22a 步、不设共享的协议包。证据：它是一台设备，设备通道到第 22a 步才有（基线第 16 节、N122）；协议放进运行时或单独一个包都多一层依赖，端到端测试已经能守住走样（判断）。
14. 第 22b、22c 步的文件 P3-0 不建。证据：这两步要等 owner 批云上的钱、等 Anchor 的 Q-G1-13，可能不做；桩留着的话门槛 G3 的“没有 `todo!()`”永远过不了，和“22b、22c 没做不挡 23”矛盾（基线 P3-I、N122）。
15. 模型密钥走保险箱的那条路。证据：原来只在 5.7 的注释里写了 `{ vault = "名字" }`，谁取、怎么交、命令行遇到怎么办都没写（基线 P3-12、N122）。HTTP 客户端里那份副本清不掉：判断，没有核实 reqwest 内部的内存处理。

## 6 后果

- 好的：会话从头到尾拿不到明文；控制面被攻破也看不到内容；签名绑着 `susp_seq`，旧卡片的批准照样被内核按 T6 `StaleApproval` 拒掉（AUTH-07，X20）。
- 坏的：每个账户一台 VM 的钱没算过（P3-17 要回答“每账户每月多少钱”）；`mlock` 和不配交换区限制了 VM 的内存用法；保险箱和宿主同进程的残余风险留着。
- 管不到的：厂商那边的副本、磁盘上的残留、整盘回滚（连同回滚之后被重做的外部动作）、别的事件里出错的文字、闸门判不合法的调用的出错文字、诊断日志（P3-9、P3-D，见 ADR-0015）；22b 之前钥匙在本机文件里；22c 之前模型厂商能看到发给模型的全部内容（security.md 2.8）。
- 对后面 phase：Phase 4（Anchor）的手机批准界面建在 22a 的签名批准上；CF7 写明 Phase 3 只做到另一台设备上用命令行批准。
- 改掉的旧决定：保险箱用 secrecy + zeroize（history `answer_04013.md`）改为自己的薄包装 + zeroize；Phase 3 的 `wait` 工具撤回（N61）；设备批准的签名原来签“规范 JSON”，现在盖设备发来的字节本身（N69）。
- 这一轮改掉的（先写原来的说法）：原来是“Phase 3 的服务端包（`agent-host`、`agent-vault`、`agent-control`）只承诺 Linux”，Windows 上只跳过这三个；现在四个包在 Windows 上全部排除，`agent-cli` 不许依赖其中任何一个，P3-0 用 `cargo tree` 核对。理由：`agent-personal` 依赖 `agent-vault`，只排除三个包，Windows 上照样要编 `agent-vault`（N119、N121）。
- 终审之后又改的（先写原来的说法，N122）：
  - 沙箱原来写“沙箱 Env 自己实现 `read`、`write`、`metadata`、`read_dir`，不用默认实现”；现在 `Env` 本来就没有默认实现，改写成帮手进程 `agent-helper` 的做法，加系统服务单元 `agent-helper@.service`。理由：那句在 `Env` 没有默认实现之后已经是每个 Env 的事；帮手进程原来没有落到目录里。
  - 开机码原来（spec `15-phase3.md` 9.1）写“`agentd` 第一次启动时生成”；现在是 `devices` 表是空的时候生成。理由：设备删光之后就配不上了。
  - 宿主命令表（spec `15-phase3.md` 第 1 节）原来缺 `Deliver`、`Erase`、`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList`、`SecretPut`、`SecretRemove`、`SecretList` 九条；现在补上（字段在那张表里）。理由：这几样功能早已定了，缺命令就没有入口。
  - 远程命令行原来标 `[P3-0→16]`、在第 16 步；现在标 `[P3-0→22a]`，第 16 步的验收只走本机 socket。
  - Phase 3 的配置原来（spec `15-phase3.md`）用了 `[host] watchdog_minutes`、`[host] max_running`、`[personal] daily_cost_micros` 两个新段，远程 MCP 写在 MCP 服务表里；现在放 `agentd.toml`、`[ext.limits]`、扩展 `remote_mcp`。
  - 原来 P3-0 建第 22b、22c 步的桩（标 `[P3-0→22b]`、`[P3-0→22c]`）；现在不建，由这两步开头的主干卡建。
  - P3-0 改 Phase 1、2 的文件原来只写了 `Store::erase` 和 `agent` 工具的 `background` 两样；现在写全（第 3 节第 9 条）。理由：清单不全，骨架 PR 和各步的卡会改到冻结文件而不自知。
  - 平台代码（三个 `os.rs`）、帮手进程、两个服务单元原来不在目录里；现在进第 17 节（X26）。
  - 远程 MCP 的配置原来是 `[ext.remote_mcp.<名字>]`；现在是 `[ext.remote_mcp.servers.<名字>]`，键还是 `url`、`secret`。理由：`[ext.<扩展名>]` 这张表里的 `timeout_ms` 归运行时读（钩子超时，R7），服务名直接当键会和它撞。
  - `background` 键原来没说配置文件里写了会怎样；现在不从配置文件生效：`agentd` 设好（配了 `[ext.limits] daily_cost_micros` 设成 `true`，没配设成 `false`），命令行去掉（第 17 步的主干卡改 `agent-cli/src/open.rs`）。理由：`openagent` 和 `agentd` 读同一份 `config.toml`，命令行没有人替后台子会话送回结果。
  - `daily_cost_micros` 原来没写缺省时怎样；现在没写 = 不设每日上限。理由：执行模型要照着写缺省的行为，不写就得猜。
  - 两种钥匙原来都写在 `agent-host/src/keys.rs`（标 `[P3-0→16]`）；现在 `VaultSecrets` 放 `secrets.rs`（`[P3-0→20]`），`AttestedKeys` 放 `keys_attested.rs`（`[22b]`），`keys.rs` 只留接口和第 16 步的那一种来源。理由：一个文件只归一步；第 16、20、22b 三步都改同一个文件，“每个文件有且只有一张卡管”就过不了。
  - Phase 3 各步改到别人已经交付的文件原来没说怎么办；现在照 Phase 1 的办法分文件，确实要改的由这一步的主干卡改、串行合并（第 3 节第 9 条）。理由：不写明，两步的卡会改同一个文件，或者改了冻结的文件而不自知。
  - 命令行的三样默认清单原来只写挪到“`config/roles.rs` 旁边”；现在是 `agent-std/src/config/defaults.rs`（`[P3-0]`）。理由：骨架 PR 要知道建哪个文件，目录要和卡对上。
  - 九条宿主命令原来没有归步，`agentd.toml` 不存在时怎样也没写；现在各归一步（第 3 节第 8 条），文件不存在取默认值。理由：每条命令的处理函数放在做它的那一步的文件里，不归步就没人做。
  - 没签名的批准原来不带条件地拒收；现在设备通道上没签名的批准拒收，本机 socket 上的 `Resume{Approval}` 不带签名。理由：能连上本机 socket（权限 0600，并查对端 uid）的只有宿主用户；签名防的是别的设备冒充（P3-14）。
- 最终验证之后又改的（先写原来的说法，N122 末尾；起因是一次安全复核）：
  - 第一台设备的配对原来在还没互相认证的连接上发开机码，主动中间人读到它就能换上自己的证书和公钥，之后全程转发、自己签批准；现在开机码不上网，`Pair` 带证书摘要和 `proof`，宿主回 `host_proof`（第 3 节第 5 条，P3-14）。第 22a 步加检查“配对中途换了证书，配对失败”。
  - `AddDevice` 原来签名不盖 `name`、`cert_pin`，也能重放，截到那段字节的人能配上自己的证书登记成设备；现在签名盖六个键，宿主拒收 5 分钟内收到过的同一段内容和已登记的设备号（P3-14）。
  - Phase 3 的目标原来写成不带条件的“员工、云厂商、模型厂商都看不到内容”；现在分阶段说（第 9 节）。理由：第 22b 步之前钥匙就在本机文件里，第 22c 步之前发给模型的内容不加密。
  - `AddDevice` 加进来的设备原来写成边界（第一次连宿主时只能信它看到的证书，主动中间人可以冒充宿主）；现在介绍它的那台设备把宿主的地址和 `host_pin` 交给它，第一次连接时核对，不等就不连（P3-14）。第 22a 步加检查“拿错的 `host_pin`，新设备连不上”。
  - 第一台设备配对的回答丢了，原来只能经本机 socket `RemoveDevice` 再重配；现在 15 分钟里可以重发同一个 `Pair`，宿主不改状态、回同一个 `host_proof`；`RemoveDevice` 留作过了 15 分钟之后的兜底（P3-14）。第 22a 步加检查“回答丢了，重发同一个 `Pair` 拿得到 `host_proof`”。

## 7 什么时候重新考虑

- O8 定下加密虚拟机或加密推理的厂商，而那家的机制和“一个账户一台 VM”或“验明环境后拿钥匙”对不上。
- P3-17 探路答出：验明环境后拿不到钥匙、关机再开机接不上、开机到能用超过 30 秒、或每账户每月的钱 owner 不批。
- 外部审计（PRIV-02）要求保险箱单独成进程。
- P3-0 用 `cargo tree` 核对时发现 `agent-cli` 必须依赖四个包里的某一个，或者有用户要在 Windows、macOS 上自己跑宿主。
- 第 20 步的泄露测试在任何一处搜到假秘密。
- 出现第二种通知渠道或第二家 VM 厂商，并且要在配置里按名字选：按 5.2 的门槛加表，写 ADR，并更新“13 张表”这个数（N74）。
