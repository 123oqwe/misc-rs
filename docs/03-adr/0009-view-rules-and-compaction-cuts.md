# ADR-0009 视图规则和 upto；压缩切点由内核给

## 状态和日期
- 已定，2026-12-10。
- 生效：Phase 1，内核主干（第 16 节第 1 步）。门槛 G1 之后内核不计划再改（总原则 3）。

## 背景
1. 发给模型的那串消息（视图）必须只凭日志就能还原，重放和在跑看到的一样（I5、4.4 装配记录）。
2. 会话在跑时可以排队发消息（R1-6）。v1.1 的日志里没有“这次调模型发到哪条为止”的边界：调模型期间到的消息在视图里排到回答前面，下一次请求以助手消息结尾。
3. 厂商要求每个工具调用后面紧跟它的结果。孤儿结果、没结果的调用都会 400（I9）。
4. 压缩只在调模型前做（R1-8）。v1.1 只查 `upto ≤ compactable_upto`，没说这个数怎么算；切进一批中间会永久 400。
5. 约束：内核不藏状态（总原则 1）；`decide` 不读内容（K0）；规则要用的东西都必须能从日志推出。
6. 这个边界以后补很贵：Phase 1 写下的日志没有它，旧会话的视图就永远是错的顺序。

## 决定
### 1 upto（N41）
- `CallModel { epoch, upto }`：`upto` = 发出这个 effect 时日志的最后一条 seq（3.5）。
- 运行时只用 seq ≤ `upto` 的日志建视图。函数：`view(log: &[Event], upto: Seq) -> Vec<ViewEntry<'_>>`（3.8）。
- `log` 的入参约定（3.8）：按 seq 升序、中间不缺的一段事件：或者从 seq 1 起；或者是一段后缀，它的第一条的 seq 不大于 `k + 1`，`k` 是这段里 seq 不超过 `upto` 的最后一条 `Compacted` 的 `upto`（这条 `Compacted` 必须在这段里）。段里没有 seq 不超过 `upto` 的 `Compacted` 时，这段必须从 seq 1 起。两种给法算出的视图相同：`view` 只读 seq 大于 `k` 的事件和这条 `Compacted` 本身（VW1）。实现不许把下标当 seq 用（`log[i].seq` 不一定是 `i + 1`）。`view` 不检查这一条（它没有出错的出口），给错是调用方的错。Phase 1、2 的运行时一直给从 seq 1 起的整段。
  - 向量不加条数，运行器 `run_view_vectors` 另守一条：每条向量先用整段日志算一遍；`given` 里有 seq 不超过 `upto` 的 `Compacted` 时，再用后缀算一遍，后缀从 seq 等于 `k + 1` 的那条起（`k` 是最后一条这样的 `Compacted` 的 `upto`）。两遍都必须等于 `expect_view`。
- `ModelDone { epoch, upto, content[], stop, usage, model, served_by, labels }` 把 `upto` 原样带回。
- `AssistantMessage { content[], stop, model, upto, labels }` 记下它（3.3 第 3 条）。
- `owed`（欠一次模型调用）= `last_inbound > last_upto` 或 `last_result > last_msg`（3.6）。

