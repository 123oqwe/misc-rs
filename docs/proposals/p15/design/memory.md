# 记忆、项目、历史、从结果里学（memory，字母 N）

引用代码以 `908cd14` 为准。没标网址的数字是我们定的，评测后再调。

## 0 一句话 {#memory-0}

你说过的、验证过的东西，换个对话还在；网上看来的先当候选、用到时标来源；第二天说“继续”只补变化的部分；你说忘掉就真的抹掉。记忆全在 `runner.db` 里，一张记忆表加一张连线表；历史对话的索引另放一个坏了能重建的文件。不引新库。

## 条目对照

| 条目 | 哪几节 | 卡 |
|---|---|---|
| MSG-05 | 1.3、2.2、7.1 | N02、N12 |
| MEM-01 | 1.3、7.1 | N02、N12 |
| MEM-02 | 1.1、1.2、1.4 | N02、N27 |
| MEM-03 | 2.1、2.2、2.3、2.4、2.5 | N03、N06、N17、N24 |
| MEM-04 | 4.1、4.2、4.3 | N04、N16 |
| MEM-05 | 5、7.5 | N07、N08、N22、N28 |
| MEM-06 | 6.1、6.2、6.3 | N09、N10、N22、N25 |
| MEM-07 | 3.1、3.3 | N05、N06、N23、N24 |
| MEM-08 | 7.2、7.3、7.4 | N14、N15、N22、N28 |
| MEM-09 | 3.2 | N11 |
| MEM-10 | 8.1、8.2、8.3 | N18、N19、N20、N21 |
| MEM-11 | 4.4 | 不单开卡 |

## 1 存什么 {#memory-1}

**做完是什么样**：一条记忆说得清是谁说的、什么时候、凭什么、对谁有效；项目里的决定、证据、交付物能顺着连线走到。想多记一种东西（人、欠谁一个答复），写几行配置就行。

**怎么做**

### 1.1 建表 {#memory-1-1}

`runner.db` 里的，随 0.5.0 进 `v5.sql`：

```sql
CREATE TABLE projects (
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, root TEXT UNIQUE, spec TEXT NOT NULL, version INTEGER NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('active','closed')), by TEXT NOT NULL, at_ms INTEGER NOT NULL) STRICT;
CREATE TABLE memories (
  n INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, scope TEXT NOT NULL,       -- user | project:a… | agent:名 | team:名
  kind TEXT NOT NULL,                       -- 自带十种，或者登记的 <名>:<种类>；写入前由 gate::check 照名单查，这里不写 CHECK（N-88）
  key TEXT NOT NULL, body TEXT NOT NULL, extra TEXT NOT NULL,    -- extra 见 1.3
  basis TEXT NOT NULL CHECK (basis IN ('said','verified','observed','inferred')),
  state TEXT NOT NULL CHECK (state IN ('live','candidate','old','retired')),
  external INTEGER NOT NULL, credential INTEGER CHECK (credential IN (0, 1)), sens TEXT NOT NULL, from_ms INTEGER, until_ms INTEGER, by TEXT NOT NULL, at_ms INTEGER NOT NULL) STRICT;
CREATE UNIQUE INDEX memories_key ON memories (scope, kind, key) WHERE state = 'live';
CREATE INDEX memories_wait ON memories (at_ms) WHERE state = 'candidate';
CREATE INDEX memories_until ON memories (until_ms) WHERE kind = 'rule' AND state = 'live' AND until_ms IS NOT NULL;
CREATE TABLE memory_links ("from" TEXT NOT NULL, rel TEXT NOT NULL, "to" TEXT NOT NULL, mark TEXT, PRIMARY KEY ("from", rel, "to")) STRICT, WITHOUT ROWID;
CREATE INDEX memory_links_to ON memory_links ("to", rel);
CREATE TABLE memory_uses (memory TEXT NOT NULL, session TEXT NOT NULL, seq INTEGER NOT NULL, how TEXT NOT NULL, PRIMARY KEY (memory, session, seq)) STRICT;
CREATE INDEX memory_uses_in ON memory_uses (session, memory);
CREATE TABLE noted (id TEXT PRIMARY KEY, scope TEXT NOT NULL, body TEXT NOT NULL, rest TEXT NOT NULL, source TEXT NOT NULL, at_ms INTEGER NOT NULL,
  asked_ms INTEGER, no_ms INTEGER) STRICT, WITHOUT ROWID;    -- N-108；rest 是交给 learn 的其余几样
CREATE TABLE settles (of TEXT PRIMARY KEY, upto INTEGER NOT NULL DEFAULT 0, at_ms INTEGER NOT NULL, done_ms INTEGER) STRICT, WITHOUT ROWID;
  -- of 是 run:… 或 chat:…；upto 整理到第几条；at_ms 最后一次有动静；done_ms 空 = 还没整理（N-14）
CREATE INDEX settles_at ON settles (at_ms);
CREATE INDEX settles_todo ON settles (at_ms) WHERE done_ms IS NULL;
CREATE VIRTUAL TABLE memories_fts USING fts5(terms, tokenize = 'unicode61');
INSERT INTO memories_fts(memories_fts, rank) VALUES('secure-delete', 1);  -- N-4；这个文件合了就不许再改，漏了后面的卡补不上
CREATE TABLE memory_vecs (of TEXT PRIMARY KEY, model TEXT NOT NULL, scale REAL NOT NULL, v BLOB NOT NULL) STRICT;
CREATE TABLE proposals (id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('skill','prompt','rule','flow')), topic TEXT NOT NULL, project TEXT,
  from_runs TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL CHECK (state IN ('draft','scored','live','reverted')),
  scores TEXT, live_ref TEXT, by TEXT NOT NULL, at_ms INTEGER NOT NULL) STRICT;
```

`cache/history.db` 里的（N-78），由 `index::open` 建：

```sql
CREATE TABLE logs (session TEXT PRIMARY KEY, seq INTEGER NOT NULL, len INTEGER, mtime_ms INTEGER, off INTEGER NOT NULL) STRICT, WITHOUT ROWID;
  -- 每个会话读到第几条；后两样只有对话记；off = 1 是 memory:off 的，只记一行，内容不进
CREATE TABLE history (n INTEGER PRIMARY KEY, kind TEXT NOT NULL, ref TEXT NOT NULL UNIQUE, who TEXT NOT NULL, title TEXT NOT NULL,
  project TEXT, sens TEXT NOT NULL, at_ms INTEGER NOT NULL) STRICT;
CREATE VIRTUAL TABLE history_fts USING fts5(terms, tokenize = 'unicode61');
CREATE TABLE history_vecs (n INTEGER PRIMARY KEY, model TEXT NOT NULL, scale REAL NOT NULL, v BLOB NOT NULL) STRICT;
```

- N-1 **一个版本一个编号**。改一条 = 插一行新的，旧行变 `old`，连一条 `replaces`。所以没有单独的版本列：编号就是版本，“当时用的是哪一版”也查得到。
- N-2 `key` 是短主题（`acme fiscal year`），同范围同种类里活着的只有一条。没给就用自己的编号，并在回答里列出最像的 3 条；有像的，末尾加一句 `If one of these disagrees, link them: edit <新编号> with links=[{"rel":"conflicts","to":"k…"}]. If the new one replaces it, edit that one instead.`
- N-3 `body` 最多 1500 字节（中文 500 字，英文 1500 个字母）。超了：`too long (2436 bytes, limit 1500): save it with deliver and remember the artifact id`。
- N-4 两个库里的 FTS 表，建完立刻各跑一次 `INSERT INTO t(t, rank) VALUES('secure-delete', 1)`；不用 contentless-delete 表，它不支持这个开关（`工作底稿/Rust选型/store.md`）。`rowid` 就是 `n`：没写明的 `rowid` 一 `VACUUM` 就重排，对不上。
- N-79 天天要跑的几句查询都走索引，不整表扫：到期的规矩、满 30 天的候选、这个会话用过哪几条、还没整理的。这几句写在 `memory/store.rs` 的 `pub const LOOKUPS: &[&str]` 里，用的地方只从它拿：写在函数里面，测试只能自己抄一份去查，查的就不是真的那句。理由：每条新消息、每一轮都要问一遍，存几年也不能变慢。
- N-77 每次写都照约定 6.1 往 `events` 记一行：`stream = memory:<编号>`，`kind` 是 `learned`（新记的）、`changed`（换版、转正、停用、退掉）、`forgotten`。`noted` 那张表的进出记在 `noted:<编号>` 流里：接了自己存法的程序订的是 `memory:*`（4.4），没点头的不能从那里绕回来。事件里只有编号、种类、范围，**不放记忆原文**。理由：事件表留着当审计，放了原文就忘不干净。

### 1.2 分几类 {#memory-1-2}

| 说法 | 放哪 |
|---|---|
| 当前任务 | **不进表**。开工时现读会话日志、待办、任务事件，所以不会过时 |
| 工作区知识 | `project:` 的 `fact decision evidence deliverable` |
| 每个 agent 自己的、团队共享 | `agent:<名>`、`team:<名>` |
| 可复用方法 | `method`，哪个范围都行 |
| 你允许的偏好、长期指令 | `preference`（参考着用）、`rule`（每次都给，3.2） |
| 情节记忆：发生过的任务 | `episode`，任务收工时由代码写一行，不调模型 |
| 个人习惯、关系、承诺、长期目标 | 归三期；现在就要记得细，自己登记种类和关系（1.4）。没登记的，习惯当 `preference`，别的当 `fact` 存一句 |

`basis` 是依据，也就是可信度，从硬到软：`said` 你说的 > `verified` 过了验收 > `observed` 工具亲眼看到的 > `inferred` 模型推断的。有效时间是 `from_ms`、`until_ms`。过期的不再自动带进来，搜得到，标 `expired`。

### 1.3 怎么连 {#memory-1-3}

`memory_links` 自带六种关系（自己加的看 1.4），`from` 和 `to` 写同一套引用：`k…`、`run:r…/<步骤>`、`artifact:p…`、`chat:<会话>#<seq>`、`url:…`、`file:<绝对路径>`、`call:<会话>/<编号>`、`conn:<名>/<对象>`。

| `rel` | 谁指向谁 | 用处 |
|---|---|---|
| `source` | 记忆 → 出处 | 标来源、按来源忘记 |
| `uses` | 步骤、结论、交付物 → 依据的事实、证据、出处 | 反着查 = 谁受影响 |
| `made_by` | 决定、方法、失败、交付物，和在步骤里记下的任何一条 → 任务的步骤 | 任务产生了什么；转正时认是哪一步（N-6） |
| `replaces` | 新 → 旧 | 看变化 |
| `conflicts` | 两条互指 | 带进对话时写在一起，标出哪条新（N-92） |
| `improves` | 失败 → 方法 | 失败反过来改进方法 |

指向出处的两种（`source`、`uses`），`mark` 存当时的内容哈希、原句，和是哪个会话看到的，是一段 JSON：`{"sum", "quotes", "session"}`（`kept` 见 N-94）。
`extra` 按种类：`decision` 有 `why`；`open` 有 `owner due done`（`done` 有字就是关了：搜得到，简报、项目卡、`Gaps` 都不再列）；`failure` 有 `tried why lesson class`；`evidence` 有 `applies_to`（适用范围）和 `quote`；`deliverable` 有 `artifact version`；`rule` 有 `quote`；登记的种类是它自己写明的那几个。

### 1.4 自己加种类和关系 {#memory-1-4}

- N-88 **加一种不用改 `crates/`**。写在能力包的 `pack.toml` 里，或者你的 `config.toml` 里（读和查归 `base.md` B-270）：

```toml
[[memory.kind]]
name = "person"               # 包 crm 写的存成 crm:person；config.toml 里写的存成 my:person
about = "Someone the user deals with"
fields = ["phone", "city"]    # extra 里能写哪些键，值都是文字；不写 = 一个都不收
confirm = false               # 真 = 你说的、你确认过的才算数，别的一直是候选；不写是假
auto = true                   # 假 = 不自己带进对话，主动搜才有；不写是真
[[memory.rel]]
name = "owes"                 # 存成 crm:owes
about = "Who owes whom an answer"
from = ["person"]             # 哪几种能当起点、终点；不写 = 都行
to = ["person"]
```

  - 存、改、搜、忘、备份、导出，和自带的十种是同一套，不另建表。`auto`、`confirm` 都不写，就和 `fact` 一样。
  - 名单是 `Kinds`（`config/kinds.rs`），自带的十种、六种关系也写成同样的结构排在最前。自带的里只有 `episode` 写着 `auto = false`：它的标题是你当时说的整句话，没点头的、说过不要的偏好会从这里又带进对话；以前做过什么，`lookup` 搜得到，最近的在项目卡里，说“继续”走第 7 节。`gate::check` 照它查：没登记的回 `bad_request`：`unknown kind "crm:persn"; kinds here: crm:person, decision, …`（按字母排，全列）；`extra` 多一个键照 N-72 点名。`confirm = true` 的，2.1 那张表里只有 `said` 落成 `live`，N-6 里只有“你确认”那条管它。`auto = false` 的，自动带的那次查找第一步就滤掉。
  - 工具说明里一种一行，名字、字段、那句 `about`：`crm:person{phone,city}: Someone the user deals with`；关系也一行：`crm:owes person -> person: Who owes whom an answer`。模型靠它知道有这一种、什么时候用；一种都没登记时一个字不多。收工的自动抽取（N-15）只抽自带的：小模型不知道你的字段是什么意思，登记的由 agent 叫 `add` 记。
  - 包停用、删掉以后：记过的照样搜得到、忘得掉、备份带着；要新记、换版，回 `kind "crm:person" comes from pack "crm": ` 加 `App::off` 给的那句（`base.md` B-76：停着的叫你 `pack enable`，卸了的叫你 `pack add`），不另写一份。
  - 理由：人、关系、客户、病人，要的出处、改版、忘记、备份都一样；各建一张表，忘记时一定漏掉一处。
- N-89 **连线也能自己写**。`add`、`edit` 多收 `links: [{rel, to}]`（命令行 `--link crm:owes=k77b0d1e4`，可以写几次），从这一条指到 `to`。能写的是 `conflicts`（两个方向一起写）、`improves` 和登记的；别的由系统连：`relation "made_by" is set by the system; you can write: conflicts, crm:owes, improves`。`to` 要是自己范围里的 `live` 或候选，不然 `no memory with id 'k77b0d1e4'`；种类对不上回 `crm:owes goes from crm:person to crm:person; k77b0d1e4 is fact`。和条目同一个事务写。
  - 编号就是版本（N-1），所以换版时**登记的关系两头都换成新编号**：不然改一次电话，“欠谁的”就断了。自带的不搬：`uses` 留在旧版上，才查得出谁用了旧数（N-93）；`conflicts` 改了就算解开。
  - `memory get <编号>` 末尾、打开一条 `k…` 时，都列它的连线，两个方向，一行一条：`crm:owes -> k77b0d1e4 李四`、`crm:owes <- k9b2c4d1a 王五`（`store::links(rd, id) -> Vec<Link>`）。要再走一跳，就再开那一条。
  - 登记的关系不算派生：忘了张三，连线一起没，李四还在。

**为什么**：来源、改版、忘记、检索的规矩，项目条目和记忆完全一样，分两张表就要写两遍。没选图数据库：都是一两跳，普通索引够。没把项目做成一份大文档：两个 agent 会互相盖。

**现有代码**：没有。旧规格按共有词数排，中文不起作用（`docs/04-spec/15-phase3.md:505-515`），本文替掉它。**套用还是自己写**：rusqlite；`store.rs` 约 450 行（估计）。

**怎么测**（`memory_store.rs`）：正常 `edit_makes_new_id_and_links_old`、`project_links_walk`（MEM-01 那句“谁指向谁”逐条走一遍）、`everyday_lookups_use_an_index`；出错 `too_long_says_how`、`second_live_key_refused`；断电 `edit_crash_leaves_one_live`；不许误伤 `no_key_still_saved`；`saying_it_yourself_confirms_a_candidate`。1.4 的在 `memory_kinds.rs`：正常 `pack_kind_is_saved_changed_and_forgotten`、`link_follows_a_new_version`；出错 `unknown_kind_or_field_is_named`、`system_links_cannot_be_written`；断电 `links_and_entry_land_together`；不许误伤 `nothing_declared_changes_nothing`、`pack_off_keeps_what_was_saved`。

## 2 写进来 {#memory-2}

**做完是什么样**：不弹窗。你说的、验过的直接生效；别的先当候选，用到时说明没证实。例外只有一样：它从聊天里听出来的偏好，你点头以前不用，下次打开对话时用一行字问你留不留。进了哪个团队，就看得到那个团队记下的；离开了当场看不到。

**怎么做**

### 2.1 把关 {#memory-2-1}

`gate::check(core, new, by).await -> Result<Checked, ApiError>` 读日志、查依据，然后 `memory::learn(tx, &checked)` 写库。别的领域也只能这么写。

| 怎么来的 | 要带什么、怎么核 | 落成 |
|---|---|---|
| 你用命令或网页记的（`By::User`） | 不用带 | `said`、`live` |
| 你在对话里说的 | `quote`：本会话里你本人的消息（`Origin::User`，又没标 `external`）里逐字找得到（先去空白、全角转半角；比对直接调 `auto.md` W-116 用的那个 `said(texts, quote)`，不另写） | `said`、`live`；偏好先看 N-111 |
| 验收过的 | `evidence: ["run:r…/<步骤>"]`，那一步最近一次验收过了 | `verified`、`live` |
| 工具看到的本机文件、命令输出 | `evidence` 照 R-73 查得到，会话没有 `external` 标记 | `observed`、`live` |
| 网上、邮件里看来的 | `evidence` 查得到，会话有 `external` | `observed`、`candidate` |
| 别的 | 没有，或者给的 `evidence` 查不到（不报错） | `inferred`、`candidate` |

- N-5 候选**能用**：搜得到、带得进来，写成 `(seen, unconfirmed, from https://…, 2026-12-20)`（写法见 N-18）。
- N-6 候选转正，任一条：
  - 你确认：你再说一遍（N-12 ①），或者你 `memory edit` 它，新版记 `said`、`live`。
  - 所在的步骤后来验收过了，而且这条里的数字、引号里的字在那步的输出里逐字找得到；两样都没有的核不了，不靠这条转正，留着当候选。收工时 `settle` 调 `gate::promote` 批量转，成 `verified`，`external` 还在。是哪一步靠 `made_by` 认：在步骤里记下的每一条，`learn` 都连一条。
  - 是 `method`，而且照着做又成了一次：它出自验收过的步骤（`made_by`），后来**另一个任务**里有一步给过它（`memory_uses`，不算 `off`；会话是哪一步看 `attempts.session`），那一步也验收过了 → `verified`、`live`。收工时 `gate::promote(tx, run)` 一起做：先转这个任务记下的，再看它用过哪几条 `method` 候选。同一个任务里的第二步不算，那是同一份活；照着做没成的，不转也不扣。理由：做法里多半没有数字和引号，按字核不了；两次都做成，是做法能有的最硬的证据。
  - 第二个独立出处说一样的话：出自不同的会话，都是网页的还要不同域名。同一个会话里说两遍、同一个站的两页不算。`state` 改 `live`，`basis` 还是 `observed`。
  - 转正时同 `key` 已有活着的：转正后的依据比它硬，或者是你说的，才换掉它（它变 `old`，连 `replaces`）；不然还当候选。理由：网页再多，也不该盖掉你说过的。
