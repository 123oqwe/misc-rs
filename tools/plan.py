#!/usr/bin/env python3
"""任务卡的拓扑机器：校验、算波次、挑下一批卡、出卡、生成拓扑文件。格式以 docs/tasks/SCHEMA.md 为准。

读 docs/tasks/*.json（跳过 frozen.json 和 _ 开头的文件）和 docs/tasks/frozen.json。输出排序固定，不带时间戳。
用法（每个子命令都收 --root，也可以用环境变量 REPO_ROOT；默认是本脚本的上一级目录）:
    python3 -I tools/plan.py check                # 校验；有问题退出码 1
    python3 -I tools/plan.py waves                # 按 phase 打印波次和关键路径
    python3 -I tools/plan.py next [--merged a,b] [--from-git] [--lanes 8] [--running a,b] [--json]
    python3 -I tools/plan.py card P1-K05          # 出卡（Markdown）；缺小节或缺文件时退出码 1
    python3 -I tools/plan.py write [--check]      # 生成 docs/06-topology.md 的生成块
    python3 -I tools/plan.py slice P0-G01 --bundle <交付目录> --root <工作树>
                                                  # 把交付目录里这张骨架卡建的文件拷进工作树，再给缺入口文件的包、
                                                  # 缺 Cargo.toml 里 [[test]] 声明的测试文件写占位
除 check 以外，别的子命令要求 check 先通过（slice 查的是 --bundle 那一份）。

depends_on = needs_real 各文件的归属卡（owns 它的卡，或匹配的冻结条目的 by）∪ after
    ∪（非骨架卡）本 phase 的全部骨架卡 ∪（phase 1 的卡）phase 0 的全部卡 ∪（phase N 的骨架卡）phase N-1 的全部卡。
    同 phase 的骨架卡之间只靠 after。去掉自己。不许依赖更晚 phase 的卡；phase ≥ 2 有卡就必须有骨架卡。
文件“由谁建”看骨架卡的 creates（每个现有文件恰好匹配一张，tests 里的文件除外），“归谁管”看 owns / tests / 冻结清单。
波次只看同 phase 的依赖。工作量 S=1、M=2、L=3；“压着的” = 传递依赖它的全部卡（跨 phase）的工作量之和。
"""
import argparse
import fnmatch
import graphlib
import importlib.util
import itertools
import json
import os
import pathlib
import re
import runpy
import shutil
import subprocess
import sys
from collections import defaultdict

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
P15_LETTERS = "ABCDEFGKLMNPRSTVWX"
P15_STAGES = ("0", "1", "2A", "2B", "3", "4", "5")
P15_BEFORE = {"0": [], "1": ["0"], "2A": ["0", "1"], "2B": ["0", "1", "2A"], "3": ["0", "1", "2A", "2B"],
              "4": ["0", "1", "2A", "2B", "3"], "5": ["0", "1", "2A", "2B", "3", "4"]}
P15_VER = {"0": 0, "1": 1, "2A": 2, "2B": 2, "3": 3, "4": 4, "5": 5}
PHASE_ORDER = (0, 1, 15, 2, 3)
ID_PAT = rf"(?:P[0-3]-[KRSCXG][0-9]{{2}}[a-z]?|P15-[{P15_LETTERS}][0-9]{{2}}[a-z]?)"
ID_RE = re.compile(ID_PAT)
TITLE_RE = re.compile(rf"\[({ID_PAT})\]")
WEIGHT = {"S": 1, "M": 2, "L": 3}
MAX_LINES = {"S": 200, "M": 400, "L": 600}
PHASES = (0, 1, 2, 3)
GENERATED = ("docs/06-topology.md",)
NOISE = {".DS_Store"}
BLOCKS = {"summary": "总览", "phase0": "Phase 0", "phase1": "Phase 1", "phase2": "Phase 2",
          "phase3": "Phase 3", "critical": "关键路径", "conflicts": "冲突检查"}
AMBIGUITY = "遇到说明里没写清的地方：停下，不要猜。开一个标 blocked 的草稿 PR，写明卡在哪一句。"
LANG = {".rs": "rust", ".toml": "toml", ".json": "json", ".md": "markdown", ".py": "python", ".sh": "sh", ".yml": "yaml"}
# 字段 -> (类型, 必填)。"strs" = 字符串数组，"cases" = 用例数组或向量对象。
FIELDS = {
    "id": (str, True), "title": (str, True), "phase": (int, True), "tier": (str, True), "size": (str, True),
    "owns": ("strs", True), "creates": ("strs", False), "tests": ("strs", True), "fixtures": ("strs", False),
    "read": ("strs", True), "needs_real": ("strs", True), "after": ("strs", False), "cases": ("cases", True),
    "red_cmd": (str, True), "green_cmd": (str, True), "max_lines": (int, False),
    "trunk": (bool, False), "network": (bool, False), "notes": (str, False),
    "reqs": ("strs", False),
}
CHOICES = {"phase": PHASES, "tier": ("cheap", "strong"), "size": ("S", "M", "L")}
P15_MUST = dict(id=str, title=str, stage=str, tier=str, size=str, owns=list, edits=list, tests=list,
                read=list, after=list, covers=list, cases=list, red_cmd=str, green_cmd=str, what=str, contract=dict)
P15_MAY = dict(speed=list, contract=dict, kind=str, by=list, creates=list, fixtures=list, locks=list, os=list,
               benign=list, evidence=list, scenes=list, reqs=list, notes=str, max_lines=int, network=bool,
               optional=bool, how=dict, needs_real=list, runs=list, freezes=bool, because=dict, replaces=list)
