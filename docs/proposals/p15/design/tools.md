# 工具和能力包（tools，字母 T）

## 0 一句话 {#tools-0}

装上就能找资料、开网页、算表格、出报告、管文件、连外部服务；工具再多也不慢；缺了就当场写一个。

## 条目对照

| 条目 | 在哪一节 | 卡 |
|---|---|---|
| BASE-11 | 1 | P15-T01、P15-T30 |
| TOOL-01 | 2、11 | P15-T02、P15-T03、P15-T21 |
| CAT-04 | 3 | P15-T04、P15-T05 |
| CAT-05 | 3 | P15-T04、P15-T05、P15-T06、P15-T28 |
| CAT-06 | 4 | P15-T06 |
| TOOL-05 | 5 | P15-T07、P15-T08、P15-T09 |
| TOOL-12 | 6 | P15-T10 |
| TOOL-09 | 6、12.2 | P15-T11、P15-T28 |
| PAK-09 | 7、8、9、10、11、12 | T12、T15、T18、T21、T23、T24、T25、T28、T29、T32 |
| TOOL-13 | 7 | P15-T12、P15-T15、P15-T18、P15-T22、P15-T23 |
| TOOL-06 | 8 | P15-T12、P15-T13、P15-T14、P15-T31、P15-T32、P15-T39 |
| TOOL-07 | 9 | P15-T15、P15-T16、P15-T17 |
| TOOL-08 | 10 | P15-T18、P15-T19、P15-T20、P15-T38 |
| TOOL-10 | 11 | P15-T22 |
| TOOL-11 | 13 | T05、T07、T15、W22 |
| PAK-08 | 14 | P15-T26、P15-T27、P15-T33、P15-T34、P15-T35、P15-T37 |

## 1 读写文件 {#tools-1}

**做完是什么样**：一次改 20 个文件是同时写的。两个会话改同一个文件，后写的会被告知，不会悄悄盖掉别人的。

**怎么做**（`tools/seen.rs`，三个工具共用一份 `Arc<Seen>`）

```rust
impl Seen { pub fn new(home: Option<&Path>) -> Arc<Seen>; }   // 锁文件放 <home>/locks/files；空 = 只锁本进程
// 三个工具一期的 new(..) 不变，里面自带一份 Seen::new(None)；另加 with_seen(self, Arc<Seen>) -> Self，登记时用它
pub fn after(old: Option<&[u8]>, args: &Json) -> Result<Vec<u8>, String>;   // write.rs、edit.rs 各一个，T-92
pub fn file_lock(path: &Path) -> io::Result<Option<File>>;   // save/state.rs：建目录、打开、try_lock 一次，None = 别人拿着；tools/ 里不许碰文件（tools/check_rails.sh 规则 5）
```

- T-1 `read`、`write`、`edit` 的 `inspect` 都报 `Keyed{key: 参数 path 原样}`。闸门会把键换成规范路径的小写，所以符号链接、大小写别名算同一个文件。`read` 也报：内核里 `Shared` 和 `Keyed` 不冲突，不然同一条消息里先写再读，会读到旧的。一期的断言从 `Shared`、`Exclusive` 改成 `Keyed`：`crates/agent-std/tests/tools_read.rs:68-80` 两处、`crates/agent-std/tests/tools_write.rs:59`、`crates/agent-std/tests/tools_edit.rs:64`。
- T-2 `Seen` 记 `(会话, 规范路径) → 整个文件的 sha256`，会话取 `ctx.home`（`base.md` B-261）。`read`（只读几行也算）、`write`、`edit` 成功后更新。只在内存里，每个会话最多 4000 条，满了丢最早的。超过 `read_max_bytes` 的文件，`read` 照旧不读，回一期那句 `file is too large to read: <路径> is <n> bytes and the limit is <n> bytes; use bash to read part of it, for example with head, tail or sed -n`，也不记 `Seen`；几 GB 的日志就用命令翻。
- T-3 `write` 碰到已有文件：

| 现状 | 结果 |
|---|---|
| 内容和要写的一样 | 算成功，不写盘 |
| 读过，没变 | 写 |
| 读过，变了 | 不写，`Error`：`file changed since you read it: <path>; read it again` |
| 没读过（重开会话以后也算没读过） | 写，结果多一行 `note: <path> already existed (<n> bytes) and was not read in this session; the previous version is kept (openagent undo)` |

  `crates/agent-std/tests/tools_write.rs:107-119` 的 `overwrite` 照最后一行改期望文字。

- T-4 `edit` 永远在**当前**内容上找。原文唯一找到就改，哪怕别处被人改过；多一行 `note: <path> changed since you read it; those changes were kept`。找不到、不唯一照旧报错，文件变过的话错误前面加 `file changed since you read it; `。
- T-5 比对和写入之间拿一把跨进程的文件锁：`~/.open-agent/locks/files/<00–3f>`，编号 = 规范路径小写的 sha256 首字节除以 64 的余数。每 20 毫秒试一次，10 秒拿不到报 `another session is writing <path>; try again`。进程死了系统自动放锁。锁文件建不了就只锁本进程，不拦写。
- T-92 `edit` 也收 `files: [{path, edits}]`（`act.md` 8.5）。超过 50 个：`files must contain at most 50 entries`；和 `path` 一起给，或者两样都没给：`give either path or files`。参数表多一个 `files`，`required` 拿掉，`crates/agent-std/tests/tools_edit.rs:53-59` 的期望跟着改。报 `Exclusive`，锁去重后按编号从小到大拿。全在内存里对上才写，一处对不上一个都不写；写到一半出错，用旧内容写回。`write`、`edit` 各留一个纯函数 `after(旧内容, 参数) -> 新内容`，待办的预览用它。
- T-93 `read` 收 `#120-135`：本会话日志的那几条，原样给。同一范围再读（读文件是同一个 `path`、`offset`、`limit`；读日志是同一段 `#起-止`），内容没变，上次的结果又还在这次发给模型的消息里（`pick` 的 `before_model` 把还在的调用编号记进 `Seen`，按会话分开记：编号在两个会话里会重），只回 `unchanged since you read it above`。
- T-103 `write`、`edit` 的 `restores_secrets()` 答真，别的工具不写（`base.md` B-37）：只对 B-37 原位保留，在文件锁内重验来源、版本与原槽，不可凭标签跨文件还原，日志里仍是记号。理由：不写的话，改一个含密钥的文件，会把 `[secret:x]` 这串字写进去。
- 写工作区以外：`write`、`edit` 查 `act.outside_ok(<会话>, <调用编号>)`（`act.md` P-95），有就用 `box.md` E-163 的 `write_outside` 写。接线归 `P15-E20`，这里不重复做。

**为什么**：比内容不比时间：`FileMeta` 没有修改时间，`read` 本来就读了全文。没读过也让写：重出报告是日常，旧版能撤。`edit` 改的是当前内容，别人的改动丢不了，Claude Code 也这样：“can still be edited when `old_string` matches the current content exactly and unambiguously”（https://code.claude.com/docs/en/tools-reference.md ）。

**现有代码**：两处独占在 `crates/agent-std/src/tools/write.rs:35-46`、`crates/agent-std/src/tools/edit.rs:42-53`；排队规则 `crates/agent-kernel/src/wave.rs:26-28` 不动；换键 `crates/agent-runtime/src/effects/gate.rs:308-322` 现成。

**套用还是自己写**：标准库的 `File::try_lock` 和 `sha2`。自己写约 330 行。

**怎么测**（`tools_seen.rs`、`os_file_lock.rs`）：正常 `ten_files_one_wave`、`write_then_read_sees_new`、`alias_same_key`。出错 `stale_write_refused`、`edit_keeps_other_change`、`two_processes_same_file`（各写 200 次，每次要么成功要么被告知）、`multi_edit_all_or_nothing`。断电 `killed_holder_releases_lock`、`resume_then_write_notes`。不许误伤 `overwrite_unread_output_ok`、`write_after_formatter_needs_one_read`、`reread_after_compaction_is_full`、`write_and_edit_put_the_real_key_back`。

## 2 找文件、管文件 {#tools-2}

**做完是什么样**：不靠 `bash` 就能列目录、按名字找、按内容搜，结果带路径和行号。

**怎么做**：照 `docs/04-spec/14-phase2.md:151-368`（卡 `P2-S01` 到 `P2-S03`）做，只改五处：

- T-6 `grep` 不引 `grep-*` 三个库，用 `regex::bytes` 逐行匹配：`literal` 走 `regex::escape`，`ignore_case` 走构造器；行尾 `\r\n` 先去掉再匹配；错误仍是 `invalid regex: <原文>`。要快，做两件事，输出和老老实实逐行配一字不差：
  - 每个文件先整份配一次（多行模式；有 `\r\n` 的先换成 `\n`），没中就跳过，中了才切行。写了 `\A`、`\z` 或行内开关（`(?` 开头的，`(?:`、`(?i)` 和命名的组除外）的不做这一步，直接逐行：整份配会漏。
  - 同时读 8 个文件，结果照路径排；到了 `limit`，多读的扔掉。
  - 理由：10 万个文件一个个读、一行行配约 8 秒（估的）。`regex` 自己会拿固定的字加速：“quite good at recognizing literals in a regex pattern and using them to accelerate a search”（https://docs.rs/regex/latest/regex/ ），前提是一次给它一大段。
- T-7 三个工具都多一个参数 `all`（默认 `false`）：`true` 时隐藏文件和 `.gitignore` 忽略的也看，只有 `.git` 永远不列，也不算进跳过的个数；跳过的目录算一项。`ls` 本来就列隐藏的和忽略的，收下 `all` 但没有作用，省得模型记两种参数。没找到而又跳过了东西时，文字改成 `No matches found (<n> hidden or ignored entries skipped; set all=true to include them)`，`find` 是 `No files found (…)`。
- T-8 遍历中途某个目录读不了：跳过它，末尾加 `[could not read <n> folders, first: <path>: <原因>]`。只有起点读不了才整个报错。
- T-9 `grep` 跳过的大文件要说：末尾加 `[skipped <n> files over <上限> MB]`（大小的写法见 T-34）。末尾几行的次序固定：结果、`[stopped at …]`、`[could not read …]`、`[skipped …]`。
- T-10 读默认放开（`box.md` E-8），所以根目录以外也能搜，输出写绝对路径；密钥目录算 T-8 的“读不了”。
- 移动、复制、建目录、删除用 `bash`，删之前的存档归 act。批量改名、查重、整理在电脑包（第 11 节）。

**为什么**：原来“点开头的一律跳过”，`.github/workflows` 就永远找不到。在家目录里搜必然碰上密钥目录，不该全盘失败。`mv` 模型本来就会，不单做。

**现有代码**：没有这三个工具；路径解析 `ctx.env.resolve` 照用，见 `crates/agent-std/src/tools/read.rs:42-54`。**套用还是自己写**：`ignore =0.4.35` 只用它判断 `.gitignore`，`globset`、`regex` 已在锁文件里。自己写约 560 行。

**怎么测**：二期卡里的例子照抄，只改一句：`P2-S01` 的 `find {"pattern":"*.py"}` 现在是 `No files found (3 hidden or ignored entries skipped; set all=true to include them)`。另加：正常 `find_hidden_with_all`；`whole_file_and_line_by_line_same`；出错 `unreadable_folder_is_skipped`、`crlf_dollar_matches`；断电不涉及；不许误伤 `search_home_with_hidden_dirs_ok`。

## 3 工具多了怎么给 {#tools-3}

**做完是什么样**：平时保留少数常用工具；相应场景优先列出常用组合，其他合格能力经目录按需取得。批准和直接叫一模一样。

**怎么做**

顺序固定，前四步定“有没有”，后两步定“怎么给”：

1. 目录里有的：登记过、没停用。2. 任务和包需要的：角色、步骤、包点的名字。这两步在 base 的 `App::plan`。
3. 权限允许的：权限档对整个工具写死“拒绝”的去掉（`denied`，act 给）。
4. 环境支持的：包缺依赖、没有后台进程、没配搜索的去掉，记下原因（`lacks`）。
5. 装配时用 `narrow` 计算组配额，`fit` 做最后的展示选择。6. 只在有查询时按相关性检索（`rank`），不逐轮重建工具表。

`pick::narrow` 是纯函数，收工具说明、逐个点的名字、分组、`denied`、`lacks`、预算，回 base 2.3 节的 `Shown`，正式宿主在 B-24a 的 safe_pick 与最终投影均填写同一 `prefix_cap`（场景固定档，不能用外部组预算填）。

- T-11 **什么时候切换**。先 `narrow` 再 `fit`。第一步仅计算外部组的候选资格。自带的、`tools` 里逐个写了名字的先保留。跟着包和连接来的（一个包、一个连接、一个 MCP 服务算一组）按组量字节：`{name, description, parameters}` 的紧凑 JSON 长度之和。预算 `[tools] direct_bytes = 16384`。点了名的单个工具不占外部组预算，所有候选仍受第二步的总预算限制。角色或步骤点了名的包先放，其余从小到大放，整组放得下就直接给，放不下整组进目录。不拆组：给半个浏览器，模型会以为没有“上传”。两组例外，总进目录，不直接给：`[search]` 正在用的那个服务（已经有 `search` 了）；容器里的虚拟桌面 `[mcp.desktop]`：引导默认把五个包全开（`gateway.md` S-167），它的 12 个工具按大小排在浏览器前面，会把天天用的挤出去。组内单个点名如既有测试可独立候选。
  - **第二步**。P15-T04 在 `pick/mod.rs` 提供纯函数 `pub fn fit(tools: &[ToolInfo], cut: &Cut, shown: Shown, priority: &[String], room: usize) -> Shown`。P15-T05 用同一份会话配置做两次不同用途的计算，先交 B-24a 的 `safe_pick`（仅最小集），再用 `pick` 正常投影。两者共用硬过滤，禁止调用插件、额外模型或联网探测。优先序只来自已有配置来源，不能由任意服务的自报名称或工具结果改变。按约定 §11，普通、专业、显式扩容三组的 `room` 上限分别为 11264、26480、50688 字节，已扣系统和技能预留。再受模型窗口净余额限制，不能以更大的 `direct_bytes` 代替上下文检查。
  - **最小集**。只取可用且允许的内置项。后台步骤强制 `submit`，其次 `find_tool`、按 T-15 条件出现的 `use_tool`、`read`，批 2B 起 M-28 提到且可用的 `agent`、`task`。发现入口按条件预留，确实没有隐藏、延迟工具或草稿则不发 `use_tool`。不可因收缩让动作绕过权限，特别是角色只准用窄工具时，不能把它依赖的内部工具当成隐藏工具。设置明确禁用发现入口又放不下所需工具时，或最小集也超限时，发请求前报能力或窗口不足，不静默丢强制项。
  - **场景集**。优先点名工具和点名组，再取当前角色/步骤的相应工具。编程优先 `write edit bash grep find ls process`、数据优先 `run_script` 和数据组、网页优先浏览器组。普通对话优先 `view`、已配置的 `search`、`ask_user`。只有本场景优先项、必需项或显式扩容的候选参与直展，剩余放目录。小型集合全部属于优先项且能放下时不加目录。并列按原组顺序、名字字节序。逐个点名项可单列，组内余项仍整组取舍。自动推断项目不改变预算档。工具注册和可用范围不变，不增加全局模式开关。
  - **算完再发**。紧凑 JSON 数组与实际工具展示文本均计费。先预留条件入口和有隐藏项时的 T-12 目录空间，按优先序试装，放不下整组转入 `hidden`，不得转为 `gone`。无隐藏的全集若可直展先走无目录分支。恰等于限额可放。目录太长先缩到只有组名和数量，再按完整行截短并留总余数和查找入口；必要时只留固定引导和总数。只在装配时做一次最终校核，不能每轮改变系统前缀。缺席的权限用 `gone` 或 `inner` 固定，查找、补载、重试都不能把它们转回可调用项。权限收紧立即在动作前重查。
- T-12 藏了东西，`Shown.note` 写进系统提示的 `# Tools` 一节末尾：`More tools, not shown in full. Use find_tool to look one up, then use_tool with its full name (a group ending in "__" goes in front):` 加每组一行 `- github__ (42): create_issue, list_issues, …`；工具名不带前缀的组（包里的脚本）写 `- computer (1): rename_files`；自己做的工具（T-90 留下的）不管几个包，合成一行 `- made (12): count_prs, weekly_prices, …`，名字按字母排，只有写不下时才按用得多少排。理由：一包一行太占地方；平时按字母排，不同会话的开头才一样，缓存能接着用。`use_tool` 只认全名：`github__create_issue`。整段不超过 2000 字节，放不下按 T-11 缩目录。
- T-13 发给模型的工具定义和系统提示里的列表用**同一个** `Shown` 过滤。藏起来的仍在会话的工具表里。会话中途工具表不变（一期的规矩）。
- T-14 `find_tool{query?, name?, kind?}` 默认常驻，工具少也能用，仍受硬过滤。`kind` 是 `tool`（默认）、`skill`、`pack`，第 2B 批加 `flow`（T-109）。
  - `query`：最多回 8 条 `名字 — 说明前 200 字`；写了费用、又不是 `free` 的，末尾接 ` (cost 0.005/call)`；这个任务里试过的草稿也列，末尾接 ` (draft)`。命中不超过 3 条时直接附上参数说明，省一步。
  - `name`：回这一个的完整说明和参数。两样都没写报 `give a query or a name`。
  - 也找**装了没开的包**、环境缺东西用不了的，写明办法：`python (pack "data" is off | to allow: openagent pack enable data)`。
  - `kind = "skill"`：一行一个 `<名字> — <说明前 200 字> (<SKILL.md 的路径>)`。`kind = "pack"`：`<名字> — <说明> (on)`，没开的 `(off | to allow: openagent pack enable <名字>)`，缺东西的 `(on, <T-42 那句>)`。缺东西的技能也列，后面接 `(needs <缺什么、怎么补>)`（`base.md` B-127）。
  - 没有：`nothing matches "<词>"`，查名字也一样；找工具时后面接 `. Groups: <组名>`；没有检索模型的（`find.md` K-9）多一句，写成 `; try English words. Groups: <组名>`：说明多半是英文，这时只能按字找。技能、包一个都没装：`nothing matches`。
  - C-12 冷清单：P15-T05 在 setup/build.rs 把 B-65 确认逐个点名且通过权限、环境检查的必需 MCP 全名，以排序去重字符串数组写入宿主专有的 `ext_config[mcp].required_tools`，直接覆盖外部输入，未点名给空表。C02 只取对应连接（共享原限时），缺项按 B-18，通配、包自报和默认项不能触发。普通查找只读快照及缓存，连接别名只列允许范围内的项目，按 T-12 限长。精确 `name="crm__extra"` 或恰为已配置连接前缀的 `query="crm__"` 且需要补载时，先核会话身份、连接授权、工具范围、环境和剩余预算，再经 `App::pool()` 的 `Pool::tools` 只取该连接，等待 ≤剩余时间和 10 秒中较小值。再按全名过滤后按 T-14 返回，禁止广播探测。超时只回本连接不可用，权限不足在访问前拒绝。冷补载和后到定义均只经 T-15 与 B-24b 的 `late`，在主体、会话、连接及清单版本范围内验证，不改开场。已有热缓存、断线与未缓存分别测。仅禁用或缺依赖的公开项可解释缺失，拒绝与脚本专用项不泄露名字、说明、参数或数量。
- T-109 `kind = "flow"`（第 2B 批，P15-M39）：列已有的流程，一行一个 `<名字> — <about 前 200 字> (run it: task action=submit goal="<名字>")`。名单从 `App.raw` 里的流程原文来（你的、可信项目的、包里的、内置的，名字照 `auto.md` W-84），只读 `name`、`about` 两个键，读坏的跳过；不写 `query` 列全部，写了照 T-17 排、最多 8 条；一条都没有是 `nothing matches`。理由：对话里的模型不知道有哪些流程，同一件事每次都从头想。此处的 goal 只提供自然语言候选，不能保证命中或锁定版本。点名版本、禁止换流程或必须复现时，按 R-136 的 task.submit.flow 取精确提交样例，或用已获准的 W-100 run。授权不足、缺参数、停用或指定版本不存在时说明并停，不将原话改写成模糊目标。
- T-15 `use_tool{name, args}`：有藏起来的、允许动态补载的连接（含热缓存），或带了 `make_tool` 时才给。它只是换个叫法：`Tool::forward(args)` 返回真正的 `(名字, 参数)`，闸门在 `find_call` 之后就换过去，后面的检查、权限、批准、动作描述、执行、超时全按真正的工具走。目标是 `use_tool` 自己、`find_tool`，或不在本会话工具表里、问 `RuntimeParts.late` 也没有的（B-24b）：`no tool named "<名字>" in this session; use find_tool`。
- T-16 执行时再核对：身份用本会话的；参数由真正的工具在 `inspect` 里自己查，**归类、问你以前就查完**：MCP 工具、包的 `run`、`script:` 工具照自己的参数说明过一遍 `HostParts.args`（就是 `flow.md` F-21、F-22 那个格式检查，`agent_runner::args_fit` 包一层；`agent-std` 不依赖 `agent-flow`，所以由宿主给），错了回 `args.title: missing` 这样的话，不建待办；说明里用了它不认的关键字（`anyOf`、`$ref` 这些）的那一块放过，别的照查；宿主没给这个函数就照旧只查是不是对象。理由：发信、建单的参数缺一项，先问你、点完头才被对方退回，是白点。不对就不执行，因为是转来的，闸门（B-24b）在错误后面另起一行接上 `parameters of <名字>: <参数说明的紧凑 JSON，最多 2000 字节>`；服务中途改了工具，由连接层报 `the arguments of <名字> changed; new schema: {…}`（`connect.md` C-18），`use_tool` 原样带回。
- T-17 排序：先按字，再按意思。按字：英文按单词拆（下划线、驼峰也拆），中文按相邻两字拆，切词用 `find::terms`（`find.md` K-1），不另写；BM25（k1=1.2，b=0.75），名字权重 3、标签 2、说明 1；同分的便宜的在前（`free`，再按写的价钱从小到大，最后是 `unknown`），再同分按名字。用过至少 5 次的，按字的分乘 `0.8 + 0.4 × 成功率`，只在候选超过 40 个时。按意思：有检索模型就用，不看候选有几个，照 `find.md` K-32 把两份名次合起来，向量存 `~/.open-agent/tool-vectors.json`，取不到就只用按字那份。理由：你说中文、工具说明是英文，十个工具也会挑不到。`[route] policy` 写了 `command` 或包名的，`find_tool` 找工具（`kind = "tool"`）时把候选交给那个程序再排一次（`route.md` M-158，`do` 是 `choose.tool`），坏了照旧用这里的次序；技能、包、流程的名单不问它：它只认得工具全名。
- T-18 成败次数存 `~/.open-agent/tool-stats.json`：`{名字: {ok, err, last_ms}}`。`pick` 扩展在 `on_event` 里攒（经 `use_tool` 叫的，记在参数 `name` 写的那个工具名下，不记 `use_tool`；脚本里叫的，从父会话日志的 `script_call` 数，T-116），每 20 次或会话空闲时拿锁合并进去。

**为什么**

- 阈值要有数。Anthropic：选对的本事 “degrades once you exceed 30–50 available tools”，定义超过 10k token 才值得用查找（https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool.md ）。Playwright MCP 平均一个 581 字节（量了四个）：16384 字节约 28 个，加上自带的还在 50 以内；浏览器一整组约 11 KB，适用的专业会话仍须过完整的预算。
- 在闸门入口就换成真正的工具：OpenClaw 出过间接调用丢了授权的错（https://github.com/openclaw/openclaw/issues/201233 ）。
- 不自动塞工具候选：塞错了带偏，还占地方；它自己查一次就有。

**现有代码**：`crates/agent-runtime/src/effects/model.rs:64` 全量发；系统提示的列表 `crates/agent-runtime/src/assemble.rs:225-236`；找调用 `crates/agent-runtime/src/effects/gate.rs:343`，`crates/agent-runtime/src/effects/exec.rs:28` 也用它。**套用还是自己写**：BM25 约 80 行，不引检索库；整节约 700 行。

**怎么测**：正常 `small_set_all_direct`、`large_group_hidden_whole`、`three_steps_call`。出错 `use_tool_same_gate`（每种结论各跑一遍，直接叫和间接叫的批准事件逐字段相同）、`use_tool_bad_args_shows_schema`、`list_and_prompt_agree`。断电 `use_tool_unknown_after_crash`。不许误伤 `named_tool_never_hidden`、`browser_group_fits_default_budget`、`find_tool_works_with_few_tools`。真模型：`P15-D06` 的 40 题，工具单里接着 200 个假工具答；及格线只写在《04》第 11.2 节。

## 4 挑技能 {#tools-4}

**做完是什么样**：装了 100 个技能也不乱，你点名的一定先用。

**怎么做**（`pick` 扩展的 `before_model`）

