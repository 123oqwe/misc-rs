# 装配、工具与环境的裁决单

[首页](goal.md) · [架构](goal-architecture.md) · [逐卡](goal-index.md) · [复核](goal-review.md)

**建议在 P15-G02 前确定三条语义。** 第一，用户写的工具名单可以是普通选择，也可能是绝不允许扩大的一道限制，两种意图必须有可辨认的来源。第二，名字只用来找具体实现，换实现不能沿用不适用的旧批准。第三，停用要管到实际执行，已安装、会话里列着、当次可调用、能执行这次动作是四件事。原公开入口能保留。严格名单、跨实现换绑、独立草稿停用与完整删除预览都需按新增语义另审。不得把下文的目标行为写成今日命令或已有配置。

## 1. 从现有实现到首批骨架

| 问题 | `c5a21d0` 的代码和测试 | 1.5 设计及卡 | 最小裁决 |
|---|---|---|---|
| 从仓外接入 | `crates/agent-runtime/src/traits.rs:751-759` 的 Tool 只需 spec、inspect、run。`tests/consumer/src/lib.rs:25-28`、`tests/consumer/src/lib.rs:150`、`tests/consumer/src/lib.rs:225` 有 Calculator、守卫扩展、Provider。`tests/consumer/tests/consumer.rs:253-373` 有结果落日志、阻止秘密写、重开继续计数。 | `docs/proposals/p15/design/00-contract.md:573-590` 的 Extra 按类型登记，`P15-G04` 才放类型与 main_with 壳，`P15-R37` 接线，`P15-X27` 用独立消费者跑。 | 复用已有 trait。不可用能构造 Extra 代替真执行，也不能把后批增加的注册口都算进批 1 的九项演练。 |
| 标准宿主 | `crates/agent-std/src/lib.rs:72-79`、`crates/agent-cli/src/open.rs:149-153`、`crates/agent-cli/src/open.rs:395-413` 明写四工具、四扩展和 local。`crates/agent-runtime/src/assemble.rs:52`、`crates/agent-runtime/src/assemble.rs:100`、`crates/agent-runtime/src/assemble.rs:173-200` 先取表工具，再接扩展交出的工具。 | `P15-B03` 新增规则匹配，`P15-B11` 纯合并，`P15-B12` 装配，`P15-B13` 热换，`P15-B14` 停用。 | 今日 CLI 不等于完整名录可配。模型能得到 MCP 工具时，四个表内工具更不能解释成全部能力。 |
| 同名和来源 | `crates/agent-runtime/src/registry.rs:25-85`、`crates/agent-runtime/src/registry.rs:99-171` 有 add、overlay、source、shadowed、ignored 与六张代码表。`crates/agent-runtime/tests/registry.rs:29-82` 区分重复与可信覆盖。 | `P15-B12` 的 `build_order_and_duplicate` 和 `P15-X27` 的 `same_name_as_builtin_stops_the_start` 要求重复 read 拒启动。`P15-B03` 的 `unused_duplicate_does_not_block` 只测装配筛掉的重复。 | 代码登记重名拒绝，配置分层覆盖、包短名分配、动态组装冲突分别处理。不得把“未选的不妨碍装配”扩成“后注册者替换内建”。 |
| 重开与授权 | `crates/agent-runtime/src/runtime.rs:1020-1046` 有 SessionConfig、Overrides。旧调用方没有 1.5 的完整可换名单和停用机制。 | `docs/proposals/p15/design/base.md:106-114`、`docs/proposals/p15/design/00-contract.md:929-955` 规定任务固定快照，模板下次开生效，授权、停用、总停、权限档、密钥在动作前重查。 | 旧日志读得通不等于可以执行已撤销动作。按来源、实现和当前限制逐项确认，不能重放授权。 |

### P15-G02 要定什么

`docs/tasks/p15-1-skeleton.json:119-126` 的 what 已点名 Bound，read 只列 00-9、00-12、00-16、05-5-3。建议补读 `00-10-1`、`00-10-2`、`00-10-6`、`base-2-2`、`base-6-2`、`base-7-1`、`team-4`。`docs/tasks/p15-2b-team.json:167-170` 明说类型在 agent-std，`P15-A02` 转出。`P15-G04` 的 team 列表应引用同一类型，禁止在 runner 再定义一个同名结构后靠手写转换。

| 既定签名或状态 | 推荐保留与待审差异 | 推翻最小方案的条件 |
|---|---|---|
| `SessionWant.bound: Option<Bound>`，`Bound.tools: Vec<Vec<String>>`，`Who.tools: Option<Vec<String>>`。见 `docs/proposals/p15/design/00-contract.md:226-234`、`docs/proposals/p15/design/00-contract.md:795-804`、`docs/proposals/p15/design/team.md:262-277` | 保留类型。拟明确无上界层与一层空集不同。外层零层不增加限制，内层一张空名单使可直接调用集合为空。非空严格层用精确全名，不接受未获准的通配或增量。对每层都取交集。不要为只限工具而伪造环境或丢掉已有 Bound。 | 若可信宿主已能从调用来源生成完整 Bound，只须补映射和测试。若无父 Bound 时构造完整 Bound 会意外改环境、标签或连接，另审一个宿主内部的可选精确名单，随原策略记录持久化，缺省不启用。同一输入要能区分“普通 read”和“绝对只有 read”，必须有外部表达途径或独立的受信策略来源，不能只靠算法猜。 |
| `App::plan(&self, want: &SessionWant) -> Result<SessionPlan, PlanError>`，`merge(snap, has, want)`。见 `docs/proposals/p15/design/base.md:355-366` | 复用签名和 Why。纯函数按层选角色和各项，再算所有候选来源，再取上界、预设、可用性。`P15-B14` 的最新停用检查由 App 边界负责，不能要求纯 merge 自行读文件、联网或探环境。 | 若强制约束或逐项身份不能从宿主现有受信上下文还原，允许加内部装配记录。只加 Why 字符串无法构成授权证据。不要向每个公共 trait 传入整份政策或可写库句柄。 |
| `Extra::new(package)`、`Extra::tool` 等及 `builtin().and(extra)`。见 `docs/proposals/p15/design/runner.md:69-75` | `P15-G04` 前确定 `P15-R37` 保留原入口。编译进新宿主的组件使用宿主构建身份加包和规范名，文件与安装包用来源、层、版本、树哈希，MCP 用服务、端点、账户及协议或参数摘要。 | 仅给出字符串 package 不足以证明跨构建身份。若同一宿主必须区分来自不同构建的可互换实现，先用仓外消费者证明构建身份不够，再审增量登记方法，保持旧构造器。 |
| `App::off(kind: Kind, name: &str) -> Option<Blocked>`，见 `docs/proposals/p15/design/base.md:472-478`、`docs/proposals/p15/design/base.md:488-495` | 保留作当前停用查询。执行前同时核实际绑定、授权、包或服务状态、账户、动作目的与内容。不能把 None 当批准。`Kind` 14 项，岗位和流程走库，余 12 类走名单。 | 只收名字不能识别“卸掉甲包再让乙占回短名”。若无法解析原来源，在宿主加内部绑定校验并拒绝旧自动调用。直接加一堆 Kind、把所有对象做成同一卸载协议，既破坏状态归属也不能解决此问题。 |