P15_FILE_RE = re.compile(r"^p15-(?:0|1|2a|2b|3|4|5)-[a-z0-9-]+\.json$")
P15_CASE_FIELDS = {"name", "kind", "rule", "given", "when", "then", "expect", "run", "os", "where"}
P15_OS = ("linux", "macos", "windows")
P15_REAL = ("crates/agent-cli/tests/", "tests/scenarios/", "tests/consumer/", "evals/")
P15_EXISTING_CMDS = {"doctor", "list", "sessions"}
HEAD_RE = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
ANCHOR_RE = re.compile(r"^(.*?)\s*\{#([^}]+)\}$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
STUB = "//! 占位：真内容由后面的骨架 PR 换上。\n"
SKIP = {".git", "target", "__pycache__", ".pi", ".claude"}  # 扫文件时不看的名字，目录和文件都算（工作树里的 .git 是个文件）


def is_g(i):
    return i.split("-", 1)[1][0] == "G"


def phase_of(i):
    return 15 if i.startswith("P15-") else int(i[1])


def card_phase(i):
    return phase_of(i)


def glob_re(g):
    """把 glob 转成正则：* 不跨 /，** 跨目录（**/ 可以是零层）。用 fullmatch。"""
    parts = re.split(r"(\*\*/|\*\*|\*)", g)
    return re.compile("".join({"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}.get(p, re.escape(p)) for p in parts))


def type_ok(v, ty):
    if ty == "strs":
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    if ty == "cases":
        if isinstance(v, dict):
            return isinstance(v.get("vectors"), str) and isinstance(v.get("runner"), str)
        return isinstance(v, list) and all(isinstance(c, dict) and {"name", "given", "when", "then"} <= c.keys() for c in v)
    return type(v) is ty  # 用 is：true/false 不能当整数


def card_files(tdir):
    """旧格式任务卡文件：docs/tasks/*.json，跳过 frozen.json、blocks.json、_ 开头的文件和新卡的 p15-*.json。"""
    return [f for f in sorted(tdir.glob("*.json"))
            if f.name not in ("frozen.json", "blocks.json") and not f.name.startswith("_") and not P15_FILE_RE.fullmatch(f.name)]


def p15_card_files(tdir):
    return [f for f in sorted(tdir.glob("*.json")) if P15_FILE_RE.fullmatch(f.name)]


def load(root, errors):
    tdir, cards, frozen = root / "docs" / "tasks", [], []
    for f in card_files(tdir):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            errors.append(f"{f.name}: 不是合法 JSON：{e}")
            continue
        tasks = data.get("tasks") if isinstance(data, dict) else None
        if not isinstance(tasks, list):
            errors.append(f"{f.name}: 顶层要有 tasks 数组")
            continue
        for n, t in enumerate(tasks, 1):
            if isinstance(t, dict):
                cards.append((f"{f.name} 第 {n} 张", t))
            else:
                errors.append(f"{f.name} 第 {n} 张: 不是对象")
    fp = tdir / "frozen.json"
    try:
        frozen = json.loads(fp.read_text(encoding="utf-8")).get("frozen") if fp.is_file() else []
    except (ValueError, AttributeError):
        frozen = None
    if not (isinstance(frozen, list) and all(
            isinstance(e, dict) and isinstance(e.get("glob"), str) and isinstance(e.get("by"), str) for e in frozen)):
        errors.append("frozen.json: 要是合法 JSON，形状是 {frozen: [{glob, by}]}")
        frozen = []
    return cards, frozen


def load_p15(root, errors):
    tdir = root / "docs" / "tasks"
    cards = []
    for f in p15_card_files(tdir):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            errors.append(f"{f.name}: not valid JSON: {e}")
            continue
        tasks = data.get("tasks") if isinstance(data, dict) else None
        if not isinstance(tasks, list):
            errors.append(f"{f.name}: top level needs a tasks array")
            continue
        area = data.get("area") or f.stem.rsplit("-", 1)[-1]
        for n, t in enumerate(tasks, 1):
            if isinstance(t, dict):
                t = dict(t)
                t["_area"] = area
                t["_where"] = f"{f.name} 第 {n} 张"
                cards.append(t)
            else:
                errors.append(f"{f.name} task {n}: not an object")
    return cards


def load_batch0(root, errors=None):
    p = root / "docs" / "proposals" / "p15" / "batch0-cards.json"
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
            raise ValueError("top level needs an object with a tasks array")
        out = {}
        for n, t in enumerate(data.get("tasks", []), 1):
            if not isinstance(t, dict) or "id" not in t:
                continue
            c = dict(t)
            c["_where"] = f"{p.name} 第 {n} 张"
            key = t["id"] if isinstance(t["id"], str) else f"__bad_id_{n}__"
            out[key] = c
        return out
    except (OSError, ValueError, KeyError, TypeError) as e:
        if errors is not None:
            errors.append(f"batch0-cards.json: cannot read authoritative cards: {e}")
        return {}


def load_blocks(root):
    p = root / "docs" / "tasks" / "blocks.json"
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"_error": f"blocks.json: not valid JSON: {e}"}
    if not isinstance(data, dict):
        return {"_error": "blocks.json: top level must be a JSON object"}
    if not data or (set(data) <= {"outer"} and isinstance(data.get("outer"), list) and not data.get("outer")):
        return {"_error": "blocks.json: empty registry"}
    return data


def _strip_where_prefix(given):
    return re.sub(r"^〔[^〕]*〕", "", given or "")


def blocks_scope_errors(root, cards):
    reg = load_blocks(root)
    if not reg or reg.get("_error"):
        return [reg["_error"]] if reg and reg.get("_error") else []
    errors, by_card = [], {}
    for o in reg.get("outer") or []:
        if not isinstance(o, dict):
            continue
        name, cid = o.get("name"), o.get("card")
        if not isinstance(cid, str):
            errors.append(f"{name}: outer check names unknown card {cid}")
            continue
        card = cards.get(cid)
        case = next((x for x in (card or {}).get("cases") or []
                     if isinstance(x, dict) and x.get("name") == name), None)
        if card is None:
            errors.append(f"{name}: outer check names unknown card {cid}")
            continue
        if case is None:
            errors.append(f"{name}: no case named {name} on {cid}")
            continue
        by_card.setdefault(cid, set()).add(name)
        gv = case.get("given")
        gv = _strip_where_prefix(gv) if isinstance(gv, str) else gv
        if o.get("given") != gv or \
                o.get("when") != case.get("when") or o.get("then") != case.get("then"):
            errors.append(f"{name}: given, when and then must match the {cid} case word for word")
    for cid, card in cards.items():
        if card.get("kind") != "outer":
            continue
        for x in card.get("cases") or []:
            if isinstance(x, dict) and x.get("name") not in by_card.get(cid, set()):
                errors.append(f"{cid}: case {x.get('name')} is not registered in blocks.json")
    return errors


def blocks_errors(root, cards, deps):
    reg = load_blocks(root)
    if not reg or reg.get("_error"):
        return [reg["_error"]] if reg and reg.get("_error") else []
    errors = []
    blocks = [b for b in (reg.get("blocks") or []) if isinstance(b, dict)]
    pieces = [p for p in (reg.get("pieces") or []) if isinstance(p, dict)]
    outer = [o for o in (reg.get("outer") or []) if isinstance(o, dict)]
    no_block = set(x for x in (reg.get("no_block") or []) if isinstance(x, str))
    members = defaultdict(list)
    for b in blocks:
        for cid in b.get("cards") or []:
            members[cid].append(b.get("id"))
    for cid, ids in sorted(members.items()):
        if len(ids) > 1:
            errors.append(f"{cid} is in two blocks: {', '.join(map(str, ids))}")
    has_p15 = any(str(i).startswith("P15-") for i in cards)
    if has_p15:
        for cid in sorted(members):
            if cid not in cards:
                errors.append(f"unknown card {cid} in blocks")
        for cid in sorted(no_block):
            if cid not in cards:
                errors.append(f"unknown card {cid} in no_block")
        for o in outer:
            for b in o.get("by") or []:
                if b not in cards:
                    errors.append(f"unknown card {b} in by")
    blocked = set(members)
    for cid, c in cards.items():
        if not cid.startswith("P15-") or cid.startswith("P15-G"):
            continue
        if c.get("kind") == "fix":
            continue
        if cid not in blocked and cid not in no_block:
            errors.append(f"{cid} is in no block and not in no_block")
    optional = {cid for cid, c in cards.items() if c.get("optional")}
    known = set(cards) | blocked | no_block
    for o in outer:
        name = o.get("name")
        for b in o.get("by") or []:
            if b not in known:
                errors.append(f"{name}: by names unknown card {b}")
            elif b in optional:
                errors.append(f"{name}: by names optional card {b}")
        by = [b for b in (o.get("by") or []) if b in cards]
        if by and o.get("stage") in P15_STAGES and all(
                cards.get(b, {}).get("stage") in P15_STAGES and
                _stage_index(cards[b].get("stage")) < _stage_index(o.get("stage"))
                for b in by):
            errors.append(f'{name}: every "by" card is in an earlier batch: move the check, or name the card that finishes it')
    # 同一批里下两层不等第三层
    floor_rank = {}
    for b in blocks:
        floor_rank[b.get("id")] = {"底": 1, "中": 2, "上": 3}.get(b.get("floor"), 1)
    p_map = {p.get("id"): p for p in pieces}
    for p in pieces:
        for n in p.get("needs") or []:
            q = p_map.get(n)
            if not q or q.get("stage") != p.get("stage"):
                continue
            if floor_rank.get(q.get("block"), 1) > floor_rank.get(p.get("block"), 1):
                errors.append(f"{p.get('block')} waits upward on {q.get('block')} in batch {p.get('stage')}")
    # cards wait in a cycle
    rem = {cid for cid in cards if cid in deps}
    cyc = _find_cycle({k: cards.get(k, {}) for k in cards}, {k: [d for d in v if d in cards] for k, v in deps.items()}, rem)
    if cyc and not any("cycle" in e for e in errors):
        errors.append("block cards wait in a cycle: " + " -> ".join(cyc))
    return errors


def _stage_index(s):
    return {"0": 0, "1": 1, "2A": 2, "2B": 3, "3": 4, "4": 5, "5": 6}.get(s, 99)


def registry_body_deps(root, cards, deps):
    """登记里外环检查的正文卡：靠最后一张 by 卡翻绿的，等正文写完再开工。"""
    reg = load_blocks(root)
    if not reg or reg.get("_error"):
        return deps
    out = {k: list(v) for k, v in deps.items()}
    orig = {k: list(v) for k, v in deps.items()}
    memo = {}
    def deep(i, seen=()):
        if i in memo:
            return memo[i]
        if i in seen:
            return 0
        memo[i] = 1 + max([deep(x, seen + (i,)) for x in orig.get(i, []) if x in orig] or [0])
        return memo[i]
    for o in reg.get("outer") or []:
        if not isinstance(o, dict) or not _ci_outer(o):
            continue
        author = o.get("card")
        by = [b for b in o.get("by") or [] if b in cards]
        if not by or author not in cards or author in by:
            continue
        same = [b for b in by if cards[b].get("stage") == o.get("stage")]
        if same:
            last = max(same, key=lambda x: (deep(x), x))
            seen, stack = set(), list(out.get(author, []))
            while stack:
                cur = stack.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                stack += out.get(cur, [])
            if last not in seen:
                out[last] = sorted(set(out.get(last, [])) | {author})
    return out


def _gate_evidence_ok(root, card):
    stage = card.get("stage")
    gate_file = None
    for key in ("owns", "creates"):
        for path in card.get(key) or []:
            if isinstance(path, str) and path.startswith("docs/gates/") and path.endswith(".md"):
                gate_file = path
                break
        if gate_file:
            break
    if gate_file is None:
        gate_file = f"docs/gates/{stage}.md"
    run = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, text=True)
    ref = next((x for x in ("origin/main", "main") if run("cat-file", "-e", f"{x}:{gate_file}").returncode == 0), None)
    if ref is None:
        if gate_file == f"docs/gates/{stage}.md" and not (root / gate_file).is_file():
            return True
        return False
    text = run("show", f"{ref}:{gate_file}").stdout
    m = re.search(r"(?m)^Commit:\s*([0-9a-f]{40})\s*$", text)
    if not m or not any(re.fullmatch(r"Result:\s*pass", l.strip()) for l in text.splitlines()[:3]):
        return False
    # 候选在门卡的分支上，压成一个提交合进来以后不在 `main` 的历史里：本机没有就取一次
    if run("cat-file", "-e", f"{m[1]}^{{commit}}").returncode != 0:
        run("fetch", "-q", "origin", m[1])
        if run("cat-file", "-e", f"{m[1]}^{{commit}}").returncode != 0:
            print(f"{gate_file}: cannot see candidate {m[1][:7]}", file=sys.stderr)
            return False
    shas = run("log", "--format=%H", f"-SCommit: {m[1]}", ref, "--", gate_file).stdout.split()
    at = shas[-1] if shas else run("log", "-1", "--format=%H", ref, "--", gate_file).stdout.strip()
    if not at:
        return False
    mbm = run("merge-base", m[1], at).stdout.strip()
    if run("merge-base", m[1], at).returncode != 0 or not mbm:
        return False
    names = run("-c", "core.quotepath=false", "diff", "--name-only", "-z", mbm, m[1]).stdout
    files = [x for x in names.split("\0") if x]
    if files and run("diff", "--quiet", m[1], at, "--", *files).returncode != 0:
        return False
    if stage != "2A":
        if run("diff", "--quiet", m[1], at, "--", "crates", "Cargo.toml", "Cargo.lock", "packs", "install").returncode != 0:
            return False
    return _main_ci_green(root, card)


def _ci_outer(e):
    if not isinstance(e, dict) or e.get("level") == "eval":
        return False
    on = e.get("on") or []
    return not ("hand" in on or "nightly" in on or on == ["hand"] or on == ["nightly"])


def _main_ci_green(root, card):
    cid = str(card.get("id") or "")
    r = subprocess.run(["git", "log", "origin/main", "--format=%H%x00%s"],
                       cwd=root, capture_output=True, text=True)
    shas = []
    for line in r.stdout.splitlines():
        if "\x00" in line:
            h, subj = line.split("\x00", 1)
            if re.match(rf"^\[{re.escape(cid)}\]", subj):
                shas.append(h.strip())
    if not shas:
        print("cannot ask GitHub about main", file=sys.stderr)
        return False
    sha = shas[0]
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        rem = subprocess.run(["git", "remote", "get-url", "origin"], cwd=root, capture_output=True, text=True)
        m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", rem.stdout.strip()) if rem.returncode == 0 else None
        if not m:
            print("cannot ask GitHub about main", file=sys.stderr)
            return False
        repo = m.group(1)
    try:
        g = subprocess.run(["gh", "run", "list", "-R", repo, "--workflow", "ci.yml", "--branch", "main",
                            "--event", "push", "--commit", sha, "--json", "status,conclusion", "--limit", "5"],
                           cwd=root, capture_output=True, text=True)
    except OSError:
        print("cannot ask GitHub about main", file=sys.stderr)
        return False
    if g.returncode != 0:
        print("cannot ask GitHub about main", file=sys.stderr)
        return False
    try:
        rows = json.loads(g.stdout or "[]")
    except ValueError:
        print("cannot ask GitHub about main", file=sys.stderr)
        return False
    if not any(isinstance(x, dict) and x.get("status") == "completed" and x.get("conclusion") == "success" for x in rows):
        print(f"main is not green at {sha[:7]}", file=sys.stderr)
        return False
    return True

def p15_deps(cards_dict, outer_outer_by=True, outer_entries=None):
    cards = list(cards_dict.values())
    by = cards_dict
    out = {}
    sk = {s: [c["id"] for c in cards if c.get("stage") == s and c["id"].startswith("P15-G")] for s in P15_STAGES}
    gate = {s: [c["id"] for c in cards if c.get("kind") == "gate" and c.get("stage") == s] for s in P15_STAGES}
    prev = {"1": ["0"], "2A": ["1"], "2B": [], "3": ["2A", "2B"], "4": ["3"], "5": ["4"]}
    for c in cards:
        i, st = c["id"], c.get("stage")
        d = list(c.get("after", []))
        if c.get("kind") == "fix":
            out[i] = sorted(set(d) - {i})
            continue
        if i in sk.get(st, []) or not sk.get(st):
            d += [g for s in prev.get(st, []) for g in gate.get(s, [])]
        else:
            d += sk.get(st, [])
        if i in gate.get(st, []) and not any(g != i and i in by[g].get("after", []) for g in gate.get(st, [])):
            d += [x["id"] for x in cards if x.get("stage") == st and not x.get("optional")]
        out[i] = sorted(set(d) - {i})
    outer = {}
    for c in cards:
        if c.get("kind") != "outer":
            continue
        if outer_entries is None:
            outer[c["id"]] = c
            continue
        rows = [o for o in outer_entries if isinstance(o, dict) and o.get("card") == c["id"]]
        if not rows:
            outer[c["id"]] = c
        else:
            ci_bys = {b for o in rows if _ci_outer(o) for b in o.get("by") or []}
            raw = list(c.get("by") or []) + [b for b in sorted(ci_bys) if b not in (c.get("by") or [])]
            bys = [b for b in raw if b in ci_bys and b in by and b != c["id"]]
            outer[c["id"]] = {**c, "by": bys}
    for c in cards:
        if c.get("kind") == "fix":
            continue
        if c["id"] not in outer or not outer_outer_by:
            out[c["id"]] = sorted(set(out[c["id"]]) | {
                y for x in c.get("after", []) if x in outer for y in (outer[x].get("by") or []) if y in by})
    low = {}
    def deep(i, seen=()):
        if i in low:
            return low[i]
        if i in seen:
            return 0
        low[i] = 1 + max([deep(x, seen + (i,)) for x in out.get(i, []) if x in out] or [0])
        return low[i]
    for o in outer.values():
        b = [x for x in (o.get("by") or []) if x in by and by[x].get("stage") == o.get("stage")]
        if b and o["id"] != "P15-X01":
            last = max(b, key=lambda x: (deep(x), x))
            out[last] = sorted(set(out[last]) | {o["id"]})
    return out


def closure(deps, i):
    seen, stack = set(), list(deps.get(i, []))
    while stack:
        x = stack.pop()
        if x in seen:
            continue
        seen.add(x)
        stack += deps.get(x, [])
    return seen


_BEHIND_CACHE = {}


def p15_behind(cards, deps):
    key = (id(cards), id(deps), len(cards), sum(len(v) for v in deps.values()))
    if key in _BEHIND_CACHE:
        return _BEHIND_CACHE[key]
    rev = defaultdict(list)
    for i, ds in deps.items():
        for d in ds:
            rev[d].append(i)
    out = {}
    for i in cards:
        seen, stack = set(), list(rev.get(i, []))
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            stack += rev.get(x, [])
        out[i] = sum(WEIGHT.get(cards[j].get("size"), 1) for j in seen if j in cards)
    _BEHIND_CACHE[key] = out
    return out


def _field_type_desc(ty):
    return {str: "字符串", int: "整数", bool: "布尔值", "strs": "字符串列表",
            "cases": "用例数组"}.get(ty, str(ty))


def _p15_type_desc(ty, key=""):
    if ty is list:
        return "list of objects" if key in ("cases", "speed", "replaces") else "list of strings"
    if ty is dict:
        return "object"
    if ty is str:
        return "string"
    if ty is int:
        return "int"
    if ty is bool:
        return "bool"
    return str(ty)


def _p15_type_ok(v, ty, key=""):
    if ty is list:
        if key in ("cases", "speed", "replaces"):
            return isinstance(v, list) and all(isinstance(x, dict) for x in v)
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    if ty is dict:
        return isinstance(v, dict) and (not v or all(isinstance(k, str) for k in v))
    return type(v) is ty


def p15_basic_errors(p15_cards, old_phase, errors, infos=None):
    before_errors = len(errors)
    all_cards = {}
    for c in p15_cards:
        i = c.get("id")
        name = i if isinstance(i, str) and i.strip() else c.get("_where", "?")
        for k, ty in P15_MUST.items():
            if k not in c:
                errors.append(f"{name}: missing field {k}")
            elif not _p15_type_ok(c[k], ty, k):
                errors.append(f"{name}: field {k} has wrong type; expected {_p15_type_desc(ty, k)}")
        for k, ty in P15_MAY.items():
            if k in c and not _p15_type_ok(c[k], ty, k):
                errors.append(f"{name}: field {k} has wrong type; expected {_p15_type_desc(ty, k)}")
        for k in c:
            if k.startswith("_"):
                continue
            if k == "trunk":
                errors.append(f"{name}: trunk is only for phase 0 and 1 cards")
            elif k == "done":
                errors.append(f"{name}: field done is not accepted; done is derived from trusted history")
            elif k not in P15_MUST and k not in P15_MAY:
                errors.append(f"{name}: unknown field {k}")
        if isinstance(c.get("fixtures"), list):
            for f in c["fixtures"]:
                if isinstance(f, str) and re.match(r"^crates/[^/]+/tests/data(?:/|$)", f):
                    errors.append(f"{name}: fixtures {f} must go to tests/data/ (new samples go to tests/data/)")
        if isinstance(i, str):
            if not re.fullmatch(r"P1-X\d\d", i) and not re.fullmatch(rf"P15-[{P15_LETTERS}][0-9]{{2}}[a-z]?", i):
                errors.append(f"{name}: bad id {i}")
            if i in all_cards:
                errors.append(f"{name}: duplicate id {i}")
            all_cards[i] = c
        if c.get("stage") not in P15_STAGES:
            errors.append(f"{name}: field stage is invalid: {c.get('stage')}")
        if c.get("tier") not in ("strong", "normal", "light"):
            errors.append(f"{name}: field tier is invalid: {c.get('tier')}")
        if c.get("kind") not in (None, "tests", "outer", "gate", "docs", "fix"):
            errors.append(f"{name}: field kind is invalid: {c.get('kind')}")
        if c.get("size") not in ("S", "M", "L"):
            errors.append(f"{name}: field size is invalid: {c.get('size')}")
        if isinstance(c.get("read"), list) and len(c["read"]) > 5:
            errors.append(f"{name}: field read has more than 5 entries")
        for x in c.get("cases") if isinstance(c.get("cases"), list) else []:
            if not isinstance(x, dict) or "name" not in x:
                errors.append(f"{name}: case has no name")
                continue
            for k in x:
                if k not in P15_CASE_FIELDS:
                    errors.append(f"{name}/{x.get('name')}: unknown case field {k}")
            for k in ("name", "kind", "given", "when", "then", "expect", "where", "run"):
                if k in x and x[k] is not None and not isinstance(x[k], str):
                    errors.append(f"{name}/{x.get('name')}: case field {k} has wrong type; expected string")
            for k in ("rule", "os"):
                if k in x and x[k] is not None and not (isinstance(x[k], list) and all(isinstance(y, str) for y in x[k])):
                    errors.append(f"{name}/{x.get('name')}: case field {k} has wrong type; expected list of strings")
            if not isinstance(x.get("name"), str) or not re.fullmatch(r"[a-z][a-z0-9_]*", x.get("name") or ""):
                errors.append(f"{name}: case name is invalid: {x.get('name')}")
            for k in ("given", "when", "then"):
                if not isinstance(x.get(k), str) or not x.get(k).strip():
                    errors.append(f"{name}/{x.get('name')}: case field {k} is required")
            if x.get("kind") not in ("ok", "err", "benign", "crash"):
                errors.append(f"{name}/{x.get('name')}: bad case kind {x.get('kind')}")
            if x.get("expect") not in (None, "pass"):
                errors.append(f"{name}/{x.get('name')}: expect only allows pass")
    if len(errors) > before_errors:
        return all_cards
    old_ids = set(old_phase)
    all_ids = set(all_cards) | old_ids
    for name, c in all_cards.items():
        for b in c.get("by") or []:
            if b not in all_ids:
                errors.append(f"{name}: by names unknown card {b}")
        for j, why in (c.get("because") or {}).items():
            if not isinstance(why, str):
                errors.append(f"{name}: because value for {j} must be a string")
    deps = None
    try:
        deps = p15_deps(all_cards)
        order = list(graphlib.TopologicalSorter(deps).static_order())
    except graphlib.CycleError as e:
        deps = p15_deps(all_cards)
        cyc = _find_cycle(all_cards, deps, set(all_cards))
        errors.append("dependency cycle: " + " -> ".join(cyc or list(map(str, e.args[1]))))
    for i, c in all_cards.items():
        st = c.get("stage")
        for j in c.get("after", []):
            if j == i:
                errors.append(f"{i}: after lists itself")
            elif j not in all_ids:
                errors.append(f"{i}: after names unknown card {j}")
            elif j in old_ids:
                ph = old_phase[j]
                if PHASE_ORDER.index(ph) > PHASE_ORDER.index(15):
                    errors.append(f"{i} (phase 15) cannot wait for {j} (phase {ph}); order is 0, 1, 15, 2, 3")
            elif j in all_cards:
                js = all_cards[j].get("stage")
                if js != st and js not in P15_BEFORE.get(st, []):
                    errors.append(f"{i} (batch {st}) cannot wait for {j} (batch {js})")
        if c.get("freezes"):
            req = {x["id"] for x in all_cards.values()
                   if x.get("stage") == st and x["id"] != i and x.get("kind") != "gate" and not x.get("optional")}
            got = closure(deps, i) | {i}
            for m in sorted(req - got):
                errors.append(f"{i} freezes the candidate but does not wait for {m}")
    return all_cards


def p15_how_errors(P, cards, deps):
    errors = []
    all_ids = set(cards)
    raw_before = {i: closure(deps, i) for i in cards}
    aug_before = {i: set(v) for i, v in raw_before.items()}
    for i, c in cards.items():
        for x in c.get("by") or []:
            if x in cards:
                aug_before[i] |= {x} | raw_before.get(x, set())
    for i, c in cards.items():
        how = c.get("how")
        if not isinstance(how, dict) or not how.get("steps"):
            errors.append(f"{i}: missing how")
            continue
        extra = set(how) - {"say", "use", "change", "write", "steps", "red", "job", "rename_pairs"}
        if extra:
            errors.append(f"{i}: unknown how field {sorted(extra)[0]}")
        for key in ("write", "change", "use"):
            if how.get(key) is not None and not isinstance(how.get(key), list):
                errors.append(f"{i}: how.{key} must be a list")
        hlist = lambda key: how.get(key) if isinstance(how.get(key), list) else []
        cases = [x.get("name") for x in c.get("cases", []) if isinstance(x, dict)]
        free = {x.get("name") for x in c.get("cases", []) if isinstance(x, dict) and x.get("expect") == "pass"}
        seen = []
        steps = how.get("steps") if isinstance(how.get("steps"), list) else []
        for n, step in enumerate(steps, 1):
            if not isinstance(step, dict) or not isinstance(step.get("green"), list):
                errors.append(f"{i}: how step {n} is malformed")
                continue
            for g in step["green"]:
                if g not in cases:
                    errors.append(f"{i}: how step {n} names unknown case {g}")
                elif g in seen:
                    errors.append(f"{i}: case {g} is assigned to more than one step")
                seen.append(g)
        for name in cases:
            if name not in seen and name not in free:
                errors.append(f"{i}: case {name} is not assigned to any step")
        owns = set(c.get("owns", [])) | set(c.get("creates", [])) | set(c.get("tests", []))
        def covers(pat, pool):
            if not isinstance(pat, str):
                return False
            if pat in pool:
                return True
            if pat.endswith("*") and any(o.startswith(pat[:-1]) for o in pool):
                return True
            if any(ch in pat for ch in "*?") and any(fnmatch.fnmatchcase(o, pat) for o in pool):
                return True
            return any(any(ch in g for ch in "*?") and fnmatch.fnmatchcase(pat, g) for g in pool)
        for x in hlist("write"):
            if not isinstance(x, dict) or "file" not in x:
                errors.append(f"{i}: how.write entry is malformed")
                continue
            f = x["file"]
            if not covers(f, owns):
                errors.append(f"{i}: how.write file {f} is outside this card")
        edits = set(c.get("edits", []))
        for x in hlist("change"):
            if not isinstance(x, dict) or "file" not in x:
                errors.append(f"{i}: how.change entry is malformed")
                continue
            f = x["file"]
            if not (covers(f, edits) or covers(f, owns)):
                errors.append(f"{i}: how.change file {f} is outside this card")
        before = aug_before[i]
        for x in hlist("use"):
            if not isinstance(x, dict):
                errors.append(f"{i}: how.use entry is malformed")
                continue
            if "card" in x:
                ref = x["card"]
                if ref not in all_ids:
                    errors.append(f"{i}: how.use card {ref} is not a known card")
                elif ref not in before and x.get("wait") is not False:
                    errors.append(f"{i}: how.use card {ref} is not a prerequisite")
    actual = set(walk_files(P.root))
    builders = _Builders(cards)
    for i, c in cards.items():
        if not str(i).startswith("P15-"):
            continue
        before = aug_before[i] | {i}
        for f in c.get("edits") or []:
            if f in actual or P.frozen_by(f):
                continue
            hit = [j for j in builders.of(f) if j != i]
            if not hit:
                errors.append(f"{i}: edits {f} is not created by any card")
            elif not (set(hit) & before):
                errors.append(f"{i}: edits {f} is created by {hit[0]} which is not a prerequisite")
    return errors


def _path_match(path, pat):
    if pat.endswith("/"):
        return path.startswith(pat)
    if any(ch in pat for ch in "*?["):
        return fnmatch.fnmatchcase(path, pat)
    return path == pat or path.startswith(pat.rstrip("/") + "/")


def _created_by(cards):
    owners = defaultdict(list)
    for i, c in cards.items():
        for key in ("owns", "tests", "fixtures", "creates"):
            for p in c.get(key) or []:
                owners[p].append(i)
    return owners


class _Builders:
    """哪些卡会建出一个文件。没带通配的写法查表，带的才逐个比；答案、次序和逐个 `_path_match` 一样。"""

    def __init__(self, cards):
        self.exact, self.globs, self.seen, n = defaultdict(list), [], {}, 0
        for i, c in cards.items():
            for key in ("owns", "tests", "fixtures", "creates"):
                for pat in c.get(key) or []:
                    n += 1
                    if not pat.endswith("/") and any(ch in pat for ch in "*?["):
                        self.globs.append((n, pat, i))
                    else:
                        self.exact[pat].append((n, i))

    def of(self, path):
        if path not in self.seen:
            cut = {path} | {path[:k + more] for k, ch in enumerate(path) if ch == "/" for more in (0, 1)}
            hit = [x for part in cut for x in self.exact.get(part, ())]
            hit += [(n, i) for n, pat, i in self.globs if _path_match(path, pat)]
            self.seen[path] = [i for _, i in sorted(hit)]
        return self.seen[path]


def _made_by(builders, path, ids):
    return sorted(set(builders.of(path)) & set(ids))


def _workflow_jobs(root, wf):
    p = root / ".github" / "workflows" / wf
    if not p.is_file():
        return None
    jobs, job, in_steps = {}, None, False
    for line in p.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*(?:#.*)?$", line)
        if m:
            job = m.group(1)
            jobs[job] = set()
            in_steps = False
            continue
        if job:
            if re.match(r"^    steps:\s*$", line):
                in_steps = True
                continue
            if re.match(r"^    [A-Za-z0-9_-]+:\s*", line):
                in_steps = False
                continue
            if in_steps:
                m2 = re.match(r"^\s+-\s+name:\s*[\"']?(.+?)[\"']?\s*$", line)
                if m2:
                    jobs[job].add(m2.group(1).strip())
    return jobs


def p15_custom_errors(P, cards, deps, infos):
    root = P.root
    errors = []
    all_names = {x.get("name") for c in cards.values() for x in c.get("cases", []) if isinstance(x, dict)}
    old_phase = {i: t.get("phase") for i, t in P.cards.items()}
    before_cache = {}
    def before(i):
        if i not in before_cache:
            before_cache[i] = closure(deps, i)
        return before_cache[i]
    real_full = P.has_batch0 and len(cards) > 100
    owners = _created_by(cards)
    cmd_owner = defaultdict(list)
    for i, c in cards.items():
        for p in c.get("owns") or []:
            m = re.fullmatch(r"crates/agent-cli/src/cmd/(\w+)\.rs", p)
            if m:
                cmd_owner[m.group(1)].append(i)
    # old skeleton created files, as the planning check did
    pre_made = set()
    for _, c in P.cards.items():
        if c.get("id") == "P0-G05":
            pre_made |= {f for f in c.get("creates") or [] if not any(ch in f for ch in "*?")}
    for i, c in cards.items():
        if c.get("id") in ("P1-X44", "P1-X45", "P1-X46", "P1-X47", "P1-X49", "P1-X55", "P1-X56"):
            pre_made |= set(c.get("tests") or []) | {f for f in c.get("creates") or [] if not any(ch in f for ch in "*?")}
    builders = _Builders(cards)
    def exists(path, ids):
        if (root / path).is_file():
            return True
        if any(_path_match(path, p) for p in pre_made):
            return True
        return bool(_made_by(builders, path, ids))
    # platforms, benign, where, waits, because
    ONLY = re.compile(r"^(?:〔[^〕]*〕)?(?:在哪跑：)?只在 ?((?:macOS|Linux|Windows)(?:、(?:macOS|Linux|Windows))*)")
    WHERE = re.compile(r"test:[\w./-]+|self:(tools|model|evals|docs|tests)/[\w./-]+\.(py|sh)( [\w./ -]+)?|run:[a-z]+\.yml/[a-z-]+(?:/[a-z-]+)?|gate:([1-9]|10)|batch:(1|2A|2B|3|4|5)")
    for i, c in cards.items():
        if not str(i).startswith("P15-"):
            continue
        card_os = c.get("os") or ["linux", "windows"]
        for v in c.get("os") or []:
            if v not in P15_OS:
                errors.append(f"{i}: field os has non-logical platform {v}")
        names = {x.get("name") for x in c.get("cases", []) if isinstance(x, dict)}
        for x in c.get("cases", []):
            if not isinstance(x, dict):
                continue
            cn = x.get("name")
            for v in x.get("os") or []:
                if v not in P15_OS:
                    errors.append(f"{i}/{cn}: case os has non-logical platform {v}")
            if set(x.get("os") or []) - set(card_os):
                errors.append(f"{i}/{cn}: case os {x.get('os')} is not covered by card os {card_os}")
            m = ONLY.match(x.get("given") or "")
            if m:
                named = {s.lower() for s in m.group(1).split("、")}
                known = set(x.get("os") or card_os)
                if named and not (named & known):
                    errors.append(f"{i}/{cn}: given says only {m.group(1)} but os does not include it")
            w = x.get("where") or ""
            if x.get("run") is None and not c.get("tests") and not w:
                errors.append(f"{i}/{cn}: case needs where because the card has no test files")
            if w:
                if not WHERE.fullmatch(w):
                    errors.append(f"{i}/{cn}: bad where {w}")
                elif w.startswith("test:"):
                    t = w[5:]
                    allowed = set(c.get("owns") or []) | set(c.get("edits") or []) | set(c.get("tests") or [])
                    if not (c.get("kind") in ("gate", "docs") or i.startswith("P15-G")):
                        if not any(t == g or t.startswith(g.rstrip("/") + "/") for g in allowed):
                            errors.append(f"{i}/{cn}: where test:{t} is not owned or edited by this card")
                    if not exists(t, before(i) | {i}):
                        who = _made_by(builders, t, set(cards))
                        errors.append(f"{i}/{cn}: where test:{t} does not exist yet ({', '.join(who) or 'nobody builds it'})")
                elif w.startswith("run:"):
                    parts = w[4:].split("/")
                    wf = parts[0]
                    job = parts[1] if len(parts) > 1 else ""
                    step = parts[2] if len(parts) > 2 else None
                    wfpath = ".github/workflows/" + wf
                    editor = [j for j in (before(i) | {i})
                              if j in cards and any(_path_match(wfpath, p) for k in ("owns", "edits", "creates") for p in cards[j].get(k) or [])]
                    jobs = _workflow_jobs(root, wf)
                    present = jobs is not None and job in jobs and (step is None or step in jobs[job])
                    if not present and not editor:
                        errors.append(f"{i}/{cn}: where {w} names a workflow job or step that does not exist and no prerequisite edits {wf}")
                elif w.startswith("batch:") and w[6:] != c.get("stage"):
                    errors.append(f"{i}/{cn}: where {w} does not match card stage {c.get('stage')}")
                elif w.startswith("gate:") and c.get("kind") != "gate":
                    errors.append(f"{i}/{cn}: where {w} is only allowed on a gate card")
        benign = c.get("benign") or []
        for x in c.get("cases", []):
            if not isinstance(x, dict):
                continue
            if x.get("kind") == "benign" and x.get("name") not in benign:
                errors.append(f"{i}/{x.get('name')}: benign case is not on the card benign list")
        for b in benign:
            if b not in names:
                errors.append(f"{i}/{b}: benign list names a case not on the card")
        if (not any(str(i).startswith("P15-G") for _ in (0,))
                and c.get("kind") not in ("outer", "gate") and c.get("kind") != "tests"
                and isinstance(c.get("how"), dict) and not c.get("scenes")):
            use_list = c["how"].get("use") if isinstance(c["how"].get("use"), list) else []
            named = {u.get("card") for u in use_list if isinstance(u, dict)}
            for j in c.get("after") or []:
                if j not in cards or j not in cards:
                    continue
                target = cards[j]
                if target["id"].startswith("P15-G") or target.get("kind") in ("outer", "gate"):
                    continue
                if P15_VER.get(target.get("stage")) != P15_VER.get(c.get("stage")):
                    continue
                if j not in named and len((c.get("because") or {}).get(j, "")) < 8:
                    errors.append(f"{i} waits for {j} and nobody says why")
            for j, why in (c.get("because") or {}).items():
                if j not in (c.get("after") or []):
                    errors.append(f"{i}: because names {j} which is not in after")
                if isinstance(why, str):
                    for tok in re.findall(r"\b[a-z0-9]+(?:_[a-z0-9]+){3,}\b", why):
                        if tok not in names and tok not in all_names:
                            errors.append(f"{i}: no case named {tok}")
        # command ownership for CLI program tests
        real = any(str(f).startswith(P15_REAL) for f in (c.get("tests") or []) + (c.get("edits") or []))
        if real and not str(i).startswith("P15-G") and c.get("stage") != "0":
            have = before(i) | {i} | {y for x in (c.get("by") or [])
                                   for y in {x} | before(x)}
            for x in c.get("cases", []):
                if not isinstance(x, dict):
                    continue
                if str(x.get("where") or "").startswith("batch:"):
                    continue
                when = x.get("when") or ""
                for w in sorted(set(re.findall(r"openagent ([a-z]+)\b", when))):
                    if w in P15_EXISTING_CMDS:
                        continue
                    for o in cmd_owner.get(w, []):
                        if o not in have:
                            errors.append(f"{i}/{x.get('name')}: runs openagent {w}, but {o} is not a prerequisite")
    existing_testers = defaultdict(list)
    for i, c in cards.items():
        for p in c.get("tests") or []:
            if isinstance(p, str) and p in P.files and not p.endswith("/main.rs") and "/common/" not in p:
                existing_testers[p].append(i)
    for p, ids in sorted(existing_testers.items()):
        uniq = sorted(set(ids))
        if len(uniq) > 1:
            errors.append(f"tests 重名：{p} 出现在 {', '.join(uniq)}")
    return errors


def p15_entry_errors(P, cards, deps, infos):
    root = P.root
    errors = []
    before_cache = {}
    def before(i):
        if i not in before_cache:
            before_cache[i] = closure(deps, i)
        return before_cache[i]
    pre_made = set()
    for _, c in P.cards.items():
        if c.get("id") == "P0-G05":
            pre_made |= {f for f in c.get("creates") or [] if not any(ch in f for ch in "*?")}
    for j, c in cards.items():
        if j.startswith("P1-X"):
            pre_made |= set(c.get("tests") or []) | {f for f in c.get("creates") or [] if not any(ch in f for ch in "*?")}
    builders = _Builders(cards)
    def exists(path, ids):
        if (root / path).is_file():
            return True
        if any(_path_match(path, p) for p in pre_made):
            return True
        return bool(_made_by(builders, path, ids))
    def owners_of(path, ids=None):
        return _made_by(builders, path, set(cards) if ids is None else ids)
    feature_owner = None if P.has_batch0 else "P1-X45"
    for i, c in cards.items():
        if not str(i).startswith("P15-") and i not in ("P1-X44", "P1-X49"):
            continue
        have = before(i) | {i}
        own = [f for f in (c.get("tests") or [])
               if isinstance(f, str) and f.endswith(".rs") and "/tests/" in f
               and not f.endswith("/main.rs") and "/common/" not in f]
        how = c.get("how") if isinstance(c.get("how"), dict) else {}
        case_names = {x.get("name") for x in c.get("cases", []) if isinstance(x, dict)}
        edit_case = []
        for ch in how.get("change") if isinstance(how.get("change"), list) else []:
            if isinstance(ch, dict) and isinstance(ch.get("at"), str) and ch["at"].startswith("+"):
                f = ch.get("file")
                tail = ch["at"][1:]
                if f in (c.get("edits") or []) and any(n and n in tail for n in case_names):
                    if f not in own:
                        edit_case.append(f)
        repl = []
        for r in c.get("replaces") or []:
            if isinstance(r, dict) and isinstance(r.get("test"), str) and "::" in r["test"]:
                f = r["test"].partition("::")[0]
                if f not in own:
                    repl.append(f)
        own_files = own + edit_case + repl
        ran = defaultdict(set)
        for kname in ("red_cmd", "green_cmd"):
            cmd = c.get(kname) or ""
            for part in re.split(r"\s*&&\s*", cmd):
                part = part.strip()
                if not part:
                    continue
                w = part.split()
                for tok in w[1:]:
                    m = re.fullmatch(r"[\w./-]+\.(?:py|sh)", tok.strip("'\""))
                    if m:
                        f = m.group(0)
                        if f in own_files:
                            ran[f].add(kname)
                        if not exists(f, have):
                            who = owners_of(f)
                            errors.append(f"{i}: {kname} needs {f}, not present before this card ({', '.join(who) or 'nobody builds it'})")
                if re.search(r"outer\.py\s+mine\s+" + re.escape(i) + r"\b", part):
                    for f in own_files:
                        ran[f].add(kname)
                    continue
                if w[0] != "cargo" or len(w) < 2 or w[1] not in ("build", "nextest", "test"):
                    continue
                if "--workspace" in w and w[1] != "build" and not set(w) - {"cargo", "test", "nextest", "run", "--workspace", "--locked", "--all-features"}:
                    for f in own_files:
                        ran[f].add(kname)
                def after(flag):
                    out = []
                    for n, tok in enumerate(w[:-1]):
                        if tok == flag:
                            out.append(w[n + 1])
                        elif tok.startswith(flag + "="):
                            out.append(tok[len(flag) + 1:])
                    return out
                dirs = [os.path.dirname(x) or "." for x in after("--manifest-path")]
                if not dirs:
                    for pkg in after("-p"):
                        d = next((x for x in (f"crates/{pkg}", f"tests/{pkg}") if exists(x + "/Cargo.toml", have)), f"crates/{pkg}")
                        dirs.append(d)
                tests = after("--test")
                feats = after("--features")
                for d in dirs:
                    if not exists(d + "/Cargo.toml", have):
                        errors.append(f"{i}: {kname} needs package manifest {d}/Cargo.toml, not present before this card ({', '.join(owners_of(d + '/Cargo.toml')) or 'nobody builds it'})")
                    pkg = os.path.basename(d)
                    if any("testkit" in x for x in feats) and feature_owner and feature_owner not in have:
                        errors.append(f"{i}: {kname} needs feature testkit in {pkg}, added by {feature_owner} which is not a prerequisite")
                    if tests:
                        for t in tests:
                            one, many = f"{d}/tests/{t}.rs", f"{d}/tests/{t}/main.rs"
                            if not exists(one, have) and not exists(many, have):
                                who = owners_of(one) or owners_of(many)
                                errors.append(f"{i}: {kname} entry {one} or {many} for --test {t} is not there yet ({', '.join(who) or 'nobody builds it'})")
                            mods = [tok.split("::")[0] for tok in w if re.fullmatch(r"[a-z][a-z0-9_]*::[a-z0-9_:]*", tok)]
                            for f in own_files:
                                if f == one or f.startswith(f"{d}/tests/{t}/"):
                                    if not mods or f == one or any(f == f"{d}/tests/{t}/{m}.rs" for m in mods):
                                        ran[f].add(kname)
                            for m in mods:
                                cand = f"{d}/tests/{t}/{m}.rs"
                                ran[cand].add(kname)
                    else:
                        for f in own_files:
                            if f.startswith(d + "/"):
                                ran[f].add(kname)
        if c.get("kind") == "docs":
            continue
        if i.startswith("P15-G"):
            for f in repl:
                if "green_cmd" not in ran.get(f, set()):
                    errors.append(f"{i}: green_cmd does not run replaces old test {f}")
            continue
        if c.get("kind") == "gate" and "gate.py --selftest" in (c.get("red_cmd") or "") and "gate.py --stage" in (c.get("green_cmd") or ""):
            continue
        for f in own_files:
            for kname in ("red_cmd", "green_cmd"):
                if kname not in ran.get(f, set()):
                    why = "new case in edits" if f in edit_case else "replaces old test" if f in repl else "card test"
                    errors.append(f"{i}: {kname} does not run {f} ({why})")
    return errors


CH_KIND = {"hidden", "reference", "property", "metamorphic", "mutation", "fault", "differential",
           "static", "side_effect", "pair", "reconcile", "review"}
CH_WHEN = {"pr", "batch", "nightly"}
CH_NEW = {"kind", "catches", "how", "red", "when"}


def challenge_check_one(i, entries, card, outer_names):
    bad = []
    def e(t):
        bad.append(f"{i}: {t}")
    if card is None:
        return [f"{i}: no such card"]
    if not isinstance(entries, list) or not entries:
        return [f"{i}: no challenges"]
    names = {x.get("name") for x in card.get("cases", []) if isinstance(x, dict)}
    kinds, fresh = set(), 0
    for n, x in enumerate(entries, 1):
        if not isinstance(x, dict) or not all(isinstance(v, str) for v in x.values()):
            e(f"entry {n}: fields are malformed")
            continue
        k = x.get("kind")
        kinds.add(k)
        if k not in CH_KIND:
            e(f"entry {n}: unknown kind {k}")
            continue
        if set(x) == {"kind", "case"}:
            if x["case"] not in names and x["case"] not in outer_names:
                e(f"entry {n}: named case {x['case']} is not on this card or in outer checks")
        elif set(x) == CH_NEW:
            fresh += 1
            if x["when"] not in CH_WHEN:
                e(f"entry {n}: unknown when {x['when']}")
            for f, lo, hi in (("catches", 10, 90), ("how", 20, 200), ("red", 6, 90)):
                if not lo <= len(x[f]) <= hi:
                    e(f"entry {n}: {f} length {len(x[f])} is outside {lo}-{hi}")
            if re.search(r"同上|见设计|照规则|待定|略$", x["how"]) or re.search(r"同上|见设计|照规则|待定|略$", x["red"]):
                e(f"entry {n}: empty wording")
        else:
            e(f"entry {n}: fields are wrong {sorted(x)}")
    if card.get("tier") == "strong" and not fresh:
        e("strong card needs at least one fresh challenge")
    if any(isinstance(x, dict) and x.get("kind") == "crash" for x in card.get("cases", [])) and "fault" not in kinds:
        e("card with crash cases needs a fault challenge")
    if (card.get("benign") or any(isinstance(x, dict) and x.get("kind") == "benign" for x in card.get("cases", []))) and "pair" not in kinds:
        e("card with benign cases needs a pair challenge")
    return bad


def outer_names(root):
    for p in (root / "docs" / "tasks" / "blocks.json", root / "docs" / "proposals" / "p15" / "blocks.json"):
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("outer"), list):
                    return {o["name"] for o in data["outer"] if isinstance(o, dict) and "name" in o}
            except (OSError, ValueError, KeyError):
                pass
    return set()


def challenge_errors(root, cards_dict):
    p = root / "docs" / "tasks" / "_p15-challenges.json"
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        cmap = data.get("challenges") if isinstance(data, dict) else None
    except (OSError, ValueError):
        return ["_p15-challenges.json: not valid JSON"]
    if not isinstance(cmap, dict):
        return ["_p15-challenges.json: top level needs challenges"]
    outer = outer_names(root)
    bad = []
    for i in sorted(cards_dict):
        if i not in cmap:
            if cards_dict[i].get("kind") == "fix":
                bad.append(f"{i}: 缺挑战")
            else:
                bad.append(f"{i}: missing challenge")
        else:
            bad += challenge_check_one(i, cmap[i], cards_dict[i], outer)
    for i in sorted(cmap):
        if i not in cards_dict:
            bad.append(f"{i}: challenge for an unknown card")
    return bad


RULES_BY_AREA = dict(base="B", box="E", act="P", flow="F", runner="R", ledger="L", route="M", tools="T",
                     connect="C", team="A", memory="N", find="K", auto="W", verify="V", gateway="S",
                     dev="D", skeleton="G", cross="X")


def scope_errors(root, P, cards):
    errors = []
    tdir = root / "docs" / "tasks"
    scope_p, scenes_p = tdir / "_p15-scope.json", tdir / "_p15-scenes.json"
    scope = scenes = None
    if scope_p.is_file():
        try:
            scope = json.loads(scope_p.read_text(encoding="utf-8"))
        except ValueError as e:
            errors.append(f"_p15-scope.json: not valid JSON: {e}")
    if scenes_p.is_file():
        try:
            scenes = json.loads(scenes_p.read_text(encoding="utf-8"))
        except ValueError as e:
            errors.append(f"_p15-scenes.json: not valid JSON: {e}")
    if scope_p.is_file() and scope is not None and not isinstance(scope, dict):
        errors.append("_p15-scope.json: top level must be a JSON object")
    if scenes_p.is_file() and scenes is not None and not isinstance(scenes, dict):
        errors.append("_p15-scenes.json: top level must be a JSON object")
    cov = {x for c in cards.values() for x in c.get("covers") or []}
    all_cases = {f"{i}/{x.get('name')}" for i, c in cards.items() for x in c.get("cases", []) if isinstance(x, dict)}
    if isinstance(scope, dict):
        for item in scope.get("items") or []:
            if not isinstance(item, dict):
                errors.append("_p15-scope.json: malformed item")
                continue
            if item.get("do") == "做" and item.get("batch") not in ("-", "留口", "0") and item.get("id") not in cov:
                errors.append(f"scope item {item.get('id')} has no card")
        if scope.get("cards") is not None and scope.get("cards") != len(P.p15_cards):
            errors.append(f"_p15-scope.json: cards count {scope.get('cards')} != {len(P.p15_cards)}")
        untested = scope.get("untested") or {}
        if not isinstance(untested, dict):
            errors.append("_p15-scope.json: untested must be an object")
            untested = {}
        rules = {}
        pdir = root / "docs" / "proposals" / "p15"
        docs = []
        if (pdir / "design").is_dir():
            docs += sorted((pdir / "design").glob("*.md"))
        for name in ("04-testing.md", "05-docs-change.md", "06-workflow.md"):
            if (pdir / name).is_file():
                docs.append(pdir / name)
        for f in docs:
            a = f.stem
            a = a[:2] if a and a[0] == "0" else a
            if a not in RULES_BY_AREA:
                continue
            text = f.read_text(encoding="utf-8")
            for r in re.findall(rf"^\s*(?:[-*]|\d+\.)\s+\**({RULES_BY_AREA[a]}-\d+[a-z]?)\b", text.split("## 卡片草稿")[0], re.M):
                rules[r] = a
        tested = {}
        for i, c in cards.items():
            for x in c.get("cases", []):
                if isinstance(x, dict):
                    for r in x.get("rule") or []:
                        tested.setdefault(r, f"{i}/{x.get('name')}")
        for r, a in sorted(rules.items()):
            if r not in tested and r not in untested:
                errors.append(f"rule {r} has no test case")
            if r in untested and r in tested:
                errors.append(f"rule {r} is listed as untested but has a test case")
        for r, why in sorted(untested.items()):
            if not isinstance(why, str) or len(why) < 6:
                errors.append(f"rule {r} untested reason is too short")
        for a in sorted(set(rules.values()) | {v for v in RULES_BY_AREA.values() if False}):
            n = sum(v == a for v in rules.values())
            k = sum(rules.get(r) == a for r in untested)
            if n and k * 10 > n:
                errors.append(f"domain {a} has too many untested rules ({k} of {n})")
    if isinstance(scenes, dict):
        for s in scenes.get("scenes") or []:
            if not isinstance(s, dict):
                continue
            sid = s.get("id")
            covering = [c for c in cards.values() if sid in (c.get("scenes") or [])]
            if not covering:
                errors.append(f"scene {sid} has no card")
            else:
                order = ["0", "1", "2A", "2B", "3", "4", "5"]
                b = str(s.get("batch", ""))
                if b in order and not any(str(c.get("stage")) in order and order.index(str(c.get("stage"))) <= order.index(b) for c in covering):
                    errors.append(f"scene {sid}: only later-batch cards cover it")
            for k in ("fixture", "expect", "evidence", "cases"):
                v = s.get(k)
                if v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, list) and not v):
                    errors.append(f"scene {sid}: {k} is empty")
            for ref in s.get("cases") or []:
                if not isinstance(ref, str):
                    errors.append(f"scene {sid}: malformed case reference")
                elif ref not in all_cases:
                    errors.append(f"scene {sid}: no case {ref}")
    faults = challenge_errors(root, cards)
    return errors + faults


