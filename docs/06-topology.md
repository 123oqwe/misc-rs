# 06 任务拓扑和跑道

- 这份文档讲三件事：任务卡之间的先后从哪来、每个 phase 的波次和关键路径、一张卡从开工到合并怎么走。
- 两种内容：手写的说明，和 `<!-- generated:begin NAME -->` 到 `<!-- generated:end NAME -->` 之间的生成块。生成块由 `python3 -I tools/plan.py write` 重写，不手改；`python3 -I tools/plan.py write --check` 查它是不是最新的（CI 的 `plan` 作业从 P0-G05 起跑）。手写的说明不另抄生成块里的表，说到其中的数写明以哪一块为准。
- 卡的格式见 `docs/tasks/SCHEMA.md`；跑道的命令和故障处理见 `docs/05-runbook.md`。排工作顺序时 `tools/lane.sh`、`plan.py waves`、`plan.py next` 都现算，不读这份文档。

## 1 方法和证据 {#evidence}

先后关系有三类证据，可信程度不同，分开写。

### 1.1 编译器给的 {#evidence-compiler}

1. 包与包的依赖：来自 `cargo metadata --no-deps --offline --format-version 1`（只读清单，不编译、不联网）。

   | 包 | 依赖的本仓库包（正常） | 测试才用的本仓库包（dev-dependencies，带的特性） | 外部依赖（正常） |
   |---|---|---|---|
   | `agent-kernel` | 无 | 无 | `serde`、`serde_json` |
   | `agent-runtime` | `agent-kernel` | 无 | `async-trait`、`dunce`、`serde`、`serde_json`、`tokio` |
   | `agent-std` | `agent-runtime` | `agent-runtime`（`testkit`） | `async-trait`、`globset`、`process-wrap`、`regex`、`reqwest`、`serde`、`serde_json`、`sha2`、`tokio`、`toml`、`unicode-normalization` |
   | `agent-cli` | `agent-runtime`、`agent-std` | `agent-runtime`（`testkit`）、`agent-std`（`testkit`） | `clap`、`serde_json`、`tokio` |

   - 方向只有一条：`agent-kernel` ← `agent-runtime` ← `agent-std` ← `agent-cli`（`agent-cli` 另直接依赖 `agent-runtime`）。没有环。
   - 四个包的 `rust-version` 都是 `1.100`，`publish` 都是空表（不发布）。`agent-runtime` 有特性 `testkit = []`，`agent-std` 有 `testkit = ["tokio/net"]`。
   - 这张图只出了本机这一次。`cargo metadata` 不带目标过滤时已经含全部平台的依赖：Windows 专有的依赖（`windows-sys` 这一类，经 `process-wrap`、`tokio` 等进来）也在锁文件和依赖图里，但本机没有编过它们。
2. 骨架整体编得过，`Send + 'static` 断言（`crates/agent-runtime/src/assert_send.rs`，只在编译期查，函数不被调用）也在同一次编译里过了。本机做过什么只说这一句（`docs/02-architecture.md` 第 15 节原文）：

   本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。
3. 每个源码文件都进了编译：拿本机编 Phase 0 中间树（第 4.1 节的 `T4`、`T5`，四个包的源码和完整仓库相同）时 cargo 写下的依赖清单（`.d` 文件；cargo 1.100 把它放在编译目录的 `debug/build/<包>/<hash>/out/` 下），和 `find crates/<包>/src -name '*.rs'` 对：

   | 包 | `src/` 下的 `.rs` 文件 | 依赖清单里出现的 | 没进编译的 |
   |---|---|---|---|
   | `agent-kernel` | 28 | 28 | 0 |
   | `agent-runtime` | 30 | 30 | 0 |
   | `agent-std` | 46 | 46 | 0 |
   | `agent-cli` | 14 | 14 | 0 |

### 1.2 源码扫描给的 {#evidence-scan}

- 文件之间“谁引用谁”的图：`docs/04-spec/_generated/usegraph.json`，由 `tools/usegraph.py` 扫源码得出（118 个文件，就是四个包 `src/` 下的全部 `.rs`）。
- 这份引用图按骨架生成，Phase 1 起不再更新；重新生成用 `python3 -I tools/usegraph.py`（要 Python 3.11 以上，脚本用了 `tomllib`）。
- 它是启发式的，会漏也会错：只认文件最外层的 `pub` 条目名，同名就算引用。脚本在标准错误上报的“上游包用到下游包的名字”全是这种同名（`model`、`usage`、`status`、`get`、`session` 这类既是模块名又是条目名的词），不是真的反向依赖；真的方向以第 1.1 节的编译器结果为准。
- 它只用来提醒，不参与算先后。拿它对过一遍 `needs_real`：
  1. 卡 `owns` 的文件直接引用了别的卡还是桩的文件、却没写进 `needs_real` 的，有 35 处。逐条看过：全是只用类型（`Status`、`RuntimeError`、`Failure`、`Server`、`ToolDef`、`Layer`、`AskMode`、`Skill` 这类骨架里已经定稿的类型），或者同名误报（`model`、`write`、`read`、`exec`、`start`、`meta`、`Response`、`Table`、`assemble`、`reject`），或者卡的 `notes` 已经写明测试不走那里（`P1-S15` 自己造 `Server`；`P1-S44` 只写 `new`、`root`、`resolve`；`P1-R09` 的 `Session` 五个方法在骨架里已经转给 `Core`）。测试走不到，没有补。
  2. 反过来，`needs_real` 里不在 `owns` 的引用闭包里的文件，多数在集成卡和命令行卡上（端到端的测试要整条链都是真的：`P1-X04` 到 `P1-X10` 各 76 个：Phase 1 归卡的文件里去掉 `interactive.rs`。这七张卡的用例都走 `-p`、`--resume` 或进程内的 `oneshot::run`，不走交互模式，用不到 `P1-C07` 的真实现）；另一部分是扫描漏掉的模块路径调用（例如 `P1-S25`、`P1-S27` 经 `super::` 调 `sse`、`retry`、`http` 这些）。都是测试要用的，没有删。

### 1.3 声明的 {#evidence-declared}

- 每张卡的 `needs_real` 由写卡的人写明：这张卡的测试要用到哪些文件的**真实现**（不是桩）。
- `plan.py` 由它算先后：`depends_on` = `needs_real` 里每个文件归属的卡 ∪ `after` ∪（非骨架卡）本 phase 的全部骨架卡 ∪（phase 1 的卡）phase 0 的全部卡 ∪（phase N 的骨架卡）phase N-1 的全部卡。
- 写错了会在跑的时候自己暴露：写少了，红提交之后的 `cargo test --no-run` 能过，但测试撞上别人的 `todo!()`；`lane.sh` 认 panic 信息里的文件位置（`panicked at <文件>:<行>:<列>:`，下一行 `not yet implemented`），落在本卡 `owns` 以外就马上标 blocked，原因里写是哪个文件、归哪张卡，不白烧绿和修的轮数（`docs/05-runbook.md` 3.1 第 3、5 步）；写多了，只是开工晚了，不出错。
- 用测试替身就够的不写进 `needs_real`。冻结的真实现（`crates/agent-runtime/src/handles.rs`、`guard.rs`、`os.rs`、两个包的 `testkit/`、`effect_ctx.rs`、`store/jsonl.rs` 等）不归任何卡，也不出现在任何卡的 `owns`、`needs_real` 里：Phase 0 合并后它们就能用。

## 2 结论 {#conclusion}

骨架合并之后，任务之间没有编译先后；先后只来自“测试要用谁的真实现”和文件归属。

## 3 主干（必须串行）{#trunk}

1. Phase 0 的六个 PR：`P0-G01` → `P0-G02` → `P0-G03` → `P0-G04` → `P0-G05` → `P0-G06`，前一个合并了才开下一个（`docs/05-runbook.md` 8.1）。它们合并完就是 Phase 1 的骨架；Phase 1 的每张卡都依赖这六张。
2. 各 phase 的骨架卡：`P2-G01` 排在 Phase 1 全部卡之后、Phase 2 全部卡之前；`P3-G01`（P3-0）排在门 G2 之后、Phase 3 全部步骤之前。骨架卡由强模型做，不走 `tools/lane.sh`。
3. 主干卡（`trunk: true`，强模型直接开 PR，`lane.sh` 第 2 步拒做）：`P1-K13`、`P1-K14`、`P1-S29`、`P1-X13`、`P2-R01`、`P2-S03`、`P2-S07`、`P2-C01`、`P2-C03`、`P2-X04`、`P2-C02`。
4. Phase 1 里由 `needs_real` 串起来、只能一张接一张的链（每一环都要前一环的真实现）：
   - 内核主干：`P1-K01`（evolve、status）→ `P1-K02`（K1、K3、K4 和 T1、T12、T13）→ 八张规则卡 `P1-K03` 到 `P1-K10`（同一波，互相并行）→ `P1-K13`、`P1-K14`。
   - 执行器到驱动：`P1-K12`（截断）→ `P1-R06`（Exec 和内容入口）→ `P1-R07`（Prepare）→ `P1-R09`（驱动循环，另要全部内核规则、`P1-R03`、`P1-R04`、`P1-R05`）。
   - 七个调用到命令行：`P1-R09` → `P1-R10`（`Runtime`）→ `P1-R11`（几个 `Live*Link`、系统时钟、编号、密钥）→ `P1-C10`（`feed.rs`）→ `P1-C11`（`oneshot.rs`）→ `P1-C06`（`run.rs` 接线）→ `P1-C07`（交互模式）。
   - 端到端和门：验收 `P1-X04` 到 `P1-X10`（同一波，接在 `P1-C06` 后面，不等交互模式 `P1-C07`）→ `P1-X13`（门 G1，发 `v0.1.0`）。
5. Phase 2：`P2-G01` → `P2-S04` → `P2-S08` → `P2-S09` → `P2-C01` → `P2-C03` → `P2-X04`（门 G2）→ `P2-C02`（发 `v0.2.0`）。
6. Phase 3：没有任务卡，必须串行的链见第 4.5 节的步骤表和 `docs/tasks/phase3-steps.md` 的“必须串行的链”。

## 4 波次、关键路径、冲突检查 {#waves}

- “波次”只看同一个 phase 里的依赖：第 k 波的卡，依赖的卡都在前 k-1 波里。“压着的” = 传递依赖它的全部卡（跨 phase）的工作量之和（S=1、M=2、L=3）。
- 真正排工作用 `plan.py next --from-git`：一张卡的依赖全合并了就能开工，不用等同一波的别的卡。波次表只是全貌。

### 4.0 总览 {#summary}

<!-- generated:begin summary -->
| phase | 卡数 | cheap | strong | 波次数 | 最宽一波 | 关键路径卡数 | 关键路径工作量 |
|---|---|---|---|---|---|---|---|
| 0 | 6 | 0 | 6 | 6 | 1 | 6 | 18 |
| 1 | 147 | 65 | 82 | 11 | 57 | 11 | 28 |
| 2 | 17 | 7 | 10 | 8 | 7 | 8 | 18 |
| 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
<!-- generated:end summary -->

