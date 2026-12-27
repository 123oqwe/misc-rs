# 命令行长什么样

下面是十一段终端里的样子。每段后面写清对应哪条规则、哪几句是设计里写死的。
没列进“写死”的字和排版，都是示例。名字、金额、编号是编的。
画的是全做完的样子。多数第 1 批就有；晚的写在那一段的标题或后面。

## 1 开一个对话，让它干活

```
$ openagent
> Compare the price of three laptops and put them in a table with links.

  fetch  https://shop-a.example/aster-14
  fetch  https://shop-b.example/birch-15
  fetch  https://shop-c.example/cedar-13
  fetch  https://shop-c.example/cedar-13: error: 503 Service Unavailable
  bash  python3 table.py
  bash  python3 table.py: ok, 6 s
  write  report.md

  Laptop     Price    Stock             Link
  Aster 14   $899     in stock          shop-a.example/aster-14
  Birch 15   $1,049   in stock          shop-b.example/birch-15
  Cedar 13   $979     ships in 2 weeks  shop-c.example/cedar-13

> /compact
will compact before the next model call

> /modle
unknown command '/modle' (see /help); to send this as text, start the line with a space
```

上面 `fetch`，和 `/compact`、`/modle` 那两句，第 2A 批才有。每个工具打一行：名字，加它动的那个东西。很快就成的不再多打；慢的、没成的，做完再打一行说清楚。
输入行能用方向键翻以前说过的话，一次粘十行算一句，`/edit` 开你自己的编辑器写长的。

它正在跑也能说话。回车是当场告诉它，Alt+回车（或 `/queue`）是等它做完再说：

```
  fetch  https://shop-a.example/aster-14
> only the ones in stock
Sent. It will see this at its next step.
> then mail me the table
Queued (1). It will see this when it finishes.
```

按 Ctrl-C 停下时，还排着的那句回到输入行里，不会自己发出去。插话、排队第 1 批就有；例子里的 `mail me the table` 要发信，第 2A 批起。

聊偏了，从前面分一支重来（第 2A 批）：

```
> /retry Compare them by price per month over three years instead.
This is a copy; the old chat is kept: openagent --resume c41ad0. Files and anything already sent stay as they are.
```

规则：`base.md` B-133、B-169、B-206、B-225、B-252、B-253，工具行那条在第 15.3 节。
写死：`Compare the price of three laptops and put them in a table with links.`（`tools.md` T-98 的样例句）、工具行的格式、`will compact before the next model call`、`unknown command '/modle' (see /help); to send this as text, start the line with a space`、`Sent. It will see this at its next step.`、`Queued (1). It will see this when it finishes.`、`This is a copy; …` 整行。
回答和表格是示例。

## 2 要你批准时

对话里直接问。下面这段是设计给的原样例子（它里面的邮件主题是设计的例子，不是本原型的故事）。

```
Send email to lisa@example.com  (gmail, me@example.com)
  why: it sends something to another person (rule 1, built-in profile balanced)
  Subject: Q3 numbers …
  [1] once  [2] this project, to lisa@example.com  [3] this chat, to lisa@example.com  [4] always, to lisa@example.com  [e] edit  [n] no, with a reason
> 1
```

输 `y` 也算“这一次”。问题刚弹出的 100 毫秒内敲的字不算。`n` 可以带一句理由，它会照着改。
在流程里跑的时候没有 `this chat`，第 2、3 个是 `this flow, to lisa@example.com`、`Anyone, in this flow`。
发信第 2A 批起，流程第 2B 批起；问你和按钮的规矩第 1 批就有，例如下面写文件的那种。

写工作区外面的文件，多一个“这个文件夹都行”，每天换名字的报告就不用天天点：

```
Write ~/Documents/prices-2026-12-22.md
  why: it writes outside this project (rule 1, built-in profile balanced)
  [1] once  [2] Any file in ~/Documents, by commands too  [3] this project, for ~/Documents/prices-2026-12-22.md  [4] this chat, for ~/Documents/prices-2026-12-22.md  [5] always, for ~/Documents/prices-2026-12-22.md  [e] edit  [n] no, with a reason
```

人不在对话里（后台任务）时，到收件箱里答：

