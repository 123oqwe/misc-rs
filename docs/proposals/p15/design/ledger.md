# 账本 `ledger`（L）

## 0 一句话 {#ledger-0}

每一笔钱、每次批准、每件发出去的事、每份交付物都有一行记录，断电重启后还对得上。钱用完停下来问，加了接着做。一句“停”，几秒内停下来，停不到的当场点名。

## 条目对照

| 条目 | 在哪一节 | 卡 |
|---|---|---|
| BUD-01 | 1.1、1.2、1.3 | L03、L04、L06 |
| BUD-02 | 2 | L05、L17 |
| BUD-03 | 3 | L03、L04、L05 |
| BUD-05 | 10 | L02、L12、L16 |
| BUD-07 | 4 | L03、L04、L06 |
| BUD-08 | 6 | L22、R35 |
| BUD-10 | 5 | L17、L18 |
| ACT-04 | 8 | L10、L11、L15 |
| ACT-05 | 9 | L20 |
| ACT-10 | 7 | L07、L08、L09、L15、L19、L21、L24、L25、C18 |
| ACT-12 | 11 | L07、L10、L15 |
| ART-01 | 12 | L13、L14、L23、V16 |
| LOOP-09 | 13 | L01 |

写法说明：文中“会话”指 Gateway 里跑的会话，“对话”指你在终端里直接开的那个（它不碰 `runner.db`，约定 3.1）。行数都是估计。钱的单位是微元（百万分之一美元）。代码块里的类型和函数都是 `pub`，省了不写。

## 1 账户和预留 {#ledger-1}

### 1.1 一笔钱记到哪几个账户 {#ledger-1-1}

**做完是什么样**：今天、项目、团队、岗位、角色、任务、某一步都能各设一个上限，谁先到顶谁生效。子任务花的钱一定算在父任务头上。

**怎么做**

| 账户编号 | 管什么 | 上限从哪来 |
|---|---|---|
| `all@2026-12-22` | 今天没人看着的活花的（有人看着的、你本人聊的不进来，L-27、L-28） | `[budget] day_usd`、`day_steps` |
| `project:<编号>` | 一个项目（清单里的“账户或工作区”这一级） | `cost limits` 命令，写名字也行，先过 `project::find`（`memory.md` N-54） |
| `team:<名字>` | 团队；部门就是上级团队，一路往上每级都记 | 团队设置（A 调 `set_limit`） |
| `agent:<名字>` | 一个岗位 | 岗位设置（A 调 `set_limit`） |
| `role:<名字>` | 一个角色 | `cost limits` 命令 |
| `run:<编号>` | 一个任务，含它叫出来的全部子任务 | 提交时写的，没写用默认（第 4 节） |
| `run:<编号>/<路径>` | 一个步骤，或一个 map、loop、flow | 图里的 `limits`；建任务、改图时 R 调 `set_limit` 抄过来 |
| 一次尝试 | `holds` 里的一行 | 每次给一片（1.2） |

- L-1 一笔花费同时记到**一组**账户，不是一条单父链。组里有：步骤和包着它的 map、loop、flow（写了上限才有）→ 本任务 → 沿 `parent_run` 到根的每个任务（连同父任务里开出它的那一步，如果那一步写了上限）→ 岗位 → 岗位所在团队到最上级 → 角色 → 项目 → 今天。函数 `chain(rd, who, now) -> Vec<String>`，去重。 RT-A 首次直接委派把会话及额度版本的共享约束并入整条后代链。该约束只限额，不新增供应商消费，见 L-22。
- L-2 `project team agent role` 每级有两行：总的 `x`，和当天的 `x@日期`（本机时区）。账户第一次用到时建；上限空着就是只记不限，后来才设时已花的数是现成的。
- L-3 每天的上限存在一行 `x@day` 里（只有上限，不记花费），新的一天第一次用到时抄一份。改 `x@day` 时顺手改今天那行；在待办里点“再加一份”只改今天那行。`all@day` 的上限换配置快照时从 `[budget] day_usd`、`day_steps` 抄；用你自己那份全局配置，不看项目里的：几个项目共用一个总账。
- L-4 子任务写的上限只是多加一道顶，不是另发一笔钱；写得比父任务剩的多也照收。
- L-5 预留行和花费行都存下当时的那组账户（一列 `accounts`，空格隔开）。花费记进**预留那一刻**的那组，所以半夜跨天的一片算前一天，最多差一片。
- L-5a 钱和 token 每种账户都能限。步数任务能限，每种账户的当天（`x@day`）也能限；时长和重试次数只有任务能限，不另存数，直接从 `attempts` 里数。重试 = 每一步从第二次起的尝试，第一次不算，所以 300 项的批量任务顺利跑完是 0 次。一次尝试的时长 = 终点 − `started_ms` − `idle_ms`，终点是 `parked_ms`、`ended_ms`、现在里第一个不空的（`runner.md` R-123），所以等人、断网、总停、合盖、关机，和做完以后隔了几天又接回来的那段，都不算。

```rust
// budget/accounts.rs
fn open(tx: &mut Tx, run: &RunMeta, limits: &Limits, attended: bool) -> Result<(), DbError>; // 建 run: 账户；没写上限又没人看管的填默认（tx.app 给的那个项目的配置）
fn unattend(tx: &mut Tx, root: &RunId) -> Result<(), DbError>; // 人走了，见 L-27
fn set_limit(tx: &mut Tx, account: &str, to: &LimitSet, by: &By) -> Result<(), ApiError>; // 每一项：不动 | 不限 | 数
fn raise(tx: &mut Tx, account: &str, add: &LimitSet, by: &By) -> Result<(), ApiError>;
fn reopen(tx: &mut Tx, run: &RunId) -> Result<(), DbError>; // 做完的任务重开，上限改成已花加一份（L-29）
fn left(rd: &Reader, who: &Payer, now: u64) -> Result<Room, DbError>; // 每一项还剩多少，和是哪个账户卡的
fn share(a: &Account, kind: ShortKind) -> (u64, Option<u64>); // 这一份用了多少、一共多少（L-155）；Account 是 accounts 表的一整行
fn raises(rd: &Reader, account: &str, to: &LimitSet) -> Result<bool, DbError>; // 会话发来的 `cost limits` 归约定第 7 节哪一档，分派时问它
fn carve(tx: &mut Tx, from: &RunId, to: &RunId, micros: u64) -> Result<Carved, DbError>; // Ok | NoLimit | Short { left: u64 }
```

- L-112 `carve`：子任务转成独立任务时（`team.md` A-38），从父任务的上限里划一份给它，和 `task::detach` 在同一个事务。父的上限减掉 `micros`，它的上限设成 `已花 + micros`，从这一刻起另算一份（L-155）；父的余钱（`上限 − 已花 − 已预留`）不够就是 `Short`，两边都不动，由调用方说 `only $0.80 is left in this task`；父没有上限是 `NoLimit`，不划，只给它设上限。以前花的留在父任务头上。

**为什么**

- 任务树和团队树不是同一棵：甲把一步交给乙，这笔钱既算甲的任务，也算乙的岗位。
- 不先把钱按份切给每个步骤：用不完的退不出来。都从任务的池子里一片一片拿，**没拿走的就是机动额度**。
- 旧规格要改掉：子会话按“剩余 ÷ 并发数”分（`docs/04-spec/14-phase2.md:650`）；后台子会话另有一份（`docs/04-spec/15-phase3.md:194-198`）；每日上限靠扩展现加（`docs/04-spec/15-phase3.md:541`）。

**现有代码**：内核只认每个会话两个上限 `Limits { max_steps, max_cost_micros }`（`crates/agent-kernel/src/event.rs:154-163`），照用。账户全是新的。

**套用还是自己写**：约 300 行。几条 `UPDATE` 就够，不值得引记账库。

**怎么测**（`tests/budget_accounts.rs`）：甲的任务交给乙一步：甲花的记甲、乙花的记乙、父任务两笔都有，总额只算一次；三级团队每级都涨；今天加的额度明天不在；父剩 1 元、子任务写 5 元，只能花到 1 元；`carve` 之后父上限正好少了划出去的数，不够时两边一分不动。不误伤：一个上限都没设，不拦任何任务。

### 1.2 预留、续片、退回 {#ledger-1-2}

**做完是什么样**：几个 agent 同时抢最后一份钱，只有一个拿到；一个会话最多比给它的那一片多花一次模型调用。

**怎么做**

```rust
// budget/hold.rs
struct Payer<'a> { session: &'a str, run: &'a RunId, path: &'a str, attempt: u32,
    agent: Option<&'a str>, role: Option<&'a str>, review: bool, take: Take }
enum Take { Eighth /* 自带的会话、一次性调用 */, Half, Own /* 后两个给外部 agent，L-8 */ }
struct Meter { used: u64, steps: u32, context: u64, waiting_since: Option<u64> } // 从会话日志折出：已花、步数、最近一次 context_used；最后一个是从几点起在等钱
enum Hold { Go { limits: Limits }, Wait { until_ms: u64 }, Short(Short) } // limits 是绝对值，直接交给内核
struct Short { account: String, kind: ShortKind, need: u64 /* 再调一次要多少：钱是那个 n（微元），token 是一次估的数，别的写 1 */, why: Option<Blocked> } // Money Tokens Steps Hours Retries Price；why 只有 Price 有，price_blocked 给的
fn hold(tx: &mut Tx, who: &Payer, model: &ModelEntry, m: &Meter, keep: Option<u64>) -> Result<Hold, DbError>;
fn close(tx: &mut Tx, session: &str) -> Result<(), DbError>; // 会话停着等人、尝试结束：退掉剩的，删这一行；没有这一行就什么都不做
fn check(rd: &Reader, who: &Payer, model: &ModelEntry, m: &Meter, now: u64) -> Result<(), Halt>; // 只读；调模型前那个钩子用
// budget/sweep.rs，L-157：fn heard(tx: &mut Tx, run: &RunId)、fn alone(tx: &mut Tx, run: &RunId, yes: bool)，都回 Result<(), DbError>；不是你本人的聊天什么都不做
enum Halt { Stopped(Stop), Refill, Short(Short) }
```

- L-6 一次调用大概多少钱（`one_call(price: Option<&Price>, risk: &Price, context: u64, out: u64) -> u64`，在 `budget/price.rs`，选模型时 M 也用它）：`n = max(最近一次上下文, 30000) × 输入价 + out × 输出价`，`out` 平常是 8000，严格模式见 L-158；按这个模型的价格算，两项加起来以后只向上取整一次，各自取整会多算。提示超过分档门槛就用高的那一档。
- L-7 还剩多少：对这组账户里每个设了钱上限的，算 `上限 − 已花 − 已预留 − 留给审查的`，取最小，记作 `left`。都没设上限就是“不限”。“已预留”不另存：把 `holds` 整张读出来（运行会话、一次性调用和 L-22 的未结委派），`accounts` 里带这个账户的加起来。 RT-A 父和无关调用照扣全部未结占用。已绑定的子及后代取片时，对共享约束只用委派内可用，即本次委派尚未划出、未花且无在途争议的剩额，替代该项全局余数，不与全局相加。按原调用、额度版本及当前子链核权，兄弟委派、在途片和已划给其他会话的金额不能用，失配停发。其余账户、审查留款和各项限制仍逐项取严。L-9 准入预查和 L-8 事务划拨同算，提交前重读余额，竞争失败不出站。
- L-8 给一片：`片 = min(max(left ÷ 8, 2n), left − n)`；“不限”时片是 `8n`。外部 agent 一次占得大（`connect.md` C-234），看 `Payer.take`：`Half` 把 `÷ 8` 换成 `÷ 2`，“不限”时片是一份 `task_usd`，写了 `"none"` 的不设；`Own` 先拿这一步自己那个账户剩下的全部，别的账户照 `Half` 算，取小的，别的都不限就是自己那份全部；所以它自己那个账户上，`已花 + 已预留` 会比上限多一个 `n`（本来就许它多花一次回答），别的账户照旧不超。预留 = 片 + n。交给内核的上限 = `已花 + max(片, 1)`。多出来的那个 `n` 就是内核在每一步**之间**才查上限、所以可能多花的那一次。 RT-A 带限额对话的首次分配与子创建同事务，在 L-22 的共享余额中保留本次明确要的份额。只按本份初始可用额截顶一次，争用不把原请求改小。子会话在已占份额内照本条取片。
- L-9 `left < n` 就是不够。卡住的那个账户还有别的会话占着预留、而且等了不到 60 秒 → `Wait`；满了 60 秒，**再看钱是花掉了，还是只被占着**：`上限 − 已花 ≥ n`，占着的会话里又有一个在真跑（停在 `agent` 里等子 agent 的不算，这里只看是否真跑，不套用 R-122 的文件占用例外）→ 还是 `Wait`，不建待办，`task show` 写 `waiting for money another step is holding`；它停稳就退（L-12），下一轮 `sweep` 放行。别的 → `Short`。占着的只剩下在等子 agent 的，也是 `Short`：不然父等子、子等钱，谁都不动。理由：四步并行、一步交给 claude，它先占走一半，第四步一分钟后就来问你加钱，其实才花了几毛。另有一种 `Wait` 不管 60 秒：这个任务有开着的“开工前先问一句”（L-36），等你点了才往下算。
- L-10 `hold` 先退掉这个会话原有的预留再重新算，断电重来不会预留两份。
- L-11 会话到顶停下（`Suspended{Budget}`）：同一个事务里记完账、再 `hold`，得到 `Go` 就发 `Resume{Budget{limits}}`。内核要求新上限大于已花，L-8 保证了。
- L-12 会话停稳了、这次尝试还没结束（等批准、等回答、等加预算、去验收、待查、暂停、断网、总停）就 `close`（远程机器连不上的除外：执行器自己报来的 `Parked(Offline)` 不退，那边还在花，`connect.md` C-71；这头断了网，是工人自己判的，照退）：预留退回池子，`holds` 那一行删掉，和尝试结束时是同一个函数。已经停着等的，再按总停、暂停不动它的钱：该退的停下那一刻退过了，断着线的那一份留着，到接着跑（L-10 重算）或者这次尝试结束才退。父会话在 `agent` 工具里等子 agent 不算停着，不退：它收尾还要用。接着跑以前要重新拿。内核只在 `Suspended{Budget}` 时才收新上限，所以别的情形（批完、返工、`Start{same}`、恢复）把内核现在的上限（从日志折）当 `keep` 传，预留要等于 `那个上限 − 已花 + n`。剩的不够这么多、但还够调一次（`left ≥ n`）→ 有多少留多少，照样接着跑：内核那道上限不动，花到了由 L-118 那一眼停下来重新要；连 `n` 都不够，才先不接着跑，按 L-9 处理。
- L-13 步数也按片给：内核的 `max_steps = 已走步数 + min(剩余步数, 200)`。每个会话都设，不管有没有钱的上限。步数不像钱那样先占住，几个会话同时要，最多会超出“同时跑的个数 × 200 步”：它只防停不下来，不用准。
- L-156 **token 也先占住。** 这组账户里有一个设了 token 上限的，`holds` 那一行的 `tokens` 写这个会话下一次调用估多少：`ledger` 里它最后一笔 `model` 记的数（L-23 的算法），还没调过的、一次性调用的，30000 + 8000。都没设的写 0，什么都不多查。
  - 只有自己一个：没到上限就给，和以前一样，最后一次可能越过去。估的数只用来和别人排队，不拿来说“不够”：上限写 20,000 的小活，照样开得了工。
  - 有别人占着：`已花 + 别人占着的 + 自己估的` 不超过上限才给；超过的答 `Wait`，等满 60 秒照 L-9 再看一眼（比的是 `上限 − 已花` 够不够自己估的），真不够才答 `Short{Tokens}`。钱和 token 哪样不够报哪样。
  - `settle` 记一笔主模型的账时，同一个事务里把这一格换成这一次的数：它马上要再调一次。`close` 连行一起删。
  - `check`：已花到了上限答 `Short{Tokens}`；有别人占着、而且 `已花 + 全部占着的（连自己）` 超过上限，答 `Refill`，回去重新 `hold`。`hold` 先删自己那行再算（L-10），几个会话同时被叫回来也是一个个排开。
  - 最多超出：一次调用，不是几个会话各一次。步数不占（L-13）。断电：和预留同一行。
  - 理由：没有价格的订阅、本机模型，token 上限是唯一管用量的顶。只看已经记下的数，限 200,000，四个会话在 190,000 时一起看，都没到，各再调一次就到 350,000。
- L-14 价格是 0 的模型：预留 0，不设花费上限，只给步数那一片。
- L-15 审查份额：图里有“要模型来审”的验收时，根任务账户的 `reserve_micros = 这一份的上限（L-155）× review_share`。普通步骤算 `left` 要减掉它，审查（`review = true`）不减；审查每花一笔减一笔，减到 0 为止。图改了，R 调 `budget::set_review(tx, run, bool)`，要不要留记在 `noted` 的 `review`；重新给一份时（`reopen`、`unattend`）在同一个事务里照它重算。理由：天天重开的任务，拿累计的上限去乘，每天花 1 美元的一个月后整份都留给了审查，普通步骤一开工就没钱；只扣不补，第二天起就没有给审查留的了。

`slice` 这个算式放在 `agent-flow::budget::slice`（F），这里只管查表和写表。

**为什么**

- 查和扣在一个事务里，“同时抢最后一份”只有一个成功。放在事务外面查会被冲破：https://github.com/dbos-inc/dbos-transact-py/issues/940 。
- 每次拿剩余的八分之一，人多人少都够分。不每次调模型前去库里要：上限写在会话自己的日志里，Gateway 死了这道顶还在。
- L-12 不退的话，八个会话都停在等批准上，就把一天的额度占死几天。非要留足才接着跑的话，等你点头那几天里别的活花掉一点，这一步就停下来要你加钱，其实剩的还够它做完。L-9 抢钱最多等 60 秒，锁不死。

**现有代码**：每步之前查上限 `crates/agent-kernel/src/decide/common.rs:7-36`；加预算 `crates/agent-kernel/src/decide/resume.rs:29-54`。都照用。

**套用还是自己写**：约 350 行。

**怎么测**（`tests/budget_hold.rs`）：上限 5.00、n 是 0.35 时第一片正好 0.70、预留 1.05；只够一个、两个会话同时要，一个 `Go` 一个 `Wait`，占着的那个还在跑就接着等，钱真花掉了才变 `Short`；等批准时 `held` 是 0，批准后拿回原来那么多，剩的不够那么多、还够调一次的也照样接着跑；返工时预留和内核上限对得上；审查份额留着时普通步骤 `Short`、审查 `Go`。随机 1000 组：每次 `Go` 后 `已花 + 已预留 ≤ 上限`（`Own` 的步骤自己那个账户许多一个 `n`），全部结束后 `holds` 是空的。断电（`tests/crash_budget.rs`）：预留后没起会话、续片后没发 `Resume`、记账提交前各断一次，重开后账平、接着跑。不误伤：四步并行、额度 5 元，四步都能马上开始。token：`two_sessions_want_the_last_tokens`、`tokens_are_held_for_the_next_call`、`small_token_limit_still_starts`。聊天：`chat_nobody_watches_stops_after_one_share`。

### 1.3 对账 {#ledger-1-3}

**做完是什么样**：断在哪一步，账都会自己对回来。

**怎么做**

- L-16 `budget::reconcile(core: &Core, boot: bool) -> Result<Option<u64>, DbError>`（不占写线程；平常由 `parts.rs` 的 `chores` 那一行起，答一小时后，`runner.md` R-219；开机那次 R-85 ④ 直接调）分两档，都先用读连接核对，有不对的才开写事务改那几个：
  - **开机和每小时**：只收没主的预留（下面第 1 件）。
  - **一天一次**（开机时今天还没算过的也算）：核对每个账户的已花（第 2 件），扫整张表，另起一个小任务在后台算，不挡开工。那句汇总跑完、还没比以前，在跑它的同一个线程上、读事务还没放时走一次 `core.faults.hit("budget.checked")`：测试在这里停住它，看别的写入照不照走。今天算过没有，记在 `all@日期` 那行 `noted` 的 `checked`。
  两件事：
  1. 每行预留在写事务内复读并先分型。RT-A 的 `what=delegation` 走 L-22，已建未派或结果未知都保留，不能按无尝试回收或按一次性调用估结。仅普通会话的尝试已经结束或不存在 → 退掉、删掉，同一个事务里记一条 `note("budget:run:<任务>", "budget.freed", {session, path, attempt, micros, tokens})`：平常不该有，有就是哪条路忘了退，要查得到。一次性调用（会话号以 `call:` 开头，见 L-20）：开机时全收，平时只收一小时以前的；按预留时估的数记一行 `known = 0`，再退掉。
  2. 每个账户：`已花` 和 `ledger` 里带这个账户的行加起来比，不等就以明细为准，加减差额（两个数在同一次读里取，核对时新记的账不会被盖掉），写一条 `note("budget:<账户>", "budget.fixed", {account, was, now})`。一句 SQL：`SELECT value, SUM(micros) FROM ledger, json_each('["'||replace(accounts,' ','","')||'"]') GROUP BY value`。
- L-17 对账只改数，不停任何任务。

**为什么**：合计只是为了查得快，明细说了算，写错了也会自己好。那句 SQL 在本机 SQLite 3.54.1 内存库里试过，20 万行约 0.8 秒，一年的量要十几秒，所以整张表一天只算一次；JSON 函数自带（https://www.sqlite.org/json1.html ）。

**现有代码**：没有。**套用还是自己写**：约 120 行。

**怎么测**（`tests/budget_sweep.rs`）：把合计改错，跑一次就对；尝试已结束，预留被收回；一次性调用没认领，多一行 `known = 0`；`whole_ledger_is_checked_once_a_day`。不误伤：正在跑的预留不收，也不记 `budget.freed`。

## 2 所有花钱的地方走同一个记账点 {#ledger-2}

**做完是什么样**：每一步、每个模型、每个 agent 花多少都查得到；和厂商账单对不上的都标了“约”。

**怎么做**

| 花在哪 | 从哪知道 | `what` |
|---|---|---|
| 主模型 | 日志 `Usage`，没有 `call` | `model` |
| 压缩 | 日志 `Usage`，没有 `call`，后面紧跟 `Compacted` | `compact` |
| 工具里调模型、付费工具 | 日志 `Usage`，带 `call` | `tool` |
| 钩子里调模型 | 日志 `Custom{owner:"runtime", kind:"usage"}` | `hook` |
| 运行器自己问模型：规划、挑人、模型验收、提炼记忆、长文件的摘要 | `budget::one_shot` 包着调 | `plan` `route` `review` `memory` `compact` |
| 外部 agent | 执行器报的累计数 | `external` |

```rust
// budget/spend.rs
fn spends(events: &[Event], closed: bool, rates: &dyn Fn(&str, &Usage) -> Rates) -> Vec<Spend>; // 纯函数：日志 → 花费行；rates 按 served_by 找条目，问 `usage::basis`（L-26），连同这个价是哪天的，记进 `as_of`
fn settle(tx: &mut Tx, who: &Payer, rows: &[Spend]) -> Result<(), DbError>; // 工人每次写库时调（runner.md R-61）
fn settle_total(tx: &mut Tx, who: &Payer, total: &Usage) -> Result<(), DbError>; // 外部 agent：只补和已记的差
fn outside(tx: &mut Tx, label: &str, rows: &[(String, Spend)]) -> Result<(), DbError>; // L-121；每项是会话号和那一笔
async fn one_shot(core: &Core, app: &App, who: &Payer, what: What, have: &Label /* `route.md` M-186：先比级别，收不了就报错，一个请求不发 */, req: OneShot, cancel: CancelToken) -> Result<OneShotReply, OneShotError>;
```

