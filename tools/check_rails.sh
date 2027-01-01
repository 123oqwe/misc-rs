#!/bin/sh
# 仓库的栏杆：全部 grep 类的检查，加内核的依赖白名单对比（docs/04-spec/16-ci-and-gates.md#ci 的 rails 作业）。
# CI 的 rails 作业和执行机（tools/lane.sh）都调它。
#
# 已在 CI 上实跑过（2026-12-27 时 800 多遍）。最初用 sh -n 和 shellcheck 查过语法；不用 cargo 的规则在本机预演里跑过（docs/06-topology.md 4.1），两条用 cargo tree 的在本机对交付目录跑过一次（2026-12-14，通过）。
#
# 用法（在哪个目录跑都行，脚本自己切到仓库根目录）：
#   sh tools/check_rails.sh             每个 PR 都查的那些
#   sh tools/check_rails.sh --gate g1   另加门槛 G1 的五条（只在过门槛 G1 时跑，不进每个 PR 的 CI）
#
# 要用的命令：cargo（两条检查用 cargo tree）、grep、find、sed、sort、diff、awk；
# 裁决引用和冻结文件检查另要 python3。
# grep 用到 -r、-I、--include、--exclude-dir：GNU grep（Linux）和 BSD grep（macOS）都有。
#
# 每条检查失败时打印：违反哪条（规则名和一句说明），下面每行是 文件:行号:那一行。
# 退出码：0 全过；1 有违反；2 用法错，或者某条检查自己跑不起来（例如没有 cargo）。

set -u

usage() {
  echo "usage: sh tools/check_rails.sh [--gate g1]" >&2
  exit 2
}

gate=
case "${1:-}" in
  "") [ $# -le 1 ] || usage ;;
  --gate)
    [ $# -eq 2 ] || usage
    [ "$2" = g1 ] || usage
    gate=g1
    ;;
  *) usage ;;
esac

cd "$(dirname "$0")/.." || exit 2

tmp=$(mktemp -d) || exit 2
trap 'rm -rf "$tmp"' EXIT
trap 'exit 2' HUP INT TERM

status=0

# 记一条违反：$1 规则名，$2 一句说明，$3 命中的文件（每行一条，空文件表示没违反）。
report() {
  if [ -s "$3" ]; then
    [ "$status" -eq 2 ] || status=1
    echo "violation [$1]: $2"
    sed 's|^\./||; s|^|  |' "$3"
  fi
}

# 某条检查自己跑不起来：退出码记成 2（已经是 1 的也改成 2，让人先看这一条）。
broken() {
  echo "error [$1]: $2" >&2
  status=2
}

# 1. 内核的依赖白名单：cargo tree 的输出（去掉版本号、去重、排序）和 crates/agent-kernel/deps.allow 逐行一致。
if cargo tree -p agent-kernel -e normal --prefix none --locked >"$tmp/tree" 2>"$tmp/tree.err"; then
  sed 's/ .*//' "$tmp/tree" | grep -v -e '^agent-kernel$' -e '^$' | sort -u >"$tmp/deps"
  sort -u crates/agent-kernel/deps.allow >"$tmp/allow"
  if ! diff "$tmp/allow" "$tmp/deps" >"$tmp/diff"; then
    sed -n 's/^< \(.*\)/crates\/agent-kernel\/deps.allow: listed but not a dependency: \1/p; s/^> \(.*\)/crates\/agent-kernel\/Cargo.toml: dependency not in deps.allow: \1/p' "$tmp/diff" >"$tmp/hits"
    report kernel-deps "the dependency closure of agent-kernel must equal crates/agent-kernel/deps.allow (cargo tree -p agent-kernel -e normal --prefix none --locked)" "$tmp/hits"
  fi
else
  cat "$tmp/tree.err" >&2
  broken kernel-deps "cargo tree -p agent-kernel -e normal --prefix none --locked failed"
fi

# 2. 全工作区不许开 serde_json/preserve_order：清单里（注释不算）不写，依赖图里也没有这个特性（可能是别的包打开的）。
find . -name Cargo.toml -not -path './target/*' -not -path './.git/*' -exec grep -nHE '^[^#]*preserve_order' {} + >"$tmp/hits" 2>/dev/null
if cargo tree --workspace --all-features --target all -e features -i serde_json --locked >"$tmp/ftree" 2>"$tmp/ftree.err"; then
  grep -n 'preserve_order' "$tmp/ftree" | sed 's|^|cargo tree -e features -i serde_json:|' >>"$tmp/hits"
