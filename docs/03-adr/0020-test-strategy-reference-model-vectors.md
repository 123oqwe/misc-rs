# ADR-0020 测试：参考模型生成向量、golden、模拟、一致性套件；测试只放 tests/

## 1 状态

- 已定，2026-12-10。
- 生效：Phase 0 起。测试资产在 P0-5 进仓库；规则的测试入口文件由 Phase 1 各规则卡的红提交加；Phase 2、3 的测试资产由各自的骨架卡（P2-G01、P3-G01）加。

## 2 背景

- 内核规则（K1–K4、T1–T16、W）互相牵连。红测试和实现如果由同一个便宜模型照文字写，读错的地方会同时写进两边，测试照样全绿（EX F3）。
- 照文字写 v1.1 第 3 节，可执行模型查出 2 个 blocker、7 个 high（kernel-model.md）。文字本身不够当标准答案。
- 没有人审代码。成败只看命令的退出码和 diff（SP6）。
- owner 的 Mac 不跑 cargo 的测试和构建；合并证据只认 CI（X8、第 15 节）。
- 三个系统从 Phase 0 起正式支持，每个 PR 在三个系统上跑全套测试（R0-5、M10）。平台专有的代码只在 `os.rs`、`os_*.rs` 里，测试不许按系统用 `cfg` 关掉（X26）。
- 内核无条件 `#![no_std]`，`src/` 里不许出现 `extern crate std`（X3）。

## 3 决定

1. 参考模型：`repo/model/`（Python，只用标准库）：可执行模型 `kernel_model.py`、穷举器 `explore.py`，加上生成向量、转移表、golden 日志的几个脚本，文件清单见 `model/README.md` 第 1 节。只用来生成向量、转移表和 golden 日志，不随产品发布（第 17 节）。每条规则一个函数，函数名和 Rust 文件一一对应，例如 `decide/gated.rs` ↔ `t5_gated`（SP2）。
   - 参考模型自己选的读法全部认可，照此写进内核 spec（3.7、3.10）：两种预算都超报 `Steps`；拒绝原因的检查顺序；T5 的“正好覆盖”；内核自己造的结果的内容；T7、T6、evolve 的 `Resumed{Approval}`、T11 都按批里的顺序；I13 的“好状态”；被中止的模型调用可以回 `ModelDone` 也可以回 `ModelFailed{Cancelled}`；向量文件的外形和 11 份 golden。
   - I13 的边界：穷举里被状态数上限截住的状态没展开过。另加一项抽样检查：从被截住的状态里按固定种子抽一批，只让在途的事按“正常结果”回来、不再发调用方输入，看能不能有限步内停稳；停在被叫停的状态的再给一个 `Resume{Continue}`，只等回报，看能不能走到好状态；抽多少、覆盖到哪一层，写进 `model/README.md`（3.10 I13）。
2. 全部文档的权威顺序（SP2）：骨架源码里的签名和类型 > 内核的向量和 golden 日志 > 参考模型 > spec 文字（含 `02-kernel-rules.md`）> 任务卡 > ADR > 架构总览 `docs/02-architecture.md` > 技术 PRD。执行模型只读前五样。上面的和下面的不一致，以上面的为准，下面的算文档 bug；执行模型停下上报，不自己挑一边。
3. 测试分层（第 15 节）：

