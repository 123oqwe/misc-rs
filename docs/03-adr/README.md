# 架构决策记录（ADR）索引

- 一个决定一份：选了什么、没选什么、为什么（第 17 节）。
- 决定的唯一来源是架构基线 `docs/02-architecture.md`；ADR 只记录，不新定。基线没写到的，记成 OPEN 交回。
- P0-1 合并之后，已有的 ADR 不再改（只有还写着“提议中”的那一份自己可以改，例如生效前的 0025）；改设计写新的一份，编号大的盖编号小的，同一个 PR 里改 spec、骨架和基线（基线第 16 节 SP2）。
- 每份的结构：状态和日期、背景、决定、候选（至少 2 个别的方案加“什么都不做”）、理由和证据、后果（含代价和已知限制）、什么时候重新考虑。被推翻的旧决定不删，写明原来定的是什么、为什么改。还有没定的条目时另加“没定的”（现在没有）。
- “理由和证据”里写的 `research-rust.md`、`research-standards.md` 是定稿前做的两份调研记录（每条事实带一手来源的链接和查到的版本），原样存在 `docs/03-adr/evidence/` 下，不再改；里面的结论以后变了，改 ADR，不改这两份。
- 0001–0024 都是 2026-12-10 定的，编号连续；0025 起是 1.5 的：0025 已经在这里；0026 起先放在 `docs/proposals/p15/adr/`，用到哪一批，由那一批的骨架 PR 搬进来。下表按主题分组，每份只出现一次；“状态”一栏写从哪个 phase 起生效。

## 内核

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0002](0002-four-crates-kernel-runtime-split.md) | 四个包的划分；内核和运行时分成两个包 | 已定；Phase 0 起（Phase 3 另加 4 个包） | agent-kernel、agent-runtime、agent-std、agent-cli 四个包，依赖只许从下往上，可执行文件叫 `openagent`；内核和运行时分开，因为 `no_std` 和依赖白名单只能按包生效；平台代码只在三个 `os` 文件里；Phase 3 的四个包只承诺 Linux |
| [0003](0003-kernel-no-std-as-purity-fence.md) | 内核用 no_std 当纯度栏杆（含退出条件） | 已定；Phase 0 起 | 内核无条件 `#![no_std]`，`src/` 里不许 `extern crate std`；同一类由 no_std 引起的编译错误让便宜模型在 3 张以上的内核卡上各失败 2 次以上，由架构师或 owner 决定改成受限 std，退路是 clippy 禁用名单 |
| [0004](0004-kernel-two-pure-functions-no-hidden-state.md) | 内核 = decide 和 evolve 两个纯函数；状态全部从日志推出 | 已定；Phase 1 | 内核只有 `decide(&State, Input, now_ms) -> Step` 和 `evolve(State, &Event) -> State`；状态只由 `evolve` 折叠日志得到，恢复 = 重放 + `Recover`；驱动循环只在落盘失败、自己 panic 或会话被丢掉时退出，收尾一套 |
| [0005](0005-eleven-events-serialization-compat.md) | 11 种事件、序列化约定、兼容规则和版本闸 | 已定；Phase 1 起 | 11 种事件，信封 `{v, seq, at_ms, body}` 且 `v = 1`；序列化按 S1–S6；不认识的种类留成 `Unknown`；`v` 比程序新就拒绝打开；加枚举变体版本号加一，加可选字段不加 |
| [0006](0006-approval-model.md) | 批准：susp_seq 作凭证、每一波都过闸门、带修改的批准 | 已定；Phase 1（Phase 3 加设备签名） | 批准凭证是那条 `Suspended{Approval}` 的 seq，用过即失效；每一波都过闸门，闸门第 1 步把路径换成 `Env::resolve` 之后的规范路径；已批准的调用上钩子 2 汇总是 `Ask` 就按放行，`Deny` 仍拒；`Approve{edited_args}` 的说明三种结果都加，内核造的结果不加 |
| [0007](0007-stop-resume-crash-semantics.md) | 停止和恢复：Graceful / Now / End、epoch、崩溃后结果不明不重跑 | 已定；Phase 1 | 三种停：`Graceful` 不作废在途的事、`Now` 把没开始的记 `Skipped`、`End` 永久关闭；epoch 让过期回报作废；崩溃后已开始没结果的记 `Unknown`，不重跑；驱动循环三种退出、一套收尾；再 `open` 打开着的会话一律 `Locked`；停稳通知按“欠一条”的标记发，`send`、`resume`、`cancel` 返回接受点，订阅流有 `head()`、`settled()`；`start` 接手空会话 |
| [0009](0009-view-rules-and-compaction-cuts.md) | 视图规则和 upto；压缩切点由内核给 | 已定；Phase 1 | 视图按 VW1–VW8 拼，`Inbound` 排在 A 整块之后；`AssistantMessage.upto` 记下每次调模型发到哪条；压缩切点 `cuts` 由内核给，只能切在一批收尾处或不带调用的回答处，且前面没有模型还没看过的消息 |
| [0019](0019-truncation-in-kernel-crate-ingest-order.md) | 截断函数放在内核包；内容入口的顺序（遮盖 → 截断 → 内容块） | 已定；Phase 1 | 截断是内核包里的纯函数 `truncate`，只有 `HeadTail` 一种方式，由运行时 `ingest.rs` 在落盘前调；顺序固定为钩子 3 遮盖 → 截断 → 存被截断输出的完整版 → 落事件；图片和二进制由产生它的一方先存；截断期望由参考模型生成 |

