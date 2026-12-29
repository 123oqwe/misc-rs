#!/usr/bin/env python3
"""CI 用：检查一张任务卡的分支先红后绿、交过的测试只许增加。退出码：0 通过，1 违反规则，2 用法错或 git 出错。"""
import argparse
import ast
import difflib
import fnmatch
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
OLD_TEST_RE = CP["OLD_TEST_RE"]
find_card = CP["find_card"]
cards_at = CP["cards_at"]
gout = CP["gout"]
gbytes = CP["gbytes"]
growth_issues = CP["growth_issues"]
replaces_for = CP["replaces_for"]
check_labels = CP["check_labels"]
fn_blocks = CP["_fn_blocks"]
subseq = CP["_subseq"]
def exempt(tid, t):
    if tid.startswith("P15-"):
        return None
    if t.get("trunk") is True:
        return "主干卡"
    return {"G": "骨架卡", "X": "集成卡"}.get(tid.split("-", 1)[1][0])
def test_like(p):
    return bool(TEST_RE.match(p))
def p15_paths(card):
    allowed = {p for p in card.get("tests") or [] if isinstance(p, str)}
    for c in card.get("cases") or []:
        w = c.get("where") if isinstance(c, dict) else None
        if isinstance(w, str) and w.startswith("test:"):
            allowed.add(w[5:].split("::")[0])
    for p in list(card.get("creates") or []) + list(card.get("edits") or []) + list(card.get("owns") or []):
        if isinstance(p, str) and test_like(p):
            allowed.add(p)
    fixtures = [f for f in card.get("fixtures") or [] if isinstance(f, str)]
    return allowed, fixtures
def is_fixture(p, fixtures):
    return any(p == f or p.startswith(f.rstrip("/") + "/") or
               (any(ch in f for ch in "*?[") and fnmatch.fnmatchcase(p, f)) for f in fixtures)
def first_ok(p, allowed, fixtures):
    return p in allowed or is_fixture(p, fixtures)
def check_proof(card, proof):
    if not isinstance(proof, dict) or not isinstance(proof.get("cases"), dict):
        return ["proof is not a JSON object with cases"]
    errs, kind = [], card.get("kind")
    skeleton = str(card.get("id", "")).startswith("P15-G") or card.get("id") is None
    cases = [c for c in card.get("cases") or [] if isinstance(c, dict)]
    entries = proof["cases"]
    bad_idx = set((card.get("contract") or {}).get("bad_samples") or [])
    bad_names = {cases[i - 1].get("name") for i in bad_idx if isinstance(i, int) and 1 <= i <= len(cases)}
    red_text = str((card.get("how") or {}).get("red", ""))
    case_names = {c.get("name") for c in cases}
    required = {m for m in re.findall(r"`([a-z][a-z0-9_]*)`", red_text.split("先看它红的是", 1)[1])
                if m in case_names} if "先看它红的是" in red_text else set()
    strict_skel = "骨架卡不要求先红" not in red_text
    skel_red = False
    for c in cases:
        name, e = c.get("name"), entries.get(c.get("name"))
        if kind == "docs" or (kind == "gate" and name not in bad_names) or \
                (isinstance(c.get("where"), str) and c["where"].startswith("batch:")):
            continue
        if skeleton and kind != "gate" and not c.get("run") and c.get("expect") != "pass":
            if not isinstance(e, dict):
                errs.append(f"{name}: no first-round result")
                continue
            red = e.get("status") == "failed" and bool(e.get("assertion"))
            if name in required and not red:
                errs.append(f"{name}: named skeleton behaviour must fail on an assertion first")
            elif e.get("status") not in ("passed", "failed"):
                errs.append(f"{name}: skipped or timed out is not proof")
            elif e.get("status") == "failed" and not e.get("assertion"):
                errs.append(f"{name}: compile failure or no assertion failure is not red")
            if red:
                skel_red = True
            continue
        if c.get("expect") == "pass":
            if not isinstance(e, dict) or e.get("status") != "passed":
                errs.append(f"{name}: expect: pass must be green on the first round")
            elif not e.get("red_after_break"):
                errs.append(f"{name}: expect: pass needs an assertion red after a directed break")
        elif c.get("run"):
            if not isinstance(e, dict) or not e.get("run_ok"):
                errs.append(f"{name}: trial run case needs a successful run result")
        elif kind == "tests" and isinstance(e, dict) and e.get("status") == "passed" and e.get("red_after_break"):
            pass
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
    if skeleton and kind != "gate" and (required and any(f"{n}: named skeleton" in e for n in required for e in errs) or
                                        (strict_skel and not required and not skel_red)):
        if not required or strict_skel:
            errs.append("skeleton needs at least one named behaviour red; others passed on the first round")
    return errs

