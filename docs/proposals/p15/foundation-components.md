# 组件装配、授权与撤回

[返回决策页](foundation.md)

**结论。** 原设计能让开发者登记工具、环境和执行器，按角色或场景挑选、把多次调用封装为工具，也给了停用、授权和恢复的入口。若产品还要承诺“只允许这四件事，今天批准的只能由昨天见过的那个实现来做”，须另审两条规则。第一条由可信宿主给出不可放宽的范围，覆盖实际调用路径。第二条在要延续旧批准或固定版本时，核对实际执行者与所用依赖。可沿用现有装配、权限和恢复路径。直接使用底层库的第三方仍承担自己的宿主策略。

## 已工作的接口与尚未验证的承诺

当前标准登记有两类模型协议和 `read write edit bash`。装配会合并静态工具和扩展贡献，拒绝可见重名，最后执行具体工具。见 `crates/agent-std/src/registration.rs:30-78`、`crates/agent-runtime/src/assemble.rs:52-90`、`crates/agent-runtime/src/assemble.rs:173-194`、`crates/agent-runtime/src/effects/exec.rs:67`。`tool_name_taken`、`static_tools_same_name`、`extension_tool_checked_the_same`、`failed_assembly_leaves_nothing` 已有测试源码，见 `crates/agent-runtime/tests/assemble.rs:411`、`crates/agent-runtime/tests/assemble.rs:700`、`crates/agent-runtime/tests/assemble.rs:809`、`crates/agent-runtime/tests/assemble.rs:849`。

现成消费者示例在 `tests/consumer/src/lib.rs:28`、`tests/consumer/src/lib.rs:150`、`tests/consumer/src/lib.rs:225`。可从 Calculator、GuardExt、ScriptedProvider 学如何写工具、拦截与模型适配。`tests/consumer/tests/consumer.rs:253`、`tests/consumer/tests/consumer.rs:303`、`tests/consumer/tests/consumer.rs:373`、`tests/consumer/tests/consumer.rs:429` 已写结果入日志、拒绝写入和重开恢复的测试。本审查只读源码，未运行。下文涉及 P15 的能力均为设计或卡片预期。

| 开发者要做的事 | 改动放在哪里 | 能证明到哪一步 |
|---|---|---|
| 给自己的 CLI 加 Rust 工具 | 自己仓库实现 `Tool`，在 `main` 调 `agent_cli::main_with(args, Extra::new("my-agent").tool(Arc::new(X)))`。同理可登记环境工厂、模型协议和执行器。 | R37 管 `Extra`，X27 第 1 批验九类入口。合同还留了后续 `find_source`，不能把后续入口计入这九类。兼容已有协议的新模型通常只改 `models.toml`。 |
| 给小程序嵌入直聊 | 走 `setup::load`、`HostParts.extra` 中的 `Reg`、`build`。需要隔离辅助程序时再接 `helper_main`。要任务才开 `Runner`。 | 标准直聊没建任务库、嵌入例没监听端口、消费者依赖树没有 runner 为三项独立断言。X27 的原 `embed` 明确打开了 Runner。若要承诺第三项，另对只用公开 std 入口的消费者查构建依赖及实际产物。 |
| 给团队加脚本、程序或远端循环 | 包的 `pack.toml` 加工具和所需权限，放脚本或执行程序。完整外部循环走 Executor 或 C40 的外部执行器接口，给它当前步骤的材料和回调权限。 | 入口可替换。自有网络、凭据和文件访问仍需隔离或经过可信执行器。仅限制工具代理无法限制一个独立程序做的全部事。 |

依据见 `docs/proposals/p15/design/00-contract.md:572-590`、`docs/proposals/p15/design/00-contract.md:783-804`、`docs/proposals/p15/design/base.md:1194`、`docs/tasks/p15-1-cross.json:188-239`、`docs/tasks/p15-3-connect.json:89-116`。当前库的依赖方向见 `crates/agent-std/Cargo.toml:10`、`crates/agent-runtime/Cargo.toml:10`，内核边界见 `docs/proposals/p15/adr/0026-kernel-untouched.md:22-35`。

## G02 前要分清的选择