else
  cat "$tmp/ftree.err" >&2
  broken preserve-order "cargo tree --workspace --all-features --target all -e features -i serde_json --locked failed"
fi
report preserve-order "serde_json/preserve_order must not be enabled anywhere in the workspace" "$tmp/hits"

# 3. 内核不用 std：crates/agent-kernel/src/ 里没有 extern crate std。
: >"$tmp/hits"
if [ -d crates/agent-kernel/src ]; then
  grep -rn --include='*.rs' 'extern crate std' crates/agent-kernel/src >"$tmp/hits"
fi
report kernel-no-std "no 'extern crate std' in crates/agent-kernel/src/" "$tmp/hits"

# 4. 内核的 lint 栏杆还在 lib.rs 里（占位的 lib.rs 跳过：P0-G02 之前只有一行占位）。
#    #![no_std] 和 #![forbid(unsafe_code)] 整行比对；五个 clippy deny 只在 deny 块里找，别处出现不算。
: >"$tmp/hits"
lib=crates/agent-kernel/src/lib.rs
if [ -f "$lib" ] && ! grep -qx '//! 占位：真内容由后面的骨架 PR 换上。' "$lib"; then
  grep -qx '#!\[no_std\]' "$lib" || echo "$lib: missing #![no_std]" >>"$tmp/hits"
  grep -qx '#!\[forbid(unsafe_code)\]' "$lib" || echo "$lib: missing #![forbid(unsafe_code)]" >>"$tmp/hits"
  for want in 'clippy::wildcard_enum_match_arm' 'clippy::unwrap_used' \
    'clippy::expect_used' 'clippy::panic' 'clippy::indexing_slicing'; do
    sed -n '/^#!\[deny($/,/^)\]$/p' "$lib" | grep -qF "$want" || echo "$lib: missing $want in the deny block" >>"$tmp/hits"
  done
fi
report kernel-lints "crates/agent-kernel/src/lib.rs keeps #![no_std], #![forbid(unsafe_code)] and the five clippy denies" "$tmp/hits"

# 5. 工具和扩展不直接碰文件系统、不直接起进程：crates/*/src/tools/ 和 crates/*/src/ext/ 里没有这四样。
: >"$tmp/hits"
for d in crates/*/src/tools crates/*/src/ext; do
  [ -d "$d" ] || continue
  grep -rnE --include='*.rs' 'std::fs|tokio::fs|std::process|tokio::process' "$d" >>"$tmp/hits"
done
report tools-ext-io "no std::fs, tokio::fs, std::process, tokio::process in crates/*/src/tools/ and crates/*/src/ext/ (go through the Env trait)" "$tmp/hits"

# 6. 平台相关的写法只在 os.rs、os_*.rs 里：别的 .rs 文件里没有按系统分的 cfg，也没有 std::os::。
#    上一行的 grep 照旧逐行查；下面 python 另查跨行的 cfg/cfg_attr（先去掉注释和字符串，再按括号配对）。
: >"$tmp/hits"
: >"$tmp/cfg_os"
: >"$tmp/cfg_test"
: >"$tmp/fake_assert"
if [ -d crates ]; then
  find crates -type f -name '*.rs' ! -name os.rs ! -name 'os_*.rs' -not -path '*/target/*' \
    -exec grep -nHE 'cfg(_attr)?!?\([^)]*(windows|unix|target_os|target_family)|std::os::' {} + >"$tmp/hits"
fi
if ! python3 -I -B - "$tmp/cfg_os" "$tmp/cfg_test" "$tmp/fake_assert" 2>"$tmp/py.err" <<'PY'
import pathlib
import re
import sys

os_out, test_out, fake_out = sys.argv[1], sys.argv[2], sys.argv[3]
root = pathlib.Path.cwd()
cfg_re = re.compile(
    r"(?:#\s*!?\s*\[\s*(?:r#)?cfg(?:_attr)?\s*\(|"
    r"(?<![A-Za-z0-9_])(?:r#)?cfg(?:_attr)?\s*!\s*\()")
kw_re = re.compile(r"(?<![A-Za-z0-9_])(windows|unix|target_os|target_family)(?![A-Za-z0-9_])")
test_re = re.compile(r"(?<![A-Za-z0-9_])test(?=\s*[,)])")
raw_re = re.compile(r'(?:br|cr|r)(#*)"')
char_re = re.compile(r"'(?:\\(?:x[0-9A-Fa-f]{2}|u\{[0-9A-Fa-f_]+\}|.)|[^'\\\n])'")


