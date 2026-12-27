# 名字对照

> **R15.9 执行口径**　工程流程以 [06](06-workflow.md) 和活动卡为准。旧数量、排期、自动派工、预写、复跑队列、演练库和多组推送均已撤销。文中旧工具名只保留历史语境，不是待实现项。产品验收与批门不变。


交付包根记为 PKG，源码目录是 `$PKG/repo`。实际路径以这里为准。送审和备机可以并行，入口为 `06-workflow.md` 第 1 节及 `owner-setup.md`。本轮补丁在 `$PKG/three-prs/*.patch`，记录和清单在同一目录的 `rehearsal.txt` 与 `manifest.json`。早期“批0_贴进cross.json”映射到本目录 `batch0-cards.json`，旧 `docs/tasks/cross.json` 仅作排程投影。请勿重用旧目录名。

规划分三份合进来。`design/`、`adr/` 在第 2 份；任务卡、`02a`、`10`、`12` 到 `14`、`blocks.json`、`old-ids.json`、`how-samples.json` 在第 3 份。合齐以前，指到那里的引用在仓库里暂时找不到。

这些文件原来是一个规划包，正文里还用包里的名字，例如“《04》”“`03_怎么做/act.md`”。对到这里：

| 正文里写的 | 仓库里的 |
|---|---|
| `00_总览.md` | `docs/proposals/p15/00-overview.md` |
| `00附_前几版改过什么.md` | `docs/proposals/p15/00a-history.md` |
| `01_架构怎么扩展.md` | `docs/proposals/p15/01-architecture.md` |
| `01附_扩展点总表.md` | `docs/proposals/p15/01a-extension-points.md` |
| `02_要做什么.md` | `docs/proposals/p15/02-scope.md` |
| `02附_全部条目.md` | `docs/proposals/p15/02a-items.md` |
| `范围表.json` | `docs/tasks/_p15-scope.json`，`P1-X44` 起去掉下划线 |
| `04_怎么测.md` | `docs/proposals/p15/04-testing.md` |
| `05附_开工前你要点的几下.md` | `docs/proposals/p15/owner-setup.md` |
| `05_规划文档怎么改.md` | `docs/proposals/p15/05-docs-change.md` |
| `06_执行流程.md` | `docs/proposals/p15/06-workflow.md` |
| `06附_开工前预演.md` | `docs/proposals/p15/06a-rehearse.md` |
| `工作底稿/查施工单.py` | `docs/proposals/p15/check_how.py` |
| `工作底稿/施工单/_样板.json` | `docs/proposals/p15/how-samples.json` |
| `一期证据.md` | `docs/proposals/p15/07-phase1-evidence.md` |
| `对话3核查.md` | `docs/proposals/p15/08-review-check.md` |
| `09_撑不撑得住.md` | `docs/proposals/p15/09-does-it-hold.md` |
| `10_模块总表.md` | `docs/proposals/p15/10-modules.md` |
| `11_现成的用哪些.md` | `docs/proposals/p15/11-build-or-reuse.md` |
| `旧编号对照.json` | `docs/proposals/p15/old-ids.json` |
| `19_追溯表.md` | `docs/proposals/p15/14-traceability.md` |
| `20_开工前复核.md` | `docs/proposals/p15/review-2026-12-24.md` |
| `工作底稿/查任务卡.py` | `docs/proposals/p15/check_cards.py` |
| `工作底稿/演练开工.py` | `docs/proposals/p15/rehearse.py` |
| `工作底稿/查挑战.py` | `docs/proposals/p15/check_challenges.py` |
| `工作底稿/bootstrap.py` | `docs/proposals/p15/bootstrap.py` |
| `07_任务卡/blocks.json` | `docs/proposals/p15/blocks.json` |
| `08_原型/00_怎么看.md` | `docs/proposals/p15/prototype/00-readme.md` |
| `08_原型/命令行.md` | `docs/proposals/p15/prototype/cli.md` |
| `08_原型/手机消息.md` | `docs/proposals/p15/prototype/phone.md` |
| `08_原型/网页控制台.html` | `docs/proposals/p15/prototype/console.html` |
| `03_怎么做/00_共同约定.md` | `docs/proposals/p15/design/00-contract.md` |
| `03_怎么做/act.md` | `docs/proposals/p15/design/act.md` |
| `03_怎么做/auto.md` | `docs/proposals/p15/design/auto.md` |
| `03_怎么做/base.md` | `docs/proposals/p15/design/base.md` |
| `03_怎么做/box.md` | `docs/proposals/p15/design/box.md` |
| `03_怎么做/connect.md` | `docs/proposals/p15/design/connect.md` |
| `03_怎么做/find.md` | `docs/proposals/p15/design/find.md` |
| `03_怎么做/flow.md` | `docs/proposals/p15/design/flow.md` |
| `03_怎么做/gateway.md` | `docs/proposals/p15/design/gateway.md` |
| `03_怎么做/ledger.md` | `docs/proposals/p15/design/ledger.md` |
| `03_怎么做/memory.md` | `docs/proposals/p15/design/memory.md` |
| `03_怎么做/route.md` | `docs/proposals/p15/design/route.md` |
| `03_怎么做/runner.md` | `docs/proposals/p15/design/runner.md` |
| `03_怎么做/team.md` | `docs/proposals/p15/design/team.md` |
| `03_怎么做/tools.md` | `docs/proposals/p15/design/tools.md` |
| `03_怎么做/verify.md` | `docs/proposals/p15/design/verify.md` |
| `05附_决定草稿/0025-开发流程-编号-版本-发布门.md` | `docs/03-adr/0025-p15-process.md` |
| `05附_决定草稿/0026-内核与编排的边界.md` | `docs/proposals/p15/adr/0026-kernel-untouched.md` |
| `05附_决定草稿/0027-身份-可信配置-能力目录.md` | `docs/proposals/p15/adr/0027-identity-config-catalog.md` |
| `05附_决定草稿/0028-三类事实分开记.md` | `docs/proposals/p15/adr/0028-three-kinds-of-facts.md` |
| `05附_决定草稿/0029-权限-凭据-资源-急停.md` | `docs/proposals/p15/adr/0029-permissions-credentials-spending-stops.md` |
| `05附_决定草稿/0030-隔离与发布.md` | `docs/proposals/p15/adr/0030-isolation-and-releases.md` |
| `05附_决定草稿/0031-个人数据和远程批准的边界.md` | `docs/proposals/p15/adr/0031-personal-data-and-remote-approval.md` |
| `05附_决定草稿/0032-依赖.md` | `docs/proposals/p15/adr/0032-p15-dependencies.md` |
| `05附_决定草稿/0033-能力包-脚本钩子-远程连接.md` | `docs/proposals/p15/adr/0033-packs-hooks-remote.md` |
| `05附_决定草稿/0034-选模型和备用-第三种协议.md` | `docs/proposals/p15/adr/0034-model-routing-and-responses.md` |
| `05附_决定草稿/0035-子agent-岗位-团队-消息.md` | `docs/proposals/p15/adr/0035-subagents-roles-teams.md` |
| `05附_决定草稿/0036-记忆-项目-忘记.md` | `docs/proposals/p15/adr/0036-memory-projects-forgetting.md` |
| `05附_决定草稿/0037-界面-渠道-往外发.md` | `docs/proposals/p15/adr/0037-ui-and-channels.md` |
| `05附_产品PRD草稿.md` | `docs/01-product-prd.md` |
| `五层/1_能做什么.html` | `docs/proposals/p15/12-user-tasks.md` |
| `五层/2_架构.html` | 现在看 `docs/proposals/p15/01-architecture.md`；第 1 批骨架合进来以后是 `docs/02b-architecture-p15.md` |
| `五层/3_功能规格.html` | `docs/proposals/p15/13-features.md` |
| `五层/4_工程要求.html` | `docs/proposals/p15/02a-items.md` |
| `五层/5_验收与评测.html` | `docs/proposals/p15/04-testing.md` |
| `15_分块_依赖_外环检查.html` | `docs/proposals/p15/blocks.json` |
| `07_任务卡/phase15/` | `docs/tasks/_p15-*.json`，`P1-X44` 起一次去掉下划线 |
| `工作底稿/业界资料/` | `docs/03-adr/evidence/p15/` |

`工作底稿/` 里没列在上面的脚本和查证原文都没进仓库。写着“由脚本生成、别手改”的几份，进仓库以后以仓库里的文字为准，要改就直接改。

《12》《13》《16》《17》《18》是给人看的网页，不进仓库：它们的内容都在卡、范围表和 `blocks.json` 里。
