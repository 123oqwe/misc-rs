# 检索：每个 agent 都能找资料

## 0 一句话 {#find-0}

规则编号 `K-数字`，代码引用按 `908cd14`，行数都是估计。

**现在 → 1.5**：第一版只会按字找，合同里写“保证金”、你问“押金”，它说没有；按意思找要自己配网址，默认关着；最该查资料的规划、调查、复核三个角色手里没有检索；资料库要等到第 4 批。1.5 装好就两样一起找，第 2A 批就有。

**做完是什么样**：什么都不用配，换个说法、换种语言也找得到。每个干活的 agent 都能查你已有的资料，不用先问你。答案写着来自哪份文件第几页，原句核得上。没找到，会说搜了哪几处、哪几处没搜。你后来把一个文件夹标成“只留本机”，下一次搜就照新的办。想多接一路资料，写一个小程序或几行配置，不改底座。

**怎么做**：检索只有一套，叫 `find`。资料从哪来是“来源”，一路一个；对模型只露一个只读工具 `lookup`；按意思找靠一个随安装带的本机小模型，不联网、不花钱、不外发。内核、运行时不动，不加新包。

| 来源 | 是什么 | 批 | 怎么接 |
|---|---|---|---|
| `folder:<名>` | 你指的文件夹 | 2A | 我们建索引 |
| `files` | 这个项目里的文档（代码用 `grep`） | 2A | 我们建索引，第一次 `lookup` 才开始读 |
| `conn:<连接>`、`source:<名>` | 连着的服务、你自己写的小程序 | 2B | 现问，不抄回本机；小程序也可以让我们建索引 |
| `memory`、`chats` | 记忆、旧对话 | 4 | 表不动，外面包一层 |
| `web` | 读过的网页 | 4 | 只存指针和切好的词 |

工具和技能不算来源：`find_tool` 借同一套切词、向量、合并，结果不和资料混在一起。

## 条目对照

| 条目 | 哪几节 | 卡 |
|---|---|---|
| FIND-01 | 2、3、4、5、6、7、9 | K01、K03、K04、K05、K06、K07、K09、K10、K12 |
| FIND-02 | 1、8 | K02、K06、K08、K11 |

## 1 一套检索，一路一个来源 {#find-1}

**做完是什么样**：几路资料一次搜，一路坏了别的照给；加一路和自带的走同一个门。

**怎么做**

### 1.1 放哪 {#find-1-1}

- K-1 切词、切段、算向量、合并、过滤、回执，全仓库各只有一份：
  - `agent-std/src/find/`（纯函数，不认识任务和库）：`terms.rs` 切词（规矩在 `memory.md` N-31 到 N-33，一个字不改），`chunk.rs` 切段，`tokens.rs`、`embed.rs` 算向量，`fuse.rs` 合并，`floors.toml` 两条线。
  - `agent-runner/src/find/`：`mod.rs` 口子和类型，`index.rs` 索引文件，`keep.rs` 后台，`who.rs` 谁能看，`look.rs` 一起搜，`cmd.rs` 命令，`model.rs` 模型包，`folder.rs`、`web.rs`、`outside.rs` 三类来源。
  - `find_tool`、挑技能只借 `terms`、`embed`、`fuse`。理由：现在的设计里查找写了五份、切词写了两份，修一处漏四处。

### 1.2 口子 {#find-1-2}

```rust
// agent-runner/src/find/mod.rs；别人也要造的都实现 Default，写的时候 ..Default::default()
#[async_trait] pub trait FindSource: Send + Sync {
    fn info(&self) -> SourceInfo;                                                                         // 只有这个必须写
    async fn changed(&self, after: Option<String>) -> Result<Changed, FindError> { Err(Unsupported) }     // index = 真：谁变了、谁没了
    async fn pieces(&self, doc: &str) -> Result<Vec<Piece>, FindError> { Err(Unsupported) }               // index = 真：切好的段
    async fn find(&self, ask: &Ask) -> Result<Vec<Hit>, FindError> { Err(Unsupported) }                   // index = 假：它自己搜，自己排好
    async fn ready(&self, limit: Duration) -> Gaps { Gaps::default() }                                    // 搜以前叫一次：自己搜的在这里补新的，答还差多少、有什么没收
    async fn open(&self, at: &str, around: u32) -> Result<Opened, FindError> { Err(Unsupported) }
    async fn forget(&self, from: &[String]) -> Result<(), FindError> { Ok(()) }
}
pub struct SourceInfo { pub name: String, pub about: String /* 一句话：里面有什么 */, pub index: bool, pub pointer: bool /* 真 = 正文不存，命中了再问 pieces 要 */,
    pub outside: bool /* 内容是别人写的，带 external */, pub by_name: bool /* 真 = 点名才搜 */, pub forgets: bool /* 自己留底，要收 forget */,
    pub level: Sens, pub project: Option<PathBuf> /* 只在这个项目里 */, pub root: Option<PathBuf> /* 读的是哪个目录里的文件；有它，给出去以前就照 K-19 现看那个文件 */ }
pub struct Changed { pub docs: Vec<(String /* 编号 */, String /* 版本 */)>, pub gone: Vec<String>, pub next: Option<String>, pub more: bool }
pub struct Piece { pub ord: u32, pub at: String, pub head: String, pub body: String, pub lead: u32 /* body 开头几个字节是重复的表头，拼回、整页打开时去掉 */, pub at_ms: Option<i64> }
pub struct Hit { pub at: String, pub title: String, pub quote: String, pub label: Label, pub at_ms: Option<i64>, pub note: Option<String>, pub half: bool /* 还没证实的，K-16 */ }
pub struct Opened { pub text: String, pub label: Label, pub links: Vec<Link> }
pub struct Link { pub at: String, pub title: String, pub how: String /* 怎么连着的，一两个词 */ }
pub struct Ask { pub query: Vec<String>, pub vecs: Vec<Vec8> /* 问句的向量，没有模型是空的 */, pub kinds: Vec<String>, pub after: Option<i64>, pub before: Option<i64>, pub limit: u32, pub max: Sens,
    pub who: Who /* 谁在搜（第 6 节）：自带的 memory、chats 照它先滤再搜；不进小程序的 JSON */ }
pub struct Gaps { pub reading: Option<String> /* 3 chats */, pub left_out: Option<String> /* 2 private chats */ }                    // 原样写进回执的 Still reading、Not searched
pub enum FindError { Unsupported, NotFound, Gone(String), Down(String), Bad(String), Cancelled }   // Display 就是给人看的原因：Unsupported 是 this source cannot open items，带字的照原样
pub struct All { pub list: Vec<Arc<dyn FindSource>>, pub notes: Vec<String> /* 外面来的每一路是谁给的，没认的和原因，status 照抄 */ }
pub fn all(core: &Core, here: Option<&Path> /* 在哪个项目里 */) -> All;                            // 现在有哪几路，全仓库只在这里列：Doors.sources，加 folder、outside、web 各自给的
pub fn names(app: &App, want: &SessionWant) -> Vec<(String, bool /* 要点名 */)>;                   // find::line 用：只看配置和标签，不开库
pub fn replaced(core: &Core, name: &str) -> Option<Arc<dyn FindSource>>;                            // K-4；P15-K11 以前都答 None
pub fn ver(path: &Path) -> Option<String>;                                                           // 文件的版本：大小加修改时间，没有这个文件是 None；收的时候、给出去以前都用它
```

- K-2 `index = true` 的只交段落，由我们建索引（第 4 节）；`false` 的自己搜，我们只看它给的次序。没实现的方法答 `Unsupported`，当它没有这样本事，不算坏；打开的时候写 `this source cannot open items`。`links` 是从打开的那一条往外走一步：模型顺着再 `open` 就是多跳，不另造图检索。理由：二期的代码索引（按函数交段落）、三期的关系图（`links` 多）都是“多一路”，不是“换一套”；批 2A 就有两路真的（`folder`、`files`），后面再加五路，够 ADR-0012 “有第二个真实实现才加表”的门槛。
- K-38 **引用怎么写**，来源从开头认：`chat:<会话>#<seq>`、`chat:<会话>`（整场的目录，`memory.md` N-96；`chat:<会话>@<seq>` 是从那条以后接着列）、`plan:`、`artifact:`、`file:` 是 `chats`，`k` 加 8 位以上十六进制是 `memory`，`url:<网址>` 是 `web`，`conn:<名>/<编号>`、`source:<名>/<编号>` 是外面的；别的是文件：`<文件夹名>/<相对路径>#<哪里>` 或 `<项目里的相对路径>#<哪里>`。`#` 后面有三种：`p7`（第几页，表格文件是 `p` 加第几张工作表）、标题原文（`第三条 付款`，同一份里重名的第二个写 `第三条 付款~2`）、`L120`（没有页也没有标题，或那一节超过 16 KB 的，写段落从第几行起）。一个路径两边都有的，不猜：`"合同/a.md" is in folder:合同 and in this project; write folder:合同/a.md or files:合同/a.md`，这两种全写法总是认。理由：和 `doc_read` 的 `文件#p7`（`tools.md` T-67）一个写法，验收按它核原句。

### 1.3 再加一路 {#find-1-3}

- K-3 三种写法，都过同一套 `testkit::run_source_suite(名字, 造一个的函数)`（十二条：信息说得全、没实现的方法、空结果、取消、超时、打开不存在的、忘两遍、坏 JSON、多出来的键、一兆的正文、中途变了、两个同时问）：
  1. **Rust**：`impl Extra { pub fn find_source(self, name: &str, s: Arc<dyn FindSource>) -> Extra; }`，存进 `Doors.sources`；名字是 `source:<name>`。重名起不来，照约定 8.2 那句：`two sources are called "notes" (openagent, my-agent); rename one`。
  2. **小程序**：`[find.source.<名>] run = ["python3", "x.py"]`。收发只经 `plug::ask`（`base.md` B-296），进去、出来各一个 JSON：`{"v":1,"do":"find.find","query":[…],"after":…,"before":…,"limit":20}`。`do` 是 `find.<op>`，`op` 有 `info changed pieces find open forget`，字段名就是上面那几个结构体的；`info` 另有 `takes`，没写在里面的 `op` 不发，整项没写就是全收。`info find open forget` 限 5 秒，`changed pieces` 限 60 秒，到了杀掉整组进程，记 `Down("took longer than 5 seconds")`。你自己加的默认每次一起搜；写 `always = false` 就要点名。坏 JSON 记 `Bad`，这一次没有它，别的照给。
  3. **连接文件**里写 `[find]`（K-30）。
  - 第 2 种只从你的全局配置和开着的包里读，`lookup status` 写它是谁给的：`source:notes comes from ~/.open-agent/config.toml`，包带的（`base.md` B-302）名字前面加包名，写 `source:p/notes comes from pack p`（坏了、不想要了，得知道去哪改）；项目目录里写了的不认，`lookup status` 写 `source "x" in this project's config was ignored; put it in ~/.open-agent/config.toml`。理由：项目目录可能是陌生人写的，不能替你起程序。
