# ADR-0023 三个系统从 Phase 0 起正式支持；发布和安装

## 1 状态

- 已定，2026-12-10。
- 生效：Phase 0 起（P0-1 的三系统 CI、`.gitattributes`、`.cargo/config.toml`；P0-6 的发布和安装；门槛 G0）。之后每个 phase 经同一条路发布。
- 依据：`docs/02-architecture.md`（下称基线）第 0 节、R0-5、第 7 节（`doctor`、Phase 0 的包、退出码）、第 14 节 G0、第 15 节 M10、第 16 节 P0 表和“发布和安装”、第 18 节、X2、X15、X21、X26、O14；N119、N121。骨架文件：`.github/workflows/release.yml`、`install/install.sh`、`install/install.ps1`、`install/README.md`、`tools/package.sh`、`.gitattributes`、`.cargo/config.toml`。
- 改了题目：原来是“Phase 1 不支持 Windows；发布目标和 musl 静态链接”。

## 2 背景

- v1.1 把 Windows 专用的代码写进了 Phase 1（Git Bash、Windows 路径的统一写法），测试却不在 Windows 上跑（OE3）。
- 路径统一写法如果写了却从来不执行，Windows 版一发出去，用大写盘符、短文件名就能绕过 deny 规则（OE3、SEC F11）。
- owner 定过发布矩阵：macOS arm64/x64、Linux x64/arm64 musl 静态、Windows x64（CF10，history `answer_03756.md`；第十六问因 openclicky 卡在 glibc 2.39 定了静态包）。
- 工厂的机器池里有 Windows 机器（consumers.md 第二节 A）。
- macOS 的 CI 分钟最贵，Windows 次之（research-rust.md 4.5.1）。
- owner 12-10 要求三个系统都正式支持、Phase 0 写完就能用一条命令装上（R0-5；仓库私有时做不到一条，是两条，见第 3 节第 7 条）。查下来原来没做到：Phase 0 的程序一运行就 panic，发布包排在 Phase 2，哪个 phase 都没有安装命令，Windows 在 Phase 1 不支持（N119）。
- owner 这台机器上 `agent` 已经是别家工具的命令（`~/.local/bin`）。

## 3 决定

原来的决定是“Phase 1 不支持 Windows，三个系统每个 PR 只 `cargo check`；发布包排在 Phase 2 第 13 步，Windows x64 标预览”（D11、N57、P2-C、P2-5、O14）。owner 12-10 改了要求，下面是现在的决定（R0-5、N119、N121）；原来的为什么改，见第 6 节最后一条。

1. 三个系统从 Phase 0 起正式支持（R0-5）：
   - Phase 0 的 6 个 PR 全部合并后，macOS（arm64、x64）、Linux（x64、arm64）、Windows（x64）上各照 `install/README.md` 装上 `openagent`（仓库公开时一条命令；私有时两条：先 `gh release download`，再 `install.sh --from <目录>`），`--version`、`--help`、`doctor` 都以 0 退出。
   - 之后每个 phase 的功能都经这同一条路发出去，不另搭一套。第 13 步成了空号；P2-5 只加 `--agent`、`--request-id`、`--pack`。
   - 范围管的是 `openagent` 这个程序：Phase 0–2 的功能在三个系统上不退化。Phase 3 新增的四个包只承诺 Linux（见 ADR-0018）。
2. 命令改名 `openagent`。
   - 不改的：包名 `agent-*`、全局目录 `~/.open-agent`、环境变量 `OPEN_AGENT_*`、Phase 2 的 `agent` 工具和 `--agent` 选项。
   - 理由：owner 这台机器上 `agent` 已经是别家工具的命令（在 `~/.local/bin`），照原名装会把它盖掉。
