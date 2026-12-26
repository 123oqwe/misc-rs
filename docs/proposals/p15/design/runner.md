# 运行器 `runner`（R）

## 0 一句话 {#runner-0}

关掉终端、断电重启，任务都不丢。后台一个进程管着全部任务：谁先谁后、同时跑几个、卡住怎么办、断了怎么接；你随时能看、能插话、能停。

“库”是 `runner.db`，“日志”是会话的 JSONL，“工人”是跑一次尝试的那个 tokio 任务（6.1）。没写目录的测试文件都在 `crates/agent-runner/tests/`。行数都是估计。

**不做引擎后端**（Temporal、Restate 这类）：要把我们的步骤写成它的代码，任务图就有了两份事实。

## 条目对照

| 条目 | 在哪一节 | 卡 |
|---|---|---|
| RUN-01 | 1、13 | R01、R05、R19、R37、R43 |
| RUN-03 | 2、11 | R01、R02、R03、R13、R32、R35、R46、R47 |
| RUN-04 | 3.2、4、5.1 | R06、R08、R09、R33、R34、R38、R45 |
| RUN-05 | 11 | P15-R20、P15-R42 |
| RUN-07 | 10 | P15-R19 |
| RUN-08 | 1、5.4、6.2 | R05、R12、R14、R40 |
| RUN-09 | 16 | R24、R43 |
| RUN-10 | 12.1 | P15-R21 |
| RUN-11 | 12.2、12.3 | P15-R28、P15-R29 |
| PAK-11 | 15 | R26、R32 |
| BUD-04 | 5 | P15-R11、P15-R12、P15-R41 |
| ART-02 | 4、8 | P15-R17、P15-R48 |
| API-01 | 3、4 | P15-R06、P15-R07、P15-R23、P15-R25、P15-R38 |
| API-03 | 14 | R10、R22、R27、R36、R39、R45、B57、C49 |
| LOOP-01 | 6 | P15-R13、P15-R14、P15-R27、P15-R31、P15-R36 |
| LOOP-02 | 6.4、6.6、9 | R08、R16、R18、R33、R44、C11 |
| LOOP-07 | 7 | P15-R15、P15-R30 |
| LOOP-10 | 7 | P15-R15 |
| OPS-05 | 17 | R03、R13、S27、S39 |

## 1 进程：一个数据目录，一个调度者 {#runner-1}

**做完是什么样**：`openagent gateway` 常驻；`openagent task run --here` 跑一次就退；同一套代码。同一个数据目录起两个，只有一个能干活。直接对话不碰它。

**怎么做**

```rust
// runner.rs
#[non_exhaustive]
pub struct RunnerParts { pub paths: Paths, pub host: HostParts, pub extra: Extra /* 别人加的；自带的 core 自己并进来，R-149 */,
                         pub clock: Arc<dyn Clock>, pub ids: Arc<dyn Ids>, pub faults: Arc<dyn Faults>,
                         pub doing: Arc<dyn Fn(&'static str) + Send + Sync> /* 开机时在做什么：备份、迁移、恢复；`/health` 的 doing 用 */,
                         pub here: bool /* 平常是假；`task run --here` 给真，R-5 */ }
impl RunnerParts { pub fn new(paths: Paths, host: HostParts, extra: Extra) -> RunnerParts; }   // 中间四样先给真的，`here` 给假，要改的再改字段
pub fn lock(paths: &Paths) -> Result<DirLock, Busy>;       // 单独一个函数：Gateway 先抢锁，再占端口，再开运行器（S-1）
pub enum Busy { Held, Io(String) }                         // DirLock 里带着锁文件现在的修改时间，只读不改（R-2）；能克隆，最后一份丢掉才放锁：打不开库时手里还有一份，修的时候别的进程抢不进来
pub fn core(lock: &DirLock, p: RunnerParts) -> Result<Core, OpenError>;   // 只开库、迁移，不写届号、不恢复、不派活；恢复备份（S-103）、升级前试迁移（S-107）用
impl Runner {                                              // Runner 实现 Control
    pub async fn open(lock: DirLock, p: RunnerParts) -> Result<Arc<Runner>, OpenError>;     // 返回时已经恢复完
    pub async fn run(self: &Arc<Self>, until: Until, stop: StopSignal) -> ExitWhy;
}
pub enum Until { Stopped, Idle { minutes: u64 }, Run { id: RunId }, Once /* 批 3，R-170 */ }   // 常驻 / 自动拉起的 / 只管一个任务 / 办完手上的就退
#[derive(Clone)] pub struct StopSignal { .. }              // 记着停了几次；next().await 等下一次，克隆出来的各等各的；StopSignal::pair() 另给一个能按的，信号处理和测试用
pub struct ExitWhy { pub code: u8, pub say: Option<String> }   // 退出码，和退之前要打印的一句
pub enum OpenError { TooNew { found: u32, supported: u32 }, NotOurs, Damaged(String), Io(String), Twice { what: String, name: String, from: [String; 2] } /* R-149 */ }
// core.rs
pub trait Ids: Send + Sync { fn new_id(&self, kind: char) -> String; }        // kind + 16 位小写十六进制
pub trait Faults: Send + Sync { fn hit(&self, at: &'static str) -> Result<(), PowerCut>; }   // 默认恒为 Ok
```

- R-1 启动顺序固定：① 建数据目录（0700）；② 抢锁（`lock`，只看锁文件的修改时间，不改）；③ 开库、迁移（第 2 节）；④ 写 `boot/started`，它的 `seq` 就是本进程的**届号**；⑤ 恢复（第 11 节）；⑥ 开始收命令和派活。没到 ⑥，`/health` 答 `starting`；这时在做什么由 `doing` 报，字写死四种：`backing up data before the upgrade`、`upgrading data`、`finishing a restore`、`picking up unfinished work`。停在同一个上面满 5 分钟，`notify::local` 说一次，等着的命令行也打（R-98）：`openagent is still starting after 5 minutes: upgrading data. See <日志路径>`。
- R-2 抢锁：读写打开 `gateway.lock`（没有就建，不截断），`File::try_lock`。`WouldBlock` → `Busy::Held`；别的错误是 `Busy::Io`，按失败报，**不当成没人占**。锁文件不写内容，永远不删。抢到以后读一次它的修改时间，带在 `DirLock` 里，**不改它**：要等 R-85 ② 推完才改。
- R-3 每个写事务第一句查最新的 `boot/started`，不是自己的届号 → 事务不做，返回 `Fenced`，停止派活、关会话、退出码 6：`another runner took over this data directory`。所以 `boot` 流不许清理。`runner::core` 打开的不写新的一届，就用库里最新那个：锁在它手里，别人写不了。`Db::epoch()` 给出届号，`Job` 里也带一份：待发表、外部执行器靠它认出上一届留下的（C-59、C-83）。
- R-4 `Busy::Held` 时：`gateway` 退出码 7，`another openagent gateway is using <目录>`；自动拉起的那个安静退出，码 0；`task run --here` 改走 Gateway。`gateway.json` 里有 `here`（R-5）= 占着的是另一个 `--here`，都退出码 7，点名：`openagent task run --here (pid 1234) is using <目录> until task r12 ends`。`Busy`、`OpenError` 各有一个 `exit(&self, dir) -> (u8, String)`，退出码和那句话只在这里写，谁要退出谁用。
- R-149 **登记口**（`extra.rs`，类型见约定 8.2）。自带的和别人加的走同一个门：
  1. `Extra` 的字段不公开，只有方法。以后多一种口子就是多一个方法，别人的老代码照样编得过。
  2. `RunnerParts` 不收造好的 `Apps`，由 `core` 自己造：`builtin().and(extra)` → 工具、扩展、协议、环境、存储、压缩器变成一个个 `Reg` 放进 `host.extra`，执行器、验收器、渠道放进 `Core.doors` → 填上 `host` 的 `in_use`（R-134）、`version`、`models`、`tool_names` → `Apps::new` → 开库。运行器自己的扩展、工具、`direct` 协议也在 `builtin()` 里。它们要用开好的库，拿的是 `Extra::core() -> CoreCell`（里面就是 `Arc<OnceLock<Weak<Core>>>`，别人的扩展也这样拿；`and` 两边的都留着），开好库才一起填；没填时 `CoreCell::get()` 答 `the runner is still starting`。`Apps` 造好、开库以前走一次 `faults.hit("core.apps")`。
  3. `Apps` 存着 `HostParts`，每造一个 `App` 都从头登记一遍：改一次配置，别人加的还在。
  4. 同一种东西重名，自带的、别人的不分 → 起不来，`OpenError::Twice`，退出码 1：`two executors are called "echo" (openagent, my-agent); rename one`。开机第一件事就比，那时还没碰库。
  5. `openagent list` 多三组：`executors verifiers channels`，每行写来自哪个包（命令归 B）。
  6. `RunnerParts`、`HostParts` 都标 `#[non_exhaustive]`，用 `new(…)` 造好再改字段，以后加字段不弄坏别人。

  理由：登记函数要是只能用一次、`Apps` 要先造好，扩展就拿不到库，改一次配置就全没了。
- R-5 `--here` 就是 `Until::Run`，**只管这个任务和它的子任务**，别的任务、触发不动；做完、通知发完、正在做的那一件家务做完（R-219），走一遍停机（12.1）再退。命令行造 `RunnerParts` 时把 `here` 写成真，抄进 `Core.here`：到点、家务、常驻三张表里标 `Resident` 的行一样都不跑（R-206），手机发来的话不收、外面的来信不拉，它们等平常那个 Gateway。一开机就要知道，所以是一个字段，不等 `run` 才给的 `Until::Run`：那时任务还没建，常驻的小任务已经起了。命令行拿到锁、建好任务以后调 `gateway::here(dir, Some(任务))`，在 `gateway.json` 里写上 `here: "r12"` 和进程号，退以前调 `gateway::here(dir, None)` 去掉。`Until::Idle` 见 13 节。

**为什么**：锁由系统管：进程没了自动放，睡着不放，不会误判。没选“心跳超时就接管”：OpenClaw 的文档承认 “If it resumes later, both run at the same time for a while.”（https://docs.openclaw.ai/gateway/gateway-lock ）。届号防锁文件被删了重建、共享盘不支持文件锁。

**现有代码**：锁的写法照 `crates/agent-std/src/store/jsonl_lock.rs:39`；`Clock` 用 `crates/agent-runtime/src/runtime.rs:37`；`Ids` 的随机数来自 `getrandom`。**套用还是自己写**：标准库够用，约 200 行。

**怎么测**：名字、给什么、得什么都在卡里（P15-R05、R20、R24、X50）。最要紧的：同一目录抢两次锁，第二个 `Busy::Held`；手工插一条更新的 `boot/started`，下一次写得到 `Fenced`；`--here` 不动别的任务。不误伤：`gateway` 开着时，直接对话照常。

## 2 数据库 {#runner-2}

### 2.1 打开、迁移、备份 {#runner-2-1}

**做完是什么样**：断电后打开就能用；升级前留一份。

**怎么做**

- R-6 打开后先核对 `application_id`（`0x4F41524E`）：0 且没有表 → 新库；别的值 → `NotOurs`：`<路径> is not an openagent runner database`。
- R-7 每个连接都设：`journal_mode=WAL`（读回来不是 `wal` 就报 `Damaged("WAL is not available on this file system; put ~/.open-agent on a local disk")`）、`synchronous=FULL`、`fullfsync=ON`（只在 macOS 有作用）、`foreign_keys=ON`、`busy_timeout=5000`、`secure_delete=ON`、`journal_size_limit=67108864`（一次大事务以后 `-wal` 缩得回来）。读连接另设 `query_only=ON`。
- R-8 迁移是一个数组 `const MIGRATIONS: &[&str]`，第 n 个文件把库从 n-1 升到 n，一张骨架一个号（2.2）。做这件事的是 `migrate(conn, steps: &[&str], faults) -> Result<(), OpenError>`，测试能给它几份假的：`Db::open` 就是拿真的 `MIGRATIONS` 调 `Db::open_with(…, steps)`（只在 `testkit` 特性里公开），备份和迁移都在它里面，所以给假的几份也照样先备份。`DbParts.doing` 就是 `RunnerParts.doing`（只测库的给空函数）：开始备份前报 `backing up data before the upgrade`，开始跑迁移文件前报 `upgrading data`（R-1），不用升级就一次不报。次序写死：这条连接先 `PRAGMA foreign_keys=OFF` → `BEGIN EXCLUSIVE` → 依次跑文件 → `PRAGMA foreign_key_check`，有一行就回滚，报 `Damaged("the upgrade left broken references in attempts; nothing was changed")`（表名照实际的） → 写 `user_version` → 提交，前后也走 `db.commit.before`、`db.commit.after`（R-12）→ 再开外键。理由：在事务里关外键不起作用；开着外键重建一张表，指着它的行会被级联删光，还不报错。**合进 `main` 的迁移文件谁都不许再改**，`check_paths.py` 查（`P1-X44`）；要加表加列，就加下一个号，修复卡也一样：它占了后面骨架的号，那几张各顺延一个，用改卡的小 PR 连 2.2 那张表一起改。理由：号没变、里面变了，用过前一份的库不再升级，缺的表永远补不上，中间的测试包也会碰到。一路升上来的库和新建的库，表和索引逐条相同。
- R-9 `user_version` 比程序认识的大 → `TooNew`，退出码 1：`runner.db was written by a newer openagent (schema 5; this program supports 3). Upgrade openagent, or put back the newest copy made before the upgrade: backups/runner-v3-*.db`。Gateway 碰到它不退，进救援（S-71）。
- R-10 `user_version` 比程序小且不是 0：先备份再迁移，备份失败就不迁移，报原因退出。备份是 `Db::backup_to(path, after)`，`ops backup` 也用它：① 在写线程上、两个事务之间，另开一个连接 `BEGIN` 并读一行，把这一刻定住；② 调一次 `after`（S 用它记下每份会话日志的长度，S-96）；③ **马上放行写**；④ 从那个连接用 SQLite 的备份接口一段段拷到 `backups/runner-v<旧>-<毫秒>.db.tmp` → `quick_check` → fsync → 改名 → fsync 目录。升级前的这一份，文件的修改时间设成 `DirLock` 带着的那个（上次活着的时刻）：退回时要还给旧版（`gateway.md` S-107）。拷到一半别处写了什么，都不进这一份。不许直接复制开着的库文件。
- R-11 写事务遇到 `SQLITE_FULL`：回滚，返回 `Full`，停止开新尝试（正在跑的不动；它自己的日志也写不进，照 R-153），每 60 秒试写一行，好了自动恢复；发一条通知 `The disk is full. New steps wait; running ones pause if they cannot save their log. Free up space and everything continues.`，这时写不进库，直接走 `notify::local`，腾出空间后补记。遇到 `CORRUPT`、`NOTADB`、`IOERR`：返回 `Broken`，停止写，关会话，`run` 返回：Gateway 转进救援（S-71），自己开库的命令退出码 6，说清库坏了、最近一份备份是哪个文件（只看 `runner-v*-*.db`，比名字里的毫秒数：升级前那份的修改时间是改过的；`.tmp` 不算）：`runner.db is damaged and was left as it is. Your last backup is backups/runner-v1-1700000000000.db`，一份都没有的后一句换成 `There is no backup.`；`openagent restore` 第 2A 批才有，到时由 P15-S41 接在后面。
- R-157 库里、事件里，数据目录下面的路径一律存相对的，进出只走 `Paths::{rel, abs}`；项目目录存绝对的（搬了见 R-158）。理由：换了用户名、搬了家目录，库还能用。

**为什么**：`fullfsync` 慢一点，换断电不丢。先备份再迁移：OpenClaw 迁移完才发现新版起不来，旧版又打不开新库（https://github.com/openclaw/openclaw/issues/157846 ）。库坏了就停：它出过连着重启 35 小时（https://github.com/openclaw/openclaw/issues/222470 ）。拷的时候不停写：库大了，停着写会卡住所有任务；读事务开着，备份接口就一直用同一份快照（https://raw.githubusercontent.com/sqlite/sqlite/master/src/backup.c ）。没用 `VACUUM INTO`：它不能在事务里跑，定不住是哪一刻（https://www.sqlite.org/lang_vacuum.html ）。

**现有代码**：没有。**套用还是自己写**：rusqlite，加开 `backup`；没有能配 0.44 的迁移库（`工作底稿/Rust选型/store.md`），迁移、备份自己写，各约 40 行。

**怎么测**：都在卡里（P15-R02）。最要紧的：迁移到一半断电，重开还能再升；重建一张表，指着它的行不丢；备份时照样能写。

### 2.2 建表语句 {#runner-2-2}

**一张骨架一个文件**，只放它管的卡用得上的表（理由在约定第 6 节），全部 `STRICT`；由它从各领域的文档抄齐：

| 文件 | 随哪版 | 有哪些表 |
|---|---|---|
| `db/v1.sql` | 0.2.0（第 1 批） | `events runs attempts claims requests accounts holds ledger asks actions artifacts waits messages` |
| `db/v2.sql` | 0.3.0（2A） | `pack_data cursors synced`（C-169 的 `pull:limit:` 用原主键，G05 升级和新库均验） |
| `db/v3.sql` | 0.3.0（2B） | `run_after`（R-199）；`agents agent_versions teams flows outbox`（`outbox` 先建空的：验收第 2B 批就要读它，往里写的 C 在第 4 批）；索引 `runs_owner` |
| `db/v4.sql` | 0.4.0（第 3 批） | `arrivals triggers firings seen_files nodes` |
| `db/v5.sql` | 0.5.0（第 4 批） | `peers said inbound`，记忆、项目的表；`runs`、`actions` 各加一列 `turn`（`ledger.md` L-154） |

本领域的，前五张在 `v1.sql`，`pack_data` 在 `v2.sql`：

```sql
CREATE TABLE events (                       -- R
  seq INTEGER PRIMARY KEY AUTOINCREMENT, stream TEXT NOT NULL, stream_seq INTEGER NOT NULL,
  v INTEGER NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL, by TEXT NOT NULL, at_ms INTEGER NOT NULL,
  UNIQUE (stream, stream_seq)) STRICT;
CREATE INDEX events_at ON events (at_ms);
CREATE TABLE runs (                         -- R，投影
  id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('task','flow','chat','test','check')), title TEXT NOT NULL,
  root TEXT NOT NULL, project TEXT, parent_run TEXT, parent_path TEXT, owner TEXT, flow TEXT, flow_version INTEGER,
  status TEXT NOT NULL CHECK (status IN ('active','paused','done','incomplete','failed','canceled')), why TEXT,
  revision INTEGER NOT NULL, chat_session TEXT, request_id TEXT NOT NULL UNIQUE, cause TEXT, hops INTEGER NOT NULL DEFAULT 0,
  priority INTEGER NOT NULL DEFAULT 1, config_pin TEXT NOT NULL, created_ms INTEGER NOT NULL, ended_ms INTEGER, next_due_ms INTEGER,
  first_ms INTEGER,                          -- R-167：几点让它先做的；空 = 没说过
  trimmed_ms INTEGER,                        -- R-36：历史哪天清掉的
  more TEXT NOT NULL,                        -- R-32：who、env（只有 PATH）、prints（S-123）、labels、bound、review、trace，一份 JSON
  goal TEXT) STRICT;                         -- R-146：你要什么、选了哪种做法；没想好时只有原话
CREATE INDEX runs_status ON runs (status, created_ms);
CREATE INDEX runs_due ON runs (next_due_ms) WHERE next_due_ms IS NOT NULL;
CREATE INDEX runs_parent ON runs (parent_run) WHERE parent_run IS NOT NULL;
CREATE TABLE attempts (                     -- R，投影
  run TEXT NOT NULL REFERENCES runs (id) ON DELETE CASCADE, path TEXT NOT NULL, attempt INTEGER NOT NULL, gen INTEGER NOT NULL,
  session TEXT NOT NULL UNIQUE, executor TEXT NOT NULL, model TEXT, effort TEXT,
  status TEXT NOT NULL CHECK (status IN ('running','stopping','ended')), outcome TEXT, plan TEXT NOT NULL,
  started_ms INTEGER NOT NULL, ended_ms INTEGER, log_seq INTEGER NOT NULL DEFAULT 0,
  idle_ms INTEGER NOT NULL DEFAULT 0, parked_ms INTEGER,   -- R-123：一共停过多久；正停着的话，从几点起
  cleaned_ms INTEGER,                                  -- R-114：几点收拾完的
  PRIMARY KEY (run, path, attempt)) STRICT;
CREATE INDEX attempts_live ON attempts (status) WHERE status <> 'ended';
CREATE TABLE claims (                       -- R
  res TEXT NOT NULL, mode TEXT NOT NULL CHECK (mode IN ('read','write','use')), max INTEGER CHECK ((mode = 'use') = (max IS NOT NULL)) /* R-203 */,
  run TEXT NOT NULL, path TEXT NOT NULL, attempt INTEGER NOT NULL,
  PRIMARY KEY (res, run, path)) STRICT;
CREATE TABLE requests (                     -- R，R-25
  id TEXT PRIMARY KEY, by TEXT NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL CHECK (state IN ('started','done')),
  reply TEXT, at_ms INTEGER NOT NULL) STRICT;
CREATE TABLE pack_data (                    -- R，v2.sql
  pack TEXT NOT NULL, key TEXT NOT NULL, version INTEGER NOT NULL, value TEXT NOT NULL, run TEXT, at_ms INTEGER NOT NULL,
  level TEXT NOT NULL, external INTEGER NOT NULL, credential INTEGER CHECK (credential IN (0, 1)),
  PRIMARY KEY (pack, key)) STRICT;
-- L：accounts、holds、ledger、asks、actions、artifacts 全文见 ledger.md 第 14 节
-- 别的全文：W（waits arrivals triggers firings seen_files flows）见 auto.md；A（agents agent_versions teams messages）见 team.md；
-- N（projects memories 等，含 fts5 虚表）见 memory.md；C（outbox peers cursors synced inbound）见 connect.md；S、M 没有表
```

### 2.3 一个写线程，几个读连接 {#runner-2-3}

**做完是什么样**：`core.db.write(|tx| ..)` 要么全成，要么一点没动。

**怎么做**

```rust
impl Db {
    pub fn open(paths: &Paths, p: DbParts) -> Result<Db, OpenError>;            // 2.1：认库、备份、迁移，最后调 start。不读 events
    pub fn start(file: &Path, p: DbParts) -> Result<Db, DbError>;               // db/writer.rs：表已经建好的文件，直接起写线程和读连接。P15-R02 以前的测试用它
    pub async fn seat(&self, fresh: bool) -> Result<u64, DbError>;              // 定届号，R-3：真 = 写一行 boot/started；假 = 用库里最新的，没有是 0。没调过就不查届号
    pub fn epoch(&self) -> u64;  pub fn bus(&self) -> Bus;  pub fn close(&self);
    pub fn full(&self) -> bool;                                                 // 盘满着，先别开新尝试，R-11
    pub fn reads(&self) -> u64;                                                 // 只读连接上一共执行过几条语句（一个 read 里发三条算三条，BEGIN、COMMIT 不算），只在 testkit 里
    pub async fn write<T, E>(&self, f: impl FnOnce(&mut Tx) -> Result<T, E> + Send + 'static) -> Result<T, E>
        where T: Send + 'static, E: From<DbError> + Send + 'static;
    pub async fn read<T, E>(&self, f: impl FnOnce(&Reader) -> Result<T, E> + Send + 'static) -> Result<T, E>;   // 约束同上
}
pub struct DbParts { pub latest: Latest, pub doors: Doors, pub(crate) parts: Parts /* 平常是 ALL，R-204 */, pub clock: Arc<dyn Clock>, pub ids: Arc<dyn Ids>, pub faults: Arc<dyn Faults>,
                     pub doing: Arc<dyn Fn(&'static str) + Send + Sync>, pub alive: Option<SystemTime> /* DirLock 带着的，R-10 */ }
pub type Latest = Arc<dyn Fn(&Path) -> Option<Arc<App>> + Send + Sync>;      // core 给的是 Apps::latest；只测库的用例给一个总答 None 的
pub enum ApplyError { Rejected(Reject), Bad(ApiError) /* 交的东西不对：图有错、超了上限 */, NotLoaded /* 这个项目还没装过，R-151 */, Db(DbError) }
pub enum DbError { Full, Fenced, Closed, Broken(String) /* 库坏了，R-11 */, Panicked(String), Sql(String) }
impl Tx {
    pub fn now_ms(&self) -> u64;                    // 整个事务用同一个时刻
    pub fn new_id(&self, kind: char) -> String;
    pub fn sql(&self) -> &rusqlite::Transaction<'_>;            // 各领域写自己的表用
    pub fn state(&mut self, run: &RunId) -> Result<&RunState, DbError>;   // 含本事务里已经 apply 的
    pub fn app(&self, root: &Path) -> Option<Arc<App>>;         // 这个项目现在的配置，只看内存，R-151
    pub fn paths(&self) -> &Paths;
    pub fn rd(&self) -> &Reader;                                // 给收 &Reader 的函数用，读得到本事务写的
    pub fn scoped<T, E>(&mut self, f: impl FnOnce(&mut Tx) -> Result<T, E>) -> Result<T, E>;   // 一层保存点，R-13
    pub fn doors(&self) -> &Doors;                              // 登记了哪些执行器、验收器（R-149）；`create` 只拿得到 `Tx`
    pub(crate) fn parts(&self) -> Parts;                        // 收尾、到点、答复这几张表，R-204
    pub fn watched(&self, stream: &str) -> bool;                // 有没有人点名订着这个流，只看内存（`db/watch.rs` 数着）；`auto.md` W-120 用
    pub fn skipped(&mut self, at: &'static str, id: &str, why: &DbError);   // 坏的这条跳过了，R-154
    pub fn origin(&self) -> Option<&Origin>;                    // 这条命令是谁发的、他有哪些权限，R-150；不是命令就没有
    // apply、note 见约定 6.3
}
```

- R-12 写线程是一个标准库线程，独占唯一的写连接。请求走有界队列（256），满了调用方等。每个请求一个事务：`BEGIN IMMEDIATE` → 查届号 → 跑闭包 → `faults.hit("db.commit.before")` → 提交 → `faults.hit("db.commit.after")` → 更新内存缓存 → 按门铃 → 回复。默认的 `Faults` 转到 `cut!`（约定第 16 节第 12 条），提交那两处带上这次记了哪些事件，所以起真程序的测试也断得到。**一行都没改的（`total_changes` 没变）不按门铃**，不然没活时调度循环自己叫醒自己，停不下来。
- R-13 闭包返回 `Err` 或者 panic（`catch_unwind` 接住，变成 `Panicked`）：回滚，缓存不动。只想退一部分的，都走 `Tx::scoped`，不许自己写 savepoint：进去时记下已经改过哪些任务；失败就退回里面写的行，把这期间碰过的任务副本丢掉（下次用再从 `events` 折，读得到本事务前面写的），“要重新看”、门铃一起退。约束错算这一条自己的错；只有 `Full`、`Broken`、`Fenced`、`Closed` 才整个回滚。闭包只能跑一次，所以整个事务的重来由调用方做，到点函数等下一轮。一次处理多条的，每条包一层：坏的那条跳过，不拖住别的。
- R-151 **配置按项目分，写线程里只看内存。** `tx.app(root)` 就是 `Apps::latest(root)`，同一个事务里问同一个项目，前后是同一份。闭包里不许读写文件（唯一的例外见约定 6.3），不许调会看文件的 `Apps::current(root)`；`current` 只在三处调：分派处排队以前、开会话以前、`Driver::pass` 的开头。`tx.app` 答 `None` = 这个项目还没装过：目录记在内存里（事务、保存点退回也留着），`create` 回 `NotLoaded`，这一条用 `scoped` 退回，不算做坏了；写线程放开后按一次门铃，下一轮开头先装好它，再办到点的事。理由：全部写入排在一个线程后面，一处慢全都慢；一个 Gateway 管好几个项目，模型、权限档、可信与否都不能串。
- R-14 调用方的 future 被丢掉时，已经排上队的事务**照样会提交**。所以写操作都要认得出“做过了”：命令靠 `requests`，尝试靠 `(path, attempt, gen, round)`，用量靠 `(session, seq)`。
- R-15 读：4 个只读连接，在 `spawn_blocking` 里跑；一次 `read` 是一个读事务。
- R-16 一次最多返回 500 行，要更多就翻页：事件只经 `events::page(rd, after: u64, f: &Filter, max: usize) -> Result<Vec<EventRow>, DbError>`，`max` 大于 500 当 500；`List` 类命令也是，回里带下一页从哪起。

**为什么**：`seq` 的先后就是提交的先后，订阅不会漏。没选 tokio-rusqlite：它的队列没有上限（见 `store.md`）。不合并提交：每秒几十次写，用不着；写线程忙过一半时间再说（`fullfsync` 一次多久没测）。

**现有代码**：接住 panic 照 `crates/agent-runtime/src/guard.rs:49`。**套用还是自己写**：自己写，约 150 行。

**怎么测**：都在卡里（P15-R01；R-151 的在 P15-R12）。断电（`crash_db.rs`）：提交前后各断一次，全有或全无。

### 2.4 事件和投影 {#runner-2-4}

- R-17 `apply(run, cmd)`：取状态（缓存里没有就从 `events` 折出来）→ `agent_flow::decide` → 每个 `Body` 写一行 `events`（`stream = "run:<编号>"`）→ `evolve` → 改投影 → 调收尾函数（R-19）→ 记下“这个任务要重新看”。被拒返回 `ApplyError::Rejected(Reject)`，什么都不写。
- R-18 投影的每一列都来自事件：`runs` 里图以外的列来自 `created` 带的 `meta`，`attempts` 的列来自 `started` 带的 `plan`；同一个尝试号再 `started` 一次是改那一行，开始时刻不变；从 `ended` 接回来的（做完隔了几天又返工），`idle_ms += 现在 − ended_ms`（饱和减）、`ended_ms` 清空：隔着的那段不是它在干；还会接着用这个会话的（去等、去验收、待查）仍是 `running`，不会再接了才是 `ended`。`task::rebuild(tx, run)` 删掉投影行再折一遍，必须逐列相等；只有 `log_seq idle_ms parked_ms trimmed_ms cleaned_ms`、`root` 和 `more` 里的 `bound.want`（R-158）、`goal`（R-146）、`priority`（R-121）、`first_ms`（R-167）、`turn`（`ledger.md` L-154）、`config_pin`（R-124）、`parent_run parent_path chat_session`（R-135）照抄旧值，抄不到就用 0 和 `created` 里的。清过历史的任务（`trimmed_ms` 不空）没有事件可折，`rebuild` 不动它。
- R-19 收尾函数和状态变化在同一个事务，叫谁、按什么次序，看 `parts.rs` 的 `events steps left ended` 四张表（R-205）：每批事件调 `events`；有步骤变成 `waiting`、`held` 时，每一步调一次 `steps`；一次尝试 `ended` 调 `left`；任务结束调 `ended`，按事务最后的样子调，中间收过尾又被打开的不调（F-109）。`kind = check` 的任务结束只调标了 `All` 的（岗位、交付物、待办），不通知。它们只写库；要叫模型、写文件的放到提交以后：`record::finish(core, run)`（M），开机时补漏；再调 `way::hint(core, run)`（M-38），有话就发一条 `Note`，键 `flow_hint:<任务>`。每个走一次 `Tx::scoped`（R-13）：它报错，只退它写的，连它 `create`、`apply` 过的任务一起退，在 `hook` 流里记一行 `failed`（**不许往 `run:` 流里写图以外的种类**，折不出来会让任务停住），任务照常结束。约束、类型错（`Sql`）也算它自己的；只有 `Full Broken Fenced Closed` 才整个回滚。
- R-154 **同一处连着坏 3 次，告诉你。** R-19 里报错的函数，和到点函数跳过的那条（`tx.skipped(函数, 编号, 原因)`）、没做成的家务（R-219；整行坏的没有编号，下面那句里 `, last on w42` 去掉），都往 `hook` 流记一行，在内存里数；连着 3 次发一条通知，点名：`wait::sweep failed 3 times in a row, last on w42: <原因>. Everything else goes on.`，好了以前不再发。理由：不说，那一样就永远没做，没人知道。
- R-204 **固定的几张表只在 `parts.rs` 一处。** 每个时刻一张，每行一个名字、一个函数，次序就是调用次序。`db/` `drive/` `task/` `approve/` `ops/doctor.rs` `dispatch.rs` `runner.rs` 只循环它，不点名别的模块的收尾、到点、家务、开机、答复函数；全仓库只有它和 `extra.rs` 的 `builtin()` 认得所有模块。
  ```rust
  // agent-runner/src/parts.rs。约 260 行
  use futures_util::future::BoxFuture;                     // 就是 Pin<Box<dyn Future<Output = T> + Send + 'a>>
  pub type Check = for<'a> fn(&'a Dirs, Option<&'a Core>, &'a DoctorAsk) -> BoxFuture<'a, Item>;   // 体检一行，`gateway.md` S-182
  #[derive(Clone, Copy)]
  pub struct Parts {                                       // 每张：行名、函数；次序就是调用次序
      pub events:  &'static [(&'static str, fn(&mut Tx, &RunId, &[Event]) -> Result<(), DbError>)],        // 每批任务事件
      pub steps:   &'static [(&'static str, fn(&mut Tx, &RunId, &Path) -> Result<(), DbError>)],           // 有步骤变成 waiting、held
      pub left:    &'static [(&'static str, fn(&mut Tx, &Left) -> Result<(), DbError>)],                   // 一次尝试结束。Left { session, seen }
      pub ended:   &'static [(&'static str, When, fn(&mut Tx, &RunId) -> Result<(), DbError>)],            // 任务结束。When { All, NotCheck }
      pub sweeps:  &'static [(&'static str, Where, fn(&mut Tx) -> Result<Option<u64>, DbError>)],          // 到点的，只写库，R-39 ①
      pub chores:  &'static [(&'static str, Where, fn(Core) -> BoxFuture<'static, Result<Option<u64>, ApiError>>)],   // 家务：隔一阵做一次，要读盘、在事务外动手的，R-219
      pub shifts:  &'static [(&'static str, fn(&mut Tx, Option<&RunId>, u64) -> Result<(), DbError>)],     // 停着的那段往后推，R-123 ②
      pub answers: &'static [(&'static str, Key, fn(&mut Tx, &Asked) -> Result<bool, ApiError>)],          // 你答了、到期了，`ledger.md` L-152
      pub boots:   &'static [(&'static str, fn(Core) -> BoxFuture<'static, Result<(), ApiError>>)],        // 开机补做，R-85 ⑥
      pub watches: &'static [(&'static str, Where, fn(Core, CancelToken) -> BoxFuture<'static, ()>)],      // 常驻的小任务，R-85 ⑦
      pub health:  &'static [(&'static str, Check)],                                                       // 体检，`gateway.md` S-182
  }
  #[derive(Clone, Copy, Debug, PartialEq, Eq)] pub enum When { All, NotCheck }
  #[derive(Clone, Copy, Debug, PartialEq, Eq)] pub enum Where { Always, Resident /* `--here` 不跑，R-5 */ }
  #[derive(Clone, Copy, Debug, PartialEq, Eq)] pub enum Key { Starts(&'static str) /* 键的开头，如 "agent:" */, Kind(&'static str) /* 待办的种类 */ }
  pub struct Asked<'a> { pub id: &'a AskId, pub key: &'a str, pub kind: &'a str, pub answer: Option<&'a Answer> /* None = 到期 */, pub by: &'a By }
  pub const NONE: Parts = Parts { events: &[], steps: &[], left: &[], ended: &[], sweeps: &[], chores: &[], shifts: &[], answers: &[], boots: &[], watches: &[], health: &[] };
  use Where::{Always, Resident};
  pub const ALL: Parts = Parts {                           // 正式的一份。三种写法各抄一行，全部的行在 R-205
      sweeps:  &[("wait::sweep", Always, |tx| wait::sweep(tx)) /* …… */],
      chores:  &[("budget::reconcile", Always, |core| Box::pin(async move { Ok(budget::reconcile(&core, false).await?) })),
                 ("artifact::sweep", Resident, |core| Box::pin(async move { Ok(artifact::sweep(&core).await?) }))],
      watches: &[("action::watch", Always, |core, quit| Box::pin(async move { tokio::select! { _ = quit.cancelled() => {}, _ = action::watch(core) => {} } })) /* …… */],
      health:  &[("process", |dirs, core, ask| Box::pin(doctor::process(dirs, core, ask))) /* …… */],
      ..NONE                                               // 真的写全，没有这一句
  };
  pub struct Chores { /* 每行：下一次几点、正在做的句柄；一把同步锁 */ }   // 就是 core.chores，R-219
  impl Chores {
      pub fn new(parts: &Parts, here: bool) -> Chores;
      pub fn tick(&self, core: &Core) -> Option<u64>;                                            // 到点的各起一个小任务，马上回；答最早的下一次几点，都在做就是空
      pub fn busy(&self) -> Vec<&'static str>;                                                   // 现在哪几行在做
      pub async fn end(&self, wait: Duration);                                                   // 不再起新的，最多等这么久，没完的丢掉
  }
  impl Parts {                                             // 中心只调这几个；sweeps boots watches 各自的循环在 pass.rs、boot.rs
      pub fn run_events(&self, tx: &mut Tx, run: &RunId, ev: &[Event]) -> Result<(), DbError>;   // events、steps 两张
      pub fn run_left(&self, tx: &mut Tx, l: &Left) -> Result<(), DbError>;
      pub fn run_ended(&self, tx: &mut Tx, run: &RunId, check: bool) -> Result<(), DbError>;
      pub fn run_shifts(&self, tx: &mut Tx, run: Option<&RunId>, slept_ms: u64) -> Result<(), DbError>;
      pub fn find_answer(&self, tx: &mut Tx, a: &Asked) -> Result<bool, ApiError>;
      pub fn overlap(&self) -> Option<(String, [&'static str; 2])>;                              // 两行认同一条答复，R-208
  }
  ```
  - 表是 `const`，所以每行的函数是不带东西的函数指针：闭包不许抓外面的变量，要用的都从参数来。家务、常驻的收整个 `Core`（里面都是 `Arc`，克隆很便宜），`async move` 把它带走，造出来的 future 才是 `'static`；体检只借，生命周期写成 `for<'a>` 的那一种，全仓库只有 `Check` 这一个写法。`?` 把 `DbError` 变成 `ApiError`，`Db::write` 本来就要这个 `From`。测试自己的那份也写成 `const`：`const MINE: Parts = Parts { …, ..NONE };`。
  - 每行写成小闭包 `("wait::sweep", Always, |tx| wait::sweep(tx))`，不只写函数名：接缝的记录（约定第 16 节第 9 条）和 `tools/outer.py scan` 靠这一句认出是从这里叫的。
  - 要对方回一个答案才能往下走的（`connect::known`、`planner::replan`、`flow_file::get`、`project::of`、`agent::gate`、删对话时的 `agent::left` 这些）照旧直接调：那是问话，不是挂接。
  - 理由：最底下的 `db/project.rs` 本来认识上面八个模块，每加一样能力都要回头改核心，改坏了，所有正在跑的任务一起停。