`strong` 的卡数和占比（卡数以上面的生成块为准，这张表只多算了占比和合计）：

| phase | 卡数 | strong | cheap | strong 占比 |
|---|---|---|---|---|
| 0 | 6 | 6 | 0 | 100.0% |
| 1 | 147 | 82 | 65 | 55.8% |
| 2 | 17 | 10 | 7 | 58.8% |
| 合计 | 170 | 98 | 72 | 57.6% |

- Phase 0 全是骨架卡，Phase 2 的骨架、主干、集成卡多，所以占比高。Phase 1 的 82 张 strong 里，集成和门（`P1-X01` 到 `P1-X24` 里除 `P1-X17`、`P1-X18` 外的 22 张）占 22 张，其余 60 张。
- `docs/02-architecture.md` 第 16 节说 strong 的卡数以第 4.0 节为准（那里写的 Phase 1 是 29/85，是骨架期的数；加上第 1 到 3 波的 41 张卡以后看上面的表），Phase 2 是 10/17。

要花钱、owner 批准后才做的卡（`notes` 里写了 owner 批准的）：

| 卡 | 花在哪 | 没批准时 |
|---|---|---|
| `P1-S29` | 两家真实模型接口各跑几次（`network: true`），录真机的流 | 不做；测试都标 `#[ignore]`，平时的 CI 不跑 |
| `P1-X12` | `nightly.yml` 里两个调真模型的作业（真模型版的 A1、对 pi 的成绩表） | 仓库变量 `NIGHTLY_LIVE` 不设成 `true`，这两个作业不跑；参考模型的穷举照跑，不要密钥 |
| `P1-X13` | 门 G1 清单里的成绩表那一条 | 卡停在这一条，开标 `blocked` 的草稿 PR 写明 |

另外，`docs/05-runbook.md` 要求 `P0-G06` 合并后手动触发一次 `release.yml`，私有仓库里 macOS、Windows 的 runner 有倍率，先问 owner；这一条写在 runbook 里，不在卡的 `notes` 里。

### 4.1 Phase 0 {#phase0}

<!-- generated:begin phase0 -->
| 波次 | id | 标题 | tier | size | 只改哪些文件 | 依赖（同 phase） | 合并后放开（同 phase） |
|---|---|---|---|---|---|---|---|
| 1 | P0-G01 | Phase 0 第 1 个 PR：工作区、依赖、工具链、CI、栏杆脚本、四个包的清单和占位、根目录说明、不 include 源码的文档 | strong | L | `.cargo/config.toml`、`.gitattributes`、`.gitignore` 等 37 个 | — | P0-G02 |
| 2 | P0-G02 | Phase 0 第 2 个 PR：内核的全部类型和函数签名、手写的序列化和它的测试、内核的 AGENTS.md、include 内核源码的 spec | strong | L | `crates/agent-kernel/AGENTS.md`、`crates/agent-kernel/src/*.rs`、`crates/agent-kernel/src/decide/*.rs` 等 5 个 | P0-G01 | P0-G03 |
| 3 | P0-G03 | Phase 0 第 3 个 PR：运行时的六个接口、上下文类型、Send 断言、真实现的 handles、guard、os 和 testkit、两个自测、include 运行时源码的 spec | strong | L | `crates/agent-runtime/src/*.rs`、`crates/agent-runtime/src/effects/*.rs`、`crates/agent-runtime/src/testkit/*.rs` 等 7 个 | P0-G02 | P0-G04 |
| 4 | P0-G04 | Phase 0 第 4 个 PR：agent-std 和 agent-cli 的全部源码（桩和真实现）、资产文件、假模型服务器和它的自测、部署冒烟测试、include 这两个包的 spec | strong | L | `crates/agent-std/models.toml`、`crates/agent-std/profiles/default.toml`、`crates/agent-std/profiles/readonly.toml` 等 53 个 | P0-G03 | P0-G05 |
| 5 | P0-G05 | Phase 0 第 5 个 PR：参考模型、向量和 golden、SSE 样板、向量运行器、任务卡和冻结清单、读任务卡的脚本、生成的拓扑文件、CODEOWNERS、include 它们的 spec | strong | L | `model/*`、`crates/agent-kernel/tests/common/mod.rs`、`crates/agent-kernel/tests/vectors_parse.rs` 等 40 个 | P0-G04 | P0-G06 |
| 6 | P0-G06 | Phase 0 第 6 个 PR：发布和安装（release.yml、两个安装脚本和说明、打包脚本），CI 的部署冒烟从这个 PR 起跑 | strong | L | `.github/workflows/release.yml`、`install/install.sh`、`install/install.ps1` 等 5 个 | P0-G05 | — |
<!-- generated:end phase0 -->

六个 PR 的切法用机器验过（本机 macOS、只编译）：在空目录里依次 `python3 -I tools/plan.py slice P0-G0<k> --bundle <交付目录> --root <空目录>`，k 从 1 到 6，每次之后留一份中间树 `T<k>`；`T1` 到 `T5` 用仓库钉的 1.100.1 做 `cargo check --workspace --all-targets --locked`（只编译、不运行，2026-12-13），`T6` 就是完整的仓库。

| PR | slice 拷进的文件 | 写的占位 | 中间树的文件数 | 编译错误 | 编译警告 | 耗时 |
|---|---|---|---|---|---|---|
| `P0-G01` | 60 | 6（4 个入口、2 个测试） | 66 | 0 | 0 | 16 秒 |
| `P0-G02` | 31 | 0 | 96 | 0 | 0 | 25 秒 |
| `P0-G03` | 34 | 0 | 128 | 0 | 0 | 45 秒 |
| `P0-G04` | 77 | 0 | 202 | 0 | 0 | 117 秒 |
| `P0-G05` | 98 | 0 | 300 | 0 | 0 | 13 秒 |
| `P0-G06` | 5 | 0 | 305 | 完整的仓库，这里没编 | 完整的仓库，这里没编 | 不适用 |

- 表里的文件数按 2026-12-15 的交付目录：`tools/lane_sim/` 的 4 个文件（不是 Rust 文件）那时已在 `P0-G05`，所以比下面 12-13 那次多 4 个；编译那三列是 12-13 的结果。12-14 之后改过的 4 个代码文件（N127、N137）没在本机再编，由 Phase 0 的 CI 验。
- 第六次之后中间树和交付目录 `diff -r`（排除 `.DS_Store`、`target`、`__pycache__`）没有差异：每个文件都恰好被一张骨架卡的 `creates` 盖住。
- `crates/agent-runtime/Cargo.toml` 声明了 `[[test]] name = "testkit_selfcheck"`，`crates/agent-std/Cargo.toml` 声明了 `[[test]] name = "fake_server_selfcheck"`，这两个清单在 `P0-G01` 就进来了（它们是工作区成员，只能在第一个 PR），而对应的测试文件到 `P0-G03`、`P0-G04` 才有；没有文件，cargo 读清单时就报错。所以 `slice` 给清单里声明了 `[[test]]`、工作树里还没有的测试文件写一行占位（`docs/05-runbook.md` 8.1），后面的 PR 拷真文件时盖掉：`T1`、`T2` 里两个都是占位，`T3` 里 `testkit_selfcheck.rs` 是真文件、`fake_server_selfcheck.rs` 还是占位，`T4` 起两个都是真文件。`T1`、`T2`、`T3` 的数是加了这条之后重切重编的。`T2` 第一次编报了 2 个错误，是本机验证的做法造成的：六棵树是同一时刻切出来的，cargo 按修改时间把 `T1` 留在共用编译目录里的内核占位当成最新的；把 `T2` 的文件 touch 一遍重编，0 个错误（`T3` 编之前也先 touch）。
- 不用 cargo 的检查在六棵树里都过了：`python3 -I tools/spec_include.py --check` 退出码 0；`python3 -I tools/check_elision.py` 0 处命中（查的文件数依次是 42、72、104、174、195、195）；`tools/check_rails.sh` 里不用 cargo 的八条（`kernel-no-std`、`kernel-lints`、`tools-ext-io`、`os-only`、`no-ruling-refs`、`no-design-paths`、`frozen-stubs`、`no-cfg-test`；`kernel-lints`、`frozen-stubs` 在输入文件到齐之前由脚本自己跳过）0 处违反；两条用 `cargo tree` 的（`kernel-deps`、`preserve-order`）没在本机跑。
- `ci.yml` 里用“文件存在才跑”挡住的步骤，判断用的文件恰好在 `docs/04-spec/16-ci-and-gates.md` 1.3 表写的那个 PR 第一次出现：`crates/agent-runtime/tests/testkit_selfcheck.rs`、`crates/agent-std/tests/fake_server_selfcheck.rs` 在 `T1` 就有（占位，这两步从 `P0-G01` 起对着占位空跑，0 个测试；真文件分别在 `T3`、`T4`）；`crates/agent-runtime/tests/os_selfcheck.rs` 在 `T3`；`tools/plan.py`、`tools/check_paths.py`、`tools/check_tdd.py`、`model/kernel_model.py` 在 `T5`；`install/install.sh` 在 `T6`。`ci.yml` 的作业是 9 个加三个系统的 `test`，共 12 个必过检查，和那张表一致。
- 每个 spec 文件进哪个 PR 按它 include 的文件算（不 include 东西的进 `P0-G01`，否则和它 include 的最后一个文件同一个 PR），18 个文件和 `phase0.json` 的 `creates` 全部一致。
- 生成块不再带文件归属的统计之后（第 4.6 节），2026-12-13 在本机又切了一遍六个 PR（做法和本节开头写的一样，只切、不编译）：中间树的文件数还是 66、96、128、202、296、301，`T6` 和交付目录 `diff -r` 没有差异；`T5`、`T6` 上 `python3 -I tools/plan.py check` 和 `python3 -I tools/plan.py write --check` 退出码都是 0（`check` 报的文件归属，`T5` 是共 296 个、冻结 219 个，`T6` 是共 301 个、冻结 224 个；生成块两棵树一样）。同一天把 8 张卡（`P1-K05`、`P1-R05`、`P1-S41`、`P1-S44`、`P1-S49`、`P1-S25`、`P1-S07`、`P1-C01`）试做的产出各放进一份仓库副本，测试一个提交、实现一个提交，当成任务 PR：8 份上 `plan.py check`、`plan.py write --check` 退出码都是 0。这些都是本机预演，没有在 CI 上跑过。
- 2026-12-13 各处改完之后，在本机把同样 8 张卡的试做产出照上一条的做法再当成任务 PR 预演一遍：8 份上 `python3 -I tools/check_paths.py --task <id> --base main`、`python3 -I tools/check_tdd.py --task <id> --base main`、`python3 -I tools/spec_include.py --check`、`python3 -I tools/check_elision.py`、`python3 -I tools/plan.py check`、`python3 -I tools/plan.py write --check` 退出码全是 0（`spec_include.py --check` 不比归卡文件的代码块之后，改了 `owns` 里被 spec 引用的源文件的那几张也不红）；`tools/check_rails.sh` 只剩要 `cargo tree` 的 `kernel-deps`、`preserve-order` 两条报错（预演里的 `cargo` 是假的，跑不起来），别的规则 0 处违反。这是本机预演，没有在 CI 上跑过。

