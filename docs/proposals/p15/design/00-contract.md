# 00 共同约定

给写各领域设计的人看。它只管一件事：十五个领域分头设计，拼起来要对得上。名字、类型、表、文件归谁，以这里为准；每个领域内部怎么做，自己定。

**1.1 版（12-22 11:05）加了什么**：用户说“ChatGPT 说 1.5 要做的不要省”，范围表补回 16 条，约定跟着加：客户端单独成包 `agent-client`（第 3、4 节）；敏感级别分三级（第 9.1 节）；向量、语音、图像接口（第 9.2 节）；远程执行端（第 8.1 节）；Discord、Slack（第 4 节）；改进候选表 `proposals`、向量表 `memory_vecs`（第 6.2 节）。只加，没有改旧的写法，除了 `api.rs`、`control.rs` 换了包。

**1.2 版（12-22 11:50）改了什么**：底座、图规则、运行器、账本、隔离五份设计提的“要改约定”都收了，下面已经改好。**这五块的完整类型、签名、错误文字，以它们自己的文档为准**（`base.md`、`flow.md`、`runner.md`、`ledger.md`、`box.md`）；约定里只留大家都要用的那部分。最容易写错的几处：

- 预算到顶、总停都**不改**任务状态，只拦要花钱、要开工的步骤（第 5.3 节）。
- 花费和外部动作的回执从会话日志里读，不从扩展的事件钩子里来（第 15 节）。
- 总停在一个文件 `stops.json` 里，不在库里：直接对话平常不开库，也要看得到（第 6.2 节）。
- `ExecSpec` 多了 `outside`、`hosts`：命令要跑出隔离、要连名单外的网址时，说一声、问一次，不是直接失败（第 9 节）。
- 十种步骤（多一个 `ext`），命令多一个 `replan`（第 5 节）。

**1.3 版（12-22 13:10）改了什么**：十四份设计都写完，互相对过一遍接口，各份的“要改约定”全部收进来。最要紧的几处：

- **三个接口，不是四个**：`Source` 去掉，换成几个函数（第 8 节）。理由：只有一种实现，还和工具那边的类型重名。
- **会话发来的命令分三档**：直接做；变成一条待办，你点一下就办；只有你能做（第 7 节）。以前是“别人一律拒”，管得太死。另加一个工具 `openagent`，让 agent 能帮你看状态、接连接、改设置、备份。
- 命令的类型文件 `agent-client/src/cmd/*.rs` 归骨架卡；分派在 `agent-runner/src/dispatch.rs`（第 4、7 节）。
- 验收项的写法 `CheckSpec` 定下来，键名一律 `use`（第 5.2 节）；任务种类多一个 `check`（第 6.2 节）。
- 模型的冷却和调用记录放文件，不放库（第 6.2、10.5 节）。
- 各领域的表以自己文档里的 SQL 为准，约定只留表名和归属（第 6.2 节）。
- 等人、断网、合盖、关机的时间不算步骤的时长（第 5.4 节）。
- 默认上限放宽了几处（第 10.4 节）：批量任务不会卡在“200 次尝试”，等你回答的步骤等 7 天，不是 24 小时。
- 补记（13:30，六份核心设计改完、功能设计的事务审查以后）：后台任务的每个 agent 步骤都带 `submit`（第 11 节）；停下来的步骤各等什么，只有一张表（`auto.md` W-56）；恢复备份后不重放旧事件（第 15 节 `rebase`）；会话能撤自己的改动（第 7 节 `session undo`）。
- 再补记（核心用例写完、挑过三轮错以后）：写工作区以外先问你，不当场判错（第 9 节 `Outside`）；会话起的命令行按会话的身份办（第 7 节）；工具写的记录扩展也读得到（第 9 节 `log`）；第 15 节补齐了后来加的函数。

**1.4 版（12-22 17:00）改了什么**：可行性、可扩展、性能、稳定、安全五份体检（`工作底稿/撑不撑得住/`）和七份功能设计交回来的都收了。最要紧的几处：

- **登记口只有一个 `Extra`**（第 8.2 节）：别人加的工具、扩展、协议、环境、存储、压缩器、执行器、验收器、渠道，和自带的走同一个门。每批有一张“扩展演练”卡，从外面真加一遍；走不通就是口子没开对。
- **“当前配置”要说是哪个项目的**（第 10.1 节）：一个 Gateway 管好几个项目，各用各的。
- 事务里拿得到配置，非关键单条失败可局部退，关键失败整退（第 6.3 节）。
- 会话开任务时，原因、上限、标签由我们填，不由它写；要的权限比它自己多，就变成一条待办（第 7 节）。
- 第一版库只建第 1 批的表，后面一张骨架一个迁移文件（第 6 节）。
- 真跑程序的测试只放 `crates/agent-cli/tests/`（第 16 节）。

**1.5 版（12-22 晚）改了什么**：六份“现成的能不能直接用”和两份反方都看完了（`接口裁决_五个方面.md` 第八部分）。约定里动的只有几处：

- 对话的输入行按试验 T15 定用 `crossterm` 自己写读键（`reedline` 只留可选对照），放第 1 批；查剩余空间用 `fs4`；本机、远程的 MCP 都走 `rmcp`，先过试验 T16（第 3 节）。
- 外部服务反过来问你的话，原样给你看，只有你能答；程序、模型、授权都不替你答（第 7、15 节）。
- 没有隔离的机器上，`git` 的只读命令也要先看这个仓库“朴不朴素”（`act.md` P-106）；有隔离时一个字不变。

- 补记（18:20，七份核心设计把五个方面都落完以后）：`Tx` 多 `doors`、`skipped`；会话开起来以前只探用得到的环境；密钥记着哪些项目能直接用；第 3 节 `fs4` 提前到第 1 批；第 15 节补齐了新函数。
- 补记（18:45，连接、团队、验收落完以后）：`EnvWant` 多 `not_root`；第 7 节“改已有连接”的键多了四个；项目搬家时 `trigger`、`agent`、`channel` 各有一个 `moved`，和 `task::rebase` 一起由 N-80 在同一个事务里调；第 15 节 C、A、W、V 四行补齐。
- 补记（21:30，事务终审和“标准对用例”都落完以后）：关机、暂停多久，待办和等待的期限就推多久，`approve::shift`、`wait::shift` 多一个 `run`；`human` 步骤到期没人答是放弃这一步，不是放行；备份恢复作废待办时，等着它的步骤在同一个事务里重来；数据区的内容到步骤真的做成才写（`Outcome::Ok` 多 `data`）；`outbox` 表提前到 2B；`save::diff` 起点没了答 `None`；第 15 节补了 `rebody`、`failed`、`steps`、`scopes`、`moved`、`project::find`。

**1.6 版（12-23）改了什么**：检索单独成一块（`find.md`，字母 K）。约定里动的几处：第 3 节 `agent-std` 加 `rten`；第 4 节多一行；第 7 节多一个对象 `find`，`memory` 去掉 `search open folder`；第 8 节多一个接口 `FindSource`，8.2 节多 `find_source`；第 10 节多 `embedder`、`search_line`、`[find]` 几个键和两处文件，去掉 `[memory] semantic`、`[media] embed`；第 11 节多一个只读工具 `lookup`，默认带着，`memory` 只管记、改、忘；第 15 节多一行 K。理由：资料不是记忆的一部分，和它绑在一起就要等到第 4 批；最该查资料的规划、调查、复核手里也没有检索。

**怎么改的全部清单**：`工作底稿/接口裁决.md`、`接口裁决_功能.md`、`接口裁决_五个方面.md`。

依据：《01 架构怎么扩展》、`范围表.json`、`工作底稿/Rust选型/`、仓库 main 的 908cd14（只读；前六份设计引用的行号是 507e15c 的）。每条约定后面写了理由。

## 0 怎么用这份约定 {#00-0}

1. 谁说了算，从高到低：用户的原话 > `范围表.json` 和《02 要做什么》 > 《01》 > 这份约定 > 各领域的设计。
2. 觉得约定错了或不够用：在自己文档的“要改约定”一节写清楚改哪条、为什么、影响谁。**不许悄悄换个写法。** 理由：十五份设计同时写，一处私改，别处就接不上。
3. 引用代码写 `文件:行号`，先打开看过再写。外面的做法要有网址和原句，找不到就写“没查到”。
4. 克制。下面这些不许出现：
   - 只有一个实现的接口（第 8 节那五个除外，它们各有两个以上实现）。
   - 范围表里没有的功能。
   - “以后可能用到”的配置项。
   - 给不可能发生的情况写处理。
5. **不许为了绝对安全把 agent 管死。** 每一条限制都要写五件事：挡什么、误伤什么、默认开不开、怎么放行、哪条好用用例证明正常事不受影响。写不出第五件，这条限制就不要。

## 1 名词 {#00-1}

| 说法 | 代码里 | 是什么 |
|---|---|---|
| 任务 | `run` | 一件要做完的事：目标、图、预算、状态。单 agent 任务就是只有一个步骤的图 |
| 步骤 | `node` | 图里的一个点 |
| 路径 | `path` | 某个步骤实例的位置，例如 `research-0-write` |
| 尝试 | `attempt` | 步骤的一次执行，等于一个会话或一个外部进程 |
| 轮 | `round` | 同一次尝试里，验收没过，带着证据再改一遍 |
| 代 | `gen` | 步骤被作废重来的次数。旧代的结果只留档，不算数 |
| 流程 | `flow` | 发布过、带版本的图 |
| 触发规则 | `trigger` | 什么时候开任务 |
| 等待 | `wait` | 步骤在等一件外面的事 |
| 待办 | `ask` | 需要人回答的一条：批准、提问、加预算、要密钥、人工验收、替你做一条命令、外部服务反过来问你 |
| 授权 | `grant` | “这类事以后都行”的记录 |
| 外部动作 | `action` | 离开这台机器、会产生效果的调用 |
| 交付物 | `artifact` | 产出的文件，按内容哈希存 |
| 角色 | `role` | 模板文件：说明、模型、工具、权限 |
| 岗位 | `agent` | 长期存在的 agent：角色加自己的记忆、预算、上级。空闲时只是一行数据 |
| 配置快照 | `Snapshot` | 某一刻的全部配置和能力，不可变 |
| 存档点 | `savepoint` | 工作区改动前留的一份，用来撤回 |

用户清单里分的七级（RUN-02）对应：流程版本 = `flow` + `version`；运行 = `run`；计划版本 = `revision`；任务 = 图里的 `node`；尝试 = `attempt`；会话 = `session`；调用 = `call`。

“快照”只指配置快照，工作区那个一律叫“存档点”。理由：两件事都叫快照，卡片里会写混。

## 2 编号 {#00-2}

| 东西 | 写法 | 谁发 |
|---|---|---|
| 任务 | `r` + 16 位小写十六进制 | 运行器 |
| 步骤 | `[a-z][a-z0-9_]{0,23}`，不许有连字符 | 写图的人 |
| 路径 | 各段用 `-` 连：展开的第几个、循环第几轮、子图里的步骤，都是一段。例：`research-0`、`fix-2-write` | 由图推出来 |
| 会话 | `<任务>-<路径>-<第几次尝试>` | 由上面三样拼 |
| 等待、待办、外部动作、消息、触发、项目、交付物、触发规则、记忆、授权、学来的提案 | 一个字母加 16 位十六进制：`w q x m f p a t k g l` | 运行器 |
| 人起的名字（角色、流程、岗位、团队、包、连接） | 沿用一期的名字检查 `[A-Za-z0-9_-]{1,64}`，且不是 Windows 保留名 | 用户 |

- 会话编号必须匹配一期的 `[a-z0-9][a-z0-9_-]{0,63}`。任务占 17 位，尝试最多 3 位，所以路径最多 42 位；超过 42 位时用 `h` + 路径的 sha256 前 16 位代替。
- 理由：最后一段永远是第几次尝试，步骤名里又没有连字符，所以不同的步骤拼不出相同的会话编号。重启后按编号就能找到那次尝试的日志。
- 随机编号都经一个接口取（`Ids`），测试里换成按顺序数的。
- 用户在命令行里可以只打前几位，只要不重复。

## 3 包和依赖 {#00-3}

| 包 | 能依赖自己人 | 新增外部库（版本钉死） |
|---|---|---|
| `agent-kernel` | 无 | 无，**一个文件都不改** |
| `agent-flow`（新，`no_std`） | 无，连内核也不依赖 | `serde`（加开 `rc`：状态里有 `Arc`）、`serde_json`（都是现有版本）；测试用 `proptest =1.12.0`，只开 `std`，不进发布程序 |
| `agent-runtime` | kernel | 无 |
| `agent-client`（新） | flow | 无（`reqwest`、`serde`、`tokio`、`sha2` 都是现有的） |
| `agent-std` | runtime | `ignore =0.4.35`、`similar =3.3.0`、`htmd =0.8.1`（先过试验 T6，不过就换 `legible`）、`rmcp`（落地那天满两周、不低于 3.17.0 的版本；不开默认功能；远程、本机都用它；本机那半先过试验 T16，它做不到的那几件在 `mcp/link.rs` 里自己写）、`landlock =0.4.8`（只在 Linux）、`getrandom =0.4.4`、`semver =1.0.28`（锁文件里已有）、`encoding_rs =0.8.44`（读 GBK 的网页）、`jiff =1.1.1`、`fs4 =1.1.1`（留第一份存档点以前看剩余空间，`act.md` P-80）；`reqwest` 加开 `multipart`（传音频和文件）；第 2A 批加 `zip`（只开 `deflate`，MIT）、`tar`、`flate2`（MIT 或 Apache-2.0，都取落地那天满两周的版本）：从网址装技能和包（`base.md` 9.6），和 `monty =1.7.0`（Rust 写的 Python 子集，脚本里叫工具用，`tools.md` T-114；MIT 加 Python-2.0.1，`deny.toml` 只给它一个开例外；先过试验 T17，不过就换 `rquickjs =0.15.0`），和 `rten =0.28.0`（在本机跑检索的小模型，`find.md` K-8；不开默认功能，只开 `onnx_format`，多 18 个包，全是 Rust；MIT 或 Apache-2.0；先过试验 T19） |
| `agent-runner`（新） | flow、runtime、std、client | `rusqlite =0.44.0`（只开 `bundled`、`backup`；`testkit` 特性另开 `trace`，数语句用，不进发布程序）、`croner =5.1.0`（只开 `jiff`）、`jiff =1.1.1`、`hmac =0.13.0`、`fs4 =1.1.1`（同一版，也只用它查剩余空间）；`futures-util`、`ignore`、`subtle`、`base64`、`regex`（都已在依赖图里） |
| `agent-gateway`（新） | runner | `axum =0.8.9`（只开 `http1`、`tokio`）、`getrandom`；第 4 批加 `tokio-tungstenite =0.30.0`（只开 `handshake`，四家聊天平台的长连接；加密走已有的 `tokio-rustls`）、`aws-lc-rs`（已在依赖图里，解企业微信的文件）；测试另用 `agent-client`（第 3 批起，设备的契约测试直接调它的 `node::run`） |
| `agent-cli` | runtime、std、flow、client、runner、gateway | `crossterm`（读键、读密钥时关回显；自己的直接依赖，和选不选 `reedline` 无关）；`reedline =0.53.0`（对话的输入行；试验 T15 有一段不过就不加它，输入行用 `crossterm` 自己写）。选了 `reedline`，`crossterm` 就和它用同一版；没选，用试验里跑过的那一版；第 3 批加 `jiff`、`encoding_rs`、`getrandom`（上面几行里的同一版：当设备用时算那台的“昨天”、读 GBK、造令牌） |

- 上面共 20 个新库；要先过试验的，用哪个、哪一版照决定 0032 的 `pick:` 那几行，和这张表不一样时，由加它的那张骨架卡一起改这张表。`base64`、`subtle`、`regex`、`sha2`、`nix`（特性 `process signal user fs resource term`，第 2A 批起再加 `sched mount`，只有 `agent-std/src/env/os_inside.rs` 用：帮手换进别的隔离间、在里面挂目录；`term` 只有测试件开伪终端用；`resource` 只有 `agent-cli/src/os_limits.rs` 用，改能同时打开的文件数，`gateway.md` S-131）、`semver`、`futures-util` 已经在依赖图里，都改成直接依赖，不多带包；`crossterm` 也写成直接依赖，选了 `reedline` 就不多带包。`landlock` 换掉了原来选的 `seccompiler`：拦本机 socket 会弄坏 Python 3.14 的多进程和 `tsx`（`box.md` 第 5 节）。`rustls` 也在批 1 骨架改成直接依赖，`agent-std` 的 `tokio` 同时开 `net`：“谨慎”档的出网代理（P15-E13）要听端口、看第一个包。出处和没选谁：`工作底稿/Rust选型/_裁决.md`。
- 走 `sqlx` 的 SQLite 库（duroxide、apalis、fang 都是）眼下和 `rusqlite` 编不进同一个程序：两边都要链接 `sqlite3`，Cargo 只许有一份，而两边要的版本范围不重叠。这是读依赖声明得来的，试验 T1 里让 Cargo 真解一次。以后有人想加这类库，先看这一条（`工作底稿/框架能不能用/工作流和长任务.md` 3.8）。
- `agent-flow` 不依赖内核。理由：它只认“这次尝试成功、失败、不明”，不认会话事件。二期、三期也能单独拿它用。
- 每加一个库，按 ADR-0022 记：为什么要、多带几个包、不要它的话自己写多少行。上面这张表之外的，写进“要改约定”。每个模块用现成的哪一家、不用谁、怎么退，总表在 `11_现成的用哪些.md`。
- `agent-client` 只放四样：第 7 节的命令和回复的类型、`Control` 接口、走本地接口的客户端 `Remote`、设备那头的一条线（`node.rs`，`connect.md` 11.3；别人写自己的设备端也只用这个包）。理由：对话 1 要“外部应用 SDK”。二期的软件工厂、三期的 Anchor 都在别的仓库，只想发任务、收事件，不该把 SQLite 和整个运行器编进去。命令行和对话进程用的也是它，所以不是只给外人看的摆设。
- 装配（读配置、能力包、名字表）在 `agent-std/src/setup/`，不在运行器里。理由：直接对话不经过运行器也要能装配。
- 全仓库仍然禁止 `unsafe`；平台相关的代码只在 `os.rs`、`os_*.rs`。

### 3.1 进程怎么分工 {#00-3-1}

| 进程 | 干什么 | 开不开 `runner.db` |
|---|---|---|
| 直接对话 `openagent`（Gateway 没开，或写了 `--local`）、`openagent -p` | 会话跑在自己进程里，和一期一样 | 平常不开；少数几处只读打开，例如取长期指令（`memory.md` N-22） |
| Gateway `openagent gateway` | **所有入口都进它**（`gateway.md` 第 0 节）：终端里的聊天（它开着时，第 16 节）、网页、你写的程序、聊天平台、外部推送、另一台电脑；后台任务、子 agent、定时也在它里面跑 | 独占调度锁后开（没有 Gateway 时，`task run --here` 顶替它：拿到同一把锁才开，`runner.md` R-5） |

1. 直接对话第一次需要后台功能时（叫子 agent、定时、放后台、查记忆），先找 Gateway；没有且允许自启才**自动拉起一个**，然后通过本地接口用它。没活干满 10 分钟，自动拉起的那个自己退出。
   - 理由：两个终端都要用子 agent 时，只有一个能拿到数据库。把后台的活都放在同一个进程里，就没有“这个终端关了、它的后台任务交给谁”的问题。`adb`、`tmux` 都是这么做的：第一次用时把服务带起来。
   - 自动拉起的进程继承当前终端的环境变量，所以密钥照旧能用。每个任务另外带上发起它的那个终端的 `PATH` 和白名单里的变量，所以两个终端各用各的工具链。
   - 配置 `[gateway] autostart = false` 可以关掉；关了又没有 Gateway 时，这些功能会说清楚“先运行 `openagent gateway`”。
2. 装成开机服务是另一回事（`openagent service install`）：电脑重启后还要接着跑的才需要。
3. 会话由谁打开，谁就拿着它的写锁，另一方不能写。发给对话会话的消息（子 agent 的结果、定时提醒）先存在库里，对话进程连上后来取，送进会话再回执。对话已经关了，就等下次打开时送，同时发一条通知；每天、每隔几分钟的定时例外，改开后台任务（`auto.md` W-120）。
4. 只有一个进程能调度：用 `gateway.lock` 文件锁抢（标准库的 `File::try_lock`），锁文件永远不删。

## 4 文件归谁 {#00-4}

一个文件只归一个领域。字母是任务卡的领域字母（第 17 节）。`mod.rs`、`lib.rs`、`Cargo.toml` 归骨架卡。没写在表里的新文件，放进自己领域的目录，写进自己的文档。