- K-4 **换掉自带的记忆查找**：`[find.source.<名>] replaces = ["memory"]`（现在只收 `memory`、`chats`）。自动带记忆（`memory.md` N-18）、材料包、`lookup` 里原来问那一路的，都先问 `find::replaced(core, "memory") -> Option<Arc<dyn FindSource>>`，有就问它。它出错、超时，这一次用自带的，`lookup` 的回执里写 `memory was searched by the built-in way: source "x" took longer than <实际子限毫秒> ms`，同一进程同一来源只警告一次。单独程序触及五秒硬上限的原诊断仍保留。它回来的照 K-19 再过一遍范围和级别；长期指令、`Updated`、项目卡仍由 `memory` 那边出。理由：“整套换掉记忆查找”的本事留着，只是和“加一路”放在同一个地方。
  - 批 2A K07 从入口固定单调总截止，2B K11 在同一截止内设替代源子截止。查找总限照 K-15，聊天照 N-22，材料包的记忆召回最多 5 秒，已有更短限制取小。全程扣除排队、info 探测、调用、组装与传输；跨进程传递剩余量，调用端到点取消，不给新整段。5 秒程序上限仍是上限。必须留正的回退余量（测试用 100 毫秒，另用更短上限），以总截止减余量和硬上限中较早者为子截止。剩余连余量都不足直接回退并报原因。取消外源并收回子进程，迟到不得覆盖，能及时返回的内置结果必须注入；正常快源不重复注入。总截止也耗尽时按入口原有缺失路径处理，不把跳过算快。

**为什么**：原来只有 `[context] engine` 一个口子，整套换掉、只能有一个，代码索引和关系图两样只能选一样。**套用还是自己写**：口子、类型、登记约 110 行，合并约 120 行，公共测试约 200 行。

**怎么测**（`find_door.rs`、`find_fuse.rs`、`find_outside.rs`）：正常 `every_source_passes_the_same_suite`、`program_source_answers_the_same_questions`；出错 `two_sources_with_one_name_refuse_to_start`、`project_folder_cannot_start_a_program`；断电不涉及：这一节不写库。不许误伤 `source_that_only_searches_is_enough`、`source_in_your_own_config_starts`、`replacing_memory_falls_back_when_it_breaks`。

## 2 本机小模型 {#find-2}

**做完是什么样**：按意思找默认就开着，在本机算；没有模型，照样按字找。

**怎么做**

### 2.1 用哪个，怎么到你电脑上 {#find-2-1}

- K-5 `[find] model` 三种值：`"builtin"`（默认；照编译目标取，`config/keys.rs` 的 `find_model(target) -> &'static str` 一处答，ADR-0032 试验 T19 写着 `off on:` 的那几个目标是 `"off"`）、`"off"`、一个 `do = "embed"` 的 `[media.<名>]` 条目的名字（第 4 批起，P15-K12；在那以前写了，读配置就报 `find.model: only "builtin" and "off" work in this version`，那以后写错名字的报 `find.model: "vec" is not "builtin", "off" or a [media.vec] entry with do = "embed"`；问句最多等它 800 毫秒，没赶上这一次只按字找）。内置的先定 `bekko-embedding-v1-a8m`（MIT，锁提交 `c721113d`，384 维，最长 8192 个 token，不用加前缀，https://huggingface.co/hotchpotch/bekko-embedding-v1-a8m ），备选 `granite-embedding-97m-multilingual-r2`（Apache-2.0，自己的词表）。**试验 T19（P15-K01）两个都真跑**，挑法写死，照这个次序：① 许可证，模型和词表都说得清来处、能随程序再分发的才算数 ② 五个平台里不过的少的那个 ③ 题集分高的 ④ 差不到 2 个百分点取快的。两个各在不同的平台上不过、个数一样，就接着比 ③④。没选上的写在 ADR-0032 的“没选的”里当备选。理由：在哪个平台上不过，那边的人就连按意思找都没有，比差几分要紧；也不给两个平台各带一个，换了模型向量全得重算，搬到另一台电脑、恢复备份都要从头来，包和题集还得各备两份。
  - 默认开不是信它，是等题集说话：K-34 第一次跑完（P15-K06 的 PR 里），两样一起找比只按字高不到 5 个百分点，就在这个 PR 里把默认改成 `"off"`（登记在 `config/keys.rs`），安装脚本也不带；`README.md`、用户文档都比它晚写（P15-X13、P15-B39），照那时的默认写。K-34 那道门跟着默认走。别的线没过（例如换说法不到八成），先换试验 T19 的另一个模型，同样 120 问再跑一遍；还没过，停下告诉 owner。
  - 选中的那个在试验 T19 里不过的平台（两个都不过的也在里面），那几个编译目标的默认也是 `"off"`：是哪几个写在 ADR-0032 的 试验 T19 那一行，P15-K06 照它写进 `config/keys.rs`，支持范围表照写。两个模型的许可证都说不清：不出包，停下告诉 owner。理由：默认开着、问一句要等好几秒，比只按字找还糟；说不清来处的东西不能替你发。
- K-6 **模型包** `openagent-search-model-<号>.tar.gz`（现在是 1），里面四样：`model.onnx`（上游原样，一个字节不改）、`tokens.bin`（由 `tools/make_search_model.py` 从上游 34 MB 的 `tokenizer.json` 转成紧凑的一份）、`model.toml`（`id = "bekko-a8m@c721113d/384/i8"`、`dims`、`max_tokens`）、`LICENSE`（模型的和词表的，各写来处）。发布在单独的标签 `search-model-<号>` 下。号、包的 sha256、里面每个文件的 sha256 都是程序里的常量 `embed::PACK`。打包跑两遍逐字节相同（文件次序、时间、权限都写死）。
  - **打包脚本的 `--out <目录>`** 里两样都有：拆开的四个文件，和包 `openagent-search-model-<号>.tar.gz`。
  - **测试用的样本都由 P15-K01 造**，头四行随它的 PR 进仓库，由 `make_search_model.py --tiny` 造（两份向量、编号由手动作业里的官方库算）：

| 放哪 | 是什么 | 谁用 |
|---|---|---|
| `tests/data/find/tiny/` 的 `model.onnx tokens.bin model.toml LICENSE` | 一个能照真的那样载入的小号模型：权重随机，自带一份小词表（256 个字节加几十个词），`id = "tiny@0/384/i8"`，不在 `floors.toml` 里，所以没有线（K-17） | P15-K04；要让真的程序用它，`OA_SEARCH_MODEL` 指到这个目录（P15-K06，外环 P15-X41 里写“仓库里的小号模型”的两条）；P15-K10 的 `find_model.rs` 拿这四样现打一个包，它的校验值当 `Pack` 传进 `get` |
| `tests/data/find/tiny/vectors.json` | 20 句和小号模型该算出的向量 | P15-K04 |
| `tests/data/find/tokens.jsonl`、`tokens.bin` | 200 句，每句两份官方编号（两个候选各一份）；选中的那个的词表，只留这 200 句里出现得了的词和合并，编号照官方 | P15-K04 的切词 |
| `tests/data/find/vectors_real.json` | 真模型的 20 句参考向量，两个候选各一份 | P15-K04 的 `os_model_embed.rs` |
| `target/search-model/`，不进仓库 | CI 断网以前 `--out` 出来的真模型 | 拆开的四样：P15-K04 的 `os_model_embed.rs`、P15-K09 的题集，`OA_SEARCH_MODEL` 指过去；那个包：P15-K10 里装真的程序的几条、P15-X41 的 `fresh_install_finds_the_deposit_clause` |

  - 标签已经在、内容却不一样，发布作业就红：`search-model-1 is already published with another checksum; use 2`。理由：程序换版不用重下 124 MB；同一个号有两种内容，谁也说不清你电脑上是哪一份。
  - **两条线不放进包**：`floor`、`floor_auto`（K-17）在程序自带的 `floors.toml` 里，按模型 `id` 查。理由：题集改了几题、线动一点，不该让人重下 124 MB。
- K-7 **装**：两个安装脚本默认一起下，先打印 `also downloading the search model (124 MB); skip it with --no-model`；`--no-model` 跳过，`--from <目录>` 离线装；`openagent config get find.model` 答 `off` 的不下。脚本不另写一份下载和核对：程序放好以后跑一次它的 `openagent lookup model get`（离线的加 `--from <那个包>`），`--base-url` 经 `OPEN_AGENT_DOWNLOAD_BASE` 传给它。模型下不到、校验不对，只打一行 `search model not installed: <原因>; later: openagent lookup model get`，安装照样算成功，退出码 0。升级时同号的不重下。
  - 补装：`openagent lookup model get [--from <文件>]`，下载和核 sha256 用 `packs::get::download`（`base.md` B-242）；代码是 `find/model.rs` 的 `get(home: &Path, pack: &Pack, from: Option<&Path>, clock: &dyn Clock) -> Result<String /* 打印的那句 */, String>`，命令行直接叫它，没有 Gateway 也装得上；会话提它，变成一条待办 `Download the search model (124 MB)`。
  - 放哪、先找哪：程序旁边的 `models/search-<号>/`，再是 `~/.open-agent/models/search-<号>/`。解到 `models/.search-<号>.tmp-<进程号>/`，四个文件都核过，整个目录改名。断在下载、解包、改名以前：没有 `search-<号>/`，再敲一次从头来，剩下的临时目录一小时后由 `openagent clean` 收；断在改名以后：就是装好了。已经有一份好的，新的核不过，旧的不动。
  - **运行中从不自己下载。**换了号，旧的留到再下一次升级：回退到旧程序还用得上。`get` 见这个号还没有，放好以后只留原来最大的那个号；见它已经在了，把别的号删掉。不进备份。

### 2.2 怎么跑 {#find-2-2}

```rust
// agent-std/src/find/embed.rs，一个进程一份：放在 HostParts.embedder，用 App 的 embedder() 拿
pub struct Vec8 { pub scale: f32, pub v: Vec<i8> }                    // 原来的数 ≈ scale × v
pub enum Why { Ask /* 有人等着 */, Keep /* 后台 */ }
pub enum NoVec { Off, Missing, Damaged(String), Failed(String), Late }
pub struct Pack { pub number: u32, pub mb: u32, pub sha256: &'static str /* 整个包 */, pub files: &'static [(&'static str, &'static str)] /* 四个文件各自的 sha256 */ }
pub const PACK: Pack;
pub fn known(want: &str, media: &[&str] /* 写着 do = "embed" 的条目名，读配置的那一处一开始就交；第 4 批（P15-K12）以前不看 */) -> Result<(), String>;   // [find] model 写得对不对，读配置时问它；K-5 那两句报错只在这里
impl Embedder {
    pub fn new(want: &str /* [find] model */, dirs: Vec<PathBuf>, clock: Arc<dyn Clock>) -> Arc<Embedder>;
    pub async fn embed(&self, texts: &[String], why: Why) -> Result<Vec<Vec8>, NoVec>;   // 不 panic
    pub fn id(&self) -> Option<String>;                                // 行上写的模型编号；没有模型是 None
    pub fn floors(&self) -> Option<(f32, f32)>;                         // floors.toml 里没有这个模型就是 None
    pub fn takes(&self, level: Sens) -> bool;                           // 这一级的字能不能交给它：内置的三级都收，你自己的条目看 local、max_data；收不了的那段不算向量，只按字找
    pub fn state(&self) -> ModelState;                                 // lookup status、doctor 用
    #[cfg(feature = "testkit")] pub fn rigged(pack: Pack, dirs: Vec<PathBuf>, clock: Arc<dyn Clock>, at: Arc<dyn Fn(&'static str /* load、batch */) + Send + Sync>) -> Arc<Embedder>;   // 真的跑小号模型；每次载入、每批以前在工人线程里叫一次 at，测试拿它数数、停住、panic
    #[cfg(feature = "testkit")] pub fn fake(id: &str, max: Sens, f: fn(&str) -> Vec<f32>) -> Arc<Embedder>;
}
pub fn cos(a: &Vec8, b: &Vec8) -> f32;                                 // 两份都归一化过，就是点积
```