1. **管理员查登记，模型用获准路径。** 沿用 `Catalog` 的来源、依赖、权限和状态，`Why` 解释解析结果。即使模型零工具，可信管理员仍能列出已登记能力并调整。`SessionWant.bound` 已可传入工具的逐层约束、连接、环境、档位。`Who.tools` 可表示未指定，其他字段如技能清单并不天然区分“未设”和“显式空”。在可信输入边界保留差别，禁止把旧日志的空列表统一改义。`docs/proposals/p15/design/00-contract.md:232`、`docs/proposals/p15/design/team.md:262-265`、`docs/proposals/p15/design/base.md:487`。
2. **旧默认保留，严格要求另选。** B03 的 `visible_table` 对表内与扩展给的工具采取不同默认值，原始规则 `["!*"]` 可表达全拒。B11 明定整份 `read` 仍追加 MCP，宿主工具默认启用，另有仅进目录的 `FOUND` 项。只改默认列表会漏掉这些来源。建议 B10 确认策略来自宿主或受信本人，B11 完成名字和来源解析后把每条候选与上限、逐层约束取交，B12 将结果交给现有装配。四工具仅限这四个名字，严格空可直答。后台若需要 `submit` 却未获准，应报告缺项，不能假装交付。`docs/tasks/p15-1-base.json:236-259`、`docs/tasks/p15-1-base.json:896-919`。
3. **区分显示、发现、内部调用和禁用。** `Shown.hidden` 仍可能是合法目标，`inner` 仅限关联的内部调用，`gone` 不得经猜名或转发恢复。T04/T05 先限范围再排展示，保留预算不足时的原诊断。B30 在 `find_call` 验转发入口及真实目标，未知名越界时不问 `late`，MCP 越界时不发探测。T35 两个包装器同用一项时，`inner` 的单个名称映射不足以独立证明上下文，按当前调用链、每层 `uses` 和上限验证。只给 `weekly_report` 内部发信，不等于模型能直调发信，也不让另一个同用读取工具的包装器获得发信权。`docs/proposals/p15/design/base.md:139`、`docs/proposals/p15/design/tools.md:99-125`、`docs/tasks/p15-2a-tools.json:1150-1161`、`docs/tasks/p15-2a-connect.json:197-200`。
4. **单独处理现合同的停用漏洞。** B-65 可整份替换扩展，B-66 只明确保留 `permissions`。B-76 让工具靠 `off`，模型和厂商只在 `plan` 查。B14 刻意改变文件时间或长度的用例无法证明等长替换也即时生效。官方装配须保证删除扩展或停用自身也无法跳过停用名单，复用 `App::off`，发送与重试前由 M08/M25 再核。外部写入的等长同时间替换也要识别，写事务内不读文件。旧坏文件回退和裸 runtime 合同保留。若只改 B14 用例会漏 B11/B12 的装配归属。B14 同步修正 B-78 的注释，临时助手收窄，点名岗位用自身权限并带来源限制，受审流程可用自己的权限，调用方另给的 who 仍查，发布不等于批准外发。见 `docs/proposals/p15/design/base.md:383-384`、`docs/proposals/p15/design/base.md:488-496`、`docs/proposals/p15/design/00-contract.md:944-954`、`docs/tasks/p15-1-base.json:1290-1350`。

**一个可重复的对照。** 同一个注册表有四工具、计算器、连接和造工具入口。省略选择沿用旧例。严格空给模型零定义，直接作答一次，伪造调用的工具、连接、草稿加载计数全零。明选四个只出现四个。要造工具时另准 `make_tool`、实际需要的发现及转发入口、受限试用和声明的依赖。若产品坚持模型仍只见四项，可直接写文件或运行已获准命令，不能据此宣称有受管的试用、登记与保留能力。即使只有 `bash`，放开宿主目录、网络和管理凭据也会让业务白名单失效。B37 的子进程环境标记只能帮助识别普通调用。严格宿主须隔离管理凭据，无法保证时不交出任意宿主执行权。见 `docs/proposals/p15/design/base.md:772`、`docs/tasks/p15-1-base.json:2973-2992`、`docs/tasks/p15-1-base.json:3026`。

## 从临时使用到长期保留

