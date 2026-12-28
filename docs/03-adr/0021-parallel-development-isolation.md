# ADR-0021 并行开发：冻结入口文件、文件归属、两次提交、乐观合并、Phase 0 六个 PR

## 1 状态

- 已定，2026-12-10。
- 生效：Phase 0 起，管到 Phase 3。Phase 0 的六个 PR 就是 Phase 1 的骨架（P0-6 是发布和安装）；Phase 2、3 各有一个骨架 PR（X21）。
- 依据：`docs/02-architecture.md`（下称基线）R0-3、R0-5、第 16 节 P0 表和表下的切法原则、M9、M10、X1、X2、X4–X8、X13、X15、X21、X25、X26、SP3–SP6；N55、N68、N115、N116、N119、N121、N122。

## 2 背景

- 执行者是 pi 加便宜模型，一张卡一个 worktree，没人审代码（executor.md 开头）。
- 多个 worktree 同时改 `Cargo.toml`、`Cargo.lock`、`lib.rs`、`decide/mod.rs`、`args.rs` 这类热点文件就会撞车（EX F6）。
- pi 挡不住 bash 改文件，没法靠模型自觉只改测试或只改实现（EX F7）。
- 用户自己的要求：PR 要小、按依赖叠起来（X1 的理由）。一个 Phase 0 PR 会有几千行（EX F5）。
- 仓库和执行机放哪要 owner 定（文末问题 1、O1、X8）。
- owner 要求 Phase 0 写完就能在三个系统上用一条命令装上（R0-5；仓库公开时是一条，私有时是两条：先 `gh release download`，再 `install.sh --from <目录>`）：Phase 0 要多出发布和安装这一步，三个系统的平台代码要有一条栏杆管住。

## 3 决定

1. Phase 0 = 6 个串行的小 PR，不含业务逻辑，由强模型做（X1、N55、R0-5）。P0-1 到 P0-6 就是任务卡 `P0-G01` 到 `P0-G06`（第 16 节的名字对照）：

