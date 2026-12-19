# Rust 技术事实核查笔记（2026-12-10）

范围：一个四 crate 的 Rust workspace（纯 no_std+alloc 状态机、异步运行时、默认实现、CLI）。本机 rustc 1.95.0 / cargo 1.95.0（`rustc --version` 实测）。

方法与约束：
- 所有结论只来自一手来源：官方文档、官方仓库源码、crates.io 注册表（`cargo info` 与 crates.io API）。每行都写来源。
- 没有运行 `cargo build/test/check`。为了验证依赖图与 feature 合并，在 scratchpad 建了一个临时 workspace，只运行了 `cargo tree`（只解析、不编译）。
- 标记说明：【已核实】= 打开过一手来源；【源码】= 读了对应版本或 master 的源码；【实测】= 本机 `cargo tree` 或 `cargo info` 的输出；【未核实】= 没有找到一手来源，不能当事实用；【推断】= 由已核实事实推出，不是来源原文。
- 查询里没有出现任何人名、公司名或私有项目名。

---

## 0. 对「三处过度设计」的结论摘要（只用本次核实的事实）

| 论点 | 本次事实能支持什么 | 结论 |
|---|---|---|
| 1. 砍掉 kernel 的 no_std | 2026 年的栈对 no_std+alloc 很友好：`core::error::Error` 自 1.81 稳定；thiserror 2.0 支持 `default-features=false`；serde/serde_json 只需 `alloc` feature。代价主要是：不能用 HashMap（但 serde_json 默认 Map 本来就是 BTreeMap，更利于确定性）、要写 `extern crate alloc`。真正的陷阱不是「写得痛苦」，而是 feature 合并（见 §2.5）。| 「写得痛苦」被高估；「只要禁 I/O 就够」低估了 no_std 提供的编译期强制力。折中方案见推荐 2。|
| 2. 合并 kernel 与 runtime | 一个 crate 内不能让不同模块使用不同的 clippy 禁用清单：clippy.toml 按 crate 目录查找（见 §4.1）。拆 crate 时，kernel 根本没有 tokio 依赖，由 Cargo 依赖图强制；合并后只能靠 `cargo-modules` 画图或人工评审。| 合并会丢掉「零成本的机械强制」。除非胶水代码被证明很重，否则不建议合并。属于取舍，不是事实问题。|
| 3. 推迟 4 个跨进程钩子 | 这一条是协议设计问题，不是 Rust 事实问题，本次核查范围内没有一手来源可以裁决。【未核实】| 不下结论，交给设计评审。|

---

## 1. async fn in trait 与 dyn（Rust 1.95）

| # | 事实 | 来源（URL） | 版本/日期 | 状态 |
|---|---|---|---|---|
| 1.1 | `async fn` in trait 自 Rust 1.75 稳定，但含 `async fn` 或 `-> impl Trait` 的 trait 不是 dyn 兼容的：原文 “Traits that use `-> impl Trait` and `async fn` are not object-safe.” | https://blog.rust-lang.org/2023/12/21/async-fn-rpit-in-traits/ | Rust 1.75 发布博客（2023-12-21）| 已核实 |
| 1.2 | 2026–2027 项目目标页仍写 “traits with async methods are not dyn-compatible”，现有变通办法是静态分发、手写 `Pin<Box<dyn Future>>`、async-trait、dynosaur；该目标只要求「2026 年确定设计」，不要求实现或稳定化。目标状态 Accepted。 | https://goals.rust-lang.org/2026/afidt-box.html | 页面读取于 2026-12-10 | 已核实 |
| 1.3 | 夜间 feature `async_fn_in_dyn_trait`（“Allows async functions to be called from `dyn Trait`”）仍是不稳定特性，跟踪 issue #133119。 | https://doc.rust-lang.org/nightly/unstable-book/language-features/async-fn-in-dyn-trait.html | nightly 文档，读取于 2026-12-10 | 已核实 |
| 1.4 | 因此在 1.95 上，`dyn Trait` 里调用 `async fn` 的 trait 不能稳定使用。本机没有编译验证（任务禁止跑 cargo），结论来自 1.2 与 1.3 两个官方页面。 | 同 1.2、1.3 | — | 已核实（官方页面）/ 本机未编译 |
| 1.5 | 公共 trait 里写裸 `async fn` 会触发警告：“use of `async fn` in public traits is discouraged as auto trait bounds cannot be specified”；不加 Send 约束时，用户 `tokio::spawn` 会报 “future cannot be sent between threads safely”。 | https://blog.rust-lang.org/2023/12/21/async-fn-rpit-in-traits/ | 同 1.1 | 已核实 |
| 1.6 | async-trait 0.1.92（2026-08-08，MIT OR Apache-2.0，MSRV 1.71）：把 async 方法改写成返回 `Pin<Box<dyn Future + Send + 'async_trait>>`；默认 Send，要求 `Self: Sync`；用 `#[async_trait(?Send)]` 去掉。文档明确写 1.75 的稳定化 “did not include support for using traits containing async functions as `dyn Trait`”。 | https://docs.rs/async-trait/latest/async_trait/ ；crates.io API | 0.1.92 | 已核实 |
| 1.7 | dynosaur 0.3.1（2026-07-03，MIT OR Apache-2.0，MSRV 1.84）：给 trait 加 `#[dynosaur::dynosaur(DynNext = dyn(box) Next)]`，生成 `DynNext` 类型，用 `DynNext::new_box(value)` 包装；返回 `impl Trait` 的方法在动态调用时装箱、静态调用时不装箱。 | https://docs.rs/dynosaur/latest/dynosaur/ ；https://github.com/spastorino/dynosaur ；crates.io API | 0.3.1 | 已核实 |
| 1.8 | dynosaur 的页面没有说明 Send 约束、泛型 trait、`where Self: Sized` 的处理方式。 | 同 1.7 | — | 页面未写，不要凭记忆补 |
| 1.9 | trait-variant 0.1.3（2026-07-22，MSRV 1.75）：官方博客称计划在它里面提供动态分发工具（“We plan to provide utilities that enable dynamic dispatch in an upcoming version of the `trait-variant` crate”）。本次没有核实 0.1.3 是否已经提供 dyn 支持。 | 博客 URL 同 1.1；crates.io API | 0.1.3 | 部分已核实；dyn 能力未核实 |