### 4.2 Phase 1 {#phase1}

<!-- generated:begin phase1 -->
| 波次 | id | 标题 | tier | size | 只改哪些文件 | 依赖（同 phase） | 合并后放开（同 phase） |
|---|---|---|---|---|---|---|---|
| 1 | P1-R01 | 名字表：Table::add（重名报错）、Table::overlay（按层叠，不可信的只记不改）、Registry::new | cheap | S | `crates/agent-runtime/src/registry.rs` | — | P1-C03, P1-C05, P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R08, P1-R10, P1-R11, P1-S03, P1-S06, P1-S07, P1-S09, P1-S12, P1-S14, P1-S24, P1-S31, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-K01 | evolve 和对外状态 status：把一条事件折叠进状态，由状态算出对外状态 | strong | M | `crates/agent-kernel/src/evolve.rs`、`crates/agent-kernel/src/status.rs` | — | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K13, P1-K14, P1-R07, P1-R09, P1-R10, P1-R11, P1-X01, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-K11 | 视图 view：由日志算出发给模型的那串消息（VW1–VW8） | cheap | M | `crates/agent-kernel/src/view.rs` | — | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K14, P1-K15, P1-R04, P1-R07, P1-R09, P1-R10, P1-R11, P1-X01, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-K12 | 截断 truncate：过长的工具输出留头留尾，中间放固定的标记 | cheap | M | `crates/agent-kernel/src/truncate.rs` | — | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R06, P1-R09, P1-R10, P1-R11, P1-S11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-R05 | Gate 执行器：找调用、查工具和参数、inspect、解析路径、换 Keyed 键、过钩子 2 取最严、回 Gated | strong | M | `crates/agent-runtime/src/effects/gate.rs` | — | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R06, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-R03 | 订阅流 UpdateStream：先交补的、再接实时的，去重，慢了发 Lagged，停了发 Err(Stopped) 后结束 | cheap | S | `crates/agent-runtime/src/subscribe.rs` | — | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R09, P1-R10, P1-R11, P1-R19, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S44 | 本地 Env 建立和路径解析：根目录查验、找 shell、resolve 六步（例子表当用例） | cheap | M | `crates/agent-std/src/env/local.rs` | — | P1-C05, P1-C06, P1-C07, P1-C09, P1-S45, P1-S46, P1-S67, P1-S69, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X35, P1-X41 |
| 1 | P1-S20 | SSE 解析器：按块喂字节、凑齐事件、单条事件上限、结尾不完整 | cheap | S | `crates/agent-std/src/provider/sse.rs` | — | P1-C06, P1-C07, P1-C09, P1-S24, P1-S25, P1-S26, P1-S27, P1-S65, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S21 | 出错归类：状态码和错误体到 FailClass 的固定表，overflow_pattern，抹掉密钥 | cheap | S | `crates/agent-std/src/provider/classify.rs` | — | P1-C06, P1-C07, P1-C09, P1-S24, P1-S25, P1-S26, P1-S27, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S28 | 思考块回放（D7 的三条）和两种协议共用的整形：来源标注、摘要、图片能不能发、base64 | cheap | M | `crates/agent-std/src/provider/shape.rs` | — | P1-S25, P1-S27, P1-S52, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X36, P1-X40 |
| 1 | P1-S22 | 重试：退避的纯函数、retry-after、只重试两类、报 ModelDelta::Retry、退避中认取消 | cheap | S | `crates/agent-std/src/provider/retry.rs` | — | P1-C06, P1-C07, P1-C09, P1-S25, P1-S27, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X36 |
| 1 | P1-S23 | HTTP 客户端：唯一的建客户端函数、回环地址不走代理、三个超时、retry-after、读响应体 | cheap | M | `crates/agent-std/src/provider/http.rs` | — | P1-S25, P1-S27, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X35 |
| 1 | P1-S30 | 图片：从文件头认类型和宽高（image_info）、一次请求里挑哪几张发（pick_images）、三个常量 | cheap | S | `crates/agent-std/src/provider/image.rs` | — | P1-S25, P1-S27, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S13 | MCP 的 stdio 帧和连接：请求编号、等回答、分派服务发来的消息、新一代的 _meta | cheap | M | `crates/agent-std/src/ext/mcp/frame.rs` | — | P1-C05, P1-C06, P1-C07, P1-C09, P1-S14, P1-S15, P1-S51, P1-S63, P1-S68, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-C02 | 退出码：由对外状态、运行时错误取退出码（Exit::from_status、from_error） | cheap | S | `crates/agent-cli/src/exit.rs` | — | P1-C06, P1-C07, P1-C08, P1-C09, P1-C10, P1-C11, P1-R16, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S40 | jsonl 行格式和扫描：文件名、编码一行、认坏行和半行、sha256 | cheap | S | `crates/agent-std/src/store/jsonl_line.rs` | — | P1-C06, P1-C07, P1-S41, P1-S42, P1-S43, P1-S54, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S01 | 配置的层：可信判断、标准层清单、项目是否在 [trust] projects 里 | cheap | S | `crates/agent-std/src/config/layers.rs` | — | P1-C05, P1-C06, P1-C07, P1-C09, P1-S06, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S02 | models.toml 的解析和内置模型表 | cheap | S | `crates/agent-std/src/config/models.rs` | — | P1-C05, P1-C06, P1-C07, P1-C09, P1-S06, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S04 | SKILL.md 开头字段的手写解析 | cheap | M | `crates/agent-std/src/config/skills.rs` | — | P1-C05, P1-C06, P1-C07, P1-C09, P1-S06, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S05 | 内置提示词表 | cheap | S | `crates/agent-std/src/config/prompts.rs` | — | P1-C05, P1-C06, P1-C07, P1-C09, P1-S06, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-C01 | 参数组合的规矩和 --max-cost 的换算（args::parse 的第二步、cost_micros） | cheap | M | `crates/agent-cli/src/args.rs` | — | P1-C06, P1-C07, P1-C09, P1-C11, P1-C12, P1-K16, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S49 | edit 工具：精确替换多处、唯一和不重叠、保留 CRLF 和 BOM、pi 的报错原文 | cheap | M | `crates/agent-std/src/tools/edit.rs` | — | P1-C06, P1-C07, P1-C09, P1-S12, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X32, P1-X39 |
| 1 | P1-S50 | bash 工具：Shell 命令、输出转进度、超时和取消、退出码、采集标记 | cheap | S | `crates/agent-std/src/tools/bash.rs` | — | P1-C06, P1-C07, P1-C09, P1-S12, P1-S59, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X41 |
| 1 | P1-S47 | read 工具：偏移和行数、续读提示、大文件和非普通文件、图片存成内容块、读 blob:<hash> | cheap | M | `crates/agent-std/src/tools/read.rs` | — | P1-C06, P1-C07, P1-C09, P1-S12, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X41 |
| 1 | P1-C04 | 停止信号：StopSignals::new、next（os_signals.rs） | cheap | S | `crates/agent-cli/src/os_signals.rs` | — | P1-C06, P1-C07, P1-C10, P1-C11, P1-C16, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S08 | 说明文件扩展：找 AGENTS.md 拼成提示词一段 | cheap | S | `crates/agent-std/src/ext/instructions.rs` | — | P1-C06, P1-C07, P1-C09, P1-S12, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-S48 | write 工具：整份写、原子、建上级目录（由 Env 做）、目录和只读根的报错 | cheap | S | `crates/agent-std/src/tools/write.rs` | — | P1-C06, P1-C07, P1-C09, P1-S12, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 1 | P1-X11 | evals/basic 的 20 道小题和 evals/run.sh：对 pi 的成绩表用的题目、检查脚本和跑法 | strong | L | — | — | P1-X12, P1-X13 |
| 1 | P1-C13 | CLI 的 feed、单次运行、交互模式补 10 个测试 | strong | L | — | — | — |
| 1 | P1-C14 | CLI 的参数、打印、run、open、doctor 补 7 项测试 | cheap | M | — | — | — |
| 1 | P1-R14 | runtime 补 13 项测试（含 100 个并发输入、同一请求 ID 并发 10 次） | cheap | L | — | — | — |
| 1 | P1-R15 | 同一个运行时里多个会话互不影响的 9 个测试 | strong | L | — | — | — |
| 1 | P1-S55 | 配置、指令、压缩、工具补 14 项测试 | cheap | M | — | — | — |
| 1 | P1-S56 | provider 补 14 项测试 | cheap | L | — | — | — |
| 1 | P1-S57 | 存储和本机环境补 7 项测试 | cheap | S | — | — | — |
| 1 | P1-S58 | Env 契约测试，同一组用例跑 MemEnv 和 LocalEnv | cheap | M | — | — | — |
| 1 | P1-X14 | 性能报告进 CI，先只报数做基线 | strong | L | — | — | — |
| 1 | P1-X15 | CI 门和检查脚本的漏洞，加检查脚本自测 | strong | L | — | — | — |
| 1 | P1-X16 | 评测的有效性和成绩表 | strong | L | — | — | — |
| 1 | P1-X17 | 安装和发版的 8 个测试缺口（含坏包覆盖安装、升级不动数据、只发 CI 绿过的提交） | cheap | L | — | — | — |
| 1 | P1-X18 | 跑道的自测跟上 Cubic（补假 gh、补合并等待的场景、进 CI 的 plan 作业） | cheap | M | — | — | — |
| 1 | P1-X19 | 评分器的反例（每题加会判错的样本，修判得太松的评分器） | strong | M | — | — | — |
| 1 | P1-X20 | v0.1.0 留下的会话新版本能接着用 | strong | L | — | — | — |
| 1 | P1-X21 | 外部项目只用公开接口接进来 | strong | M | — | — | — |
| 1 | P1-X22 | 三处测试自己会判错 | strong | M | — | — | — |
| 1 | P1-X23 | CLI 验收测试加严，加一道多步骤带一次失败的 | strong | M | — | — | — |
| 1 | P1-X24 | 第二套评测，12 道有区分度的题 | strong | L | — | — | — |
| 1 | P1-X25 | 补 #205 变异测试缺口的测试（#283/#284/#285，只加测试） | cheap | M | — | — | — |
| 1 | P1-X26 | 补 #205 变异测试：35 条卡死路径改成快速失败 | strong | M | — | — | — |
| 1 | P1-X27 | 第 1 波 #205 覆盖率盲区：wire.rs 和低覆盖文件补测试 | strong | M | — | — | — |
| 1 | P1-X28 | 补充变异探测补测试：agent-std provider 和 config 的 83 个缺口 | strong | L | — | — | — |
| 1 | P1-X29 | 补充变异探测补测试：agent-std provider 的 classify/http/sse 与流/整形缺口 | strong | M | — | — | — |
| 1 | P1-X30 | 补充变异探测补测试：agent-std env/local_exec、tools、compact、config、jsonl_lock 缺口 | strong | M | — | — | — |
| 1 | P1-X31 | 补充变异探测补测试：agent-std ext 的 48 个缺口 | strong | L | — | — | — |
| 1 | P1-X33 | CI 的门补上绕得过去的口子 | strong | M | — | — | — |
| 1 | P1-X34 | 三个会抖的测试改稳，CI 少花机时 | strong | S | — | — | — |
| 1 | P1-X37 | 评测记下多出来的文件、Pi 的步数和过程记录 | strong | M | — | — | — |
| 2 | P1-K02 | K1 的 Tx::emit、K3 step、K4 advance，连同用到它们的 T1 Send 和 T12、T13 继续 | strong | M | `crates/agent-kernel/src/tx.rs`、`crates/agent-kernel/src/decide/common.rs`、`crates/agent-kernel/src/decide/send.rs` 等 4 个 | P1-K01 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K13, P1-K14, P1-K16, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-R04 | CallModel 执行器：把视图换成发给模型的消息、转发增量和重试提示、调 Provider、回 ModelDone 或 ModelFailed | strong | M | `crates/agent-runtime/src/effects/model.rs` | P1-K11 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R07, P1-R09, P1-R10, P1-R11, P1-R20, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-R06 | Exec 执行器和内容入口：跑工具、转进度、遮盖 → 截断 → 存全文、改过参数加一句、回 ToolDone | strong | L | `crates/agent-runtime/src/effects/exec.rs`、`crates/agent-runtime/src/ingest.rs` | P1-K12, P1-R05 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R07, P1-R09, P1-R10, P1-R11, P1-R17, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-S31 | 用量和花费：Tokens、cost_micros（分档、先乘加再整除）、usage（定 served_by、选算价的条目、拼 Usage） | cheap | S | `crates/agent-std/src/provider/usage.rs` | P1-R01 | P1-S24, P1-S25, P1-S26, P1-S27, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-R08 | 装配：按名字取工具和扩展、每个扩展 assemble、拼系统提示词、定工具清单和 emit 的 owner | cheap | M | `crates/agent-runtime/src/assemble.rs` | P1-R01 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R10, P1-R11, P1-R19, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-S45 | 本地 Env 的四个文件方法：读、写（原子写）、取元数据、列目录 | cheap | M | `crates/agent-std/src/env/local_files.rs` | P1-S44 | P1-C05, P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-S60, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X32 |
| 2 | P1-S03 | 权限档文件的解析、检查、内置的两份，和权限档里工具名的检查（check_tools） | cheap | S | `crates/agent-std/src/config/profiles.rs` | P1-R01 | P1-C05, P1-C06, P1-C07, P1-C09, P1-S06, P1-S07, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-S11 | 压缩器 none 和 summary | cheap | M | `crates/agent-std/src/compact/none.rs`、`crates/agent-std/src/compact/summary.rs` | P1-K12 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-S12, P1-S64, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-C08 | 报错：Failure 和三张报错表（errors.rs） | cheap | M | `crates/agent-cli/src/errors.rs` | P1-C02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R16, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-S46 | 本地 Env 起进程：找程序、白名单、整组杀、超时取消、采集封顶、记住当前目录；os_spawn 的进程树 | strong | L | `crates/agent-std/src/env/local_exec.rs`、`crates/agent-std/src/env/os_spawn.rs` | P1-S44 | P1-C05, P1-C06, P1-C07, P1-C09, P1-C16, P1-S59, P1-S66, P1-S69, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X35 |
| 2 | P1-S43 | jsonl 写锁和截半行：单独的锁文件、try_lock、拿锁时截掉日志结尾的半行、守卫丢掉放锁、进程死了自动放锁 | strong | M | `crates/agent-std/src/store/jsonl_lock.rs` | P1-S40 | P1-C06, P1-C07, P1-S41, P1-S42, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-S14 | MCP 起服务、两代握手（探测和退回）、列工具、关服务 | strong | L | `crates/agent-std/src/ext/mcp/handshake.rs` | P1-R01, P1-S13 | P1-C05, P1-C06, P1-C07, P1-C09, P1-C15, P1-R19, P1-S68, P1-S69, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-C03 | 输出渲染：--json 的一行、给人看的流式输出、批准提示、list 和 sessions 的表（print.rs） | cheap | L | `crates/agent-cli/src/print.rs` | P1-R01 | P1-C06, P1-C07, P1-C10, P1-C11, P1-C12, P1-C15, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X32 |
| 2 | P1-S15 | MCP 工具：说明和 inspect、代调 tools/call、结果换算和存内容块、取消和超时 | cheap | L | `crates/agent-std/src/ext/mcp/tool.rs` | P1-S13 | P1-C06, P1-C07, P1-C09, P1-R19, P1-S51, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-S09 | skills 扩展：把 skill 清单写进提示词 | cheap | S | `crates/agent-std/src/ext/skills.rs` | P1-R01 | P1-C06, P1-C07, P1-C09, P1-S12, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 2 | P1-X01 | 旧日志：golden/v1 的 11 份日志照旧读得出，折叠出的状态、视图、对外状态和期望一致 | strong | S | — | P1-K01, P1-K11 | P1-X13 |
| 2 | P1-X12 | nightly.yml：每晚穷举参考模型；仓库变量 NIGHTLY_LIVE 是 true 时再跑 A1 真模型版和对 pi 的成绩表 | strong | M | — | P1-X11 | P1-X13 |
| 2 | P1-K15 | view() 是平方复杂度，长会话每轮越来越慢 | strong | S | — | P1-K11 | — |
| 2 | P1-S63 | MCP 的畸形回复不当成功；长消息不重复扫描 | strong | S | — | P1-S13 | — |
| 2 | P1-X39 | edit 精确找不到时宽松再找一次，只动真正要换的字节 | strong | M | — | P1-S49 | — |
| 2 | P1-X41 | 参数写 null 当没写，路径认开头的 ~ | strong | S | — | P1-S44, P1-S47, P1-S50 | — |
| 3 | P1-K03 | T2、T2b：准备的回报（Prepared、PrepareFailed） | cheap | S | `crates/agent-kernel/src/decide/prepared.rs` | P1-K01, P1-K02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K13, P1-K14, P1-K16, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-K04 | T3、T4：模型的回报（ModelDone 分配调用编号、ModelFailed 强制压缩或停下） | cheap | M | `crates/agent-kernel/src/decide/model.rs` | P1-K01, P1-K02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K13, P1-K14, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-K05 | T5 闸门回报和 W 分波：落不合法和拒绝的结果、整批去等批准、或开始一波 | cheap | M | `crates/agent-kernel/src/decide/gated.rs`、`crates/agent-kernel/src/wave.rs` | P1-K01, P1-K02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K13, P1-K14, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-K06 | T6 批准：落 Resumed{Approval}、被否的调用落 Denied、再往前走 | cheap | S | `crates/agent-kernel/src/decide/approval.rs` | P1-K01, P1-K02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K13, P1-K14, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-K07 | T7 工具回报：落用量和结果，之前在执行就往前走 | cheap | S | `crates/agent-kernel/src/decide/tool_done.rs` | P1-K01, P1-K02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K13, P1-K14, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-K08 | T9、T10、T11：三种停（做完这步再停、立刻停、结束会话） | cheap | S | `crates/agent-kernel/src/decide/cancel.rs` | P1-K01, P1-K02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K13, P1-K14, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-K09 | T14 恢复：在跑的调用落 Unknown，之前在跑就落 Crashed | cheap | S | `crates/agent-kernel/src/decide/recover.rs` | P1-K01, P1-K02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K13, P1-K14, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-K10 | T15 扩展落自定义事件 | cheap | S | `crates/agent-kernel/src/decide/custom.rs` | P1-K01, P1-K02 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-K13, P1-K14, P1-R09, P1-R10, P1-R11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-R07 | Prepare 执行器：调压缩器、钩子 1 注入（origin 换成扩展）、注入的内容过内容入口、回 Prepared 或 PrepareFailed | strong | M | `crates/agent-runtime/src/effects/prepare.rs` | P1-K01, P1-K11, P1-R04, P1-R06 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R09, P1-R10, P1-R11, P1-R18, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-S24 | anthropic 的流解析：事件到增量和整条回答、工具参数分片、思考块、停止原因、用量 | cheap | L | `crates/agent-std/src/provider/anthropic_stream.rs` | P1-R01, P1-S20, P1-S21, P1-S31 | P1-S25, P1-S52, P1-S62, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-S26 | openai_compat 的流解析：chunk 到增量和整条回答、tool_calls 按 index 拼、reasoning_content、两种用量写法 | cheap | M | `crates/agent-std/src/provider/openai_stream.rs` | P1-S20, P1-S21, P1-S31 | P1-S27, P1-S52, P1-S62, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X35 |
| 3 | P1-S06 | config::load：按层读文件、叠表、合并 config.toml、全局说明文件、警告 | cheap | L | `crates/agent-std/src/config/loader.rs` | P1-R01, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05 | P1-C05, P1-C06, P1-C07, P1-C09, P1-S60, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-S41 | jsonl 建、追加、读、列：一批一行一次落盘，核对序号，读时跳过半行，没拿锁的追加返回 Locked；拿锁之后的追加在这张卡测 | strong | M | `crates/agent-std/src/store/jsonl_log.rs` | P1-S40, P1-S43 | P1-C06, P1-C07, P1-S42, P1-S52, P1-S54, P1-S61, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-S07 | 权限扩展：evaluate 和钩子 2 | cheap | M | `crates/agent-std/src/ext/permissions.rs` | P1-R01, P1-S03 | P1-C06, P1-C07, P1-C09, P1-S12, P1-S67, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 3 | P1-R17 | 工具的 Unknown 说明和 panic 信息也要脱敏 | strong | S | — | P1-R06 | — |
| 3 | P1-S51 | MCP 调用：服务不读标准输入时，超时和取消都管不住；被丢掉的调用留在 pending 表里 | strong | S | — | P1-S13, P1-S15 | — |
| 3 | P1-S59 | exec 等待循环的 4 个竞争、输出背压、多字节字符被切开 | strong | M | — | P1-S46, P1-S50 | — |
| 3 | P1-S64 | 摘要不是正常结束的不算数 | strong | S | — | P1-S11 | — |
| 3 | P1-S66 | 命令退出以后的收尾有总上限，采集尾部改用环形缓冲 | strong | S | — | P1-S46 | — |
| 4 | P1-R09 | 驱动循环：Core、spawn、收信 → decide → 落盘 → 折叠 → 发布（订阅方、钩子 4）→ 派发 effect → 停稳，落盘失败和 panic 时收尾 | strong | L | `crates/agent-runtime/src/driver.rs` | P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R10, P1-R11, P1-R12, P1-R13, P1-R19, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 4 | P1-S27 | openai_compat 的 Provider：拼请求、思考参数和 DeepSeek 回放、图片、发、重试、出错信息 | cheap | L | `crates/agent-std/src/provider/openai_compat.rs` | P1-S20, P1-S21, P1-S22, P1-S23, P1-S26, P1-S28, P1-S30, P1-S31 | P1-C06, P1-C07, P1-C09, P1-S12, P1-S29, P1-S62, P1-S65, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X36, P1-X40 |
| 4 | P1-S25 | anthropic 的 Provider：拼请求、发、流解析、重试、出错信息、图片和思考块的整形 | cheap | L | `crates/agent-std/src/provider/anthropic.rs` | P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S28, P1-S30, P1-S31 | P1-C06, P1-C07, P1-C09, P1-R20, P1-S12, P1-S29, P1-S65, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X35, P1-X36 |
| 4 | P1-S42 | jsonl 内容块：按会话放、临时文件落盘改名再同步目录、两个上限、读时核对 sha256；过 Store 一致性套件 | cheap | M | `crates/agent-std/src/store/jsonl_blobs.rs` | P1-S40, P1-S41, P1-S43 | P1-C06, P1-C07, P1-S53, P1-S61, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X32 |
| 4 | P1-C05 | doctor 里和配置有关的检查：配置、模型、权限档、密钥、MCP 服务、tls；configured_shell（doctor_config.rs） | cheap | M | `crates/agent-cli/src/doctor_config.rs` | P1-R01, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S13, P1-S14, P1-S44, P1-S45, P1-S46 | P1-C15, P1-S69, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 4 | P1-K13 | 全表、规则 U、深层随机向量和 PRD 四例：全部规则接好之后整体跑一遍 | strong | S | — | P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10 | P1-X13 |
| 4 | P1-K14 | 模拟测试 sim.rs：固定种子的随机输入 × 崩溃点，逐步查 I1–I14 | strong | L | — | P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11 | P1-X13 |
| 4 | P1-K16 | 压缩之后查预算；I13 和 CLI 帮助 | strong | M | — | P1-C01, P1-K02, P1-K03 | — |
| 4 | P1-R18 | 取消时不丢压缩的用量 | strong | S | — | P1-R07 | — |
| 4 | P1-S52 | 会话日志能写进读不回来的行：工具参数嵌套过深后会话再也打不开 | strong | M | — | P1-S24, P1-S26, P1-S28, P1-S41 | — |
| 4 | P1-S54 | 列会话只读第一行；日志文件名和会话 ID 要一致 | strong | S | — | P1-S40, P1-S41 | — |
| 4 | P1-S60 | Windows 上的 2 个问题（只读位连带硬链接、长路径的 skill 被跳过） | strong | S | — | P1-S06, P1-S45 | — |
| 4 | P1-S67 | Windows 长路径在根目录判断和权限规则里一致 | strong | S | — | P1-S07, P1-S44 | — |
| 5 | P1-R10 | 运行时：Runtime::new、start、open、list，会话表，RuntimeHandle 背后的 LiveRuntimeLink | cheap | L | `crates/agent-runtime/src/runtime.rs` | P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-R11, P1-R16, P1-R19, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 5 | P1-S12 | register()：把 agent-std 的默认实现登记进名字表 | cheap | S | `crates/agent-std/src/registration.rs` | P1-R01, P1-S07, P1-S08, P1-S09, P1-S11, P1-S25, P1-S27, P1-S47, P1-S48, P1-S49, P1-S50 | P1-C06, P1-C07, P1-C09, P1-S69, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 5 | P1-S29 | 真机对照：两家真实接口各跑几次，确认样板流和未核实的几件事，录下真机的流 | strong | M | — | P1-S25, P1-S27 | P1-X13 |
| 5 | P1-R12 | 丢掉会话时在途的结果照样落盘；取消不等慢钩子 | strong | M | — | P1-R09 | — |
| 5 | P1-R13 | 每个 effect 派发前深拷贝整个日志（先量再改） | strong | S | — | P1-R09 | — |
| 5 | P1-R20 | 一次调模型只读一遍日志，不再每张图重读 | strong | S | — | P1-R04, P1-S25 | — |
| 5 | P1-S53 | 内容块：并发 put_blob 时额度管不住；越存越慢；同长的损坏块重存不能恢复 | strong | M | — | P1-S42 | — |
| 5 | P1-S61 | 存储先 flush 再 sync，写失败不能当成功 | strong | S | — | P1-S41, P1-S42 | — |
| 5 | P1-S62 | 截断的工具调用不执行；流解析只收一个候选 | strong | S | — | P1-S24, P1-S26, P1-S27 | — |
| 5 | P1-S65 | SSE 先交完整的帧再报错 | strong | S | — | P1-S20, P1-S25, P1-S27 | — |
| 5 | P1-X32 | 四处小修（edit 大小上限、终端显示、存储用量缓存、只读位还原） | strong | M | — | P1-C03, P1-S42, P1-S45, P1-S49 | — |
| 5 | P1-X36 | 压缩对真模型跑通，工具名清理，重试等久一点 | strong | M | — | P1-S22, P1-S25, P1-S27, P1-S28 | — |
| 5 | P1-X40 | DeepSeek 有一条回答没带思考时，不再把之后的思考全关掉 | strong | S | — | P1-S27, P1-S28 | — |
| 6 | P1-R11 | Emitter、ModelCaller 背后的 LiveEmitLink、LiveModelLink，以及 SystemClock、RandomIds、EnvSecrets | cheap | M | `crates/agent-runtime/src/links.rs` | P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10 | P1-C06, P1-C07, P1-C09, P1-C10, P1-C11, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 6 | P1-R19 | 工具名在装配时查全 | strong | M | — | P1-R03, P1-R08, P1-R09, P1-R10, P1-S14, P1-S15 | — |
| 7 | P1-C10 | 读更新：订阅、查找表、打印、发命令读到停稳、Lagged、停止信号（feed.rs） | strong | L | `crates/agent-cli/src/feed.rs` | P1-C02, P1-C03, P1-C04, P1-C08, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S11, P1-S45 | P1-C06, P1-C07, P1-C11, P1-C15, P1-C16, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 7 | P1-C09 | 读配置、建名字表、开或续会话（open.rs） | cheap | L | `crates/agent-cli/src/open.rs` | P1-C01, P1-C02, P1-C08, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S25, P1-S27, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-C06, P1-C07, P1-R16, P1-S69, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13, P1-X35 |
| 7 | P1-X02 | 崩溃点：在每个落盘点前后注入一次 append 失败，重开之后的状态照 05-runtime-driver.md 的崩溃点表 | strong | L | — | P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11 | P1-X13 |
| 7 | P1-X03 | PRD SAFE-03：钩子 3 在落盘前遮盖，秘密不进日志、不进发给模型的请求 | strong | M | — | P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11 | P1-X13 |
| 8 | P1-C11 | 一次性运行：-p、--continue、--approve、--reject、--end、续预算、退出前的提示（oneshot.rs） | cheap | L | `crates/agent-cli/src/oneshot.rs` | P1-C01, P1-C02, P1-C03, P1-C04, P1-C08, P1-C10, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S11, P1-S45 | P1-C06, P1-C07, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 8 | P1-C16 | openagent 被强杀或终端被关时，工具起的进程不留在后台 | strong | M | — | P1-C04, P1-C10, P1-S46 | — |
| 8 | P1-R16 | 不许在别的项目目录里续跑会话 | strong | M | — | P1-C02, P1-C08, P1-C09, P1-R10 | — |
| 8 | P1-S69 | 不可信项目里 MCP 从全局目录启动，.git 链接到外面不当只读根 | strong | M | — | P1-C05, P1-C09, P1-S12, P1-S14, P1-S44, P1-S46 | — |
| 9 | P1-C06 | 命令行接线：读环境、分派、list、sessions、诊断出口、子进程端到端测试（run.rs） | strong | M | `crates/agent-cli/src/run.rs` | P1-C01, P1-C02, P1-C03, P1-C04, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S25, P1-S27, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-C07, P1-C12, P1-S68, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X13 |
| 10 | P1-C07 | 交互模式：按行读、流式打印、y/n 批准、Ctrl-C（interactive.rs） | cheap | M | `crates/agent-cli/src/interactive.rs` | P1-C01, P1-C02, P1-C03, P1-C04, P1-C06, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S25, P1-S27, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-C15, P1-X13, P1-X35 |
| 10 | P1-X04 | 验收 A1：一次性模式调一次 read、回一句文字，做完停在空闲 | strong | S | — | P1-C01, P1-C02, P1-C03, P1-C04, P1-C05, P1-C06, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S25, P1-S26, P1-S27, P1-S28, P1-S30, P1-S31, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-X13 |
| 10 | P1-X05 | 验收 A2：模型调用进行中立刻停，再 --continue 接着做完（进程内一份，Unix 上真信号一份） | strong | M | — | P1-C01, P1-C02, P1-C03, P1-C04, P1-C05, P1-C06, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S25, P1-S26, P1-S27, P1-S28, P1-S30, P1-S31, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-X13 |
| 10 | P1-X06 | 验收 A3：等批准时进程退出，另起进程用 --approve 批准，执行原批且只跑一次 | strong | M | — | P1-C01, P1-C02, P1-C03, P1-C04, P1-C05, P1-C06, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S25, P1-S26, P1-S27, P1-S28, P1-S30, P1-S31, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-X13 |
| 10 | P1-X07 | 验收 A4：三个 read 同一波并发，两个 write 写同一个文件按调用顺序串行 | strong | M | — | P1-C01, P1-C02, P1-C03, P1-C04, P1-C05, P1-C06, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S25, P1-S26, P1-S27, P1-S28, P1-S30, P1-S31, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-X13 |
| 10 | P1-X08 | 验收 A5：工具开始后进程被杀，--continue 之后这个调用记结果不明，不重跑 | strong | M | — | P1-C01, P1-C02, P1-C03, P1-C04, P1-C05, P1-C06, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S25, P1-S26, P1-S27, P1-S28, P1-S30, P1-S31, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-X13 |
| 10 | P1-X09 | 验收 A6：本地 MCP 服务直接当工具用；Rust 写的测试扩展能拦 write、能注入、重开后从自己的 Custom 恢复状态 | strong | L | — | P1-C01, P1-C02, P1-C03, P1-C04, P1-C05, P1-C06, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S25, P1-S26, P1-S27, P1-S28, P1-S30, P1-S31, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-X13 |
| 10 | P1-X10 | 验收 A7：同一个会话中途用 --model 换到另一种协议的模型，接着做完 | strong | M | — | P1-C01, P1-C02, P1-C03, P1-C04, P1-C05, P1-C06, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S25, P1-S26, P1-S27, P1-S28, P1-S30, P1-S31, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50 | P1-X13 |
| 10 | P1-C12 | 给人看的输出转义控制字符 | strong | S | — | P1-C01, P1-C03, P1-C06 | — |
| 10 | P1-S68 | CLI 正常退出时等 MCP 服务收尾，回服务的请求不再堆任务 | strong | M | — | P1-C06, P1-S13, P1-S14 | — |
| 11 | P1-C15 | CLI 的 5 个问题（Lagged 后重订阅、交互时 Ctrl-C、stdin 读错误、doctor 关 MCP、增量丢了正文不全） | strong | L | — | P1-C03, P1-C05, P1-C07, P1-C10, P1-S14 | — |
| 11 | P1-X13 | 门槛 G1 收口：去掉骨架期的 lint 例外，过一遍 G1 清单，看对 pi 的成绩表，发 v0.1.0 | strong | S | — | P1-C01, P1-C02, P1-C03, P1-C04, P1-C05, P1-C06, P1-C07, P1-C08, P1-C09, P1-C10, P1-C11, P1-K01, P1-K02, P1-K03, P1-K04, P1-K05, P1-K06, P1-K07, P1-K08, P1-K09, P1-K10, P1-K11, P1-K12, P1-K13, P1-K14, P1-R01, P1-R03, P1-R04, P1-R05, P1-R06, P1-R07, P1-R08, P1-R09, P1-R10, P1-R11, P1-S01, P1-S02, P1-S03, P1-S04, P1-S05, P1-S06, P1-S07, P1-S08, P1-S09, P1-S11, P1-S12, P1-S13, P1-S14, P1-S15, P1-S20, P1-S21, P1-S22, P1-S23, P1-S24, P1-S25, P1-S26, P1-S27, P1-S28, P1-S29, P1-S30, P1-S31, P1-S40, P1-S41, P1-S42, P1-S43, P1-S44, P1-S45, P1-S46, P1-S47, P1-S48, P1-S49, P1-S50, P1-X01, P1-X02, P1-X03, P1-X04, P1-X05, P1-X06, P1-X07, P1-X08, P1-X09, P1-X10, P1-X11, P1-X12 | — |
| 11 | P1-X35 | 五处加固和两个模型协议的 bug | strong | M | — | P1-C07, P1-C09, P1-S23, P1-S25, P1-S26, P1-S44, P1-S46 | — |
<!-- generated:end phase1 -->

