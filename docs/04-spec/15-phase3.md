# 15 Phase 3 的约定

> 范围：Phase 3（第 16–23 步）的约定，写到接口级：每条写“是什么、接口长什么样、哪个检查守着它”。函数体级的细节到骨架卡 `P3-G01`（P3-0）时再出任务卡（`docs/02-architecture.md` 第 16 节）。
> 架构依据：`docs/02-architecture.md` 第 1 节（R3-1 到 R3-12）、第 13 节（P3-1 到 P3-17、P3-I）、第 3 节 3.11、第 14 节、第 16 节、第 17 节。
> 本文件里的 Rust 代码块是 `P3-G01` 要写下的形状。依赖（SQLite 的绑定、ed25519、zeroize、rmcp）由 P3-0 选定并钉死版本，这里只写用途。
> 给模型和人看的固定句子一律英文，逐字照抄。
> 这份文件里的实现细节（报文、算法、配置键、表）是按现在知道的写的：P3-0 开工之前，架构师按 Phase 1–2 的实际复审一遍，在那之前不再往这里加细节。现在就定死的几条见 `docs/02-architecture.md` 第 13 节开头（N134）。

## 0 一览 {#p3-overview}

| 包 | 是什么 | 依赖 | 主要的步 |
|---|---|---|---|
| `agent-host` | 常驻宿主，可执行文件 `agentd` | runtime、std、personal、vault；开发依赖 `agent-cli`（只给 `tests/remote_cli.rs` 用，{#host}；反过来不许） | 16、17、22a、23 |
| `agent-personal` | 个人助手这一包：db 存储、沙箱 Env、帮手进程 `agent-helper`、浏览器、`schedule`、记忆、遮盖、压缩、上限；检查助手是一个角色文件（`agents/checker.md`），不是代码（{#p3-constraints} 第 6、7 行） | runtime、std、vault | 16、17、18、19、20、21、22c |
| `agent-vault` | 保险箱（库） | zeroize；不依赖别的 `agent-*` | 20 |
| `agent-control` | 控制面（虚拟机外） | 不依赖 kernel | 22a、22b |

- Phase 3 改 Phase 1、2 的哪些文件，只有下面这些：
  - 骨架 PR（P3-0）改的：
    1. `Store` 加带默认实现的 `erase`，连同 `EraseRequest`、`EraseReport`、`StoreError::Unsupported`（{#erase}）。
    2. `KeyRef` 加 `Vault(String)`（配置写法 `key = { vault = "名字" }`）。`EnvSecrets::get` 遇到它回 `Err(SecretError{message: "vault keys are only available in agentd"})`。宿主里实现 `Secrets` 的是 `VaultSecrets`（`crates/agent-host/src/secrets.rs`，标 `[P3-0→20]`，{#vault}）：`KeyRef::Vault(名字)` 从保险箱取，`KeyRef::Env(..)` 照 `EnvSecrets` 取。第 16–19 步宿主建运行时用 `EnvSecrets`；第 20 步的主干卡把它换成 `VaultSecrets`。
    3. `CompactCtx`（已经是 `#[non_exhaustive]`）加 `labels: BTreeMap<Seq, Labels>`：视图里每条的来源标签。
    4. 命令行里“默认的工具清单、默认的扩展清单、角色换成名字”这三样从 `crates/agent-cli/src/open.rs` 挪进 `crates/agent-std/src/config/defaults.rs`（标 `[P3-0]`：骨架 PR 把代码挪过来，真实现，冻结），命令行改成调用；行为不变，命令行的快照测试守着。宿主用同一份。
    5. `ci.yml` 给 Windows 的任务加 `--exclude`；根 `Cargo.toml` 的工作区成员。
  - 各步改的（改的是 Phase 1、2 的实现文件，接口不变）：
    6. 第 17 步：`agent` 工具的 `background` 参数（`tools/agent.rs`、`ext/agents.rs`（配置多认 `background` 这个键；带 `background` 的 `child_started` 不记进 `started`；后台子会话的个数和花费、会话备忘多两项，{#background} 第 5 条），{#background}）；`crates/agent-cli/src/open.rs`：命令行建运行时时把 `background` 从 `RuntimeOptions.ext` 的 `agents` 表里去掉（`11-cli.md#open` 第 11 步多的那一行，{#background} 第 1 条）。
    7. 第 17 步：驱动只在内存里留最后一次压缩边界之后的事件（{#long-session}）。
    8. 第 18 步：运行时填来源标签（{#erase} 8.2）。
    9. 第 18 步：`agent` 工具（`crates/agent-std/src/tools/agent.rs`）让标签跟着内容进出子会话：给子会话的消息带发起调用的那条助手消息的标签，`Ok` 结果带子会话回答的标签（{#erase} 8.2 第 12 条）。接口不变。
  - 不改的：内核（事件 11 种、输入 11 种、effect 5 种；`view` 的入参约定 Phase 1 就允许后缀，见 `03-kernel-view.md`）；`ConfigFile`、`McpServer`（{#p3-config}）；七个调用；六个接口的方法（除了第 1 条）。
- P3-0 写骨架和卡时照 Phase 1 的办法分文件：命令的类型（`Command`、`Update`）一次写全、冻结；每条命令的处理函数放在做它的那一步的文件里；新东西尽量放新文件。确实要改别的步或 Phase 1、2 已经交付的文件（上面清单里的那几处、建运行时的那一处），由这一步的主干卡改，串行合并。`plan.py check` 的“每个文件有且只有一张卡管”照样查。
- 第 22b、22c 步的文件 P3-0 不建：`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs` 和 `agent-host` 的 `keys_attested.rs`（`AttestedKeys`）属第 22b 步，`agent-personal` 的 `provider/attested.rs` 属第 22c 步。P3-0 不建这些桩，不写它们的模块声明、`register()` 条目和依赖；第 22b、22c 步各自以一张主干卡开头，建桩并接线。加密环境里的模型（`attested`）第 22c 步做了才有。理由：这两步要等 owner 批云上的钱、等加密环境里的模型来源（`docs/02-architecture.md` 第 20 节 O3、O4），可能不做；桩留着的话 G3 的“没有 `todo!()`”永远过不了，和“22b、22c 没做不挡 23”矛盾。
- Phase 2 加的 `close`（`14-phase2.md#p2-close`，不算在七个调用里）照用：宿主卸掉空闲会话（放掉写锁和 MCP 服务的进程）就调它，先等会话停稳再关。
- 账户层就是虚拟机里的全局目录 `~/.open-agent`，不另加一层。
- 系统：四个新包（`agent-host`、`agent-vault`、`agent-control`、`agent-personal`）只承诺 Linux；macOS 上能编、能跑测试（开发用）；Windows 上四个都不编（排除清单按依赖关系闭合：`agent-personal` 依赖 `agent-vault`）。
  - CI 的 Windows 任务用 `--exclude` 跳过这四个包；`P3-G01` 可以给 `ci.yml` 加这几个 `--exclude` 参数。
  - `agent-cli` 不许依赖这四个包里的任何一个（否则 Windows 上的 `openagent` 编不出来）。`P3-G01` 用 `cargo tree` 核对，并定最终的排除清单。
  - `openagent` 本身（Phase 0–2 的功能）在三个系统上不退化。
- 版本号：Cargo 里的版本只在为了发版的 PR 里改。Phase 3 中途要发含 Phase 3 功能的版本，用 `0.3.x`，由发版的那个 PR（主干卡）改，不是骨架 PR `P3-G01`；打的 tag 是 `v` 加这个版本（`v0.3.x`），经 Phase 0 的发布路径发出去。第 23 步（G3）过了，发版的 PR 把版本改成 `1.0.0`、打 `v1.0.0`：这就是冻结 v1.0。开发中的主干报的是上一次发布的版本号，`openagent --version` 另带提交号。

### 0.1 配置放在哪 {#p3-config}

结论：Phase 3 的配置不进 `config.toml` 的新段。`config.toml` 的格式 Phase 3 一个键都不加；`openagent` 和 `agentd` 读同一份。理由：命令行不依赖 Phase 3 的包，不该认识宿主的键；扩展的配置本来就走 `[ext.<名字>]`。

1. 宿主自己的设置放 `~/.open-agent/agentd.toml`：只有 `agentd` 读；严格，不认识的键报错。文件不存在就都取默认值。键只有两个：

| 键 | 类型 | 默认 | 管什么 |
|---|---|---|---|
| `watchdog_minutes` | 整数（分钟） | 30 | 看门：在跑的会话多久没有新的落盘事件就 `Cancel{Now}`（{#watchdog}） |
| `max_running` | 整数 | 4 | 同时在跑的会话数上限（{#slots}） |

2. 每日上限是扩展 `limits` 自己的配置：`[ext.limits] daily_cost_micros`（微元，{#p3-constraints} 第 6 行）。没写 = 不设每日上限（`limits` 扩展什么都不拦）。
3. 远程 MCP 是扩展 `remote_mcp`（`crates/agent-personal/src/mcp/remote.rs`），不走 `[mcp.<名字>]`（那里的 `McpServer` 只装得下本地进程，Phase 3 不改它）。每个远程服务一张表 `[ext.remote_mcp.servers.<名字>]`，键只有两个（服务名不直接放在 `[ext.remote_mcp]` 下面：这张表里的 `timeout_ms` 归运行时读，是钩子超时，服务名直接当键会和它撞）：
   - `url`：服务的地址（`https://`；主机名要在 `secret` 那条密钥的白名单里，{#vault} 10.1）。
   - `secret`：保险箱里那条令牌的名字。

例子（名字、地址、数值都只是举例）：

```toml
[ext.limits]
daily_cost_micros = 5000000

[ext.remote_mcp.servers.calendar]
url = "https://mcp.example.com/mcp"
secret = "calendar-token"
```

## 1 宿主 agentd，一个账户一台虚拟机 {#host}

是什么：
1. 一个账户一台虚拟机（P3-I），不共用磁盘。虚拟机里跑一个 `agentd` 进程，它链接运行时，管这个账户的全部会话。
2. 宿主接口只走两条路：本机 socket（权限 0600，查对端 uid；这两样平台代码在 `crates/agent-host/src/os.rs`）；钉住证书的设备通道（{#devices}）。控制面不中转设备通道，只推送通知的类别，看不到明文（{#control}）。
3. 存储用 db（{#db-store}），子会话也是：`agentd` 建运行时时在 `RuntimeOptions.ext` 的 `agents` 表里把 `store` 设成 `"db"`（不管文件里怎么写；命令行照旧用文件里的，默认 `"jsonl"`）。宿主自己的状态（定时、停下标记、设备、审计）存在同一个库里自己的表里，不是内核事件。
4. 宿主的运行日志（`log.rs`）只在本机、只记结构（{#p3-constraints}）。

接口：本机 socket `~/.open-agent/agentd.sock`，按行的 JSON，每行一个对象，UTF-8，`\n` 结尾，每行带 `"v":1`：

```json
{"v":1,"id":7,"cmd":{"type":"Session","session":"s1","command":{"type":"Cancel","mode":"Now"}}}
{"v":1,"id":7,"ok":{}}
{"v":1,"id":8,"err":{"code":"Stopped","message":"all work is stopped"}}
{"v":1,"sub":3,"update":{"type":"Settled","status":{"type":"Idle"}}}
```

宿主命令（`cmd.type`）：

| `type` | 字段 | `ok` 的内容 | 标记“全部停下”在的时候 |
|---|---|---|---|
| `Start` | `root`、`role`（可选）、`labels`（可选） | `{"session": <编号>}` | 拒：`Stopped` |
| `Open` | `session` | `{}` | 拒：`Stopped` |
| `List` | 无 | `{"sessions": [{"id","started_at_ms","root","status"}]}` | 照常 |
| `Session` | `session`、`command`（内核 `wire::Command` 的 JSON） | `{}` | `Send`、`Resume` 拒（`Stopped`）；`Cancel` 照常 |
| `Subscribe` | `session`、`from` | `{"sub": <订阅号>}`，之后推 `{"sub", "update"}` | 照常 |
| `Unsubscribe` | `sub` | `{}` | 照常 |
| `PendingApprovals` | 无 | `{"pending": [{"session","of","asks":[{"call","reason","summary"}]}]}` | 照常 |
| `Approve` | `device`、`payload`、`signature`（都是 base64） | `{}` | 拒：`Stopped` |
| `StopAll` | 无 | `{}` | 照常 |
| `Unstop` | 无 | `{}` | 照常 |
| `TimerAdd` | `name`、`session`、`at_ms` 或 `every_ms`、`text` | `{}` | 照常（到点不触发） |
| `TimerRemove` | `name` | `{}` | 照常 |
| `TimerList` | 无 | `{"timers": [{"name","session","next_ms","every_ms","text"}]}` | 照常 |
| `Status` | 无 | `{"stopped": <布尔>, "running": <在跑的会话数>, "screens": <在用的屏数>}` | 照常 |
| `Deliver` | `content`（内容块的数组）、`labels`（可选） | `{"session": <编号>}` | 拒：`Stopped` |
| `Erase` | `label`、`reason`（`Erased` 或 `Withdrawn`） | `{"sessions": <个数>, "events": <条数>, "blobs": <个数>}` | 照常 |
| `Pair` | `payload`、`proof`（都是 base64） | `{"host_proof": <base64>}` | 照常 |
| `AddDevice` | `by`、`payload`、`signature`（都是 base64） | `{}` | 照常 |
| `RemoveDevice` | `device` | `{}` | 照常 |
| `DeviceList` | 无 | `{"devices": [{"id","name","added_at_ms","added_by"}]}` | 照常 |
| `SecretPut` | `name`、`value`（base64）、`allow`（主机名的数组，可以空） | `{}` | 照常 |
| `SecretRemove` | `name` | `{}` | 照常 |
| `SecretList` | 无 | `{"secrets": [{"name","allow","added_at_ms"}]}`（不带值） | 照常 |

- `Deliver`：一条不指名会话的消息，按 {#route} 找会话再 `send`。`origin` 由宿主按来路填：本机 socket 和设备通道来的是 `User`。外部来源（`triggers/inbound.rs`）验过身份后在宿主内部走同一个 `route`，`origin` 是 `External{source}`，不经这条命令。
- `Erase`：做法见 {#erase} 8.2 第 10 条；审计里的 `device` 是发命令的设备，本机 socket 来的记 `local`。
- `Pair`：只在还没配对的连接上认，这种连接上也只认它一个命令；例外是第一台设备重发（{#devices} 9.1 第 3 条第 4 点第 1 步）：配对的回答丢了时那台设备已经登记，再连上来出示的是登记过的证书，这种连接上 `Pair` 也认（这时开机码一定已经用过或者没有，只可能走重发）。`payload`、`proof` 的写法和宿主的检查顺序见 {#devices} 9.1 第 3 条：没有能用的开机码（过期、作废；用过的只认重发）→ `Unauthorized`，`message` = `bad pairing code`；`proof` 不对或 `host_pin` 不对 → `Unauthorized`，`message` = `bad pairing proof`。`devices` 表是空的时候（第一次启动，或者设备删光之后）宿主生成开机码。
- `AddDevice`：`payload` 是 {#devices} 9.1 第 4 条那段字节，`by` 是签名的那台已登记设备；新设备的名字和证书摘要都在 `payload` 里，命令本身不另带。
- `RemoveDevice`：删掉之后那台设备的通道立刻断开。丢了设备靠它收回。
- `SecretPut`、`SecretRemove`、`SecretList`：只许设备通道和本机 socket；会话里的工具以沙箱用户身份跑，连不上这两条路。`value` 不进任何日志。

错误码（`err.code`）：`BadRequest`（不是合法的命令）、`NotFound`（没有这个会话、订阅、定时、设备、密钥）、`Rejected`（内核拒绝，`message` 是 `Reject` 的 Debug 写法；宿主自己的核对不过也用它，`message` 见 {#devices}）、`Stopped`（全部停下）、`Locked`、`Unauthorized`（签名、设备、开机码、配对证明不对）、`Internal`。

- `Session{command: Resume{cause: Approval}}` 只许从本机 socket 发；设备通道上必须用带签名的 `Approve`（{#devices}）。
- `Start` 的 `names` 由宿主按账户的配置填：工具、扩展的默认清单和角色换成名字，调 agent-std 里和命令行共用的那一份（{#p3-overview} 骨架 PR 第 4 条；规矩同 `14-phase2.md#p2-cli`），扩展清单最前面加 `stop`（{#stop-all}），紧跟着加 `limits`（{#p3-constraints} 第 6 行），不看配没配 `[ext.limits] daily_cost_micros`：没配时 `limits` 什么都不拦（{#p3-config} 第 2 条）。理由：会话的扩展清单在第一条事件里定死；配了才加的话，先开会话、后配每日上限、再重启 `agentd`，后台子会话就开了，而那个早先开的会话清单里没有 `limits`，它和它的子会话不受每日上限管。宿主开的每个会话（`Start` 和 {#route} 开的）都这样，用户不用自己列；宿主要加的名字账户的清单里已经有了，就从原处拿掉再加在这个位置，不重复加。子会话照抄父会话的清单（`14-phase2.md#agent-start` 第 5 步），所以也有这两个。`role` 写了就照 `--agent` 的规矩（`14-phase2.md#p2-cli`）。宿主的库里的会话都是宿主开的，或者是照抄父会话清单的子会话（命令行用不了 db 存储，写不进这个库），所以每个会话都有这两个扩展，打开时不用再查。例外是第 16 步开的会话（那时还没有这两个扩展）：第 17 步起换一个新的库，不接着用第 16 步的库（第 16 步的库里的会话不迁移）。
- 远程命令行（`crates/agent-cli/src/remote.rs`）是第 22a 步做的：它是一台设备，走设备通道（{#devices}），通道到第 22a 步才有。
  - 不设共享的协议包，也不往运行时里放宿主的类型：`remote.rs` 自己拼信封（`v`、`id`、`cmd`），里面的 `Command`、`Update` 用内核的收发类型。
  - 会不会走样由第 22a 步的端到端测试守：`crates/agent-host/tests/remote_cli.rs`（用 `agent_cli` 的库函数连一个真的 `agentd`；agent-host 对 agent-cli 是开发依赖，反过来不许）。
  - 第 16 步到 22a 之间要手动试宿主：本机 socket 是按行的 JSON，`socat` 之类直接连，`docs/host.md` 写一个例子。

守着它的检查：第 16 步，Phase 1 的 7 条验收经本机 socket 再过一遍（`crates/agent-host/tests/acceptance_via_host.rs`、`api_e2e.rs`）；第 22a 步，远程命令行连一个真的 `agentd` 走得通（`crates/agent-host/tests/remote_cli.rs`）。

## 2 进来的消息给谁 {#route}

是什么：外面进来的一条消息（设备发的、外部来源的）落到哪个会话。

1. 消息带标签 `task:<任务编号>`：给宿主表 `tasks(task, session)` 里对应的会话；表里没有 → 开一个新会话，记进表。
2. 否则：给这个账户的主助手会话（宿主表 `host_flags` 的 `main_session`）；没有就用角色 `lead` 开一个，记下编号。
3. 投递就是对那个会话 `send`；会话没开就先 `open`。

接口（`crates/agent-host/src/route.rs`）：

```rust
/// 决定一条进来的消息给哪个会话；必要时开会话。
pub async fn route(host: &Host, inbound: &InboundDraft) -> Result<SessionId, HostError>
```

守着它的检查：第 16 步的 `api_e2e.rs`（带标签、不带标签各一条）。

## 3 `Inbound` 的三种来源：定时、外部、后台子会话（P3-A） {#inbound-sources}

是什么：内核里没有“等”。所有异步的东西都以“进来一条消息”的形式回来，开新的一轮。

| 来源 | 谁发 | 落成的 `Inbound` |
|---|---|---|
| 定时 | 宿主的定时器到点 | `origin = Trigger{name}`，`content = [Text{<定时的 text>}]`，`labels = {"trigger:<name>"}` |
| 外部消息 | 宿主验过来源的身份之后 | `origin = External{source}`，按 {#route} 投递 |
| 后台子会话 | 宿主看到子会话停稳 | `origin = Assistant{session: <子会话>}`，`content = [Text{<结果原文>}]`，`labels` 见 {#erase} 8.2 第 12 条，发给父会话 |

### 3.1 定时和 `schedule` 工具 {#schedule}

1. 宿主表 `timers(name PRIMARY KEY, session, next_ms, every_ms, text)`。`every_ms` 为空就是一次性的。
2. 到点：标记“全部停下”在 → 不发，记一行运行日志；否则对 `session` 发上表的 `Inbound`（会话没开先 `open`），一次性的删掉，周期的把 `next_ms` 加 `every_ms`。
3. 虚拟机关着时错过的：开机后每个过期的定时只补发一次，不按错过的次数补。
4. `schedule` 工具（`crates/agent-personal/src/tools/schedule.rs`）：向宿主登记一个定时，立刻返回。

```rust
/// 宿主交给 `schedule` 工具的口：登记、删除定时。
#[async_trait]
pub trait TimerSink: Send + Sync {
    async fn add(&self, timer: TimerSpec) -> Result<(), String>;
    async fn remove(&self, name: &str) -> Result<(), String>;
}
```

   - 参数：`name`（`[A-Za-z0-9_-]{1,64}`）、`at`（RFC 3339 时间）或 `in_minutes`（整数 ≥ 1）或 `every_minutes`（整数 ≥ 1），三选一；`text`（到点发回来的话）。
   - `inspect`：`Shared`，`External`（改宿主的状态；全部停下时会被拦），`paths = []`，`summary` = `schedule <name>`。
   - 成功返回 `Ok`，文字 `scheduled <name> for <RFC 3339 时间，UTC>`。目标会话就是调用它的会话。

### 3.2 后台子会话 {#background}

1. `agent` 工具加可选参数 `background`（布尔，默认 `false`）。只在 `agents` 扩展的配置里 `background` 是 `true` 时可用；配置里没有这个键，带 `background = true` 的调用 `inspect` 报 `background is only available in agentd`；这个键是 `false`，报 `background is only available when [ext.limits] daily_cost_micros is set`。`background` 这个键不从配置文件生效：`agentd` 建运行时时在 `RuntimeOptions.ext` 的 `agents` 表里把它设好（不管文件里怎么写）：配了 `[ext.limits] daily_cost_micros` 设成 `true`，没配设成 `false`（不替用户编一个默认的每日上限）；管每日上限的扩展 `limits`（`crates/agent-personal/src/ext/limits.rs`）和这一条同在第 17 步做，开了后台子会话就有它管；命令行建运行时时把它从 `agents` 表里去掉（`11-cli.md#open` 第 11 步多一行，第 17 步的主干卡改 `crates/agent-cli/src/open.rs`）。所以 `config.toml` 里写了也没用：命令行下总是没有这个键，`agentd` 里总是有。理由：`openagent` 和 `agentd` 读同一份 `config.toml`，命令行没有人替后台子会话送回结果。第 17 步让 `agents` 扩展的配置多认一个键 `background`（布尔；没有这个键和 `false` 分开记，见上面两句报错）；不是布尔 → `ExtError{message: "[ext.agents] background must be a boolean"}`。
2. `background = true`：照 `14-phase2.md#agent-start` 开子会话、发任务，不等；`child_started` 的 `data` 多一个键 `"background": true`（`agents` 扩展重建备忘和 `on_event` 都不把带这个键的记进 `started`：后台子会话的结果由宿主交回，不算“待续”，钩子 1 不对它提示）；立刻返回 `Ok`，文字 `sub-agent session <C> started in the background; you will get a message when it finishes`。工具这时不关子会话（谁关见第 3 条）。
3. 宿主订阅每个在跑的会话；看到 `Custom{owner: "agents", kind: "child_started", data.background: true}` 就订阅那个子会话。子会话停稳后，宿主对父会话发 `Inbound{origin: Assistant{session: C}, content: [Text{<结果原文>}], labels}`；结果原文和同步时 `Ok` 或 `Error` 的文字逐字相同（`14-phase2.md#agent-result`）；`labels` 是子会话里最后一条 `AssistantMessage` 的 `labels`（{#erase} 8.2 第 12 条；第 17 步就照这样写，第 18 步之前运行时还不填标签，这里自然是空集）。宿主把这条 `Inbound` 交给父会话之后关掉子会话（`close`，`14-phase2.md#p2-close`）；别的情况由空闲卸载兜底。子会话的用量另记在子会话里，不经 `add_usage`（工具已经返回）；每日上限按账户算所有会话（{#p3-constraints}）。
4. 父会话正在跑时这条 `Inbound` 排队（T1），父会话停着时只落盘，不自己开跑（全部停下的规矩同样管）。
5. 个数和花费（第 17 步改 `tools/agent.rs`、`ext/agents.rs`）：
   1. `inspect`：带 `background = true` 的调用，`concurrency` 一律是 `Exclusive`（它立刻返回，串着跑不费时间；这样同一个父会话不会有两个调用同时算下面这笔账）。
   2. `agents` 扩展的会话备忘（`14-phase2.md#agents-ext`）多两项，只在 `agentd` 进程里，不落盘；`assemble` 重建备忘时这两项原样留着（同一个进程里父会话卸掉再打开，在跑的后台子会话还在）：
      - `background`：还没停稳的后台子会话 → 开它时定的上限（`Option<u64>`，就是它的 `max_cost_micros`），按开的先后；
      - `background_spent`：已经停稳的后台子会话实际花掉的总数（`u64`，加到 `u64::MAX` 为止）。
   3. `run` 照 `14-phase2.md#agent-start` 做第 1–3 步；第 3 步之后先查这个会话是不是顶层会话：第 2 步读到的 `parent` 有值（第 3 步的深度 `d` 不小于 1，这个会话自己是子会话）→ `Error` `background sub-agents can only be started by a top-level session`（`inspect` 拿不到会话，所以在 `run` 里查）。理由：后台子会话的结果由宿主交回开它的会话，而子会话一停稳就被关，孙会话的结果没人接；花费也因此有了界（第 7 点）。再做第 4、5 步，然后先问状态：对 `background` 里的每个子会话 C，按开的先后：
      1. `ctx.rt.status(&C)` 是 `Ok(Running)` → 还在跑，留着。
      2. 别的（`Ok(停稳的状态)`；`Err(NotOpen)`：宿主交回结果之后已经关了它）→ 读它实际花掉的：`ctx.rt.subscribe(&C, 1)`，读到这条订阅的 `head()`，把读到的 `Usage` 的 `cost_micros` 加起来（`Lagged{resume_from}` 照 `14-phase2.md#agent-result` 第 1 步重新订阅）。`subscribe` 回 `NotOpen`，或者流在读到 `head()` 之前就结束了（宿主正好关了它）→ 先 `ctx.rt.open(<配置的 store>, &C, Overrides{model: None, ro_roots: <备忘里的 ro_roots>, ask: AskMode::Deny, root: None})`，再照上面读，读完 `ctx.rt.close(&C)`（出错不管）。读到了：把 C 从 `background` 拿掉，读到的数加进 `background_spent`。
      3. `open` 回 `Err(Store(Locked{..}))`（别处正打开着它）→ 当还在跑，留着。别的错误 → 读不到，把 C 拿掉，按它的上限加进 `background_spent`（上限是 `None` 加 0）。
   4. 个数：`background` 里剩下的个数 `>= max_concurrency`（`[ext.agents]` 现成的键）→ `Error` `too many background sub-agents still running (max <max_concurrency>)`。
   5. 预算，代替 `14-phase2.md#agent-start` 第 6 步里定 `max_cost_micros` 的那两种情况（`max_steps = None` 照旧；父会话的 `limits` 记作 L；`spent` 是 `14-phase2.md#agent-start` 第 2 步读到的父会话已花）：
      - `L.max_cost_micros` 有值：`remaining = L.max_cost_micros − spent − background_spent − background 里各上限之和`（不够减就是 0；有一个上限是 `None` 也是 0）；`child = remaining / max_concurrency`（整数除）。`child == 0` → `Error` `no budget left for a sub-agent: the parent session has used its cost limit`（就是现有的那句）。子会话的 `max_cost_micros = Some(child)`。
      - 没有值：子会话的 `max_cost_micros = None`，只受第 4 点的个数和每日上限管。
   6. 接着做 `14-phase2.md#agent-start` 第 7–12 步。第 8 步 `start` 成功后马上把 C 和它的上限放进 `background`；第 12 步发任务出错时把 C 从 `background` 拿掉（子会话照那一步的收尾关掉）。
   7. 老实写明（写进用户能看到的说明）：父会话自己的上限数的是自己的用量（含前台子会话经 `add_usage` 记进来的；后台子会话的用量不经 `add_usage`）；它开的后台子会话合起来另有一份同样大小的上限（上面的 `remaining`）；后台子会话自己开的前台子会话经 `add_usage` 记在那个后台子会话的账上，也在这一份里。后台子会话只有顶层会话能开（第 3 点），所以合起来最多两倍，另加每个会话最后一步的超出（预算在每一步之前查）。管总量的仍是每日上限（{#p3-constraints} 第 6 行），所以没配每日上限不开后台子会话（第 1 条）。备忘只在进程里：`agentd` 重启之后从零记起，重启前开的、还在跑的后台子会话不算进去，这一段也只有每日上限管。

守着它的检查：第 17 步，没人连接时定时任务照常跑完（`crates/agent-host/tests/always_on.rs`）；后台子会话（`always_on.rs`）：没配 `[ext.limits] daily_cost_micros` 时带 `background = true` 的调用被拒；子会话里带 `background = true` 的调用被拒（`background sub-agents can only be started by a top-level session`）；同一个父会话没停稳的后台子会话到了 `max_concurrency` 个，再开被拒；一个停稳之后它实际花掉的挪进总数，新子会话的上限照第 5 条的公式算。

## 4 全部停下（P3-B） {#stop-all}

是什么：用户一键让这个账户的 agent 不再做有副作用的事、不再开子会话；只读的事照常跑；不发 `Cancel{Now}`，已经开始执行的调用跑完为止（第 2 条第 4 点）。

1. 宿主表 `host_flags` 的 `stopped`：`StopAll` 写 `true`，`Unstop` 写 `false`。写进库才回 `ok`，重启后仍然停着。
2. 标记在的时候：
   1. 闸门：宿主登记扩展 `stop`（`crates/agent-host/src/stop.rs`），宿主开的每个会话的扩展清单最前面都是它。钩子 2：标记在、并且调用的 `effect` 不是 `ReadOnly`，或者调用的是 `agent` 工具（`CallView.name` 是 `agent`，带不带 `background`、`resume` 都算：开子会话、续子会话也是“开”、“续”）→ `Deny{reason: "all work is stopped by the user"}`；否则 `Allow{reason: ""}`。
   2. 不开、不续、不触发：`Start`、`Open`、`Deliver`、`Session{Send}`、`Session{Resume}`、`Approve` 回 `Stopped`；模型用 `agent` 工具开、续子会话被钩子 2 拒（第 1 点）；定时到点不发；后台子会话停稳后的回报照样落盘到父会话，但父会话不会因此开跑（它在跑就排队，下一轮的调用照样被闸门拦）。
   3. 已经在跑的会话不打断：只读的调用照常做完；要写的和 `agent` 调用被拒，模型会看到 `Denied`。
   4. 边界：标记设上之前已经过了闸门的调用（正在执行的，和同一批里已经放行、排着等执行的）不打断，跑完为止。要立刻打断某个会话，对它发 `Session{command: Cancel{Now}}`（标记在的时候 `Cancel` 照常收，见 {#host} 命令表）。标记设上之前已经开着的子会话（前台的属于那个正在执行的 `agent` 调用；后台的照常跑到停稳）照样调模型、花钱，它们要写的调用和 `agent` 调用照样被拒（子会话的扩展清单照抄父会话的，最前面也是 `stop`）。理由：只读的事要照常能看；一刀全取消会丢掉正在做的只读工作。
3. `Unstop` 不自动续任何会话。

接口：

```rust
/// 全部停下的标记（P3-B）：读写宿主表；`stop` 扩展和宿主命令都看它。
pub struct StopFlag {}
impl StopFlag {
    pub fn is_set(&self) -> bool;
    pub async fn set(&self, on: bool) -> Result<(), HostError>;
}
```

守着它的检查：第 17 步，全部停下后重启，没有东西自己跑起来（`crates/agent-host/tests/stop_all.rs`）；标记设上时正在执行的调用跑完，对那个会话发 `Cancel{Now}` 立刻停（`stop_all.rs`）；标记在时 `agent` 调用被拒（`stop_all.rs`）；PRD 五例里“停下之后不自己跑”那一条在内核向量里已经钉住（`docs/02-architecture.md` 第 14 节 G1）。

## 5 开机恢复、看门、并发槽、长会话 {#host-runtime}

### 5.1 开机恢复 {#boot-recover}

1. 标记“全部停下”在：不打开任何会话；发一条通知，类别 `stopped`。
2. 否则：宿主表 `sessions` 里状态不是 `Idle`、`Ended` 的会话，逐个 `open`（运行时发 `Recover`，T14）。
3. 自动 `continue_` 的条件，两条都要：这次 `Recover` 没有落任何 `ToolResult{Unknown}`；恢复后的状态是 `Interrupted{Crashed}`。
4. 不满足的只通知（类别 `needs_attention`），不续：结果不明的不自动重跑（I3）。

### 5.2 看门 {#watchdog}

1. 每 60 秒查一次：状态是 `Running`、最后一条落盘事件的 `at_ms` 比现在早 `agentd.toml` 的 `watchdog_minutes` 分钟（默认 30，{#p3-config}）以上 → `Cancel{Now}`，通知类别 `stuck`。
2. 只看落盘事件，不看 `Progress`。

### 5.3 并发槽 {#slots}

1. 同时在跑的会话数上限是 `agentd.toml` 的 `max_running`，默认 4（{#p3-config}）；满了的开跑请求按先来先到排队。会话停稳就放掉槽。
2. 屏（浏览器实例）最多 3 个；一个浏览器会话占一个，停稳时放掉。
3. 一个登录账号（保险箱里的一条凭据）同一时间只给一个会话用：第二个会话要用时，`browser` 工具返回 `Error` `login <name> is in use by another session`。

守着它的检查：第 17 步 `crates/agent-host/tests/recover.rs`（有 `Unknown` 不自动续；没有的自动续）、`always_on.rs`（看门、槽）。

### 5.4 长会话 {#long-session}

1. 主助手的会话不换编号、不分段；日志格式和内核都不动。
2. 内存：驱动只留最后一次压缩边界之后的事件（从 `Compacted.upto + 1` 那条起），更早的事件订阅补发时从 Store 读。内核 `view` 的入参约定允许这样的后缀（`03-kernel-view.md`），所以内核不用改。执行器读日志只有三种读法（经 `view`、经 `find_call`、从后往前按事件种类找），都不按下标取。第三种找最后一条用量时碰到 `Compacted` 就停（`05-runtime-driver.md#prepare` 第 3 步），所以在后缀上找和在整段上找结果一样。这是第 17 步对 `crates/agent-runtime/src/driver.rs` 的内部改动，接口不变。
3. 打开：`open` 照旧从 seq 1 折叠状态，边读边折，不把整段留在内存里。实测 5 MB 的日志折一遍 3.8 毫秒；一年的量（1 到 2 GB）是秒级。到分钟级之前不做状态快照。
4. 保留：日志不自动删。用户按来源擦（{#erase}）。

守着它的检查：第 17 步 `always_on.rs`：连着压缩三次之后，驱动内存里最早的一条事件的 seq 等于最后一次 `Compacted.upto + 1`；从 seq 1 订阅仍然补得出全部事件。

## 6 钥匙 {#keys}

是什么：库加密盘、设备通道、保险箱要的钥匙都从一个口拿。开发模式读本地文件，第 22b 步换成验明运行环境之后领取。

```rust
/// 钥匙的来源（P3-8）：`keys.rs`。
#[async_trait]
pub trait KeyProvider: Send + Sync {
    /// 按用途取一把钥匙；拿不到时宿主不启动。
    async fn key(&self, purpose: KeyPurpose) -> Result<SecretBytes, KeyError>;
}
pub enum KeyPurpose { Disk, Vault, Channel }
```

1. 开发模式（`DevKeys`）：读 `~/.open-agent/keys/<用途>.key`（32 字节，权限必须是 0600，否则报错不启动；查权限的平台代码在 `crates/agent-host/src/os.rs`）；不存在就生成一把写进去。
2. 验明环境后领取（`AttestedKeys`）：属第 22b 步，放 `crates/agent-host/src/keys_attested.rs`（标 `[22b]`）。P3-0 不建这个文件；第 22b 步的主干卡建它并接线。`keys.rs`（标 `[P3-0→16]`）只留 `KeyProvider`、`KeyPurpose` 和第 16 步的那一种来源 `DevKeys`。先拿到运行环境的证明，再向钥匙服务领取；证明不过就拿不到，宿主不启动。
3. `SecretBytes` 是保险箱的类型（{#vault}）。
4. 保密程度分阶段，写进用户能看到的说明，不许不带条件地说“谁也看不到内容”：第 22b 步之前钥匙是虚拟机磁盘上的本机文件（`DevKeys`），能读这台虚拟机的磁盘或内存的人（云厂商、有虚拟机权限的员工）拿得到钥匙，也就看得到库里的内容；第 22c 步之前模型厂商看得到发给模型的全部内容（遮盖扩展只换掉本会话用过的密钥，{#vault} 10.2 第 6 条）。第 22b、22c 步都做了，员工、云厂商、模型厂商才都看不到内容。控制面在哪个阶段都看不到明文（{#control}）。

守着它的检查：第 22b 步，关机再开机接着跑。

## 7 数据库存储 db {#db-store}

是什么：个人版的 `Store` 实现（`crates/agent-personal/src/store/db.rs`），SQLite，库文件放在加密盘上，开安全删除。账户内有一个总顺序（`feed`）。

表：

```sql
PRAGMA secure_delete = ON;
CREATE TABLE sessions (id TEXT PRIMARY KEY, started_at_ms INTEGER NOT NULL, root TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE events (session TEXT NOT NULL, seq INTEGER NOT NULL, feed INTEGER NOT NULL UNIQUE, body TEXT NOT NULL, PRIMARY KEY (session, seq));
CREATE TABLE feed (feed INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT NOT NULL, seq INTEGER NOT NULL);
CREATE TABLE blobs (session TEXT NOT NULL, hash TEXT NOT NULL, media_type TEXT NOT NULL, len INTEGER NOT NULL, data BLOB, gone TEXT, PRIMARY KEY (session, hash));
CREATE TABLE withheld (session TEXT NOT NULL, seq INTEGER NOT NULL, body TEXT NOT NULL, PRIMARY KEY (session, seq));
```

1. `events.body` 是这条事件的 JSON，和 jsonl 的一行逐字相同。
2. `append`：一个事务里写完一批（`events` 和 `feed`），要么都在要么都不在（R13）。
3. 锁：只有 `agentd` 一个进程用这个库；`lock` 在进程内按会话记，第二个拿锁的是 `Locked`。
4. `blobs.gone` 不为空时 `data` 为空，读出来是 `Gone(<gone 的值>)`。
5. Phase 1 的 Store 一致性测试（testkit 的 Store 套件）对 db 原样跑一遍。
6. 宿主自己的表放在同一个库里：`host_flags(key PRIMARY KEY, value)`、`timers`、`tasks`、`devices`、`device_payloads`（{#devices} 9.1 第 4 条）、`approvals`、`erase_audit`、`notifications`。

守着它的检查：第 16 步（Store 套件对 db 跑过、7 条验收经宿主）；第 18 步（擦除）。

## 8 擦除和收回（P3-D） {#erase}

是什么：按来源标签把内容从日志里拿掉，结构不动。

### 8.1 接口

`P3-G01` 给 `crates/agent-runtime/src/traits.rs` 的 `Store` 加一个带默认实现的方法，`StoreError` 加一个变体；已有的 Store 不用改：

```rust
    /// 按标签擦除或收回（P3-D）：命中的事件里的内容原地换成 `Gone{reason}`，结构不动。默认不支持。
    async fn erase(&self, id: &SessionId, req: &EraseRequest) -> Result<EraseReport, StoreError> {
        let _ = (id, req);
        Err(StoreError::Unsupported)
    }

/// 擦除的请求：哪个标签，换成哪种 `Gone`（只许 `Erased` 或 `Withdrawn`）。
pub struct EraseRequest { pub label: String, pub reason: GoneReason }
/// 擦除的结果：动了哪些事件、哪些内容块。
pub struct EraseReport { pub events: Vec<Seq>, pub blobs: Vec<String> }

// StoreError 加：
    /// 这个 Store 不支持擦除（jsonl、MemStore）。
    Unsupported,
```

### 8.2 规则

1. 看四种事件的 `labels`：`Inbound`、`ToolResult`、`AssistantMessage`、`Compacted`。含 `req.label` 的算命中。
2. 命中的事件里换内容，结构不动（条数、seq、种类、调用编号、状态字段都不变）：
   - `content`、`summary` 里的每个块：`ToolCall` 块留 `id`、`name`，`args` 换成 `{}`，`raw` 去掉；别的块（`Text`、`Image`、`Thinking`、`Ref`、`Opaque`、`Unknown`）整个换成 `Gone{reason}`。
   - 被换掉的 `Ref` 指向的内容块：`data` 清空，`gone` 写原因。
3. 收回（`Withdrawn`）= 先标记不可用但先留着：原内容挪进 `withheld(session, seq, body)` 表，事件里照 2 换掉，读出来是 `Gone{Withdrawn}`；擦除（`Erased`）不留原内容。Phase 3 不提供“恢复收回的内容”的命令。
4. `AssistantMessage.labels` 由运行时填成“这次发给模型的视图里所有标签的并集”，所以擦一个来源，从它得出的回答也一起擦掉。
5. 派生内容：`Compacted` 的 `labels` = 被概括的内容的标签并集，命中就一起换；记忆条目带来源标签，命中的置为失效（{#memory}）。下一次调模型前压缩器重做摘要，落一条新的 `Compacted`。

   标签由运行时在第 18 步填，Provider 和压缩器不经手：
   - `ModelDone.labels` = 这次发给模型的视图里每一条的来源事件的 `labels` 的并集（`05-runtime-driver.md` 里现在写的是空）。
   - `Compaction.labels` = 被概括的那些条的来源事件的 `labels` 的并集（`05-runtime-driver.md` 里现在写的也是空）。
   - `ToolResult.labels` = 工具给的标签，并上发起这次调用的 `AssistantMessage.labels`；出错的结果（`ToolOutcome::Error` 不带标签）只有后一半。
   - 改的文件：`crates/agent-runtime/src/effects/model.rs`、`effects/prepare.rs`、`effects/exec.rs`，连同它们的测试。Phase 1、2 的测试里输入都不带标签，并集是空，期望值不变。
   - 个人版压缩器要认“必须留”的条目，靠 `CompactCtx.labels`（P3-0 加）。
6. `Custom.data` 没有标签，不按标签擦（第 11 条说的两种事件除外；它们不是 `Custom`）。
7. Phase 3 之前的会话（jsonl，没有来源标签）不能按标签擦：`erase` 返回 `Unsupported`。
8. 管不到的，写进用户能看到的说明：厂商那边的副本、磁盘上的残留、整盘回滚（回滚到的那一刻之后已经做过的外部动作，例如发邮件、付款，恢复后可能被再做一遍）；出错的文字（`Suspended{Interrupted{Failed{message}}}` 的 `message`、`Custom{owner: "runtime", kind: "hook_failed"}` 里的 `message`）没有标签，不擦；闸门判不合法的调用，结果里的出错文字可能带参数的片段，没有标签，不擦（第 11 条）；运行时的诊断出口（`05-runtime-driver.md` 的 `diagnostics`）写出去的东西不擦。
9. 审计：宿主表 `erase_audit(at_ms, device, label, reason, sessions, events, blobs)`，不进会话日志。
10. 擦除前，宿主对每个含这个标签的会话：在跑的先 `Cancel{Now}`，等停稳，`close`；然后 `Store::erase`；原来开着的再 `open`（回来是 `Interrupted{Cancelled}` 的不自动续）。会话开着时 `erase` 拿不到这个会话的锁，返回 `Locked`。理由：驱动内存里、订阅的补发里还留着原文，不关掉就擦不干净。
11. 命中的 `AssistantMessage` 里的调用（它的 `ToolCall` 块的 `id`）在同一个会话的别的事件里留的拷贝，同一次 `erase` 一起处理：
    - `Suspended{reason: Approval{asks}}`：`asks` 里 `call` 是这些调用的那几项，`summary` 换成固定的一句：`Erased` 是 `[content erased at the user's request]`，`Withdrawn` 是 `[content withdrawn by its source]`（和 VW6 的占位话同一句）；`call`、`reason` 不动。
    - `Resumed{cause: Approval{decisions}}`：`decisions` 里 `call` 是这些调用、决定是 `Approve{edited_args: Some(..)}` 的，去掉 `edited_args`（写出来是 `{"type":"Approve"}`）；`Reject{note}` 不动（那是批准人自己写的）。
    - 动过的这两种事件也算进 `EraseReport.events`；收回（`Withdrawn`）时它们的原文同样挪进 `withheld`。
    - 结果不用另管：发起调用的 `AssistantMessage.labels` 并进了 `ToolResult.labels`（第 5 条），结果（连同 VW8 那句改过的参数）跟着一起命中。内核自己落的结果（`Denied`、`Skipped`、`Unknown`）标签是空的，不跟着命中；它们的内容是理由或空的，不带参数。闸门判不合法（`Invalid`）的调用，内核落的是 `ToolResult{status: Error, content: [Text{<出错文字>}], labels: 空}`（`02-kernel-rules.md` T5.invalid），也不跟着命中，可出错文字可能带参数的片段（例如 `resolve` 的报错带模型给的原路径）：列在第 8 条“管不到的”里。
    - 重放时读到这些占位怎么办见 8.3 第 6 条。
12. 标签跟着内容进出子会话（第 18 步改 `crates/agent-std/src/tools/agent.rs`；Phase 2 写的是空集）：
    - 进：`agent` 工具读父会话时（`14-phase2.md#agent-start` 第 2 步；续跑时 `14-phase2.md#agent-resume` 照做同一步）多记一样：含 `ToolCall{id == ctx.call}` 的那条 `AssistantMessage` 的 `labels`（它在 `ToolStarted` 之前落盘，一定读得到）。给子会话发的消息（`14-phase2.md#agent-start` 第 11 步的第一条消息；续跑时带 `task` 发的那条）`labels` 都是它。`SessionConfig.labels` 照旧是父会话的会话级标签。
    - 出（前台）：结果是 `Ok` 时，`labels` = 子会话里给出 `<回答>` 的那条 `AssistantMessage`（`14-phase2.md#agent-result` 第 2 步取的那一条）的 `labels`，没有这样的消息就是空集。`Error`、`Unknown` 不带：`ToolOutcome` 这两种没有标签字段，文字是固定的句子和会话编号，不含子会话的内容。运行时照第 5 条再并上发起调用的那条消息的标签。
    - 出（后台）：宿主发给父会话的那条 `Inbound`（{#background} 第 3 条）带 `labels` = 子会话里最后一条 `AssistantMessage` 的 `labels`（和结果原文里 `<回答>` 取的是同一条；没有就是空集）；结果是 `Error` 的那几种也照这样带。这是宿主自己的代码，第 17 步就照这样写。
    - 不改类型：工具本来就从 seq 1 订阅父会话、读到自己的 `ToolStarted`；`ToolCtx` 不加字段。
    - 这样按标签擦时，收到过这份内容的子会话（第一条消息带着这个标签，它之后的回答的标签是视图的并集）也在第 10 条“含这个标签的会话”里，父会话里交回来的结果也命中。

### 8.3 对重放和 golden 的影响

1. 不加事件种类（11 种不变），也不加“内容被收回”的占位事件；“内容没了”的记号就是 `Gone` 块。
2. 重放：状态不读内容（I6，状态里也没有出错文字），擦之前和擦之后 `evolve` 折出来的状态相同，`decide` 的结果相同。
3. 视图：`view` 是日志的纯函数；换过的内容在视图里是 VW6 的占位话（`[content erased at the user's request]`、`[content withdrawn by its source]`）。I7 对换过内容的日志照样成立；这一次发给模型的前缀和上次不一样，厂商的缓存失效一次。
4. golden：Phase 0–2 的 golden 日志不含擦除，不改。内核已有的 I6 性质测试（把每条 golden 日志的全部内容换成 `Gone`，状态和 `decide` 不变）就是这条的内核侧保证。
5. “模型当时看到了什么”按设计还原不出来，还原出来是占位话。
6. 8.2 第 11 条动的两处：
   - 状态不读 `summary`、`edited_args`（I6），擦之前和擦之后 `evolve`、`decide` 的结果照样相同；视图也不读它们（VW8 那句是执行时写进结果的，结果照 8.2 第 2 条换）。
   - 闸门找有效参数（`05-runtime-driver.md#gate` 的“找调用”）：去掉 `edited_args` 之后落回 `ToolCall.args`，那时已经是 `{}`。被擦的调用要么已经执行过，要么被 8.2 第 10 条的 `Cancel{Now}` 收了尾（落 `Skipped` 或 `Unknown`），不会再过闸门。
   - 例外：擦除时会话停在等批准，等批的调用就在命中的那条消息里（会话不在跑，8.2 第 10 条不发 `Cancel{Now}`）。重开之后它仍然停在等批准，`PendingApprovals` 和批准提示里的摘要是占位话；批了，工具拿到的参数是 `{}`，照常过闸门（缺必填参数的工具在 `inspect` 里判成不合法）。批准人看到占位话就该拒。宿主不替人拒：拒了之后会话会接着调模型，这不该由擦除引起。

守着它的检查：第 18 步，删掉一个来源后，它的内容和转述都不再出现在请求里；擦除之后重新打开的会话，订阅从 seq 1 补发的内容里没有被擦的原文；db 的测试：擦除前后状态相同、视图里出现占位话、派生内容失效；擦掉一条带调用的助手消息后，对应的 `Suspended{Approval}` 里那几项的 `summary` 是占位话、`Resumed` 里那几个调用没有 `edited_args`，状态和 `decide` 不变；子会话收到过某个来源的内容，按这个标签擦时，子会话里的原文和父会话里交回来的结果一起被擦（前台一例；后台一例，要第 17 步已经合进来）。

## 9 设备登记和带签名的批准（P3-C） {#devices}

是什么：用户的设备直接连宿主（不经控制面中转）；设备通道上的批准必须带设备的签名（本机 socket 上的 `Session{Resume{Approval}}` 不带签名，只有宿主用户连得上，{#host}）。

### 9.1 设备和通道

1. 设备清单只在宿主的库里：`devices(id PRIMARY KEY, name, public_key, cert_pin, added_at_ms, added_by)`。
2. 每台设备一把 ed25519 钥匙，私钥不出设备。
3. 第一台设备用开机码配对（宿主命令 `Pair`，{#host}）：
   1. 开机码：`devices` 表是空的时候宿主生成。16 个字符（RFC 4648 的 base32 字母表，`A`–`Z`、`2`–`7`，大写，80 比特，取自系统的安全随机数），只打印到虚拟机控制台，不写进运行日志（运行日志只记结构，{#p3-constraints} 第 1 行）；15 分钟内有效，用一次就失效，错满 5 次作废。过期或作废之后 `devices` 表仍是空的，宿主再生成一个新的，照样只打印到虚拟机控制台。开机码不上网：设备不发它，只拿它当 HMAC 的密钥。
   2. 公钥摘要（`host_pin`、`cert_pin`，`devices.cert_pin` 也是这个写法）：证书里 SubjectPublicKeyInfo（DER）的 SHA-256，写成 64 个小写十六进制字符。
   3. 设备连上宿主（这时还没钉住宿主的证书），发 `{"type":"Pair","payload":"<base64>","proof":"<base64>"}`：
      - `payload` 解出来的字节是一个 JSON 对象，正好五个键：`host_pin`（设备在这条连接上看到的宿主证书的公钥摘要）、`device`（新设备的编号）、`name`、`public_key`（ed25519 公钥，base64）、`cert_pin`（设备自己证书的公钥摘要）。
      - `proof` = HMAC-SHA256（密钥 = 开机码 16 个字符的 ASCII 字节；消息 = `payload` 这个字符串本身的字节，也就是解码之前的 base64 文字，下面叫“`payload` 的原始字节”）。
   4. 宿主的顺序，任何一步不过就拒：
      1. 开机码没生成、过期、作废 → `Unauthorized`，`bad pairing code`。开机码已经用过（第 5 步）→ 只认重发：还在它原定的 15 分钟有效期里，`payload` 的原始字节的 SHA-256 等于登记时记下的那个，并且用这个开机码对 `payload` 的原始字节算的 HMAC-SHA256 等于 `proof` 解出来的字节（定长时间的比较）→ 不改任何状态（不写库，不记错），照第 5 步的算法再算一遍 `host_proof` 回给设备（和第一次的逐字节相同）；别的 → `Unauthorized`，`bad pairing code`，不记错。
      2. 用开机码对 `payload` 的原始字节算 HMAC-SHA256，和 `proof` 解出来的字节比（定长时间的比较）：不等或 `proof` 不是合法的 base64 → `Unauthorized`，`bad pairing proof`，记一次错。
      3. 解析 `payload`（base64 解码，再严格解析 JSON，多键少键都拒）：不过 → `BadRequest`，`bad pairing payload`。
      4. `host_pin` 不等于宿主自己证书的公钥摘要 → `Unauthorized`，`bad pairing proof`，记一次错。
      5. 在一个事务里把开机码记成用过、把设备写进 `devices`（`added_at_ms` = 宿主现在的时间，`added_by` = `pair`），再回 `{"host_proof": <base64>}`：`host_proof` = HMAC-SHA256（密钥 = 开机码的 ASCII 字节；消息 = ASCII 字节 `openagent-pair-host-v1` 后面直接接 `payload` 的原始字节）。宿主把这段 `payload` 的原始字节的 SHA-256（小写十六进制）记在开机码的同一处，和用过的开机码一起留到开机码原定的 15 分钟有效期满（第 1 步的重发用），到期就删；生成新的开机码时，旧的这两样一起删掉。
      - 记的错满 5 次，开机码作废（之后的 `Pair` 在第 1 步就拒）。只有还没用过的开机码记错；用过的开机码在第 1 步就答完，不记错。
   5. 设备用开机码算同一个 HMAC 核对 `host_proof`：不对就放弃这次配对（不钉住宿主证书，断开这条连接）；对了才钉住宿主证书（记下 `host_pin`）。
      - 回答在路上丢了（断网，或者被截下）：宿主这边这台设备已经登记、开机码已经用过，设备却还没钉住宿主证书。设备在开机码原定的 15 分钟有效期里重新连上、重发同一个 `Pair`（逐字节相同的 `payload` 和 `proof`），宿主不改任何状态，回同一个 `host_proof`（第 4 点第 1 步），设备照上面核对、钉住。重发之前，设备先核对这条新连接上宿主证书的公钥摘要等于 `payload` 里的 `host_pin`：不等就不发，断开。理由：重发的 `payload` 逐字节相同，宿主核不出新连接上有没有中间人，只能设备核；不核的话，中间人可以把重发转给宿主、把 `host_proof` 转回来，设备就在中间人的连接上当成配好了。
      - 过了 15 分钟还没拿到 `host_proof`，或者设备核对不过（照上面放弃了），而宿主那边已经登记了这台：在虚拟机里经本机 socket 发 `RemoveDevice` 删掉这台（编号用 `DeviceList` 看），`devices` 表又是空的，宿主生成新的开机码（只打印到虚拟机控制台），重新配对。
   - 理由：主动中间人换了宿主的证书，设备看到的是中间人的证书，`host_pin` 对不上；中间人不知道开机码，改不了 `payload`（`proof` 会不对），也造不出 `host_proof`。
   - 边界（写进用户能看到的说明）：配对口露在网络上时，不知道开机码的人可以让开机码一再作废（每错 5 次换一个）。这只妨碍配上，不妨碍安全；第一台设备在信得过的网络里配。
4. 之后的新设备（宿主命令 `AddDevice`，{#host}）：要一台已登记设备对这段字节签名：一个 JSON 对象，正好六个键 `{"account": "<账户>", "device": "<新设备编号>", "name": "<名字>", "public_key": "<base64>", "cert_pin": "<新设备证书的公钥摘要>", "at_ms": <毫秒>}`。命令是 `{"type":"AddDevice","by":"<签名的设备编号>","payload":"<base64>","signature":"<base64>"}`，`payload` 解出来就是被签的那段字节。宿主的顺序，任何一步不过就拒：
   1. 找 `by`：没有 → `Unauthorized`，`unknown device`。
   2. 用 `by` 的公钥对 `payload` 解出来的原始字节验签（同 9.2，签名盖的就是这段字节本身）：不过 → `Unauthorized`，`bad signature`。
   3. 解析 JSON（严格：多键少键都拒）：不过 → `BadRequest`，`bad device payload`。
   4. `account` 不是这个账户，或者 `at_ms` 和宿主现在的时间相差超过 5 分钟（300000 毫秒，早了晚了都算）→ `Rejected`，`device payload does not match this account or is out of date`。
   5. 防重放：宿主表 `device_payloads(sha256 PRIMARY KEY, at_ms)` 记收到过的、还在有效期里的 `payload`（解出来的原始字节）的 SHA-256（小写十六进制）；`at_ms` 列存这段 `payload` 里的 `at_ms`（不是收到的时间），所以一段 `payload` 在第 4 步还认（前后 5 分钟，最长 10 分钟）的整段时间里，表里都留着它。先删掉 `at_ms` 小于宿主现在的时间减 300000 的行（这样的 `payload` 第 4 步已经拒了）；表里已经有这个摘要 → `Rejected`，`device payload was already used`；没有就记进去（后面哪一步拒了也留着）。
   6. `device` 已经在 `devices` 里 → `Rejected`，`device <device> is already registered`。
   7. 写进 `devices`（`added_at_ms` = 宿主现在的时间，`added_by` = `by`）。
   - 签名盖住 `name`、`cert_pin`：截到这段字节的人换不了证书摘要，配不进自己的证书。
   - 边界（写进用户能看到的说明）：已登记的设备不分主次，拿到一台的人可以删掉别的设备（`RemoveDevice`），再加自己的。丢了设备要尽快从另一台删掉它。
5. 通道：双向认证的 TLS（rustls）；双方证书在配对时钉住（宿主记设备证书的公钥摘要，设备记宿主的）。第 22b 步再把宿主证书和运行环境的证明绑在一起。
   - `AddDevice` 加进来的设备也钉住宿主：介绍它的那台设备（`by`）把宿主的地址和自己钉住的 `host_pin`（第 3 条第 2 点的写法）一起交给新设备（怎么交是客户端的事，例如二维码；这里只定交什么）。新设备第一次连宿主时核对宿主证书的公钥摘要等于这个 `host_pin`：不等就不连（断开，不发任何命令）；相等就钉住。宿主这边记的是签过名的 `payload` 里的 `cert_pin`（第 4 条）。
6. 本机 socket：权限 0600，并查对端 uid 等于宿主用户。

### 9.2 带签名的批准

1. 设备发 `{"type":"Approve","device":"<编号>","payload":"<base64>","signature":"<base64>"}`。
2. `payload` 解出来的字节是一个 JSON 对象，正好四个键：`account`、`session`、`of`（等批准的那条 `Suspended` 的 seq）、`decisions`（整份，含 `edited_args`；形状同 `ResumeCause::Approval.decisions`）。
3. 宿主的顺序，任何一步不过就拒，不交给内核：
   1. 找设备：没有 → `Unauthorized`，`message` = `unknown device`。
   2. 用设备的公钥对 `payload` 的原始字节验签（签名盖的就是这段字节本身）：不过 → `Unauthorized`，`bad signature`。
   3. 解析 JSON（严格：多键少键都拒）：不过 → `BadRequest`，`bad approval payload`。
   4. 核对 `account` 是这个账户、`session` 存在并且正在等批准、`of` 等于当前等批准的那条 seq：不一致 → `Rejected`，`approval does not match the pending request`。
   5. 交给内核 `Resume{Approval{of, decisions}}`；内核拒（例如 `StaleApproval`，旧版本的批准）→ `Rejected`。
4. 不引入“规范 JSON”：宿主不重新序列化，只验收到的字节。
5. 内核事件里不记签名。审计记在宿主表 `approvals(at_ms, device, session, of, payload_sha256)`。
6. 没有“只改不批”这个操作：改参数只能随批准一起（`edited_args`）。

### 9.3 通知 {#notify}

1. 通知只带类别，不带内容：`{"category": "<类别>"}`，经控制面推到设备。
2. 类别（封闭清单）：`approval_needed`、`finished`、`needs_attention`、`stuck`、`stopped`。
3. 设备收到后自己经通道连宿主取详情。

守着它的检查：第 22a 步，另一台设备批准能用；没签名或旧版本的批准被拒；配对时中间换了宿主的证书，配对失败（宿主回 `bad pairing proof`，设备不钉住那张证书）；配对的回答丢了，15 分钟内重发同一个 `Pair` 拿得到同一个 `host_proof`；开机码错满 5 次作废；同一段 `AddDevice` 的 `payload` 5 分钟内再发一次被拒（`device payload was already used`），已经登记的设备号被拒；`AddDevice` 加进来的新设备拿错的 `host_pin`，连不上。

## 10 保险箱（P3-E、P3-I） {#vault}

是什么：`agent-vault` 是一个库，跑在宿主进程里。它从不把明文交给会话；只提供“代办”的操作，明文只在这些调用的内部。模型的密钥是例外，单独走一条路（10.1 最后一条）。

### 10.1 接口

```rust
/// 密钥的字节（P3-12）：自己的薄包装，底层用 zeroize；drop 时清零。
/// 不实现 Debug、Display、Serialize、Clone。
pub struct SecretBytes {}

/// 保险箱的代办操作（`apply.rs`）。每次用都记一笔（`audit.rs`）。
pub struct Vault {}
impl Vault {
    /// 往浏览器的一个字段里填（P3-E）：只填进计划里写明的站点。
    pub async fn fill_field(&self, session: &SessionId, secret: &str, field: FieldTarget) -> Result<(), VaultError>;
    /// 带着密钥发一次 HTTP：目的地在这条密钥的白名单里，只许 https，不跟重定向。返回状态码和响应体，不返回请求头。
    pub async fn http_once(&self, session: &SessionId, secret: &str, req: VaultRequest) -> Result<VaultResponse, VaultError>;
    /// 用密钥签名。
    pub async fn sign(&self, session: &SessionId, secret: &str, bytes: &[u8]) -> Result<Vec<u8>, VaultError>;
    /// 遮盖扩展问：这段内容里有没有本会话用过的密钥。
    pub fn contains_used_secret(&self, session: &SessionId, text: &[u8]) -> bool;
}
```

- 密钥只能经设备通道或本机 socket 录入（宿主命令 `SecretPut`，{#host}；`intake.rs`），不经任何模型会话。
- 远程 MCP 是扩展 `remote_mcp`（`crates/agent-personal/src/mcp/remote.rs`，配置 `[ext.remote_mcp.servers.<名字>]` 的 `url`、`secret`，{#p3-config}）。它的 OAuth 令牌只在保险箱里：`secret` 是令牌的名字，`remote_mcp` 经 `http_once` 带上它。
- 核对目的地：主机名逐字相等（不做后缀匹配），端口相等，协议是 https。
- 一笔记录：`at_ms`、`session`、`secret`（名字，不是值）、`op`、`target`（主机名或站点）、`ok`。
- 模型的密钥是单独的一条路：模型条目写 `key = { vault = "名字" }`，`VaultSecrets`（`crates/agent-host/src/secrets.rs`，标 `[P3-0→20]`）取出明文交给 Provider（只有 Provider 调 `Secrets::get`）。`VaultSecrets` 对 `KeyRef::Vault(名字)` 从保险箱取，对 `KeyRef::Env(..)` 照 `EnvSecrets` 取。第 16–19 步宿主建运行时用 `EnvSecrets`；第 20 步的主干卡把它换成 `VaultSecrets`。能走这条路的密钥由可信层的模型条目点名，沙箱里的会话改不了那份配置。明文在 Provider 里是普通的 `String`，用完就丢；HTTP 客户端里的那份副本清不掉，这一点写进用户能看到的说明。

### 10.2 防泄露（逐条）

| # | 防什么 | 做法 | 在哪 |
|---|---|---|---|
| 1 | 打日志、调试打印带出明文 | `SecretBytes` 不实现 `Debug`、`Display`、`Serialize`、`Clone` | `agent-vault` |
| 2 | 用完留在内存里 | drop 时用 zeroize 清零 | `agent-vault` |
| 3 | 被换到交换区 | 密钥所在的页 `mlock`；虚拟机不配交换区，或交换区加密 | `mlock` 在 `crates/agent-vault/src/os.rs`；虚拟机镜像 |
| 4 | 崩溃转储带出内存 | `agentd` 启动时 `RLIMIT_CORE = 0` | `crates/agent-host/src/os.rs` |
| 5 | 同一用户的进程读内存 | Linux 上 `PR_SET_DUMPABLE = 0`（同 uid 也不能 ptrace） | `crates/agent-host/src/os.rs` |
| 6 | 进了会话日志或模型请求 | 不把明文交给会话；遮盖扩展 `redact` 在钩子 3 问 `contains_used_secret`，命中的换成 `Gone{Redacted}` | `ext/redact.rs` |
| 7 | 进了流式输出 | 遮盖扩展声明 `redacts = true`，运行时不发工具输出的 `Progress`（R16） | `ext/redact.rs` |
| 8 | 被重定向带到别处 | 带密钥的请求不跟重定向 | `apply.rs` |
| 9 | 填进计划外的网站 | 目的地白名单，逐字比主机名 | `apply.rs` |
| 10 | 沙箱里的工具读保险箱的文件 | 沙箱用户读不到保险箱的文件、库、socket（{#sandbox}） | 虚拟机的用户和权限；socket 的权限和查对端 uid 在 `crates/agent-host/src/os.rs` |

- 第 4、5 条和 `mlock` 做不到时，`agentd` 不启动。
- 外部审计要求时，保险箱拆成单独的进程（接口已经是代办的方法，挪出去只换传输）。
- 一个账户一台虚拟机，不共用磁盘；控制面看不到明文（P3-I）。别的人看不看得到内容分阶段，见 {#keys} 第 4 条。

守着它的检查：第 20 步，埋一个假秘密，日志、请求、通知、`Progress`、崩溃转储里都搜不到；秘密填不进计划外的网站。

## 11 沙箱和浏览器（P3-E、P3-I） {#sandbox}

是什么：工具在另一个系统用户下跑，读不到保险箱和数据库。

1. 三个系统用户：宿主用户（跑 `agentd`，拥有库、保险箱、socket）；沙箱用户（跑工具的进程和文件操作）；浏览器用户（跑浏览器）。
2. 沙箱 Env（`crates/agent-personal/src/env/vm.rs`）：自己实现 `read`、`write`、`metadata`、`read_dir`、`exec`，全部转给以沙箱用户身份跑的帮手进程。
   - 帮手进程是 `agent-helper` 一个程序（`crates/agent-personal/src/bin/agent-helper.rs`），系统服务（`infra/systemd/agent-helper@.service`）以沙箱用户、浏览器用户各起一个实例。
   - 沙箱的那个实例包一个 `LocalEnv` 做文件和进程的事。
   - 帮手进程经一个 0600 的 socket 收请求，只认宿主用户的 uid。socket 和传文件描述符的平台代码在 `crates/agent-personal/src/os.rs`。
   - 细节到第 21 步的卡再定。
3. 浏览器：浏览器用户的那个帮手进程实例只起浏览器，CDP 只走管道（`--remote-debugging-pipe`），它把管道交给宿主；管道只在宿主手里，别人连不上。`browser` 工具（`tools/browser.rs`）经它操作；填密钥只经 `Vault::fill_field`。
4. 库文件、保险箱的文件、`agentd.sock` 都是宿主用户的 0600；沙箱用户和浏览器用户读不到。

守着它的检查：第 21 步，沙箱里读不到保险箱和数据库。

## 12 记忆和压缩 {#memory}

### 12.1 记忆

是什么：条目只存“指向”和提炼出的一句话，放在库里；钩子 1 里按相关度取几条注入；`memory-keeper` 角色在后台整理。

1. 表：`memory(id PRIMARY KEY, session, seq, line, labels, created_at_ms, gone)`；`session` + `seq` 指向来源事件，`line` 是一句话，`labels` 是来源的标签。
2. 扩展 `memory`（`crates/agent-personal/src/ext/memory.rs`）：钩子 1 取最多 5 条，注入一条 `Inbound{origin: Extension{name: "memory"}}`，正文以 `Things you remembered earlier:` 开头，每条一行 `- <line>`。
3. 相关度的算法：第 18 步开工前由 owner 按 Anchor PRD 的记忆一节定；在那之前用最简单的做法：和最后一条用户消息共有的词数（小写、按非字母数字切）从多到少，同分按 `created_at_ms` 新的在前。
4. 来源被擦除或收回：条目的 `gone` 写原因，不再注入（{#erase}）。
5. `memory-keeper`（`crates/agent-personal/agents/memory-keeper.md`）：后台子会话（{#background}），整理、合并重复条目；工具只有读和写记忆的（这两个工具哪里都还没定义，见基线第 20 节 O16）。

### 12.2 个人版压缩

1. `crates/agent-personal/src/compact/personal.rs`，提示词 `prompts/compact-personal.md`。
2. 必须留的条目（带标签 `must_keep` 的 `Inbound`）原样写进摘要，不概括。压缩器靠 `CompactCtx.labels`（P3-0 加）认出它们。
3. `Compacted.labels` = 被概括的内容的标签并集，由运行时填，压缩器不经手（{#erase} 8.2；擦除时一起失效）。
4. “只清工具结果”的压缩 Phase 3 也不做：要做时给 `Compacted` 加一个带默认值的字段（例如 `cleared`）和一条视图规则，旧日志照样能读。

### 12.3 助手自己写 skill

助手经写工具把 skill 写进主助手会话根目录的项目层：`<根目录>/.open-agent/skills/<名字>/SKILL.md`。下一次装配生效。这一层是不可信的：只能加新名字，盖不掉可信层的同名项；带不了要启动的进程和权限档。宿主从不把账户的工作目录列为可信。账户层 `~/.open-agent` 属于宿主用户，沙箱用户写不了。

助手不自己写角色。不可信的层（项目目录，也就是助手自己能写的目录）里只有 skill、命令、`AGENTS.md`；`agents/` 不读（`14-phase2.md#roles` 8.4 第 4 条），写进 `<根目录>/.open-agent/agents/` 的角色文件不会被加载。要加角色，由用户放进可信的层（账户层 `~/.open-agent/agents/`）。理由：角色带权限档和模型名，“只能收窄”要逐项比才守得住；skill 已经够助手积累做法。

守着它的检查：第 18 步，压缩后必须保留的项都在；删掉一个来源后，它的内容和转述都不再出现在请求里。第 19 步，写进项目层 `agents/` 的角色文件不会被加载。

## 13 恢复的约束（P3-F、P3-G、P3-H） {#p3-constraints}

| # | 约束 | 怎么做 | 守着它的检查 |
|---|---|---|---|
| 1 | 宿主运行日志只在本机、只记结构 | `log.rs` 每行只有 `at_ms`、`kind`、`session`、`seq`、`cmd`、`code`、`ms`；不写任何内容、参数、出错原文；不发到控制面 | 第 20 步搜假秘密；第 22b 步控制面日志里搜不到明文 |
| 2 | 远程 MCP 的 OAuth 令牌只在保险箱 | 扩展 `remote_mcp`（`mcp/remote.rs`）经 `Vault::http_once` 带令牌；配置里只写令牌的名字（{#p3-config}） | 第 20 步 |
| 3 | 一个登录账号同一时间只给一个会话用；最多 3 个屏 | {#slots} | 第 17 步 |
| 4 | 个人版压缩保留“必须留”的条目 | {#memory} 12.2 | 第 18 步 |
| 5 | 外部审计要求时保险箱拆成单独进程 | {#vault} 10.2 末尾 | 到时再验 |
| 6 | 主助手、检查助手、每日上限 | 角色 `lead`、`checker`：检查助手由主助手用 `agent` 工具叫，只给意见（`agents/lead.md`、`checker.md`）；`ext/limits.rs` 按账户算当天所有会话的 `Usage.cost_micros` 之和，到 `[ext.limits] daily_cost_micros`（{#p3-config}）就在钩子 2 对所有调用答 `Deny{reason: "daily cost limit reached"}`，并让新的模型调用前的钩子 1 报错（会话停在 `Interrupted`） | 第 17 步（`ext/limits.rs` 和后台子会话同一步，{#background} 第 1 条），三个会话同时花钱，合计不超上限 |
| 7 | 危险命令被拦下 | 权限档 `profiles/personal.toml`：`default = "ask"`，只放行只读的工具；`Exec`、`External` 的调用都要人批准（设备通道上的批准要带设备签名；本机 socket 上的不带，{#host}） | 第 19 步 |
| 8 | Phase 3 的需求只取自 Anchor PRD 的底座层 | 章节列在 `docs/02-architecture.md` 第 13 节开头 | 评审时对照 |
| 9 | Phase 2 → 3 的交接：角色和子 agent（`agent` 工具、`parent` 字段） | 门 G2 的子 agent 测试（含 A8）钉住；Phase 3 的主助手、检查助手、后台子会话都用它 | 第 18、19 步开工前 G2 已过 |
| 10 | 步骤之间的依赖 | 第 18 步依赖第 11 步；第 22b 步依赖第 16 步（发布包 Phase 0 起就有，不再依赖第 13 步） | `docs/tasks/phase3-steps.md` |

- 检查助手（第 6、7 行）：是一个角色（`crates/agent-personal/agents/checker.md`，只读），主助手在交付前或做有风险的事之前用 `agent` 工具叫它复核；它的结论只是意见，不替人批准。拦危险命令靠权限档 `profiles/personal.toml`（`default = "ask"`，只放行只读的工具）；批准只来自人：设备通道上要带设备的签名（{#devices} 9.2），本机 socket 上的 `Session{Resume{Approval}}` 不带签名、只有宿主用户连得上（{#host}）。没有检查助手的扩展。理由：不做“模型替人批准”。被网页内容带偏的模型不能给另一个模型放行。

## 14 控制面 {#control}

是什么：虚拟机外的一个小服务（`agent-control`），只做四样：账户、虚拟机开关、叫醒虚拟机、推送。看不到明文，没有钥匙，不依赖内核。

| 接口 | 做什么 | 文件 |
|---|---|---|
| `POST /accounts`、`GET /accounts/{id}` | 建账户、查账户 | `accounts.rs` |
| `POST /vms/{account}/start`、`POST /vms/{account}/stop` | 开关这个账户的虚拟机 | `vms.rs` |
| `POST /wake/{account}` | 叫醒虚拟机（例如定时快到了） | `wake.rs` |
| `POST /push/{account}`，体 `{"category": "<类别>"}` | 把通知推到设备 | `push.rs` |

- `accounts.rs`、`vms.rs`、`wake.rs` 属第 22b 步：P3-0 不建它们的桩，不写它们的模块声明、`register()` 条目和依赖；第 22b 步以一张主干卡开头，建桩并接线。`push.rs` 属第 22a 步（P3-0 建桩）。

1. 设备和宿主之间的通道是直连的，控制面不中转。
2. 控制面的日志每行只有：时间、路径、账户编号、状态码。
3. 推送的体只有类别（{#notify}）；类别不在清单里的拒收（400）。

守着它的检查：第 22b 步，控制面日志里搜不到明文；关机再开机接着跑。

## 15 探路（P3-17） {#probe}

1. Phase 1 过了就可以做，和后面的步并行。要花钱，做之前先问 owner。
2. 只用 Phase 1 的命令行程序，在一台加密虚拟机里回答四件事：验明环境后拿钥匙走不走得通；关机再开机能不能接着跑；从开机到能用多少秒（目标 30 秒内）；每个账户每月多少钱。
3. 结果写进 `docs/00-assumptions.md`，第 22b 步按它定镜像和厂商（选哪家在 ADR 里定）。