- N-7 `user agent team` 范围的候选 30 天没转正就 `retired`。项目里的留到项目关闭：隔两个月说“继续”，材料还得在。
- N-8 `rule` 只收带得出原话的，是不是长期的意思由模型判断，`quote` 由代码核。没有就回 `a standing instruction needs the user's own words in "quote"`。网页、别的 agent 的话当不了原话；借你一句真话夹带别的，看 N-114。
- N-9 写入和建立全文、向量、历史索引前先按 `base.md` B-35 遮盖凭证，无法安全处理的内容不收。`credential` 和其他标记随记忆保存，编辑、候选转正、合并同一事实时都与原记录取并集。再过 `Secrets::mask`；换掉了几处就在回答里说几处。标记取 `labels::of(session)`，跟着这一条，只升不降。岗位只能写进自己 `memory` 范围里的那几处，超出的回 `denied`：`blocked: save to user | rule: this agent's memory scope | to allow: openagent agent edit <名> --set memory+=user`。
- N-10 召回来的内容、扩展注入的话、助手自己的话，都不能当 `quote`。给了 `quote` 又找不到，不写也不降级，回 `"quote" is not in the user's messages in this chat`，让它重引；`rule` 的回 N-8 那句。
- N-101 **开场话不一定是你说的。** 拿来核原话的字只由一处取：`sessions::yours(events) -> Vec<String>`（和比对用的 `said` 放在一起，在 `agent-std/src/setup/sessions.rs`，`auto.md` W-116 也用这两个）。它只收 `Origin::User`、没标 `external` 的消息，再去掉两样：带 `by:` 标签而不是 `by:user:` 的（规则、流程、别的 agent、规划方开的头，`runner.md` R-182）；`<material>` 里的字（`shape::own`，`route.md` M-175）。你自己开的任务，那句话照样算。理由：来信的正文会被规则拼进开场话，里面一句“以后每天……”不能算你说的。
- N-111 **偏好要你开口叫它记，才当场算数。** 只管会话记的、改的和收工时抽的（N-15），你自己敲的照 2.1。都要带 `quote`，没带的回 `a preference needs the user's own words in "quote"`。再带 `asked: true` 是说这句就是在叫它记（“记住……”“那条改成……”）：是不是，由主模型判断，`quote` 由代码核，和 N-8 一样 → `said`、`live`，回 `Saved: "…". To undo: openagent memory edit k3fa91c02 --off`；只管这个项目的，回 `Saved: "…" for this project. Say "everywhere" to use it in all projects. To undo: …`。没带的、收工时抽的放进 `noted` 等你点头（N-108）；`edit` 没带的回 `not changed: the user did not ask for it`。`preferences` 是 `always` 的不用带；是 `off` 的只收带了的，别的 `check` 回 `denied`：`not saved: the user did not ask to keep it (memory.preferences is "off")`。理由：拿字认两头错，“你怎么每次都写这么长”里有“每次”，“帮我记着”里没有“记住”，别的语言一个也认不出。主模型看错，那句回答你看得见（N-114）；错多少由题量（N-109）。
- N-114 **存了什么，你要看得见，一点就退。** 只管会话带着原话、当场算数的 `rule` 和 `preference`（新记的、换版的都算）：
  - 工具回的那句 `Saved…` 由界面原样打出来，不折、不截：终端看 `base.md` B-228，网页看 `gateway.md` 4.3。
  - 会话开在手机上的（看不到工具回了什么），或者带着 `external` 标记的（读过外面的内容），同一个事务里另 `channel::tell` 一条 `Note`：写存进去的整句、管到哪，带一个按钮 `Undo`，键 `memory:<编号>`。断电：存和说一起成、一起不成。
  - **撤，就是回到存以前**：新记的是 `memory edit <编号> --off`；换掉旧的那种是 `memory edit <编号> --undo`：一个事务里新的变 `retired`，它 `replaces` 的那一版回到 `live`，照抄的关系跟着换回去；旧的那版后来被你忘掉了的，只停新的，回答里说明。工具回的那句，换版的写 `Changed: "<旧的>" is now "<新的>". To undo: openagent memory edit k3fa91c02 --undo`。理由：只停新的，旧的那版早就是 `old`，两条都没了，你以为退回去了，其实定了很久的那条也丢了；骗它改规矩的网页，正好借你的手把规矩删掉。
  - 理由：原话只证明你说过那半句，证明不了存进去的就是你要的。网页能叫模型拿你随口一句当 `quote`，把自己的话填进 `text`。不为这个多问一次：看得见、一键能退就够了，和 `auto.md` W-116、`team.md` A-74 一个办法。

### 2.2 更正和冲突 {#memory-2-2}

- N-11 `edit { id, body?, until?, extra? }`。`id` 还是活着的 → 换新版。已经被别人换过 → `conflict`：`k3fa91c02 was changed by agent:analyst at 14:05: now k77b0d1e4 "…". Edit k77b0d1e4 instead, or add yours under another key`。编号就是 `base`，不用另传。会话来改的先过 `gate::check`（同一张表、同样能带 `quote`、`evidence`，同样遮密钥、查范围、跟标记），新版的依据照它算；比原来那条软的不换版，照 N-12 ② 存成候选、连 `conflicts`，回答里说一声。你自己改的（`By::User`）是 `said`。只给 `id`、别的都不写，是“看过了，就是它”（谁能这样确认看 N-90）；本来就是 `live` 的回 `nothing to change in k3fa91c02`。换了版、停用了的，回答里接着说谁用过旧的（N-93）。
- N-12 `add` 撞上同 `key` 的活条目，从上往下取第一条：① 字一样（去空白、标点；候选也比）→ 只多连一个 `source`（那条已经过期的，或者这次说了到期日、和它不一样的，不算一样，接着往下看）；撞上的是候选，新来的依据更硬、自己就够 `live` → 候选转成 `live`，`basis` 记新的，编号不变；② 新来的依据更软 → 存成候选，连 `conflicts`，以后两条一起给。所以**你说过的话不会被自动盖掉**；③ 新来的不是 `said`，那条是别人写的，本会话又没见过（`memory_uses` 里没有）→ `conflict`，带现在的编号和正文，给两条出路：`acme fiscal year is already k77b0d1e4 "…" (by agent:analyst). To change it: edit k77b0d1e4. To keep both: add yours under another key`（`settle` 没人看，按 ② 办）；④ 换新版。理由：报错会回滚，记不下“它看过了”。
- N-13 更正不是忘记：旧行变 `old`，从全文和向量索引里拿掉，只有 `memory get <编号> --history` 看得到。

### 2.3 自动记 {#memory-2-3}

- N-14 任务收工（N-115 说的那种除外）、对话闲 10 分钟或关掉，各做一次 `settle`（按编号去重，断了重来），不调模型：补历史索引；写一条 `episode`（任务是目标、结果、花费、交付物；对话是标题、改过的文件、没勾完的 `todo`）；最后没成的步骤各写一条 `failure`（这两种都是 `observed`、`live`、by `system`；范围是当前项目（N-116），没有项目的是 `user`，岗位的是 `agent:<名>`；标记跟会话）；步骤读过的出处连成 `uses`（来自会话里的 `source` 记录、`submit` 的 `evidence`、`memory_uses`）；交付物连上 `made_by`、`uses`。
- N-76 谁来做：`on_ended`、`sweep` 在写线程的事务里跑，只改库（在 `settles` 里记一行“没整理”、关掉到期的；任务重新打开又结束的，再标一次）。要读日志、抹会话、问模型的，都由 `memory::watch` 做：开机起的一个常驻小任务，一次一件，依次是没忘完的（`forget::resume`）、没整理的（`settle`，连带 `extract::run`）、没索引的、没算向量的（`vecs::fill`）、候选该往前走一步的（`learned::step`，第 8 节）。断了重来，靠编号去重。抽到哪由 `settles.upto` 记着；`extract::run` 答还不能抽的（N-73），这一次不记 `done_ms`。对话闲了多久，看 `settles.at_ms` 和日志的修改时间，取晚的那个。关没关，看它的日志锁：`watch` 每分钟给没整理的对话试一下锁，没人占、本进程也没开着（`Apps::session`）的就是关了，马上整理。`extract::run` 只交东西、不写库：`settle` 先备好不问模型的那些，再调它，然后一个事务连同抽到的、`upto`、`done_ms` 一起写：断在提交以前，重来再问一次；提交以后不再问。
- N-15 再调一次 `[roles] small`（`extract.rs`，`what = memory`），只抽，不总结；抽到的和“做过了”同一个事务写；问模型没问成（没配好、报错、没钱、停着），这一次也记 `done_ms`，`upto` 不动，诊断里一行，下次它再有动静时从 `upto` 接着抽，不原地重试：
  - 对话：只从你的话里抽 `preference fact decision open method`（`method` 是你自己说的做法；你说了原因的决定带上 `why`，说了谁、到几号的未决带上 `owner due`；没说就空着，不猜），前一句助手的话只供看懂；每条必须带 `quote`，代码核不到就丢。最多 5 条，**一条没有也对**。抽到的 `preference` 照 N-111，别的照 2.1 直接算数；都放进当前项目（N-116），没有项目的放 `user`。只补最近 7 天的对话。
  - 项目任务：从验收过的步骤输出里抽 `fact decision open method`，每条指明步骤；照 N-6 核得到才算 `verified`，否则候选。最多 20 条。
  - `rule` 永远不自动产生。小模型收不了这一份的级别（`route.md` M-186），就换一个收得了的，没有就不抽；带 `local_only` 的因此只会给本机模型。
- N-91 **打不打架，在同一次调用里顺便问**，不多花一次。问小模型以前，拿对话里你的每一句（任务是每个验收过的步骤的输出）在它要写进的那个范围里找最像的 5 条（`recall`，主动搜那种写法；`rule episode failure` 不算，这个模型收不了的级别不算），合起来去重，最多 20 条，每条截到 200 字，带编号放进同一个请求，叫它：已经记着的不用再抽。回的是 `{"items": […], "links": [{"from": "#1", "rel": "conflicts", "to": "k3fa91c02"}]}`：`#1` 是第几条新抽的，`from` 也可以是给它看的编号（这个对话里已经用工具记下的那条）。没关系的不写。

| `rel` | 怎么办 |
|---|---|
| `adds` 补充 | 两条都留，什么都不连 |
| `conflicts` 打架 | 两条都留，互指 `conflicts` |
| `replaces` 取代 | 三样都成立才换版（旧的变 `old`，连 `replaces`）：新的是 `said`；同一个范围、同一个种类；它的 `quote` 里有改口的词。少一样就当 `conflicts` |

  - 新的要先放进 `noted` 等你点头的，连线原样存在那一行里，你点了 `keep` 才照这张表办（N-108）。
  - 改口的词是一个常量 `CHANGED`：`改成 改为 改到 换成 不再 不是 取消 更正 说错了`、`"changed to" "moved to" instead "no longer" "not anymore" correction`。理由：“发布窗口改成周四”是你改了主意；“发布窗口是周四”可能说的是另一件事，换掉就找不回来了。
  - 代码再核一遍：编号不在给它看的那几条里、`rel` 不认识，都丢掉；新抽的和给它看的哪条字一样（去空白、标点），照 N-12 ① 只多连一个出处，不多一行。
  - `from_ms` 填你说那句话的时刻（步骤的填交结果的时刻），比新旧就比它：后整理的那个对话，不一定是后说的。
  - 连线、条目和“做过了”同一个事务。没问成的（N-15），条目和连线都没有，下次一起补。
  - 只连，不自动删：小模型看错了，两条也都还在。
  - 理由：`key` 是模型随手起的，两个对话里几乎不会一字不差，打架的两条谁也不知道有另一条。
- N-16 `[memory] auto = false`：N-15 关掉，N-14 照做。只不想让它听偏好，看 N-109。
- N-108 **没叫它记的偏好放在另一张表，你点头才进记忆。** 抽到的、它顺手记的，`gate::check` 照 N-111 判成等你，`learn` 就写进 `noted`；这张表的 SQL 只写在 `memory/noted.rs`。别处读的都是 `memories`，没点头的到不了。同一个范围和 `user` 里字一样的（去空白、标点），记忆里还算数的、停用了的（换掉的旧版、过了期的不算），这张表里有的，都不再放；`always` 时，这张表里没答过的又听到一遍，就当你点了 `keep`。只有你看得到、动得了：你的 `memory list` 和“记忆”那页把没答的排最前（写 `not confirmed yet`，`--json` 里 `state` 是 `noted`；`candidate` 只指记忆里那种已经在用的，N-5），说过不要的写停用；会话拿编号来，`get edit forget` 都回 `no memory with id …`。
  - **什么时候问**：你打开一个对话（终端、网页都算），界面发一次 `memory noted { session, root }`（`Write` 档：重发同一个信封答案一样，R-25），不等它。后台答 `[{id, text, level}]`：范围照 N-34，没问过、也没说过不要的；新的在前，最多 3 条，`text` 最多 200 字。同一个事务里记上 `asked_ms`，以后哪个对话都不再问；没轮到的下次再问。
  - 界面照 `base.md` B-307、`gateway.md` S-47 画，**不进会话日志，模型看不到**。
  - **三个答法**，用的都是现成的命令。`keep` 是 `memory edit <编号>`：一个事务里照“你亲口说的”写进 `memories`、从这张表删掉，编号不变；撞上同 `key` 的照 N-12 换新版；小模型给的连线这时才照 N-91 那张表办：你说的是“改成”，旧的那条就换掉；指着的那条已经不算数了，就不连。`drop` 是 `memory edit <编号> --off`：记上 `no_ms`，留着；反悔就再 `keep`。`always keep` 是先给这几条各发一次 `keep`，都成了，再用 `ops config set` 把 `memory.preferences` 改成 `"always"`（N-109）。
  - **不答也行**：不再问，满 30 天由 `sweep` 删掉这一行；“记忆”那页一直有同样三个按钮。
  - **说过不要的，不再记**：抽取时把这张表里的和停用了的偏好，这个范围里、它收得了的新的 10 条，放在 `Already noted, or the user said no; do not extract them again:` 下面给小模型看；`always` 时没答过的不放进去。你叫它记的不受这条管：这张表里同一个范围有同样的字，删掉那一行，照你这次说的存（到期日、原话都用这次的）。
  - 不问的：`-p`、任务里的会话、`memory:off` 的对话、`peer:` 的聊天，和不是你本人（`By::User`）发来的，`preferences` 是 `always`、`off` 的时候，都答空表；没有 `runner.db` 的不去连（N-22）。
  - 断电：答以前断，没记“问过”，下次再问；答了、你还没看见就断，不再问，在“记忆”那页还看得到。`always keep` 断在中间：前几条算数，设置没改。
  - 理由：随口一句“我不喜欢太长的报告”可能只说这一次，悄悄当真，你还不知道从哪来的；每条都等你点又太烦，所以只问一次。也不先用起来：偏好要“你明确允许保存的”才算。单放一张表：放在一起、靠每条路自己滤，推演时漏了好几处。
- N-109 `[memory] preferences = "ask" | "always" | "off"`，默认 `"ask"`。`always`：抽到的偏好直接 `live`，不问。`off`：偏好不记，`fact decision open method` 照抽，记过的照用；请求里照旧叫小模型把偏好标成 `preference`，标出来的由代码扔掉：不叫它标，它就塞进 `fact`。抽的那一刻现读，不用重启。写错了照配置的老规矩报：`invalid memory.preferences: "yes" (use ask, always or off)`。**默认是哪个由题说了算**：批 4 末用真模型跑一遍 `note_prefs`（`04_怎么测.md` 11.2），抽错的超过一成，就另开一张小卡把默认改成 `"off"`；主模型错写 `asked` 的超过一成，也改成先问。理由：老是问错，比不问还烦。

### 2.4 不记 {#memory-2-4}

| 怎么说 | 效果 |
|---|---|
| `openagent --private` | 不读、不写、不进历史索引。会话日志照样有，要删用 `openagent session delete` |
| `openagent --temp` | 和 `--private` 一样，关掉再把日志一起删（`base.md` 12.3） |
| 对话里 `/memory off` | 从现在起不读不写，并去掉这个对话已建的索引；已记的列出来，问要不要一起忘掉。`/memory on` 恢复 |
| 说一句“这事别记”（手机上也行） | 模型用 `memory` 工具的 `off`：从现在起不记，去掉已建的索引，列出已记的；**以前记的照用**，你立过的规矩、项目约定都还在。要连用也不用，敲 `/memory off`。只能关：要开回来，你敲 `/memory on` |

前者是会话标签 `memory:off`，后者记一条 `Custom{owner: "memory", kind: "mode"}`，正文 `{"off": true}`（工具关的多一格 `"read": true`，只停记）或 `{"off": false}`，以最后一条为准，问的都是 `mode::off_at(events, upto) -> Off { write, read }`（`write` 真 = 不记，`read` 真 = 也不带、不搜；工具关的只有前一样；日志里一条都没有就看标签）；子会话都跟着。谁占着这个会话的日志谁写：对话开着，由对话自己先写进日志，再发 `memory mode` 让后台去索引、列出已记的，后台见到最后一条已经是这样就不再写；没人占着的，`mode::set` 经 `session::aside` 写。从别处关一个开着的对话，回 `conflict`：`this chat is open in another terminal; type /memory off there`。关着的时候用工具，回 `memory is off for this chat`。闲聊不会变规矩：靠 N-8 和 N-15 的最后一条。

- N-115 **隐私对话派出去的活，也不记。** 标签里有 `memory:off` 的任务（从那个对话带下来的，`runner.md` R-150；`--temp` 的也是），判断只有一个函数 `task::quiet(rd, run) -> Result<bool, DbError>`。你说“别记”以前就交出去、还没收工的也算：后台收到关的那一刻，在同一个事务里给它们（连它们叫出去的）贴上这个标签（`task::hush(tx, session)`），已经进了历史索引的一起去掉。收工时不记 `settles`：不写 `episode`、`failure`，不抽取，不存样本；数“同样的活做过几次”（`route.md` M-172）、别的任务的 `Similar work`（M-98）、拿来重放的（N-65），都不算它。它自己的记录、花费、交付物照旧看得到、删得掉。断电：标签在库里，现算。理由：你说“别记”的那件事，派给后台去查，第二天换个对话就搜得到，等于没说。

### 2.5 岗位和团队 {#memory-2-5}