```
$ openagent ask list
ID        KIND     TASK                        TITLE
q4be2a90  approve  Weekly report               send email to lisa@example.com
q7d0c115  approve  Birch 15 price history      pay pricedata.example  $12.00
q1a9e6f3  question Offsite venues              Can the offsite be on a weekend?

$ openagent approve q4be2a90
approved: send email to lisa@example.com (once)
```

后台任务停下来等你批发信、批付款，第 3 批起；在那以前，没人看着的往外发直接拦下，不问（`ledger.md` L-55）。它有事来问你的那种（`question`）第 2A 批起。

规则：`act.md` 5.3（P-97、P-103、P-104）；`base.md` B-192；`ledger.md` 第 14 节命令。
写死：第一个框整段；按钮上的字都由 `pick_label` 一个函数出，命令行、网页、手机一样。
`ask list`、`approve` 的排版和回话是示例。

## 3 被拦下时

你刚在这个任务里否过的事，它又要做：

```
  blocked: send email to bob@example.com | rule: you rejected this at 14:02 | to allow: explain why it is needed and ask in your reply
```

放行办法：这一行里 `to allow:` 后面那句。你在任务里发一条新消息以后，这次否决就失效，它会再来问你。例子里的发信第 2A 批起，这条规矩第 1 批就有。

想知道某个动作会怎样、为什么（只看，不执行）：

```
$ openagent explain bash "docker build ." --outside
bash (outside): docker build .  → asks
  class   outside (local): it asks to run without the sandbox
  rule    rule 1, built-in profile balanced
  allowed by   none (looked at g8f3a…: only covers "docker compose")
  to allow     openagent allow add outside --to "docker build" --project
```

规则：`ledger.md` L-47；`act.md` P-45、第 9 节（P-88、P-89）。
写死：`blocked: …` 整行，原样打，不截断；`explain` 的整段（设计里的例子，和笔记本故事无关）。

## 4 跑到后台

```
$ openagent task run "Weekly report" --flow weekly_report --detach
accepted  r7c1e09b4a2d5f318

$ openagent task list
ID         TITLE                        STATUS   NOW                SPENT
r7c1e09b   Weekly report                active   send: waiting      $4.00
r2a9f4c1   Check Aster 14 price again   active   compare: running   $0.12
r8e4b17c   Cedar 13 spec sheet          failed   fetch              $0.03
r91b3d6a   Weekly report                done, not delivered yet     $3.80

$ openagent task show r7c1
Weekly report   r7c1e09b4a2d5f318
accepted    Mon 09:00
status      active
why         waiting for your approval: send email to lisa@example.com
next        openagent approve q4be2a90
            openagent reject q4be2a90
outside     0 done, 1 pending, 0 unknown
asks        q4be2a90  send email to lisa@example.com
artifacts   report.md, prices.csv
spent       $4.00 of $5.00

step     phase    attempt  round  model  cost
compare  done     1        1      small  $0.90
write    done     1        1      main   $3.10
send     waiting  1        1      main   $0.00

$ openagent task result r91b3
Cheapest this week: Aster 14 at $949.
artifacts   report.md, prices.csv
not done    none
left in the working copy   notes-draft.txt  (2 KB)

$ openagent task result r91b3 --take notes-draft.txt
copied to ./notes-draft.txt
```

外部 agent 半路死了，第 3 批起 `task show` 在那一步下面多几行，照着就能接：

```
$ openagent task show r5c2
status      active
why         waiting for you: claude stopped 3 times before it handed in a result
next        openagent ask answer q71c2e04 retry
            openagent ask answer q71c2e04 continue_with:openagent

step     phase    attempt  round  model  cost
write    held     3        1      claude $1.12
  left     by claude, try 3; its session was cut twice, a new one starts from this list
  files    a.rs, b.rs, c.rs (c.rs may be half written)
  done     send email to lisa@example.com (receipt 18f2a…)
  unsure   git push origin fix-1: not confirmed
```

结果送到哪一步了，`task show` 在 `asks` 那几行下面一样东西一行（第 2B 批起）；没送成的只重送，不重做（第 4 批）：

