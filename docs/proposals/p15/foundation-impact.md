# 具体落在哪些文件

[返回决策页](foundation.md) · [岗位与工具](foundation-agents.md) · [执行模型](foundation-development.md)

本提案只增加评审材料。下列“改”都是将来获准时的最小写入建议。原件在 [p15](README.md) 和 [tasks](../../tasks/SCHEMA.md)。ADR 0025 第 9、10、16 条规定提案区不指挥施工，未移交的设计只按卡明示引用。已冻结的计划不能用一个文档 PR 偷换功能。产品目标若变，先单独审定范围和验收，再按批准结果作无卡号的分责修订，保留旧版本依据。

## 目录会变成什么

| 现在 | 原计划收尾 | 建议完成后 |
|---|---|---|
| `crates/agent-kernel` | 会话状态、事件和工具波次 | 保持。没有第五套循环，也不让内核读用户设置和数据库 |
| `crates/agent-runtime` | 现有登记、装配、拦截、执行再接新增宿主能力 | 保留裸库行为。官方宿主在交给装配前选定唯一实现，执行前复查。改装配测试，避免改全局默认 |
| `crates/agent-std` | setup、权限、工具、环境、扩展、协议、连接、存储 | 同目录。解析时保留未指定和硬限制，依赖带来源。已启用、可见、可间接调用、此刻能做分开 |
| `crates/agent-cli` | 直聊或接入后台，提供管理命令 | 同目录。解析用户意图，管理入口与业务工具区分，后端校验，不能信任客户端自报 |
| 尚无 `crates/agent-flow` | 纯图校验、展开、决定、折叠 | 在同一变更判定里限制允许变化及依据。输入相同，回放相同 |
| 尚无 `crates/agent-runner` | 受理、尝试、账本、调度、岗位、规则、恢复 | 同目录。可信来源选择权限，按真实目标检查。执行前、唤醒和恢复核当前禁令。临时与长期人选走同一个工具入口 |
| 尚无 `crates/agent-client` 与 `crates/agent-gateway` | 客户端协议与跨入口服务 | 同目录。提交人、代表谁、来源与动作分开，旧字段兼容。状态解释可查且不泄密 |
| `tests/consumer`、各包测试、`evals`、`tools` | 增 `tests/joint`、`tests/scenarios`、仓外演练与门 | 目标端零调用、正例、断电复查、故意改错与恢复在原套件追加。评测不改旧分母 |