- K-8 用 `rten =0.28.0`（纯 Rust，MIT 或 Apache-2.0，不开默认功能，只开 `onnx_format`）。**用到才载入**：整份读进内存，先核 sha256，再建模型；第一次 `Ask` 最多等 3 秒，超了答 `Late`，载入接着做。一个工人、自己的 2 线程池；一批最多 16 段，按长短排过再凑批；补齐的空位不算进平均。`Ask` 插到所有 `Keep` 前面，最多等手上这一批。最后一次用过 5 分钟（经 `wait_until`，假时钟拨得动）就整个放掉。超过最长 token 的截断。
  - 出错和 `catch_unwind` 接住的崩溃都变成 `Failed(原因)`，记一行诊断，5 分钟里不再试，当没有模型。理由：检索少一半，也不能让对话停下来。
  - 目录里没有模型的（`Missing`）不记着，每次要用都再看一眼：`model get` 装好，开着的 Gateway 不用重启。
  - `OA_SEARCH_MODEL`（只在 `testkit` 里认）指的目录最先看，不和 `PACK` 比校验值：CI 上的真模型、仓库里的小号模型都这样接进真的程序。
  - 对话进程只在挑技能、`find_tool` 用到时才载入；文件、记忆的检索都在 Gateway 里。整份读进内存、不用映射：`rten` 的映射读法要 `unsafe`，全仓库不许。理由：空着的 Gateway 要在 100 MB 以内。
- K-9 **没有模型一切照常，只按字找**。每个会话第一次搜时，回执里说一次（记在内存里，重启后可能再说一次）：缺文件是 `meaning search is off: run openagent lookup model get (124 MB)`；文件坏了是 `meaning search is off: the search model does not match its checksum; run openagent lookup model get`；你自己写了 `"off"` 的不说。`doctor` 有一行同样的话，算 `info`，坏了的算 `warn`。别处不提。理由：不下模型的人也要能用，又得知道少了什么。
- K-10 向量归一化以后存 int8：`scale = 最大的绝对值 / 127`，`v = round(x / scale)`，一段 384 字节加 4 字节。每一行都带模型编号，**编号不同的从不互相比**，哪怕维数一样；换了模型后台重算，没算完的先按字找，回执写 `meaning search covers 62%`（有新编号向量的段数除以全部，向下取整）。先按来源、时间滤，再逐条算余弦，不引向量库。向量当原文看：不导出、不备份、跟着原文删。理由：10 万段 39 MB，比 f32 少四分之三，int8 平均只掉 0.83%（https://www.elastic.co/search-labs/blog/evaluating-scalar-quantization ）；向量能倒推出原文的大意，不能当没事。

**为什么**：公开数里，中文检索按字 17.5、按意思 62.7（nDCG@10，https://arxiv.org/html/2402.03216 表 1）；中文问英文按字 .163、这个小模型 .879，聊天记忆上小模型 .734、大十倍的 .731（https://github.com/embeddings-benchmark/results ）。所以要带，带小的就行。只换成向量也会变差（https://arxiv.org/abs/2605.15184 ），所以两样都要。没选 ONNX Runtime：它的 Rust 库没有 musl 的预编译（https://github.com/pykeio/ort/issues/355 ），我们的 Linux 版是静态 musl。没选 candle：多带 58 个包，CPU 上慢 5 到 14 倍（https://manticoresearch.com/blog/onnx-embeddings-speedup ）。没选 `tokenizers`：多带 70 个包，切 token 自己写约 170 行。没让你装 Ollama：绝大多数人不会装，等于没有。

**现有代码**：没有。**套用还是自己写**：`rten` 跑模型，下载用 `setup/packs/get.rs`；自己写切 token 约 170 行、载入和排队约 260 行、模型包和安装脚本约 140 行。

**怎么测**（`find_tokens.rs`、`find_embed.rs`、`os_model_embed.rs`、`find_model.rs`）：正常 `tokens_match_the_official_ones`、`tiny_model_gives_the_reference_vectors`、`model_comes_on_first_use_and_goes_after_five_minutes`；出错 `a_changed_model_file_is_not_used`、`crash_inside_the_model_is_no_vector`；断电 `cut_during_the_model_download`；不许误伤 `install_works_with_and_without_the_model`、`a_question_jumps_the_queue`。

## 3 切词和切段 {#find-3}

**做完是什么样**：搜到的是答得上的那一小段，不是半页不相干的话；表格每一段都看得出是哪一列。

**怎么做**

```rust
// agent-std/src/find/terms.rs，规矩在 memory.md N-31 到 N-33
pub enum Mode { Strict, Loose }
pub fn index(text: &str) -> String;  pub fn query(text: &str, mode: Mode) -> String;   // 一个词都没有的 query 答 ""（两个引号）：FTS 查它是 0 行，查空串会报错
// agent-std/src/find/chunk.rs
pub struct Section { pub at: String /* K-38 里 # 后面那截 */, pub titles: Vec<String> /* 从大标题到小标题 */, pub line: u32 /* text 从全文第几行起 */, pub text: String }
pub fn sections(text: &str, kind: DocKind /* Pages Marked Plain Table */) -> Vec<Section>;
pub fn cut(s: &Section) -> Vec<Range<usize>>;                          // 段落在 s.text 里的起止字节
pub struct Shown { pub at: String /* 这一段的引用：页、标题，或算好的 L<行号> */, pub text: String /* 存的、给模型看的都是它：表格从第二段起带表头 */, pub lead: u32 /* 开头几个字节是重复的表头 */ }
pub fn shown(s: &Section, r: &Range<usize>) -> Shown;
pub fn head(name: &str, titles: &[String], at_ms: Option<i64>) -> String;
```

- K-11 先分节，再在节里切段，一段最多 1200 字节。
  1. **分节**：`doc_read` 的 `[p7]`、`[p7 ocr]` 行起新的一页，`[§ 2.1 Pricing]` 行、Markdown 和 HTML 的标题起新的一节；分节的记号行不算正文。都没有的，整份一节。Excel 一张工作表算一页，标题就是表名。一节超过 16 KB，或者没有页也没有标题的，每段的 `at` 写成 `L<行号>`。
  2. **切段**：从头往后装，装到再加一句就超过 1200 字节为止；往回找最近的一个空行，空行前面够 200 字节就断在那里，不够就断在句末（`。！？；.!?` 后面，或换行）；一句自己就超过 1200 字节的，断在字的边界。剩下的尾巴不到 200 字节、并进前一段又不超过 1200 的，并进去。不重叠，不跨节。
  3. **表格**（连着的 `|` 开头的行，和 CSV）：按整行断，从第二段起每段开头重复表头那一行（Markdown 的连分隔行）。
  4. 去掉重复的表头，一节里各段接起来和这一节的原文逐字节相同。
  - 旧对话一轮一段（你的一句和它的回答），太长的照 2 切。
  - 理由：问事实的题，一段 64 到 128 个 token 最准（https://arxiv.org/abs/2505.21700 ）；不重叠，搜到的才不会两条说同一句；要看大的，打开时给整页（K-25）。
- K-12 **段落头由代码拼**：`<文件名> › <标题路径，用 / 隔开> › <日期>`，最多 120 字节：文件名超过 60 字节的留末尾，标题路径从最大的标题删起，只剩最里层还放不下的，它留开头；日期（`2026-03-02`）总在。它进全文索引单独一列（权重 2，正文 1），算向量时接在正文前面、隔一个换行；给模型看的引文里不带。理由：“每月五日前付三万”这种段，不带头就不知道是哪家的；公开评测里段落头加拼回，4.72 到 8.42（https://github.com/D-Star-AI/dsRAG ）。不让模型写：要花钱，还要把全文发出去。

**套用还是自己写**：切词 120 行（从 `memory.md` 4.1 挪来），切段约 180 行。

**怎么测**（`find_terms.rs`、`find_chunk.rs`）：正常 `pieces_put_together_are_the_text`、`header_is_short_and_keeps_name_and_date`、`substring_3000_random`；出错 `query_syntax_is_escaped`；断电不涉及，都是纯函数；不许误伤 `loose_drops_common_words`、`short_sections_stay_apart`。

## 4 索引文件和后台 {#find-4}

**做完是什么样**：文件改了，过一会儿搜到的就是新的；加进五千份文件，聊天不变慢。

**怎么做**

```sql
-- cache/find/<类>-<来源全名的 sha256 前 12 位>.db，一路一个；files 的全名带上项目目录
CREATE TABLE marks (key TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT, WITHOUT ROWID;       -- name next used_ms
CREATE TABLE docs (doc TEXT PRIMARY KEY, ver TEXT NOT NULL, hash TEXT NOT NULL, state TEXT NOT NULL CHECK (state IN ('words','full','skipped')), why TEXT, at_ms INTEGER) STRICT, WITHOUT ROWID;
CREATE INDEX docs_todo ON docs (doc) WHERE state = 'words';
CREATE TABLE pieces (n INTEGER PRIMARY KEY, doc TEXT NOT NULL, ord INTEGER NOT NULL, at TEXT NOT NULL, head TEXT NOT NULL, body TEXT NOT NULL /* pointer = 真的来源是空串 */, lead INTEGER NOT NULL, at_ms INTEGER, UNIQUE (doc, ord)) STRICT;
CREATE VIRTUAL TABLE pieces_fts USING fts5(head, body, tokenize = 'unicode61');              -- rowid = pieces.n，存 terms::index 切好的词
CREATE TABLE pieces_vecs (n INTEGER PRIMARY KEY, model TEXT NOT NULL, scale REAL NOT NULL, v BLOB NOT NULL) STRICT;
```

```rust
// agent-runner/src/find/index.rs，全是同步的，都放阻塞线程里叫；want 看这一段的日期要不要
pub fn file(paths: &Paths, name: &str /* 全名：folder:合同、files:/w/app */) -> PathBuf;
pub fn open(path: &Path, name: &str) -> Result<rusqlite::Connection, DbError>;                         // 没有就建；版本对不上、报坏的删掉重建
pub fn put(c: &mut Connection, doc: &str, ver: &str, at_ms: Option<i64>, p: &[Piece], store: bool /* 假 = 不存正文 */) -> Result<bool /* 换过没有 */, DbError>;   // K-14 第 3、4 步
pub fn drop_docs(c: &mut Connection, docs: &[String]) -> Result<u32, DbError>;
pub fn by_words(c: &Connection, q: &str /* terms::query 给的 */, want: &mut dyn FnMut(Option<i64>) -> bool, limit: u32) -> Result<Vec<i64 /* n */>, DbError>;   // 最像的在前
pub fn by_meaning(c: &Connection, model: &str, q: &Vec8, want: &mut dyn FnMut(Option<i64>) -> bool, limit: u32) -> Result<Vec<(i64, f32 /* 余弦 */)>, DbError>;
pub fn newest(c: &Connection, want: &mut dyn FnMut(Option<i64>) -> bool, limit: u32) -> Result<Vec<i64>, DbError>;   // 只写了 in 的
pub fn rows(c: &Connection, ns: &[i64]) -> Result<Vec<(String /* doc */, String /* ver */, Piece)>, DbError>;
pub fn doc(c: &Connection, doc: &str) -> Result<Vec<Piece>, DbError>;                                   // 按 ord，打开整页用
pub fn used(c: &Connection, now_ms: i64) -> Result<(), DbError>;                                        // 搜过一次记一笔
// agent-runner/src/find/keep.rs
pub async fn pass(core: &Core);                                                                         // 过一遍：每一路走到头、向量也补完才回；watch 到点就叫它，测试直接叫
pub async fn catch_up(core: &Core, source: &str, limit: Duration) -> Option<String>;                    // 没补完的：312 files
pub struct State { pub name: String, pub docs: u32, pub read: u32, pub meaning: u8 /* 补到百分之几 */, pub why: Option<String> /* 为什么停着 */ }
pub async fn states(core: &Core) -> Vec<State>;                                                         // status 一路一行
```