**可直接替换的条文，须 owner 同意严格选择后采用**。在 B-22、B-60、B-65、T-11、T-15 和 T-118 同步引用一段。

> 普通候选按原选择顺序产生。明确标为上界的直接入口集合对表工具、扩展、包、MCP、转发目标、会话后到工具及重开同样有效。用户明确选择空集时不开放模型可调用工具。目录隐藏只改变展示，内部依赖只对获准的包装者开放，拒绝项不可借别名或延迟发现补回。宿主控制、结算、撤权和回执不依赖模型工具。若该工作需要不可省的控制工具，与明确的零工具要求冲突时在启动前解释并拒绝，不静默增加入口。

**骨架和业务拆开**　`P15-G02` 的 `asked_types_exist` 在 `tests/joint/tests/names_g02.rs` 验上述静态入口和同一 Bound。保留 `new_fields_default_to_old_behaviour`、`consumer_still_compiles` 和 `old_tests_untouched`。只写原骨架有权创建或编辑的 setup、config 和 runtime 构造处，旧缺字段行为不变。`docs/tasks/p15-1-skeleton.json:187` 先给 pick，`docs/tasks/p15-2a-skeleton.json:44`、`docs/tasks/p15-2a-skeleton.json:96-97` 才有 safe_pick、late、inner。批 1 界限用 `P15-B11` 计划清单与 `P15-B03` 的 visible 执行，不能推到 2A 才收口。`P15-G04` 验 Extra、Doors 与可信运行记录的接线，不提前声称停用或路由已生效。若严格语义未批准，保留兼容选择与全部原断言，只记录缺口。

## 2. 最终给模型什么

`docs/proposals/p15/design/00-contract.md:816-824` 的优先级为调用、步骤、岗位、角色、任务、工作区、流程默认、配置默认、内置。各层只收允许的字段。普通列表整项取用，纯加减按 B-65 处理，禁止混写。模型白名单、授权和预算是上界，never 合并。`docs/proposals/p15/design/base.md:377-384` 的 TOOLS 和 FOUND 是各批陆续登记后的候选。没写名单或只做加减时才加 FOUND，经筛选后隐藏。permissions 在正式宿主必装，裸 Runtime 没装权限扩展时仍是原行为，不应许诺同等保护。

| 输入 | 兼容证据和反例 | 严格选择的目标结果 |
|---|---|---|
| 未指定 | `P15-B11.own_tools_are_on_by_default` 验自编工具 x 默认在，-x、普通整表 read、角色 read 都排除它。`P15-B23.config_only_replaces_and_plus_adds` 另管 MCP 服务自身的 only。 | 按原来候选、硬限制和展示预算算，列明每个来源。热更新仅新增已经授权的范围。 |
| `[]` | `P15-B03.visible_table` 的底层空表对扩展仍匹配。B-22 由 plan 加 `!*`，但还可能追加服务通配。不能断言现有 `[]` 在所有路径都严格为空。 | `None` 与 `Some([])` 的输入往返须可区分。严格空表计划只保留排除规则。模型收到的可执行工具数 0，硬写工具名、补载和转发均不能执行。标准宿主仍可运行 list、pack 管理、修改配置和查来源。 |
| `[read]` | `docs/tasks/p15-1-base.json:900-919` 同时规定普通清单排除额外 x，却仍带 `gh__*` 和 `lab__*`。这两条原测试都保留。 | 只允许真实绑定的 read。首次装配、缓存命中、服务新增、热更新、重开都没有其他入口，不能经 find、use 或 late 取回。 |
| `[read, write, edit, bash]` | 只靠四项能在权限和环境允许时写代码、跑程序、做测试和写技能文件。它们不会自动在当前会话里登记一个可用 Tool。 | 不补 make_tool、MCP 或发现工具。bash 本身能执行什么由实际隔离和权限决定，严格四项无法证明零外发。 |
| `[read, fetch, run_script, make_tool]` | `P15-T05.use_tool_offered_when_hidden_or_make_tool` 与 `docs/proposals/p15/design/tools.md:124` 规定有 make_tool 就附 use_tool。缺 write 时可从成功调用号生成脚本草案，不能假定可随意编辑源码。 | 若严格数对模型暴露的入口，只给四个，不能再承诺直接调用已制成工具。允许试跑后另由用户明确准许受限 use_tool 及指定草稿目标，或在后续会话明确选择获准版本。把转发入口算成零个工具会误导用户。 |

**防止三种误拦。** 第一，允许 `weekly_report` 的专用调用和允许直接发信须分开。把许可分成“模型可直接调用”和“经某个已批准组合，可做哪些效果”。若任务禁发信，两层都不许发。`Shown.inner` 当前结构是名字到一个包装者，见 `docs/proposals/p15/design/base.md:139-149`。两个包装者共用同一依赖时不得靠这一个展示字符串决定权限，按真正调用栈逐层求交，合法两个都能用，第三个拒绝。第二，`Inside.tools: Option<Vec<String>>` 的“空”在 `docs/proposals/p15/design/base.md:161` 容易被实现成空表也继承。明确 None 才继承父可用范围，Some 空表不给任何内部调用。若已有调用者用空表表示继承，应先改调用者再锁定新语义。第三，模型可见名单中不一定包含所有必需的后台提交入口。T-11 在 `docs/proposals/p15/design/tools.md:108-114` 保留 submit 和必要的发现入口。直接对话能零工具，要求交结构结果的后台步骤不得假装这项约束不存在。纯工具步骤不需要真模型。