- N-90 **岗位不用配就记得住，团队里一个人记下、大家都看得到**。`AgentSpec.memory` 不写，就是 `["agent:<自己>", "project", "team"]`，4.2 说的默认范围照这个算。`project` 是当前项目；`team` 是**此刻**所在的团队，加上往上各级（`agent::chain`），没有团队就是空的。展开只有一个函数 `gate::scopes(rd, agent, project) -> Result<Vec<String>, DbError>`：材料包、每条消息、主动搜、写入都现问它，不存进会话。所以进了团队，下一句话就看得到；离开了，下一句就看不到。明写的 `team:<名>` 不跟着变：那是你专门给的。临时子 agent 用派它的那个的。
  - 离开以后，那个团队的长期指令要是给过这个会话，下一轮照 N-27 说一次 `No longer applies: [k…]`。
  - **写进 `team:` 的先当候选**：照 2.1 那张表算完，范围是 `team:`、依据不是 `said`、写的又不是那个团队的负责人（`TeamSpec.lead`）的，`state` 一律 `candidate`，依据照记。候选照样能用（N-5）：队友的下一件活里就有，写着 `unconfirmed`。N-6 里“验收过”“第二个出处”“做法又成一次”那几条，对 `team:` 的不管用。
  - **谁来确认**：负责人（只管自己那个团队的）或者你，叫 `edit` 只给编号 → 就地转 `live`，编号不变；你确认的 `basis` 记 `said`，负责人确认的依据、`external` 都照旧。负责人改了字的，直接换成新版、`live`。不是团队的候选，只有你能这样确认：`rule: only the user confirms memory outside a team`。别的岗位只给编号，回 `denied`：`blocked: confirm k3fa91c02 | rule: only the lead of team growth or the user confirms team memory | to allow: ask growth-lead with message`。
  - 负责人的 `turn` 和材料包里多一行 `Waiting for you to confirm in team growth: [k3fa…] 客户只收 PDF; [k9b2…] …`，新的在前，最多 3 条；没有就没有这一行。
  - 理由：一个人记错，全队跟着错，所以要有人确认；确认以前都看不到，共享又等于没有。所以先看得到、写明没证实，负责人说一声就算数。

**为什么**：全自动抽取会攒垃圾，mem0 一份审计里 “97.8% were junk”，还会把召回的内容重新抽成新的（https://github.com/mem0ai/mem0/issues/4573 ），所以有 N-10 和“必须有原话”。Codex 的写法也是 “No-op is allowed and preferred”（https://raw.githubusercontent.com/openai/codex/main/codex-rs/memories/write/templates/memories/stage_one_system.md ）。agent 自己的话当成你的授权，真出过事（https://github.com/anthropics/claude-code/issues/118336 ）。

**现有代码**：来源种类 `crates/agent-kernel/src/event.rs:177`，日志里本来就分得开。**套用还是自己写**：`gate.rs` 约 200 行、`settle.rs` 约 200 行、`extract.rs` 约 200 行（估计）。

**怎么测**（`memory_gate.rs`、`memory_extract.rs`）：正常 `table_*` 每行一例、`accepted_step_promotes`；出错 `invented_quote_refused`、`web_page_cannot_add_rule`；断电 `settle_twice_same_rows`；不许误伤 `candidate_is_usable`、`private_chat_leaves_no_rows`。偏好：`noted_is_told_once_newest_three_first`、`declined_preference_is_not_written_again`、`three_ways_to_treat_preferences`，断电 `noted_cut_is_asked_again_or_never`，不许误伤 `remembering_it_out_loud_needs_no_answer`；旁路 `noting_without_being_told_waits_for_you`、`a_session_cannot_reach_what_waits_for_you`。矛盾：`two_chats_disagree_and_both_say_so`、`change_of_mind_needs_your_words`，不许误伤 `long_chat_still_saves_everything`。团队：`team_note_waits_for_the_lead`、`scopes_follow_the_team_of_this_moment`、`only_the_lead_or_you_can_confirm`，不许误伤 `your_own_words_go_live_in_the_team`。做法：`method_that_worked_twice_is_promoted`、`same_task_is_not_a_second_proof`。

## 3 放进对话 {#memory-3}

**做完是什么样**：不用提醒，它就知道你的习惯和项目现状；每次回答能查给过它哪几条。两条记忆打架，写在一起给它，说清哪条新。

**怎么做**

### 3.1 每条新消息一次 {#memory-3-1}

扩展 `memory`（`memory/ext.rs`）默认装上，走 `Control`，对话进程和 Gateway 用同一份。

- N-17 `before_model` 里看 `view`：最后一条你的消息还没处理过，就发一次 `memory turn { session, seq, text, seen, root, label_max, away?, project? }`（`away` 看 N-113，`project` 看 N-116，没有就不写这个键）；带到了，这一轮后面的工具往返就不再发。**超时没带到的，下一次调模型以前再发一次同一个**（后台按会话加 `seq` 认重复），带到为止：后台冷启动要几秒，不补的话这一整轮都没有你的长期指令。`seen` 是 `view` 里已有的编号（认 `[k` 加 8 位十六进制）。后台收到 `turn`，顺手把这个对话在 `settles` 里记成刚动过、没整理（N-42 靠它知道看哪些）。
  - `late_turn_cannot_attach_to_next_message`。扩展以会话和当前入站序号隔离请求。超时作废本次等待，同一个 seq 仍按 N-17 重试。回包到达时先比对当前会话、序号、请求代次和作用域，过期即丢，不能把它的内容或标记附在下一轮。新轮照常运行 N-21。超时不是对外发送许可，仍核当前约束与标记。
- N-18 一次往返带回四样，合成一条注入，`once = false`，接在你的消息后面，进历史、能走缓存：

```text
Standing instructions from the user:
- [k3fa91c02] Weekly reports use template p81…
Project "20 companies" [a7c0…]: goal … | open: … | unfinished: r5d… step summary | latest: p81… v2
  To pick up earlier work, call memory with action "resume".
<material from="memory" ref="k9b2… k41c…">
Possibly relevant. What the user says now wins.
- [k9b2…] (user said, 2026-12-03) Acme's fiscal year ends in June
- [k41c…] (seen, unconfirmed, from https://…, 2026-12-20) …
- Updated: launch date is now 2027-03-01 [k77b…]; earlier text in this chat is out of date
</material>
```

  `ref` 写块里各条编号的前 8 位，空格隔开。括号里先写依据：`user said`、`checked`（验过）、`seen`（见过）、`guessed`（推断）；候选再加 `unconfirmed`；出处是网址的加 `from …`；出处变了、没了的加 `source changed`、`source gone`（4.2 第 4 步）；最后是日期。
- N-19 默认最多 5 条（`[memory] inject`，0 = 不带）、不超过 600 token（字节数除以 4），每条截到 200 字；项目卡不超过 300 token，只在会话第一条和压缩之后（`view` 里没有了）给，项目里没目标、没未决、没做完的、也没有用了旧数的（N-94），就不给。没有够像的什么都不加：按字的照 4.2 第 2 步，只靠意思像的要过 `floor_auto`（`find.md` K-17）。
  - `greeting_skips_optional_sources_only`。先按 N-34 算范围，照常查长期指令、更正、撤回、项目卡和 N-23 提醒。普通本人对话，仅寒暄（去首尾空白、ASCII 转小写后整条严格等于“你好”“谢谢”“hi”“thanks”之一）、无项目、无附加材料或任务、没有替代记忆源，且未命中待处理的指令、提醒、更正或恢复线索时，省掉额外的语义检索。保留本地按字召回，照常过滤和记录实际注入。仅凭消息短、无关键词不能走此分支。仅取当前会话和入站序号对应的受信消息元数据核定，不能靠模型、自述或截短文本推断附件缺失。任一条件未经确认都走原路径。显式 `lookup`、K-4、任务材料包与正常问题不变，不能预先扫历史或其他文档源。
- N-20 **更正会追过来**，压缩器不用改：这个会话用过的、或者出处就在这个会话里的记忆，如果现在有新版，而新版编号不在 `seen` 里，就给一行 `Updated`。只看 `view`，所以压缩、重启后旧日期还在摘要里时，它会自己再来一次。
- N-92 **打架的写在一起**。要给出去的一条连着 `conflicts`，对方也还算数（`live` 或候选、没过期、在范围里、对方收得了），就把对方带上，按说的时刻（`from_ms`，没有就 `at_ms`）旧的在前：

```text
- These disagree; the newest is [k77b…]. Ask the user if it matters:
  - [k9b2…] (user said, 2026-12-03) 发布窗口是周二
  - [k77b…] (user said, 2026-12-20) 发布窗口是周四
```

  带来的那条不占 5 条的名额，占 token；放不下就只给最新的那条，行尾加 `; [k9b2…] says otherwise`。材料包里的 `Memory` 一样写；主动搜出来的，那条的 `note` 里写 `disagrees with [k9b2…] 发布窗口是周二`。对方由 `store::rivals(rd, ids) -> Vec<(String, String)>` 查，带来的也照 N-29 记。你改了、忘了其中一条，它就不再算数，这几行自己就没了。理由：只带一条，带哪条全看运气；两条散着放，它看不出是同一件事。
- N-21 外面来的条目注入时，给会话补 `external` 标记，出处写记忆编号；私人和 `credential` 标记同理。旧条目先按约定 9.1 复扫，标记落盘失败就不注入。`turn` 的回复是 `{text, label, from}`（`from` 是带着标记的那几条编号），由扩展在注入以前调 `labels::mark`。`turn` 只给 `label_max` 收得了的。
- N-22 `runner.db` 不存在就不连，不为它建库；第一次记、搜或用后台任务时才建，旧对话那时补进历史索引。打开对话时并行去连；第一轮最多等 2 秒，以后每轮 1 秒。召回超时、报错都当“没有”，这一次不带（下一次再问，N-17），记一行诊断，**绝不挡对话**。钩子报错会让整轮失败（`crates/agent-runtime/src/effects/prepare.rs:152-262`），所以扩展自己吞掉所有错。 有替代源时按 K-4 在总截止前留回退余量，首轮和后续都扣调用往返；只有总截止也耗尽或内置出错才走不带及 N-17 同序重试。
- N-23 你说的“新消息提到某事就提醒我”也在这一趟：调 `trigger::heard`，命中的 `notify` 作为一行带回。
- N-113 **这个对话说了别再用的，也不带进来、搜不出来**（`base.md` B-317）。扩展发 `memory turn` 时多带 `away`：这个会话 `away:` 标签和 `away` 记录里现在还算数的引用。后台拼的时候去掉这几条记忆，长期指令也算，它们的旧版、新版一起；`lookup` 在给出去以前那一步（`find.md` K-19 第 2 条）同样去掉，回执写 `Not shown: 1 match you told this chat not to use.`。子 agent 的材料包照任务上的 `away:` 标签，同样去掉。只管这一个对话和它叫的子 agent，记忆本身不动，别的对话照给。断电：单子在会话日志里，不另存。理由：抹了原文，下一句话又被自动带回来，等于没说。
- N-116 **你点过名的项目，就是这个对话的当前项目。** 问法只有一个：`mode::project_at(events: &[Event]) -> Option<String>`，答日志里最后一条 `Custom{owner:"memory", kind:"project"}` 的正文（编号，`/project 装修` 记下的，`base.md` B-198）；一条都没有，答标签 `project:` 后面那截（`--project 装修` 贴的是名字）。用它的有四处：发 `memory turn` 时；工具的 `add` 没写 `scope`、`resume` 没写哪个时（N-72）；记对话的 `episode` 时（N-14）；从对话里抽时（N-15）。拿到了过一遍 `project::find`；找不到（项目删了）、没点过名的，照目录认（N-54）。断电：记录在会话日志里，现算。理由：你说了 `/project 装修`，接着说的话却记进目录那个项目，下一句按 `装修` 带，就带不回来。
- N-24 任务里的步骤不走 `turn`：材料包由 M 拼，`memory::rules` 进 `Must`，`project::brief` 进 `Known`，`memory::recall` 进 `Memory`；跟在任务会话里再说话时才走 `turn`。

### 3.2 长期指令 {#memory-3-2}

- N-25 “以后报告都用这个模板”：agent 调 `memory add { kind: "rule", quote, text, until? }`；带文件的，文件先 `deliver` 并标保留，正文写编号。范围没说清：在项目里就是这个项目，否则是全部；回一句 `Saved for this project. Say "everywhere" to use it in all projects.` 能带到期日（“到年底都用这个”），到那天 `memory::sweep` 把它停掉，告诉你一次：`Stopped today, as you asked: [k3fa91c02] Weekly reports use template p81…`；开着的会话照 N-27 收到一行。
- N-26 范围对得上的**每次都给**，不靠像不像。总共 2 KB（开头、末尾那两行都算）；超了，和这句话最像的先放，一样像的新的先放，放不下的整条不放，末尾写 `3 more: lookup in=["memory:rule"]`。撞了 `AGENTS.md`，以后说的为准。
- N-27 `memory list --kind rule` 看；`memory edit <编号> --off|--on|--undo|--until <日期>` 停用、退回上一版（N-114）、到期；`memory forget` 撤。停用、到期就是把 `state` 改成 `retired`（列表里写“停用”），`--on` 等于 `--restore`：不另记一个标记，也不占着“同名只许一条活的”。会话来的 `--on`：agent 停的直接开，别的变成一条待办；会话来的 `--off` 和 `forget` 一样，照 N-50。这期间又记了同名的，`--on` 不盖掉它，回 `conflict`：`k77b0d1e4 "…" is in use under the same key; turn it off first: openagent memory edit k77b0d1e4 --off`。停用、撤掉、忘掉后，开着的会话下一轮收到 `No longer applies: [k…]`，只说一次：说的时候记一行 `memory_uses`，`how = off`，以后这个会话更大的 `seq` 不再说，同一个 `seq` 再问照给。
- N-28 它是说给模型听的，不是闸门：“别发给任何人”这类要靠得住的，由 P 的权限管。回答里带一句：`This is told to the model; it is not enforced. To enforce it, set a permission rule in your profile.`。

### 3.3 查用了哪几条 {#memory-3-3}

- N-29 `turn`、材料包、`lookup`（搜到的、打开的）给出去的每一条记忆都记 `memory_uses(memory, session, seq, how)`，`how` 是 `turn brief search`；会话发来的 `lookup` 由 `find/cmd.rs` 在回答以前记，只记真给出去的，不记被挡下、被截掉的；另有一种不算给过：`off`（N-27）记的是“说过它不算数了”；N-30 列的、N-14 连 `uses` 的都跳过它。都经 `memory::used(tx, session, seq, ids, how)`；`lookup` 的 `seq` 是会话日志里最后一条 `Inbound` 的条号，和那一轮的 `turn` 一样；材料包的在开场话发出去的那个事务里记，`seq` 是开场话那一条，P15-N05 在 route 的材料包那里接上。
- N-30 对话里 `/memory` 列上一次回答给过的：编号、正文、依据、来源、怎么改怎么删；`openagent memory uses <会话> [--seq n]` 看任何一次。模型心里用没用看不见，所以写 `given`。

**为什么**：放在消息后面，缓存不失效。没选“写进系统提示”：改一条，整段缓存作废。长期指令和 `CLAUDE.md` 一样，“They aren't enforced configuration.”（https://code.claude.com/docs/en/memory ），所以有 N-28。

**现有代码**：注入从钩子 1 走；来源行 `crates/agent-std/src/provider/shape.rs:148` 现在对扩展不写，base B-30 补；说明文件只读全局和根目录（`crates/agent-std/src/ext/instructions.rs`）。**套用还是自己写**：`ext.rs`、`turn.rs`、`rules.rs` 约 450 行（估计）。

**怎么测**（`memory_ext.rs`、`memory_turn.rs`、`memory_rules.rs`）：正常 `turn_once_per_user_message`、`rule_given_every_time`、`rule_stops_on_its_date_and_says_so_once`、`uses_lists_what_was_given`、`each_basis_is_said_in_plain_words`、`conflicting_pair_is_shown_together`、`teammate_note_reaches_the_next_piece_of_work`、`leaving_the_team_calls_off_its_rules`、`lead_sees_what_waits_for_him`；出错 `server_down_chat_continues`、`slow_server_two_seconds`；断电 `correction_returns_after_compaction_and_restart`；不许误伤 `slow_first_turn_still_gets_standing_rules`、`unrelated_message_injects_nothing`、`settled_conflict_is_not_shown_again`、`no_db_no_connect`、`rule_off_stops_next_turn`。“撞了 `AGENTS.md`，以后说的为准”只是说给模型的话，没有看得见的行为，不测。

## 4 找 {#memory-4}

**做完是什么样**：中文、英文、编号、文件名都搜得到；别的项目的东西不会自己混进来，但你问就找得到。

**怎么做**

### 4.1 中文怎么切 {#memory-4-1}

代码在 `agent-std/src/find/terms.rs`（P15-K03），全仓库只有这一份，挑工具也用它；规矩写在这里。理由：放在 `memory/` 里，`agent-std` 的挑工具够不着，只好再写一份。

- N-31 `terms::index(text)`：先全角转半角、转小写。连着的汉字、假名、谚文（`3400–9FFF`、`F900–FAFF`、`20000–3FFFF`、`3040–30FF`、`AC00–D7AF`）切成相邻两个字，段尾最后一个字再单独补一个词；别的原样交给 `unicode61`。例：`项目截止日` → `项目 目截 截止 止日 日`。
- N-32 `terms::query(text, mode)`：中文段两个字以上 → 双字短语 `"截止 止日"`，等于子串匹配；一个字 → 前缀 `"日"*`；英文数字按词；引号里的整段当短语。每个词都加双引号再拼，用户写的 `* : ( ) NEAR` 不会变成语法。
- N-33 两种拼法：`strict` 各段 `AND`；`loose` 把短语拆成双字，全部 `OR`，去掉约 100 个常见词（`我们 这个 什么 the and`……，写死在 `terms.rs`）。

### 4.2 查找的步骤 {#memory-4-2}

记忆是检索里的一路，叫 `memory`：`MemorySource` 实现 `FindSource`（`find.md` 1.2 节、K-31），`index = false`。你和 agent 主动搜的走 `lookup`，和文件、旧对话排在一张表里；自动带进来（N-18）、材料包（N-24）、抽取时比对（N-91）直接调它的里子 `recall`。

```rust
// memory/find.rs：只读，不联网，不等
pub struct Recall { pub who: Who /* find::who 给的；自动带的再照 N-34 收窄 */, pub query: Vec<String>, pub vecs: Vec<Vec8> /* 调它的在开读事务以前算好；没有模型是空的 */,
    pub kinds: Vec<String>, pub after: Option<i64>, pub before: Option<i64>, pub max: Sens, pub auto: bool /* 自动带进来 */, pub limit: u32, pub withdrawn: Vec<String> /* 收回了的出处，调它的填 */,
    pub model: String /* 问句的向量是哪个模型算的，别的模型的行不比；没有模型是空串 */, pub line: Option<f32> /* 只靠意思找到的要过的线。这两格从哪拿看 N-37 */ }
pub fn recall(rd: &Reader, r: &Recall) -> Result<Vec<Hit>, DbError>;   // Hit 是 find.md 1.2 的，at 是整个编号
pub async fn fresh(core: &Core, hits: Vec<Hit>) -> Vec<Hit>;   // 第 4 步，读事务结束以后做
```