| 领域 | 字母 | 文件 |
|---|---|---|
| 底座 `base` | B | `agent-runtime/src/`：`runtime.rs`、`assemble.rs`、`traits.rs`、`driver.rs`、`subscribe.rs`、`links.rs`、`handles.rs`、`effects/{prepare,model,exec,gate}.rs`；`agent-std/src/setup/*`、`config/*`、`ext/{hooks,skills}.rs`；`agent-std/prompts/*`；`agent-cli/src/` 现有文件和 `cmd/{pack,session,list,secret}.rs` |
| 隔离 `box` | E | `agent-std/src/env/*`、`net/guard.rs`、`tools/{bash,process}.rs`、`ext/jobs.rs`；`agent-cli/src/os_box.rs`；`packs/images/*`；`tools/box_report.py`、`tools/box_soak.toml` |
| 动作和批准 `act` | P | `agent-std/src/ext/{permissions,actions,labels,grants}.rs`、`agent-std/profiles/*`、`agent-std/src/save/*`（存档点、看改动）；`agent-cli/src/cmd/{allow,undo,explain}.rs` |
| 图规则 `flow` | F | `agent-flow/src/*`、`model/flow_model.py`、`model/gen_flow.py` |
| 运行器 `runner` | R | `agent-client/src/{api,control,remote,samples}.rs`；`agent-runner/src/`：`runner.rs`、`core.rs`、`extra.rs`、`dispatch.rs`、`db/*`、`task/*`、`drive/*`、`exec/{mod,session,direct}.rs`、`tools/{ext,submit,task,openagent}.rs`；`agent-cli/src/cmd/task.rs` |
| 账本 `ledger`：钱、批准、外部动作、总停、交付物 | L | `agent-runner/src/{budget,approve,action,stop}/*`、`artifact/store.rs`、`tools/deliver.rs`；`agent-std/src/ext/breaker.rs`；`agent-cli/src/cmd/{ask,stop,cost,artifact}.rs` |
| 选择和上下文 `route` | M | `agent-std/models.toml`（内置的模型资料）、`agent-std/src/provider/*`、`media.rs`、`compact/*`、`ext/{clock,instructions}.rs`、`tools/todo.rs`；`agent-runner/src/route/*`、`tools/ask_user.rs`；`agent-cli/src/cmd/model.rs` |
| 工具和能力包 `tools` | T | `agent-std/src/tools/` 其余的文件、`net/text.rs`、`pick/*`（按需给工具、挑技能）、`script/*`（脚本里叫工具）；`packs/*`（含可选的音视频包 `packs/media`，除了 `packs/images`、`packs/connectors`）；`agent-runner/src/tools/make_tool.rs` |
| 连接、渠道、外部 agent `connect` | C | `agent-std/src/mcp/*`；`agent-runner/src/connect/*`、`channel/*`、`exec/{external,acp,remote,side,handover}.rs`；`agent-gateway/src/channel/*`（Telegram；另外四家可选）；`agent-runner/src/task/place.rs`（一句话去哪）；`packs/connectors/*`；`agent-cli/src/cmd/{connect,mcp,channel}.rs`；你的设备：`agent-client/src/node.rs`、`agent-cli/src/{cmd/node,node_tools}.rs`、`docs/protocol/node.md`、`docs/protocol/examples/node_mini.py`、`agent-gateway/src/testkit/node_suite.rs` |
| 岗位和团队 `team` | A | `agent-runner/src/agent/*`、`message/*`、`tools/{agent,org,message}.rs`；`agent-cli/src/cmd/{agent,team}.rs` |
| 检索 `find` | K | `agent-std/src/find/*`、`agent-runner/src/find/*`、`tools/lookup.rs`、`testkit/source_suite.rs`；`agent-cli/src/cmd/lookup.rs`；`evals/find/*`、`tools/{find_eval,make_search_model}.py` |
| 记忆和项目 `memory` | N | `agent-runner/src/memory/*`、`project/*`、`tools/memory.rs`；`agent-cli/src/cmd/{memory,project}.rs` |
| 触发、等待、流程 `auto` | W | `agent-runner/src/trigger/*`、`wait/*`、`flow_file/*`、`tools/{timer,flow}.rs`；`agent-cli/src/cmd/{flow,trigger}.rs` |
| 验收 `verify` | V | `agent-runner/src/verify/*`、`artifact/{diff,render}.rs` |
| 服务和界面 `gateway` | S | `agent-gateway/*`；`agent-runner/src/{ops,trace}/*`、`agent-runner/src/rights.rs`（命令要哪一项权限）；`agent-cli/src/cmd/{app,gateway,service,setup,doctor,backup,trace,rpc,export,update}.rs`、`agent-cli/src/chat_gateway.rs`、`agent-cli/src/os_limits.rs`；`install/*`、`clients/js/*`、`docs/protocol/*`、`evals/langsmith/*` |
| 开发流程 `dev` | D | `tools/*`、`.github/*`、`evals/*`、`docs/*`，除了归 S 的那几处、归 K 的 `evals/find/*` 和两个脚本、归 E 的 `tools/box_report.py`、`tools/box_soak.toml` |
| 骨架 / 集成 | G / X | 骨架卡建的入口文件；扩展演练的 `tests/consumer/src/bin/*`、`tests/data/drill/*`（X）；`agent-client/src/cmd/<对象>.rs`（命令的类型：写法由那个领域的设计定，每批的新动作由那一批的骨架卡一次加进去）；跨领域的验收测试 |

两条规矩：

- 一个新文件只由一张卡建。别的卡要改它，写进自己的 `edits`。同一文件不凭空加依赖，`plan.py next` 排除在做卡覆盖的文件，释放后才领。要对方加一个函数、一个字段，写进“要别人提供”，由对方的卡加。
- `agent-cli` 每组命令一个文件 `cmd/<名字>.rs`，对外只有一个函数。理由：十几个领域都要加命令，挤在一个文件里没法并行。

## 5 `agent-flow`：规则怎么分 {#00-5}

下面是给别的领域看的概要。状态的全部字段、二十种事件怎么折、每条命令在每个阶段怎么办，看 `flow.md` 第 4–8 节。

总的样子和内核一样：**状态 = 事件从头折一遍；决定是纯函数；时间从外面传进来。** 和内核不同的一点：不吐“去做什么”的指令，而是提供一个函数，从当前状态算出“现在该做什么”。

- `todo` 列出的是“此刻应该在发生的全部事情”，不是“刚多出来的事情”。
- 理由：外面的世界（会话、进程、等待）会丢、会重启。每次都从状态重新算，重启后不需要补发任何东西，也就没有“指令发了一半”的情况。驱动器只管把“该做的”和“正在做的”对一对，缺了就补。

### 5.1 对外的函数 {#00-5-1}

```rust
pub fn check(graph: &Graph, ctx: &CheckCtx) -> Vec<Problem>;                 // 图有什么毛病；空 = 没有
pub fn decide(state: &RunState, cmd: Command, now_ms: u64) -> Result<Vec<Body>, Reject>;
pub fn evolve(state: &mut RunState, event: &Event);
pub fn todo(state: &RunState) -> Vec<Todo>;                                  // 现在该做什么
pub fn news(state: &RunState) -> Vec<(Path, News)>;                          // 这一刻该问规划方的新情况，flow.md F-116
pub fn next_due(state: &RunState, parked: &BTreeSet<Path>) -> Option<u64>;   // 下次该醒来的时刻；parked = 在跑、但正停着等的，它们的钟不走
pub mod graph    { pub fn read(raw: &Json, ctx: &CheckCtx) -> Result<Graph, Vec<Problem>>; } // 谁交的图都走这里：规划 agent、文件、脚本；里面就跑 check
pub fn look(..); pub fn left(..);                                            // 某一步的定义和现状；还剩多少额度、几次机会
pub mod value    { pub fn render(..); pub fn find(..); pub fn eval(..); pub fn refs(..); pub fn quote(..); }  // {{路径}} 替换、条件；用户原话先过 quote
pub mod schema   { pub fn parse(..); pub fn validate(..); pub fn fill(..); }   // 输出格式（JSON Schema 的一部分）；流程的参数补默认值
pub mod claims   { pub fn conflicts(..) -> bool; pub fn room(..) -> Room; pub fn of(..); pub fn norm(..); }   // 资源撞不撞、满没满
pub mod budget   { pub fn admit(..); pub fn slice(..); }                     // 够不够钱、给多少
pub mod retry    { pub fn next(..) -> Next; }                                // 失败了怎么办
pub mod progress { pub fn stuck(..) -> bool; }                               // 有没有在原地打转
pub mod action   { pub fn step(..) -> Result<ActionState, Reject>; }         // 外部动作的状态变化
pub mod choose   { pub fn choose(..) -> Choice; }                            // 要排名的选择共用：模型、岗位、渠道（flow.md F-103）
```

`decide` 返回的一批事件里，已经包含能立刻推出的后续：条件不成立就跳过、批量展开、循环进下一轮、任务收尾。理由：这些不需要外面做任何事，一次提交写完，中间不会断。

### 5.2 图 {#00-5-2}

```rust
pub struct Graph { pub nodes: Vec<Node>, pub output: Option<Json> }          // output 是任务的最终结果，值里可以写 {{…}}

pub struct Node {
    pub id: NodeId, pub title: Option<String>,
    pub kind: Kind,                       // 见下表
    pub needs: Vec<NodeId>,               // 依赖谁
    pub join: Join,                       // all（默认）| any | at_least(n)
    pub rest: Rest,                       // any / at_least 达到以后，剩下的：cancel（默认）| keep
    pub when: Option<Cond>,               // 不成立就跳过
    pub optional: bool,                   // 失败了不影响任务算成功
    pub who: Who,                         // 谁做、用什么做
    pub writes: Writes,                   // unknown（默认）| none | list([...])
    pub claims: Vec<Claim>,               // 占用哪些外部对象
    pub out: Option<Json>,                // 输出格式
    pub checks: Vec<CheckSpec>,           // 验收
    pub tries: Tries,                     // rounds、attempts
    pub limits: Limits,                   // 钱、token、步数、时长
}

/// 谁做、用什么做。每一项都能省，省了就往上找（第 10.2 节的顺序）。每一项都能在运行中改。
pub struct Who {
    pub agent: Option<String>,            // 指派给哪个岗位；"auto" = 开工时由系统挑（team.md A-86）
    pub role: Option<String>, pub model: Option<String>, pub effort: Option<String>,
    pub fallback: Vec<String>,            // 备用模型，按顺序
    pub need: Vec<String>,                // 只写条件，让系统选：images、tools、window>=200000、local
    pub tools: Option<Vec<String>>, pub skills: Vec<String>,
    pub env: Vec<String>,                 // 按顺序用第一个能用的；文件里写一个名字也行
    pub preset: Option<String>, pub executor: Option<String>,
    pub never: Vec<String>,               // 不许做哪几类动作（act.md 2.1 的名字）。各层写的合起来，谁也去不掉（10.2）
    pub root: Option<String>,             // 在哪个目录里干，没写就是任务的根目录。能写模板，所以一个任务能有自己的工作树（runner.md R-122）
}
```

验收项 `CheckSpec` 写成 `{ use = "tests", id = "unit", run = "cargo test" }`：`use` 是哪种验收，`id` 省了就等于 `use`，`required` 默认真，`if_unknown` 是 `ask`（默认，停下问你）或 `note`（只标明），其余的键都是它的参数。所有地方键名一律 `use`。

| 步骤种类 | 写什么 | 输出是什么 |
|---|---|---|
| `agent` | `prompt`，可带 `inputs` | 按 `out` 交的结果；没写 `out` 就是最后一段话 |
| `tool` | `tool`、`args` | 工具的结果。不叫模型 |
| `ext` | `use`（扩展登记的名字）、`args` | 同 `tool`。只给自己编程序的人，用 `Extra::executor` 登记（第 8.2 节）；能力包加新步骤写一个 `[[tool]]`，图里用 `tool` 步骤 |
| `check` | `of`（验谁）、`checks`；`on_fail` 是 `rework`（退回去改，默认）或 `report`（只交结论）；F-41 强停先于二者 | 每条的结论 |
| `wait` | 等什么、等到几点、超时怎么办 | 等来的内容 |
| `choose` | 几个条件，按顺序，第一个成立的 | `{ "pick": "<名字>" }`，下游用 `when` 判断 |
| `map` | `over`（一个列表）、`body`（子图）、`at_once`、`max_items`（1000）、`pass`（成几个算成）、`early` | 每一项的结果，按原顺序，没做成的位置是 `null` |
| `loop` | `body`、`until`、`max_rounds`（必填）、`stall`（几轮没进展就停） | 最后一轮的结果 |
| `flow` | 流程名、版本、输入；或者 `graph`：上一步交出来的一张图（`flow.md` F-118） | 那条流程、那张图的结果 |
| `human` | 问什么、选项、回答格式 | 你的回答 |

- `choose` 只产出一个名字，不搞特殊的边。理由：图里只有一种边，检查、改图、画图都简单。
- 模板只能取值，不能算：`{{inputs.x}}`、`{{steps.<id>.output.a.b}}`、`{{item}}`、`{{index}}`、`{{round}}`、`{{last.<id>.output}}`。写错路径在加载时就报，不等到运行。
- 条件是结构化的：`{ ref = "steps.a.output.changed", eq = true }`，加 `ne lt le gt ge in exists` 和 `all any not`。不做表达式语言（《01》第 10 节第 5 条）。
- 文件只收 TOML 和 JSON，不收 YAML。理由：YAML 要多一个库，而且缩进和类型猜错很难查。

### 5.3 状态 {#00-5-3}

```rust
pub struct RunState {
    pub id: RunId, pub status: RunStatus, pub revision: u32, pub seq: u64,
    pub inputs: Json, pub limits: Limits, pub spent: Spent, pub switches: u32,
    pub paused: Option<PauseWhy>, pub cancel: Option<StopMode>,
    pub scopes: BTreeMap<Path, Arc<Scope>>,   // 顶层是空路径；每展开一项、每多一轮、每个子流程各有一个
    pub nodes: BTreeMap<Path, Arc<NodeState>>,
}
// 用 Arc 包着，改的时候 Arc::make_mut，只复制动到的那一步：两万步的任务每条命令整份复制要 75 毫秒，还占着写线程
pub struct NodeState {
    pub phase: Phase, pub gen: u32, pub attempt: u32, pub round: u32,
    pub output: Option<Json>, pub artifacts: Vec<String>, pub spent: Spent,
    pub fails: Vec<Fail>, pub due_ms: Option<u64>, pub wait: Option<WaitRef>,
}
```

| 步骤的阶段 `Phase` | 意思 | 谁让它往下走 |
|---|---|---|
| `pending` | 还没开始。“能开始了”是算出来的，不单独记 | 驱动器 |
| `running` | 有一次尝试在跑 | 这次尝试报结果 |
| `checking` | 结果交了，在验收 | 验收器 |
| `waiting` | 在等：材料、时间、回调、人、限额恢复。占的资源都放掉 | 等到了：`Start{same}`，重新过三关，接着原来的会话；或超时，或取消 |
| `stopping` | 要它停，还没停稳 | 这次尝试报“停了” |
| `held` | 需要人看：外部动作结果不明、缺能力、钥匙或账单要你修、清单太长、交的时候说要你看、验收判不了、换做法也没办法（原地打转先换做法，不直接到这里，`flow.md` F-89） | 人，或查到了回执 |
| `failed` | 没做成。没放弃以前在等系统换做法（24 小时），放弃了才算结束（`flow.md` F-58） | 系统换做法，或人 |
| `done` `skipped` `canceled` | 结束 | 改图可以让它作废重来，代加一 |

| 任务的状态 `RunStatus` | 意思 |
|---|---|
| `active` | 在进行（在跑还是在等，从步骤看） |
| `paused` | 暂停：`user` 你按的、`crash_loop` 反复崩、`time` 总时长到了、`cap` 步骤总数到了、`planned` 先记着还没开工（`runner.md` R-198）。**预算到顶、总停不算暂停**：要花钱的步骤留在排队里，别的照跑 |
| `done` | 必需的步骤和验收全过 |
| `incomplete` | 有东西交给你，但有必需项没过；标明是哪条 |
| `failed` / `canceled` | 没做成 / 被取消 |

### 5.4 命令、事件、要做的事 {#00-5-4}

| 命令 | 谁发 | 产生的事件 |
|---|---|---|
| `create` | 收任务 | `created` |
| `patch { base, ops, why, switch, news }` | 改图；`news` 只在规划方答新情况时写（`flow.md` F-117）；`base` 是看到的版本。过时了，这次要动的步骤没人动过就照收；有人动过才拒，并说是哪一步 | `patched`，可能带 `voided`；改了任务的 `parallel` 再带 `limits_changed` |
| `expand` | 驱动器取到子流程的图 | `expanded` |
| `start { path, attempt, gen, plan }` | 驱动器，已经过了预算、名额、资源三关 | `chosen`（为什么选它）、`started` |
| `replan { path, attempt, plan }` | 驱动器：在跑的尝试换了模型或别的 | `chosen` |
| `report { path, attempt, gen, round, outcome, spent, wrote, back }` | 执行器；`spent` 是这次尝试的总数，不是增量；`back` 可省，是交上来还得改的那几行（`flow.md` F-38） | `reported { .., next }`；代或尝试对不上的记 `late`，不改状态 |
| `judge { path, gen, attempt, round, results }` | 宿主验收，强停原因随结果入库（F-36、F-41、V-8、R-125） | `judged { .., next }` |
| `open_wait` / `close_wait` | 等待模块 | `wait_opened` / `wait_closed` |
| `pause` / `resume` / `cancel { scope, mode, why }`（`why` 是 `user` 或 `parent`，没写是 `user`） | 人、预算、总停 | `paused` / `resumed` / `cancel_asked` |
| `set_limits` | 人 | `limits_changed` |
| `release { path, next, output }` | 人或对账 | `released` |
| `own { path, owner }` | 转交 | `owner_changed` |
| `tick { slept_ms, path, parked }` | 时间到了；睡过、停过多久（`path` 空 = 全部，否则只是这一步）；哪些步骤正停着等 | 视情况 |

另外三种事件由 `decide` 自己推出：`skipped`、`round_started`、`ended`。一共 20 种，每条都带 `v`、`seq`、`at_ms`、`by`。

```rust
pub enum Next { Done, Check, Rework { note }, Retry { at_ms, switch: bool }, Wait { why, due_ms }, Hold { why }, GiveUp, Stopped { then } }
pub enum Outcome { Ok { state /* done progress no_change attention */, output, artifacts, news /* 发现了会改变计划的事，可省，flow.md F-116 */, data /* 步骤做成时写进数据区的，可省；状态机不看（runner.md R-107） */, risks, next /* 交给你看的，可省；状态机不看（runner.md R-228） */ }, Blocked { need, detail, files /* 等哪些文件，可省 */, on, timeout /* 自己等外面的事，可省，auto.md W-123 */ }, Failed { kind: FailKind, note, until_ms }, Unknown { actions }, Canceled }
pub enum Todo {
    Start { path, gen, attempt, same },        // 该开始了；驱动器先过预算、名额、资源三关。same = 接着原来的会话
    Keep  { path, attempt, swap },             // 应该正跑着；没在跑（刚重启）就按会话编号接上。swap = 用的东西改了，要换
    Expand { path }, Check { path, attempt, round },
    Nudge { path, attempt, round, note, swap },// 验收没过：把证据发回同一个会话
    OpenWait { path, nth, spec }, Stop { path, attempt, mode }, Ask { path, nth, why },   // nth = 这一步第几次停下来等，按它去重
}
```

- **停着等的时间不算步骤的时长**：等人、断网、总停、合盖、关机，钟都停着，回来往后推（`runner.md` R-123）。
- 停下来等人的步骤等 7 天（`[run] hold_days`），前一天再提醒一次，还没人理就放弃这一步，手上的东西都留着；外部动作不明的没有期限。失败后等系统换做法的，24 小时。

失败的种类，全仓库用同一份（厂商报错、工具报错、验收、外部 agent 都往这里归）：

`transient overloaded quota auth billing bad_input too_long refused missing_cap tool env denied timeout stuck bad_output crash`

- `auth billing bad_input refused denied` 不自动重试，也不换模型（`billing`、`refused` 你写进 `[route] fallback_on` 的除外，`route.md` M-53、M-54）。理由：重试一万次也一样，换一家等于替你做决定。
- `quota`：写了备用模型就先换；没写、又知道几点恢复的，变成等待，到点自动接着做，不占名额。

### 5.5 三个层次的“再来一次” {#00-5-5}

| 层次 | 什么时候 | 做什么 | 默认上限 |
|---|---|---|---|
| 轮 | 验收没过 | 证据发回同一个会话，让它改 | 2 轮 |
| 尝试 | 出错，或改了几轮还不过 | 开新会话，可以换备用模型 | 3 次 |
| 换做法 | 还不行 | 改图：换方法、换角色、拆细 | 整个任务 2 次 |

另有一种不算失败的：步骤做成了，还发现一件会改变计划的事（`submit` 的 `news`），问一次规划方要不要改图，整个任务 3 次（`flow.md` F-116）。

三层都用完：任务标 `incomplete` 或 `failed`，把已有的东西和原因交给你。

### 5.6 参考模型 {#00-5-6}

`model/flow_model.py`，只写规则（就绪、预算、作废、收尾、等待），不超过 600 行，由强模型写；生成测试向量，另有一个 Rust 的随机模拟，按步检查不变量并在任意一步“断电”。理由：便宜模型写实现时，期望值不能也由它自己写。内核就是这么做的，`model` 这个 CI 任务现成。

## 6 运行器的数据库 {#00-6}

一个文件 `~/.open-agent/runner.db`，一个写线程。建表语句的全文在 `runner.md` 2.2 节和 `ledger.md` 第 14 节，别的领域的表由各自文档写全，**一张骨架一个号，只放它管的那些卡用得上的**：`v1.sql` 随 0.2.0（第 1 批），`v2.sql`（2A）、`v3.sql`（2B）随 0.3.0，`v4.sql` 随 0.4.0（第 3 批），`v5.sql` 随 0.5.0（第 4 批）。合进 `main` 的一个字不动，没发布过的也一样；要加表、加列，加下一个号（`runner.md` R-8）。

- 理由：先把后面几批的表建了，等真做到那批要改列，就得在用户的库上改；现在加一个空文件，不花什么。
- 用例 `upgraded_schema_equals_fresh_schema`：一路升上来的库和新建的库，表、索引逐条相同。

### 6.1 规矩 {#00-6-1}

1. **一张表只归一个领域写。** 别的领域要在同一次提交里改它，调它导出的函数 `fn xxx(tx: &mut Tx, ..)`，不直接写 SQL。理由：谁改的一眼能查到，表结构变了只改一处。由 `tools/outer.py scan` 查：别家的源文件里出现对这张表的 `INSERT`、`UPDATE`、`DELETE` 就红；读不查。只有两处例外，写死在 `outer.py` 的一个常量里：`crates/agent-runner/src/task/scrub.rs`（抹字，`runner.md` R-144）、`crates/agent-runner/src/ops/chats.rs`（临时对话留下来时改指，R-223）。再加一处，先改这一条。
2. 只有 `run:<编号>` 这类流是“状态 = 事件折一遍”。`runs`、`attempts` 是它的投影，和事件写在同一次提交里；删掉投影能从事件重建，这一条要有测试。
3. 别的变化（待办、岗位、消息、触发……）写自己的表，同时往 `events` 追加一行，写清谁、什么时候、改了什么。这一张表同时当审计、当界面的实时推送、当内部触发的来源。理由：三件事要的是同一份“发生了什么”，不建三份。
4. 钱只有三张表说了算：`accounts`、`holds`、`ledger`。运行事件里只记实际花费，不记预留。理由：预留跨任务、跨天、跨团队，放进单个任务的事件里对不上账。
5. 一天核对一次（开机时今天还没核过的也算；在后台，不挡开工，`ledger.md` L-16）：每个账户 `spent` = 它名下 `ledger` 之和；对不上以明细为准（已预留不另存，从 `holds` 现算），改过来并记一条。
6. 表结构有版本（`user_version`），升级前先备份；旧程序打不开新库，报清楚。

### 6.2 表 {#00-6-2}