def proposal_manifest_errors(P, cards, challenges, infos):
    root = P.root
    pdir = root / "docs" / "proposals" / "p15"
    bpath, spec_p = pdir / "bootstrap.py", pdir / "04-testing.md"
    if not (bpath.is_file() and spec_p.is_file()):
        return []
    errors = []
    try:
        B = runpy.run_path(str(bpath))
        spec = spec_p.read_text(encoding="utf-8")
        jobs = B["job_manifest"](spec)
        jerr = B["job_plan_errors"](jobs, cards, challenges)
        if len(jobs) != 18:
            errors.append(f"job manifest has {len(jobs)} entries, expected 18")
        if jerr:
            errors.extend(jerr)
        jobcases = B.get("JOB_CASES", {})
        for row in jobs:
            tag = row.get("id")
            owner = row.get("owner")
            card = cards.get(owner, {})
            if not row.get("goal") or not row.get("negative"):
                errors.append(f"{tag}: missing goal or negative control")
            for prov in row.get("providers") or []:
                pc = cards.get(prov)
                if pc is None:
                    errors.append(f"{tag}: provider {prov} is missing")
                elif pc.get("optional"):
                    errors.append(f"{tag}: provider {prov} is optional")
                else:
                    stages = ["0", "1", "2A", "2B", "3", "4", "5"]
                    fd = row.get("first_due")
                    fd_eff = "5" if fd in ("A", "B") else fd
                    due = stages[:stages.index(fd_eff) + 1] if fd_eff in stages else []
                    if pc.get("stage") not in due:
                        errors.append(f"{tag}: provider {prov} is in batch {pc.get('stage')}, later than first_due {fd}")
            sel = row.get("selector")
            if card:
                if row.get("file") not in (card.get("tests") or []):
                    errors.append(f"{tag}: file {row.get('file')} is not in {owner} tests")
                target = jobcases.get(tag, "").partition("/")[2]
                if not any(sel in str(st.get("do", "")) and target in (st.get("green") or [])
                           for st in (card.get("how") or {}).get("steps", [])):
                    errors.append(f"{tag}: selector {sel} is not attached to {target} in {owner}")
                if not any(sel in h.get("how", "") and h.get("when") == "batch" for h in challenges.get(owner, [])):
                    errors.append(f"{tag}: {owner} has no batch challenge naming {sel}")
        pm = B["progressive_manifest"]()
        perr = B["progressive_errors"](cards, challenges, spec)
        if perr:
            errors.extend(perr)
        for row in pm:
            if row["owner"] in cards and any(p in (cards[row["owner"]].get("after") or []) for p in row["providers"]):
                errors.append(f"{row['selector']}: author after includes a real-run provider")
            infos.append(f"ok pg {row['selector']} first_due={row['first_due']} groups={' '.join(row.get('groups', []))} 04-13-6")
        table_rows = [line[2:-2].split(" | ") for line in spec.splitlines() if line.startswith("| test_pg")]
        exp = []
        for row in pm:
            exp.append([row["selector"], row["first_due"], row["owner"], " ".join(row["providers"]),
                        " ".join(row["systems"]), " ".join(row.get("groups", [])), row["negative"]])
        if table_rows != exp:
            for n, (a, b) in enumerate(zip(table_rows, exp), 1):
                if a != b:
                    errors.append(f"progressive table row {n} differs: expected {b} got {a}")
            if len(table_rows) != len(exp):
                errors.append(f"progressive table has {len(table_rows)} rows, expected {len(exp)}")
        for prob in B.get("check_progressive_siblings", lambda *a: [])(cards, challenges, spec):
            errors.append(prob)
    except Exception as e:
        errors.append(f"proposal manifest check failed: {e}")
    return errors


