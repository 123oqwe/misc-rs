# ADR-0022 依赖和工具链定稿

## 1 状态

- 已定，2026-12-10。
- 生效：Phase 0（P0-1 把 Phase 0–1 的依赖全部钉进 `Cargo.toml` 和 `Cargo.lock`）。Phase 2、3 的依赖由各自的骨架卡（`P2-G01`、`P3-G01`）加并钉死（第 18 节）。

## 2 背景

- 执行者是便宜模型。依赖随手加、版本不钉，会在并行任务里同时出现不同版本和特性组合（EX F6）。
- 内核只许依赖 serde 和 serde_json，按包的依赖白名单由 CI 查（X14）。
- 同一个依赖被多个包用时，Cargo 取所有特性的并集（research-rust.md 2.7，已核实）。别的包开的特性会影响内核。
- 默认不往外发任何东西；TLS 用 rustls（SEC8、SEC10）。
- 本机原有的 rustc 是 1.95.0（research-rust.md 开头，`rustc --version` 实测）。原来的 `rust-version = "1.95"` 来由只是这个，没有任何使用方要它（N122）。
- 本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。
- 三个系统从 Phase 0 起正式支持（R0-5）：发布目标有 musl 静态、MSVC 静态 C 运行库，TLS 库 aws-lc 在 musl 和 MSVC 上能不能编还没核实（第 16 节 P0-6）。

## 3 决定

1. 定稿的依赖（第 18 节）：