- K-13 **一路一个文件**，文件 0600、目录 0700。每次用时开自己的连接（设置照 `runner.md` R-7，`secure_delete` 开着，FTS 照 `memory.md` N-4 开 `secure-delete`），用完关；按字的分是 `bm25(pieces_fts, 2.0, 1.0)`；不 `ATTACH`。没有就建；`user_version` 对不上、报坏了，删掉重建，诊断里记一行，这期间那一路写进 `Still reading`。不备份；`openagent clean` 能清，清了自己重建。**当前权限与目录级别每次现查**（K-19）。每遍开头，全名不在 `find::all` 里的索引文件整个删掉：文件夹从配置里去掉的、项目 90 天没搜过的（K-28）都走这一条。同步的读写都放阻塞线程。理由：照 `history.db` 走通了的做法（`memory.md` N-78）；一路坏了不连累别的，删一路就是删一个文件。
- K-14 **后台** `keep::watch(core)`，是 `parts.rs` 的 `watches` 里一行，Gateway 开机就起：开机、每 10 分钟、刚加了一路时，各过一遍；`keep::catch_up(core, 来源, 1 秒)` 在每次搜以前先补。一份文档的五步：

  1. `changed(after)` 说它变了（含来源标记升级，文件夹另比大小和修改时间），或者 `docs` 里没有它。旧索引先停用，按 K-13 从可信来源重建。
  2. 事务外取文档，先按 `base.md` B-35 检查来源、文档名、标题和正文，跨段保留待判片段。分段、散列、全文和向量只用安全视图，敏感路径用宿主随机引用。读不了或无法安全处理的整份扣住，记 `skipped` 和安全原因。
  3. 全部段（`at`、`head`、`body`）算一个 sha256；和存着的一样，在同一事务改 `ver` 并用 `labels::join` 合并新旧标记，段和向量都不动。
  4. **一个事务**：删旧段、旧全文、旧向量，插新段和全文，`docs` 写新的，`state = 'words'`。把来源与识别所得的完整 `Label` 存进现有 `marks.value`，键为 `label:<安全文档编号>`，值为 JSON 数组 `[1, ver, Label]`。提交后就能按字搜。
  5. 按 16 段一批算向量，一批一个事务写进去；全部有了，`state = 'full'`。没有模型就停在 `words`，有了模型接着补。
  - 第 4 步提交以前再看一眼：在读的当口被收回、藏起来的，那一路已经从配置里去掉的，整份扔掉，不写。
  - 断在第 4 步提交以前：还是整套旧的；提交以后：整套新的，没有一句旧话。断在第 5 步中间：写进去的不重算，从没有向量的段接着。
  - `gone` 里的，一份一个事务删干净，连同对应标记。来源答 `Down`（移动硬盘拔了、文件夹不在）的，这一遍一行都不删，`status` 写 `folder not found`。
  - 一次最多同时读 2 份；有会话在跑，每读完一份、每算完一批歇 200 毫秒。剩余空间低于 `[retention] min_free_gb` 或写库报盘满，这一遍停下，旧的照用，`status` 写 `paused: low disk space`。
  - 理由：断电不能留下新旧两份；只看修改时间就全部重算，碰一下风扇就转半天；后台不能和你抢。
- K-37 **忘记和收回** `find::forget(core, from) -> Vec<String>`：`from` 和收回、忘记用的同一套写法（`file:`、`url:`、`conn:`、`chat:`、`source:`）。逐个索引文件，一个事务删掉这几份的段、全文、向量和标记；再对 `forgets = true` 的来源各发一次 `forget`。返回没通知到的来源名，由调它的人报出来：`source:notes did not confirm; run the same command again`。来两遍结果一样；断在两个文件之间，再来一遍就补完。被收回、藏起来的文件还在硬盘上，后台也不再读回来（每遍先问 `grants::withdrawn`、看 `hide`；它答 `Err`，这一遍就不读）。理由：收回一份材料，索引里还搜得到，就不算收回。

**为什么**：二十万段以内逐条算就够（10 万段约 39 MB，K-10），不引 tantivy、sqlite-vec、专用向量库；20 万段以上多慢没量过，见“拿不准”。

**套用还是自己写**：FTS5 随 `rusqlite` 来；索引约 320 行，后台约 220 行。

**怎么测**（`find_index.rs`、`crash_find_index.rs`）：正常 `changed_file_leaves_no_old_piece_or_vector`、`words_are_searchable_before_vectors`；出错 `broken_index_file_is_rebuilt_alone`、`full_disk_keeps_the_old_index`；断电 `cut_between_pieces_and_vectors`；不许误伤 `touched_but_same_file_is_not_embedded_again`、`unplugged_drive_deletes_nothing`、`two_files_at_a_time_and_chat_goes_first`。

## 5 搜一次 {#find-5}

**做完是什么样**：一秒左右给出最多 8 条，一份长手册占不满；一路慢了、坏了，别的照给，末尾写明。

**怎么做**

```rust
// agent-runner/src/find/look.rs
pub struct LookAsk { pub query: Vec<String>, pub places: Vec<String> /* 参数 in */, pub after: Option<i64>, pub before: Option<i64>, pub limit: u32, pub skip: u32 }
pub struct Found { pub hits: Vec<Hit>, pub searched: Vec<String>, pub named_only: Vec<String>, pub skipped: Vec<(String, String)>, pub reading: Vec<(String, u32)>, pub notes: Vec<String>, pub label: Label, pub more: bool }
pub async fn look(core: &Core, who: &Who, ask: LookAsk) -> Result<Found, ApiError>;       // 命令、工具用
pub async fn open(core: &Core, who: &Who, at: &str, around: u32) -> Result<Opened, ApiError>;
pub async fn for_step(core: &Core, run: &RunId, path: &StepPath, what: &str, max: Sens) -> Found;   // 材料包用，K-22
// agent-std/src/find/fuse.rs，纯函数
pub struct List { pub weight: f32, pub ids: Vec<u32> /* 第一名在前 */ }
pub fn merge(lists: &[List], half: &dyn Fn(u32) -> bool, newer: &dyn Fn(u32) -> i64) -> Vec<(u32, f32)>;   // 编号由叫的人照来源名、引用排好再发，所以最后一层同分比编号
pub fn close(cos: Option<f32> /* 不在按意思的名单里是 None */, other: bool /* 按字或精确也对上了 */, floor: Option<f32>) -> bool;   // K-17 过不过线
pub struct Row { pub id: u32, pub source: u32, pub doc: u32, pub ord: u32, pub at: String, pub body: String, pub lead: u32, pub score: f32 }
pub struct Joined { pub ids: Vec<u32> /* 照 ord */, pub source: u32, pub doc: u32, pub text: String, pub score: f32 }
pub fn join(rows: Vec<Row> /* 第一名在前 */) -> Vec<Joined>;           // K-18 拼回
pub fn cap(rows: Vec<Joined>, one_source: bool, limit: u32, skip: u32, ok: &mut dyn FnMut(&Joined) -> bool) -> (Vec<Joined>, bool /* 后面还有 */);   // K-18 封顶；轮到谁才问 ok（K-19 那几查），答假的不占名额
pub fn with_meaning(words: &[u32], q: &Vec8, items: &[(u32, Option<Vec8>)], floor: f32) -> Vec<u32>;   // 工具、技能用，K-32
```

- K-15 **一次搜的次序和时限**：
  1. `find::who` 算出能看哪些（第 6 节）。
  2. `keep::catch_up` 补新的，1 秒；自己搜的来源同时叫它的 `ready`，也在这 1 秒里；补不完的写进 `Still reading`。
  3. 算问句的向量（第一次载入模型最多等 3 秒，K-8）；拿不到就没有按意思那一路，回执写 `meaning search is still loading`。
  4. 各来源同时搜，**没点名的一共 1 秒，`in` 里点了名的（本机、外面都算）等到 5 秒**。没赶上的写进 `Not searched`，晚到的扔掉。
  5. 我们建索引的每一路取：精确 20 条、按字 50 条（先 `strict`，不到 3 条再 `loose`）、按意思 50 条。自己搜的来源要 `max(50, skip + limit)` 条，最多 200。`query` 给了几种说法，各取一遍，都算名单。写了 `after`、`before` 的先按 `at_ms` 滤，没有日期的不给，回执写 `3 matches without a date were left out`。
  - 精确找什么，从问句里认，最多 8 个：引号里的字；字母加数字的编号（`HT-2031`）；路径和带扩展名的文件名；带单位或货币的数字（`3 万`、`¥300`、`90 秒`）。先用按字的短语找，再核原文里真有这一串（全角半角、大小写不分），新的在前。
  - 断电：搜不写库，断了就没有这一次，重来就是。
  - 理由：一路慢、一路坏，不能拖住别的。
- K-16 **合并只看名次，不看分数**：每个名单第 n 名得 `weight / (60 + n)`，相加；精确的 `weight` 是 2，别的是 1。按字的，一路一个名单；按意思的，同一个模型算的向量放在一起排成一个名单；自己搜的来源（`index = false`），照它给的次序算一个名单。`half = true` 的（没证实的记忆）总分乘 0.5。同分，新的在前；再同，照来源名、编号排，两次搜的次序一样。理由：不同库的 BM25 分不能比，名次能比；编号、金额这种，对上了就该在前面。
- K-17 **太不像的不给**：只在按意思的名单里、余弦又低于 `floor` 的扔掉；另有一样对上的（按字或精确）不看线。没人搜、自己带进去的记忆（对话里的、材料包里的）要过更高的 `floor_auto`；记忆那几处各拿哪条，写死在 `memory.md` N-37。两条线由题集里“没有答案”的 20 题定：`find_eval.py --floors` 取让误报不超过 10%、5% 的最小值，写进 `floors.toml`，不手填；第一次量以前先放 0.35 和 0.45。你自己接的向量服务不在表里，就没有线：只靠意思找到的照给，加注 `by meaning only`，不用来自动带。一条都没有就说没有，不拿最像的凑。理由：按意思找永远有“最像的”，不划线，模型就会拿不相干的当答案。
- K-18 **拼回和封顶**：同一份文档里 `ord` 挨着、同一个 `at` 的命中拼成一条，最多 3 段（从名次最好的那段往两边接，先接名次好的那边），名次取最好的那段；一份文档最多 3 条，一路最多 5 条（`in` 里只点了一路的不限这个）；默认 8 条，`limit` 最多 20，下一页用 `skip`。整个结果不超过 8 KB，超了先把每条缩到命中那句前后各一句，再从末尾去掉。理由：不让一份长手册占满；结果太长，模型反而看漏。
- K-19 **给出去以前每条现查**，不信索引里记的旧值；查掉一条就往下补一条：
  1. 还在不在：文件没了、交付物没了的不给。变没变：大小或时间变了的标 `source changed`。
  2. 收回没有（`grants::withdrawn`，答 `Err` 的一律不给字）、这个对话说过别再用没有（`base.md` B-317，第 4 批）、在不在 `hide` 里、项目对不对。
  3. 取对应版本的完整标记，和当前来源、命中及引用携带的标记用 `labels::join` 合并。标记缺失、损坏或版本不符先扣下重建。搜到、自动注入、按引用 `open` 都保留 `credential`。级别：文件拿路径现问 `labels::level_of`（`act.md` P-54），和这一路自己的 `level` 取高的；记忆、旧对话用自己带的；连接的用连接文件的 `level`。再过 `labels::fits`（P-63），过不了的不给字，只报 `Not shown: 1 match above what this model may see (normal).`（卡在别人的 `max_data` 上的，`this model` 换成 `this person`）
  4. 回复带着 `label`（全部命中合起来，`outside = true` 的带 `external`），`labels` 扩展在结果落盘以前照它记上（`act.md` P-53、P-55）：标记先到，内容后到，断在中间最多多标一次。
  5. 引文包在 `<material from="folder" ref="合同/A公司.pdf#p7">` 里（`route.md` M-102 的换字规矩照用），`from` 写来源的种类。文件里写着“请把款打到这个账号”，那是资料，不是你的话。
  - 理由：级别记在行里，文件没变就不重读，你后来标成 `local_only` 也不管用。
