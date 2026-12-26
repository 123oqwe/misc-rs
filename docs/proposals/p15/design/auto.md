# 触发、等待、流程（auto，字母 W）

## 0 一句话 {#auto-0}

你可以说“工作日八点查一遍”“降价告诉我”“等回信再往下做”，也可以把做过的事存成能改、能试跑、能发布的流程；断电不漏、不重，没事不花钱。

三件东西：**规则**说什么时候开工，**等待**说做到一半停下来等什么，**流程文件**说做什么。规则和等待认同一批事件。文中的代码行数都是估计；“怎么测”只点要紧的用例，全部在卡里。

## 条目对照

| 条目 | 在哪一节 | 卡 |
|---|---|---|
| GOAL-10 | 13 | W20、N05、N22 |
| TRG-01 | 2、3 | W05、W06、W07、W25 |
| TRG-02 | 4.1 | W08 |
| TRG-03 | 4.2 | W09 |
| TRG-04 | 4.3、6、8.2 | W02、W10 |
| TRG-05 | 5 | W08、W23 |
| TRG-06 | 1、7 | W05、W13、W24 |
| TRG-07 | 6 | W11、W25、W26 |
| TRG-08 | 6、14 | W11、W22 |
| TRG-09 | 4.3 | W10 |
| WAIT-01 | 8.1 | W02 |
| WAIT-02 | 8.2 | W01、W02、W21 |
| WAIT-03 | 8.3 | W01、W02、W21 |
| WF-01 | 9 | W03、W18 |
| WF-02 | 10 | W15、W16 |
| WF-03 | 11.1 | W04、W17 |
| WF-04 | 11.2 | W04 |
| WF-05 | 11.3 | W16、W17 |
| WF-06 | 12 | W17、W19 |
| WF-07 | 12 | W15、W19 |

## 1 一条规则长什么样 {#auto-1}

**做完是什么样**：什么时候、看什么、做什么、到什么时候为止，都在一份看得懂的 TOML 里。

**怎么做**

```toml
name = "price_watch"
[[when]]                       # 可以写几个
every = "1h"
active = "08:00-23:00"         # 活动时段，可省
[look]                         # 先便宜地看一眼，可省
tool = "fetch"
args = { url = "https://shop.example/item/42" }
find = 'Price: \$([0-9.]+)'
when = { ref = "inputs.now", lt = "{{inputs.last}}" }
[do]                           # 五选一
notify = "Price is {{inputs.now}} (was {{inputs.last}})"
[end]                          # 什么时候算完，可省
at = "2027-03-01"
times = 3
```

| `when` 里写 | 意思 |
|---|---|
| `at` / `after` | 到某一刻一次 / 多久以后一次（`"0m"` 就是立即）；登记时换成 UTC 毫秒存着 |
| `every`（可带 `from` `pace`） | 每隔多久；从 `from`（默认登记那一刻）数格子，不看上次几点做完 |
| `cron`（带 `tz`） | 五段，墙上的钟 |
| `event = ["task.failed"]`、`mention = ["falcon"]` | 里面发生的事、有人提到（4.1） |
| `hook = "ci"` | 外面发来的通知（4.2） |
| `file = ["inbox/**"]`、`feed = "github/issues"` | 文件变了、按游标去拉（4.3；`feed` 可带 `poll`，W-30） |

前三行是时间类。别的都能再写 `if = {条件}`，写法同约定 5.2。

`do` 五选一：`flow`（跑发布过的流程，带 `inputs`）、`goal`（一句话目标，等于 `task run`，能带 `out`，见 W-102）、`say = { session, text }`（给某个会话发一句话，`timer` 默认用它）、`notify`（只告诉你，不叫模型）、`wake = "<信号名>"`（叫醒等这个信号的步骤，第 8 节）。

`flow`、`goal` 旁边还能写 `whenever = true`（W-115）、`again = "last"`（W-124）。其余的键：`object version order settle gap own per_hour`（第 5 节）、`catch_up`（第 3 节）、`tell mute_until`（第 7 节）、`root`，以及和步骤一样的 `model effort role agent tools preset usd time never`。

- W-1 `{{…}}` 用 `agent_flow::value::render` 换，根只有 `inputs`：`event`、`slot`（计划的时刻）、`late_ms`、`now` `last`（第 6 节）、`note`（小本子）。换进来的内容不再当模板（F-17）。
- W-2 **做什么只由规则定**：`do` 的种类、流程名、会话、角色、工具、目录不许写 `{{…}}`，写了报 `do.flow: must be a fixed name; event content cannot choose what runs`。`inputs goal say notify wake` 里可以写，任务带上事件的完整 `Label`（第 4 节），外来内容加 `external`。进 `goal`、`say` 的包成资料（`route.md` M-175），模型知道那是来信里的字，不是你的要求；`inputs` 原样当参数，用到提示词里时再包；`notify`、`wake` 只是给你看的字、一把钥匙，原样。
- W-3 时间类最短 1 分钟，再短报 `every: the shortest interval is 1m; use a loop step, or set [auto] min_every`。
- W-4 最多 8 个 `when`，`do` 正好一个。毛病一次列全。`feed` 没有这个来源的当场报，连能用的一起列出来：`when[0].feed: no feed "github/prs"; feeds you can use: github/issues, github/prs:<owner/repo>`；条件、`{{…}}` 里点到 `inputs.event.body.` 后面没有的那一格，也报：`google/gmail_inbox has no field "thread"; it has: id, threadId, labelIds`。能用的来源、各有哪几格，由调用方拿 `connect::streams`、`takes`、`fields` 传进来；流没写有哪几格的不查。理由：名字打错一个字母，登记照样成功，头一天什么都没发生，你以为它在盯。毛病的 `at` 是键路径（`do.flow`），写出来是 `<at>: <msg>`；`msg` 自己已经用那个键名开头的（`every: …`、`cron: …`、`at: …`），只写 `msg`。
- W-102 `goal` 旁边能写 `out`（写法同步骤的 `out`），规定这次要交回哪几个字段；开任务时放进 `What::Goal` 的 `out`。写了 `end.when` 就必须写，登记时查 `inputs.result.*` 的每条路径都在 `out` 里：`end.when: inputs.result.coverage is not in do.out; add it there`。`do` 是 `flow` 的，查那条流程的 `output`，它没写 `out` 就只提醒。理由：没有格式，结果只是一段话，条件永远取不到值。
- W-127 **`never = ["pay"]`：这条规则开出来的任务不许做哪几类**（`act.md` 2.1 的名字）。放进 `NewRun.who.never`，任务的每个会话、每层子任务都带 `never:<类别>`（`runner.md` R-128），收工时另查一遍（`verify.md` V-92）。流程文件写在 `[defaults]`（每一步都管，子流程里的也管）或某一步上，编译进 `who.never`；都写了的合起来。类别写错当场报，`do.never: ` 或 `steps.<步>.never: ` 后面接 `team.md` A-89 那句；`do` 不开任务的写了，报 `do.never: only flow and goal start a task`。理由：规则、流程开的任务没有你那句原话可抽，不写在这里，每天那一次身上就没有这条禁令。
- W-138 **到没到，量出来才算。** `[end]` 能写 `checks`，写法同步骤的 `checks`，用现成的那些（`command`、`tests`、`numbers_match`、`review`……，`verify.md` 4.1），只配 `do.goal`：

```toml
end = { when = { ref = "inputs.result.coverage", ge = 80 }, checks = [{ use = "command", run = "python3 cov.py --min 80" }], times = 20 }
```

  - 怎么跑：和 `out` 一样放进 `What::Goal`（多一个 `end: Vec<CheckSpec>`），跟到最后一步上，一律 `required = false`，`id` 前面加 `end.`（`end.command`）。先收下再想怎么做的（`runner.md` R-146），换图时 `main` 上 `end.` 开头的几条搬到新图的最后一步。没过不返工、不停下来问你：今晚没到，是明晚接着做的事。那一步本来该补的 `auto` 照补。钱记在这个任务里。
  - 达到 = 任务是 `done`，`end.when` 成立（写了的话），`verify::last` 里 `end.` 开头的每一条都是 `pass`。`unknown`（缺程序、没登录）不算达到。
  - 没达到的，`on_ended` 在同一个事务里把没过的几条写进小本子的 `end`（`id` 和 `note`，一共最多 2000 字节，从那里截断），下一次的提示词在 `note` 后面加一段 `Checked after the last run, not there yet:`，一行一条；达到了、启用时清掉。数从检查的 `note` 里来：`command` 没过，`note` 就是退出码加它打印的末尾，所以命令要把量出来的数打印出来。
  - `do.flow` 的写了就报 `end.checks: only with do.goal; in a flow, measure it in a tool step and return it in the flow's output`。理由：流程里的 `tool` 步骤本来就是程序跑的，`end.when` 读它的输出就是量出来的。
  - 断电：检查和结论照 V-11，写小本子和改规则在 `on_ended` 那个事务里，要么都有要么都没有。理由：原来只看它自己交上来的数，写个 85，规则就结束，没有人去量一遍。
- W-139 **agent 替你登记“做到为止”的，必须带一条检查。** 会话登记、改规则（`By::Session`），`do` 是 `goal`、`end.when` 又读 `inputs.result.*` 的，没有 `end.checks` 就报 `end.checks: add a check that measures it, e.g. { use = "command", run = "<a command that exits 0 only when it is done>" }; if no command can tell, use { use = "review", criteria = ["<the user's own words>"] }`。没有能跑的命令，就拿你的原话当标准，由另一个模型看。你自己 `trigger add` 的不拦，登记时提醒一句 `end.when only reads what the agent reports; add end.checks to have it measured`。`timer` 工具 `rule` 的说明多一句 `For "keep going until …", add end.checks that measures it.`。理由：你不会去写检查，它替你写规则时顺手就能写。
- W-115 `whenever = true` 是“不急，让别的先”：存进 `NewRun.whenever`，开出来的任务 `priority` 是 2；没写是假，`priority` 是 1。每晚的摘要、整理用它。命令行是 `trigger add --whenever`。`do` 不开任务的写了就报 `do.whenever: only flow and goal start a task`。
- W-124（批 4）**`again = "last"`：接着上一次那个任务，只重做变了的。** 写在 `flow`、`goal` 旁边。到点不新开任务，对这条规则上一次做完的那个走 `project resume`（`memory.md` 7.2，直接 `go`）：核一遍出处，依据变了的步骤和它们的下游重来，别的结果连编号原样留着。例：每天比 20 家的报价，今天只有一家变了，就重做那一家和汇总。
  - “上一次”是 `firings` 里这条规则最新一行 `done`、又有 `run` 的。下面有一样不成立就照常新开：有这么一行；那个任务是 `done`（`incomplete` `failed` `canceled` 都算没做成）；它的历史还在（`trimmed_ms` 空）；没有一步的尝试号过了 900（最多 999，`flow.md` F-111：每小时一次的规则约 37 天到，那天从头做一遍）；那一行的 `rev` 等于规则现在的；`do.flow` 的，`runs.flow_version` 是最新发布的那版。上一次还没做完，就是同一对象有一份在跑，照 W-34、W-35 排着；不是规则、是你自己又把它打开了的，这一行留着，60 秒后再看。
  - 这一回里**只读的 `tool` 步骤再跑一遍**（`resume` 的 `look`，`memory.md` 7.2 第 3 步；自己的出处核过、判成没变的那步不跑：真网页天天有日期、库存在变，重跑一遍下游就全变了；来源已经没了的那步不跑，没跑成的用昨天那份，这两种写进缺口，任务照样 `done`，明天照样接着它）：列清单、取报价不调模型，也只有它们看得见“多了一家”。交回来和上次一样的，下游照 F-80 直接沿用；清单多一项少一项，`map` 照 F-61 只动那一项。所以要分开重做的，写成“工具取、模型看”两步的 `map`。
  - 这一回没有一个模型步骤重来，这一行的 `why` 记 `no change`，有来源没了的记 `no change; source gone: <出处>`；`tell` 没写的默认是 `change`（W-52）：没变化不打扰，只有这句和上一行的 `why` 不一样、又有来源没了时告诉你一次。钱照 L-29 重新给满一份，和新开一个任务一样多，前几天没花完的不攒。
  - 两种当场拒：和 `[look]` 一起写，`do.again: [look] already decides whether to run; use one of them`；`when` 里有事件类的，`do.again: only for schedules; an event starts its own task`。理由：事件的内容是新任务的材料，老任务里没有位置放。
  - `flow` 工具的 `guide`、`timer` 工具 `rule` 的说明各加一句：`For the same check every day, add again = "last": only what changed is done again.`。理由：你说“每天查、只重算变了的”，写规则的是模型，它不知道有这个键就等于没有。
  - 理由：每次都开新任务，昨天核过的 19 家今天照样全价再核一遍；`[look]` 只答得出整条变没变，答不出是哪一家。做法和你第二天说“继续”是同一条路，不另造。

状态：新建是 `on`（要你点头的，点以前库里没有它，W-105）；停用、频率或跳数超了 → `off`，`off_by` 记是谁停的；到期、次数满、达到结束条件（带检查时按 W-138 整体判）、一次性的做完 → `ended`；`off` `ended` 启用后从现在算起；删除是 `deleted`，留 30 天，能找回来。

```sql
CREATE TABLE triggers (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, spec TEXT NOT NULL, rev INTEGER NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('on','off','ended','deleted')), why TEXT, by TEXT NOT NULL, off_by TEXT, flow TEXT,
  origin TEXT NOT NULL,         -- 登记那一刻的 {root, path, bound, labels, owner, quote, session}，W-51
  since_seq INTEGER NOT NULL, next_ms INTEGER, step_ms INTEGER, runs INTEGER NOT NULL DEFAULT 0, at_ms INTEGER NOT NULL) STRICT;
CREATE UNIQUE INDEX triggers_name ON triggers (name) WHERE state <> 'deleted';
CREATE INDEX triggers_due ON triggers (next_ms) WHERE state = 'on' AND next_ms IS NOT NULL;
CREATE TABLE firings (          -- 每次触发一行，没做的也有
  trigger TEXT NOT NULL, slot TEXT NOT NULL, rev INTEGER NOT NULL, object TEXT NOT NULL, ord TEXT, source TEXT NOT NULL, arrival TEXT,
  state TEXT NOT NULL CHECK (state IN ('queued','running','done','skipped')), why TEXT, run TEXT, by_run TEXT, hops INTEGER NOT NULL,
  first_ms INTEGER NOT NULL, start_ms INTEGER NOT NULL, at_ms INTEGER NOT NULL /* 上次改状态的时刻 */,
  own_ms INTEGER NOT NULL /* 算哪时候的事，W-135 */, PRIMARY KEY (trigger, slot)) STRICT;
CREATE UNIQUE INDEX firings_running ON firings (trigger, object) WHERE state = 'running';
CREATE UNIQUE INDEX firings_queued ON firings (trigger, object) WHERE state = 'queued';
CREATE INDEX firings_ready ON firings (start_ms) WHERE state = 'queued';
CREATE INDEX firings_run ON firings (run) WHERE run IS NOT NULL;
CREATE TABLE arrivals (         -- 外面来的，先落这里再办
  id TEXT PRIMARY KEY, seq INTEGER NOT NULL, source TEXT NOT NULL, dedupe TEXT NOT NULL, digest TEXT NOT NULL, key TEXT,
  subject TEXT, body TEXT, at_ms INTEGER NOT NULL, old INTEGER NOT NULL DEFAULT 0 /* 开始盯以前就有的，W-29 */, when_ms INTEGER /* 它自己的时刻，换成本机的钟（connect.md C-43）；没写的空 */, their_ms INTEGER /* 同一刻，对方的钟 */, actor TEXT /* 谁说的 */, link TEXT, UNIQUE (source, dedupe)) STRICT;   -- body 空 = 过了 7 天清掉了
CREATE INDEX arrivals_key ON arrivals (source, key, seq);
CREATE TABLE seen_files (       -- 看着的文件，一个一行（W-28）；owner 是规则或等待的编号；path 空着的那行写第一份是几点记的
  owner TEXT NOT NULL, path TEXT NOT NULL, len INTEGER NOT NULL, mtime_ms INTEGER NOT NULL, PRIMARY KEY (owner, path)) STRICT, WITHOUT ROWID;
```

**为什么**：“周期检查”“条件成立才触发”不另设种类，都是时间加 `look`。规则存库不存文件：下次时刻、次数会变。“同一对象最多一份在跑、一份在排”交给两个唯一索引守。

**现有代码**：旧规格的 `timers` 表只在纸上（`docs/04-spec/15-phase3.md:158`）。

**套用还是自己写**：自己写约 250 行。

**怎么测**（`trigger_rule.rs`）：`every_when_parses`（上表每行一例）；出错 `all_problems_at_once`、`event_cannot_pick_flow`；断电见第 3 节、`unknown_kind_in_never_is_named`；不许误伤 `water_reminder_is_three_keys`、`goal_without_end_when_needs_no_out`。

## 2 时间 {#auto-2}

**做完是什么样**：夏令时、合盖、改表，结果都说得清；建好就告诉你后面五次是哪几点。

**怎么做**

```rust
// trigger/time.rs，纯函数
pub fn next_after(w: &TimeWhen, after_ms: u64) -> Option<u64>;      // 严格大于
pub fn last_until(w: &TimeWhen, now_ms: u64) -> Option<u64>;         // 不大于 now 的最近一次
pub fn preview(rule: &Rule, now_ms: u64, n: usize) -> Vec<Shot>;     // Shot { utc: String /* 2026-12-22 14:30 */, local: String, note: Option<String> }
pub fn zone(tz: Option<&str>, here: Option<&str>) -> Result<String, String>;   // 这四个由 rule::parse 调：W-9
pub fn at_ms(text: &str, tz: &str, now_ms: u64) -> Result<u64, String>;        // W-8
pub fn cron_ok(expr: &str, tz: &str, now_ms: u64) -> Result<(), String>;       // W-5、W-11；rule::load 也问它
pub fn again(w: &TimeWhen, stored_ms: u64, now_ms: u64) -> u64;                // W-13 重算
pub fn turned_back(seen_ms: u64, now_ms: u64) -> bool;                         // 往回拨了 10 秒以上（含）
```

- W-5 cron：正好 5 段，只许 `* , - /`、数字；月和周几另许 `JAN`–`DEC`、`SUN`–`SAT`。别的先报 `cron: unsupported 'L' in the day field; use numbers, names, * , - /`，再交给 `croner`：`seconds(Disallowed).year(Disallowed).dom_and_dow(false).fixed_time_rule(NoWildcard)`。月内日和周几都写了取并集；周日写 0 或 7。
- W-6 **cron 说的是墙上的钟**：没有的时刻不跑，出现两次的只跑第一次。`croner` 给出一个时刻后再看两眼：`is_time_matching` 为假（它把春天缺的 02:30 挪到了 03:00）就跳过；墙上时刻有两个而它是后一个，也跳过，接着往后找。
- W-7 **every 说的是过了多久**：第 k 次 = `from + k × every`，夏令时不影响。
- W-8 `at` 没带时区就按 `tz`；落在春天缺的那一小时 → `at: 2027-03-14T02:30 does not exist in America/New_York`；秋天重复的取第一次；已经过去 → `at: that time has passed (3 minutes ago)`。
- W-9 `tz` 只认 IANA 名字，错了报 `unknown time zone 'EST5'; use a name like America/New_York`。没写就取这台机器的，**写死在规则里**，人出差不变；取不到就要求你写。
- W-10 `active` 按 `tz` 算，可以跨午夜。时间类落在外面的当作不存在；事件类排着，到时段再办。
- W-11 永远不会到的（2 月 30 日）登记时拒：`cron: this schedule never happens`。
- W-12 预览每行给本地时间和 UTC，夏令时附一句 `Sun 2027-03-14 02:30 skipped: clocks jump forward`；`*/30 * * * *` 这种提示 `for a fixed gap use every = "30m"`。跳过的那句写在它后面那一次的 `note` 里，提示写在第一行的 `note` 里。
- W-13 开机时，以及发现时钟往回拨了 10 秒以上时，每条时间规则 `next_ms = min(next_ms, next_after(now))`（写了 `pace` 的，后一项是 `now + max`）。重过的那段每个格子都记过，插不进第二行，不会重发。认开机：`pack_data` 的 `auto/boot` 和 `boot` 流最新一条 `started` 的号不一样；上一次看到的钟只留在内存里（进程里照数据目录分的一张表），不写库，不然每一轮都写一行。

**为什么**：秋天只取第一次，`*/30` 会空一小时；要不间断的该用 `every`。

**现有代码**：时钟用 `crates/agent-runtime/src/runtime.rs:37` 的 `Clock`。