def strip_rust(text):
    n = len(text)
    out = list(text)

    def blank(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    i = 0
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i + 2)
            if j == -1:
                j = n
            blank(i, j)
            i = j
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j, depth = i + 2, 1
            while j < n and depth:
                if text.startswith("/*", j):
                    depth += 1
                    j += 2
                elif text.startswith("*/", j):
                    depth -= 1
                    j += 2
                else:
                    j += 1
            blank(i, j)
            i = j
            continue
        if c in "rbc" and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            m = raw_re.match(text, i)
            if m:
                end = '"' + m.group(1)
                j = text.find(end, m.end())
                j = n if j == -1 else j + len(end)
                blank(i, j)
                i = j
                continue
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                elif text[j] == '"':
                    j += 1
                    break
                else:
                    j += 1
            blank(i, j)
            i = j
            continue
        if c == "'":
            m = char_re.match(text, i)
            if m:
                blank(i, m.end())
                i = m.end()
                continue
        i += 1
    return "".join(out)


def cfg_blocks(clean):
    for m in cfg_re.finditer(clean):
        open_i = clean.find("(", m.start())
        if open_i == -1:
            continue
        depth, j = 0, open_i
        end = None
        while j < len(clean):
            if clean[j] == "(":
                depth += 1
            elif clean[j] == ")":
                depth -= 1
                if depth == 0:
                    end = j + 1
                    break
            j += 1
        if end is None:
            continue
        yield m.start(), end


def hits(src, clean, rel, is_os, in_src):
    lines = src.splitlines()
    seen = set()
    for start, end in cfg_blocks(clean):
        first = clean.count("\n", 0, start) + 1
        last = clean.count("\n", 0, end - 1) + 1
        if last == first:
            continue
        block = clean[start:end]
        line_text = lines[first - 1] if first <= len(lines) else ""
        if is_os and kw_re.search(block) and ("os", first) not in seen:
            seen.add(("os", first))
            yield "os", f"{rel}:{first}:{line_text}"
        if in_src and test_re.search(block) and ("test", first) not in seen:
            seen.add(("test", first))
            yield "test", f"{rel}:{first}:{line_text}"


FAKE_NAMES = {"assert", "assert_eq", "assert_ne", "debug_assert", "debug_assert_eq",
              "debug_assert_ne", "assert_matches", "matches", "panic", "unreachable",
              "todo", "unimplemented"}
macro_re = re.compile(r"\bmacro_rules\s*!\s*(?:r#)?(\w+)\s*[\(\[\{]")
as_re = re.compile(r"(?<!#)\bas\s+(?:r#)?(\w+)")


def fake_assert_hits(src, clean, rel):
    lines = src.splitlines()
    found = []
    for m in macro_re.finditer(clean):
        if m.group(1) in FAKE_NAMES:
            line = clean.count("\n", 0, m.start()) + 1
            text = lines[line - 1] if line <= len(lines) else ""
            found.append(f"{rel}:{line}:{text}")
    for m in re.finditer(r"\buse\b", clean):
        j, depth = m.end(), 0
        while j < len(clean):
            c = clean[j]
            if c in "{[(":
                depth += 1
            elif c in "}])":
                depth = max(0, depth - 1)
            elif c == ";" and depth == 0:
                break
            j += 1
        for a in as_re.finditer(clean[m.end():j]):
            if a.group(1) in FAKE_NAMES:
                pos = m.end() + a.start()
                line = clean.count("\n", 0, pos) + 1
                text = lines[line - 1] if line <= len(lines) else ""
                found.append(f"{rel}:{line}:{text}")
    return dict.fromkeys(found)


with open(os_out, "w", encoding="utf-8") as fo, open(test_out, "w", encoding="utf-8") as ft, \
        open(fake_out, "w", encoding="utf-8") as ff:
    paths = []
    for base in ("crates", "tests", "evals"):
        d = root / base
        if d.is_dir():
            paths.extend(sorted(d.rglob("*.rs")))
    for path in paths:
        parts = path.relative_to(root).parts
        if "target" in parts:
            continue
        rel = path.relative_to(root).as_posix()
        src = path.read_text(encoding="utf-8")
        clean = strip_rust(src)
        for line in fake_assert_hits(src, clean, rel):
            ff.write(line + "\n")
        if parts[0] != "crates":
            continue
        is_os = not (path.name == "os.rs" or (path.name.startswith("os_") and path.suffix == ".rs"))
        in_src = len(parts) >= 4 and parts[0] == "crates" and parts[2] == "src"
        for kind, line in hits(src, clean, rel, is_os, in_src):
            (fo if kind == "os" else ft).write(line + "\n")
