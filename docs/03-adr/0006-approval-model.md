# ADR-0006 批准：susp_seq 作凭证、每一波都过闸门、带修改的批准

- 状态：已定，2026-12-10。
- 生效：Phase 1（第 2 步 T5、T6、W；第 9 步命令行的批准开关）。Phase 2 加子会话的规矩（P2-A）；Phase 3 加设备签名（P3-C）。
- 依据：`docs/02-architecture.md`（下称基线）R1-3、3.3、3.6（对外状态对照表）、3.7（T5、T6、W、K4）、3.8（VW8）、3.10（I4）、R3、R4、R7、R11、4.1 的 R14、4.2（`AskMode`）、G6、G7、G15、SEC5、第 7 节（C3、N58）、P2-4、P3-14；N66、N69、N70、N76、N109、N110、N118、N120、N121。
- 证据里的 `review/`、`history/` 是方案阶段的评审稿和历史稿，不进仓库，只说明来历；和基线不一致时以基线为准。

## 1 背景

1. R1-3：整批挂起；可退出进程；批准后执行原批且只执行一次；旧批准无效；批准可带修改；执行前再过一遍闸门。
2. 批准可能隔几小时才来，中间进程可以退出；凭证必须能从日志里推出（总原则 1）。
3. 一批调用会分几波跑（W）；第一波跑的时候规则可能变、情况可能变。
4. 对话里说“可以”不算批准（PRD 9.4，X20）；扩展和工具不能替人批准。
5. 无人值守（工厂、`-p`）和有人值守对“要问”的处理不同。

## 2 决定

**什么时候停下等批准（T5）**
1. 闸门回报 `Gated` 里：`Invalid` 落 `ToolResult{Error}`，`Deny` 落 `ToolResult{Denied}`；剩下的只要有一个 `Ask`，就落 `Suspended{Approval{asks}}`，这一波什么都不开始。
2. `asks` 每项是 `{call, reason, summary}`。`evolve`：`phase = AwaitApproval{susp_seq = 这条事件的 seq}`，记 `asks`，`epoch = seq`。
3. 对外状态是 `Suspended{Approval{of = susp_seq}}`（3.6 的对照表）；命令行退出码 2。

**凭证就是 susp_seq（T6、I4）**
1. 批准输入：`Resume{Approval{of, decisions}}`，`decisions` 每项 `{call, decision}`，`decision` 是 `Approve{edited_args 可空}` 或 `Reject{note 可空}`。
2. 拒绝原因：不在 `AwaitApproval` 是 `NotAwaitingApproval`；`of` 不等于当前 `susp_seq` 是 `StaleApproval`；`decisions` 没正好覆盖 `asks` 是 `BadDecisions`。被拒的输入不落事件。
3. 收下：落 `Resumed{Approval{of, decisions}}`；被否的调用落 `ToolResult{Denied}`；`evolve` 把批准的调用记进 `batch.approved`、清 `asks`、`epoch = seq`、`phase = Exec`；然后按 K4。
4. 一次批准只生效一次；旧的 `susp_seq` 无效（I4）。再停一次就有新的 `susp_seq`，旧卡片自然作废。

**每一波都过闸门（W、K4、N42）**
1. K4：批没收尾、没有 `Running` 的调用时，发 `Gate{epoch, calls = 这一批所有 Pending, approved = batch.approved}`。
2. 按模型给的顺序，从放行的调用里取尽量长的一段互不冲突的作为一波；落 `ToolStarted`，发 `Exec`。其余保持 `Pending`，这一波完了再过闸门。
3. 闸门执行器对每个调用按四步算，四步都在运行时里，内核 T5 不变（R11）：
   - 第 1 步：找不到工具，或参数不合法（不是合法 JSON，或工具的 `inspect` 报错）→ `Invalid`。`inspect` 成功后，对 `CallInfo.paths` 的每一项按顺序调 `Env::resolve(path, access)`：有一项报错 → `Invalid`，文字是这种 `EnvError` 的固定英文原文；规范路径不是合法 UTF-8 的也算 `Invalid`；都成功就把路径换成规范路径的文字（4.1 的 R14）。钩子 2 看到的、内核记下的、批准时给人看的，都是规范路径。
   - 第 1 步另一件事：路径都解析成功以后，工具报的并发性是 `Keyed{key}`、而 `key` 和它报的某一个 `paths[i].path` 逐字节相同时，把 `key` 换成那个路径的规范路径文字再转成小写；对不上的原样不动（R11 第 1 步、P2-4）。
   - 第 2 步：按扩展的注册顺序跑钩子 2（`before_tool`），汇总取最严：`Deny` > `Ask` > `Allow`；出现 `Deny` 就不再往后跑。钩子 2 出错（返回 `Err`、panic、超时三种）算 `Deny`（R7）。权限档的路径一律按 `/` 比：钩子 2 把规范路径换成相对路径后，用 `os::display_path` 写成文字再匹配（G7）。
   - 第 3 步：汇总是 `Ask`，而这个调用在 `approved` 里 → 按 `Allow` 算，不管是哪个扩展问的；`reason` 填这一次钩子汇总出的 `Ask` 理由串（下面说的 `; ` 连起来的那串；不去日志里找上一次的）。`Deny` 不受批准影响。
   - 第 4 步：汇总是 `Ask`，会话的 `ask` 是 `Deny` → 变成 `Deny`，理由固定为 `approval is not available in this session`（G6）。会话的 `ask` 是 `SessionConfig.ask`（类型 `AskMode = Suspend | Deny`，默认 `Suspend`，4.2），命令行从权限档的 `ask` 键传进来；不记在日志里，重新打开时重新给：命令行取这一次运行的权限档（`--profile` > 配置的 `profile` > `default`）里的值，不看会话当初用的档；会话的规则以日志里记的权限档为准。理由：`ask` 说的是这一次运行有没有人能批准，两种取值都不会让没批准的工具跑起来（G6）。
   - `Ask` 的 `reason` 是所有答 `Ask` 的扩展给的理由，按注册顺序用 `; ` 连起来；`summary` 取工具 `inspect` 给的那一句。
   - 钩子不知道调用是否已批准：`CallView` 里没有 `approved` 字段。