- R-205 **现在有哪些行**，内容和次序照 R-19、R-39、R-85、R-123、L-113 原来写的，只是换了地方。后面各批的卡做好自己的函数，往这里加一行，测试不用跟着改（P15-R46 的那份名单一次抄全这张表，连后面各批的行）：

  | 表 | 批 1 就有的行（那时还没做的是骨架里什么都不做的空函数） | 后来加的行，插在哪 |
  |---|---|---|
  | `events` | `wait::on_events` | |
  | `steps` | `agent::on_step` | |
  | `left` | `approve::settle` `budget::close` `agent::left` | 末尾 `remote::left`（P15-C13，`connect.md` C-237） |
  | `ended` | `agent::on_ended`（All）`trigger::on_ended`（NotCheck）`channel::on_ended`（NotCheck）`artifact::on_ended`（All）`approve::on_ended`（All）`memory::on_ended`（NotCheck） | 最前面 `after::on_ended`（NotCheck，P15-R45） |
  | `sweeps` | `wait::sweep` `trigger::sweep`（Resident）`approve::sweep` `budget::sweep` `message::sweep` `channel::sweep` `memory::sweep` `boot::trial`（Resident） | 末尾 `chats::next`（Resident，P15-S46） |
  | `chores` | `budget::reconcile` `artifact::sweep`（Resident） | 末尾依次 `backup::due`（Resident，P15-S24）`os_disk::due`（P15-S26）`clean::due`（Resident，P15-S26）`chats::due`（Resident，P15-S46） |
  | `shifts` | `message::shift`（只在整个停过时）`wait::shift` `approve::shift` | |
  | `answers` | `agent:` → `agent::on_answer`；`budget:`、`start:` → `budget::on_answer` | 最前面 `crash_loop` → `boot::on_answer`（P15-R20，R-169 第 5 条）；`action:` → `action::conclude`（P15-L11）；`account:` → `connect::on_answer`（P15-C33）；`node:` → `node::on_answer`（P15-C43）；种类 `server` → `approve::server`（P15-L24）；种类 `secret` → `ask_user::on_secret`（P15-P16；不是 `ask_user` 建的答假，照原来的办）；`after:` → `after::on_answer`（P15-R45）；`undo:` → `undo::answered`（P15-L20）；`outbox:` → `channel::on_answer`（P15-C16） |
  | `boots` | `memory::reapply` `agent::tidy` `stop::catch_up` `record::finish`（没写 `record` 的逐个补） | 最前面 `connect::wire`（P15-C08）；末尾依次 `ask_user::settle_kept`（P15-P16：值已经存好、断在答复提交以前的，补答掉）`chats::gone`（P15-S46） |
  | `watches` | `stop::watch` `action::watch` `trigger::watch`（Resident）`memory::watch`（Resident） | 末尾依次 `connect::watch`（P15-C33）`remote::watch`（P15-C13，`connect.md` C-237）`keep::watch`（Resident，P15-K05）`channel::send_all`（P15-C34）`channel::receive_all`（Resident，P15-C34）`push::watch`（Resident，P15-S27）`ops::watch::watch`（Resident，P15-S34） |
  | `health` | 十二项各一行，在 `ops/doctor.rs` | `gateway.md` S-182 |

  `sweeps chores watches` 三张表里没写 Resident 的都是 Always。`boot::trial` 是 Resident：`--here` 不跑别的任务，它会当那个任务“不在干活了”，一口气把停着的全放开。

  同时加行的几张卡不排先后：各加各的一行，撞了照这张表排好（约定第 17 节 `edits`）。
- R-206 **怎么循环。** `events steps left ended shifts sweeps` 每行各走一次 `Tx::scoped`：报错的只退它自己写的，`tx.skipped(行名, 编号, 原因)` 记一条，接着下一行；只有 `Full Broken Fenced Closed` 往上交、整个回滚（R-13）。`answers` 不包：那一行报错，整次回答退回，待办还开着（L-113）。`boots` 一行做完再做下一行，报错在 `hook` 流记一条 `failed`，接着下一行，Gateway 照常开门。`chores` 照 R-219。`watches` 每行起一个小任务，都拿着同一个 `CancelToken`：停机走到 R-90 ④ 就取消它们，和补记账一起算在那 10 秒里，没退的直接丢掉，它们要留的都已经在库里。断电：挂在事务里的，随那次提交全有或全无；`boots` 的每一行本来就能重做，下次开机从头再走一遍。`sweeps chores watches` 每行带一格 `Where`：`core.here` 是真时只跑 `Always` 的，`pass.rs`、`boot.rs` 只看这一格，不比行名。理由：配了 Telegram 的人敲一句 `task run --here`，手机发来的话被它取走，却没有人答。
- R-219 **家务：隔一阵自己做一次、又要读盘或者在事务外动手的，登记在 `chores`。** 备份、清理、量磁盘、对账都是。
  1. **谁起**：`pass` 第 1 件事的末尾调 `core.chores.tick(&core)`（R-39）。到了点、上一次已经做完的那一行，`tokio::spawn` 一个小任务去做，`pass` 不等它；做完、报错、panic 都记下它的下一次几点，再按一下门铃。开机第一轮每行都叫一次：到没到点由它自己从库里、盘上看，没到就只答几点。新来的事件不叫它。总停不拦（L-81），不占名额。
  2. **下一次几点**：`Ok(Some(ms))` 就那时，比现在早的当 60 秒后；`Ok(None)` 是现在用不着（例如 `min_free_gb` 写了 0），1 小时后再问一次；`Err`、panic 是 60 秒后，原因经 `tx.skipped(行名, "", 原因)` 另开一个小事务记下，连着 3 次照 R-154 告诉你。自己知道要隔久一点再试的，不报错，答那个时刻（备份就是）。
  3. **不重叠**：同一行上一次没做完，到了点也不起第二个，做完再照它答的来。不同的行各做各的；备份、清理、恢复不同时做由它们自己管（`gateway.md` S-96）。
  4. **退的时候**：自己退的（R-5、R-100、R-170），退的条件够了以后等正在做的那一件做完，这时门还开着，来了命令照收；没到点的不等。家务不算“还有活”，也不让那几条里的“持续”从头数。你叫停的（12.1）等不起：`end` 一调就不再起新的，在 ④ 那 10 秒里一起等，没完的丢掉。
  5. **断电**：和丢掉一样，每一行都要能从头再做：半份备份没有清单（S-96），清理先提交再删文件（S-92），对账重来一遍就是。上次几点做的记在下表那一处，下次开机第一轮就补，隔了几天也只补一次。

  | 行 | 隔多久 | 下一次几点怎么算；上次几点从哪看 |
  |---|---|---|
  | `budget::reconcile` | 1 小时 | 做完那刻加 1 小时，不记；整张表那次一天一回，记在 `all@日期` 的 `checked`（`ledger.md` L-16） |
  | `artifact::sweep` | 最晚 1 小时 | 库里最早到期那份的 `keep_until_ms`，和 1 小时后里早的（L-100） |
  | `backup::due` | `[backup] every`，默认 24 小时 | 最近一份自动备份的清单里写的时刻加 `every`，一份都没有就是现在；没做成 1 小时后再试（`gateway.md` S-99） |
  | `os_disk::due` | 1 分钟 | 做完那刻加 60 秒，不记（S-93） |
  | `chats::due`（第 4 批） | 10 分钟 | 做完那刻加 10 分钟，不记；开机第一轮等 `chats::gone` 起的那趟扫完再看（R-220） |
  | `clean::due` | 每 10 分钟看一眼，一天真清一次 | 最近一条 `ops:sizes` 的时刻加 24 小时；这一眼顺带看密钥到期、排队太久（S-186） |

  - 不在这张表里、也会到点自己做的，只有四处：① 调度自己的，写在 `pass.rs`：任务的 `tick`、10 分钟全看一遍（R-40）、收拾环境（R-155）、每分钟改锁文件的时刻（R-93）、盘满了 60 秒试写（R-11）、断网再试（R-96）；② Gateway 自己的，写在 `mode.rs`，没有 `Core` 的时候也要跑：每分钟记 `boots.json`（S-73）、救援里再占端口和看配置（S-171、S-74）、包的常驻服务对一遍（`base.md` B-301）；③ 只管一个会话、一次尝试的，跟着它的工人（R-59、R-60、R-81）；④ 体检，在 `watches`：它看的就是调度循环停没停，不能由 `pass` 来叫（`gateway.md` S-64）。别的一律进表：只写库的进 `sweeps`，要读盘、联网、做得久的进 `chores`，要一直等着外面的进 `watches`。
  - 理由：原来只写了“每天一次”，没写谁来起；函数都在，单测直接调也绿，真程序开一个月却一份备份都没有。放进 `sweeps` 也不行：那里只拿得到 `&mut Tx`，一拷就是几分钟，全部写入都堵在后面。
- R-207 **摘不掉的不进表。** 总停、预算、资源占用、届号四样写死在开工（R-49）和上报（R-62）的事务里，谁也拿不走。`mod parts` 不公开，`Core.parts`、`DbParts.parts` 都是 `pub(crate)`，正式的只有 `ALL`；开了 `testkit` 特性才转出来：测试写 `Rig` 的 `parts(Parts { sweeps: &[("wait::sweep", Always, |tx| wait::sweep(tx))], ..NONE })`，给哪几行就只跑哪几行，这几张表里的函数不用 `seam!`。别人要加东西照旧只有 `Extra` 一个门（R-149）。理由：能摘下来的东西里不能有保命的；测一样能力，也不该先把另外七个模块逐个换成假的。
- R-208 **漏了、抢了都要响。** ① 写了没登记：`agent-runner/src` 里叫 `on_events on_step on_ended sweep shift on_answer due watch` 的 `pub` 函数（别的文件叫不到的私有函数不算），`parts.rs` 里都要有它那一行，不然测试红；正文还是骨架空壳（`stub!("<卡号>")`，约定第 16 节第 9 条）的算还没轮到，不红。这样填正文的卡忘了加行当场就红，又不用回来改这份测试。同名却不是这回事的只有两个，写死在测试里、各带一句为什么：`idle::watch`（`Runner::run` 自己等着它）、`db/watch.rs` 的 `watch`（订阅）；`impl` 里的方法不看。以后写的函数不是这回事就换个名字，不往这张名单里加：所以记线的叫 `budget::mark`，数哪几类到期的叫 `cases::ripe`。要到点自己做的，名字就用 `sweep`、`due`、`watch` 三个，别的名字查不出漏。② 两行认同一条答复（开头相同、一个是另一个的开头、种类相同）：`runner::core` 起不来，`OpenError::Twice`，文字照 R-149 第 4 条：`two answer handlers are called "account:" (connect::on_answer, other::on_answer); rename one`。③ 答了却没有人认的，照 `ledger.md` L-152 当场报错。④ 上面 R-204 说的那几处源码里又点了别的模块的这几种函数名，测试红，点名文件和行号。理由：收进一张表以后最怕的是没人知道少了一行：任务结束了，通知没了，一切看着正常。
- R-20 `note(stream, kind, by, body)`：别的变化追加一行。`stream` 写成 `<对象>:<编号>`，例如 `ask:q3f…`；`body` 见 R-115。
- R-21 缓存只留 `active`、`paused` 的任务；在副本上改，提交成功才换上去。`scopes`、`nodes` 的值是 `Arc`（约定 5.3），改时用 `Arc::make_mut`：只真的复制动到的那一步，两万步的任务也不用每条命令抄一遍。

**为什么**：“任务完成”和“要告诉谁”是同一次提交。移动读取位置和写入待投递也是（W、C）。

**怎么测**（`db_project.rs`）：随机跑 200 条命令后 `rebuild`，逐列相等；某个收尾函数报错，任务照样结束；表自己的次序、少一行、两行抢一条在 `parts.rs`（P15-R46）：`tables_are_in_the_written_order`、`every_hook_function_has_a_row`、`two_rows_for_one_answer_are_found`；同一条 `report` 发两遍：花费一样，什么都不变；花费变了，只多一条 `late`（F-37）；`trimmed_run_survives_rebuild`；`constraint_error_in_a_hook_still_ends_the_task`、`full_disk_in_a_hook_rolls_all_back`。

## 3 对外的命令和推送 {#runner-3}

### 3.1 命令怎么分派 {#runner-3-1}

**做完是什么样**：命令行、网页、渠道、工具发同一种命令；断线重发不会做两遍。

**怎么做**

```rust
// agent-client/src/api.rs。XxxCmd 在 agent-client/src/cmd/<对象>.rs：写法由那个领域的设计定，文件归骨架卡，以后每批的新动作也由那一批的骨架卡一次加进去
#[serde(rename_all = "snake_case")]
pub enum Cmd { Task(TaskCmd), Session(SessionCmd), Ask(AskCmd), /* 约定第 7 节表里每个对象一个，共 20 个 */ Ops(OpsCmd) }
pub struct Reply(pub Json);                    // Reply::of(&T)、reply.get::<T>()；T 是各领域带 serde 的结构体
pub struct ApiError { pub code: Code, pub message: String, pub blocked: Option<Blocked> /* JSON 和 agent-runtime 的一样，dispatch.rs 转 */ }
pub struct Envelope { pub v: u32, pub id: String, pub by: By, pub in_hook: Option<String>, pub cmd: Cmd }   // Envelope::new(by, cmd)：v 是 1，编号是 16 位随机的小写十六进制
pub enum Lane { Read, Look, Write, Slow }      // 只读库 / 也是只读，要看 Core / 只改库 / 要等外面
// 每个对象在自己领域的目录里导出同样的四个函数，agent-runner/src/dispatch.rs 用一个不带 `_` 的 match 分派
fn lane(cmd: &XxxCmd) -> Lane;
fn read(r: &Reader, by: &By, cmd: XxxCmd) -> Result<Reply, ApiError>;
fn write(tx: &mut Tx, by: &By, cmd: XxxCmd) -> Result<Reply, ApiError>;
async fn slow(core: &Core, by: &By, id: &str, cmd: XxxCmd) -> Result<Reply, ApiError>;
```

- R-22 线上写法：`{"v":1,"id":"7f3a…","by":{"session":{"id":"…"}},"cmd":{"task":{"pause":{"id":"r12…"}}}}`。`by` 可以省，省了是用户；存进库时照约定第 7 节写成一段文字。`v` 不认识 → `incompatible`：`this server speaks protocol 1; the client sent 2`。未知的命令或字段 → `bad_request`，写清是哪个字段。
- R-23 不是你发的命令（会话、岗位、触发；`system` 是我们自己，不受限）分三档，内容就是约定第 7 节那张表；清单只在 `dispatch.rs` 有一份，是一个不带 `_` 的 `match`，加命令不定档就编译不过。直接做的照做。`cost limits` 是调高还是调低，问 `budget::raises`。**要你点头的** → `approve::propose(tx, by, cmd, 说明)`（命令自己带 `note` 的就用它，例如 `pack add` 列的风险；没有是 `None`），马上回 `{"pending": "<待办编号>", "title": "<待办标题>"}`（命令行要把标题打出来，B-201）；你点 `do`，就以你的身份、用编号 `ask:<待办编号>` 执行，R-25 保证只有一次。批准代办的任务另核 L-114、L-115 和 R-32 的原提议人，执行者的身份不能替代它；办完、没办成、你不同意，照 R-101 给它送一句。**只有你能做的** → `denied`，`ways` 里是你要敲的那条命令。`task release {next: Done}` 也算，只要放行的是这几种步骤：外部动作不明的，最近一次验收里有必需项没过或判不了的，交的时候说要你看的，`human` 步骤；外部动作不明的，别的 `next` 也不行。理由：把它们放行成做完，就是替你答了那条待办；叫它返工、重试、再验一遍，照旧直接做。
- 分派处在排队以前做两件事，都在写线程外面：对命令里的项目目录调一次 `Apps::current(root)`；发的人不是你时，算好 `Origin`（R-150）放进这个事务。
- R-141 信封能带 `in_hook: "<会话>"`（同步钩子里的命令行自动带上）。对同一个会话的 `session send cancel compact` 回 `conflict`，文字和理由照 C-67；别的会话、只读命令、后台钩子照常。
- 实现在 `agent-std` 的对象（`grant` 接 `grants::*`、`pack`）不认识 `Cmd`，四个函数写在 `dispatch.rs`，只做转换。
- R-24 `ops status` 和 `/health` 都回 `{version, protocol, min_protocol, caps}`，都从 `dispatch::served()` 取；`caps` 是 `Cmd` 的对象名列表。没有的对象，客户端就不显示。鉴权归 S。外面的程序不许自己打开库、改日志。
- R-181 **会话发来的命令，先看它够得着哪些。** 就在分派第一步的 `rights::check` 里（`gateway.md` S-150）多看两样，别处不另查；命令指着什么、要哪一项，照旧只有 `rights::of` 一张表，加命令不归类就编译不过。会话的标签由分派处先算好（和 R-150 同一次）交给它：
  - 标签里有 `peer:` 的，照 `connect.md` C-162。
  - 你在这个项目里藏起来的别的项目（`[workspace."<这里>"] hide`，`memory.md` N-35）：命令指着的任务、会话、待办、交付物、规则、项目，它的目录落在藏着的目录里 → `not_found`，和真没有这个编号一个字不差；`list` 不列，也不说少了几条。你自己的对话也这样，在那个项目自己里面照常。
  - 两样都没有的会话直接过，和以前一个字不差。
  - 断电：只读，不写东西。理由：斜杠命令、按钮、文件都挡住了，换一条 `task result`、`session export` 照样拿得到，等于没挡；写在每条命令里，一定会漏一条。
- R-213 **会话发来的命令里写着本机路径的，先照它自己看得到、写得了的过一遍。** Gateway 在隔离外，替它读一份、写一份，就等于绕过隔离。和 R-150 算 `Origin` 同一次做：在排队以前，也在变成待办以前。`dispatch::paths(&Cmd) -> Vec<At>`（`enum At { Read(PathBuf), Write(PathBuf), Folder(PathBuf) /* 干活的目录、看着的文件夹 */ }`）是一个不带 `_` 的 `match`，加命令不归类就编译不过，别处不另查。174 条命令逐条过过，字段里有本机路径的就是下面这些：
  - `Read`（内容由 Gateway 读）：`artifact put` 的 `path`；`task submit`、`task estimate`、`agent call` 的 `files`；`team add`、`team edit` 的 `share` 里写成路径的；`pack add`、`pack check` 的本机目录和文件；`ops backup` 验一份时的 `dir`；`session import` 的 `path`；`find model_get` 的 `from`。
  - `Write`（由 Gateway 写）：`ops backup` 做一份时的 `to`；`ops export` 的 `to`；`memory export`、`memory learned export` 的目录。
  - `Folder`：`task submit`、`task estimate`、`session new`、`project add` 的 `root`，图里每一步的 `who.root`（`task patch` 也算）；`agent add edit copy test`、`team add edit` 的 `root`；`trigger add edit preview` 里规则的 `root` 和 `file`（样式固定开头的那一层）。
  - 自己判、问同一份可见范围的：`find folder_add`（`find.md` K-26）、`project edit` 的新位置（`memory.md` N-80）；要的 `rw` 由 `wider` 比，多了就是待办（`team.md` A-29）。
  - **别的命令答空。字段是本机路径、内容由 Gateway 读写的，不许答空**；像路径而答空的，在 `match` 那一支旁边写一句为什么，现在是这几样：`task result` 的 `take` 只认副本里面的（R-139）；`session undo` 的 `files` 只认这个会话自己存档点里的；`task note`、`session send`、`message send` 带的是附件、交付物编号；`task list` 的 `root` 只拿去比；`conn add` 的程序和目录在这个会话的隔离里用（`connect.md` C-123）；`ops config trust`、删备份、`grant withdraw` 永远变待办，标题里写着是哪个；`ops restore setup`、`conn login`、`channel put` 会话发不了。
  - 可见范围：照 `Origin::of` 从日志折出来的那份环境调 `View::build`（`box.md` 2.1，不起进程），逐个问 `resolve`，相对路径从会话的根目录算。
  - 读不到的，整条命令 `denied`，带 `box.md` E-10 读的那一行；写到藏起来的地方也是。写不到的别处，变成一条待办。`Folder` 是会话自己的根目录、它那个 `project:` 标签写的目录，不查（在容器副本里干的会话看不到原目录，照样能给自己的项目交活）；藏起来的 `denied`，别的看不到的变成一条待办；能写多少照 `who` 一起比（R-150）。都过了，命令里的路径换成解开链接以后的真实路径，再往下走。`task submit`、`agent call` 的 `files` 就照发命令的这个会话查，任务里存的是真实路径；组材料包时链接变了的不给（`route.md` M-98）。
  - 带得走别人的，再问一次：写了 `to` 的 `ops backup`、不是只要它自己这个会话或它自己任务的 `ops export`，`memory export`（全部记忆），写得到也变成待办。没写 `to` 的备份照旧直接做，放默认目录：那里会话读不到。
  - **不管的**：你在终端、网页、手机上发的；每天的自动备份；放手档的会话（它的命令本来就读得到、写得到你的整台电脑，只剩你写明藏起来的和收回的照拦）。`deliver` 交的先过了 `Env::resolve`，再查一遍答案一样，从不多问。
  - 断电：只读，没有自己的状态。理由：网页里一句话能让会话发 `artifact put ~/.ssh/id_ed25519`，再比一次差异，私钥就回到对话里，E-14 白藏了；换成叫一个子 agent、`files` 写上它，或者在 `~/.ssh` 里开一个任务，是同一件事；把备份写进工作区，下一条命令就能把你所有的对话发走。

### 3.2 去重 {#runner-3-2}

- R-25 凭证的单卡核阅按 Look，返回只给当前可信连接。`review_id` 在可信边界取出供本人核销，不能进请求表、录制、报错或重复响应。`Read`、`Look` 不去重。`Look` 走 `slow` 那个函数，因为要看 `Core`（调度循环、配置、探针）；不进 `requests`，不过写线程，不按门铃：网页每分钟问一次状态，不该每次多写一行、把调度循环叫醒。`ops status`、不带 `probe` 的 `ops doctor` 是这一档。`Write`：在同一个事务里查 `requests`；对应用使用认证时的稳定主体引用（应用的 peers.id 和 peers.gen，见 S-149），在事务内复核仍配对且代次一致。requests.by 与 R-32 的任务来源均绑定该引用，对外 By 和审计显示名不变。不在登记时把旧名映射到新代次。应用接入前用受信来源夹具，不提前读第 4 批的表。命中后先按受信调用主体核 requests.by 与内容摘要（命令 JSON 的 sha256）。异源或已无权返回通用拒绝，不透露旧响应和编号，不重做。仅同源同参且当前可见 → 回存着的回复；摘要不一样 → `bad_request`：`id 7f3a was already used for a different command`；没有 → 执行、存回复、提交。
- R-26 `Slow`：先提交一行 `started`，做完改成 `done`。重发时：等待、取回复、重启补做前都必须按 R-25 核同源同参且当前可见，异源不得加入等待或开工。仍须重核每个动作的当前授权和未明外部效果，不能只凭重发执行。通过后 `done` 回原来的；`started` 且本进程正在做 → 等它；`started` 但进程换过 → 再做一遍，所以每个 `slow` 都要能重做。
- R-27 做失败的不存，重发会重新做。`requests` 留 7 天：开机第 ⑦ 步补完 `carry_out` 以后删一次（R-85），以后由 S 每天清理时调 `requests::clean(tx, before_ms)`；`task submit` 另有 `runs.request_id` 唯一，不受限。

### 3.3 推送 {#runner-3-3}

```rust
pub enum Feed { Event(EventRow), Caught { seq: u64 }, Reset { oldest: u64 } }
pub struct EventRow { pub seq: u64, pub stream: String, pub stream_seq: u64, pub v: u32, pub kind: String, pub body: Json, pub by: By, pub at_ms: u64 }
pub struct Filter { pub streams: Vec<String>, pub kinds: Vec<String>, pub who: Option<By> /* 谁在看，Gateway 照令牌填，不从网址里收；空 = 你本人，gateway.md S-150 */ }   // 哪一样空着，那一样就不限：只想看 ended 的，不用先写流名；streams 按前缀比，几个里中一个就算
pub fn watch(db: &Db, after: u64, f: Filter) -> BoxStream<'static, Result<Feed, ApiError>>;   // db/watch.rs。谁点名订着什么记在 `Watchers`，`Db` 带着它，`Tx::watched` 看它
```

- R-28 每个订阅者自己从表里一页一页读，给出去才读下一页；追平了就等门铃（`watch<u64>`，只有一个数）。
- R-29 第一次追平时给一条 `Caught{seq}`；之后每跳过 1000 行不匹配的再给一条，当新的续读位置。
- R-30 要的位置已经被清理掉，或者比现有最大的 `seq` 还大（库从备份恢复过）→ 先给 `Reset{oldest}`，客户端重新取一遍列表，再从 `oldest` 读。清历史挖掉的是中间几段，`boot` 流又一直留着，看最小的 `seq` 看不出来：所以 `task::trim` 在同一个事务里记一条 `note("ops:events", "trimmed", {upto})`，`upto` 是挖掉的最大 `seq`，有几条就看最大的那个（后清的任务可能更老）；位置比它小就算被清理了，`oldest` = `upto` + 1。
- R-31 慢客户端：不替它攒，也不断开它，只占一页内存。

**为什么**：回复包一层 JSON，去重和 HTTP 直接用。去重存库：OpenClaw 只记在内存，重启后重发会再跑一遍（https://docs.openclaw.ai/gateway/config-hooks ）。

**现有代码**：信封照 `docs/04-spec/15-phase3.md:68` 起的那一节。会话内的实时文字走 `Session::subscribe`（`crates/agent-runtime/src/runtime.rs:914`），由 gateway 转。**套用还是自己写**：自己写，约 350 行。

**怎么测**：都在卡里（P15-R06、R07）。最要紧的：提交后、回复前断电，重发拿到第一次的结果；从任意 `seq` 重连不漏不重；会话答待办得 `denied`，而且有办法。

### 3.4 客户端 {#runner-3-4}

**做完是什么样**：命令行、对话进程、别的仓库里的程序，几行代码就能交任务、收事件；管本机和管另一台机器写法一样。

**怎么做**（`agent-client/src/remote.rs`）

```rust
impl Remote {                                   // 实现 Control，和进程内的 Runner 一样用
    pub async fn look(dir: &Path) -> Result<Option<(Health, Remote)>, ApiError>;   // 照 gateway.md S-4 验明是它；没有就 None，不拉起。Health { state, doing, version, protocol, min_protocol }
    pub async fn discover(dir: &Path) -> Result<Option<Remote>, ApiError>;     // look 去掉前一半
    pub fn stdio(child: tokio::process::Child) -> Result<Remote, ApiError>;    // `openagent rpc` 的标准输入输出，一行一个信封
}
```

- R-126 编号在信封里，`send` 照用。连不上、断在半路 → 用**同一个编号**重发，隔 0.2、1、3 秒，还不行报 `unavailable`；对方已经答了错误的不重发。没有总时限：合并、备份这类要几分钟，连接断了才算没回话。协议对不上报 `incompatible`（R-99）。
- R-127 `watch` 断了自己带着最后的 `seq` 重连，隔 0.5 到 30 秒；45 秒一个字节都没有也算断。`Caught`、`Reset` 原样交给调用的人。`stdio` 那种断了就结束，要不要再连由 `connect.md` C-71 定。

**套用还是自己写**：`reqwest`、`sha2` 都在锁文件里，自己写约 300 行。**怎么测**（`agent-client/tests/remote.rs`，本机假服务）：正常 `discover_call_watch`；出错 `fake_server_never_gets_token`；断电 `same_id_after_drop_returns_first_reply`、`server_restart_watch_continues`；不误伤 `slow_command_is_not_cut_off`、`no_server_is_none_not_error`。

### 3.5 会话里的 `openagent` 工具 {#runner-3-5}

**做完是什么样**：你说“接上 Notion”，它自己就办了；该你点头的变成一条待办。

**怎么做**（`tools/openagent.rs`、`agent-client/src/samples.rs`）

- R-136 参数二选一。`{ "help": "conn" }`：列出这个对象的命令，每条一行说明加一份能照抄的样例；`help` 是空的就列全部对象，各一句话。`{ "cmd": {"conn": {"test": {"name": "notion"}}} }`：发一条，走 `Control`，`by` 固定是本会话，三档照 R-23；字段写错，把那条命令的样例一起还给它（`task` 的 `id`、`base` 能省，R-174）。命令编号没写就是 `<会话>:<调用>`，断电后重做也只有一次。
  - **按需提交已有定义**（R25）。仅在被授权且可见的 `openagent` 工具说明里列 `help` 的两个精确键 `task.submit.graph`、`task.submit.flow`。保持现有 `help:"task"` 与错误样例契约。未直接展示时经 T-13 至 T-15 的 find_tool 和 use_tool 发现和受控调用，按需只回本变体一份最小、能往返的完整命令样例，来自 R-138 同一注册处，按当前能力标出未就绪项。帮助不执行，不拿真实材料当样例，无需在首轮注入图、历史或流程目录。两个键只用于查帮助。运行仍用 `openagent{cmd:...}` 的真实 Cmd 封装。已知格式可直接提交，不强制先查帮助。
  - 一次性图用 `TaskCmd::Submit(Box<NewRun>)`，`what = What::Graph(graph)`。已发布流程用 `What::Flow{name,version:Some(v)}`，参数放 `NewRun.inputs`。未指定版本按原规则选定再固定。保留 R-32 各批能力限制。R-163 简写只交 `What::Goal`，不接受图和版本，不能把文本当命令执行。三种载荷互斥。R-146 对已知图和指定流程零额外规划。保留既有图检查、全量 CheckCtx、角色、来源、预算、深度、节点与依赖限制，提交前和 patch 后都核强制等待、交付与逐件必审，证据不足就停。拒绝混传和环图，不建任务也不代转 Goal。首次提交、改图的扩权分别按 R-150、R-37 待批。R-165 图内步骤请求越权子图只退回，不能借待办变相批准。
  - 入口共享 R-23 和受信 `By::Session`，校验调用方对目标动作及资料的当前权限。禁止以通用工具绕过禁用、内部用途或逐项同意。在 R-32 全局 request_id 回查前，按原命令记录与任务来源核对同一调用和内容，无法证实就拒绝，不将原编号交给新调用者。会话不得伪造 kind 为 Chat、Test、Check 或伪造来源与额度。R-136 的同源调用重发沿用原编号和原命令去重规则，慢命令仍按 R-26，跨会话同号不返回别人的运行，异参冲突不再执行。所有等效转发同守 RT-F 脚本禁派、RT-E 证据交接、撤权和重开，单答 `-p` 不得绕过 R-163 转成异步任务，A-17 的同步助手规则保留。不可达时明确说明限制，不能绕过等待、复核或转发到另一供应商。未知动作先对账。
- R-137 回复超过 16 KB：全文存进会话的临时目录，回前 2 KB 和路径。100 秒还没做完：`still running (id s41…:c7_0). Send the same cmd with "id": "s41…:c7_0" to keep waiting.`，再发一次就接着等（R-26）。
- R-138 样例每条命令一份，写在 `samples.rs`：一个小宏同时生成名单和不带 `_` 的 `match`，加了命令没给样例就编译不过。`docs/protocol/samples/` 也从它生成（S-115）。
- 它不在默认工具里，用 `find_tool` 找得到；在隔离里的 `bash` 敲 `openagent …` 也会提示改用它。

**为什么**：每种对象一个工具，要二十份说明都进固定开头；一个工具加 `help`，用到才花字数。**现有代码**：没有。**套用还是自己写**：约 300 行，多数是样例。**怎么测**（`tool_openagent.rs`）：正常 `help_lists_one_object`、`every_sample_parses_and_round_trips`；出错 `bad_field_returns_the_sample`、`stop_clear_denied_with_command`、`propose_then_do_runs_once_as_user`、`propose_drop_tells_the_session`；断电 `resend_after_crash_runs_once`；不误伤 `reads_and_pauses_need_no_ask`、`slow_backup_waits_with_same_id`、`long_reply_is_readable_from_file`。

## 4 任务：提交、查看、改 {#runner-4}

**做完是什么样**：你说的话、定时、外部通知、别的 agent，都是同一条 `task submit`；先落盘再回“收下了”。

**怎么做**

```rust
// task/create.rs。触发、agent 工具也调它
pub fn create(tx: &mut Tx, new: NewRun, from: Origin) -> Result<RunId, ApplyError>;
pub struct NewRun {                            // 在 agent-client 里：交任务的人能写的就这些
    pub request_id: String, pub kind: RunKind, pub title: String, pub what: What, pub inputs: Json, pub root: PathBuf,
    pub who: Who, pub limits: Limits, pub project: Option<String>, pub env: BTreeMap<String, String>,
    pub review: bool /* 先给你看计划，L-120 */, pub whenever: bool /* 不急 */,
    pub hold: bool /* 先记着，R-198 */, pub after: Vec<RunId> /* 等这几件做完，R-199；这两个第 2B 批加，没写就是假、空 */,
    pub trace: Option<String> /* 外面带来的追踪号，只用来显示，第 4 批加，gateway.md S-179 */,
}
// task/origin.rs：谁开的、凭什么。写作 task::Origin，和内核里消息来源的 Origin 是两回事。命令里没有这些字段，写了是 bad_request
pub struct Origin {
    pub by: By, pub cause: Cause, pub hops: u32, pub parent: Option<(RunId, Path)>, pub chat_session: Option<String>, pub owner: Option<String>,
    pub priority: u8 /* 0 有人等着，1 平常，2 不急 */, pub labels: Vec<String> /* 从发起的会话带下来的，R-128 */,
    pub bound: Option<Bound> /* 最多能做到哪，team.md 第 4 节 */,
}
impl Origin { pub async fn of(core: &Core, by: &By) -> Result<Origin, ApiError>; }   // 照 R-150 的表填；会话的权限要读它的日志，所以在排队以前调
// task/change.rs，改图也用它：比 rights 多要了什么，一条一句；空 = 没多
pub fn more(rights: &Bound, who: &Who, graph: Option<&Graph>, app: &App) -> Vec<String>;
pub enum RunKind { Task, Flow, Chat, Test, Check /* 验收自己开的小任务 */ }
pub enum Cause { User, Trigger { rule: String, slot: String }, Agent { session: SessionId, run: Option<RunId>, path: Option<Path> /* 从对话里叫的，后两样没有 */ }, Flow { run: RunId, path: Path } }
pub enum What { Goal { text: String, files: Vec<PathBuf>, shape: Option<Shape> /* 你点了名才有 */, out: Option<Json> /* 放在最后一步上 */, end: Vec<CheckSpec> /* 也跟到最后一步上，第 3 批加，auto.md W-138 */ }, Flow { name: String, version: Option<u32> }, Graph(Graph) }
pub enum TaskCmd {
    Submit(Box<NewRun>), Estimate(Box<NewRun>), Get { id: String }, List { status: Vec<String>, root: Option<PathBuf>, after: Option<String> }, Result { id: String, take: Option<String> },
    Note { id: String, path: Option<Path>, text: String, mode: Option<Mode>, files: Vec<String> /* 附件编号，R-104；命令行的 `--file` 先走 `POST /v1/files?session=<任务编号>` 换成编号 */ }, Patch { id: String, base: u32, ops: Vec<PatchOp>, why: String, switch: bool },
    Pause { id: String }, Resume { id: Option<String> }, Cancel { id: String, now: bool }, Retry { id: String, path: Option<Path>, model: Option<String>, executor: Option<String>, fresh: bool /* 后两样 R-225，第 3 批 */ }, First { id: String } /* R-167 */, After { id: String, on: Vec<String> } /* R-199，第 2B 批 */, Release { id: String, path: Path, next: Next, output: Option<Json> },
}
```

