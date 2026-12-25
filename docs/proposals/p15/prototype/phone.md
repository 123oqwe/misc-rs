# 发到手机上的消息（第 4 批，以 Telegram 为例）

框里是一条消息。`[ ]` 是消息下面的按钮，点一下就答了。
每个待办选项一个按钮。没有按钮的平台，改成回一句话。

## 1 配对

陌生人发任何话，只得到这一句：

```
This bot is private. The owner can let you in with: openagent channel pair 7K2-9QF
```

在电脑上敲 `openagent channel pair 7K2-9QF`，或在网页 Usage & settings → Connections 里点 Approve。有 `pair` 权限的人也能在自己的私聊里发 `/pair 7K2-9QF`。
码 10 分钟有效，只能用一次。他刚才说的话不会存下来。

第一个配上的算你本人（能看、能派活、能批）。后来的人默认只能派活、看他自己派的那些。没有的权限，点了会说是哪一样：

```
you can view tasks here but not approve; ask the owner
you can view tasks here but not start or change them; ask the owner
you can view tasks here but not let people in; ask the owner
you can view tasks here but not change settings; ask the owner
```

要给家里人单独一份额度和记忆，配对时加 `--as <岗位>`。

## 2 待批

```
Send email to lisa@example.com  (gmail, me@example.com)
Weekly report · step send
why: it sends something to another person (rule 1, built-in profile balanced)

Subject: Weekly laptop prices
Hi Lisa, the cheapest this week is the Aster 14 at $899.
The full table is attached (report.md).
```
`[once]` `[this flow, to lisa@example.com]` `[Anyone, in this flow]` `[this project, to lisa@example.com]`
`[always, to lisa@example.com]` `[edit]` `[no]` `[Open]`

`always` 要点两步。对象写全，正文放不下就附成文件。
`[Open]` 只有设了 `[gateway] public_url` 才有；没设的，消息末尾是一行：

```
On your computer: openagent ask show q4be2a90
```

想改了再发，点 `[edit]`：

```
Reply to this message with the new text.
```

你回一段新的，它给一份新预览和新按钮，再点一次才发。旧的那条按钮点了是：

```
this text was changed; use the newer message
```

不想让正文经过第三方平台，在 `[channel.telegram]` 写 `private = "hide"`，待批的只剩标题和收件人：

```
Send email to lisa@example.com  (gmail, me@example.com)
Weekly report · step send
The text is private. Read it on your computer: openagent ask show q4be2a90
```

花钱的也要点两步，金额写全：

```
Pay pricedata.example  $12.00
Birch 15 price history · step buy
why: it spends money (rule 1, built-in profile balanced)
```
`[once]` `[this flow, up to $12.00 each time, for pricedata.example]` `[edit]` `[no]`

点完第一步：

```
Tap again to pay $12.00 to pricedata.example.
```
`[yes, pay $12.00]` `[back]`

第一步点的是“这条流程”的，写明管的是每一次，不是总共：

```
Tap again to let this flow pay up to $12.00 each time to pricedata.example.
```
`[yes, up to $12.00 each time]` `[back]`

没有按钮的平台，消息末尾是下面这行（码是待办编号去掉 `q` 的前 3 位，大写，有重的就加长；`4F2` 是编号 `q4f2…` 的那条）：

```
Reply: yes 4F2 / no 4F2
```

打字也能答，哪个平台都行：回复那条消息写 `once`、`no`、`no 太贵了`、`edit 新的正文`。只开着一条、而且机器人最后发的就是它，直接发 `once` 也算；中间聊过别的就当平常说话，回话末尾加一行 `To approve, reply to that message or send: yes 4F2`。开着好几条、又没说是哪条：

```
Which one? Reply to its message, or use its code: yes 4F2
```

别处已经答过，你又点了旧按钮：

```
already answered: once, by you from telegram at 14:02
```

手机平台说不清发没发到时，要批准的会再发一次，开头多一句：

```
(You may have seen this already)
```

## 3 结果

从手机派的任务，那边只有一条进度消息，原地改，最快 15 秒一次：

```
Weekly report
step 2 of 3: write · $1.20
```

改成：

```
Weekly report
step 3 of 3: send · $4.00 · waiting for your approval
```

做完发结论，文件一个个发过来：