1. **先过滤**，写进 SQL 的 `WHERE`：范围、种类、时间、状态、`sens` 不高于对方能收的、出处不在 `withdrawn` 里。精确、全文和向量都先核这些条件和 `from_ms` 已生效，再加 `:auto = 0 OR until_ms IS NULL OR until_ms > :now`（整组括起来与公共条件相与）。只在自动带入时排除过期项。主动查到仍可见的过期项，照第 5 步标 `expired`，不放开停用、换版、遗忘或撤权的内容。
2. **几路各取 50 条**：精确（编号、`key`、引号里的字、路径、带单位的数字）；全文 `bm25`；按意思（4.3）。全文索引只放正文，`key` 只走精确那一路，不然一个词算两份。你主动搜：先 `strict`，不到 3 条再 `loose`。自动带进来：直接 `loose`，要有两个不同的词命中，消息本身不足两个词的一个就行。
3. **合起来排**，调 `find::fuse::merge`，不另写：每路第 n 名得 `1/(60+n)`，相加；精确那路算两份；候选乘 0.5；同分，新的在前。只靠意思找到的，过不了 `line` 就扔（`find.md` K-17）；`line` 是 `None` 的，主动搜照给，`auto` 是真的一条都不给。
4. **给出去之前复查**：`file:` 出处的哈希变了标 `source changed`；交付物、会话没了标 `source gone`；授权再核一遍。只查要给的这几条。做这一步的是 `fresh`，给出去的三处各调一次：`MemorySource::find`（`lookup`）、`turn`（N-18）、材料包（N-24）；抽取时的比对（N-91）只给自己看，不调；打架带来的那条（N-92）不另查。一次一共最多等 200 毫秒，没算完的不标、照给：每轮只有 1 秒（N-22），一个读不动的文件不能把长期指令也拖没了。
5. **每条带什么**：`title` 是种类，`project:` 的后面接 ` in <项目名>`，`agent:`、`team:` 的接范围；`at_ms` 是 `from_ms`，没有就是记下的时刻；候选 `half` 是真。`note` 依次是 `unconfirmed`、`from <网址>`、`expired`、`source changed`、`source gone`、`disagrees with …`（N-92）、`by meaning only`（没有线、只靠意思找到的），有哪样写哪样，用 `; ` 隔开。

- N-34 自动带的范围：先取 `find::who`，再收窄成 `user` 加当前项目；岗位用它的 `AgentSpec.memory`（默认见 N-90，`project`、`team` 由 `gate::scopes` 展开）。消息里出现别的项目名字，就把那个项目加进来。不是你本人的聊天照 N-100。
- N-35 **主动搜的范围只在 `find::who` 一处算**（`find.md` K-20），`recall` 照它滤，不另判。你在对话里让它搜，默认搜你的全部范围，每条标项目；只要一个项目的，写 `in: ["project:<名>"]`；`private` 团队要写 `in: ["team:<名>"]` 点名才搜。岗位和它的子 agent 只有自己的范围，点了范围以外的回 `denied`：`blocked: search project:<名> | rule: this agent's memory scope | to allow: openagent agent edit <名> --set memory+=project:<名>`。你在 `[workspace."<这里>"] hide` 里藏起来的别的项目，在这里聊时它的记忆、旧对话、资料也不带、不搜，在它自己里面照常：文件看不到，转个弯从记忆里翻出来，就白藏了。它的任务、会话、交付物也一样，由分派那一处查（`runner.md` R-181）。
- N-100 **别人的聊天，只有这个聊天自己的。** 会话标签有 `peer:`（`connect.md` C-162）、又没给过 `see-all` 的：自动带进去的、`lookup` 搜得到的记忆和旧对话、`memory list get uses`，都只认同一个 `peer:` 的会话里记下的（那一条的 `by` 是 `session:<编号>`，标签看那个会话的任务）；你的长期指令、项目简报、同类任务的记录都不带。记东西照旧，下次在这个聊天里用得上。改和忘只准动自己这些。写过 `--as <岗位>` 的，照那个岗位的 `AgentSpec.memory`：你写了，就是定了。是谁的聊天由 `find::who` 答（`Who.other`），`recall`、`ChatSource`、`memory/cmd.rs` 都照它滤，不各查各的标签。理由：群里一句“我上周说的那件事”，不该把你私下说的念给大家听。
- N-36 读完就结束读事务；一次要几条给几条，最多 200，只给种类、不给词就是全列，新的在前。一页几条、怎么翻页归 `lookup`（`find.md` K-15、K-18）。

### 4.3 按意思找（默认开） {#memory-4-3}

- N-37 开不开、用哪个模型，只看 `[find] model`（`find.md` K-5），记忆不另设开关。写完由后台补（`vecs::fill`）：一批 16 段，算法、int8 存法、模型编号都照 `find.md` K-8、K-10；记忆的放 `memory_vecs`，历史的放 `cache/history.db` 的 `history_vecs`（只算 20 字以上的对话）。除 N-19 可确认省去语义检索的寒暄外，问句的向量由调用的人算一次，`lookup`、`turn`、材料包共用 `App` 的 `embedder()`；拿不到就只用按字的结果。逐条算余弦，先过 4.2 第 1 步，所以只算范围里的。
  - **`Recall` 的 `model`、`line` 只有一种拿法**，调 `recall` 的几处都照它，从算问句向量的同一份 `embedder()` 拿：`model` 是 `id()`，没有模型写空串；`line` 从 `floors()` 拿，主动搜（`MemorySource`、N-91 的比对）用 `floor`，没人搜、自己带进去的（`turn`、材料包）用高一些的 `floor_auto`；`floors()` 答 `None`，`line` 就是 `None`。旧对话那一路的 `near_history` 同样，线用 `floor`。理由：你自己搜的，看得到搜出了什么；自己带进去的你没问过，拿错线，不相干的记忆就悄悄进了对话。
- N-38 内置模型就在本机，三级材料都能算。你自己接的向量服务，写了 `local = true` 的才收 `local_only`，`private` 看那个条目的 `max_data`，查询那句话按会话的标记算：都先问 `Embedder::takes`，收不了的不发，那一条只按字找。换了模型：`model` 对不上的行不用，后台重算。
- N-39 默认开。要不要改回默认关，由 `find.md` K-34 的 120 题说；记忆自己的 50 题（P15-D10）在批 4 的门 P15-X21 里跟着跑，两样一起找没比只按字高出 5 个百分点、或者多混进了别的项目（`score_memory.py compare` 退出码 1），门就停在那里查，在报告里写明，不悄悄改默认。理由：照抄原词的题，只按字就能满分，永远证明不了要不要开。

### 4.4 留口 {#memory-4-4}

- 加一路资料、换掉这一路，看 `find.md` K-2 到 K-4：写 `replaces = ["memory"]`，`turn`（N-18）、材料包、`lookup` 就都问你那个；回来的再由这边照 4.2 第 1、4 步滤一遍范围、级别和授权，出错、没赶上 K-4 子截止，在本次剩余总限内改用内置。长期指令、`Updated`、项目卡仍由这边出。
- 重排看 `find.md` K-33。
- 记忆的连线走一跳：打开一条记忆，`links` 给它的出处、被谁替掉（`find.md` K-31），模型顺着再打开就是多跳。
- 要连存的地方也换，自己订 `memory:*` 事件，再用 `memory get` 取正文（M-119）。

**为什么**：`unicode61` 把一整串汉字当一个词，trigram 搜不了两个字（https://sqlite.org/fts5.html ），双字切分已用真的 SQLite 跑过 3000 次随机子串，零不一致（见 `store.md`）。只用严格匹配会零结果：日文多一个助词就搜不到（https://github.com/NousResearch/hermes-agent/issues/157307 ），所以有 `loose`。换个说法、换种语言，只按字就找不到：中文检索按字 17.5、按意思 62.7，数和出处在 `find.md` 2.2 节，所以默认开。没选 tantivy、jieba、sqlite-vec：几万条用不着。

**现有代码**：没有。**套用还是自己写**：FTS5 随 rusqlite 来；切词、合并、算向量用 `find` 的；查找约 280 行、补向量约 80 行（估计）。

**怎么测**（`memory_find.rs`、`memory_vecs.rs`；切词的在 `find_terms.rs`，P15-K03）：正常 `fifty_chinese_questions`（50 题的答案都排第一）、`memory_is_found_by_other_words`、`meaning_alone_must_pass_the_line`、`brought_in_by_meaning_uses_the_higher_line`；出错 `embed_down_falls_back`；断电 `vecs_resume_after_crash`；不许误伤 `named_project_is_included`、`single_char_query_works`、`other_project_not_injected`。

## 5 找回以前的对话和文件 {#memory-5}

**做完是什么样**：问“上次说的门槛是多少”，拿到原话、链接、日期，后来改过的一并说；找不到就说找不到。

**怎么做**

- N-40 索引什么：你和助手的文字（每条消息一行）；压缩摘要（`who = summary`）；交付物、附件、agent 写过的文本文件（名字加前 64 KB）；任务计划的每一版（`plan:<任务>@<版本>`，内容是步骤标题和改的理由）。**不索引**工具输出、思考、注入的话。
- N-41 `history` 存指针和标题（前 80 字），`history_fts` 存切好的词，正文永远从日志和交付物现取。`memory:off` 的会话，内容不进；`task::quiet` 答真的任务（N-115），会话、计划、交付物都不进。
- N-78 **历史索引自己一个文件** `cache/history.db`。要用时 `index::open` 开一条自己的连接（设置照 `runner.md` R-7），用完就关；**不用 `ATTACH`**：挂上去会跟着主库的事务一起锁。没有就建；结构版本对不上、查着报坏了，删掉重建，诊断里记一行（Windows 上别处还开着、删不掉的，下次再删）。备份不带它（`gateway.md` S-99）。重建在后台从日志补，约 0.4 毫秒一条，一年的量约 10 分钟（估计）；这期间记忆照常搜，历史先给补好的。`user_version` 建好是 0，第一遍全补完才写成 1。理由：它一年能长到几 GB，放主库里，每份备份都要带一遍。
- N-42 增量：`logs` 记着每个会话读到第几条，只读新的；一批最多 500 行。接不上的（文件变短了，或者下一条不是第 `seq + 1` 条：日志被抹过），这个会话的行全删，从头读；导进来的长度一变就从头读（N-112）。看哪些：
  - **每次搜之前，只看最近 24 小时动过的**：对话认 `settles.at_ms`，看一眼文件的长度和修改时间；任务的会话不看文件，拿 `attempts.log_seq` 和 `logs.seq` 比，只比没结束、没整理完的任务。第一遍还没补完的，剩下的时间接着补，从新的往旧的补。总共最多 1 秒，由 `ChatSource::ready` 做（`find.md` K-15 第 2 步），没补完的写进回执：`Still reading 3 chats`。
  - `settle` 时补这一个任务、这一个对话的。
  - **开机和每 10 分钟全看一遍**：列一遍会话目录，对话的文件逐个看，任务的会话照上面那样比；Gateway 没开那会儿聊的，这时补上。有新话的对话，`settles` 里也标上没整理（`memory:off` 的不标）。第一遍连早就结束的任务（会话、计划）也补。日志文件不见了，只删索引，不动记忆。
  - 理由：一年二十多万个会话，光挨个看文件就约 1 秒，刚说的话反而搜不到。

```rust
// memory/index.rs
pub fn open(paths: &Paths) -> Result<rusqlite::Connection, DbError>;
pub async fn catch_up(core: &Core, look: Look) -> Result<Caught, ApiError>;
pub enum Look { Recent /* 搜以前 */, One(SessionId), All }   // 每读一份日志以前走一次 core.faults.hit("index.log")
pub struct Caught { pub looked: u32 /* 去看过文件的有几个会话 */, pub added: u32 /* 多了几行 */, pub left: u32 /* 还没补完几个会话 */ }
```

- N-43 旧对话是检索里的另一路，叫 `chats`：`ChatSource` 实现 `FindSource`（`find.md` K-31），`index = false`，和记忆、文件排在一张表里，不再分两段。每条给：原话 80 字上下、项目、日期、引用（`chat:<会话>#<seq>`、`plan:<任务>@<版本>`、`artifact:…`、`file:…`）。`note` 先写它是什么：`user's words | agent's words | summary, not a quote | file | plan`；原话排在摘要前面。这句话后来被更正过（有记忆的出处是它、而且已经 `old`），`note` 再接 `later changed to … [k…]`，两样用 `; ` 隔开。理由：一次搜全部，才排得出先后；分两段各给 5 条，最像的那条可能根本没给出来。
- N-44 打开（`lookup` 的 `open`）：对话给那条加前后各 2 条（一轮算一问一答，默认 `around = 1` 就是前后各一轮）；交付物给路径；计划给那一版的图。正文已抹掉的回 `this text was erased on 2026-12-20`，日期取 `forgotten.jsonl` 里那个 `op` 的 `at_ms`。日志只追加，`(会话, seq)` 就够准，不另核哈希。
- N-45 找不到的说法照 `find.md` K-24：说得出搜了哪几路。`memory:off` 的对话不收，有几个由 `ready` 报，回执里写 `Not searched: 2 private chats`。在写了 `memory:off` 的对话里搜，`memory`、`chats` 两路都答 `memory is off for this chat`，进 `Not searched`，别的照搜。
- N-112 **导入的旧对话**（`base.md` 12.4）和平常的一样进历史索引，这几处不同：
  - `note` 前面多写来路：`imported from ChatGPT; user's words`。命中的带 `external`，搜到它的会话照常记上标记（`find.md` K-19）。
  - **不整理、不抽取，模型一次都不叫**：开头有 `import:` 标签、日志里有 `Ended` 的，全看一遍时在 `settles` 里直接记做完。理由：两千个旧对话就是两千次调用；两年前的习惯现在还算不算，机器不知道。你说“从我以前的 ChatGPT 对话里看看我的习惯”，它用 `lookup` 去翻，要记的照 2.1：拿不出你这次说的原话，偏好就先放着，下次打开时问你一次（N-108）。
  - 又导一次、内容变多了的，整份是重写的，长度一变就从头读，不从上次的位置接（N-42）。
  - 抄一份接着聊的：新说的话照平常整理；旧的那些标着 `external`，`sessions::yours` 不收，抽不出“你说过”。
  - 忘记照旧：`--source chat:im-…` 抹得到，删掉那个对话，索引跟着删。断电：都是现成的路，补到一半接着补。
- 资料库（指一个文件夹给它）搬到 `find.md` 8.1 节：资料不是记忆的一部分，和它绑在一起就得等到第 4 批。这里原来那六条规则撤了，那边是 K-11、K-13、K-14、K-19、K-20、K-24、K-27。

**为什么**：只索引摘要不可靠，细节在摘要里就没了（https://github.com/NousResearch/hermes-agent/issues/24680 ）；工具输出又多又常带密钥，OpenClaw 也不索引（https://raw.githubusercontent.com/openclaw/openclaw/main/docs/concepts/session-search.md ）。

**现有代码**：列会话 `crates/agent-std/src/store/jsonl_log.rs:182-225`；读日志不拿写锁（R-105 同一条路）。**套用还是自己写**：约 400 行（估计）。

**怎么测**（`history_index.rs`、`history_find.rs`）：正常 `history_lives_in_its_own_file`、`old_chats_are_not_looked_at_again`、`running_steps_are_found_without_reading_the_folder`、`chats_from_while_it_was_off_are_picked_up`、`rewritten_log_is_read_from_the_start`、`ended_task_settled_after_restart`、`threshold_in_two_projects`（PT09：同名报告，按时间、项目都分得开）、`quote_vs_summary_marked`、`open_shows_two_either_side`；出错 `not_found_says_what_was_searched`、`chat_with_memory_off_finds_only_files`；`broken_history_file_is_rebuilt_from_logs`；断电 `index_resume_same_rows`；不许误伤 `search_answers_while_rebuilding`、`new_message_found_at_once`、`moved_folder_keeps_memories`。

## 6 忘记 {#memory-6}

**做完是什么样**：说忘掉，几秒内搜不到、带不进来，磁盘上也没有；在这台电脑上恢复旧备份它也回不来；管不了的照实列。

**怎么做**

### 6.1 一条条抹 {#memory-6-1}

`memory forget <编号…> | --source <引用> | --match "<字>"`，`--source` 收 `chat: url: file: conn:`。

1. **列清单**：选中的条目（`noted` 里的也算）连同它们的所有旧版；`uses`、`source` 指着它们的派生记忆，一层层找到底，派生的另有独立出处就留下、只断连线；给过它的会话（`memory_uses`）和它们派出的子会话；索引、向量、候选、失败样本里的副本；含它原文的交付物和步骤输出。你自己跑命令时先给你看，回车确认，`--yes` 跳过。
2. **先记账**：往 `~/.open-agent/forgotten.jsonl` 追加一行 `begin` 并 fsync：`{"v":1,"op":"…","step":"begin","ids":[…],"sources":["<出处的 sha256>"],"chats":[{"session":"…","seqs":[[45,1766371200123]]}],"at_ms":…}`。`sources` 是选中条目的对话出处，加上你点名的出处。`seqs` 每条是序号加那条事件的时刻，两样都对得上才抹：恢复过备份的会话，序号会再用到。没有正文。文件不是换行结尾的，先补一个换行。
3. **删库**：一个事务。先按 `begin` 的 `ids`、`sources` **重新列一遍**：你确认的那会儿，别处可能又从同一句话里抽了一条。多出来的编号、会话、序号先追加一行 `more` 并 fsync，再提交：正文一删就再也找不出它们了。然后删 `memories`、`noted`、两头的 `memory_links`（步骤、交付物指过来的 `uses` 留着，`mark` 清空：只剩编号，N-93 靠它说清谁用过）、全文、向量、`proposals`；结束了的任务，步骤输出里的原文也在这个事务里抹：`task::scrub(tx, run, words)`（R-144），包存的数据一起（N-106）。没结束的任务它不动，提交以前先记一行 `waiting`：哪一号事件、它的时刻、第几个字到第几个字，不写正文；那个任务一结束，`memory::watch` 照着读出来再抹。`memory_uses` 留着，只剩编号，界面显示 `forgotten`。提交以后再删 `cache/history.db` 里的：逐行拿 `ref` 对，整条或去掉 `#` 后面的 sha256 在 `sources` 里的，在 `chats` 里的，行、全文、向量一起删。再调 `find::forget(core, sources)`（`find.md` K-37），`sources` 是这几条的对话出处和你点名的出处：读过的网页、会留底的外面来源也跟着删；没确认的那几个名字照它给的话写进回答。
4. **抹会话**：注入过它的那条，和含它原文的事件（正文短于 12 个字就比整条，否则比连续 12 个字）。经 `session::aside(core, session, f)`（R-142）：停在安全点、关掉、在 `f` 里抹、原来开着的接着跑。`f` 先用 `echoes` 从记下的那几条里读出原文，找出列清单以后又复述它的，一起交给 `Store::erase`；盖住它们的摘要由 `erase` 一起抹（B-158）。抹以前先调 `sessions::forget_typed(home, id, said)`（B-223），`said` 是要抹的这几条里你说的原话：输入历史 `chat-history` 里整条相同的、会话目录里这个会话的标题，一起去掉。抹完把这个会话的历史索引全删，下次从头读。任务会话里它拼在开场话里，抹了连任务说明也没了：R 接上时看到 `Gone`，现拼一份没有它的材料补发，**同一个会话接着做，前面做过的都在**（R-56）。所以在跑的、停着的步骤都当场抹，不用等，也不用重跑。
5. **冲掉旧页**：两个库各 `wal_checkpoint(TRUNCATE)`，有读者挡着就每秒再试，最多 5 秒，不成交给下一轮。
6. `waiting` 空了才追加一行 `done`。回答写明抹了几处、还有哪些在等、哪些管不了。

```rust
fn echoes(log: &[Event], seqs: &[u64]) -> Vec<u64>;  // 从这几条里读出原文，连同复述它的一起回；B-200 抹以前也先调它
```

- N-46 断在哪一步都从 `begin` 重来（`begin` 落盘以后走一次 `core.faults.hit("forget.begun")`，测试在这里断电、插东西）。一个 `op` 最后一行 `begin` 后面没有 `done`，就是没做完；`more` 全都算，`waiting` 只认最后一行（重写时带上上一行里还没抹掉的）。开机先把没做完的重做一遍（`forget::resume`），再收命令；`restore:` 开头的见 6.3。