- 第 1 波是宽的：28 张同时能开工（以上面的表为准），内核主干（`P1-K01`）、视图和截断（`P1-K11`、`P1-K12`）、闸门（`P1-R05`）和默认实现的叶子（模型接入、存储的行格式、本地 Env、四个工具、各扩展的纯函数部分）、命令行的纯函数（`P1-C01`、`P1-C02`、`P1-C04`）都在里面。
- 关键路径（按工作量算，以第 4.5 节为准）是 `P1-K12` → `P1-R06` → `P1-R07` → `P1-R09` → `P1-R10` → `P1-R11` → `P1-C10` → `P1-C11` → `P1-C06` → `P1-X09` → `P1-X13`（11 张，工作量 27），就是“内核 → 运行时 → 命令行 → 端到端 → 门 G1”。驱动前面有两条链（第 3 节第 4 条），按工作量算更重的是“截断 → Exec 执行器 → Prepare 执行器”（`P1-R06` 是 L；`P1-R07` 的 `needs_real` 写了 `crates/agent-runtime/src/ingest.rs`，测试确实要走内容入口，没有改），不是“内核主干 → 规则”（`P1-K01` → `P1-K02` → 规则卡，也在第 3 波结束，工作量少一点）。两条链都在第 4 波的 `P1-R09` 汇合，所以实际的开工顺序不受影响。

