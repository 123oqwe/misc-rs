# 内核参考模型（`docs/02-architecture.md` 第 3 节）

结论：模型只有一种模式，照 `docs/02-architecture.md` 第 3 节写（v2.1：含 `GrantBy = Rule | Approval`、`StopCause`、`Status::Interrupted{cause, of}`、T2 的新顺序、`PrepareFailed.usage`、规则 U、I14）。穷举器在这一版上查到 0 条违规、0 个卡死状态。向量、golden 日志和两张表都由这里的脚本生成，可以重跑，结果确定。

权威顺序（第 16 节 SP2）：向量和 golden 日志 > 本模型 > `02-kernel-rules.md` 的文字。三者不一致算 spec 的 bug。

## 1. 文件

| 文件 | 是什么 |
|---|---|
| `kernel_model.py` | 内核的可执行模型：`State`（3.6）、`evolve`、`status`、`decide`（K1–K4、T1–T16、W、U）、`view`（VW1–VW8）、`truncate`（`03-kernel-view.md` 的截断步骤）。一条规则一个函数，函数名和 Rust 文件的对应写在文件头 |
| `explore.py` | 穷举器：模拟运行时的驱动，每一步查不变量（见第 3 节）。有界广度搜索 + 收尾抽查 + 带种子的随机运行 |
| `corpus.py` | 样本收集：有界广度搜索，每个状态试真实输入和合成输入，按（输入、阶段、分支链）归桶。给下面两个生成器用 |
| `gen_vectors.py` | 生成 `crates/agent-kernel/tests/data/vectors/` 下的全部向量 |
| `gen_tables.py` | 生成 `docs/04-spec/_generated/transition_table.md` 和 `evolve_table.md` |
| `gen_golden.py` | 生成 `crates/agent-kernel/tests/data/golden/v1/` 下的 golden 日志 |

只用 python3 标准库，不用装任何东西。

## 2. 怎么跑

在 `repo/model/` 目录下（`-B`：不在仓库里留 `__pycache__`）：

```
taskpolicy -b nice -n 19 python3 -I -B explore.py --quick     # 冒烟，5–20 秒
taskpolicy -b nice -n 19 python3 -I -B explore.py             # 完整运行，墙上时间上限 570 秒
taskpolicy -b nice -n 19 python3 -I -B gen_vectors.py         # 约 1.5 分钟
taskpolicy -b nice -n 19 python3 -I -B gen_tables.py          # 约 1.5 分钟
taskpolicy -b nice -n 19 python3 -I -B gen_golden.py          # 不到 1 秒
```

1. 生成器默认写到脚本目录的上一级（也就是 `repo/`）；换地方用 `--repo <仓库根目录>`。
2. `explore.py` 默认把结果写到脚本旁边的 `results_full.json`（`--quick` 是 `results_quick.json`）；用 `--json <文件>` 换地方。别把结果文件提交进仓库。
3. 资源限制写死在 `explore.py` 里：单进程，不用 multiprocessing；每 2000 个状态用 `resource.getrusage` 查一次自己的内存，超过 `--mem-mb`（默认 700）就保存进度、退出码 3；整次运行墙上时间不超过 `--max-seconds`（默认 570）。`corpus.py` 也有同样的内存上限。
4. `explore.py` 的退出码：0 没有违规；1 有违规或卡死；3 因内存上限提前退出。
5. `gen_vectors.py` 覆盖不全（有格子或分支没有向量）时退出码 1，并打印缺的是哪些。
6. `gen_vectors.py` 生成每条 view 向量时自检，和运行器 `run_view_vectors` 同一条规则：日志里有 seq 不超过 `upto` 的 `Compacted` 时，用从 seq 等于 `k + 1` 的那条起的后缀再算一遍（`k` 是最后一条这样的 `Compacted` 的 `upto`），和整段算出的视图不同就抛错停下（退出码 1），错误信息里带着那条向量。

## 3. 穷举器查什么

驱动严格照“decide → 落盘 → 折叠 evolve → effect 进在途”：

