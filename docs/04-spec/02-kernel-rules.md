# 02 内核规则（decide、evolve）

结论：内核只有两个决定用的纯函数。`decide` 读状态和一个输入，产生事件和要做的事（或拒绝）；`evolve` 把一条事件折叠进状态。下面每条规则一个小节，步骤和参考模型 `model/kernel_model.py` 逐步一致。转移表、evolve 表由模型生成，原样 include。

## 签名和小工具 {#signatures}

- `pub fn decide(state: &State, input: Input, now_ms: u64) -> Step`：在 `src/decide/mod.rs`，真实现，冻结。它只做两件事：按输入种类分派给一条规则；规则返回之后套规则 U（`{#u}`）。
- `pub fn evolve(state: State, event: &Event) -> State`：在 `src/evolve.rs`，函数体由任务卡写（`{#evolve}`）。
- `Tx`：K1 的小工具，在 `src/tx.rs`。`new`、`state`、`effect`、`finish` 已是真的；`emit` 由任务卡写（`{#k1}`）。
- `step`、`advance`：K3、K4 的公共函数，在 `src/decide/common.rs`，函数体由任务卡写（`{#k3}`、`{#k4}`）。
- 每条规则的函数形状：`pub(crate) fn 名字(tx: &mut Tx, 这个输入的各个字段) -> Result<(), Reject>`。

<!-- include: crates/agent-kernel/src/decide/mod.rs -->
```rust
//! decide：状态、输入、时间 → 事件和要做的事（3.7）。
//!
//! 这里只做分派：按输入种类交给一条规则（一条规则一个函数，T1–T15，T8 撤回），分派之后套规则 U。
//! 规则在 K1 的草稿 `Tx` 上产生事件和要做的事；返回 `Err` 就整体拒绝，不产生任何事件。
//! 规则 U：带用量的回报被规则以 `Stale` 拒绝时改为接受，只落一条 `Usage`（I14）。

use crate::prelude::*;

mod approval;
mod cancel;
mod common;
mod custom;
mod gated;
mod model;
mod prepared;
mod recover;
mod resume;
mod send;
mod tool_done;

/// 内核唯一的决定函数（第 3 节、K1）：只读状态，不改状态；结果只取决于（状态、输入、时间）（I5）。
pub fn decide(state: &State, input: Input, now_ms: u64) -> Step {
    let report_usage = carried_usage(&input);
    let mut tx = Tx::new(state, now_ms);
    let outcome = match input {
        Input::Send {
            inbound,
            request_id,
        } => send::send(&mut tx, inbound, request_id),
        Input::Resume { cause } => match cause {
            ResumeCause::Approval { of, decisions } => {
                approval::resume_approval(&mut tx, of, decisions)
            }
            ResumeCause::Continue => resume::resume_continue(&mut tx),
            ResumeCause::Budget { limits } => resume::resume_budget(&mut tx, limits),
        },
        Input::Cancel { mode } => match mode {
            CancelMode::Graceful => cancel::cancel_graceful(&mut tx),
            CancelMode::Now => cancel::cancel_now(&mut tx),
            CancelMode::End => cancel::cancel_end(&mut tx),
        },
        Input::Recover => recover::recover(&mut tx),
        Input::Prepared {
            epoch,
            force,
            injected,
            compaction,
            usage,
        } => prepared::prepared(&mut tx, epoch, force, injected, compaction, usage),
        Input::PrepareFailed {
            epoch,
            message,
            usage,
        } => prepared::prepare_failed(&mut tx, epoch, message, usage),
        Input::ModelDone {
            epoch,
            upto,
            content,
            stop,
            usage,
            model,
            served_by,
            labels,
        } => model::model_done(
            &mut tx, epoch, upto, content, stop, usage, model, served_by, labels,
        ),
        Input::ModelFailed {
            epoch,
            class,
            message,
            usage,
        } => model::model_failed(&mut tx, epoch, class, message, usage),
        Input::Gated { epoch, outcomes } => gated::gated(&mut tx, epoch, outcomes),
        Input::ToolDone {
            call,
            outcome,
            usage,
        } => tool_done::tool_done(&mut tx, call, outcome, usage),
        Input::CustomEmit { owner, kind, data } => custom::custom_emit(&mut tx, owner, kind, data),
    };
    match outcome {
        Ok(()) => tx.finish(),
        Err(Reject::Stale) => match report_usage {
            Some(usage) => usage_only(state, now_ms, usage),
            None => Step::Rejected(Reject::Stale),
        },
        Err(reject) => Step::Rejected(reject),
    }
}

/// 规则 U：接受一个过期的回报，只落一条 `Usage`；不发任何事，阶段和 epoch 不动。
fn usage_only(state: &State, now_ms: u64, usage: Usage) -> Step {
    let mut tx = Tx::new(state, now_ms);
    tx.emit(EventBody::Usage(usage));
    tx.finish()
}

/// 规则 U 用的：回报带着的用量。`ModelDone` 一定带；`Prepared`、`PrepareFailed`、`ModelFailed`、`ToolDone`
/// 是 `Some` 才算；`ToolDone` 的用量填上 `call`。别的输入没有用量。
fn carried_usage(input: &Input) -> Option<Usage> {
    match input {
        Input::Prepared { usage, .. }
        | Input::PrepareFailed { usage, .. }
        | Input::ModelFailed { usage, .. } => usage.clone(),
        Input::ModelDone { usage, .. } => Some(usage.clone()),
        Input::ToolDone { call, usage, .. } => usage.clone().map(|found| Usage {
            call: Some(call.clone()),
            ..found
        }),
        Input::Send { .. }
        | Input::Resume { .. }
        | Input::Cancel { .. }
        | Input::Recover
        | Input::Gated { .. }
        | Input::CustomEmit { .. } => None,
    }
}
```

<!-- include: crates/agent-kernel/src/evolve.rs -->
```rust
//! evolve：把一条事件折叠进状态（3.6 的 evolve 表）。状态只由它改（总原则 1）。

use crate::prelude::*;

/// 按 3.6 的 evolve 表把一条事件折叠进状态；全函数，`Custom`、`Unknown` 只推进 last_seq。
/// `Suspended{Interrupted{cause}}` → `phase = Stopped{Interrupted{cause 去掉 message}}`（`StopCause`，I6）。桩：原样返回。
pub fn evolve(state: State, event: &Event) -> State {
    let _ = event;
    state
}
```

<!-- include: crates/agent-kernel/src/tx.rs -->
```rust
//! K1 的小工具：decide 一边产生事件（分配 seq、填 at_ms），一边在草稿状态上折叠 evolve。
//! 规则只读这份草稿状态，所以 decide 看到的和重放看到的永远一样。

use crate::prelude::*;

/// K1：一次 decide 的草稿。收着草稿状态、已产生的事件和要做的事。
#[expect(
    dead_code,
    reason = "P0-2 桩：主干任务实现 emit、规则用上草稿状态之后删掉这一行"
)]
pub(crate) struct Tx {
    /// 草稿状态：输入进来时的状态，加上已产生的事件折叠的结果。
    draft: State,
    /// 这次 decide 的时间，填进每条事件的 at_ms。
    now_ms: u64,
    /// 已产生的事件，按顺序，seq 连续。
    events: Vec<Event>,
    /// 要做的事，按顺序。
    effects: Vec<Effect>,
}

impl Tx {
    /// K1：从输入进来时的状态开一份草稿。
    pub(crate) fn new(state: &State, now_ms: u64) -> Tx {
        Tx {
            draft: state.clone(),
            now_ms,
            events: Vec::new(),
            effects: Vec::new(),
        }
    }

    /// K1：结束这次 decide，交出事件和要做的事。
    pub(crate) fn finish(self) -> Step {
        Step::Accepted {
            events: self.events,
            effects: self.effects,
        }
    }
}

#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]
impl Tx {
    /// K1：规则读的草稿状态。
    pub(crate) fn state(&self) -> &State {
        &self.draft
    }

    /// K1：产生一条事件：seq = 草稿的 last_seq + 1，at_ms = now_ms，v = LOG_VERSION，再在草稿上折叠 evolve。桩：什么都不做。
    pub(crate) fn emit(&mut self, body: EventBody) {
        let _ = body;
    }

    /// K1：记一件要做的事。
    pub(crate) fn effect(&mut self, effect: Effect) {
        self.effects.push(effect);
    }
}
```

<!-- include: crates/agent-kernel/src/decide/common.rs -->
```rust
//! decide 的两个公共函数：K3 `step`、K4 `advance`。

use crate::prelude::*;

/// K3：预算超了（`steps ≥ max_steps` 或 `cost_micros ≥ max_cost_micros`）落 `Suspended{Budget{kind}}`；
/// 没超发 `Prepare{epoch, force=false, cuts}`。预算只在这里查。桩：什么都不做。
#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]
pub(crate) fn step(tx: &mut Tx) {
    let _ = tx;
}

/// K4：批没收尾时，有 `Running` 的就什么都不发，否则发 `Gate{epoch, 所有 Pending, approved}`；
/// 批已收尾时，欠一次模型调用就 `step()`，否则回 `Idle`。桩：什么都不做。
#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]
pub(crate) fn advance(tx: &mut Tx) {
    let _ = tx;
}
```

## 权威顺序 {#authority}

1. 向量和 golden 日志（`crates/agent-kernel/tests/data/`）。
2. 参考模型 `model/kernel_model.py`（原文见 `02a-kernel-reference-model.md` 的 `{#model}`）。
3. 本文件的文字。

三者不一致算 spec 的 bug。执行模型停下上报（开一个标 `blocked` 的草稿 PR，写明哪一条向量、哪一句），不自己挑一个。模型里每条规则一个函数，函数名和 Rust 文件一一对应，下面每节的“对应”一行写明。

## 怎么读下面的规则 {#how-to-read}

1. 每条规则一个小节，结构固定：“对应”（Rust 文件和函数、参考模型的函数、向量文件）；“收”（接受的输入和阶段）；“前提检查”（按顺序，每项写拒绝码）；“步骤”（编号，一步一个动作，落的事件写出每个字段怎么填，发的 effect 按顺序）；“容易错的地方”。
2. 步骤后面括号里的 `T5.wave` 这类是参考模型的分支标签，向量名里用它们。
3. 记号和每条规则都要守的写法，在 `{#common}` 的第一小节 `{#notation}`。任务卡只读到它指向的小节，所以写规则的卡都读 `{#common}`。

## 公共部分 K1–K4 {#common}

### 记号和写法 {#notation}

1. 记号：
   - “草稿”= `tx.state()`。每落一条事件，草稿就按 `evolve` 跟着变。
   - “落 `X{字段}`”= `tx.emit(EventBody::X { 字段 })`。`seq`、`at_ms`、`v` 由 `Tx::emit` 填，规则只给事件体。
   - “发 `X{字段}`”= `tx.effect(Effect::X { 字段 })`；`Abort` 写成 `tx.effect(Effect::Abort)`。
   - “拒 `C`”= `return Err(Reject::C)`。
   - “到此为止”= `return Ok(())`。
   - “走 K3”= 调 `step(tx)`；“走 K4”= 调 `advance(tx)`。它们都在 `decide/common.rs`。
   - “批里的顺序”= `batch.calls` 的顺序，也就是模型回答里 `ToolCall` 块的顺序。
2. 先查完，再落事件：前提检查全部在第一次 `emit` 之前。拒绝时 `decide/mod.rs` 丢掉整个 `Tx`，所以拒绝不会留下事件；但规则自己也不许先落后拒（参考模型对这一点有断言）。
3. 每条规则第一步都查 `Ended`（`decide/mod.rs` 只分派，不替规则查）。`Ended` 优先于其他一切拒绝，也优先于 T1 的重复 `request_id`。
4. 接受但什么都不产生：返回 `Ok(())`，结果是 `Step::Accepted { events: [], effects: [] }`。
5. 分支标签：模型在每个分支记一个标签，例如 `T5.wave`。向量名的格式是“`阶段：分支链`”，例如 `Exec：T5.invalid > T5.wave`；名字里带“（合成输入）”的，是运行时按规矩不会这样回报、但内核必须照表处理的输入。
6. 内核自己写进事件的文字只有 T2 的两句英文，逐字照抄。
7. `Labels` 是 `BTreeSet<String>`，本身有序；规则原样搬，不用再排。
8. 写法的硬规矩（`no_std`、不许下标、不许 `unwrap`、`match` 写全变体）见 `crates/agent-kernel/AGENTS.md`。
9. 借用：`tx.state()` 借着 `tx`，借着的时候不能 `tx.emit`。先把要用的值拷出来（`let phase = tx.state().phase.clone();`、`let epoch = tx.state().epoch;` 这样），再落事件；落完要看新的草稿就再调一次 `tx.state()`。

### K1 decide 的写法和小工具 Tx {#k1}

- 对应：Rust `src/tx.rs` 的 `Tx::emit`（`new`、`state`、`effect`、`finish` 已是真的）；模型 `Tx`；向量：全部 decide 向量都经过它，主干卡用 `vectors/t01_send.json`（20 条）、`vectors/t12_resume_continue.json`（17 条）、`vectors/t13_resume_budget.json`（9 条）。
- 做什么：一次 `decide` 开一份草稿，规则一边产生事件一边在草稿上折叠 `evolve`，规则只读草稿。所以 `decide` 看到的和重放看到的永远一样。

`Tx::emit(&mut self, body: EventBody)` 的步骤：

1. `seq = self.draft.last_seq.saturating_add(1)`。
2. 造 `Event { v: LOG_VERSION, seq, at_ms: self.now_ms, body }`。
3. `self.draft = evolve(草稿, &event)`。`evolve` 要拿走状态的所有权：用 `core::mem::take(&mut self.draft)` 取出来（`State` 实现了 `Default`），折叠完再放回去。
4. 把 `event` 推进 `self.events`。

容易错的地方：

- `seq` 取草稿的 `last_seq`，不是输入进来时的状态的。同一次 `decide` 落的几条事件 seq 连续。
- `at_ms` 每条都是同一个 `now_ms`。
- 实现 `emit`、规则用上草稿之后，下面四个属性会变成落空的期望（`unfulfilled_lint_expectations` 警告，CI 的 clippy 是 `-D warnings`），由主干卡删掉：
  - `tx.rs` 的 `struct Tx` 上：`#[expect(dead_code, reason = "P0-2 桩：主干任务实现 emit、规则用上草稿状态之后删掉这一行")]`。
  - `tx.rs` 的第二个 `impl Tx`（`state`、`emit`、`effect`）上：`#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]`。
  - `decide/common.rs` 的 `step`、`advance` 上各一个：`#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]`。

### K2 epoch {#k2}

