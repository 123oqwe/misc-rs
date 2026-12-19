# ADR-0010 六个接口用 async-trait；上下文自己持有数据

## 状态和日期
- 已定，2026-12-10。
- 生效：Phase 0 的 P0-3（`P0-G03`）写出全部接口、上下文类型和 `Send + 'static` 断言；Phase 1 起各实现照此写。

## 背景
1. 运行时要把实现当 trait 对象放进名字表（4.1“都是 trait 对象”），由名字取（5.3 规矩 1）。CF8 明确不做 Runtime 上的泛型参数。
2. 接口方法是异步的：调模型、起进程、落盘、钩子都要等。
3. 驱动循环要把工具的 `run`、Provider 的流、四个执行器 `tokio::spawn` 出去，future 必须 `Send + 'static`（R9、R20）。
4. v1.1 的 `ToolCtx<'_>` 借用驱动循环里的数据，和 `'static` 冲突；这类错误会在很多并行任务里同时冒出来（executor F5）。
5. v1.1 的 `HookCtx` 带运行时句柄；钩子在驱动循环里同步等，钩子里调 `send` 会互相等死（overeng 第 5 条）。
6. 写实现的是便宜模型，签名要一眼能照抄（X5、X22）。

## 决定
1. 六个接口都用 `async-trait 0.1.92`（R1，第 18 节）。依赖默认的 `Send` 形式，不用 `?Send`。
2. 上下文类型 `ToolCtx`、`HookCtx`、`AssembleCtx`、`CompactCtx`：类型上没有生命周期参数；自己持有数据、可克隆（里面是 `Arc`）；标 `#[non_exhaustive]`（R1）。
3. `ToolCtx` 按值传；`&HookCtx`、`&AssembleCtx`、`&CompactCtx` 可以按引用传（R1）。“没有生命周期”指类型，不是禁止引用。
4. 签名（4.1 原文，P0-3 照写，spec 用 include 引用骨架，X22）：
```rust
#[async_trait] pub trait Provider: Send + Sync {
    async fn stream(&self, req: ModelRequest, cancel: CancelToken) -> Result<ModelResponse, ModelError>;  // 增量的出口在 req 里（R1）
}
#[async_trait] pub trait Env: Send + Sync {
    fn root(&self) -> &Path;
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError>;  // 返回规范路径；出了根目录就报错，除非是只读根且 access=Read（R14）
    async fn exec(&self, spec: ExecSpec, out: OutputSink, cancel: CancelToken) -> Result<ExecStatus, EnvError>;  // OutputSink 是具体类型，按值传（R1）；spec.command: ExecCommand = Program{program, args} | Shell{command}
    // 下面四个文件方法也没有默认实现：每个 Env 都要自己写（R1）
    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError>;
    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError>;
    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError>;
    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError>;
}
#[async_trait] pub trait Store: Send + Sync {
    async fn create(&self, id: &SessionId) -> Result<(), StoreError>;
    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError>;          // 一个会话一个写入者
    async fn append(&self, id: &SessionId, expected: Seq, batch: &[Event]) -> Result<(), StoreError>;  // 整批要么都在要么都不在；调用前必须拿着 WriterLock；约定见 R13
    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError>;
    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError>;
    async fn put_blob(&self, id: &SessionId, bytes: &[u8], meta: BlobMeta) -> Result<BlobRef, StoreError>;  // 内容块按会话放；两个上限由 Store 把关：BlobTooLarge、BlobQuota（D1）
    async fn get_blob(&self, id: &SessionId, r: &BlobRef, range: Option<Range<u64>>) -> Result<BlobRead, StoreError>; // Bytes | Gone(reason)
}
#[async_trait] pub trait Tool: Send + Sync {
    fn spec(&self) -> ToolSpec;                                          // 名字、说明、参数的 JSON Schema、annotations
    fn inspect(&self, args: &Json) -> Result<CallInfo, String>;          // 纯函数；Err = 参数不合法
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome;        // ToolOutcome = Ok{content, labels} | Error{content} | Unknown{note}
}
#[async_trait] pub trait Extension: Send + Sync {
    fn name(&self) -> &str;
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> { /* 默认：什么都不交 */ }          // 装配时交出：工具、系统提示词的一段
    async fn before_model(&self, ctx: &HookCtx) -> Result<Vec<InboundDraft>, ExtError> { /* 默认：不注入 */ } // 钩子 1：每轮注入
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> { /* 默认：Allow */ }             // 钩子 2：Allow | Ask | Deny
    async fn before_persist(&self, ctx: &HookCtx, src: ContentSource, content: Vec<Block>) -> Result<Vec<Block>, ExtError> { /* 默认：原样返回 */ } // 钩子 3：只能删或遮
    async fn on_event(&self, ctx: &HookCtx, event: &Event) -> Result<(), ExtError> { /* 默认：什么都不做 */ }                         // 钩子 4：只看
}
#[async_trait] pub trait Compactor: Send + Sync {
    async fn maybe_compact(&self, ctx: &CompactCtx) -> Result<Option<CompactionDraft>, CompactError>;  // force 在 ctx 里；CompactError 带 usage（R21）
}
```
   - 大括号里的注释是基线的写法，只表示默认实现做什么；真代码以 P0-3 骨架为准（SP2：骨架源码排第一）。