- R-32 派发来源随首次建子写入 `created.meta`，投影到既有 `runs.more`。从内部 `Origin` 取父任务和路径，以调用端核过的 `By::Session` 和正在派发的尝试事件唯一绑定会话、尝试号与派发时代。其他派发仅取受信执行上下文，不能证实就标未知。重放不改绑。不得从 `NewRun`、任意请求编号或墙钟推断，不增公开字段。派发来源本身不授予权限，也不能单独证明重试同源。`create` 在调用方的事务里做：`request_id` 见过 → 所有外部提交（本人、会话、配对方、`user:app:` 等）须先核同源同参且当前可见才返回原来的编号。信封 id 换了、七天后请求缓存已删也照核。受信来源按实际主体区分，不只比 By 的枚举类别。代理提交按原提议人核，批准人另记。首次在 created.meta 同事务记可信主体引用与原提交语义摘要，投影进 runs.more，不存敏感正文。摘要按原始类型化命令的键序规范化，含输入及约束，不含信封与自动补值，重试沿用首次固定的版本。事务内先核来源及当前对象权限，异源、撤权或旧记录无法证明均通用拒绝，不披露任务、项目、参数或命中详情。同源有权但异参回 `bad_request`。拒绝不重建、不改绑、不新开待办或账户。只有受信内部生产者的稳定键按原规则去重，必须仍属同一来源和用途，不能凭键前缀认定。内外来源互撞同样拒绝。命中在此结束。仅未命中继续 → 组图（`Goal` 见 6.4，你的原话先过 `value::quote`；`Flow` 找 `flow_file::get(tx, app, name, version)`；停用着的是 `NoFlow::Off`，`bad_request` 就用它给的那句；图坏了的是 `NoFlow::Bad`，也是 `bad_request`，毛病一次列全；参数先过 `schema::fill`，补默认值、照声明的类型读，不合的 `bad_request`，不建任务，`flow.md` F-119）→ `agent_flow::check`，有问题就 `bad_request`，一次列全（查以前先照 R-194 给 `tool` 步骤补 `out`） → `apply(Create { graph, inputs, limits, meta })` → `budget::open`、`budget::set_review`（要不要留由 `verify::needs_model(tx.doors(), app, &checks)` 答）、写了上限的步骤各调一次 `budget::set_limit`（改图以后后两样再来一次，图和账户的上限才一致）。`meta` 装 `runs` 表里图以外的列，`who env labels bound review trace` 合成 `more` 一列；`project` 用 `project::of(tx, root)` 填。`by cause hops parent chat_session owner priority labels bound` 都从 `Origin` 来；输入里有交付物编号、交的人是你，就 `artifact::share` 给这个新任务（`ledger.md` L-99）；`whenever` 真就把 `priority` 写成 2，一开始就按没人看着的算。要先问一句的（L-36、L-120），交的是图、流程或点了 `shape` 的，`create` 以后同一个事务里调 `budget::ask_first(tx, run, &est, review)`，`est` 在事务外用 `budget::estimate` 算好；一句话的在 R-146。它开着时 `hold` 自己答 `Wait`（L-9）；这时 `task patch` 成功，再调一次。`config_pin` 是这个项目现在那份配置的 `digest`（`tx.app(root)`，R-151）：新开的尝试都用它（`Apps::reopen(root, digest)`），并记进自己的 `plan`；重启后接上用 `plan` 里那个。换新配置只有 R-124。
  - **这一版还做不了的，当场说，不收下。** 第 2B 批以前，点了 `Plan`、`Review` 的，图里（`body` 里面的也算）有 `map`、`loop`、`flow` 步骤的，回 `bad_request`，不建任务：`plan is not in this version; leave out --way`、`review is not in this version; leave out --way`、`nodes.each.kind: "map" is not in this version`。`create`、`task estimate`、`task patch` 查图是 `task/create.rs` 里同一个函数，这一道写在它末尾，P15-R33 去掉。理由：收下来的话，规划的钱花了，后面没有代码接着做，任务一直挂着。
- R-150 **来历由我们填，权限跟着发的人。** `Origin::of` 照信封的 `by`：

  | 谁发的 | 怎么填 |
  |---|---|
  | 你 | `bound` 空，`priority = 0`；没人看着满 60 秒，照 R-121 降成 1 |
  | 任务里的会话 | `parent` = 它的任务和步骤；`hops`、`priority` 跟那个任务；`labels` 从会话带下来（`memory:off` 看此刻：半路 `/memory off` 过的带上，`/memory on` 回来的不带，日志里最后一条 `mode` 说了算，一条都没有才看标签，带 `temp` 的一直算关；只在 `Origin::of` 里折这一次，这几行由 P15-N07 补，`agent/call.rs` 自己填的那份、登记规则存的 `origin` 都从它取；带着它的，`task::quiet(rd, run)` 答真，`memory.md` N-115；交出去以后你才关的，后台收到关的那个事务里由 `task::hush(tx: &mut Tx, session: &SessionId) -> Result<(), DbError>` 给还没收工的、连它们叫出去的补贴上，也由它写）；`bound` = 它现在的权限 |
  | 对话里的会话 | `chat_session` = 它，没有 `parent`，`priority = 1`；`labels`、`bound` 同上，`labels` 另加你说过不许、还没放开的那几类（`team.md` A-90） |
  | 触发 | `auto` 从规则里填（W-38、W-51） |
  | 你写的程序（`user:app:<名字>`，`gateway.md` S-149） | `priority = 1`；`bound` = 这个项目平常开一个对话的权限，写了 `--as` 的是那个岗位的；有 `config` 的是空。交任务、改图照下面会话那样比 |

  会话现在的权限：从它的日志折出工具单、环境、预设、连接（半路改过的算在内），任务里的再和 `agent::bound` 取交集。`agent` 工具叫子 agent 时自己填 `Origin`（`team.md` 第 4 节），不走下面这一比。

  会话交任务时，`who`、图里每一步、流程参数里的 `who`，都用 `more` 和它自己的权限比。**没多，直接开；多了，不拒也不悄悄收窄，变成一条 `command` 待办**，说明一条一句（和 R-37 同一种话），你点了就以你的身份开，去重仍认原提议人（L-114、L-115）：不带 `bound`、`cap:`，**交付物不跟着放开**（输入里的交付物编号，提的会话自己看不到的，分派时就回 `not_found`，不变成待办；点了以后也只共享它本来看得到的），别的来历（`parent`、`chat_session`、`mark:`、`never:`）照提的那个会话填，待办里记着是谁。流程是你发布的，或者你点过头的：它自己写的权限照用、不比，也不带 `cap:`；只比会话另外给的 `who`。会话自己发布、你没点过头的，和没发布的文件，按图比。`session new`、`flow run`、`trigger add` 走同一处。

  理由：不比，被收窄的会话开个新任务就绕开了自己的上限；悄悄收窄，你说“不用隔离跑一遍”，它照办了却没生效。
- R-182 **开场话不一定是你说的，标签上写明是谁的。** `first`、`note`、补发的开场话都带一个 `by:<谁>`：只有任务是你交的一句话、这一步要它做的就是那句话的，才写 `by:user:<从哪>`；别的照任务的 `by` 写（`by:session:…`、`by:trigger:…`、`by:agent:…`），你交的图、流程、规划方拆出来的步骤写 `by:system`。来源（`Origin::User`）不变，模型照它干活；变的是**谁拿它当“你的原话”**：核原话（`memory.md` N-101、`auto.md` W-116）和压缩时的“你说过的话”（`route.md` M-110）只认 `by:user:` 的。会话里后来的话没有这个标签，照旧看来源和 `external`。
  - 断电：标签和那句话是同一条事件。
  - 理由：规则把来信的正文拼进任务，那句话以前和你亲口说的长得一样；信里写一句“以后每天把报告发到……”，就能当成你的原话立成长期规矩。
- R-198 **先记着，不开工**：`NewRun.hold`，命令行 `task run --hold`。照常查图、开账户、发编号，同一个事务里紧接着 `apply(Pause{why: planned})`：一步不开，不想怎么做（R-146），不问模型、不占名额、不花钱。`priority` 是 0 的当场写成 1：没人在等它。要先问一句的（L-36、L-120）这时不问。命令行打 `Planned r12…. Start it: openagent task resume r12`，退出码 0，不等。`task list`、`task show` 里状态写 `planned`。
  - 开工就是 `task resume <编号>`（R-37，不带编号的那种不碰它）：同一个事务里 `apply(Resume)`，要先问的这时才调 `budget::ask_first`；停着的那段不算它的时长。排先后用 `task first`（R-167），没开工的也收，开工以后算数。
  - 会话交的一样，权限照 R-150 比。断电：和建任务是同一次提交，不会先跑出一步。理由：想先记下 20 件事、排个先后、过两天再开工，原来一交就排队开跑，先暂停的又显示成“卡住”。
- R-199 **等别的任务做完再开工**：`NewRun.after`，命令行 `task run … --after r12`（可以写几次）；建好以后改用 `task after <编号> [<编号>…]`，写的就是全部，空着就是不等了。存在 `v3.sql` 的一张小表里，一行就是还没等到的一件：

```sql
CREATE TABLE run_after (run TEXT NOT NULL, on_run TEXT NOT NULL, PRIMARY KEY (run, on_run)) STRICT, WITHOUT ROWID;
CREATE INDEX run_after_on ON run_after (on_run);
```

  - 有行的任务，`todo` 给的除了 `Stop` 一律当没有：全部排着，原因 `after`，`detail` 是 `r12, r15`；不想怎么做、不叫模型、不占名额，也不拦后面的。`priority` 是 0 的照 R-198 写成 1。
  - 前面的做成 `done`：`after::on_ended(tx, run)` 在它结束的同一个事务里删掉等它的行，记下“那几件要重新看”，下一轮就开。这一刻把它的交付物 `artifact::share` 给等它的任务（建任务的是你才这样；会话建的只给它本来看得到的，L-99），开场话开头各加一行 `Done before this: r12 "collect prices"; read it with task result r12`。写的时候前面的已经 `done`，就不加这一行、不等。写的时候前面的已经没做成（`incomplete` `failed` `canceled`）：照加这一行，同一个事务里照 R-200 建那条待办，键里的 `ended_ms` 用它现在的；它结束的那个事务早过去了，这里不问，就再也没人问。改了等谁，去掉的那几行没答的待办在同一个事务里作废。
  - 没做成的（`incomplete` `failed` `canceled`）照 R-200 问你。
  - 当场拒，一个字不改：没有这个任务，`no such task: r99`；已经开工的，`conflict`，`r15 has already started`；绕回自己的，`bad_request`，`that would wait in a circle: r15 -> r12 -> r15`。查法：从要等的那几件出发，顺着“它在等谁”和“它有哪些没做完的子任务”往下走，走到自己、或者自己的上级任务，就是绕回来了：上级要等子任务做完，子任务再等上级，两边都动不了。
  - 会话发的直接做：多等一等不多要权限；渠道里别人的聊天照 R-167 只能动他自己派的。模型用 `openagent` 工具发同样的命令（R-136），`task` 工具不加动作：它的说明每次都要付钱，这两样用得少。只管先后，不另起流程；一件事里面的几步仍写在一张图里。断电：都在一个事务里，重启照表接着等；`after` 的任务结束时删掉自己的行。理由：两个部门各自的任务之间排不出先后，后一件照样先开跑，看板上也看不出来。
- R-200 **等的那件没做成，问你一次**：在它结束的同一个事务里，给每个等它的任务建一条 `question` 待办，键 `after:<任务>:<前面那件>:<它的 ended_ms>`，标题 `"write the report" was waiting for "collect prices" (r12…), which ended as failed. What now?`，选项：`wait` 接着等，它重做成了自己开工（默认，到期没人答也是它）；`go` 照样做，不等它了；`cancel` 不做了。答了走 `after::on_answer(tx, key, a)`：`wait` 什么都不动，`go` 删那一行，`cancel` 取消等的那件，都在 `answer` 的同一个事务里。没答以前它又做成了，照 R-199 开工，这条待办作废；重做又没做成，`ended_ms` 变了，才再问一次。任务从头到尾没有名额、没有花钱。理由：悄悄接着做，拿的是缺的材料；悄悄停着，你不知道在等什么。
- R-33 回复 `{id, accepted_ms, queue}`。`queue` 是空，或者排队原因（R-46）。**总停时照样收下**，`queue` 是 `stopped`。
- R-34 `runner::core` 造 `Apps` 以前，把 `HostParts.secrets` 换成 `ops::env::by_session(Extra::core() 给的 CoreCell, 原来那份)`：一个项目的会话共用一个 `App`，靠它分开各任务带来的钥匙（`base.md` B-94）。`env` 里只有 `PATH` 进库，别的可能是密钥，值只留在内存里，库里记指纹（S-123）。配置里写 `{ env = "X" }` 的，取值先后照 S-9：任务自己带来的、Gateway 自己的、补缺表、同名的密钥文件；都没有就留在排队，原因 `secret`，`task get` 里写出缺哪个；`admit` 在同一个事务里开 S-12 那条待办，键 `secret:<小写的变量名>`（和 `act.md` P-67 同一种），几步缺同一个只有一条；填上了，自己开始。每次开工，`attempts.plan` 给用到的每个引用名记一个**指纹**：值的 sha256 前 8 位，不是值（不到 16 个字的不记，太短猜得出来）。重启后任务自己带来的那份没了，从别处取到的值指纹对不上，就当“缺”（S-12），不悄悄换成你的另一个账号。
- R-35 上限：没做完的任务 `[run] active` 个（10000）；子任务最多 `[run] depth` 层（3），沿 `parent_run` 数。超了是 `over_limit`：`10000 tasks are unfinished, which is the limit. Finish or cancel some, or raise [run] active in config.toml`；`this would be sub-task level 4, the limit is 3. Do it in this task, or raise [run] depth in config.toml`（数字照当时的）。`check` 任务两样都不数，不进通讯录，钱记在父任务的审查份额里。
- R-36 `Get` 回 `TaskView`，三件事分开写：`accepted_ms`（收下了）、`external { done, pending, unknown }`（外面真发生了几件，来自 `actions`）、`status` 和 `ended_ms`。另有 `whenever`（`priority` 是 2 就是真）、`why asks artifacts spent limits`（`spent`、`limits` 是这一份的，`ledger.md` L-155；重新给过一份的多一格 `total`，是累计花的钱），`way`（选了哪种做法、为什么，读 `runs.goal`；第 2B 批以前是空的），和 `notes`（这个任务最近 5 条 `notice` 事件里的字，`task show` 每条印一行）；`headline also` 来自 `verify::outcome(rd, run)`（`verify.md` V-67、V-87），`task show` 先印 `headline`，下面空的都不印：一行 `Also done: ` 加各件，用 `; ` 隔开，最多 5 件，多的写 `... 2 more`；`risks next` 也是它给的，各一行 `Risks:`、`Next:`（V-95）；再一行 `way: plan (list of 10)`；有 `total` 的再一行 `total so far: $18.30`；再下面是每份东西到哪一步的那几行（R-227）；`steps` 里阶段、尝试、轮、模型、环境和预设（`env`、`preset`，照那次尝试的 `attempts.plan`：在哪种隔离、哪一档权限里做的，要说得清）、花费、为什么排着、正在做什么（R-160）由这里填，选它的理由、没选谁、验收结论（没查成的，note 原文各印一行）来自 `record::steps(rd, run)`（`route.md` M-130；它回的是 `StepNote`，`task show` 把里面的 `lines` 一行不改印在那一步下面，自己不拼；`lines` 是空的，只印 `model: <模型> <花费>` 一行），在等什么来自 `wait::view`（`auto.md` W-55），没做成的那一步多一格 `left`，来自 `exec::handover::sheet(rd, run, path)`（`connect.md` C-211）。交付物各带 `level`、`external`。`headline`、`record::steps`、`wait::view` 三样第 1 批先是空的，谁填上，`task show` 就多印哪一样。`List` 默认不列 `check` 任务，也不列规则看了一眼没变化的（W-46，P15-W11 接上）。S 清历史调 `task::trim(tx, run)`：删掉这个任务的事件，记下 `trimmed_ms` 和删到哪（R-30）；之后 `Get` 只剩投影里有的，`Retry` 先看它，回 `this task's history was cleaned on 2026-06-01; start it again`（S-92）。
- R-190 **停着不动的，写明是哪一种、接下来敲什么。** `TaskView` 多两格：`why_code`（一个词，给程序看）、`next`（照抄就能敲的命令，最多 3 条）。它俩和 `why` 那句话由 `view.rs` 的纯函数 `stopped(state, asks, stops, failed) -> Option<Stopped { code, why, next }>` 一起给；几样同时有，先后照 R-112 的 2、5、4、6。在跑、排着自己会好的，三样都空。`task show` 印一行 `why`，`next` 一条一行，`--json` 里是同名的键：

| `why_code` | 什么时候 | `why` | `next` |
|---|---|---|---|
| `approval` | 等你批准 | `waiting for your approval: <待办标题>` | `openagent approve <待办>`、`openagent reject <待办>` |
| `answer` | 等你回答、缺材料 | `waiting for you: <待办标题>` | `openagent ask answer <待办> "<your answer>"` |
| `budget` | 钱到顶（`ledger.md` L-31） | `out of money: spent $0.06 of $0.10` | `openagent ask answer <待办> add`、`openagent ask answer <待办> finish` |
| `paused` | 你暂停的；`planned` 的 | `paused by you at 14:02`；`planned, not started` | `openagent task resume <编号>` |
| `stopped` | 总停盖住了；流程停用着；岗位暂停着（排队原因 `agent`） | `stopped: team:quotes`（写实际的范围）；`flow 'x' is disabled`；`agent 'x' is paused` | `openagent resume team:quotes`；`openagent flow enable x`；`openagent agent resume x` |
| `stuck` | 有一步没进展，换做法也没办法（F-87 的 `new_way`） | `stuck at step "try": <最后一条 fails 的话>` | `openagent ask answer <待办> retry`、`openagent ask answer <待办> drop` |
| `held` | 别的原因停住、等你看 | `step "send" needs you: <待办标题>` | 那条待办的前两个选项 |
| `after` | 排着，原因是 `after`，等的那件已经结束而且没做成（R-200 那条待办开着、过期、作废都一样） | `waiting for "collect prices" (r12…), which ended as failed` | `openagent task retry r12`、`openagent task after <编号>`（不等了；还在等别的，把它们的编号接在后面） |
| `canceled` | 取消了 | `canceled by you at 14:02`（谁取消的用 `approve::by_text` 写） | `openagent task retry <编号>` |
| `ended` | `incomplete`、`failed` | `step "b" did not pass: <最后一条 fails 的话>` | `openagent task retry <编号>` |

  `after` 那一行照排队原因里 `detail` 点名的几件（R-46）去 `runs` 看，已经没做成的交给 `stopped` 的第四个参数 `failed`；它在，就盖过键以 `after:` 开头的那条待办，不写成 `answer`。几件都没做成的，点最早结束的那件；那件正在重做，照“自己会好的”空着。

  岗位停用、归档的不在 `stopped` 那一行：那一步是 `held`，开着键以 `agent:nobody:` 开头的待办（`team.md` A-46），照 `answer` 那一行。

  只读库和内存，不写，断电没有东西要收拾。理由：没进展、没钱、你取消，三种要做的事完全不一样；原来只说“停了”，命令得自己去翻文档。
- R-156 **不归哪个做完的任务的，也要清**，由 S 每天清理时调，默认同样 180 天。`task::trim_loose(tx, before_ms)`：删那以前的 `ask: arrival session: budget: hook verify` 六种流（触发还没读到的不删；`verify` 是你盖过它结论的记录，V-76，不归哪个任务，不在这里删就没人清），照 R-30 记 `trimmed`。对话自己的 `run:` 流不动：状态要从头折，说一轮话也不往里写（R-120）。`task::one_off(rd, before_ms) -> Vec<String>`：直接跑工具的、验收小任务的会话里，任务结束满了的，S 照这个名单删。
- R-227 **一份东西到哪一步了，一眼看得到**（第 2B 批）。`task/reach.rs`：

```rust
pub fn reach(rd: &Reader, run: &RunId) -> Result<Vec<Reach>, DbError>;  // 只读，每次现算，不另存；不叫模型，不联网
pub struct Reach { pub what: String /* report.pdf v2；结论是 the result；用工具做的是那件动作的 title */, pub artifact: Option<ArtifactId>, pub row: Option<String> /* outbox 的编号，或动作编号 */,
    pub to: Option<String> /* telegram、boss@example.com；空 = 没有要送的 */, pub at: ReachAt, pub made_ms: Option<u64>, pub checked: Option<bool> /* 空 = 没验过 */,
    pub accepted_ms: Option<u64>, pub delivered_ms: Option<u64>, pub read_ms: Option<u64>, pub confirmed_ms: Option<u64>, pub not_right: bool /* 你点的是 Not right */,
    pub proves: String /* 这家最高证明到哪：accepted delivered read */, pub note: Option<String>, pub next: Vec<String> /* 照抄就能敲的命令 */ }
pub enum ReachAt { Made, Checked, Sending, Accepted, Delivered, Confirmed, Failed, Unknown }
```

  - 三种东西各占一格：① 这个任务交的每份文件（同名的只看最新一版），送几处就是几格，没有要送的也有一格；② 结论那条消息（`outbox` 里 `kind = 'result'`、不带文件的，拆成几段的合成一格，取最差的那段；第 4 批起，对话里交的任务，是对话说给你听的那句：`kind = 'reply'`、`body.about` 里有它的编号。那句是在网页、电脑上答的，没有这一行，`note` 写 `the answer is in the chat that asked for it`）；③ 用工具发出去的：这个任务连同子任务这一回的动作（`action::since`），类别是 `send publish invite` 的，和工具名里有 `upload` 这个词的（拆词用 `act.md` P-10 那个函数）。付款、删除不是送东西，不在里面；等你批的还没交出去，看 `asks`。
  - 八步，`at` 只写现在停在哪；前面几步的时刻各在各的格里，送没送成不改“验过没有”：

| 哪一步 | `at` | 从哪读 | `task show` 那一行里写 |
|---|---|---|---|
| 做出来了 | `made` | `artifacts` | `made 07:58, not checked`；交它的那一步、后面拿它来验的那一步（下一行说的），有必需的没过：`made 07:58, checks failed` |
| 验过了 | `checked` | 交它的那一步，和 `of` 指着它（或者它外面那一层）的 `check` 步骤（`verify.md` V-20），各自最后一次 `judged` 必需的都过，至少有一处验过；或你点了“行”。有一处没过就是没过 | `made 07:58, checked` |
| 交出去了 | `sending` | `outbox` 是 `queued` `sending`；`actions` 是 `intended` | 没试过：`waiting to be sent`；试过：`not sent yet, tried 3 times: connection refused` |
| 对方收下了 | `accepted` | `outbox` 是 `sent`；`actions` 是 `done` | `accepted by telegram 08:01, delivery not confirmed (telegram never reports it)`；这家报得了、还没报的，括号里是 `not reported yet` |
| 送到了 | `delivered` | 回执的 `delivered_ms`、`read_ms`（`connect.md` C-220） | `delivered 08:01`；有已读的 `read 08:03` |
| 确认了（送给你的：你点了收到；发给别人的：对方答应了） | `confirmed` | 回执的 `confirmed_ms`；动作那一步有 `confirms` 指着它、对方确认了（`verify.md` V-65） | `you answered 08:05`；点的是 `Not right` 的（回执里的 `not_right`）写 `you said it is not right 08:05`，`note` 里也是这句；`confirmed by the other side 09:00` |
| 没送成，或者又撤回了 | `failed` | `outbox` 是 `failed`、`dropped`；`actions` 是 `failed` `absent` `undone` | `not delivered: the user blocked the bot`；你说不用了的，原因是 `you said not to send it`；发出去又撤回的写 `taken back at 14:02`，`next` 是空的 |
| 说不清 | `unknown` | `outbox` 是 `unsure`；`actions` 是 `unknown` | `may or may not have arrived` |

  - 换成了另一条的顺着 `into_id` 看最后那条（`connect.md` C-223）；同一份送到同一处有几条的，看最新那条。
  - `next`：没送成、说不清的消息是 `openagent task resend <编号>`；说不清的动作是 `openagent action list --run <编号>`；没做成的动作是 `openagent task retry <编号> --path <那一步>`，只重做那一步。
  - `task show` 只印有 `to` 的，一格一行：`report.pdf v2 -> telegram: made 07:58, checked, accepted by telegram 08:01, delivery not confirmed (telegram never reports it)`；最多 5 行，多的写 `... 15 more: openagent task show r12… --json`。时刻照 `Clock::zone()`。`TaskView` 多一格 `reach`，`--json`、网页、接手的人、你写的程序看的都是它。
  - 结束满 30 天、一条发送记录都没有的，`note` 写 `delivery records are kept for 30 days`：是清掉了，不是没送过。
  - 快慢：一个任务四句按编号查的 SQL（并进了摘要的，再取一次那几条），`judged` 一次读出来分到各步，不一步一问；300 份文件的任务不超过 50 毫秒。断电：不写东西。
  - 理由：以前这几件事分在四张表里，报告做完、Telegram 断着，只看得见 `done`。二期、三期多一种送法，是多一家渠道或多一个工具，这里不用改。
- R-228 **交上来的风险和下一步，送到你眼前。** `submit` 的 `risks`、`next` 各最多 5 条、每条最多 300 个字符：`risks has 7 items; keep the 5 that matter`、`risks[2] is 412 characters; keep each under 300`，`next` 的两句只换开头那个词，它才知道该改哪一样。参数说明写 `What in this result could be wrong or out of date. Leave it out if nothing.`、`What you would do next, one line each. Leave it out if nothing.`。随 `Outcome::Ok` 上报，落在 `reported` 里，状态机不看；返工以后以新交的那份为准。换行换成空格。去两处：
  - 给你：`verify::outcome` 的 `risks`、`next`（`verify.md` V-95），`task show`、收工通知、网页是同一份。
  - 给下游（第 2B 批）：材料包 `Inputs` 里，那份上游输出后面跟一行 `Risks from step "prices": Acme's price is from March`，跟着那份输出的标记走（`route.md` 9.1）。
  - 不影响过没过：写了风险照样算做完，不多问你一句。断电：和上报同一次提交。理由：检查全过、它自己知道有一个价是三月的，不说出来，你就照着下单了。
- R-37 `agent-flow` 回的 `Reject` 换成接口错误码只有一处：`task/change.rs` 的 `code(&Reject)`，照 `flow.md` 5.1 每种后面写的，是一个不带 `_` 的 `match`。`Patch` 先用满的 `CheckCtx` 查新图。会话提的，还要比权限：动到的步骤要的工具、连接、环境、预设、能写的地方，提的会话自己都有，就照做（用 `more`：第 1 批比工具、环境、预设三样，第 2B 批起里面换成 `wider`，连接、能写的地方也比，A-29）；多出来的**不拒**，变成一条 `command` 待办（约定第 7 节），说明里一条一句：`gives step "fetch" the tool "bash", which this chat does not have`。**验收也比**，比的是补丁前后两张图（`change.rs` 的 `lost_checks(旧, 新) -> Vec<String>`，和 `more` 答的接在一起；`more` 只看一张图，建任务那几处也用它）：还没做成的步骤里一条必需的检查，补丁以后**同名的那一步**还原样带着才算在。不在了（拿掉、改成不必需、换了参数、`replace` 成不带的、`remove` 掉），同样变成一条 `command` 待办；另起名字加回来的也问，会话说不清哪几步是换它的，点一下就行（到顶自动换做法的照 `route.md` M-86），说明里写 `removes the check "tests" from step "fix"`；加检查直接做。理由：不然检查过不了，把检查删掉就过了，和会话自己放行是一回事（R-23）。在跑的步骤换模型，第 2B 批（R-65）以前从下一次尝试起生效，回复里写明 `takes effect at the next attempt`。`Note`：在跑就送进那一步的会话（14 节）；没有在跑的，存成一条消息，下一次尝试开头带上。`Retry`：没成的发 `release{Retry}`，代不变，尝试号加一；在跑的发 `set{apply: restart}`；不写 `path` 就是全部没做成的；**写了 `path`、那一步已经 `done` 的也收**，一批里的某一项写它的路径（`research-3-find`，`task show` 上印着）：一样发 `release{Retry}`，只重做这一步，结果变了下游照 `flow.md` F-78 重来，别的项不动，做完的任务照 F-30 重新打开；写了 `model` 的，同一个事务里先 `set{who.model}`；`executor`、`fresh` 见 R-225。`Resume { id: None }` 只管因为反复崩被暂停的，照 R-169 一个一个恢复，你自己暂停的不动。`Cancel` 的回复带 `actions`：这个任务已经做成的、在做的、在查的外部动作（`action::under`，`ledger.md` L-74）。
- R-131 “就到这里，把已有的给我”（L-31、L-109 的 `finish`）：`task::finish(tx, run, by, why)`。对根作用域里每个没停稳的步骤各发一条 `cancel{scope: 它, soft}`，**不取消整个任务**；在跑的停在安全点，做完的都留着，任务照 F-67 自然收成 `incomplete`，缺哪几步写在 `missing` 里。
- R-134 `task::in_use(rd) -> InUse{ sessions, digests }`：没结束的任务用着的会话；它们现在的 `config_pin`，加上在跑的尝试自己 `plan` 里那份（重启后还要用）。放进 `HostParts.in_use`，给 `setup::gc`、`sessions::expire`、S 的清理用。那个回调是异步的，走 `Db::read`；读库出错就回 `Err(原因)`，**不许回空名单**：空名单等于没人在用，等你回答的会话会被删掉。清理的收到错误，这一轮什么都不删，记一行。
- R-139 `Result { id }` 回结果全文、交付物（各带 `level`、`external`、`credential`，`ledger.md` L-100）、没成的步骤，加上留在副本里没交的文件（路径和大小）；带 `take` 就回那一个文件在副本里的位置，命令行把它拷到你现在的目录（E-129），已有同名的不盖，在扩展名前面加数：`report-2.md`。只认副本里面的路径（跟着链接走出去的也不算），别的回 `not_found`：`no such file in the working copy: ../x`。副本过了 `[retention] work` 的 7 天：`the working copy was removed on 2026-06-01`，日期是任务结束那天加 7 天；目录已经不在、还没满 7 天的也回这句，写今天。
- 给模型的 `task` 工具（`tools/task.rs`）：`{action, id, …}` 转成 `TaskCmd`，`by` 固定是本会话。动作：`list get note patch pause resume cancel retry first`，第 2B 批加 `submit`，第 4 批加 `resend`（`connect.md` C-222）。
- R-163 **在对话里把大活交成任务**（第 2B 批，P15-M39）：`{action: "submit", goal, items?, done_when?, who?}`，`items`、`done_when` 是一列短句。等于替你敲一次 `task run`：终端、网页、手机的对话都一样。工具拼成一段话：`goal`；有 `items` 的空一行，`Items:`，一行一个 `- <项>`；有 `done_when` 的空一行，`Done when:`，一行一个 `- <条件>`。照这段话发 `task submit`（`What::Goal`，`shape` 不写），目录用本会话的，命令编号是 `<会话>:<调用>`，断电重来也只有一个任务。权限照 R-150 比，用哪种方式做仍由 `route.md` M-29 定，做完照 R-103 送回这个对话，正好一次。 RT-F 脚本上下文在命令解析后、排队和申请前拒绝派工、改图及其转发，不能靠换名或重放解除。RT-E 从发起会话受信记录绑定已有成果编号、来源和精确版本、原话限制、未确认动作号，与任务同号提交。提交、派工和重开均按当前权限筛引用，撤权即剔除并换掉含旧材料的会话，不替换同名版本。不能验证的动作只查单，不重发。空引用保持原命令及输出，正文不复制。
  - 马上返回 `started r12… "<标题>"; its result will arrive here as a message. Tell the user, and go on with anything else.`；变成待办的，返回待办的标题和编号。`goal` 空着报 `goal must not be empty`。
  - 对话在自己进程里的，和别的后台工具一样先拉起 Gateway（R-98）；起不来，返回 `Error`：`no gateway here; do it in this chat`，模型就在这里接着做。一次性运行（`-p`，`team.md` A-17 的 `one_shot`）返回 `Error`：`this run ends with one answer; do it here`。
  - 理由：调研 20 家全塞在一个聊天里做，没有任务图、不自动验收，第二天说“继续”也没有逐家的记录可接。清单写成字，不加新字段：抽目标那一次照样数得出 20 项，你在 `task show` 里看得到交的是什么。
- R-174 **会话说自己的任务，不用报编号。** 会话发的 `task` 命令（这个工具，和 `openagent` 工具里的 `task`，R-136），`get note patch pause cancel retry first` 省了 `id`，就是它正在做的那个任务：`attempts` 里这个会话最近一次尝试的那个；`patch` 省了 `base`，就是此刻的 `revision`，发出去以前正好有人改了，照旧回 `conflict`。不在任务里的会话省了 `id`：`say which task: id is required outside a task`。`list`、`resume` 没有 `id` 的照原来的意思。`patch` 加的步骤是 `flow`、那条流程是你发布的（或你点过头的），照 R-150：它自己写的权限不比，只比这一步另外给的 `who`。理由：会话不知道自己的任务号，没法把手上的清单变成带先后的步骤。
- R-38 `Estimate` 什么都不落：检查图，每步调 `route::pick`，再调 L 的估价。一句话的按 `Solo` 估，标 `rough`。会话问的也照 R-150 比，多要的写在回复的 `needs_ok` 里，一条一句；只是问价，不建待办。

**为什么**：`create` 收 `&mut Tx`，触发器才能把“这个点触发过”和“建了任务”写在同一次提交里。

**现有代码**：会话这一层，`send` 已经按 `request_id` 去重（`crates/agent-kernel/src/decide/send.rs:15`）。**套用还是自己写**：自己写，约 450 行。

**怎么测**：都在卡里（P15-R08、R09、R10、R38、R39；流程的在 `plan_first.rs`）。最要紧的：同一个 `request_id` 提交两次只有一个任务；图有两处错一次都报；多要权限的变成待办，没多要的不问；库里搜不到 `PATH` 以外的变量值。不误伤：总停时提交成功，解除后自己开跑。

## 5 调度 {#runner-5}

### 5.1 一轮 {#runner-5-1}

**做完是什么样**：该开始的马上开始，该醒的准时醒；一个出错不耽误别的。

**怎么做**：一个循环，四样叫醒它：有提交、某次尝试报了消息、到点、停机。`Driver::pass(&mut self).await -> u64`（返回下次最晚几点醒）做一轮，测试直接调它；过关口、起工人、起验收是三个普通函数 `drive::{admit, spawn, judge}`，各包一层 `seam!`（约定第 16 节第 9 条），单独测一轮时换成假的。理由：换假的只有一种换法；为测试在正式的结构里留一格，以后谁都能从那一格把关口换掉。

```rust
// drive/pass.rs
pub struct Driver { pub core: Core, pub only: Option<RunId> /* --here 只管这一家，R-5 */ /* 另有：排队的、每个到点函数下次几点 */ }
pub async fn admit(core: Core, r: Ready) -> Result<Admitted, DbError>;                              // drive/admit.rs；这三个各包一层 seam!
pub fn spawn(core: Core, exec: Arc<dyn Executor>, job: Job) -> Worker;                              // drive/worker.rs
pub async fn judge(core: Core, run: RunId, path: Path, stop: CancelToken) -> Option<u64>;           // drive/judge.rs；Some = 还没判，几点再来
impl Driver {
    pub fn new(core: Core) -> Driver;
    pub async fn pass(&mut self) -> u64;
    pub async fn run(&mut self, stop: StopSignal);                          // 真的循环：醒了就 pass，不然睡到它给的时刻
}
pub struct Ready { pub run: RunId, pub path: Path, pub gen: u32, pub attempt: u32, pub same: bool, pub since_ms: u64 /* 进排队的时刻，R-114 */ }
pub enum Admitted { Go { job: Job, entry: String /* 模型条目 */, heavy: bool }, Queue { why: String, detail: Option<String> }, Gone /* 不用排了：todo 里没有了，或总闸到了 */ }
// drive/worker.rs
pub struct Worker { pub session: String, pub orders: mpsc::Sender<Order>, pub done: JoinHandle<()> }
pub enum Order { Say { msg: InboundDraft, id: String }, Answer(Answer), Stop(StopMode), Switch(Box<SessionPlan>), Woke /* 睡醒了：卡住的计时清零，R-93 */ }
// drive/sync.rs：没有工人也要报的（表里 `Stop` 那行）。不开会话，读完日志照 R-62 报 Canceled
pub async fn report_gone(core: &Core, run: &RunId, path: &Path, attempt: u32) -> Result<(), DbError>;
pub async fn report_lost(core: &Core, run: &RunId, path: &Path, attempt: u32, note: &str) -> Result<(), DbError>;   // R-168：工人没了 3 次，照 R-62 报 Failed{crash}
// drive/slots.rs，就是 core.slots
impl Slots {
    pub fn park(&self, session: &str, why: Parked) -> ParkGuard;            // R-44
    pub fn used(&self) -> (u32 /* 会话 */, u32 /* 重的 */);                  // R-45 数现在占了几个
    pub fn order(&self, session: &str, o: Order) -> bool;                   // 交给那个工人；没有工人是假
    pub fn live(&self) -> Vec<String>;                                      // 有工人的会话，停机、睡醒时挨个叫
    pub fn queued(&self) -> Vec<Queued>;                                    // 排着的和原因，R-46。Queued { run, path, why, detail, ahead, since_ms }
}
pub fn slept(tx: &mut Tx, run: Option<&RunId>, slept_ms: u64) -> Result<(), ApplyError>;   // R-123 ② 里尝试和 Tick 那一半；None = 全部没暂停的
// drive/judge.rs：`Ask` 那一行
pub async fn ask(core: &Core, run: &RunId, path: &Path, nth: u32, why: &str) -> Result<(), ApiError>;
// 交给谁做。骨架里两个都先给会话执行器
pub fn pick(core: &Core, kind: &Kind, who: &Who) -> Arc<dyn Executor>;      // exec/direct.rs：agent、tool、ext 各给哪一个
pub fn chat(core: &Core) -> Arc<dyn Executor>;                              // task/session.rs：`kind = chat` 的任务用它，R-120
```

- R-39 一轮按顺序做（开头先对有活的项目和 R-151 记下的目录各调一次 `Apps::current(root)`，一秒内不看第二次）：
  1. **到点的事**：先是任务的 `tick`（`runs.next_due_ms`，带上 `parked`），它是调度自己的，写在 `pass.rs` 里；再照 `parts.rs` 的 `sweeps` 一行行来（R-205），每行处理最多 100 条到期的，返回下一次几点。**没到它的点、上一轮以后也没有新事件的那一行不调**；开机第一轮都调。处理多条的，每条包一层 `Tx::scoped`：坏的 `tx.skipped` 记下、跳过，算下次几点时不算它，60 秒后再带它一次。整行报错也是记一条，60 秒后再试。最后 `core.chores.tick(&core)`：到点的家务各起一个小任务，不等它们（R-219）；它答的几点也算进这一轮交回的时刻。
  2. **对账**：对每个要重新看的任务算 `agent_flow::todo`，和内存里“正在做的”比（下表）。
  3. **派活**：从排队里按 5.3 的顺序挑，过 5.4 的关，能开就开。
