# 03 视图、截断、压缩切点、分波

结论：这四样都是内核包里的纯函数或纯规则，不读时钟、不做 IO。`view` 由日志算出发给模型的那串消息；`truncate` 把过长的工具输出留头留尾；压缩切点由 `evolve` 维护在 `State.cuts`；`wave` 决定一波同时开始哪些调用。向量和参考模型 `model/kernel_model.py` 优先于本文的文字。

## 视图 view {#view}

- 对应：Rust `src/view.rs` 的 `view(log: &[Event], upto: Seq) -> Vec<ViewEntry<'_>>`；模型 `view`；向量 `vectors/view.json`（55 条，运行器 `run_view_vectors`，直接调 `view`，不折叠状态）；golden 日志的 `view`（`run_golden`）。
- `log` 是按 seq 升序、中间不缺的一段事件：或者从 seq 1 起；或者是一段后缀，它的第一条的 seq 不大于 `k + 1`，`k` 是这段里 seq 不超过 `upto` 的最后一条 `Compacted` 的 `upto`（这条 `Compacted` 必须在这段里）。段里没有 seq 不超过 `upto` 的 `Compacted` 时，这段必须从 seq 1 起。两种给法算出的视图相同：`view` 只读 seq 大于 `k` 的事件和这条 `Compacted` 本身（VW1）。实现不许把下标当 seq 用（`log[i].seq` 不一定是 `i + 1`）。`view` 不检查这一条（它没有出错的出口）；给错是调用方的错。Phase 1、2 的运行时一直给从 seq 1 起的整段。
- 算出截到 `upto`（含）的视图。`ViewEntry` 只借用日志，不复制内容，不造句子。
- 运行器 `run_view_vectors` 另守一条（向量还是 55 条，不为它另加）：每条向量先用整段日志算一遍。`given` 里有 seq 不超过 `upto` 的 `Compacted` 时，再用后缀算一遍：后缀从 seq 等于 `k + 1` 的那条起（`k` 是最后一条这样的 `Compacted` 的 `upto`）。两遍都必须等于 `expect_view`。后缀那一遍出错时，报告里的路径以 `view（后缀从 seq <k+1> 起）` 开头；`given` 里没有 seq 等于 `k + 1` 的事件时报 `given 里没有 seq 为 <k+1> 的事件，取不出后缀`。`view.json` 里有 7 条向量走到后缀那一遍。这一条由运行器 `run_view_vectors` 守（有压缩的向量再用后缀算一遍），`P1-K11` 的 view 测试调它。
- 理由：参考模型的 `view` 本来就只读压缩边界之后的事件，放宽不改任何结果。趁 `view` 还没写就把约定定准，Phase 3 做长会话时内核不用动（`15-phase3.md#long-session`）。
- 视图里只有四种：`Summary`、`Inbound`、`Assistant`、`ToolResult`。写成 JSON 带 `type` 键（`#[serde(tag = "type")]`），例如 `{"type":"Summary","upto":3,"summary":[{"type":"Text","text":"sum"}]}`。

<!-- include: crates/agent-kernel/src/view.rs -->
```rust
//! 视图（3.8 的 VW1–VW8）：发给模型的那串消息，由日志算出。

use crate::prelude::*;

/// 视图里的一条（VW1–VW3、VW5）：只有摘要、用户一侧的消息、助手消息、工具结果四种。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(tag = "type")]
pub enum ViewEntry<'a> {
    /// 最近一次压缩的摘要，排在最前（VW1）。
    Summary {
        /// 摘要概括到哪条 seq。
        upto: Seq,
        /// 摘要内容。
        summary: &'a [Block],
    },
    /// 用户一侧的消息，带着 origin（VW2）。
    Inbound {
        /// 这条 `Inbound` 的 seq。
        seq: Seq,
        /// 是谁说的。
        origin: &'a Origin,
        /// 内容；`Ref`、`Gone` 原样留着，由运行时在发之前换（VW6）。
        content: &'a [Block],
    },
    /// 助手消息。
    Assistant {
        /// 这条 `AssistantMessage` 的 seq。
        seq: Seq,
        /// 内容。
        content: &'a [Block],
    },
    /// 工具结果：紧跟在它的助手消息后面，按调用顺序排（VW3）。
    ToolResult {
        /// 这条 `ToolResult` 的 seq。
        seq: Seq,
        /// 哪个调用。
        call: &'a CallId,
        /// 结果种类。
        status: ResultStatus,
        /// 结果内容。
        content: &'a [Block],
    },
}

/// 按 VW1–VW7 从日志算出截到 `upto`（含）的视图。桩：恒为空。
///
/// `log` 是按 seq 升序、中间不缺的一段事件：或者从 seq 1 起；或者是一段后缀，它的第一条的 seq 不大于 `k + 1`，
/// `k` 是这段里 seq 不超过 `upto` 的最后一条 `Compacted` 的 `upto`（这条 `Compacted` 必须在这段里）。
/// 段里没有 seq 不超过 `upto` 的 `Compacted` 时，这段必须从 seq 1 起。两种给法算出的视图相同：`view` 只读 seq 大于 `k`
/// 的事件和这条 `Compacted` 本身（VW1）。实现不许把下标当 seq 用（`log[i].seq` 不一定是 `i + 1`）。
/// `view` 不检查这一条（它没有出错的出口）；给错是调用方的错。Phase 1、2 的运行时一直给从 seq 1 起的整段。
pub fn view(log: &[Event], upto: Seq) -> Vec<ViewEntry<'_>> {
    let _ = (log, upto);
    Vec::new()
}
```

### 算法 {#view-algo}

1. `evs` = `log` 里 `seq <= upto` 的事件，保持顺序。
2. 找 `evs` 里最后一条 `Compacted`。有：`base` = 它的 `upto`，先放 `Summary{upto: base, summary: &它的 summary}`。没有：`base = 0`，不放 `Summary`。
3. `live` = `evs` 里 `seq > base` 且不是 `Compacted` 的事件，保持顺序。
4. `results`：对 `live` 里的每条 `ToolResult`，按调用编号记下第一条（同一个调用有两条时只认第一条）。
5. 定归属（VW4）：按顺序走 `live` 里的每条 `AssistantMessage`（记为 A）：
   1. `ids` = A 的 `content` 里 `ToolCall` 块的 `id`，按内容里的顺序。
   2. `lo = A.upto`（事件里的 `upto` 字段）。
   3. `hi`：`ids` 不空且每个都在 `results` 里 → 这些结果里最大的 seq；`ids` 不空但有的还没有结果 → 视图的 `upto`；`ids` 为空 → `A.seq`。
   4. `live` 里每条 `Inbound`（按 seq 升序），`lo < seq <= hi` 且还没有归属 → 归 A。先走到的 A（seq 小的）先认领。
