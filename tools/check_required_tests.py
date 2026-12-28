#!/usr/bin/env python3
"""CI 用：确认关键测试真的跑了（docs/04-spec/16-ci-and-gates.md#ci 的 test 作业）。

读 nextest 的 JUnit（`target/nextest/ci/junit.xml`），名单有两处：
    docs/04-spec/13-invariants.md 总表的第 3 列：每个以 `| I<数字> |` 开头的行，第 3 列按 `；` 分段，
    每段开头的 `crates/<包>/tests/<文件>.rs` · 后面的反引号名字（全角括号里的不算）；名字要在那个 .rs 文件里有
    `fn <名字>` 才收，没有的（总表里写的是用例标签，不是函数名）跳过，交给 tools/required_tests.txt。
    tools/required_tests.txt：每行 `<二进制编号> <测试函数名>`；`<二进制编号> *` 表示这个二进制里至少出现一个
    测试，而且出现的每个都要通过。
名单里每一项都要在 JUnit 里出现且状态是通过（没有 failure、error、skipped）。缺的逐条打印，退出 1。

总表第 3 列里每一段都要能认出来（`crates/<包>/tests/<文件>.rs` · 加反引号里的名字）：
- 文件不存在：`<包>::<文件>` 记进缺失，退出 1（名单不会跟着变短还绿）；
- 写法对不上（不是上面那种写法，也不在 NON_TEST_SEGMENTS 里）：打印这一段，退出 2；
- 一条 `| I<数字> |` 的总表行都没找到：退出 2（总表格式变了不能悄悄变成空名单）。

用法:
    python3 -I tools/check_required_tests.py target/nextest/ci/junit.xml [--root <目录>]
仓库根目录：--root 或环境变量 REPO_ROOT，默认是本脚本的上一级目录。
退出码：0 通过，1 有缺失或没通过，2 用法错、文件读不了或总表写法对不上。
"""
import argparse
import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

try:
    import tomllib
except ImportError:  # pragma: no cover
    print("要 Python 3.11 以上", file=sys.stderr)
    raise SystemExit(2)

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
SEG_RE = re.compile(r"^`crates/([^`/]+)/tests/([^`]+)\.rs` · ")


# 总表里写的不是函数名、只是用例标签的几条（issue #194 第 12 条核对过，I1 到 I14 里只有这四个）。
# 别的名字如果在 .rs 里找不到 fn <名字>，照样算要求（改名或删掉会报缺失），不悄悄跳过。
NON_FUNCTION_LABELS = {"approve_again_does_nothing", "one_started_one_unknown", "marker_written_once", "view"}
# 总表第 3 列里不是「`路径` · 测试名」写法、也不指一个测试文件的段。现在只有 I8 的这一条：
# 它说的是每个 decide 向量的期望事件（golden 和向量用例守着），不是一个 crates/*/tests/*.rs 里的函数。
NON_TEST_SEGMENTS = {"每个 decide 向量的期望事件"}


def invariants_requirements(root):
    """从 13-invariants.md 的总表里抽 `<包>::<文件> <函数名>`。

    返回 (reqs, missing_files, unknown_segments, rows)：找不到的测试文件记进 missing_files
    （`<包>::<文件>`），写法对不上的段记进 unknown_segments，rows 是找到的总表行数。
    """
    text = (root / "docs" / "04-spec" / "13-invariants.md").read_text(encoding="utf-8")
    reqs = []
    missing_files = []
    unknown_segments = []
    rows = 0
    for line in text.splitlines():
        if not re.match(r"^\| [IJ]\d+ \|", line):
            continue
        rows += 1
        cells = line.split("|")
        if len(cells) < 4:
            unknown_segments.append(line.strip())
            continue
        for seg in cells[3].strip().split("；"):
            seg = seg.strip()
            m = SEG_RE.match(seg)
            if not m:
                if seg and seg not in NON_TEST_SEGMENTS:
                    unknown_segments.append(seg)
                continue
            pkg, fname = m.group(1), m.group(2)
            src = root / "crates" / pkg / "tests" / (fname + ".rs")
            if not src.exists():
                missing_files.append(f"{pkg}::{fname}")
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
    return sorted(set(reqs)), sorted(set(missing_files)), unknown_segments, rows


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


