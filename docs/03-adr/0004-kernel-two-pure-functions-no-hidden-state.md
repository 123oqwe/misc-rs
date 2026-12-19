# ADR-0004 内核 = decide 和 evolve 两个纯函数；状态全部从日志推出

- 状态：已定，2026-12-10。
- 生效：类型和签名在 Phase 0（P0-2）；行为在 Phase 1 第 1、2 步（内核主干和各规则）。门槛 G1 之后不计划再改（总原则 3）。
- 依据：`docs/02-architecture.md`（下称基线）第 0 节（总原则 1、3）、第 3 节开头、3.6、3.7（K1、K2、I5）、4.3（R10、RT11）、第 16 节 SP2；CF8；N40、N120、N121。
- 证据里的 `review/`、`history/` 是方案阶段的评审稿和历史稿，不进仓库，只说明来历；和基线不一致时以基线为准。

## 1 背景

1. 崩溃恢复要可靠：恢复后已开始的调用不重跑，已开始没结果的记“结果不明”（R1-2、I3）。
2. 恢复不能有单独的一套逻辑，否则“正常跑”和“恢复”会各写各的、对不上。
3. v1.1 的驱动循环规定状态只靠 `evolve` 折叠落盘事件来改，可转移规则里有 6 处“改了状态、没落事件”。
4. 写内核的多是便宜模型，规则要能照字面写出来，并由向量和模拟测试机械地判对错（SP2、SP3）。

## 2 决定

签名（`crates/agent-kernel/src/`，serde 属性以源码为准，spec 用 include 引原文，X22）：

```rust
pub fn decide(state: &State, input: Input, now_ms: u64) -> Step;
pub fn evolve(state: State, event: &Event) -> State;   // 全函数；不认识的事件只推进 last_seq
pub enum Step { Accepted { events: Vec<Event>, effects: Vec<Effect> }, Rejected(Reject) }

pub struct State {
    pub last_seq: Seq, pub session: SessionId, pub names: Names, pub limits: Limits,
    pub phase: Phase, pub epoch: Seq, pub steps: u32, pub cost_micros: u64,
    pub last_inbound: Seq, pub last_msg: Seq, pub last_upto: Seq, pub last_result: Seq,
    pub batch: Option<Batch>, pub cuts: Vec<Seq>, pub compacted_upto: Seq,
    pub compacted_this_step: bool, pub request_ids: BTreeSet<String>,
}
pub enum Phase { Idle, Model, AwaitApproval { susp_seq: Seq }, Exec, Stopped { why: StopWhy }, Ended }
pub enum StopWhy { Paused, Budget { kind: BudgetKind }, Interrupted { cause: StopCause } }
pub enum StopCause { Cancelled, Crashed, Failed { class: FailClass } }   // 不带出错文字（3.6、I6）
pub struct Batch { pub msg: Seq, pub calls: Vec<BatchCall>, pub asks: Vec<CallId>, pub approved: Vec<CallId> }
pub struct BatchCall { pub id: CallId, pub state: CallState }
pub enum CallState { Pending, Running, Done }
```

规则：
1. **不藏状态**（总原则 1）：`decide` 不改状态；状态只由 `evolve` 折叠事件得到。规则里要用的任何东西都必须能从日志推出；推不出的，要么不算状态，要么给事件加字段。内核里没有“临时状态”。
2. **K1 草稿**：`decide` 用 `Tx` 一边产生事件、一边在草稿状态上折叠 `evolve`；规则只读草稿状态。
   - `Tx::emit(body)`：seq = 草稿的 `last_seq + 1`，`at_ms = now_ms`，`v = LOG_VERSION`，再折叠进草稿。
   - `Tx::effect(effect)` 记要做的事；`Tx::finish()` 交出 `Step::Accepted`。
   - 规则函数的形状是 `fn(tx: &mut Tx, 输入的字段) -> Result<(), Reject>`；返回 `Err` 就整体拒绝，不产生任何事件（3.7 K1）。
   - `decide/mod.rs` 只做分派和分派之后的规则 U（过期回报带的用量照记，见 ADR-0007）；它在 P0-2 写完整、冻结。一条规则一个文件（第 17 节、X6）。
