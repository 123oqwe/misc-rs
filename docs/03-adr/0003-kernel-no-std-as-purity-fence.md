# ADR-0003 内核用 no_std 当纯度栏杆（含退出条件）

- 状态：已定，2026-12-10。
- 生效：Phase 0。P0-1 建栏杆，P0-2 起生效（X14）；门槛 G0 查（第 14 节）。
- 依据：`docs/02-architecture.md`（下称基线）第 2、9、15、16、18、21 节（X3、X14、X25、SEC10、N71）；CF9。
- 证据里的 `review/`、`history/` 是方案阶段的评审稿和历史稿，不进仓库，只说明来历；和基线不一致时以基线为准。

## 1 背景

1. 内核要纯：不碰文件、网络、时钟、环境变量、线程；时间和编号由运行时传入（第 0、3 节）。
2. 重放要和现场一模一样（I5）。遍历顺序不固定的容器会让同一份输入产出不同顺序的事件。
3. 没人审代码，写内核的多是便宜模型（X8、SP3）。栏杆要靠编译器或 CI，不能靠自觉。
4. 内核不是给单片机用的：在普通电脑目标上编译，最后链接的程序本来就带 std（第 2 节）。
5. 外部批评：去掉 `#![no_std]`，改成“允许 std、禁掉做 I/O 的库”（第 21 节）。

## 2 决定

1. `crates/agent-kernel/src/lib.rs` 是无条件的 `#![no_std]`，加一行 `extern crate alloc;`（X3）。
2. 每个源码文件开头一行 `use crate::prelude::*;`。`prelude.rs` 导出：`Box`、`BTreeMap`、`BTreeSet`、`String`、`ToString`、`Vec`、`format!`、`vec!`、serde 的 `Serialize` 和 `Deserialize`、本包全部公共类型（含 `wire.rs` 的 `Command`、`Update`、`Progress`，第 16 节 P0-2）、decide 用的 `Tx`。
3. `crates/agent-kernel/src/` 里不许出现 `extern crate std`，没有例外，CI 查（X3）。
4. 测试全放在 `crates/agent-kernel/tests/`，源码里不写 `#[cfg(test)]`；所以 `no_std` 不用 `cfg_attr` 开例外（X3）。
5. 同一包里另外 4 道栏杆（X14）：
   - `#![forbid(unsafe_code)]`。
   - clippy `deny`：`wildcard_enum_match_arm`、`unwrap_used`、`expect_used`、`panic`、`indexing_slicing`。
   - `cargo tree -p agent-kernel -e normal --prefix none --locked` 的输出和 `crates/agent-kernel/deps.allow` 逐行比；现在是 11 个包：itoa、memchr、proc-macro2、quote、serde、serde_core、serde_derive、serde_json、syn、unicode-ident、zmij。
   - 全工作区不许开 `serde_json/preserve_order`，CI 查。
6. serde、serde_json 用默认特性，不关 std（X14）。
7. 映射和集合只用 `BTreeMap`、`BTreeSet`；时间、编号从参数拿；不许 `println!`、`dbg!`，只能在 `tests/` 里看结果（`crates/agent-kernel/AGENTS.md`）。
8. 内核目录放一份 `AGENTS.md` 讲 no_std 的写法（X3）。
9. 谁来查：`#![no_std]`、`forbid`、clippy 的 5 条由编译器和 `cargo clippy -D warnings` 查；`extern crate std`、依赖白名单这类 grep 和比对由栏杆脚本 `tools/check_rails.sh` 查（X25）。每个 PR 都跑（M9）。

**退出条件（第 2 节、N71）：** 试跑或 Phase 1 里，同一类由 no_std 引起的编译错误，让便宜模型在 3 张以上的内核任务卡上各失败 2 次以上。
- 谁定：是否触发由架构师或 owner 定，执行模型不许自己退。
- 怎么试：文末问题 3 的试跑，用 pi + DeepSeek 做 2–3 张内核任务卡；之后看 Phase 1 内核卡的失败记录。
- 怎么退：去掉 `#![no_std]` 和 `extern crate alloc`；在 `clippy.toml`（现在仓库里没有这个文件，退的时候新建）里用 `disallowed-types`、`disallowed-methods` 逐项禁掉文件、网络、进程、时间、环境变量、线程、标准输入输出、`HashMap`、`HashSet`。clippy 不支持按模块通配，要逐个列出函数和类型（research-rust 4.1.5）。
- 禁用名单在退出的那个 PR 里写，现在不写。
- 其余栏杆（依赖白名单、`forbid(unsafe_code)`、5 条 clippy `deny`）退出时不动。

## 3 候选

**A 允许 std，用 clippy 禁用名单挡 I/O**（外部批评）
- 好处：不用 prelude，不碰 alloc 的写法。
- 代价：名单要一项一项列全，漏一项就是一个洞；`HashMap` 的随机种子、`SystemTime::now()` 这类不是 I/O 的东西也得记得列。
- 没选：第 21 节不采纳；保留作退出后的退路。

