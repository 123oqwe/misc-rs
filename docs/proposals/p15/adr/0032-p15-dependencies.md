# ADR-0032 加哪些库，不加哪些

- 状态：提议中，2026-12-22。
- 生效：批 1 起。只加当批用得到的，由那一批的骨架卡加并钉死。
- 盖掉旧的，都在 ADR-0022：
  - 第 1 节表里 `grep-searcher`、`grep-regex`、`grep-matcher`、`ignore`、`similar` 这几个“候选”。
  - 第 3 条“不引”名单里的 `rmcp` 和 `base64` 两行。其余各行照旧。
  - 第 7 条：SQLite、`rmcp` 到三期再定。签名库和 `zeroize` 仍等三期。
  - 第 9 条里“`trunk: true` 的卡也能加依赖”（没有主干卡了，见 ADR-0025）。
- 不变：版本钉死；只从 crates.io 来；许可证白名单；禁 openssl、native-tls；内核仍是 11 个包；文件锁用标准库。
- 依据：`工作底稿/Rust选型/_裁决.md`。
- 读法：这里只记决定和理由；条件、例外和数字照各设计文档的规则和用例。这里没写例外，不等于没有。

## 背景

1.5 要数据库、时区、网页服务、远程连接、忽略规则、网页转文字。有的自己写更好，有的自己写一定会错。

## 决定

**加 22 个库**，按批。写着“先过试验”的，用哪个照“不行怎么退”那张表的结论：

| 批 | 库 | 干什么 | 自己写的话 |
|---|---|---|---|
| 1 | `rusqlite 0.44.0`，只开 `bundled`、`backup`；先过试验 T1 | 任务数据库 | 做不到 |
| 1 | `getrandom 0.4.4` | 令牌的随机数 | 现有的随机编号不是密码学随机 |
| 1 | `landlock 0.4.8`，只在 Linux | 隔离里挡抽象 socket | 要写 `unsafe`，仓库不许 |
| 1 | `axum 0.8.9`，只开 `http1`、`tokio` | 本机接口；控制台（批 4）也用它 | 几百行 |
| 1 | `jiff 1.1.1` | 时区：告诉模型今天几号、限额几点恢复；批 3 的定时也用它 | 时区表每年都变，要自带一份 |
| 1 | `ignore 0.4.35` | 判断 `.gitignore`：存档点、搜文件 | 规则容易写错，错了会把密钥文件搜出来 |
| 1 | `crossterm 0.29.0`、`unicode-segmentation 1.14.0`、`unicode-width 0.2.3`；先过试验 T15 | 对话的输入行：粘贴多行算一条、你打字时后台来了消息不打乱 | 粘贴、中文光标、重画，各家终端都不一样。估 200–250 行；`reedline 0.53.0` 只留作可选对照 |
| 1 | `fs4 1.1.1` | 只用它查磁盘还剩多少：留第一份存档点以前（批 1）、快满时不开新活（批 4） | Windows 上要写 `unsafe`，仓库不许 |
| 2A | `similar 3.3.0` | 给人看改了什么 | 约 300 行，还要防超时 |
| 2A | `encoding_rs 0.8.44` | 读 GBK 这类老编码的中文网页和文件 | 编码表很大，没必要自己抄一份 |
| 2A | `htmd 0.8.1`；先过试验 T6 | 网页转文字 | 不合规的网页太多 |
| 2A | `rmcp`，不低于 3.17.0，落地那天满两周的版本；本机那半先过试验 T16 | 远程 MCP 和登录授权；本机的 MCP 也走它，它做不到的那几件自己写 | 约 2,000–2,700 行安全代码 |
| 2A | `monty 1.7.0`；先过试验 T17 | 脚本里叫已有的工具：算一小段 Python，碰到工具就停下来等我们 | 一个解释器，自己写不了；用机器上的 Python 就绕开了闸门 |
| 2A | `rten 0.28.0`，不开默认功能，只开 `onnx_format`；先过试验 T19 | 在本机算向量：换个说法、换种语言也找得到 | 一个推理引擎，自己写不了 |
| 2A | `zip`（只开 `deflate`）、`tar`、`flate2` | 从网址装技能和包：解开下载来的压缩包 | 三种格式各几百行；解压是最常见的越界写入口，自己写更容易出事。路径检查仍由我们做（`base.md` 9.6） |
| 3 | `croner 5.1.0`，只开 `jiff` | 定时表达式 | 难点全在夏令时 |
| 3 | `hmac 0.13.0` | 验外部通知的签名 | 十几行，但写错了不报错，只会放行 |
| 4 | `tokio-tungstenite 0.30.0`，只开 `handshake` | 飞书、企业微信、Slack、Discord 的长连接，四家共用一份 | 协议约 600 行，还要自己对付分片和心跳 |

