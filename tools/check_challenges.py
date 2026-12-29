#!/usr/bin/env python3
"""每张任务卡有没有挑战，字段、种类、点名的用例和时机对不对。

用法：python3 -I tools/check_challenges.py [--root <仓库>] [<文件.json> ...]
      python3 -I tools/check_challenges.py --selftest
"""
import argparse
import copy
import json
import pathlib
import re
import sys

KIND = {"hidden", "reference", "property", "metamorphic", "mutation", "fault", "differential",
        "static", "side_effect", "pair", "reconcile", "review"}
WHEN = {"pr", "batch", "nightly"}
NEW = {"kind", "catches", "how", "red", "when"}


def read(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def cards(root):
    out = {}
    tasks = root / "docs/tasks"
    for f in sorted(tasks.glob("p15-*.json")):
        if not re.fullmatch(r"p15-(?:0|1|2a|2b|3|4|5)-[a-z0-9-]+\.json", f.name):
            continue
        d = read(f)
        for c in d.get("tasks", []) if isinstance(d, dict) else []:
            if isinstance(c, dict) and c.get("id"):
                out[c["id"]] = c
    b0 = root / "docs/proposals/p15/batch0-cards.json"
    if b0.is_file():
        for c in read(b0).get("tasks", []):
            out[c["id"]] = c
    return out


def registered(root):
    for p in (root / "docs/tasks/blocks.json", root / "docs/proposals/p15/blocks.json"):
        if p.is_file():
            d = read(p)
            return {o["name"] for o in d.get("outer", []) if isinstance(o, dict) and "name" in o}
    return set()


def check(i, L, c, outer):
    bad = []
    def e(t):
        bad.append(f"{i}: {t}")
    if c is None:
        return [f"{i}: no such card"]
    if not isinstance(L, list) or not L:
        return [f"{i}: no challenges"]
    names = {x.get("name") for x in c.get("cases", []) if isinstance(x, dict)}
    kinds, fresh = set(), 0
    for n, x in enumerate(L, 1):
        if not isinstance(x, dict) or not all(isinstance(v, str) for v in x.values()):
            e(f"entry {n}: fields are malformed")
            continue
        k = x.get("kind")
        kinds.add(k)
        if k not in KIND:
            e(f"entry {n}: unknown kind {k}")
            continue
        if set(x) == {"kind", "case"}:
            if x["case"] not in names and x["case"] not in outer:
                e(f"entry {n}: named case {x['case']} is not on this card or in outer checks")
        elif set(x) == NEW:
            fresh += 1
            if x["when"] not in WHEN:
                e(f"entry {n}: unknown when {x['when']}")
            for f, lo, hi in (("catches", 10, 90), ("how", 20, 200), ("red", 6, 90)):
                if not lo <= len(x[f]) <= hi:
                    e(f"entry {n}: {f} length {len(x[f])} is outside {lo}-{hi}")
            if re.search(r"同上|见设计|照规则|待定|略$", x["how"]) or re.search(r"同上|见设计|照规则|待定|略$", x["red"]):
                e(f"entry {n}: empty wording")
        else:
            e(f"entry {n}: fields are wrong {sorted(x)}")
    if c.get("tier") == "strong" and not fresh:
        e("strong card needs at least one fresh challenge")
    if any(isinstance(x, dict) and x.get("kind") == "crash" for x in c.get("cases", [])) and "fault" not in kinds:
        e("card with crash cases needs a fault challenge")
    if (c.get("benign") or any(isinstance(x, dict) and x.get("kind") == "benign" for x in c.get("cases", []))) and "pair" not in kinds:
        e("card with benign cases needs a pair challenge")
    return bad


def selftest():
    c = dict(tier="strong", cases=[dict(name="a", kind="ok"), dict(name="b", kind="crash"), dict(name="d", kind="benign")])
    new = dict(kind="reference", catches="an implementation that still passes by accident", how="pick a seed from the commit and compare ten thousand random cases against a wide-integer formula", red="any single mismatch", when="pr")
    good = [new, dict(kind="fault", case="b"), dict(kind="pair", case="d")]
    assert check("X", good, c, set()) == [], check("X", good, c, set())
    bads = [
        ([], "no challenges"),
        ([{**new, "kind": "x"}, *good], "unknown kind"),
        ([*good, dict(kind="hidden", case="zz")], "not on this card"),
        (good[1:], "strong card needs at least one fresh challenge"),
        ([new, good[2]], "needs a fault challenge"),
        (good[:2], "needs a pair challenge"),
        ([{"kind": "fault"}, *good], "fields are wrong"),
        ([None, *good], "fields are malformed"),
        ([{**new, "when": "x"}, *good[1:]], "unknown when"),
        ([{**new, "how": "too short"}, *good[1:]], "outside 20-200"),
        ([{**new, "red": "short"}, *good[1:]], "outside 6-90"),
        ([{**new, "how": "同上，" + "repeat the whole check again for every group"}, *good[1:]], "empty wording"),
    ]
    for rows, want in bads:
        b = check("X", rows, c, set())
        assert any(want in x for x in b), (want, b)
    print(f"selftest: {len(bads)} bad samples caught")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    root = pathlib.Path(a.root)
    C = cards(root)
    outer = registered(root)
    bad, seen = [], {}
    files = [pathlib.Path(f) for f in a.files] or [root / "docs/tasks/_p15-challenges.json"]
    for f in files:
        if not f.is_file():
            bad.append(f"missing challenge file: {f}")
            continue
        data = read(f)
        table = data.get("challenges", {}) if isinstance(data, dict) else {}
        if not isinstance(table, dict):
            bad.append(f"{f}: challenges must be an object")
            continue
        for i, L in table.items():
            if i in seen:
                bad.append(f"{i}: written twice in {seen[i]} and {f}")
            seen[i] = str(f)
            bad += check(i, L, C.get(i), outer)
    if not a.files:
        miss = sorted(set(C) - set(seen))
        fix_miss = [i for i in miss if C[i].get("kind") == "fix"]
        other_miss = [i for i in miss if C[i].get("kind") != "fix"]
        if fix_miss:
            bad += [f"{len(fix_miss)} 张修复卡缺挑战: {' '.join(fix_miss[:12])}..."]
        if other_miss:
            bad += [f"{len(other_miss)} cards have no challenge: {' '.join(other_miss[:12])}..."]
    print(f"{len(seen)} cards checked, {len(bad)} problems")
    for b in bad:
        print("  -", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