公共插件式 trait API 的取舍：

| 方案 | 版本 | 优点 | 缺点 | 适用 |
|---|---|---|---|---|
| async-trait | 0.1.92 | 生态最广，写法最简单，默认 Send；每次调用装箱一次 | 宏展开让错误信息难读；每次调用一次堆分配；方法签名在 rustdoc 里是装箱后的样子 | 插件 trait 数量多、调用不在热路径 |
| 手写 `Pin<Box<dyn Future<Output=..> + Send + '_>>` | 无依赖 | 零宏、签名即文档、最稳定（不依赖第三方宏演进） | 每个实现者都要自己 `Box::pin(async move {..})`，样板多 | 公共 API 面很小且要长期稳定（例如 Model、Tool、Env 三五个 trait）|
| dynosaur | 0.3.1 | 保留原生 `async fn` 写法，静态分发零开销，动态时才装箱 | 版本仍是 0.x；要多记一个 `DynXxx` 类型；Send 与泛型细节官方页面没写 | 想要「静态为主、偶尔 dyn」且接受 0.x 依赖 |
| 等原生 dyn async | 未稳定 | — | 2026 目标只承诺「定设计」，不承诺落地时间（1.2）| 不要等 |

---

## 2. no_std + alloc

| # | 事实 | 来源（URL） | 版本/日期 | 状态 |
|---|---|---|---|---|
| 2.1 | serde 要用于 no_std，需关闭默认的 `std` feature：`serde = { version = "1.0", default-features = false }`；需要 `String`/`Vec` 等堆类型时开 `alloc`；derive 在 no_std crate 里照常可用（开 `derive` feature）；无 alloc 时无法反序列化 untagged enum。 | https://serde.rs/no-std.html | 页面读取于 2026-12-10 | 已核实 |
| 2.2 | serde 1.0.230（2026-12-08）feature：`default=[std]`、`std`、`alloc`、`derive`、`rc`、`unstable`。serde_core 的注释：`std` 才提供 `Vec<T>`/`HashMap<K,V>` 等标准库类型的 impl；`alloc` 提供 String、Box、Vec、Cow；`rc` 才给 Rc/Arc 实现。 | `cargo info serde`；https://raw.githubusercontent.com/serde-rs/serde/master/serde_core/Cargo.toml | serde 1.0.230 / serde_core 1.0.230 | 实测 + 源码 |
| 2.3 | serde_json 1.0.157（2026-12-07）：`default=[std]`；`alloc` 与 `std` 二选一必须开一个，否则编译报错；官方 no_std 配方：`default-features=false, features=["alloc"]`。 | https://docs.rs/serde_json/latest/serde_json/#no-std-support ；lib.rs 源码 `compile_error!` 段 | 1.0.157 | 已核实 + 源码 |
| 2.4 | no_std 下 serde_json 缺少的 API：`from_reader`、`to_writer`、`to_writer_pretty`、`Serializer`（均在 `#[cfg(feature="std")]`）、`From<Error> for io::Error`、`Error::io_error_kind`；保留 `from_str`/`from_slice`/`to_string`/`to_vec`/`Value`/`Map`。 | https://raw.githubusercontent.com/serde-rs/json/master/src/lib.rs 与 error.rs（master，Cargo 版本 1.0.157） | master | 源码 |
| 2.5 | `core::error::Error` 自 Rust 1.81.0 稳定（页面标 “1.81.0”）；`Error::provide` 仍是 nightly（`error_generic_member_access`）。1.95 可直接用。 | https://doc.rust-lang.org/stable/core/error/trait.Error.html | 稳定文档，读取于 2026-12-10 | 已核实 |
| 2.6 | thiserror 2.0.21（2026-09-23，MSRV 1.77）：2.0.0 发布说明写明可通过关闭默认 `std` feature 去掉对标准库的依赖：`thiserror = { version = "2", default-features = false }`。 | https://github.com/dtolnay/thiserror/releases/tag/2.0.0 ；crates.io API | 2.0.0 说明；2.0.21 | 已核实 |
| 2.7 | feature 合并规则：同一依赖被多个包使用时，Cargo 取所有 feature 的并集；feature 应当是「可加」的。因此 workspace 里别的 crate 开启 `serde/std` 时，kernel 里的 serde 也带 `std`。 | https://doc.rust-lang.org/cargo/reference/features.html | 读取于 2026-12-10 | 已核实 |
| 2.8 | 多个 `-p` 或 `--workspace` 时，所有被选中包的依赖 feature 一起合并；官方原文建议「想避免合并就分开多次调用 cargo」。 | https://doc.rust-lang.org/cargo/reference/resolver.html | 读取于 2026-12-10 | 已核实 |
| 2.9 | 本机实测（临时 workspace：kernel = serde(default-features=false, alloc+derive) + serde_json(alloc)；rt 依赖 kernel + serde_json(preserve_order, 默认 std) + tokio）：`cargo tree -p kernel -e features` 里 serde_json 只有 `alloc`；`cargo tree --workspace -e features -i serde_json` 里同时出现 `std`、`preserve_order`、`indexmap`。即「单独构建 kernel」和「`--workspace` 构建」得到不同的 feature 集合。 | scratchpad 临时 workspace，`cargo tree` 输出，2026-12-10；resolver = "3" | cargo 1.95.0 | 实测 |
| 2.10 | serde_core 的 `Error` 文档：serde 的 `ser::Error`/`de::Error` 在 serde 开 `std` 时要求 `std::error::Error` 作为 supertrait。给自定义 serde 错误类型只写 `impl core::fmt::Display` 而不提供 Error impl，在 `std` 被别处合并开启后会编译失败；官方给的 no_std 兼容写法是 `impl serde::ser::StdError for MyError {}`（或自己加 `std` feature）。 | https://raw.githubusercontent.com/serde-rs/serde/master/serde_core/src/std_error.rs | master（serde_core 1.0.230）| 源码 |
| 2.11 | serde_json 的 Map 默认由 `BTreeMap` 支撑（键有序）；开 `preserve_order` 改用 `IndexMap`（保留插入序）。`preserve_order` 会连带启用 `indexmap` 与 `foldhash`。同一进程里 feature 是全局合并的，任何一个依赖开了它，`Map` 的迭代顺序就变成插入序，且 `remove` 变成 `swap_remove` 语义。 | https://raw.githubusercontent.com/serde-rs/json/master/src/map.rs（`type MapImpl = BTreeMap` / `IndexMap`）；https://docs.rs/serde_json/latest/serde_json/map/struct.Map.html | master / docs | 源码 + 已核实 |
| 2.12 | 对 kernel 的影响：若 kernel 用 `Value` 做哈希/签名/快照比较，且别处开了 `preserve_order`，同一份数据序列化出的键顺序会随合并结果变化。解决：kernel 不依赖 `Value` 的迭代顺序，或用自有 `BTreeMap` 结构体；并在 CI 里用 `cargo tree --workspace -e features -i serde_json` 断言没有 `preserve_order`。 | 由 2.9、2.11 推出 | — | 推断 |
| 2.13 | `cargo tree` 行为：`-p` 指定包；`-e` 可选 `normal/build/dev/all/features/no-proc-macro/no-normal/...`，默认 `normal,build,dev`；`normal` 等不能与 `no-normal` 等混用，但 `no-proc-macro` 可以单独附加；`--target` 默认只显示宿主平台依赖，`--target all` 才包含全部平台；`--prefix none` 输出平铺列表；`--format "{p} {f}"` 可带 feature；`--locked` 在锁文件需要变化时报错。 | https://doc.rust-lang.org/cargo/commands/cargo-tree.html | 读取于 2026-12-10 | 已核实 |
| 2.14 | 本机实测依赖清单（kernel 只依赖 serde+serde_json，resolver 3）：`cargo tree -p kernel -e normal --prefix none` 显示 itoa 1.0.19、memchr 2.8.4、proc-macro2 1.0.107、quote 1.0.47、serde 1.0.230、serde_core 1.0.230、serde_derive 1.0.230（proc-macro）、serde_json 1.0.157、syn 3.0.10、unicode-ident 1.0.27、zmij 1.0.23。加 `-e normal,no-proc-macro` 后只剩 itoa、memchr、serde、serde_core、serde_json、zmij。所以「只依赖 serde 和 serde_json」的白名单必须写成传递闭包，并把 derive 宏栈（serde_derive/syn/quote/proc-macro2/unicode-ident）单独列为 proc-macro 类。 | 临时 workspace 的 `cargo tree` 输出，2026-12-10 | cargo 1.95.0 | 实测 |
| 2.15 | `cargo tree` 不编译，只解析锁文件与依赖图（实测未触发编译）；但官方页面没有明说「不会编译」，是我从命令行为和实测推出的。 | 同 2.13；实测 | — | 推断 + 实测 |
| 2.16 | cargo-deny 0.22.3 的 `[bans]`：`deny` 列表、`wrappers`（只允许列出的 crate 直接依赖被禁止的 crate，其余传递依赖仍被拒绝）、`allow` 非空时「未列出的 crate 全部拒绝」、`allow-workspace`、`skip`/`skip-tree`、`multiple-versions`。可以用 `deny=[{name="tokio", wrappers=["agent-runtime"]}]` 防止 kernel 间接依赖 tokio。 | https://embarkstudios.github.io/cargo-deny/checks/bans/cfg.html | 读取于 2026-12-10 | 已核实 |
| 2.17 | cargo-deny 的 allow 是全图级别的，不是按 crate 的；按单个 crate 做白名单，需要用 `cargo tree -p kernel ...` 或 `cargo metadata` 脚本比对，或者用 `wrappers` 逐个禁。 | 由 2.16 推出（页面未提「按 crate」）| — | 推断 |