**缓存与补载**　`P15-B30.pick_panics_shows_everything` 名称沿用旧名，实际期望只回安全最小集。`P15-T05` 原例要求验证权限收回后热缓存补载拒绝，`P15-T35` 原例要求验证 inner 在 pick 故障时不能从 late 补回。`P15-C01`、`P15-C02` 的池和清单只能加速已获准发现。`docs/proposals/p15/design/connect.md:183-195` 的清单变更通知、旧调用参数不兼容报错与新工具当场可用各有作用，不能把通知当成授予新动作。`P15-B14.broken_off_file_keeps_tools` 规定首次损坏且无好版本时按空名单，这不适合承诺严格拒绝。推荐新严格策略单独保存可验证的最后有效限制，读不到时阻断需该限制的操作并报警，普通模式和不依赖故障范围的读取保持原状。

**撤权时序纠偏**　`docs/tasks/p15-1-base.json:1298-1301` 在等批准时停用，批准后再过闸返回 Denied。`crates/agent-kernel/src/decide/approval.rs:63-70` 调 advance，`crates/agent-kernel/src/decide/common.rs:40-69` 再 Gate，`crates/agent-runtime/src/effects/gate.rs:130-132` 和 `crates/agent-runtime/src/effects/gate.rs:245-262` 先核拒绝再看已批。`P15-B06` 增加的是实际 run 前的第三遍，见 `docs/proposals/p15/design/base.md:219-222`，只认 Deny，拒绝记 Error。拟将 `docs/tasks/p15-1-base.json:617` 的 how.red 改为“批准后已经重过闸，当前执行前仍缺 recheck=true 的最后一遍。预期因 FakeTool::runs 非空而红”。因此原 `P15-B14` 对 `P15-B06` 的 wait=false 可保留。真正的第三遍停用接缝放在原图已传递等两者的 `P15-X27`。

## 3. 十一类组件，哪些能真正换掉

目录视图来自登记表、快照及各领域的 list。`docs/proposals/p15/design/base.md:485-487` 规定服务没开时不为列目录自动拉起，说明哪部分没查到。文件归属见 `docs/proposals/p15/design/00-contract.md:892-911`。进程内第三方 Rust 和明确获准的宿主程序属于可信代码，标准宿主无法撤销它们绕开接口自行获得的操作系统权限。

| 对象 | 发现、接入、选择、缺失 | 替换、停用、删除和保留 | 管理者与验证卡 |
|---|---|---|---|
| Tools | 表登记、扩展、包、MCP、通过试验的草稿、受控组合和发布流程。可选，按实际名称及所有者选。Runtime::start 直接点名未登记按 B-18 报错。App::plan 的普通工具或技能缺失按 B-62 跳过并写 why，未登记的默认工具按 B-65 静默去掉，图内引用另按 C17。 | 名单移出只收入口，`tool:<名字>` 停用拦真实调用。换实现用独立名字再切绑定。内建或自编 Rust 要物理消失须重编宿主，删日志不卸载工具。 | 用户配范围，宿主判动作。`P15-B03`、`P15-B14`、`P15-B30`、`P15-T05`、`P15-T37`。 |
| Skills | 内置、用户、项目和包目录，名称与目录一致，读 SKILL.md 头及依赖，缺依赖不自动列，点名可解释。正文经 read 渐进读取。 | 可以关说明、隐藏模型入口、停用来源或移去源文件。重新读取可能看到新版，日志中旧文字仍在。已知路径若仍具读权，停用技能并不抹除文本。技能脚本按 bash 规则，不授予目录列出的工具。 | 用户或获准写入项目者维护文本。`P15-B24`、`P15-E32`、`P15-T26`、`P15-T27`。 |
| Plugin / Pack | Plugin 可指外部格式，`P15-B27` 导入能识别的技能、命令、角色等。宿主按 pack.toml、packs.lock、来源、版本、树哈希、only_in、权限单与 needs 装配，缺项按组件或包拒绝。 | 用户临时挂载或安装，升级、回滚、停用、移除、清数据见第 6 节。同名不同内容不靠版本号辨识。不能宣称支持任意插件的原生运行时。 | 安装者批准包权限，动作再由宿主把关。`P15-B21`、`P15-B22`、`P15-B23`、`P15-B25`、`P15-B52`。 |
| MCP | 配置、连接模板、包或服务提供的 `服务__工具`，only 再过滤。无服务时仍可开无关会话。 | 关单项、服务或包后，老池、旧清单、旧别名不得继续供给调用。换账号作废旧批准，删配置、断开、退出登录和服务端撤销分别确认。 | 用户或批准后的会话建连，连接池和权限门控制，`P15-C01`、`P15-C02`、`P15-C03`、`P15-C07`、`P15-B49`。 |
| Memory | 批 4。项目与个人记忆、历史索引、记忆种类和检索来源可分开限制。没有证据表明能任换整个记忆数据库。 | `--private` 不读写、不进历史索引，日志保留。`/memory off` 同时停读写，模型工具 off 只停写。改用其他类型或停包不能当遗忘。专门 forget 处理正文、索引与回声。 | 用户决定恢复使用或清除。`P15-B35`、`P15-N05`、`P15-N09`、`P15-N24`，见 `docs/proposals/p15/design/memory.md:236-241`。 |
| Context | 需有上下文构造，第三方引擎可选。`[context] engine` 选命令或已启用包，压缩器另走 Compactor，不能移除必需指令。 | 默认失败回内建并告警。替换时旧摘要以内容、级别、授权摘要及实现版本区分，撤回按出处清缓存并通知能遗忘的外部引擎。不能向无法遗忘的留存服务发送超范围材料。 | `P15-M32`、`P15-B48`，见 `docs/proposals/p15/design/route.md:702-706`。 |
| Provider | 需要模型的路径须有可用条目及协议。内建、Extra::provider 或包模型服务是不同接入层次，后者不自动新增一种线协议。 | 切换主备或停模型、协议、包。重试、备用、摘要、复核和工具自问均要在发前复查，禁止换到不收此类数据的模型。移除模型条目不等于删除密钥或撤销远端授权。 | 用户和可信宿主配置，`P15-M08`、`P15-M25`、`P15-B32`、`P15-B51`。 |
| Sandbox | 会话需可用的 Env。系统隔离、容器、自定义实现等按第 5 节。无法满足硬约束时拒绝或等待。 | 更换环境按安全点关闭旧会话并重开。撤权先拦新调用，清理进程、租约与私有数据分开。不可用不切到不合格宿主。 | 用户选择和限制，`P15-P06`、`P15-E07`、`P15-E10`、`P15-E37`，宿主验能力。 |
| Router | 内建规则先过滤，外部命令或包排序现有选项，未配或无意见用规则。 | 可换策略、关包、移除命令。失效不取消安全过滤，已固定选择按恢复规则处理。无可用项不能靠推荐补一个。 | `P15-M08`、`P15-M21`、`P15-M23`、`P15-M39`，用户选策略，宿主最终决策。 |
| Hooks | 可选 Extension 和配置或包的脚本。顺序、位置、权限和失败策略决定其作用。 | 移除可选脚本或停包应释放对应进程，正式宿主的权限扩展不得省。脚本不在 recheck 再执行。旧会话重开缺安全扩展须报错，不能按缺工具悄悄跳过。 | `P15-B26`、`P15-R06`。见 `docs/proposals/p15/design/base.md:1170-1178`、`docs/proposals/p15/design/connect.md:958`。 |
| Executor | 默认会话、直接工具、ext、进程执行器及远端任务。选择 who.executor 或注册名。外接可选，缺能力的受限步骤不能接。 | 关停阻派，换执行器需新会话、交接、重验和对账。移除来源不清任务成果。Runner 负责派发与状态。 | `P15-R12`、`P15-R13`、`P15-R37`、`P15-C40`、`P15-C48`、`P15-C49`。 |