### 4.3 Phase 2 {#phase2}

<!-- generated:begin phase2 -->
| 波次 | id | 标题 | tier | size | 只改哪些文件 | 依赖（同 phase） | 合并后放开（同 phase） |
|---|---|---|---|---|---|---|---|
| 1 | P2-G01 | Phase 2 骨架：钉依赖、建桩和资产、加 parent 字段和 golden、改冻结的入口文件 | strong | L | `crates/agent-std/prompts/coding.md`、`crates/agent-std/prompts/tools/grep.md`、`crates/agent-std/prompts/tools/find.md` 等 16 个 | — | P2-C01, P2-C02, P2-C03, P2-R01, P2-S01, P2-S02, P2-S03, P2-S04, P2-S05, P2-S06, P2-S07, P2-S08, P2-S09, P2-X01, P2-X02, P2-X04 |
| 2 | P2-S04 | 角色文件：解析 agents/<名字>.md 的开头和正文，扫目录；角色给会话的第一段话 intro | cheap | M | `crates/agent-std/src/config/roles.rs` | P2-G01 | P2-C03, P2-S07, P2-S08, P2-X04 |
| 2 | P2-R01 | 运行时：parent 写进第一条事件、重开后带进 HookCtx；工具 emit 的 owner 按来源填；close | strong | M | — | P2-G01 | P2-S09, P2-X02, P2-X04 |
| 2 | P2-S01 | find、ls 两个工具和共用的目录遍历（认 .gitignore、跳过隐藏项） | cheap | M | `crates/agent-std/src/tools/find.rs`、`crates/agent-std/src/tools/ls.rs` | P2-G01 | P2-C01, P2-S02, P2-X04 |
| 2 | P2-S05 | 命令：解析 commands/<名字>.md，/名字 参数 的展开纯函数 | cheap | M | `crates/agent-std/src/config/commands.rs` | P2-G01 | P2-C01, P2-C03, P2-S07, P2-X04 |
| 2 | P2-S06 | 包：解析 pack.toml，按 config.toml 的 packs 和 --pack 算出包的层 | cheap | M | `crates/agent-std/src/config/packs.rs` | P2-G01 | P2-S07, P2-X04 |
| 2 | P2-S03 | write、edit 的 inspect 改报 Keyed{key = 参数里的 path 原样} | strong | S | — | P2-G01 | P2-X04 |
| 2 | P2-X01 | golden：带 parent 的子会话日志能读能写、老日志不受影响 | cheap | S | — | P2-G01 | P2-X04 |
| 3 | P2-S08 | agents 扩展：交出 agent 工具和角色清单；钩子 2 管深度、并发、角色链；钩子 1 续跑提示 | cheap | L | `crates/agent-std/src/ext/agents.rs` | P2-G01, P2-S04 | P2-S09, P2-X04 |
| 3 | P2-S02 | grep 工具：正则搜内容，带上下文、条数上限，跳过二进制和过大的文件 | cheap | M | `crates/agent-std/src/tools/grep.rs` | P2-G01, P2-S01 | P2-C01, P2-X04 |
| 3 | P2-S07 | loader 接上角色、命令、包层；ConfigFile 的 packs；可信规矩 | strong | M | — | P2-G01, P2-S04, P2-S05, P2-S06 | P2-C01, P2-X02, P2-X04 |
| 4 | P2-S09 | agent 工具：开子会话、等它停稳、交回答和用量；取消、续跑 | strong | L | `crates/agent-std/src/tools/agent.rs` | P2-G01, P2-R01, P2-S08 | P2-C01, P2-X02, P2-X04 |
| 5 | P2-C01 | 命令行（上）：--agent、--request-id、--pack 的解析；新会话的默认清单和角色；system 接 coding；list roles、list commands | strong | L | — | P2-G01, P2-S01, P2-S02, P2-S05, P2-S07, P2-S09 | P2-C03, P2-X02, P2-X04 |
| 6 | P2-C03 | 命令行（下）：Feed 发草稿（命令展开、--request-id、--agent 的角色块）、接线、已有会话的角色核对 | strong | M | — | P2-C01, P2-G01, P2-S04, P2-S05 | P2-X04 |
| 6 | P2-X02 | 验收 A8：父会话带着两个子会话被杀，--resume --continue 之后接着做完 | strong | M | — | P2-C01, P2-G01, P2-R01, P2-S07, P2-S09 | P2-X04 |
| 7 | P2-X04 | 门 G2 收口：去掉骨架期的 lint 例外，过一遍 G2 清单，出 evals/coding 成绩表 | strong | S | — | P2-C01, P2-C03, P2-G01, P2-R01, P2-S01, P2-S02, P2-S03, P2-S04, P2-S05, P2-S06, P2-S07, P2-S08, P2-S09, P2-X01, P2-X02 | P2-C02 |
| 8 | P2-C02 | Phase 2 的发布：过门 G2 的 PR 把版本改成 0.2.0，合并后打 v0.2.0，经 Phase 0 的发布路径发出去 | strong | S | — | P2-G01, P2-X04 | — |
<!-- generated:end phase2 -->