| 编号 | 方式 | 放在哪、用什么 | 跑在哪 |
|---|---|---|---|
| M1 | 单元和集成测试 | 各包 `tests/`；cargo-nextest，doctest 另跑 `cargo test --doc` | 每个 PR，Linux、macOS、Windows 都跑（M10） |
| M2 | 内核模拟：随机输入 × 每个落盘和动手之间的点模拟崩溃，查 I1–I14 | `tests/sim.rs`（Phase 1 第 2 步，`strong`）自带生成器（固定种子）和 I1–I14 的检查 | CI |
| M3 | 测试向量：输入序列 → 期望的事件和要做的事；含“11 种输入 × 6 个阶段”全表 | `crates/agent-kernel/tests/data/vectors/*.json`：每条规则一个 `tNN_<名字>.json`（`t01_send.json` 到 `t15_custom_emit.json`，含 T2b 的那一份），规则 U 也有一份，另有 `evolve.json`、`view.json`、`table.json`、截断的 `truncate.json`（3.9）、PRD 四例的 `prd.json`、深层随机向量 `random.json`；文件名以仓库为准；全部由参考模型生成，截断的 54 条和视图 VW6–VW8 的 10 条也是 | CI |
| M4 | 旧日志兼容；`v` 大于支持的版本就拒绝 | `crates/agent-kernel/tests/data/golden/v1/` | CI |
| M5 | 真杀进程：测试工具先写标记文件再阻塞，测试看到标记再杀 | 集成测试起子进程；定时器用 tokio 的暂停时钟 | 三个系统每个 PR（M10） |
| M6 | 验收 A1–A8：真命令行 + 假模型服务 | agent-cli 的集成测试，放在 `crates/agent-cli/tests/` 顶层（文件名以 `16-ci-and-gates.md` 的验收一节为准），不进子目录、不加 `[[test]]`；A2 的第一段和 A6 的第二部分在进程内经命令行的库（`lib.rs`）跑，真信号的版本只在 Unix 上 | CI |
| M7 | 真模型验收和成绩表 | `evals/` | 每晚，要 key；只有仓库变量 `NIGHTLY_LIVE` 等于 `true` 时才跑，默认不跑（花钱要 owner 先批准，不用改文件） |
| M8 | 断网：先 `cargo fetch`，再 `sudo unshare -n`（里面先 `ip link set lo up`）跑 `cargo test --offline`，覆盖 M1–M6（X10） | `ci.yml` 里单独一个作业 `offline` | CI（Linux） |
| M10 | 三个系统全套测试；部署冒烟；发布构建 | 每个 PR：Linux、macOS、Windows 都跑全套测试；栏杆、clippy、deny、参考模型这些只需要跑一次的检查只在 Linux 上跑；部署冒烟三个系统都跑（第 16 节 P0-6，见 ADR-0023）；发布构建只在 tag、手动、每周定时的时候跑 | CI |
| M12 | Store 一致性：同一套测试跑每种 Store；套件在多线程的 tokio 运行时里跑（套件开头自己断言），调用它的测试写 `#[tokio::test(flavor = "multi_thread", worker_threads = 2)]` | agent-runtime 的 `testkit` | CI |

   - 断网（M8）单独一个作业，不并进 Linux 的 `test`：`unshare` 那套在托管机上没验证过，单独一个作业坏了不连累主测试；Phase 0 的 CI 证明它能用之后再考虑合并。
   - 参考模型的完整穷举每晚跑一次（`nightly.yml` 的 `explore` 作业，不调模型、不要 key），每晚换种子，在 `model/` 里跑：`python3 -I -B explore.py --seed "$(date -u +%Y%m%d)000000" --json "$RUNNER_TEMP/explore_full.json"`。`--seed` 是随机运行的起始种子，一次最多 1000000 次、种子连着取；日期后面补六个 0，相邻两晚的种子段不重叠。每晚大约 10 分钟 Linux。

4. 向量运行器 `crates/agent-kernel/tests/common/mod.rs` 和 `tests/vectors_parse.rs` 是 Phase 0 的冻结资产。函数名定死：`run_decide_vectors`、`run_evolve_vectors`、`run_view_vectors`、`run_truncate_vectors`、`run_golden`（第 16 节 P0-5）。
5. 向量和 golden 数据的写法（第 16 节）：值为空的可选字段省掉，不写 `null`；带默认值的字段一律写出来（例如 `"labels": []`）；键名、`type` 标签和 serde 属性逐字一致；不许出现内核不认识的事件或块。`vectors_parse.rs` 按“读进来再写出去、值相等”严格查。
6. 每次动约定：改 spec，往 `tests/data/golden/` 加一份旧日志（3.11）。
7. 测试替身：