- 定义：最近一条“让在途的事作废”的事件的 seq。
- 改它的事件（`evolve` 里 `epoch = 这条事件的 seq`）：`SessionStarted`；`Suspended` 的 `Approval`、`Budget`、`Interrupted`（`Paused` 不改）；`Resumed` 的全部三种。
- 带它的 effect：`Prepare`、`CallModel`、`Gate`，发出时取草稿的 `epoch`。回报（`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`Gated`）原样带回。
- 比它的规则：T2、T2b、T3、T4、T5。回报的 `epoch` 不等于草稿的 `epoch` → 拒 `Stale`，不落事件（带用量的按 U 只落 `Usage`）。这一项排在阶段检查之后。T7 不比 epoch，看调用是不是 `Running`。
- 阶段是 `Stopped{Budget}` 或 `Stopped{Interrupted}` 时，`epoch` 一定等于让它停下的那条 `Suspended` 的 seq；对外状态 `Interrupted{cause, of}` 的 `of` 就是它。
- 理由：不用“每个 effect 带发出时的 seq、seq 变了就算过期”，因为扩展随时可以落 `Custom` 事件，seq 会在模型调用进行中往前走，会把正常的结果误判成过期。`epoch` 只在内核有意作废在途工作时才变（停下、取消、恢复、开新一轮），判断只是一次相等比较；它是状态里的一个整数，由事件折叠得到，不藏状态。
- 没有自己的函数和向量；由 evolve 向量（`vectors/evolve.json`）和全部规则向量守着。

### K3 step：开下一步或预算停 {#k3}

- 对应：Rust `src/decide/common.rs` 的 `step(tx: &mut Tx)`；模型 `k3_step`；向量：三个分支在 `vectors/t01_send.json` 里各有一条（“Idle：T1.inbound > T1.idle > K3.prepare”“Idle：T1.inbound > T1.idle > K3.budget_steps”“Idle：T1.inbound > T1.idle > K3.budget_cost”）。
- 谁调：T1（之前是 `Idle`）、T3（没有工具调用且仍 `owed`）、K4（批已收尾且 `owed`）。

步骤（`s` = 草稿）：

1. `s.limits.max_steps` 是 `Some(m)` 且 `s.steps >= m` → 落 `Suspended{reason: Budget{kind: Steps}}`。到此为止（K3.budget_steps）。
2. 否则 `s.limits.max_cost_micros` 是 `Some(m)` 且 `s.cost_micros >= m` → 落 `Suspended{reason: Budget{kind: Cost}}`。到此为止（K3.budget_cost）。
3. 否则发 `Prepare{epoch: s.epoch, force: false, cuts: s.cuts 的拷贝}`（K3.prepare）。

容易错的地方：

- 两种都超报 `Steps`：先查步数。
- 用草稿：同一次 `decide` 里前面刚落的 `Usage` 已经加进 `cost_micros`，刚落的 `AssistantMessage` 已经加进 `steps`。
- 比较是 `>=`，不是 `>`。上限是 `None` 就不算超。
- 预算在这里查，T2 压缩之后再查一次花费（T2.budget_cost）。一步 = 一条 `AssistantMessage`。
- `step` 不返回 `Result`，不会拒绝。

### K4 advance：批收尾之后往前走 {#k4}

- 对应：Rust `src/decide/common.rs` 的 `advance(tx: &mut Tx)`；模型 `k4_advance`；向量：四个分支都在 `vectors/t12_resume_continue.json` 里（K4.wait 2 条、K4.gate 2 条、K4.step 4 条、K4.idle 2 条）。
- 谁调：T5（一个都不剩）、T6、T7（之前是 `Exec`）、T12、T13。

步骤（`s` = 草稿）：

1. `s.batch` 是 `Some(b)`：
   1. `b.calls` 里有 `Running` 的 → 什么都不做（K4.wait）。到此为止。
   2. 否则发 `Gate{epoch: s.epoch, calls: b.calls 里 Pending 的 id（批里的顺序）, approved: b.approved 整个拷贝}`（K4.gate）。到此为止。
2. `s.batch` 是 `None` 且 `s.owed()` → 走 K3（K4.step）。
3. 否则什么都不做（K4.idle）。这时阶段已经由 `evolve` 设成 `Idle`。

容易错的地方：

- `Gate.calls` 只放 `Pending` 的，`Done` 的不放。
- `Gate.approved` 是整个 `batch.approved`，不按 `calls` 过滤。
- 批里的调用全是 `Done` 的情况不会出现：`evolve` 在最后一条结果落下时就把 `batch` 置成 `None`。

## T1 Send：调用方发消息 {#t1}

- 对应：Rust `src/decide/send.rs` 的 `send(tx, inbound: InboundDraft, request_id: Option<String>)`；模型 `t1_send`；向量 `vectors/t01_send.json`（20 条），另有 `vectors/prd.json` 里 TASK-08 两条、9.4 一条。
- 收：`Input::Send{inbound, request_id}`。除 `Ended` 外所有阶段都收。

前提检查（按顺序）：

1. 草稿阶段是 `Ended` → 拒 `Ended`（T1.ended）。

步骤：

1. `request_id` 是 `Some(r)` 且 `r` 在草稿的 `request_ids` 里 → 接受，不落事件、不发事（T1.dup）。到此为止。
2. 记下 `was_idle` = 草稿阶段是不是 `Idle`（落事件之前看）。
3. 落 `Inbound{origin: inbound.origin, content: inbound.content, labels: inbound.labels, request_id}`。`request_id` 原样，`None` 就是 `None`（T1.inbound）。
4. `was_idle` → 走 K3（T1.idle）。否则到此为止（T1.queued）：别的阶段只落这一条，不发任何事。

容易错的地方：

- 用落事件之前的阶段判断：落了 `Inbound` 之后草稿已经从 `Idle` 变成 `Model`。
- 停着（`Stopped` 任何原因）和等批准时来消息：只落 `Inbound`，阶段不变，不自己继续。要继续由调用方发 `Resume`（PRD 例 TASK-08、9.4，在 `vectors/prd.json`）。
- `Model`、`Exec` 阶段来的消息只排队：`owed()` 看 `last_inbound > last_upto`，下一次 K3 发的 `Prepare` 和之后的 `CallModel` 会把它带进视图。
- `Ended` 时重复的 `request_id` 也是拒 `Ended`，不是接受。

## T2、T2b：准备的回报 {#prepared}

两条规则在同一个文件 `src/decide/prepared.rs`，都只在 `Model` 阶段、epoch 对得上时收。

### T2 Prepared {#t2}

- 对应：Rust `src/decide/prepared.rs` 的 `prepared(tx, epoch: Seq, force: bool, injected: Vec<InboundDraft>, compaction: Option<Compaction>, usage: Option<Usage>)`；模型 `t2_prepared`；向量 `vectors/t02_prepared.json`（23 条）；过期又带用量的在 `vectors/u_stale_usage.json`。
- 收：`Input::Prepared{epoch, force, injected, compaction, usage}`，阶段 `Model`。

前提检查（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T2.ended）。
2. 阶段不是 `Model` → 拒 `Stale`（T2.stale_phase）。
3. `epoch` 不等于草稿的 `epoch` → 拒 `Stale`（T2.stale_epoch）。

拒 `Stale` 且带了用量的，`decide/mod.rs` 的规则 U 会改为只落一条 `Usage`；规则本身照样返回 `Err(Reject::Stale)`。

步骤：

1. `usage` 是 `Some(u)` → 落 `Usage(u)`，原样（T2.usage）。
2. `compaction` 是 `Some(c)` 且 `c.upto` 不在草稿的 `cuts` 里 → 落 `Suspended{reason: Interrupted{cause: Failed{class: Prepare, message}}}`，`message = format!("compaction cut {} is not a legal cut", c.upto)`（十进制）。到此为止：注入的消息和压缩结果都不落，不发事（T2.bad_cut）。
3. `force` 是 `true` 且 `compaction` 是 `None` → 落 `Suspended{reason: Interrupted{cause: Failed{class: ContextOverflow, message}}}`，`message` 是 `context overflow: compaction produced no result`。到此为止：注入的消息不落，不调模型（T2.force_no_compaction）。
4. `compaction` 是 `Some(c)` → 落 `Compacted{upto: c.upto, summary: c.summary, labels: c.labels}`（T2.compacted）。
5. `injected` 里每一条，按给的顺序 → 落 `Inbound{origin, content, labels, request_id: None}`（T2.injected）。
6. 草稿的 `limits.max_cost_micros` 是 `Some(m)` 且草稿的 `cost_micros >= m` → 落 `Suspended{reason: Budget{kind: Cost}}`，不发 `CallModel`，到此为止（T2.budget_cost）。`Compacted` 和注入的 `Inbound` 照落；只查花费，步数在 T2 里不变。
7. 发 `CallModel{epoch: 草稿.epoch, upto: 草稿.last_seq}`（T2.call_model）。`upto` 是此刻最后一条事件的 seq，含第 1、4、5 步刚落的。

容易错的地方：

- 顺序固定：`Usage` 永远第一条。切点不合法、强制压缩没结果时 `Usage` 照落。
- 第 2 步看的是草稿的 `cuts`（第 1 步落 `Usage` 不改 `cuts`），不是 `compacted_upto`。
- `force = true` 且带了合法的压缩结果：照常走第 4–7 步（向量“事故：上下文超长，强制压缩后照常调模型”）。
- 两句英文逐字照抄：`compaction cut 5 is not a legal cut`（向量“事故：压缩切点不合法”）、`context overflow: compaction produced no result`（向量“事故：上下文超长，压缩器没给结果”）。
- `CallModel.upto` 在全部事件落完之后取。
- 切点不合法、强制压缩没结果这两种，`injected` 整个丢掉，一条 `Inbound` 都不落。

### T2b PrepareFailed {#t2b}

- 对应：Rust `src/decide/prepared.rs` 的 `prepare_failed(tx, epoch: Seq, message: String, usage: Option<Usage>)`；模型 `t2b_prepare_failed`；向量 `vectors/t02b_prepare_failed.json`（11 条）；过期又带用量的在 `vectors/u_stale_usage.json`。
- 收：`Input::PrepareFailed{epoch, message, usage}`，阶段 `Model`。

前提检查（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T2b.ended）。
2. 阶段不是 `Model` → 拒 `Stale`（T2b.stale_phase）。
3. `epoch` 不等于草稿的 `epoch` → 拒 `Stale`（T2b.stale_epoch）。

步骤：

1. `usage` 是 `Some(u)` → 落 `Usage(u)`（T2b.usage）。
2. 落 `Suspended{reason: Interrupted{cause: Failed{class: Prepare, message}}}`，`message` 是输入里的原文（T2b.failed）。不发事。

容易错的地方：

- 先 `Usage` 后 `Suspended`。
- 这里的 `message` 不是固定句子，原样搬输入的。
- 钩子 1 或压缩器出错（返回 `Err`、这次调用 panic、超时，三种处理一样）时运行时回 `PrepareFailed`。压缩器已经花了钱、之后钩子 1 出错的，运行时把压缩的用量放进 `PrepareFailed.usage`（`docs/02-architecture.md` 第 4 节 R7）。

## T3、T4：模型的回报 {#model-reply}

两条规则在同一个文件 `src/decide/model.rs`。

### T3 ModelDone {#t3}

- 对应：Rust `src/decide/model.rs` 的 `model_done(tx, epoch: Seq, upto: Seq, content: Vec<Block>, stop: StopReason, usage: Usage, model: String, served_by: String, labels: Labels)`；模型 `t3_model_done`；向量 `vectors/t03_model_done.json`（8 条）；拒 `Stale` 的分支全在 `vectors/u_stale_usage.json`（`ModelDone` 一定带用量，过期时总是走 U）。
- 收：`Input::ModelDone{epoch, upto, content, stop, usage, model, served_by, labels}`，阶段 `Model` 或 `Stopped{Paused}`，epoch 对得上，草稿 `owed()`。

前提检查（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T3.ended）。
2. 阶段既不是 `Model` 也不是 `Stopped{why: Paused}` → 拒 `Stale`（T3.stale_phase）。
3. `epoch` 不等于草稿的 `epoch` → 拒 `Stale`（T3.stale_epoch）。
4. 草稿 `owed()` 为假 → 拒 `Stale`（T3.not_owed）。

步骤：

1. 记下 `paused` = 阶段是不是 `Stopped{Paused}`（落事件之前看）。
2. 分配 CallId：`am_seq = 草稿.last_seq + 1`（就是马上要落的 `AssistantMessage` 的 seq）。按 `content` 的顺序走，第 k 个 `ToolCall` 块（k 从 0 起）的 `id` 换成 `CallId(format!("c{am_seq}_{k}"))`；这个块的 `name`、`args`、`raw` 不动；别的块原样。记下分配的 id 列表。
3. 落 `AssistantMessage{content: 换过 id 的 content, stop, model, upto, labels}`（T3.record）。
4. 落 `Usage(usage)`，原样。
5. `paused` → 到此为止：不过闸门，不发事（T3.paused）。
6. 第 2 步分配了至少一个 id → 发 `Gate{epoch: 草稿.epoch, calls: 这些 id（content 里的顺序）, approved: []}`（T3.tools）。到此为止。
7. 否则草稿 `owed()`（第 3 步之后的草稿）→ 走 K3（T3.owed）。
8. 否则到此为止（T3.idle）。`evolve` 已经把阶段变成 `Idle`。

容易错的地方：

- 有没有工具调用只看 `content` 里有没有 `ToolCall` 块，和 `stop` 无关。`MaxTokens` 没有特例。`raw` 有值的调用照样分配 id，过闸门时由运行时判 `Invalid`。
- `served_by` 不进 `AssistantMessage`（那里没有这个字段），它在 `Usage` 里。`upto` 原样取输入的，不校验。
- 第 7 步的 `owed()` 用落了 `AssistantMessage` 之后的草稿：`last_upto` 已经换成这次的 `upto`，所以只在“模型回答期间又来了新消息”时为真（向量“事故：模型回答时来了新消息，回答落下后接着走一步”）。
- 暂停时迟到的回答照样落 `AssistantMessage` 和 `Usage`，阶段不变（`evolve` 对 `Stopped` 不动阶段）；之后 `Resume{Continue}` 由 K4 去过闸门（`vectors/t12_resume_continue.json` 的“事故：暂停时迟到的回答落了，继续后去过闸门”）。
- 函数参数多，骨架上已有 `#[allow(clippy::too_many_arguments, reason = "参数和 Input::ModelDone 的字段一一对应")]`，留着。

### T4 ModelFailed {#t4}

- 对应：Rust `src/decide/model.rs` 的 `model_failed(tx, epoch: Seq, class: FailClass, message: String, usage: Option<Usage>)`；模型 `t4_model_failed`；向量 `vectors/t04_model_failed.json`（16 条）；过期又带用量的在 `vectors/u_stale_usage.json`。
- 收：`Input::ModelFailed{epoch, class, message, usage}`，阶段 `Model`。

前提检查（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T4.ended）。
2. 阶段不是 `Model` → 拒 `Stale`（T4.stale_phase）。`Stopped{Paused}` 也是 `Stale`。
3. `epoch` 不等于草稿的 `epoch` → 拒 `Stale`（T4.stale_epoch）。

步骤：

1. `usage` 是 `Some(u)` → 落 `Usage(u)`（T4.usage）。
2. `class` 是 `ContextOverflow` 且草稿 `compacted_this_step` 为 `false` → 发 `Prepare{epoch: 草稿.epoch, force: true, cuts: 草稿.cuts 的拷贝}`，不落别的（T4.force）。到此为止。
3. `class` 是 `ContextOverflow` 且 `compacted_this_step` 为 `true` → 落 `Suspended{reason: Interrupted{cause: Failed{class: ContextOverflow, message}}}`（T4.overflow）。
4. `class` 是 `Cancelled` → 落 `Suspended{reason: Interrupted{cause: Cancelled}}`，不带 `message`（T4.cancelled）。
5. 其余 `class`（`Transient`、`Overloaded`、`Auth`、`Invalid`、`Refused`、`Prepare`）→ 落 `Suspended{reason: Interrupted{cause: Failed{class, message}}}`（T4.failed）。

容易错的地方：

- 重试是 Provider 的事，内核不重试。
- `Cancelled` 落的是 `Interrupted{Cancelled}`，不是 `Failed{Cancelled}`。
- 立刻停（T10）之后被中止的模型调用回 `ModelFailed{Cancelled}`：epoch 已经变了，拒 `Stale`（向量“事故：立刻停之后被中止的模型调用回 Cancelled（过期，拒绝）”）；带用量的按 U 只落 `Usage`。
- `compacted_this_step`：`Compacted` 置真；`AssistantMessage` 和 `Suspended`（`Paused` 除外）置假；别的事件不动。

## T5 Gated：闸门回报 {#t5}

- 对应：Rust `src/decide/gated.rs` 的 `gated(tx, epoch: Seq, outcomes: Vec<GateItem>)`；模型 `t5_gated`；向量 `vectors/t05_gated.json`（37 条）。用到 W 的 `wave`（`src/wave.rs`，`{#w}`）。
- 收：`Input::Gated{epoch, outcomes}`，阶段 `Exec`，epoch 对得上，`outcomes` 正好覆盖所有 `Pending` 调用。

前提检查（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T5.ended）。
2. 阶段不是 `Exec` → 拒 `Stale`（T5.stale_phase）。
3. `epoch` 不等于草稿的 `epoch` → 拒 `Stale`（T5.stale_epoch）。
4. `pending` = 草稿 `batch` 里状态是 `Pending` 的调用，批里的顺序（没有 `batch` 就是空）。`outcomes` 里的 `call` 有重复，或 `call` 的集合不等于 `pending` 的集合 → 拒 `Unexpected`（T5.cover）。

步骤：

1. 对 `pending` 里的每个调用，按批里的顺序，看它的 `outcome`：
   - `Invalid{error}` → 落 `ToolResult{call, status: Error, content: [Text{text: error}], labels: 空}`（T5.invalid）。
   - `Deny{reason}` → 落 `ToolResult{call, status: Denied, content: [Text{text: reason}], labels: 空}`（T5.deny）。
   - `Allow`、`Ask` 这一步不管。