- L-18 一笔一行，主键是 `(会话, 日志里的序号)`，`INSERT OR IGNORE`。插进去了才动账户：每个账户 `已花 += 数`，这个会话的预留扣掉同样多，扣到 0 为止。没有预留行时（停下以后才到的用量）用当时算出的那组账户。同一段日志读几遍结果一样。
- L-19 `close`（停着等人、尝试结束）以前，重启接上会话以前，都从日志重新扫一遍。分出来的会话（`runner.md` R-105）抄来的那一段不记：第一条的标签里有 `copied:<停在第几条>`，`spends` 跳过序号不大于它的。理由：账本按（会话、序号）去重，会话号换了，原来花过的会整段再记一遍，`cost` 和当天的上限都多算。
- L-20 `one_shot`：先查总停，再用会话号 `call:<16 位十六进制>` 预留一次调用的钱（`left < n` 就返回 `OneShotError::Short`），调完记一行 `seq = 1`，退预留；请求发出去以后被掐断、又没有用量的，照 `n` 记一行 `known = 0`，和退预留同一次提交。断在中间就由 L-16 收尾。`what` 是 `memory` 的（做完以后抽记忆 N-15、重开以前核出处，`memory.md` 7.2），不看 `run:` 开头的账户够不够，花的照记在它头上，别的上限照看：那时任务这一份多半用完了，新的一份还没给，差几分钱问不成，20 家就全当变了重做。
- L-21 断在半路的调用要补一笔估价。日志里出现 `Suspended{Interrupted{Crashed}}` 或 `{Cancelled}`，并且当时正欠一次模型调用、前后又没有对应的 `Usage`：用那条 `Suspended` 的序号记一行，数就是 L-6 的 `n`（`max(最近一次上下文, 30000)` 的输入加 `out` 的输出），`known = 0`；和退预留同一个事务，押着的那笔不会先放开。只在会话已经关上时算（`closed = true`），不会记重。判断方法：从上一条 `AssistantMessage` 往后，有过 `Inbound`、`ToolResult`、`Resumed` 之一；它的每个调用都有了结果，而且没有一个是 `Unknown`、`Skipped`；没有不带 `call` 的 `Usage`。拿不准就不记。
- L-22 不许记两遍：子任务的钱由子会话记，`agent`、`task`、`flow` 这几个工具在 Gateway 的会话里**不许** `add_usage`。直接对话自身不另记一笔供应商消费，子任务完成时仍按调用号补一次使用量。RT-A 有 --max-cost 的直接对话首次委派，在建子同一写事务按会话和额度版本建共享约束，先并入已花及在途，按调用号幂等占用。以后父、后台子、后代和追问在付费前都要过这道约束。可用为本份上限减已花与未结占用。子上限仍是顶，明确要的份额整笔原子预留，没指定先按 L-8 取片，子片在本份预留内划拨，不能再扣一遍。争用只准余额内的请求出站。已付从预留转已花，终态退余，取消或断电先对账，结果不明保留占用到查清。断线、换版本、旧收条和父补报不重记、不重放。既有 L-1 账户组和单笔估价规则不变。 RT-A 沿用 `holds`。委派行 `what=delegation`，主键 `delegate:` 后接固定编码的 JSON 数组〔原会话、额度版本、A-9 调用号〕，独立于普通会话和 `call:` 一次性键。`run` 指向子任务，`path` 为其根，`attempt=0` 在此类型不查尝试。既有事件同事务记受理绑定及终态凭据，旧调用只回原结果，不在新版本重占。父出站也须在同一权威端先原子占款。子取片时从委派余额转入会话预留，同一账户只算一次，L-10、L-12 和 L-16 的普通退片未耗部分原子转回未结委派。未知的在途片仍占用，不能按无尝试退掉。按原请求号只结一次，估记过的依原账校正，不追加同一消费。查明终止且无未决费用才凭终态退余并销行，含未花取消。冲突留待核对，重启、重扫与迟到回执均不二次退扣。
- L-23 按 token 也能限：`token = 输入 + 输出 + 写缓存`，不算读缓存（每一步都把前文重读一遍，算进去限额没法估）。总数在 `limit_tokens`，先占住再调（L-156）。
- L-24 付费工具：连接文件里写了单价的，适配器按次 `add_usage`，`model` 填工具名、token 填 0、`cost_micros` 填单价。没写单价的工具不记，也不猜。下单、付款付给别人的钱不进这本账，也不算进“一天最多 10 美元”：它每次问你，或者照授权里写的每次最多多少（`act.md` P-38）。
- L-121 不属于任何任务的花费（`flow try --real`，`auto.md` W-76）也进账：`outside` 每笔一行，`run` 填 `label`（`try:<流程>`），账户只有 `all@日期`，按 `(会话, 序号)` 去重。只记账、不拦：它开跑前说好了上限，到了自己停。理由：不记的话，这笔钱在 `cost` 里谁也看不见。

**为什么**：日志落了盘，断多少次都能补。L-21 不补，每次强停都漏一笔，厂商却照收输入的钱；已经吐出来的收不收各家不一样，也按 8000 个算进去，宁可多记：强档模型想了六万个 token 才被停下，只记输入，账上比账单少一美元多，当天的上限就晚到这么多。

**现有代码**

- 主模型和压缩已经会报 `Usage`：`crates/agent-std/src/provider/usage.rs:46-91`；工具的用量落成带 `call` 的 `Usage`：`crates/agent-kernel/src/decide/tool_done.rs:33-38`；过期的回报也记：`crates/agent-kernel/src/decide/mod.rs:92-97`。
- 漏的地方：取消超过宽限时回 `usage: None`（`crates/agent-runtime/src/effects/model.rs:37-42`），崩溃时什么都没有（`crates/agent-kernel/src/decide/recover.rs:26-32`）。用 L-21 补，不改运行时。

**套用还是自己写**：约 300 行。

**怎么测**（`tests/budget_spend.rs`）：四种花费都有的日志，行数和总额写死，折三遍不变；父任务带两个子任务，根账户等于三者之和；强停在调模型中间多一行 `known = 0`，在工具中间不多；外部 agent 报累计 1、3、3，只记 1 和 2；`spending_outside_a_task_counts_for_today`；`provider_reported_cost_is_booked_as_is`。断电：记账提交前后各断一次，行数不变。

## 3 价格不明、免费模型、单次花超 {#ledger-3}

**做完是什么样**：不知道价格的、免费的模型都停得住。

**怎么做**

- L-25 三种价格：写了 `price` 的按价算；`price` 全是 0 的是免费；**没写 `price` 的是价格不明**（现在必须写，要 M 和 B 放开，见“要别人提供”）。
- L-26 厂商报了实际花费的不算价格不明，用它报的：每一笔先问 `usage::basis(条目, &usage)`（`route.md` M-63，条目按 `served_by` 找，表里没有就按 `model`；这一行的 `model` 列记 `served_by`，`cost --by model` 看得到真答的是谁）。`Reported` → 数用 `cost_micros` 原样，`as_of` 写 `reported`，`known = 1`；`Table` → 照价表算，`as_of` 写价格的日期；`Guessed`（厂商没报用量，token 是估的）→ 照价表算，`as_of` 写价格的日期，`known = 0`，显示时前面加 `about`；`Unknown` → 价格不明，按 `[budget] unknown_price`：
  - `estimate`（默认）：按风险价估，取你配过的模型里最贵的那个（`one_call` 算出来最大的；`fn risk_price(models: &[ModelEntry]) -> Price`，在 `budget/price.rs`）；一个有价的都没有，就用每百万 token 输入 5 美元、输出 25 美元。照样预留、照样扣，行上 `known = 0`，显示时数字前面加“约”（英文界面是 `about`）。
  - `refuse`（严格）：没写价格的，和算不出最多花多少的（L-158），`hold` 返回 `Short{kind: Price}`，不开始；价格填好自己接着做（`runner.md` R-124），也能在待办里点 `retry`；不做了点 `finish`。文字由 `fn price_blocked(model: &str, priced: bool) -> Blocked`（`budget/hold.rs`）给，有价、没有输出上限的那句见 L-158，没写价格的是：`blocked: model local-x has no price | rule: [budget] unknown_price = "refuse" (config.toml) | to allow: add a price in models.toml, or set unknown_price = "estimate"`。
- L-118 `check` 每次调模型前看这一片花完没有：`m.used` 比 `holds.upto_micros`（拿这一片时定下的、花到哪儿为止：`已花 + 片`；带 `keep` 拿到少一些的，是 `已花 + 预留 − n`）大，或者没有这一行 → `Halt::Refill`（`runner` 扩展报 `runner halt: refill`，怎么认见 L-106），会话停一下，R 重新要一片，再 `Resume{Continue}`。OA03 `m` 的累计用量按持久原日志折，和 hold 同口径，不能从压缩消息推。按 R-61 同一事务的已结水位与账户快照，加该会话水位以后到本次截止的有价净增，仅计未入账部分。订阅落后用原日志补齐，重复序号不计。理由：不看库里记了多少，账是工人读日志以后才记的，最多晚 1 秒，工具跑得快时会多放过去一次调用。所有模型都查：价格不明的，内核看到的花费是 0；钩子里花的，内核也数不到。它那道顶都不会响。
- L-158 **严格模式下，每次请求都带输出上限，带不了的不开始。** `unknown_price = "refuse"` 时：
  - 装配时每条模型过一次 `usage::bound(&mut entry)`（`agent-std/src/provider/usage.rs`）：`options` 里 `max_tokens`、`max_completion_tokens`、`max_output_tokens` 一个都没写的，在内存里那份加一格 `min(max_output, 32000)`，键是 `max_tokens`；`openai_responses` 是 `max_output_tokens`；`openai_compat` 里 `base_url` 是 `api.openai.com` 的写 `max_completion_tokens`，它家会推理的模型不收前一个（https://github.com/openai/openai-python/blob/main/src/openai/types/chat/completion_create_params.py ）；没写 `max_output` 的，`anthropic` 加 32000（它平常就发这个数），别的不加。`options` 本来就原样发出去（一期就有），协议的代码不用改；`models.toml` 一个字节不动。要它一次想得更长，自己在 `options` 里写大。
  - `usage::out_cap(e: &ModelEntry) -> Option<u64>` 答那三个键里的数。`hold` 的 `n` 里，`out` 用它，不用 8000。答空的照 `Short{kind: Price}` 办，文字是 `price_blocked("local-x", true)`：`blocked: model local-x has no output limit, so the most a call can cost is unknown | rule: [budget] unknown_price = "refuse" (config.toml) | to allow: add max_output = 32000 to it in models.toml, or set unknown_price = "estimate"`。价格全是 0 的不查。
  - 输入那半照旧是估的，差的是这一步刚读进来的东西；所以严格模式说的是“不开始算不出的”，仍不叫硬上限。默认的 `estimate` 一点不变。
  - 理由：开着严格模式，还剩 0.30 美元，一次调用估 0.28 就放行，这一次想了六万个 token，花掉 1.30。
- 免费和价格不明的一样受这些管：步数、时长、重试次数（第 4 节），子 agent 层数和同时几个（`[run]`），返工、重试、换做法的次数（约定 5.5）。步骤总数、开始的总次数由 `[run] max_nodes`、`max_starts` 封住（`flow.md` F-50）。

**“单次花超”和“到顶还在调”**

| | 现在（507e15c） | 1.5 |
|---|---|---|
| 单次请求花超 | 允许，花多少事后才知道 | 仍允许，每个会话最多一次；估的那份预留时已算进去（L-8），真花得比估的多，多出来的照实记 |
| 外部 agent 花超 | 没有外部 agent | Claude Code 一次回答；Codex 和说 ACP 的一轮做完才报数，最多多出一轮（`connect.md` C-234） |
| 到顶后还发新请求 | **已经没有了**：每步之前、压缩之后都查 | 一样；内核数不到的（token、价格不明、钩子里的花费）由 `check` 查 |
| 只设花费上限、模型又免费 | 停不住 | 每个会话都带 `max_steps`（L-13），停得住 |

- L-162 **上限管到哪，只有一种说法**：到顶就停，最多多出每个正在问的会话那一次比估的多花的部分，Codex 和说 ACP 的是一轮。界面、文档都照这样写，不写“绝不超过”“硬上限”。理由：价格是估的，一次能想多久事前不知道；说死了，账单出来多一毛就是骗人。
- 清单点名的 t02：压缩花的钱加进去已经到顶时，507e15c **已经不再调模型**：`crates/agent-kernel/src/decide/prepared.rs:77-86`，测试 `crates/agent-kernel/tests/decide_prepared.rs:104-158`，规则 `docs/04-spec/02-kernel-rules.md:382`（读代码得出，没有运行）。**t02 向量、内核都不用改。**
- I13（`docs/04-spec/13-invariants.md:34`）：只设花费上限时，每一步都有正的花费才保证停稳。不改。
- 要补的红测试，都在运行器这边：`one_call_can_overshoot_but_no_second`、`unpriced_model_stops_at_estimate`、`free_model_stops_at_steps`、`hook_model_cost_is_counted`、`cancelled_call_leaves_an_estimate`。

**为什么**：中转站和本地模型没写价格很常见，所以默认“估”。兜底的 5 和 25 是 Claude Opus 5 的牌价（https://platform.claude.com/docs/en/about-claude/pricing ：“$5 / MTok”“$25 / MTok”）。

**现有代码**：`Price` 是必填的四个整数（`crates/agent-runtime/src/traits.rs:231-243`），算价在 `crates/agent-std/src/provider/usage.rs:20-43`。

**套用还是自己写**：约 80 行，在 `budget/price.rs`。

**怎么测**：上面五条红测试；配了两个有价模型时风险价取贵的；`refuse` 的两段文字逐字比；`strict_mode_refuses_a_call_with_no_upper_bound`、`output_cap_is_what_is_really_sent`、`strict_budget_caps_every_request`。不误伤：没写价格的本地模型，默认配置下一个 10 步的小任务能做完。

## 4 默认上限、提醒、到顶 {#ledger-4}

**做完是什么样**：没人看着的任务不会一夜烧光额度；到顶停下来问，点一下“再加 5 美元”就从断的地方接着做。

**怎么做**：没设上限又没人看管的任务用这几个数，全部能改，写 `"none"` 就是不限：

| 键 | 默认 | 管什么 |
|---|---|---|
| `[budget] task_usd` | 5 | 一个任务，含子任务 |
| `[budget] day_usd` | 20 | 一天里没人看着的活加起来 |
| `[budget] task_steps` | 5000 | 一个任务调几次主模型，含子任务 |
| `[budget] day_steps` | 20000 | 一天里没人看着的活一共调几次主模型，也就是“每天次数” |
| `[budget] task_hours` | 72 | 一个任务跑多久（每次尝试加起来，等待不算） |
| `[budget] task_retries` | 200 | 一个任务一共重试几次，含子任务；每步的第一次不算 |
| `[budget] warn` | 0.8 | 到几成提醒 |

步骤多少不在这里管，批量任务 300 项也跑得完；触发频率的上限归 W（见“要别人提供”）。

- L-27 **有人在等的任务不设默认上限**。`runs.priority = 0`（对话里发起、你在等，`runner.md` 第 4 节）时，`open` 不填默认，也不记进 `all@日期`；每花掉一个 `task_usd` 给你发一条 `This task has spent about $5.00 so far.`（记账后 `channel::tell`，和 L-30 同一处；说到第几个记在 `noted` 的 `spent_told`，断电重来不说第二遍；聊天说的是 `This chat has cost about $5.00 so far.`，发到你最后说话的地方），不停。看它的人断开满 60 秒（转到后台也只是断开），R 调 `unattend`（R-121）：根任务的上限设成 `已花 + 已预留 + task_usd`（从这一刻起另算一份，L-155），步数、时长、重试同理，从这一刻起记进当天（`chain` 看根任务的 `priority`）。
- L-28 **你本人的聊天，每天的上限停不了它。** 聊天（`runs.kind = "chat"`）都不设每任务上限；进不进 `all@日期`，和别的任务一样看 `priority`，由谁开的定（`runner.md` R-120）。你本人的（接进 Gateway 的终端、网页、配对过的手机）是 0：照 L-27 只记账、到数提醒，关掉窗口也不降级。渠道里别人的（`own` 是假，`connect.md` C-127）不是 0：进 `all@日期`，也照旧进他那个岗位当天的账户（`day_usd`）。理由：每天的上限挡的是没人看着的活一夜烧光。你说到一半被它停下，或者白天聊完、夜里的定时活一分钱没有，都是拦错了；别人来聊时你多半不在看。只有一种会停：你走开以后它又花满一份（L-157）。
- L-157 **你走开以后，聊天又花满一份就停下来问一次。** 只管你本人的聊天（L-28 里 `priority` 是 0 的），而且要三样都成立：没人看着；从你最后一句话算起花了一个 `task_usd`；`task_usd` 没写 `"none"`。
  - 账户 `run:<聊天>` 的 `noted` 多两样。`said`：你最后说话时已花多少，连同那一刻 `said_ms`（L-83 拿它和总停比早晚），`budget::heard(tx, run)` 写（`runner.md` R-104），没有当 0。`alone`：没人看着时写一份是多少（`task_usd` 的微元数，写了 `"none"` 的不写），有人看着就去掉，`budget::alone(tx, run, bool)` 写（R-121）。两个函数都在 `budget/sweep.rs`。
  - `hold`、`check` 都多看这一眼（这组账户里有哪个 `已花 − said ≥ alone`，不用读配置；所以它派出去的子 agent 也停；`check` 的 `已花` 再加上这个会话花了、还没记进库的那部分，就是 L-118 现折的那个数，不然工具跑得快时会多放过去一次），成立就答 `Short{account: "run:<聊天>", kind: Money}`，会话停在原地，照 L-31 建一条待办，这一次不另发 L-27 那句：标题 `This chat has cost $5.00 since you last wrote, and nobody is watching. Go on?`，选项只有两个：`add`（再花一份，`said` 改成现在的已花）、`unlimited`（`said` 写成 `"off"`，你下次说话以前不再问）。没有 `finish`：不答就是停着，什么都不丢。不到期，也不再提醒。
  - 不点也能接着：你又说了一句，`heard` 把待办作废、放行，照那句话做；有人把画面打开了，`alone` 变假，`sweep` 下一轮放行，待办作废。
  - 断电：两格和账户同一行、同一次提交。理由：晚上 11 点说“改到测试全过为止”，关窗走人；它改一处、跑一遍，每次输出都不同，L-129 数不到，到天亮能花上百美元。同一句话交成后台任务，5 美元就停。有人看着的照旧只提醒。
- L-29 你写了上限就用你写的，比默认大也不问。默认只填在最上层的任务上，子任务没写就空着，受父任务的管：不然总任务加到 50 美元，子任务还会在 5 美元停下。做完的任务被“继续”重开时（`memory.md` 7.2），同一个事务里调 `budget::reopen(tx, run)`，钱、token、步数、时长、重试各改成 已花 + 已预留 + 一份；一份依次看：你用 `cost limit` 给这个任务敲过的最后一个数（`set_limit` 改的是整个任务的账户时，记进 `noted` 的 `share`，`none` 就是不限；步骤的账户是照图抄的，不记）、提交时写的、默认；有人在等、从来没设过的（L-27）还是没有。待办上点的 `add`、自己填的、`unlimited`（L-31）只管这一回：那是在答“这次不够怎么办”，当成以后都这样，点一次不限，天天重开的任务就再也没有顶了。图里写了 `limits` 的步骤（`run:<编号>/<路径>`）在同一次提交里照办，它的一份就是图里写的那个数，不然写了 1 美元的一步，几天就再也开不了工。用到几成从这一刻重新算（L-155）。没花完的不攒：同一个任务天天重开（`auto.md` W-124），一天剩一点，两个月以后一口气能花几百美元，等于没有上限。
- L-155 **用到几成、还剩多少，都按这一份算。** 重开、转到后台、转成独立任务时，上限是接在已花后面的（L-29、L-27、L-112）。拿累计的已花去除，每天花 0.30、一份 5 美元的任务，第 67 天起天天算“钱紧”：提醒天天发，步骤换成小模型，同时跑的减半。
  - 账户的 `noted` 多一格 `base`，五样各一个数，例如 `{"usd":18000000,"tokens":0,"steps":1200,"ms":3600000,"retries":3}`，没有就是 0。**只有重新给一份的三处写它**：`reopen`、`unattend`、`carve` 给子任务的那份（`NoLimit` 的也写）。写的是新上限减去一份；没有上限的那样，写已花 + 已预留。`raise`、`set_limit`、对账（L-16）都不动它。
  - 减 `base` 只有一个函数：`share(a, kind) -> (这一份用了多少, 这一份一共多少)`，前一个 = 已花 − `base`（不够减算 0），后一个 = 上限 − `base`，不限是空。用它的：提醒和 `watch`（L-30）、审查份额（L-15）、估价那句（L-35）、省着花（L-38 到 L-40、`runner.md` R-147）、`task show` 和看板（`runner.md` R-36、R-190）。拦不拦（L-7 到 L-9）照旧看 上限 − 已花，两边都减 `base` 还是那个数。
  - 你敲的、图里写的也是这一份：`set_limit`、`raises` 收到的数先加上 `base` 再存、再比，`cost limit <账户>` 打印时减掉。你看见 `$0.30 of $5.00`，敲 `cost limit run:r1 --usd 10`，这一回就能花到 10 美元；照字面存成 10，累计花过 18 的任务当场就停了。
  - 累计在两处看得到：`openagent cost r1`（L-37，写了任务的算全部）；`task show` 的 `total so far:` 那一行（`runner.md` R-36）。
  - 断电：`base` 和上限在同一行、同一次提交里，要么都是旧的，要么都是新的。
- L-30 记账后某个账户的某一样（钱、token、步数、时长、重试），这一份（L-155）用到八成，而且 `noted` 里这一样记的不是现在的上限 → `channel::tell` 一条，`noted` 记下现在的上限。加了额度、重新给了一份，上限变了，下一个八成会再提醒。文字：`"Weekly report" has used $4.00 of its $5.00 budget.`，开头写是谁：任务写带引号的标题，别的写 `Today`、`Agent reviewer`、`Role writer`、`Team site-crew`、`Project web`；别的几样换后半句：`4000 of its 5000 steps`、`58 of its 72 hours`、`160 of its 200 retries`、`1600000 of its 2000000 tokens`。 批 1 按配置 warn 比例（默认八成）。L-27 的前台任务不设默认上限；用户显式给了任务上限，仍按该上限核 L-30，不能用整份消费提示取代。模型请求内的一次性提醒单独按 R-117。
  - **写出来的数怎么收**（L-35、L-39 也照它）：钱四舍五入到分，用整数算，`{:.2}` 碰上正好半分会往下；已经过去的时间去零头，没到就不说到了；还剩多久往上取整，剩半小时写成 0 像是已经用完。
  - **花得比估的多，说一声**（第 2B 批）：`budget::mark(tx, run, micros)` 记一条线，存在 `noted` 的 `watch`。给一句话的任务换上图的那次提交里调（`runner.md` R-146），线是 `budget::estimate` 高值的 2 倍，改了图就照新的估价重记。记账后这一份花的（L-155）过了线 → `channel::tell` 一次：`"Weekly report" has spent $4.20, more than twice its estimate (up to $2.00). It keeps going. To stop it: openagent task cancel r12…`，`watch` 去掉，不再说。只提醒：不停、不建待办，上限照旧。理由：默认上限 5 美元对“总结一封邮件”太松，等到八成才说已经花多了；估得不准，所以不能拿它拦。
- L-31 到顶（`Short`）：
  1. 这一步等着，不算失败，不耗尝试次数。还没开始的不起会话（`runner.md` R-50），跑到一半的停在原地、预留已退。**别的步骤照跑**。
  2. `budget::short(tx, who, &short) -> Result<Option<AskId>, DbError>`：同一个账户只有一条待办，几步都挂在这一条上。不急的任务不建待办，直接收尾，回 `None`（L-38）。
  3. 标题是 `budget reached: ` 加这一份的上限（L-155）：钱 `$5.00`，别的 `2000000 tokens`、`5000 model calls`、`72 hours`、`200 retries`；因为价格停下的（`Short{Price}`）没有数可写，标题用 `why` 的头一段，例如 `model local-x has no price`，正文是整句，选项只有 `retry`（放行，不加钱；还没价格的又停在同一句）、`finish`（L-26）。别的选项：`add`（再加一份，排第一；加多少写在选项里：任务账户用提交时的上限，没写用 `task_usd`，别的账户用现在这一份的上限，L-155）、`amount`（自己填）、`unlimited`（不限）、`finish`（就到这里，把已有的交给我）。`body` 里记下至少还要多少，等着的一步记一份：哪一步、几点起等、`need`；规则到点重开过的任务（`action::since` 不是 0，L-154），正文末尾多一行 `This changes only this run. For every run: openagent cost limit run:r5d… --usd 10`，数是这一份加上 `add` 那么多：不说，天天要 8 美元的活天天早上问一次。
  4. 答了加额度 → `raise` 加放行等着的步骤（照 L-33 的次序），一个事务；步骤、容器的账户要先 `patch` 图里的 `limits`，不然下次抄过来又变回去。收回答的是 `fn on_answer(tx: &mut Tx, id: &AskId, key: &str, a: &Answer, by: &By) -> Result<(), ApiError>`（`budget/sweep.rs`）：`approve::answer` 碰到 `budget:`、`start:`（L-36）开头的键就在同一个事务里调它（`answers` 表的一行，L-152）。`finish` → `task::finish`（`runner.md` R-131）：不取消整个任务，自然得出 `incomplete`，做完的都交出来。
- L-32 当天的额度用完：待办多一句 `Work continues by itself after midnight.`，过了零点自动接着做，不用你点。
- L-33 `budget::sweep(tx)` 每分钟看一遍等钱的步骤：账户有余钱了（别人退了、过了零点、你用命令改了上限），从最早等的一个个问：剩的减掉这一遍已经放出去的，够它的 `need` 就放，不够就跳过它、接着问后面的；每次有钱回来都从最早等的问起。理由：停在它那里，便宜的活也跟着干等；它要的钱本来就得你加。停在 `checking`、验收因为没钱答了 `Later` 的步骤也算在等。还有等着的，待办就留着；全放完才标成不用答。因为价格停下的（`Short{Price}`）不看余钱：这里不放行，也不作废它的待办，等你点 `retry`，或者价格填好、`runner.md` R-124 开工时一起作废；不然每分钟放一次、停一次、通知一次。

**为什么**

- 光提醒不停不管用：“A single `Workflow` invocation spawned **59 frontier-tier agents** and consumed **~127M tokens in 23 minutes**”（https://github.com/anthropics/claude-code/issues/92691 ）。
- 停下来问不能报成功：别家出过额度被拒却报“完成”（https://github.com/anthropics/claude-code/issues/118961 ）。

**现有代码**：到顶停稳是现成的 `Suspended{Budget}`；命令行的提示在 `crates/agent-cli/src/interactive.rs:120-131`，对话照旧。

**套用还是自己写**：约 200 行。