3. Phase 0 的程序能做什么（第 7 节）：
   - 交付的骨架里就是真实现的：`--version`、`--help`、`doctor`、参数解析（`args::parse`）、退出码的数字（`Exit::code`）、入口的分派（`main.rs`）。
   - 其余命令（对话、`list`、`sessions`）在 Phase 1 对应的卡合并之前不许 panic：打印固定的一行英文 `openagent: this command is not available in this build yet (available: --version, --help, doctor)`，退出码 1。骨架里 `run::main` 就是这个函数体，Phase 1 的卡整个替换（X15）。
   - `openagent --version` 输出一行 `openagent <版本号> (<系统> <CPU>[, <提交>])`。
4. `doctor`（第 7 节）：只查这台机器具不具备跑起来的条件，不联网、不花钱；退出码只回答“装得对不对”，不回答“配没配好”。
   - Phase 0 查四样，名字和顺序固定：`version`、`home`、`sessions`、`shell`；永远排在最前，后面各 phase 加的接在后面。
   - 每样一行 `ok|warn|fail <名字>: <说明>`；`--json` 输出 `{"v":1,"ok":<布尔>,"checks":[{"name":"<名字>","status":"ok|warn|fail","detail":"<说明>"}]}`，`checks` 同序。有 `fail` 退出码 1，否则 0。
   - `home`、`sessions`：Unix 上目录已经存在、别的用户能进的报 `warn`（G16）；锁的检查另开第二个句柄，它也拿到了锁报 `warn`，原来定的是 `fail`，改的理由和已知限制见 ADR-0015。锁不互斥、同时又读不了目录属性时，报读不了属性的 `fail`（`fail` 排在两种 `warn` 前面）。
   - `shell`：配置了 `[env.local] shell` 就只查配置的那个（`doctor_config::configured_shell()`，Phase 0 是返回 `None` 的桩，Phase 1 的卡填；配置了却找不到报 `fail`，说明是 `os::CONFIGURED_SHELL_NOT_FOUND`），没配置按 STD2 的顺序找。找到了跑一次 `echo`，10 秒超时，读输出放在另一个线程；子进程的环境变量用 G11 的白名单。找不到报 `fail`。
   - Phase 1 在 `doctor_config.rs` 里加：配置、模型条目和密钥、MCP 服务、`tls`。密钥一个都没设也只报 `warn`。`fail` 只留给装坏了的情况。理由：部署冒烟每个 phase 都在没有密钥的机器上跑，要求 `doctor` 退出码 0。
5. 发布的五个包，五种机器（第 16 节 P0-6）：

| 机器 | 目标 | 链接方式 |
|---|---|---|
| `ubuntu-24.04` | `x86_64-unknown-linux-musl` | 静态 |
| `ubuntu-24.04-arm` | `aarch64-unknown-linux-musl` | 静态 |
| `macos-15` | `aarch64-apple-darwin` | 默认 |
| `macos-15-intel` | `x86_64-apple-darwin` | 默认；原生构建并执行，不经 Rosetta |
| `windows-2025` | `x86_64-pc-windows-msvc` | 静态链接 C 运行库：`.cargo/config.toml` 给这个目标加 `-C target-feature=+crt-static` |

   - 每个发布的包都在对应的机器上执行过。ARM 版 Windows 不单独出包：Windows 11 on ARM 靠系统转译跑 x64 的包；Windows 10 on ARM 跑不了，安装脚本在那里提前一行报错。
   - 产物：`openagent-<目标>.tar.gz`（Windows 是 `.zip`，里面是 `openagent.exe`），包里只有可执行文件；一份 `SHA256SUMS`；两个安装脚本也作为附件。包名不带版本号，“最新版”的地址固定。
   - 构建设置：作业里不设 `RUSTFLAGS`（它会盖掉 `.cargo/config.toml`）；设 `AWS_LC_SYS_USE_SYSTEM=0`；两个 musl 目标显式设 `CC_<目标>=musl-gcc`。TLS 库编不过时的退路见 ADR-0022。
