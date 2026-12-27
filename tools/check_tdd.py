#!/usr/bin/env python3
"""CI 用：检查一张任务卡的分支先红后绿、交过的测试只许增加。退出码：0 通过，1 违反规则，2 用法错或 git 出错。"""
import argparse
import json
import os
import pathlib
import re
import runpy
import subprocess
import sys
DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
CP = runpy.run_path(str(pathlib.Path(__file__).resolve().with_name("check_paths.py")))
BRANCH_RE = CP["BRANCH_RE"]
TEST_RE = CP["TEST_RE"]
find_card = CP["find_card"]
gout = CP["gout"]
growth_issues = CP["growth_issues"]
replaces_for = CP["replaces_for"]
def exempt(tid, t):
    if tid.startswith("P15-"):
        return None
    if t.get("trunk") is True:
        return "主干卡"
    return {"G": "骨架卡", "X": "集成卡"}.get(tid.split("-", 1)[1][0])
def p15_test_paths(card):
    ps = {p for p in card.get("tests") or [] if isinstance(p, str)}
    for c in card.get("cases") or []:
        if isinstance(c, dict) and isinstance(c.get("where"), str) and c["where"].startswith("test:"):
            ps.add(c["where"][5:].split("::")[0])
    for p in list(card.get("creates") or []) + list(card.get("edits") or []):
        if isinstance(p, str) and (re.match(r"crates/[^/]+/tests/", p) or p.startswith("tools/tests/test_")):
            ps.add(p)
    return ps
def check_proof(card, proof):
    if not isinstance(proof, dict) or not isinstance(proof.get("cases"), dict):
        return ["proof is not a JSON object with cases"]
    errs, kind = [], card.get("kind")
    cases = [c for c in card.get("cases") or [] if isinstance(c, dict)]
    entries = proof["cases"]
    bad_idx = set((card.get("contract") or {}).get("bad_samples") or [])
    bad_names = {cases[i - 1].get("name") for i in bad_idx if isinstance(i, int) and 1 <= i <= len(cases)}
    for c in cases:
        name, e = c.get("name"), entries.get(c.get("name"))
        if kind == "docs" or (kind == "gate" and name not in bad_names):
            continue
        if c.get("expect") == "pass":
            if not isinstance(e, dict) or e.get("status") != "passed":
                errs.append(f"{name}: expect: pass must be green on the first round")
            elif not e.get("red_after_break"):
                errs.append(f"{name}: expect: pass needs an assertion red after a directed break")
        elif c.get("run"):
            if not isinstance(e, dict) or not e.get("run_ok"):
                errs.append(f"{name}: trial run case needs a successful run result")
        elif kind == "outer" and proof.get("by_all_merged"):
            if not isinstance(e, dict) or e.get("status") != "passed":
                errs.append(f"{name}: outer check with all by merged must be green first")
            elif not e.get("red_after_break"):
                errs.append(f"{name}: outer first green needs an assertion red after a directed break")
        elif not isinstance(e, dict):
            errs.append(f"{name}: no first-round result")
        elif e.get("status") == "passed":
            errs.append(f"{name}: passed on the first round; only expect: pass, gate bad samples, outer all-by-merged or trials may pass")
        elif e.get("status") != "failed":
            errs.append(f"{name}: first round must fail on an assertion, got {e.get('status')}")
        elif not e.get("assertion"):
            errs.append(f"{name}: compile failure or no assertion failure is not red")
    return errs
def main() -> int:
    ap = argparse.ArgumentParser(description="检查先红后绿的两次提交")
    ap.add_argument("--task")
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    ap.add_argument("--proof", nargs="?", const="target/tdd/proof.json", default=None)
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    try:
        tid = a.task
        if not tid:
            m = BRANCH_RE.fullmatch(gout(root, "rev-parse", "--abbrev-ref", "HEAD").strip())
            if not m:
                print("分支名不是 task/<id>，请用 --task 指定", file=sys.stderr)
                return 2
            tid = m.group(1)
        card = find_card(root, tid)
        if card is None:
            print(f"没有这张卡：{tid}", file=sys.stderr)
            return 1
        reason = exempt(tid, card)
        if reason:
            print(f"{tid}: {reason}，不查两次提交")
            return 0
        base, head = a.base, a.head
        p15 = tid.startswith("P15-")
        rev_flag = ["--no-merges"] if p15 else []
        commits = gout(root, "rev-list", "--reverse", *rev_flag, f"{base}..{head}").split()
        changes = [gout(root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r",
                        "--no-renames", c).splitlines() for c in commits]
        bad = []
        if not p15:
            tests = set(card["tests"])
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
        tests = p15_test_paths(card)
        base_files = set(gout(root, "ls-tree", "-r", "--name-only", base).splitlines())
        if not commits:
            bad.append("没有提交")
        if commits:
            first = changes[0]
            if not (set(first) & tests):
                bad.append("第 1 个提交没有改本卡 tests 里的任何文件（空提交也不行）")
            for p in first:
                if p not in tests:
                    bad.append(f"第 1 个提交 {commits[0][:10]}: 只许动本卡 tests 里的文件，却改了 {p}")
            if card.get("kind") not in ("tests", "docs") and len(commits) < 2:
                bad.append(f"只有 {len(commits)} 个提交，至少要两个（先红后绿）")
        def content(rev, p):
            try:
                return gout(root, "show", f"{rev}:{p}")
            except (RuntimeError, ValueError):
                return ""
        for idx, (c, files) in enumerate(zip(commits, changes), 1):
            prev = commits[idx - 2] if idx > 1 else base
            for p in files:
                if not (TEST_RE.match(p) or p in tests):
                    continue
                allow = replaces_for(card, p)
                if p in base_files and p not in tests and not allow:
                    bad.append(f"第 {idx} 个提交 {c[:10]}: 未授权改动旧测试 {p}")
                for issue in growth_issues(content(prev, p), content(c, p), allow,
                                           p == "crates/agent-std/tests/provider_live.rs"):
                    bad.append(f"第 {idx} 个提交 {c[:10]}: {p}: {issue}")
        if a.proof is not None:
            proof_path = pathlib.Path(a.proof)
            if not proof_path.is_absolute() and not proof_path.exists():
                proof_path = root / proof_path
            try:
                bad.extend(check_proof(card, json.loads(proof_path.read_text(encoding="utf-8"))))
            except (OSError, ValueError) as e:
                bad.append(f"proof unreadable: {e}")
        for b in bad:
            print(f"{tid}: {b}")
        print(f"{tid}: {len(commits)} 个提交，问题 {len(bad)} 处")
        return 1 if bad else 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"git 出错：{e}", file=sys.stderr)
        return 2
if __name__ == "__main__":
    sys.exit(main())