2. `asks` = `pending` 里 `outcome` 是 `Ask{reason, summary}` 的调用，按批里的顺序，每个写成 `Ask{call, reason, summary}`。`asks` 不空 → 落 `Suspended{reason: Approval{asks}}`。到此为止：什么都不开始，不发事（T5.ask）。
3. `allowed` = `pending` 里 `outcome` 是 `Allow{info, reason}` 的调用，按批里的顺序。`allowed` 不空（T5.wave）：
   1. `n = wave(allowed 每个的 info.concurrency，同样的顺序)`。
   2. 对 `allowed` 的前 `n` 个，按顺序落 `ToolStarted{call, grant: Grant{by, reason: 这个调用的 Allow.reason}}`。`by`：这个调用在草稿的 `batch.approved` 里 → `GrantBy::Approval`；否则 `GrantBy::Rule`。
   3. 再对同样这 `n` 个，按顺序发 `Exec{call}`。
   4. 到此为止。剩下的 `allowed` 保持 `Pending`，等这一波都有结果后由 K4 再发 `Gate`（每一波开始前都过一次闸门）。
4. 否则（没有 `Ask`，也没有 `Allow`）→ 走 K4（T5.none_left）。

容易错的地方：

- 先落完全部 `ToolStarted`，再发全部 `Exec`，不是一个一个交替。
- `outcomes` 的先后不管，处理和落盘一律按批里的顺序。
- 有 `Ask` 的那一次，同一次里的 `Invalid`、`Deny` 结果照样先落（第 1 步在第 2 步之前）。
- `grant` 不带 `of`：是哪一次批准，从日志里批准这个调用的那条 `Resumed{Approval}` 看。`reason` 都取这次 `Gated` 里的 `Allow.reason`；批准过的调用，闸门执行器给的是这一次钩子汇总出的 `Ask` 理由串（向量“grant.by 两种都有：一个批准过（Approval）、一个规则放行（Rule），同一波开始”）。
- `wave` 只算 `allowed`；`Invalid`、`Deny` 已经落了结果，不参与分波。例：`Shared`、`Exclusive`、`Shared` 只开第一个（向量“事故：W 只取开头一段互不冲突的：Shared、Exclusive、Shared 只开第一个”）。
- `outcomes` 为空而且没有 `Pending`（合成输入）：覆盖成立，走第 4 步的 K4（向量“Exec：T5.none_left > K4.wait（合成输入）”）。

## W 分波 {#w}

- 对应：Rust `src/wave.rs` 的 `wave(calls: &[Concurrency]) -> usize` 和 `conflicts(a: &Concurrency, b: &Concurrency) -> bool`；模型 `wave`、`conflicts`；没有单独的向量文件，由 `vectors/t05_gated.json` 里开始调用的 10 条向量（名字带 `T5.wave` 的 3 条、四条“事故：”开头讲分波的、三条 `grant.by`）和测试 `tests/wave.rs` 守着。
- 用在哪：只有 T5 调 `wave`。闸门怎么汇总、批准过的调用怎么算，在运行时的闸门执行器里，内核不管。
- 下面的冲突表和 `wave` 表和 `03-kernel-view.md#wave` 里的两张是同一份（任务卡读的是那一份），改一处要同时改另一处。

冲突规则 `conflicts(a, b)`：

1. `a` 或 `b` 是 `Exclusive` → `true`。
2. 两个都是 `Keyed{key}` → 两个 `key` 相等才 `true`。
3. 其余（有一个是 `Shared`，另一个不是 `Exclusive`）→ `false`。

| `a` \ `b` | `Shared` | `Keyed{key:"a"}` | `Keyed{key:"b"}` | `Exclusive` |
|---|---|---|---|---|
| `Shared` | `false` | `false` | `false` | `true` |
| `Keyed{key:"a"}` | `false` | `true` | `false` | `true` |
| `Keyed{key:"b"}` | `false` | `false` | `true` | `true` |
| `Exclusive` | `true` | `true` | `true` | `true` |

`wave(calls)`：从头数，第 i 个（从 0 起）和它前面任何一个冲突就停，返回停之前的个数。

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

- 非空时至少是 1（第一个前面没有别的）。
- Phase 1 的工具只报 `Shared` 和 `Exclusive`。

## T6 Resume{Approval}：批准 {#t6}

- 对应：Rust `src/decide/approval.rs` 的 `resume_approval(tx, of: Seq, decisions: Vec<CallDecision>)`；模型 `t6_resume_approval`；向量 `vectors/t06_resume_approval.json`（14 条），另有 `vectors/prd.json` 的 AUTH-07 一条。
- 收：`Input::Resume{cause: Approval{of, decisions}}`，阶段 `AwaitApproval{susp_seq}` 且 `of == susp_seq`，`decisions` 正好覆盖 `asks`。

前提检查（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T6.ended）。
2. 阶段不是 `AwaitApproval{..}` → 拒 `NotAwaitingApproval`（T6.not_awaiting）。
3. `of` 不等于阶段里的 `susp_seq` → 拒 `StaleApproval`（T6.stale）。
4. `asks` = 草稿 `batch.asks`（没有 `batch` 就是空）。`decisions` 里的 `call` 有重复，或 `call` 的集合不等于 `asks` 的集合 → 拒 `BadDecisions`（T6.bad_decisions）。

步骤：

1. 落 `Resumed{cause: Approval{of, decisions}}`，`decisions` 原样，先后照输入（T6.resumed）。`evolve` 随之：批准的调用按批里的顺序追加进 `approved`，清空 `asks`，`epoch` = 这条的 seq，阶段 `Exec`。
2. 对批里的每个调用，按批里的顺序（`batch.calls` 的顺序）：它的决定是 `Reject{note}` → 落 `ToolResult{call, status: Denied, content: note 是 Some(n) 时 [Text{text: n}]、是 None 时空, labels: 空}`（T6.denied）。
3. 走 K4。

容易错的地方：

- `Approve{edited_args}` 内核不看，原样记在 `Resumed` 里。改过的参数由运行时执行时用；VW8 那句话也由运行时加，内核不加。
- 拒绝码的先后：`NotAwaitingApproval` 先于 `StaleApproval`，再到 `BadDecisions`。
- 同一次批准再发一次：阶段已不是 `AwaitApproval` → `NotAwaitingApproval`（I4）。用上一次的 `susp_seq` 批准 → `StaleApproval`（向量“事故：过期的批准（用上一次的 susp_seq）”）。
- 全部否决：结果落完，批收尾，阶段从 `Exec` 变 `Model`；K4 看到 `owed` 就走 K3。
- 批准之后 K4 发的 `Gate.approved` 是整个 `batch.approved`（向量“事故：两个调用都批准，带着 approved 一起再过闸门”）。

## T7 ToolDone：工具回报 {#t7}

- 对应：Rust `src/decide/tool_done.rs` 的 `tool_done(tx, call: CallId, outcome: ToolOutcome, usage: Option<Usage>)`；模型 `t7_tool_done`；向量 `vectors/t07_tool_done.json`（23 条）；过期又带用量的在 `vectors/u_stale_usage.json`。
- 收：`Input::ToolDone{call, outcome, usage}`，这个调用在草稿的批里是 `Running`。除 `Ended` 外不看阶段。

前提检查（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T7.ended）。
2. 草稿没有 `batch`，或 `batch.calls` 里这个 `call` 的状态不是 `Running` → 拒 `Stale`（T7.stale）。

步骤：

1. 记下 `was_exec` = 阶段是不是 `Exec`（落事件之前看）。
2. `usage` 是 `Some(u)` → 落 `Usage(Usage { call: Some(call 的拷贝), ..u })`：`call` 换成这次的调用编号（T7.usage）。
3. 落 `ToolResult`（T7.result）：
   - `Ok{content, labels}` → `status: Ok`，`content`、`labels` 原样。
   - `Error{content}` → `status: Error`，`content` 原样，`labels` 空。
   - `Unknown{note}` → `status: Unknown`，`content: [Text{text: note}]`，`labels` 空。`note` 是空串时也是一个文字为空的块。
4. `was_exec` → 走 K4（T7.exec）。否则到此为止（T7.stopped）：停着的时候只落结果，不发事。

容易错的地方：

- 先看阶段（第 1 步）再落结果：收尾的那条结果会让草稿从 `Exec` 变成 `Model`，用落之后的阶段判断就错了。
- `note` 原样：改过参数的调用，运行时已经把 `[The approver changed the arguments to: <json>]` 加在 `note` 最前面、换行后接原来的说明（向量“事故：批准时改了参数，工具回 Unknown（运行时把那句话加在 note 最前面，换行后接原来的说明）”）。内核不加、不改。
- `Stopped` 任何原因下，`Running` 调用的结果都收（向量“事故：立刻停之后工具结果迟到（照样落下，不往前走）”）。
- 收尾的那条结果可能让 `evolve` 加一个切点（`03-kernel-view.md` 的 `{#cuts}`）。

## T8 {#t8}

T8 已撤回，见 `docs/02-architecture.md` 第 19 节（N39）。

## T9–T11：三种停 {#cancel}

三条规则在同一个文件 `src/decide/cancel.rs`，输入都是 `Input::Cancel{mode}`，按 `mode` 分派。

### T9 Cancel{Graceful}：做完这步再停 {#t9}

- 对应：Rust `src/decide/cancel.rs` 的 `cancel_graceful(tx)`；模型 `t9_cancel_graceful`；向量 `vectors/t09_cancel_graceful.json`（8 条）。
- 收：阶段 `Model` 或 `Exec`。

前提检查和步骤（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T9.ended）。
2. 阶段是 `Model` 或 `Exec` → 落 `Suspended{reason: Paused}`，不发事（T9.paused）。到此为止。
3. 阶段是 `Idle` 或 `AwaitApproval{..}` → 拒 `NothingRunning`（T9.nothing_running）。
4. 其余（`Stopped` 任何原因）→ 拒 `AlreadyStopped`（T9.already_stopped）。

容易错的地方：

- `Paused` 不改 `epoch`：在途的模型调用和工具照常跑完、照常记（T3 收暂停时的回答，T7 收结果）；`Prepared`、`Gated` 晚到时阶段不对，拒 `Stale`，继续时重做。
- 代价：`Paused` 之后、模型还没回就 `Continue`，epoch 变了，那次回答作废，多花一次调用；作废的那次回答，用量照记（U）。

### T10 Cancel{Now}：立刻停 {#t10}

- 对应：Rust `src/decide/cancel.rs` 的 `cancel_now(tx)`；模型 `t10_cancel_now`；向量 `vectors/t10_cancel_now.json`（10 条）。
- 收：阶段 `Model`、`Exec` 或 `Stopped{Paused}`。

前提检查和步骤（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T10.ended）。
2. 阶段是 `Model`、`Exec` 或 `Stopped{Paused}`：
   1. 批里每个 `Pending` 的调用，按批里的顺序 → 落 `ToolResult{call, status: Skipped, content: 空, labels: 空}`（T10.skipped）。
   2. 落 `Suspended{reason: Interrupted{cause: Cancelled}}`。
   3. 发 `Abort`（T10.cancelled）。到此为止。
3. 阶段是 `Idle` 或 `AwaitApproval{..}` → 拒 `NothingRunning`（T10.nothing_running）。
4. 其余（`Stopped{Budget}`、`Stopped{Interrupted}`）→ 拒 `AlreadyStopped`（T10.already_stopped）。

容易错的地方：

- `Running` 的调用不落结果：它们之后回来的结果由 T7 照记（停着，只落结果）；进程崩溃了由 T14 落 `Unknown`。
- 之后模型、准备、闸门的回报因 epoch 作废，带的用量按 U 照记。

### T11 Cancel{End}：结束会话 {#t11}

- 对应：Rust `src/decide/cancel.rs` 的 `cancel_end(tx)`；模型 `t11_cancel_end`；向量 `vectors/t11_cancel_end.json`（15 条）。
- 收：除 `Ended` 外所有阶段。

前提检查和步骤（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T11.ended）。
2. 对批里的每个调用，按批里的顺序走一趟：`Pending` → 落 `ToolResult{call, status: Skipped, content: 空, labels: 空}`（T11.skipped）；`Running` → 落 `ToolResult{call, status: Unknown, content: 空, labels: 空}`（T11.unknown）；`Done` 不管。
3. 落 `Ended{}`。
4. 发 `Abort`（T11.end）。

容易错的地方：

- 一趟按批里的顺序交替落，不是先落全部 `Pending` 再落全部 `Running`。
- 之后任何输入（含 `Recover`）都拒 `Ended`。

## T12、T13：继续 {#resume}

两条规则在同一个文件 `src/decide/resume.rs`。

### T12 Resume{Continue} {#t12}

- 对应：Rust `src/decide/resume.rs` 的 `resume_continue(tx)`；模型 `t12_resume_continue`；向量 `vectors/t12_resume_continue.json`（17 条），另有 `vectors/prd.json` 的 PROOF-02 第 2 条。
- 收：阶段 `Stopped{Paused}` 或 `Stopped{Interrupted}`。

前提检查和步骤（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T12.ended）。
2. 阶段是 `Stopped{Budget}` → 拒 `NeedBudget`（T12.need_budget）。
3. 阶段是 `Stopped{Paused}` 或 `Stopped{Interrupted}` → 落 `Resumed{cause: Continue}`，再走 K4（T12.resumed）。`evolve` 随之：`epoch` = 这条的 seq，阶段 = `resting()`。
4. 其余（`Idle`、`Model`、`AwaitApproval`、`Exec`）→ 拒 `NothingToResume`（T12.nothing）。

容易错的地方：

- 没有“收尾没完就拒绝”：还有 `Running` 的调用，K4 就等它们回来（K4.wait）。
- 崩溃恢复后继续：`Running` 的调用已由 T14 落了 `Unknown`，K4 不会再发它的 `Exec`（PRD 例 PROOF-02）。

### T13 Resume{Budget}：给新上限 {#t13}

- 对应：Rust `src/decide/resume.rs` 的 `resume_budget(tx, limits: Limits)`；模型 `t13_resume_budget`；向量 `vectors/t13_resume_budget.json`（9 条）。
- 收：阶段 `Stopped{Budget}`，新上限够走一步。

前提检查（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T13.ended）。
2. 阶段不是 `Stopped{Budget}` → 拒 `NothingToResume`（T13.nothing）。
3. 按新的 `limits`：`max_steps` 是 `Some(m)` 且草稿 `steps >= m`，或 `max_cost_micros` 是 `Some(m)` 且草稿 `cost_micros >= m` → 拒 `NeedBudget`，不落事件（T13.need_budget）。

步骤：

1. 落 `Resumed{cause: Budget{limits}}`，`limits` 原样（T13.resumed）。`evolve` 随之换上新上限，`epoch` = 这条的 seq，阶段 = `resting()`。
2. 走 K4。

容易错的地方：

- 新上限是绝对值，不是增量。
- 第 3 步的判断和 K3 一样（`>=`；`None` 不算超）。

## T14 Recover：打开会话时的恢复 {#t14}

- 对应：Rust `src/decide/recover.rs` 的 `recover(tx)`；模型 `t14_recover`；向量 `vectors/t14_recover.json`（14 条），另有 `vectors/prd.json` 的 PROOF-02 第 1 条。
- 收：除 `Ended` 外所有阶段。

前提检查和步骤（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T14.ended）。
2. 记下 `was` = 阶段（落事件之前看）。
3. 批里每个 `Running` 的调用，按批里的顺序 → 落 `ToolResult{call, status: Unknown, content: 空, labels: 空}`（T14.unknown）。
4. `was` 是 `Model` 或 `Exec` → 落 `Suspended{reason: Interrupted{cause: Crashed}}`（T14.crashed）。否则不落（T14.quiet）。
5. 不发任何事。

容易错的地方：

- 重复发不产生事件：第二次时没有 `Running`，阶段已是 `Stopped`。
- 不自动继续：是否继续由调用方发 `Resume{Continue}`。
- `AwaitApproval`、`Stopped`、`Idle` 时只落 `Unknown`（有的话），不落 `Suspended`（向量“事故：崩溃恢复，在等批准（不落 Suspended）”）。

## T15 CustomEmit {#t15}

- 对应：Rust `src/decide/custom.rs` 的 `custom_emit(tx, owner: String, kind: String, data: Json)`；模型 `t15_custom_emit`；向量 `vectors/t15_custom_emit.json`（8 条）。
- 收：除 `Ended` 外所有阶段。

前提检查和步骤（按顺序）：

1. 阶段是 `Ended` → 拒 `Ended`（T15.ended）。
2. 落 `Custom{owner, kind, data}`，三个字段原样（T15.custom）。不发事，阶段不变。

容易错的地方：

- `owner` 由运行时填，扩展冒充不了别人；`owner = "runtime"` 留给运行时。内核不查这些。

## T16 拒绝和全表 {#t16}