## 运行时

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0010](0010-six-traits-async-trait-owned-ctx.md) | 六个接口用 async-trait；上下文自己持有数据 | 已定；Phase 0–1 | Provider、Env、Store、Tool、Extension、Compactor 六个接口用 async-trait 0.1.92，都是 trait 对象；上下文类型自己持有数据、可克隆、`#[non_exhaustive]`；钩子都返回 `Result`；`ExecSpec.command` 是 `Program` 或 `Shell`；内容块口叫 `Blobs`，能读能存；外来代码一律经 `guarded()` 调；`send`、`resume`、`cancel` 返回 `Result<Seq, CallError>`；`ModelRequest` 带运行时读好的图片字节 |
| [0011](0011-four-hooks-order-no-cross-process-hooks.md) | 四个钩子点和执行顺序；不做跨进程钩子 | 已定；Phase 1 | 四个钩子点（每轮注入、闸门、落盘前遮盖、只看事件）按配置顺序跑，闸门取最严、遇 `Deny` 就停，出错（`Err`、panic、超时）从严；一批事件先发订阅方、再逐条等钩子 4、最后才起 effect；跨进程钩子 Phase 1 到 3 都不做 |

## 扩展点和名字表

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0012](0012-registry-thirteen-tables-trust-layers.md) | 13 张名字表；可信和不可信的层；不可信层只能加名字 | 已定；Phase 1（包在 Phase 2，账户层在 Phase 3） | 13 张名字表（6 张代码类、7 张文件类）；层分可信和不可信，项目目录和助手自己写的目录默认不可信，只能加新名字，重名时可信层赢，不放角色；指令文件只读全局目录和会话根目录两处 |
| [0014](0014-mcp-standard-tools-handwritten-client.md) | MCP：只接标准工具、客户端自己写、两代协议都支持 | 已定；Phase 1（远程在 Phase 3） | 只接本地 stdio 的标准工具；客户端自己写，四个文件、三张卡；先发 `server/discover`（2026-07-28），对方回的不是新规范定义的错误或探测超时（3 秒）就退回 `initialize`（2025-11-25），按官方兼容性条款；测试夹具三个系统都跑；不用 rmcp |

## 模型接入

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0013](0013-model-access-no-gateway-thinking-blocks.md) | 模型接入：两种协议直连、不加网关、思考块规则 | 已定；Phase 1 | `openai_compat` 和 `anthropic` 两种协议直连，不加网关；厂商怪癖写进 `models.toml` 的 `compat`；认标准代理环境变量，回环地址不走代理；思考块要条目还在、`protocol` 和 `base_url` 相同、`thinking_replay` 允许才回放；Claude 条目的思考块前缀对不上由厂商丢掉（`prefix_mismatch`）；一次最多 20 张最新的图，字节由运行时读进请求 |

## 存储

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0015](0015-storage-jsonl-per-session-blobs-erasure.md) | 存储：jsonl + 按会话放的内容块；落盘顺序；擦除约定 | 已定；Phase 1、3 | jsonl 一批一行，写锁上在单独的锁文件上，一次 `write_all` 加一次 `sync_data` 之后才发 effect；目录落盘只在 Unix，Windows 上改名按错误码重试；内容块按会话放、先写后引用，两个上限由 Store 把关；没拿锁的追加返回 `Locked`，截半行只在拿锁后的恢复里做；擦除只在 Phase 3 能擦的 Store 里把内容原地换成 `Gone` |

## 安全边界

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0016](0016-security-boundary-by-phase.md) | 安全边界：每个 phase 防什么不防什么；路径和符号链接；环境变量白名单 | 已定；Phase 0 起（Phase 3 加沙箱等） | Phase 1–2 的权限档和批准只防模型犯错，防恶意代码靠隔离；闸门用规范路径，符号链接可以走、出根就拒；Windows 路径只收三种写法；子进程环境变量按系统用白名单（含代理变量）；安装脚本核对 sha256、不盖别人的程序 |

