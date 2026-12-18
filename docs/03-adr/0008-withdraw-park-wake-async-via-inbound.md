# ADR-0008 撤回停放和唤醒；异步的事一律以 Inbound 回来

- 状态：已定，2026-12-10。
- 生效：Phase 1（内核、运行时、命令行里都不做停放）。替代做法在 Phase 2 落地子 agent（第 11 步，P2-A），在 Phase 3 落地定时和后台（第 17 步，P3-A）。
- 依据：`docs/02-architecture.md`（下称基线）第 0 节（总原则 2、3）、R1-16、R3-2、第 12 节 P2-A、第 13 节 P3-3、第 7 节退出码表、RT11；N31、N39、N54、N61、N120、N121。
- 证据里的 `review/`、`history/` 是方案阶段的评审稿和历史稿，不进仓库，只说明来历；和基线不一致时以基线为准。

## 1 背景

1. v1.1 有一套“停放和唤醒”：工具返回 `Park{until, checkpoint}`，落 `Suspended{Wait}`；等时间或信号，再由 `Resume{Signal}` 叫醒、发 `Exec{Wake}`；可以同时有多条停放；子会话“开了就停放”（v1.1 的 R1-16、T7、T8、N30）。
2. 它要解决三件事：子 agent 等子会话、定时再来、等外部事件。
3. Phase 1 的 4 个工具没有一个会停放，验收 A1–A7 没有一条测它。
4. 内核不藏状态（ADR-0004），停放加信号让“谁在等、谁该被叫醒”散在日志、运行时和子会话三处。

## 2 决定

1. **撤回**（N39，一项不留）：R1-16、T8、`Suspended{Wait}`、`Resumed{Signal}`、`Resume{Signal}`、`ToolDone` 的 `Park`、`Exec{Wake}`、`Attempt`、`Tool::cancel`、`--signal`、退出码 3、对外状态 `Suspended(Wait)`，以及 N30（停放可同时多条、子会话开了就停放）。
2. **不在撤回范围**：N31 的并行键 `Keyed` 和 `request_id` 去重留在 Phase 1 内核；撤的只是 N31 里“Phase 2 不动内核”半句（N31 的 v2 注、N39）。
3. **内核只剩两种停**：被停下（调用方、预算、出错）和等批准（`Suspended{Approval}`）。内核里没有“等”。
4. **子 agent 是同步内联的工具调用**（P2-A，全文在基线第 12 节，这里只列要点）：
   - `agent` 工具开子会话、发任务、等它停稳、把最后一条回答作为结果返回；父会话的这个调用一直是 `Running`；用量用 `ctx.add_usage` 报给父会话。
   - 父被 `Cancel{Now}`：工具对子会话发 `Cancel{Now}`，自己返回 `Unknown`。父被 `Cancel{Graceful}`：工具对子会话发 `Cancel{Graceful}`，子会话停稳后返回 `Error`，文字带子会话编号，说明可用 `resume` 参数接着做；这句英文原文逐字定在 spec `14-phase2.md`。
   - 父进程被杀：恢复时这个调用是 `Unknown`，不重跑（T14）。`agents` 扩展在子会话开始时发 `Custom{kind="child_started", data={call, child}}`；恢复后在钩子 1 注入一句固定的英文（意思是“调用 X 的子会话 Y 被中断，可用 `agent(resume=Y)` 接着做”，原文写在 spec `14-phase2.md`）。`agent` 带 `resume` 参数时总是重新 `open` 已有子会话并 `continue_`；碰到 `Locked`，说明这个子会话正被另一个调用用着，工具返回 `Error`。
   - 子会话在每次 `agent` 调用结束时就关掉（`close`，R15、RT11），不管这次调用怎么结束：正常是停稳后关；收到取消信号先发 `Cancel{Now}`、停稳再关；工具自己的 future 被丢掉时由丢弃时执行的守卫另起一个任务去 `close`（守卫用 `tokio::runtime::Handle::try_current()`，拿到了才 `spawn`，拿不到就什么都不做）。细节见 ADR-0017。
5. **定时、后台、外部事件由宿主发 `Inbound` 进来，开新的一轮**（P3-A、R3-2）：
   - 定时：宿主有定时器表，到点发 `Inbound{origin=Trigger{name}}`。
   - 后台子会话：`agent` 带 `background=true` 时立刻返回子会话编号；子会话停稳后宿主给父会话发 `Inbound{origin=Assistant{session}}`，交出结果之后关掉子会话；别的情况由空闲卸载兜底（P2-A、N121）。
   - 外部消息：验过身份后发 `Inbound{origin=External{source}}`。
   - 助手要“到点再来”用 `schedule` 工具：向宿主登记一个定时，立刻返回（P3-3、N61）。没有 `wait` 工具（N61）。
6. **Phase 1–2 没有定时**（R1-16 的改写、CF12）。
7. **退出码 3 不再使用，也不挪作他用**（第 7 节退出码表、N39）。
8. **以后真要加别的“停”**：新事件变体 + 版本号加一，旧日志照样能读（总原则 2，按 ADR-0005 的 S6）。第 11 节“先不做”里的提问工具就属于这一类，做的时候要动内核。

## 3 候选

**A 留在 Phase 1，把洞补上**（内核通读 F9、内核模型 F8、F9、F11、可扩展性第 2、4、16 条、使用方第 1、2 条的改法）
- 是什么：信号在任何阶段都收；加 `TimeUp` 或保留名 `@time` 叫醒定时；`open` 时对每个停放调用调 `Tool::rearm`；信号名定成 `agent:<子会话 id>`；运行时等整个进程的会话都停稳才算停稳；Cancelled 收尾中崩溃要再发一次 Abort。
- 好处：子 agent、定时、外部事件三件事用一套机制。
- 代价：多一个输入或保留名、一个接口方法、几条运行时时序约定；这些都在没有用户的时候定下来。
- 没选：N39 的理由，“它要解决的三件事都有更简单的做法”。