| 表 | 归谁 | 主要的列 |
|---|---|---|
| `events` | R | `seq` 全局自增；`stream`、`stream_seq`（两个合起来唯一）；`v`、`kind`、`body`、`by`、`at_ms` |
| `runs` | R | `id`、`kind`（`task` `flow` `chat` `test` `check`；`check` = 验收自己开的小任务，不算层数、不通知、默认不列）、`title`、`root`、`project`、`parent_run`、`parent_path`、`owner`、`flow`、`flow_version`、`status`、`why`、`revision`、`chat_session`、`request_id`（唯一）、`cause`、`hops`、`priority`、`first_ms`、`config_pin`、`created_ms`、`ended_ms`、`next_due_ms` |
| `attempts` | R | `run`、`path`、`attempt`、`gen`、`session`、`executor`、`model`、`effort`、`status`、`outcome`、`plan`、`started_ms`、`ended_ms`、`idle_ms`、`parked_ms`（停着等了多久、从几点开始停）、`log_seq`（会话日志读到第几条） |
| `claims` | R | `res`、`mode`、`max`、`run`、`path`、`attempt` |
| `run_after` | R | 在等哪个任务做完：`run`、`on_run`，一行一件，等到就删（`runner.md` R-199） |
| `requests` | R | 命令去重：`id`、`by`、`digest`、`state`、`reply`、`at_ms`，留 7 天 |
| `accounts` `holds` `ledger` | L | 账户（一笔钱可以同时记在任务、岗位、团队、项目、当天）、预留、明细。列见 `ledger.md` 第 14 节 |
| `asks` `actions` `artifacts` | L | 待办、外部动作、交付物。列见 `ledger.md` 第 14 节 |
| `pack_data` | R | `pack`、`key`、`version`、`value`、`run`、`level`、`external`、`credential` |
| `waits` `arrivals` `triggers` `firings` `seen_files` `flows` | W | 等待、外面来的事件、触发规则、每次触发、看着的文件、流程的各版。列以 `auto.md` 的 SQL 为准；`arrivals.body`、`waits.payload` 存正文，7 天后清空 |
| `agents` `agent_versions` `teams` `messages` | A | 岗位、历史版本、团队、消息。以 `team.md` 第 1 节为准 |
| `projects` `memories` `memories_fts` `memory_uses` `memory_links` `memory_vecs` `noted` `settles` `proposals` | N | 项目；记忆（项目的目标、决定、事实也在里面）、索引、用在哪、互相替换；你还没点头的偏好；哪个任务、对话还没整理；学来的提案。历史会话的索引不在这个库里，在 `cache/history.db`（`logs history history_fts history_vecs`）。以 `memory.md` 1.1 为准 |
| `outbox` `peers` `said` `cursors` `synced` `inbound` `nodes` | C | 配过对的设备（第 3 批）；待发表（2B 就建好，空着；任务视图从那时起就读它）、配对过的人、每个聊天的回答送到第几条、每条数据流读到哪、同步过哪些对象、收到还没处理的。含 C-169 按连接和账号分键的 `pull:limit:` 拉取截止，不能投影成普通流。以 `connect.md` 为准 |

模型的冷却和调用记录**不在库里**，在 `~/.open-agent/calls/` 的文件里（归 M）。理由：直接对话平常不开库，却要和 Gateway 共用冷却。
库里不放正文（`runner.md` R-115），例外是上面写明的几处和 `memories` `memories_fts` `proposals`；诊断包不带这几张表，也不带 `cache/history.db`。

总停不在库里，在 `~/.open-agent/stops.json`（归 L）。理由：直接对话平常不开库，也要在一秒内看见总停。

### 6.3 给别的模块用的样子 {#00-6-3}

```rust
#[derive(Clone)]                        // 里面都是 Arc，克隆很便宜
pub struct Core {                       // 运行器里每个模块都拿到这一个
    pub db: Db, pub clock: Arc<dyn Clock>, pub ids: Arc<dyn Ids>,
    pub apps: Apps,                     // 当前的和还在用的配置快照
    pub bus: Bus,                       // “第几号事件之后有新的了”，只当门铃，内容去表里读
    pub paths: Paths, pub faults: Arc<dyn Faults>,
    pub last_pass: Arc<AtomicU64>,      // 调度上一圈走完的时刻，体检的 ready 看它
    pub next_wake: Arc<AtomicU64>,      // 下一次真要醒的时刻，0 = 没有（runner.md R-171）
    pub doors: Doors,                   // 执行器、验收器、渠道三张表（第 8.2 节）
    pub(crate) parts: Parts,            // 收尾、到点、家务、开机、答复、体检各一张固定的表（runner.md R-204）
    pub(crate) chores: Arc<Chores>, pub here: bool,   // 家务几点做、哪件在做（runner.md R-219）；这一次是不是 task run --here（R-5）
    pub(crate) only: Arc<std::sync::OnceLock<RunId>>, // 同一份给 Db、Tx、Reader。here 为真且尚未绑定时，业务范围是空集（R-5）
    pub slots: Arc<Slots>, pub gate: Arc<Gate>,   // 名额和送话的口子；正在停机没有、最近一次来命令的时刻（runner.md 5.1、12.1）
}
impl Db {
    pub async fn write<T, E>(&self, f: impl FnOnce(&mut Tx) -> Result<T, E> + Send + 'static) -> Result<T, E>;   // E: From<DbError>
    pub async fn read<T, E>(&self, f: impl FnOnce(&Reader) -> Result<T, E> + Send + 'static) -> Result<T, E>;     // 闭包要送到写线程去跑
}
impl Tx {
    pub fn apply(&mut self, run: &RunId, cmd: Command) -> Result<Vec<Event>, ApplyError>;  // 读状态、decide、写事件和投影
    pub fn note(&mut self, stream: &str, kind: &str, by: &By, body: Json) -> Result<u64, DbError>;
    pub fn now_ms(&self) -> u64;  pub fn new_id(&self, kind: char) -> String;  pub fn sql(&self) -> &rusqlite::Transaction<'_>;   // 写自己的表用 sql()
    pub fn app(&self, root: &Path) -> Option<Arc<App>>;     // 这个项目现在的配置，只看内存（Apps::latest）
    pub fn origin(&self) -> Option<&task::Origin>;          // 这条命令谁发的、他有哪些权限；分派处在排队以前算好，不是命令就没有
    pub fn paths(&self) -> &Paths;  pub fn rd(&self) -> &Reader;                    // rd：给收 &Reader 的函数用，读得到本事务写的
    pub fn doors(&self) -> &Doors;                          // 登记了哪些执行器、验收器；建任务的函数只拿得到 Tx
    pub fn watched(&self, stream: &str) -> bool;            // 有没有人点名订着这个流，只看内存（db/watch.rs 数着）；auto.md W-120 用
    pub fn scoped<T, E>(&mut self, f: impl FnOnce(&mut Tx) -> Result<T, E>) -> Result<T, E>;   // 一层保存点：普通失败只退这里面写的，任务副本、门铃一起退，R-19 关键失败穿透保存点
    pub fn skipped(&mut self, at: &'static str, id: &str, why: &DbError);                      // 这一条坏了，跳过；同一处连着 3 次发一条通知（runner.md R-154）
}
```

- **闭包里不许读写文件，不许调 `Apps::current()`**：全部写入排在这一个线程后面，一处慢全都慢。只有一处例外：`project::of` 认 git 副本，要读 `<目录>/.git` 和它指到的 `commondir` 两个小文件（`memory.md` N-54），别的都不读。总停、停用名单、授权各有内存缓存，照常现问。
- 普通到点与非关键挂接逐条 `scoped`，约束错时 `tx.skipped(函数, 编号, 原因)` 后继续。库满、库坏、失权、关闭及 R-19 关键失败整笔回滚，外层保存点不能吞错。取消、账本、批准失效和外部动作隔离与终态同交。
- `tx.app` 答 `None` = 这个项目还没装过：这条退回，写线程外面装好以后马上再走一轮。

`Clock` 沿用一期的。`Faults` 默认什么都不做，测试里在指定位置“断电”。

**固定的挂接点收在 `agent-runner/src/parts.rs` 一处**（`runner.md` R-204 到 R-208）：每批事件、步骤停下、尝试结束、任务结束、到点、家务、停着的往后推、你答了待办、开机补做、常驻的小任务、体检，每个时刻一张表，每行一个名字、一个函数，次序就是调用次序。要挂的，写好自己的 `<模块>::sweep(tx)`、`<模块>::on_ended(tx, run)`，往对应那张表加一行，核心的文件一个字不改。到点自己做的，只写库的叫 `sweep(tx)`，要读盘、联网、做得久的叫 `due(core)`，进家务那张表（R-219）；**写“每天一次”的，要写明是哪一行起的它**。

- 中心（`db/` `drive/` `task/` `approve/` `dispatch.rs` `runner.rs`）只循环这几张表，不点名上面的模块。要对方回一个答案才能往下走的照旧直接调。
- **总停、预算、资源占用、届号不进表**，写死在开工和上报的事务里：能摘下来的东西里不能有保命的。
- `Parts` 外面看不到；别人写的东西照旧只走 `Extra`（第 8.2 节）。
- 漏登记、两行抢同一条答复、答了没人认，各有一声响（R-208）。

## 7 对外的命令：一份枚举，三种走法 {#00-7}

所有功能都是一条命令 `Cmd`，回一个 `Reply`（包一层 JSON，各领域用自己的结构体取）。命令行、网页、渠道、会话里的工具用的是同一份。类型在 `agent-client/src/cmd/<对象>.rs`；每个对象在自己领域的目录里导出同样的四个函数 `lane read write slow`，由 `agent-runner/src/dispatch.rs` 分派，写法见 `runner.md` 3.1 节。

```rust
#[async_trait]
pub trait Control: Send + Sync {                        // 两个实现：进程内的 Runner、走 HTTP 的 Remote
    async fn send(&self, e: Envelope) -> Result<Reply, ApiError>;                          // 命令编号在信封里：断线重发带同一个，不会做两遍
    async fn call(&self, by: By, cmd: Cmd) -> Result<Reply, ApiError> { self.send(Envelope::new(by, cmd)).await }   // 起一个新编号；只有 send 要自己写
    // 应用的同步构造在 with_peer 内立即执行，流持有受信快照，见 S-149。
    fn watch(&self, after: u64, filter: Filter) -> BoxStream<'static, Result<Feed, ApiError>>;
    fn session(&self, id: &str, after: u64) -> BoxStream<'static, Result<Json, ApiError>>;   // 一个会话的实时内容，帧的写法见 gateway.md S-19
    async fn browser(&self, id: &str, ask: Json) -> Result<Json, ApiError>;                // 第 4 批：浏览器画面和你的键鼠，默认答 unavailable；不进 requests，见 gateway.md S-168
}
pub enum By { User { via: String }, Session { id: String }, Trigger { id: String }, Agent { name: String }, System }
```

- 理由：只有一份协议，审批、去重、鉴权、审计只写一遍；新界面不用新接口。
- 每个对象的 `list` 回的每一行都有 `name about state version` 四个键（没有的填空），`openagent list` 靠它们打印，不认识的键不管。
- RT-A 内部记账沿用 Control.send。G04 在 agent-client 的 lib.rs 只声明 `tokio::task_local! { pub static LOCAL_HOST: bool; }`。S01 在 HTTP 认证层按当前凭据包住本次 send 的实际轮询，仅本机终端经 gateway.token 的宿主请求为真，远程、会话工具、页面、应用、配对渠道都为假。不得用自报 by、来源头或参数替代认证。A04 在入口立即取值且核本人及原会话归属，写线程只收已核快照，缺省拒绝。G06 在原 AgentCmd 内声明 `ChatCharge`，仅此受信通道可调，不开放给 openagent 工具、help、普通命令行子命令、待办代批或外部应用，拒绝先于去重取回复。宿主进程和持本机主令牌者属于既有信任边界。
- `By::User` 就是你本人，什么都能做；收窄过的除外：配对过的人只有给他的那几项（`connect.md` C-73），你写的程序（`user:app:<名字>`）只做得了、看得到你给它的那一份（`gateway.md` S-149、S-150）。信封里的 `by` 可以省，省了就是用户；网页、渠道转发时填上是谁；程序的由 Gateway 照令牌填，它自己写的不算。存成文字时一种写法：`user:<从哪>` `session:<编号>` `trigger:<编号>` `agent:<名字>` `system`。
- `By::Session`（会话里的工具发来的）分三档，清单只在 `agent-runner/src/dispatch.rs` 有一份，别的文档写“见约定第 7 节”，不另抄：

| 档 | 哪些 |
|---|---|
| 直接做 | 下面两行没列的，全部。看、查、开任务、改图、暂停、加连接、同步、测试、备份（不带密钥、没写放哪的）、看清理会删什么、把上限调低…… |
| 变成一条待办，你点一下就办 | 改设置（`ops config set`）、认下项目变了的设置（`ops config trust`）；真的清理、删会话、删备份、删别的任务的交付物；装、启用、更新、移除能力包，删它存的数据，替你装缺的程序；把**你亲手停掉的**规则、流程、岗位重新打开（岗位让别人接手也算，`team.md` A-99），或者打开自动发布、还等你点的规则（`auto.md` W-84）；删连接；加授权、改判工具的类别、确认备份里的授权；撤别的会话的改动；收回材料（会抹掉记录）；叫对话别再用某份资料（`session drop`，也会抹掉记录）、把临时对话留下来（`session keep`，`runner.md` R-223）；把花费上限调高（岗位、团队的日上限不走这一条，照 `team.md` A-45 和提的会话比）；放人进渠道、改他能做什么、换号（`channel pair`）；把做完的结果改送给不是你本人的地方（由 `connect.md` C-222 自己改成待办）；开任务、改图、跑流程、加规则、建和改岗位团队时要的权限比会话自己的多；改图时拿掉一条必需的检查、改成不必需、换了它的参数，或者把带着它的那一步删掉、换成不带它的（`runner.md` R-37）；不是当着你的面登记、又带不出你原话的长期规则（哪几种看 `auto.md` W-50 那张表，由它自己改成待办）；改已有连接里除 `about note keep page timeout_ms at_once per_minute off` 以外的键、拿模板又盖掉登录的地址、没有隔离又不是放手档时加一个自己写了程序的连接，读过外面的、又碰过私人的以后加一个要连没去过的主机的连接（都由 `connect.md` C-123 自己改成待办）；把项目搬家，而旧位置、新位置有一个它写不到、你也没提过新位置（由 `memory.md` N-80 自己改成待办）；一次忘掉超过 10 条记忆（由 `memory.md` N-50 自己改成待办，分派那里看不出要忘几条）；把不是 agent 停的记忆重新打开（N-27，也由它自己改）；把学来的改动上线（`memory learned apply`，`memory.md` N-68）；替你下检索模型、去掉一个资料文件夹、加一个会话自己读不到的文件夹（`find.md` K-26）；带密钥的备份；写明了放哪的备份、带着别的对话的导出、导出全部记忆、要写到它自己写不到的地方的、在它自己看不到的目录里开任务和对话的（`runner.md` R-213） |
| 不行，只有你能做 | 回答待办；解除总停；恢复备份；关掉 Gateway、让救援里的再试一次；给密钥、登录连接（`conn login`；加连接照旧直接做，登录由你点 `Sign in` 或敲命令）、发登录链接、给你写的程序发令牌、放设备进来（`conn pair`、`conn allow`）、第一次设置；给“不明的外部动作”下结论；把这几种步骤放行成做完（`task release` 的 `Done`，`runner.md` R-23）：外部动作不明的、验收判不了等你看的、最近一次验收里有必需项没过或判不了的、写着必需的检查而这份结果还没验过的（`check` 步骤也算）、交的时候说要你看的、等你回答的（叫它返工、重试、再验一遍，除了外部动作不明的，照旧直接做）；扮成一个渠道（`channel about put take sent` 只认那个渠道自己的令牌，别的来源一律 `denied`）：不然会话能替你说一句 `yes 4F2` |

- 第二档怎么走：`approve::propose(tx, by, cmd, 说明)` 建一条种类是 `command` 的待办，标题由我们按命令生成（`Change preset from balanced to free`），不用 agent 自己写的话。你点 `do`，就以你的身份、用编号 `ask:<待办编号>` 执行它，只会执行一次。岗位、团队、规则的还能 `edit`：改了再做。
- **会话开任务，哪些由它写**：`NewRun` 里只有做什么、用谁、上限、在哪个项目。为什么开的、第几跳、标签、权限上限、上级、优先级在 `Origin` 里，由分派那一层按信封的 `by` 填，**命令里没有这些字段**。`who` 和图里每一步要的权限用 `wider`（`team.md` A-29）和会话自己的比：没多直接开，多了变待办，不悄悄收窄。你发布的、你点过头的流程，照它自己写的权限跑，不比。理由：不比的话，被收窄的会话开一个新任务就绕开了自己的上限；悄悄收窄的话，你说“不用隔离跑一遍”它照办了却没生效。
- 理由：以前一律拒，“帮我把这个设成……”“帮我清一下磁盘”都要你自己敲命令。改成待办，点一下就行，点头的仍然是你。第三档拒绝，是因为那几样等于“替你点头”。
- 会话用工具 `openagent`（第 11 节）发这些命令。隔离里的 `bash` 够不着 Gateway，在里面敲 `openagent …` 会提示改用这个工具。没有隔离时，会话起的命令行（环境里有 `OPENAGENT_SESSION`）也按 `By::Session` 分三档（`base.md` B-201）。

| 对象 | 动作 | 归谁 |
|---|---|---|
| `task` | `submit get list result note patch pause resume cancel retry first after release estimate resend`；`resend` 只重送做完的结果、不重做（第 4 批，`connect.md` C-222）；`note` 能带 `mode`、`files`，`retry` 能带 `path`、`model`、`executor`、`fresh` | R |
| `session` | `new`（带 `from` 的接着一个已有的会话，`gateway.md` S-141）` get send cancel compact fork export list title delete mail ack undo import sources drop keep`；`import`（导入以前的对话）、`sources`（用过哪些资料）、`drop`（这个对话别再用它）、`keep`（留下临时对话）是第 4 批的（`runner.md` R-223）；`title` 改标题（第 4 批，`runner.md` R-161）；`get` 回一个会话的样子：各条消息送到没有、看到没有（`route.md` M-97），上下文花在哪（M-135、M-136）；`send` 能带 `mode`（插一句、排队、打断、并着做），你写的程序可以不写是哪个会话（`gateway.md` S-148）；`cancel` 能带 `back`（排着没送的还给你，`route.md` M-95）；`undo` = 把会话改过的文件退回某个存档点，撤自己的直接做（存档点在隔离里看不到，只能走这条命令） | R（列表、删除、导出由 B，撤回由 P 提供函数） |
| `ask` | `list get answer log` | L |
| `stop` | `set clear list` | L |
| `action` | `list resolve` | L |
| `artifact` | `list get put diff share keep delete` | L、V |
| `cost` | `get limits` | L |
| `flow` | `check`（收名字或没存的文字）`try save publish enable disable list get import export run replay` | W |
| `trigger` | `add edit get run next enable disable delete list preview test`；`list` 能按岗位筛、能带上全部没关的等待；`arrive drop` 手工把一个等待标成等到了、不等了 | W |
| `agent` | `add edit pause resume disable archive list get find copy promote replace rollback test board call cancel keep hand_over` | A |
| `team` | `add edit pause resume disable archive list get` | A |
| `message` | `send list` | A |
| `find` | `look open status folder_add folder_list folder_remove model_get rebuild` | K |
| `memory` | `add list get edit forget export turn noted uses mode learned` | N |
| `project` | `add edit list get note resume` | N |
| `conn` | `add login`（分两步：先给网址，再收贴回来的）`logout list test sync delete`；`pair allow`（放一台设备进来、放开它多报的本事，`connect.md` C-187、C-188） | C |
| `channel` | `pair unpair list log test`，给外面程序用的 `about put take sent`（`connect.md` C-145）（`unpair` 不写渠道 = 每个渠道） | C |
| `model` | `list check stats compare add`；`add` 只往 `models.toml` 末尾加一条，不盖已有的 | M |
| `pack` | `add check enable disable pin rollback remove list update setup data`（`setup` = 缺的程序照包里写的装法装上，只收名字；`data` = 看、删包自己存的数据） | B |
| `grant` | `add list revoke confirm withdraw tool`（`tool` = 把一个工具改判成别的类别） | P |
| `ops` | `status doctor trace bundle export backup restore clean config give_env link shutdown reopen setup`；`link` 也管你写的程序的令牌（`app add list remove`，`gateway.md` S-149） | S |

- 信封沿用三期规格定过的样子：`{v, id, cmd}` 和 `{v, id, ok | err}`。`id` 就是去重编号：只给受信身份相同、同参且当前可见的重发返回已记录的结果。异源同号不泄露、不执行。具体按 R-25 至 R-27 和 R-32。
- `watch` 从 `events.seq` 之后开始推。断了带着最后一个 `seq` 重连，不会丢也不会重。

## 8 五个接口 {#00-8}

只有这五个，它们各有两个以上真实现。都从 `Extra` 登记（第 8.2 节），不进一期的十三张表。

```rust
/// 这一步怎么跑。实现：会话、外部 agent。
#[async_trait] pub trait Executor: Send + Sync {
    fn name(&self) -> &str;
    fn caps(&self) -> ExecCaps;                                 // 能不能续跑、纠偏、半路换模型、取消、用我们的工具、报用量、报审批
    async fn start(&self, job: Job) -> Result<Box<dyn Live>, ExecError>;    // 同一个 job.session 再调一次 = 接着原来的
}
#[async_trait] pub trait Live: Send {
    async fn next(&mut self) -> LiveEvent;                      // Progress | Spent | NeedsAnswer | Stopped(Report)
    async fn say(&mut self, msg: InboundDraft, request_id: &str) -> Result<(), ExecError>;
    async fn answer(&mut self, a: Answer) -> Result<(), ExecError>;
    async fn stop(&mut self, mode: StopMode) -> Result<(), ExecError>;
    async fn close(self: Box<Self>);
}
/// 做得合不合格。实现：文件、命令、表格、来源、模型复核……
#[async_trait] pub trait Verifier: Send + Sync {
    fn name(&self) -> &str;
    fn about(&self, args: &Json) -> About;                      // 属于哪一层、参数格式、要不要跑命令、要不要问模型
    async fn check(&self, subject: &Subject, args: &Json, ctx: &VerifyCtx) -> Result<Vec<CheckResult>, VerifyError>;
}
/// 怎么和人说话。实现：本机通知、Telegram、外面的程序；飞书、企业微信、Slack、Discord 可选。
#[async_trait] pub trait Channel: Send + Sync {
    fn name(&self) -> &str;
    fn caps(&self) -> ChannelCaps;                              // 按钮、文件、改已发的消息、已送达、已读
    async fn send(&self, to: &Peer, msg: &Outgoing) -> Result<Receipt, SendError>;
    async fn run(&self, inbox: Inbox, stop: CancelToken) -> Result<(), ChannelError>;
    async fn edit(&self, to: &Peer, sent: &Receipt, msg: &Outgoing) -> Result<(), SendError> { Err(SendError::Refused("cannot edit".into())) }   // 就地改（手机上的进度），caps.edit 是真才叫
    async fn find(&self, to: &Peer, msg: &Outgoing) -> Found { Found::Unsure("cannot look up".into()) }   // 说不清的那条到底发没发成；caps.find 是真才叫
    async fn fetch(&self, file: &FileRef) -> Result<Vec<u8>, String> { Err("no files".into()) }   // 处理时才下载附件
    async fn hook(&self, req: HookReq, inbox: &Inbox) -> Option<HookReply> { None }   // 只会回调、不能长连的平台走这里：/hook/<渠道名> 先问它，答 None 才当外部事件
}
/// 资料从哪来，一路一个。实现：文件夹、项目文档、记忆、旧对话、网页、连着的服务、外面的小程序。全部方法和类型见 find.md 1.2 节
#[async_trait] pub trait FindSource: Send + Sync { fn info(&self) -> SourceInfo; /* changed pieces find ready open forget 都有默认实现 */ }
// graph.rs。四种强停原因逐项关联同一结果的 evidence 下标（从 0 开始），复用 Evidence，无新事件。
pub enum StopReason { ForbiddenClass, ForbiddenConn, MissingRecord, MissingCoverage }
pub struct CheckStop { pub reason: StopReason, pub evidence: u32 }
pub struct CheckResult { #[serde(default, skip_serializing_if = "Vec::is_empty")] pub stops: Vec<CheckStop>,
                         pub id: String, pub verdict: Verdict3 /* pass | fail | unknown */, pub required: bool, pub note: String, pub evidence: Vec<Evidence>,
                         pub blame: Vec<Path> /* 汇总没过时，点名该退给哪几步；空 = 不知道 */ }
// Default 的 stops 为空。读旧事件缺字段按空，折叠只认所记 next。未知枚举值或下标越界走 Unread。
// Job、LiveEvent、Report、ExecCaps 的全部字段见 runner.md 6.1 节
```