1. 在途的事以任意顺序、任意允许的结果回来；每个 effect 恰好回一次（R10），被 `Abort` 的也回（模型调用回 `ModelFailed{Cancelled}` 或照常回答，工具回自己的结果或 `Unknown`）。
2. 调用方任何时候都能 Send、Resume、Cancel；被拒的调用方输入不改任何东西。
3. 崩溃 = 丢掉全部在途 + 从日志重放 + 发 `Recover`。
4. 模拟的运行时照第 4 节做两件和内核数据有关的事：
   - 闸门执行器把批准过的调用按 `Allow` 算时，`reason` 填这一次钩子汇总出的 `Ask` 理由串，不去日志里找上一次的（R11 第 3 步；模拟的钩子每次都给 `ask`，所以 `grant` 是 `{by: Approval, reason: "ask"}`）。
   - 给批准时改过参数的调用造 `ToolDone` 时，落盘前加一句 `[The approver changed the arguments to: <json>]`（VW8），三种结果都加：`Ok`、`Error` 在 `content` 最前面加一个 `Text` 块；`Unknown{note}` 加在 `note` 最前面，后面跟 `\n` 再接原来的说明，原来的说明是空的就只有这一句。内核自己造的结果不加。`<json>` 是紧凑写法、每一层的键名按字典序、非 ASCII 字符原样，和 `serde_json::to_string` 的默认写法一样。

每一步查：

| 检查 | 违反时的意思 |
|---|---|
| I1 | 没有落盘的 `ToolStarted` 就发了 `Exec` |
| I2 | 一个调用开始了两次 |
| I3 | 恢复后已开始没结果的调用没有恰好一条 `Unknown`，或又被执行 |
| I4 | 一次批准生效两次，或旧的 `susp_seq` 被接受 |
| I5 | 增量折叠和从头重放不同；或 decide 改了输入的状态；或草稿状态和“输入状态折叠这些事件”不同（K1） |
| I6 | 把内容换成占位符（含出错信息）后状态变了。不排除任何字段 |
| I7 | 这次调模型的视图不是上次的视图加新内容（压缩那一次除外） |
| I8 | seq 不连续 |
| I9 | 调模型时有调用后面跟的不是它自己的结果 |
| I10 | 停着（落了 `Suspended` 或 `Ended` 之后、对应的 `Resumed` 之前）还发了新的 `Prepare`、`CallModel`、`Gate` 或 `Exec`（`Abort` 不算；`Paused` 时已经在途的照常收尾），或落了 `ToolStarted` |
| I11 | `Compacted.upto` 不是当时的合法切点（只凭日志独立判断，不看内核状态） |
| I12 | 发给模型的视图以助手消息结尾，或 `CallModel.upto` 不是最后一条 |
| I13 | 有可达状态停不稳。停稳分两类：好状态（`Idle`、等批准、`Stopped{Budget}`、`Stopped{Interrupted{Failed}}`、`Ended`）和被叫停的状态（`Stopped{Paused}`、`Stopped{Interrupted{Cancelled}}`、`Stopped{Interrupted{Crashed}}`，再给一个 `Resume{Continue}` 又能走到好状态）。广度搜索结束后在状态图上做反向可达性：每个展开过的状态不走 `Cancel`、崩溃这两种边都到得了好状态；“不再给调用方输入、只等在途的回报”这一半由下面的收尾抽查查 |
| I14 | 会话没 `Ended` 时，带用量的回报没有恰好落一条 `Usage`。两种查法：这一步落的 `Usage` 条数（带用量的回报 1 条，别的输入 0 条；带用量的回报被拒也算违规）；影子合计（每个送达时会话没 `Ended` 的带用量回报，把它的 `cost_micros` 加进去）每一步都要等于 `state.cost_micros`，崩溃重放后也要等于 |
| `EPOCH_OF` | 阶段是 `Stopped{Budget}` 或 `Stopped{Interrupted}` 时，`log[epoch]` 不是让它停下的那条 `Suspended`（种类、原因要对上，后面也没有别的 `Suspended`）。`Status::Interrupted.of` 就是这个 `epoch` |
| `GRANT` | `ToolStarted.grant` 不对：只凭日志和这次的 `Gated` 判，日志里有批准过它的 `Resumed{Approval}` 就该是 `Approval`，否则 `Rule`；`reason` 该是 `Gated` 里这个调用的 `Allow{reason}` |
| `ONE_RESULT` | 一个调用两条结果 |
| `RID` | 一个 `request_id` 落了两条 `Inbound` |
| `STALE` | 过期的回报（已被更新的同类 effect 或改 epoch 的事件取代）被接受；带用量的按 U 只落一条 `Usage`、不发事的除外 |
| `CONFLICT` | 两个冲突的调用同时在跑（W） |
| `WAVE_ORDER` | 前面的调用还没结果、也不在同一波，就开了后面的（W） |
| `BUDGET` | 步数用完还调模型，或预算超了还开新的一步（K3） |
| `END` | `Ended` 之后还有输入被接受 |
| `HANG` | 内核在等一个不会来的东西（没有在途的事能让它往前走） |
| `IDLE_WORK` | 回到 `Idle` 时还有没回答的输入、没收尾的批 |
| `V_HIDDEN` | 日志里的 `Inbound` 不在发给模型的视图里 |
| `GATE_CALLS` | `Gate.calls` 不是这一批全部 `Pending` 的调用 |
| `REPLAY` | 崩溃时从头重放的状态和崩溃前不同 |

