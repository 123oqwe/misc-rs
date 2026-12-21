# 05 驱动循环、执行器、钩子、装配和恢复 {#runtime-driver}

结论：
- 一个会话一个驱动任务、一个信箱。驱动循环只管：收信、`decide`、落盘、折叠、发布、调钩子 4、派发 effect、中止、停稳、收尾。
- 四个执行器各一个文件 `effects/{prepare,model,gate,exec}.rs`，签名都是 `async fn(ctx: EffectCtx, effect: Effect) -> Input`，不经驱动、不要真内核规则就能单测（要内核的 `view`、`truncate` 两个纯函数）。
- 每个发出去的 effect 恰好回一个输入（{#once}）。
- 接口、上下文、七个调用、`Update` 流的约定在 `04-runtime-contracts.md`。依据：`docs/02-architecture.md` 第 4 节、3.8、3.9、第 5 节、第 9 节 SEC12。

## 1 执行器的上下文 EffectCtx {#effect-ctx}

驱动每发一个 effect，就把一份 `EffectCtx` 克隆交给执行器。类型在 `src/effect_ctx.rs`（冻结，不归任何卡）。字段（全部 `pub`，`#[derive(Clone)]`、`#[non_exhaustive]`）：

| 字段 | 类型 | 驱动填什么 |
|---|---|---|
| `session` | `SessionId` | 会话编号 |
| `store` | `Arc<dyn Store>` | 会话的存储 |
| `env` | `Arc<dyn Env>` | 会话的 Env |
| `log` | `Arc<Vec<Event>>` | 发这个 effect 那一刻的整份日志（含刚落的这一批）。只许经 `agent_kernel::view`、`find_call`（{#gate}）和“从后往前按事件种类找”（{#prepare} 第 3 步找最后一条 `Usage`）这三种用法读，不许按下标取（不许假定 `log[i]` 的 seq 是 `i + 1`）。原因：以后长会话可能只留最后一次压缩边界之后的部分（更早的从 Store 读），守住这条，那次改动不用动执行器 |
| `state` | `Arc<State>` | 同一刻折叠出的状态 |
| `system` | `String` | 装配好的系统提示词 |
| `tools` | `Arc<BTreeMap<String, ToolSlot>>` | 这次装配的全部工具，键是工具名（`spec().name`） |
| `extensions` | `Arc<Vec<ExtSlot>>` | 扩展，按 `names.extensions` 的顺序 |
| `compactor` | `Arc<dyn Compactor>` | 压缩器 |
| `provider` | `Arc<dyn Provider>` | 当前模型条目的 `protocol` 对应的 Provider |
| `model` | `String` | 当前模型条目名 |
| `entry` | `ModelEntry` | 当前模型条目 |
| `models` | `Arc<Table<ModelEntry>>` | 全部模型条目 |
| `secrets` | `Arc<dyn Secrets>` | 秘密来源 |
| `effort` | `Option<Effort>` | `names.effort` 解析出的档位 |
| `model_caller` | `ModelCallerFactory` | 给一个取消信号，造一个 `ModelCaller`（压缩器用） |
| `rt` | `RuntimeHandle` | 运行时句柄（交给 `ToolCtx.rt`） |
| `updates` | `broadcast::Sender<Update>` | 发 `Progress` 给订阅方的口；由 `driver::spawn` 换成会话自己的 |
| `diagnostics` | `Option<Arc<dyn Diagnostics>>` | 诊断出口，`None` 不写 |
| `cancel` | `CancelToken` | 这一代的取消信号（{#driver} 第 11 步） |
| `abort_grace_ms` | `u64` | 中止宽限，默认 2000 |
| `truncate` | `TruncateLimits` | 截断上限 |
| `ask` | `AskMode` | `SessionConfig.ask` 或 `Overrides.ask` |
| `redacts` | `bool` | 装配结果里有扩展声明 `redacts` |

两个小类型和一个别名（同在 `src/effect_ctx.rs`）：
- `ToolSlot{tool: Arc<dyn Tool>, emit: Emitter}`：`emit` 已经带好 `owner`（工具表里的工具是工具名，扩展交出的工具是扩展名）。
- `ExtSlot{name: String, ext: Arc<dyn Extension>, timeout_ms: u64}`：`name` 是名字表里的键，`timeout_ms` 是钩子时限（{#hooks}）。
- `ModelCallerFactory = Arc<dyn Fn(CancelToken) -> ModelCaller + Send + Sync>`。

测试件 `testkit::effect_ctx(env, store) -> EffectCtx` 的默认值：`session` = `test-session`；`log` 空；`state` = `State::new()`；`system` 空串；`tools`、`extensions` 空；`compactor` 是一个总回 `Ok(None)` 的压缩器；`provider` 是 `FakeProvider::new(vec![])`；`model` = `fake`；`entry` 是 `testkit::model_caller` 文档里那个假条目；`models` 空表；`secrets` 对任何引用回 `fake-key`；`effort` = `None`；`model_caller` 对任何信号都造 `testkit::model_caller(那个空的 FakeProvider)`；`rt` 什么都不连；`updates` = `broadcast::channel(1024).0`（测试用 `ctx.updates.subscribe()` 看进度）；`diagnostics` = `None`；`cancel` 永不触发；`abort_grace_ms` = 2000；`truncate` = `{max_lines: 2000, max_bytes: 51200}`；`ask` = `Suspend`；`redacts` = `false`。测试按需改字段。

## 2 驱动循环 {#driver}

驱动在 `driver.rs`：会话对外的那一半 `Core`（`Session` 里放的就是 `Arc<Core>`）、起驱动的 `spawn(DriverStart)`、循环本身。

`DriverStart` 的字段：`ctx: EffectCtx`（`log`、`state` 是起驱动前的日志和折叠结果）、`lock: WriterLock`、`mailbox: mpsc::Sender<Mail>`、`inbox: mpsc::Receiver<Mail>`、`started: Option<Event>`（`start` 给 `SessionStarted`，`open` 给 `None`）、`inputs: Vec<Input>`（第一步依次处理的输入）、`clock: Arc<dyn Clock>`、`on_exit: Box<dyn FnOnce() + Send>`（`Runtime` 用它把会话从表里去掉）。信箱容量 64。

测试件 `testkit::spawn_session(ctx, lock, started, inputs, clock) -> Result<Session, RuntimeError>`：建容量 64 的信箱，`on_exit` 什么都不做，调 `driver::spawn`。驱动卡的测试经它起会话，不经 `Runtime`。

`Mail::Command` 的回复口是 `oneshot::Sender<Result<Seq, CallError>>`：接受时回接受点（第 10.4 步），拒绝时回 `Rejected`。驱动停了不回：回复口随驱动丢掉，调用方按 `send` 第 3 步等收尾做完再拿到 `Failed(Stopped{message})`。

快照：`Core` 共享的那一半里有一把同步锁（不跨 `.await` 拿着），锁后面放三样，只在这把锁里一起读、一起改：
- 日志：到现在为止发布过的全部事件。
- 状态：这份日志折叠出的 `State`。
- 标记“欠一条停稳通知”（`bool`，下面写成“欠”和“不欠”）：有被接受的输入还没处理到停稳、那条 `Settled` 还没发，就是欠。

广播的发送端不放在这把锁后面，但“取走它”（第 14.3 步）和“看它还在不在”（{#subscribe} 第 2 步）都在这把锁里做（两把锁都要拿时，先拿快照锁）。所以“驱动停没停”和日志、状态、标记是同一时刻看的。驱动停了以后快照还在，照常读。

起驱动（`spawn`）：
1. 建会话自己的广播 `broadcast::channel(1024)`，发送端放进 `Core`，也换掉 `ctx.updates`。建 `Core`：快照（日志、状态取 `ctx.log`、`ctx.state`，标记是欠）、停止原因（空）、“收尾做完”的信号（`tokio::sync::watch::channel(false)` 的发送端，第 14.5 步置成 `true`）、信箱的发送端、一份 `ctx`（`send` 的内容入口用）。
2. 起一个 tokio 任务。外层 = `guarded(循环体, None)`；循环体先做第一步：
   1. `started` 有值：直接 `append(id, 0, [started])`（不经 `decide`），然后折叠、发布、钩子 4（同第 9、10.1、10.2 步）。
   2. 依次处理 `inputs` 里的每个输入，同第 6–11 步，没有回复口。被拒绝的只写诊断（同第 7 步的诊断），接着处理下一个；第一步里每个输入之后不做第 12 步。
   3. 第一步里任何一次 `append` 失败：告诉 `spawn` 失败（`Store(e)`），走收尾（`message` 同第 8 步）。
   4. 都做完：做一次第 12 步，告诉 `spawn` 成功，进入循环。因为标记一开始就是欠，第一步做完时：停稳了 → 已经发过那条 `Settled`（这时还没有订阅方，没人收到），标记是不欠；没停稳 → 标记还是欠，之后循环的第 12 步补发。
   5. 第 2.3、2.4 步告诉 `spawn` 结果的时候它已经不在等了（它的 future 被调用方丢掉，结果通道的接收端没了）：不管，照常往下做。成功的那种接着进循环，第 4 步收到 `None`（`Core` 随那个 future 丢掉了）就退出。
3. `spawn` 等第一步的结果：成功 → 返回 `Session`；失败（第 2.3 步）→ 等收尾做完，返回 `Err(Store(e))`；第一步里 panic（结果通道断了）→ 等收尾做完，返回 `Err(Stopped{message})`（`message` 同第 13.3 步）。`spawn` 的“等收尾做完”是等驱动任务的句柄结束（第 13、14 步全部做完）；`Core` 的方法等的是“收尾做完”的信号（第 14.5 步），两种等到的是同一件事。所以 `spawn` 返回失败的那一刻：写锁已经放掉，`on_exit` 已经调过，诊断 `driver stopped: <message>` 已经写了。

循环（每收一封信做一遍；不管信里的输入被接受还是被拒绝，最后都走到第 12 步）：
4. `inbox.recv()`。`None`（所有发送端都没了）→ 停，`message` = `the session was dropped`。
5. 信是 `Done{input}`：在途计数减 1。
6. `step = decide(&state, input, clock.now_ms())`。
7. `Rejected(r)`：命令回 `Err(CallError::Rejected(r))`（回报没有回复口）；写诊断 `input rejected <输入变体名>: <r 的 Debug>`。不碰标记，跳到第 12 步。命令被拒、回报被拒都一样。
8. `Accepted{events, effects}`，`events` 不空：`store.append(id, state.last_seq, &events)`。失败 → 停，`message` = `could not write the session log: <StoreError 的 Debug>`；这个命令的回复口不回，随循环体丢掉，它的调用方等收尾做完后拿到 `Err(Failed(Stopped{message}))`（`send` 第 3 步）。理由：先回再收尾的话，调用方拿到错误就去重新 `open`，可能碰到还没放掉的锁和还没去掉的表项。`events` 空：不调 `append`，接着第 9 步。
9. 折叠：`state = events` 依次 `evolve`（`events` 空时 `state` 不变）。`effects` 里有 `Abort` 就在这里取消这一代、换一个新的 `CancelSource`、写诊断 `effect abort`。
10. 发布，按这个顺序：
    1. 进快照锁，在同一个临界区里做完：把标记置成欠；`events` 不空时，把事件接到快照日志、快照状态换成 `state`、每条事件发一条 `Update::Event`（不等，没有订阅方就丢）。`events` 空（例如重复 `request_id` 的 `send`）也要进锁置标记。
    2. 钩子 4：按 seq 逐条事件，每条按扩展顺序逐个调、等它（{#hooks}）。失败收集起来。`events` 空时不调。
    3. 每个失败依次当一个内部输入 `CustomEmit{owner: "runtime", kind: "hook_failed", data}` 处理：第 6、8、9、10.1、10.2 步（它的钩子 4 失败只写诊断，不再记）。它被拒绝（会话已 `Ended`）只写诊断，不碰标记。
    4. 命令回 `Ok(state.last_seq)`：这时日志里最后一条已落盘事件的 seq，叫“接受点”。这个输入自己落的事件、第 10.3 步因它落的 `hook_failed` 都算在内；这个输入一条没落就是原来的最后一条。所以 `send` 返回时：事件已落盘、订阅方已收到、钩子 4 已调完。回报（`Done`）没有回复口，不回。
11. 派发 effect，按 `effects` 的顺序：
    1. `Abort`：已经在第 9 步做过，这里跳过。不回输入。
    2. 别的：克隆 `ctx`，`log` = 快照里的日志、`state` = 当前状态、`cancel` = 这一代的信号；放进 `JoinSet` 跑：`guarded(执行器(ctx, effect), None)`，`Err(Panicked{m})` 换成 {#once} 表最后一列的输入，`Err(Cancelled)` 换成同一列、文字换成 `the runtime is shutting down` 的输入；把输入作为 `Done` 寄回信箱（任务开始时就拿好一个发送端：由驱动的弱发送端 `upgrade` 得到）。在途计数加 1。`upgrade` 升不上来（所有 `Session` 克隆和表项都没了，这时也没有别的在途任务）→ 这个 effect 和它后面的都不派发，接着第 12 步；下一次第 4 步收到 `None`，照“会话被丢掉”退出。日志停在半路，下次 `open` 由 `Recover` 收拾。
    3. 回收 `JoinSet` 里已经做完的任务（`try_join_next`）。
12. 停稳检查：进快照锁，标记是欠、在途计数是 0、`inbox.is_empty()` 三条都成立 → 在同一个临界区里把标记置成不欠，并发 `Update::Settled{status: status(&state)}`。有一条不成立就什么都不做（标记原样留着，等之后哪封信处理完再查）。

为什么用标记，不用“这封信被接受、信箱又空了才发”：
- 旧写法会漏发。例：最后一个 effect 回报（例如没有工具调用的 `ModelDone`）被接受时，信箱里正排着一个会被拒的命令（例如空闲会话收到的 `cancel`，内核拒成 `NothingRunning`）。处理回报时信箱不空，不发；处理那个命令时它被拒，又不查。这一轮的 `Settled` 永远不来，等它的调用方挂住。现在：回报被接受时置了欠，那个命令被拒后照样走第 12 步，这时还欠着、在途数是 0、信箱空了，就把这一轮的 `Settled` 补发出来。
- `Cancel{Now}` 之后被中止的模型调用回来，回报因 epoch 作废被拒（`Stale`）：`Cancel{Now}` 被接受时置了欠，可那时在途数不是 0，不发；回报被拒后在途数变成 0，第 12 步发出这一轮的 `Settled`。同一条规矩，不另外处理。
- 被拒的输入自己不引出 `Settled`：会话停稳着（标记不欠）时来一个被拒的命令，第 12 步什么都不发。
- 标记、事件、`Settled` 都在快照锁里改，`subscribe` 也在这把锁里读标记（{#subscribe}），所以订阅不会插在“已经停稳”和“发出那条 `Settled`”之间。

规矩：
- 信箱先进先出；命令和回报按到达的先后处理。钩子 4 跑着时不收别的信；同一批里的 `Abort` 在钩子 4 之前就执行。
- `Core` 分两半：信箱的发送端，和一个共享的 `Arc`（快照、停止原因、“收尾做完”的信号、广播发送端、`ctx`）。驱动任务只拿共享的那一半，不拿 `Core` 本身；信箱它只留弱发送端（`downgrade`），给 effect 任务派发时才 `upgrade` 一个。所以所有 `Session` 克隆和运行时的表都丢掉、也没有在途的事时，第 4 步收到 `None`，驱动退出。
- `Ended` 之后不退出：之后的输入由内核拒成 `Ended`。
- `Settled` 不带归属：同一个状态可能连着发几次（例如扩展在会话空闲时 `emit`，被接受就欠一条、随即发出）。调用方等命令的结果照 {#wait}。

退出和收尾（落盘失败、第 4 步、驱动 panic 三种走同一个顺序）：
13. 循环体自己做（panic 时这几样随任务一起丢掉，效果相同）：
    1. 中止在途的事：取消这一代的信号，`JoinSet::shutdown().await`。
    2. 丢掉 `WriterLock`（放锁）和驱动手里的 `ctx`（工具、扩展的引用跟着丢，MCP 服务的连接随最后一个引用关掉）。
    3. 返回 `message`。panic 时外层拿到 `GuardFail::Panicked{message: m}`，`message` = `the session driver panicked: <m>`。Store 的 panic 就是这一种。外层拿到 `GuardFail::Cancelled`（运行时正在关）时 `message` = `the runtime is shutting down`。外层不设时限，没有 `TimedOut`。
14. 外层做：
    1. 写诊断 `driver stopped: <message>`。
    2. 调 `on_exit`（按代号从运行时的表里去掉，{#assemble}）。
    3. 进快照锁，在同一个临界区里做完：在 `Core` 里记下 `message`，取走并丢掉 `Core` 里的广播发送端。从这一刻起新的 `subscribe` 看到的就是“驱动已停”（{#subscribe} 第 2 步）。
    4. 取走并丢掉 `Core` 里那份 `ctx`（它的 `updates` 是同一个广播的最后一个发送端）。到这里驱动和 `Core` 手里的发送端都没了。第 13.1 步中止的执行器任务里，`guarded` 另起的那一层任务只是被请求中止，还有正在过内容入口的 `send`：它们手里的 `ctx` 克隆丢掉之后，订阅流才把已经发出的更新交完、收到 `Err(Stopped{message})`、然后结束。流结束一定在第 14.3 步之后（广播的发送端那一步才取走），也就在第 13.2、14.2 步之后，所以流一结束就能重新 `open`。
    5. 把“收尾做完”的信号置成 `true`（`send_replace(true)`）。回复口在第 13 步随循环体丢掉的命令（正在处理的那一个、还排在信箱里的那些）这时返回 `Failed(Stopped{message})`。

`Core` 的方法（`Session` 的五个方法原样转给它；`send`、`resume`、`cancel` 的返回值都是 `Result<Seq, CallError>`）：
- `send(inbound, request_id) -> Result<Seq, CallError>`：
  1. 已停 → `Err(Failed(Stopped{message}))`。
  2. 内容入口：`ingest(ctx, ContentSource::Inbound{origin: inbound.origin.clone()}, inbound.content)`，`ctx` 用快照里最新的状态。`Withheld{message}` → `Err(Failed(Withheld{message}))`；`Store(e)` → `Err(Failed(Store(e)))`。
  3. 寄 `Command{input: Send{inbound(内容换成第 2 步的结果), request_id}, reply}`。寄不出去或回复口断了 → 等收尾做完，返回 `Err(Failed(Stopped{message}))`。等收尾做完 = 等“收尾做完”的信号变成 `true`（`subscribe()` 之后 `wait_for(|done| *done)`；发送端没了也算做完）；`message` 取 `Core` 里记下的停止原因。所以 `send`、`resume`、`cancel` 返回 `Failed(Stopped)` 的那一刻，写锁已经放掉、`on_exit` 已经调过（和 `spawn` 第 3 步一样），调用方接着就能重新 `open`。
  4. 返回回复：接受是 `Ok(接受点)`（第 10.4 步），拒绝是 `Err(Rejected(r))`。落盘失败（第 8 步）驱动不回复，走第 3 步“回复口断了”那一路。调用方怎么等这条命令的结果见 {#wait}。
- `resume(cause) -> Result<Seq, CallError>`、`cancel(mode) -> Result<Seq, CallError>`：同 `send` 的第 1、3、4 步，输入是 `Resume{cause}`、`Cancel{mode}`。
- `subscribe(from) -> UpdateStream`：{#subscribe}。
- `status() -> Status`：`agent_kernel::status(&快照里的状态)`。不等、不出错；停掉之后是最后一次折叠出的状态。

## 3 Prepare 执行器 {#prepare}

`effects/prepare.rs`：`prepare(ctx, Prepare{epoch, force, cuts}) -> Input`。

1. 写诊断 `effect start prepare epoch=<epoch>`。
2. 下面第 3–7 步是“工作”，和取消信号赛跑：工作先做完用它的结果；`ctx.cancel` 先触发就用 tokio 的时钟（`tokio::time::sleep` 或 `timeout`，暂停时钟的测试能直接快进）再等工作最多 `ctx.abort_grace_ms` 毫秒，等到了用它的结果，等不到丢掉工作、回 `PrepareFailed{epoch, message: "cancelled", usage}`：`usage` 取压缩已经拿到的用量（第 4 步成功时的 `d.usage`），压缩还没回来就是 `None`。
3. 造 `CompactCtx`：`session`；`cuts`、`force` 取 effect 的；`view` = `messages(&ctx, ctx.state.last_seq)`（{#model} 第 3 步的函数）；`model` = `(ctx.model_caller)(ctx.cancel.clone())`；`usage` = 从日志末尾往前找到的第一条 `call` 为 `None` 的 `Usage` 事件的内容；往前找的路上先碰到 `Compacted` 就停，算没有（`None`）；找不到也是 `None`。理由：最后一次压缩之前的用量说的是压缩前的上下文（紧挨在 `Compacted` 前面的那条还是压缩器自己那次调用的用量，T2 先落 `Usage` 再落 `Compacted`），拿它判断会让刚压过的会话再压一次。
4. 压缩：`guarded(compactor.maybe_compact(&cctx), None)`：
   - `Ok(Ok(Some(d)))` → `compaction = Some(Compaction{upto: d.upto, summary: d.summary, labels: 空})`，`usage = d.usage`。
   - `Ok(Ok(None))` → `compaction = None`，`usage = None`。
   - `Ok(Err(e))` → 回 `PrepareFailed{epoch, message: "compaction failed: <e.message>", usage: e.usage}`。
   - `Err(Panicked{m})` → 回 `PrepareFailed{epoch, message: "the compactor panicked: <m>", usage: None}`。
   - `Err(Cancelled)` → 回 `PrepareFailed{epoch, message: "the runtime is shutting down", usage: None}`。
5. 钩子 1：按 `ctx.extensions` 的顺序，每个 `guarded(ext.before_model(&hook_ctx), Some(timeout_ms))`，`hook_ctx = HookCtx{session, state: ctx.state, env}`：
   - 成功 → 每条草稿的 `origin` 换成 `Origin::Extension{name: 这个扩展的 name}`，按顺序接到 `injected` 后面。
   - 出错（`Err`、panic、超时、被取消）→ 不再调后面的扩展，回 `PrepareFailed{epoch, message: <{#hooks} 的出错原文>, usage: 第 4 步的 usage}`。
6. 注入的每条消息过内容入口：`ingest(&ctx, ContentSource::Inbound{origin}, content)`，结果换回 `content`。`Withheld{message}` → 回 `PrepareFailed{epoch, message, usage}`；`Store(e)` → 回 `PrepareFailed{epoch, message: "storage error: <e 的 Debug>", usage}`。
7. 回 `Prepared{epoch, force, injected, compaction, usage}`。
8. 写诊断 `effect done prepare epoch=<epoch> -> <Prepared 或 PrepareFailed> in <毫秒> ms`（所有出口都写）。`<毫秒>` 是从第 1 步起用 `tokio::time::Instant` 量的耗时（`as_millis()`），不用 `std::time::Instant`，所以暂停时钟的测试里是 0。

要点：
- 压缩器每次都调，要不要压它自己判断（`force` 为真时必须压）。
- 钩子 1 看到的 `HookCtx.state` 是发 `Prepare` 时的状态；看不到压缩的结果和前面扩展注入的内容（`HookCtx` 没有视图字段，Phase 1 不加）。扩展要记的东西经自己的 `Custom` 事件落盘，重开时从 `AssembleCtx.own_events` 拿回。写 `Custom` 的口只有一个：扩展在 `assemble` 交出的工具，它的 `ToolCtx.emit`（`owner` 是扩展名，{#assemble} 第 3 步）；钩子的上下文没有写事件的口。
- 注入以落盘为准：内核 T2 的切点不合法、强制压缩没结果两种情况会丢掉注入的消息。扩展不要在内存里记“注入过了”，要看日志里有没有自己的 `Inbound(origin=Extension)`（钩子 4 会收到）。
- 第 5 步的超时 `timeout_ms` 取 `ExtSlot.timeout_ms`。

## 4 CallModel 执行器 {#model}

`effects/model.rs`：`model(ctx, CallModel{epoch, upto}) -> Input`，另有两个包内函数：`pub(crate) fn messages(ctx: &EffectCtx, upto: Seq) -> Vec<ModelMessage>`（`Prepare` 也用）、`pub(crate) async fn load_images(blobs: &Blobs, entry: &ModelEntry, messages: &[ModelMessage]) -> BTreeMap<String, Arc<Vec<u8>>>`（`LiveModelLink` 也用，{#links}）。

1. 写诊断 `effect start model epoch=<epoch> upto=<upto>`。
2. 下面第 3–7 步是“工作”，和取消信号赛跑：工作先做完用它的结果；`ctx.cancel` 先触发就用 tokio 的时钟（`tokio::time::sleep` 或 `timeout`）再等工作最多 `ctx.abort_grace_ms` 毫秒，等到了用工作的结果，等不到丢掉工作、回 `ModelFailed{epoch, class: Cancelled, message: "cancelled", usage: None}`。
3. `messages(&ctx, upto)`（4.5 第 2–4 步）：对 `agent_kernel::view(&ctx.log, upto)` 的每一项：
   - `Summary{upto, summary}` → `ModelMessage::Summary{upto, summary: 换块(summary)}`。
   - `Inbound{seq, origin, content}` → `ModelMessage::Inbound{seq, origin, content: 换块(content)}`。
   - `Assistant{seq, content}` → `ModelMessage::Assistant{seq, content: 换块(content)}`。
   - `ToolResult{seq, call, status, content}` → `ModelMessage::ToolResult{seq, call, status, content: [前缀(status)] + 换块(content)}`。
   - 换块：`Ref{blob, preview: Some(p)}` → `Text{text: "<p>\n[full content: blob:<blob.hash>, <blob.len> bytes; read it with the read tool]"}`；`Ref{blob, preview: None}` → `Text{text: "[full content: blob:<blob.hash>, <blob.len> bytes; read it with the read tool]"}`；`Gone{reason}` → `Text{text: <占位话>}`；别的块原样（`Image` 原样）。
   - 占位话：`Redacted` → `[content removed by a filter]`；`NotKept` → `[content was too large to keep]`；`Erased` → `[content erased at the user's request]`；`Withdrawn` → `[content withdrawn by its source]`。
   - 前缀（一个 `Text` 块）：`Ok`、`Error` 不加；`Denied` → `[The call was not run: permission was denied.]`；`Skipped` → `[The call was not run: the run was stopped first.]`；`Unknown` → `[The call was started, but its outcome is unknown. It may or may not have taken effect. Check before retrying.]`。

   第 5 步要用的 `load_images(blobs, entry, messages)`，按这个顺序：
   1. `entry.caps.images` 为假 → 返回空表，一个内容块都不读。
   2. 为真：按 `messages` 的顺序、每条消息里块的顺序，找出每个 `Block::Image{blob}`（`Summary.summary`、`Inbound.content`、`Assistant.content`、`ToolResult.content` 里的都算）。同一个 `blob.hash` 只处理第一次遇到的那个，后面的跳过（同一个 hash 只读一次）。收出来的表是空的就返回空表，不读日志。
   3. 先调一次 `blobs.refs().await` 读一遍日志，出错就返回空表；然后对每个 hash 从 `refs` 里取引用，调 `blobs.get_ref(&blob, None).await`。`Ok(BlobRead::Bytes(b))` → 表里放 `hash → Arc::new(b)`；`Ok(BlobRead::Gone(_))`、`Err(_)` → 不放，不报错，接着处理下一个。
   4. 返回这张表。读不到的图片不让调用失败：Provider 见表里没有这个 hash，就把这张图换成占位行（`07-std-providers.md#images`）。
4. `tools` = `ctx.tools` 按键的顺序，每个 `slot.tool.spec()`。
5. `(sink, rx) = DeltaSink::channel(256)`。`images = load_images(&Blobs::new(ctx.store.clone(), ctx.session.clone()), &ctx.entry, &messages).await`。`req = ModelRequest{sink, model: ctx.model, entry: ctx.entry, models: ctx.models, secrets: ctx.secrets, effort: ctx.effort, system: ctx.system, tools, messages, images}`。
6. 同时做两件事，直到第一件做完：
   - `guarded(provider.stream(req, ctx.cancel.clone()), None)`；
   - 从 `rx` 取增量转发：`Text{text}` → `ctx.updates` 发 `Progress::ModelDelta{text, thinking: false}`；`Thinking{text}` → `thinking: true`；`Retry{attempt, class, delay_ms}` → 写诊断 `model retry: attempt <attempt>, class <class>, delay <delay_ms> ms`，并发 `Progress::Warning{message: "model call failed (<class>); retrying in <秒>s (attempt <attempt>)"}`。
   - 第一件做完后，把 `rx` 里已经到的增量不等待地取完（`select!` 带 `biased`，另一路是立刻就绪的分支），再往下走。不要等通道关闭：`FakeProvider` 留着请求的克隆，通道不会关。
   - `<class>` 是 `FailClass` 序列化的名字（`Transient`、`Overloaded` 这种）。`<秒>`：`t = (delay_ms + 50) / 100`，写成 `<t / 10>.<t % 10>`（1500 → `1.5`，250 → `0.3`，0 → `0.0`）。
7. 结果：
   - `Ok(Ok(r))` → `ModelDone{epoch, upto, content: r.content, stop: r.stop, usage: r.usage, model: ctx.model, served_by: r.served_by, labels: 空}`。
   - `Ok(Err(e))` → `ModelFailed{epoch, class: e.class, message: e.message, usage: e.usage}`。
   - `Err(Panicked{m})` → `ModelFailed{epoch, class: Invalid, message: "the provider panicked: <m>", usage: None}`。
   - `Err(Cancelled)` → `ModelFailed{epoch, class: Invalid, message: "the runtime is shutting down", usage: None}`。
8. 写诊断 `effect done model epoch=<epoch> upto=<upto> -> <ModelDone 或 ModelFailed> in <毫秒> ms`（所有出口都写）。`<毫秒>` 是从第 1 步起用 `tokio::time::Instant` 量的耗时（`as_millis()`），不用 `std::time::Instant`，所以暂停时钟的测试里是 0。

## 5 Gate 执行器 {#gate}

`effects/gate.rs`：`gate(ctx, Gate{epoch, calls, approved}) -> Input`，另有包内函数 `pub(crate) fn find_call(log: &[Event], call: &CallId) -> Option<FoundCall>`（`Exec` 也用；找法是第 3.1 步）。`pub(crate) struct FoundCall` 的五个字段（桩在 `effects/gate.rs`）：`name: String`（`ToolCall.name`）、`args: Json`（有效参数）、`raw: Option<String>`（`ToolCall.raw`）、`edited: bool`（有效参数来自批准时改过的参数）、`stop: StopReason`（含这个调用的那条 `AssistantMessage` 的 `stop`）。`Json`、`StopReason`、`Event`、`CallId` 都是内核的类型。

1. 写诊断 `effect start gate epoch=<epoch> calls=<calls 的个数>`。
2. 下面第 3 步（算出全部调用的结果）是“工作”，和取消信号 `ctx.cancel` 赛跑：工作先做完用它的结果；取消先到就用 tokio 的时钟（`tokio::time::sleep` 或 `timeout`）再等工作最多 `ctx.abort_grace_ms` 毫秒，等到了用工作的结果；等不到丢掉工作，回 `Gated{epoch, outcomes}`，`outcomes` 是 `calls` 里每个调用一项 `GateItem{call, outcome: Invalid{error: "cancelled"}}`，同顺序。
3. 对 `calls` 里的每个调用，按顺序算一个 `GateItem{call, outcome}`：
   1. 找调用：日志里含 `ToolCall{id == call}` 的 `AssistantMessage`。找不到 → `Invalid{error: "unknown call: <call>"}`。有效参数：这条助手消息之后的 `Resumed{cause: Approval{decisions}}` 事件里，最后一个对这个调用的 `Approve{edited_args: Some(a)}` 的 `a`（`edited = true`）；没有就是 `ToolCall.args`。
   2. 查工具和参数：
      - `ctx.tools` 里没有这个名字 → `Invalid{error: "unknown tool: <name>"}`。
      - 没改过参数且 `raw` 有值：助手消息的 `stop` 是 `MaxTokens` → `Invalid{error: "the output hit the token limit before the arguments were complete; send the call again in smaller pieces"}`；否则 → `Invalid{error: "the arguments are not valid JSON"}`。
      - `guarded(tool.inspect(&args), None)`：`Ok(Err(s))` → `Invalid{error: s}`；`Err(Panicked{m})` → `Invalid{error: "the tool panicked while checking the arguments: <m>"}`；`Err(Cancelled)` → `Invalid{error: "the runtime is shutting down"}`。
   3. 解析路径：对 `info.paths` 的每一项按顺序 `ctx.env.resolve(&p.path, p.access)`：
      - 报错 `e` → `Invalid{error: e.to_string()}`，后面的不再查。
      - 成功 → 规范路径的文字 `to_str()`；不是合法 UTF-8 → `Invalid{error: "the resolved path is not valid UTF-8: <to_string_lossy()>"}`。都成功后把每个 `p.path` 换成规范路径的文字。

      `e.to_string()` 就是下表右列的六句。这六句由 `EnvError` 的 `Display` 给出（`traits.rs` 里的真代码，冻结），是给模型看的 `EnvError` 文字的唯一出处：闸门写 `e.to_string()`，不另写匹配；工具、Phase 2 的搜索工具要给模型看 `EnvError` 也只用它，要补上下文写成 `<上下文>: <e>`，别处不许另写一套。表只是把 `Display` 的结果列出来，方便测试逐字比：

      | `EnvError` | `e.to_string()`（`Invalid.error`） |
      |---|---|
      | `OutsideRoot{path}` | `path is outside the allowed roots: <path>` |
      | `ReadOnly{path}` | `path is in a read-only root: <path>` |
      | `NotFound{path}` | `path not found: <path>` |
      | `Unavailable{message}` | `the environment is unavailable: <message>` |
      | `Spawn{message}` | `could not start a process: <message>` |
      | `Io{message}` | `i/o error: <message>` |

   4. `Keyed` 的键：`info.concurrency` 是 `Keyed{key}`，`key` 和某个 `paths[i]` 换之前的原文逐字节相同 → `key` 换成那个路径规范路径的文字再 `to_lowercase()`（取第一个对上的）；对不上原样不动。
   5. 钩子 2：按 `ctx.extensions` 的顺序，`guarded(ext.before_tool(&hook_ctx, &view), Some(timeout_ms))`，`view = CallView{call, name, args: 有效参数, info: 第 3、4 步之后的}`：
      - `Allow{reason}` → 记下 `reason`，接着调下一个。
      - `Ask{reason}` → 记下 `reason`，接着调下一个。
      - `Deny{reason}` → 结果 `Deny{reason}`，不再调后面的。
      - 出错（`Err`、panic、超时、被取消）→ 结果 `Deny{reason: <{#hooks} 的出错原文>}`，不再调后面的。
   6. 汇总（没有 `Deny` 时）：
      - 有 `Ask`，调用在 `approved` 里 → `Allow{info, reason: <Ask 理由串>}`。
      - 有 `Ask`，`ctx.ask` 是 `Deny` → `Deny{reason: "approval is not available in this session"}`。
      - 有 `Ask`，别的 → `Ask{reason: <Ask 理由串>, summary: info.summary}`。
      - 全是 `Allow` → `Allow{info, reason: <Allow 理由串>}`；没有扩展时理由是空串。
      - 理由串：对应的理由按扩展顺序用 `; ` 连起来，空串跳过。
4. 回 `Gated{epoch, outcomes}`，`outcomes` 和 `calls` 一一对应、同顺序。
5. 写诊断 `effect done gate epoch=<epoch> calls=<个数> -> Gated in <毫秒> ms`（被取消、宽限到了的那个出口也写）。`<毫秒>` 是从第 1 步起用 `tokio::time::Instant` 量的耗时（`as_millis()`），不用 `std::time::Instant`，所以暂停时钟的测试里是 0。

要点：
- 钩子 2 收到的、内核记下的、批准时给人看的路径都是规范路径。
- 钩子不知道调用是否已批准（`CallView` 没有这个字段）；批准由第 6 步统一按放行算，不管是哪个扩展问的。
- 批准人改过的参数（`edited = true`）重新 `inspect`、重新解析路径。

## 6 Exec 执行器 {#exec}

`effects/exec.rs`：`exec(ctx, Exec{call}) -> Input`。

1. 写诊断 `effect start exec call=<call>`。
2. 找调用：`find_call(&ctx.log, &call)`（{#gate}）。找不到 → 结果 `Error{content: [Text "unknown call: <call>"]}`，跳到第 7 步；`ctx.tools` 里没有这个名字 → `Error{content: [Text "unknown tool: <name>"]}`，跳到第 7 步。
3. 造 `ToolCtx`：`session`、`call`、`env`；`blobs = Blobs::new(ctx.store, ctx.session)`；`cancel = ctx.cancel`；`emit = slot.emit`；`rt = ctx.rt`；`usage` 是新的空格子；`progress`：`ctx.redacts` 为真 → `ProgressSink::channel(1).0`；否则 `ProgressSink::channel(256)`，取出的每段发 `Progress::ToolOutput{call, text}`。
4. 工作 = `guarded(tool.run(tool_ctx, args), None)`，同时转发进度；工作做完后把进度通道里已经到的不等待地取完（`select!` 带 `biased`，另一路是立刻就绪的分支），不等通道关闭。工作和取消信号 `ctx.cancel` 赛跑：取消先到就用 tokio 的时钟（`tokio::time::sleep` 或 `timeout`）再等工作最多 `ctx.abort_grace_ms` 毫秒：
   - `Ok(outcome)` → 第 5 步。
   - `Err(Panicked{m})` → `Unknown{note: "the tool panicked: <m>"}`。
   - `Err(Cancelled)` → `Unknown{note: "the runtime is shutting down"}`。
   - 宽限到了没回 → 丢掉它，`Unknown{note: "the tool did not stop within <abort_grace_ms> ms after it was cancelled"}`。
5. 内容入口：`Ok{content, labels}`、`Error{content}` 的 `content` 过 `ingest(&ctx, ContentSource::ToolResult{call, name}, content)`（{#ingest}）：
   - 成功 → 换成返回的块。
   - `Withheld` → `Error{content: [Text "output withheld"]}`。
   - `Store(BlobQuota{limit})` → `Error{content: [Text "the session's blob quota (<limit> bytes) is used up"]}`。
   - `Store(e)` 别的 → `Error{content: [Text "storage error: <e 的 Debug>"]}`。
   - `Unknown{note}` 的说明文字也过 `redact`（{#ingest} 的钩子 3）：`note` 当成一个 `Text` 块送进去，被遮盖的块换成 `[content removed by a filter]`；钩子 3 出错 → `note` 是 `output withheld`；不截断、不存内容块。
6. 改过参数（`edited`）：加一句 `[The approver changed the arguments to: <json>]`，`<json>` = `serde_json::to_string(&有效参数)`（紧凑、键按字典序）：
   - `Ok`、`Error`：在 `content` 最前面加一个 `Text` 块。
   - `Unknown{note}`：`note` 是空串 → `note` = 这一句；否则 `note` = 这一句 + `\n` + 原来的 `note`。
7. 回 `ToolDone{call, outcome, usage: 第 3 步格子里的用量}`。
8. 写诊断 `effect done exec call=<call> -> ToolDone in <毫秒> ms`。`<毫秒>` 是从第 1 步起用 `tokio::time::Instant` 量的耗时（`as_millis()`），不用 `std::time::Instant`，所以暂停时钟的测试里是 0。

要点：
- 第 6 步在落盘前加；内核自己造的结果（`Denied`、`Skipped`、`Unknown`、`Invalid` 变成的 `Error`）不加。已知的缺口：立刻停、结束、崩溃恢复落下的 `Unknown`，以及改完参数后被判成不合法或拒绝的调用，模型看不到“参数被改过”（`docs/02-architecture.md` 3.8 VW8）。
- 工具在 `run` 返回后不许留着 `ToolCtx` 的克隆。

## 7 每个 effect 恰好回一次 {#once}

接住 panic 的唯一做法是 `guarded`（冻结的真实现）：

<!-- include: crates/agent-runtime/src/guard.rs -->
```rust
//! 调外来代码的护栏（R7、R10）：把一次调用放进自己的 tokio 任务里跑，接住 panic，可选地限时。
//!
//! 运行时调工具、钩子、压缩器、Provider 的每一处都经 `guarded`：那次调用 panic 了、超时了，都变成一个 `GuardFail`，
//! 交给调用方照 R7（钩子、压缩器）或 R10（工具记 `Unknown`）处理，会话不会挂住，effect 不会不回报。
//! 这个文件是真实现，冻结。

use std::any::Any;
use std::future::Future;
use std::time::Duration;

use tokio::task::{JoinError, JoinHandle};

/// panic 带的东西既不是 `&'static str` 也不是 `String` 时，`GuardFail::Panicked` 里用的固定文字。
pub const PANIC_NOT_TEXT: &str = "panic with a non-text payload";

/// `guarded` 没拿到结果的原因（R7、R10）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum GuardFail {
    /// 这次调用 panic 了。`message` 是 panic 带的文字；不是文字时是 `PANIC_NOT_TEXT`。
    Panicked {
        /// panic 的消息。
        message: String,
    },
    /// 在限时内没做完；它的任务已经中止。
    TimedOut,
    /// 任务没做完就被运行时取消了（只在 tokio 运行时关闭的时候发生）。
    Cancelled,
}

/// 包着任务句柄：自己被丢掉时中止任务（光丢掉 `JoinHandle` 不会中止任务）。
struct AbortOnDrop<T>(JoinHandle<T>);

impl<T> Drop for AbortOnDrop<T> {
    /// 中止任务；任务已经做完时什么都不做。
    fn drop(&mut self) {
        self.0.abort();
    }
}

/// 护着调一次外来代码（R7、R10），等它的结果：
/// 1. 把 `call` 当成自己的 tokio 任务放在当前运行时上跑，然后等它（要在 tokio 运行时里调）。
/// 2. `limit = Some(d)`：用 tokio 的时间计时，所以暂停时钟的测试能直接快进过去，不用真等；到点就中止任务，返回
///    `Err(TimedOut)`。`limit = None`：要多久等多久。
/// 3. 任务里的 panic 变成 `Err(Panicked{message})`，不会传到调用方。panic 照样经进程的 panic hook 打出来：这里不把它静音。
/// 4. `guarded` 返回的 future 自己没做完就被丢掉时，里面的任务也中止。R10 说的宽限期满“丢掉它、报 `Unknown`”靠的就是这条。
/// 5. 同步的调用包一层就能护：`guarded(async move { tool.inspect(&args) }, None)`。
///
/// 中止只是请求：被中止的任务要到它下一个 `.await` 才真停下；一直不 `.await` 的同步代码停不下来。
pub async fn guarded<F>(call: F, limit: Option<Duration>) -> Result<F::Output, GuardFail>
where
    F: Future + Send + 'static,
    F::Output: Send + 'static,
{
    let mut task = AbortOnDrop(tokio::spawn(call));
    let joined = match limit {
        None => (&mut task.0).await,
        Some(limit) => match tokio::time::timeout(limit, &mut task.0).await {
            Ok(joined) => joined,
            Err(_elapsed) => {
                task.0.abort();
                return Err(GuardFail::TimedOut);
            }
        },
    };
    joined.map_err(fail_of)
}

/// 任务没正常做完：panic 了是 `Panicked`，否则是被取消了。
fn fail_of(error: JoinError) -> GuardFail {
    match error.try_into_panic() {
        Ok(payload) => GuardFail::Panicked {
            message: panic_text(payload),
        },
        Err(_cancelled) => GuardFail::Cancelled,
    }
}

/// panic 带的文字：`String` 或 `&'static str` 原样取出，别的是 `PANIC_NOT_TEXT`。
fn panic_text(payload: Box<dyn Any + Send>) -> String {
    match payload.downcast::<String>() {
        Ok(text) => *text,
        Err(payload) => match payload.downcast_ref::<&'static str>() {
            Some(text) => (*text).to_string(),
            None => PANIC_NOT_TEXT.to_string(),
        },
    }
}
```

“被取消”只有一种来源：`Abort`（内核在 `Cancel{Now}`、`Cancel{End}` 时发）让这一代的 `CancelToken` 触发。`Cancel{Graceful}` 不取消在途的事。

| effect | 做完 | 出错 | 超时 | 被取消、宽限内回来 | 被取消、宽限到了 | 外来代码 panic | 执行器自己 panic（驱动的兜底） |
|---|---|---|---|---|---|---|---|
| `Prepare` | `Prepared{epoch, force, injected, compaction, usage}` | 压缩器 `Err` → `PrepareFailed{"compaction failed: <m>", e.usage}`；钩子 1 `Err` → `PrepareFailed{"extension <n>: before_model failed: <m>", 压缩的 usage}`；注入的内容被扣 → `PrepareFailed{<Withheld 原文>}` | 钩子 1 → `PrepareFailed{"extension <n>: before_model timed out after <ms> ms"}`；压缩器不设时限 | 照常（`Prepared` 或 `PrepareFailed`） | `PrepareFailed{"cancelled", 压缩已拿到的用量或 None}` | 压缩器 → `PrepareFailed{"the compactor panicked: <m>"}`；钩子 1 → `PrepareFailed{"extension <n>: before_model panicked: <m>"}` | `PrepareFailed{"the runtime panicked: <m>", None}` |
| `CallModel` | `ModelDone{epoch, upto, content, stop, usage, model, served_by, labels}` | `ModelFailed{epoch, class, message, usage}` | 运行时不设 | 照常（`ModelDone` 或 `ModelFailed{Cancelled}`） | `ModelFailed{Cancelled, "cancelled", None}` | `ModelFailed{Invalid, "the provider panicked: <m>"}` | `ModelFailed{Invalid, "the runtime panicked: <m>", None}` |
| `Gate` | `Gated{epoch, outcomes}`，每个调用一项 | 该项 `Invalid{..}` 或 `Deny{..}` | 钩子 2 → 该项 `Deny{"extension <n>: before_tool timed out after <ms> ms"}` | 照常 | 每项 `Invalid{"cancelled"}` | `inspect` → 该项 `Invalid{"the tool panicked while checking the arguments: <m>"}`；钩子 2 → 该项 `Deny{"extension <n>: before_tool panicked: <m>"}` | 每项 `Invalid{"the runtime panicked: <m>"}` |
| `Exec` | `ToolDone{call, outcome, usage}` | 工具的 `Error` 原样；钩子 3 出错 → `Error["output withheld"]`；`BlobQuota` → `Error["the session's blob quota (<limit> bytes) is used up"]` | `run` 运行时不设；钩子 3 超时 → `Error["output withheld"]` | 照常 | `ToolDone{Unknown{"the tool did not stop within <n> ms after it was cancelled"}, 已报的用量}`，`note` 也过钩子 3 遮盖 | `ToolDone{Unknown{"the tool panicked: <m>"}}`，`note` 也过钩子 3 遮盖 | `ToolDone{Unknown{"the runtime panicked: <m>"}, None}` |
| `Abort` | 驱动自己做：取消这一代、换新的一代。不回输入 | 无 | 无 | 无 | 无 | 无 | 无 |

- 改过参数的调用，`Exec` 这一行的每一种 `ToolDone` 都按 {#exec} 第 6 步加那一句。
- `GuardFail::Cancelled`（任务被取消：只在 tokio 运行时正在关的时候发生）每个调用点都归到这一行“外来代码 panic”那一栏的结果种类，文字一律是 `the runtime is shutting down`：压缩器 → `PrepareFailed{"the runtime is shutting down", None}`；Provider → `ModelFailed{Invalid, "the runtime is shutting down", None}`；`inspect` → 该项 `Invalid{"the runtime is shutting down"}`；工具的 `run` → `ToolDone{Unknown{"the runtime is shutting down"}}`；钩子 1–4 → {#hooks} 出错表“被取消”那一行；执行器整个被取消（驱动的兜底，{#driver} 第 11.2 步）→ 最后一栏的输入，文字换成 `the runtime is shutting down`。
- 设了时限的只有钩子 1–4（`TimedOut` 只在那里出现，见 {#hooks}）；别的调用点都是 `guarded(<调用>, None)`，不会 `TimedOut`。
- 回来的输入作废与否由内核按 epoch、调用状态判断（`Stale`），运行时照样把它寄回信箱。

## 8 钩子 {#hooks}

| 钩子 | 在哪调 | `HookCtx.state` | 多个扩展怎么合 | 出错（`Err`、panic、超时、被取消）算什么 |
|---|---|---|---|---|
| 1 `before_model` | `Prepare` 执行器，压缩之后 | 发 `Prepare` 时的状态 | 按顺序拼接注入的消息；`origin` 换成 `Extension{name}` | 不再调后面的；这次 `Prepare` 回 `PrepareFailed` |
| 2 `before_tool` | `Gate` 执行器，每个调用 | 发 `Gate` 时的状态 | 最严的赢：`Deny > Ask > Allow`；出现 `Deny` 不再调后面的 | 算 `Deny`，不再调后面的 |
| 3 `before_persist` | 内容入口（`send`、注入的消息、工具结果） | 驱动最新的状态 | 串起来：前一个的输出是后一个的输入 | 内容被扣（`Withheld`）：工具结果记 `Error["output withheld"]`，`send` 失败，注入让 `Prepare` 失败。不记 `hook_failed` |
| 4 `on_event` | 驱动循环发布时，每条事件 | 这一批折叠之后的状态 | 按 seq 逐条事件、按顺序逐个扩展调，每次等它 | 记一条 `Custom{owner: "runtime", kind: "hook_failed"}`，忽略；处理 `hook_failed` 事件时再出错只写诊断 |

- 顺序：`names.extensions` 的顺序（配置顺序），即 `ctx.extensions` 的顺序。
- 时限：每次调用钩子 1–4 都是 `guarded(call, Some(timeout_ms))`。`timeout_ms` = `RuntimeOptions.ext[<名字>]` 里 `timeout_ms` 的值（`as_u64()` 大于 0）；没写、不是正整数用 30000。装配时算好放进 `ExtSlot.timeout_ms`。`assemble` 不设时限。
- 出错原文（`<名字>` 是扩展名，`<钩子>` 是 `before_model`、`before_tool`、`before_persist`、`on_event`）：

| 情况 | 给 `PrepareFailed`、`Deny`、`Withheld` 的整句 | `hook_failed` 的 `message`、诊断里的原因 |
|---|---|---|
| 返回 `Err(e)` | `extension <名字>: <钩子> failed: <e.message>` | `<e.message>` |
| panic | `extension <名字>: <钩子> panicked: <panic 文字>` | `panicked: <panic 文字>` |
| 超时 | `extension <名字>: <钩子> timed out after <timeout_ms> ms` | `timed out after <timeout_ms> ms` |
| 被取消（`GuardFail::Cancelled`：运行时正在关） | `extension <名字>: <钩子> failed: the runtime is shutting down` | `the runtime is shutting down` |

- `hook_failed` 的 `data` = `{"ext": "<名字>", "hook": "on_event", "message": "<上表右列>"}`。
- 每次调钩子写一行诊断：成功 `hook <名字> <钩子> ok in <毫秒> ms`；出错 `hook <名字> <钩子> failed in <毫秒> ms: <上表右列>`。`<毫秒>` 是这一次调用用 `tokio::time::Instant` 量的耗时（`as_millis()`），不用 `std::time::Instant`，所以暂停时钟的测试里是 0。
- 保证：任何 effect 开始时，它那一批和之前所有事件的钩子 4 都已调完。所以扩展在钩子 1、2、3 里看到的自己的状态不落后于日志。
- 代价：钩子 4 要快；一个每次都超时的扩展让每条事件多等一个时限。

## 9 内容入口 {#ingest}

`ingest.rs`：`ingest(ctx: &EffectCtx, src: ContentSource, content: Vec<Block>) -> Result<Vec<Block>, IngestError>`。固定顺序：遮盖 → 截断 → 存全文 → 交给调用方落事件。

1. 遮盖（钩子 3）：按扩展顺序 `content = guarded(ext.before_persist(&hook_ctx, src.clone(), content), Some(timeout_ms))`。出错（`Err`、panic、超时、被取消）→ `Err(Withheld{message: <{#hooks} 的整句>})`，不再调后面的。运行时不查扩展是不是只删、只遮。
2. 截断：只对 `src` 是 `ToolResult{..}` 的内容。按顺序对每个 `Text{text}` 块调 `agent_kernel::truncate(&text, &ctx.truncate, TruncateMode::HeadTail)`。没截 → 原样。截了 → 第 3 步。`Inbound` 的内容不截断。
3. 存全文：`ctx.store.put_blob(&ctx.session, text.as_bytes(), BlobMeta{media_type: "text/plain"})`：
   - `Ok(r)` → 这个块换成两个块 `[Text{text: 截断后的}, Ref{blob: r, preview: None}]`。
   - `Err(BlobTooLarge{..})` → 换成 `[Text{text: 截断后的}, Gone{reason: NotKept}]`。
   - 别的错（含 `BlobQuota`）→ `Err(IngestError::Store(e))`。
4. 返回处理过的块。事件由调用方造：`send` 交给内核成 `Inbound`，`Prepare` 放进 `injected`，`Exec` 放进 `ToolDone`。

- `Exec` 的 `Unknown{note}` 的说明也过 `redact`：只做第 1 步遮盖，不截断、不存内容块；`note` 当成一个 `Text` 块送进去，被遮盖的块换成 `[content removed by a filter]`，钩子 3 出错 → `note` 是 `output withheld`。

上限：截断按 `[limits] tool_output_max_lines`（默认 2000）、`tool_output_max_bytes`（默认 51200），即 `ctx.truncate`；内容块的单块上限 `blob_max_bytes`（默认 16777216）、每会话总量 `blob_session_max_bytes`（默认 1073741824）由 Store 查。

调用方怎么用错误：

| 调用方 | `Withheld{message}` | `Store(BlobQuota{limit})` | `Store(e)` 别的 |
|---|---|---|---|
| `Exec` 执行器 | `Error{[Text "output withheld"]}` | `Error{[Text "the session's blob quota (<limit> bytes) is used up"]}` | `Error{[Text "storage error: <e 的 Debug>"]}` |
| `Prepare` 执行器（注入） | `PrepareFailed{message}` | `PrepareFailed{"storage error: <e 的 Debug>"}` | 同左 |
| `Session::send` | `Failed(Withheld{message})` | `Failed(Store(e))` | `Failed(Store(e))` |

- 图片和别的二进制由产生它的一方先存（工具用 `ctx.blobs.put`，调用方用 `Blobs::new(store, session).put`），内容入口不管。
- 内容块先写，引用它的事件后写。
- `Session::send` 的 `Withheld{message}` 用的是 `RuntimeError::Withheld{message}`（`04-runtime-contracts.md#errors`），`message` 是 {#hooks} 的整句。

## 10 名字表 {#registry}

`registry.rs`：`Table<T>` 加 6 张代码类的表的 `Registry`。`get`、`entry`、`names` 已经是真的；要补的是 `add`、`overlay`、`Registry::new`。

13 张表：

| # | 表名 | 放什么 | 键 | 谁加、怎么加 | Phase 1 的条目 |
|---|---|---|---|---|---|
| 1 | `providers` | 模型协议的实现 | 协议名 | 各包 `register()`，`add` | `openai_compat`、`anthropic` |
| 2 | `tools` | 工具的实现 | 工具名 | 各包 `register()`，`add` | `read`、`write`、`edit`、`bash` |
| 3 | `extensions` | 扩展的实现 | 扩展名 | 各包 `register()`，`add` | `instructions`、`skills`、`permissions`、`mcp` |
| 4 | `envs` | 造 Env 的函数 | 环境名 | 各包 `register()`，`add` | `local` |
| 5 | `stores` | 存储的实现 | 存储名 | 各包 `register()`，`add` | `jsonl` |
| 6 | `compactors` | 压缩器 | 压缩器名 | 各包 `register()`，`add` | `summary`、`none` |
| 7 | `models` | 模型条目 | 条目名 | `agent-std` 的配置读取，按层 `overlay` | 内置 `models.toml` 的条目 |
| 8 | `skills` | skill | skill 名 | `agent-std` 的配置读取，按层 `overlay` | 各层扫到的 |
| 9 | `prompts` | 提示词正文 | 提示词名 | `agent-std` 的配置读取，按层 `overlay` | `system`、`compact`、`tools/read`、`tools/write`、`tools/edit`、`tools/bash` |
| 10 | `profiles` | 权限档 | 权限档名 | `agent-std` 的配置读取，按层 `overlay` | `default`、`readonly` |
| 11 | `mcp` | 本地 MCP 服务 | 服务名 | `agent-std` 的配置读取，按层 `overlay` | 各可信层 `[mcp.<名字>]` |
| 12 | `roles` | 角色 | 角色名 | Phase 2 | 无 |
| 13 | `commands` | 命令模板 | 命令名 | Phase 2 | 无 |

- 1–6 在 `Registry`；7–13 在 `agent-std` 的 `Config`（每层读哪些文件见 `06-registry-config.md#layers`）。MCP 服务带来的工具不进任何表，由 `mcp` 扩展装配时交出。
- 遍历按名字排序（`BTreeMap`）。键不做格式检查。

`Table::add(name, value, source)`（代码类，5.3 规矩 3）：
1. 表里已有 `name` → 返回 `Err(RegistryError::Duplicate{name})`，表不变。
2. 否则放进 `Entry{value, source, shadowed: [], ignored: []}`，返回 `Ok(())`。

`Table::overlay(name, value, source)`（文件类，按层叠）：
1. 来源可不可信：`Source::File{layer: Builtin, ..}`、`Source::File{layer: Global, ..}` 可信；`Source::File{layer: Project{trusted}, ..}` 看 `trusted`；`Source::Code{..}`、`Source::Process{..}` 可信。
2. 表里没有 `name`：放进 `Entry{value, source, shadowed: [], ignored: []}`。
3. 表里有，新来的可信：`value`、`source` 换成新的；旧的 `source` 追加到 `shadowed` 末尾；`ignored` 不动。
4. 表里有，新来的不可信：表里的不动；新来的 `source` 追加到 `ignored` 末尾。表里那条本身也不可信时一样：先到的留下。

`Registry::new()`：6 张空表。

## 11 装配 {#assemble}

`assemble.rs`：`assemble(registry, prompts, ext_config, session, names, env, ro_roots, log) -> Result<Assembled, RuntimeError>`。`start`、`open` 各调一次；结果一次装配内不变。

1. 工具表的工具：按 `names.tools` 的顺序，`registry.tools.get(名字)`，查不到 → `UnknownName{table: "tools", name}`。每个工具的 `spec()` 只调一次、存下来复用。按顺序查四条，第一处不过就返回 `Assemble{name: 工具表的键, message}`：① 注册键等于 `spec().name`，不等 → `tool <键> reports a different name: <名>`；② 名字不是保留名 `runtime`、`kernel`，是 → `tool name is reserved: <名>`；③ 名字没被占，被占 → `tool name is already taken: <名>`；④ 名字合 `^[a-zA-Z0-9_-]{1,64}$`，不合 → `tool name is not valid: <名>`。键 = `spec().name`，发 `emit` 时的 `owner` = 这个键。`names.tools` 里重复的名字只算一次。
2. 扩展：按 `names.extensions` 的顺序，`registry.extensions.get(名字)`：
   - 查不到 → `UnknownName{table: "extensions", name}`。
   - 名字是 `runtime` 或 `kernel` → `Assemble{name, message: "extension name is reserved"}`。
   - 列了两次 → `Assemble{name, message: "extension is listed twice"}`。
   - `ext.name()` 和名字不同 → `Assemble{name, message: "the extension reports a different name: <ext.name()>"}`。
3. 每个扩展按顺序装配：`AssembleCtx{session, config: ext_config.get(名字) 的克隆，没有是 Json::Null, env, ro_roots: ro_roots.to_vec(), own_events: log 里 Custom 且 owner == 名字 的事件，按 seq}`（`ro_roots` 原样，顺序不变），`guarded(ext.assemble(&ctx), None)`：
   - `Ok(Ok(a))` → 收下 `a.tools`（`owner` = 扩展名）、`a.prompt`、`a.redacts`、`a.warnings`（按扩展顺序收进 `Assembled.warnings`）。
   - `Ok(Err(e))` → `Assemble{name, message: e.message}`。
   - `Err(Panicked{m})` → `Assemble{name, message: "the extension panicked: <m>"}`。
   - `Err(Cancelled)` → `Assemble{name, message: "the runtime is shutting down"}`。
4. 扩展交出的工具：每个工具的 `spec()` 只调一次、存下来复用；按顺序查 ② 保留名（`tool name is reserved: <名>`）、③ 重名（`tool name is already taken: <名>`）、④ 格式（`tool name is not valid: <名>`），第一处不过 → `Assemble{name: 扩展名, message}`。键 = `spec().name`，`owner` = 扩展名。
5. 系统提示词：
   1. `prompts.get("system")`，没有 → `UnknownName{table: "prompts", name: "system"}`。
   2. 各段按顺序：`system`；每个扩展的 `prompt`（`Some` 的，按扩展顺序）；工具一节（有工具时）= `# Tools\n\n` 加每个工具一行 `- <名字>: <description 的第一行>`（按名字排序；第一行去掉首尾空白后为空就只写 `- <名字>`），行之间用 `\n`。
   3. 每段 `trim_end()`，空段跳过，段之间用 `\n\n` 连起来。
6. `redacts` = 任何一个扩展的 `a.redacts` 为真。
7. 返回 `Assembled{system, tools, extensions, redacts, warnings}`，外加每个工具的 `owner`。

`Runtime::new(parts)`：把 `parts` 放进一个共享部分（`Arc`），外加会话表（编号 → 占位或 `Session`，一把同步锁，不跨 `.await` 拿着）。不做别的检查，不出错。

会话表的每一项带一个代号（`u64`：表里有一个只增不减的计数器，每放一项取一个新的；占位换成 `Session` 时代号不变）。从表里去掉一项只有一种做法，下面写成“按代号去掉”：这个编号的表项还在、代号也和手里记的一样，才去掉；编号不在，或者代号不一样（那是后来另一次 `start`、`open` 放的），什么都不做。`start`、`open` 失败时去掉占位、驱动退出时的 `on_exit`，都按代号去掉。理由：驱动的收尾和调用方的下一次 `open` 可以交错，只按编号去掉会把后一次放的表项删掉，那个会话还活着、拿着写锁，却再也查不到。

占位守卫：`start`、`open` 放占位的同时造一个，是这次调用里的一个局部变量。它拿着运行时的共享部分（`Arc` 的克隆）、编号、代号和 `armed: bool`（初值 `true`）；`Drop` 时 `armed` 为真就按代号去掉这一项（表的锁只在这里拿一下）。所以之后任何一步失败返回，或者这次调用的 future 没做完就被调用方丢掉（超时、`select!`、工具被取消），占位都随它去掉，不用在每个出错的分支上各写一遍。最后一步处理完表项，把 `armed` 置成 `false`（下面写成“解除守卫”）。理由：future 被丢掉不算失败，不走任何出错的分支；只在出错的分支上去掉占位的话，这个编号在这个运行时上就一直是 `Locked`，直到进程重启。

`Runtime::list(store)`：`registry.stores.get(store)` 查不到 → `UnknownName{table: "stores", name: store}`；否则 `store.list()`，出错 → `Store(e)`。只读存储，不看会话表。

`start(cfg)` 的完整步骤（每步的错误就是 `start` 返回的错误）：
1. `id` = `cfg.id`，`None` 用 `ids.session_id()`。
2. `is_session_id(&id)` 为假 → `Store(BadSessionId{id})`。
3. 运行时的表里已有 `id` → `Store(Locked{id})`；否则先占位，记下这一项的代号（同一编号同时 `start`、`open` 只有一个过），造占位守卫（见上面“占位守卫”那一段）。之后任何一步失败返回，或者这次调用的 future 被丢掉，占位都由守卫按代号去掉。
4. `registry.stores.get(&cfg.store)` → 查不到 `UnknownName{table: "stores"}`。
5. `models.get(&names.model)` → 查不到 `UnknownName{table: "models"}`。
6. `registry.providers.get(&entry.protocol)` → 查不到 `UnknownName{table: "providers", name: <protocol>}`。
7. `registry.envs.get(&names.env)` → 查不到 `UnknownName{table: "envs"}`。
8. `registry.compactors.get(&names.compactor)` → 查不到 `UnknownName{table: "compactors"}`。
9. `names.effort`：`None` → `None`；`off`、`low`、`medium`、`high` → 对应的 `Effort`；别的 → `UnknownName{table: "effort", name}`。
10. `env = factory(&cfg.root, &cfg.ro_roots)`，出错 → `Env(e)`。`root` = `env.root().to_str()`，不是合法 UTF-8 → `Env(Unavailable{message: "the session root is not valid UTF-8: <to_string_lossy()>"})`。
11. `assemble(&registry, &prompts, &options.ext, &id, &names, env.clone(), &cfg.ro_roots, &[])`：`ro_roots` 传 `cfg.ro_roots`，就是第 10 步交给 `factory` 的那一份。
12. `store.create(&id)`：`Ok(())` → 第 13 步；`Err(Exists{..})` → 先不报错，记下“编号已在”，接着第 13 步；别的错 → `Store(e)`。
13. 拿锁、查是不是空会话：
    1. `lock = store.lock(&id)`，出错 → `Store(e)`（别的进程开着是 `Locked{id}`，原样返回）。
    2. 第 12 步记了“编号已在”：`store.read(&id, 1)`。出错 → 丢掉 `lock`（放锁），返回 `Store(e)`；读到的事件不空 → 丢掉 `lock`，返回 `Store(Exists{id})`；空的（上次 `start` 在 `create` 之后、`SessionStarted` 落盘之前中断，{#recover} 崩溃点 1）→ 当新会话，接着第 14 步。
14. 存装配记录的两个内容块：系统提示词 `put_blob(system 的字节, "text/plain")`；工具说明 `put_blob(serde_json::to_vec(&按名字排序的 ToolSpec 数组), "application/json")`。出错 → `Store(e)`。
15. 造 `EffectCtx`（{#effect-ctx}）、信箱、每个工具的 `Emitter`、`ModelCallerFactory`、`RuntimeHandle`（{#links}）。
16. `started` = `Event{v: LOG_VERSION, seq: 1, at_ms: clock.now_ms(), body: SessionStarted{session: id, root, names, limits, labels}}`；`inputs` = `[CustomEmit{owner: "runtime", kind: "assembly", data: {"system": <BlobRef>, "tools": <BlobRef>}}]`。
17. `driver::spawn(DriverStart{ctx, lock, mailbox, inbox, started, inputs, clock, on_exit})`，`on_exit` 按代号去掉这个编号的表项（它拿着第 3 步记下的代号和运行时共享部分的弱引用：拿强引用会成环，表 → `Session` → 信箱，运行时丢掉后驱动也不退出；弱引用升不上来就什么都不做）。失败 → 原样返回（第一步里任何一次 `append` 失败是 `Store(e)`，第一步里 panic 是 `Stopped{message}`）。`spawn` 返回失败时收尾已经做完（{#driver} 第 3 步）：写锁放了，`on_exit` 调过了。所以 `start` 一返回失败，调用方就能在同一个运行时上再 `start`、`open` 这个编号，不会碰到还没放掉的锁。`spawn` 还没返回、这次调用的 future 就被丢掉：守卫去掉占位；驱动不受影响，做完第一步后发现没有人拿着会话（{#driver} 第 2.5、4 步），照“会话被丢掉”退出、放锁，它的 `on_exit` 按代号去掉时表项已经不在或者是后来另一次放的，什么都不做。驱动放锁之前，同一编号的 `start`、`open` 过了表这一关，在 `store.lock` 那里拿到 `Locked`，是正常的错。
18. 表里这个编号的表项还是第 3 步放的那一项（代号一样）→ 换成这个 `Session`，代号不变；已经不是了（驱动在这之前就停了，`on_exit` 已经把它去掉）→ 不放回去。两种情况都返回这个 `Session`（后一种它的 `send`、`resume`、`cancel` 回 `Failed(Stopped{message})`）。判断和替换在表的同一个临界区里做；做完解除守卫（两种情况都解除）。

- 第 13 步的做法让同一编号只有一个 `start` 成功：两个进程同时 `start` 同一个编号，先拿到锁的那个接着做；另一个在第 13.1 步拿到 `Locked`，或者等它拿到锁时对方已经落了事件、放了锁，在第 13.2 步拿到 `Exists`。Store 接口和一致性套件不变。
- `assemble`、`Assembled`（含 `owners: BTreeMap<String, String>`，工具名 → `emit` 的 `owner`；`warnings: Vec<String>`，装配时的警告，按扩展顺序）是 `pub`，testkit 经 `pub use crate::assemble::{assemble, Assembled}` 给装配卡的测试用。

## 12 订阅 {#subscribe}

`subscribe.rs`：`UpdateStream`。`Core::subscribe(from)` 整个在快照锁里做（和 {#driver} 第 10.1、12、14.3 步是同一把锁）：

1. 取两个值：`head` = 快照里状态的 `last_seq`（就是快照日志最后一条事件的 seq）；`settled` = 标记是不欠 → `Some(agent_kernel::status(&快照里的状态))`，欠 → `None`。驱动停没停都照这一步取（驱动停了以后快照还在，照常读）。
2. 驱动已停（广播发送端已被取走，{#driver} 第 14.3 步）→ 返回 `UpdateStream::new(vec![], from, None, 停止原因, head, settled)`：`head`、`settled` 都照第 1 步取，`settled` 看标记（不欠是 `Some(状态)`，欠着是 `None`）。
3. 否则：`backlog` = 快照日志里 `seq >= max(from, 1)` 的事件（克隆，`from` 大于 `head` 时是空的）；`live` = `sender.subscribe()`。返回 `UpdateStream::new(backlog, from, Some(live), 停止原因, head, settled)`；`from <= 1` 时先给装配警告（`Progress::Warning`），再给补发的事件。补发、登记接收端、取两个值在同一把锁里做，所以补的和接的之间不漏不重，两个值和登记是同一时刻。

`UpdateStream::new(backlog: Vec<Event>, from: Seq, live: Option<broadcast::Receiver<Update>>, stopped: Arc<OnceLock<String>>, head: Seq, settled: Option<Status>)`：`next_from` 初值 `max(from, 1)`；`head`、`settled` 原样存下。另有一个包内方法把装配警告放到最前面（`Progress::Warning`），`next()` 在 `live` 不是 `None` 且驱动没停时先给这些警告，再给 `backlog`；驱动已停时照旧先给 `Err(Stopped)`。

`head(&self) -> Seq`：返回存下的 `head`。`settled(&self) -> Option<&Status>`：返回存下的 `settled` 的引用（`self.settled.as_ref()`）。两个值整个流的生命期里不变：读了多少条、收到 `Lagged`、流结束之后都一样。

`next()`：
1. 已结束 → `None`。
2. `live` 是 `None` → 结束，返回 `Some(Err(Stopped{message: <stopped 的值>}))`。
3. `backlog` 还有 → 取第一条，`next_from = seq + 1`，返回 `Some(Ok(Update::Event{event}))`。
4. 从 `live` 收：
   - `Ok(Update::Event{event})`，`event.seq < next_from` → 丢掉（补过了），接着收。
   - `Ok(Update::Event{event})` → `next_from = event.seq + 1`，返回它。
   - `Ok(别的)` → 原样返回。
   - `Err(Lagged(_))` → 结束，返回 `Some(Ok(Update::Lagged{resume_from: next_from}))`。
   - `Err(Closed)` → 结束，返回 `Some(Err(Stopped{message: <stopped 的值>}))`。
5. `stopped` 没有值时（不该发生）用 `the session stopped`。

- 缓冲：广播通道 1024 条，事件、进度、停稳共用。
- 测试件 `testkit::update_stream(backlog, from, live, stopped, head, settled) -> UpdateStream` 直接调 `UpdateStream::new`（参数表相同），订阅卡用它单测。

两个取值给调用方的三条保证（RT7、RT8）：
1. `settled()` 是 `Some(s)`：登记那一刻会话停稳着，登记之前接受的输入该发的 `Settled` 都已经发过；所以这个订阅之后收到的每条 `Settled` 都属于登记之后才被接受的输入。`s` 是那一刻的对外状态。
2. `settled()` 是 `None`：有已经接受的输入还没处理到停稳；这一轮的 `Settled` 一定会到这个订阅上（除非先收到 `Lagged`，或驱动停掉、流先结束）。
3. `subscribe` 不补发 `Settled`：补发的只有落盘的事件（不补 `Progress`），例外是 `from <= 1` 时的装配警告（`Progress::Warning`）。`head()` 分开补发的和新的：这次补发的事件 seq 都不大于它，seq 比它大的都是登记之后才落盘的。

不用对外状态是不是 `Running` 判断还欠不欠：给暂停着的会话发消息只是排队（内核 T1），状态一直是 `Suspended{Paused}`，可这条消息被接受后仍欠一条 `Settled`。

### 12.1 等一条命令的结果 {#wait}

结论：命令返回接受点；调用方在订阅流上读，记“见过的最大 seq”，见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 就是结果，之前读到的 `Settled` 丢掉。这是唯一的等法：命令行的 `Feed`（`11-cli.md#updates`）、Phase 2 的 `agent` 工具都照它。

命令：`Session::send`、`resume`、`cancel`，`RuntimeHandle` 的 `send`、`continue_`、`cancel`，返回 `Result<Seq, CallError>`。`Ok(a)` 的 `a` 是接受点：这个输入被接受、驱动发布完它的事件（{#driver} 第 10.4 步）时日志里最后一条已落盘事件的 seq。它自己落的事件算在内，也含因它落的 `hook_failed`（{#driver} 第 10.3 步）；一条没落（例如重复 `request_id` 的 `send`）就是原来的最后一条。

等法（调用方记一个数 `seen`，“见过的最大 seq”）：
1. 在发命令之前要有一条订阅流（新订阅一条，或者用已经在读的那条）。订阅时 `seen = max(seen, 这条流的 head())`；之后每读到一条 `Event{event}`，`seen = max(seen, event.seq)`。
2. 发命令。`Ok(a)` → 记下 `a`，到第 3 步。`Err(Rejected(_))` → 什么都没落，不等（被拒的输入自己不引出 `Settled`）。`Err(Failed(_))` → 不等，按出错处理。命令返回之后才订阅的（第 1 步没做）：照第 4 步的后半段做（`seen` 取新流的 `head()`，先看 `settled()`），因为 `subscribe` 不补发已经发过的 `Settled`。
3. 接着读这条流：
   - `Event`：照第 1 步更新 `seen`。
   - `Progress`：不影响等。
   - `Settled{status}`：`seen >= a` → `status` 就是结果，等完；`seen < a` → 丢掉（它属于接受这条命令之前），接着读。
   - `Lagged{resume_from}`：第 4 步。
   - `Err(Stopped{..})` 或 `None`：驱动停了，没有结果，按出错处理。
4. `Lagged{resume_from}` 之后：丢掉旧流，`subscribe(resume_from)` 重新订阅，`seen = max(seen, 新流的 head())`。新流的 `head()` 一定不小于 `a`（`a` 那些事件在命令返回之前已经进了快照日志）。先看新流的 `settled()`：`Some(s)` → `s` 就是结果，等完；`None` → 回到第 3 步，读到的第一条 `Settled` 就是结果。
5. 一次等待里又发了一条命令、它也被接受（例如收到停止信号时发的 `cancel`）：`a = max(a, 新命令的接受点)`，接着第 3 步。

为什么对：
- 接受这条命令时驱动置了欠（{#driver} 第 10.1 步），所以之后一定还有一条 `Settled`；它在这条命令的事件之后发到同一个广播上，读到它时 `seen >= a`。
- 接受之前发的 `Settled`：命令落了事件时，`a` 比那时已发布的所有事件的 seq 都大，读到它时 `seen < a`，丢掉。订阅在接受之后才登记的，`head() >= a`，这条订阅上的 `Settled` 都是登记之后发的，本来就在接受之后。
- 重新订阅时 `settled()` 是 `Some(s)`：登记时标记不欠，说明接受点之前（含这条命令）被接受的输入都已经发过 `Settled`，之后也没有被接受的输入（被接受就会置欠）；被拒的输入不改状态，所以 `s` 就是最后那条 `Settled` 的状态。
- 重新订阅时驱动已经停了：`settled()` 照标记取（{#subscribe} 第 2 步），有两种情况。标记欠着 → `None` → 回到第 3 步，新流第一项就是 `Err(Stopped{..})`，按出错处理（例如驱动在一轮中途落盘失败）。标记不欠 → `Some(s)`：这条命令被接受时置了欠，清掉标记的只有发出 `Settled` 的第 12 步，所以这条命令的 `Settled` 在驱动停之前已经发过，`s` 就是结果。
- 没落事件的命令（`a` 是原来的最后一条）可能拿到它被接受之前的那条 `Settled`：那条之后没有新事件，状态只由事件决定，所以状态和它自己的那条一样，结果等价。
- Phase 2 的 `agent` 工具等子会话的结果也照这一条。它另有一个 `base`（发消息之前那条订阅的 `head()`），只用来收集这一次的回答和用量，不参与等结果（`14-phase2.md#agent-start` 第 10 步）。

不许用的两种等法：
- 只等“下一条 `Settled`”：`Settled` 不带归属。扩展在会话空闲时 `emit`（被接受就欠一条，随即发出）、调用方自己在等待中发的 `cancel`、Phase 3 的多个输入来源，都会多出 `Settled`；只认下一条会把上一轮的当成这一轮的，命令提前返回，下一条命令又拿到这一轮的。
- 用 `status()`（或流上读到的状态）是不是 `Running` 判断停没停：给暂停着的会话发消息只排队，状态一直是 `Suspended{Paused}`，不是 `Running`，可这条消息被接受后仍欠一条 `Settled`；照状态判断会提前返回，随后那条 `Settled` 又被下一条命令当成自己的。`status()` 和订阅也不是同一时刻取的。

## 13 打开和恢复 {#recover}

`open(store, id, over)` 的步骤：
1. `is_session_id(id)` 为假 → `Store(BadSessionId{id})`。
2. 运行时的表里已有 → `Store(Locked{id})`；否则占位，记下这一项的代号，造占位守卫（会话表和守卫的规矩见 {#assemble} 里 `Runtime::new` 后面那两段）；之后任何一步失败返回，或者这次调用的 future 被丢掉，占位都由守卫按代号去掉。
3. `registry.stores.get(store)` → 查不到 `UnknownName{table: "stores"}`。
4. `lock = store.lock(id)` → `Store(e)`（不存在 `NotFound`，别的进程开着 `Locked`）。
5. `log = store.read(id, 1)` → `Store(e)`。
6. 日志为空或第一条不是 `SessionStarted` → `Store(Corrupt{message: "the session has no SessionStarted event"})`；`over.root` 是 `Some(want)` 时：`real_path(SessionStarted.root)` 出错或不等于 `want` → `WrongRoot{session_root, cwd_root}`，什么都不落。
7. 折叠：`State::new()` 依次 `evolve` 每条事件。
8. 当前条目：日志里最后一条 `Custom{owner: "runtime", kind: "model_switch"}` 的 `data.to`；没有就是 `names.model`。`over.model` 是 `Some(m)` 且 `m` 不等于当前条目：`models.get(m)` 查不到 → `UnknownName{table: "models", name: m}`；查到就换成 `m`，记下要落 `model_switch{from: 旧, to: m}`。
9. 用当前条目和 `SessionStarted.names` 做 `start` 的第 5–9 步。
10. `env = factory(Path::new(&SessionStarted.root), &over.ro_roots)` → `Env(e)`。
11. `assemble(&registry, &prompts, &options.ext, id, &names, env.clone(), &over.ro_roots, &log)`：`ro_roots` 传 `over.ro_roots`，就是第 10 步交给 `factory` 的那一份。
12. 存装配记录的两个内容块（同 `start` 第 14 步）。
13. 造 `EffectCtx`：`log`、`state` 是第 5、7 步的；`ask = over.ask`。
14. `started = None`；`inputs` = 先 `CustomEmit{owner: "runtime", kind: "assembly", data: {"system": <BlobRef>, "tools": <BlobRef>}}`，换了模型再加 `CustomEmit{owner: "runtime", kind: "model_switch", data: {"from": "<旧>", "to": "<新>"}}`，最后 `Recover`。
15. `driver::spawn`（`on_exit` 同 `start` 第 17 步：按代号去掉）。失败 → 原样返回，这时收尾已经做完（{#driver} 第 3 步），调用方接着就能再 `open`；成功 → 同 `start` 第 18 步：表项还是第 2 步放的那一项就换成 `Session`，已经不是了就不放回去，两种情况都解除守卫、返回这个 `Session`。`spawn` 还没返回、这次调用的 future 就被丢掉：同 `start` 第 17 步。

- 会话已 `Ended`：三个输入都被内核拒成 `Ended`（只写诊断），`open` 照样成功，`status()` 是 `Ended`。
- 内核 T14 的 `Recover`：每个 `Running` 的调用落 `ToolResult{Unknown}`；阶段原来是 `Model` 或 `Exec` 再落 `Suspended{Interrupted{Crashed}}`；不自动继续。

崩溃点（每个落盘的前后各一个点）和恢复后的状态：

| # | 崩在哪 | 日志里最后一条 | 重新 `open` 之后 |
|---|---|---|---|
| 1 | `start` 的 `create` 之后、`SessionStarted` 落盘之前 | 无（空会话） | 同一编号再 `start` 会接手这个空会话，当新会话开（{#assemble} 第 12、13 步）；`open` 仍报 `Store(Corrupt{"the session has no SessionStarted event"})` |
| 2 | `SessionStarted` 落盘之后、装配记录之前 | `SessionStarted` | 落装配记录；`Recover` 不落事件；`Idle` |
| 3 | 装配记录落盘之后 | `Custom assembly` | 再落一条装配记录；`Idle` |
| 4 | `send` 的钩子 3 之后、`Inbound` 落盘之前 | 上一批的最后一条 | 这条消息不在；`send` 没返回 `Ok`，调用方重发（带 `request_id` 的不会重复） |
| 5 | `Inbound` 落盘之后（`Prepare` 在途） | `Inbound` | 阶段 `Model` → 落 `Suspended{Interrupted{Crashed}}`；对外 `Interrupted{Crashed}`；调用方 `Resume{Continue}` 接着做 |
| 6 | 内容入口存了全文之后、引用它的事件落盘之前 | 上一批的最后一条 | 内容块没人引用，只占总量上限；其余同 4、5、11 里对应的那种 |
| 7 | `Prepared` 那一批之后（`Usage`、`Compacted`、注入的 `Inbound`；`CallModel` 在途） | 那一批的最后一条 | 同 5 |
| 8 | `ModelDone` 那一批之后，没有工具调用 | `Usage` | 阶段 `Idle`，`Recover` 不落事件 |
| 9 | `ModelDone` 那一批之后，有工具调用（`Gate` 在途） | `Usage` | 阶段 `Exec`、调用都是 `Pending` → 只落 `Suspended{Interrupted{Crashed}}`；`Resume{Continue}` 之后按 T12 走 |
| 10 | `Gated` 那一批之后，要批准 | `Suspended{Approval}` | 阶段 `AwaitApproval` → 不落事件；照常批准 |
| 11 | `Gated` 那一批之后，开了一波（`Exec` 在途） | `ToolStarted` | 每个 `Running` 的调用落 `ToolResult{Unknown}`，再落 `Suspended{Interrupted{Crashed}}` |
| 12 | 一个 `ToolDone` 那一批之后，同一波还有在跑的 | `ToolResult` | 同 11，只给还在跑的落 `Unknown` |
| 13 | 一波最后一个 `ToolDone` 之后（下一个 `Prepare` 在途） | `ToolResult` | 阶段 `Model` → 只落 `Suspended{Interrupted{Crashed}}` |
| 14 | `Cancel{Now}` 那一批之后（中止在做） | `Suspended{Interrupted{Cancelled}}` | 还在跑的调用落 `Unknown`；阶段已是 `Stopped`，不再落 `Suspended` |
| 15 | `Custom`（工具 `emit`、`hook_failed`）落盘之后 | `Custom` | 按当时的阶段，同 5、11、13 |
| 16 | `open` 时 `model_switch` 落盘之后、`Recover` 之前 | `Custom model_switch` | 当前条目是新的；照常落装配记录、`Recover` |
| 17 | `append` 写了一半 | 半行 | `read` 不算它、也不截；下一次拿写锁时截掉（`08-std-store-env.md#lock`） |

## 14 句柄背后的实现和默认的三样 {#links}

`LiveRuntimeLink`（`runtime.rs`，`RuntimeHandle` 的真实现，实现包内接口 `RuntimeLink`）：拿着运行时共享部分的弱引用。
1. `start(cfg)` → 运行时还在就调 `Runtime::start(cfg)`，成功返回编号（会话一般留在表里；驱动在 `start` 第 18 步之前就停了的不放回去，之后按编号查是 `NotOpen`）；运行时没了 → `Err(Stopped{message: "the runtime is gone"})`。
2. `open(store, id, over)` → 运行时还在就调 `Runtime::open(store, id, over)`，成功返回编号；运行时没了 → `Err(Stopped{message: "the runtime is gone"})`。
3. `send(id, inbound, request_id)`、`continue_(id)`、`cancel(id, mode)`，返回值都是 `Result<Seq, CallError>` → 表里查 `id`：查到就调 `Session` 的 `send`、`resume(ResumeCause::Continue)`、`cancel`，结果原样返回（接受时是接受点，{#wait}）；查不到（含只有占位、运行时没了）→ `Err(Failed(NotOpen{id}))`。
4. `subscribe(id, from)` → 查到 `Ok(session.subscribe(from))`；查不到 `Err(NotOpen{id})`。
5. `status(id)` → 查到 `Ok(session.status())`；查不到 `Err(NotOpen{id})`。

下面两个链接和三样默认实现的 `impl` 在 `src/links.rs`（一张卡）；`runtime.rs` 只留 `LiveRuntimeLink` 和三个默认实现的结构体本身。

`LiveEmitLink`（`Emitter` 的真实现）：字段 `owner: String`、`mailbox: mpsc::WeakSender<Mail>`。`emit(kind, data)`：
1. `mailbox.upgrade()` 为 `None` → `Err(Reject::Ended)`。
2. 寄 `Command{input: CustomEmit{owner, kind, data}, reply}`；寄不出去 → `Err(Reject::Ended)`。
3. 等回复：`Ok(_)`（接受点，这里不用）→ `Ok(())`；`Err(Rejected(r))` → `Err(r)`；`Err(Failed(_))` 或回复口断了 → `Err(Reject::Ended)`。
- 用弱引用：驱动手里的 `ctx` 带着这些 `Emitter`，用强引用信箱就永远不会关。

`LiveModelLink`（`ModelCaller` 的真实现）：字段 `registry: Arc<Registry>`、`models: Arc<Table<ModelEntry>>`、`current: String`（会话当前的条目名）、`secrets: Arc<dyn Secrets>`、`effort: Option<Effort>`、`cancel: CancelToken`（造它的那个 `Prepare` 的信号）、`blobs: Blobs`（`Blobs::new(会话的 store, 会话编号)`，由 `start`、`open` 造 `ModelCallerFactory` 时放进去）。`call(model, system, messages)`：
1. 条目名 = `model`，`None` 用 `current`。`models.get` 查不到 → `Err(ModelError{class: Invalid, message: "unknown model entry: <名字>", usage: None})`。
2. `registry.providers.get(&entry.protocol)` 查不到 → `Err(ModelError{class: Invalid, message: "unknown provider: <protocol>", usage: None})`。
3. `images = effects::model::load_images(&self.blobs, &entry, &messages).await`（规矩见 {#model} 第 3 步后面那段，和 `CallModel` 执行器用同一个函数）；`req = ModelRequest{sink: DeltaSink::channel(1).0, model: 条目名, entry, models, secrets, effort, system, tools: [], messages, images}`。
4. `guarded(provider.stream(req, cancel), None)`：`Ok(r)` → `r`；`Err(Panicked{m})` → `Err(ModelError{class: Invalid, message: "the provider panicked: <m>", usage: None})`；`Err(Cancelled)` → `Err(ModelError{class: Invalid, message: "the runtime is shutting down", usage: None})`。

`SystemClock::now_ms()`：`SystemTime::now().duration_since(UNIX_EPOCH)` 的毫秒数；早于 1970 年返回 0；超过 `u64` 取 `u64::MAX`。

`RandomIds::session_id()`：16 个小写十六进制字符。做法：`RandomState::new().build_hasher()`，依次写入现在的纳秒数（`SystemTime`，早于 1970 年用 0）、一个进程内从 0 起每次加 1 的 `AtomicU64` 计数、`std::process::id()`，取 `finish()`，`format!("{:016x}", h)`。结果一定过 `is_session_id`。

`EnvSecrets::get(key)`：`KeyRef::Env(名字)` → `std::env::var(名字)`：
- 有值且不是空串 → `Ok(值)`。
- 没设或空串 → `Err(SecretError{message: "environment variable <名字> is not set"})`。
- 不是合法 Unicode → `Err(SecretError{message: "environment variable <名字> is not valid UTF-8"})`。
- 错误文字里不带值。

## 15 诊断出口 {#diagnostics}

`ctx.diagnostics` 是 `None` 时什么都不写。每行一条，不带换行符；`<毫秒>` 是 `tokio::time::Instant` 量的耗时（`as_millis()`），暂停时钟的测试里是 0。

| 谁写 | 原文 |
|---|---|
| `Prepare` 执行器 | `effect start prepare epoch=<epoch>`；`effect done prepare epoch=<epoch> -> <Prepared 或 PrepareFailed> in <毫秒> ms` |
| `CallModel` 执行器 | `effect start model epoch=<epoch> upto=<upto>`；`effect done model epoch=<epoch> upto=<upto> -> <ModelDone 或 ModelFailed> in <毫秒> ms`；每个 `Retry` 一行 `model retry: attempt <attempt>, class <class>, delay <delay_ms> ms` |
| `Gate` 执行器 | `effect start gate epoch=<epoch> calls=<个数>`；`effect done gate epoch=<epoch> calls=<个数> -> Gated in <毫秒> ms` |
| `Exec` 执行器 | `effect start exec call=<call>`；`effect done exec call=<call> -> ToolDone in <毫秒> ms` |
| 调钩子的地方（`Prepare`、`Gate`、内容入口、驱动） | `hook <扩展名> <钩子> ok in <毫秒> ms`；`hook <扩展名> <钩子> failed in <毫秒> ms: <原因>`（原因见 {#hooks} 表右列） |
| 驱动 | `input rejected <输入变体名>: <Reject 的 Debug>`；`effect abort`；`driver stopped: <message>` |

- `<输入变体名>` 是 `Input` 的变体名：`Send`、`Resume`、`Cancel`、`Recover`、`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`Gated`、`ToolDone`、`CustomEmit`。
- `<class>` 是 `FailClass` 序列化的名字。
- 诊断不影响事件、结果和退出码。

## 16 运行时的 Custom 种类 {#custom-kinds}

`owner` 都是 `runtime`。名字 `runtime`、`kernel` 留给系统，扩展不能叫这两个名字（{#assemble} 第 2 步）。

| `kind`（常量） | 什么时候落 | `data` |
|---|---|---|
| `assembly`（`KIND_ASSEMBLY`） | 每次 `start`、`open`，第一步 | `{"system": <BlobRef>, "tools": <BlobRef>}`：两个内容块的引用（`{"hash", "len", "media_type"}`），系统提示词是 `text/plain`，工具说明是 `application/json`（按名字排序的 `ToolSpec` 数组） |
| `model_switch`（`KIND_MODEL_SWITCH`） | `open` 时 `Overrides.model` 和当前条目不同 | `{"from": "<旧条目名>", "to": "<新条目名>"}` |
| `hook_failed`（`KIND_HOOK_FAILED`） | 钩子 4 出错 | `{"ext": "<扩展名>", "hook": "on_event", "message": "<原因>"}` |

## 17 固定英文原文 {#strings}

运行时写出的固定文字全在这里，测试逐字比。汇总表在 `12-errors.md`。

| 原文 | 在哪 |
|---|---|
| `[content removed by a filter]`、`[content was too large to keep]`、`[content erased at the user's request]`、`[content withdrawn by its source]` | {#model} 第 3 步 |
| `[The call was not run: permission was denied.]`、`[The call was not run: the run was stopped first.]`、`[The call was started, but its outcome is unknown. It may or may not have taken effect. Check before retrying.]` | {#model} 第 3 步 |
| `[full content: blob:<hash>, <len> bytes; read it with the read tool]` | {#model} 第 3 步 |
| `[The approver changed the arguments to: <json>]` | {#exec} 第 6 步 |
| `model call failed (<class>); retrying in <秒>s (attempt <n>)` | {#model} 第 6 步 |
| `approval is not available in this session` | {#gate} 第 3.6 步 |
| `unknown call: <call>`、`unknown tool: <name>`、`the arguments are not valid JSON`、`the output hit the token limit before the arguments were complete; send the call again in smaller pieces`、`the tool panicked while checking the arguments: <m>`、`the resolved path is not valid UTF-8: <path>` | {#gate} |
| `path is outside the allowed roots: <path>`、`path is in a read-only root: <path>`、`path not found: <path>`、`the environment is unavailable: <message>`、`could not start a process: <message>`、`i/o error: <message>` | `EnvError` 的 `Display`（`traits.rs`，唯一出处）；闸门 {#gate} 第 3.3 步写 `e.to_string()` |
| `output withheld`、`the session's blob quota (<limit> bytes) is used up`、`storage error: <e>` | {#exec}、{#ingest} |
| `the tool panicked: <m>`、`the tool did not stop within <n> ms after it was cancelled` | {#exec} |
| `compaction failed: <m>`、`the compactor panicked: <m>`、`cancelled` | {#prepare} |
| `the provider panicked: <m>`、`unknown model entry: <name>`、`unknown provider: <protocol>` | {#model}、{#links} |
| `the runtime panicked: <m>`、`the runtime is shutting down` | {#once}、{#hooks}、{#driver} |
| `extension <名字>: <钩子> failed: <m>`、`extension <名字>: <钩子> panicked: <m>`、`extension <名字>: <钩子> timed out after <ms> ms` | {#hooks} |
| `could not write the session log: <e>`、`the session driver panicked: <m>`、`the session was dropped`、`the session stopped` | {#driver}、{#subscribe} |
| `the runtime is gone` | {#links} |
| `extension name is reserved`、`extension is listed twice`、`the extension reports a different name: <name>`、`the extension panicked: <m>`、`tool <键> reports a different name: <名>`、`tool name is reserved: <名>`、`tool name is already taken: <name>`、`tool name is not valid: <名>` | {#assemble} |
| `the session root is not valid UTF-8: <path>`、`the session has no SessionStarted event` | {#assemble}、{#recover} |
| `environment variable <名字> is not set`、`environment variable <名字> is not valid UTF-8` | {#links} |