**怎么测**（`tests/budget_limits.rs`）：没写上限的后台任务花到 5.00 停住；答 `add` 后同一个会话接着跑、尝试数不变；两步同时卡住，只有一条待办；八成提醒每个上限只来一次；过零点自动接着做；到 `day_steps` 也停；点 `finish` 后做完的步骤都在；只退回一步的钱时只放一步，待办还在。断电：答了以后、放行以前断一次，额度只加一次。不误伤：对话里等着的任务花到 12 元不停，只有两行提示；`three_hundred_item_map_finishes_under_defaults`。

## 5 开工前估价，跑的时候看得见 {#ledger-5}

**做完是什么样**：要叫好几个 agent 的任务，开跑前显示“大概 6 个 agent，0.8 到 3 美元，10 到 25 分钟”，不拦。跑的时候看得到哪步最贵。今天一共花了多少、没人看着的花了多少，分开写。

**怎么做**

- L-34 `budget::estimate(rd, graph, picks, now, sub) -> Estimate { agents: (u32,u32), micros: (u64,u64), ms: (u64,u64), dearest: Vec<(Path, u64)>, rough: bool }`。`picks` 是 M 给每步选好的模型；`sub: &dyn Fn(&str, Option<u32>) -> Option<Graph>` 照名字和版本交回子流程的图（接线处包 `flow_file::get`），回空就不展开、标 `rough`。逐步算再加：
  - 这个角色加这个模型做过的，取最近 20 次尝试的花费（不到 20 次就是那几次）从小到大排，第 ⌈n/2⌉ 个当低、第 ⌈0.9n⌉ 个当高，不插值：每个数都是真花过的，自己数得出来；用时（停着的不算）也这样取。不到 3 次就用默认：低 = 3 次调用，高 = 30 次调用，每次 `n × 0.5`（前文大多走缓存），`rough = true`。
  - 工具步骤、等待、`choose`：0 元。`map`：列表已知就乘个数，不知道就 1 到最多几个。`loop`：1 到 `max_rounds`。带条件或可选的：低算 0。要返工的验收：高乘 `1 + 轮数`。子流程照样展开，最多 3 层。
  - 时间：沿依赖最长的那条路加，并行的取最大。没有历史时低 20 秒、高 5 分钟一步。
- L-35 只有一个 agent 的任务不显示。这几句由 `fn estimate_line(est: &Estimate, limit_micros: Option<u64>) -> Option<String>`（`budget/estimate.rs`）拼，空 = 不显示。显示时写一行：`About 8 agents, $4.20 to $42.00, 1 to 20 minutes (rough: no history yet)`，不是 `rough` 就没有括号。分钟低的去零头（不到 1 写 1）、高的往上取整，不把范围说窄了。估的高值超过这个任务这一份的上限（L-155）时多一句 `It may stop at its $5.00 budget to ask you.`。
- L-36 设了 `[budget] ask_over_usd` 而且高值超过它，才先问一句再开：任务照收，待办种类 `budget`，键 `start:<任务>`，选项 `start`、`cancel`，由 `ask_first(tx, run, est: &Estimate, review: bool) -> Result<Option<AskId>, DbError>` 建（不用问回 `None`）。它开着的时候 `budget::hold` 对这个任务一律答 `Wait`（L-9），步骤留在排队里，不起会话、不花钱；点了 `start` 下一轮就开。默认没设，从来不问。
- L-120 `task run --review`：不管估价多少，先给你看一遍，点了才开工；默认不开。和 L-36 是同一条待办，两样都有也只有一条。正文是目标、验收标准、还不清楚的（`runs.goal` 的 `open`，一条一行 `Not clear yet: 没说从哪出发`，没有就不写）、每一步做什么、估价那一行。想好怎么做、换上那张图的同一个事务里调 `ask_first`（`runner.md` R-146），没有哪一步能抢在前面。做法是先列清单再分头做的，先跑完只读的 `plan` 那一步，清单出来再问。开着时改了图（`task patch`），再调一次，同一条待办换成新的正文。理由：先看计划再跑，Deep Agents、LangGraph 都有，我们只在超预算时有。
- L-37 `cost get` 直接从 `ledger` 汇总（按步骤、agent、模型、花在哪类、哪天），从贵到便宜排；岗位从 `accounts` 那一列里拆，没有岗位的写 `(none)`。没写任务也没写从哪天起的，只算最近 30 天，头一行写 `Last 30 days (use --since for more)`；写了任务的算全部。界面开着时、`openagent cost <任务> --watch` 时隔一会儿问一次，隔多久取 2 秒和“上一次用时的 10 倍”里大的。
- L-130 **今天的钱分两个数，一个给你看，一个拿来拦。** 没写任务的 `cost get`，回答里多一样 `today: { total, unattended, limit }`（微元）。`total` = `ledger` 里 `at_ms` 落在今天（本机时区）的全部：有人看着的、聊天、试跑都算；`unattended` = `all@今天` 的已花；`limit` = 它的上限，不限是空。`openagent cost` 在合计下面打 `Today: $3.40 in total. Unattended work: $0.30 of its $20.00 a day.`，不限的到 `$0.30.` 为止；总览用同一份（`gateway.md` 4.1）。`total` 现加，不另立账户，不拿它拦任何东西。理由：只有一个数，要么看不见聊天花的，要么以为快到上限了。
- L-131 **没进这本账的也说一声。** 自己进程里聊的、`-p` 跑的不进 `ledger`。没写任务的 `cost get` 再从会话目录里加一遍：`sessions::list(app, Filter { since_ms: 同一个起点, limit: 不限 })`（`base.md` B-156，花费是目录里现成的），去掉 `attempts.session` 里有的，剩下花过钱的，合计下面打一行 `Not counted: 6 terminal-only chats, about $15.20 (openagent session list)`；有一个说不出价钱（`cost_micros` 是空）就把 `about` 换成 `at least`；只有一个写 `1 terminal-only chat`，一个都没有就没有这一行。`--json` 里是 `not_counted: { chats, micros, exact }`。因为要读会话目录，没写任务的 `cost get` 归 `Look` 那一档（`runner.md` R-25）。理由：不说，你会以为“最近 30 天”就花了这么多。

**为什么**：自己的历史比固定系数准。

**现有代码**：没有。**套用还是自己写**：估价约 200 行，汇总约 120 行。

**怎么测**（`tests/budget_estimate.rs`、`tests/cost_report.rs`）：三步图加 5 项 `map`，区间写死；有 20 次历史时用历史；`loop` 最多 4 轮，高是低的 4 倍；汇总等于账户。`ask_over_waits_longer_than_60s`；`review_shows_the_plan_before_starting`；`slow_report_is_asked_less_often`。不误伤：估价 50 美元、没设 `ask_over_usd`，直接开始。

## 6 钱不够时怎么取舍 {#ledger-6}

**做完是什么样**：额度用到八成以后先省着花，把必须做的做完。

**怎么做**：一个纯函数，批 4 做。

```rust
// budget/thrift.rs
struct StepFacts { optional: bool, pinned: bool /* 写死了模型，或者是审查 */, fails: u32, all_required_started: bool }
struct Thrift { parallel: u32, small_model: bool, retry: bool, start: bool, say: bool }
fn thrift(used_ratio: f64, warn: f64, priority: u8, step: &StepFacts, parallel: u32) -> Thrift;
fn say(kind: ShortKind, left: u64, limit: u64) -> String; // L-39 那句
```

- L-38 用到几成照 L-155 算。没到 `warn`：什么都不变。到了 `warn`，按这张表：

| | 有人在等（0） | 平常（1） | 不急（2） |
|---|---|---|---|
| 同时跑几个 | 不变 | 减半，至少 1 | 1 |
| 模型 | 不变 | 没写死模型的步骤换 `[roles] small`；写死的、审查的不换 | 同左 |
| 可选步骤 | 照做 | 失败不再重试；必需步骤都开始了才开始它 | 不做，标成跳过 |
| 必需步骤的重试 | 照旧 | 照旧 | 只再试一次 |
| 到顶时 | 问你 | 问你 | 不问，交出已有的，标 `incomplete` |

- 谁来用：到顶时那一行归这里的 `budget::short`（不急的不建待办，直接 `task::finish`）；别的由运行器接（`runner.md` R-147）。
- L-39 钱、token、步数、时长哪样先到 `warn` 就对正在跑的会话说哪样，各说一次（只进这一次请求），三档都说：`[budget] About $1.00 of this task's $5.00 is left. Finish the most important part first.`，别的几样是 `About 1000 of this task's 5000 steps are left.`、`About 400000 of this task's 2000000 tokens are left.`、`About 14 of this task's 72 hours are left.`，后半句一样，数照 L-30 收（剩的 = 上限减已花，不扣预留：预留多半就是它自己这一次的） 批 1 的 X05 只用其中任务钱额这一句，由 R16 在原有检查处按相同口径注入。批 4 仍由 L22 和 R35 统一四种句子及节省策略；保留批 1 的去重状态。
- L-40 每次因为省钱换了模型、跳了步骤，都写进 `chosen` 事件的理由 `budget is tight: 82% used`，`explain` 能查到。

**五个问题各归哪条**：值得用贵模型的、用小模型就行的 → `route.md` 2.2 的用途表，钱紧时 L-38；根本不用模型的 → M-29 第 3 行；重复的合并 → 图里 M-34，同一个外部对象 `auto.md` 第 5 节，输入没变不重跑 `flow.md` F-80；不值得再试的 → `flow.md` 9.1，钱紧时 L-38。

**为什么**：任务的“价值”用现成的 `priority`，不新造打分。

**现有代码**：没有。**套用还是自己写**：约 100 行。

**怎么测**（`tests/budget_thrift.rs`；接线的在 `drive_thrift.rs`）：表里每格一例；79% 时全部不变；`not_urgent_task_hands_over_without_asking`；`each_kind_has_its_own_sentence`。不误伤：写死 `model` 的步骤 95% 时不换。

## 7 待办：要人回答的都进一个收件箱 {#ledger-7}

### 7.1 一张表，七种 {#ledger-7-1}

**做完是什么样**：要人点头的事都在 `openagent ask list` 里，手机上也能点；不因为在后台就被拒或放行。

**怎么做**

| `kind` | 谁建 | 键（同一个键只有一条没了结的） | 选项 |
|---|---|---|---|
| `approve` 批准 | 会话停在批准上 | `<会话>:<停下的序号>:<调用>` | `once` `folder` `session` `flow` `flow_any` `project` `project_any` `forever`、`edit`、`as_read` `as_change`、`draft`、`reject`；给哪几个由 P 定，各做什么见 L-44 |
| `question` 提问 | `ask_user`（M，不停工，答案作为一条消息送回会话）；不明的外部动作（8.3）；步骤停下来要你定（L-109）；`human` 步骤、缺材料（`auto.md` W-56） | `<会话>:<调用>`；`action:<编号>`；L-109 | 自带的，或一段话 |
| `budget` 加预算 | L-31、L-36、L-120 | `budget:<账户>`；`start:<任务>` | 见 L-31、L-36 |
| `secret` 要密钥 | P | `secret:<名字>`；别的项目存过的后面加 `:<项目哈希前 8 位>` | 一个遮着的输入框；`act.md` P-109 那种只有 `yes`、`no`，没有输入框，手机上也能点 |
| `review` 人工验收 | L-109 的 `check_unknown` | L-109 | 见 L-109 |
| `command` 替你做一条命令 | 会话发来约定第 7 节中间那一档的命令（L-114）；要你点头的岗位、团队、规则（`team.md` A-44、`auto.md` W-105）；系统停掉的规则（W-113）；学来的改动过线了（`memory.md` N-68）；做成三次的活存成哪种（N-97） | `cmd:<命令 JSON 的 sha256>` | `do` `drop`；岗位、团队、规则的中间多一个 `edit`：改过的整条命令放 `value`；N-97 的中间多一个 `skill` |
| `server` 外部服务问你 | L-122 | `server:<任务或会话>:<路径>:<摘要>` | 见 L-126 |

```rust
// approve/store.rs
struct NewAsk { kind: AskKind, key: String, run: Option<RunId>, path: Option<String>, session: Option<String>, of_seq: Option<u64>,
    call: Option<String>, title: String, body: Json, options: Vec<Choice>, digest: Option<String>, due_ms: Option<u64>, on_due: OnDue }
struct Choice { id: String, label: String, way: Option<Way> } // 第一个是默认
enum OnDue { Keep, Reject, Pick(String) } // 到期：一直等 | 当没批 | 替你选这个（提问自带的 `default`）
struct Answer { pick: String, note: Option<String>, value: Option<Json> } // value：改过的参数、填的数、回答的内容
fn ask(tx: &mut Tx, new: NewAsk) -> Result<AskId, DbError>;
fn answer(tx: &mut Tx, id: &AskId, a: Answer, by: &By) -> Result<(), ApiError>;
fn void(tx: &mut Tx, id: &AskId, why: &str) -> Result<(), DbError>;
fn void_open(tx: &mut Tx, run: Option<&RunId>, why: &str) -> Result<u32, DbError>; // `open` 的、答了没用上的全部作废，返回几条；正等着它们的步骤在同一个事务里各发一条 `release{Rework}`（L-111）。恢复备份时 S 调，不写 run；你说“继续”时 N 调，只管那个任务
fn still_open(tx: &mut Tx, id: &AskId) -> Result<bool, DbError>; // C 发批准消息以前看一眼：答过了就不发
fn rebody(tx: &mut Tx, id: &AskId, extra: &Json) -> Result<bool, DbError>; // L-128
fn by_text(by: &By, from: Option<&str>) -> String; // L-123
fn on_ended(tx: &mut Tx, run: &RunId) -> Result<(), DbError>; // L-116
pub const LOOKUPS: &[&str]; // 找待办的几句查询，用的地方只从它拿，测试才查得到真的那句；sweep.rs 也有自己的一份
// approve/sweep.rs
fn sweep(tx: &mut Tx) -> Result<Option<u64>, DbError>; // L-50；返回下一次几点（runner.md R-39）
pub fn shift(tx: &mut Tx, run: Option<&RunId>, slept_ms: u64) -> Result<(), DbError>; // None = 关机、合盖（暂停着的任务不推），Some = 恢复这个任务；R 调（runner.md R-123 ②），L-127
pub fn clock(rd: &Reader) -> Result<Option<u64>, DbError>; // 最早还有哪个钟没走完；自动拉起的进程退不退看它（R-100），L-127
// approve/propose.rs
fn propose(tx: &mut Tx, by: &By, cmd: Cmd, extra: Option<Json>) -> Result<AskId, DbError>; // extra：附在正文里的说明，例如新工具试跑的成绩（T-90）、比它自己多要了什么；能带 `title` 和两个按钮的字（W-113）、第二条命令 `or`、`due_ms`、`quiet`（L-114）
fn title(cmd: &Cmd) -> String; // 例 Change preset from balanced to free
async fn carry_out(core: &Core, id: &AskId) -> Result<Reply, ApiError>; // 执行答了 do 的那条命令
```

状态五个：

| 从 | 到 | 什么时候 |
|---|---|---|
| 新建 | `open` | `ask` |
| `open` | `answered` | 有人答了，或到期按 `on_due` 答，或已有授权盖住了它（`by = system`） |
| `open` | `applied` | 你在没接进 Gateway 的终端里打开那个聊天，在对话里答了（L-110） |
| `answered` | `applied` | 用上了：会话收下了批准、步骤放行了、额度加了、命令做成了 |
| `answered` | `open` | `command`：执行失败，原因写在正文最前面，你可以再点或不要（L-114）；`approve`：是凭一条授权自动答的，那条授权收回了（L-45） |
| `open` `answered` | `void` | 不用答了：那次尝试结束（L-110）、任务结束（L-116）、步骤已经不在等它、钱自己回来了、停过再放开（L-86）、你说了“继续”（`memory.md` 7.2）、恢复了备份、点头时要跑的那条已经变了（`base.md` B-241） |
| `open` | `expired` | 到期没人答（L-50） |

- L-41 同一个键已经有 `open` 或 `answered` 的 → 返回那一条的编号，不新建、不再通知。
- L-42 `ask` 在一个事务里做完：插一行，批准的每个选项的 `label` 用 `actions::pick_label` 写（`act.md` P-104），命令行、网页、手机上的字才一样；`human` 步骤和缺材料的步骤（`wait::start` 叫来的）在 `body.wait` 里带着填好的 `NewWait`，取出来补上 `key = ask:<编号>`，调 `wait::open`，`wait` 这个键不存进 `asks.body`；`held` 的不调；有人在等的任务由对话直接显示，别的调 `channel::tell`；`note` 一条 `ask.opened`。
- L-43 `answer` 依次查，第一条不过就报错：待办不存在 → `not_found`；`by` 不是用户或系统 → `denied`（约定第 7 节最后一档：不能替你点头），`ways` 里给你要敲的那条命令；`pick` 不在选项里 → `bad_request`，列出有哪些；已经答过而且一样 → 当成功；答过而且不一样 → `conflict`，`already answered: once, by you from telegram at 14:02`，只开一个口子：`approve` 答的是 `once`、还停在 `answered`、工人还没取走（`body.taken` 不是本进程的届号，7.2 第 5 步），你本人改答 `reject` → 照收，再记一条 `ask.answered`。理由：按错了能收回，往拒绝那边改只会更安全；答的是“以后都行”那几样的，那句后面加上 `; to take back the permission: openagent allow revoke <编号>`；已经 `void` `expired` → `conflict`，`this step has already moved on`。
- L-123 谁答的，给人看时只用 `by_text(by, from)` 写。`from` 是调用方查好的名字（配对的人、定时规则；查不到就传编号），你本人答的传空。你 → `you`，从手机答的 `you from telegram`；`user:restore`（恢复备份时停回去的，A-79、W-111 写的）也写 `you`；别人 `Ann from discord`；岗位 `agent cara`；会话 `chat c12…`；定时 `schedule daily`；系统 `automatically`（前面不加 `by`）。选项 `reject` 显示成 `no`：`already answered: no, by Ann from discord at 14:05`。理由：各写各的，网页、手机、命令行迟早对不上。
- L-44 批准的选项各做什么，只用 P 的 `picked`（`act.md` P-97 的表），这里不另写。换成命令是：`session` `flow` `flow_any` `project` `project_any` `folder` `forever` → 先 `grant add`，再批准；`as_read`、`as_change` → 先 `grant tool`（把这个工具改判成 `read`、`change`），再批准；`draft` → 拒绝，附的话是让它存成草稿、别发；`once`、`edit` 只批准，`reject` 只拒绝。要写 `grants.toml` 的走 `slow`：先写文件，成功了再提交回答；中间断电，L-45 会把它答掉。
- L-45 加了一条新授权、或者改判了一个工具以后，把所有开着的 `approve` 照新的授权（`grants::check`）、新的类别重看一遍，不用问了的自动答 `once`，`by = system`，记下授权编号。**有两种不替你答**：① 只有你能点的，建待办时在 `body.once` 记一个真：记录里 `cover` 是 `none`、或者 `grant` 是空的；**别的扩展也在问**（`runner` 的 L-63、L-138，刹车，脚本钩子），没有记录的也算。怎么认只有一处：`actions::only_you`（`act.md` P-93），对话里的菜单问的也是它。别的扩展也在问的（`asked` 和内核那句对不上），有记录的，选项最多保留 `once`、`edit`、`reject`；没有记录的只有 `once`、`reject`（`act.md` 5.3）。② 记录里 `cover` 是 `named`、新授权没写明对象的。理由：授权只答得了权限那一问；一条新授权顺手把别的也答了，同一封信就会再发一遍，你自己写的守门脚本也白问了。函数 `approve::regrant(tx) -> Result<u32, DbError>`（在 `approve/grant.rs`）。谁调：你答待办加了授权、改判了工具的那个事务里当场调；`approve::sweep` 每一遍开头拿授权的内存缓存和上一遍比，变了就调，开机那一遍一定调；只要还有开着的 `approve`，`sweep` 交回的下一次时刻不晚于 60 秒以后。所以命令行加的、手改文件的、写完文件就断电的，最多一分钟后也都答掉。**授权没了也要重看**：收回一条授权、把工具改判回去以后，凭它自动答的（`by = system`、`answer` 里记着那条授权的编号）、工人还没取走的 `approve`，同一遍 `regrant` 里照现在的授权重看，不放行了的改回 `open`、清掉回答，不再通知一次。谁调同上：`grant revoke` 的那个事务里当场调，手改文件的等下一遍 `sweep`；还有这种“自动答了没用上”的，`sweep` 交回的下一次时刻同样不晚于 60 秒。你亲手答的照 L-148。
  - 凭证确认按 `act.md` 第 6.2 节办。合并理由后仍是 `only_you`、`cover=none`、`body.once=true`，只给 `once/reject`。服务端也只收这两个选项，禁止代答、批量同意、改参、建授权。只在可信内存保留冻结的请求。执行前核销本人对本次调用的单次批准，重启后作废。标记升级、去处或内容变了，或只剩日志而无法核验时，答 `Deny`，不执行。
- L-148 **撤了授权，你以前亲手批过、还没用上的，也不算数。** 理由：撤授权的意思就是“这类事先别做了”，旧批准不该接着往外发；代价只是多问一次。做法：
  - 批准的 `answer` 里多一格 `near`（授权编号对着它的到期时刻，不过期的写空）：那一刻哪条授权管得到这个动作（`grants::check` 的 `covered_by`；答 `flow`、`forever` 这些当场建的那条，和因为 `act.md` P-57 才问的那次，都记）。`regrant` 每一遍给还没用上的补一次：批完以后才加的授权也记进去。
  - `regrant` 看到 `near` 里有、还没到期却没了，而且 `grants::check` 说现在要问的：改回 `open`、清掉回答，`body.again` 写 `You approved this at 14:02, then took back a permission that covers it. Approve it again to go ahead.`，照 L-42 再通知一次：你以为这件已经办妥了。你再批，就是新的回答，不会来回问。
  - `near` 空着的不动：没有哪条授权管过它，你批的就是这一件。撤的是别的对象、别的类别的，也不动。授权自己到期没的，也不动：你没有撤，批过的照用。工人已经取走的（7.2 第 5 步）不收：取走到真跑只隔一次开会话，没开成的会把标清掉。
  - 谁调、最晚多久重看，和 L-45 自动答的一样；开机那一遍排在派活前面，所以断在“收回写进文件”和“重看”中间，或者取走了、还没送进会话就断，重开以后都发不出去。
- L-46 普通批准绑定的是内容，凭证确认另按 `act.md` 第 6.2 节核销。普通批准的 `digest` = 工具、连接、目标、规范化参数的哈希，由 P 的 `actions` 扩展算好，写在 `Custom{owner:"actions", kind:"ask"}` 里。你改了参数再批（`edit`），两个摘要都记。批准以后对象变了，由 P 在执行前那一遍答 `Deny`，模型重新提。
- L-47 不重复问，两条：
  - 同一个任务里你否过的（天天重开的只算这一回的，L-154）同一个 `digest` 又提：同一个会话里由 P 在过闸时拦（`act.md` P-45），不会到这里；**换了会话的**（新的尝试、别的步骤）这里自动答 `reject`，附同一句话：`blocked: send email to bob@example.com | rule: you rejected this at 14:02 | to allow: explain why it is needed and ask in your reply`。你在任务里发过新消息以后，这条失效。到期没人答的不算你否过。
  - 换了新尝试，同一步又提同一个 `digest`，而上一条已经答过还没用上：沿用那个回答，旧的标 `applied`。凭证确认的 `once` 不跨尝试沿用。
- L-48 先按 `base.md` B-35 遮盖凭证，再生成标题、目标、预览、参数、摘要和通知。凭证确认只落安全的操作类别和随机引用，完整的安全请求仅在可信界面从内存展示。普通待办的 `body` 放给你看的东西：做什么、发给谁、预览、完整参数、哪条规则在哪个文件，还有 `level`（这个会话的敏感级别，`labels::of`；答完以后界面照它遮住，`gateway.md` S-39）。岗位在任务里要的，多一行谁为了什么要的：`asked by writer, for r12… (started by rivals-lead)`，岗位名是那次尝试的 `who.agent`，括号里是把这个任务派下来的岗位（建任务那条事件的 `by`）；你自己发起的没有括号，对话里直接要的没有这一行。了结后只留标题、目标、摘要哈希、类别、连接（后两样给 L-159 数打扰用），原文还在会话日志里。`secret` 的值不进这张表：先写 `secrets/<名字>`，再答一个空值；带着值来答的，`answer` 不收，回 `bad_request`：`secrets are not taken here; on your computer: openagent secret set <名字>`，待办还开着（收了就进了库，再也擦不干净）；手机上不让填，只提示去电脑上填。只有 `yes`、`no` 的那种没有值：答 `yes` 由 P-109 把项目记上。
- L-109 步骤或任务停下来等你说话（`flow` 的 `Ask`；`Replan` 不是等你，照 `runner.md` R-164），驱动器照这张表建待办，键 `<任务>:<路径>:<nth>`，第一个选项是默认，带 * 的要写一句话。选了就在 `answer` 的同一个事务里发右边的命令，标 `applied`；命令被拒看为什么：步骤已经走了 → 标 `void`，回 `conflict`：`this step has already moved on`；别的原因（数不对、图不合法）→ 整个回滚，待办还开着，原因当场给你看（L-113）。键是 `lack:<任务>:<缺什么>` 的（`verify.md` V-78）：别的步骤缺同一样，路径并进 `body.steps`，不新建；答一次，对每一步各发一条命令，已经走掉的跳过，一步都没成才算 `conflict`。

