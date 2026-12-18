# evolve 表

> 由 `model/gen_tables.py` 从参考模型 `model/kernel_model.py` 的 `evolve` 生成，别手改。

## 怎么读

1. 每行是一条事件折叠时走的分支组合（`evolve` 里记下的标签，按走的先后）。
2. “改的字段”是语料里这种组合真的改过的状态字段（折叠前后逐字段比）。`last_seq` 每条事件都改。
3. 有的字段在样本里刚好没变（例如本来就是那个值），所以“改的字段”是见到的并集，规则以“说明”为准。
4. 语料：20498 个状态。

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