### 2 视图规则（3.8，编号 VW1–VW8）
| 编号 | 规则 |
|---|---|
| VW1 | 从最近一次 `Compacted` 开始：先是摘要，再是 `upto` 之后的事件 |
| VW2 | `Inbound` 是用户一侧的消息，带着 `origin`；“外部内容”“触发”怎么标出来由 Provider 层按固定写法做 |
| VW3 | 每条带工具调用的助手消息后面紧跟每个调用一条结果，按调用顺序排，不按完成顺序 |
| VW4 | 对任何 `upto` 都有定义。对每条助手消息 A，记 `end(A)` = A 那一批工具调用在 `log[..=upto]` 里最后一条结果的 seq；A 没有工具调用，或一条结果都还没有，`end(A) = A.seq`。seq 落在 `(A.upto, end(A)]` 里的 `Inbound`，按 seq 顺序排在 A 整块的后面；A 整块 = A 和它在 `log[..=upto]` 里已有的全部结果（结果按 VW3 的调用顺序排，所以整块的最后一项不一定是 seq 为 `end(A)` 的那条）。别的 `Inbound` 留在原位。例：日志 `1 SessionStarted, 2 Inbound, 3 助手消息(调用 c0、c1；upto=2), 4 Usage, 5 Inbound, 6 ToolResult(c1), 7 ToolStarted(c0), 8 ToolResult(c0)`，`upto=8` → `Inbound 2，助手消息 3，c0 的结果（seq 8），c1 的结果（seq 6），Inbound 5`。参考模型的写法和这条在“一批已收尾”“一批没收尾”两种视图上排出来的都一样，不用改实现（`model/README.md` 第 8 节） |
| VW5 | `ToolStarted`、`Suspended`、`Resumed`、`Usage`、`Custom`、`SessionStarted`、`Ended` 不进视图 |
| VW6 | `Ref` 和 `Gone` 原样留在视图里，运行时在发之前换成内容或占位话。占位话按原因固定，一共四句：`Redacted` → `[content removed by a filter]`；`NotKept` → `[content was too large to keep]`；`Erased` → `[content erased at the user's request]`；`Withdrawn` → `[content withdrawn by its source]`。非 `Ok` 的工具结果，运行时在同一层另加一行固定的话（见下表），也不落盘 |
| VW7 | 每次调模型发出去的视图 = 上一次发出去的视图 + 中间新增的内容（压缩那一次除外） |
| VW8 | `Approve{edited_args}` 不改 `ToolCall` 块。写入时机在落盘前：运行时给一个改过参数的调用造 `ToolDone` 时，加一句 `[The approver changed the arguments to: <json>]`，三种结果都加：`Ok`、`Error` 在 `content` 最前面加一个 `Text` 块；`Unknown{note}` 没有内容字段，加在 `note` 最前面，后面跟一个换行再接原来的说明（原来的说明是空的就只有这一句）。`<json>` 是 `serde_json::to_string` 的紧凑写法，键按字典序。内核自己造的结果（`Denied`、`Skipped`、`Unknown`，以及 `Invalid` 变成的 `Error`）不加：内核的状态里不放参数。已知的缺口：立刻停、结束、崩溃恢复落下的 `Unknown`，以及批准人改完参数后被闸门判成不合法或拒绝的调用，模型看不到“参数被改过”；这几种情况下一步都有人在场，重试也还要过闸门，只是少一句说明，不是安全问题。视图只借用日志，不造句子 |

- 给模型看的固定句子、系统自己写进事件的文字（内核写的 T2 那两句、运行时写的 VW8 那句），一律英文，逐字写在 spec 里，测试逐字比；spec `12-errors.md` 汇总成一张表（3.8）。
- 非 `Ok` 的工具结果，运行时在“取内容”那一步（4.5 第 4 步，和 VW6 同一层）在最前面加一行固定的话，后面接日志里存的内容（有的话）。这一行不落盘，所以以后改措辞不动日志：

| 状态 | 加在最前面的一行 |
|---|---|
| `Error` | 不加 |
| `Denied` | `[The call was not run: permission was denied.]` |
| `Skipped` | `[The call was not run: the run was stopped first.]` |
| `Unknown` | `[The call was started, but its outcome is unknown. It may or may not have taken effect. Check before retrying.]` |

  - 协议里有 `is_error` 的，这四种状态都置真。
  - 理由：内核自己造的 `Skipped`、`Unknown` 内容是空的，模型不知道发生了什么；`Unknown` 要提醒别盲目重试。

### 3 压缩切点 cuts（N44）
- 只能切在两种地方，且前面没有模型还没看过的消息。由 `evolve` 维护 `State.cuts`（升序）：

| 事件 | 条件 | 状态变化 |
|---|---|---|
| `AssistantMessage` | 内容里没有 `ToolCall` 块，且 `last_inbound ≤ upto` | 这条消息的 seq 加进 `cuts` |
| `ToolResult` | 这一批全 `Done`（收尾），且 `last_inbound ≤ last_upto` | 这条结果的 seq 加进 `cuts` |
| `Compacted` | 无 | `compacted_upto = upto`；`cuts` 只留大于 `upto` 的；`compacted_this_step = true` |

- 内核把 `cuts` 交出去：K3 `step()` 发 `Prepare { epoch, force=false, cuts }`；T4 遇 `ContextOverflow` 且 `compacted_this_step=false` 时发 `Prepare { epoch, force=true, cuts }`。
- 压缩器从 `CompactCtx` 拿 `cuts`、`force`、当前视图和用量（R21）。用量 = 从日志末尾往前找到的第一条 `call` 为 `None` 的 `Usage` 事件的内容；往前找的路上先碰到 `Compacted` 就停，算没有（`None`）；找不到也是 `None`。返回的 `upto` 必须是 `cuts` 里的一个；`cuts` 为空必须返回“不压”。
- T2 收 `Prepared`，按这个顺序：
  1. 落 `Usage`（有的话）。
  2. 带了压缩结果但 `upto` 不在 `cuts` 里 → 落 `Suspended{Interrupted{Failed{Prepare, message}}}`，`message` 是 `compaction cut <upto> is not a legal cut`（`<upto>` 写十进制数）。到此为止。
  3. `force=true` 却没带压缩结果 → 落 `Suspended{Interrupted{Failed{ContextOverflow, message}}}`，`message` 是 `context overflow: compaction produced no result`。到此为止，不调模型。
  4. 落 `Compacted`（有的话）、注入的 `Inbound(origin=Extension)`，发 `CallModel{epoch, upto=此刻最后一条 seq}`。
  - 第 2、3 种情况下，注入的消息和压缩结果都丢掉。所以钩子 1 注入的消息以落盘为准：扩展不要用内存里的标记记“已经注入过”，要看日志里有没有自己的 `Inbound(origin=Extension)`（4.3）。