- T-19 点名 = 你的话里有 `/<技能名>`、`$<技能名>`，或技能名紧挨着 `skill`、`技能`；`/`、`$` 后面只认小写字母开头的一个词（`$HOME`、`$PATH` 不算），后面紧跟 `/`、`.`，或前面紧挨着字母、数字、`/ . _ -` 的是路径，不算；步骤、角色的 `skills` 里写的也算。只是提到一个普通词（例如 `data`）不算点名，只加分。
- T-20 点名的：注入一条（`once = true`：只在下一次请求里出现，B-28，T-21 也是）`The user asked for the skill "<名字>". Read <路径> first.`，最多 3 个，排在最前；缺东西的接一句 `It needs <缺什么、怎么补>; offer to set that up first.`。点了没有的，按编辑距离给最像的一个：`there is no skill "<名字>"; closest: <名字>`。连最像的也差了三分之一以上的字（`look in /tmp`），当普通的话，不提示。
- T-21 没点名：技能列表没被截短（base B-124，完整目录 8000 字节，渐进开场 1024 字节，按实际发出档的渲染器判）就什么都不注入，说明都在系统提示里。截短了，才对每条新的用户消息用 `rank` 挑（按字、按意思都用，照 T-17）：词面先行，自动语义从本轮开始到 100 ms 截止，受剩余时间约束。到期或失败回词面并取消，按会话和用户消息序号丢弃迟到结果。独立纯寒暄无点名、无资料或历史指代时免语义，不跳过词面和明确要求。命中仍须准确，显式搜索保留 K-8 原三秒。最多 5 条、1500 字节，格式 `Skills that may fit this request:` 加每行 `- 名字: 说明 (路径)`。没有一条命中就不注入。
- T-22 分数相同按来源排：项目 > 你的 > 包。写了 `disable-model-invocation` 的只认点名。停用、缺依赖的不进候选：没点名就不推荐现在用不了的。
- 查询词是那条用户消息去掉资料（`shape::own`），步骤的说明就在它的头一条里。模型随时能用 `find_tool{kind:"skill"}` 再找。

**为什么**：列表放得下时，模型自己看说明选，比词面打分准。**现有代码**：`crates/agent-std/src/ext/skills.rs:27-56` 只列名字，归 base。**套用还是自己写**：复用第 3 节的 `rank`，约 160 行。

**怎么测**：正常 `named_skill_first`、`hundred_skills_top5`。出错 `named_missing_suggests`。断电不涉及。不许误伤 `short_list_injects_nothing`、`common_word_is_not_a_name`。

## 5 上网：搜、读、留来源 {#tools-5}

**做完是什么样**：`search` 找到网址，`fetch` 读成干净的文字，引用带链接、抓取时间和原句；页面没了就说没了。

**怎么做**

- T-23 `search{query, limit?=8（1–20）, site?, since?（YYYY-MM-DD）}`，报 `ReadOnly`、`Shared`，不问人。经 `mcp::Pool` 转给供应商。结果每条两到三行，中间空一行：

```text
1. <标题> (<日期，供应商给了才写>)
<网址>
<摘要，最多 300 字>
```
- T-24 供应商写在 `[search]`：`mcp`（服务名）、`tool`、`args`（例如 `{ query = "$query", numResults = "$limit" }`）。能用的词五个：`$query` `$limit` `$site` `$since` `$today`；按字面替换；这次没给的词，带它的那一项不发。`args` 里没有 `$site`，就并进查询词 `<词> site:<域名>`；没有 `$since`，就注明 `note: this provider ignores "since"`（下表写明并进查询词的除外）。结果多了，截到 `limit` 条。`mcp` 是下面四个名字的，`tool`、`args` 不用写：

| `mcp` | 服务怎么写 | `tool` | `args` |
|---|---|---|---|
| `exa` | 网页包自带 `https://mcp.exa.ai/mcp` | `web_search_exa` | `query = "$query"`、`numResults = "$limit"` |
| `tavily` | 你写 `[mcp.tavily]`：`https://mcp.tavily.com/mcp/` | `tavily_search` | `query`、`max_results = "$limit"`（它最少收 5，不到就给 5）、`include_domains = ["$site"]`、`start_date = "$since"` |
| `brave` | 你写 `[mcp.brave]`：`npx -y @brave/brave-search-mcp-server@<版本>`（写死一个版本，`connect.md` C-156），环境变量 `BRAVE_API_KEY` | `brave_web_search` | `query`、`count = "$limit"`、`freshness = "$sinceto$today"`、`text_decorations = false` |
| `deepseek` | 敲一次 `openagent connect add deepseek`（T-105） | `search` | `query`、`count = "$limit"`；`since` 并进查询词：`after:<日期>` |

  出处（2026-12-22 查）：“`web_search_exa` | Enabled by default”（https://docs.exa.ai/reference/exa-mcp.md ，参数在 https://github.com/exa-labs/exa-mcp-server ）；`minimum: 5`（https://github.com/tavily-ai/tavily-mcp/blob/main/src/index.ts ）；“Results per page (1-20, default: 10)”（https://github.com/brave/brave-search-mcp-server ，日期段的写法在它的 `src/tools/web/params.ts`）；“Restrict results to pages published after a date.”（https://api-docs.deepseek.com/guides/search/ ）。
- T-99 结果按样子认：① 文字块是 JSON 的，找带 `url` 和 `title` 的对象，摘要取 `summary description content text snippet` 里第一个有字的（空串当没有），日期取 `published_date publishedDate date` 的前 10 个字；② 是 `Title:` `URL:` `Published:` 这种一行一项的，摘要取 `Highlights:` `Content:` `Text:` 后面的字；③ 都不像：原文照给，前面加 `note: could not read this provider's result format`。没搜到（空的，或者整段就是 `No … results found` 那一句，有的供应商把它当错误回）：`no results for "<词>"`，不算出错。理由：各家格式都不同，也都会改；认不出时原文仍有用。
- T-25 没写 `[search]` 而网页包开着：用包里带的 Exa 托管服务，不要钥匙。开包那一次提问里写明 `searches go to exa.ai`。接了别家、没写 `[search]` 的，照旧用 Exa，不悄悄花你的钱。写了 `[search] mcp = "off"` 的（引导里去掉了网上搜索，`gateway.md` S-167）：不给 `search`，也不起 `exa`，浏览器和 `fetch` 照用；硬叫回 `search is turned off | to allow: openagent config set search.mcp exa`。理由：搜索词会发给别人，要能单独不要它，不必连网页包一起关。都没有：`search is not set up | to allow: openagent pack enable web, or set [search] mcp in config.toml`。用完免费额度（429）：`the search provider is rate-limiting; add a key (openagent secret set exa) or switch [search] mcp`。
- T-26 `fetch{url, raw?=false}`：只收 `http` `https`，别的 `only http and https links can be fetched: <网址>`；只发 GET；用 `net::guard::client`；全程 60 秒，到了 `timed out after 60 seconds: <网址>`；429、503 的 `Retry-After` 不超过 30 秒就等一次。按内容分：

| 内容 | 怎么回 |
|---|---|
| HTML（上限 5 MB） | 取正文转 Markdown；`raw=true` 给原始 HTML |
| 纯文本、JSON、XML、CSV | 原样 |
| 图片 | 图片块，规矩同 `read` |
| 其余（PDF、表格、压缩包，上限 64 MB） | 按附件存下（第 6 节，来源写网址），不碰工作区，所以仍报 `ReadOnly`；回 `saved <路径> (<类型>, <大小>)`。更大的，和超过 5 MB 的 HTML：`this file is <大小>; download it with bash: curl -L -o <名字> <url>` |

- T-27 处理整份响应和来源网址时，先按 `base.md` B-35 识别、标记和遮盖凭证，再截断、取标题、存内容块或附件。不能安全处理的内容不交付。文字页的回法：处理后的全文存成内容块（结果里带 `Block::Ref`），正文只给前 40000 字节、1800 行，用 `shape::material`（M-103）包住，后面的用 `read` 读 `blob:<hash>`。`ref` 写最后的网址；不是 HTML 的，标题用网址最后一段，没有就用主机名：

```text
[source s-3fa91c] <标题>
url: <最后的网址>   fetched: 2026-12-22T09:31:05Z   text: blob:<hash> (2310 lines)
<material from="web" ref="…">正文</material>
[cut at line 812; read blob:<hash> from line 813]
```

  时刻只在这几行和来源表里。流程的 `tool` 步骤交给下一步的是来源那条记录里的 `{source, url, title, text}`（`runner.md` R-80），没有时刻：页面一个字没变，隔一天再取，输出逐字节相同。

- T-28 取正文（`net/text.rs`）：编码依次看响应头、`<meta charset>`、BOM，都没有当 UTF-8；去掉 `script style noscript template svg iframe nav footer aside form`；有 `<article>` 或 `<main>` 且字数不少于全页四成就只取它。先数嵌套，超过 2000 层或转换出错，退回“只去标签”。转换放在 16 MB 栈的线程里。
- T-29 来源：每次读成一页，`ctx.emit("source", Source)` 记一条，跟着会话日志走，重启还在。

```rust
pub struct Source { pub id: String /* "s-" + final_url 的 sha256 前 6 位，撞了加长 */, pub url: String, pub final_url: String, pub title: String,
                    pub at_ms: i64, pub state: SourceState, pub text: Option<String> /* 读到的正文，blob hash */, pub also: Vec<String> /* 同一页以前几次读到的、不一样的正文，最多 5 份（T-32） */,
                    pub quotes: Vec<String> /* 引用过它的哪几句原文 */ }
pub enum SourceState { Ok, Gone(u16), Login, NeedsBrowser, Failed(String) }
/// 引用的原句在不在正文里：比的是人看到的字（T-134）。返回行号范围。
pub fn locate(text: &str, quote: &str) -> Option<(u32, u32)>;
/// 这棵任务树读过的全部来源，同一编号合成一条，also 在这时候算。这些会话是哪几个由调用方给（V 的 `Subject.sessions`）：`agent-std` 不认识任务。
pub async fn sources(store: &dyn Store, sessions: &[String]) -> Result<Vec<Source>, StoreError>;
/// T-28：网页字节变成标题和正文。`fetch` 用它，N 核出处变没变也用它。
pub fn page(bytes: &[u8], media_type: &str) -> Text;   // Text { title: String, text: String }
```

- T-30 引用写成脚注：`[^s-3fa91c]: <标题>. <网址>. Fetched 2026-12-22. "<原句>"`。教模型这样写的是网页包的技能 `packs/web/skills/web/SKILL.md`：照抄这一行样子，说明编号、网址、日期从 `fetch` 结果的头两行抄（浏览器读的页，从 `[source …]` 那一行和网址抄），原句照人看到的字逐字抄。验收（V）按编号找来源、用 `locate` 对原句，先看 `text`，没有再看 `also`。写引用时登记：`pick` 扩展看到 `write` `edit` `doc_make` `submit` `deliver` 的内容里有这种脚注，就把原句并进那条来源的 `quotes`，再 `emit` 一次，同一编号以最后一条为准。
- T-31 读不成的一律说清，不给正文：404、410 → `gone (404): do not cite this page; look for another source`；401、403、跳到登录页 → `this page needs a login; open it with the browser pack`；正文不到 200 字而页面有脚本 → `this page is built by JavaScript; open it with browser__browser_navigate`（包没开就写怎么开）。三种都记进来源表，状态照实写。
- T-134 **对原句，比的是人看到的字，不是 Markdown。** `locate` 把正文和原句各过同一遍再找：① `[字](网址)` 只留字，网址里成对的括号算网址的；`![…](…)` 整个去掉；② 只有数字的角标 `[12]`、`[^1]` 去掉；③ 去掉行首的 `- `、`1. ` 和全部 `* _ ~ # > | \`、反引号；④ 全角转半角，弯引号转直引号；⑤ 去掉空白和看不见的字符（U+00AD、U+200B、U+2060、U+FEFF）。留下的每个字记着原来在第几行，行号照原文给。除此以外一个字都不许差；原句过完是空的，算找不到。
  - 理由：存下来的正文是 Markdown，句子里有链接、加粗就夹着网址和星号。模型照人看到的抄，以前一定对不上，做对了的报告被退回去重做几轮，最后报没做成：这比漏判更坏。两边过同一遍，抄的时候带不带记号都行。
- T-32 浏览器读的页面也算来源，正文和 `fetch` 走同一个 `page()`。`browser_navigate`、`browser_snapshot` 成功，和点完换了一页的（T-123 的 `page` 变了），壳另取渲染以后的整份 HTML（内部叫 `page.content()`；超过 5 MB 的改取 `document.body.innerText`，当纯文本），放进结果的 `_meta["openagent/html"]`：`{url, media_type, body}`。
  - MCP 层只认网页包自己这个服务带来的（同 T-123）：过一遍 `net::text::page`，正文存成内容块，HTML 本身丢掉不存；给模型的文字在 `full page:` 后面多一行 `[source s-3fa91c] <标题>   fetched: <时间>   text: blob:<hash>`，它写脚注就抄这一行。它同时 `ctx.emit` 一条 `Source`，`text` 指这份正文，不指快照；不靠 `pick`：流程的 `tool` 步骤不装它。
  - 同一编号又读到不一样的正文，旧的挪进 `also`。理由：页面点开一段、换个筛选，网址不变，刚才引的那句也得对得上。
  - 没取到 HTML：快照照给，不记来源，末尾写 `note: this page was not saved as a source; read it with fetch before citing it`。
  - 理由：快照一行一个节点，一句话拆成好几行，拿它对原句一定对不上。

**为什么**：换供应商只改一行配置。默认选 Exa：“No API key is needed to try search and fetch, at a free rate limit.”（出处同上），装完就能搜。全文存块，不用再造网页缓存。

**现有代码**：`blob:` 的读法在 `crates/agent-std/src/tools/read.rs:25-41`。**套用还是自己写**：`htmd`（https://github.com/letmutex/htmd ）转 Markdown；嵌套太深会让进程崩（https://github.com/letmutex/htmd/issues/174 ），所以有 T-28 的保险。`encoding_rs` 解编码。自己写约 750 行。用哪个库由试验 T6 定，`P15-G05` 加库以前跑：30 个真网页至少 27 个正文完整，一万层嵌套的坏网页不崩。有一样不过就换 `legible`，先测它的嵌套上限，同样 30 页再转一遍；两个都不过，停下告诉 owner。

**怎么测**：正常 `gbk_page_readable`、`search_then_fetch_then_cite`、`provider_swap_by_config`、`deepseek_searches_with_one_line`、`quotes_registered_when_cited`、`web_skill_teaches_the_footnote_format`、`sources_cover_child_sessions`、`locate_sees_through_links_and_bold`、`browser_pages_become_sources`、`page_that_changed_in_place_keeps_both_texts`。出错 `one_letter_off_is_still_not_found`、`gone_page_marked`、`js_page_points_to_browser`、`ten_thousand_nested_divs`、`search_quota_message`。断电 `source_survives_restart`、`half_download_not_left`。不许误伤 `connecting_deepseek_does_not_switch_search`、`short_static_page_is_ok`、`fetch_localhost_dev_server_ok`、`big_file_points_to_curl`。

## 6 附件和看图 {#tools-6}

**做完是什么样**：你从命令行、网页、手机发来的文件，都知道是什么、从哪来、又生成了什么；图片、PDF、Office 能直接看。

**怎么做**（`tools/attach.rs`；各入口都调它，不各写一份）

```rust
pub enum Kind { Image, Pdf, Table, Document, Text, Audio, Video, Other }
pub struct Attachment { pub id: String /* sha256 */, pub kind: Kind, pub name: String, pub media_type: String, pub bytes: u64, pub path: String,
                        pub origin: Origin, pub derived: Vec<Derived> }
pub enum Origin { Path(String), Upload /* 网页传上来的 */, Url(String), Device(String) /* 你哪台设备的哪里：mac:~/Downloads/a.pdf；P15-C42 加 */, Message { channel: String, id: String }, From { id: String, how: String } }
pub struct Derived { pub how: String /* "text" "page-3" "transcript" */, pub path: String, pub id: String }
pub async fn take(dir: &Path, name: &str, body: impl AsyncRead, origin: Origin) -> Result<Attachment, AttachError>;
pub fn derive(dir: &Path, parent: &str, how: &str, file: &Path) -> Result<Derived, AttachError>;
pub fn from_path(dir: &Path, file: &Path) -> Result<Attachment, AttachError>; // 工作区里的：不抄、不限大小，`meta.json` 照写
pub fn adopt(dir: &Path, file: &Path, name: &str, origin: Origin) -> Result<Attachment, AttachError>; // 已经收全、对过 sha256 的：改名挪进来，不再抄，不看 T-34 的大小；你的设备交来的走它（connect.md C-193）
pub fn describe(a: &Attachment, pack_on: &dyn Fn(&str) -> bool) -> String; // T-36 那一行
pub fn size(bytes: u64) -> String; // T-34 的写法
pub fn known(dir: &Path, file: &Path) -> Option<String>; // 收进来时记的 sha256（T-61）
```

- T-33 类型先看文件头，再看扩展名；两样对不上按文件头，名字照留，提示里写明。老的 `.xls .doc .ppt` 文件头都是 `D0 CF 11 E0`，按扩展名分：`.xls` 是表格，另两种是文档。
- T-34 大小：图片 16 MB（内容块的上限），其余 200 MB。超了报 `attachment too large: 310 MB (limit 200 MB) | to allow: put the file in the workspace and give its path`。工作区里的文件给路径（`from_path`）不受限。大小只有一种写法，按 1024 算：不到 1 MB 写 `3 KB`（往上取整），1 MB 起四舍五入到一位小数，整数不带 `.0`：`2.1 MB`、`310 MB`；1024 MB 起写 GB，写法一样：`2 GB`、`5.2 GB`（P15-C42 加）。
- T-35 存到 `<会话或任务的工作目录>/attachments/<id 前 12 位>/`：原件、`meta.json`、派生文件。先写临时文件再改名；同样内容再来一次用原来的：`meta.json` 的 `origin` 留第一次的，返回的那份写这一次的。原件不改。渠道来的，C 另在工作区 `inbox/<日期>/` 放一份（`connect.md` C-81），给触发规则和人看；这里只认 `attachments/`。
- T-36 进上下文怎么写归 M（`route.md` M-125），这里只给一行，`describe` 出：`report.docx (document, 2.1 MB) from <来源>, at <路径>; read it with doc_read`。来源写 `path`、`upload`、网址、`telegram message m12` 或 `mac:~/Downloads/report.docx`（在你哪台设备的哪里）。工具：图片 `view`，PDF、文档 `doc_read`，表格 `python`，文字 `read`，音视频 `media_file`，别的 `bash`；它的包没开，后面接 ` (pack "docs" is off | to allow: openagent pack enable docs)`。`media` 包不在这一版里的（它第 4 批才进来），音视频那行不写用哪个工具、也不接开包那句，换成 `; this version cannot read audio or video yet`。理由：叫人去开一个还没有的包，白敲一次。名字和内容对不上，再接 `; the name says pdf but the content is not`。
- T-37 `view{path, page?, ask?}`，`path` 也收 `blob:`。图片直接给；PDF、Office 按页渲染（用文档包，150 dpi），渲染结果记成派生文件。没开文档包：`pages of this file need the docs pack | to allow: openagent pack enable docs`。
- T-38 当前模型看不了图，或写了 `ask`：用 `catalog::seeing`（`route.md` M-126）挑一个能看图的模型。普通图与私人图跨接收方均须 M-185 显式授权。发送前依最新身份、标签、接收方和预算再核，未授权或刚撤销则不发，不能只凭价格回退。合格才经 `ctx.model.ask` 问它，回文字。一个都没有：`no configured model can read images; add one to models.toml`。

**为什么**：内容块一块最多 16 MB、一个会话 1 GB，大文件不进。派生文件带原件编号，报告里的数才追得回哪一页。**现有代码**：图片识别 `crates/agent-std/src/tools/read.rs:231-243`。**套用还是自己写**：认文件头的表自己写（约 20 种）；共约 420 行。

**怎么测**：正常 `pdf_page_to_image`、`office_page_to_image`、`derived_links_back`、`origin_is_recorded_for_each_entrance`。出错 `renamed_exe_detected`、`too_large_says_way`、`recording_without_a_media_pack_says_so`。断电 `half_upload_not_listed`。不许误伤 `workspace_file_no_size_limit`、`text_only_model_can_still_view`。

## 7 能力包的共同规矩 {#tools-7}

**做完是什么样**：六个包随程序一起发。走过引导的，五个已经开好，直接说活就行（`gateway.md` S-167）；没走引导的，用到哪个开哪个，问一次。缺什么说得清，别的照用。

**怎么做**

- T-39 每个包：`pack.toml`、`tools/`（脚本）、`skills/`（怎么用好它）、B-115 的四样测试、锁文件。官方包按名字开：`openagent pack enable data`。自检是 `openagent pack check data --run`（`base.md` B-100），`doctor` 也跑它。
- T-40 `[mcp.x]` 和 `[[tool]]` 加 `place`，有先后的名单，默认 `["session"]`。前一个用不了才看下一个，用了哪个写进 `openagent connect list`（`connect.md` C-108）。程序由 `env::for_place` 起（`box.md` E-166）。`[mcp.x]` 再加 `only`，只露出写了的工具；你在配置里写 `+` 开头的，是在包写的名单上加：

| 值 | 在哪跑 |
|---|---|
| `session` | 当前会话的环境；会话本身在容器里时按 `image` 办 |
| `own` | 包自己一间，看不到你的项目，会话里的命令也碰不到它（`box.md` E-218）；写了 `share = true` 的几个会话共用 |
| `image` | 这个包声明的容器镜像，工作区挂在同一路径，命令用 `run_image`（本机的虚拟环境在容器里用不了）；没有容器引擎就看名单下一个 |
| `host` | 隔离外的本机。开包时单独列一行问：`runs outside the sandbox: <命令>` |

- T-41 Python 工具都写成 `run = ["uv","run","--offline","--frozen","--project","${PACK}/py","${PACK}/tools/x.py"]`，`UV_PROJECT_ENVIRONMENT=${DATA}/venv`。准备命令 `uv sync --frozen`，开包时联网跑一次，按锁文件的摘要记标记；那时没网，第一次用到再跑；引导里一次开五个包，放在后台一个一个跑（`gateway.md` S-167）。Python 由 `uv` 下载，机器上不用先有；`uv` 自己也不用：`data`、`docs`、`computer` 三份清单各写一段同样的 `[[needs.get]] bin = "uv"`（`base.md` B-242），五个平台都写，`min` 写做锁文件的那一版。理由：一台普通的 Mac 上什么都没有，一路回车以后第一句“分析这 20 份 Excel”就该做得成，不是先叫你去装 `uv`。
- T-42 缺东西的说法统一：`pack "<包>" needs <程序>; install it with: <命令>`。没网：`pack "<包>" is not prepared yet and there is no network; it will finish on first use`。清单里三种写法，两种轻重，`doctor` 的 `tools` 一项也照这个分（`gateway.md` S-60）：`[needs] bins` 是缺了整个包都没用的：缺了不能启用，启用以后才没了的是 `fail`，整个包停；`[[needs.get]]`（`base.md` B-242，机器上没有就自己下，官方包要的 `uv`、`node` 都这么写）和 `[needs] install = { node = "<装法>" }`，缺了只影响用到它的工具，是 `warn`，包不停。装法三个系统不同的写 `{ macos = "…", linux = "…", windows = "…" }`；`[[needs.get]]` 旁边也写一行 `install`，下不成时照着说。起程序时命令的第一个词找不到（Windows 上的 `python3` 先照 `base.md` B-321 换名字试），就回上面那句；准备命令因为没网没跑成，就回没网那句。会话里的 agent 可以替你发开包、加包的命令：变成一条待办，你点一下就办（约定第 7 节）。
- T-43 每个 `[[tool]]` 写全 `class`、`target`、`files`（`act.md` 2.2；读过哪些数据也按 `files` 算）。脚本输入一个 JSON，输出一个 JSON `{ok, text, files:[{path, how, from}], warnings:[…]}`；`files` 自动登记成派生文件；`warnings` 原样给模型，不许吞。整个输出是一个对象、`ok` 是真假、`text` 是文字的，才照这种格式拆，别的照 `base.md` B-97 原样当结果。可以多回一个 `data`（任何 JSON）：给程序用的那份，不给模型看，由 `run.rs` 放进工具结果的结构化内容；写了 `output` 的工具对的就是它（`base.md` B-289），流程步骤的输出也用它（`runner.md` R-80）。没回 `data` 的，和没有这个键一样。理由：`text` 是写给模型看的话，“合计 35”里取不出数，下一步要的是 `{{steps.sum.output.total}}`。
- T-102 包里的 `connections/` 模板，HTTP 工具的 `method` 不是 `GET`、`HEAD` 又没写 `class` 的，`pack check` 当场归进“不能启用”，不等到运行时：`connections/crm.toml: tool "create_note" can change things but has no class; add class = "change"`。只查得出这一种；`[[tool]]` 没写 `class` 的照 `base.md` B-183 推，你自己写的连接文件照 `connect.md` C-39 只提醒。理由：模板是给别人用的，漏了类别，别人那里就会该问的不问。
- T-144 **官方包也照清单跑**（`base.md` B-295），`[permissions]` 写全，免得一收窄就坏：

| 包 | `net` | `read` | `write` | 为什么要这么多 |
|---|---|---|---|---|
| `web`、`connectors` | `["*"]` | `[]` | `[]` | 本来就是上网的；要传的文件在工作区里 |
| `data` | `["*"]` | `["~"]` | `["~"]` | `python`、`sql` 跑的是你要的任何代码，读写和 `bash` 一样 |
| `docs`、`media` | `["*"]` | `["~"]` | `["~"]` | 天天是“帮我看看下载文件夹里那份”；只读文件的四个工具照旧 `net = "off"` |
| `computer` | `[]` | `["~"]` | `["~"]` | 整理文件、在虚拟桌面里点窗口都用不着网；要下载用网页包 |

  `["~"]` 是会话看得到、写得到的那些，不多一处。理由：收窄是防别人的包，不是让自带的变笨。
- T-44 脚本只读原件，写新文件；目标已存在就换名字，除非参数写了 `overwrite: true`。
- T-98 六个包各带一份 `examples/`（B-115），例如网页包的 `Compare the price of three laptops and put them in a table with links.`。它既是聊天页空着时的提示，也是 `each_pack_enable_and_run` 跑的那一句。

每类至少一个真能用的，验收在真东西上跑：

| 类 | 真能用的那个 | 在哪验 |
|---|---|---|
| 搜索、抓取 | Exa 托管 MCP；`fetch` | 每批末 10 个真网站 |
| 浏览器 | Playwright MCP + Chromium | 本机测试站；每批末真网站 |
| 数据、SQL | Python 环境；DuckDB 连 SQLite、Postgres | CI 里真跑，Postgres 用容器 |
| 文档 | LibreOffice、pypdfium2、tesseract | CI 里真渲染 |
| 电脑 | 容器里的虚拟桌面 | Linux CI 真起 |
| 连接器 | GitHub（令牌或 `gh`） | 真测试账户，每批末 |
| 音视频 | ffmpeg；你配的语音、生图服务 | CI；要花钱的先问你 |

**为什么**：`place` 是逼出来的。macOS 的隔离里起不了 Chromium：“sandbox blocks Chromium/Playwright launch — MachPortRendezvousServer bootstrap_check_in denied (1100)”（https://github.com/openai/codex/issues/31560 ）。放外面、管住入口，比关掉 Chromium 自己的隔离安全。用 Python：表格、文档的库都在那边。

**现有代码**：没有。**套用还是自己写**：`uv`；共同部分约 60 行 Python。

**怎么测**：正常 `each_pack_enable_and_run`（空家目录，跑它 `examples/` 里那句）。出错 `missing_uv_says_how`、`no_network_defers_setup`。断电 `setup_killed_reruns`。不许误伤 `one_missing_program_keeps_other_tools`。

## 8 网页包：浏览器 {#tools-8}

**做完是什么样**：能打开网页、点、填、选、开多个标签、上传下载、截图。用自己的浏览器，不碰你平时那个。要登录时把窗口交给你，弄完它接着干。只有付款、发布、删除、用你的账号发东西才问。

**怎么做**

包里：`browser.mjs` `identity.mjs` `secrets.mjs` `setup.mjs`（只用 Node 标准库）、锁死版本的 `@playwright/mcp` 0.0.88、`skills/web/`。要 Node 20 以上，机器上没有就自己下；怎么装见 T-94。

- T-45 `browser.mjs` 是一层壳：MCP 消息原样转给 Playwright MCP，另管启动参数、露出哪些工具、身份和交接、文件和地址。`place = ["host"]`，浏览器自己那层隔离用哪种照 T-110。起 Playwright MCP 时一定明写 `chromiumSandbox`：`browser.json` 的 `sandbox` 正好是 `bwrap` 才写假，别的（没写、读不懂也算）都写真。理由：不写的话，Linux 上它对下载来的 Chromium 默认是关的。
  - 露出 16 个：`navigate navigate_back snapshot find click type press_key select_option fill_form file_upload handle_dialog tabs take_screenshot wait_for evaluate console_messages`；自己加 3 个：`browser_identity`、`browser_handoff`、`browser_fill_secret`（T-104）。
  - 默认不露 `browser_run_code_unsafe`：它在隔离外跑任意代码。你写了 `[mcp.browser] only = ["+browser_run_code_unsafe"]` 就露出，按次问（`other`）：叫两次问两次，除非你选了“以后都行”。
  - 换后端的口子只有两处：`readSnapshot(result)`（快照怎么读，出 T-100 那种样子）、`stopBrowser()`（怎么收干净：先请它自己退，2 秒没退就停掉整组，再核对进程真没了、身份的锁放开了）。以后换 `agent-browser` 只改这两处和启动参数；它的试验不挡这一版。理由：Playwright MCP 还是 0.0.x，快照格式会变。
- T-46 **身份**：默认没有，`--isolated`，关了就忘。`browser_identity{use:"work"}` 换成有登录的：`--user-data-dir ${DATA}/host/profiles/work`，0700（`host/` 在隔离里看不到，`base.md` B-212：里面是你的登录）；不带参数就列出来。名字是 `[a-z0-9-]`，最长 32。岗位、角色写了 `identity`（键在 `base.md` B-80 ①）的开场就用它：起壳时环境变量 `OA_IDENTITY` 带着名字（`base` 给）。名字不对：`bad identity name "<名字>"; use [a-z0-9-], at most 32 characters`。换身份会关掉当前浏览器。
  - 带用户目录的，启动参数都加 `--restore-last-session`，T-48 的普通窗口也加。理由：很多后台、网银、公司系统的登录 cookie 不写过期时间；Chromium 平常一启动就把这种删掉，写了“接着上次”才读回来，Playwright 默认那串参数里没有它。不加的话，每交接一次就又要你登一次。崩了重开也只是把那一页从缓存里读回来，付过的款不会再付一遍。
  - 会话正常收工，壳先把标签都关到只剩一张 `about:blank`，再请浏览器退：登录还在，下一个会话不会把上回的网页又翻出来。
- T-47 一个身份同时只给一个会话（锁文件 `host/profiles/work.lock` 写进程号，进程没了就接手）：`identity "work" is in use by another session; wait, use another identity, or browse without login`。
- T-48 **交给你**：`browser_handoff{why, url?}` → 没用身份的先照 T-135 建一个 → 记下停在哪（`${DATA}/host/profiles/<名字>.handoff.json`，有哪些键见下）→ 关掉受控的浏览器 → `browser.mjs` 用同一份用户目录另开一个**普通窗口**，不接控制通道，停着的那一页跟着开回来（T-46），写了 `url` 的再多开那一页；启动参数里带上和受控浏览器一样的 `--use-mock-keychain --password-store=basic`（[Playwright 默认带的](https://github.com/microsoft/playwright/blob/main/packages/playwright-core/src/server/chromium/chromiumSwitches.ts)）：用哪把钥匙加密登录由它们定，两边不一样，macOS 和 Linux 上你登录好了，受控浏览器也解不开。窗口没关之前，`browser_*` 都回 `the user has the browser; it comes back when they close the window`，我们重启过也一样；只有 Windows 上窗口和我们在同一个作业对象里，我们没了它也没了，重开以后就当你关了窗口。模型用 `ask_user` 请你登录，别的活照做。
  - **那份文件的键只在这里定**，一行 JSON，先写临时文件再改名：`session` 哪个会话交出去的（`OA_SCOPES` 里 `session:` 那一行）、`url` 停在哪一页、`account` 认出来的账号（认不出写 `null`）、`epoch` 交出去时是几、`pid` 那个窗口的进程号（窗口起来以后补上；没补上就断了的，当窗口没开）。身份就是文件名，不另写；收回来（T-49）就删。
  - 壳一起来先找一遍：`session` 是自己的、锁文件（T-47）里的进程又已经不在的，就是断在半路的那次，接着用那个身份和 `epoch`。`pid` 还活着的，别的会话要用这个身份照 T-47 回；用别的身份、不用身份的，照常开自己的浏览器。
  - 理由：几个会话共用一份，两个窗口同时开着就互相盖掉；不写是谁交的，新开的会话会把别人的窗口当成自己的，它的浏览器一直停着。
- T-135 **第一次登录也留得住：没用身份的，先建一个再交给你。** 名字取这一页（写了 `url` 就是它）的主机名：去掉开头的 `www.`，不在 `[a-z0-9-]` 里的字换成 `-`，去掉头尾的 `-`，最长 32：`shop.test` 就是 `shop-test`。已有同名的直接用，不往里导，里面可能是你早先的登录；没有的，把现在的 cookie、localStorage 导进去（就是 T-58 的 `import`），导成了才关原来的浏览器；新建的身份没有“上次”，窗口直接开记下的那个网址。被别的会话占着，照 T-47 回。一页都没打开、又没写 `url`：`open the page first, or pass url`。
  - 回来以后这个会话就用它，对比那行后面多一行 `signed in as a new identity "shop-test"; it stays on this machine. Remove it with: openagent connect logout web --identity shop-test`；用的是已有的，写 `using the saved identity "shop-test"`。
  - 断在导入半路：没有半个身份，再叫一次重来。
  - 理由：没用身份的浏览器，状态只在内存里，一关全没。照拦下来那句话（T-53）去交接，你登好了，它回来还是没登录，又请你登一次。
- T-49 **收回来**：窗口关了，下一次调用就重新用受控方式打开，当前标签选停着的那一页（T-48 那份文件里的 `url`；没有就是最后一张不是 `about:blank` 的），空白的关掉，先回新快照和对比 `url: <前> -> <后>; account: <前> -> <后>`。旧元素编号作废，`epoch` 加一，之前批过的都不算。账号从导航区的邮箱、`@名字`、`Signed in as …` 里认，认不出算变了。
- T-50 用着身份却看到密码框，或网址里有 `login signin sso auth`：结果末尾加 `[login needed: <主机>, identity "<名字>"]`，技能里写明下一步是交给你。没用身份的只看有没有密码框，网址里的字不算：`[login needed: <主机>, no identity; to sign in call browser_handoff]`。只停这一步。
- T-51 **哪些要问**：`tools/browser.rs` 里一个纯函数，act 的闸门调它。页面从壳最近取的那张整快照里认（T-123），不信模型自己写的 `element` 说明。

```rust
pub struct Page { pub url: String, pub title: String, pub identity: Option<String>, pub account: Option<String>, pub epoch: u32 /* 交还一次加一 */,
                  pub nodes: Vec<Node>, pub dialog: Option<String> /* 开着的弹窗的文字 */ }