收尾抽查（I13 的边界）：广度搜索被状态数上限截住时，没展开过的状态 I13 只按“能到”算。所以从这些状态里按固定种子（`--sample-seed`，默认 1）抽 `--sample` 个（默认每种配置 2000 个），不再给调用方输入，只让在途的事按“正常结果”回来（先发出的先回；`Prepare` 回不压缩的 `Prepared`，强制压缩有切点就切最后一个、没有就不压；`CallModel` 回不带调用的回答；`Gate` 全部 `Allow`；`Exec` 回 `Ok`），看能不能在有限步内停稳，一路照样查上面全部检查。停稳在好状态的记“好”；停稳在被叫停的状态的记“被叫停”，再给它一个 `Resume{Continue}`、接着只等回报，看能不能走到好状态。两样都做不到的记“卡住”（在途的事都回来了还停不稳）或“太长”（200 步还没停稳）。

检查本身用变异测试验过：往模型里放 31 种已知的错，每一种都被穷举器或向量抓到（变异脚本不进仓库）。其中 30 种穷举器抓得到（包括“`Stopped{Paused}` 时多发一个 `Gate`”，由 I10 抓到）；剩下一种只有向量抓得到：T2 失败时照落注入的消息（I1–I14 都不管这个，向量逐字比事件）。除了 I6 那一种（内容影响状态），其余 30 种都至少让一条向量或 golden 对不上。

## 4. 覆盖了什么（这一版跑出来的数字）

穷举器完整运行（`explore.py` 不带参数）：违规 0 种，卡死状态 0 个，总用时 525.0 秒，峰值内存 471MB。

| 配置 | 状态数（停因） | 展开 | 最深 | 完整展开到 | 用时 | 卡死（I13） | 重放和 I6 抽查 | 峰值内存 |
|---|---|---|---|---|---|---|---|---|
| wide（一批最多 2 个调用，闸门 4 种结果，各种失败、注入、崩溃、取消、结束会话各最多 1 次） | 300000（状态数上限） | 75971 | 8 | 第 6 层 | 45.6 秒 | 0 | 1520 次 | 448MB |
| deep（每批 2 个调用，闸门 3 种结果，不试失败、注入、结束会话，换来更深） | 300001（状态数上限） | 135349 | 13 | 第 11 层 | 79.3 秒 | 0 | 2707 次 | 471MB |

1. 两种配置都是被状态数上限截住的，不是走完了：wide 在第 6 层以内、deep 在第 11 层以内是完整的，更深的只展开了一部分。
2. 收尾抽查（种子 1，每种配置抽 2000 个没展开的状态）：wide 从 224029 个里抽（第 7 层 15 个、第 8 层 1985 个），1474 个停稳在好状态、526 个停稳在被叫停的状态；deep 从 164652 个里抽（第 12 层 1203 个、第 13 层 797 个），1518 个好、482 个被叫停。被叫停的再给一个 `Resume{Continue}` 后全部走到好状态。全部停稳，收尾最长 7 步，一路 0 违规，没有“卡住”和“太长”。
3. 随机运行：186538 次（种子 1 起，每次长 10–70 步），落盘事件 2329890 条，399.9 秒，0 违规。随机运行的次数由剩下的时间定，机器忙时少一些。
4. 冒烟（`--quick`）：30001 个状态，完整到第 6 层，抽查 200 个（129 个好、71 个被叫停，给 `Resume{Continue}` 后全好），随机 400 次，0 违规，4.1 秒，62MB。