- Phase 2 的卡都标“暂定”：`P2-G01` 建好文件之后按真实签名复核。
- 生成的表里能看到 `P2-C01` → `P2-C03` → `P2-X04` 这条先后（`P2-C03` 在第 6 波、依赖 `P2-C01`；`P2-X04` 在第 7 波、依赖 `P2-C03`）。

### 4.4 Phase 3 {#phase3}

<!-- generated:begin phase3 -->
（本 phase 没有卡）
<!-- generated:end phase3 -->

Phase 3 不出任务卡（到 `P3-G01` 时再出）。下面是 `docs/tasks/phase3-steps.md` 的步骤表原文：

| 步 | 做什么 | 建哪些包或模块 | 依赖 | 能和谁并行 | 要 owner 先批钱或先定事 | 这一步查什么 |
|---|---|---|---|---|---|---|
| P3-0 | 骨架 PR（`P3-G01`，强模型）：加并钉死 Phase 3 的依赖（SQLite 的绑定、ed25519、zeroize、rmcp，版本这时定；第 22b、22c 步要的依赖不加）；4 个新包的 `Cargo.toml` 和根 `Cargo.toml` 的工作区成员；桩文件、模块声明、`register()` 条目，第 22b、22c 步的文件除外（`agent-control` 的 `accounts.rs`、`vms.rs`、`wake.rs`，`agent-host` 的 `keys_attested.rs`（`AttestedKeys`），`agent-personal` 的 `provider/attested.rs`：P3-0 不建它们的桩，不写它们的模块声明、`register()` 条目和依赖）；改 Phase 1、2 的文件（`docs/04-spec/15-phase3.md#p3-overview` 里骨架 PR 那五条）：`Store::erase` 的默认实现连同 `EraseRequest`、`EraseReport`、`StoreError::Unsupported`，`KeyRef` 加 `Vault(String)`（`EnvSecrets::get` 遇到它回 `vault keys are only available in agentd`），`CompactCtx` 加 `labels`，命令行里“默认的工具清单、默认的扩展清单、角色换成名字”三样从 `open.rs` 挪进 `crates/agent-std/src/config/defaults.rs`（标 `[P3-0]`：真实现，冻结）；Phase 3 的测试资产；给 `ci.yml` 的 Windows 任务加 `--exclude`，跳过四个新包（四个新包只承诺 Linux，macOS 上能编、能跑测试，Windows 上不编） | `agent-host`（`lib.rs`、`main.rs`、`triggers/mod.rs`）、`agent-vault`（`lib.rs`）、`agent-personal`（`lib.rs`）、`agent-control`（`main.rs`）和标 `[P3-0→k]` 的桩（含 `agent-host` 的 `keys.rs` `[P3-0→16]`、`secrets.rs`（`VaultSecrets`）`[P3-0→20]`）；`agent-runtime`：`traits.rs`（`erase`、`KeyRef::Vault`、`CompactCtx.labels`）、`links.rs`（`EnvSecrets::get` 的新分支）；`agent-std`：`config/defaults.rs`（接收挪来的三样）；`agent-cli`：`open.rs` 改成调用 | 门 G2 | 无（它之后才并行） | 否 | 第 17 节里标 `[P3-0]`、`[P3-0→k]` 的文件都存在，`plan.py check` 通过（每个文件有且只有一张卡管）；标 `[22b]`、`[22c]` 的文件还不存在；Linux、macOS 上全工作区编过，Windows 上排除四个新包后编过；`cargo tree` 核对过 `agent-cli` 不依赖四个新包里的任何一个，最终的排除清单这时定；命令行的快照测试照样通过（三样挪进 agent-std 后行为不变）；主干上没有红的测试 |
| 16 | 宿主骨架、数据库存储、运行日志（只在本机、只记结构）、`docs/host.md`（含用 `socat` 之类直接连本机 socket 的例子）；钥匙先读本地文件；宿主的平台代码（socket 的权限和对端 uid、`RLIMIT_CORE`、`PR_SET_DUMPABLE`、钥匙文件的权限）；宿主命令 `Deliver`。远程命令行不在这一步（第 22a 步） | `agent-host`：`api.rs`、`sessions.rs`、`route.rs`、`keys.rs`（`KeyProvider` 和读本地文件的 `DevKeys`）、`log.rs`、`os.rs`、`tests/os_host.rs`；`agent-personal`：`store/db.rs`；`docs/host.md`。宿主建运行时先用 `EnvSecrets`，第 20 步换成 `VaultSecrets` | P3-0 | 无（它是第一步；P3-17 探路除外） | 否 | Phase 1 的 7 条验收经本机 socket 再过一遍（`acceptance_via_host.rs`、`api_e2e.rs`）；Store 套件对 db 跑过；`os_host.rs` 通过 |
| 17 | 定时（含 `schedule` 工具）、后台子会话（`agent` 工具的 `background` 参数；没配 `[ext.limits] daily_cost_micros` 不开；只许顶层会话开，子会话里带 `background = true` 的调用被拒；一个父会话没停稳的后台子会话最多 `max_concurrency` 个，花费另有一份和父会话一样大的上限，`docs/04-spec/15-phase3.md#background` 第 5 条）、每日上限（扩展 `limits`，`[ext.limits] daily_cost_micros`；和后台子会话放在同一步：开了后台子会话就有每日上限管）、长会话（驱动只在内存里留最后一次压缩边界之后的事件）、并发槽、看门、全部停下（标记在时 `agent` 调用也被拒）、开机恢复、`agentd` 的系统服务单元 | `agent-host`：`slots.rs`、`watchdog.rs`、`recover.rs`、`stop.rs`、`triggers/timer.rs`、`triggers/inbound.rs`；`agent-personal`：`tools/schedule.rs`、`ext/limits.rs`；`agent-std`：`tools/agent.rs`、`ext/agents.rs`（`background`，连同后台子会话的个数和花费，接口不变）；`agent-runtime`：`driver.rs`（内部改动，接口不变）；`agent-cli`：`open.rs`（建运行时时把 `background` 从 `RuntimeOptions.ext` 的 `agents` 表里去掉）；`agent-host` 建运行时的那一处把它设好（配了 `[ext.limits] daily_cost_micros` 是 `true`，没配是 `false`）；`infra/systemd/agentd.service` | 16 | 18、20、22a、22b | 否 | 没人连接时定时任务照常跑完（`always_on.rs`）；连着压缩三次之后，驱动内存里最早的一条事件的 seq 等于最后一次 `Compacted.upto + 1`，从 seq 1 订阅仍然补得出全部事件（`always_on.rs`）；全部停下后重启，没有东西自己跑起来（`stop_all.rs`）；标记设上时正在执行的调用跑完，对那个会话发 `Cancel{Now}` 立刻停（`stop_all.rs`）；标记在时 `agent` 调用被拒（`stop_all.rs`）；有结果不明的不自动续（`recover.rs`）；后台子会话（`always_on.rs`）：没配每日上限时带 `background = true` 的调用被拒，子会话里带 `background = true` 的调用被拒，没停稳的到了 `max_concurrency` 个再开被拒，停稳的实际花费挪进总数、新子会话的上限照公式算；三个会话同时花钱，合计不超上限（`[ext.limits] daily_cost_micros`） |
| 18 | 脱敏、记忆、个人版压缩、助手自己写 skill；存储加擦除和收回（连同调用留在 `Suspended{Approval}`、`Resumed` 里的拷贝：摘要换成占位话、去掉 `edited_args`）；运行时填来源标签（`ModelDone`、`Compaction`、`ToolResult` 的 `labels`）；`agent` 工具让标签跟着内容进出子会话；宿主命令 `Erase`（擦除前关会话，擦完再开）。做完能在自己机器上当常驻助手用 | `agent-personal`：`ext/memory.rs`、`ext/redact.rs`、`compact/personal.rs`、`agents/memory-keeper.md`、`prompts/personal.md`、`prompts/compact-personal.md`；`store/db.rs` 加擦除；`agent-runtime`：`effects/model.rs`、`effects/prepare.rs`、`effects/exec.rs`（填标签，连同它们的测试）；`agent-std`：`tools/agent.rs`（标签进出子会话，接口不变）；`agent-host`：`Erase` 命令 | 16、11（Phase 2 的子 agent 和角色） | 17、20、22a、22b | 记忆的相关度算法：开工前 owner 按 Anchor PRD 的记忆一节定 | 压缩后必须保留的项都在；删掉一个来源后，它的内容和转述都不再出现在请求里；擦除之后重新打开的会话，订阅从 seq 1 补发的内容里没有被擦的原文；擦除前后状态相同、视图里出现占位话、派生内容失效；擦掉一条带调用的助手消息后，对应的 `Suspended{Approval}` 摘要是占位话、`Resumed` 里没有那几个调用的 `edited_args`，状态和 `decide` 不变；子会话收到过某个来源的内容，按这个标签擦时，子会话里的原文和父会话里交回来的结果一起被擦（前台一例；后台一例，要第 17 步已经合进来） |
| 19 | 主助手、检查助手、`personal` 权限档。检查助手是一个角色（只读），主助手用 `agent` 工具叫它复核，它只给意见，不替人批准；没有检查助手的扩展 | `agent-personal`：`agents/lead.md`、`agents/checker.md`、`profiles/personal.toml` | 17、11 | 18、20、21、22a、22b | 否 | 危险命令被权限档拦下（`default = "ask"`，只放行只读的工具）；写进项目层 `agents/` 的角色文件不会被加载 |
| 20 | 保险箱、远程 MCP（扩展 `remote_mcp`）、录密钥的宿主命令（`SecretPut`、`SecretRemove`、`SecretList`）、保险箱的平台代码（`mlock`） | `agent-vault`：`store.rs`、`apply.rs`、`intake.rs`、`audit.rs`、`os.rs`、`tests/os_vault.rs`；`agent-personal`：`mcp/remote.rs`；`agent-host`：`secrets.rs`（`VaultSecrets`；这一步的主干卡把宿主建运行时用的 `EnvSecrets` 换成它） | 16 | 17、18、19、22a、22b | 否 | 埋一个假秘密，日志、请求、通知、`Progress`、崩溃转储里都搜不到；秘密填不进计划外的网站；`os_vault.rs` 通过 |
| 21 | 沙箱和浏览器；帮手进程 `agent-helper`（一个程序，系统服务以沙箱用户、浏览器用户各起一个实例：沙箱的那个包一个 `LocalEnv` 做文件和进程的事，浏览器的那个只起浏览器、把管道交给宿主） | `agent-personal`：`env/vm.rs`、`tools/browser.rs`、`os.rs`（帮手进程的 socket、传文件描述符）、`bin/agent-helper.rs`、`tests/os_sandbox.rs`；`infra/systemd/agent-helper@.service` | 20 | 18、19、22a、22b | 否 | 沙箱里读不到保险箱和数据库（`os_sandbox.rs`） |
| 22a | 设备密钥、带签名的批准、通道、通知；配对和设备的宿主命令（`Pair`、`AddDevice`、`RemoveDevice`、`DeviceList`；`Pair` 带开机码算的 HMAC 证明，开机码不上网，宿主核对设备看到的宿主证书摘要，回答丢了 15 分钟内可以重发同一个 `Pair`；`AddDevice` 签名盖住名字和证书摘要，5 分钟内同一段 `payload` 拒收，加进来的新设备核对介绍它的设备交来的 `host_pin`，`docs/04-spec/15-phase3.md#devices` 9.1 第 3、4、5 条）；远程命令行（它是一台设备，走设备通道；自己拼信封，`Command`、`Update` 用内核的收发类型） | `agent-host`：`channel.rs`、`notify.rs`、`tests/remote_cli.rs`；`agent-control`：`push.rs`；`agent-cli`：`remote.rs` | 16 | 17、18、19、20、21、22b | 否 | 另一台设备批准能用；没签名或旧版本的批准被拒；配对时中间换了宿主的证书，配对失败；配对的回答丢了，重发同一个 `Pair` 拿得到 `host_proof`；开机码错满 5 次作废；同一段 `AddDevice` 的 `payload` 5 分钟内再发一次被拒；`AddDevice` 加进来的新设备拿错的 `host_pin`，连不上；远程命令行用 `agent_cli` 的库函数连一个真的 `agentd` 走得通（`remote_cli.rs`；agent-host 对 agent-cli 是开发依赖，反过来不许） |
| 22b | 以一张主干卡开头：建 `accounts.rs`、`vms.rs`、`wake.rs` 的桩和 `keys_attested.rs`（`AttestedKeys`），连同模块声明、`register()` 条目、依赖，并接线（P3-0 不建它们）。之后：虚拟机镜像、验明环境后拿钥匙、控制面 | `infra/vm-image/`、`deploy/`；`agent-control`：`accounts.rs`、`vms.rs`、`wake.rs`；`agent-host`：`keys_attested.rs`（`AttestedKeys`，验明环境后领取） | 16（发布包 Phase 0 起就有） | 17、18、19、20、21、22a | 要：owner 先批云上的钱（O3） | 关机再开机接着跑；控制面日志里搜不到明文 |
| 22c | 以一张主干卡开头：建 `provider/attested.rs` 的桩，连同模块声明、`register()` 条目、依赖，并接线（P3-0 不建它）。之后：加密环境里的模型（`attested` 这一步做了才有） | `agent-personal`：`provider/attested.rs` | 22b | 17–21、22a 里还没做完的 | 要：加密环境里的模型来源先定（第 20 节 O4） | 验不过就不发 |
| 23 | 连跑 7 天、红队、升级演练，冻结 v1.0：版本改成 `1.0.0`、打 `v1.0.0` | `agent-host`：`tests/upgrade.rs` | 17、18、19、20、21、22a；22b、22c 做了就一起验，没做不挡 | 无（最后一步） | 否 | 旧日志在新版本照常打开；过了才冻结 v1.0 |
| P3-17 | 探路：只用 Phase 1 的命令行程序，在一台加密虚拟机里回答四件事（拿钥匙、关机再开机、开机到能用的秒数、每个账户每月的钱） | 不建包；结果写进 `docs/00-assumptions.md` | 门 G1 | Phase 2 和 Phase 3 的全部步骤 | 要：owner 先批钱（O3） | 四个问题都有数字或结论；第 22b 步按它选镜像和厂商 |