5. `Extension` 的五个方法都有默认实现（R5），都返回 `Result`：有意的失败走 `Err(ExtError)`；“出错”指返回 `Err`、这次调用 panic、超时三种，处理一样（R7，见 ADR-0011）。`Tool` 没有 `attempt` 参数、没有 `cancel` 方法（R2、N52）。
   - `ExecSpec` 用 `command: ExecCommand` 说起什么，封闭的两种：`Program{program, args}`（直接起程序，不经 shell；MCP 服务、技能脚本用）和 `Shell{command}`（交给这个环境的 shell 跑；bash 工具用）。用哪个 shell、程序怎么找，只有 Env 知道；只有 `Shell` 命令会改 Env 记住的目录（4.1 的 R1、STD2、D12）。`ExecSpec` 的其余字段以骨架为准（4.2）。
   - `CompactError` 带 `usage: Option<Usage>`：压缩器出错之前已经花掉的用量，运行时放进 `PrepareFailed.usage`（R21、I14）。
6. 各上下文里有什么：

| 类型 | 字段和方法 | 没有的 |
|---|---|---|
| `ToolCtx` | `session`、`call`、`env`、`blobs`（类型 `Blobs`：`get` 只读本会话日志里引用过的内容块；`put` 存一个内容块到本会话，RT9）、`cancel`（`CancelToken`，包一个 `tokio::sync::watch`）、`progress`、`emit`、`rt`；方法 `add_usage(usage)`（R3、RT6，两处是同一份清单） | 批准、加预算 |
| `ToolCtx.rt` 句柄 | `start`、`open`、`send`、`continue_`、`cancel`、`subscribe`、`status`（R3） | `resume(Approval)`、`Resume{Budget}` |
| `HookCtx` | 会话编号、只读状态、`env`（R4） | 运行时句柄 |
| `CompactCtx` | `cuts`、`force`、当前视图、用量、`model: ModelCaller`（R21） | 无 |
| `AssembleCtx` | `session`、`config`（这个扩展自己在配置里的那张表，`Json`）、`env`、`ro_roots`（这个会话的只读根，和建 `env` 时交给 `EnvFactory` 的那一份相同；要再开同一个根目录的子会话的扩展，把它原样传给子会话，G5）、`own_events`（这个扩展自己以前落过的 `Custom` 事件，按 seq 排；新会话是空的）（R17） | 运行时句柄 |

   - `ToolCtx::add_usage` 可以调多次，运行时加总成一条 `Usage`：token 数和 `cost_micros` 相加，`model`、`served_by`、`context_used`、`context_window` 取最后一次的；`ToolCtx` 为此带一个不公开的字段（R2）。
   - `ModelCaller` 一个方法：`async fn call(&self, model: Option<&str>, system: String, messages: Vec<ModelMessage>) -> Result<ModelResponse, ModelError>`；`model = None` 用会话当前的模型条目；不带工具；密钥、取消、条目查找都由运行时在里面做。summary 压缩器用它调 `[roles] small`，花的用量放进 `CompactionDraft.usage`（R21、STD6）。