| 替身 | 在哪 | 约定 |
|---|---|---|
| 照脚本回答的假 Provider、照脚本回答的假工具、照计划答复或出错的假扩展、内存 Store、假 Env、假时钟、Store 一致性套件 | agent-runtime 的 `testkit/`（含造上下文的 `ctx.rs`、`store_suite.rs`、`fake_tool.rs`；另有四样：假 Provider 的 `FakeReply::Hang`（一直不回）、`MemStore::panic_append(n)`（第 `n` 次追加 panic）、照脚本回答的假压缩器 `fake_compactor.rs`、收集诊断行的 `diag_log.rs`） | 只有内存里的假件，不含 HTTP（R19）。交付的骨架里就是真实现、冻结；自测 `crates/agent-runtime/tests/testkit_selfcheck.rs`。每个带脚本的假件都有 `remaining()`：脚本用完时 panic 会被运行时接住（R10），所以测试结束时要断言脚本正好用完，或者断言调用次数 |
| 假模型服务器 | agent-std 的 `testkit/fake_server.rs` | 手写，能分块、能中途断、能慢速；跑在自己的线程和运行时里，`start`、`stop` 是同步的；有 `remaining()`，`stop()` 交一份带 `#[must_use]` 的汇总，每个测试以 `stop().assert_script_exactly_used()` 结尾，不许只靠 `Drop`；agent-std 的测试和 agent-cli 的验收共用（D9、STD7）。交付的骨架里就是真实现、冻结；自测 `crates/agent-std/tests/fake_server_selfcheck.rs` |
| MCP 测试服务器 | `crates/agent-cli/tests/fixtures/mcp_echo.py` | 只用 Python 3 标准库；三个系统都跑：按顺序试 `python3`、`python`，用第一个确实是 Python 3 的，都不行就失败、不跳过；脚本用二进制方式读写、行尾只写 `\n`、每条写完就 flush（D9，见 ADR-0014） |
| SSE 样板和期望结果 | `crates/agent-std/tests/data/sse/<名字>.sse` 和 `<名字>.json` | 数据文件，不内嵌在 spec 和测试里；P0-5 提交，冻结（见第 13 条） |

8. 测试只放各包的 `tests/` 目录，源码里不写 `#[cfg(test)]`（X3）。所以内核是无条件的 `#![no_std]`。
   - 测试不许按系统用 `cfg` 关掉；只有某个系统才有的测试放进 `tests/os_*.rs`（X26）。
   - `testkit` 特性（R19）：两个自测在各自的 `Cargo.toml` 里声明 `[[test]]`、`required-features = ["testkit"]`；任务卡写的测试文件不加 `cfg`、不进 `Cargo.toml`；用到测试件的卡，`red_cmd`、`green_cmd` 里凡是 `-p agent-runtime`、`-p agent-std` 的命令都带 `--features testkit`，忘了带是编译错误，不会假绿。不许用 `#![cfg(feature = "testkit")]` 包整个测试文件：忘了带 feature 会跑 0 个测试还显示通过。CI 里两条自测点名各跑一次。
9. 测试资产归属：`tests/data/` 归 CODEOWNERS 管。资产由强模型和参考模型在 P0-5 出；便宜模型的任务只负责把它们跑绿，不许碰向量（X1、SP3）。
10. 主干上不留红的测试。Phase 0 结束时 CI 全绿：规则的测试入口文件由各规则卡在红提交里才加（十来行，调用运行器）。P0-5 只查 `vectors_parse` 和 `codec_roundtrip` 是绿的（第 16 节 P0-5、X15）；两份自测由 P0-G03、P0-G04 各自查（见第 14 条）。
11. 快照类的期望值在任务卡里写死；以后要改测试的，交给强模型（X4）。
12. 门槛 G1 要的测试证据：14 条不变量（I1–I14）、PRD 5 例、测试向量（含 T16 全表）、旧日志、真杀进程、断网、对 pi 的成绩表（同模型不少于 20 个小任务、通过数不低于 pi 的 90%）。
13. 测试资产里几样的分工：
   - PRD 五例的数据：内核能测的四例（PROOF-02、AUTH-07、TASK-08、9.4）由参考模型生成，放一个文件 `vectors/prd.json`，外形和别的 decide 向量文件一样，`run_decide_vectors("prd.json")` 直接能跑；每例至少一条，名字以例的编号开头。SAFE-03（秘密不进日志）是运行时的测试，不用内核数据。
   - 深层随机向量：参考模型从固定种子的随机运行里抽出深层的步，写成 `vectors/random.json`，外形和别的 decide 向量文件一样，`run_decide_vectors("random.json")` 直接能跑；至少 200 条，取自广度搜索完整展开的深度之外，尽量铺满“输入种类 × 阶段”的格子，和已有向量重复的不要。理由：数据由参考模型给，执行模型改不了、也削弱不了；不用另写一份没运行过的 Rust 生成器。
   - `tests/sim.rs` 查的是 Rust 实现自己在“随机输入 × 崩溃点”下的性质，和 `random.json` 互补。
   - SSE 样板：这一轮由写模型接入 spec 的人照官方文档写出来，文件名带 `doc_` 前缀，spec 里标明“照文档手写，不是真机录制”，spec 用 include 引用。真机录制在 Phase 1 第 5 步补进来（要花钱，owner 批准后），是加文件，不替换手写的。