4. 钩子 2 必须能被重复调用、不带副作用（W、R11）。
5. 等批准时没有 `Running` 的调用（K4 只在没有 `Running` 时发 `Gate`），所以进程退出、`Recover` 都不动这次等待；重开后用原来的 `susp_seq` 照样能批（T14、A3）。
6. `ToolStarted.grant`（3.3、T5）：`by` 只有两种，`Rule` 和 `Approval`；`Approval` 不带批准的 seq，写出来是 `{"type":"Approval"}`。
   - 开始一个调用时，它在 `batch.approved` 里 → `by = Approval`；否则 → `by = Rule`。
   - 两种情况 `reason` 都取 `Gated` 里这个调用的 `Allow{reason}`。批准过的调用，这个 `reason` 就是闸门第 3 步填进去的、这一次钩子汇总出的 `Ask` 理由串。
   - 是哪一次批准，从日志看：批准这个调用的那条 `Resumed{Approval{of, decisions}}`。
   - 理由：状态里的 `approved` 只有调用编号。为了把批准的 seq 抄进事件而往状态里再存一份，是把日志里已有的信息存两遍。

**带修改的批准（R11、VW8、N58）**
1. 有效参数 = 这一批里最新的 `edited_args`；没有就是原参数。改过的参数重新 `inspect`，再按第 1 步换一遍规范路径；工具不存在、参数不是合法 JSON、`inspect` 报错、路径解析报错都是 `Invalid`。
2. `ToolCall` 块不改。运行时给改过参数的调用造 `ToolDone` 时，在落盘前加一句固定的英文 `[The approver changed the arguments to: <json>]`，三种结果都加：`Ok`、`Error` 在 `content` 最前面加一个 `Text` 块；`Unknown{note}` 加在 `note` 最前面，后面跟一个换行再接原来的说明。`<json>` 是改后的参数，`serde_json::to_string` 的紧凑写法，键按字典序（VW8）。内核自己造的结果（`Denied`、`Skipped`、`Unknown`，以及 `Invalid` 变成的 `Error`）不加：内核的状态里不放参数。视图只借用日志，不造句子。
   - 已知的缺口（VW8）：立刻停、结束、崩溃恢复落下的 `Unknown`，以及批准人改完参数后被闸门判成不合法或拒绝的调用，模型看不到“参数被改过”。这几种情况下一步都有人在场，重试也还要过闸门，所以只是少一句说明，不是安全问题。
3. 内核只把 `edited_args` 带着走，不读它（K0）。Phase 1 命令行不开改参数的口子：`--approve <seq>` 只批原参数，交互模式只有 y/n（第 7 节 N58、C5）。

**谁能批准**
1. 只有调用方经 `Session::resume` 能批。工具的运行时句柄只有 `start`、`open`、`send`、`continue_`、`cancel`、`subscribe`、`status`，没有批准（R3）；钩子的 `HookCtx` 没有运行时句柄（R4）。
2. 等批准时调用方 `Send` 一条“可以”，只落一条 `Inbound` 排队，不算批准（T1、SEC5）。
3. 批准提示显示工具名和完整的有效参数，不只是 `summary`（G15）；路径是闸门第 1 步换好的规范路径。
4. 已知限制（4.1 的 R14）：批准的是根里的甲，执行前有人把路上的目录换成了链接、落到根里的乙，Phase 1–2 不防。工具执行时自己再 `resolve` 一次，出了根目录照样被挡住。