7. 取消信号是运行时自己的小类型，不引 tokio-util（R3，第 18 节）。
8. 接口里的出口都不是 `&dyn` 接口（R1、N73）：进度出口 `ToolCtx.progress`、Provider 交增量的出口、`Env::exec` 交进程输出的出口，都是运行时自己的具体类型（里面包一个 tokio 的发送端），可克隆，`Send + Sync + 'static`，按值传。增量出口放在 `ModelRequest` 里，进程输出的出口是 `exec` 的参数。接口方法的参数里不出现 `&dyn`。事件不能丢。三种出口的语义（R1）：

| 出口 | 给谁用 | 满了怎么办 |
|---|---|---|
| `DeltaSink` | Provider 交模型增量 | 丢最旧的，不等 |
| `ProgressSink` | 工具交进度 | 丢最旧的，不等，不阻塞工具 |
| `OutputSink` | `Env::exec` 交进程输出 | 不丢，满了就等（有背压） |

   - `OutputSink` 的公开构造函数 `OutputSink::channel(capacity) -> (OutputSink, OutputReceiver)`，工具和 MCP 客户端自己建。`OutputSink::output` 是 `async`，参数是 `Vec<u8>`：有背压就得等，不能跨等待借用。`OutputStream`（`Stdout | Stderr`）只表示是哪一路输出，不是接收端。
   - bash 工具自己把读到的片段转给 `ProgressSink`。
   - 理由：MCP 走 stdio，一个字节都不能丢；界面上的进度丢几条没关系。
9. P0-3 放一个编译期断言文件：工具的 `run`、Provider 的流、四个执行器的 future 都是 `Send + 'static`（R20）。不写逻辑。
10. 测试件在 `testkit` feature 后面，只有内存假件（R19）。testkit 全部在交付的骨架里就是真实现、冻结（见 ADR-0020）。
11. 文件放哪（R1、X2）：
   - `agent-runtime/src/traits.rs` 只留 6 个 trait、纯数据类型、trait 里真实的默认实现。
   - 带函数体的具体类型放在 `agent-runtime/src/handles.rs`：`DeltaSink`、`DeltaReceiver`、`OutputSink`、`OutputReceiver`、`ProgressSink`、`ProgressReceiver`、`Blobs`（本会话的内容块口）、`Emitter`、`CancelToken`、`CancelSource`、`ModelCaller`、运行时句柄 `RuntimeHandle`，以及 `impl ToolCtx { add_usage }`；另有会话编号的检查函数 `is_session_id`（G12）。三种出口各有一个 `channel(容量)` 构造函数，返回出口和它的接收端。`lib.rs` 里 `pub use` 出来，对外路径不变。
   - 接住 panic 的共用函数 `guarded(call, limit)` 放在 `agent-runtime/src/guard.rs`，交付时就是真实现、冻结：单独开一个 tokio 任务跑这次调用，接住 panic，`limit` 到了就中止；失败分三种 `GuardFail`：`Panicked{message}`、`TimedOut`、`Cancelled`。运行时调用外来代码的每一处（工具的 `inspect` 和 `run`、四个钩子、`assemble`、压缩器、Provider 的 `stream`）都只经它调用；`Store` 的调用是例外：Store panic 由驱动任务接住，调用方得到 `Stopped`（R10）。工作区的构建配置不许设 `panic = "abort"`（R10）。
   - `handles.rs` 在交付的骨架里就是真实现、冻结：要真运行时才能做的事，经包内私有的接口转过去，真运行时那一侧的实现留在归卡的文件里。
   - `Env` 的七个方法都必须实现，没有默认实现。四个文件方法（`read`、`write`、`metadata`、`read_dir`）的约定每个实现都一样，其中 `write` 一律把缺的上级目录建好（`write` 工具靠它，`Env` 没有单独的建目录方法）。本地的四个函数放在 `agent-std/src/env/local_files.rs`：`read(path, range)`、`write(path, bytes)`、`metadata(path)`、`read_dir(path)`，都是 `pub(crate) async fn`；`LocalEnv` 的四个方法各一行转调。`write` 先建目录、写临时文件、落盘、保住原来的权限、改名、同步目录。要本地行为的 Env 自己包一个 `LocalEnv` 转调。理由：默认实现以进程自己的身份读写本机磁盘。远程或沙箱的 Env 少重写一个方法也编得过，然后悄悄读写宿主的盘。改成必须实现，漏写就编不过（R1、N122）。
   - `EnvError` 给模型看的文字只有一个出处：它的 `Display`（六句，原文在 `05-runtime-driver.md` 的闸门一节）。闸门、所有工具和命令行给人看的报错都用它；要补上下文写成“上下文: 原文”，不另写一套（R1）。
   - 执行器的上下文 `EffectCtx` 放在 `agent-runtime/src/effect_ctx.rs`（只有类型，交付时就是真实现、冻结）。执行器读日志只有三种读法：经 `agent_kernel::view`、经 `find_call`、从后往前按事件种类找，不按下标取（Phase 3 第 17 步做长会话时，驱动只在内存里留最后一次压缩边界之后的事件，执行器不用跟着改；第 11 节、P3-1）。句柄背后在真运行时这一侧的实现（`LiveEmitLink`、`LiveModelLink` 和默认的时钟、编号生成器、秘密来源）在 `agent-runtime/src/links.rs`（归卡）。