| `why` | 种类 | 选项 → 命令 |
|---|---|---|
| `attention` 交的时候说要你看 | `question` | `accept` → `release{Done}`；`redo`* → `release{Rework}`；`drop` → `release{GiveUp}` |
| `check_unknown` 判不了 | `review`，内容用 `verify::ask_body` | `pass` → `release{Done}`；`fail`* → `release{Rework}`；`again` 缺的装好了、登录好了，再查一遍 → `release{Check}`；`note_only`（只在 `lack:` 的上面）照交，注明没查 → `release{Done}`，这个任务里不再为它问；`drop` |
| `max_items` 列表太长 | `question` | `raise` → `patch` 成这次的项数，加 `release{Retry}`；`drop` |
| `no_cap` `auth` `billing`。`no_cap` 先问 `agent::gate(rd, …)`，答 `Off`、`Next`（岗位停用了、换了人）的不在这里建，归 A-46 | `question` | `retry` → `task::repin`（`runner.md` R-124）加 `release{Rework}`；`drop` |
| `NewWay`，规划方也没办法 | `question` | `retry` → `release{Retry}`；`drop` |
| 模型拒答：`NewWay`，最后一条 `fails` 是 `refused` | `question` | `retry_with:<条目>`，你配过的别的模型每个一项 → `task retry` 带 `model`；`drop` |
| 外部执行器崩满次数：`NewWay`，最后一条 `fails` 是 `crash`、那次不是自带的执行器（`connect.md` C-214） | `question`，正文带接手单 | `retry` → `release{Retry}`，接着上次的做；`continue_with:<执行器>`，显示 `Continue with <名字>`，每家一项 → `task retry` 带 `executor`；`start_over`，显示 `Start over` → `task retry` 带 `fresh`；`drop` |
| 步骤排着，原因 `flow`：要的流程版本没了（W-88） | `question` | `use:<版本>` → `patch` 那一步的版本；`drop` → 停掉这个任务 |
| `limit` 容器自己的上限 | `budget` | 键、选项照 L-31；`add` → `patch` 那个 `limits` 加 `release{Rework}`；`finish` → `release{GiveUp}` |
| 任务停在 `time` `cap` | `question` | `add` → `set_limits` 再给原来那么多，加 `resume`；`finish` → 同 L-31 的 `finish` |
| `unknown_action`、岗位停用 | 不在这里建 | L-66；`team.md` A-46 |

- L-110 `approve::settle(tx, session, seen, ended)`：`seen` 是日志里 `Resumed{Approval}` 的全部 `of`。答过、`of` 在里面的 → `applied`；还 `open`、`of` 已经在里面的（你在没接进 Gateway 的终端里打开那个聊天，在对话里答了；步骤的会话开不了，`runner.md` R-218）→ 也是 `applied`；`ended` 为真时还 `open` 的 → `void`，答过没送到的留着给 L-47 第二条。工人每次接上会话、尝试结束的事务里各调一次，待办就不会没人收。
- L-128 `approve::rebody`：一条开着的待办补一段正文（试岗做完了，`team.md` A-47），要做的命令、编号、提醒过几次都不变，不再通知一次。没有开着的回 `false`，一个字不动。
- L-116 `approve::on_ended(tx, run)`：任务结束的同一个事务里（`runner.md` R-19）调，这个任务还开着的待办全部标 `void`，理由 `the task ended`。`command` 除外：它不挂在任务上。流程没做成时问你的那条（`auto.md` W-119）也是命令，不在里面。
- L-119 `approve::waived(rd: &Reader, run: &RunId) -> Result<Vec<String>, DbError>`：这棵任务树里答过 `note_only` 的都缺什么（验收的 `load` 用）。一条待办里缺好几样的，拆成一样一项回，不然只缺其中一样的下一步又来问。
- L-113 答了、到期了，谁要知道，在同一次提交里告诉；对方当场收下的（等待到了、消息送了、岗位和规则认了），这条待办同一次提交里就标 `applied`。先停在 `answered`、等用上才标的只有三种：会话里的批准（L-110）、`command`（L-115）、外部服务的问题（L-122）。对方说不行（`wait::arrive` 回 `Invalid`、`agent::on_answer` 报错），整个回滚，待办还开着，原因当场给你看：

| 待办 | 答了 | 到期 |
|---|---|---|
| 挂在步骤上的（`wait::open` 开过） | `wait::arrive(tx, "ask:<编号>", 回答, seq)` | L-50 |
| `ask_user` 的提问，没有等待挂着（会话还在跑，或刚停） | `message::post` 给那个会话，编号 `ask:<编号>` | 同左 |
| 键以 `agent:` 开头 | `agent::on_answer(tx, key, Some(&回答))` | `agent::on_answer(tx, key, None)`（A-48） |
| 键以 `account:` 开头（`connect.md` C-9） | `connect::on_answer(tx, key, Some(&回答))`：同一个事务里做完库里的，提交以后再换令牌 | `connect::on_answer(tx, key, None)`，当 `no` |
| 键以 `after:` 开头（`runner.md` R-200） | `after::on_answer(tx, key, &回答)` | 当 `wait`，接着等 |
| 键以 `outbox:` 开头（`connect.md` C-85、C-86、C-181） | `channel::on_answer(tx, key, &回答)` | 只是待办到期，那条原来是 `unsure`、`failed` 的还是那样 |
| `server`，没有等待挂着（网页、手机上的聊天） | 原地等着的当场用上；过了 10 分钟的给会话一句话（L-122） | L-50 |
| 键以 `budget:`、`start:` 开头 | `budget::on_answer(tx, id, key, &回答, by)`（L-31、L-36） | L-50 |
| 键以 `undo:` 开头（L-72，第 3 批接上） | `undo::answered(tx, key, &回答, by)` | 没有期限 |
| 键以 `crash_loop` 开头（`runner.md` R-88、R-169；种类 `question`） | `boot::on_answer(tx, &Asked)`：`resume` 当场恢复，`leave` 不动 | 没有期限 |
| 别的 | 照 L-44、L-66、L-109、L-114 | L-50 |

- L-152 **按键的开头、按种类分的那几行，就是 `parts.rs` 的 `answers` 表**（`runner.md` R-205）：`answer`（答了）和 `sweep`（到期，`answer` 传空）都先问 `find_answer`，开头或种类对得上的那一行办。它答 `true` = 办了，`false` = 不归它，照上面最后一行；它报错，整次回答退回。没有一行认，又不是这几种的：有等待挂着的（`wait::open` 开过）、键是 L-109 那两种（`<任务>:<路径>:<nth>`、`lack:`）的、会话的提问和批准、`secret`、`command`。这样的不看挂没挂着任务，答的时候一律回 `unavailable`，文字 `no module handles "foo:1"; this ask stays open`，库里一行不变；到期的照 L-50 标 `expired`。`approve/store.rs` 不点名别的模块。理由：每多一种问法都来改这一个函数，十张卡抢一个文件；新模块忘了登记，你点的那一下会被悄悄吞掉；挂在任务上的键（`crash_loop:<任务>`）也会，所以不看挂没挂。

**命令也能变成待办**（`approve/propose.rs`）

- L-114 会话发来约定第 7 节中间那一档的命令，分派时不拒，改调 `propose`（`runner.md` R-23），马上回 `{"pending": "<待办编号>", "title": "Change preset from balanced to free"}`，会话接着做别的。标题由 `title(&cmd)` 按命令生成，不用 agent 写的话；`memory forget` 的是 `Forget 11 memories`（一条是 `Forget 1 memory`），不带记忆原文：了结后标题还留着，带了就忘不干净。正文放整条命令、谁提的、现在的值和改后的值。同一条命令再提一次，返回原来那条（L-41），提的会话都记下。仅 `task submit` 在共用待办或送出编号前须先核同一受信原提议人、同一提交和当前可见性，异源或不可证就通用拒绝，不登记旁听者，不交旧编号。原提议人取自待办中受信记录，不能从命令或请求键猜。**改了再提，旧的那条收掉**：同一个会话（系统提的算一家）对同一样东西又提了一条（命令的种类、名字都一样，例如都是 `trigger add build`），还开着的旧那条标 `void`，原因写 `replaced by <新编号>`，再点它回 `conflict`：`this was replaced by a newer request: <新编号>`；别的会话提的不动。理由：你说“改成 9 点”，不该 8 点和 9 点两条都开着。你点 `do`：以你的身份执行（`By::User`，`via` 是你在哪点的），请求编号 `ask:<待办编号>`；成了标 `applied`，回答里就带结果。失败 → 还停在 `answered` 的才回到 `open`（改的那句带 `WHERE state = 'answered'`），原因写在正文最前面，你可以改好再点；执行途中自己被作废了的（点头那一刻再读一遍，内容变了，收掉旧的、照新的另提一条，`base.md` B-241）留着 `void`，不又开着。做成了、没做成、你点了 `drop`，都给提它的会话送一条消息（走 `runner.md` R-101 那条路）：`Done: change preset from balanced to free.`、`Not done yet: … <原因>`、`The user said no to: … <你写的话>`。没有期限（`extra` 带了 `due_ms` 的，到点当 `drop`），第 1、3 天各提醒一次；`extra.quiet = true` 的（第 4 批，只有 `memory.md` N-97 用）只在提的时候说一次：建的时候 `asks.remind_ms` 写空，`approve::sweep` 只照这一列提醒，不用改。理由：可要可不要的建议，不答也不耽误事，一件说三遍就是打扰。**二选一的**（也只有 N-97 用）：`extra.or = { id, label, cmd }`，`do` 和 `drop` 中间多这一项，选了就执行它那条命令，编号、权限、断电、回话都和 `do` 一样。**岗位、团队、规则**先在保存点里真做一遍再退掉（`Tx::scoped`）：有毛病当场回给它，不等你点了才发现；没多要权限的就直接提交，不建待办。正文里另存着提它的那一刻的来历（会话的 `labels`、`bound`、原话），执行时照 `team.md` A-7、`auto.md` W-51 记进去，不因为是你点的就变成“你敲的、什么都能做”。理由：不给它们各造一套“等你点头”的半成品状态，断电、改了再批、重复提都用这一条。
- L-140 **从聊天软件点头办一条命令，另要那条命令自己那一项**（第 4 批，C-73）。和你写的程序同一个说法（`gateway.md` S-150）：`do`、`edit` 先拿里面那条命令问 `rights::of`。
  - 别人：那一项他没有就不办，回 C-73 那句，待办不动；会记下授权的那几个选项（`act.md` P-97 的 `session flow flow_any project project_any folder forever as_read as_change`）另要 `config`。
  - 你本人的手机少要一点：规则、岗位、团队、流程、项目、记忆、任务，有 `approve` 就行，多要了什么权限待办上一条条写着；`ops config`、`grant`、`pack`、改和删连接、调高花费上限要 `config`，`channel pair` 只写了码或地址的要 `pair`。只有你本人能做的那一行（换号、改别人能做什么也在里面），谁的手机上都点不了，你的也一样：待办留着，你的手机回下面那句的前两句，别人回 `you can view tasks here but not do this; ask the owner`。没有的回 `this changes settings, and this chat may not. On your computer: openagent ask answer <编号> do. To allow it from here: openagent channel pair <地址> --allow task,approve,config`。`drop`、`reject` 都有 `approve` 就行。
  - **放宽的要点两步**（C-94 那一套，文字答的回 `Reply again to confirm: yes 4F2`）：放人进来；加授权、把工具改判得更松；装、启用、更新带权限的包；调高花费上限；`gateway.md` S-158 的 `looser` 答真的设置。
  - 电脑上、控制台里答的照旧点一次。断电：第一下只改那条消息，不写待办，断了再点一遍。
  - 理由：C-73 说改设置要 `config`、放人要 `pair`，可命令变成待办以后，只有 `approve` 的人点一下 `do`，就能换成放手档、放别人进来。
- L-115 **断电也只执行一次**，靠的是请求编号。顺序：① 你的回答先提交（`answered`）；② 用 `ask:<待办编号>` 走平常的分派执行；③ 标 `applied`、送消息。断在 ①② 之间，或者 ②③ 之间：开机时（先于清 7 天前的 `requests`）把停在 `answered` 的 `command` 各再调一次 `carry_out`。命令已经做成的，`requests` 表里有这个编号，通过 R-25 核验后拿回第一次的结果，不会再做。批准代办的 `task submit` 在首次执行和重开都从受信待办核原提议人，绑定原提交与批准范围，另核批准人权限。执行或交回执前复核原提议人当前的派活、项目及资料权限，命中旧任务再按 R-32 核当前可见性。仅批准的增量按 R-150 放开。权限撤回或无法证明就拒绝，已有结果不重做、不外送；`slow` 的断在半截会接着做完，它们本来就要求能重做（R-26）；做失败的不存（R-27），所以你能再点。

### 7.2 从会话停下到接着跑 {#ledger-7-2}

1. 模型调了一个要批的工具。`actions` 扩展先写那条 `Custom`，再答 `Ask`；内核落 `Suspended{Approval{asks}}`，整个会话停住，不占模型（`crates/agent-kernel/src/decide/gated.rs:82-97`）。
2. 工人看到停稳，一个事务：`approve::from_session(tx, who, of, asks, customs, previews)` 每个被问到的调用建一条（没有配对的 `Custom` 就用内核的理由当标题），`budget::close`。让出名额，10 分钟没答就关掉会话（`runner.md` R-60）。
3. 你在哪答都是 `Cmd::Ask(Answer)`。凭证确认只接受在可信界面看全这次请求后的本人选择。
4. `approve::decisions(rd, session, of) -> Option<Vec<CallDecision>>`：这一批**全部**有了回答才返回 `Some`。内核要求一次给齐（`crates/agent-kernel/src/decide/approval.rs:34-43`）。收件箱里同一批的合成一组，涉及凭证的仍须逐项确认。
5. 工人在 `budget::hold(keep)` 的**同一个事务**里先调 `approve::take(tx, session, of) -> Result<Option<Vec<CallDecision>>, DbError>`（在 `approve/session.rs`）：照第 4 步再取一次，答全了就给这一批各记上 `body.taken`（本进程的届号），再交出来；有一条没答（刚被收回），或者排它的那一步还在重做（L-52），就答 `None`。答 `None`、或者钱不够，整个事务退掉，标也不留，接着等。**取走了**只有一个意思：`body.taken` 等于本进程的届号，这以后 L-43 的改答一律 `conflict`；别届留下的当没取走，因为那一次没送到，你可能已经撤了授权、想改答。送进会话的就是 `take` 交出来的那一份；再开会话，发 `Resume{Approval{of, decisions}}`。会话没开成、`Resume` 没送出去的，工人在报这次失败、或者报停着等（`Parked`，`runner.md` R-130）的同一个事务里调 `approve::untake(tx, session, of)`，把这一批的 `body.taken` 清掉，开成了再 `take` 一次。理由：同一届里容器起不来，能停一整天，这一批一直算取走了，你收回授权、改答都不收，环境一好信就发了出去。断在这以后：重启先照日志 `settle`（`runner.md` R-85 ③），送到了的标 `applied`；没送到的还是 `answered`，照 L-45、L-148 重看过，没收回的再 `take` 一次送进去，内容不变。
6. 收下 → `approve::settle`。报 `StaleApproval` 或 `NotAwaitingApproval` → 也调它：日志里有同一个 `of` 就是上次已经送到；没有就标 `void`。断在这两步之间，重启后也按这条认出来。

- L-49 Gateway 开的会话一律 `AskMode::Suspend`，不看权限档里的 `ask` 键。本来就是“拒绝”的规则照旧拒绝，变的只是“要问”的那些。
- L-50 到期。停着等人的一律 `[run] hold_days`（7 天），`due_ms` 就写那个时刻；流程、触发规则自己写了期限的用写的。第 1、3 天和到期前一天（默认是第 6 天）各提醒一次。到期只是放弃这一步，手上的东西都留着，`task retry` 接着做。`approve::sweep(tx)` 到点按种类办：

| 等的是 | 到期 |
|---|---|
| 会话里的批准 | 当成没批送回会话，附 `No answer for 7 days, so this was not done. Finish with what you have and say what is left.`（天数写实际的） |
| 挂在步骤上的（`human`、密钥、缺材料） | 钟在 `waits.due_ms`，由 `wait::sweep` 关，那一步放弃，同一个事务里 `approve::void(…, "timed out")`；这里的 `due_ms` 只抄一份，用来显示和提醒 |
| 步骤 `held` 的（L-109） | `flow` 自己到点放弃（F-86），待办跟着收掉 |
| 加预算 | 照 `finish` 办，已有的交出来 |
| `ask_user` 的提问 | 自带 `default` 的 24 小时，没带的 7 天，到点替你答（`Pick`，那句话由 M 给，M-90），步骤接着做完，不算失败 |
| 外部服务的问题（L-122） | 当成没做，绝不替你答：`tool` 步骤放弃这一步，`task retry` 接着做；聊天里的只收掉待办 |
| 外部动作不明的、`command`、反复崩的（键以 `crash_loop` 开头） | 没有期限，一直开着，第 1、3 天各提醒一次；动作的以后每 7 天再提醒一次，不然那一步停着没人知道 |

- L-127 关机、合盖、你暂停的那段，不算在期限里：`approve::shift(tx, None, slept_ms)`，暂停着的任务先不推（`sweep` 也跳过它的待办）；恢复它的时候传 `Some(它)` 和停了多久，一次推够。用默认 `hold_days` 的，`due_ms` 加 `slept_ms`，提醒的时刻跟着走；自己写了期限的、`ask_user` 自带 `default` 的不加；停着的时候到期的改成现在加 60 秒，让把它带起来的那条回答先进来。哪条用了默认：`ask` 建的时候在 `body.held` 记一个真，挂在步骤上的照抄 `NewWait` 的 `spec.held`（`auto.md` 8.2），别的到期时刻正好是现在加 `hold_days` 的算。理由：电脑关了 8 天，回来不该全过期。
  - `approve::clock(rd)`（自动拉起的进程退不退看它，`runner.md` R-100）：开着的待办里最早的下一个钟（提醒、默认答案、零点续钱、到期）。不算的：暂停着的任务的；`command`；反复崩的；外部动作不明的，第 3 天以后每周那次提醒。都没有就 `None`。理由：这几种没有非到点不可的事，下一条命令把进程带起来再提醒也不迟。

### 7.3 没人在场时先做别的 {#ledger-7-3}

- L-51 等批准的只是那一步，图里别的步骤照跑。
- L-52 **先排队，后办**（批 2B）。一个后台会话要批的是“发给别人、发布、付钱、删外部的东西、邀请别人”这几类，它不用停在那等：
  1. 工人调 `approve::later(tx, …)`，往图的**最外层**加一个 `tool` 步骤（原来那步在 map、loop 里也一样），工具和参数照抄，角色、预设、环境、工作目录抄原来那一步。不写 `optional`：批了却没做成，任务要算 `incomplete` 并点名。最外层没写 `output` 的，同一个补丁把现在的结果写明（flow F-65）。编号是 `later_` + `sha256(原来那一步的路径, 工具, 连接, 目标, 本会话里同一类事的第几次)`（同一类连目标都一样，L-62：重做时少发一封给别人的，编号也不错开；规则到点重开的再拼一项第几回，L-154）前 8 位（几项用换行连，里面的换行先换成空格），所以断电重来、换了新尝试再提，都落在同一个步骤上：没批的、和批了还没开始做的（待办停在 `answered`、工人还没取走，这一步还没有动作行）换成新内容（代加一，旧待办 `void`，重新问你；内容一字没变的照 L-47 第二条沿用回答）；在做的、做过的不动，并告诉模型。**排它的那一步正在重做时，批了也不送**：`approve::take`（7.2 第 5 步）多看一眼，那一步的代或尝试号和排它的时候不一样了、又还没停稳，就当还没答全，接着等（R-60 每分钟看一眼）；那一步第一次还没跑完的不算，批了马上发。停稳以后：又提了，照上面换成新内容；真重做过、没再提，那一步上报的事务里把它从图里删掉（`approve::dropped(tx, run, 那一步, 第几次)`，在 `approve/later.rs`）；照旧结果沿用、没有重跑的（`flow.md` 6.3），你批过的原样有效，不再问一次。理由：不作废、不重建，就没有“信没人管了”和“旧稿又摆出来问你”这两种。
  2. 原来那条待办建出来就标成已答（`by = system`，`Reject{note}`，`body.later` 写新步骤的编号），所以断电重来不会再排一次。`note`：`Not done yet. It is queued as step later_3fa2b1c0 and will run exactly as written once the user approves it. Continue with work that does not need its result. If nothing is left, finish and say it is waiting.`
  3. 新步骤照 7.2 自己停下等批。五封信一次批完，一起发。你拒绝的，同一个事务里 `set optional = true`：是你不要，不算没做成。
  - 照旧停下等的：凭证确认（留在原调用，不复制到 `later_`）、命令行、写文件、跑出隔离这几类（后面的活要用它的结果）；直接跑工具的 `tool` 步骤（它就这一下，没有别的可先做，L-122）；直接下游里有 `wait` 步骤的（等的就是它换来的回音，信没发就开始等，等到超时也等不来）；有人在等的任务；`later_` 步骤自己。
- L-117 `approve::later_of(rd: &Reader, run: &RunId, path: &Path) -> Result<Vec<Later>, DbError>`：这一步（连同它里面的）排出去了哪些，只算这一回的（L-154）。照上面第 2 步的 `body.later` 找到新步骤，看它现在怎样：`Later { step: Path, state: LaterState }`，`LaterState = Asked | Refused | Running | Done | Failed`。验收的 `sent`、`state` 用它（`verify.md` V-41）：排上了就算这一步已经交代，你拒了的也算；批了没做成，由 `later_` 那一步自己报。理由：不认它，每封排着队的信都会被判成“没发”，打回去重写。
- L-53 子 agent 缺的是权限本身（规则直接拒绝）：它用 `submit` 交 `blocked`，写明缺什么；父会话收到的是资料，**不是批准**，它可以自己做（过自己的闸门），或者提一条命令请你点头（L-114）。
- L-54 `-p` 照旧：没人能答就退出码 2，`--approve` 接着来。

### 7.4 什么时候放开无人看管的外部写入 {#ledger-7-4}

- L-55 开发期间先关着：`action/gate.rs` 里一个常量 `UNATTENDED_WRITES = false`（判断函数 `action::unattended(rd, who, d: &ActionDesc, on: bool) -> Result<(), Blocked>`，测试传 `true`；`runner` 扩展只在过闸的第一遍、在 `look` 之前调它，传这个常量，所以被拦的不会先问你一遍，`runner.md` R-118），没人看管的会话做外部写入，除了你亲手批过的那一次，一律 `Blocked`：`blocked: send email to bob@example.com | rule: external writes from background tasks are not enabled in this build | to allow: run it from a chat`。发给你自己不算（走 C 的待发表）。
  - **你亲手批过的那一次不算没人看着。** 批完真要跑的那一遍（`recheck`）根本不调它；换了新尝试又从头过闸的，`unattended` 看 `asks`：同一步、同一个 `d.digest`（L-46），有一条你答过（`by` 是你）、还没用上（`answered`）的 `approve`，就放过去，照 L-47 沿用那个回答。只放这一次：做完再提一封、换了收件人或正文，摘要对不上或者已经用掉，照旧拦。理由：批准就是人站在后面；不然你多想一分钟，任务已经算没人看着（R-121），点了同意也白点。
- L-56 最后一张卡（L21，批 3）把它改成 `true` 并删掉那句话。合并前附五份跑过的证据：①手工、定时、验过签的外部事件走同一条只读流程，结果一样；②子 agent 的权限不超过父；③到每日上限会停；④总停对三种来源都有效；⑤回执不明时没有第二次发送。**1.5 发出去的版本里没有这条限制**：“P15-L21 已合并、那句话全仓搜不到”是发版检查里的一条（《05》第 8 节）。

### 7.5 外部服务反过来问你 {#ledger-7-5}

**做完是什么样**：有的服务（Gmail）办事前自己要问一句。后台任务也接得住：它的话原样给你看，你答了它才做，别的活照跑。直接对话里当场问，归 C。

```rust
// approve/server.rs。AnswerFn、LaterFn、Asked、Reply 都在 agent-std/src/mcp/asks.rs 定义（connect.md C-120 上面那段），这里只用；两个都在 connect::wire 里接上，由 P15-L24 接
fn server(core: &Core) -> (AnswerFn, LaterFn);
```

- L-122 **只有你能答**：程序、模型不替你答，有授权也不替你答（会话来答照 L-43 拒；L-45 只管 `approve`）。键里的摘要盖住连接、工具、参数、它的话、它要的格式。`answer` 先找同一个键上答过、没用过的，找到就在同一个事务里标 `applied`、用那个回答；它换了话就对不上，重新问你。没找到：

| 谁在调 | 怎么办 |
|---|---|
| `tool` 步骤（含 `later_`） | 开待办，步骤停下（`Blocked{need: "answer"}`，R-133）；你答了，同一个调用再发一遍（R-78），这时就找得到回答。送进会话的那条，正文第一行写死是 `ask:<待办编号>`，后面是你的回答：直接跑工具的假模型只看正文，看不到请求编号，靠它认出该再发一遍 |
| 任务里的 agent | 一个事务：动作行记 `failed`（它还什么都没做），照 L-52 排成 `later_` 步骤，由那一步去问；模型拿到 L-52 那句，接着做别的。这边留一行 `applied`、`by = system`、带 `body.later` 的，L-117 才找得到。提交后、结果进日志前断电：照 L-67 给会话补同一句 |
| 网页、手机上的聊天 | 开待办，原地等 10 分钟，你一答就接着做。没等到就回 `Not done yet. gmail asked the user a question (ask q12…). Continue with other work; you will get a message when it is answered.`，待办留着；后来答了，给会话一条 `The user answered gmail's question. Call gmail__send_message again with the same arguments.` |

  - 这个调用你已经点过头的，重发、排出去时都照 L-71 带一条已答的，不为同一件事再问你。
  - 你答 `no`：同一个事务里 `set optional = true` 加 `release{GiveUp}`，是你不要，不算没做成，也不再调用；聊天里给会话一句 `The user said no to: …`（L-114）。
