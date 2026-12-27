#!/usr/bin/env python3
"""CI 用：检查一张任务卡的分支只改了本卡该改的文件。"""
import argparse
import collections
import datetime
import fnmatch
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
ID_PAT = r"(?:P[0-3]-[KRSCXG][0-9]{2}[a-z]?|P15-[ABCDEFGKLMNPRSTVWX][0-9]{2}[a-z]?)"
BRANCH_RE = re.compile(r"task/(" + ID_PAT + r")")
OLD_ID_RE = re.compile(r"^P[0-3]-")
TEST_RE = re.compile(r"^crates/[^/]+/tests/.+")
DATA_RE = re.compile(r"^crates/[^/]+/tests/data/.+")
MIG_RE = re.compile(r"^crates/agent-runner/src/db/v[0-9]+\.sql$")
FN_RE = re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)")
SPECIAL_LABELS = ("golden-ok", "rule-change-ok", "test-change-ok", "fix-main")
def git(root, *args):
    return subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root,
                          capture_output=True, text=True)
def gout(root, *args):
    p = git(root, *args)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip())
    return p.stdout
def find_card(root, tid):
    for f in sorted((root / "docs" / "tasks").glob("*.json")):
        if f.name == "frozen.json" or f.name.startswith("_"):
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for t in data.get("tasks", []) if isinstance(data, dict) else []:
            if t.get("id") == tid:
                return t
    return None
def cards_at(root, rev):
    out = {}
    for name in gout(root, "ls-tree", "-r", "--name-only", rev, "--", "docs/tasks").splitlines():
        base = name.rsplit("/", 1)[-1]
        if not name.endswith(".json") or base == "frozen.json" or base.startswith("_"):
            continue
        try:
            data = json.loads(gout(root, "show", f"{rev}:{name}"))
        except (RuntimeError, ValueError):
            continue
        for t in data.get("tasks", []) if isinstance(data, dict) else []:
            if isinstance(t, dict) and isinstance(t.get("id"), str): out[t["id"]] = t
    return out
def growth_issues(before, after, allow_funcs=(), allow_ignore=False):
    issues, bl, al = [], before.splitlines(), after.splitlines()
    if before and not after:
        return ["old test file removed"]
    funcs, bf, cur, depth = {}, {}, None, 0
    bm, am = collections.Counter(), collections.Counter()
    bset = {l.strip() for l in bl}
    for n, line in enumerate(bl, 1):
        m = FN_RE.match(line)
        if m:
            bf.setdefault(m.group(1), n)
            if depth == 0: cur = m.group(1)
        funcs[n] = cur
        depth += line.count("{") - line.count("}")
        if depth <= 0: cur, depth = None, 0
        if re.match(r"^(?:pub\s+)?mod\s+", line.strip()): bm[line.strip()] += 1
    af = {FN_RE.match(l).group(1) for l in al if FN_RE.match(l)}
    for name, n in bf.items():
        if name not in af and name not in allow_funcs:
            issues.append(f"line {n}: test function {name} removed")
    for l in al:
        s = l.strip()
        if re.match(r"^(?:pub\s+)?mod\s+", s): am[s] += 1
    for s, cnt in bm.items():
        if am[s] < cnt: issues.append(f"mod line removed: {s}")
    acount, need = collections.Counter(l.strip() for l in al if "assert" in l), collections.Counter()
    for n, line in enumerate(bl, 1):
        if "assert" not in line: continue
        s = line.strip(); need[s] += 1
        if acount[s] < need[s] and funcs.get(n) not in allow_funcs:
            issues.append(f"line {n}: assertion changed or removed: {s}")
    for n, line in enumerate(al, 1):
        s = line.strip()
        if not s or s in bset: continue
        if s.startswith("#[ignore") and not allow_ignore:
            issues.append(f"line {n}: added #[ignore]: {s}")
        elif s.startswith("#[cfg(") or s.startswith("#[cfg_attr("):
            issues.append(f"line {n}: test condition added: {s}")
    return issues
def replaces_for(card, path):
    return {r["test"].split("::", 1)[1].split("::")[-1]
            for r in card.get("replaces") or []
            if isinstance(r, dict) and isinstance(r.get("test"), str) and r["test"].startswith(path + "::")}
def _match_any(p, pats):
    for pat in pats:
        if not isinstance(pat, str):
            continue
        if p == pat or (pat.endswith("/") and p.startswith(pat)):
            return True
        if any(ch in pat for ch in "*?[") and fnmatch.fnmatchcase(p, pat):
            return True
    return False