| 断在 | 留下什么 | 重来时 |
|---|---|---|
| `begin` 只写了半行 | 什么都没动，你也没收到回答 | 半行跳过，等于没说过 |
| `begin` 写了，库没删 | 还搜得到，但不再抽、不再收（N-51、N-73） | 从第 3 步做 |
| `more` 写了，没提交 | 同上，账本里多几个编号 | 同上，多记无害 |
| 库删了，历史索引没删 | 记忆没了，历史里还搜得到那句话 | 照 `begin`、`more` 再删一遍 |
| 索引也删了，会话没抹 | 搜不到了，会话日志里还有 | 库里没有可删的；序号在 `begin`、`more` 里，原文从日志里读 |
| 抹了几个会话 | 每个会话要么抹完、要么没动（B-158） | 抹过的再抹一次没事，接着抹剩下的 |
| 会话抹了，没接上 | 开场话是 `Gone` | R-55 照常接上，R-56 补发一份 |
| 旧页没冲，或 `done` 没写 | 只剩旧页 | 再过一遍，冲掉，补 `done` |

- N-47 **对话被别的终端开着**（`aside` 回 `Locked`）：先把别的做完，它写进 `waiting`，往它的流记 `note("session:<编号>", "erase", {op, seqs})`。那个终端在**下一轮开头**自己抹、原样重开（B-200）；一直没有下一轮的，照旧等它关。`memory::watch` 每 10 分钟看一遍 `waiting`：没人占着的就抹，日志里那几条已经是 `Gone` 的划掉，它的历史索引也删了重读。回答写 `1 open chat still holds it; it will be erased at its next message or when it closes`。
- N-73 **还没抹完的会话不收新记忆**：那句话还在它眼前，会又记一遍。只要它还在某个没做完的 `op` 的 `chats` 里、日志里还不是 `Gone`，`add` 就回 `not saved: this chat is about to drop something you asked to forget; try again next turn`，收工抽取推迟到抹完。
- N-48 **你原来说那句话的对话**里，默认不抹你自己的消息，只从搜索里拿掉、不再抽取；预览里问 `Also erase these words from 2 chats? [y/N]`，或者 `--erase-source`。删整个会话（`session delete`）默认连它抽出来的记忆一起忘，`--keep-memories` 留下。
- N-49 按出处忘记：以它为出处的整条删。另有独立出处的，在清单里单独列，`--keep-supported` 就只去掉这个出处。P 的 `withdraw` 第 4 步调的就是 `--source`，不带这个开关。
- N-50 会话里的 agent 来忘：带得出你的原话（`quote`，核法同 2.1）就真删，10 条以内不再问。清单里要删的超过 10 条（派生的算，旧版不另算），一条不动，变成一条 `command` 待办（`approve::propose`），正文列出每一条的短编号和正文，你点一下就忘；agent 接着做别的。理由：忘掉找不回来，这是少数值得问一次的事。带不出原话的只变 `retired`，不用问，`memory edit <编号> --restore` 能找回；`rule` 和 `preference` 除外，没有原话就不动，回 `not changed: the user did not ask for it`：停掉你定过的一条，和改它一样，要你开口。
- N-51 忘了不等于不许再知道：你以后再说一遍，是新编号、新出处，照记。原来那句话的出处在 `sources` 里，自动抽取、补历史索引写库的那个事务里再对一次，遇到就跳过；没做完的 `op` 里 `chats` 那几条（序号、时刻都对得上）也不索引。补索引写的是另一个库，先拿到它的写锁再读账本：`begin` 总是先落盘、后删索引，所以不是被删掉，就是被跳过。一边忘一边抽漏不进来，日志抹过以后重新索引也不会把它带回来。

- N-106 **包存的也忘。** 第 3 步那个事务里再调一次 `task::scrub_data(tx, words)`（`runner.md` R-202），`words` 就是交给 `task::scrub` 的那份；`waiting` 里的任务结束、补抹它的输出时也再调一次：它跑着的时候可能又写了一份。回答里写 `erased in pack data: shop/last`。重来、恢复备份（6.3）走的是同一步，不另写。理由：人、承诺、价格这些包自己记的东西都放在这张表里，漏了它，你说忘了，搜还搜得出来。
- N-107 **包自己的文件只列出来。** 提交以后调 `task::data_files`，回答里写 `pack files still hold it: ~/.open-agent/pack-data/shop/notes.txt; openagent does not change files a pack wrote. Delete them yourself, or run openagent pack remove shop --purge`；太大没看的另写 `not searched (over 64 MiB): <路径>`。理由：替包改它自己的文件会弄坏它；不说，你以为已经忘干净了。

### 6.2 管得了，管不了 {#memory-6-2}

| 在哪 | 怎么办 |
|---|---|
| 记忆、索引、向量、派生记忆、候选、失败样本 | 删 |
| 大文件摘要的缓存、外部的上下文程序 | 按出处调 `route::forget(app, from)`（M-146），来两遍结果一样 |
| 读过的网页的索引、会留底的外面来源 | 按出处调 `find::forget(core, from)`（`find.md` K-37），来两遍结果一样；没确认的说出名字 |
| 你指的文件夹、项目里的文档 | 不动：文件是你的，删了文件索引自己跟着没；不想让它搜，`openagent lookup folder remove`，或者 `openagent allow withdraw <路径>` |
| `chat-history`（按上箭头翻得到的你敲过的话）、会话目录里的标题 | 抹那几条以前先去掉（6.1 第 4 步）；你自己的话默认不抹，它也留着（N-48） |
| 会话日志里注入过的、复述原文的、盖住它们的摘要、子会话 | 抹成 `Gone`；在跑的步骤也当场抹，接着原来的会话做（6.1 第 4 步） |
| 步骤输出 | 结束了的任务抹掉，那一步以后不沿用；没结束的列出来（`still running: r5d…; its finished steps will be cleaned when it ends`），结束时自动再抹一次 |
| 包存在 `pack_data` 表里的，规则的小本子也在里面 | 含那几个字的换成 `[erased]`（N-106） |
| 包写在 `pack-data/` 里的文件 | 列出来，不替你改（N-107）；`host/` 里是程序和浏览器的登录，不看 |
| 交付物、你工作区里的文件、git 历史 | 列出来，不替你删 |
| `backups/` 里的旧备份 | 列出是哪几个、几号到期；要马上删 `openagent backup delete`。恢复时有 6.3 |
| 你导出的文件、已发出的消息；模型、向量服务商的留底 | 管不了。列出发过哪些、发给过哪几家 |
| 系统快照、Time Machine、固态盘没回收的块 | 管不了 |
| 换了说法的意思 | 找不全，照实说 |

### 6.3 恢复备份 {#memory-6-3}

- N-52 `forgotten.jsonl` **不搬走，也不被备份里那份换掉**（`gateway.md` S-127）：S 只把备份里本机没有的行追加进来，再追加一行 `{"op":"restore:<备份时刻>","step":"begin"}`，才调 `memory::reapply(core)`。`reapply` 先调 `forget::resume`；有没做完的 `restore:` 行，就先删掉 `cache/history.db`（它记的是换掉以前的日志），再把**所有** `op`（有没有 `done` 都算）的第 3 到 5 步对恢复出来的库和会话重做一遍，最后补上这一行的 `done`。第 3 步照样重新列一遍：这时原文又回来了，忘记以前就删掉、现在又恢复出来的会话也找得到。`waiting` 这时每一行都算，不只最后一行：后来抹过的步骤输出，备份里又回来了，而库里已经没有原文可找。全部做完才开门收命令，历史索引也在这之后才从头补。备份比忘记早，也回不来。
- N-74 断在恢复的哪一步：

| 断在 | 重来时 |
|---|---|
| 备份里的行追加到一半 | `restoring.json` 还在，S 再追加一遍；已经有的行跳过，本机的行一条不少 |
| 行齐了，`restore:` 那行还没写 | S 补上这一行，再调 `reapply`（S-103 ⑥） |
| `reapply` 做到第 3 个 `op` | 开机（R-85 ⑥）见到没有 `done` 的 `restore:` 行，**整份从头重做**，不看各个 `op` 有没有 `done`：那些 `done` 说的是换掉以前的库 |
| 全做完，`done` 没写 | 再做一遍，结果一样 |

- N-53 这个文件不自动清。它坏了一行就跳过那一行并报出来；整个没了，而备份里有这个文件、或者本机库里有 `forgotten` 事件（N-77），恢复备份前提示 `the list of forgotten items is missing; forgotten items in this backup may come back`：文字由 `memory::missing_list` 给，`restore` 命令打印，不挡恢复。新电脑（没有 `forgotten.jsonl`；库也没有，或者库里一条记忆、一行 `forgotten` 事件都没有），不管备份里有没有名单，换成另一句：`anything you forgot after this backup (2026-12-21 03:00) will come back`，时刻是备份的。理由：备份以后才忘的，只有原来那台电脑的名单里有。老电脑上从没记过东西的，和新电脑分不出来，也会看到这一句：没忘过就什么都不会回来，多说一句不碍事，不说就可能漏掉真忘过的。本机有记忆、备份和库里都没有忘过的痕迹，就是从没忘过，不提示。

**为什么**：FTS5 不开 `secure-delete`，别人能 “trivially reconstruct the contents of deleted FTS5 table rows”（https://sqlite.org/fts5.html ），三步少一步都搜得到原词（`store.md` 跑过）。只删原文、不删派生，约两成能找回来（https://arxiv.org/abs/2606.10062 ）；按依赖把派生的一起删就找不回来（https://arxiv.org/abs/2610.31366 ），所以有 `uses`。账本放库外面：库会被旧备份整个换掉。没选“加密后删钥匙”：全文索引和会话里还是明文。没选“改写旧备份”：改坏了连备份都没了。

**现有代码**：旧规格按标签擦（`docs/04-spec/15-phase3.md:318-341`），一二期的标签是空的，用不上；关会话再擦照 `docs/03-adr/0015-storage-jsonl-per-session-blobs-erasure.md:71-84`。**套用还是自己写**：`forget.rs` 约 350 行、`reapply.rs` 约 120 行（估计）。

**怎么测**（`memory_forget.rs`、`memory_forget_wait.rs`、`crash_memory_forget.rs`、`memory_reapply.rs`）：正常 `forgotten_word_in_no_file`（埋一个独特的词，抽取、派生、注入、压缩、子会话都走一遍，带 `--erase-source` 忘记后在整个 `~/.open-agent/` 里按字节搜，只许在 `backups/` 里有；这一例不对外发东西，发过的那行账留着，见 `ended_output_scrubbed_and_sent_action_row_stays`）；`forget_in_running_step_keeps_its_work`、`rework_after_erase_gets_task_text_again`、`forgetting_many_from_a_chat_waits_for_one_click`、`open_chat_erased_at_next_message`；出错 `locked_chat_erased_later`、`open_chat_does_not_save_it_again`、`extracted_while_confirming_is_also_removed`、`repeated_after_listing_is_also_erased`、`output_of_running_task_scrubbed_when_it_ends`、`reindex_skips_what_is_being_forgotten`；断电 `crash_at_each_step_then_done`（上表每行一例），`memory_reapply.rs` 里 `restore_old_backup_stays_forgotten`、`restored_output_scrubbed_from_old_waiting_lines`、`history_is_rebuilt_after_a_restore`、`restore_crash_midway_still_forgets_everything`（N-74 每行一例）；不许误伤 `other_memories_untouched`、`ten_from_a_chat_go_at_once`、`other_chats_still_save_while_one_is_erased`、`reused_seq_after_restore_untouched`、`user_can_teach_again`、`keep_supported_keeps_fact`。

## 7 项目和接着干 {#memory-7}

**做完是什么样**：项目不用先建。第二天在新对话里说“继续”，它说清上次到哪、哪些变了，只重做受影响的，交一份写明差异和缺口的新报告。改了一个数，当场说清哪几份旧活用过它。以前一整场讨论说了什么、定了什么、交过哪几版，能一次列出来。

**怎么做**

### 7.1 项目 {#memory-7-1}

- N-54 一个工作目录（git 的副本算主目录）第一次有任务或项目记忆时，自动成为项目，名字是目录名，重名加上级目录名（`y/web`）；`project::find(rd, x)` 收名字、编号或目录，答 `(编号, 名字)`，费用、停止、交付物那几条命令写 `project:<名字>` 都靠它；目录搬了用 `project edit --root`（N-80）。家目录、`/`、临时目录、数据目录里头的（手机聊天自己那间，`connect.md` C-132）不算；除了 `/` 都从 `Paths` 取。认副本不跑 `git`：`<目录>/.git` 是文件的，照它的 `gitdir:` 和那边的 `commondir` 找到主目录；`of` 在事务里只读这两个小文件，别的都不读。没有目录的项目：`openagent project add "<名字>"`，同名的回 `conflict`；用 `openagent --project <名字>` 或对话里 `/project <名字>` 切过去。
- N-80 **搬家** `project edit --root <新位置>`：跟着目录走的一次都换掉，搬以前的事搬完照样能接着做、能撤回。
  - **一个事务里**，旧目录自己和它下面的都换：`projects.root`（自动建的子项目也在内）；`task::rebase`（R-158：全部任务，做完的也换，以后还能重开、继续）；`memory_links` 的 `file:`；定时规则 `trigger::moved`（`auto.md` W-118）、岗位和团队 `agent::moved`（`team.md` A-84）、手机上的聊天 `channel::moved`（`connect.md` C-132）。参数都是 `(tx, 旧, 新)`。原来没有目录的项目，只写 `projects.root`。旧位置记进 `project:<编号>` 流的 `moved` 事件。理由：漏换哪一样，哪一样以后就停着；漏了 `file:`，说“继续”时每个文件都像是删了。
  - **提交以后**调 `save::moved(paths, 旧, 新)`（`act.md` P-76），存档点也挪过去，搬家以前的改动照样能撤。挪不成只记一条，不算搬家失败；同一条命令再敲一次会补，旧位置从那条 `moved` 事件里取。
  - 不用先停：在跑的那一步停在安全点，换到新目录接着做（R-158）；因为目录不见而排着的（原因 `folder`）自己接着做，做过的不重做。想先停的，搬以前 `openagent stop project:<名>`，搬完 `openagent resume project:<名>`。
  - 新位置已经自动成了另一个项目的（你在那里先开过工）：它还没有记忆，就让出目录、关掉；有记忆就回 `conflict`：`/a/c is already project "c" (3 memories). To use this folder anyway, first run: openagent project edit c --root <another folder>`。
  - 你自己敲的从不问。会话来搬的，两样有一样成立就直接做：旧位置和新位置**都**在它自己能写的范围里；你在这个对话里写过新位置（照命令里敲的样子或者全路径，逐字找得到，核法同 `auto.md` W-116）。都不成立，一样都不动，变成一条待办（`approve::propose`）：`Move project "acme" from /a/b to /a/x`。理由：能写哪里是跟着目录走的，只看新位置，网页里一句话就能让会话把别的项目整个拉进它自己的目录。
  - 授权、信任、钥匙按目录记在文件里，不跟着搬，在新位置第一次用到各再问一次；流程范围的授权（`flow:`）不受影响。旧位置还留着的，回话里各说一句，不替你改：
    - `config.toml still has [workspace."/a/b"]; rename it to [workspace."/a/x"] to keep those rules.` 那段里可能写着 `hide`，悄悄不生效就露出来了。
    - `/a/b is still trusted and has 2 standing permissions. To withdraw them: remove "/a/b" from [trust] projects in config.toml; openagent allow revoke g1; openagent allow revoke g2`。只有一样的只说那一样。不收的话，以后放到旧路径上的东西直接算可信。
- N-55 `spec` 是 JSON：`goal background constraints[] scope{in,out} owner members[]`。别的（决定、事实、未决、失败、证据、交付物）都是 `project:` 范围的记忆，所以按版本写、冲突看得见，N-11、N-12 一样管用。`project edit { id, base, set }`，`base` 不是现在的 `version` → `conflict`，带现在的全文。
- N-56 `project::brief(rd, id, about) -> Brief`：每次现算，不存，所以不会过时。次序：目标、背景、范围（做什么、不做什么）、约束、决定（带理由）、和 `about` 最像的事实、未决、失败和教训、最新交付物的编号；没写的跳过。1500 token 封顶，前四样先保住；背景超过 300 token 的截到 300，后面接 ` … (full text: openagent project get <项目名>)`。理由：记了“不做什么”，干活的却看不到，就会做到范围外面去。隐私对话、临时对话派出去的（`task::quiet`，N-115）不算在里面。
- N-57 共享的只有条目和引用，**不抄对话、不抄输出**；密钥过 N-9。谁写的在 `by`。

### 7.2 “继续” {#memory-7-2}

`project resume { project?, run?, updates?, go?, keep? }`，`Lane::Slow`。对话里的 agent 调它：先不带 `go` 看一遍，用一两句话告诉你，接着带 `go` 做，不停下来问。

1. **定位**：先看你自己交的，包括在对话里交的（`created` 的 `by` 是 `user:…`，或者 `runs.chat_session` 有值）：当前项目最近一个没做完的，没有就最近做完的（`task::quiet` 的跳过，除非你点了它的编号或名字）。一个都没有，才照同样的次序看规则、岗位开的。理由：有了每天的规则，项目里最新的任务几乎总是规则开的，你说“继续”指的是你昨天那件。规则到点自己来接的带着 `run`，不用找。说了别的名字就按 4.2 找。有几个都像，选最新的，说明另外几个。从来没有任务、都在对话里做的：给出最近一个对话的 `episode`、链接和最后一段回答，核一遍它改过的文件，就在本对话接着做，后面几步不用。
2. **核出处**（主模型一次不叫）：取还有效的步骤的 `uses`，去重，最多 200 个，同时 8 个，每个 10 秒，总共 60 秒。

| 出处 | 怎么算没变 |
|---|---|
| `file:` | 哈希一样 |
| `url:` | 重新抓，`net::text::page` 取出正文（`tools.md` T-28），哈希一样；不一样的照表下面那段 |
| `conn:` | `connect::version(core, conn, object)`（C-110）一样；回 `None` 是说不清，算没变，写进缺口 |
| `k…` | 还活着、没过期；被更正过、停用了、忘掉了，算变了 |
| 任何 | 你收回的（`withdrawn`）：算变了，要重做。来源没了（404、410、文件删了）：不重做，照 N-95。超时、5xx：不知道，算没变，写进缺口 `could not check` |

   **网页变了的**：记下的原句（`Source.quotes`）有一句用 `net::text::locate` 找不到，就是变了，不问。都还在的、没记原句的：把两边不一样的那几行（原样；哪边超过 1 万字就不问，算变了：截掉的那半里可能正好是新的）和用了它的模型步骤的输出，给 `[roles] small` 问一次“会不会改变这个结果”，一个出处一次，同时 8 个；问不了的、没有模型步骤用它的，算变了。那一步的材料小模型收不了的（只留本机，`route.md` M-25），不发，算问不了。钱照 `ledger.md` L-20 记在这个任务上。理由：原句还在，只说明引到的没变；旁边没引到的那档价变了，不问就天天说没变。一页问一次不到一分钱，比重做便宜得多。
   **判的是出处，不是步骤**：几步用了同一个网址，各自记的原句合在一起找，有一句不在就是变了。`tool` 步骤自己的输出就是那页正文，不拿它问。理由：真网页每一页都有当天日期、库存、推荐栏，按步骤判，取网页的那一步天天都“变了”。