6. 按顺序走 `live`，往视图里放：
   - `Inbound`，没有归属 → `Inbound{seq, origin: &origin, content: &content}`。
   - `Inbound`，有归属 → 这里不放（在它的 A 后面放）。
   - `AssistantMessage` A → 先放 `Assistant{seq, content: &content}`；再对 `ids` 里每个调用（内容里的顺序），在 `results` 里有结果的，放 `ToolResult{seq: 结果的 seq, call: &call, status, content: &结果的 content}`，没有结果的跳过；最后按 seq 升序放归 A 的 `Inbound`。
   - 别的事件（含 `ToolResult` 本身、`ToolStarted`、`Suspended`、`Resumed`、`Usage`、`Custom`、`SessionStarted`、`Ended`、`Unknown`）→ 不放。

容易错的地方：

- `ToolResult` 只出现在它的 A 下面，不在自己的位置上出现；调用不在 `live` 里任何一条 A 的调用里的结果，不出现。
- 结果按调用顺序排，不按完成顺序（VW3）。
- 区间的终点在“批没收尾”时取视图的 `upto`，和架构基线的写法（`end(A)` = 已有的最后一条结果，没有就是 `A.seq`）排出来的结果一样：A 之后、`upto` 之前只有 A 的结果和 `Inbound`，两种写法放的位置相同。照模型写。
- 不按 `Inbound` 的 `origin` 区别对待：注入的（`Extension`）和用户的一样排。
- 不用下标：用 `iter()`、`BTreeMap`、`.get()`。

### VW1 从最近一次压缩开始 {#vw1}

- 有 `Compacted`：视图第一项是 `Summary{upto, summary}`，`upto` 是那条 `Compacted` 的 `upto`；后面只放 seq 大于它的事件。`Compacted` 本身不进视图。
- 例（`vectors/view.json`，“事故：压缩后视图从摘要开始”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(无调用; upto=2)`、`4 Usage`、`5 Inbound`、`6 Usage`、`7 Compacted(upto=3)`，`upto = 7`。

```json
[{"type":"Summary","upto":3,"summary":[{"type":"Text","text":"sum"}]},{"type":"Inbound","seq":5,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]}]
```

- 另一例（`vectors/view.json`，“视图：VW1.summary + VW5.skip”）：`7 Compacted(upto=5)` 压掉了前面全部，`upto = 7` 的视图只有 `Summary(upto=5)` 一项。

### VW2 Inbound 带着 origin {#vw2}

- `Inbound` 是用户一侧的消息，原样带着 `origin`。怎么把“外部内容”“触发”标给模型看，由 Provider 层按固定写法做，视图不管。
- 例（`vectors/view.json`，“事故：注入的消息进视图”）：日志 `1 SessionStarted`、`2 Inbound(User)`、`3 Inbound(Extension)`，`upto = 3`。第 3 条事件是 `{"v":1,"seq":3,"at_ms":1700000000002,"body":{"type":"Inbound","origin":{"type":"Extension","name":"ext"},"content":[{"type":"Text","text":"inj"}],"labels":[]}}`。

```json
[{"type":"Inbound","seq":2,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]},{"type":"Inbound","seq":3,"origin":{"type":"Extension","name":"ext"},"content":[{"type":"Text","text":"inj"}]}]
```

### VW3 结果紧跟助手消息，按调用顺序 {#vw3}

- 每条带工具调用的助手消息后面，紧跟每个调用的结果，按调用在内容里的顺序，不按完成顺序。还没有结果的调用跳过（只在批没收尾时出现）。
- 例（`vectors/view.json`，“事故：两个调用的结果倒着回来，视图按调用顺序排”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0, c3_1; upto=2)`、`4 Usage`、`5 ToolStarted(c3_0)`、`6 ToolStarted(c3_1)`、`7 ToolResult(c3_1, Ok)`、`8 ToolResult(c3_0, Ok)`，`upto = 8` → `Inbound 2`、`Assistant 3`、`ToolResult(c3_0, seq 8)`、`ToolResult(c3_1, seq 7)`。
- 批没收尾的例（`vectors/view.json`，“视图：VW3.incomplete + VW5.skip + VW5.skip”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0; upto=2)`、`4 Usage`，`upto = 4` → `Inbound 2`、`Assistant 3`（`c3_0` 没有结果，跳过）。

### VW4 回答期间来的消息排在整块后面 {#vw4}

- 对每条助手消息 A：seq 落在 `(A.upto, 终点]` 里的 `Inbound`，按 seq 顺序排在 A 整块的后面。A 整块 = A 和它已有的全部结果（结果按 VW3 的调用顺序排，所以整块的最后一项不一定是 seq 最大的那条结果）。别的 `Inbound` 留在原位。终点怎么算见 `{#view-algo}` 第 5 步。
- 架构基线的例子（`docs/02-architecture.md` 第 3 节 3.8）：日志 `1 SessionStarted, 2 Inbound, 3 助手消息(调用 c0、c1；upto=2), 4 Usage, 5 Inbound, 6 ToolResult(c1), 7 ToolStarted(c0), 8 ToolResult(c0)`，`upto=8` → `Inbound 2，助手消息 3，c0 的结果（seq 8），c1 的结果（seq 6），Inbound 5`。
- 同样形状的向量（`vectors/view.json`，“视图：VW3.reorder + VW4.after_batch + VW5.skip + VW5.skip + VW5.skip”）：日志 `1 SessionStarted`、`2 Inbound`、`3 Inbound`、`4 AssistantMessage(c4_0, c4_1; upto=2)`、`5 Usage`、`6 ToolResult(c4_1, Denied)`、`7 ToolStarted(c4_0)`、`8 ToolResult(c4_0, Ok)`，`upto = 8`：

```json
[{"type":"Inbound","seq":2,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]},{"type":"Assistant","seq":4,"content":[{"type":"Text","text":"a"},{"type":"ToolCall","id":"c4_0","name":"t","args":{}},{"type":"ToolCall","id":"c4_1","name":"t","args":{}}]},{"type":"ToolResult","seq":8,"call":"c4_0","status":"Ok","content":[{"type":"Text","text":"r"}]},{"type":"ToolResult","seq":6,"call":"c4_1","status":"Denied","content":[{"type":"Text","text":"no"}]},{"type":"Inbound","seq":3,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]}]
```

- 没有调用的例（`vectors/view.json`，“事故：模型回答时来了新消息，新消息排在回答后面”）：日志 `1 SessionStarted`、`2 Inbound`、`3 Inbound`、`4 AssistantMessage(无调用; upto=2)`、`5 Usage`，`upto = 5` → `Inbound 2`、`Assistant 4`、`Inbound 3`。
- 工具在跑时来消息的例（`vectors/view.json`，“事故：工具在跑时来了新消息，新消息排在这批结果后面”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0; upto=2)`、`4 Usage`、`5 ToolStarted(c3_0)`、`6 Inbound`、`7 ToolResult(c3_0, Ok)`，`upto = 7` → `Inbound 2`、`Assistant 3`、`ToolResult(c3_0, seq 7)`、`Inbound 6`。
- 批没收尾的例（`vectors/view.json`，“视图：VW3.incomplete + VW4.after_batch + VW5.skip + VW5.skip”）：日志 `1 SessionStarted`、`2 Inbound`、`3 Inbound`、`4 AssistantMessage(c4_0; upto=2)`、`5 Usage`，`upto = 5` → `Inbound 2`、`Assistant 4`、`Inbound 3`。
- 内核只在一批结果都齐了之后才调模型，“一批还没完”的视图只在测试和界面里出现。

### VW5 其余事件不进视图 {#vw5}

- `ToolStarted`、`Suspended`、`Resumed`、`Usage`、`Custom`、`SessionStarted`、`Ended` 不进视图；不认识的事件（`Unknown`）也不进。`Compacted` 只以 `Summary` 的形式出现（VW1）。
- 例（`vectors/view.json`，“视图：VW5.skip”）：日志只有 `1 SessionStarted`，`upto = 1` → 视图是空数组 `[]`。

### VW6 Ref 和 Gone 原样留着 {#vw6}

- 视图里的 `Ref`、`Gone` 块原样留着，不换。运行时在发给模型之前换：`Ref` 换成内容或预览，`Gone` 按原因换成固定的占位话。
- 占位话，一共四句，逐字：

| `Gone.reason` | 占位话 |
|---|---|
| `Redacted` | `[content removed by a filter]` |
| `NotKept` | `[content was too large to keep]` |
| `Erased` | `[content erased at the user's request]` |
| `Withdrawn` | `[content withdrawn by its source]` |

- 非 `Ok` 的工具结果，运行时在同一层、在内容最前面另加一行固定的话（不落盘）：

| `status` | 加在最前面的一行 |
|---|---|
| `Ok` | 不加 |
| `Error` | 不加 |
| `Denied` | `[The call was not run: permission was denied.]` |
| `Skipped` | `[The call was not run: the run was stopped first.]` |
| `Unknown` | `[The call was started, but its outcome is unknown. It may or may not have taken effect. Check before retrying.]` |

- 这两张表是运行时的事；内核的 `view` 不加任何文字。
- 例（`vectors/view.json`，“VW6：用户消息里的 Gone 和 Ref 原样留着”）：日志 `1 SessionStarted`、`2 Inbound`，`Inbound` 的内容是一个 `Gone` 块和一个带预览的 `Ref` 块，`upto = 2`：

```json
[{"type":"Inbound","seq":2,"origin":{"type":"User"},"content":[{"type":"Gone","reason":"Erased"},{"type":"Ref","blob":{"hash":"abababababababababababababababababababababababababababababababab","len":70000,"media_type":"text/plain"},"preview":"first lines"}]}]
```

- 工具结果里的例（`vectors/view.json`，“VW6：工具结果里的 Ref 和四种 Gone 原样留着”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0; upto=2)`、`4 Usage`、`5 ToolStarted(c3_0)`、`6 ToolResult(c3_0, Ok)`，结果的内容是一个不带预览的 `Ref` 块和四种 `Gone` 块，`upto = 6`：

```json
[{"type":"Inbound","seq":2,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]},{"type":"Assistant","seq":3,"content":[{"type":"Text","text":"a"},{"type":"ToolCall","id":"c3_0","name":"t","args":{}}]},{"type":"ToolResult","seq":6,"call":"c3_0","status":"Ok","content":[{"type":"Ref","blob":{"hash":"abababababababababababababababababababababababababababababababab","len":70000,"media_type":"text/plain"}},{"type":"Gone","reason":"Redacted"},{"type":"Gone","reason":"NotKept"},{"type":"Gone","reason":"Erased"},{"type":"Gone","reason":"Withdrawn"}]}]
```

- 非 `Ok` 结果的例（`vectors/view.json`，“VW6：Denied、Unknown、Skipped 的结果，视图里只有日志里的内容，内核不加文字”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0, c3_1, c3_2; upto=2)`、`4 Usage`、`5 ToolResult(c3_0, Denied)`、`6 ToolStarted(c3_1)`、`7 ToolResult(c3_2, Skipped)`、`8 Suspended(Interrupted{Cancelled})`、`9 ToolResult(c3_1, Unknown)`、`10 Resumed(Continue)`，`upto = 10`。三条结果的内容和日志里的一样，上面第二张表的那几行字不在视图里：