### 4.5 关键路径 {#critical}

<!-- generated:begin critical -->
- Phase 0：P0-G01 → P0-G02 → P0-G03 → P0-G04 → P0-G05 → P0-G06（6 张，工作量 18）
- Phase 1：P1-K12 → P1-R06 → P1-R07 → P1-R09 → P1-R10 → P1-R11 → P1-C10 → P1-C11 → P1-C06 → P1-C07 → P1-C15（11 张，工作量 28）
- Phase 2：P2-G01 → P2-S04 → P2-S08 → P2-S09 → P2-C01 → P2-C03 → P2-X04 → P2-C02（8 张，工作量 18）
- Phase 3：（没有卡）
<!-- generated:end critical -->

### 4.6 冲突检查 {#conflicts}

<!-- generated:begin conflicts -->
- 同波次文件冲突：0 处
<!-- generated:end conflicts -->

文件归属的统计（共几个文件、冻结几个、归卡几个、没人管几个）不在生成块里，只在 `python3 -I tools/plan.py check` 的输出里：它随工作树里有哪些文件变，任务 PR 加一个测试文件、Phase 0 中间的骨架 PR 少一批文件，数就不一样，放进生成块会让 `plan.py write --check` 在这些 PR 上变红。生成块只由任务卡和冻结清单算出来。

