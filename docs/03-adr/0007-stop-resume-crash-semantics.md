# ADR-0007 停止和恢复：Graceful / Now / End、epoch、崩溃后结果不明不重跑

- 状态：已定，2026-12-10。
- 生效：Phase 1（第 2 步 T9–T14；第 3 步驱动循环的中止和停稳；第 9 步命令行的信号和退出码）。Phase 3 的开机恢复按 P3-5。
- 依据：`docs/02-architecture.md`（下称基线）R1-2、R1-4、R1-5、3.3（对外状态 `Status`）、3.6（含对外状态对照表）、3.7（K2、K4、T2、T2b、T3、T4、T7、T9–T14、T16、U）、3.10（I3、I6、I10、I13、I14）、R10、R13、R15、RT7、RT10、RT11、第 7 节（C1、C3、C4、退出码表、`doctor`）、X26；N39、N46、N47、N111、N114、N120、N121、N122。
- 证据里的 `review/`、`history/` 是方案阶段的评审稿和历史稿，不进仓库，只说明来历；和基线不一致时以基线为准。

## 1 背景

1. R1-4：停分三种（做完这步再停、立刻停、结束）；停了之后不自己重新开始。
2. R1-2：任何时刻被杀，恢复后已开始的调用不重跑，已开始没结果的记“结果不明”。
3. 停下时可能还有在途的事：模型调用、准备、闸门、工具。它们的回报会晚到。
4. 内核不藏状态（ADR-0004）：“在途的事作没作废”必须能从日志推出。
5. 工厂要能从外面让一个 `-p` 进程“做完当前一步再停”或“急停”（使用方评审第 7 条）。

## 2 决定