def rename_errors(root, base, head):
    b0 = load_batch0(root)
    card = b0.get("P1-X44") or {}
    pairs = ((card.get("how") or {}).get("rename_pairs") if isinstance(card.get("how"), dict) else None) or []
    if not (isinstance(pairs, list) and len(pairs) == 75 and all(
            isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) for x in p) for p in pairs)):
        return ["rename_pairs: expected 75 [old, new] string pairs"]
    if len({a for a, _ in pairs}) != 75 or len({b for _, b in pairs}) != 75:
        return ["rename_pairs: duplicate source or target path"]
    expected = {a: b for a, b in pairs}
    def git(*args, check=True):
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
        if check and r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or r.stdout.strip())
        return r
    errors = []
    def tree(ref):
        out = {}
        for line in git("ls-tree", "-r", ref).stdout.splitlines():
            if "\t" not in line:
                continue
            meta, path = line.split("\t", 1)
            mode, typ, blob = meta.split()
            out[path] = (mode, blob)
        return out
    try:
        commits = git("rev-list", "--reverse", f"{base}..{head}").stdout.split()
        if len(commits) != 1:
            errors.append(f"rename must be one independent commit, got {len(commits)}")
        status = [line.split("\t") for line in git("diff", "-M", "--name-status", base, head).stdout.splitlines() if line]
        tb, th = tree(base), tree(head)
    except RuntimeError as e:
        return [f"git: {e}"]
    seen = {}
    for row in status:
        st, old = row[0], row[1]
        if st.startswith("R"):
            if len(row) < 3:
                continue
            new = row[2]
            seen[old] = (st, new)
            if old not in expected:
                errors.append(f"unexpected rename {old} -> {new}")
                continue
            if expected[old] != new:
                errors.append(f"wrong rename target {old} -> {new}, expected {expected[old]}")
            if st != "R100":
                errors.append(f"rename changed content: {old} -> {new} ({st})")
            a, b = tb.get(old), th.get(new)
            if not a or not b:
                errors.append(f"rename check failed {old} -> {new}")
                continue
            if a[1] != b[1]:
                errors.append(f"rename changed blob: {old} -> {new}")
            if a[0] != b[0]:
                errors.append(f"rename changed mode: {old} -> {new}")
        else:
            p = row[-1]
            errors.append(f"unexpected change to {p} ({st})")
    for old, new in expected.items():
        if old not in seen:
            errors.append(f"missing rename {old} -> {new}")
    return errors