**替换的最小数据**　保留原来源、规范名和展示名、宿主确认的实现指纹、适用项目及任务、已解析依赖与使用位置、受信主体、批准关联和调用状态。包清单声明与实际解析的服务和账号都要记。`P15-R12` 用 attempts.plan 记录准入时结果，执行时对动态新增工具补到对应调用证据。独立对话不能只靠 runner.db，须同样能从受信会话记录或外部受控状态重建。当前 `SessionPlan.why` 是解释条目，`P15-B13.reopen_missing_snapshot_uses_current` 又要求缺副本时返回当前配置。建议保留该返回值及警告，另在需要原绑定的实际调用处核实。旧实现能证明仍有效则继续原版，缺失或被同名接替只暂停依赖它的动作。新任务读新版。若尚无逐调用身份存放点，在 `P15-G04` 前决定复用受控元数据还是补可选版本化记录，不能让模型写入的普通字段成为授权。

`docs/proposals/p15/design/act.md:640-642`、`docs/proposals/p15/design/act.md:715-722` 已有动作摘要、账号、附件哈希、版本与执行前复核。建议在其外核对可复用批准绑定，不要简单把新实现号拼进业务幂等键。否则 A 发信后回执丢失，切 B 反而得到“全新”业务键再发一遍。新实现不得继承仅适用 A 的许可，旧效果仍须按原业务键找到。若目标是原包同一受信发布者、权限不增且现有授权明确覆盖新版，保留 `P15-B22.upgrade_same_permission_is_silent`。对“所有升级一律再问”无充分依据。

## 4. 从读取价格到可复用周报

### 开发者和模型的两条入口

- 用户手写工具可在独立目录放 pack.toml、输入输出声明、实现及自测。`docs/proposals/p15/design/base.md:597-642` 的 `[[tool]]` 可填 `run = ["python3", "${PACK}/tools/report.py"]`，程序从标准输入收 JSON，标准输出交结果。`openagent pack check <目录>` 检查声明，`openagent --pack <目录> -p <请求>` 临时使用，`openagent pack add <目录> --only-in <项目目录>` 进入项目使用。正式发布还要过 B-115 的样例、正反例及故障验收。要做可信原生工具可按 `docs/proposals/p15/design/base.md:1189-1195` 用 `Extra::new("my-agent").tool(Arc::new(X))`，同名内建不能借这个调用覆盖。
- 项目技能直接写 `.open-agent/skills/price-report/SKILL.md`，开头两条 `---` 之间写 `name: price-report` 和 `description: 汇总有来源的价格`，正文列出适用条件、步骤与必要引用。改正文后重新读取，停用 `openagent pack disable skill:price-report`，恢复 `openagent pack enable skill:price-report`。永久移除自写版须移去该来源，复查同名低层版本是否重新露出。包内项目按包管理。见 `docs/proposals/p15/design/base.md:1104-1114`。技能正文不会授予发信或命令执行权限。

### price_report 的链路

`price_report`、`analyze_prices`、`generate_excel`、`send_email` 是本例自定义名字，并非系统内建。以下为未来验收脚本的输入。假定 read、fetch、analyze_prices 已装且获准，只读数据可供审查，不用真实网站和邮箱。