pub struct Node { pub id: String /* 快照里的 e5 */, pub role: String, pub name: String, pub value: Option<String>, pub level: u32 /* 行首缩进第几层；节点照原来的次序排，谁包着谁由它算 */ }
pub fn page(result: &str) -> Option<Page>; // 从壳给的整张快照里认（T-123）；没有快照是 None
pub enum WebAct { Free, Pay, Publish, Delete, Send, Unsure, Other /* 照 other 问，不再问小模型 */ }
pub fn classify(tool: &str, args: &Json, page: Option<&Page>, signed_in: bool, mine: &[PathBuf] /* 工作区、附件、临时目录 */) -> (WebAct, String /* 给人看的一句 */);
pub const PACK_OFF: &str;   // the web pack is off | to allow: openagent pack enable web；`program` 是 None 的几处都拿它
pub fn digest(args: &Json, page: &Page) -> String;     // 网址、按钮文字、身份、账号、epoch、表单里的值，各取 sha256 前 16 位，按这个次序用 `.` 连起来
pub fn changed(old: &str, new: &str) -> Vec<&'static str>;   // 两个 digest 差在哪：url button identity account form；epoch 变了也算 account
```

| 先后 | 情况 | 结论 |
|---|---|---|
| 0 | `browser_run_code_unsafe` | `Other` |
| 0 | `browser_evaluate` | 有身份 `Other`，没有 `Free` |
| 0 | 上传的文件有一个不在 `mine` 里（T-54） | 有身份 `Send`，没有 `Other` |
| 1 | 打开、后退、快照、等待、截图、标签、只填不交（含 `browser_fill_secret`）；弹窗点取消；按钮就叫 `cancel` `close` `back` 取消 关闭 返回 | `Free` |
| 2 | 目标是搜索框，或文字含 搜索 筛选 排序 上一页 下一页 购物车 `search filter sort next previous cart` | `Free` |
| 3 | `pay buy purchase`、`place order`、`subscribe`（同一页看得到价钱才算：`$ € £ ¥` 加数字，或 `/mo` `/month` `/year`；看不到的照第 7 行）、付款 支付 购买 下单；或同一表单有卡号框 | `Pay` |
| 4 | `delete remove discard` 删除 移除 清空 注销 | 有身份 `Delete`，没有 `Free` |
| 5 | `publish post tweet deploy` 发布 发表 上线 | `Publish` |
| 6 | `send reply comment`、`apply`（同一表单里有上传框、多行文字框或邮箱框才算，不然是筛选、优惠码，当 `Free`）、发送 回复 评论 投递 | `Send` |
| 7 | 提交 确定 继续 `submit ok confirm`、回车；按钮文字里有汉字和 ASCII 以外的字母（`送信` 里的假名、`Отправить`、`Löschen`），或整个文字就是名单里的外语词：`enviar comprar pagar borrar envoyer payer acheter supprimer senden kaufen bezahlen invia paga elimina`；快照里找不到那个编号 | 有身份 `Unsure`，没有 `Free` |
| 7 | 手里没有这一页的快照（`page` 是 `None`） | `Unsure`，不看有没有身份 |
| 8 | 其余点击 | `Free` |

  - 英文按整词比。链接多半只是打开网页，文字不超过 3 个词（中文 8 个字）才比 3 到 6。弹窗点“确定”按弹窗的文字算。`localhost`（含 `127.0.0.1`、`::1`）一律 `Free`。删的词排在发布、发送前面，不然 `Delete post`、`删除评论` 会当成发布。
  - 编号对不上的，没有身份时放过：Playwright 自己不认不在最近快照里的编号，点不出去。
  - `Unsure` 怎么问、有身份时上传算哪类，归 `act.md` P-19、P-20；没有身份时往没去过的网站填字、跑脚本、传文件要不要问，归 P-125、P-126。有身份时跑脚本选了“这个网站以后都行”，同一个网站不再问；`digest` 里另算进脚本全文，批的是哪一段就跑哪一段。
- T-100 快照是 Playwright MCP 给的文字（`Page URL:`、`Page Title:`、一行一个 `- button "Pay" [ref=e5]`）。壳在每个 `browser_*` 结果的第一行加 `[browser: identity work, account a@x.test, epoch 2]`，没有的那项不写，没用身份写 `[browser: no identity, epoch 1]`。`page` 只认第一行的这一句，网页正文里写一样的字骗不了它。方括号后面由 MCP 层接三个空格和 `fetched: 2026-12-22T09:31:05Z`（主程序的钟，写法同 `fetch`，T-27），壳自己不写；用例里只写方括号那一段的，查的是这一行的开头。理由：要交“每行带来源和时间”的表，模型看不到时刻就只能编。
  - 没起名字的 `<form>` 快照里只是 `generic`，也不写框的种类：同一表单照缩进认，种类照名字认（P15-T14 的说明）。
- T-123 **每次动作以后，壳自己再取一张整快照，归类只看这一张。** `@playwright/mcp` 0.0.88 的点击、打开网页，结果里只有一小段变化和一个文件链接，没有整张快照；元素编号每换一页从 `e1` 重数。照旧从结果文字里认，新页的 `e5`（`Place order`）会被当成旧页的 `e5`（`Continue`），不问就点下去。所以：
  - 壳给 Playwright 的 `--output-dir` 是 `${DATA}/host/out/<会话>/`：它自己存的截图、下载都在这里，会话删了就跟着删（`base.md` B-157），不进备份（`gateway.md` S-99）。每个会改页面的动作做完，它内部再调一次快照，把整张放进结果的 `_meta["openagent/page"]`：`{url, page, text}`，`page` 是第几张网页，换一次网页加一；`text` 的第一行也是那句 `[browser: …]`。MCP 层只认网页包自己这个服务带来的这一项，别的服务带了就删掉；存成内容块，给模型的文字第二行写 `full page: blob:<hash>`。
  - 模型看到的：打开网页、`browser_snapshot` 给整张；别的动作只给变化和那一行链接，要全的自己 `read`。
  - `act.md` P-19 归类以前，按最近一次 `browser_*` 结果第二行的链接取那一张；没有这一行，或者取不到，`page` 就是 `None`，照上表最后一行问。不许因为没有身份、没有快照就放行。
  - 点以前，壳再看一眼现在是第几张网页，和最近给出去的不一样就不点，回 `the page changed since your last snapshot; nothing was clicked` 加新的整快照。断电、浏览器死了照 T-56。
  - 理由：编号是跟着网页走的，拿旧的那张去认新的编号，付款会被当成翻页。顺带省字：每次动作不再把整页塞进对话。
- T-52 “这个网站以后都行”记一条授权：`conn = "web/<身份>"`（没用身份是 `web`）、对象是主机。身份放进连接名：给 `work` 的不会盖住 `home`。批准绑定 `digest`，执行前再算一次，变了就不做：`blocked: click "Place order" on shop.test (form changed) | rule: the page changed after it was approved | to allow: take a new snapshot, then call it again to ask`。括号里是 `changed` 给的，几样就用逗号隔开。
- T-53 密码框、验证码框（名字里有 `captcha`、`verification code`、`one-time code`、验证码，或在 reCAPTCHA、hCaptcha、Turnstile 的框里）不替你填：`blocked: fill a password field | rule: passwords stay with the user (web pack) | to allow: call browser_handoff, or ask the user to run openagent allow add password --conn web --to shop.test`。验证码框只显示上述提示到 `call browser_handoff` 为止，永远不建议加密码授权。`localhost` 和内网仅免普通的字段限制。密码存过、又绑了这个主机的，拦的又是密码框（验证码框不算，壳也不填它），末尾在最前面多一样 `call browser_fill_secret with "shop_test"`（T-104）。
  - 你敲了那条命令，这两种框在**这个主机**上只解除字段限制。P-110（含星号）、内网和本机都不能解除凭证规则。受信界面允许本人在隔离窗口填入，工具只能传字段选择，拒绝从模型参数、邮件和工具结果回填密码或验证码；自动登录只走 T-104 的受信密码槽，验证码交还本人；别的主机、别的身份照旧拦（用着 `work` 时命令里是 `--conn web/work`）。主机按那个框所在的那层网页算，同 T-104。和“点按钮以后都行”是两条，`publish`、`send` 的授权不顶用（`act.md` 4.1，类别名 `password`，只能由你加）。
  - 壳每次要填时自己读 `~/.open-agent/grants.toml`，读它的小函数在 `identity.mjs` 里。有哪些键、怎么写，只在 `act.md` 4.1 的样例里定（P-36 写的，一键一行）；这里只认五个：`class` 是 `password`、`target` 是这个主机或 `"*"`、`conn` 没写或对得上、`until` 没写或没到、`scope` 在环境变量 `OA_SCOPES`（这个会话算在哪些范围里，一行一个，`base` 给）里。所以加了、收回都马上算数；读不懂的那条当没有。
- T-104 **存过的密码由壳填**。可信壳只向绑定站点注入，凭证没有暴露给会话时仍按原规则办。回显、截图和快照在交出或写盘前先按 `base.md` B-35 遮盖，不能遮就不保留。`browser_fill_secret{ref, name}`，模型只给名字，看不到真值。你存一次：`openagent secret set shop_test --host shop.test`。壳直接读 `~/.open-agent/secrets/`，这把钥匙的 `hosts` 里有**那个框所在那层网页**的主机才填（问浏览器，不信快照；嵌进来的框架算它自己的主机），还要用浏览器实际状态核实为密码字段、站点与身份绑定、可信安全源及最终表单送达的协议/主机/端口。仅绑定主机时限同源 HTTPS 默认端口，其他端口须显式绑定，测试用受控本地假站的随机端口由夹具明确指定。填前和提交时核对同一页面代、框架及实际提交地址，禁止跨源跳转携值。模型先前注入脚本、提交处理程序不可约束、目标改变或无法保证隔离时，不给真值或立即清空并中止，换干净页由本人接管。不能仅靠事后清框。成功回 `filled "Password" with [secret:shop_test]`。验证码框照 T-53，仍交给你。
  - 没绑，或绑的是别处：`blocked: fill a password field | rule: secret "shop_test" is not bound to evil.test | to allow: call browser_handoff, or run openagent secret set shop_test --host evil.test`。本机地址也要绑：不然它自己起一个网页就把值骗走了。没有这个名字：`no secret named "x"; saved for this site: shop_test`，一把都没有写 `none`。
  - 真值不出壳：回给模型的文字里换成 `[secret:shop_test]`；不足 8 个字符的遮输入框和回显，原有无关订单号不动，不能确定的新增片段扣住。填过以后要跑 `browser_evaluate`、`browser_run_code_unsafe`，先把那个框清空再跑，结果加一行 `the password box was cleared before this script ran; fill it again before signing in`。
  - **壳管住文件输出**。Playwright 的快照、控制台和截图只把检查过的版本写进 `host/out/<会话>/`。不能在写盘前接管的自动留存要关掉。用户下载文件照 T-54 原样移交，交给会话前另过 B-35。
  - 填不用问你；点提交照旧过 T-51。包清单写 `[needs] secrets = ["*"]`，只取绑了当前主机的。
  - 理由：测试账号不用每次等你；不用把密码交给模型。
- T-54 下载先进会话临时目录，下完挪到工作区 `downloads/`，文件名只取最后一段（Chromium 交过来以前已经去掉开头的点、把 `/` 换成了 `_`，所以 `../../x.csv` 到手是 `_.._x.csv` 这样的，照存，不去还原）。没用身份时，上传工作区、附件目录、临时目录里的不问（读过外面的话、又是没去过的网站，问一次，`act.md` P-126；你说过这个文件或这个网站的不问）；别处的文件问一次，写明哪个文件、传到哪个网站，两个选项：这个文件；这个目录以后都行（授权的对象是 `<目录>/`）。用着身份时，上传本来就一律按 `send` 问（`act.md` P-19），两件事合成这一次。算哪个文件，都看解开链接以后的那个（T-126）。隔离里看不到的目录（`box.md` E-14：私钥、登录状态）照旧拦：`blocked: upload <路径> | rule: this folder is hidden from the agent (config.toml) | to allow: copy the file into the workspace first`。
- T-55 不开云元数据地址、我们自己的端口。`file://` 壳一律不开；工作区里的文件由主程序换成一个临时的本机地址再交给它（T-126），所以它看得到自己做的网页。
  - **收紧以后（`act.md` P-127），别的网页领不到本机。** 主程序每次叫壳都带 `_meta["openagent/local"]`：许去的本机端口（T-126 那个临时地址的），或者 `"all"`（P-125 那一问你答过，还管着）。收紧的那一刻浏览器开着的，主程序自己先带着这一项叫壳一次，叫完那条结果才落盘：坏网页可以早就开着，等着取。壳收到它，就给每个标签、每个框开 CDP 的 `Fetch`，去本机的请求（认法同 P-125）不许去的一律掐掉（WebSocket 不经过它，拦不住，照实写进 P-61）；整页跳过去的，结果里另加一行 `blocked: open http://localhost:8000/x.html | rule: a page sent the browser to a server on this computer | to allow: call browser_navigate with that address`。没收紧的不带这一项，壳什么都不多开；断电重开照日志里的 `narrow` 记录接着带。理由：信里的网址回一个 302，页上放一个链接、一句 `<script src>`，会话自己起的本机网页就被带了出去，一次都没问你；Playwright 的 `route` 看不到跳转后的那一跳，CDP 看得到。
- T-126 **浏览器要用的本机文件，主程序先备好再交给壳**（`env/hand.rs`，由 `ext/mcp/tool.rs` 调；只对网页包自己那个服务；过完闸门、发出去以前做）。
  - **打开**：`browser_navigate` 的 `url` 是 `file://…`、`/` 开头的，或者没有 `://`、照工作区找得到的（`site/index.html`），就换成 `box.md` E-202 的地址，一个会话开一个 `Page`，会话关了它也关；结果多一行 `[file: site/index.html]`。这是本机地址，不问（T-51），也不算去了没去过的地方。`Page` 的 `net` 照会话现在的网给：日志里有 `narrow` 记录的（`act.md` P-127），给 `Only(PAGE_NET 加这个会话去过的主机)`（你给过对象是 `"*"` 的 `host` 授权的，照旧给 `Open`），断网的给 `Off`；别的给 `Open`，和以前一样（开会话时就是名单的，浏览器自己走名单代理，T-57）。收紧了、名单变了，下一次打开换一个新的 `Page`。收紧以后那一行写成 `[file: site/index.html; this chat is limited: the page loads only from sites already used and common CDNs, and links to other sites do not open here; call browser_navigate with their address]`，去那个网址照平常问不问（P-57）；页里少了图、脚本，模型看得到是为什么。工作区以外的、看不到的：`blocked: open <路径> | rule: the browser opens local files only from the workspace | to allow: copy the file into the workspace first`。路径里有一段以 `.` 开头的：`blocked: open <路径> | rule: files and folders that start with a dot are not shown to the browser | to allow: copy it to a folder without a dot and open the copy`。
  - **上传**：`browser_file_upload` 的每个路径先问 `env.resolve(Read)`。要不要问你、批准绑定的内容（`act.md` P-48），都按解开链接以后的真实路径算。放行以后抄一份到 `${DATA}/host/upload/<会话>/<序号>/<原来的文件名>`（修改时间照原来的），壳只拿到这一份；再拿抄本照 P-48 算一次摘要，和放行时的不一样就删掉、不传：`blocked: upload cv.pdf | rule: the file changed after it was approved | to allow: call it again to ask`。传完就删，会话关、下次启动时再清一遍。
  - 断电：抄到一半的没有交给壳，什么都没传出去；留下的那份下次启动删。
  - 理由：工作区里的 `a.pdf` 可以是一个指到 `~/Documents/tax.pdf` 的链接，照名字看是“工作区里的不问”；会话碰不到抄出来的那一份，你点头以后也换不掉。看自己做的网页是最平常的事，原来一律不开。