12. 接口之外的几处签名（4.2、R15）：
   - `Session::send`、`resume`、`cancel`（以及运行时句柄上对应的三个）返回 `Result<Seq, CallError>`：成功时给接受点（这个输入被接受那一刻日志里最后一条已落盘事件的 seq；怎么用它等结果见 ADR-0007 和 RT8）。`CallError = Rejected(Reject) | Failed(RuntimeError)`。`Rejected` 是内核拒绝，什么都没落；`Failed` 是钩子 3 在 `send` 上失败（`Withheld{message}`，什么都没落）、会话已经停掉（R13）这类。
   - 订阅流 `UpdateStream` 另有两个只读的取值 `head()`、`settled()`，没有别的初始状态取值（RT8，见 ADR-0007）。
   - `ModelRequest` 以骨架为准：带 `models`、`secrets`，以及运行时读好的图片字节 `images`（键是内容块的 hash）；Provider 只看请求里的数据，不碰 Store（4.5 第 5 步，见 ADR-0013）。
   - `AskMode = Suspend | Deny`（默认 `Suspend`）定义在 agent-runtime；`SessionConfig.ask`、`Overrides.ask` 各一个字段，不记在日志里，重新打开时重新给（和 `ro_roots` 一样）。闸门执行器第 4 步读它（R11）；agent-std 的 `Profile.ask` 用同一个类型（G6）。
   - `list` 返回 `SessionMeta { id, started_at_ms, root }`，`#[non_exhaustive]`；三项都取自第一条事件。
13. 诊断出口 `Diagnostics`（一个方法 `fn line(&self, text: &str)`）是构造运行时的第四样东西，可选（`RuntimeParts.diagnostics: Option<Arc<dyn Diagnostics>>`），和时钟、编号生成器、秘密来源同类，不进名字表；“6 个接口”不变（RT1）。命令行 `--debug` 时给一个写 stderr 的实现（第 7 节）。

## 候选
| 方案 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|
| A 原生 `async fn` 写在 trait 里 | 不用宏、不装箱 | 1.95 上带 `async fn` 的 trait 不能做 `dyn Trait`；公共 trait 写裸 `async fn` 加不了 `Send` 约束 | 和“都是 trait 对象”冲突 |
| B 手写 `Pin<Box<dyn Future<Output = T> + Send + '_>>` | 没有依赖、签名就是文档 | 每个实现者自己写 `Box::pin(async move { })`，样板多 | 第 18 节：手写啰嗦；实现者多是便宜模型 |
| C dynosaur 0.3.1 | 静态调用不装箱 | 0.x；页面没写 `Send` 和泛型怎么处理；多一个 `DynXxx` 类型 | 不确定的地方太多 |
| D Runtime 上用泛型参数（静态分发） | 零装箱 | 名字表放不进不同类型的实现 | CF8 明确不做 |
| E 什么都不做（v1.1） | 不改 | `ToolCtx<'_>` 和 `spawn` 的 `'static` 冲突；`HookCtx.rt` 会卡死；句柄能批准就能绕开设备签名 | 不可接受 |