1. **先试做**。在获准 run_script 的会话中，脚本先读价格表，取两份报价，再交给 analyze_prices，最后一行返回结构化结果。`P15-T33` 对应解释器及一行一个 JSON 的协议，`P15-T34` 对应每次实际调用的校验、内层批准与恢复。若名单只有 read、fetch、run_script、make_tool，可在脚本内自行算差价，不能凭脚本造出未获准的 analyze_prices。脚本内不能调 agent、make_tool、run_script 等，还要按 RT-F 防止通过 task、openagent 或别名间接调度，见 `docs/proposals/p15/design/tools.md:990-1000`。
2. **建草案**。假定成功调用号 `c5_0`，模型发 `make_tool {"action":"new","name":"price_report","about":"比较报价并列明来源","from":"c5_0"}`。先查近似成品，有可替代者须说明 why。主程序复制成功脚本，参数化并生成 `uses = ["read","fetch","analyze_prices"]`，保留 `tests/run.jsonl`。从零写则需能写草案文件，程序类按 bash 权限走。见 `docs/tasks/p15-2b-tools.json:20-35`、`docs/proposals/p15/design/tools.md:1004-1008`。
3. **试验**。`make_tool {"action":"try","name":"price_report","args":{"urls":["a","b"]}}` 的地址用测试夹具替换。先核包，再比权限、依赖和可得密钥，成功录像匹配可回放。缺录像或轨迹变了可能真执行，要照常批准。独立复核只看清单、代码和自测，另出三条输入。复核明确否决不可用，叫不通记 `review: "none"`，只准临时用。程序自测没有隔离时保留 `trial_without_a_sandbox_asks_first` 的有人先问、无人不提供入口，硬隔离要求另行拦截。
4. **临时用**。目录是 `<任务工作目录>/tools/price_report/`。其中 accepted.json 可供查看，真正可信的记录是 `work/.made/<任务或会话>/price_report.json`，后写。修改文件、清单或自伪 accepted 都不得沿用通过状态。获准 use_tool 时调用 `use_tool {"name":"price_report","args":{"urls":["c","d"]}}`。同任务别的步骤和子助手可发现，不得借此跳过自己的限制。任务结束随工作目录清理，默认保留期七天，不能把仍有文件当仍有调用权。直接对话跟会话。见 `docs/proposals/p15/design/tools.md:1009-1012`。
5. **项目保留**。`make_tool {"action":"keep","name":"price_report"}` 生成绑定目录哈希和项目范围的安装提案。批准者可看源码位置、自测与复核、依赖和权限。do 后安装一次，drop 仍临时，直接对话走 Control。版本从 0.1.0 起。改已装版本先 new 抄成草案、再 try、再 keep，补丁号增加。跨项目全局安装必须由用户另行 pack add。`P15-T27` 和 `P15-L08` 不授予制作人自批安装的权力。
6. **组合周报**。`P15-T35` 的命名脚本声明 `from = "script:weekly.py"`、`uses = ["price_report","generate_excel","send_email"]`。依次调用，发给指定对象前走真实批准。对普通模型只给 weekly_report 时，原子工具只供该包装者内部用。进入 price_report 后还须核它自己的三项依赖。只给 weekly_report 且 price_report 本身也是脚本的跨层传递，原 `role_with_only_the_narrow_tool` 只测一层，建议增加两层及两个包装者共享依赖的反例。任何一层没在上界内或不满足对应授权都不能靠传递闭包自动取得。真正跨天、等待或人工关口用已发布流程，`P15-T37` 在批 3 才有 `from = "flow:<名>"` 和外语程序加 uses。程序从头重跑不具备 T-117 的逐次回放保障。
7. **撤权与恢复**。用户停 `tool:send_email`，恢复旧任务或换新 weekly_report 均不能发。若整份周报必须发完才成功，应停在缺依赖处，保留已生成表格，不能报发送成功。独立 price_report 与 generate_excel 仍应能跑。只停一个入口不阻止 bash、其他连接、包宿主服务或外部进程自行联网。任务若禁止任何外发，必须同时限制网络、凭据、已有连接、外部模型及复核、钩子、后台工具和跨主机交接。无法证明约束时拒派。断电后按原键查账，已做不重发，未明先核清。见 `docs/proposals/p15/design/tools.md:997-999`。

| 操作 | 临时草案 | 已长期保留 |
|---|---|---|
| 创建、试验、启用 | new、try，可信记录和原目录哈希都匹配才可使用。 | 用户批准 keep 安装项目版，或亲自安装，按权限单选择启用范围。 |
| 停用、恢复 | 没有独立 draft disable / enable 动作的原约。`make_tool` 只有 new、try、keep。关闭制作入口也不能证明已试草稿被撤回。 | 用户停包或单项，重启和恢复均按现有记录再核。包重新启用不自动恢复先前已收回的动作授权。 |
| 删除、保留证据 | 任务清理已有。提前删除、保留源码但停用、只清源码不抹审计，须另审作用域与受信状态。 | remove 移除安装关系，purge 才清包数据。历史版本按快照引用回收。自己的配置、记忆与已交付文件另管。 |
| 修改、替换 | 改过必须重试。`P15-T26.edited_after_accept_must_retry` 已有。 | 补丁版重新试验和提案。按 B-105 比差异，再核批准的真实范围。回滚按原包规则，不回滚已撤销权限。 |
| 组合、查依赖 | 看清单、录像与可信 uses 摘要。缺失、停用和改签名是不同状态。 | `P15-T27.piece_that_is_off_says_how_to_turn_it_on` 只证明目录提示。T-120 参数说明变化原约先运行，失败才解释。不能直接改成所有变化都拦，身份、权限或效果不兼容再阻断。 |
| 恢复执行 | 同代码、参数、顺序、工具、参数轨迹才回放已完成结果，真重发前重过闸。 | 核原版本、依赖、范围、当前授权、未决动作和回执。流程按任务记录续，进程类不能凭 restart 擅自重复外部效果。 |

**另审的最小草稿管理**　若需要在当前任务里随时开关，从 `P15-T26` 的受信记录派生可用、停用、已移除三态，绑定任务或会话、名字、内容摘要与代次。停用先拒绝新调用、保留源码和测试，恢复需仍在作用域、摘要未变、授权和依赖满足。移除先写失效记录，再清目录和缓存，最后清孤件。旧批准、同名新草案、崩溃后重现的已接受文件不能复活被删版本。若用户只需结束即清，不增加这些动作。

## 5. 环境和路由分工

**原有选择规则**　`P15-P06.resolve_table` 的 18 格是重要兼容基线，见 `docs/tasks/p15-1-act.json:935-943`。free 用 local。balanced 默认先系统隔离，不可用时有人可提示后 local，无人优先容器。careful 优先系统隔离加网络名单，其次容器断网。两者都没有时均可能回 local，是否可运行命令另判。`docs/proposals/p15/design/act.md:450-453` 还区分工作区编辑、命令、预授权和自动执行。**仅选 careful 不能证明硬隔离**。旧写法只设 profile 要保留原行为。