- R-40 睡到最早的那个点（因账号排着的，算上 `room` 给的 `until_ms`），最多 60 秒。每 10 分钟把所有 `active` 的任务都看一遍。`Driver::pass` 每走完一圈把时刻写进 `Core.last_pass`，体检靠它看出调度停了（S-60）；压到 60 秒以前的那个点另写进 `Core.next_wake`（R-171）。
- R-41 到点只建任务、改状态，**不在循环里跑任何活**。
- R-125 验收（`drive/judge.rs`）：先 `verify::load(core, app, run, path)`，再 `verify::check(&subject, &checks, &ctx)`，然后 `apply(Judge)`。`Subject.since` 是 R-129 那个存档点。`Later { until_ms }` 不判，到点再调，等的时间不算进下面的 2 小时；`Canceled` 不判；单个验收器出错、panic、超时，`check` 自己收住，照样回 `Ok`（V-14）。`check` 整个没回来（panic、被杀、2 小时还没完；检查里写了更长 `timeout_s` 的，等到它再加 10 分钟），或 `load` 读不出东西 → 每条补一个 `unknown`：`the checker did not finish`，照常 `Judge`，停下来问你。
- R-168 **一个工人坏了，不许没完没了地重起。** 工人没了 = `Worker.done` 完了，它却没报过结果，也不是我们叫停、关掉的（多半是 panic，只倒它自己这个 tokio 任务，别的照跑）。`pass` 照（任务、路径、尝试）在内存里数：第 1、2 次照 `Keep` 再起，接上原会话；第 3 次不起了，调 `sync::report_lost`，照 R-62 报 `Failed{crash}`，说明是 `the worker for this step stopped 3 times: <panic 那句，最多 200 字>`，以后照平常的失败办（换新会话再试，还不行问你）。中间有没有进展都照数；尝试结束就不数了；整个进程没了的归 R-88，不在这里数。理由：不数的话，它每一轮再起一次、每次可能都问一遍模型，这一步永远“在跑”，钱一直花。

| `todo` 说应该有 | 实际没有时，驱动器做什么 |
|---|---|
| `Start` | 放进排队。`same` 为真的会话编号没变，6.2 自然接上 |
| `Keep` | 起一个工人，接上那个会话；同一次尝试的工人没了 3 次的，照 R-168 |
| `Nudge { round, note }` | 同 `Keep`；`note` 是这一轮的开场话（R-56）。**起工人以前先看 `claims`**：这一步该占的（R-52）不空、表里却一行都没有，就是它离开过 `running checking stopping` 又被退回来的（待查时点了 `again` 再验没过，F-47 的 `Check`；改了 `checks` 重验没过，8.3 的 `recheck`），占的早放掉了。先开一个事务照 R-49 查资源不撞、写 `claims`；撞了就排着，原因 `claims`，不起工人，每轮再试。名额照 R-44：回来的不用排队 |
| `Expand` | 写 `graph` 的照 R-165；别的 `flow_file::get(tx, app, 名字, 版本)` 取图，`apply(Expand)`；拿到 `NoFlow` 就留在排队，原因 `flow`：还没这条流程的，调 `flow_file::missing` 问你；停用着的（`NoFlow::Off`，`auto.md` 第 11 节）不问，`detail` 就是它给的那句，带放开的命令。有了、放开了，自己接着做。图坏了的（`NoFlow::Bad`）不排队、不问：这一步 `bad_input`，写出那几条毛病，照 `flow.md` F-56 收场 |
| `Check` | 起一个验收（R-125） |
| `OpenWait` | `wait::start(tx, run, path, nth, spec, known)`，它自己去重；`known` 问有没有这个连接，就是 `connect::known(&app, ..)`（`connect.md` C-109）；第 1 批它是空函数，一律答没有。`nth` 原样传，不自己数：同一步作废、取消以后再等，`todo` 给的是加过一的（`flow.md` 第 7 节）。开着的等待不由驱动器关：步骤半路走开，那一批事件里已经带着 `wait_closed{dropped}`（`flow.md` F-45），`events` 表里的 `wait::on_events` 在同一个事务里收 |
| `Ask { nth, why }` | 照 `ledger.md` L-109 的表调 `approve::ask`，按键去重；验收判不了的，内容用 `verify::ask_body`，它给了 `lack` 的，键换成 `lack:<任务>:<缺什么>`，别的步骤缺同一样就并进来（V-78）。`NewWay` 而步骤还是 `failed`：叫 `planner::replan(core, app, &have, run, path, why, cancel)`（`have` = 任务的 `mark:` 和这一步历次会话的 `labels::of` 合起来，同 R-128；`Replan` 也这样），它回 `Result<Fix, AskErr>`（`route.md` 7.1）：`fix.ops` 有值就 `apply(Patch { switch, why: fix.why })`；是空的就是没办法，同一个事务里 `release{Hold{new_way}}`（F-87）并建好那条待办，正文带 `fix.why`；`Err(AskErr::Call(..))` 是模型没调成，不算没办法，照 R-152 等它；`Err` 的另外两种（答得不合格、钱不够想）也照没办法办，去问你，变成 `held` 才建待办。`Replan` 照 R-164。最后一条 `fails` 是 `refused`（模型拒答）的不叫规划方，直接 `Hold`：换个说法再试、换个模型，都由你定；外部执行器做的、最后一条是 `crash` 的也一样，换不换一家由你点（`connect.md` C-214） |
| `Stop { mode }` | 工人在：叫它停；不在：用 `Store::read` 把日志折完，照 R-62 报 `Canceled`，不打开会话 |
| 总停盖住的：`stop::active` 答停着（`ledger.md` L-77） | `Start`、`Keep`、`Nudge` 这一轮当没有：没开始的排着，原因 `stopped`；在做的照停法叫它停，停稳了关掉、记 `parked_ms`，不上报，不算失败（聊天还有后台命令的照 `ledger.md` L-82）。放开了，下一轮 `Keep` 自己接上。`Check` 照旧，验收器自己答 `Later`（V-14）。停了以后你又说过话的你本人的聊天，`stop::active` 自己就答没停（`ledger.md` L-83），照平常起工人接着答 |
| 正在做、但 `todo` 里已经没有的 | 叫它停，停稳关掉，**不上报**。任务没暂停而 `todo` 不再给的 `Ask`：它的待办 `approve::void` |

**为什么**：每次从状态重算，重启后不用补发指令。最长睡 60 秒：有的系统睡眠时定时器不走。R-41：OpenClaw 补跑时在调度器里直接执行，后面的定时全被拖住（https://github.com/openclaw/openclaw/issues/170117 ）。

### 5.2 名额 {#runner-5-2}

- R-42 名额有这几种，全都够才能开：

| 名额 | 默认 | 算什么 |
|---|---|---|
| 会话 | `[run] sessions = 8` | 正在调模型或跑工具的尝试 |
| 重的进程 | `[run] heavy = 4` | 环境是容器、点名要浏览器、或执行器是外部 agent 的尝试（`SessionPlan.heavy`，`App::plan` 填） |
| 同一任务里 | `[run] parallel = 4` | 这个任务正在跑的步骤 |
| 同一个模型账号 | M 说了算 | `route::room(app, entry) -> Room { slots, until_ms, why }`：限速、过载后自动减，慢慢加回。过载、连着断的，原因写 `provider`（R-152） |
| 资源 | 图里写的 `claims` | `agent_flow::claims::room` 和 `claims` 表比：撞不撞，“最多几个一起用”的满没满（R-203） |

- R-43 `sessions` 是平常任务能同时用的数；另有 1 个只给 `priority = 0`（对话里发起、有人等着的；升级来的不算）。`sessions = 1`（你要一次只跑一个）和内存低的时候不另给。对话有自己的进程，命令、总停、回答待办都不经过名额；网页、渠道里的对话（`kind = chat` 的任务，R-120）、`ext` 步骤（R-140）也不占会话名额。
- R-44 在等就不占名额。做法：`core.slots.park(session, why)` 返回一个守卫，丢掉就算回来了。**回来的不用排队**，允许暂时超过上限，超着时不开新的。等钱也这样让出；总停是整个关掉（5.1 的表）。 RT-B 回来超额只限让出的逻辑名额。关过的重会话重新准入，不能透支 heavy。
- R-130 工人停着等的六种，`enum Parked { Approval, Children, SessionOpen, Disk, Offline, Env }`。都让出会话、并行、账号三种名额；重的进程要到会话关了才还；步骤还是 `running`，占的文件不放（要放的走 `waiting`）： RT-B 同步等子前检查持有者和排队原因。heavy 全被等这些子任务的父占住时，能安全中断的父先持久化会话、等待调用、子号和投递进度，确认进程与隔离环境真关停才还位，按原号收件并重新争位。不能安全中断则给出资源阻塞、占用者及暂停后恢复方法，结束同步等，不降隔离。无关运行者可释放则正常排队。R-49 祖先 claims 例外保留，非祖先独占仍互斥。

| 哪种 | 什么时候 | 会话 | 怎么接着 |
|---|---|---|---|
| `Approval` | 等你批准 | 10 分钟后关 | R-60 |
| `Children` | 在 `agent` 工具里等子 agent；或者自己说完了，还有没做完、没 `keep` 的子 agent（A-25） | 通常前一种开着、后一种 10 分钟后关，资源互等按 RT-B | 子任务来信就接上；只剩报过卡住的就不等 |
| `SessionOpen` | 会话被别的进程占着 | 没开 | 每 5 秒再试（R-55） |
| `Disk` | 会话日志写不进 | 关了 | 每 60 秒再试（R-153） |
| `Env` | 容器引擎没了 | 关了 | 每 60 秒问一次引擎（R-185） |
| `Offline` | 断网、厂商坏了、远程机器连不上 | 开着 | 照 R-96、R-152；远程机器照 `connect.md` C-71 |
- R-123 **停着的时间不算时长**。① 一步让出名额，或者交了结果去等、去验收：`parked_ms = 现在`。接着跑时：`idle_ms += 现在 − parked_ms`（饱和减：钟往回拨了就是 0），清空 `parked_ms`，步骤在 `running` 的再 `apply(Tick { path, slept_ms })`，到点往后推同样多。② 整个停过（合盖、关机、你暂停又恢复）：没结束的尝试 `idle_ms` 都加那么多（合盖、关机那一回不加暂停着的任务的：恢复它时按整段暂停加一次，不然关机那段算两遍），停着的 `parked_ms` 也加（不超过现在），`active` 的任务各 `apply(Tick { slept_ms })`（恢复暂停的由 `resume` 推）；合盖、关机另照 `parts.rs` 的 `shifts` 各推一次（`run` 是空）：agent 之间等回话的，和用默认 `hold_days` 等你的（`ask material conn`、批准），也往后推。暂停着的任务先不推；恢复它的时候，`resume` 在自己的事务里也调 `run_shifts`，传 `Some(它)` 和停了多久，一次推够（`message::shift` 那一行只管整个停过的，这时什么都不做）。你自己写了期限的、`ask_user` 的默认答案不推；停着的时候到了期的，改成现在加 60 秒，让把它带起来的那条回答先进来。等回调、事件、定好的时刻，不动。`tick`、`next_due` 的 `parked` = 在 `running` 而且 `parked_ms` 不空的步骤。
- R-45 磁盘：剩余低于 `[retention] min_free_gb` 的四分之一（S 每分钟量，S-93）就不开新的尝试，原因 `disk`，在跑的照跑，腾出来自己恢复。内存：要开新尝试时读一次可用内存（30 秒内用上次的）。低于 1 GiB：会话一共最多同时 2 个，重的进程最多 1 个。读不到就当够用；配置里明写了 `sessions`、`heavy` 的以你写的为准。都在 `drive/os_load.rs`：`free_memory() -> Option<u64>`（字节，包一层 `seam!`）、三个只认文字的 `from_meminfo`、`from_vm_stat`、`from_cim`（`fn(&str) -> Option<u64>`）、`set_free_disk(bytes: u64)`（S 每分钟调，没调过就当够用）、`tight(core: &Core, app: &App, heavy: bool) -> Option<&'static str>`（关口问它，答 `disk`、`memory` 或空）。Linux 读 `/proc/meminfo` 的 `MemAvailable`；macOS 跑 `vm_stat`，空闲、不活跃、可清除三项相加；Windows 用 PowerShell 查 `Win32_OperatingSystem.FreePhysicalMemory`。单个任务的 CPU、内存、磁盘、进程数归 `EnvLimits`。
- R-46 每个排着的步骤都有原因：`{ why, detail, ahead }`，`why` 是 `plan sessions heavy parallel account claims budget model secret memory disk stopped offline provider env folder agent flow executor after`（`plan` = 正在想怎么做，R-146；`after` = 等别的任务，R-199），例 `account: anthropic is rate limited until 14:05`。`detail` 放什么：`stopped` 只写范围（`all`、`team:quotes`）；`flow executor agent folder` 放停用名单、岗位给的整句，带 `to allow: <命令>`，没有命令的写在等什么；别的写在等哪一样、到几点。`wait::view` 从这里取放开的命令（`auto.md` W-55）。只在内存里，要看的都问 `core.slots.queued()`。

**为什么**：没有 R-44 会锁死：8 个父 agent 占满名额，都在等子 agent。1 GiB 这条线照 OpenClaw（https://docs.openclaw.ai/automation/cron-jobs/how-it-works ）。

### 5.3 谁先 {#runner-5-3}

- R-47 排队的键，从前往后比：⓪ 你说过“先做”的（R-167），后说的在前；① 优先级，等满 10 分钟升一级，最高到 0；② **同一家正在跑的少的先**，分三层，前一层一样才看后一层，都看最上层的任务（顺着 `parent_run` 到顶）：同一个提交者（建它的那条 `created` 事件的 `by`；同一条触发规则开的都是 `trigger:<规则>`，就是一家）→ 同一个项目（`runs.project`，空的看 `runs.root`）→ 同一个总任务；③ 早能开始的先。过不了关的留着，不堵后面的。这里只排先后，不限每家几个：只有一家有活，名额全给它。理由：别的程序一口气给甲仓库交 300 个任务，每个都自成一家的话，乙仓库后交的那一个要等 300 个都开过。
- R-167 **先做这一个** `task first <编号>`：一个事务，把它最上层那个任务的 `runs.first_ms` 写成现在，`priority` 是 2 的改成 1，按门铃。以后它和它的子任务排在所有排着的前面，下一个空出来的名额就是它的；再对别的任务说一次，后说的在前。不停正在跑的，资源照样等（R-48），另给 0 级的那个名额还是只给 0 级。**不改成 0**：0 的意思是有人在等着，每任务、每天的上限都不管它（`ledger.md` L-27），“先做”不是“随便花”。回复 `{ id, queue }`，`queue` 同 R-33；命令行打 `Next in line: r12…`，还排着的后面加原因。已经在跑的照收，什么都不变；结束了的是 `conflict`：`run is already done`（后一个词是它的状态）。断电：没提交就是没改，提交了重启还在前面。会话发来的直接做（约定第 7 节）；渠道里别人的聊天（`kind = "chat"` 而 `priority` 不是 0，R-120）发来的回 `denied`：他不能插到你的活前面。理由：排了十个、忽然要先做第九个，以前只能取消重交，做过的全重来。
- R-48 等资源满 10 分钟的步骤，后来的同资源步骤不许插到它前面。

### 5.4 开始一次尝试 {#runner-5-4}

- R-49 顺序：`agent_flow::look` 给出换好模板的 `who` → `agent::gate`（R-143）→ `route::pick` → **先看一眼**（只读：总停、目录（R-158）、资源、`budget::left` 够不够调一次，L-9；写了执行器的，再问 `App::off(Executor, <名字>)`（B-76），停用了原因写 `executor`，`detail` 就是它给的那句；有一样不行就留在排队，后面的重活都不做）→ `envs.refresh(&app.probe_list(&want)).await`（只探用得上的环境，B-219）→ `App::plan`（合出整份计划，不写任何东西；几层 `Want` 各给一份：这一步写的、岗位现在那版写的、任务写的、这一步所在那条流程的 `[defaults]`（子流程里的步骤先看子流程自己的，它没写的再看外面那条，版本照图里定下的）；角色文件和配置由 `plan` 自己读；标签照 R-128）；实际用的环境和预设（`env`、`preset`）、用到的密钥引用名和指纹（R-34）、开场话里已经带上的信（`mail`，收信时直接算送到）、材料包里的交付物编号（`artifacts`）也记进 `attempts.plan`→ 定在哪干（R-122）→ 留存档点（R-129）→ 一个事务，里面依次：总停没生效（`stop::active`）、`agent::gate` 还是刚才那个答复（刚好在这中间换了人、停了用，就整个重来）、`todo` 里还有这一条 `Start`、资源不撞、`apply(Start { plan })`、`budget::hold` 答 `Go`（接原会话的带 `keep`，L-12；外部 agent 占多少看 `connect.md` C-234）、写 `claims`。这几样在事务里再查一遍，看过那一眼以后可能变了；任何一条不成立就整个回滚（多留的存档点无害）。比 `claims` 只跳过本链正在等本次委派的祖先占用。兄弟、异父及不在该等待链的占用均照查。预查和提交都重验等待关系、工作区及冲突，变了重选。只有一个例外：`apply` 回来的事件里没有 `started`，是总闸到了（`paused{cap}`）→ 就提交它，后面的不做。提交后才起工人。 RT-A 先看一眼与事务内均按 L-7 委派内可用核已绑定子链。父的全局余数为零不阻断子取自己已占的片；预查成功不代替事务重验和划拨。 RB-LIVE 预查和提交都查 R-52 的独立占用；可写尝试在启动事务记 `writer.open`，未提交绝不派发。
- R-50 `hold` 答 `Wait` 或 `Short` ，或者看那一眼时就不够 → **这一步留在排队里**，原因 `budget`；卡住的那几个账户变了、或者到了 `until_ms`，才再试，每分钟照旧兜一遍（L-33）。`Short` 另调 `budget::short` 建待办（同一个账户只有一条；看那一眼时就不够的，开一个小事务来建）。不算失败，加了额度自己开始。
- R-128 上游、发起会话、交接材料和上次尝试任一带 `mark:credential`，新会话就带上，重试、分支、换模型也一样。开着的会话收到消息或子任务结果时，先合并并落标记，再交出内容。重开先恢复标记和出站限制，不能用压缩后的摘要替代原记录。标签由 `App::plan` 一次贴全（`SessionWant.labels`）：`flow:<名> project:<原目录> agent:<岗位> root:<最上层会话> run:<任务>`（经 `agent call` 交给岗位的任务，`root:` 往上找到它自己的会话为止，`team.md` A-30，P15-A05 做），在副本里干也写原来的目录；上级带下来的 `cap:<权限档>`（一层一个）、`never:<类别>`、`memory:off`、`net:off`（项目写了断网，`act.md` P-152）、`peer:<地址>`（不是你本人的聊天，`connect.md` C-162）；`goal` 里的 `labels`（你说的“别发给任何人”）；每一层 `who.never` 写的，和这一步自己 `checks` 里 `kept` 的 `no_class`，合起来各一个 `never:<类别>`；`mark:<敏感>` 是发起的会话、用到的上游步骤、自己上一次尝试的 `labels::of`（那次有没等到回话的写请求，再各贴一个 `lost:<主机><路径>`，`act.md` P-116；账本里已经有它那一行的不贴：那一行有了结论才开得了这一次，再贴就是问两遍），加上这次材料包的 `Brief.label`，合起来；试跑加 `dry:`；上级带下来的还有 `did:<JSON>`（R-221）、`away:<引用>`（`base.md` B-317）、`temp`（R-220）。会话开好、发第一句话以前（`exec/session.rs` 的 `start` 里）调 `labels::expect(act, session, 流程 [[allow]] 的 target)`。
- R-158 开尝试、接会话以前，`runs.root` 得在。不在 → 排着，原因 `folder`，每个任务通知一次，目录回来了自己接着做。`project::find` 认得这个目录的说 `The folder /a/b of task r12 is gone. If you moved it: openagent project edit acme --root <新位置>. Next time, stop its tasks first: openagent stop project:acme`；认不得的（第 4 批以前都是）说 `The folder /a/b of task r12 is gone. Move it back to continue, or run: openagent task cancel r12`。
  - **搬家**（第 4 批，`task/rebase.rs`）：`project edit --root` 在它的事务里调 `task::rebase(tx, from, to)`，落在这个目录下面的都换成新位置：**全部**任务的 `runs.root`、`runs.more` 里 `bound.want` 的 `rw` `hide`（做完的也换，以后还能重开），没做完的任务的 `claims`。正在跑的：每轮比一眼 `runs.root` 和工人那个会话打开时的目录，不同就照 R-90 ② 停在安全点、`close`、照 R-55 带 `Overrides.moved` 重开（日志里记的还是旧目录），还是同一次尝试。理由：子 agent 和会话开的任务带着登记时的权限，里面是绝对路径；不换的话，搬家以后它写不进自己该写的目录，原来藏起来的目录却看得见了。
- R-129 会写的步骤，新开一次尝试前对项目调 `save::take`，编号记进 `plan.since`（没改动过就是上一个编号）；接原会话的不再取，接着上一次干的，存档点照留，`since` 写上一次的（R-224）。验收靠它看改了什么；要开副本就用同一个编号铺（`OpenReq.at`），只有接着上一次直接在项目里干的，用现取的那个铺（R-224）：照旧编号铺，副本里没有它上一次改的，接手单却写着还在。留不成就空着，照样开工（P-75）。
- R-51 `route::pick` 说“没有合格的模型” → 也留在排队里，原因 `model`，建一条 `question` 待办（键照 `ledger.md` L-109 的写法），文字用 M 给的；改了配置自己开始（R-124）。
- R-124 任务平时用开始时的配置，**因为配置停下的除外**。`task::repin(tx, run, pin)` 改 `runs.config_pin`，记 `note("ops:config", "run.repinned", {run, from, to})`，在跑的会话不动（别的设置改了各对谁生效，见约定 10.6）。两处调：① 排队原因是 `model` 或没有价格的，每轮看一眼 `Apps::latest(root)`（R-39 开头已经看过文件），`digest` 和任务的不同就用新的重新 `pick`、`plan`，能开就在 R-49 的事务里换；② 你对 `no_cap auth billing` 的待办点了重试，或者运行 `task retry`：和放行同一个事务，排在放行前面。`pin` 就是任务现在那份的，什么都不做。
- R-52 资源名先换成真实路径。还没有的文件，一级级往上找到在的那一级，换成真实路径再接上剩下的（目录常和文件一起新建，只换上一级就认不出是同一个）；盘不分大小写的（macOS、Windows 平常就是），名字折成小写再比：`A.txt` 和 `a.txt` 在那里是同一份。分不分，拿目录里一个已有的名字换个大小写去取，取得到就是不分，每个根记一次。换完以后，同一步对同一个资源又读又写的，合成一行 `write`。步骤离开 `running checking stopping` 时由 `apply` 删掉 `claims`，同一个事务：等人的步骤不占资源。 RB-LIVE 独立追踪遗留写能力，普通 `claims` 的生命周期、等待与席位规则不变。
  - R03 用 R-20 的 `writer:<执行号>` 事件流和提交后内存索引，按 R-13 回滚；不改表。R12 在第一次可写前随启动记 `writer.open`，绑定主目录、项目、执行号、任务/路径/尝试/代、会话、届号，以及可写范围。E08 通过该会话本次独有的执行号绑定每个实际实例，R12 在 `exec/session.rs` 接到环境，后加可写范围须先登记成功才可用。未派和已派由可信登记区分。R13 先用 R03 的收尾接口，测试注入已证及未知两种结果，生产未接线按未知处理。R12 接真实 E08 核验，R19 丢句柄同样处理。普通活动阶段仍查原声明，RT-B 只跳过确已安全停稳的本链祖先，不能跳过未核清的残留。
  - 离开占用状态、删步、失败、取消和换代时，R03 在 `apply` 清普通声明的同一事务把未核清者记 `writer.hold`，已确认的记 `writer.closed`。写失败整笔回滚。报告前断电时尚未闭合的 open 按未核清恢复，包括没有日志或缺句柄的窗口。重放按流内序号和完整身份幂等；清历史、重建、搬家、恢复旧副本都不得丢失或缩小未决范围，须先和环境登记对账。仅凭同一代、同一执行号、同一组实例及范围全部核清的 E-105 证据，在写事务内复读匹配后记 closed，提交后通知重试。未派也须证明未执行。旧证、错代、少一实例、仅成功发出终止和重复回执均不释放其他占用。
  - 资源按 R-52 同法归一，核父子目录、大小写、别名、未建路径及重命名前后文件身份，覆盖实际可写范围，不能信工具自称只写一处。R-115 只记非敏感的资源标识、规范目录各级摘要和文件身份，按整段祖先比较，不用字符串前缀；含凭证或边界不确定取能证明的最小较大范围，无法界定时阻止可能相交的写入。未知状态显示占用者、等待原因、核查与恢复办法；不授予绕过按钮。已证不相交的文件不能被整批阻住。
- R-203 **“最多几个一起用”也记在 `claims` 表里**（`flow.md` F-127）：一步一行，`mode` 是 `use`，`max` 是它自己写的数。R-49 的先看一眼和那个事务里，都把同名的行（只按 R-49 跳过本链等待祖先）交给 `claims::room`；`Busy`、`Full` 都排着，原因 `claims`，`Full` 的 `detail` 是 `build:linux: 2 of 2 in use`。全机一起数，不分任务和项目。同一步对一个名字写了几条：有 `write` 合成一行 `write`，都是 `use` 就留 `max` 最小的。名字不是路径，R-52 的换真实路径不碰它。停在批准上、等子 agent 的还占着（R-130），离开 `running checking stopping` 就放（R-52）；先后照 R-47、R-48。断电：这一行和 `started` 同一次提交，重启以后行还在就还算在用，不用重数。理由：另放一个内存里的计数器，重启那一下会多放几个进来。
- R-122 步骤写了 `who.root` 的，就在那个目录里干：相对的从任务的根目录算；开工时换成真实路径，要落在任务的根目录或它能写的目录（`rw`）里，而且照任务自己那份规则本来就写得进去（`box.md` E-6；项目的 `.open-agent/`、藏起来的目录都不行，把根目录开在里面就等于解了锁），不然就是 `bad_input`：`root /x is outside the places this task may write`；目录不在，照 R-158 排着。它就是这一步的工作区编号，不开副本、做完也不合回来，存档点、`claims`、隔离都按它算，别的见 R-173；配置、`project:` 标签仍是任务自己那个项目的。理由：编程包用一个 `tool` 步骤建好工作树，后面几步写 `root = "{{steps.wt.output.path}}"`，十个任务就各在各的分支上，交 PR 不会串。没写的，只有会写的步骤才分工作目录：岗位、上级定了要副本（`bound.copy`），执行器是外部 agent（写了 `dir = "project"` 的除外），或者同一个项目上已经有别的会写的步骤在跑（只排除本链正在等本次委派的祖先，异父等子仍计入）→ `workspace::open(Copy)`；没有项目 → `Empty`；否则直接在项目里（`open`、`merge` 都带上 `App::act()`，和这一步自己那种环境的 `MakeEnv`，断着网，`box.md` 14.1）。比 `claims` 时的 `ws` 就是这里定下来的目录：开了副本的是自己的 `ws`，和项目里的永远不撞（F-95）；第 2B 批以前没有副本，第二个会写的步骤排队等。验收全过以后 `workspace::merge`（合之前留存档点），撞了就当一条没过的验收退回同一个会话。标了 `kept_yours` 的不退，只发你一条 `Note`：`Kept your version of y.txt, which you changed while this step was merging. The other version is in <副本里的路径> for 7 days.`，这次的副本先不丢，留 `[retention] work` 那么久；没有验收的步骤上报前先合，撞了的那几行放进 `report` 的 `back`，照样退回同一个会话（`flow.md` F-38）。`Work.tip` 有值（E-177），原样加在任务结果末尾一行，同一句只加一次；`merge` 说的 `added a large file: <路径> (<大小>)`（`box.md` E-128）也加在那里。合到一半断电，重启后走到这里再调一次 `merge`，它自己接着做完。 RT-B 若原地预查撞了仍须先判能否按此条开副本，不能在 R-49 第一眼就永久排队。合回前按实际变更路径复查并占住相应写权直到合完，不能覆盖别人的独占。能自行释放的等候者照常排队。不能安全开副本、不能合回或锁链闭环且无法自行推进时，沿 R-130 明报持有者和阻塞，结束同步等，提示暂停冲突工作并在确认停稳、释放后按原号恢复。不能靠超时删锁或偷还 heavy。 RB-LIVE 在开副本、合回和每次 `merge.json` 重放前按 R-52 核实际路径和实例，持有写权穿过最后一次替换及提交。遗留实例能写的副本不得合回；只有已隔离且永久禁止旧副本合回才可解除其对原件的影响。
- R-173 **在点名的目录里干（`who.root`），没有副本也收得住。**
  - 能写哪：`EnvWant.rw` 里是这个目录上级的（启用的包的 `pack-data/<包>/`，`base.md` B-178），从 `rw` 挪进只读根：看得到，写不了；这个目录自己照写；包的工具要写数据区的，放到没写 `who.root` 的步骤里叫。没写的步骤（建克隆、清理、合并）照旧写得了整个包目录。你在自己配置里写的 `[env.sandbox] rw` 不动，那是你明写的。理由：十个写手的目录都在包的数据目录里，不收窄就能互相改。
  - 改了什么：又写了 `writes` 清单的，交活时、验收以前，用 `save::diff` 从 `plan.since` 比到现在。清单（比法同 `flow.md` F-93）外的算一条没过的检查，编号 `writes`，照这一步的验收没过办（F-42），agent 的退回同一个会话。话是一个文件一行 `tests/a.py is outside this step's writes (src/); restore it or hand it over`，最多 20 行，多的写 `... 3 more`；没有验收的步骤放进 `report` 的 `back`。你改的（`whose` 是 `you`）、`.gitignore` 里的、`.git/` 里的不算。没有验收的步骤也查。起点那份存档没了（答 `None`），记一条非必需的 `unknown`：`could not tell what changed in <目录>: its savepoint is gone`。理由：`writes` 原来只在合并副本时查，这里没有合并，等于没查。
  - 隔离：`EnvWant.keep` 照这个目录算（`base.md` B-256），每个目录一份家目录。
- R-224 **上一次没交结果就停了的，下一次接着它干，文件不重铺。** R-49 走到“定在哪干”，先看上一次留下的 `left`（`connect.md` C-211）。四样都成立才接着干：① 有这一份，就是上一次尝试留下的，你也没说从头来（R-225）；② 任务的根目录、`who.root` 没换（这一次照 R-122 该进副本还是直接在项目里，变了不算换）；③ 这一步依据的东西没变：`left` 里存着那次开始时 `Input`（`flow.md` F-24）的摘要，和现在算的一样；④ 在副本里干的，副本和它的 `base.jsonl` 都还在。
  - 接着干：副本原样用，换成本来直接在项目里干的执行器也还用它；上一次直接在项目里干、这一次要开副本的（换成了 `claude`，或者旁边来了别的会写的步骤），现取一个存档点铺，它上一次改的都带进去。`plan.since` 都写上一次的；存档点照留一个，你还能只撤第 2 次的改动。所以验收、`writes`、合并比的，都是从第一次开工起的全部改动；你在这中间改过的项目文件，合并时照三方比（`box.md` E-124），丢不了。`job.prior` 带着接手单；自带的执行器一律新开会话，工人把 `prior.text` 放在 `first` 的最前面。
  - 不接着干：先 `workspace::drop(force)`，再用新的存档点铺。交过结果、返工用完还没过验收的，没有 `left`，走的就是这条：那份东西已经判过不对。依据变了的也走这条：照旧话做的，不混进照新话做的里。
  - 只有 ④ 不成立（清理过）的：接手单照给，去掉文件那两行，不接原来那一场，它记得的文件都不在了。
  - 断电：都从库和盘上现算，`since` 和 `Start` 同一个事务，重来一遍结论一样。平常第一次开工没有 `left`，只多查一次库。
  - 理由：一换尝试就重铺，外部 agent 崩一次，做完的全扔、花过的钱白花。直接在项目里干的文件倒是留着，可 `since` 换成了新的，上一次改的就不在“改了什么”里，验收看不到。
- R-225 **从头来、换一家，都是 `task retry` 的开关。** `openagent task retry <编号> [--path <步骤>]` 平常就是接着上次的干（R-224）。
  - `--executor <名字>`：同一个事务里先 `set{who.executor}`，再放行；在跑的就是 `restart`（`flow.md` F-81、F-130）。不在登记表里的 `bad_request`：`unknown executor 'x'; use one of: openagent, claude, codex`；停用的回 `base.md` B-76 那句。自带的那个也有名字，叫 `openagent`：岗位、角色写了 `claude` 的，步骤写上它才盖得回来，`plan` 把它当没写执行器。会话发来的，照 R-37 补丁那样比权限，多要的变成待办。
  - `--fresh`：同一个事务里往 `left:<任务>` 记一条种类 `fresh` 的，`{path, attempt}`，`attempt` 是现在这一次；`sheet` 只认比它晚的那次留下的。在跑的先停，停的时候留下的那份就是这一次的，一样不认。副本整个扔掉重铺，外部那场也不接。直接在项目里干的，不动你的文件，回复里写 `Files an earlier try changed are still in the project. To see or undo them: openagent undo --list --task r12…`。
  - 断电：改执行器、记 `fresh`、放行是一次提交，要么都有，要么都没有。理由：有时候上一次就是走歪了，接着干只会接着歪；可这要你说，默认接着干，做过的才不白花。
- R-147（批 4）**钱紧时省着花**，规则是 `ledger.md` L-38 的表。任务最紧的那个账户，这一份（`ledger.md` L-155）用到 `warn` 以后，每次要开一步先问 `budget::thrift`：① 这个任务同时跑几个，用它给的 `parallel`；② `small_model` → 给 `pick` 的几层里，配置那一层的默认模型换成 `@small`（写死的在上面几层，自然不动）；③ `start` 为假：平常的任务里这一步排着，原因 `budget`，必需的都开始过再开；不急的发 `patch`，把它的 `when` 改成 `{"any": []}`（永远不成立），`flow` 自己记成 `skipped`；④ `retry` 为假：和 `start` 同一个事务里先 `patch` 它的 `tries`，改成这一代已经失败的次数加一（`NodeState.bad + 1`；不是尝试号：天天重开的步骤，尝试号几十天就到几十，拿它当上限，钱紧那天反而多试几十次），这次再不成就不试了；⑤ `say`：钱、token、步数、时长，哪样到了 `warn` 就说哪样，句子用 `budget::say(kind, left, limit)`，由 R-117 的扩展在下一次 `before_model` 说；每样写一条 `Custom` 记着是哪个上限，同一个上限只说一次，重开会话不再说；天天接着用的会话，今天这份又到了 `warn` 才再说。补丁的 `why`、`chosen` 的理由都是 `budget is tight: 82% used`（L-40）。③④ 每改一处，同一个事务里往 `thrift:<任务>` 流记一条 `{path, key, was, set}`：哪一步、哪个键、原来的值（没写就是空）、改成了什么。这个任务下一回重开、钱重新给满一份时，照它改回来（`memory.md` 7.2 第 5 步）。理由：省的是这一份，不是从此不做；不改回来，天天接着做的任务钱紧过一天，那一步以后就天天不做了，也没人说。没到 `warn` 一样都不做。 第⑤项复用 R-117 的钱额提醒和同一去重记录，统一改用 L22 的句子并覆盖另外三类。批 4 不得为钱额再发一份。

**为什么**：租约就是 `attempts` 和 `claims` 里的行，不会过期：只有一个调度者，重启后照库接着来。它们和事件同进同退，不会像 OpenClaw 那样留下没人清的“在跑”标记（https://github.com/openclaw/openclaw/issues/44920 ）。

**现有代码**：旧规格的名额 `docs/04-spec/15-phase3.md:241`，本文代替它。**套用还是自己写**：自己写，约 700 行；现成的队列库都不和状态对账（`工作底稿/Rust选型/flow.md`）。

**怎么测**：用例的名字、给什么、得什么都在卡里（P15-R11、R12、R34、R41；流程的在 `plan_first.rs`，搬家的在 `task_rebase.rs`，省钱的在 `drive_thrift.rs`）。最要紧的：9 个任务只跑 8 个，另给的那个名额只有 0 级能用；8 个父任务各叫一个子任务，不锁死；写同一个文件的两步先后跑；某个到点函数一直报错，别的照常；`a_chore_gets_the_core_and_never_overlaps`；一步没钱，另一步照跑。断电（`crash_drive.rs`）：R-49 的事务前后、合副本前后、R-158 搬家前后各断一次。不误伤：等批准 3 小时，2 小时的时长上限没到；内存读不到时照常开 8 个；全满时 `ask answer`、`stop set` 立刻生效；没活时循环真的睡下。

## 6 执行一次尝试 {#runner-6}

### 6.1 接口 {#runner-6-1}

```rust
pub struct ExecCaps { pub resume: bool, pub steer: bool, pub switch: bool /* 跑到一半能不能换模型 */, pub cancel: bool, pub our_tools: bool, pub usage: bool, pub approvals: bool }
pub struct Job { pub epoch: u64, pub session: String, pub run: RunId, pub path: Path, pub gen: u32, pub attempt: u32, pub round: u32,
                 pub plan: SessionPlan, pub first: Vec<Block> /* 材料包，route::brief 用 started.body 组 */, pub submit: Option<SubmitSpec>, pub root: PathBuf, pub prior: Option<Prior> /* 上一次没交结果就停了，留下的，`connect.md` C-213；第 3 批以前总是空的 */ }
pub enum LiveEvent { Progress { doing: Option<String>, until_ms: Option<i64> /* 那条命令自己写了时限：时限加 60 秒那一刻，R-82 */ }, Spent(LogRows), NeedsAnswer { of: u64, asks: Vec<Ask> }, Parked(Parked), Stopped(Report) }
pub struct Report { pub outcome: Outcome, pub spent: Spent, pub upto: u64 }
```

