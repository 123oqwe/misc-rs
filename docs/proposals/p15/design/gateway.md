# 服务和界面（gateway，字母 S）

## 0 一句话 {#gateway-0}

装上几分钟就能用；关掉终端，活还在干；打开网页就能看、批、改、停；坏了它先说，修得好，退得回，换台电脑也接得上。主线：**一个 Gateway、一个本地接口**，命令行、网页、别的程序、另一台电脑都用它。

- S-147 **Gateway 是你自己这一群 agent 的大门和总控**：一个账号、一个数据目录、一个进程；任务、会话、待办、额度、推送都在它这里，谁要和 agent 说话都从它进，过同样的规矩。管六件：认人和权限（2.3、2.6）；定地址，这句话去哪（S-148）；收命令；送进展和回话；起停、体检、升级；唯一往外开的口。不管：选模型、拆活、验收、跑命令、判断内容、证书和内网穿透。家里人、客人是这个账号里的人，不是另一个账号。**它不是为了嵌进别的平台**：聊天平台只是一种入口，用来证明离开电脑也能派活、点头、收结果。理由：照代码在哪来排入口，聊天平台最显眼，读的人会当成机器人平台；照“凭什么认、能做什么”来排，新东西该放哪、该给多少权，看一眼就知道。入口就这七种：

| 从哪进 | 凭什么认 | 没另外写时能做什么 | 代码和写法 |
|---|---|---|---|
| 终端 `openagent` | `gateway.token`，只有你的账号读得到 | 你本人，全部 | `agent-cli/src/chat_gateway.rs`，本地接口（第 16 节） |
| 网页 | `openagent ui` 发给这个浏览器的令牌（S-24、S-124） | 你本人，全部 | `agent-gateway/ui/`，本地接口 |
| 你写的程序：看板、手机应用、脚本 | `openagent app add` 发的令牌（S-149） | 派活，只看自己派的 | 什么语言都行，本地接口（2.6、第 14 节） |
| 聊天里的人 | 配对（`connect.md` C-72） | 第一个配对的是你本人：看、派活、点头；后来的人只看和派自己的 | `agent-gateway/src/channel/`，我们主动连出去，不用公网地址。Telegram 必做，过门只用它一家真的跑通；飞书、企业微信、Slack、Discord 同一种写法，可选，不挡门；别的平台由你写个小程序接（`connect.md` 第 16、17 节） |
| 外面的网站 | 每条规则自己的验签，没有令牌 | 只能触发你写好的规则 | `agent-gateway/src/hook.rs`，`/hook/<名字>` |
| 你的另一台电脑 | 能 ssh 进来 | 你本人，全部；当远程执行端时不能替你批（S-113） | `agent-cli/src/cmd/rpc.rs`（第 13 节） |
| 你的设备：家里那台 Mac | 配对码换来的令牌，只存在那台上（S-188） | 接活、交结果；一条命令也发不了 | `agent-gateway/src/node.rs`（13.1 节） |

进来以后的六步，发命令的入口都一样：① 认人：令牌或配对，得出是谁、能做什么；② 收过的不再收：命令按编号，聊天按平台的消息号；③ 都变成约定第 7 节的同一套命令，没写去哪的照 S-148 定；④ 同一个分派、同一批会话、同一本账、同一套批准；⑤ 落盘了才说收到；⑥ 回话送回说话的地方：连着的（终端、网页、程序）直接推，连不住的（聊天软件）进待发表。

**入口只管翻译，不管事。**理由：规矩只写一遍，新加一个入口就不会漏掉哪一条；你在哪边说都是同一个 agent、同一件事。OpenClaw 也是一台机器一个 Gateway，所有聊天平台和客户端都连它（https://docs.openclaw.ai/concepts/architecture ）。它不是模型网关：换模型的网关写 `base_url`（`route.md`）。

## 条目对照

| 条目 | 在哪一节 | 卡 |
|---|---|---|
| ENV-11 | 13、13.1 | S28 |
| API-02 | 0、1、2、16 | S01、S02、S03、S10、S11、S37、S38、S40、S45 |
| API-04 | 2.6、14 | S13、S30、S38、S40 |
| UI-01 | 3、4.1、4.2 | S12、S14、S20 |
| UI-02 | 4.3、4.8 | S15、S37、S42、S46、S47 |
| UI-03 | 4.4 | S16 |
| UI-04 | 4.5 | S17、S18 |
| UI-05 | 4.6 | S14 |
| UI-06 | 4.7 | S09、S19 |
| UI-07 | 3.2 | S13、S20 |
| OPS-01 | 8 | S22 |
| OPS-02 | 1、5 | S03、S04、S06、S09、S33、S35、S44 |
| OPS-03 | 7 | S21、S36 |
| OPS-04 | 6 | S07、S08、S34 |
| OPS-06 | 9 | S05、S23、S27、S39、S43 |
| OPS-07 | 10 | S26 |
| OPS-08 | 11 | S24、S25、S27、S41 |
| OPS-09 | 12 | S29 |
| OPS-10 | 15 | S31、S32 |

## 1 Gateway {#gateway-1}

### 1.1 起来、连上、退出 {#gateway-1-1}

**做完是什么样**：要用后台功能时它自己起来，没活自己走；起不来会说为什么。

**怎么做**

```rust
// agent-gateway/src/mode.rs
pub enum Mode { Starting { doing: String }, Ready(Arc<dyn Control>), Rescue(Why), Closing }  // struct Why(String)
pub async fn run(o: GatewayOpts, open: OpenRunner, stop: StopSignal) -> ExitWhy;
pub struct GatewayOpts { pub dir: PathBuf, pub port: Option<u16> /* [gateway] port，cmd/gateway.rs 读 */, pub auto: bool, pub rescue: bool, pub service: bool,
                       pub listen: Option<String>, pub public_url: Option<String>, pub core: CoreCell /* Extra::core() 给的，抄进 Site */,
                       pub clock: Arc<dyn Clock>, pub vault: Arc<dyn Secrets> /* 日志只用它的 mask，S-7 */, pub say: Say }  // type Say = Arc<dyn Fn(&str) + Send + Sync>，打印一行
pub type OpenRunner = Arc<dyn Fn(DirLock, Arc<dyn Fn(&'static str) + Send + Sync> /* doing */) -> BoxFuture<'static, Result<Opened, Why>> + Send + Sync>;
pub struct Opened { pub control: Arc<dyn Control>, pub run: Box<dyn FnOnce(StopSignal) -> BoxFuture<'static, ExitWhy> + Send> }  // run 就是 Runner::run
// agent-gateway/src/connect.rs
pub async fn connect(dir: &Path, start: bool) -> Result<Remote, ApiError>;  // 就是 R-98 里的 gateway::connect
pub async fn connect_with(dir: &Path, start: bool, w: &Ways) -> Result<Remote, ApiError>;
pub async fn replace(dir: &Path, w: &Ways) -> Result<Remote, ApiError>;     // `gateway --replace`，S-6
pub struct Ways { pub spawn: Arc<dyn Fn(&Path) -> io::Result<Option<Child>> + Send + Sync> /* 空 = 没有进程可看 */, pub installed: Arc<dyn Fn() -> bool + Send + Sync>,
                  pub restart: Arc<dyn Fn() -> Result<(), String> + Send + Sync>, pub var: Arc<dyn Fn(&str) -> Option<String> + Send + Sync> /* S-10 */, pub say: Say, pub wait: Duration /* 10 秒 */ }
// agent-gateway/src/os_spawn.rs
pub fn spawn(exe: &Path, args: &[OsString], log: &Path) -> io::Result<Child>;
pub fn ignore_hangup() -> io::Result<()>;  // `gateway --auto` 一进来就调：SIGHUP 收下、不理
// agent-gateway/src/mode.rs
pub fn here(dir: &Path, run: Option<&RunId>) -> Result<(), String>;  // S-132，`task run --here` 调（R-5）
// agent-cli/src/os_limits.rs
pub fn raise(first: Option<u64>);  // S-131；Windows 上什么都不做
```

- S-1 起来的顺序：抢锁 → 有 `restoring.json` 先做完恢复（S-101）→ 记 `boots.json`（S-73）→ 占端口 → 写 `gateway.json` → 开始答请求（`Starting`）→ 打开运行器 → `Ready` 或 `Rescue`。先开门再开库：迁移要几十秒时，网页能显示在做什么。
- S-2 `gateway.json`（0600，先写临时文件再改名）：`{"v":1,"pid":4312,"port":47113,"version":"0.4.0","protocol":1,"min_protocol":1,"auto":true,"started_ms":…}`。退出时 `pid` 改成 0，端口留着。`task run --here` 占着时多一个 `here`（S-132）。
- S-3 （由服务拉起来的，写死的端口被占照 S-171，不照这里退出）端口：`[gateway] port` → 上次用过的 → 系统给一个。尽量不变，因为网页的书签和登录跟着端口走；上次的被占就换，打印新地址，并把 `logins.json` 里的网页令牌**全部作废**（S-124）：占着那个端口的程序和控制台是同一个来源，你点书签时它读得到存在浏览器里的令牌。写死的被占：退出码 1，`port 47113 is in use by another program; change [gateway] port in config.toml, or remove it to pick one automatically`。
- S-4 `connect`：读 `gateway.json`，`pid` 不是 0 就问 `GET /health?nonce=<16 字节十六进制>`，2 秒超时。回答里的 `proof` 等于 `sha256(令牌 + nonce)`（两段文字直接接起来，写成小写十六进制）才把令牌发过去；不对或没回，当作没有 Gateway：端口可能已被别的账号的程序占去。
- S-5 没有就拉起 `<自己> gateway --auto`：标准输入关掉，输出接 `logs/gateway.log`，之后照 R-98；已经答 `starting` 的不算没起来，打印它在做什么，接着等。Unix 用 `process_group(0)`，并且不理 `SIGHUP`：Ctrl-C、关终端都带不走它。Windows 用 `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`：它有一个看不见的控制台，它起的 bash、git 都继承这个；用 `DETACHED_PROCESS` 就没有控制台，每跑一条命令系统会新开一个，屏幕上闪一个黑窗。怎么验：让拉起的进程起一条 PowerShell，读得到控制台代码页、自己的 `MainWindowHandle` 是 0。正在关门的等它退完再拉起。
- S-6 版本不同照 R-99。“换新的” = 发 `ops shutdown`，等停机（最多 45 秒），再拉起；装了开机服务的改用 `service restart`。`openagent gateway --replace` 是你下令换，有活也换：做完手上这一步，新进程接着做。45 秒还没退就回 `unavailable`：`the old gateway (pid 4312) did not stop in 45 seconds; end it yourself, then try again`。`connect` 里面是 `connect_with(dir, start, &Ways::usual())`：怎么拉起、怎么重启开机服务、等多久都在 `Ways` 里，测试传假的；重启开机服务就是调 `ops::os_service::restart`（P15-S06 写；在那以前是答“没装”的空函数），从哪条命令连过来都一样。
- S-131 **能同时打开的文件数**：`gateway` 和对话一进来就把软上限提到硬上限和 65536 里小的那个；系统不肯（macOS 另有一个每进程的上限）就减半再试，试到设得上，都不行就照旧，不报错；本来更高的不动。理由：一个进程管全部会话，macOS 默认只有 256、Linux 用户服务 1024，几个会话加 MCP、代理就会报 `Too many open files`。原来的数和现在的数交给 `env::keep_files`：起 shell 命令时在里面恢复成原来的，有的老程序见到大数会变慢或出错；MCP 这类不经 shell 起的跟着用大的。对话拉起 Gateway 时，用隐藏参数 `--files <原来的数>` 带过去。体检的 `process` 打印 `files: 65536 (was 256)`。
- S-132 **`task run --here` 占着时说清是它**：它调 `gateway::here`，把 `gateway.json` 的 `pid` 换成自己的、加上 `"here":"r12"`，端口留着（还没有这个文件就写 0）；做完去掉 `here`，`pid` 写 0；都是先写临时文件再改名。`connect` 见到 `here` 不问 `/health`（没人在听），照样拉起；拉起的那个因为抢不到锁安静退出（R-4），`here` 又还在，就马上回 `unavailable`，用 R-4 点名的那句，不等满 10 秒，也不说 `could not start the gateway`。强杀留下的 `here` 不碍事：锁空着，新起的会把整份重写。
- S-133 **一直停在 `starting` 要说停在哪**：同一个 `doing` 满 5 分钟，Gateway 发一条本机通知（R-1）；等着它的 `connect`、`service install`、安装脚本各打一次同样的一句 `openagent is still starting after 5 minutes: upgrading data. See <日志路径>`，然后接着等，不当失败。`doing` 换了就重新计时。理由：慢和卡死从外面看一样，得有一句话让你知道去哪看。
- S-145（批 3）**`openagent gateway --once`：把现在该办的办完就退**（`runner.md` R-170），给系统自带的定时用。退以前打一行 `Done for now. Next wake: 2026-12-24T08:00:00-05:00`，没有下一次的是 `Done for now. Nothing is scheduled.`；`holding` 里有 `rule` `callback` `channel` 的再打一行 `Not covered while this is off: rule, callback.`。已经有一个 Gateway 开着：打 `another openagent gateway is already running; nothing to do`，**退出码 0**（别的前台启动照旧是 7）：每 5 分钟叫一次，撞上常开的、撞上前一次还没办完的都很平常，退 7 的话 cron 每次都给你发一封报错邮件。写了 `--auto` 或 `--replace` 又写它的报参数错。`docs/protocol/server.md` 里放两段照抄能用的：crontab 一行 `*/5 * * * * $HOME/.local/bin/openagent gateway --once`，和一份 systemd timer。
- S-7 前台 `openagent gateway` 打印地址，第 2A 批起再加一次性链接（S-24）。第一次停止信号照 R-90 收尾，第二次立即停。日志一行一条 JSON，满 10 MB 换一个，留 3 个；不写提示词和对话。每段字先过 `GatewayOpts.vault` 的 `mask`，再写成 JSON：反过来，值里的引号、反斜杠转义以后就认不出了。`cmd/gateway.rs` 交进来的是 `ops::env::by_session(core, HostParts.secrets)`，和运行器用的同一张“给出去过的值”的表（S-9），所以任务带来的、终端补进来的钥匙也遮得掉。收的是 `Arc<dyn Secrets>`：这里只用 `mask` 一样，测试给一个会遮的假件就够。

**为什么**：不靠进程号判断死活：会被重用。**现有代码**：停止信号 `crates/agent-cli/src/os_signals.rs:54-93` 直接用；分派 `crates/agent-cli/src/main.rs:34-39`。**套用还是自己写**：自己写约 430 行（估计，下同），不加库；改文件数上限用 `nix` 的 `resource`，不用写 `unsafe`。

**怎么测**（`gateway_boot.rs`、`gateway_connect.rs`、`os_gateway_spawn.rs`、`os_limits.rs`）：正常 `two_terminals_start_one_server`、`soft_limit_goes_up`；出错 `fake_server_on_old_port_never_gets_token`、`broken_binary_reports_log_path`、`here_is_named_when_it_holds_the_lock`、`stuck_boot_says_where`；断电 `stale_gateway_json_after_kill`、`leftover_here_is_overwritten`；不许误伤 `ctrl_c_in_chat_keeps_server`、`closing_terminal_keeps_tasks`、`commands_keep_the_old_limit`。

### 1.2 第二个终端多出来的密钥 {#gateway-1-2}

**做完是什么样**：Gateway 继承的是**第一个**终端的环境变量，看不到第二个终端里的。做完以后：哪个终端发起的活，就用哪个终端的密钥；它缺的，谁有谁补；重启后还要用的，一句话存下来。

**怎么做**

```rust
// agent-runner/src/ops/env.rs。补缺表是本进程一份，只在内存，按（名字，指纹）存。指纹一律用 task/create.rs 的 print_of(值) -> Option<String>：满 16 个字的才有
pub enum Got { Value { text: String, print: Option<String> }, Missing { print: Option<String> /* 有值、都对不上：该用的那把的指纹；哪里都没有值：空 */ } }
pub fn collect(names: &[String], var: &dyn Fn(&str) -> Option<String>) -> BTreeMap<String, String>;                   // S-8
pub fn find(rd: &Reader, run: Option<&RunId>, name: &str, was: Option<&str> /* 该用的那把的指纹 */) -> Result<Got, DbError>;  // S-9、S-123
pub fn was(rd: &Reader, run: &RunId, name: &str) -> Result<Option<String>, DbError>;                                  // S-123：新开的一步该用哪把
pub fn give(env: BTreeMap<String, String>);  pub fn refused(name: &str, print: Option<&str>);  pub fn need(names: &[String]) -> Vec<Need>;   // S-10；Need { name, print }
pub fn words(name: &str, got: &Got) -> String;                                                                        // 待办那句，S-12、S-123
pub fn taken(tx: &mut Tx, run: &RunId, name: &str) -> Result<(), DbError>;                                            // 开工用了它，S-13
pub fn by_session(core: CoreCell, base: Arc<dyn Secrets>) -> Arc<dyn Secrets>;                                        // S-9：scoped(会话) 找到它的任务，取 { env } 走 find
```

- S-8 提交任务时，`NewRun.env` 除了 `PATH` 和白名单，再带上：配置里用 `{ env = "X" }` 提到、本终端又有的变量（名字由 `setup::env_names(snap)` 给）。
- S-9 后台取 `{ env = "X" }` 的顺序：①这个任务带来的，没有就沿 `parent_run` 往上找，子 agent 不用停着问你；②Gateway 自己的环境；③补缺表；④同名（小写）的密钥文件 `secrets/x`。模型、命令、MCP 都经 `by_session` 给的那一份取：它的 `scoped(会话)` 从 `attempts` 找到是哪个任务，`{ env }` 走 `find`，别的写法交给原来那份；不是任务的会话答空。给出去过的值记在一张表里，和补缺表一样本进程一份、只在内存；`mask` 把它们和原来那份的值合在一起，从长到短换（`base.md` B-35）：先换短的，长的会剩半截。理由：日志（S-7）和运行器各包了一层，表要是各记各的，日志那一层就认不出任务带来的钥匙。
- S-10 补缺表：`ops status` 的 `need_env` 列出配置要、②③④都没有的名字；有步骤正等着的，照它等的列：说得准该用哪把的连指纹一起（S-123），终端比对上了才给；哪把都行的只列名字。`connect` 看到自己有就发 `ops give_env`；问不到 `need_env`（`ops status` 报错，或回话里没有这一格）当作不缺，照样连上，不报错。每次连上都看，所以重启后随便哪个有它的终端跑一条命令就补上了。表按（名字，指纹）存：同名、指纹不同的算另一条，都留着；一样的再来一次不动；没有指纹的（不到 16 个字），一个名字只留先来的。知道该用哪把的只拿对得上的，不知道的拿最早补上的。厂商答认证失败，只扔掉被拒的那一条，重新算缺。理由：两个终端用两个账号交的活，重启以后各补各的；一个名字只留一把，后来的那把进不去，等它的任务就一直等着。
- S-161 `ops status` 从第 1 批起带 `slots {used, max}`：`used` 是现在占着会话名额的尝试数（停着等的不占，`runner.md` R-44），`max` 是这会儿真能同时跑几个：平常就是 `[run] sessions`；你没写它、`os_load::free_memory` 又答低于 1 GiB 时是 2（R-45 那条线，`status.rs` 自己算，不问关口）。给 `priority = 0` 留的那一个不算进 `max`，所以 `used` 可能比 `max` 多 1。只读内存里的 `core.slots`，不查库；没有 `see-all` 的令牌看不到这一格。理由：网页的用量页、场景、你自己都要问“还有没有空位”，没有这个数就只能去数会话目录。
- S-11 ①③**只在内存里**：不进库、日志、快照，回复里只有名字和指纹。`openagent rpc` 不转 `give_env`：另一台机器用它自己的密钥。
- S-12 都没有：这一步等着，运行器开一条 `secret` 待办（R-34）：`ANTHROPIC_API_KEY is not set in the gateway. Run any openagent command in a terminal that has it, or save it: openagent secret set anthropic_api_key`。网页上能遮着填。有了就自动接着做；派完一轮，没有步骤还缺它了（任务取消了也算），那条待办标成 `void`，`ask_user` 建的不动。
- S-13 第一次靠补缺表跑定时、渠道的活时，提醒一次怎么存下来。
- S-123 **重启不悄悄换账号**：①一重启就没了，所以库里给每个引用名多记一个指纹：值的 sha256 前 8 位，不是值（R-34）。交任务时带来的记在 `runs.more` 的 `prints`，每次开工用的记在 `attempts.plan`。该用哪把：接着做的看它自己那次；新开的一步看这个任务最近一次开工（哪一步都算），没开过工的看交任务时的，再没有就沿 `parent_run` 往上。理由：排着队还没开工的也得记，不然重启以后随手拿一把开工，钱记到你另一个账号上。重启后 ②③④ 的值指纹对得上才用；对不上当“缺”，走 S-12，`need_env` 里带着指纹。哪里都没有值的，待办还是 S-12 那句；有值、都对不上的写 `this task was started with a different ANTHROPIC_API_KEY; run any openagent command in that terminal, or choose: use the current one`。选了就用现在这个，并记下新指纹。一个名字只问一次，管全部用旧钥匙的任务。**答的只是“这几把换成现在这把”**：待办里记着等的是哪几把、答的那一刻手上是哪把（都只记指纹），以后又换成第三把，照样再问。理由：答一次就永远算数的话，下回换账号又是悄悄的。

**为什么**：没重读 shell 配置：慢，还带进无关变量。没用最后一个终端的整份环境：两边用不同账号时会记错账。**现有代码**：没有。**套用还是自己写**：约 180 行，密钥文件用 `base` 的 `Vault`。

**怎么测**（`ops_env.rs` 测取值、补缺、指纹这几个函数；`gateway_env.rs` 归 P15-S33，从提交一路跑到模型收到的是哪一把）：正常 `task_uses_key_of_its_own_terminal`；出错 `values_never_in_db_log_or_reply`（扫全部文件）；断电 `after_restart_waits_then_resumes_when_terminal_connects`、`restart_never_switches_account_silently`、`two_accounts_come_back_each_with_its_own_key`；不许误伤 `same_key_everywhere_asks_nothing`、`same_key_two_terminals_no_ask`、`child_uses_parents_key`。

## 2 本地接口 {#gateway-2}

### 2.1 路径和错误 {#gateway-2-1}

**怎么做**

| 路径 | 规则 |
|---|---|
| `POST /v1/cmd` | 最多 4 MiB，`Content-Type` 必须是 `application/json`；信封照 R-22 |
| `GET /v1/events`、`/v1/sessions/<编号>/events` | 见 2.2 |
| `POST /v1/files?session=<编号>&name=<名字>` | 正文就是文件字节，边收边交给 `attach::take`（`Origin::Upload`），大小由它管；存进 `work/<编号>/`，编号带 `/`、`\`、`..` 的 400 |
| `POST /v1/files?for=import&name=<名字>` | 导入以前的对话用（第 4 批，S-194）：写进 `work/.import/`，最多 2 GiB，回 `{path}` |
| `POST /v1/files?for=channel&name=<名字>` | 你自己的程序当渠道时交附件用（第 4 批，`connect.md` C-145）：只收带 `channel` 键的令牌，别的 403；`auth.rs` 认出来就把正文交给 `outside::keep`，存进 `work/channel/<那个渠道>/`，回 `{id, size}` |
| `GET /v1/artifacts/<编号>` | 下载。带 `?code=<一次性码>` 时不用令牌；码由 `ops link {artifact}` 给，5 分钟有效，给浏览器下载和预览用 |
| `POST /v1/sessions/<编号>/browser` | 浏览器画面和你的键鼠，最多 64 KiB（第 4 批，S-168） |
| `GET /v1/image?url=<地址>` | 替网页取一张外面的图（S-31） |
| `/v1/node/*` | 你的设备连进来：配对、那条线、文件（第 3 批，S-187） |
| `GET /v1/metrics` | 给监控程序抓的 15 个数（第 4 批，S-178） |
| `POST /v1/login` | 一次性码换一个只给这个浏览器的令牌（S-24、S-124）：正文 `{"code":"…"}`，回 `{"token":"…"}` |
| `GET` `POST /hook/<名字>` | 先问 `channel::hook(core, name, req)`：名字是渠道、它又接得住的，答什么原样回什么（状态、类型、正文）；答 `None` 才把整份 `HookReq` 原样交给 `trigger::accept(core, name, req)`：回调的验证码在网址的 `?key=` 里，方法也要它来判（不是 `POST` 回 405 `use POST`），只给头和正文就验不了。它回的就是 `HookReply`，状态、类型、正文原样写回。大小由接的那一边再查，默认都是 1 MiB，超了 413；收的时候先照 S-137。靠验签，不要令牌。理由：有的平台只会回调、开通时还要先 `GET` 一次对暗号 |
| `GET /health` | 不要令牌。`{state, doing, version, protocol, min_protocol, caps, proof}`；`state` 是 `starting ready rescue closing`；`doing` 只在 `starting` 时有，说在备份、迁移还是恢复 |
| `GET /`、`/ui/*` | 嵌在程序里的文件；`ETag` 是版本号 |

```rust
// http.rs、auth.rs、push.rs
pub struct Site { pub auth: Auth, pub mode: watch::Receiver<Mode>, pub core: CoreCell /* 只给 hook.rs、node.rs */, pub stop: StopSignal /* 响了：不收新的，推送全关 */ }
pub async fn serve(l: TcpListener, site: Site) -> io::Result<()>;  // 两条推送转给 push.rs；别的还没做的路径 404
impl Auth { pub fn open(dir: &Path, public_url: Option<String>) -> io::Result<Auth>;  // gateway.token 没有、写坏了就新建
            pub fn with_clock(self, c: Arc<dyn Clock>) -> Auth;  // 没给就是真的钟
            pub fn until(&self, h: &HeaderMap, stop: StopSignal) -> StopSignal; }  // 推送用：令牌撤了也响；第 1 批原样交回
