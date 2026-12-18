# ADR-0019 截断函数放在内核包；内容入口的顺序（遮盖 → 截断 → 内容块）

## 1 状态

- 已定，2026-12-10。
- 生效：Phase 1。截断函数在第 1 步（内核主干）写实现；内容入口 `ingest.rs` 在第 3 步（运行时）；jsonl 的内容块写法在第 4 步。桩由 P0-2（`truncate.rs`）和 P0-3（`ingest.rs`）建。

## 2 背景

- 工具输出可能很大。整段进日志、进上下文，会把会话撑爆；全丢又会让模型看不到要的东西。
- 用户 12-09 定过“截断放进内核”（history `merged_checklist_and_rounds.md` 第 39 行）。v1.1 的 N35 把它挪到运行时，没写理由（CF13）。
- 内核做决定从不读内容（K0）。`decide`、`evolve` 只看结构。
- 内容里可能有秘密。SAFE-03 要求秘密不进日志（X20）。
- 先落盘再动手；内容块和引用它的事件要有固定的先后，崩溃后才不会出现“事件指向不存在的内容块”（KR F7）。

## 3 决定

1. 截断函数在内核包：`crates/agent-kernel/src/truncate.rs`，纯函数，截断方式是封闭集合，现在只有 `HeadTail` 一种（3.9、N48）。名字以骨架为准（SP2），spec 用 include 引用（X22）：

```rust
pub fn truncate(text: &str, limits: &TruncateLimits, mode: TruncateMode) -> Truncated
```

2. 上限是配置 `[limits]` 的 `tool_output_max_lines`（默认 2000）和 `tool_output_max_bytes`（默认 51200），对应 `TruncateLimits` 的 `max_lines`、`max_bytes`；留头留尾，中间放一句固定的说明（3.9、SEC12）。
3. 运行时的 `ingest.rs` 在落盘前调它；summary 压缩器给压缩模型的那份消息里，工具结果也用它截短（经 `agent-runtime` 重新导出的 `truncate`，上限写死 100 行、4096 字节，日志和视图不动；见 `10-std-extensions.md#compact-summary` 第 4 步）。`decide`、`evolve` 仍不读内容（K0）。
4. 被截断的输出的完整版存成内容块；日志里是“截断后的文字 + 指向全文的 `Ref`”。模型要看全文，用 read 工具读 `blob:<hash>`；read 只认本会话日志里出现过的 hash（3.9、D1）。
5. 内容进系统的唯一入口是 `ingest.rs`，顺序固定（R8、RT9）：

| 序 | 做什么 | 规则出处 |
|---|---|---|
| 0 | 采集时封顶：留头 `capture_head_bytes`、留尾 `capture_tail_bytes`（默认各 1048576 字节），中间的丢掉，带总字节数 | G14、SEC12 |
| 1 | 钩子 3 `before_persist`（遮盖）：按配置里扩展的顺序串起来；只能删或遮 | R6、SEC4 |
| 2 | 截断：调内核的 `truncate` | 3.9 |
| 3 | 存内容块：只存被截断的输出的完整版（`put_blob`）。图片和别的二进制不在这里存，见表下面那条；Phase 1 没有擦除操作 | RT9、D1 |
| 4 | 交给内核；事件落盘（一批一次 `write_all`、一次 `sync_data`） | R13、D2 |

- 图片和别的二进制由产生它的一方先存成内容块，再在内容里按引用放（RT9）：工具（read 读图片；MCP 的图片、音频、二进制资源）先 `ctx.blobs.put`，结果里放 `Block::Image{blob}` 或 `Block::Ref{blob, preview}`；调用方要随消息带图片，用 `Blobs::new(store, session).put` 存好再 `send`。七个调用不变。
  - 代价（第 9 节如实写）：二进制在钩子 3 之前已经在盘上。钩子 3 删掉引用它的块以后，那个内容块没人引用、读不出来，但字节还在盘上，要等 Phase 3 的擦除和清理。工具被取消或进程崩溃也会留下没人引用的内容块，只占配额。