- 不变量：I7（同 VW7）、I9、I11（`Compacted.upto` 一定是当时的合法切点）、I12（视图不以助手消息结尾，没有“有调用没结果”的助手消息）。

### 4 例子（一批里有消息插进来）
```
seq 2  Inbound(m1)
seq 3  AssistantMessage(upto=2, 调用 c3_0)   有调用：不是切点
seq 4  ToolStarted(c3_0)
seq 5  Inbound(m2)                            批没收尾时到达
seq 6  ToolResult(c3_0)                       收尾；last_inbound=5 > last_upto=2：不是切点
下一次 CallModel{upto=6} 的视图：m1, A3, R6, m2   （VW3、VW4；不以助手消息结尾）
seq 7  AssistantMessage(upto=6, 无调用)       last_inbound=5 ≤ 6：是切点，cuts=[7]
```

## 候选
| 方案 | 是什么 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|---|
| A 按日志顺序排视图（v1.1 V4、T2） | 不记 `upto`；T2 收到 `Prepared` 时“排队的消息到此都算已送达” | 少一个字段 | “已送达”只在内存里，破 I5；调模型期间来的消息排到回答前面 | kernel-read F3、kernel-model F1/F5 用轨迹证明它错 |
| B 切点只在回合开始处 | `Compacted.upto` 必须是某一回合开始那条事件的 seq（kernel-model F10 的改法） | 规则更少 | 长任务一直在跑工具时没有切点，中途压不动 | 基线改成每批收尾处也能切（N44） |
| C 内核只给上限（v1.1 N27） | `Prepare{force_compact, compactable_upto}`，压缩器在上限内自己挑 | 压缩器自由 | 上限怎么算没写；切在调用和结果之间出孤儿结果 | kernel-read F6、kernel-model F10 |
| D 什么都不做 | 保持 v1.1 的 V1–V7 和 T2 | 没有改动 | 上面 A、C 的错误全部留着，第一次压缩或排队就可能永久 400 | 不可接受 |

## 理由和证据
1. `upto` 让“模型当时看到了什么”只凭日志就能还原，调模型期间到的消息排对位置。证据：kernel-read F3；kernel-model F5（最短轨迹违反 V_END、V_FAITH）。
2. 加 `upto` 是 kernel-model 12 条修正里的一条；fixed 模式广度搜索 80 万状态、20 万次随机运行零违规；去掉它（消融 `echo`）重新出现 HANG、I5、V_END 等。证据：kernel-model 第 2、4、5 节。那次验证的修正集合和 v2 不完全相同（v2 用 epoch 代替 effect 上的 `at`，切点规则也不同）。v2 规则另由参考模型 `model/kernel_model.py` 穷举验证，状态数、随机运行次数、违规数和卡死数见 `model/README.md` 第 4 节，覆盖的界限见同文件第 5 节（一轮最多 3 个调用、内容只有 `Text` 和 `ToolCall` 块、生成的 JSON 没有在 Rust 里跑过）。
3. 切点由内核从日志算，压缩器只能从里面挑，孤儿结果写不出来。证据：kernel-read F6；kernel-model F10（6 步轨迹破 I9）。
4. 每批收尾处都能切，长任务中途才压得动。证据：基线 N44（来自 KR F6、KM F10）。判断，无实证（没有测过长任务里切点有多少）。
5. I7 原来的“视图只在末尾增长”成立不了，改成按“每次调模型”比较。证据：kernel-model F14。
6. 改过的参数要让模型看得到。证据：kernel-read F12；overeng 第 8 条；基线 N58 保留 `edited_args`。
7. VW4 照“排在 A 整块的后面”读：参考模型用 3000 次带种子的随机运行核对过 37320 个（日志, upto），照原来的字面读法有 367 处和模型不同，按“整块之后”读 0 处不同。证据：基线 N108；`model/README.md` 第 8 节。
8. 视图 VW6、VW7、VW8 的 10 条测试向量（`view.json` 的最后 10 条）由参考模型生成，不是手算的；运行器 `run_view_vectors`。证据：基线 3.9、N120；`model/README.md` 第 4 节第 5 条。
9. `log` 可以是压缩边界之后的后缀。证据：参考模型的 `view` 本来就只读压缩边界之后的事件，放宽不改任何结果（基线 3.8、N122）。趁 `view` 还没写就把约定定准，Phase 3 第 17 步做长会话时内核不用动（P3-1）。