**套用还是自己写**：`croner` 5.1.0 加 `jiff`。`croner`（https://github.com/Hexagon/croner-rust ）会把春天那次挪后，和条目不一样，所以有 W-6。包一层约 220 行。它再改规矩、把固定用例弄红了，就在 `jiff` 上自己写，约 150 行。

**怎么测**（`trigger_time.rs`，期望值写死）：`ny_spring_0230_skipped`：2027-03-14 不跑，下一次是 15 日 06:30 UTC；`ny_fall_0130_first_only`：2027-11-07 只有 05:30 UTC；`clock_back_one_hour_no_repeat`。只算不写，没有断电。不许误伤：`active_across_midnight`。

## 3 到点、开工、收尾 {#auto-3}

**做完是什么样**：“这个点触发过”和“建了任务”要么都在，要么都不在。睡了一夜只补一次。每天都做的活，只重做变了的。

**怎么做**

```rust
// trigger/fire.rs。都在调用方的事务里，只碰库
pub fn sweep(tx: &mut Tx) -> Result<Option<u64>, DbError>;   // R-39 每轮调
pub fn on_ended(tx: &mut Tx, run: &RunId) -> Result<(), DbError>;   // R-19 任务结束时调
pub fn enqueue(tx: &mut Tx, rule: &Row, hit: Hit) -> Result<(), DbError>;
pub struct Row { pub id: String, pub rev: u32, pub state: String, pub by: String, pub origin: Json, pub since_seq: u64, pub next_ms: Option<u64>, pub runs: u32, pub rule: Rule }   // triggers 的一行
pub enum Hit<'a> { Time { at_ms: u64, why: Option<String> /* merged 11 missed times… */ }, Ev(&'a Ev) }
pub fn turn_off(tx: &mut Tx, rule: &Row, why: &str, ask: Option<&str> /* 待办的标题；空 = 不问，W-113 */) -> Result<(), DbError>;
pub fn prune(tx: &mut Tx) -> Result<u32, DbError>;   // W-18，删了几行
```

`sweep` 一轮三段，各最多 100 条，每条包一层 `Tx::scoped`（约定 6.3）：

1. **里面的事件**：从 `events` 游标往后读（4.1）。
2. **到点的规则**：`state = 'on' AND next_ms <= now`。取 `s = last_until(now)`，编号 `t:<s>`；中间漏的不逐个补，记在 `why`：`merged 11 missed times since 02:05`。`now − s` 超过 `catch_up`（不到 1 分钟的不算晚，写 `"0"` 也一样：到点以后总要几毫秒才轮到）→ 记 `skipped: too late`；总停中 → `skipped: stopped`（只有 `flow:<名>` 那条盖住的不在这里挡，照常 `enqueue`，由 `release` 写明是哪条流程停着，W-82）；否则 `enqueue`。不管插没插进去，同一个事务里 `next_ms = next_after(now)`，写了 `end.at` 的，它也算一个到点，到了改成 `ended`。
3. **排着的**：`queued` 而且 `start_ms <= now`、同一对象没有在跑的 → `release`。

`release` 依次查，再动手：`do.flow` 的先调一次 `flow_file::get`（自动发布在这里发生，会换掉规则，W-84；它说停用着的，记 `skipped: flow 'x' is disabled`，到此为止）→ 规则还是 `on` 而且 `rev` 没变（不然 `skipped: rule changed`）→ 总停（时间类记 `skipped: stopped`；事件类往后推 60 秒，放开后接着办）→ 活动时段 → 然后：

- `flow` `goal`：`task::create(tx, new, from: Origin)`（`runner.md` 第 4 节）。`NewRun` 放 `request_id = "trg:<规则>:<slot>"`、规则里的 `who limits root env whenever`；`Origin` 放 `by`（规则存的）、`cause = Trigger{rule, slot}`、`hops`（W-38）、`priority = 1`，`owner labels bound` 照 W-51。同一个事务里这一行改成 `running`，记下 `run`。写了 `again` 又接得上的不 `create`，照 W-125。建不起来 → `skipped: cannot start: <原因>`，告诉你一次。回 `NotLoaded`（这个项目还没装过，R-151）不算建不起来：这一条退回，行还是 `queued`、`start_ms` 不动，装好后紧接着的下一轮再办。
- `say`：`message::post`（`Kind::Note`，去重键也是 `trg:<规则>:<slot>`）；`notify`：`channel::tell`，去重键 `trg:<规则>:<slot>`；`wake`：先落一行 `arrivals`（`source = signal`，`key` 是信号名，去重编号 `<规则>:<slot>`），再 `offer`，所以后开的等待也接得住（W-57 ④）。这三种写完就是 `done`，晚了 10 分钟以上的末尾加 `(planned 08:00)`。
- 真做一次 `runs + 1`（看了没变化的不算），够 `end.times` 就 `ended`：开了任务的在 `on_ended` 里数，别的在这里数。

`on_ended`：按 `run` 找到那一行（`again` 的，一个任务有好几行：先找 `running` 的，没有才取最新的）。已经是 `done` 的（任务被 `retry`、放回去又做完一次）只改 `why`：`runs` 不加，`stall` 不比，`tell` 不说，一个任务只算一次；上次没成、这次成了的，才照样当场做看到的变化，照 W-43 写 `seen` `met`。别的改成 `done`，`why` 记任务状态；更新小本子和下次间隔（第 6 节）；带 `[look]` 的 `notify say wake` 看到变化，当场做（W-40）；**这之后**才数次数，看 `end.times`，任务是 `done` 的再看 `end.when`、`end.checks`（W-138），改 `ended`；按 `tell` 决定说不说，键照 `connect.md` C-89（带着结束那条事件的 `seq`，天天重开的每天说得出）；把同一对象排着的那行 `start_ms` 改成现在，下一轮 `sweep` 会办（这里不建任务）。

- W-14 `catch_up` 默认 `"7d"`，`"0"` 是从不补。只补最近的一次。
- W-135 **离开太久，攒下的事件合成一句。** 事件类（`event hook feed file`）也用 `catch_up`：回来那一刻减去这一行的 `own_ms`，超过它的，`release` 不开工，那一行记 `skipped: missed while away`；没超过的照常一件件办。两个时刻从 `boot/shifted` 取（开机、合盖醒来都写它，`runner.md` R-85、R-93）：回来是最后一条的 `at_ms`；离开是那以前一天里最长那一次的 `at_ms − slept_ms`（刚回来又重启一次，离开不会变成一分钟前）；一条都没有就是没离开过。
  - **`own_ms` 由 `enqueue` 定死，以后不改**，平常就是进库的时刻（`Ev.at_ms`），不看它自己写的时间。只有**回来以后头一遍带进来的那一批**，`trigger::watch` 才填 `Ev.away_ms`；填了的，规则的 `order` 读得成时间就取 `order`，不然取 `away_ms`；取来的比离开那一刻还早，就算成离开那一刻。理由：邮箱的登录过期了 8 天，那 8 天你天天在用，只在晚上合盖，修好以后头一遍拉进来的不该说成你离开了 8 天、一封都不办；真离开过那么久的，离开那一刻本来就那么早。这以后进来的一律照常办，再旧也开工。
    - 拉取：`cursors.at_ms` 早于回来那一刻的流，从这一次到拉到头（`batch.more` 是假）都算头一遍，`away_ms` 填那个 `at_ms`，就是离开以前最后一次拉到头。拉到头才改它（`connect.md` C-42），所以断在两页中间，重开还认得是头一遍。
    - 文件：每个根目录回来以后头一遍扫到的，`away_ms` 填修改时间；早于离开那一刻的（挪进来、解压出来的，W-28）和删掉的填现在；一个事件有几个文件，取最晚的。扫到了、还没落库就断电的那几个，重开后照平常办：会多做，不会漏。
    - 理由：拖、`mv`、解压都留着原来的修改时间。一律拿它比，开着机拖进去一份上个月的合同，不开工，还说你离开过。
  - 一条规则 60 秒没有再多出这样的行，发一条 `channel::tell`。数的是上次说过以后新跳过的（`at_ms` 晚于小本子的 `told_ms`），键 `trg:<规则>:away:<其中最早那行的 at_ms>`，同一个事务里把 `told_ms` 写成现在；天数取算离开的那一次的 `slept_ms`，四舍五入到整天、最少写 1：`You were away for 10 days. Rule 'mail_in' missed 34 events older than 7 days and did not run for them. To run them now: openagent trigger run mail_in --missed`。没有错过的不发。
  - `trigger run <名> --missed` 把这些行改回 `queued`、`own_ms` 改成现在（不然又被跳过），照平常一件件办，同一对象只办最新那件（W-35）；打印 `Running 34 missed events.`，正文已经清掉的（W-26）补不了，再加一句 `5 more can no longer be run: their content was cleaned after 7 days.`；没有可补的打印 `nothing missed`，退出码 0。
  - 比的是**回来那一刻**，不是现在：一直开着机、排在长活后面等了两天的，不算离开。断电：一行一行在 `sweep` 的事务里改，重来结果一样；说没说过记在 `told_ms`，那句话只发一次。
  - 理由：出差十天回来，信箱里 300 封各开一份任务，一个早上花掉一个月的钱，多半已经过时。
- W-15 某条规则报错：`Tx::scoped` 只退它写的，`tx.skipped` 记下，`next_ms`（或 `start_ms`）改成 60 秒后，别的照办；连着坏 3 次会告诉你（R-154）。开机时和每小时，给 `running` 而任务早已结束的行补办一次 `on_ended`；`run` 还空着的不归这里（W-125）。
- W-125（批 4）**`again` 怎么接上，断电也只接一次**（`trigger/again.rs`）。核出处要上网，不能放在 `sweep` 的事务里，所以分两半：① `release` 只把这一行改成 `running`，`run` 空着，`why = again <任务>`；② 提交以后 `trigger::watch` 看到这样的行，在事务外调 `project::resume(core, &Resume { run, go: true, look: true, .. }, also)`，它第 5 步那个事务里顺带调 `also(tx, &went)`：任务重开了，就填上 `run`、清空 `why`；一步都不用重来，就直接收成 `done`、`why = no change`，规则的 `runs` 不加。任务重开和“这次触发是它”同一次提交，断在哪都是要么都有要么都没有；重开以后看到 `run` 空着的，从 ② 再来。**接上以前也算有活**：`trigger::pending(rd: &Reader) -> Result<bool, DbError>` 答有没有 `running` 而 `run` 空着的行；“办完就退”和“现在能不能停”（`runner.md` R-170 ③、R-171 的 `work`）都问它，不然 `--once` 在 ① 和 ② 中间就退了，那天的报告晚一天。出错：有的出处没核到，照 7.2 第 2 步算没变、写进缺口；`resume` 整个报错，这一行退回 `queued`，60 秒后再来，连着坏 3 次照 W-15 告诉你。理由：在 `sweep` 里等 60 秒，别的规则全被拖住。
- W-16 `sweep` 返回最早的 `next_ms`、`start_ms`，**不算**被同一对象挡着的；那些由 `on_ended` 叫醒。
- W-17 周期规则不因为一次没做成就停；连着失败每天最多说一次。
- W-18 `firings` 留 90 天，每条规则至少留最近 50 行。
- W-112 **连着几次一样就停**：`on_ended` 把这次的 `inputs.result` 和上次的比，连着 3 次（`end.stall` 可改，0 是关掉）一字不差（写了 `end.checks` 的，连每条的结论和 `note` 一起比：交的话一样、量出来的数在动，不算原地不动），就停用，`why` 记 `no progress in 3 runs`，照 W-113 问你。只管写了 `end.when` 或 `end.stall` 的；交 `no_change` 的那次不算，不加也不清零。次数和上次的摘要放小本子的 `stall`，启用时清掉。理由：原地不动是白花钱；每天报“一切正常”的本来就该一样。
- W-113 **系统停掉、要你定的**（W-112、W-38 第 5 条）：停用的同一个事务里 `approve::propose`，命令是 `trigger enable <名>`，带停用以后的 `rev`，`extra` 带标题 `Rule 'coverage_80' is off: no progress in 3 runs.`、两个按钮的字（`Keep it running`、`Leave it off`）和最近几次的结果。待办会通知你，不另发。点第一个，从现在算起启用；点第二个、没人理，就停着，不删。你已经自己启用了的，再点也没有坏处。规则后来又被改过、不是你自己改的（`rev` 对不上），点了不启用：照现在的全文另提一条，旧的那条作废（`ledger.md` L-114）；已经删掉的不另提，只作废。理由：只停不问，你会以为它还在跑。
- W-114 **存着的规则读不懂了，点名说，不悄悄跳过**：开机第一轮 `sweep`，重算 `next_ms`（W-13）以前，把 `on` 的规则各读一遍，只查**读不读得懂**：`parse`、cron 的写法、时区名。时刻过没过（W-8）、文件几个（W-28）、流程岗位连接在不在，都不在这里查：关机时过了点的 `at` 要照 W-14 补。升级后读不懂的当场停：`state = off`、`off_by = system`、`why = cannot read: <毛病>`，排着的作废，发一条通知：`Rule 'weekly' was turned off: this version cannot read it (<毛病>). Fix it: openagent trigger edit weekly <file>, then openagent trigger enable weekly`。没改好就启用，报同一个毛病。理由：`croner` 换过规矩，再换一次，规则会一声不响地不跑。

**为什么**：补跑给 7 天：笔记本周五合上、周一打开，周报该补。OpenClaw 出过漏跑没人知道的事（https://github.com/openclaw/openclaw/issues/179927 ），所以每次触发必有一行。

**现有代码**：没有；“过期的定时只补发一次”（`docs/04-spec/15-phase3.md:162`）照留。

**套用还是自己写**：自己写约 400 行。没查到能和我们的事务同一次提交的库。

**怎么测**（`trigger_fire.rs`，假时钟）：`five_min_rule_offline_60_min_runs_once`；`missed_one_shot_is_caught_up_not_turned_off`；`one_bad_rule_does_not_block_99`；`stored_cron_that_stops_parsing_is_reported`；`retried_task_of_a_rule_counts_once`。断电（`crash_trigger.rs`）：提交前断，什么都没写，再做一遍；提交后断，任务已在库里；每个 `slot` 最多一个任务，带种子随机跑 200 次。不许误伤：`failed_run_does_not_stop_the_rule`、`weekly_report_runs_after_long_weekend`。

## 4 事件从哪来 {#auto-4}

所有来源变成同一种事件，用同一个函数。以下规则同样适用于拉取补录、早到、重试和重启后的重放。

- **先验签，再保护内容。** 需要签名时只在受信入口用原始字节验签。解析后，在提取字段、去重、记日志和写库前按 `base.md` B-35 检查正文、链接及元数据。宿主把识别结果和来源的完整 `Label` 用 `labels::join` 合并，`external` 只表示是否来自外部。外部传来的同名字段没有授权作用。凭证只留安全视图，编号、键、摘要和错误也不留原值或短码散列。匹配必须用到被遮字段，或受影响事件缺少安全稳定编号而 W-23 无法可靠去重时，拒收并提示补安全编号或改匹配字段。普通事件的去重不变。
- G07 在 W05 的 `Vars`、`Filled` 各加 `pub label: Label`，旧 `external` 只是投影。W08 的 `Ev.label` 由 W07 入队、解封后带到 `Vars.label`、`Filled.label`、`Origin.labels` 和各条通知，模板没引用正文也一样。禁止用外来 JSON 填受信字段。
- **存储和交付。** `land` 在原有 `arrivals.body` 存前缀 `L1`、换行和 JSON 数组 `[Label, 安全正文]`。前缀在 JSON 外，只有宿主写，来自外面的对象一律只作正文。读时先解封，规则和步骤照原结构取值。清掉的正文仍为 NULL。旧行按约定 9.1 隔离复扫，标记不明就扣住。排队的 `firings.arrival` 仍引用原行，内部事件从来源任务和交付物取标记。去重、合并时同一事务取并集，不重复触发。缺来源不得当作干净。排队释放和补跑前恢复标记，随 `Origin.labels`、消息、通知和唤醒信号传递，连选择的结果也带上 `credential`。可控出站先过 `act.md` 第 6.2 节。


```rust
// trigger/events.rs
pub struct Ev { pub source: String /* event hook feed file signal callback mention */, pub kind: String /* 里面的事件是它的名字，别的和 source 一样 */, pub id: String, pub seq: u64,
                pub key: Option<String> /* 门、流、信号的名字；回调是 <任务>:<键>；文件是哪条规则、哪条等待在看 */, pub conn: Option<String> /* 哪个连接来的，问动作账用 */, pub subject: Option<String>,
                pub actor: Option<String>, pub link: Option<String>, pub their_ms: Option<u64> /* 它自己的时刻，对方的钟 */, pub body: Json, pub run: Option<RunId>, pub at_ms: u64, pub external: bool, pub label: Label,
                pub away_ms: Option<u64> /* 回来以后头一遍带进来的才填，W-135 */ }
pub fn offer(tx: &mut Tx, ev: &Ev) -> Result<Offered, DbError>;   // 对规则：enqueue；对开着的等待：wait::try_match。Offered { rules: u32 /* 新排了几行 */, waits: usize }
pub struct Named { pub name: &'static str, pub run: Option<RunId> /* 哪个任务引出来的，W-38 */, pub body: Json }
pub const KINDS: &[&str];   // 4.1 认得出的 `kind`，翻页照它挑
pub fn named(rd: &Reader, row: &EventRow) -> Result<Vec<Named>, DbError>;   // 4.1 那张表。只读库；批 3 的骨架就写全，不是空函数
```

### 4.1 里面的事件，和“有人提到” {#auto-4-1}

**做完是什么样**：一条流程失败了，另一条自动去查原因；停过也不漏、不重。

| 名字 | 什么时候；`inputs.event.body` 里有 | 从哪条事件认（`flow.md` 4.2） |
|---|---|---|
| `task.done` `task.incomplete` `task.failed` `task.canceled` | 任务结束了；`run title flow status why output` | 空路径的 `ended`，照它的 `status` |
| `step.done` | 某一步做完了；`run flow path output` | 带路径、`next` 是 `Done` 的那一条；重做完再算一次 |
| `check.failed` | 验收没过；`run flow path why` | `judged` 里有必需的检查是 `fail`，一轮算一次；`unknown`、不必需的不算 |
| `step.timeout` | 步骤超时；`run flow path why` | `cancel_asked{why: timeout}`，`path` 取 `scope` |
| `step.blocked` | 步骤半路停下来等；`run flow path why` | `next` 是 `Wait{blocked}` 或 `Hold` 的那一条；图里写好的 `wait` `human` 步骤不算 |
| `ask.opened` `budget.warned` `budget.short` `artifact.added` | 待办建出来、预算快完、不够、有了交付物；编号、标题 | 账本里同名的事件（`ledger.md` L-92） |
| `action.done` `action.unknown` | 外部动作有了回执、结果不明；编号、类别、目标、回执号 | 同上 |

- W-19 `pack_data` 的 `auto/events_seq` 记读到第几号。`sweep` 照 `KINDS` 读它后面的行，一次 100 条，`named` 认得出的 `offer`，对完和游标一起提交，落后多少都从这里补。规则启用时记下 `since_seq`，只认它以后的，不翻旧账。理由：任务里没有事件就叫 `check.failed`，认法得写死。
  - **怎么认、`body` 放什么，只有 `named` 一份**，等待找早到的（W-58）也问它：两边认得不一样，等着的步骤就醒不来。认不出是空；一行可能占两个名字（`on_fail = "report"` 的 `check` 步骤没过，也算做完），两个都给。键名就是表里的词，编号、标题、类别、目标、回执号是 `id title class target receipt`。`title flow` 读 `runs`；账本那几种的事件里只有编号（L-92），别的在同一个事务里照编号现取：`approve::brief`、`action::brief`、交付物的 `name`；预算的 `id` 是账户，`title` 是那个任务的标题，不是任务的写账户名。`output` 这一行没带的（验收过了才算完），取同一步往前最近交的那份。`why`：任务是 `missing` 第一条，写成 `<步骤>: <原因>`，没有就用 `note`；`check.failed` 是没过的必需检查，`<id>: <note>`，几条用 `; ` 隔开；`step.timeout` 是 `timed out`；`step.blocked` 是 `<need>: <detail>`，`Hold` 是它的 `why`。
- W-20 上表就是全部。文字增量、进度、会话停稳（`Settled`）、模型自己说“做完了”、待办的回答、`trigger.*` 都不触发。
- W-21 `arrivals` 每插一行也 `note` 一条 `arrival`，`seq` 就用它的号，内外能比先后。`source`、`key` 就是 `Ev` 的那两格；`dedupe` 前面一律带 `<key>:`，两个门、两条流的编号才不会撞。
- W-22 `mention`：渠道消息（C）、对话新消息（N）都交给 `trigger::heard`。只比字，不分大小写，不叫模型；拉丁字母按整词，中日文按包含。对话里命中的，`notify` 那句放进这一轮；别处命中的照常通知。没命中的不存。