外面的数据和动作**不做成接口**，是 `agent-runner/src/connect/` 里的几个函数（`connect.md` 第 5、6 节）：`pull(core, conn, stream, From) -> Batch`、`advance(tx, &Batch)`、`lookup(core, &Action) -> Found`、`preview`、`version(core, conn, object)`、`receipt`。HTTP、MCP、命令行三种走法在 `mcp::Pool` 里面分，外面看不见。

**每个实现都过同一套契约测试**（《04》1.3；P15-D25、D26、D30、V03、C17 写套件，放在 `testkit`，外人也能拿去自测）。新加一个工具、扩展、协议、压缩器、执行器、渠道、环境、资料来源，就在它自己的测试文件里调一次，例如 `run_tool_suite("grep", …)`；登记了却没调，`contract_*.rs` 就红。

**直接跑工具的步骤也是一个会话**，只是里面的“模型”是一个不花钱的脚本：第一次回答就是那个工具调用，拿到结果就收工。

- 理由：权限、批准、脱敏、落盘、断电后“结果不明”这些规矩只有一份，不用给“没有模型的工具调用”另写一套。多花的只是一两次落盘。
- 做法：运行器登记一个名叫 `direct` 的模型协议，价格为零；要调什么写在那条用户消息里。

### 8.1 远程机器 {#00-8-1}

远程执行端就是**另一台机器上的 `openagent`**，不另写一种工作进程。

- 连法：本机起 `ssh <机器> 'export PATH="$HOME/.local/bin:$PATH"; exec openagent rpc'`（ssh 跑单条命令不读 `~/.profile`，照默认装的也要找得到），一行一个信封，走标准输入输出。`openagent rpc` 在那台机器上找到（或拉起）它自己的 Gateway，把信封转过去。`agent-client` 的 `Remote` 因此有两种走法：本地接口、标准输入输出。
- 两种用法：`openagent --at <名字> …` 直接管那台机器上的任务；步骤写 `executor = "remote:<名字>"`，把这一步交给它做，结果、花费、待办照样回到本机的账上。
- 理由：登录、加密、断线都交给 ssh，不开端口、不发证书、不贴令牌。能力声明、授权、超时、回执用的就是第 7 节那一套，不用再定一份协议。
- **ssh 不进去的**（家里路由器后面的 Mac），由那台自己连过来：`openagent node`，它就成了一个连接，工具叫 `mac__find_files`；写 `[remote.mac] node = "mac"` 还能把一整步交给它。配对、断线、撤、线上每一句话在 `connect.md` 11.1 到 11.5。
- 没配 ssh 的人不受影响。机器连不上时标“离线”，步骤进入等待，不算失败。

### 8.2 登记口：别人加的和自带的走同一个门 {#00-8-2}

```rust
// agent-runner/src/extra.rs。类型由第 1 批骨架放，做法归 P15-R37
#[derive(Clone)] pub struct Extra { /* 不公开：以后多一种口子就是多一个方法，别人的老代码照样编得过 */ }
impl Extra {
    pub fn new(package: &str) -> Extra;                                  // 谁加的：重名报错、openagent list 里写它
    pub fn tool(self, t: Arc<dyn Tool>) -> Extra;
    pub fn extension(self, e: Arc<dyn Extension>) -> Extra;
    pub fn provider(self, name: &str, p: Arc<dyn Provider>) -> Extra;
    pub fn env(self, name: &str, f: EnvFactory) -> Extra;
    pub fn store(self, name: &str, s: Arc<dyn Store>) -> Extra;
    pub fn compactor(self, name: &str, c: Arc<dyn Compactor>) -> Extra;
    pub fn executor(self, e: Arc<dyn Executor>) -> Extra;                // 名叫 ext:<名> 的就是 ext 步骤
    pub fn verifier(self, v: Arc<dyn Verifier>) -> Extra;
    pub fn channel(self, name: &str, f: ChannelFactory) -> Extra;
    pub fn find_source(self, name: &str, s: Arc<dyn FindSource>) -> Extra;    // 名字是 source:<name>，find.md K-3
    pub fn and(self, more: Extra) -> Extra;
    pub fn core(&self) -> CoreCell;                                      // 库开好才填；没填时 get() 答 the runner is still starting（runner.md R-149）
}
pub fn builtin() -> Extra;                                               // 自带的也从这里进，每批骨架往里加
#[derive(Clone)] pub struct Doors { pub execs: Table<Arc<dyn Executor>>, pub verifiers: Table<Arc<dyn Verifier>>, pub channels: Table<ChannelFactory>, pub sources: Table<Arc<dyn FindSource>> }

pub type ChannelFactory = Arc<dyn Fn(ChannelSpec) -> Result<Arc<dyn Channel>, String> + Send + Sync>;
#[non_exhaustive] pub struct ChannelSpec { pub name: String, pub config: Json /* [channel.<名>] 去掉大家都有的那几个键，由它自己查 */, pub secrets: Arc<dyn Secrets>, pub data: PathBuf }
pub struct HookReq { pub method: String, pub query: String, pub headers: Vec<(String, String)>, pub body: Vec<u8> }
pub struct HookReply { pub status: u16, pub mime: String, pub body: Vec<u8> }
```

- 自己编一个程序：`agent_cli::main_with(args, Extra::new("my-agent").tool(..).channel("wechat", ..))`，对话和 Gateway 里都有。加的工具默认就给模型用，不要的在配置里写 `"-名字"`。**多数时候不用写 Rust**：模型协议写一个常驻的小服务、放进包里（`base.md` 第 9.8 节），命令要换个地方跑写一个环境文件（`box.md` 第 7.1 节），聊天平台写一个小程序连 Gateway（`connect.md` 17.3），执行器写一份 ACP 文件，挑法、上下文做法、钩子、验收写一个脚本（`base.md` B-296）。非写 Rust 不可的只有存储、管闸门的扩展、隔离本身、时钟和编号：它们决定许不许、落不落盘，放到外面等于让被管的管自己。
- 同一种东西重名，自带的、别人的不分，起不来：`two channels are called "wechat" (openagent, my-agent); rename one`。
- 配置里写了这个程序没有的渠道，又没写 `from`：报一条，别的照常：`channel "wechat" is not in this build; this build has: desktop, discord, feishu, slack, telegram, wecom; for a program of your own, write from = "outside"`。
- **对外的接口**：`Tool Extension Provider Env Store Compactor Executor Live Verifier Channel FindSource Control Extra HostParts RunnerParts Runner Paths Remote` 和函数 `runner::lock`、`agent_cli::main_with`、`agent_std::env::helper_main`。小版本里只许加带默认实现的方法、加字段。“别人也要造”的结构（`ExecSpec ExecStatus ExecCaps ChannelCaps EnvCaps CheckResult Receipt Report About HookReply`）都实现 `Default`，写的时候一律 `..Default::default()`；“我们造、别人只读”的标 `#[non_exhaustive]`。
- **扩展演练**：每一种口子，都有一个只用公开接口、`crates/` 一个字不改的东西真的加进来跑过。第 1 批 P15-X27（九种 Rust 口子、只有文件的包、一家新模型），2A 是 P15-B29（第十种 `FindSource` 在同一批的 P15-K02），2B、3、4 是 X28、X29、X30。过不了就回去改口子，不在演练里绕。

## 9 运行时要改的接口（归 `base`，大家照这个用） {#00-9}

TX02 G02。在已有 `DeltaSink` 内部保留不透明来源键，默认无，克隆不变。只读 `charge_origin(&self) -> Option<&str>`，只有运行时能设置。B04 主会话、B07 工具及一次性调用携带受信来源。M04 的 `Calls` 可由宿主一次绑定发送前和回执后的预算回调，协议传真实来源与最终 U 的证据，禁止由模型指定。缺来源的受管请求在发送前失败。独立本地调用没有该回调，不连库。

内核不动。运行时的六个接口还是六个，只加方法和字段；换了签名的只有两处，升级时要跟着改那一行：`EnvFactory` 只收 `&EnvSpec`，`before_model` 返回 `Vec<Injection>`（`base.md` B-172）。所有新加的方法都有默认实现，答“不支持”，不会悄悄退回本机。完整的写在 `base.md` 第 1–5、8、12 节和 `box.md` 第 9、10、13 节。

```rust
// ── 会话的控制 ──
impl Session {
    pub async fn close(&self) -> Result<(), RuntimeError>;      // 规则照 14-phase2.md#p2-close
    pub fn compact_next(&self);                                  // 下次调模型前强制压缩
}
impl Runtime {
    pub fn session(&self, id: &SessionId) -> Option<Session>;   // 宿主拿到完整的控制：批准、加预算、取消、关闭
    pub async fn one_shot(&self, req: OneShot, cancel: CancelToken) -> Result<OneShotReply, ModelError>;
}
// 给工具用的 RuntimeHandle 只多一个 close。它仍然不能批准、不能加预算。理由：不然工具能自己批自己。

/// 不开会话，只问模型一次。
pub struct OneShot { pub model: Option<String>, pub effort: Option<Effort>, pub system: String,
                     pub messages: Vec<ModelMessage>, pub format: Option<Json>, pub max_tokens: Option<u64>,
                     pub images: BTreeMap<String, Arc<Vec<u8>>> /* 消息里图片块的字节，没有会话就从这里拿 */ }
pub struct OneShotReply { pub text: String, pub json: Option<Json>, pub usage: Usage }
pub fn hook_error(text: &str) -> Option<(&str, &str)>;      // (扩展名, 原文)。运行时会在钩子的错前面加一截，要认就用它，别自己比开头
pub fn log_write_failed(message: &str) -> bool;             // 会话停下是不是因为日志写不进
//   ModelDelta 多一种 Note { text }：适配层给诊断看的一行，不给界面、不进日志

// ── 重开会话时能换的 ──
pub struct Overrides { /* 现有的 */, pub effort, pub tools, pub extensions, pub env, pub want: Option<EnvWant>, pub profile, pub role, pub prompt,
                       pub moved: Option<PathBuf> }
//   换了什么，写一条 Custom{owner="runtime", kind="names_switch"}；再重开时以最后一条为准。
//   moved = 项目目录搬了家（base.md B-227、runner.md R-158）：有值就用它造环境，不报 WrongRoot，写一条 Custom{owner="runtime", kind="root_moved"}

// ── 发给模型的请求 ──
pub struct ModelRequest { /* 现有的 */, pub format: Option<Json>, pub tool_choice: ToolChoice, pub max_tokens: Option<u64>,
                          pub wire_cap: Option<usize>, // G02，旧构造 None，不入协议
                          pub tail: usize }          // 末尾几条是这一次才有的，缓存断点打在它们前面
pub enum ToolChoice { Auto, None, Named(String) }

// ── 钩子和工具 ──
pub struct HookCtx { /* 现有的 */, pub labels: Labels, pub view: Option<Arc<Vec<ModelMessage>>>,   // 只有调模型前那个钩子有；每条带着序号和是谁说的
                     pub log: LogView,                                                     // 四个钩子都有；那一条自己带的标签（external、mark:）用 log.labels(序号) 取
                     pub emit: Emitter, pub model: ModelCaller, pub blobs: Blobs }
//   ToolCtx 也多一个 model。ModelCaller 多一个 ask(OneShot)；在工具里、钩子里调的，用量自动记，不用再报
//   ToolCtx、HookCtx 都多 home（最外面那个会话）和 via（从最外面那次调用起的编号）：按会话记的一律用 home 当键（base.md B-261）。RuntimeHandle 多一个 inside：在工具里面再开一个小会话（B-260）
//   ToolCtx、AssembleCtx、CompactCtx 也都多一个 log: LogView，只读本会话已落盘的记录：range 给消息，records(owner, kind) 给某个工具、扩展写的 Custom，labels(seq) 给那一条自己带的标签（base.md B-175）
pub struct Injection { pub draft: InboundDraft, pub once: bool }              // once = 只加进这一次请求，日志里留一条 Custom，不进以后的历史
//   before_model 改成返回 Vec<Injection>
pub struct CallView { /* 现有的 */, pub spec: Arc<ToolSpec>, pub recheck: bool }                        // true = 批准过了、马上要跑，这一遍只认 Deny；扩展的 rechecks() 答真才会被再问一遍
//   on_event 改成每个扩展一条队列，慢了不卡主循环
//   ToolCtx、HookCtx 都多一个只读的 tools: Arc<[ToolInfo]>：这个会话有哪些工具，哪些藏着
trait Tool { /* 现有的 */
    fn forward(&self, args: &Json) -> Option<(String, Json)>;   // use_tool 用：过闸以前就换成真正的那个工具
    fn in_script(&self) -> bool { true }                        // 能不能在脚本里叫；submit、agent 这几个答假（tools.md T-113）
    fn restores_secrets(&self) -> bool { false }                // 参数里的 [secret:x] 进工具前换不换回真值；只有 write、edit 答真（base.md B-37）
}
trait Extension { fn gates(&self) -> bool { true } }            // 只加字、只加工具的答假；里面的会话和直接工具步骤只去掉答假的（base.md B-262）
//   RuntimeParts 的 safe_pick 先固定权限和可回退的核心，pick 在此范围内挑哪些工具直接给、哪些进目录；late，会话开着以后才有的工具从这里找（base.md 2.3 节）。不放 RuntimeOptions：那是能比较的纯数据

// ── 密钥 ──
pub enum KeyRef { Env(String), Cmd(Vec<String>), Secret(String) }   // 一期的写法不变，多一种 Secret = ~/.open-agent/secrets/<名字>，权限 0600
//   密钥真值在日志、提示词、错误里自动换成记号，写回文件时再换成真值（base.md 第 8 节）

// ── 执行环境 ──  EnvWant Keep EnvLimits HideSet Net Narrow NarrowFiles Blocked KeyRoute 都派生 Debug Clone PartialEq Eq
pub type EnvFactory = Arc<dyn Fn(&EnvSpec) -> Result<Arc<dyn Env>, EnvError> + Send + Sync>;
pub struct EnvSpec { pub session: SessionId, pub root: PathBuf, pub ro: Vec<PathBuf>, pub want: EnvWant }
#[derive(Default)]
pub struct EnvWant {
    pub rw: Vec<PathBuf>,                     // 根目录以外还能写哪
    pub hide: Vec<PathBuf>,                   // 看不到哪：密钥目录、令牌文件
    pub hide_why: BTreeMap<PathBuf, Blocked>, // hide 里哪几个不是“照配置藏的”、那句话怎么说（rule 和办法）；键和 hide 里的写法一样，没有的照平常说（box.md E-10）。由 plan 填
    pub hide_set: HideSet,                    // 默认藏哪一份：None（放手档不藏）| Normal（默认）| Strict（谨慎档多藏几处）
    pub net: Net,                             // Open（默认）| Only(Vec<String>) | Off
    pub limits: EnvLimits,                    // memory_mib disk_mib: Option<u64>，cpu_milli pids: Option<u32>；没写 = 不限
    pub limits_from: BTreeMap<String, String>, // memory cpus pids disk 各写在哪，碰到上限时照着说（base.md B-229）
    pub image: Option<String>, pub image_setup: Vec<String> /* 建进镜像的，只在容器里有用，box.md E-140 */, pub setup: Vec<String> /* 在根目录里、用会话自己的隔离跑，E-141 */,
    pub image_setup_from: Option<String>,     // image_setup 写在会话自己改得到的文件里（项目的角色、流程）时，是那个文件；别的是空（box.md E-140）
    pub keep: Option<Keep>,                   // 关了以后留着根目录以外的文件，同一个 key 再开接着用；没写 = 关了就删（box.md E-195）
    pub pass_env: Vec<String>, pub set_env: BTreeMap<String, String>,
    pub secrets: BTreeMap<String, KeyRef>,    // 变量名 → 密钥引用；起进程那一刻才取，不进日志
    pub programs: Vec<HostProgram>,           // 你点过头、在隔离外跑的命令行（base.md B-264）；HostProgram { name, path, keep, stop, ask, text, set_env, reads }
    pub needs: Vec<String>,                   // 环境里要有的程序（python3、uv…）；缺了就说清缺什么。做不到的保护由 net、limits 自己报
    pub keys: Vec<KeyRoute>,                  // 哪个主机用哪把钥匙：真钥匙不进隔离，由外面的代理加上（box.md 第 9 节）
    pub owner: String,                        // 哪个任务的，清理残留时用
    pub project: String, pub preset: String,  // 归哪个项目（副本写原来的目录）、开会话时的权限档，由 App::plan 填。没有隔离时，准备命令拿这两样去问（act.md P-154）
    pub read_only: bool,                      // 整个根只读：验收、只读调查用
    pub not_root: bool,                       // 自己是 root 时，隔离里换成普通用户（connect.md C-129）；别的时候不起作用
}
pub struct Narrow { pub pack: String /* 报错时写谁 */, pub net: Option<Net>, pub files: Option<NarrowFiles> }   // 空的那一项照会话
pub struct NarrowFiles { pub see: Vec<PathBuf>, pub write: Vec<PathBuf> }
pub struct Keep { pub key: String /* <任务或会话>/<根目录哈希>，App::plan 填，base.md B-256 */, pub days: u32 /* 多少天没人开过就自己删 */ }
pub struct ExecStatus { /* 现有的 */, pub notes: Vec<(&'static str, Json)> }   // 限额到了、给了密钥、有东西没杀死；bash 照着写进日志（box.md E-47）
pub struct ExecSpec { /* 现有的 */, pub outside: bool, pub program: Option<String> /* 归哪个点过头的隔离外程序跑，base.md B-265 */, pub runs: Vec<ProgramRun> /* program 有值时才有：拆好的一段段词，不经过 shell */, pub narrow: Option<Narrow> /* 这一条命令比会话窄：断网、只通名单、只看得到哪些文件，box.md E-185、E-216 */, pub rw: Vec<PathBuf> /* 你点过“这个文件夹都行”的，这一条命令也写得到，box.md E-186 */, pub hosts: Vec<String>, pub secrets: BTreeMap<String, KeyRef>, pub keys: Vec<KeyRoute>, pub limits: Option<(EnvLimits, String /* 写在哪 */)> /* 只管这一条命令，和会话的取较小的，box.md E-214 */, pub set_env: BTreeMap<String, String> /* 只给这一条命令的变量，同名的盖过 EnvWant.set_env */ }   // outside、hosts：要跑出隔离、要连名单外的网址，权限扩展看到就问一次。secrets、keys 只给这一条命令；keys 给的是假口令，外面的代理换成真的（box.md E-182）
pub struct ProgramRun { pub and: bool /* 前一段没成就不跑 */, pub words: Vec<Word> }
pub enum Word { As(String), Copy { before: String /* "--path=" */, file: PathBuf /* 真实路径 */, sum: Option<String> /* 问过你的才有：放行时的 sha256 */ } }   // act.md P-142
//   EnvError 多三种。Lost { message }：命令送出去了，连接断了，不知道做完没有，工具记成结果不明，不重跑（box.md E-223）。另两种的显示都是第 14.1 节那一行：Blocked(Blocked) 藏起来的、连不上的，问你也没用；Outside { path, blocked } 在工作区以外，闸门照样去问（base.md B-202）
trait Env {  /* 现有七个方法照旧 */
    fn caps(&self) -> EnvCaps;                                                  // 实际做到了什么：隔离、断网、限额、后台进程
    fn cwd(&self) -> PathBuf;                                                   // 下一条命令从哪个目录开跑，只读；默认答根目录，记着 `cd` 的环境答记着的那个（act.md P-48）
    async fn start(&self, spec: ExecSpec) -> Result<JobId, EnvError>;           // 后台进程
    async fn job(&self, id: &JobId, op: JobOp) -> Result<JobState, EnvError>;   // 读输出、写输入、停
    async fn jobs(&self) -> Vec<JobState>;
    async fn narrow(&self, net: Net) -> Result<(), EnvError>;                   // 网络只能收紧，不能放宽；自动收紧只有 `act.md` P-127、P-64 两处
    async fn hide(&self, paths: Vec<PathBuf>) -> Result<(), EnvError>;          // 从下一条命令起看不到这些；只加不减
    async fn write_outside(&self, path: &str, bytes: &[u8]) -> Result<PathBuf, EnvError>;   // 你点过头的，写到工作区以外；藏起来的照旧不许写
    async fn close(&self);                                                      // 会话关闭时：停后台进程、删容器；写了 keep 的，家目录留着
}

// ── 写文件 ──（os.rs）
pub fn replace_file(path: &Path, bytes: &[u8], mode: u32) -> io::Result<()>;   // 整份换掉一个文件：断在哪都只有旧的全文或新的全文。规矩在第 16 节第 11 条

// ── 存储 ──
trait Store { /* 现有的照旧 */
    async fn list_all(&self) -> Result<Vec<Listed>, StoreError>;                     // 坏了的会话也列出来，不让一个坏文件挡住整个列表
    async fn delete(&self, id: &SessionId) -> Result<(), StoreError>;
    async fn erase(&self, id: &SessionId, seqs: &[Seq]) -> Result<(), StoreError>;   // 正文换成 Gone，编号和结构保留
}
```

- **主程序从不在你的项目目录里跑 `git`**：隔离里的命令写得了 `.git/config`（不拦，不然 `git remote add`、`husky install` 就坏了），里面能藏一段会执行的配置，我们在外面跑一次 `git status` 就替它执行了。要读仓库信息就直接读文件，或者放进会话的环境里跑；合并用的 `git merge-file` 在空的临时目录里跑。
- 造环境仍是同步函数，容器在第一次跑命令时才起。理由：很多会话根本不跑命令，不该为它等几秒。
- 注入的话由 `provider/shape.rs` 加一行来源（“来自扩展 memory”）。只改 agent-std，不动内核。
- 一次性调模型花的钱：在工具里调的，合计算进这次工具结果的用量，每一笔另写一条带 `call` 的 `Custom{owner="runtime", kind="usage"}`；在钩子里调的，写一条不带 `call` 的。运行器从日志里记账，一次调用有明细的只记明细，不再记合计（`base.md` B-47、`ledger.md` L-18）。
- 扩展名、工具名、钩子仍受一期的规矩管：钩子 2 出错算拒绝，30 秒超时可配。

### 9.1 材料的标记（归 `act`） {#00-9-1}

```rust
pub struct Label { pub external: bool, pub credential: bool, pub sens: Sens, pub loose: Vec<String> /* 读过哪些没标过级别的文件夹，act.md P-139 */ }   // 合并 = external、credential 各取“或”，sens 取高的，loose 取并集
pub enum Sens { Normal, Private, LocalOnly }                           // 普通（默认）| 私人 | 只留本机
```