```json
[{"type":"Inbound","seq":2,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]},{"type":"Assistant","seq":3,"content":[{"type":"Text","text":"a"},{"type":"ToolCall","id":"c3_0","name":"t","args":{}},{"type":"ToolCall","id":"c3_1","name":"t","args":{}},{"type":"ToolCall","id":"c3_2","name":"t","args":{}}]},{"type":"ToolResult","seq":5,"call":"c3_0","status":"Denied","content":[{"type":"Text","text":"no"}]},{"type":"ToolResult","seq":9,"call":"c3_1","status":"Unknown","content":[]},{"type":"ToolResult","seq":7,"call":"c3_2","status":"Skipped","content":[]}]
```

### VW7 视图只增 {#vw7}

- 每次调模型发出去的视图，等于上一次发出去的视图加上中间新增的内容（压缩那一次除外）。这是 `view` 加上内核规则合起来的性质（I7），由 `tests/sim.rs` 查。`view.json` 里有照这条生成的向量：同一份日志，每次调模型的 `upto` 各一条；生成时已经查过前一条的视图是后一条的前缀，运行器照常逐条比。
- 例（`vectors/view.json`，“VW7：视图只增：第 1 次调模型（upto=2）”“VW7：视图只增：第 2 次调模型（upto=7）”“VW7：视图只增：第 3 次调模型（upto=10）”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0; upto=2)`、`4 Usage`、`5 ToolStarted(c3_0)`、`6 Inbound`、`7 ToolResult(c3_0, Ok)`、`8 AssistantMessage(无调用; upto=7)`、`9 Usage`、`10 Inbound`。`view(log, 2)` = `[Inbound 2]`；`view(log, 7)` = `[Inbound 2, Assistant 3, ToolResult(c3_0, seq 7), Inbound 6]`；`view(log, 10)` 在后面再加 `Assistant 8`、`Inbound 10`。每一个都是后一个的前缀。`upto = 10` 的视图：

```json
[{"type":"Inbound","seq":2,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]},{"type":"Assistant","seq":3,"content":[{"type":"Text","text":"a"},{"type":"ToolCall","id":"c3_0","name":"t","args":{}}]},{"type":"ToolResult","seq":7,"call":"c3_0","status":"Ok","content":[{"type":"Text","text":"r"}]},{"type":"Inbound","seq":6,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]},{"type":"Assistant","seq":8,"content":[{"type":"Text","text":"a"}]},{"type":"Inbound","seq":10,"origin":{"type":"User"},"content":[{"type":"Text","text":"u"}]}]
```

- 压缩那一次的例（`vectors/view.json`，“VW7 的例外：压缩那一次：第 1 次调模型（upto=2）”“VW7 的例外：压缩那一次：第 2 次调模型（upto=7）”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(无调用; upto=2)`、`4 Usage`、`5 Inbound`、`6 Usage`、`7 Compacted(upto=3)`。`view(log, 2)` = `[Inbound 2]`；`view(log, 7)` = `[Summary(upto=3), Inbound 5]`，不以前者开头。