def _py_funcs(src):
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    lines = src.splitlines()
    out = {}
    def text(node):
        start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])]) - 1
        return "\n".join(lines[start:node.end_lineno])
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.setdefault(node.name, []).append(text(node))
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.setdefault(f"{node.name}.{item.name}", []).append(text(item))
    return out


def _py_changed(before, after):
    bf, af = _py_funcs(before), _py_funcs(after)
    if af is None:
        return ["unparseable"]
    if bf is None:
        return ["unparseable"]
    names = sorted(k for k in set(bf) | set(af) if bf.get(k) != af.get(k))
    return names or ["top-level"]


def _py_added_ok(before, after):
    bt = _py_syntax_parts(before)
    at = _py_syntax_parts(after)
    if bt is None or at is None:
        return False, ["unparseable"]
    def bound_names(tree):
        names = set()
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(n.name)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for al in n.names:
                    names.add(al.asname or al.name.split(".")[0])
            elif isinstance(n, (ast.Assign, ast.AnnAssign)):
                for tgt in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                    if isinstance(tgt, ast.Name):
                        names.add(tgt.id)
        return names
    used_global = bound_names(bt)
    class_names = {n.name for n in bt.body if isinstance(n, ast.ClassDef)}
    bad = []
    def scope_names(body):
        return {n.name for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    def extra_ok(node, prev_scope, top):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return node.name.startswith("test_") and node.name not in scope_names(prev_scope)
        if isinstance(node, ast.ClassDef) and top:
            if node.name in class_names:
                return False
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if isinstance(item, ast.Pass):
                    continue
                if isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant) and isinstance(item.value.value, str):
                    continue
                if isinstance(item, ast.Assign) and all(isinstance(t, ast.Name) for t in item.targets):
                    continue
                return False
            return True
        if top and isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.ImportFrom) and node.module == "__future__":
                return True
            for al in node.names:
                name = al.name if isinstance(node, ast.Import) else (al.asname or al.name)
                if name == "*" or al.asname == "load_tests" or name.split(".")[-1] == "load_tests":
                    return False
                if isinstance(node, ast.Import):
                    if al.asname and al.asname in used_global:
                        return False
                    if len(name.split(".")) > 1:
                        continue
                    b = al.asname or name.split(".")[0]
                else:
                    b = al.asname or al.name
                if b in used_global:
                    return False
            return True
        return False
    def match(pn, cn):
        if type(pn) is not type(cn):
            return False
        if isinstance(pn, ast.ClassDef):
            if pn.name != cn.name:
                return False
            b1 = ast.dump(ast.ClassDef(name=pn.name, bases=pn.bases, keywords=pn.keywords, body=[], decorator_list=pn.decorator_list, type_params=[]))
            b2 = ast.dump(ast.ClassDef(name=cn.name, bases=cn.bases, keywords=cn.keywords, body=[], decorator_list=cn.decorator_list, type_params=[]))
            return b1 == b2
        return _node_text(before, pn) == _node_text(after, cn)
    def walk(pb, cb, top):
        j = 0
        prev_scope = pb
        for pn in pb:
            k = next((i for i in range(j, len(cb)) if match(pn, cb[i])), None)
            if k is None:
                bad.append(getattr(pn, "name", "top-level"))
                continue
            for ex in cb[j:k]:
                if not extra_ok(ex, prev_scope, top):
                    bad.append(getattr(ex, "name", "top-level"))
            if isinstance(pn, ast.ClassDef):
                walk(pn.body, cb[k].body, False)
            j = k + 1
        for ex in cb[j:]:
            if not extra_ok(ex, prev_scope, top):
                bad.append(getattr(ex, "name", "top-level"))
    walk(bt.body, at.body, True)
    return not bad, bad



def _py_submitted_intact(submitted, cur_src):
    cur = _py_funcs(cur_src)
    if cur is None:
        return False
    for k, texts in submitted.items():
        if cur.get(k, []) != texts:
            return False
    return True

