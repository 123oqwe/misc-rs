#!/usr/bin/env python3
"""CI 用：确认关键测试真的跑了（docs/04-spec/16-ci-and-gates.md#ci 的 test 作业）。

读 nextest 的 JUnit（`target/nextest/ci/junit.xml`），名单有两处：
    docs/04-spec/13-invariants.md 总表的第 3 列：每个以 `| I<数字> |` 开头的行，第 3 列按 `；` 分段，
    每段开头的 `crates/<包>/tests/<文件>.rs` · 后面的反引号名字（全角括号里的不算）；名字要在那个 .rs 文件里有
    `fn <名字>` 才收，没有的（总表里写的是用例标签，不是函数名）跳过，交给 tools/required_tests.txt。
    tools/required_tests.txt：每行 `<二进制编号> <测试函数名>`；`<二进制编号> *` 表示这个二进制里至少出现一个
    测试，而且出现的每个都要通过。
名单里每一项都要在 JUnit 里出现且状态是通过（没有 failure、error、skipped）。缺的逐条打印，退出 1。

用法:
    python3 -I tools/check_required_tests.py target/nextest/ci/junit.xml [--root <目录>]
仓库根目录：--root 或环境变量 REPO_ROOT，默认是本脚本的上一级目录。
退出码：0 通过，1 有缺失或没通过，2 用法错或文件读不了。
"""
import argparse
import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
SEG_RE = re.compile(r"^`crates/([^`/]+)/tests/([^`]+)\.rs` · ")


# 总表里写的不是函数名、只是用例标签的几条（issue #194 第 12 条核对过，I1 到 I14 里只有这四个）。
# 别的名字如果在 .rs 里找不到 fn <名字>，照样算要求（改名或删掉会报缺失），不悄悄跳过。
NON_FUNCTION_LABELS = {"approve_again_does_nothing", "one_started_one_unknown", "marker_written_once", "view"}


def invariants_requirements(root):
    """从 13-invariants.md 的总表里抽 `<包>::<文件> <函数名>`。"""
    text = (root / "docs" / "04-spec" / "13-invariants.md").read_text(encoding="utf-8")
    reqs = []
    for line in text.splitlines():
        if not re.match(r"^\| I\d+ \|", line):
            continue
        cells = line.split("|")
        if len(cells) < 4:
            continue
        for seg in cells[3].strip().split("；"):
            seg = seg.strip()
            m = SEG_RE.match(seg)
            if not m:
                continue
            pkg, fname = m.group(1), m.group(2)
            src = root / "crates" / pkg / "tests" / (fname + ".rs")
            if not src.exists():
                continue
            body = src.read_text(encoding="utf-8")
            rest = seg[m.end():]
            depth = 0
            i = 0
            while i < len(rest):
                ch = rest[i]
                if ch == "（":
                    depth += 1
                elif ch == "）":
                    depth = max(0, depth - 1)
                elif ch == "`" and depth == 0:
                    j = rest.find("`", i + 1)
                    if j == -1:
                        break
                    name = rest[i + 1:j]
                    has_fn = re.search(r"\bfn " + re.escape(name) + r"\b", body) is not None
                    if has_fn or name not in NON_FUNCTION_LABELS:
                        reqs.append(f"{pkg}::{fname} {name}")
                    i = j
                i += 1
    return sorted(set(reqs))


def manual_requirements(root):
    """读 tools/required_tests.txt，返回 `<二进制编号> <名字|*>` 的列表。"""
    out = []
    p = root / "tools" / "required_tests.txt"
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"bad line in tools/required_tests.txt: {line}")
        out.append((parts[0], parts[1]))
    return out


def read_junit(path):
    tree = ET.parse(path)
    results = {}
    bins = {}
    for tc in tree.iter("testcase"):
        cls = tc.get("classname", "")
        name = tc.get("name", "")
        ok = not any(tc.find(tag) is not None for tag in ("failure", "error", "skipped"))
        results[(cls, name)] = ok
        bins.setdefault(cls, []).append((name, ok))
    return results, bins


def main() -> int:
    ap = argparse.ArgumentParser(description="确认关键测试真的跑了")
    ap.add_argument("junit")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    try:
        results, bins = read_junit(a.junit)
    except (OSError, ET.ParseError) as e:
        print(f"读不了 JUnit {a.junit}: {e}", file=sys.stderr)
        return 2
    try:
        inv = invariants_requirements(root)
        manual = manual_requirements(root)
    except (OSError, ValueError) as e:
        print(f"读不了名单: {e}", file=sys.stderr)
        return 2
    missing = []
    for item in inv:
        cls, name = item.split(" ", 1)
        if results.get((cls, name)) is not True:
            missing.append(item)
    for cls, name in manual:
        if name == "*":
            entries = bins.get(cls, [])
            if not entries:
                missing.append(f"{cls} *")
            else:
                for tname, ok in entries:
                    if not ok:
                        missing.append(f"{cls} {tname}")
        elif results.get((cls, name)) is not True:
            missing.append(f"{cls} {name}")
    for item in sorted(set(missing)):
        print(f"missing or not passed: {item}")
    print(f"required tests: {len(inv) + len(manual)} checked, {len(set(missing))} missing or not passed")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