3. **找受影响的**：依据变了的步骤，加上 `updates` 里你点名要改的（“更新这两家”“甲公司的数字错了，应该是…”，后者先按 2.2 更正）。规则到点来接的（`look` 是真，`auto.md` W-124），只读的 `tool` 步骤全算在内，发 `release{Retry, keep: true}`（`flow.md` F-129）：重跑那一刻才碰到 404、超时、5xx，或者别的没做成，就用昨天那份，记进缺口，不算失败。三种例外：
   - 自己的出处在第 2 步全核到了、**都没变的，不重跑**，昨天的输出和版本留着。没有出处的（列清单的那种，只有重跑才看得见多了一家）、有一个没核到的，照常重跑。理由：重跑出来的正文里日期那一行变了，下游按字节比就全变了，20 家天天照全价再核一遍。
   - 判成没了的（N-95），不重跑。
   - 你收回的，照常重做，`keep` 是假。
   第 2 步抓下来的只拿来比，不交给步骤：没变的一天只抓一遍，判成变了的那几家由步骤自己再抓一遍。理由：多抓的只有变了的几页；拿它顶替工具的结果，就要另写一条路去补来源记录、标记和会话日志。
   下游不用我们算，交给 F-78。
4. **看一眼的回答**：`changed`（哪个出处、从什么变成什么）、`redo`（步骤和理由）、`kept`（几步不动）、`open`（没做完的、没答的）、`expired`（过期的授权、作废的批准）、`gone`（来源没了、留着旧结果的，N-95）、`affected`（别的任务里用了旧数的，N-94）、大概多少钱。
5. **动手**：一个事务里对**原来那个任务**依次做：`approve::void_open(tx, Some(run), "resumed")`，把没答的、答了没用上的待办作废；`Patch`（新增、改掉的项，再加上一回因为钱紧改过的 `when`、`tries`，改回原来的：`thrift:<任务>` 流里、最后一条 `resumed` 以后记的那几条，`runner.md` R-147；现在的值已经不是它当时写的 `set`，就是后来有人改过，不动；同一步同一个键记了几条的，从最后一条往前一条条改。`when` 改回来，被跳过的那步自己重来，`flow.md` F-78 第 2 行）；依据变了的步骤，按它现在的阶段办，话都一样：`Only this changed: …. Keep the rest of your earlier result.`

| 现在 | 怎么办 |
|---|---|
| `done failed canceled held waiting` | `release{Rework}`，接着它原来的会话改；会话不在了 F 会自己当 `Retry` |
| `pending skipped` | 不发，开工时自然读到新的 |
| `running checking stopping` | 发 `task note`，不打断；做完的那次已经算上新的 |

   没受影响、但正等着刚作废的那条待办的，不能干等：`approve::void_open` 在同一个事务里就让它们重来，会重新问（`ledger.md` L-111）；会话停在批准上的，工人照 R-60 按 `(session, of)` 再建一条。任务自己回到 `active`（F-30），没变的步骤连同版本和引用原样留着。上限调 `budget::reopen(tx, run)`（`ledger.md` L-29），改成已花的加一整份（写了 2.00、花了 1.90，就是 3.90），不按重做了几步细算：算少了做到一半又来问你，算多了有 80% 提醒和总停管着。
6. **重新确认**：旧批准一概不沿用，靠的是第 5 步那次作废：`release{Rework}` 不加代，不作废的话 L-47 会拿两个月前的批准直接发出去。过期的授权在第 4 步就列出来，给一条续期的命令，不等做到一半才问。
7. **写差异**：`project::delta(run, from_revision)` 由代码出四段，存成交付物 `changes.md`，也放进最后汇总那步的材料（`route/brief.rs` 给最外层没有下游的 agent 步骤拼材料那一刻才算，这时别的步骤都停稳了；内容没变，交付物不出新版）：`Changed`、`Corrected`、`Unchanged (kept from v1)`、`Gaps`（从哪来见 N-110）。汇总那步的验收里自动加一条 `{ use = "mentions", all = ["Changed", "Corrected", "Unchanged", "Gaps"] }`（V），跟着第 5 步的补丁一起加；核出处时就看出有变、或者你点了名的才加：规则到点只是重跑一遍看看的，加了就要把昨天的报告重验一遍，没变的一天也得花钱。
8. **收尾**：做完后，这些步骤名下的 `open` 条目，解决了的由 agent 用 `memory edit <编号> --done "<怎么解决的>"` 关掉；还开着的必须出现在 `Gaps`。

- N-58 原任务的事件已经被清理掉的：改成新任务，旧交付物、简报和有效的事实当材料，并说明 `the earlier task was cleaned up; every step runs again`。
- N-59 第 5 步按 `request_id` 去重。两个对话同时说“继续”：后一个看的时候（第 4 步）那几步还是做完的，动手时已经在重做，说明别人先动了手，就不算可发的；它的 `Patch` 因为 `base` 过时撞了，或者一条可发的都没有，才整次不落，回 `already being redone in r5d…`。
- N-110 **缺口记在哪。** 第 5 步那个事务里 `note("resume:<任务>", "resumed", {revision, look, gone, unchecked})`：第 2 步判成没了的、没核到的，各写出处和步骤。`project::delta` 读这个任务最后一条，再加上那以后 `reported` 里 `next` 是 `Done` 又带着 `fail` 的步骤（F-129，用的是旧结果），一步一行，两样都有的只写后一种；没核到、可这一步那以后重跑成了的（`reported` 里 `next` 是 `Done`、不带 `fail`）不写，它交的已经是今天的，写了就把真缺口埋掉：没了的照 N-95；没核到的 `could not check: <出处>`；没跑成的 `could not check: <步骤>: <原话第一行>; kept the result of <那份是哪天做成的>`。断在哪都从库里重拼，一样。理由：表是汇总那步写的，它自己不知道哪家用的是昨天的数。
- N-103 **`updates` 怎么写。** 一串短句，每条是 `<哪一个>` 或 `<哪一个>: <要改什么>`，第一个冒号加空格以前是“哪一个”。命令行是 `--update "<同样的字>"`，可以写几次。
  - “哪一个”依次对：步骤的路径（`research-7`、`summary`）；`map` 那一项的值，值是对象的，看它的 `name`、`title`、`id`（`甲`、`Acme`）。去掉首尾空白，不分大小写，要整个相等。对上一项，就是这一项里的步骤都重来：`tool` 步骤 `release{Retry}`，`agent` 步骤 `release{Rework}`，话是 `Only this changed: <要改什么>. Keep the rest of your earlier result.`；没写要改什么的，话是 `The user asked to do this one again: its source may have changed. Read it again; keep what is still right.`。
  - 对不上、对上两个的，整次不动，`bad_request`，一次列全：`no step or item called "戊". Steps: research, summary. Items of research: 甲, 乙, 丙 and 17 more. To add an item, change its list with task patch`；`"Acme" matches 2 items: research-3, research-9; use the path`。
  - 它只管重做已有的。要纠正一个数，先 `memory edit`（2.2）；要加一家，改那个 `map` 的清单（`flow.md` F-124）。
  - 规则到点接着上一次做（`again = "last"`，`auto.md` W-124）不带 `updates`：谁变了由核出处、再由只读的工具步骤看出来。你白天点名重做过的，第二天照样接着它。
  - 理由：只写“更新这两家”，模型一次写公司名、一次写步骤编号，对不上的那次悄悄什么都不做。

- N-95 **来源没了，昨天的结果留着**。404、410、文件删了的：那一步不重做，规则到点来接的也一样（它是只读的工具也不重跑），输出、版本、引用一个字不动；列进 `gone`，`changes.md` 的 `Gaps` 里写 `source gone: <出处>; kept the result of 2026-12-21 (research-7). To look for another source: openagent project resume --run r5d… --update "research-7: find another source, <出处> is gone" --go`。你点了名（`updates`）才重做，给那一步的话末尾加一句 `If you find no other source, keep your earlier result and say so.`。同一步还有别的依据真的变了，照常重做，话里写明哪个来源没了。只没了来源、别的都没变：什么都不重做，不出新版，回答里说一声。只有你收回的一定重做：收回就是不许再用。
  - 理由：页面删了再查一遍，多半什么都找不到，昨天查好的就被换成“没找到”，越更新越少。

```rust
// project/resume.rs；命令、规则（auto.md W-125）、工具都调它
#[derive(Default)] pub struct Resume { pub project: Option<String>, pub run: Option<String>, pub updates: Vec<String>, pub go: bool, pub keep: bool,
    pub look: bool /* 规则到点来接的，命令里没有 */, pub id: String /* 信封编号，N-59 靠它去重；空 = 不去重 */ }
pub type Also = Box<dyn FnOnce(&mut Tx, &Went) -> Result<(), DbError> + Send>;
#[derive(Default)] pub struct Went { pub run: Option<String>, pub fresh: bool /* N-58 开了新任务 */, pub changed: Vec<Moved>, pub redo: Vec<Redo>, pub kept: u32, pub gone: Vec<Gap>, pub unchecked: Vec<Gap>,
    pub open: Vec<String>, pub expired: Vec<String>, pub affected: Vec<Used>, pub about_usd: Option<f64>, pub others: Vec<(String, String)> /* 编号、标题 */, pub chat: Option<Last> /* 只在对话里做过事的 */, pub note: Option<String> }
pub struct Redo { pub path: String, pub why: String }   pub struct Last { pub at: String /* chat:… */, pub episode: String, pub said: String, pub changed: Vec<PathBuf> }
```

  动了手的回答只从 `resumed` 那条事件拼（`run redo kept gone unchecked`）：断在提交以后，同一个编号再来，拿到的逐字一样。

### 7.3 两天走一遍（PT08） {#memory-7-3}

| 时候 | 你说 | 发生什么 |
|---|---|---|
| 第一天 | “调研这 20 家公司，做张对比表” | 目录成为项目；任务里 `map` 20 项。每项收工写事实，连 `source`（网址、原句）和 `uses`；报告是 `p… v1` |
| 当晚 | “丙公司的收入不对，是 4200 万” | `edit` 换新版，依据是 `said`；`uses` 反查到 `research-3`、`summary`、`p… v1`，回答提醒这份报告用的是旧数。关掉对话，`settle` 收好 |
| 第二天，新对话 | “继续，甲和乙有新财报” | 项目卡已在。`resume`：核 61 个出处，1 个网页真的变了（丁）；`updates` 两家；丙已更正。回答：重做 4 家和汇总，16 家不动 |
| | | `go`，`updates` 是 `["甲", "乙"]`：甲乙丙丁那四项重来（N-103），汇总由 F 自动作废重做 |
| 做完 | | 报告 `v2` 加 `changes.md`：变化、更正、16 家未变（引用照旧）、缺口（两家没公布现金流）。`v1` 还在 |

### 7.4 旧数还在谁那里 {#memory-7-4}

- N-93 **改了一个事实，当场说清谁用了旧的**。换版（`edit`、N-12 ④、N-91 的取代）、停用、忘记，都算失效；过了期的不等人改，由 N-94 现算。`affected::of(core, ids) -> Result<Vec<Used>, ApiError>`，`Used { run, title, path, artifact, old, now }`（后三个是交付物和它的版本、失效的那条、现在的那条，没有就空着）：
  1. 起点是失效的编号，连同它更早的版本；沿 `memory_links` 反着走 `uses`，走到派生记忆就接着走，看过的不再看，最多 2000 个。
  2. 没整理完的任务还没有连线：看 `memory_uses`（不算 `off`）里给过它的会话是哪一步。
  3. 只留现在还算数的步骤、交付物的最新一版（和 7.2 第 2 步同一个判断）。

  回答末尾一个任务一行，最多 10 行，再多写 `and 4 more: openagent project resume`；没人用过，一个字不多：

```text
Used by finished work:
- r5d… "20 companies": research-3, summary; report.md v1
- r61… "Q4 totals": totals
Redo only these: openagent project resume --run r5d… --go
                 openagent project resume --run r61… --go
```

  工具里叫的，最后几行写成 `To redo only these: action "resume", run=r5d…, go=true`。只说，不自己重做：要花钱，那份报告也可能已经发出去了。更正先提交，再算这一段：算不出来只少这几行，更正照样在，N-94 那里还看得到。
  - **`uses` 要跟着换**：一步重做完，`settle` 把它的 `uses` 整组换成这一次的，不是往上加；不然改对了的报告永远显示用了旧数。
  - 理由：你改了丙公司的收入，上周那份报告、另一个任务的汇总也用了旧数，光靠说“继续”查不到它们。
- N-94 **没处理完就一直看得见**。不另记一张单子，每次现算：这个项目里还算数的步骤，`uses` 指着换过版、停用、忘掉、过了期的编号，`mark` 里又没有 `kept` 的。给两处：项目卡多一段 `out of date: r5d… 20 companies (2 steps), r61… Q4 totals (1 step)`，最多 3 个任务，再多写 `and 2 more`；`project resume` 不带 `go` 时的 `affected`，一个任务一行，写明是哪条、旧字和新字、重做的写法。重做完，连线换了，它自己就没了。
  - **不用改的**：`project resume --run r5d… --keep`（工具里是 `keep: true`）给那几条连线的 `mark` 记上 `{"kept": "<现在的编号，没有写 gone>"}`，以后不再提；那个事实以后又换了一版，编号对不上，会再提一次。
  - 理由：你当时不一定想重做；只说一次，过两天谁都忘了那份报告是旧的。

### 7.5 回头看一整场对话 {#memory-7-5}

- N-96 打开 `chat:<会话>`，**不带条号**，给那一场的目录（带条号的照第 5 节，给那条和前后各 2 条）。`outline::of(core, session, after) -> Result<Reply, ApiError>`，不调模型，先补这一个会话的索引（N-42 的 `One`），再从历史索引、`memories`、`artifacts` 里拼：

```text
chat:c81… "向量库三选一", 2026-12-02 to 2026-12-03, project acme, 63 turns
Decided:
- [k3fa…] 用甲库：不想多装服务 (#41); later changed to 用乙库 [k77b…] on 2026-12-10
Open:
- [k9b2…] 乙库怎么备份 (#57)
Delivered:
- compare.md v1 (2026-12-02), v2 (2026-12-03); newest is v4, not from this chat
Plans:
- plan:r5d…@1, plan:r5d…@2
Turns:
- #3 you: 比一下这三个向量库，重点看删得干不干净 | answer: 三个都试了，先说结论……
23 more turns; open chat:c81…@163 for more
```

  - `Turns` 一轮一行：你那句和答复各取前 80 个字，`#` 是你那句的条号，一页 40 轮，从头往后；`chat:<会话>@<条号>` 是从那条以后接着列，后面几页只有 `Turns`。`Decided`、`Open` 是在这一场里记下的，或者出处在这一场的，连同已经换过版的：`decision fact` 和登记的种类进前一段，`open` 进后一段。`Delivered`、`Plans` 是这个会话和它派出去的任务交的、排的。没有的段不写；抹掉了的那几条没有。
  - 这个会话不进记忆的（2.4）：`memory is off for chat:c81…, so there is no outline`；没有这个会话：`no chat with id 'c81…'`。谁能开，和带条号的同一道检查（N-35）。
  - 主动搜出来的，同一场有两条以上，排在最前的那条 `note` 末尾接 `whole chat: chat:c81…`，它才知道有整场可看。
  - 理由：“和那次比还漏了什么”要拿整场去对，一段段翻会翻漏。由代码列，不叫模型总结：总结漏掉的，正是要找的那几点。

**为什么**：图已经会只作废下游，做完的任务也能重开，我们只补“外面的东西变没变”，不另造增量引擎。没选“把上次的摘要给模型看着办”：它分不清哪条过期。要比原句：网页的广告和日期天天变，只比哈希等于每次全部重做。

**现有代码**：没有。**套用还是自己写**：抓网页、转文字用 T 的函数；`project/` 约 900 行（估计）。

**怎么测**（`project_store.rs`、`project_check.rs`、`project_resume.rs`、`crash_resume.rs`）：正常 `resume_redoes_only_affected`（20 项里 4 项加汇总重跑，16 项的调用次数是 0）、`resume_with_one_step_running_updates_both`、`delta_has_four_parts`；`correction_names_the_work_that_used_it`、`out_of_date_stays_on_the_project_card`、`gone_source_keeps_yesterdays_result`、`whole_chat_lists_turns_decisions_and_versions`；出错 `site_down_goes_to_gaps`、`stale_base_shows_current`、`old_yes_is_not_used_after_resume`、`second_resume_changes_nothing`；`moving_a_project_takes_its_open_tasks_along`、`moving_a_project_takes_its_rules_and_roles_along`、`undo_still_works_after_the_move`、`session_cannot_pull_another_project_into_its_folder`；断电 `resume_go_twice_patches_once`、`correction_stands_when_cut_before_the_answer`；不许误伤 `unused_fact_adds_no_lines`、`new_folder_used_before_the_move_gives_way`、`page_ad_change_is_unchanged`、`new_folder_needs_no_setup`、`resume_asks_nothing`、`unaffected_waiting_step_asks_again`。

## 8 从结果里学 {#memory-8}

**做完是什么样**：同一类错犯了三次，它自己写出一个改法，在副本里重放证明有用，请你点一次头；上线后变差自动退回。做成三次的活，问你一次：存成流程，还是写成技能；没选以前不花钱。

**怎么做**

### 8.1 存样本、归类 {#memory-8-1}

- N-60 `settle` 给每个最后没成的步骤、每次你打回的结果存一份样本：交付物 `case-….json`（标保留，最多 1 MiB）：用途、材料包、配置版本 `config_pin`、没过的那次尝试开工前的存档点（`attempts.plan.since`，`runner.md` R-129；对话里的取那一轮以前最近的一点）、用到的工具、验收项和验收器写的 `note` 原文（为什么没过）、你打回时的话。`failure` 记忆指向它。没过的结论从 `verify::last(rd, run, path)` 拿，不重验。存好样本就调 `save::hold`（`act.md` P-119），把那个存档点留住：平常的 14 天就并掉了，凑够三次要等 30 天。没有存档点的照样存样本，那一格空着。
- N-75 每份样本同时是一份**待收的样本**，`memory learned list` 看得到：材料、期望、错在哪。你点一下 `openagent memory learned keep <编号>`，才照 N-71 的格式写进当前项目的 `evals/`；不点就只留在本机给 8.2 用。敏感的不外发：`private` 的在列表里只有一行名字和 `kept on this computer only`，不导出，`local_only` 的连样本都不存。理由：该不该当考题只有你知道，攒材料不该靠你记着。
- N-87 **你说一句“这里不对”，也收一份**：`openagent memory learned add <任务|会话#条> "<哪里不对>"`；网页上每条结果、每句回答旁边有 `Not right`，点了让你写一句，不写也收；手机上在任务的结果底下（走 `Notice.ways`，`connect.md` C-131；没按钮的渠道不为它多写一行）。那份结果送过渠道的，收下样本的同一个事务里调 `channel::not_right(tx, run)`，回执上记一笔（手机上那个按钮发的也是这条命令），`task show` 就写着你说过不对（`runner.md` R-227）。没写哪里不对的，样本里记 `no reason given`；同一处再说一次，补进同一份，不多一份。收的东西和 N-60 一样，归在“你”那一类。你没打回、而是直接改了结果的（`task release --done` 带了新的，R-24 的命令），改前改后两份都收，改后的当期望。理由：最值钱的错例是你当场看出来的那些；只收打回的，随口一句“不对”就白说了。
- N-61 归类由代码做，`topic = 类 + 用途 + 验收项或工具名`：

