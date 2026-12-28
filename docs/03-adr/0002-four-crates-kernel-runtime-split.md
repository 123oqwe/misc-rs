# ADR-0002 四个包的划分；内核和运行时分成两个包

- 状态：已定，2026-12-10。
- 生效：Phase 0 起（P0-1 建四个包的工作区，P0-2 起内核栏杆生效）；Phase 3 由骨架 PR P3-0（`P3-G01`）加 4 个包。
- 依据：`docs/02-architecture.md`（下称基线）第 1、2、15、16、17、18、21 节（R0-5、N24、X2、X14、X26、R19、D9、N72、N119、N121）；CF8。
- 证据里的 `review/`、`history/` 是方案阶段的评审稿和历史稿，不进仓库，只说明来历；和基线不一致时以基线为准。

## 1 背景

1. 内核只做决定，不碰文件、网络、时钟（第 0 节）。这件事要由编译器挡，不能靠人审：项目没人审代码（X8）。
2. `#![no_std]`、依赖白名单、clippy 配置都只能按包生效（第 2 节）。
3. 默认实现（模型接入、存储、工具）要能被第三方换掉，不能有特权（第 2 节）。
4. 远程客户端（远程命令行、各种前端、别的 harness 的适配层）只需要收发类型，不该带上运行时和 tokio；Phase 3 的控制面在虚拟机外，只转发字节，不依赖内核（第 2 节）。
5. 外部批评提出：内核和运行时合成一个包更省事（第 21 节）。

## 2 决定

Phase 0–2 是 4 个包，依赖只许从下往上，CI 检查（第 2 节）：

| 包 | 只做什么 | 能依赖谁 | 产物 |
|---|---|---|---|
| `agent-kernel` | 只做决定：`decide`、`evolve`、`view`、`truncate`、`wave`、`status`，以及 `wire.rs` 里的 `Command`、`Update`、`Progress` | 只有 `serde`、`serde_json`；传递闭包和 `deps.allow` 的 11 个包逐行一致（X14） | 库 |
| `agent-runtime` | 只管执行：6 个接口、名字表、装配、内容入口、驱动循环、订阅、`testkit` 里的内存假件；交付时就是真实现、冻结的 `handles.rs`、`guard.rs`、`os.rs`（X2、X26） | `agent-kernel` 和第 18 节定稿表里的包（含 `dunce`） | 库 |
| `agent-std` | 6 个接口的默认实现和文件格式，没有特权；`testkit` 里放假模型服务器（D9） | `agent-runtime`、`agent-kernel` 和定稿表里的包 | 库 |
| `agent-cli` | 一个调用方 | 上面三个；不许依赖 Phase 3 的四个包（R0-5） | 可执行文件 `openagent` |

Phase 3 加 4 个包（第 2 节）：

| 包 | 是什么 | 依赖 |
|---|---|---|
| `agent-vault` | 保险箱（库） | 依赖 zeroize，不依赖别的 `agent-*` |
| `agent-personal` | 个人助手这一包的实现 | runtime、std、vault |
| `agent-host` | 常驻宿主（可执行文件 `agentd`） | runtime、std、personal、vault |
| `agent-control` | 控制面（虚拟机外） | 只转发字节，不依赖 kernel |

规矩：
1. 内核不认识任何名字对应的实现；运行时不认识任何文件格式；std 里没有任何 runtime 不给第三方的能力（第 2 节）。
2. 内核和运行时之间没有转换层：运行时直接用内核的类型；`Command`、`Update`、`Progress` 定义在内核，运行时重新导出，不另定义（N60）。
3. 接口一律 trait 对象；`Runtime` 上不带泛型参数（CF8）。
4. 不做每个工具一个包（CF8）。
5. runtime 的 `testkit` 在 feature 后面，只有内存里的假件，不含 HTTP（R19）。假模型服务器放 agent-std 的 `testkit` feature（D9）。
6. 各包的 `Cargo.toml`、`lib.rs`、`main.rs`、`mod.rs`、`register()` 在 Phase 0 冻结；只有骨架卡和 `trunk: true` 的卡能动（X2）。新包只由 P3-0 加进工作区。
7. 平台专有的写法（`cfg(windows)`、`cfg(unix)`、带 `target_os` 或 `target_family` 的 `cfg`、`std::os::`）只许出现在文件名是 `os.rs` 或 `os_*.rs` 的文件里，现在四个：`agent-runtime/src/os.rs`、`agent-std/src/env/os_spawn.rs`、`agent-cli/src/os_signals.rs`、`agent-cli/src/os_box.rs`（X26）。`os.rs` 放运行时包的理由：`doctor` 在 Phase 0 就要用；运行时包不依赖 reqwest。
8. Phase 0–2 的四个包三个系统都正式支持（R0-5、D11）。Phase 3 的四个包（`agent-host`、`agent-vault`、`agent-control`、`agent-personal`）只承诺 Linux，macOS 上要能编译、能跑测试（开发用），Windows 上全部排除；排除清单按依赖关系闭合（`agent-personal` 依赖 `agent-vault`）；P3-0 用 `cargo tree` 核对 `agent-cli` 不依赖其中任何一个，并定最终清单（R0-5、P3-0）。

## 3 候选

**A 内核和运行时合成一个包（agent-core）**（外部批评）
- 是什么：决定和执行放一个包，用模块分开。
- 好处：少一个 `Cargo.toml` 和几行重新导出，评审估约省 0.5%。
- 代价：`#![no_std]` 和依赖白名单没法只管决定那部分；`decide.rs` 里写一句 `use tokio::time::Instant` 编译器不报错；远程客户端只要收发类型时会连 tokio、reqwest 一起带进去。
- 没选：第 21 节不采纳；10 份评审没有一份推翻。

