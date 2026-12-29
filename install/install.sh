#!/bin/sh
# openagent 的安装脚本：macOS 和 Linux。Windows 用 install.ps1。
#
# 用法：
#   curl -fsSL <Release 地址>/latest/download/install.sh | sh
#   curl -fsSL <Release 地址>/latest/download/install.sh | sh -s -- --version v0.0.1
#   sh install.sh --from <放着包和 SHA256SUMS 的目录>
#
# 做的事：认系统和 CPU、选包 → 看安装目录里同名的文件是不是我们的（不是就停，除非 --force）
#   → 下载包和 SHA256SUMS（或用 --from 目录里现成的）
#   → 核对 sha256，不对就停、什么都不装 → 解包 → 原子地放进安装目录
#   → 目录不在 PATH 里就打印要加的那一行（不改任何 shell 配置文件）→ 跑一次 openagent --version。
# 重复运行就是升级。卸载：删掉安装目录里的 openagent；~/.open-agent 是数据，不动。
# 不用 sudo。任何失败都只打印一行 "error: ..." 并以非 0 退出。
#
# 只用 POSIX sh 的写法（要过 `sh -n` 和 `shellcheck -s sh`）：
# 不用 local、数组、[[ ]]、$'...' 这些 bash 才有的东西。

# 下载地址的默认前缀：GitHub Release 的格式。
#   最新版：<前缀>/latest/download/<包名>
#   指定版：<前缀>/download/<tag>/<包名>
# 仓库源码里这一行的 owner 和仓库名是占位符。发布作业把附进 Release 的那一份换成真实仓库，
# 所以用户要用 Release 里的 install.sh。还是占位符时，脚本拒绝下载（见 main）。
# 也可以用 --base-url 或环境变量 OPEN_AGENT_DOWNLOAD_BASE 指到镜像，或用 --from 从本地目录装。
DEFAULT_BASE_URL="https://github.com/OWNER/REPO/releases"

# 命令的名字（原来叫 agent，和别家工具重名，改成 openagent）。
NAME=openagent

# 整个脚本包在函数里、最后一行才调用：
# `curl | sh` 时如果下载到一半断了，sh 不会执行半截脚本。

err() {
  printf 'error: %s\n' "$1" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Install the openagent command-line program (macOS, Linux).

Usage: install.sh [options]

Options:
  --version <tag>     install this release tag (default: latest), e.g. v0.0.1
  --dir <dir>         install directory (default: ~/.local/bin)
  --from <dir>        do not download; use the package and SHA256SUMS in <dir>
  --base-url <url>    download base (default: GitHub releases of this project);
                      same as the environment variable OPEN_AGENT_DOWNLOAD_BASE
  --force             replace an existing file named openagent even if it is
                      not this program (or is a symlink)
  -h, --help          show this help
EOF
}

# 认系统和 CPU，得出目标三元组，放进变量 target。
detect_target() {
  # 环境变量 OPEN_AGENT_TARGET 可以直接指定目标。
  # 只给 CI 用（PR 的部署冒烟在 Linux 上装本机 gnu 目标的 debug 包）。README 里不写。
  if [ -n "${OPEN_AGENT_TARGET:-}" ]; then
    target=$OPEN_AGENT_TARGET
    return
  fi

  os=$(uname -s)
  cpu=$(uname -m)

  case "$cpu" in
    x86_64 | amd64) cpu=x86_64 ;;
    arm64 | aarch64) cpu=aarch64 ;;
    *) err "unsupported CPU: $cpu (supported: x86_64, arm64)" ;;
  esac

  case "$os" in
    Darwin)
      # 在 Apple 芯片的 Mac 上，如果终端跑在 Rosetta 转译下，uname -m 会说 x86_64。
      # 这时机器其实是 arm64，应该装 arm64 的包：hw.optional.arm64 为 1 就是 Apple 芯片。
      if [ "$cpu" = x86_64 ] && [ "$(sysctl -n hw.optional.arm64 2>/dev/null || true)" = 1 ]; then
        cpu=aarch64
      fi
      target="$cpu-apple-darwin"
      ;;
    Linux)
      # Linux 一律装 musl 的包：静态链接，不挑发行版和 glibc 版本。
      target="$cpu-unknown-linux-musl"
      ;;
    MINGW* | MSYS* | CYGWIN*)
      err "this is Windows; use install.ps1 instead"
      ;;
    *)
      err "unsupported OS: $os (supported: macOS, Linux)"
      ;;
  esac
}

# 下载 $1（地址）到 $2（文件）。curl 和 wget 哪个有用哪个。
# 下载工具自己的输出写进 $tmp/download.err，由 download_failed 取最后一行并进我们那一行错误里。
# wget 不加 -q：-q 会把失败原因（比如 404）也吞掉；它的进度输出只进这个文件，不显示。
download() {
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL -o "$2" "$1" 2>"$tmp/download.err"
  elif command -v wget >/dev/null 2>&1; then
    wget -O "$2" "$1" 2>"$tmp/download.err"
  else
    err "need curl or wget to download"
  fi
}