6. `release.yml`：
   - 触发：tag `v*`、手动、每周一次定时。只有 tag 触发才建 Release；手动和定时只留作业产物。第一步查 tag 正好是 `v` 加 Cargo 里的版本号，不一致就失败。
   - 三个 action（`actions/checkout`、`actions/upload-artifact`、`actions/download-artifact`）钉到完整的提交 SHA。
   - 都是普通发布，Phase 0 的也一样；tag 里带 `-` 的才标预发布。理由：一条命令安装默认取“最新的正式发布”。
   - 占位地址：源码树里两个脚本的下载地址是占位符。工作流把上传的两个脚本里的占位地址换成本仓库的地址，换完还有占位符就失败。脚本自己见到占位符、又没给 `--base-url` 或 `--from` 时，一行报错退出。
   - 发布工作流和 PR 的部署冒烟各有一步：在 Windows 上把执行策略设成 Restricted（Windows 客户端机器的默认值），照用户的方式跑安装脚本。
7. 安装命令（仓库公开时一条，私有时两条）：
   - 公开或有镜像：`curl -fsSL <地址>/install.sh | sh`；Windows：`powershell -ExecutionPolicy Bypass -c "irm <地址>/install.ps1 | iex"`。安装脚本从发布页取，不从源码树取。地址取决于仓库放哪、公不公开，owner 定（O1）。
   - 私有仓库（现在的默认）：`gh release download -R <owner>/<repo> -D <目录>`，再 `sh <目录>/install.sh --from <目录>`。
   - 有 Rust 工具链的机器任何时候都能从源码装：`cargo install --locked --git <仓库地址> --tag <tag> agent-cli`。
8. 安装脚本 `install/install.sh`（POSIX sh）、`install/install.ps1`（PowerShell 5.1 起）：
   - 认系统和 CPU 选包 → 下载包和 `SHA256SUMS` → 核对 sha256，不对就停、不安装 → 解到安装目录 → 看 PATH → 跑一次 `openagent --version`。
   - 参数：`--version`、`--dir`、`--from`、`--base-url`（环境变量 `OPEN_AGENT_DOWNLOAD_BASE` 同义）、`--force`；PowerShell 里是 `-Version`、`-Dir`、`-From`、`-BaseUrl`、`-Force`，另有 `-NoModifyPath`（不把安装目录加进 PATH，发布工作流的冒烟用）。
   - 安装目录默认：Unix `~/.local/bin`，不改 shell 的配置文件，不在 PATH 里就打印要加的那一行；Windows `%LOCALAPPDATA%\Programs\open-agent\bin`，加进当前用户的 PATH。都不要管理员权限。
   - 不盖别人的程序：安装目录里已经有同名文件时先运行它的 `--version`，输出不是以 `openagent ` 开头就停下并说明，加 `--force` 才盖。
   - 重复运行就是升级；Windows 上正在运行的 `openagent.exe` 先改名成 `openagent.exe.old` 再放新的。卸载就是删掉那个文件，`~/.open-agent` 不动。
   - `install.ps1` 整个文件只用 ASCII；校验和解包用 .NET 自带的类，不依赖脚本模块。理由：Restricted 策略不让加载脚本模块；PowerShell 5.1 按系统代码页读不带 BOM 的脚本。
   - `OPEN_AGENT_TARGET` 只给 CI 用，现在只用在 PR 冒烟一处。