- L-126 给你看的：第一行 `gmail asks: <它的话>`，第二行 `This question comes from gmail, not from OpenAgent.`。选项由 `choices(&want)`（`mcp/asks.rs`）算，和对话里的菜单是同一份：给网址的把整个网址写出来，不替你打开，选项 `done` `no`；只问是非的是 `yes` `no`，一个枚举的每个值一个选项加 `no`，它自己带着“不”的（Google 的 `DENY_ONCE`）不另加，选那个就是 `no`；几个字段的是 `accept` `no`，值照 L-125 填，手机上只写 `Answer on your computer: openagent ask show <编号>`。理由：它的话可能是骗你的，得看得出是谁问的、网址去哪。

**为什么**

- “Form elicitation only works as a control if the model can't answer the prompt itself.”（https://developers.google.com/workspace/guides/mcp-elicitation ）所以 L-122 不给授权留口子；要少问一遍，省的是我们自己那一遍（`act.md` P-105）。同一页也叫后台程序把问题送到人手上、答了再发一遍，它那边等 7 天。
- 问得越多越没人看：“users approved roughly 93% of permission prompts”（https://www.anthropic.com/engineering/how-we-contain-claude ）。所以不重复问（L-41、L-45、L-47），攒一起问（L-52）。
- 别家出过的事：71 次后台审批全被秒取消（https://github.com/openclaw/openclaw/issues/163794 ，用户自己统计的）；重启后待批的就没了（https://docs.openclaw.ai/gateway/restart-recovery ）。
- L-52 不让模型批完再调一次：重新生成的可能和你批的不一样。

**现有代码**：批准的规矩在 `docs/03-adr/0006-approval-model.md`，照用；非交互直接拒绝的那一处 `crates/agent-runtime/src/effects/gate.rs:261-264` 靠 L-49 不走到。旧规格的子会话一律 `AskMode::Deny`（`docs/04-spec/14-phase2.md:665`），不再用。

**套用还是自己写**：约 1000 行。

**怎么测**（`tests/approve_{store,grant,session,propose,later}.rs`、`tests/ask_server.rs`）：同键第二次返回同一编号；会话来答得 `denied`；一批三个调用答完第三个才送；选“这条流程”后另外四条同类自动放行；否过的不再问，你发了新消息后又会问；排队的参数逐字节相同，换尝试再提不多一步；L-109 每行、L-44 每个选项各一例；尝试、任务结束后没有还开着的待办；第 7 天没人答，等待和待办一起关、那一步放弃、别的步骤的结果都在，`task retry` 能接着做；`tool_step_waits_then_sends_once`。断电（`tests/crash_ask.rs`）：建待办前后、答复提交后、`Resume` 发出后各断一次，工具正好执行一次；`command_runs_once_across_crash`：点了 `do` 以后，执行前、执行后没标上各断一次，假的设置文件只改了一次。不误伤：`approved_on_day_three_still_runs`，三天后才批，照样执行；`session_keeps_working_while_command_waits`；`view_and_revoke_from_session_need_no_ask`；等的时候 `held = 0`、不占名额；`agent_step_is_queued_and_goes_on`。

### 7.6 问了你几次，分五样数 {#ledger-7-6}

**做完是什么样**：这些天打断了你几次，哪些是该问的、哪些是多余的，分得开；它自己解决了几件、因为没权限停下几件，也写着。

**怎么做**

- L-159 `trace --report`（`gateway.md` S-85）、评测的报告、每批末那张表，都照下面分五样，旁边写一共多少个任务：

| 样 | 算哪些 | 从哪数 |
|---|---|---|
| `needless` 不必要的打扰 | 同一个（类别、连接、对象）你连着点了好，从第 5 次起的每一次。`pay`、`delete` 不算：付五笔钱，五次都该问。测试里另有一种：每道题写明许问几次（`may_ask`），多出来的都算 | `asks`，数法是 `actions::worn`（`act.md` P-91） |
| `approval` 必须的批准 | 种类是 `approve` `command` `budget` 的待办，去掉上一行那些，也去掉系统顺手提的建议 | `asks` |
| `material` 缺材料的提问 | 种类是 `question` `secret` `server` `review` 的：要你给答案、给钥匙、看一眼结果 | `asks` |
| `solved` 自己解决了的 | 一步先没做成、后来自己做成了；模型不通，换了备用接着做成；说不清的外部动作自己查清了。一步最多算一次，为它问过你的不算 | `attempts`、`chosen` 事件、`actions` |
| `stopped` 没权限，所以停下的 | 想做一件不许做的事，被闸门拦下，到底没做成：一个任务算一次。因为缺权限整个没开工的（`act.md` P-32）也算。你当场点“不行”的不算：那是你的决定，已经记在 `approval` 里 | 会话日志里的 `stop`（`act.md` 5.2 节） |

  - 每条待办正好进一行，照 `asks.kind` 分。以后多一种待办，这张表、`trace/report.rs`、`evals/asks.py` 都要多一行，少写哪处测试都红。**弹没弹出来过，看两个时刻**：建的那一刻就答掉的（`answered_ms` 等于 `created_ms`：你否过的又来、排到后面去办的）你没看见，哪样都不算；别的都算，作废的、到期替你答的也算。**你点一下算一次**：`answered_ms` 相同的几条合成一次。12 封信点一下 `all 12`，是打断一次；顺带被新授权一起收掉的，也在这一次里。数 `needless` 用的也是合起来以后的次数。
  - 系统自己提的 `command`（要不要把做法存下来，`memory.md` N-97；要不要用学来的改动，N-68）你不理它，哪件活都不耽误：不进这五样，旁边单独写 `offers`。
  - **你插手几次，另写一行** `stepped_in`：活干着的时候你多说的话、打回、改计划、取消、接管浏览器，从 `run:` 流里 `by` 是 `user:` 的那几种数；答它的待办不算。理由：五样数的是它来找你，这一行数的是你不得不去找它，一个少了、另一个多了，不叫省心。
  - **只数给人看。** 闸门、选模型、省着花都不读这五个数。理由：拿“少问”当目标去调权限，最省事的办法就是该问的也不问；所以另有一道该问门盯着，两道要在同一个提交上都绿（《04》第 8.1 节）。
  - 只算 Gateway 里的任务和聊天；终端里直接聊的没有这本账，看 `allow stats`（`act.md` P-92）。
  - 敲了报告才算，只读库和会话日志；平常只在没权限被拦下时多记一条 `stop`。前三样和 `offers` 都从 `asks` 一张表数，断在哪一刻都对得上，不拿 `approvals.jsonl` 去减。
  - 领域包弹的待办就是这七种，进这张表不用改这里；它自己哪几件必须问、哪几件不许问，写在包里（《04》第 8.1 节）。

## 8 外部动作的账本 {#ledger-8}

### 8.1 哪些要记，怎么记 {#ledger-8-1}

**做完是什么样**：发邮件、下单、发布，断电、超时、重试、换了步骤都不会做两遍；说不清的先去查，查不到问你（终端里直接对话没有这本账，再做会先问你，`act.md` P-112）。

**怎么做**

- L-57 进账本的：Gateway 的会话里，`actions::describe(act, env, call)` 给出来、`actions::recorded` 说要记的，也就是级别为 `outward`、`final` 的，除了 `own`；命令行只有归成 `publish`、`pay`、`delete` 的那几行进（`act.md` P-94、P-116，L-139）。写了 `touches` 的不看级别，一律记一行，`look` 对它们照 `change` 办。**不进的**：读、本地文件、别的命令行、没写 `touches` 的发给你自己。推自己分支的 `git push`、`curl -X POST` 看不见内容，不进账本；断在半路时照一期告诉模型先看现状，`curl` 这几样没等到回话的，再发以前先问你（`act.md` P-112、P-116）。
- L-58 先记后做。顺序写死：
  1. 过闸时（执行前几秒到几天）：`action::look`，看是不是做过了。
  2. 执行前最后一遍（`CallView.recheck = true`，`runner` 扩展排在最后一个）：`action::intend` 写一行 `intended`（顺手记下这一刻本机的钟比外面快多少，`skew_ms`，`connect.md` C-36），提交成功才放行。写不进去，或者这次尝试已经结束（丢掉的旧会话迟来的），就 `Deny`；后一种的文字是 `blocked: send email to bob@example.com | rule: this attempt has already ended | to allow: nothing needed; the new attempt will do it`。
  3. 工具跑。要幂等键的接口从 `action::find(session, call)` 拿 `biz_key`。
  4. 工具结果落进会话日志，工人 `action::settle` 从日志结算：`Ok` → `done`，`Error` → `failed`，`Unknown` → `unknown`；回执的编号和链接由 `connect::receipt` 从结果里取。写了 `touches` 的（`connect.md` C-235），第 2 步先记下参数里就有的那几件和从几点开始，这一步、或者 L-65 查到以后，补上带回执编号的那几件和做到几点。
- L-108 `intended` 活不过这次尝试停稳。每次上报的事务里（`runner.md` R-62，含代停、丢句柄）`action::close(tx, session, log) -> Result<Vec<ActionId>, DbError>`，交回这个会话收工时还要等的（`final` 级、`unknown`、`next_ms` 不空；`change`、`draft` 的不在里面，L-68），R-62 拿它决定报不报 `Unknown{actions}`：日志里有它的 `ToolStarted`、没有结果 → `unknown`，去查；没有 `ToolStarted`，或结果是 `Error Denied Skipped`（执行前被挡下）→ `failed`。外部 agent 自己跑的命令，看它报没报结果，照 `connect.md` C-212。
- L-59 `biz_key` = `oa-` + `sha256(任务, 路径, 工具, 连接, 目标, 第几次)` 的前 32 位十六进制，第几次照 L-62 数；几项用换行连，目标里的换行先换成空格。规则到点重开的，末尾再拼一项第几回（L-154）。**不含尝试编号、代、正文**，所以重试、重启、返工都不换号，只有对方明确说没做的才换（L-62）。`目标` 认不出来时用参数摘要的前 16 位。

```rust
// action/store.rs
// ActionDesc 以 act.md 2.1 为准，P 定义并算出；Action 是 actions 表的一整行，字段名就是列名
enum Look { New, Done { receipt: Receipt, same: bool, step: bool /* 真 = 这个任务里别的步骤做的，L-138 */ }, Unsure { id: ActionId } }
fn look(tx: &mut Tx, who: &Payer, call: &str, d: &ActionDesc, cut: &[(String, bool)] /* 本会话里没跑到最后的脚本：编号、是不是自己出错停下的，L-137；没有是空 */) -> Result<Look, DbError>;
fn intend(tx: &mut Tx, who: &Payer, call: &str, d: &ActionDesc, allowed_by: &str) -> Result<ActionId, Blocked>;
fn settle(tx: &mut Tx, session: &str, results: &[ToolOut]) -> Result<(), DbError>;
fn find(rd: &Reader, session: &str, call: &str) -> Result<Option<Action>, DbError>; // 这个调用自己的那一行；没有，就是它认领的那一行（L-62 第 3 条）
struct Outside<'a> { object: &'a str, link: Option<&'a str> /* 流里写的 link，命令行做的比它 */, at_ms: Option<u64> /* 对方的时刻，空 = 只比编号 */ }
fn behind(rd: &Reader, conn: &str, x: &Outside) -> Result<Option<RunId>, DbError>; // 外面这一下是哪个任务做的，connect.md C-235
fn halfway(rd: &Reader, conn: &str, link: bool /* 这条流写了 link，命令行的那四样才算 */, now: u64) -> Result<bool, DbError>; // 这个连接上有没有还没准信、动到哪件还说不全的：动手以后，开着机的时间不到 15 分钟的才算（关机、合盖的那段从 boot/shifted 取，减掉）。auto.md W-38 问
fn of_step(rd: &Reader, run: &RunId, path: &str) -> Result<Vec<Action>, DbError>; // 这一步和它里面各步的，只给这一回的（L-154），V 验收用
fn since(rd: &Reader, run: &RunId) -> Result<u64, DbError>; // 这一回从几点起，L-154
struct ToolOut { call: String, spec: Arc<ToolSpec>, args: Json, desc: Option<ActionDesc> /* L-111 补行用 */, allowed_by: String, out: ToolOutcome, at_ms: u64 }
enum Under<'a> { Grant(&'a str), Run(&'a RunId) }
fn under(rd: &Reader, of: Under) -> Result<Vec<Action>, DbError>; // L-74 的清单
fn told(head: &str, acts: &[Action], now_ms: u64) -> String; // L-74 那一段，head 例 Permission removed.
fn next_step(a: &Action, now_ms: u64) -> String; // L-74 那半句，六种
// action/gate.rs（`unattended` 见 L-55，`preview` 见 L-61）
fn verdict(rd: &Reader, d: &ActionDesc, look: &Look) -> Result<Option<Verdict>, DbError>; // L-63：空 = 放行，交给别的扩展；Verdict 是运行时现有的
struct Receipt { at_ms: u64, id: Option<String>, url: Option<String>, text: String /* 最多 200 个字符（不是字节，不然中文只剩六十几个） */ }
```

状态怎么变，表只有一份，在 `flow.md` 10.3（`agent-flow::action::step`）：做成了 `done`，明确没做成 `failed`，没回音、断电 `unknown`，查实没做 `absent`，撤掉了 `undone`。

- L-60 没有从 `unknown` 直接回 `intended` 的路，所以不明的写入自动重发次数是 0。
- L-61 有草稿或预演的（`preview = true`）：要批的，建待办前先调 `connect::preview`，结果（报错也算）放进待办正文；不用批的，过闸时预演一次，预演报错就 `Deny` 并带上原话。预演本身超时：跳过，正文里写 `No preview available.`，不拦。谁调：都走 `action::preview(core, who, call, d) -> Preview`（`action/gate.rs`；`Preview` 是 `Text(String) | Failed(String) | None`；它用 `ActionDesc` 现拼一行不入库的 `Action` 交给 `connect::preview`）。要批的：工人在 `approve::from_session` 那个事务之前，对每个被问到的调用各调一次，结果交给它写进正文（`runner.md` R-60）。不用批的：`runner` 扩展真要跑的那一遍、`intend` 之前调，`allowed_by` 不是 `ask:` 开头才调（R-118）。

### 8.2 认出“这件已经做过了” {#ledger-8-2}

模型重试时会换个说法重写同一封信，所以不能只靠内容认。

- L-62 只有 `final` 级（`send publish pay delete invite other`）才认“以前做过没有”。`change`、`draft` 只记一行，照做，`look` 一律 `New`：重标一次邮件、改两回日历，你自己改得回来，不值得拦。例外一种：`change` 里连接文件写了 `makes = true` 的，叫一次多一件新东西（日程、工单、传上去的文件；开关、改状态的不写，设备上的工具也不算：开了又关、再开，是第三件事），只认摘要也一样的两种：以前的尝试做成过 → 照下面第 3 条回 `already done`，不再建第二件；本会话或以前的尝试里有一次还说不清 → `Unsure`，不盲目再建，怎么答看 L-63。别的几条不看。理由：断了以后接着做的那次又照单子来一遍，你的日历上就多一个一样的会；从说不清的那一行直接再发，就是 L-60 不许的盲目重发。只认摘要一样的：同一个日历上连着建五个不同的会，有一个没等到回话，不该把另外四个也拦下。“同一类事”= 任务、路径、工具、连接、目标都一样，“第几次”就在同一类里从 1 数；规则天天重开的任务，下面五条都只看这一回的（L-154）。`later_` 步骤的路径按排它的那一步记。“以前的尝试”：普通步骤看自己以前的尝试和它们排出去的 `later_`；`later_` 步骤只看自己以前的（内容定死了，你也看过了）。`look` 照这个顺序，第一条成立就停：
  1. 本会话有同类的 `unknown` → `Unsure`。
  2. 本会话有同类的 `failed`、`absent` → `New`，沿用这一行。
  3. **以前的尝试**做成过、摘要也一样 → `Done{same: true}`，不管那一行认没认领；一律改记成被这个调用认领，`action::find` 靠它从这个调用找到那一行。
  4. 以前的尝试留下的同类行里，取没被本会话认领的最早一行：`done` → `Done{same: false}`；`intended`、`unknown` → `Unsure`；`failed`、`absent` → `New`，执行时沿用这一行。这一条的认领（`claimed_by = <会话>:<调用>`）在 `intend` 时才写：你没同意的话，下次再提还是会被认出来。
  5. 同一棵任务树里已经不算数的步骤做过同一件 → 照 L-138 答。
  6. 都没有 → `New`，执行时新建，“第几次”加一。

  新的一次把顺序换了、先发一封全新的，会因为第 4 条先问你一句：是多问，不会多发。

  沿用一行时 `tries + 1`。`absent` 的 `biz_key` 不变：万一第一次其实做成了，对方认得出是同一件。`failed` 的换一个新号（“第几次”取同类最大的加一）：对方明确说没做，旧号只会把那次失败原样退回来。同样的道理，连接写了 `idem = "saves-errors"`（连失败的回答也按编号存着，`connect.md` C-122）、`Exact` 又查到确切的“没有”，记 `absent` 的同一个事务里就换新号；`Search` 的、你自己答 `no` 的不换。例外一种：你的设备（连接是 `[node]`）答过 `cut` 的，你答 `no`，同一个事务里就换新号：旧号它只会回 `cut off while running`（`connect.md` C-196），答多少次都做不出去。`resent` 跟着编号走：沿用一行、编号没换的记真，换了新号的回到假（`connect.md` C-34 用它分“这个编号用过了”说的是不是我们自己）。
- L-63 `runner` 扩展怎么答：
  - `New` → 放行，交给别的扩展决定。
  - `Done`、内容一样 → `Deny`：`blocked: send email to bob@example.com | rule: already done at 14:02 (receipt 18f2a…), not sent again | to allow: nothing needed; to really send it twice, do it from a chat`。agent 步骤看到的就是这句话；直接跑工具的步骤把它当成做完了（`runner.md` R-80）。
  - `Done`、内容不同 → `Ask`，理由 `an earlier try of this step already did this: send email to bob@example.com at 14:02`。你批了就是真的要再发一封。
  - `Unsure` → `Deny`（你选过 `leave` 的，中间一段换成 `nobody could confirm an earlier one`）：`blocked: send email to bob@example.com | rule: an earlier one may have gone through; checking with the service | to allow: wait for the check and do other work meanwhile, or: openagent action resolve a12… no`。写了 `makes` 的多一支：这家查不了，或者查满 15 分钟还没准信，改成 `Ask`，理由 `an earlier try may already have made this: <标题>`，你点了才另记一行再建；你选过 `leave` 的也这样问。理由：这一类不明，收工时不来问你（L-68），一直拦着就永远建不成。
- L-64 同一个会话里故意发两封给同一个人：不拦。
- L-138 **换了步骤也认得出。** 前四条都没中，再看整棵任务树（`runs.root` 相同的全部任务，也只看这一回的，L-154）：已经**不算数**的步骤，对同一个对象、用同一个工具和连接，做成过或说不清的 `final` 级动作，取最近一行：`done` → `Done{step: true}`，`intended`、`unknown` → `Unsure`；`failed`、`absent` 不算。不算数的有三种：`failed`、`canceled` 的步骤；被改图拿掉、换掉的；派它的那次尝试没成的子任务里的每一步（父步骤重试，会另叫一个新的子 agent）。
  - 还算数的步骤（做成了的、在跑、在等的）一律不看：一张图里本来就要给同一个人发几封的，一句都不多问。
  - 答法同 L-63，字换一换：内容一样，`Deny`，中间一段是 `an earlier step of this task already did this at 14:02 (receipt 18f2a…), not sent again`；内容不同，`Ask`，理由 `an earlier step of this task already did this: send email to bob@example.com at 14:02`，“以后都行”的授权也盖不住。
  - 断电：只读库，重跑答案一样。理由：`biz_key` 里有路径，换一个编号的步骤就算没做过；给 `bob` 有长期授权时，一封信改了两次做法，他就收到三封。
- L-154（批 4）**规则到点重开的，算新的一回。** 每天 8 点比价、最后一步发给老板：任务是昨天那个（`auto.md` W-124），路径、工具、收件人都一样，今天这封却不是昨天那封。
  - 最上层任务的 `runs.turn` 从 0 起。只有规则到点叫的 `project::resume`（`look` 是真）在重开的那个事务里给它加一。你说“继续”、`task retry`、改图都不加：那还是在补昨天那件，照旧认、照旧问。
  - `intend` 把最上层任务现在的 `turn` 抄进 `actions.turn`。`look` 的五条和 L-138 只看 `turn` 和现在一样的行，所以新的一回答 `New`：有长期授权的直接发，没有的照平常问你。同一回里的重试、断电、返工照旧拦。
  - **数这一回做过什么的，都从 `action::since` 那一刻数起**：最上层任务的 `resume:<任务>` 流里，最后一条 `look` 是真的 `resumed` 的 `at_ms`（`memory.md` N-110，和加一是同一次提交），没有就是 0。它和用它的几处各在自己那一批就写好，第 4 批以前总是 0。用它的：`of_step`、`approve::later_of`（L-117）、“你否过的”（L-47 第一条）、验收的 `sent` 和 `kept`（`verify.md` V-41、V-50；从会话日志里数的那半也是）。理由：不分的话，天天发给老板的那封，第二天起天天是 `sent 2 times, expected 1`，停下等你看；反过来今天忘了发，昨天那一行还在，就判成发过了。
  - `biz_key` 和 `later_` 的编号在末尾多拼一项 `turn`；是 0 就不拼，以前算过的号一个不变。
  - 上一回留着说不清的照旧去查、照旧提醒你，不挡今天这封。
  - 落库：`db/v5.sql` 里两句 `ALTER TABLE runs ADD COLUMN turn INTEGER NOT NULL DEFAULT 0;`、`ALTER TABLE actions ADD COLUMN turn INTEGER NOT NULL DEFAULT 0;`，旧行都是 0。加一和重开同一次提交，断在哪都是要么都有要么都没有。
  - 理由：不分回，第二天起每天早上都停下来问，长期授权也盖不住；内容碰巧和以前某天一样的，不发却记成做完。
- L-137 **脚本里面做的，算外面那个会话的**：`actions` 的 `session` 记 `ctx.home`，`call` 记 `<via>/<里面的调用>`（`base.md` B-261），L-62 的“本会话”因此把整段对话算在一起。结算照父日志的 `script_call`（`tools.md` T-116）去读里面那份日志的结果；这次尝试停稳时，`action::close` 把里面没有结论的一起收掉。里面花的钱经 `add_usage` 记到外面那次调用上。断电四处照 L-58。理由：不这样，换一段脚本再发，账本就认不出已经发过。
  - **没跑到最后的那几段里做成过的也认。** 父会话日志里没跑到最后的 `run_script` 有两种：断掉、后来没有接完的，因为一个动作说不清当场停下的也算这种；自己出错停下的。`runner` 扩展把它们的编号交给 `look` 的 `cut`。同一个会话里后来的脚本再做，`cut` 那几段里 `done` 的 `final` 级动作算“以前的尝试”（L-62 第 3、4 条）。
    - 内容一样的不发，**脚本里也不抛错**，不管哪条路认出来的（`cut` 那几段、以前的尝试 L-62 第 3 条、换掉的步骤 L-138）：`runner` 扩展照旧 `Deny`，同时 `ctx.emit` 一条 `Custom{owner: "runner", kind: "done_before", data: {call, from: {session, call}, receipt}}`，`from` 是当初做成它的里面那个会话和那次调用。脚本拿到的是当初的结果，接着往下走（`tools.md` T-115）。理由：平常的脚本是一个不带 `try` 的循环，第 1 封就抛错，断在第 12 封的，后 8 个人一封都收不到，模型还以为不用做了。
    - 内容不同的：断掉的那种问你；自己出错停下的当新的，照发。理由：出错改几行再跑是天天的事，每次都问就没法用；断掉的那种，可能只是模型把同一封换了几个字。
    - 认领了它的那一段后来跑到了最后，这一行就不再算“以前的”：再叫一遍就是真要再发一遍，20 个人都再发，不会只发后 8 个。
  - **带 `resume` 接着跑、又走到说不清的那一次**（`tools.md` T-117）：先认自己那一行，也就是同一个 `call`，排在 L-62 那五条前面。已经查清是 `done` 的，不再发，照上面不抛错那条给当初的结果；你答过 `leave` 的，也留一条 `done_before`，带 `unconfirmed: true`，脚本接着往下；查实没做的（`absent`、`failed`），沿用这一行再发；还在查的照旧 `Unsure`，停在原处。理由：不先认自己这一行，查清了的第 7 封会当成新的再发一遍，或者永远停在第 7 封。
  - 不拦的：带 `resume` 接着跑的是同一段，`call` 前半截仍写那一段头一次的编号，所以一段里本来就要给同一个人发两封的，不多问；接完的、跑到了最后的，不在 `cut` 里；不经脚本、直接叫的照 L-64。
  - 断电：`cut` 每次从日志现数，不另存。理由：脚本发到第 12 封断了，模型改一个字从头再跑，它只看得到“12 finished calls”，前 12 个人各收到两封。