- 新加的包：`crossterm 0.29.0`（MIT）、`unicode-segmentation 1.14.0`（MIT/Apache-2.0）、`unicode-width 0.2.3`（MIT/Apache-2.0），给输入行读键、按字素移动和算列宽；批 1 用，试验 T15 跑过。
- 已经在锁文件里、改成直接依赖，不多带包：`base64`、`subtle`、`regex`、`sha2`、`nix`、`semver`、`futures-util`。`nix` 的特性补到 `process signal user fs resource term`，第 2A 批起再加 `sched mount`。`rustls` 也在批 1 骨架改成直接依赖，给谨慎档的出网代理用；批 4 骨架再加 `tokio-rustls`、`aws-lc-rs`，给聊天平台的长连接和解文件用。
- 测试用：`proptest 1.12.0`，不进发布程序。
- 前端五个文件直接放进仓库，记 sha256：`preact`、它的 hooks、`htm`、`@dagrejs/dagre`、`marked`（只用它拆词，不用它出 HTML）；试验 T13 不过，就换成拿这五个打好的一个文件。不要 Node，不设构建步骤。

**三条硬规矩**：

1. `axum` 不许开 `json`、`query`。`json` 会给整个程序的 `serde_json` 打开 `raw_value`（Cargo 的特性全程序合并）：第一个键是 `$serde_json::private::RawValue` 的对象从此换一种解法，读日志、读模型回答走的是同一套代码。`query` 只是用不着。
2. `chrono` 停止维护，只许由登录授权那个库间接带进来，`deny.toml` 写死。
3. `htmd` 必须设嵌套上限，不设的话一个坏网页能让整个进程崩掉。

**自己写的**：图和状态机、图检查、模板和条件、输出格式检查、数据库层、中文两字切分、隔离的参数和帮手、容器命令行、出网代理、Telegram、外部 agent 的接线、OpenAI 的 Responses 协议。逐项理由和行数估计在 `_裁决.md` 表二。

## 没选的

| 做法 | 好处 | 为什么没选 |
|---|---|---|
| 用现成的工作流引擎 | 少写核心 | 要另起服务，或要重放代码，或图建好就不能改。没有一个三条都避开 |
| `sqlx`、PostgreSQL | 常见 | 多一大串包；要用户另装数据库 |
| 搜内容用 ripgrep 的四个库 | 快 | 多 11 个包，为的是省内存；自己按块读约 70 行 |
| 前端用 React 加 Vite | 生态大 | 要 Node 和几十个包。真要拖拽连线时再换，后端不用动 |
| 向量库 | 几百万段也快 | 二十万段以内在 SQLite 里逐条算就够（10 万段约 39 MB）；多一个库就多一处要忘干净的地方 |
| 跑模型用 ONNX Runtime、`candle`，切 token 用 `tokenizers` | 用的人多 | ONNX Runtime 没有静态 musl 的预编译；`candle` 多 58 个包、CPU 上慢 5 到 14 倍；`tokenizers` 多 70 个包，自己写约 170 行 |
| 向量让你自己配一个服务 | 程序不变大 | 绝大多数人不会配，等于没有；一个 124 MB 的小模型随安装带，`--no-model` 能跳过 |
| 一个都不加，全自己写 | 依赖最少 | 夏令时、授权、网页解析，自己写一定会错 |

## 理由和证据

- 输入行三库共 21 个包：从 `crossterm`、`unicode-segmentation`、`unicode-width 0.2.3` 三个，顺着 `tools/trial/line/Cargo.lock` 的 `dependencies` 找到底，去掉根 `Cargo.lock` 已有的包名，得 21 个：`convert_case crossterm crossterm_winapi derive_more derive_more-impl document-features linux-raw-sys litrs lock_api parking_lot parking_lot_core redox_syscall rustix scopeguard signal-hook signal-hook-mio unicode-segmentation unicode-width winapi winapi-i686-pc-windows-gnu winapi-x86_64-pc-windows-gnu`；加起来发布程序外部包约 270、锁文件约 340；登录授权约 21 个、网页转文字约 20 个、检索 rten 另加 18 个。试验 T15 锁文件不带 `reedline` 时 62 个、带 `reedline` 时 85 个（解析数，未编译）。
- 新增的 C 代码只有 SQLite 一份。发布包本来就要编 C。
- 其中 79 个新包逐个查过公告，只有 `chrono` 一条“停止维护”，不是漏洞。

## 代价和限制