## 理由和证据
1. 1.95 上 `dyn` 里调 `async fn` 不能稳定使用；原生 dyn async 的 2026 目标只承诺“定设计”。证据：research-rust §1.1–1.4，已核实（官方页面；本机没编译）。
2. async-trait 0.1.92 把方法改成返回 `Pin<Box<dyn Future + Send>>`，默认要求 `Send`，MSRV 1.71。证据：research-rust §1.6，已核实。
3. dynosaur 的 `Send` 处理官方页面没写。证据：research-rust §1.7–1.8，已核实（“页面未写”）。
4. 上下文带生命周期挡不住 `spawn` 的 `'static`；改成持有 `Arc` 的可克隆结构。证据：executor F5；基线 R20（用编译期断言代替能跑的最小闭环）。
5. `HookCtx` 去掉句柄，否则钩子 4 里 `send` 卡死。证据：overeng 第 5 条；基线 R4、N52。
6. 句柄不给批准。否则扩展或 `agent` 工具能批准请求，绕开 SEC5 和 P3-14 的设备签名。证据：extensibility 第 6 条；基线 R3、N52。
7. 工具报用量用 `ctx.add_usage`，任何结果都能带，子 agent 失败时花的钱也算到父会话。证据：extensibility 第 8 条；基线 R2。
8. 每次调用一次堆分配不要紧，因为接口调用不在热路径。判断，无实证（没有测过）。

## 后果
- 好：所有接口都能做 trait 对象；future 天然 `Send`；上下文能 `clone` 进 `spawn`；加字段不破坏已有实现（`#[non_exhaustive]`）。
- 坏：宏展开让编译错误难读；rustdoc 里签名是装箱后的样子（research-rust §1 取舍表）；每次调用多一次装箱。
- 对后面 phase：Phase 2 的 `agent` 工具用 `ToolCtx.rt` 的七个方法开子会话、等它停稳，每次调用结束时再用 Phase 2 给句柄加的 `close` 关掉子会话（R15、P2-A）；“要停稳时”这类循环接缝以后给 `Extension` 加带默认实现的方法（R4），现在不做。
- 撤回或改掉的旧决定：v1.1 RT5（`HookCtx` 带句柄、扩展能 `send`/`start`）；v1.1 `Tool::run(ctx: ToolCtx<'_>, args, attempt)` 和 `Tool::cancel`（N39、N52）；v1.1 `Compactor::maybe_compact(ctx, force)` 的单独 `force` 参数（R21）；v1.1 `Store::caps()`（R13）；`Provider::stream` 的 `sink: &dyn DeltaSink` 参数、`Env::exec` 的 `out: &dyn OutputSink` 改成具体类型、按值传（N73）；`traits.rs` 里带函数体的具体类型挪到 `handles.rs`（R1）；进程输出的出口从“可以丢”改成不丢、有背压（R1）；`send`、`resume`、`cancel` 的返回值改成 `CallError`（R15）。
- 这一轮改掉的（先写原来的说法）：
  - 钩子 2、3、4 原来不返回 `Result`，出错只能靠 panic；现在返回 `Result`（`before_tool -> Result<Verdict, ExtError>`、`before_persist -> Result<Vec<Block>, ExtError>`、`on_event -> Result<(), ExtError>`）。理由：有意的失败（规则读不了、遮盖做不了）要有一条不靠 panic 的路，接口冻结以后就改不了了（N118）。
  - `BlobReader` 只能读，改名 `Blobs`，加 `put`。理由：二进制原来的接口里没有路；“先存内容、再按引用放”是通行做法（RT9、N120）。
  - `ExecSpec` 原来由调用方写“程序是 bash”，现在 `command: ExecCommand`（`Program`、`Shell`）。理由：Windows 上 `bash` 要按固定顺序找 Git 的 bash，远程环境用它那边的 shell（N119）。
  - `CompactError` 原来不带用量，压缩器出错之前花的钱记不到；现在带 `usage`（R21、N120）。
  - 运行时调用外来代码各处原来各自接 panic；现在只经 `guarded()` 一种做法。理由：各卡不会写出几种不同的消息，也不会多出先后关系（R10、N118）。
  - `send`、`resume`、`cancel` 原来返回 `Result<(), CallError>`；现在返回 `Result<Seq, CallError>`（接受点）。理由：`Settled` 不带归属，调用方只等“下一条”会把别的输入引出的 `Settled` 当成自己的（RT8、N122）。
  - `Env` 的默认 `write` 原来不建上级目录、本地实现建，读文件也写了两份；现在约定一律建，本地实现只重写 `write`（“只重写 `write`”后来又改了，见下一条）。`EnvError` 的文字原来闸门和 Phase 2 的搜索工具各写一套；现在只出自 `Display`（R1、N122）。
  - `Env` 的四个文件方法原来有默认实现，函数体在 `agent-runtime/src/env_default.rs`（归卡 `P1-R02`），`LocalEnv` 只重写 `write`；现在七个方法都必须实现，本地的四个函数在 `agent-std/src/env/local_files.rs`，`LocalEnv` 各一行转调；删掉 `env_default.rs`、卡 `P1-R02` 和它的两个测试文件，任务卡 109 → 108。理由：默认实现以进程自己的身份读写本机磁盘，远程或沙箱的 Env 少重写一个方法也编得过，然后悄悄读写宿主的盘；改成必须实现，漏写就编不过（R1、N122）。“6 个接口”不变。
  - `ModelRequest` 原来“保持骨架的样子”，Provider 拿不到图片字节；现在带 `images`（4.5、N122，见 ADR-0013）。
