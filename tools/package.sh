#!/usr/bin/env bash
# 把编好的 openagent 打成发布包。发布作业和 CI 的部署冒烟都用这一个脚本，
# 保证冒烟测的就是发布用的那套格式。
#
# 用法：tools/package.sh <openagent 可执行文件的路径> <目标三元组> <输出目录>
# 例子：tools/package.sh target/release/openagent aarch64-apple-darwin dist
#
# 产出（都在输出目录里）：
#   openagent-<目标>.tar.gz   里面只有一个文件 openagent
#   openagent-<目标>.zip      目标是 Windows 时用 zip，里面只有一个文件 openagent.exe
#   SHA256SUMS                每行 "<64 位小写十六进制><两个空格><包名>"。
#                             同名的旧行先删掉再加新行，最后按包名排序。
#
# 要能跑的地方：macOS 自带的 bash 3.2、Linux 的 bash、Windows runner 上的 Git Bash。
# 所以不用 bash 4 才有的东西（mapfile、关联数组、${x,,} 之类）。
set -euo pipefail
# CDPATH 设了的话，`cd` 会多打印一行目录，弄坏下面的 $(cd ... && pwd)。
unset CDPATH

die() {
  echo "package.sh: $1" >&2
  exit 1
}

[ "$#" -eq 3 ] || die "usage: tools/package.sh <openagent-binary> <target-triple> <out-dir>"
bin=$1
target=$2
out_dir=$3

[ -f "$bin" ] || die "binary not found: $bin"
[ -n "$target" ] || die "target triple is empty"

# Windows 的目标：包是 zip，包里的文件叫 openagent.exe；其余目标：tar.gz，文件叫 openagent。
case "$target" in
  *windows*) exe=openagent.exe; archive="openagent-$target.zip" ;;
  *)         exe=openagent;     archive="openagent-$target.tar.gz" ;;
esac

mkdir -p "$out_dir"
out_dir=$(cd "$out_dir" && pwd)

# 先把程序复制进一个空的临时目录，再从那里打包，保证包里只有这一个文件、没有目录前缀。
stage=$(mktemp -d "${TMPDIR:-/tmp}/openagent-pkg.XXXXXX")
trap 'rm -rf "$stage"' EXIT
cp "$bin" "$stage/$exe"
chmod 755 "$stage/$exe"

rm -f "$out_dir/$archive"
case "$archive" in
  *.zip)
    # zip 用哪个工具：
    #   - macOS、Linux 一般有 zip 命令；
    #   - Windows runner 的 Git Bash 里没有 zip，但 runner 装了 7-Zip（7z）；
    #   - 都没有时用 Windows 自带的 PowerShell 的 Compress-Archive。
    # 都在临时目录里用相对路径跑，避免 Git Bash 转换 /c/... 这种路径出问题。
    if command -v zip >/dev/null 2>&1; then
      (cd "$stage" && zip -q -X pkg.zip "$exe")
    elif command -v 7z >/dev/null 2>&1; then
      (cd "$stage" && 7z a -tzip -bso0 -bsp0 pkg.zip "$exe")
    elif command -v powershell >/dev/null 2>&1; then
      (cd "$stage" && powershell -NoProfile -NonInteractive -Command "Compress-Archive -Path '$exe' -DestinationPath 'pkg.zip'")
    else
      die "no zip tool found (tried zip, 7z, powershell)"
    fi
    mv "$stage/pkg.zip" "$out_dir/$archive"
    ;;
  *)
    # 包里文件的属主一律记成 0（root），不记打包机器的用户名和组：
    # 否则用 root 在容器里解包时，GNU tar 会把文件属主设成打包机器上的那个 uid。
    # GNU tar（Linux）和 bsdtar（macOS）的参数写法不一样，先认出是哪一个。
    tar_version=$(tar --version 2>/dev/null || true)
    case "$tar_version" in
      *'GNU tar'*) owner_flags="--owner=0 --group=0 --numeric-owner" ;;
      *bsdtar*)
        owner_flags="--uid 0 --gid 0"
        # macOS 的 bsdtar 还会把扩展属性等附加信息写进包里，关掉（这个参数只有 macOS 的 bsdtar 有）。
        [ "$(uname -s)" = Darwin ] && owner_flags="$owner_flags --no-mac-metadata"
        ;;
      *) die "unsupported tar (need GNU tar or bsdtar): $(tar --version 2>&1 | head -n 1)" ;;
    esac
    # COPYFILE_DISABLE=1：macOS 的 tar 默认会往包里塞 ._openagent 这种附加文件，关掉。
    # owner_flags 故意不加引号：里面是几个参数，要按空格拆开。
    # shellcheck disable=SC2086
    COPYFILE_DISABLE=1 tar $owner_flags -czf "$out_dir/$archive" -C "$stage" "$exe"
    ;;
esac

# 算 sha256：Linux 和 Git Bash 有 sha256sum，macOS 有 shasum。
# 只取第一列（哈希本身），包名由我们自己写，免得不同工具的输出格式不一样（比如 "*文件名"）。
if command -v sha256sum >/dev/null 2>&1; then
  hash=$(sha256sum "$out_dir/$archive" | cut -d' ' -f1)
elif command -v shasum >/dev/null 2>&1; then
  hash=$(shasum -a 256 "$out_dir/$archive" | cut -d' ' -f1)
else
  die "no sha256 tool found (tried sha256sum, shasum)"
fi
[ "${#hash}" -eq 64 ] || die "unexpected sha256 output: $hash"

# 合并进 SHA256SUMS：去掉同一个包名的旧行，加上新行，按包名排序。
sums="$out_dir/SHA256SUMS"
touch "$sums"
{
  awk -v f="$archive" '$2 != f && $2 != "*" f' "$sums"
  printf '%s  %s\n' "$hash" "$archive"
} | LC_ALL=C sort -k2 > "$sums.tmp"
mv "$sums.tmp" "$sums"

echo "packaged $out_dir/$archive"
echo "sha256   $hash"