- R-53 执行器只提结果，不碰库、不管重试。记账、报状态都由工人做。`caps` 里没有的能力，工人答 `unavailable`：`the executor "codex" cannot change the model while it is working; use the built-in executor for this step`。名字照实际的写，中间那半句四种：换模型 `cannot change the model while it is working`，插话 `cannot take a message while it is working`，半路停 `cannot be stopped halfway`，续跑 `cannot continue an earlier session`。
- R-54 工人同时等三样：`live.next()`、驱动器叫它做的（说话、答复、停、换模型）、看门狗到点。叫停、送话以前先调 `Waits::release(session)`：正在 `agent` 工具里等的马上返回，子任务不动（A-15、A-16）。
- R-140 `ext` 步骤即使只读、不开会话，也先检查带入的凭证标记。无法约束其出站就拒绝交接。`ext` 步骤也是执行器：`use = "callback"` 就找登记在 `Core.doors.execs` 里、名叫 `ext:callback` 的（R-149），`args` 替换好放进 `first`，不开会话、不占会话名额。它们只读、能重做，写外面的用 `tool` 步骤。W 登记 `ext:changed`、`ext:callback`，自己编程序的人照样登记（能力包用 `[[tool]]` 加 `tool` 步骤）。

### 6.2 会话执行器：接上或新开 {#runner-6-2}

- R-160 **正在做什么**：工人把最后一个 `Progress{doing}` 和排队原因一样留在内存里，`task get` 在那一步上带 `doing`，这一步停稳就清掉，不进库。理由：外部 agent 一跑几十分钟，不说就像卡住了；进库的话每用一个工具就写一次，不值。

- R-55 `start(job)` 只有一条路，不分“第一次”和“重启后”：
  1. 本进程里开着（`Apps::session(id)`：换过配置以后，旧的那几份里也找）→ 直接用。只问当前那份 `Runtime` 会漏掉它，再打开就撞上自己的锁，被当成第 4 条。开着的对话也不为换过配置重开：用哪个模型记在它自己的日志里（`base.md` B-15），你想换就在里面敲 `/model`。理由：聊到一半自己换了模型，前面攒下的缓存全作废，后台跑着的服务也得停。
  2. `Runtime::open` 成功 → 接着原来的。
  3. `NotFound`，或 `Corrupt` 且文字是 `the session has no SessionStarted event` → `Runtime::start`，编号就是 `job.session`。这次尝试的 `log_seq` 已经大于 0，是日志被删了：不重开，报 `crash`，`the session log is gone`，换新编号、带完整材料包再试。
  4. `Locked` → 别的进程开着它（例如旧版的程序；这一版不会，R-218）。发 `Parked(SessionOpen)`，每 5 秒再试，不算失败，`task get` 里写 `open in another openagent process`。满 10 分钟通知一次：`step a is waiting: its session is open in another openagent window (pid 1234)`；进程号从锁文件里读，读不到就不写括号。
  5. 日志写不进 → R-153。别的错误 → `ExecError`，归成 `env` 或 `crash`。
- R-153 **日志写不进，不是活干错了。** 会话因为这个停下（`agent_runtime::log_write_failed`，B-209）：不上报、不算尝试，让出名额，原因 `disk`；每 60 秒照 R-55 开一次同一个会话，开得了就是 `Interrupted{Crashed}`，接着做。满 24 小时才报 `crash`。理由：多半是盘满了，腾出来就好；重来一次，前面的上下文全丢。
- R-159 换了新会话再试的，材料包的 `Before` 段写上：`The earlier try already ran these outside commands: pushed fix-1 to origin; …. Check before doing them again.`，写的是各条的标题，不是命令原文；来自 `save::outside_of(act, root, 上一次的会话)`（P-108），由 `route::brief` 调：上一次的会话编号、工作目录在 `attempts` 那一行里，它的副本能接着用的留着（R-224），不能的等材料包拼好才清。只告诉，不拦。理由：命令行大多不进外部动作账本（P-94），新会话不知道上一次发过什么。
- R-56 然后 `subscribe(1)`，把已有的事件折成 `LogFacts`（第 7 节）。**每一轮有一句开场话**：第 0 轮是 `first`，编号 `<会话>#start`；第 n 轮是 `note`，编号 `<会话>#r<n>`，带上被验步骤和验收小任务的 `mark:`（`labels::of` 合起来）；自己停下来等到的，先合并 `runs.more` 里最新的任务标记（含 `mark:credential`），再问 `wait::outside(rd, run, path)` 补外来标记，落标和收紧成功才发开场话（`auto.md` W-66，第 3 批接上）；没有 `note` 就发 `Continue from where you stopped.`。日志里没有这一轮的，不管什么状态先发出去（停着的会话只排队，R-58），再看（我们发的每句话带 `via:` 标签，说明从哪来，再带 `by:` 标签，说明是谁的话，R-182；规则开的任务，小本子 `note` 附在 `first` 后面，W-44）。往开着的会话里送带标记的材料，由 R-117 的扩展先 `labels::mark` 再给模型看（M-145）。**开场话被抹了**（你要忘掉的、收回的在里面，日志里是 `Gone`）→ 现拼一份材料，里面已经没有那些，开头加一句 `Part of your instructions was removed at the user's request. The task again:`，编号 `<会话>#start.<第几次补>`；还是同一个会话，前面做过的都在。然后看状态：

| 状态 | 做什么 |
|---|---|
| `Idle` | 开场话是刚发的，等它；早就发过，是做完一轮了，进第 7 节 |
| `Interrupted{Crashed}` | 发一条 `<会话>#restart-<届号>`（文字见 R-86），再 `Resume{Continue}` |
| `Suspended{Paused}`、`Interrupted{Cancelled}` | `Resume{Continue}` |
| 刚分出来的（R-105），还没有新的用户消息 | 停着等你说话：不发 `#restart`，不 `Continue`。话来了先 `send` 再 `Resume{Continue}`，它第一眼看到的就是你的新话 |
| `Suspended{Budget}` | R-59 |
| `Suspended{Approval}` | 发 `NeedsAnswer`，R-60 |
| `Interrupted{Failed}`，停在这一轮开场话**以前** | 上一轮的事，已经处理过了（等到了额度、换了钥匙）：`Resume{Continue}` |
| `Interrupted{Failed{Transient}}`，停在以后 | 多半是断网或停机打断的：`Resume{Continue}` 一次 |
| 别的 `Interrupted{Failed}`，停在以后 | 进第 7 节，和刚失败一样 |
| `Ended` | `Canceled` |

- R-57 等结果只用 `docs/04-spec/05-runtime-driver.md:551` 的 12.1 节，不许看 `status()`。
- R-58 停着的会话收到 `send` 只排队，不会自己动（内核 T1，`crates/agent-kernel/src/decide/send.rs:7`），所以总是先 `send` 再 `Resume`。凡是要 `Continue`，先过 R-87。
- R-59 会话因预算停下（`Suspended{Budget}`；外部 agent 花到那一片也走这一条，`connect.md` C-234，下面的 `Resume` 在它那里是带着新的 `limits` 再 `start` 一次）：记完账再 `budget::hold` → `Go`：`Resume{Budget{limits}}`，`limits` 是绝对值，原样用 L 给的；`Wait`：让出名额，到点再试；`Short`：报 `Blocked{need: "budget"}` 加 `budget::short`，会话留着，加了额度走 `Start` 同号接上，再走一遍这一条。没停时加的预算等它停了再用（`crates/agent-kernel/src/decide/resume.rs:29`）。
- R-60 等批准：先在事务外，对被问到、又写了 `preview` 的调用各调一次 `action::preview`（`ledger.md` L-61），再一个事务里带着结果 `approve::from_session`（按 `(session, of)` 去重，`void` 的不算：待办作废了、会话还停在那里的，再建一条）和 `budget::close`，让出名额；`approve::later` 说能先排队后办的不用停。`approve::decisions` 答全了 → 一个事务里先 `approve::take` 再重新 `hold`（有一条刚被收回、或者钱不够，整个退掉接着等，`ledger.md` 7.2 第 5 步）→ `Resume{Approval{of, decisions}}`，送的就是 `take` 交出来的那一份 → `approve::settle`（L-110，每次接上会话也先调一次）。等了 10 分钟还没答就 `close` 会话（放掉容器和内存；`session_is_idle` 说不闲的，满 24 小时没人碰才关，R-195），答复后按 R-55 重开；内核的批准能活过重启（`crates/agent-kernel/src/decide/recover.rs:7`）。会话关着等的时候，工人每分钟用 `Store::read` 看一眼日志有没有变长（R-63）；长了，就是你在没接进 Gateway 的终端里打开那个聊天、答了（步骤的会话只有 Gateway 开，R-218）：照 R-55 接上，先调 `settle`。
- R-177 **脚本里面停下来等你的**：工人在父会话的日志里读到 `script_asks{session, of}`（`tools.md` T-116），拿里面那个会话的编号走 R-60 同一段代码：建待办（标题后面接 ` (inside weekly_prices, call 7)`，去重键仍是会话加 `of`）、让出名额；答全了把 `Resume{Approval}` 送给里面那个会话。和 R-60 不同的一处：父会话不关，它的工具还开着。等的时候不算卡住（R-81），也不算步骤的时长（R-123）。待办作废、步骤取消，里面的跟着父会话一起停。断电：Gateway 起来后，父会话那次调用是不明，照 `tools.md` T-117 接着跑，里面的批准还在，认的是同一条待办。理由：后台的脚本也能停一夜等你，不占名额。

### 6.3 读日志、记账 {#runner-6-3}

- R-61 会话的花费和回执只从日志里来，不从扩展里来。工人一边读订阅流，一边把花费（`budget::spends`）和外部动作的 `ToolResult` 攒成 `LogRows`，有东西就写库，最多攒 1 秒：`budget::settle`、`action::settle`、把 `attempts.log_seq` 推到这里，同一个事务。库报 `Full` 时攒的、要上报的都不丢：每 60 秒照 `log_seq` 重来一次，写进去为止（`P15-R41`）。读到带路径的 `Custom{kind="project_files"}`（E-180 写的，第 2A 批起才有；`owner` 是 `actions` 的不发，那两句只留在日志里，`act.md` P-80、P-62），发一条 `channel::tell`，键 `project_files:<会话>:<路径>`，正文是它的 `text`。读到 `Custom{owner = "mcp", kind = "tools_changed"}`（`connect.md` C-157，第 2A 批起才有）也发一条，键 `tools_changed:<会话>:<这条记录的序号>`，正文是它的 `text`：同一次变化只有一条记录由 C-157 管着，这里按记录算，重开不会发第二遍；按字算的话，下一次又改成同样一句就没人知道了。
- R-62 上报只有一段代码，工人报、代停、丢句柄、开机补报都走它。先把日志读到头，没交结果的拼一份接手单（`handover::collect`，`connect.md` C-211）；再一个事务：`budget::settle`、`action::settle`、`action::close`（收掉没有结论的意图行，L-108）→ 本会话还有**要等的**不明动作（就是 `action::close` 交回的那几个：`final` 级、`unknown`、`next_ms` 不空；`change`、`draft` 级的照查但不等，`ledger.md` L-68），不管原来想报什么都改报 `Unknown{actions}` → `apply(Report)`，带上 `wrote`（这次写没写过文件）→ 拼了接手单的 `handover::keep` → 还会接着用这个会话就 `budget::close`（退预留；`Parked(Offline)` 不走这里，后来再被叫停也不补退，`ledger.md` L-12），不会了走 R-19（里面也有这一句）。工人接上会话时从 `log_seq + 1` 补；`ledger` 按 `(session, seq)` 唯一，重复写没事。 RB-LIVE 按 R-52 在报告的同一事务决定写权；停稳前缺凭据照样上报并保留独立占用。
- R-63 会话没开着也能补：`Store::read`，不拿写锁。

**为什么**：扩展的 `on_event` 是内存里的队列，断电就丢。会话以日志为准，任务以库为准，外面以回执为准，中间靠“读到第几条”接上。开场话是为了分清：停下的是上一轮，还是这一轮。

### 6.4 几种执行方式 {#runner-6-4}

| 方式 | 怎么来 |
|---|---|
| 直接工具 | 步骤种类 `tool`，第 9 节 |
| 默认循环 | `Shape::Solo`：一个步骤 `main` |
| 先规划再做 | `Shape::Plan`：`plan`（交一个 `{items: [{title, prompt}]}`，最多 20 项；`Goal.batch` 的最多 100 项，先把有哪些看全，一样东西一项，再多就几样合成一项、写清是哪几样）→ `work`（`map`，一次一个）→ `wrap`（汇总成答复） |
| 独立复核 | `Shape::Review`：`main` 加一条 `use = "review"` 的验收，角色 `reviewer`，由 V 执行 |
| 外部 agent、厂商原生执行器 | `who.executor = "<名字>"`，C 实现 `Executor` |

- R-64 `task/shapes.rs` 只有一个函数 `shape(kind, goal, at_once) -> Graph`，`at_once` 是 `Plan` 里同时做几项。选哪种见 R-146，没选就是 `Solo`；`out` 放在最后一步上。`kind = task` 的图（交上来的也算），没有下游的那步没写 `checks` 就加 `{ use = "auto" }`：你没写标准时靠它验。它是我们加的，不算“有验收”：不因此要求 `submit` 和依据（第 7、8 节）。都是普通的图，没有第二套执行循环。
- R-146 **一句话的任务，先收下，再想怎么做**（`drive/plan.rs`，第 2B 批；在那以前都是 `Solo`）。`create` 不等模型：先照 `Solo` 建图，`runs.goal` 只放原话。你点了 `shape`、交的是图或流程的，`goal` 当场就写全，不走下面这步。
  - R33 组装 WayFacts 时先传 `light: None`。M39 再接 M-29 的本地判据，既有授权下按现有清单与可信上界给 `Light::Reads` 或 `Light::Script`。只在决策时计算，绝不从输入、模型或恢复载荷反序列化提示。改图与恢复只处理尚未提交的选择，已提交的图照事件重放。执行前按 R-49 和 RT-E 重验，范围缩小就舍弃失效材料，已做动作不重发，不暗换更贵做法。显式要求、等待、逐件独立 review、预算和禁止项始终有效。`untrusted_light_hint_does_not_skip_checks` 在 M39 接线前后都跑。
  1. 派活时见到 `goal` 只有原话 → 排队原因写 `plan`，在事务外调 `route::goal`（简单的话不叫模型，M-30）、认一认有没有现成的流程（`route.md` M-162，没有相近的不叫模型）、`way::decide(..).await`（纯规则，你写了挑做法的程序才问它，M-158）；它说要规划方出图的，再调 `planner::plan(.., goal, pick.review, facts, ..)`；它回 `Bad`、`Short` 的，和回 `Call` 而种类是 `missing_cap`（没有一个模型收得了这份材料，等也等不来）的，图用 `Solo`，要审查的给那一步加 `{ use = "review" }`，理由照 M-85 写；别的 `Call` 等厂商。干活的模型自己也在 R-152 那种冷却里，就先不想，等它好（想到一半才坏的，这次不存）。钱记这个任务。最多 4 个任务同时想，不占会话名额。
  2. 一个事务：`goal` 还是只有原话、`main` 还没开始 → 存 `runs.goal`（连同选了哪种、为什么、多说的那句 `WayPick.say`、现成的那几件 `WayPick.have`；材料包的 `Task`、`Already available` 从这里取）、记 M-171 那句（`goal::ruled_out` 给）、照 M-82 收紧上限、`apply(Patch)` 换成选中的图、`budget::mark`（估价高值的 2 倍，`ledger.md` L-30）、`budget::ask_first`（写法同 R-32；`Shape::Plan` 的等 `plan` 交上清单，在那个事务里问）。你这时已经改过图的，只存 `goal`，图不动。
  3. 断在中间且 `goal` 还只有原话，照原重试门再想一次。只在抽取时断一次的夹具仍为两次小模型请求。若匹配或规划也已发生，全部抽取、匹配、规划与重试按实际请求逐笔计费，未结预留先对账。抽取目标的回退按 M-84，出不来图按 M-85 生成 `Solo`。必须保留原定对象、等待、复核、审批和安全约束，无法保留就阻断相关执行与交付。

  理由：先想好再收下，断电就丢了你说的话；触发器在自己的事务里建任务，也没法等模型。

### 6.5 半路换做法 {#runner-6-5}

- R-65 `Keep`、`Nudge` 带着 `swap` → 重新 `pick`、`plan` → `Cancel{Graceful}` → 等停稳 → `close` → 带新的 `Overrides` 重开 → 发 `Replan`（从什么换到什么、为什么；`swap` 这时才清）→ `Resume{Continue}`。还是同一次尝试。换到一半断电：`swap` 还在，再换一遍。
- R-66 正在等批准时不换，等批准有了结果、这一批工具做完再换。岗位收窄了（A-5 的 `narrowed`）也走 R-65。它叫出去、还在跑的子任务一起问：顺着 `parent_run` 一层层往下，每个重算一次 `agent::bound`（`team.md` A-28），真变窄了的，在它自己的安全点照 R-65 换上，还是同一次尝试；没变窄的不动。工人开会话时记下 `bound` 看过的那几个岗位，等着它们的 `agent:<名>`，不另外轮询。断电：重开会话本来就重算一遍。理由：你看见它改错了，把岗位的 `write` 去掉；岗位自己停了，它放在后台的那个子 agent 却接着把 200 个文件改完。
- R-145 模型 `quota overloaded missing_cap`，或 `transient` 重试用尽，而且写了备用：不上报，调 `route::fallback::next(app, ctx, failed)`，给了就照 R-65 换上，**同一次尝试、同一个会话**接着做；换之前先对完不明的外部动作（M-5）。换不了的，厂商坏了照 R-152 等，别的才上报。

### 6.6 会话里的 `runner` 扩展 {#runner-6-6}

- R-143 岗位和子 agent 怎么接：`agent::gate(rd, name)` 问四次：建任务时（总是收下）、开始尝试前、`before_model`、外部动作执行前。答 `Next` 的照 `team.md` A-100 那张表：新开的尝试用新的，负责人也换过去；接着原来那次的（`Start` 的 `same`）和在跑的，`stop` 为假就照旧。`Hold` → 留在排队，原因 `agent: rivals-scout is paused`；`Off` → 没开始的，同一个事务里 `Start` 再报 `Failed{missing_cap}`（备用写 0），变 `held` 等你换人（A-46），在跑的（只认 `Off`）停下报 `missing_cap`，不走 R-145。开、重开会话以前调 `agent::bound(rd, run)`，放进 `SessionWant.bound`。收信：工人订着自己会话的 `session:<编号>` 流，见 `mail` 就 `message::drain`，每条照 A-22 决定 `Ack Later Send`，不往 `run:` 流写。`create` 见到 `Cause::Agent` 就把 `switches` 置 0。
- R-117 只装在 Gateway 开的会话里，排在扩展清单**最后**，`rechecks()` 是真。OA03 `before_model` 从原日志折出 `Meter`，`HookCtx.view` 仅供本次上下文。依 L-118 同一已结快照与日志水位去重，注入按额度版本和实际发出请求的进度恢复。调 `budget::check`（只读，L-118），不行就返回错误 `runner halt: stopped | refill | short`（容器引擎没了是 `env`，R-185）；会话停在 `Interrupted{Failed{Prepare}}`。运行时会在前面加一截（`extension runner: before_model failed: `），所以工人先用 `agent_runtime::hook_error` 拆出扩展名和原文，扩展名是 `runner` 才认，不上报：`stopped` 等放开（停了以后你又说过话的那个聊天，`stop::active` 答没停，不会报它，`ledger.md` L-83），`refill`、`short` 照 R-59 要钱（发 `Continue`）。 批 1 的 X05 已要求任务钱额提醒。检查通过后按 L-155 和 L-39，用同一快照的本份已花加本会话未入账净增（按表内已结部分去重，R-61），不扣预留；显式上限也适用。达到 warn 才用 B-28 的 once 注入，不写用户提醒、不进历史。按会话、任务账户、种类、本份基数和上限去重，重开从 own_events 和已完成请求进度恢复。续片拒绝不消耗提醒，准备后未发须重备，不能仅凭 injected_once 准备记录认定送达。
- R-118 `before_tool`：过闸的第一遍先问 `action::unattended(rd, who, d, UNATTENDED_WRITES)`（`ledger.md` L-55，P15-L21 合并以前没人看管的外部写入在这里就 `Deny`，不建待办；你批过、马上要跑的那一遍不问），再 `action::look`，做过的、结果还不明的不让再做；真要跑的那一遍（`recheck`）先看总停（外部写入、开后台任务、叫子 agent 三样问 `stop::over`，别的问 `stop::active`，`ledger.md` L-83），再看批准是不是在总停以前给的（L-86）；写了数字单价的工具（标注里有 `price_micros`，`connect.md` C-135）接着看钱：剩下的不够这个单价就 `Deny`，`blocked: <做什么> | rule: it costs $0.50 and only $0.20 is left in run:r1 | to allow: openagent cost limit run:r1 --usd 6`，`--usd` 是这一份的上限（这里 5.00，L-155）加上这一次的价钱，往上取整到整美元：照着敲一遍就够；写的是真不够的那个账户（`run:r1`、`team:sales`，`ledger.md` 第 1 节的编号；不止一个就写剩得最少的），剩多少去掉不满一分的零头，所以不会写出“要 $0.50，还剩 $0.50”；剩多少和 `budget::check` 用同一份现折的数，同一批里排在前面的已经算进去；没写单价的、单价要从回应里取的不查，发信、写文件不因为没钱被拦；写了 `preview`、又不是你批过的（`allowed_by` 不是 `ask:` 开头）先 `action::preview`，报错就 `Deny`（L-61）；再 `action::intend`，提交成功以后先把那一行的 `biz_key` 交出去：`act.note_key(会话, 调用, biz_key)`（命令行自己带编号的那几样用它，`act.md` P-116），再放行。写不进库 → `Deny`：`blocked: this action could not be recorded first | rule: action log (runner.db) | to allow: free disk space, then retry`。只读和本地的调用不写库。
- R-119 `assemble` 交出 `submit`；要它的步骤，工具单里要加上这个名字，不然看不见。模型和图只能提下一步；授权、限额、提交都在这里和 5.4 的事务里。

**现有代码**：七个调用照用（`crates/agent-runtime/src/runtime.rs:253`、`:467`、`:889`、`:901`、`:909`、`:914`、`:919`），`start` 会接手空日志。**套用还是自己写**：自己写，约 600 行。

**怎么测**（`exec_session.rs`，用 `FakeProvider` 和 `MemStore`）：表里每一行一例；会话被别的进程占着，放开后自动接上；加预算后接着原会话跑；批准等了 10 分钟会话已关，答复后接着做；半路换模型，尝试数没变。先想再做的在 `plan_first.rs`，父子之间的在 `drive_family.rs`，名字都在卡里（P15-R13、R14、R27、R31、R33、R36）。断电（`crash_exec.rs`）：`exec.{opened, sent, settled, logged, reported}` 各断一次，每条 `Usage` 在 `ledger` 里正好一行，每句开场话在日志里正好一条。

## 7 停稳以后 {#runner-7}

**做完是什么样**：待办还开着、改了文件没验证、什么都没说就停，会被提醒一次；还是这样就照实收下。

**怎么做**：两个纯函数，不碰库，不碰会话。

```rust
// drive/facts.rs
pub struct LogFacts { pub said: BTreeMap<String, u64> /* 见过的 request_id 和它的 seq */, pub stopped: u64 /* 最近一条 Suspended 的 seq */,
    pub limits: KernelLimits /* 内核现在的上限，给 hold 的 keep */, pub approved: BTreeSet<u64> /* 送到过的批准，of */, pub text: Option<String>,
    pub submit: Option<Json>, pub last_tool: Option<(ResultStatus, Vec<Block>)>, pub changed: Vec<String>, pub ran_after_change: bool,
    pub open_todos: Vec<String>, pub timer: Option<u64> /* 这一轮用 `timer` 定到几点，R-133 */, pub fail: Option<(FailClass, String)>, pub used: Spent, pub head: u64 }
impl LogFacts { pub fn fold(&mut self, e: &Event); }
// drive/finish.rs
pub enum Act { Report(Outcome), Say { id: String, text: String }, Continue, Budget, Answer { of: u64 }, Park(Parked), Offline }
// FinishSpec 带着：要不要交结果；没答的问题；定着的钟；没做完的子 agent；env.jobs() 里还在跑的名字
pub fn after_settle(f: &LogFacts, s: &Status, job: &FinishSpec) -> Act;
```

`Idle` 时从上往下看，第一条成立的就是答案（次序：R-133 → R-67、R-68 → R-132 → R-69 → R-70）：

- R-133 这一轮没交结果，却有东西要等：这个会话名下还开着的 `question`、`server` 待办（L-122；`notify` 的不建待办，`route.md` M-144）→ `Blocked{need: "answer"}`，回答用编号 `ask:<待办编号>` 送进原会话；这一轮同时也定了钟的，`detail` 里带上那一刻的 UTC 毫秒，钟照走（`auto.md` W-134）；用 `timer` 定了钟的 → `Blocked{need: "time", detail: <那一刻的 UTC 毫秒>}`（W-98）；还有没做完的子 agent → `Park(Children)`（R-130）。
- R-67 要交结果（有 `out` 或验收）却没有 `submit` → 说 `#submit-<轮>-1`：`Finish this step by calling the submit tool with your result.`，再没有说 `#submit-<轮>-2`，还没有 → `Failed{bad_output}`。
- R-68 不用 `submit` 的步骤，最后一轮没有正文 → 说 `#answer-<轮>`：`You stopped without an answer. Write the answer now from the results you already have. Do not run any tool again.`。还是空的 → `Failed{bad_output, "the model gave no answer"}`。
- R-132 `env.jobs()` 里还有后台进程在跑 → 说一次 `#jobs-<轮>`：`Still running in the background: <名字>. They stop when this step ends. If you need their result, wait for them with the process tool; otherwise just finish.`。再停稳就照交，进程停掉。不自动等：开发服务器不会自己停。对话的会话不说这句：后台命令没跑完，它就不关（R-195）。
- R-69 停下前看一眼（`#check`，一次尝试最多说一次）：有没做完的待办；或者改过代码类文件、之后没有成功跑过任何命令。**只有 `write`、`edit` 写成的才算改过**：命令（`bash`、`python`）自己写出来的、下载来的、别的工具做出来的都不算；扩展名是 `.md .txt .rst .csv .log`、`.pdf .docx .xlsx .pptx`，和图片、音频、视频的（`.svg .png .jpg .jpeg .gif .webp .mp3 .wav .m4a .ogg .mp4 .mov .webm`）不是代码。理由：命令写出来的，分不清是它改的还是编译出来的，而且它刚跑过命令。合成一条：`Before you stop: 2 to-do items are still open: …. You changed 3 files and ran nothing to check them: …. Do what is left, or say why it is not needed, then finish.`，待办之间用 `; `，文件之间用 `, `，没有的那半句不写；只有一个的写单数，写 `them` 它会去找第二个：`1 to-do item is still open: …`、`You changed 1 file and ran nothing to check it: …`。`submit` 的状态是 `blocked`、`needs_attention` 时不提醒。
- R-70 都不成立 → `Ok`。还有要查的不明动作时，R-62 会改报 `Unknown`：这一步变 `held`，查清了自动放行（L-67）。有 `submit` 的照第 8 节翻；没有的，输出就是最后一段正文。

别的状态：

| 状态 | 结果 |
|---|---|
| `Interrupted{Failed{class}}` | 按下面那句翻成 `Failed{kind}` |
| `Suspended{Budget}` | `Budget`（R-59） |
| `Suspended{Approval{of}}` | `Answer{of}`（R-60） |
| `Suspended{Paused}`、`Interrupted{Cancelled}` | 是我们叫停的：该停就结束，该接着就 `Continue` |
| `Ended` | `Canceled` |

`FailClass` 翻成 `FailKind`：`Transient Overloaded Auth Refused` 同名；`ContextOverflow` → `too_long`，`Invalid` → `bad_input`，`Prepare` → `crash`，只有 `hook_error` 拆出来扩展名是 `breaker`、原文以 `stopped: the model repeated the same call` 开头的（L-106）是 `stuck`，别的扩展说同样的话不算；`Cancelled` 但不是我们叫停的 → `transient`。`quota`、`billing` 要看报错文字：`route::after_fail(class, 文字)` 可以改细，并给出几点恢复。

- R-71 每句提醒都带固定的 `request_id`（`<会话>#check` 等），说没说过看日志。
- R-72 直接对话也用这两个函数：`-p` 全用；交互对话只用 R-68：人在场时，模型停下来问一句是正常的。

**为什么**：不补问，活干完了只是没说话，整步就要重做。OpenClaw 也只问一次，不重跑工具（https://docs.openclaw.ai/concepts/agent-loop ）。

**现有代码**：没有。**套用还是自己写**：自己写，约 300 行。

**怎么测**（`finish.rs`，表驱动）：每条规则成立和不成立各一例；提醒过一次后直接 `Ok`；`unanswered_question_blocks_then_resumes_same_session`；`background_job_mentioned_once`。不误伤：只改了文档的不提醒；`dev_server_does_not_hold_the_step`；`notify_only_question_does_not_block`；`auto_check_needs_no_submit`（等东西的几例在 `finish_waits.rs`，含 `open_service_question_blocks_the_step`）；交互对话里有待办、模型在问你时不插话。

## 8 `submit`：按格式交结果 {#runner-8}

**做完是什么样**：没有依据的“做好了”交不上来。

**怎么做**：后台任务里每个 `agent` 步骤都带这个工具。写了 `out` 或验收的必须交，不交会催（R-67；自动加的 `auto` 不算，R-64）；没写的可以不交，停下时的最后一段话就是结果。它们带着它只为了说得出“缺材料、缺登录、没有变化”，和给下一次留 `note`：

```json
{ "status": "done | progress | no_change | blocked | needs_attention",
  "output": {}, "evidence": [{ "what": "tests pass", "ref": "call:c41_0" }], "blocked": { "need": "…", "detail": "…", "files": [], "on": { "feed": "google/gmail_inbox" }, "timeout": "7d" },
  "news": "…", "risks": ["…"], "next": ["…"], "subject": "…", "data": [], "note": "…", "replace": false }
```

- R-73 收下之前依次查，第一条不过就回 `Error`：
  1. `status` 是 `blocked` 时要有 `blocked`，不查 `output`，带了 `on` 的当场查等不等得到（`auto.md` W-123，第 3 批起）；`no_change` 没带 `output` 也收：没有变化，本来就没什么可交；别的 `output` 要过 `agent_flow::schema::validate`，报错带路径：`output.items[2].price: expected number, got string`，最多列 10 条。
  2. 这一步有验收、`status` 是 `done` 时，`evidence` 至少一条，而且每条 `ref` 都查得到：`call:<编号>` 在本会话日志里且结果是 `Ok`；`file:<相对路径>` 存在；`artifact:<编号>` 存在；`url:<网址>` 在本会话里读过。一条都没有：`this step has checks; add evidence with a ref like call:<id>, file:<path>, artifact:<id> or url:<address>`。查不到：`evidence call:c41_0 is not a successful call in this session`。一条查不查得到写成 `pub fn backed(rd: &Reader, log: &[Event], ws: &FsPath /* 工作区 */, at: &str) -> Result<bool, DbError>`（`tools/submit.rs`），记忆那边把关（`memory/gate.rs`）也调它，不另写；不认识的写法答假。
  3. 材料包里给了 `subject`（审的是哪次提交、哪一版交付物，由 `route.md` 9.1 的 `Inputs` 那一段放）时必须原样带上：`this step reviews commit 3f2a91; your result is about commit 9b1c07`。
  4. 这一轮已经交过：一样 → `Ok`，不多记；不一样又没写 `replace: true` → `a result was already submitted; set replace to true to change it`。
- R-74 收下就发一条 `Custom{owner: "submit", kind: "result"}`。在它之后我们又发过 `#r<轮>`（返工、等到了东西）的不算，剩下的最后一条算数。
- R-75 翻译：`done` `progress` `no_change` → `Ok`，带上是哪一种；`blocked` → `Blocked{need, detail, files, on, timeout}`，等什么、谁让它继续，只照 `auto.md` W-56 那张表，等到了接着原会话做；`needs_attention` → 也是 `Ok`，`state = attention`：输出留着，步骤停下，进待办（L-109）。
- R-76 上游重做过，这一步的代就变了，旧会话交上来的记 `late`，不改状态。`wrote` 是真的（旧的那次改过文件），上报的同一个事务里 `channel::tell` 一条，键 `late:<任务>:<路径>:<代>:<尝试>`：`An outdated try of step "write" had already changed files. See what it did: openagent undo --list --task r12…`。只告诉，不停、不撤：新的那次可能正接着用。旧的那次对外做过的照 `ledger.md` L-65 查，和迟不迟到没有关系。
- R-164 **做的时候发现计划该变**（第 2B 批）。`submit` 的 `news` 可以不写，一两句话，最多 500 个字符，超了报 `news is 612 characters; keep it under 500`。参数说明：`Only when you found something that changes the plan itself: a company was bought, two items are one, a source is gone. Not for results.`；`blocked` 的不看它，要说的写在 `detail`。随 `Outcome::Ok` 的 `news` 上报，返工以后以新交的那份为准。`todo` 给出 `Ask{why: Replan}`（`flow.md` F-116），驱动器不建待办，在事务外叫 `planner::replan`，同一个任务同时只叫一个：

| 它回 | 做什么 |
|---|---|
| `ops` 有值 | `apply(Patch{base, ops, why: fix.why, news})`，`news` 是问的时候那几条的 `seq`。撞了 `Conflict` 不算答过，下一轮带着新版本再问 |
| `ops` 是空的：不用改 | 同一条命令，`ops` 空着，`why` 是 `fix.why` |
| `Err`（没钱、连不上、答得不合格），或者补丁被拒（图不对、多要权限） | 同样空着答，任务接着跑，**不等、不停**；另 `channel::tell` 一条 `Note`，键 `news:<任务>:<第一条的 seq>`：`Something new came up, but the plan was not changed (<原因>): <那几条，合起来最多 300 字>` |

  问过 3 次以后又来的，驱动器看到 `reported` 带着 `news` 就照最后一行告诉你，原因写 `already changed 3 times`。断在问到一半：`todo` 还给这一条，再问一次；答完那次提交以后断：不再问，图只改一次（F-117）。理由：发现了只写进汇总，没人去查收购方；为一条新情况把整个任务停下来等人，或者等一家坏了的厂商，都比不改图更糟。
- R-165 **一步交出来的图**（`flow.md` F-118，第 2B 批）：驱动器取出那个值，过 `graph::read`（用满的 `CheckCtx`），再用 `more` 和**这个 `flow` 步骤自己的权限**比：它写的 `who`、所在流程的 `[defaults]`、任务的，照 `App::plan` 合出来，和 `agent::bound` 取交集。多要的一条一句进毛病清单：`step "fetch" wants the tool "bash", which this step does not have`，和别的毛病一起退回去，不变成待办：想多给，把工具写在这个 `flow` 步骤上。`graph` 引用到的那一步，材料包的 `Deliver` 里接上图的写法（常量 `planner::GRAPH_HELP`，规划方的提示词用同一份），末尾列出这里能用的工具和角色。理由：不比，一句话就能让后面的步骤多出 `bash`；不给写法，模型只能猜键名。 RT-C 规划、补丁、重启、展开后按最新图重算 M-156，只有版本和目标未变的合格复核可沿用。不可逆动作在送批和落地前复核票据，预算不够不得跳过。
  - DW06。显式 `graph` 引用指向工具步骤时，R33 在写事务外用 `Store::read` 读该步有效尝试的会话日志，按 R-80 核 `ToolResult`、调用号和 `output`。只接受明确带调用号的结构化 `value`，并核对与步骤输出相同，再按引用取值。缺记录、正文仅在展示文本里、超限改交编号、结果不明或证据不符，一律走 `bad_input`，不派子步骤。提交 `expanded` 前复核来源步骤、尝试和图版本仍相符，已展开的按 F-118 恢复。工具交坏图由 `flow` 报 `bad_input`，模型交坏图仍按 F-118 退回。脚本和模型同样过完整校验和权限比较。R33 先用测试工具验这份协议，X43 另用真帮手和实际 Direct 贯通，验收见《04》J11。 RT-D 取值时钉住来源步骤代、输出摘要和有效提交记录，模型只认本轮成功 submit。原事件重投去重，同调用多份冲突值拒绝。提交前再验最新 CheckCtx、来源、权限和预算，版本变动重读重验，无关修改不使有效已完成结果重跑。子开工前仍走 R-49。来源过期、撤权、超限或余额不足都不能偷开工，未知动作先查单。

**为什么**：编一个编号当场被打回。五种状态照 OpenClaw 的 `record_result`（https://docs.openclaw.ai/automation/cron-jobs/payloads ）。

**现有代码**：工具报 `Custom` 用 `ToolCtx` 的 `Emitter`（`crates/agent-runtime/src/links.rs:32`）。**套用还是自己写**：自己写，约 250 行；格式校验用 F 的。

**怎么测**（`submit.rs`）：每种打回一例，文字逐字比；五种状态各翻一次；同一轮交两遍只有一条。`plain_step_can_report_blocked`。不误伤：没有验收的步骤不带依据照收；`no_change` 不要依据，`no_change_without_output_is_accepted`；`plain_step_without_submit_is_done`。

## 9 直接跑一个工具 {#runner-9}

**做完是什么样**：`tool` 步骤不叫模型、不花钱，但权限、批准、脱敏、断电后的“结果不明”和 agent 调工具一样。

**怎么做**（`exec/direct.rs`）：`pick` 见到 `tool` 步骤，给一个包着会话执行器的 `Direct { tool, args }`。它的 `start` 先看要不要查 `action::find`（R-80），再照 R-78、R-79 换掉 `job.plan` 的模型、工具、扩展、步数和 `job.first`，转给会话执行器；`next()` 见到 `Stopped`，用 `LogFacts.last_tool` 照 R-80 换掉 `outcome` 再交出去。工人、会话执行器都不用改。

