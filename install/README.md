# 安装 openagent

命令叫 `openagent`（Windows 上是 `openagent.exe`）。支持：macOS（Apple 芯片、Intel）、Linux（x64、arm64）、Windows（x64；ARM 版的 Windows 11 用系统自带的转译跑 x64 的包）。

安装脚本要用 Release 里附带的那一份（`https://github.com/123oqwe/openagent/releases/latest/download/install.sh`、`install.ps1`），不要用源码里的 `install/install.sh`：源码里那一份的下载地址是占位符，发布时才换成真实地址；直接拿源码里的去下载，脚本会停下并提示。

## 安装命令（仓库公开时一条，私有时两条）

**仓库公开，或者有镜像**

macOS、Linux：

```sh
curl -fsSL https://github.com/123oqwe/openagent/releases/latest/download/install.sh | sh
# 装指定版本：
curl -fsSL https://github.com/123oqwe/openagent/releases/latest/download/install.sh | sh -s -- --version v0.0.1
```

Windows（在 PowerShell 或 cmd 里运行）：

```powershell
powershell -ExecutionPolicy Bypass -c "irm https://github.com/123oqwe/openagent/releases/latest/download/install.ps1 | iex"
```

带参数时，在 PowerShell 窗口里运行：

```powershell
& ([scriptblock]::Create((irm https://github.com/123oqwe/openagent/releases/latest/download/install.ps1))) -Version v0.0.1
```

（`-ExecutionPolicy Bypass` 只对这一次生效，不改系统设置。）

**仓库是私有的（现在的情况）**：先用 `gh`（GitHub 命令行，要先 `gh auth login`）把本机要的包、`SHA256SUMS` 和安装脚本下到一个目录，再从这个目录装。`-p` 只下指定的文件，不加的话五个平台的包会全部下载。

```sh
# <目标>：Apple 芯片 aarch64-apple-darwin，Intel Mac x86_64-apple-darwin，
#         Linux x64 x86_64-unknown-linux-musl，Linux arm64 aarch64-unknown-linux-musl
gh release download v0.0.1 -R 123oqwe/openagent -D ./openagent-dl -p 'openagent-<目标>.tar.gz' -p SHA256SUMS -p install.sh
sh ./openagent-dl/install.sh --from ./openagent-dl
```

```powershell
gh release download v0.0.1 -R 123oqwe/openagent -D openagent-dl -p openagent-x86_64-pc-windows-msvc.zip -p SHA256SUMS -p install.ps1
powershell -ExecutionPolicy Bypass -File openagent-dl\install.ps1 -From openagent-dl
```

（`-ExecutionPolicy Bypass` 只对这一次生效：Windows 默认不许运行 `.ps1` 文件。）

**从源码装**（机器上有 Rust 工具链时，任何时候都能用）：

```sh
cargo install --locked --git https://github.com/123oqwe/openagent --tag v0.0.1 agent-cli
```

cargo 的包名是 `agent-cli`，装出来的命令是 `openagent`，放在 `~/.cargo/bin`。

## 参数

| install.sh | install.ps1 | 作用 |
|---|---|---|
| `--version <tag>` | `-Version <tag>` | 装哪个版本，默认最新的正式版 |
| `--dir <目录>` | `-Dir <目录>` | 安装目录 |
| `--from <目录>` | `-From <目录>` | 不下载，用目录里现成的包和 `SHA256SUMS` |
| `--base-url <地址>` | `-BaseUrl <地址>` | 下载地址前缀（镜像）；也可以设环境变量 `OPEN_AGENT_DOWNLOAD_BASE` |
| `--force` | `-Force` | 安装目录里已经有一个不是本程序的 `openagent`（或者是符号链接）时，照样换掉 |
| | `-NoModifyPath` | 不把安装目录加进用户的 PATH |

镜像的目录要和 GitHub Release 一样：`<前缀>/latest/download/<文件>`、`<前缀>/download/<tag>/<文件>`。装最新版时，脚本先请求 `<前缀>/latest`，按它跳转到的 `<前缀>/tag/<tag>` 定下版本，再按这个 tag 下载包和 `SHA256SUMS`；镜像不支持这个跳转时，退回用 `latest/download`，照样能装。

## 装在哪