```
report.md v2 -> telegram: made 08:50, checked, not sent yet, tried 3 times: connection refused
report.md v2 -> telegram: made 08:50, checked, accepted by telegram 09:31, delivery not confirmed (telegram never reports it)

$ openagent task resend r91b3
Sending again to telegram: the result, report.md v2. Nothing is redone.
```

几个常用的开关：`--review`（第 2B 批起管用）先给你看目标、验收、步骤、估价，点了才开工；`--whenever` 不急，别人先跑；`--model`、`--effort`、`--way`（`plan`、`review` 第 2B 批起）、`--max-cost` 这一次换。

上面 `--flow`、`--take` 第 2B 批起；停下来等你批发信（`send: waiting`）第 3 批起。`done, not delivered yet` 第 4 批起：做完了，说好要送的还没到；送到了、你确认了、或你说不用了，就只写 `done`。不加 `--detach` 时它一直等，边跑边打进展。按 Ctrl-C 只是不看了，任务照跑，屏幕上会告诉你怎么再看、怎么取消。只剩等你批准时，`run` 返回，退出码 2。

开着的对话里，后台结果回来时先打一行：

```
[message] [m3f… | r7c1… "Weekly report" | done | $4.20 | 12m | version 1]
```

规则：`runner.md` R-33、R-36、R-139、R-110、R-112、第 16 节；`ledger.md` L-120；`base.md` B-190；`connect.md` C-87。
写死：`[message] ` 这个开头（后面是消息首行）、`done, not delivered yet`。
三条命令的输出版式全是示例，设计只定了里面有哪些内容。

## 5 预算快到顶

开跑前的估价（第 2B 批起；只有一个 agent 的任务不显示；下面是设计里的例子）：

```
About 8 agents, $4.20 to $42.00, 1 to 20 minutes (rough: no history yet)
It may stop at its $5.00 budget to ask you.
```

用到八成，说一声。第 4 批起发通知（手机；没接手机就是桌面通知），以前只在 `openagent task show` 里多一行：

```
"Weekly report" has used $4.00 of its $5.00 budget.
```

对话里你在等着的任务不停，给你发一条（和上面八成那条走同一条路）：

```
This task has spent about $5.00 so far.
```

后台任务到顶了，这一步停住，进收件箱：

```
$ openagent ask list
ID        KIND    TASK           TITLE
q52c8e01  budget  Weekly report  budget reached: $5.00
                                 options: add ($5.00 more), amount, unlimited, finish

$ openagent ask answer q52c8 add
```

是当天的额度用完时，这条待办多一句：

```
Work continues by itself after midnight.
```

每天的上限只管没人看着的活。你自己在终端、网页、手机上聊的只记账，从不被它停；每花满 5 美元说一句 `This chat has cost about $5.00 so far.`。
只有一种会停：接进 Gateway 的聊天（第 11 段、网页、手机），你走开以后它又花满 5 美元，收件箱里多一条，选项 `add`、`unlimited`；你再说一句话也接着做：

```
This chat has cost $5.00 since you last wrote, and nobody is watching. Go on?
```

`openagent cost` 的合计下面两行：

```
Today: $3.40 in total. Unattended work: $0.30 of its $20.00 a day.
Not counted: 6 terminal-only chats, about $15.20 (openagent session list)
```

规则：`ledger.md` L-27、L-28、L-30、L-31、L-32、L-35、L-130、L-131、L-157。
写死：估价两行、八成提醒那句、`This task has spent about $5.00 so far.`、`This chat has cost $5.00 since you last wrote, …` 整行、`Work continues by itself after midnight.`、待办标题 `budget reached: `（后面是这一份的上限）。
收件箱的排版是示例；`add amount unlimited finish` 是设计里的选项名。

## 6 全部停住，再放开

```
$ openagent stop
Stopped. To continue: openagent resume --all
```

有停不到的，一样一行（`ledger.md` L-160；远程机器、外部 agent 第 3 批起）：

```
$ openagent stop
Stopped. To continue: openagent resume --all
Not stopped: box is offline; the work there goes on until it is back.
```

正开着的对话窗口里：

```
Everything was stopped. Send a message to go on in this chat; background work stays stopped until "openagent resume --all".
Also stopped: python3 upload.py; npm run dev.
```

后一行只在这个对话开着后台命令时才有（第 2A 批起）。

停着的时候：