**“要问”时停还是拒（G6）**
1. 权限档的键 `ask = "suspend"` 或 `"deny"`，默认 `suspend`。不加命令行开关。
2. `-p` 模式只在 `ask = "suspend"` 时遇到 `Ask` 停下、退出码 2；工厂用 `ask = "deny"` 的权限档，`Ask` 按第 4 步转成 `Deny`，不会触发停下。
3. 子会话一律无人值守：运行时直接给 `AskMode::Deny`（P2-A、4.2）。

**命令行（第 7 节 C3、N58）**：`--approve <seq>`、`--reject <seq>` 对那次停下（seq 为 `<seq>` 的那条 `Suspended{Approval}`）的全部调用生效，只批原参数；`--resume <id> -p "话"` 在等批准时，带了 `--approve` 或 `--reject` 就发批准，没带就退出码 2。

**Phase 3（P3-14、P3-C）**：设备通道上的批准要带设备签名，宿主验过才交给内核；没签名的拒收。本机 socket（权限 0600，并查对端 uid）上的 `Resume{Approval}` 不带签名，能连上它的只有宿主用户。签名盖的是设备发来的那段字节本身：一个 JSON 对象，字段 `account`、`session`、`of`（等批准的那条 `Suspended` 的 seq）、`decisions`（整份，含 `edited_args`）。宿主先对这段字节验签，再解析，再核对 `account`、`session`、`of` 和当前等批准的那一条一致，不一致拒收。不引入“规范 JSON”。签名不记在内核事件里；没有“只改不批”这个操作。

## 3 候选

**A 另发一个随机批准令牌，不用 susp_seq**
- 好处：凭证和日志序号脱钩。
- 代价：令牌要另存、要能从日志推出，否则重开后对不上。
- 没选：susp_seq 本来就在日志里、天然一次性。判断，无实证；评审把“批准凭证就是 susp_seq”列为不要改的。

**B 只在第一波前过一次闸门，后几波沿用**（v1.1 的 T5、T7）
- 好处：少几次闸门调用。
- 代价：“已放行”只在内存里，第二波永远不开；或者按 10 分钟前的结论把对外动作发出去。
- 没选：见第 4 节第 2、3 条。

**C 不支持带修改的批准，也不要 `signer`**（过度设计评审第 8 条）
- 好处：模型看到的参数和执行的参数永远一样。
- 代价：R1-3 的“批准可带修改”做不到。
- 没选：基线只去掉 `signer`，留 `edited_args`（N58）。改了再批是人在回路里最常用的操作之一；没有它，用户只能拒绝、再让模型重来，多花一轮模型调用。代价是决定里多一个可选字段；改过的参数记在 `Resumed` 事件的决定里，照样过闸门。模型看糊涂的问题用 VW8 那句固定的话解决。

**D 无人值守时 `Ask` 写死成拒绝，或加命令行开关 `--ask deny|suspend`**（v1.1 R1-11；使用方评审第 8 条）
- 好处：工厂不会挂住。
- 代价：写死和 `-p` 退出码 2、A3 矛盾；开关会让每个调用方各传一遍。
- 没选：放进权限档的 `ask` 键（G6）。

**E “只改不批”操作，改了就换新凭证**（使用方评审第 12 条）
- 是什么：在别处改了待批准的内容，记一次带 `edited_args`、标成“只改未批”的批准，闸门见到就答 `Ask`，落新的 `Suspended{Approval}`。
- 好处：在一台设备上改了内容，另一台设备上的旧卡片自动作废（Anchor AUTH-07）。
- 代价：批准多一种语义，要靠 `signer` 一类字段区分，而 `signer` 已去掉。
- 没选：P3-C 明说没有这个操作。

**什么都不做：保留 v1.1 的批准**
- 好处：不用改 T5、T6、T7 和命令行。
- 代价：批准后重过闸门时权限规则可能又答 `Ask`，死循环；改过的参数模型看不到；`signer` 在 Phase 1 填什么没写。
- 没选：见第 4 节第 4、5 条。

## 4 理由和证据