### VW8 改过的参数 {#vw8}

- 批准时改过的参数（`Approve{edited_args}`）不改 `ToolCall` 块。
- 运行时给一个改过参数的调用造 `ToolDone` 时，在落盘前加一句，逐字：`[The approver changed the arguments to: <json>]`。`<json>` 是 `serde_json::to_string` 的紧凑写法，每一层键按字典序，非 ASCII 原样。三种结果都加：
  - `Ok`、`Error`：在 `content` 最前面加一个 `Text` 块。
  - `Unknown{note}`：加在 `note` 最前面，后面跟一个换行再接原来的说明；原来的说明是空的，就只有这一句。
- 内核自己造的结果（`Denied`、`Skipped`、`Unknown`，以及 `Invalid` 变成的 `Error`）不加：内核的状态里不放参数，造不出这一句。
- 已知的缺口（照架构基线，不另补规则）：立刻停、结束、崩溃恢复落下的 `Unknown`，以及改完参数后被闸门判成不合法或拒绝的调用，模型看不到“参数被改过”；这几种情况下一步都有人在场，重试也还要过闸门，只是少一句说明，不是安全问题。
- 内核这边：`view` 照常放结果的内容，那句话就在内容里。T7 原样落 `note`。
- 例（`vectors/t07_tool_done.json`，“事故：批准时改了参数，工具回说明为空的 Unknown（note 只有那句话）”）：输入 `ToolDone{call: "c3_0", outcome: Unknown{note: "[The approver changed the arguments to: {\"x\":1}]"}}`，落的结果是 `{"type":"ToolResult","call":"c3_0","status":"Unknown","content":[{"type":"Text","text":"[The approver changed the arguments to: {\"x\":1}]"}],"labels":[]}`。
- 视图这边的例（`vectors/view.json`，“VW8：批准时改了参数，工具回 Ok，那句话是结果内容的第一个 Text 块”和“VW8：批准时改了参数，工具回 Unknown，那句话在说明最前面，换行后接原来的说明”）：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0; upto=2)`、`4 Usage`、`5 Suspended(Approval)`、`6 Resumed(Approval)`（改了参数）、`7 ToolStarted(c3_0)`、`8 ToolResult(c3_0)`，`upto = 8`。视图里这条结果分别是 `{"type":"ToolResult","seq":8,"call":"c3_0","status":"Ok","content":[{"type":"Text","text":"[The approver changed the arguments to: {\"x\":1}]"},{"type":"Text","text":"r"}]}` 和 `{"type":"ToolResult","seq":8,"call":"c3_0","status":"Unknown","content":[{"type":"Text","text":"[The approver changed the arguments to: {\"x\":1}]\nlost"}]}`。

## 截断 truncate {#truncate}

- 对应：Rust `src/truncate.rs` 的 `truncate(text: &str, limits: &TruncateLimits, mode: TruncateMode) -> Truncated`；模型 `truncate`（`decide`、`evolve` 不读内容，截断只有这一个函数）；向量 `vectors/truncate.json`（54 条，运行器 `run_truncate_vectors`，直接调 `truncate`）。
- 谁调：运行时的 `ingest.rs`，在落盘前对工具输出调用；截过的，全文存成内容块，日志里放“截断后的文字 + 指向全文的 `Ref`”。summary 压缩器也调它（`agent_runtime::truncate`，是这个函数的重新导出）：发给压缩模型的那份消息里，工具结果的文字也用它截短，上限写死 100 行、4096 字节，日志和视图不动（`10-std-extensions.md#compact-summary` 第 4 步）。
- 上限来自配置 `[limits]`：`tool_output_max_lines`（默认 `2000`）→ `TruncateLimits.max_lines`；`tool_output_max_bytes`（默认 `51200`）→ `TruncateLimits.max_bytes`。按默认值，头留最多 1000 行、25600 字节，尾留最多 1000 行、25600 字节。
- `TruncateMode` 只有 `HeadTail` 一种。

<!-- include: crates/agent-kernel/src/truncate.rs -->
```rust
//! 截断（3.9）：纯函数，截断方式是封闭集合。由运行时的 ingest.rs 在落盘前调用；decide、evolve 不读内容。

use crate::prelude::*;

/// 截断的上限（3.9）：行数和字节数，哪个先到按哪个截。上限可配。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct TruncateLimits {
    /// 最多留几行。
    pub max_lines: u32,
    /// 最多留几个字节。
    pub max_bytes: u64,
}

/// 截断方式（3.9）：封闭集合。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum TruncateMode {
    /// 留头留尾，中间放一句固定的说明（3.9）。
    HeadTail,
}

/// 截断的结果。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Truncated {
    /// 截断后的文字；没截就是原文。
    pub text: String,
    /// 是否截过；截过时运行时把全文存成内容块，日志里放“截断后的文字 + 指向全文的 Ref”。
    pub truncated: bool,
}

/// 按上限和方式截断一段文字（3.9）。桩：原文照抄，`truncated = false`。
pub fn truncate(text: &str, limits: &TruncateLimits, mode: TruncateMode) -> Truncated {
    let _ = (limits, mode);
    Truncated {
        text: String::from(text),
        truncated: false,
    }
}
```

### 截断的步骤 {#truncate-steps}