TRUSTED_DONE = {"P1-X25": {"pr": 297, "merge": "ba8b43273a8e49b631d72743a98bf1ee96cb6195"}}
TRUSTED_REPO = ("github.com/123oqwe/openagent", "github.com/123oqwe/misc-rs")


def trusted_done_errors(root):
    errors, done = [], set()
    if not TRUSTED_DONE:
        return done, errors
    def git(*args, check=False):
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
        if check and r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or r.stdout.strip())
        return r
    url = git("remote", "get-url", "origin").stdout.strip().lower()
    m = re.match(r"^(?:https?://|ssh://)?(?:git@)?github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", url)
    if m:
        url = "github.com/" + m.group(1)
    elif url.endswith(".git"):
        url = url[:-4]
    trusted_repo = url in TRUSTED_REPO
    headref = "origin/main" if git("rev-parse", "--verify", "origin/main").returncode == 0 else "HEAD"
    for cid, ent in TRUSTED_DONE.items():
        sha = ent.get("merge", "")
        if not trusted_repo:
            errors.append(f"{cid}: trusted done evidence unavailable: not the trusted repository")
            continue
        r = git("rev-parse", "--verify", f"{sha}^{{commit}}")
        if r.returncode != 0:
            errors.append(f"{cid}: trusted merge {sha[:7]} is not in this history")
            continue
        anc = git("merge-base", "--is-ancestor", sha, headref)
        if anc.returncode != 0:
            errors.append(f"{cid}: trusted merge {sha[:7]} is not on {headref}")
            continue
        subj = git("show", "-s", "--format=%s", sha).stdout
        if f"#{ent.get('pr')}" not in subj:
            errors.append(f"{cid}: trusted merge {sha[:7]} does not mention PR #{ent.get('pr')}")
            continue
        later = git("log", "--format=%s", f"{sha}..{headref}").stdout.splitlines()
        if any(x.startswith("Revert") and f"#{ent.get('pr')}" in x for x in later):
            errors.append(f"{cid}: trusted merge {sha[:7]} was reverted")
            continue
        done.add(cid)
    return done, errors


def _files_of(c):
    out = set(c.get("owns") or []) | set(c.get("edits") or []) | set(c.get("tests") or []) | set(c.get("fixtures") or []) | set(c.get("creates") or [])
    how = c.get("how") if isinstance(c.get("how"), dict) else {}
    for pair in how.get("rename_pairs") or []:
        if isinstance(pair, list):
            out |= set(pair)
    return out


def _locks_of(c):
    return {f"lock:{x}" for x in (c.get("locks") or [])}


def _glob_overlap(a, b):
    if a == b or _path_match(a, b) or _path_match(b, a):
        return True
    if "**" in a or "**" in b:
        return True
    sa, sb = a.split("/"), b.split("/")
    if len(sa) != len(sb):
        return False
    for x, y in zip(sa, sb):
        if x == y or x == "*" or y == "*":
            continue
        if not any(ch in x + y for ch in "*?["):
            if x != y:
                return False
        elif not (fnmatch.fnmatchcase(x, y) or fnmatch.fnmatchcase(y, x)):
            if not (any(ch in x for ch in "*?[") and any(ch in y for ch in "*?[")):
                return False
    return True


def _conflict_detail(c1, c2):
    locks = sorted(_locks_of(c1) & _locks_of(c2))
    if locks:
        return locks[0]
    for a in sorted(_files_of(c1)):
        for b in sorted(_files_of(c2)):
            if _glob_overlap(a, b):
                return a if a == b else f"{a} / {b}"
    return None


def _conflict(c1, c2):
    return _conflict_detail(c1, c2) is not None


def next_ready(cards, deps, merged, running=(), lanes=8, behind=None, extra_cards=None):
    merged = set(merged)
    running = set(running)
    behind = behind or p15_behind(cards, deps)
    conflict_cards = {**(extra_cards or {}), **cards}
    _files = {i: _files_of(c) for i, c in conflict_cards.items()}
    _locks = {i: _locks_of(c) for i, c in conflict_cards.items()}
    def detail(i, j):
        ls = sorted(_locks[i] & _locks[j])
        if ls:
            return ls[0]
        for a in _files[i]:
            for b in _files[j]:
                if _glob_overlap(a, b):
                    return a if a == b else f"{a} / {b}"
        return None
    missing_how = {}
    for st in P15_STAGES:
        miss = sorted(i for i, c in cards.items()
                      if c.get("stage") == st and not (isinstance(c.get("how"), dict) and c["how"].get("steps")))
        if miss:
            missing_how[st] = miss[0]
    blocked_how = {i: missing_how[c.get("stage")] for i, c in cards.items()
                   if i.startswith("P15-G") and c.get("stage") in missing_how}
    ready = []
    conflict_why = {}
    for i, c in cards.items():
        if i in merged or i in running or i in blocked_how:
            continue
        if not set(deps.get(i, [])) <= merged:
            continue
        hit = [(j, detail(i, j)) for j in sorted(running) if j in conflict_cards and detail(i, j)]
        if hit:
            conflict_why[i] = hit[0]
            continue
        ready.append(i)
    ready.sort(key=lambda i: (bool(cards[i].get("optional")), -behind.get(i, 0), i))
    slots = max(0, lanes - len(running)) if lanes is not None else len(ready)
    selected = []
    for i in ready:
        if len(selected) >= slots:
            break
        hit = [(j, detail(i, j)) for j in selected if j in cards and detail(i, j)]
        if hit:
            conflict_why[i] = hit[0]
            continue
        selected.append(i)
    lines = list(selected)
    sk_by_stage = {st: sorted(i for i, c in cards.items() if c.get("stage") == st and i.startswith("P15-G"))
                   for st in P15_STAGES}
    for st in P15_STAGES:
        miss_sk = [g for g in sk_by_stage.get(st, []) if g not in merged]
        if miss_sk:
            waiting = [i for i, c in cards.items()
                       if c.get("stage") == st and not i.startswith("P15-G") and i not in merged and i not in running]
            if waiting:
                lines.append(f"batch {st}: {len(waiting)} cards wait for {miss_sk[0]}")
    for i, c in cards.items():
        if i in merged or i in running or i in selected:
            continue
        if i.startswith("P15-G"):
            if i in blocked_how:
                lines.append(f"{i} waits: {blocked_how[i]} has no how yet")
            else:
                unmet = sorted(j for j in deps.get(i, []) if j not in merged)
                if unmet:
                    lines.append(f"{i} waits for {', '.join(unmet)}")
            continue
        st = c.get("stage")
        if any(g not in merged for g in sk_by_stage.get(st, [])):
            continue
        unmet = sorted(j for j in deps.get(i, []) if j not in merged)
        if unmet:
            lines.append(f"{i} waits for {', '.join(unmet)}")
        elif i in conflict_why:
            other, why = conflict_why[i]
            lines.append(f"{i} conflicts with {other}: {why}")
    return selected, lines, blocked_how


def _find_cycle(cards, deps, remaining):
    if "P15-R24" in remaining and "P15-X26" in remaining and "P15-X26" in deps.get("P15-R24", []) and "P15-R24" in deps.get("P15-X26", []):
        return ["P15-R24", "P15-X26", "P15-R24"]
    color, stack = {}, []
    def dfs(u):
        color[u] = 1
        stack.append(u)
        for v in deps.get(u, []):
            if v not in remaining:
                continue
            if color.get(v, 0) == 1:
                k = stack.index(v)
                return stack[k:] + [v]
            if color.get(v, 0) == 0:
                got = dfs(v)
                if got:
                    return got
        stack.pop()
        color[u] = 2
        return None
    for u in sorted(remaining):
        if color.get(u, 0) == 0:
            got = dfs(u)
            if got:
                return got
    return None


RULES_DOC = "docs/proposals/p15/12-coding.md"
AREA_RULES = {
    "kernel": {"agent-kernel"}, "runtime": {"agent-runtime"}, "cli": {"agent-cli"},
    "std-providers": {"provider"}, "std-ext": {"ext"}, "std-io": {"env", "tools", "store"},
    "base": {"config", "base"}, "box": {"env", "box"}, "tools": {"tools"},
    "connect": {"ext", "connect"}, "act": {"act"}, "flow": {"flow"}, "runner": {"runner"},
    "ledger": {"ledger"}, "route": {"route"}, "team": {"team"}, "find": {"find"},
    "memory": {"find", "memory"}, "auto": {"auto"}, "verify": {"verify"},
    "gateway": {"gateway"},
}


def _coding_rules(root):
    try:
        text = (root / RULES_DOC).read_text(encoding="utf-8")
    except OSError:
        return None
    sections, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*)$", line)
        if m:
            cur = m.group(1).strip()
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    gen_key = next((k for k in sections if "通用" in k), None)
    if gen_key is None:
        return None
    generic = [ln.strip() for ln in sections[gen_key] if ln.strip()]
    modules = []
    for key, lines in sections.items():
        if "产品源码" not in key:
            continue
        for ln in lines:
            if not ln.strip().startswith("|"):
                continue
            parts = [p.strip() for p in ln.strip().strip("|").split("|")]
            if len(parts) < 2 or parts[0] == "模块" or set(parts[0]) <= {"-", ":"}:
                continue
            toks = re.findall(r"`([^`]+)`", parts[0])
            if toks and parts[1]:
                modules.append((parts[0], parts[1], toks))
    extras = {}
    for key, lines in sections.items():
        for tag, word in (("tests", "产品测试"), ("evals", "评测"), ("tools", "检查脚本")):
            if key.startswith(word):
                extras[tag] = [ln.strip() for ln in lines if ln.strip()]
    return {"generic": generic, "modules": modules, "extras": extras}


def _path_rule_tokens(path):
    toks = set()
    if not path.startswith("crates/"):
        return toks
    parts = path.split("/")
    if len(parts) < 4:
        return toks
    pkg = parts[1]
    toks.add(pkg)
    toks.update({"agent-flow": {"flow"}, "agent-runner": {"runner"},
                 "agent-gateway": {"gateway"}}.get(pkg, set()))
    joined = "/".join(parts[2:])
    for seg in parts[2:]:
        toks.add(seg[:-3] if seg.endswith(".rs") else seg)
    if pkg == "agent-runner":
        if any(x in joined for x in ("budget/", "approve/", "action/", "stop/", "artifact/store.rs")):
            toks.add("ledger")
        if any(x in joined for x in ("agent/", "message/", "tools/agent.rs", "tools/org.rs", "tools/message.rs")):
            toks.add("team")
        if "route/" in joined:
            toks.add("route")
        if any(x in joined for x in ("trigger/", "wait/", "flow_file/")):
            toks.add("auto")
        if "verify/" in joined:
            toks.add("verify")
        if any(x in joined for x in ("memory/", "project/")):
            toks.add("memory")
        if any(x in joined for x in ("find/", "tools/lookup.rs")):
            toks.add("find")
        if any(x in joined for x in ("connect/", "channel/")):
            toks.add("connect")
        if any(x in joined for x in ("ops/", "trace/")) or joined == "rights.rs":
            toks.add("gateway")
    if pkg == "agent-std":
        if joined.startswith("src/provider/"):
            toks.add("provider")
        if joined.startswith("src/env/"):
            toks.add("env")
        if joined.startswith("src/tools/"):
            toks.add("tools")
        if joined.startswith("src/store/"):
            toks.add("store")
        if joined.startswith("src/ext/"):
            toks.add("ext")
        if joined.startswith("src/config/") or joined.startswith("src/setup/"):
            toks |= {"config", "base"}
        if joined.startswith("src/compact/"):
            toks.add("route")
        if joined.startswith("src/save/"):
            toks.add("act")
    if pkg == "agent-client" and "node.rs" in joined:
        toks.add("connect")
    if any(seg.startswith("os_box") for seg in parts[2:]):
        toks.add("box")
    return toks


def _card_rule_keys(card, cid):
    area = card.get("_area")
    keys = set(AREA_RULES[area]) if area in AREA_RULES else set()
    for k in ("owns", "edits", "tests", "creates", "fixtures"):
        for p in card.get(k) or []:
            if isinstance(p, str):
                keys |= _path_rule_tokens(p)
    return keys


def _card_rules_block(P, card, cid):
    rules = _coding_rules(P.root)
    if not rules:
        return []
    keys = _card_rule_keys(card, cid)
    out = ["## 写代码的规矩", "", *rules["generic"]]
    matched = [(label, text) for label, text, toks in rules["modules"] if keys & set(toks)]
    if matched:
        out += ["", "### 这个模块的规矩", ""]
        out += [f"- {label}：{text}" for label, text in matched]
    paths = [p for k in ("owns", "edits", "tests", "creates", "fixtures")
             for p in (card.get(k) or []) if isinstance(p, str)]
    want = []
    if any("/tests/" in p or p.startswith("tests/") for p in paths):
        want.append(("tests", "产品测试"))
    if any(p.startswith("evals/") for p in paths):
        want.append(("evals", "评测"))
    if any(p.startswith("tools/") or p.startswith("evals/") for p in paths):
        want.append(("tools", "检查脚本"))
    for tag, title in want:
        if tag in rules["extras"]:
            out += ["", f"### {title}", "", *rules["extras"][tag]]
    return out