- 对应：没有单独的 Rust 文件；是全部规则合起来的性质。模型 `decide`；向量 `vectors/table.json`（120 条：15 行 × 8 列，每格一条）、`vectors/random.json`（207 条，参考模型随机运行里抽的深层的步）。
- 拒绝原因是封闭集合：`Ended | StaleApproval | BadDecisions | NotAwaitingApproval | NothingToResume | NothingRunning | AlreadyStopped | NeedBudget | Stale | Unexpected`。哪条规则给哪个码见 `{#reject}`。
- 被拒的输入不产生事件。过期的回报带用量时不算被拒，按 U 接受（`{#u}`）。
- 检查的先后（所有规则通用）：
  1. 先 `Ended`。
  2. 再阶段（`Stale`；T6 是 `NotAwaitingApproval`；T9–T13 各自的码）。
  3. 再 epoch（`Stale`）。
  4. T3 再查 `owed`（`Stale`）。
  5. T5 最后查覆盖（`Unexpected`）。
  6. T6 依次 `NotAwaitingApproval`、`StaleApproval`、`BadDecisions`。
  7. `Ended` 之后的 `Recover` 是 `Ended`。
- 全表的行是 15 种输入（`Resume`、`Cancel` 按子类分行），列是 8 个阶段（`Stopped` 按原因分三列）。每格写走哪条规则或哪个拒绝码，见 `{#table}`。U 管到的格子写成“`Stale`；带用量走 U”。
- 全表里只有合成输入的 12 格（运行时按规矩不会这样回报）：`Gated × Idle`、`Gated × Stopped{Budget}`、`ModelDone × AwaitApproval`、`ModelDone × Stopped{Budget}`、`ModelFailed × AwaitApproval`、`ModelFailed × Stopped{Budget}`、`PrepareFailed × Stopped{Budget}`、`Prepared × Stopped{Budget}`、`ToolDone × AwaitApproval`、`ToolDone × Idle`、`ToolDone × Model`、`ToolDone × Stopped{Budget}`。

## U 过期回报的用量 {#u}

- 对应：Rust `src/decide/mod.rs` 的 `decide` 里分派之后那段、`usage_only`、`carried_usage`（真实现，冻结，任务卡不改）；模型 `u_stale_usage`；向量 `vectors/u_stale_usage.json`（51 条）；golden `golden/v1/stale_usage.jsonl`。
- 条件（三条都成立）：
  1. 输入是 `Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`ToolDone` 之一。
  2. 规则返回 `Err(Reject::Stale)`。
  3. 带着用量：`ModelDone` 一定带；别的是 `usage` 为 `Some`。
- 做法：
  1. 丢掉规则用过的 `Tx`。
  2. 在输入进来时的状态上新开一个 `Tx`（同一个 `now_ms`）。
  3. 落一条 `Usage`：`ToolDone` 的把 `call` 换成这次的调用编号；别的原样。
  4. 不发任何事。阶段和 `epoch` 不动（`Usage` 只加 `cost_micros`）。
- 不变的：别的拒绝原因（含 `Ended`、`Unexpected`）照旧拒；`Gated` 没有用量，过期永远是 `Stale`；不带用量的过期回报仍拒 `Stale`。
- 规则卡不用为 U 写代码：规则只管在该拒的时候返回 `Err(Reject::Stale)`。
- 理由：预算是安全上限，少记就会超支。
- 记不到的两种情况（I14 照实写）：`Ended` 之后才回来的回报（拒 `Ended`，用量不落）；进程崩溃时还在途的回报（从没送达）。

## evolve {#evolve}

- 对应：Rust `src/evolve.rs` 的 `evolve(state: State, event: &Event) -> State`；模型 `evolve`；向量 `vectors/evolve.json`（28 条，运行器 `run_evolve_vectors`）；golden 日志的 `state`。
- 全函数：任何事件都不报错；不认识的事件（`EventBody::Unknown`）只推进 `last_seq`。
- 第一步永远是 `last_seq = event.seq`。下表“旧阶段”指折叠这条事件之前的阶段；`resting()` 在本行其余字段改完之后算。

| 事件 | 状态怎么变 |
|---|---|
| `SessionStarted` | `session`、`names`、`limits` 取事件里的；阶段 `Idle`；`epoch = seq`。别的字段不动 |
| `Inbound` | `last_inbound = seq`；`request_id` 是 `Some(r)` 就把 `r` 加进 `request_ids`；旧阶段是 `Idle` 就变 `Model`，别的阶段不动 |
| `AssistantMessage` | `steps` 饱和加 1；`last_msg = seq`；`last_upto = upto`；`compacted_this_step = false`。`content` 里有 `ToolCall` 块：`batch = Some(Batch{msg: seq, calls: 每个 ToolCall 的 id 按顺序、状态都 Pending, asks: 空, approved: 空})`；没有 `ToolCall` 且 `last_inbound <= upto`：把 `seq` 加到 `cuts` 末尾。旧阶段是 `Model` 就变 `resting()`；旧阶段是 `Stopped` 或别的，阶段不动 |
| `ToolStarted` | 有 `batch` 就把这个调用的状态改成 `Running`；没有 `batch` 不动 |
| `ToolResult` | `last_result = seq`。有 `batch`：这个调用改成 `Done`；改完全是 `Done` 就收尾（`batch = None`），且 `last_inbound <= last_upto` 时把 `seq` 加到 `cuts` 末尾。旧阶段是 `Exec` 且（改完之后）`batch` 是 `None` 就变 `Model` |
| `Suspended{Approval{asks}}` | 阶段 `AwaitApproval{susp_seq: seq}`；有 `batch` 就把 `batch.asks` 换成 `asks` 里各项的 `call`（按顺序）；`epoch = seq`；`compacted_this_step = false` |
| `Suspended{Paused}` | 阶段 `Stopped{why: Paused}`；`epoch` 不动 |
| `Suspended{Budget{kind}}` | 阶段 `Stopped{why: Budget{kind}}`；`epoch = seq`；`compacted_this_step = false` |
| `Suspended{Interrupted{cause}}` | 阶段 `Stopped{why: Interrupted{cause: StopCause}}`，`StopCause` 由 `cause` 去掉出错文字：`Cancelled` → `Cancelled`，`Crashed` → `Crashed`，`Failed{class, message}` → `Failed{class}`；`epoch = seq`；`compacted_this_step = false` |
| `Resumed{Approval{decisions}}` | 有 `batch`：按批里的顺序，决定是 `Approve` 而且还不在 `approved` 里的调用追加进 `approved`；`asks` 清空。`epoch = seq`；阶段 `Exec`（没有 `batch` 也是） |
| `Resumed{Continue}` | `epoch = seq`；阶段 `resting()` |
| `Resumed{Budget{limits}}` | `limits` 换成新的；`epoch = seq`；阶段 `resting()` |
| `Compacted` | `compacted_upto = upto`；`cuts` 只留大于 `upto` 的；`compacted_this_step = true` |
| `Usage` | `cost_micros` 饱和加上这条的 `cost_micros` |
| `Custom` | 只推进 `last_seq` |
| `Ended` | 阶段 `Ended` |
| `Unknown` | 只推进 `last_seq` |

容易错的地方：

- 很多分支看“旧阶段”：先把旧阶段记下来（或在改阶段之前判断），再改字段。
- `steps`、`cost_micros` 用饱和加（`saturating_add`），不用 `+`。
- `cuts` 只会在末尾追加更大的 seq，所以一直是升序。
- `Resumed{Approval}` 追加的先后看 `batch.calls`，不看 `decisions` 的先后；已经在 `approved` 里的不重复加。
- `AssistantMessage` 在 `Stopped{Paused}` 时到（T3 暂停时迟到的回答）：照样开批、加切点、加步数，阶段不动。
- 内核的 `evolve` 不查事件合不合理（例如 `ToolStarted` 指向不在批里的调用）：照表做，不报错。

生成的 evolve 表（`model/gen_tables.py` 生成，别手改）：

<!-- include: docs/04-spec/_generated/evolve_table.md -->
```markdown
# evolve 表

> 由 `model/gen_tables.py` 从参考模型 `model/kernel_model.py` 的 `evolve` 生成，别手改。

## 怎么读

1. 每行是一条事件折叠时走的分支组合（`evolve` 里记下的标签，按走的先后）。
2. “改的字段”是语料里这种组合真的改过的状态字段（折叠前后逐字段比）。`last_seq` 每条事件都改。
3. 有的字段在样本里刚好没变（例如本来就是那个值），所以“改的字段”是见到的并集，规则以“说明”为准。
4. 语料：20442 个状态。

## 按分支组合

| 事件 | 分支组合 | 改的字段（见到的） | 说明 |
|---|---|---|---|
| `SessionStarted` | `E.SessionStarted` | `last_seq`、`session`、`names`、`limits`、`epoch` | 填 session、names、limits；phase=Idle；epoch=seq |
| `Inbound` | `E.Inbound` | `last_seq`、`last_inbound` | last_inbound=seq |
| `Inbound` | `E.Inbound` + `E.Inbound.rid` | `last_seq`、`last_inbound`、`request_ids` | last_inbound=seq；带 request_id：记进 request_ids |
| `Inbound` | `E.Inbound` + `E.Inbound.rid` + `E.Inbound.idle` | `last_seq`、`phase`、`last_inbound`、`request_ids` | last_inbound=seq；带 request_id：记进 request_ids；phase 是 Idle：变 Model |
| `Inbound` | `E.Inbound` + `E.Inbound.idle` | `last_seq`、`phase`、`last_inbound` | last_inbound=seq；phase 是 Idle：变 Model |
| `AssistantMessage` | `E.AM` + `E.AM.batch` + `E.AM.resting` | `last_seq`、`phase`、`steps`、`last_msg`、`last_upto`、`batch`、`compacted_this_step` | steps+=1；last_msg=seq；last_upto=upto；compacted_this_step=false；有 ToolCall 块：开一批（msg=seq，都 Pending，asks、approved 为空）；phase 是 Model：变 resting() |
| `AssistantMessage` | `E.AM` + `E.AM.batch` + `E.AM.stopped` | `last_seq`、`steps`、`last_msg`、`last_upto`、`batch`、`compacted_this_step` | steps+=1；last_msg=seq；last_upto=upto；compacted_this_step=false；有 ToolCall 块：开一批（msg=seq，都 Pending，asks、approved 为空）；phase 是 Stopped：不动 |
| `AssistantMessage` | `E.AM` + `E.AM.cut` + `E.AM.resting` | `last_seq`、`phase`、`steps`、`last_msg`、`last_upto`、`cuts`、`compacted_this_step` | steps+=1；last_msg=seq；last_upto=upto；compacted_this_step=false；没有 ToolCall 且 last_inbound ≤ upto：seq 加进 cuts；phase 是 Model：变 resting() |
| `AssistantMessage` | `E.AM` + `E.AM.cut` + `E.AM.stopped` | `last_seq`、`steps`、`last_msg`、`last_upto`、`cuts`、`compacted_this_step` | steps+=1；last_msg=seq；last_upto=upto；compacted_this_step=false；没有 ToolCall 且 last_inbound ≤ upto：seq 加进 cuts；phase 是 Stopped：不动 |
| `AssistantMessage` | `E.AM` + `E.AM.resting` | `last_seq`、`steps`、`last_msg`、`last_upto` | steps+=1；last_msg=seq；last_upto=upto；compacted_this_step=false；phase 是 Model：变 resting() |
| `AssistantMessage` | `E.AM` + `E.AM.stopped` | `last_seq`、`steps`、`last_msg`、`last_upto` | steps+=1；last_msg=seq；last_upto=upto；compacted_this_step=false；phase 是 Stopped：不动 |
| `ToolStarted` | `E.ToolStarted` | `last_seq`、`batch` | 该调用 Running |
| `ToolResult` | `E.ToolResult` | `last_seq`、`last_result`、`batch` | 该调用 Done；last_result=seq |
| `ToolResult` | `E.ToolResult` + `E.ToolResult.close` | `last_seq`、`last_result`、`batch` | 该调用 Done；last_result=seq；这一批全 Done：收尾（batch=None） |
| `ToolResult` | `E.ToolResult` + `E.ToolResult.close` + `E.ToolResult.cut` | `last_seq`、`last_result`、`batch`、`cuts` | 该调用 Done；last_result=seq；这一批全 Done：收尾（batch=None）；收尾且 last_inbound ≤ last_upto：seq 加进 cuts |
| `ToolResult` | `E.ToolResult` + `E.ToolResult.close` + `E.ToolResult.cut` + `E.ToolResult.model` | `last_seq`、`phase`、`last_result`、`batch`、`cuts` | 该调用 Done；last_result=seq；这一批全 Done：收尾（batch=None）；收尾且 last_inbound ≤ last_upto：seq 加进 cuts；phase 是 Exec 且批已收尾：变 Model |
| `ToolResult` | `E.ToolResult` + `E.ToolResult.close` + `E.ToolResult.model` | `last_seq`、`phase`、`last_result`、`batch` | 该调用 Done；last_result=seq；这一批全 Done：收尾（batch=None）；phase 是 Exec 且批已收尾：变 Model |
| `Suspended` | `E.Suspended.Approval` | `last_seq`、`phase`、`epoch`、`batch` | phase=AwaitApproval{seq}；记 asks；epoch=seq；compacted_this_step=false |
| `Suspended` | `E.Suspended.Paused` | `last_seq`、`phase` | phase=Stopped{Paused}；不动 epoch |
| `Suspended` | `E.Suspended.Budget` | `last_seq`、`phase`、`epoch`、`compacted_this_step` | phase=Stopped{Budget{kind}}；epoch=seq；compacted_this_step=false |
| `Suspended` | `E.Suspended.Interrupted` | `last_seq`、`phase`、`epoch`、`compacted_this_step` | phase=Stopped{Interrupted{cause 去掉 message}}（StopCause）；epoch=seq；compacted_this_step=false |
| `Resumed` | `E.Resumed.Approval` | `last_seq`、`phase`、`epoch`、`batch` | 批准的调用按批里的顺序追加进 approved；清 asks；epoch=seq；phase=Exec |
| `Resumed` | `E.Resumed.Continue` | `last_seq`、`phase`、`epoch` | epoch=seq；phase=resting() |
| `Resumed` | `E.Resumed.Budget` | `last_seq`、`limits`、`phase`、`epoch` | limits 换成新的；epoch=seq；phase=resting() |
| `Compacted` | `E.Compacted` | `last_seq`、`cuts`、`compacted_upto`、`compacted_this_step` | compacted_upto=upto；cuts 只留大于 upto 的；compacted_this_step=true |
| `Usage` | `E.Usage` | `last_seq`、`cost_micros` | cost_micros += cost_micros（饱和加） |
| `Custom` | `E.Custom` | `last_seq` | 只推进 last_seq |
| `Ended` | `E.Ended` | `last_seq`、`phase` | phase=Ended |
| （不认识的事件） | `E.Unknown` | `last_seq` | 只推进 last_seq（向量里不许出现不认识的事件，这一行由 codec_roundtrip.rs 测） |

## 按事件汇总

| 事件 | 可能改的字段（见到的并集） |
|---|---|
| `SessionStarted` | `last_seq`、`session`、`names`、`limits`、`epoch` |
| `Inbound` | `last_seq`、`phase`、`last_inbound`、`request_ids` |
| `AssistantMessage` | `last_seq`、`phase`、`steps`、`last_msg`、`last_upto`、`batch`、`cuts`、`compacted_this_step` |
| `ToolStarted` | `last_seq`、`batch` |
| `ToolResult` | `last_seq`、`phase`、`last_result`、`batch`、`cuts` |
| `Suspended` | `last_seq`、`phase`、`epoch`、`batch`、`compacted_this_step` |
| `Resumed` | `last_seq`、`limits`、`phase`、`epoch`、`batch` |
| `Compacted` | `last_seq`、`cuts`、`compacted_upto`、`compacted_this_step` |
| `Usage` | `last_seq`、`cost_micros` |
| `Custom` | `last_seq` |
| `Ended` | `last_seq`、`phase` |

## 分支说明