1. `total_bytes = text.len()`（UTF-8 字节数）。`lines` = `text.split_inclusive('\n')`：每行带着自己的 `\n`，最后一行可以没有。`total_lines = lines` 的个数；空字符串是 0 行。
2. `total_lines <= max_lines` 且 `total_bytes <= max_bytes` → 不截：`Truncated{text: 原文, truncated: false}`。
3. 预算：`head_lines = max_lines / 2`，`tail_lines = max_lines - head_lines`，`head_bytes = max_bytes / 2`，`tail_bytes = max_bytes - head_bytes`（整数除法，向下取整）。
4. 头：从第一行起取整行，同时满足“已取行数 < `head_lines`”和“已取字节数 + 这一行的字节数 <= `head_bytes`”才取，取不了就停。取了 `h` 行，`used = h`。
   - `h == 0` 且 `head_lines > 0`：头 = 第一行在 `head_bytes` 以内、落在字符边界上的最长前缀（可以是空的），`used = 1`。
5. 尾：从最后一行往前取整行，同时满足“已取行数 < `tail_lines`”“`used` + 已取行数 < `total_lines`”“已取字节数 + 这一行的字节数 <= `tail_bytes`”才取，取不了就停。取了 `t` 行，按原来的先后接起来。
   - `t == 0` 且 `tail_lines > 0`：尾 = 最后一行在 `tail_bytes` 以内、从字符边界开始的最长后缀（可以是空的）。
6. `omitted = total_bytes - 头的字节数 - 尾的字节数`。
7. 标记，逐字：`[output truncated: <omitted> of <total_bytes> bytes omitted]`，两个数都是十进制。
8. 结果 = 头 + （头不空且不以 `\n` 结尾时加一个 `\n`）+ 标记 + （尾不空时加一个 `\n`）+ 尾；`truncated: true`。

规矩：

- 标记和补的换行不算进上限。
- 只在字符边界上切，结果永远是合法的 UTF-8：前缀用 `str::is_char_boundary` 从 `head_bytes` 往回找，后缀从 `len - tail_bytes` 往前找。
- `max_lines`（`u32`）、`max_bytes`（`u64`）转 `usize` 用 `usize::try_from(x).unwrap_or(usize::MAX)`，不用 `as`。
- 不用下标和切片语法（`clippy::indexing_slicing`）：取前缀、后缀用 `str::get(..n)`、`str::get(n..)`，配合 `is_char_boundary`；`get` 返回 `None` 时当空串。
- `mode` 用 `match mode { TruncateMode::HeadTail => 上面的步骤 }` 写全，不用 `_ =>`。

### 截断的例子 {#truncate-examples}

例子由 `model/gen_vectors.py` 用参考模型的 `truncate` 生成，就是 `vectors/truncate.json`（54 条），别手改。名字以“例”开头的 15 条是原来的例子；以“边界”“多字节”“CRLF”开头的是边界：每个上限正好、少一、多一，多字节字符里的每个切点，CRLF，没有换行，空串。每条是 `{name, text, limits, mode, expect}`：`limits` 是 `TruncateLimits` 的两个字段，`mode` 是 `TruncateMode`，`expect` 是 `Truncated` 的两个字段。