**epoch（K2）**：最近一条“让在途的事作废”的事件的 seq。
- 改它的事件：`SessionStarted`、`Suspended`（`Paused` 除外）、`Resumed`（全部）。
- `Prepare`、`CallModel`、`Gate` 带着发出时的 `epoch`；`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`Gated` 原样带回，对不上就拒绝 `Stale`，不落事件；带着用量的例外，按 U 只落一条 `Usage`（见下面“过期回报的用量”）。
- 工具的回报不看 epoch，看调用状态：`ToolDone` 只在该调用是 `Running` 时收，否则 `Stale`（T7）；带着用量的同样按 U 只落 `Usage`。

**三种停和两种继续**（“收”= 按表下的动作做；其余格子是拒绝原因；`Ended` 阶段任何输入都拒绝 `Ended`）：

| 输入 | Idle | Model、Exec | AwaitApproval | Stopped{Paused} | Stopped{Budget} | Stopped{Interrupted} |
|---|---|---|---|---|---|---|
| `Cancel{Graceful}`（T9） | `NothingRunning` | 收 | `NothingRunning` | `AlreadyStopped` | `AlreadyStopped` | `AlreadyStopped` |
| `Cancel{Now}`（T10） | `NothingRunning` | 收 | `NothingRunning` | 收 | `AlreadyStopped` | `AlreadyStopped` |
| `Cancel{End}`（T11） | 收 | 收 | 收 | 收 | 收 | 收 |
| `Resume{Continue}`（T12） | `NothingToResume` | `NothingToResume` | `NothingToResume` | 收 | `NeedBudget` | 收 |
| `Resume{Budget{limits}}`（T13） | `NothingToResume` | `NothingToResume` | `NothingToResume` | `NothingToResume` | 收 | `NothingToResume` |

- T9 收：落 `Suspended{Paused}`，不发任何事。
- T10 收：所有 `Pending` 调用落 `ToolResult{Skipped}`，落 `Suspended{Interrupted{Cancelled}}`，发 `Abort`。
- T11 收：`Pending` 落 `ToolResult{Skipped}`，`Running` 落 `ToolResult{Unknown}`，落 `Ended`，发 `Abort`。
- T12 收：落 `Resumed{Continue}`，按 K4。
- T13 收：新上限还是不够走一步，拒绝 `NeedBudget`、不落事件；否则落 `Resumed{Budget}`（`limits` 换成新的），按 K4。

**停下后晚到的回报**
1. `Paused` 不改 epoch，所以在途的事照常跑完、照常记：
   - `ModelDone` 在 `Stopped{Paused}` 收（epoch 对、`owed`），落 `AssistantMessage` 和 `Usage`，到此为止，不发任何事（T3）。
   - `ToolDone` 落 `Usage`（有的话）和 `ToolResult`，不发任何事（T7）。
   - `Prepared`、`PrepareFailed`、`Gated`、`ModelFailed` 因阶段不对被拒，继续时重做（T9、T2、T4、T5）；带着用量的按 U 只落 `Usage`。
2. `Now`、`Interrupted`、`Budget` 和任何 `Resumed` 都改 epoch：之前发出的模型、准备、闸门的回报一律 `Stale`，带的用量按 U 照记；工具结果照记（T10）。
3. 继续时还有 `Running` 的调用：不拒绝，等它们回来（K4 在有 `Running` 时什么都不发）。没有“收尾中”这个状态（T12、N46）。
4. 代价写明：`Paused` 之后、模型还没回就 `Continue`，那次回答因 epoch 变了作废，多花一次调用；作废的那次回答，用量照记（T9、U）。

**过期回报的用量（U、I14）**
1. 规则 U 写在 `decide/mod.rs`，分派之后：`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`ToolDone` 被规则以 `Stale` 拒绝，而它带着用量（`ModelDone` 一定带；别的是 `Some`）→ 改为接受：只落一条 `Usage`（`ToolDone` 的带 `call`），不发任何事，阶段和 epoch 不动。别的拒绝原因（含 `Ended`）不变。
2. T16：被拒的输入不产生事件；过期的回报带用量时不算被拒，按 U 接受。全表里 U 管到的格子写成“`Stale`；带用量走 U”。
3. `PrepareFailed` 带 `usage: Option<Usage>`。T2b 先落 `Usage`（有的话），再落 `Suspended{Interrupted{Failed{Prepare, message}}}`。压缩器已经花了钱、之后钩子 1 失败的，运行时把压缩的用量放进 `PrepareFailed.usage`（R7）。
4. T2 的顺序：先落 `Usage`（有的话）；带了压缩结果但 `upto` 不在 `cuts` 里，落 `Suspended{Interrupted{Failed{Prepare, message}}}`，到此为止；`force = true` 却没带压缩结果，落 `Suspended{Interrupted{Failed{ContextOverflow, message}}}`，到此为止；否则落 `Compacted`（有的话）、注入的 `Inbound`，发 `CallModel`。两句 `message` 是固定的英文，原文见 ADR-0009 和 spec `12-errors.md`。
5. I14：会话没 `Ended` 时，每个带用量的回报恰好落一条 `Usage`。两种情况记不到，照实写明：`Ended` 之后才回来的；进程崩溃时还在途的。
6. 理由：预算是安全上限，少记就会超支；子会话的预算也按父会话已花的算（P2-A）。

**中止（R10、RT10）**：每个发出去的 effect 恰好回一个输入，被中止的也回。`Abort` 时模型可以回 `ModelDone`，也可以回 `ModelFailed{Cancelled}`，两种都因 epoch 作废，带的用量按 U 照记；工具先收到取消信号，等 `abort_grace_ms`（默认 2000），还没回就丢掉它、运行时替它报 `Unknown`。`Abort` 停掉本进程里这个会话所有在途的事，没有 `Abort{Call}`（N47）。