pub fn new_token(dir: &Path) -> io::Result<()>;
pub async fn events(c: Arc<dyn Control>, q: &str /* 网址里 ? 后面 */, stop: StopSignal) -> Response;
pub async fn session(c: Arc<dyn Control>, id: &str, q: &str, stop: StopSignal) -> Response;
pub async fn <名字>(site: Arc<Site>, req: axum::extract::Request) -> Response;  // 后几批的都这样，http.rs 查过令牌再转：files::{upload, download, page, image} login::login hook::hook node::route ui_files::file
```

- S-137 外面推来的通知（`/hook/<名字>`）**边收边数**：正文最多收 10 MiB，过了立刻断开，回 413 `body is over 10 MiB`；从轮到它收算起，30 秒收不完，先回 408 `the body did not arrive in 30 seconds`，再断开。同时在收的最多 16 个，再来的排队等，等满 30 秒才回 503 `busy; send it again`。每条规则自己的 `max_kb`、渠道的 1 MiB 照旧由接的那一边查。理由：写了 `public_url` 以后，谁都能往这个地址发东西；整份收进内存才查大小，几个很大的正文就能把 Gateway 撑爆，别的会话跟着停。排队而不是马上拒绝：有的平台发失败了不会再发。
- S-14 HTTP 状态：没带对令牌 401（`code` 也写 `denied`）、`denied` 403、`bad_request` 400、`not_found` 404、`conflict` `stopped` 409、`incompatible` 426、`over_limit` 429、`unavailable` 503、`internal` 500。正文永远是信封；正文超过上限是 400。`http.rs` 只认 `Arc<dyn Control>`，运行器开好了由 `mode.rs` 换上去。`Starting` 时答 `unavailable`：`openagent is starting; try again in a moment`。
- S-15 预览：图片、PDF、文字直接看。**网页类成品**带响应头 `Content-Security-Policy: sandbox allow-scripts; default-src 'unsafe-inline' data: blob:`，在框里打开：能动，但读不到控制台的令牌，也连不出去。要地图、在线图表的，点 `Allow network for this file`：换一个 `ops link {artifact, net: true}` 的码，`default-src` 多放一个 `https:`。只管这一份，成品自己改不了；独立来源不变。
- S-16 axum 不开 `json`、`query`：会给全程序打开 `serde_json` 的 `raw_value`。

**为什么**：网页成品里可能有外来的脚本；`sandbox` 让它落在 “an opaque origin”，够不着我们（https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/sandbox ）。**套用还是自己写**：`axum =0.8.9`；自己写约 400 行。

**怎么测**（`http_api.rs`）：每个错误码一例；正常 `network_allowed_for_that_artifact_only`；出错 `html_artifact_cannot_read_console_storage`；断电 `retry_after_drop_returns_first_reply`；不许误伤 `large_flow_file_accepted`（3 MiB）。`http_hook.rs` 的在卡里。

### 2.2 推送 {#gateway-2-2}

**做完是什么样**：看着它逐字写；断网、合盖回来接着看，不漏不重。

**怎么做**

- S-17 用 SSE（只推不收，用不着 WebSocket）：`id: <seq>`、`data: <JSON>`，内容就是 `Control::watch` 给的那一条，含 `Caught`、`Reset`（R-29、R-30）。每 15 秒一行注释当心跳；客户端 45 秒没收到东西就带着最后的 `seq` 重连。
- S-18 一个页面只开一条流：`/v1/events` 可多带 `session=<编号>&from=<seq>`，两样合着推。页面藏起来 60 秒就断开，改成每分钟问一次 `ops status`（算有人连着，不会没活就退），再看时续上。浏览器对一个来源最多 6 条连接（见选型底稿），多了会把命令堵住。
- S-19 会话的推送就是 `Control::session`（R-148）：先补日志、再接实时。第一帧 `{"live":"here"|"elsewhere"|"closed"}`，变了再发一帧；日志里的一条是 `{"event":…}`，带 `id: <seq>`；压缩那种事件（`Compacted`）的那一条多带 `text`，是 `agent_std::compact::note` 给的一句（例如 `Compacted 182k to 9k tokens.`，M-117），它不给就没有这个键；逐字的片段 `{"progress":…}` 和停稳了的 `{"settled":…}` 没有编号，断线就丢：网页重连时先丢掉没写完的半条，等整条落盘。写了 `[gateway] stream = false` 的不推逐字的片段，整句落了盘再给（`base.md` B-235）。
- S-20 会话在一个没接进 Gateway 的终端里开着（`elsewhere`，S-139）：只能看，不能发。网页显示 `This chat is open in a terminal window that is not connected to the gateway. Type /gateway there to go on here, or continue it as a copy.`，按钮走 `session fork`。
- S-21 每条流都听停机信号，不然优雅关闭会一直等（https://github.com/tokio-rs/axum/issues/2673 ）。

**套用还是自己写**：约 200 行；浏览器的 `EventSource` 不能带请求头，客户端用 `fetch` 读流，约 40 行。

**怎么测**（`http_push.rs`）：正常 `resume_from_any_seq_no_gap_no_dup`；出错 `cleaned_position_sends_reset`；断电 `server_restart_client_continues`；不许误伤 `slow_page_does_not_slow_others`。

### 2.3 谁能进来 {#gateway-2-3}

**做完是什么样**：敲 `openagent ui` 就进控制台，不贴令牌；别的账号、网页、机器进不来。

**怎么做**

- S-22 只听 `127.0.0.1`。每个请求按顺序查三样：
  1. `Host` 去掉端口后是 `127.0.0.1`、`localhost`、`[::1]`，或 `public_url` 的主机名。不对：403。
  2. 带了 `Origin` 的，主机和端口必须和 `Host` 一样（`/hook/*` 不查），或者在哪个程序登记的来源里（S-151）。不对：403。
  3. `/v1/*`（`login`、`node/join` 除外）要 `Authorization: Bearer <令牌>`：`gateway.token` 那个，或 `logins.json` 里有的（S-124、S-149、S-188），用 `subtle` 比较。**只认这个头**，不认网址参数和 cookie。
- S-23 `gateway.token`：32 字节，`getrandom`，写成 64 个小写十六进制字符，0600，重启不变，**只给本机命令行用**。`openagent gateway --new-token` 换一个就退出，不起服务；在跑的 Gateway 比对令牌前看一眼这个文件的修改时间，变了就重读，所以马上生效，不用重启。浏览器不受影响。给外面程序的令牌都在 `logins.json`，也是比对以前看一眼修改时间，变了就重读：带 `channel` 键的只收那个渠道的四条命令和它自己的附件（`connect.md` C-145），别的 403 `this token is only for channel "line"`；带 `app` 键的照 S-149；带 `node` 键的照 S-188。三种都不按 30 天没用作废。`docs/protocol/examples/` 里的例子一律用 `openagent app add` 发的令牌，不读 `gateway.token`：例子怎么写，别人就怎么抄，抄成总钥匙就收不回来了。
- S-24 `openagent ui`：找到或拉起 Gateway → `ops link {login}` 拿一次性码（16 字节，5 分钟，用一次）→ 用 `outside::open_page`（`connect.md` C-22）打开 `http://127.0.0.1:<端口>/#code=<码>`，打不开就打印。网页读完马上抹掉 `#` 后面，换到自己的令牌，存进这个来源的 `localStorage`。
- S-124 **每个浏览器一个令牌**，记在 `logins.json`（写法同 S-2）：编号、名字（照 `User-Agent` 起，如 `Safari on iPhone`）、令牌的 sha256、建立和最后用的时间（一小时最多写一次）。`openagent ui --list` 列，`openagent ui --revoke <编号>` 撤，设置页也能撤。撤掉马上 401，它连着的推送当场断，别的照常。理由：手机丢了只撤手机。**两种情况自动作废**，再敲一次 `openagent ui` 就好：30 天没用过；上次的端口被别的程序占了（S-3）。别的程序占过端口又让了出来、我们一次都没碰上的，仍会漏，这一句写进 `docs/protocol/README.md`；怕的话 `ui --revoke`。
- S-25 连错：没带对令牌的请求一分钟超过 10 次，之后一分钟这类请求答 429。**带对令牌的不受影响**。
- S-26 网页响应带 `Content-Security-Policy: default-src 'self'; img-src 'self' blob: data:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`、`nosniff`、`no-referrer`；`/v1/*` 带 `no-store`；交付物预览用 S-15 那条，另加 `X-Frame-Options: SAMEORIGIN`：只许自己来源的页面嵌。
- S-27 网页只连自己来源，不从网址里读连接地址（CVE-2026-25253，见选型底稿）。

**为什么**
- 不用 cookie：“Cookies do not provide isolation by port.”（https://www.rfc-editor.org/rfc/rfc6265.txt ），本机别的端口上的网页也会收到。
- 查 `Host`、`Origin` 防别的网页借你的浏览器来连（MCP 规范也要求，见选型底稿）。`Host` 不比端口：`ssh -L` 转发后会变。
- `gateway.token` 和网页的令牌就是你本人。放手档或没有隔离时，agent 起的命令读得到它，也就能自己批自己；平衡档、谨慎档看不到（`box.md` E-14）。

**套用还是自己写**：自己写，约 200 行。**怎么测**（`http_auth.rs`、`http_login.rs`）：正常 `login_link_works_once`；出错 `rebinding_host_rejected`、`revoked_browser_is_cut_at_once`；断电 `half_written_token_replaced`；不许误伤 `wrong_tokens_never_lock_out_owner`、`revoking_one_keeps_others`。

### 2.4 从别的设备看 {#gateway-2-4}

**怎么做**：三条路，默认全关。

- S-28 ①有 ssh：`openagent ui --at <名字>` 经 `openagent rpc` 向那台要 `ops link {login}`，它回 `{code, port}`，再自己起 `ssh -N -L <本机空闲端口>:127.0.0.1:<port>` 打开；和 rpc 一起放第 3 批（P15-S28）。②手机、平板：写 `[gateway] public_url = "https://…"`，前面放一个带 HTTPS 的转发（Tailscale Serve、Caddy）；写了它，`Host` 白名单才多这一个名字，`ui --print` 才给它的链接。③容器里：`[gateway] listen = "0.0.0.0"`，要同时写 `public_url`，否则不启动：`gateway.listen is open to the network; also set gateway.public_url, or remove gateway.listen`。
- S-29 `public_url` 是 `http` 的照样能用，启动时提醒一次 `anyone on this network can read your token`。

**为什么**：OpenClaw 也默认只听本机（https://docs.openclaw.ai/gateway/security/network-exposure ）。**套用还是自己写**：约 80 行。**怎么测**：出错 `listen_without_public_url_refused`；断电不涉及；不许误伤 `plain_http_lan_url_starts_with_warning`。

### 2.5 `ops` 的命令 {#gateway-2-5}

类型在 `agent-client/src/cmd/ops.rs`：

```rust
pub enum OpsCmd {
    Status { numbers: bool /* 没写是假，S-178 */ }, Doctor { probe: bool, full: bool /* S-60：命令行发真，网页和会话发假 */, only: Vec<String>, fix: Vec<String> }, Bundle { with_log: Option<RunId> }, Setup { step: String, set: Json },
    Trace { run: Option<RunId>, path: Option<Path>, attempt: Option<u32>, since_ms: Option<u64>, flow: Option<String>, agent: Option<String> }, Export { what: Json, to: PathBuf },
    Backup { op: BackupOp }, Restore { from: Option<PathBuf> /* 空 = `--here`，S-152 */, resume: bool, now: bool }, Clean { ask: CleanAsk, really: bool },
    Config { op: ConfigOp }, GiveEnv { env: BTreeMap<String, String> }, Link { op: LinkOp }, Shutdown { now: bool }, Reopen /* 救援页的 Try again，S-74 */,
}
pub enum BackupOp { Make { to: Option<PathBuf>, with_secrets: bool }, List, Verify { dir: Option<PathBuf>, deep: bool }, Delete { dir: PathBuf } }
pub enum ConfigOp { Get { key: Option<String> }, Set { key: String, value: Json }, Undo, Trust { root: PathBuf, sum: Option<String> /* 你看过的那一份，base.md B-273 */ } }
pub enum LinkOp { Login, Artifact { id: String, net: bool }, List, Revoke { id: String } /* 这两个管浏览器 */,
                  AppAdd { name: String, set: AppSet }, AppList, AppRemove { name: String } /* 这三个管你写的程序，S-149 */ }
pub struct AppSet { pub allow: Option<Vec<String>>, pub project: Option<String>, pub agent: Option<String>, pub max_data: Option<String>, pub origins: Option<Vec<String>> }  // 没写的不动
```

- S-146（批 3）`ops status` 多带两样，照 `runner.md` R-171：`next_wake_ms`（空 = 没有定好的下一次）、`holding`（例如 `["rule", "callback", "channel"]`；空的 = 现在停掉也不会漏）。外面管机器的程序照着挂起，到点叫醒：`holding` 空了就能停，叫醒以后跑 `openagent gateway --once` 或者照常开着都行。只多这两个字段，管理程序不归我们做。

### 2.6 你写的程序：身份、权限、一句话去哪 {#gateway-2-6}

**做完是什么样**：你写的看板、手机应用各有自己的钥匙，只看得到、动得了你给它的那一份；撤掉一秒就断。

**怎么做**（第 4 批）

```rust
// agent-runner/src/rights.rs
pub async fn with_peer<F: std::future::Future>(id: String, gen: i64, f: F) -> F::Output;
pub enum Need { See(On), Task(On), Approve(String /* 待办编号 */), Pair, Config, Channel(String), Owner /* --allow owner 给得了 */, You /* 谁也给不了 */ }
pub enum On { One(Thing), List, All }                                        // List：照它看得到的筛；All：分不出是谁的，要 see-all
pub enum Thing { Run(String), Session(String), Ask(String), Artifact(String), Root(PathBuf) }
pub fn of(cmd: &Cmd) -> Need;                                                // S-150 那张表，一个不带 `_` 的 match
pub fn check(rd: &Reader, by: &By, cmd: &Cmd) -> Result<(), ApiError>;       // 分派的第一步；管 `user:app:` 发的，和 `runner.md` R-181 说的两种会话；别的直接过
pub fn sees(rd: &Reader, who: &Peer, thing: &Thing) -> Result<bool, DbError>;   // 换成任务，再核项目、归属和代次
// agent-runner/src/task/place.rs
pub enum To { Task(RunId), Session(SessionId), Ask(AskId), New { agent: Option<String> } }
pub struct Hint { pub named: Option<Thing>, pub reply: Option<Thing> }       // 写明了的；回复的哪条、按钮、码对上的
pub fn find(tx: &mut Tx, who: &Peer, hint: &Hint) -> Result<To, ApiError>;
```

- S-148 **一句话去哪，只有一个函数 `place::find`**，渠道和你写的程序都问它，取第一条成立的：① 写明了任务、会话的，就是它；它看不到的回 `denied`，不改道去别处；② 回复的那条、按下的按钮、写的码对得上的：待办，或者那个还在跑的任务；③ 这个地方正在聊的（`peers.session`，那个会话还在）；④ 都没有，新开一个聊天，岗位取 `peers.agent`，没有就用默认的。不叫模型猜。你写的程序发 `session send` 可以不写 `session`，走 ③④，回复里带着是哪个会话；终端、网页发的不写，回 `bad_request`：`session send needs a session here`。`/hook` 不走它，给谁写在规则里。④ 建会话、记进 `peers.session` 是一个事务，断在“建好了、话还没送”，同一个命令编号重发，走的是 ③，不会开出两个。理由：渠道、程序各写一份，规矩迟早不一样，话就串了；猜错地方比多问一句贵。
- S-149 **`openagent app add <名字>`** 给你写的程序发一把它自己的令牌，只打印这一次。能写 `--allow see,task,approve,pair,config,see-all,owner`（前六样就是渠道配对那几项，`connect.md` C-73、C-127，`owner` 只给你写的程序；没写是 `see task`；写的就是全部，`see` 总有）、`--project <项目>`（只管这个项目，里面谁派的它都看得到；`none` 是去掉）、`--as <岗位>`（它的聊天、派的活都用这个岗位的权限、预算、记忆）、`--max-data private`（没写是 `normal`）、`--origin <来源>`（S-151）。名字是 1 到 32 个小写字母、数字、`-`、`_`；渠道不许叫 `app`。
  - 记在哪：`peers` 一行，`channel = 'app'`、`address` 和 `name` 都是这个名字、`own = 0`、`project` 是那个项目的编号；`logins.json` 一项，含 `app` 键、签发时取自同次登记的 `peers.id` 与 `peers.gen`、令牌的 sha256、`origins`、最后用的时间。缺绑定或与现行配对不符则拒绝，不能按名字补齐。由 `rights::sees` 从 Reader 查任务归属和项目。指定 `project` 时只限该项目，不能用 `see-all` 跨项目。未限定项目且有 `see-all` 的全看得到，别的只看它自己派的和下面的子任务。`pair::sees` 只辅助比较 By。`channel list`、`channel unpair --all` 不管 `app` 这几行。
  - 仍配对且有有效登录记录时，同名更新保留 `peers.gen`，照常逐次核现权。写了哪几样只换哪几样，令牌不动，正连着的下一条命令、下一批推送就照新的算（每次现查那一行）；一样都没写，只换一把新令牌，旧的当场作废，权限不动。
  - `openagent app list` 列名字、权限、项目、岗位、来源、最后用的时间。`openagent app remove dash` 先去掉令牌，再把那一行改成 `revoked` 并在同一事务推进 `peers.gen`，一秒内断开它的推送，再来是 401。同名重建绑定新代次，按新注册授权，不能继承旧权限和归属。移除登录记录后断电，残留的旧行不能当作连续换令牌。下次发令牌前使旧代次失效。认证时固定可信 id 与代次，派发和投递时复核，失配拒绝。R-25、R-32、待办和按发起者判可见都用这对值。不能由显示名、当前同名行或新令牌倒推旧记录。
  - Gateway 认出是它的令牌，就把信封的 `by` 换成 `user:app:dash`，它自己写了什么都不算。认证从同一登录快照取 id 和 gen。进程内用 `rights::with_peer(id, gen, control.send(e))` 包住原有 Control 调用（S-14）。用 Tokio 任务局部作用域绑定，分派先复制受信快照到本次命令的闭包，队列和子任务显式传值，不依赖作用域跨线程继承，不接受请求字段。应用无快照即拒绝。每次读取或写入事务、补做和投递前核 id、代次、配对状态、应用名及现权。流创建时留同一快照，每批和交付前复核。并发请求不得串用。任务及待办只存主体引用，外部信封和 Control 接口不变。它的话和配对过的别人一样标 `external`（C-82）；谁答的写它的名字（`already answered: once, by dash from app at 14:02`）。
  - `--project` 不能和 `pair`、`config` 一起写：`--project cannot go with config: settings are not kept per project`（中间那个词换成写的那项）；和 `owner` 一起写是 `--project cannot go with owner: stops cover every project`。
  - **`owner`：替你放开全部停下、给没做成的一步下结论**（S-150 表里那四条）。新写上这一项时在终端里问一句 `This app can lift Stop everything and decide failed steps for you. Continue? [y/N]`，答 `y` 才写；`--yes` 不顶用，没有终端是 `owner needs your yes in a terminal`，都是退出码 1、什么都没写。`channel pair` 不收它：`owner is only for apps you wrote`。理由：你自己做的界面只能拿这种令牌，按得了“全部停下”却放不开，跳不过一步没做成的，就永远替不了自带的控制台；又比别的几样重，漏出去能把你刚停下的放开，所以要你亲口答应。
  - 断电：先写 `peers`，再写 `logins.json`（写临时文件、改名），最后才回令牌；断在中间，那一行还没有令牌，谁也用不了，再敲一次就好。令牌不存进 `requests`：同一个命令编号重发，换一把新的回，前一把作废。
  - 理由：只有主人那一把的时候，写个看板也得交出总钥匙，它能替你点头、改设置、读全部对话。不另造一套权限，是因为两套会各漏各的。
- S-150 **命令要哪一项权限，只写在 `rights::of` 一处**，不带 `_`：加一条命令不归类就编译不过。分派先问 `rights::check`，再照 `runner.md` R-23 办。

| 要哪一项 | 哪些命令 |
|---|---|
| `see`，只给它看得到的 | `task get list result`；`session get list export sources`；`ask get list`；`action list`；`artifact get list diff`；写了任务的 `cost get`、`ops trace`；`/v1/events`、会话的推送、下载 |
| `see` 加 `see-all` | 别的只读的：没写任务的 `cost get`、`ops trace`；`stop list`；`ask log`；`flow check list get export`；`trigger list get next preview`；`agent list get find board`；`team list get`；`message list`；`memory list uses`、`find look open status folder_list`（给多少照 `find.md` K-20，级别不过它的 `max_data`）；`project list get`；`conn list`；`channel list log`；`model list stats compare`；`pack list`；`grant list`；`ops status doctor` |
| `task` | `task submit estimate note patch pause resume cancel retry first after resend`；`session new send cancel compact fork title undo mail ack keep drop`；`artifact put share keep`；`flow try run replay`；`trigger run`；`agent call cancel`；`message send`；`stop set` |
| `approve` | `ask answer` |
| `pair` | `channel pair unpair`（`pair` 只写了码或地址的；带 `me replace allow as max_data root` 里任何一样的，归下面“只有你本人”） |
| `config` | 别的会改东西的：`session delete import`；`artifact delete`；`cost limits`；`flow save publish enable disable import`；`trigger add edit enable disable delete test arrive drop`；`agent`、`team`、`memory`、`find`、`project`、`conn`、`model`、`pack`、`grant` 里前几行没列的；`channel test`；`ops config bundle export backup clean` |
| 那个渠道自己的令牌 | `channel about put take sent` |
| `owner` | `stop clear`；`action resolve`；`task release`；`ops reopen` |
| 只有你本人，哪一项都不给 | `ops restore give_env link shutdown setup`；`conn pair allow` |

  - 收窄：点名的任务、会话、待办、交付物它看不到，回 `denied`；列表里只剩它看得到的；派活、开聊天，有 `project` 的，目录要在那个项目里，没写目录就用项目的；表里第二行那些分不出是哪个项目的，写了 `project` 的一律不给，有 `see-all` 也不给。没有 `see-all` 的发 `ops status`，只回 `runner.md` R-24 那四样；带 `numbers` 的回 `denied`：那是整台机器的数。推送照 `Filter.who` 筛：`run:` `session:` `ask:` 三种流里它看得到的才给，别的流只给 `see-all`、又没写 `project` 的。
  - `stop set` 归 `task`：停是往严里走，按红色按钮不该非要改设置的权。没有 `see-all` 或者写了 `project` 的，只停得了它看得到的 `run:` 和自己那个 `project:`，`all` 不行。放开（`stop clear`，要 `owner`）照同一条。
  - **`owner` 也给不了的六条**：放你的设备进来、发令牌、给密钥、恢复备份、关机、重新引导。换号、改别人能做什么（`channel pair` 带那六样的）也一样给不了。理由：漏了这把令牌，它最多把停着的放开，不能再造一把令牌、换走钥匙、把你撤掉的权限从旧备份里捞回来，也不能把你的号换成他的。
  - 救援里没有运行器：照只读打开的库查它有哪几项（S-72）；库也打不开，除了 `/health` 一律 `denied`，`to allow` 是 `openagent ui`。
  - `ask answer`：待办是 `command` 的，点头就是以你的身份办那条命令，所以另要那条命令自己那一项，只有你能做的照旧只有你；键以 `node:` 开头的（放一台设备进来、让它多一样本事）也只有你本人能答，别的回 `denied`，`to allow` 写 `answer it yourself: in your terminal, on the web, or in your own chat`；因为要的权限多才变成的那种一律另要 `config`，不然它自己提、自己点头，等于没拦；选了会记下授权的那几个选项（`act.md` P-97），另要 `config`。
  - 提交任务时 `NewRun.request_id` 也可能指向既有任务。命中后在同一事务按 R-32 核原主体，用 `rights::sees` 结合当前项目范围、任务及上游归属与 `runs.more` 中的原 id 和代次核可见性。`pair::sees` 只能辅助比对来源，不能凭同名 By 认领，两者都通过才比提交参数。换信封、代批及缓存过期也一样。能查看其他人派的任务也不能冒领；跨主体、已不可见或来历不明只回通用 `denied`（403），`to allow` 只提示由原调用方核对请求，不给旧编号、项目、正文或扩权办法，不自动换号重发。交的任务、改的图要的权限比平常开一个对话多（例如 `free`、不隔离），照会话那样变成一条待办等你点头（`runner.md` R-150）；有 `config` 的不比。不查这一样，一把只许派活的令牌就能不隔离地跑命令。
  - 正文过 `labels::fits`（`connect.md` C-127）：`max_data` 不够的那一项换成 `This has private data and was not sent to app "dash". The owner can allow it: openagent app add dash --max-data private`；下载、整个会话都是私人的，回 403，字一样。
  - 不够的一律 `denied`（403，重放时对旧任务的拒绝提示按上文专条），写清怎么放行，`--allow` 后面列全（原有的加上缺的）：`blocked: ask answer | rule: app "dash" may not answer for you | to allow: openagent app add dash --allow task,approve`。`rule` 那段按缺的换：`may not start or change tasks`、`may not let people in`、`may not change settings`、`may not lift stops or decide failed steps`、`only sees tasks it started`、`only sees project "web"`；只有你能做的是 `only you can do this`，`to allow` 写你要敲的那条命令。提示须同时满足对象范围与动作要求。项目互斥或需全局时明确提示范围扩大及 `--project none`，按需补 `see-all`；仅需项目内对象时可指定目标项目。须由本人选择执行，保留 S-149 终端确认，不得自动扩权。渠道及本人限定的仍指向相应入口。
  - 聊天里的人只有 C-80 那几条固定的命令，要哪一项照 C-73，不走这张表；他说大白话、由模型替他发的命令走这张表（`connect.md` C-162）。
  - 理由：挡的是令牌漏出去的、写错的程序越权；误伤是你自己的看板要多敲一次 `--allow`。
- S-151 **你的网页放在别的来源上也连得进来**：`openagent app add dash --origin http://127.0.0.1:5173`，能写几个，存进 `logins.json` 那一项。写法是 `http` 或 `https` 加主机、端口，不带路径；`*`、`null` 不收：`--origin must look like http://127.0.0.1:5173`。登记过的来源：
  - 先来的预检（`OPTIONS /v1/*`，带不了令牌）答 204：`Access-Control-Allow-Origin` 是它自己、`Access-Control-Allow-Methods: GET, POST`、`Access-Control-Allow-Headers: authorization, content-type`、`Access-Control-Max-Age: 600`、`Vary: Origin`。不给 `Access-Control-Allow-Credentials`：我们不用 cookie。
  - 真请求还要带登记它的那个程序的令牌，拿着别的令牌（包括 `gateway.token`）也是 403：`this origin is registered for app "dash"; use its token`。回答带同样的 `Access-Control-Allow-Origin` 和 `Vary`。
  - 没登记的来源照旧 403，预检也不答；`/v1/login`、`/v1/image` 不对别的来源开。`app remove` 以后，来源跟着没了。
  - 理由：你的界面多半是一个单独的网页，照 S-22 第一次请求就被拒，只能自己再架一层转发；塞进自带控制台那个来源更不安全，它读得到控制台的令牌。OpenClaw 也是写一张来源名单（`gateway.controlUi.allowedOrigins`）。

**套用还是自己写**：配对那张表、`may`、`sees` 都用现成的；自己写约 380 行。**怎么测**（`app_rights.rs`、`http_app.rs`、`cmd_app.rs`）：正常 `project_app_sees_only_that_project`；出错 `lookout_app_cannot_answer_for_you`、`unlisted_origin_stays_out`；断电 `cut_while_adding_an_app`、`cut_between_opening_a_chat_and_sending`；出错 `pair_right_lets_in_but_gives_nothing_more`；不许误伤 `app_does_everything_it_was_given`、`owner_and_phone_are_never_narrowed`。

## 3 控制台的骨架 {#gateway-3}

### 3.1 文件和写法 {#gateway-3-1}

**做完是什么样**：一个网页，手机也能用；嵌在程序里，不装 Node，不连外网。

**怎么做**

```
clients/js/openagent.js      接口客户端，控制台和外部程序用同一份
crates/agent-gateway/ui/       index.html app.js style.css
  parts.js text.js graph.js  共用的块；Markdown 变网页元素；dagre 算位置、画成 SVG
  pages/                     home chat team runs flows approvals settings rescue
  vendor/                    preact 11.3.0、它的 hooks、htm 3.1.1、dagre 3.1.5、marked 18.4.1
```

- S-30 全部用 `include_bytes!` 进程序；`ui/` 里的文件和表对不上，测试就红。`vendor/` 里放五个原样的文件，还是拿它们打好的一个，照试验 T13；清单记着每个文件从哪几个原文件来、原文件和改后的 sha256（`hooks.mjs` 里一处 `from"preact"` 改成相对路径），进 `THIRD_PARTY.md`。`marked` 58,868 字节、没有依赖、没有 `eval`，sha256 `3a488bed1b0b13e29306b669ce92ad8cbaac56671d755231b3768affb1507e89`。
- S-31 禁用 `innerHTML`、`eval`、`new Function`、外部脚本，由脚本查。正文里的外部图片先显示成链接，因为图片地址能带走数据；旁边放 `Show image` 和 `Show all in this chat`（记在这个浏览器里）。图由 Gateway 经 `net::guard::client` 取回来（只收图片，最大 10 MB，15 秒），浏览器从不连外面。
- S-134 **Markdown 只借 `marked` 切词**（`marked.lexer`），词变成页面节点由 `text.js` 做，约 80 到 120 行：`html` 那种词当普通文字显示；链接只认 `http https mailto`，别的只显示文字；没写完的代码块照样画成代码块，还在流的时候也不乱。不用它自己的“转成 HTML”，它不过滤。理由：表格、嵌套列表、没写完的代码块是自己写切词最容易错的三处。
- S-32 **页面里没有规则**：打开时取一次列表，来了事件只把那一项重取一次（攒 300 毫秒）。能不能重试、为什么排队，全用服务端给的字段和按钮。
- S-33 每个按钮：点下去生成一个命令 `id`，灰掉，直到有回答；网断了用**同一个 `id`** 重发，点两下、断网重来都只生效一次。答 `conflict` 就原样显示那句话（例如 `already answered: once, by you from telegram at 14:02`）并刷新。
- S-34 每页都一样的情况：

| 情况 | 显示 |
|---|---|
| 取不到 | 服务端那句话、`Try again`、`Copy details`；别的块照常 |
| 断线 | 顶上 `Reconnecting… last update 14:02`；内容留着，按钮灰掉。30 秒还不行：`openagent is not running. Run: openagent ui` |
| 没登录 | `This page is not signed in. Run: openagent ui` |
| 程序升级了 | 自动刷新一次，正在打的字留着 |
| 总停中 | 顶上红条 `Everything is stopped`，旁边 `Start again`；有停不到的，下面一样一行，字照 `ledger.md` L-78 |
| 救援 | 只剩救援页（第 7 节） |

- S-35 顶栏每页都有：在跑几个、待批几个、今天花了多少、`Stop everything`（点了就停，放开时才问）；点左上角的名字回总览。窄于 720 像素：五个入口移到底下，表格变卡片，图能拖能缩。

**为什么**：preact 加 htm 不用构建；React、Svelte 要一整套 Node；htmx 画不了任务图。**套用还是自己写**：preact、htm、dagre、marked；自己写 JS 约 3500 行、样式约 400 行。

**怎么测**：`ui_files.rs` 查 S-30、S-31，并核对 JS 用到的每个命令都有样例（第 14 节）；`external_image_shown_by_click`；其余见 3.3。

### 3.2 不懂代码的人也能用 {#gateway-3-2}

**做完是什么样**：你只说话、看结果、点按钮；旁人看不到私人的东西。

- S-36 先说人话：做什么、到哪了、要你干什么、一个主按钮。编号、路径、JSON、命令都收在 `Details` 里。失败写一句原因加一个能点的办法（S-83）。
- S-37 `Blocked.ways` 里每一个都是按钮；`Edit` 那种，按钮替你改（S-91）。待办的按钮就是它的 `options`，字用服务端给的 `label`（`act.md` P-104）：网页、手机、命令行一个字不差。
- S-130 页面自己的按钮，字写在 `parts.js` 一张表里，不散在各页：正在跑时发话 `Tell it now` `After this` `Stop and do this`；不明的外部动作 `It went through` `It did not` `Leave it and go on`（发 `action resolve`，`how` 依次是 `yes` `no` `leave`，`ledger.md` L-66）；岗位试权限 `Can` `Asks first` `Cannot`；没做成的一步 `Retry` `Retry with another model` `Change the step and run again` `Skip` `Give the result yourself` `Timeline`；正在等的 `It already came` `Cancel waiting`；建流程 `Describe it in a sentence` `Edit the text` `Save from a finished task`；删包 `Delete, keep its data` `Delete its data too`。浏览器画面 `Take control` `Give it back`。三档的说明 `free` 是 `skips routine prompts but still enforces safety rules.`，`balanced` 是 `asks before it sends, pays, publishes, deletes outside, changes who has access, leaves the sandbox, or does something it cannot recognize.`，`careful` 是 `also asks before writing files, opening new sites, or changing your accounts.`。引导的九步，名字和按钮：`Model` → `Choose a model`；`Folder` → `Choose a folder`；`Caution` → `Choose how careful`；`Tools` → `Choose what it can do`；`Daily limit` → `Set a daily limit`；`Background` → `Start at login`；`Phone` → `Connect a phone`；`Check` → `Run the check`；`First task` → `Try a first task`。
  - 三档说明上方常显 `All presets protect verification codes and sensitive credentials. Review each affected request before it leaves.`，不随档位切换消失。