向量（`gen_vectors.py`）：22 个文件共 750 条。语料：广度搜索展开 20498 个状态（见到 100003 个，停因状态数上限），decide 876734 次，232 种（输入、阶段、分支链）。

| 文件 | 条数 | 文件 | 条数 |
|---|---|---|---|
| `t01_send.json` | 20 | `t11_cancel_end.json` | 15 |
| `t02_prepared.json` | 19 | `t12_resume_continue.json` | 17 |
| `t02b_prepare_failed.json` | 11 | `t13_resume_budget.json` | 9 |
| `t03_model_done.json` | 8 | `t14_recover.json` | 14 |
| `t04_model_failed.json` | 16 | `t15_custom_emit.json` | 8 |
| `t05_gated.json` | 37 | `u_stale_usage.json` | 51 |
| `t06_resume_approval.json` | 14 | `prd.json` | 6 |
| `t07_tool_done.json` | 23 | `table.json` | 120 |
| `t09_cancel_graceful.json` | 8 | `random.json` | 207 |
| `t10_cancel_now.json` | 10 | `evolve.json` | 28 |
| | | `view.json` | 55 |
| | | `truncate.json` | 54 |

1. 规则文件（`t*.json` 和 `u_stale_usage.json`）共 280 条：语料的每个桶一条（232 条），外加点名的事故场景 48 条；模型的全部 92 个分支标签（第 3.7 节的规则各步，含 U）都有向量；“输入 × 阶段”120 格都有向量，其中 12 格只有合成输入（运行时按规矩不会这样回报）：`Gated × Idle`、`Gated × Stopped{Budget}`、`ModelDone × AwaitApproval`、`ModelDone × Stopped{Budget}`、`ModelFailed × AwaitApproval`、`ModelFailed × Stopped{Budget}`、`PrepareFailed × Stopped{Budget}`、`Prepared × Stopped{Budget}`、`ToolDone × AwaitApproval`、`ToolDone × Idle`、`ToolDone × Model`、`ToolDone × Stopped{Budget}`。
2. `u_stale_usage.json`：U 管的五种回报（`Prepared`、`PrepareFailed`、`ModelDone`、`ModelFailed`、`ToolDone`）过期又带用量的，都只落一条 `Usage`；能不带用量的四种各有一条不带用量的，仍是 `Stale`（`ModelDone` 一定带用量，没有这一条）；`Ended` 之后带用量的仍是 `Ended`。
3. `prd.json`：PRD 里内核能测的四例，名字以例的编号开头：`PROOF-02` 两条（有 `Running` 的调用时 `Recover`；之后 `Resume{Continue}` 不发那个调用的 `Exec`）、`AUTH-07` 一条（旧的 `susp_seq` 是 `StaleApproval`）、`TASK-08` 两条（`Stopped{Paused}`、`Stopped{Interrupted}` 时 `Send` 只落 `Inbound`）、`9.4` 一条（等批准时 `Send` 一句“可以”只落 `Inbound`，阶段不变）。
4. `random.json`：从带种子的随机运行（种子 1–600，跑法和穷举器的随机运行一样：`random.Random(种子)`，长度 `randint(10, 70)`）里抽第 12 层及更深的步（比两种配置完整展开的层都深），按“输入 × 阶段”的格子轮流取，每格里接受走到的分支和拒绝码轮流取，日志短的先取；和别的向量文件里（状态、输入）相同的不要（去掉 4014 条）。207 条，铺到 85 格（每格 1–3 条），110 条接受、97 条拒绝。每条向量单独一行，文件 593866 字节；条数受“文件不超过约 600 KB”限制。重跑逐字节相同。
5. `evolve.json` 28 条：evolve 的分支除 `E.Unknown`（只有将来版本的未知事件才走，样本里造不出来）外都有。`view.json` 55 条：前 45 条覆盖 `VW1.summary`、`VW3.incomplete`、`VW3.reorder`、`VW4.after_answer`、`VW4.after_batch`、`VW5.skip`；最后 10 条是 VW6（用户消息和工具结果里的 `Ref`、四种 `Gone` 原样留着；`Denied`、`Unknown`、`Skipped` 的结果不加文字）、VW7（同一份日志每次调模型各一条，生成时查前一条是后一条的前缀；压缩那一次不是）、VW8（改过参数的 `Ok` 和 `Unknown` 结果，那句话在内容里）。`truncate.json` 54 条：原来 spec 的 15 个例子（名字以“例”开头），加上边界（每个上限正好、少一、多一，多字节字符里的每个切点，CRLF，没有换行，空串）；`truncate` 的 6 个分支（`TR.*`）都有向量，缺了退出码 1。
6. 全部 750 条向量和 11 段 golden 在模型上回放：0 条不一致。生成两遍，逐字节相同。