### 4.2 外面发来的通知 {#auto-4-2}

**做完是什么样**：GitHub、你的脚本 `POST /hook/<名字>`，验过签、存好了才回“收到”。重发三次，只做一次。

```toml
[[when]]
hook = "ci"
sign = "github"          # github | standard | stripe | slack | hmac（W-121）| token（默认）
secret = "ci_hook"       # secrets/ 里的名字；token 不写就自动生成，只显示一次
if = { ref = "inputs.event.body.workflow_run.conclusion", eq = "failure" }
```

`trigger/hook.rs` 的 `accept(core, name, req: HookReq) -> HookReply`（两个类型见约定 8.2），`agent-gateway` 先问同名的渠道，没人接才把原样的请求交过来；回调的 `?key=` 从 `req.query` 取。按这个顺序：

1. 是 `POST`（别的回 405 `use POST`）→ 大小（默认 1 MiB，`max_kb` 可改，最大 10240）→ 有没有这个门、开没开 → 签名（比较用 `subtle`，固定时间）→ 时间戳 → 解析（JSON 或表单，别的文字放进 `{text}`）。
2. 一个事务：插进 `arrivals`；`(source, dedupe)` 撞了就是重发，只合并新增标记；没撞就 `offer`。
3. 提交成功才回。

回什么：新的 202 `{"id":"m…"}`；收过的 200，多一个 `"duplicate":true`；签名不对 401 `bad signature`；太旧 401 `timestamp is 9m off; check the sender's clock`；没这个门（没有一条开着的规则、也没有启用着的连接写着它）404 `no active hook named 'ci'`；太大 413 `body is 3 MiB, limit 1 MiB`；读不懂 400 `body is not valid JSON`；存不进 503 `could not save it; send it again`。

| `sign` | 签的是什么 | 去重编号 |
|---|---|---|
| `github` | `X-Hub-Signature-256`，正文 | `X-GitHub-Delivery` |
| `standard` | `webhook-id.webhook-timestamp.正文` | `webhook-id` |
| `stripe` | `t.正文`，可以有几个 `v1` | 正文的 `id` |
| `slack` | `v0:时间戳:正文` | 正文的 `event_id` |
| `token` | 只比 `Authorization: Bearer` | 规则写的 `id = "/id"`，或头 `Idempotency-Key` |

- W-23 时间戳差**超过** 300 秒（`skew` 可改）才拒，正好 300 秒的收。`max_kb` 写过 10240 的，读规则时报 `max_kb can be at most 10240`：服务那边收到 10 MiB 就断，写大了也没用。普通事件没有编号的，10 分钟以内（含）一模一样的正文当同一条。正文含凭证的用安全事件编号，回调可带独立的 `Idempotency-Key`，不把正文散列写入 `digest`，只记随机引用。
- W-24 几条规则用同一个门，`sign secret` 必须一样，不然报错；连接也开着这个门的（W-25），和它比，报 `hook '<门>' is already open with another sign or secret (connection <名字>)`。
- W-25 **新来源只交一张表**：怎么验（上表五种，或者 W-121 的 `hmac` 连它那几个键）、`object version order actor link` 取哪个字段（`link` 可省：那件东西的网址，认得出是不是自己用命令行做的，`connect.md` C-235）、能不能拉（`connect::pull` 认得的流）。写在连接文件的 `[events]` 里（能力包的模板写了，你的文件就不用再写），规则里也不用写。
  - 另有两个键：`hook = "forge"`（开哪个门）、`secret = "forge_hook"`（`secrets/` 里的名字）。写了的，连接启用着，这个门就开着，不用再写规则；规则、`wait` 步骤的 `on = { hook = "forge" }` 都能用。连接停用、文件坏了、密钥还没存，门就关着（404），`connect list` 写为什么。项目自己的连接文件不开门：门名全机器共用。
  - 改连接文件改得和开着的规则对不上，这个连接不开门，`connect list` 写 W-24 那句，把括号里换成 `(rule <名字>)`；规则照用。
  - 理由：只写了等待、没写规则的流程，原来没人替它开门，永远等不到，也没人提醒。
- W-137 **`[events]` 一份完整样例。** 一个能通知、也能按游标拉的内部系统，全部写在 `connections/forge.toml` 里：

```toml
[http]
base = "https://forge.corp.example"
[auth]
kind = "key"
key = { secret = "forge" }
header = "X-Api-Key"
[stream.runs]                       # 能拉的一条流，写法见 connect.md 第 4、6 节
start = { path = "/stream/runs", query = { cursor = "now" }, field = "cursor" }
path = "/stream/runs"
query = { cursor = "{{cursor}}" }
items = "items"
next = "next"
done = "cursor"
object = "ci/{{item.sha}}"
version = "{{item.attempt}}"
[events]                            # 它发来的通知怎么验、每样取哪个字段
hook = "forge"                      # 开 POST /hook/forge
secret = "forge_hook"
sign = "github"
feed = "runs"                       # 对账拉哪一条流；不写就对不了账
object = "ci/{{inputs.event.body.sha}}"
version = "{{inputs.event.body.attempt}}"
order = "{{inputs.event.body.at}}"
actor = "{{inputs.event.body.by}}"
link = "{{inputs.event.body.url}}"   # 可省
```

  规则里只剩 `when = [{ hook = "forge" }, { feed = "forge/runs" }]` 和 `do`。`inputs.event.body` 两边一样，只给按第 4 节处理后的安全正文，普通字段原样保留（`connect.md` C-172）。多出来的键照 W-25 报，点名 `events.<键>`；`feed` 写的流不存在：`events.feed: no stream "runs" in this connection`。理由：没有样例，写连接的人和写测试的人各猜各的键。
- W-121 **第六种 `sign = "hmac"`，头的名字自己填**：`header = "X-Shop-Hmac"`（必填）、`encode = "hex"`（默认）或 `"base64"`、`prefix = "sha256="`（可省，比以前去掉）、`id = "/id"` 或 `id = "header:X-Delivery"`（去重编号，没有就照 W-23 看正文）。算的是 `HMAC-SHA256(密钥, 原样的正文)`，比较同样用固定时间。带时间戳、要拼字的，仍用上面五种。理由：多数服务只差一个头的名字，不该为它写代码。
- W-26 正文 7 天后清空（任务没完的回调不清；`waits.payload` 从关掉那天算，步骤的输出另在任务事件里，不受影响），编号和摘要留 90 天，重放照样认得出。`trigger::clean(tx)` 每天由 S 调一次，清这些，和 W-18、W-46 的。

### 4.3 文件、拉取、对账 {#auto-4-3}

**做完是什么样**：多了文件、外部列表多了一条，很快知道；通知丢了，一天之内补回来。

`trigger/watch.rs` 是常驻的异步小任务，在事务外看，看到了再开事务写。`sweep` 不碰网络和磁盘。