### 8.3 不明的怎么查 {#ledger-8-3}

```rust
// action/lookup.rs
pub const LOOKUPS: &[&str]; // 取到点的那几句查询，pass 只从它拿
async fn pass(core: &Core) -> Result<Option<u64>, DbError>; // 走一轮，返回下一次几点；测试直接调
async fn watch(core: Core); // 反复调 pass
enum End { Found(Receipt), Absent { exact: bool }, Yes, No, Leave, NeverDone /* none，L-111 */ }
fn conclude(tx: &mut Tx, id: &ActionId, how: End, by: &By) -> Result<(), ApiError>; // 只有这一处；已经有结论的回 conflict
```

- L-65 `action/lookup.rs` 里一个常驻的小任务：取出 `unknown` 且 `next_ms` 到点的，调 `connect::lookup(core, &action)`（C，2A 才有；这以前是空函数，一律答查不了，走下表最后一行），时间是第 0、1、5、15 分钟。断网不算一次：`looks` 不加，`next_ms` 定在 60 秒以后，再断再等 60 秒；做了满 24 小时、一次都没查通的，不再干等，也问你（刚开机、刚开盖的 10 分钟里先不问，那时网多半还没连上），问了以后还是每 60 秒看一眼，网一回来就查清；只要有一条查通了（对方答了话，查到没查到都算），同一轮里把别的也在等网的 `next_ms` 都改成现在，马上接着查。理由：断一夜回来，不该再等上一小时才知道信发没发出去。网通着的，问了你以后每小时再看一次。查到了自动收掉待办。`next_ms` 空 = 不再管。

| 接口能不能查 | 查到有 | 查到没有 | 查不出 |
|---|---|---|---|
| `Exact`：能按我们的编号查 | `done` | `absent` | 接着查，15 分钟后问你 |
| `Search`：只能搜 | `done` | 最后一次还是没有才算 `absent`（刚发的东西可能要几分钟才搜得到） | 同上 |
| `None` | 用不上 | 用不上 | 立刻问你 |

- L-66 问你的那条是 `question`：`Did this go through? Send email to bob@example.com`，选项 `yes`（做成了）、`no`（没做成，可以再试）、`leave`（不管了，接着做）。对方认我们编号的（`idem`），多一句 `Answering no is safe until Dec 23 09:00: it goes out again with the same number, and the service counts it once.`，（答过 `cut` 的设备要换新号，不写这句）时刻是动手那一刻加 24 小时：编号对方只记这么久（Stripe 满 24 小时会清，AWS 记 36 小时，取短的）；提问时已经过了的，换成 `Look there first: answering no sends it again.`。`leave` 不加新状态：行还是 `unknown`，只清空 `next_ms`，以后不查、不问、不停步骤；同类的照样拦，之后仍能答 `yes`、`no`。`action list` 里标 `left by you`。
- L-67 有了结论（含 `leave`）：步骤还在跑 → 记结论的同一个事务里 `message::post` 给那个会话（走 `runner.md` R-101 那条路，和 L-114 的回话一样；工人订着自己会话的信，会送进去），键 `<会话>#action-<动作编号>`，撞上就是原来那条，重发无害；步骤 `held`、而且它的不明动作都有了结论 → 同一个事务由系统 `release{Rework}`，话就是这一句：`Checked: "send email to bob@example.com" went through (receipt 18f2a…). Do not send it again.` 或 `Checked: … did not go through. You may try it again.` 或 `Nobody can tell whether … went through, and the user said to continue. Do not repeat it.`。没有回执号的（是你答的 `yes`，或者这家不给），括号整个不写
- L-68 会话中途出现不明不停：模型接着做别的，同类的再来会被 L-63 拦。`change`、`draft` 的不明照样去查，结论告诉模型，查不出也不问你、不停步骤。收工时还有要查的 `final` 级，结果就是 `Unknown{actions}`，步骤变 `held`，照 L-67 自动放行。
- L-161 **说不清的，一张表看全。** 除了发给你自己的消息（最后一行），哪里都一样的四条：没有准信不盲目再发（L-60）；断网不算查过一次（L-65）；只有查到的回执和你能下结论；问你的那条没有期限，不会到期替你答（L-50）。

  | 在哪做的 | 查不查 | 什么时候问你 | 同一件再来 | 活停不停 |
  |---|---|---|---|---|
  | 后台任务、网页和手机上的聊天，`final` 级 | 第 0、1、5、15 分钟；这家查不了就不查 | 15 分钟还没准信；查不了的立刻 | 拦着，说正在查 | 别的接着做；收工还没准信，这一步停在 `held`，有了结论自己放开 |
  | 直接跑工具的步骤 | 同上 | 同上 | 查实没做的，照原编号再发一遍，不叫模型（`runner.md` R-80） | 同上 |
  | 建一件新东西的 `change`（写了 `makes`） | 同上 | 收工不问；同一件要再建、又查不清时问 | 还在查的拦着；查不清的问一句 | 不停 |
  | 别的 `change`、`draft` | 同上 | 不问 | 照做 | 不停 |
  | 终端里自己进程的对话（没有账本） | 不自动查；认得查法的写给你看 | 同一类、同一个对象再做时（`act.md` P-112） | 你点了才做 | 不停 |
  | 命令行：写了查法的（`gh pr create` 这些） | 跑它的查法，同上 | 同第一行 | 做成过的也认（L-139） | 同第一行 |
  | 命令行：没写查法的（部署、推 `main`） | 查不了 | 立刻 | 说不清的拦着；做成过的不拦 | 同第一行 |
  | `curl` 这几样带写方法的 | 不进账本，叫模型先看一眼 | 同一个地址再写一次时（P-112） | 你点了才做 | 不停 |
  | 你的设备 | 按编号问设备（`connect.md` C-192） | 离线、断过电的，15 分钟后 | 设备说没见过，用原编号再发 | 同第一行 |
  | 发给你的消息 | 平台能查的照查（C-86） | 结果和文件，查不了的问你收到没有 | 批准和聊天的回答自动再发一次并注明；通知不发 | 任务照样 `done` |

  - 你能答的只有三种：做成了、没做成（可以再试）、不管了（不再查、不再问，同一件照旧拦着）。恢复备份以后问的多一个 `none`（L-111）。
  - 连接写了 `idem` 的，没等到回话那一刻由连接池用同一个编号再要一次（`connect.md` C-34）：对方只算一次，还在记成“不明”以前，不算自动重发。
- L-69 不说“只执行一次”。`action list` 每行有一栏 `check`：`by id`、`by search`、`cannot be confirmed`（这家接口查不了）。
- L-111 以下按 `gateway.md` S-103 的①至④执行分支。可读同家仅启动（boot 和无路径 resumed）的例外保留原待办号，不记 ops:restore；有业务差异或旧库不可读才按下文换号。备份里没答的、答了没执行的待办由 `void_open(tx, None, ..)` 全部作废；正等着它们的步骤（`human`、会话提问、等加预算）在同一个事务里重来，放开以后会重新问你；会话停在等批准上的不用发，工人接上会话时照 `runner.md` R-60 再建一条。**还没开工、等你点头的**，键以 `start:`（L-36）、`after:`（`runner.md` R-200）开头，没有哪一步在等它：开着的那条作废的同一个事务里，照原样再 `ask` 一条，新编号，再通知你一次。理由：`budget::hold` 只看有没有开着的那条（L-9），只作废不补，总停一放开，它没等你点头就开工花钱。另外两处：① `settle` 遇到日志有结果、库里没有行：同一个事务里先走 `Start` 建一行，再走 `Ok`（成 `done`）或 `Lost`（成 `unknown`），状态表不加新路。`Unknown` 的平时说明没来得及记、也就没做，不补，只有备份时没做完的任务才补。② 这种任务（对话除外）第一次要做某一类 `final` 级的、又没有行：`look` 也这样先走 `Start` 再走 `Lost`，记一行 `unknown`（`allowed_by` 填这一次的 `rule:…`；`created_ms` 写 `ops:restore` 的 `backup_ms`，备份以后才开的 PR 照 `act.md` P-116 的 `{since}` 也查得到），答 `Unsure`，照 8.3 去查；查实没有就能做，查不了的问你，问句后加 `This may already have been done after the backup.`，多一个选项 `none`（这个任务那以后什么都没做过）：同一个事务里把这样记下的 `unknown` 都走成 `absent`；`asks` 里这个任务有答过 `none` 的，`look` 就不再这样做。
- L-139 **命令行的那几行**（`act.md` P-116）。写了 `check` 的：L-62 里的“目标”换成对象加换好字的 `check`（`{key}`、`{since}` 两格留着，查的时候才填；填了，下一次尝试就认不出是同一件），所以同一个仓库、不同分支的两个 PR 是两件事；`actions.lookup` 存换好字的那份；不明时由 `action/lookup.rs` 自己跑它，时间照 L-65：不经 shell、在隔离外、它自己的空目录里（同 `connect.md` C-31），最多 20 秒，参数值以 `-` 开头的不跑。有 `key` 的当 `Exact`，别的当 `Search`；登录过期、程序没装算“查不出”，连不上网不算一次。回执取它打印的那一行。
  - 没写 `check` 的（`terraform apply`、`vercel deploy`、推到 `main`）：`look` 只认不明的，不认做成过的（改好再部署一遍是平常事）；不明就照 `None` 那一行立刻问你，答了才能再来。
  - 断电：意图、结果照 L-58 的次序；查到一半断了，下一轮再查，查法只读。理由：没有这一条，一台机器建成了、连接断了，下一次尝试会再建一台。

**为什么**

- “Approval permits a tool call to execute; it does not guarantee exactly-once execution.”（https://raw.githubusercontent.com/openai/openai-agents-python/main/docs/human_in_the_loop.md ），那一页也建议没结果就记成不明、不自动重放。
- 幂等键是通行办法，但多数接口没有，所以主要靠先记后做加查询。`failed` 要换号，是因为 Stripe 会 “Retries with the same key return the saved response, including `500` errors.”，参数变了还会报错（https://docs.stripe.com/api/idempotent_requests ）。
- 正文不进 `biz_key`：重试是重新叫一次模型，正文几乎一定会变。

**现有代码**：断电时正在跑的调用落 `Unknown`（`crates/agent-kernel/src/decide/recover.rs:14-25`）；MCP 超时、断开、取消都已经是 `Unknown`，服务明确说失败才是 `Error`（`crates/agent-std/src/ext/mcp/tool.rs:324-393`、`:251`）。HTTP 连接照这个分法来。

**套用还是自己写**：约 600 行。

**怎么测**（`tests/action_store.rs`、`tests/action_lookup.rs`）：断电后换了正文再发 → 问你，正文相同 → 拒绝并带回执；第二次发甲乙丙 → 只有丙执行；明确拒绝后再试 → 同一行、新号，查实没做再试 → 旧号；`Search` 型第 5 分钟才搜到 → `done`；断网不算次数；没有查询接口 → 立刻问你。随机跑 5000 步：`unknown` 之后没有新的发送，除非先变成 `absent`。断电（`tests/crash_action.rs`）：意图提交前、提交后没跑、跑完没落日志、落了日志没结算，四处各断一次，取消、卡住丢句柄、强停、恢复旧备份也各一次：假服务收到的都不超过 1 次，没有一行停在 `intended`。不误伤：读邮件、写本地文件、`cargo test` 不进这张表。

## 9 补偿 {#ledger-9}

**做完是什么样**：做错了的外部动作，能撤的一键撤销，撤不了的明说、给出回执和下一步。

**怎么做**

- L-70 能不能撤由连接说了算：连接或能力包给工具写 `undo = { title, tool, args }`，`args` 里能用回执的字段，如 `{{receipt.id}}`。动作变 `done` 的那个事务里调 `connect::undo(tool, args, receipt)`（C-38）填好这一份，存进 `actions.undo`；没写 `title` 的它填 `Undo: <动作的标题>`。没写 `undo` 就是撤不了。写了 `within_hours` 的一起存。
- L-71 `action resolve { id, how: "undo" }` 建一个只有一步的任务（步骤种类 `tool`，直接跑），撤销本身也是一个外部动作，`undo_of` 指回原来那条：任务的 `request_id` 是 `undo:<动作编号>#<第几次>`（L-72 的是 `undo:<任务编号>#<第几次>`），每一步叫 `undo-<动作编号>`，`intend` 看到 `request_id` 以 `undo:` 开头，就照步骤名填。它成功 → 原来那条标 `undone`。再点一次：已经有一条撤销在做、不明或做成了，就回那一条，不再建；上次 `failed` 的才新建。点的时候先看 `within_hours`：从做成那一刻算起过了，就回 L-74 里过了时限的那句，不建任务；`Action List` 每行带 `can_undo`，过了就是 `false`，界面不给按钮。理由：对方已经不收了，点了只会多一次失败。
  - 你点的：点这一下就是批准。建任务时同时写一条已答的待办（同一个摘要），那一步停下要批时照 L-47 第二条沿用，不再问第二遍。
  - agent 提的：照常过闸门，该问就问。
- L-72 一次撤一个任务的全部：`action resolve { run, how: "undo" }`，按完成时间**倒着**一个一个撤。遇到一个没撤成就停，建一条 `question`（键 `undo:<任务编号>`），列出已撤的、没撤的和各自的回执，选项 `retry`、`skip`（跳过接着撤）、`stop`。撤不了的不挡别的，列在最后。
- L-73 流程里要“失败了就退”：写成普通的图，退的那步带 `when`。
- L-74 收回授权或取消任务时，回复里带上清单（`action::under(rd, grant | run)`）：正在做的、不明在查的、已经做成的，每件有回执、能不能撤、下一步怎么办，例 `Permission removed. 1 action is still in flight, 3 already happened: …`。下一步那半句只有六种，L-71 点了撤不了的也用它：能撤 `to undo: openagent action resolve a3 undo`；过了时限 `it could only be undone within 24 hours; change it on their side (receipt 18f2a…)`；没有撤法 `it cannot be undone from here; if it was wrong, correct it on their side (receipt 18f2a…)`；还在做 `still running; the result will show up in openagent action list`；不明 `checking whether it went through; you will be told`，你选过 `leave`、不再查的（`next_ms` 空着）写 `nobody could confirm whether it went through`。

**为什么**：倒着撤是通行做法（https://docs.restate.dev/guides/sagas ）。只做显式的：自动猜怎么撤，猜错就是第二次事故。

**现有代码**：没有。**套用还是自己写**：约 200 行。

**怎么测**（`tests/action_undo.rs`）：建日历再撤，原动作是 `undone`；三件倒序撤，第二件失败就停下问；agent 提的撤销走批准；`undo_after_the_window_is_refused`。不误伤：你点撤销后没有再弹批准。

## 10 停得住 {#ledger-10}

**做完是什么样**：`openagent stop`，一两秒内不再开新的、不再问模型、不再开始往外做；手上的几秒内停掉，对话里开着的后台命令一起停；停不到的当场点名（L-160）。重启后还停着，Gateway 没开也能停。放开后接着原来那次做，有风险的先问你。

**怎么做**

```rust
// agent-std/src/save/state.rs：ext/ 里不许碰文件（tools/check_rails.sh 规则 5）
enum Mode { Now, Drain }
struct Stop { scope: String, mode: Mode, by: String, why: String, at_ms: u64 }
struct Cleared { scope: String, at_ms: u64, until_ms: u64 }
struct Stops { stops: Vec<Stop>, cleared: Vec<Cleared>, broken: Option<String> /* 读不懂的原因，不写进文件；这时 stops 里正好一条 all */ }
enum StopsError { Busy(String), Io(io::Error) }
fn read_stops(home: &Path) -> Stops;
async fn edit_stops(home: &Path, clock: &dyn Clock, f: impl FnOnce(&mut Stops)) -> Result<(), StopsError>;
async fn reset_stops(home: &Path, clock: &dyn Clock, cleared: Option<Cleared>) -> Result<(), StopsError>;
// ext/breaker.rs：Breaker::new(act: Arc<Act>, remind: Option<u32> /* 空 = false */, repeat: Option<u32> /* 空 = false */, repeat_ok: Vec<String>)
// agent-runner/src/stop/active.rs
struct Who { runs: Vec<RunId>, agent: Option<String>, teams: Vec<String> /* 连上级 */, flows: Vec<String>, project: Vec<String>, said_ms: Option<u64> /* 只有你本人的聊天才有，L-83 */ }
fn who(rd: &Reader, run: &RunId, agent: Option<&str>) -> Result<Who, DbError>;
fn active(home: &Path, who: &Who) -> Option<Stop>; // 内存那份是进程里照 home 分的一张表，不在 Core 里；比 said_ms 早的停不算
fn over(home: &Path, who: &Who) -> Option<Stop>; // 同上，不看 said_ms：`runner` 扩展拦 L-83 那三样用
fn since(rd: &Reader, who: &Who) -> Result<Option<u64>, DbError>;
async fn set(core: &Core, scope: &str, mode: Mode, why: &str, by: &By) -> Result<Reply, ApiError>; // {saved, why, left: Vec<String> /* L-160 里停不到的、换了人还接着干的（team.md A-100），一样一句；没有就空 */}
async fn clear(core: &Core, scope: &str, drop_grants: &[String], by: &By) -> Result<bool, ApiError>; // 假 = 没停过
async fn watch(core: Core);
async fn catch_up(core: &Core) -> Result<(), ApiError>; // 先清掉内存那份：重启以后不算数
```

- L-75 总停记在一个文件里：`~/.open-agent/stops.json`，不放数据库。格式：`{"v":1,"stops":[{"scope":"all","mode":"now","by":"user:cli","why":"","at_ms":1797966120000}]}`。`scope` 是 `all`、`team:x`（含下级团队）、`agent:x`、`flow:x`、`project:x`（名字、编号、目录都认）、`run:x`（含子任务；只停一个任务用 `task pause`）。同一个范围再停一次就覆盖。Gateway 没开、命令行自己改文件放开的，多写一项 `"cleared":[{"scope":"all","at_ms":…,"until_ms":…}]`，平时没有这个键（L-85）。
- L-76 读写都在 `agent-std/src/save/state.rs`：`read_stops`、`edit_stops`、`reset_stops`（最后一个 `resume --all` 用：不读旧文件，写一份空的，要记 `cleared` 的把那一项带上；旧文件读不懂就先改名成 `stops.json.bad`）。改写时先抢 `stops.lock`，写临时文件、落盘、改名、同步目录；等满 2 秒还抢不到就报错，文字里有 `stops.lock`，文件不动。命令行的 `stop` 再试一次，还不行就明说没停好，退出码 1：`Nothing was stopped: stops.lock is busy. Try again, or end the background service yourself (pid 4312).`，没有 Gateway 就没有括号前那半句。文件不在就是没停；读不懂就当全停：`cannot read stops.json: <原因>, so everything is stopped. To continue: openagent resume --all (it rewrites the file)`；这条 `all` 是读的人当场造的，`at_ms` 用坏文件的修改时间，读不到就用现在：写成 0 的话，你说过话的聊天全都算比它晚（L-83），等于没停。`resume --all` 不用先读懂它，直接写一份空的，坏的那份改名成 `stops.json.bad`；放开前那些确认（L-86）照做，范围按全部算；Gateway 没开时照 L-85 记一条 `cleared`，坏文件读不出原来停了什么，`scope` 写 `all`，`at_ms` 用坏文件的修改时间。
- L-77 两种停法：`now`（默认）对每个匹配的会话发 `Cancel{Now}`；`drain` 发 `Cancel{Graceful}`，停在安全点（约定 10.6）：正在问的那句、正在跑的那批工具做完再停，没有时限。都不再开新的，都不是取消：放开以后同一个会话、同一次尝试接着做。发这一下的是派活那一轮（`runner.md` 5.1 的表）：它对每个在做的尝试问一次 `stop::active`。`stop::set`、`stop::clear` 做完按一下门铃，文件和库都写不进、只记在内存里的也按；`watch` 看出文件变了也按。理由：在跑的会话只有它拿着；停和放开走同一条路，重启以后不用补发。
- L-78 命令行的顺序：先写文件，再告诉 Gateway（2 秒没回就算了）。停成了打一行，带上怎么放开：`Stopped. To continue: openagent resume --all`；停一个范围 `Stopped team:sales. To continue: openagent resume team:sales`；带 `--drain` 的 `Stopping team:sales after its current steps. To continue: openagent resume team:sales`，停全部的那句没有范围名。有停不到的（回答里的 `left`），后面每样多打一行，例 `Not stopped: box is offline; the work there goes on until it is back.`、`Not stopped: mine cannot be stopped; what it already started goes on.`；没有的，一个字不多。控制台红条下面是同几行。理由：停下来的人第一件想知道的就是怎么放开，不用去翻帮助；第二件是有没有哪样还在动。它没答应时打印：`Saved. The background service (pid 4312) did not answer; it will stop when it next checks, or end that process yourself.`
- L-79 Gateway 里谁在看：命令到了立刻停；`stop::watch(core)` 每秒读一次文件（很小；不看修改时间，有的盘只精确到秒），内容变了才重新解析，和最近一条 `stop.*` 事件不一样就补记一条；开始尝试前、`budget::check`、`one_shot` 调模型前看；`runner` 扩展在执行前最后一遍看，命中就 `Deny`：`blocked: all work is stopped by the user | rule: stop all (stops.json) | to allow: openagent resume --all`；停的是一个范围，就写那个范围：`blocked: work in team:sales is stopped by the user | rule: stop team:sales (stops.json) | to allow: openagent resume team:sales`。停了以后你又说过话的那个聊天，`stop::active` 自己就答没停（L-83），问它的几处都不用知道这个例外；`runner` 扩展对 L-83 点名的三样另问 `stop::over`，照拦。
- L-160 **停得到什么、最多多久、停不到什么。** 一两秒内一定做到的是三样：不再开新的、不再问模型、不再开始往外做。手上的：

  | 在跑的 | 按下以后 | 最多多久 | 放开以后 |
  |---|---|---|---|
  | 对话、后台任务的会话 | 停这一轮；后台的关掉会话，不算失败（`runner.md` 5.1） | 1 到 2 秒；停不稳的 70 秒后强行清掉（R-84） | 接着原来那次做 |
  | 本机的命令，前台后台都算 | 中断信号，到时整组强杀（`box.md` E-84、E-105） | 2 秒；容器、环境文件里 5 秒 | 不会自己再起，告诉模型它停了 |
  | 会话自己的 MCP 服务、浏览器，隔离外会留后台的程序 | 跟着退（`connect.md` C-20、`base.md` B-265） | 2 秒；留后台的约 6 秒 | 用到再起，页面状态没了 |
  | Claude Code、Codex、说 ACP 的 | 中断信号，到时整组强杀；来得及交的结果、花费照收（`connect.md` C-63） | 10 秒；Windows 上当场收掉 | 接得回的接原来那场，接不回的带接手单 |
  | 另一台机器上的一步（ssh 的、你的设备） | 连着线的，发一条暂停过去（`connect.md` C-237） | 那边手上那批工具做完 | 同一个任务接着做 |
  | **断着线的那台机器** | **停不到**：那边照它自己的授权往下做，接上线第一件事就是发暂停 | 接上为止 | 同上 |
  | **写了 `cancel = false` 的执行器** | **只停得了本机这一头**（`connect.md` C-174） | 停不到 | 照 L-87，说不清的先查 |
  | 已经发出去的 | 收不回来，留着回执；能撤的另点撤销（L-74） | | 不重做 |

  - 加粗的两种进回答的 `left`：正停在 `Parked(Offline)` 的远程步骤，和在跑的尝试里执行器 `caps().cancel` 是假的。
  - 各系统只差两处：macOS 上自己脱离进程组的后台程序可能留下（`box.md` E-105）；Windows 没有中断信号，直接收掉。
  - 停着时到点的定时记跳过、不补；外面来的事件留着，放开再办（L-81、L-88）。
  - 理由：在哪台机器、哪个系统、什么程序，快慢不一样；笼统说“一两秒全停”，有一样没停就是骗你。
- L-80 `stop::set` 收 L-75 里任何一种范围（`auto.md` W-82 停用流程就传 `flow:<名>`），`stop::clear` 放开。范围写错：`bad_request`，列出 `all, team:, agent:, flow:, project:, run:`，文件不变；名字查不到照收（可能是还没建的）；放开一个没停过的，只说一句没停过。匹配：`Who`（`runs` 是自己到根）里任何一个对上就算停。`project` 是三样：编号、名字（问 `project::find`，第 4 批以前没有）、目录。**不往任务状态里写东西**：停是现算的，放开时不用一个个改回来。
- L-124 **盘满了也要停得住。** `stop::set` 写不进文件（不是抢不到锁，L-76），照样在 Gateway 的内存里停住，回答带 `saved: false` 和原因。`stop::active` 文件、内存两份都看；`watch` 每 60 秒试着补写，写进去就去掉内存那份。**放开时 `stops.json` 写进去才算放开**，写进去了再清内存那份；写不进，两份都不动，还停着，`resume` 打印 `Still stopped: could not write stops.json: no space left on device`（冒号后面照系统的原话），退出码 1，腾出空间再敲一次就好。命令行自己写失败了也照样告诉它，它答应了就打印 `Stopped in memory only: the disk is full, so a restart would start work again.`（别的原因换掉 `the disk is full`），退出码 1。它没开、没答，照 L-76 说 `Nothing was stopped: the disk is full. …`。直接对话只看文件，这时要你自己按 Ctrl-C。
- L-81 停着的时候照样能：提交任务（收下不动）、回答待办、看东西、给你发通知、去查不明的动作做成没有（8.3，只读）。定时到点的那一次记成 `skipped: stopped`，不攒着。渠道、共用的 MCP 服务、包的常驻服务都开着：它们只收发，不派活。发给群、发给别人的先留着，放开再发（`connect.md` C-88）。