- S-38 `[ui] mask_private = true`（默认）时先遮住：标了 `private`、`local_only` 的内容（服务端随内容给 `level`）、账号名。显示 `Private · Show`，点一下只开这一块；顶栏 `Show private` 全开，关掉页面就恢复；`Always show on this device` 以后都不遮（记在这个浏览器里）。批准卡照 S-39。
- S-39 **普通批准卡直接显示对象、动作、金额、正文和附件名。** 答完以后，正文照 S-38 遮回去。凭证出站照 `act.md` §6.2。服务端只交付核准该次请求所需的安全信息，写明实际去向、动作、风险和仅限一次。标题、理由、全文、历史、手机通知（`connect.md` C-118）都不带凭证原文，也不能借“显示全部”取回。无法安全核对的请求直接拒绝。
- S-40 只有两样才问“确定吗”：删东西、放开总停（一放开，停着的活全都接着跑）。能撤回的（停、暂停、改设置、收回授权、停用包）点了就做，旁边留 10 秒 `Undo`。停用包会顺手收回它的授权（`base.md` B-108）：`pack disable` 的回复带着这几条的全文，`Undo` 发 `pack enable`，再一条条发 `grant add` 放回去。删包的那一问里就给两个钮：`Delete, keep its data`（默认）和 `Delete its data too`，后一个发的 `pack remove` 带 `purge`。
- S-41 键盘能走完全部操作；状态不只靠颜色，也有字。

**套用还是自己写**：`parts.js` 约 250 行。**怎么测**：正常 `private_text_masked_until_clicked`、`approval_target_always_visible`、`keyboard_only_approve`；出错 `every_error_has_a_button`；断电不涉及；不许误伤 `normal_content_not_masked`、`always_show_survives_reload`。

### 3.3 怎么测控制台 {#gateway-3-3}

- S-42 用 Playwright 的 Python 版：仓库里本来就有 Python 工具；Chromium、WebKit、Firefox 一条 `playwright install --with-deps` 装齐（https://playwright.dev/python/docs/browsers ）。
- S-43 起的是**真的 `openagent gateway`**（假页面测不出推送、登录），加假模型服务器、假时钟、预先放好的数据。不许 `sleep`，一律等元素出现。起服务、放数据的那一套在 `tests/ui/conftest.py`，由第一张界面卡（P15-S13）建，跑法是 `python3 -m pytest`。每条在 1280×800、390×844 各跑一遍。
- S-44 必走十二条：①链接登录；②发一句话、看流式、传图、停；③批准后任务接着跑，另一个标签页对同一条答 `no` 得到 `conflict`（答得一样算成功，`ledger.md` L-43）；④改了再批；⑤建岗位和团队、改预算、停用；⑥一句话建流程、发布、跑、看图、重试失败的一步；⑦建定时、试一次、停用；⑧总停再放开，长期授权还在；⑨断网 30 秒再连，不漏；⑩改坏设置被整份拒绝；⑪救援页修好再起来；⑫看、下载、对比交付物。每条各有自己的开场；另有一条只点页面，从空的主目录一直走到下载成品、总停，那才是 PT10。
- S-45 PR 动了 `ui`、`clients/js`、协议才跑，每晚全跑。Linux 上的 WebKit 不等于 Safari：发布前在真 Mac、真 iPhone 上手点一遍。

**套用还是自己写**：Playwright；测试约 900 行。

## 4 控制台每一页 {#gateway-4}

总览在最上，下面五个入口。共同的出错和断线见 S-34。

### 4.1 总览 {#gateway-4-1}

- 读：`ops status`、`task list`（在跑的、24 小时内没做成的）、`ask list {open}`、`cost get {day}`。
- 五个数：在跑、等你、没做成、今天一共花了多少（下面一行小字：没人看着的花了多少、上限多少，两样都是 `cost get` 的 `today`，`ledger.md` L-130）、健康；点进去是筛好的列表。下面三张表：在跑的（现在哪一步、多久、花了多少）；没做成的（**一句原因 + 一个按钮**）；等你的，当场能答。
- 能做：说一句话开工、停、重试。空：第一次用显示引导还差哪几步（第 8 节），每步一个名字、一个按钮（S-130）；以后显示 `Nothing is running.` 和输入框。

### 4.2 活动 {#gateway-4-2}

- S-46 总览里的一个标签：按时间列出开工、做完、发出了什么、谁批的、谁改了配置，来自 `events`，能筛。一行一句话，点开到时间线。空：`No activity yet.`

### 4.3 聊天和项目 {#gateway-4-3}

| 块 | 读 | 能做 |
|---|---|---|
| 会话列表 | `session list` | 新建、搜、改标题、删、导出、导入（S-194）。标题先用第一句话的前 80 个字符 |
| 对话 | 会话推送 | 发话、传文件、停；正在跑时选“现在告诉它 / 做完再说 / 停下先做这个”（M-95）；从任意一句分出一支接着聊，或撤掉自己的一句、改了重问（R-105，原来那条不动；它还在跑就先停下）；转到后台 |
| 回答里 | 同上 | 工具调用折成一行，点开看参数和输出；`memory` 回的 `Saved…` 那句不折，直接写在下面，旁边一个 `Undo`（`memory.md` N-114）；每句回答旁边有 `Not right`（`memory.md` N-87）；引用是脚注，点开看来源；附件、交付物能预览、下载 |
| 操作预览 | 待办的 `preview` | 就在对话里批、改、拒，和审批页同一张卡 |
| 浏览器画面 | S-168 | 看它正在看的那一页，接过来自己点（4.8） |
| 输入框旁 | `model list`、`project list` | 选项目、模型、思考强度、权限档，记不记、留不留（S-193），只管这次。没选项目的照 `runner.md` R-120，页面上写着是哪个 |
| 右边一栏 | `session sources` | 看这个对话用过哪些资料，点开原文，叫它别再用（S-195） |
| 项目 | `project list get`；对话、任务是 `session list`、`task list`，都带 `root` | 建、改；看目标、决定、事实、没定的事、历次对话和任务、交付物 |

- S-47 你停在底部才自动往下滚；思考过程默认折起；压缩那条的 `text`（S-19）当一行灰字显示，没有就什么都不显示。打开一个聊天时问一次 `memory noted`（`memory.md` N-108）：有就在输入框上面一条一行 `Noted last time: "…"`，旁边 `Keep` `Drop` `Always keep`，点了就收起那一行，发出下一句全收起。空：`What do you want done?` 加三个例子：启用的包各出一句（`base.md` B-115），不够三句用内置的补。
- S-193 **新开一个对话，记不记、留不留，当面能选。** 输入框旁多一个 `Memory`，默认 `On`：`Off` 就是 `--private`；`Temporary` 是临时对话（`base.md` 12.3）。只管这一个，不改设置。临时的那一页：标题写 `Temporary chat`，下面一行灰字 `Nothing here is remembered. It is deleted when you close it, when OpenAgent restarts, or after 24 quiet hours.`，两个按钮 `Keep this chat`、`Close and delete`。它不进左边的列表，网址里有它的编号，刷新、断线都接得回来；关掉以后，这一页显示 `session delete` 回的那一行。只是关掉标签页不算关：手一滑，说到一半的就没了。从一句话分出去的菜单里多一个 `Read-only copy`（`read_only`，R-105）。分出来的那份最上面一行灰字，是 `runner.md` R-221 那一句。
- S-194 **导入也能在网页上点。** 会话列表上面 `Import chats`：选一个文件，`POST /v1/files?for=import&name=<名字>` 边收边写进 `work/.import/<随机>/<名字>`，最多 2 GiB，要 `config` 那一项权限；回 `{path}`，页面接着发 `session import`，做完显示 B-313 那两行，`Go on with one` 换成打开列表、只看这个来路的。超了回 413 `this file is over 2 GiB; run: openagent session import <文件>`。导完就删那份上传的；断在中间剩下的，满一天由 `chats::due`（`runner.md` R-220）删。打开一个导入的：最上面 `Imported from ChatGPT. It stays as it was.`，发送按钮点不了，旁边 `Go on in a copy` 发 `session fork`，当场就能接着聊。理由：从网站上导出来的是一个 `.zip`，多数人不会为它开终端。
- S-195 **右边一栏：这个对话用过哪些资料。** 读 `session sources`，每轮停稳取一次；一条一行：种类、标题、级别、什么时候、几次。点一条，对话滚到头一次读到它的地方，展开当时读到的原文；网页另有原网址。`Stop using here` 先问一次（会抹掉原文），再发 `session drop`；挡住的排在最后，按钮换成 `Use again`。最后一行照实写命令可能还读过别的。空：`This chat has not read anything yet.` 理由：它说错了，先要看它读了什么；一份材料给错了，不该为它重开一个对话。

### 4.4 agent 和团队 {#gateway-4-4}

| 块 | 读 | 能做 |
|---|---|---|
| 岗位 | `agent list get` | 建、改、复制、暂停、停用、归档、退回旧版、换成另一个；看它在做什么、今天花了多少、最近 20 次做成几次（`team.md` A-98 那一行，原样印） |
| 改岗位 | 同上 | 填表：干什么、哪个角色和模型、哪些工具、哪些目录、日上限、上级、能派给谁；下面实时给 `agent test` 的结果：能 / 要问 / 不能 |
| 团队 | `team list get` | 建、改、停用；用任务图那套画出上下级 |
| 委托关系 | `task list` | 最近 7 天谁派给谁、做成几次、花了多少；转交、取消 |
| 提议 | `ask list` | agent 提的新岗位：看差异，批、改、拒 |

- 保存带看到的版本，过时了显示两边差异让你选。空：`openagent starts helpers by itself. Add one here if you want it to stay.`

### 4.5 流程和运行 {#gateway-4-5}

五个标签：看板、运行、流程、定时、交付物。

| 块 | 读 | 能做 |
|---|---|---|
| 看板 | `agent board` | 七列照 `team.md`；按项目、团队、岗位筛；`You` 那列当场能答，一张卡是一件等你的事（顶栏数的是正在跑的任务，两个数不必相等）。状态是跑出来的，不能拖；先记着、开工、先做、等谁，点按钮（S-176） |
| 运行 | `task get`、推送 | 任务图；点一步看模型、第几次、花费、输入输出、验收、在等什么，和排队、等你、真在跑各多久（第 9.1 节）、谁批的；在跑的 agent 步骤点 `Watch`，看它的实时对话和工具调用（只看，S-19），开着网页的多一块浏览器画面（4.8）；暂停、接着跑、取消；给它带句话 |
| 没做成的一步（在“运行”里） | 同上、`ops trace` | 重试、换模型重试、改这一步的要求再跑（`task patch`）、跳过、手工给个结果（`task release`；做成了的也能改，下游按新值重算，F-47）、看时间线 |
| 流程 | `flow list get` | S-48、S-49；发布、暂停（`disable`）、启用、退回旧版、看版本差异、导入导出、立即跑（按 `inputs` 出表单） |
| 定时 | `trigger list get` | 每多久、几点、cron、事件、Webhook；看后面五次、过去 50 次和没跑的原因；试一次、启停、删。Webhook 给地址，密钥遮着 |
| 正在等的（在“定时”里） | `trigger list {waits}` | 等什么、等到几点；手工说“已经来了”或取消 |
| 交付物 | `artifact list get diff`、`task get` 的 `reach` | 预览、下载、对比两版、标长期留、删；共享给岗位、团队（会话也能直接共享它看得到的，不用你点）；看送到哪一步了，再送一次、改送别处（S-196）；每份结果旁边有 `Not right`（`memory.md` N-87） |

- S-176 **看板能管还没开工的活**，按钮都是现成的命令，不另存一份清单。`Planned` 那列顶上一个输入框，敲一句回车，就是 `task submit {hold: true}`（`runner.md` R-198），连着敲 20 句就是 20 张卡；卡上三个按钮：`Start` 发 `task resume`，`Do next` 发 `task first`（R-167），`Wait for…` 选一个或几个任务，发 `task after`（R-199）。`Queued` 的卡也有后两个。在等别的任务的，卡上写 `after r12 collect prices`，点它跳过去。按钮按服务端给的显示（S-32）。理由：看板原来只看得见已经开跑的；想先记下来、排先后、过两天再做，只能另找一份清单。
- S-196 **每份东西一条六格的进度**：做出来、验过、交出去、对方收下、送到、确认，走到哪一格亮到哪一格；第六格下面照 `task show` 那句写是谁：送给你的，你点了收到，是 `you answered 08:05`；发给别人的，对方答应了，是 `confirmed by the other side 09:00`；没送成的第三格是红的，说不清的是黄的，写原因。用 `task get` 的 `reach`（`runner.md` R-227），页面自己不推；手机上、对话里交的任务也一样。这家从不报送达的，“送到”那一格是灰的，写 `Telegram never reports delivery`，不画成没送到，也不画成在等。没送成、说不清的旁边一个 `Send again`，别的在“更多”里；`Send to…` 列配过对的地方；发的都是 `task resend`（`connect.md` C-222），按钮上写 `Nothing is redone`。运行页顶上、交付物页每一行都是同一个件（`parts.js`）。理由：只写一个 `done`，你要去翻手机才知道收没收到。
- S-48 **建和改流程有三条路**：①说一句话，agent 出草稿；②改文字（左边原文，右边图，停手 500 毫秒调 `flow check`，照 `at` 里写的步骤和键标在那一行）；③从一次做成的任务存成流程。出来的都是草稿，看过差异才发布。
- S-49 发布前显示：问题、样本结果、大约花多少、`flow try` 的预览。样本没过也能发。
- S-50 图：展开的一批（`map`）收成一个节点 `12 / 40 done`；超过 300 个节点先给列表。列表里功能不少。
- 空：运行页 `Nothing is running.`；流程页给三个样板（取自模板库，`auto.md` W-92）；定时页 `Nothing scheduled. Try: every weekday at 8, summarize my inbox.`

### 4.6 审批 {#gateway-4-6}

| 块 | 读 | 能做 |
|---|---|---|
| 等你的 | `ask list {open}` | 批（P-97 给的每一种）、改了再批、带话拒绝、答问题（要填几个值的，照 `ask get` 回答里的 `form` 一个字段一个输入框，和流程的 `inputs` 同一个件；命令行 `--set` 用的是同一份（L-125），网页不自己去翻图）、遮着填密钥、加预算 |
| 答过的 | `ask list`，状态取 `answered applied void expired` | 谁、从哪、何时答的；用上了没有；作废、过期的写原因 |
| 给过的授权 | `grant list` | 收回；备份带回来的逐条或一次打开；看最近一次用在哪 |
| 外部动作 | `action list` | 看做成没有、回执；不明的点“做成了 / 没做成 / 不管了”（查本来就自动做，不用按钮；还在自动查的，结果那一栏写 `checking, next look 14:15`，时刻是这一行的 `next_ms`）；撤销按钮只在这一行的 `can_undo` 是真时有（L-71），过了时限就没有 |

- S-51 凭证项按 `ledger.md` 第 14 节的单卡核阅执行，禁止批量拆单取票、预取、离线排队、自动重送和缓存核阅响应。普通待办写明任务、目录、对象、动作、理由和外来来源。写文件给差异，发消息给正文，付款给金额，认不出金额的写 `act.md` P-104 那一句。外部服务问你的（种类 `server`，L-126）正文原样放，网址写全，不自动打开。同一批能一起批，只能选 `once`。凭证出站单列，按 S-39 展示，只有 `once` 和 `reject`。服务端也拒绝批量选择、编辑后沿用和扩大授权。
- 空：`Nothing needs you.` 答的时候任务没了：显示 `void` 的原因。

### 4.7 用量和设置 {#gateway-4-7}

| 标签 | 读 | 能做 |
|---|---|---|
| 用量 | `cost get`、`ops status`、`ops trace` | 按天、模型、岗位、步骤看钱和 token；下面是运行报告（9.3 节）；名额用了几个（`slots`，S-161）、谁在限流到几点；改每个任务和每天（只管没人看着的）的上限 |
| 模型 | `model list stats check` | 加供应商（遮着填密钥，当场真调一次）、选默认、试通不通 |
| 工具和包 | `pack list` | 启用（先看它要什么权限）、停用、固定版本、退回、删（问一次：数据留不留，S-40）；**贴一个网址就装**（先看从哪来、里面写了什么，`base.md` B-237）；缺的程序点一下装（B-241）；有没有新版，点了才查 |
| 权限和隔离 | `ops config`、`ops doctor` | 选三档；看这台机器有哪种隔离、缺什么；按目录定规则；要不要先遮私人内容；登录过的浏览器，撤掉哪个（S-124） |
| 连接和渠道 | `conn list`、`channel list` | 连接：加、登录、试、断开；这个程序里有、还没接的聊天平台列出名字和要敲的命令（`openagent channel add telegram`，C-146）；贴登录后的网址（C-23，给别处的机器登录用）；配对手机；等着配对的，点同意或拒绝；看每个来源最近一次成功。连进来的设备（`[node]` 那种连接）单独一组：在不在线、上次几点断的、点过头的有哪几样；撤掉（先问一次，`conn delete`）；没点头的一样，改主意放开（`conn allow`）；配一台，给出那台要敲的整行（`conn pair`，`connect.md` C-187） |
| 记忆和资料 | `find look open status folder_list`、`memory list learned` | 查、改、忘、导出；还没答的偏好（`memory.md` N-108）排最前，各带 `Keep` `Drop` `Always keep`；看哪次回答用了它；加减资料文件夹，看读到哪了；检索的小模型在不在，不在就给 `Download the search model (124 MB)` 按钮；收着的错例和等你点头的改法 |
| 机器 | `conn list {remote}` | 在不在线、版本、在跑什么；打开它的控制台（S-28） |
| 健康 | `ops doctor status` | 十二项、修复预览、诊断包；各占多少地方（S-135）；上次备份、现在备份；版本和怎么升级；开机服务装了没有 |

- S-91 改设置走 `ops config { get, set, undo }`，里面就是 `setup::{set, undo}`：先整份读一遍，有问题不写，改前留备份，写完记一条 `ops:config`（哪个键、从什么到什么、谁改的），活动页读它。会话发来的归哪一档，见约定第 7 节；改设置的那条待办写明哪个键、从什么改成什么，点一下就改。页面只放常用的二十来个键，别的显示原文和文件位置。存一把密钥、加一个供应商没有别的命令，走 `ops setup { step: "secret", set: {name, value} }` 和 `{ step: "model", set: {provider, value} }`（`ops/setup.rs`，后一个和引导第 1 步是同一个函数，也真问一句；只有你能发，约定第 7 节）：值先交给 `Vault::set`，再办别的；去重只记摘要，日志只写步骤名。
- `Check for updates` 是一个链接，点了在新页打开发布页，旁边写着现在的版本；我们自己不联网去问。空：每个标签一句“这是干什么的”和“添加”。

**为什么**：对话 1 列的 15 页都在这五个入口里。没做拖线连图：说话、改文字、看图已经能建能改，拖拽要多一个大库。
**现有代码**：没有。**怎么测**：S-44；每页另有 `<页>_empty`、`<页>_error`、`<页>_phone_width`；`pending_pairing_approved_from_page`；断电 `reload_mid_action_applies_once`；不许误伤 `approve_all_in_batch_once`、`session_can_read_status_and_doctor`、`session_clean_becomes_one_click`。

### 4.8 浏览器画面 {#gateway-4-8}

**做完是什么样**：agent 开着网页时，你在控制台看得到它那一页，随时能接过来自己点、自己登录，再还给它。

**怎么做**

- S-168 `POST /v1/sessions/<编号>/browser`，正文是 `{"op":"look"}`、`{"op":"take"}`、`{"op":"input","hold":"…","events":[{"t":"down","x":12,"y":30},{"t":"text","text":"…"}]}`、`{"op":"give","hold":"…"}` 四种，走 `Control::browser` → `browser::screen`（`tools.md` T-139、T-140，`t` 就是 `Touch` 各样的小写名字）。回 `{holder, hold?, url, tabs, tab, width, height, dialog?, jpeg?}`，`holder` 是 `closed agent you window`，`jpeg` 是 base64。
  - 鉴权照 S-22，用同一个令牌，不另开端口；渠道的令牌 403；令牌按 `can` 收窄的，`look` 要 `see`，另三种要 `approve`：接过去就能付款，和批准一样重。
  - **不走 `/v1/cmd`**：那边会把命令记进 `requests`，你打的密码就留下了。这一条路的正文不进库、不进日志、不进诊断包，只记状态码；断线不自动重发 `input`，免得一个字打两遍。
  - 会话没开着、或者没开浏览器：`holder` 是 `closed`，不为看一眼去开它。在没接进 Gateway 的终端里开着（S-20）：409，用 S-20 那句。`hold` 作废了：409 `taken over from another window`。Gateway 重启：浏览器跟着没了，`hold` 全部作废，页面回到 `closed`。
- S-169 页面上（`ui/browser.js`，聊天页和 `Watch` 共用）平时只有一行 `Browser · shop.test · Show`，点开才取画面。理由：画面里多半是你登录后的内容，也省流量。
  - 点开以后，收到一张、过 500 毫秒再要下一张；页面藏起来就停。拿着时每 50 毫秒把攒下的键鼠发一次，回来的就是新画面。`Take control` 点了，画面外多一圈颜色，写 `You have the browser. The agent is waiting.`，按钮变成 `Give it back`。
  - 焦点在画面里才发键盘；输入法选好了字再发一次（`compositionend`），粘贴当一段字发；手机上点、拖、弹键盘都认。画面按宽度缩放，坐标按比例换回去。标签排在上面，点了就换；网页弹窗的字和 `OK`、`Cancel` 显示在画面下面。
  - 还回去以后，会话停着、又没有在等你回答的问题，替你发一句 `I gave the browser back.`，它就接着做；有问题等着的由你答。
  - `closed` 显示 `The browser is not open.`；`window` 显示 `The browser is open in a window on the computer that runs openagent.`。
  - 一个会话一块画面；不做几个人同看，不录像。

**套用还是自己写**：自己写，接口约 120 行、页面约 250 行。**怎么测**（`http_browser.rs`、`tests/ui/test_browser.py`）：正常 `you_sign_in_on_the_page_and_it_goes_on`、`clicks_land_where_you_see_them`；出错 `typed_text_is_not_in_requests_or_logs`、`channel_token_cannot_see_the_browser`；断电 `gateway_restart_voids_the_hold`；不许误伤 `picture_stays_folded_until_you_ask`、`open_question_is_still_yours_to_answer`。

## 5 开机服务 {#gateway-5}

**做完是什么样**：一条命令装上，重启电脑、程序崩了都接着跑；一条命令拆掉，数据留不留你选。

**怎么做**：`service install | start | stop | restart | status | uninstall [--purge]`，都不要管理员权限。

| | Linux | macOS | Windows |
|---|---|---|---|
| 放哪 | `~/.config/systemd/user/openagent.service` | `~/Library/LaunchAgents/dev.openagent.gateway.plist` | 任务计划 `openagent-<账号>`（任务名全机只能有一个，不带账号，这台电脑上第二个人就装不上），交给它的那份文件留在 `~/AppData/Local/openagent/openagent.xml` |
| 装 | `systemctl --user enable --now`，再 `loginctl enable-linger` | `launchctl bootstrap gui/<uid>` | `schtasks /create /xml` |
| 别让系统自己掐它 | `OOMPolicy=continue`：一条命令吃光内存，只死那条命令 | `ProcessType` 是 `Interactive`：不然系统给后台服务限 CPU 和磁盘，编译一起变慢 | `ExecutionTimeLimit` `PT0S`、`DisallowStartIfOnBatteries` `false`、`StopIfGoingOnBatteries` `false`、`Priority` `5`：四项都要写，默认是 72 小时停掉、用电池不起、优先级排后台 |
| 崩了 | `Restart=on-failure`、`RestartSec=5`、`StartLimitIntervalSec=0` | `KeepAlive {SuccessfulExit=false}` | 登录时起；另加每 5 分钟起一次，已在跑就不起（`IgnoreNew`） |
| 停 | `KillMode=mixed`、`TimeoutStopSec=60` | `bootout`、`ExitTimeOut=60` | 先停用这条计划（不然 5 分钟后又起来），再 `ops shutdown`，60 秒没退就 `/end` |
| 没人登录时 | 开了 linger 就能跑 | 不能，装完打印 `Runs while you are logged in. If you log out, scheduled work waits and catches up at your next login.` | 不能，装完打印 `Runs while you are logged in. If you log out, scheduled work waits and catches up at your next login.` |

```rust
// agent-runner/src/ops/os_service.rs
pub struct Place { pub kind: Kind /* Linux Mac Windows */, pub home: PathBuf, pub exe: PathBuf, pub path: String, pub user: String, pub data: Option<PathBuf> /* OPEN_AGENT_HOME 换过才有，S-52 */ }
pub fn place() -> Place;  pub fn sh(args: &[String]) -> io::Result<Output>;  // 这台机器；系统命令都从 sh 出去
pub async fn read_dir(d: &Path) -> io::Result<()>;  pub async fn dial(addr: &str) -> io::Result<()>;  // S-57
pub enum What { Gateway, Node }                                    // Node 是 `--node` 那一份（S-190），第 3 批 P15-C45 填，以前答 not built yet
pub async fn install(what: What, dir: &Path, t: &Talk) -> Result<(), String>;  // start stop uninstall 同样；Talk { ask, say }
pub fn installed() -> bool;  pub fn restart() -> Result<(), String>;
```

- S-52 安装：①把当前终端的 `PATH` 写进去（系统给的找不到 `node`、`git`）；Windows 的计划任务里没有放环境变量的地方（只有 `Command`、`Arguments`、`WorkingDirectory`，[出处](https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-exectype-complextype)），写成隐藏参数 `--path <…>`，`gateway` 一进来先设上；数据目录换过地方的（终端里设着 `OPEN_AGENT_HOME`）一起写进去，Linux、macOS 是环境变量，Windows 是隐藏参数 `--home <…>`，没换的不写：不然服务起来读的是 `~/.open-agent`，这边在另一个目录里等 `ready`，等不到；②配置要的密钥只在环境变量里的，问一句 `Save 2 keys so the service can use them after a restart? [Y/n]`，存进 `secrets/`，**不写进单元文件**；③有在跑的就让它换班（S-6）；④等 `/health` 到 `ready`。新进程退出了，或者 `state` 是 `rescue`，才算没成：打印日志最后 20 行，撤掉刚装的。还在 `starting` 就一直等，每 10 秒打印 `doing`，满 5 分钟照 S-133 多说一句：库大时备份加迁移会超过一分钟。
- S-170 **终端里靠代理上网的，服务也要能上网。** `service install` 和引导第 1 步都先看当前终端的 `HTTPS_PROXY`、`ALL_PROXY`、`HTTP_PROXY`（大小写都认，取第一个有值的），配置里没写 `[net] proxy`（`base.md` B-293）就问一句 `This terminal reaches the internet through http://127.0.0.1:7890. Use it for openagent too? [Y/n]`，回车存进 `config.toml`；`NO_PROXY` 里的主机一起存进 `except`。网址里带账号密码的，整条存进 `secrets/proxy`，配置里只有 `{ secret = "proxy" }`，屏幕上印成 `http://***@host:port`。`--yes` 当作回车。答 `n` 照样往下装，打印 `openagent will connect directly.`。没有代理变量、配置已经写了，一句都不问。**服务文件里不写代理**：改一个键就生效，不用重装服务。先存配置再登记服务；断在中间，配置已经在，再敲一次不再问。理由：服务文件只带 `PATH`，终端里试通了，装成服务以后模型、手机、远程 MCP 全连不上，又没有地方能填。
- S-53 `linger` 开不了：照样装好，打印 `Works while you are logged in. To keep it running after logout: sudo loginctl enable-linger <用户>`。没有用户级 systemd（容器、老 WSL）：不装，打印 `This system has no user services (systemd --user). Run it in the foreground instead: openagent gateway`。
- S-54 `service stop` 在 `boots.json` 里写一笔 `"stopped_ms"`（S-172 看它），`service start`、`service install` 去掉。退出码 0 = 有意停的，不再拉起。连着崩由我们自己数（S-73），不靠系统的次数上限：到顶以后就悄悄不起了。Windows 上 `service start` 先把停的时候停用过的计划重新启用，再起：不然崩了没人拉。
- S-55 `status`：装没装、在不在跑、起了多久、24 小时内重启几次、没登录时还跑不跑。`service::installed()` 给 W-54、S-172 用，只看家目录里装的时候留下的那份文件在不在，不去问系统；那份文件里写着的数据目录（没写就是 `~/.open-agent`）不是这次用的那个，也答假：服务带的是别处那份，在这边没跑不是毛病。理由：Windows 的任务名是全机的（“Each task on the system must have a unique name”，https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks-create ），问系统会把别的账号、同一台机器上正在跑的测试装的也算成自己的，平白多打 S-172 那一行；而且起一次 `schtasks` 比看一个文件慢得多，每条要用 Gateway 的命令都可能要问。
- S-56 `uninstall`：停、拆、留数据，打印在哪、多大。没装过服务的也算正常（只跑过 `openagent gateway`、对话里自己拉起来过的人，一样要删得干净）：正开着的 Gateway 照样停，多打一行 `No openagent service was installed.`，别的照做，退出码 0。`--purge` 另外删 `~/.open-agent`：先列出会丢什么，要你打 `delete`（脚本里加 `--yes`）。第 4 批起，点头以后、删以前先断干净：登录过的连接照 `connect.md` C-27 逐个退出，一家最多等 5 秒，撤不掉的不拦；再发 `channel unpair --all`，配过对的设备逐台断开（`connect.md` C-189），没连着的打一行 `also run on nas: openagent node leave`；这台自己在当设备的，先 `openagent node leave`；Gateway 起不来，这几样跳过。装着服务的，断干净了才停它、拆它：先停的话，还得另拉一个起来才退得出去。删完，还没撤掉的一家一行：`still signed in at: <网址>`（网址照 C-27 挑）。断在中间，目录还在，再敲一次接着做。理由：令牌跟着目录一删，以后想撤也没有东西可撤，对方那边却还认。项目里的文件不动。
- S-57 macOS：后台进程第一次读桌面、文稿、下载会卡住等授权，又没有窗口可点。安装和你敲 `doctor` 时各试读一次，由 Gateway 读：命令行发 `ops doctor {only: ["process"], full: true}`，试读、试连的结果放在 `process` 那项里带回来（没有 Gateway 就不试），几处一起试，3 秒没回，或者回了没权限的错误，就写 `openagent cannot read ~/Desktop in the background. Open System Settings > Privacy & Security > Files and Folders, and allow openagent.`（目录照实际的写）。**局域网也要单独授权**：配置里远程机器、模型的地址在局域网的（`10.` `172.16.` 到 `172.31.` `192.168.` `169.254.` `fd` 开头，和 `.local`），由 Gateway 真连一次，3 秒；它连不上、命令行里连得上，才写 `openagent cannot reach 192.168.1.9 in the background. Open System Settings > Privacy & Security > Local Network, and allow openagent.`；两边都连不上是那台机器没开，不提这句。你敲的 `doctor` 才查，每 5 分钟那次不查。