**崩溃和恢复（T14、I3）**
1. 打开会话：从头重放日志，再发一条 `Recover`。
2. `Recover`：每个 `Running` 调用落 `ToolResult{Unknown}`（任何阶段）；之前的阶段是 `Model` 或 `Exec` 就再落 `Suspended{Interrupted{Crashed}}`；别的不动；重复发不产生事件。
3. 结果不明的调用不重跑；是否自动继续由调用方定。Phase 3 宿主自动 `Continue` 的条件：没有停下标记（有标记时开机不打开会话）、这次恢复没有产生 `Unknown`、恢复后的状态是 `Interrupted{Crashed}`；否则只通知（P3-5）。
4. 驱动循环退出有三种情况（RT11）：`store.append` 失败（R13）；驱动任务自己 panic（Store 的调用不单独包，Store panic 就是这种，R10）；这个会话的 `Session` 克隆和运行时的表都丢掉了、也没有在途的事（`message` 是 `the session was dropped`）。`Ended` 之后不退出，之后的输入照常由内核拒绝成 `Ended`。
   - 三种退出走同一套收尾、同一个顺序，`Stopped{message}` 带原因：中止在途的事 → 放掉写锁、关掉这个会话装配出来的东西（MCP 服务的进程等）、从本进程的表里去掉 → 订阅流收到 `Err(Stopped)` 然后结束。订阅流一结束就可以立刻重新 `open`（走 `Recover`）。`start`、`open` 起驱动的第一步落盘失败或 panic 时走同一套收尾，而且等收尾做完才把错误返回：返回的那一刻写锁已经放掉、表里已经去掉，同一个进程里接着再 `start`、`open` 这个编号不会碰到还没放掉的锁。从表里去掉一项时要核对它是不是自己放的那一项（表项带代号），不是就不动：收尾和下一次 `open` 可以交错，只按编号去掉会删掉后一次放的表项。`send`、`resume`、`cancel` 因为驱动停了返回 `Failed(Stopped)` 时也一样：收尾做完才返回（驱动落盘失败时不直接回复那条命令）。`start`、`open` 的调用没做完就被调用方丢掉（超时、取消）时，占位由一个守卫去掉，这个编号不会一直锁着。
   - 做法定死：循环体跑在 `guarded(call, None)` 里（R10），外面一层等它返回再收尾；`message` 用 `guard.rs` 取出的 panic 文字。
   - 退出之后还拿着 `Session` 的：`status()` 照旧返回最后一次折叠出来的状态，不出错、不等；`send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`；`subscribe` 的流第一项就是 `Err(Stopped)`，然后结束。运行时句柄按编号查不到的会话是 `NotOpen`。
5. 一个会话同一时刻只有一个驱动循环：对已经打开的会话再 `open`，不管是本进程还是别的进程打开着，都返回 `Store(Locked)`（RT11）；命令行退出码 7。本进程里要共用就克隆 `Session`，或者用运行时句柄按编号发命令。
6. 主动关掉一个没结束的会话，Phase 1 不提供。Phase 2 加 `close`（`Session::close`，运行时句柄上按编号一个，没打开是 `NotOpen{id}`；不算在七个调用里，R15）：收尾和上面一样，只是订阅流正常结束、不带错误；关掉以后 `send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`，`message` 是固定的 `session closed`（RT11，见 ADR-0017）。
7. 崩在 `start` 建会话和落第一条事件之间：`start` 遇到编号已经在的会话不立刻报错，照常拿锁（被占是 `Locked`），拿到后读日志，空的当新会话接着开，不空才是 `Store(Exists{id})`；`open` 遇到空会话报 `Corrupt`。理由：不这样，崩在那一步的编号就永久不能用了，而自己定会话编号的调用方（工厂按任务编号开会话）会拿同一个编号重试（4.2）。