**直接对话怎么办**

- L-82 对话主循环每秒读一次文件，有新的 `all`，或者 `project:<目录>` 盖得住这个对话的工作目录 → 当前这一轮照停法停（`now` 是 `Cancel{Now}`，`drain` 是 `Cancel{Graceful}`），打印 `Everything was stopped. Send a message to go on in this chat; background work stays stopped until "openagent resume --all".`；停的是目录，头一句换成 `Work in /w/acme was stopped.`，末尾的命令换成 `openagent resume project:/w/acme`。写成项目名字、编号的，要查库才知道是哪个目录，自己进程里的对话不开库，这两种管不到它。
  - **它起的后台命令也停。** `now`：这一轮停稳以后，把 `Env::jobs()` 里还在跑的各停一次（`JobOp::Stop`，`box.md` E-84），再打一行 `Also stopped: python3 upload.py; npm run dev.`。`drain`：不停，只列出来：`Still running in the background: python3 upload.py. Close this chat to stop it.`。每条写命令的前 80 个字，最多 5 条，多的写 `and 2 more`；没有后台命令就没有这一行。之后你再发消息，本机的活照干（L-83），停掉的不会自己再起。
  - **会话自己的 MCP 服务也退，浏览器一样**（第 2A 批起，P15-B44：第 1 批还没有连接池）：`now` 停稳以后照 `connect.md` C-20 退掉，标了 `share` 的共用那份不动；下次用到自己再起，照 C-11 在结果前面加 `[crm was restarted; anything it kept open is gone]`。`drain` 不退。
  - 接进 Gateway 的聊天由 `chat` 执行器做同样的事（`runner.md` R-120）：先停、把这一行写成会话里的一条 `Custom{owner: "session", kind: "stopped", {text}}`，看着它的终端、网页都画得出来，再关会话；`drain` 而后台命令还在跑的，会话先开着，等它们自己退了再关。
  - 理由：屏幕上说“全停了”，一个往外传文件的脚本还在跑，就是骗你。
- L-83 你在对话里再发消息，这个对话就接着干**本机**的活：问模型、读写文件、跑命令都照常；外部写入、开后台任务、叫子 agent 仍然拒绝，直到放开。总停以后才打开的对话，同样处理。
  - **接进 Gateway 的聊天一样**（网页、手机，第 4 批起 Gateway 开着时的终端）：是你本人的（没有 `peer:` 标签），你最后那句话比盖住它的那条停晚，就照平常派。早晚比的是 `noted` 里的 `said_ms`（L-157；停了以后新开的聊天，第一句就算）和那条停的 `at_ms`，重启以后答案一样。**只判在一处**：`stop::who` 给你本人的聊天带上 `said_ms`，别的任务、它叫出来的子 agent 都没有；`stop::active` 不数比它早的停。派活、开工的事务、`budget::check`、`one_shot` 照旧只问 `active`；要拦的那三样，`runner` 扩展和叫子 agent 的那道检查（`team.md` A-10）问 `stop::over`，哪三样和终端用同一个判断（`ext/breaker.rs` 的 `waits_for_resume`）。别人的聊天等放开。
  - 理由：屏幕上写着“发一句就能接着聊”；多半是出了事，正要用它来查。
- L-84 `openagent -p` 在总停期间不跑，退出码 4（暂停），文字 `Everything is stopped. Run "openagent resume --all" first.`。

**放开以后**（`stop clear`；谁能放开见约定第 7 节）

- L-85 顺序：先把新的 `stops.json` 写成临时文件（写不进就停在这里，待办、授权一样没动，L-124），再改待办（L-86），再收授权，最后把临时文件改名换上。断在中间就还停着，重来一遍无害。理由：盘满时如果先放开内存、文件里还停着，重启一次又全停了，你却以为早就放开了。Gateway 起不来时命令行直接改文件，记进 `cleared`；它下次起来，开第一个会话以前，`stop::catch_up(core)` 照每一条补记 `stop.set`（没记过的）和 `stop.cleared`，做一遍 L-86，再把 `cleared` 去掉。
- L-85a 本地的活自动接着做：会话从断的地方 `Resume{Continue}`；被打断的本地命令，模型自己看现状再定。
- L-86 要重新点头的：
  - 停以前批过、还没执行的外部动作：待办里 `answered` 的改成 `void`，重新建一条 `open`，标题前加 `(asked again after a stop)`。已经送进会话但没开始的：`now` 停的，内核落成 `Skipped`；`drain` 停的，内核还记着这次批准，所以 `runner` 扩展执行前那一遍要比时刻，批准早于最近一次盖住它的 `stop.set`（`stop::since(rd, &who)`）就 `Deny`：`blocked: send email to bob@example.com | rule: approved before you stopped everything | to allow: call it again and the user will be asked again`。
  - 长期授权：放开时一次问完，不是下次用到才问。`openagent resume --all` 列出这个范围里最近 7 天用过的授权，`Keep these 3 permissions? [Y/n]`；选否就调 `grants::revoke`。`--yes` 直接保留。手机上敲 `/resume`，两个按钮（`connect.md` C-80）。
- L-87 不明的外部动作：照 8.3 接着查；那一步照样接着跑，同一件事由 L-63 拦着，收工时还不明照 L-68。理由：和断电重启一样（`runner.md` R-87）；你停过一次，不该比断电还严。
- L-88 停期间错过的定时不补跑。

**为什么**

- 放文件不放库：对话不开库，Gateway 没开时也没人能写库，而“停”必须在最坏的时候也管用。
- 停完在对话里还能干活：多半是出了问题，要用它来查。授权在放开时一次问完：那时你在场。
- 连模型调用一起停：旧规格只拦有副作用的调用（`docs/04-spec/15-phase3.md:202-215`），花费不停。

**现有代码**：`Cancel`（`crates/agent-kernel/src/decide/cancel.rs`）照用；落盘写法照 `crates/agent-std/src/store/jsonl_blobs.rs:114-129`。对话读输入在 `crates/agent-cli/src/interactive.rs:133-145`，每秒看一眼的口子由 B 加。

**套用还是自己写**：约 350 行。

**怎么测**（`tests/ext_breaker_stop.rs`、`tests/stop_active.rs`、`tests/cmd_stop.rs`）：停上级团队，下级的停、别的照跑；已批没执行的重新问；两个进程同时写文件，两条都在。断电：写文件时断，旧文件完好；停了以后重启，没有会话开；盘满时 `stop_works_when_the_disk_is_full`；放开到一半断还停着；文件写坏了就全停，`resume --all` 一次就好。不误伤：只停甲团队时，直接对话不受影响；总停后在对话里照常读写文件、跑命令。

## 11 审计 {#ledger-11}

**做完是什么样**：能回答“上周谁批了往外发东西、发给谁、用的哪个账号”，但默认看不到正文和密钥。

**怎么做**

- L-89 不另建审计表，三处拼起来：`asks`（谁、从哪、什么时候、答了什么）、`actions`（做了什么、对谁、哪个连接的哪个账号、凭什么放行、回执）、`events`（停和放开、改上限、授权增删、共享）。这几张表的行不删。
- L-90 每件外部动作的 `allowed_by` 必须有值：`ask:<编号>`、`grant:<编号>`、`rule:<档>#<第几条>`、`rule:<档>#default`、`server:<连接>`（它自己会问你，我们没再问，`act.md` P-105），和 `act.md` P-46 同一个字。空的不许 `intend`：`rule: no approval or rule was recorded for it`，办法是 `call it again; if it repeats, run openagent doctor`。
- L-91 `by` 照约定第 7 节存成一段文字：`user:<从哪>`（`cli` `chat` `web` `telegram`；配对的人带编号，`user:telegram:222`）、`session:<编号>`、`trigger:<编号>`、`agent:<名字>`、`system`。没有另一列记“从哪”。
- L-92 `events` 的种类固定：`ask.opened answered applied void expired`、`action.intended done failed unknown absent undone`、`stop.set cleared`、`limit.changed`、`budget.warned short fixed freed`、`artifact.added shared deleted`。`body` 只放编号、种类、目标、数、摘要哈希。要给人、给规则看标题和回执号的，照编号现取：`approve::brief(rd, id)`、`action::brief(rd, id) -> Option<Brief>`（`Brief { title, class, target, receipt }`，只读）。
- L-93 `openagent ask log [--since 7d] [--run …] [--actions]`：一行一件，谁答的用 L-123 那个函数写（`--json` 里是原样的 `by`）。
  - 不带 `--actions`，只列三样：答过、到期的待办（对话里点的也算，L-94），停和放开，改上限。例 `12-22 14:02  you from telegram  approved  send email -> bob@example.com`。
  - 带上 `--actions`，批过的那行后面接着写办成了什么：连接、账号、回执，例 `…  gmail(work)  done 18f2a…`；再列没问就放行的外部动作，写明凭哪条授权、哪条规则。理由：没问就放行的一天可能几十条，混在一起就看不清自己点过哪些头。
  - 加 `--show` 才去会话日志里取当时的完整参数。
- L-94 直接对话里的批准不在库里：`ask log` 顺带扫最近的会话日志，把 `Resumed{Approval}` 也列出来，标 `chat`。
- L-95 注入环境变量的密钥：`attempts.plan` 里记用了哪几个引用名（R 写），`ask log --run` 一并列出。

**为什么**：再抄一份审计表，两份迟早对不上（OpenClaw 删掉过一张重复的任务账本：https://github.com/openclaw/openclaw/pull/159179 ）。不做防篡改的哈希链：能改这个库的人，也能重算链。

**现有代码**：批准的凭据在会话日志里现成（`docs/03-adr/0006-approval-model.md`）。**套用还是自己写**：约 150 行。

**怎么测**（`tests/approve_log.rs`）：批、否、到期、授权自动放行各一条；正文里的假密钥在输出和库文件里都搜不到。

## 12 交付物 {#ledger-12}

**做完是什么样**：每个文件有编号、版本和来历，能看上一版；验收过的和交到你手里的是同一份字节。

**怎么做**

- L-96 文件放 `artifacts/<任务>/<sha256>`，库里一行。边拷贝边算哈希，哈希就是拷出来的那份；先落盘改名（写法照一期内容块），再写库。拷完把源文件的路径再解一次链接，和给的真实路径不一样就不收：`i/o error: the path changed while reading`（理由：查过以后换成一个指到私钥的链接，拷的就是私钥）。同一个任务里几行内容一样的共用一份。断在中间只会多一个没人认的文件，`artifact::orphans(rd, dir)` 给 S 的清理用，满一天才删。
- L-97 版本：同一棵任务树、同一个名字，**和这个名字最新的一版比**：内容一样 → 返回那一行，`level` 取两次里高的，`external` 和 `credential` 分别取或（私人会话交了同样的内容，不能还标普通）；不一样 → 版本加一，和更早的某一版一样也加。旧版都留着。理由：价格 98、120、98 三天，和任何一版比就会退回第 1 版，你打开“最新的”看到的却是昨天的 120。
- L-98 `inputs` 自动记：这次尝试的材料包里有哪些交付物（R 开始尝试时把编号记进 `attempts.plan.artifacts`，`ArtifactCmd::Put` 按会话找到那次尝试自己取），加上模型在 `from` 里写的。
- L-99 谁能看：你全能看；会话能看自己这棵任务树的；别的任务要在 `shared_with` 里：`run:` `flow:` `agent:` `project:` `team:<名字>`（含下级团队，用 `agent::chain` 往上比）。怎么进去：`artifact share`（会话能共享自己看得到的，记一条 `artifact.shared`）；你提交任务时把编号写进输入，`task::create` 在同一个事务里替你共享给那个任务（`by` 是你的才这样，会话提的要它自己先看得到）；岗位交的，`put` 在写那一行的事务里加上它自己那个团队 `team:<名>`（`agent::chain` 的第一个，没有团队就不加，`team.md` A-50）。
- L-100 保留：任务结束那天起 `[retention] artifacts`（30 天）。你标了保留的、共享给还在用的对象的，不删。会话删自己任务树里的直接删，删别的任务的变成待办（约定第 7 节；分派那里看不出是谁的，由 `artifact` 的 `slow` 查了以后自己调 `approve::propose`；要在提交以后删文件，所以不走 `write`）。`artifact::sweep(core)` 由 `parts.rs` 的 `chores` 那一行起，答最早到期那份的时刻、最晚一小时后（`runner.md` R-219）；到期只删文件，行留着，状态 `deleted`：先提交行，再删文件（R-151），断在中间留下的由 `orphans` 收；还有别的行在用同一份文件，就先不删文件。取一个 `deleted` 的，回 `not_found`：`p3f… "report.docx" was cleaned up on 2027-01-21; the task record is still there`，日期取 `gone_ms`，就是文件真删掉的那天。回复里都带 `level`、`external`、`credential`（交付时的级别、外来标记和凭证标记）。理由：别的会话拿去用，标记跟着走；不带的话，把网页里的话存成文件再交一次就洗白了。
- L-101 `deliver` 工具：参数 `path`（必填）、`name`、`note`、`from`；路径经 `Env::resolve`；是目录 → `Error`：`report/ is a directory; deliver the files, or zip it first`。收下以后调 `verify::file_ok`（`verify.md` V-16a，看文件坏没坏），有毛病也照收，回话里多一行 `warning: …`；直接对话里再调 `verify::on_deliver`，它给的几句也接上。成功回 `delivered p3f… "report.docx" v2 (34 KB)`，并在会话日志里记一条 `Custom{owner:"deliver", kind:"delivered", {"id","name","path"}}`（`path` 是存档那份），`-p --result` 从这里收（`base.md` B-162）。经 `Control` 走，对话里也能用。大小不设上限，磁盘不够时原样报错。

```rust
// artifact/store.rs
async fn put(core: &Core, new: NewArtifact) -> Result<Artifact, ApiError>; // NewArtifact { run, path, attempt, name, from: File(PathBuf) | Bytes(Vec<u8>), kind, inputs }
fn get(rd: &Reader, viewer: &Viewer, id: &str) -> Result<Artifact, ApiError>; // 没权看 → denied，ways 给共享的命令
fn list(rd: &Reader, viewer: &Viewer, q: &ArtifactQuery) -> Result<Vec<Artifact>, ApiError>; // ArtifactQuery { run, project, agent, name }，都可以空
fn share(tx: &mut Tx, id: &str, to: &str, by: &By) -> Result<(), ApiError>;
fn sees(rd: &Reader, by: &By, id: &str) -> Result<bool, DbError>; // L-99：看不看得到；提交任务、分派也问它
fn on_ended(tx: &mut Tx, run: &RunId) -> Result<(), DbError>; // 定保留到哪天
enum Viewer { User, Session(String) }
async fn sweep(core: &Core) -> Result<Option<u64>, DbError>; // 返回下一次几点
fn orphans(rd: &Reader, dir: &Path) -> Result<Vec<PathBuf>, DbError>; // 没有 kept 的行认、又满一天的
pub const LOOKUPS: &[&str]; // 按任务找的几句，list、on_ended 只从它拿
```

`kind` 按扩展名认，认不出是 `application/octet-stream`。两个版本怎么比、怎么看归 V。

**为什么**：验收记下哈希，交付时核一下，就不会验的是甲、交的是乙。

**现有代码**：写法照 `crates/agent-std/src/store/jsonl_blobs.rs:114-129`；会话的内容块随会话走、有大小上限，不合并。**套用还是自己写**：约 300 行。

**怎么测**（`tests/artifact_store.rs`、`tests/tool_deliver.rs`）：同内容交两次只有一行；拷的时候源文件变了，哈希和拷出来的一致；别的任务来取得 `denied`，共享后取得到。断电：改名后写库前断，没有坏行。不误伤：子任务直接读父任务的交付物。

## 13 同样的调用反复做就刹住 {#ledger-13}

**做完是什么样**：模型拿同样的参数连着调同一个工具、**每次结果也一样**，第 3 次提醒，第 20 次拦下，拦了还来就停下这一轮；几样轮着来的，按圈数，次数一样。3 和 20 都是默认值，能改。直接对话里也有。结果在变就不算打转。

**怎么做**：`breaker` 扩展，默认装上。

- L-102 “同样”= 工具名相同，参数按键排序后逐字相同（只有说明用的 `description` 键不比），**结果也一字不差**（被这条规则拦下的算一样）。结果变了就从头数：查构建进度、等文件出来，每次输出不同，跑多少次都行。“连着”= 中间没有别的调用，也没有你发的新消息。失败的也算。例外：`bash` 的命令里自己带着 `sleep`、至少 5 秒的，是在等，不是打转，数到 `repeat` 的 6 倍（默认 120）才拦（提醒那句照说）。
- L-103 不另记账：每次调模型前，从 `HookCtx.view` 倒着数出“最后连着几次一样”；过闸时用这个数，加上同一批里排在它前面的一样的，再加一。每次都重数，所以同一个调用过几遍闸、进程重启过，都数不错。
- L-129 **几样轮着打转也算**：从最后一次调用往前数，一直数到你发的新消息、或一次“这之前没出现过的”（工具、参数、结果三样合起来算一种）为止。数到的次数除以里面有几种，去掉零头再加一，就是转了几圈；只有一种的照 L-102 数“连着”。第 3 圈提醒，第 20 圈拦，再转一圈就停，和下面三条同一套，话里换成 ``the same 2 calls (`grep`, `read`)``。圈里有一样是 L-107 不数的，整圈不数；有一样带 `sleep` 的（L-102），数到 6 倍。理由：读这个、查那个、再读这个，每次都一样，只看“连着”永远数不到 2。改了文件再跑测试不算：每次改的不一样，那一次就是没出现过的。
- L-104 数到 3（`[ext.breaker] remind`，写 `false` 就不提醒）：下一次调模型前加一句（`Injection{once: true}`，只进这一次）：``You have called `grep` with the same arguments 3 times in a row. Repeating it will not help. Try a different approach. If you are waiting for something, use a background command or the timer tool.`` 只在刚过 3 时说一次：这一批以前不到 3、以后到了 3 就说（一批并排几个，会从 2 跳到 5），句子里写实际次数。
- L-105 数到 20（`[ext.breaker] repeat`）：`Deny`，``blocked: `grep` with the same arguments, 20 times in a row | rule: repeated call ([ext.breaker]) | to allow: change the arguments, or add the tool to [ext.breaker] repeat_ok in config.toml``。
- L-106 拦了以后下一次（第 21 次）还是一样：调模型前那个钩子报错，这一轮停下（`Interrupted`）：`stopped: the model repeated the same call 21 times. Send a new message to continue.` 后台任务里算 `stuck`，照约定 5.5 换一次尝试。日志里这句话前面有运行时加的一截：`extension breaker: before_model failed: stopped: …`（`crates/agent-runtime/src/effects/prepare.rs:188`），不改它。运行器用 `agent_runtime::hook_error(文字) -> Option<(扩展名, 原文)>` 拆开再比，只认 `breaker` 说的这句和 `runner` 说的 `runner halt: …`：别的扩展写同样的字不算。
- L-107 天生要重复的不数：`process`、`task`、`agent`（查进度用），加上 `[ext.breaker] repeat_ok = ["ci__status"]`，能用 `*` 结尾。`[ext.breaker] repeat` 写一个数，就是第几次拦（`repeat = 50`），后一次停；写 `false` 整个关掉，提醒也没有。`remind` 只管第几次说那一句，不影响拦；写得比 `repeat` 大，等于没有提醒。

**为什么**：20 照 OpenClaw：“**20th identical call in a row:** OpenClaw blocks the call.”（https://docs.openclaw.ai/tools/loop-detection ）。L-106：只拒不停，每拒一次还要花一次钱。

**现有代码**：参数进来就是 `serde_json::Value`，全仓库不许开保留顺序（`Cargo.toml` 第 27 行的注释），键就是排好的。**套用还是自己写**：约 200 行。

**怎么测**（`crates/agent-std/tests/ext_breaker_repeat.rs`）：第 3 次照跑且下一次请求多一句、第 4 次没有；第 20 次被拒、第 21 次停；并排 3 个一样的算 3；重启后接着数。不误伤：同一条查进度的命令连跑 30 次、每次输出不同，不提醒；改代码和 `cargo test` 交替 30 轮不提醒；`process` 连查 50 次不提醒。

## 14 命令和表 {#ledger-14}

**命令**（每个对象照 `runner.md` 3.1 导出四个函数；枚举放在 `agent-client/src/cmd/<对象>.rs`，骨架卡照下面写）

带 `?` 的可以不给（`Option`），没写类型的是 `String`，`since_ms` 是 `u64`：

- **凭证单卡核阅**。沿用 `Get{id, review?: true}`（Look）和 `Answer{id, answer, review_id?}`。旧消息仍可读。普通 Get、列表和推送不发票。仅本人在可信终端或已验证的交互界面打开当前这一张时发随机短时核阅票，绑定身份、登录实例、待办、调用、请求代及安全视图。每个登录同时只留最近一张，关闭、换卡、超时、掉线或重启失效。核阅和执行票分别核销，核阅本身不批准。两种票都只驻内存，不写日志、缓存、导出、命令参数或 `requests`。禁止向模型、远程执行端或不具备本人鉴别的客户端发票。
  - 服务端对这种待办禁用 L-125 的默认选项，必须明确单条 `once/reject`。只接受经可信通道带当前核阅票的回答，原子消费并绑定命令 ID，重复提交只返回已处理状态。批量拆成多个普通单条仍拒，普通授权逻辑不变。命令行显示冻结的单条请求并从本人终端取得选择，未校验的脚本不代答。批 1 由 B34/L15 接单次确认，S14 后续复用。核阅票限制跨卡误用，不证明用户阅读内容，已失陷的可信客户端不在此保证内。
- `AskCmd`：`List{state?, run?, kind?, since_ms?}`、`Get{id, review?: bool}`、`Answer{id, answer: Answer, review_id?: String}`、`Log{since_ms?, run?, actions: bool, show: bool}`（L-93，只读；命令行不许自己开库）。`Get` 的回复带 `form`（L-125）
- `StopCmd`：`Set{scope, mode: StopMode, why?}`、`Clear{scope, drop_grants: Vec<String>}`、`List`；这里的 `StopMode` 是 `now`、`drain`，写在 `cmd/stop.rs`，不是 `agent-flow` 那个
- `ActionCmd`：`List{run?, state?, since_ms?}`、`Resolve{id?, run?, how: How}`，`How` 是 `yes no leave undo`
- `ArtifactCmd`：`List{run?, project?, agent?, name?}`、`Get{id}`、`Put{path, name?, note?, from: Vec<String>, session}`（`deliver` 工具走它；`path` 由分派照那个会话看得到的解析成真实路径（`runner.md` R-213），Gateway 自己拷；任务从 `session` 找：网页、手机的聊天就是它那个 `kind = "chat"` 的任务；终端里的直接对话没有任务，`run`、`root` 都写 `chat-<会话编号>`，不为它建任务：建了，调度会去开会话）、`Diff{a, b}`、`Share{id, to}`、`Keep{id}`、`Delete{id}`
- `CostCmd`：`Get{by: CostBy, run?, since_ms?}`、`Limits{account?, set?: LimitSet}`，`CostBy` 是 `step agent model what day`

命令行：`ask list | show <编号> | answer <编号> [<选项>] [--set k=v …] [--note …] | log`、`approve <编号…> [--for <L-44 的选项>]`（`command` 的就是点 `do`）、`reject <编号…> [--note]`、`action list | resolve <编号> yes|no|leave|undo`（在 `cmd/ask.rs`）；`stop [范围] [--drain]`、`resume <范围>|--all [--yes]`（在 `cmd/stop.rs`）；`cost [任务] [--by …] [--since 90d] [--watch]`、`cost limit <账户> [--usd 10] [--tokens 200000] [--steps 50] [--day]`，至少写一样，`none` 是不限；`--steps` 用在不带 `--day` 的岗位、团队、角色、项目上当场报错：`steps can only be limited per day here; add --day`（在 `cmd/cost.rs`）；`artifact list [--run …] [--project …] [--agent …] | get <编号> [--to <路径>] | diff <编号> <编号> | share <编号> <给谁> | keep <编号> | delete <编号>`（在 `cmd/artifact.rs`）。`approve` 不带编号：只有一条就批那条，多于一条列出来让你选。

- L-125 `ask answer` 的 `--set`：要填几个值的待办，`Ask Get` 的回答里带 `form`（`human` 步骤是它的 `out`，外部服务的问题是它要的格式）。照它把字变成数、是非、枚举、文字，合成一份 `value`，只有一个函数：`pub fn fill(form: &Json, pairs: &[(String, String)]) -> Result<Json, String>`，在 `agent-runner/src/approve/cmd.rs`；命令行的 `cmd/ask.rs`、手机上回一行的（`connect.md` C-116）都只切 `=`，再调它。没写选项就用第一个。填错当场说、不发命令、退出码不是 0：先逐个看写了的，`amount must be a number`、`color must be one of red, blue`、`no field named amuont; fields: amount, note`；再看必填的少了哪个，`still needed: note`。理由：不用手写 JSON。