- 终审之后又改的（先写原来的说法，N122）：
  - `AssembleCtx` 原来只有 `session`、`config`、`env`、`own_events`，Phase 2 的 `agents` 扩展要经 `Agents::new` 拿命令行算出的只读根，可扩展在 `register()` 里构造时命令行还没算；现在 `AssembleCtx` 加 `ro_roots`（放在 `env` 后面），运行时的 `assemble` 加参数 `ro_roots: &[PathBuf]`（放在 `env` 后面、`log` 前面），testkit 的 `assemble_ctx` 签名不变、`ro_roots` 填空的。理由：只读根是这个会话的事，源头只有一个；扩展从装配上下文拿，子会话和父会话就不可能不一样。六个接口的方法不变，`AssembleCtx` 本来就是 `#[non_exhaustive]`（R17、P2-A）。
- 原来交回架构师的两条，基线已答：出口要不要 `Send + Sync`，改成具体类型、`Send + Sync + 'static`、按值传（R1、N73）；`AssembleCtx` 的字段清单见上表（R17）。
- 编译情况：本机（macOS，Apple 芯片）做过的：用仓库钉的 1.100.1、完整的依赖清单和锁文件，`cargo check` 把整个工作区的全部目标（含测试代码）编过，0 个错误、0 条警告；`cargo clippy` 查过整个工作区，0 条警告；`cargo fmt --check` 没有要改的。测试只运行了四个文件，全部通过：内核的 `codec_roundtrip`（13 个）和 `vectors_parse`（3 个）、运行时测试件的自检 `testkit_selfcheck`（71 个）、agent-std 假服务端的自检 `fake_server_selfcheck`（27 个）。别的测试（含 `os_selfcheck`、`deploy_smoke`）都没有运行过；它们的第一次运行、Linux 和 Windows 上的编译、`cargo deny` 都在 Phase 0 的 CI 上。签名以骨架 `crates/agent-runtime/src/traits.rs` 和 `handles.rs` 为准（SP2）。

## 什么时候重新考虑
1. Rust 稳定版能在 `dyn Trait` 上调 `async fn` 时（research-rust §1.2 的目标落地）。
2. P0-3 的 `Send + 'static` 断言编不过，而原因在宏展开时。
3. async-trait 停止维护，或新版本改了默认 `Send` 的行为时。
4. 有测量表明接口调用的装箱成了瓶颈时。
5. 第一次要给 `HookCtx` 加运行时能力（R4 说的“要停稳时”方法）时，先重审卡死问题。