3. **阶段 6 个、调用状态 3 个**：去掉 `Preparing`、`Gating`、`draining`、“已放行”、“停放中”（N40）。发了 `Prepare` 和发了 `CallModel` 都是 `Model`；过闸门和执行都是 `Exec`。
4. **推出来的量**：
   - `owed` = `last_inbound > last_upto` 或 `last_result > last_msg`。
   - `resting` = 批没收尾是 `Exec`；否则 `owed` 是 `Model`；否则 `Idle`。
   - 对外状态 `status(state)` 只看阶段（3.6 的对照表）。
   - `owed()`、`resting()` 在骨架的 `state.rs` 里就写成真的，和参考模型里的同名函数一致。
   - 状态里不放出错文字：`Stopped{Interrupted}` 只带 `StopCause`，出错文字只在事件里（3.6）。理由：擦除是原地换内容（3.11），状态里留着出错文字，在跑的状态就会和重放出来的不一样。
5. **规则要的信息不在日志里，就给事件加字段**：模型调用的边界加成 `AssistantMessage.upto` 和 `CallModel{upto}`（N41）；回报的身份加成 effect 上的 `epoch`（K2，见 ADR-0007）。
6. **evolve 表**：每种事件改哪些字段，照基线 3.6 的表写全，spec `02-kernel-rules.md#evolve` 照抄。
7. **恢复 = 重放**：把日志从头过一遍 `evolve` 就是当前状态，再给一条 `Recover` 输入（T14）。没有单独的恢复逻辑，不做状态快照（CF8）。
8. **时间和编号由运行时传入**：`now_ms` 是参数；时钟、编号生成器、秘密来源是运行时的构造参数（RT1）。
9. **驱动循环**（4.3）：取输入 → `decide` → `store.append` 先落盘 → 折叠 `evolve` → 发布 → 再执行 effect。
   - 发布的顺序：先发给订阅方（不等）→ 再逐条调钩子 4 → 最后才起这一批的 effect（4.3，见 ADR-0011）。
   - 驱动循环退出只有三种情况：落盘失败（R13）；驱动任务自己 panic（Store panic 就是这种，R10）；这个会话的 `Session` 克隆和运行时的表都丢掉了、也没有在途的事。三种走同一套收尾（RT11，见 ADR-0007）。`Ended` 之后不退出。
10. 内核另有 5 个纯函数：`view`、`truncate`、`wave`、`conflicts`、`status`；都不读时钟、不做 I/O。
11. **权威顺序**（SP2）：骨架源码里的签名和类型 > 内核的向量和 golden 日志 > 参考模型 `model/kernel_model.py` > spec 文字 > 任务卡 > ADR > 架构总览 `docs/02-architecture.md` > 技术 PRD。上面的和下面的不一致，以上面的为准，下面的算文档 bug；执行模型停下上报，不自己挑一边。

## 3 候选

**A 状态分两块：持久部分 + 临时部分**（执行者评审 F1）
- 是什么：持久部分由 `evolve` 推出；临时部分（Preparing 还是 Model、已强制压缩、模型在途、已放行未开始）由 `decide` 返回，`Recover` 清空。
- 好处：不加事件字段。
- 代价：I5 只能比一半状态；崩溃丢掉临时部分，恢复要另写一套规则。
- 没选：总原则 1 明确不采纳“持久 + 临时两份状态”。

**B 规则直接在内存里改状态**（v1.1 照字面写出来的样子）
- 是什么：`decide` 按规则文字直接改一份内存里的状态，不要求每处变化都有事件。
- 好处：规则写起来直白。
- 代价：现场状态和重放状态对不上，I5 破。
- 没选：机器在这种写法下找到 12 类违规（见第 4 节第 2 条）。

**C 加状态快照，恢复时从快照起重放**
- 好处：日志很长时恢复快。
- 代价：多一份要和日志对齐的数据，多一种出错方式。
- 没选：CF8 明确不做；重放 5 MB 日志约 3.8 ms（Rust，本机实测，见第 4 节第 5 条）。第 11 节列为“先不做、位置留好”。