9. 打包只有一个脚本 `tools/package.sh`，发布作业和 CI 冒烟共用，保证冒烟测的就是发布用的那套格式。
10. CI（M10）：每个 PR 在 Linux、macOS、Windows 上都跑全套测试；栏杆、clippy、deny、参考模型这些只需要跑一次的检查只在 Linux 上跑；部署冒烟三个系统都跑（把测试时编出来的 `openagent` 用 `tools/package.sh` 打包 → 用 `--from` 装进临时目录 → 跑 `--version`、`doctor`，退出码都是 0；Windows 另加 Restricted 那一步）。发布构建只在 tag、手动、每周定时的时候跑。owner 定了每遍 CI 三个系统都全跑，不设省掉 macOS 的开关（O14）。
11. 版本号跟着 phase 走：Phase 0 是 `0.0.x`，Phase 1 `0.1.x`，Phase 2 `0.2.x`，Phase 3 `0.3.x`，第 23 步过了是 `1.0.0`；工作区现在是 `0.0.1`。
   - Cargo 里的版本只在为了发版的 PR 里改：G0 发的就是 `0.0.1`，过 G1 的 PR 改成 `0.1.0`，过 G2 的改成 `0.2.0`。一个 phase 中途要发修补版，由发版的那个 PR（主干卡）加补丁号。
   - 过门时打的 tag 就是发布用的 tag（`v` 加工作区版本）。`v0.1-kernel` 不再用。
12. 平台专有的写法只在 `os.rs`、`os_*.rs` 里（X26，三个文件和写法见 ADR-0021）。
13. 仓库文件的行尾（`.gitattributes`，P0-1）：`* text=auto eol=lf`，二进制另标；测试数据目录不转行尾；`.bat`、`.cmd` 用 CRLF。理由：Windows 上 git 默认把换行改成 CRLF，逐字节比对的向量、旧日志、SSE 样板会全部对不上。
14. Windows 上的具体做法各在自己的 ADR 里：
   - shell：三个系统都跑 bash，Windows 上按固定顺序找 Git 的 bash、一律用绝对路径起，找不到本地 Env 起不来。PowerShell 工具不做。见 ADR-0016。
   - 路径：三种写法、根目录在本机盘符下、`dunce`、每一段查名字。见 ADR-0016。
   - 写锁换成锁文件；目录落盘只在 Unix；改名按错误码重试；会话编号不许是保留设备名。见 ADR-0015。
   - 进程树：作业对象整组杀。环境变量白名单按系统分。见 ADR-0016。
   - 信号：Ctrl-C 等同 SIGINT，Ctrl-Break、关窗口、注销、关机等同 SIGTERM。见 ADR-0007。验收 A2 的第一段和 A6 的第二部分在进程内经命令行的库（`lib.rs`）跑，三个系统都跑；真信号的版本只在 Unix 上。理由：Windows 上没法不写 `unsafe` 给子进程发 Ctrl-C（第 7 节、N122，见 ADR-0020）。
15. 不用 dist（cargo-dist）：它的安装器下不了私有仓库的发布包；手写的发布流程只有“各系统上编、打包、算校验和、上传”四步。签名和公证现在不做（要 owner 的开发者账号和钱），公开发行之前要补。

## 4 候选

| 方案 | 是什么 | 好处 | 代价 | 为什么没选 |
|---|---|---|---|---|
| A Phase 1 就完整支持 Windows | v1.1：Git Bash、PowerShell 工具、Windows 路径统一写法都进 Phase 1，Windows 上也跑测试 | Windows 用户一开始就能用 | Phase 1 多约 4–6% 的工作（OE 估计）；Windows 上跑测试慢、贵；Phase 1–3 没有点名的 Windows 用户 | 原来没选：OE3；R2-6 本来就是“按需”。现在采用了它的大部分，而且提前到 Phase 0：Git Bash、Windows 路径处理、Windows 上每个 PR 跑全套测试；PowerShell 工具仍不做。改的理由：owner 12-10 要求三个系统都正式支持（R0-5）；原来“写了不测等于留洞”的理由，在每个 PR 都跑 Windows 全套测试、平台代码只在三个文件里之后不再成立（N119） |
| B 完全不碰 Windows | CI 不在 Windows 上编，发布不出 Windows 包 | 最省事 | 以后真要支持时才发现编不过；丢掉 owner 定过的发布矩阵 | CF10 要求恢复发布矩阵；三系统从 Phase 0 编译是保留下来的旧决定（carry-forward.md 1.7）。现在更不可能：R0-5 要 Windows 正式支持 |
| C Linux 出 glibc 动态链接包 | 用 runner 的默认工具链出包 | 构建简单 | 老系统上 glibc 版本对不上就跑不起来 | owner 第十六问因 openclicky 卡 glibc 2.39 定了静态包（CF10） |
| D 什么都不做 | 不出发布包，用户自己从源码编 | 零代码 | 工厂要一个能直接用的可执行文件（R2-7） | 违反 R2-6；现在也违反 R0-5 |
| E 用 dist（cargo-dist）出包和安装器 | 现成的发布工作流和安装脚本 | 少写发布流程 | 它的安装器默认从公开的 GitHub Release 下载，下不了私有仓库的发布包；执行模型改它生成的工作流更难 | 第 16 节 P0-6；仓库公开以后再看 |
| F x64 的 macOS 包在 arm64 的 runner 上加目标构建、经 Rosetta 验 | 少一种 runner | 省一种机器 | 发布的包里有一个没在对应的机器上执行过 | 原来是这么定的（四种 runner）；N121 改成 `macos-15-intel` 原生构建并执行 |