| PR | 内容 |
|---|---|
| P0-1 | 工作区、Phase 0–1 的依赖钉死版本、工具链文件、CI（`ci.yml`，从这个 PR 起就是三个系统，M10）、`.gitattributes`（`* text=auto eol=lf`；测试数据目录不转行尾，`.bat`、`.cmd` 用 CRLF）、`.gitignore`（编译目录、Python 字节码缓存、`.DS_Store`；`tools/lane.sh` 把没被忽略的新文件都算成这张卡的改动，清单以外的会被撤销并记一次失败）、`.cargo/config.toml`（给 `x86_64-pc-windows-msvc` 加 `+crt-static`）、lint 栏杆、`deps.allow`、不等任务卡也能跑的检查脚本（`check_rails.sh`、`spec_include.py`、`check_elision.py`、`usegraph.py`）、文档。四个包先各放一个占位（`Cargo.toml` 写全依赖 + 空的 `lib.rs` 或只有 `fn main() {}` 的 `main.rs`），清单里声明了 `[[test]]` 的两个自测文件也各放一个占位（第 16 节 P0-1、O11） |
| P0-2 | 内核的全部类型和函数签名（桩返回占位值，不 panic）、手写的序列化、prelude、`wire.rs` |
| P0-3 | 运行时的六个接口、上下文类型、`Send + 'static` 断言；交付时就是真实现的 `handles.rs`、`guard.rs`、`os.rs`、执行器的上下文 `effect_ctx.rs`（只有类型）和 `testkit/` 全部（含 `ctx.rs`、`store_suite.rs`、`fake_tool.rs`）、自测 `testkit_selfcheck.rs` 和 `os_selfcheck.rs`（三个系统上都绿） |
| P0-4 | agent-std 和 agent-cli 的全部模块文件（桩用 `todo!()`，冻结的文件除外，见第 3 条）、`register()`、交付时就是真实现的 `fake_server.rs` 和自测 `fake_server_selfcheck.rs`；命令行里交付时就是真的那几样（`main.rs` 的分派、`args::parse`、`Exit::code`、`doctor.rs`），`run::main` 是 Phase 0 那句固定提示；`agent-cli/src/lib.rs`（模块声明和控制字符转义的 `one_line`）、存储的入口 `agent-std/src/store/jsonl.rs`；冻结的验收测试 `deploy_smoke.rs`（另断言 `sessions` 不 panic）；MCP 的测试夹具 `agent-cli/tests/fixtures/mcp_echo.py`（冻结）；Phase 1 的资产文件 |
| P0-5 | 测试资产：参考模型和它生成的向量（含 `truncate.json`）、运行器、golden 日志 v1、SSE 样板（照官方文档手写）、M2 用的深层随机向量 `random.json`、PRD 五例里内核能测的四例的数据 `prd.json`（SAFE-03 是运行时的测试；见 ADR-0020）；任务卡 `docs/tasks/*.json`、冻结清单 `docs/tasks/frozen.json`、`docs/tasks/SCHEMA.md`、`plan.py write` 生成的 `docs/06-topology.md`（只生成里面的生成块）、要读任务卡的脚本（`plan.py`、`lane.sh`、`check_paths.py`、`check_tdd.py`） |
| P0-6 | 发布和安装（R0-5）：`release.yml`、`install/install.sh`、`install/install.ps1`、`install/README.md`、`tools/package.sh`、CI 里的部署冒烟。工作流只有在真的 CI 上才验得了，所以这张卡是 `strong`，允许它改这几个文件直到门 G0 过（见 ADR-0023） |

   - 每个文件、每项 CI 检查进哪个 PR，照第 16 节表下的四条切法原则；每个 PR 合并后主干的 CI 必须全绿（N68）。
   - Phase 0 的 PR 不新写带逻辑的代码：骨架里的真实现（`handles.rs`、`guard.rs`、`os.rs`、testkit、`fake_server.rs`、`doctor.rs`、`codec.rs`、`decide/mod.rs`）这一轮已经写好，PR 只负责提交进去。Phase 0 的卡没有要补的文件。
   - 六个 PR 不手工拷文件：交付的仓库目录就是 P0-6 合并之后的样子，`python3 -I tools/plan.py slice <骨架卡> --bundle <交付目录>` 把这张卡 `creates` 里的文件拷进工作树，并给还没有入口文件的包、清单里声明了而文件还没到的测试写占位（X21，做法见 `docs/05-runbook.md` 8.1）。