**状态里不放出错文字（3.6、I6）**
1. `StopCause = Cancelled | Crashed | Failed{class: FailClass}`（`state.rs`，`#[serde(tag = "type")]`），比事件里的 `InterruptCause` 少了 `Failed` 的 `message`。`StopWhy::Interrupted{cause: StopCause}`。
2. evolve 把 `Suspended{Interrupted{cause}}` 折成 `Stopped{Interrupted{cause 去掉 message}}`。事件里的 `InterruptCause`（`Failed` 带 `message`）不变。
3. 阶段是 `Stopped{Budget}` 或 `Stopped{Interrupted}` 时，`epoch` 一定等于让它停下的那条 `Suspended` 的 seq；参考模型查这一条。
4. I6 不留例外：把所有内容换成占位符，状态不变；参考模型查 I6 时不排除任何字段。
5. 理由：擦除是原地换内容（3.11）。状态里留着出错文字，正在跑的会话内存里的状态就会和重放出来的不一样。

**对外状态和停稳（3.3、3.6 的对照表、R15、RT7）**：`Model`、`Exec` → `Running`；`Stopped{Paused}` → `Suspended{Paused}`（还有事在收尾也一样）；`Stopped{Budget{kind}}` → `Suspended{Budget{kind}}`；`Stopped{Interrupted{cause}}` → `Interrupted{cause, of}`，`cause` 是 `StopCause`，`of = state.epoch`，就是让它停下的那条 `Suspended` 的 seq；`Ended` → `Ended`。`Settled` 要等“钩子跑完、信箱空、没有在跑的事”才发，带对外状态；对外状态不带出错文字，要出错文字的调用方用 `subscribe(of)` 取那条事件。
- `Settled` 什么时候发（RT7）：运行时记一个标记“欠一条停稳通知”：任何输入被接受（命令、effect 的回报、扩展和工具的 `emit`、运行时自己的内部输入；不管它产没产生事件）就置成欠。驱动循环每处理完一封信（不管这封信是被接受还是被拒）都检查一次：欠着，而且这时停稳了，就把标记清掉并发一条 `Settled{当前状态}`。所以重复 `request_id` 的 `send`（T1：接受但不产生事件）之后也发，同一个状态的 `Settled` 可能连着出现。被拒的输入自己不引出 `Settled`（它不置标记），但不妨碍补发之前欠的：最后一个回报被接受时信箱里正排着一个会被拒的 `cancel`，那一刻信箱不空所以没发，`cancel` 被拒之后的这次检查把它补上；`Cancel{Now}` 之后回来的回报被内核拒掉（T4）时，也靠这次检查发出。
- `start`、`open` 返回之前，第一步（落 `SessionStarted`，或 `Recover`）已经整个处理完，包括钩子 4 和那条 `Settled`；`subscribe` 补完落盘事件之后不补发 `Settled`（RT7、RT8）。
- 订阅流的两个只读取值（RT8），都是登记这次订阅那一刻、同一时刻取的：`head()` 是那一刻日志里最后一条已落盘事件的 seq；`settled()` 说那一刻会话是不是停稳的，是就给 `Some(那一刻的对外状态)`，不是就给 `None`（这一轮停稳时的那条 `Settled` 一定会到这个订阅上，除非先收到 `Lagged`）。不用对外状态是不是 `Running` 来判断：给暂停着的会话发消息只是排队，状态一直是暂停，可停稳的 `Settled` 照样会发。`head`、“停稳没有”连同状态、广播的发送端放在同一把锁后面；驱动停下时取走广播发送端也在这把锁里做。
- 等一条命令的结果（只有这一条规矩，RT8）：`send`、`resume`、`cancel` 成功时返回接受点（`Result<Seq, CallError>`），就是这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内，因它落的 `hook_failed` 也算在内；一条没落就是原来的最后一条）。调用方记“见过的最大 seq”，取读到的事件的 seq 和这条订阅的 `head()` 里大的；见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才是这条命令的结果，之前读到的丢掉。`Lagged` 重新订阅之后，新的 `head()` 一定不小于接受点，先看 `settled()`：`Some` 就已经停稳，`None` 就接着读到 `Settled`。一次等待里又发了被接受的命令（收到停止信号时发的 `cancel`），接受点取大的。命令行的 `Feed` 和 Phase 2 的 `agent` 工具都照这一条等。
- I10：落了 `Suspended` 或 `Ended` 之后、对应的 `Resumed` 之前，四种干活的 effect（`Prepare`、`CallModel`、`Gate`、`Exec`）都不发；`Abort` 不算（3.10）。
- I13：停稳分两类：好状态（`Idle`、等批准、`Stopped{Budget}`、`Stopped{Interrupted{Failed}}`、`Ended`）和被叫停的状态（`Stopped{Paused}`、`Stopped{Interrupted{Cancelled}}`、`Stopped{Interrupted{Crashed}}`）；被叫停的再给一个 `Resume{Continue}`，只等回报又能走到好状态（3.10）。