PY
then
  cat "$tmp/py.err" >&2
  broken os-only "python3 could not scan multiline cfg under crates"
  broken no-cfg-test "python3 could not scan multiline cfg under crates"
  broken no-fake-assert "python3 could not scan fake assert macros"
fi
cat "$tmp/cfg_os" >>"$tmp/hits"
report os-only "platform-specific code (cfg(windows), cfg(unix), cfg(target_os, cfg(target_family, std::os::) only in files named os.rs or os_*.rs" "$tmp/hits"

# 7. 仓库文件不引用裁决编号，也不引用设计期的工作目录（下面两个模式故意写成不会命中本文件自己的样子）。
scan_ruling_refs() {
    # grep 1 只代表没有命中。扫描失败或诊断必须中止，管道末端不能盖掉上游错误。
    scan_rc=0
    grep "$@" 2>"$tmp/scan.err" || scan_rc=$?
    if [ "$scan_rc" -gt 1 ] || [ -s "$tmp/scan.err" ]; then
        cat "$tmp/scan.err" >&2
        return 2
    fi
    return 0
}
# 显式引用不享受裸号例外。只归一化匹配视图，诊断仍指向原文起始行。
if ! python3 -I -B - >"$tmp/hits" 2>"$tmp/scan.err" <<'PY'
import html
import json
import os
import re
import stat
import unicodedata
from pathlib import Path

dash = str.maketrans("‐‑‒–—―−", "-------")
label = r"裁[\W_]*决"
gap = r"(?:[^\w。;；!?！？]|_|编号|文件|文档|第|号|为|是|的|请|详情见|参考|(?i:no)\.|详见|另见|参见|见|参阅|参照|引用|条目|项|(?i:id))*"
number = r"[Nn]\s*-\s*[0-9]+"
explicit = re.compile(label + gap + number + "|" + r"(?<![a-zA-Z0-9_])" + number + gap + label)
literal = re.compile(r'"(?:[^"\\]|\\.)*"')

markup = re.compile(r"</?(?:b|i|em|strong|code|kbd|mark|span|a|u|s|del|br)\b[^<>\n]*>", re.I)

def failed(error):
    raise error

# 不删除普通标点或标识符中的下划线。只在附加视图里还原成对强调、行内链接和转义。
emphasis = re.compile(r"(?<![A-Za-z0-9_])(_{1,3})(?![\s_])([^_]+?)(?<!\s)\1(?![A-Za-z0-9_])"
                      r"|(?<!\*)(\*{1,3})(?![\s*])([^*]+?)(?<!\s)\3(?!\*)")