- 级别配一次就行，不用逐份填：按目录（`[[data]]` 的 `path`、`level`）或按连接（连接文件里的 `level`）。没配就是普通。
- `credential` 只记是否接触过凭证，识别见 `act.md` 第 6.1 节，出站见第 6.2 节。新会话没有带入材料时为假。命中即置真，级别至少为 `Private`，写 `mark:credential`，不存值或其指纹。摘要、交付物、包数据、记忆、消息和任务交接都带完整标记，合并后不能降级。
- 旧记录缺字段或库列为 `NULL` 表示未知。载入前在本机隔离复扫完整原文和来源，先遮盖再交付。确认从未接触才能写假，缺原文、来源不全或复扫失败就按受影响处理，阻断这份材料及相关出站。三张表的新行明确写 0 或 1，已有库用追加迁移，不能用默认 0 补旧行。
- `Private` 只能给名单里的服务，默认是你配好的都算。`LocalOnly` 不发给云端模型和外部服务，选模型时直接排除（模型条目写 `local = true` 的才算本机）。
- 理由：对话 1 要“数据敏感级别”，也要“隐私敏感任务限制模型来源”。三级够用，再多就没人会配。

### 9.2 向量、语音、图像（归 `route`，文件 `agent-std/src/media.rs`） {#00-9-2}

```rust
impl Media {
    pub async fn embed(&self, texts: &[String]) -> Result<Vec<Vec<f32>>, ModelError>;
    pub async fn transcribe(&self, audio: BlobRef, lang: Option<&str>) -> Result<Transcript, ModelError>;   // 带每句的起止时间
    pub async fn speak(&self, text: &str, voice: Option<&str>) -> Result<BlobRef, ModelError>;
    pub async fn image(&self, prompt: &str, size: Option<&str>) -> Result<BlobRef, ModelError>;
}
```

- 默认的向量不走这里：检索用随安装带的本机小模型（`find.md` 第 2 节），`embed` 只给 `[find] model` 点了名、用自己向量服务的人；重排也在这个文件（`find.md` K-33）。
- 每样在 `models.toml` 里配一个条目：地址、模型名、密钥引用、单价。走兼容 OpenAI 的地址，所以云端服务和本机服务（Ollama、whisper.cpp 之类）都能接。没配就答“没配”，用到它的功能照实说缺什么。
- 不进 `ModelProvider`。理由：那个接口是“流式对话”，四样都是“发一次、收一次”，硬塞进去两边都难看。
- 花费和模型调用走同一条记账路：用以前先 `Media::at(blobs, have, spent)`，说清字节从哪取、材料什么级别、花的钱交给谁（`route.md` 第 14 节）。

## 10 装配（归 `base`） {#00-10}

### 10.1 三步 {#00-10-1}

```rust
// agent-std/src/setup/
pub fn load(dirs: &Dirs) -> Result<Snapshot, Vec<Problem>>;                     // 只读文件，没有副作用；错了说清哪个文件哪一行
pub fn build(snap: Arc<Snapshot>, host: HostParts) -> Result<App, BuildError>;  // 建名字表和 Runtime
impl App {
    pub fn digest(&self) -> &str;
    pub fn runtime(&self) -> &Runtime;
    pub fn snap(&self) -> &Arc<Snapshot>;                                       // 手里这份快照：要读配置、包清单的工具从这里拿（tools.md 的 find_tool、fetch、search）
    pub fn act(&self) -> Arc<Act>;                                              // 权限、标记、存档点共用的那一份
    pub fn plan(&self, want: &SessionWant) -> Result<SessionPlan, PlanError>;   // 合并出每一项，并记下为什么是它
    pub fn probe_list(&self, want: &SessionWant) -> Vec<String>;                // 开会话以前探哪几种环境，不多探（base.md B-219）
}
/// 每个项目现在的那份，和还在用的几份旧的。热换在这里面
impl Apps {
    pub fn new(home: &Path, host: HostParts) -> Apps;                              // 存着 host，每造一个 App 都用它从头登记一遍
    pub fn current(&self, root: &Path) -> Arc<App>;                                // 看一眼文件，变了就重读；同一个项目一秒内不看第二次（两层的 config.toml、packs.lock、缺着东西的技能每次都看）
    pub fn latest(&self, root: &Path) -> Option<Arc<App>>;                         // 只看内存，写线程里用
    pub fn reopen(&self, root: &Path, digest: &str) -> (Arc<App>, Option<String>); // 第二个是“读不回来，用了现在这份”那句话
    pub fn session(&self, id: &SessionId) -> Option<(Arc<App>, Session)>;          // 换过配置以后，开着的会话还找得到
    pub fn problems(&self, root: &Path) -> Vec<Problem>;
}
pub type Reg = Arc<dyn Fn(&mut Registry) -> Result<(), RegistryError> + Send + Sync>;
#[derive(Clone)] #[non_exhaustive]
pub struct HostParts { pub helper: Option<PathBuf> /* 隔离里的帮手程序（box.md E-9），`build` 抄进 `BoxConfig.helper`。`main_with` 填自己的路径；嵌进别人程序的填自己的，并在 `main` 第一行调 `agent_std::env::helper_main()`，它认得那三个隐藏子命令，不是就回 None；没填也能写文件，只是少几样保护 */, pub clock, pub secrets, pub ids, pub diagnostics, pub calls: Arc<Calls>, pub envs: Arc<EnvProbe> /* 宿主先探好环境能不能用，存 60 秒；plan 只读它 */, pub extra: Vec<Reg>,
                       pub models: Vec<(String, ModelEntry)>, pub tool_names: Vec<String> /* 宿主的扩展会交出哪些工具 */, pub late: Option<Late> /* 会话开着以后才有的工具（自己写的草稿工具，tools.md T-88） */, pub late_list: Option<Arc<dyn Fn(&SessionId) -> Vec<ToolSpec> + Send + Sync>> /* 它们的清单，find_tool 用 */,
                       pub args: Option<Arc<dyn Fn(&Json /* 参数说明 */, &Json /* 参数 */) -> Result<(), String> + Send + Sync>> /* 问你以前先查参数，agent_runner::args_fit 给；没给就只查是不是对象（tools.md T-16） */,
                       pub pool: Option<Arc<Pool>> /* MCP 连接池；没给由 build 造 */,
                       pub embedder: Option<Arc<Embedder>> /* 检索的小模型，一个进程一份；没给由 build 造（find.md 2.2） */,
                       pub search_line: Option<Arc<dyn Fn(&App, &SessionWant) -> Option<String> + Send + Sync>> /* 系统提示里“能搜哪几处”那一行（base.md B-230） */,
                       pub in_use: Option<Arc<dyn Fn() -> BoxFuture<'static, Result<InUse, String>> + Send + Sync>> /* 还在用的会话和配置编号，清理前先问；没给、问不到，就什么都不删 */,
                       pub version: Option<Arc<dyn Fn(&ActionDesc) -> BoxFuture<'static, Option<String>> + Send + Sync>> /* 一个外部对象现在是第几版，C 给；没给就不比（act.md P-102） */ }
impl HostParts { pub fn new(home: &Path) -> HostParts; }                           // 时钟、密钥、编号都给真的，别的空着；外面的程序用它造，再改字段
pub struct InUse { pub sessions: BTreeSet<SessionId>, pub digests: BTreeSet<String> }
pub enum Level { Call, Step, Post, Role, Task, Workspace, Flow, Config, Builtin }          // 从高到低，Post = 岗位。和 9.1 节的 Sens（敏感级别）是两回事
pub struct Want { /* 和第 5.2 节的 Who 一样；std 不认识 flow，运行器负责转 */ pub profile: Option<String>, pub prompt: Option<String>,
                  pub image: Option<String>, pub image_setup: Option<Vec<String>>, pub bins: Option<Vec<String>>, pub setup: Option<Vec<String>> /* 要什么镜像、往镜像里装什么、什么程序、先跑哪几条准备命令。只有角色文件、流程的 [defaults]、配置写得了，单个步骤写不了（base.md B-229） */,
                  pub most: EnvLimits /* memory cpus pids disk：一条命令最多用多少，能写的地方同上 */ }
pub struct SessionWant { pub who: Vec<(Level, Want)> /* 宿主把自己有的几层各给一份，谁盖谁由 plan 算 */, pub root: PathBuf, pub limits: Limits,
                         pub labels: Labels, pub bound: Option<Bound> /* 最多能做到哪一步：岗位、上级收窄下来的，team.md */, pub attended: bool, pub extra_ext: Vec<String>, pub env: EnvWant }
pub struct SessionPlan { pub cfg: SessionConfig, pub over: Overrides, pub preset: String, pub why: Vec<Why>,
                         pub fallback: Vec<String>, pub skills: Vec<String>, pub intro: Option<String>, pub heavy: bool,
                         pub notes: Vec<String> /* 开头要打印给人看的话：预设的 note、换了环境那一行 */ }
pub struct Why { pub what: String, pub value: String, pub from: String, pub reason: String, pub over: Option<String> /* 被盖掉的下一层写的是什么、从哪来；没有别的层是空 */ }
```

- **一个项目一份**：`root` 先换成项目根，没有项目的目录用“只有全局”那份。没有会话、10 分钟没人用的丢掉；连接池、模型冷却几份共用。
- 运行器自己的扩展、工具要用开好的库，可 `Apps` 要先造：它们拿的是 `Extra::core()` 给的 `CoreCell`（里面是 `Arc<OnceLock<Weak<Core>>>`），`runner::core` 开好库再填；没填时答 `the runner is still starting`。
- 配置变了就 `load` 一份新的；有错就继续用旧的，并报出来。跑着的任务用旧快照跑完。每份快照的小文件（配置、角色、权限档、流程）按摘要存一份副本，任务还在用就不删。
- **授权、停用名单、总停、权限档不进快照**，每次都读最新的。理由：收回权限必须马上生效；放宽也从下一次调用起生效。
- 运行器、Gateway 用 `extra` 加上自己的扩展和 `direct` 协议，用 `models` 加 `direct` 条目。`agent-std` 不认识它们。
- 任务记下开始时那份配置的编号（`App::digest`），以后开会话用 `Apps::reopen(项目, 编号)`。例外：因为配置停下的（没有合格的模型、没价格、钥匙不对），改好以后换到新的（`runner.md` R-124）。

### 10.2 谁说了算 {#00-10-2}

从高到低：**这次调用写的 > 步骤写的 > 岗位写的 > 角色写的 > 任务写的 > `[workspace."<路径>"]` 写的 > 流程的 `[defaults]` > 配置的 `[defaults]` > 内置默认**。

- 每一层只收它自己的键（第 10.4、10.5 节）：`[workspace."<路径>"]` 只有预设、权限档、环境，和这个目录的 `rw hide net`（`base.md` B-176），不能写模型。要按项目换模型，写在可信项目自己的 `config.toml` 里，算配置那一层，不算点名。执行器只写在调用、步骤、岗位、角色、任务、流程里，没有全局默认。
- 模型的允许名单、预算上限、授予的权限是“顶”，谁都不能超过；顶默认是“全部已配的模型”。
- 模型、档位、备用、角色、工具、技能、环境、预设、执行方式、预算都走这一个函数，不许各写一遍。
- `never` 不分高低：每一层写的（步骤、岗位和它各级团队、任务、流程的 `[defaults]`，外层流程的也算）合在一起，变成 `never:` 标签（`runner.md` R-128）。
- 子 agent：没写的，用父会话的（算“任务写的”那一层，`team.md` A-11）；权限和父取交集；岗位用自己的。
- 模型能写按用途的名字：`@small`、`@strong`、`@main`，从 `[roles]` 查。这不算你点名，模型不合适时照常换。
- 会话标签由运行器开会话时一次贴全（`runner.md`）：`flow: project: agent: root: run: mark: cap: never: dry:`。授权的范围、试跑、“这个项目以后都行”都靠它。

### 10.3 三档预设（归 `act`） {#00-10-3}

预设 = 一套权限档 + 一个环境 + 一套网络。`preset = "free" | "balanced" | "careful"`，写在配置、角色、流程、步骤、命令行里都行。

| 预设 | 权限档 | 环境 | 网络 |
|---|---|---|---|
| `free` 放手 | 全放行 | `local` | 通 |
| `balanced` 平衡（默认） | 只问：发给别人、花钱、对外发布、删外部的、改别人的权限、跑出隔离，和认不出来的 | `sandbox` | 通 |
| `careful` 谨慎 | 再加：写文件、改自己账户里的东西、新网址 | `sandbox` 或 `container` | 只通名单；在容器里是断的（容器里做不了名单） |

- 三档都先执行硬性拒绝。会话接触凭证后，从首次起确认可控出站的规则也适用于 `free`，见 `act.md` 第 6.2 节。
- “跑出隔离”是一次工具调用带着 `outside: true` 来问，答“这类以后都行”就不再问。常用命令（装包、构建、git、起本地服务）在隔离里直接能跑，逐条清单在 `box.md` 第 1 节。
- 原来的 `default` 权限档还在。已经写了 `profile = ` 的老配置照旧，不受预设影响。
- 这台机器没有可用的隔离：有人在场就用 `local`，读写工作区放行（能撤），命令要批；没人在场：有容器就用容器；没有，默认清单带来的命令行去掉、照跑，点名要命令行或者要写工作区以外的才不开工，说清缺什么、有哪几条路（`act.md` P-32）。

### 10.4 配置里的键 {#00-10-4}

| 键 | 默认 | 归谁 | 从哪批起 |
|---|---|---|---|
| `preset` | `balanced` | P | 1 |
| `model`、`profile`、`compactor`、`[trust]`、`[mcp.*]`、`[limits]`、`[ext.*]`、`[env.local]` | 照旧 | B | 1 |
| `[defaults]` `role` `effort` `prompt` `tools` `extensions` `store` `env`（全局默认用哪个环境，能写一串，用第一个能用的；自己写的环境也写在这。没写就照预设） | 见 `setup/names.rs` | B | 1 |
| `[roles]` `small` `strong` `review` | `review` 没写就先用别家里最便宜的，没有别家才用 `small`，再没有就用主模型（`route.md` M-18）；`strong` 没写就用主模型 | M | 1；`review` 2B |
| `[env.sandbox]` `rw` `hide` | 常用缓存目录可写；密钥目录看不到 | E | 1 |
| `[env.container]` `engine` `image` `image_setup`（建进镜像的命令，看不到项目） `runtime` `memory` `cpus` `pids` `disk`（这四个只给容器，在容器里盖过 `[env]` 的） | 自动找 docker、podman；不限 | E | 1 |
| `[env]` `copy_dirs`（开并行副本时把哪些大目录一起带过去，只在能写时复制的盘上）`ssh_agent`（没有可用的 ssh-agent 时替你起一个，加没口令的默认私钥，macOS 上口令存在钥匙串里的也加）`bins`（干活要有哪些程序）`setup`（第一次跑命令前，在项目里先跑的几条准备命令）`memory` `cpus` `pids` `disk`（一条命令最多用多少，`base.md` B-229） | 空；`true`；空；空；不限 | E | 1 |
| `[workspace."<路径>"]` `preset` `profile` `env` `rw` `hide` `net` | 无；按目录配不同的规则 | E | 1 |
| `[net]` `private`（主程序能抓哪些内网地址）`proxy`（我们自己往外连经哪个代理，`base.md` B-293） | 无；没写就看环境变量 | E | 1 |
| `[budget]` `task_usd` `day_usd` `warn` `unknown_price` `review_share` | 无人看管 5、20；0.8；`estimate`；0.15 | L | 1 |
| `[budget]` `task_steps` `day_steps` `task_hours` `task_retries` `ask_over_usd` | 5000 次模型调用、每天 20000 次、累计 72 小时、200 次重试（第一次不算）；不设。前四个都只管无人看管的，防免费模型停不下来 | L | 1；`ask_over_usd` 2B |
| `[ext.breaker]` `remind` `repeat` `repeat_ok`（同样的调用第几次提醒、第几次拦、哪些工具不数） | 3、20，写 `false` 是关；无 | L | 1 |
| `[run]` `rounds` `attempts` `switches` `replans` `parallel` `stall_minutes` | 2、3、2、3、4、30 | R | 1；`switches` `replans` 2B |
| `[run]` `hold_days` `active` `max_starts` `max_nodes`（停着等人几天；同时有多少个没做完的任务；一个任务最多开始几次、展开成几步） | 7、10000、20000、20000 | R | 1；`max_nodes` 2B |
| `[run]` `depth` `sessions` `heavy` `children` `posts` `keep_awake`（最多几层子 agent、同时几个会话、几个重的进程、一个会话最多几个没做完的子 agent、一共最多几个在用的岗位、有活时不让电脑睡） | 3、8、4、20、50、`true` | R | 1；`children` `posts` 2B；`keep_awake` 3 |
| `[route]` `fallback` `allow` `deny` `policy`（能写包名） `command`（一条命令） `weights` `value` `fallback_on`；`[[route.rules]]` | 空；`allow` 没写 = 全部已配的 | M | `fallback` `allow` `deny` 1；别的 2B |
| `[route.way]` `items` `steps` `material` `at_once`（清单多于几项分头做、几步有先后就先画图、材料占窗口多大先规划、同时做几项，`route.md` M-161） | 5、4、0.5、4 | M | 2B |
| `[context]` `engine`（一条命令，或包名） `timeout_ms` `summarize` | 内置的；10 秒；`true` | M | 2B |
| `[gateway]` `port` `autostart` `idle_minutes` `listen` `public_url` `terminal`（终端进不进 Gateway，`gateway.md` S-139） `stream`（要不要逐字推） | 自动选空闲端口并写进 `gateway.json`；`true`；10；只听本机；无；`auto`；`true` | S | 1；`listen` `public_url` 2A；`terminal` 4 |
| `[trace]` `otlp` `headers`（边跑边把追踪送到哪；只认你自己的配置，`gateway.md` S-153） | 无，不往外送 | S | 4 |
| `[ui]` `mask_private` | `true`（私人内容先遮住，点一下看；能按设备关掉） | S | 4 |
| `[auto]` `min_every` `hops` `per_hour` `watch_files`（一条规则最多看多少个文件） | 见 `auto.md`；20000 | W | 3 |
| `[flow]` `try_usd`（`flow try --real` 超过它要加 `--yes`） | 1 | W | 3 |
| `[memory]` `auto` `preferences`（听出来的偏好：`ask` 先问你、`always` 直接留、`off` 不听）`inject` `learn_usd` `keep_after`（同一种活做成几次，问你要不要存下来） | `true`、`"ask"`、5、见 `memory.md`、3，写 `false` 是不问 | N | 4；`keep_after` 3 |
| `[find]` `model`（`builtin`、`off`，或一个 `do = "embed"` 的 `[media.<名>]`）`rerank`（一个 `do = "rerank"` 的条目）`files`（要不要搜项目里的文档） | `builtin`；无；`true` | K | 2A；`rerank` 4 |
| `[[find.folder]]` `path` `name` `level` `project`；`[find.source.<名>]` `run` `replaces` `always`（只读你的全局配置和开着的包，`find.md` K-3、K-27） | 无 | K | 2A；`[find.source.*]` 2B |
| `[notify]` `to`（以前管一点，`base.md` B-79） `quiet` `[notify.on]` `[channel.telegram]`；`[channel.*]` 都有 `from`（只有一个值 `"outside"`：等外面的程序连进来，`connect.md` 17.3；没写 = 用自带的） `hear` `private`（私人内容 `show` 照发还是 `hide` 只发标题） | 本机通知；无；`show` | C | 4 |
| `[mcp.<名>]` 多一个 `share`（几个会话共用一个进程；很多服务把状态放在进程里，共用会互相踩） | `false`；官方连接器的模板写 `true` | C | 2A |
| `[mcp.<名>]` `reads`（看不到的那几处还给它哪些）`hide`（写 `false` 整个不藏，`connect.md` C-206） | 空；`true` | C | 2A |
| `[search]` `mcp`（写 `off` 就不搜）`tool` `args`；`[tools]` `direct_bytes` `script`（要不要 `run_script`）`script_calls`（一段脚本最多叫几次） | 自带一家不要钥匙的；16384；`true`；200 | T | 2A |
| `[[program]]` `name` `place` `keep` `stop` `ask` `text` `set_env` `reads`（会在后台留一个进程的命令行，只读你的全局配置，`base.md` B-264） | 无 | B | 2A |
| `[[memory.kind]]` `name about fields confirm auto`、`[[memory.rel]]` `name about from to`（自己加记忆的种类、关系，`memory.md` 1.4；`pack.toml` 里同样两段） | 空 | N | 4 |
| `[retention]` `artifacts` | 30 天 | S | 1 |
| `[retention]` `sessions` `work` `savepoints` `runs` | 永久、7 天、14 天、180 天（一次性的会话、不属于任务的事件也跟 `runs`） | S | 4；`work` `savepoints` 以前管一点（`base.md` B-79） |
| `[retention]` `min_free_gb`（剩余空间的线，**全仓库只有这一条**：低于它先清能重做的、通知你；低于四分之一不开新活） | 2 | S | 4；以前管一点（`base.md` B-79） |
| `[retention]` `savepoints_gb` | 10，每个项目 | P | 4 |
| `[backup]` `every` `keep` `dir` | 见 `gateway.md` | S | 2A |
| `[[hook]]` `on` `run`（`base.md` B-296） `place`（在会话的隔离里还是在外面跑，B-140） `timeout_ms` `tools`（对 `before_tool` `before_persist` 都管用） `events` `on_error` | 无 | B | 2A |
| `[[data]]` `path` `level`（`normal` `private` `local_only`）；模型条目和连接文件里的 `max_data` | 无；`private` | P | 2A |
| `[media]` `transcribe` `speak` `image`（写 `models.toml` 里 `[media.<名>]` 的名字；这一样只配了一个的，不写也用它，`route.md` M-180） | 无 | M | 4 |
| `[channel.feishu]` `[channel.wecom]` `[channel.slack]` `[channel.discord]` | 无；用户选装 | C | 4 |
| `[remote.<名字>]` `ssh`（或 `cmd = [...]`，连容器用；或 `node = "<设备>"`，`connect.md` C-204）`root` | 无 | C | 3；`node` 4 |

“从哪批起”那一栏：到那一批以前，写了也收，不起作用，会说一句；已经管一点用的，那一句里说清管到哪（`base.md` B-79）。未知的键照一期的规矩报错。理由：打错字的配置悄悄不生效，最难查。

### 10.5 文件放哪 {#00-10-5}