14. 出口类型、接住 panic 的 `guard.rs`、平台代码 `os.rs`、testkit 的假件、Store 套件、假模型服务器、`doctor.rs`，在交付的骨架里就是真实现（`handles.rs`、`guard.rs`、`os.rs`、`testkit/` 全部、`fake_server.rs`、`doctor.rs`），冻结；Phase 0 的 PR 只负责把它们提交进去（X2、X26）。
   - 要守住的性质：在只合了 Phase 0 的仓库里，测试经 testkit 造出来的上下文、出口和假件，怎么调用都不会走到 `todo!()`。所以任务卡的 `needs_real` 永远不用写 testkit、`handles.rs` 和 `guard.rs`（SP3）。为了这条性质没有例外，骨架里 `registry.rs` 的 `Table` 三个只读方法（`get`、`entry`、`names`）也是真的（R19）。
   - 自测是冻结资产：`testkit_selfcheck.rs`（每个假件、每个出口各走一遍；`MemStore` 跑一遍 Store 套件）、`os_selfcheck.rs`（`os.rs` 的自测，三个系统上都跑）、`fake_server_selfcheck.rs`；命令行的部署冒烟 `deploy_smoke.rs` 也冻结。P0-G03、P0-G04 的 `green_cmd` 各跑自己那份。
   - 冻结的测试文件只许断言每个 phase 都成立的事；会随 phase 变的断言放进归卡的文件（X2）。例：`deploy_smoke.rs` 只断言退出码 0、`doctor` 的前四项都是 `ok`、没有 `fail`，不断言“恰好四行”；另有一条只断言 `openagent sessions` 的退出码是 0 或 1、stderr 里没有 `panicked`。
   - 如实说明（第 15 节）：本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。自测不过就在那个 PR 里修（那时文件还没冻结）。
15. 测试不用固定端口：要监听的测试一律绑 `127.0.0.1:0`，由系统分配。理由：8 条跑道在同一台机器上并行跑测试，固定端口会撞。写进 spec `16-ci-and-gates.md` 和 Bugbot 规则（第 15 节、X13）。

## 4 候选

| 方案 | 是什么 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|---|
| A 只有文字 spec | 执行模型照 `02-kernel-rules.md` 自己写测试和实现 | 不用维护 Python 模型 | 读错的地方同时进测试和实现；文字里藏着的卡死查不出 | EX F3；kernel-model.md 照文字查出 2 个 blocker |
| B 现成测试库 | 属性测试和快照用 proptest、insta；假服务器用 wiremock 或 httpmock | 少写代码 | wiremock、httpmock 的文档里没有分块流式和中途断连；多几个依赖 | 假服务器要能分块、能断、能慢（D9）；第 18 节定稿没有这些库 |
| C 测试写在 `src` 里 | `#[cfg(test)]` 内联测试，内核写 `#![cfg_attr(not(test), no_std)]`（OE13 的建议） | Rust 的习惯写法 | “只碰测试文件”没法按路径分；`extern crate std` 的检查要留口子 | X3；EX F7 |
| D 什么都不做 | 每张卡自己想怎么测 | 零前期成本 | 测试绿着其实什么都没测到；没有旧日志兼容的证据 | 违反 R1-17 |

## 5 理由和证据