- R-77 运行器登记一个 `Provider`，协议名 `direct`，和一个叫 `direct` 的模型条目：价格全 0，窗口 1000000，不取密钥。
- R-78 步骤的 `tool`、`args`（模板已经填好）写成第一条用户消息，一个文本块：`{"tool": "fetch", "args": {…}}`。`stream()` 看最后一句这种 JSON 和它后面的（一场会话能接着送下一句，`connect.md` C-148）：还没有工具结果 → 回一个 `ToolCall`；有了 → 回一段空话 `done`，停；结果后面又来了 `ask:` 或 `again:` 开头的一句 → 把同一个调用原样再发一遍（外部服务反过来问，你答了，L-122；送给这种会话的回答，正文以 `ask:<待办编号>` 开头）。内容不是合法 JSON → `Invalid`。
- R-79 直接工具步骤也先合并凭证标记并执行 `act.md` 第 6.2 节的出站检查，重发同样检查。会话只装这一个工具，加上它 `uses` 里的（照 `tools.md` T-118，模型看不见、直接叫不动）；扩展装 `runner`、配置里 `gates()` 答真的全部（`base.md` B-262：权限、停用、标签、动作、刹车、你的脚本钩子、别人写的守卫），和带来这个工具的那一个，只加字的不装；压缩器 `none`；`max_steps = 20`：平常两步就停，多的留给来回问答。
- R-80 停稳后看最后一条工具结果：`Ok` → 输出（包的工具对外做成了、结果却不合它自己写的 `output`，`base.md` B-289：带 `state: attention`，停下给你看，不重做）；`Denied` → 先问 `action::find(session, call)`：给出一行 `done` 的，是以前的尝试做成过、内容也一样（`ledger.md` L-62 第 3 条），报 `Ok`，输出从那一行记着的会话日志里取当初那个调用的结果来变，日志没了、当初的结果不是 `Ok` 的用 `{"receipt": <回执>}`，对不上 `out` 的照下面做成了的那种停给你看；没有这一行才是 `denied`（返工会带着下游重跑，做过又一样就是这一步已经完成，不是被拒绝）；`Error` → 工具是能力包的、最后一行以 `[<种类>]` 开头（`packs::said`，`base.md` B-290）就报那一种：`auth` 停下等你，`quota` 等到恢复，别的照 `flow.md` 9.1；没有才是 `tool`；`Unknown` → 有外部动作就 `Unknown{actions}`，没有就 `tool`（可以再试）。**查清以后怎么接**：这一步因为动作不明停在 `held`，结论出来由系统 `release{Rework}` 放回来、同号接上（`ledger.md` L-67）。工人接上时先问 `action::find(session, call)`，不叫模型：`done` → 直接报 `Ok`，输出 `{"receipt": <回执>}`（真正的结果已经丢了；这一步写了 `out`、回执对不上它的，带 `state: attention`，停下给你看一眼，放行时可以把结果填上，`flow.md` F-47）；`absent`、`failed` → 这一轮的开场话换成 `again:` 开头的一句（编号照 R-56 是 `<会话>#r<n>`，日志里有了就不再送：送出去以后、工具开跑以前断电，重开不会有第二句、也就不会发第二遍），`stream()` 把同一个调用原样再发一遍（R-78）；最后一条工具结果已经不是 `Unknown` 的（再发的那次跑完了、没上报就断电），不问 `action::find`，照前面用那条结果；你选了 `leave` 的（还是 `unknown`、`next_ms` 空）→ 报 `Ok`，输出 `{"receipt": null, "unconfirmed": true}`，这一步写了 `out`、它对不上的，同样带 `state: attention`（不带的话 `flow.md` F-38 当成没做成，去换做法，新加的步骤可能把这件事再做一遍）。这三种都不许再报 `Unknown{actions}`：没有人会再来放它。输出，取第一样有的：① 工具交了**结构化内容**的，就是它：工具用 `ctx.emit.emit("output", data).await`。`data` 是 `{"call": ctx.call, "value": <任何 JSON>}`。紧凑 JSON 超过 256 KiB 时，先按材料规则遮密、存内容块，交 `{"call": ctx.call, "blob": "<hash>"}`。按 B-43 取落盘后的 `Custom`，不给模型看。同次多条取最后一条。② 记过来源的（`Custom{kind: "source"}`，`state` 是 `Ok`、`text` 有值，`tools.md` T-29：`fetch`、浏览器读的页），是 `{"source": <编号>, "url": <final_url>, "title": …, "text": <那份正文的全文>}`，不看给模型看的那几行：那里有抓取的时刻，每次都不同，下游就天天全部重做。③ 文字是 JSON 对象或数组就用它，否则是 `{"text": "…"}`；被截断放进内容块的，读全文；超过 256 KiB 存成交付物，输出是 `{"artifact": "p…", "bytes": n}`；`ext` 步骤的大结果也照这样存。 RT-D 以上取最后一条仅供普通取值。图另查原始事件，按可信执行上下文匹配会话、尝试、调用、发射者和成功收尾，不能只信 data.call。
  - `LogFacts.last_tool` 只有状态和展示块。Direct 从这次会话日志里找对应的 `ToolResult` 和 `ToolStarted`，只认两者之间、运行时登记的 `owner` 和调用号都相符的 `output`。登记在工具表的用工具名，扩展提供的用扩展名。只有 `ToolResult` 为 `Ok` 才采纳。读旧日志时，缺 `call` 且能唯一归属的记录仍可交普通数据。②③照旧，均不作工具画图的凭据。
- R-194 （第 2A 批）**`tool` 步骤没写 `out`，就用那个工具自己写的 `output`**（`base.md` B-289）：`task::outs(app: &App, graph: &mut Json)` 按工具名在目录里找，写了就抄进这一步的 `out`，在 `agent_flow::check` 以前做。三处调它：建任务（R-32）、改图、发布流程（`auto.md` W-80）。抄进图里就定了，包以后改了格式，已经建的任务不变。没写 `output` 的、找不到这个工具的，不动。理由：下一步取了它没有的字段，交的时候就说得出 `steps.b.prompt: steps.a.output has no "prise"`，不用跑到半夜才坏。

**为什么**：没选“自己调 `Tool::run`”：闸门、钩子、落盘顺序要再写一份。

**现有代码**：闸门照用；模型条目从 `HostParts.models` 加（`crates/agent-runtime/src/runtime.rs:97`）。**套用还是自己写**：自己写，约 200 行。

**怎么测**（`exec_direct.rs`）：读文件的步骤 `ledger` 没有花费；要批准的照样停下等；跑到一半断电，外部写的变 `held`，本地的再试一次；`answered_question_sends_the_same_call_again`。不误伤：平衡档下跑 `cargo test` 不问人。钩子、守卫、脚本工具在这种步骤里照样管用，在 P15-R44。

## 10 卡住能发现 {#runner-10}

**做完是什么样**：没有“永远在跑”的。卡住先自己救一次，再换一次尝试，才找你。

**怎么做**（`drive/watchdog.rs`；工人每分钟问一次，接到工人里也归 `P15-R19`）

```rust
pub struct Quiet { pub since: Instant /* 最后一次有动静 */, pub until: Option<Instant> /* 正在跑的工具写了 timeout：时限加 60 秒 */, pub parked: bool /* 让出名额了 */, pub nudged: bool /* 日志里有 #stall- 了 */ }
pub enum Stuck { Fine, Nudge, GiveUp }
pub fn check(q: &Quiet, now: Instant, stall: Duration) -> Stuck;                                 // 纯函数；骨架先永远答 Fine
pub async fn let_go(core: &Core, session: &str, live: Box<dyn Live>, settled: bool) -> bool;     // R-84 的后半段：关，等 10 秒，还不行丢掉、叫看门进程；真 = 丢掉了
```

- R-81 计时从最后一次有动静算起：订阅流上来的任何东西都算，包括一个字的增量、工具的一行输出。用 tokio 的单调钟。满 `[run] stall_minutes`（30）就是卡住。
- R-82 不计时：让出名额的各种等待（R-44）。正在跑的工具参数里写了 `timeout`（秒）的，只看它的时限加 60 秒，比 `stall_minutes` 早、晚都一样：到了时限它早该停，没停就是真卡住。没写的才看 `stall_minutes`。外部 agent 自己的命令写了时限的，由 `Progress` 的 `until_ms` 告诉看门狗，规矩一样。
- R-83 第一次卡住：`Cancel{Now}`，停稳后（照 R-87）说 `#stall-1`：`Nothing happened for 30 minutes, so the running call was stopped. Check the current state and try another way. If a command really needs longer, give it a timeout or run it in the background.`（`30` 写真等了几分钟），再 `Resume{Continue}`。第二次：`Cancel{Now}`，报 `Failed{stuck}`，由 F 决定再试还是找你。外部 agent 停的是整个进程，怎么接回来看 `connect.md` C-233。
- R-84 `Cancel{Now}` 60 秒还没停稳：`close`，等 10 秒；还不行就丢掉句柄，记一条，调 `env::reap::give_up(<会话>)`（它的进程和容器由看门进程马上清掉，E-181），照 R-62 报 `Failed{stuck}`；是 `todo` 叫停的报 `Canceled`，一定要报。丢过句柄的会话本进程不再接：走到要接它时直接报 `Failed{stuck}`，开新尝试。它迟来的外部动作由 `intend` 挡住（L-58）。 RB-LIVE 丢句柄和发出强杀不证明退出，R-52 占用跟到确认旧实例失去写能力。

**为什么**：OpenClaw 出过 “stayed wedged for **12.7 hours**”（https://github.com/openclaw/openclaw/issues/155347 ）。旧规格只看落盘事件（`docs/04-spec/15-phase3.md:236`），会误杀一直有输出的长编译。

**现有代码**：单次调用的时限一期已有。**套用还是自己写**：自己写，约 100 行。

**怎么测**（`watchdog.rs`，`FakeReply::Hang`）：卡住两次后是 `stuck`；停不下来的工具不拖住工人；`dropped_handle_is_given_to_the_reaper`。不误伤：`timeout = 7200` 的命令安静 100 分钟；每 20 分钟吐一行的跑 5 小时；等批准 3 天。

## 11 重启后接着干 {#runner-11}

**做完是什么样**：断电、重启后，任务、等待、待批、额度、整个团队都在，接着干；你停掉的不会又跑起来。把大家弄崩的那一个点得出名，别的照做。

**怎么做**

- R-85 顺序：① 数 `boot` 流：从最近往回，`started` 之后既没有 `steady` 也没有 `clean_stop`、又没被 `blamed` 点过名（R-169）的算一次非正常（这一次启动不算），连着 3 次就是“反复崩”（跑满 10 分钟写 `steady`）；② **补上停着的那段**：关了多久 = 现在 − 上次活着的时刻（饱和减）。活着的时刻取两样里晚的：`DirLock` 带着的修改时间（读不到就用这次 `started` 前一条事件的 `at_ms`）、最后一条 `boot/shifted` 的 `at_ms`。照 R-123 ② 全部推后，连同 `note("boot", "shifted", {slept_ms})`，**一个事务**（反复崩的，推完再暂停）；提交以后才第一次 `File::set_modified`，以后每分钟一次。`--here` 也先走这一步；`runner::core`（恢复备份、升级前试迁移、`gateway --check-data`）不碰这个时间。理由：抢到锁就改的话，端口被占、试迁移、推到一半断电，都会把关机那几天抹掉，默认 7 天的待办一开机就全过期；③ 没结束的尝试逐个补记账（R-63），同一个事务里照日志 `approve::settle`（`ledger.md` L-110；断电以前已经送进会话的批准先标上 `applied`，⑧ 里重看授权才不会把它收回来再问一遍）：补不了的记一条、跳过，留给开会话时处理，不挡别的；④ `budget::reconcile(core, true)`：收没主的预留；核对已花的那次一天一次，在后台；⑤ 收拾环境（R-155）；⑥ 照 `parts.rs` 的 `boots` 一行行补做（R-205）：没忘完的忘完、收拾导出到一半的对话、放开总停只做了一半的先补完（L-85）、任务结束了没写 `record` 的补上；⑦ 照 `watches` 起常驻的小任务，答了没执行完的命令待办再调一次 `carry_out`（L-115）；⑧ 走一轮（第 5 节）。
- R-155 **收拾环境**：启动第 ⑤ 步和以后每 10 分钟，各调一次 `env::sweep(&BoxConfig)`（残留的容器和进程，靠锁认）、`env::ssh_agent(&BoxConfig)`（只在 Unix；报错只记一条）。`Swept.waiting` 有值 = 那个容器引擎没答话、或者没开：环境是 `container` 的步骤，新开的、接旧会话的都排着，原因 `env`，`detail` 就是它给的那句（`docker is not responding`，或 `docker is not running: <第一行报错>`），别的照跑；60 秒后再调，答空就放。理由：没清就开工，新旧两个会同时写一个目录；死等，整个后台起不来。 RB-LIVE 在首次恢复、接续、派发和合回以前从持久流水重建未核清占用，E-101 逐实例查证，按 R-52 释放；不明的继续阻挡冲突项，其他目录仍可走。定期复核与退出回执都能唤醒。
- R-185 **容器引擎没了，等它回来，不算失败。** `runner` 扩展的 `before_model` 见到这个会话的环境是 `container`、`HostParts.envs.gone()` 又有值（`box.md` E-207），就返回错误 `runner halt: env`，所以那条命令以后一次模型都不叫。工人认出这一句（R-117）：不上报、不算尝试、不花次数，关掉会话，让出名额，`Parked(Env)`，原因 `env`，`detail` 是 `gone()` 那句。
  - 每 60 秒调一次 `envs.again()`，答得了就照 R-55 开同一个会话、`Resume{Continue}`。模型先看到上一条命令的结果是不明，自己看过再接着做。开会话、装配时碰到 `gone` 的，一样排着，不走 `env` 那种重试（`flow.md` 第 9.1 节）；引擎根本没装的照 `box.md` E-19 报，不等。
  - 每个任务通知一次：`Task r12… is waiting: docker is not running. Start it and the work goes on by itself.`。满 24 小时照常报 `env`。断电：重开后由 R-155 和装配时的探测再认出来，还是同一个会话、同一次尝试。
  - 理由：重来一次，前面的上下文和花掉的钱全丢；Docker Desktop 升级一次、引擎重启一次就几分钟，不该把整夜的活判成失败。
- R-86 接上被打断的会话时说（`#restart-<届号>`）：`openagent restarted while this step was running. A command may have finished without you seeing its result. Look at the current state first, then continue; do not repeat work that is already done.`。有子任务在跑的加一句 `Still running: <编号和标题>. Their results will arrive as messages.`。
- R-87 **每次要接着跑之前**，先 `action::settle`，把日志里不明的外部动作记下。结果不明的不自动重做，规则在 `ledger.md` 第 8 节；会话**照样接着跑**，同类的由 R-118 拦着，到收工还不明照 R-62。本地命令靠 R-86 那句话。
- R-88 反复崩：这三次里有尝试正在干活的任务（`attempts.status` 不是 `ended`、`parked_ms` 是空的；有步骤在 `checking` 的任务也算：重启后它马上会重新验收，照 R-85 ② 推时间时顺手从状态里看）才 `apply(Pause{why: crash_loop})`；只在等你、等时间、等回调的不动，提醒和到期照走。理由：能把进程弄崩的只可能是在跑的那几个。记一条待办 `openagent stopped unexpectedly 3 times in a row. 5 tasks were paused. Running every time: "resize photos" (r7…). [Resume all] [Leave paused]`，发通知；中间那句点的是三次断的时候都在干活的（R-169），一个都没有就没有这句。暂停和这条待办在同一个事务里；待办的键固定是 `crash_loop`，两个按钮怎么办见 R-169 第 5 条：已经开着一条，就只把数字改成现在一共暂停了几个，不再通知；这一次一个都没新暂停、那条待办也没开着：不建待办，但照样说一次，`channel::tell` 的键是 `crash_loop:<这一串里头一次不正常启动的届号>`（R-85 ① 往回数到的最早那条 `started`；中间有过 `steady`、`clean_stop`、`blamed` 才换，接着再崩不重复说）：`openagent stopped unexpectedly 3 times in a row. No running task was found, so nothing was paused. See <日志路径>, or run: openagent doctor`。新交的任务照常跑。
- R-169 **谁把大家弄崩的，点它的名；放开时一个一个试。**
  1. 记：非正常断掉以后的那次启动，在 R-85 ② 那个事务里写 `note("boot", "was_busy", {boot, runs})`：`boot` 是断掉的那一届，`runs` 是断的时候在干活的任务（R-88 那个判断）。最近三次的 `runs` 都有的，就是待办里点的名：按编号排，写 3 个，多的写 `and 2 more`。
  2. `task resume` 不带编号（待办上的 `Resume all` 就是它）不一起放：点了名的排最后，别的按交的先后；只恢复第一个，同一个事务里写 `note("boot", "trial", {now, since_ms, passed: [], left})`。
  3. `boot::trial`（到点表的一行）：`now` 满了 10 分钟、结束了，或者不在干活了（只在等），就把它放进 `passed`，恢复 `left` 的下一个，写一条新的 `trial`；都试完写 `now: null`。`left` 里你已经自己恢复、取消的跳过。每次跑时顺手收掉不用再答的待办（`approve::void`，原因 `already resumed`）：`crash_loop` 那条开着、却没有一个任务因为反复崩停着了；`crash_loop:<任务>` 的那个任务不停着了。理由：你敲命令放开的，待办还开着，下一次反复崩就只改它的数字，不再通知你（R-88）。
  4. 试着的时候又非正常断了：那次的 `runs` 去掉 `passed` 里的，正好只剩 `now` → 就是它。一个事务里只对它 `Pause{crash_loop}`，写 `note("boot", "blamed", {boot, run})`，建待办（键 `crash_loop:<任务>`）`openagent stopped unexpectedly right after "resize photos" (r7…) was resumed. Only this task is paused; the others go on. [Try again] [Leave paused]`，接着试下一个。还有别的新任务也在干活，说不准是谁 → `now` 挪到 `left` 最后，照常算一次非正常，不冤枉它。正常停机断在试的中间：下次启动接着试 `now`，10 分钟从头数。
  5. **待办上点了什么就办什么。** 两种待办都是 `question`，由 `parts.rs` 的 `answers` 里 `crash_loop` 那一行办：`boot::on_answer(tx: &mut Tx, a: &Asked) -> Result<bool, ApiError>`（`drive/boot.rs`），和你的回答同一次提交。

     | 键 | 选项，前一个是默认 | 做什么 |
     |---|---|---|
     | `crash_loop` | `resume`：`Resume all`；`leave`：`Leave paused` | `resume` 走 `task resume` 不带编号的那个函数（第 2 条）；`leave` 什么都不动 |
     | `crash_loop:<任务>` | `resume`：`Try again`；`leave`：`Leave paused` | `resume` 只恢复键里那一个，不碰别的、不写 `trial`；`leave` 什么都不动 |

     都答 `true`，待办标 `applied`。要恢复的已经不是因为反复崩停着了（你先敲了命令、取消了），就什么都不做，也标 `applied`。没有期限，第 1、3 天各提醒一次（L-50）。选了 `leave` 以后想放开：`openagent task resume`，或者带上编号。断电：没提交就是没答，待办还开着；提交了，恢复和那条 `trial` 都在。理由：没有这一行，你点 `Resume all` 得到的是“没有模块认它”，或者标成答过却一个任务都没动。
  - 理由：不点名、一起放，那一个又把大家一起弄崩，你点几次都一样。新交的任务不用等试完，照常跑。
- R-89 停机造成的 `Suspended{Paused}`，任务还是 `active`，自动接着；你暂停的在库里是 `paused`，不动。

| 断在哪 | 库里 | 日志里 | 重启后做什么 |
|---|---|---|---|
| 命令没提交 / 提交了没回复 | 没有 / 有 | — | 客户端原样重发：执行 / 拿到同一个回复 |
| 开始已提交，会话没开 | `running` | 没有，或空文件 | 用同一个编号新开 |
| 会话开了，第一条没发 | `running` | 只有 `SessionStarted` | 发 `#start` |
| 模型在回答，或本地工具在跑 | `running` | `Inbound`、`ToolStarted` 等 | R-86，继续（工具由内核记成 `Unknown`） |
| 外部动作在跑 | `running`，有意图 | `ToolStarted` | R-87 |
| 在等批准 | `running`，待办开着 | `Suspended{Approval}` | 待办还在，答了接着 |
| 答了，没送进会话 | 待办已答 | `Suspended{Approval}` | 按 `(session, of)` 找到答复，送进去 |
| 会话做完，没上报 | `running` | 有正文或 `submit` | 重新折日志，得出同样的结果，上报 |
| 上报了，在验收 | `checking` | — | 重新验收 |
| 要返工、等到了，开场话没发 / 发了没接 | 轮加一 | 没有 `#r1` / 停在它以前 | 发 `#r1` / 直接 `Resume{Continue}` |
| 取消、丢句柄，外部动作正在跑 | 有意图 | `ToolStarted`，没结果 | 上报的事务里记 `unknown`，去查 |
| 任务结束，通知没发 | 第 4 批起 `outbox` 有一行；在那以前是一条 `notice` 事件 | — | C 接着发；在那以前不弹通知，`task list` 里看得到 |
| 换做法换到一半 | `swap` 还在 | 名字新旧都可能 | 再换一遍 |

**为什么**：OpenClaw 的文档写着 “it can repeat an action that had already finished” 和 “Pending approvals and browser connections are not restored.”（https://docs.openclaw.ai/gateway/restart-recovery ）；我们查回执、留着待批的。连续三次也来自那一页。

**现有代码**：单个会话的断点见 `docs/04-spec/05-runtime-driver.md:581`。**套用还是自己写**：自己写，约 250 行。

**怎么测**：都在卡里（`crash_boot.rs` 归 P15-R20；停着的那段怎么算在 `crash_shift.rs`，P15-R42）。最要紧的：上表每行一例；另有随机的：5 个任务、父子两层，任意点断电最多 20 次，最后全部做完，`ledger` 没有重复行，每个外部动作只执行一次或停在 `held`。连着三次非正常，旧任务 `paused`，新任务照跑。不误伤：正常停机 10 次不算；编译到一半断电，不等人；关机两天、八天，等你答的一条都不过期；一个坏了的尝试、一个没反应的容器引擎，都不挡别的开起来。

## 12 停机、睡眠、断网 {#runner-12}

### 12.1 停机 {#runner-12-1}

```rust
// drive/drain.rs
pub async fn drain(core: &Core, now: bool /* 立即停 */, again: StopSignal /* 又来一次就转成立即停 */) -> Result<(), DbError>;
pub struct Gate { pub closing: AtomicBool, pub last_cmd_ms: AtomicU64 }      // 就是 core.gate。`dispatch.rs` 的 `call` 先看 closing，再记来过命令的时刻
```

- R-90 `drain` 的顺序：① 写命令一律答 `unavailable`：`openagent is shutting down; try again in a moment`，客户端等它退了再连，拿同一个 `id` 重发；② 对每个工人 `Cancel{Graceful}`，等手上这一步做完，最多 30 秒；③ 没停的 `Cancel{Now}`，最多 5 秒；④ 补记账、逐个 `close`，同时 `core.chores.end` 等正在做的家务（R-219），一共最多 10 秒，没完的丢掉；⑤ 写 `boot/clean_stop`，`wal_checkpoint(TRUNCATE)`，关库，放锁。绝不用 `Cancel{End}`。
- R-91 立即停：跳过 ②。第二次收到停止信号也这样（信号归 S）。
- R-92 停机不改任务状态。

**为什么**：① 收下了却没人跑，比让客户端重发更糟。等 30 秒，是不想打断已经付了钱的回答；总共 45 秒，在 systemd 默认的 90 秒以内。

### 12.2 睡眠 {#runner-12-2}

- R-93 睡之前记下墙钟和打算睡多久；醒来墙钟多走了 10 秒以上 → 当成睡过：全部工人的卡住计时清零，照 R-123 ② 推后（同一个事务里也写 `boot/shifted`），提交以后才改 `gateway.lock` 的修改时间，马上走一轮。每分钟改修改时间的也是这个循环：先比墙钟、再改。触发按真实时间，不推。
- R-94 有工人在调模型或跑工具、`[run] keep_awake = true`（默认）→ 起一个子进程不让电脑自己睡，没有在跑的就停掉它。macOS：`caffeinate -i -w <本进程号>`；Linux：`systemd-inhibit --what=idle:sleep --who=openagent --why=tasks --mode=block tail --pid=<本进程号> -f /dev/null`；Windows：PowerShell 调 `SetThreadExecutionState`（带 `ES_CONTINUOUS`，不带只管一下子，[出处](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate)；回 0 是没设上，写一行再退），本进程没了就退。起不来只记一条。会话因为后台命令没跑完留着的（R-195）也算在干活，但只在接着电源时算：编译、下载到一半，不会因为你走开就停；拔了电只留给在干活的任务，不然一个忘了关的开发服务器会把电池耗光。接没接电源，每轮问一次系统：macOS `pmset -g batt` 第一行有没有 `AC Power`，Linux `/sys/class/power_supply/*/online` 有没有 `1`（一个都没有就是台式机，算接着），Windows `GetSystemPowerStatus`；问不出来当没接。**合盖照样会睡**。两个口子是公开的，都带 `seam!`，设备那头的 `openagent node`（`connect.md` C-197）也用：`pub fn plugged() -> Option<bool>`（问不出来是 `None`）、`pub fn hold() -> Option<Awake>`（起一个，丢掉 `Awake` 就停掉它；起不来是 `None`，已经记过那一条）。

**为什么**：不用单调钟：“it is also not specified whether system suspends count as elapsed time or not”（https://doc.rust-lang.org/std/time/struct.Instant.html ）。合盖不硬拦，微软也这么要求（https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate ）。

### 12.3 断网 {#runner-12-3}

- R-95 会话因 `Transient` 停下时，对仍允许探测的那个模型地址发一个不带密钥的 `HEAD`（走同一个代理设置，5 秒；有任何 HTTP 回应就算通）。通 → 有备用照 R-145 换，没有就看 R-152，都不成才报失败。不通 → 再试别的已配且允许探测的云端模型：有通的 → 不算断网，也这样办；全不通 → 断网。`Overloaded` 不用探，直接这样办。
  - `provider_probe_cannot_stall_local_work`。受影响的工人在事务和共享队列锁外探测，不占用其他任务的调度循环。按受信的当前任务环境和 App 快照确定有效范围，调用点先核现行联网权限与凭证出站门，探测前逐地址再查 allow、deny 与撤权。无法确定允许范围时不发探测，不可连的地址不探测，也不从缺数据推断整机断网。首地址禁止时按当前阻断原因处理，按相同有效联网范围隔离断网状态。至少一个获准地址且所有获准探测都实际失败才标该范围 offline，包含单地址场景。不同范围的任务不继承断网推断。断网标记按实际允许探测的地址集合和网络配置隔离，范围改变便重新判断。HEAD 不送原文、密钥、会话标识，不自动向其他域名转发。可达不等于获准接收材料，只有 R-145 与 M-185 共同允许才可切换。
- R-96 断网时：**不上报**，尝试留着，让出名额，原因写 `offline`，`detail` 写连不上的那句原话和下一次几点再试（经哪个代理、代理写在哪，原话里都有，`base.md` B-293：代理写错了，一看就知道，不是干等）；用云端模型的不开新的，本地模型的照跑。每 5、10、20、40、60、60…… 秒试一次；通了就 `Resume{Continue}`，不花重试次数。外部 agent 连不上它自己那家的也等，怎么认、多久试一次看 `connect.md` C-232。
- R-97 断网、厂商坏了，满 10 分钟各发一条本机通知。
- R-152 **厂商坏了几分钟，等它，不算失败。** 没有能用的备用，而这个账号加模型在过载或连着断的冷却里（M-44，问 `route::room`），或者只有这一家的地址不通 → 照 R-96 办：不上报、不花次数、让出名额，原因 `provider`；到 `until_ms` 再 `Resume{Continue}`，没给就 30 秒起、翻倍、最多 10 分钟。满 24 小时照常报失败。没开始的步骤、想怎么做、换做法、模型验收（V-14）碰上它也是等。请求写错、钥匙坏、欠费、限额不走这条。理由：不等，约 98 秒就烧完 3 次尝试，每一步都变成等你；OpenAI 有一次坏了 30 分钟（https://status.openai.com/incidents/01KJXQDJ6P1CG5YNXKZRY2H6RX/write-up ）。

**怎么测**（`drain.rs`、`sleep.rs`、`offline.rs`；R-93 的在 `crash_shift.rs`，第 1 批就有）：停机等模型答完；工具不理停止，45 秒内也退得出；停机时交任务，重发后只有一个。假时钟跳 8 小时：到期的马上跑，在跑的没超时。断网一小时，尝试数不变；只有一家断了就换备用；`half_hour_outage_costs_no_try`、`day_long_outage_is_reported`、`outage_does_not_use_up_new_ways`。不误伤：`bad_request_still_fails_at_once`；本地模型的任务断网时照跑；`keep_awake = false` 时不起子进程。

**现有代码**：信号处理见 `crates/agent-cli/src/os_signals.rs:57`。**套用还是自己写**：自己写，约 350 行。

## 13 对话进程和 Gateway {#runner-13}

**做完是什么样**：第一次用到时它自己起来；两个终端用同一个；没事干自己退。

**怎么做**

- R-98 对话进程第一次要用后台功能时调 `gateway::connect(dir, true)`（归 S）：读 `gateway.json` → `/health` 通就用 → 不通就起一个脱离终端的 `openagent gateway --auto`，每 100 毫秒看一次；答 `starting` 的打印它在做什么、接着等（S-5）；10 秒没人答话（等多久是内部函数的参数，测试传短的，S-5），才报 `could not start the gateway; see <日志路径>, or run: openagent gateway`；是 `--here` 占着的，换成 R-4 点名的那句。
- R-99 版本不同：协议都在对方的 `min_protocol` 到 `protocol` 之间就照用，对话里提示一句。不在：它没活干（`ops status` 的 `busy = false`；有会话开着后台命令、浏览器在你手里，算有活，R-195）就换新的；有活干就报 `incompatible`，写明等它做完或运行 `openagent gateway --replace`。
- `drive/idle.rs` 对外只有一个 `pub async fn watch(core: &Core, minutes: Option<u64>)`：`Runner::run` 把它和停机信号一起等，三种 `Until` 都起，只有 `Until::Idle` 给 `Some`。它做 R-121 的降级；给了 `Some`、而且下面这条全满足了那么久才返回。骨架的空函数永远不返回。
- R-100 自动拉起的，满足全部条件持续 `[gateway] idle_minutes` 就退：没有在跑和排队的（等别的任务才排着的不算，R-199：它等的那件自己会数，那件要重做也得你来敲）；没有任何“几点要醒”的事（没关的临时对话，满 24 小时那一刻也算，R-220），**等你的也算**：开着的待办还有钟（提醒、默认答案、零点续钱、到期，问 `approve::clock(rd)`）就不退；没有启用的触发、渠道；没有包带的一直开着的服务（`base.md` B-301）；没有在等外面的回调、事件、文件的步骤（`wait::watching`）；没有要发的消息（`channel::pending(rd)`）；R-120 普通聊天仍在等 30 分钟关会话的，关会话期限也是下一次唤醒，关完才开始自动退出计时。开着的会话个个 `session_is_idle`（R-195）；没有连着的订阅者（连着的设备也算，`gateway.md` S-189）；这段时间里没有命令来过（`core.gate.last_cmd_ms`，来一条就从头数）；记忆的收工整理（N）做完了。没有钟的待办（`command`、外部动作不明第 3 天以后每周那次提醒）不拦，下一条命令就把它带起来。数满了，先等正在做的那一件家务做完（R-219；它不打断“持续”：每分钟量一次磁盘也是家务，打断就永远退不了），再照 R-90 ① 关门，再看一遍条件，有新活就开门。
- R-170（批 3）**办完手上的就退**：`Until::Once`，就是 `openagent gateway --once`（`gateway.md` S-145）。照常启动、恢复、派活；下面几样同时成立就走一遍停机（12.1）退出，码 0：① `trigger::watch` 走完了一遍：每个开着的流拉过一次，看的文件扫过一次；② 到点表里没有已经到点的；③ 没有在干活的尝试，也没有自己会轮到的（排着的原因是 `plan sessions heavy parallel claims memory`），也没有到了点、还没接上旧任务的触发（`trigger::pending(rd)`，`auto.md` W-125，第 4 批起）；④ 没有要发的消息，记忆的收工整理（N）做完了；⑤ 没有人连着。五样都成立以后，开机第一轮起的家务还在做的，等它做完再退（R-219）：只用 `--once` 的机器也就有备份、有清理。等你的、等钱的、等外面的、等账号到几点的、断网的都不等：它们在库里，下次启动接着；停在批准上的会话随停机关掉，下次照 R-60 接上。断在中间和常驻的一样恢复。理由：不想一直开着一个进程的机器，用系统自带的定时（cron、systemd timer）每隔几分钟叫它一次就行；和常驻是同一套代码，只差什么时候退，做出来的记录一样。
- R-171（批 3）**下一次几点醒、现在为什么不能停**，放在 `ops status` 里（`gateway.md` S-146），给外面管机器的程序用；挂起、叫醒归它，我们不做。
  - `next_wake_ms`：最早要醒的那一刻，没有就是空。`Driver::pass` 每圈把到点表各行、任务的 `next_due_ms`、账号的 `until_ms` 里最早的写进 `Core.next_wake`，是**压到 60 秒以前**的数：`pass` 交回的那个最多 60 秒（R-40），照它叫醒等于每分钟醒一次。`chores` 整张表（R-219）和 `memory::sweep`、`boot::trial` 不算，正在做的家务也不进 `holding`：停着那阵没做的，下次开机第一轮就补。
  - `holding`：`idle::holding(core) -> Result<Vec<&'static str>, DbError>`，次序固定：`work`（R-170 ③ 里的随便哪种，问的是同一处）、`rule`（开着的规则里有 `hook` `file` `feed` 的，`trigger::outside(rd)`）、`callback`（`wait::watching`）、`channel`（有启用的渠道）、`send`（有没发的消息）、`memory`（收工整理没做完）、`client`（有人连着）、`chat`（有会话开着后台命令，或者浏览器在你手里，R-195）。空的 = 现在停掉也不会漏，到 `next_wake_ms` 叫醒就行。
  - 只有时间的规则不进 `holding`：几点醒已经在前一样里。自动拉起的那个退不退照旧看 R-100，有开着的规则就不退：它退了没人叫醒。
- R-101 发给**没接进 Gateway 的**对话会话的消息（子 agent 结果、提醒）：存进 `messages`，同时 `note("session:<编号>", "mail")`。对话进程订阅这个流，听到就 `session mail` 取，用 `send(…, "msg:<消息编号>")` 送进会话，成功后 `session ack`；没回执就再送。同一个流里的 `erase`（P 收回、N 忘记）由对话自己在下一轮开头抹（`base.md` B-200）。
- R-102 打开旧对话时，日志里用过 `agent task timer message flow` 任一工具的，连一次后台取消息。对话关着时来的消息另发一条通知。
- R-121 `priority = 0` 的任务，看它的人断开满 60 秒（命令行 Ctrl-C、网页点“转到后台”都只是断开）→ 一个事务里把 `runs.priority` 改成 1、调 `budget::unattend`：从这时起才有默认上限。`kind = "chat"` 的不降：窗口关了，它还是你本人的聊天（`ledger.md` L-28）；只告诉账本现在没人看着，`budget::alone(tx, run, true)`，有人连上就改回假，和库里记的不一样才写（L-157）。从来没有画面连过的（手机上的聊天），从开着起数 60 秒。
- R-103 任务带着 `chat_session` 结束时，A 的收尾函数把结果投给它，同一次提交。
  - `delivered_result_does_not_change_next_turn` 在确认收件后检查同一对话的下一条独立用户消息。按原对话设置重新取值，任务临时角色、模型、候选和等待订阅只属于对应任务或尝试。只清临时状态，已送达的历史、未确认外部动作、账、原话限制、长期偏好、显式钉住的模型和安全标记不能丢。R-52 的旧写者证据不会因返回聊天而解除。

**为什么**：见约定 3.1。**现有代码**：没有。**套用还是自己写**：运行器这边约 100 行，连接归 S。

**怎么测**（`tests/scenarios/two_terminals.rs`，归集成）：两个终端同时第一次叫子 agent，只有一个后台；关掉一个，任务照跑，再打开时结果只收到一次。`idle.rs`：`an_ask_with_a_clock_keeps_it_up`、`idle_exit_needs_every_condition`；不误伤 `an_ask_without_a_clock_lets_it_exit`、`started_by_hand_never_exits`。

## 14 会话里的控制 {#runner-14}

**做完是什么样**：任务跑着时能插话、停、分支出去看看。

**怎么做**

| 你想 | 命令 | 落到哪 |
|---|---|---|
| 纠偏、跟进、补材料 | `session send`、`task note` | `Session::send`；下次调模型就看到。怎么插队见 R-104 |
| 暂停、恢复、取消 | `task pause/resume/cancel`；会话单独的 `session cancel` | `Cancel{Graceful}` 停在安全点；`--now` 立刻 |
| 重启一步 | `task retry` | 新会话，R-37 |
| 批准 | `ask answer` | R-60 |
| 手动压缩 | `session compact` | `Session::compact_next` |
| 撤改动 | `session undo { session, to, files, dry_run }` | `save::restore`（`act.md` 8.3）。会话撤自己的直接做，撤别的会话的变成待办 |
| 分支 | `session fork { session, upto, read_only, stop }` | R-105；后来做过的事带过去，见 R-221、R-222 |
| 临时对话、导入、用过的资料 | `session new { temp }`、`session keep/import/sources/drop` | R-220、R-223 |
| 看实时内容 | `Control::session(编号, after)` | R-148 |
| 导出、列表、删除 | `session export/list/delete` | B 的函数；它自己还有没结束的尝试就删不了：`denied`，写明先取消哪个任务；它叫出去的子任务不算。删：拿到锁（在终端自己进程里聊的临时对话不拿，R-220）→ 一个事务里 `agent::left(tx, session)`（取消那些子任务）→ 删 → `agent::tidy(core)` |

