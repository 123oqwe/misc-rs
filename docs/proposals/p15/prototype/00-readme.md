# 原型怎么看

设计没有改，这里只是画出来。

| 文件 | 给哪一批 | 怎么看 |
|---|---|---|
| `命令行.md` | 多数第 1 批；网页、发信和第 9 段第 2A 批，流程第 2B 批，第 10、11 段第 4 批；别的例外写在每段后面 | 直接读 |
| `手机消息.md` | 第 4 批 | 直接读 |
| `网页控制台.html` | 第 4 批 | 浏览器打开。不联网。页底有 Prototype controls：切断线、总停、空页面、第一次用、深浅色。那一条不是产品的一部分 |

网页上的按钮只会切页、展开、遮住和显示。别的按钮点了只提示“这里什么也不做”。

## 每一屏对哪条规则

| 屏 | 规则 |
|---|---|
| 命令行 1 到 11：对话、批准、被拦、后台、预算、停和放开、撤回、坏了的时候、从网上装、接聊天平台、终端接进 Gateway | 每段末尾写了 |
| 手机：配对、待批、结果、出错、直接聊 | 文末表格 |
| 网页顶栏、断线、总停、窄屏 | `gateway.md` S-33、S-34、S-35 |
| 网页遮私人内容、批准卡、键盘、Details | S-36 到 S-41 |
| Overview、Activity、第一次用 | S 4.1、4.2、第 8 节 |
| Chat（从一句话分支、改了重问）、新对话、Projects | S 4.3、S-47、S-31；`runner.md` R-105；`route.md` M-95；`base.md` B-115 |
| Agents、Teams、Delegations、Proposals | S 4.4；`team.md` A-47 |
| Board、Runs（`Watch` 看在跑的那一步、手改做完的结果）、Flows、Schedules、Deliverables | S 4.5、S-19、S-48 到 S-50；`flow.md` F-47；`team.md` 第 11 节 |
| Waiting（要填几个值的，一个值一个框）、Answered、授权、外部动作 | S 4.6、S-51；`act.md` P-97、P-103、P-104；`ledger.md` L-125 |
| Usage 到 Health 八个标签（配对时选岗位、连进来的设备、删包时问数据留不留、各占多少地方） | S 4.7、S-40、S-91、S-135；6.1 十二项；`connect.md` C-73、C-187、C-188 |

## 哪些字是写死的

- 命令行和手机：每段下面单独列了。
- 网页：`Stop everything`、`Everything is stopped`、`Start again`、`Reconnecting… last update 14:02`、`openagent is not running. Run: openagent ui`、`Private · Show`、`Show private`、`Always show on this device`、`Nothing is running.`、`No activity yet.`、`What do you want done?`、`openagent starts helpers by itself. Add one here if you want it to stay.`、`Nothing scheduled. Try: every weekday at 8, summarize my inbox.`、`Nothing needs you.`、`Show image`、`Show all in this chat`、`Check for updates`、`already answered: once, by you from telegram at 14:02`、`it sends something to another person`、估价两行、八成提醒那句、三款笔记本那句样例、第一个任务那句（`Look through this folder and write a one-page summary to summary.md`）。
- 其余全是示例：人名、邮箱、商店、机型、价格、时间、编号，还有设计没给英文的按钮字（例如 `Move to background`、`Clean up`）。`gateway.md` S-130 列的按钮字和引导九步的名字、按钮都是写死的，批准的按钮字照 `act.md` P-104。
- 表格和终端的版式，凡设计没给原文的，都是示例。

## 没画的

救援页、没登录页、升级后自动刷新、同批一起批、改参数的输入框、配置坏了的黄条、取不到时的 `Try again` 和 `Copy details`、填密钥、加预算、外部服务问你的问题、外部动作的撤销按钮、放开总停前和删别的东西前的确认、撤销的 10 秒 `Undo`、版本冲突时的两边差异。

还有四块也没画，照 `gateway.md` 做，别漏：新对话记不记、留不留的 `Memory` 开关和临时对话（S-193），导入旧对话的 `Import chats`（S-194），对话右边一栏“用过哪些资料”和 `Stop using here`（S-195），交付物的六格进度和 `Send again`（S-196）。