**B `#![cfg_attr(not(test), no_std)]`，测试可以写在源码里**（过度设计评审第 13 条的建议）
- 好处：符合 Rust 把单元测试写在源码里的习惯。
- 代价：“哪里可以有 `extern crate std`”有例外，grep 查不准；“只改测试文件”没法按路径分。
- 没选：X3 改成无条件 no_std、测试全在 `tests/`，规则没有例外；也配合 X4 的两次提交按路径分测试和实现。

**C 真正的 no_std 配方：serde `default-features = false` + `alloc`**
- 好处：内核能给没有操作系统的目标编译。
- 代价：整个工作区一起编时，别的包打开的 std 特性会合并进来，单独编内核和整体编得到的特性集合不同，两种都要测。
- 没选：目标只是栏杆，不是单片机（第 2 节）；默认特性实测能编过（X14）。

**什么都不做：不加栏杆，靠评审守纯净**
- 好处：零成本。
- 代价：没人审代码，内核写进一个 `HashMap` 遍历或一次读时钟，I5 就会时好时坏。
- 没选：和背景第 3 条冲突。

## 4 理由和证据

1. no_std 下文件、网络、时钟、环境变量、线程、`println!` 在包里根本不存在，写了就编译不过，不用维护名单。〔基线第 2 节；review/overeng.md A1。评审判断〕
2. std 里有两样东西不是 I/O 却破坏重放：`HashMap`/`HashSet` 的 `RandomState` 每个进程随机取种子；`SystemTime::now()`、`Instant::now()` 让内核自己读时钟。按批评给的禁用名单这两样都拦不住。〔review/kernel-read.md 第 1 节第 1 条。评审判断〕
3. 参考模型里内核只用到有序容器、列表、字符串，没有一处需要 std；所有比较（重放 = 现场、测试向量）都要求遍历顺序固定。〔review/kernel-model.md 第 8 节，Python 参考模型的机器证据〕
4. 批评列的代价不成立：`core::error::Error` 自 Rust 1.81 稳定。〔review/research-rust.md 2.5，已核实〕内核的拒绝原因 `Reject` 是封闭枚举，本来不需要这个 trait。〔review/overeng.md A1〕
5. 特性会合并：同一依赖被多个包用时取特性的并集。〔review/research-rust.md 2.7，已核实〕临时工作区里单独看内核和看全工作区，serde_json 的特性不同。〔review/research-rust.md 2.9，调研时在临时工作区实测 `cargo tree`，只解析不编译〕这是选默认特性、不走候选 C 的原因之一。
6. `preserve_order` 会把 `Map` 换成插入序，任何一个依赖开了它，键的顺序就变。〔review/research-rust.md 2.11，源码 + 已核实〕所以 CI 要查。
7. 内核依赖闭包正好 11 个包。〔review/research-rust.md 2.14，调研时在临时工作区实测 `cargo tree`，只解析不编译〕
8. clippy 的禁用项要逐个列完整路径，没有按模块通配。〔review/research-rust.md 4.1.3，源码；4.1.5，页面未写，视为不支持〕这是候选 A 的主要代价。
9. 外部标准不要求内核 no_std；任何对接 MCP 的包都不可能 no_std。〔review/research-standards.md 第 0 节，已核〕这只说明 no_std 是自己的选择，不是反对的理由：MCP 客户端在 agent-std 里。
10. 成本：约 20 行代码，加每个文件一行 prelude；便宜模型偶尔碰到“找不到 `String`”这类一眼能改的错。〔review/overeng.md A1。评审估计，无实证〕
11. 带 `#![no_std]`、依赖 serde 和 serde_json 的内核骨架编得过。本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。〔基线第 15、21 节〕
12. 10 份评审里没有一份能推翻“保留 no_std”这条结论。〔基线第 21 节〕

## 5 后果

- 好的：内核碰 I/O、读时钟、用 `HashMap` 写不出来；I5 少一类随机失败。
- 坏的：
  - 每个文件一行 prelude；内核里不能打印调试。
  - 执行模型第一次写内核时会多几次编译往返，次数要在试跑里量（退出条件）。
- 对后面 phase：Phase 1 第 1、2 步的内核卡都受这条约束；退出只改一行，不影响别的包。
- 改掉的旧决定：
  - v1.1 第 2 节“`extern crate std` 测试模块除外”撤掉，改成没有例外（X3）。
  - 过度设计评审第 13 条建议的 `cfg_attr` 写法没采用，改成无条件 no_std（X3）。
  - 退出条件从 CF9 的“试跑时一个内核文件多出 3 次以上编译往返”改成第 2 节的写法：同一类错误、3 张以上的卡、各失败 2 次以上，由架构师或 owner 定（N71）。

## 6 什么时候重新考虑

1. 试跑或 Phase 1 里，同一类由 no_std 引起的编译错误让便宜模型在 3 张以上的内核任务卡上各失败 2 次以上：由架构师或 owner 决定是否按退出条件改成受限 std（第 2 节、N71）。
2. 内核出现一个只能靠 std 实现的需要（参考模型目前一处都没有）：先问能不能挪到运行时；挪不了才按退出条件改。
3. 真要给没有操作系统的目标编译内核：改走候选 C，并按单独编和整体编两种特性集合各测一次。