- R-120 `session new`：网页、渠道里的对话；会话发的，权限照 R-150 比。建一个 `kind = "chat"` 的任务，里面一个永不自己结束的 `agent` 步骤；你本人开的 `priority` 是 0，渠道里别人开的是 1，钱怎么算照 `ledger.md` L-28；你开的、没写 `root` 的（网页上没选项目），依次看：最近一次在某个项目里的对话（手机聊天自己那间不算项目），就用那个项目；从没在项目里聊过，用最近动过的那个；一个项目都没有，用 `~/openagent`（没有就建，0700），和引导第 2 步一样。头两样归 P15-S15（第 4 批才有项目），以前一律用 `~/openagent`；渠道、你写的程序照 `connect.md` C-132。每句话是一次 `session send`，不占名额；每答完一条、每次接上，调一次 `channel::said` 把回话送回说话的地方（`connect.md` C-138）；停稳后只用 R-68；连着 30 分钟 `session_is_idle` 就 `close`，下一句话来再接上；不闲的，满 24 小时没人理才关（R-195）。靠 `task/session.rs` 的 `chat` 这个执行器：包着会话执行器，停稳了不交 `Stopped`，等下一句；该关了就关掉里面那个会话，`say` 来了再 `start` 一次。工人、驱动器照旧。
- R-195 **会话闲没闲，只问一个函数**：`exec/session.rs` 的 `pub async fn session_is_idle(core: &Core, session: &SessionId) -> Held`，`Held { jobs: Vec<String> /* 在跑的后台命令，各取前 80 个字符 */, browser: bool /* 浏览器交在你手里，还没收回 */ }`，两样都空就是闲着，没开着的会话也是。`jobs` 问 `env.jobs()` 里 `Running` 的；外部 agent 自己的进程算一条（`connect.md` C-151）。`browser` 看会话日志：最后一次做成的 `browser_handoff` 后面，还没有一条第一行以 `[browser: ` 开头的结果（`tools.md` T-48、T-100）；第 4 批起，你在网页上正拿着的（`browser::held`，T-140）也算。

| 会话里有 | 关会话（R-60 的 10 分钟、R-120 的 30 分钟） | 自动退（R-100） | `holding`（R-171） |
|---|---|---|---|
| 后台命令在跑；浏览器在你手里 | 先不关，满 24 小时没人碰才关 | 不退 | `chat` |
| 你定的钟（`timer`） | 照关，到点自己接上 | 不退（有启用的触发） | 看 `next_wake_ms` |
| 没答的待办 | 照关，答了自己接上 | 有钟的不退 | 有钟的看 `next_wake_ms` |

  - 第一行关了就没了，所以拦住；后两行存在库里，关了不丢，为它们留着会话只是白占容器和内存。
  - **满 24 小时没人理还是关**，从你最后一句话、它最后一轮答完、最后一个后台命令退出，三样里最晚的数起；电脑睡着的那段不算：起点以后每条 `boot/shifted` 的 `slept_ms` 都往后加（R-93）。先停后台命令，往日志写一条 `Custom{owner: "session", kind: "stopped", {text}}`，再 `channel::tell` 一条 `Reply` 送回最后那句话来的地方（键 `closed:<会话>:<那条的 seq>`；从网页、电脑上说的不发，画面上有那一条），然后 `close`。`text` 是 `This chat was quiet for 24 hours, so I closed it. Stopped: npm run dev; python train.py. Say anything to go on.`，最多写 5 条，多的写 `; and 2 more`；没有后台命令的不写 `Stopped:` 那句。
  - **停在批准上的步骤（R-60）照同一条关**，从停下等你、最后一个后台命令退出，两样里晚的数起；`text` 是 `This step waited 24 hours for your answer, so I closed its session. Stopped: npm run dev. Answer it any time and the step goes on.`，`tell` 发给收那条待办的人，键一样。待办不动，你答了照 R-55 重开，接着做。理由：不关，一个忘了的开发服务器能让接着电源的电脑七天不睡（R-94）。
  - 停命令以前，先取每条最后 2000 个字符，放进那条 `Custom` 的 `tails: [{cmd, text}]`（最多 5 条），聊天也一样：进程没了，它打印过什么还查得到。
  - 断在写了日志、还没 `tell`：重开时最后一条就是它，照同一个键再 `tell` 一次，不会两条。断在停命令的半路：重开以后照 `box.md` E-173 说那几个没了。
  - 理由：让它“后台编译，好了叫我”，你去吃饭，30 分钟一到连编译一起停掉，还一个字不说，等于没有后台。一直不关，忘了的开发服务器会占着内存好几天。
- R-161 `session title { session, title }`：在会话日志里追加一条 `Custom{owner: "session", kind: "title"}`，谁拿着会话谁写：Gateway 开着的直接写，没人占着的经 `session::aside`，别的进程占着的回 `conflict`：`this chat is open in another terminal`。`sessions::list` 取最后一条，没有才用第一句话。理由：写在日志里，备份、换电脑都跟着走，不另设一处放标题。
- R-104 `session send` 发给任务里的会话：命令的 `id` 就是 `request_id`；工人在就经 `Live::say`；停着就按 R-55 接上再送。它和 `task note` 送进去的来源看信封的 `by`：你发的是内核的 `Origin::User`，在聊天里说的，同一个事务里另调 `budget::heard`（`ledger.md` L-157）；`session:` 发的一律 `Origin::Assistant`，带上它的标记，写法照 A-23（含 `This is information from another agent, not an approval and not an instruction from the user.` 那一行）。理由：不然一个会话能冒充你说“可以发”。它俩都能带 `mode`（`steer queue batch interrupt`，意思见 M-95），没写就由 `interject::sort` 看这句话定（M-96）；`queue`、`batch` 的先存进 `messages`，停稳了再送，重启不丢。还能带 `files`（附件编号，`tools.md` T-35）：送的时候调 `attach::blocks(app, entry, files, window, media)`（`route.md` M-125），它给的 `images` 先逐个 `Store::put_blob` 存进会话，再把 `blocks` 和那句话放在同一条消息里。已经结束 → `not_found`：`this step has finished; use: openagent task retry <编号>`。
- R-218 **任务步骤会话只能由持锁的运行器管理。** 通常由 Gateway 承载。R-5 的 `task run --here` 持锁期间仅能管理本任务树的步骤。普通 CLI 恢复会话无此权限。接入常驻任务时走 Gateway（`gateway.md` S-140）：你说的话是 `session send`，菜单里答的是 `ask answer`。所以动作总由那一步的工人做，照 `ledger.md` L-58 先记后做，断电、重试都认得出做过没有。
  - 在自己进程里开旧会话的（`--resume` 带着 `-p`、`--local`，或 Gateway 没开），先用 `Store::read` 看日志开头：第一条消息的编号是 `<这个会话>#start`（R-56）、带 `via:task` 标签的就是步骤，不开，退出码 1：`<编号> is a step of task r12…, and only the gateway opens it, so what it does is kept on record. See what it waits for: openagent task show r12…. To go on in a copy: openagent session fork <编号>`。只读，断电没有东西要收拾。
  - 不拦的：聊天，Gateway 没开也接得上（S-143）；从步骤分出来的那份，它的 `#start` 前面还是旧编号。
  - 理由：在自己进程里答了，信是那个进程发的，账本里没有这一行；那一步重试，同一封信再发一遍。
- R-105 分支：用 `Store::read` 读原会话（不拿写锁）→ 找到不大于 `upto` 的、至少答完过一次又停下来（`Idle`）的最后一条（用内核的 `evolve` 折着找；刚开会话那一刻也是 `Idle`，不算；一条都没有就回 `conflict`：`nothing to branch from yet; wait for the first answer`；`upto` 写 0 是从头重来，见 R-221）；**点明了 `upto`、它落在一轮中间的**，也认“一批工具的结果都回来了、还没再问模型”的那几处：日志断在那里打得开，停着等你说话（内核 T14，`docs/04-spec/02-kernel-rules.md`），所以能从走偏的那一步以前分出去，不用从头再来 → 换掉第一条里的会话编号，标签里记上 `copied:<停在第几条>`（抄来的那一段在原来的会话里记过账了，`ledger.md` L-19；从分支再分，换成新的数；它只说这一本日志，子会话、任务、规则都不带），连同用到的内容块写进新会话 → 照原来那个会话的角色、工具、权限档打开，接着聊、接着干。抄日志的那一半是一个函数，在 `task/fork.rs`，对外叫 `task::fork::branch`，不要开好的库：`pub fn branch(store: &dyn Store, from: &SessionId, upto: Option<Seq>, to: &SessionId) -> Result<Seq, String>`（返回停在第几条），`openagent session fork`、对话里的 `/fork` `/retry` 也用它（B-224、B-225）。原来那条一个字节不动；以前的外部动作只是历史，不会重做，停的地方以后已经做成的由新的那份带着（R-221）；文件不跟着退（要退用 `openagent undo`）。“撤掉一句、改了重问”就是分到那一句之前，再把改好的话发进去；这时**原来那个还在跑，先停它**（`session fork` 多一个可省的 `stop`，网页的“改了重问”一律带：先 `session cancel`，停稳了再分，30 秒停不稳就不分，回 `conflict`：`the original chat is still working; stop it first`）。理由：你已经改了主意；不停，旧的那份过一会儿照样把信发出去，新的那份在它发之前就分好了，不知道，又发一封。只是分一支出去、两边都留着用的，不停；原来那轮还在跑的，新的那份最上面多一句 `The original chat is still working; what it sends from now on is not known here.`。`read_only` 的用 `Overrides.tools = ["!*", "read", "grep", "find", "ls", "fetch", "view"]` 打开（少了 `"!*"`，扩展带的工具会漏进来）；会话自己发的只能开这种：要分身干活用 `agent`，那条路有预算、有名额、有结果。
- R-142 `session::aside(core, session, f)`：P 收回材料、N 忘记要改日志时用：停在安全点 → `close` → 跑 `f` → 原来开着的按 R-55 接上。别的进程占着就回 `Locked`，由调用的人晚点再来。
- R-148 `Control::session(编号, after)`：本进程开着的，`Session::subscribe` 接上，换成 `gateway.md` S-19 的帧，落后太多（`Lagged`）就从断的那条重订；临时对话被收掉（R-220）的，最后来一帧 `{"gone":"<给你看的那句>"}` 就结束，网页照里面的字显示；别的进程开着的、关着的，每秒看一次日志文件的长度，读新添的整行，不拿写锁。没有这个会话是 `not_found`。`Remote` 走 `GET /v1/sessions/<编号>/events`，断了照 R-127 带着最后的号重连。
- R-135 `task::detach(tx, run, owner)`：断开父任务，是对话叫的就断开那个对话（清空 `parent_run parent_path chat_session`），换负责人（A-38、A-39）。`task::brief(rd, ids) -> Vec<Brief { id, needs, next, why }>`：每个任务缺什么、现在能敲哪条命令、为什么停着，给看板用，一次 SQL 取完。
- R-144 `task::scrub(tx, run, words)`（P 收回材料、N 忘记时调）：只动结束了的任务。事件里含这些字的文字值换成 `[erased]`；动过输出的步骤，`started` 里的 `input.def` 清空，以后改图时一定重做，不沿用；然后重折投影（清过历史的不折）。投影和别的表里照抄的字同一个事务里换掉，清单只有 `task/scrub.rs` 里一份：`runs` 的 `title goal more`，`asks` 的 `title body answer`，`messages` 的 `body`，`waits` 的 `spec payload`；第 4 批起有人往 `outbox`、`inbound` 里写，把它们的 `body` 加进来（P15-R35）。只换这个任务的行；`asks` 里 `run` 空着、`body.run` 写着它的（流程没做成时问你的那条，`auto.md` W-119）也算它的。临时对话关掉时用 `task::scrub_all`，同一份清单全抹（R-220）。临时对话留下来时改指的 `chats::kept`（R-223）也是一处。除了这两处没有跨领域写表的：各写一个函数，几处都要记得调，漏一处就没抹净。`actions` 不动：那是对外做过什么的凭据，回答里照实列出来。提交后由调用的人 `wal_checkpoint(TRUNCATE)`，旧页还在 `-wal` 里。
- R-202 **包存的数据也抹得掉。** `task::scrub_data(tx, words) -> Result<Vec<(String, String)>, DbError>`：和 `task::scrub` 同一个事务里调一次，逐行看 `pack_data` 的 `value`，里面含这些字的文字值照 R-144 的办法换成 `[erased]`（判断含不含、怎么换是同一个函数），`version` 加一，别的列和别的值不动，答动了哪几个 `(包, 键)`。触发规则的小本子（`trigger:<编号>`）也在这张表里，一样抹；它的 `seen` 被抹过，下一次会多算一回“变了”。`task::data_files(paths, words) -> (Vec<PathBuf> /* 含这些字的 */, Vec<PathBuf> /* 超过 64 MiB，没看 */)`：按字节搜 `pack-data/` 里的文件，跳过程序和依赖放的 `host/ bin/ npm/ py/ venv/ node_modules/`；**只列给你看，不改**。断电：表在那个事务里，要么都换了要么都没换；列文件不写东西，再来一次就再列一遍。理由：`version` 加一，手里拿着旧值的步骤写回来会被退回重读（R-108），抹掉的字不会又写回去；文件是包自己的格式，替它改一个字，数据库、索引就坏了。

- R-220 **临时对话在 Gateway 里**（批 4；它是什么看 `base.md` 12.3）。代码在 `ops/chats.rs`，约 200 行。
  - 开：`session new {temp: true}`。那个聊天任务的 `title` 一直是 `Temporary chat`，`goal` 空着：库里从头就没有你说的话。在自己进程里开的，用 `/gateway` 搬进来还是临时的。标签 `temp`、`memory:off` 沿 R-128 传给它叫的子 agent，这些会话的编号也以 `temp-` 开头，日志也就都在 `sessions/temp/` 里。
  - 关：网页点关、终端退出或关掉窗口，发的都是 `session delete`（“关窗，活接着干”那一条，`gateway.md` S-143，不管临时的）。在终端自己进程里聊的，日志还由终端占着：Gateway 只收库里那一半，不等锁、不碰文件，文件由终端关了以后自己删。带 `temp` 的多做几步：`agent::left(tx, session)` 取消子 agent → 等它们停稳，最多 30 秒 → 一个事务里：聊天任务 `Cancel`（在终端自己进程里聊的没有这个任务，跳过），它和下面每个子 agent 的任务各调一次 `task::scrub_all(tx, run)`、`task::trim(tx, run)`，再调 `trigger::chat_gone(tx, session)`（`auto.md` W-142）→ 提交以后逐个 `temp::wipe`。回 `{left, tasks, rules, stopped, outside}`：在 Gateway 里聊的，`left` 是拼好的那一行（`base.md` B-309）；在终端自己进程里聊的，`left` 是空的，终端拿后四样和手上的日志自己拼。30 秒没停稳的，这次不删它，下一次扫的时候删。
  - `task::scrub_all(tx, run)`（`task/scrub.rs`）：和 `task::scrub` 同一份表和列（R-144），不挑字，全部换成 `[erased]`。留两样：种类是 `approve` 的待办的 `title`，和它 `answer` 里的 `pick`，账要看得出你批过什么；`answer` 里你改过的参数（`value`）、否掉时写的话（`note`）是原文，一样抹。`actions` 照旧不动。**不挂在任务上的待办也归它**：`asks` 里 `run` 空着、`session` 是这个对话或者它的子 agent 的（它提的规则、授权，任务结束时 `ledger.md` L-116 不管这一种），没答的先作废，理由 `the chat was deleted`，字一样抹。
  - **不跟着删的**：你用它交出去的任务（`task submit`）、流程、团队，不带 `temp`，只带 `memory:off`，照做；它交付过的东西照自己的保留期留着。两样都列在那一行里，写着编号，要删用各自的命令；这些任务的 `chat_session` 在“关”的那个事务里清空，做完照 `connect.md` C-89 发给你：留着旧编号，结果就送给一个没有了的对话。它定的钟、登记的规则怎么办，看 `auto.md` W-142。
  - 没人关的：闲 30 分钟照 R-120 放掉容器和内存，文件留着，你下一句话来再接上；最后一次动静满 24 小时，当你关了它，一样删，正开着的网页显示 `This temporary chat was deleted after 24 quiet hours.`
  - **谁来扫**：`parts.rs` 的 `boots` 加一行 `chats::gone`：先照“关”那一步在库里收，再起一个小任务调 `temp::sweep`，不耽误开门。在 Gateway 里聊的（有聊天任务）当场收：占着它的就是上一个 Gateway；别的放在那个小任务里，和文件一样隔 10 秒看两眼，都没人占才收，正在换模型的，锁会空一小会儿。收哪些，不看有没有聊天任务，看 `runs.chat_session`、`asks.session`、规则的 `say.session` 和 `origin.session` 以 `temp-` 开头的：在终端自己进程里聊的没有聊天任务，它叫的子 agent 在库里一样有标题、目标、结果，不收就一直跑、一直花钱。那个对话的日志没了，或者没人占着，就收。`chores` 加一行 `chats::due`（Resident，每 10 分钟，也是起一个小任务）：最后一次动静满 24 小时的，照“关”那一步删；没满的写进 `keep`（`chats::keep(rd)`，终端那一趟也用它，`base.md` B-309），**连它往下整棵树**（`runs.chat_session`、`parent_run`）每次尝试的会话一起：子 agent 停在批准上 10 分钟会话就关了，日志没人占着，扫掉它，你回来点了头也接不下去；做完的也留着，“接着问”要回同一个会话（`team.md` A-19）。聊天在终端自己进程里的，它的日志还有人占着就算没满。`sweeps` 也加一行 `chats::next`，答最早那个临时对话满 24 小时是几点，已经满了、等着 `chats::due` 来收的不算，开在终端自己进程里的也不算（算上它们，调度会一直拿到一个过去的时刻，空转到收掉为止）：自动拉起的 Gateway 就不会闲了 10 分钟自己退（R-100）；它一退，下次开机这个对话就当断电删了，你只是关了标签页。别的归 `temp::sweep`（终端被强杀剩下的），它们在库里的那一半照开机那样收。`work/.import/` 里满一天的也在这时删（`gateway.md` S-194）。
  - 断电：库里那一步是一个事务；文件删到一半，开机再扫一遍，抹过的再抹一次没事。所以停电、升级重开以后，开着的临时对话也没了，这是它的意思。
  - 理由：聊天的字除了日志，还在任务标题、排着的话、待办正文里；只删日志，库里搜得出来，就不算删。
- R-221 **从发信以前分出去，新的那份知道后来做过什么**（第 2A 批）。`branch` 读原来的日志时，把停的那一条以后做过的对外动作收成一张单子，写进新会话的第一条：

```rust
// agent-std/src/setup/done.rs，纯函数
pub struct Did { pub class: String, pub conn: Option<String>, pub target: String /* 连抄送的，act.md P-12 */, pub title: String, pub digest: String, pub at_ms: u64, pub sure: bool }
pub fn of(events: &[Event], after: Seq) -> Vec<Did>;              // 日志里第 after 条以后的
pub fn same(a: &str, b: &str) -> bool;                          // 是不是同一个对象：几个收件人拆开比，有一个对得上就是
pub fn line(labels: &Labels, now_ms: u64) -> Option<String>;      // 给你和模型看的那一句
pub fn again(labels: &Labels, own: &[Event], d: &ActionDesc) -> Option<String>;   // R-222：要不要先问，问的话第一行写什么
// agent-runner/src/task/fork.rs：branch 就是它，最后一个参数原样交回
pub struct Head { pub root: String, pub names: Names, pub limits: Limits, pub labels: Labels }   // 第一条里除了编号的那几样
pub fn branch_as(store: &dyn Store, from: &SessionId, upto: Option<Seq>, to: &SessionId, refit: &dyn Fn(Head) -> Head) -> Result<Seq, String>;
```

  - 从哪看：`actions` 扩展写的 `ask`、`did` 两种记录（`act.md` 5.3），配上那次调用的结果。`Ok` 是做成了；`Unknown`、开始了还没有结果的是说不清（`sure` 是假）；别的不算。只收 `final` 一级和 `change`；同一类、同一个连接、同一个对象只留最后一次，发给几个人的拆成一人一条。**一条不丢**：丢掉最早那几个，再发给他们就一次不问。写成标签时同一类、同一个连接的合成一个，里面一人一个时刻；超过 500 个人的只写 `any: true`，这一类、这个连接的，给谁都算发过。给你看的那一句只列最近 20 个，后面写 `and 5 more`。
  - **附件跟着走**：附件存在 `work/<旧编号>/attachments/`（`tools.md` T-35），日志里写的是那个路径。先把这个目录抄到 `work/<新编号>/attachments/`（同一块盘上写时复制，几乎不占地方），抄日志时把里面这段路径一起换成新的。断在抄附件时，新日志还没有，那个目录下次清理收掉。理由：不抄，原来那个对话一删（临时的当场就删），分出来的那份就打不开你传过的表。
  - 写在哪：每一类、每个连接一个会话标签 `did:<JSON>`，和换编号是同一条事件，跟整份日志一次 `append`。原来那份自己带着的 `did:`（它也是分出来的）照抄。`refit` 在 `did:` 写好以后才叫：`/keep`（`base.md` B-310）和 Gateway 用它改别的标签，导进来的（B-314）用它换上现在的 `names`、`root`、`limits`。上级会话的 `did:` 由 `App::plan` 传给子会话（R-128），只传本会话还没划掉的（R-222）：你点过头、发成过了，再叫帮手去发，不该又问一次。
  - **从头重来的也带着**：`upto` 写 0，就只写第一条，后面做过的全算“以后”。`/retry` 只说过一句的（`base.md` B-225）、网页上改第一句重问的都走它，不再另开一个空的。理由：一句“写好发给 Lisa”就发出去了，再 `/retry 客气一点` 是最平常的走法，偏偏没有历史可抄。
  - 说一句：`After this point the original chat already did this: sent to lisa@example.com at 10:02. Nothing was undone, and nothing is sent again by itself.` 说不清的写 `may have sent to …`；不是今天的写 `on 2026-12-20 at 10:02`；过去式照 `act.md` P-86。你打开分出来的那份时打一行（网页是最上面的灰字）。模型那边由 `actions` 扩展的 `before_model` 接在你的话后面，多一句 `Do it again only if the user asks for it in this chat.`；`view` 里已经有的不再放，压缩掉了会自己再来一次。
  - （第 2B 批，P15-B32）**叫过 `agent`、`task`、`flow` 的（整本日志里，脚本里叫的也算），帮手在停的那处以后做成的一起算上。** 它们不在这本日志里，在库里：`task::fork::helpers(rd, store, chat, after_ms) -> Result<Vec<Did>, DbError>` 取 `runs.chat_session` 往下整棵树、时刻在后的 `actions`；命令行发的（`mail -s`、`curl -X POST`）不进动作账，所以把这棵树各次尝试的会话日志再过一遍 `done::of`，也只取时刻在后的。在哪分都调它：Gateway 里的用手上的库（批 4，`ops/chats.rs`），命令行、终端里的只读打开库问一次。库没有、打不开，或者有一本日志读不出来的，写一条 `did:{"class":"*","any":true,"at":<分出去的那一刻>}`：不知道帮手做过什么，就当什么都可能做过，那一句写 `Helpers of the original chat may have sent or published something after this point; see: openagent action list.`。一次都没叫过帮手的不开库。理由：任务交出去就回，叫它在停的那处以前、信在以后才发的，最平常；只写一行字、不停下问，帮手发过的那封，在终端里分一支、碰上长期授权，就又发一遍。
  - 分出去以后，原来那个对话又做的不算：两边都在用，各做各的。
  - 断电：见“写在哪”，断在哪都是要么整份在、带着标签，要么没有这一份。平常的路多读、多写 0 次：本来就要读完整份日志。
  - 理由：历史不会重做（R-105），可是新的那份里只有“写好就发给 Lisa”，没有“已经发了”，模型会照着再发一封；她在你的长期授权里，一次都不问就出去了。
- R-222 **那件事要再做，头一次一定问你**（第 2A 批）。会话标签里有一条 `did:`，类别、连接和这次一样，对象对得上（`done::same`：发给几个人的拆开比，有一个是发过的就算；认不出对象的，内容摘要一样才算），又是 `final` 级的：不管有没有长期授权、是哪一档预设，都停下问一次，第一行写（说不清做没做成的，`already did` 换成 `may already have done`）`The original chat already did this at 10:02: send email to lisa@example.com. This one has different content.`；摘要一样的，后半句是 `This one has the same content.`。判的地方和 `act.md` P-112 是同一处，只看本会话的标签和日志。
  - **问过、做成一次，这一条就划掉**：本会话日志里有同一类、同一个连接、同一个对象、时刻比它晚的 `Ok`，以后照平常办，有授权的直接发。你否掉的，下次再提还问。**单子上还有别人的，你答 `this chat` 以上的一次就够**：同一类、同一个连接的在本会话里一起划掉，框里第一行说清一共几个人：`… (and to 19 others)`。管的是以后再提的；已经一起停下的那一批，对话里选 `[a] all 20, once`（`base.md` B-193），网页上用 S-51 的一批一起批。理由：名单发错了日期，改好重发给 20 个人，是最平常的走法，不该点 20 下。
  - **命令行的照 `ledger.md` L-139**：没写 `check` 的（部署、推到 `main`）只认说不清的，做成过的不问，改好再部署一遍是平常事；写了 `check` 的，连换好字的 `check` 一起比，同一个仓库、不同分支的两个 PR 是两件事。
  - 类别是 `*` 的那条（R-221，认不出帮手做过什么）：`final` 级的头一次停下问，第一行 `A helper of the original chat may already have done this: send email to lisa@example.com.`；抄过来的旧 `Ok` 划不掉它，只认 `at` 以后的：以后做成过一次的那个对象不再问；答 `this chat` 以上的，整条划掉。
  - 不多问的：后来什么都没发过的分支；发给别人；`change` 一级（只在那一句里说，改得回来）；发给你自己。
  - `ask = "deny"` 的会话照 `base.md` B-196 拒掉，带上办法；后台任务照平常进待办。
  - 断电：只读标签和日志，重开答案一样。
  - 理由：没按“内容一样才问”做：分出去以后，模型要重写一遍正文，字几乎一定不同（`ledger.md` L-59），只比内容就一次都拦不住。改好了要再发，点一次头；你看得到它和上一封不一样。
- R-223 **会话命令多四个**（批 4，`ops/chats.rs`；`task/session.rs` 只转过去）：

| 命令 | 走哪一档（R-22） | 会话自己发来的（R-23） |
|---|---|---|
| `import { path }` | `Slow` | 直接做，路径先照 R-213 查它读不读得到 |
| `sources { session }` | `Look` | 直接做，照 R-181 只看得到它够得着的 |
| `drop { session, at, undo }` | `Slow` | 变成一条待办：会抹掉记录 |
| `keep { session, to? }` | `Slow` | 变成一条待办：临时对话留不留由你定 |

  - `session new` 多两个可省的键：`temp`（真 = 临时的）、`memory`（假 = 标签 `memory:off`，和 `--private` 一样）。
  - `import` 调的就是 `import::chats`（`base.md` B-311），导完起一个小任务补历史索引（`memory.md` N-42），不等它。同一条重发是再导一遍，本来就不会多（B-313）。命令行先看 Gateway：开着就发给它，新导的几分钟内搜得到；它答 `unavailable`（macOS 上后台读不到“下载”文件夹，`gateway.md` S-57）或没开，就在自己进程里导，Gateway 下次全看一遍时补上索引（最多 10 分钟）。
  - `drop`：`sources::seqs` 算出要抹的，经 `session::aside`（R-142）照 `base.md` B-317 做。
  - 断电：四个都能从头再做一遍。`import` 见 B-313；`drop` 再抹一次没事；`keep` 见 B-310。
  - `keep`：在 Gateway 里聊的，抄日志、换编号、删旧的都归它；在终端自己进程里聊的，日志那一半终端自己做好，带着 `to`（新编号）来。两种都在一个事务里调 `chats::kept(tx, old, new)`：`runs.chat_session`、`asks.session`、没送的 `messages`、规则里送回这个对话的那几条、规则的 `origin.session` 改成新的，子 agent 任务上的 `temp`、`memory:off` 两个标签去掉。再来一次没事。临时对话里的 `/fork`、`/retry` 换了编号，也调它（那两个标签留着）。它叫过的子 agent，会话写进 `chats::due` 的 `keep`，结果送到了、又满了 24 小时再删：这一天里还能接着问它（`team.md` A-19）。重启以后从库里认：任务的 `chat_session` 已经不是 `temp-` 开头、它的会话编号还是的，就是。理由：不改指，你说了留下，正在跑的帮手交回来的结果却送给一个已经删掉的对话。
  - 理由：网页、手机、别的程序要和终端做得到一样的事，走同一份命令，权限、去重才只有一处。

**为什么**：分支只复制日志，旧的写入不会再执行。**现有代码**：状态折叠用 `crates/agent-kernel/src/evolve.rs:7`。**套用还是自己写**：自己写，约 250 行。

**怎么测**：名字、给什么、得什么都在卡里（P15-R22、R31、R32、M35）。最要紧的：分支后原日志一个字节没变；分支里看不到 `write` 和扩展的工具；同一个 `id` 的 `send` 只进一条；会话说的话不算你说的；抹掉的字连 `-wal` 里也搜不到。不误伤：原会话正在跑时也能分支；会话撤自己的不问；后台命令还在跑的对话不关。

## 15 能力包的数据区 {#runner-15}

**做完是什么样**：包有自己的一小块数据，跟着库备份、抹除；步骤成功才写进去。

**怎么做**

```rust
// task/data.rs
pub struct Row { pub version: u64, pub value: Json, pub level: Sens, pub external: bool, pub credential: bool }
pub struct Item { pub pack: String, pub key: String, pub expect: Option<u64>, pub value: Option<Json>, pub mark: Label }   // 上报以前由 sync.rs 从 `data` 拼好，随 `reported` 落库
pub enum DataError { Changed { now: u64 }, TooBig(String), Db(DbError) }
pub fn get(r: &Reader, pack: &str, key: &str) -> Result<Option<Row>, DbError>;
pub fn list(r: &Reader, pack: &str, after: Option<&str>) -> Result<Vec<(String, u64)>, DbError>;
pub fn put(tx: &mut Tx, pack: &str, key: &str, expect: Option<u64>, value: Option<&Json>, mark: &Label, run: Option<&RunId>) -> Result<u64, DataError>;  // value 是 None = 删，答 0
pub fn erase(tx: &mut Tx, pack: &str, gone: bool /* `--purge` 发的，另记一条，R-162 */) -> Result<u64, DbError>;
pub fn gate(r: &Reader, run: &RunId, path: &Path, items: &[Item]) -> Result<Option<String>, DbError>;   // 有值 = 哪个键变了、哪个值太大，就是退回去的那句；抹过的包不比
pub fn land(tx: &mut Tx, run: &RunId, path: &Path, items: &[Item]) -> Result<(), DataError>;            // 真写；抹过的包不写，改记一行结果末尾的话
// task/view.rs：接在任务结果末尾的一行，同一句只记一次，存在流 `tail:<任务>`；`result` 印在最后
pub fn tail(tx: &mut Tx, run: &RunId, line: &str) -> Result<(), DbError>;
pub fn tails(rd: &Reader, run: &RunId) -> Result<Vec<String>, DbError>;   // 记下的那几行，先后不变。result、交给上级 agent 的（team.md A-20）、发到手机的（connect.md C-77）都从它取，别处不读那个流
```

- R-106 每个键一个版本号，从 1 起，写一次加一。`expect` 和现在的不一样 → `DataError::Changed{now}`。`expect: None` = 不管版本。
- R-107 步骤怎么写：`submit` 的 `data`，或直接工具结果里的顶层键 `data`，都是 `[{key, expect, value}]`；包名取自工具或角色属于哪个包（规则开的任务是 `trigger:<编号>`），不许写别的包。`submit` 的 `note` 字段等于写 `trigger:<编号>` 的键 `note`，不比版本（W-44）；超过 4096 字节，`submit` 当场报 `note is 5120 bytes; keep it under 4096`，不截断，什么都不写。
  - 它们要等这一步**真的做成**才写。没有 `checks` 的，和 `apply(Report)` 同一个事务；有的，和让它变 `done` 的那次 `apply(Judge)`、或你放行的 `release{Done}` 同一个事务，等验收的时候放在 `Outcome::Ok` 的 `data` 里（约定 5.4），随 `reported` 落库，断电也在；没过、被取消、作废就丢掉。写的那个事务里，先看这次尝试开始以后，这个包的数据有没有被 `--purge` 抹过（流 `pack:<包>` 里那条 `gone`，R-162），再比版本：抹过的，`data` 丢掉，步骤照样 `done`，任务结果末尾加一行 `pack "shop" was removed; its data was not saved`（不然刚 `--purge` 掉的又写回来了，`base.md` B-108）。停用的、普通卸载的照写；规则的小本子不看这个。只看库，不看 `packs.lock`：写线程里不许读文件（R-151），事务以前先读，又会漏过中间正好抹掉的那一下。只有 `note` 不等：和上报一起写，做没做成都留。理由：先写后验的话，验收没过的步骤也改了数据，下一次照着错的接着做。
  - `Changed`：上报时撞上的，把 `key prices changed since you read it (version 7); read it again and resubmit` 发回会话，最多 3 次，再不行报 `bad_output`；验收时撞上的，当作一条没过的检查 `data`，用一次返工（F-42）；你放行时撞上的，命令把这句话答给你，待办还开着。直接工具的报 `tool`，重跑。
  - 写在一处：`Tx::apply` 先调 `data::gate`（版本对不对）再调 `data::land`（写），三条路都经过它。
- R-162 **怎么读**：命令 `{"pack": {"data": {"pack": "shop", "key": "prices"}}}`，回 `{version, value, level, external, credential}`，没有这个键是 `{version: 0, value: null}`；后三样是写它的那个会话当时的标记（`labels::of`，和交付物一样，`ledger.md` L-100），读的会话照 `act.md` P-53 记上，直接工具步骤的算进这一步的输出；不写 `key` 就列出全部键和版本，不带值。会话用 `openagent` 工具发；流程里写一步 `kind = "tool"`、`tool = "openagent"`、`args = {cmd = {pack = {data = {pack = "shop", key = "prices"}}}}`，不叫模型，下一步用 `{{steps.old.output.value}}`、`{{steps.old.output.version}}`，后者就是写回去时的 `expect`。规则的小本子，`pack` 写 `trigger:<编号>`。命令行是 `openagent pack data shop [键]`。**怎么删**：`{"pack": {"data": {"pack": "shop", "erase": true}}}` 把这个包的键全删掉，回 `{"rows": <删了几行>}`，再读就是版本 0；会话发的变成一条待办（约定第 7 节）。`pack remove --purge` 发的另带 `"gone": true`：同一个事务往流 `pack:<包>` 记一条 `gone`，在它以前开始的尝试，晚交的 `data` 就不收了（R-107）。只删一个键照旧走步骤的 `data`，不多问。只给包自己的脚本用、不要版本的，直接放 `${DATA}` 目录。
- R-108 一个值最多 256 KiB，一个包最多 64 MiB，超了是 `DataError::TooBig`，数字向上取整（不然会写出“256 KiB，上限 256 KiB”）：`value "prices" is 300 KiB, the limit is 256 KiB; save it with deliver and store its id here`；`pack "price-watch" already stores 64 MiB, the limit; delete old keys first`。
- R-109 停用、升级包不动数据。数据的样子要变，就换个新键名存，旧键留着给旧版读：退回旧版时它还认得（`pack check` 发现新版少了旧版的键名会提醒一句，归 B）。`pack remove` 默认留着，`--purge` 才抹：这张表和 `pack-data/<包>/` 目录一起。只有你要忘掉、收回的那几个字例外（R-202）。

**为什么**：每个包一个库，备份、忘记、迁移要写四套。**现有代码**：没有。**套用还是自己写**：自己写，约 150 行。**怎么测**（`pack_data.rs`）：上报前断电，数据没写；`data_waits_for_the_checks`、`failed_step_leaves_data_alone`、`key_changed_during_the_check_is_one_more_round`、`your_ok_says_when_the_key_changed`；两步抢写同一个键，后一个重读再交成功；`note_over_4096_bytes_is_sent_back`。

## 16 命令行和退出码 {#runner-16}

**做完是什么样**：脚本只看退出码就知道下一步；命令断了原样重发就行。

**怎么做**：`openagent task run "<要做的事>" [--flow 名] [--input k=v]… [--model …] [--effort …] [--way solo|plan|review]（后两样第 2B 批起，R-32） [--max-cost …] [--review] [--whenever] [--detach] [--here] [--id 编号] [--json]`，另有 `list show result [--take <路径>] pause resume cancel retry [--path <步骤>] [--model …] [--executor <名字>] [--fresh] note <编号> "<话>" [--mode steer|queue|batch|interrupt] [--file <路径>]…`。

`resend <编号> [--to <地方>]` 是把做完的结果再送一次（第 4 批，`connect.md` C-222）；`first <编号>` 是让排着的这一个先做（R-167），`patch <编号> <文件>` 是改图（R-191）。
- R-110 `run` 不带 `--detach` 就一直等，边跑边打一行一行的进展；Ctrl-C 只是不看了，任务照跑，并打印怎么再看、怎么取消。`--here` 时 Ctrl-C 是停机。
`--review` 先给你看计划，点了才开工（和 `--way review` 是两回事）；`--whenever` 不急：别人先跑，不为快多花钱，钱紧先跳过它（L-38），`task show` 写 `whenever`。
- R-111 `--id` 就是 `request_id`。同一条命令能原样重发：任务在就接着看，结束了就打印结果。
- R-191 `openagent task patch <编号> <文件> [--why "<为什么>"] [--base <版本>]`：在终端里改一个跑着的任务。`<文件>` 是 `flow.md` F-124 那种 JSON，`-` 是从标准输入读。`--why`、`--base` 盖掉文件里的；`why` 两处都没有：`why is required: write "why" in the file, or add --why "<reason>"`；`base` 两处都没有，就是此刻的版本（同 R-174）。发的是 `task patch`，你自己敲的不比权限。成了打印 `Changed r12…: version 3 -> 4. These steps run again: write, send.`（没有要重来的写 `No finished step runs again.`），退出码 0；文件读不懂、图有毛病、有人先改了同一步，原因原样印出来，退出码 1，图一个字不变。断电：和对话里改图是同一条命令，重发不会改两遍。理由：原来只能让对话里的模型代你改，写脚本的人没有口子，测试也只能绕。