| 分支 | 说明 |
|---|---|
| `E.SessionStarted` | 填 session、names、limits；phase=Idle；epoch=seq |
| `E.Inbound` | last_inbound=seq |
| `E.Inbound.rid` | 带 request_id：记进 request_ids |
| `E.Inbound.idle` | phase 是 Idle：变 Model |
| `E.AM` | steps+=1；last_msg=seq；last_upto=upto；compacted_this_step=false |
| `E.AM.batch` | 有 ToolCall 块：开一批（msg=seq，都 Pending，asks、approved 为空） |
| `E.AM.cut` | 没有 ToolCall 且 last_inbound ≤ upto：seq 加进 cuts |
| `E.AM.resting` | phase 是 Model：变 resting() |
| `E.AM.stopped` | phase 是 Stopped：不动 |
| `E.ToolStarted` | 该调用 Running |
| `E.ToolResult` | 该调用 Done；last_result=seq |
| `E.ToolResult.close` | 这一批全 Done：收尾（batch=None） |
| `E.ToolResult.cut` | 收尾且 last_inbound ≤ last_upto：seq 加进 cuts |
| `E.ToolResult.model` | phase 是 Exec 且批已收尾：变 Model |
| `E.Suspended.Approval` | phase=AwaitApproval{seq}；记 asks；epoch=seq；compacted_this_step=false |
| `E.Suspended.Paused` | phase=Stopped{Paused}；不动 epoch |
| `E.Suspended.Budget` | phase=Stopped{Budget{kind}}；epoch=seq；compacted_this_step=false |
| `E.Suspended.Interrupted` | phase=Stopped{Interrupted{cause 去掉 message}}（StopCause）；epoch=seq；compacted_this_step=false |
| `E.Resumed.Approval` | 批准的调用按批里的顺序追加进 approved；清 asks；epoch=seq；phase=Exec |
| `E.Resumed.Continue` | epoch=seq；phase=resting() |
| `E.Resumed.Budget` | limits 换成新的；epoch=seq；phase=resting() |
| `E.Compacted` | compacted_upto=upto；cuts 只留大于 upto 的；compacted_this_step=true |
| `E.Usage` | cost_micros += cost_micros（饱和加） |
| `E.Custom` | 只推进 last_seq |
| `E.Unknown` | 只推进 last_seq |
| `E.Ended` | phase=Ended |
```

## 转移表：输入 × 阶段 {#table}

- 由 `model/gen_tables.py` 从参考模型生成，别手改。改了模型就重跑生成，再跑 `tools/spec_include.py`。
- 总表每格列出这格走得到的结果：`拒 X` 是拒绝码；“接受”后面是这次走到的最后一个分支。明细表每行是一格里的一种结果：分支链、落的事件、发的 effect。
- 每格至少有一条向量在 `vectors/table.json`；按分支的向量在各规则的向量文件里。

<!-- include: docs/04-spec/_generated/transition_table.md -->
```markdown
# “输入 × 阶段”转移表

> 由 `model/gen_tables.py` 从参考模型 `model/kernel_model.py` 生成，别手改。改了模型就重跑。

## 怎么读

