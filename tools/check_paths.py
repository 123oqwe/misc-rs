#!/usr/bin/env python3
"""CI 用：检查一张任务卡的分支只改了本卡该改的文件。

用法:
    python3 -I tools/check_paths.py --task P1-K05 --base origin/main [--head HEAD]
    python3 -I tools/check_paths.py --no-card --base origin/main [--head HEAD]
--task 省略时从当前分支名 task/<id> 里取。
--no-card 用于没有卡号的 PR：改动里任何一个文件在 `crates/` 下就逐个打印并以 1 退出
（issue #320；以后没卡号的分支不能改 `crates/`）。不按分支名前缀做白名单，只看改了什么文件。
比较的是 git diff --name-only --no-renames base...head
（改名算“删旧的 + 加新的”，两边都要合规）。
规则（docs/tasks/SCHEMA.md 第 4 节）:
    trunk: true 的卡 —— 主干卡，不查归属；
    骨架卡（G）—— 不查归属（creates 说的是文件在哪个 PR 里得到最终内容，不限制 PR 改哪些文件）；
    集成卡（X）—— 改动的文件都要在它的 tests 里；
    其余的卡 —— 改动的文件都要在它的 owns ∪ tests 里。
仓库根目录：--root 或环境变量 REPO_ROOT，默认是本脚本的上一级目录。
退出码：0 通过，1 有越界文件，2 用法错或 git 出错。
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


def main() -> int:
    ap = argparse.ArgumentParser(description="检查分支只改了本卡的文件")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--task")
    group.add_argument("--no-card", action="store_true", help="没有卡号的 PR：不许改 crates/ 下的文件")
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    try:
        if a.no_card:
            changed = [p for p in git(root, "diff", "--name-only", "--no-renames", f"{a.base}...{a.head}").splitlines() if p]
            bad = sorted(p for p in changed if p.startswith("crates/"))
            for p in bad:
                print(f"没有卡号的 PR 不许改 {p}")
            print("没有卡号的 PR 不许改 crates/，请开 task/<卡号> 分支")
            return 1 if bad else 0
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
        if card.get("trunk") is True or tid[3] == "G":
            print(f"{tid}: {'主干卡' if card.get('trunk') is True else '骨架卡'}，不查归属")
            return 0
        changed = [p for p in git(root, "diff", "--name-only", "--no-renames", f"{a.base}...{a.head}").splitlines() if p]
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"git 出错：{getattr(e, 'stderr', '') or e}".rstrip(), file=sys.stderr)
        return 2
    allowed = set(card["tests"]) | (set() if tid[3] == "X" else set(card["owns"]))
    bad = sorted(p for p in changed if p not in allowed)
    why = "不在本集成卡的 tests 里" if tid[3] == "X" else "不在本卡的 owns 或 tests 里"
    for p in bad:
        print(f"{tid}: 不许改 {p}（{why}）")
    print(f"{tid}: 改了 {len(changed)} 个文件，越界 {len(bad)} 个")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
