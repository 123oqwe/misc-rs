# ADR-0005 11 种事件、序列化约定、兼容规则和版本闸

- 状态：已定，2026-12-10。
- 生效：Phase 0（P0-2 写类型和手写的反序列化，P0-5 放 golden 日志 v1）；之后每个 phase 都受它管，Phase 3 结束冻结。
- 依据：`docs/02-architecture.md`（下称基线）第 0 节（总原则 3、4）、3.2、3.2a（S1–S6）、3.3、3.6、3.7（T2、T5）、3.8（VW8 和固定句子）、3.11、第 14 节交接表、第 16 节；N33、N47、N58。
- 证据里的 `review/`、`history/` 是方案阶段的评审稿和历史稿，不进仓库，只说明来历；和基线不一致时以基线为准。

## 1 背景

1. 一份结构只追加的事件日志是唯一真相（第 0 节）；Phase 2、3、4 都要读 Phase 1 写下的日志（第 14 节交接表）。
2. 很多东西定成“以后再加”（`parent`、Phase 3 的标签处理、擦除），全靠“旧日志能读、旧程序不会读错”这一条撑着。
3. Phase 3 要按标签擦除内容，可日志不能改结构（P3-D）。
4. 事件要能重放出同一个状态，序列化不能有随进程变化的顺序（I5）。

## 2 决定

**信封（S1）**：

```rust
pub const LOG_VERSION: u16 = 1;
pub struct Event { pub v: u16, pub seq: Seq, pub at_ms: u64, pub body: EventBody }
```

```json
{"v":1,"seq":2,"at_ms":1000,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"你好"}],"labels":[]}}
```

**11 种事件**（总原则 4：这个数不变）：

| # | 事件 | 字段 |
|---|---|---|
| 1 | `SessionStarted` | `session`、`root`、`names`（`model`、`effort`可空、`env`、`compactor`、`tools[]`、`extensions[]`、`profile`、`role`可空）、`limits`（`max_steps`可空、`max_cost_micros`可空）、`labels` |
| 2 | `Inbound` | `origin`（`User`、`Assistant{session}`、`Trigger{name}`、`External{source}`、`Extension{name}` 五选一）、`content[]`、`labels`、`request_id`可空 |
| 3 | `AssistantMessage` | `content[]`、`stop`（`EndTurn`、`ToolUse`、`MaxTokens`、`Refusal`、`Other`）、`model`、`upto`、`labels` |
| 4 | `ToolStarted` | `call`、`grant{by, reason}`，`by` 是 `Rule` 或 `Approval`；`Approval` 不带批准的 seq，写出来是 `{"type":"Approval"}`，是哪一次批准从日志看（T5） |
| 5 | `ToolResult` | `call`、`status`（`Ok`、`Error`、`Denied`、`Skipped`、`Unknown`）、`content[]`、`labels` |
| 6 | `Suspended` | `reason`：`Approval{asks[{call, reason, summary}]}`、`Paused`、`Budget{kind: Steps 或 Cost}`、`Interrupted{cause}`；`cause` 是 `Cancelled`、`Crashed`、`Failed{class, message}` |
| 7 | `Resumed` | `cause`：`Approval{of, decisions[{call, decision}]}`、`Continue`、`Budget{limits}`；`decision` 是 `Approve{edited_args 可空}` 或 `Reject{note 可空}` |
| 8 | `Compacted` | `upto`、`summary[]`、`labels` |
| 9 | `Usage` | `model`、`served_by`、`input_tokens`、`output_tokens`、`cache_read`、`cache_write`、`context_used`、`context_window`、`cost_micros`、`call`可空 |
| 10 | `Custom` | `owner`（运行时填）、`kind`、`data` |
| 11 | `Ended` | 没有字段 |

- 事件里的 `InterruptCause`（`Failed` 带 `message`）照上表。状态和对外状态里用的是 `StopCause`（`Cancelled`、`Crashed`、`Failed{class}`），不带 `message`（3.6，见 ADR-0007）。
- `FailClass`：`ContextOverflow`、`Transient`、`Overloaded`、`Auth`、`Invalid`、`Refused`、`Cancelled`、`Prepare`。
- 系统自己写进事件的文字一律英文，逐字写在 spec，测试逐字比；spec `12-errors.md` 汇总成一张表（3.8）。全部列在那张表里，例如：内核在 T2 写的 `compaction cut <upto> is not a legal cut`（`<upto>` 写十进制数）和 `context overflow: compaction produced no result`；内核包的截断函数放在被截断的工具输出中间的 `[output truncated: <omitted> of <total_bytes> bytes omitted]`（运行时的 `ingest.rs` 在落盘前调它，这句随截断后的文字进 `ToolResult`，见 ADR-0019）；运行时在落盘前写的 VW8 那句 `[The approver changed the arguments to: <json>]`（见 ADR-0009）。
- 内容块 `Block`：`Text`、`Image`、`ToolCall`、`Thinking`、`Ref`、`Gone{reason}`（`Redacted`、`NotKept`、`Erased`、`Withdrawn`）、`Opaque`、`Unknown`（3.2）。