**什么都不做：保留 v1.1 第 3 节原文**
- 是什么：8 个阶段、5 种调用状态，T2、T4、T5、T6、T10、T14 改状态不落事件。
- 好处：不用改已写好的规则文字。
- 代价：严格照“状态只靠 evolve”实现会卡死；照字面在 decide 里改状态 I5 破。
- 没选：见第 4 节第 1、2 条。

## 4 理由和证据

1. v1.1 原文严格照签名实现：最常见的一句话对话第 3 步卡死；模型一次要两个 `edit`（Phase 1 都是 `Exclusive`，分两波），第二个永远不开。〔review/kernel-model.md 一句话结论、F1、F2，Python 参考模型的机器验证〕
2. 三种模式的结果（广度搜索 8 步以内全部查过，加随机运行）：照字面改状态 12 类违规；严格只靠 evolve 11,339 个卡死状态（8 类）、14 类违规；按修正后的规则 800,004 个状态、20 万次随机运行，零违规、零卡死。〔review/kernel-model.md 第 2、4 节，机器验证〕
3. 12 条修正去掉任何一条，都有检查重新失败；只合并阶段不够。〔review/kernel-model.md 第 5 节消融表，机器验证〕
4. 恢复 = 重放 + 一个 `Recover`：从头重放和增量折叠在所有运行里一致；崩溃恢复只给已开始没结果的记 Unknown、不重跑。〔review/kernel-model.md 第 7 节，机器验证〕
5. 不做快照的依据：Rust 重放 5 MB 日志 3.8 ms。〔history/merged_checklist_and_rounds.md 第四问，本机实测，12-09，没有复测〕
6. 根上的问题是“规则要改状态却不落事件”，同一类问题有 5 处。〔review/kernel-read.md 第 0 节。人工通读〕
7. 机器验证管不到的：内容层（K0 让决定不读内容）、`Keyed` 并发、花费预算（只建了步数）、子会话、钩子失败；8 步以后只有随机运行覆盖。验的是 Python 参考模型，不是 Rust 代码。〔review/kernel-model.md 第 2 节“没有探索到的”〕

## 5 后果

- 好的：
  - 重放的状态和现场的状态一样，由 I5 和模拟测试（M2）查。
  - 向量可以由参考模型生成，便宜模型只负责跑绿（SP3、X1 的 P0-5）。
- 坏的：
  - 每一波都要重新过一次闸门，多一次本地检查（N42，ADR-0006）。
  - `Paused` 后模型没回就 `Continue`，那次回答作废，多花一次调用（T9，ADR-0007）。
  - 日志越长，打开越慢；没有快照。
- 对后面 phase：Phase 2 只加 `SessionStarted.parent` 这一个内核不碰的字段（P2-A）；Phase 3 不改内核规则（总原则 3）。
- 改掉的旧决定：N40（阶段 8 个减到 6 个、调用状态 5 个减到 3 个）；N41（`upto`）；N42（每波过闸门）；v1.1 的 `compactable_upto` 改成内核给的 `cuts`（N44）。
- 原来写的是“落盘失败会话立刻停”，只有这一种退出，发布里订阅方和钩子 4 谁先没说。现在退出三种（落盘失败、驱动 panic、会话被丢掉，第三种见 N136）、收尾一套，发布先订阅方、再钩子 4、最后 effect。理由：Store panic 原来说“驱动任务结束”，和“只有落盘失败会退出”对不上；扩展要“看日志里有没有自己注入过的消息”，得保证 effect 开始前钩子 4 已经调完（N120、N121）。

## 6 什么时候重新考虑

1. 向量或模拟测试发现某条规则要用日志推不出的信息：给事件加字段（按 ADR-0005 的版本规则），不许把它放进内存。
2. 实测打开会话的重放时间影响使用（例如宿主开机恢复太慢）：再议候选 C，按第 11 节留好的位置做。
3. 门槛 G1 之后还要改转移规则：总原则 3 说不计划再改；真要改，走 ADR-0005 的版本闸并补 golden 日志。