---

## 3. 各 crate 清单（版本、许可、MSRV、发布日期、默认 feature、一句话判断）

数据来源：`cargo info <crate>`（注册表）与 crates.io API `https://crates.io/api/v1/crates/<crate>/<version>`，查询日 2026-12-10。本机 rustc 1.95.0，下表 MSRV 高于 1.95 的已标红字「超出本机」。

| crate | 最新稳定版 | 许可 | MSRV | 最后发布 | 默认 feature | 一句话判断 |
|---|---|---|---|---|---|---|
| tokio | 1.54.1 | MIT | 1.85 | 2026-10-21 | `default = []`（空）；`full` 要手动开 | 事实标准运行时。按需开 `rt`、`rt-multi-thread`、`macros`、`process`、`sync`、`time`、`io-util`、`fs`，不要无脑 `full`。 |
| reqwest | 0.13.5 | MIT OR Apache-2.0 | 1.85 | 2026-09-08 | `default-tls`（= `rustls`）、`charset`、`http2`、`system-proxy` | 0.13 起 rustls 是默认；`rustls` feature = aws-lc-rs + rustls-platform-verifier。不开 native-tls 就是默认行为；加 `stream`、`json`。|
| rustls | 0.23.48（0.24.0-dev.3 是预发布，不要选） | Apache-2.0 OR ISC OR MIT | 1.71 | 2026-12-03 | `aws_lc_rs`、`std` 等（默认用 aws-lc-rs）；可选 `ring`、`fips`、`custom-provider` | 一般不直接依赖，由 reqwest 带入；要换 provider 才直接配置。 |
| eventsource-stream | 0.2.3 | MIT OR Apache-2.0 | 未声明 | 2022-02-17 | `std` | 与 HTTP 客户端无关，`bytes_stream().eventsource()` 即可；处理 BOM、CRLF；仓库最后推送 2024-08，近四年无新版；源码里没有找到单事件缓冲上限。 |
| reqwest-eventsource | 0.6.0 | MIT OR Apache-2.0 | 未声明 | 2024-03-29 | — | 依赖 `reqwest ^0.12`，与 reqwest 0.13 并存会引入两份 reqwest，不建议。 |
| reqwest-sse | 0.2.0 | MIT | 未声明 | 2026-05-08 | — | 依赖 `reqwest ^0.13`（http2, stream）、tokio、tokio-stream、tokio-util、async-stream；较新但很小众（仓库 6 星）。 |
| sse-stream | 0.3.0 | MIT OR Apache-2.0 | 未声明 | 2026-09-18 | — | 面向 http body 与 SSE 流互转，较新；未深入核实。 |
| eventsource-client | 0.18.2 | Apache-2.0 | 1.95.0（0.18.0 版）| 2026-11-16 | — | 完整客户端（自带重连等），比「只要解析器」重；未深入核实。 |
| serde | 1.0.230 | MIT OR Apache-2.0 | 1.71 | 2026-12-08 | `std` | 必选；kernel 里 `default-features=false, features=["alloc","derive"]`。 |
| serde_json | 1.0.157 | MIT OR Apache-2.0 | 1.71 | 2026-12-07 | `std` | 必选；kernel 里 `default-features=false, features=["alloc"]`；传递依赖含 zmij、itoa、memchr。 |
| toml | 1.2.3+spec-1.1.0 | MIT OR Apache-2.0 | 1.85 | 2026-11-25 | `std`、`serde`、`parse`、`display` | 配置文件解析；已到 1.x。 |
| clap | 4.6.10 | MIT OR Apache-2.0 | 1.85 | 2026-11-24 | `std`、`color`、`help`、`usage`、`error-context`、`suggestions`；`derive` 默认关闭 | CLI 解析；用 derive 要显式开 `derive`。 |
| async-trait | 0.1.92 | MIT OR Apache-2.0 | 1.71 | 2026-08-08 | 无 | 见 §1。 |
| dynosaur | 0.3.1 | MIT OR Apache-2.0 | 1.84 | 2026-07-03 | — | 见 §1。 |
| thiserror | 2.0.21 | MIT OR Apache-2.0 | 1.77 | 2026-09-23 | `std` | 库里的错误枚举首选；kernel 需关默认 feature。 |
| anyhow | 1.0.105 | MIT OR Apache-2.0 | 1.68 | 2026-11-23 | `std` | 只在 CLI/二进制层使用，库的公共 API 不要返回 anyhow。 |
| tracing | 0.1.44 | MIT | 1.65.0 | 2025-12-18 | `std`、`attributes` | 日志/追踪标准选择；最后发布距今约一年，仍是 0.1 线。 |
| process-wrap | 11.1.0 | Apache-2.0 OR MIT | 1.88.0 | 2026-12-09（昨天）| `creation-flags`、`job-object`、`kill-on-drop`、`process-group`、`process-session`；`std`/`tokio1` 要手动开 | 子进程树管理，见下面 3.1。 |
| tokio-util | 0.7.20 | MIT | 1.85 | 2026-10-09 | `default = []` | 取消令牌 `CancellationToken`、编解码、`io` 工具；按需开 feature。 |
| futures | 0.3.34 | MIT OR Apache-2.0 | 1.71 | 2026-08-11 | `std`、`async-await`、`executor` | 只需要 `Stream`/`StreamExt`/`BoxFuture` 时可改用 `futures-util` 或 `futures-core` 减少依赖。 |
| sha2 | 0.11.3 | MIT OR Apache-2.0 | 1.88 | 2026-11-30 | `alloc`、`oid` | RustCrypto 纯 Rust；0.11 线较新，API 与旧 0.10 有差异。 |
| fs4 | 1.1.1 | MIT OR Apache-2.0 | 1.75.0 | 2026-12-02 | `sync` | 文件锁；但 Rust 1.89 起标准库已有 `File::lock`（见 §5），本机 1.95 可不引依赖。 |
| fd-lock | 4.0.4 | MIT OR Apache-2.0 | 未声明 | 2025-03-10 | — | 同上，标准库已覆盖，最后发布 2025-03。 |
| tempfile | 3.27.0 | MIT OR Apache-2.0 | 1.63 | 2026-03-11 | `getrandom` | 测试与原子写（临时文件 + rename）常用。 |
| ignore | 0.4.35 | Unlicense OR MIT | 1.88 | 2026-11-22 | 无 | 遵守 .gitignore 的目录遍历（ripgrep 同源）。 |
| globset | 0.4.22 | Unlicense OR MIT | 1.88 | 2026-11-22 | `log` | 多 glob 同时匹配。 |
| grep-searcher | 0.1.18 | Unlicense OR MIT | **1.96（超出本机 1.95）** | 2026-11-22 | 无 | 行级搜索库；0.1.17（2026-07-15）未声明 MSRV。本机 rustc 1.95.0 需锁 0.1.17。 |
| grep-regex | 0.1.15 | Unlicense OR MIT | **1.96（超出本机 1.95）** | 2026-11-22 | 无 | 同上；前一版 0.1.14（2025-10-16）未声明 MSRV。grep-matcher 0.1.10 同为 1.96，前一版 0.1.9。 |
| similar | 3.2.1 | Apache-2.0 | 1.85 | 2026-10-24 | `std`、`text` | 文本 diff（给 edit 工具生成 unified diff）。注意许可仅 Apache-2.0。 |
| rusqlite | 0.43.0 | MIT | 1.89.0 | 2026-11-15 | `cache`、`ffi-sqlite-wasm-rs` | 开 `bundled` 会编译内置 SQLite（需要 C 编译器）；依赖 libsqlite3-sys 0.40.0（2026-11-11，MSRV 1.88）。 |
| secrecy | 0.10.3 | Apache-2.0 OR MIT | 1.60 | 2024-10-09 | 无 | 包装密钥，Debug 不打印、drop 时清零；两年没发新版。 |
| zeroize | 1.9.2 | Apache-2.0 OR MIT | 1.85 | 2026-11-17 | `alloc` | 安全清零。 |
| ed25519-dalek | 3.0.0 | BSD-3-Clause | 1.85 | 2026-07-06 | `fast`、`zeroize` | 签名/验签（审计日志防篡改）；已到 3.0 大版本，注意与 2.x 的 API 差异。 |
| cargo-deny | 0.22.3 | MIT OR Apache-2.0 | 1.95.0 | 2026-12-03 | — | 许可/来源/重复版本/禁用依赖检查；MSRV 恰好等于本机 1.95.0。 |
| cargo-nextest | 0.9.152 | Apache-2.0 OR MIT | 1.91 | 2026-11-13 | `default-no-update`、`self-update` | 每个测试一个进程；官方设计页没有谈 doctest，doctest 仍需 `cargo test --doc`（【推断】，nextest 页面未提）。 |
| insta | 1.49.0 | Apache-2.0 | 1.66.0 | 2026-10-03 | `colors` | 快照测试；需要 `cargo-insta` 工具审阅快照。 |
| proptest | 1.12.0 | MIT OR Apache-2.0 | 1.88 | 2026-10-10 | `std`、`fork`、`timeout`、`bit-set` | 属性测试；`fork` 默认开启，在 Windows 上更慢。 |
| wiremock | 0.6.5 | MIT/Apache-2.0 | 未声明 | 2025-08-24 | — | ResponseTemplate 只有整包 body（`set_body_*`）与固定延迟，文档没有分块流式或中途断连能力。 |
| httpmock | 0.9.0 | MIT | 1.88.0 | 2026-10-20 | `cookies` | 同样只有整包 body 与固定 `delay`，文档没有流式。 |
| assert_cmd | 2.2.2 | MIT OR Apache-2.0 | 1.85 | 2026-05-11 | — | 跑二进制并断言。 |
| escargot | 1.0.1 | MIT OR Apache-2.0 | 1.85 | 2026-10-18 | — | 在测试里调用 cargo 构建别的 workspace 成员的二进制。 |
| cargo-modules | 0.28.0 | MPL-2.0 | **1.98.0（超出本机）**；0.27.0 为 1.95.0 | 2026-10-18 | — | 模块级依赖图；用 rust-analyzer 库加载项目（见 §4.4）。 |