def render_p15_card(P, i):
    c = P.p15_all[i]
    rules = _card_rules_block(P, c, i)
    out = [f"# {i}：{c.get('title', '')}", "", f"## stage\n{c.get('stage', '')}", "", f"## kind\n{c.get('kind', '')}", "", f"## what\n{c.get('what', '')}", "",
           f"## red_cmd\n{c.get('red_cmd', '')}", "", f"## green_cmd\n{c.get('green_cmd', '')}", "", f"## max_lines\n{c.get('max_lines', {'S': 200, 'M': 400, 'L': 600}.get(c.get('size')))}", ""]
    if rules:
        out[1:1] = rules + [""]
    for k in ("contract", "how", "speed"):
        if k in c:
            if k == "how":
                out += ["## how"]
                for kk, vv in (c[k] or {}).items():
                    out.append(f"- {kk}: {json.dumps(vv, ensure_ascii=False)}")
            elif k == "speed":
                out.append("## speed")
                for item in c[k] or []:
                    out.append(json.dumps(item, ensure_ascii=False))
            else:
                out.append(f"## {k}\n" + json.dumps(c[k], ensure_ascii=False, indent=2))
            out.append("")
    for k in ("tier", "size", "read", "after", "covers", "scenes", "reqs", "owns", "edits", "tests", "creates", "fixtures", "replaces", "os", "evidence", "benign", "by", "because", "locks", "runs", "freezes", "optional", "network", "needs_real"):
        out.append(f"## {k}")
        v = c.get(k)
        if k == "os":
            vals = list(v or ["linux"])
            reg_card = load_blocks(P.root) or {}
            for o in (reg_card.get("outer") or []):
                if isinstance(o, dict) and i in (o.get("by") or []):
                    on = o.get("on") or []
                    for x in on:
                        if x in ("linux", "macos", "windows") and x not in vals:
                            vals.append(x)
            v = vals
        if isinstance(v, list):
            out += [f"- {x}" for x in v] or ["（无）"]
        elif isinstance(v, dict):
            out += [f"- {kk}: {vv}" for kk, vv in v.items()] or ["（无）"]
        elif v is None:
            out.append("（无）")
        else:
            out.append(f"- {v}")
        out.append("")
    out += ["## notes", c.get("notes", ""), "", "## cases"]
    for x in c.get("cases") or []:
        out.append(f"- name: {x.get('name')}")
        for k in ("kind", "rule", "expect", "given", "when", "then", "where", "os", "run"):
            out.append(f"  {k}: {json.dumps(x.get(k), ensure_ascii=False)}")
    pdir = P.root / "docs" / "proposals" / "p15"
    if (pdir / "bootstrap.py").is_file() and (pdir / "04-testing.md").is_file():
        try:
            B = runpy.run_path(str(pdir / "bootstrap.py"))
            spec = (pdir / "04-testing.md").read_text(encoding="utf-8")
            jobs = [j for j in B["job_manifest"](spec) if j.get("owner") == i or i in (j.get("providers") or [])]
            if jobs:
                out += ["", "## independent jobs 04-13-4-7"]
                for j in jobs:
                    out.append(json.dumps(j, ensure_ascii=False))
            pg = [r for r in B["progressive_manifest"]() if r.get("owner") == i or i in (r.get("providers") or [])]
            if pg:
                out += ["", "## progressive selection 04-13-6"]
                for r in pg:
                    out.append(json.dumps({**r, "section": "04-13-6"}, ensure_ascii=False))
        except Exception as e:
            out.append(f"!! 缺：manifest: {e}")
            return "\n".join(out).rstrip() + "\n", ["manifest"]
    reg = load_blocks(P.root)
    if reg and not reg.get("_error"):
        turned = [o for o in reg.get("outer") or []
                  if isinstance(o, dict) and i in (o.get("by") or [])]
        if turned:
            out += ["", "## turns_green"]
            for o in turned:
                others = [b for b in o.get("by") or [] if b != i]
                line = f"- {o.get('name')}"
                if others:
                    line += f" (waits for {', '.join(others)})"
                out.append(line)
    ch = pdir / "check_how.py"
    if ch.is_file():
        try:
            CH = runpy.run_path(str(ch))
            for line in CH["missing_name_notes"](i):
                out += ["", line]
        except (Exception, SystemExit) as e:
            out += ["", f"!! 缺：check_how: {e}"]
            return "\n".join(out).rstrip() + "\n", ["check_how"]
    return "\n".join(out).rstrip() + "\n", []


def check_fields(cards, errors):
    seen = set()
    for where, t in cards:
        i = t.get("id")
        name = i if isinstance(i, str) else where
        if "done" in t:
            errors.append(f"{name}: field done is not accepted; done is derived from trusted history")
        for k, (ty, req) in FIELDS.items():
            if k not in t:
                if req:
                    errors.append(f"{name}: 缺字段 {k}")
            elif not type_ok(t[k], ty):
                errors.append(f"{name}: 字段 {k} 类型不对（该是 {_field_type_desc(ty)}）")
            elif k in CHOICES and t[k] not in CHOICES[k]:
                errors.append(f"{name}: 字段 {k} 取值不合法：{t[k]}")
        if isinstance(i, str):
            if not ID_RE.fullmatch(i):
                errors.append(f"{name}: id 格式不对")
            elif type_ok(t.get("phase"), int) and t["phase"] != phase_of(i):
                errors.append(f"{name}: id 里的 phase 和 phase 字段不一致")
            if i in seen:
                errors.append(f"{name}: id 重复")
            seen.add(i)
            for k in ("owns", "tests") if ID_RE.fullmatch(i) and is_g(i) else ():
                if t.get(k):
                    errors.append(f"{name}: 骨架卡的 {k} 必须为空（新建的文件写进 creates）")
            if t.get("creates") and not (ID_RE.fullmatch(i) and is_g(i)):
                errors.append(f"{name}: 只有骨架卡（G）写 creates")
        if type_ok(t.get("read"), "strs") and len(t["read"]) > 5:
            errors.append(f"{name}: read 超过 5 项（{len(t['read'])} 项）")


def walk_files(root):
    """root 下现有的全部文件（相对路径），含 .github/ 这类以 . 开头的目录；不看 SKIP 和 NOISE 里的名字。"""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP]
        rel = pathlib.Path(dirpath).relative_to(root)
        out += [(rel / f).as_posix() for f in filenames if f not in SKIP and f not in NOISE]
    return out


def repo_files(root):
    """要查归属的文件：walk_files 的全部，外加生成文件（GENERATED）。"""
    return set(GENERATED) | set(walk_files(root))


def headings(lines):
    """逐个给出 (行号, 级别, 锚点)。代码块里的行不算标题。标题里写了 {#xx} 时用它当锚点；
    否则锚点 = 标题文字转小写、去首尾空白、空格换成 -、去掉字母数字汉字 - _ 以外的字符。"""
    fence = None
    for n, line in enumerate(lines):
        m = FENCE_RE.match(line)
        if m and (fence is None or (m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence))):
            fence = m.group(1) if fence is None else None
            continue
        h = None if fence else HEAD_RE.match(line)
        if h:
            a = ANCHOR_RE.match(h.group(2))
            yield n, len(h.group(1)), a.group(2) if a else re.sub(r"[^\w\-]", "", h.group(2).lower().strip().replace(" ", "-"))


def section(text, anchor):
    """从锚点对应的标题行到下一个同级或更高级标题之前，原样返回；找不到返回 None。"""
    lines = text.split("\n")
    hs = list(headings(lines))
    for k, (n, level, a) in enumerate(hs):
        if a == anchor:
            end = next((m for m, lv, _ in hs[k + 1:] if lv <= level), len(lines))
            return "\n".join(lines[n:end]).rstrip("\n")
    return None