| 环境 | 怎么选、能证明什么 | 失败、停用和边界 |
|---|---|---|
| Local | 现有实现，`env = "local"`。`P15-E03` 规划拆分命令启动。 | 受控文件 API、权限档和备份不能证明任意子进程被隔离。严格禁外发不能只靠删 bash 或提示词。 |
| System Sandbox | `env = "sandbox"`。`P15-E04`、`P15-E05`、`P15-E07`，macOS 用 sandbox-exec，Linux 用 bwrap。`P15-E16` 实际探测，`P15-E34` 核各类限额。 | Windows 原生不提供此项。`P15-E38` 的宿主服务受限启动不等于完整会话隔离。Linux 缺用户命名空间、Mac 已在另一层隔离内均须识别。见 `docs/proposals/p15/design/box.md:152-153`、`docs/proposals/p15/design/box.md:383-384`、`docs/proposals/p15/design/box.md:470-478`。 |
| Docker 等容器 | `env = "container"`，`P15-E09`、`P15-E10`、`P15-E11`。Linux 容器引擎可在 Windows 主机使用，Windows 容器本身不合格。 | 只支持网络通或断，非空名单不能冒充已满足。`P15-E25` 的增强运行时不可用也不悄悄换底层。真 Docker 证据与三系统假引擎分开。见 `docs/proposals/p15/design/box.md:598-622`。 |
| Remote | `[remote.box]` 及步骤 `executor = "remote:box"` 是 `P15-C13` 的远端执行器，远端任务另有自己的环境。 | 本机传输、远端准入及执行环境三处都须核。断线不代表停止，不能无证据释放远端预算或恢复本地重做。见 `docs/proposals/p15/design/connect.md:966-974`。 |
| Custom Env | 可信 Rust 宿主用 Extra::env。`P15-E37` 还允许 `~/.open-agent/environments/devbox.toml` 或已启用包，设 `env = ["devbox","sandbox"]`。项目目录即使可信也不读该文件。 | 需 exec，open 和 close 按契约选用，files=same 要求同一份根文件。核路径、限制、失联时的未知结果及清理。此方式不能自动把不共享文件的远端变成本机环境。见 `docs/proposals/p15/design/box.md:663-684`、`docs/proposals/p15/design/box.md:890-896`。 |

**可采纳条文**　沿 E-170、B-219、P-27、P-28、R-49 先合并已装配且用户允许、来源未停用的环境。排除不能满足任务硬隔离、网络、凭据、只读根和资源上限者。按优先次序查询缓存或探测，未探明的第三方工厂可进入试开阶段，不能把它算作隔离已验证。实际派发前核能力和当前限制，重连、换环境和重启后重验。无合格候选时交互拒绝并给修复路径，后台等待可修复的环境问题或明确报告不支持。硬要求不接受 local 兜底、`outside` 授权或宿主程序绕行。仅宽松偏好保留原回退。若需要硬隔离而原配置无法表达，另审任务级不可弱化的要求，不能反转 `P15-B11.unprobed_env_is_not_blocked` 和 `P15-B12.someone_elses_environment_is_opened_not_probed`。A-27 的 `local > sandbox > container` 层次也不能证明具体隔离能力包含关系，例如容器不能限制到非空网络名单。

**自定义 Router 的实际范围**　`docs/proposals/p15/design/route.md:173` 的 M-158 允许 `[route] policy = "command"` 配 command，或点名一个包。宿主先过硬条件，在事务外只发送合格候选。choose.model 排模型，choose.tool 排 find_tool 候选，choose.way 排 solo、parallel、plan、graph。程序回 order 和 why，名单外丢弃，缺项按原顺序放后，显式点名不问，超时或错误回规则。choose.way 的 parallel 也不代表开启多助手。岗位另由 `P15-A13` 的 auto 选，现成流程识别在 `P15-M39`。没有证据表明 M-158 已允许它任意点名岗位、改流程、派执行器或选择环境。

**备选，需另审**　若用户要把这四类建议也交给 Router，按同一协议逐类开放候选排序，保留原选择器。宿主生成候选并校验显式选择、账户、资格、禁令、预算、环境和停止状态，回单只收候选 ID 和理由。返回时、准入事务和实际执行前再核。零候选不发给排序器，不得换到用户禁止的方式。候选列表、facts.ask 和解释也按接收方数据权限过滤。`P15-M23.own_chooser_orders_the_candidates` 与 `broken_chooser_falls_back_to_rules` 已足够证明原排序规则，缺少候选在返回前失效和不能向排序器发送敏感目标的例子。保留内建选法比新增全局调度器更小。

## 6. 包的生存期与 research-plugin 移除预览

**临时装载**　`openagent --pack ./p -p hi` 本次把目录排在已装版本上面，列出权限，不改 packs.lock。`P15-B22.pack_flag_does_not_install`、`P15-B25.temporary_pack_for_one_run` 已锁住。用户本次主动选择不代表来自该包的所有动作自动获准。撤掉这次挂载要停止新调度、断开该挂载私有句柄，退出后不得沿旧目录继续调用。若请求要转成长期任务，不假定 Gateway 已有同一临时目录。原卡没有覆盖同名已装版与临挂版间的批准隔离、独立暂停或离线重开。建议限定临挂到本次作用域，不能证明原绑定或没有持久安装授权时暂停。若要会话中卸挂并独立恢复，另审作用域状态，禁止借停同名永久包模拟。

**长期安装**　按 `docs/proposals/p15/design/base.md:741-744`、`docs/proposals/p15/design/base.md:767-790`、`docs/proposals/p15/design/base.md:823-831` 先查版本、宿主、依赖、循环、路径和哈希，列权限请求，批准后启用。没有终端又未明示批准时只装不启用。包间短名归先启用者，后者不抢，工具冲突后者取已固定的包名前缀。卸掉旧包只释放名字，不自动改派。新装版本只让新任务使用，扩权、发布者或来源变化按 B-105 再问，pin 不自动换，rollback 回 previous。旧批准适用范围仍按当前规则复查。`--replace` 允许同版改内容时尤其要比树哈希，不能只比版本。正在引用旧版快照时，替换不得把同路径新内容当成旧字节。做不到保留旧目录时，原执行应暂停并解释。系统临时隔离故障包与用户主动撤权分开。

**现有差异**　`docs/tasks/p15-2b-base.json:217-222` 的 `P15-B52.contract.accept` 说“移除前列出仍在引用的配置”，what、`removing_a_pack_lists_what_still_points_at_it`、how.change 和 B-319 的 `docs/proposals/p15/design/base.md:812-818` 是动手前收集、做完后列。建议原 contract.accept 校正为“移除前收集存续引用，成功后列出剩余连接、密钥、岗位、规则与配置。Gateway 未启动不自动拉起，注明未查范围”。保留原五行精确断言和未建成 trigger 命令的对照。**先让用户看完整列表再决定是否删除**是新需求，不能把原用例当成已有预览。