def _node_text(src, node):
    lines = src.splitlines()
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])]) - 1
    return "\n".join(lines[start:node.end_lineno])


def _py_syntax_parts(src):
    try:
        return ast.parse(src)
    except SyntaxError:
        return None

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
        base, head = a.base, a.head
        p15 = tid.startswith("P15-")
        mb = gout(root, "merge-base", base, head).strip()
        rev_base = mb
        commits = gout(root, "rev-list", "--reverse", f"{rev_base}..{head}", "--not", base).split()
        def files_of(c):
            ps = gout(root, "rev-list", "--parents", "-n1", c).split()
            if len(ps) > 2:
                a = set(gout(root, "diff", "--name-only", "--no-renames", ps[1], c).splitlines())
                b = set(gout(root, "diff", "--name-only", "--no-renames", ps[2], c).splitlines())
                return sorted(a & b)
            return gout(root, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r",
                        "--no-renames", c).splitlines()
        changes = [files_of(c) for c in commits]
        bad = []
        base_card = cards_at(root, mb).get(tid)
        card = find_card(root, tid)
        if card is None:
            print(f"没有这张卡：{tid}", file=sys.stderr)
            return 1
        if not p15 and base_card is not None and card == base_card:
            reason = exempt(tid, base_card)
            if reason:
                print(f"{tid}: {reason}，不查两次提交")
                return 0
        if base_card is None:
            labels_early = check_labels(root, head)[1]
            fix_ok = (card.get("kind") == "fix"
                      and "fix-main" in labels_early
                      and any(p.startswith("docs/tasks/") for files in changes for p in files))
            if not fix_ok:
                bad.append(f"基线上找不到这张卡：{tid}")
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
                    elif n > 1 and OLD_TEST_RE.fullmatch(p):
                        bad.append(f"第 {n} 个提交 {c[:10]}: 不许再动测试文件，却改了 {p}")
            for b in bad:
                print(f"{tid}: {b}")
            print(f"{tid}: {len(commits)} 个提交，问题 {len(bad)} 处")
            return 1 if bad else 0
        allowed, fixtures = p15_paths(card)
        raw_tests = {p for p in card.get("tests") or [] if isinstance(p, str)}
        for c in card.get("cases") or []:
            w = c.get("where") if isinstance(c, dict) else None
            if isinstance(w, str) and w.startswith("test:"):
                raw_tests.add(w[5:].split("::")[0])
        base_files = set(gout(root, "ls-tree", "-r", "--name-only", mb).splitlines())
        labels = check_labels(root, head)[1]
        if not commits:
            bad.append("没有提交")
        kind = card.get("kind")
        gate_changed = {p for files in changes for p in files}
        net_changed = set(gout(root, "diff", "--name-only", "--no-renames", f"{mb}...{head}").splitlines())
        owned_gates = [p for p in (card.get("owns") or [])
                       if isinstance(p, str) and p.startswith("docs/gates/")]
        named_gates = [p for k in ("owns", "edits", "creates") for p in (card.get(k) or [])
                       if isinstance(p, str) and p.startswith("docs/gates/")]
        candidates = (owned_gates or named_gates or
                      [p for p in gate_changed if p.startswith("docs/gates/")])
        gate_conclusion = any(
            p in net_changed and p in gate_changed and
            bool(gout(root, "ls-tree", "-r", "--name-only", head, "--", p))
            for p in candidates)
        if kind == "gate" and not gate_conclusion:
            bad.append("门卡没有改 docs/gates/ 下的结论文件")
        gate_only = (kind == "gate" and bool(gate_changed) and gate_conclusion
                     and all(p.startswith(("docs/gates/", "tests/data/", "evals/evidence/"))
                             for p in gate_changed))
        enforce_first = (kind not in ("gate", "docs") and bool(allowed or fixtures)) or \
            (kind == "gate" and not gate_only)
        if commits:
            first = changes[0]
            gate_ev = lambda p: kind == "gate" and p.startswith(("docs/gates/", "tests/data/", "evals/evidence/"))
            first_allowed = lambda p: first_ok(p, allowed, fixtures) or gate_ev(p) or \
                ("fix-main" in labels and p.startswith("docs/tasks/"))
            if enforce_first:
                if not any(first_allowed(p) for p in first) or \
                        (allowed and not any(p in allowed or gate_ev(p) for p in first)):
                    bad.append("第 1 个提交没有改本卡 tests 里的文件（空提交也不行）")
                for p in first:
                    if not first_allowed(p):
                        bad.append(f"第 1 个提交 {commits[0][:10]}: 只许动本卡 tests 里的文件，却改了 {p}")
            single_ok = kind in ("tests", "docs") or gate_only or (kind == "outer" and
                        all(test_like(p) or p in raw_tests or first_ok(p, allowed, fixtures)
                            for files in changes for p in files))
            if not single_ok and len(commits) < 2:
                bad.append(f"只有 {len(commits)} 个提交，至少要两个（先红后绿）")
        def raw(rev, p):
            try:
                return gbytes(root, "show", f"{rev}:{p}")
            except (RuntimeError, ValueError):
                return b""
        def content(rev, p):
            return raw(rev, p).decode("utf-8", "replace")
        first_frozen, first_lines = {}, {}
        submitted_tests, submitted_samples = {}, {}
        if commits:
            for p in changes[0]:
                if not (test_like(p) or p in raw_tests):
                    continue
                ft, bt = content(commits[0], p), content(commits[0] + "^", p)
                fb, bb = fn_blocks(ft.splitlines()), fn_blocks(bt.splitlines()) if bt else {}
                frozen = {}
                for name, segs in fb.items():
                    old = bb.get(name, [])
                    for i, (st, lines, tested) in enumerate(segs):
                        if i >= len(old) or old[i][1] != lines:
                            frozen[(name, i)] = [l.strip() for l in lines]
                if frozen:
                    first_frozen[p] = frozen
                sm = difflib.SequenceMatcher(None, [l.strip() for l in bt.splitlines()],
                                             [l.strip() for l in ft.splitlines()])
                added = []
                for tag, i1, i2, j1, j2 in sm.get_opcodes():
                    if tag in ("insert", "replace"):
                        added.extend(l.strip() for l in ft.splitlines()[j1:j2])
                if added:
                    first_lines[p] = added
        child_tests = {p for p in card.get("tests") or [] if isinstance(p, str)}
        def impl_file(p):
            if test_like(p) or p in child_tests or p in raw_tests or is_fixture(p, fixtures):
                return False
            if kind == "gate" and p.startswith(("docs/gates/", "tests/data/", "evals/evidence/")):
                return False
            if "fix-main" in labels and p.startswith("docs/tasks/"):
                return False
            return True
        impl_indices = [i for i, (c, fl) in enumerate(zip(commits, changes), 1) if any(impl_file(p) for p in fl)]
        first_impl = min(impl_indices) if impl_indices else None
        guard_tests = {p for p in raw_tests if p.endswith((".py", ".sh"))}
        pretest_funcs = {}
        if first_impl and first_impl > 1:
            pre_rev = commits[first_impl - 2]
            for p in guard_tests:
                pre_src = content(pre_rev, p)
                base_src = content(base, p)
                if pre_src and p.endswith(".py"):
                    af, bf = _py_funcs(pre_src), _py_funcs(base_src)
                    if af is not None and bf is not None:
                        pretest_funcs[p] = {k: v for k, v in af.items() if bf.get(k) != v}
        for idx, (c, files) in enumerate(zip(commits, changes), 1):
            prev = c + "^"
            parents = gout(root, "rev-list", "--parents", "-n1", c).split()
            is_merge = len(parents) > 2
            if is_merge:
                merge_files = sorted(set(gout(root, "diff", "--name-only", "--no-renames", parents[1], c).splitlines()) |
                                     set(gout(root, "diff", "--name-only", "--no-renames", parents[2], c).splitlines()))
                for p in merge_files:
                    if p not in guard_tests:
                        continue
                    other = parents[2] if len(parents) > 2 else None
                    if other is None:
                        continue
                    mr = subprocess.run(["git", "merge-tree", "--write-tree", parents[1], other], cwd=root,
                                        capture_output=True, text=True)
                    if mr.returncode != 0:
                        mn = subprocess.run(["git", "merge-tree", "--write-tree", "--name-only", parents[1], other],
                                            cwd=root, capture_output=True, text=True).stdout.splitlines()
                        if len(mn) > 1 and p not in mn[1:]:
                            mr = subprocess.CompletedProcess(mr.args, 0, mr.stdout.splitlines()[0] + "\n", "")
                    if mr.returncode == 0:
                        tree = mr.stdout.splitlines()[0].strip()
                        try:
                            expected = gbytes(root, "show", f"{tree}:{p}").decode("utf-8", "replace")
                        except (RuntimeError, ValueError):
                            expected = ""
                        merged = raw(c, p).decode("utf-8", "replace")
                        if merged != expected:
                            bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the "
                                       f"first implementation commit: {p}")
                    else:
                        mbm = gout(root, "merge-base", parents[1], other).strip()
                        allowed_lines = set(content(parents[1], p).splitlines()) | set(content(other, p).splitlines())
                        merged_lines = content(c, p).splitlines()
                        if any(l not in allowed_lines for l in merged_lines):
                            bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the "
                                       f"first implementation commit: {p}")
                        for side in (parents[1], other):
                            bl = content(mbm, p).splitlines()
                            sl = content(side, p).splitlines()
                            added = []
                            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, bl, sl).get_opcodes():
                                if tag in ("insert", "replace"):
                                    added.extend(sl[j1:j2])
                            if subseq(added, merged_lines) is not None:
                                bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the "
                                           f"first implementation commit: {p}")
                continue
            if first_impl is not None and idx >= first_impl:
                for p in files:
                    if p not in guard_tests:
                        continue
                    if p in base_files and "test-change-ok" in labels:
                        continue
                    scaffold = p in base_files and p in {
                        q for k in ("edits", "owns") for q in card.get(k) or [] if isinstance(q, str)}
                    if scaffold:
                        old_lines = content(prev, p).splitlines()
                        new_lines = content(c, p).splitlines()
                        new_test = False
                        if p.endswith(".py"):
                            pf, cf = _py_funcs(content(prev, p)), _py_funcs(content(c, p))
                            if pf is not None and cf is not None:
                                new_test = any(k.split(".")[-1].startswith("test_") and cf.get(k) != pf.get(k)
                                               for k in cf)
                        if new_test or (not _py_submitted_intact(pretest_funcs.get(p, {}), content(c, p)) if p.endswith(".py") else False):
                            bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the "
                                       f"first implementation commit: {p}")
                        elif subseq(old_lines, new_lines) is not None:
                            detail = _py_changed(content(prev, p), content(c, p)) if p.endswith(".py") else [p]
                            bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the "
                                       f"first implementation commit: {p} " + " ".join(detail))
                        continue
                    test_only = all(test_like(q) or q in raw_tests or is_fixture(q, fixtures) for q in files)
                    if p.endswith(".py") and test_only:
                        if content(prev, p).strip():
                            ok, why = _py_added_ok(content(prev, p), content(c, p))
                            if not ok:
                                bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the "
                                           f"first implementation commit: {p} " + " ".join(why))
                    elif not test_only or p.endswith(".sh"):
                        detail = _py_changed(content(prev, p), content(c, p)) if p.endswith(".py") else []
                        bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the "
                                   f"first implementation commit: {p}" + (" " + " ".join(detail) if detail else ""))
            if not is_merge:
                for p in files:
                    if test_like(p) or p in raw_tests:
                        fb = fn_blocks(content(c, p).splitlines())
                        pb = fn_blocks(content(prev, p).splitlines()) if content(prev, p) else {}
                        mb_text = content(mb, p)
                        mb_blocks = fn_blocks(mb_text.splitlines()) if mb_text else {}
                        mb_names = set(mb_blocks)
                        for name, segs in fb.items():
                            if name in mb_names:
                                continue
                            old_segs = {tuple(l.strip() for l in s[1]) for s in pb.get(name, [])}
                            for st, lines, tested in segs:
                                tup = tuple(l.strip() for l in lines)
                                if tested and tup not in old_segs:
                                    submitted_tests.setdefault(p, set()).add((name, tup))
                    elif is_fixture(p, fixtures):
                        try:
                            gbytes(root, "cat-file", "-e", f"{c}:{p}")
                        except (RuntimeError, ValueError):
                            continue
                        submitted_samples.setdefault(p, raw(c, p))
            if is_merge:
                continue
            for p in files:
                if idx > 1 and p in first_frozen:
                    cur = fn_blocks(content(c, p).splitlines())
                    for (name, i), lines in first_frozen[p].items():
                        segs = cur.get(name, [])
                        if not any([l.strip() for l in s[1]] == lines for s in segs):
                            bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test changed after the first commit: {p} {name}")
                if idx > 1 and p in first_lines:
                    if subseq(first_lines[p], [l.strip() for l in content(c, p).splitlines()]) is not None:
                        bad.append(f"第 {idx} 个提交 {c[:10]}: submitted test line changed after the first commit: {p}")
                if not (test_like(p) or p in raw_tests):
                    if idx > 1 and is_fixture(p, fixtures):
                        try:
                            had = gbytes(root, "cat-file", "-e", f"{prev}:{p}") is not None
                        except (RuntimeError, ValueError):
                            had = False
                        if had and raw(prev, p) != raw(c, p):
                            bad.append(f"第 {idx} 个提交 {c[:10]}: fixture changed after the first commit: {p}")
                    continue
                if p in base_files and "test-change-ok" in labels:
                    continue
                allow = replaces_for(card, p)
                for issue in growth_issues(content(prev, p), content(c, p), allow,
                                           p == "crates/agent-std/tests/provider_live.rs",
                                           p.endswith((".py", ".sh")), p not in base_files, path=p,
                                           skeleton=str(card.get("id", "")).startswith("P15-G")):
                    bad.append(f"第 {idx} 个提交 {c[:10]}: {p}: {issue}")
        if first_frozen or first_lines:
            for p in sorted(set(first_frozen) | set(first_lines)):
                cur_text = content(head, p)
                cur = fn_blocks(cur_text.splitlines())
                if p in first_frozen:
                    for (name, i), lines in first_frozen[p].items():
                        segs = cur.get(name, [])
                        if not any([l.strip() for l in s[1]] == lines for s in segs):
                            bad.append(f"head {head[:10]}: submitted test changed after the first commit: {p} {name}")
                if p in first_lines and subseq(first_lines[p], [l.strip() for l in cur_text.splitlines()]) is not None:
                    bad.append(f"head {head[:10]}: submitted test line changed after the first commit: {p}")
        for p in sorted(submitted_tests):
            if p in base_files and "test-change-ok" in labels:
                continue
            cur = fn_blocks(content(head, p).splitlines())
            allow = replaces_for(card, p)
            for name, lines in sorted(submitted_tests[p]):
                if name in allow:
                    continue
                segs = cur.get(name, [])
                if not any([l.strip() for l in s[1]] == list(lines) for s in segs):
                    bad.append(f"head {head[:10]}: submitted test changed or removed: {p} {name}")
        for p in sorted(submitted_samples):
            if p.startswith("tests/data/keys/"):
                before_lines = submitted_samples[p].decode("utf-8", "replace").splitlines()
                after_lines = raw(head, p).decode("utf-8", "replace").splitlines()
                from collections import Counter
                cb, ca = Counter(before_lines), Counter(after_lines)
                if any(ca[k] < n for k, n in cb.items()):
                    bad.append(f"head {head[:10]}: submitted sample changed or removed: {p}")
            elif raw(head, p) != submitted_samples[p]:
                bad.append(f"head {head[:10]}: submitted sample changed or removed: {p}")
        if a.proof is not None:
            proof_path = pathlib.Path(a.proof)
            if not proof_path.is_absolute() and not proof_path.exists():
                proof_path = root / proof_path
            try:
                data = json.loads(proof_path.read_text(encoding="utf-8"))
                head_sha = gout(root, "rev-parse", head).strip()
                if not isinstance(data, dict) or data.get("commit") != head_sha:
                    bad.append(f"proof is for another commit: expected {head_sha[:7]}")
                else:
                    if data.get("by_all_merged") and card.get("by"):
                        hist = gout(root, "log", "--format=%s", mb).splitlines()
                        if not all(any(line.startswith(f"[{b}]") for line in hist) for b in card["by"]):
                            data["by_all_merged"] = False
                    bad.extend(check_proof(card, data))
            except (OSError, ValueError) as e:
                bad.append(f"proof unreadable: {e}")
        elif p15:
            print(f"{tid}: red evidence was not checked (--proof not given); wiring is P1-X49's job")
        for b in bad:
            print(f"{tid}: {b}")
        print(f"{tid}: {len(commits)} 个提交，问题 {len(bad)} 处")
        return 1 if bad else 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"git 出错：{e}", file=sys.stderr)
        return 2
if __name__ == "__main__":
    sys.exit(main())