**为什么**：开了 `linger`，没登录也跑（https://github.com/systemd/systemd/blob/main/man/loginctl.xml ）。Windows 加“每 5 分钟”，因为 “Task Scheduler does not restart a Gateway that exits with an error”（https://github.com/openclaw/openclaw/blob/main/docs/platforms/windows.md ）。没用 `service-manager`：多 28 个包。没做 Windows 系统服务：要管理员。上面那几样默认值的出处：Windows “By default, a task will be stopped 72 hours after it starts to run.”（https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-executiontimelimit ）；Linux 默认 `stop`，整个服务一起停（https://man7.org/linux/man-pages/man5/systemd.service.5.html ）；macOS `man launchd.plist`：“If left unspecified, the system will apply light resource limits to the job”；局域网：“The exception for `launchd` daemons doesn't apply to `launchd` agents.”（https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy ）。
**现有代码**：没有。**套用还是自己写**：只调系统自带命令，约 350 行。
**怎么测**：三个系统的文件各比一份样本（`service_files.rs`）；CI 上真装真拆（`os_service.rs`）：正常 `stop_stays_stopped`；出错 `no_systemd_says_what_to_do`；断电 `kill_9_then_tasks_resume`；不许误伤 `uninstall_keeps_data`、`install_twice_is_fine`、`unreachable_everywhere_is_not_a_permission`。

## 6 体检 {#gateway-6}

**做完是什么样**：五秒说清哪样坏了、影响什么、怎么修；出事先来找你。

### 6.1 十二项 {#gateway-6-1}

```rust
pub struct Item { pub id: String, pub level: Level /* ok warn fail off */, pub what: String, pub hint: Option<String>, pub fix: Option<Fix>, pub stops: Vec<String> }
pub async fn doctor(dirs: &Dirs, core: Option<&Core>, ask: &DoctorAsk) -> Vec<Item>;  // DoctorAsk { probe, full, only }；Fix { id, does, undo }
pub async fn bundle(dirs: &Dirs, core: Option<&Core>, with_log: Option<&RunId>) -> Result<Vec<u8>, ApiError>;  // S-63
async fn doctor_with(parts: &Parts, dirs: &Dirs, core: Option<&Core>, ask: &DoctorAsk) -> Vec<Item>;  // doctor 里面就是它，测试给自己的几行
// doctor.rs 里每项一个同名的 async fn process(dirs: &Dirs, core: Option<&Core>, ask: &DoctorAsk) -> Item，在 parts.rs 的 health 表里包成 Check（S-182）。ops/watch.rs：pub async fn watch(core: Core)，S-64。另有 quick_check(db: &Path) -> Result<(), String>，包一层 seam!
pub async fn list(dirs: &Dirs, core: Option<&Core>) -> Vec<Fix>;  pub async fn apply(dirs: &Dirs, core: Option<&Core>, id: &str) -> Result<(), String>;  // fix.rs，S-61
```

| 项 | 看什么（不联网、不花钱） | `--probe` 再做 | 坏了只停什么（S-66） |
|---|---|---|---|
| `process` | 在不在跑、版本和磁盘上的程序一样吗、重启几次；能同时打开几个文件（S-131） | — | 后台 |
| `ready` | `Ready` 了吗；调度循环上一圈在 180 秒内（`Core.last_pass`；没活时它最多睡 60 秒，R-40） | 真跑一个任务（S-62） | 后台 |
| `models` | 密钥在不在、快到期没有、在不在限流 | 每个条目 `model check --deep`：列一次模型，再真问 1 个 token | 用它的步骤 |
| `tools` | 启用的包缺哪些程序：缺 `[needs] bins` 里的是 `fail`；缺 `install`、`[[needs.get]]` 里的是 `warn`，写 `tools.md` T-42 那句，`stops` 是空的；后台正在备的写 `getting ready`，算 `ok`；你的钩子在隔离外跑、又会加载项目里的文件的多一行（`base.md` B-140），不算坏 | 每个包跑 `openagent pack check <包> --run`（B-100） | 缺 `bins` 的那个包 |
| `mcp` | 每个服务上次连上是什么时候；没写死版本的、明文写着钥匙的、在项目里写了 `env = "local"` 的各多一行（`connect.md` C-156、`base.md` B-274、`box.md` E-201），不算坏 | 列一次工具 | 那个服务 |
| `channels` | 每个渠道两半：`can send`、`can receive`，各带上次成的时刻（S-173）；没有桌面又没接渠道的 `warn`：`no way to reach you: connect a channel, or open the console` | 发一条 `openagent check` 给你，等回执 | 那个渠道 |
| `schedule` | 24 小时内漏了几次、为什么；时钟跳没跳；`trigger::full` 列出的任务 `warn`：`task r1 has received 1000 callbacks; new ones get 429` | — | — |
| `storage` | 剩余空间、权限、上次好的备份和它验过没有；你敲的 `doctor` 另跑一遍 `quick_check` | — | 按第 10 节 |
| `isolation` | `env::probe(&BoxConfig)`：`local` `sandbox` `container` 三档各一行，能不能用、缺什么、一条装的命令，它的 `note` 原样打印；配置用不上的那档不能用，不算坏；Windows 本来就没有 `sandbox`，只是 `warn`（S-60）；锁着的 ssh 私钥；`copy_dirs` 用不用得上（S-136）；`sandbox` 限不住内存、CPU 的，多一行说缺什么、怎么补（`box.md` E-192），不算坏；命令读得到哪些登录、是不是云主机，各多一行（E-203） | 真跑一条命令，确认看不到 `gateway.token` | 要它的档位 |
| `queue` | 排着几个、最久多久、为什么；有没有哪一步停着、又说不出在等什么（S-177） | — | — |
| `budget` | 今天用了几成、有没有不知道价的模型 | — | 要花钱的步骤 |
| `delivery` | 没送出去的通知、没人收的交付物、不明的外部动作 | — | — |

- S-182 **体检也是一张表。** `parts.rs` 的 `health`（`runner.md` R-204）每行是 `(项名, Check)`，`Check` 只有一种写法，返回 `BoxFuture<'a, Item>`，`doctor_with` 给每行各包一个 3 秒的 `tokio::time::timeout`；要读盘、起程序的那几行自己放进 `spawn_blocking`：当场返回 `Item` 的普通函数一卡住就停不下来，还占着跑它的线程。没有 `core` 时用 `ALL`。第 1 批十二行在 `ops/doctor.rs`；后来的卡把自己那一点看法写在自己的文件里，用同一个项名再加一行：`process` 加试读、试连（`ops/os_service.rs`，P15-S06），`models` 加检索模型在不在（`find/model.rs`，P15-K10），`storage` 加备份（`ops/backup.rs`，P15-S24），`schedule` 加漏了几次、收满了（`ops/schedule.rs`，P15-S11），`mcp` `tools` `channels` `models` 加联网的那几格（`ops/watch.rs`，P15-S34）。
  - 同名的几行合成一项：`level` 取最坏的，从轻到重 `off ok warn fail`；`what` 一行接一行，空的不接；`hint`、`fix` 取最坏那一行的；`stops` 合起来。每行各算 3 秒，超了只是它自己写 `did not answer in 3 seconds`。**自己说得出是哪样没回的，先让它说**：`process` 的试读、试连（S-57），`isolation` 的几种环境（`box.md` 第 13 节），里头各自数 3 秒，外面这一层给这两项 4 秒，只兜住没想到的卡法，超了写 `did not answer in 4 seconds`。理由：两条线一样长，看到的是“去哪儿点一下”还是一句没回话，就全凭运气。十二项按表里第一次出现的次序出，项名不在十二个里的，测试红。
  - 不写库，断电没有要补的。理由：每多看一眼都来改 `ops/doctor.rs`，六张卡排一条队；写在自己那边，谁的东西谁说坏没坏。

- S-60 **边查边印**：你敲的 `openagent doctor` 给十二项各发一条 `ops doctor {only}`（没有 Gateway 就在自己进程里跑同一个函数，`core` 给空：不抢锁、不建库、不迁移；`storage` 自己开一个只读连接看，打不开就是 `fail`；别的要库才知道的记 `off`。救援里没有 `Core`，也这样跑），回来一项印一项；只剩慢的，先印 `still checking: tools, storage`，回来了再补。`--json` 等齐了按表的次序出。前面照旧先跑一期那几项。每项最多 3 秒（`process`、`isolation` 是 4 秒，S-182），超了记 `warn`：`did not answer in <几> seconds`，写它自己那个秒数。`quick_check` 单算：只在 `full`（你敲 `openagent doctor`）时跑，最多 60 秒，没跑完写 `not finished`，**不算 `warn`**，用自己的只读连接，不挡写库。理由：它的时间和库的大小成正比，库过 1 GB 后每 5 分钟跑一次是白读；每天备份时本来就验一遍（R-10）。没装服务的，Gateway 没在跑**不算毛病**，要它才能看的记 `off`；装了服务的照 S-172。只有 `fail` 才退出码 1。`stops` 里的名字照 `off.toml` 的写法：`model:<名>` `pack:<名>` `mcp:<名>` `channel:<名>` `env:<名>`。
  - **没有隔离，装得了没装才算坏。** 默认那档要的 `sandbox` 用不了：缺的是装得上的（Linux 没有 `bwrap`、被系统拦了），`isolation` 是 `fail`，照 `box.md` 第 13 节那张表给装法；这个系统上本来就没有的（Windows，就是表里 `Windows has no built-in sandbox …` 那一行），是 `warn`，那句话后面接 `; commands will ask first`，`stops` 是空的。你自己明写了 `env = "sandbox"` 的照旧是 `fail`：对话真的开不起来。理由：Windows 上人人都这样，天天报坏，真坏了的那一行就没人看了。
- S-172 **装了服务、它却没在跑，要说出来。** `service::installed()` 是真、`gateway.json` 的 `pid` 又不在（或者活着的是命令临时拉起的那个，`auto` 是真）时，`process` 这样记：`boots.json` 有 `stopped_ms`（你自己 `service stop` 的）→ `warn`，`you stopped the openagent service 3 days ago; scheduled work is not running. Start it: openagent service start`；没有 → `fail`，`the openagent service is installed but has not been running for 21 days (last seen 2026-12-01 03:12); scheduled work is not happening. Start it: openagent service start`。时刻取 `boots.json` 最后一条的 `started_ms + alive_ms`，一条都没有就写 `has never run`。别的要它才能看的仍记 `off`。对话开头、任何要用 Gateway 的命令，碰到 `fail` 的那种，先在标准错误里打一行同样的话，再照常办（该临时拉起的照旧拉起）；`warn` 的那种不打。理由：平时负责来告诉你的正是没在跑的那个进程，它自己说不了；三周没有日报，体检却一片正常。
- S-177 **停着又说不出在等什么，算坏。** `queue` 另看每个 `active` 的任务，下面两种是 `fail`：
  - 一步是 `waiting`，状态里有等待的编号，`waits` 里却没有它 `open` 的那一行；
  - 一步是 `held`，`asks` 里没有它 `open`、`answered` 的（路径是它，或者键以 `lack:` 开头、`body.steps` 里有它），`actions` 里也没有它还会再查的（`next_ms` 不空）。

  `what` 是 `step quote of task r12 is stopped, but nothing is set to wake it`，`hint` 是 `openagent task retry r12/quote`（对这一步发 `release{Retry}`，`flow.md` 5.2 这两个阶段都收）；几步都这样的写前 3 步，再写 `and 2 more`。`stops` 是空的，别的照跑；告诉你照 S-64。
  - 别的阶段不看：该开工、该接上的，调度循环每 10 分钟自己会补（`runner.md` R-40）；循环停了归 `ready`。最后一条事件不满 1 分钟的任务这一次也不看：待办要到下一圈才建。
  - 在写线程上看，一次 200 个任务：状态是它内存里现成的那份（`Tx::state`），和两张表是同一刻的。不写库，不按门铃；没有 `core` 时是 `off`。
  - 理由：断电、恢复备份、我们自己的毛病，都可能留下一步没人叫得醒。核账第 9 条查的就是它，可核账只在测试里跑；你碰上了，只能过几天自己发现它没动。
- S-136 `isolation` 多打印三样，都不算坏、不改退出码：`env::ssh_agent` 的 `locked` 不空，每把一行 `run: SSH_AUTH_SOCK=<socket> ssh-add <私钥>`；配置写了 `[env] copy_dirs` 而 `workspace::can_clone(<数据目录>/work)` 是假，`copy_dirs is set but this disk cannot clone files; copies start without them`；探测的 `note`。
- S-61 `--fix` 先列要做什么、怎么退，你点头才动（`--yes` 免问）。只有这些：收紧文件权限、死掉的 `gateway.json` 把 `pid` 写成 0（端口留着，书签和登录才还能用，S-3）、清临时文件、清残留的隔离环境、重建会话索引、重装服务文件、配置退回上一份好的（最后这样 P15-S36 加）。**不删你的东西，不放宽任何权限。**
- S-62 `--probe` 先说大约花多少（不到 1 美分）。最后真跑一个 `kind = test` 的任务：在临时目录写一个文件并验收，打印五段用时，做完删掉。
- S-63 `--bundle [文件]`：写一个 JSON 文本，**只收名单上的字段**：版本、系统、十二项、配置的键名（值只留布尔和数字）、最近 500 行日志、最近 20 个任务的事件种类、失败种类和用时（只有编号，没有标题）；`--with-log <任务>` 才带上它的原始日志（先过密钥遮盖），写之前先给你看。家目录写成 `~`，主机名、邮箱、项目名换成代号。默认没有对话、提示词、文件内容。结尾打印 `Nothing was sent.`
- S-173 **能不能发、能不能收分开记，分开说。** 每个渠道在内存里记四样：`out_ok_ms` `out_err` `in_ok_ms` `in_err`，就是 `channel/run.rs` 的 `run::health`，只有这一处：收的两格由 `Inbox::heard` 写（适配器每次取完、每次心跳说一声），发的两格由 `outbox::round` 每次发完写；体检只读它，不联网。**能收** = 两分钟内取成过一次（Telegram 长轮询取回空的也算），或长连接的心跳还在。取不成的时候：不满 5 分钟是 `warn`；满 5 分钟是 `fail`，写 `telegram: can send (last 09:05); cannot receive since 09:00: HTTP 500. Replies on your phone are not read. Check the network or [net] proxy, then: openagent channel test telegram`。只坏了收的那半，`stops` 是空的，发照常，不进 C-85 的冷却。满 5 分钟当场告诉你一次，好了再说一次，都用 `channel::tell`，键是 `channel:<名>:receive:<坏的那一刻>`；S-64 说 `channels` 这一项时用同一个键，所以只有一条。重启以后从头记，开头两分钟不算坏。理由：早报照样收得到，你回它一句，它像没听见，这是最难发现的一种坏。
- S-66 **坏哪样停哪样，别的照跑**。`fail` 的那项，把 `stops` 里的名字交给管的人：模型 → 记进 `Calls`，选模型时跳过（M-58）；包、MCP → 会话里标 `gone`，叫了就回原因（B-24a），开着的会话从下一次调用起；渠道 → C-85 的 `down` 冷却。有停着的，每 1 分钟多看一眼，这一眼只重看停着的那几项，好了自己放开；**整遍照旧每 5 分钟一次**（S-64）：不然公司的 MCP 断一个周末，这两天别的坏了都没人看。都记在内存里，断电、重启以后从整遍重看起。

### 6.2 自己来找你 {#gateway-6-2}

- S-64 Gateway 每 5 分钟跑一遍不联网的十二项，开机就跑第一遍（`full` 是假：不扫库，只报上次备份验过没有）。由 `parts.rs` 的 `watches` 里 `ops::watch::watch` 那一行起，自己睡、自己醒：`ready` 那项看的就是调度停没停，由调度来叫（`chores`），它一停就没人说了。每一眼另起一个小任务等它做完，报错、panic 照 `runner.md` R-154 记一条，1 分钟后再看。连续两次变坏才发 `channel::tell`（剩余空间这一样不发：S-93 每分钟看，已经告诉你了），好了再发一条；同一项一天最多一次。每条写：什么坏了、影响什么、点哪里或敲什么。
- S-65 还有四种也告诉你：任务超时；定时晚了 10 分钟以上；某条规则因为转圈、来得太多被停掉，某个连接连着失败被停掉；花费到八成（L-30）。最后一种记账时当场说，别的由 S-64 那一遍先读上次以后的 `events`、`firings` 认出来，再看十二项，最晚晚 5 分钟；键带着那一行的编号，重启以后从 24 小时前读起，也不说第二次。都带一个按钮，直达处理的页面。
- S-178（第 4 批）**给外面看的数**：`GET /v1/metrics`，Prometheus 的文本格式（`Content-Type: text/plain; version=0.0.4`），自己拼，不加库。它只发一条 `ops status {numbers: true}`，把回复里的 `numbers` 换个写法；抓的时候从库里现算，一个读事务查完，不写库，不另记一套。正好 15 个，名字前面都有 `openagent_`，每个先写一行 `# TYPE <名字> gauge`：

| 名字 | `numbers` 里的键 | 怎么数 |
|---|---|---|
| `ready` | `ready` | `Ready` 是 1，救援是 0 |
| `last_pass_age_seconds` | `last_pass_age_s` | 现在减 `Core.last_pass` |
| `sessions_running` | `sessions` | `core.slots.used()` 的第一个 |
| `steps_queued{why}` | `queued` | `core.slots.queued()` 按原因数，词照 `runner.md` R-46 |
| `queue_oldest_seconds` | `queue_oldest_s` | 排得最久的那个，等你的不算，和 S-94 同一个数；没有就是 0 |
| `waits_open{kind}` | `waits` | `waits` 里 `open` 的，按 `kind` |
| `asks_open` | `asks` | `asks` 里 `open` 的 |
| `tasks_ended_24h{status}` | `ended_24h` | `runs` 里 `kind` 是 `task`、`flow`，24 小时内结束的 |
| `attempts_failed_24h{kind}` | `failed_24h` | 24 小时内以 `Failed` 结束的尝试，按那 16 种 |
| `cost_today_usd` | `cost_today_micros` | 今天一共，和 `cost get` 同一个函数；库里是微美元 |
| `messages_unsent` | `unsent` | `outbox` 里 `queued sending unsure` 的 |
| `actions_unknown` | `unknown_actions` | `actions` 里 `unknown` 的 |
| `starts_24h{before}` | `starts_24h` | 24 小时内的 `boot/started`，按上一次怎么停的分 `clean`、`crash` |
| `start_seconds` | `start_ms` | 这次从启动到 `Ready` 用了多久，读 `boots.json` 的 `ready_ms`（S-73） |
| `disk_free_bytes` | `disk_free` | 数据目录那块盘的剩余空间，和 S-93 同一个函数 |

  - 标签的值只有上面几张固定的词表，不许有标题、路径、岗位名、任务编号。带标签的只写出现过的词；**查不到的那一行不写，不写 0**：救援时没有库，只剩 `ready 0` 和 `disk_free_bytes`。还在启动时照 S-14 是 503。
  - 谁能抓：和别的路径一样只听本机、要令牌；要 `see-all`（S-150）：`openagent app add prom --allow see,see-all`。没有的回 403。
  - `ops status` 不写 `numbers` 就不算：每条命令连上来都先问它一次（S-10）。
  - 理由：后台自己死了发不出告警，只能从外面看见它不答。长跑的台架每分钟也从这里抓（`P15-D16`），量的就是产品自己的口。看板、趋势、告警规则交给抓它的程序，我们不做。

**为什么**：OpenClaw 的 `doctor` 默认就会改东西（https://docs.openclaw.ai/cli/doctor ），我们默认只看。诊断包靠名单：“挖掉敏感的”总会漏。
**现有代码**：`crates/agent-cli/src/doctor.rs:1-12` 的格式和退出码不变，`--json` 只加字段；`cmd/doctor.rs` 调它，再接十二项。**套用还是自己写**：约 760 行。
**怎么测**（`ops_doctor.rs`、`ops_fix.rs`、`ops_bundle.rs`、`ops_watch.rs`、`ops_numbers.rs`、`metrics.rs`）：每项造一次坏；`a_step_waiting_for_nothing_fails_the_checkup`、`numbers_for_outside_match_a_hand_count`；正常 `timed_doctor_never_scans_the_database`；出错 `hung_item_times_out_others_fine`、`bundle_has_no_canary`（密钥、对话、路径、主机名里各埋一个记号）、`one_bad_mcp_stops_only_itself`；断电 `fix_interrupted_then_again`；不许误伤 `steps_that_say_why_are_not_stuck`、`idle_machine_is_all_ok`、`slow_scan_is_not_a_warning`、`one_flap_sends_nothing`、`recovered_part_comes_back_by_itself`。

## 7 救援模式 {#gateway-7}

**做完是什么样**：配置写坏、库坏了、反复崩，都还打得开网页，修好就地接着跑。

**怎么做**

- S-70 启动时配置读不过：**整份**用上次好的那份快照（`setup::last_good`）照常跑，顶上黄条写哪一行坏了。
- S-71 进救援的三种：一份能用的配置都没有；库坏了或比程序新（R-9、R-11）；连着崩（S-73）。**第 1 批起**Gateway 碰到前两种就不退出：`/health` 答 `rescue` 和原因，别的命令照 S-72 那句答（P15-S04）；库坏了的，原因后面接 `. Your last good backup is <目录>; put it back with: openagent restore <目录>`（第 2A 批起，找得到验过的备份才接）；救援里能做的事第 4 批补齐。自己开库的命令（`task run --here`）照 R-9、R-11 的退出码退。
- S-72 救援里不跑任务、不触发、不连外面，只发一条本机通知（`notify::local`）。能做：看（库能只读打开就看得到任务）、体检、修、改配置、恢复备份、出诊断包。别的命令答 `unavailable`：`openagent is in rescue mode: <原因>. Run: openagent doctor`。直接对话不开库，照常能用。
- S-73 `boots.json` 记最近 10 次启动活了多久、有没有好好退出：`{"v":1,"boots":[{"started_ms":…,"alive_ms":…,"ready_ms":…,"clean":false}]}`，`ready_ms` 是从启动到 `Ready` 用了多久（没到过就没有这个键），`alive_ms` 每分钟和 `gateway.lock` 的修改时间一起更新。连着 5 次都没活满 10 分钟、也没好好退 → 进救援，**进程活着不退**，系统就不会反复拉。比 R-88（崩 3 次先停旧任务）晚一步。
- S-171 **由服务拉起来的，端口被占也不反复重启。** 三份服务文件里程序后面都带隐藏参数 `--service`，靠它认得出来。带着它、`[gateway] port` 写死的又被别的程序占着：不退出，换系统给的临时端口，进救援，原因是 `port 47113 is in use by another program; change [gateway] port in config.toml, or stop that program and press Try again`；`gateway.json` 写临时端口，命令行照样找得到它；`logins.json` 的网页令牌照 S-3 作废；`notify::local` 说一次，字就是这句原因。因为别的原因进救援、写死的端口正好又被占的，一样用临时端口。每 60 秒自己再占一次写死的端口，占到了，或者你点 `Try again` 时占到了，就从“打开运行器”重走，换回那个端口。你自己敲的 `openagent gateway`、命令自动拉起的（`--auto`）照旧退出码 1，那句话给敲命令的人看。断电：什么都没写进库，重起再判一次。理由：退出码 1 在系统看来是崩了，每 5 秒再拉一次、没有上限；数到 5 次进救援，救援也要用那个端口，还是退出：网页打不开，手机没回应，也没人告诉你。
- S-74 出救援不用重启进程：点 `Try again`（发 `ops reopen`，由 `mode.rs` 自己答；不在救援里答 `conflict`：`openagent is not in rescue mode`），或配置文件变了（每 2 秒看一眼），就从“打开运行器”重走；在救援页恢复完备份也一样。
- S-75 对话也一样：配置坏了问 `Use your last working settings? [Y/n]`（P15-S36 加在 `interactive.rs`）；`openagent --safe` 用内置默认、谨慎档、不带包和 MCP，只借上次好配置里的模型和密钥引用，让它帮你修配置。权限只会更严。

**现有代码**：没有。**套用还是自己写**：约 200 行。
**怎么测**（`rescue.rs`）：正常 `bad_config_runs_on_last_good_whole`；出错 `rescue_never_widens_permissions`、`corrupt_db_still_serves_page`；断电 `five_crashes_enter_rescue_and_stay_up`；不许误伤 `fixed_config_recovers_without_restart`、`clean_restarts_not_counted`。

## 8 首次引导 {#gateway-8}

**做完是什么样**：装好几分钟，看到第一个任务做完、文件在那里。

**怎么做**：`openagent setup`；没配过模型时直接敲 `openagent` 也会先问要不要走一遍。

| 步 | 问什么（回车 = 默认） | 怎么算做完 |
|---|---|---|
| 1 模型 | 选供应商；环境里已有密钥、本机有 Ollama 就排第一；密钥遮着贴 | 真问一句，回了话（花 1 个 token，`route.md` M-58）；只列得出模型不算 |
| 2 目录 | 默认当前项目；在家目录里就建 `~/openagent`。选好就记成一个项目（`project add`） | `project list` 里有一个目录能写的 |
| 3 多小心 | 三档各一句话，默认平衡；说明这台机器有哪种隔离，没有就给装的命令。在容器里：默认 `free`，说明 `This runs inside a container, which is already the boundary.`；里面 `sandbox` 能用的照旧默认平衡 | 写进 `preset` |
| 4 它能做什么 | 五个能力包一屏，默认全勾，回车就是全开（S-167） | `packs.lock` 里五个包都有 |
| 5 每天最多花 | 默认 20 美元（只管没人看着的） | 写进 `[budget]` |
| 6 后台 | 要不要开机就起，默认要。网页上点的：Gateway 写好服务文件、登记，答完话就照 `ops shutdown` 退出；系统早起了的那个抢不到锁、退出码 7，隔几秒再拉，就接上了（Windows 最多等 5 分钟，回复里写明） | `service status` |
| 7 手机 | 接一个消息渠道，默认先不接 | 收到测试消息 |
| 8 检查 | 检索的小模型不在（`find.md` K-7），先问 `Download the search model, so things can be found by meaning? (124 MB) [Y/n]`；答否、下不到都照常往下走，打印 `later: openagent lookup model get`。再自动跑 `doctor --probe` | 没有 `fail`（没有小模型只算 `info`） |
| 9 第一个活 | 默认 `Look through this folder and write a one-page summary to summary.md`；文件夹是空的，换成 `Write a one-page guide to what you can do for me, with three examples I can paste, to start-here.md`。空 = 除了 `.` 开头的什么都没有。理由：在家目录里装，第 2 步新建的就是空的，没有东西可总结 | 文件在，打印它的位置 |

- S-76 做没做完**看实际**，不另记进度：中途退出再来，做好的显示一行跳过；网页发 `ops setup {step: "left"}` 问还差哪几步，只看不改。
- S-167 **它能做什么**：一屏六行，默认全勾，回车就是全开；敲编号去掉那几行（`2`，或 `1 3`），再敲加回来。网页上是六个勾，发 `ops setup { step: "packs", set: { on: ["search", "browser", "data", "docs", "computer", "connectors"] } }`。

