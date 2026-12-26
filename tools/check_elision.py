#!/usr/bin/env python3
"""查文档和代码里的省略写法。

用法:
    python3 -I tools/check_elision.py [路径...]    # 默认查 docs/ 和 crates/；相对路径按仓库根目录算
查 .md、.rs，和 tasks 目录下的 .json（任务卡）及第 0 批权威卡。读错退出 2。
默认遍历只跳过 target、evidence。提议也查，包括第 0 批权威卡。P15 旧引文只扣路径、规则、命中原文和次数均一致的整组，--show-p15-hits 看扣除前的命中。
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
import hashlib
import os
import pathlib
import json
import re
import stat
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
    text = path.read_text(encoding="utf-8")
    valid_json = False
    if path.suffix == ".json":
        try:
            json.loads(text)
            valid_json = True
        except json.JSONDecodeError:
            pass  # 不完整的片段保留原文检查
    for n, line in enumerate(text.split("\n"), 1):
        m = FENCE_RE.match(line) if md else None
        if m and (fence is None or (m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence))):
            fence = m.group(1) if fence is None else None
            continue
        # 合法 JSON 按字符串解码一次，含键、重复键及混合转义；原始行只用于定位。
        if path.suffix == ".json":
            values = [] if valid_json else [line]
            for literal in re.finditer(r'"(?:[^"\\]|\\.)*"', line):
                try:
                    values.append(json.loads(literal.group()))
                except json.JSONDecodeError:
                    continue
            for name, rx, _ in JSON_RULES:
                if any(rx.search(value) for value in values):
                    hits.append(f"{rel}:{n}: {name}: {line.strip()}")
                    break
            continue
        if line.rstrip().endswith(OK_MARKS):
            continue
        where = {"all": True, "code": fence is not None,
                 "table/code": fence is not None or line.lstrip().startswith("|")}
        for name, rx, w in MD_RULES if md else RS_RULES:
            if where[w] and rx.search(line):
                hits.append(f"{rel}:{n}: {name}: {line.strip()}")
                break


# 仅用于 X42 的既存引文例外。独立复核路径、每个命中及次数，owner 分项批准后方可合入。
# 保留有序原文和规则，不固定行号，避免在非命中段落增行就改变整组摘要。
P15_HITS = {
    "docs/proposals/p15/00-overview.md": "f9a9ae4657348645711e7bd01b5cfd900ff05ab3b81013e09fd4cb4531602170",
    "docs/proposals/p15/00a-history.md": "9f1d936bfe617a3bb63e392f5a2900ac4639c6688e0d4313cd9f75e992042f50",
    "docs/proposals/p15/01-architecture.md": "54a44ef80a95a4c723f66015758805e814a257dcb7f3940a3305d105a4d13d51",
    "docs/proposals/p15/01a-extension-points.md": "16840e880225d20e4d7f494ed367936478e722da8f5c47e182e6f0e98f1930c5",
    "docs/proposals/p15/02-scope.md": "d4a5311a57d6dfd523c9ac41e69b5facdfa39bb41828c907b4e149f8ee2d6807",
    "docs/proposals/p15/02a-items.md": "86cd89ddc5395f8625fcc484e7afe1ff22cfc7fcebf9a51e8f95df9fbe6d90e7",
    "docs/proposals/p15/04-testing.md": "b60a1aa4f440cdf5a1392d55281c59c59caa857d73e597a1e09fe84d4ec49692",
    "docs/proposals/p15/05-docs-change.md": "b106461e59acc9b118f2f8d120b255813af6e950cbbe5565eaca7031c1ab0d21",
    "docs/proposals/p15/06-workflow.md": "ea498b3dcfad92c4f99df805a714c10e29d57070073ad5c04275350f4db28df0",
    "docs/proposals/p15/06a-rehearse.md": "8bb96c8ae0a0a3806e06d929f65c6e0afdd6226e145089898a4f2787791bcb02",
    "docs/proposals/p15/07-phase1-evidence.md": "81d2c1ded0ce3c6746c5f8e62613c6265fe86766f7c80eea5a575ea9b2a0ffc2",
    "docs/proposals/p15/09-does-it-hold.md": "e161cdb8fcc7b58964c3b725d508d2826d0352cde85a1a234053ce05a250a48f",
    "docs/proposals/p15/10-modules.md": "e60bb2199a742f6e2d1b29183513a73001c3c5681be8cbd65e96b507ff029fe3",
    "docs/proposals/p15/11-build-or-reuse.md": "4a39b84af92406fd7260367f4787728f86ebef034dadbf41e6529299c79ef91f",
    "docs/proposals/p15/13-features.md": "ce8c38b097949bc8f75ad45ac08cd8c42944d2b4db62241858ddc23bdb8e897f",
    "docs/proposals/p15/adr/0028-three-kinds-of-facts.md": "48ce8cf6610a1884b838b9e5b706f355bde9027b3b0f9b18c97de341db7a47a5",
    "docs/proposals/p15/adr/0033-packs-hooks-remote.md": "fc114a76a178e6491fbd493fedc3a9fe2791007e3b30df3c884a019fda897711",
    "docs/proposals/p15/adr/0036-memory-projects-forgetting.md": "886e9211a89ddfcf8af36d87a0713d84f2758dd7446eb881324cbb61c8ecdf60",
    "docs/proposals/p15/design/00-contract.md": "6771eebe60f07b07d47622427fc28ec6abddb1af6c96b7402db4bda0502e4c03",
    "docs/proposals/p15/design/act.md": "b2d3e4c6ef05497564302f8f239d60a0df5a9e52e9da974b5b7b402b924a4d12",
    "docs/proposals/p15/design/auto.md": "86e787f30b1a410dc047c3b87522521997488ac5d58f98c4c0c30e30d4bdc3ad",
    "docs/proposals/p15/design/base.md": "bcf86d7b65bd202cdb09835f2cf876a94ef96d5854ddf6ff3c71131b4c690eb3",
    "docs/proposals/p15/design/box.md": "8c00fec60d61015abe559e1cc068b15875261c6e46eb5101a371f213e9f547d9",
    "docs/proposals/p15/design/connect.md": "67ab602f1d359befe53ad87eaca4f87c64d595f78234e9b38efc1b9a21878167",
    "docs/proposals/p15/design/find.md": "42a3b838ba12ada2a0458ceae8062ffb135f5332ceaf7990b67ef4b32417915d",
    "docs/proposals/p15/design/flow.md": "16ea0c2e42e93bf642108e56b182df8f2a4bf6298ebe5202a5ebaf2db2829c10",
    "docs/proposals/p15/design/gateway.md": "699803a1f7f264a5456b9fedc7033bb91597d768c3dc77d0018a2ee883b47ef5",
    "docs/proposals/p15/design/ledger.md": "c1e1323436cc3a48d7cb080ff452b274250b71b16cd32ee32287cbebde737dc3",
    "docs/proposals/p15/design/memory.md": "fdbb46a6a3255a46186bc3acffca115e61d97d8dc9cc1386848dded78543b708",
    "docs/proposals/p15/design/route.md": "755a2fd3cb8082475b7b6db0c6abe9fba5cac331cff78edc592b18a237e0bdbc",
    "docs/proposals/p15/design/runner.md": "71ab6844714df519837066201a91f8a07b5eba981a0b0ffd98a6e18d73701b5d",
    "docs/proposals/p15/design/team.md": "8556560a0e664fd2440590465d3eba3e6df73c5b1baf49f6ad937312851968ee",
    "docs/proposals/p15/design/tools.md": "cc2c1002373cec5b2ce3060ca82a272840f4809ccc84f5395651d4d2884406d8",
    "docs/proposals/p15/design/verify.md": "09f9c1105a948aa3ba419a0840f36222ba07332f5528b93ea8d85d8dd7588e30",
    "docs/proposals/p15/owner-setup.md": "f51171554af910067a434870ee18521a15475de4ead5f7b0e495b87e00e56998",
    "docs/proposals/p15/prototype/00-readme.md": "f95a4ffbd80771a3642277002949371f35e7e9b3b1b4ffb2974aa8657320ddc1",
    "docs/proposals/p15/prototype/cli.md": "7a9708b03876d06d569de9d7332790394e15545331e7a5b7773d9a481c47d790",
    "docs/proposals/p15/prototype/phone.md": "e1f3fb9a4ad2db4dc49bf3368660ddd55eca750c4ce1770f43904c757af9e312",
    "docs/proposals/p15/review-2026-12-24.md": "6e9ab521b97d9dc3f2fab22690629cf076b49cfb921d7b6595c22c0935c06e58",
}


def failed(error):
    raise error


def documents(root, directory):
    for base, dirs, names in os.walk(directory, onerror=failed):
        dirs[:] = sorted(set(dirs) - {"target", "evidence"})
        for name in names:
            f = pathlib.Path(base, name)
            if f.suffix in (".md", ".rs") or (f.suffix == ".json" and
                    (f.parent.name == "tasks" or f == root / "docs/proposals/p15/batch0-cards.json")):
                if stat.S_ISREG(f.stat().st_mode):
                    yield f


def main() -> int:
    ap = argparse.ArgumentParser(description="查省略写法")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    ap.add_argument("--show-p15-hits", action="store_true", help="列出原始命中，不扣 P15 既存引文")
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    files = []
    for t in a.paths or ["docs", "crates"]:
        p = root / t
        try:
            mode = p.stat().st_mode
        except FileNotFoundError:
            if not a.paths:
                continue
            raise
        if stat.S_ISREG(mode):
            files.append(p)
        elif stat.S_ISDIR(mode):
            files.extend(sorted(documents(root, p)))
        elif a.paths:
            print(f"路径不是文件或目录：{t}", file=sys.stderr)
            return 2
    hits = []
    for f in files:
        rel = pathlib.Path(os.path.relpath(f, root)).as_posix()
        found = []
        scan(f, rel, found)
        if not a.show_p15_hits and rel in P15_HITS:
            lines = [hit.split(":", 2)[2] for hit in found]
            if hashlib.sha256(json.dumps(lines, ensure_ascii=False).encode()).hexdigest() == P15_HITS[rel]:
                continue
        hits.extend(found)
    for h in hits:
        print(h)
    print(f"查了 {len(files)} 个文件，命中 {len(hits)} 处")
    return 1 if hits else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeError) as error:
        print(f"check_elision: {error}", file=sys.stderr)
        sys.exit(2)