```
Done. 4 checks passed.
Also done: send email to lisa@example.com

Weekly report. Cheapest this week: Aster 14 at $899.
```
`report.md` `prices.csv`

文件超过上限（发 50 MB）时，只写文件名和它在电脑上的路径。

## 4 出错

任务没做成：

```
Not complete: fetch did not finish (auth).

Cedar 13 spec sheet. The shop page asked for a sign-in.
```

快到预算：

```
"Weekly report" has used $4.00 of its $5.00 budget.
```

你发来的东西处理了 3 次都不行：

```
I could not handle that message: the file could not be downloaded
```

全停着的时候，在你自己的私聊里发 `/resume` 放开。最近 7 天用过长期授权的，一起问掉：

```
Everything is stopped. Start again?
Saved permissions used in the last 7 days:
  send email to lisa@example.com (flow weekly_report)
  send email to sam@example.com (this project)
  docker build outside the sandbox (this project)
```
`[Keep and start]` `[Revoke and start]`

两个按钮点了都放开，后一个同时收回那 3 条。最近没用过授权的，只有第一句和一个 `[Start again]`。
没停着时发它，回 `Nothing is stopped.`；群里、别人的私聊里发，回 `only in your own private chat`，什么都不变。

## 5 直接聊

连着发的三句，合成一句再办，只回一次：

```
you   book a room
you   tomorrow afternoon
you   and invite Wang
bot   Which building? Tomorrow after 2 pm there are two free rooms: A3 and B1.
```

一轮跑得久（超过 15 秒），有一条原地改的进度，答完改成：

```
Took 1 min 10 s, $0.04.
```

引用一条旧消息说话，它知道引的是哪条、哪个任务的。发出去又改了的，它也知道；撤回的 Telegram 不告诉我们，要它别做就发 `/stop`（飞书只告诉撤回的，Slack、Discord 两样都告诉，企业微信都不告诉）。

换到终端或网页上开过的聊天接着说。只在你自己的私聊里能用，群里回 `do this in our private chat`；那个聊天还开在没接进 Gateway 的终端里，就回 `that chat is open in a terminal; type /gateway there first`。换过去以后，它回一句标题和最后那句话的开头：

```
you   /chats
bot   1. Weekly report (terminal, 2 h ago)
      2. Trip to Osaka (web, yesterday)
you   /open 1
```

能用的命令：`/new /chats /open /tasks /status /stop /resume /cost /help`。`/stop` 插到最前面，排着还没办的话一起作废，回 `Stopped. 2 earlier messages were not started.`。

上面都是 Telegram 的样子，它是必做、真测的一家。飞书、企业微信、Slack、Discord 可选，做了是同一套，只有按钮的样子照各家的。

## 对应规则和写死的字

| 消息 | 规则 | 写死的字 |
|---|---|---|
| 配对 | `connect.md` C-72、C-73 | `This bot is private. …`；四句 `you can view tasks here but not …; ask the owner` |
| 待批 | C-75、C-86、C-94、C-116、C-117、C-118；`act.md` P-104；`ledger.md` L-43 | 按钮上的字（`pick_label` 出的）；`Reply to this message with the new text.`、`this text was changed; use the newer message`、`The text is private. …`、`On your computer: …`、`Reply: yes 4F2 / no 4F2`、`Which one? …`、`already answered: once, by you from telegram at 14:02`、`(You may have seen this already)`、付款“这条流程”第二步那一句 `Tap again to let this flow pay up to $12.00 each time to pricedata.example.`（金额、对象除外） |
| 结果 | C-96、C-77；`verify.md` V-67、V-87 | 第一行那句（`Done. 4 checks passed.`、`Not complete: …`）、`Also done: ` |
| 直接聊 | C-96、C-137 到 C-140、C-147 | `Took 1 min 10 s, $0.04.`（数除外） |
| 出错、放开 | C-79、C-80、`gateway.md` S-65、`ledger.md` L-30、L-86 | 八成提醒那句、`I could not handle that message: `（后面是原因）、`Everything is stopped. Start again?`、`Saved permissions used in the last 7 days:`、`Keep and start`、`Revoke and start`、`Nothing is stopped.`、`only in your own private chat` |

只点这一次的第二步那句、两个第二步按钮上的字、进度和结果的排版是示例。