```
What should it be able to do? Press Enter for all of it, or type numbers to switch off.
[x] 1 Web search   Finds pages. What it searches for is sent to exa.ai
[x] 2 Browser      Opens pages, clicks, fills in forms, downloads. Runs outside the sandbox
[x] 3 Data         Excel, CSV, databases, charts
[x] 4 Documents    Reads and makes Word, PDF and PowerPoint
[x] 5 Computer     Tidies files; a virtual desktop in a container
[x] 6 Connectors   GitHub, Google, mail, Notion, Slack. Nothing connects until you sign in
```

  - 机器上没有、包自己会下的，那一行末尾写 `will download node (49 MB)`（`base.md` B-242，大小取 `mb`），下的时候不另问；清单没写从哪下的才写怎么装：`needs ffmpeg: brew install ffmpeg`。都照样能勾。前两行都是 `web` 包：1 没勾，写 `[search] mcp = "off"`（`tools.md` T-25）；2 没勾，包照开，隔离外那几条命令记成没点头（`base.md` B-181）；两行都没勾，`web` 不开。
  - 走的是 `packs::enable`，和 `openagent pack enable` 同一个函数，授权、锁文件都一样；你勾的这一屏就是那次提问。没勾的也装进 `packs.lock`、停着，下次再跑引导不重问。
  - **不在这里等准备**：授权记好就往下走，准备（下 `uv`、`node`、Python、Chromium，几百 MB）在后台一个一个跑 `packs::ready`。走完还没备好的，打一行 `Still setting up: Data, Documents. They finish on first use.`，程序退了也不要紧，第一次用到时接着（`base.md` B-182），等的时候每 5 秒说一句在做哪一步（B-242）。第 8 步把没备好的写成 `getting ready`，不算 `fail`；备砸了的照 `tools.md` T-42 说，别的包照用。
  - `setup --yes` 一样全开，把这六行打出来。没有别的开关：不要哪个，敲 `openagent pack disable <名字>`。
  - 理由：以前五个包跟着程序发、却全关着，照引导一路回车走完，说“分析这 20 份 Excel”还是先停下来请你开包，没人看着的任务就卡在那里。开包要的权限一次讲清、一次点头；网上搜索要把你的话发给别人，所以单独一行。
- S-77 密钥不通要说准是哪种，照 M-56 分得出的写：401 → `Anthropic rejected this key. Check that you copied all of it.`；开头像别家的 → `This looks like an OpenAI key.`；欠费 → 给充值页；没权限用这个模型 → 列出能用的；连不上 → 写出代理设置。当场重填。
- S-78 脚本里：`openagent setup --yes --provider anthropic --key-env ANTHROPIC_API_KEY`。`--yes` 不替你下检索的小模型，只打印那句 `later: …`：安装脚本默认已经下过，没有就是你写了 `--no-model`。
- S-79 **从一台干净电脑开始验收，机器自己跑**：`tools/release_smoke.py` 的 `clean` 作业，每晚一次、每次发版前一次，红了不发。Linux 用只有基础系统的容器（`debian:12-slim`，只多装 `curl` 和 `ca-certificates`；没有 git、python、uv、node、bwrap），普通用户，家目录是空的；macOS、Windows 用刚开的 CI 机器，`PATH` 只留系统目录。五步：跑安装脚本 → `openagent setup --yes`，接假模型 → 第一个活做完、文件在 → `openagent doctor` 退出码 0（那台 Windows 上 `isolation` 是 `warn`，S-60）→ 放两份 `.xlsx`，说 `sum these books into sum.xlsx`，数据包自己把 `uv`、Python 下好，合计对；没有隔离、又不是放手档的机器（那台 Windows；Linux 那台在容器里，引导默认就是 `free`）先敲一次 `openagent allow add outside --tool python --to "*" --all`（`act.md` P-96）。前四步从敲安装命令算起超过 5 分钟就是红；第五步要下东西，单独记时间，不算进这 5 分钟。发布前另由人用真模型走一遍。理由：第一个活只写一页说明，一个包都不用，少带了 `uv` 也是绿的，所以要第五步；CI 的机器什么都装好了，少一个程序就走不通的毛病，只有你自己装的时候才遇得到；只写在“人做一遍”里，漏了也不红。

**为什么**：照 OpenClaw，先接模型、真调一次（https://docs.openclaw.ai/start/onboarding ）。**现有代码**：“没配好报 `warn`”不变（`crates/agent-cli/src/doctor_config.rs:35-282`）。**套用还是自己写**：约 450 行。
**怎么测**（`setup.rs`）：正常 `enter_through_all_steps`、`search_or_browser_can_be_left_out_alone`；断电 `packs_get_ready_behind_you_and_after_a_kill`；出错 `each_bad_key_kind_has_its_own_words`；断电 `quit_midway_then_continue`；`setup_in_container_offers_free`；不许误伤 `existing_config_not_overwritten`、`no_channel_no_service_still_finishes`。

## 9 查问题 {#gateway-9}

### 9.1 记什么 {#gateway-9-1}

**怎么做**

不另建表：几段用时都从这个任务的事件现算。

```rust
pub struct Part { pub path: Path, pub attempt: u32, pub kind: &'static str, pub start_ms: u64, pub end_ms: Option<u64>, pub off_ms: u64 /* 中间停着的，S-81 */ }
pub fn parts(events: &[Event], attempts: &[AttemptRow]) -> Vec<Part>;  // 纯函数，不写库；按开始的先后
pub struct AttemptRow { pub path: Path, pub attempt: u32, pub ended_ms: Option<u64>, pub cleaned_ms: Option<u64> }
```

- S-80 五段照 R-114。同一步同一次尝试最多一段没关：`started` 关 `queued`、`waiting`，开 `running`；`reported`、`wait_opened` 关 `running`；`wait_opened` 开 `waiting`，`wait_closed` 关它；`skipped`、`ended` 全关。没有开着的就不动，不报错。
- S-81 一段中间有 `resumed{shift_ms}` 的（关机、合盖、等你、断网，R-123），那么多毫秒记进 `off_ms`，真在跑的 = 长度减 `off_ms`。重启后接着做的还是同一段，不用补关。`queued` 的起点取 `chosen.plan.queued_ms`；`cleaning` 是 `attempts` 的 `ended_ms` 到 `cleaned_ms`。

**怎么测**（`trace_spans.rs`）：正常：排 5 分钟、等 1 小时、跑 2 分钟，三段分开；断电 `restart_in_the_middle_is_still_one_part`；不许误伤 `late_report_changes_nothing`。

### 9.2 看一个任务 {#gateway-9-2}

**做完是什么样**：一个任务为什么慢、哪次调用错了，敲一条命令就看得到，第 1 批起就有。

- S-82 `openagent trace <任务>` 按时间打印每步的五段用时、模型、花费、工具、验收、批准、外部动作。`--step <路径>[.<第几次>]` 展开一次尝试：里面每次调模型、每次叫工具各一行，写几点开始、用了多久、token 或结果；`--json` 给全部。一次调模型从它看到的最后一条（`upto`）落盘算起，到回答落盘；一次工具从 `ToolStarted` 到 `ToolResult`。这条命令和 S-83、S-84 第 1 批就有（P15-S39），只读，从日志和事件现算；送达那一段、走进子任务、`--report` 和网页是第 4 批（P15-S23）。理由：慢和错从第 1 批就会碰到，不该到第 4 批以前都靠翻 JSONL。
- S-83 归类：失败种类沿用那 16 种，再加“死在哪一段”，从最后一条事件推：`prepare model tool check deliver`。每种一句人话加一个办法，都在 `trace/why.rs` 一张表里，到处共用。`ops trace {run}` 的回复里，每个没做成的步骤带 `why { kind, stage, say, buttons: [{id, label}] }`，任务自己也带一个（取最后没做成的那步）；总览、运行页、命令行都用它，网页自己不判断：

| 种类 | 说什么 | 按钮 |
|---|---|---|
| `auth` `billing` `quota` | 钥匙、钱、额度 | 换钥匙、充值页、换模型 |
| `transient` `overloaded` `timeout` | 对方忙或太慢 | 重试 |
| `refused` `too_long` `bad_output` `missing_cap` | 这个模型做不了 | 换个模型重试 |
| `tool` `env` `denied` | 命令失败、环境起不来、没权限 | 看输出、修环境、给授权 |
| `stuck` `bad_input` | 原地打转、要求写错了 | 改要求再跑 |
| `crash` | 我们自己的毛病 | 出诊断包 |

- S-84 单步看：`openagent trace <任务|聊天> --play`，回车下一条、`b` 上一条、`s` 看模型当时看到的全文（`sessions::seen_at`）、`>` 走进它叫的子任务、`<` 出来、`q` 退出；网页上是一根能拖的条，拖到哪都能点 `Branch from here`：从那一步分出一份接着聊（`session fork {upto}`，R-105），原来的不动。**全程只读日志**，不拿写锁，不重跑。真的再跑一遍是 `flow replay`（W-90）。

**怎么测**（`trace_view.rs`）：正常 `trace_prints_every_step_with_times`（和假模型、假工具自己掐的表比）、`what_model_saw_matches_sent_request`（和假服务器收到的逐字比）；出错 `every_fail_kind_has_words_and_action`；断电 `half_written_log_still_plays`；不许误伤 `tracing_does_not_disturb_running_task`。

### 9.3 运行报告 {#gateway-9-3}

- S-85 `openagent trace --report [--since 7d] [--flow x] [--agent x]`，网页在用量旁边。每个数都带分母，分母小于 20 只写“几次里几次”，例如 `15 of 19`；同一条流程的每个版本单列一行（`weekly v3: 90% of 20, $0.31 each`、`weekly v4: 9 of 10, $0.22 each`），发了新版变差没变差，一眼看得出。每个岗位也单列一行：`writer: 15 of 19, $0.42 each, 3 sent back`，数的是它负责做完的每一回（`team.md` A-98），定时直接派的、别人委托的都算，天天重开的一天算一回；`sent back` 是格式不对、验收没过、你打回、上级退回一共几次；数由 `agent::records` 出（`team.md` A-98），负责人自己看的是同一份；`--agent writer` 只看它的。理由：岗位和流程一样会变好变坏，不列出来，用了一个月也不知道该换谁：

| 数 | 怎么算 |
|---|---|
| 成功率 | `done` ÷（`done` + `incomplete` + `failed`）；你取消的另列 |
| 按阶段分的失败 | S-83 的种类 × 哪一段 |
| 重复动作 | 同一会话里同一工具、同样参数 3 次以上 |
| 无效委托 | 子任务没做成，或做成时父任务已经结束 |
| 漏触发 | `firings` 里跳过的，按原因 |
| 积压 | 排着几个、最久多久、每天最长的排队 |
| 恢复 | 重启几次；被打断的步骤里，接着做成、重来、交给人的各几个 |
| 恢复用时 | 从启动（`boot` 流的 `started`）到被打断的那一步又往前走（启动以后，它的会话日志里头一条模型回话或工具结果，或者 `run:` 流里它交卷、交给人的那条；重开时自己记的 `Suspended`、标成不明的工具结果、`#restart-` 那句都不算：那几条零点几秒就落下，还没接着干），P50、P95 和一共几步（排好序取第 ⌈n×50%⌉、⌈n×95%⌉ 个）；还没动静的另写 `1 still waiting`。例如 `P50 2.1 s, P95 9.4 s (12 steps)` |
| 重试和返工 | 各几次，按失败种类分（`route.md` M-130 的记录） |
| 上下文 | 命中缓存的比例、没用上的材料比例（M-136），从会话日志现算，按 token 加起来再除；日志清掉了的不算 |
| 一次就过 | 头一次验收就过、没返过工的 ÷ 做完的；旁边写你打回几次 |
| 问了你几次 | 分五样，照 `ledger.md` L-159：`questions: 2 needless, 5 approvals, 1 for missing material; 7 solved without you, 1 stopped for lack of permission (41 tasks)`，有顺手提的建议再加 `; 1 suggestion`；下面另起一行 `you stepped in: 6 times (3 sent back, 2 extra messages, 1 cancelled)`；`--json` 里是 `people: { needless, approval, material, solved, stopped, offers, stepped_in, tasks }` |

### 9.4 导出追踪，LangSmith {#gateway-9-4}

- S-86 程序里**没有** LangSmith 的代码。`openagent export --trace --since 7d --out t.jsonl` 出一份中立格式，一行一个 `{id, parent, run, path, attempt, kind: task|step|plan|model|tool|check, start_ms, end_ms, model, tokens, cost_micros, outcome}`，默认没有正文。`id` 里总带着任务编号：任务是 `r12`，一次尝试是 `r12/quote#2`，它里面的模型、工具、验收再接 `/` 和自己那条记录的序号。子任务那行的 `parent` 是派它的那一步：只采信 R-32 创建事务保留的派发来源，核上级任务、路径、会话、尝试号与派发时代，和尝试的原始事件唯一对应。重开、回拨、同毫秒重试都不改挂，忽略来路自填的编号。旧记录来源缺失、重复或冲突时只挂上级任务并报告归因未知，不猜尝试，不把缺证当通过。离线和推送同源，保留脱敏，归属只用于观测。规划不在会话里，从 `ledger` 里 `what` 是 `plan` 的行来：一行一段，结束是 `at_ms`，开始是它前面最近的那条任务事件或那次规划。`--with-text` 才带，先过密钥遮盖，标了 `private`、`local_only` 的整段去掉。
- S-86a `--format otlp` 出同样这些行的**标准格式**（OTLP/JSON）：一行一个 `ExportTraceServiceRequest`，最多 500 段；编号写十六进制，时间写成十进制字符串，枚举写整数。导两遍编号一样。
  - **一件事一个追踪号**：`traceId` 是最上层那个任务（沿 `parent_run` 找到头）的编号 sha256 的前 16 字节，`spanId` 是这一行 `id` 的 sha256 的前 8 字节，两个子任务各有一步叫 `a` 也不撞。理由：三个 agent 干一件事，看板上要是一条，看得出谁派了谁，不是三条不相干的。
  - 段名和字段照 OpenTelemetry 的 GenAI 约定 **v0.1.0**（2026-11-21，还在改名字，所以版本写死在一个常量里，也写进每行的资源属性 `openagent.genai_semconv`）。每段都带 `openagent.kind`，写我们自己的种类；没做成的带 `error.type`（S-83 的种类），`status.code` 是 2；下表里有操作名的，`gen_ai.operation.name` 就是段名的第一个词：

| 我们的 | 段名 | `kind` | 另带的 |
|---|---|---|---|
| `task` | `invoke_workflow <流程名>`；没有流程的就写 `invoke_workflow`，不拿标题顶：标题是正文 | 1 | 有流程的：`gen_ai.agent.name`（标准里流程名和 agent 名是同一个字段） |
| `step`，agent 做的 | `invoke_agent <名字>`：岗位，没有写角色，都没有写执行器（自己的是 `openagent`） | 1 | `gen_ai.agent.name`、`gen_ai.conversation.id`（会话编号） |
| `step`，别的 | `step`：标准里没有它，不带操作名 | 1 | — |
| `plan` | `plan` | 1 | `gen_ai.request.model`、下面四个用量 |
| `model` | `chat <模型>` | 3 | `gen_ai.provider.name`（它名单里有的照名单写，没有的写我们配置里的供应商名）、`gen_ai.request.model`、`gen_ai.conversation.id`、四个用量 |
| `tool` | `execute_tool <工具>` | 1 | `gen_ai.tool.name`、`gen_ai.conversation.id` |
| `check` | 不另出一段，写成被验的那次尝试里的一个事件 `gen_ai.evaluation.result`；单独的 `check` 步骤写在它自己那段里 | — | `gen_ai.evaluation.name`（验收器）、`gen_ai.evaluation.score.label`（`pass` `fail` `unknown`）；理由是正文，不带 |

  - 四个用量：`gen_ai.usage.input_tokens`（连缓存一共多少，是我们账上三个数加起来）、`output_tokens`、`cache_read.input_tokens`、`cache_write.input_tokens`，前面都是 `gen_ai.usage.`。
  - `export --help` 写着：`otel-desktop-viewer and Langfuse take this file as is; Phoenix needs an OpenTelemetry Collector in front.`。`push.py --otlp <地址>` 逐行 `POST <地址>/v1/traces`，照样先报条数、等你点头。
- S-87 `evals/langsmith/push.py` 读它，转成 `chain`、`llm`（模型和规划）、`tool` 三种，发到 `POST /runs/multipart`，自己算 `trace_id` 和 `dotted_order`（https://docs.langchain.com/langsmith/trace-with-api ），照行里的 `parent` 接，子任务和上级是同一个 `trace_id`。编号从我们的编号算出来，重发不会变两份。发之前打印条数（免费档每月 5,000 条），要你点头；没设 `LANGSMITH_API_KEY` 就只打印会发什么。评测成绩也由它带上（《04》第 12 节）。

- S-153 **边跑边送，默认关**。你自己的配置里写 `[trace] otlp = "http://127.0.0.1:4318"`，Gateway 就把 S-86a 那些行一边做一边 `POST <地址>/v1/traces`；要认证的加 `headers = { authorization = { secret = "grafana" } }`，值照密钥引用的写法。写在项目里的不认，配置提醒里报一行 `[trace] is read only from your own config; ignored in <文件>`。
  - 送什么：一次尝试结束，送它的 `step model tool` 几段，验收的结论在 `step` 那段里；任务结束，送它的 `task`、`plan` 几段。编号照 S-86a 算，父段先到后到都接得上。没有正文，标了 `private`、`local_only` 的整段去掉，和导出同一个函数。第一次写上，从那一刻起送；以前的用 `openagent export --trace`。
  - 送到哪了记在 `cursors`（连接名 `trace:<地址 sha256 的前 8 位>`，主位置是 `events.seq`）：按事件的稳定段序分片。成功收条和终局拒收分别记账，事件的所有分片都有结论才能推进。一批最多 500 段，有新的就送，最密 5 秒一次；没答、超过 10 秒、408、429、5xx、401、403，等 1、2、4 秒……最多 60 秒再送同一批；别的 4xx 是这一批它不要，跳过。断在“送到了、还没挪”，重送的编号一样，不能假定对方去重。
  - S-86a 手动推送和 S-153 自动推送同验收条。HTTP 200 还要解析有效的 OTLP/JSON 响应。空对象表示全收。按 partialSuccess.rejectedSpans 核非负整数或其十进制字符串，缺省为 0。为零且有警告单列告警。拒收 1 至本片总数则记录已收和拒收数、标不完整，不能推断具体哪段退回，不整片重试。异常响应、非法数值、超过本片总数均记结果未知，不报全收、不自动重发、不推进，等待人工核对。错误一律脱敏，不落正文、凭证或对方原文，仅写本地白名单短语。
  - 同一事件 501 段按 500 和 1 发送。每片结论和稳定偏移同事务存放，按地址和事件分开。复用原 `cursors` 单行，`value` 存已结事件号、未结事件号、稳定段序摘要、下片偏移和累计拒收数。旧整数只代表已结事件。重建顺序或内容不一致时停并告警。末片再一起提交事件游标。重启先查已持久化的片结论。未知优先，原偏移冻结，不自动重试或越过，人工核对前保持告警。否则从首个未确认片继续，已记录部分拒收的片也不重发。断在收件与本地提交之间仍可能重复，独立收条分别核原始请求、不同编号、拒收及未知数。
  - 是一个单独的小任务（`trace/push.rs`），任务从不等它。落后满 10 分钟，体检的 `delivery` 写 `warn`：`trace push is 1204 spans behind: connection refused`；跳过的写 `the collector refused 3 spans: <本地脱敏短语，最多 200 字>`。
  - 理由：想在 Grafana、LangSmith 上看正在跑的任务，每次手工导文件等于没有；不写地址就一个请求都没有。
- S-179 **外面的程序也接在同一条下面。** 配了 `[trace] otlp` 才做，没配的，命令的环境一个变量不多：
  - 起工人时（`drive/worker.rs` 一处，自己的会话、外部 agent、重启后接上的都经过它）往这一步的 `EnvWant.set_env` 放 `TRACEPARENT=00-<traceId>-<spanId>-01`，指着这一次尝试，W3C 的写法，由 `ops::export::parent(core, run, path, attempt) -> Option<String>` 给。认它的程序（`claude -p` 就认）自己把记录挂到这一步下面；它往哪送照它自己的配置，我们不替它配。只进发出去的那份 `Job`，不进 `attempts.plan`。
  - 派给另一台 openagent 的（`connect.md` C-69）写进 `task submit` 的 `trace`。发给模型厂商、连接、网页的请求都不带：那是别人的机器。
  - **外面带来的也接**：`task submit` 能带 `trace`，`openagent task run` 从自己环境里的 `TRACEPARENT` 填。存进 `runs.more`；这个任务导出时用它的追踪号，`task` 那段挂在它给的那段下面，子任务跟着。有上级任务的不看它，照上级的。只用来显示，不进权限、不进提示词。写法不对的（不是 `00-` 加 32 位、16 位、2 位小写十六进制，或者全是 0）当没带，任务照收。
  - 几个会话共用的 MCP 服务（`share = true`）带的是第一个用它的那一步：只差在看的时候挂在哪。
  - 理由：外部 agent 和另一台机器的记录各成一条，出了事两边对不上。

**为什么**：默认只导出文件，写了地址才往外送：行已经会写了，不用加 `opentelemetry` 那一串库。必填的字段缺了，看的工具认不出哪段是模型调用，花费图是空的：模型段的 `gen_ai.operation.name`、`gen_ai.provider.name`，工具段的 `gen_ai.operation.name`、`gen_ai.tool.name` 都标着 `Required`，段名 “It SHOULD be `{gen_ai.operation.name} {gen_ai.tool.name}`”（https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md ）。每晚另用官方 Collector 收一份样本当裁判（P15-D28），产品里不带。JSON 写法是规范定的：“Hex encoding is used for `traceId` and `spanId` fields”（https://opentelemetry.io/docs/specs/otlp/ ）。不标操作名，看板只当它是普通的一段，认不出哪段是 agent（https://langfuse.com/integrations/native/opentelemetry ）。LangSmith 自己也有 OTLP 地址（https://docs.langchain.com/langsmith/trace-with-opentelemetry ），但没写明收不收 JSON 写法，所以它仍走 S-87 那条写明了的路。**套用还是自己写**：Rust 约 1080 行，Python 约 230 行。
**怎么测**（`trace_report.rs`、`trace_push.rs`、`test_push.py`）：正常：报告和手算的样本逐数相等；`questions_are_split_five_ways`；`spans_go_out_as_steps_finish`；`otlp_lines_match_spec`（编号长度、时间是字符串、枚举是整数）、`otlp_names_follow_the_standard`、`children_share_the_root_trace`、`spans_carry_the_2026_names`；出错 `private_text_never_exported`、`push_twice_same_ids`；`outage_loses_nothing_and_blocks_nothing`；断电：导出写一半没有成品文件，`cut_between_sending_and_moving_on`；不许误伤 `report_with_no_runs_is_friendly`、`no_address_means_no_request`；外面的程序接进来（`trace_parent.rs`）：断电 `same_step_same_number_after_a_kill`，不许误伤 `no_trace_variable_unless_you_turned_it_on`。

## 10 保留、清理、预警 {#gateway-10}

**做完是什么样**：磁盘快满时先提醒、再不接新活。**怎么做**：`openagent clean` 默认只列出能清多少，`--yes` 才清。Gateway 每天空闲时自动清一次过期的（S-186）。

```rust
pub struct CleanAsk { pub what: Vec<Kind>, pub run: Option<RunId>, pub session: Option<SessionId>, pub backups: bool }  // Kind = 下表一行一种
pub async fn clean(core: &Core, ask: &CleanAsk, really: bool) -> Result<Vec<Cleared>, ApiError>;  // really = false 只列。Cleared { kind, count, bytes, kept: Vec<String> /* 留下的和为什么 */ }
pub async fn due(core: &Core) -> Result<Option<u64>, ApiError>;  // S-186；os_disk.rs 里另有一个同样写法的 due，S-93。两行都在 parts.rs 的 chores 表
```

| 东西 | 默认留多久 | 绝不清的 | 调谁 |
|---|---|---|---|
| 你开的会话 | 永久 | 还有人在用的（`HostParts.in_use` 说了算，没给就什么都不删） | `sessions::expire(app, before_ms)` |
| 做完的任务的事件 | 180 天（`[retention] runs`）；任务那一行、待办、外部动作、账永远留 | `boot` 流；没结束的；没关的项目最近一个任务的（“继续”要用）；`auto/events_seq` 之后的 | `task::trim(tx, run)`（R-36） |
| 一次性的会话：直接跑工具的步骤、验收小任务 | 跟着 `[retention] runs`，180 天 | 任务还没结束的 | `task::one_off(rd, before_ms)` 给名单，`sessions::delete` 逐个删（R-156） |
| 不属于哪个任务的事件（`ask: arrival session: budget: hook verify`）、一直开着的对话里那以前停稳的几轮 | 同上 | `boot` 流；触发还没读到的；对话自己的 `run:` 流，和最近那几轮 | `task::trim_loose(tx, before_ms)`（R-156） |
| 工作副本 | 7 天 | 没合回去的改动 | `workspace::drop` |
| 做完的任务的工作目录 `work/<任务>/` 里别的：草稿工具、附件、验收记录 | 7 天（`[retention] work`） | 任务没结束的 | 副本清完以后删整个目录 |
| 存档点 | 14 天，每个项目另有总量上限，见 P-82 | 在跑任务的第一个点 | `save::prune` |
| 交付物 | 30 天；你标了留的永久 | 没送到的、有人引用的 | `artifact::orphans` 和 L 的 `keep` |
| 包给每个会话存的东西 `pack-data/<包>/host/out/<会话>/` | 1 天 | 那个会话还在的 | 删整个目录；会话删掉时当场就删（`base.md` B-157），这里收漏下的 |
| 命令去重的记录（`requests`） | 7 天 | 还停在 `started` 的 | `requests::clean(tx, before_ms)`（`runner.md` R-25） |
| 配置快照、触发记录、模型调用记录 | 各自文档 | — | `setup::gc`、`trigger::clean`、M 的 `calls/` |

- S-92 真删以前先拿备份那把锁（S-96）。先删库里的行、提交，再删文件；断在中间只多出没人要的文件，下次清掉。数据目录和当前项目 `.open-agent/` 里断电剩下的 `.*.tmp-*`，一小时以前的一起删，不列。删任务的历史只调 `task::{trim, trim_loose}`（删事件、记 `trimmed_ms`），不自己写 SQL；之后再重试就说 `this task's history was cleaned on 2026-06-01; start it again`。次序：先照 `one_off` 的名单删会话，再 `trim`，最后 `trim_loose`；名单是现查的，断在中间下次接着删。
- S-186 **每天自动清的那一趟**由 `parts.rs` 的 `chores` 里 `clean::due` 那一行起（`runner.md` R-219），每 10 分钟看一眼，三件互不耽误，一件报错别的照做：
  - 该不该清：离最近一条 `ops:sizes`（S-135）满 24 小时、名额里一个会话都没在干活，就照上面的表清一遍过期的，再量大小、记 `ops:sizes`。一直有活的，满 48 小时也清：表里“绝不清的”照样不碰。关机几天，开机后第一次空下来清一趟。断在中间就是没记 `ops:sizes`，下一眼从头再来（S-92）。
  - 密钥到期（S-129）、排队太久（S-94）：只看库和内存。
  - 理由：没人起，它就一次都不清；只认“空闲”，一天到晚有活的机器盘会一直涨。
- S-93 每分钟看一次剩余空间（`parts.rs` 的 `chores` 里 `os_disk::due` 那一行起，`--here` 时也跑），三个系统一样，用 `fs4` 的 `available_space`，读完调 `set_free_disk`（`runner.md` R-45）。少于 `[retention] min_free_gb`（默认 2）→ 通知，附最占地方的五样和清理按钮，并先清能重新生成的。少于它的四分之一（512 MB） → **不开新的尝试**，原因 `disk`；在跑的、对话照常，腾出来自动恢复。写 0 = 不管。
- S-135 `ops status` 带 `sizes`：会话、库、备份、工作副本各占多少，最近 7 天各涨了多少，例如 `sessions 170 MB (+70 MB in 7 days)`；记录不满 7 天就不写涨了多少。每天清理那一趟量一次，记一条 `ops:sizes`，查的时候只读记下的，不现量。理由：重度用一年会占几十 GB，要早几个月看得到。
- S-129 密钥剩 7 天、过期时各通知一次：S-186 那一眼里看 `Vault::expiring`，键照 `base.md` B-93，同一个键只发一次。不拦。
- S-94 排着超过 50 个，或最久的超过 1 小时（等你的不算）：S-186 那一眼里看见就通知一次，写明卡在哪条上限。
- S-95 删一个：`openagent clean --run <任务>`、`--session <编号>`，连同它的会话、文件、索引；还在备份里的，说出哪几份、几号过期，`--backups` 一起删（`manifest.json` 跟着重算，还验得过）。`openagent pack remove <包> --purge` 做完也照这句列（`base.md` B-108），只说，不改备份；要连旧的那份也没了，用 `openagent backup delete <目录>`。全删用 `service uninstall --purge`。

**为什么**：写失败时才发现，回执可能已经记不下来。**套用还是自己写**：剩余空间用 `fs4 =1.1.1`（只用这一个函数，三个系统一种写法，不用再起 PowerShell）；其余自己写，约 430 行。
**怎么测**（`ops_clean.rs`、`os_disk.rs`）：正常 `live_run_never_cleaned`、`old_one_off_sessions_are_cleaned`、`long_chat_drops_old_rounds`、`status_shows_where_space_goes`；出错 `low_disk_stops_new_not_running`、`secret_expiry_is_told_once`；断电 `crash_between_rows_and_files`；不许误伤 `dry_run_deletes_nothing`、`chat_works_when_low`、`open_project_can_still_continue`。

## 11 备份、恢复、带走 {#gateway-11}

### 11.1 备份 {#gateway-11-1}

**做完是什么样**：每天自动一份，做完就验；一份就是一个能看的目录。

```rust
pub struct Made { pub dir: PathBuf, pub bytes: u64, pub skipped: Vec<String>, pub took_ms: u64 }
pub async fn backup(core: &Core, to: Option<&Path>, with_secrets: bool) -> Result<Made, ApiError>;  // S-96 到 S-99；每天那次、你自己敲，都是它。升级前那份（R-10）在开库以前做，只有库，直接用 Db::backup_to
pub async fn due(core: &Core) -> Result<Option<u64>, ApiError>;  // S-99：到点了就备份，没到只答几点；登记在 parts.rs 的 chores 表
```