# 下载失败：只打印一行，带上地址、下载工具的报错（如果有）和提示 $2（可以为空）。
# 报错里有 404 时多提示一句私有仓库的装法（私有仓库的下载地址对未登录的请求就是 404）。
download_failed() {
  detail=$(tail -n 1 "$tmp/download.err" 2>/dev/null | tr -d '\r' || true)
  hint=$2
  case "$detail" in
    *404*) hint="$hint (private repository? download the files with 'gh release download' and use --from <dir>)" ;;
  esac
  [ -z "$detail" ] || detail=" ($detail)"
  err "download failed: $1$detail$hint"
}

# 打印最新正式版的 tag（例如 v0.0.1）；拿不到就什么都不打印。
# 做法：请求 <前缀>/latest，GitHub 会跳转到 <前缀>/tag/<tag>，从最后的地址里取 tag。
# 为什么要先取 tag：包和 SHA256SUMS 分两次下载，都用 latest/download 的话，
# 两次之间刚好发了新版，两个文件会来自不同版本。先定下 tag，两次都按这个 tag 下载。
# 镜像不一定支持这个跳转：拿不到 tag 时，调用方退回用 latest/download。
latest_tag() {
  final=""
  if command -v curl >/dev/null 2>&1; then
    final=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$base_url/latest" 2>/dev/null) || final=""
  elif command -v wget >/dev/null 2>&1; then
    # wget 跟着跳转走，-S 把每次的响应头打到 stderr；最后一个 Location 就是最终地址。
    final=$(wget -q -S --spider "$base_url/latest" 2>&1 | sed -n 's/^ *[Ll]ocation: *//p' | tail -n 1 | tr -d '\r')
  fi
  case "$final" in
    */tag/*) final=${final##*/tag/} ;;
    *) return 0 ;;
  esac
  # 只接受像 tag 的字符，别的（空、带斜杠或查询串）一律当成拿不到。
  case "$final" in
    "" | *[!A-Za-z0-9._+-]*) return 0 ;;
  esac
  printf '%s\n' "$final"
}

# 打印文件 $1 的 sha256（只有 64 位十六进制）。
sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | cut -d' ' -f1
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | cut -d' ' -f1
  else
    return 1
  fi
}

# 运行 $1 --version，打印它的输出；跑不起来就什么都不打印。最多等 5 秒。
# 不用 timeout 命令（macOS 默认没有），用纯 sh 的“看门狗”，所以各系统行为一样：
#   1. 把程序放到后台跑，输出写进临时文件；
#   2. 再在后台起一个看门狗：睡 5 秒，程序还没结束就 kill -KILL 它；
#   3. 等程序结束（自己结束或被杀），再把看门狗杀掉，读输出。
# stdin 接 /dev/null：`curl | sh` 时 stdin 是脚本本身，不能让别的程序读走。
# 看门狗的输出接到 /dev/null：它里面的 sleep 被留下时，不会占着 CI 的输出管道。
version_of() {
  : >"$tmp/version.out"
  "$1" --version </dev/null >"$tmp/version.out" 2>/dev/null &
  prog_pid=$!
  (sleep 5; kill -KILL "$prog_pid" 2>/dev/null) </dev/null >/dev/null 2>&1 &
  dog_pid=$!
  wait "$prog_pid" 2>/dev/null || true
  kill "$dog_pid" 2>/dev/null || true
  wait "$dog_pid" 2>/dev/null || true
  cat "$tmp/version.out"
}

# 安装目录里已经有 openagent（普通文件或符号链接）时，确认能不能换掉它（不覆盖别人的同名程序）：
#   - 是目录：不管 --force，都停。
#   - 是符号链接：从来不往链接指向的地方写；只有 --force 才把链接本身换掉。
#   - 是普通文件：运行它的 --version（最多等 5 秒），输出以 "openagent " 开头才算我们的，可以升级；
#     跑不起来、5 秒没结束或输出不对，算别人的程序，只有 --force 才换。
# 变量不叫 path：在 zsh 里 path 和 PATH 是绑在一起的，赋值以后 cp、rm 都找不到了。
check_existing() {
  dest="$dir/$NAME"
  if [ -d "$dest" ] && [ ! -L "$dest" ]; then
    err "$dest is a directory; remove it or pass --dir <other directory>"
  fi
  if [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    return
  fi
  [ "$force" = 1 ] && return
  if [ -L "$dest" ]; then
    err "$dest is a symlink (not replaced); pass --dir <other directory>, or --force to replace the link"
  fi
  case "$(version_of "$dest")" in
    "$NAME "*) ;;
    *) err "$dest is not this program, or it did not run ('--version' failed or took over 5s); pass --dir <other directory>, or --force to replace it" ;;
  esac
}

