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
9. 语料：20568 个状态，879447 次 decide，236 种（输入、阶段、分支链）。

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
| `ModelDone` | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T3.tools、K3.prepare、K3.budget_steps、K3.budget_cost、T3.idle | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T3.paused | `Stale`；带用量走 U | `Stale`；带用量走 U | 拒 `Ended` |
| `ModelFailed` | `Stale`；带用量走 U | `Stale`；带用量走 U<br>接受：T4.force、T4.cancelled、T4.failed | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | `Stale`；带用量走 U | 拒 `Ended` |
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
| Model | 接受 | T3.record > T3.owed > K3.budget_steps | `AssistantMessage`、`Usage`、`Suspended{Budget{Steps}}` | 无 | 真实 |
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