| 对象 | 试用及保留 | 停用、移除及遗留 |
|---|---|---|
| 项目技能 | 在项目 `.open-agent/skills/<name>/SKILL.md` 写带 `name` 和 `description` 的头部及正文，重新加载看候选。写入项目会影响以后会话。仅想试用可走草稿技能。 | 禁止模型自动选取仍可显式点名。要停用用 `skill:<名>`，删除自己维护的目录再加载才是移除源文件。历史正文仍在日志中。技能本身不授权。 |
| 临时脚本和受管工具 | 短组合可先用 `run_script`。T26 用 `make_tool new` 建 `<任务工作目录>/tools/<名字>/`，修改 `pack.toml`、`tool.py`、自测和 `uses`。`try` 检查权限、依赖、试跑与复核。`use_tool` 只认主程序在 `work/.made/<任务或会话>/<名字>.json` 记下的通过版本。 | 伪造草稿目录的 `accepted.json` 不生效。原例允许同任务后续步骤和子助手借用，跨任务不行，直接会话也可用。任务工作区默认结束后七天清理，直聊随会话。立即作废单个草稿属于新增能力，要先撤可信记录，再删受管内容并取消该版保留申请。 |
| 转长期的技能或工具 | T27 的 `keep` 只提申请，本人 `do` 后以 `0.1.0`、`only_in` 限本项目安装。跨项目发布另走本人安装与授权。 | `drop` 拒绝长期保留，原草稿仍可用。改代码后旧批准不得安装。若只换了上游同名依赖，原 T-120 的参数变化提示不足以保证实现固定，需另审。 |
| 本地能力包 | 本人命令的 `--pack <目录>` 临时优先，视为同意并打印权限，不能当无授权试跑。B22/B23 管安装、版本和启用。 | 用户停包先撤包关联的保存授权再停用，清单的 `granted` 保留。系统暂时停用有独立例外。普通卸载保留数据。`--force` 解决依赖阻挡，`--purge` 才清受管数据。 |
| 编入程序的组件 | 在宿主登记，按范围挑选。换实现优先改为独立名称后显式选择。 | 会话排除、运行时停用、从宿主移除登记和重新构建是不同动作。不适用包卸载的组件不能靠 `pack remove` 删除二进制内容。 |

交叉证据见 `docs/proposals/p15/design/base.md:1106`、`docs/tasks/p15-2a-tools.json:533-536`、`docs/proposals/p15/design/tools.md:1004-1025`、`docs/tasks/p15-2b-tools.json:20-43`、`docs/tasks/p15-2b-tools.json:96-119`、`docs/tasks/p15-2b-tools.json:145`、`docs/tasks/p15-2b-tools.json:169-224`、`docs/proposals/p15/design/base.md:772-790`。E02 正文与卡把技能、流程、命令、提示作为四个可写例外，在适用保护下角色目录仍只读。E-140 理由和文末表格应同步，保留原 `rw`、只读任务与链接保护。见 `docs/proposals/p15/design/box.md:107-110`、`docs/proposals/p15/design/box.md:995`、`docs/proposals/p15/design/box.md:1117`、`docs/tasks/p15-1-box.json:72-83`。

## 环境、替换和恢复的交界

**选环境。** B11 的 `env = ["sandbox","container"]` 按顺序取满足要求的首项，缺第一项会说明理由，只写一项而不可用就失败。已有 `env_list_takes_first_usable` 与 `listed_environment_falls_back_and_says_so`，不必增加选择器。未列环境由 P06 的 `resolve_table` 决定，平衡档缺系统沙箱时，有人可提示后用本机，无人先试容器，都不可用才在本机禁 shell。`free` 默认为本机。E07/E10 另验挂载撤销和后端缺失。用户可在 `~/.open-agent/environments/devbox.toml` 写环境，包也可带独立文件。E37 会检查能力缺项，但 `isolate` 是自报。`docs/tasks/p15-1-base.json:840-843`、`docs/tasks/p15-1-base.json:1008-1011`、`docs/tasks/p15-1-act.json:936-939`、`docs/tasks/p15-1-box.json:761-765`、`docs/tasks/p15-1-box.json:1179-1195`、`docs/proposals/p15/design/box.md:637-664`、`docs/tasks/p15-2b-box.json:36-55`。

**严格隔离的最小增量。** 可信宿主先限定可用实现和最低能力，再按已有顺序筛选。主会话、独立包进程、外部执行器分别验证。E27 的 `own_place_without_isolation_still_runs` 允许包单列 `own` 时无隔离也能启动。严格任务不能据主会话已在容器就推论包也受控。把 `devbox` 同名替换为别的启动程序，或仅自报隔离且无可信依据时，受限材料交付、程序启动均应为零。对已有可兑现约束保留原 `narrow` 行为。`docs/tasks/p15-2a-box.json:355-358`、`docs/tasks/p15-2b-box.json:48-63`、`docs/tasks/p15-3-connect.json:89-116`。