1. 行是输入（11 种，`Resume`、`Cancel` 按子类分行，共 15 行），列是 decide 之前的阶段（6 个，`Stopped` 按原因分成 3 列，共 8 列）。
2. 总表每格列出这格走得到的结果：`拒 X` 是拒绝码；`接受` 后面是这次走到的最后一个分支。
3. 明细表每行是一格里的一种结果：分支链（`>` 连起来，核心分支的先后就是代码走的先后）、落的事件、发的 effect。事件和 effect 取自这一组里带“有的话”分支最多的那个样本。
4. “（有的话）”的分支只在输入带了那样东西时才走（例如带了用量才落 `Usage`）；它们排在同一条规则里后面那个核心分支的前面，彼此按“分支说明”表的顺序。
5. `×k` 是样本里连着落了 k 条。按调用落的分支（`T2.injected`、`T5.invalid`、`T5.deny`、`T5.wave`、`T6.denied`、`T10.skipped`、`T11.skipped`、`T11.unknown`、`T14.unknown`）条数随调用个数变，样本里的个数只是一例。
6. 失败类别除 `Prepare`、`ContextOverflow` 外写成 `class`（`Transient`、`Overloaded` 等走同一个分支）。
7. 规则 U：`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`ToolDone` 被规则以 `Stale` 拒绝、而它带着用量时，改为接受，只落一条 `Usage`（`ToolDone` 的带 `call`），不发事，阶段和 epoch 不动；别的拒绝原因（含 `Ended`）不变。总表里这些格子写成“`Stale`；带用量走 U”（`ModelDone` 一定带用量，所以它过期时总是走 U）。明细里走 U 的那一行，分支链以规则的拒绝分支加 `U.usage` 结尾，向量在 `vectors/u_stale_usage.json`。
8. “合成”：运行时按规矩不会这样回报（没有对应的在途 effect），但内核必须照表处理；这样的结果在向量里名字带“（合成输入）”。
9. 语料：20442 个状态，874765 次 decide，236 种（输入、阶段、分支链）。

## 总表

| 输入 | Idle | Model | AwaitApproval | Exec | Stopped{Paused} | Stopped{Budget} | Stopped{Interrupted} | Ended |
|---|---|---|---|---|---|---|---|---|
| `Send` | 接受：T1.dup、K3.prepare、K3.budget_steps、K3.budget_cost | 接受：T1.dup、T1.queued | 接受：T1.dup、T1.queued | 接受：T1.dup、T1.queued | 接受：T1.dup、T1.queued | 接受：T1.dup、T1.queued | 接受：T1.dup、T1.queued | 拒 `Ended` |
| `Resume{Continue}` | 拒 `NothingToResume` | 拒 `NothingToResume` | 拒 `NothingToResume` | 拒 `NothingToResume` | 接受：K4.wait、K4.gate、K3.prepare、K3.budget_cost、K4.idle | 拒 `NeedBudget` | 接受：K4.wait、K4.gate、K3.prepare、K3.budget_cost、K4.idle | 拒 `Ended` |
| `Resume{Approval}` | 拒 `NotAwaitingApproval` | 拒 `NotAwaitingApproval` | 拒 `BadDecisions`<br>拒 `StaleApproval`<br>接受：K4.gate、K3.prepare | 拒 `NotAwaitingApproval` | 拒 `NotAwaitingApproval` | 拒 `NotAwaitingApproval` | 拒 `NotAwaitingApproval` | 拒 `Ended` |
| `Resume{Budget}` | 拒 `NothingToResume` | 拒 `NothingToResume` | 拒 `NothingToResume` | 拒 `NothingToResume` | 拒 `NothingToResume` | 拒 `NeedBudget`<br>接受：K3.prepare | 拒 `NothingToResume` | 拒 `Ended` |
| `Cancel{Graceful}` | 拒 `NothingRunning` | 接受：T9.paused | 拒 `NothingRunning` | 接受：T9.paused | 拒 `AlreadyStopped` | 拒 `AlreadyStopped` | 拒 `AlreadyStopped` | 拒 `Ended` |
| `Cancel{Now}` | 拒 `NothingRunning` | 接受：T10.cancelled | 拒 `NothingRunning` | 接受：T10.cancelled | 接受：T10.cancelled | 拒 `AlreadyStopped` | 拒 `AlreadyStopped` | 拒 `Ended` |
| `Cancel{End}` | 接受：T11.end | 接受：T11.end | 接受：T11.end | 接受：T11.end | 接受：T11.end | 接受：T11.end | 接受：T11.end | 拒 `Ended` |
| `Recover` | 接受：T14.quiet | 接受：T14.crashed | 接受：T14.quiet | 接受：T14.crashed | 接受：T14.quiet | 接受：T14.quiet | 接受：T14.quiet | 拒 `Ended` |
| `Prepared` | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T2.bad_cut、T2.force_no_compaction、T2.budget_cost、T2.call_model | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | 拒 `Ended` |
| `PrepareFailed` | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T2b.failed | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | 拒 `Ended` |
| `ModelDone` | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T3.tools、K3.prepare、K3.budget_cost、T3.idle | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T3.paused | `Stale`；带用量走 U | `Stale`；带用量走 U | 拒 `Ended` |
| `ModelFailed` | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T4.force、T4.overflow、T4.cancelled、T4.failed | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | 拒 `Ended` |
| `Gated` | 拒 `Stale` | 拒 `Stale` | 拒 `Stale` | 拒 `Stale`<br>拒 `Unexpected`<br>接受：T5.ask、T5.wave、K4.wait、K3.prepare、K3.budget_steps、K3.budget_cost | 拒 `Stale` | 拒 `Stale` | 拒 `Stale` | 拒 `Ended` |
| `ToolDone` | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：K4.wait、K4.gate、K3.prepare、K3.budget_cost | `Stale`；带用量走 U<br>接受：T7.stopped | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T7.stopped | 拒 `Ended` |
| `CustomEmit` | 接受：T15.custom | 接受：T15.custom | 接受：T15.custom | 接受：T15.custom | 接受：T15.custom | 接受：T15.custom | 接受：T15.custom | 拒 `Ended` |

## 明细

### `Send`：T1（`t1_send` ↔ `src/decide/send.rs`，向量 `vectors/t01_send.json`；来自调用方）

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 接受 | T1.dup | 无 | 无 | 真实 |
| Idle | 接受 | T1.inbound > T1.idle > K3.prepare | `Inbound` | `Prepare` | 真实 |
| Idle | 接受 | T1.inbound > T1.idle > K3.budget_steps | `Inbound`、`Suspended{Budget{Steps}}` | 无 | 真实 |
| Idle | 接受 | T1.inbound > T1.idle > K3.budget_cost | `Inbound`、`Suspended{Budget{Cost}}` | 无 | 真实 |
| Model | 接受 | T1.dup | 无 | 无 | 真实 |
| Model | 接受 | T1.inbound > T1.queued | `Inbound` | 无 | 真实 |
| AwaitApproval | 接受 | T1.dup | 无 | 无 | 真实 |
| AwaitApproval | 接受 | T1.inbound > T1.queued | `Inbound` | 无 | 真实 |
| Exec | 接受 | T1.dup | 无 | 无 | 真实 |
| Exec | 接受 | T1.inbound > T1.queued | `Inbound` | 无 | 真实 |
| Stopped{Paused} | 接受 | T1.dup | 无 | 无 | 真实 |
| Stopped{Paused} | 接受 | T1.inbound > T1.queued | `Inbound` | 无 | 真实 |
| Stopped{Budget} | 接受 | T1.dup | 无 | 无 | 真实 |
| Stopped{Budget} | 接受 | T1.inbound > T1.queued | `Inbound` | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T1.dup | 无 | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T1.inbound > T1.queued | `Inbound` | 无 | 真实 |
| Ended | 拒 `Ended` | T1.ended | 无 | 无 | 真实 |

### `Resume{Continue}`：T12（`t12_resume_continue` ↔ `src/decide/resume.rs`，向量 `vectors/t12_resume_continue.json`；来自调用方）

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `NothingToResume` | T12.nothing | 无 | 无 | 真实 |
| Model | 拒 `NothingToResume` | T12.nothing | 无 | 无 | 真实 |
| AwaitApproval | 拒 `NothingToResume` | T12.nothing | 无 | 无 | 真实 |
| Exec | 拒 `NothingToResume` | T12.nothing | 无 | 无 | 真实 |
| Stopped{Paused} | 接受 | T12.resumed > K4.wait | `Resumed{Continue}` | 无 | 真实 |
| Stopped{Paused} | 接受 | T12.resumed > K4.gate | `Resumed{Continue}` | `Gate` | 真实 |
| Stopped{Paused} | 接受 | T12.resumed > K4.step > K3.prepare | `Resumed{Continue}` | `Prepare` | 真实 |
| Stopped{Paused} | 接受 | T12.resumed > K4.step > K3.budget_cost | `Resumed{Continue}`、`Suspended{Budget{Cost}}` | 无 | 真实 |
| Stopped{Paused} | 接受 | T12.resumed > K4.idle | `Resumed{Continue}` | 无 | 真实 |
| Stopped{Budget} | 拒 `NeedBudget` | T12.need_budget | 无 | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T12.resumed > K4.wait | `Resumed{Continue}` | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T12.resumed > K4.gate | `Resumed{Continue}` | `Gate` | 真实 |
| Stopped{Interrupted} | 接受 | T12.resumed > K4.step > K3.prepare | `Resumed{Continue}` | `Prepare` | 真实 |
| Stopped{Interrupted} | 接受 | T12.resumed > K4.step > K3.budget_cost | `Resumed{Continue}`、`Suspended{Budget{Cost}}` | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T12.resumed > K4.idle | `Resumed{Continue}` | 无 | 真实 |
| Ended | 拒 `Ended` | T12.ended | 无 | 无 | 真实 |

### `Resume{Approval}`：T6（`t6_resume_approval` ↔ `src/decide/approval.rs`，向量 `vectors/t06_resume_approval.json`；来自调用方）

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `NotAwaitingApproval` | T6.not_awaiting | 无 | 无 | 真实 |
| Model | 拒 `NotAwaitingApproval` | T6.not_awaiting | 无 | 无 | 真实 |
| AwaitApproval | 拒 `StaleApproval` | T6.stale | 无 | 无 | 真实 |
| AwaitApproval | 拒 `BadDecisions` | T6.bad_decisions | 无 | 无 | 真实 |
| AwaitApproval | 接受 | T6.resumed > K4.gate > T6.denied（有的话） | `Resumed{Approval}`、`ToolResult{Denied}` | `Gate` | 真实 |
| AwaitApproval | 接受 | T6.resumed > K4.step > K3.prepare > T6.denied（有的话） | `Resumed{Approval}`、`ToolResult{Denied}` | `Prepare` | 真实 |
| Exec | 拒 `NotAwaitingApproval` | T6.not_awaiting | 无 | 无 | 真实 |
| Stopped{Paused} | 拒 `NotAwaitingApproval` | T6.not_awaiting | 无 | 无 | 真实 |
| Stopped{Budget} | 拒 `NotAwaitingApproval` | T6.not_awaiting | 无 | 无 | 真实 |
| Stopped{Interrupted} | 拒 `NotAwaitingApproval` | T6.not_awaiting | 无 | 无 | 真实 |
| Ended | 拒 `Ended` | T6.ended | 无 | 无 | 真实 |

### `Resume{Budget}`：T13（`t13_resume_budget` ↔ `src/decide/resume.rs`，向量 `vectors/t13_resume_budget.json`；来自调用方）

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `NothingToResume` | T13.nothing | 无 | 无 | 真实 |
| Model | 拒 `NothingToResume` | T13.nothing | 无 | 无 | 真实 |
| AwaitApproval | 拒 `NothingToResume` | T13.nothing | 无 | 无 | 真实 |
| Exec | 拒 `NothingToResume` | T13.nothing | 无 | 无 | 真实 |
| Stopped{Paused} | 拒 `NothingToResume` | T13.nothing | 无 | 无 | 真实 |
| Stopped{Budget} | 拒 `NeedBudget` | T13.need_budget | 无 | 无 | 真实 |
| Stopped{Budget} | 接受 | T13.resumed > K4.step > K3.prepare | `Resumed{Budget}` | `Prepare` | 真实 |
| Stopped{Interrupted} | 拒 `NothingToResume` | T13.nothing | 无 | 无 | 真实 |
| Ended | 拒 `Ended` | T13.ended | 无 | 无 | 真实 |

### `Cancel{Graceful}`：T9（`t9_cancel_graceful` ↔ `src/decide/cancel.rs`，向量 `vectors/t09_cancel_graceful.json`；来自调用方）

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `NothingRunning` | T9.nothing_running | 无 | 无 | 真实 |
| Model | 接受 | T9.paused | `Suspended{Paused}` | 无 | 真实 |
| AwaitApproval | 拒 `NothingRunning` | T9.nothing_running | 无 | 无 | 真实 |
| Exec | 接受 | T9.paused | `Suspended{Paused}` | 无 | 真实 |
| Stopped{Paused} | 拒 `AlreadyStopped` | T9.already_stopped | 无 | 无 | 真实 |
| Stopped{Budget} | 拒 `AlreadyStopped` | T9.already_stopped | 无 | 无 | 真实 |
| Stopped{Interrupted} | 拒 `AlreadyStopped` | T9.already_stopped | 无 | 无 | 真实 |
| Ended | 拒 `Ended` | T9.ended | 无 | 无 | 真实 |

### `Cancel{Now}`：T10（`t10_cancel_now` ↔ `src/decide/cancel.rs`，向量 `vectors/t10_cancel_now.json`；来自调用方）

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `NothingRunning` | T10.nothing_running | 无 | 无 | 真实 |
| Model | 接受 | T10.cancelled | `Suspended{Interrupted{Cancelled}}` | `Abort` | 真实 |
| AwaitApproval | 拒 `NothingRunning` | T10.nothing_running | 无 | 无 | 真实 |
| Exec | 接受 | T10.skipped（有的话） > T10.cancelled | `ToolResult{Skipped}`、`Suspended{Interrupted{Cancelled}}` | `Abort` | 真实 |
| Stopped{Paused} | 接受 | T10.skipped（有的话） > T10.cancelled | `ToolResult{Skipped}`、`Suspended{Interrupted{Cancelled}}` | `Abort` | 真实 |
| Stopped{Budget} | 拒 `AlreadyStopped` | T10.already_stopped | 无 | 无 | 真实 |
| Stopped{Interrupted} | 拒 `AlreadyStopped` | T10.already_stopped | 无 | 无 | 真实 |
| Ended | 拒 `Ended` | T10.ended | 无 | 无 | 真实 |

### `Cancel{End}`：T11（`t11_cancel_end` ↔ `src/decide/cancel.rs`，向量 `vectors/t11_cancel_end.json`；来自调用方）

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 接受 | T11.end | `Ended` | `Abort` | 真实 |
| Model | 接受 | T11.end | `Ended` | `Abort` | 真实 |
| AwaitApproval | 接受 | T11.skipped（有的话） > T11.end | `ToolResult{Skipped}`、`Ended` | `Abort` | 真实 |
| Exec | 接受 | T11.skipped（有的话） > T11.unknown（有的话） > T11.end | `ToolResult{Unknown}`、`ToolResult{Skipped}`、`Ended` | `Abort` | 真实 |
| Stopped{Paused} | 接受 | T11.skipped（有的话） > T11.unknown（有的话） > T11.end | `ToolResult{Unknown}`、`ToolResult{Skipped}`、`Ended` | `Abort` | 真实 |
| Stopped{Budget} | 接受 | T11.end | `Ended` | `Abort` | 真实 |
| Stopped{Interrupted} | 接受 | T11.skipped（有的话） > T11.unknown（有的话） > T11.end | `ToolResult{Skipped}`、`Ended` | `Abort` | 真实 |
| Ended | 拒 `Ended` | T11.ended | 无 | 无 | 真实 |

### `Recover`：T14（`t14_recover` ↔ `src/decide/recover.rs`，向量 `vectors/t14_recover.json`；来自运行时（崩溃后重放完））

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 接受 | T14.quiet | 无 | 无 | 真实 |
| Model | 接受 | T14.crashed | `Suspended{Interrupted{Crashed}}` | 无 | 真实 |
| AwaitApproval | 接受 | T14.quiet | 无 | 无 | 真实 |
| Exec | 接受 | T14.unknown（有的话） > T14.crashed | `ToolResult{Unknown}`、`Suspended{Interrupted{Crashed}}` | 无 | 真实 |
| Stopped{Paused} | 接受 | T14.unknown（有的话） > T14.quiet | `ToolResult{Unknown}` | 无 | 真实 |
| Stopped{Budget} | 接受 | T14.quiet | 无 | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T14.unknown（有的话） > T14.quiet | `ToolResult{Unknown}` | 无 | 真实 |
| Ended | 拒 `Ended` | T14.ended | 无 | 无 | 真实 |

### `Prepared`：T2（`t2_prepared` ↔ `src/decide/prepared.rs`，向量 `vectors/t02_prepared.json`；走 U 的在 `vectors/u_stale_usage.json`（`u_stale_usage` ↔ `src/decide/mod.rs`）；来自运行时（Prepare 的回报））

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `Stale` | T2.stale_phase | 无 | 无 | 真实 |
| Idle | 接受 | T2.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Model | 拒 `Stale` | T2.stale_epoch | 无 | 无 | 真实 |
| Model | 接受 | T2.stale_epoch > U.usage | `Usage` | 无 | 真实 |
| Model | 接受 | T2.usage（有的话） > T2.bad_cut | `Usage`、`Suspended{Interrupted{Failed{Prepare}}}` | 无 | 真实 |
| Model | 接受 | T2.force_no_compaction | `Suspended{Interrupted{Failed{ContextOverflow}}}` | 无 | 真实 |
| Model | 接受 | T2.usage（有的话） > T2.compacted（有的话） > T2.injected（有的话） > T2.budget_cost | `Usage`、`Compacted`、`Suspended{Budget{Cost}}` | 无 | 真实 |
| Model | 接受 | T2.usage（有的话） > T2.compacted（有的话） > T2.injected（有的话） > T2.call_model | `Usage`、`Compacted` | `CallModel` | 真实 |
| AwaitApproval | 拒 `Stale` | T2.stale_phase | 无 | 无 | 真实 |
| AwaitApproval | 接受 | T2.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Exec | 拒 `Stale` | T2.stale_phase | 无 | 无 | 真实 |
| Exec | 接受 | T2.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Stopped{Paused} | 拒 `Stale` | T2.stale_phase | 无 | 无 | 真实 |
| Stopped{Paused} | 接受 | T2.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Stopped{Budget} | 拒 `Stale` | T2.stale_phase | 无 | 无 | 合成 |
| Stopped{Budget} | 接受 | T2.stale_phase > U.usage | `Usage` | 无 | 合成 |
| Stopped{Interrupted} | 拒 `Stale` | T2.stale_phase | 无 | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T2.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Ended | 拒 `Ended` | T2.ended | 无 | 无 | 真实 |

### `PrepareFailed`：T2b（`t2b_prepare_failed` ↔ `src/decide/prepared.rs`，向量 `vectors/t02b_prepare_failed.json`；走 U 的在 `vectors/u_stale_usage.json`（`u_stale_usage` ↔ `src/decide/mod.rs`）；来自运行时（Prepare 的回报））

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `Stale` | T2b.stale_phase | 无 | 无 | 合成 |
| Idle | 接受 | T2b.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Model | 拒 `Stale` | T2b.stale_epoch | 无 | 无 | 合成 |
| Model | 接受 | T2b.stale_epoch > U.usage | `Usage` | 无 | 真实 |
| Model | 接受 | T2b.usage（有的话） > T2b.failed | `Usage`、`Suspended{Interrupted{Failed{Prepare}}}` | 无 | 真实 |
| AwaitApproval | 拒 `Stale` | T2b.stale_phase | 无 | 无 | 合成 |
| AwaitApproval | 接受 | T2b.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Exec | 拒 `Stale` | T2b.stale_phase | 无 | 无 | 合成 |
| Exec | 接受 | T2b.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Stopped{Paused} | 拒 `Stale` | T2b.stale_phase | 无 | 无 | 合成 |
| Stopped{Paused} | 接受 | T2b.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Stopped{Budget} | 拒 `Stale` | T2b.stale_phase | 无 | 无 | 合成 |
| Stopped{Budget} | 接受 | T2b.stale_phase > U.usage | `Usage` | 无 | 合成 |
| Stopped{Interrupted} | 拒 `Stale` | T2b.stale_phase | 无 | 无 | 合成 |
| Stopped{Interrupted} | 接受 | T2b.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Ended | 拒 `Ended` | T2b.ended | 无 | 无 | 真实 |

### `ModelDone`：T3（`t3_model_done` ↔ `src/decide/model.rs`，向量 `vectors/t03_model_done.json`；走 U 的在 `vectors/u_stale_usage.json`（`u_stale_usage` ↔ `src/decide/mod.rs`）；来自运行时（CallModel 的回报））

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 接受 | T3.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Model | 接受 | T3.stale_epoch > U.usage | `Usage` | 无 | 真实 |
| Model | 接受 | T3.record > T3.tools | `AssistantMessage`、`Usage` | `Gate` | 真实 |
| Model | 接受 | T3.record > T3.owed > K3.prepare | `AssistantMessage`、`Usage` | `Prepare` | 真实 |
| Model | 接受 | T3.record > T3.owed > K3.budget_cost | `AssistantMessage`、`Usage`、`Suspended{Budget{Cost}}` | 无 | 真实 |
| Model | 接受 | T3.record > T3.idle | `AssistantMessage`、`Usage` | 无 | 真实 |
| AwaitApproval | 接受 | T3.stale_phase > U.usage | `Usage` | 无 | 合成 |
| Exec | 接受 | T3.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Stopped{Paused} | 接受 | T3.stale_epoch > U.usage | `Usage` | 无 | 真实 |
| Stopped{Paused} | 接受 | T3.not_owed > U.usage | `Usage` | 无 | 合成 |
| Stopped{Paused} | 接受 | T3.record > T3.paused | `AssistantMessage`、`Usage` | 无 | 真实 |
| Stopped{Budget} | 接受 | T3.stale_phase > U.usage | `Usage` | 无 | 合成 |
| Stopped{Interrupted} | 接受 | T3.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Ended | 拒 `Ended` | T3.ended | 无 | 无 | 真实 |

### `ModelFailed`：T4（`t4_model_failed` ↔ `src/decide/model.rs`，向量 `vectors/t04_model_failed.json`；走 U 的在 `vectors/u_stale_usage.json`（`u_stale_usage` ↔ `src/decide/mod.rs`）；来自运行时（CallModel 的回报））

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `Stale` | T4.stale_phase | 无 | 无 | 真实 |
| Idle | 接受 | T4.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Model | 拒 `Stale` | T4.stale_epoch | 无 | 无 | 真实 |
| Model | 接受 | T4.stale_epoch > U.usage | `Usage` | 无 | 真实 |
| Model | 接受 | T4.usage（有的话） > T4.force | `Usage` | `Prepare{force}` | 真实 |
| Model | 接受 | T4.usage（有的话） > T4.overflow | `Usage`、`Suspended{Interrupted{Failed{ContextOverflow}}}` | 无 | 真实 |
| Model | 接受 | T4.cancelled | `Suspended{Interrupted{Cancelled}}` | 无 | 真实 |
| Model | 接受 | T4.usage（有的话） > T4.failed | `Usage`、`Suspended{Interrupted{Failed{class}}}` | 无 | 真实 |
| AwaitApproval | 拒 `Stale` | T4.stale_phase | 无 | 无 | 合成 |
| AwaitApproval | 接受 | T4.stale_phase > U.usage | `Usage` | 无 | 合成 |
| Exec | 拒 `Stale` | T4.stale_phase | 无 | 无 | 真实 |
| Exec | 接受 | T4.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Stopped{Paused} | 拒 `Stale` | T4.stale_phase | 无 | 无 | 真实 |
| Stopped{Paused} | 接受 | T4.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Stopped{Budget} | 拒 `Stale` | T4.stale_phase | 无 | 无 | 合成 |
| Stopped{Budget} | 接受 | T4.stale_phase > U.usage | `Usage` | 无 | 合成 |
| Stopped{Interrupted} | 拒 `Stale` | T4.stale_phase | 无 | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T4.stale_phase > U.usage | `Usage` | 无 | 真实 |
| Ended | 拒 `Ended` | T4.ended | 无 | 无 | 真实 |

### `Gated`：T5（`t5_gated` ↔ `src/decide/gated.rs`，向量 `vectors/t05_gated.json`；来自运行时（Gate 的回报））

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `Stale` | T5.stale_phase | 无 | 无 | 合成 |
| Model | 拒 `Stale` | T5.stale_phase | 无 | 无 | 真实 |
| AwaitApproval | 拒 `Stale` | T5.stale_phase | 无 | 无 | 真实 |
| Exec | 拒 `Stale` | T5.stale_epoch | 无 | 无 | 真实 |
| Exec | 拒 `Unexpected` | T5.cover | 无 | 无 | 合成 |
| Exec | 接受 | T5.invalid（有的话） > T5.deny（有的话） > T5.ask | `ToolResult{Denied}`、`Suspended{Approval}` | 无 | 真实 |
| Exec | 接受 | T5.invalid（有的话） > T5.deny（有的话） > T5.wave | `ToolResult{Denied}`、`ToolStarted` | `Exec` | 真实 |
| Exec | 接受 | T5.none_left > K4.wait | 无 | 无 | 合成 |
| Exec | 接受 | T5.invalid（有的话） > T5.deny（有的话） > T5.none_left > K4.step > K3.prepare | `ToolResult{Denied}`、`ToolResult{Error}` | `Prepare` | 真实 |
| Exec | 接受 | T5.invalid（有的话） > T5.deny（有的话） > T5.none_left > K4.step > K3.budget_steps | `ToolResult{Denied}`、`ToolResult{Error}`、`Suspended{Budget{Steps}}` | 无 | 真实 |
| Exec | 接受 | T5.invalid（有的话） > T5.deny（有的话） > T5.none_left > K4.step > K3.budget_cost | `ToolResult{Denied}`、`ToolResult{Error}`、`Suspended{Budget{Cost}}` | 无 | 真实 |
| Stopped{Paused} | 拒 `Stale` | T5.stale_phase | 无 | 无 | 真实 |
| Stopped{Budget} | 拒 `Stale` | T5.stale_phase | 无 | 无 | 真实 |
| Stopped{Interrupted} | 拒 `Stale` | T5.stale_phase | 无 | 无 | 真实 |
| Ended | 拒 `Ended` | T5.ended | 无 | 无 | 真实 |

### `ToolDone`：T7（`t7_tool_done` ↔ `src/decide/tool_done.rs`，向量 `vectors/t07_tool_done.json`；走 U 的在 `vectors/u_stale_usage.json`（`u_stale_usage` ↔ `src/decide/mod.rs`）；来自运行时（Exec 的回报））

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 拒 `Stale` | T7.stale | 无 | 无 | 合成 |
| Idle | 接受 | T7.stale > U.usage | `Usage{call}` | 无 | 合成 |
| Model | 拒 `Stale` | T7.stale | 无 | 无 | 合成 |
| Model | 接受 | T7.stale > U.usage | `Usage{call}` | 无 | 合成 |
| AwaitApproval | 拒 `Stale` | T7.stale | 无 | 无 | 合成 |
| AwaitApproval | 接受 | T7.stale > U.usage | `Usage{call}` | 无 | 合成 |
| Exec | 拒 `Stale` | T7.stale | 无 | 无 | 合成 |
| Exec | 接受 | T7.stale > U.usage | `Usage{call}` | 无 | 合成 |
| Exec | 接受 | T7.usage（有的话） > T7.result > T7.exec > K4.wait | `Usage{call}`、`ToolResult{Ok}` | 无 | 真实 |
| Exec | 接受 | T7.usage（有的话） > T7.result > T7.exec > K4.gate | `Usage{call}`、`ToolResult{Ok}` | `Gate` | 真实 |
| Exec | 接受 | T7.result > T7.exec > K4.step > K3.prepare | `ToolResult{Ok}` | `Prepare` | 真实 |
| Exec | 接受 | T7.usage（有的话） > T7.result > T7.exec > K4.step > K3.budget_cost | `Usage{call}`、`ToolResult{Ok}`、`Suspended{Budget{Cost}}` | 无 | 真实 |
| Stopped{Paused} | 拒 `Stale` | T7.stale | 无 | 无 | 合成 |
| Stopped{Paused} | 接受 | T7.stale > U.usage | `Usage{call}` | 无 | 合成 |
| Stopped{Paused} | 接受 | T7.usage（有的话） > T7.result > T7.stopped | `Usage{call}`、`ToolResult{Ok}` | 无 | 真实 |
| Stopped{Budget} | 拒 `Stale` | T7.stale | 无 | 无 | 合成 |
| Stopped{Budget} | 接受 | T7.stale > U.usage | `Usage{call}` | 无 | 合成 |
| Stopped{Interrupted} | 拒 `Stale` | T7.stale | 无 | 无 | 合成 |
| Stopped{Interrupted} | 接受 | T7.stale > U.usage | `Usage{call}` | 无 | 合成 |
| Stopped{Interrupted} | 接受 | T7.usage（有的话） > T7.result > T7.stopped | `Usage{call}`、`ToolResult{Ok}` | 无 | 真实 |
| Ended | 拒 `Ended` | T7.ended | 无 | 无 | 真实 |

### `CustomEmit`：T15（`t15_custom_emit` ↔ `src/decide/custom.rs`，向量 `vectors/t15_custom_emit.json`；来自扩展）

| 阶段 | 结果 | 分支链 | 落的事件 | 发的 effect | 样本 |
|---|---|---|---|---|---|
| Idle | 接受 | T15.custom | `Custom` | 无 | 真实 |
| Model | 接受 | T15.custom | `Custom` | 无 | 真实 |
| AwaitApproval | 接受 | T15.custom | `Custom` | 无 | 真实 |
| Exec | 接受 | T15.custom | `Custom` | 无 | 真实 |
| Stopped{Paused} | 接受 | T15.custom | `Custom` | 无 | 真实 |
| Stopped{Budget} | 接受 | T15.custom | `Custom` | 无 | 真实 |
| Stopped{Interrupted} | 接受 | T15.custom | `Custom` | 无 | 真实 |
| Ended | 拒 `Ended` | T15.ended | 无 | 无 | 真实 |

## 分支说明

| 分支 | 规则 | 说明 | 有的话 |
|---|---|---|---|
| `K3.prepare` | K3 | 没超预算：发 Prepare{epoch, force=false, cuts} | 否 |
| `K3.budget_steps` | K3 | steps ≥ max_steps：落 Suspended{Budget{Steps}} | 否 |
| `K3.budget_cost` | K3 | cost_micros ≥ max_cost_micros：落 Suspended{Budget{Cost}} | 否 |
| `K4.wait` | K4 | 批没收尾、有 Running：什么都不发，等它们回来 | 否 |
| `K4.gate` | K4 | 批没收尾、没有 Running：发 Gate{epoch, 所有 Pending, approved} | 否 |
| `K4.step` | K4 | 批已收尾、owed：走 K3 | 否 |
| `K4.idle` | K4 | 批已收尾、不 owed：回 Idle，不发事 | 否 |
| `T1.ended` | T1 | 已结束 | 否 |
| `T1.dup` | T1 | request_id 见过：接受，不落事件 | 否 |
| `T1.inbound` | T1 | 落 Inbound | 否 |
| `T1.idle` | T1 | 之前是 Idle：接着走 K3 | 否 |
| `T1.queued` | T1 | 之前不是 Idle：只落这一条 | 否 |
| `T2.ended` | T2 | 已结束 | 否 |
| `T2.stale_phase` | T2 | 阶段不是 Model | 否 |
| `T2.stale_epoch` | T2 | epoch 对不上 | 否 |
| `T2.usage` | T2 | 带了用量：先落 Usage | 是 |
| `T2.bad_cut` | T2 | compaction.upto 不在 cuts 里：落 Suspended{Interrupted{Failed{Prepare, "compaction cut <upto> is not a legal cut"}}}，到此为止；注入的消息和压缩结果丢掉 | 否 |
| `T2.force_no_compaction` | T2 | force=true 却没带压缩结果：落 Suspended{Interrupted{Failed{ContextOverflow, "context overflow: compaction produced no result"}}}，到此为止，不调模型；注入的消息丢掉 | 否 |
| `T2.compacted` | T2 | 带了压缩结果：落 Compacted | 是 |
| `T2.injected` | T2 | 有注入：每条落一个 Inbound | 是 |
| `T2.budget_cost` | T2 | limits 里有花费上限且 cost_micros ≥ 它：落 Suspended{Budget{Cost}}，不发 CallModel | 否 |
| `T2.call_model` | T2 | 发 CallModel{epoch, upto=此刻最后一条 seq} | 否 |
| `T2b.ended` | T2b | 已结束 | 否 |
| `T2b.stale_phase` | T2b | 阶段不是 Model | 否 |
| `T2b.stale_epoch` | T2b | epoch 对不上 | 否 |
| `T2b.usage` | T2b | 带了用量：先落 Usage | 是 |
| `T2b.failed` | T2b | 落 Suspended{Interrupted{Failed{Prepare, message}}} | 否 |
| `T3.ended` | T3 | 已结束 | 否 |
| `T3.stale_phase` | T3 | 阶段不是 Model 也不是 Stopped{Paused} | 否 |
| `T3.stale_epoch` | T3 | epoch 对不上 | 否 |
| `T3.not_owed` | T3 | 不 owed | 否 |
| `T3.record` | T3 | 落 AssistantMessage（分配 CallId）和 Usage | 否 |
| `T3.paused` | T3 | 之前是 Stopped{Paused}：到此为止 | 否 |
| `T3.tools` | T3 | 有 ToolCall 块：发 Gate{epoch, 全部调用, approved=[]} | 否 |
| `T3.owed` | T3 | 没有 ToolCall、仍 owed：走 K3 | 否 |
| `T3.idle` | T3 | 没有 ToolCall、不 owed：回 Idle | 否 |
| `T4.ended` | T4 | 已结束 | 否 |
| `T4.stale_phase` | T4 | 阶段不是 Model | 否 |
| `T4.stale_epoch` | T4 | epoch 对不上 | 否 |
| `T4.usage` | T4 | 带了用量：落 Usage | 是 |
| `T4.force` | T4 | ContextOverflow 且这一步没压缩过：发 Prepare{epoch, force=true, cuts} | 否 |
| `T4.overflow` | T4 | ContextOverflow 且已压缩过：落 Suspended{Interrupted{Failed{ContextOverflow}}} | 否 |
| `T4.cancelled` | T4 | Cancelled：落 Suspended{Interrupted{Cancelled}} | 否 |
| `T4.failed` | T4 | 其余：落 Suspended{Interrupted{Failed{class, message}}} | 否 |
| `T5.ended` | T5 | 已结束 | 否 |
| `T5.stale_phase` | T5 | 阶段不是 Exec | 否 |
| `T5.stale_epoch` | T5 | epoch 对不上 | 否 |
| `T5.cover` | T5 | outcomes 没正好覆盖所有 Pending | 否 |
| `T5.invalid` | T5 | Invalid：落 ToolResult{Error} | 是 |
| `T5.deny` | T5 | Deny：落 ToolResult{Denied} | 是 |
| `T5.ask` | T5 | 剩下的有 Ask：落 Suspended{Approval{asks}}，什么都不开始 | 否 |
| `T5.wave` | T5 | 没有 Ask、有放行：按 W 取第一波，落 ToolStarted（grant.by：在 batch.approved 里是 Approval，否则 Rule；reason 取 Allow{reason}），发 Exec | 否 |
| `T5.none_left` | T5 | 一个都不剩：走 K4 | 否 |
| `T6.ended` | T6 | 已结束 | 否 |
| `T6.not_awaiting` | T6 | 不在 AwaitApproval | 否 |
| `T6.stale` | T6 | of 不等于当前 susp_seq | 否 |
| `T6.bad_decisions` | T6 | decisions 没正好覆盖 asks | 否 |
| `T6.resumed` | T6 | 落 Resumed{Approval} | 否 |
| `T6.denied` | T6 | 被否的：每个落 ToolResult{Denied} | 是 |
| `T7.ended` | T7 | 已结束 | 否 |
| `T7.stale` | T7 | 该调用不是 Running | 否 |
| `T7.usage` | T7 | 带了用量：落 Usage{call} | 是 |
| `T7.result` | T7 | 落 ToolResult | 否 |
| `T7.exec` | T7 | 之前是 Exec：走 K4 | 否 |
| `T7.stopped` | T7 | 之前不是 Exec（停着）：只落结果，不发事 | 否 |
| `T9.ended` | T9 | 已结束 | 否 |
| `T9.paused` | T9 | Model 或 Exec：落 Suspended{Paused}，不发事 | 否 |
| `T9.nothing_running` | T9 | Idle 或 AwaitApproval | 否 |
| `T9.already_stopped` | T9 | 已停 | 否 |
| `T10.ended` | T10 | 已结束 | 否 |
| `T10.skipped` | T10 | 每个 Pending 落 ToolResult{Skipped} | 是 |
| `T10.cancelled` | T10 | Model、Exec 或 Stopped{Paused}：落 Suspended{Interrupted{Cancelled}}，发 Abort | 否 |
| `T10.nothing_running` | T10 | Idle 或 AwaitApproval | 否 |
| `T10.already_stopped` | T10 | Stopped{Budget} 或 Stopped{Interrupted} | 否 |
| `T11.ended` | T11 | 已结束 | 否 |
| `T11.skipped` | T11 | 每个 Pending 落 ToolResult{Skipped} | 是 |
| `T11.unknown` | T11 | 每个 Running 落 ToolResult{Unknown} | 是 |
| `T11.end` | T11 | 落 Ended，发 Abort | 否 |
| `T12.ended` | T12 | 已结束 | 否 |
| `T12.need_budget` | T12 | Stopped{Budget} | 否 |
| `T12.nothing` | T12 | 没停（含 AwaitApproval） | 否 |
| `T12.resumed` | T12 | Stopped{Paused} 或 Stopped{Interrupted}：落 Resumed{Continue}，走 K4 | 否 |
| `T13.ended` | T13 | 已结束 | 否 |
| `T13.nothing` | T13 | 不在 Stopped{Budget} | 否 |
| `T13.need_budget` | T13 | 新上限还是不够走一步 | 否 |
| `T13.resumed` | T13 | 落 Resumed{Budget}，走 K4 | 否 |
| `T14.ended` | T14 | 已结束 | 否 |
| `T14.unknown` | T14 | 每个 Running 落 ToolResult{Unknown} | 是 |
| `T14.crashed` | T14 | 之前是 Model 或 Exec：落 Suspended{Interrupted{Crashed}} | 否 |
| `T14.quiet` | T14 | 之前不是 Model、Exec：不落 Suspended | 否 |
| `T15.ended` | T15 | 已结束 | 否 |
| `T15.custom` | T15 | 落 Custom | 否 |
| `U.usage` | U | 被规则以 Stale 拒绝、且带用量：改为接受，只落一条 Usage（ToolDone 的带 call），不发事，阶段和 epoch 不动 | 否 |
```