| 文件 | 内容 | 归谁 |
|---|---|---|
| `config.toml`、`models.toml`、`profiles/`、`prompts/`、`skills/` | 照旧 | B |
| `agents/<名字>.md`、`agents/<名字>.trial.toml` | 角色文件，照 `14-phase2.md#roles`，加十五个键：`fallback`、`preset`、`env`、`executor`、`prompt`、`out`（只交这个格式）、`identity`（浏览器用哪个身份）、`image`、`image_setup`、`bins`、`setup`、`memory`、`cpus`、`pids`、`disk`（`base.md` B-229）；试岗的题 | B、A |
| `commands/<名字>.md` | 照 `14-phase2.md#commands` | B |
| `flows/<名字>.toml` 或 `.json` | 流程文件，第 5.2 节 | W |
| `environments/<名字>.toml` | 命令换个地方跑：一个文件一种环境（`box.md` 第 7.1 节）；项目目录里的不读 | E |
| `packs/<名字>/<版本>/pack.toml`、`packs.lock` | 能力包；装了哪些、哪一版、哈希 | B |
| `connections/<名字>.toml`、`executors/<名字>.toml`、`tokens/`、`cache/` | 连接：用哪个包、哪个账号、密钥引用；外部 agent 怎么起；登录换来的令牌；工具清单的缓存 | C |
| `node.toml`、`node/` | 这台自己当设备时才有：给出去哪些文件夹；令牌、账、存着的结果（`connect.md` C-195、C-196） | C |
| `calls/` | 每个模型的调用记录、谁在冷却到几点 | M |
| `sessions/index/<年-月>.json` | 列会话用的索引，按月分；只重写变了的那个月 | B |
| `sessions/temp/` | 临时对话，关掉就删；不备份 | B |
| `cache/history.db` | 历史会话的索引（指针、全文、向量），自己的连接，用时开、用完关；坏了从日志重建，不备份 | N |
| `cache/find/*.db`、`models/search-<号>/` | 检索的索引，一路资料一个文件，坏了重建；随安装带的小模型（程序旁边有就用程序旁边的）。都不备份 | K |
| `run/ssh.sock`、`logs/outside.jsonl` | 替你起的 ssh-agent；隔离外起过哪些程序（`box.md` E-200） | E |
| `run/packs/<包>.lock` | 这个包起的进程停完没有（`base.md` B-110，`box.md` E-166） | E |
| `tool-stats.json`、`tool-vectors.json`、`locks/files/` | 工具成败历史、说明的向量、写文件时排队用的锁。不备份 | T |
| `forgotten.jsonl` | 你要求忘掉的东西的编号；恢复旧备份后照它再抹一遍 | N |
| `secrets/<名字>`、`secrets/index.toml` | 一个文件一个密钥，0600；到期时间、绑哪些主机、哪些项目能直接拿真值 | B |
| `off.toml`、`config.lock`、`snapshots/`（含 `last-good`，`--safe` 用它）、`pack-data/`、`backups/config/` | 停用名单；改配置用的锁；配置快照；包能写的目录（其中 `pack-data/<包>/host/` 只给在隔离外跑的那一半：浏览器程序、登录，隔离里看不到）；改配置前的备份 | B |
| `chat-history` | 你在对话里敲过的话，最近 1000 条，只有你能读；`--private` 的不进；`session delete`、`memory forget` 时跟着删；不备份 | B |
| `trusted/<项目哈希>/` | 你信任过的项目，那几段会跑程序、会放宽的设置认到哪一份（`base.md` B-273）；不备份 | B |
| `stops.json` | 总停 | L |
| `grants.toml`、`grants.used`、`approvals.jsonl` | 授权（还有认过的工具类别、每个项目认得的远端、收回的材料、备份里待确认的）；每条授权最近用在哪（不备份）；直接对话里批过什么。改写时加锁、先写临时文件再改名 | P |
| `runner.db`、`artifacts/`、`work/`（其中 `work/peers/` 是手机聊天自己那间，文件只有这一份，要备份，`connect.md` C-132）、`savepoints/`、`gateway.json`、`gateway.token`、`logins.json`、`logs/`、`boots.json`、`restoring.json`、`backups/auto/` | 运行时的数据 | R、L、E、P、S |

**库里存路径**：数据目录下面的一律存相对的，进出只走 `Paths::{rel, abs}`；项目目录存绝对的，搬了用 `project edit --root`。理由：换了用户名、搬了家目录，库还能用。

**技能放哪**（五处，都是一个技能一个文件夹，里面有 `SKILL.md`）：官方的在 `packs/<包>/skills/`，开包时抄进 `packs/<包>/<版本>/skills/`；你自己的在 `~/.open-agent/skills/`、`~/.agents/skills/`；项目的在 `<项目>/.open-agent/skills/`、`<项目>/.agents/skills/`；外面拿来的、学出来的都变成包。带后一种写法，是因为 Codex 也认它，一份两边用。

项目目录 `<项目>/.open-agent/` 照一期的规矩：默认不可信。不可信时只读说明文件、技能说明和**新名字**的斜杠命令。

名字重了谁盖谁：内置 < 官方包 < 你的全局文件 < 可信项目；别人的包排在内置和你的文件之间，但和内置同名的那份不读（`base.md` B-299）。和二期规格相反，理由：你自己写的东西不该被装进来的包悄悄盖掉。流程、命令、技能都照这个顺序；角色只有一处不同：可信项目里的只能加新名字，和内置的、你全局的同名就不用（`team.md` A-91）。

### 10.6 跑着的时候改东西，各在什么时候生效 {#00-10-6}

一句话：**你点名改这个任务的，这个任务在安全点换；改的是模板（全局默认、流程、岗位、包），只管以后新开的；收回权限的，马上。**

安全点 = 正在问的那一句、正在跑的那批工具都做完，下一次问模型以前。

| 改了什么 | 对谁生效 | 什么时候 | 记在哪 | 哪条规则 | 哪条用例 |
|---|---|---|---|---|---|
| 全局默认模型 | 新开的对话、任务；开着的对话、在跑的任务都不动，想换就敲 `/model` 或点名换 | 开工那一刻定下 | 任务的 `config_pin`，每步的 `chosen` | `route.md` 1.1、`base.md` B-72、B-210 | `config_change_does_not_touch_a_normal_run`、`a_changed_default_leaves_open_chats_alone` |
| 你点名给这个任务换模型 | 就这个任务 | 在跑的那步到安全点换，同一次尝试、同一个会话；没开始的直接用新的 | `patched`、`chosen` | `flow.md` F-81、F-82，`runner.md` R-65 | `model_change_keeps_the_same_attempt`、`cut_in_the_middle_of_a_swap` |
| 发布过的流程又发一版 | 以后新开的；在跑的用开始时那一版跑完 | 发布成功那一刻 | `flows` 多一版，旧的留着 | `auto.md` W-80、W-83、W-85 | `publish_does_not_touch_running`、`v1_waiting_while_v2_published` |
| 当前任务的计划 | 就这个任务，图多一个版本；依据没变的步骤，做完的留着 | 提交那一刻；在跑的那步照 `flow.md` 8.5 | `patched`：谁、为什么、从第几版到第几版 | `flow.md` F-73 到 F-80，`runner.md` R-191 | `keep_18_of_20`、`patch_file_from_the_terminal_changes_a_running_task` |
| 收回一项权限 | 全部：在跑的、排着的、旧版流程开的 | 下一次动作以前；批过还没用上的，管得到的也收回 | `grants.toml` | `act.md` P-41、P-102，`ledger.md` L-148 | `revoke_applies_to_running_session`、`revoked_mid_batch_stops_rest` |
| 批过的外发，换了收件人、内容、账号 | 就那一次批准 | 当场作废，要重新问；有长期授权盖得住的不问 | 待办、动作表 | `act.md` P-48 到 P-50 | `approved_for_a_sent_to_b_is_denied`、`event_moved_after_approval_is_denied` |
| 岗位改版 | 下一次接活；改窄了的，在跑的也换 | 改窄的在安全点换 | 岗位多一版，`narrowed` | `team.md` A-4、A-5，`runner.md` R-66 | `narrowed_role_swaps_too`、`narrowed_role_applies_on_reopen` |
| 换人（`agent replace`） | 还没开始的步骤、以后的每一件，都归新的；旧的手上正做的那一次做完，尝试、会话不换 | 提交那一刻 | `agents.next`，`replaced` 那条 | `team.md` A-99、A-100 | `swapped_out_post_leaves_no_work_behind`、`the_next_morning_belongs_to_the_new_post` |
| 能力包升级、退回 | 新开的会话和任务 | 多要一样权限的，先问你，点头以前用旧版 | `packs.lock` | `base.md` B-69、B-105、B-106 | `upgrade_more_permission_asks_only_diff`、`snapshot_roundtrip` |
| 停用一样东西、总停 | 全部，在跑的也算 | 马上 | `off.toml`、`stops.json` | `base.md` B-76，`ledger.md` L-77 | `off_applies_to_open_session`、`total_stop_reaches_running_steps` |
| 技能的文字 | 全部，在跑的也算 | 下一次打开它时读到新的；读进去的那份原文在会话日志里 | 会话日志 | `base.md` B-69、B-123 | `snapshot_roundtrip` |
| 连接换了账号 | 全部 | 先问你一次，答以前照用旧的；换了以后，旧账号的授权、批准都不算数 | 待办 `account:<连接>` | `connect.md` C-9，`act.md` P-48 | `switch_account_asks_once` |
| 预算、时长、步数 | 你点名的那个任务、步骤；`[budget]` 里的默认值只管新开的，每天总数当天就改 | 马上，不停活；改到比花掉的还少，停在下一次问模型以前 | `patched`、账户那一行 | `flow.md` 8.5，`ledger.md` L-3、L-9、L-29 | `raising_a_limit_keeps_the_step_running` |
| 预设换档 | 对话里 `/preset` 只管这个对话；配置里的 `preset` 只管新开的 | 规则从下一次调用起；环境、网络要重开会话 | 会话的名字表 | `act.md` P-29、P-43，`base.md` B-194 | `preset_switch_keeps_history`、`tightened_profile_applies_next_call` |
| 换执行器 | 就这一步 | 停下，开新会话；文件和接手单交过去 | `patched`、`chosen` | `flow.md` F-130，`runner.md` R-224 | `another_executor_gets_the_sheet_and_the_files` |
| 定时规则 | 以后的每一次；排着的作废，在跑的跑完 | 提交那一刻 | 规则的 `rev` | `auto.md` W-47 | `edit_voids_queued` |
| 配置改坏了 | 谁都不变，接着用上一份好的 | 读的时候发现，点名哪一行 | `ops status` | `base.md` B-71、B-83，`gateway.md` S-70 | `config_set_reads_whole_before_write`、`bad_config_runs_on_last_good_whole` |

- 拿不准算哪一类，看你有没有点某个任务的名：`config set`、`flow publish`、`agent edit`、`pack update` 没点，改的是模板；`task patch`、`task retry`、`/model`、`cost limit run:…` 点了；`agent replace` 点了那个人的名，所以连在跑的任务里还没开始的步骤也归新的。所以“跑到一半能换模型、角色、工具”和“在跑的固定用旧版”不打架：前一句是你点名改它，后一句是没人点名时它自己不变。
- 不等的只有收紧：授权、停用、总停、权限档文件、密钥，每次动作前读最新的，用着旧版流程、旧配置的任务也一样。放宽从下一次调用起。
- 配置里把 `preset` 从 `free` 改成 `careful`，管不到正在跑的。要收紧正在跑的那个：`task patch` 它的 `who.preset`；急的先 `openagent stop`。
- 断电：每一行都是一次提交或一次改名，要么是旧的要么是新的；“换到一半”的（安全点换模型、换账号）记着还没换完，重开接着换。
- 以后多一样能改的（软件工厂的仓库规则、个人助手记住的习惯），先照那句总则想清是模板还是点名，在表里加一行、配一条用例，不用动已有的行。理由：每样各定各的，越能改，越说不清现在跑的是哪一份。

### 10.7 提醒你、问你、停下来的那些数 {#00-10-7}

都是配置的默认值，写在各领域里，**内核一个都没有**：内核只认“停在批准上”“停在预算上”“被打断”这几种状态，几次、几成、几分钟它不知道。以后的领域包能在自己的流程、岗位里写的，是跟着一件活走的那几样：最多花多少、几步、多久、重试几次、返工几轮、停着等几天、循环几次没进展就停。别的（重复几次提醒、几成算快用完、几次问你要不要存下来）是你这台机器的习惯，只认你自己的 `config.toml`：包不许带这份文件（`base.md` 第 9.1 节），它想要别的数，写进说明里由你改；要等外面的结果，用 `wait` 步骤，别让模型一遍遍查，就碰不到第 20 次那一拦。

| 数 | 默认 | 在哪改 | 规则 |
|---|---|---|---|
| 同样的调用，第几次提醒模型换办法 | 3 | `[ext.breaker] remind`，`false` 不提醒 | L-104 |
| 第几次拦下，再来一次就停这一轮 | 20 | `[ext.breaker] repeat`，`false` 整个关 | L-105、L-106 |
| 命令自己带着 `sleep` 的，第几次拦 | 120 | 跟着 `repeat` 走，总是它的 6 倍 | L-102 |
| 额度用到几成，提醒你、开始省着花 | 八成 | `[budget] warn` | L-30、L-38 |
| 没人看着的活，最多花多少、几步、多久、重试几次 | 5 美元、5000、72 小时、200 | `[budget]` 那几个 | `ledger.md` 第 4 节 |
| 估价多高先问你一声 | 不问 | `[budget] ask_over_usd` | L-36 |
| 多久没动静算卡住 | 30 分钟 | `[run] stall_minutes` | R-81 |
| 返工几轮、试几次、换几次做法、因为新情况问几次规划方 | 2、3、2、3 | `[run] rounds attempts switches replans` | 第 5.5 节 |
| 停着等你几天 | 7 | `[run] hold_days` | L-50 |
| 无本地轻量证据时，项数超过几项考虑分工、几步考虑画图、材料比例、同时做几项。等待和强制复核优先，跨供应商复核须有授权 | 5、4、五成、4 | `[route.way]` | M-161 |
| 同一种活做成几次，问你要不要存下来 | 3 | `[memory] keep_after`，`false` 不问 | N-97、M-38 |
| 一共几个在用的岗位，agent 再招就先问你 | 50 | `[run] posts` | A-96 |
| 盯着的事几次结果一样就停、同一对象一小时最多开几个任务 | 3、20 | 那条规则的 `end.stall`、`[auto] per_hour` | W-112、W-38 |

**下面几个写死，不给配**，理由各不相同：

- 连着 3 次非正常启动就停掉自动续跑、5 次进救援（R-88、S-73）：起不来多半就是配置写坏了，这时候再去信配置，就救不了自己。
- 一个工人坏 3 次不再重起、同一处坏 3 次告诉你（R-168、R-154）：那是我们自己的毛病，不是你的习惯。
- 说不清的外部动作隔多久查一次（L-65）、重连和补送隔多久一次：照对方服务的规矩来，改短了会被它限住，改长了多等。
- 连着点好 5 次算“不必要的打扰”、批过 3 次把“以后都行”放到第一个（L-159、P-91）：只用来数、只换按钮的先后，问不问一次都不变。
- 等你的第 1、3 天和到期前一天各提醒一次（L-50）：要短，改 `hold_days`。

## 11 给模型用的工具 {#00-11}

| 工具 | 干什么 | 归谁 | 在哪个包 |
|---|---|---|---|
| `read` `write` `edit` | 照旧，加并行键 | T | std |
| `bash` | 照旧，加“放后台”、`outside`、`hosts` | E | std |
| `process` | 看后台进程的输出、给它输入、停掉 | E | std |
| `grep` `find` `ls` | 照 `14-phase2.md`，搜内容改用 `regex` | T | std |
| `fetch` | 读一个网页，转成文字 | T | std |
| `view` | 看一张图片或一页 PDF | T | std |
| `find_tool`、`use_tool` | 工具太多时按说明找；调用一个没直接给的工具（权限照那个工具的算） | T | std |
| `run_script` | 跑一小段脚本，里面一次叫很多个工具 | T | std |
| `search` | 上网搜 | T | std |
| `lookup` | 查已有的资料：文件夹、项目文档、记忆、旧对话、读过的网页、连着的服务；打开一条。只读 | K | runner |
| `media` | 转写、念出来、画图 | T | std |
| `todo` | 当前会话的待办 | M | std |
| `ask_user` | 问你一个问题，不停工 | M | runner |
| `agent` | 叫子 agent、交给岗位、接着问、取消 | A | runner |
| `message` | 给另一个 agent 发消息 | A | runner |
| `org` | 提议新岗位、改团队 | A | runner |
| `task` | 看任务、改图、暂停、取消；第 2B 批起能把大活交成任务（`submit`，`runner.md` R-163） | R | runner |
| `submit` | 按格式交这一步的结果。后台任务的每个 agent 步骤都有；写了 `out` 或验收的必须交，别的只用来说“缺材料、缺登录、没有变化、有新情况”和给下一次留话 | R | runner |
| `deliver` | 把文件登记成交付物 | L | runner |
| `memory` | 记、改、忘，接着做一个项目；要找用 `lookup` | N | runner |
| `timer` | 过一会儿、到几点、每周几叫我 | W | runner |
| `flow` | 把做过的事存成流程、跑一条流程 | W | runner |
| `make_tool` | 写一个新工具（能叫已有的工具）、试跑、当场用 | T | runner |
| `openagent` | 管 openagent 自己：看状态、接连接、改设置、备份、清理、管定时。就是第 7 节的命令，三档照旧 | R | runner |

- 工具说明进固定开头，越多越贵。默认候选名单（B-64，按 T-11 实际展示）：`read write edit bash process grep find ls lookup fetch todo agent ask_user task memory timer find_tool view run_script`（`lookup`、`run_script` 从第 2A 批起；`run_script` 评测不过线，就改成有连接或网页包时才带），配好搜索的（或网页包开着的）再加 `search`；其余由角色、能力包或 `find_tool` 带进来（工具单出自默认清单的会话里藏着，整份列了工具的没有，`base.md` B-22）。下列全量估算只作容量参考，实际执行下面的分层预算。固定开头的 token 数写进测试，涨了要说明理由（一期约 1700–1800；第 4 批做完最多约 7900：正文和两段 655，新加的 15 样照上限 5550，老四样现在约 1500，另给它们这一期新加的参数留 200；照写好的几份说明估，实际约 6500。原来写的 3300 是错的：到第 2A 批就多 12 样，照它每样连参数表只剩 129 个）；数法一律是字节数除以 4、向上取整，测试不联网；工具说明写短：新加的，说明不超过 150 token，连参数表不超过 350（一期那四样 167 到 329，照旧）；`agent org task` 三个参数多，不超过 500。
- 名字、参数一旦发布就不改，要改就加新的。理由：旧会话的日志里有旧名字。
- **实际请求的总预算。** 批 1 的 P15-B20 先用空项目、无用户覆盖、标准角色的第一条真实组装请求记基线，不假定以后工具存在。批 2A 起 P15-T05 对普通对话固定自动开场要求 ≤16384 字节（4096 估算 token），加当前轮自动推荐、记忆、项目摘要等增量后 ≤24576 字节（6144）。按请求计，冷暖、命中和未命中都测，不能减去缓存。另测明确选定的专业角色、岗位、步骤或编程场景，固定部分 ≤31600 字节（7900），自动增量仍 ≤8192 字节。只检测到仓库也要保留普通对话对照，按 T-11 容纳已授权的 write、edit、bash，不得升档，不能靠装插件、历史重任务或提高候选数量自动扩容。
- 计量用实际发出的系统文字 UTF-8 字节（含分隔、工具列表、目录、技能）加同次工具数组的紧凑 JSON 字节，先合计再除四向上取整。T-11 为内置系统和其他固定段预留 4096 字节、技能 1024 字节，剩余给 `# Tools`（含前置分隔、名称说明和目录）与定义数组。目录+技能不重复计。各分项原限额同时生效。用户原文、历史、必需的约束与证据、工具结果、附件和自定义长提示另列实际量，完整输入始终再过 route 的模型窗口和输出预留检查。合成标准负载不能把系统自动产生的字偷偷改记成用户输入。可选推荐先让位，硬条件放不下时保留原文并显式报告容量不足，不得先删限制再调用。此处估算独立于供应商实报 token、费用与首字实测。
  - PG-WIRE 双检。B30 检查中立数组并将扣除本次固定系统 UTF-8 后剩余的工具字节写入 `ModelRequest.wire_cap`（正式会话必有，含安全回落，禁止扩展自填）。实际适配器在最终请求序列化后、首次传输和每次重试前，再独立核工具数组实际 UTF-8 字节（紧凑 JSON，含外壳、转义、括号和逗号，字段缺失按空数组），加上由协议另添的固定系统文字或工具降级说明。中立和实际两值各自都要过，不叠加收费。增量 8192、组、窗口和总额仍分别守线。换模型或重试重新计算，越界或无法计量在发出该次请求前报 Invalid，记录接收数 0。原始请求的账和外部效果不回滚。非标准适配器若不能出具同等检查，正式有限额的调用不可派给它。
- 唯一额外扩容是用户在可信个人设置主动提高 `direct_bytes` 到超过 16384 时的单独对照。固定部分仍 ≤55808 字节，连 8192 增量最多 64000 字节，仍须适合模型窗口，超出走目录。记录选择原因，普通组、专业组必须用默认值独立过线。只逐个点名、扩展自报或项目配置都不能提升整体上限。
- runner 包里的工具都只经 `Control` 干活（第 7 节）。对话进程里的 `Control` 是走 HTTP 的那个，首次获准使用才按 R-98 连接或拉起 Gateway。授权和工具发现与服务存活分开（PG-COLD）。
- 一次性运行（`-p`）里，`agent` 默认一直等到做完。理由：跑完就退出，没有下一轮来收后台结果。

## 12 命令行 {#00-12}

不带命令就是对话，和一期一样。加这些，全部走第 7 节的 `Cmd`：

| 命令 | 归谁 |
|---|---|
| `gateway`、`ui`、`rpc`、`service install/uninstall/start/stop/restart/status`、`setup`、`doctor`（加 `--fix` `--bundle` `--probe`）、`app add/list/remove`（给你写的程序发令牌）、`backup [list/delete]`、`restore [<目录>/--here]`、`clean`、`trace`、`export`、`update [--check]` | S |
| `task run/list/show/result/first/pause/resume/cancel/retry/note/release/resend`，`task patch <编号> <文件>`（改图，`runner.md` R-191）；`run` 有 `--model --effort --way --review`（先给你看计划，点了才开工）`--whenever`（不急，让别的先）`--hold`（先记着，不开工）`--after <编号>`（等那件做完再开，可以写几次），`after <编号> [<编号>…]` 换掉在等谁、后面空着就是不等了，`retry` 平常接着上次的做，有 `--model`、`--executor <名字>`（换一家接着做）、`--fresh`（从头来），`release <编号> --path <步骤>` 放行停住的一步：`--done`（可带 `--set 键=值` 或 `--output <文件>`，就用你改过的结果往下走）、`--rework "<哪里不对>"`、`--check`、`--skip` | R |
| `ask list/show/answer/log`、`approve`、`reject`、`action list/resolve`、`artifact list/get/diff/share/keep/delete`、`stop`、`resume`、`cost`、`cost limit` | L |
| `flow new/check/try/save/publish/enable/disable/list/show/run/export/import/replay`、`trigger add/list/show/edit/run/enable/disable/delete/preview/test/arrive/drop` | W |
| `agent add/list/show/edit/pause/resume/disable/archive/copy/promote/replace/rollback/test/find/call/cancel/keep/hand_over/board`、`team add/list/show/edit/pause/resume/disable/archive` | A |
| `lookup "<词>"/open/folder/status/model/rebuild` | K |
| `memory add/list/get/edit/forget/export/uses/mode/learned`（`memory search`、`memory open` 等于 `lookup --in memory,chats`、`lookup open`）、`project …` | N |
| `connect add/login/logout/list/show/test/sync/delete`（`delete` 先列出谁在用，要 `--yes`；没屏幕的机器导入网页登录：`login web --identity <名> --state <文件>`；删掉一个：`logout web --identity <名>`）、`mcp login/logout/list`、`channel add/pair/unpair/list/test`；`node pair/allow/remove`（在主程序这头敲），`node join/leave/log` 和不带动作的 `node`（在那台设备上敲） | C |
| `pack add/new/check/enable/disable/pin/rollback/remove/list/update/setup/data`（`data` 归 R；`add` 收目录、GitHub、git 地址、压缩包网址）、`session list/fork/delete/export/import/sources`（`fork` 有 `--upto --read-only`，`delete` 有 `--keep-memories --imported <来路>`，`export` 有 `--to`，`sources` 有 `--drop --use`）、`secret set/list/remove`、`config get/set/undo/trust`（自己改文件，不用 Gateway） | B |
| `allow add/list/revoke/confirm/withdraw/tool/stats`、`undo`、`explain`（为什么被拦、为什么选了它；`explain preset <名字>` 打出那一档的规则文件） | P |
| `model list/add/check/stats/compare`（`add <厂商>/<模型>`：从公开目录抄一条写进 `models.toml`，你敲了才联网） | M |