| 类 | 从哪看 | 拿来改什么 |
|---|---|---|
| `model` | `bad_output stuck too_long refused` | 提示词、选择规则 |
| `tool` | `tool missing_cap` | 技能 |
| `check` | 验收没过，按验收项 | 技能、提示词、流程 |
| `you` | 你打回、你改了结果 | 技能、提示词 |
| `input` | `bad_input` | 提示词 |
| 不学 | `transient timeout overloaded quota auth billing denied env crash` | 归运维和权限，只计数 |

- N-97 **做成三次，问你一次：存成流程，还是写成技能。** 任务做完、必需的验收全过，`way::alike(rd, run)`（`route.md` M-172）数到第 3 个（`[memory] keep_after`，写 `false` 就从不问），收工整理时提一条命令待办（`approve::propose`，`ledger.md` L-114）：标题 `You have done "<任务标题>" 3 times. Keep the way it is done?`；`do` 是 `Save it as a flow: it runs by itself`，命令 `flow new --from <编号>`；`skill` 是 `Write it down as a skill: used next time you ask for something similar`，命令 `memory learned new --from <编号>`；`drop` 是 `No thanks`；`due_ms` 是 7 天，没理就当不要；`quiet` 是真，只在提的时候说这一次，第 1、3 天不再提醒（L-114）：每种重复的活都来一遍，一件小事说三次就烦了。
  - 同一个项目、同一种用途只问一次：同一个事务里往这个任务的记录流写一条 `flow_hint`（M-38 那一种），查得到就不再问。三次里有带 `local_only` 的，没有 `skill` 那一项。
  - **没选以前不出候选、不重放、不花钱。** 选了流程，照 `auto.md` W-73 出一份草稿。选了技能，`topic = did:<用途>` 当场到期，照 N-63 问一次，`kind` 只收 `skill`；样本换成这三次的过程：目标、每步的标题、用过的工具、记下的 `method`、返工时验收器写的 `note`，每次最多 8 KB。
  - 重放照 N-65，没有失败样本。过线改成两条：原来成的一个都没坏；花费不超过原来的。点头那句写 `kept 5 of 5, cost -22%`。
  - 断电：待办和 `flow_hint` 一起提交；点了以后照 L-115，只执行一次。
  - 理由：流程给到点自己跑的，技能给换了题目还照着做的，只有你知道要哪种。
- N-62 出候选有三个由头：同一 `topic` 的失败 30 天内第 3 次；同一种活做成三次、你选了写成技能（N-97）；你说 `openagent memory learned new --from <任务>`（没成的、做成的都行）。**你自己改好的也能这样比**：`learned new --text <文件> --kind prompt|skill|route|flow`，不问模型，直接当候选，重放、评分、点头、退回都一样；没有样本的，用 `learned score <编号> --evals <目录>` 拿你自己的题比。理由：改提示词、技能、流程的多半是你，凭感觉换上去，变差了也不知道。

### 8.2 候选、重放、评分 {#memory-8-2}

- N-63 出候选：样本（连同每一条 `note` 原文）加现在用的那份文字，问一次 `[roles] strong`，要 `{kind, body, why}`；哪份样本的级别它收不了（`route.md` M-186），那份不给，剩下的不够数就这次不出。给 `note` 是因为只说“没过”，模型不知道往哪改。`body` 只有四种形状，代码按结构查，多一个键就丢（往 `events` 记一行 `draft_dropped`，写 `topic` 和用掉的样本；同一个 `topic` 要再有新的失败才再问）：

| `kind` | 只能是 | 上线走 |
|---|---|---|
| `skill` | 一份 `SKILL.md`，不带脚本和 `allowed-tools`，8 KB 内 | `packs::add` 成包 `learned-<名>`，只在这个项目 |
| `prompt` | 接在某个角色正文末尾的一段，2 KB 内 | 改 `agents/<角色>.md` |
| `rule` | 一条 `[[route.rules]]`，只有 `when use effort way`，`use` 里的模型你已配好，`way` 是 `route.md` M-161 的四个之一 | 改 `config.toml` |
| `flow` | 已有流程的一份补丁，不许加步骤的权限、连接、外部动作 | `flow_file::publish` |

- N-64 权限档、授权、环境、钩子、密钥、验收标准、`AGENTS.md`、程序自己的代码，没有对应的 `kind`，写了也落不了地。不是拦，是没有路。
- N-65 离线重放，新旧各跑一遍，**都从当时的文件开始**：`OpenReq.at` 填当时的存档点（`box.md` E-167），失败样本用它记下的，成功的用那次尝试的 `plan.since`；没有了的用现在的文件，`scores` 里记 `files = "today"`。题有三份：
  - **失败样本**：从新到旧，先用旧的跑一遍，还会错的才算数，凑够 5 个为止。旧的也过了的（你已经修好了，或者那次是碰巧）不算，换下一份。一份都不再错的，停在 `draft`，`learned list` 里写 `none of the 3 failures happens again with the current text; nothing to compare`。
  - **成功的**：同用途最近做成的 5 个。
  - **你收进项目 `evals/` 的题**：`note.txt` 里 `use:` 那一行（N-71）是同一种用途的，和没写这一行的，按目录名排，最多 10 道，算在“原来成的”里。
  理由：你手工修好以后再重放，看不出是谁修好的；你挑进来的题就是你最在意的，该自动带上。
  候选写进临时目录，经 `Dirs.extra`（`base.md` B-199）盖在最上面，`load` 出一份编号不同的快照，正式配置一个字不动。`runs.kind = "test"`，工作区是副本，标签 `dry:`，外部动作只记不做，不写记忆，不进统计。
- N-66 独立评分全用 V 的，不自己写一套：先用样本自带的验收项，对没对上期望由 `verify::score` 数；要模型判断的走 `blind`（V-62），用 `[roles] review`，两份结果打乱次序，不说哪份是新的，不给出候选的理由。过线要三条都满足：失败的至少修好一半（只数旧的真的又错了的）；原来成的一个都没坏；花费不超过原来的 1.5 倍。
- N-67 钱：出候选和重放合起来，最近 7 天（滚动算）最多 `[memory] learn_usd`（默认 1 美元，0 = 不自动），记在当天账上。不够就停在 `draft`，`learned list` 里写 `needs about $2.40 to test: openagent memory learned score <编号>`。

### 8.3 点头、上线、退回 {#memory-8-3}

- N-68 过线的才提一条命令 `memory learned apply <编号>`（`approve::propose`，`ledger.md` L-114），正文给出改动全文和 `fixed 3 of 4 failures, broke 0 of 5, cost +8%`。没过的留在列表里，不打扰。提以前先看 `asks` 里同一条命令最近的那条：你点过 `drop` 的不再提，想要时自己敲这条命令。你点了 `do` 就照 N-63 那张表上线（按内容认，重做无害），成了记 `live` 和 `live_ref`；断在中间，L-115 再做一遍。没提、没过线的，你自己敲这条命令也能上；会话来发的，照约定第 7 节变成待办。
- N-69 上线后同项目同用途的头 10 个任务，验收没过的比上线前 10 个多 2 个或更多 → **自动退回**并通知你。退回不用问：那是你用过的上一版。随时能手动 `learned revert <编号>`。
- N-70 退回：技能 `packs::disable`；流程发布旧版，但现在发布的版本不是 `live_ref` 那一版（你后来自己改过）就不动，告诉你 `you published v6 after this change; not reverted`；提示词和规则把当初加的那段原样找出来拿掉。你改过、找不到原样的，不动文件，告诉你在哪一行。
- N-71 `openagent memory learned export <目录>`：一次导出多份。格式就是 `evals/` 现在的（`04_怎么测.md` 第 11 节）：一题一个目录，`task.md`、`files/`、`check.sh`，错的那份当评分器的反例；不另定一种。另放一个 `note.txt`：第一行 `use: <用途>`，再是来源任务和验收器写的 `note` 原文；`files/` 取样本的存档点里的那几份。过 `Secrets::mask`，再把邮箱、手机号、身份证号、家目录换成固定的假值（同一个真值换成同一个假值，关系还在）。没有程序能判的，写不出 `check.sh`，就写一条 `criterion.md`（哪里不对、怎样才算对），打分用 `blind`（`verify.md`）。你想下力气调一段文字，拿这个目录就能离线跑 GEPA 这类程序：题是 `task.md` 和 `files/`，打分跑 `check.sh`，它要的文字理由在 `note.txt`。它在我们外面跑，花的钱不进我们的账，不装也不影响别的。你挑进仓库的题集，长期攒着；默认不自动加。

**为什么**：代码卡住四种形状，比让模型“保证不改权限”靠得住。只有几个样本，说明不了太多，所以有 N-69 兜底。OWASP 也要求别把 agent 自己的产出自动收进可信记忆（https://genai.owasp.org/agentic-applications-2026/asi06-memory-context-poisoning/ ）。没选微调：样本少、换模型就作废。

**现有代码**：没有。**套用还是自己写**：重放用 `task::create(tx, new, from: Origin)`（R-32），`from` 填 `by = System`、`cause = User`、`hops = 0`、`priority = 1`，别的空；评分用 V；自己写约 800 行（估计）。

**怎么测**（`learned_cases.rs`、`learned_draft.rs`、`learned_score.rs`、`learned_live.rs`）：正常 `three_failures_one_draft`、`third_time_is_one_question`、`three_successes_one_skill_draft`、`replays_failures_and_recent_successes`、`sample_keeps_the_files_of_that_day`、`yes_then_live`、`keep_writes_one_eval_dir`、`learned_commands_run`；出错 `draft_with_permission_key_dropped`、`replay_sends_nothing`；`private_case_not_listed`；断电 `publish_crash_once`；不许误伤 `failed_draft_never_asks`、`gone_savepoint_replays_on_todays_files`、`your_evals_join_at_most_ten`、`user_edited_file_untouched`、`auto_revert_never_undoes_your_edit`。

## 9 命令、工具、配置 {#memory-9}

别的领域调的（`recall` 见 4.2，`brief` `delta` 见第 7 节）：

```rust
fn learn(tx: &mut Tx, new: &Checked) -> Result<String, ApiError>;  // 回编号，放进 `noted` 的回空串；2.1。类型的字段见 P15-N02 的说明
fn edit(tx: &mut Tx, by: &By, e: &Edit) -> Result<String, ApiError>;  // store::edit，回新编号；Edit = N-11 那几样加 turn（`Off` = `retired`，`On` = `live`，`Undo` = 退回上一版，N-27、N-114）、done（7.2 第 8 步）、links（N-89），和 `gate::check` 算好的依据、标记
fn promote(tx: &mut Tx, run: &RunId) -> Result<u32, DbError>;  // gate::promote，N-6，回转正几条
async fn forget(core: &Core, what: &Forget) -> Result<Reply, ApiError>;  // Forget = 6.1 那行命令的参数；回的是第 6 步那几句；变成待办的回 {"pending", "title"}
async fn resume(core: &Core) -> Result<u32, ApiError>;  // forget::resume，N-46：做完了几个 op；开机、watch 都调
fn restore(tx: &mut Tx, by: &By, id: &str) -> Result<(), ApiError>;  // forget::restore，N-50：retired → live
fn scopes(rd: &Reader, agent: &str, project: Option<&str>) -> Result<Vec<String>, DbError>;  // gate::scopes，N-90：此刻能读写哪几处
async fn of(core: &Core, ids: &[String]) -> Result<Vec<Used>, ApiError>;  // affected::of，N-93：谁用过这几条
async fn of(core: &Core, session: &SessionId, after: Option<u64>) -> Result<Reply, ApiError>;  // outline::of，N-96：整场对话的目录
fn missing_list(paths: &Paths, backup: &Path) -> Option<String>;  // N-53：忘过东西、账本却没了，或者是台新电脑，才有那一句
async fn settle(core: &Core, of: &str) -> Result<(), ApiError>;  // of 是 run:… 或 chat:…；N-14
fn of(tx: &mut Tx, root: &Path) -> Result<Option<String>, DbError>;  // project::of，没有就建；家目录这类是 None（N-54）
fn find(rd: &Reader, x: &str) -> Result<Option<(String, String)>, DbError>;  // project::find：名字、编号、目录都行，答（编号, 名字）；没有是 None
async fn resume(core: &Core, r: &Resume, also: Option<Also>) -> Result<Went, ApiError>;  // project::resume，7.2。Resume = 命令的参数加 look；also 在第 5 步那个事务里顺带调，一步都不用重来时单开一个事务只调它；规则接上一次用它记账（auto.md W-125）
fn on_ended(tx: &mut Tx, run: &RunId) -> Result<(), DbError>;  // R-19，N-76
fn sweep(tx: &mut Tx) -> Result<Option<u64>, DbError>;  // R-39，N-76：到期的规则、30 天没转正的候选、没答的偏好
fn settling(rd: &Reader) -> Result<bool, DbError>;  // memory::settling，runner 的 R-100 问：还有没有整理到一半的
async fn watch(core: Core, stop: CancelToken);  // N-76：开机起
fn rules(rd: &Reader, scopes: &[String], about: &str) -> Result<Rules, DbError>;  // 3.2；Rules { text: String, ids: Vec<String> }，一条都没有时 text 是空的
async fn noted(core: &Core, by: &By, session: &str, root: &Path) -> Result<Vec<Noted>, ApiError>;  // extract::noted，N-108。Noted = {id, text, level}
async fn reapply(core: &Core) -> Result<u32, ApiError>;  // R-85 ⑥、S-103 ⑥：补做了几个 op
async fn apply(core: &Core, id: &str, by: &By) -> Result<Reply, ApiError>;  // learned::apply：`memory learned apply`，N-68
// memory/history.rs：命令、工具的 search、open 走它们
pub struct MemorySource { pub core: CoreCell } pub struct ChatSource { pub core: CoreCell }  // 都实现 FindSource，在 builtin() 里登记成 memory、chats；core 就是 Extra::core() 给的那份，读库、取 App 都从它（runner.md R-149）；memory/find.rs、memory/history.rs，N-43 到 N-45
// learned/cases.rs：N-75、N-71。Sample = 编号、材料、期望、错在哪
fn list(rd: &Reader, project: Option<&str>) -> Result<Vec<Row>, DbError>;  // Row 是一份样本，或者 proposals 的一行：编号、种类、state、修好几个坏几个；scores 里有 need_usd 的带上 N-67 那句
async fn keep(core: &Core, id: &str) -> Result<PathBuf, ApiError>;  // 回写出的那个目录
async fn export(core: &Core, dir: &Path) -> Result<u32, ApiError>;  // 回导出几份
```

- 命令：`memory` 是 `add list get edit forget export turn noted uses mode learned`；`openagent memory search <词>`、`openagent memory open <引用>` 照旧能敲，`cmd/memory.rs` 把它们转成 `find` 的 `look`（`in` 是 `memory chats`）和 `open`，等于 `openagent lookup --in memory,chats <词>`、`openagent lookup open <引用>`；`project` 是 `add edit list get note resume`（`note` 就是往这个项目 `add`）。命令行同名，`turn` 只给扩展用、`noted` 只给界面用，不列；`cmd/memory.rs`、`cmd/project.rs` 只读参数、调一次、打印。
- 分派的四个函数（`runner.md` 3.1）在 `memory/cmd.rs` 和 `project/store.rs`，动作各接到自己文件里的函数，还没到的是骨架的空函数。`cmd.rs` 自己只做三件：短编号补全（没有就回 `no memory with id 'k3fa91c02'`；项目、样本是 `no project named 'x'`、`no sample with id 'x'`）、范围检查（N-35）、拼回答。
- N-72 工具 `memory`（对话、任务都默认带，说明 150 token 内，写明“要找先用 `lookup`”）只管记、改、忘、项目：`{action: add|edit|forget|off|project|resume, text?, kind?, key?, scope?, quote?, asked?, evidence?, until?, extra?, id?, ref?, updates?, go?}`（`extra` 只收 1.3 节那一种 `kind` 自己有的键，例如 `{why: "…"}`、`{applies_to: "…"}`、`{owner, due}`、`{done: "…"}`；多一个别的键就回 `bad_request`，点名那个键）。`scope` 没写就是当前项目（N-116），没有项目的是 `user`；说明里写明：换个项目也用得上的（名字、忌口、时区）写 `user`。编号收前 8 位，撞了列出来让它给全。`turn noted mode learned export` 不给模型；`mode` 只给它关的那一半，就是 `off`：说明里写 `When the user says not to remember something, use "off" right away.`，回话是 `Memory is off for this chat from now on. Already saved here: k3fa91c02 "…". Ask the user whether to forget it too. To turn it back on, the user types /memory on.`。理由：关是收紧，骗它关，最多少记几句，看得见、一敲就开；你开口说了别记，收工又从这段话里抽出来，等于没听见。任务里的会话没有 `off`。理由：读和写分开，只读的角色（规划、调查、复核）才拿得到检索。
- 命令行：`add "<正文>" [--kind --key --until --set 键=值]`（不写是 `fact`；`--set` 就是 `extra`，例如 `--kind decision --set why=不想多装服务`；`--link 关系=编号` 就是 `links`，N-89），`edit <编号> "<新正文>"`，`mode <会话> on|off`，`project edit <名> [--base n] --set 键=值`（不写 `--base` 就是现在这版），`project edit <名> --close`、`--open`（关掉的不自动带、候选由 `sweep` 退掉，记忆都还在；在它的目录里再开工自己重新打开），`project note <名> "<正文>"`，`project resume [<项目>] [--run r…] [--update "<要改什么>"] [--keep] [--go]`。对话里 `/memory off|on` 就是对本会话发 `mode`，单写 `/memory` 就是 `uses`。
- `memory list [--project x] [--kind y] [--new 7d]`；网页走同一套命令，每条带 `level`（就是 `sens`），界面照它先遮住（S-38）。`export` 出一份 JSON Lines（全部列和连线）加一份 Markdown。
- `learned` 下面是 `list add new score apply keep revert export`（`add` 是 N-87）。
- **怎么测**（`tool_memory.rs`、`crates/agent-cli/tests/cmd_memory.rs`、`cmd_project.rs`）：每个子命令用真的程序跑一遍，`every_memory_command_runs`、`every_project_command_runs`；断电 `add_retried_with_same_id_saves_once`；不许误伤 `export_keeps_what_an_off_pack_saved`。
- 工具 `memory` 的参数再加三个：`links?`（`add edit`，N-89）、`run?`、`keep?`（`resume`，N-94）。
- 配置：`[[memory.kind]]`、`[[memory.rel]]`（1.4）；`[memory] auto = true`、`preferences = "ask"`（N-109）、`inject = 5`、`learn_usd = 1.0`、`keep_after = 3`（N-97）。按意思找开不开看 `[find] model`，指文件夹写 `[[find.folder]]`（`find.md` K-5、K-27）。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 网上来的、猜的先当候选（N-5） | 投毒、记错 | 查到的真事实 | 开，但照样能用 | 过了验收、第二个出处、你说一声 | `candidate_is_usable` |
| 听出来的偏好，你点头以前不用，问你一次（N-108） | 随口一句被当成永久的习惯，你还不知道 | 懒得答的：没答就当没听见 | 开 | 答一次 `keep` 或 `always keep`；`openagent config set memory.preferences always` | `remembering_it_out_loud_needs_no_answer` |
| 长期指令要你的原话（N-8） | 网页给你立规矩 | 你换了说法、它引错了 | 开 | 再说一遍；`openagent memory add --kind rule "…"` | `paraphrase_then_retry_ok` |
| 每次最多带 5 条、600 token（N-19） | 费钱、带偏 | 要很多背景的活 | 5 | `[memory] inject`；让它用 `lookup` 搜 | `search_returns_more_than_five` |
| 长期指令共 2 KB（N-26） | 撑大每次请求 | 规矩很多的人 | 2 KB | 写进 `AGENTS.md` | `forty_rules_all_reachable` |
| 别的项目不自动带（N-34） | 串味 | 跨项目的活 | 开 | 说出项目名；直接搜 | `named_project_is_included` |
| 一条 1500 字节（N-3） | 把文档当记忆 | 长说明 | 1500 | `deliver` 后记编号 | `long_text_via_deliver` |
| 核出处最多 200 个、60 秒（7.2） | 每次继续都等很久 | 很大的项目 | 开 | 没核到的写进缺口；`updates` 点名 | `big_project_still_resumes` |
| 学习只有四种形状（N-63） | 自己放宽权限 | 想自动改验收、写脚本的 | 开 | 用 `make_tool`，或自己改 | `skill_with_plain_steps_ok` |
| 写进团队的先当候选（N-90） | 一个岗位记错，全队跟着错 | 负责人一直没看 | 开，但照样能用 | 负责人或你 `openagent memory edit <编号>` 一下；你自己说的不用 | `your_own_words_go_live_in_the_team` |
| 比对时最多给小模型看 20 条旧的（N-91） | 长对话把那一次请求撑得又长又贵 | 话很多的对话，后面几句没比到 | 20 条 | 条目照存；agent 用 `links` 自己连；下次说到再比 | `long_chat_still_saves_everything` |
| 重放最多带 10 道你的题（N-65） | 打一次分把一周的额度花光 | 题多的项目 | 10 道 | `openagent memory learned score <编号> --evals <目录>` 全跑 | `your_evals_join_at_most_ten` |
| 学习 7 天 1 美元（N-67） | 背着你花钱 | 样本大的 | 1 | `learn_usd`；手动 `learned score` | `manual_score_ignores_weekly_cap` |
| 会话一次忘 10 条以上先要你点头（N-50） | 一句话忘掉一大片，找不回来 | 你真要忘一批 | 10 条 | 点一下那条待办；或者自己跑 `openagent memory forget` | `ten_from_a_chat_go_at_once` |
| 还没抹完的会话先不收新记忆（N-73） | 刚忘掉的又被它记回来 | 那会儿你说的新事 | 只在抹完以前，一般就一轮 | 下一轮再说一遍；在别处 `openagent memory add` | `other_chats_still_save_while_one_is_erased` |