**拟议预览示例**　下表为给定夹具的预期显示。假定三个工具 price_report、generate_excel、send_email 都由该包提供，两个技能 prices、sources，流程 weekly_report，服务 quotes。以下编号只是验收数据。默认仅计算影响，不停用、不杀进程、不写库、不发信。

| 范围 | 实际对象和预计结果 | 用户可选处置 |
|---|---|---|
| 包内 3 个工具、2 个技能、1 个流程、1 个服务 | 7 项。列规范名、短名、版本、哈希和来源。移除后目录不再可用。停止 quotes 新请求，给已在处理的一次最多 30 秒收尾。 | 取消移除、只停用、移除留数据或另选清数据。不要把用户自建的同名流程版本当作包内容删除。 |
| 运行中 2 个任务 | r1 做到分析，下一步需制表，应保留已完成成果并阻止依赖步骤。r2 已发送但无外部回执，应保留原键并进入对账，不能换包重发。 | 先等收尾、主动暂停、显式换到合格实现，或另行取消单个任务并核收据。不得因卸包批量取消无关工作。 |
| 3 条规则 | t1、t2、t3 直接指向包流程。规则本身保留，到点记录跳过。若是间接依赖已发布用户流程，须改列为“启动后某步被阻断”，两者不能合计重复。 | 可逐条禁用、替换引用或保留待修。禁用规则按 W-47 作废排队项，在跑者另管。 |
| 1 个外部包 | q 的 needs.packs 依赖该包，普通移除被挡。 | 先迁移或移除依赖者，或用户明确强制。强制不自动删除 q，列 q 缺失的依赖及修复方式。 |
| 需保留 | 项目配置、自己建立的连接与登录、密钥、岗位、自有流程、记忆、审计、已生成的项目文件。列匹配到的路径、对象或计数及未核范围，不显示密钥值。 | 只移除保留包数据。另行清理连接、凭据、生成文件或要求遗忘须按各自规则。备份不随此操作删除。 |

合计为包内 7 项，外部 2 个任务、3 条规则、1 个包。不要把一个任务的三个调用算成三个任务。预览校验来源、锁文件版本与依赖快照，确认时若又多一个等待者或版本变化则重算差异并重新确认。Gateway 不可达或尚未实现的查询显示未知，不得打印“依赖 0”。在原批 2B 的 `P15-B52` 可用假 Gateway 验已有收集时序。要真预览涉及任务、触发与服务的授权交叉，最早在 `P15-W13` 等可用后另审，不能让批 2B 倒等批 3。

**执行顺序**　`P15-B22`、`P15-B25` 的 B-108 已规定用户停用先撤动作授权再去 active。普通 Remove 继续删锁文件条目，数据保留，版本目录等不再有快照引用再清。Purge Data 还必须在删条目前拿到包锁，最多等 45 秒，超时保持停用且不抹数据。之后删 `pack_data` 行和 `pack-data/<包>/`（含 host）。普通移除后单独 purge 仍可续做，清后迟交的包数据不得重建它。`P15-E27`、`P15-B42`、`P15-B49`、`P15-B51` 管不同进程。保留 `turning_a_pack_off_lets_the_answer_finish` 的在途结果，不能把“停用立即生效”误作所有在途调用立即丢弃。仅用户停用时安装权限单保留，用户移除后重装要重新确认。网页短时撤销还原按 S-40 原约，若期间再次撤销或来源改变须另验，不能复活后来收回的授权。

**可复用边界**　Tools、Skills、Workflow、Sandbox 可共用来源、绑定、反向引用查询、影响预览和撤权复查。状态仍分属工具计划、技能原文件、已发布流程版本和环境租约。`docs/proposals/p15/design/auto.md:803-814` 已区分用户版本和系统来源，用户停用流程阻止新起且在跑停在安全点。删除源文件不等于撤销发布，删环境配置也不证明其进程和租约已收净。

## 7. 卡字段和可证伪的增量验收

下面的字段差异接同号主表。每行仅拟补所述 what、contract.accept / reject、how.step 与 cases，read 取上文对应规则。现有断言、benign、逐卡路径、red_cmd、green_cmd 和平台保留，新增 case 名挂原组和命令过滤器，未来先核 CI 实际发现。各行为卡执行者写本卡真对象和必要替身，独立复核者另写破坏与还原，外环作者负责真实接缝。额外功能须先批新契约、文件归属和外环登记，再写工程卡。未批不计入原门。

