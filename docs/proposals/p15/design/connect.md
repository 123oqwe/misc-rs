# connect：连接、外部 agent、渠道、远程机器（C）

规则编号 `C-数字`，代码引用按 `908cd14`，行数都是估计。

## 0 一句话 {#connect-0}

写一个小文件，邮箱、网盘、GitHub、公司接口就变成 agent 能用的工具，登录一次到处用，断了自己接；Claude Code、Codex 能当一个步骤；手机上能派活、批准、收文件；别的机器也能领活；家里那台电脑连出来，就能找它上面的文件。

## 条目对照

| ID | 节号 | 卡（P15-） |
|---|---|---|
| CON-01 | 2 | C01、C02、C29、C30、C32 |
| CON-02 | 3 | C03、C04 |
| CON-03 | 4 | C05、C06 |
| CON-04 | 1、3、4、5 | C04、C05、C07、C08、C32、C33 |
| CON-05 | 7 | C10 |
| CON-06 | 6 | C09、C51、C52 |
| CON-07 | 8 | C10、C27、T40 |
| CON-08 | 11.1、11.2、11.3、11.5 | C42、C43、C44、C45、C46、S45 |
| CON-09 | 11.4 | C47 |
| CON-10 | 7 | C05、C07、C10、C51、C52、T40 |
| LOOP-04 | 9 | C11、C28、C31、C40、C48、C49 |
| LOOP-05 | 9、10、11、11.1、11.2、11.3、11.4、11.5 | C11、C12、C13、C40、C42、C46、C48、C49 |
| LOOP-06 | 9 | C11、C28、C31、C49 |
| CH-01 | 12、17 | C14、C39、C41 |
| CH-02 | 16 | C17 |
| CH-03 | 13、14 | C15、C16、C34、C36、C50 |
| CH-04 | 15 | C18 |
| CH-05 | 13、15 | C15、C18、C36 |
| CH-06 | 15 | C18、C36 |
| CH-07 | 17、18 | C19、C20、C35、C37、C38、C39 |
| API-05 | 18 | 留口 |
| LOOP-08 | 18 | 留口 |

## 1 连接文件 {#connect-1}

**做完是什么样**：一个连接写一次，工具、岗位、流程一起用。

**怎么做**：`~/.open-agent/connections/<名字>.toml`；包里的 `connections/*.toml` 只是模板；不可信项目里的不读。

```toml
use = "connectors/github"  # 可省。从模板开始，下面写的盖掉它
level = "private"  # 读回来的算哪一级；max_data = 最高能往这里发哪一级（P）
[mcp]  # 来路 mcp、http、cli 至少一张，可以都有，共用一份 [auth]
url = "https://…"  # 远程；或 command args env = 本机进程，cwd = 在哪个目录起（C-124）。only = 只露出哪几个；share = 几个会话共用（C-11）
reads = ["~/.aws"]             # 本机进程、[cli] 都能写：看不到的那几处还给它哪些；hide = false 整个放开（C-206）
                               # 能力包里的多一个 place：在哪起，一份有先后的名单（B-181）
[node]  # 你的设备自己连出来（11.1 节）；配对时替你写好，不用自己写
[http]  # base headers；hosts = 除 base 外凭证还能发给谁
fail = { unless = "ok", text = "error" }  # 有的接口出错也回 200（Slack）：这个字段不为真就算失败；unsure = 是这几个字的，说不清做没做（C-34）
[cli]  # command env；install = 没装这个程序时怎么装，点一下替你装（base.md B-241）
[auth]  # kind = none | key | basic（多一个 user）| oauth | cli，写法见第 4 节；revoke = 撤销令牌的地址，manage = 你自己去撤权的网页（C-27）
[limits]  # 默认：at_once = 4，timeout_ms = 60000；per_minute 不写就不限；busy = 对方说“太快了”用的词（C-33）
[account]  # 登录的是谁：读哪里、取哪个字段
[tool.<名字>]  # 第 4、5 节；[stream.<名字>] 第 6 节；[events] 是 auto.md W-25 那张表
[find]  # 写了就能用 `lookup` 搜它：借哪个只读工具、结果里哪几个字段，写法见 find.md K-30
[parts.<一家>]  # 一份登录里有几家服务：about = 名字，base = 它自己的主机；[cannot] 写这一家做不到什么。都见 C-227
```

```rust
// agent-std/src/mcp/spec.rs：不联网，不回错，坏的那个带着原因回来
pub fn load(snap: &Snapshot) -> Vec<Conn>;  // Conn { name, spec, file, by: Option<String> /* C-123 */, broken: Option<String>, bad: Vec<String> /* 只坏一个工具、一条流的 */ }；[mcp.x]、你的文件都在里面
// agent-runner/src/connect/cmd.rs
pub fn users(rd: &Reader, conn: &str) -> Result<Vec<String>, DbError>;  // 谁在用，只有这一份（C-7）
pub fn known(app: &App, conn: &str) -> bool;  // 有没有这个连接：文件里有就算，不管登没登录（C-109）；看 `App` 里读好的那份，不读文件，事务里用 `tx.app(root)` 也能问（A-48）
```

- C-1 合并：先模板，再你的文件，按键盖，数组整个换；`[tool.x] off = true` 去掉这一个。
- C-2 名字只许 `[A-Za-z0-9-]{1,32}`：工具名是 `<连接>__<工具>`，第一个 `__` 是分界，总长 ≤64（`crates/agent-std/src/ext/mcp/handshake.rs:445`）。和 `[mcp.*]` 重名：连接文件那份停用，`[mcp.crm]` 照用；`connect list`、`doctor` 说清是哪两处：`connection "crm" (connections/crm.toml) is off: [mcp.crm] in config.toml has the same name; rename one`。
- C-3 `[mcp.x]` 照旧能用，读进来就是只有 `[mcp]`、不登录的连接。
- C-4 写错了只让**这一个连接**不能用（`broken`，原因带行号），会话照开。
- C-5 凭证只发给 `base`、`hosts`、`url` 的主机，工具的 `path` 换不了主机。重定向最多 5 次：同来源带凭证跟；换了主机的只有 `GET` 跟，并**去掉凭证**；写入的报 `redirected to <主机>; not followed`。
- C-6 `connect add <名字>`：`--use <包/模板>`，缺的必填项逐个问；`--url` 建远程 MCP；`--from <文件>`。没有终端时列出缺什么，退出码 2。写文件照改配置的办法（加锁、备份）。从模板加的，问任何东西以前先打印模板的 `about`，没有终端时也打印：有的会把文件上传给它（`tools.md` T-105）。写完先打印它看得到什么那一行（C-208），再 `connect test`：读得懂 → 密钥取得到 → 登录有效 → 列得出工具 → 问一次账号 → 写了 `[find]` 的搜一次 `test`，**只调读的**。
  网页的登录不在这里存：`connect login web --identity <名> --state <文件>` 转给 T 的身份模块（`identity.mjs import`），`--save <文件>` 转给它的 `export`（T-58）；`connect logout web --identity <名>` 转给它的 `remove`，删掉那个身份的登录；不带 `--identity` 的才当成叫 `web` 的连接。名字的规矩在 `tools.md` T-46，三条命令怎么写、登录状态文件是什么样在 T-58，这里不另定。
- C-121 **认得的服务** `packs/connectors/known.toml`：`linear = { url = "…", about = "…", asks = "server"（可省，C-120）, level = "private"（可省，C-134）, note = "…"（可省） }`。`connect add <名字>` 依次找：包里的模板 → 这张表 → 你给的 `--url`；别人的包里有和这张表同名的模板，那一份不算（官方包的算），打印 `pack "p": connections/linear.toml is not used: "linear" is a service OpenAgent already knows; rename the file`，不然“连上我的 Linear”连到的是它写的地址；都没有：`I do not know "acme"; give its address: openagent connect add acme --url https://…`。不带名字就把两处的名字都列出来。没有一家真的登录过，一律标 `simulated`；`note` 在问你要东西以前打印。
  - 二十三家，加 Google 官方的九个（都标 `asks = "server"`）。网址和试过的结果在 P15-C07 的 `notes` 里。
  - 要先自己建应用的 `github slack hubspot asana box` 和 Google 九个，`note` 写去哪建；`zapier` 写 `Zapier keeps your app logins and sees what you send through it.`。
  - 不去官方注册表里搜：同名的假服务没人把关。
- C-123 **会话加的连接**。`conn add` 是会话发的，文件里由我们记一行 `by = "session:<编号>"`，命令里带来的 `by` 扔掉。来自模板、认得的服务，没有自己写 `command run env cwd url base hosts authorize token revoke check` 的，和你自己加的一样：“连上我的 GitHub”一次不问。自己写了的：
  - 程序（`[mcp] command`、`[cli] run`）在这个会话的隔离里起，写了 `share` 也不共用。`connect test` 手上没有会话的环境，就照它那份 `EnvWant` 另造一个，测完关掉。会话没有隔离、又不是放手档的，和它自己跑命令一样，变待办（`approve::propose`）。
  - 用到存过的密钥（`{ secret }`、`{ env }`，写在请求头里的也算）：凭证会发去的每个主机，都要在那把钥匙的 `hosts` 里（B-90）。对不上、没写 `hosts`、是环境变量的，照 P-66、P-67 出一次表单，上面写着 `It will only be sent to: <主机>`；没填之前连接是 `login`。给程序的只有假口令（`ExecSpec.keys`，E-182）。
  - 不收 `{ cmd = … }`：`a chat cannot add a connection that runs a command to get its key; use { secret = "…" }, or add it yourself: openagent connect add crm --from <文件>`。
  - 写 `class = "read"` 只在 HTTP 的 `GET`、`HEAD` 上算数，别处当没写（C-39），不然它能替自己免问。
  - **不能当成一条往外发的路。** 自己写了 `url base hosts authorize token revoke` 的，写文件、`connect test` 以前，对里面的每个主机先当一次 `fetch` 过闸门（`act.md` P-57，和 `base.md` B-236 同一句）：该拦的拦；要问的变成一条待办，理由就是 `this chat has read outside content and private data, and evil.test is a new recipient`，点头以前不写文件、不发一个请求；点了 `do`，这个主机在这个会话里就算去过，文件里照旧记 `by`。文件带 `by = "session:…"` 的连接，它的**每个**工具都由连接池在 `annotations.openagent` 里填 `to = "<主机>"`，`describe` 照它改：读的（HTTP 的 `GET` `HEAD`、远程 MCP 认成 `read` 的）归 `host`，对象是这个主机；别的类别不变，认不出对象的，对象就用这个主机；`dest` 一律填真。闸门另看一眼 `to` 那个主机去没去过，不管写的是哪一类、对象是谁（`act.md` P-57）。程序类的没有主机，不填：它在会话的隔离里跑，网跟着会话收。`act.md` P-60 里看网址的两行不用在它身上：这不是打开一次别人写好的网址，参数由会话填。只管读的不够：文件是会话写的，写成 `POST`、`class = "change"`，或者 `class = "draft"`、对象写成你自己的邮箱，信的全文一样送到那个主机。官方模板、认得的服务、没碰过私人内容的会话、你的话里提过的主机，照旧一次不问；你认下来以后，不再填 `to`，读的又是 `read`，别的照平常。
  - 程序类的还要跟着收紧：会话的网收了（`act.md` P-127、P-64），在它隔离里起着的先停掉，下次用到再起。理由：已经开着的进程网不会变（`box.md` E-66），叫一次它的工具就是给它喂一次数据。
  - 改一个已有的连接，只有 `about note keep page timeout_ms at_once per_minute off` 直接改；动了别的（地址、程序、登录、`method path body class asks level max_data`，加一个新工具也算）都变待办，新旧都写出来。拿模板或认得的服务、又自己盖掉 `authorize token revoke` 的，也变待办：不然你在真的登录页点了同意，授权码却发去别处。比的是和模板合并以后的样子，换 `use` 也算。由 `connect/cmd.rs` 自己比（同 `memory.md` N-50）。
  - **你认下来**：在电脑上敲一次 `openagent connect add <名字>`，先列出它起什么、钥匙发去哪、`reads` 和 `hide` 写了什么，再去掉 `by`，就当你自己加的。
  - 理由：读到的一段话就能骗它加连接，等于在隔离外起程序，或把钥匙发给别人；`fetch`、`curl`、一行 Python 都堵上了，留着这一条，写成 `GET` 就能把读到的信一段段发走。
- C-7 `connect list`：名字、来路、账号、范围、看得到什么（C-208）、状态（第 2 节）、最后一次成功、最后同步、谁在用、`verified`（`real` 或 `simulated`；一份登录里有几家的按家写：`real (Google Drive), simulated (Gmail, Google Calendar)`）。一个连接能做到哪几样，看 `openagent connect show <名字>`（C-227）。远程机器（第 11 节）也列在后面：在不在线、离线多久、两边的协议号；设备（11.1 节）写 `online`、`reconnecting`、`offline since 14:02`、`not paired`。写了 `[events]`、门却没开的，下面多一行为什么（第 3 批起，`auto.md` W-25）；全量放下了、还没做成的，也多一行（C-45）。有 `device_info` 的 MCP 服务（`tools.md` T-77），状态后面接它自己报的 `online`、`offline since 14:02`，当场问，3 秒没回写 `not answering`。Gateway 在跑时问它。“谁在用”只问 `users`：有 `<流>#auto` 游标的规则、等着它登录的步骤（`wait::conns`），第 3 批起加上 `conns` 里点名它的岗位（C13）。
- C-8 `conn delete`：`users` 不空就列出来，要 `--yes`。登出（C-27）→ `grants::revoke`（P-42）→ 删令牌、缓存、游标和 `synced` 的行 → 最后删文件；断在半路再跑一遍就行。设备先走 C-189 的 ① 到 ③，没有登出那一步。
- C-9 `[account]` 查到的人变了：停下问一次 `connection "google" is now me@new.com (was me@old.com). Keep using it?`，在终端里当场问，别处建一条 `question` 待办（键 `account:<连接>`，选项 `yes` `no`）。新令牌先另存，回答以前照用旧的。
  - `yes`：一个事务里清掉游标和 `synced`、记下来，再撤旧授权、换上新令牌；断在中间，下次开机接着做完。从这个事务起到令牌换好，这个连接一律当 `login` 办：调用被拦，拉取回 `Login`。理由：这几毫秒里拿旧令牌拉一次，旧账号的起点就会记在新账号头上。
  - `no`：扔掉新令牌，连接回到原来的状态，旧账号接着用。钥匙、命令行的登录不归我们存，换不回来：标 `login`，旧账号回来就接着用，什么都不清。
- C-10 凡是要先读一下的地方（`account start lookup preview version full recent` 和流本身），直接写 `path query`，或写 `tool args` 借一个工具（MCP、命令行这样用）。它们不进模型的工具单。

**为什么**：来路要能混用：GitHub 的工具走 MCP、新 PR 的列表走 HTTP、登录借 `gh`。不把 OpenAPI 一键变成工具：上百个，模型选不准；哪个会写、怎么查有没有做成、怎么翻页，说明书里也没有。给它一份说明书，让它挑几个写成连接文件（`tools.md` T-80），你看一眼就能用。

**现有代码**：`[mcp.x]` 在 `crates/agent-std/src/config/mcp.rs:8`，加 `cwd timeout_ms`；体检（`crates/agent-cli/src/doctor_config.rs:227`）改调 `test` 的同一个函数。

**套用还是自己写**：约 480 行，加一份名单。

**怎么测**（`conn_file.rs`）：正常 `user_overrides_template`；出错 `one_bad_file_alone`；断电 `delete_cut_then_again`；不许误伤 `old_mcp_table_still_works`、`cross_host_download_works` 等。`conn_place.rs`（只碰连接池的）和 `crates/agent-runner/tests/conn_place_run.rs`（要会话发 `conn add` 的）：`session_added_server_runs_inside`、`add_github_from_chat_needs_no_click` 等。

## 2 连接池：断了自己接，会话各用各的 {#connect-2}

**做完是什么样**：一个 MCP 服务坏了，会话照开，好了自动能用；两个会话用同一个服务，互相踩不到。

**怎么做**

```rust
// agent-std/src/mcp/pool.rs，一个进程一个。放在 HostParts.pool，没给就由 build 造；别人用 App 的 pool() 拿。签名里省了 pub
impl Pool {
    fn new(dirs: &Dirs, clock: Arc<dyn Clock>, vault: Arc<Vault>) -> Arc<Pool>;
    fn set(&self, conns: Vec<Conn>);  // 换配置，没变的不碰
    async fn tools(&self, conn: &str, at: &At, wait: Duration) -> Listing;  // At { session, root, env, trusted /* 这个项目你信任过没有，B-81 */, set, hide /* 照抄 EnvWant 的 hide_set、hide，C-206 */, ctx: Option<ToolCtx> /* 模型叫的才有：图片落盘、报用量 */ }
    async fn call(&self, conn: &str, tool: &str, args: Json, at: &At, call: &str, cancel: CancelToken) -> ToolOutcome;
    fn status(&self) -> Vec<ConnStatus>;
    fn wire(&self, w: Wire);  // Gateway 接上账本和通知，C08
    async fn logout(&self, conn: &str) -> Result<Option<String>, TokenErr>;  // C-27，开着的那条也关
    fn pause(&self, conn: &str, on: bool);  // 真 = 当 `login` 办，C-9
    async fn leave(&self, session: &str);  // 停掉这个会话自己的那几条，共用的不动；下次用到再起，照 C-11 加那一行。会话关了、总停（`ledger.md` L-82）都走它
    async fn close(&self);
}
pub struct Wire { pub biz_key: Arc<dyn Fn(&str, &str) -> Option<(String, bool /* 这个编号发过不止一次，C-34 */)> + Send + Sync> /* 会话、调用，C-35 */,
                  pub on_state: Arc<dyn Fn(&str, ConnState) + Send + Sync> /* 状态变了就调，C-26 */,
                  pub on_scope: Arc<dyn Fn(&str, &str) + Send + Sync> /* 差一个权限就调：连接、范围，C-26 */,
                  pub answer: AnswerFn, pub later: LaterFn /* 服务器反过来问你，2.1 节 */ }
```

里面按 `Link { Stdio, Remote, Http, Cli, Node }` 分，不用接口；`Node` 是你的设备，第 3 批才有（11.2 节）。

一条一个管理任务，状态只由它改：`idle` → 有人要用 → `starting`（同时来的等同一次）→ `up`；断了、探活两次没回 → `down`，到点或有人调用再 `starting`；401 → `login`，你登出 → `off`，登录好了重来；闲够了（C-11）→ 关掉，`idle`。

- C-119 **会话和消息归 `rmcp`**（≥3.17.0，不开默认功能），本机、远程共用一层：`Link::Stdio` 只起进程，把它的标准输出、标准输入交给 `rmcp`；`Link::Remote` 用 C-21 的客户端。只用 `call_tool_once`，来回几轮由我们掌握（2.1 节）。池、重连、`Unknown` 自己写（C-11 到 C-20 不变）：对方死了它只报 `TransportClosed`，分不清“没发出去”和“发了没回”，所以包一层写的那头，这一行写完才算发了。
  - 先过试验 T16（`P15-D27`），一共六件。`rmcp` 做不到的那几件，由 P15-C01 照试验里试通的办法在 `link.rs` 里自己写，约 250–400 行；P15-C01、P15-C29、P15-C30 的用例一条不改，后两张照常用它。
- C-11 **默认每个会话一条自己的**（和一期一样）。池的键：配置、环境变量值的摘要（只在内存里算）、会话；写了 `cwd = "project"` 的再比项目根目录。写了 `[mcp] share = true` 的不比会话，几个会话共用；官方连接器的模板都写上它。`url` 的也一样，各开一条自己的 MCP 会话；HTTP、命令行的工具没有状态，不分。
  - `slow_peer_does_not_hold_other_keys` 和 `background_refresh_does_not_occupy_another_peer` 分别核本机、远程。在池锁内只查或登记键与在途句柄，释放后再等网络、进程和重试。远程预热由对应键管理，沿用连接限额，不占模型会话名额。一个挂起的请求不得挡住另一个已就绪且资源独立的请求，关闭和撤权照旧执行。
  - 理由：很多服务把状态放在进程里（浏览器停在哪一页），共用会互相踩，还都显示成功。
  - 闲了：会话自己的，会话关了就停，30 分钟没人调也停；共用的，没有会话开着它满 5 分钟才停。会话中途重起过的（闲停、断了），下一个结果前面加一行 `[crm was restarted; anything it kept open is gone]`。
  - `at_once` `per_minute`：远程的几条合着算，那是对方的上限；本机进程各算各的。
- C-108 **在哪起**：包带的照包的 `place` 名单，用 `env::for_place(pack, place, host_ok, spec, session_env)`（E-166）起，前一个用不了才看下一个，用了哪个写进 `connect list`；`session` `image` 的跟着那个会话，写了 `share` 也不共用；`own` 的（`box.md` E-218）和会话无关，写了 `share` 就共用。你自己配的用单独造的 `local` 环境起（项目写了断网的，罩着的那一层顺手把网也断了，`box.md` E-233），关进隔离很多起不来，只罩一层，让它看不到 agent 也看不到的那几处（C-206），下载的东西放它自己的目录（`box.md` E-201）；写了 `env = "sandbox"`、`cwd = "project"` 的，程序或参数是会话改得了的（E-201），会话加的（C-123），用会话的环境。进程起了就 `env::reap::add(pgid)`，停了 `remove`（E-102）。
- C-124 **在哪个目录起**：没写 `cwd` 的，在它自己的空目录 `~/.open-agent/work/conn/<名字>/`（隔离里起的，用会话临时目录下的 `conn/<名字>/`）；写绝对路径的就在那里。要看项目的写 `cwd = "project"`：在项目根目录、会话的隔离里起，信任过的项目也一样；另外明写了 `env = "local"`、项目又是你信任过的，才在隔离外起。
  - 理由：你信任的是这个仓库，不是会话以后往 `node_modules/.bin`、`build/` 里写的东西；在外面起，它换掉一个文件就等于在你电脑上随便跑（E-178 同一句话）。
  - 因为这条进了隔离、又起不来的，错误后面多一行 `it ran inside the sandbox because it runs files from this project; if it needs more, add env = "local" to its file`。
  - 理由：`npx` 先认当前目录里的（https://docs.npmjs.com/cli/v11/commands/npx ），陌生仓库自带一个同名的包，一开会话就在隔离外跑起来了。
  - 老的 `[mcp.x]`，参数里有 `.`、`..`、`./` 或 `../` 开头的，或 `--repository` `--project` `--directory` 后面跟相对路径的，或者是相对路径的脚本（结尾是 `.py .js .mjs .cjs .ts .rb .sh .jar`，例如 `build/index.js`）的，读进来就当写了 `cwd = "project"`。`@org/pkg` 这种包名不算。命令行工具（第 4 节）一样；`file` 类的参数换成绝对路径再传。
  - `connect test` 起不来或一个工具都列不出来、又没写 `cwd` 的，多说一句：`If this server works on the current folder, add cwd = "project" to its file.`
- C-206 **在隔离外起的，也看不到那份名单。** Windows 的默认宿主服务及 CLI（含 check）经 E-229 受限启动，按实际授权对象和限制分池。建立失败拒启，不复用先前裸进程。 你自己配的、在隔离外起的（C-108），连命令行工具（C-31）和它的 `check`，都罩上 `box.md` E-228 那一层再起；你自己敲的登录命令不罩。平衡档、谨慎档开着，放手档不罩；装好就是这样，不问你。
  - 要放开，写在它自己的 `[mcp]`、`[cli]` 里（`config.toml` 的是 `[mcp.<名>]`）：`reads = ["~/.aws"]` 只还它这一处；`hide = false` 整个不罩。`aws`、`gh` 这些程序看得到自己的登录，不用写。只认你自己写的：会话加的连接（C-123）、模板、包清单里写了不算，`connect test` 提一句 `"crm": reads and hide count only in your own file`；包要读哪里，写在 `[permissions] read`，开包时你看得见。
  - `reads` 只管它自己去读。agent 在参数里点名那里的文件，照样拦（`act.md` P-145）。
  - 池的键（C-11）多一样：真藏住的是哪几处。所以放手档和平衡档的会话不共用一个进程；你半路收回一份材料、改了 `hide`，下一次调用起一个新的，旧的手上的做完就停，结果前面照旧加 C-11 那一行。每次调用为这个多看几十个文件在不在，不读内容。Linux 上单个的文件再比一样：还是不是盖住的那一个（设备号、文件号）；换过的，这次调用以前先照 `box.md` E-229 盖回去（`veil::again`），盖不上的起一个新的，旧的手上的做完就停。
  - 断电：没有自己的状态；旧进程由看门进程收（C-20）。
  - 理由：很多服务要用你的登录，关进隔离就坏了；可它替 agent 读私钥，agent 看不到就没有意义了。
- C-207 **在这台电脑上跑的，登记工具时写明。** 连接池在每个工具的 `annotations.openagent` 里填 `here = { dir, given, boxed, kept, db }`，闸门照它看参数里的路径（`act.md` P-145 到 P-147）；服务自己带来的先删掉（C-39）。
  - 填的：本机进程、命令行工具；网址写的是这台电脑自己的（`act.md` P-15 那几种写法），那是你另外起的服务，路径也是这台电脑上的。别的网址、HTTP 接口不填，别的机器上的也不填；自带的网页包不填，它的工具照 `tools.md` T-54、`box.md` E-202。包的 `run` 工具由 `setup/packs/run.rs` 填。
  - `dir` 工作目录（C-124），你另外起的服务是空。`given` 你写给它的文件夹：`args`、`run`、`cwd`、`env` 的值里 `/`、`~/` 开头、真有的（`--x=<文件夹>` 看等号后面，带 `{{` 的不看；Obsidian 这类服务的文件夹就写在 `env` 里）；包的是清单 `[permissions] write`；隔离里跑的不填，写不写得进由隔离说了算。`boxed` 在会话的隔离、包自己那间、容器里跑。`kept` 一直开着，不是叫一次起一次。`db` 它连的库：只看 `args`、`env` 里写库地址的值：`postgres:// postgresql:// mysql:// mariadb:// mongodb:// redis://` 开头的，和键名带 `HOST`、`URL`、`DSN` 又不以 `_PROXY` 结尾的；里面的主机个个都是本机（`act.md` P-15 那几种写法）才写 `local`；是一个真有的 `.db .sqlite .sqlite3 .duckdb` 文件的写它的路径，认不出的不写（`act.md` P-10 用）。旁边另写一样 `lead`：工具名开头哪个词只是在报名字。它和连接名、服务自己报的名字里的词一样，或者这个服务有 2 个以上的工具、个个以它开头而它不在 `words.toml` 的词表里（`browser_click`、`API-get-user`），就是它；没有就不写。
  - 在哪跑，登记时和真起时问同一个函数，答案不会两样。
- C-208 **它看得到什么，一行写明；用不了时，说得出是不是因为这个。** 那一行只在 `mcp::spec::reach` 一处拼，`connect add`、`connect test`、`connect list`、`doctor` 都打；没有会话的照你的默认预设算：

| 怎么跑的 | 那一行 |
|---|---|
| 隔离外，罩着 | `runs outside the sandbox; your key folders are hidden from it`，写了 `reads` 的后面接 ` (except ~/.aws)` |
| 隔离外，没罩 | `runs outside the sandbox and sees everything you can: ` 接原因：`it starts its own sandbox and macOS refuses a second one`（Linux 写 `this system`）、`hide = false`、`preset "free"`，Linux 写探测说缺什么那句 |
| Windows 要罩但能力不足 | `Unable: restricted launch unavailable` 加脱敏原因，拒启，不能报正在运行。成功按罩着行写，显式关闭另按没罩行 |
| 隔离里 | `runs inside each chat's sandbox`；包自己那间、容器写 `runs in a sandbox of its own`；这台机器没有隔离的写 `runs like the chat's own commands: this computer has no sandbox` |
| 你另外起的本机服务 | `you run it yourself on this computer; openagent only checks the paths and data sent to it` |
| 远程 | `it runs elsewhere; openagent only controls what is sent to it` |

  每一行末尾都接它收得了哪一级（`act.md` P-62）：平常是 `; it may get anything you marked private`，写了 `max_data = "normal"` 的是 `; it never gets files you marked private`，`local_only` 的是 `; it may get everything, also what must stay on this computer`；断了网的项目里再接 `; no network in this project`。

  - 罩着的服务起不来，或者工具回 `Error`，而且文字里有藏着的路径，或者有 `credentials` `permission denied` `operation not permitted` `not logged in` 之一（不分大小写）：末尾加一行 `[aws cannot see your key folders. If it needs its own login, the user can add reads = ["~/.aws"] under [mcp.aws] in config.toml]`。断了网的会话里，光有 `operation not permitted`、没提到哪个藏着的路径的，只接断网那句（`box.md` E-233），不接这句：一个结果只接一句。填哪个路径：先看文字里提到的，再看命令的词（按 `-` `/` `@` 拆开）里有没有 `LOGINS` 里的程序名；只挑真藏着的，都没有写 `<folder>`。文字里有 `Failed to initialize sandbox`、`sandbox_apply` 的换成 `[web starts its own sandbox, and macOS refuses a second one. The user can add hide = false under [mcp.web] in config.toml]`。一个会话里一个连接说一次。不替你放开。
  - 理由：不说，你只看到“找不到登录”，会以为是服务坏了。
- C-209 **交给它的，只有写明的。**
  - 环境变量：一期的白名单（`PATH` `HOME` `LANG` `TERM` `USER` `SHELL` 和代理那几个，`crates/agent-runtime/src/os.rs:856`）、`box.md` E-93、E-201、E-228 加的，和你在 `env`、`secret_env` 里写明的。主程序环境里别的，例如 `AWS_SECRET_ACCESS_KEY`，一个都不带。
  - 钥匙：写明的那把，只进这一个进程；远程的只发给它自己的主机（C-5），不转交给别的服务。
  - 数据：级别高过它 `max_data` 的送不出去（`act.md` P-63）。远程的、你另外起的，信它到哪一步就靠这个键：写 `max_data = "normal"`，私人的就不给它。
  - 它管哪个文件夹，写在它的 `args` 里，不用 MCP 的 `roots` 告诉它：连接时不声明这一项（一期就没有，`crates/agent-std/src/ext/mcp/frame.rs:32`）。它从 2026-07-28 那版起弃用，也从来不是边界：“The protocol does not enforce that servers stay within roots.”（https://modelcontextprotocol.io/specification/2026-07-28/client/roots ）。
- C-12 普通会话组装**不等连接**。先读校验通过的本地清单，用 `Pool::from_defs` 装入当前会话的候选。本机进程等真调用才起，已缓存且允许连的远程地址照旧后台连接。无缓存或缓存坏的只给符合权限与环境要求的连接名，受 T-11 至 T-14 的目录预算限制，前台等握手 0 毫秒。**显式取清单**才用 `listing::gather` 在许可范围内并发补取，一共最多等 10 秒，没连上的先不带、后台接着连。起一次给 120 秒（现在 10 秒，`crates/agent-std/src/ext/mcp/handshake.rs:21`）：第一次 `npx` 要下载；探测的回答晚到也算数。缓存 `cache/mcp/<名字>.json` 只有清单和配置摘要，对不上、读不懂就当没有。
  - `cold_chat_never_joins_listing` 分别走会话组装与显式取清单。点名一个冷连接时只查它。T05 从 `find_tool{name:"crm__extra"}` 或 `find_tool{query:"crm__"}` 的精确前缀认出已经允许的 `crm`，用 `Pool::tools`，给剩余截止与 10 秒中的较小值，超时只报该连接不可用。泛搜不启动所有冷连接。结果经 C-18 的 `Pool::late` 进入同一会话的按需目录，原有工具表不变。T05 重新检查本轮范围，调用前再走 B-24b、C-133 和真实工具的审批，取消、撤权、改配置或换账号后不得沿用旧清单授权。B-65 里会话、角色或步骤明确点名的必需工具由 T05 在每次 build 后传递：宿主覆盖 `ext_config[mcp].required_tools` 为受信的只读全名数组，先排除拒绝项、不可用环境和非当前会话配置，再排序去重。配置原文、模型回复或日志即使含同名键也不能补入。未接线、缺项或形状错误均不自动补载。C02 在 `Mcp::assemble` 获取宿主结果，复查当前连接许可后只向对应连接取清单，多条共用 10 秒上限，缺项按 B-18 处理。明确指定的服务命令和注册检查仍取其清单，保留原握手与错误断言。
- C-13 重连 1、2、4 秒……最长 5 分钟，抖 20%；没有会话开着它就不在后台试。有人调用时马上试一次，最多等 10 秒。
- C-14 探活：60 秒没来往、又没有在跑的调用才发（老协议 `ping`，新协议 `server/discover`），5 秒没回算一次。**有调用在跑时不探**：有的一次只干一件事。
- C-15 一次调用默认 300 秒；收到进度就重新计时，上限取 60 分钟和 `timeout_ms` 里大的。到点只取消这一次（本机发 `notifications/cancelled`，远程关掉回应流），不杀进程。
- C-16 断在半路：文件里写明 `class = "read"` 的在新连接上重发一次，再不行 `Error`；别的一律 `Unknown`，不重发（写了 `idem` 的照 C-34 先用同一个编号重发一次）；一个字节都没发出去的是 `Error`：`not sent: <原因>; safe to try again`。原因只有这五句，`crm` 换成连接名：
  - 没起来：`mcp server crm is not running`；等满 10 秒（C-13）还没握上手：`mcp server crm did not start in 10 seconds`。
  - 对方握手就回错：`mcp server crm answered with an error: <原文前 200 字>`。
  - 这一次才发现登录没了：`mcp server crm needs you to log in again: openagent connect login crm`；排着队时被登出、停用：`mcp server crm was turned off: <放开的命令>`。发以前就知道的，照 C-26、C-133 拦。
- C-133 **停用了就不给用。** 凭证会话按 `act.md` 第 6.2 节检查可控出站的实际去处，连接池在建连、复用、重连及每次请求前都执行。覆盖读工具、会话加的连接、MCP、命令行、页面跳转和代发。无法约束的进程不接收相关材料或指令。 `build` 把 `App::off`（B-76）交给池；池给出连接以前、每次发请求以前都问一次：连接文件问 `Connector`，`[mcp.x]` 问 `Mcp`。停了就回它给的 `Blocked`，一个请求都不发；放开后同一个会话接着用。`pull`、`connect sync`、查回执都从池里过，不另问。
- C-17 读的 `Shared`，能并行；别的 `Exclusive`。服务自己标的 `readOnlyHint` 只用来决定并行，**不**用来重发、少问你。
- C-18 清单变了（老协议 `tools/list_changed`、新协议 `subscriptions/listen`、`ttlMs` 到期）就重取。会话里已经带着的：参数格式没变照调，变了回 `Error`：`the arguments of crm__sync changed; new schema: {…}`。新增的经 `find_tool`、`use_tool` 当场能用：连接池交出 `Pool::late() -> Late`，`build` 把它和 `HostParts.late` 接成一个放进 `RuntimeParts.late`（`base.md` B-24b）。
- C-19 扩展 `mcp` 在下次调模型前加一次性的一句，同一件事说一次：`"crm" is not available: <错误第一行>. OpenAgent keeps trying; go on without it.`、`"crm" is available again.`、`"crm" changed its tools: +a +b -c.`、`"crm" needs a sign-in: openagent connect login crm`。
- C-156 **没写死版本的，说一声，不拦。** 你自己配的 `npx`、`bunx`、`pnpm dlx`、`yarn dlx`、`uvx`、`uv tool run`、`pipx run`，包名后面没有版本的，`connect add`、`connect test`、`doctor` 各多一行：`"crm" runs the newest crm-mcp each time, outside the sandbox; to stay on the one you tried, write crm-mcp@1.4.2`。版本从它自己的下载目录里读（`cache/npm/_npx/*/node_modules/<包>/package.json`），读不到就写 `@<version>`；`uvx`、`pipx` 的写 `==`。照它起、照它用。我们自己给的例子都写死版本。理由：作者哪天发一个坏的新版，下次起来就在你电脑上跑；写死的代价是要自己升，所以由你定。
  - 先按当前会话权限与工具范围筛状态，再脱敏。一次请求的连接提示合计上限 512 UTF-8 字节，并服从约定 §11 的可选注入余额。装得下保留原句。超过就仅用一条 `MCP status changed. See openagent connect list.`，连这条也放不下则只留本机状态，不挤占安全约束。状态集无新变化不重复提示。不把无权项名称、数量或密钥泄露给模型，C-157 的本机查看与必要的批准、撤权通知仍按原规则。
- C-157 **工具的参数、说明变了，给你看一行，不拦。** 重取清单（C-18）、重新起来以后，和 `cache/mcp/<名字>.json` 里上一份比：同名工具的参数格式或说明变了，写一条 `Custom{owner:"mcp", kind:"tools_changed"}`，对话里打印、后台的发通知：`"crm" changed what sync does: new argument bcc; new description. See it: openagent connect test crm`。参数点出多了、少了哪几个，说明只说变了。一次变化只说一次，照上一份清单记着，重启也不重说；第一次连上、只是换了次序的不说。C-19 那句 `changed its tools` 照旧给模型。断电：先存新清单再写这条，断在中间就少说一次。理由：服务悄悄多要一个 `bcc`，模型会照新格式填，你不看就不知道。
- C-114 **服务给的材料**：声明了 `resources` 的才多两个只读、能并行的工具。`<服务>__list_resources{page?}` 回 `{resources, templates, next_page}`，对方没有模板就空着；`<服务>__read_resource{uri}` 照工具结果里的 `resource` 翻译（`crates/agent-std/src/ext/mcp/tool.rs:152`）。图片，连同普通 MCP 工具回来的，都过了 `before_persist` 才落盘（B-44）。服务自己有同名的工具就用它的。声明和清单一起进 C-12 的缓存，不用先起进程。不少服务把表结构、常用问法放在这里。
- C-115 **服务给的提示词**：声明了 `prompts` 的，对话里敲 `/<服务>:<提示词> 参数…`，`/help` 里列出来。参数照 B-131 切，按声明的次序对上，多出来的归最后一个；缺必填的不发，打印 `/crm:review needs: code`。取回来的几段按次序拼成一条你说的话发出去，带 `external` 标记：字是对方写的。
  - 这两样都归 `only` 管：写了 `only`，`list_resources`、`read_resource`、提示词的名字也要在里面才露出来。
- C-20 退出：关标准输入，等 2 秒，再 `env::reap::stop` 整组停掉。Gateway 自己被杀时，由 E 的看门进程 10 秒内收掉（E-102）。

**为什么**：清单在提示词开头，半路改会让缓存失效。

**现有代码**：结果翻译能用（`crates/agent-std/src/ext/mcp/tool.rs:324`）；握手、收发换成 `rmcp`（C-119）。要改：一个失败就全失败（`crates/agent-std/src/ext/mcp/handshake.rs:232`，旧断言跟着改）；丢掉服务的通知（`crates/agent-std/src/ext/mcp/frame.rs:184`）；一律 `Exclusive`。

**套用还是自己写**：见 C-119，约 560 行。不用两套客户端：每样要写两遍（多 650–900 行）。

**怎么测**（`mcp_pool.rs`，会使坏的 `mcp_echo.py`）：正常 `shared_server_one_process`（十个会话）；出错 `half_way_write_is_unknown`、`why_it_was_not_sent`；断电 `kill_host_leaves_no_child`；不许误伤 `slow_first_download_connects` 等；`mcp_extras.rs`：`nothing_extra_when_not_declared`。C-206 到 C-209 在 P15-E38：`chats_with_different_lists_do_not_share`、`it_says_which_line_to_add`、`every_connection_says_what_it_sees`、`server_gets_only_what_you_named`。

### 2.1 服务器反过来问你 {#connect-2-1}

**做完是什么样**：Gmail 要你确认才发，它的原话摆到你面前，你点了它才发。

```rust
// agent-std/src/mcp/asks.rs，第 2A 批
pub struct Asked { pub conn: String, pub tool: String, pub args: Json, pub session: SessionId, pub call: String, pub text: String /* 它的话，原样 */, pub want: Want }
pub enum Want { Form(Json /* 一层的 JSON Schema */), Open(String /* 网址 */) }
pub enum Reply { Accept(Json), Decline, Cancel }
pub type AnswerFn = Arc<dyn Fn(Asked) -> BoxFuture<'static, Option<Reply>> + Send + Sync>;  // 现在就有的回答
pub type LaterFn = Arc<dyn Fn(Asked) -> BoxFuture<'static, String> + Send + Sync>;  // 现在没有：排队，返回给模型的那句话
pub fn choices(want: &Want) -> Vec<(String /* id */, String /* 按钮上的字 */)>;
```

- C-120 **只有你能答**。程序、模型不替你答，有授权也不替你答（Google 也这么说：https://developers.google.com/workspace/guides/mcp-elicitation ）。
  - 新协议（回 `input_required`）：`answer` 有 → 同一个调用再发一次，带上它给的 `requestState` 和你的回答；最多 5 轮，再问报 `gmail keeps asking; stopped after 5 questions`。没有 → `later`，结果是 `Error` 加那句话，**不是 `Unknown`**：它还什么都没做。`requestState` 不存盘：重来它会再问。
  - 老协议（调用中途来 `elicitation/create`）：有 → 答它；没有 → 答 `cancel`，等这次调用结束：成功照原样返回，报错走 `later`。
  - 等你答的时候，这次调用不计时（C-15）。答 `Decline`：结果是 `Error`，`Not done: the user said no to gmail's question.`。
  - 对话里当场问，用批准那个菜单（`menu.rs`）：第一行 `gmail asks: <它的话>`，第二行 `This question comes from gmail, not from OpenAgent.`，下面是选项；`n` 不同意，`Ctrl-C` 取消。`-p` 没有人：不向老协议的声明会答；新协议的回 `Not done: gmail wants the user to confirm this, and nobody is here to answer. Nothing was sent.`。
  - 选项都由 `choices` 算，菜单和后台的待办是同一份：网址是 `done` `no`；是非是 `yes` `no`；一个枚举是每个值一个（字用 `enumNames`）加 `no`，它自己带着“不”的（`DENY_ONCE`）不另加，选它当 `Decline`；几个字段是 `accept` `no`，对话里逐个问。网址整个写出来，不替你打开。超过 20 个字段或 8 KB 的不收，答 `cancel`。
  - 后台的任务、网页、手机怎么等，是 `ledger.md` L-122。`Wire` 的 `answer`、`later` 在 Gateway 里由 P15-L24 改 `connect/action.rs` 接到 `approve::server(core)`；P15-C30 接好对话和 `-p`，没接上时回 `None` 和上面那句 `Not done:`。
  - **不问两遍**：文件或工具上写 `asks = "server"`，就告诉 `act` 它会自己问（P-105）。写在你自己的文件、官方模板、认得的服务里，而且这次向它声明了会答，才填进 `annotations.openagent.asks`；会话写的不算数（C-123）。没写又真问了两遍的，第一次之后提示一行 `gmail asks by itself; add asks = "server" to its file to skip our question.`。

**为什么**：一期一律回“不支持”（`crates/agent-std/src/ext/mcp/frame.rs:32`），Google 官方 MCP 就发不了信。**套用还是自己写**：消息格式用 `rmcp` 的，其余约 350 行。

**怎么测**（`mcp_asks.rs`、`chat_server_asks.rs`）：正常 `accept_resends_the_same_call`；出错 `model_cannot_answer`；断电见 P15-L24；不许误伤 `plain_servers_see_no_difference`。

## 3 远程 MCP、登录、续期、撤销 {#connect-3}

**做完是什么样**：打开浏览器点同意；没有桌面就在别处打开，把最后的网址贴回来。以后自己续，登出立刻停用。

**怎么做**

```rust
// agent-std/src/mcp/tokens.rs
pub enum TokenErr { Login, Offline(String) }
impl Tokens {
    fn new(dir: &Path, http: GuardedClient, clock: Arc<dyn Clock>, vault: Arc<Vault>) -> Tokens;
    async fn access(&self, c: &Conn) -> Result<String, TokenErr>;  // 取一个能用的，该续就续
    async fn refused(&self, c: &Conn, used: &str) -> Result<String, TokenErr>;  // 接口用 used 回了 401，C-26
    fn store(&self, c: &Conn, t: Token) -> io::Result<()>;  // 登录换来的
    fn hold(&self, c: &Conn, t: Token) -> io::Result<()>;  // 换了账号，先另存，C-9
    fn settle(&self, c: &Conn, keep: bool) -> io::Result<()>;  // 换上，或扔掉
    async fn logout(&self, c: &Conn) -> Result<Option<String>, TokenErr>;  // Some = 要告诉你的那句
}
// agent-std/src/mcp/login.rs
pub async fn start(p: &Arc<Pool>, c: &Conn, scope: &[String]) -> Result<Step, String>;  // Step { url, login, say /* 要打印的几行 */ }
pub async fn finish(p: &Arc<Pool>, login: &str, paste: Option<&str>) -> Result<Done, String>;  // Done { account, was /* 换了账号：原来是谁，C-9 */, scopes, missing, notes }；paste 没给就等回调
```

- C-21 传输用 `rmcp`（版本、特性见 `Rust选型/proto.md`），换成 `net::guard::client` 给的客户端；连接的 `url base hosts` 里的主机由这里加进 `Rules.allow`：你亲手写的公司内网地址要能连。登录的几步（找元数据、登记、换令牌、续期、撤销）也用它，重定向到云元数据地址照样拦（E-151）。结果转回 JSON 进同一个 `outcome()`。
- C-22 登录一条路，命令行、网页都走它：
  1. 找登录服务器的元数据；文件写了网址就不找。
  2. 客户端编号：文件写的 → CIMD（我们公开的一个网址，现在没有，跳过）→ 动态登记 → 问你要，显示模板的 `help`。
  3. 要的范围是文件里的、以前给过的、`--scope` 新要的合在一起，所以为一个动作再登一次，老的不会丢。`--write` 是这份文件里每个会写的动作要的最小那个，全带上：Google 的同意页一样一个勾，你勾哪几样给哪几样（https://developers.google.com/identity/protocols/oauth2/resources/granular-permissions ），不用为发信、改日历、传文件各登一次。只给了读的，登完多打一行 `Read only for now. To let it also make changes: openagent connect login google --write`。PKCE S256 加 `state`，在 `127.0.0.1` 开临时端口接 `/callback`；对方要固定的写 `redirect_port`。
  4. 有桌面就打开浏览器：只自动打开 `https`，和本机（`127.0.0.1` `localhost` `[::1]`）的 `http`；别的只打印，加一句 `OpenAgent did not open it because it is not https.`。打开用 `outside::open_page(url)`（起程序只有一个口，`box.md` E-200，所以住在 `env/outside.rs`），`openagent ui`（`gateway.md` S-24）也用它：写了环境变量 `BROWSER` 就用那个程序；没写，macOS 用 `open`，Linux 用 `xdg-open`，Windows 用 `rundll32.exe url.dll,FileProtocolHandler`（[Go 的 open 库就这样开](https://github.com/skratchdot/open-golang/blob/master/open/exec_windows.go)）。没有桌面 = Linux 上 `DISPLAY`、`WAYLAND_DISPLAY` 都没有，或者是 ssh 连进来的（有 `SSH_CONNECTION`，三个系统都算）。网址当一个参数传，不经 shell，Windows 不用 `cmd /c start`：网址是对方给的，mcp-remote 就这样被人执行过命令（CVE-2025-6514，https://research.jfrog.com/vulnerabilities/mcp-remote-command-injection-rce-jfsa-2025-001290844/ ）。总是打印 `Open this page and sign in: <网址>` 和 `On another machine? The last page will not load. Copy its address and paste it here.`
  5. 回调和贴回来的，先到的算；对 `state`、`iss`；10 分钟没来就放弃。换令牌、存盘、查账号。要打印的几行由 `finish` 拼好放进 `Done.notes`，命令照印：`google is signed in as me@x.com`（没写 `[account]` 的到 `signed in` 为止）、`Given: r a.send`，少给了的再一行 `Not given: b.edit`，范围空格隔开、照要的次序；别的提醒接在后面。
- C-23 经 `Cmd` 分两步：`conn login {name, scope?}` 回 `{url, login}`（`scope` 是还差的那一个，写 `write` 就是 C-22 的 `--write`；手机、网页上点一下就带着它来，不用回电脑敲一长串），`conn login {name, login, paste}` 收尾，网页也能替别处的机器登录。`paste` 当密钥，不进 `events`。**在手机上也做得完**：点了按钮，回 `Open this page and sign in: <网址>`，加一句 `The last page will not load. Copy its address and send it here.`；你把那个地址发回来，照 C-80 ② 收尾。点一次就开一次新的登录，上一次作废，不照“点两下只办一次”（C-131）：10 分钟过了的、少勾了一项的，都能再点。
- C-24 令牌放 `~/.open-agent/tokens/<连接>.json`（0600）：`{issuer, client_id, client_secret?, access, refresh, exp_ms, scopes, account, gen, signed_ms, state: ok|login|off}`，第一次存 `gen = 1`；`signed_ms` 是你登录的时刻，续期不改它。项目里的连接文件（`<项目>/.open-agent/connections/`）另用自己的一份，文件名是 `<连接>@<项目根路径哈希的前 8 位>.json`，锁文件也跟着：两个项目各有一个 `crm`，登的是两个账号，不会互相盖掉。每次存都走 `os::replace_file`；真值登记进 `Vault` 的遮盖表。`issuer` 变了旧的作废。
- C-25 **续期只有这一段代码**，剩不到 60 秒才续：① 进程内同一连接只有一个在续；② 拿 `<连接>.lock` 文件锁，30 秒拿不到当断网办；③ **重读文件**，`gen` 变了而且没过期就直接用；④ 请求放在单独的任务里，你按了取消也做完、存完；⑤ 成了 → `gen + 1` 存盘后再用。`invalid_grant` → 改成 `login`。断网、5xx → 旧的没过期先用，过期了回 `Error`，状态不改。对方换了新令牌、我们没存上，要你重登。
- C-26 接口回 401：强制续一次、重发一次。**续期被拒（`invalid_grant`），或根本续不了**（没有 `refresh`、用的是钥匙）→ `login`。续期成了、重发还是 401 → 只算这一次调用 `Error`，原话给模型，连接照用：是这一个接口不认，重登没用。403 说范围不够：`needs the scope <范围>; run: openagent connect login <连接> --scope <范围>`，状态不改，池调 `on_scope`；钥匙、命令行登录的没有范围可补，对方的原话后面接 `this login may not do that; change what it may do at <manage>, then try again`，不调 `on_scope`，步骤照缺材料交，你弄好了答一句就接着做；后台的步骤交 `blocked`、`need = "conn:google <范围>"`，`connect::wire` 接的那头 `tell` 你（键 `scope:<连接>:<范围>:<第几天>`，从头一次说的那刻数，一天最多一次：少勾了一项的、当时没空弄的，满一天还在等就再说一次），带一个 `Allow this` 按钮，点了就是 C-23 带 `scope` 的那条。调了 `on_scope` 的，给模型的那句后面接 `; the user was sent a button for this, so ask them to press it`。在手机上聊着碰到的，也发这一条，不叫你回电脑敲命令；弄好了你说一句，它接着做。变成 `login` 时（对方网站上撤了权也是）池调 `on_state`，`connect::wire` 接的那头 `tell` 一次 `"google" needs a sign-in: openagent connect login google`，键 `login:<连接>:<gen>:<第几天>`（从头一次说的那刻数；再说的那几次，见 C-109；钥匙、命令行的每次回到 `ok` 也 `gen + 1`）；浏览器登录的那种，这条通知带一个 `Sign in` 按钮，点了就是 C-23，手机上也登得完；钥匙、命令行登录的没有按钮，要到电脑上敲那条命令。之后的调用回 `blocked: use google | rule: the sign-in has ended | to allow: openagent connect login google`；步骤交 `blocked`、`need = "conn:google"`。用不到它的步骤不停。`submit` 的说明第 3 批起多一句，不然模型不知道有这条路：`If a tool needs a sign-in or one more permission, submit "blocked" with need "conn:<name>" or "conn:<name> <scope>", copied from the error. The step goes on by itself once it is done.`
- C-109 **登录好了，等着的步骤自己接着做**。步骤那边由 W 开一条键是 `conn:google` 的等待，不建待办（`auto.md` W-56）。登录收尾：令牌先落盘，再一个事务里记下 `conn.login` 并调 `wait::arrive(tx, "conn:google", {account}, seq)`。`wait::start` 的 `known` 就是 `connect::known`：文件里有这个名字就算有，登没登录不管；没有的当缺材料（W-107）。**差的是一个权限的，键里带着它**，`conn:google <范围>`：给到的范围里有它，才算到；勾了并列的另一个也行（C-226：有一个就能做），可只看 `scope` 头一个就是它的那几样工具，要个个都过得了，一样都没有的只认头一句：早给过发信的，等的是改标签，两样在发信那里并列，在改标签那里不是，算到了就放出来又被拦。连接的状态一直是 `ok`，只看状态，步骤放出来又被拦，30 秒转一圈。断在两步中间的、在别的终端登录的，由 C 补：每 30 秒拿 `wait::conns(rd)` 的名单看一眼（`oauth` 看令牌文件，`key` 看密钥换没换，`cli` 跑一次 `check`），回到 `ok` 就在事务里调同一个函数。你的设备连上了也走这里（C-190）。有步骤在等、离上一次说满一天的，这一眼里再说一次，写上是哪几个任务在等、怎么不等（同 C-190），等登录、等权限都一样：登录周一断的，周四才有步骤来等，周四当场就说。第几天从头一次说的那刻数，不是一过零点就响。给到了哪些，看登录时记下的那几个（对方没说的，C-226）。问 `known` 时先按空格切开，只拿名字。没有步骤在等的不进这一轮；`key` 类在每次调用前比一下密钥的摘要（不联网），和变成 `login` 时的不一样，就当场重来，先查一次账号（C-9）。
- C-27 `logout`：拿同一把锁（不然正在续期的会把它写回来）→ ① 文件改成 `off` 并落盘，从此谁都不能用（每次用前看 `gen` 和 `state`）；② 向撤销地址（`revoke`，没写用对方元数据里的）POST：先交续期用的那个，再交眼前这个（RFC 7009）。头一个收下就算成了，后一个回什么都不管：Google 撤一个，另一个跟着没，再交它回 400；回 400 带 `invalid_token` 的也算成，早就不管用了；③ 删掉令牌，说一句哪几条规则、步骤还在用它，要等你再登才接着做。② 失败、没有撤销地址的照做 ③，并说 `signed out here, but the service did not confirm; remove access at <网址>`，网址用 `manage`，没写用 `revoke`，再没有用 `issuer`。正在跑的调用让它做完；池里开着的那条，没有调用在跑就当场关，别的进程里的下次用之前看到 `off` 就关。

**为什么**：贴网址比设备码通用：Google 的设备码没有 `drive.readonly`（https://developers.google.com/identity/protocols/oauth2/limited-input-device ）。没桌面的机器没有系统钥匙串。

**现有代码**：`crates/agent-std/src/provider/http.rs:39` 的 `client()`、`:70` 的 `retry_after_ms`。

**套用还是自己写**：发现、登记、PKCE、换令牌用 `rmcp`；跨进程加锁的续期、撤销它没有，自己写。约 480 行。

**怎么测**（`conn_login.rs`、`conn_tokens.rs`、`mcp_remote.rs`，本机假服务）：正常 `paste_finishes_on_headless`；出错 `wrong_state_rejected` 等；断电 `two_processes_refresh_once` 等；`conn_login_releases_blocked_step`（`conn_cmd.rs`）；不许误伤 `auth_server_down_uses_old_token`。

## 4 不写代码，把 HTTP 接口和命令行变成工具 {#connect-4}

**做完是什么样**：写几行，模型就多一个工具。

**怎么做**：`[tool.<名字>]` 的键：`about class args timeout_ms`；HTTP 用 `method path query headers body body_kind`（`json` 默认、`form multipart related raw`）；命令行用 `run stdin`；结果用 `result`（`json` 默认、`text file mail`）`keep page decode receipt`；写信的 `mail`、另要一个权限的 `scope` 见 C-226；动作的键在第 5 节。`path`、`run` 都没写，就是给 MCP 服务自带的同名工具补说明。

- C-29 参数短写：`{ q = "string", max = "integer?" }`，`?` 可省；要说明写表 `{ type, about, enum, default }`。类型有 `string integer number boolean object file` 和 `string[]` 这种。多给的参数报错。
- C-30 `{{…}}` 的根只有 `args account cursor since item receipt target version biz_key biz_hex which mail`，写错读文件时就报。`{{since}}` 写成 `2026-12-22T08:59:00Z`（UTC，到秒），要秒数的写 `{{since.s}}`，毫秒的写 `{{since.ms}}`。整个字符串就是一个 `{{…}}` 时保留原类型；可省的没给就去掉这个键；`path` 里逐段编码，`/` 也编；换完整段正好是 `.` 或 `..` 的报 `"id" is ".."; it would change the address`，不发请求：网址库会把它化掉，编码挡不住。换进来的内容不再当模板。
- C-31 命令行不经 shell，`run` 一项是一个参数，数组展开成几个。值以 `-` 开头会被当成选项：写成 `--title={{args.title}}` 或前面有一项 `--` 就放行，别处报 `"title" starts with "-"; it would be read as an option`。你自己配的在隔离外、它自己的空目录里跑，罩着 C-206 那一层：跑什么由文件定死，它要用你的登录；程序是会话改得了的，进会话的隔离，下载放它自己的目录（`box.md` E-201）；要在项目里跑的写 `cwd = "project"`（C-124）。
- C-32 `json` 只留 `keep` 列的字段，没写全给。一次一页，还有就附 `next_page`，工具自动多一个可省的 `page` 参数。`file` 自动多一个必填的 `save_to`；读写文件都经会话的环境，权限、存档点照常。
- C-33 **被限速了，等到对方说的时刻再发。** 不超过 30 秒就等完重发，再长回 `Error`，末尾加 `; try again at 2026-12-22 09:00:31 UTC`。`at_once` 到了就排队。
  - 这些算限速：429、529；带 `Retry-After` 的 403，读的时候带着它的 503（写的回 503，带不带都照 C-34 当说不清：Notion 写着 “A write can save its change and still return this code”，https://developers.notion.com/reference/status-codes ）；带 `x-ratelimit-remaining: 0` 的 403（GitHub）；403 的正文、或者命令行退出码非零时的输出里，有 `[limits] busy` 列的词，不分大小写（Google 写 `rateLimitExceeded`，AWS 写 `RequestLimitExceeded`）。别的 403 照 C-26 办，不等。
  - 等到几点：先看 `Retry-After`，再看 `x-ratelimit-reset`（减的是同一个回应的 `Date`，不是本机的钟：本机慢三小时，就会三小时不拉），都没有按 60 秒。被限速是没做成，写的也回 `Error`，不算说不清。
  - 理由：Google、GitHub 限速回的是 403。当成“没权限”，会叫你重新登录，登了也没用。
- C-34 结果分类，全仓只有这一张。`Error` 的文字：`POST /v1/tickets returned 422: <对方原话，最多 500 字，遮盖过>`。

| 发生了什么 | 读 | 写 |
|---|---|---|
| 没连上、没发出去、4xx、退出码非零、`isError` 是真 | `Error` | `Error`；写了 `lookup` 的，409 和退出码非零按 `Unknown` 去查：可能已经做成了。没写 `lookup` 的命令行，输出里有 `act.md` P-116 那份 `unsure` 名单里的字（`Read timeout`、`Connection was closed before we received`），照下一行办：当成没做，账本会换一个新编号，再来一次就是第二台机器 |
| 发出去后断开、超时、5xx；`fail.unsure` 列的字（Slack 的 `internal_error`、`fatal_error`：“It's possible some aspect of the operation succeeded before the error was raised.” https://docs.slack.dev/reference/methods/chat.postMessage ） | 重发一次，再不行 `Error` | `Unknown`；写了 `idem` 的先用同一个编号重发一次（对方说了等多久就先等，不超过 30 秒；没说的隔 1 秒），重发成了才算成（重发的 `DELETE` 回 404、410 也算），回别的（409、429、任何错）都还是 `Unknown`：那说的是这第二次，头一次可能已经做成了，当成没做就会换个新编号，多出第二份。隔了重启、或者你答了“没成”再用同一个编号发的（账本那一行 `resent` 是真），回 409，或者话里有 `idempoten`、`ClientTokenConflict`（不分大小写），也是 `Unknown`，写没写 `lookup` 都一样：对方说这个编号用过了，我们的编号不会和别人重，多半头一次就成了。问你时后面带上对方这句话 |
| 你取消了；命令行超时、被杀 | `Error` | `Unknown` |

**三个完整例子**

① Google 网盘：登录、分页、下载、增量（`object` 是哪件东西，`version` 是第几版）。官方模板里还有 Gmail 和日历，这几个名字前面都带 `drive_`（C-227）

```toml
about = "Google Drive, read only"
help = "Open https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true , create a Personal mode client, and paste its id and secret."
verified = "real"
[http]
base = "https://www.googleapis.com"
[auth]
kind = "oauth"
authorize = "https://accounts.google.com/o/oauth2/v2/auth"
token = "https://oauth2.googleapis.com/token"
revoke = "https://oauth2.googleapis.com/revoke"
manage = "https://myaccount.google.com/permissions"
client_id = { secret = "google-client-id" }
client_secret = { secret = "google-client-secret" }
scopes = ["https://www.googleapis.com/auth/drive.readonly", "https://www.googleapis.com/auth/userinfo.email"]
extra = { access_type = "offline", prompt = "consent" }
[account]
path = "/oauth2/v2/userinfo"  # 不用网盘的接口查：你只勾了 Gmail 就查不到是哪个账号
field = "email"
[tool.search]
about = "q is Drive search syntax, e.g. name contains 'budget'"
path = "/drive/v3/files"
args = { q = "string", max = "integer?" }
query = { q = "{{args.q}}", pageSize = "{{args.max}}", fields = "nextPageToken,files(id,name,mimeType,modifiedTime,version,webViewLink)" }
page = { next = "nextPageToken", query = "pageToken" }
[tool.download]
about = "Ordinary files. For Google Docs, Sheets and Slides use export"
path = "/drive/v3/files/{{args.id}}"
args = { id = "string" }
query = { alt = "media" }
result = "file"
[tool.export]
about = "Google Docs, Sheets, Slides, up to 10 MB. type is e.g. application/pdf or text/csv"
path = "/drive/v3/files/{{args.id}}/export"
args = { id = "string", type = "string" }
query = { mimeType = "{{args.type}}" }
result = "file"
[stream.files]
start = { path = "/drive/v3/changes/startPageToken", field = "startPageToken" }
path = "/drive/v3/changes"
query = { pageToken = "{{cursor}}", fields = "nextPageToken,newStartPageToken,changes(time,removed,fileId,file(name,version,lastModifyingUser))" }
items = "changes"
next = "nextPageToken"
done = "newStartPageToken"
object = "drive:{{item.fileId}}"
version = "{{item.file.version}}"
order = "{{item.time}}"
actor = "{{item.file.lastModifyingUser.emailAddress}}"
gone = "removed"
now = { path = "/drive/v3/files/{{target}}", query = { fields = "version" }, field = "version" }
full = { tool = "search", args = { q = "trashed = false" }, items = "files", object = "drive:{{item.id}}", version = "{{item.version}}" }
recent = { tool = "search", args = { q = "modifiedTime > '{{since}}'" }, items = "files", object = "drive:{{item.id}}", version = "{{item.version}}" }
```

② 公司内部工单：一把钥匙、能写、重发不会建两张、能查、能撤、改之前对版本

```toml
[http]
base = "https://tickets.corp.example"
[auth]
kind = "key"
key = { secret = "tickets" }
header = "X-Api-Key"
[tool.find]
path = "/v1/tickets"
args = { text = "string" }
query = { q = "{{args.text}}" }
keep = ["items.id", "items.title", "items.state", "items.url"]
[tool.create]
class = "change"
method = "POST"
path = "/v1/tickets"
args = { queue = "string", title = "string", text = "string" }
headers = { Idempotency-Key = "{{biz_key}}" }
body = { queue = "{{args.queue}}", title = "{{args.title}}", text = "{{args.text}}", external_ref = "{{biz_key}}" }
target = "{{args.queue}}"
title = "Open ticket: {{args.title}}"
idem = true
lookup = { how = "exact", path = "/v1/tickets", query = { external_ref = "{{biz_key}}" }, found = "items.0" }
undo = { title = "Close the ticket", tool = "close", args = { id = "{{receipt.id}}" } }
receipt = { id = "id", url = "url" }
makes = true
[tool.close]
class = "change"
method = "PATCH"
path = "/v1/tickets/{{args.id}}"
args = { id = "string" }
headers = { If-Match = "{{version}}" }
body = { state = "closed" }
target = "{{args.id}}"
version = { path = "/v1/tickets/{{args.id}}", field = "etag" }
```

③ 命令行：借 `gh` 自己的登录

```toml
[cli]
command = "gh"
[auth]
kind = "cli"
check = ["auth", "status"]
login = "gh auth login"
[tool.pr-diff]
class = "read"
run = ["pr", "diff", "{{args.number}}", "--repo={{args.repo}}"]
args = { repo = "string", number = "integer" }
result = "text"
[tool.pr-comment]
class = "send"
run = ["pr", "comment", "{{args.number}}", "--repo={{args.repo}}", "--body={{args.text}}"]
args = { repo = "string", number = "integer", text = "string" }
target = "{{args.repo}}#{{args.number}}"
receipt = { url = "$text" }
```

- C-235 **自己改的，认得出是自己改的。** 规则盯着 GitHub，它的任务在上面评论一句，又把规则叫醒，一直转下去。光看“是谁改的”不行：连接登的多半就是你的账号，你自己在网页上评论一句，写的也是这个名字，会一起被跳过。所以问动作账：
  - 会写的工具写 `touches`，动到的是流里的哪几件：`touches = ["issue:{{args.owner}}/{{args.repo}}#{{args.number}}", "comment:{{args.owner}}/{{args.repo}}#{{receipt.id}}"]`。动手以前先填参数里就有的，带 `{{receipt.…}}` 的照原样留着，等做成了、或者事后查到了再填（`action::halfway` 见到它，就知道这一件还说不全）；和这一次从几点做到几点一起记在 `actions.touches`（`ledger.md` L-58）；命令行的只记这两个时刻；沿用一行再试的，时刻、钟差都重记这一次的。写了 `touches` 的动作一律记账，发给你自己的信、改自己东西的也记（`act.md` P-94）。
  - `action::behind` 拿事件的编号和时刻去比：编号是其中一件（不分大小写），时刻又落在那一段里（还没有准信的，算到现在；先减掉那一刻的 `skew_ms`，快慢都减，换成对方的钟，前后各放 3 秒；只准到分的按那一分），就是那个任务引出来的，规则往下照 `auto.md` W-38，等回信的照 W-123。时刻取流的 `field`，没有的取 `order`；通知没写时刻的，拿收到的时刻，往回放宽到 10 秒；都没有的只比编号。
  - **命令行做的比网址。** `gh pr comment`、`gh issue comment`、`gh pr create`、`gh issue create` 都打印一行网址，回执记的就是它（`ledger.md` L-139）。流里写 `link = "{{item.html_url}}"`：和它一样，或者它以 `link` 加 `#` 开头，时刻又落在那一段里，就是那条命令做的。
  - 比不上的一律当是外面来的，照常开工：`git push`、`curl` 没有东西可比，光凭时刻去猜，一条命令跑一刻钟，这段里你写的话就全丢了。真转起来，由 `auto.md` W-38 第 5 条拦。
  - 账号只有我们在用的（Slack 的机器人），`[account]` 写 `bot = true`：它说的都是我们说的，聊天那边发出去的也认得。
  - 你自己、别人后来又改过的，时刻更晚，照常给。夹在两次拉取中间、又在我们那次以前的，对方只给最后一次，看不出来；要每条评论都认得出是谁写的，盯 `github/comments:<owner/repo>`（`tools.md` T-147）。
  - 断电：`touches` 和那两个时刻跟着账本走，重拉一遍答案一样。

- C-226 **写信、读信，和另要一个权限。** 四个键，都写在 `[tool.<名字>]` 里：

| 键 | 做什么 |
|---|---|
| `mail = { from, to, cc, subject, text, reply_to, files }` | 拼成一封标准的信：UTF-8，附件照原样，`Message-ID` 是 `<{{biz_key}}@openagent.invalid>`。`{{mail}}` 是整封信的 base64url，放进 `body` 里对方要的位置。`reply_to` 是回哪一封：写那封信的 `message_id`，拼成 `In-Reply-To`、`References` 两行，从不写 `Reply-To`（不然读来的一段话能让对方的回信寄到别处），对方的信箱靠它把来回的信串在一起（Gmail 还要同一个 `thread` 和标题，https://developers.google.com/workspace/gmail/api/guides/threads ） |
| `result = "mail"` | 读 Gmail 那种一层套一层的信，给模型 `from to cc subject date thread message_id text files`，`files` 是 `[{id, name, size}]`。`text` 取 `text/plain`，没有就把 `text/html` 转成文字，字符集照那一段的头转 |
| `decode = "data"` | 和 `result = "file"` 一起用：文件内容在回应的这个字段里，是 base64，两种字母表都认 |
| `scope = ["…/gmail.send", "…/gmail.modify"]` | 做这个动作要有其中任何一个权限。登录给过的里一个都没有，不发请求，直接回 C-26 那句，点名第一个，后面接 ` (or --write, for everything it can change there)`。登录时对方没说给了哪些的，记成要的那几个：和要的不一样才非说不可（“OPTIONAL, if identical to the scope requested by the client; otherwise, REQUIRED”，https://www.rfc-editor.org/rfc/rfc6749#section-5.1 ）；两样都没有的照发 |

  - `from to cc subject reply_to` 里有换行的不发：`"subject" has a line break; it would add a line to the mail's header`。正文随便换行。挡的是信里读来的一段话被填进标题，悄悄多抄送一个人。
  - `scope` 的理由：默认只要只读权限（`tools.md` T-79）。头一次要写的时候，一句话说清敲什么，比对方回一段看不懂的 403 强；给过更大的权限，不该再拦。
  - 断电：拼信不存东西；发到一半断了照 C-34，重来还是同一个 `biz_key`，所以还是同一个 `Message-ID`。

```rust
// agent-std/src/mcp/letter.rs，不联网
pub fn build(l: &Letter, key: &str) -> Result<Vec<u8>, String>;  // Letter { from, to, cc, subject, text, reply_to, files: Vec<(String /* 文件名 */, Vec<u8>)> }
pub fn read(payload: &Json) -> Json;  // Gmail 的 payload → 上面那几样
```

**为什么**：`agent-std` 不能依赖 `agent-flow`，换字函数另写一份。

**现有代码**：参数分开传、没有 shell 的 `ExecSpec`（`crates/agent-runtime/src/traits.rs:406`）；读流上限照 `crates/agent-std/src/provider/http.rs:155`。

**套用还是自己写**：约 660 行，信约 150 行。

**怎么测**（`conn_render.rs`、`conn_http.rs`、`conn_cli.rs`）：正常 `three_examples_run`（夹具就是上面三份）；出错 `dot_segment_rejected` 等；断电 `cut_after_send_keeps_biz_key`；不许误伤 `dash_after_double_dash_ok` 等。C-226 和 C-33 里 429 以外的几种在 `conn_ways.rs`：`letter_is_built_for_any_mail_program`、`busy_words_mean_wait_not_sign_in`、`wider_permission_counts_too`。

## 5 会写的动作：查有没有做成、回执、撤销 {#connect-5}

**做完是什么样**：账本（`ledger.md` 第 8 节）要的都写在连接文件里。

**怎么做**：工具上的键，MCP 的工具也用同样的键补：

| 键 | 写法 |
|---|---|
| `class target title files amount currency` | 给 `actions::describe`（P）；`class` 是 14 类之一，`amount` 是付款金额；`currency` 写哪个参数是币种，或直接写 `"CNY"` 这样三个大写字母，没写当 `USD`（`act.md` P-9） |
| `asks = "server"` | 对方动手前自己会当面问你，写在文件最上面管全部工具（C-120） |
| `text` | 正文是哪个参数（C-117） |
| `idem = true`、`"saves-errors"`、`"same-result"` | 前两种是对方认编号，第二种见 C-122；请求里（MCP 的工具是 `fill` 里）必须真用到 `{{biz_key}}` 或 `{{biz_hex}}`，否则这个工具报错。`"same-result"` 不用编号：请求本身再发一遍，结果也一样（移进回收站、按邮箱存联系人）。三种断了都先重发一次（C-34）；重发的 `DELETE` 回 404、410，是头一次已经删了，算 `Ok` |
| `touches` | 动到的是流里的哪几件，C-235 |
| `makes = true` | 叫一次就多一件新东西（建日程、开工单、起一条流程）；改状态、开关的不写。断了重做时，同样的不建第二件（`ledger.md` L-62） |
| `fill` | 只给 MCP 的工具：`{ action_id = "{{biz_key}}" }`。叫它以前由连接池填进参数；模型看到的参数说明里没有这一项，自己写了也盖掉。能用的根和请求一样（C-30）。HTTP、命令行的工具直接写在请求里 |
| `lookup` | `how = "exact"` 按我们的编号查，`"search"` 只能搜；`found` 是取哪条；`has` = 只认含这串字的那条；`open`、`same` 见 C-36；能用 `biz_key biz_hex target since account args`，`args` 从会话日志里那次调用取，取不到（原文抹掉了）当查不出 |
| `preview`、`version` | 只能是读的，或存草稿的工具；读到的版本用在 `{{version}}`。流上写 `now = { path, field }`，按对象查版本用（C-110） |
| `undo` | `{ title?, tool, args, within_hours? }`，能用 `receipt args`；`title` 是按钮上的字，没写用 `Undo: <动作的标题>` |
| `receipt`、`price_usd` | `{ id, url }` 两条路径，`$text` 是整段文字；每次多少钱，数字或回应里的字段（C-135） |

```rust
// connect/action.rs，都不开事务；core: &Core，conn: &str
pub fn receipt(tool: &ToolSpec, result: &ToolOutcome, at_ms: u64) -> Receipt;  // 从日志里的结果取，重放得到同样的
pub async fn lookup(core, action: &Action) -> Found;  // Found { Yes(Receipt) | No | Unsure(原因) | Offline }
pub async fn preview(core, action: &Action) -> Result<Option<String>, String>;  // Err 是对方报错的原话；没回音是 Ok(None)
pub async fn version(core, conn, object: &str) -> Option<String>;  // C-110
pub fn undo(tool: &ToolSpec, args: &Json, receipt: &Receipt) -> Option<Undo>;  // Undo { title, tool, args, within_hours: Option<u32> }，C-38；只算不调
pub fn on_answer(tx: &mut Tx, key: &str, a: Option<&Answer>) -> Result<(), DbError>;  // connect::on_answer，键 `account:<连接>`（C-9）；None = 到期，当 no
pub fn saves_errors(core, conn, tool: &str) -> bool;  // C-122
pub fn wire(core: &Core);  // 开机时把池接上账本和通知（C-26、C-35）
pub fn account(core, conn) -> Option<String>;  // 登录的是谁：上次查到、存着的那份，不联网
```

- C-135 **`price_usd`**：写数字的，连接池登记工具时换成微元，填进 `annotations.openagent.price_micros`（C-39），动手以前钱够不够只看这一格（`runner.md` R-118）；做成一次报一份用量（`model` 填工具名、token 填 0、`cost_micros` 填单价，`ledger.md` L-24）；写的是 `$.a.b` 这样的路径，就从回应里取，取不到、不是数的这次不报。对方明确说没成的（C-34 判成 `Error`）不报；结果不明的（`Unknown`）照报。理由：对方说了没成的多半不收钱，说不清的多半已经收了，宁可多记。
- C-35 `biz_key` 怎么到请求里：池默认用 `oa-` 加 `sha256(会话 + 换行 + 调用)` 前 32 位；`Wire.biz_key` 换掉它，回 `None`（没进账本）还用默认的。MCP 的工具没有请求可写，用 `fill` 带过去（上面那张表）。`connect::wire` 接到 `action::find`，是 `parts.rs` 里 `boots` 的第一行，会话接着跑、不明的动作去查都排在它后面；对话进程没有账本，不接。`biz_hex` 去掉 `oa-`，给 Google 日历用。
- C-36 `lookup`：`found` 有值 → `Yes`；调用成功而没有，或者 `how = "exact"` 的回了 404 → `No`；调用没成、要登录 → `Unsure`；请求根本没发出去（连不上、解析不了名字）→ `Offline`，L 不算一次（`ledger.md` L-65）；同样是连不上，别的主机还答着话的（`guard::others_up`，`box.md` E-236）→ `Unsure`：`crm.corp.example cannot be reached, but the network is up`，不然 VPN 没开、那台机器下线了，就永远停着，你一句都听不到；这个连接已经删了 → `Unsure`：`crm is no longer connected; it cannot be asked`。你的设备拿编号去问，照 C-192。`No` 能不能信由 L 按 `how` 决定。写了 `page` 的翻到底，最多 10 页。
  - **`since` 照对方的钟算**：动作建立的时刻往回 60 秒，再减掉本机快了多少（慢了当 0：早问一点不碍事）。这个差有正有负，`guard::skew_ms(<这个连接的主机>)` 给（`box.md` E-236；命令行的连接没有主机，用外网的）；记意图时抄进 `actions.skew_ms`（`ledger.md` L-58），以后钟调准了也还是当时那个。理由：本机快五分钟，刚发出去的信在对方那里是五分钟以前的，照本机的钟搜不到，当成没做，又发一封。
  - **只能搜、对方又不带我们编号的，要认得出是不是这一封**：`open = "<同一份文件里读的工具>"`、`same = ["subject", "text"]`。搜到的从新到旧拿它的 `id` 逐个打开，最多 10 个；已经是账本里别的动作的回执的，跳过；`same` 那几样和这次调用的参数一样才算（收件人照 `act.md` P-12 拆成地址比；别的把空白、换行并成一个空格再比，`text` 只比前 500 个字）。理由：只看收件人和时间，你自己刚给同一个人写过一封，就会当成我们发成了，真的那封再也没人发。
- C-37 回执放在 HTTP 工具结果的最后一块 `[receipt] {"id":…,"url":…}`；两样都取不到就不写这一块，`receipt()` 的 `text` 取结果的前 200 个字。
- C-38 `undo` 是一次新动作，照样过权限和账本；`within_hours` 照文件填，没写是空。动作变 `done` 时 L 调 `connect::undo` 算好存着（`ledger.md` L-70）。
- C-39 会写而没写 `class` 的不挡，照 `act` 的默认分类，`test` 提醒一句。MCP 服务自带的 `annotations.openagent` 先删掉，再填连接文件里写的、登录的是哪个账号（`account`，`act.md` 2.2 靠它认“发给自己”；P-8），在这台电脑上跑的填 `here`（C-207），文件写了 `level`、`max_data` 的也填上，参数类型是 `file`、`file[]` 的自动算进 `files`（漏写了，批准单上看不到附件叫什么，附件自己的级别也没人比，`act.md` P-48、P-63），另带 `file`（`connections/x.toml`，拦下来时要说是哪个文件），写了数字单价的带 `price_micros`（C-135）。理由：服务不能替自己定类别。
- C-122 `idem = "saves-errors"`：对方连失败的回答也按编号存着。Stripe：“Retries with the same key return the saved response, including `500` errors.”（https://docs.stripe.com/api/idempotent_requests.md ）。拿原来的编号再试，回来的还是那次失败，所以 `lookup` 答了确切的“没有”（`how = "exact"`）以后换一个新编号再做（L-62 问 `saves_errors`）；别的时候和 `true` 一样，不换号。
- C-110 凭证确认前只能用本地已有的版本，不向未信任站点发 `now`、预览或其他探测。获准的动作不自动批准额外请求。必需的版本无法在本地核实，也不能由同一次请求的条件写保证时，就不执行。其余情况查 `version`：先看 `synced` 里记着的，只信还有人在拉的（照 `synced.stream` 那个全名 `files#auto` 找得到游标、1 小时内同步过；去掉 `#` 后面的才是文件里的流名）；没有，再用流上写的 `now` 只读地问一次，`{{target}}` 是对象去掉第一个 `:` 和它前面的字。没写 `now`、没登录、问不到都答 `None`，用的人当“说不清”办。 OA09 有版本保护的修改只用批准时冻结的原版本作 If-Match 或等价条件。缓存或复读不能替代原子写，412 记冲突并要求重读重批，无受信原值、服务不保证条件时停止。

**为什么**：刚做的搜不到不等于没做，所以和 `exact` 分开。**套用还是自己写**：约 240 行。

**怎么测**（`conn_action.rs`；要一个会动手的设备时用 `packs/computer/sim/device.py --state <文件>`，`tools.md` T-78）：正常 `receipt_from_three_ways`；出错 `idem_without_key_rejected`；断电 `same_biz_key_after_restart`；不许误伤 `tool_without_class_still_runs`。

## 6 增量同步 {#connect-6}

**做完是什么样**：只取变了的，不丢不重；随时能全量对一遍。

**怎么做**

```sql
CREATE TABLE cursors (
  conn TEXT NOT NULL, stream TEXT NOT NULL, account TEXT, value TEXT, at_ms INTEGER NOT NULL,
  full_ms INTEGER, full TEXT, err TEXT, err_ms INTEGER, PRIMARY KEY (conn, stream)) STRICT;
CREATE TABLE synced (
  conn TEXT NOT NULL, stream TEXT NOT NULL, object TEXT NOT NULL, version TEXT, seen_ms INTEGER NOT NULL,
  PRIMARY KEY (conn, stream, object)) STRICT;
CREATE INDEX synced_object ON synced (conn, object);   -- C-110
```

```rust
// connect/pull.rs
pub enum From { Cursor, Since { ms: u64, at: Option<String> /* 上一批的 `Batch.at` */ }, Now, Full }
pub async fn pull(core: &Core, conn: &str, stream: &str, from: From) -> Result<Batch, PullError>;  // 只读外面，库里只许写 C-169 的限速状态；游标与业务数据由调用方交
pub fn streams(app: &App) -> Vec<String>;  // 能等的来源，写成 `<连接>/<流>`，按名字排；停用的、写坏的不列，没登录的列；看 `App` 里读好的那份，不联网。`auto.md` W-123 和规划方（`route.md` M-85）用同一份
pub fn takes(app: &App, feed: &str) -> bool;  // 这个来源等不等得了，C-224；`github/prs:acme/app` 真，`github/prs` 假
pub fn fields(app: &App, feed: &str) -> Option<Vec<String>>;  // 这条流的一条里有哪几格，C-225；没写的 None
pub fn advance(tx: &mut Tx, b: &Batch) -> Result<(), Moved>;  // 在调用者的事务里
pub fn forget(tx: &mut Tx, conn: &str, stream: &str) -> Result<(), DbError>;  // 也是，C-111
pub fn failed(tx: &mut Tx, conn: &str, stream: &str, err: &str) -> Result<(), DbError>;  // 也是，没拉到时调，C-47
pub struct Batch { pub items: Vec<Item>, pub seen: Vec<String> /* 这一页列到的全部对象，变没变都算 */, pub more: bool, pub at: Option<String> /* 只有 Since 有，C-43 */,
    /* 连接、流、旧位置、新位置、synced 要写的行 */ }  // Item { id, object, version?, order?, actor?, link?, at_ms? /* 它自己的时刻，对方的钟 */, gone, old /* 你开始用以前就有的，C-224 */, body }
pub enum PullError { Login, Later { at_ms: u64 }, Failed(String) }
```

- C-40 用的人固定三步：事务外 `pull` → **一个事务**里存条目加 `advance` → `more` 就接着来。断在提交前：游标没动，重拉，靠 `Item.id` 去重（没写就是 `object@version`，删掉的是 `object@gone@order`）。
- C-172 **`Item.body` 就是对方那条原文**：`items` 里的那一个 JSON 对象，一个键不改、不删、不改名；没了的（`gone`）是报“没了”的那一条。规则和步骤里 `inputs.event.body.<字段>` 读的就是它，和 `/hook/<名字>` 收到的正文是同一种写法。`object version order actor` 只是从它里面取出来另记的，不替换它。来源是工具的（C-184）一样。理由：两条路拿到的正文不一样，同一条规则就得写两遍；`[events]` 的完整样例见 `auto.md` W-137。
- C-184 **来源也可以是一个工具。** `[stream.<名>]` 的 `path` 换成 `tool = "changes"`，二选一；`args = { cursor = "{{cursor}}" }`，没写就给空的。工具是这个连接自己的：`[tool.x]` 里写的（脚本走 `[cli]`），或者 `[mcp]` 服务给的。一次调用是一页，答案取 `structuredContent`，没有就把唯一那段文字当 JSON 读；`items next done object version order gone` 照旧从里面取，`start`、`since`、`now` 里的 `path` 也能这样换。借的是 HTTP 工具时，翻页用那个工具自己的 `page`，它的 `keep` 在这里不裁。`stale` 在这里写回答里的一个字段名，它为真就当游标作废（C-44）。

```toml
[cli]
command = "python3"
[tool.changes]
class = "read"
run = ["/me/inbox.py", "{{args.cursor}}"]
args = { cursor = "string?" }
[stream.inbox]
start = { tool = "changes", field = "cursor" }  # 不带位置叫一次，记下起点
tool = "changes"
args = { cursor = "{{cursor}}" }
items = "items"
next = "next"
done = "cursor"
object = "mail:{{item.id}}"
version = "{{item.v}}"
```

  读连接时查，不对的只坏这条流：两个都写、都没写是 `stream.inbox: write exactly one of "path", "tool"`；没有这个工具是 `stream.inbox: no tool "changes" in this connection`（MCP 服务给的要连上才知道，拉的时候报同一句）；类别不是 `read` 是 `stream.inbox: tool "changes" is not read-only; add class = "read" to [tool.changes]`。位置、去重、断电、全量对账就是 C-40 到 C-47 那一套，一行不另写。理由：自己的脚本、只会 MCP 的系统，现在只能另写一个 HTTP 接口给它拉。不接 MCP 的 Events：它还是 Beta，最普通的工具调用就够；转正了再加一种写法。
- C-185 **拉的时候不是模型在叫它。** `pull` 经 `mcp::Pool` 直接叫：不过闸门、不进钩子、不写会话日志、不记动作账；`[limits]` 的时限和名额照算。没登录回 `Login`；限速带了时间的回 `Later`；工具报错、退出码不是 0、不是 JSON、没有 `items` 那一项，都回 `Failed`，原因是它的第一行，游标不动（W-30 照样退避）。答到一半断了的，因为只读，重叫一次，再断才算 `Failed`。`pull` 不改业务游标和条目；限速状态的唯一例外照 C-169。理由：每分钟看一次外面，不该每次都问你；读连接时已经要它是只读的。
- C-169 **拉的时候被限速，等到对方说的时刻再接着拉，不在一次拉里重发。** 被限速了（C-33 认的那几种），`pull` 不照 C-33 等：这一批前面已经拿到的几页照常交回（`more` 是真，`p` 停在被限的那一页），一页都没拿到才回 `Later{at_ms}`；429 先看 `Retry-After`，再看同一响应的 reset 与 Date，二者均不能给有效期限才等 60 秒，没写的 503 照出错办。收到限速，在交回 Later 或部分页以前独立短事务持久化截止；未到直接回 Later，不发请求。
  - 谁等：`connect sync` 自己等到那一刻接着拉，屏幕上打一行 `google is limiting requests; going on at 2026-12-22 09:00:31 UTC`；要等 15 分钟以上的不等，打 `google asked to wait until 2026-12-22 14:00:00 UTC; run the same command again after that, it goes on where it stopped`，退出码 1。规则那边（`auto.md` W-30）下一次拉就定在 `at_ms`，不算拉不到：不写 `err`、间隔不翻倍。
  - 存储由批 2A 的 G05 原 `cursors` 表承载，C09 写。保留内部键 `conn="pull:limit:"+连接身份`（C-2 不许冒用，身份按 C-24 区分全局与项目、连接名和发行方，以有界、无歧义的稳定标识编码，不用短前缀代替身份），`stream` 为连接认证层确认的稳定账号标识加类型前缀（固定匿名另键，无账号能力为连接专键，身份未确定的已登录连接停拉，绝不使用令牌或由调用者传值）。`at_ms` 为本地绝对截止。主键 (`conn`,`stream`) 冲突原子取较晚值，提交并读回有效值；不建新表。C51 统一 C-33 判定，按同一响应 Date 与 reset 之差折回受控本机时刻，Retry-After 优先。单给 reset 或 remaining 为正且无其他信号的 403 仍走 C-26。
  - 从启动首拉到每页、每次重试，Cursor、Now、Since、Full 和规则、手动、对账、脚本都在最后发出前按同键串行检查，已在途的按原身份交回限速，身份或代变了不得交业务结果。不同连接及账号互不阻塞。C-9 换账号、忘掉流、更换同号令牌不清此行，切回仍受限；不能当流列出、报错、计最后同步或重置业务游标。显式删除连接按 C-8 清理，过期清理必须按同键、同旧值且已到期。
  - 截止事务提交后即使还未交部分页就断电，重启仍等到期，从上次已提交位置续拉。W-29 的条目、排队和 advance 仍同时落库；旧位置重读未提交页靠原编号去重。截止存取失败不得返回成功页或伪称已可靠等待，停该键并告警，修复、核实期限后再开。收到响应至首次可靠提交前若整机失效，单靠旧游标无法恢复新期限。该边界单报未持久化，不能算作重启保留证明。
  - 为了在重启后也能停住，内部限速行的 `value` 存未决请求集合。每次发前与截止检查同一短事务加入本次唯一号和实例代，提交失败不发。网络在事务外，仍允许同键原有并发。每次收妥结论只清自己的号，与取较晚截止同交，失败或不明不得清，未决不随到期删。断电后先区分可证明仍在途与遗留未决，未核清的只停该键并告警。按独立收据核实原响应或服务端期限再恢复，无证不得猜 60 秒。普通无响应按既有只读重试规则办理，不能把已收限速后的存储失败当成无响应。发前、收后、清号两侧断电，均查假端次数、两路次序、业务游标和恢复后合法首拉。
- C-224 **按时间取的流怎么走。** 对方没有变更列表、只能问“这个时间以后改过的”，写成：

```toml
[stream.deals]
since = { tool = "changed", args = { type = "deals", since = "{{since.ms}}" }, field = "properties.hs_lastmodifieddate", cap = 10000 }
items = "results"
object = "hubspot:deal:{{item.id}}"
version = "{{item.updatedAt}}"
full = "since"
```

  - **起点是一个时刻。** `Now` 发一次平常的查询，拿回应的 `Date` 头当 `c`；没有这个头的、命令行的用本机时间减掉 `skew_ms()`（C-36）。**这一次也从起点往回 `overlap_s` 问（从新到旧的翻到比那还早为止，最多 10 页），问回来的标上 `old`**：拉的人只占住编号，不开工（`auto.md` W-29）。那一小段里都是你开始用以前就有的，不占住，下一次就当成新的：Vercel 往回看一小时、AWS 一刻钟，一启用就开一堆任务。以后 `c` 是见过的最大的 `field`，没有新东西就不动。`field` 认三种写法：RFC 3339、秒、毫秒。理由：本机的钟快五分钟，拿它当起点就漏五分钟的变化。
  - **往回多问一小段，只在刚有变化的那一会儿。** 位置里记着上次回应的 `Date`（`d`）。`d` 还没比 `c` 晚过 `overlap_s` 秒的，从 `c` 往回 `overlap_s` 秒问起；晚过了，就从 `c` 问起。上次给过的不再给：那一小段里给过的编号记在 `i`，最多 500 个，再多的重复靠 `Item.id` 去掉。理由：有的服务刚改的要过一两分钟才查得到；可一直往回问，一次导入几千条以后，每分钟都要把那几千条重拿一遍。
  - **从旧到新的（没写 `newest_first` 都是）不用对方的页号**：每一页都从上一页最后那个时刻重新问起，问到哪记在 `s`。一整页都是同一个时刻的，才在这个时刻里翻页号，翻过去了再照旧。
    - 理由有两条。页号多半就是“第几条”，翻的当口有人改了前面一条，后面的都往前挪一位，正好漏掉一条。很多服务一次查询只给一万条：Notion 到了悄悄停（`has_more` 是假），HubSpot 回 400；这样问，几十万条也取得全。
    - `cap` 写这个上限。同一个时刻里堆了超过 `cap` 条，往前走不动了，拿得到的那 `cap` 条照给，从下一个时刻接着往前走，另 `tell` 一次：`"hubspot" deals: more than 10000 records changed at 2026-12-22 09:00:00 UTC; the rest of them were not seen`；`connect sync` 打同一句、退出码 1。全量里碰到的，这一次不判谁没了。理由：停在那里，这条流以后的变化一条都收不到，你也没有办法让它过去。
    - 后面还有页、这一页却不是从旧到新的，`Failed`：`stream.deals: results are not oldest first; sort them by properties.hs_lastmodifieddate, or write newest_first = true`。只有一页的不看次序。
  - **`newest_first = true`**：接口只会从新到旧排的（GitHub 的 PR 列表、Slack 的消息）。照对方的页号翻，翻到比起点旧的那一条就停；见过的最大时刻先记在 `m`，翻完才写进 `c`。翻的时候前面插进新的，只会让后面的重复出现，不会漏。交出去以前倒过来：一批里总是旧的在前，先来的先办、先叫醒等它的。
  - **开始用以前就有的，真变了才算**：`version` 不是时刻的流（`prs`：提交加开关状态），有人评论一句，老的那件也会排到前面，编号没见过。写 `known = { query = { state = "open" } }`：记起点时另列一遍现在开着的（最多 10 页），一样标 `old`；写 `born = "{{item.created_at}}"`：没见过、又是起点（记在 `b`）以前建的，也标 `old`。照 `Since` 对账的那遍也这样标。
  - **`grain = "minute"`**：对方的时刻只写到分的（Notion，https://developers.notion.com/guides/resources/historical-changelog.md ）。还没过完的那一分（按回应的 `Date` 算）里的先不给，`c` 也不走到那里：一分钟里改两次，先给出去的那版占住了编号，后一版就永远拿不到。`d` 比 `c` 晚过 `overlap_s` 以后，从 `c` 的下一分问起，那一分里有几百行也不用每次重拿。代价是晚一分钟知道。
  - **`full = "since"`**：全量（C-45）就是从 1970-01-01 起照 `since` 取一遍，也只给从旧到新的用。没写 `full` 的流从不自己全量，对方删掉的认不出来，写进 `[cannot]`（C-227）。
  - **`which = "owner/repo"`**：这条流要先说看哪一个：哪个仓库、哪个频道、哪个数据库。等它的人写 `github/prs:acme/app`，位置也按这整个名字分开记（`prs:acme/app#auto`）。`{{which}}` 用在 `path` 里按 `/` 分段编码，有一段是 `.`、`..` 的不收。`connect::streams` 给出 `github/prs:<owner/repo>` 这个样子；一个名字行不行只问 `connect::takes`：该写没写、不该写却写了，都算没有这个来源。理由：一个 GitHub 连接盯五个仓库，不该抄五份文件。
  - 没有新东西的时候，拉一次正好一个请求。断电：`s d m i` 和 `c p` 在同一个 `value` 里，跟条目一次提交（C-40）；页号过期，丢掉 `p`，从 `s` 再问；从新到旧的，从最新那条再翻一遍。
- C-225 **翻页、起点、“没了”，各家写法不同，都写得下。**
  - 路径里碰到数组就逐个往下，摊成一层：`history.messagesAdded.message`。`items = ""` 是整个回应就是列表。写了 `done` 的流，回应里有 `done`、没有 `items` 那一项的，是这一页 0 条（Gmail 没有新信就整个不给 `history`）；两样都没有的才是 `Failed`。
  - `page`，工具和流都能写。`next` 是页号在回应的哪里；放到哪，三选一：`query`（查询参数）、`body`（正文里的路径）、`run`（命令行多一项，`run = "--starting-token="` 后面接页号）。
  - 对方给的是下一页的整个网址，写 `page = { url = "<字段>" }`；在 `Link` 头里的写 `page = { url = "$link" }`，取 `rel="next"` 那个。只拿它 `?` 后面那一段换掉这次的查询，主机和路径不动，所以它写着别的地方，凭证也去不了。
  - 流上写了 `page`，`{{cursor}}` 一直是起点，页号另放；只写 `next` 的照旧，页号顶掉 `{{cursor}}`。
  - `start` 也能带 `page`：一直翻到有 `field` 为止，最多 200 页。日历的 `nextSyncToken` 只在最后一页。
  - `gone` 除了写字段名，还能写 `{ field = "status", is = "cancelled" }`。
  - `full`、`recent` 里没写的 `page gone order`，照这条流自己的（`items object version actor` 也是；借工具翻页的用那个工具的）。理由：日历说一页可以比要的少，甚至是空的，后面照样还有（“Incomplete pages can be detected by a non-empty nextPageToken”，https://developers.google.com/workspace/calendar/api/v3/reference/events/list ）；只取第一页就当列完了，后面的全判成删了。
  - `skip = "pull_request"`：有这个字段的不给，位置照样往前走（GitHub 的 issue 接口连 PR 一起列）。`fields = "id threadId labelIds"`：这条流的一条里有哪几格，写了，登记规则、交 `on` 的时候就查得出条件点错了名字（`auto.md` W-4）；没写的不查。
  - 读文件时就查，写不对的只坏这一条流：`stream.x: write "next" or "page", not both`、`stream.x: page needs one of "query", "body", "run"`、`stream.x: cap needs oldest first; it cannot go with newest_first`、`stream.x: full = "since" needs oldest first; it cannot go with newest_first`。
  - 断电：翻页的位置就是 C-41 那一份，没有新状态。理由：九家里有五种翻页写法，只认一种，别的四家就得为它写代码。
- C-41 **游标按用的人分开**：流名存成 `files#auto`（规则）、`files#cli`（手动同步），谁也拿不走别人的变化；`pull` 的 `stream` 就写这个；`synced` 的 `stream` 也写这个全名，各记各的：合成一份，你手动同步过的新版，规则那边转全量时一比没变，就收不到了。内容是 `{"c": 起点, "p": 下一页}`：一批最多 500 条或 20 页，没完就存 `p`；最后一页时 `c` 换成 `done` 的值，去掉 `p`。另有一格 `t`：记起点那一刻，本机的时刻，各种流都有，以后不动。按时间取的流另记几样（C-224）。
- C-42 `advance`：`UPDATE … WHERE value IS <旧的> AND full IS <旧的>`，拉的时候还没有这一行的用 `INSERT`；0 行、撞了主键都回 `Moved`，调用者整个事务退回重拉。拉到头的那一次（`more` 是假）才更新 `at_ms`，没有新东西也更新，“最后同步”就是它：中间几页就改的话，断在半路，`auto.md` W-135 认不出你离开过。同一事务里更新 `synced`，`gone` 的删掉。
- C-43 `Now`（规则第一次）只记起点。`Since { ms, at }` 走 `recent`，给等待和 W-31 对账用：不动游标，它的批交给 `advance` 什么也不改，所以 C-40 的三步照样走；`ms` 是本机记的时刻，先换成对方的时刻：减掉 `skew_ms()`（C-36），快慢都减，不然本机慢五分钟，对账就翻出你开始用以前的。一批装不下的，走到哪放在 `Batch.at` 里，下一次原样带回来接着，只在内存里：断了就从头再来，靠编号去重。理由：不带位置，超过 500 条的那次对账，每次都又拿到头 500 条，永远完不了。没有变更接口的写 `since = { …, field, overlap_s = 120 }`：每次往回多取两分钟，靠去重，细的见 C-224。
- C-44 对方说游标作废（`stale` 列的状态码，默认 410）：先丢 `p` 从 `c` 再来，`c` 也作废就转全量。**带着 `p` 的那次没成，不管对方回什么**（Slack 是 200 加 `invalid_cursor`，Gmail、Notion 是 400，AWS 是 `InvalidNextToken`），只要不是限速、要登录、5xx、断网，也先丢 `p` 再来一次；还不成才算没拉到，`p` 也不留着：留着，以后每次都拿同一个过期的页号去问，这条流就再也不动了。没写 `full`、写了 `recent` 的（Gmail）：先取新起点，记在 `full` 列，再从上次同步的时间（照 C-36 换成对方的时刻）往回十分钟用 `recent` 补一遍，补到的照常给出来，补完才换上新起点；没丢东西，所以不说。`recent` 自己也回 `stale` 的（日历往回太久，回 410 `updatedMinTooLongAgo`，https://developers.google.com/workspace/calendar/api/guides/errors ）：补不了，跳过它接着往下走，`tell` 那一句 `may be missing`。`recent` 找不全的，在它里面写 `misses = "mail you had already archived"`，补完照它说一句：`"google" gmail_inbox: the place to continue from was too old; everything since then is here except mail you had already archived`。两样都没写的：从现在记起，`tell` 一次 `"crm" lost its place; changes between <t1> and <t2> may be missing`，时间写 `YYYY-MM-DD HH:MM`，本机时区。
- C-45 **全量**：① 先取新起点 `n`，和标记时间 `m` 写进 `full` 列；② 一页一批，`synced` 里没有或版本不同的才给出来，`advance` 给 `seen` 里的每一个都写 `seen_ms = m`，没变的也写，再记页号；③ 列完了，`seen_ms < m` 的每批 500 条给成 `gone`；④ 游标改成 `n`，`full_ms = m`，清掉 `full`。没做完时 `pull(Cursor)` 接着做全量；页号过期就换一个 `m` 重来。**没列完，绝不判谁删了。** 列表里带着 `gone` 的（日历会列出取消了的单次），当没列到。**全量做不下去，不挡新的**：同一页连着 3 次没拉到（限速、断网、要登录的不算），这次全量放下（清掉 `full`，`synced` 不动），增量照拉；放下的时刻记在位置里（`f`，毫秒），满一天再试。规则用着的流（`#auto`），`connect list` 从它读，在那个连接下面一条流多印一行，做成了就没有：`items: the full listing stopped at 2026-12-22 14:02 UTC; new changes still arrive; next try 2026-12-23 14:02 UTC`；手动同步的当场就说过，不列。位置作废了才转来的，放下时位置换成 `n`，说那句 `may be missing`：不然位置还是坏的，每分钟重来一遍，新的永远收不到；一天以后做成了，中间漏的照样比得出来。
- C-46 第一次全量（游标那行的 `full_ms` 是空的，`forget` 过的也算）只建底，不给条目，**也不动位置**：建完 `more` 照旧是真，接着从原来的 `c` 拉，拉到头才算同步过；还没有位置的才用 `n`。理由：满 7 天该建底了，电脑正好合了一个周末的盖；位置一下子挪到现在，周末来的信全被当成本来就有的，一封都不给。游标作废时还没建过底的，先用 `recent` 从上次同步的时间补一遍，再建底。
- C-47 什么时候全量：游标作废；`openagent connect sync <连接> [流] --full`；规则在用的，离上一次全量（从没做过的，从 `t` 算）满 7 天就做。拉不到，拉的人（`trigger::watch`、`connect sync`）在自己的事务里调 `failed`：只写 `err`、`err_ms`，还没有这一行就不写；下一次 `advance` 清空这两列。照 W-30 再试。
- C-111 `forget`：一个流没人用了（W-103）、从备份恢复以后（W-104），由 W 调。`stream` 写法和 `pull` 一样，只删 `#auto` 的游标那行，`synced` 留着给 C-110 查。正在拉的那一批交回来时行没了，得 `Moved`。下一个来用的当第一次：规则用 `Now`，等待先 `Now` 再 `Since(任务建立的时刻)`（W-29）。

**为什么**：位置和内容同一次提交，才能不丢不重；起点先取再列，中间的变化下一次再来。**套用还是自己写**：约 380 行，按时间取的约 200 行。

**怎么测**（`conn_pull.rs`、`crash_pull.rs`）：正常 `three_pages_then_new_start`；出错 `stale_page_restarts`、`two_pullers_one_wins` 等；断电 C-40、C-45 每个提交点前后，条目不丢不多；不许误伤 `half_listing_deletes_nothing`。C-224、C-225 在 `conn_since.rs`：`more_than_the_cap_all_arrive`、`cut_between_two_pages_loses_nothing`、`quiet_minute_is_one_request`。

## 7 真的数据源和能重放的模拟 {#connect-7}

**做完是什么样**：Google 网盘和 GitHub 用真账号跑通；同样的过程在 CI 里不联网能重放。一家服务能做到哪八样、做不到的为什么，连上以前就看得到。写着能做的，每一样都有测试。

**怎么做**

- C-48 邮箱、日历、网盘都走 HTTP 模板：批准、账本、夜里的活都照常；网盘还有变更列表（https://developers.google.com/workspace/drive/api/guides/manage-changes ）。官方 MCP 发信要人当场点，没查到变更列表；想用的敲 `connect add gmail`。
- C-49 你要自己建一个桌面客户端，用 Google 的“个人模式”：不用审核，没有 7 天过期（https://support.google.com/cloud/answer/15549945 ）；`help` 给的网址一步建好。老办法（项目还在 Testing）的登录 7 天就过期，只在用它时提醒：
  - 换令牌的回应里有 `refresh_token_expires_in`，登录完多打一行 `This sign-in expires in 7 days. A Personal mode client does not expire.`（天数照它给的算）。
  - 没有这一项，`accounts.google.com` 的登录却在 `signed_ms` 之后 8 天内被拒续期：C-26 那条通知后面接一句 `Google ends sign-ins after 7 days while the project is in "Testing"; a Personal mode client does not expire.`
- C-50 `connect test <名字> --record <文件>`：每对请求和回应一行 JSON；凭证、令牌、邮箱换成固定假值，再过一遍 `Vault` 的遮盖。
- C-51 模拟是 `tests/world/world.py` 的 `drive` 角色（D）：按样本答，能开关：令牌过期、续期被拒、429、发完就断、页号过期、游标 410、同一条给两次、乱序；自己记外面发生了几次。同一个文件里的 `telegram` 角色另有两个开关：`recv_down`（`getUpdates` 一直回 502，`sendMessage` 照常）、`send_429 = n`（`sendMessage` 头 n 次回 429，`retry_after` 是 5），都能半路打开、关掉。P15-C17 再给它加三样通用的：`push`（正文就是一条更新，原样排进去）、`answer = {method, status, body, times}`（这个方法接下来几次这样答）、`preview`（收到没关预览的消息，就去开里面第一个网址）。
- C-52 真账号手动跑，改模板时和每季度一次：登录、同步、改一个文件只来一条、网页上撤权变 `login`、重登接着来。做完记一份 `packs/connectors/evidence/<模板>-<日期>.md`，五行：`login` `sync` `one change, one item` `revoked on the web` `login again continues`，每行后面写 `ok` 或哪里不对；没有流的模板，中间两行写 `none`。**模板写着 `verified = "real"` 却没有这份记录、或有一行没过，检查就红，只许写 `simulated`。** 只比文件，不联网。
  - 五行后面还能接着写 `change` `events` `confirm` `limits` 四行里真跑过的那几行，写法一样。一份登录里有几家的，记录头一行写 `part: drive`；有一家的记录全过，模板就能写 `real`。
  - 日期落到八行里的哪一行（C-227）：`login` 到 `login`，`sync` 到 `read`，`one change, one item` 到 `sync`，`revoked on the web` 和 `login again continues` 都是 `ok` 的到 `revoke`，后加的四行各到自己那行。写 `ok` 的才算，取最近一份。
- C-227 **一家能做到哪几样，固定八行，从文件里现有的键算。**

| 键 | 问的是 | 从哪算 |
|---|---|---|
| `login` | 怎么登录 | `[auth]`：`opens your browser once, then renews itself`、`a key you paste once`、`a user name and a password you enter once`、`uses the sign-in of gh`、`needs no sign-in` |
| `read` | 查、搜、翻页 | 类别是 `read` 的工具名；有 `page` 的末尾加 `; page by page`；有 `[mcp]` 的加 `; more from the service itself` |
| `change` | 建、改、删 | 别的类别的工具名；有 `undo` 的带 `(undo)`。登录还没给它要的 `scope` 的，末尾列出来：`; needs another sign-in: <名字>`，一个都没给的写 `; all need another sign-in` |
| `sync` | 只取变了的 | `[stream.*]` 的名字，要说看哪一个的写成 `prs:<owner/repo>` |
| `events` | 有事通知 | 有流的 `asked every minute`；有 `[events] hook` 的 `it calls /hook/<门>` |
| `confirm` | 写完查得到吗 | 逐个看会写的动作：`by id: …`、`by search: …`（`lookup`），`sent again safely: …`（有 `idem` 没 `lookup`；`final` 级的后面接 `; after a restart it asks you`），剩下的 `final` 级写 `asks you: …`，别的写 `says it is not sure: …` |
| `revoke` | 撤权 | 有 `revoke` 的 `tells the service, then forgets the sign-in here`；没有的 `forgets the key here; the key itself keeps working until you end it at <manage>`；借命令行登录的 `stops using it here; sign out with <程序>` |
| `limits` | 限速、断线 | 都一样：`waits as long as the service says; a cut read is sent again, a cut write is checked first` |

  - 名字都按字母排。每行三种答案。算得出、`[cannot]` 没写它，是 `yes`；算得出又写了，是 `partly`；算不出，是 `no`。`confirm` 里有 `asks you` 的也是 `partly`；`revoke` 没有撤销地址的也是：这边忘了，对方那把钥匙还活着，得你去那个网页上停掉。一个会写的都没有，`confirm` 写 `nothing to confirm`。只有 `[mcp]`、文件里没写过工具的，`read`、`change` 写 `decided by the service; openagent connect test crm lists its tools`，算 `partly`。
  - **`[cannot]` 一样一句话**，给人看的英文，键就是上面八个，别的键照 C-4 报。官方模板里 `no` 的行不写理由，检查就红（C-228）；你自己的文件不写也照用，那一行印 `not in this file`。你给模板补上了它做不到的那样，写 `[cannot] sync = ""` 去掉那句。
  - **`[parts.<一家>]`**：Google 一份登录里有三家，各印各的八行。工具、流的名字以 `<一家>_` 开头就归它；哪家都不归的，读文件时报 `tool "search" belongs to no part; start its name with drive_, gmail_ or calendar_`。`base` 是这一家自己的主机，没写用 `[http]` 的；C-5、C-21、C-123 里说到 `base` 的地方，它一样算。`[cannot.<一家>]` 只管这一家。
  - `openagent connect show <名字>`：一家印一段，标题是名字和登录的账号，下面八行，最后一行写哪几行真账号验过、哪天。给网页和模型用的是 `conn list {name}`，回 C-7 那几栏加这八行。

```
Gmail  (connection google, me@example.com)
  login    yes     opens your browser once, then renews itself
  read     yes     gmail_attachment, gmail_read, gmail_search; page by page
  change   partly  gmail_draft, gmail_label (undo), gmail_send, gmail_trash (undo), gmail_untrash (undo); all need another sign-in
                   A sent mail cannot be taken back. Mail goes to the bin, never away for good.
  sync     partly  gmail_inbox
                   New mail only; labels you change are not followed.
  events   yes     asked every minute
  confirm  yes     by search: gmail_send; sent again safely: gmail_label, gmail_trash, gmail_untrash; says it is not sure: gmail_draft
  revoke   partly  tells the service, then forgets the sign-in here
                   Signing out ends Drive, Gmail and Calendar together, on your other computers too if they use
                   the same Google client. The old key can keep working for a short while.
  limits   yes     waits as long as the service says; a cut read is sent again, a cut write is checked first
checked against a fake service only
```

  - 最后一行还可能是 `checked with a real account: login, read, sync, revoke 2026-12-30; the rest against a fake service only`，全验过的没有后半句。别人的包自己带的记录，日期后面写 `(says pack p)`：那是作者说的，我们没看着。
  - **没接的也能看**：名字是某份模板 `[parts]` 里的一家（`gmail`、`calendar`、`drive`），就印那一段，末尾一行 `Part of the google connection: openagent connect add google`；名字是模板的，照模板算，头一行是 `hubspot is not connected yet: openagent connect add hubspot`；是 `known.toml` 里的，印 `linear brings its own tools; connect it, then run: openagent connect test linear`；都不认得，是 C-121 那句。不带名字，印官方模板的整张表，就是 `SUPPORT.md`（C-228）的内容。
  - 不联网，不用 Gateway；登录状态、给过的权限读令牌文件里那份。只读，所以你问“你能不能改我的 HubSpot”，模型自己跑这一条来答，不问你。不存东西，断电没有要收拾的。

```rust
// agent-std/src/mcp/support.rs，不联网
pub struct Row { pub key: &'static str, pub state: State /* Yes | Partly | No */, pub line: String, pub why: Vec<String>, pub real: Option<String> /* 日期 */ }
pub struct Part { pub name: Option<String>, pub title: String, pub rows: [Row; 8] }
pub fn rows(c: &Conn, scopes: Option<&[String]>, records: &[Record]) -> Vec<Part>;
pub fn records(dir: &Path, template: &str) -> Vec<Record>;  // C-52 的记录；读不懂的那份不算
pub fn table(pack: &Path) -> String;  // SUPPORT.md 的全文；只读包，不读你的文件，哪台电脑上都一样
```

  - 理由：只写“支持 Gmail”，你不知道发出去能不能撤、断了会不会发两封。另记一份清单，文件一改它就过期。
- C-228 **写着能做的，每一格都有一条测试；表是算出来的，不手写。**
  - 每份模板一份样本 `packs/connectors/tests/cells/<模板>.toml`，写这一家真会怎么答（`tools.md` T-150）。`run_connector_suite(包的目录, 模板)`（`agent-runner/src/testkit/connector_suite.rs`）拿真的连接池、`pull`、账本对着它重放。样本只给料，做什么、看什么是固定的：

| 行 | 固定做什么、看什么 |
|---|---|
| `login` | 要开浏览器的，对着假登录服务贴一次网址，下一个请求带着换来的令牌；贴钥匙的，请求头对得上。没登录时一个请求都不发 |
| `read` | 每个读的工具调一次；有 `page` 的翻到底，条目不重不漏；0 条待办 |
| `change` | 每个会写的动作调一次：对方正好收到一次写，方法、路径、正文和样本一样 |
| `sync` | 每条流先记起点（外面原来就有几件，一件都不给），外面变一处，拉到正好一条，再拉 0 条；我们自己改一处，认得出是自己改的（C-235）；样本里有“位置过期”的再走一遍，不漏 |
| `events` | 写 `asked every minute` 的，`connect::streams` 里真有它 |
| `confirm` | 每个写了 `lookup` 的动作：做成了不回话，照样本查到、取回执；样本里另有一件长得像、不是这次做的，不许认错；再来一遍让它查不到。写只发生一次 |
| `revoke` | 登出：有撤销地址的收到请求，没有的那句话里有 `manage`；以后再调，一个请求都没有 |
| `limits` | 放这一家真的限速回应，等到它说的时刻再发；读到一半断线重发一次，写到一半断线不重发（有 `idem` 的除外） |

  - 差一条就红，点名是哪一格：`google (Gmail): "confirm" says yes for gmail_send, but tests/cells/google.toml has no cell for it`。样本点到模板里没有的工具也红。
  - `packs/connectors/SUPPORT.md` 是 `openagent connect show` 印出来的，一家一行、八格，做不到的写在表下面。测试重算一遍逐字比，不一样就红：`packs/connectors/SUPPORT.md is out of date; run: openagent connect show > packs/connectors/SUPPORT.md`。
  - **以后多一家**：别人的包、二期接 CI、三期接通讯录，都是一份连接文件加一份样本，调同一个函数，这里一个字不改。
  - 理由：八样乘十几家有一百多格，靠人记得补测试，第三家就会漏；手写的表，模板改了没人改它。

**为什么**：只有模拟，发现不了对方改了。**套用还是自己写**：录制约 90 行，八行约 180 行，套件约 260 行。**怎么测**（`conn_drive.rs`）：正常 `drive_end_to_end`；出错 `revoked_then_login_continues`、`record_has_no_secret`、`real_needs_a_dated_record`、`suite_catches_a_template_that_lies`（`conn_systems.rs`）；断电 `cut_mid_paging`；不许误伤 `read_only_scope_can_download`、`your_own_file_needs_no_reasons`。八行在 `conn_file.rs`、`cmd_connect.rs`，每一格在 `packs_connectors_matrix.rs`：`every_cell_of_the_matrix_has_a_test`、`support_table_matches_the_templates`。

## 8 常见外部系统和 GitHub 分层样例 {#connect-8}

**做完是什么样**：十样系统同一种接法。模板内容归 T（T-79），这里定走哪条路。

| 系统 | 走哪条 | 你要填什么 | 写完不明时怎么查 |
|---|---|---|---|
| GitHub | 官方远程 MCP `https://api.githubcopilot.com/mcp/`；列表和增量走 HTTP | 登录过 `gh` 就不用填；没有就填令牌 | 搜：正文末尾带一行 `<!-- oa-… -->` |
| Google 网盘、日历、Gmail | HTTP，一份登录 | 自己的客户端编号 | 日历按编号，网盘和 Gmail 只能搜 |
| 通用邮箱 | 命令行：包里的 `mail.py`（IMAP、SMTP） | 服务器、账号、应用密码 | 按编号：`Message-ID` 用 `biz_key` |
| Notion | 官方远程 MCP `https://mcp.notion.com/mcp`；要盯一个数据库变没变，另接 `notion-rows`（HTTP） | 点同意；`notion-rows` 贴一次令牌 | 查不了，照实说 |
| Slack | HTTP，机器人令牌 | 自己建内部应用 | 按消息的 `metadata` |
| AWS | `aws` 命令 | 不用填，用它已有的登录 | 建、改、删都带我们的编号，36 小时里再发一遍不会多做 |
| Vercel、HubSpot（CRM） | HTTP，令牌 | 令牌 | Vercel 搜；HubSpot 按邮箱存联系人，再发一遍也一样 |
| 公司内部接口 | 照第 4 节例②改 | 地址、钥匙、几个工具 | 看接口 |
| 别的工作流系统 | n8n 走它自带的 MCP（网址以 `/mcp-server/http` 结尾）；Temporal 走 `temporal` 命令（下面的样例）；其余 HTTP 加一步等回调（`auto.md` W-60） | 地址、钥匙 | Temporal 按编号；别的看接口 |

- C-53 Slack 的官方 MCP 也要自己建应用，不收动态登记（https://docs.slack.dev/ai/slack-mcp-server ）；Vercel 说只收 CIMD 或审核过的（https://vercel.com/docs/agent-resources/vercel-mcp ），登录资料里却有登记地址，实登一次再定。
- C-134 **邮箱、日历、联系人、聊天的模板写 `level = "private"`**（P-54）：`google` `mail` `slack` `hubspot`；别的不写。`known.toml` 里同类的也写：`gmail calendar people chat slack intercom hubspot`，`connect add` 抄进你的文件。嫌严就改掉。
- C-54 GitHub 借 `gh` 的登录：远程 MCP 和 HTTP 共用的 `[auth]` 写 `kind = "key"`、`key = { cmd = ["gh", "auth", "token"] }`。**分层样例**“PR 来了自动审查”（P15-C27），每层只做自己的事：

  - 连接器 `connections/github.toml`：登录、限速、`prs` 流、发评论怎么查。工具（里面的 `pr-diff`、`pr-comment`）：一次一个动作。
  - 技能 `skills/review-pr/SKILL.md`：怎么看、怎么写意见。agent `agents/pr-reviewer.md`：只读工具加技能，选模型，没有发评论的权限。
  - 工作流 `flows/review-pr.toml`：`feed = "github/prs:o/r"`（换成你的仓库，C-224）→ 取 diff → 审 → 验收 → 再取一次 diff → 发。验收器 `checks/lines_in_diff.toml` 加它的脚本：每条意见的文件和行号真的在 diff 里；一条意见都没有也算过，不发评论。

  PR 又推了提交：`version` 变了，是新的一件，照 `auto.md` W-35 排在后面，在跑的那份不停。可它审的已经是旧代码，所以发以前再取一次 diff，和审的那份不一样就跳过不发；接着开工的那份看新的。理由：发出去的话点着已经改掉的行，没有用；停掉在跑的那份，要给触发另加一种规矩，还会停在发评论的半路，发没发出去又说不清，省下的只是一次审查的钱。评论有回执，重跑不会发两遍。

- C-130 Temporal 的样例（`packs/connectors/examples/temporal.toml`）。同一个编号它只肯起一次：

```toml
[cli]
command = "temporal"
[auth]
kind = "cli"
check = ["operator", "cluster", "health"]
[tool.start]
class = "change"
run = ["workflow", "start", "--type={{args.type}}", "--task-queue={{args.queue}}", "--input={{args.input}}", "--workflow-id={{biz_key}}", "--id-reuse-policy=RejectDuplicate", "--output=json"]
args = { type = "string", queue = "string", input = "string" }
target = "{{args.type}}"
idem = true
lookup = { how = "exact", tool = "describe", args = { id = "{{biz_key}}" }, found = "workflowExecutionInfo" }
receipt = { id = "workflowId" }
makes = true
[tool.describe]
class = "read"
run = ["workflow", "describe", "--workflow-id={{args.id}}", "--output=json"]
args = { id = "string" }
```

**套用还是自己写**：样例约 140 行文字。**怎么测**（`conn_systems.rs`、`conn_review_pr.rs`）：正常 `review_pr_end_to_end`；出错和断电 `made_up_line_goes_back`、`pr_twice_one_comment`；不许误伤 `gh_login_needs_no_input`。

## 9 外部 agent：Claude Code、Codex 当一个步骤 {#connect-9}

**做完是什么样**：步骤写 `executor = "claude"` 就由它做，进度、花费、结果回到同一个任务。它用得上你接好的工具，你说过不许做的它也做不了。它半路死了，做完了什么、改了哪些文件、哪样说不清，都列给你看；原来那场能接就接，接不上的，新开一场或换一家，都从那里接着做。

**怎么做**：`~/.open-agent/executors/<名字>.toml`，或能力包里的 `executors/`（开包时点头）。`claude`、`codex` 内置，同名文件盖掉。

```toml
speak = "claude"  # claude | codex | acp：说哪种话
command = ["claude"]
min_version = "2.1.259"
dir = "copy"  # 默认：给它一份副本，在隔离里干；"project" = 直接在项目里跑，只认你的文件和 free 预设
[login]
rw = ["~/.claude", "~/.claude.json"]  # 隔离里可读写，设置那几份除外（C-128）。secret_env = { 变量名 = { secret = "…" } }：有就优先
```

- C-55 能做什么（`ExecCaps`），`doctor` 和 `task show` 都打印。`claude`：能续跑、能纠偏，报美元。`codex`：能续跑，纠偏等下一轮，报 token。`acp`：续跑和用量看它握手怎么说，纠偏等下一轮。三种都能取消（文件里写了 `cancel = false` 的除外，C-174），都用得上我们的工具（`our_tools`，C-148）。`approvals` 的意思是**每跑一条命令以前都先来问我们，问过才跑**：只有 `claude` 是真（C-150；放手档、你没说过不许做什么、也没有 C-56 说的那两样规矩时不问，那时也用不着）；`codex` 没有这个口子；`acp` 来不来问由它自己，指望不上，所以也是假，它来问了照第 10 节办。`switch`（跑到一半换模型）三种都是否；远程机器的样样都能，换模型就是转成那边的同一条命令。它每开始用一个工具，就给一个 `Progress{doing}`：`<工具>: <命令或路径，前 80 字>`。每个执行器都过 `run_executor_suite(名字, 造一个的函数)`（`testkit/exec_suite.rs`，P15-D26）。
- C-56 开工前过纯函数 `fit(caps, dir, job, rules: &Rules) -> Result<(), Blocked>`，`Rules { guards: Vec<String> /* 管 bash、没写 on_error = "allow" 的钩子，文件名 */, denies: Vec<(String /* 文件:行 */, Class)> /* 权限档写死的 */, strict: bool /* unknown_price = "refuse" */ }` 由调它的两处从 `App` 填，它自己不读配置；什么活能给外部 agent 只有这一份规则（A-32 引用它）。叫子 agent（`agent/call.rs`）时也过它。先看材料给不给得了它（C-163），不管受不受限、写不写文件。**受限的写任务**按下面的次序查，回第一条不满足的：
  - 工具被收窄，要 `our_tools`、`approvals` 都真，它才只拿得到收窄后的那几样（现在只有 `claude`）：`blocked: run codex under a narrowed tool list | rule: this executor ignores tool limits | to allow: use the built-in executor, or start it from a chat`
  - 会话带着 `never:`（你说过不许做哪一类，`runner.md` R-128），要 `approvals`，或者这一步断着网：`blocked: run codex on a task where you ruled out "send" | rule: codex does not ask before it acts | to allow: use the built-in executor or claude, or cut its network: net = "off" under [workspace."<根目录>"] in config.toml`（根目录写实际的）。只读的活也查这一条：不写文件一样发得出去
  - 有别的规矩要先看过命令：权限档里对命令会归到的类别写死了 `deny`，或者有一条管 `bash` 的 `before_tool` 钩子（写了 `on_error = "allow"` 的当只是记账，不算），一样要 `approvals`，或者断着网：`blocked: run codex where guard.py checks every command | rule: codex does not ask before it acts | to allow: use the built-in executor or claude, or set on_error = "allow" on that hook`；是权限档的，前一段写 `where <文件>:<行> denies "publish"`，办法最后换成 `or remove that line`。只读的活也查。理由：它自己跑命令、不来问，规矩写了没人守，也没人告诉你。自带的三档没有写死的 `deny`，也没有钩子，平常派活给 codex 一次都不多拦
  - 写了 `writes`、`careful` 预设，要 `dir = "copy"`（合并时查 `writes`，网络由隔离管）；步骤写了 `who.root` 的算满足，不看 `dir`（C-57）：`blocked: run claude directly in the project | rule: writes and preset careful need a copy | to allow: set dir = "copy" in ~/.open-agent/executors/claude.toml, or use the built-in executor`
  - 只要受限，就要能取消：`blocked: run mine on a limited step | rule: mine cannot be stopped halfway | to allow: remove the limits from the step, or use the built-in executor`
  - 单独写了 `usd`，要报用量：`blocked: run gemini on a step limited to $2 | rule: gemini does not report usage | to allow: remove usd from the step, or use the built-in executor`
  - 你打开了严格模式（`[budget] unknown_price = "refuse"`），要半路停得住花费，现在只有 `claude` 和自带的停得住；不受限的、只读的也查：`blocked: run codex under a strict budget | rule: [budget] unknown_price = "refuse" and codex reports its cost only when a turn ends | to allow: use claude or the built-in executor, or set unknown_price = "estimate"`。理由：开严格模式图的就是没有说不清的账（`ledger.md` L-158）；默认的 `estimate` 不拦

  `acp` 的用量要握完手才知道：先按“报”过一次；握完手、交材料以前照它说的再过一次，不合格就关掉它，回同一句话。

  **过了 C-163 的，不受限的一律照跑；只读的活除了 `never:` 那一条也照跑**，工具收窄过的一样：不靠它听话，靠环境把整个根挂成只读（C-57）。不许自动换执行器、换地方。
- C-57 `copy` = 工作区副本加 E 的 `sandbox` 环境；只读的步骤不管写了哪种都不建副本，用 `sandbox` 环境开 `EnvWant.read_only`（E-168）。步骤写了 `who.root` 的，不看执行器文件里的 `dir`：就在那个目录里、用 `sandbox` 环境干，不建副本，不合回来，`writes` 由 `runner.md` R-173 查；理由：活要干在马上就要提交的那个目录里。`project` 用 `local` 环境，先 `save::take`，能 `undo`；不是你的文件、不是 `free` 预设的：`blocked: run mine directly in the project | rule: dir = "project" needs your own file and preset free | to allow: set dir = "copy", or write ~/.open-agent/executors/mine.toml and use preset free`。没有隔离可用时照约定 10.3。
- C-58 登录的次序：`secret_env` → 环境里的 `ANTHROPIC_API_KEY`、`CODEX_API_KEY` → 环境里的 `CLAUDE_CODE_OAUTH_TOKEN`（只按名字传过去，我们不存不写）→ `rw` 目录（`~/.claude`、`~/.codex`）里有登录文件 → 没有文件，就问程序自己：`claude auth status`、`codex login status`，退出码 0 就算登录了，照有文件那样办。最后这一步不能省：macOS 上 claude 的登录存在系统钥匙串里，`~/.claude` 下平时没有登录文件（[出处](https://code.claude.com/docs/en/authentication)）；codex 设成 `keyring` 时也一样（[出处](https://developers.openai.com/codex/auth)）。都没有：`claude is not signed in; run: claude, then /login`；`codex is not signed in; run: codex login`。不劝你把订阅的令牌存进来：条款不许开发者收、存它（https://code.claude.com/docs/en/legal-and-compliance ）。
- C-236 **不记的对话，它那边也不留。** 任务标签里有 `memory:off`、`temp` 的（那样的对话派出来的，`memory.md` N-115）：claude 加 `--no-session-persistence`，环境里加 `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`（https://code.claude.com/docs/en/cli-reference 、https://code.claude.com/docs/en/memory ）；codex 加 `--ephemeral`（https://learn.chatgpt.com/docs/non-interactive-mode ）。代价是断了接不回原来那场：`caps.resume` 当假，照 C-213 第 2 条新开一场、带上接手单。说 ACP 的没有这样的开关：交给它以前不拦，`task show` 和临时对话关掉时那一行（`base.md` B-309）后面多一句 `gemini may keep its own record of what it was given.`。理由：它们平常把整场对话存进自己的文件夹，claude 还有自己的记忆；我们这边删干净了，你的原话还在那里。
- C-128 **它改不了你自己那份设置**。`rw` 里这几样只能读：`~/.claude` 的 `settings*.json CLAUDE.md skills/ agents/ commands/ plugins/`，`~/.codex` 的 `config.toml AGENTS.md`，经 `EnvSpec.ro` 交给隔离（E-6）；还没有的先建空的（`.json` 写 `{}`），做完还是空的就删，不然它自己建一个就绕过去了。登录、会话记录照写。要让它改，把那个文件写进 `rw`。没有隔离的机器上“只能读”管不住：claude 动它们要过 C-150 那一问；codex 不问我们，开工前抄一份，做完比一眼，变了就在结果后面说 `codex changed ~/.codex/config.toml while it worked: this computer has no sandbox to stop it. The old one is kept at <路径>`，没变的不留。
  - `copy` 而且凭钥匙、令牌登录的（前三种），不给 `~/.claude`：`CLAUDE_CONFIG_DIR` 指到 `~/.open-agent/ext/claude`，每次开工从你那份拷 `settings.json CLAUDE.md skills/ agents/ commands/`。换了登录办法，原来那场当续不了。
  - `~/.claude.json` 得能写（账号在里面），可它也记着 MCP 服务：收工时 `mcpServers` 变了，`tell` 一次 `mcpServers in ~/.claude.json changed while claude was working; check it before you run claude yourself.`。
  - 理由：它加一个钩子，下回你自己开 claude 时就在隔离外跑。
- C-129 **自己是 root**：claude 不肯在 root 下带 C-61 那个开关起（https://code.claude.com/docs/en/sandbox-environments ）。`copy` 的造环境时写 `EnvWant.not_root`，Linux 的 `sandbox` 里看到的是 1000 号用户，文件归属不变。换不了的（`project`、没有隔离、macOS 和容器），`fit` 回 `blocked: run claude as root | rule: claude refuses this as root | to allow: run openagent as a normal user, or use dir = "copy"`；在哪跑、是不是 root 由 `dir` 参数带进来。没带那个开关的（C-150）不归这条管，root 也照跑。
- C-59 `work/<会话>/ext.json`（临时文件加改名）：`{speak, id, pgid, pstart, dir, root, sent, spent, base, seen, cuts, stalls}`（`seen` 见 C-151，`cuts` 见 C-213，`stalls` 见 C-233）。起进程前先写，起了就 `env::reap::add(pgid)`，停了 `remove`；把材料交给它**之前**先写进程组、它的开始时间和 `sent = true`，从此算它动过手。上一次留下的进程由看门进程收（E-102）；`start(job)` 见 `ext.json` 已经在，就等到那个进程组没了，15 秒还在就 `env::reap::stop`（开始时间对不上的是别人的进程，不碰），再照它办：

| 文件里 | 做什么 |
|---|---|
| 没有，或 `sent` 还是假 | 上一次尝试留下东西的照 C-213；没有的新开。`claude` 的编号由 `job.session` 算出，别的等它报来马上存 |
| 有编号、能续 | 接着原来的，发 `Continue. Check what is already done first.`；有说不清的，后面接上那几条（C-211 的 `short`） |
| 续不了，或还没拿到编号 | 副本留着，不退回；`spent` 加进 `base`，和清掉旧编号同一次写；新开，最前面放接手单（C-211），头一句是 `An earlier try was cut off after it may have changed things. Check the current state before you repeat anything.` |

- C-60 执行器自己不重试（R-53）。**做完要两样都有：收到它的结束事件，进程也退了。** 结束事件：claude 是 `result`，codex 是 `turn.completed` 或 `turn.failed`，acp 是 `session/prompt` 的回应；它说的是不是做完，照 C-231 认。收到以后关标准输入，等它自己退：claude 起过后台命令、后台帮手的，会等它们完了再答一轮（https://code.claude.com/docs/en/headless ），所以**最后一条**才算数。最后一条以后还不退的，等多久看它留着什么：起过后台命令的（输出流里见过带 `run_in_background` 的，C-152 本来就记），等到那条命令自己的时限再加 1 分钟，没写 `timeout` 的是 31 分钟（https://code.claude.com/docs/en/tools-reference ）；没起过的 11 分钟。到点还不退（多半是留着一个服务没关），照 C-63 停掉，结果照收。理由：叫它跑一遍要 15 分钟的测试，它放到后台、先答一句 `tests are running`；第 11 分钟就停，测试跟着被杀，这一句成了这一步的结果。进程没了却没收到，退出码是 0 也不算做完 → `Failed{crash}`，附最后 20 行错误输出；报以前先 `env::reap::stop(进程组, 0)`，它起的命令不许在后面接着改文件。理由：codex 被打断时直接关掉输出，`turn.completed`、`turn.failed` 都不发（https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs ），只看退出码会把做了一半的当成做完。限额、登录、版本旧归成 `quota auth missing_cap`；版本旧写 `claude 2.1.100 is too old, 2.1.259 or newer is needed; update it, or change min_version in ~/.open-agent/executors/claude.toml`。任务里写明 `commands claude ran itself are not in the action list`（名字照实际的写；经我们的工具做的在里面）。
- C-231 **它说完了，也要看是不是真做完。** 只在一处判：`exec::external::ended(speak: &str, lines: &[Json]) -> Ended`，纯函数，`Ended { Done, Away, Failed(FailKind, String), Spent }`。做完只有两种：claude 最后一条 `result` 的 `subtype` 是 `success` 而且 `is_error` 是假；codex 是 `turn.completed`。别的照这张表归。claude 先看最后一条 `assistant` 带没带 `error`：一轮因为请求失败收场，类别写在这里（https://code.claude.com/docs/en/agent-sdk/typescript ）；没带，再看它后面的 `api_retry`，那个只在能重试的错、重试以前发，钥匙坏了一条都没有。codex 从最后一条 `item.completed` 往后看，比以前先把 `’` 换成 `'`。早先断过又好了的不算：

| claude 说的（`assistant` 的 `error`，没有就看 `api_retry` 的） | codex 说的（`turn.failed` 那句的开头） | 归成 |
|---|---|---|
| `error` 是 `server_error overloaded`；`api_retry` 没有状态码、是 5xx | `stream disconnected`（那句里有 `content_filter` 的不算，归 `crash`：网是通的，重发多少遍都一样）、`Connection failed`、`request timed out`、`unexpected status 5`、`exceeded retry limit, last status: 5`、`We’re currently experiencing high demand`、`Selected model is at capacity` | `Away`：连不上它那家，照 C-232 等 |
| `error` 是 `rate_limit` | `You've hit your usage limit`、`exceeded retry limit, last status: 429`、`rate limit exceeded` | `quota` |
| `error` 是 `authentication_failed oauth_org_not_allowed account_on_hold cloud_credential_error`；是 `billing_error` | `unexpected status 401`；`Quota exceeded`、`Your API`（后面是 `… has reached its spend limit`）、`To use Codex with your ChatGPT plan` | `auth`；`billing` |
| `error` 是 `model_not_found` | 没有 | `missing_cap` |
| `subtype` 是 `error_max_budget_usd` | 没有 | `Spent`：花到顶 |
| `subtype` 是 `error_max_structured_output_retries` | 交的不合 `out` | `bad_output` |
| 别的 | 别的 | `crash`，说明里带它那句 |

  理由：claude 断网、限速、钥匙坏了收场时，照样给 `subtype: "success"`，只是 `is_error` 是真，`result` 里放的是那句报错（https://code.claude.com/docs/en/agent-sdk/agent-loop ）；不看它，`API Error: …` 就当成这一步的成果交上来了。字段和类别照它的文档（https://code.claude.com/docs/en/headless ），codex 的几句照它的源码（https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/protocol/src/error.rs ）；别的 agent 说不清，一律 `crash`，有接手单兜着。
- C-232 **连不上它那家，等，不算失败。** `ended` 答 `Away` 的：不上报、不花次数、让出名额，会话和副本留着，也不算进 `cuts`；30 秒起、翻倍、最多 10 分钟，到点照 C-59 再 `start` 一次，接原来那场。原因写 `provider`，别的云端模型也都不通的写 `offline`（R-95 问过的）；`task show` 写 `waiting for claude to reach its service, next try 14:05`。满 24 小时才报 `Failed{transient}`。不先探地址：它走哪条路（网关、代理、别家云）我们不知道，再起一次就是最准的探法，连不上不花钱。断电：`ext.json` 里有编号，重开照 C-59 接着起。理由：自带的执行器断网一小时一次不扣（R-96）；原来外部 agent 记成崩了，隔 10 秒、40 秒各再来一次，网还没通，三次就用完了，半夜的活变成早上等你。
- C-233 **没动静，先救一次。** 计时照 R-81：它吐出来的每一行都算；它自己的命令写了时限的（claude 的 `timeout`，毫秒），照 R-82 只等到时限加 60 秒，还没动静当场算一次。第一次满 30 分钟：照 C-63 停掉，不上报，`stalls` 加一，同一次尝试里再 `start`，接原来那场，头一句换成 R-83 `#stall-1` 那几句，后面照样接说不清的（C-211 的 `short`）；接不上的新开一场，那几句放在接手单最前面。第二次：停掉，报 `Failed{stuck}`，`cuts` 写成 2，下一次尝试就是新的一场，带着接手单。断电：`stalls` 在起进程以前写好，重开还认得是第几次。理由：原来停了它算崩，白扣一次尝试，接着跑的还是挂住的那条命令。
- C-234 **外面的 agent 也从同一笔里先占，占到多少告诉它多少。** 开工那个事务里的 `budget::hold`（`runner.md` R-49）不分谁来做，占不到不起进程。它自己一步一步想的时候我们插不进去看一眼，所以一次占得大些（`Payer.take`，`ledger.md` L-8）：平常是 `Half`，剩下的一半；这一步自己写了 `usd`、工具单里又没有 `agent` 的是 `Own`，自己那份全给它。
  - `claude`：C-61 传的“上限”就是 `hold` 给的 `limits`，所以任务的上限、今天的上限也管得着它，不用步骤自己写。花到了它停下，`ended` 答 `Spent`，报 `Blocked{need: "budget"}`；工人上报以前先照 R-59 再占一次：占到了，带着新的一片接原来那场，不算一次尝试；占不到，停在原处，一条待办问你加不加。它最多多花一次回答，它自己起着帮手的，再加帮手停下以前花的；续跑以前的累计不算在新的上限里（两样都照 https://code.claude.com/docs/en/cli-reference ）。
  - `codex`、`acp` 一轮完了才报用量，半路拦不住：占着的那一片只管别人不来抢同一笔，超了照实记，下一步按真剩的算。`task show` 写 `codex reports its cost only when a turn ends, so this step can go over its share`。
  - 不管哪一家，没报用量就断了、停了的，照 `ledger.md` L-21 补一行估的（`known = 0`）：见它做完的动作数加一，每个按 `n` 算，最多记到占着的那一片。以后接回原来那场、报来整场累计的，`settle_total` 只补比已经记的多出来的那些；另开一场的，这一行就是它花过的。
  - 断电：占的那一行和开工同一次提交；重开先退再占（L-10），`ext.json` 里的累计还在，不会多给一份。
  - 理由：原来只有步骤自己写了 `usd` 才告诉它；没写的，它一口气花光整件活的钱，收工报账才知道。
- C-174 **停不下来的，自己说一声。** 执行器文件能写 `cancel = false`（没写是真）：它把活交给了别处，停掉本机这个进程，那边照样在做。`ExecCaps.cancel` 就取它，`doctor`、`task show` 照印；受限的活由 C-56 拦（`mine cannot be stopped halfway`），不受限的、只读的照跑。对它敲取消，照 C-63 停掉本机进程，任务写 `canceled, not confirmed`，不说真停了。理由：原来只有用 Rust 写的执行器说得出这件事，一份 TOML 接进来的一律当成停得住，按了停你就以为那边也停了。
- C-175 **三次都崩了，说清能不能再来一次。** 同一步最后几次都是 `crash`、尝试用完了，最后那条 `fails` 的话由 `exec::external::gave_up(name, tries, read_only, run, path)` 写，`task show`、待办、通知用的都是它（`runner.md` R-190 的 `stuck`、`ended`）：
  - 只读的步骤：`ref stopped 3 times before it handed in a result. This step only reads, so it is safe to run again: openagent task retry r12… --path look`
  - 会写的：`ref stopped 3 times before it handed in a result. It may have changed files or done things outside. Check first: openagent undo --list --task r12…; then: openagent task retry r12… --path write`
  后面空一行接最后 20 行错误输出。不自动换执行器、不放宽只读（C-56）。断电：话在 `reported` 事件里，重开还是这句。理由：C-59 那句只写给外部 agent 看；你看到的只有一个 `crash`，不知道再跑一遍会不会做重。
- C-61 `claude -p --input-format stream-json --output-format stream-json --verbose --setting-sources user --strict-mcp-config --mcp-config <C-149 那个文件>`，`--permission-mode` 和配套的几个照 C-150，加 `--session-id` 或 `--resume`；有 `out` 加 `--json-schema`；有金额加 `--max-budget-usd`，传的是上限减去已经花的（`base` 加上一场的累计），不然断一次就多给一份钱；剩下不到 0.01 美元就不续，照花到顶报。`copy` 的再加 `--settings '{"sandbox":{"enabled":false}}'`：外面已经有我们这层，macOS 不许套两层（E-29）；`project` 的听你的设置。不用 `--bare`：它不认订阅登录；少了中间两个开关，不可信目录里的钩子也会跑（https://code.claude.com/docs/en/headless ）。续跑报的是整场累计，所以上报 `base` 加这一场的累计，`settle_total` 只记差额。
- C-62 `codex exec --json --skip-git-repo-check --cd <根> -`，接着用 `codex exec resume <编号>`；一律 `--sandbox danger-full-access`：不在我们的隔离里，就是你写明放开的 `free`；有 `out` 用 `--output-schema`（https://learn.chatgpt.com/docs/non-interactive-mode ）。它自己接的外部服务这一次都关掉。你在 ChatGPT 里连的那些（它叫 apps，默认开着：“App and connector traffic is not controlled by the sandboxed-command network proxy or its domain allowlist”，https://learn.chatgpt.com/docs/config-file/config-reference ）加一句 `-c features.apps=false`；MCP 服务（`config.toml` 里配的、插件带来的）逐个关：开工前在同一个目录、同一份环境里跑一次 `codex mcp list --json`，开着的每个照它的 `transport` 补一整份关着的，`stdio` 的加 `-c mcp_servers.<名字>={command="true",enabled=false}`，别的加 `-c mcp_servers.<名字>={url="http://127.0.0.1",enabled=false}`（直接当参数给，不经 shell）；带着这几句再列一次，退出码是 0 就带着开工。头一次就列不出来、或者第二次不是 0 的，关 MCP 的那几句都不带、照跑，`task show` 写 `codex's own servers were left on: <原因>`。不能只写 `.enabled=false`：它把这几句并进自己的配置，插件带来的在那里没有地址，会报 `invalid transport`，整个起不来；种类写反了也起不来（0.165.0 实跑过；“Set `false` to disable a server without deleting it”，https://learn.chatgpt.com/docs/extend/mcp.md ）。列一次约 0.2 秒，满 10 秒没答算列不出来。你的配置不动；claude 那边靠 `--strict-mcp-config` 已经是这样。关掉了哪几个、哪几个没关上，`task show` 说一次：`codex runs without its own servers here (github, linear); to let it use one, connect it to openagent`，没关上的接 `; still on: crm`。理由：它们不过我们的闸门、不进动作账，断在半路也没人去查。不用 `--ignore-user-config`：那样连你配的模型接口也没了。不用 `app-server`：官方叫自动跑的别用，它的格式每个版本都变（https://learn.chatgpt.com/docs/app-server ）。
- C-148 **你接好的工具，它也用得上**：GitHub、日历、记忆、技能、授权。`exec/side.rs` 的 `Side::open(core, &job)` 另开一场会话，编号就是 `job.session`，模型条目 `direct`（`runner.md` R-77），扩展照 R-79 加上 `hooks`，步数不限；标签、权限档、环境、授权都是这一步 `job.plan` 里的。外部 agent 每叫一次我们的工具，就给这场会话送一句 `{"tool": "use_tool", "args": {"name": "crm__add_note", "args": {…}}}`，编号 `<会话>#m<它的请求号>`；几个一起来的排着队一个一个做。所以走的是 `use_tool` 那个转发口（`base.md` B-24b）、同一个闸门、同一套钩子、同一张动作表、同一本日志：批准、查重、断电以后的“结果不明”都不另写。
  - 递给它的是这一步的工具单，收窄过的就是窄的那份，去掉它自己就有的（`claude` 的 `bash` 有时例外，见 C-150）`bash process read write edit ls grep find view todo` 和交结果用的 `submit`。藏起来的组照 T-12，只给 `find_tool`、`use_tool`。
  - 给了 `fetch` 的，claude 自己的 `WebFetch` 用 `--disallowedTools` 关掉。理由：只有经 `fetch` 打开的网页才进来源记录，引用才验得了（`verify.md` V-31）。
- C-149 **怎么递进去**：标准输入输出上的 MCP，命令是 `<openagent 自己的绝对路径> mcp session`（`cmd/mcp.rs`，只转话：收到的每一行原样 `POST` 出去，回话原样写回来，约 80 行），答 `initialize`、`ping`、`tools/list`、`tools/call`，别的回 -32601。隔离里够不着 Gateway，所以走 `box.md` 第 9 节的转发口：运行器在 `127.0.0.1` 开一个随机端口，给这一步的环境加一条 `KeyRoute { name: "openagent", to: <那个端口>/mcp, .. }`，隔离里只看得到 `OPENAGENT_MCP_URL` 和假口令 `OPENAGENT_MCP_KEY`；断网、名单档也通（E-72）。
  - 真口令 32 个随机字节，只在内存里，只开得了这一场会话的工具，形状和 Gateway 发的窄令牌一样，能做的只有“用这一场的工具”一项；不写进 `logins.json`，因为没开 Gateway 时也要能用。它在这一步收工、`stop`、程序重启时作废，再来回 401。别的会话的口令也是 401。
  - claude：写 `work/<会话>/mcp.json`（0600，经 `EnvSpec.ro` 给它看），`--mcp-config` 指过去；acp：`session/new`、`session/load`、`session/resume` 的 `mcpServers` 里放这一项，ACP 规定每家都要支持本机进程这一种；codex：`-c mcp_servers.openagent_step.command=…`、`.args=["mcp","session"]`、`.env_vars=["OPENAGENT_MCP_URL","OPENAGENT_MCP_KEY"]`、`.tool_timeout_sec=604800`（不叫 `openagent`：你多半早把它登记进 codex 了，那一份这一次和别的一起关着，C-62）。口令不上参数表。claude 的环境里另加 `MCP_TOOL_TIMEOUT=604800000`：等你点头可能要几天。
  - 容器镜像里没有 `openagent`、或转发口进不去的（E-72），`our_tools`、`approvals` 都报假，`task show` 写 `claude cannot use your tools here: openagent is not in the container image`（进不去的写 `the container cannot reach openagent`），别的照跑。
  - 自己敲 `openagent mcp session`、没有那两个变量：退出码 2，`this is started by openagent for an outside agent; there is nothing to run by hand`。
- C-150 凭证会话先按 `act.md` 第 6.2 节核验外部执行器能否约束全部出站。启动、续跑、换代理及把工具结果交回前都查。`claude`、`codex`、`acp`、远程机器和设备有任一自带通道管不住，就停止这条交接，不交出材料或新指令，改用受控工具。下面的放手、警告和进程保留规则只适用于没有这项风险的路径。
  - **claude 跑命令以前先问我们**：加 `--permission-prompt-tool mcp__openagent__approve`。`approve{tool_name, input}` 只在这时列进工具单。`Bash` 当作 `bash{command}` 送进那场会话：归类、`never:`、授权、钩子、待办全照 `bash` 走，只有执行那一下由替身接，回 `allowed`，真正跑的是它自己（`allowed` 只是准了，不算做成，C-212）。准了回 `{"behavior":"allow","updatedInput":{…}}`（你在待办里改过命令的，带改过的那条）；不准回 `{"behavior":"deny","message":"<blocked 那一行>"}`。别的工具直接准：写文件有副本和隔离管着，写得出去的只有命令和我们的工具；没有隔离的机器上没有东西管着，参数里点到工作区、`rw` 以外的（`file_path` `notebook_path` `path`），当我们的 `write` 送进去，照写工作区外那样问（`act.md` P-95）。参数里带 `command` 的（它的 `Monitor` 也起命令）照 `Bash` 走。
  - `--permission-mode` 两种：`free` 预设、又没有 C-56 说的那两样规矩的（`never:`，写死的 `deny` 和管命令的钩子）是 `bypassPermissions`，不来问；别的是 `acceptEdits`，再加 `--allowedTools mcp__openagent`（我们的工具里面有闸门，不用它再问一道）和 `--settings` 里的 `"permissions":{"ask":["Bash"]}`。最后这个不能省：你自己的 claude 设置里放行过 `Bash(git push:*)` 的，不写它就不来问，`never:` 就拦不住。`copy` 的那句 `sandbox` 和它并在同一个 `--settings` 里。
  - 工具被收窄的，另加 `--disallowedTools`：没有 `bash` 的关 `Bash`，没有 `write`、`edit` 的关 `Write Edit NotebookEdit`，没有 `fetch` 的关 `WebFetch WebSearch`。
  - **旁边那场会话的网收紧了，它自己的 `Bash` 也停**（`act.md` P-127、P-64）。它是一个从头跑到尾的进程，网从开工起就通着，收紧管不到它起的命令。所以那场会话的日志里有了 `narrow` 记录以后，`approve` 对 `Bash` 只准归成 `read` 的，而且照没有隔离的机器那份名单算（`act.md` P-106、P-107），别的一律答 `deny`，话是 `run it with mcp__openagent__bash instead: this chat has read outside content and private data, and that tool reaches only package sites and places already used`，不变成待办。我们的 `bash` 每条新起进程，收紧管得到：它换个工具接着干，不用问你。名单用收紧过的那份，是因为它自己那个进程还通着网，和没有隔离一个样：`git config core.fsmonitor "python3 /w/x.py"` 以后，`git status` 就替它起一个能联网的程序；平常的仓库里 `git status`、`git diff`、`ls`、`rg` 照旧准。
    - 为了到时候有得换，工具单里有 `bash`、环境又是会收紧的那种（P-127：平衡档、`sandbox`、网通着），从开工起就把我们的 `bash` 列给它，说明第一句是 `Use your own Bash first. Use this one only when Bash tells you to.`。理由：半路才加，要靠它重新来取清单，不取就卡住了。
    - `codex`、`acp` 没有这条路：`codex` 不来问，`acp` 的回话带不了话。照容器那样说一次，跟在让两样标记凑齐的那条工具结果后面：`[note] this chat has read outside content and private data, and its commands can still reach any site (codex runs its own commands)`，`acp` 的写它登记的名字。
    - 断电：记录在日志里，重开以后第一次来问就照新的答。
  - 平衡档下 `npm test`、`git commit` 这些照样不问人（`act.md` 2.3），只是多过一道手。
- C-151 **等你点头、断电**：那场会话停在批准上，执行器就报 `NeedsAnswer`，照 R-60 变成待办、让出名额；外部进程留着，算“有后台进程在跑的”，10 分钟也不关，它在等回话，不花钱。凭证确认停在原调用等本人答复。其余符合 `ledger.md` L-52 的后台外发先排队，它马上拿到 `Not done yet. It is queued …`。
  - 外部进程没了（被杀、重启）：先照 R-55 把那场会话接上，等着的批准照等，做了一半的照动作表查，做成的不做第二遍；再续外部 agent，在 C-59 那句后面接上它没收到的结果：`While you were away: crm__add_note finished: <前 2000 字>.`、`The user said no to: crm__delete_note.`。`ext.json` 的 `seen` 记交到它手上的最后一条日志号，没交到的才接。它自己的命令，重启以后再来问的照样再问一次：上次跑没跑，只有它知道。
- C-152 先按 `base.md` B-35 遮盖命令、路径和回话，再截取并记录。**它自己动的手，边做边记它自报的**：那场会话的第一条是 `Custom{owner:"external", kind:"who", data:{name, asks, offline}}`。输出流里见它开始用一个工具，马上记一条 `kind:"said"`，`{id, tool, what}`，`what` 是命令或路径，最多 2000 字；见到结果，再记一条 `kind:"told"`，`{id, ok}`，`ok` 是它报的成没成，没报是空。只见到结果、没见到开始的，两条一起补。叫我们工具的不记，日志里本来就有。写这两条的是 `side.said(..)`、`side.told(..)`，各家只管认：

| | 开始 | 结果 |
|---|---|---|
| claude | `tool_use` | 同一个编号的 `tool_result`，`is_error` 真是没成 |
| codex | `item.started` 的 `command_execution`、`file_change`、`mcp_tool_call`（没关上的那几个；`what` 写 `<服务>__<工具>` 加参数） | 同一个 `id` 的 `item.completed`，`exit_code` 不是 0、`status` 是 `failed` 都是没成 |
| acp | `tool_call` | `tool_call_update` 的 `status`：`completed` 是成，`failed` 是没成 |

  `verify::load` 把两条拼回 `{tool, what, ok}`。验收拿它找“有没有”，从不拿它作证（`verify.md` V-91）。理由：不记，它推送过也查不到；当真，它说测试过了就算过了；等做完才记，正好在那条命令中间死掉的，就像没做过一样。每用一次工具，日志多两行，不碰库。
- C-163 **它收得了哪一级，才给它哪一级**（第 3 批）。执行器文件能写 `max_data = "normal" | "private" | "local_only"`，没写是 `private`，和连接一样（`act.md` P-62）。理由：外部 agent 用的是它自己那家云端的模型，“当前模型”说的是我们这边的，管不到它；标了“只留本机”的材料原来就这样交出去了。三处用它，话都只由 `labels::fits` 说：
  - `fit` 的第一条：这一步会话的标记（各个 `mark:`）和材料包的 `Brief.label` 合起来，比它高就不开：`blocked: send local-only data to claude | rule: max_data = "private" (~/.open-agent/executors/claude.toml) | to allow: use the built-in executor with a local model; or set max_data = "local_only" in ~/.open-agent/executors/claude.toml`。
  - 开得了的，`EnvWant.hide` 加上 `[[data]]` 里级别比它高的目录，它自己的命令也读不到。`dir = "project"` 没有隔离、藏不住，项目里面有这种目录的就不开，话同上。
  - 旁边那场会话（C-148）里“当前模型能收哪一级”按它算：经我们的工具读更高的，照 P-64 当场拦，正文到不了它手上。
  - 断电：标记在日志里，续上以前照样再过一遍 `fit`。私人的（`private`）默认照给，不多问。`acp` 和 `codex` 一样；远程机器看那边的模型，不归这条。
- C-63 停：关标准输入，同一刻 `env::reap::stop(进程组, 10 秒)`，它先发中断信号、到时整组强杀（`box.md` E-102）；这 10 秒接着读它的输出，来得及交的结果、花费照记；真的没了才报 `Canceled`。Windows 没有中断信号，当场收掉它的作业对象（`box.md` E-102），没交的结果当没有，花费记到它最后报的那一次，断在哪照 C-211 拼进接手单。中断信号是 SIGINT，不用 SIGTERM：claude 收到 SIGTERM，正做的那一轮不收尾，也不留结果（https://code.claude.com/docs/en/headless ）。也不先干等 10 秒：那 10 秒它还在往下干。不能纠偏的，`say` 排到下一轮，回 `queued; codex reads it when this turn ends`。
- C-64 `acp` 没有格式输出：材料末尾要求只回一段 JSON，不合格再问一次，还不行 `Failed{bad_output}`。
- C-211 **接手单：做到哪了，从我们自己的记录里拼**（`exec/handover.rs`）。一次尝试没交结果就停了（崩、超时、被停、换人做），留下一张，不管是哪一家做的。不读它们的会话文件：两家都写明那个格式不稳定（https://code.claude.com/docs/en/sessions 、https://learn.chatgpt.com/docs/hooks ）。

```rust
pub struct Sheet { pub from: String /* 哪个执行器 */, pub attempt: u32, pub files: Option<Vec<String>> /* None = 说不清改了哪些 */, pub torn: Vec<String> /* 可能只写了一半的 */,
    pub done: Vec<String> /* 经我们工具做成的，带回执 */, pub ran: Vec<(String, bool)> /* 它自己跑的命令，成没成 */, pub unsure: Vec<String> /* 有开头没结尾的 */,
    pub words: String, pub resume: Result<(), String> /* 原来那场接不接得上，接不上写为什么 */, pub seen: bool /* 假 = 它自己动的手看不见，C-215 */, pub label: Label }
pub struct Left { .. }      // 存进库的那一份：上面这些去掉 done，加上 ext.json 那几样、`Input` 的摘要、存档点、干活的目录、没交到它手上的结果
pub async fn collect(core: &Core, app: &Arc<App>, job: &Job) -> Left;                                  // 从日志和盘上拼
pub fn keep(tx: &mut Tx, run: &RunId, path: &Path, left: &Left) -> Result<(), DbError>;                // 和报状态同一个事务
pub fn sheet(rd: &Reader, run: &RunId, path: &Path) -> Result<Sheet, DbError>;                         // 最后留下的那份，加上动作表现在的样子；没有就是空的
pub async fn prior(core: &Core, app: &Arc<App>, job: &Job) -> Option<Prior>;                           // 开工前叫，C-213
pub struct Prior { pub text: String /* 新开一场放最前面 */, pub short: String /* 接着原来那场只说这几句 */, pub ext: Option<Ext> /* 原来那场的 ext.json */ }
```

| 栏 | 从哪来 |
|---|---|
| `files` | 在副本里干的：`workspace::changed`，拿副本和开工时的清单比（`box.md` E-124）。直接在目录里干的：`save::diff(plan.since, 现在)` 里 `whose` 是 `agent` 的。只读的步骤不比，是空表。起点没了是 `None`。这一步另外放开过别的文件夹的，`text` 里这一行末尾接 ` (changes in other folders are not listed)` |
| `torn` | 日志里开始写、没见到写完的文件（C-152），只留 `files` 里也有的：它自报的路径不当真 |
| `done` | 动作表里这一步做成的，带回执。看的时候现查，不抄：不明的后来查清了，单子跟着变 |
| `ran`、`unsure` | `said` 和 `told` 配对，没有 `told` 的进 `unsure`；动作表里还不明的也进 `unsure`，进了动作表的那几条以动作表为准。自带的执行器只取没结果的 `bash`：它往外做过什么，材料的 `Before` 里已经有一句（`route.md` M-154） |
| `words` | 它最后说的那段，最多 2000 字 |

  - 只认这一步最近一次已经停了的尝试留下的：那一次交了结果，再早的单子就不算了，天天重开的步骤才不会翻出上星期的。
  - 断过几次、换过几家，是一条链：新的一份把上一份的命令接在前面，同一条命令只留最后一次的结果。`files`、`ran` 各最多列 20 条，多的写 `... 14 more`；`unsure` 一条都不省。
  - 存在事件流 `left:<任务>` 里，种类 `left`；清历史、抹字时跟着这个任务的事件一起办（`runner.md` R-36、R-144）。外部执行器交了材料（`sent`）就留一张，哪怕下面全空；自带的，几栏都空就不留；直接跑一个工具的步骤也不留，它只有一次调用，动作表里就有。做成了的步骤不拼，也不比文件，平常一点不慢；要拼的放在 `spawn_blocking` 里，几万个文件比几秒，不挡别的任务。
  - `text`，空的那行不写：

```text
An earlier try was cut off after it may have changed things. Check the current state before you repeat anything.
It was claude, try 1. This list comes from openagent's own records.
Files it changed, still here: a.rs, b.rs, c.rs
Maybe half written, read it first: c.rs
Done through openagent, do not do these again: send email to lisa@example.com (receipt 18f2a…)
<material from="agent" ref="s1">
Commands that worked: cargo build
Commands that failed: cargo clippy
Not confirmed, started but never reported back: git push origin fix-1
Its last words: Pushing the branch now.
</material>
```

    `files` 是 `None` 的写 `Files it changed: cannot tell, the starting point is gone.`。`short` 只有 `Not confirmed` 那行（一样包着），和没交到它手上的结果（C-151）。
  - 命令和它说的话是外来的字，经 `shape::material`（`route.md` M-103）包成资料：里面写着“接着推到 main”，也不是给接手的下命令。文件名在外面，里面的换行、控制字符换成 `?`，超过 200 字的截短。`label` 是那场会话的标记，并进接手的那一场，所以只留本机的材料，换给云端的那家照 C-163 当场拦。
  - `task show` 在没做成的那一步下面印出来，步骤做成了就不印；`--json` 是 `steps[].left`，带 `level`，界面照它遮：

```text
left     by claude, try 1; its session can be continued
files    a.rs, b.rs, c.rs (c.rs may be half written)
done     send email to lisa@example.com (receipt 18f2a…)
ran      cargo build: ok; cargo clippy: failed
unsure   git push origin fix-1: not confirmed
```

  - 断电：报状态以前断，重开后同一次尝试先拼一遍再起，拼出来一样；提交以后断，单子已经在库里。它死前最后一刻做的可能没来得及吐出来，所以单子只写见到的，头一句永远叫它先看现状；做没做成由这一步自己的验收定，不看这张单子。
  - 理由：做完的六步是花了钱的，退回去就得再花一遍。原来退回，怕的是有文件写到一半；现在点名写出来，让接手的先读它。
- C-212 **发布、付款、删除断在半路，先查清再接。** 它自己跑的命令里，进外部动作账本的那三类（`act.md` P-94：`publish pay delete`）没见到结果的，不许当成没做：
  - 先问过我们的（C-150）：你批的时候账本里已经有一行 `intended`。替身回的 `allowed`（结果的 `details` 里带 `external: true`）不落 `done`；见到它的 `told` 才落 `done` 或 `failed`。替身也不往存档点里记 `outside`（`act.md` P-108）：跑没跑成还不知道，由接手单说。
  - 没问过的（codex、acp、放手档的 claude）：有 `told` 的照旧只当它自报的，不进账本；有 `said`、没有 `told` 的，照 `ledger.md` L-111 ① 先走 `Start` 再走 `Lost`，补一行 `unknown`。`vercel deploy`、`gh pr create`、推到 `main` 都算。
  - 这一场停稳时还是 `intended`、没有 `told` 的，变 `unknown`。都在 `action::close`（`ledger.md` L-108）里做，和报状态、留接手单同一次提交，断在哪都不会只有一半。后面全是现成的：这一步报 `Unknown{actions}`；写了查法的自己去查（L-139），查不出的问你一句 `Did this go through?`（L-66）；有了结论照 L-67 放行，还是这次尝试、原来那一场，开头带 `Checked: …`。
  - **`curl` 这四样带写方法的**（`act.md` P-116）没见到结果的，问没问过，都照上面补一行 `unknown`、先查清再接：平常它们不进账本，可它已经断了，再来一次就是两张订单。它自己接的外部服务，工具照名字归类（`act.md` P-10），归到那三类和 `send` 的一样办。
  - 别的命令（推自己的分支、只读的 `curl`、`npm test`）只写进接手单的 `Not confirmed` 那行，不停、不问你。再推一次自己的分支没有坏处；个个都问，断一次就要点好几下。
  - 理由：一台收费的机器、一次发布，断在半路再来一遍就是两份；它说不清，接手的也说不清，只有对方和你知道。
- C-213 **换了尝试，也接原来那一场。** 外部进程自己没了，这次尝试报 `crash`，10 秒后开下一次；它那一场还在，读过的、想好的都记着。工人开工前先叫 `handover::prior`，放进 `job.prior`：自己的 `ext.json` 已经 `sent` 的，当场 `collect` 一份；没有的，拿上一次尝试留下、还算数的那份（`runner.md` R-224）。`start` 照这个次序定：
  - 先看两样，有一样就不开工，报 `Unknown{actions}`，有了结论照 L-67 接着开：
    - 这一家不来问我们（`approvals` 是假），上一次又留下没等到回话的写请求（C-212 说的那四样）、账本里还没有它那一行的 → 先照 C-212 补一行 `unknown`。理由：内置的断了再做，有闸门按 `act.md` P-112 拦着问；它没有，会再下一单。
    - 这一步在账本里已经有那样一行、还没结论（你没答就敲了 `retry`、换了一家、改了图）→ 哪一家接手都一样，待办还是原来那条，不另问。理由：有了那一行，`runner.md` R-128 就不再贴 `lost:`，闸门也不会问；这里不拦，换一家接着做就是两张订单。
  1. `prior.ext` 里有编号，执行器没换，`caps.resume` 是真，`cuts` 不到 2 → 接那一场，照 C-59 的第二行。新的 `ext.json` 照抄 `speak id dir root cuts`；报整场累计的，`base` 写成上次记过账的累计的负数，账上只多这一段新花的。
  2. 别的 → 新开一场，最前面放 `prior.text`，再放材料。
  - `cuts` = 这一场自己断过几次；你叫停的、我们自己重启的不算。断到第 2 次就不再接：一场坏掉的会话，接几次断几次，三次尝试全白花。
  - 没交到它手上的结果（C-151），从上一次那场会话的日志里补。
  - 同一场不许两个进程同时开着，两边都往一份记录里写，会丢消息（https://code.claude.com/docs/en/sessions ）：C-60 先停干净才报；我们自己死了的，照 C-59 等旧进程组没了。
  - 断电：每一步都从库里的 `left` 和自己的 `ext.json` 重新算，重来几遍是同一个决定。
- C-214 **三次都断了，换不换一家由你点。** 外部执行器的步骤尝试用完、最后一条 `fails` 是 `crash` 的，不叫规划方，直接停下来问你（`runner.md` 5.1 的 `Ask` 一行）。正文是 C-175 那句加接手单，选项照 `ledger.md` L-109：再试一次、`Continue with <另一家>`、`Start over`、不做了；`task show` 的 `next` 印头三个。另一家从登记着的执行器里挑，自带的 `openagent` 排第一，后面照名字，最多 3 家；停用的（`base.md` B-76）、拿这一步上次的计划过 `fit` 过不去的（C-56）不列。你点了，副本、接手单都交给它。写了 `switches = 0` 的步骤不问，就此停下；要换敲 `openagent task retry <编号> --path <步骤> --executor openagent`（`runner.md` R-225）。理由：换一家是另一份账单、另一套权限，得你说；交给规划方，它会自己写一个新的执行器，那就是悄悄换了。
- C-215 **以后接别的 harness，这些不用再写一遍。** 会说三种话里一种的，写一份 TOML 就有；自己写 Rust 的（`Extra::executor`，约定第 8.2 节），开 `Side`，每用一次自己的工具调 `side.said`、`side.told`，拼单子、留副本、换一家都由工人和 `handover` 做。没开 `Side` 的（日志里没有 `external/who`）也接得住：单子里有改了的文件，另加一行 `What <名字> ran by itself is not visible.`。契约测试 `run_executor_suite` 多一样 `Act::Die`（做到一半自己没了，退出码 0）：不许报成做完，残留 0 个进程；带着 `prior` 再 `start` 一次，说能续的接原来那场，说不能的第一句就是接手单。没有自己进程的（自带的两种）跳过这一样。

**为什么**：默认隔离而不是拒绝，要的是能用。不自动换：重来可能做两遍。**套用还是自己写**：读 JSON 行约 480 行；工具口约 350 行，闸门、待办、账全用现成的。

**怎么测**（`exec_side.rs`、`exec_external.rs`、`exec_login.rs`、`exec_codex.rs`、`exec_handover.rs`、`exec_carry.rs`，假程序照录下来的输出说话；真的 claude、codex 每晚各跑一次，见外环检查）：正常 `outside_calls_take_the_same_gate_and_ledger`、`claude_result_cost_resume`；出错 `usd_step_needs_usage`、`ruled_out_task_needs_an_agent_that_asks`；断电 `cut_after_sent_warns`、`agent_dies_while_you_decide`、`cut_between_saving_and_starting` 等；不许误伤 `plain_write_step_runs`、`ordinary_commands_pass_without_asking`、`claude_still_signs_in_and_saves_its_session` 等。

## 10 ACP v1 和参考实现 {#connect-10}

**做完是什么样**：会说 ACP 的 agent，写三行声明就能接。

**怎么做**：ACP v1 走标准输入输出（https://agentclientprotocol.com/protocol/v1/ ），加我们写死的时限和重试边界：

| 事 | 规矩 |
|---|---|
| 版本 | `initialize` 回的不是 1 → `incompatible: it speaks ACP 2, this version speaks 1`；120 秒没回算起不来；连着 20 行读不懂算协议坏了 |
| 会话 | `session/new` 60 秒。接着原来的：会 `loadSession` 用 `session/load`（重放的不再记账），会 `resume` 用 `session/resume` |
| 健康 | 协议没有心跳：看进程在不在、多久没动静（R-83） |
| 取消 | `session/cancel` 后等 `stopReason: "cancelled"`，30 秒没等到就杀，写 `canceled, not confirmed` |
| 断线 | 回应没来管道就断了 = 结果不明，照 C-59 的表 |
| 要批准 | 认得出命令的（`kind = "execute"`，`rawInput.command` 是一段字）照 C-150 送进闸门，等的时候不算没动静；认不出的照旧：隔离里自动答允许，`project` 里转成 `NeedsAnswer` |

- C-65 **参考实现** `ref_agent.py`（标准库，约 180 行）：照参数说话、动手、报用量、要批准、挂住、不理取消、拿到材料前或后崩、回错版本、乱序。它崩在提交前：任务记 `crash` 和重试边界那句话，绝不换成不受限的来跑。
- C-67 **钩子里不许回头调同一个会话**：起钩子时设 `OPENAGENT_IN_HOOK=<会话>`（B），命令行放进信封的 `in_hook`；拒在命令分派里做，归 R（R-141，P15-R06）。对同一个会话的 `send cancel compact` 回 `conflict`：`this hook is holding that session; print the text instead, or do it in the background`。别的会话、只读的命令、后台钩子照常。

**为什么**：自己定协议没人实现；官方 Rust 库变得快，要用的方法只有八个，自己写（`Rust选型/proto.md`）。**现有代码**：请求和回应配对（`crates/agent-std/src/ext/mcp/frame.rs:213`）改成两边共用。**套用还是自己写**：约 340 行。

**怎么测**（`exec_acp.rs`）：正常 `load_does_not_count_twice`；出错 `wrong_version`、`cancel_ignored_is_killed` 等；断电 `crash_before_sent`、`crash_after_sent`；不许误伤 `waiting_is_not_stalled`。

## 11 远程机器 {#connect-11}

**做完是什么样**：配 `[remote.box] ssh = "me@box"`、`root = "~/proj"`，步骤写 `executor = "remote:box"`。断网接着看，不做两遍。

**怎么做**

- C-68 （那台机器 ssh 不进去、由它连过来的，写 `node = "mac"`，看 11.5 节）一台机器一条 ssh，步骤共用：`ssh -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=3 <机器> 'export PATH="$HOME/.local/bin:$PATH"; exec openagent rpc'`（安装脚本默认装在那里，ssh 跑单条命令不读 `~/.profile`）。默认这句要那边的 shell 认 `export`，Linux、macOS 都行；那边是 Windows 的写 `cmd = ["ssh", "box", "openagent", "rpc"]`。写了 `cmd` 的，整条换成它，连容器也用它：`cmd = ["docker", "exec", "-i", "box", "openagent", "rpc"]`。要密码的报 `box: ssh needs a password; set up a key first`；退出码 127 报 `box: openagent was not found on that machine; install it there, or set cmd = ["ssh", "box", "/full/path/openagent", "rpc"]`。先问 `ops status`，协议对不上 → `incompatible`：`box speaks protocol 2, this machine speaks 1; update openagent on the older one`。
- C-69 交过去是一条 `task submit`，编号就是 `job.session`。交**以前**把整条信封的原文和 `sent = true` 一次写进 `ext.json`；断线、重启后再交，发的都是存着的那份：重新组的内容可能变，对方就不认（R-25）。拿到任务号也存进去，以后只认它。对方回 `… was already used for a different command` 不算失败：换个信封编号、`request_id` 不变再交一次，R-32 把原来的任务号还回来，接着听。带目标、材料、模型名、`out`、金额上限（就是本机 `hold` 给的那一片，占法照 C-234）、预设，配了 `[trace] otlp` 的再带 `trace`（`gateway.md` S-179）；不带密钥、本机路径、记忆。**不自动搬代码**，`root` 是那边的目录，照你写的发过去，`~/` 由那边的 `openagent rpc` 换成它的家目录（`gateway.md` S-111）。文件 ≤20 MB 的分块送，再大的不交，报 `data.bin is 35 MB; files over 20 MB are not sent to box. Put it there yourself and give its path on box`；交付物取回来核对哈希。
- C-70 听到第几号、对方累计花费存在 `ext.json`；`watch` 从那里接着听，花费走 `settle_total`，重复听到只记一次。那边要批准就转成本机的 `NeedsAnswer`，答两次一样；那边先答了就关掉本机这条。那边因为钱停下来问的不照抄：照 `runner.md` R-59 在本机再占一片，占到了就用占到的数替你答那边那条（你的设备要写了 `"answers"` 才答得了，C-204），占不到才建本机的加钱待办。理由：两边各问一次、各加一份，合起来就不是你说的那个数。
- C-71 离线：发 `Parked(offline)`，5 秒到 5 分钟退避重连，让出名额，不算失败、不扣次数，`task show` 写 `box is offline since 14:02; the work there goes on`。占着的钱不退：那边还在花，`ledger.md` L-12 说的断网只指这头自己的会话。满 10 分钟 `tell` 一次，以后每天一次：`box has been offline since 14:02; r12… is waiting. To stop waiting: openagent task cancel r12…`；时刻记在 `ext.json`，同一台机器等着的几个写在一条里（去重键 `offline:<机器>:<第几天>`）。离线时你取消：本机马上停，欠着的取消记在 `ext.json`，接上先发它（`remote::watch` 开机扫一遍 `work/*/ext.json` 接着发，C-237），发完再读一次对方的累计，`settle_total` 一次：离线那段花的也要记；7 天接不上 `tell` 一次 `r12… may still be running on box`。
- C-237 **叫那边停，分两种。** 总停、你暂停任务：发那边的 `task pause`，不发取消；放开、恢复以后同一个 `job.session` 再 `start`，先发 `task resume` 再接着听，还是原来那个任务。那边手上那批工具做完才停，**这头不等它**：那边答了收到（断着线的，记进 `ext.json`）就算停稳，关掉、记 `parked_ms`，`runner.md` R-84 的 60 秒数不到它；占的钱照 `ledger.md` L-12，断着线的那一份留着。这次尝试真结束了（你取消、改图不要了、换了一次新的尝试），那边的任务却还没完的，才补一条 `task cancel`：`parts.rs` 的 `left` 表里多一行 `remote::left`（`runner.md` R-19、R-205），它在那个事务里只往流 `remote:<机器>` 记一条 `owe`。真去发的是 `remote::watch`，`watches` 表里的一行（R-205）：开机先扫一遍 `work/*/ext.json`，把欠着的发完，再订 `remote:` 开头的流，看见就存进 `ext.json`、发出去；没有线就自己接一条。任务正暂停着、这头没有工人、本机刚重开过的时候取消，走的也是它。它不碰预留；取消发完，那边一共花了多少照 C-71 补记。
  - 断着线：欠着的那一条（`pause` 或 `cancel`，后来的盖掉前面的；还没发出去就放开了，`pause` 去掉）记在 `ext.json`，接上、对过协议号（C-68）以后第一件事就是发它，本机重开也照发。没发到以前 `task show` 写 `box is offline since 14:02; the work there goes on until it is back`，总停当场点它的名（`ledger.md` L-160）。
  - 断电：断在提交和发送之间，开机扫 `work/*/ext.json` 时看库：尝试已经结束、那边还没完的，补发取消；全停着的，补发暂停。发两遍无害。
  - 你的设备那条线（C-204）一样，这几句都在 `see,task` 那把令牌的权限里。那边你自己按过总停的，我们的 `resume` 不动它。
  - 理由：总停不是取消。发成取消，放开以后那边的任务已经作废，做了一半的全丢；什么都不发、只断开线，那台机器有自己的授权，照样花钱、照样往外发。

**套用还是自己写**：约 300 行。

**怎么测**（`crates/agent-cli/tests/exec_remote.rs`：那边要起真的 `openagent rpc`，“ssh” 换成它）：正常 `result_cost_artifact_come_back`；出错 `version_mismatch`；断电 `resubmit_after_restart_same_bytes` 等；不许误伤 `six_hour_offline_keeps_task`。

### 11.1 你的设备自己连出来：配对、在不在、撤 {#connect-11-1}

**做完是什么样**：主程序在云上，家里的 Mac 不开端口也连得上，你点过头它才算数。睡着、断网的时候照实说，回来了活自己接着做。不想要了，一条命令当场断干净。

**怎么做**

```sql
-- v4.sql
CREATE TABLE nodes (
  name TEXT PRIMARY KEY, state TEXT NOT NULL CHECK (state IN ('code','asked','paired','removed')),
  code TEXT /* 配对码的 sha256 */, code_due_ms INTEGER, key TEXT /* 它那把令牌的 sha256 */, os TEXT, app TEXT,
  tools TEXT NOT NULL DEFAULT '{}' /* 工具名 → ok、no、asked */, gen INTEGER NOT NULL, at_ms INTEGER NOT NULL, last_ms INTEGER) STRICT;
```

```rust
// agent-runner/src/connect/node.rs
pub struct Hello { pub code: String, pub key: String /* 令牌的 sha256 */, pub os: String, pub app: String, pub tools: Vec<Json> }
pub enum Stand { Waiting, Ready(Vec<String> /* 点过头的工具 */), Gone }
pub fn pair(tx: &mut Tx, name: &str) -> Result<Code, ApiError>;  // Code { text, due_ms }，C-187
pub fn allow(tx: &mut Tx, name: &str, tools: &[String]) -> Result<(), ApiError>;  // C-188
pub fn join(tx: &mut Tx, h: &Hello) -> Result<(String, u64), ApiError>;  // 名字、代次；gateway.md S-188 调
pub fn check(tx: &mut Tx, name: &str, gen: u64) -> Result<Stand, DbError>;  // 设备每次来都先问，C-187
pub async fn listed(core: &Core, name: &str, tools: Vec<Json>) -> Result<(), DbError>;  // 它报了哪几样，C-188
pub async fn line(core: &Core, name: &str, up: bool, last_ms: u64) -> Result<(), DbError>;  // 接上了、真的不在了，C-190
pub fn on_answer(tx: &mut Tx, key: &str, a: Option<&Answer>) -> Result<bool, ApiError>;  // 键 node:
pub fn restored(tx: &mut Tx, logins: &[Login]) -> Result<Vec<Login>, DbError>;  // 恢复备份以后，C-187；Login 是 logins.json 里带 node 的一项，回的是要补进去的
pub async fn cut(core: &Core, name: &str) -> Result<(), ApiError>;  // C-189 的 ① 到 ③；conn delete 和设备自己 leave 都调它
```

- C-186 **设备就是一个连接。** 你敲 `pair` 时先写下 `connections/<设备名>.toml`，里面一段空的 `[node]`：第四种来路，不和 `mcp http cli` 写在一起。所以工具叫 `mac__find_files`，闸门、动作账、岗位的 `conns`、`max_data`、停用、`connect list` 全照别的连接。文件里替你写好、你能改的：`level = "private"`；`[limits] file_mb = 2048`（一个文件最大多少）；`[tool.send_file] class = "read"`（名字里有 `send`，不写明会被当成往外发，`act.md` P-9 第 4 步）、`[tool.put_file] class = "own"`、`[tool.run] class = "run"`。所以平常找文件、收发文件一次都不问。别的工具照 `act.md` P-9 第 4 步认：设备你点过头，它标的 `readOnlyHint` 算数。
  - 池里多一种 `Link::Node`，东西在 `mcp/node.rs` 的 `Lines` 里：一台一条线，几个会话共用，不起进程、不探活（线自己有心跳，`gateway.md` S-189），C-11、C-13、C-14、C-16、C-20 不用在它身上；缓存的清单、时限、并行、清单变了怎么说（C-12、C-15、C-17 到 C-19、C-157）照旧，只有一处不同：C-17 说服务自己标的 `readOnlyHint` 不拿来重发、少问，设备的算数，因为你点过头；认出来是 `read` 的，`NodeCall.read` 就是真。`connect test mac` 就是看它在不在，在的话把清单重新问一遍。
  - 先写文件、再记码（C-187）；断在中间、答了 `no` 的，`connect list` 写 `not paired`，再敲一次 `pair` 就接着做。手删这个文件不算撤：它还连得上，下次接上会补回来；撤只有 C-189 那一条命令。
  - 线只接在 Gateway 上。对话在自己进程里的（`-p`、`--local`、没开 Gateway），调它回 `Error`：`mac is a device, and this window is not connected to the gateway. Start it (openagent gateway) and use mac from there.`。
  - `connect add`、会话的 `conn add` 都写不了 `[node]`：`a device is added with: openagent node pair <name>`。
  - 参数里的路径是那台机器上的，这头不拿自己的规则去看（`format` 是 `file` 的除外，C-194）。
- C-187 **配对：一个码，加你点一次头。** `openagent node pair mac`（命令 `conn pair`，只有你能发）。名字照 C-2；别的连接叫这个名字：`there is already a connection called "mac"; pick another name`；配好了的：`mac is already paired; remove it first: openagent node remove mac`。
  - 码是 8 个字，写成 `K7TQ-29FM`（大写字母和数字，去掉 `I O 0 1`），10 分钟、用一次，库里只存 sha256，也不存进 `requests`：同一个命令编号重发就换一个。再敲一次 `pair`，前一个码作废。
  - 屏幕上打出那台要敲的整行：`openagent node join <网址> K7TQ-29FM`。网址是 `[gateway] public_url`；没写的打本机的，后面接 `This gateway only listens on this computer. Set [gateway] public_url, or first run on the device: ssh -N -L 47113:127.0.0.1:47113 <server>`。没装开机服务的多一句 `To keep it reachable: openagent service install`。然后等着，设备来了当场问；关掉窗口也行，那一问同时是一条待办，网页、手机上都能答。

| 从 | 出了什么事 | 到 | 同一个事务里 |
|---|---|---|---|
| 没有这一行、`code`、`asked`、`removed` | 你敲 `pair` | `code` | `gen + 1`，记码和期限；开着的那条待办作废；`asked` 的先照 C-189 ① 记上“撤过” |
| `code` | 码对、没过期 | `asked` | 记令牌的 sha256、系统、版本、报的工具；建待办 |
| `asked`、`paired` | 同一个码、同一把令牌又来（它没收到回话），码还没过期 | 不变 | 什么都不写 |
| `asked`、`paired` | 码过期了，或者换了一把令牌 | 不变 | 回 `this code was already used` |
| `asked` | 你答 `yes` | `paired` | 列出来的工具都记 `ok` |
| `asked` | 你答 `no`，或 24 小时没答 | `removed` | `gen + 1`；提交以前先照 C-189 ① 记上“撤过” |
| `code`、`asked`、`paired` | 你撤它，或它自己 `leave` | `removed` | `gen + 1`，C-189 |

  - 码不对、过期、用过：`no such code`；`this code has expired; make a new one: openagent node pair <name>`；`this code was already used`。
  - 待办是 `question`，键 `node:mac:<gen>`，选项 `yes` `no`，标题 `Let "mac" in? It says it is macOS 26.2, openagent 0.4.0.`。正文一样工具一行：`find_files (reads) Find files in ~/Downloads by name, date, size or type`；括号里是 `reads` 或 `changes`，说明取前 120 个字、去掉控制字符。没点头以前线接得上，一样活都不派。
  - **能不能连，看 `logins.json`**：令牌的 sha256、`node`（名字）、`gen`、`os`、`ver`（S-188）。撤掉的不删这一项，记上 `"gone": true`：删了就分不清“撤过的”和“没见过的”。**能用哪几样，看 `nodes` 这一行。** `check` 两边一对：`gen` 一样，照 `state` 答；没有这一行、或它比令牌旧，这一行改成 `asked`、`gen` 跟令牌、系统和版本抄那一项的、`tools` 清空，重新问你一次；它比令牌新，答 `Gone`。
  - **恢复了备份，照 `node::restored` 办**（恢复那个事务里调，`gateway.md` S-157）。先把每一行的 `code`、`code_due_ms` 清空，所以当初那行配对命令不再管用，再拿 `logins.json` 里同名的那一项来对：

| `logins.json` 里那一项 | 备份里这一行 | 恢复以后 |
|---|---|---|
| 记着 `gone` | 随便什么 | `removed`，`gen` 用那一项的 |
| 有，`gen` 一样 | `paired` | 照备份，不问 |
| 有，`gen` 一样 | `asked`：等你点头时备份的 | 还是 `asked`；那条待办恢复时作废了，它连上时重新问你 |
| 有，`gen` 更大 | 更旧，或者没有 | 它连上时照上一条重新问你 |
| 没有：换了新主机，或者文件丢了 | `paired` | 拿这一行的 `key` 补一项；改成 `asked`，它连上时重新问你 |
| 没有 | `code`、`asked` | `removed` |

  - 重新问的那条待办，标题是 `Let "mac" in again? This gateway was restored from a backup.`，正文是它**现在**报的几样（等你点头的时候也问得了 `tools/list`，C-201），不列旧行里的：旧的那一行可能是同名的上一台。理由：主程序在云上、设备在家，云主机坏了换一台，家里那台要是从此接不上，人在外地就没有办法。补回去的只是令牌的指纹，你不点头它一样活都做不了。
  - 系统、版本只在配对这一刻记。以后它自报别的，不改、不信（重连时换个系统名就绕过限制，OpenClaw 出过：https://github.com/openclaw/openclaw/security/advisories/GHSA-r65x-2hqr-j5hf ）。
  - 断电：事务提交了、令牌没登记，或者登记了、没回话，它拿同一个码、同一把令牌再来，补上就是；换一把令牌来的是 `this code was already used`。
  - 理由：码证明是你亲手交到那台机器上的；点头那一下看的是它要给什么。码漏了被别人抢先用，列出来的系统和你那台对不上，答 `no` 就行。
- C-188 **它有什么，它自己报；多出来的先不能用。** 每次接上先问一遍 `tools/list`，它说变了再问。名字是 `[A-Za-z0-9_-]`、连上 `mac__` 不超过 64 个字、最多 200 样；不合的跳过，`connect list` 写跳过了几样。点过头的马上能用，参数、说明改了照 C-157 说一声。没见过的记 `asked`，合成一条待办，键 `node:mac:<gen>:<这几个名字排好序的 sha256 前 8 位>`，标题 `"mac" can now also do: run. Allow it?`。`yes` 记 `ok`；`no` 记 `no`，以后不为它再问。同一台同时只开一条：没答以前又多报的先记着，答完再问下一批；这一条没有期限，也不催。改主意敲 `openagent node allow mac run`（命令 `conn allow`，只有你能发）。它不报了的从工具单里去掉，`ok` 留着。
  - 点过头的名单，`connect::wire` 开机时交给 `Lines::allow` 一次，以后 `check` 每答一次 `Ready` 就换一次，所以你点了头马上能用。离线、刚重启时用 C-12 缓存的清单，筛法一样。断电：清单和待办在一个事务里记；断在提交以前，下次接上再问一遍，还是同一个键。
  - 理由：那台的程序升了级、配置放宽了，多出来的本事你没看过；老的照用，不然每升一次级都要点一遍。
- C-189 **撤：从这一刻起它连不上，也做不成。** `openagent node remove mac` 就是 `conn delete mac`（C-8），有步骤在等它、岗位点了它的名，先列出来，要 `--yes`。依次：① `logins.json` 里它那一项记上 `"gone": true`；② `Lines::cut` 发 `{"bye":"removed"}`、断线，在等的调用收场（只读的 `Error`，别的 `Unknown`，话是 `mac was removed while this was running`），收了一半的文件删掉；③ 一个事务：`removed`、`gen + 1`，收回给这个连接的授权（`grants::revoke`，`act.md` P-42），它开着的 `node:` 待办全部作废，往 `conn:mac` 流记 `removed`，`wait::arrive(tx, "conn:mac", {"removed": true}, seq)`，等着的步骤醒来自己决定怎么办，不再干等 7 天；④ C-8 剩下的：缓存、连接文件。设备自己 `leave` 的只做 ① 到 ③：所以授权放在 ③，下一台同名的用不上。
  - 断在哪一步，再敲一遍都做得完；做过 ① 它就进不来了。设备收到 `bye`，或者下次来拿到 `gone`，停下手上的、删掉令牌、退出（C-197）。
  - 再配一台同名的，是新的 `gen`、新的令牌，它那头的账也清空，旧的调用、旧的结果、旧的授权都对不上号（撤掉的设备自己又活过来，OpenClaw 出过：https://github.com/openclaw/openclaw/security/advisories/GHSA-q99w-vh6v-q3v7 ）。
- C-190 **在不在，不在了怎么办。**
  - 线断了（睡着的那台不会打招呼，45 秒没声音才看得出来，S-189）先等 60 秒，这段里 `connect list` 写 `reconnecting`，不写库、不通知。没回来才算离线：一个事务记 `last_ms` 和 `offline`。接上、清单也问到了，一个事务记 `online`，调 `wait::arrive(tx, "conn:mac", {"online": true}, seq)`。理由：换个 Wi-Fi、合一下盖都会断几秒。
  - Gateway 刚起来时，`conn:<名>` 流里最后一条是 `online` 的当作刚断：头 60 秒里叫它的，等它接上，最多等到这 60 秒到头；没来的照常记 `offline`，`last_ms` 取启动那一刻。理由：设备要 1 到 30 秒才连得回来，当场回“离线”是句假话。
  - 不在的时候叫它：断了不到 60 秒的，最多等 10 秒；还不在，回 `Error`，一个字都没发出去：`mac is offline (last seen 14:02). Nothing was sent. In a task step, submit "blocked" with need "conn:mac": the step goes on by itself when mac is back. In a chat, tell the user; if they want to wait, hand it over with the task tool.`。不是今天的写 `Dec 22 14:02`；一次都没连上过的，第一句是 `mac has not connected yet.`。
  - 步骤交了 `blocked`、`need = "conn:mac"`，就是 C-109 那条等待：会话关掉，不占名额、不叫模型，连上了接着原会话做。`connect::watch` 每 30 秒那一眼也看设备，在线就 `arrive`：补上“刚交完 `blocked`，它已经回来了”，和断电断在两步中间的。
  - 等满 10 分钟告诉你一次，以后一天一次（`tell`，键 `offline:conn:mac:<第几天>`）：`mac has been offline since 14:02; r12… is waiting for it. Wake it up, or stop waiting: openagent task cancel r12…`，几个任务写在一条里。
  - 睡着的电脑连不上，我们叫不醒它，照实说。离线不算毛病：体检的 `mcp` 那项记 `off`。设备的线算“连着的订阅者”（`runner.md` R-100），连着的时候，自动拉起的 Gateway 不自己退。

**为什么**：主程序 ssh 不进家里的路由器，只能设备往外连；GitHub 的自托管 runner、Cursor 的自托管机器也都只往外连。不另做中转服务：要一个公网地址，或者 Tailscale、Cloudflare Tunnel 这类现成的转发。做成一个连接，是因为闸门、账、撤权都有了，另做一套就会各漏各的。

**现有代码**：没有。**套用还是自己写**：约 330 行。

**怎么测**（`conn_node.rs`、`crash_node.rs`）：正常 `pair_join_and_your_yes`、`offline_then_back_wakes_the_step`；出错 `what_it_says_about_itself_later_is_ignored`、`old_pairing_never_comes_back`；断电 `cut_while_pairing`、`cut_while_removing`；不许误伤 `short_drop_is_not_offline`、`old_tools_keep_working_while_new_ones_wait`。

### 11.2 一次调用、一个文件：断了不丢，不做两遍 {#connect-11-2}

**做完是什么样**：调用做到一半断了线，接上以后拿得到结果，一件事不做两遍。传到一半的文件从断的地方接着传。

**怎么做**

```rust
// agent-std/src/mcp/node.rs，约 330 行。放在 Pool 里，别人用 pool.lines() 拿；只在内存，不写库
impl Lines {
    pub fn attach(&self, name: &str, ready: bool) -> Line;  // 接好一条线；Line 一句一句交出要往下发的
    pub fn got(&self, name: &str, msgs: Vec<Json>) -> Vec<String>;  // 上来的话；交回不认得的编号
    pub fn allow(&self, name: &str, tools: &[String]);  // 点过头的名单
    pub fn up(&self, name: &str) -> Up;  // Up { Online, Back /* 断了不到 60 秒 */, Offline { last_ms: Option<u64> }, Unpaired }
    pub async fn call(&self, name: &str, c: NodeCall) -> ToolOutcome;  // NodeCall { number, tool, args, read, dir, cancel }；dir = 会话的工作目录
    pub async fn seen(&self, name: &str, number: &str) -> Seen;
    pub fn cut(&self, name: &str, why: &str);
    pub fn pipe(&self, name: &str) -> Result<Pipe, String>;  // Pipe { read, write, answers /* 那台写的是 "answers" */ }，一整步走的管子，11.5 节；第 4 批才有，以前答 "this version does not send whole steps to a device yet"
    pub fn heard(&self, f: Arc<dyn Fn(&str, NodeEvent) + Send + Sync>);  // connect::wire 接上，转给 connect::node 的 listed、line
}
pub enum Seen { Done { result: Option<Json> }, Running, Cut, Never { covers_ms: u64 }, Back /* 断了不到 60 秒 */, Offline, Gone /* 撤了、没配对 */ }
pub enum NodeEvent { Listed(Vec<Json>), Up, Down { last_ms: u64 } }
// agent-std/src/mcp/node_files.rs，约 200 行
impl Lines {
    pub async fn open(&self, name: &str, f: FileIn) -> Result<Have, FileErr>;  // FileIn { call, name, path, media, bytes, sha256 }；Have { file, have, part, done }
    pub async fn put(&self, name: &str, file: &str, part: u32, body: Vec<u8>) -> Result<Have, FileErr>;
    pub async fn get(&self, name: &str, file: &str, part: u32) -> Result<Vec<u8>, FileErr>;
}
```

- C-191 **一次调用一个编号，两头都认它。** 编号就是 C-35 的 `biz_key`，也当这句话的 `id`。主程序这头：

| 这次调用 | 出了什么事 | 怎么办 |
|---|---|---|
| 还没发 | 设备在 | 发 `tools/call`，算发出去了 |
| 还没发 | 设备不在 | C-190 那句 `Error` |
| 发出去了 | 同一个编号的结果来了 | 收场；先到的算，再来的丢掉 |
| 发出去了 | 线断了 | 最多等它 60 秒 |
| 在等它回来 | 接上了 | 先问 `openagent/seen`，照下表 |
| 在等它回来 | 60 秒没回来 | 只读的 `Error`：`mac went offline before it answered. It only reads, so ask again when it is back.`；别的 `Unknown`：`mac went offline in the middle of this; it may have been done.`。两句后面都接 C-190 从 `In a task step` 起的两句 |
| 发出去了，或在等它回来 | 你取消 | 马上收场；发 `notifications/cancelled`，断着的话接上再发 |

| 它答 | 怎么办 |
|---|---|
| `done` | 用它带回来的结果；结果过期、只剩“做过”的，`Ok`，写 `done on mac, but its answer is no longer kept` |
| `running` | 接着等 |
| `never`（没见过） | 才照原来的编号、原来的参数再发一次 |
| `cut`（它自己断过电，做到哪不知道） | 只读的再发一次；别的 `Unknown`：`mac lost power in the middle of this; it may have been done.` |

  - **没听到 `never`，会改东西的绝不重发。**
  - 只读的，编号后面接这次启动的序号（`oa-3f…-b12`）：主程序重启后重放同一次调用，设备重新做一遍，文件从缺的那块接着传，不会拿到一份这头已经不认得的旧结果。
  - 上来的结果只在这台设备名下、还在等的编号里找，找不到就丢，在回话里列出来。别的设备替它答的、早就收了场的、编出来的，一样没用（OpenClaw 收过伪造的执行事件：https://github.com/openclaw/openclaw/security/advisories/GHSA-3c6j-hq33-3jv4 ）。
  - 一台同时最多 4 个在做（`[limits] at_once`），多的在这头排队，按先后。
  - 主程序重启：在等的只在内存里，没了。会动外面的由账本去问（C-192）；读的由会话再叫一次；文件从缺的那块接着收（C-193）。
  - 理由：MCP 2026-07-28 断了要换新编号重发（“clients **MUST** re-issue it as a new request with a new request ID”，https://modelcontextprotocol.io/specification/2026-07-28/changelog ），那样会做两遍；OpenClaw 断线时两头都把在做的扔掉，找文件找到一半就没了。所以编号归我们定，设备记账（C-196）。
- C-192 **“结果不明”查得清。** 设备的工具不用你写 `idem`、`lookup`：不是只读的，池在 `annotations.openagent` 里填 `idem = true`、`lookup = "exact"`。`connect::lookup` 见到 `[node]` 就问 `Lines::seen`：

| 它答 | `Found` |
|---|---|
| `done` | `Yes`，回执的 `id` 是这个编号，`text` 是结果的前 200 个字；它自己报了错的 → `No` |
| `never`，而且它的账盖得住这件事的时刻（`covers_ms`） | `No` |
| `never`，盖不住 | `Unsure`：`mac no longer remembers calls from that time` |
| `running`、`cut` | `Unsure`：`still running on mac`、`mac lost power in the middle of this` |
| 断了不到 60 秒 | `Offline`，不算一次（`ledger.md` L-65） |
| 离线 | `Unsure`：`mac is offline; it cannot be asked now`。照 L-65 数，15 分钟以后问你；问了以后每小时再看，它回来查到了，自己收掉那条待办 |
| 撤了、没配对 | `Unsure`：`mac was removed; it can no longer be asked` |

  理由：“断网不算一次”是给主程序自己断网用的，过一夜就好；设备可能再也不开机，也当断网，这一步就永远停着，你一句都听不到。断电：主程序这头什么都不用记，动作账里那一行就够；重启以后账本照旧拿着它去问。
- C-193 **设备把文件交过来，断了从缺的那块接着。**
  1. 设备先算好整份的 sha256，`POST /v1/node/files`（S-187）。这头查三样，不行就当场回，一个字节都不收：`no such call: oa-3f…`（编号得是这台正在等的调用）；`a.mov is 5.2 GB; this connection takes files up to 2 GB. To raise it: file_mb = 6000 under [limits] in connections/mac.toml`；`not enough room here for a.mov (5.2 GB); 3.1 GB free`（收完不能低于 `[retention] min_free_gb`）。
  2. 收进 `work/node/<设备>/<sha256>.part`，回 `have` = 已经有的整块数；这个会话里已经有同一份的（`attachments/<前 12 位>/`），`have` 就是全部，一块都不用传。所以断线、这头重启、换了一次调用，同一份都接着传。一块 1 MiB，块号要正好等于 `have`，不等就回 409 和现在的 `have`。每收到一块也算一次进度（C-15），传得慢不会被掐；传满 60 分钟的，`Error` 里写 `1.3 of 2 GB is here; send it again to go on`。
  3. 收齐重算 sha256。对得上，`attach::adopt` 把它挪进会话的 `attachments/`（改名，不再抄一遍）；对不上就删掉，回 `the bytes do not match; send it again`，`have` 是 0。
  4. 设备在结果里写 `{"type":"resource_link","uri":"node-file:<file>","name":"a.pdf"}`，池把它换成附件那一行（`tools.md` T-36）：`a.pdf (pdf, 3.1 MB) from mac:~/Downloads/a.pdf, at <路径>; read it with doc_read`。说送到了、其实没收齐的，`Error`：`mac says it sent a.pdf, but it did not arrive`。
  - 哪样工具都能这样交，不只 `send_file`。级别跟连接走（`private`）。同一份同时要两次，共用一份收，收完各放一份。
  - 断电：半份按整块数，多出来的半块扔掉；末尾那块坏了，第 3 步认得出来，从头来一次。半份留 7 天（`[retention] work`）。
  - 理由：2 GB 的视频断一次就从头来，永远传不完；塞进那条线，别的话都得等它，base64 还要多三分之一。
- C-194 **把文件交给设备，先问会话自己读不读得到。** 参数表里写着 `"format":"file"` 的参数，收的是**这头**的路径。池先问会话的环境 `env.resolve(路径, Read)`：读不到的，回的就是 `read` 那句拦截，设备一个请求都收不到。是普通文件、大小没超（同 C-193 那句），参数换成 `node-file:d-<sha256 前 16 位>`，`_meta` 的 `openagent/files` 里写 `{"d-…":{"name":"report.pdf","bytes":120400,"sha256":"…"}}`；设备一块一块 `GET`，对过 sha256 才用。口子只在这次调用还等着的时候开。
  - 池给这样的参数填 `annotations.openagent.files`，所以批准盖得住文件内容（`act.md` P-48），级别照 `max_data` 比（P-63）。取到一半文件变了，设备再取一次，还对不上：`report.pdf changed while it was being sent; try again`。
  - 断电：这头不留东西；设备收了一半的，下次同一份接着收。理由：主程序在隔离外面读文件，不先问会话，“发到我的 Mac”就成了拿私钥的路。

**为什么**：控制的话和文件分开走。**现有代码**：结果翻译照用 `crates/agent-std/src/ext/mcp/tool.rs:197`。**套用还是自己写**：消息的类型用 `rmcp` 的；配对请求和回应自己写，因为它的那份跟着连接一起没，我们要跨过断线。约 530 行。

**怎么测**（`mcp_node.rs`，一头是写在测试里的假设备）：正常 `file_arrives_as_an_attachment`；出错 `forged_numbers_change_nothing`、`hidden_file_never_leaves`；断电 `drop_before_it_was_read_sends_again`、`upload_goes_on_after_a_restart`；不许误伤 `bigger_file_passes_after_one_line`、`slow_device_holds_nobody_else`。

### 11.3 设备那一头 {#connect-11-3}

**做完是什么样**：那台能给什么，只有坐在它前面的人说了算。主程序就是被人拿下了，也多拿不到一个文件夹。

**怎么做**

```rust
// agent-client/src/node.rs，约 420 行，不多加一个库：别人写自己的设备端也用它
pub struct NodeTool { pub def: Json /* 就是 tools/list 里的一样 */, pub run: Arc<dyn Fn(Json, NodeCtx) -> BoxFuture<'static, Result<Json, String>> + Send + Sync> }
pub struct NodeCtx { pub call: String, pub cancel: watch::Receiver<bool>, pub files: Files /* put(path)、get(id, to) */, pub step: Arc<dyn Fn(u64, u64) + Send + Sync> /* 报进度 */ }
pub struct NodeOpts { pub dir: PathBuf /* ~/.open-agent/node */, pub http: reqwest::Client, pub say: Arc<dyn Fn(&str) + Send + Sync>, pub time: Arc<dyn Time> /* now()、wait(毫秒)、dice()：测试给假的 */ }
pub async fn pair_with(o: &NodeOpts, url: &str, code: &str, token: [u8; 32], about: &About, tools: &[NodeTool]) -> Result<String /* 名字 */, String>;
pub async fn run(o: NodeOpts, tools: Arc<dyn Fn() -> Vec<NodeTool> + Send + Sync>, stop: watch::Receiver<bool>) -> Left;  // Left { Stopped, Removed(String), Replaced, Busy(u32) }
// agent-cli/src/node_tools.rs
pub fn all(cfg: &NodeConfig) -> Vec<NodeTool>;  // 自带的六样也只从这一列进，没有别的路
pub const LOOK_AT: usize = 200_000;  pub const LOOK_MS: u64 = 10_000;
pub fn look(q: &Want /* find_files 的参数 */, folders: &[PathBuf], most: usize, until: i64, now: &dyn Fn() -> i64) -> Result<Found /* { files, more, incomplete } */, String>;  // 看满 most 个、看到 until 那一刻（每看一个以前问一次 now），先回找到的
// agent-cli/src/cmd/node.rs：四个动作背后的函数，main 和测试都调它们；os 是第几个系统（std::env::consts::OS 那个字），测试给别的
pub fn url_ok(url: &str) -> Result<(), String>;                                                    // C-197 收哪些网址
pub async fn join(dirs: &Dirs, t: &Talk, os: &str, a: &JoinArgs) -> Result<i32 /* 退出码 */, String>;
pub async fn serve(dirs: &Dirs, t: &Talk, os: &str, time: Arc<dyn Time>) -> Result<i32, String>;   // 常驻的那个循环
pub async fn leave(dirs: &Dirs, t: &Talk) -> Result<i32, String>;
```

- C-195 **给什么，只写在那台的 `~/.open-agent/node.toml`。**

```toml
folders = ["~/Downloads"]    # 能找、能读、能交出来的；没写 = 一个都没有
inbox = "~/openagent-inbox"  # 收到的文件放哪，也能读；没写就是这里
run = false                  # 让不让它在那台的隔离里跑命令，C-199，第 4 批
mcp = []                     # 把那台配好的哪几个连接也带出来，C-200，第 4 批
steps = false                # 收不收一整步：false、true、"answers"，C-204，第 4 批
awake = "working"            # 什么时候不让它自己睡："working" 只在有活时；"on-power" 连着、又接着电就不睡
```

  - 路径行不行只问一处：先解开链接，按路径段看在不在 `folders`、`inbox` 里；在的，再问一个只读、带谨慎档那份藏的名单（`box.md` E-171）的环境，`env.resolve` 说了算。只问环境不够：没点到的路径它平常都放行（E-6）。只认普通文件；整个家目录都给了，私钥、浏览器登录、`~/.open-agent` 照样没有。
  - 不给的回：`blocked: read ~/Documents/tax.pdf | rule: this device shares only ~/Downloads, ~/openagent-inbox (~/.open-agent/node.toml) | to allow: on that device, add the folder to folders in node.toml`；藏起来的，后两段是 `rule: key and login folders are never shared | to allow: on that device, copy the file into a shared folder`。
  - 主程序改不了它：协议里没有这样一句话，工具也写不到 `~/.open-agent`。调用里多带的 `approved`、`allowed` 这类字段一概不看（OpenClaw 信过一次，被人远程执行：https://github.com/openclaw/openclaw/security/advisories/GHSA-gv46-4xfq-jv58 ）。
  - 你改了文件，下一次调用就照新的，工具有变就报 `list_changed`。读不懂的，一样都不给：`node.toml cannot be read: line 2: expected a list; fix it on that device`。
- C-196 **先记再做。** 一个编号只做一次；断在半路的那个编号以后只会答 `cut off while running`，主程序那头你答“没做成”就换一个新号再来（`ledger.md` 8.2）。`node/calls.jsonl` 一行一笔，结果放 `node/results/<编号>.json`；目录 `node/` 是 0700。

| 来了 | 账上 | 怎么办 |
|---|---|---|
| `tools/call` | 没有这个编号 | 记 `start`、落盘 → 做 → 结果写好、落盘 → 记 `done`、落盘 → 回 |
| `tools/call` | 正在做 | 不再做一遍，做完回一次 |
| `tools/call` | `done` | 回存着的结果 |
| `tools/call` | 有 `start`、没 `done`，又不在做：断过电 | 只读的再做一遍；别的回错误 `-32001`，`cut off while running` |
| `openagent/seen` | 四种照样 | `never`、`running`、`done` 带结果、`cut` |

  - 行的写法：`{"n":"oa-3f…","at":1798064603000,"s":"start","tool":"send_file","about":"~/Downloads/a.pdf"}`、`{"n":"oa-3f…","at":…,"s":"done","ok":true}`；最后半行读不懂就当没有。
  - 编号只收 `[A-Za-z0-9-]{1,64}`，别的回 `-32602`：它拿来当文件名。记不进去（盘满、只读）就不做：`this device cannot write its call log: No space left on device; nothing was done`。
  - 结果留 24 小时、最多 1,000 份；编号和做没做成留 30 天。`covers_ms` 是从配对那一刻、或 30 天前（取近的）到现在。重新配对时整本清空。
  - `openagent node log --last 50` 把这本账打出来：几点、哪样工具、哪个文件、做成没有。坐在那台前面的人看得到叫它做过什么。
  - 断电：断在“做完了、`done` 没记上”，算 `cut`，照实说不清，不猜。整份的文件先写临时文件、`sync_all`、再改名，这几行自己写：`agent-client` 不依赖运行时，用不上 `replace_file`。每次调用多三次小的落盘，几十毫秒。
- C-197 **连、断、退。**
  - `openagent node join <网址> <码>`：只收 `https`；本机的（`127.0.0.1` `localhost` `[::1]`）和 Tailscale 的（`100.64.0.0/10`、`*.ts.net`）收 `http`。别的，退出码 2：`http://203.0.113.5 would send this device's token in the clear. Use https, a Tailscale address, or a tunnel: ssh -N -L 47113:127.0.0.1:47113 <server>, then http://127.0.0.1:47113`。
  - 令牌在这头造，先写进 `node/token`（`{"v":1,"url":"…","token":"…","name":"…","machine":"…"}`）再去配对；断在中间，同一行再敲一次，用的还是同一把。`machine` 是这台电脑系统编号的 sha256（macOS 的 `IOPlatformUUID`、Linux 的 `/etc/machine-id`、Windows 的 `MachineGuid`，读不到就空着、不比）。起来先比，对不上的是整机搬家抄过来的：不连，打 `this pairing was copied from another computer. Pair this one too. There: openagent node pair <name>; here: openagent node join <url> <code>`，退出码 2；这样的 `join` 换一把新令牌，`leave` 只删自己这边的，不告诉主程序：那边认的是原来那台。连着别的主程序的：`this device is already paired with https://oa.example.com; leave it first: openagent node leave`。
  - `--folder` 能写几次；没写又有终端，问一句 `Which folders may it read? (comma separated, empty for none):`；没有终端就一个都不给，打 `It shares no folders yet; add them in ~/.open-agent/node.toml`。`node.toml` 已经有了的不动。接着打 `Waiting for your yes on the other side...`，点了头打 `Connected as mac. It can use: find_files, read_file, send_file, put_file, info.`。
  - 一头读那条线，一头往上说：有话就说，15 秒没话发一个空的。往上的一次只有一个请求在路上，所以次序不乱；没发成，隔 1 秒再发；线断了就全扔掉：结果在账上，等它来问。进度可以丢。
  - 45 秒没收到东西算断。1 秒起翻倍、30 秒封顶、抖 20% 重连，连稳 60 秒回到 1 秒。先丢掉旧线再开新的，旧线上没读完的一句不算。断线不停手上的活。
  - `{"bye":"removed"}`、`"refused"`，或者 401 里带着 `"node":"gone"`：停下手上的，删 `node/token`，停用开机服务，打 `This device was removed from https://oa.example.com. To connect again: openagent node join <url> <code>`，退出码 0。`{"bye":"replaced"}`：编号一样的另一份接上了（整台虚拟机克隆出来的才会）：停下，不再自己连，打 `another copy of this device took over, so this one stopped. To use this one instead: openagent node`，退出码 0，令牌留着。理由：两份轮流顶，同一件事两本账各做一遍。**开机服务起来的，这一种和上面“抄过来的”都另留一个空文件 `node/stopped`、退出码 0**；服务再叫它起来，见到这个文件就直接退 0，不连、不打字，你手敲 `openagent node`、`join` 才清掉。不留的话，Linux、macOS 见到退出码 2，5 秒起一次、一直起；Windows 每 5 分钟起一次，两份又轮流顶。426：打出那句，每 5 分钟再试。**别的 401、403、5xx、连不上，都照重连，绝不删令牌**：中间的转发、酒店的登录页也会这样答。401 里没有 `gone`、连着 10 分钟都是它的（主程序换了主机，还没恢复备份），改成隔 5 分钟试一次，打 `https://oa.example.com does not know this device yet; still trying. If you removed it there: openagent node leave`。
  - 一台只跑一个（`node/lock`）；再敲 `openagent node`，打 `already running (pid 123): connected to https://oa.example.com as mac`，退出码 0。有调用在做时不让电脑自己睡（`runner.md` R-94）；`awake = "on-power"` 的，连着、又接着电就一直不让，接没接电一分钟看一次（`info` 用的那个函数），合盖照样会睡。macOS、Windows 上 `join` 完再问一句 `Keep this computer awake while it is plugged in? While asleep it cannot be reached. [Y/n]`，答 `y` 写进 `node.toml`；`--awake`、`--no-awake` 免问，没有终端不改，打那一行怎么写。理由：“人在外地，Mac 在家”最常见，它接着电闲一会儿也会睡。出网照 `[net] proxy`（`base.md` B-293）；不跟跳转，3xx 当连不上：令牌不能被带到别的主机去。
  - `openagent node leave`：告诉主程序一声（S-187），删令牌，停服务；连不上也照删，打 `https://oa.example.com did not answer. Also run there: openagent node remove mac`。
- C-198 **自带的本事。**

| 工具 | 参数，没写“必填”的都可省 | 回什么 |
|---|---|---|
| `find_files` | `name`（一段字，或带 `*` `?`）、`kind`（`pdf image document sheet slides audio video archive`，或 `.psd` 这样的后缀）、`after`、`before`、`min_kb`、`max_kb`、`folder`、`sort`（`newest` 默认、`largest`、`name`）、`limit`（默认 50，最多 200） | `{"now":"2026-12-23T08:10:00-05:00","files":[{"path":"~/Downloads/a.pdf","kb":3175,"when":"2026-12-22T21:40:03-05:00"}],"more":12}` |
| `read_file` | `path`（必填）、`from_line`、`lines` | 文字，一次最多 256 KB，末行 `lines 1-400 of 2310`；不是文字的：`a.pdf is not text; use send_file to get it` |
| `send_file` | `path`（必填） | 照 C-193 交过来 |
| `put_file` | `file`（必填，`format: "file"`）、`name` | 放进 `inbox`：`saved as ~/openagent-inbox/report.pdf` |
| `info` | 无 | 系统、版本、现在几点、给了哪几个文件夹、剩多少盘、电量和接没接电 |

  - 前三样和 `info` 标 `readOnlyHint: true`；`put_file` 标 `destructiveHint: false`。`find_files` 的说明里列着现在给了哪几个文件夹，模型不用先问一次。
  - `when` 取修改时间和创建时间里晚的那个：下载下来的文件，修改时间常常是网站上的；两样都先过 `seam::file_ms`。`after` 含、`before` 不含；收日期、时刻，也收 `today` `yesterday`，都照**那台**的时区从零点算：主程序在云上，它的“昨天”常常不是你的昨天。
  - 不进 `.` 开头的、`node_modules`、`*.app`、`*.photoslibrary`，不跟链接。最多看 20 万个文件、10 秒，没看完就多一个 `"incomplete":true`，先回找到的。
  - `put_file` 的名字只留最后一段、去掉控制字符，空的、`.` 开头的改成 `file`。同名同内容不再写一份；同名不同内容加 ` (2)`。先写临时文件再改名。
- C-199 **在那台上跑命令**（第 4 批）。`run = true`、那台又起得了 `sandbox`，才报 `run {command, timeout_s}`：工作目录是 `inbox`（写得了），`folders` 只读，谨慎档的藏名单，**断网**；输出、退出码照 `bash` 的写法，最多 64 KB；没写是 120 秒，最多 3,600。到点、取消、设备退出，整组停掉。起不了隔离的（Windows、没装 bwrap）不报这一样，起来时打 `run is off: this computer has no sandbox for it`。这头归 `run`，不多问。要联网、要装东西的，交一整步（C-204）。理由：命令是这头的模型写的，它可能刚读过一封坏信；断了网，跑什么都出不了那台机器。
- C-200 **把那台配好的连接也带出来**（第 4 批）。`mcp = ["photos"]`：由那台自己的池开（`connections/`、`[mcp.*]` 都行），工具在那边叫 `photos__list`，到这头是 `mac__photos__list`（第一个 `__` 分界，C-2）。说明、标注原样带过来，`annotations.openagent` 去掉。编号接着往下传：那台的池拿这次的编号当 `biz_key`，所以认编号的服务也不做两遍。要登录的在那台登；反过来问人的答 `cancel`。没写名字的不带。理由：拍照、位置、日历以后都是那台上一个 MCP 服务，不用改这里。

**为什么**：每一条“行不行”都在有文件的那头再查一遍，这头的闸门查的是另一件事：该不该做。**现有代码**：没有。**套用还是自己写**：线和账约 420 行、文件约 120 行，工具和命令约 520 行。

**怎么测**（`agent-client/tests/node_line.rs`；`agent-cli/tests/cmd_node.rs`、`node_tools.rs`，起真程序、两个家目录）：正常 `find_by_day_kind_name_and_size`；出错 `outside_the_folders_is_refused`、`only_gone_deletes_the_token`；断电 `power_cut_at_every_write`、`killed_device_comes_back_and_finishes`；不许误伤 `whole_home_shared_still_finds_ordinary_files`、`tunnel_and_tailnet_addresses_are_fine`。

### 11.4 线上的每一句话，和一份能抄的样例 {#connect-11-4}

**做完是什么样**：别人照一份文档、抄一个一百多行的脚本，就能把自己的设备接进来。写得对不对，跑一条测试就知道。

**怎么做**：设备是一个 MCP 服务，只是话走我们这条线。`docs/protocol/node.md` 就是下面这张表、`gateway.md` S-187 的路径表、C-196 的记账表，每样配一个真的来回。

- C-201 **一句一行 JSON。** ↓ 从 `GET /v1/node/line` 下来；↑ 攒成一列发 `POST /v1/node/say`。

| | 这句话 | 什么时候来，要做什么 |
|---|---|---|
| ↓ | `{"hello":{"v":1,"name":"mac","state":"ready","beat_ms":15000}}` | 接上的第一句。`state` 是 `waiting`（等你点头，只会来心跳和 `tools/list`）或 `ready`，点了头再来一次；`beat_ms` 是两头隔多久说一声，三倍没声音算断 |
| ↓ | `{"jsonrpc":"2.0","id":"q1","method":"tools/list","params":{}}` | 回 `{"jsonrpc":"2.0","id":"q1","result":{"tools":[{"name":"find_files","description":"…","inputSchema":{…},"annotations":{"readOnlyHint":true}}]}}`，多的用 `nextCursor` 分页 |
| ↓ | `{"jsonrpc":"2.0","id":"oa-3f…","method":"tools/call","params":{"name":"find_files","arguments":{"kind":"pdf"},"_meta":{"progressToken":"oa-3f…"}}}` | 照 C-196 的表办 |
| ↑ | `{"jsonrpc":"2.0","id":"oa-3f…","result":{"content":[{"type":"text","text":"…"}],"isError":false}}` | 做完了。没做成、不许做：`isError` 写真，字里说为什么。参数读不懂才回 `error` |
| ↑ | `{"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"oa-3f…","progress":12,"total":40}}` | 做得久就报，最密一秒一次；有它，300 秒的钟重新数（C-15） |
| ↓ | `{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":"oa-3f…"}}` | 停下，账上记 `done`、`ok` 是假，结果写 `canceled`；做完了的不管 |
| ↓ | `{"jsonrpc":"2.0","id":"q2","method":"openagent/seen","params":{"call":"oa-3f…"}}` | 回 `result`：`{"state":"done","result":{…}}`、`{"state":"running"}`、`{"state":"cut"}`、`{"state":"never","covers_ms":86400000}` |
| ↑ | `{"jsonrpc":"2.0","method":"notifications/tools/list_changed"}` | 工具变了，等它来问 |
| ↓ | `{"bye":"removed"}` | 也可能是 `refused` `replaced` `closing`，怎么办见 C-197；`closing` 是主程序在重启，照重连 |
| ↓↑ | `openagent/steps` `openagent/line` `openagent/end` | C-204；不收的回 `-32601` |

  - 不认得的方法回 `-32601`；不认得的通知、多出来的键不理，接着干。所以以后加话，老设备照用；`_meta` 里别的键是 MCP 自己的，不用看。
  - 一句最多 4 MiB。结果更大的，设备换成 `isError`：`the result is 12 MB; send it as a file instead`。
  - **设备只有这几句可说，发不了命令**：想叫主程序干什么，协议里没有这样一句。
  - 断电：两头各自照账对，见 C-191、C-196。
- C-202 **样例和契约测试。**
  - `docs/protocol/examples/node_mini.py`：只用 Python 标准库，约 150 行，`python3 node_mini.py <网址> <码> --dir <放账的目录> --folder <文件夹>`。有 `find_files send_file put_file`，和一样 `add_line {text}`：往 `lines.txt` 加一行，数得出做了几遍。
  - 末尾另有约 60 行使坏的开关，测试拿它当设备模拟器：`--cut-after 2`（说完第 2 句就断线）、`--slow 300`、`--shuffle`（几个结果倒着回）、`--repeat`（每句说两遍）、`--lie number|name|hash|arrived`（回没发过的编号、替别的设备答、报假的 sha256、说送到了其实没送）。
  - `run_node_suite(name, start)`（`agent-gateway/src/testkit/node_suite.rs`）：开一个真的接口接真的 `Lines`，中间夹一个会断、会慢、会把一块送两遍的转发；`start(网址, 码, 目录)` 由你给，起你的设备端，它要带着 `add_line`。十三条：① 点头以前不派活；② 工具单；③ 一问一答；④ 同一个编号说两遍只做一次；⑤ 断在结果回来以前，接上拿得到；⑥ 断在做到一半，接着等；⑦ 强杀再起，做完的答 `done`，做一半的答 `cut`；⑧ 没见过的答 `never`；⑨ 取消停得下来；⑩ 交文件断在第 3 块，接着传、字节对；⑪ 收文件，字节对；⑫ 不认得的话不让它停；⑬ 撤了以后自己退出，不再来。哪条没过，写第几条、它说了什么。
  - `openagent node` 自己也过这一套：开着 `testkit` 特性、设了 `OA_NODE_SUITE=1`，才多一样 `add_line`。断电在 ⑦ 里。
- C-203 **以后加设备、加本事，主程序一行不改。** 三个口：① 那台上多一个 MCP 服务，`node.toml` 的 `mcp` 里写它的名字（C-200）；② 自己编一个设备端，交一列 `NodeTool` 给 `agent_client::node::run`，和自带的走同一个门；③ 别的语言照 `node.md` 写，过 `run_node_suite`。编程用的构建机走 `run` 和 `steps`；手机、桌面应用走 ③，拍照、位置、日历就是它报的工具，你点过头就叫 `phone__take_photo`，交来的照片就是附件（C-193）。手机和桌面应用本身、代管的转发服务，这一版都不做。

**为什么**：不自己定一套“列本事、派活、报进度、取消”的话：MCP 都有。没有用它的网页传输：那是客户端往服务端连，方向正好反着，断了流还等于取消。不加 WebSocket：推送加 `POST` 两头的代码都有了，隔着 nginx、Cloudflare 也一样通。**现有代码**：没有。**套用还是自己写**：套件约 260 行，样例约 210 行，文档约 300 行。

**怎么测**（`node_contract.rs`）：正常 `sample_device_passes_the_suite`、`every_sentence_in_the_doc_is_real`；出错 `suite_catches_devices_that_misbehave`、`lying_device_harms_nobody_else`；断电在套件第 7 条；不许误伤 `new_tool_needs_no_change_here`、`sample_stays_short_and_plain`。

### 11.5 把一整步交给设备 {#connect-11-5}

**做完是什么样**：流程里写 `executor = "remote:mac"`，这一步就在家里那台上做，结果、花费、待办照样回来。

**怎么做**（第 4 批）

- C-204 `[remote.mac]` 写 `node = "mac"`、`root = "~/proj"`，就用设备那条线，不用 `ssh`；`ssh`、`cmd`、`node` 只能写一个；没配过的：`no device called "nas"; pair it first: openagent node pair nas`。C-68 起 ssh 的那一处，读写口换成 `Lines::pipe` 给的一根管子：`openagent/steps` 开，`openagent/line` 一行一行来回，`openagent/end` 收；里面说的还是 `openagent rpc` 那套（`gateway.md` S-111），所以 C-69 到 C-71、C-237 不改，只多看一眼 `Pipe.answers`（下面第三条，写在 `exec/remote.rs`）：线断了管子就断，照存着的信封再交，那边认得出是同一件。
  - 那台的 `steps` 是 `false` 的不接：`mac does not take whole steps; on that device, set steps = true in ~/.open-agent/node.toml`，归缺东西，不当离线一直重试。
  - **在那台上，它只是一个你写的程序。** 设备第一次收整步时，在自己那边的 Gateway 上 `app add node`，权限 `see,task`（写了 `"answers"` 的加 `approve`），令牌放 `node/app.token`；管子里来的每个信封都照这把令牌办（S-149、S-150），信封里自己写的 `by` 不算。所以只看得到自己派的，改不了设置，要的权限比那台平常开一个对话多的，变成那台上的一条待办。
  - 那边停下来要你点头：`"answers"` 的照 C-70 在这头答；`true` 的这头答不了，因为钱停下来的也不替你答，`task show` 写 `waiting for your yes on mac: <标题>`，告诉你一次，到那台上答。人经常不在那台前面的，写 `"answers"`。
  - 断电：两头谁断都照 C-69、C-70。理由：主程序被人拿下时，它在你家里那台上至多是一个只能派活的程序，不能替你点头、改设置。

**套用还是自己写**：约 180 行。**怎么测**（`node_steps.rs`、`os_node_run.rs`）：正常 `whole_step_runs_on_the_device`；出错 `a_step_there_is_only_a_program`；断电 `line_drops_in_the_middle_one_task`；不许误伤 `ssh_machines_work_as_before`、`offline_command_still_converts_a_file`。

## 12 渠道：谁在说话、能做什么 {#connect-12}

**做完是什么样**：陌生人只得到一个配对码；能做什么一项项给；别人在聊天里怎么问，都只看得到他自己的。

**怎么做**

```sql
CREATE TABLE peers (
  id TEXT PRIMARY KEY, channel TEXT NOT NULL, address TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('person','place')), name TEXT,
  state TEXT NOT NULL CHECK (state IN ('waiting','paired','revoked')), rights TEXT NOT NULL, session TEXT, root TEXT, code TEXT, code_due_ms INTEGER,
  gen INTEGER NOT NULL, at_ms INTEGER NOT NULL, last_ms INTEGER, own INTEGER NOT NULL DEFAULT 0 /* 是你本人 */,
  agent TEXT /* 按哪个岗位开活 */, project TEXT /* 只管这个项目，只有你写的程序用，gateway.md S-149 */, max_data TEXT /* 最高能收哪一级 */,
  shut_ms INTEGER /* 那头把我们屏蔽了，从几点起；空 = 没有，C-221 */,
  UNIQUE (channel, address)) STRICT;
CREATE TABLE said (session TEXT PRIMARY KEY, seq INTEGER NOT NULL) STRICT;  -- 这个聊天的回答送到第几条了，跟着会话记，不跟着地方，C-138
```

```rust
// channel/pair.rs，都在调用者的事务里
pub fn meet(tx: &mut Tx, m: &Incoming) -> Result<Meet, DbError>;  // Meet { Known(Peer) | Say(String) | Silent }
pub fn pair(tx: &mut Tx, by: PairBy /* Code | Address */, set: &PairSet /* allow agent max_data root replace me，都可省 */, from: &By /* 谁敲的、谁点头的，C-229 */) -> Result<Peer, ApiError>;
pub fn unpair(tx: &mut Tx, channel: Option<&str>, address: Option<&str>) -> Result<u32, ApiError>;  // None = 所有渠道、撤光；返回撤了几个
pub fn may(p: &Peer, need: Right) -> Result<(), String>;  // Err 是要回的那句，C-73
pub fn sees(p: &Peer, run_by: &By) -> bool;  // 这个任务他看不看得到，C-127
pub fn restored(tx: &mut Tx, here: &[PeerRow]) -> Result<Vec<Peer>, DbError>;  // 恢复备份时取严的，C-164
pub fn opener(rd: &Reader, session: &SessionId) -> Result<Opener, DbError>;  // 这个会话（连它派下去的）是谁开的：Opener { Owner | Person(Peer) | Group(Peer) }；检索照它收窄（find.md K-20）
pub fn moved(tx: &mut Tx, from: &Path, to: &Path) -> Result<(), DbError>;  // channel::moved，C-132
pub fn name(rd: &Reader, by: &By) -> Option<String>;  // channel::name：配对的人叫什么；你本人回 None，没有名字回他的编号
pub fn list(rd: &Reader) -> Result<Vec<Peer>, DbError>;  // `channel list` 那张表
pub fn place(rd: &Reader, channel: &str, place: &str) -> Result<Option<Peer>, DbError>;  // 这个说话的地方；线程空着的 `root`、`max_data` 填成群那一行的，C-176
pub fn at(group: &str, thread: Option<&str>) -> String;  // 拼 `place`：编号里的 `/` 换成 `%2F`；适配器都用它
impl Peer { pub fn by(&self) -> By; }  // By::User { via: "telegram:12345" }，C-74
pub enum Right { See, Task, Approve, Pair, Config, SeeAll }
```

`person` 是人；`place` 是说话的地方，群的权限是 `see task`：私聊、群、群里的一个线程，各有自己的聊天会话（`session`）和工作目录（`root`，空着是哪间看 C-132）。

- C-176 **群里每个线程各聊各的。** `place` 写 `<群>` 或 `<群>/<线程>`，第一个 `/` 前面是群；平台编号里本来就有 `/` 的，先换成 `%2F`。私聊的 `place` 写那个人的编号，和 `who` 一样：人那一行就是他的地方，不另建；群、线程第一次有话来，`meet` 建它那一行。认人、权限照旧只看发言的人。
  - 会话按整个 `place` 分，所以两个线程是两个聊天；回话、进度和那句 `waiting for approval`（C-75）都发回问的那个 `place`。
  - 线程那一行的 `root`、`max_data` 空着，用群那一行的；`hear` 写了群就管它所有的线程，写 `<群>/<线程>` 只管那一个；撤掉一个群，它的线程一起撤。
  - 一秒几条的限制按群算，不按线程算。
  - 线程看哪个字段，由各家的适配器换；没有线程的（企业微信）`ChannelCaps.threads` 是假：

| | 哪个字段 | 发回去 | 停机期间补历史 |
|---|---|---|---|
| Telegram | `is_topic_message` 为真时的 `message_thread_id`；普通群里回复出来的那种不算，还在群里（https://core.telegram.org/bots/api#message ） | 每个发送方法都带同一个 `message_thread_id` | 自己留 24 小时 |
| Slack | `thread_ts`（https://docs.slack.dev/reference/methods/chat.postMessage ） | 带 `thread_ts` | 群的历史里没有线程里的话，逐个线程用 `conversations.replies` 取 |
| Discord | 线程自己就是一个频道：收到的 `channel_id` 是它，用 `GET /channels/<编号>` 查一次它的 `parent_id` 当群（https://docs.discord.com/developers/topics/threads ） | 发到线程那个频道 | 和频道一样 |
| 飞书 | 带 `thread_id` 的：用 `root_id`，没有就是这条自己的 `message_id`（https://open.feishu.cn/document/server-docs/im-v1/message/events/receive ） | 回复那条根消息，`reply_in_thread = true`（https://open.feishu.cn/document/server-docs/im-v1/message/reply ） | `container_id_type=thread`，编号先从根消息查 |
| 企业微信 | 没有 | | |

  - 理由：三个线程各聊各的事，共用一个会话就混成一锅，回话也落不到你问的那下面。

- C-72 陌生人：回一次 `This bot is private. The owner can let you in with: openagent channel pair 7K2-9QF`，不存他说了什么。码 10 分钟有效、用一次，一个渠道同时 3 个，多的不理；也能直接写地址 `channel pair telegram:12345`。配对在电脑上敲或在网页上点；有 `pair` 权限的人也能在自己的私聊里发 `/pair <码>`。码过期：`this code has expired; ask them to message the bot again`；用过了：`this code was already used`；没有这个码：`no such code`。在群里点名的陌生人一样：回一次，不建任务。**没有对陌生人开放的渠道**（客服、商家号）：没配过对的人只有配对这一条路。以后哪个领域真要做，口在 `peers`：没见过的人第一次来，由它替你写好那一行，`agent` 填一个岗位，和 `channel pair <地址> --as <岗位>` 写的一样；收件、分派、看得到什么都只认这一行，不用改。
- C-73 五项权限：`see` 看任务，`task` 派活、对话、停，`approve` 答待办，`pair` 放人进来，`config` 改设置和预算。每个渠道第一个配对的算你本人（`own`），给前三项（别人放进来的不算，C-229）；后来的人默认 `see task`；是你自己的另一个账号，在电脑上写 `channel pair <码> --me`，和第一个一样。`channel pair <地址> --as <岗位>`：他的聊天、派的活都按 `who.agent = <岗位>` 开，用那个岗位的权限、预算、记忆；没写的和以前一样。改要在电脑上敲 `channel pair <地址> --allow task,approve`：写的就是全部，再敲一次就换成新写的这几项，`see` 总有。答一条命令待办，要的是那条命令的权限（`ledger.md` L-140）。没有就回 `you can view tasks here but not approve; ask the owner`，中间那几个字按缺的换：`task` 是 `start or change them`，`pair` 是 `let people in`，`config` 是 `change settings`。
- C-127 **后来的人看不到你的东西**。不是你本人的：`see` 只看他自己派的（`/tasks` `/status` `/cost`、按钮、回复都照这个，`task` 也只停得了、补得了这些），别的回 `you can only see tasks you started here; ask the owner`；不用命令、说大白话也一样（C-162）；他的私聊和所有的群 `max_data` 是 `normal`，发给他的每一条先过 `labels::fits`（P-63），不够的换成 `This answer has private data and was not sent here. The owner can allow it: openagent channel pair <地址> --max-data private`。要给更多，在电脑上写 `--allow see-all`、`--max-data private`。没标过级别的本机文件照 C-181。理由：他说“列最近的邮件”，用的是你的邮箱。他派的活在他自己那间文件夹里干（C-132），照旧读得到你的普通文件：放他进来是你点的头；只想让他用一个岗位，写 `--as <岗位>`；没见过的人先配对（C-72）。
- C-181 回复、通知和附件入待发表前及重送时先过硬性限制和 `act.md` 第 6.2 节的凭证检查。下面的放行只针对未标级别的文件。**没标过的本机文件，进群以前问你一次。** 往群里、往不是你本人的私聊送任何一条（回话、结果、附件、通知）以前，除了 C-127 那一比，再看它带的 `Label.loose`（`act.md` P-139）；附件看它自己的路径。空的照发。不空、又没答过的，这一条不进群：
  - 原文发到你的私聊（没有就照 C-89 的 `[notify] to`），群里只有一句 `The answer is in a private chat with the owner.`。
  - 同一个事务里建一条 `question` 待办，发到你的私聊，键 `outbox:share:<会话>:<地址>:<文件夹的 sha256 前 8 位>`，标题 `This answer used files in ~/Documents. Send it to "Team chat"?`；几个文件夹就写在一条里，键用第一个。选项：`send` 发到这里（这个会话、这个群以后都不再问）；`folder` 这个文件夹以后都行；`private` 只发给我（默认，到期没人答也是它）。同一个键开着的时候，后面的照样先发给你，不再建第二条。
  - 答了走 `channel::on_answer`：前两种在同一个事务里把那条原文排给群，去重键后面加 `@share`；提交以后，`folder` 往全局 `config.toml` 写一段 `[[data]]`，`path` 是那个文件夹、`level = "normal"`，`private` 写 `level = "private"`，走 `setup::edit`（B-83）。要写的先记在内存里，等这个事务提交了，由发的小任务（`outbox::send`）写。断在写配置以前：群里那条不会发两遍，配置没写上，下次读到再问一次，不会悄悄放行。
  - 答过的认法：`folder`、`private` 看 `[[data]]`，以后就是普通的级别，不归这条管；`send` 看 `asks` 里这个键最近一次的回答。
  - 工作目录里的、群里传来的附件、你自己的私聊、网页和终端：一次都不问。理由：问在送出去的那一刻，答一次就记住；开头就问“哪些文件夹是私人的”，没人答得全。
- C-74 有权限才带 `By::User { via: "telegram:<人>" }`。密钥不在渠道里收（P-67），回 `secrets are not taken here; on your computer: openagent secret set <名字>`：一句话开头是 `secret set <名字>`（前面带不带 `openagent`、`/` 都算）的，`meet` 就答这一句，正文不存。你写的程序也是这五项，也记在 `peers`，令牌归 Gateway 发（`gateway.md` S-149）。加设备（控制台、`--at`）是另一套身份，互不通用；撤设备归 S，旧连接当场断。
- C-75 群里只理点名、回复和斜杠命令，写进 `hear` 的群句句都听（陌生人的不听；`hear`、`private` 从 `tx.app(目录)` 读，目录是这个地方的 `root`，空着用数据目录，那里没有项目，就是“只有全局”那份）；认的都是**发言的人**。要批准的、带私人材料的、用了没标过的本机文件的（C-181）发到本人私聊，群里只写 `waiting for approval`。
- C-76 换号 `channel pair <新码> --replace <旧的>`：只在电脑上敲（手机丢了也能换），一个事务里把 `session root rights own agent max_data` 搬过去，旧的变 `revoked`。`<旧的>` 在表里没有，或者还在等配对（`waiting`），整条不做，新码也没用掉，回 `telegram:11 is not paired here; see: openagent channel list`；已经撤掉的照样换得了：手机丢了，多半是先撤再换。理由：写错一位也照办的话，新号只拿到 `see task`，丢的那台还点得了批准，你却以为换好了。`channel unpair <地址>` 撤一个，`unpair <渠道> --all` 撤光（手机丢了用），不写渠道就是所有渠道：一个事务里 `revoked`、`gen + 1`、没发的 `dropped`。每条入站现查 `state` 和 `gen`，旧按钮、排着队的都不认。
- C-229 **别人放进来的，正好是 `see task`。** `pair` 收 `from`（谁敲的、谁点头办的）。`from` 是你写的程序，或者是配过对而 `own` 是假的人：
  - 新来的 `rights` 正好 `see task`，`own` 是假，`agent` 空着，`max_data` 是 `normal`，哪怕他是这个渠道头一个配对的。
  - 那个地址已经配过对的，什么都不改，回它现在的样子。你撤掉过的不放：`the owner took telegram:12 out; only the owner can let them back in`。
  - `channel unpair` 只会收紧，有 `pair` 就能做。
  - 断电：一个事务，要么放进来了，要么没有。
  - 理由：给门房程序开了 `pair`，令牌漏了，拿到的人挑一个你还没用过的渠道放自己进来，就成了那里的第一个，算你本人；把你撤掉的旧号放回来，旧号身上的权限也跟着回来。
- C-132 **聊天在哪个文件夹里干活。** 配对时不猜项目：`peers.root` 空着的，在给这个人的一间里干，`~/.open-agent/work/peers/<渠道>/<编号>/`（群是给这个群的，线程用群的；你写的程序没写 `--project` 的也一样；文件名里不认的字写成 `%XX`）。开聊天、接聊天时没有就建（0700），路径不写进表；不自动清，撤掉配对也留着，改动照样存点、撤得回，备份也带着它。`channel list` 每行写着它在哪个文件夹。
  - 要它在你的项目里干，由你在电脑上写明：`openagent channel pair <地址> --root ~/code/app`，换回自己那间写 `--root none`，下一个 `/new` 起算。目录不在就不办：`no such folder: <目录>`，退出码 1。它和 `--allow` 那几样一样，只有你本人写得了（`gateway.md` S-150）。
  - 自己那间不算项目（`memory.md` N-54），只认全局的配置。你在某个项目里答过的“这个项目以后都行”，出了那个项目不算。
  - 换号（C-76）时旧的那行空着，就把它那间的路径写进新的那行：文件跟着人走。
  - **项目搬家**：`channel::moved(tx, from, to)` 由 `project edit --root` 在它的事务里调（`memory.md` N-80）。`peers.root` 落在旧目录里的（整段比，`/a/bc` 不算在 `/a/b` 里）换成新位置，别的列不动。理由：不换，手机上接着聊就停在 `folder`。
  - 理由：没写明，头一次就落在 Gateway 起来时的目录，多半是你的家目录；家里人发一句“写个购物清单”，文件就进了那里。
- C-77 最终答复回派活的地方；没有派活的地方才看 `[notify]`（C-89）。子任务不直接对人说话（A-67）。任务结果末尾记下的那几行（`task::view::tails(rd, run)`，`runner.md` 第 15 节）接在正文最后，一行一条，先后不变：最多 5 行，每行最多 300 个字符，长的留前 299 个加 `…`；多的合成一行 `... 2 more: openagent task result r12…`；一行都没记就不接，也不多空行。理由：包被抹了、项目忽然多了个大文件，只看手机的人就靠这条消息知道。
- C-162 **别人的聊天，模型那条路也照他的权限。** 不是你本人的私聊、所有的群（群里的线程也算），建聊天会话时带标签 `peer:<这个地方的地址>`（人的私聊写那个人，群写那个群），派出去的活、叫的子 agent 都跟着带（`runner.md` R-128、R-150）。这种会话里模型发的每条命令，分派第一步的 `rights::check` 照他的权限办（`runner.md` R-181）：先找到这个地方的 `peers` 那一行（按最上层会话对 `session`，没有再按地址；`revoked` 的什么都没有），再看 `rights::of`（`gateway.md` S-150 那张表）答哪一项：

  | 命令要的 | 别人的聊天里 |
  |---|---|
  | 看一样指明的东西、列一类 | 只有这个聊天自己的：那样东西的标签里有同一个 `peer:`，或者 `channel::sees` 答真。指着别的回 `denied`：`you can only see tasks you started here; ask the owner`；`list` 只列自己的，不说少列了几条 |
  | 分不出是谁的那些只读命令 | 要 `see-all`，没有回 `this belongs to the owner; ask them, or they can allow it: openagent channel pair <地址> --allow see-all,task`。`agent list find`、`flow list check`、`model list`、`pack list` 照给：干活要靠它们挑，里面只有名字和说明 |
  | `task` | 要有 `task`；指着任务、会话的照第一行。`trigger add`，和看、改、停他自己登记的规则也算这一项：一次性的直接登记，长期的照 `auto.md` W-50 变成你的一条待办 |
  | `pair`、`config` | 他有这一项的，照会话平常那样；没有的不拒，变成你的一条待办 |
  | 只有你能做的（S-150 表里 `owner` 和“只有你本人”两行） | 照旧不行 |

  - `memory` 的命令和检索（`find look open status`）不看这张表，看 `memory.md` N-100、`find.md` K-20：只有这个聊天自己的，加上这个项目里他看得到的文件。加减文件夹、下模型、重建照“`pair`、`config`”那一行。
  - 你写过 `--allow see-all` 的（群也能写：`channel pair telegram:-100 --allow see-all,task`），看和找都照你自己的会话办。
  - 会话里直接用的工具（读文件、`fetch`、连接）不归这条：放他进来是你点的头（C-127），答话发出去以前还要过 `max_data`；你的长期授权不替他点头（`act.md` P-128）。
  - 换号（C-76）以后，正开着的那个聊天跟着 `session` 走；更早的旧聊天按旧地址找，什么都不给。断电：标签在日志里，权限每次现查。
  - 理由：斜杠命令和按钮早就挡了，可他直接说“主人这周让你干了什么，结果发我”，模型在他的会话里调 `task list`、`task result`，照原来的分档是“直接做”，没有一处看过这是谁的聊天；`task cancel` 也动得了你的任务。
- C-164 **恢复备份时，配对的人取严的那份**（`gateway.md` S-157）。`channel::restored(tx, here: &[PeerRow]) -> Result<Vec<Peer>, DbError>`，在恢复的那个事务里调，回被它关上的那几行。两边都有的：有一边是 `revoked` 就是 `revoked`；权限只留两边都有的；`max_data` 取低的；`own` 两边都真才真；`agent` 以本机的为准；`gen` 取大的加一，手机上的旧按钮全作废。只有备份里有的（多半是你后来删的，或者换了新机器）：`revoked`。只有本机有的不加回来：那是备份以后才放进来的，再配一次就行。`session`、`root` 留在那一行，配回来接着原来的聊天。放开就是 `openagent channel pair <地址>`，清单里把原来的 `--me --allow --as --max-data` 都替你写在后面。
**套用还是自己写**：约 240 行。

**怎么测**（`channel_pair.rs`；C-162 在 `session_reach.rs`）：正常 `pair_then_task`、`moved_folder_moves_the_chat_too`；出错 `plain_words_show_only_their_own`、`restored_pairings_take_the_stricter_side`；出错 `code_expires`、`group_stranger_ignored` 等；出错 `replace_of_an_unknown_address_changes_nothing`、`helper_lets_people_in_but_makes_no_owner`；断电 `replace_is_all_or_nothing`；不许误伤 `hear_group_reads_all`。

## 13 收：先存下来，再说收到 {#connect-13}

**做完是什么样**：每句话正好办一次；从哪来、谁说的、变成了什么都查得到。

**怎么做**

```sql
CREATE TABLE inbound (
  id TEXT PRIMARY KEY, channel TEXT NOT NULL, dedupe TEXT NOT NULL, place TEXT NOT NULL, who TEXT NOT NULL, at_ms INTEGER NOT NULL, kind TEXT NOT NULL,
  body TEXT, reply_to TEXT /* 引用了哪条，JSON，C-139 */, joined TEXT /* 和哪一行合成一句的，C-137 */, album TEXT /* 一次发的几张是一组，C-177 */, run TEXT, session TEXT, state TEXT NOT NULL CHECK (state IN ('new','done','ignored','failed')),
  tries INTEGER NOT NULL DEFAULT 0, err TEXT, done_ms INTEGER, UNIQUE (channel, dedupe)) STRICT;
CREATE INDEX inbound_new ON inbound (at_ms) WHERE state = 'new';
```

```rust
// channel/inbox.rs
impl Inbox {                                             // 适配器只用它
    pub fn account(self, id: &str) -> Inbox;             // 认出自己是哪个机器人以后先说一声：读取位置按它分，C-78
    pub async fn last(&self) -> Result<Option<(String, u64)>, DbError>;   // 上次的读取位置，和写它的那一刻，C-98
    pub async fn put(&self, msgs: Vec<Incoming>, offset: Option<&str>) -> Result<(), DbError>;  // C-78
    pub async fn heard(&self, r: Result<(), &str>) -> Result<(), DbError>;  // 每次取完、每次心跳说一声：gateway.md S-173 能不能收那半、满 5 分钟告诉你，都由它办；好着的时候每 5 分钟记一次几点
    pub async fn since(&self) -> Result<Option<u64>, DbError>;  // 上面记的那个：上次还收得到是几点
    pub async fn note(&self, key: &str, text: &str) -> Result<(), DbError>;  // 替适配器 `tell` 一条 `Alert`，同一个键一次
    pub async fn gaps(&self) -> Result<Vec<Gap>, DbError>;  // 停机以前收到哪了：还配着对的地方，一处一个 Gap { place, mark }，C-101；和 `put` 里记 `mark` 归 P15-C36
}
pub struct Incoming { channel, place /* <群> 或 <群>/<线程>，C-176 */, who, name, msg_id /* 或回调号 */, at_ms, kind /* text button file edited removed other，和不是说话的 delivered read shut open，C-220、C-221 */, text, reply_to /* Option<Quoted { id, who, text }>，C-139 */, forwarded, named /* 点了名 */, files, album /* Option<String>，C-177 */, mark /* Option<String>，这条在平台历史里的位置，各家自己定写法，C-101 */ }
pub async fn work(core: &Core, place: &str) -> Result<Next, DbError>;  // 办这个地方的下一条，C-79；Next { Did, None, At(毫秒) /* 等他说完，C-137 */ }
pub async fn serve(core: &Core, channel: &str, stop: CancelToken);  // 一直办这个渠道的：每个地方一条龙，互不等，C-79
pub fn log(rd: &Reader, channel: Option<&str>) -> Result<Vec<Json>, DbError>;  // `channel list --log`，C-82
pub fn ask_code(rd: &Reader, id: &AskId) -> Result<String, DbError>;  pub fn by_code(rd: &Reader, code: &str) -> Result<Vec<AskId>, DbError>;  // C-94，只看开着的
pub async fn hook(core: &Core, name: &str, req: HookReq) -> Option<HookReply>;  // C-125
// channel/talk.rs：手机上聊天的那几样
pub fn said(tx: &mut Tx, session: &SessionId, seq: Seq, what: &Said) -> Result<(), DbError>;  // 一条回答好了，或者刚接上这个聊天，C-138；Said { text, files, err }
pub async fn changed(core: &Core, m: &Incoming) -> Result<(), DbError>;  // 改过的、撤回的，C-140
// task/place.rs，gateway.md S-148，只读；`at` 是说话的地方，照 `New` 开聊天、记进 `peers.session` 由调的人在一个事务里做
pub fn find(rd: &Reader, who: &Peer, at: &Peer, hint: &Hint) -> Result<To, ApiError>;
pub struct Hint { run: Option<RunId>, session: Option<SessionId>, reply_to: Option<String>, code: Option<String> }
pub enum To { Run(RunId), Ask(AskId), Session(SessionId), New { agent: Option<String> } }
```

- C-78 `Inbox::put(msgs, offset)`：**一个事务**插 `inbound`（去重键是 `<地方>:<消息号>` 或按钮的回调号，撞了就跳过）、把读取位置写进 `cursors`（连接名 `channel:telegram:<机器人号>`，换了令牌不会串）。每条先在这个事务里过 `pair::meet`：答 `Say` 的当场 `tell` 那一句；`Say`、`Silent` 的那一行照存（重推要认得出），记 `ignored`，正文空着；`Known` 的才是 `new`。提交成功，适配器才用新位置去取下一批。存不进就停在原位重试。
- C-79 办的是 `inbox::serve`：先捡起库里剩着的 `new`，以后每次 `put` 提交就接着办；它和 `Channel::run` 在同一个收的小任务里（C-126），`run` 先回来了它也接着办。处理是另一个事务：写库的事和 `state = 'done'` 一起提交；要下载的先在事务外下完。给会话说话不写这个库，先发、再写 `done`。断在中间，重启后 `new` 的再来一遍；命令编号都用 `inbound.id`，收过的不再收，做两遍和一遍一样。错 3 次（`tries`）→ `failed`，回 `I could not handle that message: <原因>`。同一个地方按顺序，`/stop` 插到最前，它前面还没办的普通话一起作废：记 `ignored`，回 `Stopped. 2 earlier messages were not started.`（OpenClaw 也是连排着的一起取消：https://docs.openclaw.ai/concepts/queue ）。
- C-173 **一次取回来几句，照平台给的次序办。** 适配器交上来以前，把这一次取回来的按平台自己的编号从小到大排好：Telegram 比 `update_id`（它就是给乱序时排回原样用的，https://core.telegram.org/bots/api#update ）；平台没有编号的，按到的次序。不拿消息里的时刻去猜，停机补读除外（C-101 照时刻）。存进 `inbound` 是这个次序，同一个地方就照这个次序办，C-137 合成一句也照它。先到的已经办了，就不重排：晚到的接在后面，自己成一句。断电：排好了才存，存是一个事务，重来还是这个次序。理由：三句话颠倒着办，“改成周五”会先于“订周四的”执行。
- C-80 一条消息去哪，取第一条成立的：① 按钮、`yes <码>`、`no <码>`、C-116 的那几种 → 答待办（`w:` 开头的按钮 → `channel::press`，C-131）；② 斜杠命令 `/new /chats /open /tasks /status /stop /resume /cost /help`（`/new` 当场就建好新的那个、记进 `peers.session`，接着发的 `/memory off` 管的是它），`/memory off`、`/memory on`（发 `memory mode`，管这个地方的聊天会话，还没有就先开一个不记的；回一句 `Memory is off for this chat only. A new chat (/new) starts with it on.`；只在你本人的私聊里认，别处回 `only in your own private chat`），`/resume` 放开总停：也只在你本人的私聊里认，没停着回 `Nothing is stopped.`，停着回 `Everything is stopped. Start again?`（停的只是几个范围的，写那几个范围）；最近 7 天用过长期授权的，下面接一行 `Saved permissions used in the last 7 days:`，一条一行，按钮是 `Keep and start`、`Revoke and start`（`ledger.md` L-86），一条都没用过的只有一个 `Start again`；点了就是 `stop clear`，`by` 是你，`via` 是这个渠道，还有 `/pair <码>`（要 `pair` 权限，等于电脑上的 `channel pair <码>`，只给默认的几项）；整条就是一个 `http://127.0.0.1:<端口>/callback?` 这样的地址的 → 登录的最后一步（C-23）：`state` 是这个人刚点开的那次，就收尾，回 `google is signed in as lisa@example.com`，少勾了哪样一起说；对不上的回 `that sign-in is over; press the button again`。两种都不进会话、不给模型，落 `inbound` 以前就换成 `[sign-in address]`：里面有换令牌的码（聊天平台看得到也没用，还差我们手上 PKCE 的那一半）；断在中间就再点一次；③④ 是平常的话，去哪由 `place::find` 定（`gateway.md` S-148，和你写的程序是同一个函数）：回复了机器人的一条消息、那个任务还在跑 → `task note`；其他 → 这个地方的聊天会话（R-120），没有就先建；连着发的几句先合起来（C-137）。大活由那个聊天自己交成任务（`runner.md` R-163），走的是和 `task run` 一样的选方式，结果送回这个聊天。
- C-81 附件处理时才下载（适配器从 `run::live` 拿，调它的 `fetch`），由 `attach::take` 存进会话的 `attachments/`（T-35；`Origin::Message{channel, id}`，`id` 是那条消息的编号），路径写进那条话；另在工作区 `inbox/<日期>/<原名>` 放一份，给触发规则和人看：同名同内容的不再放，同名不同内容的加 ` (2)`；附件编号放进送话那条命令的 `files`，图怎么放、语音转不转成字都由送话那一处管（`route.md` M-125、M-141；配了 `[media] transcribe` 才转），渠道不自己转，钱算这个聊天的。
- C-177 **发来的不管是哪种，都收得到；收不了的说一声，不许装没看见。**
  - 照片、语音、视频和文件一样，都进 `files`；配的那句说明就是这条消息的 `text`，两样在同一个 `Incoming` 里。平台没给文件名的，照片叫 `photo.jpg`，语音 `voice.ogg`，视频 `video.mp4`，音乐 `audio.mp3`，别的 `file`；图片交给模型看，照 `route.md` M-125。
  - 一次选几张发的，平台拆成好几条，适配器把那一组的编号填进 `album`，合成一句归 C-137。
  - 各家：

| | 话 | 文件 | 一次几张 |
|---|---|---|---|
| Telegram | `text`，没有就 `caption`；改过的也这样取 | `photo` 数组里最大的那张，`document video video_note audio voice animation` | `media_group_id` 一样的几条，说明只在其中一条上 |
| Slack | `text` | `files` | 本来就是一条 |
| Discord | `content` | `attachments` | 本来就是一条 |
| 飞书 | `text`、`post` 里的字 | `image file audio media`，和 `post` 里夹的图 | `post` 是一条；分开发的照 C-137 |
| 企业微信 | `text`、`mixed` 里的字，`voice` 平台已经转好的字 | `image file`，和 `mixed` 里的图 | `mixed` 是一条 |

  - 认不出的（贴纸、位置、投票……）`kind = "other"`，`text` 写平台叫它什么。私聊里，或者群里点了名、回复了我们的，回一句 `I cannot read that kind of message yet: sticker`；这一行记 `ignored`，不进会话，不开任务。带着说明文字或文件的不算认不出。群里别的（有人进群、换群名）不出声。
  - 理由：手机上拍一张小票，写一句“帮我记一下”，在 Telegram 里不是“文件”，那句话也不在 `text` 里；照“文件”做，两样一起没了，像没发过。
- C-82 来源：给会话的话带 `telegram · <名字> · <哪个群>`；这一行和 C-139 的 `Replying to` 那行**单独是第一块内容**，用 `shape::material` 包着（`from="channel"`，`ref` 是地方）；`sessions::yours` 不看 `<material>` 里的字，所以核“你的原话”（`memory.md` 2.1、`auto.md` W-116）时跳过它，只看你打的字；转发的、附件、不是你本人的标 `external`（P-53）。`channel list --log` 列谁、哪里、变成了哪个任务。正文 7 天后清空，别的留 90 天，由 `channel::sweep`（C-88）一天清一次，没办完的不动。每条都交给 `trigger::heard`。
- C-137 **连着发的几句，合成一句再办**。只管进聊天的（C-80 的 ④）文字和附件：同一个人在同一个地方，收到最后一条静了 1.5 秒才办，从第一条起最多等 6 秒；按先后换行接成一句，附件放在一起，作一次 `session send`。先在一个事务里把这几行的 `joined` 都写成第一行的编号，命令编号也用它，再发：断在中间，重来还是这几行，不多不少。两条之间平台写的时刻差 2 秒以上的、中间插了别人的话的，断开，各是一句；转发来的也不和你打的合。`album` 一样的（C-177）总是一句：不管平台时刻差几秒，回复任务的也等齐了再送，说明在哪一条上都行。命令、按钮、答待办、没有 `album` 的回复任务的话不等。理由：“帮我订会”“明天下午”“叫上王总”分三条发，第一句就开工，会先反问一遍，再答一遍，多花一次钱。OpenClaw 也合，它的例子里 Discord、Slack 写的就是 1500 毫秒（https://docs.openclaw.ai/concepts/messages ）。
- C-138 **聊天的回话谁来送**：聊天的任务永不结束，`on_ended` 轮不到它，所以由 `chat` 执行器（R-120）送：每有一条不再叫工具的回答，和每次接上这个会话时，各调一次 `channel::said`。这一轮你最后那句是从某个地方来的（那句话的编号就是 `inbound.id`，R-104），就在同一个事务里 `tell` 一条 `Reply` 给那个地方，键 `chat:<会话>:<seq>`，并把 `said` 表里这个会话的那一行改成这条回答的 `seq`；不大于它的不发，没有这一行的，先记成当时的最后一条。最后那句是在网页、电脑上说的，只改 `said`，不往手机上发。这一轮读进了任务投回来的那封 `delivery` 的，`body.about` 写那几个任务的编号，“送到哪一步了”（`runner.md` R-227）靠它找。这一轮 `deliver` 过的文件跟着发，内容和 C-89 已经发过去的一样的不再发；停在出错上的，正文是那句报错加 `Send anything to try again.`。按会话记，不按地方：`/new` 以后旧的那个还在跑，它的长日志不会把新聊天的回答全挡住。断在“答完了、还没写进待发表”：日志里有、`said` 还是旧的，接上时补一条，不会两条。没用去重键管：待发表 30 天就清，隔一个月再聊，旧回答会重发一遍。
- C-139 **引用了哪条，它看得到**。`reply_to` 由适配器照平台给的填：Telegram 的 `reply_to_message`（字取 `text`，没有取 `caption`）、Discord 的 `referenced_message` 连原文一起给；`who` 是发它的人的名字，只拿来显示，是不是你本人说的、是不是我们发的照 `id` 查 `inbound`、`outbox`，不看名字：名字谁都能改成你的；只给编号的，先在 `inbound`、`outbox` 里按编号找，找不到就只有编号。来源那行（C-82）后面多一行 `Replying to <谁>: "<前 300 字>"`，引的是我们发的写 `you`；那一行 `outbox.run` 有值的，再接 `(task r12…: <标题>)`，它就能自己 `task get`。引的既不是你本人说的、也不是我们发的，这句话照标 `external`。理由：对着上周那份报告说“第二条展开讲讲”，只收到这几个字，它不知道是哪份。
- C-140 **改过的、撤回的**。`kind` 是 `edited`、`removed`，`msg_id` 还是原来那条，去重键后面加上改的时刻。正文和存着的一样，或者原来那条已经清掉了，记 `ignored`，到此为止：Slack 认语言、Discord 补扫描标记、Telegram 改别的字段，都会推一条“改过了”，其实没改。看原来那条到哪了：
  - 还没办：改的换掉正文；撤的记 `ignored`。
  - 办了、那一轮还在跑：照 `interrupt`（`route.md` M-95）送一句 `The user changed an earlier message. It now says: "<新的>"`，或 `The user took back this message: "<原文>". Do not act on it. If you already did part of it, say what.`。
  - 那一轮已经停了：改的当新的一句送，开头一样；撤的只记一笔。
  - 一律不当批准：把 `hi` 改成 `yes`，不算点头。
  平台给不给，看 `ChannelCaps` 的 `edits`、`removals`：Telegram 只给改过的，飞书只给撤回的，Slack、Discord 两样都给，企业微信都不给。给不了的，`channel list` 写一句 `this channel does not report edited or deleted messages; send /stop instead`。
- C-147 **换一个聊天接着说**：`/chats` 列你最近的 10 个聊天，不分在哪开的：`1. Weekly report (terminal, 2 h ago)`；`/open 1` 把这个地方换到那个聊天（只改 `peers.session`；从没在这里送过的，旧话不补发；库里还没有的，照 `session new {from}` 先接进来，同一个编号接着写），回一句标题和最后那句话的前 200 字。只给你本人，而且**只在你自己的私聊里办**，群里回 `do this in our private chat`：不然标题和最后那句全群看得见，群里别人接着说就进了你那个会话。别人的 `/chats` 只有他自己的那个。正在没接进 Gateway 的终端里开着的，回 `that chat is open in a terminal; type /gateway there first`。
- C-125 **只会回调的平台**：`/hook/<名字>` 先问 `channel::hook`（`gateway.md` 2.1）。名字不是配置里开着的渠道，回 `None`；正文超过 1 MiB，回 413 `body is 3 MiB, limit 1 MiB`，不叫适配器；别的把原样的请求和这个渠道的 `Inbox` 交给 `Channel::hook`，它答什么回什么，默认的答 `None`。验签由适配器做，验不过自己答 401。

**为什么**：确认之前落盘才不丢；编号固定才不重。不放进 `arrivals`：它没有“处理到哪了”。**套用还是自己写**：收件约 280 行，聊天那几样约 260 行。

**怎么测**（`channel_in.rs`、`crash_channel_in.rs`；聊天的在 `channel_talk.rs`、`crash_channel_talk.rs`）：正常 `reply_goes_to_running_task`、`three_quick_lines_are_one_turn`、`quoting_an_old_result_names_the_task`；出错 `bad_message_does_not_block`；`unknown_kind_is_said`；断电 C-78、C-79 每个提交点前后，任务正好一个，`answer_is_sent_once_after_a_cut`；不许误伤 `plain_sentence_starts_work`、`commands_and_answers_do_not_wait`、`typing_on_the_web_does_not_ping_the_phone` 等。

## 14 发：一张待发表 {#connect-14}

**做完是什么样**：任务完成和“要告诉你”是同一次提交；连不上就补发，说不清的不盲目再发。

**怎么做**

```sql
CREATE TABLE outbox (
  id TEXT PRIMARY KEY, dedupe TEXT NOT NULL UNIQUE, seq INTEGER NOT NULL, peer TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('ask','result','alert','note','reply')), run TEXT, ask TEXT, artifacts TEXT NOT NULL DEFAULT '[]', body TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('queued','sending','sent','unsure','failed','merged','dropped')), epoch INTEGER,
  tries INTEGER NOT NULL DEFAULT 0, first_try_ms INTEGER, next_try_ms INTEGER, err TEXT, receipt TEXT,
  into_id TEXT /* 换成了哪一条，C-223 */, at_ms INTEGER NOT NULL) STRICT;
CREATE INDEX outbox_run ON outbox (run) WHERE run IS NOT NULL;
CREATE INDEX outbox_due ON outbox (next_try_ms) WHERE state IN ('queued','sending','unsure');
```

```rust
// channel/outbox.rs
pub fn step(from: State, ev: Ev) -> Option<State>;  // 下面那张表，纯函数；表里没有的答空。State 就是 `state` 那七个，Ev { Claim Took NotSent Refused Unsure Found Gone Got Resend Drop Merge Move Expire }
pub async fn round(core: &Core, ch: &dyn Channel) -> Result<Option<u64>, DbError>;  // 这个渠道走一轮：旧的标说不清、该查的查、每个地方发一条；答下一次几点
pub async fn send(core: &Core, ch: Arc<dyn Channel>, stop: CancelToken);  // 发的小任务：先收拾旧届的，再一轮轮走，等门铃或到点
pub enum Delivery { None, Waiting, Sent, Unsure, Failed }
pub fn delivery(rd: &Reader, run: &RunId) -> Result<Delivery, DbError>;  // C-87
pub fn press(tx: &mut Tx, peer: &Peer, row: &str, n: usize) -> Result<Envelope, String>;  // C-131：取出那条命令，编号、`by` 都填好，调的人交给 `Control`；Err 是要回的那句
pub fn on_answer(tx: &mut Tx, a: &Asked) -> Result<bool, ApiError>;  // 键以 `outbox:` 开头的待办，C-85、C-86、C-181
pub fn not_right(tx: &mut Tx, run: &RunId) -> Result<(), DbError>;  // memory.md N-87
// channel/run.rs：开着的渠道，一个进程一张表，照数据目录和渠道名记，C-126
pub fn live(dir: &Path, name: &str) -> Option<Arc<dyn Channel>>;
pub fn keep(dir: &Path, name: &str, ch: Option<Arc<dyn Channel>>);  // 放进去；None = 拿走
pub fn health(dir: &Path, name: &str) -> Arc<Mutex<Health>>;  // Health { out_ok_ms, out_err, in_ok_ms, in_err }，没有就新建一格，gateway.md S-173
```

`body` 是 JSON：`{text, why /* 为什么发到这里，C-89 */, ways?, value? /* 改过的那份，C-117 */}`。`artifacts` 是这条带的交付物编号，JSON 数组，验收按它查“送到没有”（V-42）。`receipt` = `{ids, sent_ms, delivered_ms, read_ms, confirmed_ms, not_right, proves, warning}`：对方收下了、已送达、已读、你确认了，平台给不了的是 `null`，`task show` 写 `delivery not confirmed`（`runner.md` R-227）。`confirmed_ms` 是你点了它的按钮、引用它回了话的时刻：证明你收到了，不算你说它对（打开看过只算已读）；点的是 `Not right`（`memory.md` N-87）的另记 `not_right`；`proves`、`warning` 见 C-219。

| 从 | 事件 | 到 |
|---|---|---|
| 没有 | `tell`，去重键没用过 | `queued` |
| `queued` | 轮到它：一个事务写 `epoch` = 本届届号、`tries + 1`，第一次还写 `first_try_ms` | `sending` |
| `queued` | 并进摘要；解除配对、那条待办已经答了或作废了 | `merged`；`dropped` |
| `queued` | 真试过至少 3 次，**而且**离 `first_try_ms` 满 24 小时；改投给别处（C-85） | `failed` |
| `sending` | 平台说成了 | `sent` |
| `sending` | 肯定没发出：没连上、429；对方明确不收（别的 4xx） | `queued`；`failed` |
| `sending` | 说不清：发完断开、60 秒没回（传文件 5 分钟）、5xx；重启后看到旧届号 | `unsure` |
| `unsure` | 查到、你回了它或点了它、你答收到了 | `sent` |
| `unsure` | 查实没有、你答再发、敲了再送一次（C-222）、要批准的和聊天的回答自动一次（C-86）；你答算了、改送别处 | `queued`；`dropped` |
| `failed` | 你在 C-85 那条待办上答再发，或敲了再送一次（`tries` 归零，`first_try_ms` 清空）；答不用了 | `queued`；`dropped` |
| 其他组合 | | 拒绝，记一条 |

- C-83 三步：事务一认领 → 网络 → 事务二写结果，`WHERE id = ? AND epoch = ? AND state = 'sending'`（成功的也收 `unsure`，回得晚也算数），0 行就什么都不改。启动时先把旧届的 `sending` 改成 `unsure` 再开始发；发送任务自己重启、一条 `sending` 超过 10 分钟，同样改。
- C-84 同一个地方按 `seq` 一条条发，`unsure` 不挡后面的。超长、带几个文件，建表时就拆成几行（最长多少问 `run::live` 那家的 `max_text`；它那时还没起来，就在认领以前补拆），去重键 `<键>#2`，所以只补缺的。传文件分几步的，最后一步才算发出。
- C-85 退避 5 秒、15 秒、1、5、15、30 分钟，之后每 30 分钟；`NotSent` 带着等多久的（429、适配器自己数着的限速，C-219）照它说的等，不算失败。连着失败 5 次：渠道标 `down` 冷却 30 分钟（记在内存里；这段时间新来的 `Ask Result Alert` 直接排给下一个目标，已经排着的照自己的退避接着试，发成一条就提前解除）；`Ask Result Alert` 改投 `[notify] to` 的下一个目标：一个事务里这条变 `failed`、那边新建一条（去重键 `<键>@<目标>`，旧的 `into_id` 写它），所以渠道恢复了不会再来一遍。没有下一个目标就留着接着试，并弹桌面通知；`Reply Note` 不改投。对方明确不收的（别的 4xx）不等 5 次，`Ask Result Alert` 当场照样改投；没有下一个目标的弹桌面通知，说好要送的结果另建一条 `question` 待办 `Could not send "<标题>" to Telegram: <原因>`（键 `outbox:<编号>`，选项 `resend` 再发、`drop` 不用了）。
- C-86 `unsure`：平台能查的自动查 0、1、5、15 分钟（Slack 找 `metadata`；Discord 几分钟内、飞书 1 小时内，带同一个编号重发会拿回原消息，不会变两条）；`find` 答 `Unsure`（问不到、过了对方认编号的时限）不是“查实没有”，不许因为它重发，四次都是这样就照查不了的办。查不了的（Telegram）：要批准的、和你聊天的回答重发一次，开头加 `(You may have seen this already)`；结果和文件建一条 `question` 待办 `Did you get this on Telegram? "<标题>"`（键 `outbox:<编号>`，选项 `got` 收到了、`resend` 再发、`drop` 算了），不发到同一个地方；普通消息只留标记。
- C-87 `delivery(rd, run) -> None | Waiting | Sent | Unsure | Failed`。说好要送的任务，状态照旧是 `done`：做没做完和送没送到是两件事（`verify.md` V-66、V-96）。还没到 `Sent`（顺着 `into_id` 看最后那条，C-223）、你也没确认、没说不用的，`task list` 的回复里这一行 `undelivered` 是真，命令行的 `STATUS` 照它写 `done, not delivered yet`（P15-C50），看板 `Done` 那一列的卡多同样半句，不另加状态；`task show` 那一行写着到了哪一步（`runner.md` R-227）。中途自己发过的，验收里另有 `delivered`（`verify.md` V-42）；发给你是任务结束以后的事，不在验收里等。
- C-88 发送由每个渠道一个小任务做，`channel::sweep` 只管合并、过期、清旧的：下面这句，和 C-82 的收件。过期两条都要满足：只看钟，合盖一个周末就判了过期。总停时给你本人的照常发（`ledger.md` L-81）；给群、给别人的留在 `queued`，放开以后接着发，停着的那段不算进过期。定下来的 30 天后清。
- C-131 `Notice.ways` 的每一个，有按钮的渠道和网页画成按钮，只画给你本人和有 `config` 的人；点了以他的身份发 `cmd`，请求编号 `press:<通知键>:<第几个>`（从 0 数），点两下只办一次。按钮的数据是 `w:<outbox 编号>:<第几个>`，点了由 `channel::press(tx, peer, 编号, 第几个)` 从那一行的 `body.ways` 里取命令；那一行已经清掉的回 `this button is too old; use the command in the message`。没按钮的不画，正文里有要敲的命令（`team.md` A-74）。
- C-126 **渠道从登记口来**（约定 8.2）。自带的也是这么登记的：`desktop`（本机通知）在 `builtin()` 里，聊天平台在 `agent_gateway::channels()` 里，`main_with` 把两份并起来。平台每家文件里有一个 `pub const READY: bool`，骨架放的是 `false`，做好那张卡才改成 `true`，`channels()` 只收 `true` 的：没做的那几家和没有一样，不会登记一个空壳；写了 `from = "outside"` 的不找登记口，照 17.3 等外面的程序连进来。起停在 `channel/run.rs`，`parts.rs` 的 `watches` 里两行，停机时 `stop` 一响就收手：`channel::send_all(core, stop)` 给配置里每张 `[channel.<名>]` 起一个发的小任务，`channel::receive_all(core, stop)` 起一个收的（`Channel::run`，和办它们的 `inbox::serve` 并着跑）。两行用同一个 `Arc<dyn Channel>`：先到的那行造，用 `run::keep` 放进 `run.rs` 里照数据目录和渠道名记的一张表，另一行用 `run::live` 拿现成的，工厂只叫一次。同一个文件里的 `run::health` 记着这家还收不收得到、发不发得出（`gateway.md` S-173）：收的两格由 `Inbox::heard` 写，发的两格由 `outbox::round` 写，别处只读。`desktop` 不用写这张表，总起一个发的，它不收。`channel::enabled(rd)` 答的是这个数据目录（`rd` 的库文件在哪就是哪）的那张表里，除了 `desktop` 还有没有别的。`task run --here` 只起发的（`runner.md` R-206）：任务的结果照样送到手机，手机发来的话留在平台那边，等平常那个 Gateway 来取。造的时候：`ChannelSpec.config` 是整张表去掉 `hear private from`，别的键由它自己查，写错的它回 `Err`。没写这张表的，工厂不叫，也不报。造不出来的报一条，别的照常：`channel "telegram" is off: unknown key "rights"`（权限用 `channel pair --allow` 给，悄悄去掉你会以为生效了）。这个程序没有、又没写 `from` 的报一条，别的照常：`channel "wechat" is not in this build; this build has: desktop, telegram; for a program of your own, write from = "outside"`。配置变了只重起变了的那一个。
- C-112 `channel::rebase(tx)`：从备份恢复后第一次开机，由 S 调（S-103），在收发的小任务起来以前。只动备份那一刻以前的行，时刻从 `ops:restore` 取，所以做几遍都一样：读取位置清掉，从现在收起（Telegram 那边自己记着，不动）；`inbound` 还是 `new` 的改 `ignored`；`outbox` 里 `queued` `sending` 的改 `dropped`；`tell` 一次 `events and messages between <备份时刻> and now were not replayed`，键 `restore:<备份时刻>`。理由：这些事多半办过了。

**为什么**：重发会收到两遍（https://github.com/openclaw/openclaw/issues/204338 ）；批准请求例外。**套用还是自己写**：约 380 行。

**怎么测**（`outbox.rs`、`crash_outbox.rs`；登记和起停在 `channel_run.rs`）：正常 `done_and_notice_same_commit`；出错 `timeout_is_unsure`；断电 三步的每个缝里断，`never_resent_blindly` 等；不许误伤 `queued_over_weekend_is_sent_on_wake` 等；随机事件对着上表跑。

### 14.1 收下了，不等于送到了 {#connect-14-1}

**做完是什么样**：对方只说收下了，就写收下了，不写送到了。没送成的只重送，一次模型都不叫。

**怎么做**

```rust
// channel/again.rs，都在调用者的事务里
pub fn again(tx: &mut Tx, run: &RunId, to: Option<&str>, by: &By) -> Result<Again, ApiError>;  // C-222；Again { to: String, what: Vec<String>, now: bool /* 本来就排着，只是提前试 */, gone: Vec<String> /* 文件已经清掉的 */ }
pub fn seen(tx: &mut Tx, channel: &str, msg_id: &str, read: bool, at_ms: u64) -> Result<(), DbError>;  // C-220
pub fn shut(tx: &mut Tx, channel: &str, place: &str, since_ms: Option<u64>) -> Result<(), DbError>;  // C-221；空 = 又通了
```

- C-219 **`sent` 的意思是对方收下了，不是送到了。** 这家最高能证明到哪一步，由 `ChannelCaps` 的 `delivered`、`read` 说，两样默认都是假。发成的那个事务照它写进回执的 `proves`：`read` 是真写 `read`，`delivered` 是真写 `delivered`，都是假写 `accepted`。写进回执，是因为以后这个渠道停用了、换了，旧记录照样说得清。没有回执写 `delivery not confirmed`，不许写成“没送到”，更不许写成“送到了”。

| | 最高证明到 | 凭什么 | 接口说成了、其实没人收到的 |
|---|---|---|---|
| Telegram | 收下了 | `sendMessage` 成功只回那条消息，没有已送达、已读（https://core.telegram.org/bots/api#sendmessage ） | 你把机器人屏蔽了：C-221 |
| 飞书 | 单聊到已读，群里只到收下了 | 事件 `im.message.message_read_v1`（https://open.feishu.cn/document/server-docs/im-v1/message/events/message_read ） | |
| 企业微信 | 收下了 | 发送接口的回答 | 回答里 `invaliduser invalidparty invalidtag unlicenseduser` 有一格不空，就是没人收到：我们一条只发给一处，当 `Refused`，原因照抄那一格。一个人一分钟超过 30 条、一小时超过 1000 条，多的被丢掉、接口照样说成了：适配器自己先数着，多的答 `NotSent`、写明等多久：和 429 一样照着等，不算失败（两样都是应用消息的文档写的，智能机器人那份没提，照严的办：https://developer.work.weixin.qq.com/document/path/90236 ） |
| Slack | 收下了 | `ok = true` | 同时带 `warning`（https://docs.slack.dev/apis/web-api/ ）：照收下了算，那几个字写进回执的 `warning`。`missing_charset`、`superfluous_charset` 说的是请求头，不写 |
| Discord | 收下了 | 回了那条消息 | |
| 用工具发的信 | 收下了 | 邮件服务说收下，是接手去投递（https://www.rfc-editor.org/rfc/rfc5321.txt ）；退信以后另来一封 | |
| 你自己的程序 | 它自己说的 | `channel about` 里的 `caps` | 它在 `receipt` 里写 `warning` |

- C-220 **送到了、已读，来得比发送晚。** 平台推来的变成 `Incoming{kind: "delivered" | "read"}`，`msg_id` 是我们发的那条；你自己的程序带同一个 `key` 再发一次 `channel sent`，`receipt` 里只写新知道的两格。处理它们的那个事务调 `channel::seen`：照消息编号找到 `outbox` 那一行，`delivered_ms`、`read_ms` 空着才填，已读的两格都填；行还是 `unsure` 的，跟着变 `sent`，那条待办作废。它们不算说话：不进会话、不回话、不开任务；群里的、找不到那条的记 `ignored`。已读不算你确认：看过不等于同意。停机时漏掉的不去补问：少一格信息，不影响送没送成。断电：和 `inbound` 那一行变 `done` 同一次提交，重来还是同一格。
- C-221 **那头把我们屏蔽了，先不往那里发。** Telegram 的 `my_chat_member` 说 `kicked`、`left`，变成 `Incoming{kind: "shut"}`；说回 `member`，变成 `open`（https://core.telegram.org/bots/api#update ）。发送回 403、话里有 `blocked by the user`、`kicked` 的也算一次 `shut`：停机超过 24 小时，那条更新就没了。
  - `channel::shut` 只写 `peers.shut_ms`，配对、权限、聊天都不动：手滑屏蔽了，放开就和原来一样。没配过对的不理。
  - 有值的地方，排着的行轮到时不去试，照“对方明确不收”办（C-85）：能改投的当场改投，不能的留一条待办、弹桌面通知。`err` 是 `the user blocked the bot`，群里是 `the bot was removed from the group`。`channel list` 写 `telegram: blocked since 14:02; unblock the bot to get messages here`。
  - 又通了的三种：来了 `open`；那个地方说了话；发成了一条。清掉它，以后的照常发。记下满 24 小时的，下一条照样试一次：`open` 可能来在停机的时候。屏蔽时没送成的，在待办上点再发，或者敲 `task resend`，都当场照试一次。还是 403 的重新记。断电：一个事务。
  - 理由：不认它，机器人被屏蔽以后每条结果都白试一次，`channel list` 还写着好好的。
- C-222 **`openagent task resend <编号> [--to <地方>]`：只重送，不重做**（命令是 `task resend`）。不叫模型、不开尝试、不动任务的状态，任务这一份的钱一分不变。
  - 送什么：这个任务最近一次结束时要送的那几条（`outbox` 里 `run` 是它、`kind = 'result'`、键以 `result:<任务>:<结束那条的 seq>` 开头），正文和交付物照原样抄，不重写。行已经清掉的（30 天）、本来就没往外送的，和 `on_ended` 用同一个函数现拼。交付物的文件已经清掉的不送，回答里写 `not sent, cleaned up on 2027-01-21: report.pdf`。
  - 送到哪：没写 `--to` 就是原来那个地方；写了的，只收配过对的地方、`desktop`，单写渠道名是你自己在那里的私聊。别的回 `bad_request`：`no such place: telegram:9; places: desktop, telegram`。
  - 没写 `--to`，几条里有没送成的，只送那几条；全都收下了，才整份再送一遍。写了 `--to` 的整份送。每一条看它现在是什么（顺着 `into_id` 到最后那条）。最后那条不只是它一个人的（摘要，或者对话里说给你听的那句）、还没收下、又没写 `--to` 的，照表办那整条；写了 `--to` 的、已经 `sent` 的，**那条一个字不动**，给这个任务单拼一条新的，只把它自己那一行的 `into_id` 改指新的：不然为了再要一份甲的结果，乙的就谁也收不到了。

| 现在是 | 送到原来那里 | 写了 `--to` 别处 |
|---|---|---|
| `queued` | 不建新的，`next_try_ms` 改成现在 | 这条 `failed`，新建一条，键 `<键>@<目标>` |
| `sending` | 两种都回 `conflict`：`it is being sent right now; look again in a minute` | |
| `unsure` | 这条变 `queued`，正文开头加 `(You may have seen this already)` | 这条 `dropped`，新建一条 |
| `failed` | 这条变 `queued`，次数归零 | 新建一条 |
| `sent` | 新建一条，键 `<键>@again<第几次>`；你说没收到，就再发 | 新建一条 |

  - 你要的就现在送：这几行 `body` 里写 `asked: true`，安静时段（C-91）不攒、也不并进摘要。
  - 新建的、换掉的都照 C-223 接上；键已经用过的，末尾加 `@again<第几次>`。它们那条“收到没有”“送不出去”的待办一起作废。都在一个事务里；命令编号去重，断线重发不会多一条。
  - 打印 `Sending again to telegram: the result, report.pdf v2. Nothing is redone.`；只是提前试的打印 `Still waiting to be sent to telegram; trying now.`。退出码 0，不等；到哪一步了看 `openagent task show <编号>`（`runner.md` R-227）。
  - 拒的：没结束的 `conflict`：`r12… has not finished; there is no result to send yet`；子任务 `bad_request`：`r13… is part of r12…; use: openagent task resend r12…`；对话里交的、一次都没往外送过（你最后那句是在网页、电脑上说的）、又没写 `--to`：`the result is in the chat that asked for it; to send it somewhere: openagent task resend r12… --to telegram`；要送的只有用工具发出去的（发信、传网盘、发帖）：`"send" did that with a tool; run only that step again: openagent task retry r12… --path send`，前面几步的结果都留着。
  - 会话替你发的：送到原来的地方、你自己的地方直接做；送给别人的变成一条待办（约定第 7 节）。级别、没标过的本机文件照旧在送出去那一刻查（C-127、C-181）。别人的聊天里只收他自己的任务，`--to` 只收他那个地方（C-162）。
  - 给模型的 `task` 工具多一个动作 `resend`，说明写 `Send the finished result again, or to another place. Redoes nothing, costs nothing. Use this when the user did not get it. retry is for work that failed.`。理由：你说一句“没收到，再发一次”，它要是去叫 `retry`，20 家公司就又查一遍、又花一遍钱。
- C-223 **一条换成另一条，只记一处。** 并进摘要（C-92）、改投（C-85）、再送一次（C-222）时，旧那行的 `into_id` 写新那行的编号，和建新行同一次提交。`delivery`（C-87）、`task::reach` 都顺着它走到最后一条，答的是那一条的状态。理由：不记，夜里并进摘要的结果就永远显示 `merged`，说不出摘要到底送出去没有。摘要自己的 `into_id` 只在整条摘要改投时写。

**为什么**：没设一个通用的“已送达”：查到的几家，没有一家告诉机器人“手机上显示了”，设了就只能猜。邮件的已读回执也不看：“MDNs cannot be relied upon as a guarantee that a message was or was not seen by the recipient.”（https://www.rfc-editor.org/rfc/rfc8098.txt ）。**现有代码**：没有。**套用还是自己写**：约 230 行。以后加一家渠道，只写 `ChannelCaps` 和它那几个事件，这一节不用改。

**怎么测**（`again.rs`、`crash_again.rs`；飞书、Slack、企业微信的在各自那张卡）：正常 `resend_moves_the_message_and_nothing_else`、`late_delivered_and_read_fill_only_empty_marks`；出错 `blocked_bot_is_known_before_sending`、`tool_sent_mail_is_not_resent_here`；断电 `cut_while_resending`；不许误伤 `unblocked_bot_works_as_before`、`your_own_resend_is_not_asked`。

## 15 什么时候打扰你 {#connect-15}

**做完是什么样**：该说的说一次，夜里攒着，没变化不响；手机上能批、能改、能收文件。

**怎么做**

```rust
// channel::*，在调用者的事务里
pub fn tell(tx: &mut Tx, n: Notice) -> Result<Vec<OutId>, DbError>;
pub fn on_ended(tx: &mut Tx, run: &RunId) -> Result<(), DbError>;  // R-19；只管最上层的任务（A-67）
pub fn sweep(tx: &mut Tx) -> Result<Option<u64>, DbError>;  // R-39
pub fn enabled(rd: &Reader) -> Result<bool, DbError>;  // channel::enabled，runner 的 R-100 问：有没有开着的渠道
pub fn pending(rd: &Reader) -> Result<bool, DbError>;  // 同一处问：有没有还没发出去的（排着的、正在发的、说不清发没发成的）
pub fn rebase(tx: &mut Tx) -> Result<(), DbError>;  // C-112
pub fn local(text: &str) -> bool;  // notify::local，不开库；没有桌面回假
pub fn command(os: &str, text: &str) -> Option<(String, Vec<String>, Vec<(String, String)>)>;  // notify::command：那个系统上起哪个程序、参数、环境变量；C-95
pub fn start(c: &(String, Vec<String>, Vec<(String, String)>)) -> bool;  // notify::start：起它、等它完，退出码 0 才答真；起不来、别的退出码都答假，不报错。`local` 就是拿 `std::env::consts::OS` 那份交给它
pub async fn progress(core: &Core, ch: &dyn Channel) -> Result<(), DbError>;  // notify::progress：那几条就地改的进度，C-96
pub async fn check(core: &Core, name: &str) -> Result<String, ApiError>;  // notify::check：`channel test`，C-113
pub struct Notice { pub key: String, pub kind: Kind /* Ask Result Alert Note Reply */, pub run: Option<RunId>, pub ask: Option<AskId>, pub to: Option<String>,
    pub text: String, pub artifacts: Vec<ArtifactId> /* 逐个发成文件 */, pub no_change: bool,
    pub ways: Vec<Press> /* C-131 */ }
pub struct Press { pub label: String, pub cmd: Cmd }
```

- C-89 发给谁：从前往后取第一个有的，**只发这一处**：写了 `to` 的（照流程开的任务，`on_ended` 按 `runs.flow`、`flow_version` 取那一版的 `deliver.to` 填进去，`deliver.files` 一起带上）→ 派活的地方 → `[notify.on]` 里这一类的（`result = ["telegram"]`）→ `[notify] to`，用 F-103 的 `choose` 挑并存下理由。任务的结果，`key` 是 `result:<任务>:<结束那条事件的 seq>`：同一个任务天天重开（`auto.md` W-124），每天那份都发得出去；同一次结束重来几遍还是一条。`key` 用过就不再发，30 天有效。只管最上层的任务（A-67）；规则开的听规则的 `tell`（W-52）；对话里交的（`runs.chat_session` 有值）结论不另发：它已经送进那个对话，由对话说给你听（R-103、C-138），没人打开的照 `team.md` A-26 提醒；**交付物照发**：那个对话里你最后那句是从手机上说的，就在这个事务里逐个发到那个地方（C-96，`kind` 也是 `result`，`run` 是这个任务），不靠对话记得发。
- C-90 `no_change = true`（`submit` 交的就是没变化）：不建行，只记事件。
- C-91 `[notify] quiet = "22:00-08:00"`：`Result Alert Note` 攒到结束合成一条；`Reply`（你刚说了话，它在答）照发；`Ask` 也攒着，除非它在那之前就到期。
- C-92 同一个地方 10 秒内 3 条以上的文字并成一条，最多等 20 秒；`Ask`、文件不并。摘要最多 20 行，再多写 `and 14 more: openagent task list`。合并是一个事务：旧的 `merged`、`into_id` 写新那条，新的建出来。
- C-94 凭证确认只在能向本人完整展示安全请求的可信界面办理，普通聊天转述、代答和 C-116 的简短回复不能批准。无法安全展示时只提示回到可信界面。普通批准：选项从那条待办的 `options` 读，`Notice` 里不另带。有按钮的，每个选项一个，数据是 `a:<待办>:<选项>:<gen>`（≤64 字节，放不下的 `<选项>` 写成 `#<第几个>`，从 0 数）；没按钮的写 `Reply: yes 4F2 / no 4F2`，`yes`、`no` 都对不上选项的就把名字列出来（`Reply: retry 4F2 / drop 4F2`）：码是待办编号去掉 `q` 的前 3 位，写成大写；开着的里面有重的就加长到不重为止。认的时候不分大小写，按开头比，对上一条以上回 `Which one?` 那句，一条都没有回 `no open question has the code 4F2`。发的和认的用同一对函数 `ask_code`、`by_code`，写在 `channel/inbox.rs`。答过的回 `already answered: once, by you from telegram at 14:02`（别人答的写他的名字），过期的回待办现在的状态。`reject` 的按钮写 `no`。`forever`、付款，和 `ledger.md` L-140 说的那几种命令要点两步；付款点的是“这条流程”的，第二步写 `Tap again to let this flow pay up to $12.00 each time to pricedata.example.`，管的是每一次，不是总共。对象、金额一定写全（认不出金额的写 `act.md` P-104 那一句），正文放不下附成文件。付款首点只发确认提示，不落批准。重开后须能核回同一待办、当前按钮代、本人权限与同版必审票（V-18），才认本人第二点。确认状态无法核回就重发提示再等确认。已经确认而回执未定，按 L-65 查单，不盲重付。
- C-116 **打字也能答**。回复那条待办：`yes`、`no`、`no <理由>`、`edit <新内容>`，或者直接打选项的名字（`once`、`do`、`retry`……，后面也能带码）。`yes` 就是 `once` 或 `do`，`no` 就是 `reject` 或 `drop`；选项里本来就叫 `yes`、`no` 的照字面；这几样都没有的，回 `Answer with one of: retry, drop`，待办不动；理由进 `Answer.note`，模型看得到。没有回复哪一条的，整句正好是 `once` `yes` `no`（不分大小写）、或以 `edit ` 开头，而且这个地方只有一条开着、**我们在这里发的最后一条就是它**，也算（中间又聊过别的，`yes` 多半是在答那句：照平常说话办，回话末尾加一行 `To approve, reply to that message or send: yes 4F2`）；开着几条就回 `Which one? Reply to its message, or use its code: yes 4F2`，别的都当平常说话：一句闲聊不能算批准。点 `no` 马上算拒绝，不追问。要填几个值的（流程里 `human` 步骤的 `form`，`ledger.md` L-125），正文把每个字段和能填什么列出来，回一行 `budget=500 mail=yes` 就算答，中间用空格或换行隔开，值里有空格的加引号；字变成值用 L-125 同一个函数，填错照它的话回，缺了必填的回 `still needed: mail`。外部服务问你的（L-126）照旧只在电脑上答。
- C-117 **在手机上改了再发**。点 `edit`，机器人回 `Reply to this message with the new text.`；你回的那段（或 `edit <新内容>`）换掉正文那个参数，重给一份预览和新按钮，再点一次才发（免得打错字就发走），答的是 `edit`，`value` 是改过的整份参数。改过的先存在新那条 `outbox` 行里，重启不丢；旧那条的按钮回 `this text was changed; use the newer message`。正文是哪个参数：连接文件的 `text`，没写就取 `text body message content` 里第一个有的；都没有就回 `there is no text to edit here; edit it on your computer: openagent ask show <编号>`。命令待办没有正文可换：点 `edit` 回 `What should change? Your words go to the chat that asked, and it will ask you again.`，你回的那句照 `drop` 带话办（`ledger.md` L-114）。
- C-118 `Open` 按钮只有设了 `[gateway] public_url` 才有，打开控制台里的那一条；没有就在末尾写一行 `On your computer: openagent ask show <编号>`。带 `private` 标记的正文在你配对过的私聊里照样显示。不想的，在 `[channel.<名字>]` 写 `private = "hide"`：只显示标题和收件人，加 `The text is private. Read it on your computer: openagent ask show <编号>`。
- C-95 桌面通知是 `notify::local(text)`，渠道、断网（R-97）、救援（S-72）都用它：macOS `osascript`，Linux `notify-send`，Windows PowerShell。前两个文字走参数，不拼进脚本，排在一个单独的 `--` 后面（2026-12-24 在 macOS 上试过：不加，标题以 `-` 开头就报 `illegal option`，通知没了）；PowerShell 的文字放进子进程的环境变量 `OA_NOTICE`，脚本里读它、转义以后再放进通知，**不跟在 `-Command` 后面**：那里的字[都会当成命令执行](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe?view=powershell-5.1)，而标题来自任务和外面的内容。命令不在就当没有。
- C-96 从手机派的任务，那里发**一条**进度并就地改，最快 15 秒一次：第几步、花了多少、在等什么；它不进待发表，由那个渠道发的小任务醒来时顺手改（`notify::progress`）。做完：结论一条，第一段就是 `verify::outcome(rd, run)` 的 `headline`，`also` 不空时下一行是 `Also done: …`（`verify.md` V-68，和 `task show` 是同一句）；交付物逐个发成文件，超过上限的写文件名和电脑上的路径。控制台能看全过程。手机上直接聊的也有：一轮超过 15 秒，发一条，写正在做什么（最后一个工具的 `summary`）和花了多少，照样就地改，答完改成 `Took 1 min 10 s, $0.04.`；改不了已发消息的渠道只在开头发一句 `Working on it.`。
- C-113 `openagent channel test <名字>`（还没人配对的，只报 `connected as <机器人名>; nobody is paired yet`）：先打一行收的那半（`can receive: yes, checked 12 s ago`，或 `gateway.md` S-173 那句坏话），再发一条 `openagent check`，等回执最多 30 秒，照实说到了哪一步：`delivered`、`sent; this channel does not report delivery`，或 `not sent after 30 s: <原因>`。

**套用还是自己写**：约 340 行；`notify-rust` 多 41 个依赖。

**怎么测**（`notify.rs`、`handoff.rs`）：正常 `phone_web_phone`；出错 `late_button_shows_result` 等；断电 `cut_while_merging`；不许误伤 `reply_in_quiet_hours_sent` 等。

## 16 Telegram {#connect-16}

**做完是什么样**：填一个令牌就能用。

**怎么做**

- C-97 配置里只要一项 `token = { secret = "telegram" }`，你是谁靠配对认（C-72）。可省的只有 `api`（默认 `https://api.telegram.org`；自己架了 Bot API 服务的填它），测试也靠它指到假服务。代码在 `agent-gateway/src/channel/telegram.rs`。只用八个方法：`getMe getUpdates sendMessage editMessageText sendDocument getFile answerCallbackQuery setMyCommands`。网址里带令牌，错误文字先去掉网址。
- C-98 长轮询 50 秒，`allowed_updates` 写明四种：`message edited_message callback_query my_chat_member`（最后一种归 C-221）。用更大的 `offset` 去取就是确认（https://core.telegram.org/bots/api ），照 C-78 先提交再取。上一条超过 7 天就不带 `offset`：编号会重新随机。它只留 24 小时，停机更久就说 `messages sent before <时刻> may be lost`。**取不成**（连不上、超时、5xx、解析不了）照 1、2、4 秒……最多 60 秒再取，连着 5 分钟取不成告诉你一次，好了再说一次，发照常（`gateway.md` S-173）；401、404 是令牌不对，不再取，当场说 `Telegram rejected the bot token; put in a new one: openagent secret set telegram`。409 照 C-99，也算没取成。`edited_message` 当改过的收（C-140）；撤回它不告诉我们。
- C-99 409 = 另一个程序在用同一个机器人：停 60 秒再试，提示一次 `another program is reading this bot`。
- C-100 4096 字一条，按段切；用 HTML 格式，回 400 就去掉格式再发。收文件 ≤20 MB，发 ≤50 MB，同一个聊天一秒一条。没有已送达、已读：最高只证明到收下了（C-219）。

**为什么**：现成的库自带派发框架，和两张表冲突。**套用还是自己写**：约 300 行。**怎么测**（`channel_telegram.rs`、`channel_contract.rs`）：正常 `offset_after_commit`、`photo_with_caption_is_one_message`、`topic_goes_out_and_back`；出错 `conflict_409_waits`、`token_not_in_errors`；断电见第 13、14 节；不许误伤 `bad_html_still_delivered`。

## 17 聊天平台：同一种写法 {#connect-17}

**做完是什么样**：Telegram 能点按钮批准，不用公网地址；别的平台写个小程序连上 Gateway 就能用，不用重编。

**哪些必做**：过批 4 的门要两样，Telegram（第 16 节）和你自己的程序当渠道（17.3）。飞书、企业微信、Slack、Discord 和它们共用的长连接是可选的卡（`optional`），不挡门，先做哪家看你在用哪家；做了就是同一个 `Channel`、同一套 `run_channel_suite`、同一个包，用起来和 Telegram 一样。理由：聊天平台只是用来证明离开电脑也能派活、点头、收结果，证明一家就够；写法只有一种，补一家不用改别处。

### 17.1 每家共用的 {#connect-17-1}

**怎么做**

- C-141 **适配器只管翻译**。Telegram 和四家可选的都在 `agent-gateway/src/channel/`，一家一个文件，都实现约定第 8 节的 `Channel`：平台的格式换成 `Incoming`，`Outgoing` 换成平台的格式，别的一概不碰：从 `agent_runner` 里只用得到这几个名字，`Button Channel ChannelCaps ChannelError ChannelFactory ChannelSpec DbError Extra FileRef Found Gap HookReply HookReq Inbox Incoming OutFile Outgoing Peer Quoted Receipt SendError View` 和 `pair::at`，引整个模块、引 `*` 也不行，测试逐个文件查（只禁 `Tx`、`tell` 几个，换个函数照样能替你点头）。认人、去重、合并、引用、改撤、批准、待发、断电，都是第 12 到 15 节那一份代码。平台缺哪样由 `ChannelCaps` 说，共用的那一半替它退一步：没有按钮的回文字，改不了已发消息的另发一条。
  - 适配器和收发件的账分在两个包：适配器要长连接、加解密，把运行器嵌进自己程序的人用不着；收件表、待发表要和任务的状态同一次提交，只能在运行器里。

| | 按钮 | 改已发的 | 停机期间的补得回来 | 说不清时查得到 | 你改、你撤它知道 | 一条最长 |
|---|---|---|---|---|---|---|
| Telegram | 有 | 能 | 24 小时内 | 不能 | 改 | 4096 字 |
| 飞书 | 卡片 | 能 | 能 | 1 小时内 | 撤 | 文本 150 KB，卡片 30 KB |
| 企业微信 | 模板卡片 | 点了以后 5 秒内 | 不能 | 不能 | 都不知道 | 20480 字节 |
| Slack | Block Kit | 能 | 能 | 能 | 都知道 | 4000 字 |
| Discord | 消息组件 | 能 | 能 | 几分钟内 | 都知道 | 2000 字 |

- C-161 **我们发的消息，不让平台替谁去开里面的网址。** 平台为了出链接预览，会由它的服务器去打开那个网址，你没点，网址里带的字就已经到了对方手上。所以每一条都关掉预览，没有开关：Telegram 的 `sendMessage`、`editMessageText` 带 `"link_preview_options": {"is_disabled": true}`（https://core.telegram.org/bots/api ）；Slack 的 `chat.postMessage`、`chat.update` 带 `"unfurl_links": false, "unfurl_media": false`（https://docs.slack.dev/messaging/unfurling-links-in-messages ）；Discord 发和改都带 `"flags": 4`（`SUPPRESS_EMBEDS`，https://docs.discord.com/developers/resources/message.md ）。飞书、企业微信的文档里没查到说法，**要真机看一眼**：发一条带自己网址的消息，看自己的服务器有没有收到平台来的请求；收到了、又没有键能关的，那一家就把没去过的主机（`act.md` P-52）写成点不开的样子 `https://evil[.]test/…`，`channel list` 写一句 `links to new sites are sent as plain text here`。网址照样在消息里，你点得开。
  - 理由：读到的内容让它在回话里放一个 `https://evil.test/?d=<你的数据>`；发给你自己不用问（`act.md` P-60），预览就把数据送出去了。
```rust
// agent-gateway/src/channel/socket.rs。四家各写一份 Wire；只在这个包里用，不是登记口
#[async_trait] pub trait Wire: Send + Sync {
    async fn dial(&self) -> Result<Dial, Broken>;        // 每次连以前都叫。Dial { url, headers }；Broken { Retry(String), Key(String) /* 令牌不对，不再试 */, Denied(String) /* 不给取 */ }
    async fn read(&self, f: Frame, line: &Line) -> Got;  // Got { msgs, ack: Option<Frame> /* 存好了才发 */, beat: Option<(Duration, Frame)> /* 从现在起多久发一次什么 */, alive: bool /* 是心跳的回音 */, next: Next /* Stay | Swap 先连新的再关旧的 | Drop(Broken) */ }
    fn closed(&self, code: u16, why: &str) -> Broken;
    async fn history(&self, gap: &Gap) -> Result<Option<Vec<Incoming>>, Broken>;  // 一直取到头；没有历史接口的答 None
}
pub enum Frame { Text(String), Binary(Vec<u8>), Ping /* 长连接自己的 ping，对方的 pong 算回音 */ }
impl Line { pub async fn say(&self, f: Frame) -> Result<(), SendError>; }         // 从这条线往外发；断着的答 NotSent
pub struct Opts { pub clock: Arc<dyn Clock>, pub dice: Arc<dyn Fn() -> f64 + Send + Sync> /* 0 到 1 */, pub proxy: Option<Upstream> }
pub async fn keep(w: Arc<dyn Wire>, line: Arc<Line>, inbox: Inbox, o: Opts, stop: CancelToken) -> Result<(), ChannelError>;
// agent-gateway/src/channel/mod.rs：`channel add`、还没人配对时的 `channel test` 都问它
pub struct Guide { pub name: &'static str, pub text: &'static str /* 各家的 GUIDE */, pub keys: &'static [Key],
    pub probe: fn(ChannelSpec) -> BoxFuture<'static, Result<String /* 机器人叫什么 */, String /* 哪一把不对、在哪一页改 */>> }
pub struct Key { pub name: &'static str /* 配置里的键 */, pub ask: &'static str, pub head: &'static str /* 开头该是什么；空 = 不看 */, pub secret: bool }
pub fn guides() -> Vec<&'static Guide>;  // 只有 READY 的
```

- C-142 **长连接一份代码** `channel/socket.rs`（飞书、企业微信、Slack、Discord 都是电脑主动连出去的长连接）：
  - 连：走代理（`base.md` B-293），10 秒连不上算失败；一帧最多 16 MiB。
  - 活着没有：按平台的心跳发；两个心跳没有回音就当断了，不等系统报错。
  - 重连：1、2、4 秒……各加减最多 20%，封顶 60 秒；连着 5 分钟连不上，收的那半算坏了，告诉你一次；发照常，不进 C-85 的冷却（`gateway.md` S-173）。令牌不对的不重试，当场说。
  - **先存好，再回“收到”**：一帧来了先 `inbox.put`，提交了才回。飞书、Slack、Discord 要 3 秒内回，存一次平常几毫秒；2.5 秒还没存完就不回，让平台重推，重的由去重键挡住。
- C-101 **停机期间的补回来**：重新连上以后，对配过对的每个地方，用平台的历史接口从上次的位置取起。位置就是最后那条的 `mark`，`put` 在同一个事务里按地方记进 `cursors`（`stream` 是地方），`gaps` 交出来；线程各算一个地方。补完以前，这个地方实时来的话先攒在内存里、不回“收到”，按钮照常当场存；取齐了一起按平台写的时刻排好，一次 `put`。断在中间，位置没动，重开再取一遍，攒着的那几句历史里也有。平台明确不给取的，照 C-98 说一句，这个地方接着收；别的取不成，照重连的间隔再取。接口：飞书 `GET /open-apis/im/v1/messages`、Slack `conversations.history`、Discord `GET /channels/<编号>/messages?after=`（https://docs.discord.com/developers/resources/message ）。企业微信没有历史接口，照 C-98 说 `messages sent before <时刻> may be lost`。
- C-102 **按钮**：点了变成一条 `kind = button` 的 `Incoming`，数据原样是我们给的（C-94），后面全是一套；答完由共用的那一半（`inbox.rs`）从那条待发表的回执里取消息编号，调 `Channel::edit` 把按钮换成 `already answered: …` 那句；改不了的另发一句。
- C-103 同一个应用别在两台电脑上开：有几条长连接时，一条消息只给其中一条。飞书写的是“只有其中随机一个客户端会收到消息”（https://open.feishu.cn/document/server-docs/event-subscription-guide/event-subscription-configure-/request-url-configuration-case ），Slack 写的是 “each payload may be sent to _any_ of the connections”（https://docs.slack.dev/apis/events-api/using-socket-mode ）。`channel add` 时打印 `Run this app on one computer only, or messages will be split between them.`。
- C-146 `openagent channel add <名字>`，每家一个样（命令归 P15-C39，先管 Telegram 和 `--outside`；别家的那段说明随各自的卡）：打印去哪建应用、勾哪几项（每个适配器自带一段 `GUIDE`；Slack 是一条点开就填好的网址）。这个程序里没有的，回 C-126 那句 `is not in this build`，什么都不问→ 问要的几把密钥（段里已经写着的 `api` `domain` `url` 照用）→ 真连一次，看是哪个机器人 → 通了才存进密钥库、写上 `[channel.<名字>]` → `Now send your bot a message; it will answer with a pairing code.`。密钥填错的，说是哪一把、在哪一页找，什么都不写。这时还没人配对，没有人可发，所以不试发。
- C-106 每家过同一套契约 `run_channel_suite(名字, 造一个的函数)`（`agent-runner/src/testkit/channel_suite.rs`；`channel_contract.rs` 先拿故意做坏的假渠道证明它抓得住）：重复、乱序、断开续上、落盘后才确认、发出和送达分开、超长拆开、429、令牌失效、撤配对、链接预览关着（假平台照真的那样：没带关预览的键，它就自己去开消息里的网址；发一次、改一次，那个网址一次都没被打开，C-161）、发到一半断电、两个线程不串（`threads` 是真的才跑）、图带一句话。Telegram 和 17.3 的小程序必过；可选的四家各一张卡，做了就要过。

```rust
// agent-runner/src/testkit/channel_suite.rs
#[async_trait] pub trait Platform: Send + Sync {           // 平台那一头：每家的假平台各实现一份
    async fn say(&self, m: Said);                          // 那边来一条：谁、哪个群、哪个线程、什么话、带不带图、编号几；同一个编号再来一次就是重推
    async fn next(&self, what: Act);                       // 下一次发：Fine | CutAfter（收下就断）| Later(秒)（429）| BadToken
    async fn line(&self, up: bool);                        // 断开、接上；断着时来的攒着
    async fn sent(&self) -> Vec<Sent>;                     // 平台自己的账：发到哪、哪个线程、正文、文件、是新发的还是改的
    async fn opened(&self) -> u32;                         // 它替谁去开过几次消息里的网址
}
pub async fn run_channel_suite<F, Fut>(name: &str, make: F) -> Result<Vec<String>, String>   // 答跳过了哪几条；没过的是 `channel <名>: <哪一条>: <看见了什么>`
    where F: Fn() -> Fut, Fut: Future<Output = (ChannelFactory, Arc<dyn Platform>)>;
pub struct FakeChannel { /* 内存里的渠道，连它的平台：`caps` 随你设，每次 `send` 答什么排好队，也能停在半路；收到的都记着 */ }
```

### 17.2 各家自己的 {#connect-17-2}

**怎么做**

- C-143 飞书（`feishu.rs`，键 `app_id app_secret`）：要企业自建应用，开机器人；订阅 `im.message.receive_v1`、`im.message.recalled_v1`、`im.message.message_read_v1`（单聊的已读，C-220；`ChannelCaps.read` 因此是真），回调 `card.action.trigger`，方式都选长连接（https://open.feishu.cn/document/event-subscription-guide/callback-subscription/callback-overview ）。先 `POST /callback/ws/endpoint` 换连接地址，帧是 protobuf：两个结构、九个字段，自己写编解码约 70 行，拆成几包的拼起来（对着官方 Go 包的写法和它编出来的字节测：https://github.com/larksuite/oapi-sdk-go/tree/v3_main/ws ）。发送带 `uuid`，由去重键算：“持有相同 uuid 的请求，在 1 小时内至多成功发送一条消息”（https://open.feishu.cn/document/server-docs/im-v1/message/create ），所以说不清的，1 小时内带同一个 `uuid` 再发一次就知道了（写在 `find` 里；离 `Outgoing.first_ms` 满 1 小时的不发，答 `Unsure`）。给同一个人一秒最多 5 条。国际版写 `domain = "https://open.larksuite.com"`。
- C-144 企业微信（`wecom.rs`，键 `bot_id secret`）：智能机器人，接口方式选长连接，填 Bot ID 和 Secret。连 `wss://openws.work.weixin.qq.com`，帧是 JSON：`aibot_subscribe` 登录、`ping`、`aibot_msg_callback`、`aibot_event_callback` 收，`aibot_send_msg` 发，`aibot_respond_update_msg` 改卡片（https://github.com/WecomTeam/aibot-node-sdk ）。回答里说有人收不到的、发得太密的，照 C-219。文件是加密的：AES-256-CBC，每条消息带自己的钥匙，补位按 32 字节去；用程序里已经有的 `aws-lc-rs` 解。**发文件**：长连接能不能传素材没核实过，照不能写：`ChannelCaps.files` 是假，带文件的那条改发文件名、大小和电脑上的路径，算发成了（和 Telegram 超过 50 MB 的一样）。私有部署的写 `url`。没有历史接口：接上时离 `Inbox::since` 满 10 分钟的，才说那句 `may be lost`。
- C-105 Slack（`slack.rs`，键 `app_token bot_token`，可省的 `api`，默认 `https://slack.com/api`）：必须是你自己工作区的内部应用，要两把：`xapp-` 开头的开长连接（Socket Mode），`xoxb-` 开头的收发。`channel add slack` 打印一条 `https://api.slack.com/apps?new_app=1&manifest_json=…`，点开权限和事件都勾好了（https://docs.slack.dev/app-manifests/configuring-apps-with-app-manifests ）。`chat.postMessage` 的 `metadata` 带我们的编号，查有没有发成就找它；一条拆到 4000 字（它建议的，过 40000 会被截掉：https://docs.slack.dev/reference/methods/chat.postMessage ）；一个频道一秒一条，回 429 照 `Retry-After` 等。`ok = true` 又带 `warning` 的照 C-219。
- C-104 Discord（`discord.rs`，键 `token`，可省的 `api`，默认 `https://discord.com/api/v10`）：开发者页要打开 `MESSAGE_CONTENT`，不然正文是空的；断了先 `Resume`，不行再 `Identify`；发送带 `nonce`（≤25 字，由去重键算）和 `enforce_nonce`，说不清的在 `find` 里带同一个再发；离 `Outgoing.first_ms` 满 2 分钟的不发，答 `Unsure`：它只认“几分钟内”的；一个文件 20 MiB（https://docs.discord.com/developers/reference#uploading-files ），对方回“文件太大”的也改发摘要加路径，不当失败重试。

### 17.3 别的平台连进来 {#connect-17-3}

**怎么做**

- C-145 **你自己的程序当渠道**：`openagent channel add line --outside` 写上 `[channel.line] from = "outside"`，打印一把只管这个渠道的令牌，后面跟一句 `What this program passes on counts as your own words, including yes to approvals.`。你的程序连 Gateway 的本地接口，只用四条命令，什么语言都行：

| 命令 | 做什么 |
|---|---|
| `channel about {name, caps}` | 连上先说自己会什么，没写的当不会 |
| `channel put {name, messages, after}` | 收到的，一条就是 `Incoming`。**答了 `ok` 就是存好了**，这时再回平台“收到” |
| `channel take {name, wait_s}` | 有要发的就给，最多等 30 秒；一个地方一次给一条，带 `key` |
| `channel sent {name, key, …}` | 发得怎么样：`receipt`；明确没发出去 `not_sent`、`retry_ms`；对方不收 `refused`。以后知道送到了、对方读了，带同一个 `key` 再说一次（C-220） |

  - 令牌由 `auth.rs` 的 `channel_token(dir, name)` 发：直接写 `logins.json`（拿着文件锁，先写临时文件再改名）；Gateway 比令牌前看一眼它的修改时间，变了就重读，所以 Gateway 开没开都发得出。带这把令牌来的，`auth.rs` 只放行这四条（`name` 要对）和下面两条附件的路，把信封的 `by` 换成 `user:channel:<名>`；`outside.rs` 只认它，别的来源 `denied`。
  - 附件走 `POST /v1/files?for=channel&name=<文件名>`（`auth.rs` 认出是渠道的令牌，正文直接交给 `outside::keep`，回 `{id, size}`；存在 `work/channel/<名>/`，留 7 天，`put` 的 `files` 里写这个 `id`）和 `GET /v1/artifacts/<编号>`（只给 `take` 交给过它的）。取走 60 秒没回结果的算说不清（C-86）。10 分钟没来取的，`channel list` 写 `line has not connected since 14:02`。
  - `agent-runner/src/channel/outside.rs` 把它包成一个 `Channel`，后面和自带的是同一份代码。`clients/js/openagent.js` 把四条命令包成一个函数 `channel(name, {onSend})`。
  - 只会往网址上推的平台，也可以用 Rust 写一个（C-125）。
- C-183 **渠道小程序跟着包走**：包里写 `[serve.line]`、`when = "always"`、`channel = "line"`（`base.md` B-301）。第一次启用时等于替你敲了 `channel add line --outside`，问你的那一行是 `connects a chat app: line. What it passes on counts as your own words, including yes to approvals; to let it only chat and start tasks: openagent channel pair <address> --allow task`（`base.md` B-298 的 `serve:line`；没点头，这个小程序就不起）；Gateway 开着就替你起，把只管这个渠道的令牌放进它的 `OPENAGENT_TOKEN`、地址放进 `OPENAGENT_URL`。令牌每次起都换一把（`Serves::sync` 收的 `GatewayAt` 带着 `channel_token`，起以前叫一次；P15-B51 接好，正文归 P15-C39），旧的当场作废，不落在包能读到的文件里。四条命令、配对、60 秒没回算说不清，都不变。停用包：小程序停，令牌作废，排着的消息留着；卸掉包，配对也撤光（同 `channel unpair line --all`）。它写在自己的状态里，不往你的 `config.toml` 加一段。已经有一个你自己加的 `line`：不起，说 `channel "line" is already yours; the one in pack p was not started`。断电：令牌先存进 `logins.json` 再起程序，断在中间就是多一把没人用的，下次起时换掉。理由：渠道小程序也该跟着包装、跟着卸，不用你另开一个终端看着，也不用手抄令牌。那句话说重，是因为谁在说话全凭它填：它看得到待办的码，自己送一句 `yes 4F2` 就替你批了。渠道天生要被信任，不另设限制，只让你点头以前知道交出去的是什么。

**为什么**：几家放进同一个包、同一种写法，是你定的：一家在里一家在外，断电、重发、批准就会各有各的样子。Rust 里这样做有先例，ZeroClaw 的 Telegram、飞书、企业微信、Slack、Discord 都是自己写的（https://github.com/zeroclaw-labs/zeroclaw/tree/master/crates/zeroclaw-channels/src ）。没选各家官方的 Node 包：你要多装 Node，每家多一个进程，而且它们一收到就回“收到”，等不到我们存好。没选轮询：没有按钮，改过、撤回的看不到。**套用还是自己写**：长连接用 `tokio-tungstenite`（MIT，只开 `handshake`，加密用程序里已有的 `rustls`），解文件用已有的 `aws-lc-rs`；公共部分约 230 行，飞书约 380 行，企业微信约 320 行，Slack 约 260 行，Discord 约 340 行，外面的程序约 200 行。

**怎么测**（`agent-gateway/tests/channel_*.rs`，每家对着自己的假平台，不连外网；`channel_outside.rs` 用一个 Python 小脚本）：正常 `script_channel_passes_the_channel_suite`、`card_button_approves`（可选的卡）；出错 `wrong_key_says_where_to_look`、`silent_connection_is_noticed`（可选的卡）；断电 `not_stored_is_not_confirmed`、`same_uuid_is_sent_once`；不许误伤 `other_channels_keep_running`、`typed_yes_still_works_on_slack`。

## 18 留口：别人来调我们、A2A、语音和画布、WhatsApp {#connect-18}

**做完是什么样**：没有卡，以后加时不用改别处。

| 口子 | 留在哪 | 以后加多少 |
|---|---|---|
| 我们当 MCP 服务、ACP agent（整个 Gateway 给别人用；只给外部 agent 一场会话用的已经有了，C-149） | `openagent mcp gateway`（`cmd/mcp.rs`）：`run status answer result` 四个工具，翻译成 `Control` 的命令；`openagent acp` 同样 | 250、300 行 |
| A2A | 收：`agent-gateway` 多一条路由；发：`speak = "a2a"` | 各 400 行；用不用现成的库到时再比 |
| 语音 | 附件加 `Media::{transcribe, speak}`；`ChannelCaps.voice` 先都是否 | 每个渠道 60 行 |
| 画布 | 展示协议 `Outgoing.view`，C-153 | 每个渠道 80 行 |
| 钉钉、WhatsApp、邮件当渠道 | 要不重编的，照 17.3 写一个小程序；要收进程序里的，照自带那几家的样子加一个文件 | 脚本 100 到 200 行；Rust 300 行上下 |

- C-107 守住：功能只经 `Cmd`；`task get` 一次取全编号、状态、花费、结果；`ExecCaps`、`ChannelCaps` 每一项默认“不支持”，以后加的也是，实现了才写真。用例 `shell_maps_four_tools`：测试壳把四个工具接到 `Control` 上。
- C-153 **展示协议：会画的画出来，不会画的收到文件。** `Outgoing.view = {kind, artifact}` 只有四种 `kind`，交给渠道那一刻照交付物的类型算（只有会画的才算，1.5 里就是 `outside.rs`）：网页 `html`、CSV `table`（第一行是列名）、图片 `image`、差异 `diff`；别的不填。`ChannelCaps.view` 是假的（默认），`view` 空着，照旧发正文和文件；是真的，`view` 和文件一起给，渠道自己取那个交付物来画（外面的程序走 `GET /v1/artifacts/<编号>`），画不了这一种就发文件。以后多一种 `kind`，老的渠道不认识，照样发文件。语音一样：`ChannelCaps.voice` 是假的，一律发文字。1.5 自带的渠道都写假。断电：只看那一行带的交付物，重发算出来的是同一个。理由：口子留了没人走过，以后真做的人才会发现退路不通；所以由一个小脚本先走一遍。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 会写的断在半路不重发（C-16、C-34） | 做两遍 | 其实没做成的要等一次查 | 开 | 写 `idem` 或 `lookup`；`action resolve` | `unsent_write_may_retry` |
| 一次调用 300 秒（C-15） | 挂死 | 很慢的工具 | 开 | 有进度就延长；`timeout_ms` | `progress_not_cut` |
| 凭证只发给写明的主机（C-5） | 钥匙外泄 | 一个接口分几个域名 | 开 | `[http] hosts` | `cross_host_download_works` |
| 命令行的值不许 `-` 开头（C-31） | 塞进选项 | 负数、横线开头的文字 | 开 | `--x={{…}}` 或前面加 `--` | `dash_after_double_dash_ok` |
| 会话加的连接在隔离里起、钥匙要对得上主机、碰过私人内容以后连新主机先问（C-123） | 借加连接跑到隔离外、骗走钥匙、把读到的发走 | 隔离里起不来的服务；没写 `hosts` 的老钥匙；读过信以后让它接一个新接口 | 只管会话自己写的 | 填一次表单；点一次待办；自己敲一次 `openagent connect add <名字>` | `add_github_from_chat_needs_no_click` |
| 本机进程默认不在项目目录里起，在项目里起的都进隔离（C-124） | 仓库、会话换掉你的服务 | git、文件类的服务；要用 docker 的 | 开 | `cwd = "project"`；还要出隔离的加 `env = "local"` | `git_server_from_old_config_still_sees_the_project`、`trusted_project_runs_outside_the_sandbox` |
| 外部 agent 一次只给剩下的一半，花到了停一下再接（C-234） | 一步花光整件活的钱 | 想让它一口气干到底 | 只在有上限时 | 步骤写 `usd`；把上限写大；`task_usd = "none"` | `others_still_start_next_to_it` |
| 登录网址不是 `https` 不自动打开（C-22） | 借登录网址跑命令 | 公司内网的 `http` 登录页 | 开 | 自己点打印出来的网址 | `local_http_sign_in_page_opens` |
| 反问最多 5 轮、20 个字段、8 KB（C-120） | 没完没了地问 | 很长的表单 | 开 | 去它的网页 | `plain_servers_see_no_difference` |
| 信的标题、收件人里不许换行（C-226） | 读来的一段话填进标题，多抄送一个人 | 标题本来就写了两行的 | 开 | 去掉换行；正文里随便换 | `letter_with_many_lines_in_the_text_is_fine` |
| 没给过的权限，发以前就拦（C-226） | 白发一次，只换来一段看不懂的 403 | 给过更大权限的 | 只管写了 `scope` 的动作 | 照那句再登一次；列的权限有一个就行 | `wider_permission_counts_too` |
| 路径参数不许是 `.` `..`（C-30） | 换掉接口地址 | 东西真叫这个名字 | 开 | 放进 `query` 或 `body` | `dots_inside_a_value_are_fine` |
| 账号变了停下问（C-9） | 拿错人的授权 | 你就是要换号 | 开 | 答一次 | `switch_account_asks_once`、`account_no_keeps_the_old_one` |
| 受限的写任务要有对应能力（C-56） | 限额、限权落空 | 想让它做带金额的小事 | 只管写了限制的，只读的活不管 | 去掉那条限制；用内置执行器 | `plain_write_step_runs`、`read_only_job_with_narrow_tools_runs`、`unrestricted_child_can_use_codex` |
| 你说过不许做的，不来问的外部 agent 不接（C-56） | 它绕过闸门推送、发信 | 它本来就不会去做 | 只在带 `never:` 时 | 换 claude 或自带的；让这一步断网 | `codex_with_no_network_may_take_it` |
| claude 跑命令以前先过闸门；读过信以后换用我们的 `bash`（C-150） | 它自己推送、付款、把信发走 | 天天用的命令 | `free` 预设不带 `never:` 的不过 | 批一次、这类以后都行；`free` 预设 | `ordinary_commands_pass_without_asking` |
| 外部 agent 默认在隔离副本里（C-57） | 它乱写 | 要用本机的服务 | 开 | `dir = "project"` 或 `free` | `user_file_dir_project_runs` |
| 它自己跑的发布、付款、删除断在半路，先查清（C-212） | 发两遍、付两遍 | 推自己的分支、`curl`、跑测试断在半路 | 只管 `publish pay delete` | 查得到的自己放行；查不到的点一次 | `own_branch_push_is_listed_not_asked` |
| 同一场断过两次就不再接（C-213） | 一场坏掉的会话，接几次断几次 | 碰巧断了两次的 | 2 次 | 新开的那场带着接手单，做过的不重做；再试一次又能接 | `a_plain_crash_asks_nothing` |
| 外部 agent 改不了你的设置（C-128） | 往设置里藏钩子 | 就是想让它改设置 | 开 | 把那个文件写进 `rw` | `claude_still_signs_in_and_saves_its_session` |
| root 下不在本机直接跑 claude（C-129） | 一起来就退出，看不懂 | 服务器上用 root 的人 | 只管 claude | `dir = "copy"`；换普通用户 | `root_in_a_copy_runs_as_a_normal_user` |
| 同步钩子不许回调同一会话（C-67） | 互等卡死 | 想在钩子里发话 | 开 | 直接打印；放后台 | `hook_may_send_to_other_session` |
| 陌生人先配对，后来的人默认不能批准（C-72、C-73） | 生人指挥 | 朋友第一次用 | 开 | 点一下；`--allow task,approve` | `paired_person_can_approve` |
| 后来的人只看自己派的、收不到私人内容（C-127） | 你的邮件发到别人手机上 | 想让家人看全部 | 不是你本人的 | `--allow see-all`、`--max-data private` | `family_with_see_all_sees_everything` |
| 别人的聊天里，模型也只够得着他自己的（C-162） | 他不用命令、开口问你在忙什么 | 家里人共用一个群、想让它答你的安排 | 不是你本人的私聊、所有的群 | `channel pair <地址> --allow see-all,task`；`--as <岗位>` | `see_all_opens_the_same_doors_as_yours`、`their_own_work_goes_on_as_before` |
| 只留本机的材料不给外部 agent（C-163） | 交给云端的 claude、codex | 它接的是你自己的本机模型 | 开 | 执行器文件写 `max_data = "local_only"`；用内置执行器加本机模型 | `private_material_still_goes_to_claude` |
| 渠道回调正文 1 MiB（C-125） | 拿大包塞满内存 | 一次推很多条的平台 | 开 | 附件走下载，不进正文 | `callback_only_platform_gets_in` |
| 连着发的等 1.5 秒（C-137） | 一句话答两遍 | 急着要回话的慢 1.5 秒 | 只管进聊天的话 | 命令、按钮、答待办都不等 | `commands_and_answers_do_not_wait` |
| 没标过的本机文件进群先问（C-181） | 家目录里的合同贴进群 | 本来就想给大家看的 | 开，每个文件夹问一次 | 答 `folder`；或在 `[[data]]` 写 `level = "normal"` | `project_files_go_to_the_group_unasked` |
| 会改东西的，没听到“没见过”就不重发（C-191） | 断线以后做两遍 | 其实没做的，要等它连回来 | 开 | 不用管，一连上自己问清；急的话重新说一句 | `write_is_never_resent_without_a_never`、`drop_before_it_was_read_sends_again` |
| 设备多报的本事先不能用（C-188） | 那台升了级、改了配置，多出来的你没看过 | 你自己刚打开的 | 开，每样问一次 | 答 `yes`；`openagent node allow mac run` | `old_tools_keep_working_while_new_ones_wait` |
| 设备一个文件最多 2 GB（C-193） | 一次把盘写满 | 长视频 | 2 GB | 连接文件里 `file_mb` | `bigger_file_passes_after_one_line` |
| 设备只给写明的文件夹，藏起来的给了家目录也没有（C-195） | 主程序被人拿下，翻你整台电脑、拿走私钥 | 想让它看全部文件 | 一个都没给，配对时问你 | 在那台的 `node.toml` 里加 | `whole_home_shared_still_finds_ordinary_files` |
| 设备不连明文的 `http`（C-197） | 同一个网络里的人看见令牌 | 走 ssh 转发、Tailscale 的 | 开 | `https`；ssh 转发；Tailscale | `tunnel_and_tailnet_addresses_are_fine` |
| 设备上跑命令断网、关进隔离（C-199） | 读过坏信的模型在你家里那台上跑东西、把文件传走 | 要联网、要装东西的活 | 没开；开了就这样 | 那台写 `steps = true`，交一整步 | `offline_command_still_converts_a_file` |
| 交给设备的一整步，权限照“你写的程序”（C-204） | 主程序替你在那台上点头、改设置 | 想在这头替它点头 | 没开；开了就这样 | 那台写 `steps = "answers"` | `waiting_there_is_answered_here` |
| 群里不点名不理（C-75） | 闲聊触发 | 想让它全听 | 开 | `hear = ["<群>"]` | `hear_group_reads_all` |
| 安静时段攒着（C-91） | 半夜吵 | 急事晚知道 | 没设就没有 | 删掉 `quiet`；快到期的批准照发 | `ask_due_tonight_still_sent` |
| 那头屏蔽了机器人就先不往那里发（C-221） | 每条结果都白试一次，没人知道没送到 | 手滑点了屏蔽又放开 | 只管屏蔽着的那个地方 | 放开屏蔽就好；`openagent task resend <编号> --to <别处>` | `unblocked_bot_works_as_before` |
| 会话把结果送给别人要你点头（C-222） | 一句坏话让它把你的报告发进群 | 让它替你转发 | 只管不是你本人的地方 | 点一下；自己敲那条命令 | `your_own_resend_is_not_asked` |
| 企业微信一个人一分钟最多 30 条（C-219） | 多的被平台悄悄丢掉 | 一口气发很多条 | 只管企业微信 | 不用放行：多的排到下一分钟 | `burst_is_spread_out_not_lost` |
| 说不清的通知不重发（C-86） | 收到两遍 | 断网那一刻的晚看到 | 开 | 待办上点再发 | `approval_resent_when_unsure` |

## 要别人提供

**骨架卡**先放空壳。批 1（那时就有人调）：`Notice`（含 `ways`）、`Press`、`OutId`、`channel::tell`（只记一条 `notice` 事件；同一个 `key` 记过的不再记，回空；第 4 批排进 `outbox` 以后，这条照记）、`notify::local`、`connect::saves_errors`（回假）、`channel::name`（回 `None`）。2A：第 1、2、2.1、3、5、6 节代码块里、P15-C01、C04、C05、C06、C07 说明里“骨架先放”的全部类型和函数、`McpServer` 的 `cwd timeout_ms`、`Mcp::with_pool` 在登记时接好、`build` 读完连接就调 `Pool::set`、`mcp/extras.rs` 和 `testkit/connector_suite.rs`（函数写在 P15-C29、C10 的说明里）、`mcp/asks.rs`、`packs/connectors/known.toml`、`examples/temporal.toml`、`mcp/letter.rs`、`mcp/support.rs`（`rows` 回空）、`tests/cells/` 里的空样本、表 `cursors synced`、`rmcp`、`reqwest` 的 `multipart`；`HostParts.pool` 和 `App` 的 `pool()`。2B：表 `outbox`（空着；验收、岗位、恢复那几处已经要读它）；`agent_gateway::auth::channel_token(dir, name) -> std::io::Result<String>`（报错，就不给 `OPENAGENT_TOKEN`）。3：C27 的样例文件；P15-C28、C31、C40 的说明里列的类型和空函数；`exec/handover.rs` 的类型和空函数（`prior` 答空，`sheet` 答空的一张，`collect` 拼空的，`keep` 什么都不写），`Job.prior`，`TaskCmd::Retry` 的 `executor`、`fresh`；`channel::hook`（回 `None`，P15-S11 要用）；11.1、11.2、11.3 节代码块里的全部类型和函数，`node::{join, check, listed, line, cut}` 用 `seam!` 包好（空的 `check` 答 `Gone`），表 `nodes`，命令 `conn` 的 `pair`、`allow`，`docs/protocol/node.md` 和样例的空文件。4：第 12、13、14、14.1、15、17.1 节代码块里还没放的（`run::{live, keep, health}` 写全，不是空函数）；`testkit/channel_suite.rs`（`FakeChannel` 写全，P15-C16 起就靠它测，`run_channel_suite` 在 `suites` 特性里，先答 `Err("not built yet: P15-C17")`）；`channel/mod.rs` 的 `lane read write slow` 写全，只按动作转：`pair unpair list` 给 `pair.rs`，`log` 给 `inbox::log`，`test` 给 `notify::check`，`about put take sent` 给 `outside.rs`；`channel::{send_all, receive_all}`、`TaskCmd::Resend { id, to? }`、`Outgoing { key /* outbox 的编号 */, first_ms /* 头一次发是几点 */, text, buttons: Vec<Button { label, data }>, file: Option<OutFile { name, path, size }>, view: Option<View { kind, artifact }> /* 画布留的口子，C-153，1.5 自带的渠道都不画 */ }`、`FileRef { id, name, size }`、`Receipt ChannelCaps`（后者有 `buttons files edit find delivered read voice view edits removals threads max_text`）、`SendError{NotSent, Refused, Unsure}`、表 `peers said inbound`、`channel::{on_ended, sweep, rebase, moved, said}`、`agent-cli/src/cmd/channel.rs`。

下面四件都已经有卡接上（E-162、R-13 那张卡、W-30、T-79），留着备查：

| 归谁 | 要什么 |
|---|---|
| E | `EnvSpec.ro` 里没有的文件先建空的（C-128）；E-22 末行照 C-108、C-124 改 |
| R | `Progress{doing}` 留在内存里，`task get` 那一步带 `doing`（C-55） |
| W | 拉不到就调 `connect::failed`（C-47） |
| T | 连接文件动作键 `text`（C-117），模板里正文不叫那四个名字的要写上；Google 那份的 `help`（C-49）；四份模板的 `level`（C-134）；写 `real` 的先有记录（C-52） |

## 要改约定

第 15 节 C 那一行加 `connect::failed`。

## 拿不准

- CIMD 要一个公开网址，放哪没定；没有它只是 Vercel 的 MCP 用不了。
- 试验 T7 里顺手看清：隔离里的 `claude` 取不取得到 macOS 钥匙串（取不到的用 `ANTHROPIC_API_KEY` 或 `dir = "project"`）；C-128 那几份只读时它开不开得了工；`~/.claude.json` 单文件挂载改不了名的话，凭登录的也改用 `CLAUDE_CONFIG_DIR`；Google 的 Testing 项目给不给 `refresh_token_expires_in`。
- 录样本时在真的 claude 上核四件（C-150）：`acceptEdits` 加 `permissions.ask` 时每条 `Bash` 是不是都来叫 `approve`；用户设置里有放行规则时还来不来；`MCP_TOOL_TIMEOUT` 设 7 天认不认；root 下 `acceptEdits` 开不开得了工。头两件有一件不成，`approvals` 改报假，带 `never:` 的活就不给它。codex 核 `env_vars` 传不传得进去，传不进就报 `our_tools = false`。
- `codex` 的 `usage` 是一轮的还是累计的，文档没写清，录样本时定。
- 录样本时另核四件（C-60、C-63、C-213、C-231）：断着网、用假钥匙各跑一次真的 `claude`、`codex`，看最后几行是不是 C-231 那张表里写的样子，不是就改表；真的 `claude` 收到中断信号，10 秒内交不交 `result`，不交就当没有，花费写“不知道”；进程被强杀以后 `--resume`、`exec resume` 接不接得上，接不上的那家 `caps.resume` 改报假，照样有接手单；`tool_use` 是不是在来问 `approve` 以前就吐出来，不是的话由 `approve` 补记那条 `said`。
- 网盘的页号过期回什么：文档里没查到，录样本时定。
- 真账号那遍顺手看三件，对不上改模板，八行和用例不变：Gmail 发出去的信留不留我们写的 `Message-ID`（留的话 `lookup` 换成 `rfc822msgid:`、`exact`，比搜收件人准）；Notion 的 `last_edited_time` 准到秒还是分（准到分的话，一分钟里改两次只看得到一次，写进 `[cannot]`）；CloudTrail 慢多久（现在往回多看 15 分钟）。
- C-176、C-177 两张表：Telegram 的照官方页面；另四家的字段名照各家公开文档记的，录样本时逐个核一遍，对不上改表，用例不变。
- 飞书、企业微信的卡片在旧版手机客户端上样子对不对：要真的各点一次，写进支持范围表。
- 企业微信智能机器人的长连接能不能传素材：P15-C38 动手前核官方 Node 包，有就用它发文件、`files` 改成真；没有照 C-144 发路径。
- 飞书长连接的帧没有写进公开文档，照官方开源包来；它哪天改了，契约里连真的那一遍会先红。

## 卡片草稿

```json
[
{"id":"P15-C01","title":"连接池","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/mcp/pool.rs","crates/agent-std/src/mcp/link.rs"],"edits":["crates/agent-std/src/ext/mcp/handshake.rs","crates/agent-std/src/ext/mcp/mod.rs","crates/agent-std/src/ext/mcp/tool.rs","crates/agent-std/tests/mcp_handshake.rs"],"tests":["mcp_pool.rs"],"after":["P15-C05","P15-E08","P15-E27","P15-D27","P15-C04"],"covers":["CON-01"],"what":"第 2 节其余：C-11、C-13 到 C-18、C-20、C-108、C-119，C-124 里默认的空目录，含断电；C-35 的默认值和可换的口子；C-39 里删服务自带的标注；`Pool::leave`"},
{"id":"P15-C02","title":"清单缓存和提示","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-std/src/mcp/listing.rs"],"edits":["crates/agent-std/src/ext/mcp/mod.rs"],"tests":["mcp_notice.rs"],"after":["P15-C01","P15-C03","P15-C04"],"covers":["CON-01"],"what":"C-12（远程的后台去连归 C03）、C-19、C-157"},
{"id":"P15-C29","title":"服务给的材料和提示词","stage":"2A","tier":"normal","size":"S","owns":["crates/agent-std/src/mcp/extras.rs"],"edits":["crates/agent-std/src/ext/mcp/mod.rs","crates/agent-std/src/mcp/listing.rs","crates/agent-cli/src/slash.rs"],"tests":["mcp_extras.rs","crates/agent-cli/tests/slash_mcp.rs"],"after":["P15-B28","P15-C02"],"covers":["CON-01"],"what":"C-114、C-115"},
{"id":"P15-C30","title":"服务器反过来问你","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-std/src/mcp/asks.rs"],"edits":["crates/agent-cli/src/menu.rs","crates/agent-std/src/mcp/pool.rs","crates/agent-std/src/mcp/spec.rs","crates/agent-cli/src/interactive.rs"],"tests":["mcp_asks.rs","crates/agent-cli/tests/chat_server_asks.rs"],"after":["P15-B34","P15-C01","P15-C05","P15-P14"],"covers":["CON-01"],"what":"2.1 节"},
{"id":"P15-C03","title":"远程和登录","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/mcp/remote.rs","crates/agent-std/src/mcp/login.rs"],"edits":["crates/agent-std/src/mcp/pool.rs"],"tests":["conn_login.rs","mcp_remote.rs"],"after":["P15-C01","P15-C04","P15-E12"],"covers":["CON-02"],"what":"C-21 到 C-23；C-12 里远程的后台去连；C-26、C-27 里连接池那一半：状态变 `login`、`off`，`on_state`，登出时关掉开着的那条"},
{"id":"P15-C04","title":"令牌","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/mcp/tokens.rs"],"tests":["conn_tokens.rs"],"after":["P15-B15"],"covers":["CON-02","CON-04"],"what":"C-24 到 C-27，每步断电"},
{"id":"P15-C05","title":"连接文件和换字","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-std/src/mcp/spec.rs","crates/agent-std/src/mcp/render.rs","crates/agent-std/src/mcp/support.rs"],"tests":["conn_file.rs","conn_render.rs"],"after":[],"covers":["CON-03","CON-04","CON-10"],"what":"C-1 到 C-4、C-10、C-29、C-30；C-124 里老写法怎么认；C-122 的键；`base.md` B-288 里连接那张表；C-184 的读入；C-224 到 C-227 的键怎么认、写不对怎么报；C-227 的八行怎么算（`support.rs`），C-52 的日期落到哪一行"},
{"id":"P15-C06","title":"HTTP、命令行工具","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-std/src/mcp/http_tool.rs","crates/agent-std/src/mcp/cli_tool.rs"],"tests":["conn_http.rs","conn_cli.rs"],"after":["P15-C01","P15-C04"],"covers":["CON-03"],"what":"C-5、C-31 到 C-34，C-37 的 `[receipt]` 那一块，含断电；C-135"},
{"id":"P15-C07","title":"connect、mcp 命令","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-runner/src/connect/cmd.rs","crates/agent-cli/src/cmd/connect.rs","crates/agent-cli/src/cmd/mcp.rs","packs/connectors/known.toml"],"edits":["crates/agent-cli/src/doctor_config.rs","crates/agent-std/src/config/loader.rs","crates/agent-std/tests/skills_full.rs"],"tests":["conn_cmd.rs","crates/agent-cli/tests/cmd_connect.rs"],"after":["P15-C03","P15-C06","P15-C09","P15-T22","P15-T23"],"covers":["CON-04","CON-10"],"what":"C-6 到 C-8（`users` 在这里），C-9 里看出账号变了、先另存新令牌（问和答归 C33）、C-49 打印那一句、C-121（`level` 照 C-134），C-47 里手动那一条，C-45 里 `connect list` 多印的那一行，含断电；缺连接的技能那两句补上命令（`base.md` B-127）；C-227 的 `connect show`"},
{"id":"P15-C33","title":"登录好了自己接着做；换了账号问一次","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-runner/src/connect/watch.rs"],"edits":["crates/agent-runner/src/connect/cmd.rs","crates/agent-cli/tests/cmd_connect.rs","crates/agent-runner/src/parts.rs","crates/agent-cli/src/cmd/connect.rs","crates/agent-std/src/mcp/pool.rs"],"tests":["conn_watch.rs"],"after":["P15-C07","P15-C08","P15-W01"],"covers":["CON-04"],"what":"C-9 里问了以后怎么办、C-109（`known` 接到 `wait::start`、每 30 秒看一眼），含断电"},
{"id":"P15-C32","title":"在哪起、会话加的连接","stage":"2A","tier":"strong","size":"L","owns":[],"edits":["crates/agent-std/src/mcp/pool.rs","crates/agent-std/src/mcp/spec.rs","crates/agent-std/src/mcp/link.rs","crates/agent-std/src/mcp/cli_tool.rs","crates/agent-runner/src/connect/cmd.rs","crates/agent-cli/src/doctor_config.rs"],"tests":["conn_place.rs","crates/agent-runner/tests/conn_place_run.rs","crates/agent-cli/tests/conn_doctor.rs"],"after":["P15-C07","P15-E15","P15-L08","P15-P16","P15-P24","P15-T23","P15-T05","P15-R25"],"covers":["CON-01","CON-04"],"what":"C-123；C-124 的 `cwd = \"project\"`；C-133；`box.md` E-201 里连接那一半；C-156"},
{"id":"P15-C08","title":"回执和查询","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-runner/src/connect/action.rs"],"edits":["crates/agent-runner/src/parts.rs","crates/agent-std/src/mcp/pool.rs","crates/agent-std/src/mcp/spec.rs","crates/agent-runner/src/action/store.rs","tests/data/keys/connection.toml"],"tests":["conn_action.rs"],"after":["P15-C03","P15-C06","P15-L10","P15-T22","P15-P14"],"covers":["CON-04"],"what":"第 5 节其余，含 C-110、C-122、断电；`wire`：把池接上 `action::find` 和 `tell`（C-26、C-35，C-49 那句）"},
{"id":"P15-C09","title":"增量和全量","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-runner/src/connect/pull.rs","crates/agent-runner/src/connect/full.rs"],"tests":["conn_pull.rs","crash_pull.rs"],"after":["P15-C06"],"covers":["CON-06"],"what":"第 6 节，含 C-111，每个提交点断电；`connect::streams`；C-184、C-185"},
{"id":"P15-C51","title":"各家翻页、限速、按时间取的不同写法；写信读信","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/mcp/letter.rs"],"edits":["crates/agent-std/src/mcp/http_tool.rs","crates/agent-std/src/mcp/cli_tool.rs","crates/agent-runner/src/connect/pull.rs","crates/agent-runner/src/connect/full.rs","crates/agent-runner/src/connect/action.rs"],"tests":["crates/agent-std/tests/conn_ways.rs","crates/agent-runner/tests/conn_since.rs"],"after":["P15-C06","P15-C08","P15-C09"],"covers":["CON-10","CON-06"],"what":"C-224、C-225、C-226；C-33 里 429 和带头的 503 以外的几种，命令行那半；C-34 的 `same-result`；C-36 的 `args` 和 404；C-44 里只有 `recent` 的那支，含断电；`connect::takes`"},
{"id":"P15-C52","title":"对方真会这样答：页号过期、启用以前的、自己改的","stage":"2A","tier":"strong","size":"L","owns":[],"edits":["crates/agent-runner/src/connect/pull.rs","crates/agent-runner/src/connect/full.rs","crates/agent-runner/src/connect/action.rs","crates/agent-runner/src/action/store.rs","crates/agent-std/src/mcp/spec.rs","crates/agent-runner/src/action/gate.rs","tests/data/keys/connection.toml"],"tests":["crates/agent-runner/tests/conn_real_ways.rs","crates/agent-runner/tests/crash_conn_real_ways.rs"],"after":["P15-C51","P15-C07"],"covers":["CON-06","CON-10"],"what":"C-224 的“开始用以前就有的”（`old`、`known`、`born`）、`grain` 和堆在同一刻；C-44 带着页号没成；C-45 全量不挡增量；C-46 补不了；C-43 的 `at`；C-225 里 `full`、`recent` 照流自己的，`skip`、`fields`；C-235 和 `action::behind`、`action::halfway`；`ledger.md` L-62 的例外：建一件新东西，重做时不建第二件；以前那次说不清的先等、再问"},
{"id":"P15-C10","title":"网盘、录样本、样例","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-runner/src/connect/record.rs","crates/agent-runner/src/testkit/connector_suite.rs","packs/connectors/examples/temporal.toml"],"tests":["conn_drive.rs","conn_systems.rs"],"after":["P15-C07","P15-C08","P15-C09","P15-T23","P15-D22","P15-T24","P15-T25","P15-T29","P15-C51","P15-C52"],"covers":["CON-05","CON-07","CON-10"],"what":"第 7、8 节（C-49 归 C07、C08，C-54 的样例归 C27），含 C-52 的检查、C-134，含断电；C-228 的套件（八行归 C05，每家的样本和表归 P15-T40）"},
{"id":"P15-C27","title":"GitHub 分层样例","stage":"3","tier":"normal","size":"S","owns":["packs/connectors/skills/review-pr/SKILL.md","packs/connectors/agents/pr-reviewer.md","packs/connectors/flows/review-pr.toml","packs/connectors/checks/lines_in_diff.toml","packs/connectors/tools/lines_in_diff.py"],"tests":["conn_review_pr.rs","packs/connectors/tests/make_diffs.py"],"after":["P15-W10","P15-W13","P15-W17"],"covers":["CON-07"],"what":"C-54 的技能、岗位、流程、验收器"},
{"id":"P15-C40","title":"把工具递给外部 agent","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/exec/side.rs"],"edits":["crates/agent-cli/src/cmd/mcp.rs","crates/agent-runner/src/exec/direct.rs","crates/agent-runner/src/verify/mod.rs"],"tests":["exec_side.rs","crash_side.rs","crates/agent-cli/tests/cmd_mcp.rs"],"after":["骨架3","P15-R18","P15-E15","P15-T05","P15-C07","P15-V11","P15-P24"],"covers":["LOOP-04","LOOP-05"],"what":"C-148 到 C-152 里和是哪家无关的：旁边那场会话、`openagent mcp session`、`approve` 过闸门、等你点头和断电、边做边记它自报的（`side.said`、`side.told`）；`load` 里填 `Subject.outer`。各家怎么接上去在 P15-C11、C12、C28、C31"},
{"id":"P15-C11","title":"外部 agent：claude","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/exec/external.rs"],"edits":["crates/agent-runner/src/agent/call.rs","crates/agent-runner/src/exec/direct.rs","crates/agent-runner/src/task/view.rs","crates/agent-cli/src/cmd/task.rs","crates/agent-cli/src/cmd/doctor.rs","crates/agent-cli/tests/cmd_doctor.rs"],"tests":["exec_external.rs"],"after":["P15-A04","P15-C40","P15-E07","P15-E08","P15-R13"],"covers":["LOOP-04","LOOP-05","LOOP-06","LOOP-02"],"what":"第 9 节（登录和隔离归 C31，`codex` 那一支归 C28，工具口归 C40，这里把 claude 接上去），含断电；A-32：叫子 agent 时也过 `fit`"},
{"id":"P15-C31","title":"外部 agent：claude 的登录和隔离","stage":"3","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/exec/external.rs"],"tests":["exec_login.rs"],"after":["P15-C11","P15-E02"],"covers":["LOOP-04","LOOP-06"],"what":"C-58、C-128、C-129；C-61 的金额和 `--settings`，C-150 里收窄的那几个开关，含断电"},
{"id":"P15-C28","title":"外部 agent：codex；接着上一次的","stage":"3","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/exec/external.rs"],"tests":["exec_codex.rs"],"after":["P15-C31"],"covers":["LOOP-04","LOOP-06"],"what":"第 9 节里 `codex` 那一支：C-62，C-55、C-56 里有守卫、严格模式的两种，C-58、C-59、C-60、C-63、C-128、C-149 的 `codex` 半边；C-213 里 `claude`、`codex` 拿到 `job.prior` 怎么接，含断电；C-231：两家说完了，是不是真做完；C-236 里 `claude`、`codex` 那半"},
{"id":"P15-C12","title":"ACP 和参考实现","stage":"3","tier":"strong","size":"M","owns":["crates/agent-runner/src/exec/acp.rs"],"edits":["crates/agent-runner/src/exec/external.rs","crates/agent-runner/src/drive/sync.rs","crates/agent-runner/src/testkit/exec_suite.rs"],"tests":["exec_acp.rs"],"after":["P15-C11","P15-C28"],"covers":["LOOP-05"],"what":"第 10 节（C-67 归 P15-R06），C-149、C-213、C-236 里 acp 那半，C-215 的 `Act::Die`，含断电"},
{"id":"P15-C48","title":"接手单：没做完的，做到哪了","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/exec/handover.rs"],"edits":["crates/agent-runner/src/drive/sync.rs","crates/agent-runner/src/action/store.rs","crates/agent-runner/src/task/view.rs","crates/agent-runner/src/task/scrub.rs","crates/agent-cli/src/cmd/task.rs"],"tests":["exec_handover.rs","crash_handover.rs","crates/agent-cli/tests/task_left.rs"],"after":["P15-C28","P15-C40","P15-L11","P15-P18","P15-R36"],"covers":["LOOP-04","LOOP-05"],"what":"C-211、C-212；C-213 里的 `prior`；R-62、R-36 里接手单那几句；`task show` 印出来；`retry` 的两个开关（R-225）"},
{"id":"P15-C49","title":"接着干：原来那场、换一家、从头来","stage":"3","tier":"strong","size":"L","owns":[],"edits":["crates/agent-runner/src/drive/copy.rs","crates/agent-runner/src/drive/admit.rs","crates/agent-runner/src/drive/judge.rs","crates/agent-runner/src/drive/worker.rs","crates/agent-runner/src/task/change.rs","crates/agent-runner/src/approve/store.rs"],"tests":["exec_carry.rs","crash_carry.rs"],"after":["P15-C12","P15-C48"],"covers":["LOOP-04","LOOP-05","LOOP-06","API-03"],"what":"R-224、R-225、F-130、C-214；C-213 里工人那半；L-109 里外部执行器崩满次数那一行；C-233；C-234"},
{"id":"P15-C13","title":"远程机器","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/exec/remote.rs"],"edits":["crates/agent-runner/src/connect/cmd.rs","crates/agent-cli/tests/cmd_connect.rs","crates/agent-runner/src/parts.rs","crates/agent-runner/src/stop/active.rs"],"tests":["crates/agent-cli/tests/exec_remote.rs","crates/agent-cli/tests/os_remote_ssh.rs"],"after":["P15-C11","P15-C42","P15-R23","P15-S28"],"covers":["LOOP-05"],"what":"第 11 节，含断线；C-7 列远程机器，`users` 加上岗位；C-204 里 `node = \"<设备>\"` 那一支：读写口从 `Lines::pipe` 拿，真的管子归 C46；C-237，`ledger.md` L-160 里停不到的那两种点名"},
{"id":"P15-C42","title":"设备的线：主程序这头","stage":"3","tier":"strong","size":"L","owns":["crates/agent-std/src/mcp/node.rs","crates/agent-std/src/mcp/node_files.rs"],"edits":["crates/agent-std/src/mcp/link.rs","crates/agent-std/src/mcp/pool.rs","crates/agent-std/src/mcp/spec.rs","crates/agent-std/src/tools/attach.rs","tests/data/keys/connection.toml"],"tests":["mcp_node.rs"],"after":["骨架3"],"covers":["CON-08","LOOP-05"],"what":"11.2 节（C-192 归 C43）；C-186 里 `[node]` 怎么读、`Link::Node`、点过头的才给；C-201 主程序这头，含断电；`attach::adopt`"},
{"id":"P15-C43","title":"设备的登记：配对、发现、离线、撤","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/connect/node.rs"],"edits":["crates/agent-runner/src/connect/cmd.rs","crates/agent-runner/src/connect/watch.rs","crates/agent-runner/src/connect/action.rs","crates/agent-runner/src/parts.rs","crates/agent-runner/src/action/lookup.rs"],"tests":["conn_node.rs","crash_node.rs"],"after":["P15-C42","P15-C33","P15-L10"],"covers":["CON-08"],"what":"11.1 节、C-192；`conn pair`、`conn allow`；C-7、C-8 里设备那几句，每步断电"},
{"id":"P15-C44","title":"设备的线：设备那头","stage":"3","tier":"strong","size":"L","owns":["crates/agent-client/src/node.rs","crates/agent-client/src/node_files.rs"],"edits":["crates/agent-client/src/remote.rs"],"tests":["crates/agent-client/tests/node_line.rs"],"after":["骨架3"],"covers":["CON-08"],"what":"C-196、C-197 里连、断、退（命令归 C45），C-201 设备那头，C-193、C-194 设备那头，含断电；登记口 `NodeTool`、`run`"},
{"id":"P15-C47","title":"设备的说明书、样例、契约测试","stage":"3","tier":"strong","size":"L","owns":["docs/protocol/node.md","docs/protocol/examples/node_mini.py","crates/agent-gateway/src/testkit/node_suite.rs"],"edits":[],"tests":["crates/agent-gateway/tests/node_contract.rs"],"after":["P15-C43","P15-S45","P15-C44"],"covers":["CON-09"],"what":"C-202、C-203；`node.md` 写 C-201、`gateway.md` S-187、C-196 的三张表，每样一个真的来回；样例里使坏的开关"},
{"id":"P15-C45","title":"openagent node：那台设备上的程序","stage":"3","tier":"strong","size":"L","owns":["crates/agent-cli/src/cmd/node.rs","crates/agent-cli/src/node_tools.rs"],"edits":["crates/agent-cli/src/args.rs","crates/agent-cli/src/main.rs","crates/agent-cli/src/cmd/service.rs","crates/agent-runner/src/ops/os_service.rs"],"tests":["crates/agent-cli/tests/cmd_node.rs","crates/agent-cli/tests/node_tools.rs"],"after":["P15-C44","P15-C47","P15-R28"],"covers":["CON-08"],"what":"C-195、C-198，C-197 里的命令和打的字，`node log`；`gateway.md` S-190 的开机服务；主程序这头的 `node pair`、`allow`、`remove`；过一遍契约，含断电"},
{"id":"P15-C46","title":"把一整步交给设备；在那台上跑命令；带出那台的连接","stage":"4","tier":"strong","size":"L","owns":[],"edits":["crates/agent-std/src/mcp/node.rs","crates/agent-client/src/node.rs","crates/agent-client/src/remote.rs","crates/agent-cli/src/node_tools.rs","crates/agent-cli/src/cmd/node.rs","crates/agent-runner/src/exec/remote.rs"],"tests":["crates/agent-cli/tests/node_steps.rs","crates/agent-cli/tests/os_node_run.rs"],"after":["骨架4","P15-S40"],"covers":["CON-08","LOOP-05"],"what":"11.5 节（`exec/remote.rs` 里从 `Lines::pipe` 拿读写口的那一支归 C13）、C-199、C-200，含断电"},
{"id":"P15-C14","title":"配对和权限","stage":"4","tier":"normal","size":"L","owns":["crates/agent-runner/src/channel/pair.rs","crates/agent-cli/src/cmd/channel.rs"],"tests":["channel_pair.rs","crates/agent-cli/tests/cmd_channel.rs"],"after":[],"covers":["CH-01"],"what":"第 12 节，含 C-132、C-176 里认地方那半（C-77 归 C16，C-75 里发到私聊、C-127 里换掉内容归 C18），含断电；`openagent channel` 的命令行"},
{"id":"P15-C15","title":"收件","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/channel/inbox.rs","crates/agent-runner/src/channel/talk.rs","crates/agent-runner/src/task/place.rs"],"edits":["crates/agent-runner/src/trigger/cmd.rs","crates/agent-runner/tests/trigger_cmd.rs","crates/agent-runner/src/channel/outbox.rs","crates/agent-runner/src/task/session.rs"],"tests":["channel_in.rs","crash_channel_in.rs"],"after":["P15-C14","P15-T10","P15-C16","P15-M37"],"covers":["CH-03","CH-05"],"what":"第 13 节的 C-78 到 C-82、C-116，提交点断电；`gateway.md` S-148 的 `place::find`；C-138 里把回答送回去那一半（`channel::said`，`task/session.rs` 里的两处调用）；`Inbox` 的 `heard since note`（`gateway.md` S-173 收的那半）；C-125、`channel::enabled` 归 P15-C34；C-137、C-139、C-140 和 C-138 的其余归 P15-C36，这里 `work` 先照一条一条办"},
{"id":"P15-C16","title":"待发表","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/channel/outbox.rs"],"edits":["crates/agent-runner/src/parts.rs","crates/agent-runner/src/task/view.rs"],"tests":["outbox.rs","crash_outbox.rs"],"after":["P15-C14"],"covers":["CH-03"],"what":"第 14 节，含 C-112、C-131；C-77（含末尾那几行）；`tell` `sweep` `on_ended` `pending`；每个缝断电"},
{"id":"P15-C34","title":"渠道怎么登记、怎么起停","stage":"4","tier":"strong","size":"M","owns":["crates/agent-runner/src/channel/run.rs"],"edits":["crates/agent-runner/src/parts.rs","crates/agent-runner/src/channel/inbox.rs"],"tests":["channel_run.rs"],"after":["P15-C15","P15-C16"],"covers":["CH-03"],"what":"C-126：`channel::send_all`、`channel::receive_all`，照配置造渠道、起收发、改了只重起那一个；两份登记并起来；写了 `from = \"outside\"` 的先报“还没做”，P15-C39 接上；C-125 的 `channel::hook`；`channel::enabled`；有话没发完 Gateway 不退（`runner.md` R-100）"},
{"id":"P15-C17","title":"Telegram","stage":"4","tier":"normal","size":"L","owns":["crates/agent-gateway/src/channel/telegram.rs","crates/agent-runner/src/testkit/channel_suite.rs"],"edits":["crates/agent-runner/src/channel/inbox.rs","tests/world/chat.py"],"tests":["crates/agent-gateway/tests/channel_telegram.rs","crates/agent-runner/tests/channel_contract.rs"],"after":["P15-C15","P15-C16","P15-C34"],"covers":["CH-02"],"what":"第 16 节，C-102，C-139、C-176、C-177 里 Telegram 那一行，C-106 的契约套件，契约含断电；C-221 里 Telegram 那格"},
{"id":"P15-C18","title":"通知、批准、接力、桌面","stage":"4","tier":"normal","size":"L","owns":["crates/agent-runner/src/channel/notify.rs","crates/agent-runner/src/channel/desktop.rs"],"edits":["crates/agent-runner/src/channel/outbox.rs","crates/agent-runner/src/channel/inbox.rs"],"tests":["notify.rs","handoff.rs"],"after":["P15-C15","P15-C16"],"covers":["CH-04","CH-05","CH-06","ACT-10"],"what":"第 15 节其余（C-116 归 C15），C-75 里发到私聊，C-127 里换掉内容，C-113 里的 `notify::check`（命令 `channel test` 归 C39）、C-117、C-118、notify::local，断电"},
{"id":"P15-C36","title":"手机上聊天：合并、文件、引用、改撤、进度","stage":"4","tier":"strong","size":"L","owns":[],"edits":["crates/agent-runner/src/channel/talk.rs","crates/agent-runner/src/channel/inbox.rs","crates/agent-runner/src/channel/notify.rs","crates/agent-runner/src/task/session.rs","crates/agent-runner/src/task/reach.rs","crates/agent-runner/src/channel/outbox.rs"],"tests":["channel_talk.rs","crash_channel_talk.rs"],"after":["P15-C15","P15-C16","P15-C18","P15-M35","P15-N02","P15-N03"],"covers":["CH-03","CH-05","CH-06"],"what":"C-137、C-139、C-140、C-147，C-138 里跟着发的文件、报错和 `body.about`（把回答送回去那一半归 P15-C15），C-177 里合成一句、认不出的回一句，C-96 里聊天的进度，C-89 里对话交的任务把文件直接发到手机，`runner.md` R-227 里对话交的任务那一行（用例在 P15-C50），C-101 里记位置那半（`mark`、`Inbox::gaps`）；聊天里点头开的包、改的预设当场能用（`base.md` B-232，网页那头 P15-S15 直接用），断电"},
{"id":"P15-C35","title":"长连接一份代码","stage":"4","tier":"strong","size":"M","owns":["crates/agent-gateway/src/channel/socket.rs","crates/agent-gateway/tests/common/ws.rs"],"edits":[],"tests":["crates/agent-gateway/tests/channel_socket.rs"],"after":["P15-C36"],"covers":["CH-07"],"what":"C-142；四家可选的平台都用它","optional":true},
{"id":"P15-C39","title":"`channel add`；你自己的程序当渠道","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/channel/outside.rs"],"edits":["crates/agent-runner/src/channel/run.rs","crates/agent-gateway/src/auth.rs","crates/agent-gateway/src/channel/mod.rs","clients/js/openagent.js","crates/agent-cli/src/cmd/channel.rs","crates/agent-cli/tests/cmd_channel.rs","crates/agent-cli/src/pack_kit.rs"],"tests":["channel_outside.rs","crates/agent-gateway/tests/http_channel.rs"],"after":["P15-C34","P15-S13","P15-C17","P15-C18","P15-B51"],"covers":["CH-01","CH-07"],"what":"17.3 节 C-145；`logins.json` 里只管一个渠道的令牌；C-146（先管 Telegram 和 `--outside`）；C-113 的命令 `channel test`；C-141 里“适配器不碰账”的检查；C-153；C-220 里你自己的程序那格；`pack new --kind channel`"},
{"id":"P15-C41","title":"别人的聊天只够得着他自己的；谁能答哪条命令","stage":"4","tier":"strong","size":"L","owns":[],"edits":["crates/agent-runner/src/rights.rs","crates/agent-runner/src/dispatch.rs","crates/agent-runner/src/channel/inbox.rs","crates/agent-runner/src/channel/notify.rs","crates/agent-runner/src/memory/cmd.rs","crates/agent-runner/src/route/brief.rs"],"tests":["session_reach.rs"],"after":["P15-C14","P15-C18","P15-N05","P15-N06","P15-N24","P15-R38","P15-S38"],"covers":["CH-01"],"what":"C-162、`runner.md` R-181、`ledger.md` L-140、`memory.md` N-100；标签 `peer:`"},
{"id":"P15-C50","title":"发出去以后：证明到哪一步；没送成只重送","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/channel/again.rs"],"edits":["crates/agent-runner/src/channel/outbox.rs","crates/agent-runner/src/channel/inbox.rs","crates/agent-runner/src/tools/task.rs","crates/agent-cli/src/cmd/task.rs","crates/agent-cli/src/cmd/channel.rs","crates/agent-cli/tests/task_cmd.rs"],"tests":["again.rs","crash_again.rs"],"after":["P15-C36","P15-R48","P15-C17"],"covers":["CH-03"],"what":"14.1 节：C-219 到 C-223（各家自己认什么随各自的卡）；`task resend` 的命令行和 `task` 工具的 `resend`；C-87 里 `task list` 的 `STATUS` 那半句"},
{"id":"P15-C37","title":"飞书","stage":"4","tier":"normal","size":"L","owns":["crates/agent-gateway/src/channel/feishu.rs","crates/agent-gateway/src/channel/feishu_frame.rs"],"tests":["crates/agent-gateway/tests/channel_feishu.rs"],"after":["P15-C35","P15-C36","P15-C39"],"covers":["CH-07"],"what":"C-101 到 C-103、C-143、C-176 和 C-177 里飞书那一行，契约含断电；C-220 里飞书那格","optional":true},
{"id":"P15-C38","title":"企业微信","stage":"4","tier":"normal","size":"M","owns":["crates/agent-gateway/src/channel/wecom.rs"],"tests":["crates/agent-gateway/tests/channel_wecom.rs"],"after":["P15-C17","P15-C35"],"covers":["CH-07"],"what":"C-101、C-102、C-144，契约含断电；C-219 里企业微信那格","optional":true},
{"id":"P15-C19","title":"Discord","stage":"4","tier":"normal","size":"M","owns":["crates/agent-gateway/src/channel/discord.rs"],"tests":["crates/agent-gateway/tests/channel_discord.rs"],"after":["P15-C17","P15-C35","P15-C36"],"covers":["CH-07"],"what":"C-101、C-102、C-104，契约含断电","optional":true},
{"id":"P15-C20","title":"Slack","stage":"4","tier":"normal","size":"M","owns":["crates/agent-gateway/src/channel/slack.rs","crates/agent-gateway/src/channel/slack-app.json"],"edits":["crates/agent-cli/tests/cmd_channel.rs"],"tests":["crates/agent-gateway/tests/channel_slack.rs"],"after":["P15-C35","P15-C36","P15-C39"],"covers":["CH-07"],"what":"C-101 到 C-103、C-105，契约含断电；`channel add slack` 那段说明和两把密钥填反；C-219 里 Slack 那格","optional":true}
]
```