3.1 process-wrap 11.1.0 的进程组/作业对象到底做什么（源码阅读）：

| wrapper（feature） | Unix | Windows | 来源 |
|---|---|---|---|
| `ProcessGroup`（`process-group`）| `setpgid` 把子进程放入新进程组或指定 PGID；返回的 `ProcessGroupChild` 的 `start_kill` 对整个组调用 `killpg(pgid, SIGKILL)`；`wait` 会循环回收组内全部进程，避免僵尸 | 无（文档说 Windows 进程组要用 `CreationFlags::NEW_PROCESS_GROUP` 与/或 `JobObject`） | https://raw.githubusercontent.com/watchexec/process-wrap/main/README.md ；本机注册表源码 `process-wrap-11.1.0/src/tokio/process_group.rs` |
| `ProcessSession`（`process-session`）| `setsid`：新建会话 + 新进程组并成为 leader；与 `ProcessGroup` 复用同一个 child wrapper，二者不要叠加 | 无 | 同上，`process_session.rs` |
| `JobObject`（`job-object`）| 无 | 创建 Windows Job Object 并把子进程放进去，语义类比 Unix 进程组/cgroup；`TerminateJobObject` 终止整个作业；当开启 `kill-on-drop` 时设置 `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`；与 `CreationFlags` 可任意先后注册，内部处理「为了分配作业而临时挂起」与用户显式 `CREATE_SUSPENDED` 的区别 | `src/windows.rs`（`TerminateJobObject`、`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`）；`src/tokio/job_object.rs` 文档注释 |
| `KillOnDrop`（`kill-on-drop`）| 通用 shim，让各 wrapper 处理 drop 时杀进程 | 同左 | README |
| `CreationFlags`（`creation-flags`）| 无 | 设置 Windows 进程创建标志的 shim | README |
| 限制 | 子进程若自己再 `setsid`/`setpgid`，会脱离进程组，`killpg` 杀不到（【推断】，源码里没有处理逃逸）| 作业对象默认包含后代；是否允许 breakaway 源码里没有看到 `BREAKAWAY` 相关设置（grep 无结果）| — |