6. 钩子 3 管所有从外面进来的内容：`Inbound` 和 `ToolResult`（RT2、N6）。
7. 内容块的写法（D1）：临时文件 → fsync → 改名 → fsync 目录（只在 Unix 上做，D2）→ 然后才落引用它的事件。**内容块先写，引用它的事件后写。**
8. 内容块的上限，两个都由 Store 把关，建 Store 时给（D1，见 ADR-0015）：
   - 单个内容块超过 `[limits] blob_max_bytes`（默认 16777216）：`put_blob` 报 `BlobTooLarge{limit}`，`ingest` 遇到它不存，记 `Gone{NotKept}`（G14、D1）。
   - 每个会话的内容块总量上限是 `[limits] blob_session_max_bytes`（默认 1073741824，即 1 GiB）；超了 `put_blob` 报 `BlobQuota{limit}`，那次工具结果记成 `Error`，经 `send` 进来的内容则这次 `send` 失败（D1）。
   - 工具和调用方经 `Blobs::put` 拿到这两种错误，自己处理。
   - 键名定死，默认值以 SEC12 的 `[limits]` 键表为准。
9. 读的时候核对 sha256；缺了或对不上读成 `Gone{NotKept}`（D1）。发给模型前 `Ref` 换成内容，`Gone` 换成按原因固定的占位话（VW6）。
10. 出错（R7，钩子超时默认 30 秒）：

| 哪里出错或超时 | 结果 |
|---|---|
| 钩子 3 在工具输出上 | 这次调用记 `ToolResult{Error, "output withheld"}`，这一轮不停 |
| 钩子 3 在 `send` 上 | 这次 `send` 失败，什么都不落 |
| `put_blob` 超总量（`BlobQuota`） | 那次工具结果记成 `Error`；经 `send` 进来的，这次 `send` 失败（D1、SEC12） |

11. 流式输出 `Progress` 不落盘、不过钩子 3。装配结果里任何一个扩展声明了 `redacts=true`，运行时就不发工具输出的 `Progress`（模型文字照发）（R16）。
12. 检查：内核 `tests/truncate.rs`（第 1 步）；SAFE-03 的运行时测试在 `agent-runtime/tests/exec_tool.rs`（第 3 步，钩子 3 在落盘前遮盖；用例 `before_persist_fail_and_redact`）。
13. 截断的测试期望由参考模型生成（3.9）：截断并进了参考模型（`model/` 里照 spec 的步骤另写了一遍，spec 的 15 个例子和任务卡的 12 个用例全部对上），由 `gen_vectors.py` 生成 `vectors/truncate.json`（54 条），运行器 `run_truncate_vectors`；归骨架卡 P0-5。截断那张卡的用例引用生成的向量。
   - 两个字面读法就此定下，不改算法：`max_lines = 1` 时没有头部（头部的字节额度不用）；`\r` 当普通字节（切点可以落在 `\r` 和 `\n` 之间）。

## 4 候选

| 方案 | 是什么 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|---|
| A 截断放运行时 | v1.1 N35：`ingest.rs` 里的纯函数 | 内核包里没有任何读内容的代码 | 推翻了用户定过的决定且没写理由；截断方式不再受内核包的封闭集合和栏杆管 | CF13；N48 撤回 N35 |
| B 截断策略做成 std 扩展 | 12-09 第十问的提议：`ext/truncate`，内核只留硬上限 | 策略可替换 | 部分推翻“截断在内核”；多一个扩展点 | 架构师在第十一问自己收回（history `merged_checklist_and_rounds.md` 第 146 行） |
| C 先截断或先存内容块，再遮盖 | 遮盖放到第 2 或第 3 位 | 遮盖只处理短文字，便宜 | 全文在遮盖前就写进内容块，秘密落盘 | 违反 SAFE-03（X20）；遮盖必须在落盘前（N58、OE11） |
| D 什么都不做 | 不截断，整段进日志和上下文 | 零代码 | 日志和上下文无上限；`yes` 一类命令能把内存和磁盘写满 | 违反 R1-15、SEC12 |

## 5 理由和证据