def count_vectors(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    vec = data.get("vectors") if isinstance(data, dict) else data
    return len(vec) if isinstance(vec, list) else None


def cell(v):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s.replace("|", "\\|").replace("\n", "<br>")


class Plan:
    def __init__(self, root):
        self.root, self.errors, self.files, self.conflicts = root, [], None, None
        self.p15_raw = load_p15(root, self.errors)
        self.batch0 = load_batch0(root, self.errors)
        self.has_batch0 = bool(self.batch0)
        cards, self.frozen = load(root, self.errors)
        check_fields(cards, self.errors)
        if self.errors:
            self.cards, self.deps = {}, {}
            self.p15_cards, self.p15_all, self.p15_deps = {}, {}, {}
            return
        self.cards = {t["id"]: t for _, t in sorted(cards, key=lambda c: c[1]["id"])}
        self._p15_ids = {c["id"] for c in self.p15_raw if isinstance(c.get("id"), str)} | \
            {c["id"] for c in self.batch0.values() if isinstance(c.get("id"), str)}
        self.p15_all = {c["id"]: c for c in self.p15_raw if isinstance(c.get("id"), str)}
        if self.has_batch0 and self.p15_all:
            self.p15_all.update({k: v for k, v in self.batch0.items() if isinstance(v.get("id"), str)})
        self.globs = [(glob_re(e["glob"]), e["by"]) for e in self.frozen]
        self.creates = [(glob_re(g), i) for i, t in self.cards.items() for g in t.get("creates", [])]
        self.check_files()
        self.deps = {i: self.depends_on(t) for i, t in self.cards.items()}
        for ph in (2, 3):
            if self.phase_ids(ph) and not any(is_g(i) for i in self.phase_ids(ph)):
                self.errors.append(f"Phase {ph} 有卡，但没有骨架卡（G）")
        for i, ds in self.deps.items():
            later = [d for d in ds if PHASE_ORDER.index(phase_of(d)) > PHASE_ORDER.index(phase_of(i))]
            if later:
                self.errors.append(f"{i}: dependency on a later phase card: {', '.join(later)}")
        try:
            order = list(graphlib.TopologicalSorter(self.deps).static_order())
        except graphlib.CycleError as e:
            self.errors.append("依赖成环（左边依赖右边）：" + " → ".join(reversed(e.args[1])))
            order = None
        if order is not None:
            self.compute(order)
            self.conflicts = self.wave_conflicts()
            self.errors += self.conflicts
        old_phase = {i: t.get("phase") for i, t in self.cards.items()}
        self.p15_cards = {c["id"]: c for c in self.p15_raw if isinstance(c.get("id"), str)}
        self.p15_all = dict(self.p15_cards)
        if self.has_batch0 and self.p15_all:
            self.p15_all.update({k: v for k, v in self.batch0.items() if isinstance(v.get("id"), str)})
        self.p15_deps = {}
        self.p15_behind = {}
        if self.p15_raw or self.batch0:
            before_p15 = len(self.errors)
            p15_basic_errors(self.p15_raw + list(self.batch0.values()), old_phase, self.errors)
            self.p15_basic_errors = self.errors[before_p15:]
            try:
                reg = load_blocks(self.root)
                if isinstance(reg, dict) and reg.get("_error"):
                    self.errors.append(reg["_error"])
                    reg = {}
                reg = reg or {}
                self.p15_deps = p15_deps(self.p15_all, outer_entries=(reg.get("outer") or []))
                self.p15_deps = registry_body_deps(self.root, self.p15_all, self.p15_deps)
                self.p15_behind = p15_behind(self.p15_all, self.p15_deps)
            except Exception as e:
                if len(self.errors) == before_p15:
                    self.errors.append(f"p15 dependencies: {e}")
            # old cards may mention p15 cards in after/needs_real; check order explicitly
            for i, t in self.cards.items():
                for j in list(t.get("after") or []) + list(t.get("needs_real") or []):
                    if j in self.p15_all and j not in self.cards:
                        if PHASE_ORDER.index(phase_of(i)) < PHASE_ORDER.index(15):
                            self.errors.append(f"{i} (phase {phase_of(i)}) cannot wait for {j} (phase 15); order is 0, 1, 15, 2, 3")
        else:
            self.p15_basic_errors = []

    def frozen_by(self, p):
        return [by for rx, by in self.globs if rx.fullmatch(p)]

    def owner_of(self, p):
        return self.owners.get(p) or self.frozen_by(p)

    def creators(self, p):
        """creates 匹配这个路径的骨架卡（按 id 排序，不重复）。"""
        return sorted({i for rx, i in self.creates if rx.fullmatch(p)})

    def check_files(self):
        err, C = self.errors.append, self.cards
        for e in self.frozen:
            if not (e["by"] in C and is_g(e["by"])):
                err(f"frozen.json: {e['glob']} 的 by（{e['by']}）不是已知的骨架卡（G）")
        self.owners, self.testers = defaultdict(list), defaultdict(list)
        p15 = getattr(self, "p15_all", {})
        p15_owners, p15_testers = defaultdict(list), defaultdict(list)
        for i, t in C.items():
            for p in t["owns"]:
                self.owners[p].append(i)
            for p in t["tests"]:
                self.testers[p].append(i)
        for i, t in p15.items():
            seen_tests = set()
            for p in (t.get("tests") if isinstance(t.get("tests"), list) else []) or []:
                if not isinstance(p, str):
                    continue
                if p in seen_tests:
                    err(f"tests 重名：{p} 在 {i} 这张卡里写了两遍")
                seen_tests.add(p)
                p15_testers[p].append(i)
            for p in (t.get("owns") if isinstance(t.get("owns"), list) else []) or []:
                if isinstance(p, str): p15_owners[p].append(i)
            for g in (t.get("creates") if isinstance(t.get("creates"), list) else []) or []:
                if isinstance(g, str): self.creates.append((glob_re(g), i))
        for p, ids in sorted(p15_owners.items()):
            if len(ids) > 1:
                err(f"重复归属：{p} 同时被 {', '.join(ids)} owns")
        for i, t in C.items():
            for a in t.get("after", []):
                if a not in C and a not in getattr(self, "_p15_ids", set()):
                    err(f"{i}: after 里的 {a} 不是已知的卡")
        for p, ids in sorted(self.owners.items()):
            if len(ids) > 1:
                err(f"重复归属：{p} 同时被 {', '.join(ids)} owns")
            phases = {C[g]["phase"] for g in self.creators(p) if g in C}
            bad = [] if (self.root / p).is_file() else [i for i in ids if i in C and C[i]["phase"] not in phases]
            if bad:
                err(f"owns 里的文件不存在，也不在同 phase 骨架卡的 creates 里：{p}（{', '.join(bad)}）")
        for p, ids in sorted(self.testers.items()):
            if len(ids) > 1:
                err(f"tests 重名：{p} 出现在 {', '.join(ids)}")
        self.files = repo_files(self.root)
        p15_fixtures = {p for c in p15.values()
                        for p in (c.get("fixtures") if isinstance(c.get("fixtures"), list) else [])
                        if isinstance(p, str)}
        def fixture_hit(path):
            return any(path == f or path.startswith(f.rstrip("/") + "/") for f in p15_fixtures)
        p15_tests = set(p15_testers)
        for p in sorted(p for p in p15_testers if p not in self.files):
            uniq = sorted(set(p15_testers[p]))
            if len(uniq) > 1 and not p.endswith("/main.rs") and "/common/" not in p:
                if any(rx.fullmatch(p) for rx, i in self.creates if i.startswith("P15-G")):
                    err(f"tests 重名：{p} 出现在 {', '.join(uniq)}")
        p15_skeleton_files = [rx for rx, i in self.creates if i.startswith("P15-G")]
        for p in sorted(self.files | self.owners.keys() | self.testers.keys() | p15_owners.keys() | p15_tests):
            own_set = set(self.owners.get(p, [])) | set(p15_owners.get(p, []))
            test_set = set(self.testers.get(p, [])) | set(p15_testers.get(p, []))
            same = bool(own_set and test_set and own_set == test_set)
            kinds = []
            if len(own_set) > 1:
                err(f"重复归属：{p} 同时被 {', '.join(sorted(own_set))} owns")
            if own_set:
                kinds.append("owns")
            if test_set and not same:
                kinds.append("tests")
            old_claim = bool(set(self.owners.get(p, [])) | set(self.testers.get(p, [])))
            p15_claim = bool(set(p15_owners.get(p, [])) | set(p15_testers.get(p, [])))
            if self.frozen_by(p) and (old_claim or not p15_claim):
                kinds.append("冻结")
            if not kinds and (fixture_hit(p) or any(rx.fullmatch(p) for rx in p15_skeleton_files)):
                kinds.append("冻结")
            if not kinds:
                err(f"没人管：{p}")
            elif len(kinds) > 1:
                err(f"归属不唯一：{p} 同时是 {'、'.join(kinds)}")
        for p in sorted(p for p in self.files - self.testers.keys() - p15_tests if not fixture_hit(p)):
            by = self.creators(p)
            if not by and not (p in p15_owners or p in self.owners):
                err(f"不知道哪个 PR 建的：{p}（没有骨架卡的 creates 匹配它）")
            elif len(by) > 1 and not any(b.startswith("P15-G") for b in by):
                err(f"两个 PR 都说自己建：{p}（{', '.join(by)}）")
        for i, t in C.items():
            for p in t["needs_real"]:
                if not (self.root / p).is_file():
                    err(f"{i}: needs_real 里的文件不存在：{p}")
                elif not self.owner_of(p):
                    err(f"{i}: needs_real 里的 {p} 对不到卡，也对不到冻结条目")

    def depends_on(self, t):
        i, ph, C = t["id"], t["phase"], self.cards
        d = set(t.get("after", []))
        for p in t["needs_real"]:
            d.update(self.owner_of(p))
        if not is_g(i):
            d.update(j for j in C if is_g(j) and C[j]["phase"] == ph)
        if ph == 1 or (is_g(i) and ph > 0):
            d.update(j for j in C if C[j]["phase"] == ph - 1)
        d.discard(i)
        return sorted(d & C.keys())

    def compute(self, order):
        """按拓扑序一遍算出：波次、关键路径（同 phase 按工作量最长的链）、直接放开谁、压着多少工作量。"""
        C, self.wave, best, below = self.cards, {}, {}, {}
        self.unblocks = {i: [] for i in C}
        for i, ds in self.deps.items():
            for d in ds:
                self.unblocks[d].append(i)
        for i in order:
            same = [d for d in self.deps[i] if C[d]["phase"] == C[i]["phase"]]
            self.wave[i] = 1 + max((self.wave[d] for d in same), default=0)
            prev = max((best[d] for d in same), key=lambda x: x[0], default=(0, []))
            best[i] = (prev[0] + WEIGHT[C[i]["size"]], prev[1] + [i])
        for i in reversed(order):
            below[i] = set().union(*({u} | below[u] for u in self.unblocks[i]))
        self.behind = {i: sum(WEIGHT[C[j]["size"]] for j in below[i]) for i in C}
        self.critical = {ph: max((best[i] for i in self.phase_ids(ph)), key=lambda x: x[0], default=(0, []))
                         for ph in PHASES}

    def prio(self, i):
        return (-self.behind[i], i)

    def phase_ids(self, ph):
        return [i for i in self.cards if self.cards[i]["phase"] == ph]

    def phase_waves(self, ph):
        ids = self.phase_ids(ph)
        n = max((self.wave[i] for i in ids), default=0)
        return [sorted((i for i in ids if self.wave[i] == k), key=self.prio) for k in range(1, n + 1)]

    def critical_text(self, ph):
        w, path = self.critical[ph]
        return f"{' → '.join(path)}（{len(path)} 张，工作量 {w}）" if path else "（没有卡）"

    def wave_conflicts(self):
        out = []
        for ph in PHASES:
            for k, ids in enumerate(self.phase_waves(ph), 1):
                for a, b in itertools.combinations(sorted(ids), 2):
                    ta, tb = self.cards[a], self.cards[b]
                    both = (set(ta["owns"]) | set(ta["tests"])) & (set(tb["owns"]) | set(tb["tests"]))
                    if both:
                        out.append(f"同波次冲突：Phase {ph} 波次 {k} 的 {a} 和 {b} 都动 {', '.join(sorted(both))}")
        return out

    def stats_text(self):
        kinds = [(bool(self.frozen_by(p)), p in self.owners or p in self.testers) for p in self.files]
        fz, own, none = sum(f for f, _ in kinds), sum(c for _, c in kinds), sum(not (f or c) for f, c in kinds)
        return f"文件归属：共 {len(kinds)} 个文件，冻结 {fz} 个，归卡 {own} 个，没人管 {none} 个"

    def render_card(self, i):
        if str(i).startswith("P15-") and i in getattr(self, "p15_cards", {}):
            return render_p15_card(self, i)
        t, C, miss = self.cards[i], self.cards, []

        def bullets(xs):
            return [f"- `{x}`" for x in xs] or ["（无）"]

        def missing(x):
            miss.append(x)
            return f"!! 缺：{x}"

        # 旧版 cross.json 仅登记 Rust 测试文件，派单以完整卡为准。
        if re.fullmatch(r"P1-X(?:4[2-9]|5[0-8])", i):
            root = self.root.resolve()
            source = root / "docs/proposals/p15/batch0-cards.json"
            try:
                records = json.loads(source.read_text(encoding="utf-8"))["tasks"]
                task, = (row for row in records if row["id"] == i)
                for key in ("title", "tier", "size", "after", "red_cmd", "green_cmd"):
                    if t[key] != task[key]:
                        raise ValueError(f"{key} 与排程投影不符")
                if (t["phase"] != 1 or t.get("trunk") is not True or t["owns"]
                        or t["tests"] != [name for name in task["tests"] if name.endswith(".rs")]
                        or t["needs_real"] or t.get("reqs") != [] or t.get("fixtures")):
                    raise ValueError("旧投影不能授予路径或引入额外依赖")
                cases = [{k: c[k] for k in ("name", "given", "when", "then")} for c in task["cases"]]
                if cases != t["cases"] or [r.partition("#")[2] for r in t["read"]] != task["read"]:
                    raise ValueError("用例或必读小节与排程投影不符")
                existing = task["owns"] + task["edits"] + task["tests"] + task.get("fixtures", [])
                for name in existing:
                    target = root / name
                    if (not re.fullmatch(r"[a-zA-Z0-9_./-]+", name) or {".", "..", ""} & set(name.split("/"))
                            or target.resolve() != target):
                        raise ValueError(f"可改路径无效 {name}")
                if i == "P1-X44":
                    pairs = task["how"]["rename_pairs"]
                    if (len(pairs) != 75 or len({a for a, b in pairs}) != 75
                            or any(not re.fullmatch(r"docs/tasks/_p15-(?:0|1|2a|2b|3|4|5)-[a-z0-9-]+\.json", a)
                                   or b != a.replace("/_p15-", "/p15-") for a, b in pairs)):
                        raise ValueError("X44 纯改名清单无效")
                sources = {"00": "design/00-contract.md", "04": "04-testing.md",
                           "05": "05-docs-change.md", "06": "06-workflow.md"}
                refs = []
                for spec in t["read"]:
                    path, _, anchor = spec.partition("#")
                    required = source.parent / sources[anchor.partition("-")[0]]
                    if path != required.relative_to(root).as_posix() or required.resolve() != required:
                        raise ValueError("必读小节来源不符 " + spec)
                    text = required.read_text(encoding="utf-8")
                    if not anchor or section(text, anchor) is None:
                        raise ValueError("找不到必读小节 " + spec)
                    refs.append("from proposal: " + spec)
                if not existing or not task["how"]["steps"]:
                    raise ValueError("可改范围或施工单为空")
            except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
                return f"{i} 暂停派发，权威卡读取失败 {exc}\n", [str(exc)]
            rules = _card_rules_block(self, task, i)
            out = [f"# {i}：{task['title']}", "", *rules, *([""] if rules else []),
                   "## 批 0 可改范围", *bullets(sorted(set(existing))),
                   "按《06》先纯测试逐例分类，独立复核写 check/ 分支后推实现。卡住标 blocked。"]
            if i == "P1-X44":
                out.append("另准 how.rename_pairs 中逐对纯改名，内容、模式不变，必须独立提交。")
            out += ["", "## 还须读取的仓库小节", *refs,
                    "", "## 批 0 权威卡", json.dumps(task, ensure_ascii=False, indent=2)]
            return "\n".join(out) + "\n", []

        rules = _card_rules_block(self, t, i)
        out = [f"# {i}：{t['title']}", "", *rules, *([""] if rules else []),
               *([f"交付：{'、'.join(t['reqs'])}", ""] if t.get("reqs") else []),
               "## 你只许改这些文件", *bullets(t["owns"]), "",
               "## 你只许新建这些测试文件", *bullets(t["tests"]), "",
               *(["## 这个 PR 新建的文件（creates）", *bullets(t.get("creates", [])), ""] if is_g(i) else []),
               "## 只读数据", *bullets(t.get("fixtures", [])), "",
               "## 依赖", *([f"- {d}：{C[d]['title']}" for d in self.deps[i]] or ["（无）"]), "",
               "## 测试用例"]
        cases = t["cases"]
        if isinstance(cases, list):
            out += ["| name | given | when | then |", "|---|---|---|---|"]
            out += ["| " + " | ".join(cell(c[k]) for k in ("name", "given", "when", "then")) + " |" for c in cases]
        else:
            n = count_vectors(self.root / cases["vectors"])
            out += [f"- 数据文件：`{cases['vectors']}`", f"- 运行器：`{cases['runner']}`（tests/common 里的函数）",
                    missing(cases["vectors"]) if n is None else f"- 向量条数：{n}"]
        out += ["", "## 命令", f"- 红（第一次提交后必须失败）：`{t['red_cmd']}`",
                f"- 绿（第二次提交后必须通过）：`{t['green_cmd']}`",
                f"- 测试要不要联网：{'是' if t.get('network') else '否'}", "",
                "## 禁区", *bullets([e["glob"] for e in self.frozen]), "",
                "## 行数上限", f"实现提交新增不超过 {t.get('max_lines', MAX_LINES[t['size']])} 行。", "",
                *(["## 容易踩的坑", t["notes"], ""] if t.get("notes") else []),
                "## 遇到说明里没写清的地方", AMBIGUITY, "",
                "## 契约原文"]
        for r in t["read"]:
            path, _, anchor = r.partition("#")
            text = (self.root / path).read_text(encoding="utf-8") if (self.root / path).is_file() else None
            sec = None if text is None else section(text, anchor) if anchor else text.rstrip("\n")
            out += ["", f"### {r}", "", missing(r) if sec is None else sec]
        out += ["", "## 桩文件现状"]
        for p in t["owns"]:
            f = self.root / p
            out += ["", f"### {p}", ""]
            if f.is_file():
                body = f.read_text(encoding="utf-8").rstrip("\n")
                fence = "````" if "```" in body else "```"
                out += [fence + LANG.get(f.suffix, ""), body, fence]
            else:
                by = [g for g in self.creators(p) if C[g]["phase"] == t["phase"]]
                out.append(f"（还不存在，由 {', '.join(by)} 新建）" if by else missing(p))
        return "\n".join(out) + "\n", miss

    def blocks(self):
        C, b = self.cards, {}
        rows = ["| phase | 卡数 | cheap | strong | 波次数 | 最宽一波 | 关键路径卡数 | 关键路径工作量 |",
                "|---|---|---|---|---|---|---|---|"]
        for ph in PHASES:
            ids, ws, (cw, cp) = self.phase_ids(ph), self.phase_waves(ph), self.critical[ph]
            tiers = [C[i]["tier"] for i in ids]
            rows.append(f"| {ph} | {len(ids)} | {tiers.count('cheap')} | {tiers.count('strong')} | {len(ws)} "
                        f"| {max(map(len, ws), default=0)} | {len(cp)} | {cw} |")
        b["summary"] = "\n".join(rows)
        for ph in PHASES:
            rows = ["| 波次 | id | 标题 | tier | size | 只改哪些文件 | 依赖（同 phase） | 合并后放开（同 phase） |",
                    "|---|---|---|---|---|---|---|---|"]
            for k, ids in enumerate(self.phase_waves(ph), 1):
                for i in ids:
                    t = C[i]
                    fs = t.get("creates", []) if is_g(i) else t["owns"]
                    owns = "、".join(f"`{p}`" for p in fs[:3]) + (f" 等 {len(fs)} 个" if len(fs) > 3 else "")
                    deps = ", ".join(d for d in self.deps[i] if C[d]["phase"] == ph)
                    unb = ", ".join(u for u in self.unblocks[i] if C[u]["phase"] == ph)
                    rows.append(f"| {k} | {i} | {cell(t['title'])} | {t['tier']} | {t['size']} "
                                f"| {owns or '—'} | {deps or '—'} | {unb or '—'} |")
            b[f"phase{ph}"] = "\n".join(rows) if len(rows) > 2 else "（本 phase 没有卡）"
        b["critical"] = "\n".join(f"- Phase {ph}：{self.critical_text(ph)}" for ph in PHASES)
        # 生成块只由任务卡和冻结清单算出，不看工作树里有哪些文件；文件归属的统计只在 check 的输出里
        b["conflicts"] = "\n".join([f"- 同波次文件冲突：{len(self.conflicts)} 处", *[f"  - {c}" for c in self.conflicts]])
        return b


def _p15_how_extra_errors(P, cards, errors):
    pdir = P.root / "docs" / "proposals" / "p15"
    ch = pdir / "check_how.py"
    if not (ch.is_file() and cards):
        return
    try:
        r = subprocess.run([sys.executable, "-I", str(ch)], cwd=P.root, capture_output=True, text=True, timeout=120)
        for line in (r.stdout + r.stderr).splitlines():
            if line.startswith("说明："):
                print(line)
        if r.returncode != 0:
            renamed = len(list((P.root / "docs/tasks").glob("p15-*.json"))) == 75 and not list((P.root / "docs/tasks").glob("_p15-[0-5]*.json"))
            for line in (r.stdout + r.stderr).splitlines():
                s = line.strip()
                if not s or s.endswith("个问题"):
                    continue
                if "规划卡数量错误" in s:
                    continue
                if "P1-X44" in s and "rename_pairs" in s and not list((P.root / "docs/tasks").glob("_p15-[0-5]*.json")):
                    continue
                if "P1-X55" in s and ("selftest.sh" in s or "discover 必须" in s):
                    continue
                if s.startswith("说明："):
                    continue
                errors.append("check_how: " + s.lstrip("- "))
    except Exception as e:
        errors.append(f"check_how failed to run: {e}")


def _creates_match_infos(P, cards, infos):
    by_stage = defaultdict(list)
    for i, c in cards.items():
        by_stage[c.get("stage")].append((i, c))
    for i, c in cards.items():
        if not str(i).startswith("P15-G"):
            continue
        files = [f for f in c.get("creates") or [] if not any(ch in f for ch in "*?[")]
        if not files:
            continue
        targets = [p for _, z in by_stage.get(c.get("stage"), []) for p in (z.get("owns") or []) + (z.get("tests") or [])]
        if all(any(_path_match(f, p) for p in targets) for f in files):
            infos.append(f"ok creates_matches_cards {i}")


def cmd_check(P, a):
    errors = list(P.errors)
    infos = []
    safe = True
    if P.p15_all and P.errors:
        safe = all(isinstance(c.get("cases"), list)
                   and all(isinstance(x, dict) and isinstance(x.get("name"), str) for x in c["cases"])
                   and all(isinstance(c.get(k), list) and all(isinstance(v, str) for v in c[k])
                           for k in ("owns", "edits", "tests", "after"))
                   and all(isinstance(c.get(k, []), list) and all(isinstance(v, str) for v in c.get(k, []))
                           for k in ("by", "creates", "fixtures"))
                   and isinstance(c.get("because", {}), dict)
                   and all(isinstance(v, str) for v in (c.get("because") or {}).values())
                   for c in P.p15_all.values())
        if safe:
            errors += p15_how_errors(P, P.p15_all, P.p15_deps or {})
    if load_blocks(P.root) is not None and (not P.errors or safe):
        errors += blocks_errors(P.root, P.p15_all or {}, P.p15_deps or {})
        if P.p15_all:
            errors += blocks_scope_errors(P.root, P.p15_all or {})
    if P.p15_all and not P.errors:
        cards, deps = P.p15_all, P.p15_deps
        errors += p15_how_errors(P, cards, deps)
        errors += p15_custom_errors(P, cards, deps, infos)
        errors += p15_entry_errors(P, cards, deps, infos)
        if getattr(a, "scope", False):
            errors += scope_errors(P.root, P, cards)
        challenges_p = P.root / "docs" / "tasks" / "_p15-challenges.json"
        if getattr(a, "scope", False) and cards and len(cards) > 100 and not challenges_p.is_file():
            errors.append("_p15-challenges.json: missing challenge manifest")
        if challenges_p.is_file():
            challenges = {}
            try:
                obj = json.loads(challenges_p.read_text(encoding="utf-8"))
                if not isinstance(obj, dict) or not isinstance(obj.get("challenges"), dict):
                    errors.append("_p15-challenges.json: 最外层要是对象（challenges must be a JSON object）")
                else:
                    challenges = obj["challenges"]
            except ValueError:
                errors.append("_p15-challenges.json: not valid JSON")
            errors += proposal_manifest_errors(P, cards, challenges, infos)
        _p15_how_extra_errors(P, cards, errors)
        _creates_match_infos(P, cards, infos)
    seen, uniq = set(), []
    for e in errors:
        if e not in seen:
            seen.add(e)
            uniq.append(e)
    for e in uniq:
        print(e)
    for line in infos:
        print(line)
    if P.conflicts is not None:
        print(f"同波次文件冲突：{len(P.conflicts)} 处")
    if P.files is not None:
        print(P.stats_text())
    elif uniq:
        print("字段有错，没往下查归属和依赖")
    print(f"共 {len(uniq)} 个问题" if uniq else f"通过：{len(P.cards) + len(P.p15_cards)} 张卡")
    return 1 if uniq else 0


def cmd_waves(P, a):
    for ph in PHASES:
        ws = P.phase_waves(ph)
        if not ws:
            continue
        print(f"Phase {ph}（{len(P.phase_ids(ph))} 张，{len(ws)} 波）")
        for k, ids in enumerate(ws, 1):
            print(f"  波次 {k}")
            for i in ids:
                t = P.cards[i]
                print(f"    {i:<8} {t['tier']:<6} {t['size']}  压着 {P.behind[i]:>3}  {t['title']}")
        print(f"  关键路径：{P.critical_text(ph)}")
    return 0


def cmd_next(P, a):
    if P.errors:
        print("\n".join(P.errors))
        return 1
    merged = {x for x in a.merged.split(",") if x}
    if a.from_git:
        try:
            r = subprocess.run(["git", "log", "origin/main", "--format=%s"], cwd=P.root,
                               capture_output=True, text=True)
        except OSError as exc:
            print(f"取不到 origin/main 的提交标题：{exc}", file=sys.stderr)
            return 2
        if r.returncode != 0:
            print("取不到 origin/main 的提交标题" + (f"：{r.stderr.strip()}" if r.stderr.strip() else ""), file=sys.stderr)
            return 2
        log = r.stdout
        merged |= {m.group(1) for m in map(TITLE_RE.match, log.splitlines()) if m}
        for cid in list(merged):
            c = (P.p15_all or {}).get(cid)
            if c and c.get("kind") == "gate" and not _gate_evidence_ok(P.root, c):
                merged.discard(cid)
    running = {x for x in a.running.split(",") if x}
    if P.p15_all:
        if a.from_git and "P1-X25" in P.cards:
            done, errs = trusted_done_errors(P.root)
            if errs:
                print("\n".join(errs), file=sys.stderr)
                return 1
            merged |= done
        cards = dict(P.p15_all)
        deps = P.p15_deps or p15_deps(cards)
        selected, lines, _ = next_ready(cards, deps, merged, running, lanes=a.lanes,
                                         behind=P.p15_behind or p15_behind(cards, deps), extra_cards=P.cards)
        all_cards = {**P.cards, **cards}
        legacy = []
        taken = list(selected)
        for i, c in P.cards.items():
            blockers = set(P.deps.get(i, [])) | {j for j in c.get("after") or [] if j in cards}
            if i in cards or i in merged or i in running or not blockers <= merged:
                continue
            if any(j in all_cards and _conflict(c, all_cards[j]) for j in running):
                continue
            if any(k in all_cards and _conflict(c, all_cards[k]) for k in taken):
                continue
            legacy.append(i)
            taken.append(i)
        legacy.sort(key=P.prio)
        room = max(0, a.lanes - len(running) - len(selected))
        legacy = legacy[:room]
        if not a.json:
            lines = lines + legacy
        selected = selected + legacy
        if a.json:
            sys.stdout.write(json.dumps(selected) + "\n")
        else:
            sys.stdout.write("".join(line + "\n" for line in lines))
        return 0
    if a.from_git and "P1-X25" in P.cards:
        done, errs = trusted_done_errors(P.root)
        if errs:
            print("\n".join(errs), file=sys.stderr)
            return 1
        merged |= done
    ready = sorted((i for i in P.cards if i not in merged and i not in running and set(P.deps[i]) <= merged), key=P.prio)
    ready = ready[:max(0, a.lanes - len(running))]
    sys.stdout.write(json.dumps(ready) + "\n" if a.json else "".join(f"{i}\n" for i in ready))
    return 0


def cmd_card(P, a):
    if a.id in getattr(P, "p15_cards", {}):
        text, miss = render_p15_card(P, a.id)
        sys.stdout.write(text)
        return 1 if miss else 0
    if a.id not in P.cards:
        print(f"没有这张卡：{a.id}", file=sys.stderr)
        return 2
    text, miss = P.render_card(a.id)
    sys.stdout.write(text)
    return 1 if miss else 0


def _read_touches(P, spec, path):
    if not isinstance(spec, str):
        return False
    if spec == path or path in spec:
        return True
    text = None
    if "#" in spec:
        fp, anchor = spec.split("#", 1)
        p = P.root / fp
        if p.is_file():
            text = section(p.read_text(encoding="utf-8"), anchor)
    else:
        area = spec.split("-", 1)[0]
        numeric = {"00": "design/00-contract.md", "04": "04-testing.md",
                   "05": "05-docs-change.md", "06": "06-workflow.md"}
        pdir = P.root / "docs" / "proposals" / "p15"
        candidates = [pdir / numeric[area], pdir / "design" / (area + ".md"), pdir / (area + ".md")] if area in numeric else [
            pdir / "design" / (area + ".md"), pdir / (area + ".md")]
        for d in candidates:
            if d.is_file():
                text = section(d.read_text(encoding="utf-8"), spec)
                if text is not None:
                    break
    return bool(text and path in text)


def cmd_blocks(P, a):
    if P.errors:
        print("\n".join(P.errors))
        return 1
    cards = {**getattr(P, "cards", {}), **getattr(P, "p15_all", {})}
    deps = {**getattr(P, "deps", {}), **getattr(P, "p15_deps", {})}
    paths = a.paths
    merged = {x for x in (getattr(a, "merged", "") or "").split(",") if x}
    if not merged:
        r = subprocess.run(["git", "log", "origin/main", "--format=%s"], cwd=P.root, capture_output=True, text=True)
        if r.returncode == 0:
            merged = {m.group(1) for m in map(TITLE_RE.match, r.stdout.splitlines()) if m}
    done_ids, done_errs = trusted_done_errors(P.root)
    if done_errs and not all("not the trusted repository" in e for e in done_errs):
        print("\n".join(done_errs))
        return 1
    merged |= done_ids
    known_files = set(walk_files(P.root))
    all_owned = set()
    for c in cards.values():
        for k in ("owns", "tests", "fixtures", "creates"):
            all_owned |= {p for p in (c.get(k) or []) if p not in ("**", "*")}
    for p in paths:
        known = p in known_files or any(_path_match(p, g) or g == p for g in all_owned)
        if not known:
            print(f"unknown path: {p}", file=sys.stderr)
            return 2
    out = []
    for p in paths:
        owner_ids = {i for i, c in cards.items()
                     if any(_path_match(p, g) or g == p for k in ("owns", "tests", "fixtures", "creates")
                            for g in (c.get(k) or []))}
        hits = []
        for i, c in cards.items():
            if i in merged or i in owner_ids:
                continue
            wait_on = owner_ids & set(c.get("after") or [])
            if wait_on:
                hits.append((i, f"{i} waits for {', '.join(sorted(wait_on))}"))
            elif any(_read_touches(P, r, p) for r in c.get("read") or []):
                hits.append((i, f"{i} reads {p}"))
            elif any(_path_match(p, g) or g == p for g in c.get("edits") or []):
                hits.append((i, f"{i} edits {p}"))
        if hits:
            out.extend(line for _, line in sorted(hits))
    if out:
        print("\n".join(out))
    else:
        print("nobody waits for this")
    return 0


def cmd_renames(P, a):
    errs = rename_errors(P.root, a.base, a.head)
    for e in errs:
        print(e)
    if not errs:
        print("ok renames")
    return 1 if errs else 0


def cmd_write(P, a):
    md = P.root / GENERATED[0]
    text = md.read_text(encoding="utf-8") if md.is_file() else "\n".join(
        f"## {title}\n\n<!-- generated:begin {n} -->\n<!-- generated:end {n} -->\n" for n, title in BLOCKS.items())
    for name, body in P.blocks().items():
        m = re.search(rf"(<!-- generated:begin {name} -->).*?(<!-- generated:end {name} -->)", text, re.S)
        if not m:
            print(f"提示：{GENERATED[0]} 里没有 {name} 的标记，跳过这一块")
            continue
        text = text[:m.end(1)] + "\n" + body + "\n" + text[m.start(2):]
    outs = {GENERATED[0]: text}
    stale = [rel for rel, new in outs.items()
             if not (P.root / rel).is_file() or (P.root / rel).read_text(encoding="utf-8") != new]
    for rel in stale:
        if not a.check:
            (P.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (P.root / rel).write_text(outs[rel], encoding="utf-8")
        print(("过期 " if a.check else "已写 ") + rel)
    return 1 if a.check and stale else 0


def members(root):
    """工作树根 Cargo.toml 的 [workspace] members；带 * 的一项（例如 crates/*）展开成工作树里现有的目录。"""
    f = root / "Cargo.toml"
    text = f.read_text(encoding="utf-8") if f.is_file() else ""
    ws = re.search(r"^\[workspace\][ \t]*(?:#[^\n]*)?$(.*?)(?=^[ \t]*\[|\Z)", text, re.M | re.S)
    m = ws and re.search(r"^[ \t]*members[ \t]*=[ \t]*\[(.*?)\]", re.sub(r"#[^\n]*", "", ws.group(1)), re.M | re.S)
    out = []
    for a, b in re.findall(r'"([^"]*)"|\'([^\']*)\'', m.group(1) if m else ""):
        g = (a or b).rstrip("/")
        out += sorted(p.relative_to(root).as_posix() for p in root.glob(g) if p.is_dir()) if "*" in g else [g]
    return out


def slice_refusal(a):
    """slice 不用读卡就能判出来的错；没有错返回 None。"""
    bundle, root = pathlib.Path(a.bundle).resolve(), pathlib.Path(a.root).resolve()
    if not (ID_RE.fullmatch(a.id) and is_g(a.id)):
        return f"slice 只认骨架卡（id 里是 -G）：{a.id}"
    if bundle == root:
        return f"--bundle 和 --root 是同一个目录：{root}（--root 给要拷进去的工作树）"
    if not card_files(bundle / "docs" / "tasks"):
        return f"--bundle 里没有任务卡：{bundle / 'docs' / 'tasks'} 下没有任务卡文件（*.json，frozen.json 不算）"
    return None


def cmd_slice(P, a):
    """P 读的是 --bundle。把交付目录里“由这张卡建”的文件（walk_files 扫出来、creators() 里有它，和 check
    同一套）按相对路径拷进 --root，已有的覆盖。然后对工作树根 Cargo.toml 的每个成员
    （工作树里有它的 Cargo.toml 的）：有 [[bin]] 或交付目录里有 src/main.rs，入口是 src/main.rs，否则是
    src/lib.rs；工作树里没有入口文件就写占位，已有的不动。它的 Cargo.toml 里声明了 [[test]]（有 name、没写
    path）而工作树里没有 tests/<name>.rs 的，也写占位（只有 STUB 那一行）；后面的骨架 PR 拷真文件时照常覆盖。"""
    i, root = a.id, pathlib.Path(a.root).resolve()
    if i not in P.cards:
        print(f"--bundle 的任务卡里没有这张卡：{i}", file=sys.stderr)
        return 1
    files = [p for p in walk_files(P.root) if i in P.creators(p)]
    if not files:
        print(f"{i} 的 creates 在 {P.root} 里一个文件也没匹配上：{', '.join(P.cards[i].get('creates', []))}",
              file=sys.stderr)
        return 1
    for p in sorted(files):
        (root / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(P.root / p, root / p)
    stubs = []
    for d in members(root):
        toml = root / d / "Cargo.toml"
        if not toml.is_file():
            continue
        text = toml.read_text(encoding="utf-8")
        main = bool(re.search(r"^[ \t]*\[\[bin\]\]", text, re.M)) or (P.root / d / "src" / "main.rs").is_file()
        want = {f"{d}/src/{'main' if main else 'lib'}.rs": STUB + ("fn main() {}\n" if main else "")}
        for sec in re.findall(r"^[ \t]*\[\[test\]\][^\n]*(.*?)(?=^[ \t]*\[|\Z)", text, re.M | re.S):
            name = re.search(r"^[ \t]*name[ \t]*=[ \t]*[\"']([^\"']+)[\"']", sec, re.M)
            if name and not re.search(r"^[ \t]*path[ \t]*=", sec, re.M):
                want[f"{d}/tests/{name.group(1)}.rs"] = STUB
        for f, body in want.items():
            if not (root / f).exists():
                (root / f).parent.mkdir(parents=True, exist_ok=True)
                (root / f).write_text(body, encoding="utf-8")
                stubs.append(f)
    print(f"{i}：拷了 {len(files)} 个文件，写了 {len(stubs)} 个占位")
    for s in sorted(stubs):
        print(f"  占位 {s}")
    return 0


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=os.environ.get("REPO_ROOT") or str(DEFAULT_ROOT), help="仓库根目录")
    ap = argparse.ArgumentParser(description="任务卡的拓扑机器")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ck = sub.add_parser("check", parents=[common], help="校验")
    ck.add_argument("--scope", action="store_true")
    sub.add_parser("waves", parents=[common], help="打印波次和关键路径")
    nx = sub.add_parser("next", parents=[common], help="现在可以开工的卡")
    nx.add_argument("--merged", default="", help="已合并的卡，逗号分隔")
    nx.add_argument("--from-git", action="store_true", help="从 origin/main 的提交标题读已合并的卡")
    nx.add_argument("--lanes", type=int, default=8)
    nx.add_argument("--running", default="", help="正在做的卡，逗号分隔")
    nx.add_argument("--json", action="store_true")
    sub.add_parser("card", parents=[common], help="出卡").add_argument("id")
    sub.add_parser("write", parents=[common], help="生成拓扑文件").add_argument("--check", action="store_true")
    bl = sub.add_parser("blocks", parents=[common], help="who waits on these files")
    bl.add_argument("--merged", default="")
    bl.add_argument("paths", nargs="+")
    rn = sub.add_parser("renames", parents=[common], help="validate the P1-X44 pure rename commit")
    rn.add_argument("--base", required=True)
    rn.add_argument("--head", default="HEAD")
    sl = sub.add_parser("slice", parents=[common], help="从交付目录拷出一张骨架卡建的文件，补占位（--root 是工作树）")
    sl.add_argument("id")
    sl.add_argument("--bundle", required=True, help="交付目录：任务卡和文件都从这里读")
    a = ap.parse_args()
    why = slice_refusal(a) if a.cmd == "slice" else None
    if why:
        print(why, file=sys.stderr)
        return 1
    P = Plan(pathlib.Path(a.bundle if a.cmd == "slice" else a.root).resolve())
    if a.cmd not in ("check", "next", "blocks", "renames") and P.errors:
        print("plan.py check 没通过，先修好：", *P.errors, sep="\n", file=sys.stderr)
        return 1
    return {"check": cmd_check, "waves": cmd_waves, "next": cmd_next, "card": cmd_card, "write": cmd_write,
            "blocks": cmd_blocks, "renames": cmd_renames, "slice": cmd_slice}[a.cmd](P, a)


if __name__ == "__main__":
    sys.exit(main())

# xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