1. 批准绑 `susp_seq`：过期的、用过的批准在所有运行里都被拒。〔review/kernel-model.md 第 7 节，Python 参考模型的机器验证〕
2. 后几波的“已放行”只在内存里：模型一次要两个 `Exclusive` 调用，第二个永远不开。〔review/kernel-model.md F2，机器验证；review/kernel-read.md F4〕
3. 后几波不过闸门的实害：先跑 10 分钟的命令、再发邮件，这期间规则收紧或情况变了，第二波照旧发出去。〔review/consumers.md 第 4 条，引 Anchor PRD AUTH-03、AUTH-07。评审结论〕
4. 批准后重过闸门时权限规则可能又答 `Ask`，会死循环；`-p` 下“ask 当 deny”和退出码 2 矛盾；改过的参数没要求重新 `inspect`；提示只给 `summary`。〔review/security.md F10。评审结论〕
5. 改过的参数模型看不到：批准时把 `a.txt` 改成 `b.txt`，视图里还是 `a.txt`，结果却是 `Ok`。〔review/kernel-read.md F12。评审结论〕
6. 批准只来自调用方：句柄要是能 `resume(Approval)`，扩展或 `agent` 工具就能替人批准，绕开设备签名。〔review/extensibility.md 第 6 条。评审结论〕
7. 保留 `edited_args`：R1-3 原文是“批准可带修改”。改了再批是人在回路里最常用的操作之一；没有它，用户只能拒绝、再让模型重来，多花一轮模型调用。代价只是决定里多一个可选字段：改过的参数记在 `Resumed` 事件的决定里，照样过闸门，VW8 让模型看到改动。Phase 1 命令行没有改参数的写法，但收发类型里有这个字段，Phase 3 的界面不用改日志格式。〔基线 R1-3、N58、VW8〕
8. PRD 例：AUTH-07 旧卡片不能批（T6 `StaleApproval`）；9.4 嘴上说“可以”不算批准。〔X20；门槛 G1 的 PRD 5 例〕

## 5 后果

- 好的：执行的永远是日志里记下的那份参数（或 `Resumed` 里记的改过的版本），只执行一次；进程退出、重开都不影响。
- 坏的：
  - 每一波多一次闸门调用（N42）。
  - 后几波可能再遇到 `Ask`，用户要再批一次（新 `susp_seq`）。
  - Phase 1 命令行改不了参数。
- 对后面 phase：Phase 2 开子会话时 `SessionConfig.ask` 直接给 `AskMode::Deny`，不等人批（P2-A）；Phase 3 由宿主跨会话列出等批准的，那时再放开，并加设备签名（P3-1、P3-C）。
- 改掉的旧决定：`Resumed.Approval.signer` 去掉（N58）；v1.1 R1-11 的“无人值守时 ask 当 deny”改成权限档的 `ask` 键（G6、N66）；N38 里“要改参数用 `--approve`”改成 Phase 1 不开口子（N58）；闸门原来是“`approved` 里的调用，权限规则答 `Ask` 按放行算”、钩子 2 全部调用，现在按 R11 四步算、出现 `Deny` 就停（N70）；Phase 3 的签名原来签“规范 JSON”，现在盖设备发来的字节本身（N69）；VW8 那句原来是中文，现在是英文（N76），写入时机定在落盘前（VW8）；`ToolStarted.grant` 原来是 `Approval{of}`，现在 `Approval` 不带 seq（3.3、T5）。
- 这一轮改掉的（先写原来的说法）：
  - 闸门第 3 步的 `reason` 原来写“原来那次 `Ask` 的理由串”，没说从哪里取；现在填这一次钩子汇总出的理由串。理由：钩子 2 能重复调用、结果一样，不用去日志里找（N110）。
  - VW8 那句原来写“往结果内容最前面加一个 `Text` 块，不管结果是什么”；`Unknown{note}` 没有内容字段，加不进去。现在三种结果分开写，内核造的结果不加，缺口写明。理由：参考模型发现原来的写法在 `Unknown` 上做不到；改成由内核统一写，要把参数放进状态（N109）。
  - 闸门第 1 步原来只查工具和参数，路径用 `inspect` 的字面写法；运行时原来“规范路径和 `inspect` 报的路径不一样就 `Error`”。现在第 1 步把路径换成 `Env::resolve` 之后的规范路径，那句删掉，符号链接可以走。理由：在不分大小写的文件系统、macOS 的 `/tmp`、Windows 的三种写法下，规范路径本来就和字面不同，照字面比会把正常的调用全拒掉；闸门改用规范路径做决定以后，那句话要防的事已经防住了（N120、N121）。
  - 钩子 2 原来不返回 `Result`，出错只能靠 panic；现在返回 `Result<Verdict, ExtError>`，`Err`、panic、超时都算 `Deny`（R7、N118）。

## 6 什么时候重新考虑

1. 实测每波过闸门的开销明显（例如某个扩展的 `before_tool` 要调模型）：先看钩子超时（R7），再议。
2. 用户在批准时频繁要改参数：给命令行开改参数的口子，按 N58 的“运行时处理”做。
3. Phase 3 要在批准之外做“只改不批”：P3-C 说没有；要加就是新输入，走 ADR-0005 的版本闸。

## 7 没定的

没有。原来那一条（`ToolStarted.grant` 的 `Approval{of}` 从状态里推不出来）已由基线 3.3、T5 定：`Approval` 不带 seq，是哪一次批准从日志看（见第 2 节第 6 条）。参考模型已照此改，并加了检查（`model/README.md` 第 6 节第 1 条）。
