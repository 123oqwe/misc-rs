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
import graphlib
import itertools
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from collections import defaultdict

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent.parent
ID_PAT = r"P[0-3]-[KRSCXG][0-9]{2}[a-z]?"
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
HEAD_RE = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
ANCHOR_RE = re.compile(r"^(.*?)\s*\{#([^}]+)\}$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
STUB = "//! 占位：真内容由后面的骨架 PR 换上。\n"
SKIP = {".git", "target", "__pycache__"}  # 扫文件时不看的名字，目录和文件都算（工作树里的 .git 是个文件）


def is_g(i):
    return i[3] == "G"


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
    """任务卡文件：docs/tasks/*.json，跳过 frozen.json 和 _ 开头的文件。"""
    return [f for f in sorted(tdir.glob("*.json")) if f.name != "frozen.json" and not f.name.startswith("_")]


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


def check_fields(cards, errors):
    seen = set()
    for where, t in cards:
        i = t.get("id")
        name = i if isinstance(i, str) else where
        for k, (ty, req) in FIELDS.items():
            if k not in t:
                if req:
                    errors.append(f"{name}: 缺字段 {k}")
            elif not type_ok(t[k], ty):
                errors.append(f"{name}: 字段 {k} 类型不对")
            elif k in CHOICES and t[k] not in CHOICES[k]:
                errors.append(f"{name}: 字段 {k} 取值不合法：{t[k]}")
        if isinstance(i, str):
            if not ID_RE.fullmatch(i):
                errors.append(f"{name}: id 格式不对")
            elif type_ok(t.get("phase"), int) and t["phase"] != int(i[1]):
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
        cards, self.frozen = load(root, self.errors)
        check_fields(cards, self.errors)
        if self.errors:
            return
        self.cards = {t["id"]: t for _, t in sorted(cards, key=lambda c: c[1]["id"])}
        self.globs = [(glob_re(e["glob"]), e["by"]) for e in self.frozen]
        self.creates = [(glob_re(g), i) for i, t in self.cards.items() for g in t.get("creates", [])]
        self.check_files()
        self.deps = {i: self.depends_on(t) for i, t in self.cards.items()}
        for ph in (2, 3):
            if self.phase_ids(ph) and not any(is_g(i) for i in self.phase_ids(ph)):
                self.errors.append(f"Phase {ph} 有卡，但没有骨架卡（G）")
        for i, ds in self.deps.items():
            later = [d for d in ds if self.cards[d]["phase"] > self.cards[i]["phase"]]
            if later:
                self.errors.append(f"{i}: 依赖了更晚 phase 的卡：{', '.join(later)}（after 或 needs_real 推出来的）")
        try:
            order = list(graphlib.TopologicalSorter(self.deps).static_order())
        except graphlib.CycleError as e:
            self.errors.append("依赖成环（左边依赖右边）：" + " → ".join(reversed(e.args[1])))
            return
        self.compute(order)
        self.conflicts = self.wave_conflicts()
        self.errors += self.conflicts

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
        for i, t in C.items():
            for p in t["owns"]:
                self.owners[p].append(i)
            for p in t["tests"]:
                self.testers[p].append(i)
            for a in t.get("after", []):
                if a not in C:
                    err(f"{i}: after 里的 {a} 不是已知的卡")
        for p, ids in sorted(self.owners.items()):
            if len(ids) > 1:
                err(f"重复归属：{p} 同时被 {', '.join(ids)} owns")
            phases = {C[g]["phase"] for g in self.creators(p)}
            bad = [] if (self.root / p).is_file() else [i for i in ids if C[i]["phase"] not in phases]
            if bad:
                err(f"owns 里的文件不存在，也不在同 phase 骨架卡的 creates 里：{p}（{', '.join(bad)}）")
        for p, ids in sorted(self.testers.items()):
            if len(ids) > 1:
                err(f"tests 重名：{p} 出现在 {', '.join(ids)}")
        self.files = repo_files(self.root)
        for p in sorted(self.files | self.owners.keys() | self.testers.keys()):
            kinds = [k for k, hit in (("owns", p in self.owners), ("tests", p in self.testers),
                                      ("冻结", self.frozen_by(p))) if hit]
            if not kinds:
                err(f"没人管：{p}")
            elif len(kinds) > 1:
                err(f"归属不唯一：{p} 同时是 {'、'.join(kinds)}")
        for p in sorted(self.files - self.testers.keys()):
            by = self.creators(p)
            if not by:
                err(f"不知道哪个 PR 建的：{p}（没有骨架卡的 creates 匹配它）")
            elif len(by) > 1:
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
            out = [f"# {i}：{task['title']}", "", "## 批 0 可改范围", *bullets(sorted(set(existing))),
                   "按卡分红测和实现。分支根目录另交本次派单的 RESULT.json，不进 main。",
                   "只有复核可另交第 11.4 节列出的 check/ 产物。遇到冲突交 blocked，不碰 PR。"]
            if i == "P1-X44":
                out.append("另准 how.rename_pairs 中逐对纯改名，内容、模式不变，必须独立提交。")
            out += ["", "## 还须读取的仓库小节", *refs,
                    "", "## 批 0 权威卡", json.dumps(task, ensure_ascii=False, indent=2)]
            return "\n".join(out) + "\n", []

        out = [f"# {i}：{t['title']}", "", *([f"交付：{'、'.join(t['reqs'])}", ""] if t.get("reqs") else []),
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


def cmd_check(P, a):
    for e in P.errors:
        print(e)
    if P.conflicts is not None:
        print(f"同波次文件冲突：{len(P.conflicts)} 处")
    if P.files is not None:
        print(P.stats_text())
    elif P.errors:
        print("字段有错，没往下查归属和依赖")
    print(f"共 {len(P.errors)} 个问题" if P.errors else f"通过：{len(P.cards)} 张卡")
    return 1 if P.errors else 0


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
    merged = {x for x in a.merged.split(",") if x}
    if a.from_git:
        try:
            log = subprocess.run(["git", "log", "origin/main", "--format=%s"], cwd=P.root,
                                 capture_output=True, text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError) as e:
            print(f"取不到 origin/main 的提交标题：{getattr(e, 'stderr', '') or e}".rstrip(), file=sys.stderr)
            return 2
        merged |= {m.group(1) for m in map(TITLE_RE.match, log.splitlines()) if m}
    running = {x for x in a.running.split(",") if x}
    ready = sorted((i for i in P.cards if i not in merged and i not in running and set(P.deps[i]) <= merged), key=P.prio)
    ready = ready[:max(0, a.lanes - len(running))]
    sys.stdout.write(json.dumps(ready) + "\n" if a.json else "".join(f"{i}\n" for i in ready))
    return 0


def cmd_card(P, a):
    if a.id not in P.cards:
        print(f"没有这张卡：{a.id}", file=sys.stderr)
        return 2
    text, miss = P.render_card(a.id)
    sys.stdout.write(text)
    return 1 if miss else 0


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
    sub.add_parser("check", parents=[common], help="校验")
    sub.add_parser("waves", parents=[common], help="打印波次和关键路径")
    nx = sub.add_parser("next", parents=[common], help="现在可以开工的卡")
    nx.add_argument("--merged", default="", help="已合并的卡，逗号分隔")
    nx.add_argument("--from-git", action="store_true", help="从 origin/main 的提交标题读已合并的卡")
    nx.add_argument("--lanes", type=int, default=8)
    nx.add_argument("--running", default="", help="正在做的卡，逗号分隔")
    nx.add_argument("--json", action="store_true")
    sub.add_parser("card", parents=[common], help="出卡").add_argument("id")
    sub.add_parser("write", parents=[common], help="生成拓扑文件").add_argument("--check", action="store_true")
    sl = sub.add_parser("slice", parents=[common], help="从交付目录拷出一张骨架卡建的文件，补占位（--root 是工作树）")
    sl.add_argument("id")
    sl.add_argument("--bundle", required=True, help="交付目录：任务卡和文件都从这里读")
    a = ap.parse_args()
    why = slice_refusal(a) if a.cmd == "slice" else None
    if why:
        print(why, file=sys.stderr)
        return 1
    P = Plan(pathlib.Path(a.bundle if a.cmd == "slice" else a.root).resolve())
    if a.cmd != "check" and P.errors:
        print("plan.py check 没通过，先修好：", *P.errors, sep="\n", file=sys.stderr)
        return 1
    return {"check": cmd_check, "waves": cmd_waves, "next": cmd_next, "card": cmd_card, "write": cmd_write,
            "slice": cmd_slice}[a.cmd](P, a)


if __name__ == "__main__":
    sys.exit(main())