**B 内核单独成包，但默认实现并进运行时**
- 是什么：3 个包，`agent-runtime` 自带模型接入、jsonl 存储、工具。
- 好处：少一个包，装配不用跨包注册。
- 代价：运行时要认识 OpenAI 协议、jsonl 格式；默认实现拿得到第三方拿不到的内部能力。
- 没选：违反“运行时不认识任何文件格式”“std 没有特权”（第 2 节）。v1.1 把假模型服务放进 runtime 就出过这个问题（过度设计评审第 6 条、执行者评审 F13）。

**C 拆得更细：每个工具一个包，或内核再拆**
- 好处：依赖更窄。
- 代价：包多、编译单元多、冻结文件多，并行任务更容易撞同一批 `Cargo.toml`。
- 没选：CF8 明确不做“每个工具一个 crate”。

**什么都不做：沿用第十九问之前的 3 个包**
- 是什么：内核里有回放、会话、回合，异步和决定在一起。
- 好处：不用改已有规划。
- 代价：正常跑和崩溃恢复是两段代码；内核不纯，重放和现场能不能一致只能靠人看。
- 没选：第十九问把内核改成纯状态机，回放、会话、回合三个文件合并掉，包从 3 个变 4 个（history/merged_checklist_and_rounds.md 第十九问）。

## 4 理由和证据

1. 栏杆只能按包加：`#![no_std]` 和依赖白名单只对整个包生效。〔基线第 2 节；review/overeng.md A2；review/kernel-read.md 第 1 节第 2 条。评审结论〕
2. clippy 配置按包的目录查找，同一个包里没法让不同模块用不同的禁用清单，只能逐处 `#[allow]`。〔review/research-rust.md 4.1.1，已核实；4.1.6，推断〕
3. Rust 的模块挡不住依赖方向，包挡得住：合包后内核写 `use crate::driver::` 不会报错。〔review/kernel-read.md 第 1 节。评审判断〕
4. 按包还能再加一道：cargo-deny 的 `wrappers` 可以只许 `agent-runtime` 直接依赖 tokio。〔review/research-rust.md 2.16，已核实〕
5. 内核的依赖闭包是 11 个包，白名单写得出来、比得了：itoa、memchr、proc-macro2、quote、serde、serde_core、serde_derive、serde_json、syn、unicode-ident、zmij。〔review/research-rust.md 2.14，调研时在临时工作区实测 `cargo tree`，只解析不编译〕
6. 合包省不掉 `Input`、`Effect`：它们就是 `decide` 的签名。机器找到的 2 个 blocker、7 个 high 都出在 `decide`/`evolve` 的约定上，一个包两个包改动量一样。〔review/kernel-model.md 第 8 节，Python 参考模型的机器证据〕
7. 远程客户端（远程命令行、各种前端、别的 harness 的适配层）只需要内核包里的收发类型（`Command`、`Update`、`Progress`、`Event`），分包时它们不用带上运行时和 tokio。控制面只转发字节，不依赖内核，所以不拿它当理由。〔基线第 2 节、N72；原来的写法“控制面只依赖 wire 类型”出自 review/overeng.md A2，可扩展性评审第 18 条指出它不成立，已改〕
8. 本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。〔基线第 15 节〕

## 5 后果

- 好的：
  - 内核纯净由编译器和 CI 挡，不靠评审（ADR-0003）。
  - 运行时、默认实现都可以单独测：执行器不带内核（R9），Phase 1 的默认实现不依赖驱动和执行器（SP3）。
- 坏的：
  - 多一个包的 `Cargo.toml` 和重新导出。
  - 跨包改类型要动冻结文件，只能由骨架卡或主干卡做（X2）。
- 对后面 phase：
  - Phase 2 不加包（P2-1 到 P2-6 都在 agent-std、agent-cli 里）。
  - Phase 3 的 4 个新包由 P3-0 一次加齐；SQLite 的绑定和签名库也由 P3-0 定版本、加并钉死（第 18 节、O10）。
- 改掉的旧决定：
  - 3 个包改成 4 个（第十九问）。
  - v1.1 的 `agent-runtime/src/testkit/fake_openai.rs` 挪到 agent-std 的 `testkit`（D9；过度设计评审第 6 条、执行者评审 F13）。
  - “控制面只依赖内核的 wire 类型”改成“控制面只转发字节、不依赖内核；只需要收发类型的是远程客户端”（N72）。
  - `agent-cli` 的可执行文件原来叫 `agent`，改名 `openagent`；包名 `agent-*`、`~/.open-agent`、`OPEN_AGENT_*`、Phase 2 的 `agent` 工具都不改。理由：owner 机器上 `agent` 已经是别家工具的命令，照原名装会把它盖掉（第 16 节 P0-6、N119）。
  - Phase 3 原来只说服务端包（`agent-host`、`agent-vault`、`agent-control`）只承诺 Linux、Windows 上只跳过这三个；现在四个包一起排除。理由：`agent-personal` 依赖 `agent-vault`，只排除三个，Windows 上照样要编 `agent-vault`（N121）。

## 6 什么时候重新考虑

1. ADR-0003 走了退出条件、内核改成受限 std：分包的理由只剩依赖白名单和“tokio 不进内核”，届时复核一次本 ADR。
2. clippy 能按模块配禁用清单，且 CI 实测可用：合包的代价变小，可以重议 A。
3. 某个调用方要的内核类型必须带异步或 I/O：说明决定和执行的分界划错了，重议分界。
4. Phase 3 的某个新包要下层依赖上层：第 2 节只许从下往上，先重议分界，再动依赖。