<!-- include: crates/agent-kernel/tests/data/vectors/truncate.json -->
```json
{
 "generated_by": "model/gen_vectors.py（参考模型 model/kernel_model.py）",
 "model_fn": "truncate",
 "rust_file": "src/truncate.rs",
 "vectors": [
  {
   "name": "例 1：没超不截",
   "text": "a\nb\nc\n",
   "limits": {
    "max_lines": 10,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\nb\nc\n",
    "truncated": false
   }
  },
  {
   "name": "例 2：行数正好到上限，最后一行没有换行，不截",
   "text": "a\nb\nc\nd",
   "limits": {
    "max_lines": 4,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\nb\nc\nd",
    "truncated": false
   }
  },
  {
   "name": "例 3：空串不截",
   "text": "",
   "limits": {
    "max_lines": 0,
    "max_bytes": 0
   },
   "mode": "HeadTail",
   "expect": {
    "text": "",
    "truncated": false
   }
  },
  {
   "name": "例 4：行数超，按行留头留尾",
   "text": "a\nb\nc\nd\ne\n",
   "limits": {
    "max_lines": 2,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 6 of 10 bytes omitted]\ne\n",
    "truncated": true
   }
  },
  {
   "name": "例 5：奇数行上限，尾多留一行",
   "text": "a\nb\nc\nd\ne\n",
   "limits": {
    "max_lines": 3,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 4 of 10 bytes omitted]\nd\ne\n",
    "truncated": true
   }
  },
  {
   "name": "例 6：单行超字节，切前缀后缀",
   "text": "abcdefghij",
   "limits": {
    "max_lines": 10,
    "max_bytes": 4
   },
   "mode": "HeadTail",
   "expect": {
    "text": "ab\n[output truncated: 6 of 10 bytes omitted]\nij",
    "truncated": true
   }
  },
  {
   "name": "例 7：多字节字符只在边界上切",
   "text": "ééééé",
   "limits": {
    "max_lines": 10,
    "max_bytes": 5
   },
   "mode": "HeadTail",
   "expect": {
    "text": "é\n[output truncated: 6 of 10 bytes omitted]\né",
    "truncated": true
   }
  },
  {
   "name": "例 8：后缀从字符边界开始",
   "text": "héllo wörld",
   "limits": {
    "max_lines": 10,
    "max_bytes": 7
   },
   "mode": "HeadTail",
   "expect": {
    "text": "hé\n[output truncated: 7 of 13 bytes omitted]\nrld",
    "truncated": true
   }
  },
  {
   "name": "例 9：最后一行没有换行",
   "text": "line1\nline2\nline3\nline4",
   "limits": {
    "max_lines": 4,
    "max_bytes": 12
   },
   "mode": "HeadTail",
   "expect": {
    "text": "line1\n[output truncated: 12 of 23 bytes omitted]\nline4",
    "truncated": true
   }
  },
  {
   "name": "例 10：字节先到",
   "text": "12345\n12345\n12345\n12345\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 13
   },
   "mode": "HeadTail",
   "expect": {
    "text": "12345\n[output truncated: 12 of 24 bytes omitted]\n12345\n",
    "truncated": true
   }
  },
  {
   "name": "例 11：第一行比头的字节预算长，头取前缀，尾取整行",
   "text": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\nshort\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 20
   },
   "mode": "HeadTail",
   "expect": {
    "text": "xxxxxxxxxx\n[output truncated: 21 of 37 bytes omitted]\nshort\n",
    "truncated": true
   }
  },
  {
   "name": "例 12：头一行太长取前缀，尾取整行",
   "text": "aaaaaaaaaa\nb\n",
   "limits": {
    "max_lines": 4,
    "max_bytes": 12
   },
   "mode": "HeadTail",
   "expect": {
    "text": "aaaaaa\n[output truncated: 5 of 13 bytes omitted]\nb\n",
    "truncated": true
   }
  },
  {
   "name": "例 13：行数上限为 0，只剩标记",
   "text": "abc",
   "limits": {
    "max_lines": 0,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "[output truncated: 3 of 3 bytes omitted]",
    "truncated": true
   }
  },
  {
   "name": "例 14：字节上限为 0，只剩标记",
   "text": "abc\ndef\n",
   "limits": {
    "max_lines": 2,
    "max_bytes": 0
   },
   "mode": "HeadTail",
   "expect": {
    "text": "[output truncated: 8 of 8 bytes omitted]",
    "truncated": true
   }
  },
  {
   "name": "例 15：默认上限，3000 行留头 1000 行、尾 1000 行",
   "text": "a\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\n",
   "limits": {
    "max_lines": 2000,
    "max_bytes": 51200
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\n[output truncated: 2000 of 6000 bytes omitted]\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\na\n",
    "truncated": true
   }
  },
  {
   "name": "边界：行数正好等于上限，不截",
   "text": "a\nb\nc\n",
   "limits": {
    "max_lines": 3,
    "max_bytes": 1000
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\nb\nc\n",
    "truncated": false
   }
  },
  {
   "name": "边界：行数比上限少一，不截",
   "text": "a\nb\n",
   "limits": {
    "max_lines": 3,
    "max_bytes": 1000
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\nb\n",
    "truncated": false
   }
  },
  {
   "name": "边界：行数比上限多一",
   "text": "a\nb\nc\nd\n",
   "limits": {
    "max_lines": 3,
    "max_bytes": 1000
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 2 of 8 bytes omitted]\nc\nd\n",
    "truncated": true
   }
  },
  {
   "name": "边界：行数比上限多一，最后一行没有换行",
   "text": "a\nb\nc\nd",
   "limits": {
    "max_lines": 3,
    "max_bytes": 1000
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 2 of 7 bytes omitted]\nc\nd",
    "truncated": true
   }
  },
  {
   "name": "边界：末尾有换行，行数超",
   "text": "a\nb\nc\n",
   "limits": {
    "max_lines": 2,
    "max_bytes": 1000
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 2 of 6 bytes omitted]\nc\n",
    "truncated": true
   }
  },
  {
   "name": "边界：末尾没有换行，行数超",
   "text": "a\nb\nc",
   "limits": {
    "max_lines": 2,
    "max_bytes": 1000
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 2 of 5 bytes omitted]\nc",
    "truncated": true
   }
  },
  {
   "name": "边界：只有换行的空行",
   "text": "\n\n\n",
   "limits": {
    "max_lines": 2,
    "max_bytes": 1000
   },
   "mode": "HeadTail",
   "expect": {
    "text": "\n[output truncated: 1 of 3 bytes omitted]\n\n",
    "truncated": true
   }
  },
  {
   "name": "边界：只有一个换行，行数上限为 0",
   "text": "\n",
   "limits": {
    "max_lines": 0,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "[output truncated: 1 of 1 bytes omitted]",
    "truncated": true
   }
  },
  {
   "name": "边界：行数上限为 1，只留尾一行",
   "text": "a\nb\n",
   "limits": {
    "max_lines": 1,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "[output truncated: 2 of 4 bytes omitted]\nb\n",
    "truncated": true
   }
  },
  {
   "name": "边界：字节数正好等于上限，不截",
   "text": "abcdefghij",
   "limits": {
    "max_lines": 100,
    "max_bytes": 10
   },
   "mode": "HeadTail",
   "expect": {
    "text": "abcdefghij",
    "truncated": false
   }
  },
  {
   "name": "边界：字节数比上限少一，不截",
   "text": "abcdefghi",
   "limits": {
    "max_lines": 100,
    "max_bytes": 10
   },
   "mode": "HeadTail",
   "expect": {
    "text": "abcdefghi",
    "truncated": false
   }
  },
  {
   "name": "边界：字节数比上限多一",
   "text": "abcdefghijk",
   "limits": {
    "max_lines": 100,
    "max_bytes": 10
   },
   "mode": "HeadTail",
   "expect": {
    "text": "abcde\n[output truncated: 1 of 11 bytes omitted]\nghijk",
    "truncated": true
   }
  },
  {
   "name": "边界：字节上限是奇数，尾多留一个字节",
   "text": "abcdefghij",
   "limits": {
    "max_lines": 100,
    "max_bytes": 5
   },
   "mode": "HeadTail",
   "expect": {
    "text": "ab\n[output truncated: 5 of 10 bytes omitted]\nhij",
    "truncated": true
   }
  },
  {
   "name": "边界：多行，字节数比上限多一，头的一行比头的预算多一取前缀，尾的一行正好等于尾的预算",
   "text": "12345\n12345\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 11
   },
   "mode": "HeadTail",
   "expect": {
    "text": "12345\n[output truncated: 1 of 12 bytes omitted]\n12345\n",
    "truncated": true
   }
  },
  {
   "name": "边界：尾的一行比尾的预算多一，取后缀",
   "text": "12345\n12345\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 10
   },
   "mode": "HeadTail",
   "expect": {
    "text": "12345\n[output truncated: 2 of 12 bytes omitted]\n2345\n",
    "truncated": true
   }
  },
  {
   "name": "边界：两个上限都正好，不截",
   "text": "a\nb\n",
   "limits": {
    "max_lines": 2,
    "max_bytes": 4
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\nb\n",
    "truncated": false
   }
  },
  {
   "name": "边界：两个上限都超",
   "text": "a\nb\nc\n",
   "limits": {
    "max_lines": 2,
    "max_bytes": 5
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 2 of 6 bytes omitted]\nc\n",
    "truncated": true
   }
  },
  {
   "name": "边界：中间一行比整个字节预算还长",
   "text": "a\nxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\nb\n",
   "limits": {
    "max_lines": 10,
    "max_bytes": 10
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 51 of 55 bytes omitted]\nb\n",
    "truncated": true
   }
  },
  {
   "name": "边界：最后一行比尾的预算长、没有换行，尾取后缀",
   "text": "short\nyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy",
   "limits": {
    "max_lines": 100,
    "max_bytes": 20
   },
   "mode": "HeadTail",
   "expect": {
    "text": "short\n[output truncated: 20 of 36 bytes omitted]\nyyyyyyyyyy",
    "truncated": true
   }
  },
  {
   "name": "边界：行数上限为 1 的单行，只有尾的字节预算有用",
   "text": "abcdefghij",
   "limits": {
    "max_lines": 1,
    "max_bytes": 4
   },
   "mode": "HeadTail",
   "expect": {
    "text": "[output truncated: 8 of 10 bytes omitted]\nij",
    "truncated": true
   }
  },
  {
   "name": "边界：空串，上限不为 0，不截",
   "text": "",
   "limits": {
    "max_lines": 10,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "",
    "truncated": false
   }
  },
  {
   "name": "边界：非空，两个上限都是 0，只剩标记",
   "text": "x",
   "limits": {
    "max_lines": 0,
    "max_bytes": 0
   },
   "mode": "HeadTail",
   "expect": {
    "text": "[output truncated: 1 of 1 bytes omitted]",
    "truncated": true
   }
  },
  {
   "name": "多字节：2 字节的字符，切点落在字符里第 0 个字节",
   "text": "éééé",
   "limits": {
    "max_lines": 10,
    "max_bytes": 4
   },
   "mode": "HeadTail",
   "expect": {
    "text": "é\n[output truncated: 4 of 8 bytes omitted]\né",
    "truncated": true
   }
  },
  {
   "name": "多字节：2 字节的字符，切点落在字符里第 1 个字节",
   "text": "éééé",
   "limits": {
    "max_lines": 10,
    "max_bytes": 6
   },
   "mode": "HeadTail",
   "expect": {
    "text": "é\n[output truncated: 4 of 8 bytes omitted]\né",
    "truncated": true
   }
  },
  {
   "name": "多字节：3 字节的字符，切点落在字符里第 0 个字节",
   "text": "中中中中",
   "limits": {
    "max_lines": 10,
    "max_bytes": 6
   },
   "mode": "HeadTail",
   "expect": {
    "text": "中\n[output truncated: 6 of 12 bytes omitted]\n中",
    "truncated": true
   }
  },
  {
   "name": "多字节：3 字节的字符，切点落在字符里第 1 个字节",
   "text": "中中中中",
   "limits": {
    "max_lines": 10,
    "max_bytes": 8
   },
   "mode": "HeadTail",
   "expect": {
    "text": "中\n[output truncated: 6 of 12 bytes omitted]\n中",
    "truncated": true
   }
  },
  {
   "name": "多字节：3 字节的字符，切点落在字符里第 2 个字节",
   "text": "中中中中",
   "limits": {
    "max_lines": 10,
    "max_bytes": 10
   },
   "mode": "HeadTail",
   "expect": {
    "text": "中\n[output truncated: 6 of 12 bytes omitted]\n中",
    "truncated": true
   }
  },
  {
   "name": "多字节：4 字节的字符，切点落在字符里第 0 个字节",
   "text": "😀😀😀😀",
   "limits": {
    "max_lines": 10,
    "max_bytes": 8
   },
   "mode": "HeadTail",
   "expect": {
    "text": "😀\n[output truncated: 8 of 16 bytes omitted]\n😀",
    "truncated": true
   }
  },
  {
   "name": "多字节：4 字节的字符，切点落在字符里第 1 个字节",
   "text": "😀😀😀😀",
   "limits": {
    "max_lines": 10,
    "max_bytes": 10
   },
   "mode": "HeadTail",
   "expect": {
    "text": "😀\n[output truncated: 8 of 16 bytes omitted]\n😀",
    "truncated": true
   }
  },
  {
   "name": "多字节：4 字节的字符，切点落在字符里第 2 个字节",
   "text": "😀😀😀😀",
   "limits": {
    "max_lines": 10,
    "max_bytes": 12
   },
   "mode": "HeadTail",
   "expect": {
    "text": "😀\n[output truncated: 8 of 16 bytes omitted]\n😀",
    "truncated": true
   }
  },
  {
   "name": "多字节：4 字节的字符，切点落在字符里第 3 个字节",
   "text": "😀😀😀😀",
   "limits": {
    "max_lines": 10,
    "max_bytes": 14
   },
   "mode": "HeadTail",
   "expect": {
    "text": "😀\n[output truncated: 8 of 16 bytes omitted]\n😀",
    "truncated": true
   }
  },
  {
   "name": "多字节：按行取时数字节不数字符",
   "text": "中\n中\n中\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 8
   },
   "mode": "HeadTail",
   "expect": {
    "text": "中\n[output truncated: 4 of 12 bytes omitted]\n中\n",
    "truncated": true
   }
  },
  {
   "name": "多字节：头的一行差一个字节，取前缀落在字符边界上",
   "text": "中\n中\n中\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 7
   },
   "mode": "HeadTail",
   "expect": {
    "text": "中\n[output truncated: 5 of 12 bytes omitted]\n中\n",
    "truncated": true
   }
  },
  {
   "name": "多字节：第一行太长，前缀退到字符边界",
   "text": "中中中\nab\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 8
   },
   "mode": "HeadTail",
   "expect": {
    "text": "中\n[output truncated: 7 of 13 bytes omitted]\nab\n",
    "truncated": true
   }
  },
  {
   "name": "多字节：最后一行太长，后缀进到字符边界",
   "text": "ab\n中中中",
   "limits": {
    "max_lines": 100,
    "max_bytes": 8
   },
   "mode": "HeadTail",
   "expect": {
    "text": "ab\n[output truncated: 6 of 12 bytes omitted]\n中",
    "truncated": true
   }
  },
  {
   "name": "CRLF：按行留头留尾，\\r 留在行里",
   "text": "a\r\nb\r\nc\r\n",
   "limits": {
    "max_lines": 2,
    "max_bytes": 100
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\r\n[output truncated: 3 of 9 bytes omitted]\nc\r\n",
    "truncated": true
   }
  },
  {
   "name": "CRLF：头的前缀切在 \\r 和 \\n 之间",
   "text": "abc\r\ndef\r\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 8
   },
   "mode": "HeadTail",
   "expect": {
    "text": "abc\r\n[output truncated: 2 of 10 bytes omitted]\nef\r\n",
    "truncated": true
   }
  },
  {
   "name": "CRLF：尾的后缀从 \\n 开始",
   "text": "abc\r\ndef\r\n",
   "limits": {
    "max_lines": 100,
    "max_bytes": 2
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\n[output truncated: 8 of 10 bytes omitted]\n\n",
    "truncated": true
   }
  },
  {
   "name": "CRLF：单独的 \\r 不算换行",
   "text": "a\rb\rc",
   "limits": {
    "max_lines": 100,
    "max_bytes": 4
   },
   "mode": "HeadTail",
   "expect": {
    "text": "a\r\n[output truncated: 1 of 5 bytes omitted]\n\rc",
    "truncated": true
   }
  }
 ]
}
```