1. 参考模型能查出文字查不出的问题。证据：kernel-model.md 第 2、4、5 节：评审者用可执行模型做广度搜索 80 万个状态（8 步以内的输入序列全查）加 20 万次随机运行，修正后零违规、零卡死；消融时 12 条修正去掉任何一条都有检查重新失败。v2 规则的参考模型 `model/kernel_model.py` 另跑过完整穷举，并据此生成全部向量和 golden 日志；状态数、随机运行次数、违规数、卡死数和各文件的向量条数见 `model/README.md` 第 4 节，以最近一次重跑为准。它还查出过三处规则的洞（grant、I6 和出错文字、过期回报的用量），基线已经补上（`model/README.md` 第 6 节）。
2. 参考模型有覆盖边界，不能当万能证据。证据：kernel-model.md 第 2 节“没有探索到的”：内容层、`Keyed` 并发、花费预算、子会话、钩子失败、多会话都没建模。这些靠运行时测试和 A1–A8 兜。v2 参考模型的边界写在 `model/README.md` 第 5 节：一轮最多 3 个调用（广度搜索里 2 个），失败、崩溃、取消有次数上限；内容只有 `Text` 和 `ToolCall` 块；`CallInfo` 只用到并发性；子会话、钩子、多会话、宿主不在里面（PRD 五例里内核能测的四例在 `prd.json`）；预算上限都很小，`u32`、`u64` 饱和加没有测到；I14 记不到的两种情况照实不查；生成的 JSON 没有在 Rust 里跑过，读了再写一致要等 CI 里的 `vectors_parse.rs`。
3. 标准答案由强模型在 Phase 0 写，`tests/data/` 用 CODEOWNERS 保护。证据：executor.md F3。
4. 真杀进程用标记文件，不用“睡 N 毫秒再杀”。证据：executor.md F11。
5. 断网 CI 要先把 lo 打开。证据：executor.md F12；research-standards.md 10.2（托管 runner 没有禁网选项，容器作业的 `--network` 不支持，Linux 可用 `unshare -n`，已核）。
6. 假模型服务器手写。证据：research-rust.md 第 3 节表（wiremock 0.6.5、httpmock 0.9.0 的文档只有整包 body 和固定延迟，没有分块流式或中途断连，已核实）；executor.md F13（假服务器只放一处，不进 runtime）。
7. MCP 夹具原来只在 Linux、macOS 跑。证据：research-standards.md 10.2（Ubuntu 和 macOS 镜像的 python3 版本已核；Windows 上命令叫 `python3` 还是 `python` 未核实）。现在三个系统都跑，`python3`、`python` 都试，所以不依赖这一点；三种 runner 的镜像都带 Python 仍列在没核实的清单里（基线第 16 节 P0-6、D9、N121）。
10. 截断和视图 VW6–VW8 的期望由参考模型生成：原来是全仓库唯一没有机器来源的测试期望。证据：基线 3.9、N120。
11. 冻结的测试只断言不随 phase 变的事：原来 `deploy_smoke.rs` 按“恰好四行、全是 `ok`”写，到 Phase 1 加了检查项就会红。证据：基线第 7 节、X2、N121。
12. Store 套件在多线程运行时里跑：抢锁那项检查在单线程运行时里其实是一个接一个跑的，查不出“先查后设”的锁。证据：基线 R19。
8. 测试只放 `tests/`。证据：executor.md F7（两次提交要按路径分测试和实现）；overeng.md 第 13 条（`extern crate std` 的例外用 grep 查不准）。
9. 不用属性测试库、用自带的固定种子随机数：判断，无实证（第 15 节 M2 的写法；第 18 节定稿不含这类库）。

## 6 后果