**命令行（第 7 节 C1、C3、C4 和退出码表）**
- SIGINT = `Cancel{Now}`，再来一次直接退出；SIGTERM = `Cancel{Graceful}`，再来一次 = `Cancel{Now}`；停稳后按正常退出码退出。
- Windows 上：Ctrl-C 等同 SIGINT；Ctrl-Break、关窗口、注销、关机等同 SIGTERM。信号的接法写在 `agent-cli/src/os_signals.rs`（C1、X26）。
- `--end` 发 `Cancel{End}`。`--resume <id> -p "话"` 先 `Send`：停在 `Paused` 或 `Interrupted` 就发 `Continue`；停在 `Budget` 带了 `--max-steps` 或 `--max-cost` 就发 `Resume{Budget}`（新上限，绝对值），没带退出码 5。只带了一个时，另一个沿用会话现在的上限（命令行从补发的事件里算：`SessionStarted.limits` 和之后每条 `Resumed{Budget}`）；命令行没有去掉上限的开关（C3）。
- `--session-id <id>`（C2）：不存在就用这个编号新开，已存在就等于 `--resume <id>`。Phase 2 起和 `--request-id` 配着用：同一个会话同一个编号第二次发，内核接受但不落事件，工厂重试不会开出第二个会话、也不会重复执行。Phase 2 的 `--agent` 碰到已有会话时只核对角色：和开会话时记下的一样就接着做，不一样（或那个会话没用角色）报用法错；角色的那段话只加在会话的第一条用户消息前面。
- 续会话时 `ask` 取这一次运行的权限档（`--profile` > 配置的 `profile` > `default`）里的值，不看会话当初用的档。理由：`ask` 说的是这一次运行有没有人能批准，两种取值都不会让没批准的工具跑起来（G6）。
- 打印：新开的会话从第 1 条打印；续开的会话只打印订阅之后的事件（按订阅流的 `head()` 分），不按事件上的时间分。报错每条一行写到 stderr，一律是 `openagent: <原文>`，配置错误也一样（第 7 节）。
- 退出码：0 停稳在 Idle，`--version`、`--help` 正常结束，`doctor` 没有 `fail`；1 用法或配置错（含命令行参数不是合法 UTF-8）、日志版本太新、`doctor` 有 `fail`、Phase 0 的包里还没做的命令；2 等批准；3 不再使用；4 已暂停；5 预算用完；6 被中断或出错；7 会话被别的进程占着；8 会话已结束。
- 预算参数：`--max-cost <数>` 是十进制的货币单位（例如 `2.5`），精确换成百万分之一（`cost_micros`），最多 6 位小数，多了报用法错；`--max-steps <整数>`。
- 其余几处（第 7 节）：命令叫 `openagent`；提示词只有短参数 `-p`；有 `--continue`；子命令 `openagent list <表>`、`openagent sessions`、`openagent doctor [--json]`，子命令前面写了只对对话有意义的开关是用法错（退出码 1）；`--debug` 把运行时的诊断（每件事的开始和结束、重试、钩子耗时）按行写到 stderr，不改 stdout 和退出码（见 ADR-0010 的 `Diagnostics`）。细节由命令行 spec 定。

## 3 候选