**序列化约定（S2–S6）**：
1. S2 带数据的枚举一律 `#[serde(tag = "type")]`，变体名照 Rust 写（大驼峰），字段名蛇形；只有单元变体的枚举写成字符串；例外只有 `GrantBy`，写成 `{"type":"Rule"}` 或 `{"type":"Approval"}`（上表第 4 行）。
2. S3 `Option` 字段：`#[serde(default, skip_serializing_if = "Option::is_none")]`；`Vec`、`Labels`：`#[serde(default)]`，总是写出来。
3. S4 列表里不用元组，用带名字段的结构（例如 `GateItem { call, outcome }`）。
4. S5 `EventBody` 和 `Block` 的反序列化手写（`codec.rs`）：`type` 不认识的整条留成 `Unknown(Json)`，写回原样写出；没有 `type` 或它不是字符串就报错（骨架 `codec.rs`）。
5. S6 版本闸：打开日志时 `v` 大于本程序支持的版本就拒绝，错误 `UnsupportedLogVersion`，命令行退出码 1。给已有枚举加变体，`v` 加一；加可选字段不加。以后加的字段一律 `#[serde(default)]`，由 golden 日志测试守着（M4）。
6. JSON 的 `Map` 用 serde_json 默认的 `BTreeMap`；全工作区不许开 `preserve_order`（X14）。

**兼容规则（3.11）**：
1. 读的时候：不认识的字段跳过；不认识的事件种类和块种类留成 `Unknown`，原样带着。
2. **结构只追加**：能擦除的 Store（Phase 3）可以把某条事件里的内容原地换成 `Gone{Erased}` 或 `Gone{Withdrawn}`，结构不动；I6 保证状态不变。jsonl Store 不支持擦除。
3. “内容”指：各种块的正文、`ToolCall.args` 和 `raw`、`Thinking`、`Opaque.data`、`Compacted.summary`、`Custom.data`、出错信息。
4. 不预留“以后可能用”的字段，不放 `extra` 口袋（N33）。例外：`labels` 字段现在就在，Phase 1–2 恒为空，处理推到 Phase 3（N58）。
5. 每次动约定：改 spec，往 `tests/data/golden/` 加一份旧日志。
6. 向量和 golden 数据的写法（第 16 节）：空的可选字段省掉、不写 `null`；带默认值的字段写出来（例如 `"labels": []`）；键名和 `type` 标签和 serde 属性逐字一致；不许出现内核不认识的事件或块种类。`tests/vectors_parse.rs` 按“读进来再写出去、值相等”查。
7. 已知的下一次加法：Phase 2 给 `SessionStarted` 加 `parent { session, call, depth }`，可选字段，`v` 不变（P2-A）。

## 3 候选

**A 现在预留字段和 `extra` 口袋**（`forked_from`、`prev`、`result_schema`、几处 `extra`）
- 好处：以后加东西不用想版本。
- 代价：字段没人填、没人读，含义没定；口袋里的东西不受类型检查。
- 没选：N33 撤回；日志规则本来就允许以后加可选字段。

**B 不设版本闸，只靠 `Unknown` 跳过**（v1.1 的 3.11）
- 好处：旧程序什么都能打开。
- 代价：已认识的事件里出现新变体（比如新的停下原因），旧程序要么解析失败，要么当 `Unknown` 跳过；跳过就算错状态，接着可能执行调用。
- 没选：过度设计评审第 9 条；S6 补上。

**C 为了擦除，所有内容都存成 `Ref`**（安全评审 F8 的建议、使用方评审第 3 条的方案 b）
- 好处：日志行里没有内容，擦除只动内容块。
- 代价：每段短文字都要一个内容块；助手消息正文也要先存块再落事件。
- 没选：基线改成原地换内容、结构不动（3.11）。使用方评审第 3 条自己建议的也是原地换（方案 a）。