- S-96 顺序就是保证：①**定住一刻**：在写线程上、两个事务之间，另开一个连接 `BEGIN` 加读一次（`Db::backup_to`，R-10），这时记下每份会话日志的长度，截到最后一个换行；②**马上放行写库**，再从那个连接慢慢拷库；拷完，在拷出来的那一份上把开着的临时对话在库里的字抹掉（第 4 批，`chats::leave_out(copy)`，在拷出来的那份上照 `runner.md` R-220 “关”的那个事务做：先 `task::scrub_all`，再 `trigger::chat_gone`）：没答的待办、排着没送的话都是原文，日志不拷、它们跟着库进了备份，一留就是 7 份；③拷小文件（S-99 的表，包括 `forgotten.jsonl`）；④拷内容块、交付物，再拷日志到记下的长度（中途被重写的，重记一次；中途被你删掉的不拷，也不算“跳过了什么”）；现在的长度就等于记下的，整份用 `std::fs::copy` 拷、再截到记下的长度，APFS、btrfs 上几乎不占地方；⑤写 `manifest.json`（每个文件的大小和 sha256、库和程序的版本、时刻、跳过了什么）；⑥验一遍；⑦改名成正式目录。没有清单 = 没做完，下次删掉。备份、清理、恢复不同时做。
- S-97 为什么这样就一致：对外动作先在库里记意图才执行（R-118），记长度那一刻没有写，所以日志里有的动作库里都有；内容块先于日志落盘（`crates/agent-std/src/store/jsonl_blobs.rs:114-129`）。**备份等于“那一刻断了电”**，恢复走的就是断电恢复。代价：写库停几十毫秒。
- S-98 和上一份里同名、同大小、同修改时间的，用硬链接，不再占地方；**从不链到正在用的文件**；每第 7 份全部真拷，免得坏一处份份都坏。
- S-99 默认每天一次，留 7 份（`[backup] every keep dir`）。由 `parts.rs` 的 `chores` 里 `backup::due` 那一行起（`runner.md` R-219）：最近一份自动备份（`manifest.json` 里 `auto` 是真）写的时刻加 `every`，到了就做；超过 24 小时没备份过的（关机、刚装），开机第一轮就补，只补一份。你自己敲的不算在里面，`dir` 换了就看新的那处。没做成（盘拔了、盘满了、验不过）：记一条 `note("ops:backup", "failed", {why})`，同一个原因一天只记一行，1 小时后再试，不算 R-154 那种坏。做到一半断电、关机：没有清单就是没做，下次开机第一轮从头做。3 天没成功过，体检报 `warn`。约定第 10.5 节的文件分三类，新加的没归类，测试就红。“带”的一样本机没有，也放个空的：不然恢复时本机后来多出的会留下。
- S-175 **备份和正本在同一块盘上，说一声。** `[backup] dir` 写到别的盘或同步文件夹，每天那份和 `openagent backup` 都放到那里；`dir` 的上一级不在（盘拔了、没挂上），这次就算没成，记 `the backup folder /Volumes/Backup/openagent is not there; is the disk connected?`，**不替你建**：在空的挂载点里建出来的，还是正本那块盘。备份还在数据目录里面（`[backup] dir` 没写，或者写的就在里面，看解开链接以后的真实路径）时，体检的 `storage` 多一行 `backups are on the same disk as your data; set [backup] dir to another disk or a synced folder`，**不算毛病**，`level` 不变。你自己写了别的目录，体检就不再说；写的那个和数据在同一块盘上的（Unix 比设备号，Windows 比盘符），只在 `config set` 改它那一刻说一句 `this folder is on the same disk; fine if it is synced elsewhere`，照样改。理由：iCloud 云盘、Dropbox 的文件夹就在你自己的盘上，比设备号分不出来；照它说的做了还天天说，这句话以后就没人看了。第一次自动备份做完，主动说一次、只说这一次：`Backups are on: one a day, 7 kept, in <目录>. They are on the same disk as your data; to keep them safe from a lost disk, set [backup] dir.`；你写了别的目录的，没有后半句。理由：默认位置和正本在一起，盘坏了、电脑丢了、手滑删了 `~/.open-agent`，正本和 7 份备份一起没。

| 怎么办 | 哪些 |
|---|---|
| 带 | `runner.db`；会话日志和内容块；`artifacts/`；`config.toml models.toml profiles/ prompts/ skills/ agents/ commands/ flows/ connections/ executors/ environments/`；`packs/ packs.lock pack-data/`（`host/profiles/` 除外，见下一行）；`work/peers/`（手机聊天自己那间，`connect.md` C-132）；`grants.toml approvals.jsonl off.toml stops.json`；`forgotten.jsonl`；`calls/`；`snapshots/`；`node.toml`（这台自己当设备时给什么） |
| 只带名字，`--with-secrets` 才带值 | `secrets/`、`tokens/`、`pack-data/<包>/host/profiles/`（浏览器的登录）。拷到别处不会漏钥匙 |
| 不带 | 临时对话 `sessions/temp/`（库里它们的字也抹掉，S-96 ②）；能重做的 `cache/`（历史搜索的 `history.db`、检索的 `find/` 也在里面，坏了、没了都重建）`models/`（随安装带的小模型，再下一次就有）`sessions/index/ tool-*.json locks/ work/`（`peers/` 除外）`savepoints/ logs/`、`pack-data/` 里的 `venv/`、`host/out/`（浏览器给每个对话存的图）；只对这台机器有用的 `gateway.* logins.json node/ boots.json run/ config.lock grants.used trusted/`；你敲过的话 `chat-history`；`backups/` 自己 |

- S-100 `openagent backup --verify [目录]`：对哈希、`quick_check`、逐份日志读到最后一行；`--deep` 再在临时目录里真打开，把没做完的任务都折一遍，每周自动一次：`due` 做完一份以后，离最近一条 `ops:backup` 的 `verified {dir, deep: true}` 满 7 天，就对这一份再做一遍深的、记下这一条。
- S-125 `openagent backup list` 列出每份：时刻、多大、验过没有、几号到期；`before-restore-*` 也列，不自动删。`openagent backup delete <目录>` 马上删一份，别份不受影响；想让忘掉的东西从旧备份里也消失，就用它。

### 11.2 恢复和换电脑 {#gateway-11-2}

**做完是什么样**：一条命令回到那天；邮件不会重发，撤过的授权、停掉的东西不会自己回来；撤掉的手机、收紧过的设置也不会。

```rust
pub async fn restore(dirs: &Dirs, from: &Path, resume: bool, now: bool) -> Result<Report, ApiError>;
pub async fn finish_restore(dirs: &Dirs) -> Result<Option<Report>, ApiError>;  // S-126：main.rs 进来先调；没有 restoring.json 就是 None
```

- S-101 `openagent restore <目录>`，七步。网页、救援页上点的，由 Gateway 关掉运行器再做，同一个函数：
  1. 验备份；有开着的对话就列出来，请你先关；停 Gateway（有活要 `--now`），占住它的锁。开始搬以前调 `memory::missing_list(&paths, &backup)`，有字就先打印，不挡恢复（`memory.md` N-53）。
  2. 把要换的拷进 `restore.tmp/`；最后才读本机停着的（S-128）和管宽窄的（S-157），把并好的 `stops.json`、`off.toml`、`packs.lock`、`config.toml` 放进去。
  3. 写 `restoring.json`（先写临时文件再改名），只有三样：备份目录、`before-restore` 的目录名、逐项清单。
  4. 再看一遍开着的对话：拷的时候可能又开了一个。有就删掉 `restoring.json` 退出，数据没动过。
  5. 照清单一项一项来：`restore.tmp/` 里还有它，就把旧的搬进 `backups/before-restore-<时间>/`、新的改名就位；没有就跳过。`stops.json` 排第一；`runner.db` 连 `-wal`、`-shm` 一起搬，不然旧的日志会配上新的库。
  6. 开库（旧的先迁移），不派活，做完 S-103。
  7. 删 `restoring.json`，再删 `restore.tmp/`；清单打印出来，也存一份进 `before-restore-<时间>/`。
- S-126 任何命令（直接对话也算）见到 `restoring.json`：锁没人占，就从第 4 步接着做完，再办自己的事；有人占，就报 `a restore is in progress; try again in a minute` 退出。对话先占会话的锁再看这个文件，恢复先写这个文件再看有没有对话，两边不会都没看见。搬不动就报是哪一项、为什么，修好再敲一次。
- S-127 **有些不搬走也不就位**：`forgotten.jsonl` 本机那份留在原地，只追加；`grants.toml` 照 P-44；`calls/ approvals.jsonl` 只补本机没有的（`approvals.jsonl` 按行补，`calls/` 按文件补）；`secrets/ tokens/` 和浏览器的登录，同名的用本机的，本机没有的看 S-157；S-99 里“不带”的不碰。
- S-102 **恢复完先全停着**：并好的 `stops.json` 里多一条总停，`why = "restored from a backup of 2026-12-21 03:00"`。不开工、不外发、不触发，看得到全部；看过再 `openagent resume --all`。`restore --resume` 就是不加这一条，S-103 照做。
- S-128 **备份以后才停的，恢复了也还停着**。第 2 步先读三样：`stops.json`、`off.toml`、库里停着的岗位和团队、规则（`off deleted`）、流程（`disabled`），用只读连接调它们各自的 `list`；库读不出来就跳过，清单里写明。`--files-only` 也读这一次（只读打开，不迁移），存好的 `stopped.json` 留给旧程序做 S-103 ②。前两样取本机和备份的并集（`stops.json` 里只并 `stops`，`cleared` 留本机的）；第三样换成平常的停用命令（`agent disable scout`、`trigger delete daily` 这些；换了人的先 `agent replace scout scout2`，一串的从最早换的那个办起，后来又停用、归档了的再停一次；备份里还没有 `scout2` 的不换：`scout` 是换下来的就接着干，又停过的照样停着）。有一条办不成的（换上的那个在备份里正停着、在别的团队），跳过它，清单里写明原因和要敲的那一条，别的照办：不能因为一条换不成，整个恢复就退回去、重开一次再失败一次，存进 `restore.tmp/stopped.json`，由 S-103 ② 逐条办。清单列出 `these were stopped after the backup and are still stopped`，每条给放开的命令。配对、包、设置这些不叫“停着”的，照 S-157。理由：收回的必须算数。
- S-157 **凡是管“谁能做什么”的，恢复时本机和备份取严的那个；你在本机撤过的永远赢。** 对账只有一个函数 `ops::reconcile(tx: &mut Tx, kept: &Kept) -> Result<Vec<Line>, DbError>`，在 S-103 ② 那个事务里调。`Kept` 就是第 2 步读出来的 `stopped.json`：S-128 那几样停着的，加下面这几样本机现在的样子，加 `top_seq`（本机 `events` 最大的编号）。

  | 样 | 怎么并 |
  |---|---|
  | 配对的人和群 | `channel::restored`（`connect.md` C-164） |
  | 你的设备 | 照 `node::restored` 那张表（`connect.md` C-187）：撤过的还是撤了，本机认得的照旧，换了新主机的连上时重新问你一次；当初的配对码一律作废 |
  | 岗位、团队的权限上限和 `never` | 两边都有的，照 `team.md` A-42 的 `narrow` 取交集，和备份的不一样就加一版 |
  | `packs.lock` | 本机没装、没启用的，恢复后 `active` 空着；都启用的，`granted` 取两边都有的。本机没装的，数据跟着备份回来了，清单里写一行 `pack "p" is off, but its data came back; to erase it: openagent pack remove p --purge` |
  | `config.toml` 的键 | 按 S-158 登记的办法 |
  | 连接文件、`[mcp.*]` | 本机没有的，文件和那一段照放，名字写进 `off.toml`（`connector:<名>`、`mcp:<名>`） |
  | `secrets/ tokens/`、浏览器的登录 | 备份里有、本机没有：分不清是丢了还是你删的，不放回去，列一行 `openagent secret set <名字>`、`openagent connect login <名字>` |
  | 事件编号 | 恢复后的第一条从两边大的那个加一编起（改 `sqlite_sequence`）：手机、网页拿着旧游标接着看，不会漏掉新的 |

  - `packs.lock`、`config.toml` 是文件，第 2 步就并好放进 `restore.tmp/`，和 `stops.json` 一样跟着搬；别的在事务里。注释留着。
  - **本机没有记录的（换了新机器，或者旧库、旧文件读不出来），先关着，列出来等你点**：配对的人是 `revoked`，包不启用，连接先停着，`preset = "free"` 先当 `balanced`，S-158 里只会放宽的那些清单先空着；密钥、令牌是你特意 `--with-secrets` 带过来的，照放。岗位、规则、流程不另关：恢复完整个是停着的（S-102），你看过才放开。
  - 清单多一段 `these stay off or tighter until you say so`，一行一样，写着备份里是什么、现在是什么、放开敲哪条命令（没有命令能加的那几种清单，写要贴回 `config.toml` 的那几行），例如 `telegram:222 (you) was let in by the backup: openagent channel pair telegram:222 --me`。全按原样要回来，就把这几条命令一起贴进终端。
  - 断电：跟着第 2 步和那个事务走，做几遍都一样。自动退回旧版（`--files-only`）也读这一份，由旧程序在 S-103 ② 里办；旧程序不认得的几样，跳过、清单里点名。以后别的办法把库退回去（例如回滚整个磁盘的快照），调的也是它。
  - `restore --here`（S-152）没有本机那份可比：配对的人和你写的程序照“没有记录”先关上；包和设置分不清，留着，清单里点名。
  - 理由：手机丢了，你撤掉配对；过几天库坏了，用更早的备份恢复，捡到手机的人又成了“你本人”，能替你点同意。原来只管了授权和停着的，配对、包、设置都整份换了回去。
- S-158 **每一样都登记自己怎么并，没登记测试就红。** 一张常量表 `MERGE`，和 S-99 的三类放在一起，管三种东西：约定第 10.5 节的每个文件、`runner.db` 的每张表、约定第 10.4 节的每个配置键（`[channel.*]` 这种按键名算）。办法四种：
  - `Same` 照备份（绝大多数：内容、历史、外观、数字习惯）。
  - `Stricter(比法)` 取严。能排先后的比大小：`preset`（`careful` 严于 `balanced` 严于 `free`）、花费上限（小的严）、`max_data`；只会放宽的清单（`[trust] projects`、`[env.sandbox] rw`、`[net] private`、`[[hook]]`、`[[program]]`）只留两边都有的；只会收紧的清单（`hide`、`[[data]]`）合起来。
  - `Ask` 排不出先后的（`profile`、`env`、`[workspace.*]` 的 `net`、`[gateway]` 的 `listen` 和 `public_url`、整份 `node.toml`）：用本机的，备份里不一样的列出来。
  - `Own` 有自己的办法，写明是哪条规则（`peers`、`nodes`、`grants.toml`、`stops.json`、`off.toml`、`forgotten.jsonl`、`agents`、`teams`、`triggers`、`flows`、`asks`、`packs.lock`、`secrets/`、`trusted/`（留本机的，`base.md` B-273）……）。
  - `looser(键, 旧, 新) -> bool` 从同一张表算，`ledger.md` L-140 也用它认“这条命令是不是在放宽”。理由：以后加一个配置键、一张表，写的人想不到恢复备份这回事；表里没有它，测试当场红。
- S-103 第 6 步做这几件，做完才开工。**前四件在一个事务里**：
  - ① `approve::void_open(tx, None, ..)`：备份里没答的、答了没执行的待办全部作废；正等着它们的步骤由它在同一个事务里重来，放开以后会重新问你；“开工前先问一句”的当场换一条新的，没点头不开工（`ledger.md` L-111）。
  - ② 先调 S-157 的 `reconcile`；再把 S-128 的岗位、团队、规则、流程停回去：在同一个事务里逐条办那几条停用命令（流程只调改库的那半步 `flow_file::off`，`auto.md` W-111），`by` 是 `user:restore`；恢复出来的库里没有这个名字的跳过，已经更严的不动；这个程序认不出的命令（比它新的版本写的）也跳过、清单里点名。
  - ③ 记一条 `ops:restore {backup_ms}`。备份时没做完的任务，**第一次对外动手之前先去外面查做过没有**，查不了的问你一句 `This may already have been done after the backup`（L-111）。
  - ④ `trigger::rebase(tx)`、`channel::rebase(tx)`：备份到现在之间的事件、定时、消息不重放。它们从 ③ 取时刻，所以排在后面；要赶在第一轮 `sweep`、`watch` 和收发消息以前，因为总停不拦通知（L-81）。
  - ⑤ `grants::restore`（P-44）：备份里有、本机没有的授权，要你确认才生效。
  - ⑥ 忘记：把备份目录里那份 `forgotten.jsonl` 有、本机没有的行追加进来，再加一行 `{"op":"restore:<备份时刻>","step":"begin"}`（有一行还没 `done` 的就不加），调 `memory::reapply(core)`。
  - ⑦ 列清单，每条一个办法：缺的密钥、不在的目录、没装的包；跳过了哪些定时、哪些来源的事件，要补哪条就 `openagent trigger test <名字>`；S-128 那些。

  库里已经有这个 `backup_ms` 的 `ops:restore`，就是前四件做过了，跳过；⑤ 到 ⑦ 做几遍都一样。旧库（在 `before-restore` 里，只读查 `events`）比备份只多 `boot` 事件、和不带 `path` 的 `resumed`（开机把时间推后，R-85）的，外面什么都没发生过，① 到 ④ 都不做，待办和排着的消息留着：升级没成、自动退回就是这样。旧库打不开的（坏了，或者比这个程序新：`install.sh --rollback` 以后由旧程序来做这一步，S-109，就是这样）一律当外面发生过，① 到 ④ 照做。

**分两批做**：库、配置、`stops.json` 和 `off.toml`、授权、断电接着做，第 2A 批就有（P15-S41），`main.rs` 一进来接着做完也在这一批接上；②的岗位、团队、规则、流程，④的渠道，⑥的忘记名单，⑦里跳过了哪些事件，S-157、S-158 取严的那一半，第 4 批补上（P15-S25）；“本机没有的密钥不放回去”跟着库一起做（P15-S41）；④里 `trigger::rebase` 由写它的 P15-W24 当批接上。理由：第 1 批就开始记账、装开机服务，库坏了进救援，那时救援里要有东西能恢复；原来备份和恢复都排在第 4 批，前三批坏了只能重来。

断在每一步会怎样（每行一例测试）：

| 断在 | 留下什么 | 下一条命令怎么做 |
|---|---|---|
| 第 2 步，拷到一半 | 只有 `restore.tmp/` | 数据没动，照常用；下次恢复、清理时删掉它 |
| 第 3 步写完，一项没搬 | 两样都在 | 从第 4 步做起 |
| 旧的搬走了，新的还没就位；或者库搬了，`-wal` 没搬 | `restore.tmp/` 里还有它 | 还有旧的就接着搬，再改名就位 |
| 一项就位了，下一项没动 | `restore.tmp/` 里没有它 | 跳过，做下一项；不会把新的又搬走 |
| 全就位了，库迁移到一半 | 库还是旧版本 | 重新迁移（R-8） |
| ① 到 ④ 没提交 | 没有这次的 `ops:restore` | 整个事务重做；这之前没人开工，旧批准用不上 |
| 提交了，⑤⑥ 没做完；或者都做完了，`restoring.json` 没删 | 有 `ops:restore` | 跳过事务，⑤⑥ 从头再做一遍，结果一样 |
| `restoring.json` 删了，`restore.tmp/` 没删 | 只有 `restore.tmp/` | 恢复已经完成；当垃圾删 |

- S-152 **`openagent restore --here`：整个数据目录被换回旧的以后敲**（Time Machine 退回来的、从旧盘抄回来的、同步盘把旧的盖了回来）。不搬文件，只做 S-101 的第 6、7 步，加 S-102 的总停。
  - 备份时刻取库里最后一条不在 `boot` 流的事件的时刻：换回来以后开过一次机，多的只有 `boot`。没有 `before-restore` 可比，S-103 的 ① 到 ④ 一律做；⑥ 只调 `memory::reapply`。
  - 动手以前问 `This folder was put back to 2026-12-20 03:00. Void old approvals, skip what came in since, and start with everything stopped? [y/N]`，`--yes` 免问；Gateway、对话还开着，照 S-101 第 1 步。
  - 没有本机那份可比，三处更严：配对的人先全关着，要用的重新 `channel pair`（S-157）；授权全部要你再确认一次（P-44）；`logins.json` 里网页和程序的几项清空，撤掉过的手机、程序会跟着旧文件回来，要用的重新敲 `openagent ui`、`openagent app add <名字>`；设备的几项留着，`nodes` 里 `paired` 的都改成 `asked`，它们连上时一台一台重新问你，撤过的答 `no` 就断干净，别的不用回家重配。清单最后一行 `Anything you stopped, revoked or asked to forget after 2026-12-20 03:00 may be back. Check: openagent allow list, openagent channel list, openagent agent list`。
  - 除 `boot` 流以外，最后一条就是 `ops:restore` 的（刚做过），打印 `nothing has happened here since the last restore; nothing to do`，退出码 0。
  - 断电：先写 `restoring.json`，`{"here":true,"backup_ms":…}`，下一条命令照 S-126 接着做完。
  - 理由：文件换回去，库里旧的批准、排着的消息、没做完的步骤也跟着回来；不敲这一条，点过头的还能再用一次，发过的信会再发一遍。
- S-104 备份比程序新：拒绝，写明要装哪一版；比程序旧：照常迁移。换系统也能恢复，不带服务文件、缓存。
- S-105 备份当作外来的数据：路径不许跑出目录，符号链接不跟；包的哈希照 B-109 查。

### 11.3 带走和删掉 {#gateway-11-3}

- S-106 `openagent export --all <目录>`：会话（Markdown 和原始日志）、交付物、记忆、流程、岗位、授权、花费，不带密钥；`--run`、`--session` 只要一样。一个会话存哪几样，和 `openagent session export --to` 是同一个函数（`base.md` B-318）；临时对话不在里面。

**为什么**（全节）：正在用的库不能直接拷（https://docs.openclaw.ai/install/backups ），用 SQLite 自己的备份接口（https://sqlite.org/backup.html ）；没选全程停着写再拷：库大时要停几十秒，等着记意图的步骤会撞上钩子的 30 秒超时。**套用还是自己写**：约 700 行。
**怎么测**（`ops_backup.rs`、`crash_restore.rs`）：正常 `backup_under_load_has_every_intent`、`backup_is_the_moment_it_started`、`flipped_byte_detected`、`browser_logins_stay_out_of_the_backup`、`restore_does_not_replay_events_or_messages`、`restore_keeps_newer_forget_list`、`stops_made_after_backup_survive_restore`、`restored_human_step_asks_again`；出错 `email_sent_after_backup_is_not_resent`、`revoked_grant_stays_off`、`chat_during_restore_waits`、`every_data_file_is_classified`；断电 `restore_killed_at_every_step`、`restore_then_resume_sends_nothing_twice`；不许误伤 `writes_continue_while_backup_copies`、`restore_same_machine_keeps_grants`、`resume_lists_how_to_lift_each`、`second_backup_costs_little_space`、`chat_opens_right_after_restore`。

## 12 升级和回退 {#gateway-12}

**做完是什么样**：重跑安装命令就是升级；新版不行自动退回。

- S-107 安装脚本多四步：①新程序和它的 `packs/`（B-182）先放临时位置，跑 `openagent gateway --check-data`：拿库的**副本**（自己开一个只读连接，用 SQLite 的备份接口拷；不问 Gateway，跑着的是旧版，它答不了；**不占锁，也就不动锁文件的时间**：那是“上次活着”的时刻，动了，关机几天的待办一开机就过期，R-85）真迁移一遍、整份读配置、看每个包和流程还认不认，打印 JSON；必需的不行就不换，退出码 1；检索的模型包也在这一步下（`find.md` K-7），同号的不重下，下不到只打一行，不算失败；②把现在的 `config.toml`、`models.toml` 拷一份进 `backups/config/before-<新版本>/`（S-174），旧程序改名 `openagent.prev`、旧的 `packs/` 改名 `packs.prev`，新的就位；③装了服务或正在跑的，让它换班（S-6）；④等到 `ready`，没成的判法同 S-52 ④。没成：新版只写过 `boot` 和不带 `path` 的 `resumed`（开机推后；搬完库以后把 `gateway.lock` 的修改时间设回那份备份带着的（R-10），旧版开机自己会再推一遍），先让**新程序**跑 `openagent restore --before-upgrade --resume --files-only`（只搬文件、不开库：0.2.x 的旧程序没有 `restore`，新程序一开库又会把它升上去），再换回两样旧的；写过了就留着新的，因为旧程序打不开升过的库（R-9），打印 `the database is already upgraded, so the new version stays. Run: openagent doctor`。macOS 上换好以后把 S-57 的试读、试连再跑一遍：系统靠签名认程序，换了程序，以前点过的授权可能不算数。发布时有 Apple 开发者证书就签名，授权才留得住；没有就照旧不签，安装脚本打印 `macOS may ask again for folder and local network access after an upgrade.`
- S-108 包和新版对不上：停用它，写明缺什么，不挡升级；这是程序自己停的，你给过它的授权不收回（`base.md` B-108），换上对得上的版本接着用。旧流程、旧会话永远读得了；改过名的配置键认旧名，提醒一次。
- S-109 你自己要退：`install.sh --rollback`。库已经升上去的，它先问一句 `This goes back to the data from before the upgrade. Continue? [y/N]`，点头才用 `openagent restore --before-upgrade --files-only`（**不带** `--resume`）换回升级前那份，再换程序；不点头什么都不动。这一回新版干过活，S-103 那几件一件不能省：不带 `--resume` 的 `--files-only` 搬完**不删** `restoring.json`，并好的 `stops.json` 里照 S-102 多一条总停；旧程序起来照 S-1、S-126 把第 6、7 步做完（S-103：作废没答的待办、停回去、记 `ops:restore`、规则和渠道不重放），你看过再 `openagent resume --all`。旧程序没有 `restore` 的（S-107 说的那种）不许这样退：打印 `this older version cannot take the data back safely; keep the new version, or run: openagent restore --before-upgrade`，退出码 1，什么都不动。0.3.0、0.4.0 有 `restore`，可还不会把 `stopped.json` 里的岗位、团队、规则、流程停回去（S-103 ② 从 0.5.0 起才有）：退回它们的（看 `openagent.prev --version`），退完把那几条命令打出来：`the older version will not stop these again; run these before: openagent resume --all`，下面一行一条，例如 `openagent agent pause scout`；一条都没有就不打。理由：升级以后才停的，一放开又跑起来，等于没停。S-107 自动退回的那次照旧带 `--resume`、照旧删：新版什么都没干过。单独敲 `openagent restore --before-upgrade` 也是用升级前那份：同 S-101，清单里只有 `stops.json`、`off.toml`、`runner.db`；升级后的库挪到一边，不删；忘记的、停掉的照样算数。
- S-174 **退回去以前，先让旧程序读一遍现在的配置。** `install.sh --rollback` 换程序以前跑 `openagent.prev gateway --check-data`，只看它报的配置那一段。读得懂，配置不动，一句不问。读不懂，列出它不认的每个键和行号，再问 `The older version cannot read your settings: unknown key 'net.proxy' (config.toml:14). Go back to the settings from before the upgrade? Your current file is kept. [Y/n]`：回车，把现在的两份搬进 `backups/config/after-<新版本>-<时间>/`，放回 S-107 ② 存的那份，打印搬到了哪；答 `n`，什么都没换，退出码 1，你把点名的几行改掉再敲一次。旧程序没有这条命令的（退出码 2），前半句换成 `The older version cannot check your settings.`，照样问。次序是先配置、后程序，都是改名；断在中间，再敲一次 `--rollback` 接着做，已经就位的跳过。`gateway --check-data` 从 0.5.0 起才有，所以退回 0.4.0 的只听得到后一句，点不出键和行号。S-107 自动退回的那次不用查：新版还没让你改过设置。理由：升级后用了新版才有的键，旧程序一见到不认识的键就报错（B-79），`last-good` 那份也是新版存的，于是进救援，什么都不跑。
- S-110 每次发版存一份这一版真跑出来的数据目录当样本，放在 `tests/data/compat/v<版本>/`（`home.tar.gz`、写着各有几条的 `counts.json`、这一版真发过的请求和回复 `requests.jsonl`，由 `tools/keep_sample.py` 做，P15-D20）；打过标签的那一版不许重存，没发出去的可以；以后每版都要能打开所有旧样本，条数对得上。不自动升级，不自动联网查新版。
  - D20 留样时按《04》AUD11 正式包口径把假端独立收件簿和受控关联表分别封存在同版样本旁，绑定版本与样本摘要，逐请求保留独立编号、实收时刻、重试序和用量或无用量标志。只用合成数据，不留正文、凭据或授权头，沿用大小、泄漏和禁止重存检查。`requests.jsonl` 仍只作老客户端回放。旧账只作冻结基线，X01、X19 另以两份实证逐段核查。历史证据不全标未核，禁止倒填或宣称全程通过。
- S-163 **老客户端的请求，在干净的主目录里重放。** 每一版的 `requests.jsonl` 各起一个空的主目录、一个新版 Gateway 和假模型（`tests/data/compat/script.json`），照原来的次序一条条发，信封原样，只把请求里引用的编号换成这一次对应那条回复里给的（第几条回复的哪个字段给过这个编号，脚本先扫一遍记下来）；`root` 这类写着目录的，换成测试在这台机器上现建的：样本录在 Linux 上，那个目录别处没有，`/tmp/…` 在 Windows 上连全路径都不算。旧数据目录上不重放：命令编号都收过，只会拿回存着的旧回复，测不到新程序。
  - 比什么：成败和 `err.code` 一样；记录里有的字段都还在、类型不变，新的可以多；编号、时刻、用时、花费、目录只比类型，别的值要相等。一条 `incompatible` 都不许有。
  - 理由：手机、网页、你写的程序不会和 Gateway 同一天升级。少一个字段、换一个类型，旧的那头就打不开。