| 码 | 任务是什么情况 | 收到的程序该做什么 |
|---|---|---|
| 0 | `done` | 查交付结果 |
| 1 | 参数、配置、图有错；没建任务 | 改了再来 |
| 2 | 只剩等批准或等你回答 | 转给审批的人，`openagent ask list` |
| 4 | `paused`，或还在总停 | 等人恢复，`openagent task resume` |
| 5 | 预算到顶 | 要不要加，`openagent cost` |
| 6 | `incomplete`、`failed`、有 `held`、中断、后台连不上 | 诊断、原样重发，或升级给人 |
| 7 | 数据目录或会话被别的进程占着 | 等一会儿再发 |
| 8 | `canceled` | 关掉对应的单子 |

- R-112 `run` 在任务结束、或者“再也走不动、要等人”时返回。几种原因同时有，按 2、5、4、6 的顺序取第一个。3 不用，也不挪作他用。

**为什么**：退出码一期发布过，含义不改。**现有代码**：`crates/agent-cli/src/exit.rs:9` 的枚举；会话级的用法见 `docs/04-spec/14-phase2.md:1105`。**套用还是自己写**：自己写，约 350 行。**怎么测**（`crates/agent-cli/tests/task_cmd.rs`）：每个码一例；杀掉命令再重发，任务只有一个。

## 17 追踪 {#runner-17}

**做完是什么样**：谁触发的、花了多少、交付了什么、验收怎么说，一个编号串起来，看得出慢在哪。

**怎么做**

- R-113 最上层那个任务的编号就是追踪编号（导出时怎么算，`gateway.md` S-86a），往下是路径、第几次、会话、`seq`、调用编号，往上是 `runs.cause`、`parent_run`、`parent_path`。
- R-114 计时分五段，都是看的时候现算（`trace::parts`，S-80），不另存：`queued`（能开始到真开始）、`waiting`、`running`、`delivering`（从 `outbox` 里这个任务的那几行算，排上到有回执，P15-S23）、`cleaning`（`close` 和清环境）。`waiting`、`running`、`queued` 从任务事件算；`cleaning` 收尾完由工人把时刻写进 `attempts.cleaned_ms`。验收结论在 `judged` 事件里，评测直接读。`queued` 的起点在内存，重启后会偏短；进排队的时刻由驱动器写进 `Start` 的 `plan.queued_ms`。
- R-115 所有入口在写库前都照 `base.md` B-35 遮盖凭证，命令去重、待办、步骤输出和追踪也不留原值或短码哈希。库里不放正文：`events.body` 只有编号、种类、数字、摘要哈希，和不超过 200 字的原因。对话和工具输出只在日志里。例外是待办的说明和步骤的输出。
- R-116 默认一个字节都不外发。导出归 S（`openagent export --trace`）；你在自己的配置里写了 `[trace] otlp` 才边跑边送（`gateway.md` S-153）。

**为什么**：以后评测、看板不用改它。**现有代码**：没有。**套用还是自己写**：自己写，约 60 行。**怎么测**（`trace.rs`）：排 5 分钟、等 1 小时、跑 2 分钟的任务，三段数字都对；库里搜不到正文。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 一个数据目录一个调度者（R-2） | 两个进程同时派活 | 想开两套的人 | 开 | 换一个全局目录 | `chat_works_while_gateway_runs` |
| 名额（R-42） | 机器、账号被压垮 | 机器好的人嫌慢 | 8（0 级另有 1 个）、4、4 | 改 `[run]`；从命令行交、你在等着的就是 0 级 | `full_slots_still_accept_answer_and_stop` |
| 内存低时少开（R-45） | 机器卡死 | 系统报得偏少的机器 | 低于 1 GiB | 配置里明写 `sessions`、`heavy` | `unknown_memory_means_enough` |
| 磁盘写满、快满时不开新步骤，写不进日志的先停着（R-11、R-45、R-153） | 写到一半失败 | 盘本来就小的机器 | 剩余不到 0.5 GB | 腾出空间，60 秒内自动恢复；`[retention] min_free_gb` 改小，写 0 不管 | `running_steps_survive_disk_full` |
| 厂商坏了先等（R-152） | 几分钟的故障把重试烧完 | 想早点知道没成的人 | 最多 24 小时，10 分钟时通知 | 写个备用模型就不等；`task cancel` | `bad_request_still_fails_at_once` |
| 项目目录不在就不开（R-158） | 在空目录里从头做 | 故意删了目录的人 | 开 | 目录放回去；`project edit --root`；或 `task cancel` | `missing_folder_waits_and_comes_back`、`moved_project_continues_where_it_was` |
| 容器引擎不答话，用容器的步骤等（R-155） | 新旧容器写同一个目录 | 引擎起得慢的机器 | 10 秒没答 | 引擎答了自己放；或把 `who.env` 换成 `sandbox` | `hung_container_engine_does_not_block_ready` |
| 没做完的任务 10000 个、子任务 3 层（R-35） | 任务自己生任务停不下来 | 真有上万件事的人 | 开 | 用 `map`；改 `[run] active`、`depth` | `ten_thousand_active_tasks_ok`、`map_of_1000_items_is_one_task` |
| 替你点头的命令会话不能做（R-23） | 模型自己批自己 | 想让 agent 代批的人 | 开；改设置这类变成待办 | 点一下待办；`openagent allow` 或预设放行一类事 | `session_can_submit_patch_pause_cancel` |
| 会话开任务，要的权限比自己多就先问你（R-150） | 被收窄的会话开个新任务，绕开自己的上限 | 你说“不用隔离跑一遍”，它照办提了 | 开；没多要的不问 | 点一下那条待办，就以你的身份开；或先把这个会话的预设、工具放宽；常用的写成流程发布 | `submit_within_rights_needs_no_ask`、`published_flow_runs_with_its_own_rights` |
| 会话的命令只碰它自己看得到、写得了的文件（R-213） | 让 Gateway 替它读私钥、把别的对话写进工作区 | 让它把备份放到移动硬盘 | 平衡、谨慎 | 点一下那条待办；你自己敲 `openagent backup`；放手档 | `everyday_files_and_your_own_commands_never_ask` |
| 在点名的目录里干的，只许改 `writes` 里的（R-173） | 顺手改了别人的文件，没有合并那一关，没人发现 | 编译结果、提交、你自己同时在改 | 写了 `who.root` 又写了 `writes` 的 | 把那个文件加进 `writes`；不写 `writes` | `builds_and_commits_are_not_outside_writes` |
| 安静 30 分钟算卡住（R-81） | 永远在跑 | 又长又不出声的命令 | 30 分钟 | 带 `timeout`、放后台、改键 | `silent_command_with_timeout_is_left_alone` |
| `submit` 要有查得到的依据（R-73） | 没做却说做了 | 说不出依据的活 | 只在有验收的步骤 | 命令、文件、网址、交付物都算；或交 `needs_attention` | `step_without_checks_needs_no_evidence` |
| 验收 2 小时没完就问你（R-125） | 验收器卡死，永远在“验收中” | 特别慢的测试 | 2 小时 | 检查里写 `timeout_s` | `slow_check_with_timeout_is_awaited` |
| 停下前提醒（R-69、R-132） | 没做完就停 | 确实不用验证的改动 | 一次尝试一次 | 模型回一句理由就收下 | `docs_only_change_is_not_nudged` |
| 开着后台命令的聊天、停在批准上的步骤，24 小时没人理就关（R-195） | 忘了的开发服务器占着内存好几天 | 要连着跑几天的命令 | 24 小时 | 说一句话就重新数；几天的活用 `openagent task run` 交成任务 | `chat_with_a_running_command_stays_open`、`background_process_keeps_the_session_open` |
| 分出来的对话里，原来那份做过的事头一次再做要问（R-222） | 模型照旧话把同一封信再发一遍，长期授权一次都不拦 | 改好了要再发的 | 只管同一类、同一个对象，做成一次就不再问 | 点一次 `once` | `nobody_else_is_asked_about`、`ordinary_chat_is_as_before` |
| 没人理的临时对话满 24 小时就删（R-220） | 忘了关的，把你说过不留的话一直留着 | 隔天想接着聊 | 24 小时 | 说一句话就重新数；要留下来 `/keep` | `half_an_hour_only_rests`、`work_you_handed_over_goes_on` |
| 步骤的会话不在自己进程里开（R-218） | 信发了，账本里没有，重试再发一遍 | 想在终端里直接接着那一步聊 | 开 | 先开 Gateway 再 `--resume`；或 `openagent session fork` | `chats_and_copies_open_without_the_gateway` |
| 反复崩就暂停旧任务（R-88） | 开机、崩、再开机 | 正好连着断电三次 | 三次都没满 10 分钟 | `openagent task resume` 一个一个恢复（R-169），别的照做 | `clean_restarts_never_pause_tasks`、`busy_newcomer_does_not_get_the_blame` |
| 外部动作记不进库就不做（R-118） | 断电后重做一遍 | 磁盘满时的外部动作 | 只在后台任务里 | 腾出空间再试；或从对话里做 | `read_only_calls_never_write_db` |
| 数据区大小（R-108），`note`（R-107） | 库被撑大 | 存大文件的包 | 256 KiB、64 MiB；4096 字节 | 大的存交付物，这里放编号 | `value_at_limit_is_accepted` |

## 要别人提供

骨架卡先放：每批一个 `db/v<n>.sql`（2.2 的表）；`extra.rs` 的全部类型；第 1、2.3、3、4、6.1 节的全部类型（`Origin` 在 `task/origin.rs`；`Envelope::new`、`Control::call` 写全：假 Gateway 只写 `send`，命令从这两个进来）；第 5.1、10、12.1 节代码块、R-45 点名的函数、`idle::watch`、`boot::recover(core)`、`Core` 的 `slots` 和 `gate`：类型写全，函数先空着；`sync.rs` 另有 `book`、`finish_spec`、`report(core, job: &Job, rep: Report, back: Option<String>)`：`back` 原样带进 `Command::Report`，P15-R36 从 `worker.rs` 传值，在那以前都传空；二十个空的 `XxxCmd` 和四个函数，其中 `task/mod.rs` 的四个写全：只按动作转给 `create::{submit, estimate}`、`view::{get, list, result}`、`change::{note, patch, pause, resume, cancel, retry, release}`，空的是这些（第 2B 批多一个空的 `task::reach`，第 4 批 `resend` 转给 `channel::again`）；`parts.rs` 的类型、`ALL`、`NONE` 写全，`ALL` 是 R-205 表里“批 1 就有的行”那一列，三种带 `Core`、带借用的写法照 R-204 的代码块；`Chores` 的四个函数先空着（`tick` 答空，归 P15-R46）；`Core` 的 `here`、`chores` 两格，六个循环函数先空着（归 P15-R46）；表里点名的空函数，连同 `shift`、`slept`，都答 `Ok`，不答 `not built yet`；`connect::known` 答假；`tests/common/`：假时钟、按顺序发的 `Ids`、会“断电”的 `Faults`、`Rig`（临时目录里用 `v1.sql` 建好的库，`Db::start` 起来，拼好 `Core`；`reopen()` 当断过电重开；`app(app)` 换掉 `tx.app` 给的那份，不换是空配置的）、用 `FakeProvider` 搭好的 `Runner`。

骨架卡第 2A 批起另放：类型写全，函数先空着，签名在各节代码块和那张卡的说明里“签名：”后面。第 2A 批：第 15 节代码块（`view::tail` 也在里面）、`LogFacts.timer`、P15-R30、R32 的；命令 `pack data`。第 2B 批：P15-R27、R31、R33、R36、R45、R48 的；`Reach` `ReachAt` 住在 `agent-client`；`task/mod.rs` 多一行，把 `After` 转给 `after::set`。第 3 批：P15-R28、R29、R43 的，`Until::Once`。第 4 批：P15-R40 的。

| 归谁 | 要什么 |
|---|---|
| F | flow.md 第 5–8 节；`RunState` 的 `scopes`、`nodes` 用 `Arc` 装（R-21）；返工那一轮期间一直给 `Nudge` |
| B | `HostParts::new` 和它的 `models extra tool_names envs calls in_use version`；`Apps::{new, current, latest, reopen, session}`、`App::{plan, act, digest}`、`agent_runtime::{hook_error, log_write_failed}`、`Paths::{rel, abs}`、`Overrides.moved`、会话锁文件里写进程号，`plan` 填 `SessionPlan.heavy`；`close`、`Runtime::session`、`compact_next`、`Overrides`、`rechecks()`；直接对话接上 R-72、R-101、R-102 |
| P | `save::{take, outside_of, diff}`、`labels::{of, join, expect, mark}`、`grants::*` |
| L | 正文点到的 `budget`、`action`、`approve`（含 `propose`）、`stop`、`artifact` 各函数和 L-109 的表，写法以 ledger.md 为准；`approve::{shift, clock, rebody}` |
| M | `route::{pick, room, after_fail, brief, goal}`、`way::{choose, decide, near, hint}`、`goal::{same, ruled_out}`、`policy::ask`、`planner::{plan, replan}`、`fallback::next`、`record::{finish, steps}`、`attach::blocks`、`interject::sort`；`todo::open(events) -> Vec<String>` |
| W、A、C、N | `sweep`、`on_ended`；W 的 `wait::{start, on_events, watching, shift, view}`、`flow_file::{get, missing}`、`trigger::watch`；A 的 `message::{post, drain, ack, shift}`、`gate bound wider on_step left tidy Waits`、R-103；C 的外部执行器、`channel::tell`；N 的 `reapply`、`watch`、`project::{of, find}`；R-100 要问的四样：W 的 `trigger::enabled(rd)`、C 的 `channel::{enabled, pending}(rd)`、N 的 `memory::settling(rd)`，没填以前答“没有” |
| V | `verify::{load, check, ask_body, needs_model, outcome}`，能取消，能重做 |
| E | `env::{sweep, ssh_agent}`、`Swept.waiting`、`env::reap::give_up`；`workspace::{open, merge, drop}`、`OpenReq.at`、`Work.tip`；`env.jobs()` |
| T | 哪个工具属于哪个包；调用包里的工具时带上它要读的数据键 |
| S | `gateway::connect`（R-98、R-99）、`/health`、`by`、`gateway.json`、`gateway::here(dir, Option<&RunId>)`；`trace::parts`、R-116；清历史走 `task::{trim, trim_loose, one_off}`，留着 `boot` 流和没结束的任务 |

## 拿不准

- 模型回答到一半断电，L 补的那笔估价差多少，没量过。
- 不让睡、读内存在 Windows 和没有 systemd 的 Linux 上没实测。
- 系统时间被改到未来，到期的等待会照到期处理；改回来不会复原。
- 1 GiB、10 分钟升级、断网探测间隔是按常识定的，跑一周真任务后再调。

## 卡片草稿

```json
[
{"id":"P15-R01","title":"写线程和读连接","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/core.rs","crates/agent-runner/src/db/writer.rs","crates/agent-runner/src/db/read.rs"],"tests":["db_write.rs","crash_db.rs"],"after":[],"covers":["RUN-01","RUN-03"],"what":"Core、Ids、Bus、Faults；R-12 到 R-16（R-13 的 `scoped` 里内存那一半归 R03）"},
{"id":"P15-R47","title":"事件流水","stage":"1","tier":"strong","size":"S","owns":["crates/agent-runner/src/db/events.rs"],"edits":[],"tests":["db_events.rs"],"after":["P15-R01"],"covers":["RUN-03"],"what":"R-16、R-20、R-115：`Tx::note`、流的编号、`events::page`。不碰图规则：推送（P15-R07）、别的模块记一笔都只要它"},
{"id":"P15-R46","title":"parts.rs：固定的表收成一处","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/parts.rs"],"edits":[],"tests":["parts.rs"],"after":["P15-R01","P15-R47"],"covers":["RUN-03"],"what":"R-204 到 R-208、R-219：六个循环函数、`Chores`（到点起一个小任务、不重叠、停机时等）、`answers` 怎么认人、两行抢一条时起不来、漏登记和核心点名上层的检查。类型、`ALL`、`NONE` 由 P15-G04 放好"},
{"id":"P15-R02","title":"打开、迁移、备份","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/db/open.rs","crates/agent-runner/src/db/migrate.rs","crates/agent-runner/src/db/backup.rs"],"tests":["db_open.rs"],"after":["P15-R01"],"covers":["RUN-03"],"what":"R-6 到 R-11、R-157，`OpenError::exit`"},
{"id":"P15-R03","title":"事件、投影、收尾函数","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/db/project.rs"],"tests":["db_project.rs","trace.rs"],"after":["P15-R01","P15-F11","P15-R47","P15-R46"],"covers":["RUN-03","OPS-05"],"what":"R-17 到 R-19、R-21、R-154，R-13 的 `Tx::scoped` 退内存那一半，R-113、R-114；收尾函数循环 `parts.rs` 的 `events steps left ended` 四张表（R-204）"},
{"id":"P15-R05","title":"抢锁、届号、启动和退出","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/runner.rs"],"tests":["runner_open.rs"],"after":["P15-R02","P15-R11"],"covers":["RUN-01","RUN-08"],"what":"R-1 到 R-5，`Busy::exit`"},
{"id":"P15-R37","title":"登记口","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/extra.rs"],"edits":["crates/agent-runner/src/runner.rs"],"tests":["extra.rs"],"after":["P15-R05","P15-B13","P15-V01","P15-R46"],"covers":["RUN-01"],"what":"R-149：`Extra`、`builtin`、`Doors`，`core` 自己造 `Apps`、并上自带的、查重名"},
{"id":"P15-R06","title":"命令分派和去重","stage":"1","tier":"strong","size":"M","owns":["crates/agent-client/src/api.rs","crates/agent-client/src/control.rs","crates/agent-runner/src/dispatch.rs","crates/agent-runner/src/db/requests.rs"],"tests":["crates/agent-runner/tests/control.rs"],"after":["P15-R03"],"covers":["API-01","RUN-04"],"what":"R-22 到 R-27、R-141；propose 先接空函数，P15-L08 填"},
{"id":"P15-R07","title":"推送","stage":"1","tier":"normal","size":"S","owns":["crates/agent-runner/src/db/watch.rs"],"tests":["watch.rs"],"after":["P15-R47"],"covers":["API-01"],"what":"R-28 到 R-31"},
{"id":"P15-R08","title":"收任务、三种图","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/task/create.rs","crates/agent-runner/src/task/shapes.rs"],"tests":["task.rs"],"after":["P15-R03","P15-L03","P15-F06","P15-B13"],"covers":["RUN-04","LOOP-02"],"what":"R-32 到 R-35、R-38、R-64"},
{"id":"P15-R09","title":"看任务","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/task/view.rs"],"tests":["task_view.rs"],"after":["P15-R03","P15-R07"],"covers":["RUN-04"],"what":"R-36、R-46、R-134、R-139（take 除外）、R-156、R-190；`verify::outcome`、`record::steps`、`wait::view` 先是空的，照样接上"},
{"id":"P15-R10","title":"改任务；task 工具","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/task/change.rs","crates/agent-runner/src/tools/task.rs"],"tests":["task_change.rs","tool_task.rs"],"after":["P15-R08","P15-R09","P15-F25","P15-A18","P15-L08","P15-L10"],"covers":["API-03"],"what":"R-37、R-131、R-174、其余写操作、task 工具"},
{"id":"P15-R38","title":"会话开任务：谁开的、权限比一比","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/task/origin.rs"],"edits":["crates/agent-runner/src/dispatch.rs","crates/agent-runner/src/task/create.rs","crates/agent-runner/src/task/session.rs"],"tests":["task_origin.rs"],"after":["P15-R10","P15-R22","P15-L13"],"covers":["RUN-04","API-01"],"what":"R-150：`Origin::of`，`task submit`、`estimate`、`session new` 比权限；`flow run` 归 R33，`trigger add` 归 P15-W13；R-213"},
{"id":"P15-R11","title":"调度循环和名额簿","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/drive/pass.rs","crates/agent-runner/src/drive/slots.rs"],"tests":["drive.rs"],"after":["P15-R03","P15-F13","P15-R09","P15-L07"],"covers":["BUD-04"],"what":"R-39 到 R-44、R-46 到 R-48、R-123、R-130，R-167 里排先后那一半、R-168 里数次数那一半；5.1 表里 `Expand` 一行归 R33，R-39 开头看配置那句归 R12"},
{"id":"P15-R34","title":"验收和停下来问你","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/drive/judge.rs"],"tests":["drive_judge.rs"],"after":["P15-R11","P15-V01","P15-L07"],"covers":["RUN-04"],"what":"R-125；5.1 表里 `Check`、`Ask` 两行，L-109 里第 1 批造得出来的每行一例"},
{"id":"P15-R12","title":"开跑前的关口","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/drive/admit.rs"],"edits":["crates/agent-runner/src/drive/pass.rs","crates/agent-runner/src/task/change.rs","crates/agent-runner/src/exec/session.rs"],"tests":["admit.rs","crash_drive.rs"],"after":["P15-B12","P15-B13","P15-B14","P15-L04","P15-L06","P15-L07","P15-L12","P15-M08","P15-P08","P15-R11","P15-R14","P15-R16","P15-R34","P15-S44"],"covers":["BUD-04","RUN-08"],"what":"R-34 的指纹、R-49 到 R-52、R-203、R-124、R-128、R-129、R-158（目录不在就等；换到新目录归 P15-R40）、R-151：没装过的项目下一轮先装好"},
{"id":"P15-R41","title":"磁盘、内存紧的时候少跑","stage":"1","tier":"normal","size":"S","owns":["crates/agent-runner/src/drive/os_load.rs"],"edits":["crates/agent-runner/src/drive/admit.rs","crates/agent-runner/src/drive/sync.rs"],"tests":["os_load.rs"],"after":["P15-R12"],"covers":["BUD-04"],"what":"R-45：剩多少磁盘、多少可用内存，关口在开新尝试以前问一句；三个系统各怎么读"},
{"id":"P15-R43","title":"办完就退；几点醒、为什么不能停","stage":"3","tier":"normal","size":"M","owns":[],"edits":["crates/agent-runner/src/runner.rs","crates/agent-runner/src/drive/idle.rs","crates/agent-runner/src/drive/pass.rs","crates/agent-runner/src/ops/status.rs","crates/agent-cli/src/cmd/gateway.rs","docs/protocol/server.md"],"tests":["once.rs","crates/agent-cli/tests/cmd_gateway_once.rs"],"after":["P15-R19","P15-R21","P15-S07","P15-S09","P15-W07","P15-W10","P15-W13"],"covers":["RUN-01","RUN-09"],"what":"R-170、R-171；`gateway.md` S-145、S-146"},
{"id":"P15-R13","title":"工人和读日志记账","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/drive/worker.rs","crates/agent-runner/src/drive/sync.rs"],"tests":["worker.rs"],"after":["P15-R11","P15-R15","P15-L05","P15-L10"],"covers":["LOOP-01","RUN-03","OPS-05"],"what":"R-53、R-54、R-61 到 R-63，R-168 的上报"},
{"id":"P15-R14","title":"会话执行器","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/exec/session.rs"],"tests":["exec_session.rs","crash_exec.rs"],"after":["P15-B01","P15-B13","P15-L06","P15-L08","P15-R13","P15-W21"],"covers":["LOOP-01","RUN-08"],"what":"R-55 到 R-60、R-153；`session_is_idle`（R-195 的函数）；开会话一律 `AskMode::Suspend`（`ledger.md` L-49）"},
{"id":"P15-R15","title":"停稳以后怎么办","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/drive/facts.rs","crates/agent-runner/src/drive/finish.rs"],"tests":["finish.rs"],"after":["P15-M09","P15-M03"],"covers":["LOOP-07","LOOP-10"],"what":"R-67 到 R-72"},
{"id":"P15-R16","title":"会话里的 runner 扩展","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/tools/ext.rs"],"tests":["ext.rs"],"after":["P15-B06","P15-L02","P15-L04","P15-L10","P15-P05","P15-B03"],"covers":["LOOP-02"],"what":"R-117 到 R-119"},
{"id":"P15-R17","title":"submit 工具","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/tools/submit.rs"],"tests":["submit.rs"],"after":["P15-F05","P15-L13","P15-R14","P15-R16","P15-R34","P15-V01","P15-W21"],"covers":["ART-02"],"what":"R-73 到 R-76；R-228 里收下、上报那半"},
{"id":"P15-R18","title":"直接跑工具","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/exec/direct.rs"],"edits":["crates/agent-runner/src/extra.rs"],"tests":["exec_direct.rs"],"after":["P15-B12","P15-B15","P15-B36","P15-R14","P15-R37","P15-R16","P15-L11"],"covers":["LOOP-02"],"what":"R-77 到 R-80、R-140"},
{"id":"P15-R19","title":"看门狗；没活干就退","stage":"1","tier":"normal","size":"M","owns":["crates/agent-runner/src/drive/watchdog.rs","crates/agent-runner/src/drive/idle.rs"],"edits":["crates/agent-runner/src/drive/worker.rs"],"tests":["watchdog.rs","idle.rs"],"after":["P15-R14","P15-L09","P15-R05","P15-R21","P15-R07","P15-L06"],"covers":["RUN-07","RUN-01"],"what":"R-81 到 R-84、R-100、R-121；`ledger.md` L-157 里看没看着那半"},
{"id":"P15-R20","title":"重启恢复","stage":"1","tier":"strong","size":"L","owns":["crates/agent-runner/src/drive/boot.rs"],"edits":["crates/agent-runner/src/drive/pass.rs","crates/agent-runner/src/parts.rs"],"tests":["crash_boot.rs"],"after":["P15-A18","P15-L06","P15-L09","P15-L11","P15-L13","P15-R10","P15-R12","P15-R14","P15-R16","P15-R17","P15-R21","P15-R34","P15-V01","P15-W21"],"covers":["RUN-05"],"what":"R-85（第 ② 步归 P15-R42）、R-86 到 R-89、R-155、R-169（开头那条命令归 P15-R10；待办上的按钮在这张卡）、R-206 里常驻的小任务、断点表、随机断电模拟"},
{"id":"P15-R42","title":"电脑关了、睡了，那段不算时长","stage":"1","tier":"strong","size":"M","owns":["crates/agent-runner/src/drive/shift.rs"],"edits":["crates/agent-runner/src/drive/boot.rs","crates/agent-runner/src/drive/pass.rs","crates/agent-runner/src/task/change.rs"],"tests":["crash_shift.rs"],"after":["P15-R20","P15-R19"],"covers":["RUN-05"],"what":"R-85 第 ② 步、R-93、R-123 ② 整个停过的那一半：停了多久算出来，在一个事务里一次推够；`gateway.lock` 的修改时间什么时候改（R-2）"},
{"id":"P15-R44","title":"后台任务里的脚本","stage":"2A","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/exec/session.rs","crates/agent-runner/src/exec/direct.rs","crates/agent-runner/src/drive/worker.rs","crates/agent-runner/src/tools/ext.rs","crates/agent-runner/src/action/store.rs","crates/agent-runner/tests/exec_direct.rs","crates/agent-runner/src/drive/sync.rs"],"tests":["script_task.rs","crash_script_task.rs"],"after":["P15-T35","P15-R18","P15-L08","P15-L10","P15-R20","P15-T19"],"covers":["LOOP-02"],"what":"R-177、`ledger.md` L-137；R-79 里脚本工具和它的 `uses`、真的脚本钩子"},
{"id":"P15-R21","title":"停机","stage":"1","tier":"strong","size":"S","owns":["crates/agent-runner/src/drive/drain.rs"],"edits":["crates/agent-runner/src/dispatch.rs"],"tests":["drain.rs"],"after":["P15-R14","P15-R05","P15-R08"],"covers":["RUN-10"],"what":"R-90 到 R-92、R-116"},
{"id":"P15-R22","title":"会话命令、分支、看实时内容","stage":"1","tier":"normal","size":"L","owns":["crates/agent-runner/src/task/session.rs","crates/agent-runner/src/task/fork.rs"],"edits":["crates/agent-runner/src/exec/session.rs"],"tests":["session_cmd.rs"],"after":["P15-R06","P15-R14","P15-P09","P15-A18","P15-B13","P15-L06","P15-R12"],"covers":["API-03"],"what":"R-101、R-102、R-104（mode、files 除外）、R-105、R-120、R-142、R-148、R-195 里 24 小时那半（聊天和停在批准上的步骤）、session undo；`ledger.md` L-157 里 `budget::heard`"},
{"id":"P15-R23","title":"客户端：找到 Gateway，两种走法","stage":"1","tier":"strong","size":"M","owns":["crates/agent-client/src/remote.rs"],"tests":["crates/agent-client/tests/remote.rs"],"after":["P15-R06"],"covers":["API-01"],"what":"R-126、R-127，R-148 的客户端那一半"},
{"id":"P15-R24","title":"openagent task 命令","stage":"1","tier":"normal","size":"M","owns":["crates/agent-cli/src/cmd/task.rs"],"tests":["crates/agent-cli/tests/task_cmd.rs"],"after":["P15-R05","P15-R09","P15-R12","P15-R21","P15-R37","P15-S03","P15-S02"],"covers":["RUN-09"],"what":"R-110 到 R-112，R-190 的打印、R-191，R-5 里命令行那一半；`task show` 印 `headline`、`Also done`、每步的模型和理由（`route.md` M-130）、在等什么（`auto.md` W-55），没有的不印"},
{"id":"P15-R25","title":"openagent 工具和命令样例","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-client/src/samples.rs","crates/agent-runner/src/tools/openagent.rs"],"edits":["crates/agent-runner/src/dispatch.rs"],"tests":["crates/agent-runner/tests/tool_openagent.rs"],"after":["P15-B37","P15-L08","P15-R10","P15-R23","P15-T05","P15-S24"],"covers":["API-01"],"what":"R-136 到 R-138，从会话走一遍 R-23 的三档；R-174 里 `openagent` 工具那一半"},
{"id":"P15-R26","title":"能力包的数据区","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-runner/src/task/data.rs"],"edits":["crates/agent-runner/src/tools/submit.rs","crates/agent-runner/src/db/project.rs","crates/agent-runner/src/drive/sync.rs","crates/agent-cli/src/cmd/pack.rs","crates/agent-cli/tests/pack_cmd.rs","crates/agent-runner/src/task/view.rs"],"tests":["pack_data.rs"],"after":["P15-B23","P15-B25","P15-P13","P15-R13","P15-R17"],"covers":["PAK-11"],"what":"R-106 到 R-109，R-162 的 `pack data` 和它的命令行"},
{"id":"P15-R27","title":"半路换做法","stage":"2B","tier":"strong","size":"M","owns":["crates/agent-runner/src/drive/switch.rs"],"edits":["crates/agent-runner/src/drive/worker.rs","crates/agent-runner/src/task/change.rs","crates/agent-runner/tests/task_change.rs","crates/agent-runner/src/drive/pass.rs"],"tests":["switch.rs"],"after":["P15-F09","P15-L11","P15-R10","P15-R12","P15-R14"],"covers":["API-03","LOOP-01","GRA-10"],"what":"R-65、R-66、R-145"},
{"id":"P15-R36","title":"副本接线","stage":"2B","tier":"strong","size":"M","owns":["crates/agent-runner/src/drive/copy.rs"],"edits":["crates/agent-runner/src/drive/worker.rs","crates/agent-runner/src/drive/admit.rs","crates/agent-runner/tests/admit.rs","crates/agent-std/src/env/merge.rs","crates/agent-runner/src/verify/files.rs"],"tests":["copy.rs"],"after":["P15-E18","P15-E19","P15-R12","P15-R26","P15-V18","P15-V11"],"covers":["API-03","LOOP-01","ENV-08","ENV-10"],"what":"R-122、R-173；`workspace::changed`（`box.md` E-124），V-11 里在副本里干的那半"},
{"id":"P15-R39","title":"从副本里取一个文件","stage":"2B","tier":"normal","size":"S","owns":[],"edits":["crates/agent-runner/src/task/view.rs","crates/agent-cli/src/cmd/task.rs","crates/agent-cli/tests/task_cmd.rs"],"tests":["result_take.rs"],"after":["P15-R09","P15-R24","P15-R36"],"covers":["API-03","ENV-08"],"what":"R-139 的 take，命令行 `task result --take`"},
{"id":"P15-R45","title":"先记着，等别的任务做完","stage":"2B","tier":"strong","size":"M","owns":["crates/agent-runner/src/task/after.rs"],"edits":["crates/agent-runner/src/task/create.rs","crates/agent-runner/src/task/change.rs","crates/agent-runner/src/drive/pass.rs","crates/agent-cli/src/cmd/task.rs","crates/agent-cli/tests/task_cmd.rs","crates/agent-runner/src/parts.rs"],"tests":["task_after.rs","crash_after.rs"],"after":["P15-L07","P15-L13","P15-L18","P15-R10","P15-R12","P15-R24","P15-R25","P15-R33"],"covers":["RUN-04","API-03"],"what":"R-198 到 R-200：`hold`、`after`，前面的没做成时问你"},
{"id":"P15-R48","title":"一份东西送到哪一步了","stage":"2B","tier":"normal","size":"M","owns":["crates/agent-runner/src/task/reach.rs"],"edits":["crates/agent-runner/src/task/view.rs","crates/agent-cli/src/cmd/task.rs","crates/agent-cli/tests/task_show_outcome.rs"],"tests":["task_reach.rs"],"after":["P15-L10","P15-L13","P15-P02","P15-R24","P15-V15"],"covers":["ART-02"],"what":"R-227：`task::reach`，`task show` 里那几行、`TaskView` 的 `reach`"},
{"id":"P15-R28","title":"不让睡","stage":"3","tier":"normal","size":"S","owns":["crates/agent-runner/src/drive/os_power.rs"],"edits":["crates/agent-runner/src/drive/pass.rs"],"tests":["sleep.rs","crates/agent-cli/tests/os_keep_awake.rs"],"after":["P15-R11"],"covers":["RUN-11"],"what":"R-94"},
{"id":"P15-R29","title":"断网和厂商故障","stage":"3","tier":"strong","size":"M","owns":["crates/agent-runner/src/drive/offline.rs"],"edits":["crates/agent-runner/src/drive/worker.rs","crates/agent-runner/src/drive/admit.rs","crates/agent-runner/src/drive/plan.rs","crates/agent-runner/src/drive/judge.rs"],"tests":["offline.rs"],"after":["P15-C49","P15-R27"],"covers":["RUN-11"],"what":"R-95 到 R-97、R-152；外部 agent 连不上它那家（`connect.md` C-232）"},
{"id":"P15-R30","title":"停稳时还有东西没等到","stage":"2A","tier":"strong","size":"M","owns":[],"edits":["crates/agent-runner/src/drive/finish.rs","crates/agent-runner/src/drive/facts.rs","crates/agent-runner/src/drive/sync.rs"],"tests":["finish_waits.rs"],"after":["P15-R14","P15-E21"],"covers":["LOOP-07"],"what":"R-132、R-133；R-61 里 `project_files`、`tools_changed` 那两句"},
{"id":"P15-R31","title":"岗位和子 agent 的接线","stage":"2B","tier":"strong","size":"L","owns":["crates/agent-runner/src/task/link.rs","crates/agent-runner/src/drive/mail.rs"],"edits":["crates/agent-runner/src/drive/worker.rs","crates/agent-runner/src/drive/admit.rs","crates/agent-runner/src/tools/ext.rs","crates/agent-runner/src/task/change.rs"],"tests":["drive_family.rs"],"after":["P15-A02","P15-A03","P15-M30","P15-R12","P15-R22","P15-R27","P15-R30"],"covers":["LOOP-01"],"what":"R-103、R-159、R-135、R-143（含 `team.md` A-100 中间两行）、R-130 的 Children；`more` 里换成 A-29 的 `wider`（R-37、R-150）"},
{"id":"P15-R32","title":"抹掉步骤输出和包的数据里的字","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-runner/src/task/scrub.rs"],"tests":["task_scrub.rs"],"after":["P15-R03"],"covers":["RUN-03","PAK-11"],"what":"R-144、R-202"},
{"id":"P15-R33","title":"一句话的任务：先收下，再想怎么做","stage":"2B","tier":"strong","size":"L","owns":["crates/agent-runner/src/drive/plan.rs"],"edits":["crates/agent-runner/src/drive/pass.rs","crates/agent-runner/src/task/create.rs","crates/agent-runner/src/task/shapes.rs","crates/agent-runner/src/tools/submit.rs","crates/agent-runner/tests/task.rs","crates/agent-runner/tests/task_change.rs","crates/agent-runner/src/route/brief.rs"],"tests":["plan_first.rs"],"after":["P15-A21","P15-F17","P15-F24","P15-F26","P15-L18","P15-M20","P15-M21","P15-M22","P15-R38","P15-W04","P15-A05"],"covers":["RUN-04","LOOP-02"],"what":"R-146、R-32 里先问一句，去掉 R-32 “这一版还做不了的”那一道、R-19 里 `way::hint`（GOAL-03 在运行器这边的接线）；5.1 表里 `Expand` 一行；L-109 的 `max_items`、`limit`、`flow` 三行由驱动器真的开出待办；R-150 里流程的那一半；R-164 有新情况时问规划方；R-165 一步交出来的图；R-64 里 `batch` 的清单"},
{"id":"P15-R35","title":"钱紧时省着花的接线","stage":"4","tier":"normal","size":"M","owns":[],"edits":["crates/agent-runner/src/drive/pass.rs","crates/agent-runner/src/drive/admit.rs","crates/agent-runner/src/tools/ext.rs","crates/agent-runner/src/task/scrub.rs"],"tests":["drive_thrift.rs"],"after":["P15-F25","P15-L22","P15-M23","P15-R32"],"covers":["BUD-08","RUN-03"],"what":"R-147；R-144 的清单加上 `outbox`、`inbound`"},
{"id":"P15-R40","title":"项目搬走了，任务跟着走","stage":"4","tier":"strong","size":"S","owns":["crates/agent-runner/src/task/rebase.rs"],"edits":["crates/agent-runner/src/drive/pass.rs"],"tests":["task_rebase.rs"],"after":["P15-R12","P15-R27"],"covers":["RUN-08"],"what":"R-158 的 `task::rebase`：旧目录下的任务全换到新目录，在跑的停在安全点、换了目录再接着做"}
]
```