- T-56 浏览器死了：重开一次，回 `the browser was restarted; the page state is gone, take a new snapshot`。正在做的那一下**不重做**，加一句 `it may or may not have gone through; check the page first`；属 3 到 6 类的按“结果不明”记账。
- T-57 项目写了断网的，当名单是空的（`box.md` E-233）。凭证会话无论何时收紧，都在交出材料前让已开和新开的标签页、框架和后台连接受 `act.md` 第 6.2 节约束。每次导航、跳转、子请求、表单、上传、脚本、预连和 WebSocket 都核对实际去处，批准前零出站。仅靠 T-55 的 CDP 拦截不够，无法约束时拒绝这条路径，交还用户。T-126 的星号和常用站点名单不能覆盖此规则。
  - 其余会话按原网络模式启动。开会话时网络就是名单的（半路被 `act.md` P-127 收紧的不算：壳起得再晚也不设 `HTTPS_PROXY`，网页归 P-57、P-125 管，不然你点了头的网站，图片样式一样也出不来），`box.md` E-166 起壳时给代理地址（`HTTPS_PROXY`），壳把它交给浏览器的 `--proxy-server`，下载也走它。隔离管不住这个进程，所以认代理由壳保证。拿不到地址就不起：`blocked: start the browser | rule: this session may only reach listed sites, and the proxy that checks this is not running (config.toml) | to allow: run openagent doctor, or switch to the balanced preset`。
- T-58 没有屏幕的机器（认法同 `connect.md` C-22 第 4 步：Linux 上没有 `DISPLAY`、`WAYLAND_DISPLAY`，或者哪个系统都算的，是 ssh 连进来的）：`this machine has no screen; sign in on another machine, then: openagent connect login web --identity <名字> --state <文件>`。命令归 C（`connect.md`），它把文件转给身份模块：`node identity.mjs import <名字> <文件>`；有屏幕的那台用 `export <名字> <文件>` 导出。文件是 Playwright 的 storage state（cookies、localStorage），0600；导入先写临时目录 `profiles/.<名字>.new-<进程号>/` 再改名，成了提醒你删掉文件。已有同名的先改成 `.<名字>.old-<进程号>`，换好再删；断在半路的，下次用身份、列身份以前先收拾。没用身份的，句子里的名字照 T-135 起。`remove <名字>` 删掉一个身份的整个目录，正被会话用着的照 T-47 回。第 4 批起那句话前面多一条路：`this machine has no screen; open this chat in the web console and press "Take control", or sign in on another machine, then: …`（T-140）。
- T-94 **隔离外要跑的都放 `${DATA}/host/`**，会话里的命令看不到、换不掉（`base.md` B-212）。装它的是 `[needs] setup` 里的 `{ run = ["node", "${PACK}/tools/setup.mjs"], place = "host" }`，开包提问时单独列一行，点了头才跑。`node` 和 `npm`：机器上有 20 以上的就用它，没有就照 `[[needs.get]]` 下到 `host/get/`（`base.md` B-242，`whole = true`，`npm` 在里面）；`setup.mjs`、`browser.mjs`、`identity.mjs` 都由这一个起。四步：① 把 `package.json` 和锁文件抄进 `host/`，在那里 `npm ci --ignore-scripts`；② 机器上有 Chrome 就用它，没有就把 Chromium 下到 `host/browsers/`；③ 照 T-110 真起一次，定下用哪层隔离；④ 最后写 `host/browser.json`：`{path, version, sandbox}`，先临时文件再改名。断在半路就没有这个文件，再开一次包接着做。
  `browser::program(dirs: &Dirs) -> Option<PathBuf>` 读 `browser.json`。出 PDF（T-70）、渲染和看网页（`verify.md` V-39、V-44）都用这一个。回 `None` 就是网页包没开：`the web pack is off | to allow: openagent pack enable web`。
- T-110 **坏网页动不了你的账户：浏览器自己那层隔离，三档写死先后**。`setup.mjs` 每次都真起一次：`<程序> --headless=new --no-first-run --user-data-dir=<host/ 里新建的空目录> --dump-dom about:blank`，20 秒内退出码 0、打印里有 `<html` 才算起来了；试完删掉那个目录。
  1. 参数里没有 `--no-sandbox`，起来了 → `sandbox = "chromium"`。三个系统都先试它；macOS、Windows 只有这一档。
  2. 只在 Linux：没起来，错误里有 `No usable sandbox`、`without --no-sandbox`、`Failed to move to new namespace` 之一，又找得到 `bwrap`（`box.md` E-34）→ 写好 `host/chromium-in-bwrap`（T-111），拿它再起一次，起来了 `path` 就是它，`sandbox = "bwrap"`。
  3. 都不成：不写 `browser.json`，退出码 1，网页包里搜索照用，浏览器说 `pack "web" cannot put the browser in a sandbox: <Chromium 报错的第一行> | to allow: <办法>, then run openagent pack enable web`。办法先看上面的：在容器里（E-110 那几样）→ `start this container with --security-opt seccomp=unconfined --security-opt apparmor=unconfined`；没有 `bwrap` → `run sudo apt install bubblewrap`（按发行版换，同 E-110；认不出的是 `install the bubblewrap package`）；其余 → `run printf '%s\n' 'abi <abi/4.0>,' 'include <tunables/global>' 'profile openagent-chromium "<程序>" flags=(unconfined) { userns, }' | sudo tee /etc/apparmor.d/openagent-chromium && sudo systemctl reload apparmor`，只放开这一个程序。
  - 错误里没有那三句的，不是隔离的事，不试第二档：`pack "web" cannot start the browser: <第一行>`；第一行有 `error while loading shared libraries` 的，后面加 ` | to allow: run sudo npx playwright install-deps chromium, then run openagent pack enable web`。
  - 开包时能起、后来系统改了起不来的：错误里有那三句，壳删掉 `browser.json` 和这个包的 `.prepared`，回 `the browser can no longer start its sandbox | to allow: openagent pack enable web`（重新挑一档）。壳自己从不换档：只有 `browser.json` 写着 `bwrap`，参数里才会有 `--no-sandbox`。
  - 理由：没有这一层，一个坏网页就能动你整个账户。下载来的 Chromium 在 Ubuntu 23.10 以后、Docker 默认配置里、用 root 跑时，第一档都起不来，网上教的办法就是关掉它；关了用户不会知道。
- T-111 **`host/chromium-in-bwrap`**：一段 `sh`，0755，`bwrap`、Chromium 的绝对路径写死在里面。起浏览器的几处（壳、出 PDF 的 T-70、`verify.md` V-39、V-44）都拿 `browser::program` 给的路径，所以一处包好，处处都包。它把自己换成：

```
<bwrap> --die-with-parent --unshare-user --unshare-pid --unshare-ipc --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run
        <--ro-bind-try D D，D 依次是 /usr /bin /sbin /lib /lib32 /lib64 /etc /opt /nix /sys> --ro-bind-try <resolv.conf 真正所在的目录；正好就是 /run 的只写那一个文件，同 box.md E-32> 同 --ro-bind <Chromium 所在目录> 同
        <从参数里认出来的> --setenv HOME /tmp -- <Chromium> --no-sandbox <原来的参数…>
```

  - 从参数里认：`--user-data-dir=X` → X 能写，没有先建；`--print-to-pdf=F`、`--screenshot=F` → F 的目录能写；`TMPDIR` 不是 `/tmp` 的 → 能写，下载先落在这里（T-54）。本机文件都经 `box.md` E-202 的地址，不用放目录进来。没带 `--headless` 的（T-48 交给你的窗口）再放进 `/tmp/.X11-unix`、`$XAUTHORITY`、`$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY`，有才放。
  - 所以坏网页就算攻破了 Chromium，也看不到你的家目录、项目、别的身份的登录、我们的令牌；看得到的只有正在用的这个身份和临时目录。它仍能连网，和第一档比弱在这里。
  - 浏览器看不到 `host/`，上传 T-126 给的那一份时，壳先抄进 `$TMPDIR/upload/<序号>/<原名>` 再交给它，关的时候删。
  - 壳自己不放进去。理由：壳要读授权表、存过的密码、要上传的文件；和 Chromium 关在一起，坏网页就也读得到。
- T-101 测试的口子只在测试里有。`browser.mjs` 导出 `start({browserArgs, window})`：`browserArgs` 加在浏览器的启动参数后面（把 `shop.test` 指到本机），`window` 是顶替 T-48 那个普通窗口的程序（起它的是 Node，Windows 上得是真的 `.exe`，约定第 16 节第 15 条）。直接运行它就是 `start({})`，**不从环境变量、命令行、配置里读这两样**。换了 `window` 的，交接时不看有没有屏幕（T-58 那句只给真的窗口）：CI 的 Linux 没有屏幕，不这样，交接一条都测不了。测试用 `testkit::web_pack(WebOpt)`：把 `packs/web` 抄一份，启动命令换成一个带着这两样调 `start` 的小文件。理由：本机地址一律放行，测不出“会问、会拦”；口子留在发布的程序里，谁都能把网站指到别处。

- T-139（第 4 批）**你看得到它那一页。** 壳另有一个工具 `browser_screen`，不在露给模型的名单里，模型叫它是 `unknown tool`；只有主程序经 `browser::screen` 调：

```rust
pub enum ScreenAsk { Look, Take, Input { hold: String, events: Vec<Touch> }, Give { hold: String } }
pub enum Touch { Move { x: f64, y: f64 }, Down { x: f64, y: f64 }, Up { x: f64, y: f64 }, Wheel { x: f64, y: f64, dy: f64 }, Text { text: String },
                 Key { key: String /* Playwright 的写法："Enter" "Control+A" */ }, Tab { n: u32 }, Dialog { ok: bool } }
pub enum Holder { Closed /* 没开 */, Agent, You, Window /* T-48 的普通窗口开着 */ }
pub struct Screen { pub holder: Holder, pub hold: Option<String> /* 只有 Take 给 */, pub url: String, pub tabs: Vec<String> /* 标题 */, pub tab: u32,
                    pub width: u32, pub height: u32, pub dialog: Option<String>, pub jpeg: Option<Vec<u8>> }
pub async fn screen(app: &App, at: &At, ask: ScreenAsk) -> Result<Screen, String>;
pub fn held(session: &str) -> bool; // 你正拿着这个会话的浏览器吗
```
  - 每次都是：把 `events` 按次序做完，再截一张当前标签的 JPEG（质量 60，视口原大小）一起回。壳在里面叫 Playwright MCP 自己的 `browser_run_code_unsafe`，代码写死在壳里，你的键鼠只当数据传；不另开调试端口。
  - `Look` 什么都不起：这个会话的 `browser` 没在 `up`，直接答 `Closed`。新弹出来的标签自动成为当前的，关了回到上一张：“用某某登录”常另弹一张。网页弹窗开着时截不了图：`jpeg` 是空的，`dialog` 是它的文字，用 `Dialog` 答。
  - 画面和你打的字只在内存里过，不存文件、不进会话日志、不进模型。`events` 有一样没做成，就停在那样，正好回 `the browser did not take that input`，**不带**浏览器报的原话：里面可能就有你刚打的字。浏览器死了：答 `Closed`，`held` 放开，其余照 T-56。
  - 理由：它在后台或服务器上干活时，你只看得到一行行工具调用；下单前看一眼、过个验证码，都得换机器、导文件。每次截一张，比常开一条画面流简单，断了没有要收拾的。
- T-140（第 4 批）**你接手，它就停手。** `Take` 给一个新的 `hold`（16 字节随机），以后 `Input`、`Give` 都要带；再有一次 `Take`（你换到手机上），旧的作废，回 `taken over from another window`。
  - 拿着时 `browser_*` 一律回 `the user has the browser; it comes back when they press "Give it back"`。它正在做的那一下，等它做完再交到你手里，最多 10 秒；还不完就停掉，结果照 T-56 写 `it may or may not have gone through; check the page first`。
  - `Give` 时依次：密码框和验证码框里还有字的先清空，人工输入不记入日志或交回模型；这期间往密码框里打过字、又没用身份的，照 T-135 建一个身份、导进去、换过去开同一页；再照 T-49 收回来（重读网址和账号，`epoch` 加一，以前批的作废）。没登录、只点了几下的，浏览器不重开，也不建身份。最后放开 `browser::held`：你按的、10 分钟到了替你还的都走这一处；忘了放开，这个会话就永远不关。
  - 10 分钟里没有一次 `Input`、也没有一次 `Look`，就当你还了。理由：你直接关了网页，它不能永远等着；不设得更短，是因为手机切去看短信验证码时，网页是停着的。拿着时会话不关（`runner.md` R-195）。
  - 不能 `Take` 的两种：没开，`the browser is not open in this chat yet`；普通窗口开着，`the browser is open in a window on your computer; close it first`。
  - T-48 的普通窗口留着：有的网站不让自动化的浏览器登录，那种仍要普通窗口。
  - 理由：在同一个浏览器里接手，填了一半的表单、验证码后面那一页都还在；关一次再开就没了。

**为什么**：交接时不接控制通道，程序就**读不到**密码和验证码；在画面里接手时（T-140）键鼠经过壳，所以写死不记、还之前清空密码框和验证码框。分类看真按钮：网页能骗模型说“这是搜索按钮”。官方写着 “Playwright MCP is **not** a security boundary”，持久目录 “can only be used by one browser instance at a time”（https://github.com/microsoft/playwright-mcp ），所以身份、文件、地址由壳来管。

**现有代码**：`crates/agent-std/src/ext/mcp/handshake.rs` 照用。**套用还是自己写**：不写浏览器驱动；壳约 600 行、分类约 300 行。

**怎么测**：本机起一个测试站（`tests/world/shop.py`：商品、登录、发帖、付款、下载、弹窗）。

- 正常 `chromium_keeps_its_own_layer_when_it_can`、`wrapper_arguments_are_exact`、`browser_layer_is_the_one_written_down`、`filter_ten_pages_no_prompt`、`select_tabs_and_screenshot_really_work`、`two_identities_do_not_mix`、`browser_path_published`、`canned_snapshots_read_the_same`、`state_file_imports_login`、`handoff_and_return`（PT15：交还时换了账号，旧批准作废）、`first_sign_in_without_an_identity_sticks`、`login_made_in_the_plain_window_is_still_there`。第 4 批（`packs_web_screen.rs`）：`look_returns_the_page_it_is_on`、`give_back_rereads_the_account_and_voids_approvals`、`login_without_an_identity_is_kept_at_give_back`。
- 出错 `no_layer_left_is_said_and_nothing_opens`、`missing_library_is_not_a_sandbox_problem`、`os_browser_in_bwrap_cannot_read_your_files`、`password_grant_does_not_cover_other_sites`、`sandbox_cannot_change_the_browser_program`、`sandbox_cannot_read_browser_logins`、`secret_bound_elsewhere_is_not_filled`、`page_script_cannot_read_the_password`、`private_key_upload_blocked`、`careful_browser_uses_proxy`、`lying_element_text_still_asks`、`form_changed_after_approval`、`same_number_on_the_next_page_still_asks`、`page_moved_before_the_click`、`expired_login_only_stops_this_step`、`page_asks_to_send_data_elsewhere`。
- 断电 `setup_cut_is_finished_next_time`、`import_killed_keeps_old_login`、`browser_killed_during_pay_not_repeated`、`restart_during_handoff`、`cut_while_making_the_identity_leaves_none`、`crash_on_a_paid_page_does_not_pay_again`、`browser_dies_while_you_hold_it`。
- 不许误伤 `bwrap_holds_the_browser_when_chromium_cannot`、`submit_without_identity_no_prompt`、`site_allowed_once_never_asks_again`、`localhost_password_ok`、`password_grant_lets_that_site_be_filled`、`saved_password_is_filled_by_the_shell`、`upload_from_workspace_ok`、`upload_from_desktop_asks_once`、`run_code_listed_asks_once`、`evaluate_reads_table_ok`、`balanced_browser_needs_no_proxy`、`a_few_clicks_keep_the_page_and_make_no_identity`。

## 9 数据包 {#tools-9}

**做完是什么样**：丢给它 20 份 Excel，它找出每月支出为什么变，给新表、图和一页说明；原件不动。

**怎么做**：四个工具，都是 Python 脚本；库：`pandas duckdb openpyxl xlrd defusedxml xlsxwriter matplotlib jsonschema`。