### 4.7 可以同时开 worktree 的卡 {#parallel}

- 同一波里的卡互不碰同一个文件：`plan.py check` 报“同波次文件冲突：0 处”（每个文件只在一张卡的 `owns` 里，`tests` 按完整路径全仓库唯一）。所以同一波的卡可以同时各开一个 worktree（`<跑道目录>/<id>`，分支 `task/<id>`）。
- 最多 8 条跑道（`docs/05-runbook.md` 第 6 节）；一波超过 8 张时，按 `plan.py next` 给的“压着的工作量”从大到小先取。
- 骨架卡（`P0-G0*`、`P2-G01`）和主干卡由强模型做，不走 `lane.sh`，但和同一波的别的卡一样不碰同一个文件。
- 每一波是哪几张卡：看第 4.1–4.3 节生成的表（“波次”一列），或者跑 `python3 -I tools/plan.py waves`。

## 5 一张卡从开工到合并 {#flow}

由跑道上的 `tools/lane.sh <id>` 一条命令跑完（内部分十步，见 `docs/05-runbook.md` 3.1）。成败只看命令的退出码和 `git diff --name-only`，不看模型自己怎么说。下表把十步归成七步，命令照 `tools/lane.sh` 和 `docs/05-runbook.md` 的原文。

| 步 | 做什么 | 谁做 | 命令 | 过不了怎么办 |
|---|---|---|---|---|
| 1 | 写测试（先红） | `lane.sh` 第 1 到 4 步：脚本建工作树、出卡；pi 会话 `<id>-red` 只写 `tests` 里的文件；脚本查、提交 | `git -C <基准检出> fetch -q --prune origin`；`git -C <基准检出> worktree add -q -b task/<id> <工作树> origin/main`；`CARGO_NET_OFFLINE=false cargo fetch --locked`；`python3 -I tools/plan.py card <id> > <会话目录>/card.md`；pi 退出后 `cargo test --no-run` 和 `<red_cmd>`；`git commit -q -m "[<id>] test: <卡的 title>"` | 判据：改动只在 `tests`，`cargo test --no-run` 退出码 0，`<red_cmd>` 失败且不是超时（集成卡反过来要 `<green_cmd>` 通过）。不对就把检查日志喂回同一个会话，共 3 次还不对标 `blocked`。出卡有 `!! 缺` 马上标 `blocked`；分支已存在退出码 2，跑道取别的卡；骨架卡、主干卡、没设 `LANE_STRONG_MODEL` 的 strong 卡第 2 步拒做，撤掉工作树和分支，退出码 2（完整的失败规矩见 `docs/05-runbook.md` 3.1） |
| 2 | 写代码（变绿） | `lane.sh` 第 5 步：另开 pi 会话 `<id>-green`，只改 `owns` 里的文件（集成卡没有这一步） | pi 退出后脚本撤销 `owns` 以外的改动，再跑第 3 步的检查；过了 `git commit -q -m "[<id>] impl: <title>"` | 检查日志喂回同一个会话，首次加 3 轮还不过标 `blocked`，交强模型（`docs/05-runbook.md` 第 7 节） |
| 3 | 跑测试 | `lane.sh` 第 5 步的检查和第 6 步开头的两个脚本 | `<green_cmd>`；`cargo fmt --all -- --check`；`cargo clippy --workspace --all-targets --locked -- -D warnings`；`sh tools/check_rails.sh`；`git diff --numstat HEAD -- <owns>` 数新增行（不超过 `max_lines`，没写按 S 200、M 400、L 600）；`python3 -I tools/check_paths.py --task <id> --base origin/main`；`python3 -I tools/check_tdd.py --task <id> --base origin/main` | 前五条不过算第 2 步的一轮，喂回去；两个检查脚本不过标 `blocked`（脚本或卡有问题） |
| 4 | 开 PR | `lane.sh` 第 6 步 | `git push -q -u origin task/<id>`（远端已有时先 `git fetch -q origin` 再 `git push -q --force-with-lease=task/<id>:<远端 task/<id> 的 sha> -u origin task/<id>`）；`gh pr create --base main --head task/<id> --title "[<id>] <title>" --body-file <会话目录>/pr-body.md`（已有 PR 就 `gh pr edit <PR 号> --body-file <会话目录>/pr-body.md`） | 推送或建 PR 出错：标 `blocked` |
| 5 | 看 CI 和 Cubic 的评论 | `lane.sh` 第 7、8 步；修的时候新开 pi 会话 `<id>-ci-<轮>`、`<id>-cubic-<轮>`，只改 `owns` | 每 30 秒 `gh pr checks <PR 号> --required --json name,bucket`，每项 `bucket` 是 `pass` 或 `skipping` 才算过；Cubic 对这一版的行内评论按 `docs/05-runbook.md` 第 4 节的命令取；修好后提交 `[<id>] fix: ci 第 <轮> 轮` 或 `[<id>] fix: cubic 第 <轮> 轮` 并推送 | CI 3 轮还红、一轮里修两次本地检查都不过、90 分钟跑不完，或 Cubic 3 轮还有评论、30 分钟等不到它看完：标 `blocked`（完整的失败规矩见 `docs/05-runbook.md` 3.1） |
| 6 | 合并 | `lane.sh` 第 9 步，乐观合并（为什么、代价见 `docs/05-runbook.md` 第 5 节） | main 的 CI 红着先等它变绿；PR 的必过检查全绿就 `gh pr merge <PR 号> --squash --match-head-commit <HEAD 的 sha>`，等到 `MERGED`；合并之后主干上的 CI 兜底（每一步见 `docs/05-runbook.md` 3.1 第 9 步、第 5 节）。合并后 `git log origin/main --format=%s` 里要有以 `[<id>]` 开头的标题 | 和主干有冲突：撤掉工作树和本地分支，从第 1 步重做（基于新的 main），重做 2 次还合不进标 `blocked`。`gh pr merge` 失败、没冲突就隔 30 秒再试，最多 `LANE_MERGE_TRIES` 次（默认 5），用完标 `blocked`。main 红了 90 分钟还没修好，标 `blocked`。合并了但标题不对，退出码 5，人去查仓库的 squash 标题设置 |
| 7 | 清理 worktree 并开下一张卡 | `lane.sh` 第 10 步；跑道循环接着取卡（`docs/05-runbook.md` 第 6 节） | `git worktree remove --force <工作树>`；`git branch -D task/<id>`；`git fetch -q --prune origin`；`python3 -I tools/plan.py next --from-git --lanes 8` | 退出码 1，工作树和本地分支留给人清理（`docs/05-runbook.md` 第 9 节故障表第 1 行）；卡已经合并，不再开 PR |

- 红和绿是两个不同的 pi 会话，互相看不到对方的对话。模型不碰 git，提交、推送、开 PR 都由 `lane.sh` 做。
- 每一步外面包超时（`LANE_STEP_TIMEOUTS`，见 `docs/05-runbook.md` 3.1）。每张卡每次运行一个会话目录 `$SESSION_ROOT/<id>/<年月日-时分秒>/`，留作证据。

## 6 没验证的东西 {#unverified}

| 项 | 现状 | 怎么核 |
|---|---|---|
| 本机做过的编译和测试 | 以 `docs/02-architecture.md` 第 15 节为准（第 1.1 节原样引了那一句），这里不另转述 | Phase 0 的 CI |
| Linux 和 Windows 上的编译、`cargo deny` | 本机没做；依赖图里的 Windows 专有依赖本机没编过 | Phase 0 的 CI（三个系统的 `test` 作业、`deny` 作业） |
| Phase 0 前三个 PR 合并后主干能不能编 | `tools/plan.py slice` 给清单里声明了、文件还没到的测试写占位（`docs/05-runbook.md` 8.1）之后，本机编中间树 `T1`、`T2`、`T3`（2026-12-13，只编译）都是 0 个错误、0 条警告，16 秒、25 秒、45 秒（第 4.1 节）；Linux、Windows 上没编过，中间树上没运行过测试 | Phase 0 前三个 PR 的 CI |
| `T6`（完整仓库）的编译 | 这一轮没有编；完整仓库的结论只看第 1.1 节那一句 | 架构师在本机编 |
| `kernel-deps`、`preserve-order` 两条栏杆在中间树上 | 要 `cargo tree`，本机切片时没跑 | Phase 0 各 PR 的 CI `rails` 作业 |
| `needs_real` 写得对不对 | 只是声明（第 1.3 节）；对过引用图，没跑过测试 | 跑卡时红必须红、绿必须绿 |
| 引用图 | 启发式扫描（第 1.2 节），Phase 1 起不再更新 | 不用核；以编译器为准 |
| pi 的开关 | 按两个版本核过：本机 0.85.1（`pi --version`、`pi --help`、安装包里的文档和源码）和上游 1.9.0（tag `v1.9.0` 的文档）；执行机钉 1.9.0；没有真跑过一次 pi 会话 | `docs/05-runbook.md` 第 10 节：执行机装好后用一张内核卡试跑 |
| `tools/lane.sh` 本身 | 没在真仓库上跑过；做过 `bash -n` 和 shellcheck；第 1、3、5、7、8、9 步的主要分支（乐观合并、main 红时停下等、旧的 Cubic 结果和重跑后的新一次尝试、必过检查缺一项、认别的卡和自己留的 `todo!()`；第 8 步只有无行内评论、重跑后等新一次尝试这一路）由 CI 的 `plan` 作业跑 `bash tools/lane_sim/run.sh` 覆盖（`tools/selftest.sh` 调它；`docs/00-assumptions.md` 6.22、6.28） | 执行机装好后先用一张 S 号的 cheap 卡试跑 |
| strong 卡的占比 | 41.7%（第 4.0 节）；`docs/02-architecture.md` 第 16 节不另定比例，以第 4.0 节的表为准（Phase 1 是 29/85，Phase 2 是 10/17） | 不用核；哪几类卡是 `strong` 照第 16 节的规矩 |
