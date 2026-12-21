# 14 Phase 2 的增量约定

> 范围：Phase 2（第 10–14 步）在 Phase 1 上加的全部东西：搜索工具、并行键、角色、子 agent、命令、包、命令行的新开关、工厂的用法、版本号（发布走 Phase 0 那条路）、编程提示词和评测。
> 架构依据：`docs/02-architecture.md` 第 1 节（R2-1 到 R2-7）、第 5 节（5.2、5.4 G9）、第 12 节、第 14 节、第 16 节（Phase 2 的步骤表）、第 17 节。
> 读法：Phase 2 的文件现在还不存在，由骨架卡 `P2-G01` 建（{#p2-skeleton}）。本文件里的 Rust 代码块是 `P2-G01` 要写下的类型和签名；`P2-G01` 合并之后以源码为准，两边不一致算 spec 的 bug，停下上报。
> 给模型看的句子一律英文，逐字照抄，测试逐字比。

## 0 一览 {#p2-overview}

| 步 | 做什么 | 新文件 | 改的已有文件 | 卡 |
|---|---|---|---|---|
| P2-0 | 骨架：桩、资产、依赖、模块声明、`register()` 条目、golden | 见 {#p2-skeleton} | 见 {#p2-skeleton} | `P2-G01` |
| 10 | `grep`、`find`、`ls`；write、edit 报 `Keyed` | `tools/grep.rs`、`find.rs`、`ls.rs` | `tools/write.rs`、`edit.rs` | `P2-S01`、`P2-S02`、`P2-S03` |
| 11 | 角色、子 agent、A8 | `config/roles.rs`、`tools/agent.rs`、`ext/agents.rs` | 运行时：`parent`、工具 `emit` 的归属、`close` | `P2-X01`、`P2-R01`、`P2-S04`、`P2-S08`、`P2-S09`、`P2-X02` |
| 12 | 命令、包、`--agent`、`--request-id`、`--pack` | `config/commands.rs`、`config/packs.rs` | `config/loader.rs`；`agent-cli/src/` 下的 `args.rs`、`open.rs`、`doctor_config.rs`、`feed.rs`、`print.rs`、`oneshot.rs`、`interactive.rs`、`run.rs`（只做加法，Phase 1 的签名不改；哪个文件归哪张卡、改什么见 {#p2-cli} 的“按文件分工”） | `P2-S05`、`P2-S06`、`P2-S07`、`P2-C01`、`P2-C03` |
| 13 | 空号 | 无 | 无 | 无 |
| 14 | `evals/coding` 和成绩表；门 G2 收口；版本改成 `0.2.0`、打 `v0.2.0`（{#p2-version}） | `evals/coding/**` | 根 `Cargo.toml` | `P2-X04`、`P2-C02` |

- 第 13 步是空号：发布和安装是 Phase 0 的事，Phase 2 的功能经 Phase 0 的发布路径发出去（{#p2-version}）。
- 第 15 步是空号（工厂的操作界面在工厂仓库）。
- 路径都相对仓库根；`tools/`、`ext/`、`config/` 指 `crates/agent-std/src/` 下的目录。

## 1 内核和运行时的增量 {#p2-increments}

结论：内核和运行时的接口只加可选的字段和枚举值，已有的不改（`SessionStarted.parent`、`SessionConfig.parent`、`HookCtx.parent`、`Layer::Pack`；`Layer` 因为 `Pack` 带名字不再是 `Copy`，{#packs} 11.3 第 1 条）；运行时另加一个方法 `close`（{#p2-close}，不算在七个调用里）；另有一条归属规矩（{#p2-emit-owner}）。事件 11 种、输入 11 种、effect 5 种、`decide`、`evolve`、七个调用、六个接口的方法都不变；约定版本号仍是 1。

### 1.1 内核：`SessionStarted.parent` {#p2-parent}

`P2-G01` 在 `crates/agent-kernel/src/event.rs` 加一个类型、一个字段：

```rust
/// 子会话的来历（P2-A）：父会话、父会话里开它的那次 `agent` 调用、深度。根会话没有这个字段。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Parent {
    /// 父会话的编号。
    pub session: SessionId,
    /// 父会话里那次 `agent` 调用的编号。
    pub call: CallId,
    /// 深度：父会话的深度 + 1。根会话的深度是 0（不带这个字段）。
    pub depth: u32,
}

// EventBody::SessionStarted 在 labels 后面加：
        /// 子会话的来历（P2-A）；根会话没有。可选字段，版本号不加（S6）。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        parent: Option<Parent>,
```

1. `crates/agent-kernel/src/codec.rs` 的 `KnownEventBody`（手写反序列化的镜像）同样加这个字段，写法一字不差。
2. `crates/agent-kernel/src/lib.rs` 把 `Parent` 导出（和 `Names`、`Limits` 同一处）。运行时从内核重新导出，不另定义。
3. 内核里所有 `EventBody::SessionStarted { .. }` 的模式匹配照编译器的提示补上字段或 `..`；`decide`、`evolve`、`view` 不读它。参考模型 `model/kernel_model.py` 不改：它照 S5 忽略不认识的字段。
4. JSON 形状（键按这个顺序写出；没有 `parent` 时整个键不出现）：

```json
{"v":1,"seq":1,"at_ms":1000,"body":{"type":"SessionStarted","session":"k1","root":"/work","names":{"model":"m","env":"local","compactor":"summary","tools":["read"],"extensions":["agents"],"profile":"default","role":"reviewer"},"limits":{"max_cost_micros":2500},"labels":[],"parent":{"session":"p1","call":"c3_0","depth":1}}}
```

5. golden 日志：`P2-G01` 加 `crates/agent-kernel/tests/data/golden/v1/child_session.jsonl` 和 `child_session.expect.json`。日志 4 行：上面这条 `SessionStarted`；`Inbound{origin: User, content: [Text "Review src/lib.rs"]}`；`AssistantMessage{content: [Text "No problems found."], stop: EndTurn, model: "m", upto: 2}`；`Usage{model: "m", served_by: "m", input_tokens: 10, output_tokens: 5, cost_micros: 7}`（别的数字字段为 0，`call` 不写）。两个文件都由 `model/gen_golden.py` 生成，不手写：在里面加一个场景 `child_session`（参考模型不认识 `parent`，由脚本在写出第 1 行时把这个键原样加上），再按 `model/README.md` 的命令重跑。别的 golden 文件重跑后必须逐字不变。目录还是 `v1`：版本号没变。

### 1.2 运行时：两个可选字段 {#p2-runtime-fields}

`P2-G01` 加字段，`P2-R01` 接线：

```rust
// crates/agent-runtime/src/runtime.rs，SessionConfig 末尾加：
    /// 子会话的来历（P2-A），原样记进 `SessionStarted.parent`；根会话是 `None`。
    pub parent: Option<Parent>,

// crates/agent-runtime/src/traits.rs，HookCtx 末尾加：
    /// 这个会话的 `SessionStarted.parent`（P2-A）；根会话是 `None`。`agents` 扩展在钩子 2 里看深度用。
    pub parent: Option<Parent>,
```

运行时的规矩：
1. `start(cfg)`：`cfg.parent` 原样写进第一条事件的 `parent`。
2. `open(..)`：从日志的第一条事件取 `parent`，在内存里记住。
3. 每次调钩子 1、2、3、4，`HookCtx.parent` 填第 1、2 步得到的值。
4. `Overrides` 不加 `parent` 字段：`parent` 只在开会话时给，之后不能改（`root` 是 Phase 1 加的）。
5. `P2-G01` 顺手改：工作区里每个 `SessionConfig { .. }` 字面量补 `parent: None`；`testkit::hook_ctx` 造的 `HookCtx` 补 `parent: None`（测试要别的值就在拿到之后改这个公开字段）；工作区里别的 `HookCtx { .. }` 字面量（Phase 1 的运行时自己造的：driver、effects、ingest，文件见 {#p2-skeleton} 16.2 第 4 条）也先补 `parent: None`，骨架合并时才编得过，由 `P2-R01` 换成第 3 条的真值。

### 1.3 运行时：工具发的 `Custom` 归谁 {#p2-emit-owner}

`Custom.owner` 由运行时填（`docs/02-architecture.md` 3.3 第 10 条）。工具经 `ToolCtx.emit` 发的 `CustomEmit`，`owner` 按这张表填：

| 工具从哪来 | `owner` |
|---|---|
| 某个扩展装配时交出来的（`Assembly.tools`） | 那个扩展的名字 |
| 工具表（`Registry.tools`） | 工具名 |

- 理由：`agent` 工具由 `agents` 扩展交出（{#agents-ext}），它发的 `child_started`、`child_done` 要落成 `owner = "agents"`，重开会话时才会出现在 `agents` 扩展的 `AssembleCtx.own_events` 里。
- Phase 1 的运行时如果已经按别的写法填，`P2-R01` 改成上表；扩展交出的工具在 Phase 1 只有 MCP 工具，它们不发 `CustomEmit`，所以这一改不影响 Phase 1 的日志。

### 1.4 为什么约定版本号不加一 {#p2-no-bump}

1. S6：给已有事件加可选字段不加版本号；加变体才加。
2. 老日志（Phase 1 写的）没有 `parent`：读出来是 `None`，就是根会话。
3. 新日志给 Phase 1 的程序读：不认识的字段忽略（S5），子会话被当成根会话打开，能读能续，只是看不到来历。日志只追加，第一行不会被重写，字段不会丢。
4. 运行时的两个新字段不进日志：`SessionConfig`、`HookCtx` 是进程里的类型，和日志格式无关。

### 1.5 不变的 {#p2-unchanged}

- 事件、输入、effect 的种类和字段（除了 `SessionStarted.parent`）。
- 并行键（`Keyed`）和 `request_id` 去重 Phase 1 的内核里已经有，Phase 2 只是工具开始报 `Keyed`、命令行开始传 `request_id`。
- 运行时的七个调用、六个接口的方法、`Update` 流。`close`（{#p2-close}）是加的，不算在七个调用里。
- `Store` 不变（擦除是 Phase 3 的事）。

### 1.6 运行时：`close` {#p2-close}

`P2-G01` 加方法（只加不改），`P2-R01` 写函数体：

```rust
// crates/agent-runtime/src/runtime.rs，impl Session 加（函数体 todo!()，归 P2-R01）：
    /// 关掉这个会话（R15，不经过内核，不算在七个调用里）：收尾和驱动循环退出时一样，订阅流正常结束、不带 `Stopped`；不落事件。
    pub async fn close(&self)

// crates/agent-runtime/src/handles.rs，impl RuntimeHandle 加（真的转发；RuntimeLink 加同名方法，
// runtime.rs 的 LiveRuntimeLink 实现它（函数体 todo!()，归 P2-R01），testkit/ctx.rs 的实现返回 NotOpen{id}）：
    /// 按编号关掉本进程里打开着的会话；没打开是 `NotOpen{id}`。
    pub async fn close(&self, id: &SessionId) -> Result<(), RuntimeError>
```

规矩：
1. 效果和驱动循环退出时的收尾一样（{#p2-runtime-behavior} 第 5 条），顺序：中止在途的事 → 放掉写锁、关掉这个会话装配出来的东西（MCP 服务的进程等）、从本进程的表里去掉 → 订阅流正常结束，不带 `Err(Stopped)`。
2. 不落任何事件。在途的事等同进程被杀：下次 `open` 走 `Recover`。所以调用方先等停稳，再关。
3. 和 `status` 一样不经过内核。
4. `close` 返回时收尾已经全部做完：之后可以立刻重新 `open` 同一个会话。
5. 关的那一刻已经在读的订阅流正常结束，不带错误。
6. 关掉以后还拿着这个 `Session` 的：`status()` 返回最后的状态；`send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`，`message` 是固定的 `session closed`；`subscribe` 的流第一项是 `Err(Stopped{message: "session closed"})`，然后结束。
7. 再关一次什么都不做（`Session::close` 直接返回）。运行时句柄按编号关一个已经关掉的会话：它已经不在本进程的表里，是 `NotOpen{id}`。
8. 谁用：`agent` 工具在每次调用结束时关掉子会话（三种情况见 {#agent-result} 第 3 步的第 4 条）；Phase 3 的宿主卸掉空闲会话（`15-phase3.md`）。Phase 1 不提供。

### 1.7 Phase 2 依赖的运行时行为 {#p2-runtime-behavior}

这几条是 Phase 1 运行时的行为（`05-runtime-driver.md`），Phase 2 不改，子 agent 的设计依赖它们：
1. 一批事件落盘、折叠之后，驱动循环按这个顺序做三件事：先发给订阅方（不等）；再逐条调钩子 4（按 seq；每条事件按配置顺序逐个扩展调，等它返回、出错或超时）；最后才起这一批的 effect。钩子 4 跑着的时候驱动循环不收别的输入，取消也要等它。这一批自己带的 `Abort` 例外，在发布之前执行；排在信箱里的取消命令仍然要等前面的钩子 4。所以除 `Abort` 以外，任何 effect 开始时，它那一批和之前所有事件的钩子 4 都已经调完。
2. 钩子 4 在处理 `Custom{owner="runtime", kind="hook_failed"}` 这条事件时再出错，不再记新的 `hook_failed`，只写诊断出口。
3. `Settled`（`05-runtime-driver.md#driver`）：驱动循环记一个标记“欠一条停稳通知”。任何输入被接受（命令、effect 回报、`emit`、内部输入；产没产生事件都算）就置成欠。每处理完一封信（不管接受还是拒绝）都做停稳检查：欠着、没有在跑的事、信箱空 → 把标记清掉，发一条 `Settled{当前状态}`。
   - 重复 `request_id` 的 `send`（接受但不产生事件）之后也发。同一个状态的 `Settled` 可能连着出现：调用方把它当成“此刻停稳了”，不当成“状态变了”。
   - 被拒的输入自己不引出 `Settled`，但不妨碍补发之前欠下的那条：最后一个 effect 回报被接受时信箱里正排着一个会被拒的命令（例如这时到的 `cancel`），这个命令被拒之后照样做停稳检查，这一轮的 `Settled` 照样发出。
   - `start`、`open` 返回之前，第一步（落 `SessionStarted`，或 `Recover`）已经整个处理完，包括钩子 4 和那条 `Settled`（这时还没有订阅方，没人收到）。
   - `subscribe` 补完落盘事件之后不补发 `Settled`。`Settled` 不带归属：扩展在会话空闲时 `emit`、调用方自己发的 `cancel` 都会多出一条，所以不能只等“发完命令之后的下一条 `Settled`”。等命令的结果照 `05-runtime-driver.md#wait`，摘要（和 `11-cli.md#updates` 逐字相同）是：
     - 等一条命令的结果（`05-runtime-driver.md#wait`）：命令返回接受点（`Seq`）；在订阅流上读，记“见过的最大 seq”（这条订阅的 `head()` 和读到的每条事件的 seq 里最大的）；见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才是结果，在它之前读到的 `Settled` 丢掉。
     - 等的时候又发了命令：被接受 → 接受点取两者里大的；被拒 → 接受点不变。
     - `Lagged{resume_from}`：丢掉旧流，从 `resume_from` 重新订阅，见过的最大 seq 取大（新订阅的 `head()` 一定不小于接受点）；先看新订阅的 `settled()`：`Some(状态)` → 结果就是它；是 `None` → 回到上面接着读（处理过的 seq 跳过），读到的第一条 `Settled` 就是结果。
   - 命令的返回值：`Session::send`、`resume`、`cancel` 和 `RuntimeHandle` 的 `send`、`continue_`、`cancel` 返回 `Result<Seq, CallError>`，`Ok(seq)` 的 `seq` 就是接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后一条）。
4. 对已经打开的会话再 `open`：不管是本进程还是别的进程打开着，都返回 `Store(Locked)`。一个会话同一时刻只有一个驱动循环。运行时先查自己的表，查到就直接返回，不去碰锁文件。`Overrides` 只在真正打开时生效。
5. 驱动循环退出有三种情况：落盘失败；驱动任务自己 panic（Store 的 panic 就是这种）；这个会话的 `Session` 克隆和运行时的表都丢掉了、也没有在途的事（`message` 是 `the session was dropped`）。`Ended` 之后驱动循环不退出，之后的输入照常由内核拒绝成 `Ended`。三种情况走同一套收尾、同一个顺序：中止在途的事 → 放掉写锁、关掉这个会话装配出来的东西（MCP 服务的进程等）、从本进程的表里去掉 → 订阅流收到 `Err(Stopped{message})`（`message` 带原因）然后结束。订阅流一结束就可以立刻重新 `open`。
6. 驱动循环退出之后还拿着 `Session` 的：`status()` 照旧返回最后一次折叠出来的状态，不出错、不等；`send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`；`subscribe` 的流第一项就是 `Err(Stopped)`，然后结束（不补事件，要读就重新 `open`）。运行时句柄按编号查不到的会话是 `NotOpen`。`Ended` 的会话 `status()` 是 `Ended`。
7. 主动关掉一个没结束的会话：Phase 2 加的 `close`（{#p2-close}）。

## 2 搜索工具的共同规矩 {#search-common}

`grep`、`find`、`ls` 三个工具共用。只经 `ctx.env` 碰文件（D10：`tools/` 里不许出现 `std::fs`、`tokio::fs`、`std::process`）。不起外部程序。

1. 起点：参数 `path`，没给就是 `"."`。`ctx.env.resolve(path, Access::Read)` 得到真实路径。出错 → 返回 `Error`，内容一个 `Text` 块，文字就是 `e.to_string()`：`EnvError` 的 `Display`（`04-runtime-contracts.md#env`）。给模型看的这六句只有这一个出处，工具不另写一套。六种变体的文字（`<path>` 是传给 `resolve` 的原文，例如 `../x`）：

| `EnvError` | 文字（`e.to_string()`） |
|---|---|
| `OutsideRoot{path}` | `path is outside the allowed roots: <path>` |
| `ReadOnly{path}` | `path is in a read-only root: <path>` |
| `NotFound{path}` | `path not found: <path>` |
| `Unavailable{message}` | `the environment is unavailable: <message>` |
| `Spawn{message}` | `could not start a process: <message>` |
| `Io{message}` | `i/o error: <message>` |

2. 起点用 `ctx.env.metadata` 看种类：出错 → 同第 1 条，`Error` 的文字是 `e.to_string()`。`File` 只看这一个文件（`ls` 例外，见 {#ls}）；`Dir` 往下走；`Symlink`、`Other` → `Error` `not a file or directory: <path>`。
3. 往下走（`grep`、`find`）：深度优先，每个目录用 `ctx.env.read_dir`，按名字的字节序处理。某个目录的 `read_dir` 出错（遍历中途读不了这个路径，起点那个目录也算）→ 整个调用返回 `Error` `cannot read <path>: <e>`：`<path>` 是这个目录按第 4 条的写法（起点就写参数 `path` 的原文），`<e>` 是 `e.to_string()`（`Display` 的文字，不是 `Debug`）。
   1. 名字以 `.` 开头的文件和目录跳过（起点本身不跳过）。`.git` 也因此跳过。
   2. `Symlink` 不跟进去；`grep` 不读它；`find` 把它当文件列出（匹配的话）。
   3. `Other` 跳过。
   4. `.gitignore`：只认这一种文件（不认 `.ignore`、全局的 git 排除、`.git/info/exclude`）。
      - 起点在会话根目录下面时，先把从根目录到起点（含两端）每一级目录里的 `.gitignore` 读进来；往下走时，每进一个目录读它的 `.gitignore`。
      - 读：`ctx.env.read`；读不了或不是 UTF-8，当它是空的。
      - 每份 `.gitignore` 用 `ignore::gitignore::GitignoreBuilder::new(<它所在的目录>)`，逐行 `add_line(None, 行)`；某一行加不进去就跳过那一行；`build()` 失败当它是空的。
      - 判断一个路径：从最深的一份往上问 `matched(路径, 是不是目录)`：`Ignore` → 跳过；`Whitelist` → 不跳过；`None` → 问上一级。都 `None` → 不跳过。被跳过的目录不往下走。
   5. 起点不在会话根目录下面（在只读根里）：只用往下走时遇到的 `.gitignore`。
4. 输出里的路径：相对会话根目录（`ctx.env.root()`），分隔符 `/`；不在根目录下面的（只读根里的）写绝对路径。
5. 取消：每处理一个目录项之前看 `ctx.cancel.is_cancelled()`；取消了返回 `Error` `cancelled`。
6. 参数解析（`inspect` 和 `run` 共用一个函数）：

| 情况 | `inspect` 返回 `Err(原文)` |
|---|---|
| 参数不是 JSON 对象 | `arguments must be a JSON object` |
| 有不认识的键 | `unknown argument: <键>`（按键的字节序报第一个） |
| 必填的键没有 | `missing required argument: <键>` |
| 类型不对 | `<键> must be a string`、`<键> must be a boolean`、`<键> must be an integer` |
| 整数超范围 | `<键> must be between <下限> and <上限>` |

7. `inspect` 的结果：`concurrency = Shared`，`effect = ReadOnly`，`paths = [{path: <参数 path，没给就是 ".">, access: Read}]`，`summary` 见各工具。
8. 输出太长由运行时截断（`[limits] tool_output_max_*`），工具自己只管条数上限。
9. 第 1–5 条写成 `find.rs` 里的一个包内函数，`grep` 也用它（`P2-G01` 写下签名，函数体归 `P2-S01`）：

```rust
/// 往下走得到的一项（{#search-common}）：相对根目录的路径（输出用，第 4 条）、resolve 过的路径（读用）、种类（`File` 或 `Symlink`）。
pub(crate) struct WalkEntry {
    pub rel: String,
    pub abs: PathBuf,
    pub kind: FileKind,
}

/// 按第 1–5 条走；起点是文件时只返回它自己。`Err` 是给模型看的原文（第 1、2、3、5 条的那几句）。结果按 `rel` 的字节序。
pub(crate) async fn walk(ctx: &ToolCtx, path: &str) -> Result<Vec<WalkEntry>, String>
```

## 3 grep {#grep}

给模型看的说明（`crates/agent-std/prompts/tools/grep.md` 的全文，`P2-G01` 照抄）：

```text
Search file contents with a regular expression (Rust regex syntax). Files ignored by .gitignore, hidden files and binary files are skipped.

Parameters:
- pattern: the regular expression. Set literal to true to search for the exact text instead.
- path: optional file or directory to search, relative to the project root. Default: the project root.
- glob: optional filter on file names, for example "*.rs" or "src/**/*.ts".
- ignore_case: optional, default false.
- literal: optional, default false.
- context: optional number of lines to show before and after each match, 0 to 10. Default 0.
- limit: optional maximum number of matching lines, 1 to 1000. Default 100.

Output: one line per match as "path:line: text", and context lines as "path-line- text". Lines longer than 500 characters are cut. If the limit is reached, narrow the pattern or the path.
```

参数的 JSON Schema（`spec().parameters`）：

```json
{"type":"object","properties":{"pattern":{"type":"string","description":"Regular expression to search for."},"path":{"type":"string","description":"File or directory to search, relative to the project root."},"glob":{"type":"string","description":"Only search files whose name (or path, if the glob contains /) matches this glob."},"ignore_case":{"type":"boolean"},"literal":{"type":"boolean"},"context":{"type":"integer","minimum":0,"maximum":10},"limit":{"type":"integer","minimum":1,"maximum":1000}},"required":["pattern"],"additionalProperties":false}
```

1. `spec()`：`name = "grep"`，`description` = 构造时给的说明，`parameters` 如上，`annotations = None`。
2. `inspect`：按 {#search-common} 第 6 条解析；再编译：
   - `grep_regex::RegexMatcherBuilder::new().case_insensitive(ignore_case).fixed_strings(literal).build(pattern)`；失败 → `Err("invalid regex: <错误的 to_string()>")`。
   - `glob` 有值：`globset::GlobBuilder::new(glob).literal_separator(true).build()`；失败 → `Err("invalid glob: <错误的 to_string()>")`。
   - 成功：{#search-common} 第 7 条，`summary` = `grep "<pattern>" in <path>`（`path` 没给写 `.`）。
3. `run`：
   1. 按 {#search-common} 第 1–3 条走，只看 `File`。起点是文件时，忽略规则和隐藏规则都不管它。
   2. `glob` 有值：glob 里有 `/` 就拿相对会话根目录的路径去匹配，否则只拿文件名匹配；不匹配的跳过。
   3. 文件大小（`metadata.len`）超过构造时给的 `read_max_bytes` → 跳过。
   4. `ctx.env.read` 读整个文件；前 8192 字节里有 `0x00` → 当二进制，跳过。读不了 → 跳过。
   5. 用 `grep_searcher` 在字节上搜（`search_slice`），带行号；`context > 0` 时前后各带 `context` 行。
   6. 每个命中行一行：`<路径>:<行号>: <行的内容>`；上下文行：`<路径>-<行号>- <行的内容>`。行的内容去掉行尾的 `\n` 或 `\r\n`；非 UTF-8 的字节换成 U+FFFD；超过 500 个字符的只留前 500 个，后面接 ` [cut]`。
   7. 同一行既是命中行又是别的命中行的上下文：只写一次，按命中行写。组和组之间不加分隔行。
   8. 排序：按路径的字节序，再按行号。
   9. 命中行数到 `limit` 就停（上下文行不算数），最后加一行 `[stopped at <limit> matches; narrow the pattern or the path]`。
   10. 一个命中都没有：内容是 `No matches found`。
   11. 返回 `Ok{content: [Text{<各行用 "\n" 连起来>}], labels: {}}`。

例子（根目录 `/work`，`src/a.rs` 第 3 行是 `fn main() {}`，第 4 行是 `// main`）：

| 参数 | 输出 |
|---|---|
| `{"pattern":"main"}` | `src/a.rs:3: fn main() {}` 换行 `src/a.rs:4: // main` |
| `{"pattern":"main","limit":1}` | `src/a.rs:3: fn main() {}` 换行 `[stopped at 1 matches; narrow the pattern or the path]` |
| `{"pattern":"fn","context":1}` | `src/a.rs-2- <第 2 行>` 换行 `src/a.rs:3: fn main() {}` 换行 `src/a.rs-4- // main` |
| `{"pattern":"zzz"}` | `No matches found` |
| `{"pattern":"("}` | `inspect` 报 `invalid regex: ` 开头的错误 |

## 4 find {#find}

给模型看的说明（`prompts/tools/find.md` 的全文）：

```text
Find files by name with a glob pattern. Files ignored by .gitignore and hidden files are skipped.

Parameters:
- pattern: a glob such as "*.rs" or "Cargo.toml". A pattern without "/" matches file names; a pattern with "/" matches the path relative to the project root, for example "src/**/*.rs".
- path: optional directory to search, relative to the project root. Default: the project root.
- limit: optional maximum number of results, 1 to 10000. Default 1000.

Output: one path per line, relative to the project root, sorted.
```

JSON Schema：

```json
{"type":"object","properties":{"pattern":{"type":"string","description":"Glob to match file names, or paths if it contains /."},"path":{"type":"string","description":"Directory to search, relative to the project root."},"limit":{"type":"integer","minimum":1,"maximum":10000}},"required":["pattern"],"additionalProperties":false}
```

1. `spec()`：`name = "find"`。
2. `inspect`：解析；`globset::GlobBuilder::new(pattern).literal_separator(true).build()`，失败 → `Err("invalid glob: <错误的 to_string()>")`；`summary` = `find <pattern> in <path>`。
3. `run`：
   1. 按 {#search-common} 第 1–3 条走；起点是文件时只看它自己。
   2. 列出 `File` 和 `Symlink`：pattern 里有 `/` 拿相对会话根目录的路径匹配，否则拿文件名匹配。目录本身不列。
   3. 按路径的字节序排；到 `limit` 就停，最后加一行 `[stopped at <limit> results; narrow the pattern or the path]`。
   4. 一个都没有：`No files found`。
   5. 返回 `Ok{content: [Text{<各行用 "\n" 连起来>}], labels: {}}`。

例子（根目录有 `Cargo.toml`、`src/a.rs`、`src/b/c.rs`、`.hidden/x.rs`、`target/t.rs`，`.gitignore` 写了 `target/`）：

| 参数 | 输出 |
|---|---|
| `{"pattern":"*.rs"}` | `src/a.rs` 换行 `src/b/c.rs` |
| `{"pattern":"src/*.rs"}` | `src/a.rs` |
| `{"pattern":"src/**/*.rs"}` | `src/a.rs` 换行 `src/b/c.rs` |
| `{"pattern":"*.rs","limit":1}` | `src/a.rs` 换行 `[stopped at 1 results; narrow the pattern or the path]` |
| `{"pattern":"*.py"}` | `No files found` |

## 5 ls {#ls}

给模型看的说明（`prompts/tools/ls.md` 的全文）：

```text
List a directory. Directories end with "/". Hidden files are included.

Parameters:
- path: optional directory, relative to the project root. Default: the project root.
- limit: optional maximum number of entries, 1 to 10000. Default 500.

Output: one entry per line, sorted by name.
```

JSON Schema：

```json
{"type":"object","properties":{"path":{"type":"string","description":"Directory to list, relative to the project root."},"limit":{"type":"integer","minimum":1,"maximum":10000}},"additionalProperties":false}
```

1. `spec()`：`name = "ls"`。
2. `inspect`：解析；`summary` = `ls <path>`。
3. `run`：
   1. {#search-common} 第 1 条解析路径；`metadata` 出错 → `Error` `e.to_string()`（同 {#search-common} 第 2 条）；不是 `Dir` → `Error` `not a directory: <path>`。
   2. `ctx.env.read_dir`；不跳过隐藏项，不看 `.gitignore`。出错 → `Error` `cannot read <path>: <e>`（`<path>` 是参数 `path` 的原文，`<e>` 是 `e.to_string()`）。
   3. 每项一行：`Dir` 写 `<名字>/`，别的写 `<名字>`。
   4. 排序：先按名字的 `to_lowercase()` 的字节序，相同再按原名字的字节序。
   5. 到 `limit` 就停，最后加一行 `[stopped at <limit> entries]`。
   6. 空目录：`(empty directory)`。

例子：目录里有 `b.txt`、`A.md`、`.env`、`src/` → 输出 `.env` 换行 `A.md` 换行 `b.txt` 换行 `src/`。

## 6 write、edit 的并行键 {#keyed}

结论：write、edit 的 `inspect` 改报 `Keyed{key}`，`key` 就是参数里的 `path` 原样，别的不变。同一个键的调用串行，不同键的并发（这是 Phase 1 内核的 W 规则，不改内核）。工具不自己算统一写法：原来打算加的 `path_key` 函数不做，没有留下任何部分；统一写法由闸门给出（第 2 条）。

1. write、edit 的 `inspect`：`concurrency = Keyed{key: <参数里的 path，原样>}`。`effect`、`paths`、`summary` 和 Phase 1 的一样；`paths` 里那一项的 `path` 也是参数里的 `path` 原样，所以 `key` 和它逐字节相同。
2. 交给内核的键由闸门换（Phase 1 的闸门就做，`05-runtime-driver.md#gate`）：`CallInfo.paths` 都解析成功以后，如果并发性是 `Keyed{key}`，而且 `key` 和某一个 `paths[i].path`（工具原来的写法）逐字节相同，就把 `key` 换成那个路径的规范路径文字（系统原生写法）再 `str::to_lowercase`；对不上任何一个路径的键原样不动。
3. 转小写的理由：不分大小写的文件系统上，写法不同的同一个文件得到同一个键；分大小写的文件系统上只会多排队，不会少排。
4. 例子（会话根目录的规范路径是 `/work`，`link` 是指向 `src` 的符号链接）：

| 参数里的 `path` | `inspect` 报的 `key` | 内核看到的 `key` |
|---|---|---|
| `src/a.rs` | `src/a.rs` | `/work/src/a.rs` |
| `./src/../src/A.rs` | `./src/../src/A.rs` | `/work/src/a.rs` |
| `/work/src/a.rs` | `/work/src/a.rs` | `/work/src/a.rs` |
| `link/a.rs` | `link/a.rs` | `/work/src/a.rs` |

   四种写法是同一个键，写同一个文件的调用串行。

## 7 自带权限档的增量 {#p2-profiles}

`P2-G01` 在 `crates/agent-std/profiles/default.toml` 和 `readonly.toml` 末尾各加一条规则（成为规则 2）：

```toml
[[rule]]
tools = ["*"]
effect = ["ReadOnly"]
verdict = "allow"
```

- 效果：报 `ReadOnly` 的调用都放行：`read`、`grep`、`find`、`ls`、`agent`（`agent` 的效果类别是 `ReadOnly`，见 {#agent-tool}）。所以 `default = "ask"` 的父会话开子 agent 不会停下等批准。
- 规则 1（`tools = ["read"]`）不动：`read` 仍由规则 1 放行，Phase 1 的理由原文不变。
- MCP 工具一律报 `External`，不受影响。
- 用 `*` 加 `effect` 而不写 `tools = ["agent"]`：自带的权限档在没开 `agents` 扩展的会话里也用，写 `*` 加 `effect` 一条规则就管住了全部只读工具。开了 `agents` 扩展时，`agent` 在“已知工具名”的清单里（`config::profiles::check_tools`，调用方把它放进去），所以自己的权限档可以点名 `agent`。
- 新的结论表（Phase 2 的工具）：

| 调用 | `default` | `readonly` |
|---|---|---|
| `grep`、`find`、`ls` 任何路径 | `Allow{"profile rule 2 allows this call (path <p>)"}` | `Allow{"profile rule 2 allows this call (path <p>)"}` |
| `agent` | `Allow{"profile rule 2 allows this call"}` | `Allow{"profile rule 2 allows this call"}` |

## 8 角色文件 {#roles}

结论：角色 = `agents/<名字>.md`，开头字段 `name, description, model, tools, profile, effort, skills`，正文是给子 agent 的说明。只从可信层读。角色文件不加别的字段。

### 8.1 写法和例子

```markdown
---
name: reviewer
description: Reviews a change for bugs and missing tests; does not edit files.
tools: read, grep, find, ls
profile: readonly
effort: medium
---
You review code changes. Read the files involved, look for bugs, unclear names and missing tests, and report each problem with the file and line. Do not edit any file.
```

| 键 | 必填 | 值 | 用在哪 |
|---|---|---|---|
| `name` | 是 | `[A-Za-z0-9_-]{1,64}`，必须等于文件名去掉 `.md` | 角色名 |
| `description` | 是 | 一行，1–1024 个字符 | 列进 `agents` 扩展交的系统提示词段 |
| `model` | 否 | `models` 表里的名字 | 子会话的 `names.model`；不写用父会话的 |
| `tools` | 否 | 逗号分隔的工具名，可以整体包一对 `[` `]` | 子会话能用的工具；不写 = 父会话的全部 |
| `profile` | 否 | `profiles` 表里的名字 | 和父会话的权限档一起取最严（{#agents-ext}） |
| `effort` | 否 | `off`、`low`、`medium`、`high` | 子会话的 `names.effort`；不写用父会话的 |
| `skills` | 否 | 逗号分隔的 skill 名，可以整体包一对 `[` `]` | 在角色给会话的第一段话里加一句（8.5 的 `intro`；子会话见 {#agent-start}，命令行 `--agent` 见 {#p2-cli}） |

- 别的键：忽略，名字记进 `Role.ignored`（`openagent list roles` 在这个角色那一行的末尾提示，格式见 {#p2-cli} 第 7 条）。
- 正文：结尾的 `---` 行之后的全部文字，去掉首尾空白。可以是空的。

### 8.2 类型（`config/roles.rs`，`P2-G01` 写下）

```rust
/// 一个角色（P2-2）：`agents/<名字>.md`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Role {
    pub name: String,
    pub description: String,
    pub model: Option<String>,
    pub tools: Option<Vec<String>>,
    pub profile: Option<String>,
    pub effort: Option<String>,
    pub skills: Option<Vec<String>>,
    /// 正文，去掉首尾空白。
    pub body: String,
    /// 文件的路径（`agent_runtime::os::real_path` 之后，转成字符串）。
    pub path: String,
    /// 开头里不认识、被忽略的键，按出现的顺序。
    pub ignored: Vec<String>,
}

/// 解析一个角色文件（P2-2）：`stem` 是文件名去掉 `.md`。错误都是 `ConfigError::Parse{path: "", message}`，`path` 由 loader 填。
pub fn parse(stem: &str, text: &str) -> Result<Role, ConfigError>

/// loader 用（8.4）：列 `dir` 下的 `*.md`，按文件名的字节序，返回成功解析的（名字，角色，`agent_runtime::os::real_path` 之后的路径）。
/// 跳过的文件照 8.4 第 2 步把警告推进 `warnings`。
pub fn scan(dir: &Path, warnings: &mut Vec<String>) -> Vec<(String, Role, String)>

/// 角色给会话的第一段话（8.5）：正文不空或写了 `skills` → `Some(文字)`；两样都没有 → `None`。
/// 子会话的第一条消息（9.3 第 11 步）和命令行 `--agent` 的第一条消息（12 第 6 条）都调它，同一句话只有这一处实现。
pub fn intro(role: &Role) -> Option<String>
```

### 8.3 `parse` 的步骤

开头的子集和 `SKILL.md` 的一样（`06-registry-config.md#skill-md` 的第 1–4 步），只换三处：认的键换成上表 7 个；错误原文里的 `SKILL.md` 换成 `role file`；列表键（`tools`、`skills`）允许值以 `[` 开头。逐条：
1. 去掉开头的 UTF-8 BOM；每行去掉行尾的 `\r`。
2. 第一行（去掉行尾空白）不是 `---` → `role file must start with a --- line`。
3. 找不到结尾的 `---` 行 → `role file front matter is not closed with a --- line`。
4. 头部逐行：空行、`#` 开头的行跳过；缩进行归上一个键（块的内容，或整体跳过的子项）；顶格的行不是 `键: 值` 或 `键:` → `unsupported front matter line <行号>: <原样的行>`。
5. 7 个键的值，去掉首尾空白后：
   - `|`、`|-`、`|+`、`>`、`>-`、`>+`：块，后面的缩进行去掉首尾空白、丢掉空行、用一个空格连起来。
   - `"` 开头：必须 `"` 结尾，取中间，`\"` → `"`，`\\` → `\`；否则 `unterminated quoted value for <键>`。`'` 开头：必须 `'` 结尾，取中间，`''` → `'`；否则同一句。
   - 列表键以 `[` 开头：必须以 `]` 结尾，去掉这一对；否则 `<键> must be a single-line value or a | or > block`。
   - 非列表键以 `[`、`{`、`&`、`*`、`!` 开头，或任何键的值为空：`<键> must be a single-line value or a | or > block`。
   - 普通标量：有 ` #` 的从那里截掉，再去掉首尾空白。
6. 同一个键出现两次 → `duplicate key <键>`。
7. 查结果，按这个顺序：
   1. 没有 `name` → `role file front matter has no name`；没有 `description` → `role file front matter has no description`。
   2. `name` 不合 `[A-Za-z0-9_-]{1,64}` → `invalid role name: <name>`；和 `stem` 不同 → `role name <name> does not match file name <stem>`。
   3. `description` 超过 1024 个字符 → `description is longer than 1024 characters`。
   4. 列表键：按 `,` 切，每项去掉首尾空白，丢掉空项。`tools` 切完是空的 → `tools must not be empty`；`tools` 某一项不合 `[A-Za-z0-9_-]{1,64}` 或 `<服务名>__<工具名>` 的写法（两段各合 `[A-Za-z0-9_-]{1,64}`）→ `invalid tool name in tools: <项>`。`skills` 切完是空的就是 `None`。
   5. `effort` 不是 `off`、`low`、`medium`、`high` → `invalid effort: <值> (use off, low, medium or high)`。
8. `model`、`profile` 在不在表里，这里不查（开子会话时查，{#agent-start}）。

### 8.4 loader 怎么读（`P2-S07` 接线）

1. 只读可信层（内置层没有角色）：每层 `<层目录>/agents/*.md`，按文件名的字节序。
2. 文件名去掉 `.md` 不合 `[A-Za-z0-9_-]{1,64}` → 跳过，不警告。读不了或不是 UTF-8 → 跳过，警告 `role <文件路径> skipped: not valid UTF-8`（读不了的写 `role <文件路径> skipped: cannot read the file`）。`parse` 出错 → 跳过，警告 `role <文件路径> skipped: <parse 的错误原文>`。跳过都不报错；警告照 skill 的写法（`06-registry-config.md#skill-md`）放进 `Config.warnings`。
3. 成功：`Role.path` 填 `agent_runtime::os::real_path` 之后的路径（不用标准库的，理由见 `06-registry-config.md#layers-code`）；`overlay(name, role, Source::File{layer, path})`。
4. 不可信的项目层：`agents/` 不读。理由：角色带权限档和模型，属于“管权限的东西”（5.3）。
5. `Config` 加字段 `roles: Table<Role>`（`P2-G01` 加，先给空表）。

### 8.5 `intro`：角色给会话的第一段话

签名由 `P2-G01` 写下（函数体 `todo!()`），实现归 `P2-S04`。纯函数，只看 `role.body` 和 `role.skills`，别的字段不看。
1. `role.body` 不是空串，或 `role.skills` 是 `Some(列表)` → 返回 `Some(文字)`：
   1. 文字先是 `role.body` 原样（`parse` 已经去过首尾空白，这里不再去）。
   2. `role.skills` 是 `Some(列表)`：`role.body` 不是空串时先接 `"\n\n"`；再接 `Use these skills when they apply: `、列表的各项用 `", "` 连起来、`.`。
2. 都不是（`body` 是空串，`skills` 是 `None`）→ `None`。
- `skills` 不会是 `Some` 的空列表：8.3 第 7 步第 4 条切完是空的就给 `None`。
- 谁用：`agent` 工具开子会话（{#agent-start} 第 11 步）、命令行 `--agent`（{#p2-cli} 第 1、6 条）。两处都不自己拼这段话。

例子（`role` 是 8.1 的 `reviewer`，只改 `body`、`skills` 两个字段；Rust 字符串字面量的写法，`body` 和 `skills` 的每一项都是 `String`，用 `.to_string()` 造）：

| `body` | `skills` | `intro(&role)` |
|---|---|---|
| 8.1 的正文 `"You review code changes. Read the files involved, look for bugs, unclear names and missing tests, and report each problem with the file and line. Do not edit any file."` | `None` | `Some("You review code changes. Read the files involved, look for bugs, unclear names and missing tests, and report each problem with the file and line. Do not edit any file.")` |
| `"Check the change."` | `Some(vec!["lint", "test-runner"])` | `Some("Check the change.\n\nUse these skills when they apply: lint, test-runner.")` |
| `""` | `Some(vec!["lint"])` | `Some("Use these skills when they apply: lint.")` |
| `""` | `None` | `None` |

## 9 子 agent（P2-A） {#subagent}

结论：`agent` 是同步内联的工具：开子会话、发任务、等它停稳、把最后一条回答作为结果返回；子会话的用量经 `ctx.add_usage` 记到父会话；子会话的权限、工具、预算只比父会话窄。`agent` 工具由 `agents` 扩展在装配时交出（不在工具表里）。

### 9.1 工具的样子 {#agent-tool}

给模型看的说明（`prompts/tools/agent.md` 的全文）：

```text
Run a sub-agent: a separate session that works on one task and returns its final answer to you.

Use it for work that is separate from what you are doing: searching a large codebase, reviewing a change, or doing several independent tasks at once. Several agent calls in one reply run at the same time when their roles only read files.

Parameters:
- task: what the sub-agent should do. It does not see this conversation, so include every fact it needs: file paths, names, what "done" means, and what to report back.
- role: optional. One of the roles listed in the system prompt. Without a role, the sub-agent has your tools and your permissions.
- resume: optional. The session id of an earlier sub-agent. Use it when a result told you a sub-agent was paused or interrupted, or to give a finished sub-agent a follow-up task. Do not set role together with resume.

The sub-agent can never do more than you are allowed to do. Its cost counts toward your budget. The result is its last answer, followed by a line with its session id.
```

JSON Schema：

```json
{"type":"object","properties":{"task":{"type":"string","description":"The complete task for the sub-agent."},"role":{"type":"string","description":"Name of a role from the system prompt."},"resume":{"type":"string","description":"Session id of an earlier sub-agent to continue."}},"additionalProperties":false}
```

类型（`crates/agent-std/src/tools/agent.rs`，`P2-G01` 写下）：

```rust
/// `agent` 工具（P2-A）：由 `agents` 扩展在装配时交出，和扩展共用一份 `AgentsShared`。
pub struct AgentTool {}

impl AgentTool {
    /// `description` 是提示词表里的 `tools/agent`。`P2-G01` 写成真的构造函数（只存字段），不许 `todo!()`。
    pub fn new(description: String, shared: Arc<AgentsShared>) -> AgentTool
}
// impl Tool for AgentTool：spec、inspect、run。
```

`spec()`：`name = "agent"`，`description` = 构造时给的说明，`parameters` 如上，`annotations = None`。

`inspect(args)`：按 {#search-common} 第 6 条的原文解析，再查：

| 情况 | `Err` 原文 |
|---|---|
| `task`、`resume` 都没有 | `either task or resume is required` |
| `task` 是空串（去掉首尾空白后） | `task must not be empty` |
| `role` 和 `resume` 都有 | `role cannot be used with resume` |
| `role` 不在角色表里 | `unknown role '<role>'` |
| `resume` 不能当会话编号（`agent_runtime::is_session_id` 是 `false`：要合 `[a-z0-9][a-z0-9_-]{0,63}`，并且不是 Windows 的保留设备名） | `resume must be a session id` |

成功时 `CallInfo`：
- `effect = ReadOnly`（`agent` 本身不碰外部；子会话里的每个调用各过子会话的闸门）。
- `concurrency`：给了 `role`，角色写了 `tools`，而且每一项都在 `read`、`grep`、`find`、`ls` 里 → `Shared`；别的情况（能写的角色、没写 `tools` 的角色、不带角色、`resume`）→ `Exclusive`。不做工作树隔离：几个能写的子 agent 不会同时跑，靠 `Exclusive` 串行。
- `paths = []`。
- `summary`：`agent <role>: <task 的第一行>`；没有 `role` 写 `agent: <task 的第一行>`；`resume` 写 `agent resume <id>`，带 `task` 时再接 `: <task 的第一行>`。task 的第一行超过 80 个字符只留前 80 个。

### 9.2 `agents` 扩展 {#agents-ext}

类型（`crates/agent-std/src/ext/agents.rs`，`P2-G01` 写下）：

```rust
/// `agents` 扩展（P2-2）：交出 `agent` 工具和角色清单；钩子 2 管深度、并发、角色；钩子 1 在恢复后提示续跑。
pub struct Agents {}

/// `agents` 扩展和 `agent` 工具共用的状态：按会话记的配置、子会话、提示。字段私有，`P2-S08` 定。
pub struct AgentsShared {}

impl Agents {
    /// `roles`、`profiles` 是 `Config` 里两张表的副本；`description` 是 `tools/agent`。
    /// `P2-G01` 写成真的构造函数（建 `Arc<AgentsShared>`、建 `AgentTool`），不许 `todo!()`。
    pub fn new(roles: Table<Role>, profiles: Table<Profile>, description: String) -> Agents
}
// impl Extension for Agents：name（返回 "agents"，P2-G01 写真的）、assemble、before_model、before_tool、on_event。
```

`register()` 里的登记（`P2-G01` 加）：`extensions` 表，名字 `agents`，排在 `permissions` 后面、`mcp` 前面；值 `Arc::new(Agents::new(<roles 表的副本>, <profiles 表的副本>, <prompts 的 tools/agent>))`。

子会话的只读根 = 父会话的只读根，原样（装配时从 `AssembleCtx.ro_roots` 拿）。命令行不用另算、也不用传给扩展。
- `assemble` 把 `ctx.ro_roots` 原样记进 `ctx.session` 的备忘（下面那张表的 `ro_roots` 一项，和“待续的子会话”放在一起，按会话编号取）。
- `agent` 工具开子会话时的 `SessionConfig.ro_roots`（{#agent-start} 第 7 步）、续子会话时的 `Overrides.ro_roots`（{#agent-resume} 第 3 条的第 2 步）都用父会话备忘里的这一份。
- 子会话装配时拿到的 `ctx.ro_roots` 就是这一份，所以孙会话也一样。
- `AssembleCtx.ro_roots` 由运行时填：和建 `env` 时交给 `EnvFactory` 的那一份相同（`start` 的 `SessionConfig.ro_roots`、`open` 的 `Overrides.ro_roots`）。这个字段是 Phase 1 的骨架加的，Phase 2 不为它改运行时。

`[ext.agents]` 的键（`AssembleCtx.config`）：

| 键 | 类型 | 默认值 | 范围 | 用在哪 |
|---|---|---|---|---|
| `max_depth` | 整数 | 2 | ≥ 1 | 深度上限 |
| `max_concurrency` | 整数 | 4 | ≥ 1 | 一条回答里最多几个 `agent` 调用；也是分预算的除数 |
| `store` | 字符串 | `"jsonl"` | `stores` 表里的名字 | 子会话用哪个存储（`agentd` 里总是 `"db"`，不从文件取，`15-phase3.md#host`） |
| `timeout_ms` | 整数 | 30000 | | 运行时读的钩子超时，本扩展不看 |

- 配置是 `null`：全用默认值。不是 JSON 对象 → `ExtError{message: "[ext.agents] must be a table"}`。
- 有别的键 → `ExtError{message: "[ext.agents] unknown key: <键>"}`（按字节序报第一个）。
- 类型不对或超范围 → `ExtError{message: "[ext.agents] <键> must be an integer of at least 1"}`；`store` 不是字符串 → `ExtError{message: "[ext.agents] store must be a string"}`。

扩展在内存里按会话编号记一份“会话备忘”（`AgentsShared` 里，进程内有效，不落盘）：

| 项 | 从哪来 |
|---|---|
| 配置（上表 3 个数） | `assemble` |
| `ro_roots`：这个会话的只读根 | `assemble` 的 `ctx.ro_roots`（原样） |
| `started`：子会话编号 → 最后一条 `child_started` 的 seq 和 `call` | `assemble` 的 `own_events`；`on_event` 看到的 `Custom{owner: "agents", kind: "child_started"}` |
| `done`：子会话编号 → 最后一条 `child_done` 的 seq | `assemble` 的 `own_events`；`on_event` 看到的 `Custom{owner: "agents", kind: "child_done"}` |
| `running`：这个进程里 `agent` 工具正在等的子会话 | `agent` 工具自己加减（{#agent-start}、{#agent-result}） |
| `hinted`：这个进程里已经落盘的续跑提示对应的子会话 | `on_event` 看到的 `Inbound{origin: Extension{name: "agents"}}` |
| `message`：最近一条 `AssistantMessage` 的 seq 和它的 `ToolCall` 块的工具名（按块的先后） | `on_event` |

- “待续”的子会话：在 `started` 里，并且 `started` 的 seq 大于 `done` 的 seq（没有 `done` 算 0）。
- `Custom.data` 的形状固定：`{"call": "<CallId>", "child": "<SessionId>"}`；`kind` 只有 `child_started`、`child_done` 两个。Phase 3 的后台子会话在 `child_started` 里多一个键 `"background": true`，这种不记进 `started`（`15-phase3.md#background` 第 2 条）。

五个方法：
1. `name()`：`agents`。
2. `assemble(ctx)`：
   1. 解析配置（上表）。
   2. 用 `ctx.own_events` 重建 `ctx.session` 的备忘（`started`、`done`；`running`、`hinted`、`message` 清空），`ro_roots` 记成 `ctx.ro_roots`。`data` 形状不对的事件跳过。
   3. 返回 `Assembly{tools: [这个扩展的 AgentTool], prompt, redacts: false}`。`prompt`：角色表是空的 → `None`；否则是下面这段，角色按名字的字节序：

```text
Roles for the agent tool:
- <name>: <description>
```

3. `before_model(ctx)`（钩子 1，续跑提示）：对 `ctx.session` 的每个待续子会话，按 `started` 的 seq 从小到大：不在 `running` 里、也不在 `hinted` 里，就产出一条 `InboundDraft{origin: Extension{name: "agents"}, content: [Text{<提示>}], labels: {}}`。提示的原文：

```text
Call <call>'s sub-agent session <child> was interrupted before it returned. Call agent with {"resume": "<child>"} to continue it.
```

   - 这里不记“已经提示过”：钩子 1 的注入可能被丢掉（`docs/02-architecture.md` 4.3 里 `Prepare` 执行器那一条），以落盘为准，由 `on_event` 记。
4. `before_tool(ctx, call)`（钩子 2）：必须能重复调、不落事件。按顺序：
   1. `call.name == "agent"`：
      1. 深度：`d = ctx.parent` 的 `depth`，没有就是 0。`d >= max_depth` → `Deny{reason: "sub-agent depth limit reached (max <max_depth>)"}`。
      2. 并发：从 `call.call`（`c<s>_<k>`）取 `s`、`k`。备忘里的 `message` 的 seq 等于 `s`：数它前 `k` 个块里工具名是 `agent` 的个数；不等（例如重开会话后备忘是空的）：个数按 `k` 算（最严）。个数 `>= max_concurrency` → `Deny{reason: "too many agent calls in one reply (max <max_concurrency>)"}`。
   2. 角色链：`ctx.state.names.role` 有值时按 `/` 切成几个角色名，逐个：
      1. 角色表里没有 → `Deny{reason: "role '<r>' not found"}`。
      2. 角色写了 `tools`，`call.name` 不在里面 → `Deny{reason: "tool '<name>' is not allowed for role '<r>'"}`。
      3. 角色写了 `profile`：复制 `ctx`，把 `state` 换成一份 `names.profile = <这个 profile>` 的副本，交给扩展内部的一个 `Permissions`（用构造时的 `profiles` 表建）的 `before_tool`。答 `Deny` → 原样返回；答 `Ask` → 记下它的 `reason`。
   3. 记下过 `Ask`：返回 `Ask{reason: <各 reason 按角色的先后用 "; " 连起来>}`。否则 `Allow{reason: ""}`。
   - 父会话的权限档由 `permissions` 扩展照常管（`names.profile` 是父会话的那个）；闸门取最严（R6、R11），所以子会话的闸门 = 父会话的权限档 + 角色的权限档。子会话的 `ask` 是 `Deny`，`Ask` 到闸门第 4 步变成 `Deny`。
5. `on_event(ctx, event)`（钩子 4）：只更新 `ctx.session` 的备忘：
   - `Custom{owner: "agents", kind: "child_started" | "child_done", data}`：更新 `started` 或 `done`。
   - `AssistantMessage{content, ..}`：`message` = （这条事件的 seq，`ToolCall` 块的 `name` 按先后）。
   - `Inbound{origin: Extension{name: "agents"}, content, ..}`：第一个块是 `Text{text}`，并且等于某个待续子会话的提示原文 → 把它放进 `hinted`。
   - 依赖的运行时顺序（{#p2-runtime-behavior} 第 1 条）：一批事件落盘、折叠之后，先发给订阅方（不等），再逐条调钩子 4（按 seq，每个扩展按配置顺序，等它返回、出错或超时），最后才起这一批的 effect。所以 `AssistantMessage` 一定先于它的调用的钩子 2 进备忘。

### 9.3 开子会话 {#agent-start}

`run(ctx, args)` 的前半段（不带 `resume`；带 `resume` 的见 {#agent-resume}）：
1. 解析参数（同 `inspect`）；出错返回 `Error` `<inspect 的原文>`。
2. 读父会话（就是 `ctx.session`）：`ctx.rt.subscribe(&ctx.session, 1)`，读到 `ToolStarted{call == ctx.call}` 为止（它在执行前已落盘，一定读得到）。收到 `Lagged{resume_from}` 就从 `resume_from` 重新订阅接着读。读的同时记下：
   - `SessionStarted` 的 `root`、`names`、`limits`、`labels`、`parent`；
   - 每条 `Resumed{cause: Budget{limits}}` 把 `limits` 换成新的；
   - `spent` = 读到的全部 `Usage` 的 `cost_micros` 之和（到 `u64::MAX` 为止）。
   - 流断了或出错还没读到 → `Error` `could not read the parent session: <错误的 Debug 写法，流断了写 closed>`。
   - 这个订阅不关：之后接着读，看父会话有没有 `Suspended{Paused}`（{#agent-cancel}）。
3. 深度兜底：`d = parent 的 depth`（没有就是 0）；`d >= max_depth` → `Error` `sub-agent depth limit reached (max <max_depth>)`（钩子 2 正常已经挡住）。
4. 角色：`role` 有值时从角色表取（`inspect` 查过，取不到 → `Error` `unknown role '<role>'`）。
5. 子会话的 `names`（父会话的记作 P）：
   - `model` = 角色的 `model`，没写用 `P.model`；`effort` = 角色的 `effort`，没写用 `P.effort`；
   - `env`、`compactor`、`profile` = P 的；
   - `extensions` = P 的，只有一处例外：给了 `role`、角色写了 `tools`、里面没有一项含 `__` 时，去掉 `mcp`（别的顺序不变）。理由：MCP 工具不按 `names.tools` 筛，`mcp` 扩展装配时把配置里每个服务的工具都交出来（`10-std-extensions.md#mcp`）；不去掉的话，只读角色的子会话也拿得到全部 MCP 工具，`inspect` 却按只读报 `Shared`、让它和别的子 agent 同时跑，每个子会话还各起一遍所有 MCP 服务的进程。角色列了 MCP 工具、没写 `tools`、不带角色、`resume` 时照旧带 `mcp`，这几种 `inspect` 都报 `Exclusive`。
   - `role`：给了 `role` 时，P 有角色就是 `<P.role>/<role>`，没有就是 `<role>`；没给 `role` 就是 `P.role`（原样，可能是 `None`）；
   - `tools`：角色没写 `tools`，或没给 `role` → `P.tools`；否则按 `P.tools` 的顺序，只留在角色 `tools` 里的。
   - 子集检查：角色 `tools` 里每一项必须在 `P.tools` 里，或者是 `agent`，或者含 `__` 且 `P.extensions` 里有 `mcp`；否则 `Error` `role '<role>' uses tool '<项>', which this session does not have`。
   - 角色写了 `profile` 而 `profiles` 表里没有 → `Error` `role '<role>' names unknown permission profile '<profile>'`。
6. 预算（父会话的 `limits` 记作 L）：
   - `L.max_cost_micros` 有值：`remaining = L.max_cost_micros - spent`（不够减就是 0）；`child = remaining / max_concurrency`（整数除）。`child == 0` → `Error` `no budget left for a sub-agent: the parent session has used its cost limit`。子会话的 `max_cost_micros = Some(child)`。
   - 没有值：子会话的 `max_cost_micros = None`。
   - `max_steps = None`：和命令行开的普通会话一样（`config.toml` 没有步数的默认值），和父会话的步数无关。
7. `SessionConfig`：

| 字段 | 值 |
|---|---|
| `id` | `None`（运行时的编号生成器给） |
| `store` | 配置的 `store` |
| `root` | `PathBuf::from(<P 的 root>)` |
| `ro_roots` | 父会话备忘里的 `ro_roots`（`assemble` 时记下的 `ctx.ro_roots`，原样；{#agents-ext}） |
| `names` | 第 5 步 |
| `limits` | 第 6 步 |
| `labels` | P 的 `labels` |
| `ask` | `AskMode::Deny`（子会话一律无人值守，4.2） |
| `parent` | `Some(Parent{session: ctx.session, call: ctx.call, depth: d + 1})` |

8. `ctx.rt.start(cfg)`；出错 → `Error` `could not start the sub-agent: <RuntimeError 的 Debug 写法>`。得到子会话编号 C。
9. 把 C 放进父会话备忘的 `running`；`ctx.emit("child_started", {"call": ctx.call, "child": C})`（返回 `Err` 不管）。
10. `ctx.rt.subscribe(&C, 1)`，`base` = 这个订阅的 `head()`（登记那一刻子会话日志里最后一条已落盘事件的 seq）。
11. 第一条消息：`InboundDraft{origin: User, content, labels: {}}`，`request_id = None`。`content`：
    - 给了 `role`，`agent_std::config::roles::intro(角色)`（{#roles} 8.5）是 `Some(t)`：先放一个 `Text` 块 = `t`。这里不自己拼：正文、`skills` 那句、两个换行都由 `intro` 给，结果和原来逐字相同（正文不空时就是正文；写了 `skills` 再接，正文不空时先接两个换行，`Use these skills when they apply: <skill 名用 ", " 连起来>.`）。`intro` 是 `None`，或没给 `role`：不放这个块。
    - 再放一个 `Text` 块 = `task`。
12. `ctx.rt.send(&C, draft, None)`；返回的 `Ok(seq)` 是接受点（{#agent-result} 第 1 步用它等）。出错 → 走 {#agent-result} 的收尾，结果 `Error` `could not send the task to sub-agent session <C>: <CallError 的 Debug 写法>`。
13. 等结果：{#agent-result}。

### 9.4 等结果和结果的形状 {#agent-result}

1. 同时等三样，先到哪样按哪样办：
   - 子会话的流（{#agent-start} 第 10 步的订阅；续跑时是 {#agent-resume} 第 3 步的）：`ctx.rt.send`、`continue_`、`cancel` 返回接受点（`Seq`）。这次调用给子会话发了几条命令（先 `send` 再 `continue_`、之后又 `cancel`）时，接受点取最后被接受的那条返回的；被拒的、出错的不算。照 `05-runtime-driver.md#wait` 等到见过的最大 seq 不小于接受点之后的第一条 `Settled{status}`，摘要（和 `11-cli.md#updates` 逐字相同）是：
     - 等一条命令的结果（`05-runtime-driver.md#wait`）：命令返回接受点（`Seq`）；在订阅流上读，记“见过的最大 seq”（这条订阅的 `head()` 和读到的每条事件的 seq 里最大的）；见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才是结果，在它之前读到的 `Settled` 丢掉。
     - 等的时候又发了命令：被接受 → 接受点取两者里大的；被拒 → 接受点不变。
     - `Lagged{resume_from}`：丢掉旧流，从 `resume_from` 重新订阅，见过的最大 seq 取大（新订阅的 `head()` 一定不小于接受点）；先看新订阅的 `settled()`：`Some(状态)` → 结果就是它；是 `None` → 回到上面接着读（处理过的 seq 跳过），读到的第一条 `Settled` 就是结果。

     重新订阅是 `ctx.rt.subscribe(&C, resume_from)`（续跑时是 R）。读到的事件照常记下（`<回答>`、用量用 seq 大于 `base` 的那些）。`base` 是 {#agent-start} 第 10 步那条订阅的 `head()`，只用来收集回答和用量，不用来判断哪条 `Settled` 算数。
   - `ctx.cancel` 取消了：见 {#agent-cancel}。
   - 父会话的流读到 `Suspended{reason: Paused}`：见 {#agent-cancel}。
2. 拿到 `Settled{status}` 后按状态给结果：

| 子会话的状态 | 结果 |
|---|---|
| `Idle` | `Ok{content: [Text{<回答>}, Text{"sub-agent session: <C>"}], labels: {}}` |
| `Suspended{Budget}` | `Error` `sub-agent session <C> stopped: its budget is used up` |
| `Suspended{Approval}` | `Error` `sub-agent session <C> is waiting for approval, which sub-agents cannot get` |
| `Suspended{Paused}` | 只会因为父会话被暂停：见 {#agent-cancel} |
| `Interrupted{cause}` | `Error` `sub-agent session <C> stopped: <原因>. Call agent with {"resume": "<C>"} to try again.` |
| `Ended` | `Error` `sub-agent session <C> has ended` |
| `Running` | `Error` `sub-agent session <C> stopped in an unexpected state` |

   - `<回答>`：子会话里 seq 大于 `base` 的最后一条 `AssistantMessage` 的全部 `Text` 块，用 `"\n"` 连起来（不要 `Thinking`）。没有这样的消息或连出来是空的：`(the sub-agent gave no text answer)`。
   - `<原因>`：`Cancelled` → `cancelled`；`Crashed` → `crashed`；`Failed{class}` → `failed (<FailClass 序列化出来的名字>)`。
   - `Error` 的内容都是一个 `Text` 块。
3. 收尾（每种结果都做，`Unknown` 也做）：
   1. 子会话里 seq 大于 `base` 的每条 `Usage`，原样 `ctx.add_usage(usage)`（运行时加总，`call` 由它填）。用量因此记到父会话（`docs/02-architecture.md` 第 3 节的规则 U）。
   2. `ctx.emit("child_done", {"call": ctx.call, "child": C})`（返回 `Err` 不管）。
   3. 把 C 从 `running` 里拿掉。
   4. 关掉子会话（{#p2-close}）：这次调用不管怎么结束，子会话都要被关掉，三种情况：
      - 正常：子会话停稳了（照第 1 步等到了结果；或者 `start`、`open` 刚返回，还没给它发东西）→ `ctx.rt.close(&C)`，出错不管。
      - 收到取消信号（{#agent-cancel} 第一行）：先对子会话发 `Cancel{Now}`（被接受时接受点取大），照第 1 步的规矩等到结果，再 `ctx.rt.close(&C)`。
      - 工具自己的 future 被丢掉（运行时的宽限期 `abort_grace_ms` 到了，{#agent-cancel}）：靠丢弃时执行的守卫。拿到 C 之后马上建一个守卫（持有 `ctx.rt` 的克隆和 C），上面两种情况关过之后解除它；守卫被丢掉时还没解除，就用 `tokio::runtime::Handle::try_current()` 取运行时的句柄：拿到了，在它上面 `spawn` 一个只做 `close(&C)` 的任务，出错不管；拿不到（运行时正在关，或者这时不在运行时的线程上）就什么都不做。不许直接写 `tokio::spawn`：`Drop` 可能在没有运行时上下文的线程上执行，那时它会 panic；什么都不做也没关系，进程马上就退出了。这时在途的事等同崩溃，下次 `open` 走 `Recover`。
4. 子会话在每次 `agent` 调用结束时就关掉：否则长时间运行的父会话会攒下一堆子会话和它们的 MCP 进程，没关的子会话的驱动循环还会在后台接着跑、接着花钱。所以再 `resume` 总是重新 `open`（{#agent-resume}）。

### 9.5 父会话被停 {#agent-cancel}

| 父会话收到 | 工具看到 | 工具做 | 返回 |
|---|---|---|---|
| `Cancel{Now}` 或 `Cancel{End}` | `ctx.cancel` 取消了 | `ctx.rt.cancel(&C, Now)`：返回 `Ok(seq)` 时接受点取大，被拒、出错时不变，都不管；照 {#agent-result} 第 1 步的规矩等到子会话的结果，再关掉它（{#agent-result} 第 3 步的第 4 条） | `Unknown{note}` |
| `Cancel{Graceful}` | 父会话的流里出现 seq 大于自己 `ToolStarted` 的 `Suspended{Paused}` | `ctx.rt.cancel(&C, Graceful)`：返回 `Ok(seq)` 时接受点取大，被拒、出错时不变，都不管；照 {#agent-result} 第 1 步的规矩接着等子会话的结果 | 子会话停在 `Idle`：照 {#agent-result} 给 `Ok`；别的：`Error`，原文见下 |

`Unknown` 的 `note` 原文：

```text
The parent session was stopped, so sub-agent session <C> was stopped too; some of its work may be done. Call agent with {"resume": "<C>"} to continue it.
```

`Cancel{Graceful}` 时的 `Error` 原文（一个 `Text` 块）：

```text
The parent session was paused, so sub-agent session <C> was paused after its current step. Call agent with {"resume": "<C>"} to continue it.
```

- 两种都做 {#agent-result} 第 3 步的收尾。
- `Cancel{Now}` 之后运行时最多等 `abort_grace_ms`（默认 2000），到了就丢掉工具的 future。工具没来得及关的子会话由守卫关（{#agent-result} 第 3 步的第 4 条）。

### 9.6 父进程被杀之后（结果不明和续跑） {#agent-resume}

1. 父进程被杀：重开父会话时 `Recover` 把那次 `agent` 调用记成 `Unknown`（T14、I3），不重跑。子会话自己也停在半路。
2. `agents` 扩展装配时从 `own_events` 看到这个子会话有 `child_started`、没有 `child_done`，算“待续”。下一次钩子 1 注入 {#agents-ext} 第 3 条的提示。
3. 模型照提示调 `agent`，带 `resume`。`run` 的步骤：
   1. 第 {#agent-start} 的第 1–3 步照做（要父会话的流和深度）。
   2. 总是重新打开（每次调用停稳后子会话都关掉了，{#agent-result} 第 4 条）：`ctx.rt.open(<配置的 store>, &R, Overrides{model: None, ro_roots: <父会话备忘里的 ro_roots>, ask: AskMode::Deny, root: None})`。
      - `Err(Store(Locked{..}))`：这个子会话正被另一个调用用着（本进程里的另一个 `agent` 调用，或别的进程）。返回 `Error`，原文 `sub-agent session <R> is in use by another agent call; resume it after that call returns`。不发 `child_started`，不收尾，不关（不是这次打开的）。
      - 别的错误 → `Error` `no sub-agent session '<R>': <RuntimeError 的 Debug 写法>`。
      - `open` 会让子会话自己 `Recover`；返回时 `Recover` 那一步已经整个处理完（{#p2-runtime-behavior} 第 3 条）。
   3. `ctx.rt.subscribe(&R, 1)`：第一条事件的 `parent.session` 不等于 `ctx.session`（或没有 `parent`）→ 先 `ctx.rt.close(&R)`（出错不管），再返回 `Error` `session '<R>' is not a sub-agent of this session`。`base` = 这个订阅的 `head()`（同 {#agent-start} 第 10 步）。
   4. 把 R 放进 `running`；`ctx.emit("child_started", {"call": ctx.call, "child": R})`。
   5. 按第 3 步那条订阅的 `settled()` 定子会话现在的状态：`Some(状态)` → 就按这个状态；`None`（子会话还有接受了、没处理到停稳的输入，正在跑）→ 先接着读到第一条 `Settled{status}`（这时还没发命令，读到的第一条就算数），再按 `status`。读的时候事件照常记下，`Lagged` 照 {#agent-result} 第 1 步。不直接读 `ctx.rt.status(&R)`：它和这条订阅不是同一时刻取的，也说明不了还欠不欠一条 `Settled`（子会话暂停着又收到消息时，状态一直是 `Suspended{Paused}`，那条消息引出的 `Settled` 却还没发），按它分支会判错。按状态：

| 状态 | 做 |
|---|---|
| `Running`（停稳的状态不会是它，`match` 写全才有这一行） | 收尾后返回 `Error` `sub-agent session <R> is already running` |
| `Idle`，没带 `task` | 不发东西，直接按 {#agent-result} 给 `Ok`（`<回答>` 取全部日志里最后一条 `AssistantMessage`） |
| `Idle`，带了 `task` | 发 `InboundDraft{origin: User, content: [Text{task}], labels: {}}`；接受点是 `send` 返回的，照 {#agent-result} 第 1 步等 |
| `Suspended{Paused}`、`Interrupted{..}` | 带了 `task` 先发它（停着时只落 `Inbound`，T1）；再 `ctx.rt.continue_(&R)`；接受点取最后被接受的那条（一般是 `continue_` 返回的），照 {#agent-result} 第 1 步等 |
| `Suspended{Budget}`、`Suspended{Approval}`、`Ended` | 收尾后照 {#agent-result} 的表返回对应的 `Error` |

4. 续上的这次调用花的钱照样经 `ctx.add_usage` 记到父会话。

### 9.7 深度、并发、预算一览 {#agent-limits}

| 项 | 规矩 | 谁管 | 拒绝的原文 |
|---|---|---|---|
| 深度 | 根会话 0，子会话 = 父 + 1；深度等于上限（默认 2）的会话不能再开 | 钩子 2（`agents`）；工具里兜底 | `sub-agent depth limit reached (max 2)` |
| 并发 | 一条回答里第 5 个起的 `agent` 调用被拒（上限默认 4） | 钩子 2（`agents`） | `too many agent calls in one reply (max 4)` |
| 工具 | 子会话的工具 ⊆ 父会话的；角色链上每个角色的 `tools` 都要过 | 开会话时收窄 `names.tools`；钩子 2 管扩展交出的工具 | `tool '<name>' is not allowed for role '<r>'` |
| 权限 | 父会话的权限档 + 角色链上每个角色的 `profile`，取最严；`ask` 一律 `Deny` | `permissions`、`agents` 两个扩展；闸门第 4 步 | 各权限档的理由原文；`approval is not available in this session` |
| 花费 | （父的上限 − 父已花的）÷ 并发上限；父没有上限，子也没有 | 开会话时定 | `no budget left for a sub-agent: the parent session has used its cost limit` |
| 步数 | 不设（和普通会话一样） | 无 | 无 |

### 9.8 验收 A8 {#a8-scenario}

父会话带着两个子会话在跑时被杀，`--resume` 之后接着做完（照脚本回答的假模型）。测试文件 `crates/agent-cli/tests/a8_subagents_kill.rs`（放在 `tests/` 顶层、不进子目录，cargo 自己认成测试目标，`Cargo.toml` 不加 `[[test]]`，和 A1–A7 一样，见 `16-ci-and-gates.md#acceptance`），用 `agent_std::testkit::FakeModelServer` 和真的命令行程序（`env!("CARGO_BIN_EXE_openagent")`）。跑：`cargo test -p agent-cli --test a8_subagents_kill`。

准备：
1. 临时目录 T：全局目录 `T/home/.open-agent`（进程的 `HOME`、`USERPROFILE` 都设成 `T/home`），项目目录 `T/work`，会话目录 `T/sessions`。
2. 三个假模型服务器 P、A、B（父会话、两个子会话各用一个，避免并发时脚本的先后不定）。`models.toml` 里三个条目 `fake-p`、`fake-a`、`fake-b`，`protocol = "openai_compat"`，`base_url` 指向各自的服务器，密钥用一个测试里设的环境变量。
3. `config.toml`：`model = "fake-p"`，`profile = "default"`。
4. 两个角色 `agents/worker-a.md`（`model: fake-a`，`tools: read`）、`agents/worker-b.md`（`model: fake-b`，`tools: read`），正文都是空的。只读的角色，两个调用 `Shared`，会同时跑。

第一次运行：
1. P 的脚本：第 1 条回答带两个工具调用 `agent {"role":"worker-a","task":"task A"}`、`agent {"role":"worker-b","task":"task B"}`。
2. A、B 的脚本：各 1 条，`head_delay_ms = 600000`（一直不回）。
3. 跑 `openagent -p "start" --session-id parent1 --session-dir T/sessions --json`，工作目录 `T/work`。
4. 等到 A、B 各收到 1 个请求，并且 `parent1` 的日志里有两条 `Custom{owner: "agents", kind: "child_started"}`；然后对进程发 `SIGKILL`（Windows 上 `TerminateProcess`）。
5. 从 `parent1` 的日志读出两条 `child_started` 的 `data`：子会话编号 CA、CB，调用编号 KA、KB（`agent` 调用编号的写法是 `c<助手消息的 seq>_<序号>`）。

第二次运行：
1. 新起 P2、A2、B2，改写 `models.toml` 的三个 `base_url`。
2. P2 的脚本：第 1 条回答带两个调用 `agent {"resume":"<CA>"}`、`agent {"resume":"<CB>"}`；第 2 条回答文字 `all done`。
3. A2 的脚本：1 条，文字 `A finished`；B2：1 条，文字 `B finished`。
4. 跑 `openagent --resume parent1 --continue --session-dir T/sessions --json`。

期望：
1. 第二次运行退出码 0，`--json` 最后一行的状态是 `Idle`。
2. `parent1` 的日志里：KA、KB 各有一条 `ToolResult{status: Unknown}`，没有第二条结果（不重跑）。
3. 第二次运行里，`parent1` 新落了两条 `Inbound{origin: {"type":"Extension","name":"agents"}}`，内容分别是 `Call <KA>'s sub-agent session <CA> was interrupted before it returned. Call agent with {"resume": "<CA>"} to continue it.` 和把 `<KA>`、`<CA>` 换成 `<KB>`、`<CB>` 的那一句，在 P2 收到的第 1 个请求之前。
4. 两个 `resume` 调用的结果都是 `Ok`，第一个块分别是 `A finished`、`B finished`，第二个块分别是 `sub-agent session: <CA>`、`sub-agent session: <CB>`。
5. 会话目录里正好 3 个会话；CA、CB 的第一条事件带 `parent`，`depth` 都是 1，`session` 是 `parent1`。
6. `parent1` 的日志里有两条 `Usage`，`call` 分别是两个 `resume` 调用的编号（子会话的用量记到了父会话）。

## 10 命令（P2-B） {#commands}

结论：命令只是一张文件表加一个纯函数。`/名字 参数` 由调用方在 `send` 之前展开，日志里加标签 `command:<名字>`。没有 commands 扩展。

### 10.1 文件

- 位置：每层 `<层目录>/commands/<名字>.md`。可信层和不可信的项目层都读；不可信层只能加新名字（`06-registry-config.md#layers` 的叠表规矩）。理由：命令只是用户自己敲的一段字，不带权限。
- 名字 = 文件名去掉 `.md`，必须合 `[A-Za-z0-9_-]{1,64}`，不合的跳过。
- 开头可有可无。有的话（第一行是 `---`）按 {#roles} 8.3 的子集解析，只认 `description`（别的键忽略）；错误原文里的 `role file` 换成 `command file`。
- 正文：没有开头就是整个文件；有开头就是结尾 `---` 行之后的部分。去掉首尾空白。
- 例子 `commands/test.md`：

```markdown
---
description: Run the tests and fix what fails
---
Run the project's tests. If any fail, find the cause and fix it, then run them again. Focus on: $ARGUMENTS
```

### 10.2 类型和函数（`config/commands.rs`，`P2-G01` 写下）

```rust
/// 一个命令模板（P2-B）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CommandTemplate {
    pub name: String,
    /// 开头的 `description`，没有就是空串。
    pub description: String,
    /// 正文，去掉首尾空白。
    pub body: String,
    /// 文件的路径（`agent_runtime::os::real_path` 之后，转成字符串）。
    pub path: String,
}

/// 展开的结果。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Expanded {
    pub name: String,
    pub text: String,
}

/// 展开出错。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CommandError {
    /// 表里没有这个命令。
    Unknown { name: String },
}

/// 解析一个命令文件；`stem` 是文件名去掉 `.md`。错误是 `ConfigError::Parse{path: "", message}`。
pub fn parse(stem: &str, text: &str) -> Result<CommandTemplate, ConfigError>

/// 展开用户敲的一段字（P2-B）：不是命令返回 `Ok(None)`，原样发。
pub fn expand(commands: &Table<CommandTemplate>, input: &str) -> Result<Option<Expanded>, CommandError>

/// 展开的结果变成要发的消息：`origin = User`，一个 `Text` 块，标签 `command:<名字>`。
pub fn to_inbound(expanded: &Expanded) -> InboundDraft

/// loader 用（10.1）：列 `dir` 下的 `*.md`，按文件名的字节序，返回成功解析的（名字，模板，`agent_runtime::os::real_path` 之后的路径）。
pub fn scan(dir: &Path) -> Vec<(String, CommandTemplate, String)>
```

`Config` 加字段 `commands: Table<CommandTemplate>`（`P2-G01` 加，先给空表；`P2-S07` 接线）。

### 10.3 `expand` 的步骤

1. `input` 不以 `/` 开头 → `Ok(None)`。
2. 用正则 `^/([A-Za-z0-9_-]{1,64})(?:\s+([\s\S]*))?$` 整串匹配（`regex` 包）。不匹配（例如 `/`、`/a/b`、`/ x`、`/usr/bin/env`）→ `Ok(None)`。
3. 名字是第 1 组；参数 `args` 是第 2 组去掉结尾空白，没有就是空串。
4. 表里没有这个名字 → `Err(Unknown{name})`。
5. 正文里有 `$ARGUMENTS`：每一处都换成 `args`。没有：`args` 不空时，正文后面接 `"\n\n"` 再接 `args`；空就是正文。
6. 返回 `Ok(Some(Expanded{name, text}))`。

例子（表里有上面的 `test`，和一个正文是 `Summarize the diff.` 的 `diff`）：

| 输入 | 结果 |
|---|---|
| `fix it` | `Ok(None)` |
| `/test src/a.rs` | `text = "Run the project's tests. If any fail, find the cause and fix it, then run them again. Focus on: src/a.rs"` |
| `/test` | `text` 以 `Focus on: ` 结尾（`args` 是空串） |
| `/diff only the docs` | `text = "Summarize the diff.\n\nonly the docs"` |
| `/nope x` | `Err(Unknown{name: "nope"})` |
| `/usr/bin/env` | `Ok(None)` |

### 10.4 调用方

- `to_inbound`：`InboundDraft{origin: User, content: [Text{text}], labels: {"command:<name>"}}`。
- 命令行：`-p` 的那段字和交互模式里的每一行都先 `expand`（{#p2-cli}）。`Err(Unknown)`：`-p` 模式往 stderr 打一行 `openagent: unknown command '/<name>' (see openagent list commands)`，退出码 1；交互模式打印同一行，接着读下一行。
- `openagent list commands` 列出表里的命令（名字、来源、`description`；格式和例子见 {#p2-cli} 第 7 条）。

## 11 包和 `--pack` {#packs}

结论：包是一层可信的目录，排在全局层和项目层之间；没有安装、没有市场、没有版本解析（G9）。

### 11.1 目录和 `pack.toml`

一个包的目录：`pack.toml`（必有），可选的 `config.toml`、`models.toml`、`skills/`、`prompts/`、`profiles/`、`agents/`、`commands/`。

```toml
name = "rust-team"
version = "1.0.0"
description = "Roles and commands for Rust projects"
```

- 严格：三个键都必填、都是非空字符串，不认识的键报错。
- `name` 合 `[A-Za-z0-9_-]{1,64}`；`version` 只是给人看的字符串，不解析。

### 11.2 从哪来、排在哪

1. 全局 `config.toml` 的顶层键 `packs = ["<名字>", "<名字>"]`：每个名字对应 `~/.open-agent/packs/<名字>/`。只认全局层的 `packs`（别的层写了不报错、不用）。
2. 命令行 `--pack <目录>`，可以写多次。
3. 层的先后：内置 < 全局 < `packs` 里列的（按列的顺序）< `--pack` 给的（按给的顺序）< 项目。
4. `~/.open-agent/packs/` 下没列进 `packs` 的目录不读。

### 11.3 类型和函数（`config/packs.rs`，`P2-G01` 写下）

```rust
/// `pack.toml` 的内容（G9）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PackMeta {
    pub name: String,
    pub version: String,
    pub description: String,
}

/// 解析 `pack.toml`。错误是 `ConfigError::Parse{path: "", message}`。
pub fn parse(text: &str) -> Result<PackMeta, ConfigError>

/// 算出包的层：先读 `<global>/config.toml` 的 `packs`，再加 `cli`（命令行给的目录，已经是绝对路径）。
pub fn layers(global: &Path, cli: &[PathBuf]) -> Result<Vec<LayerDir>, ConfigError>
```

`P2-G01` 同时改三处已有的文件：
1. `crates/agent-runtime/src/registry.rs` 的 `Layer` 加变体 `Pack { name: String }`（放在 `Global` 和 `Project` 之间），文档注释写“包（G9），可信”。`Layer` 的 derive 去掉 `Copy`，留 `Debug, Clone, PartialEq, Eq`：`String` 不是 `Copy`，留着编不过。Phase 1 代码里按值取 `layer` 的地方跟着改，见 {#p2-skeleton} 16.2 第 9 条。
2. `crates/agent-std/src/config/layers.rs` 的 `LayerDir::trusted()` 加一支：`Pack{..}` → `true`。
3. `crates/agent-std/src/config/mod.rs` 的 `ConfigFile` 加 `#[serde(default)] pub packs: Vec<String>`。

`parse` 的错误原文：TOML 不合法或键不对 → toml 库错误的 `to_string()`；某个键是空串 → `pack.toml: <键> must not be empty`；名字不合格式 → `invalid pack name: <name>`。

`layers` 的步骤（`path` 都写原样拼出来的路径）：
1. 读 `<global>/config.toml`：不存在当 `packs = []`；读不了 → `Io`；按 `ConfigFile` 严格解析，不过 → `Parse{path, message}`（同 loader）。
2. `packs` 里每个名字，按顺序：
   1. 不合 `[A-Za-z0-9_-]{1,64}` → `Parse{path: "<global>/config.toml", message: "pack name must match [A-Za-z0-9_-]{1,64}: <名字>"}`。
   2. 目录 `<global>/packs/<名字>`；`pack.toml` 不存在 → `Parse{path: "<global>/config.toml", message: "pack '<名字>' not found: <目录>/pack.toml does not exist"}`；读不了 → `Io`。
   3. `parse`；出错 → `Parse{path: "<目录>/pack.toml", message}`。`meta.name` 和名字不同 → `Parse{path: "<目录>/pack.toml", message: "pack name '<meta.name>' does not match its folder '<名字>'"}`。
3. `cli` 里每个目录，按顺序：`pack.toml` 不存在 → `Parse{path: "<目录>/pack.toml", message: "not a pack: pack.toml does not exist"}`；读不了 → `Io`；`parse` 出错 → `Parse{path: "<目录>/pack.toml", message}`。
4. 前面已经有同名的包 → `Parse{path: "<后来的那个>/pack.toml", message: "pack '<name>' is loaded twice"}`。
5. 返回 `LayerDir{layer: Layer::Pack{name}, dir}`：先是 `packs` 里列的（按列的顺序），再是 `cli` 给的（按给的顺序）。

### 11.4 loader 怎么读包层（`P2-S07` 接线）

包层按可信层处理，和全局层一样读 `config.toml`、`models.toml`、`profiles/`、`prompts/`、`agents/`、`commands/`，有三处不同：
1. `config.toml` 里的 `trust`、`packs` 不合并（不报错）。
2. skill 目录只有 `<包目录>/skills`（没有 `.agents/skills` 那一处）。
3. 命令行给**主会话**的 `ro_roots` 加上每个包存在的 `<包目录>/skills`（`agent_runtime::os::real_path` 之后），排在全局的两个（`11-cli.md#open` 第 10 步的第 1、2 项）后面、第 3 项前面；和前面放过的路径相同就不再放。子会话沿用父会话的（{#agents-ext}）。

例子：全局 `packs = ["a"]`，命令行 `--pack /p/b`；两个包都有 `agents/reviewer.md` → 表里的 `reviewer` 来自 `b`，`shadowed = [a 的 reviewer]`；项目层（可信）再有一个 → 来自项目，`shadowed = [a 的, b 的]`。

## 12 命令行的增量 {#p2-cli}

两张主干卡，按这个顺序合：`P2-C01` 管开关的解析、开会话、`doctor`、`list`；`P2-C03` 管发出去的草稿（命令展开、`--request-id`、`--agent` 的角色块）、`Feed` 和接线、已有会话的角色核对。一共改 `crates/agent-cli/src/` 下的八个文件，对 Phase 1 的文件只做加法：已有的函数签名一个都不改（`Feed::send`、`oneshot::run`、`interactive::run`、`print::list_table` 照旧），新东西都是加的方法、函数、常量、私有字段和 `Args` 的字段。哪个文件归哪张卡、改什么见本节末尾的“按文件分工”（两张表，各标卡号）；Phase 1 写死了默认清单或已知工具名的测试，由 `P2-C01` 在同一个 PR 里更新（列在第一张表后面）。这一节写的报错原文都是 stderr 上 `openagent: ` 后面的那部分：报错一律一行 `openagent: <原文>`（`11-cli.md#errors-cli`）。

`P2-C01` 合了、`P2-C03` 还没合的那一段是主干上的中间状态，版本到 `P2-C02` 才发：`--agent` 加已有的 `--session-id` 不报错，也不带角色块；新会话写了 `--agent`，`names` 已经按角色定，第一条消息还没有角色块；`-p` 的字和交互模式的每一行还不展开命令；`--request-id` 解析了，还不传给内核。

新开关加进 `Args`（`P2-C01`；`help` 是 `--help` 里的说明原文，`args.rs` 的规矩是说明的英文写在属性的 `help` 里）：

```rust
    /// `--agent <角色>`：用这个角色开新会话；会话已存在时只核对角色（R2-7）。
    #[arg(long = "agent", value_name = "ROLE", help = "Start the new session as this role")]
    pub agent: Option<String>,
    /// `--request-id <编号>`：`-p` 那条消息的去重编号（R2-5）。
    #[arg(long, value_name = "ID", help = "Id of the -p message; the same id is not run twice")]
    pub request_id: Option<String>,
    /// `--pack <目录>`：多加一个包，可以写多次（G9）。
    #[arg(
        long = "pack",
        value_name = "DIR",
        help = "Add a pack directory; may be given more than once"
    )]
    pub pack: Vec<PathBuf>,
```

1. `--agent <角色>`：
   - 和 `--resume` 一起写 → 用法错 `--agent only applies to a new session`（`args.rs`，`11-cli.md#args-rules` 接着的第 9 条，写成 `openagent: --agent only applies to a new session (see 'openagent --help')`），退出码 1。
   - 开会话之前查两项（`open.rs`，`open::session` 第 8 步之后、第 9 步之前），不管 `--session-id` 指向的会话是新是旧：
     1. 角色表里没有 → `unknown role '<角色>' (see openagent list roles)`，退出码 1。
     2. 角色 `tools` 里有一项 `loaded.registry.tools.get(<项>)` 是 `None`、不是 `agent`、也不含 `__` → `role '<角色>' names unknown tool '<项>'`，退出码 1。
   - 新开会话（`open::session` 第 12 步走的是 `start`）：`names.role = <角色>`；`names.model` = `--model` > 角色的 `model` > `config.toml` 的 `model`；`names.effort` = 角色的 `effort`；`names.tools` = 第 4 条的默认工具清单里在角色 `tools` 里的，按默认清单的顺序（角色没写 `tools` 就是整个默认清单）。
   - `--session-id` 指向已有会话（第 12 步 `open` 成功）：上面那两项照查（查不过照样报错）；过了之后 `open.rs` 不因为会话已经存在报错，也不改这个会话的 `names`（`names` 只在新开会话时定）。`run.rs` 在 `Feed::start` 之后核对：会话不是这次新开的（`!opened.fresh`），并且 `feed.role()` 不等于 `Some(<角色>)`（会话是用别的角色开的，或者开的时候没用角色）→ `Failure::new("--agent only applies to a new session", Exit::Usage)`，照 `11-cli.md#modes-pick` 第 8 步打到 stderr，退出码 1，一条命令都不发；相等就接着做（`oneshot::run` 或 `interactive::run`）。这一行不带 ` (see 'openagent --help')`：它不是 `ArgsError`。人看的方式下它前面已经有第 6 步打的 `openagent: session <id>` 那一行。
   - 所以工厂用同一条命令重提能用（{#factory} 13.3 第 5 步）：会话是用同一个角色开的，核对通过；`--request-id` 去重；角色块只加在会话的第一条用户消息前面（第 6 条）。
   - 角色的 `profile` 由 `agents` 扩展在钩子 2 里管（{#agents-ext}），`names.profile` 照旧取 `--profile` > `config.toml` > `default`。
   - 第一条消息：`agent_std::config::roles::intro(角色)`（{#roles} 8.5）是 `Some(t)` 时，`t` 一个块，用户的话一个块；只加在会话的第一条用户消息前面。怎么加、经哪个方法发见第 6 条。
2. `--request-id <编号>`：
   - 必须合 `[A-Za-z0-9_.:-]{1,128}`，否则用法错 `--request-id must match [A-Za-z0-9_.:-]{1,128}`。
   - 只能和 `-p` 一起用，否则用法错 `--request-id needs -p`。
   - 经 `Feed::send_draft` 的第二个参数传给 `Session::send` 的 `request_id`：`-p` 那一条是 `feed.send_draft(<草稿>, args.request_id.clone())`（草稿见第 6 条）。同一个会话同一个编号第二次发：内核接受但不落事件（T1），会话不会因此再跑一轮；运行时处理完这个输入、停稳了照样发一条 `Settled`（{#p2-runtime-behavior} 第 3 条）。命令行照 `11-cli.md#updates` 的等法等它（这条命令一条事件都没落，接受点就是原来的最后一条 seq），按会话当时的状态给退出码。
3. `--pack <目录>`：相对路径按当前目录换成绝对路径；交给 `packs::layers`，得到的层插在全局层后面（{#packs}）。出错是 `ConfigError`，照 `11-cli.md#errors-config` 经 `errors::config` 打印：stderr 一行 `openagent: <06-registry-config.md#errors 的原文>`，退出码 1。例：`openagent: config error: <目录>/pack.toml: not a pack: pack.toml does not exist`。
4. 默认清单（`06-registry-config.md#resolve` 那张表里命令行给的默认值）：
   - `tools`：`["bash", "edit", "find", "grep", "ls", "read", "write"]`。
   - `extensions`：`["instructions", "skills", "permissions", "agents", "mcp"]`（这个顺序就是钩子的顺序）。
5. 系统提示词：交给运行时的提示词表里，`system` 换成“`system` 的正文 + `"\n\n"` + `coding` 的正文”（两个都按层叠完之后取；`coding` 是空串就只用 `system`）。别的条目原样。
6. 命令和发出去的草稿（`P2-C03`）：`-p` 的字和交互模式的每一行先过 `commands::expand(feed.commands(), <字>)`（{#commands}）。命令表由 `run.rs` 经 `Feed::with_commands` 放进 `Feed`。`-p` 那一条的草稿按这个顺序拼（`oneshot.rs`）：
   1. `expand` 返回 `Err(Unknown{name})`：不发，报错见“按文件分工”的 `oneshot.rs`。
   2. `Ok(Some(e))` → 草稿 = `commands::to_inbound(&e)`：`InboundDraft{origin: Origin::User, content: vec![Block::Text{text: e.text}], labels: {"command:<e.name>"}}`（{#commands} 10.4）。
   3. `Ok(None)` → 草稿 = `InboundDraft{origin: Origin::User, content: vec![Block::Text{text: <-p 原样>}], labels: Labels::new()}`。
   4. 角色块由 `Feed` 加，不在这里拼。`run.rs` 经 `Feed::with_intro` 把 `roles::intro(角色)` 交给 `Feed`；`send_draft` 发之前，`intro` 是 `Some(t)` 而且 `user_seen` 为假（这个会话的日志里还没有 `origin` 是 `User` 的 `Inbound`）→ 在草稿 `content` 最前面插一个 `Block::Text{text: t}`，`labels` 不变（步骤见“按文件分工”的 `feed.rs`）。所以新会话 `--agent reviewer -p "/test src"` 的第一条是两个块（`intro` 的文字、展开后的文字），标签 `command:test`。
   5. `request_id` = `args.request_id.clone()`。
   6. 发：`feed.send_draft(草稿, request_id)` 再等。

   插不插角色块只看 `user_seen`，`intro` 发过也不清。理由：角色块属于“会话的第一条用户消息”。四种情况：
   - 新会话的第一条：日志里没有用户消息，带上。
   - 会话建了、第一条消息还没落盘就崩了，用同一条命令重提：日志里没有用户消息，照样带上。
   - 第一条已经落盘再重提（同一个 `request_id`）：日志里已经有用户消息，不带；内核按 `request_id` 去重，不落第二条。
   - 同一个会话以后再发别的消息（交互模式的下一行，或下一次 `--session-id` 带 `--agent` 再发）：不带。

   交互模式的每一行：`Ok(Some(e))` → `feed.send_draft(commands::to_inbound(&e), None)`；`Ok(None)` → `feed.send(这一行)`（Phase 1 原样，`send` 转调 `send_draft`）；`Err(Unknown{name})` → 见“按文件分工”的 `interactive.rs`。交互模式没有 `request_id`（`--request-id` 只能和 `-p` 一起用）。交互模式写了 `--agent` 不用另写：第一行发出去的草稿经 `send_draft` 同样按上面的规矩带上角色块。
7. `openagent list roles`、`openagent list commands` 用 `print::list_table_with`（见“按文件分工”的 `print.rs`、`run.rs`）：每行是 `list_table` 的那一行（名字、来源、盖掉了谁、因为不可信被忽略的），后面接两个空格和 `description`；角色的 `ignored` 不空时再接两个空格和 `ignored keys: <键>, <键>`（按文件里出现的顺序）；命令的 `description` 是空串就什么都不接。包来的条目，来源写成 `pack <包名> <path>`（`11-cli.md#list` 那张来源表 Phase 2 多的一行：`File{layer: Pack{name}, path}` → `pack <name> <path>`，由 `P2-G01` 改 `print.rs`，{#p2-skeleton} 16.2 第 9 条）。例（全局层，路径照 `/g` 写；包 `rust-team` 的目录照 `/g/packs/rust-team` 写）：
   - 角色 `reviewer`（8.1 的例子，`ignored` 是空的），来源 `File{layer: Global, path: "/g/agents/reviewer.md"}` → `reviewer  global /g/agents/reviewer.md  Reviews a change for bugs and missing tests; does not edit files.\n`。
   - 同一个角色，`ignored = ["color", "tags"]` → `reviewer  global /g/agents/reviewer.md  Reviews a change for bugs and missing tests; does not edit files.  ignored keys: color, tags\n`。
   - 同一个角色来自包，来源 `File{layer: Pack{name: "rust-team"}, path: "/g/packs/rust-team/agents/reviewer.md"}` → `reviewer  pack rust-team /g/packs/rust-team/agents/reviewer.md  Reviews a change for bugs and missing tests; does not edit files.\n`。
   - 命令 `test`（10.1 的例子），来源 `File{layer: Global, path: "/g/commands/test.md"}` → `test  global /g/commands/test.md  Run the tests and fix what fails\n`；没有开头的命令 `diff`，来源 `File{layer: Global, path: "/g/commands/diff.md"}` → `diff  global /g/commands/diff.md\n`。
8. 退出码不变（`11-cli.md#exit`）。

按文件分工（文件都在 `crates/agent-cli/src/` 下；Phase 1 的分工见 `11-cli.md#cli-files` 和各文件的文件头）。

`P2-C01`（测试文件 `crates/agent-cli/tests/phase2_flags.rs`）：

| 文件 | 这张卡改什么 |
|---|---|
| `args.rs` | 只管开关的解析：`Args` 加上面三个字段（属性连同 `help` 原文照上面的代码块）。`11-cli.md#args-rules` 第 1 条：字段顺序在 `debug` 后面接 `agent`（命令行上写 `--agent`）、`request_id`（`--request-id`）、`pack`（`--pack`），`pack` “写了”是它不空；允许的清单改成 `list` 只许 `pack`（`openagent --pack <目录> list roles` 列包里的角色），`sessions` 仍只许 `session_dir`，`doctor` 仍什么都不许，所以 `--agent`、`--request-id` 三个子命令都不许，`--pack` 不许和 `sessions`、`doctor` 一起用；原因的写法不变，例：`openagent --agent reviewer list roles` → `openagent: --agent cannot be used with the list command (see 'openagent --help')`。第 1、2 条里不用看配置和日志就能查的三条用法错接在那张表的第 8 条后面，按这个顺序查：9. `--agent` 和 `--resume` 都写了 → `--agent only applies to a new session`；10. 写了 `--request-id`、没写 `-p` → `--request-id needs -p`；11. `--request-id` 的值不合 `[A-Za-z0-9_.:-]{1,128}` → `--request-id must match [A-Za-z0-9_.:-]{1,128}`。都是 `ArgsError`，照那一节写成一行 `openagent: <原因> (see 'openagent --help')`，退出码 1 |
| `open.rs` | 已知工具名只有一份：模块顶层加 `pub(crate) const TOOLS: [&str; 8] = ["agent", "bash", "edit", "find", "grep", "ls", "read", "write"];`，`11-cli.md#open` 第 8 步 `check_tools` 的第三个参数换成 `&TOOLS.map(String::from)`（第 4 条的默认工具清单加 `agent`：`agents` 扩展在默认扩展清单里，`agent` 算已知工具名，{#p2-profiles}）。写了 `--agent <a>`：第 8 步之后、第 9 步之前（这时 `loaded` 还在手里）取 `loaded.cfg.roles.get(a)`，照第 1 条查那两项（查不到 → `Failure::new(format!("unknown role '{a}' (see openagent list roles)"), Exit::Usage)`；工具不认识 → `Failure::new(format!("role '{a}' names unknown tool '{项}'"), Exit::Usage)`），新旧会话都查；过了把角色克隆一份留着（`Role` 有 `Clone`），第 9 步新会话的模型名照第 1 条取 `--model` > 角色的 `model` > `cfg.file.model`（“没选”“查不到”的规矩不变）。第 12 步新会话（`start` 的两行）的 `names.tools`、`names.extensions` 换成第 4 条的默认清单，写了 `--agent` 时再照第 1 条改 `names`；`open` 成功（已有会话）什么都不改、不报错（角色核对在 `run.rs`，归 `P2-C03`）。第 11 步交给运行时的提示词表照第 5 条换 `system`；`load` 第 4 步照第 3 条把 `packs::layers` 的层插在全局层后面；第 10 步的 `ro_roots` 照 {#packs} 11.4 第 3 条加包的 `skills` 目录 |
| `doctor_config.rs` | `11-cli.md#doctor-config` 第 4 项 `profile` 的 `check_tools(名字, 档, &["bash", "edit", "read", "write"], &cfg.mcp)` 换成 `check_tools(名字, 档, &crate::open::TOOLS.map(String::from), &cfg.mcp)`，不在这里另写一份名字。理由：两份清单不一样时，权限档点名 `grep` 会 `doctor` 报 `fail` 而真跑没事 |
| `print.rs` | 加 `pub fn list_table_with<T>(table: &Table<T>, tail: impl Fn(&T) -> String) -> String`：按 `table.names()` 的顺序，每个名字一行，先是 `list_table` 给这个名字写的那一行（不含行尾 `\n`），`tail(<这一条的值>)` 不是空串时再接两个空格和它（原样），最后 `\n`；表是空的返回空串。`list_table` 不动。来源写法的 `Pack` 那一支（第 7 条）由 `P2-G01` 加，不归这张卡 |
| `run.rs` | 只改 `list`：`11-cli.md#list` 第 2 步那张表的最后一行，`roles` 改成 `print::list_table_with(&loaded.cfg.roles, <角色的 tail>)`，`<角色的 tail>` 是 `ignored` 空时 `role.description.clone()`，不空时 `format!("{}  ignored keys: {}", role.description, role.ignored.join(", "))`；`commands` 改成 `print::list_table_with(&loaded.cfg.commands, <命令的 tail>)`，`<命令的 tail>` 对命令 `c` 返回 `c.description.clone()`；别的表照旧 `list_table`。对话那一支归 `P2-C03` |

- 同一个 PR 里更新的 Phase 1 测试（归 `P2-C01`；默认清单和已知工具名变了，照旧会挂的）：
  1. `crates/agent-cli/tests/open.rs` 的 `loaded()`（照 `11-cli.md#cli-tests-inproc` 写的那个）：登记假工具的名字 `["bash", "edit", "read", "write"]` 换成 `["bash", "edit", "find", "grep", "ls", "read", "write"]`，登记假扩展的名字 `["instructions", "skills", "permissions", "mcp"]` 换成 `["instructions", "skills", "permissions", "agents", "mcp"]`。理由：新会话的 `names` 换成第 4 条的默认清单之后，`start` 装配时名字表里查不到 `find` 或 `agents` 就是 `UnknownName`（`05-runtime-driver.md` 装配的第 1、2 条），用 `loaded()` 开会话的用例都会挂。
  2. `crates/agent-cli/tests/open.rs` 的 `start_with_session_id_and_limits`：期望里 `names.tools == ["bash", "edit", "find", "grep", "ls", "read", "write"]`，`names.extensions == ["instructions", "skills", "permissions", "agents", "mcp"]`；别的期望不变。
  3. `crates/agent-cli/tests/doctor_config.rs` 的 `unknown_tool_in_profile`：`grep` 现在是已知的工具名，用例里 `<home>/profiles/p.toml` 的 `tools = ["grep"]` 换成 `tools = ["nosuch"]`；期望换成退出码 1，`profile` 是 `fail`、`"config error: permission profile 'p' names unknown tool 'nosuch'"`。
  4. `crates/agent-cli/tests/a6_mcp_and_extension.rs` 第二部分新建扩展表时（`16-ci-and-gates.md#a6`），从 `loaded.registry.extensions` 复制过去的名字由 `instructions`、`permissions`、`mcp` 换成 `instructions`、`permissions`、`agents`、`mcp`；测试扩展照旧顶替 `skills`。理由同第 1 项：不复制 `agents`，`start` 报 `UnknownName{table: "extensions", name: "agents"}`。
  - `--help` 多了三行说明，没有 Phase 1 的测试要跟着改：`docs/tasks/cli.json` 里没有写死 `--help` 输出的用例（`structure_unchanged` 只比 `--version`），Phase 0 的 `crates/agent-cli/tests/deploy_smoke.rs` 的 `help_exits_zero_and_mentions_doctor` 只查退出码 0 和输出含 `doctor`，加了三行照样过。

`P2-C03`（测试文件 `crates/agent-cli/tests/phase2_send.rs`）：

| 文件 | 这张卡改什么 |
|---|---|
| `feed.rs` | 四个私有字段：`commands: Table<CommandTemplate>`、`intro: Option<String>`、`role: Option<String>`、`user_seen: bool`；`Feed::start` 里依次给 `Table::new()`、`None`、`None`、`false`。`11-cli.md#updates` 的“处理一条事件”第 3 步“记下”多记两样：`SessionStarted{names, ..}` → `role = names.role.clone()`；`Inbound{origin: Origin::User, ..}` → `user_seen = true`（第 1 步丢掉的重复事件照旧什么都不记）。所以 `Feed::start` 读完补发之后，`role` 是日志里这个会话开的时候定的角色，`user_seen` 说明日志里有没有用户消息。五个方法：1. `pub fn with_commands(self, commands: Table<CommandTemplate>) -> Feed`：换掉命令表，返回自己。2. `pub fn commands(&self) -> &Table<CommandTemplate>`：没调过 `with_commands` 是空表。3. `pub fn with_intro(self, intro: Option<String>) -> Feed`：换掉 `intro`，返回自己。4. `pub fn role(&self) -> Option<&str>`：`self.role.as_deref()`。5. `pub async fn send_draft(&mut self, inbound: InboundDraft, request_id: Option<String>) -> Result<Status, Failure>`（实现里参数可以写成 `mut inbound`，签名不变）：(1) `self.intro` 是 `Some(t)` 而且 `self.user_seen` 是 `false` → `inbound.content.insert(0, Block::Text{text: t.clone()})`；`origin`、`labels` 不变；`self.intro` 不清。(2) 照 `11-cli.md#updates` 的“等停稳”：第 1 步的发命令是 `self.session.send(inbound, request_id)`，第 2、3 步和 `send` 原来的一样。`send(&mut self, text: &str)` 签名不动，函数体只剩转调：`self.send_draft(InboundDraft{origin: Origin::User, content: vec![Block::Text{text: text.to_string()}], labels: Labels::new()}, None).await`。新用到的名字：`agent_runtime::{Block, InboundDraft, Labels, Origin, Table}`、`agent_std::config::commands::CommandTemplate` |
| `oneshot.rs` | `11-cli.md#oneshot` 第 3 步的发 `Send` 改成第 6 条：先 `commands::expand(feed.commands(), <-p 原样>)`；`Err(Unknown{name})` → 打一行 `unknown command '/<name>' (see openagent list commands)`（{#commands} 10.4），返回 `Exit::Usage`，不发命令，`--json` 时也不补打 `Settled` 那一行（退出码不来自状态，同 `11-cli.md#oneshot` 末尾的“出错退出不补”）；否则照第 6 条拼草稿（不加角色块，那是 `Feed` 的事），`feed.send_draft(草稿, args.request_id.clone())` 再等。第 3 步后面讲 `S0` 是 `Suspended{Paused}`、`Interrupted{..}`、`Suspended{Budget{..}}` 时再发什么的两条，和别的步骤，都不变 |
| `interactive.rs` | `11-cli.md#interactive` 第 2 步的“否则”那一条改成：记下 `before`；`commands::expand(feed.commands(), 这一行)`（去掉了行尾、没去别的空白的那一行）：`Err(Unknown{name})` → 打一行 `unknown command '/<name>' (see openagent list commands)`（退出码写 `Exit::Usage`，只用来造 `Failure`；不退出），回到第 2 步，什么都不发；`Ok(Some(e))` → `feed.send_draft(commands::to_inbound(&e), None)`；`Ok(None)` → `feed.send(这一行)`。之后 `before` 是 `Suspended{Paused}` 或 `Interrupted{..}` 时照旧再 `feed.resume(ResumeCause::Continue)`；返回 `Err` 照旧 |
| `run.rs` | 对话那一支的接线和角色核对（`11-cli.md#modes-pick`）：1. 第 3 步 `open::load(&global, &project, &cwd, home.as_deref(), &args)` 的结果绑成 `let mut loaded`（出错照第 8 步，和原来一样）。2. 第 6 步调 `open::session` 之前：`let commands = std::mem::take(&mut loaded.cfg.commands);`（`Table` 有 `Default`、没有 `Clone`；`open::session` 会把 `loaded` 整个交给运行时，运行时用不到命令表）；`let intro = args.agent.as_deref().and_then(|a| loaded.cfg.roles.get(a)).and_then(agent_std::config::roles::intro);`（写了 `--agent` 且角色表里有 → `roles::intro(角色)`，否则 `None`；角色表里没有时 `open::session` 接着报 `unknown role`，用不到它）。3. `Feed::start(opened.session, sink, opened.fresh).await` 得到 `feed` 之后：`let mut feed = feed.with_commands(commands).with_intro(intro);`。4. 接着核对角色（第 1 条）：`args.agent` 是 `Some(a)`、`!opened.fresh`、`feed.role() != Some(a.as_str())` → `Failure::new("--agent only applies to a new session", Exit::Usage)`，照第 8 步 `failure.write(&mut std::io::stderr())`、返回 `failure.exit`，不调 `oneshot::run`、`interactive::run`。5. 之后第 7 步（交互模式续预算，要 `&mut feed`，所以绑定是 `let mut feed`）、第 5 步表里的 `oneshot::run(feed, &args, opened.fresh)`、`interactive::run(feed)` 照旧 |

- Phase 1 的签名都不变：`Feed::send(&mut self, text: &str)`、`oneshot::run(feed, args, fresh)`、`interactive::run(feed)`、`print::list_table(table)`。所以调它们的 Phase 1 测试 `crates/agent-cli/tests/feed.rs`、`crates/agent-cli/tests/oneshot.rs`、`crates/agent-cli/tests/a2_stop_resume.rs` 两张卡都不改。
- `register()` 名字清单的测试由 `P2-G01` 更新（{#p2-skeleton} 16.2 第 7 条），不归这两张卡。

## 13 给软件工厂当 worker {#factory}

结论：工厂把 `openagent` 当一个命令行程序调：一个任务一个会话，`--json` 读结果，退出码决定下一步。适配器在工厂仓库，不在本仓库（R2-7）。

### 13.1 怎么调

```sh
openagent -p "<任务正文>" \
  --agent <角色> \
  --profile factory \
  --session-id <任务编号> \
  --request-id <任务编号>-1 \
  --session-dir <工人的会话目录> \
  --max-steps <步数上限> \
  --max-cost <花费上限> \
  --json
```

| 开关 | 工厂给什么 |
|---|---|
| `-p` | 任务正文（也可以是 `/命令 参数`） |
| `--agent` | 工厂定义的角色，放在工人的全局目录或一个包里；重提时照样带，会话已存在时只核对角色（和开会话时用的不同就是退出码 1，{#p2-cli} 第 1 条） |
| `--profile` | 工厂的权限档，`ask = "deny"`（G6：不停下等批准，问就当拒绝） |
| `--session-id` | 任务编号，要能当会话编号（`[a-z0-9][a-z0-9_-]{0,63}`，不是 Windows 的保留设备名，`agent_runtime::is_session_id`）；已存在就是续那个会话 |
| `--request-id` | 这次提交的编号；工人崩了重提时用同一个，不会重复发 |
| `--session-dir` | 这个工人自己的目录，不和别的工人共用 |
| `--json` | 每行一个 `Update`（带 `"v":1`），最后一行是完整状态（`11-cli.md#json`） |
| `--max-cost`、`--max-steps` | 预算，必带（G6：配置里没有这两项的默认值，不带就不设上限） |
| `--pack` | 可选，工厂的包 |

工厂用的权限档例子（`~/.open-agent/profiles/factory.toml`）：

```toml
default = "deny"
ask = "deny"

[[rule]]
tools = ["*"]
effect = ["ReadOnly"]
verdict = "allow"

[[rule]]
tools = ["write", "edit"]
verdict = "allow"

[[rule]]
tools = ["bash"]
verdict = "allow"
```

### 13.2 退出码和下一步

| 码 | 意思 | 工厂下一步 |
|---|---|---|
| 0 | 停稳在 `Idle`，做完了 | 收结果（看工作目录的改动、最后一条回答） |
| 1 | 用法、配置错，或日志版本比程序新 | 不重试，报给人 |
| 2 | 等批准 | `ask = "deny"` 时不会出现；出现说明权限档配错了，报给人 |
| 4 | 已暂停 | `openagent --resume <id> --continue --json` |
| 5 | 预算用完 | 要继续就 `openagent --resume <id> --continue --max-steps <新的绝对值> --max-cost <新的绝对值> --json` |
| 6 | 被中断或出错 | `openagent --resume <id> --continue --json`；同一个任务连着 3 次还是 6 就报给人 |
| 7 | 会话被别的进程占着 | 等一会儿再试；不要另开进程抢 |
| 8 | 会话已结束 | 不再续 |

表里和 13.3 的 `--resume` 命令都照 13.1 带上同一个 `--session-dir`：不带就到默认的 `<全局目录>/sessions` 里找，找不到会话是退出码 1。带 `--continue` 的再带上 `--profile factory`：续会话时 `ask` 取这一次运行的权限档（G6），不带就用 `config.toml` 的 `profile` 或 `default` 那份档的 `ask`。

### 13.3 一个任务从开始到结束

1. 工厂分配一个隔离的工人（13.4），在里面准备：工作目录（代码）、全局目录（`config.toml`、`models.toml`、角色、`profiles/factory.toml`）、会话目录。
2. 第一次提交：13.1 的命令。`--session-id` 不存在 → 新开会话；`-p` 的字连同 `--request-id` 落成 `Inbound`；会话跑起来。
3. 工厂一行行读 stdout 的 `--json`，可以实时转给人看；进程退出后读退出码和最后一行的状态。
4. 退出码 0：任务做完，工厂验收改动。
5. 工人在中途崩了（进程没了，退出码拿不到）：工厂用同一条命令重提。`--session-id` 已存在 → 续这个会话（开的时候 `Recover`，跑到一半的调用记成结果不明，不重跑）；`--request-id` 相同 → 内核不再落第二条 `Inbound`（接受，不落事件）。崩的时候会话正在跑的，`Recover` 之后停在被中断（`S0` 是 `Interrupted{Crashed}`），命令行照 `11-cli.md#oneshot` 第 3 步自己再发 `Resume{Continue}` 续跑，按最后的状态给退出码（13.2）；只有续跑之后又是 6，才由工厂接着 `--resume <id> --continue`。同一条命令（带着 `--agent`）重提能用，靠三样：会话已存在时 `--agent` 只核对角色，和开会话时用的相同就接着做（{#p2-cli} 第 1 条）；`--request-id` 去重，第一条已经落盘的不再落第二次；角色块只加在会话的第一条用户消息前面，第一条没落盘就崩了的，重提时照样带上，已经落盘的不再带（{#p2-cli} 第 6 条）。
6. 退出码 4、5、6：照 13.2。
7. 任务彻底不要了：`openagent --resume <id> --end --json`（退出码 8）。

### 13.4 隔离（G10）

1. 这条管的是拿产品处理不可信仓库的工厂部署。放开 bash 之后，权限档和批准只防模型犯错，不防恶意仓库里的代码（它能改 `~/.open-agent`、往会话日志里写、留后台进程）。
2. 一个工人一个容器或一个系统账户。
3. 给工人的令牌权限收窄（只能动这一个仓库，没有合并权限）。令牌不进模型看得到的地方。
4. 不共用会话目录，也不共用全局目录。
5. 子 agent 在同一个工人里跑，不另开隔离；能写的子 agent 之间靠 `Exclusive` 串行，不做工作树隔离（{#agent-tool}）。

## 14 版本号和发布 {#p2-version}

结论：Phase 2 不另搭发布。发布和安装是 Phase 0 的事（`docs/02-architecture.md` 第 16 节 P0-6），Phase 2 加的功能经同一条路发出去。

1. 发布路径就是 Phase 0 的那一套：`release.yml`、两个安装脚本、`tools/package.sh`、每个 PR 在三个系统上的部署冒烟。Phase 2 不改它们，不另写冒烟测试，不另出包。
2. 版本号：Cargo 里的版本（根 `Cargo.toml` 的 `[workspace.package] version`）只在为了发版的 PR 里改。
   - 过 G2 的那个 PR（`P2-C02`）把它改成 `0.2.0`，`Cargo.lock` 跟着更新。
   - Phase 2 中途要发修补版：由发版的那个 PR（主干卡）在当时的版本上加补丁号。
   - 所以 Phase 2 开发中的主干报的是上一次发布的版本号（G1 发的 `0.1.0`，或之后的修补版）；`openagent --version` 另带提交号，可以区分。
3. 合并之后在合并提交上打 tag `v0.2.0`（`v` 加工作区的版本）。`release.yml` 由这个 tag 触发，第一步查 tag 等不等于 `v` 加 Cargo 里的版本。

## 15 编程提示词和 `evals/coding` {#coding}

### 15.1 `crates/agent-std/prompts/coding.md`（全文，`P2-G01` 照抄）

```text
You are working as a coding agent.

- To find code, use grep for text and find for file names; use ls to see a directory. Prefer them over running grep or find in the shell.
- Read the code around a change before you edit it, and follow the conventions you see there.
- Keep edits focused on the task. Do not reformat or rename unrelated code.
- After changing code, build it and run the tests that cover the change. If something fails, read the error and fix the cause.
- Use the agent tool for independent pieces of work, such as reviewing a change or searching a large codebase. Give each sub-agent a complete task, because it does not see this conversation.
- When you finish, list the files you changed and the commands you ran to check them.
```

- 内置提示词表加 5 项：`coding`、`tools/grep`、`tools/find`、`tools/ls`、`tools/agent`（`config/prompts.rs` 的 `builtin()`）。
- 怎么用：命令行把它接在 `system` 后面（{#p2-cli} 第 5 条）。运行时不变，装配时仍只取 `system`。

### 15.2 `evals/coding/`（`P2-G01` 建，内容照抄）

每道题一个目录：`task.md` 是交给 agent 的话；`check.sh` 在 agent 跑完之后在工作目录里跑，退出码 0 算过；`files/` 是开始时的工作目录（由 `evals/run.sh` 拷进一个临时目录，`run.sh` 的约定以第 9 步为准）。三道题：

1. `evals/coding/rename-function/`
   - `files/app.py`：

```python
from util import calc_total

def main():
    return calc_total([1, 2, 3])
```

   - `files/util.py`：

```python
def calc_total(items):
    return sum(items)
```

   - `task.md`：`Rename the function calc_total to compute_total everywhere in this project. Keep the behavior the same.`
   - `check.sh`：

```sh
#!/bin/sh
set -e
if grep -rq calc_total --include='*.py' .; then exit 1; fi
python3 -c "import app; assert app.main() == 6"
```

2. `evals/coding/fix-failing-test/`
   - `files/stats.py`：

```python
def mean(values):
    return sum(values) / (len(values) - 1)
```

   - `files/test_stats.py`：

```python
import unittest
from stats import mean

class MeanTest(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(mean([2, 4, 6]), 4)

if __name__ == "__main__":
    unittest.main()
```

   - `task.md`：`The test in test_stats.py fails. Find the bug in the code and fix it. Do not change the test.`
   - `check.sh`：

```sh
#!/bin/sh
set -e
grep -q "self.assertEqual(mean(\[2, 4, 6\]), 4)" test_stats.py
python3 -m unittest -q test_stats
```

3. `evals/coding/list-fixmes/`
   - `files/a.py`：`x = 1  # FIXME: name`；`files/lib/b.py`：`def f():` 换行 `    return 2  # FIXME: check`；`files/lib/c.py`：`y = 3`。
   - `task.md`：`Write the paths of all files in this project that contain the text FIXME into a new file FIXMES.txt, one path per line, sorted, relative to the project root. Do not include FIXMES.txt itself.`
   - `check.sh`：

```sh
#!/bin/sh
set -e
printf 'a.py\nlib/b.py\n' > /tmp/fixmes.expected.$$
diff /tmp/fixmes.expected.$$ FIXMES.txt
rm -f /tmp/fixmes.expected.$$
```

- 成绩表：`evals/run.sh coding` 对每道题跑 3 次，记通过次数；同一个模型和 pi 各跑一遍，表放进 `docs/`（第 14 步，门 G2 看它有没有，不设通过线）。

## 16 骨架卡 P2-G01 {#p2-skeleton}

结论：一个由强模型做的主干 PR：加并钉死 Phase 2 的依赖，建全部桩和资产，改冻结的入口文件。合并之后 Phase 2 的任务才并行；合并时主干上没有红的测试。

### 16.1 新建的文件

| 文件 | 内容 | 之后归谁 |
|---|---|---|
| `crates/agent-std/prompts/coding.md` | {#coding} 的原文 | 冻结 |
| `crates/agent-std/prompts/tools/grep.md`、`find.md`、`ls.md`、`agent.md` | {#grep}、{#find}、{#ls}、{#agent-tool} 的原文 | 冻结 |
| `crates/agent-std/src/config/roles.rs` | {#roles} 8.2 的类型（真的）；`parse`、`scan`、`intro`（签名照 8.2，函数体 `todo!()`；`intro` 的规则见 8.5） | `P2-S04` |
| `crates/agent-std/src/config/commands.rs` | {#commands} 10.2 的类型（真的）；`parse`、`expand`、`to_inbound`、`scan`（`todo!()`） | `P2-S05` |
| `crates/agent-std/src/config/packs.rs` | {#packs} 11.3 的类型（真的）、函数（`todo!()`） | `P2-S06` |
| `crates/agent-std/src/tools/find.rs`、`ls.rs` | `FindTool::new(description)`、`LsTool::new(description)`（真的）；`WalkEntry`（真的）；`spec`、`inspect`、`run`、`walk`（`todo!()`） | `P2-S01` |
| `crates/agent-std/src/tools/grep.rs` | `GrepTool::new(description, read_max_bytes)`（真的）；三个方法（`todo!()`） | `P2-S02` |
| `crates/agent-std/src/tools/agent.rs` | {#agent-tool} 的类型；`new`（真的）；三个方法（`todo!()`） | `P2-S09` |
| `crates/agent-std/src/ext/agents.rs` | {#agents-ext} 的类型；`Agents::new`、`name`（真的）；别的方法（`todo!()`） | `P2-S08` |
| `crates/agent-kernel/tests/data/golden/v1/child_session.jsonl`、`child_session.expect.json` | {#p2-parent} 第 5 条 | 冻结 |
| `evals/coding/**` | {#coding} 15.2 的原文 | 冻结 |

- `scan` 的约定（roles 的是 `scan(dir, warnings)`，commands 的仍是 `scan(dir)`）：列 `dir` 下的 `*.md`，按文件名的字节序，返回成功解析的 `(名字, 值, 路径)`；跳过的规矩见 {#roles} 8.4、{#commands} 10.1，roles 跳过的警告推进 `warnings`。
- 桩里只有 `new`、`name` 和纯数据类型是真的：`register()` 在每个会话开始前都会跑，构造函数不能 panic；默认工具清单和扩展清单要到 `P2-C01` 才加进新名字，所以 `spec`、`inspect`、钩子在那之前不会被调到。反过来，`P2-C01` 换了默认清单之后每个会话都会调到它们，所以 `P2-C01` 的 `after` 里有 `P2-S01`、`P2-S02`（`find.rs`、`ls.rs`、`grep.rs` 在骨架合并前不存在，写不进 `needs_real`）；`ext/agents.rs`、`tools/agent.rs` 经 `after` 里的 `P2-S09` 已经排在它前面。

### 16.2 改的已有文件

1. 根 `Cargo.toml`：`[workspace.dependencies]` 加 `grep-searcher`、`grep-regex`、`grep-matcher`、`ignore`（取在 1.100.1 上能编过的版本，钉死）；`[workspace.lints.cargo]` 加 `unused_dependencies = "allow"`，上一行注释 `骨架期间；本 phase 的门去掉`。`Cargo.lock` 跟着更新。
2. `crates/agent-std/Cargo.toml`：加上面 4 个依赖（`workspace = true`）。
3. 内核：`event.rs`、`codec.rs`、`lib.rs`（{#p2-parent}）。
4. 运行时：`runtime.rs`（`SessionConfig.parent`；`Session::close`、`LiveRuntimeLink::close`，函数体 `todo!()`，归 `P2-R01`）、`handles.rs`（`RuntimeHandle::close` 真的转发，`RuntimeLink` 加 `close`）、`traits.rs`（`HookCtx.parent`）、`registry.rs`（`Layer::Pack`；`Layer` 的 derive 去掉 `Copy`，留 `Debug, Clone, PartialEq, Eq`，{#packs} 11.3 第 1 条）、`testkit/ctx.rs`（补 `parent: None`；测试件的 `RuntimeLink` 加 `close`，返回 `NotOpen{id}`）、`tests/testkit_selfcheck.rs`（补 `parent: None`）、自己造 `HookCtx { .. }` 字面量的文件（补 `parent: None`，{#p2-runtime-fields} 第 5 条：`effects/prepare.rs` 钩子 1、`effects/gate.rs` 钩子 2、`ingest.rs` 钩子 3、`driver.rs` 钩子 4，照 `05-runtime-driver.md#hooks` 的分工；以 `grep -rn "HookCtx {" crates/` 为准）。`close` 的签名和规矩见 {#p2-close}。
5. agent-std：`lib.rs`（模块声明：`tools` 里加 `agent`、`find`、`grep`、`ls`，`ext` 里加 `agents`）；`config/mod.rs`（`pub mod commands; pub mod packs; pub mod roles;`，`Config` 加 `roles`、`commands`，`ConfigFile` 加 `packs`）；`config/loader.rs`（返回的 `Config` 里两张新表先给空表）；`config/layers.rs`（`Pack` 那一支）；`config/prompts.rs`（内置表加 5 项）；`registration.rs`（下表）；`profiles/default.toml`、`readonly.toml`（{#p2-profiles}）。
6. `register()` 的新条目（插在 Phase 1 的条目之间，`Table::add`，来源 `Source::Code{package: "agent-std"}`）：

| 插在哪 | 表 | 名字 | 值 |
|---|---|---|---|
| `bash` 后面 | `tools` | `find` | `Arc::new(FindTool::new(<prompts 的 tools/find>))` |
| `find` 后面 | `tools` | `grep` | `Arc::new(GrepTool::new(<prompts 的 tools/grep>, cfg.file.limits.read_max_bytes))` |
| `grep` 后面 | `tools` | `ls` | `Arc::new(LsTool::new(<prompts 的 tools/ls>))` |
| `permissions` 后面 | `extensions` | `agents` | `Arc::new(Agents::new(<roles 的副本>, <profiles 的副本>, <prompts 的 tools/agent>))` |

7. 测里写死了“登记了哪些名字”的 Phase 1 测试照上表更新期望值：`crates/agent-std/tests/std_register.rs` 的 `code_tables_names`（`tools.names()` 变成 `["bash", "edit", "find", "grep", "ls", "read", "write"]`）和 `ext_and_others_names`（`extensions.names()` 变成 `["agents", "instructions", "mcp", "permissions", "skills"]`）。同样，写死了内置资产内容的两个 Phase 1 测试文件照第 5 条的改动更新期望值：`crates/agent-std/tests/config_prompts.rs` 的 `six_names`（`P1-S05`；内置提示词表加了 5 项，键变成正好 `["coding", "compact", "system", "tools/agent", "tools/bash", "tools/edit", "tools/find", "tools/grep", "tools/ls", "tools/read", "tools/write"]`，`BTreeMap` 的顺序）；`crates/agent-std/tests/config_profiles.rs` 的 `builtin_default_content`、`builtin_readonly_content`（`P1-S03`；两份档的 `rule` 末尾各加 `Rule{tools: ["*"], effect: Some([ReadOnly]), paths: None, access: None, verdict: Allow}`，{#p2-profiles}，规则 1 不动）。命令行的默认清单（`SessionStarted.names`）这时不变，由 `P2-C01` 改（{#p2-cli} 的“按文件分工”）。
8. `docs/tasks/frozen.json` 加 16.1 里“冻结”那几行的条目，`by` 写 `P2-G01`。
9. `Layer` 加了 `Pack{name}`，工作区里对 `Layer` 做穷尽 `match` 的地方要一起补，否则 Phase 1 的代码编不过。`Pack` 那一支的可信度一律和 `Global` 一样（可信）。已知的三处：
   1. `crates/agent-runtime/src/registry.rs` 的 `Table::overlay` 第 1 步算来源可不可信（`05-runtime-driver.md#registry`、`06-registry-config.md#layers-overlay` 第 1 步）：`Source::File{layer: Pack{..}, ..}` → 可信。
   2. `crates/agent-std/src/config/layers.rs` 的 `LayerDir::trusted()`（`06-registry-config.md#layers-code` 第 1 条）：`Pack{..}` → `true`（同 {#packs} 11.3 第 2 条，就是第 5 条里的“`config/layers.rs`（`Pack` 那一支）”）。
   3. `crates/agent-cli/src/print.rs` 里 `list_table` 写 `<来源>` 的那段（`11-cli.md#list` 的来源表）：`File{layer: Pack{name}, path}` → `pack <name> <path>`。例：来源 `File{layer: Pack{name: "rust-team"}, path: "/g/packs/rust-team/agents/reviewer.md"}` 写成 `pack rust-team /g/packs/rust-team/agents/reviewer.md`，`list roles` 里那一行是 `reviewer  pack rust-team /g/packs/rust-team/agents/reviewer.md  Reviews a change for bugs and missing tests; does not edit files.`（{#p2-cli} 第 7 条）。
   - Phase 1 的 spec 里对 `Layer` 分支的只有这三处（`11-cli.md`、`06-registry-config.md`、`10-std-extensions.md`、`05-runtime-driver.md` 里搜 `Layer`、`Project{trusted` 得到的；`10-std-extensions.md` 里没有）。代码以 `grep -rn "Layer::" crates/` 和 `grep -rn "Project {" crates/` 为准逐处看，三处以外查到的穷尽 `match` 同样补 `Pack` 一支、可信度和 `Global` 一样，查到的写进 PR 说明。
   - `Layer` 不再是 `Copy`（{#packs} 11.3 第 1 条），Phase 1 代码里从引用按值取出 `layer` 的地方编不过（E0507），一起改：
     1. 从 `&LayerDir`、`&Source` 按值取 `layer` 的（例如 loader 和各个扫描造 `Source::File{layer, path}`：`06-registry-config.md#skill-md` 第 7 步、`#loader` 读 `config.toml` 里 `[mcp.<名字>]` 和读 `models.toml` 那两步）改成 `.clone()`。代码以 `grep -rn "\.layer" crates/` 为准逐处看，至少有 `crates/agent-std/src/config/loader.rs`、`crates/agent-std/src/config/skills.rs`；查到的写进 PR 说明。
     2. 按值 `match` 一个 `Layer`（例如 `LayerDir::trusted()` 里的 `match self.layer { .. }`）时，`Pack` 那一支写 `Pack{..}`，不绑定 `name`。要用名字的地方（第 3 处 `print.rs`）对引用匹配，`name` 绑成 `&String`。

### 16.3 合并前要过的

1. 全工作区 `cargo check --all-targets` 0 错误 0 警告（三个系统）。
2. Phase 1 的全部测试仍然绿；`agent-kernel` 的 `codec_roundtrip`、`vectors_parse` 绿；`child_session` 的 golden 能解析。
3. `python3 -I tools/spec_include.py --check`、`tools/check_rails.sh` 通过。
4. 16.1 的文件都在，并且每个文件有且只有一张卡管：`python3 -I tools/plan.py check` 查（没人管 0 个）。