def cargo_test_targets(root, pkg):
    tests_dir = root / "crates" / pkg / "tests"
    targets = []
    data = {}
    path = root / "crates" / pkg / "Cargo.toml"
    if path.is_file():
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    package = data.get("package", {}) if isinstance(data, dict) else {}
    autotests = package.get("autotests", True) if isinstance(package, dict) else True
    if autotests and tests_dir.is_dir():
        for child in tests_dir.iterdir():
            if child.is_file() and child.suffix == ".rs":
                targets.append((child.stem, f"tests/{child.name}"))
            elif child.is_dir() and (child / "main.rs").is_file():
                targets.append((child.name, f"tests/{child.name}/main.rs"))
    tests = data.get("test") or [] if isinstance(data, dict) else []
    if isinstance(tests, dict):
        tests = [tests]
    for entry in tests:
        if not isinstance(entry, dict) or not entry.get("name"):
            continue
        name = str(entry["name"])
        rel = entry.get("path")
        if not rel:
            if (tests_dir / f"{name}.rs").is_file():
                rel = f"tests/{name}.rs"
            elif (tests_dir / name / "main.rs").is_file():
                rel = f"tests/{name}/main.rs"
            else:
                rel = f"tests/{name}.rs"
        rel = str(rel)
        targets = [(n, p) for n, p in targets if n != name and p != rel]
        targets.append((name, rel))
    return targets


def requirement_keys(root, item):
    cls_part, name = item.split(" ", 1)
    if "::" not in cls_part:
        return [(cls_part, name)]
    pkg, fname = cls_part.split("::", 1)
    source = f"tests/{fname}.rs"
    targets = cargo_test_targets(root, pkg)
    keys = []
    if not targets:
        if "/" in fname:
            parts = fname.split("/")
            keys.append((f"{pkg}::{parts[0]}", "::".join(parts[1:] + [name])))
        else:
            keys.append((f"{pkg}::{fname}", name))
        return keys
    for target_name, target_path in targets:
        if target_path == source:
            keys.append((f"{pkg}::{target_name}", name))
        if target_path.endswith("/main.rs"):
            root_dir = target_path[:-len("/main.rs")]
            if source.startswith(root_dir + "/"):
                rel = source[len(root_dir) + 1:]
                if rel.endswith(".rs"):
                    rel = rel[:-3]
                parts = rel.split("/")
                if parts and parts[-1] == "mod":
                    parts = parts[:-1]
                module = "::".join(parts)
                keys.append((f"{pkg}::{target_name}", f"{module}::{name}" if module else name))
    out = []
    for key in keys:
        if key not in out:
            out.append(key)
    return out


def read_junit(path):
    tree = ET.parse(path)
    results = {}
    bins = {}
    for tc in tree.iter("testcase"):
        cls = tc.get("classname", "")
        name = tc.get("name", "")
        ok = not any(tc.find(tag) is not None for tag in ("failure", "error", "skipped"))
        key = (cls, name)
        results[key] = ok if key not in results else results[key] and ok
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
        inv, missing_files, unknown_segments, rows = invariants_requirements(root)
        manual = manual_requirements(root)
    except (OSError, ValueError) as e:
        print(f"读不了名单: {e}", file=sys.stderr)
        return 2
    if rows == 0:
        print("13-invariants.md 里一条 `| I<数字> |` 或 `| J<数字> |` 的总表行都没找到", file=sys.stderr)
        return 2
    if unknown_segments:
        for seg in unknown_segments:
            print(f"13-invariants.md 总表第 3 列的这一段写法对不上：{seg}", file=sys.stderr)
        return 2
    missing = list(missing_files)
    for item in inv:
        keys = requirement_keys(root, item)
        vals = [results.get(key) for key in keys]
        if not any(v is True for v in vals) or any(v is False for v in vals):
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