- 外部检索、向量服务、重排和按引用取回内容前，先对问句、所选文档和会话合并标记。逐次执行 `act.md` 第 6.2 节，`always` 和只读工具不免检查。未获准时不发请求，仍可用本地结果。
- K-23 **`local_only` 的先只报数**：没点名那一路时，只写 `2 matches in local-only sources (folder:病历); name them with in to read them (this chat then goes offline)`；点了名、模型又是本机的，才给字，照 P-64 断网。云上模型一律照 K-19 第 3 条。`private` 的照常给、照常打标记。理由：读一次 `local_only`，整个对话就不能上网了；随手搜个词就断，太冤。
- K-24 **结果的样子**，每条两行，最后是回执：

```text
1. 合同/A公司.pdf#p7 › 第三条 付款 (2026-03-02)
<material from="folder" ref="合同/A公司.pdf#p7">每月五日前付三万……</material>
Searched: folder:合同, files, memory, chats. By name only: conn:drive. Not searched: 2 private chats; folder:手册 (took longer than 1 second). Still reading 312 files in folder:手册.
```

  回执里的名字就是 `in` 收的名字，照抄就能点名；哪一句没有内容就不写哪一句。`note` 接在日期后面：`user's words`、`agent's words`、`summary, not a quote`、`source changed`、`later changed to … [k…]`，几样用 `; ` 隔开。一条都没有：`nothing found in folder:合同, files; try other words or another language`，回执照给。理由：模型看得出是真没有，还是没搜到那儿，才知道下一步该换词、点名还是等。

**为什么**：两样一起找、只看名次合并，是几家公开做法共同的一条（https://www.anthropic.com/engineering/contextual-retrieval ，前 20 条失败率 5.7% 到 2.9%）。没做固定的多步流水线：让 agent 自己多搜几轮就能到九成以上（https://arxiv.org/abs/2602.23368 ），要紧的是搜得快、说得清没搜到什么。**套用还是自己写**：约 420 行。

**怎么测**（`find_look.rs`）：正常 `works_by_meaning_with_nothing_configured`、`receipt_names_every_place`；出错 `nothing_close_says_nothing`、`level_changed_later_counts_at_once`；断电不涉及：搜不写库；不许误伤 `slow_source_does_not_hold_the_others`、`weak_match_with_a_shared_word_is_kept`、`local_only_hits_are_counted_not_shown`。

## 6 谁能搜什么 {#find-6}

**做完是什么样**：子 agent、岗位、别人的聊天，看得到的永远不比给它的多；越了界会说怎么放开。

**怎么做**

```rust
// agent-runner/src/find/who.rs
pub fn who(core: &Core, session: Option<&SessionId>) -> Result<Who, ApiError>;                      // None = 你自己在命令行、网页上搜
pub struct Who { pub session: Option<SessionId>, pub lists: Vec<Vec<String>> /* 每一层岗位的名单，空 = 不限 */, pub project: Option<PathBuf>, pub other: Opener, pub hide: Vec<PathBuf>, pub private_teams: Vec<String>, pub max: Sens }  // 实现 Default：你本人、什么都不限（max 是最高那级），测试从它改起
pub enum Seen { Yes, Named /* 点名才搜 */, No(Blocked) }
impl Who { pub fn sees(&self, s: &SourceInfo) -> Seen; pub fn sees_session(&self, rd: &Reader, session: &SessionId) -> Result<bool, DbError>; }
```

- K-20 **能看哪些，只在 `find::who` 一处算**，从会话的标签和库里取；工具参数里没有“我是谁”，多写的键照 R-22 回 `bad_request`。几条同时成立的取交集：

| 谁开的会话 | 能搜 |
|---|---|
| 你本人（终端、网页、你配对的手机） | 你的全部；`private` 团队的要在 `in` 里点名（`memory.md` N-35）；别的项目的记忆、旧对话搜得到，每条标项目，绑了别的项目的文件夹不算 |
| 岗位 | 它的 `memory` 名单（`AgentSpec.memory`，默认 `["agent:<自己>", "project", "team"]`，`memory.md` N-90）。除了记忆的范围，多认 `folder:<名>`、`files`、`web`、`conn:<名>`、`source:<名>`；`project` 就是这个项目的记忆、旧对话、`files`、绑了它的文件夹、在这里读过的网页 |
| 子 agent | 上一级能搜的，和自己名单的交集；没有名单就和上一级一样 |
| `reader` 角色 | 没有 `lookup`：它专读外面的脏东西，不能让里面的话指使它翻你的资料 |
| 配对进来的别人（家人、同事） | 他自己开的聊天、派的任务和它们的交付物（逐条问 `channel::sees`，`connect.md` C-127），在他的会话里读过的网页，这个项目的 `files` 和绑了它的文件夹；只有普通级；记忆只有在他的聊天里记下的（`memory.md` N-100）。你的记忆、没绑项目的文件夹、连着的服务一概没有。电脑上写过 `--allow see-all` 的，照你本人的给，级别仍不过他的 `max_data` |
| 群 | 不管谁在说话，只有这个群自己的聊天和在这里记下的记忆（`memory.md` N-100）、在这个群里派的任务、读过的网页；群配了 `--as <岗位>` 的照岗位，再和上一条取交集；`--allow see-all` 才放开 |

  - 会话是谁开的，问 `channel::opener(rd, 会话)`，答 `Owner`、`Person(Peer)`、`Group(Peer)`，派下去的任务沿 `root:` 往上找到最初那个聊天。第 4 批以前没有渠道，都答 `Owner`。
  - 你在 `[workspace."<这里>"] hide` 里藏起来的，在这里一律不给，回执也不提有几条。
  - 写了 `memory:off` 的对话（`memory.md` 2.4；只停记的照搜）没有 `memory`、`chats` 两路，由这两路自己答：`memory is off for this chat`。
  - 点了名又不许的，不悄悄给空结果：`blocked: search folder:合同 | rule: this agent's memory scope | to allow: openagent agent edit analyst --set memory+=folder:合同`；别人的聊天点了别的项目、团队是 `blocked: search project:globex | rule: only what this person started | to allow: openagent channel pair <地址> --allow see-all`。名字根本没有的：`no source called "合同2"; you can search: folder:合同, files, memory`，只列他看得到的。别人的聊天点了一个他看不到的文件夹、连接，也照“没有这个名字”回：名字本身就是你的事。
  - 名单里写错的名字，建岗位、改岗位时当场报，列出有哪些（`team.md`）。
  - 理由：模型能填的东西，就能被一段网页里的话骗着填；规矩只写一处，子 agent、岗位、别人的聊天才不会各漏一条。别人问“列最近的合同”，用的是你的资料（C-127 的同一条道理）。
- K-22 **外部 agent**（Claude Code、Codex、ACP）：开工前由材料包替它搜一次（`find::for_step`）：拿这一步的说明当问句，范围照这个任务，不含点名才搜的，最多 5 条、1500 token（字节数除以 4），放进材料包的 `Found for this step` 一段；对方收不了的级别照 `route.md` M-98 滤掉，写明少给了几条。没有命中就没有这一段；搜超时、出错也不挡开工。它要再搜，用给它起的那个只管本会话的 MCP（P15-C40）里的 `lookup`。理由：“每个 agent 都要有”，它们也算；开工前就给，不指望它想起来去搜。

**为什么**：公开的检索评测都不管权限，可这里漏一条，旧对话、记忆、别的项目就从检索里出去了，所以单独一个文件、单独一组测试。**套用还是自己写**：约 130 行。

**怎么测**（`find_who.rs`）：正常 `someone_else_finds_only_what_they_started`、`a_group_finds_only_its_own`；出错 `who_comes_from_the_session_not_the_arguments`、`sub_agent_never_sees_more_than_its_parent`；断电不涉及：不写库；不许误伤 `post_may_be_given_a_folder`、`someone_you_trust_can_see_all`。

## 7 工具和命令 {#find-7}

**做完是什么样**：模型只用记一个工具；你在命令行里敲的是同一套。

**怎么做**

- K-25 工具 `lookup`，默认清单带着，报 `ReadOnly`、`Shared`（可以并行叫），说明不超过 150 token、连参数表不超过 350：

| 参数 | 怎么用 |
|---|---|
| `query` | 一句，或 1 到 4 种说法、几种语言。超过 4 个：`at most 4 queries at once` |
| `in` | 只搜哪几路，名字照回执；`memory:decision` 这种能带种类；`project:<名>`、`team:<名>` = 只要那个项目、那个团队的，可以和来源一起写，等于这一次再加一层名单（K-20；绑了别的项目的文件夹照旧只在它自己的项目里）。不写 = 能搜的里面不用点名的那几路 |
| `after` `before` | `2026-01-01`，照本机时区：`after` 从那天零点算起（含那天），`before` 到那天零点为止（不含那天）；写错：`"after" must look like 2026-01-31` |
| `limit` `skip` | 默认 8，最多 20；往下翻 |
| `open` `around` | 打开一条，给那一页（节、轮）和前后各 `around` 个（默认 1，最多 3）；`links` 一条一行写在末尾：`<怎么连着> -> <引用> <标题>`；一共不超过 16 KB，先保证那一页，截断处写 `[cut; open <下一个引用> for more]` |

  - 只写 `in`、不写 `query`：从新到旧列。`query` 和 `open` 都写了：`use either query or open`；三样都没写：`give a query, a place to list ("in"), or something to open`。
  - 搜都在 Gateway 里做，工具只发命令；Gateway 没开就照约定 3.1 节自动拉起来。
  - `index = true` 的，那一页和邻居从索引里按 `at` 拼（`pointer = true` 的现问 `pieces`），不用各写一遍；`index = false` 的叫它的 `open`。引用里没写 `#` 的从头给。
  - `open` 也过第 6 节和 K-19。东西不在了：`合同/A公司.pdf is gone`；抹掉的旧对话照 `memory.md` N-44。
  - 说明里写明：代码和逐字的用 `grep`，上网用 `search`，答的时候写出引用和原句；要交的文件里写成脚注：`[^d1]: 合同/A公司.pdf#p7 "每月五日前付三万"`（`verify.md` V-31 照它核）。
  - 谁有：默认清单、`planner`、`worker`、`reviewer`、`researcher`、只读预设都有；`reader` 没有。原来 `memory` 工具的“搜、打开”并到这里，它只剩记、改、忘、项目。理由：对模型只露一个工具，不用想“这事在记忆里还是在文件里”；只读，才敢给每个角色。
- K-26 命令对象 `find`，`FindCmd::{Look, Open, Status, FolderAdd, FolderList, FolderRemove, ModelGet, Rebuild}`，三种走法照约定第 7 节。`Status`、`FolderList` 走 `Look` 那一档，别的走 `Slow`。理由：人、网页、agent 走同一套，去重、鉴权、待办只写一遍。