**A 保留“收尾中”状态：`Stopped{why, draining}`，收尾没完 `Continue` 拒绝 `StillStopping`**（v1.1）
- 是什么：内核记“还有在途的事”，收尾完之前不许继续。
- 好处：继续时不会有旧回报混进来。
- 代价：内核要知道在途的事何时结束，可丢掉的回报不落事件，这件事推不出来。
- 没选：被丢掉的模型回答不产生事件，`draining` 清不掉，`Continue` 永远被拒（第 4 节第 1 条）。

**B 收尾由驱动循环记，内核外拒绝 `StillStopping`**（内核通读评审 F2 的改法）
- 好处：内核不用记在途的事。
- 代价：驱动多一套“能不能继续”的判断，和内核的阶段表分两处写。
- 没选：基线不要 draining，也不要驱动层的 `StillStopping`：T12 没有“收尾没完就拒绝”，有在途的工具就等它们回来（N46）。

**C 每个 effect 带“这一步开始处的 seq”当身份**（内核模型评审 F3 的 `at`）
- 是什么：`Prepare`、`CallModel`、`Gate` 带 `at`，回报原样带回，`at` 不是当前这一步的就拒绝。
- 好处：同样能丢掉过期回报。
- 代价：哪些事件算“一步的开始”要另定一套。
- 没选：基线用 epoch（K2），并定 `Paused` 不改 epoch，让“做完这步再停”时在途的回答照常落盘（R1-4）。扩展随时可以落 `Custom` 事件，序号会在模型调用进行中往前走，“序号变了就算过期”会把正常的结果误判成过期。epoch 只在内核有意作废在途工作的那几种事件上才变（K2 列的：`SessionStarted`、`Paused` 以外的 `Suspended`、全部 `Resumed`），判断只有一次相等比较；它是状态里的一个整数，由事件折叠得到，不藏状态（总原则 1）。

**D 恢复时自动重跑结果不明的调用**
- 好处：用户少操心。
- 代价：做过一次的对外动作会做第二次。
- 没选：R1-2、I3；PRD 例 PROOF-02“结果不明的不重发”。

**什么都不做：保留 v1.1 的 T9–T14 和 `--stop`**
- 好处：命令行能直接点名停哪种。
- 代价：同候选 A；空闲时按一次 Ctrl-C 会话就再也不自己跑；`--stop` 对在跑的会话只会拿到退出码 7。
- 没选：见第 4 节。

## 4 理由和证据

1. “立刻停”赶上模型调用时会话卡死，验收 A2 过不了。〔review/kernel-read.md F2，blocker，人工推演〕严格实现下 `Continue` 永远是 `StillStopping`；照字面实现会收下过期的闸门结论。〔review/kernel-model.md F3，Python 参考模型的机器验证〕
2. v1.1 的 T12 按“最后一条”判断，停了再继续直接回 Idle，用户的消息没人回答（A2）。〔review/kernel-model.md F7，机器验证〕
3. 修正后的规则：80 万个状态、20 万次随机运行，零卡死（I13 的来源）。〔review/kernel-model.md 第 4 节，机器验证〕
4. 先落盘再动手、恢复只补 Unknown 不重跑：三种模式、全部运行零违规。〔review/kernel-model.md 第 7 节，机器验证〕
5. 空闲时 `Cancel{Now}` 原来无条件落 `Interrupted`，之后打字只排队不跑；等批准时来一个 Graceful 会让批准凭证作废。〔review/kernel-read.md F11。评审结论〕现在两处都拒绝 `NothingRunning`。
6. `--stop` 做不出来：别的进程拿不到写锁，只会得到 `Locked`；`Ended{Fatal}` 没有规则会产生。〔review/overeng.md 第 2 条〕工厂要“做完当前一步”和“急停”，只剩 `kill -9`。〔review/consumers.md 第 7 条〕
7. 退出码要能区分“已结束”和各类失败，`Settled` 要带 `Failed{class}`。〔review/consumers.md 第 10 条〕
8. 预算用完是暂停、给新上限（绝对值）能续；只在 `step()` 里查。〔基线 R1-5、K3；review/overeng.md 第 7 条；review/kernel-read.md F10〕