## 压缩切点 cuts {#cuts}

结论：合法切点是“压掉它以及它之前的全部、视图仍然完整”的那些 seq。`evolve` 把它们按升序记在 `State.cuts`；`Prepare` 带着 `cuts` 发给运行时，压缩器只能从里面挑一个；T2 收到的压缩结果 `upto` 不在 `cuts` 里就落 `Suspended{Interrupted{Failed{Prepare}}}`，消息逐字是 `compaction cut <upto> is not a legal cut`。

- 对应：Rust `src/evolve.rs`（加切点、删切点）、`src/decide/prepared.rs`（T2 查切点）；模型 `evolve`、`t2_prepared`；向量 `vectors/evolve.json`、`vectors/t02_prepared.json`。

合法切点只有两种：

1. 一条没有工具调用的 `AssistantMessage`，而且它落下时 `last_inbound <= 它的 upto`（它之前的消息模型都看过了）。切点 = 这条助手消息的 seq。
2. 让一批工具调用收尾的那条 `ToolResult`（落下后批里全是 `Done`），而且这时 `last_inbound <= last_upto`。切点 = 这条结果的 seq。

`cuts` 怎么变（都在 `evolve` 里）：

1. `AssistantMessage` 没有 `ToolCall` 块且 `last_inbound <= upto` → 把这条的 seq 加到 `cuts` 末尾。不看阶段（暂停时迟到的回答也加）。
2. `ToolResult` 让批收尾且 `last_inbound <= last_upto` → 把这条的 seq 加到 `cuts` 末尾。
3. `Compacted{upto}` → `cuts` 只留大于 `upto` 的；`compacted_upto = upto`。
4. 别的事件不动 `cuts`。