- 好的：便宜模型只做“把冻结的向量跑绿”这种机械活；规则改动一定先改参考模型和向量；旧日志兼容有 golden 守着。
- 坏的：仓库里多一个 Python 参考模型要和 Rust 保持一致；改一条规则要强模型重新生成向量；Python 是开发依赖（`model/`、`mcp_echo.py`），不随产品发布。
- 对后面 phase：Phase 3 的 db Store 跑同一套 Store 一致性测试（第 14 节交接表）；Phase 1 的 7 条验收经宿主接口再过一遍（第 16 步）；M13（连跑 7 天、红队、升级演练）在 Phase 3。
- 改掉的旧决定：v1.1 允许内核测试模块例外的 `extern crate std` 写法，改成测试一律在 `tests/`（X3）；假模型服务从 runtime 挪到 agent-std 的 `testkit`（D9）；模拟测试的生成器原来由 P0-5 给，现在 P0-5 给的是数据（`random.json`），生成器在 `sim.rs` 里；PRD 例的数据从每例一个文件改成一个 `prd.json`；出口类型和假件原来在骨架里是桩、由 Phase 0 的 PR 当场补函数体，现在交付的骨架里就是真实现；SSE 样板先照文档手写，真机录制推到 Phase 1 第 5 步。
- 这一轮改掉的（先写原来的说法）：
  - M1、M5 原来是“Linux 每个 PR；macOS 每晚”，M10 原来是三个系统只编译；现在每个 PR 三个系统都跑全套测试，另跑部署冒烟（N119）。
  - `mcp_echo.py` 原来只在 Linux 和 macOS 上跑；现在三个系统都跑（D9、N121）。
  - 截断和 VW6–VW8 的期望原来是手算的；现在由参考模型生成，运行器加 `run_truncate_vectors`（N120）。
  - I13 的抽样检查原来看抽到的状态能不能走到好状态；现在看能不能停稳，停在被叫停的状态的再给一个 `Resume{Continue}` 要能走到好状态。理由：抽到的状态约四分之一是被叫停的，不靠调用方的输入走不到好状态，这是设计本意，不是卡死（3.10、N111）。
  - 冻结的真实现原来只有 `handles.rs`、`testkit/`、`fake_server.rs`；现在加 `guard.rs`、`os.rs`、`doctor.rs` 和它们的自测（N118、N119）。冻结的测试文件原来没有限制断言什么；现在只许断言每个 phase 都成立的事（X2、N121）。
  - `testkit` 特性的用法原来没写；现在 `[[test]] required-features`、命令里带 `--features testkit`、不许整个文件包 `cfg`（R19、N117）。假件加 `remaining()`，Store 套件在多线程运行时里跑（R19、N118）。
  - testkit 原来没有不回的模型、会 panic 的追加、假压缩器、收集诊断四样，让每张卡的测试自己写；现在交付的骨架里就有，冻结（R19、N122）。
  - 验收测试原来放在 `agent-cli/tests/acceptance/` 子目录；现在放 `tests/` 顶层、不加 `[[test]]`，A2 的第一段和 A6 的第二部分在进程内走命令行的库。理由：Windows 上没法不写 `unsafe` 给子进程发 Ctrl-C（第 7 节、N122）。
  - 每晚的真模型作业原来建了就每晚花钱；现在要仓库变量 `NIGHTLY_LIVE` 为 `true` 才跑（M7、N122）。
  - 每晚的参考模型穷举原来每晚用同一个种子，跑的是同一批；现在每晚换种子（种子是当天日期后面补六个 0）。理由：花一个参数，把一项白跑的作业换成对冻结的内核设计的持续抽查。没有采纳“删掉每晚这一项”（第 15 节、N122）。
  - 断网（M8）原来没写为什么单独一个作业；现在写明不并进 Linux 的 `test`，理由见第 3 节 M8 下面那条。没有采纳“并进主测试”（第 15 节、N122）。
  - 命令行原来在 `run.rs` 里写了 `#[cfg(test)]`；现在删掉，换成 `deploy_smoke.rs` 的一条断言（X3、N122）。MCP 的测试夹具 `mcp_echo.py` 原来标的是第 7 步才建，现在进骨架并冻结（D9、N122）。

## 7 什么时候重新考虑

- 向量、参考模型、spec 文字之间不一致在一个 phase 里反复出现（说明参考模型跟不上）。
- 参考模型表达不了新规则（例如以后按总原则 2 真要给内核加新的“停”时）。
- 某个测试红两次（时好时坏），按 executor.md 第 6 节换强模型修，修不好就重新设计这类测试。
- CI 时间或分钟数超出 owner 批的额度（O2）。