def card_allows(tid, card, p, base_files):
    if not tid.startswith("P15-"):
        tests = set(card.get("tests") or [])
        owns = set() if tid.split("-", 1)[1][0] == "X" else set(card.get("owns") or [])
        return p in tests or p in owns
    if tid.startswith("P15-G"):
        if _match_any(p, list(card.get("creates") or []) + list(card.get("edits") or [])):
            return True
        return (p.endswith(".rs") and p in base_files) or p.startswith("docs/proposals/p15/") \
            or p == "docs/06-topology.md"
    pats = list(card.get("owns") or []) + list(card.get("edits") or []) + \
        list(card.get("tests") or []) + list(card.get("fixtures") or [])
    return _match_any(p, pats) or (card.get("kind") == "gate" and p == "docs/06-topology.md")
def _iso(s):
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError, AttributeError):
        return 0.0
def _gh(repo, pr, suffix):
    p = subprocess.run(["gh", "api", f"repos/{repo}/issues/{pr}/{suffix}", "--paginate"],
                       capture_output=True, text=True)
    try:
        return json.loads(p.stdout) if p.returncode == 0 else None
    except ValueError:
        return None
def check_labels(root, head):
    errors, valid, seen = [], set(), set()
    pr, evpath = os.environ.get("OA_PR"), os.environ.get("GITHUB_EVENT_PATH")
    if not pr and evpath and os.path.isfile(evpath):
        try:
            pr = str(json.load(open(evpath, encoding="utf-8"))["pull_request"]["number"])
        except (OSError, ValueError, KeyError, TypeError):
            pr = None
    if not pr:
        return errors, valid, seen
    repo = os.environ.get("GITHUB_REPOSITORY") or "123oqwe/openagent"
    owner = repo.split("/", 1)[0]
    head_sha = gout(root, "rev-parse", head).strip()
    commit_ts = int(gout(root, "log", "-1", "--format=%ct", head).strip())
    timeline, comments = _gh(repo, pr, "timeline"), _gh(repo, pr, "comments")
    if not isinstance(timeline, list):
        return errors, valid, seen
    if not isinstance(comments, list):
        comments = []
    active = {}
    for ev in timeline:
        label = (ev.get("label") or {}).get("name") if isinstance(ev, dict) and isinstance(ev.get("label"), dict) else None
        if label and ev.get("event") == "labeled":
            active[label] = ev
        elif label and ev.get("event") == "unlabeled":
            active.pop(label, None)
    for name in SPECIAL_LABELS:
        ev = active.get(name)
        if ev is None:
            continue
        seen.add(name)
        actor = (ev.get("actor") or {}).get("login") if isinstance(ev.get("actor"), dict) else None
        fresh = _iso(ev.get("created_at")) >= commit_ts
        actor_ok = actor == owner and ev.get("performed_via_github_app") is None
        comment_ok = any(isinstance(c, dict) and ((c.get("user") or {}).get("login") == owner)
                         and (c.get("body") or "").strip() == f"ok {name} {head_sha}" for c in comments)
        if not fresh:
            errors.append(f"{name} was set before {head_sha[:7]}")
        elif not actor_ok:
            errors.append(f"{name} was not set by the dispatcher")
        elif not comment_ok:
            errors.append(f"{name} has no ok comment for {head_sha[:7]}")
        else:
            valid.add(name)
    return errors, valid, seen
def spec_matches(root, rel, base, head):
    sip = pathlib.Path(__file__).resolve().with_name("spec_include.py")
    if not sip.is_file():
        return False
    try:
        spec = importlib.util.spec_from_file_location("si_paths", str(sip))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        m.REPO, m.SPEC, m.TASKS = root, root / "docs" / "04-spec", root / "docs" / "tasks"
        errs, kept = [], []
        owned = m.card_owned(errs)
        return not errs and m.expand(gout(root, "show", f"{base}:{rel}"), pathlib.PurePosixPath(rel).name,
                                     owned, errs, kept) == gout(root, "show", f"{head}:{rel}")
    except Exception:
        return False
