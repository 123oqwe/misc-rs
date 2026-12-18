#!/usr/bin/env python3
"""扫出源码文件之间“谁引用谁”。只作附录和提醒，不参与算依赖。

这是启发式扫描，不是编译器输出，会漏也会错：
1. 包 = crates/<包>/。包的上下游从各 Cargo.toml 的 [dependencies] 里的路径依赖读
   （包里写 workspace = true 的，到根 Cargo.toml 的 [workspace.dependencies] 找 path）。上游按传递算。
2. 去掉注释、字符串、字符字面量后，在 crates/<包>/src/**/*.rs 的最外层（不在任何 {} 里）
   找 pub 或 pub(...) 开头的 struct|enum|trait|type|fn|const|static 名字，当作这个文件定义的公开条目。
   impl 块里的方法、内联 mod {} 里的条目都不算。
3. 文件 A 引用文件 B = A 的代码（去掉注释和字符串后）里出现了 B 定义的条目名（完整标识符），
   A 自己没定义同名条目，并且 A、B 同包或 B 在 A 的上游包。
   同名条目有多个候选文件时全都记上，并在 A 的 ambiguous 里列出这个名字。
4. 另外检查上游包的文件里有没有出现下游包定义的条目名（应为没有），结果打到标准错误。

用法:
    python3 -I tools/usegraph.py > docs/04-spec/_generated/usegraph.json
    python3 -I tools/usegraph.py --md          # 打印一张 Markdown 表
仓库根目录：--root 或环境变量 REPO_ROOT，默认是本脚本的上一级目录。
"""
import argparse
import json
import os
import pathlib
import re
import sys
import tomllib
from collections import defaultdict

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
TOKEN = re.compile(r'''(?P<c>//[^\n]*)|(?P<s>b?r(?P<h>\#*)".*?"(?P=h)|b?"(?:\\.|[^"\\])*"|b?'(?:\\.[^']*|[^'\\])')'''
                   r"|[A-Za-z_]\w*|\s+|.", re.S)
ITEM = re.compile(r'\bpub(?:\s*\([^)]*\))?\s+(?:(?:unsafe|async|const|extern(?:\s+"")?)\s+)*'
                  r"(?:struct|enum|trait|type|fn|const|static)\s+(?:mut\s+)?([A-Za-z_]\w*)")
IDENT = re.compile(r"[A-Za-z_]\w*")


def strip(src):
    """去掉注释（块注释可嵌套）、字符串和字符字面量。"""
    out, i = [], 0
    while i < len(src):
        if src.startswith("/*", i):
            depth, i = 1, i + 2
            while i < len(src) and depth:
                step = src.startswith(("/*", "*/"), i)
                depth += src.startswith("/*", i) - src.startswith("*/", i)
                i += 2 if step else 1
            out.append(" ")
            continue
        m = TOKEN.match(src, i)
        out.append(" " if m.group("c") else '""' if m.group("s") else m.group())
        i = m.end()
    return "".join(out)


def top_level(code):
    depth, out = 0, []
    for ch in code:
        depth -= ch == "}"
        out.append(ch if depth == 0 or ch == "\n" else " ")
        depth += ch == "{"
    return "".join(out)


def crate_graph(root):
    ws, dirs, deps = {}, {}, {}
    if (root / "Cargo.toml").is_file():
        wd = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf-8")).get("workspace", {}).get("dependencies", {})
        ws = {k: (root / v["path"]).resolve() for k, v in wd.items() if isinstance(v, dict) and "path" in v}
    for ct in sorted((root / "crates").glob("*/Cargo.toml")):
        dirs[ct.parent.resolve()] = ct.parent.name
    for d, name in dirs.items():
        out = set()
        for k, v in tomllib.loads((d / "Cargo.toml").read_text(encoding="utf-8")).get("dependencies", {}).items():
            if isinstance(v, dict):
                p = (d / v["path"]).resolve() if "path" in v else ws.get(k) if v.get("workspace") else None
                if p in dirs:
                    out.add(dirs[p])
        deps[name] = sorted(out)
    up = {}

    def upstream(c):
        if c not in up:
            up[c] = set()
            for d in deps[c]:
                up[c] |= {d} | upstream(d)
        return up[c]

    return deps, {c: upstream(c) for c in deps}


def main() -> int:
    ap = argparse.ArgumentParser(description="源码文件之间谁引用谁（启发式）")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    deps, up = crate_graph(root)
    code, crate_of = {}, {}
    for c in deps:
        for f in sorted((root / "crates" / c / "src").rglob("*.rs")):
            rel = f.relative_to(root).as_posix()
            code[rel], crate_of[rel] = strip(f.read_text(encoding="utf-8")), c
    defines = {rel: sorted({m.group(1) for m in ITEM.finditer(top_level(src))}) for rel, src in code.items()}
    by_name = defaultdict(list)
    for rel, names in defines.items():
        for n in names:
            by_name[n].append(rel)
    files, down = {}, []
    for rel, src in code.items():
        c, uses, amb = crate_of[rel], defaultdict(set), set()
        for name in sorted((set(IDENT.findall(src)) & by_name.keys()) - set(defines[rel])):
            cands = [g for g in by_name[name] if crate_of[g] == c or crate_of[g] in up[c]]
            for g in cands:
                uses[g].add(name)
            if len(cands) > 1:
                amb.add(name)
            down += [f"{rel} 用到 {name}，它定义在下游包 {crate_of[g]} 的 {g}"
                     for g in by_name[name] if c in up[crate_of[g]]]
        files[rel] = {"defines": defines[rel], "uses": {g: sorted(n) for g, n in uses.items()}}
        if amb:
            files[rel]["ambiguous"] = sorted(amb)
    for line in down or ["下游引用：无"]:
        print(("提醒：" if down else "") + line, file=sys.stderr)
    if not a.md:
        print(json.dumps({"crates": deps, "files": files}, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    print("| 文件 | 定义的公开条目 | 引用了哪些文件（条目） |")
    print("|---|---|---|")
    for rel in sorted(files):
        f = files[rel]
        used = "；".join(f"`{g}`（{', '.join(n)}）" for g, n in sorted(f["uses"].items()))
        amb = f"；有歧义：{', '.join(f['ambiguous'])}" if "ambiguous" in f else ""
        print(f"| `{rel}` | {', '.join(f['defines']) or '—'} | {(used or '—') + amb} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