- T-59 `python{code, timeout_ms?=120000}`：在会话的隔离里跑一段代码，工作目录是工作区。回打印的文字、最后一个表达式的值、新文件。清洗合并、JSON 转换、统计、图表、临时计算都用它。每次是新进程。
- T-136 **图里的中文画得出来。** `python` 跑你的代码以前，看这台机器装了下面哪几种字体，找得到的照这个次序写进 `${DATA}/mpl/matplotlibrc` 的 `font.sans-serif`，末尾接 `DejaVu Sans`，另写 `axes.unicode_minus: False`；`MATPLOTLIBRC`、`MPLCONFIGDIR` 都指到 `${DATA}/mpl`（隔离里写不进家目录）：`PingFang SC`、`Hiragino Sans GB`、`Heiti TC`、`Arial Unicode MS`、`Microsoft YaHei`、`SimHei`、`Noto Sans CJK SC`、`Noto Sans CJK JP`、`WenQuanYi Micro Hei`。代码不用 `import oa`；自己设了字体的用它设的。
  - 有字画不出来的（matplotlib 报 `Glyph … missing from font`），代码自己关了警告也要收得到，合成一条进结果的 `warnings`：`no installed font can draw these characters, they show as empty boxes: 月支出; install a Chinese font, then draw it again: sudo apt install fonts-noto-cjk`。最多列 20 个字；装法按发行版换（同 `box.md` E-110），包名各家不同：Debian 一家 [`fonts-noto-cjk`](https://packages.debian.org/fonts-noto-cjk)，Fedora 一家 [`google-noto-sans-cjk-fonts`](https://packages.fedoraproject.org/pkgs/google-noto-sans-cjk-fonts/google-noto-sans-cjk-fonts)，Arch [`noto-fonts-cjk`](https://archlinux.org/packages/noto-fonts-cjk)，Alpine [`font-noto-cjk`](https://pkgs.alpinelinux.org/package/v3.18/community/x86_64/font-noto-cjk)；认不出的发行版、macOS、Windows 上写到 `then draw it again` 为止。图照存，不算出错。
  - 理由：画图库默认的字体只管欧洲文字，中文标题、坐标轴全是空心方块，它只往标准错误里打一行；模型看不到，就这么交给你了。放在 `python` 里而不放在 `oa` 里，是因为画图的代码多半只 `import matplotlib`。
- T-60 代码里能 `import oa`，管住容易错的地方：

| 函数 | 管什么 |
|---|---|
| `oa.read(path, sheet=None)` | CSV、XLSX、XLS（T-137）、JSON、parquet。有值以 0 开头的数字列整列当文字；Excel 格式是 `00000` 的按显示的样子读；CSV 自动认编码和分隔符 |
| `oa.profile(df)` | 每列类型、缺失、重复行、离群值、混着几种类型 |
| `oa.money(s, rates=None)` | 拆成金额和币种。没给汇率不许跨币种相加：`mixed currencies: CNY 812 rows, USD 40 rows; pass rates or sum per currency` |
| `oa.write_book(path, sheets, charts=[])` | 多张表、公式、数字格式、图；公式同时写上算好的值；没有 LibreOffice 算不了的，值空着，不写 0，打印 `formulas were not recalculated` |
| `oa.validate(obj, schema)` | JSON 按 Schema 查，逐条列出错在哪 |

- T-61 `data_check{path, sources?}`（`place` 同第 10 节）：重新打开工作簿，回：表和行数、列类型、缺失、重复、每种币种的合计；用 LibreOffice 重算公式后找 `#REF! #NAME? #VALUE! #DIV/0! #N/A`；指向别的文件的链接、宏、算不了的函数逐个列出；`sources` 和开工时比 sha256，变了的写 `in.xlsx changed since the work started`。开工时的先看附件 `meta.json` 里记的，没有再看本会话最早那个存档点里的那份；两处都没有：`in.xlsx: no earlier copy to compare with`。脚本够不着存档点，所以清单写 `known = ["sources"]`，主程序查好放进环境变量 `OA_KNOWN`（`{路径: sha256}`）。没有 LibreOffice 就写 `formulas were not recalculated`。
- T-62 改别人的工作簿永远另存。`openpyxl` 会丢图形，存完比图表和图片的个数，少了警告 `lost 2 charts from "Sheet1"; build a new workbook instead`。
- T-137 **老格式也读得了。** `.xls`：`oa.read` 用 `xlrd` 读，前导零、日期、显示格式和 `.xlsx` 一样；`sql_query`、`data_check` 不认，回 `old .xls format; read it with oa.read, then save it with oa.write_book`；改过的一律另存成 `.xlsx`（T-62）。`.doc`、`.ppt`、`.xls` 给 `doc_read`：先用 LibreOffice 转成新格式，存在 `${DATA}/new/<原件的 sha256>.<docx|pptx|xlsx>`（最多 20 份，旧的先删），再照新格式读；引用写原件的名字，原件不动。没有 LibreOffice：`old .doc format; install LibreOffice, or save it as .docx`（`.ppt` 写 `.pptx`，`.xls` 写 `.xlsx`）。转到一半断了，半份不留。
  - 理由：财务软件、银行导出来的常常是 `.xls`。
- T-63 `sql_query{source, sql, limit?=200, save_as?, overwrite?}`：DuckDB 一个引擎连全部：CSV、parquet、XLSX、SQLite、DuckDB、Postgres、MySQL。外部库一律 `ATTACH … READ_ONLY`（https://duckdb.org/docs/1.4/core_extensions/postgres ），由引擎保证写不了。一次只收一条，不是查的回 `sql_query only reads; use sql_exec to change data`（`COPY … TO`、再 `ATTACH` 一次都绕得过只读）。60 秒超时；全量结果用 `save_as`。要用的扩展（`postgres mysql sqlite excel`）在准备命令里跑一次 `sql.py --setup` 装进 `${DATA}/duckdb`，版本跟锁文件走；脚本用 `extension_directory` 指到那里，并关掉自动下载。
- T-64 `sql_exec{source, sql, expect_rows?}`：要写库才用，算对外写，照权限档问。一个事务，影响行数和 `expect_rows` 不同就撤回。工作区里的 SQLite 文件算本地写，不问。
- T-65 连接串存成密钥：`openagent secret set sql_sales`，`source` 写 `sales`。包声明 `secrets = ["sql_*"]`；两个工具的清单写 `secret_env = { OA_SQL_URL = { secret = "sql_{{args.source}}" } }`：密钥名里能写 `{{args.<参数>}}`，换完仍要在包的 `secrets` 名单里，`source` 是文件的（没有这把密钥）不给这个变量。值只进环境变量。
- T-66 `checks/workbook_ok`：把 `data_check` 变成验收项。新出的错 → `fail`；`sources` 里那一格本来就错的，标 `already in the source`，只列不拦。理由：不该因为别人留下的 `#N/A` 交不了活。
- T-95 表格的派生文字（`derive` 的 `text`）一格一行：`Sheet1!B2` 加制表符加显示的值，有公式的再加一列公式，空格子不写。`data_check` 看过的表格顺手登记一份。理由：比两版（`verify.md` V-47）要说得出是哪一格。

**为什么**：一个 `python` 加几个管错的函数，比十几个小工具好用。openpyxl：“shapes will be lost from existing files if they are opened and saved with the same name”（https://openpyxl.readthedocs.io/en/stable/tutorial.html ）。

**现有代码**：没有。**套用还是自己写**：库全是现成的，自己写约 900 行 Python。

**怎么测**：验收题 `twenty_books_monthly_change`：20 份账里埋三个原因，要点中三个、金额一分不差。`derived_text_one_cell_per_line`、`old_xls_reads_like_xlsx`、`chinese_chart_has_no_missing_glyph`、`chinese_chart_title_is_read_back`。出错 `missing_font_is_said_even_when_warnings_are_off`、`new_formula_error_fails`、`unsupported_formula_is_listed`、`mixed_currency_refused`、`readonly_attach_cannot_write`。断电 `sql_exec_killed_is_unknown`。不许误伤 `old_errors_in_source_only_listed`、`sum_single_currency_ok`、`local_sqlite_write_no_prompt`、`your_own_font_and_plain_charts_are_left_alone`。

## 10 文档包 {#tools-10}

**做完是什么样**：PDF、Word、PPT、网页、Markdown 都能读，知道在第几页（Word 没装 LibreOffice 时说在哪个标题下）；能生成 Word、PDF、PPT；交之前自己打开看一遍。

**怎么做**：四个工具（读、写、用 Python 排版、查）。库：PDF `pypdf pdfplumber pypdfium2`，读 Word `mammoth`、写 `python-docx`，PPT `python-pptx`，`.xlsx` `openpyxl`，读 Markdown `markdown-it-py` 加脚注插件 `mdit-py-plugins`；转换和渲染用 LibreOffice，`place = ["image","session"]`：先用办公镜像（`box.md` E-144），再用本机的 `soffice`。

- T-67 `doc_read{path, pages?, tables?, ocr?="auto"}` → Markdown，每页前面 `[p3]`，表格转成 Markdown 表；`tables` 只要表格，可存 CSV。开头一行总账：`34 pages; text on 31; no text on 7, 9, 12`，后面接三个空格和 `read: 2026-12-22T09:31:05Z`（取 `OA_NOW`，`base.md` B-97；文件是哪天的归来源表，这里只说什么时候读的）。写报告引用时写 `文件#p7`。Word 先由 `mammoth` 转成 HTML，再和 `.html` 走同一段“HTML 转 Markdown”（标题、列表、表格、链接，用标准库的 `html.parser`）；`.xlsx` 一个工作表算一页。
  - Word 文件里没有页号，页号从 PDF 来：有 LibreOffice 就先转成 PDF（写法照 T-72），按次序在它的文字里找每一段开头在第几页，忽略空白，标 `[p2]`；找不到的跟前一段。转出来的 PDF 存在 `${DATA}/pdf/<原件的 sha256>.pdf`（最多 20 份，旧的先删），`view` 和下一次读都用它，不转第二次。
  - 没有 LibreOffice、或没转成：照样读，标在哪个标题下 `[§ 2.1 Pricing]`，总账写 `page numbers need LibreOffice`，引用写 `文件#2.1 Pricing`；带了 `pages` 的也报这句。
- T-68 没有文字层的页：有 tesseract 就认（`PATH` 里没有，Windows 再看 `C:\Program Files\Tesseract-OCR\tesseract.exe`；`-l chi_sim+eng`，装了哪份用哪份），标 `[p7 ocr]`；缺中文那份的，总账后面加 `no Chinese data for tesseract; Chinese text may be wrong`。没有 tesseract 就写 `[p7: no text layer, not read; look at it with view{path, page:7}]`，末尾再列一次没读到的页，加 `do not claim the document was read completely`，和下一条的用法：`or have DeepSeek read them (openagent connect add deepseek): deepseek__ocr{file:"scan.pdf", save_to:"scan.ocr.json"}, then doc_read{path:"scan.pdf", ocr:"scan.ocr.json"}`。 缺失组清测试进程 PATH，并在受控环境将默认位置表指向空目录，先核实际探测。另在 Windows 只保留默认路径的程序并核调用；不动宿主。
- T-106 **用 DeepSeek 认扫描件**：`ocr` 也收 `deepseek__ocr`（T-105）存下的那份 JSON。只补没有文字层的页，标 `[p7 ocr]`；它的位置记号去掉再给模型：`<｜box｜>…<｜/box｜>` 连坐标一起删，别的 `<｜…｜>` 只删记号、留字。`finish_reason` 是 `length` 的标 `[p7 ocr, cut short]`。那份 JSON 是报错的，照抄它的 `message`；页数对不上：`this OCR result has 12 pages but scan.pdf has 34`。
  - 上传是单独一次工具调用，照 `send` 问你，点“以后都行”就不再问。理由：文件会离开这台机器，要你点过头；`doc_read` 在隔离里跑，拿不到钥匙，也不该拿。
- T-107 **每个平台都装得上**：`pyproject.toml` 的 `[tool.uv] required-environments` 写全五个：macOS 两种芯片、glibc 的 Linux 两种、Windows。`cryptography`（`pdfplumber` 带进来的）51 版没有 Intel Mac 的包，用环境标记分开写：Intel Mac 钉 48.0.1，别处用新的。理由：锁文件里少一个平台的包，那台机器一开包就要现场编译，多半失败。
- T-69 `doc_make{from, to, template?, overwrite?}`：`from` 是一段 Markdown、HTML，或者文件（T-138）；`to` 看扩展名：`.docx .pdf .pptx .html .md .txt`。整段能当 Python 解析、里面又有 `import` 语句的不收，一个文件都不写：`from takes Markdown, HTML or files; for python-docx or python-pptx code use doc_script`。PPT 一个 `#` 一页。脚注引用（T-30）转成目标格式的脚注。`effect = "local_write"`，什么机器都能用。
- T-138 **转格式：原样转，不重排。** `from` 只有一行、结尾是 `.md .html .docx .pptx .xlsx .pdf .doc .ppt .xls` 的当文件，也收最多 20 个文件的一串；没有这个文件：`no such file: a.docx`。`to` 写一个文件名；几份一起转写目录（`out/`，各转成同名的 `.pdf`），或者 `out/*.docx`，`*` 换成原名。

| 从 | 到 | 怎么转 |
|---|---|---|
| `.docx .pptx .xlsx .doc .ppt .xls` | `.pdf` | LibreOffice 直接转（T-67 的 `to_pdf`） |
| `.doc .ppt .xls` | `.docx .pptx .xlsx` | LibreOffice（T-137） |
| `.pdf` | `.png` `.jpg` | 一页一张，150 dpi，`<原名>-p1.png` 起，最多 200 页 |
| `.md .html` | T-69 那几种 | 照 T-69 排版 |

  - 别的都不转：`cannot turn .pdf into .docx and keep the layout; read it with doc_read, then make a new file`。前两行没有 LibreOffice：`turning .docx into .pdf needs LibreOffice | to allow: install LibreOffice or Docker`，一份都不写，**不许**改走 T-70 的打印或重新排一份。
  - 结果一份一行：`a.docx -> out/a.pdf (3 pages)`；有一份坏的，别的照转，那行写 `b.docx: <原因>`。多于 20 份：`21 files in one call is over the limit of 20; nothing was converted`。先写临时名，转好一份改名一份；断电不留半个。
  - 理由：你要的是“这份合同变成 PDF”。读成文字再排一份，页眉、图、表格样式都不是原来的，还会说做好了。
- T-108 `doc_script{code, to, overwrite?}`：一段用 `python-docx`、`python-pptx` 排版的 Python，要精细版式时用；`effect = "exec"`，没有隔离的机器上和命令一样算（`act.md` P-7）。和 `doc_make` 分开：不分的话，没有隔离的机器上连“每天出一份 PDF”都做不了。两个都在 `doc_make.py` 里。
- T-70 出 PDF：LibreOffice → 网页包的 Chromium 打印（T-94）→ 都没有。打印这一步由主程序做，不由脚本做：脚本输出里写 `print = {from: "<html>", to: "<pdf>"}`，`packs/run.rs` 见了就在隔离外用 `browser::program` 无头打印：网页经 `box.md` E-202 的临时地址打开（`Page::open(env, Net::Off)` 的 `alone`，哪种会话都一样：引得到工作区里自己的图和样式，引不到、也跳不到别处），用户目录是单独的临时目录，PDF 也先写在那里，再用 `env.write` 放到 `to`。`from`、`to` 都要在工作区里；`to` 是一个指到外面的链接，就照平常写不出去。都没有就交 `.docx`，并说 `no PDF converter here; made report.docx instead | to allow: install LibreOffice or Docker`。
- T-71 `doc_check{path, sources?, pages?}`（写了 `pages: [2]` 就只出这几页的图，别的都不查；`view` 和 `verify.md` V-44 都这样叫它）：① 重新打开；② 每页渲染成图，列出空白页；③ 原表每个单元格的字在渲染后都找得到，没有字伸出页边；④ 每个引用编号都有条目，条目对得上 `sources`、`文件#页` 或 `文件#标题`（`sources` 里原表、原件写路径，网页写网址；和会话真正读过的来源对，归 `verify.md` V-31）。回清单和页面图，技能要求模型用 `view` 看首页、末页和有表格的页。渲染不了时 ②③ 写 `unknown`，不写通过。
- T-96 `packs/docs/checks/doc_ok.toml`：把 `doc_check` 变成验收项，格式同 `workbook_ok.toml`（`verify.md` V-69）。带好、坏样本各 10 份（`packs/docs/samples/`，`[[sample]]` 逐份列），坏的里至少 3 份看着很对：空白页夹在中间、数字切掉末位、脚注编号没有条目。理由：没有反例，看不出永远说“过”的验收器。
- T-72 `soffice` 先在 `PATH` 里找；没有，再看安装程序默认放的地方：Windows `C:\Program Files\LibreOffice\program\soffice.com`（[出处](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html)），macOS `/Applications/LibreOffice.app/Contents/MacOS/soffice`（[Homebrew 用的也是它](https://github.com/Homebrew/homebrew-cask/blob/HEAD/Casks/l/libreoffice.rb)）。它们都不进 `PATH`。每次转换用单独的 `-env:UserInstallation`，最多 20 个文件、120 秒；看输出文件在不在，不看退出码。

**为什么**：①③④ 是来源点名的三样：能打开、表格没截断、引用对得上。PyMuPDF 是 AGPL，不装。不用 `markitdown`：它硬带 `onnxruntime`，Intel Mac 停在 1.23.2、只到 Python 3.13（https://pypi.org/pypi/onnxruntime/json ），换来的只是一百来行。`liteparse`、`pandoc` 也不用。**现有代码**：没有。**套用还是自己写**：自己写约 1150 行 Python。

**怎么测**：正常 `word_to_pdf_keeps_the_layout`、`old_doc_and_ppt_are_read`、`blank_page_and_bad_cell_are_named_in_chat`、`docs_pack_installs_on_all_targets`、`word_pages_are_marked_with_libreoffice`、`word_without_libreoffice_names_the_heading`、`chinese_scan_is_read`、`saved_ocr_result_fills_unread_pages`、`scan_and_table_pdf_to_report`（PT05）、`docx_pptx_roundtrip`、`cjk_pdf_has_no_missing_glyph`。出错 `no_libreoffice_never_lays_it_out_again`、`old_format_says_what_to_do`、`doc_ok_rejects_ten_bad`、`no_ocr_lists_unread_pages`、`cut_table_is_caught`、`fake_citation_is_caught`。断电 `convert_killed_leaves_no_half_file`。不许误伤 `markdown_that_shows_code_is_still_markdown`、`good_files_get_no_warning`、`doc_ok_passes_ten_good`、`no_libreoffice_still_reads_and_makes_docx`。

## 11 电脑包 {#tools-11}

**做完是什么样**：批量改名、整理文件夹有稳妥做法；要点图形界面时，在容器里的虚拟桌面上点，不动你的屏幕。

**怎么做**

- T-73 `skills/files/`：整理、查重、归档的做法；一次性脚本放任务临时目录，成品才进交付（PT06）；删文件先进废纸篓。
- T-74 `rename_files{pairs | rule, path?, dry_run?}`：先算全表再动。`rule` 是 `{match, to}`：`match` 是正则，对着文件名找；`to` 是新名字，`$1` 是括号里的字，`{n}` 是序号，`{n:03}` 补零到三位，例如 `{"match":"IMG_\\d+\\.jpg","to":"trip-{n:03}.jpg"}`。只管 `path`（默认工作区根）这一层里对得上的，按名字排，名字里的数字按大小比。两个改成同名、目标已存在、名字不合法：一个都不改，逐条列出，末行写一共几条。出错的退出码是 1，话写在标准错误里（`base.md` B-97），末尾 2000 字节才到模型手里，所以总数放最后。互换名字经临时名。动手前写好 `undo.json`（放 `${DATA}/rename/<目录的哈希>/`，不放进你的文件夹），断了用 `{resume:true}` 接着做，`{undo:true}` 退回。
- T-75 虚拟桌面，**1.5 承诺能点、能打字**：`packs/computer/image/`，照 agent-desktop 官方的做法：“your commands act on apps inside the container instead of the desktop you are using”（https://agent-browser.dev/desktop/guides/docker-container.md ），另装文件管理器、文本编辑器、LibreOffice。`[mcp.desktop]` 在容器里跑 `agent-desktop mcp`，`place = ["image"]`，`only` 留 12 个常用的（它有几十个，全给太占地方），名字列在 `pack.toml` 里，截图、看界面、点、打字、按键、开应用这六样必须在。都不问：只影响这个容器和工作区，容器也不通网（T-144）。只在 Linux 上真验过；Mac、Windows 装了容器引擎的照同一份镜像跑，支持范围表里标 `not tested`（`gateway.md` S-120）。
- T-76 看你真实的屏幕：1.5 **只承诺看和截图**。包里不带，要的人自己加一个四行的小文件 `~/.open-agent/connections/screen.toml`（照抄的样子在 `skills/desktop/SKILL.md`）：

```toml
level = "private"
[mcp]
command = "agent-desktop"
args = ["mcp", "--read-only"]
```

  - 自己写了就是答应；你自己配的服务本来就在隔离外起（`connect.md` C-108）。标了只读的工具不问，没标的头一次问一句（`act.md` P-9）。
  - `private`：屏幕上有邮件、聊天、银行页，和从邮箱连接读来的一个级别（P-54）。又读过外面的话、又要发往没去过的地方，才多问一次（P-57）。
  - 要 agent-desktop 1.4.1 以上，旧版没有 `--read-only`，起不来。macOS 先在系统设置里给它屏幕录制、辅助功能两样授权；没有图形界面的机器用不了。真程序只在 Linux 上验（容器里的桌面当那块屏幕），macOS、Windows 没验过。技能里照写。
  - 去掉 `--read-only`，等于你自己接了一个会动手的 MCP 服务：不拦你，可 1.5 不验收，操作真实桌面归三期。技能里照实写：批准只认得出工具名，认不出按钮上的字；点过一次“以后都行”，付款、发送、OpenAgent 自己的批准按钮它都点得到，不再问。
  - 理由：说成“该问的照问”，你会以为付款有人拦，其实没有。
- T-77 **设备节点的约定**（开关、智能家居网关这类小设备，你按普通 MCP 接上的，都照它；1.5 只交模拟器。你自己的电脑、手机连出来的不用照它：编号、回执、在不在、查做没做过，那条线都替它办了，`connect.md` 11.1 到 11.4 节）：节点是一个 MCP 服务，必有 `device_info` → `{id, kind, online, caps, timeout_ms, last_seen_ms}`；会动手的工具必收 `action_id`，回执 `{action_id, state: "done" | "rejected" | "unknown", at_ms, note}`；同一个 `action_id` 再来，回第一次的回执；`action_status{action_id}` 可查。`rejected` 的同时把 `isError` 写成真，别的 MCP 客户端也看得懂；离线直接回 `rejected`、`note` 写 `offline`；`unknown` 的 `isError` 也是真，连接池看见 `state = "unknown"` 交 `Unknown`，账本照 `lookup` 去查；超时按“结果不明”，先查再说。接它的连接文件照这份写：

```toml
[tool.set_switch]
class = "change"
timeout_ms = 10000   # 开关不该让你等五分钟（不写是 300 秒，C-15）
fill = { action_id = "{{biz_key}}" }   # 编号由我们填，不由模型填（connect.md C-35）
idem = true
lookup = { how = "exact", tool = "action_status", args = { action_id = "{{biz_key}}" }, found = "state", has = "done" }   # 只看 state 那一格，是 done 才算做过；回执里的 note 写什么都不算
receipt = { id = "action_id" }
```

  理由：让模型自己编号，设备做了、回执丢了，账本拿自己的号去问，设备没见过，就当没做；再来一次模型又编一个新号，开关动了两次。
- T-78 `sim/device.py --state <文件>`：按 T-77 做的模拟设备，是一个开关，会动手的工具只有 `set_switch{action_id, on}`。`<文件>` 是 JSON：`{on, done: <真做了几次>, receipts, fault}`；改 `fault` 就换毛病，下次调用生效：`offline`、`timeout`（没做，也不回）、`lost_receipt`（做了但回执丢了）、`twice`（重复送达）。connect、ledger 的测试也用它。

**为什么**：容器里的桌面不会误点你的东西。`rename_files` 单做：撞了名，`mv` 会丢文件。

**现有代码**：没有。**套用还是自己写**：agent-desktop 1.4.1（Apache-2.0）；自己写约 600 行。

**怎么测**：正常 `rename_200_files`、`desktop_edit_text_and_save`（Linux CI 真起）。出错 `rename_collision_changes_nothing`、`sim_offline_and_lost_receipt`、`read_only_screen_server_cannot_act`（真程序，Linux CI）。断电 `rename_killed_midway_resumes`。不许误伤 `case_only_rename_on_macos_ok`、`desktop_click_no_prompt`。

## 12 连接器包和音视频包 {#tools-12}

### 12.1 连接器包 {#tools-12-1}

**做完是什么样**：说一句“连上我的 GitHub”，登录一次就能用。

**怎么做**：协议、登录、游标、回执查询归 `connect`；这个包只放内容。

- T-79 `connections/` 里 11 份模板，盖住 12 样：GitHub、Google（网盘、Gmail、日历）、通用邮箱（IMAP、SMTP）、Notion（两份：官方服务，盯数据库的 `notion-rows`）、Slack、AWS、Vercel、HubSpot（CRM）、DeepSeek（搜索、认扫描件）、内部 HTTP 接口。每份写清：走官方 MCP、命令行还是 HTTP；要什么权限；每个会写的动作属于哪一类；能不能查回执；会写的能不能撤：能的写 `undo`，不能的在 `about` 里说一句（`A sent mail cannot be taken back.`）；做不到的那几样写 `[cannot]`（`connect.md` C-227）；怎么拿钥匙；借命令行的（`aws`、`vercel`、`gh`，邮箱那份的 `uv`）写上 `install`，没装的点一下替你装（`base.md` B-241）。先选官方远程 MCP，其次官方命令行，最后 HTTP；默认只要只读权限，对方的钥匙分不出只读的（Vercel 的令牌只有整个账号、一个团队、一个项目三档，每档都能写，https://vercel.com/docs/accounts/access-tokens ），`help` 叫你只给最小的一档，照实写它也能写。走 MCP 的都写 `share = true`（C-11），不然十个会话起十个进程；网盘那条流 `drive_files` 写 `now`（C-110），“对象还是不是那一版”才查得到。`google mail slack hubspot` 四份的连接写 `level = "private"`（里面是信、日历、通讯录、客户），别的不写。工具、流叫什么名字、走哪个地址，照 T-145 到 T-149：P15-T23 到 T25 先交登录和主要的读写，P15-T40 把剩下的补齐。
  - GitHub 的 `[auth]` 写 `kind = "key"`、`key = { cmd = ["gh", "auth", "token"] }`，远程 MCP 和 HTTP 共用：登录过 `gh` 就什么都不用填。
  - 会发东西的动作，正文那个参数不叫 `text body message content` 的，在 `[tool.<名字>]` 里写 `text = "<参数名>"`（`connect.md` C-117），手机上才改得了再发。
  - Google 的 `[auth]` 写 `revoke = "https://oauth2.googleapis.com/revoke"`、`manage = "https://myaccount.google.com/permissions"`；别家有撤权网页的也写 `manage`（GitHub：https://github.com/settings/applications ）。它的 `help` 照抄 `connect.md` 第 4 节例①：打开一个网址，一步建好“个人模式”的桌面客户端，不用审核，也不会 7 天就要重登（C-49）。
- T-145 **九家各做到哪。** 八行由 `connect.md` C-227 从模板里算，不手写。写模板的人要照着的是这些：

| 服务 | 变了的怎么取 | 位置过期了 | 断了怎么弄清做没做成 |
|---|---|---|---|
| GitHub | `issues` 按时间；`prs` 一个仓库一条，从新到旧 | 不会过期 | 搜评论、issue 里我们那行 `<!-- oa-… -->` |
| Google 网盘 | 变更列表，页号不过期 | 全量再列一遍 | 搜文件上的 `appProperties` |
| Gmail | `history`，一般留一周，有时短得多 | 回 404：从上次同步的时间补 | 搜“已发送”，打开比标题和正文 |
| 日历 | `syncToken` | 回 410：全量再列一遍，变了的、没了的都给出来；还没列过全量的，从上次同步的时间补，太久了补不了，照实说 | 建的时候用我们的编号，直接读它 |
| Notion | 官方服务没有；`notion-rows` 按时间，只准到分，所以晚一分钟给，给的是那一分里最后那一版；一次查询最多 10,000 条 | 不会过期 | 新建的查不了；改和进回收站再发一遍也一样 |
| Slack | 一个频道一条，按时间；改过、删掉的看不到 | 不会过期 | 搜消息 `metadata` 里我们的编号 |
| AWS | CloudTrail 的改动记录，90 天以内 | 不会过期 | 带 `--client-token`，36 小时里再发一遍还是那一个 |
| Vercel | 部署按建立时间，往回多看 1 小时 | 不会过期 | 搜部署 `meta` 里我们的编号 |
| HubSpot | 按修改时间，一次最多 10,000 条，再翻回 400 | 不会过期 | 联系人按邮箱存，再发一遍也一样；新公司、新交易查不了 |

  - **都是每分钟问一次，不等对方来敲门。** 通知要一个公网上的 HTTPS 地址，个人电脑没有。不要公网地址也能主动收的只有三种：Slack 的长连接、Gmail 经 Pub/Sub 拉、HubSpot 的 journal。头一种聊天那边已经在用（`connect.md` C-142）；后两种要你另建云上的主题、另建应用，省下的只是一分钟。以后要，写成 `tool` 来源的流（C-184），不改这里。GitHub 的 Events 接口慢 30 秒到 6 小时（https://docs.github.com/en/rest/activity/events ），不用它。
  - **写完去查，按编号直接读，不靠搜。** HubSpot、Notion 都说刚写的要过一会儿才搜得到（https://developers.hubspot.com/docs/api-reference/latest/crm/search-the-crm.md ）。只能搜的照 `ledger.md` L-65 的 `Search` 办，15 分钟里没搜到不算没做。
  - 有回收站的只进回收站（Gmail、网盘、Notion），GitHub 不给删 issue。别的删除归 `delete`，一次点一次头。
  - 会写的工具都写 `touches`（`connect.md` C-235），一件一件点明动到的是哪条流里的哪一件，动不到哪条流的写 `[]`，没写这个键检查就红：规则盯着的东西被自己的任务改了，不该又把自己叫醒。
  - 类别是 `change`、叫一次就多一件的写 `makes = true`（`calendar_create`、`drive_upload`、`row-add`、HubSpot 的 `create`、Notion 官方的建页建库）：断了重做时不会多出一件（`ledger.md` L-62）。名字里有 `create`、`add`、`upload` 却没写的，检查就红。
  - 路径和字段名照各家公开文档；录样本（C-50）时逐个核，对不上改模板，八行和用例不变。
- T-146 **Google**：`[parts]` 三家 `drive gmail calendar`，`base` 是 `https://www.googleapis.com`、`https://gmail.googleapis.com`、`https://www.googleapis.com`。默认范围三个只读的，加认得出是哪个账号的那一个（`userinfo.email`）。网盘的读和流照 `connect.md` 第 4 节例①，名字前面加 `drive_`。

```toml
[limits]
busy = ["rateLimitExceeded"]  # 也盖住 userRateLimitExceeded
[cannot]
revoke = "Signing out ends Drive, Gmail and Calendar together, on your other computers too if they use the same Google client. The old key can keep working for a short while."
[cannot.drive]
change = "It can change only files it uploaded itself."
[cannot.gmail]
change = "A sent mail cannot be taken back. Mail goes to the bin, never away for good."
sync = "New mail only; labels you change are not followed."
[cannot.calendar]
change = "A deleted event can be brought back only in Google Calendar."
sync = "Your main calendar only."
[tool.gmail_search]
about = "q is Gmail search, e.g. from:lisa newer_than:7d. Returns ids; open them with gmail_read"
path = "/gmail/v1/users/me/messages"
args = { q = "string", max = "integer?" }
query = { q = "{{args.q}}", maxResults = "{{args.max}}" }
page = { next = "nextPageToken", query = "pageToken" }
[tool.gmail_read]
path = "/gmail/v1/users/me/messages/{{args.id}}"
args = { id = "string" }
query = { format = "full" }
result = "mail"
[tool.gmail_attachment]
path = "/gmail/v1/users/me/messages/{{args.mail}}/attachments/{{args.id}}"
args = { mail = "string", id = "string" }
result = "file"
decode = "data"
[tool.gmail_send]
class = "send"
method = "POST"
path = "/gmail/v1/users/me/messages/send"
args = { to = "string", cc = "string?", subject = "string", text = "string", thread = "string?", reply_to = "string?", files = "file[]?" }
mail = { from = "{{account}}", to = "{{args.to}}", cc = "{{args.cc}}", subject = "{{args.subject}}", text = "{{args.text}}", reply_to = "{{args.reply_to}}", files = "{{args.files}}" }
body = { raw = "{{mail}}", threadId = "{{args.thread}}" }
scope = ["https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.modify", "https://mail.google.com/"]  # 够用的全列上，头一个最小
target = "{{args.to}}"
lookup = { how = "search", path = "/gmail/v1/users/me/messages", query = { q = "in:sent after:{{since.s}}" }, found = "messages", open = "gmail_read", same = ["to", "subject", "text"] }  # 你自己手写的那封不算
receipt = { id = "id" }
touches = ["mail:{{receipt.id}}"]  # 发给你自己的，收件箱里就是这一封
[stream.gmail_inbox]
start = { path = "/gmail/v1/users/me/profile", field = "historyId" }
path = "/gmail/v1/users/me/history"
query = { startHistoryId = "{{cursor}}", historyTypes = "messageAdded", labelId = "INBOX", maxResults = "500" }
items = "history.messagesAdded.message"
page = { next = "nextPageToken", query = "pageToken" }
done = "historyId"
object = "mail:{{item.id}}"
version = "1"  # 信不会变
fields = "id threadId labelIds"  # 条件里只点得到这三格；是谁写的、写了什么，用 gmail_read 去读
stale = [404]
recent = { path = "/gmail/v1/users/me/messages", query = { q = "in:inbox after:{{since.s}}", maxResults = "500" }, items = "messages", object = "mail:{{item.id}}", version = "1", misses = "mail you had already archived" }
[tool.calendar_create]
class = "change"
method = "POST"
path = "/calendar/v3/calendars/primary/events"
args = { title = "string", start = "string", end = "string", zone = "string?", place = "string?", text = "string?" }
body = { id = "{{biz_hex}}", summary = "{{args.title}}", location = "{{args.place}}", description = "{{args.text}}", start = { dateTime = "{{args.start}}", timeZone = "{{args.zone}}" }, end = { dateTime = "{{args.end}}", timeZone = "{{args.zone}}" } }
scope = ["https://www.googleapis.com/auth/calendar.events", "https://www.googleapis.com/auth/calendar"]
lookup = { how = "exact", path = "/calendar/v3/calendars/primary/events/{{biz_hex}}", found = "" }
receipt = { id = "id", url = "htmlLink" }
makes = true
touches = ["cal:{{receipt.id}}"]
undo = { tool = "calendar_delete", args = { id = "{{receipt.id}}" } }
[stream.calendar_events]
start = { path = "/calendar/v3/calendars/primary/events", query = { maxResults = "2500" }, page = { next = "nextPageToken", query = "pageToken" }, field = "nextSyncToken" }
path = "/calendar/v3/calendars/primary/events"
query = { syncToken = "{{cursor}}", maxResults = "2500" }
items = "items"
page = { next = "nextPageToken", query = "pageToken" }
done = "nextSyncToken"
object = "cal:{{item.id}}"
version = "{{item.etag}}"
order = "{{item.updated}}"
gone = { field = "status", is = "cancelled" }
full = { path = "/calendar/v3/calendars/primary/events", query = { maxResults = "2500" }, items = "items", object = "cal:{{item.id}}", version = "{{item.etag}}" }
recent = { path = "/calendar/v3/calendars/primary/events", query = { updatedMin = "{{since}}", showDeleted = "true" }, items = "items", object = "cal:{{item.id}}", version = "{{item.etag}}" }
```

  - 照同样写法还有：`gmail_draft`（`draft`，`POST …/drafts`，正文 `{message: {raw, threadId}}`）；`gmail_label`（`change`，`POST …/{id}/modify`，`idem = "same-result"`，`undo` 是把加的和去的对调）；`gmail_trash`、`gmail_untrash`（`change`，互为 `undo`，`same-result`）；`calendar_list`、`calendar_get`；`calendar_invite`（同 `calendar_create`，多 `people`，类别 `invite`）；`calendar_update`（`change`，`PATCH`，`If-Match` 对版本）；`calendar_delete`（`delete`，`same-result`，`lookup` 按编号读、`has = "cancelled"`）；`drive_upload`（`change`，`body_kind = "related"`，正文写 `appProperties = { openagent = "{{biz_key}}" }`，`lookup` 是 `search`，`q` 照它找，`undo` 是 `drive_trash`，`scope` 是 `drive.file` 或 `drive`）；`drive_rename`（`change`，`PATCH /drive/v3/files/{id}`，改名、挪文件夹）、`drive_replace`（`change`，`PATCH /upload/drive/v3/files/{id}`，换内容；旧的在网盘的版本记录里一般留 30 天，https://developers.google.com/workspace/drive/api/guides/change-overview ，写进 `about`），两样都是 `same-result`，`scope` 同 `drive_upload`；`drive_trash`、`drive_untrash`（`change`，互为 `undo`，`same-result`）。
  - 网盘不走“先要一个编号再建”那条路（https://developers.google.com/workspace/drive/api/guides/manage-uploads ）：那个编号得先存盘再用，多一次请求、多一处断电。写在 `appProperties` 里的是账本里已经有的编号，断了搜得到，不会多一份。
- T-147 **GitHub、Slack**：GitHub 的读写多半走官方 MCP，下面这些走 HTTP（`https://api.github.com`）。Slack 的地址是 `https://slack.com/api`，令牌是你自己建的内部应用的机器人令牌。

```toml
# github.toml
[limits]
busy = ["secondary rate limit"]  # 这一种回 403，不带剩几次、也不带几点
[cannot]
change = "Deleting an issue or a repository is for good, so it is not offered."
sync = "Two changes to one issue within a minute look like one, the last. To react to every comment, watch comments:<owner/repo>. A commit pushed by its own task counts as new."
[tool.issues]
path = "/repos/{{args.owner}}/{{args.repo}}/issues"
args = { owner = "string", repo = "string", state = "string?", since = "string?" }
query = { state = "{{args.state}}", since = "{{args.since}}", per_page = "100" }
page = { url = "$link" }
keep = ["number", "title", "state", "updated_at", "html_url", "user.login", "pull_request.url"]  # 这个接口连 PR 一起列，有最后一项的就是
[tool.pr-comment]
class = "send"
method = "POST"
path = "/repos/{{args.owner}}/{{args.repo}}/issues/{{args.number}}/comments"
args = { owner = "string", repo = "string", number = "integer", text = "string" }
body = { body = "{{args.text}}\n\n<!-- {{biz_key}} -->" }
target = "{{args.owner}}/{{args.repo}}#{{args.number}}"
lookup = { how = "search", path = "/repos/{{args.owner}}/{{args.repo}}/issues/{{args.number}}/comments", query = { since = "{{since}}", per_page = "100" }, found = "", has = "<!-- {{biz_key}} -->", page = { url = "$link" } }
receipt = { id = "id", url = "html_url" }
touches = ["issue:{{args.owner}}/{{args.repo}}#{{args.number}}", "comment:{{args.owner}}/{{args.repo}}#{{receipt.id}}"]
undo = { tool = "comment-delete", args = { owner = "{{args.owner}}", repo = "{{args.repo}}", id = "{{receipt.id}}" } }
[stream.issues]  # 你看得见的全部仓库
since = { path = "/issues", query = { filter = "all", state = "all", sort = "updated", direction = "asc", per_page = "100", since = "{{since}}" }, field = "updated_at" }
items = ""
page = { url = "$link" }
object = "issue:{{item.repository.full_name}}#{{item.number}}"
version = "{{item.updated_at}}"
link = "{{item.html_url}}"
actor = "{{item.user.login}}"  # 是谁提的，不是谁刚改的
skip = "pull_request"  # 这个接口连 PR 一起列
[stream.comments]  # 一条评论一件，写着是谁
which = "owner/repo"
since = { path = "/repos/{{which}}/issues/comments", query = { sort = "updated", direction = "asc", per_page = "100", since = "{{since}}" }, field = "updated_at" }
items = ""
page = { url = "$link" }
object = "comment:{{which}}#{{item.id}}"
version = "{{item.updated_at}}"
link = "{{item.html_url}}"
actor = "{{item.user.login}}"  # 多半就是你；是不是它自己写的，照 touches、link 认
[stream.prs]
which = "owner/repo"
since = { path = "/repos/{{which}}/pulls", query = { state = "all", sort = "updated", direction = "desc", per_page = "100" }, field = "updated_at", newest_first = true }
items = ""
page = { url = "$link" }
object = "pr:{{which}}#{{item.number}}"
version = "{{item.head.sha}} {{item.state}}"  # 又推了提交、合了、关了才算变；有人评论不算
known = { query = { state = "open" } }  # 起点以前就开着的，记下现在是哪一版
born = "{{item.created_at}}"
link = "{{item.html_url}}"
actor = "{{item.user.login}}"
# slack.toml
[cannot]
read = "With a bot token it cannot search all messages: Slack gives search only to a person's own token. It reads one channel at a time. To search, add a second connection with your own token."
sync = "Edits, deletions and replies inside a thread are not followed."
[stream.messages]
which = "channel id"
since = { path = "/conversations.history", query = { channel = "{{which}}", oldest = "{{since.s}}", inclusive = "true", limit = "200" }, field = "ts", newest_first = true }
items = "messages"
page = { next = "response_metadata.next_cursor", query = "cursor" }
object = "slack:{{which}}:{{item.ts}}"
version = "1"
actor = "{{item.user}}"
```

  - 官方 MCP 里会写的那几样（评论、提 PR、合并、改 issue），模板照它清单里的名字补上 `class` 和 `touches`。GitHub 还有 `pr-diff`、`issue-create`（`publish`，正文带同一行标记，`lookup` 是 `search`，`undo` 是 `issue-close`）、`issue-close`、`comment-delete`。
  - Slack 的 `[http]` 写 `fail = { unless = "ok", text = "error", unsure = ["internal_error", "fatal_error"] }`，`[account]` 写 `path = "/auth.test"`、`field = "user_id"`、`bot = true`。Slack 有 `channels history thread users`，都写 `page`；`post`（`send`，`metadata = { event_type = "openagent", event_payload = { key = "{{biz_key}}" } }`，`lookup` 是 `search`：读这个频道 `{{since.s}}` 以后的，`has = "{{biz_key}}"`，查询带 `include_all_metadata=true`；`receipt` 的 `id` 是 `ts`，`undo` 是 `delete`）、`reply`（同 `post`，多一个必填的 `thread_ts`，`lookup` 改读 `/conversations.replies`：串里的回复，频道的记录里没有，照 `post` 那样去找就是没找到，15 分钟后又发一遍；`post` 没有 `thread_ts` 这个参数，`about` 里写用 `reply`）、`edit`、`delete`（只删得了自己发的）。一页给得比 `limit` 少不算完，看 `next_cursor` 空没空。
- T-148 **Notion、HubSpot**：

```toml
# notion.toml：官方 MCP，点一次同意
[cannot]
sync = "Notion's own service cannot list what changed. To watch a database: openagent connect add notion-rows"
events = "Nothing tells it when a page changes. To watch a database: openagent connect add notion-rows"
confirm = "A page whose answer got lost cannot be looked up by our number, so it says so instead of guessing."
# notion-rows.toml：HTTP，贴一次令牌
[http]
base = "https://api.notion.com"
headers = { Notion-Version = "2026-03-11" }
[auth]
kind = "key"
key = { secret = "notion" }
[cannot]
login = "A personal token ends on the day you chose when you made it, one year at most; an internal connection's token does not end."
confirm = "A new row whose answer got lost cannot be looked up by our number, so it says so instead of guessing."
[tool.changed]
class = "read"
method = "POST"
path = "/v1/data_sources/{{args.id}}/query"
args = { id = "string", since = "string" }
body = { filter = { timestamp = "last_edited_time", last_edited_time = { on_or_after = "{{args.since}}" } }, sorts = [{ timestamp = "last_edited_time", direction = "ascending" }], page_size = 100 }
page = { next = "next_cursor", body = "start_cursor" }
[stream.rows]
which = "data source id"
since = { tool = "changed", args = { id = "{{which}}", since = "{{since}}" }, field = "last_edited_time", cap = 10000, grain = "minute" }
items = "results"
object = "notion:{{item.id}}"
version = "{{item.last_edited_time}}"
full = "since"
# hubspot.toml
[cannot]
confirm = "A new company or deal whose answer got lost cannot be looked up by our number, so it says so instead of guessing."
[tool.changed]
class = "read"
method = "POST"
path = "/crm/v3/objects/{{args.type}}/search"
args = { type = { type = "string", enum = ["contacts", "companies", "deals"] }, since = "string", by = { type = "string", about = "contacts use lastmodifieddate", enum = ["hs_lastmodifieddate", "lastmodifieddate"], default = "hs_lastmodifieddate" } }
body = { filterGroups = [{ filters = [{ propertyName = "{{args.by}}", operator = "GTE", value = "{{args.since}}" }] }], sorts = [{ propertyName = "{{args.by}}", direction = "ASCENDING" }], limit = 200 }
page = { next = "paging.next.after", body = "after" }
[tool.contact-save]
class = "change"
method = "POST"
path = "/crm/v3/objects/contacts/batch/upsert"
args = { email = "string", properties = "object" }
body = { inputs = [{ idProperty = "email", id = "{{args.email}}", properties = "{{args.properties}}" }] }
idem = "same-result"
target = "{{args.email}}"
receipt = { id = "results.0.id" }
touches = ["hubspot:contact:{{receipt.id}}"]
[stream.contacts]
since = { tool = "changed", args = { type = "contacts", by = "lastmodifieddate", since = "{{since.ms}}" }, field = "properties.lastmodifieddate", cap = 10000 }
items = "results"
object = "hubspot:contact:{{item.id}}"
version = "{{item.updatedAt}}"
full = "since"
```

  - `notion-rows` 的 `help` 写明：贴的是内部连接的令牌，先在那个数据库的菜单里把这个连接加进去，不加一律 404。`notion.toml` 只给官方服务自己的写工具补 `class`；`notion-rows` 另有 `find`（按标题找数据库）、`row-get`、`row-add`（`change`）、`row-update`、`row-trash`、`row-restore`（后两样互为 `undo`；这三样都是 `same-result`）。回 503 时 Notion 可能已经存了（https://developers.notion.com/reference/request-limits.md ），照 5xx 算说不清，不会当成没做。
  - HubSpot 另有 `find`、`get`、`create`、`update`、`archive`（`delete`；对方留 90 天能恢复，写进 `about`），流 `companies`、`deals` 和 `contacts` 一样写，只是按 `hs_lastmodifieddate`。`field` 要和排序用的是同一个字段，回应里的 `updatedAt` 会差几毫秒。
- T-149 **AWS、Vercel**：

```toml
# aws.toml
help = "Sign in with the aws command, as a role that has only the policy ReadOnlyAccess (arn:aws:iam::aws:policy/ReadOnlyAccess). Add more only when you want it to change things."
[cli]
env = { AWS_MAX_ATTEMPTS = "1" }  # 一次退出就是一次请求：它最后打印的那句，说的就是这一次
[limits]
busy = ["RequestLimitExceeded", "Throttling", "TooManyRequests"]
[cannot]
login = "A sign-in lasts 12 hours at most; then you sign in again."
revoke = "Keys already given out keep working for up to 12 hours. To stop them now, add the AWSRevokeOlderSessions policy to the role."
sync = "One Region, only the last 90 days, and a change can take minutes to show. What it did itself is in there too."
[tool.create]
class = "pay"
run = ["cloudcontrol", "create-resource", "--type-name={{args.type}}", "--desired-state={{args.state}}", "--client-token={{biz_key}}", "--output=json"]
args = { type = "string", state = "string" }
idem = true
touches = []  # CloudTrail 里看得到它，对不上是哪一件：上面 sync 说了
target = "{{args.type}}"
receipt = { id = "ProgressEvent.RequestToken" }
[tool.changes]
class = "read"
run = ["cloudtrail", "lookup-events", "--start-time={{args.since}}", "--lookup-attributes=AttributeKey=ReadOnly,AttributeValue=false", "--max-items=50", "--output=json"]
args = { since = "string" }
page = { next = "NextToken", run = "--starting-token=" }
[stream.changes]
since = { tool = "changes", args = { since = "{{since}}" }, field = "EventTime", newest_first = true, overlap_s = 900 }
items = "Events"
object = "aws:{{item.EventId}}"
version = "1"
# vercel.toml
help = "Make a token in your Vercel account settings (https://vercel.com/docs/accounts/access-tokens) and give it one project only. Vercel has no read-only tokens: this one can also deploy and delete, and with the default settings you are asked before either."
[cannot]
login = "The token ends on the day you chose when you made it."
read = "Only your default team, unless the token belongs to one team."
sync = "A deployment that changes state more than an hour after it was created is not noticed."
[tool.redeploy]
class = "publish"
method = "POST"
path = "/v13/deployments"
query = { forceNew = "1" }
args = { name = "string", id = "string", target = "string?" }
body = { name = "{{args.name}}", deploymentId = "{{args.id}}", target = "{{args.target}}", meta = { openagent = "{{biz_key}}" } }
target = "{{args.name}}"
lookup = { how = "search", path = "/v7/deployments", query = { meta-openagent = "{{biz_key}}" }, found = "deployments.0" }
receipt = { id = "id", url = "url" }
touches = ["vercel:{{receipt.id}}"]
[stream.deployments]
since = { path = "/v7/deployments", query = { since = "{{since.ms}}", limit = "100" }, field = "created", newest_first = true, overlap_s = 3600 }
items = "deployments"
page = { next = "pagination.next", query = "until" }
object = "vercel:{{item.uid}}"
version = "{{item.state}}"
```

  - AWS 另有 `list`、`get`、`progress`（查一个 `RequestToken` 做完没有）、`update`（`change`）、`delete`（`delete`），写的都带 `--client-token`。建东西多半要花钱，所以归 `pay`。Vercel 另有 `projects deployments deployment logs`、`cancel`（`change`，`same-result`）、`remove`（`delete`；对方留一阵子能恢复，写进 `about`）。
  - 通用邮箱、DeepSeek、内部接口三份照样有八行，做不到的写 `[cannot]`：邮箱的 `sync` 写 `It does not watch for new mail yet; for Gmail use the google connection.`。
- T-150 **样本怎么写。** `packs/connectors/tests/cells/<模板>.toml`，一格一段，由 `connect.md` C-228 的套件重放：

```toml
[[cell]]
row = "confirm"       # 八样里的哪一样
use = "gmail_send"    # 哪个工具、哪条流；login revoke limits 不用写
args = { to = "lisa@example.com", subject = "Q3", text = "hi" }
turns = [             # 一来一回，照次序
  { want = "POST /gmail/v1/users/me/messages/send", cut = true },  # 做成了，不回话
  { want = "GET /gmail/v1/users/me/messages?q=in:sent*", give = { messages = [{ id = "18f2a" }] } },
]
expect = { receipt = "18f2a" }
```

  - 一来一回和 `connect test --record` 录下来的（C-50）是同一样东西：`want` 是方法、路径、查询，`*` 代表随便什么；要看正文的写 `send = {…}`，只比列出来的键；`give` 是回应的正文，另有 `status`（默认 200）、`headers`、`cut`。命令行的 `want` 是整条命令，`give` 是它打印的，另有 `exit`、`err`。`expect` 有 `ids`、`receipt`、`found = false`、`wait_s`。`change` 那几格另写 `does = "make"`、`"edit"` 或 `"remove"`：一家三样缺一样，`[cannot] change` 又没说的，红，`google (Drive): "change" has no cell that edits; add one or say so in [cannot]`。样本里能改的只有 `cap`，改小了好测。
  - 来的请求对不上就红，写明等的是什么、来的是什么。
  - 开头照各家公开文档里的例子写，编号、邮箱用假的；有了真账号录的，拿来换掉。
  - **这几格一定要有，它们是查到过会出事的**：Gmail 的位置回 404；日历的位置回 410；Google 限速回 403 带 `rateLimitExceeded`；GitHub 限速回 403 带 `x-ratelimit-remaining: 0`、同一响应的 `Date` 和 `x-ratelimit-reset`，另验仅 reset 的普通 403；Notion 到上限悄悄停、HubSpot 到上限回 400（`cap` 改成 4，给 10 条）；Slack 出错回 200 带 `ok: false`；Slack 一页给得少、后面还有；Notion 存成了却回 503；AWS 登出以后那句 12 小时。
- T-105 `connections/deepseek.toml`，搜索和认扫描件共用一把钥匙。不用再注册一家；搜索每千次 0.75 美元，认字每千页 0.225 美元（https://api-docs.deepseek.com/quick_start/pricing ）。`about` 在你连接时就打印出来：

```toml
about = "Web search, and reading scanned files. The files you ask it to read are uploaded to DeepSeek."
help = "Get a key at https://platform.deepseek.com/api_keys"
verified = "simulated"
[http]
base = "https://api.deepseek.com"
[auth]
kind = "key"
key = { env = "DEEPSEEK_API_KEY" }
[tool.search]
class = "read"
method = "POST"
path = "/v1/tools/search"
args = { query = "string", count = "integer?" }
body = { query = "{{args.query}}", count = "{{args.count}}" }
keep = ["results.title", "results.url", "results.summary", "results.snippet", "results.date"]
price_usd = 0.00075
[tool.ocr]
class = "send"
method = "POST"
path = "/v1/tools/ocr"
args = { file = "file" }
body_kind = "multipart"
body = { purpose = "text_recognition", file = "{{args.file}}" }
headers = { X-Request-Id = "{{biz_key}}" }
idem = true  # 再认一遍没有坏处，断了就重发
result = "file"
files = "file"
target = "api.deepseek.com"
title = "Upload {{args.file}} to DeepSeek to read its text"
timeout_ms = 200000  # 它自己最多做 180 秒
```
- T-97 通用邮箱走包里的 `tools/mail.py{op: "list" | "read" | "send", …}`：只用 Python 标准库的 `imaplib`、`smtplib`，密码从环境变量来。模板写 `[cli] command = "uv"` 和三个系统各自的 `install`，`run` 开头是 `["run", "--no-project", "--python", ">=3.10", "${PACK}/tools/mail.py"]`：电脑上有 Python 就用，没有由 `uv` 下；连 `uv` 都没有的点一下装（`base.md` B-241），只碍着邮箱这一家。不写进包的 `[[needs.get]]`：只连 GitHub 的人不用为它多下一份。`send` 必收 `message_id`（`connect.md` 第 8 节用 `biz_key` 填），`list` 能按它找，所以发没发出去查得到。正文交出去以后连接断了，回“结果不明”，不重发。理由：命令行邮件工具三个系统不统一。
- T-80 `skills/connect/`：怎么选、怎么验、失败看哪；**照一份 OpenAPI 说明书写连接文件**：先问你要用它做哪几件事，只挑那几个接口（一般不超过 10 个），逐个写清是读还是写、写的归哪一类、怎么查有没有做成、怎么翻页，写完用 `openagent connect test` 真调一次只读的给你看。
- T-81 GitHub 和 `connect` 选定的数据源必须用真测试账户跑通读、翻页、写、撤权；其余至少对着模拟服务跑通，写 `verified = "simulated"`，列表里照实显示。写 `real` 的要有 `connect.md` C-52 那份五行记录，没有就只许写 `simulated`。GitHub 那遍真的发过一条评论、断过一次，记录里多写 `change`、`confirm` 两行。别的格子不冒充。

**为什么**：没用真账户试过就明写，比都说能用强。**现有代码**：没有。**套用还是自己写**：全是数据文件。**怎么测**：正常 `each_template_lists`、`nine_services_pass_the_connector_suite`、`google_help_opens_personal_mode`、`deepseek_reads_a_scanned_page`、`mail_sent_is_found_by_id`；出错 `write_action_without_kind_rejected`、`mail_cut_after_body_is_unknown`；断电 `sent_mail_is_found_after_a_cut`，别的归 connect；不许误伤 `github_uses_the_gh_login`、`one_sign_in_covers_three_google_services`、`second_upload_to_deepseek_is_not_asked`、`read_only_scope_can_still_read`、`read_action_without_class_passes_check`。

### 12.2 音视频包（第 4 批，可选） {#tools-12-2}

**做完是什么样**：录音转文字、文字转语音、视频抽帧取字幕、图片裁剪转格式、生图。

**怎么做**

- T-82 `media_file{op, path, …}`：ffmpeg 的壳，只要这一个程序，不用 `ffprobe`：片长、有没有字幕轨，从 `ffmpeg -i` 打印的那几行里读。`op`：`frames`（每 n 秒一张，最多 200 张）、`subtitles`（内嵌字幕成 `.srt`）、`audio`、`cut`、`convert`、`crop`、`resize`。参数拼成数组，不经 shell。没有字幕：`no subtitle track; transcribe the audio instead`。
- T-83 `media{op: transcribe | speak | image, …}`：Rust 薄壳，调 M 的 `Media`；内容给不给得出去、花的钱算谁的，照 `route.md` M-141 第一行。音频超过服务的上限，先用 ffmpeg 按静音切段，再按时间拼回。没配：`transcribe is not set up | to allow: add [media.<name>] with do = "transcribe" to models.toml`；配了几个又没点名的，回 `route.md` M-180 那句。
- T-84 结果都登记成派生文件；转写带时间戳，引用写 `文件#00:12:31`。

**为什么**：不绑一家。**现有代码**：没有。**套用还是自己写**：ffmpeg；自己写约 350 行。**怎么测**：正常 `frames_and_subtitles`、`png_converts_to_jpg`、`long_audio_split_and_join`；出错 `not_configured_says_key`；断电 `half_output_removed`；不许误伤 `media_pack_absent_changes_nothing`。

## 13 小工具 {#tools-13}

**做完是什么样**：清单上九样都做得到。

**怎么做**

| 要什么 | 用什么 |
|---|---|
| 待办清单、提问、交付物 | `todo`、`ask_user`、`deliver` |
| 定时、等待 | `timer`；等命令结束用 `process` |
| 通知 | `ask_user{notify: true}`：只告诉你，不要回答，经渠道发出 |
| 引用 | `fetch`、`doc_read` 的来源编号 |
| 环境信息 | 系统提示里的环境说明；日期和时区在对话末尾 `[clock]` 那一行（`route.md` M-128），不写进系统提示，免得天天冲掉缓存；包开没开、缺什么用 `find_tool` |
| 临时计算 | `python`；没开数据包时 `bash` 里的 `awk`、`bc` |

- T-85 `find_tool{kind:"pack"}` 不带词就列全部包：开没开、缺什么、怎么开。

**为什么**：多数别处已有。再包一层，每次请求多花上千字。**现有代码**：没有。**套用还是自己写**：只有 T-85 是新的，约 40 行。**怎么测**：九样各用一次的 `nine_small_things` 要运行器和数据包，归集成卡。出错、断电归各领域；不许误伤 `calc_without_data_pack_ok`。

## 14 agent 自己写工具 {#tools-14}

**做完是什么样**：缺个工具，它当场写一个、试过、就在这个任务里用。新工具能叫已有的工具，里面每一次照样过批准、记账、留来源。想长期留着，问你一次。

### 14.1 脚本里叫已有的工具（第 2A 批） {#tools-14-1}

```python
# run_script 的 code；args = {"urls": [...]}
import asyncio
pages = await asyncio.gather(*[fetch(url=u) for u in args["urls"]])
[p[:200] for p in pages if "price" in p]
```

- T-113 `run_script{code, args?}`，或只给 `{resume}`（T-117），都没给报 `give code, or resume`；默认在候选名单内，按 T-11 展示；`[tools] script = false` 就没有，没有帮手程序（`BoxConfig.helper` 是空的）也没有。它在 `base.md` B-260 的小会话里跑：脚本当“模型”，每叫一个工具，就发出一次平常的工具调用。报 `ReadOnly`、`Exclusive`：它自己什么都做不了，里面每一次各判各的。在脚本里不能叫的有两种：自带的 `submit ask_user agent make_tool run_script find_tool use_tool`，照名字认，写成 `script/drive.rs` 里的一张常量表，写这几个工具的卡都不用记着；别人写的工具，自己的 `in_script()` 答假的。叫了抛 `agent cannot be called from a script; call it directly, or use a flow for many items`。给模型的说明最终文字：`Run a short Python script that calls your other tools. Use it for many calls, or when you need only a small part of large results; for one or two calls, call the tools directly. Every tool is an async function with keyword arguments: page = await fetch(url=u). asyncio.gather runs several at once. A failed call raises RuntimeError. Only the value of the last line comes back to you. No files, network or packages except through tools. Calls that need approval wait for the user.` RT-D 结构化输出随实际外层调用发射，发射成功不等于调用成功。RT-F 名单只做第一道筛选。脚本及恢复、嵌套转发始终带宿主给的脚本上下文，按解析后的真实命令和效果再查。禁止用 task、openagent 或别名直接委派、提交任务、改图或排入代执行，无法判定的调度命令也拒。普通只读及原准许的非调度操作仍过原闸，显式受权流程另按流程规则。
  - DW06（P15-T34）。内置 `run_script` 和 T-118 的命名脚本共用 `drive`。拿到末行 JSON 后，按 R-80 的尺寸规则组 `data`，带外层 `ctx.call`，用 `ctx.emit.emit("output", data).await` 等落盘。发射被拒就报错。只有对应的最终 `ToolResult` 成功，末值才生效。等待、异常退出和包的输出校验失败都不产生有效结果。保留原展示、调用闸门和重放比对。同一调用完成记录重复投递不产生第二份有效结果。
- T-114 **谁来算**：帮手进程 `openagent __script`，里面是 Monty（Rust 写的 Python 子集；先过试验 T17，有一样不过就换 `rquickjs`、写 JS：下面的都不变，P15-T33、P15-T34 用例里的脚本换成同义的 JS，得什么一条不改）。环境变量清空（Windows 上离了 `SystemRoot`、`windir` 起不来的话，只许多给这两个），工作目录是空的临时目录。主程序和它一行一个 JSON：给 `{"start": {code, args, names, at_ms, seed}}`，它回 `{"calls": [{"id": 1, "tool": "fetch", "args": {…}}]}`，再给 `{"results": […]}`，直到 `{"done": {"value": …}}` 或 `{"error": {"text": …, "line": 3}}`。
  - 一起发的（`gather`）是一条回答里的几个调用，一次批完；每批最多 16 个，多的分批，编号照写的次序，不照回来的先后。工具名不合 Python 的写法，用 `call("<全名>", {…})`。钟和随机数固定成开始那一刻的。
  - 上限：一段 200 次调用（`[tools] script_calls`）、自己算的时间共 10 秒、内存 256 MiB（`script/mod.rs` 的两个公开常量 `MOST_TIME`、`MOST_MEMORY`，话里的数也从它们来）、结果加起来 32 MiB；等工具、等人不算时间。到顶停下，写明怎么放宽：`this script made 200 calls | rule: [tools] script_calls = 200 (config.toml) | to allow: split the work, use a flow, or raise it`；时间、内存到顶也照这个写法，数写成 `10 seconds`、`256 MiB`。
  - 等批准满 60 秒就收掉帮手进程，答了再照日志重放（T-117）。它崩了、被杀：这次调用报 `the script stopped unexpectedly after <n> calls`，主程序和别的会话不受影响。
  - 理由：Monty 没有文件、网络、命令，脚本本身就不用问你，没有隔离的 Windows 上也能用；直接用机器上的 `python3`，脚本就绕开了全部工具和闸门。单独开进程，是因为解释器自己挡不住崩溃和占满内存。
- T-115 **脚本拿到什么**：工具声明了输出格式的（包的 `output`、MCP 的 `outputSchema`）给 JSON 值，别的一律给文字，不看内容猜；截断放进内容块的读全文，一个最多 1 MiB。失败、被拒抛 `RuntimeError`，字是工具的原话，脚本可以接住往下做。**只有一种被拒不抛**：这次调用被 `runner` 扩展拒掉、又留了 `done_before` 的（以前做成过、内容一样的，`ledger.md` L-137），脚本拿到的是当初那次的结果，从那条写着的会话日志里取，给法和上面一样；日志没了，或者当初记的是不明、后来才查清的，给 `{"receipt": <回执>}`。这一段有过这种的，交回去的结果末尾多一行 `[note] 12 calls had already gone through earlier and were not repeated.`（只有一次的写 `1 call had … and was not repeated.`）：不说，模型以为这次发了 20 封。断电：那条记在里面的日志里，接着跑时照它再给一次，一样。**结果不明的，脚本当场停**，接不住；外面这次也记成不明：`call 7 (mail__send to bob@example.com) may or may not have gone through; 6 calls finished before it`。理由：同一个工具有时给字、有时给表，脚本就写不对；不明的让脚本自己重试，就会发两遍。
- T-116 **父会话的日志里留两种记录**（`owner` 是脚本工具的名字）：每做完一个里面的调用，`script_call{n, tool, object, status, session, call}`；里面停下要批准时，`script_asks{session, of}`。再里面一层的由外面那层转发。界面、T-18 的次数、账本、撤回只读这两种，要全文才去翻里面的日志。断电：里面的结果先落盘，这条后落，重开时按里面的日志补齐。理由：一处记全，断线重连、换个界面都看得到。
- T-117 **断了接着做**：断电时外面这次照一期记成不明。重开后 `pick` 在下一次请求里说一句 `The script in call c5_0 was cut off after 12 finished calls. Call run_script with resume="c5_0" to go on; finished calls are not run again.`。接着跑 = 用原来的代码、`args`、钟、随机数从头重放；第几个、哪个工具、什么参数都和日志一样的，直接给记下的结果，对不上就停：`the script took another path at call 7; run it again from the start`。断在只读的调用上，再发一次；断在别的上面，或者是因为不明停下的（T-115），这一次用原来的编号重新过一遍闸门：账本说做成了的，照 `done_before` 给当初的结果，接着往下；查实没做的，用原来的号再发；还没准信的（`runner` 扩展拒了、又没留 `done_before`），照 T-115 停下。你答了不管的（那条 `done_before` 带 `unconfirmed: true`），给 `{"receipt": null, "unconfirmed": true}`，不再发，也接着往下（同 `runner.md` R-80），末尾那行 `[note]` 不数它。没有账本的对话照 `act.md` P-112 问你。父会话里这一次再记一条 `script_call`，同一个 `n` 以后一条为准。等着批准时断的，待办还是原来那一条。这个会话里有一段断掉还没接完的（因为不明停下的也算），又不带 `resume` 叫 `run_script`：代码和 `args` 都一样的，当成带了 `resume`（几段都一样，接最近那段）；回过 `took another path` 的那段不再接，照新的从头跑。从头跑的，前面做成过的发信、付款由账本认出来，不再发，脚本照样拿到当初的结果（`ledger.md` L-137）。理由：前面三十九次白做、信发两遍，都不行；第 7 封查清了还停在第 7 封，后面的人永远收不到。
- T-121 **一个工具要调别的工具，只有这一个口**：`agent_std::script::drive(ctx, engine, uses) -> ToolOutcome`，`trait Engine { async fn next(&mut self, got: Vec<Reply>) -> Next }`，`Next` 是 `Calls | Done | Failed`。内置解释器、包自己的进程（T-122）、别人用 Rust 写的工具，各是一种 `Engine`。`tools/check_rails.sh` 多一条 `tool-run`：`crates/*/src/` 里除了 `agent-runtime/src/effects/exec.rs` 和各包的 `testkit/`，不许出现 `.run(<某个 ctx>, …)`、`Tool::run(`；把自己收到的 `ctx`、`args` 原样交给包着的那个工具的（例如只改说明的外壳），行尾写 `// same call` 放过。断电不涉及。理由：没过闸门的调用，就是没问过你、也没记账的调用；一个口才守得住。

### 14.2 变成工具（第 2B 批） {#tools-14-2}

（`make_tool{action: "new" | "try" | "keep", …}`，都在 `agent-runner/src/tools/make_tool.rs`，三样各是一个公开函数 `make::{draft, trial, keep}`）

- T-122 **选哪种做法**，写进 `make_tool` 的说明：几分钟内做完的几步调用，用脚本；要第三方库、要直接读写文件，用 `program`；要等人、等几天、换 agent 的，存成流程；只是一段做法说明的，写技能。第 3 批起两种也能带 `uses`：`from = "flow:<名>"`（把发布过的流程当工具叫，等它做完返回结果，批准照流程自己的路）；`run = […]` 加 `uses`（任何语言，标准输入输出就是 T-114 那套一行一个 JSON，这种断电以后从头来）。断电：流程照它自己的恢复。理由：流程文件本来就是“几步写成一个声明”，再造一种格式，就多一套检查和一个选错的机会。

- T-86 `new{name, about, why?, from?, kind?="script" | "program" | "skill"}`：`script` 是默认，清单写 `from = "script:tool.py"` 和 `uses`；`program` 是写 `run = […]` 的那种。`from` 是跑通过的那次 `run_script` 的调用编号：代码抄进 `tool.py`，写死的值改成 `args`，那次的结果录进 `tests/run.jsonl`，`uses` 照它叫过的填好。先用 `rank` 找现成的工具、包、技能。有像的，回前三个和 `one of these may already do it; if not, call new again with "why"`。`about` 加 `why` 就是方案，记进清单。只有文字、只给这个项目用的技能，不必走这条，直接写文件（`base.md` B-233）。然后建模板 `<任务工作目录>/tools/<名字>/`：`pack.toml`、`tool.py`、三条 `[[selftest]]`（脚本的用录像，不用写这三条），模型用 `write` 改。对装好的工具再 `new` 一次，就把装着的那版抄出来当草稿。
- T-87 `try{name, args?}`，四步都过才算数：① `packs::check`（不运行）；② 声明的权限、`uses` 里的工具没有超出本会话：`this tool asks for <什么>, which this task does not have`。要的钥匙也算：清单里写的每个 `{ secret = "x" }`，都得是这个会话已经拿到真值的（`need::given`，只有替身的不算），不然 `this tool asks for secret "stripe", which this task has not been given; ask for it with ask_user first`。理由：清单是模型自己写的，不查的话，写一行就绕过了 `act.md` P-109、P-120；③ 脚本类：有录像、重放走得通就算过，不碰外面；没有录像或者走岔了，就用 `args` 在本会话里真跑一遍，该问的照问，录下来当自测。别的在 `sandbox` 里跑全部自测（放手档也是；机器上没有隔离才用会话的环境），没声明网络就断网跑；④ 独立验收：另问一次模型，只给清单、代码、自测，**不给对话**。任务里走 `route::ask_json`（用途 `Review`，`not` 写干活的那个；钱由它里面的 `budget::one_shot` 记），直接对话里走 `ctx.model.ask`，发以前拿会话的级别过 `labels::fits`（`route.md` M-186），没有收得了的就当叫不通。问“做的是不是它说的那件事”，再要三条自测没有的输入，跑一遍。
  - 过了写 `accepted.json {sha256, at_ms, review, uses}`（`uses` 是每个工具参数说明的 sha256，T-120 用），先临时文件再改名。`sha256` 盖住目录里除它以外的全部文件（按相对路径排好，路径和内容一起算），所以改权限、多放一个文件也算改过；跑工具时带 `PYTHONDONTWRITEBYTECODE=1`，免得 Python 自己往里写。④ 的模型叫不通：记 `review: "none"`，临时照用，不能长期留。
- T-88 用：`use_tool` 的目标在会话工具表里找不到时，闸门问 `RuntimeParts.late`（B-24b），`make_tool` 登记的那个就来这个目录找，只认哈希对得上 `accepted.json` 的；改过要重试：`"<名字>" changed after it was tried; run make_tool try again`。没有 `accepted.json` 的（没试过，或试了没过）：`"<名字>" has not passed its trial yet; run: make_tool try <名字>`。`program` 类权限上**等同于用 `bash` 跑一个脚本**：同一个环境、同一套批准；脚本类自己不用问，里面每一次各过各的闸门。同一任务的别的步骤、子 agent 也能用。
- T-89 次数、成败记在第 3 节的统计里。任务结束后随工作目录清掉（默认 7 天）；直接对话时跟着会话。
- T-90 `keep{name}`：④ 过了才行。调 `approve::propose(tx, by, <pack add 命令>, Some(说明))`（`ledger.md` L-114），不另造一种待办。
  - 命令 = 把这个目录装成包并启用，`only_in = [这个项目]`，带整个目录的哈希（`base.md` B-101），对不上就不装；提以前先核 `accepted.json`。版本从 `0.1.0` 起，来源写任务编号；装着同名的，`try` 时补丁号先加一，再留只列多出来的权限。
  - 说明放：清单、要的权限、能叫哪些工具（`can call: fetch, doc_make`）、用了几次成了几次、复核意见、代码在哪。直接对话够不着库，经 `Control` 发同一条命令，说明跟着命令走（`note`）。
  - 你点 `do`，L 就执行这条命令，断电也只装一次（L-115）；点 `drop` 照旧临时用。
- T-91 `keep` 没有“全局可用”这个选项；要全局，运行 `openagent pack add <目录>`。
- 技能走同样三步，① 查 `SKILL.md` 的开头和引用的文件。

### 14.3 包里的脚本工具，给窄权限 {#tools-14-3}

- T-118 清单写 `from = "script:<文件>"` 的必须写 `uses = [工具名…]`，能用 `github__*`；没写不能启用：`weekly_prices: from = "script:…" needs uses = [the tools it may call]`。它能叫的 = `uses` 里的 ∩ 会话许可的。叫了没写的：`blocked: call mail__send | rule: weekly_prices lists only fetch, doc_make in uses (pack.toml) | to allow: add it to uses, then run make_tool try again`。开包时列 `can call: fetch, mail__send`，新版多了一个照 `base.md` B-105 再问。
  - **给窄权限**：岗位、步骤点名了 `weekly_report` 而没点名它的 `uses`，那几样跟着装进会话，放进 `Shown.inner`（`base.md` 2.3 节）：模型看不见，直接叫回 `mail__send is only available inside weekly_report`；权限档拒绝的照旧拒，该问的照问。`uses` 不会让会话多出权限。理由：“只会发周报”比“有整个邮箱”安全，也更好用。
- T-119 **四个阶段**：草稿 → 试过（这个任务里能用）→ 这个项目（`keep`，你点一下）→ 全部项目（你自己 `pack add`）。留下的从不自动停用、删除，多久没用都叫得到；目录写不下时谁排前面，照 T-18 的成败次数。`openagent pack list --tools` 列出每个的版本、用了几次、成了几次、上次哪天（T-18 的 `last_ms`），没用过的写 `never`。断电不涉及：只读。理由：成败次数本来就记着，够排先后；再记多少天没用，只影响目录里那 2000 字节。
- T-120 **用到的工具变了**：`accepted.json` 里 `uses` 的 sha256 和现在的对不上，不拦，照跑；出错时多说一句 `fetch changed its arguments since this tool was tried; run make_tool new weekly_prices, fix it and try again`。`uses` 里有停用的、没连上的，单子上写 `(needs github__list_issues, which is off | to allow: openagent pack enable tool:github__list_issues)`。改好再留，补丁号加一（T-90），用它的定时规则不用改。断电不涉及。理由：别人的工具会改，自己做的要说得出是哪儿变了。

**为什么**：临时工具不问人，因为它做不了比 `bash` 更多的事。复核不给对话，免得顺着作者点头。走 `use_tool`，工具表不变，缓存不失效。不放进项目目录：那里默认不可信，反而用不了。脚本叫工具，没选“只许叫不用批准的”（Pydantic 的默认做法）：读四十页、发两封信就做不成。没选厂商那边的容器跑代码（Anthropic）：只有一家能用，也连不到本机工具。

**现有代码**：没有；执行用 base 的 `setup/packs/run.rs`。**套用还是自己写**：解释器用试验 T17 选定的那个，先试 `monty 1.7.0`（https://github.com/pydantic/monty ）；`make_tool` 约 680 行，脚本约 1100 行。

**怎么测**：正常 `write_try_use_in_same_task`、`run_once_then_it_is_a_tool`、`keep_then_new_task_same_project`、`role_with_only_the_narrow_tool`。出错 `inner_send_asks_exactly_like_a_direct_send`、`your_hook_script_also_sees_inner_calls`、`call_outside_uses_is_blocked`、`similar_tool_suggested_first`、`declares_more_than_session_refused`、`edited_after_accept_must_retry`。断电 `cut_off_script_goes_on_where_it_was`、`settled_send_lets_the_script_go_on`、`killed_while_waiting_resumes_the_same_ask`、`killed_between_try_and_accept`、`keep_approved_twice_installs_once`。不许误伤 `forty_page_script_asks_nothing`、`draft_use_needs_no_prompt`、`no_review_model_still_usable`。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 读过又变了的文件不能整份重写 | 盖掉别人的改动 | 自己格式化过再重写 | 开 | 模型再读一次，不问人 | `write_after_formatter_needs_one_read` |
| 包和连接的工具超过 16 KB 进目录，所有直展另受总额约束 | 每次请求都带几万字 | 常用的连接多走一步 | 16384 字节 | 逐个写名字；调大 `[tools] direct_bytes` | `named_tool_never_hidden` |
| 搜索、网页正文的长度 | 撑爆上下文 | 长文章、大文件 | 100 条；40000 字节；64 MB | `limit`；`read blob:`；`curl` | `big_file_points_to_curl` |
| 附件 200 MB | 磁盘塞满 | 长视频 | 开 | 放进工作区，给路径 | `workspace_file_no_size_limit` |
| 付款、发布、删除、用账号发要问 | 花钱、丢东西、替你说话 | 按钮碰巧像 | 平衡、谨慎 | 批一次；发布、删除、发送能选这个网站以后都行，付款不能（`act.md` P-34）；放手档 | `submit_without_identity_no_prompt`、`site_allowed_once_never_asks_again` |
| 密码框、验证码框不代填 | 采集密码 | 你自己的测试站 | 开，本机和内网只免普通字段限制；验证码由本人输入 | 密码存过、绑了这个主机的由壳填；交给你填；`openagent allow add password --conn web --to <主机>` | `localhost_password_ok`、`saved_password_is_filled_by_the_shell`、`password_grant_lets_that_site_be_filled` |
| 存过的密码只填进绑了的主机（T-104） | 假网页、嵌进来的框架骗走密码 | 换了域名；本机的测试站 | 开 | `openagent secret set <名字> --host <主机>`；交给你填 | `saved_password_is_filled_by_the_shell` |
| 把文件传给 DeepSeek 认字要问（T-106） | 你的文件悄悄离开这台机器 | 一次要认很多份 | 平衡、谨慎 | 批一次；点“以后都行”；装 tesseract | `second_upload_to_deepseek_is_not_asked` |
| 上传工作区以外的文件要问（T-54） | 私人文件被悄悄传走 | 桌面上的简历 | 平衡、谨慎 | 点“这个文件”，或“这个目录以后都行”；放手档 | `upload_from_desktop_asks_once`、`upload_from_workspace_ok` |
| 私钥、登录状态的目录传不出去（T-54） | 钥匙外泄 | 真要传公钥的 | 开 | 把那个文件抄进工作区 | `upload_from_workspace_ok` |
| 你接手时它的网页工具停着（T-140） | 两边同时点；读到你打的密码 | 你忘了还 | 开 | 点 `Give it back`；10 分钟没动静自动还 | `a_few_clicks_keep_the_page_and_make_no_identity` |
| 一次最多转 20 份（T-138） | LibreOffice 卡死、占满机器 | 一整个文件夹 | 开 | 分几次叫 | `twenty_files_convert_in_one_call` |
| 浏览器只开工作区里的本机文件，上传按链接指到的那个算（T-126） | 工作区里放一个链接，把别处的文件当工作区的传走 | 打开别处的一份网页存档 | 总是 | 抄进工作区；上传别处的，问一次 | `agent_opens_its_own_page`、`plain_upload_keeps_its_name` |
| 默认不露 `browser_run_code_unsafe`（T-45） | 在隔离外跑代码 | 复杂的页面脚本 | 不露 | `[mcp.browser] only` 里加上它，照 `other` 问；多数用 `browser_evaluate` 就够 | `run_code_listed_asks_once`、`evaluate_reads_table_ok` |
| 包里的连接模板，会改东西的动作没写类别，不让启用（T-102） | 漏写的删除、发送没人问 | 漏写一行的模板 | 开 | 照提示加一行 `class`；抄成自己的连接文件，只提醒 | `read_action_without_class_passes_check` |
| 一个身份同时一个会话 | 登录状态互相踩坏 | 两件事同时要登录 | 开 | 等；另建一个身份 | `two_identities_do_not_mix` |
| 谨慎档没代理不起浏览器 | 绕过网络名单 | 谨慎档里开网页 | 谨慎 | 换平衡档；装好代理 | `balanced_browser_needs_no_proxy` |
| 哪层隔离都起不来，就不开浏览器（T-110） | 一个坏网页动你整个账户 | 锁了命名空间的服务器；Docker 里 | 开 | 装 `bubblewrap`；照提示只放开这一个程序；搜索、`fetch` 照用 | `bwrap_holds_the_browser_when_chromium_cannot`、`chromium_keeps_its_own_layer_when_it_can` |
| 外部库只读连 | 误改业务库 | 真要写库 | 开 | `sql_exec`，批一次 | `local_sqlite_write_no_prompt` |
| 几种币种不许直接相加 | 错的合计 | 已经知道汇率 | 开 | 传 `rates`，或按币种分开 | `sum_single_currency_ok` |
| 改名撞名时一个都不动 | 丢文件 | 只想先改没撞的 | 开 | 去掉撞的几对再来 | `case_only_rename_on_macos_ok` |
| 真实屏幕默认看不到、点不了 | 误点、偷看 | 要它操作桌面应用 | 关 | 要点，用虚拟桌面；要它看，自己加 `connections/screen.toml`（T-76），只能看 | `desktop_click_no_prompt` |
| 临时工具不能多要权限 | 给自己放权 | 真的需要新权限 | 开 | 先在会话里批那一项，再试 | `draft_use_needs_no_prompt` |
| 一段脚本 200 次调用、10 秒计算、256 MiB（T-114） | 死循环、占满内存、刷爆对方 | 真有上千条要处理的 | 开 | 拆开、存成流程，或 `[tools] script_calls` | `forty_page_script_asks_nothing` |
| 脚本里不能叫 agent、提问、交结果（T-113） | 绕开子 agent 的名额和收信的规矩 | 想对每条材料派一个 agent | 开 | 直接叫；很多条的用流程的 `map` | `thirty_real_scripts_run` |
| 脚本工具只能叫 `uses` 里的（T-118） | 装来的工具顺手用你的邮箱 | 作者漏写了一个 | 开 | 加进 `uses`，再试一次 | `script_tool_inside_its_uses_asks_nothing_more` |
| 参数不合说明的不执行（T-16） | 点完头才被对方退回 | 说明本身写得怪的服务 | MCP 和包的工具 | 不认的关键字本来就放过；还不行就改连接文件里的参数 | `odd_schema_words_do_not_block` |

## 要别人提供

- **骨架**：第 1 批放 `tools/seen.rs`，把 `Arc<Seen>` 传进三个工具（`with_seen`）；第 1 节代码块里的先放空的，两个 `after` 回错误，`file_lock` 回 `None`。2A 放本领域新文件的空壳和登记、`prompts/tools/*.md`、`packs/`，`Cargo.toml` 加 `ignore` `htmd` `encoding_rs`；另加 `agent-std/src/testkit/web.rs`：`pub struct WebOpt { pub browser_args: Vec<String>, pub window: Option<PathBuf> }`、`pub fn web_pack(opt: WebOpt) -> TempDir`（T-101），由骨架写全。第 4 批放 `browser::{screen, held}` 和 T-139 的类型（`screen` 答 `Closed`，`held` 答假）、`packs/web/tools/screen.mjs` 的空壳。第 2A 批另登记 `packs/web/tools/setup.mjs`、`packs/web/tools/secrets.mjs`、`packs/connectors/connections/deepseek.toml`、`packs_web_setup.rs`、`packs_web_secret.rs`。2A 还放 `script/mod.rs` 的类型（`Engine Next Reply`、协议的几种消息）、`Late` 的清单 `HostParts.late_list`（回空）、`agent_runner::args_fit`（都放行）、P15-T02、T04、T05、T07 说明里“签名”那段的类型和空函数；`prompts/tools/{grep,find,ls}.md` 各多一行讲 `all`（T02 说明）。
- **base**：B-24b 转来的调用参数错了附说明（T-16）；清单的 `[[tool]]` 认 `known`（T-61；查和填由 P15-T16 加进 `run.rs`）；会话有 `identity` 的，起包的服务时给 `OA_IDENTITY`（T-46）；都给 `OA_SCOPES`（T-53）；B-100 查 T-102；`[needs] setup` 的一条能写 `{ run, place = "host" }`，点了头才在隔离外跑（T-94）；`secrets/index.toml` 每把一张表、`hosts` 写在一行里，壳要读它（T-104）。 2.4 节的会话里面的会话（T-113）；`HostParts.late_list: Option<Arc<dyn Fn(&SessionId) -> Vec<ToolSpec> + Send + Sync>>`，`find_tool` 靠它列出草稿（T-14）。
- **act**：`conn = "web/<身份>"`、`browser::changed`（T-52）；授权的类别名 `password`（T-53）；`save::at_start(act, root, session, path) -> Option<String>`：本会话最早那个存档点里这份文件的 sha256（T-61）。
- **box**：名单会话的代理没起来时，E-166 起 `host` 的进程把 `HTTPS_PROXY` 设成空串，壳据此认出“该有却没有”（T-57）。
- **connect**：`connect add` 从模板加的，先打印模板的 `about`（T-105）。
- **dev**：CI 装 Node、uv、Docker；不放开用户命名空间的那个 Linux 作业也装网页包、真开一次（T-110）；抓包看 Playwright MCP 外发什么。

别的都已写在对方文件里，编号见各条。

## 要改约定

没有。

## 拿不准

- Exa 的条款（https://exa.ai/terms ）不许未经书面允许 “download, modify, copy, distribute …” 它给的信息。搜索结果留在会话日志里算不算，发布前要人读一遍。
- 浏览器一组约 11 KB 是按四个工具推的，P15-T12 合并前量真的；超了就把说明写短。
- LibreOffice 在 macOS 隔离里能不能跑没试过。不行就先镜像、再 `host`。

## 卡片草稿

```json
[
{"id":"P15-T01","title":"按文件排队、写前查版本","stage":"1","tier":"strong","size":"L","owns":["crates/agent-std/src/tools/seen.rs"],"edits":["crates/agent-std/src/tools/read.rs","crates/agent-std/src/tools/write.rs","crates/agent-std/src/tools/edit.rs","crates/agent-std/src/save/state.rs"],"tests":["tools_seen.rs","os_file_lock.rs","tools_read.rs","tools_write.rs","tools_edit.rs"],"after":[],"covers":["BASE-11"],"what":"T-1 到 T-5、T-92、T-103"},
{"id":"P15-T02","title":"find、ls 和遍历","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-std/src/tools/find.rs","crates/agent-std/src/tools/ls.rs"],"tests":["tools_find.rs","tools_ls.rs"],"after":["骨架2A"],"covers":["TOOL-01"],"what":"二期卡 P2-S01、S03 加 T-7、T-8、T-10"},
{"id":"P15-T03","title":"grep","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-std/src/tools/grep.rs"],"tests":["tools_grep.rs"],"after":["P15-T02"],"covers":["TOOL-01"],"what":"二期卡 P2-S02 加 T-6、T-9"},
{"id":"P15-T04","title":"挑工具的两个纯函数","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-std/src/pick/mod.rs","crates/agent-std/src/pick/rank.rs"],"tests":["pick_narrow.rs","pick_rank.rs"],"after":["骨架2A","P15-K03"],"covers":["CAT-04","CAT-05"],"what":"T-11 到 T-13 含 fit 总预算、T-17 按字的那部分"},
{"id":"P15-T05","title":"find_tool 和 use_tool","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/tools/find_tool.rs","crates/agent-std/src/tools/use_tool.rs"],"edits":["crates/agent-std/src/setup/build.rs","crates/agent-std/src/ext/mcp/tool.rs","crates/agent-std/src/setup/packs/run.rs","crates/agent-runner/src/extra.rs"],"tests":["tools_find_tool.rs","tools_use_tool.rs","crates/agent-runner/tests/args_fit.rs"],"after":["P15-B30","P15-C01","P15-C02","P15-F05","P15-K04","P15-T04"],"covers":["CAT-04","CAT-05","TOOL-11"],"what":"T-14 到 T-16（含问你以前先查参数）、T-85、T-11 的分层装配和 C-12 的单连接补载"},
{"id":"P15-T06","title":"pick 扩展：技能、成败统计","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-std/src/pick/ext.rs","crates/agent-std/src/pick/stats.rs"],"edits":["crates/agent-std/src/pick/rank.rs"],"tests":["pick_skills.rs","pick_stats.rs","pick_embed.rs"],"after":["P15-T04","P15-B48","P15-K02","P15-K04","P15-T05"],"covers":["CAT-06","CAT-05"],"what":"T-17 的成败加分和按意思排（`find.md` K-32）、T-18 到 T-22；T-17 里交给你自己的程序排（M-158，经 `plug::ask`）"},
{"id":"P15-T07","title":"网页转文字、来源","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-std/src/net/text.rs"],"tests":["net_text.rs"],"after":["骨架2A"],"covers":["TOOL-05","TOOL-11"],"what":"T-28 到 T-30、T-134：page、locate、sources，含 T-32 里旧正文挪进 also；登记 quotes 归 T08","evidence":["试验 T6 用过的那 30 页（`P15-G05` 加库以前抓的），每页在浏览器里照人看到的抄 3 句，挑带链接、加粗、角标的：90 句 `locate` 全找得到，行号对；各改一个字，90 句全找不到。差一句就把那句做成用例"]},
{"id":"P15-T08","title":"fetch","stage":"2A","tier":"normal","size":"L","owns":["crates/agent-std/src/tools/fetch.rs"],"edits":["crates/agent-std/src/pick/ext.rs"],"tests":["tools_fetch.rs"],"after":["P15-B12","P15-E12","P15-M05","P15-P13","P15-T07","P15-T10"],"covers":["TOOL-05"],"what":"T-26、T-27、T-31；pick 扩展登记 T-30 的 quotes；`box.md` E-151 里 `said` 由 `fetch` 填"},
{"id":"P15-T30","title":"read 认日志范围、重复读只说没变","stage":"2A","tier":"normal","size":"S","owns":[],"edits":["crates/agent-std/src/tools/read.rs","crates/agent-std/src/tools/seen.rs","crates/agent-std/src/pick/ext.rs"],"tests":["tools_reread.rs"],"after":["P15-B30","P15-T06"],"covers":["BASE-11"],"what":"T-93"},
{"id":"P15-T33","title":"脚本怎么算：协议、帮手进程、假模型","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/script/mod.rs","crates/agent-std/src/script/wire.rs","crates/agent-std/src/script/monty.rs","crates/agent-std/src/script/model.rs"],"tests":["script_engine.rs"],"after":["骨架2A","P15-D36","P15-E08"],"covers":["PAK-08"],"what":"T-114，T-115 的取值；协议名 `script`、价格为 0 的模型条目"},
{"id":"P15-T34","title":"run_script：脚本里叫已有的工具","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/script/drive.rs","crates/agent-std/src/tools/run_script.rs","crates/agent-std/prompts/tools/run_script.md"],"edits":["crates/agent-std/src/pick/ext.rs","crates/agent-std/src/setup/names.rs","crates/agent-std/src/setup/build.rs"],"tests":["script_gate.rs","script_state.rs","crash_script.rs"],"after":["P15-B26","P15-B43","P15-C01","P15-E23","P15-P09","P15-P13","P15-P14","P15-T06","P15-T08","P15-T33"],"covers":["PAK-08"],"what":"T-113、T-115 到 T-117、T-121 的 `drive`；`act.md` P-115 真跑一遍"},
{"id":"P15-T35","title":"包里的脚本工具、只给一个窄工具","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-std/src/script/named.rs"],"edits":["crates/agent-std/src/setup/packs/check.rs","crates/agent-std/src/setup/packs/layer.rs","crates/agent-std/src/setup/plan.rs","crates/agent-std/src/pick/mod.rs","crates/agent-std/src/setup/packs/store.rs"],"tests":["packs_script_tool.rs"],"after":["P15-T34"],"covers":["PAK-08"],"what":"T-118、T-12 里 `made` 那一行；清单的 `from`、`uses` 怎么用"},
{"id":"P15-T09","title":"search","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-std/src/tools/search.rs"],"tests":["tools_search.rs"],"after":["P15-C01","P15-T08","P15-T05","P15-C03"],"covers":["TOOL-05"],"what":"T-23 到 T-25、T-99"},
{"id":"P15-T10","title":"附件","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-std/src/tools/attach.rs","crates/agent-std/src/save/attach.rs"],"tests":["tools_attach.rs"],"after":["骨架2A"],"covers":["TOOL-12"],"what":"T-33 到 T-36"},
{"id":"P15-T11","title":"view","stage":"2A","tier":"normal","size":"S","owns":["crates/agent-std/src/tools/view.rs"],"edits":["crates/agent-runtime/src/handles.rs","crates/agent-runtime/src/links.rs"],"tests":["tools_view.rs","os_office_view.rs"],"after":["P15-M14","P15-T10","P15-T20","P15-T19"],"covers":["TOOL-09"],"what":"T-37、T-38"},
{"id":"P15-T12","title":"网页包和浏览器的壳","stage":"2A","tier":"strong","size":"L","owns":["packs/web/tools/browser.mjs","packs/web/examples/compare_prices.md","packs/web/tests/eval.jsonl","packs/web/tests/faults.jsonl"],"edits":["packs/web/pack.toml","crates/agent-std/src/ext/mcp/tool.rs","crates/agent-std/src/ext/actions.rs"],"tests":["packs_web.rs","tests/world/shop.py"],"after":["P15-B23","P15-D04","P15-E27","P15-E36","P15-P21","P15-P24","P15-T07","P15-T14","P15-T32","P15-T22"],"covers":["PAK-09","TOOL-06","TOOL-13"],"what":"T-39 到 T-42、T-45、T-53 到 T-57、T-98 的格式、T-100 里壳写的那一行、T-101、T-123；T-32 里壳取 HTML、MCP 层写 `[source …]` 那一行","evidence":["试验 T14：Playwright MCP 跑一遍常用操作并抓包，只连要去的网站。有上报就找开关关掉；关不掉，就在壳给浏览器的启动参数里把那个地址指到走不通的地方（`--host-resolver-rules=MAP <那个地址> ~NOTFOUND`），或者用出网名单挡掉，再抓一遍，一次都没连上才算；这时加一条用例，让 `collect.test` 扮那个地址，它收到 0 次。挡不掉就停下告诉 owner","动手以前先真跑一遍 0.0.88：打开、点一下、换一页，三次的原始返回存成 `canned_snapshots_read_the_same` 的样本。要看清两说哪个对：源码读出来，点击以后只给文件链接；0.0.87 的发布说明写的是连整张快照一起给。壳自己再取整张，两种都管用，不用改 T-123；另外两件（换一页编号从 e1 重数、`_meta` 能原样带出来）有一件不是，先改 T-123"]},
{"id":"P15-T13","title":"身份和人接管","stage":"2A","tier":"strong","size":"L","owns":["packs/web/tools/identity.mjs","packs/web/skills/web/SKILL.md"],"edits":["packs/web/tools/browser.mjs","tests/world/shop.py"],"tests":["packs_web_handoff.rs","crates/agent-cli/tests/web_password_grant.rs"],"after":["P15-T07","P15-T08","P15-T12"],"covers":["TOOL-06"],"what":"T-46 到 T-50、T-53 的授权那一半、T-58、T-135；T-123 里点以前再看一眼；技能里 T-30 的脚注写法；PT15","evidence":["动手以前先在三个系统上真试一次：种一个不写过期时间的 cookie，关掉浏览器，带 `--restore-last-session` 再开，cookie 和那一页都在；不带的那次不在。`--headless=new` 下也一样；停在 `POST` 结果页时强杀再开，服务器没有多收到一次"]},
{"id":"P15-T31","title":"存过的密码由壳填","stage":"2A","tier":"strong","size":"S","owns":["packs/web/tools/secrets.mjs"],"edits":["packs/web/tools/browser.mjs"],"tests":["packs_web_secret.rs"],"after":["P15-B36","P15-T12"],"covers":["TOOL-06"],"what":"T-104"},
{"id":"P15-T14","title":"网页动作分类","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/tools/browser.rs"],"tests":["tools_browser.rs"],"after":["骨架2A"],"covers":["TOOL-06"],"what":"T-51、T-52、T-100、T-123 里没有快照就问的那一行，T-54 里分得出是不是工作区外的那半"},
{"id":"P15-T32","title":"网页包：清单、装浏览器","stage":"2A","tier":"normal","size":"M","owns":["packs/web/pack.toml","packs/web/package.json","packs/web/package-lock.json","packs/web/tools/setup.mjs"],"edits":["crates/agent-std/src/tools/browser.rs"],"tests":["packs_web_setup.rs"],"after":["P15-B23","P15-C03"],"covers":["PAK-09","TOOL-06"],"what":"T-94、T-110、T-111"},
{"id":"P15-T15","title":"数据包：python 工具","stage":"2A","tier":"normal","size":"M","owns":["packs/data/pack.toml","packs/data/py/pyproject.toml","packs/data/py/uv.lock","packs/data/tools/python.py","packs/data/examples/clean_sheet.md","packs/data/tests/eval.jsonl","packs/data/tests/faults.jsonl"],"tests":["packs_data.rs"],"after":["P15-B23","P15-D04","P15-B47"],"covers":["PAK-09","TOOL-07","TOOL-11","TOOL-13"],"what":"T-41、T-59、T-136"},
{"id":"P15-T16","title":"数据包：读写检查","stage":"2A","tier":"strong","size":"L","owns":["packs/data/py/oa.py","packs/data/tools/data_check.py","packs/data/checks/workbook_ok.toml","packs/data/skills/data/SKILL.md"],"edits":["packs/data/pack.toml","crates/agent-std/src/setup/packs/run.rs"],"tests":["packs/data/tests/make_books.py","packs_data_books.rs","os_office_books.rs"],"after":["P15-P08","P15-T10","P15-T15"],"covers":["TOOL-07"],"what":"T-43、T-44、T-60 到 T-62、T-66、T-95，T-137 里 `.xls`；PT04","fixtures":["packs/data/samples/"]},
{"id":"P15-T17","title":"数据包：SQL","stage":"2A","tier":"normal","size":"M","owns":["packs/data/tools/sql.py"],"edits":["packs/data/pack.toml","crates/agent-std/src/setup/packs/run.rs","crates/agent-std/src/ext/actions.rs"],"tests":["packs_data_sql.rs","os_container_data_sql.rs"],"after":["P15-T15"],"covers":["TOOL-07"],"what":"T-63 到 T-65"},
{"id":"P15-T18","title":"文档包：读","stage":"2A","tier":"normal","size":"M","owns":["packs/docs/pack.toml","packs/docs/py/pyproject.toml","packs/docs/py/uv.lock","packs/docs/tools/doc_read.py","packs/docs/examples/list_deadlines.md","packs/docs/tests/eval.jsonl","packs/docs/tests/faults.jsonl"],"tests":["packs_docs.rs","os_office_docs.rs"],"after":["P15-B23","P15-B47","P15-D04"],"covers":["PAK-09","TOOL-08","TOOL-13"],"what":"T-67、T-68、T-106、T-107，T-137 里给 `doc_read` 的那半；T-72 里转 PDF 那一段"},
{"id":"P15-T19","title":"文档包：写和转换","stage":"2A","tier":"normal","size":"M","owns":["packs/docs/tools/doc_make.py","packs/docs/skills/docs/SKILL.md"],"edits":["packs/docs/pack.toml","crates/agent-std/src/setup/packs/run.rs"],"tests":["packs_docs_make.rs","os_office_make.rs"],"after":["P15-E36","P15-T18","P15-T32"],"covers":["TOOL-08"],"what":"T-69、T-70（经 `box.md` E-202 打印）、T-72、T-108、T-138"},
{"id":"P15-T20","title":"文档包：渲染检查","stage":"2A","tier":"strong","size":"M","owns":["packs/docs/tools/doc_check.py","packs/docs/checks/doc_ok.toml"],"edits":["packs/docs/pack.toml","packs/docs/skills/docs/SKILL.md"],"tests":["packs/docs/tests/make_docs.py","packs_docs_check.rs","os_office_check.rs"],"after":["P15-T16","P15-T18"],"covers":["TOOL-08"],"what":"T-71、T-96；PT05。20 份样本由 make_docs.py 生成，放 packs/docs/samples/，一起提交","fixtures":["packs/docs/samples/"]},
{"id":"P15-T38","title":"对话里交文件：自己先打开看一遍","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-runner/src/verify/chat.rs"],"edits":["crates/agent-runner/src/verify/mod.rs","crates/agent-runner/src/tools/deliver.rs"],"tests":["crates/agent-runner/tests/verify_chat.rs","crates/agent-runner/tests/os_office_chat.rs"],"after":["骨架2A","P15-T16","P15-T20","P15-T11","P15-V18","P15-L13"],"covers":["TOOL-08"],"what":"`verify.md` V-16a 里 `on_deliver` 的批 2A 那半（`sources_open` 归 P15-V04）"},
{"id":"P15-T21","title":"电脑包：文件管理","stage":"2A","tier":"normal","size":"M","owns":["packs/computer/pack.toml","packs/computer/py/pyproject.toml","packs/computer/py/uv.lock","packs/computer/tools/rename.py","packs/computer/skills/files/SKILL.md","packs/computer/examples/rename_photos.md","packs/computer/tests/eval.jsonl","packs/computer/tests/faults.jsonl"],"tests":["packs_computer.rs"],"after":["P15-B23","P15-D04"],"covers":["PAK-09","TOOL-01"],"what":"T-73、T-74；PT06"},
{"id":"P15-T22","title":"虚拟桌面和设备模拟器","stage":"2A","tier":"normal","size":"M","owns":["packs/computer/image/Dockerfile","packs/computer/image/run.sh","packs/computer/skills/desktop/SKILL.md","packs/computer/sim/device.py"],"edits":["packs/computer/pack.toml","crates/agent-std/src/ext/mcp/tool.rs"],"tests":["os_container_desktop.rs","packs_computer_device.rs"],"after":["P15-C01","P15-E27","P15-P13","P15-T21"],"covers":["TOOL-10","TOOL-13"],"what":"T-75 到 T-78","evidence":["试验 T14 的另一半：agent-desktop 跑一遍常用操作并抓包，不往外连"]},
{"id":"P15-T23","title":"连接器：前三份模板","stage":"2A","tier":"normal","size":"M","owns":["packs/connectors/pack.toml","packs/connectors/connections/github.toml","packs/connectors/connections/google.toml","packs/connectors/connections/http.toml","packs/connectors/examples/triage_issues.md","packs/connectors/tests/eval.jsonl","packs/connectors/tests/faults.jsonl"],"tests":["packs_connectors.rs"],"after":["P15-C05","P15-C03","P15-C06","P15-B23","P15-D04"],"covers":["PAK-09","TOOL-13"],"what":"T-79（GitHub、Google、内部 HTTP）、T-81、T-102"},
{"id":"P15-T24","title":"连接器：邮箱、Notion、Slack","stage":"2A","tier":"light","size":"S","owns":["packs/connectors/skills/connect/SKILL.md","packs/connectors/connections/mail.toml","packs/connectors/connections/notion.toml","packs/connectors/connections/slack.toml"],"edits":["packs/connectors/pack.toml"],"tests":["packs_connectors_office.rs"],"after":["P15-T23"],"covers":["PAK-09"],"what":"T-79、T-80"},
{"id":"P15-T25","title":"连接器：AWS、Vercel、HubSpot、DeepSeek","stage":"2A","tier":"normal","size":"S","owns":["packs/connectors/connections/aws.toml","packs/connectors/connections/vercel.toml","packs/connectors/connections/hubspot.toml","packs/connectors/connections/deepseek.toml"],"edits":["packs/connectors/pack.toml"],"tests":["packs_connectors_cloud.rs"],"after":["P15-T09","P15-T18","P15-T23"],"covers":["PAK-09"],"what":"T-79、T-105"},
{"id":"P15-T40","title":"九家每样都写全，每一格都验过","stage":"2A","tier":"normal","size":"L","owns":["packs/connectors/connections/notion-rows.toml","packs/connectors/SUPPORT.md","packs/connectors/tests/cells/github.toml","packs/connectors/tests/cells/google.toml","packs/connectors/tests/cells/http.toml","packs/connectors/tests/cells/mail.toml","packs/connectors/tests/cells/notion.toml","packs/connectors/tests/cells/notion-rows.toml","packs/connectors/tests/cells/slack.toml","packs/connectors/tests/cells/aws.toml","packs/connectors/tests/cells/vercel.toml","packs/connectors/tests/cells/hubspot.toml","packs/connectors/tests/cells/deepseek.toml"],"edits":["packs/connectors/connections/github.toml","packs/connectors/connections/google.toml","packs/connectors/connections/http.toml","packs/connectors/connections/mail.toml","packs/connectors/connections/notion.toml","packs/connectors/connections/slack.toml","packs/connectors/connections/aws.toml","packs/connectors/connections/vercel.toml","packs/connectors/connections/hubspot.toml","packs/connectors/connections/deepseek.toml","packs/connectors/skills/connect/SKILL.md","packs/connectors/pack.toml"],"tests":["crates/agent-runner/tests/packs_connectors_matrix.rs"],"after":["P15-C10","P15-C51","P15-C52","P15-T23","P15-T24","P15-T25"],"covers":["CON-10","CON-07"],"what":"T-145 到 T-150：九家的写、流、做不到的话，每一格的样本，`SUPPORT.md`"},
{"id":"P15-T26","title":"make_tool：写、试、当场用","stage":"2B","tier":"strong","size":"L","owns":["crates/agent-runner/src/tools/make_tool.rs","crates/agent-runner/src/made.rs"],"edits":["crates/agent-runner/src/extra.rs"],"tests":["make_tool.rs","crash_make_tool.rs"],"after":["P15-T05","P15-M20","骨架2B","P15-T35"],"covers":["PAK-08"],"what":"T-86 到 T-89、T-122 的说明；`find_tool` 列草稿的 `HostParts.late_list`"},
{"id":"P15-T27","title":"make_tool：长期留下；用到的工具变了说得出","stage":"2B","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/tools/make_tool.rs","crates/agent-std/src/script/named.rs","crates/agent-std/src/tools/find_tool.rs","crates/agent-std/src/pick/mod.rs","crates/agent-cli/src/cmd/pack.rs","crates/agent-cli/tests/pack_cmd.rs","crates/agent-cli/src/args.rs"],"tests":["make_tool_keep.rs"],"after":["P15-B23","P15-B25","P15-L08","P15-T26"],"covers":["PAK-08"],"what":"T-90、T-91、T-119、T-120"},
{"id":"P15-T39","title":"浏览器画面：看得到，能接手","stage":"4","tier":"strong","size":"L","owns":["packs/web/tools/screen.mjs"],"edits":["packs/web/tools/browser.mjs","packs/web/tools/identity.mjs","crates/agent-std/src/tools/browser.rs","crates/agent-runner/src/exec/session.rs","crates/agent-std/tests/packs_web_handoff.rs","tests/world/shop.py"],"tests":["packs_web_screen.rs","crates/agent-runner/tests/browser_hold.rs"],"after":["骨架4","P15-R14","P15-T31"],"covers":["TOOL-06"],"what":"T-139、T-140；T-58 那句话里多出来的一条路；`runner.md` R-195 里“你在网页上拿着”那一样","os":["linux","macos","windows"]},
{"id":"P15-T37","title":"流程当工具、别的语言的脚本也能叫工具","stage":"3","tier":"normal","size":"M","owns":["crates/agent-std/src/script/process.rs"],"edits":["crates/agent-std/src/script/named.rs","crates/agent-std/src/setup/packs/run.rs","crates/agent-runner/src/tools/flow.rs"],"tests":["packs_run_calls.rs","crates/agent-runner/tests/flow_as_tool.rs"],"after":["骨架3","P15-T35","P15-W17","P15-W18"],"covers":["PAK-08"],"what":"T-122 的 `flow:` 和 `run` 加 `uses`"},
{"id":"P15-T28","title":"音视频包、media 工具","stage":"4","tier":"normal","size":"L","owns":["crates/agent-std/src/tools/media.rs","packs/media/pack.toml","packs/media/tools/media_file.py","packs/media/skills/media/SKILL.md","packs/media/examples/summarize_recording.md","packs/media/tests/eval.jsonl","packs/media/tests/faults.jsonl"],"edits":["crates/agent-std/src/setup/build.rs"],"tests":["tools_media.rs","packs_media.rs","os_media.rs"],"after":["骨架4","P15-M37"],"covers":["TOOL-09","PAK-09","CAT-05"],"what":"T-82 到 T-84"},
{"id":"P15-T29","title":"连接器：通用邮箱的命令行工具","stage":"2A","tier":"normal","size":"S","owns":["packs/connectors/tools/mail.py"],"edits":["packs/connectors/connections/mail.toml"],"tests":["packs_mail.rs"],"after":["P15-T24"],"covers":["PAK-09"],"what":"T-97；对着本机起的假 IMAP、SMTP 跑"}
]
```