**B 整套挪到 Phase 2，和 `agent` 工具一起做，加验收 A8**（过度设计评审第 1 条）
- 是什么：Phase 1 不做停放；Phase 2 第 11 步连同 `agent` 工具一起加回，新加的都是枚举变体。
- 好处：第一个用户出现时再定规则，Phase 1 干净。
- 代价：Phase 2 要改内核，违反“内核在门槛 G1 之后不计划再改”（总原则 3）。
- 没选：基线比这条建议更进一步，整块撤回（N39）；A8 照样加进门槛 G2。

**什么都不做：保留 v1.1 的停放和唤醒**
- 好处：子 agent 可以“开了就停放”，父会话不占着调用；以后的 `wait` 工具、定时唤醒有现成机制。
- 代价：见第 4 节第 1–5 条的卡死和丢信号。
- 没选：评审里 2 个卡死、7 个高危出在它和父子会话的接线上（N39 的理由）。

## 4 理由和证据

1. 停在 `Time` 上的停放没有任何输入能叫醒；照字面实现时唯一的一类卡死状态就是它，2,058 个。〔review/kernel-model.md 第 2 节表格、F9(b)，Python 参考模型的机器验证〕
2. 信号只在 `Exec` 收：父会话暂停时子会话发来唯一的一次信号被拒，之后永远等下去。〔review/kernel-model.md F9(a)，机器验证〕
3. 有停放调用时 `Continue` 先重过闸门，会在调用没结果时调模型，两个冲突的调用同时跑。〔review/kernel-model.md F8，机器验证〕
4. Cancelled 收尾中崩溃，停放调用再没人去取消，`Continue` 永远被拒。〔review/kernel-model.md F11，机器验证〕
5. 命令行 `-p` 模式下起子 agent 后父调用全部停放，“没有在跑的事”就发 `Settled`、进程退出码 3 退出，同进程的子会话被一起杀掉。〔review/extensibility.md 第 1 条，blocker；review/consumers.md 第 1 条。评审结论〕
6. 父会话被杀后，没人重开子会话、没人补发信号，R2-2“父会话被杀后能接上”没有一处实现。〔review/overeng.md 第 1 条；review/kernel-read.md F9(c)；review/extensibility.md 第 4 条〕
7. Phase 1 没人用：4 个工具都不停放，A1–A7 不测它。〔review/overeng.md 第 1 条〕
8. 同步内联下父调用一直是 `Running`，父进程被杀就按已有的 T14 记 `Unknown`、不重跑，不用新规则。〔基线 P2-A。判断：这条只用到已经机器验证过的恢复规则（review/kernel-model.md 第 7 节）〕

## 5 后果

- 好的：
  - 内核少了 `Suspended{Wait}`、`Resumed{Signal}` 两个变体，`Resume{Signal}` 输入，`Exec{Wake}`，对外状态 `Suspended(Wait)`，拒绝原因 `NoSuchWait`；`Tool` 接口少 `attempt` 和 `cancel`（N52）。
  - 父会话被杀后能接上（A8）靠的是已有的 `Unknown` + 一句注入，不靠新机制。
- 坏的：
  - 子 agent 跑的时候父会话那个调用一直占着；父会话想并行，只能一条助手消息里给几个 `agent` 调用，按 `Shared`/`Exclusive` 分波（P2-A 的 `inspect`）。
  - 父进程被杀后，子会话不会自动接上，要模型看到注入后自己调 `agent(resume=Y)`。
  - Phase 1–2 没有定时、没有“等一会儿再做”。
  - 一个调用内部“等人回答”的工具（提问工具）做不了，要做就得加变体、版本号加一。
- 对后面 phase：Phase 2 加 `SessionStarted.parent`（可选字段，`v` 不变）；Phase 3 的触发器回到 3 种（定时、外部消息、后台子会话）（N61）；`agent-personal/src/tools/wait.rs` 改成 `tools/schedule.rs`，去掉 `triggers/signal.rs`（N61）。
- 改掉的旧决定：R1-16、N30、T8、N31 的半句、v1.1 第 10 节“子会话一律开了就停放”、P3-3 原来的第 4 种触发（信号）和 `wait` 工具（N61）、退出码 3（N39）。
- 子会话原来开了不关：`agent` 带 `resume` 时“打开已有子会话”，后台子会话交出结果后怎么办没写。现在每次调用结束就关、`resume` 总是重新 `open`，后台子会话交出结果后由宿主关。理由：不关的话，子会话的驱动循环会在后台接着跑、接着花钱，长时间运行的父会话会攒下一堆子会话和它们的 MCP 进程（N120、N121）。

## 6 什么时候重新考虑

1. Phase 2 或 Phase 3 出现一个必须在一次调用内部跨进程重启地等的工具（例如提问工具），而 `Inbound` 开新一轮做不到：按总原则 2 加新变体、版本号加一，另写 ADR。
2. A8 或成绩表显示同步内联的子 agent 让父会话卡得太久、或父进程被杀后接不上的比例高：重议后台子会话是否提前到 Phase 2。
3. Anchor（Phase 4）要求同一轮里“等一段时间或等一个信号再动手”（使用方评审第 2 条举的 AUTH-03 撤回发送）：先看 P3-A 的定时 + `Inbound` 能不能做到，做不到再议。