---

## 4. 工具链事实

### 4.1 clippy 的 disallowed-*（按 crate 配置）

| # | 事实 | 来源 | 状态 |
|---|---|---|---|
| 4.1.1 | 配置文件名 `clippy.toml` 或 `.clippy.toml`；查找顺序：`CLIPPY_CONF_DIR` → `CARGO_MANIFEST_DIR` → 当前目录；所选目录里没有就逐级向上父目录查找，直到文件系统根。 | https://doc.rust-lang.org/clippy/configuration.html | 已核实 |
| 4.1.2 | 因为 clippy 编译每个 crate 时 `CARGO_MANIFEST_DIR` 是该 crate 的目录，所以在每个 crate 目录放各自的 `clippy.toml` 就能让不同 crate 有不同的禁用清单；没有自己的文件的 crate 会向上找到 workspace 根的文件。官方页面没有明说 workspace 场景，这是从查找规则推出的。 | 同 4.1.1 | 推断 |
| 4.1.3 | `disallowed-methods`、`disallowed-types`、`disallowed-macros` 都用「完整路径」，每项可以是字符串或带 `path`、`reason`、`replacement`（methods/types）、`allow-invalid` 的内联表；这些 lint 默认 warn，但只有配置里有条目才触发。 | clippy master 源码 `clippy_lints/src/disallowed_items.rs` 与 `disallowed_macros.rs` 的文档注释；https://raw.githubusercontent.com/rust-lang/rust-clippy/master/book/src/lint_configuration.md | 源码 |
| 4.1.4 | 在 clippy master 里，methods/types/fields 的实现已合并进 `disallowed_items.rs`；`disallowed_fields` 标注 `clippy::version = "1.95.0"`（新增）。配置键仍是 `disallowed-methods`、`disallowed-types`、`disallowed-macros`、`disallowed-fields`。 | 同 4.1.3 | 源码（master，非 1.95.0 tag）|
| 4.1.5 | 配置项是「列出具体条目」，文档里没有按模块通配（例如 `std::fs::*`）的写法；要禁一个模块，需要把用到的函数/类型逐个列出。 | 同 4.1.3（页面未出现通配语法）| 页面未写，视为不支持 |
| 4.1.6 | 同一个 crate 内无法让不同模块使用不同清单，只能用 `#[allow(clippy::disallowed_methods)]` 在模块或函数上豁免。 | 由 4.1.1 推出 | 推断 |
| 4.1.7 | `[workspace.lints]`：根 `Cargo.toml` 里定义，成员里写 `[lints] workspace = true` 继承；Cargo 从 1.74 起识别。官方页面没有说明成员能否在继承之外再覆盖单条 lint。 | https://doc.rust-lang.org/cargo/reference/workspaces.html#the-lints-table | 已核实（覆盖规则未核实）|
| 4.1.8 | `[lints]` 里 `priority` 为带符号整数；数字越小优先级越低、在命令行里越靠前、会被更高的覆盖。lint 表键是 lint 名 `::` 之前的部分，没有 `::` 则是 `rust`。 | https://doc.rust-lang.org/cargo/reference/manifest.html#the-lints-section | 已核实 |