## 拒绝码全表 {#reject}

| 码 | 含义 | 哪条规则给出 |
|---|---|---|
| `Ended` | 会话已经结束（落过 `Ended`），之后任何输入都拒 | T1、T2、T2b、T3、T4、T5、T6、T7、T9、T10、T11、T12、T13、T14、T15（每条规则的第一项检查） |
| `StaleApproval` | 批准对应的不是当前这次停下：`of` 不等于 `susp_seq` | T6 |
| `BadDecisions` | `decisions` 没正好覆盖被问到的调用（有重复，或集合不等） | T6 |
| `NotAwaitingApproval` | 现在不在等批准 | T6 |
| `NothingToResume` | 没有可以继续的：T12 时没停（含 `AwaitApproval`）；T13 时不在 `Stopped{Budget}` | T12、T13 |
| `NothingRunning` | 没有在跑的事，不用停：阶段是 `Idle` 或 `AwaitApproval` | T9、T10 |
| `AlreadyStopped` | 已经停了：T9 时是任何 `Stopped`；T10 时是 `Stopped{Budget}` 或 `Stopped{Interrupted}` | T9、T10 |
| `NeedBudget` | 预算不够：T12 时停在预算上（要用 `Resume{Budget}`）；T13 时新上限还是不够走一步 | T12、T13 |
| `Stale` | 回报对不上：阶段不对、epoch 不对、T3 不欠模型调用、T7 调用不是 `Running`。带用量的按 U 改为接受 | T2、T2b、T3、T4、T5、T7 |
| `Unexpected` | `Gated.outcomes` 没正好覆盖所有 `Pending` 调用（有重复，或集合不等） | T5 |

- 规则 T1、T11、T14、T15 只会拒 `Ended`。
- 拒绝码在 JSON 里写成字符串，例如 `{"rejected":"Stale"}`。

## 不变量 I1–I14 {#invariants}

结论：14 条不变量的原文在 `docs/02-architecture.md` 第 3 节 3.10。下表每条一句话，加上由哪类测试守着。“向量”= 规则向量文件（`run_decide_vectors`）；“golden”= `golden/v1/` 的重放；“模拟”= `tests/sim.rs`（本节下面写怎么做）。

| 编号 | 一句话 | 由哪类测试守着 |
|---|---|---|
| I1 | 没有落盘的 `ToolStarted` 就没有执行 | 模拟（每个 `Exec` 之前日志里已有它的 `ToolStarted`）；向量（T5 先落 `ToolStarted` 再发 `Exec`） |
| I2 | 一个调用最多开始一次 | 模拟 |
| I3 | 恢复之后，每个已开始没结果的调用恰好有一条 `Unknown`，而且不重跑 | 模拟（崩溃点）；向量 `t14_recover.json`、`prd.json` 的 PROOF-02 |
| I4 | 一次批准只生效一次；旧的 `susp_seq` 无效 | 模拟；向量 `t06_resume_approval.json`、`prd.json` 的 AUTH-07 |
| I5 | 增量折叠的状态 = 从头重放的状态；`decide` 只是（状态、输入、时间）的函数 | 模拟（每步重放比对、同一输入 decide 两次比对）；golden（`state`）；编译期（`decide` 只拿 `&State`） |
| I6 | 把所有内容换成占位符，状态不变；状态里不放出错文字，没有例外 | 模拟（每次运行末尾、每次崩溃后，和 golden 日志各做一次占位替换）；编译期（`State` 里没有内容字段，`StopCause` 不带出错文字） |
| I7 | 每次调模型发出去的视图，等于上一次发出去的视图加上中间新增的内容（压缩那一次除外） | 模拟 |
| I8 | seq 连续 | 模拟；向量（期望事件的 seq）；golden（`read_log` 查 seq 从 1 起连续） |
| I9 | 下一次调模型之前，上一条助手消息里的每个工具调用恰好有一条结果 | 模拟；向量 `view.json` |
| I10 | 落了 `Suspended` 或 `Ended` 之后、对应的 `Resumed` 之前，不发新的 `Prepare`、`CallModel`、`Gate`、`Exec`（`Abort` 不算；`Paused` 时已经在途的照常收尾） | 模拟；向量（T9、T3.paused、T7.stopped、T10、T11 的期望 effect） |
| I11 | `Compacted.upto` 一定是当时的合法切点 | 模拟（只凭日志独立算切点）；向量 `t02_prepared.json` 的 T2.bad_cut |
| I12 | 发给模型的视图不以助手消息结尾，也没有“有调用没结果”的助手消息 | 模拟；向量 `view.json` |
| I13 | 不卡死：没有死锁；任何可达状态，不再给调用方输入、只等在途的回报时，设了步数上限就在有限步内停稳；只设花费上限时，只有每一步都记到正的花费才保证停稳；两个都没设时，停不停取决于模型；停稳分好状态和被叫停的状态两类 | 模拟（每次运行末尾的收尾） |
| I14 | 会话没 `Ended` 时，每个带用量的回报恰好落一条 `Usage`；`Ended` 之后才回来的、进程崩溃时还在途的记不到 | 模拟（逐步数 `Usage`、影子合计）；向量 `u_stale_usage.json`；golden `stale_usage` |

- I13 的两类：好状态 = `Idle`、`AwaitApproval`、`Stopped{Budget}`、`Stopped{Interrupted{Failed}}`、`Ended`；被叫停的状态 = `Stopped{Paused}`、`Stopped{Interrupted{Cancelled}}`、`Stopped{Interrupted{Crashed}}`。没有 `Cancel`、没有崩溃的运行只会停在好状态；被叫停的状态再给一个 `Resume{Continue}`，只等回报又能走到好状态。

### 模拟测试 sim.rs 怎么写 {#sim}

结论：`crates/agent-kernel/tests/sim.rs` 自带固定种子的随机数和一个模拟的运行时，在“随机输入 × 崩溃点”下跑 Rust 实现，每步查 I1–I12、I14，每次运行末尾查 I13 和 I6。它查的是 Rust 实现自己的性质；`vectors/random.json` 是参考模型给的深层数据，两者互补。

文件和入口：

1. 只用 `agent_kernel` 的公开接口（`use agent_kernel::*;`，例如 `decide`、`evolve`、`view`、`conflicts`、`State`、`Input`、`Event`、`EventBody`、`Effect`、`Step`、`Reject`、`Block`），和 `tests/common/mod.rs` 的 `fold`、`list_data`、`read_text`、`read_log`（文件开头写 `mod common;`）。不加依赖。
2. 五个测试函数：
   - `#[test] fn sim_fixed_seeds()`：种子 1 到 300 各跑一次运行。
   - `#[test] fn i6_golden_placeholders()`：对 `golden/v1/` 的每份日志做一次 I6 检查（见下面 I6）。
   - `#[test] fn approval_crash_before_commit_is_not_duplicate()`：从 `approval_exec` golden 起步，批准在落盘前崩溃后，同一个批准重答被接受且不报重复批准。
   - `#[test] fn approval_crash_after_commit_is_rejected()`：从 `approval_exec` golden 起步，批准在落盘后崩溃，`approved_ofs` 已记下，同一个批准重答被内核拒绝。
   - `#[test] fn sim_seed_407()`：F06 的回归种子，跑种子 407 的一次运行。
3. 出错时 `panic!`，消息原文格式：`seed <种子> step <步号>: <检查名>: <说明>`，检查名是 `I1` 到 `I14`，或下面“逐步检查”表里的 `END`、`ONE_RESULT`、`RID`、`GATE_CALLS`、`CONFLICT`、`EPOCH_OF`；收尾里的“卡住”“太长”记在 `I13` 名下。

随机数（SplitMix64，自己写，不用别的包）：

```rust
struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn below(&mut self, n: u64) -> u64 { self.next() % n }       // n > 0
    fn chance(&mut self, pct: u64) -> bool { self.below(100) < pct }
}
```

一次运行里模拟的运行时持有：`rng = Rng(种子)`；`log: Vec<Event>`；`state: State`（逐条 `evolve` 得到）；`inflight: Vec<(Effect, bool)>`（发出去还没回的事，`bool` 是“已被 Abort”）；`now: u64`，从 `1_700_000_000_000` 起，每次 `decide` 前加 1；`shadow_cost: u64`；`had_cancel`、`had_crash` 两个标记；`recovered: BTreeSet<CallId>`；`approved_ofs: BTreeSet<Seq>`；`prev_call_model: Option<(Seq, serde_json::Value)>`；`concurrency: BTreeMap<CallId, Concurrency>`（每个开始了的调用的并发类别）。