## 5 理由和证据

1. 写了不测的 Windows 代码比不写更危险。证据：overeng.md 第 3 条（OE3）；security.md F11（结尾的点和 `::$DATA` 没写；macOS 也不分大小写，所以大小写归一放到所有平台）。这条原来是“Phase 1 不支持 Windows”的理由；现在 Windows 每个 PR 跑全套测试，它反过来要求平台代码集中、可测（X26）。
2. Git Bash 那条路径原来在 Phase 1 等于没验证。证据：executor.md 第 1 节“其他小问题”第 3 条。现在 Windows 的 CI 每个 PR 都走这条路；Git 的 `bin\bash.exe` 是对的入口（基线第 16 节 P0-6“已经核实”）。
3. Windows 上的持久性没有官方保证。证据：research-rust.md 5.9（新建文件或改名后能不能、要不要 fsync 目录，没找到微软官方文档，未核实）；5.11（Windows 上只用 append 打开的文件加锁会失败，已核实）。现在的做法：Windows 不做目录落盘（SQLite 也不做），写成已知限制（ADR-0015）。
4. Windows 上的 MCP 夹具原来不跑。证据：research-standards.md 10.2（Windows 镜像上命令叫 `python3` 还是只有 `python`，未核实）。现在三个系统都跑，`python3`、`python` 都试（ADR-0014）。
5. CI 的价格。证据：research-rust.md 4.5.1（每分钟 Linux $0.006、Windows $0.010、macOS $0.062，已核实；Windows 约 1.7 倍、macOS 约 10.3 倍是推算）。原来按价格定 CI 形状；现在每个 PR 三个系统全套测试，价格是代价，owner 定了每遍都三个系统全跑（O14）。
6. 三系统从 Phase 0 起编译、出包按需，是之前就定的。证据：carry-forward.md 1.7（“三系统从 Phase 0 起编译”标保留）；history `answer_04013.md` 第 16 行（“Windows 适配工作量大：半成立；编译不动，适配和出包按需”）和第 58 行（这条来回过三次；本机是 Mac，Windows 上的行为都没实测）。“出包按需”已被 R0-5 推翻。
7. Linux 用 musl 静态。证据：carry-forward.md 2.3 第 1 行（CF10，出处 `answer_03756.md`、`answer_03723.md`）；history `merged_checklist_and_rounds.md` 第 187 行（用户自己的 openclicky Rust 项目卡在 glibc 2.39、没有 Intel 包）；`answer_03723.md` 第 85 行（Linux 出 musl 静态包，躲开 glibc 问题）。
8. 原来 Windows x64 只做“预览”冒烟：判断，无实证（基线 P2-5、O14）。已撤回。
9. 三个系统正式支持、Phase 0 就能装、命令改名。证据：基线 R0-5、N119（owner 12-10 的要求；`agent` 的冲突是在 owner 机器上看到的）。
10. 平台事实（`File::lock` 在 Windows 上是强制锁、`Command` 不认 `PATHEXT`、`std::env::home_dir` 读 `USERPROFILE`、SQLite 在 Windows 上不同步目录、dist 的安装器下不了私有仓库的包等）按本机的 crate 源码、Rust 1.100.1 的标准库源码和官方文档核过。证据：基线第 16 节 P0-6“已经核实”、N119。
11. Windows 默认的执行策略（Restricted）不让加载脚本模块，原来的 `irm | iex` 会在校验或解包那一步失败；经 Rosetta 验 x64 的包，发布的包里有一个没在对应的机器上执行过。证据：基线 N121。
12. runner 标签对着 GitHub 现行文档核过（`macos-15-intel` 对着 runner-images 的 README 和 GitHub 文档核过，2026-12-10），没在真的 CI 上跑过；三个 action 的提交 SHA 是用 `gh api` 查出来的。证据：基线第 16 节 P0-6。