- SQLite 在两个 musl 目标和 Windows 上能不能编过，没试过。批 1 开工前先试（试验 T1，`P15-D01`）。
- 试验 T15 已跑：`reedline 0.53.0` 在 windows-2025 丢 Alt 码字符（见下表 T15），按卡面退路改用 `crossterm 0.29.0` 自己读键；`reedline` 保留可选特性 `try-reedline`，留着给人手动重跑，记录的失败以链接那次运行为准。真 Windows/macOS 终端手工粘贴还没试过。
- 挑战 mixed 20 行（#402：合成表情、组合重音、全角标点、阿拉伯文、制表符混英文；换入一行全角标点 `他说：“好”——行…… → ✓ · 25°`；末行 7 个字素 `👩‍💻`、`é`、`م`、制表符、`！`、`全`、`x`，左移 7 次插「中」）：按卡面退路改用 `crossterm 0.29.0` 自己读键（`reedline 0.53.0` 在 windows-2025 把 Alt 码送来的字符以 `KeyEventKind::Release` 交来，`reedline` `enums.rs:1321` 拒绝 `Release`，组合重音和 `U+200D` 丢失，改在外层补不回来；诊断链接 https://github.com/123oqwe/openagent/actions/runs/52350130989 ）。自写读键规则（不碰终端 `keys.txt` 里每一行全走真的 `Keys::on`）：按下记字、时间、是否打进去的字（>U+FFFF 不入、带 `CONTROL` 的算非打进去的字；`CONTROL` 和 `ALT` 一起的（只在 Windows 算 AltGr）只收不是英文字母、数字的字，其余当快捷键跳过），同字连发只更新时间；松开先找同一个字、找不到再找不分大小写的记录，划掉不插入；没有，但还有 1 秒以内按下、而且是打进去的字、且不是英文字母的没松开的，划掉最早那个，不插入（先松上档键 `!`→`1`、`?`→`/`）；都没有才当 Alt 码收下；别处不清空记录。坏样本去掉 1 秒那条，`!`、`?` 两条都红。五个平台全部通过（`key_release_filter`、`key_paste_rules`、`line_builds_on_five_targets`、`thirty_pasted_lines_are_one_message`、`wide_characters_keep_the_cursor`、`challenge_mixed_unicode`、`woken_up_keeps_the_half_typed_text` 全过）：ubuntu-24.04 https://github.com/123oqwe/openagent/actions/runs/52452947451 、ubuntu-24.04-arm https://github.com/123oqwe/openagent/actions/runs/52452950466 、macos-15 https://github.com/123oqwe/openagent/actions/runs/52452953096 、macos-15-intel https://github.com/123oqwe/openagent/actions/runs/52456266571 、windows-2025 https://github.com/123oqwe/openagent/actions/runs/52452960623 。回车规则：按回车以前的 burst（10 毫秒内连按才攒，超过 10 毫秒重置）3 个以上且离上一个键不到 50 毫秒，或者回车后 15 毫秒里还有字，算换行；Alt 码的松开也算一个字；按着没松的键松开不算。`keys.txt` 里每一行都要过；默认编进去的包不含 `try-reedline`，锁文件里的包数含它。合成表情那行只比列数，各家终端画合成表情的宽度不一样，没逐个试；一行长过屏幕、折行以后的光标没试，由 P15-B38 做。P15-B38 的用例见 #409。 <!-- elision-ok -->
- 走 `sqlx` 的 SQLite 库和 `rusqlite` 编不进同一个程序，这是读依赖声明得来的，试验 T1 里让 Cargo 真解一次。
- 登录授权会带进九组重复版本，程序大一点。
- `rmcp` 没有撤销令牌的函数，要自己补约 30 行。

## 迁移

每一批的骨架卡加自己那几行，同时更新 `THIRD_PARTY.md`、`deny.toml`、锁文件，并量一次安装包大小。

## 不行怎么退

**试验没过，换做法，不换验收。** 第二种拿同样的用例再试，过了才用。两种都有不过的，那张试验卡不合并，写明哪个平台哪一条，停下告诉 owner（T19 除外：它照表里自己那一行，五台都不过或者许可证都说不清才停）。理由：库是我们挑的，功能是答应过的；挑错了换一个，不能少做一样。

选了哪个，由跑试验的那张卡写进“结论”一栏，写成 `pick: rusqlite 0.44.0` 这样，换过的在旁边记一句第一种没过的是哪台哪一条；后面的卡照这一栏，不去翻 PR。