1. 截断放内核包是恢复用户的决定。证据：history `merged_checklist_and_rounds.md` 第 39 行（12-09 已定的修正）和第 146 行（第十一问收回“移出内核”）；carry-forward.md 第四节第 13 条（CF13：N35 推翻 owner 定过的截断在内核，没写理由）。
2. 截断方式是封闭集合。证据：history `answer_04013.md` 第 126 行、`merged_checklist_and_rounds.md` 第 24 行（“截断方式”列在封闭集合里）。
3. 放内核包不破坏“决定不读内容”。依据：基线 K0 只约束 `decide`、`evolve`；`truncate` 是单独的纯函数。I6（内容换成占位符状态不变）在可执行模型里“天然成立，没有真正测到”（kernel-model.md 第 2 节），所以 I6 仍要靠模拟测试 M2 守。
4. 第 11 节的零件表和 3.9 原来互相矛盾。证据：extensibility.md 第 17 条。
5. 遮盖排第一。证据：基线 N58（遮盖必须在落盘前，晚加风险更大；OE11）；SAFE-03 列在门槛 G1 的 PRD 5 例里（X20）。
6. 采集时就封顶。证据：security.md F14 和 2.7（`yes | head -c 50G` 会先在内存里攒满，再写一个 50G 的块）。
7. 内容块按会话放、先写后引用。证据：consumers.md 第 6 条（共用内容块目录在多进程下丢数据）；kernel-read.md F7（内容块的同步写法没写清）；research-rust.md 5.4（Linux 上新建文件后要对目录 fsync 才持久，已核实）、5.13（jsonl 扛 kill -9 的设计，推断）。
9. 二进制由产生它的一方先存。证据：基线 RT9、N120（二进制原来的接口里没有路；“先存内容、再按 hash 引用”是通行做法）。
10. 截断期望由参考模型生成。证据：基线 3.9、N120；`model/README.md`。
8. `Progress` 不过钩子 3 时要关掉工具输出的流。证据：consumers.md 第 13 条（脱敏只管落盘内容，`Progress` 里的密码会经宿主接口发出去）。

## 6 后果

- 好的：截断行为只有一份实现，受内核包的 `no_std`、lint 栏杆和依赖白名单管；秘密在落盘前就被遮；崩溃后不会有事件指向缺失的内容块。
- 坏的：内核包里有一个读内容的函数，“内核不读内容”要说成“`decide`、`evolve` 不读内容”；加一种截断方式要改内核包，而内核在门槛 G1 之后不计划再改（总原则 3）。
- 对后面 phase：Phase 3 能擦除的 Store 把事件里的内容原地换成 `Gone{Erased|Withdrawn}`（3.11、P3-D）；遮盖扩展在 Phase 3 向保险箱问有没有用过的密钥（P3-E）。
- 撤回的旧决定：N35（截断挪到运行时），见 N48。
- 这一轮改掉的（先写原来的说法）：
  - RT9 原来是“Phase 1 存成内容块的只有三样（被截断的输出的完整版、图片、别的二进制）”，都由 `ingest` 存；现在 `ingest` 只存第一样，二进制由产生它的一方经 `Blobs::put` 先存。没选“工具交草稿、由 `ingest` 统一存”：那要给 `Tool`、`send`、钩子 3 都换一套带字节的内容类型，冻结接口和测试替身都得重做（N120）。
  - D1 原来没说上限由谁把关、单块超限是什么错误；现在由 Store 把关，`BlobTooLarge`、`BlobQuota`（N120）。
  - 截断的测试期望原来是手算的，是全仓库唯一没有机器来源的测试期望（和 VW6–VW8 一起）；现在由参考模型生成（3.9、N120）。
  - 目录 fsync 原来三个系统都做，现在只在 Unix 上做（D2、N119）。
  - 决定第 3 条原来是“只有运行时的 `ingest.rs` 调它”；现在 summary 压缩器也用它截短发给压缩模型的工具结果，压缩器不自己写截断。理由：不截的话，已经超长或 `[roles] small` 的窗口更小时，压缩这一次自己就超长，会话卡在上下文超长上（3.9、N127）。

## 7 什么时候重新考虑

- 需要第二种截断方式（例如按结构截 JSON），而它要读内核以外的状态。
- 钩子 3 要看截断前、遮盖前以外的东西，现有顺序满足不了。
- 正常使用里会话常常撞上内容块总量上限（默认 1 GiB）。
- 采集封顶的留头留尾（默认各 1048576 字节）在真实任务里常常截掉模型需要的中段。