## Phase 2–3

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0008](0008-withdraw-park-wake-async-via-inbound.md) | 撤回停放和唤醒；异步的事一律以 Inbound 回来 | 已定；Phase 1–3 | 撤回停放和唤醒（`Suspended{Wait}`、信号、`Park` 一整套）；子 agent 同步内联，每次调用结束就关子会话；定时、后台任务、外部事件在 Phase 3 由宿主发一条 `Inbound` 进来开新的一轮 |
| [0017](0017-subagent-inline-sync.md) | 子 agent 同步内联；权限和预算怎么收窄 | 已定；Phase 2 | `agent` 工具同步开子会话、等它停稳、交回最后一条回答，调用结束就 `close`；子会话一律 `ask = "deny"`，闸门取父会话和角色的最严，工具取子集；父会话有花费上限时，子会话的 `max_cost_micros` = 父会话剩余 ÷ 并发上限 4；深度上限 2 |
| [0018](0018-phase3-vm-isolation-vault-memory.md) | Phase 3 隔离：一个账户一台 VM、保险箱内存防泄露、设备签名批准 | 已定；Phase 3 | Phase 3 的四个包只承诺 Linux，Windows 上全部排除；一个账户一台 VM，控制面看不到明文；保险箱从不交出明文；设备通道上的批准要已登记设备的签名（本机 socket 上的不带签名，只有宿主用户连得上），签名盖设备发来的那段字节本身；第一台设备配对用开机码算的证明防中间人；“看不到内容”分阶段做到（22b 之前钥匙是本机文件，22c 之前模型厂商看得到发给模型的内容） |

## 平台和发布

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0023](0023-windows-and-release-matrix.md) | 三个系统从 Phase 0 起正式支持；发布和安装 | 已定；Phase 0 起；第 10、11 条等 0025 定了就由它盖 | macOS、Linux、Windows 从 Phase 0 起正式支持；命令改名 `openagent`；P0-6 在五种机器上出五个包（Linux musl 静态、Windows 静态 C 运行库），仓库公开时一条命令安装，私有时两条；每个 PR 三个系统跑全套测试和部署冒烟；版本跟着 phase 走 |

## 测试和并行开发

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0020](0020-test-strategy-reference-model-vectors.md) | 测试：参考模型生成向量、golden、模拟、一致性套件；测试只放 tests/ | 已定；Phase 0 起；每个 PR 三个系统这一条等 0025 定了就由它盖 | Python 参考模型生成规则、截断和视图的向量，权威顺序按 SP2；加模拟、真杀进程、Store 一致性套件、假模型服务器；每个 PR 三个系统都跑；测试只放各包 `tests/`，不许按系统关掉；冻结的测试只断言每个 phase 都成立的事 |
| [0021](0021-parallel-development-isolation.md) | 并行开发：冻结入口文件、文件归属、两次提交、乐观合并、Phase 0 六个 PR | 已定；Phase 0–3；第 4 条后半、第 5、7、8、9、14 条等 0025 定了就由它盖 | Phase 0 拆成 6 个串行小 PR（第 6 个是发布和安装），用 `plan.py slice` 切；每个 phase 先合一个骨架 PR；入口文件冻结；每个文件归一张卡；红绿两次提交由脚本做；平台代码只在 `os` 文件里；最多 8 条跑道；乐观合并（PR 的 CI 全绿就合，合并后主干上跑 CI 兜底，主干红了跑道停下等修好；不用 merge queue） |
| [0024](0024-docs-and-task-system.md) | 文档和任务体系（PRD / ADR / spec / tasks / topology） | 已定；Phase 0 起；第 2、3 条等 0025 定了就由它盖 | 文档是方向、假设、架构总览、技术 PRD、ADR、spec、runbook、拓扑；spec 的签名用 include 引源码；任务卡和生成文件在 P0-5，`plan.py write` 只生成拓扑文档里的生成块，Phase 0 有 6 张骨架卡；任务状态从 git 推出来 |
| [0025](0025-p15-process.md) | 1.5 怎么开发：编号、批次、版本、谁来证明 | 已定；2026-12-27 起（计划版本冻结于 `6c77c2f7e1ff88b83d6a900b3c2eca6c16136170`） | 编号 `P15-*`，按批做；一条道一张卡一个 PR，首轮逐例判红绿；必过检查 14 项：原来 13 个必过检查的名字、命令和条件不变，另加 `mutants`；PR 默认跑 Linux，按路径或标签跑三个系统，合进 `main` 后三个系统全套；一批做完由 owner 请 Claude 验收；一批一道门、一个版本，下一版的骨架等上一版的门；不开长期分支、不用叠 PR |

## 依赖和工具

| 编号 | 题目 | 状态 | 一句话决定 |
|---|---|---|---|
| [0001](0001-rust-and-build-from-scratch.md) | 用 Rust 自己写，不基于 pi 或 dsh 改 | 已定；Phase 0–3 | 用 Rust 按 spec 从零写；rust-pi 本机没有代码，要搬只在第 5 步、属可选，门槛 G0 不依赖它；退路是内核约 3 周过不了验收就把 pi-durable 包在同样 7 个调用后面 |
| [0022](0022-dependencies-and-toolchain.md) | 依赖和工具链定稿 | 已定；Phase 0 起（Phase 3 的库到 P3-G01 再定） | 依赖按第 18 节钉死版本（reqwest 带 `socks`，运行时直接依赖 `dunce`）；内核的传递闭包 11 个包逐行对 `deps.allow`；不引 rmcp、eventsource-stream、tokio-util、secrecy、tracing；工具链钉 1.100.1，`rust-version` 写 1.100，只承诺这一个版本；TLS 库编不过时三处一起换 ring |