**表**（约定 6.2 里标 L 的，全文在这里；没有 `stops` 表）。没写 `NOT NULL` 的可以空。

```sql
CREATE TABLE accounts (              -- period：total 总数，day 某一天，model 是 x@day 那种样板行
  id TEXT PRIMARY KEY, period TEXT NOT NULL CHECK (period IN ('total','day','model')),
  limit_micros INTEGER, limit_tokens INTEGER, limit_steps INTEGER, limit_ms INTEGER, limit_retries INTEGER,
  spent_micros INTEGER NOT NULL DEFAULT 0, spent_tokens INTEGER NOT NULL DEFAULT 0, spent_steps INTEGER NOT NULL DEFAULT 0,
  reserve_micros INTEGER NOT NULL DEFAULT 0,
  noted TEXT NOT NULL DEFAULT '{}') STRICT;                              -- 每样提醒过的上限；`base` 见 L-155，`share` 见 L-29，`review` 见 L-15，`said`、`alone` 见 L-157
CREATE TABLE holds (
  session TEXT PRIMARY KEY, run TEXT NOT NULL, path TEXT NOT NULL, attempt INTEGER NOT NULL, micros INTEGER NOT NULL,
  upto_micros INTEGER,                 -- 这一片花到哪儿为止（绝对值）；空 = 不管钱
  tokens INTEGER NOT NULL DEFAULT 0,   -- 下一次调用估多少 token，L-156
  accounts TEXT NOT NULL, what TEXT NOT NULL, at_ms INTEGER NOT NULL) STRICT;
CREATE TABLE ledger (                -- known 0 = 估的；as_of = 价格是哪天的，厂商自己报的写 reported
  session TEXT NOT NULL, seq INTEGER NOT NULL, run TEXT NOT NULL, path TEXT, attempt INTEGER, accounts TEXT NOT NULL,
  what TEXT NOT NULL, model TEXT, input INTEGER NOT NULL, output INTEGER NOT NULL, cache_read INTEGER NOT NULL,
  cache_write INTEGER NOT NULL, micros INTEGER NOT NULL, known INTEGER NOT NULL CHECK (known IN (0,1)), as_of TEXT,
  at_ms INTEGER NOT NULL, PRIMARY KEY (session, seq)) STRICT;
CREATE INDEX ledger_run ON ledger (run);
CREATE INDEX ledger_at ON ledger (at_ms);
CREATE TABLE asks (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('approve','question','budget','secret','review','command','server')),
  key TEXT NOT NULL, run TEXT, path TEXT, session TEXT, of_seq INTEGER, call TEXT, title TEXT NOT NULL, body TEXT NOT NULL,
  options TEXT NOT NULL, digest TEXT, state TEXT NOT NULL CHECK (state IN ('open','answered','applied','void','expired')),
  answer TEXT, by TEXT, created_ms INTEGER NOT NULL, answered_ms INTEGER, due_ms INTEGER, remind_ms INTEGER,
  on_due TEXT NOT NULL) STRICT;                                          -- command 的整条命令在 body.cmd
CREATE UNIQUE INDEX asks_key ON asks (key) WHERE state IN ('open','answered');
CREATE INDEX asks_run ON asks (run, state);
CREATE INDEX asks_due ON asks (due_ms) WHERE state = 'open';
CREATE TABLE actions (               -- next_ms 空 = 不再查
  id TEXT PRIMARY KEY, biz_key TEXT NOT NULL UNIQUE, run TEXT NOT NULL, path TEXT NOT NULL, session TEXT NOT NULL, call TEXT NOT NULL,
  conn TEXT, account TEXT, tool TEXT NOT NULL, class TEXT NOT NULL, target TEXT NOT NULL, title TEXT NOT NULL, digest TEXT NOT NULL,
  n INTEGER NOT NULL, state TEXT NOT NULL CHECK (state IN ('intended','done','failed','unknown','absent','undone')),
  tries INTEGER NOT NULL, claimed_by TEXT, allowed_by TEXT NOT NULL, lookup TEXT NOT NULL, looks INTEGER NOT NULL DEFAULT 0,
  next_ms INTEGER, receipt TEXT, undo TEXT, undo_of TEXT, created_ms INTEGER NOT NULL, updated_ms INTEGER NOT NULL, skew_ms INTEGER NOT NULL DEFAULT 0, resent INTEGER NOT NULL DEFAULT 0 /* 这个编号发过不止一次，L-62 */,
  touches TEXT /* {of: [动到的几件，等回执才有编号的照原样留着 {{receipt.id}}], from, to: 几点做到几点}，to 空 = 还没有准信 */) STRICT;
CREATE INDEX actions_call ON actions (session, call);
CREATE INDEX actions_step ON actions (run, path);
CREATE INDEX actions_next ON actions (next_ms) WHERE next_ms IS NOT NULL;
CREATE TABLE artifacts (
  id TEXT PRIMARY KEY, run TEXT NOT NULL, root TEXT NOT NULL, path TEXT, attempt INTEGER, name TEXT NOT NULL, kind TEXT NOT NULL,
  sha256 TEXT NOT NULL, size INTEGER NOT NULL, version INTEGER NOT NULL, inputs TEXT NOT NULL, shared_with TEXT NOT NULL,
  level TEXT NOT NULL, external INTEGER NOT NULL, credential INTEGER CHECK (credential IN (0, 1)),
  keep_until_ms INTEGER, gone_ms INTEGER, state TEXT NOT NULL CHECK (state IN ('kept','deleted')), at_ms INTEGER NOT NULL,
  UNIQUE (root, name, version)) STRICT;
CREATE INDEX artifacts_run ON artifacts (run);
```

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 每任务 5 美元 | 没人看着时烧钱 | 贵的长任务会停一次 | 开，只管没人在等的 | 待办点“再加一份”；提交时写上限；`task_usd = "none"` | `attended_task_over_limit_keeps_running` |
| 每天 20 美元 | 很多小任务加起来烧钱 | 忙的一天 | 开，只管没人看着的 | 待办加额度；改 `day_usd`；过零点自动接着做 | `chat_work_does_not_eat_daily_limit`、`phone_chat_counts_today_but_has_no_task_limit` |
| 步数 5000、72 小时、重试 200、每天步数 20000 | 免费模型停不下来 | 特别大的批量任务 | 同上 | 待办点“再加一份”；改 `[budget]` 的键 | `three_hundred_item_map_finishes_under_defaults` |
| 审查留 15% | 没钱复核 | 最后一点钱普通步骤用不了 | 只有带模型复核的任务才留 | `review_share = 0`；加额度 | `no_review_no_reserve` |
| 严格价格 | 没写价格、没有输出上限的请求 | 没填价格的本地模型 | 关 | 填价格、填 `max_output`；`unknown_price = "estimate"` | `unpriced_local_model_works_by_default` |
| 你走开以后，聊天又花满一份停下来问（L-157） | 一句“改到过为止”烧一夜 | 存心让聊天通宵干 | 开，只管没人看着的 | 点 `add` 或 `unlimited`；说一句话；交成任务另写上限；`task_usd = "none"` | `closing_the_window_does_not_cap_your_chat`、`your_chat_is_told_in_its_own_words` |
| token 先占住（L-156） | 几个会话一起越过 token 上限 | 上限定得小、又想几步一起跑 | 只在写了 token 上限时 | 上限写大；不写 | `small_token_limit_still_starts` |
| 估价超线先问 | 一开就是几十个 agent | 大任务多点一下 | 关 | 点“开始”；不设 `ask_over_usd` | `large_estimate_starts_without_line` |
| 会话不能替你点头（约定第 7 节） | agent 自己批自己 | 想让一个 agent 代你批 | 开 | 用授权（`allow`）事先放开这一类；中间那一档它提一条 `command` 待办，你点一下 | `session_can_do_everything_else` |
| 外部服务问的只有你能答（L-122） | 模型、授权替你点了头 | 半夜的那一件要等你 | 只有会反过来问的服务 | 你点一下；写 `asks = "server"`，省掉我们自己那一遍 | `agent_step_is_queued_and_goes_on`、`chat_answer_within_ten_minutes_continues` |
| 7 天没人答就放弃那一步（L-50） | 没人看管的会话永远挂着 | 休长假 | 开 | `[run] hold_days` 改大；`task retry` 接着做，东西都在 | `approved_on_day_three_still_runs` |
| 做过的外部动作不重做，只管 `final` 级和写了 `makes` 的 `change`（L-62） | 重试发两遍 | 真要再发一封 | 开 | 内容不同就问你一句；同一会话里连发两封不管 | `two_mails_same_person_same_session`、`second_try_labels_mail_again_no_ask` |
| 不明的动作不自动重发 | 重复下单 | 其实没发出去的要多等 | 开 | 查实没做就能重试；你答 `no` | `other_tools_run_while_checking` |
| 后台外部写入先关着 | 没验完就外发 | 开发期间的后台外发 | 只在开发版本里有 | 从对话里做；L21 合并后没有这条 | `background_send_works_after_l21` |
| 过了时限不能撤（L-71） | 对方已经不收的撤销 | 你想晚一点撤 | 连接文件写了 `within_hours` 才有 | 去对方那里撤；以后的想放宽，改连接文件里的数 | `undo_inside_the_window_works` |
| 总停 | 你喊停以后还在动 | 停了忘记放开 | 关，你按了才有 | `openagent resume --all`；手机上敲 `/resume` | `chat_can_edit_files_during_stop` |
| 放开时确认长期授权 | 出事的授权接着用 | 多一次确认 | 只在放开总停时 | 回车就是全部保留；`--yes` | `resume_yes_keeps_all_grants` |
| 别的任务的交付物要共享 | 看到不该看的 | 想接着用上周的报告 | 开 | 提交时写编号；`artifact share` | `child_reads_parent_artifact` |
| 同样的调用第 20 次拦；几样轮着的第 20 圈拦（L-129） | 死循环 | 用命令行死等 | 开 | 换参数；`repeat_ok`；发一条消息；`repeat` 写大一点或 `false`；嫌提醒早，`remind` 写大一点 | `edit_and_test_thirty_rounds`、`cycle_with_a_status_call_is_waiting` |

## 要别人提供

骨架卡先放：第 14 节的表和五个 `XxxCmd`；本文的全部类型和空函数（四个 `LOOKUPS` 先放空表；文件晚一批才建的，跟着那一批）；`cmd/{ask,stop,cost,artifact}.rs` 的入口；`approve/server.rs` 的空壳进第 2B 批（`answer` 回 `None`）。第 1 批里别人的空函数这样答，本文的测试都另注入假的：`agent::chain` 回空，`connect::preview` 回 `Ok(None)`，`connect::lookup` 当 `None` 型，`connect::receipt` 只填 `at_ms`，`labels::of` 回 `normal`，`channel::name` 回 `None`。`stop::who` 的空函数答 `Ok`：`runs` 里只有这个任务自己，别的都空；`stop::{active, over, since}` 答没停：第 1 批好几张卡只换掉后三个，前一个答 `not built yet`，换了也走不到。`approve::by_text` 也用 `seam!`、`via!` 包好：P15-R09 的测试第 1 批就要换它。

| 归谁 | 要什么 |
|---|---|
| F | `budget::slice`（L-8 的算式）；`action::step`；`patch` 能加 `tool` 步骤、能给已有步骤的代加一；因预算等着的步骤不影响别的步骤 |
| R | `parts.rs` 的 `sweeps` 有 `budget::sweep`（每分钟），`chores` 有 `budget::reconcile`（每小时，开机 R-85 ④ 另调一次）、`artifact::sweep`；尝试、任务结束时的几个调用（R-19，含 `approve::on_ended`）；`task::finish`；约定第 7 节中间那一档改调 `approve::propose`（R-23），调高还是调低问 `budget::raises`；开机调 `carry_out`（L-115）；消息走 R-101；断开满 60 秒时调 `unattend`，你那个聊天改调 `alone`，你说了话调 `heard`（L-157）；先用 `hook_error` 拆开，`breaker` 说的 `stopped: the model repeated the same call…` 算 `stuck`（L-106）；`--review`，换图、改图时调 `ask_first`（L-36、L-120）；直接跑工具的步骤停下等回答、答了再发一遍（L-122）；L-52 的接线；钱紧时的接线（R-147）；`attempts.plan` 记密钥引用名；放开总停后先补 L-86 再开工 |
| B | `agent_runtime::hook_error`；对话主循环每秒看一次总停；`price` 可以不写，能分清“免费”和“没写”；遮着输入密钥；`-p` 启动前看总停 |
| M | `price` 可省的解析；`usage::basis`（L-26）；`[roles] small`；流中途断掉时也报输入用量；`ask_user` 用 `approve::ask` |
| P | `actions::{describe(act, env, call), recorded, picked}`；停下前那条 `Custom` 带类别、目标、摘要、规则、可选范围；`grants::{add, check, revoke}` 带编号、查得到最近用过哪些；执行前比对对象版本 |
| C | `connect::{lookup, preview, receipt, undo}`，`Undo` 带 `within_hours`；`connect::saves_errors(core, conn, tool) -> bool`（L-62）；`mcp/asks.rs`：`Wire` 的 `answer` `later`，`choices(want: &Want)`（L-122、L-126）；`channel::name(rd, by) -> Option<String>`，配对的人叫什么，你本人回 `None`（L-123）；连接声明能不能按编号查、收不收幂等键、`undo`、单价；明确拒绝 → `Error`，超时、断开、5xx → `Unknown`；`channel::tell` |
| W | `wait::{open, arrive}`，到期由它的 `sweep` 关；`answer` 那种等待认 `server` 待办；`flow try --real` 调 `budget::outside`（L-121）；一条规则最快 1 分钟触发一次，可改；总停期间错过的不补 |
| A、N | `agent::{on_answer, chain}`，A 自己建的问题，键以 `agent:` 开头；`agent` 工具：Gateway 里不 `add_usage`，对话里要；`--max-cost` 的对话开后台子 agent 时把剩余额度写成子任务上限 |
| V | 验收在图里能看出“要模型来审”；调模型走 `budget::one_shot` |
| S | 清理时调 `artifact::orphans`；网页上待办、总停、花费三个入口 |
| D | 改旧规格：1.1、7、10 节点到的几处 |

## 要改约定

没有。

## 拿不准

- `n` 里的 8000、30000 是按常识定的。跑一周真任务后按 `ledger` 调。
- L-21 按 8000 个输出补记。中断时已经吐出的输出收不收费，各家不同，没查到统一说法；跑一周真任务，拿账单对一次再调。
- 厂商事后退的钱不进账：说不出退的是哪一次调用。`cost` 会比账单高一点。
- `Search` 型接口 15 分钟还搜不到就当没做，个别服务可能更慢。接 Gmail、日历时要实测，慢的标 `None`。
- L-52 批下来时原来的会话往往已经结束，内容要自己完整。效果要试用后看。

## 卡片草稿

`tests` 里没写目录的都在 `crates/agent-runner/tests/`。

```json
[
{"id":"P15-L01","title":"重复调用刹车","stage":"1","tier":"normal","size":"M","owns":["crates/agent-std/src/ext/breaker.rs"],"tests":["crates/agent-std/tests/ext_breaker_repeat.rs"],"after":["P15-B04"],"covers":["LOOP-09"],"what":"L-102 到 L-107、L-129"},
{"id":"P15-L02","title":"总停文件","stage":"1","tier":"strong","size":"M","owns":[],"edits":["crates/agent-std/src/ext/breaker.rs","crates/agent-std/src/save/state.rs"],"tests":["crates/agent-std/tests/ext_breaker_stop.rs"],"after":["P15-P02"],"covers":["BUD-05"],"what":"L-75、L-76；L-82 到 L-84 只出 read_stops、edit_stops、reset_stops 和扩展里的拦截，对话那半归 P15-B33；L-83 那三样的判断 `breaker::waits_for_resume`"},
{"id":"P15-L03","title":"账户、默认上限、价格","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/budget/accounts.rs","crates/agent-runner/src/budget/price.rs"],"tests":["budget_accounts.rs"],"after":["P15-R01"],"covers":["BUD-01","BUD-03","BUD-07"],"what":"L-1 到 L-5a、L-112、L-25 到 L-29、L-155、one_call"},
{"id":"P15-L04","title":"预留、续片、退回","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/budget/hold.rs"],"tests":["budget_hold.rs","crash_budget.rs"],"after":["P15-F14","P15-L03","P15-M01"],"covers":["BUD-01","BUD-03","BUD-07"],"what":"L-6 到 L-15、L-118；L-156、L-157 里停下那一眼、L-158 里 `hold` 那半"},
{"id":"P15-L05","title":"同一个记账点","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/budget/spend.rs"],"tests":["budget_spend.rs"],"after":["P15-L04","P15-B07","P15-M01"],"covers":["BUD-02","BUD-03"],"what":"L-18 到 L-24、L-121，L-26 里厂商报了实际花费的那句，第 3 节五条红测试；L-156 里记账那半"},
{"id":"P15-L06","title":"对账、提醒、到顶","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/budget/sweep.rs"],"edits":["crates/agent-runner/src/budget/spend.rs"],"tests":["budget_sweep.rs","budget_limits.rs"],"after":["P15-F25","P15-L05","P15-L07"],"covers":["BUD-01","BUD-07"],"what":"L-16、L-17、L-30 到 L-33；L-157"},
{"id":"P15-L07","title":"待办","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/approve/store.rs","crates/agent-runner/src/approve/cmd.rs"],"tests":["approve_store.rs"],"after":["P15-P07","P15-R01","P15-R46","P15-W01"],"covers":["ACT-10","ACT-12"],"what":"L-41 到 L-43、L-48、L-109、L-111 里作废待办那句、L-113、L-116、L-119、L-123、L-128"},
{"id":"P15-L25","title":"点头以后：授权、改判、不重复问","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/approve/grant.rs"],"edits":["crates/agent-runner/src/approve/store.rs","crates/agent-runner/src/approve/cmd.rs"],"tests":["approve_grant.rs"],"after":["P15-L07","P15-P04"],"covers":["ACT-10"],"what":"L-44 到 L-47，L-148"},
{"id":"P15-L08","title":"会话批准一去一回、命令变成待办","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/approve/session.rs","crates/agent-runner/src/approve/propose.rs"],"edits":["crates/agent-runner/src/approve/store.rs","crates/agent-runner/src/approve/cmd.rs"],"tests":["approve_session.rs","approve_propose.rs","crash_ask.rs"],"after":["P15-L04","P15-L07","P15-L25","P15-P07","P15-R06"],"covers":["ACT-10"],"what":"7.2 节、L-47、L-48 里谁要的那一行、L-51、L-110；命令变成待办 L-114、L-115；L-45 里的 `body.once`"},
{"id":"P15-L09","title":"到期和再提醒","stage":"1","tier":"light","size":"M","owns":["crates/agent-runner/src/approve/sweep.rs"],"tests":["approve_sweep.rs"],"after":["P15-L07","P15-W21","P15-L25","P15-L08"],"covers":["ACT-10"],"what":"L-50、L-127（`shift`、`clock`）"},
{"id":"P15-L10","title":"外部动作账本","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/action/store.rs","crates/agent-runner/src/action/gate.rs","crates/agent-runner/src/action/cmd.rs"],"tests":["action_store.rs","crash_action.rs"],"after":["P15-F14","P15-P02","P15-R01","P15-R03"],"covers":["ACT-04","ACT-12"],"what":"L-55、L-57 到 L-64、of_step、L-74、L-90、L-108、L-111；L-154 里的 `action::since`"},
{"id":"P15-L11","title":"不明的动作去查","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/action/lookup.rs"],"edits":["crates/agent-runner/src/action/cmd.rs","crates/agent-runner/src/parts.rs"],"tests":["action_lookup.rs"],"after":["P15-A18","P15-L07","P15-L10"],"covers":["ACT-04"],"what":"L-65 到 L-69；L-62 里换新号那一种"},
{"id":"P15-L12","title":"Gateway 里的总停和放开","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/stop/active.rs","crates/agent-runner/src/stop/cmd.rs"],"tests":["stop_active.rs"],"after":["P15-L02","P15-L07"],"covers":["BUD-05"],"what":"L-77 到 L-81、L-85 到 L-88、L-124，L-83 里 `who` 的 `said_ms` 和 `over`"},
{"id":"P15-L13","title":"交付物","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/artifact/store.rs"],"tests":["artifact_store.rs"],"after":["P15-R01","P15-R47"],"covers":["ART-01"],"what":"L-96 到 L-100，ArtifactCmd"},
{"id":"P15-L14","title":"deliver 工具","stage":"1","tier":"light","size":"S","owns":["crates/agent-runner/src/tools/deliver.rs"],"edits":["crates/agent-runner/src/artifact/store.rs"],"tests":["tool_deliver.rs"],"after":["P15-L13","P15-V18","P15-R06"],"covers":["ART-01"],"what":"L-101"},
{"id":"P15-L15","title":"ask、approve、action 命令和审计","stage":"1","tier":"normal","size":"M","owns":["crates/agent-cli/src/cmd/ask.rs","crates/agent-runner/src/approve/log.rs"],"edits":["crates/agent-runner/src/approve/cmd.rs"],"tests":["crates/agent-cli/tests/cmd_ask.rs","approve_log.rs"],"after":["P15-B36","P15-L07","P15-L10"],"covers":["ACT-04","ACT-10","ACT-12"],"what":"第 14 节命令行、L-54、L-89 到 L-95、L-125"},
{"id":"P15-L16","title":"stop、resume 命令","stage":"1","tier":"normal","size":"S","owns":["crates/agent-cli/src/cmd/stop.rs"],"tests":["crates/agent-cli/tests/cmd_stop.rs"],"after":["P15-L02","P15-P04"],"covers":["BUD-05"],"what":"L-78、L-86 的确认、L-124 的命令行那半"},
{"id":"P15-L17","title":"花费汇总和 cost 命令","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/budget/report.rs","crates/agent-cli/src/cmd/cost.rs"],"tests":["cost_report.rs","crates/agent-cli/tests/cmd_cost.rs"],"after":["P15-B53","P15-L03","P15-L04"],"covers":["BUD-02","BUD-10"],"what":"L-37、L-130、L-131，CostCmd"},
{"id":"P15-L18","title":"开工前估价","stage":"2B","tier":"normal","size":"M","owns":["crates/agent-runner/src/budget/estimate.rs"],"edits":["crates/agent-runner/src/budget/hold.rs","crates/agent-runner/src/budget/sweep.rs","crates/agent-runner/src/budget/spend.rs"],"tests":["budget_estimate.rs"],"after":["P15-M08"],"covers":["BUD-10"],"what":"L-34 到 L-36、L-120，L-9 里等你点的那种 Wait；L-30 里花得比估的多、说一声（`budget::mark`）"},
{"id":"P15-L19","title":"先排队后办","stage":"2B","tier":"strong","size":"M","owns":["crates/agent-runner/src/approve/later.rs"],"edits":["crates/agent-runner/src/approve/session.rs","crates/agent-runner/src/approve/store.rs","crates/agent-runner/src/drive/worker.rs"],"tests":["approve_later.rs"],"after":["P15-F15","P15-F17","P15-L08","P15-L10"],"covers":["ACT-10"],"what":"L-49、L-52、L-53、L-117"},
{"id":"P15-L24","title":"服务器的问题在后台怎么等","stage":"2B","tier":"strong","size":"M","owns":["crates/agent-runner/src/approve/server.rs"],"edits":["crates/agent-runner/src/connect/action.rs","crates/agent-runner/src/approve/sweep.rs","crates/agent-runner/src/parts.rs"],"tests":["ask_server.rs"],"after":["P15-L19","P15-C30","P15-R18","P15-R30"],"covers":["ACT-10"],"what":"7.5 节 L-122、L-126；在 `connect::wire` 里接上"},
{"id":"P15-L20","title":"撤销和补偿","stage":"3","tier":"normal","size":"M","owns":["crates/agent-runner/src/action/undo.rs"],"edits":["crates/agent-runner/src/action/store.rs","crates/agent-runner/src/action/cmd.rs","crates/agent-runner/src/parts.rs"],"tests":["action_undo.rs"],"after":["P15-C08","P15-L11","P15-R08"],"covers":["ACT-05"],"what":"L-70 到 L-73"},
{"id":"P15-L21","title":"放开无人看管的外部写入","stage":"3","tier":"strong","size":"S","owns":[],"edits":["crates/agent-runner/src/action/gate.rs","crates/agent-runner/tests/action_store.rs","crates/agent-runner/tests/ext.rs","tests/scenarios/tests/ledger_scenes.rs","docs/04-spec/19-ledger.md"],"tests":["unattended_writes.rs"],"after":["P15-L06","P15-L11","P15-L12","P15-W07","P15-W09"],"covers":["ACT-10"],"what":"L-56 的五份证据，然后改常量"},
{"id":"P15-L22","title":"钱紧时怎么取舍","stage":"4","tier":"normal","size":"S","owns":["crates/agent-runner/src/budget/thrift.rs"],"edits":["crates/agent-runner/src/budget/sweep.rs"],"tests":["budget_thrift.rs"],"after":["P15-L06"],"covers":["BUD-08"],"what":"L-38 的表和到顶那一行、L-39 的句子；别的接线归 P15-R35"},
{"id":"P15-L23","title":"artifact 命令","stage":"1","tier":"light","size":"S","owns":["crates/agent-cli/src/cmd/artifact.rs"],"tests":["crates/agent-cli/tests/cmd_artifact.rs"],"after":[],"covers":["ART-01"],"what":"第 14 节 artifact 命令行"}
]
```