原图见 [01](01-architecture.md#L9-L57)，真实新增路径以 [G01–G04](../../tasks/p15-1-skeleton.json) 的 creates 为准。两个方案的顶层产品包都是八个。具体 agent 目录在[这张图](foundation-agents.md)，不是再造一个 plugin、subagent 或 workflow 总包。整个库能共用的是来源、上限、解释、失效与恢复规则，各组件继续使用各自的存储和删除动作。

## 今天已有的代码应怎样对待

| 原位置及已有证据 | 将来修改和不变量 | 先写的反例 |
|---|---|---|
| `crates/agent-cli/src/open.rs:149–154,390–411` 与 `crates/agent-std/src/registration.rs:30–78` 提供标准入口 | B10–B12 迁入装配链，旧调用和历史日志不改义。追踪真实来源，不让项目文件扩大硬限制 | 对照旧默认、严格空、仅四个、四个加受管创建。全程监测子进程和后台连接 |
| `crates/agent-runtime/src/registry.rs:25–157`、`assemble.rs:52–144` 核名、表和重复 | B03/B12 保留 key 与 spec 一致、静态和扩展同样检查。现有 overlay 不能直接当用户替换机制。首选另名并显式选择，若强求稳定公开名，先核真实实现再由宿主生成同名且唯一的受控适配，另审冲突规则 | 保留 tests/assemble.rs 的 `tool_name_taken`、`static_key_differs_from_name`、`extension_tool_checked_the_same`、`failed_assembly_leaves_nothing`、`spec_called_once_per_tool`。旧实现和新实现各有计数器，不能把重名校验改为后写覆盖 |
| `crates/agent-runtime/src/effects/gate.rs:81,147,290,309`、`exec.rs:19–67` | P02/P04/P05/P07 接绑定，B14 查即时停用，P07 重核。保留原摘要和外发对账身份 | 待批后换实现、撤权、同名重装各测，禁止者零外发。已发未知只查对账，不因换实现再发 |
| `crates/agent-kernel/src/wave.rs:5–28` 与 `crates/agent-std/src/tools/write.rs` | 保留波次语义。T01 负责文件按键与版本。R11 管名额，A06 管派工等待 | 既看两个任务是否重叠，又看同一实体路径有无丢更新。两个副本另验合并冲突 |
| `tests/consumer/src/lib.rs`、`tests/consumer/tests/consumer.rs` | 保留一期独立消费者。D26、X27 至 X30 各验新入口。看见入口不证明有权调用 | 不加 Runner 的消费者能调用自己的 calculator，查依赖树。需要后台时明确拒绝，与启动 Runner 的样例分开 |

上表后续归属按职责写。动旧路径仍须逐卡核 `owns/edits/tests/creates/fixtures`。补测已有行为先确认是否属于 `expect: pass`。原测试中的假实现若已覆盖，不为增加数量复制它。不能因为本提案点名就给某张卡增加文件权限。

## 规划原件逐项处理

| 文件 | 决定与交付 |
|---|---|
| `docs/00-assumptions.md`、`00-direction.md`、`01-product-prd.md` | 核对用户承诺和明确排除。若新约获准，再写八项标准的可观察结果、适用对象和非目标，保留历史理由 |
| `docs/02-architecture.md`、`03-tech-prd.md`、`04-spec/`、`05-runbook.md`、`06-topology.md`、`07-later-list.md` | 一期基线不重写。批 1 建 02b，正式规格按骨架逐批转正，运行手册加安全停机和恢复路径，拓扑随批准的目录更新。晚做的裁剪和严格发布留清楚的边界 |
| `p15/README.md`、`00-overview.md` | 更新阅读顺序，解释终端、服务、工具入口、岗位和图的关系。按冻结视图与现行视图分别计数 |
| `00a-history.md`、`07-phase1-evidence.md`、`08-review-check.md`、`review-2026-12-24.md`、`archive/`、`old-ids.json` | 保留历史、来源和旧号。纠错另立说明，不能改成今天已通过 |
| `01-architecture.md`、`01a-extension-points.md` | 给第 14 节配调用关系与身份图，加入跨入口限制、停用点、失败语义、可用范围、谁负责授权的表。接入方能从例子找到验收 |
| `02-scope.md`、`02a-items.md` | 标出按原合同交、原合同漏验、需新增产品许可、明确后置四类。按原编号追到对应否例，旧项不因新增严格档消失 |
| `04-testing.md` | 给新约标首测卡、外环、负对照、模型评测、费用和失败后果。保留原题、真实调用、候选和原门 |
| `05-docs-change.md` | 按 G 卡实际 creates 转正。第 4 节把 0033 写作批 1 骨架之前，G02 才拥有正式文件。建议明确“先审决定，G02 转正”，不让 G01 越权写 |
| `06-workflow.md`、`06a-rehearse.md`、`owner-setup.md` | 以现行 06 为准，不重启历史演练或预写。若将来用 OpenAgent 接手 Pi 的道，先改批准主体、凭证、隔离和证据规则，再切换 |
| `09-does-it-hold.md` | 加入禁工具仍可经命令委派、同名重装、已发布可动态扩图、假隔离、崩溃重试的反证 |
| `10-modules.md`、`11-build-or-reuse.md` | 说明模块与登记块的不同口径，追踪具体用例。复用工具检查、事件、账本与现有执行器。拒绝新增统一注册中心和第二个调度器 |
| `12-coding.md`、`12-coding-baseline.json` | 维持长度、接口、错误和依赖约束。不为这次设计重置旧基线。新拆分必须先核所有权 |
| `12-user-tasks.md`、`13-features.md`、`14-traceability.md` | 增“只用指定研究员”“临时转正但不带对话”“故障后只重做失效步”的可见故事。每个新承诺链接原规则、卡、用例、外环和未证条件 |
| `prototype/00-readme.md`、`cli.md`、`console.html`、`phone.md` | 后续展示本次权限、实际执行者、停用影响、缺少的证据和恢复入口。手机批准须能识别来源版本与失效。不因界面展示就视为授权 |

## 决定、正式规格与卡如何对齐

| 转正点 | 设计原件及 ADR | 最晚写清什么 |
|---|---|---|
| G01 | `design/00-contract.md`，0026、0032 | 内核不变，四新包、依赖与旧消费者，三种循环，接口失败约定。真实试验决定版本 |
| G02 | `base.md`、`box.md`、`act.md`、`route.md`、`tools.md`，0027、0029、0030、0033 | 正式 20–23 与原 04–11 接口。未设与硬空、来源、停用、环境最低要求、注册冲突、工具效果与重新批准 |
| G03 | `flow.md` | 正式 17。声明式结构、受限展开、变更权限、事实回放。保持纯函数 |
| G04 | `runner.md`、`ledger.md`、`team.md`、`auto.md`、`verify.md`、`gateway.md`，0028、0031 | 正式 18、19、25、27、28、29。建立请求身份、根限制、对账与恢复规则。其余骨架只放当批需要的接口 |
| G05 | `connect.md`、`find.md` | 正式 24、30。动态发现、连接账号、目标端、材料权限与失效 |
| G06 | `team.md`、`route.md` 追加，0034、0035 | 临时与长期、消息、转正、选人、转交与自动回退。协议请求和真实调度分开 |
| G07 | `auto.md`、`runner.md`、`tools.md`、`connect.md` 追加 | 发布、激活、回调、规则、外部程序、远端断线和受审流程 |
| G08 | `memory.md`、`gateway.md`、`team.md` 追加，0036、0037 | 正式 26。记忆删除、迟到写入、渠道撤销与广播、界面如实呈现 |
| G09 | A、B 交付材料 | 同候选、同清单、真实证据、预演和产品限制声明。不可在此才发明上游策略 |

**机器入口。** 先对照 `docs/tasks/SCHEMA.md`、`frozen.json` 和 ADR 0025。逐卡改动若获准，在所属 `p15-*.json` 同时核 `what/notes/read`、`contract`、`cases`、`how.use/change/write/steps/job/red`、挑战、所有权、依赖和平台。`batch0-cards.json` 不补产品行为。`docs/tasks/blocks.json` 是当前登记，不能拿 `p15/blocks.json` 替代。检查 `_p15-scope.json`、`_p15-scenes.json`、`_p15-challenges.json` 与关联组，逐一确认是生成物还是人工源。按现行工具核投影，改卡后重查 `check_cards.py`、`check_challenges.py`、`check_how.py` 的适用范围。`bootstrap.py`、`rehearse.py`、`how-samples.json`、`how-checked.json` 和历史审查记录不能代替新证据。无需改旧计划恢复包、冻结例外表或现有 CI 保护来通过本次审核。