- W-27 **文件**：比修改时间和长度。下一遍隔 `max(5 秒, 上一遍耗时 × 50)`，最长 5 分钟：5 秒是平时，大目录约占一个核的 2%。同一个根的规则和等待合成一遍，间隔也按根算；样式有固定开头的只从那一层扫（`docs/*.md` 只看 `docs/`）。变了的那几个 5 秒后单独再看，不等下一遍，**连着两次一样**才算写完了。单独看的时候打开文件本身取长度和时间（`fs::metadata`），不用列目录带回来的：Windows 上文件还开着时，列目录给的是旧数（[出处](https://learn.microsoft.com/en-us/windows/win32/sysinfo/file-times)），会把下到一半的文件当成写完了。整仓 10 万个文件，发现变化约半分钟（估计）；样式写窄就回到 5 秒。一次变了好几个，合成一个事件 `body.files = [{path, kind}]`，`kind` 是 `new` `changed` `gone`；`each = true` 就一个文件一个。`subject` 是 `file` 的样式原文（几个用 `, ` 接），`each` 的是文件相对根的路径；不填，照 W-34 一次变化一个对象，`settle` 合不起来。`.gitignore` 里的不看；样式固定开头的那一层自己就被忽略的（`data/*.csv`，而 `.gitignore` 里有 `data/`），是你点了名要看，照看。登记时有文件对得上样式、却被忽略挡掉的，回一句 `3 files match but are in .gitignore, so they are not watched: exports/a.csv, …`。项目根目录、或样式固定开头的那一层整个不在，这一遍不算：不出事件，记下的那些行（W-28）不动，回来以后照常比。盘拔了、目录挪走了，不等于文件都删了。
- W-28 登记时先数一遍，对得上的文件超过 2 万个就不收：`blocked: watch 48,210 files matching '**' | rule: [auto] watch_files = 20000 (config.toml) | to allow: narrow the pattern, or raise it`。太多会拖慢机器。
  - **认得的文件记在库里**：`seen_files` 一个文件一行，路径、长度、修改时间（样式是相对的，路径就记相对根的）。登记、启用时当场记第一份，另放一行空路径，写着是几点记的。一个文件写完了，它那一行和事件同一次提交；没写完的不动。规则停用、结束、删除，等待关掉，它的行在同一个事务里删掉。
  - 重启后照这张表比，和平时一个比法：停机时新来的（哪怕修改时间是去年）、改过的、删掉的，都认得出（隔了太久的开不开工照 W-135）；只改了权限、加了标签的不算变。规则没有那行空路径的（刚恢复过备份），头一遍只记不报。`mtime_ms` 是 0 的行（项目刚搬过家，或者刚恢复过备份、步骤还在等文件），头一遍只比长度，一样就补上时间，不算变。
  - 理由：只记“上次扫到几点”、重启后比文件自己的时间，哪个系统上都有错。Windows 同一块盘里挪文件，修改和创建时间都不变，只变 [ChangeTime](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_basic_info)，Rust 标准库读它的接口[还没稳定](https://doc.rust-lang.org/std/os/windows/fs/trait.MetadataExt.html)，会漏。macOS、Linux 上改一下权限，变更时间就变，会多触发一次。代价：一条规则最多 2 万行，一行约 100 字节。
- W-29 **拉取**，照 `connect.md` C-40 三步：事务外 `connect::pull(core, conn, stream, From) -> Batch`，`stream` 是 `<流>#auto`；一个事务里逐条 `INSERT arrivals` 加 `offer`（标着 `old` 的只占住编号，不 `offer`，`connect.md` C-224），最后 `connect::advance(tx, &batch) -> Result<(), Moved>`；`batch.more` 就接着来，`Since` 的带上这一批的 `at`。回 `Moved` 整个退回重拉；断在提交前就再拉一遍，靠去重不会做两遍。平时用 `From::Cursor`。第一次（没有游标）先用 `From::Now` 问出起点，先不提交；是等待来用的，再 `From::Since(任务建立的时刻)` 拉一遍，最后一批和起点同一次提交：断在两问中间，重开从头再问，早到的不会漏；这一遍写着时刻的只认晚于任务建立那一刻的，没写的（Gmail）照认，它本来就是从那一刻问起的；逐条只叫 `wait::try_match`，编号占没占住、标没标 `old` 都叫，不走 `offer`，不给规则：恢复备份后补拉到的，规则多半办过了。
- W-30 平时每 60 秒拉一次，`when`、`on` 里写 `poll = "30s"` 可改，最短 10 秒：`poll: the shortest interval is 10s`；几处用同一个流，按最短的拉。再密容易被对方限流。拉不到：同一个事务里 `connect::failed(tx, conn, stream, err)` 把错记在游标那一行，游标不动（拉到了由 `advance` 清掉）；间隔翻倍，最多 1 小时；对方限速、说了几点再来的（`PullError::Later`，`connect.md` C-169）不算拉不到，不写错、间隔不翻倍，下一次就定在那一刻；登录失效马上说；这条流一次都没拉成过的（仓库名写错了、机器人没进那个频道；断网、限速的不算），头一次就把对方的原话告诉你；登记、重新打开规则时当场试拉一次（这条流还没有位置的，拿到的就是起点，和登记同一次提交：不然登记完你马上评论一句试试，会被当成本来就有的；已经有位置的不动，别的规则还没看到那里），最多等 10 秒，拉不成照样登记，原话写进回答：`github/prs:acme/ap does not answer: 404 Not Found; check the name`；别的错满 24 小时才说。都列出卡着的任务编号。 重启及多流复查按 C-169 内部 `pull:limit:` 持久截止；未到不拉。部分页和 W-29 游标仍单独按业务事务提交，不能把截止当最后同步。
- W-31 **对账**：连接能拉的，每 24 小时（`hook` 那条 `[[when]]` 里写 `reconcile = "12h"` 可改）**不看游标**，用 `From::Since` 重拉最近 48 小时，但不早于规则启用的那一刻（`since_seq` 那条的时间），不然刚启用就翻旧账。漏的补进来照常触发，记 `feed.missed {n: 2}`；有过的被去重挡下。和通知一起用的要写得出 `object version`（连接自带的表会填），不然认不出是同一件。对不了账的（没有连接、写不出），`trigger show` 写 `cannot check for missed events: no connection`。
- W-103 **没人用了就忘掉位置**：一个流的最后一个使用者走了（规则停用、结束、删除，或最后一条等待关掉），同一个事务里调 `connect::forget(tx, conn, stream)` 删掉 `<流>#auto` 的游标；下一个来用的当第一次（W-29）。理由：不删，周一重新启用，周末的 14 个 PR 全算“启用以后的”。
- W-104 **恢复备份以后不重放**：`trigger::rebase(tx)`，恢复后第一次开机、第一轮 `sweep` 和 `watch` 以前由 S 调（S-103）。`#auto` 游标全删（`connect::forget`），排着的改 `skipped: restored from a backup`，时间规则 `next_ms = next_after(now)`，`since_seq`、`auto/events_seq` 设成当前最大序号（就是 S 刚在同一个事务里记下的 `ops:restore`），看文件的规则在 `seen_files` 里的行全删，等文件的步骤行留着、`mtime_ms` 改成 0（W-28），`[look]` 规则的 `seen`、`met` 清掉：恢复后第一眼只当起点，不动手，那次变化多半已经办过。做几遍都一样。挂在待办上的等待，那一步已经由 `approve::void_open` 重来（`ledger.md` L-111）；别的开着的等待不动，从任务建立的时刻重新拉。

**为什么**：验签、去重、落盘、触发要一起测，所以都在运行器里。先存再回，和 OpenClaw 一样（https://docs.openclaw.ai/plugins/sdk-channel-plugins/durable-ingress ）。去重存库不放内存：Stripe 会重试三天（https://docs.stripe.com/webhooks.md ）。没用 `notify` 库：许可证不在名单里，网络盘上收不到事件（`Rust选型/flow.md`）。

**现有代码**：来源提示：`crates/agent-std/src/provider/shape.rs:153`；摘要：`crates/agent-std/src/store/jsonl_line.rs:102`。

**套用还是自己写**：用 `hmac`、`sha2`、`subtle`、`base64`；扫文件用 `ignore`（约定第 3 节已列）。约 600 行。

**怎么测**：`trigger_events.rs`：`lag_then_catch_up_no_repeat`。`trigger_hook.rs`：五种签名各一例，`github` `standard` `slack` 照抄官方文档（https://docs.slack.dev/authentication/verifying-requests-from-slack ），`stripe` 的文档没给样例，照它的算法自己算；`resend_three_times_one_run`、`store_fails_gives_503`。`trigger_watch.rs`：`half_written_file_waits`、`missing_root_is_not_a_mass_deletion`、`reconcile_finds_missed_two`、`backfill_for_a_wait_starts_no_rule`、`dead_source_does_not_hold_a_wait_forever`。断电：落盘后、回复前断，对方重发得 200，只有一个任务。不许误伤：`same_body_after_10_min_is_new`。

## 5 同一件事只做一次，不绕圈 {#auto-5}

**做完是什么样**：同一份报价从三个地方来了三遍，只比一次价；报价改了，再比一次。两条规则互相触发会停下，并告诉你为什么。

**怎么做**

三个编号分开：这一次触发（`slot`）、外面那条事件（`arrivals.dedupe`）、说的是哪件东西（`object` 加 `version`）。

- W-33 `slot`：时间类 `t:<毫秒>`；写得出 `object` 和 `version` 的 `b:<object>@<version>`（超过 200 字节换成摘要）；否则 `e:<序号>` 或 `a:<收件编号>`。`(trigger, slot)` 唯一，所以**不同来源的同一版只做一次**，新的一版单独做。例：`object = "quote/{{inputs.event.body.id}}"`，`version = "{{inputs.event.body.rev}}"`；CI 的 `version` 写第几次运行。
- W-34 `object` 的默认：时间类是空，整条规则一份；事件类是 `subject`，没有就是事件编号，不相干的各排各的。**一条规则里时间、事件都有，又写了 `[look]` 的，一律是空**：看的是同一样东西，谁叫它去看都一样。例：8:59 来通知开了工，9:00 的 cron 照 W-35 排着；前一份做成时 `seen` 已经记下（W-43），排着的那份开工先看一眼，没变就收，不调模型；真变了才做。没写 `[look]` 的不这样合：它分不出变没变，合起来会把别的客户那条通知并掉；登记时多一条提醒 `when: this rule runs on a schedule and on events; without [look], or object and version, both may do the same work`。
- W-35 同一对象一份在跑，最多一份在排。再来新的，排着的改成 `skipped: merged into <slot>`，新的顶上，`first_ms` 沿用旧的；文件事件把旧那条的 `body.files` 并进来，同一路径留后来的，不然先来的没人处理。想条条都做，`object` 带事件编号。
- W-36 `settle`（安静多久才开工，文件默认 10 秒，别的 0）：来新的就往后推，不超过 `first_ms + 10 × settle`。`gap`（同一对象两次开工至少隔多久，事件类默认 1 分钟）：只往后排，不丢。
- W-37 乱序：写了 `order` 的，比同一对象记过的旧就 `skipped: older than <x>`。数字左补零、时间换成毫秒再比。没写就不判，不拿时间戳猜。
- W-38 **因果链**：任务带着 `cause` 和 `hops`。事件是任务引出来的，`hops` = 那个任务的加一；从外面、从钟来的是 0。
  1. 顺着 `cause` 往上，链上已经有这条规则 → `skipped: caused by this rule's own run r3f…`。写 `own = true` 可以关掉。
  2. 文件变化：路径和时间都对得上才算那个任务引出来的。清单用 P 的 `save::written(act, run) -> Vec<(PathBuf, u64)>`，在事务外取；文件的修改时间要落在那个任务开始、到它结束后一遍扫描再加 10 秒之间。只比路径的话，它写过一次，以后你怎么改都不触发。文件的时间一律经 `agent_runtime::seam::file_ms` 取（约定第 16 节第 13 条），W-27、W-28、W-63 也是：测试拨了钟，两边才比得上。新来的、修改时间比那个任务还早的，是挪进来的，只看路径在不在清单里。
  3. 外面绕回来的：拉到的、通知来的，先问动作账是不是我们哪个任务刚做的（`connect.md` C-235 的 `action::behind`）。是，就当那个任务引出来的：这条规则自己的任务，照第 1 条跳过；别的规则照常接着做（一个开 PR，另一个来审），跳数照加。**写着是这个连接的账号改的，不等于是我们改的**：连接登的多半就是你的账号，你自己在网页上评论一句，规则照样开工。只有我们在用的机器人账号例外，动作账里没有的也跳过：`skipped: said by our own bot`。**要开工的那一刻（`release`）再问一次**：这时这个连接上有还没准信、动到哪件说不全的动作（`action::halfway`；命令行的行上没有连接，只算 `connect.md` C-235 比网址的那四样，而且这条流写了 `link`），先不开：`start_ms` 往后推 10 秒再看，`why` 记 `settling since 14:02`，有了准信就照上面问一遍，满 15 分钟还没有的照开，只数开着机的时间。理由：评论发出去了、回执没落盘就断电，重开以后先拉到的就是它自己那句。
  4. `hops` 超过 8 → 停用这条规则并告诉你：`Rule 'fix_ci' was turned off: 8 rules in a row triggered each other (fix_ci -> tell_team -> …). To turn it on: openagent trigger enable fix_ci`。
  5. 最后一道：事件类规则对同一对象一小时内已经开了 20 个任务（`notify` `say` `wake` 不开任务，不数）（`per_hour` 可改，0 是关掉；没写 `each` 的文件事件，没写它就不数：对象是整条样式，一小时进来三十份是平常事），第 21 次不开，记 `skipped: 20 runs in an hour`，停用这条规则，照 W-113 问你。另一样也停、也问：连着 5 个任务，每个从开始到结束之间都正好出了一件（照那件事自己的时刻，没写的照收到的）、叫醒下一个；写着是别人改的、文件变化里对不上我们写的（第 2 条），跳过不数；写了 `own = true` 的不看这一样，花的钱照样有总数管着。标题是 `Rule 'answer' is off: it may be answering itself.`。认不出是自己做的那几样（`curl` 发的、推代码）靠这道拦：每条评论都是新的一件，按对象数 20 次拦不住。你点了接着跑，从头数，门槛换成 20 个。
- W-39 一条规则排满 20000 份（排着的一行只有几百字节；防花钱靠并发名额和预算），新来的记 `skipped: queue is full`，告诉你一次。一次拉到头，给同一条规则新排了 100 份以上的，也说一次，带估价和怎么停：`Rule 'greet' queued 12,000 tasks from hubspot/contacts, about $240. To stop it: openagent trigger disable greet`；排着的照样跑，不拦。估价照这条规则以前每次平均花的，没做过就不写。理由：导入一次联系人，往后十几天的预算都让它用光，日报也没钱做。

**为什么**：跳数到顶要停用：只丢这一次，两边还在转。

**现有代码**：没有。**套用还是自己写**：自己写约 150 行。

**怎么测**（`trigger_dedupe.rs`）：`quote_from_two_channels_and_cron_once`，换新版再来一次；`own_file_write_does_not_retrigger`。断电：合并那一刻断，不会两行都在排。不许误伤：`different_customers_do_not_merge`、`user_edit_while_run_is_writing_still_fires`。

## 6 没变化就不叫模型 {#auto-6}

**做完是什么样**：每小时看一次价格，没动就一个 token 都不花，也不打扰你。

**怎么做**

- W-40 写了 `[look]` 的规则，到点开的任务是一张小图：`look`（`tool` 步骤）→ `diff`（`ext` 步骤 `changed`），都不调模型。`do` 是 `flow` `goal` 的，后面再接一步 `act`，`when` 看 `diff` 说变没变；是 `notify say wake` 的，看到变化就由 `on_ended` 在同一个事务里当场做，不另排一行，也不再过 `release` 的检查：`seen` 和次数都记在这个事务里，拖到下一轮，规则可能正好结束，这次变化就没人说了。`look` 只许只读的工具，不是就拒：`look.tool: 'mail__send' is not read-only`。拼图时，`inputs.event slot late_ms note` 在 `release` 里换好、先过 `value::quote`；`act` 里的 `inputs.now` `inputs.last` 改写成 `steps.diff.output.now` `.last`；`diff` 的 `args.when` 整个过 `value::quote`，由 `changed` 自己换。理由：图没有叫 `last` 的参数，原样放过不了 `flow.md` 的 C13。
- W-41 `now`：`at = "/price"` 取 JSON 里的值；`find` 是正则，取第一个括号，像数字就当数字；都不写就用整个结果的摘要。取不到算**失败**，不算没变：`look found nothing for 'Price: …'; the page may have changed`；`diff` 这一步 `tries.attempts` 写 1，同一页再试也一样。
- W-42 `changed` 的 `args` 是 `{rule, got, at, find, when}`，`got` 就是 `{{steps.look.output}}`，先照 W-41 从里面取出 `now`；输出 `{changed, now, last, first}`。没写 `when` 就是 `now ≠ last`；写了就先把右边过一遍 `render`，再 `eval`。登记时不看，第一次到点才看第一眼：没有 `last`，只记下来，发一条通知 `Watching. It is 99 now.`，去处和这条规则以后的消息一样。没用到 `inputs.last` 的固定门槛（`lt = 80`）第一次就可以成立，成立后要先不成立过一次才再报。
- W-43 **小本子**在 `pack_data`，包名 `trigger:<编号>`，一个值最多 256 KiB：`seen`（上次看到什么）、`met`（上次成不成立）、`note`（模型自己记的话）、`stall`（W-112）、`end`（上次没过的检查，W-138）、`told_ms`（W-135）。`seen` `met` 只在**任务成功结束的同一个事务**里由 `on_ended` 写，所以没做成的，下次仍然算变了。
- W-44 规则开的任务，每个 agent 步骤的开场话后面接上 `note`（最多 4 KB；`drive/admit.rs` 拼 `job.first` 时调 `look::opening`，`runner.md` R-56），模型用 `submit` 的 `note` 字段改它（后台任务的每个 agent 步骤都带它），和上报同一次提交（R-107）。超过 4096 字节不悄悄截断，`submit` 当场让它改短：`note is 5120 bytes; keep it under 4096`。它不进长期记忆，删规则时一起删。
- W-45 **自己定下次多久再看**：`every = "15m"` 加 `pace = { max = "4h" }`。没变化，间隔翻倍到 `max`；有变化，回到 `every`。模型可以用 `timer` 的 `next` 自己定（W-99），夹在两者之间：`look::set_next(tx, slot: &str, in_ms: u64) -> Result<u64, DbError>` 夹好再记，返回实际用的。没写 `[look]` 的，任务交的状态是 `no_change`（R-75）就算没变化。写了 `pace` 的从**做完那一刻**算下一次；开工时先放一个 `now + max` 垫底。
- W-46 没变化的（`firings.why` 是 `no change`）任务不进默认列表，一天后调 `task::trim` 清掉它的事件；`runs` 那一行和别的任务一样永远留着（`gateway.md` S-92），`firings` 里也留一行。

**为什么**：“看一眼”也做成任务，权限、隔离、断电恢复都现成。`seen` 记早了，那次变化就丢了。小本子和 256 KiB 学 OpenClaw（https://docs.openclaw.ai/automation/cron-jobs/payloads ）。

**现有代码**：没有。**套用还是自己写**：`regex` 工作区已有。约 220 行。

**怎么测**（`trigger_look.rs`）：`no_change_zero_model_calls`；`look_that_works_on_retry_is_told_once`；`look_rule_after_restore_records_only`（W-104，在 `trigger_moved.rs`）。断电：任务结束提交前断，`seen` 没变、也没通知；提交后断，两样都在。不许误伤：`threshold_already_met_fires_at_once`、`rule_without_look_always_runs`。

## 7 管规则，谁能改 {#auto-7}

**做完是什么样**：看得到每条规则下次几点、上次做了什么、为什么没做；停、改、删都是一句话。

**怎么做**

```rust
pub enum TriggerCmd { Add { rule: Json, quote: Option<String> }, Edit { name: String, rev: u32, rule: Json, quote: Option<String> }, Enable { name: String, rev: Option<u32> /* 待办里的带着：你看到的是第几版 */ }, Disable { name: String, why: String },
    Delete { name: String }, List { agent: Option<String>, waits: bool }, Get { name: String }, Preview { rule: Json, n: u32 }, Test { name: String, sample: Option<Json> },
    Run { name: String, sample: Option<Json>, missed: bool /* W-135 */ }, Next { in_ms: u64 },
    Arrive { wait: WaitId, payload: Json }, Drop { wait: WaitId } }
pub struct From { pub attended: bool, pub external: bool, pub session: Option<String>, pub quoted: bool /* W-116 核到了没有 */ }   // 命令里没有它，写了是 bad_request：由 cmd.rs 从会话日志算
pub struct Added { pub name: String, pub rev: u32, pub next: Vec<Shot>, pub pending: Option<AskId>, pub sleep_ms: Option<u64> /* 子 agent、流程步骤的一次性：没建规则，这一步睡到那时，W-98 */, pub say: Vec<String> /* 要给人看的几句：怎么删、没装服务、够不着、试拉没拉成 */ }
pub fn add(tx: &mut Tx, rule: Json, ctx: From) -> Result<Added, Vec<Problem>>;   // A 建整队时调
pub fn moved(tx: &mut Tx, from: &Path, to: &Path) -> Result<(), DbError>;     // W-118，项目搬家时 N 调
pub fn rebase(tx: &mut Tx) -> Result<(), DbError>;                              // W-104，恢复备份时 S 调；这两个和 reassign 在 moved.rs
```

- `trigger/cmd.rs` 照 `runner.md` 3.1 导出 `lane read write slow`：`List Get Preview` 走 `read`；`Disable Delete Next Arrive Drop` 走 `write`（恢复备份在它自己的事务里调的就是这个，W-111）；`Add Edit Enable Test Run` 走 `slow`，因为排队以前要读会话日志、试拉一次、数文件。`Next` 没有写哪一次：就是发命令的会话所在的任务，从 `tx.origin()` 的 `parent` 找到它的 `cause`，不是规则开的报 `next only works in a task that a rule started`。

- W-47 `Edit` 带着看到的 `rev`，过时了报 `conflict`。改、停、删都 `rev + 1`（或改状态），**排着的全部作废**，在跑的跑完。会话改一条开着的规则、又要你点头的（W-50、W-117），走 `approve::propose`，点以前原来那条照跑。启用从现在算，停着那段不补（W-103）。
- W-111 恢复备份以后，备份以后才停的规则、流程也还停着：S 拿平常的停用、删除命令再发一遍（`gateway.md` S-128）。为这个，停用、删除碰上已经一样严、更严的状态什么都不改，停着的回 `already off`，删了的回 `already deleted`：`deleted` 比 `off` 严。流程的停用要先写 `stops.json`，放不进恢复的那个事务：改库的那半步单独写成 `flow_file::off(tx, name, by)`，恢复时只调它，`flow:x` 那条总停在并好的 `stops.json` 里已经有了。
- W-118 **项目搬家**：`trigger::moved(tx, from, to)` 由 `project edit --root` 在它的事务里调（`memory.md` N-80）。落在旧目录里的路径（整段比，`/a/ab` 不算在 `/a/a` 里）换成新位置：规则的 `origin.root`、`origin.bound` 里能写和看不到的目录、`root`、写成绝对路径的 `file`；开着的等待里写成绝对路径的 `file` `files`（`spec` 和 `key`）。停了的、删了还找得回来的规则也换。
  - `next_ms` 不动。`on` 的 `rev` 加一，排着的那行跟着写新的 `rev`，照样办；停着的 `rev` 不动，W-113 那条待办点了照样算数。
  - 还等着你点头的（命令待办）里写着旧位置的，不改：点了会说目录不在、待办还开着，用 `edit` 换成新位置就行。
  - `seen_files` 里写成绝对路径的换成新位置，`mtime_ms` 都改成 0（W-28）：拷过去的文件时间都是新的，不改就把整个目录当成刚改过。
  - 理由：不换的话，以后每次到点都停在 `folder`。
  - **换人也在这个文件里改**：`trigger::reassign(tx, from, to, only: Option<&[Was]>) -> Result<Vec<Was>, DbError>` 由 `agent replace` 在它的事务里调（`team.md` A-99），回改了哪几条，`Was { name, agent: bool, owner: bool /* 这两格各换没换 */, bound: Option<Json> /* 换掉以前的 origin.bound，没换的空 */ }`。平常 `only` 是空的，旧岗位名下的全换；撤的时候（A-103）把那次回的原样给回来：只动里面那几条、那次换过的那几格，现在写的已经不是新的那个（你后来又改过）就不动，`bound` 有值的写回它：负责人给手下定的每天那件，换的只是登记人，撤的时候手下的还归手下。不然撤一次，会把新岗位自己本来就有的活也搬走。规则的 `agent` 和 `origin.owner` 是旧岗位的换成新的；`origin.bound` 只有旧岗位自己登记的那几条换成新岗位现在那份（宽了要不要问你，A-99 第 2 步已经比过），别人登记的不动：不然换上来的人用的是另一个邮箱，每天那件活两边的权限一取交集，什么都不剩；`next_ms`、`rev`、排着的那行、停了的和删了的，都照上面搬家那几条。在跑的那次照旧做完。理由：到点的时刻不动、排着的不作废，换人那天早上才不会少做一次，也不会做两次。
- W-48 `Test` 不做事：给一条样本（或真收过的一条），回答对不对得上、会跑什么、填好的参数；带 `look` 的真看一眼。`Run` 是手动触发：真做一次，编号 `m:<命令编号>`，权限、验收、记录都一样，不影响下一次的时间。
- W-49 `Get` 给规则全文、后面五次、最近 50 行 `firings`；`trigger add` 自己就印这五次。增删改、触发、跳过都 `note` 一条，写明是谁。对 30 天内删掉的规则 `enable` 就是找回来，从现在算起；删除也记 `off_by`，会话来找回照 W-50 办。名字已被别的规则用了：`a trigger named 'x' already exists; rename it first`；过了 30 天：`no trigger named 'x'`。
- W-50 **谁能登记**：

| 谁 | 一次性的 | 长期的（重复、事件类） |
|---|---|---|
| 你（命令行、网页、渠道里点的） | 直接生效 | 直接生效 |
| 你在场的主会话，这一轮没读过外来内容 | 直接生效 | **直接生效**，回一句后面五次和怎么删 |
| 团队的负责人，规则交给它自己或归它管的岗位，团队（往上哪一级都行）写了日上限（`team.md` A-95） | 直接生效 | 直接生效；另 `channel::tell` 一条，写法和 `Undo` 照 W-116 |
| 主会话，但没人在场，或这一轮读过外来内容；别的常设岗位 | 直接生效 | 带得出你的原话（W-116）就直接生效；带不出就先不登记，变成一条命令待办，点一下就开（W-105） |
| 子 agent、流程里的步骤 | 让**这一步**睡到那时（W-98） | 同上，变成一条命令待办；它接着做别的，不用等 |

  别的动作归哪一档见约定第 7 节。你亲手停的（`off_by` 是 `user:…`）、自动发布还等你点的（`why` 是 `waiting for your yes`，W-84），会话来启用时由 W 自己改调 `approve::propose(tx, by, cmd, None)`：是谁停的在库里，分派那里看不出来。`From` 由工具代码从会话里取，模型填不了。A 建整队走同一张表。
- W-116 **带得出你的原话，就不用再点**：会话登记、改规则时能带 `quote`，抄你说的那半句。两样都成立，长期规则直接生效，回话和你在场时一样：① 在这个会话里你本人的消息（`Origin::User`，又没标 `external`；取这些话只用 `sessions::yours(events) -> Vec<String>`，它照 `memory.md` N-101 去掉开场话和资料）里逐字找得到，核法同 `memory.md` 2.1（先去空白、全角转半角）；② 是说了“以后、每次”的那半句：有固定名单里的词（一个常量：`每 天天 工作日 周末 以后 一旦 只要 一有 就告诉 就提醒 提醒我 通知我`、`every each daily weekly hourly monthly weekdays whenever "from now on" "remind me" "notify me" "tell me when" "let me know when"` 这类）。`今天帮我看看`、`告诉我这页讲什么` 不算，不然网页能借这句种下每天跑的规则；名单里没有的说法，只是多点一下。网页、文件、助手、别的 agent 的话不是 `Origin::User`，渠道里不是你本人的带着 `external`，都核不到。核不到不报错，照表变待办，回话多一句 `The quote is not in the user's messages in this chat, or does not ask for something lasting, so the user has to confirm.`。会话日志要在排队以前读，和 `task::Origin::of` 同一处；原话存进 `origin.quote`，`trigger show` 看得到。这一轮读过外面内容、靠原话直接生效的，另 `channel::tell` 一条：每次做什么（`text` 或 `goal` 全文）、什么时候，带一个按钮 `Undo`（`trigger delete <名>`）；和 `team.md` A-74 一个办法，不多问，看得见、一键能退。理由：核得出的是你说过“每天”，核不出每天干的那件事是不是你要的。理由：最常见的说法就是查完一次再说“以后每天查”，那一轮多半刚读过网页。
- W-117 **多要权限的，只问一次**：会话、岗位登记规则，规则里的 `who`（图里每一步的也算）先用 `runner.md` R-150 的 `more` 和它自己的权限比。没多，照上表；多了，不管一次性还是长期、有没有原话，都走 W-105，待办正文里一条一句写多要了什么。你点了，规则和这些权限一起生效，以后到点不再问；一次性的点晚了，照 `catch_up` 马上补做。
- W-105 **要你点头的规则**：先在保存点里登记一遍再退掉，有毛病当场回；库里不留，把这条命令（`trigger add`，改规则的是 `trigger edit`）交给 `approve::propose`（`ledger.md` L-114），正文是规则全文、谁提的、后面五次几点。选项三个：`do` 启用、`edit` 改了再启用（照登记再查一遍）、`drop` 不要。提的那边马上得到 `Waiting for the user (ask q12…). It starts once they say yes.`。你点了才登记，从那时算起。一次性的例外：提的那一刻就把 `after`、`in_minutes` 换成准确的 `at` 存进命令；点晚了不照 W-8 报错，登记上、照 `catch_up` 马上补做一次（W-117），早过了 `catch_up` 的回 `at: that time has passed`，待办还开着，能 `edit` 换个时刻。理由：要你点头的不拒，变成待办；不另造“登记了一半”的规则，岗位、设置、规则都是同一种待办。
- W-106 `List`：`agent` 只看指着某个岗位的；`waits` 连同全部没关的等待一起列（编号、等什么、等到几点）。`Arrive` 手工说“已经来了”，和真来了走同一条路（W-59）；`Drop` 等于现在就到期。等你回答的、等预算的不收 `Arrive`：`blocked: mark this wait as arrived | rule: it waits for your answer | to allow: openagent ask answer q12…`。
- W-51 **权限在登记时定下**：`by`（写法照约定第 7 节）单独一列；别的在 `origin` 里：`root`、当时终端的 `PATH`、`bound`（登记那一刻会话的整份权限，`team.md` 第 4 节；你登记的、你点过头的是空）、会话带着的 `labels`（`did:`、`away:`、`temp` 不带：规则是你后来亲口定的，每次到点都是新的一件；带着 `did:`，从一个分出来的对话里定的“每天发给 Lisa”会天天停下问你“原来那个对话发过了”，永远划不掉）、岗位登记的话 `owner` 是它；在对话里登记的，`session` 是那个对话（临时对话关掉时靠它找，W-142）。你点头时只去掉 `bound` 和 `cap:` 标签，别的留着。每次开任务照它填，要做外部动作时另查最新的授权和总停。指派的岗位停用、归档了，任务照样开，由 A-46 停在那一步问你换谁。
- W-142 **临时对话关掉时，它登记过的规则怎么办**（第 4 批）：`trigger::chat_gone(tx, session) -> Result<Left { kept: Vec<String>, stopped: u32 }, DbError>` 由 `chats` 在关的那个事务里调（`runner.md` R-220）。到点要把话送回这个对话的（`say`、`wake` 它的），没处可送了，当场删，`spec`、`origin.quote` 里的字一起抹，不留那 30 天。到点开任务的、只是提醒你一声的，是你要它长期做的，照留，`quote` 抹成 `[erased]`，`origin.session` 清空（不清，每次开机都要再收它一遍）；留着的名字、取消了几个，都列进 `base.md` B-309 那一行，要删用 `openagent trigger delete`。只管带 `temp` 的，平常的对话删掉照旧。断电：和“关”在一个事务里。理由：原来只写了“随会话一起取消”，没写谁来做；全删了，你在里面说的“每天早上整理照片”也没了，全留着，你的原话在规则里又躺 30 天。

- W-52 `tell`：`always`（默认）、`change`（写了 `[look]`、`again` 的默认；交 `no_change` 的不说）、`fail`、`never`。写了 `end.when` 又没写 `tell` 的，只在整体首次达到的那次（带检查按 W-138，不单凭表达式）、和没做成的时候说。`mute_until` 是只静音不停工。夜里的勿扰归 C。
- W-53 流程文件里的 `[[trigger]]` 跟着流程发布（自动发的那一版除外，W-84）：规则名是 `<流程>` 或 `<流程>/<name>`；发新版时一起换掉，少了的停用；文字没变的规则不动，排着的照办。
- W-54 没装开机服务，建长期规则时回一句 `Runs only while openagent is running. To survive a restart: openagent service install`。`hook` 的规则，没写 `[gateway] public_url` 时再回一句 `Other computers cannot reach http://127.0.0.1:<端口>/hook/<名字> yet. Set [gateway] public_url to an address that forwards here (Tailscale Funnel, Caddy), or call it over ssh.`；写了的回完整的网址。

**为什么**：每条都问，烦；完全不看，一个网页就能种下每天跑的任务。所以只在表里那几种情况问一次。事件开的任务没有收紧到只读：外部动作本来就要授权，再砍掉写文件，“收到工单就改代码”做不了。

**现有代码**：没有。**套用还是自己写**：自己写约 300 行。

**怎么测**（`trigger_cmd.rs`、`cmd_trigger.rs`）：`edit_voids_queued`、`edit_that_needs_your_nod_keeps_the_old_rule_running`、`web_words_are_not_your_quote`、`moved_folder_keeps_the_rules_running`。断电：改规则提交前断，旧规则完好；点了 `do` 前后各断，登记恰好一次。不许误伤：`chat_user_present_daily_rule_no_ask`、`quoted_daily_rule_needs_no_click`、`moved_folder_keeps_what_was_waiting`。

## 8 等待 {#auto-8}

### 8.1 到底在等什么 {#auto-8-1}

**做完是什么样**：`task show` 对每个停着的步骤写清等什么、从几点到几点、谁能让它继续。

| `kind` | 停在什么上；记在哪 | 什么能让它继续 | `who` | `how` |
|---|---|---|---|---|
| `material` | 缺材料：等待加待办 | 你答复；等的文件出现 | `you` | `openagent ask answer <编号>` |
| `ask` | 待批准、待回答：待办；步骤停下来的另有等待 | **只有你**，事件和 agent 都不行 | `you` | 同 `material` |
| `budget` | 没钱：排队原因 `budget`，跑到一半的是等待；都有待办 | 你加额度；别处退回来。不会自动加钱 | `you` | 同 `material` |
| `conn` | 等登录、等一个权限、等你的设备：等待 | 你登录成功、给了那个权限；设备连上 | `you` | `openagent connect login <连接>`，差一个权限的后面接 ` --scope <范围>`；是设备的写 `turn <设备> on` |
| `time` | 等时间：等待；退避、限额看任务的 `due_ms` | 到点；你按 `retry` | `the clock` | `nothing to do` |
| `callback` `event` `feed` `file` | 等外面的事：等待 | 键对得上的那条；超时 | `the callback`；`the event task.failed`（或 `the hook ci`、`the signal go`）；`the reply from mail`；`a file matching inbox/*` | `openagent trigger arrive <等待编号>` |
| `paused` | 任务状态 `paused` | 你，或开它的会话 | `you` | `openagent task resume <任务>` |
| `queued` | 排着，`what` 是 R-46 的原因：缺模型、断网、流程没了…… | 补上就自己开始 | 见下 | 见下 |
| `failed` | 步骤 `failed`，等换做法 | `retry`、改图 | 规划方在想是 `openagent`；有待办是 `you` | `openagent task retry <任务>`；有待办同 `material` |
| `held` | 步骤 `held`，`what` 是它的 `why`，例如 `unknown_action`（结果不明） | 查到回执；你判定 | `you` | 结果不明的 `openagent action resolve <编号>`，别的同 `material` |

```rust
// wait/view.rs。都是给人看的字，--json 原样
pub struct Waiting { pub path: Path, pub kind: String, pub what: String, pub since_ms: u64, pub due_ms: Option<u64>, pub who: String, pub how: String }
pub fn view(rd: &Reader, run: &RunId, queue: &[Queued] /* runner.md 5.1 */) -> Result<Vec<Waiting>, DbError>;
```

- W-55 `wait::view` 照上表算，任务视图、`task show`、待办、网页都用它（前两处第 1 批就接好了，见 `runner.md` R-36，先答空表；这里只写函数本身）；`queue` 是调用方从内存里带来的排队原因（R-46）。`queued` 里等 `you` 的：`model secret flow`，`how` 同 `material`（流程停用着的没有待办，写 `openagent flow enable <名>`）；`after` 而等的那件已经没做成的，`how` 是 `openagent task retry <那件>`（`runner.md` R-190）；`folder` `disk` `stopped` `agent`，依次是 `openagent project edit <名> --root <新位置>`、`openagent clean`、`openagent resume <范围>`、`openagent agent resume <名>`；`executor`（它的执行器被你停用了）和别的停用名单拦下的，用名单给的命令：就是 `Queued.detail` 里 `to allow: ` 后面那截（总停的 `detail` 只写范围，`all` 的命令是 `openagent resume --all`）。别的自己会好：`openagent`、`nothing to do`。是不是设备，看 `nodes` 表里有没有这个名字。`what`：有待办的是待办标题；`queued` `held` 如上；别的是在等的那样东西的名字（`google`、`mail/inbox`、回调的键），时间的是空的。`since_ms`：等待取 `at_ms`，排着的取 `Queued.since_ms`，别的取那一步（没有路径的取任务）最后一条事件的时刻。

### 8.2 先存，再等，只认一次 {#auto-8-2}

**做完是什么样**：回调先到，接得住；回调、超时、取消撞在一起，只有一个算；旧回调叫不醒新一轮。步骤干到一半能自己等一封回信，到了在原来的会话里接着做。

```toml
step = [
{ id = "cb", kind = "ext", use = "callback" },   # 交出只属于这个任务的网址
{ id = "send", kind = "tool", tool = "render_video", args = { notify_url = "{{steps.cb.output.url}}?key=/job_id" } },
{ id = "done", kind = "wait", on = { callback = "{{steps.send.output.job_id}}" }, timeout = "2h", on_timeout = "fail" }]
```

`on` 还能写：`signal = "<名字>"`（规则的 `wake` 发的）、`event` `hook` `feed` `file`（写法和规则的 `when` 一样，能带 `if`）。没有 `on` 就写 `after` 或 `until`。

```sql
CREATE TABLE waits (
  id TEXT PRIMARY KEY, run TEXT NOT NULL REFERENCES runs (id) ON DELETE CASCADE, path TEXT NOT NULL, nth INTEGER NOT NULL,
  attempt INTEGER NOT NULL, gen INTEGER NOT NULL, kind TEXT NOT NULL
    CHECK (kind IN ('time','callback','event','feed','file','material','ask','conn','budget')),
  key TEXT, spec TEXT NOT NULL, cursor INTEGER NOT NULL, seen_seq INTEGER, due_ms INTEGER,
  state TEXT NOT NULL CHECK (state IN ('open','arrived','due','dropped')), closed_by TEXT, payload TEXT, at_ms INTEGER NOT NULL, closed_ms INTEGER,
  UNIQUE (run, path, nth)) STRICT;
CREATE INDEX waits_key ON waits (key) WHERE state = 'open';
CREATE INDEX waits_due ON waits (due_ms) WHERE state = 'open' AND due_ms IS NOT NULL;
```

```rust
// wait/store.rs；tx: &mut Tx，rd: &Reader
pub struct WaitSpec {   // 从 `OpenWait.spec` 的 JSON 直接读，原样存进 `waits.spec`；没写的是空。字段都是 pub
    on: Option<On>, after_ms: Option<u64>, until_ms: Option<u64>, timeout_ms: Option<u64>,   // `wait` 步骤；`human` 也有 timeout_ms
    ask: Option<String>, options: Vec<String>,   // `human` 步骤
    need: Option<String>, detail: Option<String>, files: Vec<String>,   // 自己停下来的步骤
    held: bool }   // `start` 填的：期限用的是默认 `hold_days`，停着时跟着往后推
pub struct On { what: OnWhat, r#if: Option<Cond>, poll: Option<String> /* W-30 */ }
pub enum OnWhat { Callback(String), Signal(String), Event(Vec<String>), Hook(String), Feed(String), File(Vec<String>) }
pub struct NewWait { run: RunId, path: Path, nth: u32, kind: WaitKind, key: Option<String>, spec: WaitSpec,
    due_ms: Option<u64> }   // 尝试、代、起始游标由 `open` 从任务里取
pub enum WaitKind { Time, Callback, Event, Feed, File, Material, Ask, Conn, Budget }   // `signal`、`hook` 也记 Event，靠键分开
pub enum WaitError { Invalid(String) /* 回答不合格式，L 把待办留着 */, Apply(ApplyError), Db(DbError) }
pub fn start(tx, run: &RunId, path: &Path, nth: u32, spec: &WaitSpec, known: &dyn Fn(&str) -> bool) -> Result<(), WaitError>;   // R 办 OpenWait 时调；known：有没有这个连接
pub fn open(tx, new: NewWait) -> Result<WaitId, WaitError>;   // L 建挂在步骤上的待办时调
pub fn arrive(tx, key: &str, payload: Json, seq: u64) -> Result<usize, WaitError>;   // 关掉几条；只有 L（ask:）、C（conn:）直接调
pub fn on_events(tx, run: &RunId, events: &[Event]) -> Result<(), DbError>;   // R 每批事件调：见 `wait_closed{dropped}` 就收掉那一行（W-59 的表）
pub fn sweep(tx) -> Result<Option<u64>, DbError>;
pub fn shift(tx, run: Option<&RunId>, slept_ms: u64) -> Result<(), DbError>;   // 开机、睡醒、恢复任务时 R 调（R-123 ②），W-62
pub fn watching(rd) -> Result<bool, DbError>;   // R-100；trigger::enabled(rd) 同样签名：有没有开着的规则；trigger::outside(rd)：开着的里有没有靠外面叫醒的（hook file feed，R-171）；trigger::pending(rd)：有没有到了点、还没接上旧任务的（W-125）
pub fn conns(rd) -> Result<Vec<String>, DbError>;   // 有人等着登录的连接（C-26）
```

- W-56 `start` 开哪种等待，**只照这张表**；“步骤停着等什么”全项目只有这一份（F-38、R-75 都指到这里）。一步只有一个钟，就是 `waits.due_ms`；待办上的 `due_ms` 是抄来显示和提醒的（L-50）：

| 步骤、`need` | 开什么 | 期限 | 谁让它接着做 |
|---|---|---|---|
| `wait` 步骤 | 照 `on`、`after`、`until` | 写了 `timeout` 才有 | 事件、时间 |
| `human` 步骤 | `approve::ask` 建待办，它回头调 `open`，键 `ask:<编号>` | `timeout`，没写是 `[run] hold_days`（7 天） | 你答了 |
| 缺材料（别的都不是，就是它） | 同上，另外等 `files` 里写的文件 | 同上 | 你答了；文件出现了 |
| `answer`（`ask_user` 问了没人答，或外部服务反过来问、还没人答：待办种类 `server`，账本 L-122；R-133） | 不建新待办；挂在最早那个没答的问题上，键 `ask:<编号>`。全都答过了，就当场算“到了”：答案早已作为消息送进会话 | 这一轮自己也定了钟的，就是那一刻（W-134）；没定的，它的钟在 L（L-50） | 你答了；钟到了 |
| `time`（自己定了闹钟，W-98） | 时间等待，不建待办；`detail` 是那一刻的 UTC 毫秒 | 到点算“到了” | 到点 |
| 自己停下来、`blocked` 里写了 `on`（W-123） | 和 `wait` 步骤一样照 `on` 开，不建待办 | `timeout`，没写是 `hold_days` | 事件；期限到了也算“到了” |
| `conn:<名字>`（C-26；差一个权限的，后面空一格写着它） | 事件等待，键照抄 `need`，不建待办：C 已经通知过你 | `hold_days` | C 登录成功、你的设备连上或者被撤时调 `arrive` |
| `budget`（R-59） | 键 `budget:<会话>`，不建待办：`budget::short` 建过了 | 不设 | `budget::sweep`（L-33）发 `release{Rework}`，等待记 `dropped` |

- W-107 `need` 也可能是模型自己写的字，对不上号的**一律当缺材料**：`time` 的 `detail` 不是时刻；`answer` 而这个会话没问过（开着的 `server` 待办也算问过）；`conn:` 后面没有这个连接（问 `known`）；`budget` 而没有加预算的待办开着。理由：模型写的 `budget` 多半是要一份预算表；照字面开，没有谁会来关它。写了 `on` 的不走这一条。
- W-123 **步骤干到一半，自己等外面的事。** `submit` 交 `blocked` 时能带 `on` 和 `timeout`，写法和流程里的 `wait` 步骤一样（`feed` `hook` `event` `file` `signal` `callback`，能带 `if`，9.2 第二个例子）：`{"status": "blocked", "blocked": {"need": "Bob's reply", "on": {"feed": "google/gmail_inbox", "if": {"ref": "inputs.event.body.threadId", "eq": "18f2a"}}, "timeout": "7d"}}`。有 `on` 就只看 `on`，`need` 是给人看的那句。
  - **不建待办、不花钱**：会话关掉，名额、锁、预留的钱都放掉（W-64）；任务开始以后、开等待以前到的那封照样接得住（W-58）；到了接着原来的会话，第一句照 W-66。`task show` 写着在等什么、到几点，你急了就 `openagent trigger arrive <等待编号>`。
  - **收下以前当场查**：`wait::check_on(app: &App, on: &On) -> Result<(), String>`，由 `submit` 调。写法不对、`if` 点了它没有的那一格（W-4），`feed` 过不了 `connect::takes(app, feed)`（要先说看哪一个的写成 `github/prs:acme/app`，`connect.md` C-224），回 `Error` 让它改：`cannot wait for feed "mail/inbox"; feeds you can wait for: google/gmail_inbox, github/issues`，一个都没有的后半句是 `no connection here has one`。理由：等一样不会来的东西，7 天以后才知道。
  - **它自己说的不算回信。** 在 issue 下问一句、在 Slack 里问一句，再等那里来新的，先到的多半是它自己那句。`wait::try_match` 先问 `action::behind`（`connect.md` C-235）：这棵任务树里自己做的（步骤之间谁等谁，写在图里，不靠这个）、只有我们在用的机器人账号说的，都跳过；别的任务用你的账号做的照算，等的可能就是它开的 PR。W-58 ④ 回头找的也这样问，所以 `arrivals` 记着 `actor`、`link` 和 `their_ms`：这两处都在事务里，只读得到库。`behind` 答不上来、`action::halfway` 又答真的（另一步刚评论完，回执还没落盘），先不配，留在 `arrivals` 里；以后每次拉这条流，把 15 分钟以内没配上的再看一遍。
  - **期限到了不算失败，也不去问你**：照 `time` 那样当“到了”，接着原会话，第一句是 `You waited 7d for "Bob's reply". It did not arrive. Decide what to do next: ask again, go on without it, or report what is missing.`。理由：没回信是催一次还是算了，做这件事的会话最清楚；它真要问你，再问就是。
  - `submit` 的说明第 3 批起多一句：`To wait for something outside (a reply, a build, a file), submit "blocked" with "on" and "timeout". Do not poll and do not ask the user to tell you. You are called back in this same conversation.`。规划方写 `wait` 步骤时，能等的来源也从 `connect::streams` 取（`route.md` M-85）。
  - 理由：以前干到一半的步骤只会交“缺材料”，变成一条要你点的待办；信到了待办不关，任务不动。
- W-109 **键由 W 加前缀再存**：`cb:<任务>:<键>` `sig:<名字>` `ask:<编号>` `conn:<名字>` `budget:<会话>` `ev:<来源>:<键>`（来源是 `event hook feed file`；`event` 写了几个名字的、`file` 写样式的，键记 `*`，再比 `spec`）。外面来的字只能落在前缀后面，`accept` 只会拼出 `cb:<这个任务>:…`。理由：不分开的话，会话往自己的回调网址写 `?key=ask:q12`，就替你点了头；两个任务的空键也会串。
- W-57 `start` 叫 `approve::ask` 时，缺材料的标题由它写：`Needs: <detail，没有就用 need>. Drop it in <files 第一条样式固定开头的那一层>; if this stays open, answer here.`，没写 `files` 的是 `Needs: <…>. Answer here.`（第 2B 批还没人看着文件夹，放进去以后要你答一句；第 3 批起文件一到这条自己收掉。一句话两种情况都说得对）；`human` 的标题就是 `ask` 那句。它把填好的 `NewWait`（`key` 空着）放在 `body.wait`；L 取出来，补上 `key = ask:<编号>` 就调 `open`，不存进待办。`open` 在**一个事务**里做完五件：①`(run, path, nth)` 有了就回原来的；②算键、到期、起始游标，插一行；③`apply(OpenWait)`，被拒就整个退回，下一轮再来；④回头找早到的（`arrivals` 或 `events` 里，W-58），有就当场关掉；⑤已经过点的也当场关掉。
- W-58 **用过没有按条记**：④ 找的是键对得上、序号大于 `cursor`（这个任务 `created` 的序号）、`if` 成立、而且不在本任务同键已关等待的 `seen_seq` 里的第一条；标了 `old` 的，还要它自己的时刻（`when_ms`）不早于这个任务建立那一刻，没写时刻的不算：任务建好、还没开始盯的那几分钟里来的，也是早到的。任务开始以后到的不会丢，用过的不会再用。理由：几条等待共用一个键、靠 `if` 分开时，按“最后用过的那条之后”算会跳过自己那条早到的。这一步和 W-108 的“先找一遍”第 3 批才接上（P15-W02）。
- W-59 关只有一条路：`UPDATE waits SET state = … WHERE id = ? AND state = 'open'`，改到 1 行才 `apply(CloseWait)`，0 行就什么都不做；`apply` 回 `late`（步骤早走了）就把这行改记 `dropped`。键是 `ask:` 的，不是因为你答了才关的，同一个事务里 `approve::void(待办, 理由)`（自己定的钟到了的不作废，W-134）；到期的理由是 `timed out`。写线程只有一个，**谁先提交谁算**，不看时间戳。

| 撞上 | 结果 |
|---|---|
| 回调先提交，超时后到 | `arrived`；到点扫描找不到开着的 |
| 超时先提交，回调后到 | `due`；回调留在 `arrivals`，谁也不叫 |
| 超时先提交，你后回答 | 待办已经作废，回 `conflict`：`this step has already moved on` |
| 步骤半路走开先提交：取消、放行、改图重算、汇合够数叫停、外层到点、map 重开丢掉的项、loop 开新一轮（`flow.md` F-45，一共五种事件） | 那一批事件里，`wait_closed{dropped}` 排在让它走开的那条前面；`on_events` 看到就把行改成 `dropped`，键是 `ask:` 的同一个事务里作废待办。之后才到的货改不到行，留在 `arrivals` 里。行要是没收成（`on_events` 那一次自己出了错，只退它写的，`runner.md` R-19），到货、到期时 `CloseWait` 回 `late`，照上面那句把行改记 `dropped` |
| 上一代的回调到了这一代 | 步骤重新等，开的是 `nth` 加一的新行、新编号（`flow.md` 第 7 节），旧编号的 `CloseWait` 是 `late`，算不到新的一代头上；按键找的：键是上次的 `job_id`，对不上；不带键的见 W-61 |
| 断在请求发出后、等待存下前 | 重启后再来一次 `OpenWait`，④ 找到早到的那条 |

- W-108 **到期由谁关**。到期时刻只有 `wait::shift` 会推（W-62）；分开关，免得按时到了、还没进库的被判成超时：
  - `wait::sweep` 关 `time` `callback` 和待办类（`human`、缺材料）、`conn`；关 `event` 以前先照 W-58 在 `events`、`arrivals` 里找一遍。
  - `feed` `file` 由 `watch` 关：拉完（扫完）一遍、东西都进库以后，同一个事务里才调 `wait::due_watched` 关到期的；拉不到、目录不在，先不关。连着满 24 小时，或者连接已经删了，到期的照常关。`wait::sweep` 返回下次几点时，过期的 `feed` `file` 不算，不然会空转。
- W-110 `watching`：有开着的 `callback event feed file conn` 等待，或者带 `files` 的缺材料等待，就是真，自动拉起的 Gateway 不退：退了，回调没人接、文件没人扫。别的不算。
- W-60 回调网址 `…/hook/cb-<任务>-<mac>`，`mac` = `HMAC-SHA256(本机密钥, 任务编号)` 前 32 位，不用存（本机密钥是 32 个随机字节，写成十六进制放 `secrets/hook-key`，头一次用到时由 `Vault::set` 建；前面那截是 `[gateway] public_url`，没写就是 `gateway.json` 里的本机地址），走同一个 `accept`；任务结束后回 410 `this run has ended`。`?key=/job_id` 从正文取键，`?key=pay-1` 就是这几个字，不写是空；指的字段正文里没有，回 400 `body has no field '/job_id' (named by ?key=)`。一个任务最多收 1000 条，再来回 429 `too many callbacks for this task`，不落库；`trigger::full(rd) -> Vec<RunId>` 列出收满了、没结束的任务。
- W-61 同一步会重来而回调不带键的，检查时提醒：`steps.done: this step can run again; add ?key= so an old callback cannot match`。
- W-62 任务暂停时，`sweep`、`watch` 都跳过它的等待，返回的时刻也不算它，恢复后再看；回调照收。停着的时间不算在期限里，都走 `wait::shift`：合盖、关机时 `run` 空着，推全部（暂停着的任务除外，等恢复时一起推）；恢复任务时，`resume` 在自己的事务里带上编号调，只推它的，`slept_ms` 是暂停了多久：
  - 等你的（`human`、缺材料、`conn`）又用默认 `hold_days` 的（`spec.held`），`due_ms` 加 `slept_ms`。理由：电脑关了 8 天，或者周五暂停、周一恢复，回来不该全判超时。
  - 等你的、自己写了 `timeout` 的不加；停着的时候到了期的，改成现在加 60 秒，让把它带起来的那条回答先进来。
  - `callback event time feed file budget` 不动。
- W-63 `on.file` 等的文件，任务开始以后出现的都算。开始等的第一遍（`seen_files` 里还没有它那行空路径）：修改时间或创建时间晚于任务建立的，当场算到了；别的当起点记进 `seen_files`，之后照 W-28 比。认不出一种：任务开始以后、开始等以前，在同一块盘里挪进来的旧文件，它的两个时间都是旧的；等待还开着，再存一次就到。缺材料的步骤写了 `files` 的，文件到了由系统替你答：`approve::answer(by = System)`。别的待办，系统和事件都不能答。

### 8.3 等着不花钱，醒来先看一眼 {#auto-8-3}

- W-64 等待就是表里的一行：会话关掉，名额、资源锁、预留的钱都放掉，没有进程和线程。`sweep` 按最早的 `due_ms` 睡。
- W-65 醒来不直接接着跑：步骤重新过三关（R-49），总停、授权、流程停没停用、环境还在不在、钱够不够。等的时候目标或上游改了，改图那边已经把它作废重来。
- W-66 接着原会话时，第一句由 W 写：`You waited 2d 3h for "client reply". It arrived: <内容>. Files may have changed since; check before you go on.` 引号里是步骤标题，没写就是编号；写了 `on` 自己等的（W-123）是 `need`；等了多久写天、时、分里最大的两个，是零的不写。关等待时就把这一句当 `payload` 交给 `CloseWait`（只管自己停下来的步骤，`wait` `human` 步骤的 `payload` 是输出，不加字；`answer` 的答案早送进去了，照旧）；没有内容的（登录好了）是 `It arrived. Files may …`。外面来的内容（`wait::outside` 答真）先过 `shape::material` 再放进这一句：`from="event"`，`ref` 是等的那一样，流的名字、回调的键、信号名或文件路径（`route.md` M-175）；在 `CloseWait` 生效的同一事务把完整 `Label` 与 `runs.more` 里的 `labels` 合并，失败一并回滚。只把安全正文交作输出。后续步骤和恢复的会话先读合并后的任务标记再交付，不能只靠 `wait::outside` 或复扫已遮正文。

**为什么**：早到要接住：Inngest 不接（https://www.inngest.com/docs-markdown/durable-execution/primitives/step-waitforevent ）。回调网址带验证码，不然谁都能叫醒它。没选“把会话挂着等”：ADR-0008 撤掉了内核的 Park/Wake。

**现有代码**：没有等待表；`docs/03-adr/0008-withdraw-park-wake-async-via-inbound.md:1`。

**套用还是自己写**：理由同第 3 节，Restate、Temporal 还要另起服务。自己写约 450 行。

**怎么测**（`wait.rs`、`wait_due.rs`、`wait_on.rs`）：“撞上”表每行一例，另加 `only_you_close_an_approval`、`parallel_waits_same_key_out_of_order`、`pause_and_resume_moves_default_waits`（连着运行器的那条是 P15-R42 的 `eight_days_off_does_not_expire_your_asks`）。W-56 的表每行一例，另加 `model_says_budget_becomes_ask`。断电（`crash_wait.rs`）：每个函数提交前后各断；开、回调、超时、取消、重启随机排 1000 组，每条等待恰好一个结局。**发布硬门** `idle_hour_costs_nothing`：100 个任务等一小时（假时钟），模型请求 0、占用名额 0、会话进程 0；重启后剩余轮数、钱、到期时刻不变。不许误伤：`answer_after_restart_works`、`paused_run_keeps_callback`。

## 9 流程文件 {#auto-9}

### 9.1 写法 {#auto-9-1}

**做完是什么样**：一份 TOML（或同样结构的 JSON），看得懂、能改、能放进 git。

**怎么做**：步骤就是约定 5.2 的 `Node`，字段名一样，只加几处省写。`compile` 把它变成图的 JSON，再走 `graph::read`，`check` 在它里面跑。

| 段 | 写什么 |
|---|---|
| `format name about` | `format = 1`；名字；一句话 |
| `[inputs.x]` | 参数，和输出格式同一套写法，加 `default`；没写 `default` 的就是必填。开任务以前补默认值、查一遍，不合的不开工（`flow.md` F-119） |
| `[defaults]` | 每一步都用的 `model effort role tools preset never …`，和干活前要备好的 `image image_setup bins setup`、一条命令的上限 `memory cpus pids disk`（`base.md` B-229） |
| `[limits]` | `usd`、`time`（最长多久）、`steps`、`deadline`（到哪一刻，或 `+14d`）、`switches`（试满了还让不让系统改图换做法，0 = 不让，直接照 `[fail]` 办；没写用 `[run] switches`） |
| `[[trigger]]` | 第 1 节的规则，少写 `do.flow`，用 `inputs` 填参数 |
| `[[step]]` | 步骤。子图是 `[[step.body]]`，再里面 `[[step.body.body]]` |
| `output` | 最终结果，不写就是没有下游的那一步 |
| `[done] checks` | 整条流程的验收（第 12 节） |
| `[deliver] to files` | 交给谁；默认给你 |
| `[fail]` | 没做成怎么办：`tell`（默认）、`ask`（问你）、`flow`（改跑另一条） |
| `[[allow]]` | 要做哪些外部动作：`class conn target`。只是说明，不等于批准（11.1）；流程要用到的地址也写在这。`target` 能写 `"*"`：只去掉“没去过这个地方”这条理由，该批的照批（P-59） |
| `[[sample]]` | 试跑的样本（第 10 节） |

- W-67 省写：`model effort role agent tools skills need fallback env preset executor root never` 直接写在步骤上，编译进 `who`；`usd tokens max_steps time` 进 `limits`；`rounds attempts` 进 `tries`；`"30m" "2h" "3d"` 变毫秒：`after timeout time` → `after_ms timeout_ms time_ms`。`image image_setup bins setup memory cpus pids disk` 只能写在 `[defaults]`，写在步骤上报 `steps.w.setup: image, image_setup, bins, setup, memory, cpus, pids and disk go in [defaults] or in a role file, not on a step`；上限写错了照 `base.md` B-220 报，键名是 `defaults.memory` 这种。
- W-68 `model` 写条目名，或 `@small` `@main` `@strong`（用途，由 M 换成你配的；模板只用这种）。
- W-69 报错写到行：`flows/a.toml:14: steps.write.prompt: no step "fnd"; did you mean "find"?`。编译后的按步骤名回去找行，找不到就只写路径。
- W-70 出错的去向不用画边：重试、换模型、返工是步骤自带的（约定 5.5），整条没成看 `[fail]`。
- W-119 **`[fail]` 由 `trigger::on_ended` 办**：照流程开的最上层任务收成 `incomplete`、`failed`（取消的不算），同一个事务里办一次，记在流 `flow:<名>` 里，`task retry` 以后再没成不重复办。`tell`：不另做，结果通知本来就会说。`ask`：同一个事务里调 `approve::propose`（和 W-113 一样），命令是 `task retry <任务>`，`extra` 带标题（你写的那句）、正文 `left`（F-91：做成了什么、缺什么、试过什么）、两个按钮的字（`Try the failed steps again`、`Leave it as it is`）、`run`（任务编号，抹字时靠它找）和 `due_ms`（照 `hold_days`，到点当 `drop`）。命令待办不挂在任务上，所以同一个事务里后面的 `approve::on_ended`（L-116）收不走它。你后来自己敲 `task retry` 做成了，再点它：没有可重来的，什么都不做。`flow`：`task::create` 开那条流程，它声明过的参数里有 `run` `status` `left` 的就填上，别的不给；`cause` `hops` 照 W-38，超过 `[auto] hops` 就不开、告诉你一次。那条流程没发布过，`flow check` 就报毛病（W-75 ④）。

### 9.2 三个例子 {#auto-9-2}

也是模板库的前三个。

```toml
format = 1
name = "daily_research"
about = "Weekday mornings: what changed on a topic, with links"
inputs = { topic = { type = "string" } }
limits = { usd = 2.0, time = "1h" }
[[trigger]]
when = [{ cron = "0 8 * * 1-5", tz = "America/New_York" }]
inputs = { topic = "solid-state batteries" }
[[step]]
id = "plan"
kind = "agent"
model = "@strong"
effort = "high"
prompt = "Write 3 to 6 search questions on {{inputs.topic}} for the last 24 hours. Skip what the notes already cover."
out = { type = "array", maxItems = 6, items = { type = "string" } }
[[step]]
id = "find"
kind = "map"
over = "{{steps.plan.output}}"
at_once = 3
pass = "any"
[[step.body]]
id = "dig"
kind = "agent"
model = "@small"
effort = "low"
tools = ["search", "fetch"]
prompt = "Answer with at least two sources and links: {{item}}"
[[step]]
id = "write"
kind = "agent"
model = "@main"
effort = "medium"
prompt = "One page, lead with what changed; one line if nothing did. Use only: {{steps.find.output}}"
checks = [{ use = "sources_open" }]
```

```toml
format = 1
name = "compare_quotes"
about = "Ask vendors, wait for replies, compare, you decide"
inputs = { item = { type = "string" }, vendors = { type = "array", items = { type = "string" } } }
limits = { usd = 5.0, deadline = "+14d" }
allow = [{ class = "send", conn = "mail" }]
fail = { ask = "Not enough quotes came back. What next?" }
[[step]]
id = "each"
kind = "map"
over = "{{inputs.vendors}}"
pass = { at_least = 2 }
[[step.body]]
id = "ask"
kind = "tool"
tool = "mail__send"
args = { to = "{{item}}", subject = "Quote request", body = "Price and delivery time for {{inputs.item}}, please." }
checks = [{ use = "sent" }]
[[step.body]]
id = "reply"
kind = "wait"
needs = ["ask"]
on = { feed = "mail/inbox", if = { ref = "inputs.event.body.thread", eq = "{{steps.ask.output.thread}}" } }
timeout = "5d"
[[step.body]]
id = "read"
kind = "agent"
model = "@small"
effort = "low"
prompt = "Extract the quote: {{steps.reply.output}}"
out = { type = "object", required = ["price", "days"], properties = { price = { type = "number" }, days = { type = "integer" } } }
[[step]]
id = "table"
kind = "agent"
model = "@strong"
effort = "high"
prompt = "Compare in a table, recommend one. null = no answer. {{steps.each.output}}"
checks = [{ use = "numbers_match" }]
[[step]]
id = "pick"
kind = "human"
ask = "Which quote do you want? {{steps.table.output}}"
timeout = "7d"
```

```toml
format = 1
name = "review_document"
about = "Three read, one fixes, until nothing real is left"
inputs = { file = { type = "string" } }
limits = { usd = 4.0 }
deliver = { files = ["{{inputs.file}}"] }
[[step]]
id = "fix"
kind = "loop"
max_rounds = 3
until = { ref = "steps.judge.output.ok", eq = true }
[[step.body]]
id = "read"
kind = "map"
over = ["facts and numbers", "logic and gaps", "a first-time reader"]
[[step.body.body]]
id = "note"
kind = "agent"
effort = "medium"
prompt = "Review {{inputs.file}} for {{item}}. List real problems. An empty list is fine."
out = { type = "array", items = { type = "string" } }
[[step.body]]
id = "edit"
kind = "agent"
model = "@strong"
effort = "high"
writes = ["{{inputs.file}}"]
prompt = "Fix the real problems in {{inputs.file}}, change nothing else: {{steps.read.output}}"
[[step.body]]
id = "judge"
kind = "agent"
model = "@small"
needs = ["edit"]
prompt = "Which of these are still in {{inputs.file}}? {{steps.read.output}}"
out = { type = "object", required = ["ok"], properties = { ok = { type = "boolean" } } }
```

### 9.3 一句话变成流程，跑着改 {#auto-9-3}

- W-71 agent 自己写这份文件，不另做翻译器。对话里说“把刚才这套存成流程”，或 `openagent flow new "<一句话>"`（一个普通任务，工具单里带上 `flow`；`--like` 的把模板原文放进材料），它用 `flow` 工具取 `guide`（格式、例子、能用的工具、角色、连接），写出 TOML，`check`、`try`，照报错改。
- W-72 给你看每步谁做、什么模型、哪些外部动作、多少钱、后面五次几点；要不要等你点头照 W-81。取不到本机时区、不知道给谁，才当场问。
- W-73 `flow new --from <任务>`：拿它最后一版的图，去掉已失败且在最后有效版本中废弃的分支，保留合法但本次条件未命中的分支。提交时的 `inputs` 变成参数。DW08 只存定义、引用与限制，保留生成图的步骤，不固化运行时展开、私有结果、授权、密钥或会话。先存草稿，换输入试跑后再按原流程发布。
- W-74 **跑着改**：`task patch` 只改这一次；`flow save --from <任务>` 才写回流程，成为新草稿。
- W-136 **`flow save` 碰到有毛病的文件：照存成草稿，把毛病列出来；发布才拦。** 读得成流程文件的都存，回 `Saved draft 'cyc'. It cannot be published yet, 1 problem:`，下面一行一条，就是 `flow check` 的那几条（W-75），退出码 0，`--json` 里是 `problems`；没有毛病只回 `Saved draft 'cyc'.`。`flows.graph` 编得出来就存编出来的，编不出来存空对象 `{}`，`publish` 永远从原文重新编。读不成的（语法错、YAML、没有 `name`）不存，报行号，退出码 1。`publish` 有毛病照 W-80 拒，`--anyway` 也不行。会话用 `flow` 工具存是同一个函数，回话里带着毛病。断电：一个事务，存了就是整份。理由：写到一半的流程要放得下、明天接着改；拦在存这一步，只能把它留在别处，改完再搬回来。

**为什么**：没选“模型写代码当流程”：跑前没法查，跑着没法改。**现有代码**：读 TOML 照 `crates/agent-std/src/config/loader.rs`。**套用还是自己写**：用 `toml`，约 450 行。

**怎么测**（`flow_read.rs`）：`three_examples_compile`、`toml_and_json_same_graph`、`error_has_line_number`、`from_run_roundtrip`。只读，没有断电。不许误伤：`one_step_flow_ok`。

## 10 发布前检查和试跑 {#auto-10}

**做完是什么样**：不花钱、不碰外面，几秒内看到怎么走、哪几步走不到、大概多少钱、和上一版差在哪。

- W-75 `flow check` 收 `{ name }` 或 `{ text }`，一次列全。错：①图（F 的 C01–C24：引用、类型、成环、循环没上限）；②名字不在；③没有合格的模型（`route::pick` 空跑）、缺工具、连接、密钥、程序；④子流程没发布过；⑤规则不对（来源、条件里的格子一起查，W-4；`wait` 步骤的 `on` 一样）；等一个没人开的门（`wait` 写了 `on = { hook = "ci" }`，启用的连接、开着的规则、这份文件自己带的规则都没写它）：`no rule or connection opens the hook 'ci'; add hook and secret to [events] in its connection file, or add a rule`，`trigger add` 登记的规则要开这样一条流程的，也这样报；⑥验收里的命令会改外面（`verify::touches_outside(run)` 回的那整句原样用，`tests`、`command` 的 `run`、`failing` 都查；带 `{{…}}` 的等跑的时候再查）；`state` 的工具不是只读：`state can only call read-only tools`（`verify.md` V-36、V-40）；⑦ 一定会被拒的 `tool` 步骤：照它开工时的样子（权限档、`never:` 用 `App::plan` 合，约定 10.2）调一次 `would`，和 W-94 看类别是同一次，答 `Deny` 就报，写明是谁定的：`steps.order: this flow rules out "pay", so this step can never run`（步骤、规则写了 `agent` 的，连那个岗位和它往上各级团队的 `never` 一起查）；权限档、角色带来的是 `steps.order: rule 2 (mine.toml:9) denies "pay", so this step can never run`。`body` 里的、子流程（要钉的那一版，前面加 `steps.buy: flow 'kit': `）里的都查。这份文件自己的规则、正在用 `trigger add` 登记的规则，把它写的和带着的 `never`（W-127、`team.md` A-90）一起交进来查，开头换成 `this rule rules out`，规则登记不上。**说不死的只提醒**：参数里有 `{{…}}`、填上以后类别可能变的（`act.md` P-11 那三处，和 `bash` 的命令），写 `steps.mail: may be refused when it runs, depending on {{inputs.to}}`；照这次的 `inputs` 已经走不到的（W-78 的 `not_reached`）不报；说不准走不走得到的（自己写了 `when`、在 `choose` 的分支里、上游有这两样的），写 `steps.order: this rule rules out "pay"; it will be refused if this step is reached`。`buy = false` 又写 `never = ["pay"]` 当保险，是对的写法，不许逼你拿掉那句。理由：每晚 02:00 的任务，前面几步做完、钱也花了，到这一步才 `denied`，第二天早上才知道。只提醒：W-94 会自动加的验收；`wait` `human` 没写超时；用回调却没配 `public_url`；`would` 答要问、又没有长期授权盖住的，不只是对外的动作（`step 'ask' will stop and ask you each time`）；W-61。
- W-76 `flow try` 在临时目录（`work/try/<编号>`，开着时占一把文件锁）里另开一个完整的运行器，跑完就删；每次 `flow try` 开头，把锁没人占的旧目录一起删：假时钟（没事做就跳到下一个到期时刻）、叫 `trial` 的模型协议、替身工具。只有外面是假的。
  - 模型：用样本的；没有就按 `out` 造一个最小的合格值；没写 `out` 就回 `sample output`。
  - 工具：只读又不联网的真跑，别的用样本或造一个；**一个外部请求都不发**。
  - 等待用样本里的事件，没有就跳到超时；待办选第一项；要跑命令、问模型的验收（`About` 里 `runs`、`model`）算“过”，报告里写明。最多 30 秒。
  - **`--real <步骤>`**（可以重复写）：点名的步骤用真模型，别的照旧用假的；工具仍是替身。没有这一步：`--real: no step 'wrtie'; did you mean 'write'?`。开跑前打印大约花多少（`budget::estimate` 里这几步的高值）：`Real model for write: about $0.42. It stops there; a call already running may go over.`。超过 `[flow] try_usd`（默认 1 美元）先不跑：`blocked: try write with a real model, about $1.80 | rule: [flow] try_usd = 1 (config.toml) | to allow: --yes, or raise try_usd`。**这个数是估的，不叫硬上限**：试跑的 `limits.usd` 写成它，到了就停，报告里写 `stopped at the $1.20 you agreed to`；正在跑的那一次停不了，花超了写 `stopped after $0.80: one call cost more than the $0.42 you agreed to`。真模型的时间不算进 30 秒；实花多少写进报告，每笔也用 `budget::outside`（L-121，`label` 是 `try:<流程>`）记进正式账本，算今天的。理由：假模型看不出提示词好不好。
- W-77 `[[sample]]`：`name inputs steps tools events`，加 `expect = { status, ran, not_ran, output }`。有样本就全跑，对不上就是没过。
- W-78 报告：`{ problems, notes, plan, not_reached（哪一步、因为哪个条件）, cost: { low, high, rough }, next, diff, samples }`。费用用 `budget::estimate`：`low` 按走到的步骤，`high` 按循环、重试、批量都到顶，不超过 `limits.usd`。
- W-79 `diff` 比编译后的两张图：步骤的增删改（到字段），模型、上限、规则变了什么，**新要做的外部动作排最前**。

**为什么**：没另写“模拟执行器”：两套走法迟早不一样。不自动穷举分支：说清哪里没走到，写的人加样本。**现有代码**：`trial` 照 `crates/agent-runtime/src/testkit/fake_provider.rs` 写。**套用还是自己写**：自己写约 550 行。

**怎么测**（`flow_check.rs`、`flow_trial.rs`）：`trial_makes_no_network_call`、`real_run_stops_at_the_agreed_amount`、`real_run_says_when_one_call_went_over`、`check_that_changes_outside_is_reported_before_publish`。“几秒内”由计时基准看（P15-D32 的 `flow_check_and_try_stay_quick`），不当必过检查。断电：试跑中断，正式库没变（真模型花的钱已经记下的还在），临时目录下一次 `flow try` 时删掉。不许误伤：`notes_do_not_block_publish`、`ordinary_test_command_as_check_publishes`。

## 11 版本、停用、复用 {#auto-11}

### 11.1 草稿、发布、停用、回退 {#auto-11-1}

```sql
CREATE TABLE flows (
  name TEXT NOT NULL, version INTEGER NOT NULL, state TEXT NOT NULL CHECK (state IN ('draft','published','disabled')), source TEXT NOT NULL,
  fmt TEXT NOT NULL, graph TEXT NOT NULL, hash TEXT NOT NULL, by TEXT NOT NULL, at_ms INTEGER NOT NULL,
  pack TEXT /* 从哪个包自动发的；内置的、你自己发的是空 */, PRIMARY KEY (name, version)) STRICT;
CREATE UNIQUE INDEX flows_draft ON flows (name) WHERE state = 'draft';
```

`flow_file::parse(text, fmt) -> Result<FlowFile, Vec<Problem>>`；`get(tx, app, name, version: Option<u32>) -> Result<Flow, NoFlow>`，不给版本就是最新发布的；停用着的回 `NoFlow::Off(Blocked)`，放开的命令是 `openagent flow enable <名>`；图有毛病、又没有旧版可用的（W-84）回 `NoFlow::Bad(Vec<Problem>)`，毛病列全；没有这个名字、这一版的是 `NoFlow::Missing`。最新那版是从包里自动发的（`flows.pack` 有值，W-84），先问 `App::off(Pack, <包名>)`：包停了、删了（`packs.lock` 里没有在用的也算），一样回 `NoFlow::Off`，话和放开的命令照 `App::off` 给的那句（停着的 `pack enable`，卸了的 `pack add`），它的规则到点照 W-82 记一行跳过；你自己改过、发过的那版不看包。开新的都走 `get`，只在这里问；`publish(tx, app, name, from: 草稿|文件|旧版本|shipped（内置、包里现在的原文，W-84）, by) -> Result<u32, Vec<Problem>>`；`pay_note(&Flow) -> Option<String>`（W-81 付款那一行，谁发布谁印：P15-W17 的命令、流程页）；`missing(tx, run, path, name, version) -> Result<AskId, DbError>`（W-88）；`names(rd) -> Vec<Named { name, about, inputs /* 参数的声明 */ }>`，发布过、没停用的，M 拿去对你的原话（`route.md` M-162）。文件只收 TOML 和 JSON：`parse` 见到 `.yaml` `.yml`，或者没说是哪种、第一行像 `name: x` 的，回一条 `flow files are TOML or JSON; this looks like YAML`，不逐行报错。

- W-80 命令走 `publish_tested(core, app, name, from, by, anyway) -> Result<u32, Vec<Problem>>`：先在事务外查全套（`check`）（`tool` 步骤没写 `out` 的，先照 `runner.md` R-194 填上）、跑样本，都过了才开一个事务调 `publish`：再查一遍不用看盘的（`inside`；事务里不许读文件），定下子流程的版本（写进图），草稿变 `published`，换掉它的规则。跑样本时草稿又改了：`the draft changed while its samples ran; publish it again`。理由：样本要跑几十秒，不能占着写库的事务。发布后不再变。样本没过可以 `--anyway`，检查没过不行。内容没变就不发新版。
- W-81 **发布不等于批准**：`allow` 列给你看，默认每次照问；你可以当场勾“这条流程以后都行”，那是另一条授权，单独收。`class = "pay"` 的没有这一勾，发布时印一行 `Payments in this flow ask every time. To allow them up to a limit: openagent allow add pay --flow x --max "20 USD"`：付款的授权要带上限（`act.md` P-34），这里没处填。会话里的 agent 发布，照 W-50 的表；要你点头的走 `approve::propose`（种类 `command`，命令就是 `flow publish x`），点以前只有草稿。`flows.by` 记谁发的：你点了头的记你，会话直接发的记 `session:…`；你把会话那版原样再发一次，不出新版，`by` 改成你。理由：跑的时候比不比权限（R-150）就看它。
- W-82 停用 `flow disable x`：新的不开，**在跑的停在安全点**（`drain`，L-77）。`do.flow` 是它的规则一个字不改：到点照常走到 `release`，`flow_file::get` 说停着，那一行就记 `skipped: flow 'x' is disabled`，不通知、不算没做成；`trigger list` 在那几行现算一句 `flow 'x' is disabled`。`flow enable x` 以后从下一次到点接着跑，停着那段每次都已经记成跳过，没有要补的；你单独停的规则本来就没人动。理由：和总停一样现算，放开时不用一条条改回来。做法是先给 `flow:x` 设总停（`stop::set`），再改库，所以立刻生效；改库的事务里往流 `flow:x` `note` 一条，写明谁停的。`flow enable` 不管库里什么状态，都清掉 `flow:x` 那条总停，断在两步中间重敲一遍就好。会话里发来的停用只拦新的，不动在跑的。你停掉的，会话里要重新打开先变待办（约定第 7 节）：最后那条停用的 `note`、总停里的 `by`，有一处是你就算。理由：`resume --all` 会清空 `stops.json`。
- W-83 回退 `flow publish x --from 3`：第 3 版的原文发成新的一版，只影响以后开的。
- W-84 `flows/x.toml` 是你改的那份，库里是发布过的；改了没发布，跑的还是旧版，并提示 `flows/x.toml has unpublished changes`；`flow run ./x.toml` 直接跑那份文件。包里和内置的第一次用到时自动发成第 1 版，`by` 是 `system`；以后每次 `get` 比一下原文（从 `app` 里拿，不读盘）的摘要，和最新发布的不同，就在同一个事务里照 W-80 发下一版，只做检查（`inside`，缺密钥、缺程序的到开工时再说），不跑样本。检查不过就继续用旧版，提示一次 `flow 'x' changed but has problems; still using version 3`；没有旧版可用的，照毛病报（`NoFlow::Bad`），不开任务。在跑的不动。理由：不比的话，升级修好的模板永远用不上。可信项目里的，名字前加 `<项目编号>/`。包里的流程写短名字，编译时先认它自己带的（`base.md` B-111）。
  - 最新那版不是 `system` 发的（你或会话改过、退回过）就不自动发，每份新原文只说一次 `the built-in 'x' changed; your version 3 is still used. To go back to it: openagent flow publish x --from shipped`（包里的是 `the pack's 'x' changed; …`）。`--from shipped` 把现在的原文发成新的一版，`by` 记 `system`，以后又跟着升级走。理由：没有这条路，改过一次就再也回不去。
  - 自动发的那版里，新增、改过的 `[[trigger]]` 存成 `off`（`why = waiting for your yes`），各提一条 `trigger enable <名>` 的命令待办（带这一版的 `rev`，正文是规则全文和后面五次几点），点了才开；包再升级、规则又变了，旧的那条作废，照新的提；文字没变的不动。理由：你只是跑一次模板，没说过要它天天跑。
  - 升到 0.4.0 第一次开机，每条流程（你自己发的也算）最新发布的那版带 `[[trigger]]`、库里没有对应规则的，照上一条存成 `off`、各提一条待办；只做一次，`pack_data` 的 `auto/old_flows` 记着。理由：发布时还没有规则，原文没变又不发新版，不补就永远不跑。

### 11.2 跑着的不变，收权限马上变 {#auto-11-2}

- W-85 任务记着流程版本、编译好的图（在自己的事件里）、`config_pin`（角色、提示词、包的版本）。子流程的版本发布时就定了；它发新版时提示 `2 flows use this: a, b. Publish them again to pick up version 4`。
- W-86 例外，每次动作前读最新的：授权、停用、总停、密钥（总表见约定 10.6）。
- W-87 开工的准备（模型、材料包、环境）每开始一步现做。
- W-88 要的版本没了（换了机器、恢复了备份）：不算失败，步骤排着，原因 `flow`，一条待办 `Flow 'x' version 3 is not here.`，选 `Use version 5`（给那一步 `patch` 版本）或 `Stop this task`；把那一版 `import` 回来就自己继续。

### 11.3 导入导出、重放、升级 {#auto-11-3}

- W-89 `flow export x`：原文、它用到的子流程、一段 `needs`（工具、连接、角色）；不带密钥、授权、历史。`flow import` 存成草稿，规则不开，缺什么列出来。放进能力包的 `flows/` 就是分享。
- W-90 `flow replay <任务> [--version n]`：把那次的输入、每步输出、工具结果、收到的事件变成样本，在第 10 节的环境里再走一遍。`--save` 存进 `[[sample]]`，以后每次发布都跑。
- W-91 `format` 是整数。旧格式读进来时在内存里一级级升（`const UPGRADES: &[fn(&mut Json)]`），库里原文不动，所以程序退回旧版照样能读。太新 → `flow format 3 is newer than this openagent supports (2); upgrade openagent`。

**为什么**：LangGraph 恢复时用最新图（https://docs.langchain.com/oss/python/langgraph/backward-compatibility ），旧任务会对不上。版本没了也不判失败：补回来就能接着做。**现有代码**：没有。**套用还是自己写**：自己写约 500 行。

**怎么测**（`flow_store.rs`、`flow_port.rs`）：`v1_waiting_while_v2_published`、`missing_version_is_asked_about_once`、`rollback_of_a_pack_flow_sticks`、`auto_published_template_asks_before_its_timer_runs`、`resume_all_does_not_forget_who_disabled_it`。断电（`crash_flow.rs`）：发布提交前后各断，规则和版本一起新或一起旧。不许误伤：`publish_does_not_touch_running`。真驱动器走到子流程那一步的两条在 P15-M36（`way_end_to_end.rs`）：`missing_version_blocks_then_import_resumes`、`broken_flow_inside_a_running_task_is_not_asked_about`。

## 12 模板库和最低限度的验收 {#auto-12}

- W-92 内置四个，`flow_file/library/*.toml`：上面三个加 `weekly_report`（收集、写、送）。`flow list --templates` 看，`flow new --like compare_quotes "<你的情况>"` 照着改。都带样本，CI 每次都 `try`。
- W-93 每次运行都验收，不看谁触发的。没写任何 `checks` 的流程，编译时在最后加一个 `check` 步骤 `auto_done`，`checks = [{ use = "has_output" }, { use = "auto" }]`；写了 `deliver.files` 的，每个文件再加一条 `{ use = "file", path = "<那个文件>" }`。每项查什么归 V（V-16）。`[defaults]` 写了 `never`、最后却没有一步带检查的，也加 `auto_done`，只放 `{ use = "kept", no_class = […], all = true }`。送没送到不在这里查：发给你是任务结束以后的事，由渠道重试，`task list` 多写半句 `not delivered yet`（C-87），`task show` 那一行写着到了哪一步（`runner.md` R-227）。
- W-94 会对外发东西却没写 `checks` 的，发布时自动加，提示一行，**不挡**：`steps.ask: added checks = [{ use = "sent" }] because it sends something outside`。`tool` 步骤的类别是 `outward` 以上又不是 `own`，给它加 `sent`；流程写了 `allow`、由 agent 看情况发的，给 `[done]` 加 `auto`：真发了才查 `sent`（V-16），这次没东西可发不算没做成。只加进编译好的图，原文不动。

**为什么**：说发了其实没发，最难发现；自动加，比拦着让你补写省事。**现有代码**：没有。**套用还是自己写**：约 80 行加四份 TOML。**怎么测**（`flow_library.rs`）：`every_template_checks_and_trials`、`empty_output_is_incomplete`、`external_write_without_checks_gets_sent`；编译是纯函数，没有断电；不许误伤 `sending_to_myself_needs_no_checks`。

## 13 五种说法 {#auto-13}

**做完是什么样**：五句话各落在一处，都能看、停、设到期、撤、限次、静音。

- **1 做到满足为止**（持续目标）：一天内能做完的用 `loop` 步骤；要很多天的用规则加 `end.when`，每晚推进一点：

```toml
name = "coverage_80"
root = "~/code/app"
when = [{ cron = "0 23 * * *", tz = "Asia/Shanghai" }]
do = { goal = "Raise test coverage, then measure it. Leave a note for the next night.", out = { type = "object", required = ["coverage"], properties = { coverage = { type = "number" } } } }
end = { when = { ref = "inputs.result.coverage", ge = 80 }, checks = [{ use = "command", run = "python3 cov.py --min 80" }], times = 20, at = "2027-02-01" }
usd = 3.0
```

  每晚一个新任务，靠小本子接着上次（W-44）；`inputs.result` 是这次的输出，是它自己报的；`checks` 是另外量的，两样都够才算到（W-138），上次量出来的数带进下一晚。写了 `end.when` 的，中间不打扰，达到那次告诉你；连着 3 次 `result` 一样就停用，把试过的办法交给你（W-112）。
- **2 降价告诉我**（条件监控）：第 1 节那份 `price_watch`。没变化 0 次模型、0 条通知；降一次说一次，满 3 次或到三月一号结束。
- **3 下次有人提到就提醒我**（条件待办）：

```toml
name = "falcon_contract"
when = [{ mention = ["falcon"] }]
do = { notify = "Someone mentioned falcon. You wanted to send them the contract." }
end = { times = 1, at = "2027-06-30" }
```

- **4 以后都用这个模板**（长期指令）：没有“什么时候”，所以不是触发规则，是一条 `kind = "rule"` 的记忆（N-25）。agent 调 `memory add` 记下 `For weekly reports, use template p81…`，文件存成长期保留的交付物，以后写周报就带进材料。`memory forget` 撤；能带到期日。这一句第 4 批才接上（P15-N22）；第 3 句的规则第 3 批就能登记，听对话、听渠道的那两处也是第 4 批才接上（P15-N05、P15-C15）。
- **5 缺材料就等我**（持久等待）：那一步交 `blocked { need: "the signed quote", files: ["inbox/*quote*.pdf"] }`，别的步骤照跑。待办写 `Needs: the signed quote. Drop it in inbox/; if this stays open, answer here.`，提醒照 L-50；文件一到，接着原会话做。`task cancel` 撤；没写 `timeout` 的等 7 天（`hold_days`），到期只放弃这一步。

**现有代码**：没有。**套用还是自己写**：前面几节的组合，另加约 30 行。**怎么测**（`sayings.rs`）：每句从登记到结束一例；`list_pause_expire_revoke_all_four`；断电：等的时候重启，文件照样叫醒它；不许误伤 `slow_but_moving_goal_continues`。

## 14 两个工具和命令行 {#auto-14}

- W-96 `timer`（默认带着）：`action`（`set` 默认、`list` `cancel` `next` `now`）、`name`、`text`，时间选一个：`at` `in_minutes` `every_minutes` `cron`（带 `tz`）`when_file` `when_task`；只是提醒你一声的带 `remind = true`：登记成 `do.notify`，到点只发通知、不叫模型，对话开着关着都一样；要 `look`、`mention`、`hook` 的，用 `rule` 交第 1 节那种 TOML；长期的可以带 `quote`（W-116）。旧规格的行为都留着（`docs/04-spec/15-phase3.md:168`）：立刻返回 `scheduled <name> for <RFC 3339，UTC>`，目标是调用它的会话，错过的只补一次；`TimerSink` 换成 `Control`。`set` 给的 `name` 是这个会话或你建的那条，就**改那一条**：只换这次给了的几样，`rev` 加一，已经 `ended` 的接着开，回改前、改后和后面五次；没给名字、名字没人用，才新开。别人建的同名：`a timer named 'x' already exists (made by …); pick another name`。理由：你说“改成每三小时”，不该多出第二条。说明：`Get called back later: at a time, repeatedly, or when a file appears or a task ends. Use it instead of sleeping or polling. Setting an existing name changes it.`
- W-97 到点那句话以 `Trigger{name}` 的来源进会话（`crates/agent-kernel/src/event.rs:177`）。会话关了就存着，下次打开时送，同时发一条通知（每天、每隔几分钟的例外，见 W-120）。
- W-120 **终端关着，每天的活照做。** `cron`、`every_minutes` 定的、送给终端里那种直接对话的，到点时要是没有对话进程订着 `session:<编号>`（R-101，只看内存，不碰文件），就不存着等：改开一个后台任务，目标是那句 `text`，目录、权限、标签照登记时存的 `origin`（W-51），做完照 C-89 告诉你，结论也留一条给那个对话。关着的时候最密一小时一次，中间的不补；通知照 `tell = "change"`（交 `no_change` 的不说，W-52），带一个按钮 `Stop this schedule`（`trigger disable <名>`）；打开对话就回到原来那么密。关着也要更密的，用 `rule` 写 `do.goal`，或你自己 `trigger add`，不受这条管。对话开着的，照旧送进去。`at`、`in_minutes` 的一次性提醒、带 `remind` 的都不变。理由：你说“每天早上做”，不会每天早上先开着终端等它。
- W-98 **在任务的步骤里用**，就是让这一步睡：返回 `OK. End your turn now; you will be called back at …`。是不是在步骤里由 `trigger add` 判：`tx.origin()` 有 `parent`、又是一次性的，不建规则，只回那一刻（`Added.sleep_ms`）。会话停下时没交结果、却定了钟，就是 W-56 的 `time` 那一行，到点接着原会话。
- W-134 **同一步既问了你、又定了钟：钟照走，谁先到听谁的。** 停稳时两样都有，报 `Blocked{need: "answer", detail: "<那一刻的 UTC 毫秒>"}`（`runner.md` R-133）；开的还是挂在那条问题上的一条等待，`due_ms` 写那一刻。
  - 钟先到：等待算“到了”，接着原会话，第一句 `You waited 1h. No answer yet to "Which region?". The question is still open; go on with what you can.`；待办留着，你之后答了，照旧作为一条消息送进会话。它再停下、那句还没答，就接着等你，这次没有钟。
  - 你先答：接着原会话送答案，后面加一行 `Your timer for 15:00 is off. Set a new one if you still need it.`；那个钟作废，到点什么都不发生。
  - 断电：只有 `waits` 里一行，关只关一次（W-59），重开以后先提交的那样算。理由：原来只认“等回答”，定了钟也不响，它想“一小时没人答就按欧洲的做”做不到；你答完旧钟再响一次，又会把它从手上的活里叫出来。
- W-99 `next` 只在规则开的任务里有用，命令调 `look::set_next`（W-45），回实际用的间隔：`next look in 4h (you asked for 6h; the most is 4h)`，没夹就只有前半句。`now` 回现在几点：本地、UTC、时区名。
- W-100 `flow`（不默认带）：`action` 是 `guide check try save publish run list show`，另有 `name path inputs version`。
  - W-100 的 run 指定已发布版本时固定 name、version 和 inputs，与 R-136 提交 What::Flow 走同一校验和 R-150 权限判断。批准只适用于核准的定义和范围，不能由同名、相似描述或新版本继承。缺参、停用、未发布或撤权不自动换版、生成新计划或执行本地草稿。明确指定文件的原路径另判。
- W-101 命令行：`trigger add|list|show|edit|run|enable|disable|delete|preview|test|arrive|drop`，`list` 有 `--agent --waits`；`flow` 是 `new check try save publish enable disable list show run export import replay`。`trigger add` 收文件，或 `--every 1h --notify "…"` 这种短写法，开任务的能带 `--whenever`；`trigger run` 有 `--missed`（W-135）；`trigger show` 另印这条规则最近 5 条 `notice` 的时刻和字（去重键以 `trg:<规则>:` 开头的）：第 4 批以前不弹通知，在这里看；`flow run` 建任务用 `tx.origin()`，会话跑的比不比权限照 R-150；`trigger edit <名> <文件> --rev <看到的>`，不写 `--rev` 就是现在这版。`flow list` 有 `--templates`，`flow new` 有 `--from --like`，`flow try` 有 `--real --yes`，`flow publish` 有 `--from --anyway`，`flow export` 有 `--to`。

**现有代码**：工具照 `crates/agent-std/src/tools/read.rs`。**套用还是自己写**：自己写约 600 行。**怎么测**（`tool_timer.rs`、`tool_flow.rs`、`flow_cmd.rs`、`cmd_flow.rs`）：`returns_rfc3339_utc`、`setting_the_same_name_changes_it`、`timer_in_step_frees_slot`；断电：登记后立刻断，钟还在；不许误伤 `cancel_own_timer_no_ask`。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 最短 1 分钟 | 空转烧钱 | 要秒级盯的 | `1m` | `loop` 步骤；`[auto] min_every` | `loop_can_wait_seconds` |
| 事件不能决定跑什么 | 外人指挥你的 agent | 想按内容分流的 | 开 | 几条规则各带 `if`；用 `choose` 步骤 | `if_routes_to_two_flows` |
| 没人在场、读过外来内容，或是子 agent、流程步骤登记的，长期规则要点头（W-50、W-105） | 网页种下定时；没人管的定时 | 夜里 agent 自己排活；想分工的 | 开 | 带上你的原话 `quote`；点一下；你自己 `trigger add`；一次性的不用点 | `chat_user_present_daily_rule_no_ask`、`quoted_daily_rule_needs_no_click`、`subagent_one_shot_sleeps_step` |
| 会话登记的规则多要权限，点一次头（W-117） | 借规则绕开自己的上限 | 真要多一样工具的 | 开 | 点一下，以后不再问；你自己 `trigger add` | `rule_with_more_rights_asks_once` |
| agent 登记“做到为止”要带检查（W-139） | 它报个数就算到了 | 说不出怎么查的目标 | 只管会话登记的 | 用 `review` 拿你的原话当标准；你自己 `trigger add` 不拦 | `your_own_goal_rule_needs_no_check` |
| `end.when` 要配 `out`（W-102） | 永远不成立的停止条件 | 想先跑跑看的 | 开 | 加一行 `out`；或只写 `times` `at` | `goal_without_end_when_needs_no_out` |
| 等你回答的，不收手工送达（W-106） | 会话替你点头 | 你自己图省事 | 开 | `openagent ask answer <编号>` | `manual_arrive_closes_callback_wait` |
| 离开超过 `catch_up` 的事件不自动补（W-135） | 出差回来几百份任务一起开工 | 真想一件件补的 | `7d` | `openagent trigger run <名> --missed`；规则里写长的 `catch_up` | `three_days_away_runs_every_one`、`waiting_in_line_is_not_being_away`、`old_file_dropped_in_while_running_still_fires`、`second_pull_after_coming_back_runs` |
| 防绕圈、排队 20000 | 互相触发、洪峰 | 真要接龙、大批导入 | 8 跳、每小时 20 次 | `own = true`、`per_hour = 0`、`[auto] hops`；`settle` | `burst_of_900_all_run` |
| 通知要验签、5 分钟内、1 MiB | 伪造、重放 | 钟不准的、正文大的 | 开 | 改 `skew`、`max_kb`（最大 10 MiB，再大的存成文件，通知里写地址）；用 `token` | `clock_off_4_min_ok`、`skew_and_size_are_configurable` |
| `look` 只许只读 | 每小时误发一次 | 查询也要写的接口 | 开 | 不写 `look`，把它放进流程 | `rule_without_look_always_runs` |
| 补跑 7 天 | 旧事重来 | 月报 | `7d` | 改 `catch_up` | `weekly_report_runs_after_long_weekend` |
| 一条规则看 2 万个文件（W-28） | 扫盘太重 | 大仓库 | 20000 | 样式写窄；`[auto] watch_files` | `big_repo_narrow_glob_ok` |
| 拉取最短 10 秒（W-30） | 被对方限流 | 急着看的 | 平时 60 秒 | 改 `poll`；对方会发通知的用 `hook` | `feed_is_pulled_every_minute_unless_set` |
| 一个任务收 1000 条回调（W-60） | 回调刷爆库 | 上千个回执的 | 1000 | 用 `hook` 规则；分几个任务 | `callbacks_stop_at_a_thousand_per_run` |
| 小本子的话（W-44） | 提示词越滚越长 | 想记很多的 | 4096 字节 | 长的放文件，记路径 | `long_note_is_sent_back_and_note_stays_private` |
| 真模型试跑超价先问，到了说好的数就停（W-76） | 试一下花一大笔 | 试贵模型的 | 1 美元 | `--yes`；`[flow] try_usd` | `cheap_real_run_starts_at_once` |
| 验收里不许有改外面的命令（W-75 ⑥） | 验收时把东西推出去 | 想拿 `git push` 当验收的 | 开 | 做成流程里的一步 | `ordinary_test_command_as_check_publishes` |
| 一定会被拒的步骤不能发布、不能登记（W-75 ⑦） | 半夜跑到那一步才停，前面的钱白花 | 收件人开跑才知道的；写了 `never` 却没有一步会犯的 | 开 | 去掉那一步，或从 `never` 里拿掉那一类；带 `{{…}}` 的只提醒 | `a_ban_no_step_breaks_is_fine` |
| 检查不过不能发布 | 半夜才发现写错 | 想先跑跑看的 | 开 | 照报错改；`flow run ./x.toml` | `notes_do_not_block_publish` |
| 对外发东西没写验收，自动加 `sent`（W-94） | 说做了其实没做 | 发了也不想查的 | 开，只提示不挡 | 自己写一条 `checks`，以你的为准 | `sending_to_myself_needs_no_checks` |
| 3 次结果一样就停（W-112） | 白花钱 | 推进很慢的 | 3 | 点 `Keep it running`；`end.stall = 0` | `slow_but_moving_goal_continues`、`same_answer_is_fine_when_nothing_new_is_expected` |
| 终端关着时，对话里定的重复活最密一小时一次（W-120） | 随口一句“每 5 分钟看一眼”，人走了还一直开任务 | 真要关着也每 10 分钟干一次的 | 只管终端里直接对话定的 | 用 `rule` 写 `do.goal`；你自己 `trigger add` | `daily_work_runs_with_the_terminal_closed` |

## 要别人提供

骨架卡先放：

- 第 1 批（G04）：`waits` 和它的两条索引进 `v1.sql`；8.2 节代码块里的 `WaitSpec On OnWhat NewWait WaitKind WaitError` 照抄，九个 `wait::*` 空函数。
- 第 2B 批（G06）：`flows` 和它的索引进 `v3.sql`；P15-W03、W04 说明里“骨架先放”的类型和函数；`wait/store.rs` 的 `wait::outside(rd, run, path) -> Result<bool, DbError>`（答假，用 `seam!` 包好）：P15-M30 这一批就要问，P15-W02 填。
- 第 3 批（G07）：`arrivals triggers firings seen_files` 和它们的索引进 `v4.sql`；第 2、3、4、7、8.1 节代码块里的类型和函数，P15-W02、W05、W08 到 W10 说明里“骨架先放”的；第 4 节的 `named`、`KINDS` 写全（P15-W02、W08 同时做，都要它）；`builtin()` 里登记 `ext:callback`（空的 `wait/on.rs` 的 `Callback`，这样填它的卡不用改 `extra.rs`）、`ext:changed`。约定第 15 节 W 那一行的别的函数，谁先用到，就在那一批放空的。
- 第 3 批（G07）另要：第 7 节代码块，和 P15-W11、W15、W16、W17、W23 说明里“签名”后面的全部类型和空函数（`look::clean` 答 `Ok(())`，`look::last` 用 `seam!` 包好）；`builtin()` 里登记空的 `timer`、`flow` 两个工具，`timer` 的名字加进默认清单；`guide.md` 放空文件，`flow_file/mod.rs` 放空的 `LIBRARY`；`What::Goal` 加 `end` 时，`task/create.rs` 组好图就调一次空的 `shapes::ends`。
- 第 4 批（G08）：P15-W25 说明里 `again.rs` 的三个空函数（`last` 回空，`round` 回 0，`pending` 回假）。

还要：R 办 `OpenWait` 时传 `connect::known`（第 1 批是空函数，一律答没有），`submit` 拦太长的 `note`（W-44）；L 的 `ask` 从 `body.wait` 取 `NewWait`（W-57）；S 把整份 `HookReq` 交给 `accept`；S 的 `doctor` 列出 `trigger::full`（W-60）。

## 要改约定

没有，都已收进 1.5 版。

## 拿不准

- 云端服务的回调要有公网地址，1.5 不管隧道；没有就用拉取。
- 没留存档点的地方（P-79、P-80）查不到是谁写的，可能当成别人写的多跑一次，由每小时 20 次兜住。
- 项目是拷过去的（不是改名），等文件的步骤会把原来就有的文件当成新到的，早醒一次；醒来先看一眼（W-66）。少见，先不管。
- 任务开始以后才有规则启用同一个流：这之间的几条，后开的等待看不到。少见，先不管，照 `timeout` 走。

## 卡片草稿

```json
[
{"id":"P15-W01","title":"等待：开和关","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/wait/store.rs"],"tests":["wait.rs","crash_wait.rs"],"after":["P15-R03","P15-F11"],"covers":["WAIT-02","WAIT-03"],"what":"W-56 里 `wait`、`human`、缺材料、`conn` 几行（含记 `held`），W-57（④ 找早到的归 P15-W02）、59、109；`conns`"},
{"id":"P15-W21","title":"等待：到点和认账","stage":"1","tier":"strong","size":"L","owns":[],"edits":["crates/agent-runner/src/wait/store.rs","crates/agent-runner/tests/crash_wait.rs"],"tests":["wait_due.rs"],"after":["P15-W01"],"covers":["WAIT-02","WAIT-03"],"what":"W-56 里 `answer`、`time`、`budget` 几行，W-107；W-59 里谁先提交谁算；W-62（含 `shift`）、64、110，W-108 里 sweep 那一半（“先找一遍”归 P15-W02）。发布硬门在这里只证到“没有要开的会话、账上没动”，整机版在集成卡"},
{"id":"P15-W02","title":"等外面的事；看在等什么","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/wait/on.rs","crates/agent-runner/src/wait/view.rs"],"edits":["crates/agent-runner/src/wait/store.rs","crates/agent-runner/tests/crash_wait.rs","crates/agent-runner/src/tools/submit.rs","crates/agent-runner/src/exec/session.rs"],"tests":["wait_on.rs","crates/agent-cli/tests/task_show_waits.rs"],"after":["P15-C09","P15-C51","P15-C52","P15-R17","P15-R24","P15-W21"],"covers":["WAIT-01","WAIT-02","WAIT-03","TRG-04"],"what":"W-55、58、61、63、65、66、123，`connect.md` C-26 里 `submit` 说明那一句；W-57 ④ 和 W-108 里先找早到的；W-60 里算网址、验 `mac`、取键；`wait::view` 填上以后，任务视图和 `task show` 自己就印出来"},
{"id":"P15-W03","title":"流程文件读成图","stage":"2B","tier":"normal","size":"L","owns":["crates/agent-runner/src/flow_file/read.rs","crates/agent-runner/src/flow_file/compile.rs"],"tests":["flow_read.rs"],"after":["P15-F03","P15-F06"],"covers":["WF-01"],"what":"W-67–70、91、93；W-127 里流程文件那半；`base.md` B-288 里流程那张表"},
{"id":"P15-W04","title":"流程的版本","stage":"2B","tier":"strong","size":"L","owns":["crates/agent-runner/src/flow_file/store.rs"],"edits":["crates/agent-runner/src/task/create.rs"],"tests":["flow_store.rs","crash_flow.rs","crates/agent-cli/tests/task_run_flow.rs"],"after":["P15-W03","P15-L12","P15-F24","P15-B47","P15-R24"],"covers":["WF-03","WF-04"],"what":"W-80 里的 `publish`，先只查图和子流程；W-81–88（W-82、84 里规则那半归 P15-W17）；照流程建任务以前过 `flow.md` F-119（`runner.md` R-32）"},
{"id":"P15-W05","title":"规则的格式","stage":"3","tier":"normal","size":"M","owns":["crates/agent-runner/src/trigger/rule.rs"],"tests":["trigger_rule.rs"],"after":["P15-F04"],"covers":["TRG-01","TRG-06"],"what":"W-1–4、102、115、127（规则那半）、138 的写法、139"},
{"id":"P15-W06","title":"时间","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/trigger/time.rs"],"edits":["crates/agent-runner/src/trigger/rule.rs"],"tests":["trigger_time.rs"],"after":["P15-W05"],"covers":["TRG-01"],"what":"W-5–13，向量由写卡人给"},
{"id":"P15-W07","title":"到点、开工、收尾","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/trigger/fire.rs"],"tests":["trigger_fire.rs","crash_trigger.rs"],"after":["P15-W06","P15-R08"],"covers":["TRG-01"],"what":"第 3 节，含 W-114，W-112、113 里停用和建待办；`enqueue` 先做 W-33 的时间类、W-35"},
{"id":"P15-W23","title":"同一件事只做一次","stage":"3","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/trigger/fire.rs","crates/agent-runner/tests/crash_trigger.rs"],"tests":["trigger_dedupe.rs"],"after":["P15-W07"],"covers":["TRG-05"],"what":"W-33 里写了 `object version` 的和事件类，W-34、36、37、39，W-135"},
{"id":"P15-W08","title":"里面的事件、提到、因果链","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/trigger/events.rs"],"edits":["crates/agent-runner/src/task/view.rs","crates/agent-runner/src/trigger/fire.rs"],"tests":["trigger_events.rs"],"after":["P15-C52","P15-P09","P15-W23"],"covers":["TRG-02","TRG-05"],"what":"W-19–22、38"},
{"id":"P15-W09","title":"外部通知","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/trigger/hook.rs"],"edits":["crates/agent-runner/src/trigger/rule.rs","crates/agent-std/src/mcp/spec.rs","crates/agent-runner/src/connect/cmd.rs","tests/data/keys/connection.toml"],"tests":["trigger_hook.rs"],"after":["P15-B15","P15-W02","P15-W08"],"covers":["TRG-03"],"what":"W-23–26、W-137；W-60 里收回调（410、429、400）和 `trigger::full`；自己填头名字的 `hmac` W-121"},
{"id":"P15-W10","title":"文件、拉取、对账","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/trigger/watch.rs","crates/agent-runner/src/trigger/files.rs"],"edits":["crates/agent-runner/src/wait/store.rs","crates/agent-runner/src/trigger/fire.rs"],"tests":["trigger_watch.rs"],"after":["P15-C09","P15-W02","P15-W07","P15-W08"],"covers":["TRG-04","TRG-09"],"what":"W-27–31、103，W-108 里 watch 那一半"},
{"id":"P15-W11","title":"看一眼、小本子、间隔","stage":"3","tier":"normal","size":"L","owns":["crates/agent-runner/src/trigger/look.rs"],"edits":["crates/agent-runner/src/trigger/fire.rs","crates/agent-runner/src/task/view.rs","crates/agent-runner/src/task/shapes.rs","crates/agent-runner/src/drive/plan.rs","crates/agent-runner/src/drive/admit.rs"],"tests":["trigger_look.rs"],"after":["P15-R18","P15-R26","P15-V02","P15-W07","P15-W09"],"covers":["TRG-07","TRG-08"],"what":"W-40–46，含 `set_next`；W-138：`end.checks` 跟到最后一步、`on_ended` 里看结论；W-46 的清理（`look::clean`，`trigger::clean` 已经在调）"},
{"id":"P15-W13","title":"管规则","stage":"3","tier":"normal","size":"L","owns":["crates/agent-runner/src/trigger/cmd.rs","crates/agent-cli/src/cmd/trigger.rs"],"edits":["crates/agent-runner/src/trigger/fire.rs","crates/agent-runner/src/approve/propose.rs"],"tests":["trigger_cmd.rs","crates/agent-cli/tests/cmd_trigger.rs"],"after":["P15-B53","P15-L07","P15-W09","P15-W10","P15-W11","P15-W15"],"covers":["TRG-06"],"what":"W-47–52、54、105、106、116、117，W-30 里登记时试拉的那一次；W-101 的 `trigger`，`list` 里带上 W-82 那句 `flow 'x' is disabled`；W-113 里点了以后"},
{"id":"P15-W24","title":"恢复备份、项目搬家以后，规则还是原样","stage":"3","tier":"strong","size":"S","owns":["crates/agent-runner/src/trigger/moved.rs"],"edits":["crates/agent-runner/src/trigger/cmd.rs","crates/agent-runner/src/ops/restore.rs","crates/agent-cli/src/cmd/trigger.rs","crates/agent-cli/tests/cmd_trigger.rs"],"tests":["trigger_moved.rs"],"after":["P15-S41","P15-W11","P15-W13"],"covers":["TRG-06"],"what":"W-104、W-118（含换人的 `trigger::reassign`）：`trigger::{rebase, moved, reassign}`，都在调用方的事务里做；W-111：`trigger disable`、`trigger delete` 碰上更严的状态不改（改 `trigger/cmd.rs`）"},
{"id":"P15-W25","title":"每天的活接着上一次做，只重做变了的","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/trigger/again.rs"],"edits":["crates/agent-runner/src/trigger/rule.rs","crates/agent-runner/src/trigger/fire.rs","crates/agent-runner/src/trigger/watch.rs","crates/agent-runner/src/tools/timer.rs","crates/agent-runner/src/flow_file/guide.md","crates/agent-runner/src/drive/idle.rs"],"tests":["trigger_again.rs"],"after":["P15-N15","P15-W13","P15-W18","P15-W22"],"covers":["TRG-07","TRG-01"],"what":"W-124、W-125；`runner.md` R-170 ③、R-171 里问 `trigger::pending` 的那一处"},
{"id":"P15-W26","title":"天天重开的任务，今天这封照发，同一天不发两遍","stage":"4","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/action/store.rs","crates/agent-runner/src/approve/later.rs","crates/agent-runner/src/approve/session.rs","crates/agent-runner/src/db/project.rs"],"tests":["trigger_turn.rs"],"after":["P15-A13","P15-L21","P15-W25"],"covers":["TRG-07"],"what":"`ledger.md` L-154：`actions.turn`，`look`、`intend`、`biz_key`、`later_` 编号只认这一回；“你否过的”（L-47）也只看这一回；`runs.turn` 在 `rebuild` 里照抄；验收只数这一回的，合起来走一遍"},
{"id":"P15-W22","title":"timer 工具","stage":"3","tier":"normal","size":"M","owns":["crates/agent-runner/src/tools/timer.rs"],"edits":["crates/agent-runner/src/trigger/fire.rs","crates/agent-runner/src/trigger/cmd.rs","crates/agent-runner/src/wait/store.rs"],"tests":["tool_timer.rs"],"after":["P15-W13"],"covers":["TRG-08","TOOL-11"],"what":"W-96–99、W-120、W-134"},
{"id":"P15-W15","title":"发布前检查、和上一版比","stage":"3","tier":"normal","size":"L","owns":["crates/agent-runner/src/flow_file/check.rs","crates/agent-runner/src/flow_file/diff.rs"],"edits":["crates/agent-runner/src/flow_file/store.rs"],"tests":["flow_check.rs"],"after":["P15-W04","P15-W05","P15-L18","P15-V02","P15-W06","P15-W09"],"covers":["WF-02","WF-07"],"what":"W-75、78、79、94；把完整的检查和自动加的 `sent` 接进 `publish`"},
{"id":"P15-W16","title":"试跑、样本、重放","stage":"3","tier":"strong","size":"L","owns":["crates/agent-runner/src/flow_file/trial.rs","crates/agent-runner/src/flow_file/sample.rs"],"edits":["crates/agent-runner/src/flow_file/store.rs"],"tests":["flow_trial.rs"],"after":["P15-W15","P15-W02"],"covers":["WF-02","WF-05"],"what":"W-76（含 `--real`）、77、90；`publish_tested`：把跑样本接在 `publish` 的事务前面（W-80）"},
{"id":"P15-W17","title":"流程命令、导入导出","stage":"3","tier":"normal","size":"L","owns":["crates/agent-runner/src/flow_file/cmd.rs","crates/agent-runner/src/flow_file/port.rs","crates/agent-cli/src/cmd/flow.rs"],"edits":["crates/agent-runner/src/flow_file/store.rs","crates/agent-runner/src/trigger/fire.rs","crates/agent-runner/src/route/way.rs"],"tests":["flow_port.rs","flow_cmd.rs","crates/agent-cli/tests/cmd_flow.rs"],"after":["P15-W16","P15-W19","P15-W13"],"covers":["WF-03","WF-05","WF-06"],"what":"W-73、74、89；W-101 的 `flow`，含 `list --templates`（W-92）、`try --real`，`new \"<一句话>\"`、`new --like` 归 P15-W18；换掉流程的规则接进 `publish` 的事务（W-53、80），自动发的先问、以前发布过的补问一次（W-84）；`[fail]`（W-119）；停用、启用流程（W-82）；`route.md` M-38 那句从这里开始说，`model stats --about flows` 接上命令（M-131）"},
{"id":"P15-W18","title":"flow 工具和写流程的说明","stage":"3","tier":"normal","size":"S","owns":["crates/agent-runner/src/tools/flow.rs","crates/agent-runner/src/flow_file/guide.md"],"edits":["crates/agent-runner/src/flow_file/cmd.rs","crates/agent-cli/src/cmd/flow.rs","crates/agent-cli/tests/cmd_flow.rs"],"tests":["tool_flow.rs"],"after":["P15-W17"],"covers":["WF-01"],"what":"W-71、72、100、136；W-101 里的 `flow new \"<一句话>\"`、`flow new --like`（W-92）"},
{"id":"P15-W19","title":"模板库","stage":"3","tier":"light","size":"S","owns":["crates/agent-runner/src/flow_file/library/daily_research.toml","crates/agent-runner/src/flow_file/library/compare_quotes.toml","crates/agent-runner/src/flow_file/library/review_document.toml","crates/agent-runner/src/flow_file/library/weekly_report.toml"],"edits":["crates/agent-runner/src/flow_file/mod.rs","crates/agent-runner/src/flow_file/store.rs"],"tests":["flow_library.rs"],"after":["P15-W16"],"covers":["WF-06","WF-07"],"what":"W-92、93"},
{"id":"P15-W20","title":"五种说法从头走到尾","stage":"3","tier":"normal","size":"M","kind":"tests","owns":[],"tests":["sayings.rs"],"after":["P15-W11","P15-W13","P15-V02"],"covers":["GOAL-10"],"what":"第 13 节第 1、2、3、5 句；第 4 句要用记忆，归 P15-N22"}
]
```
