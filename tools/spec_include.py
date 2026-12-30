#!/usr/bin/env python3
"""把 spec 里的 include 指令展开成源码原文，保证文档里的类型和签名与代码逐字一致。

指令写法（单独一行）:
    <!-- include: crates/agent-kernel/src/event.rs -->
指令的下一行起是一个围栏代码块；本脚本用文件原文重写这个代码块（没有就新建）。

归卡文件：docs/tasks/*.json（不含 frozen.json 和下划线开头的文件）里所有卡的 owns 并起来；docs/tasks/ 不存在时是空的。
指向归卡文件、下面已经有代码块的指令，那个代码块是骨架那一刻的桩，实现合进来之后不跟着变：
    重写时原样留着，--check 时不比较内容（文件不存在仍然算错）。
    要重新取一个桩：把那段旧代码块删掉、留着指令，再跑不带参数的重写。
指向归卡文件、下面没有代码块的指令照常展开；指向别的文件的指令照常逐字节比、照常重写。

用法:
    python3 -I tools/spec_include.py            # 重写 docs/04-spec/*.md
    python3 -I tools/spec_include.py --check    # 只检查是否同步；不同步退出码 1（CI 用）
只认这两种写法。别的参数（包括 --help）一律把用法打到 stderr、退出码 2、什么都不写。
"""
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
SPEC = REPO / "docs" / "04-spec"
TASKS = REPO / "docs" / "tasks"
DIRECTIVE = re.compile(r"^<!-- include: (\S+) -->\s*$")
LANG = {".rs": "rust", ".toml": "toml", ".json": "json", ".md": "markdown", ".py": "python", ".sh": "sh", ".yml": "yaml"}
USAGE = (
    "用法:\n"
    "    python3 -I tools/spec_include.py            # 重写 docs/04-spec/*.md\n"
    "    python3 -I tools/spec_include.py --check    # 只检查是否同步；不同步退出码 1\n"
)


def card_owned(errors: list) -> set:
    """所有任务卡 owns 的并集（仓库根下的相对路径）。"""
    owned = set()
    if not TASKS.is_dir():
        return owned
    for path in sorted(TASKS.glob("*.json")):
        if path.name == "frozen.json" or path.name.startswith("_"):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            errors.append(f"读不了任务卡文件 {path.name}: {e}")
            continue
        for task in data.get("tasks", []) if isinstance(data, dict) else []:
            owned.update(task.get("owns", []))
    return owned


def expand(text: str, name: str, owned: set, errors: list, kept: list) -> str:
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        line_no = i + 1
        line = lines[i]
        m = DIRECTIVE.match(line)
        if not m:
            out.append(line)
            i += 1
            continue
        rel = m.group(1)
        src = REPO / rel
        out.append(line)
        i += 1
        # 紧跟着的旧代码块：先找出它的范围
        start = i
        if i < len(lines) and lines[i].startswith("```"):
            fence_len = len(lines[i]) - len(lines[i].lstrip("`"))
            fence_line = i + 1
            i += 1
            close_re = re.compile(r"^ {0,3}`{%d,}[ \t]*$" % fence_len)
            closed = False
            while i < len(lines):
                if close_re.match(lines[i].rstrip("\r")):
                    closed = True
                    break
                i += 1
            if not closed:
                errors.append(f"{name}:{line_no}: include {rel}: 找不到收尾围栏（围栏第 {fence_line} 行）")
                i = len(lines)
                continue
            i += 1
        if not src.is_file():
            errors.append(f"{name}: include 指向的文件不存在: {rel}")
            continue
        if rel in owned and i > start:
            # 归卡文件的桩：原样留着，不比较
            out.extend(lines[start:i])
            kept.append(f"{name}: {rel}")
            continue
        body = src.read_text(encoding="utf-8").rstrip("\n")
        longest = max((len(run) for run in re.findall(r"`+", body)), default=0)
        fence = "`" * max(3, longest + 1)
        out.append(f"{fence}{LANG.get(src.suffix, '')}")
        out.extend(body.split("\n"))
        out.append(fence)
    return "\n".join(out)


def main() -> int:
    args = sys.argv[1:]
    if args not in ([], ["--check"]):
        sys.stderr.write(USAGE)
        return 2
    check = args == ["--check"]
    errors, stale, kept = [], [], []
    owned = card_owned(errors)
    if errors:
        # 不知道哪些是归卡文件，就不能分辨哪些代码块该留着：什么都不写
        for e in errors:
            print("ERROR", e)
        return 1
    expanded = []
    for md in sorted(SPEC.glob("*.md")):
        old = md.read_text(encoding="utf-8")
        new = expand(old, md.name, owned, errors, kept)
        expanded.append((md, old, new))
    for e in errors:
        print("ERROR", e)
    if errors:
        return 1
    for md, old, new in expanded:
        if new != old:
            if check:
                stale.append(md.name)
            else:
                md.write_text(new, encoding="utf-8")
                print(f"updated {md.name}")
    for s in stale:
        print("STALE", s)
    if check:
        print(f"跳过 {len(kept)} 个归卡文件的代码块（骨架时的桩，不随实现更新）")
    return 1 if (errors or stale) else 0


if __name__ == "__main__":
    sys.exit(main())