## 6 后果

- 好的：
  - Phase 0 一合并，三个系统的用户就能装上（仓库公开时一条命令，私有时两条），之后每个 phase 经同一条路发出去。
  - Windows 上的坏改动每个 PR 都会被全套测试抓到；发布的每个包都在对应的机器上执行过。
  - 平台专有的代码集中在三个文件里，Windows 的逻辑在 macOS 和 Linux 的 CI 上也有测试（X26）。
  - 部署冒烟和发布共用 `tools/package.sh`，冒烟测的就是发布的格式。
- 坏的（代价）：
  - 每个 PR 三个系统全套测试，CI 分钟数按 Windows 约 1.7 倍、macOS 约 10.3 倍涨（推算）。
  - 发布流程、两个安装脚本要自己维护；工作流只有在真的 CI 上才验得了，P0-6 是 `strong` 卡。
  - 包没有签名和公证：从浏览器下载再双击的会被系统拦；装的人也没法核对包是不是我们发的。安装脚本核对的 `SHA256SUMS` 和包来自同一个发布页，只防下载坏了，防不了发布源被换（第 9 节）。
  - 命令名和包名不一致（`openagent` 对 `agent-*`），从源码装要写 `agent-cli`。
- 已知限制（第 16 节 P0-6，出处在括号里）：
  - Windows 上没装 Git for Windows、也没在 `[env.local] shell` 里配别的 shell 的，开不了本地会话（STD2）。
  - bash 记住的当前目录在进程重启后回到根目录（D12）。
  - Phase 1 不支持命令结束后留后台进程（D5）。
  - 中文 Windows 上有些程序往管道里写 GBK，子进程输出会成乱码（STD2）。
  - 仍要 `\\?\` 前缀的路径不能当进程的工作目录（G7）。
  - Windows 上刚建的文件断电时可能丢目录项（D2）。
  - 锁按进程算的文件系统上，“同一个会话不能被两个进程同时打开”只能尽力而为（第 7 节，见 ADR-0015）。
  - 操作系统设置里配的代理（不是环境变量）不认（5.7）。
  - 命令行参数必须是合法 UTF-8，所以 Unix 上名字不是 UTF-8 的路径没法当参数传（第 7 节）。
  - Windows 上会话的根目录和只读根必须在本机盘符下，网络共享、映射的网络盘、超长的根目录开不了本地会话（G7）。
  - Windows 上把全局目录指到共享位置是用户自己的事（G16）。
  - Windows 上 `doctor` 的 shell 检查超时只杀得掉外层的 `bin\bash.exe`，整组杀要等 Phase 1 的 `os_spawn.rs`（第 7 节）。
  - 批准和执行之间路上的目录被换成链接、落到根里的另一处，Phase 1–2 挡不住（R14）。
  - `powershell -ExecutionPolicy Bypass -c "irm <地址>/install.ps1 | iex"` 安装失败时也返回 0；脚本里要看退出码，就先下载再用 `-File` 跑。
  - 很老的 Windows（TLS 1.2 没默认开）要先手动开，`install/README.md` 里写了。
- 没核实的（进 `docs/00-assumptions.md`，Phase 0 的 CI 第一次跑就会见分晓；全文在第 16 节 P0-6）：aws-lc 在 musl 和 MSVC 上能不能编；Windows PowerShell 5.1 上的全部行为（本机只有 macOS 上的 PowerShell 7）；Restricted 那一步在 `windows-2025` 上是否真的生效；`macos-15-intel` 能不能排上；runner 的标签和计费倍率；三种 runner 的镜像都带 Python；G11 的 Windows 清单够不够（没有微软的权威清单）；`process-wrap` 在 Windows 上未公开的坑；以及那里列的其余各条。
- 对后面 phase：Phase 1–3 的功能都经这条路发布；过门的 PR 改版本号、打 tag。Phase 3 的四个包不进发布包（ADR-0018）。
- 改掉的旧决定：STD2“Windows 的 shell 照 pi：默认找 Git Bash”推到按需（N57）；发布矩阵在 v1.1 里丢了，恢复（CF10、P2-C）。
- 这一轮改掉的（先写原来的说法）：
  - D11 和 N57 原来是“Phase 1 不支持 Windows，只要求三个系统都能 `cargo check`；Git Bash、PowerShell 工具、Windows 路径归一推到 R2-6‘按需’”。现在三个系统从 Phase 0 起正式支持，PowerShell 工具不做（N119）。
  - R2-6、P2-5、P2-C、O14 原来是“发布包在 Phase 2、Windows x64 标预览、冒烟只测 `--version` 和一次不带工具的对话”。现在发布和安装是 Phase 0 的事（P0-6），Phase 2 只加 `--agent`、`--request-id`，第 13 步成了空号（N119）。（漏了 `--pack`（G9），后来由 N139 说准。）
  - M10 原来是三个系统只编译（M1、M5 的 macOS 部分每晚跑）；现在每个 PR 全套测试（N119）。
  - 命令原来叫 `agent`，现在叫 `openagent`（N119）。
  - 工作区版本原来是 `0.1.0`，现在是 `0.0.1`，版本跟着 phase 走；G1 原来打 `v0.1-kernel`，现在过门打的就是发布用的 tag。理由：`release.yml` 第一步就查 tag 等不等于 `v` 加 Cargo 里的版本，`v0.1-kernel` 过不了这一步（N119、N121）。
  - P0-6 原来是 x64 的 macOS 包在 arm64 runner 上加目标构建、runner 四种、action 只写到大版本、Windows 的一条命令是 `irm <地址>/install.ps1 | iex`、`OPEN_AGENT_TARGET` 用在两处。现在五种 runner、原生构建并执行、action 钉 SHA、一条命令带 `-ExecutionPolicy Bypass`、加 Restricted 那一步、`OPEN_AGENT_TARGET` 只剩一处（N121）。
  - `doctor` 原来“密钥变量全都没设报 `fail`”，现在只报 `warn`。理由：部署冒烟每个 phase 都在没有密钥的机器上跑，原来两条规矩撞在一起，Phase 1 一合并 CI 就红（N121）。锁检查从 `fail` 改 `warn` 见 ADR-0015。

## 7 什么时候重新考虑

- Phase 0 的 CI 第一次跑，第 16 节 P0-6“没核实的”里有一条不成立（例如 aws-lc 在某个目标上编不过：按 ADR-0022 换 ring）。
- 仓库放哪、公不公开定下来（O1）：公开以后再看 dist，再看签名和公证。
- macOS 或 Windows 的 CI 分钟数超出 owner 批的额度（O2、O14）。
- musl 静态链接下某个依赖编不过或运行出错。
- 有用户报告 `openagent` 这个名字也撞上了别的程序。