## 后果
- 好：视图只由日志决定，重放一致；压缩不会切出孤儿结果；长任务批与批之间能压。
- 坏：每条 `AssistantMessage` 多一个字段；会话在跑时用户不断插消息，`last_inbound` 会一直挡住切点，强制压缩可能拿不到切点，结果是 `Interrupted{Failed{ContextOverflow}}`（判断，无实证）。
- 对后面 phase：golden 日志 v1 必须带 `upto`；Phase 3 的 `AssistantMessage.labels` 由运行时填（P3-D），视图规则不变。
- 撤回或改掉的旧决定：v1.1 N27（细化为 N44）；v1.1 T2 的“排队的消息到此都算已送达”；v1.1 `Prepare{force_compact, compactable_upto}` 换成 `Prepare{epoch, force, cuts}`；v1.1 视图规则 V1–V7 改名 VW1–VW7 并改写 VW4、VW7（X16）；v1.1 I7 改写；VW8 那句从中文改成英文（N76），写入时机定在落盘前、视图不造句子（VW8）；T2 改成先落 `Usage`，两句出错文字定成英文（T2）；非 `Ok` 的工具结果发给模型时加一行固定的话（4.5 第 4 步）。
- 原来交回架构师的两条，基线 3.8 已答：VW4 的区间右端是 `end(A)`，没有调用或一条结果都还没有时 `end(A) = A.seq`；VW6 的四句占位话原文见上表。
- 这一轮改掉的（先写原来的说法）：
  - VW4 原来写“排在 seq 为 `end(A)` 的那一项之后”，现在写“排在 A 整块的后面”，附例子。实现不用改。理由：结果按调用顺序排（VW3），不按 seq；照原来的字面读，结果乱序回来、区间里又有 `Inbound` 时会把 A 的结果拆开，违反 VW3 和 I9（N108）。
  - VW8 原来写“在内容最前面加一个 `Text` 块，不管结果是什么”，`Unknown{note}` 没有内容字段、加不进去；现在三种结果分开写，内核造的结果不加，缺口写明。没有改成由内核统一写：那要把参数放进状态（N109）。
  - VW6–VW8 的期望原来是手算的，现在由参考模型生成（3.9、N120）。
  - `view` 的 `log` 原来没有写入参约定，默认是从 seq 1 起的整段；现在也可以是从最后一次压缩边界起的后缀，实现不许把下标当 seq 用，`run_view_vectors` 对有 `Compacted` 的向量再用后缀算一遍（3.8、N122）。理由：Phase 3 第 17 步驱动只在内存里留最后一次压缩边界之后的事件，约定现在定准，到时内核不用动；放宽不改任何结果。
- 终审之后又改的（先写原来的说法，N122）：
  - “整段和后缀算出的视图相同”原来要给卡 `P1-K11` 加一个具名用例；现在不单列用例，由运行器 `run_view_vectors` 守（有压缩的向量再用后缀算一遍），`P1-K11` 的 view 测试调它。理由：`P1-K11` 的 `cases` 是向量对象，放不进具名用例，也不需要：它的 view 测试调运行器就已经查了（3.8）。
  - 压缩器拿到的用量原来只写“最近一次用量”，会越过 `Compacted` 拿到压缩前的那条（紧挨在 `Compacted` 前面的还是压缩器自己那次调用的用量，T2 先落 `Usage` 再落 `Compacted`）；现在往前找碰到 `Compacted` 就停，算 `None`。理由：那说的是压缩前的上下文，拿它判断会让刚压过的会话再压一次；这样找，在整段日志和压缩边界之后的后缀上结果一样（R21）。

## 什么时候重新考虑
1. 要做第 11 节说的“清工具结果式的压缩”时：`Compacted{upto, summary}` 表达不了它（extensibility 第 15 条）。到时给 `Compacted` 加一个带默认值的字段（例如 `cleared: [CallId]`）和一条视图规则，旧日志照样能读；Phase 1–2 不做（第 11 节）。
2. 要加手动压缩时（第 11 节：内核要加一个输入）。
3. Phase 3 个人版压缩要“保留必须留的条目”（P3-F）而这些条目在切点之前时。
4. 参考模型或向量在 v2 规则上找出违反 I7、I9、I11、I12 的轨迹时。
5. 试跑里出现“需要强制压缩却没有切点”的会话时。

## 没定的
没有。原来交回架构师的两条，基线 3.8 已答（见“后果”里“这一轮改掉的”）：
1. VW8 那句加不进 `Unknown` 结果：已定为加在 `note` 最前面，后面跟一个换行；内核自己造的结果不加，缺口照实写明（N109；`model/README.md` 第 6 节“这一版新发现的”第 1 点）。
2. VW4 照字面读会把 A 的结果拆开：已改写成“排在 A 整块的后面”，和参考模型的读法一致（N108；`model/README.md` 第 8 节）。