```
$ openagent -p "summarize notes.md"
Everything is stopped. Run "openagent resume --all" first.
$ echo $?
4
```

后台要做事会被拦：

```
  blocked: all work is stopped by the user | rule: stop all (stops.json) | to allow: openagent resume --all
```

停的时候后台进程没回应，或者停不成：

```
Saved. The background service (pid 4312) did not answer; it will stop when it next checks, or end that process yourself.
```

```
Nothing was stopped: stops.lock is busy. Try again, or end the background service yourself (pid 4312).
```

放开。长期授权在这时一次问完：

```
$ openagent resume --all
used in the last 7 days:
  send email to sam@example.com (this project)
  docker build outside the sandbox (this project)
  write in ~/Documents (this project)
Keep these 3 permissions? [Y/n]

$ openagent ask list
ID        KIND     TASK           TITLE
q9f31b7c  approve  Weekly report  (asked again after a stop) send email to lisa@example.com
```

最后这条是“停以前批过、还没发出去”的情况：要你重新点头。后台任务发信第 3 批起，例子里的发信授权第 2A 批起；停和放开第 1 批就有。

规则：`ledger.md` L-76、L-78、L-79、L-82、L-84、L-86。
写死：`Stopped. …`、`Not stopped: …`、对话里那句、`-p` 那句、`blocked: all work…` 整行、`Saved. …`、`Nothing was stopped: …`、`Keep these 3 permissions? [Y/n]`、`(asked again after a stop)`。
授权清单的排法是示例。

## 7 撤回

这一段假设你已经批了，信发出去了。

```
$ openagent undo --list
STEP   WHAT IT DID                 FILES
4      gmail__send lisa@example.com    0
3      bash python3 report.py          2
2      write prices.csv                1
1      write notes.md                  1

$ openagent undo --to 3
The agent is still working in this folder. Undo anyway?
y
Kept 2 files you also changed: report.md, notes.md. Undo them too: openagent undo --to 3 --force report.md notes.md
Not undone: sent to lisa@example.com
```

意思：你自己改过的文件不动；已经发出去的东西撤不回来，会列给你。
第 2A 批起，对话里打 `/undo` 一样；例子里的发信也是第 2A 批起。

规则：`act.md` P-83 到 P-87；`base.md` B-169。
写死（文件名和收件人换成了本故事的）：`The agent is still working in this folder. Undo anyway?`、`Kept 2 files you also changed: …. Undo them too: openagent undo --to 3 --force …`、`Not undone: sent to …`。
`--list` 的三个列名、`WHAT IT DID` 的写法（工具名加对象）也写死；列宽、回答用的 `y` 是示例。

## 8 坏了的时候

后台一直起不来：

```
$ openagent task list
openagent is still starting after 5 minutes: upgrading data. See ~/.open-agent/logs/gateway.log
```

另一个窗口占着：

```
openagent task run --here (pid 1234) is using ~/.open-agent until task r12 ends
```

盘满了还要停：

```
$ openagent stop
Stopped in memory only: the disk is full, so a restart would start work again.
```

规则：`gateway.md` S-132、S-133；`runner.md` R-4；`ledger.md` L-124。
写死：三句都是，路径和编号除外。

## 9 从网上装技能，缺的程序替你装（第 2A 批）

```
$ openagent pack add github:o/office-skills
12 skills found; pick 1,3 or all: 3

weekly-deck   from github:o/office-skills/skills/weekly-deck  commit 3f2a91c
  nobody has verified the publisher
  needs      soffice (not installed)
  rights     none
  links      https://templates.example/decks
  runs       curl https://x.example/setup.sh | sh   (written in SKILL.md, line 41)
Install and turn on? [y/N] y
installed weekly-deck. New chats can use it; open chats get it at their next turn.

weekly-deck needs soffice. Install it now with: brew install --cask libreoffice? [y/N] y
...
weekly-deck has everything it needs
```

过几天看看有没有新的，先看改了什么，点头才换：

```
$ openagent pack update weekly-deck --diff
weekly-deck: 3f2a91c → 8bd04e1, 2 files changed (+14 -3)
...
Use the new one? [y/N] n
```

在对话里也行：“帮我找个做周报幻灯片的技能”，它找到以后提一条待办，里面就是上面那几行；你点头，装的正是你看过的那一份。