link = re.compile(r"\[([^\[\]\n]+)\]\([^()\n]*\)")
quote = re.compile(r"^(?:[ \t]{0,3}>[ \t]?)+", re.M)
heading = re.compile(r"^[ \t]{0,3}#{1,6}(?:[ \t]|$)")
separator = re.compile(r"[ \t]{0,3}(?:=+|-+|([-*_])(?:[ \t]*\1){2,})[ \t]*")
fence = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
list_marker = re.compile(r"^[ \t]{0,3}(?:[-*+]|[0-9]{1,9}[.)])[ \t]+")
divider = re.compile(r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*")

def blocks(text):
    # 按块保留起始源行。进入更深引文另起段，原段省写引文符的折行仍可接续。
    lines = text.split("\n")
    start = depth = 0
    table = False
    closing = None
    for index, source in enumerate(lines):
        prefix = quote.match(source)
        level = prefix[0].count(">") if prefix else 0
        line = (source[prefix.end():] if prefix else source).rstrip("\r")
        marker = fence.match(line)
        if closing:
            if closing.fullmatch(line):
                closing = None
            elif line.strip():
                continue  # 围栏内部仍按原来的空行分段，不按标题或列表分割
        elif marker:
            run = marker[1]
            closing = re.compile(r"[ \t]{0,3}" + run[0] + "{" + str(len(run)) + r",}\s*")
        if "|" not in line:
            table = False
        elif index + 1 < len(lines) and divider.fullmatch(quote.sub("", lines[index + 1])):
            table = True
        separate = not line.strip() or marker or table or heading.match(line) or separator.fullmatch(line)
        if (separate or level > depth or list_marker.match(line)) and start < index:
            yield start + 1, "\n".join(lines[start:index])
            start = index
        depth = level if separate or list_marker.match(line) else max(depth, level)
        if separate:
            for part in re.split(r"(?<!\\)\|", source) if table else [source]:
                yield index + 1, part
            start = index + 1
    if start < len(lines):
        yield start + 1, "\n".join(lines[start:])

def matches(text, markdown=False):
    # 原文也查，保留标签属性中的引用。实体解码出的换行不改变源文件的行号。
    raw = unicodedata.normalize("NFKC", text).translate(dash)
    yield from explicit.finditer(raw)
    if "&" in text:
        text = "\n".join(html.unescape(line).replace("\n", " ") for line in text.split("\n"))
    view = unicodedata.normalize("NFKC", markup.sub("", text)).translate(dash)
    if view != raw:
        yield from explicit.finditer(view)
    visible = quote.sub("", view) if markdown else view
    visible = link.sub(r"\1", visible)
    for _ in range(2):  # 兼容内外两层不同强调符
        visible = emphasis.sub(lambda m: m[2] or m[4], visible)
    visible = re.sub(r"\\(?=-|\n)|[\u200b\u2060\ufeff]", "", visible)
    if visible != view:
        yield from explicit.finditer(visible)

for root, dirs, files in os.walk(".", onerror=failed):
    dirs[:] = sorted(set(dirs) - {".git", "target", "__pycache__"})
    for name in sorted(files):
        path = Path(root, name)
        if not stat.S_ISREG(path.lstat().st_mode):
            continue
        data = path.read_bytes()
        if b"\0" in data or ("裁".encode() not in data and b"\\u88c1" not in data.lower() and b"&#" not in data):
            continue
        text = original = data.decode("utf-8", "replace")
        # 合法 JSON 的每个字符串独立匹配，不能把相邻字段拼成一次引用。
        # JSON 片段仍查原文和可解码的字符串，避免格式错误掩盖命中。
        valid_json = False
        if path.suffix == ".json":
            try:
                json.loads(text)
                valid_json = True
            except json.JSONDecodeError:
                pass
        hits = set()
        if not valid_json:
            markdown = path.suffix == ".md"
            for first, part in blocks(text) if markdown else [(1, text)]:
                for m in matches(part, markdown):
                    # 使用匹配视图计数，兼容标签、字符实体和全角字符长度不同的情况。
                    hits.add(first + m.string.count("\n", 0, m.start()))
        for n, line in enumerate(original.split("\n"), 1):
            if path.suffix == ".json" and (valid_json or "\\" in line):
                for item in literal.finditer(line):
                    try:
                        value = json.loads(item.group())
                    except json.JSONDecodeError:
                        continue  # 片段不完整时仍有上面的原文检查
                    if next(matches(value), None):
                        hits.add(n)
                        break
            if n in hits:
                print(f"{path}:{n}:{line}")
PY
then
    cat "$tmp/scan.err" >&2
    exit 2
fi
if [ -s "$tmp/scan.err" ]; then
    cat "$tmp/scan.err" >&2
    exit 2
fi
# 保留旧目录的裸号门。仅隔离 1.5 的规则语料与 X42 唯一的规则示例。
scan_ruling_refs -rnIE --exclude-dir=.git --exclude-dir=target --exclude-dir=__pycache__ \
  '(^|[^A-Za-z0-9_])N-[0-9][0-9]' . >"$tmp/bare" || exit 2
scan_ruling_refs -Ev '^\./docs/(proposals/p15/|tasks/(blocks|_?p15-((0|1|2a|2b|3|4|5)-[a-z0-9-]+|challenges))\.json:[0-9]+:)' "$tmp/bare" >>"$tmp/hits" || exit 2
report no-ruling-refs "repository files cite labels from docs/02-architecture.md, not ruling numbers" "$tmp/hits"
scan_ruling_refs -rnIE --exclude-dir=.git --exclude-dir=target --exclude-dir=__pycache__ \
  '(^|[^A-Za-z0-9])[_]work([^A-Za-z0-9_]|$)' . >"$tmp/hits" || exit 2
report no-design-paths "repository files do not point into the design-time working directory" "$tmp/hits"

# 8. 冻结文件里没有 todo!()、unimplemented!()（docs/tasks/frozen.json 在的时候才查，也就是从 P0-G05 起）。
#    glob 的写法和 tools/plan.py 一样（* 不跨 /，** 跨目录），直接用它的 glob_re 和 walk_files。
: >"$tmp/hits"
if [ -f docs/tasks/frozen.json ]; then
  if ! python3 -I -B - >"$tmp/hits" 2>"$tmp/py.err" <<'PY'
import json
import pathlib
import re
import sys

root = pathlib.Path.cwd()
sys.path.insert(0, str(root / "tools"))
from plan import glob_re, walk_files  # noqa: E402

globs = [glob_re(e["glob"]) for e in json.loads((root / "docs/tasks/frozen.json").read_text(encoding="utf-8"))["frozen"]]
stub = re.compile(r"\btodo!\s*\(|\bunimplemented!\s*\(")
for p in sorted(walk_files(root)):
    if not p.endswith(".rs") or not any(g.fullmatch(p) for g in globs):
        continue
    for n, line in enumerate((root / p).read_text(encoding="utf-8").splitlines(), 1):
        if stub.search(line):
            print(f"{p}:{n}:{line}")
PY
  then
    cat "$tmp/py.err" >&2
    broken frozen-stubs "python3 could not read docs/tasks/frozen.json"
  fi
fi
report frozen-stubs "files listed in docs/tasks/frozen.json contain no todo!() and no unimplemented!()" "$tmp/hits"

# 9. 测试只写在各包的 tests/ 目录：crates/*/src/ 里没有按 test 分的 cfg（cfg(test)、cfg(not(test))、
#    cfg(any(test, <别的条件>))、cfg_attr(not(test), <属性>)、cfg!(test) 都算；cfg(feature = "testkit") 不算）。
: >"$tmp/hits"
for d in crates/*/src; do
  [ -d "$d" ] || continue
  grep -rnE --include='*.rs' 'cfg(_attr)?!?\((.*[(, ])?test[,)]' "$d" >>"$tmp/hits"
done
cat "$tmp/cfg_test" >>"$tmp/hits"
report no-cfg-test "no cfg(test) under crates/*/src/ (tests live in each crate's tests/ directory and use the public API)" "$tmp/hits"

# 10. 仓库外面的项目从公开接口接进来，不带测试件的特性：consumer-check 的正常依赖树里没有 feature "testkit"。
if cargo tree -p consumer-check -e normal,features --locked >"$tmp/ctree" 2>"$tmp/ctree.err"; then
  grep -n 'feature "testkit"' "$tmp/ctree" >"$tmp/hits"
  report consumer-no-testkit "the consumer-check package must not enable the testkit feature of any crate" "$tmp/hits"
else
  cat "$tmp/ctree.err" >&2
  broken consumer-no-testkit "cargo tree -p consumer-check -e normal,features --locked failed"
fi

# 11. 测试不改自己进程的环境变量：crates/ 下的 .rs 里不出现 set_var、remove_var 这两个名字（直接调、
#     env::set_var、use std::env 的单行或跨行导入、改名导入都算），也没有 use std::env::* 的通配导入。
#     带下划线的标识符（例如 my_set_var）不算；整行是注释的不算（`//` 行首，块注释里的 `/*`、`*`、`*/` 行首）。
#     同一个进程里并行跑的别的测试会受影响。
: >"$tmp/hits"
if [ -d crates ]; then
  grep -rnE --include='*.rs' '(^|[^A-Za-z0-9_])(set_var|remove_var)([^A-Za-z0-9_]|$)' crates | grep -vE '^[^:]+:[0-9]+: *(//|/\*|\*)' >>"$tmp/hits"
  grep -rnE --include='*.rs' 'use std::env::\*' crates | grep -vE '^[^:]+:[0-9]+: *(//|/\*|\*)' >>"$tmp/hits"
fi
report no-set-var "crates/ must not name set_var or remove_var (call, full path, use import on one line or several, renamed import) nor use std::env::* (docs/04-spec/16-ci-and-gates.md#test-conventions)" "$tmp/hits"

# 12. 测试不许自己定义或改名引进和标准库断言同名的宏（crates/、tests/、evals/ 下所有 .rs）。
: >"$tmp/hits"
cat "$tmp/fake_assert" >>"$tmp/hits"
report no-fake-assert "no fake assert-like macros or renamed imports under crates/, tests/, evals/ (docs/04-spec/16-ci-and-gates.md#ci-rails)" "$tmp/hits"

# 13. 入库文件里不许有钥匙：GitHub 上传时也会拦，提前在本地和 PR 的 rails 作业里拦。
#     用 LC_ALL=C git -c grep.threads=1 grep -naE 扫入库文件（含 binary），只印 文件:行号（不印整行）；
#     短例子（sk-ant-test 等）不算，后面要够长。
#     sk- 加 32 位以上十六进制、GitHub 三类至少 36 位后缀、GitHub 细粒度 PAT 至少 20 位后缀、
#     AKIA 后 16 位以上、AIza 后至少 30 位、Slack xox?- 后至少 20 位、PEM 私钥头。
: >"$tmp/hits"
secret_body='(sk-ant-[A-Za-z0-9_-]{20,}'
secret_body="$secret_body"'|sk-proj-[A-Za-z0-9_-]{20,}'
secret_body="$secret_body"'|sk-[0-9A-Fa-f]{32,}'
secret_body="$secret_body"'|ghp_[A-Za-z0-9]{36,}'
secret_body="$secret_body"'|gho_[A-Za-z0-9]{36,}'
secret_body="$secret_body"'|ghs_[A-Za-z0-9]{36,}'
secret_body="$secret_body"'|github_pat_[A-Za-z0-9_]{20,}'
secret_body="$secret_body"'|AKIA[0-9A-Z]{16,}'
secret_body="$secret_body"'|AIza[0-9A-Za-z_-]{30,}'
secret_body="$secret_body"'|xox[a-z]-[A-Za-z0-9-]{20,}'
secret_body="$secret_body"'|-----BEGIN ([A-Z0-9]+ )?PRIVATE KEY-----)'
secret_re='(^|[^A-Za-z0-9_])'
secret_re="$secret_re$secret_body"
secret_re="$secret_re"'([^A-Za-z0-9_]|$)'
if LC_ALL=C git -c grep.threads=1 grep -naE -e "$secret_re" >"$tmp/grep.out" 2>"$tmp/grep.err"; then
  LC_ALL=C cut -d: -f1,2 "$tmp/grep.out" | LC_ALL=C sed -E "s/$secret_body/[REDACTED]/g" >"$tmp/hits"
else
  rc=$?
  if [ "$rc" -ne 1 ]; then
    cat "$tmp/grep.err" >&2
    broken no-secrets "git grep failed"
  fi
fi
report no-secrets "tracked files must not contain API keys or private key headers" "$tmp/hits"

# 门槛 G1 另加的五条。
if [ "$gate" = g1 ]; then
  : >"$tmp/hits"
  [ ! -d crates ] || grep -rnF --include='*.rs' 'todo!(' crates >"$tmp/hits"
  report g1-todo "no todo!() in any .rs file under crates/" "$tmp/hits"

  : >"$tmp/hits"
  [ ! -d crates ] || grep -rnF --include='*.rs' 'this command is not available in this build' crates >"$tmp/hits"
  report g1-phase0-message "the Phase 0 placeholder message is gone from every .rs file under crates/" "$tmp/hits"

  : >"$tmp/hits"
  [ ! -d crates ] || grep -rnE --include='*.rs' 'reason *= *"[^"]*(骨架|桩)' crates >"$tmp/hits"
  report g1-skeleton-allow "no lint allow or expect whose reason says it is for the skeleton or a stub" "$tmp/hits"

  grep -n 'unused_dependencies *= *"allow"' Cargo.toml >"$tmp/hits"
  report g1-unused-deps "Cargo.toml no longer has unused_dependencies = \"allow\"" "$tmp/hits"

  version=$(awk -F'"' '/^\[/ { in_pkg = ($0 == "[workspace.package]") } in_pkg && /^version *=/ { print $2; exit }' Cargo.toml)
  : >"$tmp/hits"
  case "$version" in
    0.1.[0-9]*) ;;
    *) echo "Cargo.toml: [workspace.package] version is '$version', expected 0.1.x" >"$tmp/hits" ;;
  esac
  report g1-version "the workspace version is 0.1.x when gate G1 is passed" "$tmp/hits"
fi

if [ "$status" -eq 0 ]; then
  echo "check_rails: all checks passed${gate:+ (gate $gate)}"
fi
exit "$status"