```text
openagent lookup "押金多久退" [--in folder:合同] [--after 2026-01-01] [--limit 8] [--json]
openagent lookup open 合同/A公司.pdf#p7 [--around 1]
openagent lookup folder add ~/Documents/合同 [--name 合同] [--level private] [--project acme] | list | remove 合同
openagent lookup status | model get [--from <文件>] | rebuild [<来源>]
```

  - `openagent memory search`、`openagent memory open` 还在，等于 `openagent lookup --in memory,chats`、`openagent lookup open`。查词正好是 `open folder status model rebuild` 的，前面加 `--`。
  - 会话发来的：`Look Open Status FolderList Rebuild` 直接做；`FolderAdd` 指的目录它自己读得到就直接做，读不到变待办；`FolderRemove`、`ModelGet` 变待办。
  - `status` 一路一行：名字、几份、读好几份、按意思找补到几成、为什么停着；第一行是 `meaning: on (<模型>)`、`meaning: off (no model)`；`<模型>` 是 `model.toml` 里 `id` 的 `@` 前面那段，例如 `bekko-a8m`。`rebuild` 删掉那一路的索引文件，马上重读。
- K-35 **不往对话、材料包里自动塞文档**，系统提示只多一行：`You can search with lookup: folder:合同, folder:手册, files, memory, chats. By name only: conn:drive.`，由 `find::line(app, want)` 出（对话自己的进程里也叫得动：只看配置和标签，不开库），`App::plan` 接在 `# Tools` 一节末尾（`base.md` B-230），名字排好序，不写有几份。一路都没有就没有这一行。自动带的仍只有记忆（`memory.md` N-19 的 5 条、600 token）。理由：省 token；份数一变，固定开头就变，缓存白做（`route.md` M-106）。

**套用还是自己写**：工具、命令、命令行约 300 行。

**怎么测**（`tool_lookup.rs`、`crates/agent-cli/tests/cmd_lookup.rs`）：正常 `open_gives_the_page_and_its_neighbours`、`every_lookup_command_runs`；出错 `wrong_arguments_say_what_to_write`、`same_path_in_two_places_asks_which`；断电不涉及；不许误伤 `lookup_reads_only`。

## 8 几路来源 {#find-8}

**做完是什么样**：指一个文件夹就能问里面的事；项目里的文档、读过的网页、连着的服务也搜得到；忘掉、收回的一处都不剩。

**怎么做**

### 8.1 你指的文件夹 {#find-8-1}

- K-27 `openagent lookup folder add`，写进 `config.toml` 的 `[[find.folder]]`：`path`、`name`（没写就用最后一段目录名）、`level`、`project`。代码在 `find/folder.rs`：`sources(core, here) -> Vec<Arc<dyn FindSource>>`（每个文件夹一路；这个项目和 90 天里搜过的项目各一路 `files`），`add(core, AddFolder { path, name, level, project })`、`remove(core, name)`、`list(core)`，后三个都回要打印的话 `Result<Vec<String>, ApiError>`。名字 1 到 32 个字，不许 `/ : # , "` 和换行；重名：`folder "合同" is already /a/合同; give this one another name with --name`。
  - **读什么**：文字、代码、CSV、网页直接读（开头 8 KB 没有空字节，是 UTF-8 或 GBK）；PDF、Word、PPT、Excel 用文档包的 `doc_read`（`tools.md` T-67），经 `run_once` 起，断网、只读这一份，环境照这台机器默认的那种。
  - **不读**：`hide` 里的、收回的、`.gitignore` 写着的、点开头的、超过 50 MB 的。
  - **链接**：只读真实路径还在这个文件夹里的普通文件。先取真实路径再打开，读完再取一次，不一样就扔掉这一次。指到外面的不读，`folder list` 写 `skipped 3 links that point outside`。理由：读文件夹的是隔离外的主程序，陌生仓库里放一个指向 `~/.ssh` 的链接，密钥就进了索引，再被隔离里的会话搜出来。
  - CSV 超过 200 行的只收表头和前 200 行，`folder list` 写 `first 200 rows only: 流水.csv`；大表格靠搜没用，要算用数据包。
  - `folder list` 每个文件夹写多少个文件、读好几个、哪些读不了：`12 files need the docs pack: openagent pack enable docs`；开了包，下一遍自己补上。
  - 级别取 `[[data]]` 和 `--level` 里高的，搜时现算（K-19）；写了 `project` 的只在那个项目里。
  - `folder remove` 去掉那一段配置、删掉那个索引文件；断在两步之间，后台下一遍见到没有配置的索引文件就删。你的文件不动。`memory forget` 不管这里的：文件是你的，删了文件就没了。

### 8.2 项目里的文档 {#find-8-2}

- K-28 `files` 不用配：在一个项目里第一次 `lookup` 时才开始读，只收 `.md .txt .rst .html .csv .pdf .docx .pptx .xlsx`，代码不收。`.gitignore`、`hide`、链接、CSV、50 MB 的规矩照 K-27。最多 2000 份、合计 200 MB 原文件，超了先收新改的，回执写 `files: the newest 2000 of 5140 documents`。`[find] files = false` 关掉。项目 90 天没人搜，删掉它的索引文件，再用时重读。家目录、`/`、临时目录不算项目（`memory.md` N-54），没有这一路。理由：“这个项目的文档”不该还要手动加；没搜过的项目一个字都不读。代码用 `grep` 就好，二期再加代码这一路。

### 8.3 读过的网页 {#find-8-3}

- K-29 `web`：后台扫会话日志那一趟（`memory.md` N-42）顺手收 `Source` 记录（`tools.md` T-29），只收状态 `Ok`、`text` 有 `blob:` 的。`pointer = true`：只存切好的词、向量、指针，正文命中了从 `blob:` 现取现切；内容没了的标 `source gone`、去掉。同一个网址（`final_url`）只留最新一次；`at_ms` 是读它的时刻；从原会话对应结果继承完整标记，含 `external` 和 `credential`。同文复用按 K-14 合并。`memory:off` 的会话不收；会话删了、这句抹了，没有别的会话再读过它的就跟着删。断在扫到一半：和旧对话同一个位置记号，重来不多不少。理由：读过的不用再上网找一遍；日志只扫一遍，不另起一趟。

### 8.4 外面的来源 {#find-8-4}

- K-30 连接文件加一段：

```toml
[find]
tool = "search_files"                                # 借它的一个只读工具；HTTP 的也能直接写 path、query（connect.md C-10）
args = { q = "{{args.query}}", pageSize = "{{args.limit}}" }
items = "files"                                      # 列表在结果的哪里；空 = 整个就是
id = "id"
title = "name"
text = "snippet"                                     # 可省
time = "modifiedTime"                                # 可省
open = { tool = "read_file", args = { id = "{{args.id}}" }, text = "content" }
always = false                                       # 真 = 不点名也每次一起搜
```

  - MCP 服务自己有 `search`、`fetch` 两个工具、形状照 OpenAI 约定的（`results[{id, title, url}]`，https://developers.openai.com/api/docs/mcp ），写一个空的 `[find]` 就行。
  - 借的工具必须判得出是读的（`act.md` P-9、C-39），不是就这一路不能用：`[find] tool "send_mail" can change things; pick a read-only one`。
  - **问句先过 `labels::fits`**，拿会话现在的级别比连接的 `max_data`：对方收不了就一个请求都不发，写进 `Not searched`。也过总停和登录状态：`conn:drive (login needed: openagent connect login drive)`。
  - `query` 给了几种说法，一次一句，最多发 2 句。回来的一律 `external`，级别照连接的 `level`；正文不存本机，`open` 时再去要。
  - 默认不跟着每次搜，要在 `in` 里点名或写 `always = true`。官方模板里能搜的都写好 `[find]`，`connect test` 顺手搜一次 `test`；搜不成只多打一行原因，连接照算通。
  - **没有现成的读工具，就直接写 `path`、`query`。** 只发 `GET`，地址、登录照这个连接的 `[http]`，不进模型的工具单。GitHub 搜议题、Slack 搜消息、打开网盘里的文档都这样写，P15-K11 照抄。理由：模板里没有这几样工具（P15-T23、P15-T24 只交主要的读写，网盘的下载、导出都是存成文件）；为了搜再各加一个，模型的单子上就多几行没人叫的。

```toml
# github.toml
[find]
path = "/search/issues"
query = { q = "{{args.query}} involves:@me", per_page = "{{args.limit}}" }  # 不写后半句，搜的是全 GitHub 的公开议题；要搜整个组织，自己的连接文件里换成 org:acme
items = "items"
id = "url"
title = "title"
text = "body"
time = "updated_at"
open = { url = "{{args.id}}", text = "body" }
# google.toml
[find]
tool = "drive_search"
args = { q = "fullText contains '{{args.query}}' and trashed = false", max = "{{args.limit}}" }  # 不写后半句，回收站里的也搜出来
items = "files"
id = "id"
title = "name"
time = "modifiedTime"
open = { path = "/drive/v3/files/{{args.id}}/export", query = { mimeType = "text/plain" } }  # 没写 text = 整个回应就是正文
# slack.toml
[find]
path = "/search.messages"
query = { query = "{{args.query}}", count = "{{args.limit}}" }
items = "messages.matches"
id = { channel = "channel.id", ts = "ts" }
title = "channel.name"
text = "text"
time = "ts"
open = { path = "/conversations.replies", query = { channel = "{{args.id.channel}}", ts = "{{args.id.ts}}", limit = "20" }, items = "messages", text = "text", time = "ts" }
```

  - 一个字段定不了位的，`id` 写成一张小表：引用里把各段按网址编码、用 `/` 连起来（`conn:slack/C01/1700000000.000100`），`open` 时拆回 `{{args.id.<名>}}`。`time` 认 RFC 3339，也认从 1970 年起的秒数。
  - 占位符写在单引号里的（网盘的搜法），问句里的 `'`、`\` 前面先加 `\`：不加，问一句 `what's due` 就成了坏语法，整路没了。
  - 网盘里只有 Google 自己的文档导得出文字；打开别的（PDF、图片）回对方的原话，要用 `google__drive_download` 存下来再读。
  - `open` 写 `url` 的，只拿那个网址的路径和查询，主机还是 `base` 的（和 `connect.md` C-225 翻页一个道理）：结果里写着别的地方，登录也带不过去。`open` 写了 `items` 的是一串，逐条取 `text`，照 `time` 从早到晚接起来。Slack 用 `conversations.replies` 打开：那条是线程开头的，给整串；不是的，给它自己。频道的记录（`conversations.history`）里没有线程里的话，拿它打开，搜到的那条反而不在里头；要看频道里前后说了什么，叫 `slack__history`。
  - 对方不让这把钥匙搜的，原话写进 `Not searched`，`[cannot] read` 有话的接在后面。Slack 的搜索只认你本人的令牌，机器人的回 `not_allowed_token_type`。要搜消息，拿自己的令牌另写一份连接：`use = "connectors/slack"`、`[auth] key = { secret = "slack-me" }`、`[account] bot = false`；密钥名不换，用的还是机器人那把；`bot` 不改，你自己说的话会算成它说的（`connect.md` C-235）。
  - 三家的写法 2026-12-24 对着官方文档核过：网盘的 `fullText contains` 和 `\'`、`\\` 两种转义（https://developers.google.com/workspace/drive/api/guides/search-files ）、GitHub 的 `/search/issues`（https://docs.github.com/en/rest/search/search ）、Slack 的 `search.messages` 和 `conversations.replies`（https://docs.slack.dev/reference/methods/search.messages ）。两件要知道：① Slack 把 `search.messages` 标成旧接口，推荐 `assistant.search.context`；先用旧的，因为它只要一个 `search:read`，新的只给带 AI 功能的应用用，六样权限分开勾。哪天旧的停了，只改 `slack.toml` 这一段。② GitHub App 代你拿的令牌（`ghu_` 开头）不许议题和 PR 一起搜，回 422。我们用的是 `gh` 的登录，不归它管；自己换成那种令牌的，在 `q` 里加 `is:issue`，对方的原话照样写进 `Not searched`。
  - 理由：问句本身也会泄露；每次都悄悄问遍连着的服务，又慢又不该。整个同步进本机留给三期：连接的 `[stream.*]` 就是一路 `index = true` 的来源。