### 4.2 集成测试如何找到二进制

| # | 事实 | 来源 | 状态 |
|---|---|---|---|
| 4.2.1 | `CARGO_BIN_EXE_<name>`：二进制目标的绝对路径；**只在构建/运行集成测试或 benchmark 时设置**（不是 lib 或 bin 本身）；`<name>` 是二进制目标名原样（含连字符）；可用 `env!` 在编译期取值，也可用 `std::env::var` 在运行期取值；二进制在测试构建时自动构建，除非它所需的 `required-features` 未启用。 | https://doc.rust-lang.org/cargo/reference/environment-variables.html | 已核实 |
| 4.2.2 | 官方页面没有说明「其他包」的二进制是否也会设置该变量；官方描述的是「集成测试所在包」自己的二进制目标。所以 helper 二进制放在别的 workspace 成员里时，不能依赖这个变量。 | 同 4.2.1；https://doc.rust-lang.org/cargo/reference/cargo-targets.html#integration-tests | 页面未写，不要当作支持 |
| 4.2.3 | 跨包依赖二进制的 `artifact` 依赖（bindeps，`CARGO_BIN_FILE_<DEP>`）仍是不稳定功能，需要 nightly 的 `-Z bindeps`。 | https://doc.rust-lang.org/cargo/reference/unstable.html#artifact-dependencies | 已核实 |
| 4.2.4 | 最干净的做法（按事实推出）：把 helper 二进制和使用它的集成测试放在同一个 package（例如放进 CLI crate 的 `[[bin]]`，测试放它的 `tests/`），用 `env!("CARGO_BIN_EXE_<name>")`；helper 若必须独立，可放到 CLI crate 里的另一个 `[[bin]]`（不要给它设 `required-features`，否则可能被跳过）；或者用 escargot 1.0.1 / assert_cmd 2.2.2 在测试里调用 cargo 构建。 | 由 4.2.1–4.2.3 推出；crates.io 版本信息 | 推断 |
| 4.2.5 | `CARGO_TARGET_TMPDIR` 在集成测试里指向 target 目录下的专用临时目录，cargo 不管理其内容。 | 同 4.2.1 | 已核实 |

### 4.3 依赖图

| # | 事实 | 来源 | 状态 |
|---|---|---|---|
| 4.3.1 | `cargo metadata --format-version=1` 输出 JSON：`packages`、`workspace_members`、`resolve`（含 `nodes`/`deps`/`dep_kinds`/`features`）；默认含全部目标平台的依赖；`--no-deps` 时 `resolve` 为 null；`--filter-platform <tuple>` 过滤；`--locked/--offline/--frozen` 可用。官方页面没有说明是否编译。 | https://doc.rust-lang.org/cargo/commands/cargo-metadata.html | 已核实（是否编译页面未写）|
| 4.3.2 | `cargo metadata` 不需要编译成功：本次未直接验证，但它输出的是解析后的依赖信息；`cargo tree`（同样解析、不编译）已在临时 workspace 里无编译地跑通。 | 实测 `cargo tree`；4.3.1 | 推断 |
| 4.3.3 | cargo-modules（0.27.0 源码）通过 rust-analyzer 的 `ra_ap_*` 库加载项目，并设置 `load_out_dirs_from_check = true`，会调用 `run_build_scripts`（也就是为了拿到 OUT_DIR 会跑构建脚本）；proc macro 服务选 Sysroot。0.28.0 依赖 `ra_ap_*` 0.0.358 系列。因此需要依赖可解析、构建脚本能跑，但被分析的 crate 本身不需要类型检查通过（rust-analyzer 对错误是容忍的，这一点是我从工具性质推出的，页面未写）。 | 本机注册表 `cargo-modules-0.27.0/src/analyzer.rs`；crates.io 依赖列表 | 源码 + 推断 |
| 4.3.4 | cargo-modules 子命令：`structure`（模块树）、`dependencies`（依赖图，输出 Graphviz dot，`--acyclic` 在发现环时报错）、`orphans`（未被模块树引用的源文件，`--deny` 失败退出）。 | https://github.com/regexident/cargo-modules | 已核实 |
| 4.3.5 | cargo-modules 的 `--acyclic` 只检测环，不能表达「模块 A 禁止依赖模块 B」这种禁止边规则；要表达需自己解析 dot 输出（【推断】，README 无此功能）。 | 同 4.3.4 | 推断 |

### 4.4 compile-only 门禁

| # | 事实 | 来源 | 状态 |
|---|---|---|---|
| 4.4.1 | `cargo check` = 编译但不做最后的代码生成，更快；“Some diagnostics and errors are only emitted during code generation, so they inherently won't be reported with `cargo check`.” | https://doc.rust-lang.org/cargo/commands/cargo-check.html | 已核实 |
| 4.4.2 | `cargo check --all-targets` 等价 `--lib --bins --tests --benches --examples`；检查测试时要带 `--profile=test`（官方示例 `cargo check --all-targets --profile=test`）才会启用 `cfg(test)`。 | 同 4.4.1 | 已核实 |
| 4.4.3 | `cargo test` 默认构建：lib、bins（仅当有集成测试且 feature 满足）、examples、lib 单元测试、bins 单元测试、集成测试、lib 的 doctest；`--no-run` = “Compile, but don't run tests”，页面没有说明 doctest 是否被构建。 | https://doc.rust-lang.org/cargo/commands/cargo-test.html | 已核实（doctest 与 --no-run 未写）|
| 4.4.4 | 取舍（推断）：`cargo check --all-targets --profile=test` 最快，但抓不到只在 codegen/链接阶段出现的错误；`cargo test --no-run` 会完整编译并链接，能抓到链接错误，但慢。两道门可分层：PR 上先跑 check，合并队列或夜间跑 `test --no-run`。 | 由 4.4.1–4.4.3 推出 | 推断 |