| 试验 | 先试 | 有一样不过，换什么 | 谁跑 | 结论 |
|---|---|---|---|---|
| T1 | `rusqlite 0.44.0`：五个目标编得过，程序多出来不超过 3 MB，边写边备份是完整的 | `rusqlite 0.43.0`，同样三条在五台机器上再跑一遍 | `P15-D01` | pick: rusqlite 0.44.0；五目标大小增量（字节）：macos-15 2015936、macos-15-intel 2042832、ubuntu-24.04 2361864、ubuntu-24.04-arm 2294776、windows-2025 1941504（均未 over budget；原 T1 运行量得）；五目标 `integrity_check=ok` 且 `pinned=copy_count`（备份边写边拷完整，writer_during>0）；`sqlx` 解不开：`sqlx-sqlite v0.8.0` 要 `libsqlite3-sys ^0.28.0`，`rusqlite v0.44.0` 带 `libsqlite3-sys v0.41.0`，Cargo 原话：`package libsqlite3-sys links to the native library sqlite3, but it conflicts with a previous package which links to sqlite3 as well` ；挑战 `challenge_wal_checkpoint_backup`（20 份钉住备份 + 20 份坏样本，ubuntu-24.04 https://github.com/123oqwe/openagent/actions/runs/52452974815 ）过 ；日志：钉住组 `done=20 moved=0`（只印不判）；没钉组 `done=20 moved=20` 后走完，副本混进了后写的行  |
| T15 | `reedline 0.53.0` | 不加它，用 `crossterm` 自己写读键，同样四段再试；五个平台用同一份 | `P15-D27` | pick: crossterm 0.29.0 + unicode-segmentation 1.14.0 + unicode-width 0.2.3（自己写读键）；三个库许可证：crossterm MIT、unicode-segmentation MIT/Apache-2.0、unicode-width MIT/Apache-2.0；失败记录：`reedline 0.53.0` 在 windows-2025 的 `challenge_mixed_unicode` 不过。原 `reedline 0.53.0` 在 windows-2025 把 Alt 码送来的字符以 `KeyEventKind::Release` 交来，`reedline` 拒绝 `Release` 导致组合重音、`U+200D` 丢失（诊断见 https://github.com/123oqwe/openagent/actions/runs/52350130989 ），改在外层补不回来，按卡面退路换 `crossterm 0.29.0` 自己读键，见 #402；P15-B38 的用例见 #409；B-206 原来写的 `reedline` `PasteBurstHook` 由本行决定覆盖，P15-B38 照 `crossterm` 自己读键实现 Windows 粘贴连按；五台四段 + `challenge_mixed_unicode` + `key_release_filter` + `key_paste_rules` 全过（见代价和限制一节的运行链接）；Windows 只测了 `\r`（`\n` 归一成 `\r`）；默认编进去的包 62 个（不含可选对照 `reedline`）；锁文件里带着 `reedline` 时 85 个包；`serde_json` 没带进来 |
| T16 | 本机的 MCP 走 `rmcp`，一共六件 | 做不到的那几件自己写，同一条用例再试；`P15-C01` 照着写进 `link.rs` | `P15-D27` | 六件结论见 ADR-0033 |
| T19 | 两个小模型都真跑，依次看许可证、谁不过的平台少、分数、快慢 | 五个平台只选一个；选中的那个不过的平台（哪怕备选在那台能过），默认只按字找，另写一行 `off on: <编译目标>`，由 `P15-K06` 照着给默认。五台都不过，或者许可证两个都说不清：停下告诉 owner | `P15-K01` | 还没跑 |
| T17 | `monty 1.7.0` | `rquickjs 0.15.0`：30 段样本先改写成同义的 JS，同样四样再跑 | `P15-D36` | 还没跑 |
| T6 | `htmd 0.8.1` | `legible`，先测它的嵌套上限，同样 30 页再转一遍 | `P15-G05`，加库以前 | 还没跑 |
| T13 | 五个网页文件原样放 | 拿这五个打好的一个文件，三种浏览器再开一遍 | `P15-G08`，放文件以前 | 还没跑 |

- `rmcp` 的登录接不通真服务（试验 T7，`P15-C03`，要 owner 给账号）：走不通的那一步在 `login.rs` 里自己写，同样的用例再走一遍；自己写也走不通，停下告诉 owner。不改成“只给固定令牌”，靠登录的那几张卡和用例照旧。
- 别的库每个只在一两个文件里用，换掉不影响接口。

## 反例

- 有人为了省事给 `axum` 打开 `json` → CI 的依赖特性检查要红。
- 普通卡改了 `Cargo.toml` → 归属检查要红。
- 传来一万层嵌套的网页 → 那一页退回只去标签，字照样取得到，进程照常。

## 什么时候重看

- 任何一个库出了漏洞公告，或一年没有新版。
- 锁文件超过 350 个包。