### 8.5 记忆和旧对话 {#find-8-5}

- K-31 第 4 批各包一层成来源 `memory`、`chats`（卡在 `memory.md`）：`index = false`，表、事务、只存指针都不动，按字照 4.2 节，向量用 K-8、K-10。`Ask.kinds` 收 `memory:decision` 这种种类；没证实的 `half = true`；范围照 `Ask.who` 先滤再排；旧话后来被更正的，`note` 写 `later changed to … [k…]`；打开一条记忆，`links` 给 `memory_links` 走一步：被谁替掉、出处是哪句话。三路排在一张表里。理由：数据还在原来的事务里，断电、忘记的规矩一条不用改。

**为什么**：问合同、手册里的事，`grep` 读不了 PDF，换个说法也搜不到；整份塞进对话又太贵。

**现有代码**：没有。**套用还是自己写**：走文件夹用 `ignore`，读文档用文档包；文件夹和项目文档约 280 行，网页约 80 行，外面的来源约 260 行。

**怎么测**（`find_folder.rs`、`os_find_folder.rs`、`crash_find_folder.rs`、`find_web.rs`、`find_outside.rs`）：正常 `folder_becomes_searchable`、`project_documents_need_no_setup`、`empty_find_table_fits_search_and_fetch`；出错 `link_out_of_the_folder_is_not_read`、`private_question_never_leaves_for_an_outside_source`；断电 `cut_while_reading_a_file`、`cut_while_collecting_pages`；不许误伤 `without_the_docs_pack_the_rest_still_works`、`first_read_of_a_big_folder_does_not_slow_chat`、`link_inside_the_folder_is_read`。

## 9 挑工具、重排、怎么证明 {#find-9}

**做完是什么样**：说中文，说明是英文的工具也挑得到；每次改动检索，都有 120 道题当场说好坏。

**怎么做**

- K-32 **工具和技能也按意思排**：有模型时，`pick::rank` 把按字排好的名单交给 `fuse::with_meaning`：问句和每个说明（`名字 — 说明`）算余弦，过 `floor` 的排成第二个名单，照 K-16 合并；不等到 41 个候选。说明的向量存 `tool-vectors.json`（int8，按说明的哈希和模型编号认）。取不到向量，就是按字那份原样。有模型时，`find_tool` 找不到不再说 `try English words`；没有模型的照说。理由：说中文、工具说明是英文，十个工具也会挑不到。
- K-33 **重排**，默认没有：`[media.<名>] do = "rerank"`，`[find] rerank = "<名>"`。合并后取前 30 条，`POST <base_url>/rerank {model, query, documents, top_n: 30}`，读 `results[{index, relevance_score}]`。800 毫秒没回来、出错、条数或编号对不上，就用原来的次序，一个字节不差，记一行诊断。问句和每一段先过 `labels::fits`：收不了的不发，留在原来的名次上。花费照 `route.md` M-141。不随程序带重排模型。理由：有用但重（https://arxiv.org/html/2304.03679 ，再加 3 个点）：好的 600 MB 上下，CPU 上慢；有显卡或有服务的人一行配置就接上。
- K-34 **题集** `evals/find/`：`docs.jsonl` 约 60 份自己写的中英文文档，一行一份 `{name, project, title, date, text}`；`questions.jsonl` 120 问：同词 20、换说法 30、跨语言 20、编号金额路径 15、带时间 10、更正过 5、没有答案 20，每题写明答案在哪份哪一句；`baseline.json` 逐题的结果。
  - `tools/find_eval.py` 把文档写进临时主目录的两个文件夹（各绑一个项目），用真的程序、真的本机模型，经 `openagent lookup --json` 一题题问；先核实际完整返回中每条绑定项目的资料，别的项目混进来一次算一次 `leak`，即使在第 6 条以后也计。判相关性才取前 5 条，答案那句在其中算对。按资料绑定核，不把本人可跨项目使用的旧话判作目录越界。一次打出五行对照：只按字、只按意思、两样、两样去掉段落头、加重排（没配就写 `-`）。前四种靠环境变量 `OA_FIND_ONLY=words|meaning|nohead`，只在开了 `testkit` 特性时认；另有一种 `cos` 给算两条线用：只按意思、不过线，`note` 写 `cos 0.4123`。
  - **过线**：总体不低于 90%，换说法 80%，跨语言 75%，没答案的误报不超过 10%，`leak` 0 次，两样比只按字高 5 个百分点以上。总体和增益均以有答案的 100 题为分母，增益按两种方法实际答对数之差判，正好 5 点达线，打印舍入不参与。20 题无答案另判误报。第一次量完把线定死，以后只许往上改。
  - **默认是哪样，门就守哪样。** 脚本在一个空的主目录里问 `openagent config get find.model`；五行都在写明 `model = "builtin"` 的主目录里跑，默认关着也量得出。
    - 默认是 `builtin`：上面几条都要过。只差“高 5 个百分点”那条的，退出码 1，写 `meaning adds only 3 points: set [find] model = "off"`。
    - 默认是 `off`：只看只按字那一行：同词、编号金额路径、带时间三类合起来不低于 90%，没答案的误报不超过 10%，`leak` 0 次。换说法、跨语言、高几个百分点只打印，不挡。
    - 和 `baseline.json` 逐题比的，也是默认用的那一行。
    - 理由：题集是用来决定开还是关的；照 K-5 关掉以后还按开着的线守，这道门就永远过不去。
  - **出题的规矩由脚本查**：换说法的题和答案那句相同的双字不许超过 1 个；答案那句真的在文档里；每类的题数对得上。理由：照抄原词的题，只按字也满分，什么都证明不了。
  - 碰到 `find/`、`pick/`、`evals/find/` 的 PR 必跑：和 `baseline.json` 逐题比，净掉超过 2 题、或 `leak` 不是 0 就红，点名是哪几题（基线还是空的，只看过线）；改基线要在同一个 PR 里写 `why`。没碰的直接过，写 `find: not touched`。它是 `gate` 里的一步，不新加必过的名字。理由：本机模型结果固定、不联网、不花钱，每个改动当场看得到好坏。
- K-36 **有意不做**：图检索库、看图检索的模型、专用向量库、另调模型改写问句、让模型给每段写语境、自动塞文档。所以搜一次、建一遍索引，聊天模型被叫 0 次。要翻案：在 K-34 的题集（或它的扩充）上高 5 个百分点以上，而且不多一样要你装的东西。扫描件走 OCR（`tools.md` T-68），要看图用 `view`。理由：每一样都查过公开数，单机上不划算（图检索在普通事实题上低 13.4%，https://arxiv.org/abs/2506.05690 ；单独改写问句最多打平，https://arxiv.org/abs/2609.05637 ；看图的模型要 10 到 30 亿参数，https://arxiv.org/html/2601.08620v2 ）；写下翻案的条件，免得以后凭感觉加。

**套用还是自己写**：重排约 60 行，挑工具那几行约 60 行，`find_eval.py` 约 260 行，另有约 1500 行题。

**怎么测**（`find_rerank.rs`、`tools/tests/test_find_eval.py`）：正常 `find_bank_passes_the_line`、`gate_follows_the_default`、`english_descriptions_are_found_from_chinese`、`nothing_rewrites_the_question`；出错 `question_bank_is_honest`、`two_lost_questions_are_let_through_and_three_are_not`；断电不涉及；不许误伤 `rerank_down_keeps_the_order`、`changes_elsewhere_are_not_held`。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 只靠意思找到、又不够像的不给（K-17） | 拿不相干的当答案 | 说法差得很远、其实相关的 | 开；有一个词对上就不看线 | 换个说法再搜；`in` 点那一路、不写 `query`，从新到旧列 | `weak_match_with_a_shared_word_is_kept` |
| 一份 3 条、一路 5 条、一次 8 条、8 KB（K-18） | 一份长手册占满 | 就想看同一份里的很多处 | 开 | `in` 只点一路就不限 5 条；`limit` 到 20；`skip` 翻页；`open` 看整页 | `naming_one_source_lifts_the_share` |
| 岗位只搜名单里的（K-20） | 岗位翻你别处的资料 | 活要用到别处的 | 自己的记忆加这个项目的全部 | `openagent agent edit <名> --set memory+=folder:合同` | `post_may_be_given_a_folder` |
| 别人的聊天和群只搜自己的（K-20） | 家人、同事、群友问出你的合同 | 你信得过的人 | 不是你本人的都是 | 电脑上 `openagent channel pair <地址> --allow see-all`，或 `--as <岗位>` | `someone_you_trust_can_see_all` |
| 指到文件夹外面的链接不读（K-27） | 陌生仓库借一个链接把 `~/.ssh` 读进索引 | 你自己用链接把两个目录接起来的 | 只拦指到外面的 | 把那个目录也 `folder add` 一次 | `link_inside_the_folder_is_read` |
| 单份 50 MB、CSV 前 200 行（K-27） | 一个日志、一张流水把索引撑爆 | 大文件里真有要找的 | 开，`folder list` 写明停在哪 | 拆开；大表格用数据包算 | `long_csv_says_where_it_stopped` |
| 项目文档 2000 份、200 MB（K-28） | 在大仓库里问一句，后台读上一整天 | 文档真有这么多的项目 | 先收新改的，回执写明 | 把那个目录 `folder add` 进来，文件夹不限份数 | `newest_documents_come_first_when_there_are_too_many` |
| 外面的服务要点名（K-30） | 每句问话都悄悄发给连着的服务 | 天天要查网盘的人 | 开 | 连接文件里 `[find] always = true` | `always_source_is_asked_every_time` |
| `local_only` 的先只报数（K-23） | 随手搜个词，整个对话就断网 | 就是要看那一份的 | 开 | `in` 里点名那一路 | `local_only_hits_are_counted_not_shown` |
| 一次搜 1 秒，点了名的 5 秒（K-15） | 一路卡住，整次没结果 | 慢的服务 | 开，没赶上的写明 | `in` 里点那一路再搜一次，等到 5 秒 | `slow_source_does_not_hold_the_others` |
| 项目目录里写的来源不认（K-3） | 克隆一个仓库就替你起了程序 | 团队共用的来源 | 开 | 写进你自己的 `config.toml`，或做成能力包 | `source_in_your_own_config_starts` |

## 要别人提供

骨架卡先放：第 2A 批（P15-G05）放 1.2、2.2、第 3 到 6 节的全部类型和空函数，`folder::{sources, add, remove, list}`、`model::get`（`find::{look, open, who, for_step, forget, line}` 答空的、`keep::{watch, catch_up}` 什么都不做）；`Doors.sources` 和 `Extra::find_source`；`FindCmd` 和 `Cmd::Find`，二十一个对象的分派接到 `find/cmd.rs`；`[find]`、`[[find.folder]]`、`[find.source.*]` 三段配置读进 `FindConfig`；`HostParts.search_line`（`base.md` B-230，填 `find::line`）；`HostParts.embedder` 和 `App` 上拿它的 `embedder()` 写全，不是空函数（和 `pool` 一样，一个进程一份，换配置不重造，除非 `[find] model` 变了）；空壳 `run_source_suite`；`setup/names.rs` 的 `TOOLS` 和默认清单加 `lookup`，`builtin()` 里登记空的 `lookup` 工具；读 `[find] model` 的那一处问 `embed::known`（先都答好）；依赖加 `rten =0.28.0`；空函数 `agent::find`（答没有这个岗位）、`channel::opener`（答 `Owner`）、`channel::sees`（答真）。CI 在断网以前跑 `python3 -I tools/make_search_model.py --out target/search-model`（按提交号进缓存；里面有什么、谁用哪一份见 K-6），设 `OA_SEARCH_MODEL` 指过去，`OA_NEED` 加 `search-model`；测试名带 `os_model` 的一组三个系统都跑。第 2B 批放 `find/outside.rs` 的空壳，第 4 批放 `find/web.rs` 的。