### 4.5 三系统 GitHub Actions 成本

| # | 事实 | 来源 | 状态 |
|---|---|---|---|
| 4.5.1 | 标准 GitHub 托管 runner 每分钟价格：Linux 2 核 x64 $0.006；Windows 2 核 x64 $0.010；macOS 3 核或 4 核（M1 或 Intel）$0.062；更大的 macOS 5 核（M2 Pro）$0.102 且需要 Team 或 Enterprise Cloud 计划；每个 job 的分钟数向上取整到整分钟。按价格折算 Windows ≈ Linux 的 1.7 倍，macOS ≈ 10.3 倍（我算的比值）。 | https://docs.github.com/en/billing/reference/actions-runner-pricing | 已核实（比值为推算）|
| 4.5.2 | 公共仓库使用标准 GitHub 托管 runner 免费；私有仓库按计划包含的额度计费。 | https://docs.github.com/en/actions/concepts/billing-and-usage | 已核实 |
| 4.5.3 | 成本建议（推断，未采纳：最终 M10 要求三个系统都跑全套测试，见 `16-ci-and-gates.md#ci`）：clippy、cargo-deny、`cargo doc` 只跑 Linux；Windows/macOS 只跑 `cargo check --all-targets` + 平台相关测试（进程组/作业对象、fsync、文件锁）；nextest 的进程创建在 Windows 慢、macOS 有杀毒软件干扰时也慢（nextest 官方设计页自述）。 | https://nexte.st/docs/design/why-process-per-test/ | 引用已核实，建议为推断 |

---

## 5. 持久性（macOS / Linux / Windows）

| # | 事实 | 来源 | 状态 |
|---|---|---|---|
| 5.1 | 标准库 `File::sync_all`：「尽力确保所有内存中的数据到达文件系统」，比关闭文件更重，因为关闭不要求阻塞到写入完成；`sync_data` 与它类似，但可能不同步元数据，且「某些平台可能直接用 sync_all 实现」。 | https://raw.githubusercontent.com/rust-lang/rust/master/library/std/src/fs.rs（`sync_all`/`sync_data` 的文档注释，master）| 源码 |
| 5.2 | Rust 1.95.0 的实现（tag 1.95.0 源码）：Apple 平台 `sync_all` 与 `sync_data` 都调用 `fcntl(fd, F_FULLFSYNC)`；Linux/Android/FreeBSD 等的 `sync_all` 用 `fsync`，`sync_data` 用 `fdatasync`；Windows 的 `sync_all` 用 `FlushFileBuffers`，`sync_data` 直接调用 `sync_all`（即与它相同）。 | https://raw.githubusercontent.com/rust-lang/rust/1.95.0/library/std/src/sys/fs/unix.rs ；…/windows.rs | 源码 |
| 5.3 | macOS：`fsync()` 只把数据从主机推到磁盘，磁盘自己的缓存可能稍后才落盘且可能乱序，掉电后「可能只有部分或没有数据」；`F_FULLFSYNC` 要求磁盘把全部缓冲数据刷到永久存储。苹果文档同时给出「F_FULLFSYNC 失败（文件系统不支持）时回退到 fsync」的例子写法。注意：Rust 标准库在 Apple 上已经用 F_FULLFSYNC，所以直接用 `sync_all`/`sync_data` 就行。 | https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fsync.2.html | 已核实 |
| 5.4 | Linux `fsync(2)`：“Calling fsync() does not necessarily ensure that the entry in the directory containing the file has also reached disk. For that an explicit fsync() on a file descriptor for the directory is also needed.” `fdatasync` 不刷时间戳，但文件大小变化这类后续读依赖的元数据会刷；自 Linux 4.13 起写回错误会报告给所有可能写过该数据的描述符；页面没有说明 fsync 失败后重试是否安全。 | https://man7.org/linux/man-pages/man2/fsync.2.html | 已核实 |
| 5.5 | Linux `open(2)` 的 `O_APPEND`：“Before each write(2), the file offset is positioned at the end of the file”；NFS 上多进程同时追加可能损坏文件：“O_APPEND may lead to corrupted files on NFS filesystems if more than one process appends data to a file at once.” | https://man7.org/linux/man-pages/man2/open.2.html | 已核实 |
| 5.6 | Linux `write(2)`：O_APPEND 下「移动偏移量到文件末尾」与写入是原子的一步；成功的 `write` 可以写入少于请求的字节数（需要循环）；被信号中断时若已写入至少 1 字节则返回已写字节数；Linux 3.14 之前，共享打开文件描述的并发 `write` 可能重叠，3.14 修复。 | https://man7.org/linux/man-pages/man2/write.2.html | 已核实 |
| 5.7 | Rust `OpenOptions::append`：保证写入位置在当前文件末尾，即使有其他进程/线程同时追加；但**不保证不同进程写入的数据不交错**，成功的 `write` 也允许只写一部分。 | https://doc.rust-lang.org/std/fs/struct.OpenOptions.html#method.append | 已核实 |
| 5.8 | Windows `FlushFileBuffers`：把某个文件的缓冲数据写到设备；句柄需要 `GENERIC_WRITE`；官方页面提醒每次写后都调用会很低效，要强一致应使用 `FILE_FLAG_NO_BUFFERING | FILE_FLAG_WRITE_THROUGH`。页面没有提到目录句柄。 | https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers | 已核实 |
| 5.9 | Windows 上「新建文件/rename 之后是否需要、能否 fsync 目录」：没有找到微软官方文档给出保证。搜索结果里只有社区代码（用 `FILE_FLAG_BACKUP_SEMANTICS` 打开目录再刷）、邮件列表轶事和「NTFS 日志化元数据」的无来源断言。 | WebSearch 结果（非官方）| **未核实** |
| 5.10 | SQLite 官方文档：在 Unix 上，创建超级日志后还要同步它所在的目录，才能保证掉电后文件出现在目录里；SQLite 假设「文件增长时新空间先含垃圾，之后才写入真实数据」，即文件大小可能先于内容落盘；Mac 上 `PRAGMA fullfsync=ON` 才保证到盘片，但很慢；「即使 FlushFileBuffers() 和 fsync() 据称有效，IDE 磁盘控制器常常谎称数据已落盘」。 | https://www.sqlite.org/atomiccommit.html | 已核实 |
| 5.11 | 标准库文件锁 `File::lock/lock_shared/try_lock/try_lock_shared/unlock` 自 Rust 1.89.0 稳定。Unix 上是 `flock`，Windows 上是 `LockFileEx`；官方注明「这个对应关系将来可能变」；锁可能是咨询式或强制式；Windows 上只用 append 打开的文件加锁会失败，需用 `.read(true)`、`.read(true).append(true)` 或 `.write(true)` 打开；同一个文件句柄（或其克隆）重复加锁的行为未指定，可能死锁。 | https://doc.rust-lang.org/std/fs/struct.File.html#method.lock （源码注释 `#[stable(feature = "file_lock", since = "1.89.0")]`）| 已核实 |
| 5.12 | `flock(2)`：只是咨询锁；锁属于「打开文件描述」，`fork`/`dup` 出来的描述符共享同一把锁，所有副本关闭或显式 `LOCK_UN` 才释放；两次独立 `open` 互相独立；NFS 上自 Linux 2.6.12 起被模拟成整文件的 `fcntl` 字节范围锁；在 Linux 本地文件系统上 `flock` 与 `fcntl` 锁互不影响。页面没有明写进程退出时释放（这一点按通常内核行为是会释放，但这里不当作已核实）。 | https://man7.org/linux/man-pages/man2/flock.2.html | 已核实（进程退出释放未写）|