- 对话里的 `/model /effort /compact /stop /resume /undo /agents /cost /fork /retry /edit /queue /memory /keep /sources /help` 走同样的函数。
- 选角色用 `--role <名字>`（二期规格里叫 `--agent`，1.5 里 `agent` 是长期岗位，所以改名）。
- 全局选项 `--at <名字>`：对另一台机器说同样的话（第 8.1 节）；`--safe`：用上一份好的配置起来，扩展、包、连接都不装；`--temp`：临时对话，关掉就删（`base.md` B-308）。
- 每条命令都有 `--json`。退出码照一期，不改含义。
- 给人看的、给模型看的字，照一期用英文。

## 13 本地接口 {#00-13}

| 方法和路径 | 干什么 |
|---|---|
| `POST /v1/cmd` | 一条 `Cmd`，回一个 `Reply` |
| `POST /v1/login` | 用一次性码换一个只给这个浏览器的令牌；能逐个列出、撤掉，撤掉马上断开 |
| `GET /v1/events?after=<seq>&filter=&session=` | 单向推送。内容是 `events` 表里的行；带 `session` 时把那个会话的实时文字合着推 |
| `GET /v1/sessions/<编号>/events?after=<seq>` | 一个会话的 `Update`，含实时文字 |
| `POST /v1/files`、`GET /v1/artifacts/<编号>` | 传文件、取交付物 |
| `GET /v1/image?url=<地址>` | 替网页取一张外面的图（`gateway.md` S-31） |
| `GET` `POST /hook/<名字>` | 外部通知入口，验签。名字是渠道的先交给它的 `hook`（第 8.2 节） |
| `/v1/node/*` | 你的设备连进来的路，自己一种令牌（`gateway.md` S-187） |
| `GET /health` | 活着没有、在哪个阶段、版本、协议版本；带 `proof`，证明答话的真是它 |
| `GET /`、`/ui/*` | 控制台 |

- 只绑 `127.0.0.1`。检查 `Host`、`Origin`（你登记过的来源也行，`gateway.md` S-151）、令牌。令牌在 `gateway.token`（0600），打开控制台时用一次性链接带进去，不用手工贴。
- 协议版本不一样时：旧的 Gateway 没活干就让它退出换新的；有活干就继续用旧的，并提示。

## 14 出错和被拦 {#00-14}

### 14.1 被拦的写法（全仓库一种） {#00-14-1}

```rust
pub struct Blocked { pub what: String, pub rule: String, pub file: Option<String>, pub ways: Vec<Way> }
pub enum Way { Once, Session, Flow, Project, Forever, Edit { file: String, line: String }, Instead(String) }
```

- 给模型的一行：`blocked: <做什么> | rule: <哪条> (<文件>) | to allow: <办法>`。`Way` 只管能写进 `to allow:` 的这几种。给人的待办上，按钮照待办的 `Choice` 列的来（`ledger.md` 7.1 节），有的没有对应的 `Way`。
- `Instead` 是换个做法，例如“把包装进工作区”。能给就给。
- 类型定义在 `agent-runtime`；`agent-client` 只依赖 `agent-flow`，所以放一个 JSON 一样的结构体，由 `agent-runner` 转。
- **没有 `ways` 的拦截不许合并**，由脚本查。唯一的例外是总停，它的办法是 `openagent resume --all`，只停了一个范围的写 `openagent resume <范围>`（`ledger.md` L-79）。

### 14.2 接口的错误码 {#00-14-2}

`bad_request not_found conflict denied stopped over_limit unavailable incompatible internal`。每个都带一句人能看懂的话。`conflict` 用于“你看到的版本过时了”和“现在的状态做不了这件事”（已经答过的待办、钩子里叫自己的会话）。

### 14.3 错误文字 {#00-14-3}

照 `12-errors.md` 的规矩：短、英文、不带密钥。写进自己文档的错误文字就是最终文字，测试按字比对。

**话里点名的命令，发出去的这一版要能用。** 还没做的，先只说缺什么、怎么办；命令那半句由做这条命令的那张卡加上。这一版根本出不来的话（例如还没有岗位，提到岗位的那句）不用改：那条命令先登记着，敲了答 `not built yet: <卡号>`，`every_command_we_suggest_works_in_this_version` 看那张卡的批次比这个程序的版本晚，就放过；发到那一版还这样答就红。不手写放过的名单：名单会过期，删它又要改别的卡的文件。这一条每批的门都跑（P15-X32），先认上一级的清单：`openagent <对象> --help` 里要列着那个动作，只有一个词的看 `openagent --help`；给命令自己加 `--help` 认不出来，命令行库见了它就打帮助、退出码 0，没做的也一样。理由：照着敲只得到 `not built yet`，比不说还糟；只说一次的话，等命令做好，它已经用掉了。

## 15 谁提供什么 {#00-15}

别的领域只用这些函数，不直接碰对方的表和文件。签名里省了错误类型。各领域可以在自己文档里把签名补全；要改名字或含义，写进“要改约定”。

| 归谁 | 函数 | 谁用 |
|---|---|---|
| B | `setup::{load, build, env_names, gc}`、`App::{plan, act, calls, pool, probe_list, off}`（最后一个：这样东西停用了没有，用之前问一句）、`Apps`、`agent_runtime::{hook_error, log_write_failed}`、`agent_runtime::os::replace_file`（整份换掉一个文件，第 16 节第 11 条）、`trust::{sum, follow}`（工具写了你点过头的项目配置，写以前取一份、写成以后交回去，`base.md` B-273）、`packs::get::download`（下一个文件并核 `sha256`，`base.md` B-242）、`packs::{add, enable, on, ready, narrow, …}`（`on`：现在启用着哪些包；`ready`：没跑过的准备命令补跑；`narrow`：这个包的进程该收到多窄）、`plug::ask`（问别人的程序一句，`base.md` B-296）、`Snapshot`、`doctor::all_checks`、`sessions::{seen_at, expire, forget_typed}`（最后一个：把你打过的某几句从输入历史和会话目录里去掉）、`temp::{is_temp, left, wipe, sweep}`、`import::chats`、`sources::{of, seqs}`、`done::{of, line}`、`Vault::hide`、`store::lock_holder`（哪个进程占着这个会话） | 全部 |
| E | 三个环境 `local` `sandbox` `container`；`env::probe(&BoxConfig).await -> Vec<EnvReport>`、`env::missing(..)`、`env::socket_notes(&BoxConfig)`（放开了 docker 的提醒）、`env::sweep(&BoxConfig) -> Swept { waiting }`（清残留，靠锁判断谁还在用；`waiting` 是容器引擎没答话、没开的那句原因）；`env::ssh_agent(&BoxConfig) -> SshAgent { socket, locked }`；`env::autorun(&Path) -> bool`（是不是开机、开终端自己跑的文件）；`env::jobs_of(任务)`；`env::for_place(..)`（包的程序在哪起）；`env::{open_held, copy_held}`（打开、整份抄一个文件；打开的不是给的那个真实路径就报错，防换链接）；`env::hold(d, 包)`（它的进程在，锁就占着）；`env::veil`（隔离外起的服务，看不到藏起来的那份名单）；`env::reap::{add, remove, stop}(pgid)`、`env::reap::give_up(会话)`；`env::{keep_files, files}`（主程序把能同时打开的文件数提上去以后，命令照旧用原来的数）；`workspace::can_clone(&Path) -> bool`；`workspace::{open, merge, drop}`（副本；`open`、`merge` 都收 `&Act`、`&MakeEnv`：按存档点铺、合之前先留一点；git 在后一个造的环境里跑）；`net::guard::{client(rules), skew_ms, others_up}`（主程序自己上网用；这台机器的钟和对方差多少；别的外网主机还通不通） | B、P、R、T、C、S、L、K、M |
| P | `grants::{check, add, revoke, list, scopes, withdrawn}`（`scopes`：这个会话对得上哪些范围，起网页包时传给它；`withdrawn`：收回了哪些材料，自己不解析 `grants.toml`）；`labels::{of, join, mark, expect, fits, level_of, outside_this_round}`（`level_of`：这个路径现在算哪一级）；`would(..)`（不执行，只说会怎样）；`preset::resolve(name, attended, have)`、`preset::first_usable(names, have)`（`env` 写了好几个时挑哪个）、`Preset::fits`；`save::{take, restore, list, diff, written, checkout, hold, at_start, outside_of, moved}`（`diff`：起点那份没了答 `None`，不答空表；`outside_of`：上一次尝试已经在外面跑过哪些命令；`moved`：项目搬了家，存档点跟着挪）；`actions::{describe, recorded, picked, answered, pick_label, paths, local_paths, command_class}`（按钮上的字只有 `pick_label` 这一处；`paths`：这次调用碰哪些本机路径；最后一个只看命令原文归类）；`need::{check, given}`（跑到一半要密钥）；扩展 `permissions` `actions` `labels`（没有叫 `grants` 的扩展，授权由 `permissions` 自己查） | B、R、S、V、M |
| F | 第 5.1 节 | R、W、A、V、M |
| R | `task::{create, detach, brief, reach, finish, in_use, trim, trim_loose, one_off, scrub, scrub_all, scrub_data, data_files, repin, rebase}`（`trim_loose`、`one_off`：不归哪个任务的旧事件、一次性的旧会话；`rebase`：项目目录搬了家）；`task::fork::{branch, branch_as}`（抄一段会话日志，不要库）；`chats::leave_out`（备份的那份里抹掉临时对话的字）；`session::aside`；`Tx::{apply, note, app, paths, rd, doors, watched, scoped, skipped}`；`events::page`；`requests::clean(tx, before_ms)`；`runner::core`（只开库）；`Extra`、`builtin`（第 8.2 节）；`Core`；`Control`；`Remote`；`runner::lock`；`Db::{backup_to, epoch}`；接口 `Executor` | 全部 runner 里的领域 |
| L | `approve::{ask, answer, void, void_open, still_open, rebody, propose, carry_out, on_ended, take, untake, dropped, later_of, waived, by_text, server, shift, clock}`（`shift(tx, run, slept_ms)`：关机、暂停多久，待办的期限就推多久，`run` 空 = 全部；`rebody`：开着的那条补一段正文，编号不变；`clock`：最早还有哪个钟没走完；`by_text`：谁答的，用人话写；`server`：外部服务反过来问你，接到 C 的 `Wire`）；`budget::{open, reopen, share, hold, close, short, settle, left, carve, raises, estimate, ask_first, watch, say, thrift, reconcile, sweep, on_answer, one_call, one_shot, outside}`（`outside`：不属于任何任务的花费也进账；`ask_first`：开工前先给你看一眼；`watch`：花得比估的多一倍，说一声；`say`：钱紧时对会话说的那句）（运行器里问模型一次都走 `one_shot`，钱才记得上）；`approve::brief`、`action::{brief, look, intend, settle, find, of_step, since, under, preview, unattended, behind, halfway}`（`behind`：外面这一下是不是自己的任务做的；`halfway`：有没有动了手、还没准信的；`since`：天天重开的任务，这一回从几点起；`under`：凭这条授权、在这个任务里办过什么；`preview`：不真做，先看一眼）；`artifact::{put, get, list}`；`stop::{set, clear, active, since, catch_up}`（`since`：最近一次盖住它的停是几点；`catch_up`：开机把没补完的停和放开补完）。签名以 `ledger.md` 为准 | R、W、A、C、N、V、M、S |
| M | `route::pick(..) -> Result<Picked, NoModel>`；`route::room(app, entry)`；`route::after_fail(..) -> Failed`（下一步由 flow 算）；`route::brief(..) -> Brief`（材料包）；`route::goal`、`route::ask_json`（按格式问模型一次，不合格再问一次）；`route::fallback::{next, may_switch, retell, price_note, say, why_wait}`（换备用，和给你看的那几句；`retell` 照 `fallback_on` 把拒答、欠费改成能换的，问 `next` 以前先过它）；`calls::key_changed`（钥匙换了，因为它停着的都算清）；`way::{choose, decide}`（先用什么方式做；`decide` 多问一次你写的程序，R 用它）；`policy::ask`（调 `pick` 以前先问你写的程序，填进 `PickCtx.chosen`）；`goal::ruled_out`（“不许做”的回给你看的那句）；`way::near`、`goal::same`（这句话是不是已有的那条流程）；`planner::{plan, replan}`；`todo::open`；`record::{finish, kind, steps}`（`steps`：每一步用了谁、没选谁、花了多少；第 1 批先是空的）；`way::hint`（做过三次了，提一句存成流程；只在第 3 批说，M-38）；`way::alike`（同一种活做成过哪几次，M-172）；`agent_std::compact::note`（压缩完给人看的那句）；`attach::blocks`（附件变成请求里的内容块，对话、任务共用；存和取归 T）；`shape::system`（写新协议时拼系统提示）；`usage::{charged, basis}`（厂商报的实际花费；这笔钱是照表算的、厂商报的，还是不明）；`Media`（第 9.2 节）。签名以 `route.md` 为准 | R、W、A、V、N、T、L |
| T | 工具表；五个官方包；`tools::make::{draft, trial, keep}`；`attach::{take, derive}`；`net::text::{Source, locate, sources}`；`browser::{classify, digest, changed, page}` | B、R、S、C、V、P、N |
| C | `mcp::Pool`；`channel::tell(tx, Notice)`（写进待发表）；`notify::local(text)`（不开库的本机通知）；`connect::{pull, streams, advance, failed, forget, lookup, preview, version, receipt, undo, users, wire, account, saves_errors, known, on_answer, watch}`（`failed`：这次没拉成，记下为什么；`known`：配置里有没有这个连接，等登录的不算没有）；`channel::{send_all, receive_all, rebase, moved, name, hook, enabled, on_answer, press, said, not_right}`（`hook`：别的平台推到 `/hook/<渠道名>` 的先问它；`said`：聊天的一条回答好了，送回手机）；`node::{join, check, listed, line, cut}`（你的设备来配对、每次来先问让不让进、它报了哪几样、接上了和不在了、断干净）；外部执行器；`exec::handover::{collect, keep, prior, sheet}`（一次没做完的尝试留下什么，接手的怎么接） | B、R、W、L、P、N、S |
| A | `agent::{find, gate, now, chain, bound, on_step, left, tidy, on_answer, on_ended, board, moved, roster, record, records}`（`roster`：给规划方看的名单，有谁、有什么；`now`：换了人的，现在是谁；`record`：一个岗位近来的成绩）；`message::{post, drain, ack, sweep, shift}` | R、L、W、C、S、M |
| K | `find::{look, open, who, for_step, forget, line, replaced}`（`who`：这个会话能搜哪些，自动带记忆也问它；`forget`：收回、忘记时按出处删索引，答没确认的来源）；`agent_std::find::{terms, chunk, fuse, Embedder}`（切词、切段、合并名次、算向量，全仓库各一份）。签名以 `find.md` 为准 | B、N、T、M、P、A、V、C |
| N | `memory::{recall, learn, forget, rules, used, settle, settling, sweep, on_ended, reapply, watch, echoes, missing_list}`；`project::{of, find, brief, resume, delta}`（`find`：名字、编号、目录写哪个都行，答编号和名字） | M、R、A、P、S、L |
| W | `wait::{start, open, arrive, on_events, sweep, shift, view, watching, conns, check_on, outside}`（`check_on`：步骤自己要等的，等不等得到；`outside`：这一步等来的是不是外来的字；`shift` 同 `approve::shift`；`view` 第 1 批先是空的）；`trigger::{enabled, outside, pending, sweep, on_ended, add, accept, offer, heard, watch, clean, rebase, moved, reassign, chat_gone, full}`（`chat_gone`：临时对话关掉时它登记过的怎么办；同一处还有一个 `shut`，答这个连接的门为什么没开，签名在 P15-W09 的说明里）；`flow_file::{parse, get, off, enable, disable, publish, publish_tested, missing, names}` | R、L、C、A、N、S |
| V | `verify::{load, check, names, for_kind, needs_model, ask_body, outcome, score, last, file_ok, on_deliver, touches_outside, builtin, to_review, overruled}`（`outcome`：给人看的一句结论，第 1 批先是空的；最后两个：你盖过它结论的记下来、挑几个请你抽看）；`artifact::{diff, render}`。签名以 `verify.md` 1.1 为准 | R、W、L、M、N、A、S |
| S | `ops::{doctor, backup, clean, bundle, finish_restore}`；`trace::parts`；`gateway::here`（`task run --here` 时把自己写进 `gateway.json`）；HTTP | 命令行 |

会话里发生的事怎么进数据库：

1. 对话进程里的会话不写 `runner.db`。它的批准、花费、“结果不明”照一期，都在会话日志里。
2. Gateway 里的会话带一个名叫 `runner` 的扩展（文件归 R，里面调 L 的函数）。它只做两件事：调模型前查总停和预算；外部动作执行前记意图（记以前先看总停；工具写了数字单价的，再看剩下的钱够不够它，`runner.md` R-118）。**花费和回执不靠扩展**，由运行器一边读会话日志一边记（`runner.md` 6.3 节）。理由：扩展的事件队列在内存里，断电就丢。
3. `actions` 扩展在答“要批”以前，先写一条 `Custom{owner="actions", kind="ask"}`，带动作类别、目标、内容摘要、哪条规则、能选的办法。另给一个异步函数 `actions::describe(act, env, call) -> Option<ActionDesc>`（要经 `env.read` 读 `.git/config`），运行器记意图时用同一份说法。进外部动作账本的照 `act.md` P-94：`outward`、`final` 两级，除了 `own`（发给你自己的）；写了 `touches` 的不看级别，都记；命令行只记归成 `publish`、`pay`、`delete` 的那几行（P-116，第 2A 批接上）。推自己分支的 `git push`、`curl` 不记，回执看会话日志。理由：内核的批准事件里只有一句话，界面做按钮不够用。

## 16 测试 {#00-16}

整套办法在《04 怎么测》。写设计时只要记住这些：

| 层 | 查什么 | 放哪 |
|---|---|---|
| 纯函数 | `agent-flow` 的向量、性质、随机模拟 | `agent-flow/tests/` |
| 一个模块 | 真的 SQLite（内存或临时文件）、假时钟、假模型、假环境 | 各包 `tests/` |
| 断电 | 在每个提交点、每次落盘的前后各断一次（第 12 条），重开后查不变量 | `agent-runner/tests/crash_*.rs`，和各包自己的测试 |
| 场景 | 一条从头到尾的用户用法，全用假模型和假外部世界 | `tests/scenarios/` |
| 真模型 | 不进 PR，单独跑，要花钱的先问 | `evals/` |

规矩，都来自一期（`工作底稿/教训/教训.md`）：

1. 先写会失败的测试，在 CI 上跑“老源码 + 新测试”留下红的证据，再写实现（《06》第 5 节）。工具卡也一样。
2. 每条拦截规则配两个测试：该拦的拦住了；**不该拦的照常能做**（卡片里写在 `benign`）。
3. 不许用真实时间等待，不许用固定端口，不许连外网。平台专用的放 `os_*.rs`。新测试文件一律放 `crates/<包>/tests/<块>/`（设计里只写文件名或 `tests/<文件>` 的，全路径看卡的 `tests`），一块一个测试程序，`main.rs` 的 `mod` 行由骨架写全（`agent-cli` 的 `box` 这一个由 P15-E01 先建，骨架在它后面加；理由见《04》第 2 节）。
4. 期望值由写卡的人给，不由写实现的模型给。
5. 改了行为，把同类的写法全仓搜一遍，一次改完。
6. 现有测试只允许补构造处多出来的字段，断言一行都不许动。要动断言的，单独说明。1.5 里前一批明说是临时的行为（`takes effect at the next attempt` 这种），由换掉它的那张卡把那个测试文件写进 `edits`，在卡的 `replaces` 里点名换哪一条、由哪一条接替；一期的老断言也一样（名单在 `base.md` B-173）。没列的，一行 `assert` 都不许少、不许改。点名的测试调到的、同一个文件里不是测试的函数也许改；那个函数还被没点名的测试调到，就把那条也点名。外环检查一样：后面的批改了行为，前面批里已经到期的检查看的正是它，就把那个场景文件写进 `edits`、那一条写进 `replaces`，不然它的 PR 必红，另开一个只改测试的 PR 也必红。
7. 会写数据库、会对外动手的卡，必须有断电用例；有限制的卡，必须有 `benign`。这两条由脚本查。
8. **跑真程序的测试只能放在 `crates/agent-cli/tests/`**：别的包拿不到编好的 `openagent`。新建或改 `crates/agent-cli/src/` 的卡，`tests` 或 `edits` 里必须有一个这里的文件，把它加的每个子命令真跑一遍：参数读对、打印对、退出码对。用例的 `when` 写 `openagent …` 而测试不在这里的，指那条命令背后的函数：`cmd/*.rs` 只读参数、调一个函数、打印，不放逻辑。例外三处：`tests/consumer` 有自己的程序 `my_agent`；`tests/scenarios`、`tests/joint` 和 `tests/consumer` 里要用原装 `openagent` 的，自己找：先看 `OA_BIN`，没有就用 `target/debug/openagent`，都没有就停下，写 `build it first: cargo build -p agent-cli --features testkit`（`P15-X01` 的 `home.rs`；`tests/joint` 依赖 `tests/scenarios`，接缝里要起真程序、拨真程序的钟、断真程序的电，都用它）。CI 的 `linux` 作业一次编完：`cargo nextest run --workspace --all-targets --features agent-cli/testkit`；`agent-cli` 的 `testkit` 特性就是把四个包的同名特性打开，发布时不开。
   - 第 8 条的“没有”专指没有设置 `OA_BIN`。一旦设置，只用指定的程序，找不到就停并写出该路径。`inject.py run --pack` 要的是不开的那份：三个系统的作业都先跑 `cargo build --locked -p agent-cli`，把编好的抄到 `target/pack/`，再编开着的；测试先看 `OA_PACK`，没有就用 `target/pack/openagent`，都没有就停下，写 `build it first: cargo build -p agent-cli, then copy it to target/pack/`。