## 5 后果

- 好的：每种停在每个阶段的效果都有定义（T16 全表由参考模型生成）；停下后不会自己跑；崩溃后不重做对外动作。
- 坏的：
  - `Paused` 后马上 `Continue` 可能浪费一次模型调用。
  - 工具 2 秒内不响应取消就被记成 `Unknown`，要人或模型判断做没做成。
  - Phase 1–2 不能从另一个进程停一个在跑的会话，只能给那个进程发信号。
  - 用量有两种情况记不到（I14）：`Ended` 之后才回来的回报；进程崩溃时还在途的。
  - 要出错文字的调用方多一次 `subscribe(of)`。
  - 驱动停了以后，`head()`、`settled()` 照同样的规矩取（快照还在）：停下时还欠着一条 `Settled` 就是 `None`，调用方接着读流会读到 `Stopped`，按出错处理；不许因为驱动停了就一律给 `Some`。理由：一轮中途停下时还欠着通知，一律给 `Some` 会让等结果的调用方把它当成停稳（RT8、N122）。
- 对后面 phase：Phase 2 子 agent 的父子停法照这套（P2-A，ADR-0008）；Phase 3 看门用 `Cancel{Now}`（P3-6），全部停下不发 `Cancel{Now}`（P3-B）：已经开始执行的调用不打断，跑完为止；要立刻打断某个会话，对它发 `Cancel{Now}`（P3-4）。
- 改掉的旧决定：
  - N46：`Graceful` 不作废在途的事，`Now` 把没开始的记 `Skipped`，空闲和等批准时拒绝，没有“收尾中”。
  - N47：预算两种、绝对值；`Ended` 没有 `Fatal`；没有 `Abort{Call}`。
  - 去掉 `--stop`（C1）；退出码 3 不再使用、`Ended` 用 8（第 7 节退出码表、N39）。
  - 拒绝原因去掉 `StillStopping`、`NoSuchWait`，加 `NothingRunning`、`AlreadyStopped`、`Stale`（T16）。
  - 状态和对外状态原来带 `Failed{class, message}`，现在只带 `class`，对外状态另带 `of`（3.3、3.6）。
  - 过期的回报原来连用量一起丢，现在按 U 只落 `Usage`；不变量从 13 条变成 14 条（I14）；`PrepareFailed` 加 `usage`，T2 改成先落 `Usage`（T2、T2b）。
  - 驱动循环退出原来写“只有落盘失败（R13）会让它退出”“订阅者收到错误”，Store panic 时“驱动任务结束”，没说算哪种退出、怎么收尾；后来定成两种（落盘失败、驱动 panic），没说会话被丢掉时退不退；现在退出三种、收尾一套、顺序定死，之后各调用返回什么写明。理由：两句话对不上；订阅流结束后要能立刻重新 `open`；会话被丢掉时不退出，写锁和 MCP 服务的进程要等进程退出才放（N120、N121、N136）。
  - 本进程里再 `open` 一个打开着的会话原来没定（原来只写“跨进程是 `Locked`”）；现在一律 `Locked`（RT11、N120）。
  - `start`、`open` 起驱动的第一步落盘失败时，原来不等收尾就把错误返回，从表里去掉也只按编号；现在等收尾做完才返回，表项带代号、去掉之前核对。理由：调用方紧接着重开同一个编号，原来可能碰到还没放掉的锁，或者刚放进表里的新表项被旧驱动的收尾删掉，那个会话还活着、拿着写锁，却再也查不到（RT11、N122）。
  - 驱动中途落盘失败时，原来先把 `Failed(Stopped)` 回给那条命令再收尾；现在不直接回，调用方等收尾做完才拿到。`start`、`open` 的调用没做完就被调用方丢掉时，原来占位没人去掉（future 被丢掉不走出错的分支）；现在由占位守卫去掉。理由：两处都会让调用方紧接着的 `open` 碰到 `Locked`，前一处看调度、后一处一直到进程重启（RT11、N122）。
  - `Settled` 原来只写“停稳了才发”，没说重复的 `request_id` 之后发不发；现在每个被接受的输入之后都发。理由：工厂用同一个 `request_id` 重试时要能等到一条 `Settled`（RT7、N120）。
  - `Settled` 后来又写成“被拒绝的输入不发”；现在是“欠一条”的标记、每处理完一封信都检查，被拒的输入自己不引出 `Settled`，但不妨碍补发之前欠的。理由：照原来的写法，信箱里排着一个要被拒的命令时会漏发，等的人挂住（RT7、N122）。
  - `send`、`resume`、`cancel` 原来返回 `Result<(), CallError>`，调用方只能等“下一条 `Settled`”；现在返回接受点 `Result<Seq, CallError>`，按上面那一条规矩等。理由：`Settled` 不带归属，只等“下一条”会把别的输入引出的 `Settled` 当成自己的（RT8、N122）。
  - 订阅流原来没有 `head()`、`settled()`，命令行的草稿按事件上的时间分补发的历史和新事件，`Lagged` 之后看 `status()`；现在用这两个取值。理由：时钟一调就错；看 `status()` 有竞态；Phase 2 的 `base` 原来没有来源（RT8、N122）。
  - Phase 2 的 `--agent` 碰到已有会话，原来写成一律报用法错；现在只核对角色（和开会话时记下的一样就接着做；不一样，或那个会话没用角色，报 `--agent only applies to a new session`）。理由：工厂每次都带 `--agent`，工人崩了用同一条命令重提（C2、R2-5），原来的写法重提一定失败。角色的那段话只加在会话的第一条用户消息前面，所以重提不会多加一遍（N122）。
  - `start` 遇到编号已经在的会话原来直接报 `Exists`；现在日志为空的接手（见第 2 节“崩溃和恢复”第 7 条，N122）。
  - 续预算时只带一个上限，原来草稿是另一个变成不限；现在沿用会话现在的上限（C3、N122）。
  - I10 原来只管 `Exec` 和 `CallModel`，现在四种干活的 effect 都管；规则没改。理由：停下之后再发 `Prepare` 可能触发压缩、再发 `Gate` 会重跑钩子（N114）。I13 原来写“没有 Cancel、没有崩溃时都能走到好状态”，没说被叫停之后的状态算什么；现在分两类（N111）。
  - 命令原来叫 `agent`，改名 `openagent`；退出码 0 和 1 加了 `--version`、`--help`、`doctor` 和 Phase 0 还没做的命令（第 7 节、N119）。Windows 的信号原来没写（C1 只写了 SIGINT、SIGTERM），现在 Windows 从 Phase 0 起正式支持（N119）。

## 6 什么时候重新考虑

1. 成绩表或日志显示 `Paused` 后 `Continue` 浪费的模型调用占比明显：重议 `Paused` 时要不要让在途的回答在继续后仍可用。
2. 某类工具经常超过 2 秒才响应取消、产生大量 `Unknown`：先调 `abort_grace_ms`，再议。
3. Phase 1–2 的调用方确实要跨进程停会话（Phase 3 宿主接口之外）：重议 `--stop`。
4. 向量或模拟测试发现某个阶段停不下或续不上（I13 失败）：改规则，补向量。

## 7 没定的
没有。原来那一条（过期回报带的 `Usage` 一起丢）已由规则 U、I14、T2 的新顺序和 `PrepareFailed.usage` 定（见第 2 节“过期回报的用量”）。参考模型已照此改，并加了 I14 检查（`model/README.md` 第 6 节第 3 条）。