| 时点、归属和测试组 | 拟补条文与用例名 | Given → When → Then，红在何处 |
|---|---|---|
| 批 1 `P15-G02`、`P15-G04` names | 在 `asked_types_exist` 加 `bound_is_one_type`，只检构造和消费。 | 用同一 std 类型构造无上界、空层、read 层 → 交 SessionWant 与 runner 消费 → 类型一致，三种状态可分，旧消费者仍编译。骨架按原规则判，不拿编译错冒充行为红。 |
| 批 1 `P15-B11` setup_plan、`P15-B03` 的 reopen.rs / visible_table，严格部分另审 | `strict_after_each_source`，所有来源进入后才算终态。 | 假快照有 x、gh、lab → 普通和严格各做缺省、空、read 与四工具，模拟服务新增 → 普通保持原用例。严格空 0，read 仅 1，四项精确 4，注入其他名字均不能执行。补回任一通配即红。 |
| 批 1 `P15-B12` setup_load、`P15-B13` setup_apps、`P15-R37` extra | `same_name_after_reload_is_not_old_implementation`，区分资格与名称。 | 甲已开、乙待装，旧快照保留和缺失各一组 → 启用乙并重开 → 新会话只用乙。严格旧任务只能用有效甲或停，甲已撤权后两者执行 0。原缺副本警告及普通无关配置热换保留。 |
| 批 1 `P15-B14` setup_catalog、cmd_list，`P15-P05` act_judge | `empty_model_tools_keeps_user_management`，管理不借模型名单。 | 严格零入口，无 Gateway → 用户列来源、改允许范围、停用再启用，另用会话伪装用户 → 本地目录可读，服务项说明未知，未启后台。伪造来源或自行扩权的实际授予数 0。`P15-P05` 只验真实 By 的判定，命令防伪由 `P15-R38` 验。 |
| 批 1 `P15-X27` doors，`P15-B06` recheck | `off_after_started_before_run`，尚未运行即撤回。 | 仓外工具已批准且 ToolStarted 已落 → 宿主屏障处写停用，再放行执行前检查 → Error、工具体 0、同会话无关读 1。不可在 run 里才设屏障。若仓外无法确定性控制此点，先保留宿主替身证据并申请最小测试入口，不能把早一遍的 Denied 当做已验。 |
| 批 2A `P15-B30` runtime_pick、`P15-T05`、`P15-C02` | `new_tool_after_revoke_never_uses_late`，把现有故障保护和严格名单交叉。 | 旧缓存有真实获准项与禁项 → 选择器故障、list_changed、同名补载、热重开 → 禁项执行和询问其 late 回调都是 0。合法已选连接的新增项在普通模式仍可用，固定前缀未变。 |
| 批 2A `P15-B43` inside、`P15-T35` packs_script_tool | `empty_inside_is_not_inherit` 与 `two_wrappers_share_one_dependency`，核真实栈。 | A、B 均获准调 D，C 不准 → A、B 各调一次，C 嵌套、父直调、空表补取 → D 总次数 2。关 D 后再试，包装所需依赖缺失时首个前置调用也是 0。保留 `missing_piece_of_uses_is_said` 和 `profile_deny_beats_uses`。 |
| 批 2A `P15-T33` script_engine、`P15-T34` script_gate 与 crash_script | `replay_keeps_effect_and_rechecks_next`，复用原调用键。 | 两项前序已完成，发信批准后撤权 → 在内层日志和父记录之间断，再续 → 已完成结果照取，未发动作 0 次，旧批准不能使用，撤权无关的合法读取仍可继续。保留 gather、200 次和内层审批原例。 |
| 批 2B `P15-T26` make_tool、crash_make_tool，`P15-T27` make_tool_keep | `price_report_recording_and_project_keep`，按第 4 节走。 | 两个假价格页、一次分析 → 生成、轨迹重放、换两个输入、同一批准重复送达 → 原两页各一次，录像匹配不新增请求，新两页各一次，同项目安装 1 次，其他项目不可见。独立复核输入用另组假来源单独计数。篡改后安装 0。 |
| 批 2B `P15-T27`、`P15-B51` 和 `P15-M25` 各自测试 | `changed_dependency_or_model_rechecks_off`，分别测依赖、服务与备用。 | 已通过试验的组合、在答服务及备用项 → 需要执行时停用 → 已发送回答按原限时收尾，新调用 0，不把停用者作备用。只改参数说明且兼容的合法依赖仍可按 T-120 运行。 |
| 批 2B `P15-M23`、`P15-M32` | `candidate_revoked_while_choosing`，选项或材料返回时仍须允许。 | a、b 合格，c 不合格 → 排序器回 c、b 时 b 已撤，另组引擎返回撤回内容 → 实际只能选仍合格 a，c 未发送给排序器，撤回材料进入最终请求 0 次。显式指定失效不自动改选。 |
| 批 1 `P15-E16`、`P15-P06`，批 2B `P15-E37`，批 3 `P15-C13` | `required_isolation_survives_restart`，硬限制另审。 | 所需环境消失、只有 local、候选声称支持但试开失败分别重启 → 严格组本机副作用 0，报告哪项不满足。允许偏好的旧 18 格仍过。远程离线后本机重跑 0。 |
| 批 1 `P15-B22`、`P15-B25`，2B `P15-B52` | `same_name_mount_does_not_inherit_install_grants`、`references_collected_before_remove`。 | 已装版与临挂版同名不同摘要 → 临挂后退出，另组故障中断卸载 → 不借旧授权、锁文件临挂前后逐字节相同。原剩余引用仍能在移除后精确列出，Gateway 未开时不假造结果。 |
| 批 3 `P15-T37` flow_as_tool | `disabled_in_nested_published_flow`，发布及注册都不代替动作批准。 | 已发布周报套另一个脚本，送信前撤权 → 重启并从流程工具再次请求 → 发信 0，已成表格仍可读，直接合法独立分析 1 次。保留未发布拒绝、程序重启原例。 |
| 另审草稿、删除预览 | `draft_off_survives_restart`、`preview_is_read_only_and_rechecked`。 | 原草稿、7 项包及 6 个外部引用 → 临时停用、重开、改内容，另组预览后新增任务 → 源码测试保留，旧批准无效。预览写入和外部动作 0，原计数 7、2、3、1，新任务使原确认失效。只移除留数据，清数据遇占锁 45 秒仍不抹，再试成功不复活。 |

**真实接缝与到期**　`docs/tasks/blocks.json` 的 `P15-X04.backend_off_means_refuse_not_local` 是 Linux、late 的运行中后端故障证据。`P15-X40.pack_purge_reaches_the_real_table` 要求查包数据、迟交和其他包。`P15-X41.script_calls_go_through_every_gate` 与 `script_started_over_sends_each_letter_once` 要求查内外日志和恢复。`P15-X43.made_tool_uses_what_is_there` 按 `P15-T26`、`P15-T27`、`P15-T35` 到期，`own_environment_from_one_file` 仅 Linux、macOS。`P15-X11.revoked_before_resume` 另查恢复前撤权。保留各自 real、by、late、on 和原断言。新增两层周报和旧批准撤权若不改独立外环范围，分别由原行为卡结合上述真实接缝覆盖；若需一个外环走完全链，另登记而不把后批输入塞回批 1 或 2A。

**不改变现行图的边界**　`P15-B11` 只用构造的快照，不能倒等 `P15-B12`。`P15-B14` 用骨架 Doors，不等 `P15-R37`。`P15-X27` 可验仓外扩展和停用，真实委派防伪归 `P15-R38`。`P15-X28` 原本未等 `P15-T27`，安装全链放后者与 `P15-X43`。`P15-X29` 原本未等 `P15-T37`，流程包装真实行为由后者承担。若采纳额外管理操作，建议把受信草稿状态交 `P15-T26`、`P15-T27` 的 make_tool.rs 与 script/named.rs 维护，需改 CLI 管理入口时先补该处 edits。完整预览宜由独立后续管理卡接 `P15-B52`、`P15-W13`、`P15-B51`、`P15-R26`，只读拉取授权范围内的引用，沿 cmd/pack.rs 与既有查询接口实现。先审查询缺口、版本和并发确认，再定新增编号与外环。未批不能把上述新功能记作已由批 1 交付。