| 包 | 版本和特性 | 用在哪 | 不选别的的理由 |
|---|---|---|---|
| async-trait | 0.1.92 | 六个接口（R1） | 原生 `async fn` 写在 trait 里还不能做 trait 对象；手写 `Pin<Box<dyn Future>>` 啰嗦；它生态最广，默认 `Send` |
| tokio | 1.54.1，特性以 `Cargo.toml` 为准 | 运行时、子进程、定时 | 事实标准；不引 tokio-util |
| serde | 1.0.230，特性以 `Cargo.toml` 为准（默认特性加 `derive`） | 全部序列化 | 事实标准；默认特性放进 no_std 的内核能编过（本机做过什么见第 15 节；X14） |
| serde_json | 1.0.157，特性以 `Cargo.toml` 为准（默认特性） | JSON | 默认的 Map 是 BTreeMap，顺序固定 |
| toml | 1.2.3 | 配置文件 | 已到 1.x |
| clap | 4.6.10，开 `derive` | 命令行参数 | 事实标准；`derive` 默认关，要显式开 |
| reqwest | 0.13.5，`default-features = false`，开 `rustls`、`stream`、`json`、`socks` | HTTP（Provider）；agent-std 里建客户端只有一个函数，每个模型条目一个客户端（STD1） | TLS 用 rustls；SSE 自己解析（D3）；`socks` 不带新依赖，lockfile 不变（5.7，见 ADR-0013） |
| process-wrap | 11.1.0，开 `tokio1`、`process-group`、`job-object`、`kill-on-drop` | 整组杀进程（Unix 进程组，Windows 作业对象）；类型按系统分，只在 `env/os_spawn.rs` 里用（X26） | 三个系统的进程树都包好了（D5）；它在 Unix 上“丢掉就杀”只杀直接子进程，本地 Env 自己包一层整组杀 |
| sha2 | 0.11.3 | 内容块的 hash | RustCrypto，纯 Rust |
| globset | 0.4.22，Phase 1，只给 agent-std | 权限档 `paths` 的通配，`literal_separator(true)`（G7）；Phase 2 的 grep、find、ls 也用它 | 拒绝规则是安全边界，通配匹配用久经使用的库，不手写 |
| regex | 1.13.2，Phase 1，只给 agent-std | `overflow_pattern`（G8） | 线性时间；和 `globset` 底下是同一批包，多一个几乎不加编译量 |
| unicode-normalization | 0.1.26，Phase 1，只给 agent-std | G7 路径比对前的 NFC | 标准库没有 NFC |
| dunce | 1.0.5，只给 agent-runtime（已经在 lockfile 里，是别的依赖带进来的；现在给运行时包直接用） | `os.rs` 的规范路径：Windows 上能写成普通路径就不带 `\\?\` 前缀（G7） | `std::fs::canonicalize` 在 Windows 上永远返回 `\\?\` 开头的路径 |
| grep-searcher、grep-regex、grep-matcher、ignore | Phase 2 的候选，只在本 ADR 里记，不放进 `[workspace.dependencies]`；P2-0 取能在选定工具链上编过的版本，加并钉死 | grep、find、ls（P2-1） | ripgrep 的库，认 `.gitignore`，不依赖外部程序 |
| similar | Phase 2 的候选（看过的版本 3.2.1），只在本 ADR 里记，不放进 `[workspace.dependencies]`；用到才加 | 文本 diff | 不预先加 |
| zeroize | Phase 3 的候选，版本 P3-0 定 | 保险箱的密钥类型（P3-12） | 不用 secrecy（ADR-0018） |

   - globset、regex、unicode-normalization 三个的版本由锁文件解析出来再钉死，以 `Cargo.toml` 为准。
   - G7 的“不分大小写”不另引库：用标准库的 `to_lowercase`，先 NFC 再转小写，规则里的写法和路径两边都这么做。

2. 只在 CI 里用：cargo-nextest（每个测试一个进程；doctest 另跑 `cargo test --doc`）、cargo-deny（许可证、漏洞、禁用依赖）。两者的版本在 `ci.yml` 里钉死：写 CI 的人给出版本，核实不了的记进 `docs/00-assumptions.md`（第 18 节、N77）。
3. 不引：

| 不引什么 | 理由 |
|---|---|
| rmcp | Phase 1 的 MCP 客户端自己写：执行模型不熟它的新接口，且要走 `Env` 起进程（D4）。Phase 3 接远程 MCP 和 OAuth 时再引 |
| eventsource-stream | SSE 自己写，带单条事件大小上限（D3） |
| tokio-util | 取消用运行时自己的小类型，包一个 `tokio::sync::watch`（R3） |
| thiserror（内核里） | 内核不引 |
| 任何 JSON Schema 库 | 内置工具用 serde 解析参数，解析不过就是参数不合法；MCP 工具由服务自己校验 |
| 任何 actor 框架 | 驱动循环就是一个任务加一个信箱 |
| secrecy | 两年没发版（P3-I） |
| tracing | 不在定稿清单里（N64）；要用的话在 ADR 里加 |
| `base64`（列成直接依赖） | 只用一个编码函数（`provider/shape.rs` 的 `base64`，标准字母表、带补齐），二十来行，用 RFC 4648 第 10 节的测试向量验。这个包现在只是间接依赖（跟着 reqwest 进了锁文件），列成直接依赖就要多钉、多维护一个版本。以后别处也要 base64 时改成直接依赖：只换这个函数体，测试不变 |
| 图片库（`image`、`imagesize` 这类） | 只要认类型和读宽高（PNG、JPEG、GIF、WebP），读文件头就够，不解码像素（`provider/image.rs`，spec `07-std-providers.md`）；`image` 会带进一批解码用的依赖 |
| YAML 库 | `SKILL.md` 开头只认一个子集，手写解析（STD5）：`键: 值` 的单行标量（可带单引号或双引号）、`\|` 和 `>` 开头的多行块、缩进的子项整体跳过；只取 `name`、`description`。超出子集的，这个 skill 跳过，记进 `Config.warnings`，`openagent list` 和 `doctor` 把它打出来 |

4. 内核的依赖白名单（X14）：`cargo tree -p agent-kernel -e normal --prefix none --locked` 的输出和 `crates/agent-kernel/deps.allow` 逐行比。现在是 11 个包：

```text
itoa memchr proc-macro2 quote serde serde_core serde_derive serde_json syn unicode-ident zmij
```

5. 全工作区不许开 `serde_json/preserve_order`，CI 查（X14）。
6. 工具链：`rust-toolchain.toml` 钉 1.100.1；工作区写 `rust-version = "1.100"`（Cargo 语义是最低 1.100.0）：仓库只承诺并在 CI 上验证钉的 1.100.1，不承诺 1.100.0 可编，CI 也不另在更老的版本上编（没有 `msrv` 作业，第 18 节、N122）。仓库不建 `clippy.toml`：没有要配的项，lint 都写在根 `Cargo.toml` 的 `[workspace.lints.*]` 里。四个包的清单写 `publish = false`（工作区写一处，各包 `publish.workspace = true`），不发布的包先标明，免得误发（第 16 节 P0-1）。执行机上跑 `tools/lane.sh` 的 bash 要 3.2 及以上（ADR-0021）。
7. Phase 3 的候选，到 `P3-G01` 时定版本再钉：SQLite 的绑定、ed25519 签名、zeroize、rmcp（第 18 节、O10）。P0-1 不钉它们；和别的 Phase 3 候选一致，zeroize 也不先写版本。
8. 文件锁用标准库 `std::fs::File::try_lock`，不引文件锁的库；锁上在日志旁边另放的锁文件 `<session_id>.lock` 上，不锁日志本身（D2，见 ADR-0015）。
   - 原来写的是“不用锁文件”。改的理由：Windows 的文件锁是强制的，锁住日志以后别的句柄连读都读不了（N119）。
9. 加依赖只能由骨架卡或 `trunk: true` 的卡做（`Cargo.toml`、`Cargo.lock` 是冻结文件，ADR-0021）。
10. `[workspace.dependencies]` 只留 Phase 0–1 用到的。依赖和工具链的细节以骨架的文件（`Cargo.toml`、`rust-toolchain.toml`）为准，第 18 节和本 ADR 跟着改（N77）。
11. TLS 库的退路（aws-lc 在某个目标上编不过时才用，编得过就不用）：换成 ring，三处一起改：reqwest 的特性换成 `rustls-no-provider`；加一个直接依赖 `rustls`（开 `ring`）；在建 HTTP 客户端的那一个函数里先装默认的加密实现（不装的话建客户端时 panic）。草稿里“只改根 `Cargo.toml` 一处”没有采用：只换特性不装实现，建客户端时 panic（第 18 节、N119）。
12. 版本号跟着 Phase 走（`0.0.x` 到 `0.3.x`，第 23 步过了是 `1.0.0`），工作区现在是 `0.0.1`；Cargo 里的版本只在为了发版的 PR 里改（第 16 节 P0-6，见 ADR-0023）。
13. 这一轮（设计期间）在本机做过的编译检查（第 15 节）：经 owner 同意、限速，用来验证交付的骨架；这是这一轮的例外，不是今后的做法。X8 本身不变：项目开发期间，owner 的这台机器不跑 cargo 的测试和构建。脚本 `full-check.sh` 在仓库外，不属于交付的仓库，执行模型用不到。三种跑法，都用仓库钉的工具链和完整依赖，只编译不运行：

| 跑法 | 查什么 | 为什么要它 |
|---|---|---|
| `check` | 整个工作区、全部目标（含测试）；测试依赖会把 `testkit` 特性带上 | 骨架整体编得过 |
| `bin` | 只查 agent-cli 的可执行文件这条链，不带测试依赖，`testkit` 是关的 | 抓“只因为测试把特性带上了才编得过”的代码，和这种配置下才出现的警告 |
| `OVERLAY_DIR` | 把一个目录盖到仓库副本上再查（`dryrun-check.sh`） | 试做代码用 |

   - 骨架定稿的标准：`check` 和 `bin` 都是 0 个错误、0 条警告。

## 4 候选

| 方案 | 是什么 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|---|
| A 接口不用 async-trait | 用 dynosaur 0.3.1，或手写 `Pin<Box<dyn Future + Send>>` | dynosaur 静态调用不装箱；手写零宏 | dynosaur 还是 0.x，Send 和泛型的处理官方页面没写；手写每个实现都要 `Box::pin` | 第 18 节理由；research-rust.md 第 1 节 |
| B 用现成的 MCP 和 SSE 库 | rmcp 3.13.0（`client` + `transport-child-process`）；eventsource-stream | 少写协议代码；rmcp 已有 discover 和 initialize 自动探测 | rmcp 4 周发 5 个版本、15 个非可选依赖（含 tokio-util、tracing）；eventsource-stream 2022 年后没发版，源码里没找到单事件上限 | D3、D4、N53 |
| C 内核里 serde 关默认特性 | `default-features = false`，只开 `alloc`（serde 的 no_std 配方） | 和 serde 官方 no_std 写法一致 | 别的包开了 `std` 会被合并进来，单独构建和整体构建特性不同 | 默认特性放进 no_std 的内核能编过（本机做过什么见第 15 节），少一处要查的配置（X14） |
| D 什么都不做 | 不钉版本，用到再加，不查白名单 | 前期省事 | 并行任务各加各的依赖；内核可能间接拉进 tokio | 违反 X2、X14、SEC10 |

## 5 理由和证据

1. async-trait 是能做 trait 对象的最省事写法。证据：research-rust.md 1.1–1.4（1.95 上 `dyn Trait` 里调 `async fn` 不能稳定使用，已核实官方页面，本机未编译）；1.6（async-trait 默认 Send，已核实）；1.7–1.8（dynosaur 页面没写 Send 约束）。
2. 不用 rmcp。证据：research-standards.md 第 2 节（3.13.0 发布于 2026-12-09，此前 4 周内还有 3.12.1、3.12.0、3.11.0、3.10.0；非可选依赖 15 个，含 tokio-util、tracing；LICENSE 在从 MIT 迁到 Apache-2.0，未取得同意的旧贡献仍为 MIT；已核）。
3. 不用 eventsource-stream。证据：research-rust.md 第 3 节表（0.2.3 发布于 2022-02-17，源码里没有找到单事件缓冲上限）。
4. 不引 tokio-util。证据：基线 R3（取消用 `tokio::sync::watch` 包一层就够）；research-standards.md 第 2 节显示 rmcp 也会带进 tokio-util，这是不引 rmcp 的附带好处（判断）。
5. 文件锁用标准库。证据：research-rust.md 5.11（`File::lock`、`try_lock` 自 Rust 1.89.0 稳定；Windows 上只用 append 打开会加锁失败，要带 read，已核实）。锁文件用读写方式打开（D2）。`File::lock` 在 Windows 上是强制锁、同一进程的第二个句柄也读不了被锁的范围，所以锁另放一个文件（基线第 16 节 P0-6“已经核实”、N119）。
6. 白名单写成传递闭包。证据：research-rust.md 2.14（调研时在临时工作区实测 `cargo tree`，只解析不编译：内核依赖就是这 11 个包，含 derive 宏栈）。
7. 禁 `preserve_order`。证据：research-rust.md 2.9（实测：单独构建内核和 `--workspace` 构建得到不同的特性集合）、2.11（开了 `preserve_order`，`Map` 的遍历顺序变成插入序，源码）。
8. reqwest 用 rustls。证据：research-rust.md 第 3 节表（0.13 起 rustls 是默认，`rustls` 特性 = aws-lc-rs + rustls-platform-verifier，已核实）。aws-lc 在 musl 和 MSVC 上能不能编没核实，所以留 ring 的退路（基线第 16 节 P0-6“没核实的”、第 18 节）。
9. grep 系列的版本要按工具链选。证据：research-rust.md 第 3 节表（grep-searcher 0.1.18、grep-regex 0.1.15、grep-matcher 0.1.10 的 MSRV 是 1.96，超出本机 1.95，已核实）。它们只在 agent-std（Phase 2）用；工作区现在只承诺 1.100.1（N122），MSRV 1.96 不构成约束，P2-0 照样按钉死的工具链选版本。
10. 工具链钉 1.100.1。证据：research-standards.md 10.2（三种托管镜像都预装 Rust/Cargo 1.100.1，已核）；research-rust.md 第 3 节表（cargo-deny 0.22.3 的 MSRV 是 1.95.0，cargo-nextest 0.9.152 的 MSRV 是 1.91，已核实）。
11. similar 的许可证只有 Apache-2.0（research-rust.md 第 3 节表，已核实）：用到时 cargo-deny 的许可证清单要放行它（判断）。
12. 不再承诺 1.95。证据：1.95 的来由只是本机原来的 rustc 版本（本 ADR 第 2 节），基线和各份 spec 里没有任何使用方要求更老的工具链（N122）。没人要的兼容承诺会一直卡住内核和运行时能用的写法，还多一个执行模型要过的 CI 作业（`msrv`）（判断）。

## 6 后果

- 好的：依赖在 Phase 0 一次钉死，并行任务不碰；内核依赖的任何变化都会让 CI 变红。
- 坏的：MCP 客户端和 SSE 解析要自己写、自己维护；async-trait 每次调用装箱一次（research-rust.md 第 1 节表，调用不在热路径时可以接受，判断）。
- 对后面 phase：Phase 3 引 rmcp 时要重新看它的依赖重量和许可证；SQLite 和签名库在 `P3-G01` 之前写 ADR 定。
- 改掉的旧决定：v1.1 候选里的 tracing 去掉（N64，缩水）；eventsource-stream、rmcp 从候选改成不引（N53）；工具链从“钉 GitHub runner 当时的 stable”改成钉 1.100.1，grep 系列从 `[workspace.dependencies]` 挪成 Phase 2 的候选，nextest 和 deny 的版本在 `ci.yml` 里钉死（N77）；Phase 1 加 globset、regex、unicode-normalization，`[workspace.dependencies]` 去掉 grep-searcher、grep-regex、grep-matcher、ignore、similar 五个 Phase 2 候选，不加 YAML 库（第 18 节）；zeroize 原来钉 1.9.2，现在和别的 Phase 3 候选一样由 P3-0 定版本（第 18 节）；本机检查原来是去掉 std、cli 的外部依赖、用本机 1.95 编，现在用钉死的 1.100.1 和完整依赖编整个工作区（第 15 节）。
- 这一轮改掉的（先写原来的说法）：
  - reqwest 原来只开 `rustls`、`stream`、`json`；现在加 `socks`（N120）。
  - D2 原来“不用锁文件”；现在锁上在锁文件上（N119）。
  - `dunce` 原来只是间接依赖；现在是 agent-runtime 的直接依赖（G7、N119）。
  - 工作区版本原来是 `0.1.0`；现在是 `0.0.1`，跟着 Phase 走（N119）。
  - TLS 的退路是新加的（N119）。
  - P0-1 原来列着 `clippy.toml`；现在不建，没有要配的项（第 16 节 P0-1、N122）。四个包的清单写 `publish = false`（N112、N122）。
  - 工具链原来写 `rust-version = "1.95"`，内核和运行时（不带 `testkit` 特性）要能在 1.95 上编过，CI 有 `msrv` 作业（N77、N106）；现在 `rust-version = "1.100"`，只承诺仓库钉的 1.100.1，`ci.yml` 删 `msrv` 作业，必过的检查 13 项 → 12 项（第 18 节、N122）。理由：来由只是本机原来的 rustc 是 1.95，没有任何使用方要它；没人要的兼容承诺会一直卡住内核和运行时能用的写法，还多一个执行模型要过的作业。代价：以后真有人要在更老的工具链上用这几个包，要重新定 `rust-version`、加回一个作业。

## 7 什么时候重新考虑

- Rust 稳定版能在 `dyn Trait` 里直接调 `async fn`（research-rust.md 1.2：2026 目标只承诺定设计）。
- 自己写的 SSE 或 MCP 客户端在对 pi 的成绩表、A6 里反复出协议错误。
- 某个钉死的依赖出了安全通告（cargo-deny 报红）。
- 要升级 `rust-toolchain.toml` 钉的版本，或 P2-0 选定的 grep 系列在钉死的工具链上编不过。
- 出现要在比 1.100.1 更老的工具链上用这几个包的使用方时（N122：现在没有，`rust-version` 只写 1.100）。
- 要加日志或追踪输出时（N64：要用 tracing 先在 ADR 里加）。