**D 加任何东西都把 `v` 加一**
- 好处：规则最简单。
- 代价：只加了一个可选字段，旧程序也打不开新日志，而旧程序本来能安全跳过它。
- 没选：S6 只对“给已有枚举加变体”加一。判断，无实证。

**什么都不做：保留 v1.1 的 3.11（日志只追加、没有版本闸）**
- 好处：不用写版本闸和 golden 的流程。
- 代价：同候选 B 的问题；Phase 3 的擦除和“只追加”直接冲突。
- 没选：见第 4 节第 1、3 条。

## 4 理由和证据

1. 没有版本闸，前面所有“以后再加”都会出事：旧程序遇到新变体会算错状态。〔review/overeng.md 第 9 条。评审判断〕
2. 新变体要加版本、可选字段不用：旧程序跳过不认识的字段是安全的，因为内核做决定不读内容（K0）、可选字段内核不碰（总原则 3）。〔基线 3.2、第 3 节开头。判断，无实证〕
3. 擦除和只追加冲突：助手消息正文、`Thinking`、`ToolCall.args`、`Compacted.summary` 都内联在日志里，只擦 `Ref` 擦不到。〔review/consumers.md 第 3 条，引 Anchor PRD PRIV-07、SAFE-03-AC-04；review/security.md F8。评审结论〕
4. 原地换内容不改状态：内核决定不读内容（K0），所以 I6 成立。〔基线 3.10 I6〕参考模型里 I6 是天然成立的，没有真正测到。〔review/kernel-model.md 第 2 节“没有探索到的”〕
5. `labels` 现在就进格式：来源、标签这类字段晚加的话，旧日志就说不清了。〔history/answer_03599.md 第二节末尾。判断，无实证〕
6. `ToolStarted` 是 11 种事件之一（第 4 种）：有它没结果 = 结果不明，没有它 = 肯定没跑；内核要靠它分清。〔history/merged_checklist_and_rounds.md 第十九问；history/answer_03723.md 第八节末尾〕
7. `Ended` 去掉 `Fatal`：没有任何一条规则会产生它。〔review/overeng.md 第 2 条；review/kernel-read.md F14〕
8. `preserve_order` 会把键顺序改成插入序，同一份数据写出来的顺序会随特性合并变化。〔review/research-rust.md 2.11，源码 + 已核实；2.12，推断〕
9. 日志里当场就要记下、事后补不出的字段：`Thinking.provider` 和 `sig`、`Opaque`、`ToolCall.raw`、CallId 的写法。〔review/overeng.md “必须保留”第 5 条〕

## 5 后果

- 好的：旧日志一直能读（M4）；旧程序不会把新日志读错，只会拒绝打开。
- 坏的：
  - 新程序写出 `v = 2` 的日志后，回退到旧程序就打不开这些会话；Phase 3 的升级演练（第 23 步）要把这点算进去。
  - 每加一个变体都要同时改 spec、加 golden、改 `LOG_VERSION`。
  - Phase 3 之前的会话不能按标签擦（P3-D）。
- 对后面 phase：Phase 2 只加 `parent`；Phase 3 给 `Store` 加带默认实现的 `erase`，jsonl 不实现（P3-D）。
- 改掉的旧决定：
  - “日志只追加”改成“结构只追加”（3.11）。
  - `Ended{Fatal}`、`Budget{add}` 改掉（N47）；`Suspended{Wait}`、`Resumed{Signal}` 撤回（N39）；`Resumed.Approval.signer` 去掉（N58）。
  - `limits.max_tokens`、`limits.max_depth` 去掉；`parent` 推到 Phase 2（3.3、N47、P2-A）。
  - `ToolStarted.grant` 的 `Approval{of}` 改成不带 seq 的 `Approval`（3.3、T5）。
  - T2 的两句出错文字，参考模型原来自己选了中文，现在定成上面两句英文（3.8、T2）。

## 6 什么时候重新考虑

1. 要给已有枚举加变体（例如以后的提问工具要一种新的停，第 11 节）：`v` 改 2，补 golden，旧程序按 S6 拒绝。
2. Phase 3 的擦除要求连结构一起去掉（例如连调用了哪个工具都不能留）：原地换内容不够，重议候选 C。
3. 某个依赖必须打开 `preserve_order`：先评估键顺序对 golden 和重放的影响，再改本条。
4. Phase 3 第 23 步冻结 v1.0 之前（3.11“Phase 3 结束才冻结”）：复核本 ADR 的变体和字段清单。