### 5.13 jsonl 事件存储如何扛住 kill -9 与掉电（设计结论，【推断】；依据为 5.1–5.12）

| 威胁 | 能做到 | 做法 | 不能保证 |
|---|---|---|---|
| `kill -9`（进程被杀，内核与磁盘没事）| 已经成功返回的 `write` 的数据不会丢（数据在内核页缓存里）；最多丢一条正在写的记录 | 每条记录先在内存里拼成「一行 + `\n`」，用一次 `write_all`（`File` 无用户态缓冲）写入以 `O_APPEND` 打开的文件；不要用 `BufWriter`（它可能分多次写）| 5.6 与 5.7：单次 `write` 可能只写一部分，被信号打断时更是如此，所以仍可能留下半行 |
| 启动恢复 | 能识别并截断尾部损坏 | 打开时读最后一段，若末尾没有 `\n` 或最后一行 JSON/校验失败，就截断到最后一个完整换行再继续追加；每行带长度或 CRC | — |
| 进程间并发 | 同机多进程同时追加不会互相覆盖位置 | 开启时对一个独立的锁文件调用标准库 `File::lock()`（D2：不锁日志本身，Windows 上锁住日志以后别的读者连读都读不了）；单写者模式最简单 | NFS 上 O_APPEND 多进程追加可能损坏（5.5）；`flock` 只是咨询锁 |
| 掉电 / 内核崩溃 | 只有在返回前调用了 `sync_data`/`sync_all` 的记录才有机会存活 | 要求「已确认」的记录：`write_all` 后 `sync_data`（macOS 上 Rust 已用 F_FULLFSYNC，Linux 用 fdatasync：文件大小变化属于需要刷的元数据，5.4）；可成批合并再同步（组提交）| 5.3 与 5.10：硬件缓存可能撒谎；文件大小可能先于内容落盘，崩溃后尾部可能是零或垃圾 → 恢复逻辑必须容忍并截断 |
| 新建文件后的目录项 | Linux/macOS：创建文件（以及切换/轮转文件）后对父目录 fd 调用 `sync_all` 才让目录项持久（5.4）| 创建新分段文件后：`File::open(dir)?.sync_all()`（Unix）| Windows：没有找到官方保证（5.9）；`File::open` 打开目录通常需要 `FILE_FLAG_BACKUP_SEMANTICS`（社区做法，未核实）|
| `fsync` 失败 | 必须把错误当致命并停止写入，不要「重试后继续」 | 5.4 页面没有说明失败后重试是否安全，所以保守处理 | 无法保证失败后页缓存内容的状态 |
| 全局不可能保证的事 | — | — | 磁盘/控制器掉电保护缺失时的任何保证；文件系统自身的 bug；跨设备原子性 |

---

## 6. 本次未能核实或需要后续动作的事项

| 项 | 原因 | 建议 |
|---|---|---|
| Windows 上目录 fsync 与 rename 持久性 | 没有微软官方文档（5.9）| 事件存储在 Windows 上声明「尽力而为」，或用 `MoveFileExW` 的 `MOVEFILE_WRITE_THROUGH`（社区资料提到，未核实官方页面）单独评估 |
| clippy 的 disallowed 配置在 1.95.0 稳定版 clippy 里的确切字段 | 读到的是 clippy master 源码（含 1.95.0 新增的 `disallowed_fields`）| 由工程师在 CI 里用一个最小配置实测一次（本次任务禁止在本机跑 cargo check/build，所以没有做）|
| trait-variant 0.1.3 是否已提供 dyn 能力 | 只核实了 2023 年博客的「计划」| 需要时读 docs.rs/trait-variant |
| nextest 与 doctest | 官方设计页未提 | 按「doctest 另跑 `cargo test --doc`」设计 CI，并以 nextest 官方文档为准复核 |
| `[workspace.lints]` 成员能否覆盖单条 lint | 两个官方页面都没写 | 实测一次 |
| 三项钩子推迟 | 不是 Rust 事实问题 | 设计评审裁决 |