用量的写法：`u(c)` = `Usage { model: "m", served_by: "m", input_tokens: 10, output_tokens: 5, cache_read: 0, cache_write: 0, context_used: 15, context_window: 1000, cost_micros: c, call: None }`。

一次运行：

1. 开头：直接造第 1 条事件 `SessionStarted{session: "s1", root: "/work", names: {model "m", effort None, env "local", compactor "summary", tools ["read","edit"], extensions [], profile "default", role None}, limits: {max_steps: Some(2 + below(4)), max_cost_micros: Some(50 + below(200))}, labels: 空}`，seq 1，`at_ms = now`；推进 `log`，`state = evolve(State::new(), &它)`。
2. 走 `10 + below(61)` 步。每一步按顺序判断：
   1. `inflight` 不空且 `chance(60)`：取 `inflight[below(len)]` 移出来，按下面“回报怎么造”造输入，交给“走一步”。
   2. 否则这次运行崩溃少于 3 次且 `chance(4)`：崩溃（崩溃点 P2，见下）。
   3. 否则：按下面“调用方输入怎么造”造一个输入，交给“走一步”。
3. 走完之后做“收尾”（I13）和 I6 检查。

调用方输入怎么造（`r = below(100)`）：

| `r` | 输入 |
|---|---|
| 0–34 | `Send{inbound: {origin: User, content: [Text "u"], labels: 空}, request_id}`；`request_id` 一半是 `None`，一半是 `Some(format!("r{}", 1 + below(3)))` |
| 35–49 | `Resume{Continue}` |
| 50–59 | `Resume{Budget{limits}}`：`chance(25)` 时 `limits` = 当前的 `state.limits`（多半是 `NeedBudget`）；否则 `max_steps = Some(state.steps + 1 + below(3))`、`max_cost_micros = Some(state.cost_micros + 50 + below(100))` |
| 60–79 | `Resume{Approval{of, decisions}}`：阶段是 `AwaitApproval{susp_seq}` 时，`chance(20)` 用过期的 `of`（`approved_ofs` 不空就用其中最大的，空就用 `susp_seq.saturating_sub(1)`），否则用 `susp_seq`；不在等批准时用 `approved_ofs` 里最大的那个（没有就用 1）。`decisions`：对 `state.batch` 的每个 `asks`（没有就是空），`chance(70)` 是 `Approve{edited_args: 一半 None，一半 Some(json!({"x":1}))}`，否则 `Reject{note: 一半 Some("no")，一半 None}`；再 `chance(10)` 时去掉最后一条（造 `BadDecisions`） |
| 80–87 | `Cancel{Graceful}`，`had_cancel = true` |
| 88–95 | `Cancel{Now}`，`had_cancel = true` |
| 96–99 | `Cancel{End}` |

回报怎么造（按发出去的 effect，`aborted` 是它的标记）：

| effect | 回报 |
|---|---|
| `Prepare{epoch, force, cuts}` | `chance(85)`：`Prepared{epoch, force, injected, compaction, usage}`。`compaction`：`force` 时，`cuts` 不空就是最后一个切点，空就是 `None`；不 `force` 时 `chance(15)` 才带：`cuts` 不空且不 `chance(10)` 就取 `cuts[below(len)]`，否则 `upto = 0`（永远不合法）；`summary: [Text "sum"]`，`labels` 空。`injected`：`chance(15)` 时一条 `{origin: Extension{name: "ext"}, content: [Text "inj"], labels: 空}`，否则空。`usage`：带了 `compaction` 就 `Some(u(1 + below(10)))`，否则 `chance(20)` 才带。其余 15%：`PrepareFailed{epoch, message: "hook failed", usage: 一半 Some(u(1 + below(10)))、一半 None}` |
| `CallModel{epoch, upto}` | 没被 Abort 时 `chance(80)`、被 Abort 时 `chance(50)`：`ModelDone{epoch, upto, content, stop, usage: u(1 + below(30)), model: "m", served_by: "m", labels: 空}`。`content` 是 `[Text "a"]` 加 k 个 `ToolCall{id: "p<i>", name: "t", args: {}, raw: None}`（i 从 0 起），`r = below(100)`：0–49 → k=0，50–79 → k=1，80–94 → k=2，95–99 → k=3；`stop` 是 k>0 时 `ToolUse`，否则 `EndTurn`。否则 `ModelFailed{epoch, class, message: "model error", usage: 一半 Some(u(1 + below(10)))、一半 None}`：被 Abort 的 `class` 是 `Cancelled`；没被 Abort 的 `r = below(100)`：0–39 `ContextOverflow`，40–79 `Transient`，80–84 `Overloaded`，85–89 `Auth`，90–94 `Invalid`，95–99 `Refused` |
| `Gate{epoch, calls, approved}` | `Gated{epoch, outcomes}`：对 `calls` 的每个调用 `r = below(100)`：0–54 `Allow{info: {concurrency, effect: ReadOnly, paths: 空, summary: "s"}, reason: "ok"}`（`concurrency`：`r2 = below(100)`，0–49 `Shared`，50–79 `Exclusive`，80–99 `Keyed{key: "k"}`）；55–64 `Deny{reason: "no"}`；65–89 `Ask{reason: "ask", summary: "s"}`；90–99 `Invalid{error: "bad"}`。调用在 `approved` 里而抽到 `Ask` 的，改成 `Allow{info: 和 Allow 一样抽一个, reason: "ask"}`（运行时闸门的规矩）。`chance(50)` 时把 `outcomes` 倒过来；`chance(5)` 时把第一条再复制一份加在末尾（合成的坏覆盖）：这一步期望拒 `Unexpected`，之后把同一个 `Gate`（标记不变）放回 `inflight` 末尾，下次照常回答，否则会话会卡在 `Exec` |
| `Exec{call}` | `ToolDone{call, outcome, usage: chance(20) 时 Some(u(1 + below(5)))，否则 None}`。被 Abort 且 `chance(50)`：`Unknown{note: ""}`；否则 `r = below(100)`：0–69 `Ok{content: [Text "r"], labels: 空}`，70–84 `Error{content: [Text "e"]}`，85–99 `Unknown{note: "lost"}` |

走一步（输入 `input`）：

1. `now += 1`；`before = state.clone()`；`step = decide(&state, input.clone(), now)`；再算一次 `decide(&state, input.clone(), now)`，必须和 `step` 相等，`state` 必须仍等于 `before`（I5）。
2. 输入是 `Gated`：把每个 `Allow` 的调用和它的 `info.concurrency` 记进 `concurrency` 表。
3. 在副本上算“写完之后”：`log2` = `log` 加上 `step` 的事件（拒绝时没有事件）；`state2` = 从 `state` 起对这些事件逐条 `evolve`。对 `step`、`log2`、`state2` 做“逐步检查”（下面）。逐步检查不管这一步之后会不会崩溃，都照这样查。I4 的记账例外，见 I4 一行。
4. `step` 是 `Accepted` 且至少有一条事件或一个 effect 时，抽崩溃点 `r = below(100)`：
   - `r < 3`：崩溃点 P0（落盘之前）。事件和 effect 都丢掉，`log`、`state` 不变，然后崩溃。
   - `r < 6`：崩溃点 P1（落盘之后、动手之前）。`log = log2`、`state = state2`，effect 丢掉，然后崩溃。
   - 否则：正常。`log = log2`、`state = state2`，再放 effect（第 6 步）。
   拒绝、或接受但什么都没产生的，不抽崩溃点，`log`、`state` 不变。
5. 写了日志之后（P1 或正常）：`fold(&log)` 必须等于 `state`（I5）。这一步的输入是带用量的回报，`shadow_cost = shadow_cost.saturating_add(用量的 cost_micros)`；然后 `state.cost_micros == shadow_cost`（I14）。P0 时不加。
6. 放 effect（只有正常的步）：按顺序处理。`Abort` 不进 `inflight`，把 `inflight` 里现有的每一项标成“已被 Abort”。别的进 `inflight` 末尾（标记为假）。`CallModel` 进 `inflight` 之前先做下面 I12、I9、I7 的检查。

崩溃（P0、P1 由“走一步”触发；P2 是第 2 步里直接抽到的，这时 `inflight` 里的事都在途）：

1. `had_crash = true`；清空 `inflight`。
2. `state = fold(&log)`；必须等于崩溃前逐条折叠得到的 `state`（P0 时 `state` 没有吸收丢掉的事件，同样相等）（I5）。
3. 记下 `running` = `state.batch` 里 `Running` 的调用。
4. 对 `Recover` 走一步（这一步不抽崩溃点，按正常的步写日志）。检查 I3：这一步的事件里，`running` 的每个调用恰好有一条 `ToolResult{status: Unknown}`，不多不少；把它们加进 `recovered`。
5. 做一次 I6 检查。

逐步检查（每一步都查；`events`、`effects` 是 `step` 的内容；“日志”指 `log2`，“写完之后的状态”指 `state2`）：

| 检查 | 怎么查 |
|---|---|
| `END` | `before` 的阶段是 `Ended` → `step` 必须是 `Rejected(Ended)` |
| I8 | `events` 的 seq 从 `before.last_seq + 1` 起连续；每条 `v == LOG_VERSION`、`at_ms == now` |
| I1 | `effects` 里每个 `Exec{call}`：日志里已有这个调用的 `ToolStarted` |
| I2 | 每条 `ToolStarted{call}` 写进日志时，日志里之前没有这个调用的 `ToolStarted` |
| `ONE_RESULT` | 每条 `ToolResult{call}` 写进日志时，日志里之前没有这个调用的 `ToolResult` |
| I3 | `effects` 里没有 `Exec{call}` 指向 `recovered` 里的调用；`events` 里没有 `ToolStarted` 指向它们 |
| I4 | 输入是 `Resume{Approval{of}}` 且被接受：`before` 的阶段是 `AwaitApproval{susp_seq: of}`，`of` 不在 `approved_ofs` 里；落盘之后（P1 或正常）才把 `of` 加进去，P0 不加 |
| I10 | 按顺序走 `before` 的停止状态和 `events`：落了 `Suspended` 或 `Ended` 就算“停着”，落了 `Resumed` 就不算；“停着”时落 `ToolStarted` 是违规。走完 `events` 之后仍“停着”，`effects` 里只许有 `Abort`。`before` 是否停着：阶段是 `AwaitApproval`、`Stopped`、`Ended` 就是 |
| I14 | 输入是带用量的回报（`ModelDone`，或 `usage` 为 `Some` 的 `Prepared`、`PrepareFailed`、`ModelFailed`、`ToolDone`）且 `before` 不是 `Ended`：`step` 必须是 `Accepted`，`events` 里恰好一条 `Usage`，它的 `cost_micros` 等于输入的；`ToolDone` 的 `call` 等于这次的调用。别的输入：`events` 里没有 `Usage` |
| I11 | 每条 `Compacted{upto}`：用它之前的日志独立算合法切点（算法见下），`upto` 必须在里面 |
| `RID` | 每个 `request_id` 在日志里最多出现在一条 `Inbound` 里 |
| `GATE_CALLS` | `effects` 里每个 `Gate{calls}`：等于 `state2.batch` 里 `Pending` 的调用，批里的顺序 |
| `CONFLICT` | `state2.batch` 里 `Running` 的调用两两 `conflicts(..)` 为假（并发类别取 `concurrency` 表） |
| `EPOCH_OF` | `state2` 的阶段是 `Stopped{Budget}` 或 `Stopped{Interrupted}`：日志里 seq 为 `state2.epoch` 的事件是 `Suspended`，原因对得上（`Budget` 的 `kind` 相同；`Interrupted` 去掉出错文字后等于 `StopCause`） |

`CallModel{epoch, upto}` 放进 `inflight` 之前：

1. I12：`upto` 等于日志最后一条的 seq。`v = serde_json::to_value(view(&log, upto))`，`v` 的最后一项的 `type` 不是 `"Assistant"`。
2. I9：`v` 里每个 `Assistant`，取它 `content` 里 `ToolCall` 块的 `id`（k 个），紧跟在它后面的 k 项必须都是 `ToolResult`，`call` 依次等于这些 `id`。
3. I7：`prev_call_model` 是 `Some((p, pv))`，且日志里没有 seq 落在 `(p, upto]` 的 `Compacted`：`pv` 必须是 `v` 的前缀（逐项相等）。然后 `prev_call_model = Some((upto, v))`。

只凭日志算合法切点（I11 用，不看 `State`）：从头扫到 `Compacted` 之前，维护 `last_inbound`、`last_upto`、`open`（最近一条带调用的助手消息里还没结果的调用）、`cuts`：

1. `Inbound` → `last_inbound = seq`。
2. `AssistantMessage{upto}` → `last_upto = upto`；有 `ToolCall` 块就 `open` = 这些 id；没有且 `last_inbound <= upto` 就把 `seq` 加进 `cuts`。
3. `ToolResult{call}` → 从 `open` 里去掉 `call`；`open` 因此变空、且 `last_inbound <= last_upto` 就把 `seq` 加进 `cuts`。
4. `Compacted{upto}` → `cuts` 只留大于 `upto` 的。

收尾（I13，每次运行走完随机步之后）：

1. 只回报，不再给调用方输入：`inflight` 不空就取第一项（先发的先回），按“正常结果”造回报，走一步（不抽崩溃点）。正常结果：`Prepare` → `Prepared{epoch, force, injected: 空, compaction: force 且 cuts 不空时取最后一个切点、否则 None, usage: None}`；`CallModel` → `ModelDone{epoch, upto, content: [Text "a"], stop: EndTurn, usage: u(1), model: "m", served_by: "m", labels: 空}`；`Gate` → 每个调用 `Allow{info: {concurrency: Shared, effect: ReadOnly, paths: 空, summary: "s"}, reason: 在 approved 里是 "ask"、否则 "ok"}`，按 `calls` 的顺序；`Exec` → `ToolDone{Ok{[Text "r"], 空}, usage: None}`。
2. `inflight` 空了就看阶段：
   - 好状态（`Idle`、`AwaitApproval`、`Stopped{Budget}`、`Stopped{Interrupted{Failed}}`、`Ended`）→ 通过。
   - 被叫停的状态（`Stopped{Paused}`、`Stopped{Interrupted{Cancelled}}`、`Stopped{Interrupted{Crashed}}`）→ `had_cancel` 和 `had_crash` 都为假时违规（“没有 Cancel、没有崩溃的运行只会停在好状态”）。否则对 `Resume{Continue}` 走一步，再回到第 1 步收尾，这一轮必须停在好状态。
   - 别的阶段（`Model`、`Exec`）→ 违规，说明写“卡住”。
3. 一共回报了 200 次还没停稳 → 违规，说明写“太长”。

I6（占位替换）：

1. 把日志逐条 `serde_json::to_value`，按下面的规矩换内容，再读回 `Event`：
   - `content`、`summary` 里的每个块：`ToolCall` 留 `type`、`id`、`name`，`args` 换成 `null`，去掉 `raw`；别的块换成 `{"type":"Gone","reason":"Erased"}`。块的个数不变。
   - `Custom.data` 换成 `null`。
   - `Suspended` 里 `Interrupted{Failed{message}}` 的 `message` 换成 `""`。
2. `fold(换过的日志)` 必须等于 `fold(&log)`，整个状态逐字段比。
3. 对两份状态各 `decide` 三个固定输入（`Recover`、`Resume{Continue}`、`Cancel{Now}`，同一个 `now`），结果必须相等。
4. `i6_golden_placeholders`：`for name in list_data("golden/v1", "jsonl")`（返回带扩展名的文件名，例如 `chat_plain.jsonl`），`let rel = format!("golden/v1/{name}")`，`let text = read_text(&rel).unwrap_or_else(|err| panic!("{err}"))`，`let (log, problems) = read_log(&rel, &text)`，`problems` 必须为空；再对 `log` 做第 1–3 步。

容易错的地方：

- 生成器只造运行时按规矩会造的回报，外加两样合成的：过期的批准（`StaleApproval`）和坏覆盖（`Unexpected`）。`ModelFailed{Cancelled}` 只给被 Abort 的模型调用，否则“没有 Cancel 的运行只停在好状态”这条会误报。
- 每个发出去的 effect 恰好回一次，被 Abort 的也回；崩溃时在途的全部丢掉，从不送达。
- 测试文件不在 `src/` 里，可以用 `std`、下标、`panic!`。