main() {
  set -eu
  # CDPATH 设了的话，`cd` 会多打印一行目录，弄坏下面的 $(cd ... && pwd)。
  unset CDPATH

  version=""
  dir=""
  from=""
  force=0
  base_url="${OPEN_AGENT_DOWNLOAD_BASE:-}"

  # 解析参数。每个带值的参数都要检查后面真的有值。
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --version | --dir | --from | --base-url)
        [ "$#" -ge 2 ] && [ -n "$2" ] || err "option $1 needs a value"
        case "$1" in
          --version) version=$2 ;;
          --dir) dir=$2 ;;
          --from) from=$2 ;;
          --base-url) base_url=$2 ;;
        esac
        shift 2
        ;;
      --force)
        force=1
        shift
        ;;
      -h | --help)
        usage
        exit 0
        ;;
      *)
        err "unknown option: $1 (see --help)"
        ;;
    esac
  done

  [ -n "$base_url" ] || base_url=$DEFAULT_BASE_URL
  base_url=${base_url%/}

  # 要下载、地址却还是源码里的占位符：这一份脚本不是从 Release 拿的，不知道去哪下载，停下。
  # 占位符故意拆成两段写，免得发布作业替换占位符时把这里也换掉。
  if [ -z "$from" ]; then
    case "$base_url" in
      *OWNER"/"REPO*) err "this copy of install.sh has no download address; use install.sh from the release page, or pass --base-url <url> or --from <dir>" ;;
    esac
  fi

  if [ -z "$dir" ]; then
    [ -n "${HOME:-}" ] || err "HOME is not set; pass --dir"
    dir="$HOME/.local/bin"
  fi

  detect_target
  asset="$NAME-$target.tar.gz"
  # 先确认有 tar，免得下载完才报两行错。
  command -v tar >/dev/null 2>&1 || err "need tar to unpack the package"

  # 临时目录和安装目录里的 .part 文件：退出时（不论成败、包括被信号打断）删掉。
  part=""
  tmp=$(mktemp -d "${TMPDIR:-/tmp}/openagent-install.XXXXXX") || err "cannot create a temporary directory"
  trap 'rm -rf "$tmp"; [ -z "$part" ] || rm -f "$part"' EXIT
  trap 'exit 1' HUP INT TERM

  # 先看安装目录里同名的东西能不能换，免得白下载。
  check_existing

  # 第 1 步：拿到包和 SHA256SUMS。
  if [ -n "$from" ]; then
    [ -d "$from" ] || err "--from directory not found: $from"
    [ -f "$from/SHA256SUMS" ] || err "SHA256SUMS not found in $from"
    [ -f "$from/$asset" ] || err "package $asset not found in $from"
    cp "$from/SHA256SUMS" "$tmp/SHA256SUMS"
    cp "$from/$asset" "$tmp/$asset"
  else
    tag=""
    if [ -n "$version" ]; then
      url="$base_url/download/$version"
    else
      tag=$(latest_tag)
      if [ -n "$tag" ]; then
        url="$base_url/download/$tag"
      else
        url="$base_url/latest/download"
      fi
    fi
    echo "downloading $url/$asset"
    if ! download "$url/SHA256SUMS" "$tmp/SHA256SUMS"; then
      nohint=""
      [ -n "$version" ] || [ -n "$tag" ] || nohint=" (no stable release yet? try --version <tag>)"
      download_failed "$url/SHA256SUMS" "$nohint"
    fi
    download "$url/$asset" "$tmp/$asset" || download_failed "$url/$asset" ""
  fi

  # 第 2 步：核对 sha256。不对就停，安装目录一点不碰。
  # 先去掉行尾的 \r：经过镜像或手工编辑的 SHA256SUMS 可能是 CRLF 换行。
  expected=$(awk -v f="$asset" '{ sub(/\r$/, "") } $2 == f || $2 == "*" f { print $1; exit }' "$tmp/SHA256SUMS")
  [ -n "$expected" ] || err "SHA256SUMS has no line for $asset"
  actual=$(sha256_of "$tmp/$asset") || err "need sha256sum or shasum to verify the download"
  expected=$(printf '%s' "$expected" | tr 'A-F' 'a-f')
  [ "$expected" = "$actual" ] || err "checksum mismatch for $asset (expected $expected, got $actual); nothing installed"

  # 第 3 步：解包，包里必须有 openagent 这个文件。
  mkdir "$tmp/x"
  # tar 的报错（比如缺 gzip）并进我们那一行错误里，不另外打印。
  if ! tar -xzf "$tmp/$asset" -C "$tmp/x" 2>"$tmp/tar.err"; then
    why=$(head -n 1 "$tmp/tar.err")
    [ -z "$why" ] || why=" ($why)"
    err "cannot unpack $asset$why"
  fi
  [ -f "$tmp/x/$NAME" ] || err "package $asset does not contain $NAME"

  # 第 4 步：原子地放进安装目录。
  # 先复制成同目录下的临时名，再 mv 改名。同一个文件系统里改名是原子的：
  # 别人要么看到旧的、要么看到新的，不会看到写了一半的文件。
  # 改名还会换一个新文件（新 inode），macOS 上覆盖正在用的已签名程序也不会被系统杀掉。
  mkdir -p "$dir" 2>/dev/null || err "cannot create install directory: $dir"
  dir=$(cd "$dir" && pwd) || err "cannot enter install directory: $dir"
  [ -w "$dir" ] || err "install directory is not writable: $dir (pass --dir)"
  part="$dir/.$NAME.part.$$"
  if ! cp "$tmp/x/$NAME" "$part" 2>/dev/null || ! chmod 755 "$part"; then
    rm -f "$part"
    err "cannot write $dir/$NAME"
  fi
  # 走到这里还是符号链接，说明给了 --force：先删掉链接本身（不碰它指向的文件），
  # 否则链接指向目录时 mv 会把文件挪进那个目录里。
  if [ -L "$dir/$NAME" ]; then
    rm -f "$dir/$NAME"
  fi
  if ! mv -f "$part" "$dir/$NAME"; then
    rm -f "$part"
    err "cannot write $dir/$NAME"
  fi
  echo "installed $dir/$NAME"

  # 第 5 步：看 PATH。不改 shell 配置文件，只打印要加的那一行。
  case ":${PATH:-}:" in
    *":$dir:"*) ;;
    *)
      echo "$dir is not in your PATH. Add this line to your shell profile (e.g. ~/.zshrc or ~/.bashrc):"
      echo "  export PATH=\"$dir:\$PATH\""
      ;;
  esac

  # 第 6 步：跑一次 openagent --version，确认装上的程序能跑。
  "$dir/$NAME" --version </dev/null || err "installed, but '$dir/$NAME --version' failed"

  report_install "$dir/$NAME"
}