## 要别人提供

骨架卡先放：P15-N02、N03、N05、N06、N07、N09、N12 说明里写的签名（类型写全，函数放空的；第 2A 批只放下面那几个空函数用得到的，其余第 4 批）；1.1 里 `runner.db` 那段的表和索引进 `v5.sql`，`cache/history.db` 那段不进（P15-N07 自己建）；`Recall Checked NewMemory Brief Rules` 类型；空函数 `recall rules brief learn forget settle reapply`，第 2A 批骨架就要有：act 的 P15-P15、route 的材料包先接空的。`project::find` 第 1 批骨架就要有（回 `None`）：费用、停止、交付物的命令从第 1 批起就调它。第 4 批骨架再加：`memory/store.rs` 的 `LOOKUPS`（先放空表）；`builtin()` 里登记空的 `memory` 扩展和 `memory` 工具，名字加进默认清单；`Edit Sample Link Used Noted` 类型，`Checked`、`Edit` 带 `links`；`config/kinds.rs` 的 `Kinds KindDef RelDef`（先只有自带的）和 `App.kinds`；`missing_list`（回 `None`）；`memory/cmd.rs` 要接的 `turn`、`extract::noted`、`mode::set`、`learned::{list, add, new, score, apply, keep, revert, export}`，`project/store.rs` 要接的 `project::resume`；`settle.rs` 要接的 `forget::resume`、`extract::run`、`vecs::fill`、`learned::step`（这四个答“没有要做的”，不答 `not built yet`，不然一次都整理不完）；查找要接的 `vecs::{near, near_history}`（先回空）；`MemorySource`、`ChatSource` 两个空壳（各带一份 `CoreCell`；`find`、`ready` 都答空），在 `builtin()` 里登记好，后面两张卡只填正文，不再动那处登记；P15-N14 到 P15-N29 说明里写着“骨架先放”的类型和空函数，和 7.2 末尾代码块里的；`MemoryCmd::Turn` 收的是 `TurnAsk`（P15-N05 的说明），里面 `away: Vec<String>`、`project: Option<String>` 可以不给，没写这两个键就是空的；`MemoryCmd::Edit` 和 `store::edit` 收的 `Edit` 都带 `turn: Option<Switch>`（`Off On Undo`，同一个类型）、`done`、`links`；`MemoryCmd::Learned` 八个动作 `List Add New Score Apply Keep Revert Export`，各带哪几格照 P15-N18 的说明，`Add` 是 `{ at, what }`；`learned/mod.rs` 的 `step` 写全：依次叫 `draft::step`、`score::step`、`live::step`，三个空函数各在自己文件里，答假；`mode::set` 用 `seam!` 包好。`Recall` 的字段照 4.2 节，里面的 `Who`、`Vec8` 第 2A 批就有。

别的都已写在对方文件里，正文用到的地方带着编号。还没人写的：

| 归谁 | 要什么 |
|---|---|
| D、X | `evals/find/memory.jsonl` 的 50 道记忆题（P15-D10）；场景 AX15、PT08、PT09、PT14 |

## 要改约定

都已收进约定。

## 拿不准

- 切词加小模型在你真实的对话上召回多少，没有数。`fifty_chinese_questions` 的题和答案共用不少字，只按字就全排第一，只能防退步；换说法、更正过的看 P15-D10。
- 网页变了、原句都在的，会不会改变结果是小模型说的，会看错；要紧的，让核价那步把整段报价记成原句。先这样，看 PT08。
- 10 个任务够不够看出变差，没有数据。
- `[roles] small` 抽得准不准没有数：偏好批 4 末量一次（N-109）；`fact decision open method` 四样这套题不量，看 `memory list --new 30d`。

## 卡片草稿

```json
[
{"id":"P15-N02","title":"存、改、连线","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/memory/store.rs","crates/agent-runner/src/memory/noted.rs"],"tests":["memory_store.rs"],"after":["骨架4","P15-K03"],"covers":["MEM-01","MEM-02","MSG-05"],"what":"第 1 节（`cache/history.db` 归 N07，1.4 归 N27），N-11 到 N-13，N-77、N-79；`store::{links, rivals}`；N-108 那张表"},
{"id":"P15-N03","title":"写入把关","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/memory/gate.rs"],"edits":["crates/agent-runner/src/memory/store.rs"],"tests":["memory_gate.rs"],"after":["P15-N02","P15-P13","P15-A01","P15-B53"],"covers":["MEM-03"],"what":"2.1；2.5（N-90）：范围、确认；`learn` 里第二个出处的转正；`method` 又成一次的转正（N-6）"},
{"id":"P15-N27","title":"自己加种类和关系","stage":"4","tier":"strong","size":"M","owns":["crates/agent-std/src/config/kinds.rs"],"edits":["crates/agent-std/src/config/keys.rs","crates/agent-std/src/setup/packs/manifest.rs","crates/agent-std/src/setup/load.rs","crates/agent-runner/src/memory/gate.rs","crates/agent-runner/src/memory/store.rs"],"tests":["crates/agent-runner/tests/memory_kinds.rs","crates/agent-std/tests/config_kinds.rs"],"after":["P15-N03","P15-N04","P15-N09"],"covers":["MEM-02"],"what":"1.4（N-88、N-89），`base.md` B-270"},
{"id":"P15-N04","title":"记忆这一路：查找和排序","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/memory/find.rs"],"edits":["crates/agent-runner/src/find/cmd.rs"],"tests":["memory_find.rs"],"after":["P15-N02","P15-K07"],"covers":["MEM-04"],"what":"4.2：`recall`、`MemorySource`（`find.md` K-31）；N-29 里 `lookup` 给出去的记一笔；50 个中文题"},
{"id":"P15-N23","title":"记忆扩展和超时","stage":"4","tier":"strong","size":"M","owns":["crates/agent-runner/src/memory/ext.rs"],"tests":["memory_ext.rs"],"after":["骨架4","P15-B04"],"covers":["MEM-07"],"what":"N-17、N-22，2.4 里不读那一半，N-113、N-116 里扩展带 `away`、`project` 那两句；对面用假的 `Control`"},
{"id":"P15-N05","title":"拼出带进对话的内容","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/memory/turn.rs"],"edits":["crates/agent-runner/src/route/brief.rs","crates/agent-runner/src/exec/session.rs"],"tests":["memory_turn.rs"],"after":["P15-K11","P15-N04","P15-N11","P15-N12","P15-N23","P15-N24","P15-W08"],"covers":["MEM-07","GOAL-10"],"what":"N-18 到 N-21、N-23、N-24、N-29，N-92；团队的条目带进来、负责人那一行（N-90）；退掉的偏好说一声（N-108）"},
{"id":"P15-N24","title":"memory 工具和命令那一层","stage":"4","tier":"normal","size":"M","owns":["crates/agent-runner/src/tools/memory.rs","crates/agent-runner/src/memory/cmd.rs"],"edits":["crates/agent-runner/src/memory/store.rs"],"tests":["tool_memory.rs"],"after":["P15-N04","P15-N11","P15-N12","P15-N25","P15-N27"],"covers":["MEM-07","MEM-03"],"what":"N-72，第 9 节的四个函数（`list get uses export` 归 N06），N-25、N-28 的回话；搜和打开归 P15-N04、P15-N08"},
{"id":"P15-N06","title":"memory 命令行","stage":"4","tier":"normal","size":"M","owns":["crates/agent-cli/src/cmd/memory.rs"],"edits":["crates/agent-runner/src/memory/cmd.rs","docs/guide/fix.md"],"tests":["crates/agent-cli/tests/cmd_memory.rs"],"after":["P15-N24","P15-N17","P15-N08"],"covers":["MEM-07","MEM-03"],"what":"第 9 节的命令行，N-30；`cmd.rs` 里的 `list get uses export`"},
{"id":"P15-N07","title":"历史索引和收工整理","stage":"4","tier":"normal","size":"L","owns":["crates/agent-runner/src/memory/index.rs","crates/agent-runner/src/memory/settle.rs"],"edits":["crates/agent-runner/src/task/origin.rs"],"tests":["history_index.rs"],"after":["P15-N02","P15-N03"],"covers":["MEM-05"],"what":"N-14、N-40 到 N-42、N-76、N-78、N-115；`sweep` 里 30 天退候选（N-7）、到期停规矩（N-25）；收工时调 `gate::promote`；`runner.md` R-150 里 `memory:off` 看此刻那一折"},
{"id":"P15-N08","title":"旧对话这一路：找历史、打开原文","stage":"4","tier":"normal","size":"M","owns":["crates/agent-runner/src/memory/history.rs"],"tests":["history_find.rs"],"after":["P15-N04","P15-N07","P15-K07"],"covers":["MEM-05"],"what":"N-43 到 N-45：`ChatSource`（`find.md` K-31），`ready` 补索引"},
{"id":"P15-N09","title":"忘记：删库、抹会话","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/memory/forget.rs"],"tests":["memory_forget.rs"],"after":["P15-N07","P15-B18","P15-R22","P15-R32","P15-S24","P15-K08","P15-B53"],"covers":["MEM-06"],"what":"6.1（`waiting`、重来归 N25）、6.2，N-46、N-48 到 N-50、N-106、N-107"},
{"id":"P15-N25","title":"忘记：没抹完的、断电","stage":"4","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/memory/forget.rs","crates/agent-runner/src/memory/store.rs","crates/agent-runner/src/memory/index.rs","crates/agent-runner/src/memory/settle.rs"],"tests":["memory_forget_wait.rs","crash_memory_forget.rs"],"after":["P15-N09"],"covers":["MEM-06"],"what":"`waiting`、`forget::resume` 和 6.1 的断电表，N-47、N-51、N-73"},
{"id":"P15-N10","title":"恢复备份后重做忘记","stage":"4","tier":"strong","size":"M","owns":["crates/agent-runner/src/memory/reapply.rs"],"edits":[],"tests":["memory_reapply.rs"],"after":["P15-N09","P15-N25"],"covers":["MEM-06"],"what":"6.3，N-52、N-53、N-74"},
{"id":"P15-N11","title":"长期指令","stage":"4","tier":"normal","size":"S","owns":["crates/agent-runner/src/memory/rules.rs"],"tests":["memory_rules.rs"],"after":["P15-N02"],"covers":["MEM-09"],"what":"3.2"},
{"id":"P15-N12","title":"项目和简报","stage":"4","tier":"normal","size":"L","owns":["crates/agent-runner/src/project/store.rs","crates/agent-runner/src/project/brief.rs","crates/agent-cli/src/cmd/project.rs"],"tests":["project_store.rs","crates/agent-cli/tests/cmd_project.rs"],"after":["P15-N04","P15-N03","P15-R12","P15-A01","P15-R40","P15-W24"],"covers":["MEM-01","MSG-05"],"what":"7.1（含 N-80）；`project` 的四个函数，`resume` 只接线；`of`、`find`"},
{"id":"P15-N14","title":"核出处变没变","stage":"4","tier":"normal","size":"M","owns":["crates/agent-runner/src/project/check.rs"],"tests":["project_check.rs"],"after":["P15-C08","P15-N02","P15-N07","P15-T07","P15-T08"],"covers":["MEM-08"],"what":"7.2 第 2 步，来源没了的判断（N-95）"},
{"id":"P15-N15","title":"接着干、写差异","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/project/resume.rs","crates/agent-runner/src/project/delta.rs"],"edits":["crates/agent-cli/tests/cmd_project.rs","crates/agent-flow/src/evolve.rs","crates/agent-flow/src/decide/release.rs","crates/agent-flow/src/decide/report.rs","crates/agent-runner/src/route/brief.rs"],"tests":["project_resume.rs","crash_resume.rs"],"after":["P15-F15","P15-L07","P15-N07","P15-N12","P15-N14"],"covers":["MEM-08"],"what":"7.2 其余各步，N-95、N-103、N-110；`flow.md` F-129；`ledger.md` L-154 里给 `runs.turn` 加一"},
{"id":"P15-N28","title":"旧数还在谁那里、整场对话的目录","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/project/affected.rs","crates/agent-runner/src/memory/outline.rs"],"edits":["crates/agent-runner/src/project/resume.rs","crates/agent-runner/src/project/brief.rs","crates/agent-runner/src/memory/history.rs","crates/agent-runner/src/memory/cmd.rs","crates/agent-cli/tests/cmd_project.rs"],"tests":["project_affected.rs","memory_outline.rs"],"after":["P15-N05","P15-N07","P15-N08","P15-N09","P15-N15","P15-N24"],"covers":["MEM-05","MEM-08"],"what":"7.4、7.5（N-93、N-94、N-96）"},
{"id":"P15-N29","title":"搬进来的旧对话搜得到；说了别再用的不带进来","stage":"4","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/memory/index.rs","crates/agent-runner/src/memory/settle.rs","crates/agent-runner/src/memory/history.rs","crates/agent-runner/src/memory/turn.rs","crates/agent-runner/src/route/brief.rs","crates/agent-runner/src/find/look.rs"],"tests":["crates/agent-runner/tests/memory_imported.rs","crates/agent-runner/tests/crash_memory_imported.rs"],"after":["P15-B56","P15-N05","P15-N06","P15-N08","P15-N17"],"covers":["API-07","API-08"],"what":"N-112、N-113；`find.md` K-19 第 2 条里“这个对话说过别再用”"},
{"id":"P15-N16","title":"记忆、旧对话按意思找","stage":"4","tier":"normal","size":"S","owns":["crates/agent-runner/src/memory/vecs.rs"],"tests":["memory_vecs.rs"],"after":["P15-N04","P15-N07","P15-N08","P15-K05"],"covers":["MEM-04"],"what":"4.3：只给两张表补向量、逐条比，算向量全用 P15-K04 的"},
{"id":"P15-N17","title":"抽取、这个对话别记","stage":"4","tier":"normal","size":"L","owns":["crates/agent-runner/src/memory/extract.rs","crates/agent-runner/src/memory/mode.rs"],"edits":["crates/agent-runner/src/memory/settle.rs"],"tests":["memory_extract.rs"],"after":["P15-N03","P15-N07","P15-N25","P15-N04"],"covers":["MEM-03"],"what":"N-15、N-16、N-91、2.4；听出来的偏好（N-108 里抽取和 `noted`、N-109）"},
{"id":"P15-N18","title":"失败样本和归类","stage":"4","tier":"normal","size":"L","owns":["crates/agent-runner/src/memory/learned/cases.rs"],"edits":["crates/agent-runner/src/memory/settle.rs","crates/agent-std/src/save/point.rs","crates/agent-cli/src/cmd/memory.rs","crates/agent-cli/tests/cmd_memory.rs","crates/agent-runner/src/approve/propose.rs","crates/agent-runner/src/route/way.rs","crates/agent-runner/tests/flow_cmd.rs"],"tests":["learned_cases.rs"],"after":["P15-N07","P15-V01","P15-N06","P15-M21"],"covers":["MEM-10"],"what":"8.1（含 N-75，N-97 里问那一次）、N-71；样本留住当时的文件（`act.md` P-119）；`learned` 八个子命令的命令行；`ledger.md` L-114 的 `extra.or`、`extra.quiet`"},
{"id":"P15-N19","title":"出候选、查形状","stage":"4","tier":"strong","size":"M","owns":["crates/agent-runner/src/memory/learned/draft.rs"],"tests":["learned_draft.rs"],"after":["P15-N18"],"covers":["MEM-10"],"what":"N-63、N-64，N-97 的候选"},
{"id":"P15-N20","title":"重放和评分","stage":"4","tier":"strong","size":"L","owns":["crates/agent-runner/src/memory/learned/score.rs"],"tests":["learned_score.rs"],"after":["P15-B35","P15-N18","P15-N19","P15-P05","P15-V14"],"covers":["MEM-10"],"what":"N-65 到 N-67，N-97 的过线"},
{"id":"P15-N21","title":"点头、上线、退回","stage":"4","tier":"strong","size":"M","owns":["crates/agent-runner/src/memory/learned/live.rs"],"edits":["crates/agent-cli/tests/cmd_memory.rs"],"tests":["learned_live.rs"],"after":["P15-N19","P15-N20","P15-W04"],"covers":["MEM-10"],"what":"8.3"},
{"id":"P15-N22","title":"从头走到尾的场景","stage":"4","tier":"normal","size":"M","kind":"tests","owns":[],"tests":["crates/agent-cli/tests/memory_scenes.rs"],"after":["P15-N05","P15-N06","P15-N10","P15-N15","P15-B35","P15-N17","P15-N28"],"covers":["MEM-05","MEM-06","MEM-08","GOAL-10"],"what":"AX15、PT08、PT09；五种说法的第 4 句“以后都用这个模板”"}
]
```