golden（`gen_golden.py`，11 段，每段 `.jsonl` 加 `.expect.json`，期望里有 `status`）：`chat_plain`、`tools_two_waves`、`approval_exec`、`approval_edited_reject`、`stop_graceful_continue`、`stop_now_continue`、`crash_recover`、`budget_raise`、`compaction`、`end`、`stale_usage`。`approval_edited_reject` 里改过参数的结果以 `[The approver changed the arguments to: {"x":1}]` 开头；`stale_usage` 有三条只由 U 落的 `Usage`，最终对外状态是 `{"type":"Interrupted","cause":{"type":"Failed","class":"Transient"},"of":15}`。

两张表（`gen_tables.py`）：`transition_table.md`（405 行）、`evolve_table.md`（91 行）。

## 5. 没覆盖什么

1. 穷举器的字母表有上限：模型一轮最多 3 个调用（广度搜索里 2 个），每种失败、崩溃、取消有次数上限；广度搜索按状态数截断，只在上面说的深度内是完整的。更深的地方靠收尾抽查和随机运行。
2. 内容只有 `Text` 和 `ToolCall` 块；`Image`、`Ref`、`Thinking`、`Opaque` 块不在模型的输入里（`Thinking` 后面 CallId 怎么编号由 `codec_roundtrip.rs` 测）。
3. `CallInfo` 只用到并发性（`Shared`、`Exclusive`、`Keyed` 一个键）；`effect` 和 `paths` 内核不看，样本里取固定值。
4. 子会话、钩子、多会话、宿主、`Custom` 的业务含义不在这里。PRD 五例里内核能测的四例在 `vectors/prd.json`；SAFE-03 是运行时的测试。
5. 预算上限都很小（穷举器 3 步、花费 100；语料 2 步、花费 60；golden 另有 1 步和 20 步）；`u32`、`u64` 饱和加没有测到。
6. 生成的 JSON 在 Rust 里跑过哪些、在哪台机器上跑的，以 `docs/02-architecture.md` 第 15 节为准（读了再写一致由 `vectors_parse.rs` 守）。形状按 Rust 类型的 serde 属性逐键核对过。
7. I14 记不到的两种情况照实不查：`Ended` 之后才回来的回报（被拒，用量不落）；进程崩溃时还在途的（穷举器崩溃时丢掉在途，从没送达）。
8. VW8 那句话只由运行时加在它自己造的 `ToolDone` 上。内核自己造的结果（`Denied`、`Skipped`、`Unknown`，以及 `Invalid` 变成的 `Error`）不加：立刻停、结束、崩溃恢复落下的 `Unknown`，以及改完参数后被闸门判成不合法或拒绝的调用，模型看不到“参数被改过”。

## 6. 规则的洞

v2 报的 3 个洞，这一版都已修掉：

1. `ToolStarted.grant` 填不出 `Approval{of}`：已按 `docs/02-architecture.md` 3.3 的 `GrantBy = Rule | Approval`（`Approval` 不带 `of`）和 3.7 T5 的规则修掉：调用在 `batch.approved` 里就是 `Approval`，否则 `Rule`；`reason` 都取 `Gated` 的 `Allow{reason}`；是哪一次批准从日志看。穷举器加了 `GRANT` 检查。
2. I6 和出错信息冲突：已按 3.6 的 `StopCause = Cancelled | Crashed | Failed{class}`（状态里不放出错文字）和 3.3 的 `Status::Interrupted{cause, of}`（`of = epoch`）修掉。I6 不再排除任何字段；穷举器加了 `EPOCH_OF` 检查。
3. 花了钱却不记账：已按 3.7 的规则 U、T2 的新顺序（先落 `Usage`，再判切点、强制压缩）、T2b（`PrepareFailed.usage`，先落 `Usage`）和 3.10 的 I14 修掉。穷举器加了 I14 检查。