- S-144 `openagent update`：你敲了才联网。问发布页最新是哪一版，打印 `0.5.0 -> 0.5.1  what changed: <网址>`，点头以后下那一版自带的安装脚本来跑，后面就是 S-107 那几步；`--check` 只看不装。私有仓库借你 `gh` 的登录。第一次装照旧是一条命令（`install/README.md`：macOS、Linux 用 `curl`，Windows 用 PowerShell，都带校验值）。Homebrew、winget、npm 三个入口等仓库公开再加：它们只是指向同一份发布包的一小段说明，现在是私有的，写了别人也下不到。

**为什么**：OpenClaw 出过先迁移后验证、回退打不开（https://github.com/openclaw/openclaw/issues/157846 ），45 个定时任务有 44 个没进新库（https://github.com/openclaw/openclaw/issues/90072 ）。**现有代码**：`install/install.sh` 已经是原子放置，重跑即升级。**套用还是自己写**：Rust 约 200 行，两个脚本各约 60 行。
**怎么测**（`ops_upgrade.rs`、发布冒烟）：正常 `every_old_release_opens`；出错 `mac_access_is_checked_again_after_upgrade`、`broken_new_version_rolls_back`、`rollback_does_not_bring_back_forgotten`；断电 `power_loss_between_swap_and_start`；不许误伤 `old_pack_disabled_not_blocking`、`slow_migration_is_not_a_failure`。

## 13 另一台机器和服务器 {#gateway-13}

**做完是什么样**：放到服务器上，本机合上盖，活照干。

- S-111 `openagent rpc`：标准输入一行一个信封，转给那台机器的 Gateway，回答一行一个。`task submit` 的 `root` 以 `~/` 开头的，先换成这台机器的家目录：发的人不知道它在哪。先报一行 `{"v":1,"hello":{version, protocol, min_protocol, caps, host}}`。除了 `cmd` 还有 `{id, watch}`、`{id, get: <交付物>}`、`{id, put: {session, name}}`，文件按 256 KiB 一块：`{"id":"…","chunk":{"seq":0,"base64":"…","last":false}}`。日志写标准错误。输入断了就退 0，**Gateway 和任务不动**，重连带 `after` 续。
- S-112 登录脚本会先吐欢迎词：连的那一方（`Remote::stdio`）跳过 `hello` 之前的行，最多 100 行、10 秒。
- S-113 能 ssh 进来的就是主人，`by` 可以是 `User`；当远程执行端用时 C 发的是 `Session`，不能替你批（R-23）。能力看 `hello.caps`，授权、预算、待办、回执还是约定第 7 节那一套。
- S-114 `docs/protocol/server.md` 写怎么装，照抄能跑（每个代码块第一行写在哪敲：`# on the server`、`# in the container`、`# on your computer`；要你自己填的写成 `<server>` 这种尖括号，别的一个字不用改。有一条检查把它从头敲一遍）：普通用户、安装、`setup --yes`、`service install`；容器里前台跑 `openagent gateway`，数据目录挂卷，不开端口，用 `docker exec -i <容器> openagent rpc` 连。容器本身就是边界，里面多半起不了 `sandbox`：`openagent setup` 认出在容器里（`box.md` E-110），第 3 步直接把 `preset = "free"` 当默认项问一句，文档里写上这一步。云主机上再写一句：命令问得到 `169.254.169.254`，机器绑了云身份的，照 `box.md` E-203 那条 `iptables` 挡住。没有桌面的，体检提醒你接一个渠道（6.1 的 `channels`）。

**套用还是自己写**：加密、登录全用 ssh；约 200 行。**怎么测**（`rpc.rs`，用管道；每晚在两个容器之间真走一次 ssh）：正常 `file_round_trip`；出错 `banner_lines_skipped`；断电 `link_drops_midtask_then_resume_no_gap`；不许误伤 `closing_ssh_keeps_task_running`。

### 13.1 设备连进来的几条路 {#gateway-13-1}

**做完是什么样**：设备能上网就连得进来，隔着 nginx、Cloudflare 一夜也不断。它的令牌只开得了它自己那几条路。

**怎么做**（`agent-gateway/src/node.rs`）：别处的 Mac 主动连这个 Gateway 的网址（`public_url`，2.4 节那三条路都行）。配对、撤、离线怎么办在 `connect.md` 11.1，线上说什么在 11.4；这里只管 HTTP。

- S-187 六条路，都在 `/v1/node/` 下面：

| 路径 | 收什么 | 成了回什么（外面都包 `{"v":1,"ok":…}`） |
|---|---|---|
| `POST join` | `{"v":1,"code":"K7TQ-29FM","key":"<令牌的 sha256>","os":"macOS 26.2","app":"openagent 0.4.0","tools":[…]}`，最多 1 MiB，不要令牌 | `{"name":"mac"}` |
| `GET line` | 请求头 `x-openagent-node: 1`，就是协议号 | 推送，S-189 |
| `POST say` | 一列话，空列就是“我还在”；最多 4 MiB | `{"ignored":["oa-…"]}`：不认得的编号 |
| `POST files` | `{"call":"oa-3f…","name":"a.pdf","path":"~/Downloads/a.pdf","type":"application/pdf","bytes":3250586,"sha256":"…"}` | `{"file":"f-9c1e…","have":0,"part":1048576}` |
| `PUT files/<file>/<第几块>`、`GET` 同一个地址 | 这一块的字节，从 0 数，最后一块可以短；`GET` 是取主程序交给设备的 | `{"have":1}`，收齐又对过 sha256 的多一个 `"done":true`；`GET` 直接回字节 |
| `POST leave` | `{}` | `{}`，等于这头撤了它（`connect.md` C-189 的 ① 到 ③，连接文件留着） |

  错误照 S-14 的信封；块号不对是 409，`err` 里多一个 `"have"`；`<file>` 不认得（这头重启过）是 404 `no such file: f-9c1e…`，设备重新 `POST files` 接着传。`v` 不是 1：426 `this gateway speaks device protocol 1; the device sent 2. Update openagent on the older one.`；以后有了 2，1 照 S-118 再答两个小版本。一台同时最多 8 个请求（那条线不算），多的 429。理由：设备不走 `POST /v1/cmd`，所以拿着它的令牌也发不出一条命令。
- S-188 **认设备。** 令牌由设备自己造，32 字节随机数写成 64 个十六进制字符，只交上来它的 sha256，这头从来没有原文。`join`：① `node::join` 那个事务；② 往 `logins.json` 加一项：`node`（名字）、`gen`、`os`、`ver`（系统、版本）、令牌的 sha256、建立和最后用的时间；③ 回话。同一把令牌再来，照样回成功，缺的那一项补上；码用没用过、是不是当初那把令牌，只由 `node::join` 说（`connect.md` C-187 的表），401 `this code was already used`。码错一次算一次没带对令牌（S-25）。
  - 带 `node` 键的令牌去别的路径：403 `this token is only for device "mac"`；别的令牌（连 `gateway.token`）来 `/v1/node/`：403 `only a paired device may use this address; pair it with: openagent node pair <name>`。30 天没用不作废：家里那台可能两个月没开。
  - `say`、`files` 只看令牌和内存里的 `Lines`，不查库；接线那一刻、门铃响的时候（`Core.bus`）才问 `node::check`。
  - 那一项记着 `gone`，或者 `check` 答 `Gone`（顺手给那一项记上）：401，`err` 里多一个 `"node":"gone"`。设备只有见到这一个词才删自己的令牌，所以拿不准的一律不写：**没见过的令牌是一句平常的 401**，它留着令牌接着试；`logins.json` 不见了、读不懂，还在启动、在救援里，都是 503。理由：写错一次，家里那台就要等人回家才接得回来；云主机重装、还没恢复备份的那几分钟，正好谁都没见过。
- S-189 **那条线。** 推送，写法同 S-17：一句一行 `data: <JSON>`，每 15 秒一行注释；头带 `Cache-Control: no-store`、`X-Accel-Buffering: no`。不写 `id:`，不续传：断了以后哪件做过，是按编号问出来的（`connect.md` C-191），把旧话再放一遍反而会做两次。第一句是 `hello`；开着的时候 `check` 的答案变了，`Ready` 再发一次 `hello`，`Gone` 发 `{"bye":"removed"}`（还没点过头的是 `refused`）、关线。
  - **在不在，看上来的东西**：45 秒里一句话（空的也算）、文件的一块、正在收的请求，一样都没有，这头才当它断了、关线。网慢的时候一份大结果要传一分钟，不能当它没了。理由：电脑睡着，连接不会报错，往下写还能写进缓存十几分钟。没活的时候一分钟来回各 4 次、几十个字节，不碰库。
  - 一台一条：新的接上，老的收到 `{"bye":"replaced"}` 就关。排着没发出去的最多 1,000 句，再多就断，让它重连。开着的线一直订着门铃，也就算 `runner.md` R-100 的“连着的订阅者”。停机发 `{"bye":"closing"}`（S-21）。
  - 15 秒够短：nginx “By default, the connection will be closed if the proxied server does not transmit any data within 60 seconds.”（https://nginx.org/en/docs/http/websocket.html ），Cloudflare 是 125 秒（https://developers.cloudflare.com/fundamentals/reference/connection-limits/ ）。
- S-190 **设备也能开机就连。** `openagent service install --node`：第 5 节那张表再来一份，名字换成 `openagent-node.service`、`dev.openagent.node.plist`、计划 `openagent-node-<账号>`（留下的那份文件是 `openagent-node.xml`），跑的是 `openagent node --service`；`status start stop uninstall` 带上 `--node` 就是管它。两份能同时装，谁也不碰谁。`node join` 点过头以后问一句 `Keep this device connected after a restart? [Y/n]`；`--service`、`--no-service` 免问，没有终端不装，打 `To keep it connected after a restart: openagent service install --node`。
  - 起来先把给出去的文件夹各试读一次（3 秒，S-57 的 `read_dir`），结果写进 `node/status.json`；`join` 装完等它写好，读不到的打 S-57 那句 `openagent cannot read ~/Downloads in the background. …`。理由：macOS 上后台进程头一次读“下载”要你去点一下，不说的话，人已经在外地才发现。
  - 断电：先写文件再登记，断在中间再敲一次。被撤掉的设备自己停用这份服务（`connect.md` C-197）。

**套用还是自己写**：路由约 230 行，开机服务约 70 行。**怎么测**（`http_node.rs`、`cmd_node.rs`）：正常 `line_beats_and_says_hello`；出错 `gone_is_said_only_when_sure`；断电 `join_twice_with_the_same_token_is_fine`；不许误伤 `quiet_line_lives_behind_a_60_second_proxy`。

## 14 给别的程序用 {#gateway-14}

**做完是什么样**：十分钟写出一个能发任务、收事件、取结果的小程序。

- S-115 `docs/protocol/README.md` 写怎么连、信封、推送、错误码、版本规矩；`samples/<对象>.json` 里**每条命令一份真的请求和回复**，就是接口说明本身。它从 `agent-client/src/samples.rs` 生成（R-138，加了命令没给样例就编译不过）；测试重新生成一遍，读成 `Cmd` 再写回去，都必须一样。
- S-116 JS：`clients/js/openagent.js`，一个文件、没有依赖，浏览器和 Node 都能用：`connect({url, token})`、`call(cmd)`、`watch({after, filter}, fn)`（自动重连）、`upload`、`link`。放在别的来源的网页里用，先登记来源（S-151）。Rust：`agent-client`（归 R）。
- S-117 例子：发任务、边做边收、取回文件，Rust、JS、Python、`curl` 各一份，在 `docs/protocol/examples/`，CI 里对着假模型真跑。令牌都是 `openagent app add` 发的（S-23）。
- S-118 字段只加不改；要去掉的先留两个小版本；不兼容才加 `protocol`。加了新的 `protocol`，旧的至少再答两个小版本，`min_protocol` 这期间不动：0.6.0 加的，0.6、0.7、0.8 都还答旧的，0.9.0 起才许不答。哪个 `protocol` 从哪一版开始，记在 `docs/protocol/README.md` 的一张小表里，测试照它查。理由：命令行、网页、另一台机器不会同一天升级。

**套用还是自己写**：约 300 行 JS；样例约 100 份。**怎么测**（`protocol_samples.rs`、例子作业）：出错 `unknown_field_named_in_error`、`min_protocol_cannot_rise_too_early`；断电不涉及；不许误伤 `client_ignores_new_fields`。

## 15 支持范围表 {#gateway-15}

**做完是什么样**：每次发版带一张表，写着在哪些系统、模型、活上真的验过。

- S-119 `docs/protocol/support/build.py` 从三处拼出 `SUPPORT.md`，CI 重算比对，**不能手改**：①各系统作业的结果；②`evals/evidence/`（《04》第 14 节那 13 项，一次运行一行；模型、题目、日期、提交从里面取，次数和通过数由脚本数）；③`target/box-report/<系统>-<环境>.json`（E-169；场景那几题也写在里面，`verify.md` V-79）。`not_run` 照 `not tested` 写。表分四节：系统、模型、隔离、任务类型。任务类型从②取：`build.py` 里一张小对照表写明哪个题集算哪一类（《04》13.3 的三类真任务，加基础、场景两套）。
- S-120 表头写一行 `Checked at commit <提交>`，发版前用 `build.py --commit <候选提交>` 重出一次；`--check` 用表头里那个提交重算，不看现在是哪个。三种状态：`tested`（就是表头那个提交，写次数和日期）、`older`（以前的版本验过）、`not tested`（找不到证据）。
- S-121 固定写进去：已知限制（各份设计的限制表、2.3 节那条）、怎么退回上一版。某个平台的隔离场景（SB01–SB18）没全绿以前，那一行必须是 `Do not run code you do not trust here.`
- S-122 表嵌进程序：`openagent doctor` 第一行说这台机器属于哪一种，网页健康页也能看。只说明，不拦。要发的程序在过门以前就编好了（《04》13.1），所以这一行末尾写 `; the final list is SUPPORT.md on the release page of v<版本>`，过门以后出的那份附在发布页上。

**套用还是自己写**：Python 约 200 行。**怎么测**（`test_build.py`、`test_table.py`）：正常 `no_evidence_means_not_tested`、`every_tested_row_has_evidence`；出错 `hand_edited_table_fails_ci`；断电不涉及；不许误伤 `untested_platform_still_runs`。

## 16 终端也走 Gateway {#gateway-16}

**做完是什么样**：同一个聊天，终端、网页、手机哪边都能接着说；关掉终端，它接着干。

**怎么做**

- S-139 **Gateway 开着，终端就接进去**。`openagent` 一进来看 `gateway.json`：它 `/health` 答 `ready` 的，会话由 Gateway 开（`session new`），终端只收键盘和画；没有、还在启动、在救援里、写了 `--safe` 或 `--pack` 的，照旧在自己进程里，开头那行写明为什么：它坏了，你正要用这个终端修它。**Gateway 读不到这个目录的，也在自己进程里**：macOS 的“文件与文件夹”按程序给，终端有、后台没有（S-57）；`session new` 先列一下这个目录，3 秒没回或者没权限就回 `unavailable`，终端照旧开，开头写 `The gateway cannot read this folder, so this chat runs in this window only.` 和去哪里点。`[gateway] terminal = "auto"`（默认）、`"always"`（没开就拉起来）、`"never"`；只这一次不要用 `--local`。`-p`、标准输入不是终端的，永远在自己进程里。开头一行写明是哪种：`gateway: this chat is also on the web and on your phone` 或 `this window only; type /gateway to share it`。
  - 理由：装了手机、网页、定时的人，Gateway 一直开着，走同一份就不会“终端里的到网页上看不了”；只想在命令行里用、在 CI 里跑的人，不用多一个进程；一期的旧测试也一条不用改。OpenClaw 也是连得上就走 Gateway，连不上就在本地跑（https://docs.openclaw.ai/web/tui ）。
- S-140 **接着别处的聊**：`openagent --resume` 不写编号时列最近的聊天，不分在哪开的，每行写 `terminal`、`web`、`telegram`；选一个就接上，先补最近 50 条，再接实时。写的编号是任务里某一步的，也这样接，答的、说的都交给那一步的工人（`runner.md` R-218）。几边同时开着都看得到逐字的回答；谁说的话都按先后排（`route.md` M-95），回话除了推给连着的，还送回最后那句来的地方（`connect.md` C-138）。手机上换一个聊天用 `/chats`、`/open`（C-147）。
- S-141 `/gateway`：在自己进程里聊到一半，敲它就搬进去：等这一轮停稳 → `close` → 找到或拉起 Gateway → `session new {from}`（同一个编号接着写，不抄）→ 接着聊。搬不成就留在原来的里面，说为什么；断在中间，日志是完整的，`openagent --resume <编号>` 两边都打得开。
- S-142 **画法和按键一样**：终端的画面从“一个来源”读事件，来源有两个：自己进程里的会话、Gateway 推来的（S-19，同一种事件），画的代码一份。批准的菜单、`/` 命令照旧（`base.md` 13.3）：改会话的那几条（`/model /compact /fork /retry /preset /undo /memory /keep /sources`）发对应的命令，只管画面的（`/help /clear`）在本地办。工作目录、`PATH` 和名单里的环境变量随 `session new` 带去，和派后台任务一样（约定 3.1）；命令行上写的开关（`--model`、`--effort`、`--preset`、`--env`、`--project` 这些）也都带去，效果和在自己进程里一样，`--private` 带成 `memory: false`（`runner.md` R-223），`--temp` 带成 `temp: true`；缺的密钥照 1.2 节问。正在跑时的回车、Alt+回车、`/queue` 也一样（`base.md` B-252），发 `session send`，`mode` 是 `steer`、`queue`。
- S-143 **关窗、断线**：Ctrl-C 停这一轮，发的是 `session cancel {back: true}`，排着没送的退回输入行（`route.md` M-95、`base.md` B-253）；没在跑时按 Ctrl-C、Ctrl-D 或关掉窗口就走，活接着干，还在跑的打一行 `Still working in the gateway. Come back with: openagent --resume <编号>`。Gateway 重启或断线：带着最后的序号重连，期间打一行 `reconnecting…`，30 秒连不上就说 `the gateway is not answering; open this chat here with: openagent --resume <编号> --local`，退出码 7。

**为什么**：不把终端改成“必须有 Gateway”：它坏了，修它的人正需要一个能用的终端。**现有代码**：`crates/agent-cli/src/interactive.rs`、`feed.rs` 的画面和按键照用。**套用还是自己写**：约 420 行。

**怎么测**（`chat_gateway.rs`，真的 Gateway 进程加假模型，伪终端）：正常 `terminal_joins_a_running_gateway`、`web_goes_on_with_a_terminal_chat`；出错 `gateway_dies_and_comes_back`；断电 `cut_while_moving_in`；不许误伤 `no_gateway_means_nothing_changes`、`one_shot_never_touches_the_gateway`。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 网页上导入，一份最多 2 GiB（S-194） | 一次上传写满盘 | 特别大的导出 | 2 GiB | 命令行 `openagent session import <文件>` 不限大小 | `same_import_twice_is_harmless`、`closing_the_tab_is_not_closing_the_chat` |
| 只听本机（S-22） | 别的机器 | 手机、别的电脑 | 开 | `ui --at`、`public_url`、`listen` | `ssh_forwarded_port_works` |
| 查 `Host`、`Origin`、令牌（S-22、S-151） | 别的网页、账号 | 你自己写的网页 | 开 | `openagent app add <名字> --origin <来源>`；`public_url` | `public_url_origin_accepted`、`listed_origin_page_works` |
| 你写的程序没多给就只派活、只看自己派的（S-149、S-150） | 一把漏出去的令牌替你点头、改设置、读全部对话 | 要批准、要看全部的看板 | 只管 `app add` 的 | `--allow approve,see-all,owner`、`--project`、`--max-data private` | `app_does_everything_it_was_given` |
| 外面的通知一条最多 10 MiB、同时收 16 个（S-137） | 几个很大的正文把 Gateway 撑爆 | 正文更大的；一下子来很多条 | 开 | 大的存成文件，通知里写地址；多的自己排队，不用管 | `burst_of_hooks_waits_its_turn` `big_hook_body_within_rule_limit` |
| 连错限速（S-25） | 乱试 | 配错令牌的脚本 | 一分钟 10 次 | 带对令牌就不受限 | `wrong_tokens_never_lock_out_owner` |
| 网页令牌会作废（S-3、S-124） | 占了端口的程序拿走令牌；丢了很久的旧令牌 | 一个月没开控制台的 | 端口被占过，或 30 天没用 | 再敲一次 `openagent ui` | `browser_in_use_stays_signed_in` |
| 网页成品关在框里（S-15） | 成品里的脚本外传 | 要联网的成品 | 开 | `Allow network for this file`；下载后自己打开 | `html_artifact_interactive_works` |
| 外部图片先不显示（S-31） | 用图片地址带走数据 | 正文配图 | 开 | `Show image`；`Show all in this chat` | `attached_images_render`、`external_image_shown_by_click` |
| 私人内容先遮住（S-38） | 旁人看见 | 你自己看 | 开 | `Show`、`Show private`、`Always show on this device`、`[ui] mask_private = false` | `normal_content_not_masked`、`always_show_survives_reload` |
| 会话发来的 `ops` 分三档（约定第 7 节） | agent 改自己的规矩、替你点头 | 让它帮你配、帮你清磁盘 | 开 | 点那条待办；只有你能做的几样，自己敲命令 | `session_can_read_status_and_doctor`、`session_clean_becomes_one_click` |
| 重启后钥匙换了先问（S-123） | 悄悄记到别的账号上 | 你自己换过的钥匙 | 开 | 点 `use the current one`，答一次管全部 | `same_key_two_terminals_no_ask` |
| 坏了的那一样先停用（S-66） | 反复撞同一个坏东西 | 刚好又好了的 | 开 | 每分钟自己复查；`doctor --probe` 马上查 | `recovered_part_comes_back_by_itself` |
| 救援里不开工（S-72） | 带着坏配置乱跑 | 等着的活 | 出事才有 | 修好自动出来；对话照常 | `fixed_config_recovers_without_restart` |
| 快满时不开新活（S-93） | 写到一半没地方 | 不占地方的小活 | 不到 `min_free_gb` 的四分之一（512 MB） | 腾空间；`min_free_gb = 0` | `chat_works_when_low` |
| 恢复后全停（S-102） | 旧活重做、重发 | 想马上接着用 | 开 | `resume --all`；`restore --resume` | `restore_resume_flag_starts_at_once` |
| 整个目录换回旧的，授权和登录都要重来（S-152） | 撤掉的手机、收回的授权跟着旧文件回来 | 你就想接着用 | 敲了 `restore --here` 才有 | `allow confirm`；`openagent ui`；`resume --all` | `saying_no_to_here_changes_nothing` |
| 备份以后停的还停着（S-128） | 停掉的又自己跑起来 | 你就想回到没停的时候 | 开 | 清单里每条都有放开的命令 | `resume_lists_how_to_lift_each` |
| 恢复时权限取严的那份，本机没有记录的先关着（S-157） | 撤过的手机、删掉的包、收紧的设置跟着旧备份活过来 | 换新电脑，要多点几下 | 开 | 清单里每条都有放开的命令，能一起贴 | `unchanged_rights_come_back_as_they_were` |
| 恢复没做完先不开工（S-126） | 读到半新半旧的数据 | 那一两分钟里想开对话 | 开 | 等它做完；断过电的，敲任何命令 | `chat_opens_right_after_restore` |
| 设备的令牌只开 `/v1/node/`（S-188） | 那台丢了，捡到的人翻你的任务、派活 | 想在那台上也派活、看任务 | 开 | 那台上另敲一次 `openagent ui`，或 `openagent app add` | `other_tokens_work_as_before` |
| 诊断包只收名单（S-63） | 带出私人内容 | 少了线索 | 开 | `--with-log <任务>` | `bundle_enough_to_find_seeded_bug` |

## 要别人提供

骨架里先放：`Mode`、`GatewayOpts`、`OpsCmd`（连 `BackupOp ConfigOp LinkOp`）、`Item`、`Fix`、`CleanAsk`、`Made`；`ops::finish_restore`、`gateway::here` 空函数；1.1、1.2、2.1、5、6.1、9.1 节代码块里的类型和函数（函数体 `stub!("<卡号>")`；第 3 批另放一个空的 `node.rs`，答 503；例外：`ops/env.rs` 的 `need` 回空、`taken` 什么都不做、`by_session` 原样交回、`doctor` 回空、`ignore_hangup` 回 `Ok`、`push` 两个回 503；第 4 批放 `Control::browser`（默认答 `unavailable`）、`Remote` 发它的那一半、`http.rs` 转给 `screen.rs` 的一行（空函数回 503）、空的 `ui/browser.js`），`os_service::{place, sh, read_dir, dial}`、`doctor::quick_check`、`os_limits::{get, set}` 用 `seam!`、`via!` 包好（体检的十二项不用包：各是 `health` 表里的一行，测试给自己的几行就换掉了）；`ops/mod.rs` 的四个函数写全，只按动作转给 `status doctor bundle config env link` 各文件，`trace` 转给 `trace/view.rs` 的 `reply(rd, ask)`，`shutdown` 答 `{}`，别的动作答 `not built yet`；`cmd/*.rs` 的分派；`crates/agent-cli/src/os_limits.rs` 和它的测试（第 1 批，空函数什么都不做）；`ui/vendor/marked.mjs`（第 4 批）；第 4 批另有 2.6 节代码块里的（`rights::check` 先回 `Ok`）、`AppSet` 和 `LinkOp` 多的三个、`cmd/app.rs`、`trace/push.rs`、`SessionCmd::Send` 的 `session` 改成可省、`peers` 的 `project` 一列。

第 4 批骨架还要放 P15-S22、P15-S25、P15-S26、P15-S27 说明里写的签名，`ops::os_disk::free`、`ops::clean::measure` 包 `seam!`。

别的都已经在各自的文件里（`runner::core`、R-98、B-204、W-111、L-48、`act.md` 5.3 和 `memory list` 的 `level`、B-115）。还要接的：

| 归谁 | 要什么 |
|---|---|
| E | `env::keep_files(first, now)`、`env::files() -> Option<(u64, u64)>`，起 shell 命令时恢复原来的软上限（S-131）；Windows 起子进程一律加 `CREATE_NO_WINDOW`（S-5）；`env::ssh_agent`、`workspace::can_clone` 已经有了 |
| R | `Control` 带着命令编号的走法（信封整个交进去，不然 S-14 去不了重）；`Remote::look(dir) -> Result<Option<(Health, Remote)>, ApiError>`（`discover` 就是它去掉 `Health`；`connect` 要看 `state`、`doing`、两个协议号）；`StopSignal`（能克隆，记着停了几次）、`ExitWhy { code: u8, say: Option<String> }`；`DirLock` 能克隆（救援时手里还得有锁）；只读又要 `Core` 的一档（`ops status doctor`） |
| C | `channel::hook(core, name, HookReq) -> Option<HookReply>`（2.1），真的在第 4 批，以前是答 `None` 的空函数 |
| R | `task::{trim_loose, one_off}`（R-156）、`doing` 满 5 分钟那条通知（R-1），都已经写了 |
| W、N、M | `trigger::full`；`memory::missing_list`；`agent_std::compact::note`，都已经写了 |
| D | CI 装三种浏览器和 `pytest`（批 4 骨架）；S-107 的发布冒烟和例子作业（P15-D21）；S-110 的样本（P15-D20）；每晚的 Collector（P15-D28）；有证书时给 macOS 的程序签名（S-107） |

## 要改约定

前面的都已收进约定（2.6 节的也是）。这一轮多两样：第 3 节 `nix` 的特性加 `resource`（S-131，只有 `agent-cli` 用）；第 15 节 S 行加 `gateway::here`，C 行加 `channel::hook`，E 行加 `env::{keep_files, files}`。

## 拿不准

