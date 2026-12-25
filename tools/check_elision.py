#!/usr/bin/env python3
"""查文档和代码里的省略写法。

用法:
    python3 -I tools/check_elision.py [路径...]    # 默认查 docs/ 和 crates/；相对路径按仓库根目录算
查 .md、.rs，和 tasks 目录下的 .json（任务卡）。
默认遍历跳过 target、evidence 和仓库根下的 docs/proposals（evidence 是调研记录，逐字引外部原文；proposals 给人看，不给卡用，搬进规格以后照查）。
仓库根目录：--root 或环境变量 REPO_ROOT，默认是本脚本的上一级目录。

.md 文件:
    三个及以上的点、…（两个点的 ..、..=、../ 本来就不会命中；JSON 示例里的照样命中）、
    （略）、(略)、略。（“忽略。”“策略。”不算）、同上、以此类推、TODO、TBD、待补、// 加省略号、/* 省略号 */、# 加省略号；
    “等等”只在表格行（以 | 开头）或代码块里算，“待定”只在代码块里算。
.rs 文件:
    // 加省略号、/* 省略号 */、unimplemented!、注释里的 TODO/FIXME。todo!() 是桩的约定，不算。
tasks 目录下的 .json 文件:
    （略）、(略)、略。、同上、以此类推、待补；
    指代别的用例的“上一条”“上一个用例”“前一个用例”（用例要沿用别的用例时点名写“同用例 `<名字>` 的 given”）。
    “上一条”后面紧跟事件、消息、提交、记录、命令、日志、输入、行或反引号的是正常说法（例如“上一条事件”），不算。
    省略号不查：用例里要引代码和属性的写法。这类文件没有放行标记。
行尾写 <!-- elision-ok --> 或 // elision-ok 放行这一行。
一行只报第一条命中的规则。命中打印“文件:行号: 规则: 该行内容”，有命中退出码 1。
"""
import argparse
import os
import pathlib
import re
import sys

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
DOTS = r"(?:\.{3,}|…)"
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
OK_MARKS = ("<!-- elision-ok -->", "// elision-ok")
COMMENT_DOTS = [("// 省略", rf"//\s*{DOTS}", "all"), ("/* 省略 */", rf"/\*\s*{DOTS}\s*\*/", "all")]
MD_RULES = [(n, re.compile(p), w) for n, p, w in COMMENT_DOTS + [
    ("# 省略", rf"#\s*{DOTS}", "all"),
    ("省略号", DOTS, "all"),
    ("略", r"（略）|\(略\)|(?<![忽策])略。", "all"),
    ("同上", "同上", "all"),
    ("以此类推", "以此类推", "all"),
    ("等等", "等等", "table/code"),
    ("TODO/TBD", r"(?<![A-Za-z])(?:TODO|TBD)(?![A-Za-z])", "all"),
    ("待补", r"(?<!等)待补|(?<=等)待补(?!件)", "all"),
    ("待定", "待定", "code"),
]]
JSON_RULES = [r for r in MD_RULES if r[0] in ("略", "同上", "以此类推", "待补")] + [
    ("指代别的用例", re.compile(r"上一条(?!\s*(?:事件|消息|提交|记录|命令|日志|输入|行|`))|[上前]一个?用例"), "all"),
]
RS_RULES = [(n, re.compile(p), w) for n, p, w in COMMENT_DOTS + [
    ("unimplemented!", r"\bunimplemented!", "all"),
    ("注释里的 TODO/FIXME", r"(?://|/\*|^\s*\*).*(?<![A-Za-z])(?:TODO|FIXME)(?![A-Za-z])", "all"),
]]


def scan(path, rel, hits):
    md, fence = path.suffix == ".md", None
    for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        m = FENCE_RE.match(line) if md else None
        if m and (fence is None or (m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence))):
            fence = m.group(1) if fence is None else None
            continue
        if line.rstrip().endswith(OK_MARKS):
            continue
        where = {"all": True, "code": fence is not None,
                 "table/code": fence is not None or line.lstrip().startswith("|")}
        for name, rx, w in MD_RULES if md else JSON_RULES if path.suffix == ".json" else RS_RULES:
            if where[w] and rx.search(line):
                hits.append(f"{rel}:{n}: {name}: {line.strip()}")
                break


def main() -> int:
    ap = argparse.ArgumentParser(description="查省略写法")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    files = []
    for t in a.paths or ["docs", "crates"]:
        p = root / t
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files += [f for f in sorted(p.rglob("*"))
                      if (f.suffix in (".md", ".rs") or (f.suffix == ".json" and f.parent.name == "tasks"))
                      and f.is_file() and not {"target", "evidence"} & set(f.relative_to(p).parts)
                      and pathlib.Path(os.path.relpath(f, root)).parts[:2] != ("docs", "proposals")]
        elif a.paths:
            print(f"路径不存在：{t}", file=sys.stderr)
            return 2
    hits = []
    for f in files:
        scan(f, os.path.relpath(f, root), hits)
    for h in hits:
        print(h)
    print(f"查了 {len(files)} 个文件，命中 {len(hits)} 处")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