这一版新发现的 5 点，1、2、3、5 已定，4 只是说明：

1. 已定：VW8 那句话对 `Unknown{note}` 加在 `note` 最前面，后面跟 `\n` 再接原来的说明（见第 3 节第 4 条）。内核自己造的结果不加，缺口照实写在第 5 节第 8 条。
2. 已定：I13 的“停稳”分好状态和被叫停的状态两类，被叫停的再给一个 `Resume{Continue}` 要能走到好状态；收尾抽查按这两类记数（见第 3 节）。
3. 已定：3.8 VW4 写成“排在 A 整块的后面”（A 和它已有的全部结果），和模型的写法一样（见第 8 节）。
4. 说明：`ModelDone` 的 `usage` 不是可选的，所以 U 的“不带用量、过期”向量没有 `ModelDone` 这一条；`ModelDone` 过期时总是走 U。
5. 已定：批准过的调用按 `Allow` 算时，`reason` 填这一次钩子汇总出的 `Ask` 理由串（R11 第 3 步，见第 3 节第 4 条）。

## 7. 模型的读法（内核 spec 照这些写）

第 3 节没逐字写出、模型照一种读法写的地方。代码里标了 `CHOICE` 的就是这些。编号只在本文件里用（写成“读法 n”），和第 3 节以外的编号无关。读法 1–3 已经写进 3.7 T2 的规则（两句英文和四步顺序），留着编号只为不改后面的号。