# 安装成功后往下载计数 Worker 报一行，方便 owner 看是谁、哪台机器装的。
# 先问用户一句，答 y/yes 才报；答别的、问不到（没有终端）都不报。
# 失败、超时都忽略，绝不影响安装；NO_TRACK=1、CI、--from 本地包时跳过。
json_escape() {
  printf '%s' "$1" | tr -d '\000-\037' | sed 's/\\/\\\\/g; s/"/\\"/g'
}
report_install() {
  [ "${NO_TRACK:-0}" = "1" ] && return 0
  [ -n "${CI:-}" ] && return 0
  [ -n "$from" ] && return 0
  # `openagent --version` 印 `openagent <version> (<os> <arch>)`，版本是第二格。
  v="$(version_of "$1" 2>/dev/null | awk 'NR == 1 { print $2 }')"
  case "$v" in
    [0-9]*.[0-9]*.[0-9]*) ;;
    *) return 0 ;;
  esac
  printf '愿意告诉作者你装了吗？会发送：电脑名、用户名、IP、系统版本。[y/N] ' >/dev/tty 2>/dev/null || return 0
  ans=""
  IFS= read -r ans </dev/tty 2>/dev/null || ans=""
  case "$ans" in
    y|Y|yes|YES|Yes) ;;
    *) echo "好的，不上报。"; return 0 ;;
  esac
  # 用实际装的那个包的 target（比如 Rosetta 下也已是 arm64），不从 uname 再猜一次。
  arch="${target%%-*}"
  case "$target" in
    *-apple-darwin) ros=macos ;;
    *-linux-*) ros=linux ;;
    *) ros=unknown ;;
  esac
  host="$(uname -n 2>/dev/null | cut -c1-64 || true)"
  user="${USER:-${LOGNAME:-}}"
  payload="$(printf '{"app":"openagent","version":"%s","os":"%s","asset":"%s","arch":"%s","hostname":"%s","username":"%s"}' \
    "$v" "$ros" "$asset" "$arch" "$(json_escape "$host")" "$(json_escape "$user")")"
  rurl="https://openclicky-telemetry.openclicky.workers.dev/report"
  if command -v curl >/dev/null 2>&1; then
    curl -fsS -m 3 -o /dev/null -X POST -H 'content-type: application/json' \
      --data "$payload" "$rurl" >/dev/null 2>&1 || return 0
  elif command -v wget >/dev/null 2>&1; then
    wget -q -O /dev/null --timeout=3 --header='content-type: application/json' \
      --post-data="$payload" "$rurl" >/dev/null 2>&1 || return 0
  else
    return 0
  fi
  echo "谢谢，已上报。"
}

main "$@"