2. 每个 phase 开头一个骨架 PR（强模型）：加这个 phase 的全部桩文件、模块声明、`register()` 条目和测试资产。Phase 2 的叫 P2-0（`P2-G01`），Phase 3 的叫 P3-0（`P3-G01`）。骨架合并之后，任务之间没有编译先后，先后只来自“测试要用谁的真实现”和文件归属（X21、SP5）。
3. 冻结入口文件（X2）：`Cargo.toml`、`Cargo.lock`、各包的 `lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、`deps.allow`、CI 配置；P0-4 写的 Phase 1 资产文件、P0-5 的 `tests/common/mod.rs`、`tests/vectors_parse.rs` 和测试数据也冻结；交付时就是真实现的 `effect_ctx.rs`、`store/jsonl.rs`、`agent-cli/src/lib.rs`、`mcp_echo.py` 也冻结（第 16 节 X2）。清单写在 `docs/tasks/frozen.json`，每条 `{glob, by}`，`by` 是建它的骨架卡。只有骨架卡和 `trunk: true` 的卡能动（X2）。每个 phase 的依赖由它的骨架卡加并钉死（第 18 节）。骨架卡也可以改 `ci.yml`，只许加这个 phase 要的任务和参数（P3-0 要加 `--exclude`，R0-5）。
   - 冻结的测试文件只许断言每个 phase 都成立的事；会随 phase 变的断言放进归卡的文件（X2，例如 `deploy_smoke.rs` 不断言 `doctor` 恰好四行）。
   - 入口文件（`lib.rs`、`main.rs`、每个 `mod.rs`、`register()` 所在的文件、各包的 `Cargo.toml`）在骨架阶段就是最终内容：只有模块声明、`pub use`、已经写完的分发或注册代码，之后冻结。
   - 冻结的文件里没有要补的函数体，范围不只入口文件：所有冻结的文件（第 17 节标 `[P0-n]` 的）不许有 `todo!()`、`unimplemented!()`。CI 从 P0-5 起查这一条（`check_rails.sh` 读 `docs/tasks/frozen.json`）。
   - 要在 Phase 1 填函数体的代码不许放在冻结的文件里，挪到恰好归一张卡的同目录具名文件（标 `[P0-n→k]`，例如 `effects/common.rs`）。骨架里原来在冻结文件里的 `todo!()` 已经挪走：`agent-std/src/config/loader.rs`、`agent-std/src/registration.rs`、`agent-cli/src/run.rs` 归卡；`agent-runtime/src/testkit/ctx.rs` 是真实现、冻结。原来的文件里是对它们的真实调用。
   - 内核：纯类型文件冻结；`decide/` 下各规则的文件、`evolve.rs`、`view.rs`、`truncate.rs`、`wave.rs`、`status.rs` 是要补的文件。`codec.rs`（手写序列化，`codec_roundtrip` 在 Phase 0 要绿）和 `decide/mod.rs`（分派和规则 U）不是要补的文件，P0-2 写完整、冻结。`state.rs` 里的 `owed()`、`resting()` 在骨架里写成真的。
   - 第 17 节里入口文件的标签一律是 `[P0-n]`，不写 `[P0-n→k]`。agent-std 的各个子目录有没有 `mod.rs` 以骨架实际的文件为准，第 17 节跟着改。
   - 理由：入口文件原来既冻结、又要在 Phase 1 填内容，两件事矛盾；函数体挪到具名文件之后，冻结和并行都成立。
   - 一个文件装不进一张卡的，拆成几个同目录的文件、各归一张卡，入口文件只转调。现在拆了的：命令行 `lib.rs`（冻结）、`errors.rs`、`open.rs`、`feed.rs`、`oneshot.rs`，`run.rs` 只接线；运行时加 `effect_ctx.rs`（冻结，只有类型）、`links.rs`；模型接入 `http.rs`、`shape.rs`、`anthropic_stream.rs`、`openai_stream.rs`、`image.rs`、`usage.rs`；存储入口 `jsonl.rs`（冻结）加 `jsonl_line.rs`、`jsonl_log.rs`、`jsonl_blobs.rs`、`jsonl_lock.rs`；本地 Env `local.rs`、`local_files.rs`、`local_exec.rs`。为什么拆：卡的绿提交新增行数有上限（`max_lines`），一个文件装不下的活放在一张卡里会超；几张卡同时改一个文件又会撞车；拆开以后每张卡只动自己那个文件，测试也只盖自己写的代码（第 17 节、N122）。
4. 文件归属：每个文件恰好归一张卡（`owns` 或 `tests`），或者匹配一条冻结规则。每个文件有且只有一张卡管，plan.py check 查（没人管 0 个）（X18）；`tools/check_paths.py` 直接读任务卡，让 CI 拒绝碰了别人文件的 PR（X2、X25）。
5. 两次提交由外层脚本做，不靠执行模型自觉（X4）：

| 提交 | 只许动 | 之后必须 |
|---|---|---|
| 红 | 本卡 `tests` 里的文件 | `cargo test --no-run` 能编过；`red_cmd` 失败；失败里的 `todo!()` 都落在本卡 `owns` 的文件里（落在别的卡的文件 = `needs_real` 漏写，马上标 `blocked`） |
| 绿 | 本卡 `owns` 里的文件 | `green_cmd` 通过；fmt、clippy 干净；新增行数不超过 `max_lines`（卡里没写时按 `size`：S 200、M 400、L 600，X5） |

   - CI 里 `tools/check_tdd.py` 查：至少两个提交；第一个提交只动这张卡 `tests` 里的文件；之后的提交不动任何测试文件（`crates/*/tests/**`）。改了卡管不到的文件由 `tools/check_paths.py` 拒。
   - 骨架卡（G）不查两次提交、不查文件归属；集成和门的卡（X）只有测试，一次提交（SP3）。
6. 任务卡（X5、X24）。手写：`id`、`tier`（cheap/strong）、`size`（S/M/L）、`owns`、`tests`、`read`（最多 5 处 spec 小节）、`needs_real`、`after`（可选）、`cases`、`red_cmd`、`green_cmd`、`max_lines`、`network`、`reqs`（可选，这张卡交付的需求或不变量编号；不生成别的文件，覆盖情况由终审核对，X5）。禁区就是冻结清单，不另设字段；“说明没写清就停下，开一个标 blocked 的草稿 PR”是固定的一句，`plan.py card` 照旧渲染进每张卡，也不设字段（X5）。不手写：`depends_on` 由 `plan.py` 算；`contract` 由 `plan.py card <id>` 出卡时从 spec 小节和桩文件原样抄。字段全表以 `docs/tasks/SCHEMA.md` 为准。
7. 一张卡的跑道（SP6，`tools/lane.sh <id>`）：建 worktree → 出卡 → 红（一个 pi 会话）→ 提交 → 绿（另一个 pi 会话）→ 提交、推送、开 PR → 等 CI → 读 Bugbot 评论 → 合并（乐观合并，见第 8 条）→ 清理、取下一张。CI 和 Bugbot 各最多修 3 轮，再不行升级给强模型。成败只看退出码和 diff。每步包超时；每张卡一个会话目录，留作证据。
8. 并行上限 8 条跑道；每次合并后重算拓扑（X7）。合并只有一种方式，乐观合并（X7、SP6 第 9 步）：
   - PR 自己的必过检查（三个系统）全绿就 `gh pr merge --squash --match-head-commit`，不先合进最新的主干、不再跑一遍 CI；失败、没冲突就隔 30 秒再试，最多 `LANE_MERGE_TRIES` 次（默认 5），有冲突退回第 1 步，次数用完停在 `blocked`。理由：文件归属独占、入口文件冻结、卡的测试要的实现开工前已合并，`pull_request` 的 CI 又测的是“PR 合进当时的主干”，两张卡各自绿、合起来红的缺口很小；为它一个一个合、每合一个在最新主干上再跑一遍 CI，8 条跑道一小时只合四五个，不值。
   - 兜底：`push` 到 `main` 也跑 CI（三个系统）。main 红了跑道全停在原地等它修好（第 1 步不开工，第 7 步不喂给模型，第 9 步不往上合），先让红的那遍重跑一次失败的作业，由强模型修。主干卡和骨架 PR 改已有的文件，照旧先合最新主干、等 CI 再合。分支保护不勾“合并前分支必须是最新的”。
   - 不用 merge queue：个人名下的仓库没有（仓库已定在个人名下）；有 merge queue 的仓库上乐观合并照样能用。Free 套餐的私有仓库没有分支保护，必过检查拦不住合并，不支持。全表在 `docs/05-runbook.md` 1.1 节，步骤在 runbook 3.1 节第 9 步和第 5 节。
   - 跑道的隔离（第 14 节）：8 条跑道共用一台专用执行机、一个系统用户、一个克隆下的 8 个 worktree（认领一张卡 = 建出分支 `task/<id>`）。隔离单位是整台机器：机器上只放这个仓库、一把模型 key、一个只能动这个仓库的 GitHub 令牌，令牌不传给模型进程。仓库是自己的，模型会犯错但不是对手。
   - 取下一张卡用 `plan.py next --lanes 8 --running <正在做的>`。排工作顺序：`tools/lane.sh` 和 `plan.py waves`、`plan.py next` 现算，不读生成的文件（X25）。
9. Bugbot（X13）：规则放 `.cursor/BUGBOT.md`；每次推送自动触发；机器人账号发的 `bugbot run` 不算数；用 `gh api repos/{o}/{r}/pulls/{n}/comments` 读 `cursor[bot]` 的行内评论；它的检查默认不拦合并，跑道脚本自己读评论再决定。
10. 内核：`decide` 一条规则一个文件，各配一个向量测试文件；先做主干“状态 + evolve + 公共函数（K1、K3、K4、W）”，之后各规则并行（X6）。`tier = strong` 的卡只有 SP3 列的那几类（Phase 1 是 29/85，Phase 2 是 10/17，数在 `docs/06-topology.md`）。
11. 桩：内核的桩返回占位值，别的包用 `todo!()`（冻结的文件里不许有，见第 3 条）。例外一处：agent-cli 的 `run::main` 在骨架里是 Phase 0 那句固定提示（打印一行英文，退出码 1），Phase 1 的卡整个替换。门槛 G1 查 `crates/` 下的 `.rs` 文件里没有 `todo!()`、也搜不到那句提示（`tools/check_rails.sh --gate g1`；文档可以引用这两样）；不进每个 PR 的 CI（X15、M9）。
   - 长期保留的 lint 例外现在五处，清单和理由在 `docs/04-spec/16-ci-and-gates.md#lint-exceptions`（X15、M9）；举两个例子：`wire.rs` 的 `Update` 带理由地 `allow(clippy::large_enum_variant)`（事件这一项比别的大，装箱只会让每条事件多一次分配）；根 `Cargo.toml` 的工作区 lint 表里 `result_large_err = "allow"`（`ModelError` 至少 160 字节，凡是直接返回 `Result<_, ModelError>` 的函数都会报）。冻结的公开类型不为过 lint 改形状；真毛病改代码；`16-ci-and-gates.md` 列例外表。
   - 骨架期间“依赖还没用上”的提示（cargo 对清单报的 `unused_dependencies`）：不删依赖，`Cargo.toml` 在骨架阶段就是最终内容，这个 phase 要用的依赖必须已经列着。根 `Cargo.toml` 的 `[workspace.lints.cargo]` 里写 `unused_dependencies = "allow"`，上面一行注释“骨架期间；本 phase 的门去掉”。每个 phase 的骨架 PR 加上这一行，那个 phase 的门（G1、G2、G3）的收口卡去掉它；`check_rails.sh` 在门上查它不在了。和 `#[allow(dead_code, reason = "骨架")]` 是同一个做法（X15）。
   - 钉死的 cargo 要是不认 `[workspace.lints.cargo]` 这张表：退而在各自的桩文件里写一行真实的引用，并在回报里说明；不许为了消警告删依赖。目标不变：完整编译 0 个错误、0 条警告。
   - 仓库里的文件（代码注释、清单、README）只引用基线开头编号表里有的编号（R、RT、G、SEC、STD、D、K、T、U、VW、I、X、M、S、C、P2-、P3-、不带连字符的 N 编号等）和基线的节号。别处决定记录里的编号（带连字符的 `N-数字`，以及 B1、B4、B7、H、L3 这类节内编号）一律换成基线的节号或对应编号，查不到对应的就删掉那个引用；也不引用仓库外的工作目录（X2）。
12. 任务状态从 git 和 GitHub 推出来，不存在仓库文件里（X2）。
13. 平台栏杆（X26）：平台专有的写法（`cfg(windows)`、`cfg(unix)`、带 `target_os` 或 `target_family` 的 `cfg`、`std::os::`）只许出现在文件名是 `os.rs` 或 `os_*.rs` 的文件里，`check_rails.sh` 查。
   - 现在四个文件：`agent-runtime/src/os.rs`（真实现、冻结；放运行时包，因为 `doctor` 在 Phase 0 就要用，运行时包不依赖 reqwest）；`agent-std/src/env/os_spawn.rs`（进程组还是作业对象，归卡，`strong`）；`agent-cli/src/os_signals.rs`（信号，归卡）；`agent-cli/src/os_box.rs`（隔离用的三个隐藏子命令，P15-E01）。
   - 写法：尽量写成每个系统都编译的纯函数加很薄的按系统分支，平台分支用 `if cfg!(windows)`；只有两个一行的函数用了 `#[cfg]`。两边代码在所有系统上都会编译检查，但运行时只执行当前系统那一支；Windows 分支仍靠 Windows CI 的测试覆盖（不在 macOS/Linux CI 上执行）。
   - 测试同理：只在某个系统上有意义的测试写进 `tests/os_*.rs`；只在某个系统上失败时照日志改代码，不许用 `cfg` 把测试关掉（栏杆和 Bugbot 查）。
   - 理由：并行的卡不会各自往不同文件里撒平台分支；执行模型改一处平台行为只用看这四个文件。代价：`os.rs` 冻结，平台行为要改得开主干卡。
14. 执行机：要一台能跑 `cargo test -p 包 --test 名` 的机器（Linux 云主机或容器），bash 3.2 及以上（`tools/lane.sh` 不用 bash 4 才有的写法，空数组展开也用老版 bash 认的写法）；owner 的 Mac 不跑 cargo；合并证据只认 CI（X8）。放哪由 owner 定（文末问题 1）。

## 4 候选

| 方案 | 是什么 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|---|
| A Phase 0 一个 PR | 合并清单原来的写法 | 一次到位 | 几千行，评不过来；骨架和文档混在一起 | 用户要小 PR、按依赖叠（X1、N55）；EX F5 |
| B Phase 0 带一条能跑的最小闭环 | EX F5 第 (c) 条：经 dyn trait 调假 Provider，一个测试是绿的 | 早发现 `Send` 和生命周期问题 | Phase 0 就要写逻辑 | 改成编译期 `Send + 'static` 断言（R20） |
| C 不冻结，撞了就 rebase | 任务直接改共享文件 | 不用维护冻结清单和归属表 | 热点文件反复冲突；打开“必须最新”时 N 个并行 PR 约要 N² 轮 CI | EX F6 |
| D 让模型自己做两次提交 | 用 pi 扩展挡越界的 write、edit | 少一个外层脚本 | 挡不住 bash 里的 `sed -i` | EX F7 |
| E 什么都不做 | 一个强模型串行做完全部 | 没有协调成本 | 慢；花费全在强模型上 | 和“便宜模型并行做”的目标相反 |

## 5 理由和证据

1. 先冻结入口文件、再并行。证据：executor.md F6 和第 3 节热点表（`Cargo.toml`、`Cargo.lock`、`state.rs`、`decide/mod.rs`、`args.rs`、`docs/tasks.json` 都是热点）。
2. 两次提交由脚本做。证据：executor.md F7（pi 的 usage.md 写明不带权限弹窗，security.md 写明 “No Built-in Sandbox”；扩展能挡 write、edit，挡不住 bash）。
3. 卡片只给模型需要的原文。证据：executor.md F8（没有模板时便宜模型会读整份基线、自己补决定）。
4. 并行上限 8。证据：executor.md 第 5 节（最宽一波理论上约 25 个任务能同时开，建议最多 8 个，再多 rebase 和 CI 排队会把省下的时间吃掉；这是评审者的估计，判断，无实证）。
5. Bugbot 的用法。证据：research-standards.md 10.1（机器人账号发的 `bugbot run` 被忽略，文档已核；行内评论由 `cursor[bot]` 发，在公开 PR 上实测；检查项默认 `neutral` 不拦合并，只来自文档，检查项名称没在样例 PR 上读到）。
6. pi 包 `timeout`、成败只看测试和 diff。证据：executor.md F14 和第 6 节（pi 文档里没有轮数和花费上限，`-p` 的退出码没写）；research-standards.md 第 11 节（无头模式已核；本机 pi 版本未核实）。开关要对着本机 pi 文档核实并注明版本（本机 0.85.1，最新 1.9.0，X12）。
7. CI 形状原来是 Linux 全套、Windows 和 macOS 只 `cargo check`。证据：research-rust.md 4.5.1（Windows 每分钟价格约是 Linux 的 1.7 倍，macOS 约 10.3 倍；价格已核实，比值是推算）。现在每个 PR 三个系统都跑全套测试（M10、N119）：Windows 正式支持以后“写了不测”就是留洞。代价是 CI 分钟数按这两个倍数涨；owner 定了每遍都三个系统全跑，不设省掉 macOS 的开关（O14）。
8. 任务卡、生成文件、读卡的脚本挪到 P0-5：生成块只由任务卡和冻结清单算出，任务卡引用的向量数据也要等 P0-5 的文件到齐，放在 P0-4，`plan.py write --check` 在那个 PR 上必然报过期。`spec_include.py` 会读 `docs/tasks/*.json`，没有时当空集，所以仍在 P0-1。证据：基线 N115、N122（生成块里原来还有一行文件总数，后来去掉了）。
9. 三个生成的 JSON 去掉。证据：没有任何脚本读它们，每次改卡却都要重新生成、CI 还要查它们是不是最新（基线 X25、N122）。

## 6 后果

- 好的：Phase 0 合并后最宽一波可以同时开很多卡；冲突只会出在冻结文件上，而冻结文件只有强模型能动。
- 坏的：改接口要开主干 PR，是串行的瓶颈；`plan.py` 和检查脚本是要维护的基础设施；绑定 GitHub（Actions、分支保护、Bugbot），要花钱，要 owner 同意（文末问题 1）；乐观合并漏过去的组合（两张卡各自绿、合起来红）要合并之后才发现，发现时主干已经红了，跑道全停下等强模型修，整条路也还没在真仓库上跑过；每个 PR 三个系统全套测试，CI 分钟数比原来的“Linux 全套”多（M10）。
- 对后面 phase：Phase 2 的卡标“暂定”，`P2-G01` 建文件后才能精确到签名；Phase 3 不出卡，只给第 16–23 步的先后表，到 `P3-G01` 再出（SP4）。
- 改掉的旧决定：Phase 0 一个 PR（N55）；原来的单个 `docs/tasks.json` 改成按领域分的 `docs/tasks/*.json` 加 `docs/tasks/frozen.json`（第 17 节）；`check_deps.py`、`check_grep.sh` 改成一个 `tools/check_rails.sh`（X25）；检查脚本按切法原则分进 P0-1 和 P0-4，`docs/06-topology.md` 从 P0-1 挪到 P0-4（N68）；入口文件里不再放要在 Phase 1 填的函数体，挪到同目录的具名文件；这条又从入口文件扩大到所有冻结的文件（X2）；Store 一致性套件从 P0-5 挪到 P0-3，模拟测试的生成器从 P0-5 改成数据 `random.json`（ADR-0020）。
- 这一轮改掉的（先写原来的说法）：
  - N55 和 X21 原来是 Phase 0 五个 PR；现在六个，第 6 个是发布和安装（R0-5、N119）。
  - 任务卡、冻结清单、`SCHEMA.md`、读卡的脚本和 `plan.py write` 生成的四样原来在 P0-4，现在在 P0-5；PR 原来手工从交付目录拷，现在用 `plan.py slice`；Phase 0 的卡原来还留着要补的配置和说明类文件，现在没有（N115）。
  - M10 原来是三个系统只编译；现在每个 PR 三个系统全套测试，另跑部署冒烟（N119）。
  - G1 原来查“全仓库没有 `todo!()`、搜不到 Phase 0 那句固定提示”；现在只搜 `crates/` 下的 `.rs` 文件。理由：文档要逐字引用那句提示，搜全仓库会把文档也算进去（N121）。
  - 冻结的测试文件原来没限制断言什么；骨架卡原来不能改 `ci.yml`。现在冻结的测试只断言每个 phase 都成立的事，骨架卡可以给 `ci.yml` 加这个 phase 的任务和参数（X2、N121）。
  - 平台栏杆 X26 和两处 lint 例外是新加的（N116、N119）。
  - 命令行、运行时、模型接入、存储、本地 Env 原来各有一个大文件，一张卡装不下；现在拆成上面第 3 条列的文件，冻结的清单加 `effect_ctx.rs`、`store/jsonl.rs`、`agent-cli/src/lib.rs`、`mcp_echo.py`（X2、N122）。
  - P0-1 原来没有 `.gitignore`；现在有。理由：执行脚本把没被忽略的新文件都算成卡的改动，一个 Python 缓存文件就会让一张卡被记成“改了不许改的文件”（第 16 节 P0-1、N122）。
  - `plan.py write` 原来生成四样（`docs/paths.json`、`docs/topology.json`、`docs/trace.json` 和 `docs/06-topology.md` 里的生成块）；现在只生成 `06-topology.md` 里的生成块，三个 JSON 连同生成它们的函数去掉。文件归属由 `plan.py check` 直接查任务卡，`check_paths.py`、`check_tdd.py` 直接读任务卡，排工作顺序现算（X18、X25、N122）。理由：三个文件每次改卡都要重新生成、CI 还要查它们是不是最新，却没有任何脚本读它们。不加“哪些需求没人认领”的机器检查：需求清单没有机器可读的来源，为它造一份是多出来的工程；覆盖情况由终审核对（X5）。
  - 任务卡原来有 `forbid`、`on_ambiguity` 两个字段；现在去掉，`SCHEMA.md`、`plan.py` 跟着删（X5、N122）。理由：没有一张卡用到；禁区就是冻结清单，“说明没写清就停下”是固定的一句，`plan.py card` 照旧渲染。
  - `Env` 的四个文件方法原来有默认实现，函数体在 `agent-runtime/src/env_default.rs`（归卡 `P1-R02`）；现在这个文件和这张卡删掉，本地的四个函数在 `agent-std/src/env/local_files.rs`，归卡 `P1-S45`，任务卡 109 张 → 108 张（R1、N122，见 ADR-0010）。
  - 执行机的 bash 原来 runbook 写 4.4、脚本注释写 3.2，两处对不上；现在统一成 3.2 及以上，`tools/lane.sh` 两处空数组展开改成老版 bash 也认的写法（N122）。
- 终审之后又改的（先写原来的说法，N122）：
  - `check_tdd.py` 原来写成“按任务卡的 tests、fixtures 分清测试文件和别的文件”；现在照脚本实际做的写：至少两个提交，第一个提交只动这张卡 `tests` 里的文件，之后的提交不动任何测试文件（`crates/*/tests/**`），改了卡管不到的文件由 `check_paths.py` 拒。理由：原来那半句和脚本对不上，脚本不动，文档照它改（X4）。
- 最终验证之后又改的（先写原来的说法，N122 末尾；起因是 8 张卡的试做和在本机预演 CI）：
  - 合并原来只写了 merge queue；后来改成 `queue`、`direct` 两种按仓库自己选；现在只留乐观合并（第 3 节第 8 条）。理由：merge queue 只在组织名下的公开仓库和 Enterprise Cloud 组织的私有仓库里有，仓库定在个人名下，用不上；乐观合并在哪种仓库上都能用，两套并存只多出探测、设置和故障处理。
  - 新增行数的默认上限原来是 S 100、M 200、L 300；现在 S 200、M 400、L 600，写了 `max_lines` 的卡不动（X5）。理由：试做的 8 张卡有 4 张超了；上限是拦失控的，不是逼执行模型压行数。
  - `plan.py write` 的生成块原来有一行文件归属的总数；现在去掉，生成块只由任务卡和冻结清单算出，总数只在 `plan.py check` 的输出里（SP5）。理由：那行数字随工作树里有哪些文件而变，任务 PR 和骨架 PR 的中间树上 `plan.py write --check` 都红。
  - `P1-X04` 到 `P1-X10` 的 `needs_real` 原来列着 `interactive.rs`；现在去掉，Phase 1 从 12 波变 11 波，关键路径从 12 张、工作量 29 变成 11 张、工作量 27（数以 `docs/06-topology.md` 为准）。理由：这七张卡的用例都不走交互模式。
  - `tier` 定 `strong` 的几类原来漏了命令行的接线和读更新（`run.rs`、`feed.rs`）、MCP 握手、`agent` 工具（`tools/agent.rs`，`P2-S09`）、主干卡；现在补上（SP3）。实际的卡早已是 `strong`，张数不变。

## 7 什么时候重新考虑

- owner 不同意用 GitHub（文末问题 1），分支保护和 Bugbot 用不了。
- 冻结文件上的主干 PR 排队成为关键路径上最长的一段。
- `cheap` 的卡里要升级给强模型的超过一成。
- 本机 pi 升级后，runbook 里核过的开关不再成立（X12）。