**G03 前约定哪些路径受限，G04 前约定恢复所需依据。** 直接工具步骤、流程当工具、脚本的每个 `uses`、程序回调、模型的中途切换都可能更换实际目标。固定图只给次序，执行前仍须检查当前主体和真实目标。对选定的严格任务建议按下列次序处理。

- B12 保留重名拒绝，先登记别名再显式选用。B13 在现有配置副本内核对实际选中的来源、内容版本和有效依赖，连接另核真实端点与账号。使用已有的包摘要、配置快照、凭据代次和授权记录。对没有可验证版本的宿主实现，不能仅凭包名或版本字符串承诺固定。B42 `programs_go_away_with_the_pack` 明定停掉首选后由同名程序接替，保留旧行为，固定实现的受管调用则暂停。`docs/tasks/p15-2a-base.json:794-797`、`docs/proposals/p15/design/00-contract.md:939-945`。
- P02 的动作摘要仍按原向量计算。实现依据单列，只绑定真实参与者，保留原动作记录和对账键。P04/P05/P07 在授权命中和执行前分别核对。重查不匹配要回 `Deny`，`recheck_ask_still_runs` 已写明 `Ask` 挡不住执行。旧副本缺失仍保留兼容警告，严格恢复缺证据才停受影响步骤。不能因无关包变化重发已完成的信。`docs/proposals/p15/design/act.md:640-641`、`docs/tasks/p15-1-act.json:198-205`、`docs/tasks/p15-1-base.json:569-572`。
- B32 已规定不明外发挡住切备用。补一封信已获单次批准且已送达，主模型随后欠费，备用接到原结果后提出新正文。重启前后首封服务累计一次，第二封未新批零次。若切换前停用备用厂商，其新请求零次。`docs/tasks/p15-2b-base.json:32-51`、`docs/tasks/p15-2b-route.json:780-787`。
- C32 查连接池重连和已排队的发送，C07 查删后同名重建，C39 查卸载后旧配对无权批准。停渠道可留配对，卸载须撤销。K11 换的是检索来源，超时回退仍受原范围与总限约束。N23 另查同一轮等待中收窄读取权限，迟到的旧材料不得注入。`docs/proposals/p15/design/connect.md:188-189`、`docs/tasks/p15-2a-connect.json:1100-1111`、`docs/proposals/p15/design/connect.md:1731`、`docs/proposals/p15/design/find.md:85-86`、`docs/tasks/p15-4-memory.json:533-534`、`docs/tasks/p15-4-memory.json:559-562`。

**停用和清数据各有时点。** B51 已允在途流回答完，停用后不接下一次请求。B22 的完全清除要撤授权、停用、等锁、去登记、清表、删受管目录。B42 等锁超时必须保持已停、数据未删。R26 的 `removed_pack_gets_no_late_data` 已区分普通停用或卸载后允许在途交付写回，完全清除后由 `gone` 挡住旧尝试写回，同名重装的新尝试可写。B52 还要求列出受影响模板、岗位、触发器和保留的用户资料。用户凭据、备份和远端既有动作另有管理入口。`docs/tasks/p15-2b-base.json:174-177`、`docs/proposals/p15/design/base.md:773-783`、`docs/tasks/p15-2a-base.json:794-797`、`docs/tasks/p15-2a-runner.json:257-260`、`docs/proposals/p15/design/runner.md:1203`、`docs/tasks/p15-2b-base.json:262-265`。

## 仓外验证的增量

若批准新增规则，按能力到位时间再接跨模块验收。若用受限会话来源真实提交单节点任务，X27 等 R38，分开验证轻量直聊和普通扩权待批、伪造来源或严格硬禁直接拒绝。模型经 agent 派人到 2B 才能验。X28 等 T27、A19，保留原厘米换算和无待办断言，另组从默认请求里的发现入口找到 `make_tool`，经 `use_tool` 完成试用、保留和跨项目拒绝。原假模型直接写出名字，不能证明默认用户能找到，见 `docs/tasks/p15-2b-cross.json:313-316`。X29 等 T37 验发布流程经远端执行与越界回调，X30 等 A16 验渠道广播逐个收件人拒绝。新增规则未经重审时，保留原依赖和原验收，不把这些新增组算作已有证明。