def main() -> int:
    ap = argparse.ArgumentParser(description="检查分支只改了本卡的文件")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--task")
    group.add_argument("--no-card", action="store_true")
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT))
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    try:
        if a.no_card:
            changed = [p for p in git(root, "diff", "--name-only", "--no-renames",
                                      f"{a.base}...{a.head}").stdout.splitlines() if p]
            bad = sorted(p for p in changed if p.startswith("crates/"))
            for p in bad:
                print(f"没有卡号的 PR 不许改 {p}")
            print("没有卡号的 PR 不许改 crates/，请开 task/<卡号> 分支")
            return 1 if bad else 0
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
        old = bool(OLD_ID_RE.match(tid))
        if old and card.get("trunk") is True:
            print(f"{tid}: 主干卡，不查归属")
            return 0
        if old and tid.split("-", 1)[1][0] == "G":
            print(f"{tid}: 骨架卡，不查归属")
            return 0
        base, head = a.base, a.head
        changed = [p for p in gout(root, "diff", "--name-only", "--no-renames", f"{base}...{head}").splitlines() if p]
        base_files = set(gout(root, "ls-tree", "-r", "--name-only", base).splitlines())
        head_files = set(gout(root, "ls-tree", "-r", "--name-only", head).splitlines())
        errors, valid, seen = check_labels(root, head)
        card_files = [p for p in changed if p.startswith("docs/tasks/") and p.endswith(".json")]
        bad, fix_paths = [], None
        if card_files:
            if "fix-main" in valid:
                base_cards, head_cards = cards_at(root, base), cards_at(root, head)
                new_ids = sorted(set(head_cards) - set(base_cards))
                modified = [i for i in head_cards if i in base_cards and head_cards[i] != base_cards[i]]
                if len(new_ids) != 1:
                    errors.append("one new card per fix")
                elif modified:
                    errors.append("a fix may only add its own card")
                elif head_cards[new_ids[0]].get("kind") != "fix":
                    errors.append("a fix may only add its own card")
                else:
                    nc = head_cards[new_ids[0]]
                    fix_paths = set(card_files) | {p for p in changed if card_allows(new_ids[0], nc, p, base_files)}
            elif "fix-main" not in seen:
                errors.append("cards and code go in separate pull requests")
        for n, sub in enumerate(gout(root, "rev-list", "--reverse", f"{base}..{head}").splitlines(), 1):
            msg = gout(root, "log", "-1", "--format=%s", sub).strip()
            if msg.startswith("base:"):
                errors.append(f"base: commit is not allowed in main: {sub[:10]} {msg}")
        for p in sorted(changed):
            if fix_paths is not None and p in fix_paths:
                continue
            in_base = p in base_files
            before = gout(root, "show", f"{base}:{p}") if in_base else None
            after = gout(root, "show", f"{head}:{p}") if p in head_files else ""
            allowed = card_allows(tid, card, p, base_files) or \
                (in_base and DATA_RE.match(p) is not None and "golden-ok" in valid) or \
                (p.startswith("docs/04-spec/") and p.endswith(".md") and spec_matches(root, p, base, head))
            if not allowed:
                bad.append(p)
            if DATA_RE.match(p):
                if in_base and before != after and "golden-ok" not in valid:
                    errors.append(f"samples on main never change: {p}")
                elif not in_base:
                    errors.append(f"new samples go to tests/data/: {p}")
            if MIG_RE.match(p) and in_base and before != after:
                errors.append(f"migrations on main never change: {p}")
            if TEST_RE.match(p) and in_base and "test-change-ok" not in valid:
                for issue in growth_issues(before or "", after or "", replaces_for(card, p),
                                           p == "crates/agent-std/tests/provider_live.rs"):
                    errors.append(f"{p}: {issue}")
            if pathlib.PurePosixPath(p).name == "RESULT.json":
                errors.append(f"RESULT.json is not allowed in main: {p}")
        char = tid.split("-", 1)[1][0]
        for p in sorted(set(bad)):
            if old:
                why = "不在本集成卡的 tests 里" if char == "X" else "不在本卡的 owns 或 tests 里"
            else:
                why = "不在本卡的 owns、edits、tests、fixtures 里（骨架卡按 creates、edits）"
            print(f"{tid}: 不许改 {p}（{why}）")
        for e in errors:
            print(f"{tid}: {e}")
        print(f"{tid}: 改了 {len(changed)} 个文件，越界 {len(set(bad))} 个")
        return 1 if (bad or errors) else 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"git 出错：{e}", file=sys.stderr)
        return 2
if __name__ == "__main__":
    sys.exit(main())
