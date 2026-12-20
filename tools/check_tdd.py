#!/usr/bin/env python3
"""CI 用：检查一张任务卡的分支先红后绿（docs/tasks/SCHEMA.md 第 4 节）。

规则:
    至少两个提交；
    第一个提交只许动本卡 tests 里的文件，而且必须真的改到本卡 tests 里的文件（空提交不行）；
    之后的提交都不许动任何测试文件（crates/*/tests/**）。
提交序列取 git rev-list --reverse base..head；每个提交改了哪些文件取 git diff-tree --no-renames
（合并提交 diff-tree 不列文件，等于不查）。

用法:
    python3 -I tools/check_tdd.py --task P1-K05 --base origin/main [--head HEAD]
--task 省略时从当前分支名 task/<id> 里取。
不查两次提交的卡：骨架卡（G）、集成卡（X）、trunk: true 的主干卡（它们的归属由 check_paths.py 查）。
仓库根目录：--root 或环境变量 REPO_ROOT，默认是本脚本的上一级目录。
退出码：0 通过，1 违反规则，2 用法错或 git 出错。
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
BRANCH_RE = re.compile(r"task/(P[0-3]-[KRSCXG][0-9]{2}[a-z]?)")
TEST_RE = re.compile(r"crates/[^/]+/tests/.+")


def git(root, *args):
    return subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root,
                          capture_output=True, text=True, check=True).stdout


def find_card(root, tid):
    for f in sorted((root / "docs" / "tasks").glob("*.json")):
        if f.name == "frozen.json" or f.name.startswith("_"):
            continue
        for t in json.loads(f.read_text(encoding="utf-8")).get("tasks", []):
            if t.get("id") == tid:
                return t
    return None


def exempt(t):
    """不查两次提交的原因；要查时返回 None。"""
    if t.get("trunk") is True:
        return "主干卡"
    return {"G": "骨架卡", "X": "集成卡"}.get(t["id"][3])


def main() -> int:
    ap = argparse.ArgumentParser(description="检查先红后绿的两次提交")
    ap.add_argument("--task")
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    try:
        tid = a.task
        if not tid:
            m = BRANCH_RE.fullmatch(git(root, "rev-parse", "--abbrev-ref", "HEAD").strip())
            if not m:
                print("分支名不是 task/<id>，请用 --task 指定", file=sys.stderr)
                return 2
            tid = m.group(1)
        card = find_card(root, tid)
        if card is None:
            print(f"没有这张卡：{tid}", file=sys.stderr)
            return 2
        if exempt(card):
            print(f"{tid}: {exempt(card)}，不查两次提交")
            return 0
        commits = git(root, "rev-list", "--reverse", f"{a.base}..{a.head}").split()
        changes = [git(root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", "--no-renames", c).splitlines()
                   for c in commits]
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"git 出错：{getattr(e, 'stderr', '') or e}".rstrip(), file=sys.stderr)
        return 2
    bad, tests = [], set(card["tests"])
    if tests and not (changes and tests & set(changes[0])):
        bad.append("第 1 个提交没有改本卡 tests 里的任何文件（空提交也不行）")
    if len(commits) < 2:
        bad.append(f"只有 {len(commits)} 个提交，至少要两个（先红后绿）")
    for n, (c, files) in enumerate(zip(commits, changes), 1):
        for p in files:
            if n == 1 and p not in tests:
                bad.append(f"第 1 个提交 {c[:10]}: 只许动本卡 tests 里的文件，却改了 {p}")
            elif n > 1 and TEST_RE.fullmatch(p):
                bad.append(f"第 {n} 个提交 {c[:10]}: 不许再动测试文件，却改了 {p}")
    for b in bad:
        print(f"{tid}: {b}")
    print(f"{tid}: {len(commits)} 个提交，问题 {len(bad)} 处")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