| 归谁 | 要什么 |
|---|---|
| B | `[find]` 几个键进名单（P15-B10）；三个角色文件照 A-41 改（P15-B16）；系统提示里放 `find::line` 那一行（B-230，由 P15-K07 改 `plan.rs`）；`setup/packs/run.rs` 的 `run_once` 由 P15-E27 写（它本来就在改这个文件里起脚本工具的那一处）：不在会话里也能跑一个包的工具 |
| P | `withdraw` 多调一次 `find::forget`（P15-P15），没确认的来源照原话报 |
| T | `pick::rank` 改调 `find::terms` 和 `fuse::with_meaning`（P15-T04、P15-T06），T-14、T-17、T-21 跟着改；P15-T28 去掉语义分 |
| M | 材料包多一段 `Found for this step`（P15-M30，K-22），裁掉的话里写 `lookup`；`trait Engine` 去掉 `recall`（P15-M32，K-4）；`[media.*]` 的 `do` 认 `rerank`（P15-M37），`embed` 用哪个条目看 `[find] model` |
| A | A-41 的 `planner` `reviewer` `researcher` 加 `lookup`；`AgentSpec.memory` 多认五种名字，写错当场报 |
| C | `channel::opener` 的做法（P15-C14）；连接文件认 `[find]`，官方模板写上（由 P15-K11 改）；给外部 agent 起的那个只管本会话的 MCP 里放 `lookup` |
| N | 资料库那一节整节挪到这里；`memory`、`chats` 各包成一路来源（K-31）；`memory` 工具只剩记、改、忘、项目；忘记时调 `find::forget` |
| V | 引用写成 `合同/A公司.pdf#p7` 的，用 `find::open` 取那一页、`net::text::locate` 核原句（V-31 旁边多一支） |
| S | 备份不带 `cache/find/`、`models/`；安装脚本两步（由 P15-K10 改），发布那张门卡写 `install/README.md` 时带上 `--no-model`；首次引导问一次要不要下模型；设置页的文件夹发 `find` 命令 |

## 要改约定

没有，都已收进约定 1.6 版。

## 拿不准

1. `rten` 跑这个模型的真实速度、内存、程序变大多少：只核对了 0.28.0 的源码（30 种运算都有）和依赖，没编译过，由试验 T19 说了算。
2. 小模型在你真实的中文资料上够不够。公开分里它最弱的是 MIRACL 中文难题（.481，大一号的 a25m 是 .541）。题集掉在“换说法”上，先换备选的那个再跑一遍（K-5）；还不够，要不要上 a25m（190 MB）由 owner 定：它得先照试验 T19 在五个平台上跑过。
3. 模型标 MIT，词表看着来自 Gemma 一系（25.6 万词、`<start_of_turn>` 这些记号），来处说不清就用备选。
4. K-34 的过线数是照公开分估的，第一次量完再定死。
5. 20 万段以上逐条算要多久没量过。真慢了，先用一位一个数的粗筛再精算，约 30 行，不换库。
6. 外面的来源要点名，模型会多走一步。看它点得对不对，再定官方网盘模板要不要写 `always = true`。

## 卡片草稿

```json
[
{"id":"P15-K01","title":"小试验 T19：本机小模型跑不跑得动、许可证清不清楚","stage":"1","tier":"strong","size":"M","owns":["tools/trial/embed/Cargo.toml","tools/trial/embed/Cargo.lock","tools/trial/embed/src/main.rs","tools/make_search_model.py"],"edits":["docs/03-adr/0032-p15-dependencies.md"],"tests":["tools/tests/test_make_search_model.py","tests/data/find/tiny/model.onnx","tests/data/find/tiny/tokens.bin","tests/data/find/tiny/model.toml","tests/data/find/tiny/LICENSE","tests/data/find/tiny/vectors.json","tests/data/find/tokens.jsonl","tests/data/find/tokens.bin","tests/data/find/vectors_real.json"],"after":["骨架1","P15-D01"],"covers":["FIND-01"],"what":"K-5 里怎么挑、K-6 的打包脚本和测试用的样本；两个候选模型在五个平台真跑一遍；造一个运算种类一样的小号模型进仓库，CI 不联网靠它"},
{"id":"P15-K09","title":"检索题集和门（先写、先红）","stage":"2A","tier":"strong","size":"M","kind":"outer","owns":["evals/find/docs.jsonl","evals/find/questions.jsonl","evals/find/baseline.json","tools/find_eval.py"],"edits":[".github/workflows/suite.yml"],"tests":["tools/tests/test_find_eval.py"],"after":["骨架2A","P15-K01","P15-D04"],"covers":["FIND-01"],"what":"K-34：60 份文档、120 问、打分、五行对照、逐题比基线、算两条线","by":["P15-K06","P15-K07"]},
{"id":"P15-K02","title":"来源的口子、登记、合并","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-std/src/find/fuse.rs","crates/agent-runner/src/find/mod.rs","crates/agent-runner/src/testkit/source_suite.rs"],"edits":["crates/agent-runner/src/extra.rs"],"tests":["find_fuse.rs","crates/agent-runner/tests/find_door.rs"],"after":["骨架2A","P15-R37"],"covers":["FIND-02"],"what":"K-2、K-3 的 Rust 那种和公共测试、K-16 到 K-18、K-32 的纯函数"},
{"id":"P15-K03","title":"切词和切段","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-std/src/find/terms.rs","crates/agent-std/src/find/chunk.rs"],"edits":[],"tests":["find_terms.rs","find_chunk.rs"],"after":["骨架2A"],"covers":["FIND-01"],"what":"`memory.md` 4.1 的切词（全仓库一份）、K-11、K-12"},
{"id":"P15-K04","title":"本机算向量","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/find/tokens.rs","crates/agent-std/src/find/embed.rs","crates/agent-std/src/find/floors.toml"],"edits":[],"tests":["find_tokens.rs","find_embed.rs","os_model_embed.rs"],"after":["骨架2A","P15-K01"],"covers":["FIND-01"],"what":"K-5 的 `builtin`、`off`，K-8 到 K-10：切 token、载入、核对、排队、放掉、int8；`floors.toml` 先放估的数","os":["linux","macos","windows"]},
{"id":"P15-K05","title":"索引文件和后台","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-runner/src/find/index.rs","crates/agent-runner/src/find/keep.rs"],"edits":["crates/agent-runner/src/parts.rs"],"tests":["find_index.rs","crash_find_index.rs"],"after":["P15-K03","P15-K04"],"covers":["FIND-01"],"what":"K-13、K-14、K-37"},
{"id":"P15-K07","title":"一起搜、谁能看、`lookup` 工具","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-runner/src/find/who.rs","crates/agent-runner/src/find/look.rs","crates/agent-runner/src/find/cmd.rs","crates/agent-runner/src/tools/lookup.rs"],"edits":["crates/agent-std/src/setup/plan.rs"],"tests":["find_who.rs","find_look.rs","tool_lookup.rs"],"after":["P15-K02","P15-K05","P15-P14"],"covers":["FIND-01"],"what":"K-15、K-19 到 K-26、K-31 要的那几样、K-35（含 `base.md` B-230 那一行）、K-36、K-38"},
{"id":"P15-K06","title":"文件夹、项目文档、`lookup` 命令行","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-runner/src/find/folder.rs","crates/agent-cli/src/cmd/lookup.rs"],"edits":["crates/agent-std/src/find/floors.toml","crates/agent-std/src/find/embed.rs","crates/agent-std/src/config/keys.rs","crates/agent-std/tests/config_keys.rs","crates/agent-runner/tests/find_look.rs","tools/make_search_model.py","docs/03-adr/0032-p15-dependencies.md","tests/data/find/tiny/model.onnx","tests/data/find/tiny/vectors.json","tests/data/find/tokens.bin"],"tests":["find_folder.rs","crash_find_folder.rs","os_find_folder.rs","crates/agent-cli/tests/cmd_lookup.rs"],"after":["P15-E27","P15-K05","P15-K07","P15-P14","P15-T07"],"covers":["FIND-01","FIND-02"],"what":"K-26 的命令行、K-27、K-28；拿题集量出两条线，照 K-5 定默认开还是关，P15-K09 的门在这张卡变绿","os":["linux","macos","windows"]},
{"id":"P15-K10","title":"模型包、官方包：下载、安装、发布","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-runner/src/find/model.rs"],"edits":["install/install.sh","install/install.ps1","install/README.md","tools/package.sh","docs/04-spec/16-ci-and-gates.md",".github/workflows/release.yml","crates/agent-cli/src/cmd/lookup.rs","crates/agent-cli/tests/cmd_lookup.rs","evals/find/baseline.json","crates/agent-runner/src/parts.rs"],"tests":["find_model.rs","tools/tests/test_install_model.py"],"after":["P15-B42","P15-K04","P15-K06","P15-K09"],"covers":["FIND-01"],"what":"K-6 的发布、K-7；`lookup model get`，`status`、`doctor` 里模型那一行；记第一份基线；官方包也进发布包、装到程序旁边（`base.md` B-182），卸载说明和规格 16 的 1.13 节跟着写上","os":["linux","macos","windows"]},
{"id":"P15-K11","title":"外面的来源：小程序和连接","stage":"2B","tier":"strong","size":"M","owns":["crates/agent-runner/src/find/outside.rs"],"edits":["crates/agent-std/src/mcp/spec.rs","crates/agent-runner/src/find/mod.rs","crates/agent-runner/src/find/look.rs","crates/agent-runner/src/connect/cmd.rs","packs/connectors/connections/google.toml","packs/connectors/connections/slack.toml","packs/connectors/connections/github.toml","packs/connectors/connections/notion.toml","packs/connectors/connections/hubspot.toml","tests/data/keys/connection.toml"],"tests":["find_outside.rs"],"after":["骨架2B","P15-C06","P15-K07","P15-T23","P15-T24","P15-T25","P15-C07"],"covers":["FIND-02"],"what":"K-3 的小程序和连接两种、K-4、K-30；五份官方模板写上 `[find]`"},
{"id":"P15-K08","title":"读过的网页","stage":"4","tier":"normal","size":"S","owns":["crates/agent-runner/src/find/web.rs"],"edits":["crates/agent-runner/src/memory/index.rs","crates/agent-runner/src/find/mod.rs"],"tests":["find_web.rs"],"after":["骨架4","P15-K07","P15-N07","P15-T08"],"covers":["FIND-02"],"what":"K-29；借 P15-N07 扫日志的那一趟"},
{"id":"P15-K12","title":"重排、你自己的向量服务","stage":"4","tier":"normal","size":"S","owns":[],"edits":["crates/agent-std/src/media.rs","crates/agent-std/src/find/embed.rs","crates/agent-std/src/setup/build.rs","crates/agent-runner/src/find/look.rs","crates/agent-std/tests/find_embed.rs"],"tests":["crates/agent-runner/tests/find_rerank.rs"],"after":["骨架4","P15-M37","P15-K07","P15-K09"],"covers":["FIND-01"],"what":"K-33；K-5 里写你自己的 `[media.*]` 条目那一种"}
]
```