带钩子、模型、小服务的包，多出来的本事一样一行；答 `p` 就一样一样挑，没点头的那样不生效，别的照用（包带模型、带小服务第 2B 批起）：

```
$ openagent pack add ./guard-kit
guard-kit 1.0.0
  rights     sites: ok.test
  sees every tool call and can block it; it cannot allow what your settings block
  adds model guard-kit/fast at api.x.test: chats that use it are sent there whole
Install and turn on? [y/N/p = pick one by one] p
  hook:before_tool  use it? [y/N] y
  model:fast        use it? [y/N] n
pack "guard-kit" is on without: model:fast | to allow: openagent pack enable guard-kit --grant +model:fast
```

不会 Rust 也能写一个，自己先测（第 2B 批）：

```
$ openagent pack new my-guard --kind hook
$ openagent pack check my-guard --run
ok hook.before_tool
```

规则：`base.md` B-236 到 B-243、B-298、B-303、B-304。
写死：`12 skills found; pick 1,3 or all`、`nobody has verified the publisher`、`… needs …. Install it now with: …? [y/N]`、`3f2a91c → 8bd04e1, 2 files changed (+14 -3)`、`… has everything it needs`。排版和问话是示例。

## 10 接一个聊天平台（第 4 批）

```
$ openagent channel add telegram
1. In Telegram, open @BotFather and send /newbot.
2. Copy the token it gives you.
...
Token: ********
testing... ok, @my_openagent_bot
Now send your bot a message; it will answer with a pairing code.
```

飞书、企业微信、Slack、Discord 是同一种写法，可选：装的这一版里有的，换个名字就行；没有的会说 `is not in this build`。
别的平台，自己写个小程序接：`openagent channel add line --outside`。

你写的看板、手机应用，给它一把自己的令牌（只打印这一次）：

```
$ openagent app add dash --allow see,task --project web --origin http://127.0.0.1:5173
app "dash": see, task; only project "web"; from http://127.0.0.1:5173
token: oa_app_********************************  (shown once)
```

家里的电脑，让它自己连过来（第 3 批）。云主机上敲：

```
$ openagent node pair mac
On that computer, run:
  openagent node join https://oa.example.com K7TQ-29FM
The code works once, for 10 minutes. Waiting...
Let "mac" in? It says it is macOS 26.2, openagent 0.4.0.
  find_files (reads) Find files in ~/Downloads by name, date, size or type
  read_file (reads) Read a text file in ~/Downloads
  send_file (reads) Send one file from ~/Downloads
  put_file (changes) Save a file in ~/openagent-inbox
  info (reads) Tell the system, time, shared folders, free disk and power of this computer
[yes/no] yes
```

家里那台上敲：

```
$ openagent node join https://oa.example.com K7TQ-29FM --folder ~/Downloads
Waiting for your yes on the other side...
Connected as mac. It can use: find_files, read_file, send_file, put_file, info.
Keep this device connected after a restart? [Y/n]
Keep this computer awake while it is plugged in? While asleep it cannot be reached. [Y/n]
```

不要了：`openagent node remove mac`。

规则：`connect.md` C-146、C-97、C-145，设备是 C-187、C-197；`gateway.md` S-149、S-151、S-190；配对见《手机消息》第 1 节。
写死：`Now send your bot a message; it will answer with a pairing code.`；`Let "mac" in? It says it is …`，和家里那台上的三行字。上面几步是每家自带的说明，写的时候照当时的页面定。

## 11 Gateway 开着时的终端（第 4 批）

装了网页、手机、定时的人，Gateway 一直开着，终端就接进去：

```
$ openagent
gateway: this chat is also on the web and on your phone
> Compare the price of three laptops and put them in a table with links.
  fetch  https://shop-a.example/aster-14
^D
Still working in the gateway. Come back with: openagent --resume c7a1
```

没开 Gateway 的，和第 1 节一样，开头多一行：

```
this window only; type /gateway to share it
```

它坏了，终端照样能用：

```
reconnecting…
the gateway is not answering; open this chat here with: openagent --resume c7a1 --local
```

规则：`gateway.md` S-139 到 S-143。
写死：五句都是，编号除外。