- Windows：不提权建任务、闪不闪黑窗、关终端会不会带走后台进程，没试过（试验 T11，P15-S06：另看 Gateway 连跑 10 条 `git status`，没有窗口出现）。不过就换一种不用提权的登录自启：登录那一下改写 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`，计划任务只留每 5 分钟那个触发，`stop` 把那一项一起拿掉、`start` 放回去；用例一条不改，只换任务文件的样本。还不过，停下告诉 owner。理由：开机就在是答应过的。
- macOS 上局域网授权弹不弹窗、换了没签名的程序要不要重点一次，没有真机试过；P15-S06、P15-S29 的证据里看。
- 三种浏览器画 50 个节点的图，要先跑试验 T13（`P15-G08` 放网页文件以前）：都没有报错，五个文件原样放；不然换成拿这五个打好的一个，三种再开一遍；还不过，停下告诉 owner。手机 Safari 何时断开长 `fetch` 没查到，靠 45 秒重连兜住。
- 段名和字段名对着 v0.1.0 的登记表逐个核过（2026-12-23，https://github.com/open-telemetry/semantic-conventions-genai/blob/v0.1.0/docs/registry/attributes/gen-ai.md ）。它还标着 Development，会改名：换版本时只改那个常量和这张表。
- “死在哪一段”按最后一条事件推，会归错；先拿 30 个造好的失败核对。
- 5 次崩、2 GB、3 秒、180 天按常识定，跑一周再调。“定住一刻”停写多久没量过。

## 卡片草稿

```json
[
{"id":"P15-S01","title":"本地接口和鉴权","stage":"1","tier":"strong","size":"L","owns":["crates/agent-gateway/src/http.rs","crates/agent-gateway/src/auth.rs"],"tests":["http_api.rs","http_auth.rs"],"after":["骨架1","P15-R06"],"covers":["API-02"],"what":"2.1（文件、登录、取图除外）、S-22、S-23、S-25 到 S-27"},
{"id":"P15-S02","title":"推送","stage":"1","tier":"strong","size":"M","owns":["crates/agent-gateway/src/push.rs"],"tests":["http_push.rs"],"after":["P15-S01","P15-R07","P15-R22","P15-M13"],"covers":["API-02"],"what":"2.2，含压缩那条的 `text`"},
{"id":"P15-S03","title":"找到和拉起 Gateway","stage":"1","tier":"strong","size":"L","owns":["crates/agent-gateway/src/connect.rs","crates/agent-gateway/src/os_spawn.rs"],"tests":["gateway_connect.rs","os_gateway_spawn.rs"],"after":["P15-S04","P15-R23"],"covers":["API-02","OPS-02"],"what":"S-4 到 S-6、R-98、R-99；S-132 里 `connect` 那一半、S-133 里等着的那句；换新的那个函数（命令行的 `--replace` 归 P15-S09）","os":["linux","macos","windows"]},
{"id":"P15-S04","title":"gateway 命令","stage":"1","tier":"strong","size":"L","owns":["crates/agent-gateway/src/mode.rs","crates/agent-cli/src/cmd/gateway.rs"],"tests":["gateway_boot.rs","crates/agent-cli/tests/cmd_gateway.rs"],"after":["P15-B10","P15-R05","P15-S01"],"covers":["OPS-02"],"what":"S-1 到 S-3（网页令牌作废那句归 P15-S10）、S-171、S-7、`gateway::here`（S-132）、S-71 里“不退出”那一半、S-73 的 `boots.json`"},
{"id":"P15-S05","title":"五段计时","stage":"1","tier":"strong","size":"S","owns":["crates/agent-runner/src/trace/spans.rs"],"tests":["trace_spans.rs"],"after":["骨架1","P15-R03"],"covers":["OPS-06"],"what":"9.1"},
{"id":"P15-S39","title":"openagent trace：一个任务每一步","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/trace/view.rs","crates/agent-runner/src/trace/why.rs","crates/agent-cli/src/cmd/trace.rs"],"tests":["trace_view.rs","crates/agent-cli/tests/cmd_trace.rs"],"after":["P15-B53","P15-R12","P15-S03","P15-S05"],"covers":["OPS-05","OPS-06"],"what":"9.2（走进子任务、送达那一段归 P15-S23），R-116 归这里"},
{"id":"P15-S06","title":"开机服务","stage":"1","tier":"strong","size":"L","owns":["crates/agent-cli/src/cmd/service.rs","crates/agent-runner/src/ops/os_service.rs"],"edits":["crates/agent-cli/src/cmd/doctor.rs","crates/agent-cli/src/cmd/gateway.rs","crates/agent-gateway/src/connect.rs","crates/agent-runner/src/parts.rs"],"tests":["service_files.rs","os_service.rs"],"after":["P15-R12","P15-R20","P15-S07","P15-S09","P15-E12"],"covers":["OPS-02"],"what":"第 5 节，含 S-57 的试读和局域网试连（`doctor` 也调）、S-170 的代理、S-172 里命令打的那一行；写文件、调系统命令在 `ops/os_service.rs`，`--fix`、引导、健康页也用它","os":["linux","macos","windows"],"evidence":["试验 T11：`windows-2025` 上不提权，任务能建、能起；再在真机看有没有黑窗，包括 Gateway 连跑 10 条 `git status` 时。不过就换“拿不准”里写的那种登录自启，用例照过；还不过，这张卡不合并，停下告诉 owner"]},
{"id":"P15-S35","title":"能同时打开的文件数","stage":"1","tier":"normal","size":"S","owns":["crates/agent-cli/src/os_limits.rs"],"edits":["crates/agent-cli/src/main.rs","crates/agent-cli/src/cmd/gateway.rs","crates/agent-gateway/src/connect.rs","crates/agent-runner/src/ops/doctor.rs"],"tests":["crates/agent-cli/tests/os_limits.rs"],"after":["P15-B33","P15-E03","P15-R24","P15-S07"],"covers":["OPS-02"],"what":"S-131","os":["linux","macos"]},
{"id":"P15-S07","title":"体检十二项","stage":"1","tier":"normal","size":"L","owns":["crates/agent-runner/src/ops/doctor.rs","crates/agent-runner/src/ops/status.rs","crates/agent-cli/src/cmd/doctor.rs"],"tests":["ops_doctor.rs","crates/agent-cli/tests/cmd_doctor.rs"],"after":["P15-B15","P15-S03","P15-E16","P15-S05","P15-R46"],"covers":["OPS-04"],"what":"S-60（含 `full` 才扫库）、S-177、S-62、S-136、S-66 的 `stops`；`--probe` 里后几批才有的先记 `off`"},
{"id":"P15-S44","title":"这个任务用哪把钥匙","stage":"1","tier":"strong","size":"S","owns":["crates/agent-runner/src/ops/env.rs"],"edits":[],"tests":["ops_env.rs"],"after":["P15-B15","P15-R08","P15-E12"],"covers":["OPS-02"],"what":"1.2 的取值、指纹（S-8、S-9、S-123）和待办那句话；补缺表本身。关口（P15-R12）只要这几个函数，不用等 Gateway 的补缺、改设置、关门"},
{"id":"P15-S08","title":"修复和诊断包","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/ops/fix.rs","crates/agent-runner/src/ops/bundle.rs"],"edits":["crates/agent-cli/src/cmd/doctor.rs","crates/agent-cli/tests/cmd_doctor.rs"],"tests":["ops_fix.rs","ops_bundle.rs"],"after":["P15-S07","P15-S06","P15-B53","P15-B36","P15-B22"],"covers":["OPS-04"],"what":"S-61（除了“配置退回上一份好的”）、S-63"},
{"id":"P15-S09","title":"补密钥、改配置、关门","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/ops/config.rs","crates/agent-runner/src/ops/link.rs"],"edits":["crates/agent-gateway/src/connect.rs","crates/agent-gateway/src/mode.rs","crates/agent-cli/src/cmd/gateway.rs","crates/agent-cli/tests/cmd_gateway.rs","crates/agent-gateway/tests/gateway_connect.rs","crates/agent-gateway/tests/gateway_boot.rs","crates/agent-runner/src/ops/env.rs","crates/agent-runner/tests/ops_env.rs"],"tests":["ops_config.rs"],"after":["P15-S03","P15-B13","P15-B15","P15-S07","P15-R21","P15-S44"],"covers":["OPS-02","UI-06"],"what":"连上以后补缺（S-10）；S-91、ops link、shutdown、`openagent gateway --replace`。取值、指纹在 P15-S44；从提交到模型的整条路归 P15-S33"},
{"id":"P15-S33","title":"密钥走到底","stage":"1","tier":"normal","size":"M","owns":[],"edits":["crates/agent-cli/tests/cmd_gateway.rs","crates/agent-runner/src/ops/env.rs"],"tests":["crates/agent-gateway/tests/gateway_env.rs"],"after":["P15-B36","P15-L08","P15-R20","P15-S03","P15-S07","P15-S09"],"covers":["OPS-02"],"what":"1.2：任务从哪个终端提交，模型收到的就是哪一把；缺了等、重启后不换账号。`ops/env.rs` 里补上 S-13 那条提醒、选了 `use the current one` 以后怎么算"},
{"id":"P15-S10","title":"文件、交付物、登录","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-gateway/src/files.rs","crates/agent-gateway/src/login.rs"],"edits":["crates/agent-gateway/src/auth.rs","crates/agent-runner/src/ops/link.rs","crates/agent-cli/src/cmd/gateway.rs","crates/agent-gateway/src/mode.rs"],"tests":["http_files.rs","http_login.rs","crates/agent-cli/tests/cmd_ui.rs"],"after":["P15-S09","P15-T10"],"covers":["API-02"],"what":"2.1 的文件、S-15、S-24、S-124（连同 S-3 里端口被占就全作废）、2.4（`ui --at` 除外）；`openagent ui` 放在 `cmd/gateway.rs`"},
{"id":"P15-S11","title":"外部通知的入口","stage":"3","tier":"light","size":"M","owns":["crates/agent-gateway/src/hook.rs","crates/agent-runner/src/ops/schedule.rs"],"edits":["crates/agent-runner/tests/ops_doctor.rs","crates/agent-runner/src/parts.rs"],"tests":["http_hook.rs"],"after":["P15-S01","P15-W09"],"covers":["API-02"],"what":"`GET` `POST /hook/<名字>`：先问渠道，再把整份 `HookReq` 交给触发；边收边数（S-137）；体检的 `schedule`：漏了几次、为什么、回调收满了"},
{"id":"P15-S12","title":"控制台骨架","stage":"4","tier":"normal","size":"L","owns":["crates/agent-gateway/src/ui_files.rs","crates/agent-gateway/ui/index.html","crates/agent-gateway/ui/app.js","crates/agent-gateway/ui/style.css"],"edits":["crates/agent-gateway/src/files.rs","crates/agent-cli/tests/cmd_ui.rs"],"tests":["ui_files.rs"],"after":["P15-S13"],"covers":["UI-01"],"what":"3.1，嵌进 `vendor/` 里的文件（由第 4 批骨架照试验 T13 放好）和 `/v1/image`；S-32 到 S-35 没有页面看不出来，用例在 P15-S14"},
{"id":"P15-S13","title":"JS 客户端和共用的块","stage":"4","tier":"normal","size":"L","owns":["clients/js/openagent.js","crates/agent-gateway/ui/parts.js","crates/agent-gateway/ui/text.js"],"tests":["crates/agent-gateway/tests/ui/conftest.py","crates/agent-gateway/tests/ui/test_parts.py"],"after":["骨架4"],"covers":["API-04","UI-07"],"what":"S-116、S-134、3.2"},
{"id":"P15-S14","title":"总览、活动、审批","stage":"4","tier":"normal","size":"L","owns":["crates/agent-gateway/ui/pages/home.js","crates/agent-gateway/ui/pages/approvals.js"],"edits":["crates/agent-gateway/ui/app.js","crates/agent-gateway/ui/style.css","crates/agent-gateway/ui/parts.js"],"tests":["crates/agent-gateway/tests/ui/test_home.py"],"after":["P15-S12","P15-S13"],"covers":["UI-01","UI-05"],"what":"4.1、4.2、4.6"},
{"id":"P15-S15","title":"聊天和项目","stage":"4","tier":"normal","size":"L","owns":["crates/agent-gateway/ui/pages/chat.js"],"edits":["crates/agent-runner/src/task/session.rs","crates/agent-std/src/setup/sessions.rs"],"tests":["crates/agent-gateway/tests/ui/test_chat.py"],"after":["P15-C36","P15-N12","P15-N18","P15-S12","P15-S13","P15-S14"],"covers":["UI-02"],"what":"4.3；`session title`（`runner.md` R-161）；网页上点头开的包当场能用（`base.md` B-232，重开那一半是 P15-C36 写的）"},
{"id":"P15-S16","title":"agent 和团队","stage":"4","tier":"normal","size":"M","owns":["crates/agent-gateway/ui/pages/team.js"],"tests":["crates/agent-gateway/tests/ui/test_team.py"],"after":["P15-S17","P15-S14"],"covers":["UI-03"],"what":"4.4"},
{"id":"P15-S17","title":"任务图和运行","stage":"4","tier":"normal","size":"L","owns":["crates/agent-gateway/ui/graph.js","crates/agent-gateway/ui/pages/runs.js"],"edits":["crates/agent-gateway/ui/parts.js"],"tests":["crates/agent-gateway/tests/ui/test_runs.py"],"after":["P15-A17","P15-N18","P15-S12","P15-S13","P15-C18"],"covers":["UI-04"],"what":"4.5 的看板、运行、交付物；S-196"},
{"id":"P15-S18","title":"流程和定时","stage":"4","tier":"normal","size":"L","owns":["crates/agent-gateway/ui/pages/flows.js"],"tests":["crates/agent-gateway/tests/ui/test_flows.py"],"after":["P15-S17"],"covers":["UI-04"],"what":"4.5 其余"},
{"id":"P15-S19","title":"用量和设置","stage":"4","tier":"normal","size":"L","owns":["crates/agent-gateway/ui/pages/settings.js"],"tests":["crates/agent-gateway/tests/ui/test_settings.py"],"after":["P15-K10","P15-N06","P15-N18","P15-S12","P15-S13","P15-S22","P15-S23","P15-S26"],"covers":["UI-06"],"what":"4.7"},
{"id":"P15-S20","title":"三种浏览器走一遍","stage":"4","tier":"strong","size":"M","kind":"tests","owns":[],"edits":["crates/agent-gateway/tests/ui/conftest.py"],"tests":["crates/agent-gateway/tests/ui/test_walk.py"],"after":["P15-S15","P15-S16","P15-S18","P15-S19","P15-S21","P15-S22"],"covers":["UI-01","UI-07"],"what":"3.3"},
{"id":"P15-S42","title":"网页控制台里的浏览器画面","stage":"4","tier":"strong","size":"M","owns":["crates/agent-gateway/src/screen.rs","crates/agent-gateway/ui/browser.js"],"edits":["crates/agent-gateway/ui/pages/chat.js","crates/agent-gateway/ui/pages/runs.js","crates/agent-runner/src/runner.rs","tests/world/shop.py"],"tests":["http_browser.rs","crates/agent-gateway/tests/ui/test_browser.py","os_browser_restart.rs"],"after":["P15-S15","P15-S17","P15-T39","P15-C39"],"covers":["UI-02"],"what":"4.8：S-168、S-169"},
{"id":"P15-S46","title":"临时对话、导入、用过的资料：Gateway 那一半","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/ops/chats.rs"],"edits":["crates/agent-runner/src/task/session.rs","crates/agent-runner/src/task/scrub.rs","crates/agent-runner/src/trigger/cmd.rs","crates/agent-runner/src/ops/backup.rs","crates/agent-runner/src/parts.rs","crates/agent-cli/tests/temp_chat.rs"],"tests":["crates/agent-runner/tests/ops_chats.rs","crates/agent-runner/tests/crash_ops_chats.rs"],"after":["P15-A19","P15-B54","P15-N07","P15-R35","P15-S27","P15-S38","P15-B58"],"covers":["API-06","API-07","API-08","UI-02"],"what":"`runner.md` R-220、R-223，R-221 里子 agent 做成的那一半；`auto.md` W-142；备份里不带临时对话的字（S-96 ②）；`base.md` B-314 里 Gateway 那一半：分出一份、不许往原件上写"},
{"id":"P15-S47","title":"网页上：临时对话、导入、用过的资料","stage":"4","tier":"normal","size":"M","owns":[],"edits":["crates/agent-gateway/src/files.rs","crates/agent-gateway/ui/pages/chat.js"],"tests":["crates/agent-gateway/tests/http_import.rs","crates/agent-gateway/tests/ui/test_chat_manage.py"],"after":["P15-B56","P15-S15","P15-S40","P15-S46"],"covers":["API-06","API-07","API-08","UI-02"],"what":"S-193 到 S-195：新开时选记不记、留不留；上传导入；右边一栏看这个对话用过什么"},
{"id":"P15-S21","title":"救援模式","stage":"4","tier":"strong","size":"M","owns":["crates/agent-gateway/src/rescue.rs","crates/agent-gateway/ui/pages/rescue.js"],"edits":["crates/agent-gateway/src/mode.rs","crates/agent-gateway/ui/app.js","crates/agent-gateway/tests/ui/test_home.py"],"tests":["rescue.rs"],"after":["P15-S12","P15-S13"],"covers":["OPS-03"],"what":"第 7 节：S-71 到 S-74：进救援、出救援、救援里能做什么"},
{"id":"P15-S36","title":"配置坏了，用上一份好的","stage":"4","tier":"strong","size":"S","owns":[],"edits":["crates/agent-runner/src/ops/status.rs","crates/agent-runner/src/ops/fix.rs","crates/agent-gateway/ui/app.js","crates/agent-cli/src/interactive.rs","crates/agent-cli/tests/cmd_doctor.rs","crates/agent-gateway/tests/ui/test_home.py","crates/agent-std/src/setup/apps.rs","crates/agent-cli/src/cmd/gateway.rs"],"tests":["last_good.rs","crates/agent-cli/tests/chat_last_good.rs"],"after":["P15-B31","P15-S12","P15-S13"],"covers":["OPS-03"],"what":"S-70、S-75，S-61 里“配置退回上一份好的”那样，页面顶上的黄条"},
{"id":"P15-S37","title":"终端也走 Gateway","stage":"4","tier":"strong","size":"L","owns":["crates/agent-cli/src/chat_gateway.rs"],"edits":["crates/agent-cli/src/interactive.rs","crates/agent-runner/src/task/session.rs","crates/agent-cli/src/args.rs","crates/agent-cli/src/slash.rs","crates/agent-cli/src/run.rs"],"tests":["crates/agent-cli/tests/chat_gateway.rs"],"after":["P15-B35","P15-C36","P15-B31"],"covers":["API-02","UI-02"],"what":"第 16 节，含正在跑时的回车、排队、停下退回（`base.md` B-252、B-253 接着 Gateway 那一半）；终端用上 `session new` 的 `from`（P15-C36 写好的），`memory`"},
{"id":"P15-S38","title":"命令要哪一项权限；一句话去哪","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/rights.rs"],"edits":["crates/agent-runner/src/dispatch.rs","crates/agent-runner/src/db/watch.rs","crates/agent-runner/src/task/origin.rs","crates/agent-runner/src/channel/pair.rs"],"tests":["crates/agent-runner/tests/app_rights.rs","crates/agent-runner/tests/crash_app_rights.rs"],"after":["P15-C14","P15-C15","P15-N12","P15-R25","P15-R38"],"covers":["API-02","API-04"],"what":"S-150；S-148 里你写的程序那一半（`place::find` 归 P15-C15）；`runner.md` R-150 你写的程序那一行；`Filter.who`"},
{"id":"P15-S40","title":"你写的程序：发令牌、收窄、别的来源的网页","stage":"4","tier":"strong","size":"L","owns":["crates/agent-cli/src/cmd/app.rs"],"edits":["crates/agent-runner/src/ops/link.rs","crates/agent-gateway/src/auth.rs","crates/agent-gateway/src/http.rs","crates/agent-gateway/src/push.rs","crates/agent-gateway/src/files.rs"],"tests":["crates/agent-gateway/tests/http_app.rs","crates/agent-cli/tests/cmd_app.rs"],"after":["P15-S38","P15-S10","P15-C39","P15-S34","P15-S21"],"covers":["API-02","API-04"],"what":"S-149、S-151、S-147 那张表、S-23 里带 `app` 键的"},
{"id":"P15-S22","title":"首次引导","stage":"4","tier":"normal","size":"L","owns":["crates/agent-runner/src/ops/setup.rs","crates/agent-cli/src/cmd/setup.rs"],"edits":["crates/agent-gateway/ui/pages/home.js","crates/agent-gateway/tests/ui/test_home.py","crates/agent-cli/src/interactive.rs","crates/agent-gateway/src/mode.rs","docs/protocol/server.md"],"tests":["setup.rs","crates/agent-cli/tests/cmd_setup.rs"],"after":["P15-C17","P15-C18","P15-K10","P15-M29","P15-N12","P15-S14","P15-T12","P15-T23"],"covers":["OPS-01"],"what":"第 8 节（含 S-167 一次开五个包），含在容器里默认 `free`，和总览页上“还差哪几步”那一块"},
{"id":"P15-S23","title":"运行报告","stage":"4","tier":"normal","size":"M","owns":["crates/agent-runner/src/trace/report.rs"],"edits":["crates/agent-runner/src/trace/view.rs","crates/agent-cli/src/cmd/trace.rs","crates/agent-runner/tests/trace_view.rs","crates/agent-cli/tests/cmd_trace.rs"],"tests":["trace_report.rs"],"after":["P15-S39","P15-B53","P15-A13","P15-P20"],"covers":["OPS-06"],"what":"9.3；9.2 里走进子任务、送达那一段"},
{"id":"P15-S24","title":"备份","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-runner/src/ops/backup.rs","crates/agent-cli/src/cmd/backup.rs","crates/agent-runner/src/ops/os_same_disk.rs"],"edits":["crates/agent-cli/src/cmd/config.rs","crates/agent-runner/src/parts.rs","crates/agent-runner/src/ops/mod.rs"],"tests":["ops_backup.rs","crates/agent-cli/tests/cmd_backup.rs"],"after":["骨架2A","P15-R02","P15-S07"],"covers":["OPS-08"],"what":"11.1（含 S-125、S-175），S-99 里自己到点做的那一行（`parts.rs` 的 `chores`），体检 `storage` 里“3 天没备份成功”和“在同一块盘上”那两句"},
{"id":"P15-S41","title":"恢复：库、配置、授权，断电接着做","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-runner/src/ops/restore.rs"],"edits":["crates/agent-cli/src/cmd/backup.rs","crates/agent-cli/src/main.rs","crates/agent-cli/src/open.rs","crates/agent-gateway/src/mode.rs","crates/agent-runner/src/db/open.rs"],"tests":["crash_restore.rs","crates/agent-cli/tests/cmd_restore.rs","crates/agent-cli/tests/restore_first.rs"],"after":["骨架2A","P15-L02","P15-L07","P15-L16","P15-P04","P15-S04","P15-S09","P15-S24"],"covers":["OPS-08"],"what":"11.2 里第 2A 批的那一半：S-101、S-102、S-103 的 ①③⑤、S-104、S-105、S-126、S-127，S-128 的 `stops.json` 和 `off.toml`，断电那张表；`restore`、`--before-upgrade`；`main.rs` 一进来先接着做完（B-204）；救援那句话里写出最近一份备份；自己开库的命令碰到坏库，那句话加上 `openagent restore`（R-11）"},
{"id":"P15-S25","title":"恢复的另一半和换电脑","stage":"4","tier":"strong","size":"L","owns":[],"edits":["crates/agent-runner/src/ops/restore.rs","crates/agent-runner/src/ops/backup.rs","crates/agent-runner/src/ops/link.rs","crates/agent-cli/src/cmd/pack.rs"],"tests":["restore_rest.rs","crates/agent-cli/tests/cmd_pack_backups.rs"],"after":["P15-C16","P15-S41","P15-W24","P15-A20","P15-C14","P15-A23","P15-C43"],"covers":["OPS-08"],"what":"11.2 里第 4 批的那一半：S-128 的岗位、团队、规则、流程，S-103 的 ②④⑥⑦（缺的密钥、目录、包，跳过了什么），S-157（设备那一行：在恢复的事务里调 `node::restored`，交回来的几项补进 `logins.json`）、S-158；清掉一个包以后列出哪几份备份还有它的数据（S-95 那句，`base.md` B-108）"},
{"id":"P15-S26","title":"清理和磁盘","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/ops/clean.rs","crates/agent-runner/src/ops/os_disk.rs"],"edits":["crates/agent-cli/src/cmd/backup.rs","crates/agent-runner/src/task/change.rs","crates/agent-runner/src/ops/status.rs","crates/agent-runner/src/parts.rs","docs/guide/fix.md"],"tests":["ops_clean.rs","os_disk.rs","crates/agent-cli/tests/cmd_clean.rs"],"after":["P15-S25","P15-C16"],"covers":["OPS-07"],"what":"第 10 节（含“清过历史的不能重试”那句、S-135、S-186），`parts.rs` 的 `chores` 加 `os_disk::due`、`clean::due` 两行；`openagent clean` 放在 `cmd/backup.rs`"},
{"id":"P15-S34","title":"出事自己来找你；给外面看的数","stage":"4","tier":"strong","size":"M","owns":["crates/agent-runner/src/ops/watch.rs","crates/agent-gateway/src/metrics.rs"],"edits":["crates/agent-runner/src/ops/status.rs","crates/agent-gateway/src/http.rs","crates/agent-runner/tests/ops_doctor.rs","crates/agent-runner/src/parts.rs","crates/agent-std/src/setup/off.rs"],"tests":["ops_watch.rs","ops_numbers.rs","crates/agent-gateway/tests/metrics.rs"],"after":["P15-S26","P15-C16","P15-C18"],"covers":["OPS-04"],"what":"6.2（含 S-178 的 `GET /v1/metrics`），`parts.rs` 的 `watches` 加 `ops::watch::watch` 一行；S-66 的自动停和复查、体检里 `mcp` `tools` `channels` `models` 前几批空着的几格（连同 `--probe`）、“没有办法找到你”那句"},
{"id":"P15-S27","title":"导出、删除、追踪边跑边送、LangSmith","stage":"4","tier":"normal","size":"L","owns":["crates/agent-runner/src/ops/export.rs","crates/agent-runner/src/trace/push.rs","crates/agent-cli/src/cmd/export.rs","evals/langsmith/push.py"],"edits":["crates/agent-cli/src/cmd/service.rs","crates/agent-runner/src/parts.rs","crates/agent-std/src/config/loader.rs"],"tests":["ops_export.rs","trace_push.rs","crates/agent-cli/tests/cmd_export.rs","crates/agent-cli/tests/cmd_purge.rs","evals/langsmith/test_push.py"],"after":["P15-C14","P15-N06","P15-S39"],"covers":["OPS-05","OPS-06","OPS-08"],"what":"9.4（含 S-153）、11.3；S-56 里 `--purge` 以前先断干净"},
{"id":"P15-S43","title":"追踪号交给外面的程序","stage":"4","tier":"normal","size":"S","owns":[],"edits":["crates/agent-runner/src/drive/worker.rs","crates/agent-runner/src/exec/remote.rs","crates/agent-runner/src/task/create.rs","crates/agent-cli/src/cmd/task.rs","crates/agent-runner/src/ops/export.rs"],"tests":["trace_parent.rs","crates/agent-cli/tests/cmd_task_trace.rs"],"after":["P15-S27"],"covers":["OPS-06"],"what":"S-179：配了 `[trace] otlp` 才给命令、外部 agent、另一台机器带上追踪号；外面带来的接在最上面"},
{"id":"P15-S28","title":"openagent rpc 和服务器","stage":"3","tier":"strong","size":"M","owns":["crates/agent-cli/src/cmd/rpc.rs","docs/protocol/server.md"],"edits":["crates/agent-client/src/remote.rs","crates/agent-cli/src/cmd/gateway.rs","crates/agent-cli/src/args.rs","crates/agent-cli/src/run.rs","crates/agent-cli/src/main.rs"],"tests":["rpc.rs"],"after":["P15-R23","P15-S10"],"covers":["ENV-11"],"what":"第 13 节；S-28 的 `openagent ui --at`；全局选项 `--at`"},
{"id":"P15-S45","title":"设备连进来的路","stage":"3","tier":"strong","size":"M","owns":["crates/agent-gateway/src/node.rs"],"edits":["crates/agent-gateway/src/auth.rs","crates/agent-gateway/src/http.rs"],"tests":["http_node.rs"],"after":["骨架3","P15-C42","P15-S10"],"covers":["CON-08","API-02"],"what":"S-187 到 S-189；S-22、S-23 里设备的令牌，含断电"},
{"id":"P15-S29","title":"升级检查和回退；整个目录换回旧的","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/ops/upgrade.rs","crates/agent-cli/src/cmd/update.rs"],"edits":["install/install.sh","install/install.ps1","crates/agent-cli/src/cmd/gateway.rs","crates/agent-runner/src/ops/restore.rs","crates/agent-cli/src/cmd/backup.rs","crates/agent-std/src/config/keys.rs"],"tests":["ops_upgrade.rs","restore_here.rs","crates/agent-cli/tests/cmd_upgrade.rs"],"after":["P15-S06","P15-S25"],"covers":["OPS-09"],"what":"第 12 节，含 macOS 换班后再查一遍授权；`openagent update`（S-144）；S-152 `restore --here`","os":["linux","macos","windows"]},
{"id":"P15-S30","title":"接口说明、样例、例子","stage":"4","tier":"normal","size":"L","owns":["docs/protocol/README.md","docs/protocol/examples/submit.mjs","docs/protocol/examples/submit.py","docs/protocol/examples/submit.sh","crates/agent-client/examples/submit.rs","docs/protocol/fields.txt"],"edits":["crates/agent-cli/tests/cmd_app.rs"],"tests":["protocol_samples.rs"],"after":["骨架4","P15-R25","P15-S13","P15-S40"],"covers":["API-04"],"what":"第 14 节，样例从 `samples.rs` 生成，连四种例子"},
{"id":"P15-S31","title":"支持范围表：生成和显示","stage":"4","tier":"normal","size":"S","owns":["docs/protocol/support/build.py","docs/protocol/support/SUPPORT.md"],"edits":["crates/agent-cli/src/cmd/doctor.rs","crates/agent-cli/tests/cmd_doctor.rs"],"tests":["docs/protocol/support/test_build.py"],"after":["P15-S07"],"covers":["OPS-10"],"what":"S-119 到 S-122：脚本、嵌进程序、体检里的显示；还没证据的全写 `not tested`"},
{"id":"P15-S32","title":"支持范围表：填真结果","stage":"5","tier":"normal","size":"S","owns":["docs/protocol/support/targets.toml"],"edits":["docs/protocol/support/SUPPORT.md"],"tests":["docs/protocol/support/test_table.py"],"after":["P15-D12","P15-S31"],"covers":["OPS-10"],"what":"第 15 节：三个系统的 SB01 到 SB18、评测、发布冒烟的真结果"}
]
```