- macOS、Linux：`~/.local/bin/openagent`。脚本不改 shell 的配置文件；这个目录不在 PATH 里时，会打印要加进 `~/.zshrc` 或 `~/.bashrc` 的那一行。
- Windows：`%LOCALAPPDATA%\Programs\open-agent\bin\openagent.exe`，并把这个目录加进当前用户的 PATH（新开的终端才看得到）。
- 都不要管理员权限，不用 `sudo`。
- 数据（配置、会话）在 `~/.open-agent`（Windows 是 `%USERPROFILE%\.open-agent`），安装和卸载都不碰它。

## 升级、卸载

- 升级：再运行一次安装命令。
- 安装目录里已经有一个叫 `openagent` 的文件时，脚本先运行它的 `--version`：输出以 `openagent ` 开头才当成旧版本换掉；否则（别的程序、跑不起来、或者是符号链接）就停下，不动它。这时用 `--dir` 换个目录，或者确认可以换掉后加 `--force`。
- Windows 上正在运行的 `openagent.exe` 也能升级：旧的会被改名成 `openagent.exe.old`，下次升级时删掉。
- 卸载：删掉 `~/.local/bin/openagent`（Windows：删掉 `openagent.exe` 和 `openagent.exe.old`，需要的话再从用户 PATH 里去掉那个目录）。`~/.open-agent` 里的数据要不要删由你决定。

## 已知限制

- 程序没有签名、没有公证。用上面的命令装不会被系统拦；从浏览器下载包再双击，macOS 和 Windows 会拦。没有签名，也就没法核对包是不是我们发的。
- 安装脚本核对的 `SHA256SUMS` 和包来自同一个发布页：只防下载坏了，防不了发布源被换（换包的人可以连 `SHA256SUMS` 一起换）。下面“手动核对校验和”也一样。
- Windows 上 `powershell -ExecutionPolicy Bypass -c "irm https://github.com/123oqwe/openagent/releases/latest/download/install.ps1 | iex"` 这种一条命令的写法，安装失败时也返回 0（只打印那一行报错；在交互窗口里用 `exit` 会把用户的窗口关掉，所以不用）。在脚本里装、要看退出码的，先下载 `install.ps1`，再用 `-File` 跑（失败时退出码 1）。
- 很精简的 Linux 容器（例如只有基础系统的镜像）可能没有根证书，下载会报证书错误：先装 `ca-certificates`（例如 `apt-get install -y ca-certificates` 或 `apk add ca-certificates`）。
- 代理：`openagent` 本身认代理的环境变量（`HTTPS_PROXY`、`HTTP_PROXY`、`ALL_PROXY`、`NO_PROXY`），不认只在操作系统设置里配的代理；在代理后面用时请设环境变量。安装脚本：`install.sh` 用 curl 或 wget 下载，同样认这些环境变量（curl 对 `http://` 地址只认小写的 `http_proxy`）；`install.ps1` 用 PowerShell 自己的下载功能，Windows PowerShell 5.1 走的是 Windows 系统设置里的代理。
- Linux 用的是静态链接（musl）的包，不挑发行版。
- Windows 10 on ARM 不支持：它只能转译 32 位的 x86 程序，跑不了 x64 的包；安装脚本会直接报错停下。ARM 版要 Windows 11。
- 很老的 Windows（没更新过的早期 Windows 10、Windows Server 2016 等）上，Windows PowerShell 5.1 可能默认不开 TLS 1.2，下载安装脚本这一步就会失败。这时打开 PowerShell 窗口，先运行 `[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072`，再在同一个窗口里运行 `irm https://github.com/123oqwe/openagent/releases/latest/download/install.ps1 | iex`（要在同一个窗口里：上面那条 `powershell -c` 的命令会开一个新进程，这个设置带不过去）。
- `latest` 只指向正式版；还没有正式版（只有预发布）时，要用 `--version <tag>` 指定。
- Phase 0 的版本（`v0.0.x`）只有 `--version`、`--help`、`doctor` 能用。

## 手动核对校验和

每个发布都带一个 `SHA256SUMS`，每行是“哈希 两个空格 文件名”。安装脚本会自动核对；想自己核对时，把包和 `SHA256SUMS` 放在同一个目录里：

```sh
# Linux
sha256sum -c --ignore-missing SHA256SUMS
# macOS
shasum -a 256 -c --ignore-missing SHA256SUMS
```

```powershell
# Windows：打印出来的哈希要和 SHA256SUMS 里那一行一样（大小写不计）
(Get-FileHash openagent-x86_64-pc-windows-msvc.zip -Algorithm SHA256).Hash
Select-String openagent-x86_64-pc-windows-msvc.zip SHA256SUMS
```