9. **要把别的领域的函数换成假的，只有一种换法。** 用例里写“换成假的”，都是指这个：

   ```rust
   // agent-runtime/src/seam.rs，连第 12 条的 cut!、第 13 条的钟在内约 260 行。宏在哪都能写；没开 testkit 特性时全是空的，发布的程序就没开
   seam!(PROPOSE: fn(&mut Tx, &By, Cmd, Option<Json>) -> Result<AskId, DbError>);
   pub fn propose(tx: &mut Tx, by: &By, cmd: Cmd, extra: Option<Json>) -> Result<AskId, DbError> {
       via!(PROPOSE, tx, by, cmd, extra);      // 测试换了，就交回假的答案；没换，照常往下走
       …
   }
   // 测试里
   PROPOSE.set(|_, _, _, _| Ok("q1".into()));
   ```

   - 名字写错、参数对不上都编译不过。异步函数的假实现交回一个 `BoxFuture`，能停在闸门上。
   - 换上的只在这一条测试里有效：测试用 `nextest` 跑，它 “runs each test in a separate process”（https://nexte.st/docs/design/why-process-per-test/ ），不会串到别的测试。没有 `NEXTEST` 这个环境变量还去换、去点断点，当场 panic，写 `fakes need cargo nextest`：`cargo test` 把一个文件的用例挤在一个进程里，会悄悄串。
   - 哪些函数要这两行，由骨架卡铺空函数时一起写好，名单在骨架卡的 `notes` 里；后面填正文的卡不许删这两行。要多加一个，写进自己那张卡的 `notes`。
   - `parts.rs` 那几张表里的函数不用这个：测试给自己的 `Parts`，写哪几行就跑哪几行（`runner.md` R-207）。
   - 理由：没有它，一张卡要测“库忙的时候怎么办”，只能等对方那张卡先做完；给每个函数单开一个接口又太重。
   - 起真程序的测试换不了，那里用的都是真的。
   - **真的接过没有，看记录，不看名单。** 别的模块会调的函数，正文第一行要么是上面的 `via!(…)`，要么是 `mark!("budget::close")`（不能换假的，只记一笔）；同步的再加一行 `#[cfg_attr(feature = "testkit", track_caller)]`。设了 `OA_SEAM_LOG=<目录>`，每条测试往自己的文件（`<NEXTEST_BINARY_ID>__<NEXTEST_TEST_NAME>.log`，里面的 `::`、`/` 换成 `.`：Windows 的文件名不许有）里记，同样的只记一次：

     ```
     fn budget::close real crates/agent-runner/src/db/end.rs:88
     fn wait::arrive fake
     want db.commit.after@run/reported:1
     cut db.commit.after@run/reported:1
     stub P15-R12
     ```

     `want` 是测试点名要断在哪（`cut::at`、`OA_CUT`），真断在那儿再记一行 `cut`；`OA_CUT=#3` 那种挨个走的不记 `want`，走到头本来就碰不到。`stub` 是碰到了骨架放的空函数：正文写 `stub!("P15-R12")`，答 `not built yet: P15-R12`；要回空值的写 `stub!("P15-R12", 值)`，回那个值；都先记一笔。填正文的那张卡把它换掉，合了还留着的，`outer.py scan` 就红。外环靠这一行分清“还没轮到”和“坏了”（《06》4.1）。异步函数拿不到是谁调的，写 `?`。起出来的真程序也往同一个目录里记；`inject.py` 起的除外，它去掉这个变量：打没打中由它自己判，故意写错的断点不该算在这里。没开 `testkit` 时全是空的。骨架卡铺空函数时把头上这一两行一起写好。
   - **`agent-flow`、`agent-client` 换一种记法。** 前一个不许有 `std`、不许写文件、只许依赖 `serde` `serde_json`；后一个不依赖运行时。上面那几个宏它们用不了，所以各放一份 `probe.rs`（`P1-X47` 写好的那一份，一字不差地抄过去，只用 `core`）：

     ```rust
     // 没开 testkit 特性时两个宏是空的。crate::PROBED 是这个包里别人会调的函数名，一次写全
     hit!("next");                          // 填好的函数，正文第一行：数一下
     stub!("P15-F03") / stub!("P15-F03", 空值)   // 空函数：另记住是哪张卡，答 not built yet: P15-F03，或者回那个空值
     pub fn hits(name: &str) -> u32; pub fn last_stub() -> Option<(char, u32)>;
     ```

     它只数数，不写记录。记录由调它的那一层写：`agent-runner`、`agent-cli` 里写成 `seen!(flow::next(&graph, &state))`，宏在前后各读一次数。多了一次，记 `fn flow::next real <自己的文件:行>`；碰到空函数，再记一行 `stub P15-F03`；一次都没多，记 `fake`：没真走到，写记录的人说了不算。`seen!` 一次只放一个进去数，两个线程不会互相算错；没开 `testkit` 时它就是那次调用本身。
   - 一个模块调另一个模块，写成 `模块::函数(`，不把函数名单独 `use` 进来。这样 `tools/outer.py scan` 从源码就能算出谁调了谁，名单不用手写，也不会过期（《06》4.1）。
   - 理由：只看“这个函数有没有被真的跑过”会假绿：主人自己的用例就在调它；三家都用同一个函数，一家测过，另两家也跟着算过。要知道是**谁**调的。
10. 断电不只在程序里模拟：第 1 批末另有四条用独立进程真做的（动手途中被杀、冻住再放开、两个进程同时抢、盘真的写满），见《04》第 7.3 节。
11. **整份换掉一个文件，只有一个函数：`agent_runtime::os::replace_file(path, bytes, mode)`。** 各份设计里写“先写临时文件再改名”的都是调它，不许另写一份。它写 `.<文件名>.tmp-<进程号>-<序号>` → 落盘 → 改名 → 目录落盘。老文件的权限留着，新建的用 `mode`（Windows 不管）；`path` 是符号链接的，换它指的那份，链接不动（有人把配置放在自己的 dotfiles 仓库里）；Windows 上正被别的程序开着，照一期的次数重试。它是同步的，异步代码里放进 `spawn_blocking`。理由：约二十处要这么写，各写一份总有一处漏掉落盘。断电剩下的临时文件由 `openagent clean` 收（`gateway.md` S-92）。
12. **断电点只有一种画法：`cut!("名字")`**，和 `seam!` 在同一个文件，没开 `testkit` 特性时是空的。画在四种落盘的前后：`db.commit`（库的提交）、`log.append`（会话日志）、`blob.write`（内容文件）、`file.rename`（改名：`replace_file` 和 `rename_replace` 里），各带 `.before`、`.after`。运行器的 `Faults` 照旧（它还能卡住不放），默认那份转到这里，所以它自己的点（`exec.sent` 这些）也算。

    | 怎么断 | 给谁用 | 怎么写 |
    |---|---|---|
    | 进程里 | 各包自己的测试 | `cut::at("file.rename.before", 1)`：第 1 次走到，就交回写着 `power cut` 的错误；测试把手里的东西全丢掉、重新打开，就当断过电。`cut::seen()` 给出走过哪些点，好挨个断一遍。`cut::fail("file.rename.before", 1, 错误)` 交回你给的错误，比如盘满 |
    | 真的死掉 | 起真程序的测试 | 环境变量 `OA_CUT=<点>:<第几次>`，或 `OA_CUT=#<走过的第几个点>`，到了就 `abort()`。库的提交还能挑记了哪种事件的那次：`db.commit.after@run/started:1`。`OA_CUT_LOG=<文件>` 把走过的点一行一个记下来 |

    - 断在这四处以外的（删了一半、外面的命令跑到一半），测试把目录摆成那时的样子再重开，不另加点。
    - 理由：不用猜哪里会坏，挨个断一遍就知道。SQLite 自己就这么测：“Crash tests run in a loop. On each iteration of the loop, the point at which a snapshot is made is advanced until the SQLite operations being tested run to completion without ever hitting a snapshot.”（https://www.sqlite.org/testing.html ）
    - 它查不出“写了、没落盘”：进程死了，系统的缓存还在。这一种靠两样：落盘只有上面四处在做；发布门前在租的机器上不落盘硬重启（《04》第 7.3 节，`P15-D16`）。
13. **真程序的钟也能拨：环境变量 `OA_CLOCK=<文件>`**，只在开了 `testkit` 特性时认。文件里一个数：现在的毫秒数。给了它，`Clock::now` 就读这个文件；凡是“等到几点”的等待（调度循环、触发、到期、看门狗、每分钟和每天的活）都经 `agent_runtime::seam::wait_until(&clock, ms)`：平时就是照常睡，给了 `OA_CLOCK` 就每 20 毫秒看一眼文件，到了就醒。网络超时、停机的 45 秒这类“等多久”照旧用真时间。每次睡下以前，它把这个进程里最早要醒的时刻写进 `<OA_CLOCK>.next`。两种拨法，由 `tests/scenarios/src/home.rs` 给：`walk(毫秒)` 一步走到 `.next` 写的那一刻，最多 60 秒，等程序看过再走下一步；`jump(毫秒)` 一下跳过去，程序会当成合过盖（`runner.md` R-93）。跨天的场景至少有一段用 `walk`：天天开着的机器和合过盖的机器走的是两条路。网页测试也用它（`gateway.md` S-43）。检索另有两个，也只在 `testkit` 里认：`OA_FIND_ONLY`（只按字、只按意思、去掉段落头，题集对照用；`cos` 是算线用的，只按意思、不过线）、`OA_SEARCH_MODEL`（模型放在哪个目录）。配置有一个，也只在 `testkit` 里认：`OA_DROP_KEY=<键>`，这个进程当它不认识这个键，拿来扮“比新版少一个键的旧版”（`gateway.md` S-174）。
    - **文件的时间也换算**：拿文件的修改、创建时间和任务时刻比的地方，都经 `agent_runtime::seam::file_ms(真的毫秒) -> u64`。平时原样交回；给了 `OA_CLOCK`，就看 `<OA_CLOCK>.log`：`walk`、`jump` 每写一次钟，先往里追加一行 `<真的毫秒> <拨到的毫秒>`，取真时刻不晚于这个文件的最后一行，交回拨到的那个数；比第一行还早的，早多少还早多少，旧文件还是旧的。钟是拨的，盘上的时间是真的，不换算，任务自己写的文件会被当成你改的，凡是“看文件”的场景都只能真等。
    - 理由：场景、网页测试起的都是真程序，进程里的 `FakeClock` 够不着；不给一个口子，每条“等一小时”的场景要么真等，要么写不出来。一步走固定的 5 秒不行：走一天要一万七千步，光等就近 6 分钟。

14. **测试里要碰系统的几样，用现成的，不在测试文件里写按系统分的代码。** 栏杆第 6 条连 `tests/` 也查：不叫 `os_*.rs` 的文件里出现 `cfg(unix)`、`std::os::` 就红。看权限、造链接、开伪终端、强杀都从测试件里拿，第二张骨架写全：

    ```rust
    // agent-runtime/src/testkit/os_files.rs，用的时候叫 testkit::files::…
    pub fn mode_of(path: &Path) -> Option<u32>;               // 0o600 这种；Windows 上 None
    pub fn set_mode(path: &Path, mode: u32) -> bool;          // Windows 上什么都不做，答假
    pub fn link_to(target: &Path, link: &Path) -> bool;       // 造符号链接；造不了（Windows 没开开发者模式）答假
    pub fn same_file(a: &Path, b: &Path) -> Option<bool>;     // 是不是同一份（硬链接）；Windows 上 None
    // agent-std/src/testkit/os_tty.rs，用的时候叫 testkit::tty::…
    impl Tty { pub fn run(cmd: Command) -> Option<Tty>;       // 在伪终端里起它；Windows 上 None
               pub fn send(&mut self, text: &str);
               pub fn wait_for(&mut self, text: &str, limit: Duration) -> Result<String, String>;   // 等屏幕上出现这几个字；Err 是到时限时屏幕上有什么
               pub fn finish(self) -> (i32, String); }        // 退出码、全部输出
    pub fn kill_hard(pid: u32); pub fn alive(pid: u32) -> bool;
    ```

    - 做不到的系统上它们答 `None` 或假：断言写成“有就比”，那条用例别的部分照样查。
    - 从头跑到尾的用例要数“问了模型几次”，只数干活那个模型的，不数 `[roles]` 里小模型的：以后加一道自动检查，就会多问它一次，跟这条要证的事无关。
    - 整份只在某个系统上有意义的测试文件，才叫 `os_*.rs`。
    - 理由：批 1 逐张预演查出来的。三十来张卡的测试会在这一条上红，卡里又不许另建文件，写手只能停下来问。

15. **放在 `PATH` 里、包里的假程序，写成哪种看谁叫它。** 正文是一份 Python 脚本，外面套一个同名的壳，参数原样转过去。Linux、macOS 上壳是 0755 的 `sh`。Windows 上：

    | 谁叫它 | 壳 | 为什么 |
    |---|---|---|
    | `bash` 里敲名字（`command -v` 也算） | 没有扩展名，头一行是 `#!/bin/sh` | 那边是 Git Bash，不会替你补 `.cmd`：只放 `.cmd`，它绕过去叫到机器上真的那个，或者说没有这个命令 |
    | 我们的程序直接起（`os::find_program`），Python 脚本起（先过 `shutil.which`） | `.cmd` | 照 `PATHEXT` 找到全路径再起，没有扩展名的起不来。Python 光写名字去起，Windows 只替它补 `.exe`，找不到 `.cmd`（https://docs.python.org/3/library/subprocess.html ） |
    | 两头都叫得到，或者拿不准 | 两份都放 | 各认各的，不会串 |
    | Node 起 | 真的 `.exe`，测试当场用 `rustc` 编一个十来行的，写法照 `P15-T32` | 从 18.20.2、20.12.2 起，不带 shell 起 `.bat`、`.cmd` 一律报 `EINVAL`（https://nodejs.org/en/blog/vulnerability/april-2024-security-releases-2 ） |

## 17 任务卡 {#00-17}

照 `docs/tasks/SCHEMA.md`，加这些字段：

| 字段 | 写什么 |
|---|---|
| `stage` | 批次：`0` `1` `2A` `2B` `3` `4` `5` |
| `kind` | 不写 = 普通卡；`tests` = 只补测试；`outer` = 写外环检查的正文；`gate` = 门卡；`docs` = 只改文档；`fix` = 阶段验收、主干红了多出来的修复卡，只等自己 `after` 里写的，不等骨架（它常常正挡着那张骨架） |
| `edits` | 要改哪些**已有**文件（`owns` 只写新建的）。`fixtures` 写这张卡交哪些样本，写到目录：新样本放仓库根的 `tests/data/<领域>/`，不放 `crates/*/tests/data/`（那里归 `CODEOWNERS`，放一个就要 owner 点一次头，夜里会停）；合进 `main` 以后谁都不许改，要改的 PR 带 `golden-ok` 标签，那个标签要 owner 点头。两张卡改同一个文件，不为它写 `after`，但不同时做：`plan.py next` 不列和在做的卡改到同一个文件的，等那张释放了再领（《06》第 4 节）。`agent-runner/src/parts.rs`、`tests/data/keys/*.toml` 也不例外，每张卡只加自己那一行，`parts.rs` 里的位置照 `runner.md` R-205 的次序。只有一种要写 `after`：文件是别的卡新建的，骨架又没先放 |
| `how` | 施工单：`say` 做完多了什么，`use` 直接用哪些现成的，`change` 改哪些文件的哪个函数，`write` 新写哪些，`steps` 一步步怎么做、每步让哪几条用例变绿，`red` 第一条为什么先红，`job` 哪几条是作业级的。规划时已经写好，脚本核：每条用例正好归一步，点名的文件在这张卡里，点名的老函数搜得到，用到的卡排在前面。`use` 里写着 `"wait": false` 的，是还没合也能动手的：测试里它是假的，或者只照它的写法；真接上由外环查。和规则说法不一样时，以规则为准 |
| `after` | 要等它合并才能开工的卡。许等的只有四种：自己有一条用例会跑到对方的正文；要改的文件是对方新建的、骨架没放；要跑它那条命令；发布的门。只是都改同一个文件，不等；只要对方的类型，不等，骨架里有；能用 `seam!` 换假的，也不等，由外环检查证明以后接得上。下面的包不许等只有上面的包代码的卡：它用不到。前置没合的不领、不先写，`plan.py next` 不列它（《06》第 4 节） |
| `because` | 等一张卡是为了什么：`{"P15-B32": "run_tool_protocol 要它的 short_of"}`。施工单的 `use` 点了名的不用写；同一版里两处都没有，`plan.py check` 报错。全部卡 12-24 逐条判过一遍，说不出用例的都去掉了 |
| `locks` | 不能并行的共用东西（库表结构、固定开头、`Cargo.toml`） |
| `os` | 红的证据和 PR 上要在哪几个系统跑；不写 = Linux（Rust 测试在 PR 上另跑一遍 Windows，《04》第 2 节） |
| `benign` | 不许误伤的用例。用例的 `kind` 写着 `benign` 的自动算在里面，另许多写几条 |
| `evidence` | 合并前要附的证据：用真的程序走一遍什么。批 1 首条路径实跑前，只把因命令未实现而跑不了的条目逐卡逐系统记为欠证，不挡原卡合并。按《06》7 和 10，`P15-X26` 正文可先合。四题各自提供者齐、适用平台实跑全过后，写手在同一实际合入树补跑，按卡贴回 X26 PR。owner 核同树同代原始记录齐才请 Claude 验一次 `1-half`，批门另核。要真机、真账号、要花钱，而手上没有、没点头的，写 `not tested` 或 `not run`，记进支持范围表，不挡这张卡合并；明写着要它的门，照旧当没过。理由：缺的是一台机器，不是一段代码。有 `runs` 的由 `gate.py` 核，不靠贴表 |
| `runs` | 只有试验卡写：要手动跑哪几次，一串 `<脚本>@<系统>[+<开关>]`，例如 `line@windows-2025`、`box@ubuntu-24.04+locked`。PR 正文里每个配一行 `trial: <脚本>@<系统>[+<开关>] <运行链接>`，`gate.py` 核：结论是成功，跑的是这个 PR 的提交，那以后脚本没再变，产物里该有的用例一条一行 `RESULT <用例名> ok`。理由：贴上来的表，看不出少跑了哪台、是不是改代码以前的那一遍 |
| `freezes` | 只有编候选包的那张写 `true`：同一批里除了门卡和 `optional` 的，都要排在它前面，`plan.py check` 查。理由：包编好以后才合的，包里没有，发布说明却会写上 |
| `covers` | 对应范围表的哪几条 |
| 用例里的 `rule` | 这条用例证明设计里的哪几条规则，例如 `["E-12"]`。每条规则至少要有一个用例，脚本查；真没法测的写进 `_不测`（仓库里是 `_p15-scope.json` 的 `untested`），带理由，不超过一成 |
| 用例里的 `kind` | `ok` 正常、`err` 出错、`crash` 断电、`benign` 不许误伤 |
| 用例里的 `run` | 只在有 `runs` 的卡上写：这条看哪次手动运行。写脚本名（`line`），它的每一次都要有；写全（`box@ubuntu-24.04+locked`），只看那一次。不写的不看手动运行 |
| 用例里的 `expect: "pass"` | 这条在写实现之前就该是绿的（例如“老行为不变”），不算进“必须先红”；写完以后由复核出补丁弄坏一次，机器跑，看它红（《06》5.1） |
| 用例里的 `os` | 只在这几个系统上编、上跑，例如 `["macos"]`；卡的 `os` 要盖得住。不写就是卡上每个系统都要绿。外环检查登记里的 `on` 也是这个规矩（《06》4.1） |
| 用例里的 `where` | 没有测试文件的卡必须写（写了 `run` 的除外）：到哪里找这条的结果。五种写法：`test:<文件>`，测试结果里这个文件的同名那条是绿的，没跳过；`self:<命令>`，`quick`、`tools` 作业每次都跑的一条命令（`tools/plan.py check`、`model/flow_model.py --selftest`），输出里有一行 `ok <用例名>`；`run:<工作流>/<作业>/<步骤>`，这条说的就是“这一步要过”，这个提交上那一步的结论是 `success`，跳过不算；`gate:<第几步>`，那一步的结果文件里这条是 `pass`；`batch:<批>`，真模型的题，批末在候选提交上才跑，到那一批的门的目录里找，没跑写 `not run`，PR 上单列一行、不挡。没有一张卡可以只看“作业是绿的” |

- 编号 `P15-<字母><两位数>`，字母见第 4 节。阶段顺序 0、1、15、2、3。第 0 批沿用老编号 `P1-X…`，因为认识新编号的工具就是这一批做出来的。
- 一张卡一件说得清的事：1–3 个源文件，实现一般不超过 300 行，5–30 个用例（超过 20 个多半能拆，同一个文件里的事除外）。
- 一个新文件只归一张卡建；后面的卡要改它，写进 `edits`。
- 扩展演练卡（P15-B29、X27–X30）的 `owns`、`edits` 里不许有 `crates/` 下的源码文件，脚本查。
- 不用 `trunk: true` 跳过先红后绿；难的卡写 `tier: strong`，规矩一样。每张卡在 `docs/tasks/_p15-challenges.json` 里另有挑战，防止只对着样例写；`strong` 的至少另出一道（《06》5.1）。
- 批次：`0` 工具和 CI；`1` 地基；`2A` 能力；`2B` 图、选择、团队、验收；`3` 自动化；`4` 记忆、服务、界面、渠道；`5` 收尾和总验收。每批先由一张骨架卡把接口、文件、测试资产建好，后面的并行。

## 18 每份设计怎么写 {#00-18}

每份设计固定这几节，顺序不变：

1. `## 0 一句话`：这块做完你能用到什么。
2. `## 条目对照`：表，三列 `条目 | 在哪一节 | 卡`，节号写数字，不许漏。
3. `## 1 …` 起，一件事一节（节号从 1 开始，子节写 `### 1.1`）。每节依次写：
   - **做完是什么样**：一两句。
   - **怎么做**：数据、函数签名、规则。规则编号 `<字母>-<数字>`，每条都能测。
   - **为什么**：理由；没选什么，为什么。
   - **现有代码**：能用什么、要改什么，写 `文件:行号`。
   - **套用还是自己写**：用哪个库或程序；自己写的大约多少行，注明是估计。
   - **怎么测**：正常、出错、断电、不许误伤，各举用例名和期望。
4. `## 限制`：一张表，六列 `限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例`。本领域所有会拦人的地方都在这里，没有就写“没有”。
5. `## 要别人提供`、`## 要改约定`、`## 拿不准`：三节，没有就写“没有”。

卡不写在设计里，都在 `docs/tasks/_p15-*.json`（P1-X44 合入时去掉下划线）和 `batch0-cards.json`，字段见第 17 节。其中两个字段这样定：

- `tier`：`strong`（状态机、事务、进程、接线）、`normal`（规则写清楚了的模块）、`light`（照样子抄的、改文字的）。
- `size`：S 不超过 200 行、M 400 行、L 600 行，含测试以外的改动。

每批的骨架卡先放哪些类型和空函数，写在各份的“要别人提供”里。

写法：中文，短句，少造词。不抄约定里已有的内容，写“见约定第几节”。