例子（`vectors/evolve.json`，看 `expect_state.cuts`）：

| 向量名 | 日志 | `cuts` |
|---|---|---|
| `E.AM + E.AM.cut + E.AM.resting` | `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(无调用; upto=2)` | `[3]` |
| `E.AM + E.AM.resting` | `1 SessionStarted`、`2 Inbound`、`3 Inbound`、`4 AssistantMessage(无调用; upto=2)` | `[]`（`Inbound 3` 模型还没看过） |
| `E.AM + E.AM.cut + E.AM.stopped` | `1 SessionStarted`、`2 Inbound`、`3 Suspended`、`4 AssistantMessage(无调用; upto=2)` | `[4]` |
| `E.ToolResult + E.ToolResult.close + E.ToolResult.cut + E.ToolResult.model` | `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0; upto=2)`、`4 Usage`、`5 ToolResult(c3_0)` | `[5]` |
| `E.ToolResult + E.ToolResult.close + E.ToolResult.model` | `1 SessionStarted`、`2 Inbound`、`3 Inbound`、`4 AssistantMessage(c4_0; upto=2)`、`5 Usage`、`6 ToolResult(c4_0)` | `[]`（`Inbound 3` 模型还没看过） |
| `E.Compacted` | `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(无调用; upto=2)`、`4 Usage`、`5 Inbound`、`6 Usage`、`7 Compacted(upto=3)` | `[]`（切点 3 被压掉），`compacted_upto = 3` |
| `E.Suspended.Budget` | `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0; upto=2)`、`4 Usage`、`5 ToolStarted`、`6 Usage`、`7 ToolResult(c3_0)`、`8 Suspended` | `[7]` |

- 为什么是这两种：压掉的部分不会留下半批结果（VW3、I9），也不会把模型还没看过的 `Inbound` 压进摘要。
- T2 查的是草稿状态的 `cuts`（落 `Compacted` 之前）。查过之后落 `Compacted`，`cuts` 里不大于它的切点随之删掉。
- 只凭日志算切点的写法（不看 `State`，`tests/sim.rs` 查 I11 用）在 `02-kernel-rules.md` 的 `{#sim}`。

## 分波 wave {#wave}

- 对应：Rust `src/wave.rs` 的 `wave(calls: &[Concurrency]) -> usize` 和 `conflicts(a: &Concurrency, b: &Concurrency) -> bool`；模型 `wave`、`conflicts`；只有 T5 调 `wave`；没有单独的向量文件，由 `vectors/t05_gated.json` 里开始调用的 10 条向量和 `tests/wave.rs` 守着。

<!-- include: crates/agent-kernel/src/wave.rs -->
```rust
//! 分波（W）：决定这一波同时开始哪些调用。

use crate::prelude::*;

/// W：按模型给的顺序，从放行的调用里从头取尽量长的一段互不冲突的作为一波，返回这一段的长度。桩：恒为 0。
pub fn wave(calls: &[Concurrency]) -> usize {
    let _ = calls;
    0
}

/// W 的冲突规则：`Exclusive` 和谁都冲突；两个 `Keyed` 键相同才冲突；`Shared` 和谁都不冲突。桩：恒为 false。
pub fn conflicts(a: &Concurrency, b: &Concurrency) -> bool {
    let _ = (a, b);
    false
}
```

冲突规则 `conflicts(a, b)`：

1. `a` 或 `b` 是 `Exclusive` → `true`。
2. 两个都是 `Keyed{key}` → 两个 `key` 相等才 `true`。
3. 其余 → `false`。

| `a` \ `b` | `Shared` | `Keyed{key:"a"}` | `Keyed{key:"b"}` | `Exclusive` |
|---|---|---|---|---|
| `Shared` | `false` | `false` | `false` | `true` |
| `Keyed{key:"a"}` | `false` | `true` | `false` | `true` |
| `Keyed{key:"b"}` | `false` | `false` | `true` | `true` |
| `Exclusive` | `true` | `true` | `true` | `true` |

`wave(calls)`：从第 0 个起往后看，第 i 个和它前面任何一个冲突就停，返回停之前的个数；都不冲突返回 `calls.len()`。

| `calls` | `wave` |
|---|---|
| `[]` | `0` |
| `[Shared]` | `1` |
| `[Exclusive]` | `1` |
| `[Shared, Shared, Exclusive]` | `2` |
| `[Shared, Exclusive, Shared]` | `1` |
| `[Exclusive, Shared]` | `1` |
| `[Exclusive, Exclusive]` | `1` |
| `[Keyed{key:"a"}, Keyed{key:"a"}]` | `1` |
| `[Keyed{key:"a"}, Keyed{key:"b"}]` | `2` |
| `[Shared, Keyed{key:"a"}, Shared, Keyed{key:"a"}]` | `3` |

- 非空时至少是 1。
- 只取开头一段：后面的调用就算和前面不冲突，也等下一波（例：`[Shared, Exclusive, Shared]` 只开第一个）。
- 剩下的调用保持 `Pending`；这一波都有结果后，K4 再发 `Gate`，重新过闸门、重新分波。
- Phase 1 的工具只报 `Shared` 和 `Exclusive`。