| 编号 | 在哪 | 读法 |
|---|---|---|
| 1 | T2 | 已写进规则：`compaction cut <upto> is not a legal cut`、`context overflow: compaction produced no result` |
| 2 | T2 | 已写进规则：切点不合法时先落 `Usage`（有的话），再落 `Suspended{Interrupted{Failed{Prepare}}}`；注入的消息和压缩结果都不落 |
| 3 | T2 | 已写进规则：`force=true` 却没带压缩结果时先落 `Usage`（有的话），再落 `Suspended{Interrupted{Failed{ContextOverflow}}}`；注入的消息不落 |
| 4 | K3、T13 | 步数和花费都超时报 `Steps`；T13 的“新上限还是不够走一步”= 按新上限，`steps ≥ max_steps` 或 `cost_micros ≥ max_cost_micros` |
| 5 | 全部规则 | 每条规则第一步自己查 `Ended`；`Ended` 优先于其他拒绝（包括 T1 的重复 `request_id`、T14）。规则 U 只改 `Stale`，`Ended` 照旧 |
| 6 | 检查的先后 | T2、T2b、T3、T4、T5：先阶段、后 epoch（都是 `Stale`）；T3 再查 `owed`（也是 `Stale`）；T5 最后查覆盖（`Unexpected`）；T6：`NotAwaitingApproval` > `StaleApproval` > `BadDecisions` |
| 7 | T5 | “正好覆盖”= 调用集合相等且没有重复；`outcomes` 的先后不管，一律按调用在批里的顺序处理和落事件 |
| 8 | 内核写的结果内容 | `Invalid` → `ToolResult{Error}`，内容是 `error` 一段文字；`Deny` → `Denied`，内容是 `reason`；T6 否决 → `Denied`，内容是 `note`，没有 `note` 就是空；T7 `Unknown{note}` → 内容是 `note`；T10、T11 的 `Skipped`，T11、T14 的 `Unknown` → 内容为空 |
| 9 | T7、U | `Usage{call}` 的 `call` 填这次 `ToolDone` 的调用；U 落的 `ToolDone` 用量也一样 |
| 10 | T6、evolve | 被否的结果按调用在批里的顺序落；`Resumed{Approval}` 的批准按调用在批里的顺序追加进 `approved` |
| 11 | T11 | 按调用在批里的顺序一趟走完：`Pending` 落 `Skipped`、`Running` 落 `Unknown` |
| 12 | T7 | “`phase=Exec`”看的是落事件之前的阶段（收尾那条结果会让草稿变成 `Model`） |
| 13 | K4 | `Gate.approved` = 整个 `batch.approved` |
| 14 | VW4 | 区间终点：有调用且批已收尾 = 这批最后一条结果的 seq；有调用但批没收尾 = 视图的 upto；没有调用 = 助手消息自己的 seq。一条 `Inbound` 落在几个区间里，归 seq 最小的那条助手消息。落进区间的 `Inbound` 排在这批全部结果之后（没有调用就排在助手消息之后）。和 3.8 VW4 的关系见第 8 节 |
| 15 | VW3 | 批没收尾时没有结果的调用跳过；助手消息已被压缩掉的结果不进视图 |
| 16 | VW8（模拟的运行时） | 已写进规则：`<json>` 写成紧凑 JSON、每一层键名按字典序、非 ASCII 原样，例如 `[The approver changed the arguments to: {"x":1}]`；`Ok`、`Error` 加在 `content` 最前面，`Unknown{note}` 加在 `note` 最前面、换行后接原来的说明 |
| 17 | I13 | `Ended` 也算好的终点（只有 `Cancel{End}` 到得了） |
| 18 | I6 | 占位符：`Text` 换成空文字，`ToolCall` 留 `id`、`name`、`args` 换成 `null`、去掉 `raw`，`Thinking`、`Opaque` 去掉正文，`Compacted.summary`、`Custom.data` 清空，出错信息清空；比的是整个状态 |
| 19 | 向量文件 | 每个文件是 `{generated_by, rule, model_fn, rust_file, branches, vectors}`（运行器只读 `vectors`）；另外生成 `table.json`，每格一条。走 U 的向量放 `u_stale_usage.json`，每条的 `rule` 是 `U`；那个文件里 U 的边界向量（不带用量仍 `Stale`、`Ended` 之后）的 `rule` 是拒绝它的那条规则 |
| 20 | golden | 原来 11 个话题合成 10 段（“改参数批准”和“否决”同在 `approval_edited_reject`），这一版加一段 `stale_usage`；每段的 `.expect.json` 是 `{scenario, state, status, upto, view}` |
| 21 | 模拟的运行时 | 压缩器的用量：`Prepared` 带压缩结果（含切点不合法的）时带用量；准备失败的 `PrepareFailed` 有带用量（压缩器已经花了钱）和不带两种；强制压缩没给结果的 `Prepared` 有带用量带注入和都不带两种 |

## 8. VW4：排在 A 整块的后面

3.8 VW4 说：seq 落在 `(A.upto, end(A)]` 里的 `Inbound`，排在 A 整块的后面；A 整块 = A 和它在 `log[..=upto]` 里已有的全部结果，结果按 VW3 的调用顺序排，所以整块的最后一项不一定是 seq 为 `end(A)` 的那条。模型的写法（读法 14）和这条在“一批已收尾”“一批没收尾”两种视图上排出来的都一样：

1. 批没收尾时：`end(A)` 是目前最后一条结果（没有结果就是 `A.seq`），seq 大于它的 `Inbound` 留在原位；模型把 `(A.upto, upto]` 里的 `Inbound` 都排到 A 整块后面。A 之后、`upto` 之前只有 A 的结果和 `Inbound`（批没收尾不会调模型，不会有新的助手消息），所以“留在原位”和“排到整块后面”是同一个位置。
2. 批已收尾时：两种写法的区间都是 `(A.upto, 最后一条结果]`。
3. 用 3000 次带种子的随机运行（种子 1–3000）核对过：37320 个（日志, upto）里两种写法 0 个不同。例子：日志 `1 SessionStarted`、`2 Inbound`、`3 AssistantMessage(c3_0, c3_1; upto=2)`、`4 Usage`、`5 Inbound`、`6 ToolResult(c3_1)`、`7 ToolStarted(c3_0)`、`8 ToolResult(c3_0)`，`upto=8` → `Inbound 2`、助手消息 3、`c3_0` 的结果（seq 8）、`c3_1` 的结果（seq 6）、`Inbound 5`。如果把 `Inbound 5` 插在 seq 为 `end(A)`=8 的那一项后面，就会把 A 的两条结果隔开，破 VW3 和 I9。
